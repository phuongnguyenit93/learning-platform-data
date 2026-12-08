# Final Capstone Architecture Review Across Security, Reliability, and Cost

## 1. Purpose and Context of the Capstone

In the **CLOUD_PROVIDERS_ALIBABA** module, learners study how to build and operate applications on **Alibaba Cloud**, covering accounts and RAM permissions, VPC, ECS, OSS, databases, containers, serverless, event integration, monitoring, and cost control. This lesson belongs to the **Capstone Projects** chapter: **"Final Capstone Architecture Review Across Security, Reliability, and Cost"**.

This is an **architecture review**, not an exercise in "deploying as many services as possible." The learner team acts as an **Architecture Review Board (ARB)** tasked with evaluating a Java/Spring Boot system slated for production. The team must decide whether the architecture is secure and reliable enough at an approved cost; if not, they must produce **findings, risk levels, remediation actions, test evidence, and a rollout roadmap**.

The three pillars cannot be scored mechanically in isolation:

- Turning off all redundancy can shrink bills yet fail **RTO/SLO** targets.
- Enabling excessive replicas, cross-region DR, and unbounded verbose logging can improve some metrics while adding needless **cost, operational complexity, and attack surface**.
- Adding encryption, WAF, and access controls cannot compensate for **unrecoverable backups**, and extra replicas cannot undo **accidental data deletion**.
- A cheap system unable to show **who changed IAM or who owns the bill** is not an optimal design.

**Capabilities gained from this lesson:**

1. Gather business requirements alongside **SLOs, RTO, RPO, data classification, and budgets** before scoring an architecture.
2. Model **accounts, networks, data flows, trust boundaries, dependencies, and failure domains** on Alibaba Cloud.
3. Audit **IAM/RAM, networking, encryption, secrets, logs/audits, patching, and backups** using concrete evidence.
4. Measure **availability, latency, recovery, blast radius, and alerting**, and verify HA/DR assumptions.
5. Forecast **TCO by billing item and load scenario**, analyze tags/ownership, rightsizing, resilience costs, and commitment options.
6. Classify findings as **Critical/High/Medium/Low** with blocking gates—never masking P0 risks behind an average score.
7. Propose transparent **trade-offs** and a 30/60/90-day remediation plan with owners, evidence, costs, and acceptance criteria.

**Limitations:** all account IDs, instance IDs, configs, timelines, and unit prices here are educational assumptions. Any tests altering resources or data must run **only in an approved sandbox**. Without a lab account, teams may conduct the assessment using models, anonymized billing summaries, and simulated test outputs—explicitly marked **`NOT_VERIFIED`**, never claimed as live cloud execution.

## 2. Business Scenario: Java Shop on Alibaba Cloud

### 2.1. Hypothetical Architecture Scope

The hypothetical company **Java Shop** runs an e-commerce platform in Southeast Asia with a **Spring Boot web/API**, catalog, cart, orders, PDF invoices, and notifications. The system is preparing to move from lab to production. Teams can review the **ECS + ALB + RDS** baseline architecture; if selecting **ACK**, also verify Pods, PVs, Ingress, cluster autoscaling, and container permissions.

**Reference components:**

| Component | Candidate Alibaba Cloud Services | Responsibility |
| --- | --- | --- |
| Account, permissions, org | Resource Directory (if eligible), RAM, STS/CloudSSO | Environment isolation, permissions, audit actors |
| Networking | VPC, per-zone vSwitches, Security Groups | IP space, trust boundaries, basic ACLs |
| Entrypoint | ALB, HTTPS, WAF when threat model requires | Load balancing, TLS, request filtering |
| Compute | ECS + Auto Scaling or ACK | Running API/workers, replicas, health/readiness |
| Transactional data | ApsaraDB RDS MySQL, suitable edition/HA | Orders and transactions |
| Objects | OSS, optionally CDN for public static assets | Product images and PDF invoices with distinct access rules |
| Cache | ApsaraDB for Redis if needed | Read acceleration with controlled TTL/staleness |
| Async events | Message Queue or EventBridge as applicable | Email, analytics, retries/DLQ |
| Audit / observability | ActionTrail, SLS, CloudMonitor, ARMS | Resource changes, requests, errors, latency |
| Recovery | Native RDS backup/PITR, Cloud Backup per source | Recovery points and restore drills |
| Cost | Expenses and Costs, Budgets, Cost Analysis, Tags | Allocation and variance alerts |

**Not every row must be purchased.** The review should explain why each service is **required, optional, or deferred** based on business requirements. For instance, WAF may fit a public API, yet you must never claim "enabling WAF eliminates application vulnerabilities."

### 2.2. Business and Technical Requirements

| ID | Hypothetical Requirement | Verification Criterion |
| --- | --- | --- |
| BR-01 | Order API never records duplicate orders/payments | Idempotency keys, transaction logs, integration tests |
| BR-02 | Customers view only their own invoices | Tenant isolation tests, RAM/OSS policies, signed URLs |
| BR-03 | Minimum 99.9% availability for order lookup per 30-day month | Monitored business SLI with defined denominator |
| BR-04 | Order read p95 latency under 500 ms at design load | Load-test report, traces, APM |
| BR-05 | Order flow RTO 60 minutes; order RPO 15 minutes | Live restore/failover drill |
| BR-06 | Invoice file RPO 4 hours; invoice retrieval RTO 4 hours | Appropriate backup/restore or versioning/replication |
| BR-07 | Zero secrets or raw payment details in Git or logs | Secret scanning, IAM, data retention review |
| BR-08 | Designated owner, review cadence, and cost alerts | Budget config, cost allocation, and runbooks |
| BR-09 | Survives loss of one ECS or one zone per approved scope | Failure-domain diagram and test |
| BR-10 | Full region loss tolerance not yet required | Residual risk/DR gap accepted by system owner |

**These are hypothetical exercise targets**, not default Alibaba Cloud SLAs. Never assume "Multi-Zone" on one product makes the end-to-end application meet availability or RTO targets. SLOs must cover the **entire business flow** and real dependencies.

### 2.3. Stakeholders and Risk Acceptance Authority

| Role | Key Decisions | Artifacts to Inspect |
| --- | --- | --- |
| Product/Business Owner | RTO/RPO, SLOs, P0 features, budget | Business requirements, risk acceptance |
| Security Reviewer | IAM, network, data, vulnerabilities, audits | Threat model, policies, tests |
| SRE/Platform | HA, autoscaling, resilience, backup/restore, alerts | Topology, runbooks, drill reports |
| DBA/Data Owner | Transaction consistency and recoverable data | Backup plan, PITR, restore validation |
| FinOps/Finance | Cost baseline, budget, discounts/commitments, forecasts | Bill details, estimates, TCO |
| Architecture Lead | Trade-offs, roadmap, release approval | ADRs, scorecard, blockers |

**Never let the team that built the resources mark every item PASS without independent review.** Even in small teams, require independent peer review and signed exception records for accepted risks.

## 3. Diagramming Architecture and Boundaries Before Scoring

### 3.1. Reference Architecture Diagram

~~~mermaid
flowchart TB
  U["Internet Customers"]
  EDGE["WAF (if used) + HTTPS ALB"]
  subgraph ACC["Workload account / region A"]
    subgraph VPC["VPC private network"]
      subgraph AZ1["Zone A"]
        WEB1["ECS Spring Boot API 1"]
      end
      subgraph AZ2["Zone B"]
        WEB2["ECS Spring Boot API 2"]
      end
      RDS[("RDS MySQL HA<br/>verify edition and zone placement")]
      WORKER["Async worker / consumer"]
      CACHE[("Optional Redis")]
    end
    OSS[("Private OSS invoices<br/>+ separate public static prefix/bucket")]
    MQ["Queue/EventBridge"]
  end
  subgraph GOV["Governance / shared services"]
    RAM["RAM roles + STS"]
    OBS["SLS / ARMS / CloudMonitor"]
    AUDIT["ActionTrail / Config"]
    COST["Budget / tags / Cost Analysis"]
    BACKUP["Backup + restore points"]
  end
  U --> EDGE
  EDGE --> WEB1
  EDGE --> WEB2
  WEB1 --> RDS
  WEB2 --> RDS
  WEB1 -.-> CACHE
  WEB2 -.-> CACHE
  WEB1 --> OSS
  WEB2 --> OSS
  WEB1 --> MQ --> WORKER
  RAM -.-> WEB1
  RAM -.-> WEB2
  WEB1 -.-> OBS
  RDS -.-> BACKUP
  OSS -.-> BACKUP
  ACC -.-> AUDIT
  ACC -.-> COST
~~~

**Explanation:** this is a **logical architecture**. It does not prove ALB, RDS, Redis, OSS, or queues actually run in HA mode. Reviewers must inspect **actual deployment/edition configs, zones, SLAs, and test outputs**—for example, checking that RDS runs an HA/primary-standby edition with primary and standby in distinct zones rather than assuming every single-endpoint RDS is multi-zone.

### 3.2. Three Diagrams Required in Every Submission

1. **Deployment diagram:** accounts, regions, availability zones, VPC/vSwitches, ECS/ACK/RDS/OSS, ALB, and ingress/egress paths.
2. **Data flow / trust boundary:** where TLS terminates, how PII/orders/invoices flow, which principals read/write, where decryption occurs, and audit trails.
3. **Dependency / failure-domain diagram:** single points of failure, blast radius of losing a node/zone/region, backup sources, and restore paths.

A diagram consisting only of service icons and "happy path" arrows **is insufficient**. It must depict **access direction, public/private boundaries, critical dependencies, and permissions**.

### 3.3. Inventory and Scope

| Field | Example | Purpose |
| --- | --- | --- |
| Account ID / resource group | `ACCOUNT_ID_REDACTED` / `shop-prod` | Avoid reviewing the wrong account |
| Region, AZs | `ap-southeast-1`, respective AZ A/B | Map failure domains |
| Resource ID, type, edition | ECS ID, ALB server group, RDS HA | Verify actual configuration |
| Owner / service | `team-checkout` | Assign remediation owner |
| Data classification | Public, Internal, Confidential | Drive encryption, access, retention |
| Dependencies | RDS, OSS, external payment | Assess failure impact |
| Billing method and tags | PAYG/Subscription, `cost-center` | Attribute costs |
| Logging / backup status | Job ID, retention, trails, restore dates | Evidence of recoverability |

Never include AccessKeys, secrets, card data, emails, or real customer lists in shared inventories.

## 4. Assessment Framework: Evidence, Findings, and Blocking Gates

### 4.1. Never Score by Gut Feel

Track every requirement along the chain:

~~~text
Requirement -> Architecture Control -> Evidence -> Test Result
            -> Finding/Residual Risk -> Owner -> Due Date -> Re-test
~~~

Example:

~~~yaml
# Study-team tracking format, NOT an Alibaba Cloud schema.
findingId: SEC-004
requirementId: BR-02
component: oss-invoices
control: "Private access + tenant-scoped download"
expected: "Tenant A cannot read Tenant B invoices"
observed: "Private bucket policy; cross-tenant negative test not run yet"
evidence:
  - "oss-bucket-policy-review-2026-12-01.md"
status: NOT_VERIFIED
severity: HIGH
owner: security-and-backend
dueDate: "2026-12-05"
decision: "Not yet approved for public production"
~~~

**Valid statuses:** `PASS` (verified with evidence), `FAIL` (evidence disproves compliance), `NOT_VERIFIED` (missing or unauthorized to test), `NOT_APPLICABLE` (justified exemption), and `ACCEPTED_RISK` (formally signed off by an authorized approver). Never mark `NOT_VERIFIED` as `PASS` just because "the console looks fine."

### 4.2. Rating Risk Before Tallying Points

| Severity | Examples | Handling Rule |
| --- | --- | --- |
| **Critical / P0** | Exposed root AccessKey, public PII invoices, SQL/tx bug causing double charges | **No-Go for production** until fixed/removed; high scores elsewhere cannot override |
| **High / P1** | Unrecoverable core DB backups, single ECS violating BR-09 | Fix before release or require strict formal exception |
| **Medium / P2** | Missing p95 alert, incomplete tags, moderately broad permissions | Assign deadline, owner, and compensating controls |
| **Low / P3** | Outdated diagram, sparse runbook details | Track in backlog with target date |

Critical/High/Medium/Low are **internal exercise conventions**. Do not expect an Alibaba Cloud checklist to automatically assign business risk severity. Assess risk across **Impact, Likelihood, Exposure, Detectability**, asset scope, and data regulations.

### 4.3. Supporting Quantitative Matrix

~~~text
Impact I:     1..5   (negligible to severe)
Likelihood L: 1..5   (rare to frequent)
RiskScore = I × L   (1..25, for review prioritization only)

1..4   Low
5..9   Medium
10..16 High
17..25 Critical
~~~

Thresholds are **illustrative**, not a substitute for qualitative judgment: a secret leak with low likelihood but catastrophic impact can still be P0. Post-remediation, record **residual risk** and re-test evidence. Never use simple multiplication to justify shipping with a severe vulnerability.

## 5. Security Pillar: Accounts, RAM, and Execution Privileges

### 5.1. Mandatory Questions

- **Account boundary:** are production, sandbox, and audit isolated? Is the management account free of daily business workloads?
- **Human identity:** do admins enforce MFA, use CloudSSO/federation/RAM roles properly, and avoid sharing root AccessKeys?
- **Machine identity:** does ECS use instance RAM roles, ACK use workload identity, and external CI use STS/OIDC where supported instead of AccessKeys in Git?
- **Least privilege:** can developers run `ram:AttachPolicy`, `oss:DeleteObject`, or `ecs:RunInstances` outside their approved scope?
- **Role trust:** who can assume each role? Are there overly broad cross-account trusts or missing principal/condition constraints?
- **Break-glass:** do emergency accounts/roles have owners, MFA, time limits, and auditing?

Per [RAM best practices](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control), avoid daily account-owner usage, never hardcode AccessKeys, enforce least privilege, and monitor usage. RAM enforces **Deny by default** and **explicit Deny overrides Allow**; however, a principal permitted to attach policies can escalate privileges, so audit **both trust policies and privilege-escalation paths**.

### 5.2. Evidence to Collect

| Control | Valid Evidence | Insufficient Claim |
| --- | --- | --- |
| Root AK unused | RAM security/governance report, owner sign-off, audit | "Not seen in Git" |
| Admin MFA | Verified policy and login assurance | "RAM user created" |
| Tight role trust | Trust policy JSON + audit of actual role assumptions | Only showing role name |
| Least privilege | Permission JSON + positive/negative tests, resource scopes | Group named `ReadOnly` |
| Cross-account isolation | STS caller identity + access assignments + deny tests | Accounts sit in the same Resource Directory |
| Secret rotation | Secret store, rotation cadence, zero-downtime rotation test | Encrypted once at creation |

**Keep negative tests safe.** Prefer policy analyzers, sandboxes, or DryRun where **actually supported** by the API. Never attempt deleting production RDS or audit trails just to prove access is denied.

### 5.3. Example Over-Privileged Finding

~~~yaml
findingId: SEC-001
observation: "Deployer role has AdministratorAccess attached"
impact: "Anyone holding this session can alter all resources, RAM, and data"
recommendation:
  - "Split deploy roles to exact ECS/ACK/OSS/RDS workflows needed"
  - "Restrict Resource/Condition where supported by APIs"
  - "Separate IAM administration from app deployment"
  - "Verify access-denied for out-of-scope operations"
acceptance:
  - "Policy review approved"
  - "Positive deploy test PASS"
  - "Negative privilege-escalation test PASS"
priority: CRITICAL
~~~

Never keep `Action:"*"`, `Resource:"*"` with the excuse "only trusted staff use it." Cloud permissions are technical boundaries, not trust assumptions.

## 6. Security Pillar: Networking, Public Exposure, and Application Layer

### 6.1. Verifying Real Access Paths

A VPC is a **network boundary**, not proof everything inside is private. Reviewers must inspect route tables, vSwitches, EIPs, NATs, Security Groups, NACLs, ALB listeners, and RDS/Redis endpoints.

| Path | Expected Configuration | Evidence / Test |
| --- | --- | --- |
| Internet → ALB | HTTPS/TLS per policy; only approved listeners | ALB listener, cert, redirect test |
| Internet → ECS | No persistent `0.0.0.0/0` SSH/RDP; admin via bastion/approved channel | SG rules, EIP inventory, lab port scan |
| ECS → RDS | Private VPC endpoint, scoped DB user, TLS as required | Network topology, connection test |
| ECS → Redis | Private endpoint, auth, network allowlist | Redis config, access test |
| API → Invoice OSS | Private bucket, server-side principal, short-lived signed URLs if used | Bucket policy, cross-tenant negative test |
| Egress → Internet | Restricted to needed routes/hosts; NAT/egress observed | Route/NAT policy and network logs |
| Service-to-service | Timeouts, auth, data handled per classification | Traces, contracts, token validation |

**Never mistake `0.0.0.0/0` for safe** just because a Security Group is named `private-sg`. Check whether instances hold EIPs, public IPs, or unintended exposure through ALB/API Gateway.

### 6.2. Condensed Threat Model

| Asset | Adversary / Attack Vector | Priority Controls | Verification |
| --- | --- | --- | --- |
| RDS orders | Leaked credentials / SQL injection | RAM/DB least privilege, prepared statements, private network | Code review, DB grant check, staging injection test |
| OSS invoices | IDOR / public bucket | Tenant authz, private bucket, short signed URL TTLs | Cross-tenant negative test, OSS ACLs |
| Spring Boot API | Request floods / dependency exhaustion | Rate limits/WAF as needed, timeouts/bulkheads | Bounded load test |
| Deployer identity | AccessKeys in CI logs | STS/roles, secret store, auditing | Secret scans, session logs |
| Container image/ECS | OS/package CVEs | Patch baseline, image scanning, minimal packages | Security Center/ACR scan + patch evidence |
| Audit logs | Operator deletes or tampers with logs | Separated permissions, long-term delivery | ActionTrail/SLS/OSS retention + access test |

Applications must enforce **tenant and object-level authorization** even when RAM/bucket policies scope resources. WAF **never replaces input validation**, auditing, and secure coding.

### 6.3. Fail-Closed Authorization on Critical Flows

If the identity service or permission store fails, never fail open to `ALLOW_ALL` just to preserve HTTP 200. If the payment provider times out, never treat payment as successful; use idempotency and reconciliation. This is the **security–reliability intersection**: graceful degradation suits secondary features like recommendations, never skipping money, tenant, or transaction checks.

## 7. Security Pillar: Data, Encryption, Secrets, and Lifecycle

### 7.1. Classifying Data by Sensitivity

| Data | Illustrative Class | Storage | Requirements |
| --- | --- | --- | --- |
| Public catalog | Public | OSS/CDN or RDS | Versioned cache; zero secrets |
| PDF invoices | Confidential | Private OSS | Tenant authz, TLS, encryption, backups, retention |
| Orders and addresses | Confidential / PII | RDS | Least-privilege DB user, encryption, backup/PITR, auditing |
| DB connection secrets | Secret | Secret manager/KMS as designed | Never in Git, logs, or container images; rotation |
| Access logs | Internal (may contain PII) | SLS | Masking/tokenization, role scope, retention |
| CI/IaC docs | Internal | Repos/governance docs | Reviews, zero secrets, immutable artifacts where needed |

Data owners determine official classifications; labels here do not replace legal or organizational retention rules.

### 7.2. Layer-Appropriate Encryption

- **In transit:** user → ALB over HTTPS; service-to-service and DB links use TLS per threat model and product support.
- **At rest:** OSS SSE-OSS/SSE-KMS and RDS/disk encryption per edition and policy. Inspect key policies, rotation, and lifecycle; availability varies by version and region.
- **Keys:** disabling or deleting a KMS key can render backups/ciphertext unrecoverable; reviewers must verify **restore roles hold decrypt permissions**.
- **Secrets:** use a secrets manager and temporary credentials; never leave `DB_PASSWORD` in logs, public manifests, or unprotected Terraform state.
- **Access and lifecycle:** align OSS versioning/retention/lifecycles and RDS backup retention with data owners.

**Common review error:** marking "Encryption: PASS" just because OSS SSE is turned on while a role grants overly broad `oss:GetObject`, signed URLs ignore tenant checks, or the KMS key is disabled. **Encryption does not replace authorization.**

## 8. Security Pillar: Logging, Detection, and Compliance

### 8.1. Distinct Roles of ActionTrail, Cloud Config, and Security Center

| Service / Tool | Question Answered | What Cannot Be Assumed by Default |
| --- | --- | --- |
| **ActionTrail** | Who called which admin API, when, and on which resource? | Does not log all **data events** by default; default management query window is 90 days |
| **Cloud Config** | Do resource configs match selected rules/compliance packs? | Does not prove the application lacks business-logic vulnerabilities |
| **Security Center** | Are there host/container vulnerabilities or alerts per edition? | Running an agent does not mean every CVE is patched |
| **SLS** | What do app/network/security logs record and how are they queried? | Logs may still be incomplete if ingestion, masking, or retention are misconfigured |
| **CloudMonitor/ARMS** | What do metrics/traces/alerts say about health and errors? | HTTP 200 does not prove transactions succeeded correctly |

Per [ActionTrail overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail), management events are queryable for **90 days** by default while **data events are not collected by default**; configure trails to OSS/SLS and select event types for longer retention. Per [Cloud Config compliance packages](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview), configuration rules detect open SGs, disabled encryption, and risky OSS permissions, reflecting only **enabled rules at evaluation time**.

### 8.2. Evidence Required for Acceptance

1. A real ActionTrail management event queried with timestamp, actor, action, resource ID, and request ID.
2. Long-term log delivery/retention if requirements exceed 90 days; auditors can read without deleting.
3. At least one Cloud Config compliance evaluation covering applicable resources, reporting both **non-compliant** and **not evaluated** items.
4. Security Center / ACR vulnerability scan findings with owners and remediation patch plans.
5. SLS/ARMS traces containing request IDs without unnecessarily logging plaintext tokens or PII.
6. Alert recipients and runbooks verified safely—never trigger a real security incident just to test alerting.

Never label every resource `COMPLIANT` merely because a compliance pack scores 100% on the **subset it checks**; resources outside rule scope still require inventory tracking.

## 9. Reliability Pillar: Failure Domains and High Availability

### 9.1. Layer-by-Layer Verification

| Tier | What Must Be Proven | Evidence |
| --- | --- | --- |
| Ingress | ALB holds healthy backends across designed zones | Listeners, server groups, health checks |
| Compute | No single-ECS dependency for node fault tolerance; ASG replaces hosts | Zone distribution, min/max, instance health |
| Application | Stateless web tier or externalized session management | Restart/replacement tests, session continuity |
| Database | RDS edition/HA/zones match RTO; backup/PITR enabled | RDS config and restore/failover evidence |
| Cache | Redis outage does not corrupt orders or trigger cache stampedes | Timeouts, fallbacks, DB load tests |
| Object storage | OSS access/permissions and storage class match goals | Bucket config, recovery points, API tests |
| Queues | Idempotent consumers, retries/DLQ, backlog handling | Queue metrics, replay tests |
| Networking | VPC/vSwitches, routes/NAT/egress align with failure domains | Network diagram and failover plan |

Alibaba Cloud separates **availability zones** within a region; placing ECS instances across zones mitigates single-zone outages without protecting against **region-wide outages**. RDS, OSS, Redis, and ALB offer different HA/replication semantics by edition and region; verify each product explicitly.

Per [ECS multi-zone availability architecture](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-data-backup-mechanism-and-high-availability-architecture), combining ALB, multiple ECS instances, and HA RDS reduces single points of failure, while surviving region loss demands a separate DR design.

### 9.2. What Happens When a Component Fails?

~~~mermaid
flowchart TD
  START["One ECS in Zone A stops serving"]
  H{"ALB detects unhealthy?"}
  B["Requests shift to Zone B ECS"]
  CAP{"Does Zone B have capacity for SLO?"}
  GOOD["Users still place / read orders accurately"]
  BAD["Load shedding or controlled 503"]
  R["ASG replaces node / on-call investigates"]
  START --> H
  H -->|"Yes"| B --> CAP
  H -->|"No / bad health check"| BAD
  CAP -->|"Yes"| GOOD
  CAP -->|"No"| BAD
  GOOD --> R
  BAD --> R
~~~

**Inspecting topology alone is not enough.** Measure how fast ALB marks targets unhealthy, Zone B's load capacity, ASG provisioning time, and dropped requests during cutover. **ALB can exhibit fail-open behavior when all backends fail health checks**, so health checks never replace application admission control and timeouts.

### 9.3. Distinguishing Scale-Out from High Availability

Auto Scaling adds/removes ECS instances per rules and quotas, without guaranteeing instant coverage for sharp spikes. If all replicas sit in one zone or share a single-AZ RDS SPOF, adding instances helps only partially. A system can **scale out** smoothly yet remain **vulnerable to zone outages**.

## 10. Reliability Pillar: SLIs, SLOs, Error Budgets, and Alerts

### 10.1. Measuring Business Outcomes, Not Just HTTP Status

An **SLI** is the indicator, an **SLO** is its target, and an **SLA** is a legal/business contract. Example definition for **BR-03**:

~~~text
eligible_request = valid, authenticated order-read request
good_request = returns accurate order data for authorized user within deadline

SLI_availability =
    count(good_request) / count(eligible_request)

SLO_availability = 99.9% per 30-day month
ErrorBudget = 1 - 0.999 = 0.1% of eligible requests
~~~

Under continuous steady traffic interpreted over time, **99.9% of a 30-day month** equates to roughly **43.2 minutes**, and **99.95%** to **21.6 minutes**. However, for **request-based** availability, error budgets derive from **eligible request counts**; never convert blindly to minutes when traffic fluctuates heavily.

### 10.2. Sample SLOs

| Flow | SLI | Hypothetical SLO | Evidence |
| --- | --- | --- | --- |
| GET order | Correct/authorized responses | 99.9% / 30 days | ARMS + business logs, negative tenant tests |
| GET order latency | p95 response time | < 500 ms at design load | Load test / canary traces |
| POST checkout | Accurate commit without duplicates | 99.95% deterministic outcomes | Transaction + idempotency tests |
| Invoice download | Authorized read of exact file | 99.9% per business window | OSS/API checks |
| Async email | Delivered or safely queued | Per product SLA | Queue lag/DLQ + worker status |

**Never define "availability = 200 / total"** if an API returns HTTP 200 with wrong order data, excessively stale values, or Tenant B's invoice to Tenant A. Enforce **business correctness checks**.

### 10.3. Actionable Alerts with Owners

| Alert | Illustrative Threshold | Recipient |
| --- | --- | --- |
| Checkout 5xx / transaction errors | Exceeds error-budget burn rate | SRE + app owner |
| Order p95 latency | > 500 ms across multiple valid windows | App owner |
| Healthy ALB backends | Below per-zone minimum | Platform on-call |
| RDS connections/replication | Exceeds edition threshold | DBA |
| Rising OSS 403/404 | Spikes per tenant/canary | App + security |
| Stale backup recovery point | RPO evidence exceeds target | DBA/storage |
| Budget forecast overrun | FinOps channel (not a real-time hard stop) | Owner + finance |

[CloudMonitor alert rules](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule) support metric thresholds; verify **exact metric names, periods, and evaluation logic** in the console. Application error rates generally require custom telemetry or ARMS rather than appearing out of the box in ECS metrics.

## 11. Reliability Pillar: Fault Isolation and Graceful Degradation

### 11.1. Mechanisms Reviewers Must Probe

- **Timeouts and deadlines:** every call to RDS, Redis, external payments, and recommendations enforces bounded timeouts.
- **Retries:** exponential backoff + jitter, overall deadlines, never blindly retrying transactions with unknown commit state.
- **Circuit breakers:** shed failing optional dependencies without sacrificing correctness; recommendations can degrade, payments cannot fake success.
- **Bulkheads:** thread/connection pools for optional/worker tasks cannot starve core checkout pools.
- **Load shedding:** return 429/503 appropriately under overload; never return 202 unless work is durably persisted.
- **Queues and DLQs:** critical events use outbox/idempotency/reconciliation; backlogs have owners and alarms.
- **Caching:** stale cache entries may serve catalogs per TTL, never stale prices, stock, or permissions to confirm transactions.

### 11.2. Core-Protection Test Scenario

~~~text
Scenario: recommendation service fails 100% for 5 minutes (staging)
Expected:
  - Order lookup continues returning accurate tenant-scoped data.
  - Circuit breaker stops hammering recommendation service once open.
  - Core p95 and success SLI stay within approved targets.
  - Logs/traces record fallback reason without leaking secrets.
  - Traffic recovers gradually when downstream heals without spiking.

No-Go:
  - Checkout fabricates successful payment results.
  - API returns another tenant's data.
  - Cache stampede overloads RDS and fails all requests.
~~~

Passing a circuit-breaker test does not replace testing **RDS, zone failures, or backup restores**. Every failure boundary requires targeted verification commensurate with risk.

## 12. Reliability Pillar: Backups, RPO/RTO, and Recovery Drills

### 12.1. Availability Is Not Recoverability

Multi-zone ALB/ECS handles hardware/zone outages; it **cannot recover accidentally deleted tables, ransomware, or data-corrupting bugs**. Distinguish clearly:

- **HA / failover:** keep serving across instance/zone outages.
- **Backup / versioning / PITR:** restore data to a chosen clean point in time.
- **Cross-region DR:** survive regional outages per target, accounting for replication lag and target-region readiness.
- **Restore drill:** empirical proof backups work and time measured until **business flows** recover.

### 12.2. Recovery Plan Table

| Component | Target RPO | Target RTO | Recovery Source | What Must Be Proven |
| --- | --- | --- | --- | --- |
| RDS MySQL orders | 15 minutes | 60 minutes | RDS backup/PITR per edition/config | Recovery point and transaction consistency |
| OSS invoices | 4 hours | 4 hours | Cloud Backup for OSS / versioning per need | SHA-256, metadata, tenant access |
| Stateless ECS | Reconstructible | Within service RTO | Images/IaC + configs/secrets | Provision new ECS and connect to RDS |
| Queue events | Per business semantics | Per backlog SLA | Durable queue/outbox/DLQ | Zero lost or duplicated business events |
| KMS/secrets | Per governance | Fast enough for restore | Key lifecycle + secret manager | Restore role can decrypt data |

**"15-minute RPO" does not simply mean scheduling backups every 15 minutes**: job runtime, failed backups, log retention, and replication lag can push actual recovery points further back. **RTO** spans detection, decision, provisioning, restore, validation, and traffic cutover.

### 12.3. Isolated Restore Drill

1. Pick a hypothetical incident and `T0`; record recovery point timestamp and source version.
2. Restore **into an isolated environment**—never overwrite production during an evaluation drill.
3. Verify account/region, IAM roles, KMS keys, networking, quotas, and storage.
4. Validate DB schema/rows, object checksums, tenant isolation, and canary order flows.
5. Measure **actual data loss window** and **time-to-service**.
6. Record `PASS/FAIL/NOT_VERIFIED`, owner, fixes, and re-test date.

Per [Alibaba Cloud Well-Architected disaster recovery](https://www.alibabacloud.com/help/en/well-architected/disaster-tolerance/), choosing backup-and-restore, warm standby, or active-active depends on **workload criticality and RPO/RTO**—never assume cross-region active-active fits every system.

## 13. Cost Pillar: Understanding the Bill Before Recommending Optimizations

### 13.1. Commonly Overlooked Billing Items

| Group | Products | Billing Considerations |
| --- | --- | --- |
| Compute | ECS, ECI/ACK nodes | Instance types, runtime hours, Subscription/PAYG/Spot, images, disks |
| Database | RDS MySQL | Edition, instance size, storage, backup space/traffic per plan |
| Ingress/network | ALB, EIP, NAT, Internet traffic | Instance/LCU/capacity units, bandwidth, egress, cross-zone |
| Storage | OSS, cloud disks, snapshots, backup vaults | GiB-month, request counts, storage tier, retrieval, replication |
| Security | WAF, KMS, Security Center | Edition, requests/keys/scans per rate card |
| Observability | SLS, ARMS, paid CloudMonitor features | Ingestion, indexing, storage, retention, traces |
| DR | Cross-region backups/replication and standbys | Destination storage, transfer, standby compute |
| Operations | Migrations, restore drills, support | Engineering effort, runbooks, tests, incident spend |

Per [Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/), costs filter by product, region, billing item, account, tag, and time. Billing data **lags** and is not a real-time meter; check **Bill Details** and data freshness before concluding a change lowered spend.

### 13.2. Hypothetical Monthly Comparison Model

Assume a **720-hour** 30-day month running two ECS instances continuously across two zones, HA RDS, ALB, active NAT, 100 GiB OSS, 250 GB egress, SLS, backups, and KMS. All unit prices are **exercise assumptions, not Alibaba Cloud quotes**, excluding taxes, coupons, discounts, FX, and overage tiers.

| Billing Item | Hypothetical Formula | USD / Month |
| --- | --- | ---: |
| 2 ECS compute | 2 × 720 × 0.12 USD/hour | **172.80** |
| RDS HA instance | 720 × 0.25 USD/hour | **180.00** |
| ALB (simplified) | 720 × 0.08 USD/hour | **57.60** |
| NAT Gateway (simplified) | 720 × 0.06 USD/hour | **43.20** |
| OSS storage | 100 × 0.025 USD/GiB-month | **2.50** |
| Internet egress | 250 × 0.08 USD/GB | **20.00** |
| SLS & monitoring | Fixed estimate | **18.00** |
| Backups/snapshots | Fixed estimate | **12.00** |
| KMS/secrets | Fixed estimate | **5.00** |
| **Hypothetical total** | | **511.10 USD** |

~~~text
Base estimate        = 172.80 + 180 + 57.60 + 43.20 +
                       2.50 + 20 + 18 + 12 + 5
                     = 511.10 USD/month

Contingency 20%      = 511.10 × 0.20 = 102.22 USD
Planning envelope    = 511.10 + 102.22 = 613.32 USD/month
~~~

This is a **budget-planning sanity check**. ALB, NAT, RDS, and other services have finer billing components, so you cannot multiply one assumed hourly rate to make real purchasing decisions. Real budgets require **exact region/edition/spec prices and traffic forecasts**, separating fixed vs. variable spend, minimum fees, and discount-ineligible items.

### 13.3. Load Sensitivity Analysis

Holding illustrative fixed items at **318.30 USD** while scaling ECS compute + egress proportionally:

| Scenario | Variable Factor | Formula | Monthly Total USD |
| --- | ---: | --- | ---: |
| Lower load | 0.70 | 318.30 + (172.80+20)×0.70 | **453.26** |
| Baseline demand | 1.00 | 318.30 + (172.80+20)×1.00 | **511.10** |
| Sustained peak | 1.50 | 318.30 + (172.80+20)×1.50 | **607.50** |

**Model limits:** fixed items step up if RDS/ALB scales or exceeds quotas, and costs do not scale linearly with requests across all services. The 0.70 scenario **does not automatically maintain HA** if minimum replicas are cut. Coordinate FinOps optimizations with SRE.

### 13.4. Who Owns the Costs?

Tag every resource with at least:

~~~yaml
# Governance recommendation, NOT an official import format.
environment: production
application: java-shop
service: checkout
owner: team-checkout
cost-center: commerce
managed-by: terraform
data-class: confidential
~~~

Tags used for governance/chargeback must be **enabled as cost allocation tags** and verified for billing-item support. [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) apply only to **bills generated after activation** and do not retroactively re-tag closed bills. Shared resources like ALB/NAT/SLS may require **cost center / financial unit rules** so they do not become "unowned" spend.

## 14. Cost Pillar: Optimizing Spend While Keeping SLOs

### 14.1. Impact-Based Optimization Matrix

| Optimization Idea | Benefit | Risk | Review Decision |
| --- | --- | --- | --- |
| Rightsize ECS from CPU/RAM/p95 | Lower compute spend | CPU/memory spikes and zone outages | Only after benchmarks and canarying |
| Auto Scaling for stateless web tier | Pay for load | Scale-in drops sessions if app is stateful | Check health, draining, min replicas |
| Savings Plan for steady baseline | Lower eligible unit costs | Unused commitments still bill | Model hourly baseline and instance-family roadmap |
| Spot for checkpointed batch jobs | Cheaper interruptible compute | Preemption | Never use as sole capacity for checkout |
| OSS lifecycle / IA / archive | Lower storage cost | Retrieval latency/fees can breach RTO | Classify hot/cold per data owner |
| Shorter SLS retention | Lower log bills | Insufficient forensic/compliance history | Adjust only after retention review |
| Remove NAT via private service access | Cut gateway/egress fees | Reachability and feature limits | Design routes/endpoints and test |
| Turn off one AZ to save money | Short-term savings | Violates zone-failure tolerance | **No-Go** while BR-09 stands |

Never optimize solely for **lowest monthly bill**; evaluate **cost per valid transaction, avoided downtime cost, and recovery cost**. A Savings Plan is a discount commitment and **does not reserve capacity**—peaks still need quotas, Auto Scaling, and budget for PAYG overages.

### 14.2. Budgets and Anomaly Detection

Recommended setup:

- Monthly **Cost Budget** per workload/account with **50% / 80% / 100%** or history-calibrated thresholds.
- Alerts routed to owner/Finance/on-call backed by a runbook inspecting ECS instance-hours, egress, logs, snapshots, and backup replication.
- **Cost Analysis / Bill Details** sliced by account, product, region, billing item, instance, and cost-center.
- **Anomaly Detection** or monitoring rules per supported capability; never treat budget alerts as hard caps.
- Quotas, IaC reviews, tag policies, test-environment TTLs, and Auto Scaling max caps to bound exposure.

Budget notifications and Cost Analysis have **data latency**; if someone launches hundreds of ECS instances in minutes, waiting for a 100% budget email will **not** stop the bill. Reviewers must verify technical/operational guardrails and active owners.

## 15. Three-Pillar Trade-Offs: Picking a Defensible Option

### 15.1. Comparing Three Designs

| Option | Security | Reliability | Cost | When Appropriate |
| --- | --- | --- | --- | --- |
| **A — Minimal Lab/POC**: 1 ECS + single-zone DB, no DR | Basic IAM/network achievable | Single points of failure; fails BR-09 | Lowest | Non-production only with signed risk acceptance |
| **B — Production baseline**: ALB + 2 cross-zone ECS + HA RDS + private OSS + backups | IAM, TLS, audits, secret hygiene | Survives node/zone loss per tests; residual region risk | Moderate | Matches BR-03/BR-09 once drills pass |
| **C — Cross-region DR**: B + cross-region standby/replication | Extra key/IAM/cross-region governance demands | Adds region-failure path; RTO/RPO depend on lag/drills | Higher, complex ops | Required only when business mandates region resilience |

**Recommendation for hypothetical Java Shop:** choose **B** as the release target because BR-09 requires surviving one zone and BR-10 omits region failure. Option B is not an automatic PASS: RDS HA edition, failover capacity, restore drills, tenant security, and cost estimates still must be proven. Option C is a **conditional upgrade**, not something to buy by default on the premise that "more services are better."

### 15.2. Sample Architecture Decision Record (ADR)

~~~markdown
# ADR-007 — Multi-zone baseline for Java Shop

Status: PROPOSED
Context:
  - BR-03 availability >= 99.9% per business SLI
  - BR-05 RTO 60 minutes / RPO 15 minutes
  - BR-09 tolerate loss of one ECS/zone
  - BR-10 full region outage out of scope

Options:
  A: Single ECS + single-zone database
  B: 2 cross-zone ECS + ALB + HA RDS + restore plan
  C: B + cross-region standby

Decision: Select B pending passing failover/restore and security verification.
Trade-offs:
  - Higher cost than A, but eliminates obvious single points of failure.
  - Lacks region-wide DR; accepted for a bounded period.
  - C requires added KMS/networking/replication/drills and spend.
Evidence needed:
  - Tenant isolation PASS
  - Single ECS/zone failure test PASS
  - RDS backup restore drill PASS
  - 30-day cost estimate approved
Owner: architecture-lead
Approvers: security, SRE, product-owner, finance
~~~

This is an **ADR document example** presented inside a code fence, not an instruction to create extra files outside this lesson. Reviewers must replace placeholders with real data before production sign-off.

## 16. Composite Scorecard with Blocking Gates

### 16.1. 100-Point Scale

| Pillar | Item | Max Points |
| --- | --- | ---: |
| **Security** | Identity/RAM/trust and least privilege | 10 |
| | Network boundaries, TLS, tenant authz | 7 |
| | Data encryption, key/secret lifecycle | 8 |
| | ActionTrail/Cloud Config and audit retention | 5 |
| | Vulnerabilities, image/OS patching, secure pipeline | 5 |
| **Security subtotal** | | **35** |
| **Reliability** | SLIs/SLOs and load evidence | 7 |
| | Multi-zone / failure domains / capacity | 8 |
| | Backup/restore/DR & RTO/RPO evidence | 9 |
| | Timeout/retry/bulkhead/queue correctness | 6 |
| | Monitoring/alerts/on-call/runbooks | 5 |
| **Reliability subtotal** | | **35** |
| **Cost** | Inventory, bill granularity, tags/owners | 6 |
| | Rightsizing/elasticity/commitment evaluation | 6 |
| | TCO forecast and best/base/worst scenarios | 5 |
| | Budgets, anomaly response, lifecycle | 3 |
| **Cost subtotal** | | **20** |
| **Evidence & governance** | Links, timestamps, test results, ADRs, owners | **10** |
| **Total** | | **100** |

Score each line strictly from **verified evidence**, not the number of services drawn on a diagram. `NOT_VERIFIED` items **cannot earn full marks**. Partial proof earns partial credit with reasons documented; reviewers can tailor weights before starting a review, never retroactively to boost a team's score.

### 16.2. Release Go/No-Go Gate

**Score ≥ 80 does not automatically grant Go-Live.** Before production, all gates must hold:

1. Zero unresolved **Critical/P0** findings; High/P1 items follow strict risk-acceptance rules.
2. Tenant authz/isolation, credential hygiene, and admin privileges verified.
3. Required business SLOs and fault tolerance backed by **evidence** or formal owner-approved scope reductions.
4. Recovery points and restore drills meet mandatory RPO/RTO—or trigger **No-Go**.
5. Cost estimate, owner, budget, spend guardrails, and rollback plan exist.
6. Explicit record of **who signed off, when, and on which architecture/revision**.

A submission scoring 95/100 with a **`public-read` invoice OSS bucket** is still an automatic **No-Go**. Never average away a sensitive data exposure.

### 16.3. Example Summary Outcome

| Pillar | Hypothetical Score | Top Gaps |
| --- | ---: | --- |
| Security | 27/35 | Overly broad deployer role, incomplete tenant negative tests |
| Reliability | 23/35 | RDS backups exist without restore drill or zone failover test |
| Cost | 15/20 | Unallocated NAT/SLS costs and missing peak load forecast |
| Evidence | 7/10 | Several items lack timestamps/sources |
| **Total** | **72/100** | **NO-GO** until blockers are resolved |

These are **hypothetical results illustrating assessment formatting**, not live measurements. Reviewers must publish **findings, owners, due dates, and re-test gates**, never just "72 points — needs improvement."

## 17. Risk Register and Remediation Backlog

### 17.1. Sample Actionable Findings

| ID | Description | Severity | Required Action | Owner | Acceptance Evidence |
| --- | --- | --- | --- | --- | --- |
| SEC-001 | Deployer role has overly broad RAM permissions | Critical | Replace with workflow-scoped policy, tighten trust, run negative tests | Security | Policy JSON + tests |
| SEC-002 | Cross-tenant isolation of invoices unproven | Critical | Enforce object authz and test cross-tenant access | Backend/Security | Integration test + logs |
| REL-001 | RDS backups configured, never restore-tested | High | Restore to isolated instance and verify transactions | DBA | Job ID, measured RPO/RTO |
| REL-002 | Single-zone survival capacity unproven | High | Run load/failover test; inspect ALB/ASG/RDS | SRE | SLIs, timestamps |
| COST-001 | Shared NAT and SLS lack cost owner | Medium | Define cost-center rules and audit tags | FinOps | Allocation report |
| COST-002 | Budget lacks active alert recipients | Medium | Add recipients and on-call runbook | FinOps | Budget screenshot/record |
| GOV-001 | Architecture diagrams diverge from live resources | Medium | Sync IaC/inventory and peer review | Architect | Diagram version + diff |

**Severities here are illustrative** for Java Shop's business rules; the same issue in a non-sensitive test workload might rank lower. For any active production data exposure, trigger incident response immediately rather than merely logging a backlog item.

### 17.2. Separating Quick Wins from Structural Changes

- **Quick wins:** trim excess permissions, enable MFA, lock down public Security Groups, add budget recipients, tag ownership, configure backup alerts.
- **Medium changes:** separate audit and deploy roles, tune ALB health checks, increase replicas, deploy long-term log delivery/retention, write restore runbooks.
- **Structural changes:** migrate single-zone to multi-zone, data migrations, account separation, cross-region DR, comprehensive IaC/governance.

Never prioritize solely by ease of fix. **Critical exposures** take precedence over minor cost savings; large structural changes require rollback plans and deep testing.

## 18. 30/60/90-Day Improvement Roadmap

| Phase | Goal | Activities | Acceptance Gate |
| --- | --- | --- | --- |
| **0–30 days** | Close Critical blockers | RAM least privilege, MFA, tenant isolation, RDS backup/restore PoC, inventory/tags | Security reviewer + DBA sign-off |
| **31–60 days** | Achieve SLOs and observability | Multi-zone failover test, load test, alerts, ActionTrail trail, RDS/OSS drills | SRE verifies SLI/RTO/RPO |
| **61–90 days** | Optimize costs and governance | Rightsizing, Savings Plan review if baseline steady, cost-center allocation, anomaly runbooks | FinOps + business sign off cost/risk |

The 30/60/90 schedule is an **illustrative governance framework**. Any open P0/Critical blocker must be fixed **before production**—never wait 30 days while customer data sits exposed. Tune owners, due dates, and dependencies to business impact.

### 18.1. Every Remediation Requires a Re-Test

~~~text
Finding ID: REL-001
Before: Backup configured; no restore evidence.
Action: Restore RDS to isolated target and run validation.
Success criteria:
  - Recovery point documented and within RPO target.
  - DB schema and business transactions verified.
  - End-to-end application flow restored within RTO.
  - KMS/roles/network validated.
Owner: DBA + SRE
Review: Security + Architecture Board
Status: OPEN until evidence PASS
~~~

A `CLOSED` change ticket alone does not prove a control works; reviewers need post-change outputs and re-measured evidence.

## 19. Gate-Driven Practice Plan (Go/No-Go)

### Gate 0 — Confirm Scope and Safety

- Use only authorized accounts; confirm account ID, region, resource owners, and resource groups.
- Clarify whether **read-only auditing** of live resources is allowed or whether the review uses **sandbox/diagrams** only.
- Lock architecture version, review date, SLO/RTO/RPO targets, and budget.
- Never use owner accounts or root AccessKeys for convenience; never include secrets in submissions.
- List **off-limits actions**: live customer resources, account deletion, production failovers, disabling backups/audits.

### Gate 1 — Data Collection

1. Compile the resource inventory by account/region/zone/edition.
2. Draw deployment, data-flow, and failure-domain diagrams.
3. Collect redacted RAM policies/trusts, VPC/SGs, OSS bucket policies, RDS configs, and secret/KMS policies.
4. Collect ActionTrail/Cloud Config evaluations, monitoring/ARMS metrics, and representative logs.
5. Collect cost breakdowns by billing item, tags, active discounts, and budget rules.
6. Record **data freshness**: timestamp, source, collector, and caveats for every artifact.

### Gate 2 — Static Assessment

Mark every control `PASS`/`FAIL`/`NOT_VERIFIED`/`NOT_APPLICABLE` with severity. Inspect **trust boundaries** and dependencies first. **Never score by service name**: "has RDS" does not prove HA; "has ActionTrail" does not prove long-term log retention.

### Gate 3 — Controlled Dynamic Testing

In an approved sandbox/staging environment, run:

- Positive and negative RAM permission tests.
- Cross-tenant authorization tests for invoices.
- Load tests against SLI/SLO targets with stop conditions.
- Loss of a **simulated/staging instance** while observing ALB/ASG.
- Recommendation dependency failure via test double/proxy.
- Isolated restore from a recovery point.
- Budget/alert config review (**never spend up to thresholds** just to trigger test emails).

If dynamic testing is unauthorized, record `NOT_VERIFIED` and specify **evidence required before production**—never fabricate results.

### Gate 4 — Trade-Offs and Decisions

Compare Options A/B/C with best/base/worst-case estimates, stating 3 key benefits and 3 major risks of the chosen path. Sign the ADR, any risk acceptances, the remediation backlog, and the 30/60/90-day plan.

### Gate 5 — Re-Test and Acceptance

Switch a finding to **`PASS`** only with supporting evidence. Confirm:

1. Zero unresolved Critical issues.
2. Security boundaries and business-correctness tests pass.
3. SLO/failover/restore drills pass or carry formal scope-reduction sign-offs.
4. Cost report covers ineligible items, cost tags, and budgets.
5. ADRs, runbooks, owners, and rollback/re-test paths are unambiguous.

## 20. Sample Test Suite for Learners

| ID | Test | Expected | Evidence |
| --- | --- | --- | --- |
| T01 | STS identity and permission review | Correct account/role, zero root AKs | Caller identity, policy JSON |
| T02 | Deployer blocked from out-of-scope IAM actions | Deny | Policy evaluation or sandbox dry-run |
| T03 | Tenant A requests Tenant B's invoice | 403 or contract-defined denial | Integration logs without PII |
| T04 | Anonymous read on OSS invoice bucket | Deny | Bucket policy/object ACL + negative test |
| T05 | Staging API pod/ECS fails | Traffic shifts to healthy replica | ALB healthy targets and SLIs |
| T06 | Downstream recommendation returns 5xx | Core flow remains accurate; fallback metric increments | Traces / fallback ratio |
| T07 | Isolated RDS restore | RPO/RTO/data verified | Recovery point ID, timestamps, checks |
| T08 | Verify application alert | On-call receives alert and knows runbook | CloudMonitor/ARMS alert config |
| T09 | Cloud Config + ActionTrail evaluation | At least one real record/event | Rule evaluation / trail event |
| T10 | Tag cost allocation / unowned spend | Owners and exceptions documented | Cost Analysis / Bill Details |
| T11 | Budgets and forecasts | Scope/thresholds/recipients accurate | Budget record, latency notes |
| T12 | Review summary | Scores, blockers, ADR, owners, re-tests | Complete architecture assessment pack |

**All numbers and results in this guide are illustrative samples**, not assertions that T01–T12 were run against live cloud accounts.

### 20.1. Dynamic Testing Stop Conditions

Abort load/failure tests immediately if shared-environment core SLOs degrade, RDS/queues risk data loss, bills exceed approved caps, traffic touches production out of scope, or no owner is available to intervene. **Never run chaos tests on production** just to score points on a rubric.

## 21. Assessment Artifacts to Submit

| Illustrative Output File | Contents |
| --- | --- |
| `architecture-overview.md` | Scope, assumptions, deployment and failure-domain diagrams |
| `data-flow-threat-model.md` | Trust boundaries, assets, tenant security, threats, controls |
| `security-review.md` | RAM/STS, network, OSS/RDS/KMS, auditing, vulnerabilities with evidence |
| `reliability-review.md` | SLIs/SLOs, failover, timeouts/retries, backup/DR drills |
| `cost-review.md` | Inventory, billing categories, base/best/worst, rightsizing, budgets |
| `architecture-scorecard.md` | 100-point rubric and finding-backed rationale |
| `risk-register.yml` | Finding IDs, priorities, residual risks, owners, due dates |
| `architecture-decision-record.md` | A/B/C comparison, decision, trade-offs |
| `test-evidence.md` | T01–T12, timestamps, resource scopes, `PASS/FAIL/NOT_VERIFIED` |
| `remediation-roadmap.md` | Action plan, dependencies, re-testing |
| `operations-runbook.md` | Alerts, on-call, recovery, rollback |
| `architecture-review-summary.md` | One-page executive Go / Conditional / No-Go recommendation |

These filenames are **illustrative learner deliverables**, not requests to create extra files inside the module directory while authoring this Markdown lesson.

### 21.1. Sample Executive Summary

~~~markdown
# Architecture Review — Java Shop / 2026-12

Review scope: workload account, region A, staging evidence
Evidence freshness: YYYY-MM-DD, time zone + source
Security score: 27 / 35
Reliability score: 23 / 35
Cost score: 15 / 20
Evidence score: 7 / 10
Total: 72 / 100

Decision: NO-GO
Critical blockers:
  - SEC-001: deploy role too broad
  - SEC-002: invoice cross-tenant authz lacks evidence
High findings:
  - REL-001: RDS restore drill incomplete
  - REL-002: zone failure lacks test evidence
Financial baseline: 511.10 USD/month (hypothetical rates)
Planning envelope: 613.32 USD/month (includes 20% buffer)
Next review: YYYY-MM-DD
Approvers: Security / SRE / Business / Finance
~~~

Figures and names in the template **are hypothetical**. A real report must link directly to **evidence** and show the latest finding status at approval time.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Scoring "service exists" instead of "control works" | Assumed HA/audits/backups fail in reality | Test + gather evidence per requirement |
| Drawing only logical boxes, skipping account/trust boundaries | Misses cross-account/tenant leaks | Data-flow and RAM trust reviews |
| Equating encryption with full security | Private OSS/tenant rights or KMS misconfigured | Verify authorization + key lifecycle |
| Using HTTP 200 as the business SLI | Wrong data returning 200 masks failures | Add business-correctness metrics |
| Placing 2 ECS in one zone and calling it "multi-zone" | Single zone outage kills both | Verify AZ placement and failover tests |
| Having backups without ever running a restore | RTO/RPO remain unproven | Run isolated drills and measure recovery |
| Rightsizing solely from average CPU | Under-provisioned for peaks and zone failovers | Check p95/p99 + load tests + min replicas |
| Buying Savings Plans sized to one peak day | Over-committed spend wasted all year | Base on hourly baseline and roadmap |
| Assuming budget alerts stop runaway spend | Spend accrues before email arrives | Quotas/TTLs/cost controls and on-call |
| Tagging resources without enabling cost allocation tags | Bills remain unallocated | Enable tags and verify sync timing |
| Viewing ActionTrail only in the console | History older than 90 days expires | Configure trails to SLS/OSS with retention |
| Treating `NOT_VERIFIED` as `PASS` | Releases ship unverified | Keep accurate status and enforce re-tests |
| Using 95/100 to override an open P0 | Severe data/financial risk left exposed | Enforce No-Go gates independent of score |
| Breaking live prod systems for screenshots | Outages, data loss, or surprise fees | Use sandbox/staging, stubs, and approvals |
| Writing roadmaps saying only "should improve" | Nothing gets fixed or tracked | Assign owners, due dates, acceptance tests |

## 23. Self-Check and Board Discussion Questions

1. Why can't security, reliability, and cost be evaluated as three independent scores averaged together?
2. Among Options A/B/C, why does Option B fit tolerating one zone loss without full-region DR?
3. If the deployer role uses `AdministratorAccess` while ECS runs smoothly and bills stay low, does the release decision change?
4. What is the difference between **management events** and **data events** in ActionTrail?
5. Why does **Cloud Config compliant** status not prove Spring Boot lacks an IDOR vulnerability?
6. Why does 99.9% request-based availability not equal exactly 43.2 minutes of downtime under uneven traffic?
7. Do two ECS instances in different zones sharing one single-zone database achieve end-to-end multi-zone HA?
8. How does a 15-minute RPO differ from taking a backup every 15 minutes?
9. Can you mark `RTO=PASS` solely because a restore job reported success? Which timestamps must be included?
10. If Redis fails, why can an unbounded fallback directly to RDS worsen reliability?
11. Why is long-term log retention both a security and a cost question? Who approves retention?
12. Why is "2 ECS × hourly rate" insufficient to describe an application's TCO?
13. What principle guides sizing a Savings Plan to the baseline rather than peak traffic?
14. Can a system scoring 92/100 go live without cross-tenant invoice isolation tests?
15. When lacking production access for testing, how should conclusions and roadmaps be written honestly?
16. Distinguish **accepted risk** from **not verified**. Who has authority to sign off residual risk?
17. What verifies that resizing instances or disks did not corrupt data?
18. When a cost-cutting change pushes RTO past its target, what evidence and decision should the board demand?

## 24. Alibaba Cloud References

These official sources support evaluating **security, HA/DR, observability, and FinOps** models. Menu names, editions, regions, and prices may change—always re-verify against the target account:

1. [RAM — Best practices for identity and access management](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control) — human/machine identities, least privilege, AccessKeys.
2. [RAM — How RAM evaluates policies](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process) — deny-by-default, explicit deny.
3. [RAM — Authorization scopes](https://www.alibabacloud.com/help/en/ram/policy-models) — account and resource-group scopes.
4. [ECS — Security and compliance best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/safety-governance-guidelines/) — OS, IAM, network, security auditing.
5. [Cloud Config — Compliance packages overview](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview) — evaluable resources and rules.
6. [Cloud Config — Create a compliance package](https://www.alibabacloud.com/help/en/cloud-config/latest/create-a-compliance-package) — resource results and compliance checks.
7. [ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — management/data events and retention.
8. [ActionTrail — Trail overview](https://www.alibabacloud.com/help/en/actiontrail/user-guide/trail-overview) — long-term event delivery to OSS/SLS.
9. [ECS — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones) — AZ isolation and failure domains.
10. [ECS — Backup and high availability architecture](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-data-backup-mechanism-and-high-availability-architecture) — multi-zone HA, ASG, ALB, RDS.
11. [Well-Architected Framework — Disaster recovery](https://www.alibabacloud.com/help/en/well-architected/disaster-tolerance/) — RTO/RPO, standbys, and recovery strategies.
12. [CloudMonitor — Create an alert rule](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule) — metrics, notifications, alerts.
13. [ECS — Monitoring and logging](https://www.alibabacloud.com/help/en/ecs/user-guide/monitoring-and-logging) — CloudMonitor, SLS, ActionTrail, disk metrics.
14. [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — cost reports, filters, forecasts, data latency.
15. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — non-retroactive tagging.
16. [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — cost budgets, alerts, estimate-to-actual.
17. [Expenses and Costs — Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown) — allocated costs and version limits.
18. [Expenses and Costs — Financial units](https://www.alibabacloud.com/help/en/user-center/cost-center-1) — allocating shared costs.
19. [ECS — High-availability deployment](https://www.alibabacloud.com/help/en/ecs/user-guide/deploy-a-high-availability-architecture) — multi-instance example.

**Conclusion:** an Alibaba Cloud architecture deserves board approval only when it connects **business requirements → topology and trust boundaries → security controls → SLIs/SLOs and failure-domain tests → backup/restore evidence → TCO/budgets → risk register and ADRs → re-testing**. Scores give the big picture, yet **empirical evidence and No-Go gates** are what protect customer data, transaction continuity, and long-term costs.
