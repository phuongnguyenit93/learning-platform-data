# Serverless App Engine for Java Applications and Jobs on Alibaba Cloud

## 1. Context and Learning Objectives

An online learning platform may consist of Spring Boot APIs serving HTTP traffic 24/7, Spring Cloud/Dubbo business services, and scheduled tasks such as report exports, offline grading, statistics aggregation, or purging stale data. If everything runs on self-managed ECS machines, the team must provision VMs, patch OSes, manage containers/runtimes, handle upgrades, maintain load balancers, size capacity, and pay for idle servers. Conversely, squeezing large Java apps or multi-step batch workflows into short-lived functions forces major redesigns.

**Serverless App Engine (SAE)** is Alibaba Cloud's managed application-hosting platform. SAE lets you deploy Java via **JAR, WAR, or container images** without managing an ACK cluster or underlying ECS hosts yourself. SAE also provides **Job Templates** for finite tasks triggered on schedules or via HTTP/HTTPS that automatically release compute upon completion.

This lesson belongs to the **Serverless and Application Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module: building and operating Spring Boot applications on Alibaba Cloud across RAM, VPC, ECS, OSS, databases, containers, serverless, and event systems—while meeting security, scalability, observability, and cost-control goals.

**Objectives:** After studying this lesson, you will distinguish Applications from Jobs; select Java artifacts; configure regions/namespaces/VPCs, health checks, routing, and autoscaling; write Java batch apps returning accurate exit codes; configure cron and HTTP triggers, retries, concurrency, and timeouts; protect RAM/STS and RDS/OSS data; monitor via SLS/ARMS; estimate CUs; practice integration; and follow incident runbooks.

## 2. SAE vs. ECS, ACK, and Function Compute

### 2.1. How SAE Manages Workloads

~~~mermaid
flowchart TB
    CI["Developer / CI-CD"] --> ART["JAR / WAR / Container Image"]
    ART --> SAE["Alibaba Cloud SAE<br/>Application and Job management"]
    SAE --> WEB["Java application instances<br/>Spring Boot / Spring Cloud / Dubbo"]
    SAE --> JOB["Java Job instances<br/>Cron / Event / HTTP"]
    CLIENT["Client HTTPS"] --> LB["CLB / NLB / ALB / Gateway"]
    LB --> WEB
    EB["EventBridge / Trigger"] --> JOB
    WEB --> RDS[("RDS / Tair")]
    WEB --> OSS[("OSS / NAS")]
    JOB --> RDS
    JOB --> OSS
~~~

SAE manages much of provisioning, lifecycles, instance counts, logging, and monitoring. Yet **SAE does not guarantee code correctness, cloud API permissions, RDS/OSS data consistency, backups, network policies, or budgets**.

SAE leverages container/Kubernetes technology underneath, **but is not an ACK cluster where users have full Kubernetes API administration**. Never equate an SAE namespace with a Kubernetes Namespace created via `kubectl`, nor assume ACK Helm charts/Kubernetes YAML can deploy directly onto SAE.

### 2.2. Selection Matrix

| Platform | Deployment unit | User-managed scope | Best fit |
| --- | --- | --- | --- |
| SAE Application | Java JAR/WAR/image, application instances | App config, releases, policies, IAM, data | Long-running APIs and microservices with minimal infra ops |
| SAE Jobs | Job template, finite executions | Triggers, code, retries, timeouts, idempotency | Scheduled reports, small/medium ETL, offline batch |
| ECS | VMs, processes/containers | OS, patching, capacity, and code | Workloads needing custom OS tuning or specialized software |
| ACK | K8s Deployment/Job/CronJob/StatefulSet | Kubernetes resources, node pools, add-ons | Large fleets needing Kubernetes networking/scheduling and deep control |
| Function Compute | Function/event handler | Function logic, trigger/runtime constraints | Short, loosely coupled event-driven workloads fitting service limits |

No platform is **always cheapest**: compare resources, runtimes, invocation rates, SLOs, supporting service bills, and operational effort.

### 2.3. Applications and Jobs Have Different Lifecycles

| Characteristic | SAE Application | SAE Job |
| --- | --- | --- |
| Purpose | Serve continuous traffic | Complete a finite task |
| Start | Deploy app; platform maintains instances | Cron or HTTP/HTTPS trigger |
| End | Runs until stopped/scaled or version replaced | Exits on completion, failure, timeout, or cancellation |
| Output | HTTP/RPC responses, external state | Durable outputs, exit status, job records |
| Scaling | Scheduled, metric, hybrid policies | Concurrency, task instances/sharding |
| Retry safety | Request-level idempotency | Mandatory job-level idempotency when side effects exist |
| Observability | App health, QPS, p95/p99, scaling | Job runs, duration, exit status, retries, output integrity |

**Example:** `learning-api` handles `POST /reports`, checks student authorization, and triggers `daily-report-job` to build the report. The API should return status 202/reportId; the Job generates the file and updates RDS/OSS asynchronously, avoiding holding an HTTP request open for minutes.

## 3. Packaging Java Applications for SAE

### 3.1. JAR, WAR, Image, and Runtimes

| Method | Artifact | Runtime selection | When suitable |
| --- | --- | --- | --- |
| Executable JAR | Spring Boot fat JAR | Standard Java Application Runtime Environment | JAR-based APIs, services, Spring Cloud/Dubbo |
| WAR | Servlet WAR | Compatible Apache Tomcat | Legacy Spring MVC/Tomcat, WAR packaging |
| Image | OCI container image in ACR/registry | Startup in image or SAE override | Custom Java/JDK, native deps, standardized CI/CD |
| HSF JAR/WAR | HSF artifact | Corresponding EDAS-Container version | Projects using HSF middleware, not generic Spring Boot |

Per **Deploy a Java application** docs updated 2026-09-28, SAE supplies Java runtimes by package type. **Lightweight** and **Professional** editions were **invite-only beta** at doc time; outside beta, apps usually run on **Standard Edition**. Basic/Advanced Application Monitoring and Microservices Governance scopes vary by edition and can be billed separately.

Never assume every JDK, edition, or feature exists in every region. Check the console before packaging or migrating production workloads.

### 3.2. Building JARs and Sizing Memory

With Spring Boot's executable JAR plugin configured:

~~~bash
# Example Maven project with spring-boot-maven-plugin configured.
mvn -DskipTests=false clean package

# Verify in test environment; do not run directly in production.
java -XX:MaxRAMPercentage=65.0 -jar target/learning-api.jar \
  --spring.profiles.active=staging
~~~

**Java memory:** `MaxRAMPercentage` only sizes the relative heap fraction—not total JVM memory. Metaspace, code cache, native buffers, thread stacks, and monitoring agents also consume RAM. Measure **RSS, GC pauses, and thread counts**; never assume a 1 GiB instance allows a 1 GiB heap.

### 3.3. WAR Files Are Not Universally Compatible with Every Tomcat

WAR deployments on external Tomcat require matching bootstrap config and dependencies. Moving from executable JAR to WAR means checking:

- Spring Boot and Jakarta Servlet versions.
- Tomcat version in SAE.
- Context path and application port.
- JVM options and active profiles.
- Session persistence independent of a single process.
- Health check path including the context path.

For HSF, select the matching EDAS runtime rather than just looking at the `.war` extension.

### 3.4. Choosing Container Images

~~~dockerfile
# Example; production should pin digest of a scanned base image.
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/learning-api.jar /app/app.jar
RUN useradd -r -u 10001 appuser
USER 10001
EXPOSE 8080
ENTRYPOINT ["java","-XX:MaxRAMPercentage=65.0","-jar","/app/app.jar"]
~~~

This Dockerfile targets a base image providing `useradd`. On Alpine/distroless, user creation differs. Pin image digests, check CVEs/SBOMs, and keep previous versions for rollbacks.

**Never deploy Helm charts directly into SAE**: SAE documentation dated 2026-08-12 explicitly notes Helm is unsupported unlike in ACK. Use **`saectl`**, Console, APIs, or CI/CD plugins using the **SAE-specific schema** rather than copying K8s manifests blindly.

## 4. Planning Regions, Namespaces, and Networking

### 4.1. SAE Namespaces

In SAE, a namespace provides logical scoping for application management, service discovery, and environment isolation. It is scoped to a **region** and linked to service networking.

~~~text
Region: <approved-region>
  Namespace: learning-dev
  Namespace: learning-staging
  Namespace: learning-prod
~~~

Per Java deployment docs, **an application's namespace cannot be changed after creation**. Moving a service to another namespace requires creating a new application and cutting over—not editing a single config field.

SAE namespaces **are not complete security boundaries**. Pair them with VPC/SGs, RAM, RDS grants, OSS bucket policies, and separate accounts/clusters if your threat model demands it.

### 4.2. VPC, vSwitches, and Security Groups

- **VPC:** private network hosting SAE instances and resources like RDS/Tair.
- **vSwitch:** zone-scoped subnet; needs sufficient IPs for instances and scale-out.
- **Security Group:** governs VPC-layer ingress/egress traffic.
- **NAT/EIP:** provides outbound Internet when needed, billed separately.
- **CLB/NLB/ALB:** stable ingress and load balancing per design.

SAE network-change docs (2026-07-17) permit deploying certain applications across **up to 3 vSwitches**; multi-zone placement alone does not guarantee HA if the load balancer or database remains a single point of failure.

### 4.3. Calling RDS/OSS from SAE

~~~mermaid
flowchart LR
    USER["HTTPS client"] --> LB["CLB / ALB Gateway"]
    subgraph VPC["Private VPC"]
      LB --> API["SAE learning-api"]
      API --> RDS[("RDS private endpoint")]
      API --> REDIS[("Tair / Redis")]
      JOB["SAE Java Job"] --> RDS
      JOB --> OSS["OSS regional endpoint"]
    end
    API -. "Internet outbound if needed" .-> NAT["NAT Gateway / EIP"]
~~~

When RDS connections fail:

1. Confirm SAE and RDS share the same VPC or have valid routing/CEN.
2. Use the **private RDS endpoint** inside the same VPC.
3. Verify the RDS whitelist covers SAE's source vSwitch/CIDRs and Security Groups allow traffic.
4. Test DNS/TCP reachability first.
5. If TCP connects yet MySQL returns `Access denied`, check DB account/privileges.
6. Check TLS settings and connection pool caps under autoscaling.

**Never open databases to `0.0.0.0/0` as a temporary workaround.** For OSS, working network routes/TLS still fail if RAM/STS/bucket policies deny access.

### 4.4. How Applications Receive Traffic

An SAE Application **is not automatically exposed on the public Internet merely upon deployment**. To expose a stable endpoint, attach a public/private CLB, NLB, or ALB gateway route as supported, with HTTPS/TLS and health checks.

**Never hardcode SAE instance private IPs**: addresses change on every deploy, restart, or scale event. 2026 SAE CLB docs emphasize this explicitly.

## 5. Spring Boot API: Statelessness and Health Checks

### 5.1. Spring Boot REST API Example

~~~java
package com.example.learning;

import java.time.Instant;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class LearningApiApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningApiApplication.class, args);
    }
}

@RestController
class HealthDemoController {
    @GetMapping("/api/ping")
    public Map<String, String> ping() {
        return Map.of("service", "learning-api",
                      "time", Instant.now().toString());
    }
}
~~~

Example uses Java 17+, Spring Boot 3, **`spring-boot-starter-web`**, and **`spring-boot-starter-actuator`**. Do not treat this snippet as a full repo; add proper build configuration and tests.

### 5.2. Configuring Actuator, Probes, and Shutdown

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

With Actuator properly enabled, inspect:

~~~text
GET /api/ping
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

Distinguish:

- **Startup probe:** waits for JVM/Spring Context startup to finish.
- **Liveness probe:** decides whether an instance must be restarted due to unrecoverable unhealthiness.
- **Readiness probe:** decides whether an instance is ready to accept traffic from load balancers/gateways.

Per SAE health-check docs updated 2026-06-21, HTTP **200–399** responses count as passing for HTTP health checks, configured with thresholds, initial delay, period, and timeout. Never tie liveness to a temporarily flaky RDS, causing all instances to restart in a storm. Also never expose sensitive Actuator endpoints publicly on the Internet.

### 5.3. Graceful Shutdown and Durable Data

During deploys or scale-in, SAE terminates instances. Spring Boot should:

- Stop receiving new requests via readiness/lifecycle hooks.
- Drain in-flight requests up to the permitted timeout.
- Close connection pools to curb retry storms.
- Store report files in OSS or NAS rather than ephemeral filesystems.
- Persist business state and transactions in RDS.
- Avoid storing single-instance user sessions in memory when running multiple replicas.

Do not assume `server.shutdown=graceful` automatically finishes long WebSockets, streams, or background jobs; coordinate load balancer drain timeouts and SAE lifecycle settings together.

## 6. Deploying JAR/WAR via SAE Console

### 6.1. Prerequisites

Activate SAE, ensure RAM permissions, set up region/namespace/VPC, test the JAR/WAR artifact, allocate a resource budget, and verify database/OSS links. Never run daily pipelines with the Alibaba Cloud root account.

### 6.2. Steps to Create a Java Application

1. Go to **SAE Console → Application List**.
2. Choose **region** and **namespace**.
3. Click **Create Application** with an account-eligible edition.
4. Select **Code Package-based Deployment**.
5. Pick **Java**, then **Deployment with JAR Packages** or **Deployment with WAR Packages**.
6. For Spring Boot JARs, pick **Standard Java Application Runtime Environment**; for WARs, pick a compatible Apache Tomcat.
7. Upload the local artifact or package URL with a traceable version tag.
8. Select instance resource type, CPU, memory, and initial instance count.
9. Under Advanced Settings, configure startup command, env vars, health checks, networking, and logs.
10. Create the app and monitor **Change Records**, instance statuses, and readiness.
11. If public access is required, bind a CLB/NLB/ALB route with TLS and health probes.
12. Test `/api/ping` and verify the rollback plan before opening production traffic.

Note that SAE runtimes may auto-assemble the Java launch command. If a console field asks only for Java options/arguments, **do not paste a full `java -jar` command** into a field that rejects it.

### 6.3. JVM Configuration Example

~~~bash
# Conceptual illustration; SAE command fields vary by runtime.
java -XX:MaxRAMPercentage=65.0 \
  -Duser.timezone=Asia/Ho_Chi_Minh \
  -jar learning-api.jar \
  --spring.profiles.active=production
~~~

Do not guess 65% heap in production; measure JVM RSS/GC and native memory. Health check paths can change if Tomcat sets a context path or Actuator uses a separate management port.

## 7. Image Deployment, ACR, and CI/CD

### 7.1. Auditable Deployment Path

~~~text
Git source + code review
  → unit/integration tests
  → build Spring Boot artifact
  → container image build
  → vulnerability scan / SBOM
  → push image to ACR private registry
  → deploy to staging SAE by immutable digest
  → smoke + integration + load tests
  → approval + canary/phased production release
  → monitor SLOs, roll back if needed
~~~

Migrating a Java app from ACK to SAE is more than renaming namespaces. Translate **Deployments, Services, Ingresses, HPAs, ConfigMaps/Secrets, and Pod volumes** into SAE equivalents. CRDs and Helm charts do not migrate automatically.

### 7.2. `saectl` and Illustrative Blueprint

**`saectl`** supports commands like `saectl apply -f application.yaml` using an **SAE-specific YAML schema**. Never expect a standard Kubernetes Deployment YAML to run directly on SAE.

The sample below is a **design worksheet, not a valid `saectl`/API payload**:

~~~yaml
# Architecture worksheet only, not runnable saectl syntax.
saeApp:
  name: learning-api
  namespace: learning-prod
  deploy:
    artifact: "private-acr-image"
    imageDigest: "<verified-sha256-digest>"
  runtime:
    cpuCores: 1
    memoryGiB: 2
    containerPort: 8080
    minInstances: 2
  networking:
    vpc: "<vpc-id>"
    vSwitches: ["<vswitch-a>", "<vswitch-b>"]
    securityGroup: "<security-group-id>"
  probes:
    readinessPath: "/actuator/health/readiness"
    livenessPath: "/actuator/health/liveness"
~~~

To execute via `saectl`, consult **Manage applications using the saectl tool** and match your exact version/edition schema.

## 8. Environment Variables, Secrets, and Workload Identity

### 8.1. Code and Environment Must Be Decoupled

Spring Boot reads environment values via **placeholders**. For instance, an app expects:

~~~text
DB_JDBC_URL
DB_USERNAME
DB_PASSWORD
OSS_BUCKET
OSS_REGION
SPRING_PROFILES_ACTIVE
~~~

Below is **valid Spring Boot configuration syntax** consuming those placeholders:

~~~yaml
spring:
  datasource:
    url: "${DB_JDBC_URL}"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"

app:
  oss:
    bucket: "${OSS_BUCKET}"
    region: "${OSS_REGION}"
~~~

SAE supports environment variables, config injection, and secret/config features per edition. **Never write secret values into Git, container images, or logs.** Separate profiles and secrets across staging and production.

### 8.2. RAM, STS, and Least Privilege

- CI/CD needs permissions only to create/update SAE apps in approved scopes, never AdministratorAccess.
- Java services reading OSS need only `oss:GetObject` on required prefixes.
- Reporting jobs need only `oss:PutObject`/reads on exact buckets/prefixes and scoped RDS privileges.
- Use credential providers, temporary identities, or RAM roles **supported by your SAE version**; never hardcode long-lived AccessKeys.
- Enforce secret rotation/revocation policies and restrict who can inspect runtime environments.
- Do not confuse ACK's Kubernetes ServiceAccount/RRSA with workload identities assumed on every SAE app.
- Never log full signed OSS URLs, STS Security Tokens, or JDBC passwords.

### 8.3. Services Billed Separately

| Dependency | Security/connectivity check | Typical billing separate from SAE |
| --- | --- | --- |
| ApsaraDB RDS | Private endpoint, whitelist, DB account, TLS | DB compute, storage, backups |
| OSS | Endpoint, RAM/bucket policy, encryption | Requests, storage, egress |
| MSE/Nacos | Discovery, authentication | MSE registry/governance |
| Tair/Redis | Private networking, credentials | Cache instances/usage |
| CLB/NLB/ALB | TLS, health, WAF/ACLs as needed | LB and networking |
| SLS/ARMS | Least privilege, log data hygiene | Ingest/indexing/retention/traces |
| NAT/EIP | Egress policies and traffic bounds | NAT/EIP data transfer |

## 9. Autoscaling SAE Applications Without Oscillation

### 9.1. Supported Policies

SAE supports **manual scaling** plus three autoscaling policy groups per docs updated **2026-06-20**:

1. **Scheduled:** maintains instance counts on daily/weekly/monthly schedules.
2. **Metric-based:** adjusts instances by CPU, memory, TCP connections, app QPS/response time, or supported CLB metrics.
3. **Hybrid:** combines scheduled baselines with metric triggers in a single policy.

At doc time, one app can hold **up to 5 scheduled policies, or 1 metric-based, or 1 hybrid**; the three policy types cannot be enabled simultaneously. The **default 50 instances/app limit** may require quota increases for heavy traffic.

SAE docs warn that while an autoscaling policy is enabled, **do not run manual lifecycle actions** like deploy, restart, scale, stop, or changing instance specs via separate paths; disable the policy first, run the operation, and re-enable when appropriate. If an activity is still in progress, wait for it to finish before editing policies.

### 9.2. Peak Learning Hours Example

Suppose `learning-api` has these hypothetical targets:

~~~text
Off-peak hours:
  2 instances × 1 vCPU, 2 GiB memory
Fixed class hours 08:00–10:00:
  6 instances expected
Unexpected spikes:
  Up to 10 instances allowed

Application SLO (learning target):
  p95 HTTP latency < 300ms
  HTTP 5xx rate < 1%
~~~

A **hybrid policy** can raise the baseline ahead of class hours and let QPS/CPU handle unexpected spikes. Still, new instances do not become ready the instant a metric crosses a threshold—provisioning, JVM startup, warm-up, and readiness all take time.

~~~mermaid
flowchart LR
    L["Traffic rises"] --> M["Metric sampling"]
    M --> A["SAE autoscaling decision"]
    A --> P["New instance provision"]
    P --> J["JVM/Spring Boot startup"]
    J --> H["Readiness healthy"]
    H --> LB["Load balancer routes traffic"]
~~~

### 9.3. Scale-Out Does Not Fix Downstream Bottlenecks

A Spring Boot instance has HikariCP max pool 10. Scaling from 2 to 10 instances:

~~~text
2 instances × 10 connections  = 20 connections (theoretical)
10 instances × 10 connections = 100 connections (theoretical)
~~~

Actual usage depends on pooling behavior, yet this illustrates **how RDS becomes the new bottleneck**. Scaling instances can similarly overwhelm OSS, MSE, Redis, or downstream APIs.

Measure CPU, RSS memory, QPS, p95/p99, 5xx, DB connections, slow queries, and cache misses—not just instance counts.

### 9.4. Preventing Flapping

Metric/hybrid policies support **scale-out/scale-in step sizes, stabilization windows**, and **disable scale-in** options so instances aren't added and torn down on brief noise.

- Scale-out must be responsive enough for load, bounded by quotas.
- Scale-in usually needs longer observation so capacity isn't dropped mid-burst.
- Spring Boot readiness must keep traffic off new instances until caches/JVM are ready.
- Hold baseline replicas when fast responses are required; never treat "serverless" as zero-cold-start scale-to-zero.
- Use scheduled pre-scaling for predictable class/exam hours.

**Never treat CPU 60% or 70% as universally optimal for every API.** Benchmark with realistic request mixes and databases.

## 10. SAE Jobs: Finite Java Tasks and EventBridge

### 10.1. Job Templates and Individual Executions

**SAE Jobs** target **batch/offline work less sensitive to latency**. Per docs dated **2026-08-25**, create a **Job Template** defining image/JAR/script, CPU/RAM, trigger, concurrency, timeout, and retries. Each trigger fires a run; SAE provisions instances and releases compute once finished.

~~~mermaid
flowchart TD
    TEMPLATE["SAE Job Template<br/>Image/JAR/Script + Resources"]
    CRON["Periodic schedule<br/>EventBridge"] --> TRIG["Trigger"]
    HTTP["One-time HTTP/HTTPS"] --> TRIG
    TRIG --> TEMPLATE
    TEMPLATE --> RUN["Create Job instance(s)"]
    RUN --> JAVA["Java batch main()"]
    JAVA --> STATUS{"Exit status / timeout"}
    STATUS -->|"Success"| FIN["Mark Success / release compute"]
    STATUS -->|"Failed"| RETRY["Retry per template"]
    RETRY -->|"Attempts left"| RUN
    RETRY -->|"Exhausted"| FAIL["Failed record + alert"]
~~~

**Do not assume exactly-once.** Duplicate events, retries, or overlapping trigger calls can execute the same logical job multiple times unless business code guards against it.

### 10.2. Contrast with Spring `@Scheduled`

If a Spring Boot API runs 4 replicas and each executes:

~~~java
@Scheduled(cron = "0 0 2 * * *")
public void makeDailyReport() { /* ... */ }
~~~

four processes can run the same job **four times** at 02:00 unless coordinated by distributed locks/schedulers. That is dangerous for invoicing, grading, or emailing.

An SAE **Periodic Job** defines schedules independently of the web Application. Separating batch execution into a Job Template is far cleaner than running schedulers inside every API replica.

### 10.3. Three Job Deployment Modes

Per Job Template documentation:

- **Image Deployment:** pulls container images from ACR, cross-account registries, or custom images where allowed.
- **Code Package Deployment:** selects stack/language, runtime, and code package.
- **Shell Script:** runs configured commands/scripts for controlled admin tasks.

For Java Spring Boot batch jobs, use an image or JAR with a **finite-running entrypoint**. Reusing an HTTP service image without overriding startup leaves Tomcat running so the Job never terminates.

### 10.4. Default, BestEffort, and BestEffort First

| Instance Type | Behavior | Suitable for |
| --- | --- | --- |
| **Default** | Stable compute, not preempted per product spec | Tight-deadline jobs that must not be interrupted |
| **BestEffort** | Can be preempted/evicted; variable performance | Retry-tolerant batches with checkpoints/idempotency |
| **BestEffort First** | Prefers BestEffort, falls back to Default on preemption per docs | Balancing interruption risk and availability |

Never choose BestEffort purely for lower price if a multi-step data job cannot safely resume.

## 11. Writing a Java Job That Runs Once and Exits Cleanly

### 11.1. Do Not Start a Web Server for Batch Jobs

A well-behaved Java Job should:

1. Parse inputs and a logical run key.
2. Validate permissions and date/tenant bounds.
3. Claim an idempotency lock in RDS when producing side effects.
4. Process once and write verifiable outputs (OSS/RDS).
5. Log outcomes and release locks/leases.
6. Return **exit code 0** on success, **nonzero** on failure.
7. Exit the JVM cleanly without leaving Tomcat or non-daemon threads running forever.

Spring Boot 3.x / Java 17+ **dry-run** example:

~~~java
package com.example.learning.job;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.stereotype.Component;

@SpringBootApplication
public class DailyReportJobApplication {
    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(DailyReportJobApplication.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        ConfigurableApplicationContext ctx = app.run(args);
        int exitCode = SpringApplication.exit(ctx);
        System.exit(exitCode);
    }
}

@Component
class DailyReportRunner implements ApplicationRunner {
    private static final Logger log =
        LoggerFactory.getLogger(DailyReportRunner.class);

    @Override
    public void run(ApplicationArguments args) {
        String value = System.getenv("REPORT_DATE");
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("REPORT_DATE is required");
        }

        LocalDate reportDate;
        try {
            reportDate = LocalDate.parse(value); // ISO yyyy-MM-dd
        } catch (DateTimeParseException e) {
            throw new IllegalArgumentException("Invalid REPORT_DATE", e);
        }

        String runKey = "daily-report:" + reportDate;
        log.info("Job started: runKey={}", runKey);

        // DRY-RUN: does not actually write to RDS or OSS.
        // Production: acquire unique runKey, calculate,
        // write temporary object, verify, commit/publish.

        log.info("Job completed: runKey={}", runKey);
    }
}
~~~

This snippet is an **illustrative application fragment** requiring a properly configured Spring Boot 3 project. When `ApplicationRunner` throws, Spring Boot exits nonzero; verify actual exit codes in SAE Job Records. **Never wrap exceptions in a catch block and call `System.exit(0)`**, turning real failures into fake Successes.

### 11.2. Job Container Image

~~~dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/daily-report-job.jar /app/app.jar
USER 10001
ENTRYPOINT ["java","-XX:MaxRAMPercentage=65.0","-jar","/app/app.jar"]
~~~

When using a numeric UID absent from `/etc/passwd`, confirm runtime support and file permissions. In production, define an explicit non-root user and pin base image digests.

### 11.3. Logical Run Parameters

~~~text
REPORT_DATE=2026-11-29
REPORT_BUCKET=learning-reports-private
REPORT_PREFIX=daily/
SPRING_PROFILES_ACTIVE=job
~~~

**Never hardcode `REPORT_DATE` in a production Periodic Job.** On retries crossing midnight, calling `LocalDate.now()` switches dates and processes the wrong day's data. Pass a **logical schedule date** or persist a stable `runKey` in RDS.

If jobs span days or timezones, verify EventBridge/SAE cron timezones alongside JVM `-Duser.timezone` rather than relying on a developer's local clock.

## 12. Setting Up a Job Template in SAE Console

### 12.1. Prerequisites

SAE Jobs require **SAE + EventBridge** activated with appropriate permissions. 2026 Job Template docs note service-linked role **`AliyunServiceRoleForEventBridgeSendToSAE`** enabling EventBridge triggers to invoke SAE where required.

For RAM users, scope SAE, EventBridge, and role permissions tightly. Never grant AdministratorAccess just to clear setup errors.

### 12.2. Periodic Job

1. Open **SAE Console → Job Templates**.
2. Select region and test namespace.
3. Click **Create Job Template**; name it `learning-daily-report`.
4. Choose **Image** or **Code Package Deployment** for the Java Job.
5. Select instance type, CPU/memory, and concurrent instance count.
6. Under Task Settings, pick **Periodic Task**.
7. Enter valid console cron syntax. Official tutorials often use `*/1 * * * ?` for **every minute**, whereas production should use realistic business schedules with verified timezones.
8. Configure concurrency policy, timeout, retries, and sharding if needed.
9. Set environment variables and SLS logging.
10. Create and inspect **Job Records**, stdout/logs, and business results.

Do not run heavy reports every minute against production RDS just to verify cron firing. Lab tests should use dummy datasets and tight budgets.

### 12.3. One-Time Job via HTTPS

1. Create a second Job Template set to **One-time Task**.
2. Choose **HTTP/HTTPS** and request method, preferring HTTPS POST for triggering work.
3. Pick security settings; docs list options such as **No configuration, Secure domain, IP range**.
4. For public endpoints, **never treat No configuration as safe**: anyone reaching the URL can spawn jobs, incur costs, or trigger side effects.
5. Restrict via private endpoints/trusted sources or place an authenticated API gateway/backend in front, with rate limits, quotas, and auditing.
6. Retrieve the trigger URL after creation and restrict it to authorized environments.
7. Check Job Records and never publish full trigger URLs in logs or documentation.

### 12.4. Trigger Invocation Example

Per `ExecJob` docs, a one-time HTTP trigger can receive JSON containing `Envs`:

~~~bash
# URL is a placeholder: run only against an authorized lab endpoint.
curl -X POST "<SAE_JOB_TRIGGER_URL>" \
  -H "Content-Type: application/json" \
  --data '{"Envs":[{"name":"REPORT_DATE","value":"2026-11-29"}]}'
~~~

This payload illustrates an SAE **Job trigger**, not a Java app REST endpoint. Use the exact schema and permissions for your active version, and never let browsers inject arbitrary environment secrets.

## 13. Concurrency, Timeouts, Retries, and Idempotency

### 13.1. SAE Job Parameters

Per **Manage Job Templates** updated 2026-08-25:

| Parameter | Meaning | Note |
| --- | --- | --- |
| Concurrency **Allow** | Permits overlapping runs | Runs must be independent or idempotent |
| Concurrency **Forbid** | Skips starting new run while previous run is active | Periods can be skipped; needs alerts and backfills |
| Concurrency **Replace** | Replaces running job with new run | Safe only if prior run can cancel/roll back cleanly |
| **Timeout period** | Max duration per job | Docs cite 0–604,800 seconds; default 3,600 |
| **Number of retries** | Retries on failure | Docs cite 0–10; default 3 |
| **Concurrent instances** | Parallel worker instances | Multiplies load on RDS/OSS |
| **Task sharding** | Splits work across shards | Each shard needs stable keys/offsets |

These bounds reflect documented workflows and are not guarantees across all accounts, editions, or future releases.

### 13.2. Why Retries Cause Duplicate Writes

~~~text
14:00:00  Job A writes report.csv to OSS successfully.
14:00:04  RDS connection drops before writing status COMPLETED.
14:00:10  SAE marks Job A Failed and retries per policy.
14:00:20  Retry writes report.csv a second time and sends a second email.
~~~

Retries improve completion odds, **never guaranteeing exactly-once side effects**. Design logical `runKey`s, unique constraints, and safely repeatable publish/commit steps.

### 13.3. Idempotent Processing Model

~~~mermaid
flowchart TD
    START["Job created or retried"] --> KEY["runKey = reportDate + tenant"]
    KEY --> LOCK{"Atomic claim<br/>unique key in RDS"}
    LOCK -->|"COMPLETED"| EXIT["Skip, exit 0"]
    LOCK -->|"RUNNING with valid lease"| WAIT["Skip/retry per policy"]
    LOCK -->|"Claim granted"| CALC["Compute data"]
    CALC --> TEMP["Write temp OSS object"]
    TEMP --> VERIFY["Verify checksum/size"]
    VERIFY --> COMMIT["Record state/publish output"]
    COMMIT --> DONE["Job success"]
~~~

This is a conceptual model. **An RDS transaction does not automatically wrap OSS PutObject**; use outboxes/reconciliation or atomic publication patterns per product capabilities to handle failures between DB commits and object publishing.

### 13.4. Minimal RDS Ledger Table

~~~sql
-- Illustrative schema; create on test RDS after review.
CREATE TABLE report_job_run (
    run_key VARCHAR(150) NOT NULL PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    output_object_key VARCHAR(512),
    attempt_count INT NOT NULL DEFAULT 0,
    started_at TIMESTAMP NULL,
    completed_at TIMESTAMP NULL
);
~~~

A unique key per logical run stops two workers claiming the same job. Production also requires **lease expiry, optimistic locking, timeouts, transaction isolation, stale RUNNING cleanup, and commit/publish ordering**. Running `SELECT` then `INSERT` without atomic locking has race conditions.

### 13.5. Matching Job Settings to Workload Traits

- Notifications with external effects: require outboxes and deduplication.
- Recomputable reports: use `runKey`, staging object keys, and hashes.
- Bulk multi-thousand-row imports: checkpoint by batch rather than restarting from scratch.
- Preemption-tolerant tasks: BestEffort works when idempotent retries are solid.
- Strict-deadline tasks: Default instances with resource headroom fit better.

**Never choose Replace** for jobs holding incomplete transactions unless shutdown and compensation are proven safe.

## 14. Decoupling HTTP APIs and Batch Jobs into an Event-Driven Architecture

### 14.1. From User Request to Async Outcome

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant A as SAE Spring Boot API
    participant R as RDS
    participant E as EventBridge / Job Trigger
    participant J as SAE Java Job
    participant O as OSS
    U->>A: POST /api/reports
    A->>A: Authn/Authz + quota
    A->>R: Insert PENDING request + runKey
    A->>E: Trigger Job / dispatch outbox
    A-->>U: 202 Accepted + reportId
    E->>J: New execution
    J->>R: Claim runKey idempotently
    J->>O: Generate and verify output
    J->>R: Mark COMPLETED
    U->>A: GET /api/reports/{reportId}
    A-->>U: Status + permitted download URL
~~~

Separate **Job triggered** from **business report ready**. Never return HTTP 200 with a missing file. If committing PENDING succeeds while calling EventBridge fails, use an **outbox/retry dispatcher** so requests aren't stranded.

### 14.2. Protecting Triggers and Data

- Backend API must authenticate and authorize user/tenant/course access.
- Enforce per-user/day report quotas and resource limits.
- Server generates `reportId` and object keys; clients never pick arbitrary buckets.
- Only backend services call SAE triggers/`ExecJob` over secured paths.
- Never leak public Job trigger URLs, AccessKeys, or Security Tokens to browsers.
- Keep OSS output private; generate signed GET URLs only after backend authorization.
- Set TTL/lifecycle policies for staging outputs and expired reports.
- At high event rates, use MNS/RocketMQ to batch/throttle rather than spawning one Job per request.

## 15. Logs, Metrics, Tracing, and Job Records

### 15.1. Application Logging

SAE provides real-time logs and collection to **Simple Log Service (SLS)** or Kafka as configured. **ARMS** provides application monitoring/tracing, with basic/advanced tiers per edition.

For Spring Boot APIs, monitor:

- Request rate/QPS and HTTP 5xx.
- Latency p50/p95/p99, slow endpoints, and distributed traces.
- JVM heap/RSS, GC pauses, thread pool saturation.
- Healthy instance counts and autoscaling events.
- RDS connections, query latencies, OSS failures.
- Deployment versions and change records.

### 15.2. Job Logging

SAE Jobs **Log management** docs updated 2026-04-01 state **real-time logs retain only the most recent 500 entries**. For keyword search, aggregation, and long-term history, enable **SLS persistent log collection**.

Illustrative structured log (dummy values):

~~~json
{
  "timestamp": "2026-11-29T02:00:00Z",
  "service": "daily-report-job",
  "runKey": "daily-report:2026-11-29",
  "attempt": 2,
  "status": "COMPLETED",
  "durationMs": 185000,
  "recordsProcessed": 42000,
  "outputBucket": "learning-reports-private"
}
~~~

Never log database passwords, raw JWTs, RAM AccessKeys, STS SecurityTokens, signed URLs, or personal data. On job failures, logging `runKey`, `jobExecutionId`, and error category is enough to investigate.

### 15.3. Business-Oriented Alerts

| Metric | Meaning |
| --- | --- |
| Last successful run age | Catches missed schedules even with zero Failed jobs |
| Failed runs / retry count | Recurring system errors |
| Skipped runs due to Forbid | Work failed to start |
| Duration p95/p99 | Tunes timeouts and spots slow batches |
| Completed-but-empty output | Catches bugs exiting 0 without producing reports |
| Duplicate runKey attempts | Spots retries/overlaps |
| RDS lock waits / connections | Spots downstream contention |
| OSS output checksum/size | Proves complete output write |
| Cost per successful job | Optimizes cost relative to useful outcomes |

**Observability takeaway:** SAE Job Records show runtime exit status, **not business correctness of the report**. Cross-check `recordsProcessed`, data checksums, and RDS/OSS state.

## 16. Costing SAE Applications and Jobs

### 16.1. Cost Units Model

Per **SAE Billing** updated **2026-05-27**, SAE meters:

- `vCPU-seconds` = instance core count × runtime duration.
- `GB-seconds` = configured memory × runtime duration.
- `GiB-seconds` of temporary disk beyond free tier per plan/version.
- Conversion of raw usage to **CU (Cost Units)** via edition, instance/server type, and billing-mode coefficients.
- Pay-as-you-go fee = CU × regional CU unit price; resource plans deduct per plan rules.

Docs mention **20 GiB free default temporary disk per application instance**, with overages billed. **Temporary storage is not persistent storage**; store critical files in OSS/NAS/RDS.

### 16.2. 30-Minute Application Calculation

Assume **Standard Edition, default server**, 2 instances each with 2 vCPU and 4 GB memory running for 30 minutes. Using **illustrative coefficients from current billing tables**: vCPU 1 CU/(vCPU-s), memory 0.25 CU/(GB-s).

~~~text
Duration = 30 × 60 = 1,800 seconds

vCPU usage = 2 instances × 2 vCPU × 1,800 = 7,200 vCPU-s
Memory usage = 2 instances × 4 GB × 1,800 = 14,400 GB-s

vCPU CU = 7,200 × 1 = 7,200 CU
Memory CU = 14,400 × 0.25 = 3,600 CU

Illustrative total SAE resource usage = 10,800 CU
~~~

Excludes LB, SLS, RDS, OSS, NAT, ARMS/MSE, discounts, or disk overages. **Never quote USD prices** without checking region, edition, commercial offers, and resource plans.

### 16.3. Short Job Calculation

Suppose 1 Job uses 1 vCPU, 2 GB, runs 5 minutes per execution, 24 times/day:

~~~text
Daily runtime = 24 × 5 × 60 = 7,200 seconds

CPU raw usage = 1 vCPU × 7,200 = 7,200 vCPU-seconds
Memory raw usage = 2 GB × 7,200 = 14,400 GB-seconds

Job CU = raw usage × job-specific conversion coefficients.
~~~

Do not blindly apply Standard **Application** coefficients to **Jobs** if your billing plan uses separate coefficients. Verify the SaaS version/Job task billing table and instance type.

### 16.4. Idle Mode and BestEffort

Application **Idle Mode**, per **2026-07-17** docs, was an **invite-only preview** with activation conditions supporting Standard/Professional at that time. It **lowers CU multipliers during qualifying idle intervals**, rather than making everything free or shutting down all instances automatically.

**BestEffort** Jobs lower compute rates with preemption/variance risk; cheaper rates never compensate for corrupt duplicate outputs when code lacks idempotency.

### 16.5. Additional Costs to Budget

| Item | Origin |
| --- | --- |
| Load balancer/gateway | CLB/NLB/ALB, listeners, TLS, data processing |
| VPC egress | NAT, EIP, network data transfer |
| RDS/Tair | DB/cache compute, storage, backups |
| OSS | Object storage, requests, cross-region/Internet egress |
| MSE | Registry/governance per edition |
| SLS/ARMS | Logs/traces, indexes, retention |
| ACR | Image storage, registry features |
| Batch retries | Each retry consumes compute and API calls |
| Long-lived service | Instances running during low-traffic windows |
| DR/test | Staging environments, rollbacks, restore drills |

Set budget alerts, job duration limits, and cleanup for stale schedules/test templates, tracking **cost per useful report/request** instead of raw CUs alone.

## 17. Releases, High Availability, and Rollbacks

### 17.1. Web Applications: Zero/Minimal Downtime Is Not Automatic

For always-on Spring Boot APIs:

1. Maintain **minimum healthy instances** matching SLOs; 2 instances is a lab HA starting point, not an absolute outage guarantee.
2. Spread across compatible vSwitches/zones as supported while checking LB and data layers.
3. Align startup/readiness/liveness probes with JVM and DB initialization.
4. Create immutable release versions; use **phased/canary releases** and rollbacks per feature/edition support.
5. Watch HTTP 5xx, p95/p99, DB connections, and CPU/RSS/GC post-deploy.
6. Verify connection draining/graceful shutdown before scale-in or stops.
7. Schedule maintenance/approval windows if autoscaling policies must be disabled before editing an app per SAE guidance.

### 17.2. Job Templates: Rollouts Do Not Roll Back Side Effects

Editing a Job Template changes images/scripts/configs for future runs. However:

- Reports already written to OSS **do not revert automatically**.
- Committed DB migrations or aggregations do not auto-undo.
- Retries of an older job run may still execute alongside a newly updated template if permitted.
- Idempotency keys should include **version/schema** or compatibility strategies when algorithms change.

When changing critical data jobs, create a **new template**, test in parallel on staging data, compare outputs, disable the old trigger, and switch schedules after approval. Maintain backfill plans for missed periods.

### 17.3. Database Schemas and Object Formats

Rolling back Spring Boot from `v2` to `v1` fails if the database added breaking constraints or dropped columns read by v1. Therefore:

- Follow **expand-contract migrations** preserving backward compatibility during transitions.
- Never execute destructive schema migrations on startup across scaling SAE instances.
- Version event schemas and report formats.
- Maintain RDS backups/PITR and OSS versioning/backups.
- Test restoring/rolling back against old builds in staging.

## 18. Hands-On Lab A: Running a Spring Boot API on SAE

### 18.1. Safe Scope

Use a **test SAE namespace** with zero real student data. Never run stress tests or deletes against production resources.

| Component | Illustrative value |
| --- | --- |
| Application | learning-api-lab |
| Region/namespace | SAE-supported region, namespace learning-lab |
| Java | JDK 17 / Spring Boot 3 |
| Deployment | Executable JAR or ACR image |
| Runtime | 1 vCPU, 2 GiB / instance |
| Instances | 2 initially, test scaling to 4 |
| HTTP port | 8080 |
| Readiness | /actuator/health/readiness |
| Liveness | /actuator/health/liveness |
| Ingress | Private or public LB with TLS/auth per lab scope |
| Metrics | SAE basic monitoring, SLS/ARMS if available |

### 18.2. Step A1 — Build and Run Locally

1. Create a Spring Boot project with `spring-boot-starter-web` and `spring-boot-starter-actuator`.
2. Add the Java controller from Section 5.1 and YAML from Section 5.2.
3. Build the JAR from the real project.
4. Run `java -jar` locally with the test profile.
5. Verify HTTP health and business endpoints.
6. Measure startup time, peak memory, and response time.

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/api/ping

curl --fail --silent --show-error \
  http://localhost:8080/actuator/health/readiness
~~~

### 18.3. Step A2 — Create the Application

In SAE Console:

1. Enable SAE and pick the test region/namespace, VPC, vSwitches, and approved Security Group.
2. Create `learning-api-lab`, choosing JAR Standard Java Runtime or your own container image.
3. Set 1 vCPU/2 GiB, 2 instances, and port 8080.
4. Add non-secret env variables.
5. Enable startup/readiness/liveness checks.
6. Attach an internal/public CLB or ALB route only if test clients need network access.
7. Deploy and inspect Change Records, artifact version, and health.
8. Test `/api/ping` through the authorized endpoint and record latency/status.

If a placeholder image/JAR does not exist, ImagePull/Startup errors are artifact issues, not evidence SAE lacks Java support.

### 18.4. Step A3 — Test Autoscaling

1. Measure baseline across 2 instances under light load.
2. Create a metric-based or scheduled policy **in the lab environment**.
3. Apply bounded RPS and concurrency; monitor CPU, QPS, p95/p99, and 5xx.
4. Record healthy instance counts and time until ready after scale-out.
5. Cross-check RDS connections if using a test DB.
6. Drop load; confirm scale-in finishes cleanly without breaking in-flight requests.
7. Before manual lifecycle edits, disable the policy per guidance, perform edits, then restore.
8. Inspect lab CU usage and billing.

Never use unbounded load generators or point traffic at other teams' systems.

### 18.5. Step A4 — Verify Stability

Collect evidence showing:

- Application health across all instances.
- `/api/ping` HTTP checks before and after rollout.
- Logs free of credentials and unexpected exceptions.
- Zero lost session/state when an instance is replaced.
- Scaling metrics, p95/p99, 5xx, and healthy instance counts.
- Accurate RDS/OSS access permissions if integrated.
- Cost summary and cleanup plan.

## 19. Hands-On Lab B: Scheduled and HTTP Java Batch SAE Jobs

### 19.1. Step B1 — Build a Finite Java Job

Use `DailyReportJobApplication` from Section 11. Build a separate artifact running `WebApplicationType.NONE`. A passing dry-run parses the date and logs completion; it **does not generate a real report yet**.

~~~bash
# Linux shell example after building the JAR.
REPORT_DATE=2026-11-29 \
  java -jar target/daily-report-job.jar

# Negative test: fails when REPORT_DATE is unset.
env -u REPORT_DATE java -jar target/daily-report-job.jar
~~~

Verify:

- Start/completion logs appear for valid dates.
- Process exits with code 0 on success.
- Missing or malformed dates exit nonzero.
- No web listener or background threads keep the JVM hanging.

### 19.2. Step B2 — Periodic Template

In **SAE Job Templates**:

1. Create Job Template `learning-report-lab`.
2. Pick the dedicated batch image/JAR artifact.
3. Choose small CPU/memory and **Default** instance type before trying BestEffort.
4. Select **Periodic Task** with a modest lab-appropriate cron frequency.
5. Set **Concurrency = Forbid** when only one period run should execute at a time.
6. Set timeout from baseline; dry-runs can try 120 seconds, retries = 1 as an **illustrative** lab setting, not a production recommendation.
7. Supply a test `REPORT_DATE`; never hardcode dates like that in production schedules.
8. Enable SLS if inspecting logs beyond 500 entries.
9. Wait through two triggers; inspect Job Records, exit codes, logs, and overlap counts.

### 19.3. Step B3 — One-Time Template

Create a second Job Template or equivalent flow:

- **One-time Job**, HTTPS POST, restricted trigger sources.
- Never choose "No configuration" if the URL could leak and trigger side effects.
- Copy the trigger URL from Job Template Details.
- Invoke with JSON `Envs` matching the official schema, e.g., a valid `REPORT_DATE`.
- Inspect Job Records, duration, and success/failure.
- Re-send the same `REPORT_DATE`: the dry-run will run again; production must enforce `runKey` + RDS unique constraints to block duplicate outputs.

### 19.4. Step B4 — Failure Modes to Test

| Scenario | Expectation / evidence |
| --- | --- |
| Missing REPORT_DATE | Nonzero exit, Failed/Retried per template |
| Invalid ISO date | Validation error, no output written |
| Duplicate runKey | Business job skips or reconciles safely |
| Two triggers while Forbid is active | Second run prevented per concurrency semantics |
| Timeout shorter than job runtime | Timeout/termination and alert |
| BestEffort preempted | Checkpoints/idempotency prevent double side effects |
| RDS timeout | Bounded retries, consistent locks/reconciliation |
| OSS written, DB commit fails | Temp output/retry avoids publishing twice |
| Public trigger hammered | Rate limits/allowlists/authorization block abuse |
| SLS disabled | Only limited real-time logs retained, no deep history |

Never simulate failures by deleting production RDS or breaking live shared cloud resources.

### 19.5. Step B5 — Results Report

~~~yaml
# Reporting template, not an SAE API schema.
exercise:
  environment: "learning-lab"
  app:
    name: "learning-api-lab"
    healthy: true
    minInstances: 2
  job:
    name: "learning-report-lab"
    taskTypes: ["Periodic", "One-time"]
    successExitCode: 0
    invalidInputRejected: true
    concurrencyPolicy: "Forbid"
    retriesReviewed: true
  evidence:
    jobRecordsCaptured: true
    logsReviewed: true
    noCredentialsExposed: true
    costChecked: true
  cleanup:
    approved: false
~~~

**`true` values above merely illustrate the report structure.** Mark PASS only after executing the lab and capturing real evidence; never report unrun tests as completed.

## 20. Troubleshooting Applications and Jobs

### 20.1. Diagnostic Table

| Symptom | Likely causes | What to check first? |
| --- | --- | --- |
| Java JAR fails to start | Wrong Java version/main class/startup command | Change Records, startup logs, JDK |
| WAR returns 404 | Wrong Tomcat context path | WAR layout, Tomcat config, routing |
| Image pull fails | ACR credentials/digest/registry reachability | Image URL, pull policy, network |
| Deploy succeeds yet returns 503 | Readiness failing, LB wrong port, dependency error | Probes, healthy instances, logs |
| Repeated JVM restarts | Startup probe too aggressive or OOM | Startup duration, RSS/GC, probe thresholds |
| API times out calling RDS | VPC, Security Group, RDS whitelist | Private endpoint, TCP reachability |
| MySQL Access denied | DB username/password/privileges | Authentication and secret state |
| OSS AccessDenied | RAM/STS/bucket policy | Principal, Action, Resource, token validity |
| Scale-out fails to cut latency | DB bottleneck, GC, timeout retries | ARMS traces, pool size, RDS metrics |
| Autoscaling does not trigger | Policy disabled, active task running, quota | Policy status, scaling records |
| Job does not trigger | Cron/timezone/EventBridge unready | Template/permissions/Job Records |
| Job runs forever | Main started Tomcat, non-daemon thread alive | Job start command, `WebApplicationType.NONE` |
| Job fails repeatedly | Bad input, dependency timeout, code bug | Exit code, logs, retry count |
| Job runs twice | Retry/Allow policy, missing runKey | Job Records, RDS unique key, event IDs |
| Job succeeds yet file missing | Code swallowed error, wrong bucket/key, missing verify | OSS HEAD/checksum, business status |
| Missing older logs | SLS off, real-time capped at 500 entries | Job SLS config, logstore |
| Rising bills | Excessive retries, idle instances, LB/NAT/SLS | Billing CU, Job duration, cleanup |

### 20.2. Layered Investigation Runbook

1. Record **region, namespace, app or job template ID, version, runKey, and timestamp**.
2. Inspect deployment **Change Records** or **Job Records**.
3. Check artifact, startup command, runtime env, JDK, and container image.
4. For APIs, verify startup/liveness/readiness and LB/gateway health.
5. For Jobs, check exit codes, timeouts, retries, concurrency policies, and missed schedules.
6. Test network paths to RDS/OSS, separating TCP timeouts from IAM/DB auth failures.
7. Review SLS/real-time logs, ARMS traces, and metrics; mask secrets/PII.
8. Reconcile DB/object outputs, idempotency states, and logical run keys.
9. Apply the smallest reversible fix (env/timeout/code/policy), verify in staging, then production.
10. Document root cause and strengthen guardrails against recurrence.

### 20.3. Counterproductive Measures to Avoid

**Opening Security Groups and RDS whitelists to the entire Internet:** adds severe exposure without fixing credential bugs.

**Bumping vCPU and RAM endlessly:** inflates costs without solving RDS/OSS bottlenecks.

**Disabling readiness to "deploy faster":** sends traffic to unready backends and spikes 5xx errors.

**Setting retries to 10 on non-idempotent jobs:** multiplies business corruption and compute bills.

**Setting Allow on every Job:** causes concurrency spikes, DB deadlocks, and duplicate reports.

**Using BestEffort for uncheckpointed tasks:** risks partial outputs when preempted.

**Exposing SAE HTTP job trigger URLs to frontends:** hands clients unchecked compute invocation power.

**Trusting Console "Success" alone:** ignores actual RDS/OSS outputs and data integrity.

## 21. Security, Availability, and Production Governance

### 21.1. Identities and Permissions

| Principal | Required permissions | Should not hold by default |
| --- | --- | --- |
| CI/CD deployer | Create/update SAE apps in approved namespaces | Account-wide AdministratorAccess |
| Job trigger backend | Invoke approved Jobs with audit | Unrestricted Job creation for browsers |
| Application runtime | Read scoped RDS / OSS prefixes | Arbitrary RAM/KMS/OSS bucket admin |
| Job runtime | Write reports, update scoped DB/OSS status | Deleting data outside job scope |
| Security operator | Manage roles, secret lifecycles, audits | Unneeded access to read all business data |
| Auditor | Read metadata/logs/billing | Modifying/deleting backups and secrets |

**Cloud IAM** differs from **Spring Security**: RAM grants Alibaba Cloud service access, while the API still validates end-user, course, tenant, data, and business authorization.

### 21.2. Networking and Data

- Use VPC/private endpoints for RDS and regional/internal paths for OSS.
- Security Group ingress accepts traffic only from approved LBs/sources.
- Enforce TLS/HTTPS and service-to-service token auth.
- Never use temporary container filesystems as data stores.
- Maintain separate RDS backups/PITR, OSS versioning/backups, and DR plans.
- Rotate secrets, restrict inspection access, and avoid logging sensitive characters.
- Enforce quotas and TTLs on output reports, job concurrency, and trigger rates.
- If apps fetch user-provided URLs, guard against SSRF toward internal endpoints.
- Audit changes to namespaces, IAM roles, load balancers, scaling rules, and job templates.

### 21.3. HA and Cost Discipline

- Spread API instances across vSwitches/zones when supported while checking LB/data layers.
- Keep baseline capacity for latency-sensitive endpoints and monitor cold starts.
- Alert on insufficient healthy instances, 5xx, p95/p99, and DB pool saturation.
- For Jobs, monitor last successful job age, skipped runs, retries, and output checksums.
- Enforce resource limits, timeouts, and budgets.
- Clean up unused applications, Job templates, public LBs, and expired logs/objects after approval.

## 22. Common Misconceptions

**"SAE is ACK, so Helm charts deploy directly."** False. SAE has its own application control plane and does not support direct Helm deployments per current docs.

**"Serverless means zero instances run during low API traffic."** Not by default. Instance counts and idle behavior depend on scaling mode, edition, and features.

**"Spring Boot `@Scheduled` across 8 replicas runs only once."** False. It can run eight times; use distributed locks/schedulers or dedicated Jobs.

**"An SAE Job knows it succeeded when it logs Completed."** No. The process must terminate cleanly with the right exit status.

**"Retries guarantee exactly-once."** False. Side effects repeat without idempotency.

**"Forbid queues skipped runs to run next."** Do not assume this; docs describe Forbid as preventing new runs while an earlier run is active.

**"Replace is always safe because old jobs stop."** Unsafe if the old job holds incomplete transactions or lacks checkpoints.

**"JAR deployment automatically creates a public HTTPS endpoint."** No; attach LB/gateway routes, TLS, and network rules.

**"Each pod/instance has an IP, so in-memory sessions persist."** No; autoscaling and redeploys replace processes and IPs.

**"Adding instances fixes every error."** Useless if failures stem from RDS, OSS, memory leaks, or code bugs.

**"Temporary disk is a persistent volume."** False; persist important data in OSS/NAS/RDS.

**"Real-time logs keep infinite history."** SAE Job real-time UI caps recent entries; use SLS for history.

**"An unguessable trigger URL is secure enough."** No; enforce auth, caller limits, and abuse monitoring.

**"SAE needs no backups because it is managed."** False; data services need their own backup strategies.

**"Idle mode is always ready and free."** No; 2026 docs mark it invite-only with conditional billing.

**"HTTP 200 proves the report file is right."** No; verify the object, metadata, and business consistency.

## 23. Deployment Checklist and Review Questions

### 23.1. Checklist

- [ ] Classified continuous APIs vs. finite batches: SAE Application vs. SAE Job.
- [ ] Selected appropriate region/namespace/VPC/vSwitch/SG and account boundaries.
- [ ] Tested Java runtime, JDK/JAR/WAR/image versions; archived artifact/digest.
- [ ] Avoided direct Helm deployments where SAE does not support them.
- [ ] Spring Boot API is stateless with startup/liveness/readiness and graceful shutdown.
- [ ] Memory/CPU sized from RSS/GC/load tests rather than heap alone.
- [ ] Ingress configured with LB/gateway, TLS, auth, and exact health paths.
- [ ] Never using instance IPs as stable service endpoints.
- [ ] Least-privilege RAM/STS/Secrets with rotation policies.
- [ ] Private/TLS RDS and OSS paths verified alongside quotas and whitelists.
- [ ] Autoscaling policy properly configured without conflicting with manual lifecycle actions.
- [ ] Scale-out does not overwhelm RDS connection pools.
- [ ] Java Job exits with code 0 on success and nonzero on errors.
- [ ] Job Template configures schedule/trigger, timezone, timeout, retries, and concurrency.
- [ ] HTTP Job triggers restricted; backend API enforces authz/rate limits.
- [ ] Idempotency keys/unique constraints/locks and outbox/reconciliation implemented.
- [ ] Retries/missed schedules have non-duplicating backfill plans.
- [ ] SLS/ARMS configured as needed; logs free of secrets/PII.
- [ ] Monitoring tracks last successful job, outputs, and job cost, not exit code alone.
- [ ] RDS backups/PITR and OSS versioning/backups configured.
- [ ] CI/CD approvals, canary/rollback, and schema compatibility in place.
- [ ] Estimated CUs per edition/job plus LB/NAT/RDS/OSS/SLS/ARMS costs.
- [ ] Lab cleanup approved without touching production data.
- [ ] Runbooks archived for startup failures, AccessDenied, job timeouts, and retries.

### 23.2. Self-Assessment Questions

1. How does SAE differ from ACK in Kubernetes management?
2. When do you deploy JAR vs. WAR vs. container image for Java?
3. Why pick namespace/region carefully before deploying?
4. Why avoid using an SAE instance's private IP as a fixed endpoint?
5. How do readiness, liveness, and startup probes differ, especially during transient RDS errors?
6. Why can a JVM OOM even when heap is smaller than the instance memory limit?
7. How do scheduled, metric, and hybrid autoscaling differ?
8. Why can adding instances overload RDS?
9. What risk does Spring Boot `@Scheduled` pose across multiple replicas?
10. How does an SAE Job Template's lifecycle differ from an SAE Application?
11. Why shouldn't a Java batch open an HTTP server, and why must it exit cleanly?
12. What do Allow, Forbid, and Replace mean in Jobs?
13. When is a BestEffort instance suitable?
14. Why is a fixed logical `runKey` essential when retries cross midnight?
15. Why don't retries guarantee exactly-once?
16. How do RDS unique keys and temporary OSS outputs prevent duplicates?
17. What controls are needed on a public HTTP job trigger?
18. Which resource units make up SAE CUs?
19. Why is temporary storage inadequate for important reports?
20. When should you prefer Function Compute, ACK CronJob, or queue workers?
21. If a Job Record says Success yet the report is missing, what should you inspect?
22. Does rolling back a Java image automatically undo DB migrations?
23. Which metrics prove SLO compliance rather than merely rising instance counts?

**Answer pointers:** (1) SAE manages Apps/Jobs, ACK exposes Kubernetes resource management. (2) JAR for standard Spring Boot, WAR/Tomcat for servlet apps, images for custom runtimes. (3) Namespaces bind to apps and cannot be switched in place; region governs networking. (4) IPs change on restarts/deploys/scaling. (5) Startup verifies boot, liveness controls restarts, readiness gates traffic. (6) Native memory/threads/metaspace sit outside heap. (7) Schedule-driven, metric-driven, or combined. (8) Connection pools and downstream quotas scale with instances. (9) Can execute concurrently across replicas. (10) Jobs are finite; Apps run continuously. (11) Process must exit and return exit status. (12) Allow overlap, block overlap, replace running job. (13) Preemption-tolerant tasks with retries/checkpoints. (14) Prevents shifting to the wrong business period. (15) Retries repeat side effects. (16) Atomic claim and verified output. (17) Auth, TLS, IP/source rules, rate limits, auditing. (18) vCPU-seconds, GB-seconds, excess disk usage. (19) Data vanishes when instances rotate. (20) Based on duration, event rates, latency, and Kubernetes needs. (21) Business metrics, RDS state, OSS object/checksum. (22) No. (23) Latency/error rates, healthy instances, job success age, cost per output.

## 24. Official Alibaba Cloud and Spring Boot References

SaaS/SAE documentation varies by edition, region, account entitlement, and preview status. Official sources below reflect **2026** updates:

- [SAE: What is Serverless App Engine?](https://www.alibabacloud.com/help/en/sae/product-overview/what-is-serverless-app-engine) — PaaS model, Java, and application lifecycles.
- [SAE: Application hosting overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — Java deployment paths and runtimes.
- [SAE: Deploy a Java application](https://www.alibabacloud.com/help/en/sae/deploy-java-applications-by-using-a-jar-package) — JAR/WAR, editions, runtimes, namespaces; updated 2026-09-28.
- [SAE: Deploy applications](https://www.alibabacloud.com/help/en/sae/sae-application-deployment/) — JAR/Image, differences from Helm; updated 2026-08-12.
- [SAE: Creating code packages](https://www.alibabacloud.com/help/en/sae/create-sae-compatible-packages) — JAR/WAR packaging.
- [SAE: Example of image creation](https://www.alibabacloud.com/help/en/sae/create-sae-compatible-docker-images) — Dockerfiles and image workflows.
- [SAE: Manage applications using saectl](https://www.alibabacloud.com/help/en/sae/use-saectl-tool-to-configure-an-application) — CLI and SAE YAML schema.
- [SAE: Configure health checks](https://www.alibabacloud.com/help/en/sae/set-health-check-2-0) — startup/liveness/readiness; updated 2026-06-21.
- [SAE: Configure auto scaling policies](https://www.alibabacloud.com/help/en/sae/configure-auto-scaling-new) — scheduled/metric/hybrid, stabilization, limits; updated 2026-06-20.
- [SAE: Prerequisites](https://www.alibabacloud.com/help/en/sae/sae-2-preparations) — RAM, VPC, and namespaces.
- [SAE: Change Security Group and vSwitch](https://www.alibabacloud.com/help/en/sae/change-the-security-group-and-vswitch-of-an-application-2-0) — multi-vSwitch.
- [SAE: Bind CLB for public/private access](https://www.alibabacloud.com/help/en/sae/sae-2-bind-clb-for-application) — access addresses and IP lifecycles.
- [SAE: ALB application routes](https://www.alibabacloud.com/help/en/sae/set-routing-rules-for-an-application-alb/) — ingress/gateway.
- [SAE: Run scheduled or manually triggered jobs](https://www.alibabacloud.com/help/en/sae/quick-start-with-job-tasks) — periodic/one-time tutorial; updated 2026-07-17.
- [SAE: Manage job templates](https://www.alibabacloud.com/help/en/sae/job-template-management-2-0) — EventBridge, concurrency, retries, timeout, task sharding; updated 2026-08-25.
- [SAE: Log management for Jobs](https://www.alibabacloud.com/help/en/sae/log-management-2-0) — real-time logs and SLS persistent logs.
- [SAE: Billing](https://www.alibabacloud.com/help/en/sae/product-overview/billing-new) — CU, vCPU-seconds, GB-seconds, resource plans; updated 2026-05-27.
- [SAE: Idle Mode](https://www.alibabacloud.com/help/en/sae/idle-mode-new) — invite-only preview and idle CUs.
- [SAE: Network-related concepts](https://www.alibabacloud.com/help/en/sae/sae-network-related-concepts-and-capabilities/) — RDS, Redis, VPC/SG/whitelists.
- [SAE: Configure SLS log collection](https://www.alibabacloud.com/help/en/sae/set-log-collection-to-sls-2-0) — logs and monitoring.
- [Spring Boot: Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — health probes, readiness/liveness, configuration.

**Conclusion:** Using **Serverless App Engine for Java applications and jobs** is about choosing the right lifecycle, not just relocating `java -jar`. **SAE Applications** suit continuous Java APIs/microservices; **SAE Jobs** suit finite batches triggered by cron or events. Both still demand VPC/RAM security, safe secret handling, JVM resource sizing, accurate health/exit signals, retry idempotency, durable storage in RDS/OSS/NAS, SLS/ARMS observability, and CU cost discipline. That way, the learning platform scales without sacrificing correctness, security, or resilience on Alibaba Cloud.
