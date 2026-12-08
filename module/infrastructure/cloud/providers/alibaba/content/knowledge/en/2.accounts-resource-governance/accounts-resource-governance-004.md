# Account Design for Development, Testing, and Production Environments

## 1. Why Is Account Structure an Architectural Decision?

On Alibaba Cloud, an account is not merely a place to log in and create virtual machines. An account is also a **governance boundary** tied to access permissions, resources, quotas, billing, activity logs, and the blast radius when failures occur. If development, testing, and production applications share a single account without strict design, a single mistake can affect customer-facing data or systems.

For example, a developer runs a cleanup script for expired resources. If the same credentials have permission to delete databases across all environments and the script targets the wrong region, the incident can directly impact production. Proper account organization limits the **blast radius**, clarifies who can do what, simplifies cost allocation, and reduces the chance of mixing up environments.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across account, authorization, VPC, ECS, OSS, database, container, serverless, and event integration services. This lesson in the **Accounts and Resource Governance** chapter focuses on how to partition accounts to support infrastructure that is **secure, scalable, observable, and cost-controlled** throughout the software development lifecycle.

After this lesson, learners can:

- Distinguish **Alibaba Cloud account**, **RAM identity**, **Resource Directory**, **resource group**, and **tag**.
- Propose account models for development (dev), testing/staging (test), and production (prod), and explain the trade-offs.
- Design human and CI/CD access paths into the right environment following least privilege.
- Isolate networking, data, secrets, logs, and billing across appropriate boundaries.
- Describe procedures for provisioning accounts, onboarding to operations, reviewing, and decommissioning resources.

## 2. Understanding Governance Units Correctly

The concepts below differ in scope. You cannot replace an account boundary with tags or resource groups and assume equivalent isolation.

| Concept | Primary role | Creates an independent account boundary? | Example |
|---|---|---|---|
| **Alibaba Cloud account** | Entity owning/managing resources, configurations, and permissions within the account scope | **Yes** | `app-prod` |
| **RAM user / RAM role / RAM policy** | Identities, delegation, and access policies | No; operates within account access control | Role for production deploy pipeline |
| **Resource Directory (RD)** | Organizes multiple accounts into a governance tree supporting centralized controls | Manages independent accounts, does not merge them into one | Folder `Workloads/Production` |
| **Resource group** | Groups supported resources inside **one** account for management, filtering, authorization, or allocation | No | Group `shop-payments` in prod account |
| **Tag** | Attaches key/value metadata to tag-supported resources | No | `environment=prod`, `owner=commerce` |
| **Region / zone** | Geographic scope and infrastructure location | Does not replace an account boundary | Choose region near users, multi-zone for HA |
| **VPC / vSwitch** | Network segmentation, subnets, and routing paths | Is a network boundary, does not create a new account | Dedicated production VPC |

A **RAM user** is an identity created inside an account, not an independent Alibaba Cloud account. A **RAM role** is typically used to obtain temporary permissions when assumed by an eligible principal, such as a workload, person, or pipeline. Using roles and short-lived tokens reduces the risk of exposing static access keys.

**Resource Directory** organizes and manages multiple accounts, typically comprising a management account, folders, and member accounts. Centralized governance capabilities such as control policies, centralized access assignment, consolidated finance, or log aggregation depend on service support, configuration, permissions, and organizational prerequisites. **A control policy does not grant access on its own**: an action still must be allowed by RAM and pass relevant control layers.

## 3. Distinguishing Dev, Test, and Prod Environments

Each environment serves a different purpose; this must be reflected in accounts, permissions, data, budgets, and change processes.

| Criterion | Development (dev) | Testing/Staging (test) | Production (prod) |
|---|---|---|---|
| Goal | Feature development, rapid experimentation | Integration, regression, performance, and release testing | Serving real users and business data |
| Stability | Can be reset on schedule | Must remain stable during test cycles | Clear SLOs and recoverability |
| Data | Synthetic or scrubbed of sensitive info | Representative test datasets, anonymized if sourced from prod | Real data with strict protection and retention policies |
| Operational permissions | Developers relatively flexible within project scope | QA team and pipelines by role | Deploy via controlled pipelines; manual access heavily restricted |
| Infrastructure changes | Frequent, automated, capped by quotas | Aligned with test/release schedule | Reviewed, approved, with rollback plan |
| Backup, recovery | Based on test data value | Based on bug reproduction and test needs | RPO/RTO, backups, restore drills, and on-call accountability |
| Cost | Low cap, short-lived resource cleanup | Capped per test campaign | Budgeted, capacity-forecasted, optimized considering SLOs |
| Observability | Application errors and development progress | Correctness, test results, performance tests | SLOs, 24/7 alerting per SLA, and auditing |

**Staging** can be a separate environment from general testing if the product is large enough. Smaller teams may share the `test` account while clearly separating VPCs/resource groups, data, and workflows. When heavy load testing risks interfering with acceptance testing, consider adding a dedicated account.

## 4. Three Account Partitioning Models

### 4.1. One Account for All Environments

```text
alibaba-cloud-account
  ├── resource-group: dev
  ├── resource-group: test
  └── resource-group: prod
```

This model is simple for experiments, classroom labs, or short-lived POCs. However, many service quotas, IAM context, administrators, resource lookups, and configuration risks are concentrated in the same account. Resource groups and tags help with organization, but **do not prevent a broadly privileged principal from operating across environments**. If user data or production workloads have reliability requirements, avoid treating this as the default structure.

### 4.2. One Account per Environment

```text
org-management-account
  ├── app-dev-account
  ├── app-test-account
  └── app-prod-account
```

This is the **recommended starting point for a business application**:

- Relatively clear isolation of resources, IAM, configurations, and costs.
- Credentials and deployment pipelines are separated per account, reducing the risk of a dev script modifying production.
- Different security baselines, quotas, budgets, and change policies can be enforced.
- Easy to identify which account is experiencing an error or incurring costs.

In return, you must manage multiple accounts, replicate network/service setups in a controlled manner, and organize centralized access mechanisms. Independent accounts do not guarantee absolute isolation if broad roles are still granted to the same identity or environments are needlessly interconnected over the network.

### 4.3. Multi-Account Model by Function and Environment

For larger systems, add dedicated accounts for security, logging, and shared resources:

```text
Resource Directory
  ├── Management account  (org governance, high control)
  ├── Security folder
  │   ├── security-operations-account
  │   └── audit-logs-account
  ├── Shared Services folder
  │   └── shared-tooling-account
  └── Workloads folder
      ├── NonProduction folder
      │   ├── shop-dev-account
      │   └── shop-test-account
      └── Production folder
          └── shop-prod-account
```

You do not need to open as many accounts as in the example right away. Add accounts only for concrete reasons: the security team needs independence from application teams, multiple teams share a build system, or costs and permissions must be separated by product. Each account adds administrative, connectivity, reporting, and incident-handling overhead.

### 4.4. Rules for Selecting a Model

| Condition | Suggestion | Reason |
|---|---|---|
| Classroom/POC without real data | A single sandbox account with quotas, budget, and deletion deadline may suffice | Simple, inexpensive, easy to clean up |
| Real product, single team | At least separate dev, test, and prod accounts | Clearer operational boundaries with moderate complexity |
| Multiple applications and dev teams | Accounts by workload + environment; organized via RD | Transparent ownership, cost centers, and blast radius |
| Independent security/log management needed | Add security/audit account | Limits ability of workload operators to erase audit trails |
| Multiple regions or DR requirements | Evaluate accounts, networks, and data at regional and incident-scenario levels | Separating accounts does not automatically create disaster recovery |

## 5. Designing the Resource Directory Tree and Ownership

A good Resource Directory structure reflects **who is accountable, which policies apply, and which risks need isolation**. Account names should be short and distinguish product, environment, and purpose—for example: `commerce-dev`, `commerce-test`, `commerce-prod`, `platform-logging`.

For each account, maintain a minimum profile:

| Field | Illustrative example | Meaning |
|---|---|---|
| Account alias/ID | `commerce-prod` / ID stored in controlled config repo | Target identifier for pipelines and reports |
| Business owner | Commerce product owner | Accepts costs and risk levels |
| Technical owner | Platform team | Administers infrastructure and handles incidents |
| Environment | `prod` | Change/review rules and data protection level |
| Cost center | `CC-COMMERCE` | Cost allocation |
| Allowed regions | Approved region list | Data residency, latency, and cost |
| Recovery target | Agreed RPO/RTO | Criteria for selecting services/backups |
| Logging destination | Controlled log account and storage location | Incident investigation and auditing |
| Escalation | On-call response channel with owner | Ensures alerts are not missed |

The management account should avoid running routine workloads. The person operating Resource Directory does not need to also hold administrative rights over the production database. Establish role assignments before provisioning permissions, because refactoring permissions after many applications depend on them is much harder.

## 6. Access Model: Humans and Machines

### 6.1. Building a Permission Matrix

An initial authorization example:

| Role | Dev account | Test account | Prod account |
|---|---|---|---|
| Developer | Deploy/read logs within project scope | Read, assist testing when granted access | Limited read-only when investigating issues |
| QA | Read logs and appropriate test data | Run tests, deploy test builds per workflow | No default access to user data |
| CI/CD role | Create/update allowed resources in dev | Deploy builds via test pipeline | Deploy via approval gate with scoped permissions |
| Platform SRE | Administer within assigned scope | Administer within assigned scope | Operate and remediate with audit trail; separation of duties |
| Security/Audit | Read required configurations and logs | Read required configurations and logs | Read events and audit logs; alter policies via change process |
| Emergency role | As defined | As defined | Controlled emergency access, logged and reviewed post-use |

Root account privileges are highly sensitive: protect credentials, enable MFA, and avoid using root for daily operations. Personnel should access accounts through managed identities, such as federated sign-in / CloudSSO where supported, and then assume roles into member accounts. Machines and pipelines should receive short-lived credentials whenever possible; never use root AccessKeys or embed secret keys in source code.

### 6.2. Cross-Account Access Flow

```mermaid
flowchart LR
    DEV["Developer / QA"]
    ID["IdP / CloudSSO or centralized login"]
    CI["CI/CD pipeline"]
    DROLE["RAM role in dev"]
    TROLE["RAM role in test"]
    PROLE["RAM role in prod"]
    GATE["Tests + release approval"]
    DEV --> ID
    ID --> DROLE
    ID --> TROLE
    CI --> DROLE
    CI --> TROLE
    CI --> GATE --> PROLE
```

This diagram illustrates **design intent**; it does not automatically establish trust relationships or imply every environment supports the exact same identity federation setup. When using cross-account RAM roles, explicitly configure trusted principals, assume-role conditions, permission policies in the target account, credential lifetimes, and audit trails.

Example of a **RAM policy for reading ECS information** (illustrative; verify actual service APIs and action lists):

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ecs:DescribeInstances"],
      "Resource": ["*"]
    }
  ]
}
```

The `DescribeInstances` action is read-only; the `*` wildcard here indicates the resource scope of this read permission, **not full account admin privileges**. For operations that modify or delete resources, restrict actions and service-supported resources/conditions, and test the policy with a specific role. Never copy an illustrative policy directly into a production deployment role.

### 6.3. Least-Privilege Rules

1. Grant permissions to **functional roles** rather than assigning broad permissions directly to individual employees.
2. Separate log reading, application deployment, infrastructure modification, and identity administration permissions.
3. Production pipelines must access target accounts only through verified roles/credentials, with an approval gate where appropriate.
4. Inspect both the **trust policy** (who can assume the role) and the **permission policy** (what the role can do).
5. Prefer short-lived tokens and rotation mechanisms; never place keys in repositories, logs, or artifacts.
6. Periodically review who has access to prod; revoke access when personnel change teams or leave.
7. Require MFA and audit logging for privileged operations; maintain an emergency access process with clear ownership.

## 7. Network and Resource Design Across Environments

Each account typically needs its own **dedicated VPC** for its workloads. An account boundary does not mean VPCs automatically connect to each other. If an application must communicate across accounts, design explicit connectivity (such as Alibaba Cloud-supported networking options), routing, security groups, ACLs, and appropriate service permissions.

```mermaid
flowchart TB
    subgraph DEV["Account: commerce-dev"]
        DVPC["VPC dev"]
        DAPP["API dev"]
        DDB[("RDS dev - synthetic data")]
        DVPC --- DAPP --> DDB
    end
    subgraph TEST["Account: commerce-test"]
        TVPC["VPC test"]
        TAPP["API test"]
        TDB[("RDS test - test data")]
        TVPC --- TAPP --> TDB
    end
    subgraph PROD["Account: commerce-prod"]
        PVPC["VPC prod"]
        PAPP["API prod"]
        PDB[("RDS prod - real data")]
        PVPC --- PAPP --> PDB
    end
    BUILD["Tested build artifact"]
    BUILD -. "promote via pipeline" .-> DAPP
    BUILD -. "promote via pipeline" .-> TAPP
    BUILD -. "approved release" .-> PAPP
```

The dotted lines from the artifact to the applications represent the **software release path**; they do not represent direct network connectivity. The default architecture avoids network connections from dev/test to production and prevents lower environments from reading the production database directly.

Design resources according to these principles:

- **VPC, vSwitch, security groups:** Define separately, tag with environment, and restrict ingress/egress; databases do not need public IPs.
- **ECS/ACK/SAE/Function Compute:** Run with roles and configurations scoped to that specific account. Workloads in dev do not inherently receive permissions in prod.
- **OSS buckets:** Separate data by account/environment; bucket policies and signed URLs must be scoped properly. Never use a prod bucket to test object uploads or deletions.
- **RDS, caches, message queues, events:** Use dedicated endpoints, instances, and credentials per environment; avoid sharing them to "save money," which introduces accidental-modification risks.
- **DNS/domains:** Dedicated hosts per environment, e.g., `api-dev.example.invalid`, `api-test.example.invalid`, `api.example.invalid`. These are **illustrative** names; use actual authorized domains.
- **KMS/secrets:** Separate permissions and key lifecycles; do not reuse production secrets in test. Select encryption and secret management mechanisms based on the services in use.

If an artifact registry, monitoring stack, or CI/CD system must be shared, treat it as a **shared service with an explicit access contract**, allowing accounts only minimal pull or push permissions rather than opening cross-account admin privileges.

## 8. Real Data vs. Test Data

Account design must align with data policy. For instance, an e-commerce system holds customer profiles, orders, payments, and product images:

| Data | Dev | Test/Staging | Prod |
|---|---|---|---|
| Customer information | Synthetic or mocked data | Anonymized/mocked datasets | Real data with strict access controls |
| Orders | Data factories/seeds | Scenario suites covering edge cases | Live transaction records |
| Images and uploaded files | Dedicated bucket, short lifecycle | Dedicated bucket, safe test data | Dedicated bucket, retention and access controls |
| Credentials | Dev secrets | Test secrets | Prod secrets, rotated and restricted |
| Backups | Per dev rebuild needs | Backups for test reproducibility if needed | Backup schedule, restore drills, RPO/RTO |

If a copy of production data must be used to debug an issue in test, follow an approved procedure: define purpose → copy securely via a controlled channel → **anonymize/mask sensitive fields before granting test access** → restrict viewers and retention period → delete the copy after use. Never treat test account access as justification to view real user data.

A "production-like" staging environment means **similarity in behavior and key configurations**, not copying all identities, keys, customer data, or production operational privileges.

## 9. Infrastructure as Code and Per-Environment Configuration

Separated accounts only help if teams deploy the right resources to the right targets. Best practice is defining infrastructure with Terraform or an appropriate IaC tool, reviewing changes in Git, and deploying via account-specific identities.

An **illustrative** project layout:

```text
infrastructure/
  modules/
    app-network/
    app-compute/
    app-database/
    observability/
  environments/
    dev/
      main.tf
      variables.tf
      terraform.tfvars.example
    test/
      main.tf
      variables.tf
      terraform.tfvars.example
    prod/
      main.tf
      variables.tf
      terraform.tfvars.example
```

Reusable infrastructure modules reduce unintended drift across environments; however, **state, credentials, configuration parameters, and deployment permissions must remain separate**. For example:

```hcl
# Conceptual per-environment config example; not a standalone runnable Terraform file.
module "app_network" {
  source      = "../../modules/app-network"
  environment = "prod"
  region      = var.region
  cidr_block  = var.prod_vpc_cidr
}
```

Safe deployment rules:

- Create **independent state backends and state access controls** for dev/test/prod, with locking/versioning/encryption depending on the backend. Terraform state can contain sensitive data.
- Verify account ID, region, and environment during the pipeline preflight check; fail early if the provider/context points to the wrong target.
- Never store AccessKeys or RDS passwords in committed `tfvars` files. Use a secret store and runtime-issued credentials.
- Production requires reviewing the `plan`, formal approval, and storing deployment evidence. Do not grant pipelines deletion privileges beyond the approved scope.
- Use deletion-protection controls appropriate to the tooling and service alongside backups/restores; **do not rely solely on a protection flag**.
- Run scheduled drift detection to spot manual changes; inspect before automatically overwriting unexpected edits.

**Distinguish configuration from secrets:** Endpoints, resource limits, and feature flags can be managed per environment; passwords/tokens/private keys must go through a secret management channel with proper access controls and audit logging.

## 10. CI/CD Flow Across Dev → Test → Prod

To minimize cross-environment discrepancies, build **one immutable artifact** from a commit, test it, and promote that exact artifact across environments. Avoid rebuilding with unpinned dependencies between staging and production.

```mermaid
flowchart LR
    SRC["Commit / pull request"]
    CI["Build + unit/security test"]
    AR["Artifact registry"]
    DEV["Deploy dev"]
    INT["Integration test"]
    TEST["Deploy test"]
    E2E["E2E / performance / smoke test"]
    APP{"Release approval"}
    PROD["Deploy prod"]
    OBS["Monitor + rollback on error"]
    SRC --> CI --> AR --> DEV --> INT --> TEST --> E2E --> APP
    APP -- "Pass" --> PROD --> OBS
    APP -- "Fail" --> SRC
```

At each deployment stage, the pipeline uses the **target account's role**:

1. Identify the commit/tag and artifact digest approved for release.
2. Verify the deployment target via account ID, region, and application/environment identifier.
3. Obtain short-lived permissions sufficient to deploy, without permissions to modify RAM or drop databases.
4. Apply the IaC/application deployment after review, recording the change record and version.
5. Run smoke tests and monitor metrics; roll back per the runbook if checks fail.

Rolling back code is not rolling back data. Schema changes must be backward-compatible or have an explicit migration plan; never assume customer transactions can be undone by redeploying an older version.

## 11. Governance: Guardrails, Auditing, and Compliance

On Alibaba Cloud, multi-account governance can combine Resource Directory, RAM, ActionTrail, Cloud Config, CloudMonitor, SLS, and appropriate security services. Which services are used to centralize logs, evaluate configurations, or delegate administration must be checked for availability and setup requirements in each region/account.

| Governance objective | Suggested mechanism | What to verify |
|---|---|---|
| Prevent over-privileged actions | Least-privilege RAM policies; folder-level control policies where available | Effective permissions across all policies; test with target role |
| Detect resource changes | ActionTrail and configuration evaluation tools | Which log sources are enabled, who can delete/modify, retention period |
| Operational observability | CloudMonitor, SLS, ARMS depending on workload | Which accounts/regions send metrics/logs and have alerts |
| Configuration management | IaC, peer review, drift detection | Resources outside IaC, approved exceptions |
| Security posture assessment | Security Center or related services | Services, data sources, licensing, coverage |
| Cost control | Tags, resource groups, billing/budget reports | Tag coverage and untagged spend |
| Data governance | Encryption, backups, retention, export restrictions | Restore testing, backup locations, and read permissions |

**Centralizing logs:** If there is a dedicated audit account, design export/collection flows from member accounts to protected storage. Avoid giving workload operators permission to delete or modify audit trails at the destination. Ensure the audit account also has an owner, retention policy, key management, and alerts if log delivery stops.

**Organization-level guardrails:** Resource Directory policy features can be used where available to restrict allowed actions or target accounts/folders. Carefully check interactions with RAM, privileged roles, and exceptions. Never use control policies as an excuse to neglect least privilege inside member accounts.

**Verify effectiveness:** Create sandbox resources in dev, test allowed/denied operations using a test role, and confirm events are logged accurately. Promote policies to production only after understanding their impact and preparing a configuration recovery path.

## 12. Budget Management and Cost Allocation

Separating accounts by environment makes dev, test, and prod costs visible. However, certain invoices, shared services, discount tiers, or settlement mechanisms may depend on enterprise finance setup; do not assume all charges automatically aggregate or allocate to the exact team.

Suggested minimum tag set for supported services:

| Key | Example | Purpose |
|---|---|---|
| `environment` | `dev`, `test`, `prod` | Distinguish environments |
| `application` | `commerce-api` | Group by product |
| `owner` | `team-commerce` | Operational accountability |
| `cost-center` | `CC-042` | Budget allocation |
| `managed-by` | `terraform` | Track provisioning mechanism |
| `data-classification` | `internal`, `restricted` | Indicate control level; does not replace IAM |
| `expiry` | `2027-01-15` | Scheduled sandbox cleanup |

Not all services support tags identically. Report on **tagged cost coverage** and address untagged spend rather than treating tags as a guarantee that every billing line item is categorized.

A pragmatic policy:

- Dev has a low budget and early alerts; ephemeral environments self-clean after their declared expiration.
- Test has budget envelopes aligned with performance-testing cycles; explicit schedules prevent large load-testing infrastructure from running 24/7.
- Prod monitors cost alongside SLOs, revenue, or transaction volume; do not downsize resources to the point of breaking responsiveness.
- Shared services have clear chargeback/showback mechanisms (e.g., allocated by request volume or measured usage).
- Periodically report costs across ECS/compute, RDS, OSS requests/storage, outbound traffic, NAT, log ingestion, backups, and standby services.

Budgets and alerts **do not automatically cap or freeze billing** when thresholds are exceeded. If you want to stop sandbox resources automatically, explicitly define which resources may be stopped, who owns them, and the data-loss consequences.

## 13. Designing Reliability and Incident Response per Account

Account separation limits configuration errors, but does not create HA by itself. In prod, define requirements such as multi-zone backends, database HA, backups and restores, alerting, external account dependencies, and recovery order.

Examples of **hypothetical targets** that must be validated through testing:

| Item | Dev | Test | Prod |
|---|---|---|---|
| Application recovery after instance failure | Rebuildable via IaC | Aligned with test window | Measured against SLO/RTO |
| Maximum data loss | Synthetic dataset loss acceptable | Aligned with test suite retention | e.g., RPO ≤ 15 minutes, must be proven |
| Recovery time | Per team priority | Before key test schedules | e.g., RTO ≤ 2 hours, must be rehearsed |
| Monitoring | Business hours | Test schedule | On-call and escalation per SLA |
| Emergency authorization | Team owner | Team owner | Break-glass role, logging, approval, and post-audit |

Suppose production suffers a permission outage due to a RAM change:

1. Alerts fire for application errors or a spike in permission denials.
2. Use ActionTrail and application logs to identify the change, timestamp, and principal involved.
3. Authorized recovery personnel use the monitored emergency access procedure.
4. Roll back the configuration to the reviewed version; re-measure error rates and business flows.
5. Conduct a post-incident review and add policy checks in test to prevent recurrence.

Do not practice fixing production IAM using shared root keys or enabling permanent admin rights "for convenience."

## 14. Case Study: Online Retail Company

An 8-person team develops a Spring Boot system serving catalog, shopping cart, and ordering. Planned infrastructure includes APIs on ECS or SAE, transactional data in RDS, images in OSS, notification workers via queue/event services, and monitoring dashboards. The company wants to test features daily, run integration tests before releases, and protect real customer data.

### 14.1. Proposed Design

| Account | Core resources | Permissions and processes |
|---|---|---|
| `org-management` | Resource Directory admin, policies, and org permission system | Very few operators; MFA, audit |
| `commerce-dev` | Dev VPC, dev API, dev DB, dev OSS, dev logs | Developers self-deploy within granted scope; low budget |
| `commerce-test` | Test VPC, test API, test DB, test OSS, automation test suite | QA/pipeline controls release candidates; synthetic/anonymized data |
| `commerce-prod` | Prod VPC, API replicas, appropriate HA RDS, OSS, monitoring | Approved pipeline deployments; minimal manual access |
| `security-audit` *(created as needed)* | Centralized audit trail storage, configuration reports | Security team reads; restricted log modification/deletion |

A design skeleton **sufficient for initial rollout**:

```text
identity/organization
  -> Resource Directory + account ownership
  -> role/permission model per environment

environment account
  -> VPC + private network segmentation
  -> compute + DB + OSS + event/queue (when needed)
  -> logging + monitoring + backup
  -> budget + tags + owner

release pipeline
  -> build single artifact
  -> dev role -> testing
  -> test role -> release validation
  -> approval -> prod role -> smoke test / monitoring
```

### 14.2. Pre-Go-Live Checklist

- [ ] Confirm account IDs, aliases, owners, allowed regions, and cost centers for dev/test/prod.
- [ ] Production accounts and credentials are isolated from dev/test; verify no cross-account roles have excessive permissions.
- [ ] MFA and managed access mechanisms are enabled; no root AccessKeys exist in build systems.
- [ ] Separate VPC/security groups, RDS/OSS data, and secrets exist for each environment.
- [ ] CI/CD checks the target account ID and promotes only tested artifacts; production has a release control gate.
- [ ] Backups, restore drills, alerts, and auditing in production have assigned owners.
- [ ] Resources have tags/owners; budgets have alert thresholds and response procedures.
- [ ] Real data is not copied to lower environments without controls and anonymization.
- [ ] Procedures exist for access revocation, test resource cleanup, and permission-incident handling.

### 14.3. Individual or Group Practice Exercise

**Requirement:** Design a model for an application with four components: frontend, Java backend, transactional database, and image storage. The team needs two release streams per week, one major load test per month, and a policy that only on-call staff may access production data during incident investigations.

**Deliverables:**

1. Resource Directory diagram showing accounts/folders and rationale for the number of accounts chosen.
2. Permission matrix across developers, QA, CI/CD, SRE, and security/audit for each account.
3. Network and data-flow diagram explaining why there is no direct read path to the prod database from dev/test.
4. Inventory of IaC states, target verification method, promotion workflow, and rollback plan.
5. Plan for logging, budgets, tagging, backups, restore testing, and closing accounts when no longer used.

**Evaluation criteria:** Reduces accidental production changes; access is traceable; resources and costs have owners; test environment reproduces key behaviors; release path has control gates; recovery is measurable.

## 15. Common Mistakes and Review Questions

| Mistake | Consequences and fix |
|---|---|
| Separating dev/test/prod by tags while sharing an admin account | Tags are not a security boundary; separate accounts and assign scoped roles |
| Provisioning all resources using root credentials | Hard to audit, severe impact if keys leak; use RAM/federated login and short-lived permissions |
| Reusing a single DB or OSS bucket across environments | Data leakage, accidental deletion; isolate databases/buckets/credentials and configurations |
| Granting CI/CD roles full admin permissions in production | Compromised pipeline can alter anything; restrict permissions and enforce approval controls |
| Unconditionally copying real customer data to staging | Data exposure; build synthetic test datasets and anonymization pipelines |
| Storing audit logs inside accounts where workload teams can delete them | Hard to investigate; design independent log storage and audit permissions |
| Assuming Resource Directory automatically applies all policies, billing, and logging | Each feature must be configured and verified per account/region |
| Skipping deployment target verification before IaC apply | Risk of deploying to or deleting the wrong environment; verify account ID, region, and state |
| Assuming separating accounts automatically provides disaster recovery | DR still requires backups, failover, networking, and restore drills |

**Self-test questions:**

1. Why can resource groups and tags not replace account boundaries between dev and prod?
2. When is a three-account model sufficient, and when should security/audit or shared-services accounts be added?
3. How do Resource Directory, RAM roles, and control policies solve different problems?
4. Why must pipelines verify the account ID and use separate credentials for each environment?
5. In what ways should a production-like test environment match production, while still protecting personal data?
6. If a RAM change causes a production outage, what logs, emergency permissions, and recovery steps are required?
7. Propose tags, budgets, and a cost allocation approach for an account shared by multiple teams.

Account design is the foundation of cloud governance. For an Alibaba Cloud application with real users, separating **dev/test/prod into accounts with dedicated owners, permissions, networks, data, logs, and release pipelines** is a sound starting point. From that foundation, the team can scale accounts and governance policies as the product, organization, and operational requirements evolve.
