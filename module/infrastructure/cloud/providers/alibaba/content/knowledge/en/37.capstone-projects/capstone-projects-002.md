# Deploying Spring Boot on ECS with ALB and RDS

## 1. Capstone Project Introduction

In the **CLOUD_PROVIDERS_ALIBABA** module, learners have covered accounts and RAM, Virtual Private Cloud (VPC), Elastic Compute Service (ECS), managed databases, load balancing, security, Java deployment, observability, and cost control. This project in the **Capstone Projects** chapter requires connecting those capabilities into **a working, verifiable, and deliverable Spring Boot service** on Alibaba Cloud.

**Problem statement:** deploy `orders-api`, a minimal HTTP API for creating and viewing orders:

- **Two Linux ECS instances** across **two availability zones** in the same region/VPC, each running the same Spring Boot JAR via `systemd`.
- An internet-facing **Application Load Balancer (ALB)** receiving HTTPS on port 443 and forwarding over the VPC network to ECS backends on port 8080.
- **ApsaraDB RDS for MySQL** storing the `orders` table and idempotency keys, with no public database endpoint exposed.
- **Security Groups, RDS IP whitelists, and RAM** restricting permissions, traffic sources, and data flows.
- **CloudMonitor/ARMS/SLS** (as supported by the environment) providing logs, metrics, alerts, and evidence of stable operation.
- **Per-host deployment, healthy target verification, single-ECS failure testing, rollback, and cleanup procedures**.

The goal is not merely a screenshot showing "ECS Running." The system must prove that an HTTPS request from a client passes through the ALB, is processed by **one of the two ECS instances**, and reads/writes data accurately on **private RDS**. When one ECS instance is removed from the server group or stopped for maintenance, the remaining ECS instance continues serving within the test SLO bounds.

### 1.1. Learning Outcomes

Upon completion, you will be able to:

1. Design a **multi-zone VPC/vSwitch, internet-facing ALB, private ECS, and private RDS** topology with clear network flows.
2. Grant **RAM roles, Security Groups, whitelists, and database accounts** following the principle of least privilege.
3. Write a Spring Boot API with **JDBC, validation, idempotency keys, and health endpoints**.
4. Package a **versioned/checksummed JAR**, transfer the artifact securely to ECS, and manage it with `systemd`.
5. Configure an **ALB server group, HTTP health check, HTTPS listener, and DNS/certificate**.
6. Verify ECS→RDS connectivity, ALB→ECS forwarding, traffic distribution across host A/B, and retries not creating duplicate orders.
7. Execute **rolling deployment, fault injection, rollback, observability checks, cost control, and lab cleanup**.
8. Deliver an **architecture diagram, source code, manifests/scripts, test evidence, cost estimate, runbook, and report**.

### 1.2. Scope and Limitations

This is an **ECS/ALB/RDS capstone**, not an ACK, Kubernetes, container orchestrator, or serverless deployment lesson. The sole transactional data store in this lesson is RDS MySQL; OSS, ApsaraMQ, CI/CD, and Terraform/ROS can be added once the core path passes.

**The examples use hypothetical figures**, region `ap-southeast-1`, CIDR `10.20.0.0/16`, placeholder domains such as `orders.example.invalid`, and illustrative pricing. No real cloud resources are automatically created by this lesson content. Commands that modify infrastructure, databases, or run tests must only be executed in an **authorized lab account**; in production, change reviews, backups, approvals, and a rollback plan are mandatory.

## 2. Output Requirements and Success Criteria

### 2.1. Functional Requirements

The API has two mandatory endpoints:

| API | Behavior | Verification Criterion |
| --- | --- | --- |
| `POST /api/orders` | Accepts `customerRef` and `amountCents`, uses the `Idempotency-Key` header, writes to RDS | Replaying with the same key and payload returns the **same order ID** without creating a second record. |
| `GET /api/orders/{id}` | Looks up an order stored in RDS | After creating via ECS A, it can still be read via ECS B. |

`GET /actuator/health/readiness` is used for the ALB health check; `GET /actuator/health/liveness` helps inspect process state. The demo API **does not process real payments**, stores no PII, and **lacks end-user authentication/authorization**. Therefore, use only **test accounts and synthetic data**; before exposing broadly, add authentication, tenant isolation, rate limiting/WAF, and a threat model before accepting real orders.

### 2.2. Non-Functional Requirements

| Requirement | Illustrative Lab Target | How to Measure |
| --- | --- | --- |
| Availability | Two healthy ECS instances across two AZs under normal operation | ALB server group + instance/zone map. |
| Single-host loss | Continues reading/creating orders via the remaining ECS, possibly with a brief error window during failover | Drain/stop one backend in a controlled manner and measure error/time window. |
| Latency | p95 `GET /api/orders/{id}` under 300 ms at defined test load | Load test from a fixed client source; compare against baseline. |
| Correctness | One order per idempotency key+payload | SQL count and response IDs during concurrent/retry tests. |
| Database security | RDS has internal endpoint only; never open `0.0.0.0/0` | RDS network + whitelist + access review. |
| Exposure | Clients connect only to HTTPS ALB:443; port 8080 is not public | SG review, test from Internet and VPC. |
| Rollback | Can revert JAR on each host back to a known-good version | Deploy an intentionally faulty v2, then revert to v1. |
| Observability | App logs, ALB health, RDS metrics, and test alert | Dashboard/log links + test alert delivery. |
| Cost | Upfront estimate, actual spend tracking, and cleanup | Bill/Cost Analysis and post-lab inventory. |

**300 ms p95 is a learning target**, not an Alibaba Cloud SLA. Valid comparisons require stating request volume, concurrency, payload, client location, measurement window, and error-exclusion rules.

### 2.3. Submission Package

- Architecture diagram showing **VPC, region, zones, vSwitches, SGs, and traffic paths**.
- Spring Boot source code, build config, versioned SQL migrations, and unit/integration tests.
- Resource inventory, RAM permissions, **redacted** SG/whitelist configs, and routing plan.
- Step-by-step guide: build → transfer artifact → start service → register ALB → verify.
- Test results: functional, idempotency, dual-backend distribution, single-backend failure, rollback, and database backup/restore.
- Dashboards/alerts, cost report, **Go/No-Go** report, open risks, and cleanup plan.

## 3. Target Architecture and Trust Boundaries

```mermaid
flowchart TB
    U["Test User<br/>HTTPS orders.example.invalid"] --> D["DNS record<br/>ALB public DNS"]
    D --> A["Internet-facing ALB<br/>HTTPS listener :443<br/>TLS certificate + SG-ALB"]

    subgraph VPC["VPC 10.20.0.0/16 — ap-southeast-1"]
      subgraph ZA["Zone A"]
        FA["ALB vSwitch A<br/>10.20.0.0/24"]
        EA["App vSwitch A<br/>ECS A 10.20.10.10:8080"]
      end
      subgraph ZB["Zone B"]
        FB["ALB vSwitch B<br/>10.20.1.0/24"]
        EB["App vSwitch B<br/>ECS B 10.20.11.10:8080"]
      end
      RD["RDS MySQL HA<br/>internal endpoint :3306<br/>Private access only"]
      MG["Bastion / VPN / Workbench<br/>Cloud Assistant"]
      EA -->|"JDBC TLS / DB account"| RD
      EB -->|"JDBC TLS / DB account"| RD
      MG -. "Admin channel only" .-> EA
      MG -. "Admin channel only" .-> EB
    end
    A -->|"Server group, backend :8080"| EA
    A -->|"Server group, backend :8080"| EB
    A -. "Health check /readiness" .-> EA
    A -. "Health check /readiness" .-> EB
    EA -. "Metrics / logs" .-> O["CloudMonitor / ARMS / SLS"]
    EB -. "Metrics / logs" .-> O
    RD -. "Database metrics" .-> O
```

**Do not equate a public ALB with public ECS instances.** An Alibaba Cloud internet-facing ALB accepts traffic via public EIP/DNS at the ALB layer and forwards to **private backend ECS IPs**. Backend ECS instances **do not need public IPv4 addresses**. Multi-AZ ALB requires appropriate vSwitches and incurs EIP, LCU, and data transfer charges depending on edition and billing. See [ALB instance creation](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances).

### 3.1. Resources and CIDR Planning

| Component | Lab Example | Notes |
| --- | --- | --- |
| Region | `ap-southeast-1` | Pick a region with matching ALB/RDS/ECS SKUs; Zone A/B are logical labels, not literal AZ names. |
| VPC | `10.20.0.0/16` | Avoid CIDR overlap with VPN/on-prem if connecting hybrid networks. |
| ALB vSwitch A/B | `10.20.0.0/24`, `10.20.1.0/24` | One vSwitch per zone; leave enough IPs for ALB scaling. |
| ECS app vSwitch A/B | `10.20.10.0/24`, `10.20.11.0/24` | Two ECS instances with *illustrative* private IPs `10.20.10.10` and `10.20.11.10`. |
| ECS instances | 2 × Linux x86_64, 2 vCPU/4 GiB or type sized after capacity test | One host per AZ, ESSD system disk, time sync, Java 17+. |
| ALB | Internet-facing, at least 2 zones, server group ECS:8080 | Public DNS and HTTPS cert; backend health active. |
| RDS | MySQL 8.0, HA/multi-zone where supported by edition/region | Same account/region/VPC, private endpoint/whitelist. |
| SG-ALB | Client ingress HTTPS 443 | Admin traffic does not pass through ALB. |
| SG-ECS-App | Backend ingress 8080 from ALB path; 22 from admin path | Never expose 22/8080 to the Internet. |
| RDS whitelist | Two private ECS `/32` IPs or appropriate RDS SG association | Avoid opening the entire VPC CIDR unnecessarily. |
| Admin access | VPN/bastion/Workbench/Session Manager | Lab uses least privilege and audit; no public SSH needed. |
| Outbound | Dedicated NAT/SNAT if ECS must download packages directly | Incurs cost; can be avoided with golden images and internal artifact buckets. |

**Per 2026 ALB documentation**, an ALB requires at least two zones in multi-AZ regions, and each ALB vSwitch must have a broad enough IP range for ALB scaling. For an Internet-facing ALB, per-zone EIPs also incur charges; do not assume only one EIP or zero cost. See [ALB instance prerequisites](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances).

### 3.2. Choosing RDS HA and Understanding Its Limits

RDS **High-availability Edition** provides primary/standby according to the product topology. This reduces single-DB-host risk but does not turn two application hosts into a **multi-region** system. RDS can still experience a **brief connection interruption** during maintenance or failover; applications must use the **internal endpoint**, a connection pool, and controlled retries for idempotent operations. RPO/RTO must be defined and **tested via restore drills**, not assumed from the "HA" label.

If the lab budget is tight, **RDS Basic Edition** can be used to demonstrate connectivity; **explicitly mark that DB HA criteria are not met** and do not claim the architecture is production-ready. All remaining cost and capability limitations must be recorded in the report.

### 3.3. Responsibility Model

| Owner | Responsibilities |
| --- | --- |
| Dev/API | Source code, schema, validation, API correctness, latency, logs, error handling. |
| Platform/SRE | VPC/ALB/ECS, deployment, health, rollback, alarms, on-call. |
| DBA/data | RDS accounts/whitelist, backup/restore, SQL/indexes, recovery objectives. |
| Security | RAM/SG, TLS, secret handling, auditing, findings, least privilege. |
| FinOps | Budgets, tags, cost estimates, resource cleanup, and realized spend. |
| Business reviewer | Confirms use cases, synthetic data, and success criteria. |

In a lab, one person may hold multiple roles, yet each decision still needs **evidence** so someone else can reproduce and evaluate it.

## 4. Pre-Checks: Account, Region, Quotas, and Costs

### 4.1. Pre-Provisioning Checklist

1. Have an Alibaba Cloud account/subaccount authorized for ECS, VPC, ALB, RDS, RAM, KMS (if used), CloudMonitor, and SLS; enable MFA and avoid using **root AccessKeys**.
2. Choose a region supporting **at least 2 ALB AZs, available ECS instance types, and RDS MySQL** in the required edition.
3. Check **quotas for ECS, EIP, ALB, elastic IPs, disks, security groups**, and vSwitches; new accounts may have low limits.
4. Confirm a **controlled DNS domain** and valid TLS certificate for HTTPS; do not use `example.invalid` in real deployments.
5. Define a secure admin channel: VPN, bastion, ECS Workbench/Session Manager, or Cloud Assistant. If ECS has no public IP, do not promise direct `scp` from a laptop on the public Internet.
6. Set a budget and billing owner; remember **ECS compute/system disks, RDS/backups, ALB/EIPs, network/NAT, and log storage** can all incur charges.
7. Prepare synthetic datasets and demo accounts; **never use PII, real payment accounts, or production credentials**.
8. Plan post-lab resource deletion, especially EIPs, ALBs, test RDS instances, backup snapshots, and NAT Gateways.

### 4.2. Verification Gates

| Gate | Pass Condition | If Failed |
| --- | --- | --- |
| G0 — Authorization | Lab account/region/budget approved | Do not create resources; escalate blocker to owner. |
| G1 — Network | VPC/vSwitch/SG/RDS internal routing clear and private | Fix CIDR/topology before installing Java. |
| G2 — Data | RDS reachable privately, dedicated DB account, table exists | Do not register app with ALB while DB fails. |
| G3 — Compute | Both ECS hosts run the exact JAR and pass local health | Do not register unhealthy backends in server group. |
| G4 — Edge | HTTPS ALB succeeds, all targets healthy | Check listener/SG/health/source IP. |
| G5 — Reliability | Failover test, idempotency, rollback, and logs pass | Record No-Go or lab limitations; do not claim HA. |
| G6 — Cost/cleanup | Cost review completed, test resources cleaned up after acceptance | Cannot close the capstone. |

## 5. VPC/vSwitch Deployment and Network Tiering Principles

### 5.1. Creating the VPC and Four Illustrative vSwitches

In **VPC Console → VPCs → Create VPC**:

1. Select the approved region.
2. Set the VPC CIDR to `10.20.0.0/16` if it does not overlap existing networks.
3. Create two **ALB vSwitches** across two zones and two corresponding **app vSwitches** using the CIDRs in Section 3.1.
4. Inspect the default VPC route table and design egress. A VPC does not automatically grant outbound Internet access to private ECS instances just because a public ALB exists.
5. Attach tags `project=orders-capstone`, `env=lab`, `owner=...`, and `expiresAt=...` per policy.

If packages must be installed directly on private hosts, either use **NAT Gateway + SNAT** for controlled egress (incurs fees) or prepare golden images and artifacts through an approved internal channel. **SNAT does not open inbound SSH.** Inbound admin access should go through VPN/Workbench/Session Manager, not a public DNAT rule created just for the lab.

### 5.2. Network Flows Required for Acceptance

| Flow | Source | Destination | Port | Purpose |
| --- | --- | --- | --- | --- |
| User → ALB | Authorized Internet clients | ALB public DNS/EIP | TCP 443 | HTTPS API. |
| ALB → ECS | Valid ALB local/backend source IPs | ECS A/B private IPs | TCP 8080 | Forwarding + health checks. |
| Admin → ECS | Bastion/VPN/management service | ECS private IP | TCP 22 or supported admin channel | Deployment/debugging. |
| ECS → RDS | ECS A/B private IPs | RDS internal endpoint | TCP 3306 | JDBC TLS. |
| ECS → logging/secrets | ECS role + allowed VPC/public endpoint | SLS/ARMS/KMS endpoints | Product HTTPS/agent ports | Logs/telemetry/secret retrieval. |
| ECS → packages | If installing over Internet | Repositories | HTTPS 443 | NAT/SNAT **only when needed**. |

**No "Internet → ECS:8080" or "Internet → RDS:3306" flow may exist.** If tests show those ports are directly reachable, fix Security Group/endpoint exposure before passing G1.

## 6. Network Security: Security Groups, ALB, and RDS Whitelist

### 6.1. Clearly Scoped Security Groups

| SG | Allowed Inbound | Outbound Considerations |
| --- | --- | --- |
| `SG-ALB` | TCP 443 from intended clients. Public services may allow Internet, but require WAF/auth/rate limits before handling real data. | Backend TCP 8080 and required flows per SG/ALB edition. |
| `SG-ECS-App` | TCP 8080 **only from actual ALB source IPs/CIDRs**, TCP 22 only from bastion/VPN if SSH is used. | RDS TCP 3306, monitoring/secrets, DNS/egress per policy. |
| `SG-Admin` (if bastion exists) | SSH from specific admin IP ranges | Private SSH to ECS or approved management channel. |

An important detail in 2026 ALB documentation: **upgraded ALB instances** use **Local IPs within the ALB vSwitch CIDR** for backend traffic and health checks; **non-upgraded ALB instances** may use source `100.64.0.0/10`. Check the **actual Local IP/source** in the ALB console before writing allow rules rather than guessing the ALB's public EIP. If backends are blocked by iptables/SG, health checks will fail even when the application is listening. [ALB health check troubleshooting](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).

Never open `0.0.0.0/0` for SSH/8080 just to make health checks pass. Security Groups are **stateful**, whereas vSwitch Network ACLs (if enabled) are **stateless**, so inspect **both directions and ephemeral return ports** when using NACLs.

### 6.2. RDS: Private Endpoint and Whitelist

Create RDS for MySQL in the **same Alibaba Cloud account, region, and VPC** as ECS to use the internal endpoint. RDS documentation (October 2026) requires verifying **the instance is running, the database/account exists, and the whitelist includes the private ECS IPs**. [RDS internal connection](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance).

Steps:

1. In the RDS Console, note the **internal endpoint and port** (typically 3306, though you must read the actual value); do not request a public endpoint.
2. Create a whitelist group allowing only `10.20.10.10/32` and `10.20.11.10/32` matching the **actual** ECS A/B private IPs, or associate the **ECS security group** with RDS if supported by the engine/edition. You do not need to enable both mechanisms.
3. If RDS uses enhanced whitelist mode, choose the **VPC-type group** for private connections; misconfiguring a Classic group can cause failures.
4. Avoid `0.0.0.0/0`: it defeats source filtering. If ECS IPs change over their lifecycle, update the whitelist via approved automation or use appropriate SG associations.
5. Test **from each ECS instance** using a TCP check and query with an authorized account. In the RDS Console, Data Management (DMS) can initialize schemas without requiring a public endpoint.

Keep in mind: **both RDS whitelists and RDS SG associations can take effect**, each expanding the allowed set of ECS hosts; do not attach an overly broad SG thinking a `/32` whitelist still restricts it. [RDS IP whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance), [RDS SG association](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group).

### 6.3. RAM and Credential Protection

- Grant permissions to create/modify VPC/ALB/ECS/RDS via **dedicated roles** with least privilege; never use RAM root AccessKeys.
- ECS can use an **instance RAM role/STS** to fetch OSS artifacts or KMS Secrets Manager entries within resource scope instead of baking static credentials into JARs.
- RDS **database usernames/passwords are separate from RAM credentials**; the app connects to MySQL using a dedicated least-privilege SQL account.
- **Separate the migration/schema account** from the API runtime account. Never grant DDL/`ALL PRIVILEGES` to `orders_app` just because a lab lacks a migration workflow.
- In real deployments, retrieve passwords from **KMS Secrets Manager** or an approved secret injection mechanism; never commit them to Git, images, plaintext IaC variables, logs, or shell history.
- Enable **ActionTrail** to audit SG/whitelist/secret/RAM changes, enforce MFA, and conduct periodic reviews.

## 7. Provisioning ECS and RDS in Error-Reducing Order

### 7.1. Two Linux ECS Instances

In **ECS Console → Instances → Create Instance**:

1. Select the created region/VPC; place ECS A in Zone A's app vSwitch and ECS B in Zone B's app vSwitch.
2. Pick Alibaba Cloud Linux or Ubuntu LTS compatible with Java 17+, 64-bit OS, sized for lab load with stock in both zones.
3. **Do not assign public IPv4 addresses** to the two ECS instances in the target design; administer them over private VPN/bastion/Workbench/Cloud Assistant.
4. Attach `SG-ECS-App`; attach a **RAM instance role** if reading artifacts/secrets and avoid static RAM AccessKeys.
5. Provision enough disk for the OS, JVM, temporary files, and log buffering; set clear OS hostnames like `orders-ecs-a` and `orders-ecs-b`.
6. Enable CloudMonitor, time synchronization, and a patch baseline; record actual private IPs and AZ mappings.
7. Verify login over the **authorized admin channel** rather than starting by opening public inbound SSH.

If Java must be installed from package repositories, ensure egress via an **approved NAT/SNAT** or use a pre-baked Java image. Hosts without outbound access cannot fetch dependencies/packages; **ALB is not a NAT Gateway**.

### 7.2. Creating RDS MySQL and the Database

In **RDS Console → Create Instance**:

1. Choose MySQL 8.0 in the matching region and VPC as ECS; choose HA Edition if the rubric requires HA database availability.
2. Size the instance and disk for budget and load tests; enable **backups** and encryption per edition/policy.
3. Keep the DB on the private network; do not request a public endpoint.
4. Create database `orders` with `utf8mb4` and appropriate owner/migrator permissions.
5. Create `orders_app` with only **SELECT, INSERT, UPDATE, DELETE** on the required tables/schemas.
6. Configure the whitelist/SG association for the two private ECS IPs and record the internal endpoint.
7. Use DMS or an approved DBA channel to run the SQL schema in Section 9, then test querying from ECS.

Note that **HA Edition** still differs from Basic in cost and failure limits; document the rationale for your choice rather than simply stating "RDS has HA enabled so every failure recovers automatically."

## 8. Spring Boot Application Design and API Contract

### 8.1. Recommended Source Structure

```text
orders-api/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   └── OrdersController.java
│   │   └── resources/
│   │       └── application.yml
│   └── test/java/com/example/orders/
│       └── OrdersControllerTest.java  # Add tests yourself
└── docs/
    ├── architecture.md
    ├── runbook.md
    └── evidence.md
```

This is an **illustrative structure**, not a requirement to generate these files inside the lesson repository. In the actual lab, learners implement the source files in their own project workspace. **Java 17** is a sensible baseline for Spring Boot 3.x; choose an organization-supported Spring Boot 3.x release rather than blindly copying the newest patch when tooling and drivers have not been verified.

### 8.2. Maven Build File

The example `pom.xml` uses **Spring Boot 3.5.8** as an illustrative version. Before creating a real project, check available versions and security policies at [Spring Initializr](https://start.spring.io/) or your organization's BOM; this does not assert that 3.5.8 is the latest release as of November 2026.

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
        <version>3.5.8</version>
        <relativePath/>
    </parent>
    <groupId>com.example</groupId>
    <artifactId>orders-api</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-jdbc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>com.mysql</groupId>
            <artifactId>mysql-connector-j</artifactId>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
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

**Maven dependency versions** for Spring JDBC, Tomcat, validation, and MySQL Connector/J are managed by the BOM; avoid declaring arbitrary mismatched versions. After locking the final version, run SCA/vulnerability scanning and record the BOM/build checksum for reproducibility.

### 8.3. Main Application Class

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

### 8.4. Controller with JDBC and Idempotency

The goal is minimal-dependency code that still proves shared database state across two ECS hosts. The controller creates an order with **an atomic INSERT using a unique key**, then queries back by the same idempotency key. If the key was already used with a different payload, it returns `409 Conflict`. For multi-tenant data, bind an **authenticated tenant ID** into the unique key and enforce read authorization; the demo below assumes a **single test tenant**.

```java
package com.example.orders;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/orders")
public class OrdersController {
    private final JdbcTemplate jdbc;

    public OrdersController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record CreateOrderRequest(
            @NotBlank @Size(max = 128) String customerRef,
            @Positive long amountCents) { }

    public record OrderView(
            long id,
            String customerRef,
            long amountCents,
            String status) { }

    @PostMapping
    public ResponseEntity<OrderView> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {

        if (!key.matches("[A-Za-z0-9_-]{8,80}")) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid idempotency key");
        }

        // The UNIQUE constraint in RDS prevents concurrent duplicates.
        // An existing key does not create a second order.
        jdbc.update("""
                INSERT INTO orders
                    (idempotency_key, customer_ref, amount_cents, status)
                VALUES (?, ?, ?, 'CREATED')
                ON DUPLICATE KEY UPDATE id = id
                """, key, request.customerRef(), request.amountCents());

        OrderView stored = findByKey(key);
        if (!stored.customerRef().equals(request.customerRef())
                || stored.amountCents() != request.amountCents()) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "Idempotency key reused with another payload");
        }

        // For simplicity the demo returns 200 for both first and repeat calls.
        return ResponseEntity.ok(stored);
    }

    @GetMapping("/{id}")
    public OrderView get(@PathVariable long id) {
        try {
            return jdbc.queryForObject("""
                    SELECT id, customer_ref, amount_cents, status
                    FROM orders WHERE id = ?
                    """,
                    (rs, rowNum) -> new OrderView(
                            rs.getLong("id"),
                            rs.getString("customer_ref"),
                            rs.getLong("amount_cents"),
                            rs.getString("status")),
                    id);
        } catch (EmptyResultDataAccessException ex) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Order not found");
        }
    }

    private OrderView findByKey(String key) {
        return jdbc.queryForObject("""
                SELECT id, customer_ref, amount_cents, status
                FROM orders WHERE idempotency_key = ?
                """,
                (rs, rowNum) -> new OrderView(
                        rs.getLong("id"),
                        rs.getString("customer_ref"),
                        rs.getLong("amount_cents"),
                        rs.getString("status")),
                key);
    }
}
```

**Why does this code use a SQL INSERT instead of `synchronized`?** Each ECS instance runs its own JVM. A Java lock on ECS A cannot stop ECS B from creating a duplicate order. The **UNIQUE constraint** in RDS enforces the invariant when two concurrent requests hit both hosts. `ON DUPLICATE KEY UPDATE id=id` is a MySQL demo technique to ignore duplicate-key inserts without creating a new row; it still incurs locking, requires UPDATE privileges, and performs a write check. Comparing the payload prevents improper key reuse. Production APIs also need TTL/retention for idempotency records, authenticated tenant keys, and transactions/outbox patterns if multiple steps or external side effects exist.

**Limitations of the example:** no customer authentication, rate limiting, PII protection, or payment integration. `customerRef` is a synthetic ID—do not store real customer names or phone numbers. Allowing unauthenticated public Internet users to call `GET /api/orders/{id}` would be a **data access vulnerability**; in the lab, restrict access to authorized testers and use synthetic data. Production extensions require Spring Security and ownership authorization checks.

## 9. Creating the Database Schema, Accounts, and Data Contract

### 9.1. Minimal SQL Migration

Use **DMS or an approved migration job** running with a **schema-migrator** account, never the runtime account. Example for MySQL 8.0 after creating the `orders` database:

```sql
CREATE TABLE IF NOT EXISTS orders (
    id               BIGINT NOT NULL AUTO_INCREMENT,
    idempotency_key  VARCHAR(80) NOT NULL,
    customer_ref     VARCHAR(128) NOT NULL,
    amount_cents     BIGINT NOT NULL,
    status           VARCHAR(24) NOT NULL DEFAULT 'CREATED',
    created_at       TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT uq_orders_idempotency UNIQUE (idempotency_key),
    KEY idx_orders_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

**Prefer** placing the schema into a reviewed migration file (Flyway `V1__create_orders.sql` or Liquibase) and running it once during a migration stage before deployment, with an owner, backup, and rollback plan; `CREATE TABLE IF NOT EXISTS` only helps bootstrap and does not replace schema versioning. If running auto-migrations across multiple ECS instances at startup, verify locking and version compatibility so two app versions do not race on DDL.

### 9.2. Least-Privilege Runtime DB User

Create `orders_app` in the RDS Console per your DB account policy. SQL privileges needed by the API:

| Privilege | Purpose | Grant to Runtime? |
| --- | --- | --- |
| `SELECT` | Read order by ID/idempotency key | Yes |
| `INSERT` | Create order | Yes |
| `UPDATE` | Supports `ON DUPLICATE KEY UPDATE` and status updates | Yes |
| `DELETE` | Unused in demo | **No**, unless business-required and audited |
| `CREATE/ALTER/DROP/GRANT` | Schema migration/admin | **No** |
| RDS full admin | Instance/backup/user management | **No** |

If using `ON DUPLICATE KEY UPDATE`, the database user needs the corresponding privileges; verify with the real DB account. **Never** include raw passwords in SQL migration logs, sample code, command-line arguments, or submitted documentation. Provide credentials via a secrets manager at runtime.

### 9.3. Verifying Data Before Running the Application

Using DMS or a connection from an authorized test ECS host:

```sql
USE orders;
SHOW TABLES;
SHOW CREATE TABLE orders;

-- After the API creates orders in the lab:
SELECT id, idempotency_key, customer_ref, amount_cents, status
FROM orders
ORDER BY id DESC
LIMIT 10;

-- A key must never appear in more than one row:
SELECT idempotency_key, COUNT(*) AS total
FROM orders
GROUP BY idempotency_key
HAVING COUNT(*) > 1;
```

The final query must return **zero rows**, and the unique index provides stronger proof than any sequential test script. On large databases, full-table `GROUP BY` queries are unsuitable for production; rely on keyed queries, unique constraints, and monitoring.

## 10. Configuring Spring Boot to Run Safely on ECS

### 10.1. `src/main/resources/application.yml`

```yaml
server:
  address: 0.0.0.0
  port: 8080
  shutdown: graceful

spring:
  application:
    name: orders-api
  lifecycle:
    timeout-per-shutdown-phase: 25s
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}
    hikari:
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000

management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
```

**Environment variables are injected at runtime**; never commit passwords into source code. `server.address: 0.0.0.0` binds Spring Boot TCP on all IPv4 interfaces in the guest OS; **SGs + host firewalls** must restrict port 8080 to the ALB, because binding is **not** a standalone security control.

For MySQL Connector/J 8+ JDBC, use a URL such as:

```text
jdbc:mysql://<rds-internal-endpoint>:3306/orders?sslMode=VERIFY_IDENTITY&connectionTimeZone=UTC
```

Only use `sslMode=VERIFY_IDENTITY` after checking the **CA truststore and hostname** of the RDS certificate; if the TLS handshake fails, fix the truststore, certificate, or endpoint per provider guidance rather than switching to `useSSL=false` or `trustServerCertificate=true` to bypass errors in production.

### 10.2. Health Endpoints and Their Limits

- `/actuator/health/liveness`: indicates whether the process is alive enough to keep running. **Do not force full ECS restarts** just because RDS has a transient blip.
- `/actuator/health/readiness`: readiness state telling the load balancer when to send traffic after startup. In Spring Boot, the readiness probe **does not automatically verify the DB in every configuration**.
- `/actuator/health`: aggregate endpoint that may include the database health check and return `503` when the DB is down. Distinguish this from **HTTP service alive**.

In the **capstone**, the ALB health check can target `/actuator/health/readiness` to confirm the app has started and is listening. In parallel, configure **separate alerts for RDS and business APIs** rather than relying on a single readiness probe as proof that the database and ordering flow work. If an organization ties readiness to RDS, design carefully to avoid marking **all targets unhealthy** during a DB outage; per ALB documentation, when all backends fail health checks, ALB exhibits **fail-open behavior** and may continue forwarding requests. [ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

### 10.3. Sizing the Connection Pool Across ECS Instances

Two ECS hosts each with `maximum-pool-size=8` can open **16 DB connections** from the API alone, excluding DBA/DMS, migrations, and other services. Scaling from 2 to 10 ECS hosts raises the ceiling to 80. Do not blindly enlarge the Hikari pool when the API slows down due to query locks; inspect RDS active connections, slow SQL, wait/IOPS, and ALB p99. Every replica should connect via the **internal DNS endpoint**, never a pinned RDS IP, because IPs can change during maintenance or failover.

## 11. Building, Testing, and Verifying the Artifact

### 11.1. Building in CI or a Trusted Development Machine

```bash
# Run at the project root with matching Java 17+ / Maven:
java -version
mvn -version

# Build with tests enabled; never skipTests on release paths.
# Maven verify includes package lifecycle and Spring Boot repackaging:
mvn clean verify

# Record SHA-256 in the release manifest rather than relying on mutable filenames:
sha256sum target/orders-api-0.0.1-SNAPSHOT.jar
```

For production CI, use a **verified Maven Wrapper**, pin JDK/plugin dependencies, run SCA/secret scans, and store an SBOM and artifact checksum; never put Maven or unvetted source code onto production ECS hosts to compile ad hoc. A lab can build locally, but production pipelines should build **once** and deploy the **exact same binary** to both backends.

### 11.2. Required Unit and Integration Tests

| Test Name | Condition |
| --- | --- |
| Request validation | `amountCents <= 0` or blank `customerRef` returns 400. |
| New order | Valid key creates and reads back the order. |
| Retry idempotency | Two requests with same key/payload return same ID; DB row count = 1. |
| Key conflict | Same key with different payload returns 409; data unchanged. |
| Concurrency | 10–20 concurrent requests with same key across two replicas create one order. |
| DB unavailable | App returns controlled error; logs print no passwords or raw JDBC secrets. |
| HTTP health | Readiness transitions accurately on startup/shutdown; ALB does not route too early. |
| Artifact parity | SHA-256 of JARs on ECS A and B match for the same release. |

Unit tests may mock `JdbcTemplate` for validation logic; **integration tests must use real MySQL semantics** (e.g., MySQL Testcontainers in CI or test RDS) because H2 differs from MySQL on `ON DUPLICATE KEY UPDATE`, locking, and index behavior. Never run write-heavy load tests against production RDS.

### 11.3. Simple Release Manifest

```yaml
release:
  service: orders-api
  version: "0.0.1"
  gitCommit: "<approved-commit-sha>"
  artifactName: orders-api-0.0.1-SNAPSHOT.jar
  sha256: "<actual-sha256-from-build>"
  javaVersion: "17"
  dbSchemaVersion: "V1"
  deploymentTarget: "ECS-A-and-ECS-B"
  approvedBy: "<release-role>"
```

Never put passwords, access tokens, sensitive secret names with values, or account root keys in the release manifest. For production, artifact signing (Sigstore/attestation), supply-chain provenance, and a controlled artifact repository are essential extensions.

## 12. Preparing Linux ECS and Installing the Java Runtime

### 12.1. Connecting via an Authorized Admin Path

By default, neither ECS instance **has a public IP**. Log in via one of the approved options:

- **Workbench/Session Manager/Cloud Assistant** when ECS, RAM roles, and the agent meet prerequisites.
- **VPN or bastion** inside the VPC, SSHing to the **private IP**. The bastion has its own SG, authentication/MFA, and auditing.
- **Never** attach an EIP and open TCP 22 to the Internet just to `scp` a JAR faster.

**Cloud Assistant** can run OS commands on Running ECS hosts without SSH login, subject to Cloud Assistant Agent health, RAM permissions, and tool limits; never paste secrets directly into command scripts that end up in command logs. See [Send remote commands](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands).

### 12.2. Installing Java and Creating the Service User

On **each ECS host** (via an authorized admin channel):

```bash
# Example for Alibaba Cloud Linux / dnf-based distros; on Ubuntu use apt
# and the corresponding OpenJDK package. Requires network to repo or standard image.
sudo dnf install -y java-17-openjdk-headless
java -version

# System user without login shell:
sudo useradd --system --home-dir /opt/orders-api --shell /sbin/nologin orders

# Separate release, config, and runtime directories:
sudo install -d -o orders -g orders -m 0750 /opt/orders-api/releases
sudo install -d -o orders -g orders -m 0750 /var/lib/orders-api
sudo install -d -o root -g root -m 0750 /etc/orders-api
```

If user `orders` already exists, do not re-run `useradd`. On Ubuntu/Debian, `/usr/sbin/nologin` may be the right path; adjust to your OS image. **Never run the Java service as root.** If using a hardened image or another Java runtime, verify `java -version` and `/usr/bin/java` before writing the unit file.

### 12.3. Where to Place Runtime Database Credentials

To practice `systemd EnvironmentFile`, an isolated lab may provide the password via a root-owned `0600` file:

```bash
# Readable only by root; perform on each test ECS:
sudo install -m 0600 -o root -g root /dev/null \
  /etc/orders-api/orders-api.env

# Edit with an approved editor; never echo passwords into shell history:
sudoedit /etc/orders-api/orders-api.env
```

File contents follow this **variable template**—do not copy placeholders as real passwords:

```dotenv
SPRING_DATASOURCE_URL=jdbc:mysql://<RDS_INTERNAL_HOST>:3306/orders?sslMode=VERIFY_IDENTITY&connectionTimeZone=UTC
SPRING_DATASOURCE_USERNAME=orders_app
SPRING_DATASOURCE_PASSWORD=<INJECT_FROM_APPROVED_SECRET_CHANNEL>
```

For **production**, use **KMS Secrets Manager + ECS RAM instance role** as the secret source with an approved secure injection/rotation mechanism (agent/sidecar/client SDK/secure file). A root-owned env file is still a **plaintext secret on disk**, exposed to root access, image snapshots, and backups; do not treat `chmod 600` as a complete secret management solution. Avoid printing `/etc/orders-api/orders-api.env`, `systemctl show ... Environment`, or process environment dumps into logs or tickets.

**Never pass raw passwords in `ExecStart` or `java -Dspring.datasource.password=...`**: command-line arguments can leak via process lists and monitoring tools. If the DB password is rotated, plan Hikari pool refresh/new connections and verify operation post-rotation.

## 13. Transferring the Same Artifact to ECS A/B

### 13.1. Deployment Options

| Method | Best Suited For | Notes |
| --- | --- | --- |
| **SFTP/SCP via VPN/bastion** | Simple labs with authorized private connectivity | Verify SSH host keys, file permissions, checksums; cannot copy directly from Internet to private IPs without a route. |
| **OSS private artifact bucket + instance RAM role** | CI/CD/production, many hosts, immutable artifacts | RAM role grants only `oss:GetObject` on release prefix; verify signatures/checksums, download via OSS internal endpoint if supported. |
| **Image baking** | Large ECS fleets needing standard runtimes and fast rollback | Build golden images with Java/agents; never bake secrets into images. |

If using OSS, upload only **built/tested/scanned JARs** to a private bucket and let hosts **read only the target object key/version** via their RAM instance role. Never copy long-lived AccessKeys onto hosts. OSS requests/storage and KMS may incur separate charges. This is an optional extension; a lab may use SCP over a private VPN to focus on ALB/RDS.

### 13.2. Example Transfer Over SSH/VPN

From an admin host **with private connectivity to both ECS instances**:

```bash
# Replace user/hosts and JAR path with your lab values.
# Verify host keys in known_hosts; never disable StrictHostKeyChecking.
scp -i ~/.ssh/orders-lab -o StrictHostKeyChecking=yes \
  target/orders-api-0.0.1-SNAPSHOT.jar \
  ops@10.20.10.10:/tmp/orders-api-0.0.1.jar

scp -i ~/.ssh/orders-lab -o StrictHostKeyChecking=yes \
  target/orders-api-0.0.1-SNAPSHOT.jar \
  ops@10.20.11.10:/tmp/orders-api-0.0.1.jar
```

After copying, on each ECS host:

```bash
# Verify hash against the release manifest before installing:
sha256sum /tmp/orders-api-0.0.1.jar

# Only if checksum matches:
sudo install -o orders -g orders -m 0640 \
  /tmp/orders-api-0.0.1.jar \
  /opt/orders-api/releases/orders-api-0.0.1.jar

# Symlink current => immutable release:
sudo ln -s /opt/orders-api/releases/orders-api-0.0.1.jar \
  /opt/orders-api/current.new
sudo mv -Tf /opt/orders-api/current.new /opt/orders-api/current.jar

# Remove temp file once unused (after verifying hash):
rm -f /tmp/orders-api-0.0.1.jar
```

Paths and users are **examples**. `ln -s` fails if `current.new` remains from a prior run; inspect and clean up the **specific temp file** per runbook rather than deleting the `releases` directory. `mv -Tf` uses GNU coreutils on Linux to swap the symlink **atomically at the filesystem level** when on the same filesystem. In production, retain at least the last few JAR versions and manifests for rollback with defined retention and ownership.

**Checksum parity:** both ECS A and B must have the exact same SHA-256 for a release. If hashes differ despite matching filenames, halt deployment, investigate artifact transfer/CI, and **do not register them in the ALB server group**.

## 14. Configuring systemd and Starting the Service

### 14.1. Unit File `/etc/systemd/system/orders-api.service`

```ini
[Unit]
Description=Orders Spring Boot API
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders-api
EnvironmentFile=/etc/orders-api/orders-api.env
ExecStart=/usr/bin/java -XX:MaxRAMPercentage=65.0 -jar /opt/orders-api/current.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=40
SuccessExitStatus=143
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
UMask=0027

[Install]
WantedBy=multi-user.target
```

Deploy the file via controlled configuration management. If deploying via Cloud Assistant, avoid pasting env secrets into command scripts. With service account `orders`, only root can read `EnvironmentFile` before systemd spawns the process as `orders`. Enforce file permissions and secret exposure checks per Section 12.3.

**Practical deployment note:** `-XX:MaxRAMPercentage=65.0` caps only JVM heap relative to detected memory, excluding metaspace, direct buffers, thread stacks, native libraries, and agents; on small ECS instances, test `-Xmx`/GC and monitor total actual RSS. `Restart=on-failure` can cause a restart loop if DB credentials are wrong; add **alerts and restart limits** where needed rather than assuming auto-restart fixes every error.

### 14.2. Managing the Service

On **each ECS host**, after config and JAR are in place:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now orders-api

# Inspect status and logs without printing DB credentials:
systemctl status orders-api --no-pager
journalctl -u orders-api -n 100 --no-pager
sudo ss -lntp 'sport = :8080'

# Local liveness/readiness checks from the ECS host:
curl --fail-with-body --connect-timeout 3 --max-time 8 \
  http://127.0.0.1:8080/actuator/health/liveness
curl --fail-with-body --connect-timeout 3 --max-time 8 \
  http://127.0.0.1:8080/actuator/health/readiness
```

Even if **localhost** health checks pass, you must still test connectivity to `privateIP:8080` from the bastion/ALB path. Setting `server.address=127.0.0.1` lets localhost checks pass while leaving ALB unreachable. If the ECS host runs a Linux firewall, ensure it allows the backend port from ALB sources without opening port 8080 to all IPs.

### 14.3. Verifying ECS → RDS

On a test ECS host (with a `mysql` client or suitable TCP tool):

```bash
# Actual DNS endpoint must be copied from the RDS Console:
getent hosts <RDS_INTERNAL_HOST>
nc -vz -w 3 <RDS_INTERNAL_HOST> 3306

# If using the MySQL client with CA/trust configured, use TLS
# and the runtime account via your secret channel; never pass
# -pPASSWORD or leak credentials into shell history.
mysql --host=<RDS_INTERNAL_HOST> --port=3306 \
  --user=orders_app --password --ssl-mode=VERIFY_IDENTITY \
  --database=orders
```

If the OS MySQL client lacks `--ssl-mode` or the CA bundle is missing, use a **verified driver/truststore** rather than disabling SSL; never force example commands to pass by weakening security. TCP/3306 connectivity alone **is not enough**: DB privileges, the right whitelist mode, TLS/certificates, and the schema must all be verified.

### 14.4. Startup Failures: Quick Troubleshooting Table

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| `ClassNotFoundException` or `no main manifest` | Built with Spring Boot plugin? Correct Java version? | Rebuild JAR from approved CI and verify hash. |
| `Communications link failure` to RDS | VPC/region, endpoint, whitelist, private routes, SG, TCP/3306 | Fix the **root network layer**; do not request a public RDS endpoint. |
| `Access denied for user` | Username/password, DB privileges, hostname/whitelist | Adjust least-privilege grants/rotation properly; never log passwords. |
| `SSLHandshakeException` | RDS TLS endpoint/certificate/truststore/hostname | Install proper CA/truststore; never disable cert verification. |
| `Table 'orders.orders' doesn't exist` | Migration executed? Correct database? | Run schema migration via migrator identity; never grant DDL to app. |
| `Address already in use :8080` | `ss -lntp`/PID and competing service | Pick the right port or stop unintended process after review. |
| Local health OK, ALB target unhealthy | Port binding, ALB Local IP SG, NACL/host firewall, health path | Test `privateIP:8080` from valid ALB source. |
| App starts but returns 5xx on POST | SQL/constraints, DB connection pool, exception logs | Inspect RDS/DAS and redacted app logs. |

## 15. Creating the ALB, Server Group, and HTTPS Listener

### 15.1. Internet-Facing ALB

In **ALB Console → Instances → Create ALB**:

1. Select the created **region/VPC**.
2. Choose **Internet network type**, at least **two supported availability zones**, with one ALB vSwitch per zone having sufficient IPs.
3. Allocate/attach EIPs per ALB requirements; account for EIP, load balancer, LCU, and data transfer charges.
4. Set name/tags, enable appropriate logging/monitoring, and attach **SG-ALB** where supported by edition/product.
5. Save the **ALB DNS name** to create a DNS CNAME/A-record for your real domain; never hardcode changeable IPs.

If testing private HTTP before obtaining TLS, use an **internal ALB inside a closed lab network**; **never publish an internet-facing plain HTTP listener accepting real orders**. The capstone requires **HTTPS 443** with a valid certificate before acceptance.

### 15.2. Server Group for ECS

In **ALB Console → Server Groups → Create Server Group**:

1. Select **Server group type: Server** (not IP/FQDN/Function Compute) when registering ECS instances directly in the **same VPC**.
2. Add **ECS A private backend port 8080** and **ECS B private backend port 8080**, with equal weights (e.g., 100/100) unless intentionally asymmetric.
3. Select HTTP backend protocol for the lab; if end-to-end TLS is required, use HTTPS backends with compatible certificates and trust policies.
4. Enable **health checks**, set HTTP path `/actuator/health/readiness`, port 8080, expected status HTTP 200, and lab-appropriate intervals/thresholds.
5. Verify both targets become **Healthy** after the app starts from the ALB's actual source path.

Per [ALB Server Groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group), Server-type server groups hold ECS/ENI/ECI targets in the same VPC, and the group type cannot be arbitrarily changed after creation. Do not add ECS instances before local health checks pass; missing ports or wrong group types prolong troubleshooting.

### 15.3. ALB Health Checks Are Not Application Authentication

HTTP health check parameters:

| Parameter | Lab Value | What to Verify |
| --- | --- | --- |
| Protocol | HTTP | ECS backends listen on HTTP 8080, not backend TLS. |
| Health port | 8080 | Both ECS hosts listen internally. |
| Path | `/actuator/health/readiness` | Returns 200 when ready without requiring login. |
| Success codes | 200 | Never treat a 302 redirect to a login page as "healthy." |
| Interval/threshold | e.g., 5–10 s, 2–3 checks | Balances fast detection against false positives. |
| Target weight | 100/100 | Weight 0 may exclude targets from health checks. |
| Source IP | Local IP/vSwitch CIDR on newer ALBs; `100.64.0.0/10` on legacy | Matches ALB instance type/console; unblocked by SG/iptables. |

**Important warning:** according to [ALB Health Checks (updated November 2026)](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check), when **all backends are unhealthy**, ALB may **fail open** and continue routing requests to targets rather than immediately returning errors. Consequently, a state where every ECS reports NotReady must never be assumed safe; pair with alerts, rollback, and checks on the **RDS/business path**.

### 15.4. HTTPS Listener and TLS Certificate

In **Listeners → Add Listener**:

1. Select HTTPS **TCP 443**.
2. Attach a valid TLS certificate from **Certificate Management Service** or an approved imported certificate, replacing `orders.example.invalid` with your real domain.
3. Choose a current security policy/TLS version, disabling weak ciphers/versions per your security baseline.
4. Forward by default to server group `orders-api-sg`; verify you are not forwarding to a staging server group.
5. If HTTP→HTTPS redirection is needed, configure an HTTP listener that **only redirects** and handle HSTS/proxy headers per policy.
6. Point your hostname's DNS to the ALB per ALB guidance and verify certificate subject/SAN.

Understand the **TLS termination boundary**: if HTTPS terminates at the ALB and forwards plain HTTP internally, **ALB→ECS traffic is unencrypted**. Systems requiring end-to-end encryption must configure backend HTTPS or an appropriate architecture rather than claiming full encryption just because the browser shows a padlock.

### 15.5. Testing HTTPS and Traffic Distribution

```bash
# Replace domain with a real lab domain having DNS + valid TLS certificate:
curl --fail-with-body --connect-timeout 5 --max-time 15 \
  https://orders.example.invalid/actuator/health/readiness

# Never use -k/--insecure to bypass TLS verification.
# Send multiple valid GET/POST requests and inspect ALB access logs / server logs
# to confirm both backends receive requests.
```

**Do not claim load balancing works solely from identical JSON responses**: both ECS hosts run the same JAR and return identical payloads. Use **ALB access logs, ECS process logs with instance/host metadata, or CloudMonitor** to prove traffic reached both A and B. Never expose internal node IDs on a public production API just for visual checks; if using a debug header in the lab, enable it only in test and remove it before go-live.

## 16. End-to-End Testing: ALB → ECS A/B → RDS

### 16.1. Pre-Test Conditions

Run tests only against an **authorized real lab domain**—never treat `example.invalid` as a real target and never send real customer data or orders. Verify:

1. Both ECS instances are `Running` and `orders-api` is active.
2. Both ALB backend targets are `Healthy`.
3. RDS MySQL is `Running`, schema `orders` exists, and the runtime account has least-privilege grants.
4. The domain's TLS certificate is valid with no verification bypass.
5. Network flows verified: only ALB public 443, ECS private 8080, RDS private 3306.
6. Logging/metrics pipelines are active and synchronized to UTC.

### 16.2. Creating an Order Over HTTPS

```bash
# Run from an approved client, substituting your real lab domain:
curl --fail-with-body --show-error --silent \
  -X POST "https://orders.example.invalid/api/orders" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: lab-order-key-0001" \
  -d '{"customerRef":"lab-customer-001","amountCents":125000}'
```

Sample response (actual ID may differ):

```json
{
  "id": 101,
  "customerRef": "lab-customer-001",
  "amountCents": 125000,
  "status": "CREATED"
}
```

Read it back:

```bash
curl --fail-with-body --show-error \
  "https://orders.example.invalid/api/orders/101"
```

Do not hardcode `101` if the database assigns a different ID; use the **actual ID from the response**. Verify the corresponding `orders.id` row in DMS using a read-authorized account. **A 200 POST response alone is insufficient** if the server returned mock JSON without writing to RDS.

### 16.3. Testing Idempotency and Payload Conflicts

1. Resend the **exact same payload and `Idempotency-Key`** at least 5 times; the returned order ID must **not change**.
2. Reuse the same key with a different `amountCents`:

```bash
curl --show-error --silent --output /dev/null \
  --write-out 'HTTP=%{http_code}\n' \
  -X POST "https://orders.example.invalid/api/orders" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: lab-order-key-0001" \
  -d '{"customerRef":"lab-customer-001","amountCents":999999}'
```

Expect HTTP **409**. In RDS, the original row must retain `amount_cents=125000`. Next, send a **new valid key** for another order and verify a new ID is created. Also test validation cases:

| Case | Expected |
| --- | --- |
| `amountCents=0` or negative | HTTP 400. |
| `customerRef=""` | HTTP 400. |
| Missing `Idempotency-Key` header | HTTP 400 per Spring MVC default. |
| Invalid key format/length | HTTP 400. |
| Same key, same payload retried | HTTP 200 with same order ID. |
| Same key, different payload | HTTP 409; existing row untouched. |
| GET nonexistent ID | HTTP 404. |
| Database unavailable | Controlled 5xx and alert; no SQL/password leaked. |

### 16.4. Concurrency Across Both ECS Hosts

Run a **concurrent** test through the ALB with the same key, saving responses and backend access-log evidence. You can use k6/JMeter/vegeta or an HTTP client script, capping concurrency to lab capacity. Method:

1. Send roughly **20 concurrent POSTs** with `Idempotency-Key: lab-concurrent-key-001` and an identical payload.
2. Confirm via access logs/metadata that the ALB distributed calls across both A and B.
3. All successful responses must return the **same order ID**; if any requests time out under load, retrying them still creates no duplicate order.
4. DMS query:

```sql
SELECT COUNT(*) AS order_count,
       MIN(id) AS min_id,
       MAX(id) AS max_id
FROM orders
WHERE idempotency_key = 'lab-concurrent-key-001';
```

Expect `order_count=1` and `min_id=max_id`. If multiple orders are created for one key, the unique index, schema, or API flow is broken; **reject the deployment** even if all ALB targets are Healthy.

### 16.5. Proving Both Backends Participate

A controlled measurement approach:

- Before testing, confirm the **ALB server group** shows both A and B healthy with equal weights.
- Send multiple GET/POST requests using **distinct keys when creating records**.
- Inspect ALB access logs/host metadata/traces grouped by **backend private IP/instance ID**, excluding health-check requests.
- If logs show only one backend, check weights, session stickiness, health, routing, and distribution algorithm before assuming load balancing is broken. Small request counts may skew randomly.
- If testing hosts individually, call `privateIP:8080` from the bastion/VPC and verify both return the same order ID; that proves shared RDS state, though it **does not yet** prove ALB distribution.

**Two separate pieces of evidence are required:** (1) both backends read the same data, and (2) the ALB actually routes requests to both backends during testing.

## 17. Simulating Single-ECS Unavailability

This is an **application-tier** game day; do not treat it as proving RDS HA or region-wide disaster recovery. Perform only in an authorized lab—never shut down production instances.

### 17.1. Preparation

- Confirm ECS B alone has enough capacity for the active test load and both backends start healthy.
- Have a change ticket, an observer, and a quick restoration plan for the stopped backend.
- Record baseline p95/p99, HTTP 5xx, RDS connections, and ALB healthy server count.
- Verify stopping ECS A will not lose **any file or state** stored only on its local disk; both share RDS.

### 17.2. Single-Backend Failure Scenario

```mermaid
sequenceDiagram
    participant C as Test Client
    participant A as ALB
    participant E1 as ECS A
    participant E2 as ECS B
    participant DB as RDS
    C->>A: POST /api/orders
    A->>E1: Forward
    E1->>DB: INSERT order
    DB-->>E1: Commit
    E1-->>C: Return order ID
    Note over E1: ECS A removed from group or stops
    A->>E1: Health check fails
    A->>E2: New requests after detection
    C->>A: GET /api/orders/{id}
    A->>E2: Forward to ECS B
    E2->>DB: SELECT order by ID
    DB-->>E2: Same committed row
    E2-->>C: HTTP 200 and same order
```

Steps:

1. Create an order through the ALB and record its ID and response.
2. **Remove ECS A from the server group / set weight to zero** per ALB capabilities under controlled change, or stop the process in the test environment.
3. Observe ALB `Healthy/Unhealthy` transitions; in-flight requests may drop over a few seconds—do not promise zero dropped requests.
4. Send **GET for the created order** and new POSTs through the ALB; verify ECS B continues reading/writing RDS.
5. Test idempotency by retrying the request sent just before ECS A stopped. **The same key must not create a duplicate record.**
6. Restart ECS A or re-register it after local health checks pass; wait for ALB Healthy status and verify both A and B again.
7. Compare against your error budget, detection/failover time, RDS connection spikes, and app logs.

**Do not** declare "HA sufficient" after removing a backend at 1 QPS: you must verify that the surviving ECS host has **capacity** for SLO load. With only two ECS hosts, maintenance on one places 100% of load on the other; measure peak demand and consider adding replicas for demanding production workloads.

### 17.3. Observing ALB Fail-Open Behavior

In the lab, **only if approved**, simulate both health endpoints failing to observe behavior for your edition/config. Per documentation, ALB may **fail open** and keep forwarding requests when **all** targets are unhealthy; this condition must trigger an **all targets unhealthy** alert and rollback. Never intentionally induce this in production, and **never rely on ALB health checks as a business circuit breaker**.

## 18. Rolling Deployment, Rollback, and Safe Migrations

### 18.1. Never Update Both ECS Hosts Simultaneously

Use an **immutable release JAR** and keep one backend serving throughout the rollout:

```mermaid
flowchart TD
    A["Build/test/sign artifact v2"] --> B["Review DB backward compatibility + change plan"]
    B --> C["Drain/remove ECS A from ALB traffic"]
    C --> D["Deploy current.jar -> v2 on ECS A"]
    D --> E{"Local health + DB smoke PASS?"}
    E -->|No| R["Restore v1 symlink, restart, investigate"]
    E -->|Yes| F["Add ECS A back, wait ALB Healthy"]
    F --> G{"Canary SLO + correctness PASS?"}
    G -->|No| R
    G -->|Yes| H["Drain ECS B; deploy same v2 digest"]
    H --> I["Verify B healthy + both hashes"]
    I --> J["Observe p95/5xx/DB + document change"]
```

With **only two ECS hosts**, if ECS B cannot handle peak load alone, rolling one host at a time still risks downtime or degradation. You can **temporarily add a third ECS** or use a blue/green fleet for tight SLOs. ALB deregistration and connection draining are asynchronous; wait for active connections to finish within the timeout instead of abruptly killing hosts during long transactions.

### 18.2. Switching Versions via Symlink

On an ECS host drained from traffic, assuming `orders-api-0.0.2.jar` has been uploaded, hash-verified, and placed in `releases`:

```bash
# On ECS A or B, with verified v2 artifact:
sudo install -o orders -g orders -m 0640 \
  /tmp/orders-api-0.0.2.jar \
  /opt/orders-api/releases/orders-api-0.0.2.jar

sudo ln -s /opt/orders-api/releases/orders-api-0.0.2.jar \
  /opt/orders-api/current.new
sudo mv -Tf /opt/orders-api/current.new /opt/orders-api/current.jar
sudo systemctl restart orders-api

systemctl status orders-api --no-pager
curl --fail-with-body --connect-timeout 3 \
  http://127.0.0.1:8080/actuator/health/readiness
```

To **roll back to the known-good artifact**:

```bash
# Execute only if v1 still exists and schema migration is compatible:
sudo ln -s /opt/orders-api/releases/orders-api-0.0.1.jar \
  /opt/orders-api/current.rollback
sudo mv -Tf /opt/orders-api/current.rollback /opt/orders-api/current.jar
sudo systemctl restart orders-api

# After rollback, re-verify API/DB and ALB backend health.
```

These are **state-changing operations** requiring change approval or a maintenance window, not harmless inspection commands. Restarting while a host still receives live traffic will fail active requests. Updating the symlink alone does not alter the running JVM; a controlled restart is required.

### 18.3. Schema Migrations and Rollback Limits

- Follow **expand → migrate → contract**: add nullable/defaulted columns, update code for dual-compatibility, and clean up old columns in later releases.
- **Never** drop columns while v1 may still run during canary or rollback windows.
- Rolling back a JAR **does not roll back committed database data** or external side effects. If payments or messages were triggered, reconciliation/idempotency is required.
- Keep migration credentials separate from the runtime account; take DB backups/restore points and review SQL before changing schemas.
- With Flyway/Liquibase, track migration versions across ECS A/B; avoid having every JVM blindly attempt uncoordinated DDL at startup.

**Release Go/No-Go** must evaluate **data and compatibility**, not just `curl /health`.

## 19. System Observability: Measuring the Right Failure Paths

### 19.1. Minimum Signals

| Layer | Alibaba Cloud Tool / Mechanism | Metrics / Logs to Capture |
| --- | --- | --- |
| Client/ALB | ALB Monitoring/Access Logs, CloudMonitor, SLS if enabled | Request count, HTTP 4xx/5xx, backend health, target distribution, duration. |
| Spring Boot | Actuator, JVM metrics, ARMS Application Monitoring if integrated | QPS, error ratio, p95/p99, request traces, JVM heap/GC, thread pools. |
| ECS A/B | CloudMonitor, systemd journal/Logtail | CPU/RAM/disk/network, service restarts, OOM, GC, disk full, artifact version. |
| RDS MySQL | RDS metrics, Database Autonomy Service (DAS) if available | CPU, memory, active connections, slow SQL, locks, disk IOPS, backups, failovers. |
| Security/control plane | ActionTrail, RAM, SG/RDS change logs per coverage | Who changed SG/whitelist/instance/role, timestamp, and change ID. |
| Business correctness | API/database checks and synthetic transactions | Order create/read success, duplicate prevention, POST 5xx, DB/ALB consistency. |
| Cost | Expenses and Costs → Cost Analysis | ECS/RDS/ALB/EIP/NAT/disks/SLS spend, tags, and budget variance. |

Spring Boot Actuator alone **does not automatically enable ARMS/SLS/Prometheus**; collecting metrics and traces requires proper agents/exporters, policies, endpoints, and retention. Never claim "monitoring complete" just because `/actuator/health` returns 200.

### 19.2. Log Format and Access Control

Example **synthetic log line containing no sensitive data**:

```json
{
  "time": "2026-11-29T08:20:10Z",
  "service": "orders-api",
  "release": "0.0.1",
  "ecsInstance": "orders-ecs-a",
  "method": "POST",
  "route": "/api/orders",
  "status": 200,
  "durationMs": 38,
  "traceId": "9a6473409a8f40cda6933821183f18f7"
}
```

**Never log** `SPRING_DATASOURCE_PASSWORD`, Authorization headers, session cookies, raw SQL bind parameters with PII, or presigned URLs. Trace IDs correlate logs and traces; do not put them into high-cardinality metric labels. SLS Logstores require retention and access policies; systemd logs stored only on ECS disks are lost if the disk or instance fails, so centralize logs before acceptance.

### 19.3. SLO-Based Alerts

| Alert | Illustrative Trigger | Response |
| --- | --- | --- |
| ALB healthy target count | Drops from 2 to 1 | Page/on-call or ticket per impact; inspect backend/service. |
| All backends unhealthy | Zero across multiple probe cycles | High severity since ALB may fail open; consider halting rollout/rollback. |
| HTTP 5xx / error budget | >1% over 5 minutes with sufficient traffic | Inspect release, ALB, app logs, and RDS saturation. |
| API p99 latency | >800 ms sustained for 5 minutes | Check RDS locks, Hikari pending, CPU/memory, ALB timings. |
| RDS connection saturation | Approaching instance limit or rising Hikari pending | Reduce concurrency/backpressure; check leaks and pool sizing. |
| ECS resource pressure | CPU throttle/heap/RSS/disk > baseline | Fix capacity/hotspots; do not reboot blindly. |
| Missing logs/metrics | SLS/ARMS ingestion interrupted | Restore telemetry before declaring the system healthy. |
| Backup failure | Backup failed or overdue | DBA action; never mark RPO/RTO met without a restore drill. |
| Budget anomaly | Spend rising faster than forecast | Check ALB/EIP/NAT/RDS disks/SLS and uncleaned resources. |

Thresholds are **illustrative** and must be tuned to your SLO, traffic volume/seasonality, edition, and business needs. Alerts require **recipients, an on-call schedule, escalation, and runbooks**, not an unread email alias.

## 20. Security and Pre-Go-Live Architecture Review

### 20.1. Short Threat Model

| Risk | Surface | Control |
| --- | --- | --- |
| Unauthenticated customer API | Public ALB/`GET /api/orders/{id}` | **Synthetic data and lab scope only**; add Spring Security/OIDC, tenant authz, WAF/rate limits before production. |
| Exposed RDS password | systemd EnvironmentFile, backups, logs | KMS Secrets Manager/instance role, least privilege, rotation, no secret logging. |
| External DB access | Public RDS endpoint/broad whitelist | Private endpoint and approved `/32`/SG whitelist; no public DB. |
| Direct ECS access | Public EIP/SG TCP 8080/22 | Private ECS, VPN/management channel, narrow SG sources. |
| Unencrypted backend HTTP | ALB→ECS HTTP 8080 | Private VPC + SG; **backend TLS** if compliance requires end-to-end encryption. |
| Dependency/library CVEs | JAR/Maven/JDK | SCA/SBOM, patch policy, checksum/signature, rollback. |
| SQL injection | Input-driven API queries | `JdbcTemplate` parameter binding, validation, least-privilege SQL user. |
| Duplicate orders | Retries/ALB failover across two JVMs | RDS UNIQUE idempotency key, payload check, concurrency tests. |
| DDoS/cost abuse | Internet-facing ALB and unauth POST | WAF/rate limits/quotas and budget alerts; no real orders in demo. |
| Single ECS loss loses data | Local disk or single-host DB | Shared RDS, backups, HA edition as required, recovery drills. |

### 20.2. "Private ECS" Does Not Equal Complete Security

RDS, secrets, OS patching, and SSH access still require protection:

- Separate admin, runtime, and DB migration identities.
- Enforce SSH keys, MFA, internal access channels, logging, and lockout policies; never open `22/3389` to the Internet.
- Verify ALB TLS certificates, backend source SGs, and host firewalls; avoid `0.0.0.0/0:8080`.
- Enforce RDS backup/restore, encryption at rest, JDBC TLS, IP whitelists, and dedicated accounts.
- Patch JDK/OS packages, run the app as a `Non-root` service user, and apply `systemd` hardening.
- Never hardcode instance private IPs in source code; use the RDS internal DNS endpoint and externalized deploy configs.
- Verify **billing permissions, auditing, credential rotation, and incident contacts** before real users arrive.

## 21. RDS Backup, Restore, and Component Recovery

ECS/ALB-level HA does not provide **data recovery**. If a developer accidentally drops a table or runs a bad schema migration, RDS HA primary/standby replication can **propagate that destructive change immediately**. Therefore, a backup/PITR/restore drill is mandatory in the capstone.

### 21.1. Defining RPO and RTO

- **RPO (Recovery Point Objective):** maximum data loss window acceptable to the business; e.g., 15 minutes only if actual backup/log retention and replication support it.
- **RTO (Recovery Time Objective):** maximum time to restore **working order creation and retrieval**, not merely the time until a new RDS instance shows `Running`.
- **RDS HA:** reduces downtime from host/node failures within configuration limits; it **does not** replace backups against accidental deletion, logic bugs, or ransomware.

**Illustrative** lab targets: RPO ≤15 minutes, RTO ≤60 minutes. These are **not Alibaba Cloud SLAs** and are not achieved automatically just by turning on automated backups; they must be **measured in practice**. If your edition/retention cannot meet the target RPO, record "Not demonstrated" or "FAIL" instead of assuming compliance.

### 21.2. Non-Disruptive Restore Drill

1. On **test** RDS, create 10 synthetic orders and record timestamps, row counts, and sample checksums.
2. Inspect RDS backup jobs, data/log backups, and retention per engine/edition.
3. Choose a valid restore point and **restore into an isolated instance or environment**—never overwrite the serving instance.
4. Use an authorized test app/bastion to connect to the restored database and verify row counts and sample orders.
5. Create and read a synthetic order using a schema-compatible app version against the restored DB.
6. Measure elapsed time from starting recovery until **HTTPS/API/business queries** succeed: this is your observed RTO. Check the latest recovered data timestamp to calculate observed RPO.
7. Document manual steps, missing permissions, endpoint/DNS cutover needs, backup/restore instance costs, and clean up the test instance after approval.

**Never** equate "backups exist" with "restores work." A newly restored RDS instance may require updating DB endpoints, whitelists, accounts, SGs, rotating secrets, checking connection pools, and executing a controlled cutover plan.

### 21.3. System-Wide Failure Matrix

| Failure | Expected Application Behavior | Evidence |
| --- | --- | --- |
| ECS A process dies | ALB shifts new requests to ECS B after health detection; idempotent POST retries | Error timeline, identical order ID. |
| ECS A loses an AZ | ECS B in the surviving AZ continues serving while ALB/RDS paths remain healthy | Zone placement and failover test. |
| Bad ALB listener/SG | Detected via synthetic HTTPS/ALB health; roll back config | Change ID and TCP/HTTP probes. |
| RDS connection timeout | Bounded JDBC/Hikari timeout/reconnect; API returns errors instead of fake success | RDS metrics, logs, 5xx, recovery timing. |
| RDS failover | Client uses DNS endpoint; pool opens new connections; idempotent retries if needed | Traces, DB connection events, data integrity. |
| Accidental data/schema deletion | Restore/PITR to isolated test instance, then controlled cutover | Measured RPO/RTO and transaction checks. |
| Leaked secret | Narrow roles/rotate DB password, audit, investigate | Incident ticket and protected logs. |
| Traffic spike | Rate limiting, capacity/autoscaling strategy, or reviewed ECS fleet scaling | p99/5xx/DB connections, budget. |

## 22. Troubleshooting: Diagnosing Layer by Layer

A system where **ALB has DNS but fails to create orders** can break at many layers. Never fix by guessing or opening all ports.

### 22.1. Common Failure Matrix

| Symptom | Suspect Layer | Diagnosis | What Not to Do |
| --- | --- | --- | --- |
| DNS fails to resolve | DNS/CNAME/domain | `nslookup`/`dig`, records, and ALB DNS | Attach an EIP to ECS to bypass ALB. |
| HTTPS/TLS error | ALB cert/listener/SNI | `curl -v`, subject/SAN, chain, TLS policy | Use `curl -k` and claim it is fixed. |
| HTTPS 503/502 | ALB server group/health/backend | ALB target health, group port, OS `ss -lntp` | Open port 8080 to the Internet. |
| Both A/B unhealthy | ALB SG source IP, health path/status, process | ALB Local IP/vSwitch, SG, host firewall, health logs | Rely on fail-open and assume service is fine. |
| Local health OK, privateIP check times out | Listener bind, SG/host firewall/NACL | `ss -lntp`, bastion TCP probe | Restart RDS needlessly. |
| DB connect timeout | RDS private network/whitelist/SG | `getent hosts`, TCP 3306 from each ECS, RDS console | Request a public RDS endpoint as a workaround. |
| `Access denied for user` | Runtime DB account | Credentials/privileges, secret rotation logs | Use root DB credentials in the app. |
| DB TLS hostname mismatch | TLS truststore/cert/endpoint | Certificate chain, DNS endpoint, Connector/J config | Disable certificate validation. |
| `orders` table missing | Migration/schema | DMS `SHOW TABLES` and DB name | Grant unlimited DDL to `orders_app`. |
| Duplicate IDs or two inserts | Idempotency/unique key | DB `SHOW CREATE TABLE`, concurrent duplicate tests | Rely solely on `synchronized` in one ECS. |
| One ECS keeps restarting | systemd/JVM/OS | `journalctl`, heap/GC, memory/disk, unit file | Hurriedly change ALB weights before reading errors. |
| App healthy but cannot read written order | Different DB/schema/environment | Compare endpoints/configs via secret refs, query database | Copy local SQLite/DB files between ECS hosts. |
| Bill exceeds forecast | ALB EIPs/NAT/RDS backups/ECS disks/log storage | Cost Analysis/tags/instance inventory | Shut down production RDS immediately to save money. |

### 22.2. Decision Flowchart

```mermaid
flowchart TD
    A["Client HTTPS fails"] --> B{"DNS/TLS to ALB OK?"}
    B -->|No| C["DNS, ALB listener, certificate"]
    B -->|Yes| D{"ALB targets healthy?"}
    D -->|No| E["ALB source IP, backend SG, host firewall, path"]
    D -->|Yes| F{"GET/POST API OK?"}
    F -->|No| G["App logs, JDBC, RDS SG/whitelist/SQL"]
    F -->|Yes| H{"Same-key retry and read via B match?"}
    H -->|No| I["RDS UNIQUE key, shared state, schema, idempotency"]
    H -->|Yes| J["Proceed to load/failover/rollback/cost gates"]
```

**A single check is not conclusive:** `localhost:8080` returning 200 only proves the JVM is listening on loopback; private-IP TCP from the ALB can still be blocked by SGs or host firewalls, and the DB can be broken while readiness passes.

### 22.3. Three Investigative Tools

- **ECS VNC/Workbench/Cloud Assistant:** OS access when SSH is unavailable, governed by RAM permissions and agent health.
- **CloudMonitor/RDS/DAS/SLS/ARMS:** distinguish CPU saturation, DB pool contention, slow SQL, network issues, and app exceptions.
- **ALB health/access logs and NIS/Network Connectivity Diagnostics** (where supported): verify backend sources/ports and route/SG configs; NIS analyzes control-plane config and **does not replace live TCP data-plane tests**.

### 22.4. Sample Incident Timeline

```text
INC-ORDERS-CAPSTONE-001  (LAB, UTC)
10:00 client POST timeout; ALB 5xx rising
10:02 on-call acknowledges; scope = orders-api staging
10:04 ALB shows ECS A unhealthy, ECS B healthy
10:05 ECS A journalctl: Spring Boot app crash after bad config
10:07 Stop rollout; keep B serving; compare app config vs v1
10:10 Restore v1 on A; local readiness pass
10:12 ALB A healthy again; execute GET/POST with test data
10:15 Error rate back to baseline; close mitigation
10:40 Postmortem: missing config validation gate
```

Never declare a root cause before gathering sufficient evidence; the timeline above is **simulated**. Real incidents require an incident commander, clear communication, and severity-based escalation.

## 23. Cost, Capacity, and Cleanup

### 23.1. Line Items to Estimate

| Item | Cost Drivers | Post-Acceptance Optimization |
| --- | --- | --- |
| **ECS A/B** | vCPU/RAM by instance type, runtime hours, billing method | Rightsize from metrics; release lab instances when done. |
| **System disks/ESSD/snapshots** | Capacity, disk tier, snapshot retention | Clean up test artifacts/snapshots per policy. |
| **ALB + EIPs** | Load balancer instance/LCU, public EIPs/data transfer | Do not leave ALBs idle after lab completion. |
| **RDS MySQL** | Instance compute, disk/backups, HA edition | Pick test-appropriate SKU without violating HA rubric. |
| **NAT Gateway/SNAT** (if used) | NAT instance, EIP, data transfer | Use golden images / internal OSS transfers where fitting. |
| **CloudMonitor/SLS/ARMS** | Logs/metrics/traces, retention, per-service billing | Trim unnecessary log volume while keeping audit records. |
| **DNS/TLS/WAF** | Domains, commercial certificates if applicable, WAF | Pick editions matching security requirements and budget. |
| **Network/data transfer** | Internet egress, cross-zone/cross-region transfer per service | Review traffic paths, caching, and deployment/backup transfer. |

**Do not use a static price sheet** because Alibaba Cloud pricing varies by **region, edition, billing method, promotions, discounts, and quotas**. Use the account's **Pricing Calculator/console** and record the currency and quote date in your report.

### 23.2. Estimation Formulas

```text
Expected monthly cost =
  (ECS A + ECS B compute + system disks)
  + (ALB + EIPs + data transfer)
  + (RDS instance + storage + backups)
  + (NAT / observability / other service fees)
  - (eligible discounts / credits actually applied)

Cost per 1,000 successful orders =
  (total allocated monthly cost / successful orders in month) × 1,000
```

If the capstone runs only for a few days, normalize spend by **actual runtime hours** separately from a monthly projection. `Cost Analysis` has **billing latency**; immediately after stopping ECS or deleting an ALB, the bill may not reflect changes yet. Never claim "the lab cost nothing" just because no invoice has appeared immediately.

### 23.3. Budget Alerts and Tags

Apply tags/resource groups such as:

```yaml
project: orders-capstone
environment: lab
owner: team-learning
cost-center: training
expiresAt: "2026-12-06"
```

This is **sample metadata** that must be mapped to each resource's actual tagging mechanism. In **Expenses and Costs**, enable cost allocation tags to break down spend by team/service. Configure budgets/alerts and recipients before creating resources; grant **read-only** billing permissions to learners if required by the organization.

### 23.4. Dependency-Ordered Cleanup

After collecting evidence and receiving reviewer sign-off:

1. Confirm no real client/test jobs remain active and stop traffic generation.
2. Export **logs, cost reports, and release manifests** per retention; never export secrets into submissions.
3. Remove listeners/targets/server groups in product order, then **delete the ALB**; verify auto-allocated or retained EIPs are no longer incurring charges.
4. Remove ECS/ENIs/disks per policy; **release test ECS instances** rather than merely stopping them when no longer needed, and check for orphaned disks/snapshots.
5. Delete or retain **test RDS** per data policy; delete self-created snapshots/backups if retention is not required.
6. Delete test NAT Gateways/EIPs, test VPNs/bastions, custom CloudMonitor alerts, and lab SLS resources when unused.
7. Delete SGs/vSwitches/VPCs **only when no dependent resources remain**; never delete shared VPCs.
8. Revoke test runtime DB accounts, test RAM policies/instance roles, and secret versions once tasks conclude.
9. Check **Cost Analysis and instance inventories** after sync latency to verify no unexpected charges remain.

**Never delete production or shared resources.** Deleting RDS/OSS/backups can be irreversible. If the lab uses a shared environment, rely on `owner/project` tags and an approved resource list to validate cleanup.

## 24. Milestone-Based Project Execution Plan

This is a work-organization framework, not a requirement to finish within fixed hours:

| Phase | Activities | Definition of Done |
| --- | --- | --- |
| **P0 — Design** | Architecture diagram, CIDR/AZ plan, network trust boundaries, estimate | Diagram and budget review PASS. |
| **P1 — Infra** | VPC/vSwitches, private ECS A/B, internal RDS, SG/whitelist | TCP paths verified; DB/8080 not public. |
| **P2 — Data/app** | SQL schema, DB account, Spring Boot code, unit/integration tests | Source builds, tests and SQL CRUD PASS. |
| **P3 — ECS runtime** | Java, systemd, JAR checksum, env/secret provisioning | Both local readiness checks PASS; artifact hashes match. |
| **P4 — Edge** | ALB server group, health check, HTTPS listener, DNS/cert | Both targets Healthy; HTTPS POST/GET PASS. |
| **P5 — Reliability** | Concurrency, fail-one-ECS, rolling deployment, rollback, restore drill | Business correctness and SLO within bounds. |
| **P6 — Operability** | Logs/metrics/alerts, on-call/runbooks, cost report | Another person can reproduce triage; bill owner clear. |
| **P7 — Handover** | Demo, evidence, rubric, open risks, and cleanup | Checklist signed by reviewer; no leaks or stray lab spend. |

### 24.1. Solo Execution vs. Role-Based Evaluation

In a 2–4 person study group, suggested division of labor:

- **Cloud infrastructure:** VPC, ALB, ECS, SG, private RDS, cost.
- **Backend:** Spring Boot/JDBC, schema, validation, idempotency, tests.
- **SRE/QA:** systemd, logging, rollout/rollback, load/fault tests, runbooks.
- **Security/Data reviewer:** TLS, RAM, secrets, DB privileges, backup/restore.

Even if one learner completes everything alone, produce a **handover package detailed enough for someone else to operate**. Evaluation should never rely solely on a one-time screen recording on the builder's laptop.

## 25. Project Grading Rubric (100 Points)

Points are awarded only with **system-backed evidence** or verifiable documentation; a standalone console screenshot does not prove end-to-end behavior.

| Evaluation Area | Max Points | Criteria |
| --- | ---: | --- |
| **Architecture and networking** | 20 | Accurate diagram (5), two zones/vSwitches and private ECS (5), public ALB + private RDS (5), justified SG/whitelist/traffic matrix (5). |
| **Application and data** | 20 | Spring Boot builds/tests run (5), accurate API/SQL (5), idempotency and concurrency correctness (5), validation/schema-account/migrations (5). |
| **Deployment and ALB** | 20 | Identical artifact/checksum on both ECS (5), non-root `systemd` and externalized config (5), ALB HTTPS + health checks (5), proof both A/B serve traffic (5). |
| **Security** | 15 | TLS and no public 8080/3306 (5), least-privilege RAM/DB (5), protected secrets/logs/SSH (5). |
| **Reliability** | 15 | Fail-one-ECS with business checks (5), rolling deployment + rollback (5), evidenced backup/restore and RPO/RTO (5). |
| **Operations, cost, and handover** | 10 | Logs/metrics/alerts/runbooks (5), cost estimate, cleanup, and clear report (5). |
| **Total** | **100** | |

### 25.1. Disqualification or Score-Capping Conditions

Regardless of high total points, a project is **not production-ready** if any of these critical issues exist:

- RDS allows `0.0.0.0/0` or has an unapproved public endpoint; ECS 8080 or SSH/RDP is publicly exposed without justification and guardrails.
- Hardcoded DB passwords/AccessKeys in Git, JARs, public logs, screenshots, or CI artifacts.
- Claiming a public service is secure without valid HTTPS/certificates.
- Using real data in an API lacking authentication/authorization or vulnerable to cross-user order reads.
- Missing at least one test verifying **shared RDS state** across both backends.
- Claiming HA/DR SLA compliance without testing rollback or backup/restore.
- Inability to identify resource owners or how to clean up **billable resources**.

If the goal is strictly a **functional demo** (not production readiness), passing items can still be graded, provided **limitations and required controls before handling real user data are explicitly documented**.

### 25.2. Evidence Recording

| ID | Evidence | Suggested Format |
| --- | --- | --- |
| EV-01 | Architecture diagram, CIDR, RACI, and trust boundaries | PNG/SVG + `design.md`. |
| EV-02 | ECS A/B instance IDs/zones/private IPs, no public IP | Redacted inventory. |
| EV-03 | Scoped SG/whitelist and RDS internal endpoint | Network table + sanitized console screenshots. |
| EV-04 | Source code, Maven test report, artifact SHA-256 | Git commit, build logs, release manifest. |
| EV-05 | `systemd` active, local/private health on both ECS | Verification commands and sanitized logs. |
| EV-06 | ALB HTTPS listener, both targets Healthy | ALB console + TLS verification. |
| EV-07 | POST/GET over HTTPS, idempotency, and 409 conflict | HTTP transcripts **without PII/secrets**. |
| EV-08 | Requests distributed across A/B; same order readable during outage | ALB access logs/metrics and SQL count. |
| EV-09 | Versioned/checksummed rolling update and rollback | Change record and response SLO timeline. |
| EV-10 | RDS restore/backup drill with observed RPO/RTO | Drill report using synthetic data. |
| EV-11 | Monitoring, test alert, triage runbooks | Dashboards, alert receipt, and incident record. |
| EV-12 | Upfront estimate, post-lab bill/cost report, and cleanup | Cost Analysis after data freshness. |

**Minimizing information exposure:** dashboard screenshots may contain account IDs, internal endpoints, staff IPs, DB query text, or credentials. Share only within authorized class/workspaces and redact sensitive fields; **never screenshot or attach plaintext secrets**.

## 26. Step-by-Step Hands-On Labs

### Lab A — From Diagram to Working Network

1. Redraw the Section 3 diagram for your chosen real region/AZs; list non-overlapping VPC, vSwitch, and CIDR allocations.
2. Create VPC/vSwitches and SGs from the traffic matrix; record the ALB Local IP source shown in the console.
3. Create private ECS A/B and verify **neither has a public IPv4 address**.
4. Create private RDS MySQL in the same VPC; verify no public endpoint exists and the whitelist covers only ECS private IPs/SG scope.
5. From each ECS host, test TCP to RDS:3306; from the Internet, verify ECS:8080 and RDS:3306 are unreachable (do not scan unauthorized IPs).

**Acceptance:** diagram matches reality; SG/RDS access is reviewed; no unintended public admin entrypoints exist.

### Lab B — API and Real Database

1. Create source/`pom.xml`/`application.yml` per Sections 8–10 and initialize the schema via migrator/DMS.
2. Run `mvn clean verify`; add unit/integration tests for validation, uniqueness, and conflicts.
3. Run the service on one ECS using the least-privilege runtime DB account; prove POST inserts a row in RDS.
4. Send 20 concurrent POSTs with the same idempotency key; SQL must show **one order**.
5. Retry the old key with a different payload; expect HTTP 409 and unchanged original row.
6. Review query logs/latency in RDS/DAS if authorized.

**Acceptance:** code runs on Java 17+, DB state is accurate, no in-memory state serves as source of truth.

### Lab C — Identical Deployment Across Two Hosts

1. Build one JAR, record its SHA-256 and release manifest.
2. Transfer the JAR to ECS A/B over VPN/bastion or private OSS + instance RAM role.
3. Install Java, create the non-root user and systemd unit, and provision DB URL/username/secret with proper permissions.
4. Check health on localhost and `privateIP:8080` across the VPC; record start/stop timings and logs.
5. Compare JAR hashes and schema versions across both hosts; never leave ECS B on an unplanned older binary.
6. Reboot **one test ECS** to confirm `systemd enable` auto-starts the service; never reboot both simultaneously.

**Acceptance:** both hosts run the identical JAR/config contract, and restart recovery is documented.

### Lab D — ALB HTTPS and Backend Health

1. Create a two-zone Internet-facing ALB with appropriate EIPs/DNS and SG.
2. Register both ECS backends in a Server group on port 8080; configure health check `/actuator/health/readiness`.
3. Restrict `SG-ECS` to accept backend traffic only from the ALB's instance-type source IP/CIDRs.
4. Configure the HTTPS listener/certificate and DNS record for your lab domain.
5. Access HTTPS from an authorized client to create and read orders; verify TLS hostname, port 443, and both A/B in ALB logs.
6. Test certificate failure / TLS mismatch in an isolated staging test (without weakening security) and write a recovery runbook.

**Acceptance:** both targets are Healthy, HTTPS is valid, and backend ports are not public.

### Lab E — Load, Idempotency, and Single-Backend Loss

1. Run a light load test with explicit request count, concurrency, and synthetic data.
2. Capture baseline p50/p95/p99, 5xx, RDS connections, ECS CPU/RAM, and healthy target count.
3. Drain or remove ECS A from the test server group; measure ALB detection time and ECS B availability.
4. Retry a request with the same key during the fault; confirm order count = 1.
5. Bring ECS A back, verify both backends, and compare p95/p99 before vs. after.
6. Recommend capacity headroom for surviving a single-ECS outage at peak, or additional replicas if needed.

**Acceptance:** one backend serves within stated bounds with zero duplicate orders or lost data.

### Lab F — Release v2 and Rollback

1. Build v2 with a change covered by unit/integration tests.
2. Record the v2 artifact hash/release manifest while retaining the v1 JAR for rollback.
3. Drain ECS A, deploy v2, run local + ALB canary checks; if passing, deploy ECS B.
4. Simulate a bad v2 config **in staging only**, defining a rollback trigger on 5xx/p99.
5. Restore the v1 symlink per runbook and verify API and database schema compatibility.
6. Record the change ticket, rollback duration, approver, and pipeline improvements.

**Acceptance:** rollback is executed in practice, not merely described as "rollback is possible."

### Lab G — Database Restore and Handover

1. Record RDS backup policy, retention, HA, and instance sizing.
2. Create 10 synthetic orders and note the restore point, timestamp, and checksum.
3. Restore to an isolated test instance and run SQL/API smoke tests; measure RPO and RTO.
4. Create a dashboard and a test alert (ALB unhealthy target or DB connectivity).
5. Write runbooks for 503/DB timeouts, credential rotation, and deployment rollback.
6. Compute cost per 1,000 successful requests/orders using synthetic or authorized real billing data; update the cleanup checklist.

**Acceptance:** reports and links are complete enough for another person to execute an independent check.

### Comprehensive Acceptance Checklist

- [ ] Account/region/budget, quotas/instance types, and two availability zones confirmed.
- [ ] Architecture diagram accurately depicts **client→ALB HTTPS→ECS A/B private→RDS private**.
- [ ] Security Groups, vSwitches, and RDS whitelist restrict sources/ports; 8080/3306 are not public.
- [ ] Both ECS instances run the same tested JAR with matching SHA-256, non-root `systemd`, and auto-start on reboot.
- [ ] DB schema is valid, runtime SQL privileges are least-privilege, and database credentials are protected.
- [ ] HTTPS certificate is valid; both ALB targets are healthy; access logs prove traffic reaches both A and B.
- [ ] POST/GET work; same-key retries create no duplicates; payload mismatches return 409.
- [ ] With one ECS drained, the other continues reading/writing RDS within guardrails; error/latency measured.
- [ ] Per-backend rolling deployment plan and **executed JAR rollback** completed.
- [ ] RDS backup/restore to an isolated instance tested with measured RPO/RTO or explicit gap noted.
- [ ] Logs/metrics/alerts, incident ownership, runbooks, and alert route test in place.
- [ ] Cost/budget report and cleanup finished; no unapproved lab resources left running.
- [ ] No passwords, AccessKeys, raw tokens, or PII in repos, screenshots, logs, or release manifests.
- [ ] Evidence package EV-01 through EV-12 compiled, documenting unresolved limitations.

## 27. Self-Check Questions

1. Why should two backend ECS instances span **two availability zones**, yet still require capacity planning for single-host loss?
2. How does a public ALB differ from public ECS instances, and why do backend ECS instances not need public IPv4 addresses?
3. Why should RDS use an internal endpoint in the same region/VPC as ECS instead of requesting a public DB endpoint?
4. How do an HTTPS:443 ALB listener and an HTTP:8080 ECS backend differ regarding the encryption boundary?
5. What is the trade-off between an RDS `/32` whitelist for two ECS IPs vs. whitelisting the entire VPC CIDR?
6. Why can ALB health checks fail when the backend SG blocks the **ALB Local IP** rather than its public EIP?
7. If all backends become unhealthy, can you guarantee the ALB will stop sending requests? Why is a separate alert needed?
8. Why is Java `synchronized` insufficient to prevent duplicate orders across two ECS instances?
9. What do `ON DUPLICATE KEY UPDATE id=id` and a UNIQUE index solve, and why must reusing a key with a different payload be rejected?
10. What does reading an order created via ECS A from ECS B prove? Does it prove automatic load balancing?
11. Why does a 200 response from `/readiness` not guarantee RDS is healthy or the business API works?
12. If Spring Boot binds to `127.0.0.1:8080`, why does local `curl` return 200 while the ALB marks the backend unhealthy?
13. Why is verifying matching SHA-256 hashes across ECS A/B better than checking matching JAR filenames?
14. How does running `systemd` as root differ from running as a non-login service user?
15. Why is a `0600` `EnvironmentFile` not yet a complete production secret management solution?
16. Why should passwords never be passed as command-line arguments or stored in `application.yml` in Git?
17. How do RDS Basic Edition and HA Edition differ in failure model? Can you claim zero downtime?
18. Why must the DB migration identity be separated from the runtime account?
19. During an RDS failover, what happens to active JDBC connections and in-flight transactions?
20. Does rolling back a Java JAR revert schema changes or modified database rows?
21. How do you prove a deployment will not take all backends offline at the same time?
22. Is testing single-ECS failure at 1 QPS enough to prove SLO compliance at 200 QPS peak?
23. Why does "having RDS backups" not prove a 60-minute RTO?
24. Which logs and metrics distinguish an ALB 503 caused by SG rules vs. an ECS crash vs. an RDS timeout?
25. If Cost Analysis spend does not drop immediately after deleting lab resources, does that prove cleanup failed?
26. For an unauthenticated demo API returning orders by ID, what must be added before going live with real data?
27. Which resources can continue accruing charges **even after an ECS instance is Stopped**?
28. How can an evaluator verify idempotency via SQL?
29. If a security review flags an RDS whitelist of `0.0.0.0/0`, should it be ignored to meet a demo deadline?
30. Why must a strong capstone include **runbook/cleanup/cost evidence** alongside source code and a healthy ALB screenshot?

## 28. References

The references below cover Alibaba Cloud, Spring, and the Kubernetes/Java ecosystem. Use features according to your **actual region, edition, version, and account policies**; details may evolve after November 2026.

1. [Alibaba Cloud ALB — Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances) — creating internet-facing ALBs, zones/vSwitches, EIPs, and IP addresses.
2. [Alibaba Cloud ALB — Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — registering ECS backends, ports, weights, and group types.
3. [Alibaba Cloud ALB — Configure health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — HTTP health check paths, thresholds, source IPs, and fail-open behavior.
4. [Alibaba Cloud ALB — Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — ALB Local IP/vSwitch CIDR vs. legacy sources.
5. [Alibaba Cloud ALB — Add ALB to Security Group](https://www.alibabacloud.com/help/en/slb/application-load-balancer/add-an-alb-instance-to-a-security-group) — SG layer for ALB.
6. [Alibaba Cloud RDS MySQL — Create RDS instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1) — choosing region/VPC, edition, AZ, storage, and backups.
7. [Alibaba Cloud RDS MySQL — Connect by CLI/client](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance) — internal endpoints, whitelists, and users.
8. [Alibaba Cloud RDS MySQL — Internal/public endpoints](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-change-the-internal-and-public-endpoints-and-port-numbers-of-an-apsaradb-rds-for-mysql-instance) — endpoints/ports by edition.
9. [Alibaba Cloud RDS MySQL — Configure IP whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance) — IP allowlists and enhanced whitelist mode.
10. [Alibaba Cloud RDS MySQL — Associate ECS Security Groups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group) — controlling access via ECS SGs.
11. [Alibaba Cloud RDS MySQL — Troubleshoot connection failures](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-failures-in-connecting-to-an-apsaradb-rds-for-mysql-instance) — VPC/whitelist, account errors, timeouts.
12. [Alibaba Cloud ECS — Connect to an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance) — Workbench, SSH, VNC, and private management.
13. [Alibaba Cloud ECS — Use Cloud Assistant](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands) — non-interactive command execution, agent/instance prerequisites.
14. [Alibaba Cloud ECS — Security Group rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules) — stateful inbound/outbound, priorities, and source CIDRs.
15. [Alibaba Cloud VPC — VPC overview](https://www.alibabacloud.com/help/en/vpc/product-overview/what-is-vpc) — private networking, route tables, and vSwitches.
16. [Alibaba Cloud VPC — Network ACL](https://www.alibabacloud.com/help/en/vpc/network-acl-overview) — stateless filters and return paths.
17. [Alibaba Cloud NAT Gateway — Overview](https://www.alibabacloud.com/help/en/nat-gateway/product-overview/what-is-nat-gateway) — SNAT outbound for private ECS.
18. [Alibaba Cloud RDS for MySQL — Backup and recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-and-restoration) — data backups, log backups/PITR, and restore.
19. [Alibaba Cloud RDS for MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance) — isolated restore drills and recovery.
20. [Alibaba Cloud ARMS — Application Monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — tracing, JVM, and application metrics.
21. [Alibaba Cloud SLS — Log Service overview](https://www.alibabacloud.com/help/en/sls/product-overview/what-is-log-service) — centralized logging, retention, and alerts.
22. [Alibaba Cloud CloudMonitor — Overview](https://www.alibabacloud.com/help/en/cms/product-overview/what-is-cloudmonitor) — metrics/alarms for ECS/RDS/ALB.
23. [Alibaba Cloud Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — analyzing actual spend, cost allocation, and data freshness.
24. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — application properties and environments.
25. [Spring Boot — Actuator health endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — liveness/readiness, security, and exposure.
26. [Spring Boot — Production-ready features](https://docs.spring.io/spring-boot/reference/actuator/index.html) — health/metrics and operations.
27. [Spring Framework — JDBC abstraction](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html) — `JdbcTemplate`, parameter binding, transactions.
28. [MySQL 8.0 — INSERT ON DUPLICATE KEY UPDATE](https://dev.mysql.com/doc/refman/8.0/en/insert-on-duplicate.html) — atomic unique-key conflict behavior.
29. [systemd — systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) — service lifecycle/restart/`ExecStart`.
30. [Alibaba Cloud RAM — RAM roles for ECS](https://www.alibabacloud.com/help/en/ram/user-guide/use-an-instance-ram-role-by-calling-api-operations) — temporary credentials and instance identity.
