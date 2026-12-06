# Modeling Development, Testing, Pre-production, and Production Environments

In an **Internal Developer Platform (IDP)**, an operation like “Deploy orders-api to staging” seems simple but hides many questions: is **staging** a namespace, a cluster, a cloud account, or a logical context? Which build is allowed to be deployed? Which database is used? Whose permissions are granted? When it fails, who is responsible? How do you ensure the testing workflow does not affect production data and users?

If every team defines **development**, **testing**, **pre-production**, and **production** differently, the organization easily runs into configuration drift, unverified releases, data leaks, orphaned resources, and difficulty tracing incidents. Conversely, forcing all environments to be four identical clusters can also be too expensive, inflexible, and unsuitable for many types of workloads.

The goal of this lesson is to **model environments as a concept with contracts, ownership, and a lifecycle in the IDP**. Platform Engineering designs environment types and golden paths; developers self-create services, provision resources, and deploy within permissions; security and SRE contribute guardrails and reliability requirements. This approach aligns with the scope of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module: treating the internal developer platform as a product that helps developers focus on business logic instead of repeating every infrastructure operation manually.

## 1. What is an Environment? Not Just a Cluster

An **Environment** is **the logical context in which a software version is built, tested, deployed, or run**, associated with a set of characteristics: intended purpose, authorized actors, isolation level, data policy, resources, configuration, release rules, reliability, and lifecycle.

For example, **production** may consist of multiple clusters across multiple regions or cloud accounts; **testing** may consist of hundreds of ephemeral environments per pull request; **development** may be a laptop, a shared sandbox, or a remote environment. Therefore:

> **An environment is a context and a set of rules; clusters, namespaces, accounts, and regions are the locations or mechanisms that execute that context.**

A sufficiently useful environment definition must answer:

1. **Purpose:** what do developers do here, and what types of verification are supported?
2. **Actors and permissions:** who can create, modify, deploy, read logs, or delete?
3. **Workloads and data:** which services run, which resources are used, and is the data sensitive?
4. **Isolation:** where is the blast radius boundary with other environments?
5. **Configuration and secrets:** which values are injected per environment, and who owns their source?
6. **Release:** by what contract and verification gates does an artifact enter the environment?
7. **Operations:** what status, health, SLO/SLI, backups, support, and auditing are required?
8. **Lifecycle:** is it long-lived or ephemeral, and when and how is it reclaimed?

**An environment should not be inferred solely from a namespace name.** Names like `prod` or `stage` do not automatically guarantee that IAM, networking, encryption, data, or deployment policies are correct.

## 2. Four Environment Types and Their Different Goals

Common terms are not mandatory industry standards; organizations need to define them formally in an **environment contract**. The following four types are a common grouping.

### 2.1. Development (dev)

**Goal:** create a short feedback loop for developers when writing and modifying code.

- Can run locally, via a dev container, a personal remote environment, or a shared namespace.
- Prioritizes fast startup, debugging, hot reload, synthetic data, and small-scope change permissions.
- Can use mocks/stubs for external systems; does not necessarily need the same infrastructure scale as production.
- Some development environments are long-lived; some are ephemeral and auto-deleted.
- Dev permissions must not default to cloud administrator permissions or access to production data.

**Point to clarify:** a service may have multiple dev instances for different developers. “Dev” may refer to an **environment class** rather than a single address.

### 2.2. Testing (test/QA/integration)

**Goal:** verify the correctness of changes in a repeatable and measurable way.

- Can serve integration, contract, end-to-end, regression, performance, or security tests.
- Requires controlled datasets, initial state preparation, and environment reset capability.
- Isolation level depends on the test type: unit/contract tests can run entirely in CI; integration tests require real resources.
- Load testing may require dedicated resource characteristics and isolation to avoid affecting other tests.
- Should be able to create environments per branch/pull request when cost permits.

**Point to clarify:** “testing” is not necessarily a single QA cluster. Different test types can run in multiple independent environments tailored to their purpose.

### 2.3. Pre-production (preprod/staging)

**Goal:** verify release candidates and critical operational characteristics **close to production** before releasing to real users.

- Prioritizes parity in aspects that affect rollout: runtime, network policy, identity model, service dependencies, CI/CD, logging, readiness, and migrations.
- Typically used to run smoke tests, release candidate verification, rollback drills, and operational checks.
- Can use smaller scale than production if that does not invalidate the desired verifications.
- Should not copy production secrets or real customer data without appropriate handling and lawful/proper authorization.
- Should not treat “passed staging” as an absolute guarantee that production will succeed.

**Point to clarify:** staging and preprod are often used interchangeably, but an organization may separate “staging for integration” from “preprod for release candidate verification.” The contract must clearly state the meaning, not rely solely on the name.

### 2.4. Production (prod)

**Goal:** serve real users or real business workloads according to committed reliability and control levels.

- Requires strict identity and authorization, data protection, recovery capability, monitoring, and auditing.
- Deploys according to policies on artifacts, testing, risk-based approvals, rollout, rollback, and incident response capabilities.
- Has clearly defined application owners, platform component owners, and support channels.
- Can span multiple regions, clusters, accounts, or tenants; a service can have multiple production deployments.
- Availability, RPO/RTO, SLI/SLO, and incident procedures must follow business impact, not just the `prod` label.

**Point to clarify:** production does not mean a single cluster, nor does it mean every service needs the same SLO.

## 3. Comparison Matrix: dev, test, preprod, and prod

| Aspect | Development | Testing | Pre-production | Production |
| --- | --- | --- | --- | --- |
| **Primary goal** | Create and debug changes. | Verify correctness, integration, and measurable characteristics. | Verify release candidates and operations close to production. | Serve real workloads/customers. |
| **Users** | Developer or small team. | CI, QA, developers, security/test owners. | Release team, application owner, SRE. | End users, real workloads, on-call, and service owners. |
| **Rate of change** | Very high, flexible. | Per test run/pipeline. | Controlled per release. | Governed by risk, observability, and recovery rules. |
| **Lifecycle** | Personal, shared, or ephemeral. | Usually resettable/recreatable. | Usually relatively stable. | Long-lived, controlled changes. |
| **Data** | Synthetic or authorized data. | Fixtures, synthetic, appropriately processed data. | Representative data for behaviors needing verification while protecting privacy. | Real business data per policy. |
| **Resources** | Cost-effective and flexible. | Per test type, can scale temporarily. | Parity in aspects requiring verification. | Sized for capacity, availability, and risk. |
| **Permissions** | Self-service within sandbox. | Scoped service accounts/CI. | Restricted access, change control. | Least privilege, audit, separation of duties per policy. |
| **Release controls** | Basic build/test. | CI gates and test results. | Release validation, smoke tests, appropriate rollback drills. | Release policy, verification, progressive delivery, and monitoring. |
| **Observability** | Logs/fast debugging. | Test results, traces, resource telemetry. | Health, logs, readiness, and verified behavior. | SLI/SLO, alerts, incidents, audit, and customer impact. |
| **Recovery** | Recreate/reset acceptable. | Repeatable fixtures and cleanup. | Recreate or rollback per runbook. | Backup, recovery, failover, and data handling as required. |

The matrix is a **starting template**, not default permissions. For example, performance testing may require large resources, while a low-criticality production workload may accept announced downtime. Actual rules must be determined based on workload, data, risk, and organizational policy.

## 4. Separating Environment Class from Environment Instance

For the model to scale, distinguish between:

- **Environment class/type:** development, testing, preproduction, production — describes the purpose and policy profile.
- **Environment instance:** a specific context provisioned for a team/workload, such as `checkout-test-pr-217` or `payments-prod-ap-southeast`.
- **Execution target:** the project/account/cluster/namespace/region used by the instance.
- **Deployment:** a specific artifact version and configuration deployed into an environment instance.
- **Resource binding:** databases, queues, secret references, identities, buckets, and other resources attached to a service/environment.
- **Policy profile:** corresponding permissions, quotas, network rules, release gates, retention, and operational criteria.

Do not use a single `environment` field to simultaneously hold class, cluster name, region, and tenant. Such a conflated model makes self-service, authorization, and cost attribution difficult.

### Example of an organization with multiple instances

| Environment class | Example instance | Execution target | Notes |
| --- | --- | --- | --- |
| Development | `dev-alice-orders` | Namespace in sandbox cluster | Ephemeral, owned by developer/team. |
| Development | `checkout-dev-shared` | Team cloud project | Shared, with limits and team permissions. |
| Testing | `orders-pr-217` | Namespace created per PR | Auto-deleted after PR closes, synthetic data. |
| Testing | `orders-loadtest` | Dedicated runtime for performance testing | Scheduled and capped to avoid affecting prod. |
| Pre-production | `orders-preprod` | Staging account/cluster | Pipeline mirrors the production path in critical aspects. |
| Production | `orders-prod-region-a` | Production cluster region A | Part of the production footprint. |
| Production | `orders-prod-region-b` | Production cluster region B | Can be used for redundancy or serving traffic. |

Multiple instances can share the same class, and an instance can host multiple services if policy permits. **An environment class is not an infrastructure address.**

## 5. Relationship Model: Service, Environment, Deployment, and Resource

In the service catalog and IDP, these relationships matter more than folder names:

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    SERVICE ||--o{ DEPLOYMENT : has
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
    ENVIRONMENT_CLASS ||--o{ ENVIRONMENT : defines_profile
    DEPLOYMENT }o--|| ARTIFACT : runs
    ENVIRONMENT ||--o{ RESOURCE_BINDING : contains
    SERVICE ||--o{ RESOURCE_BINDING : consumes
    RESOURCE ||--o{ RESOURCE_BINDING : referenced_by
    ENVIRONMENT ||--o{ EXECUTION_TARGET : maps_to
    ENVIRONMENT ||--o{ POLICY_DECISION : evaluated_under
~~~

The diagram represents **conceptual relationships**. In a real system, an instance may map to one or more execution targets; a shared resource may be referenced by multiple services/instances. Resource binding does not mean every service owns an exclusive copy of a database.

### Multiplicities to understand

1. **One service → many deployments:** the same `orders-api` can have staging, production, and preview instances.
2. **One environment → many deployments:** a shared staging environment can contain APIs, workers, gateways, and dependencies.
3. **One artifact → many deployments:** the same tested digest is promoted across environments with appropriate configuration.
4. **One resource → many bindings:** a broker, cluster, or database instance can have multiple consumers; deletion rights cannot be inferred from whichever service created the resource first.
5. **One environment class → many instances:** testing can be created per branch/PR, and production can span multiple regions.
6. **One environment → many execution targets:** when multi-region or infrastructure migration is needed, environment ID does not need to be equated with cluster ID.

**Environment identity needs to remain stable** even when a cluster is upgraded or a service is moved across regions. Mapping keys such as `serviceId`, `environmentId`, `deploymentId`, `resourceId`, and `artifactDigest` help trace the exact objects accurately.

## 6. Environment Contract

The Platform Engineering team should publish an **environment creation/usage contract** rather than requiring developers to understand every cloud field.

| Field group | What to describe | Why it matters |
| --- | --- | --- |
| **Identity and owner** | Environment ID, class, team, cost center, request actor. | Traceability, authorization, accountability, and cost. |
| **Purpose and lifecycle** | Dev/test/preprod/prod, shared or ephemeral, TTL, and deletion conditions. | Prevents orphaned resources and accidental deletion. |
| **Topology** | Target/profile, region, tenant, network zone, and isolation tier. | Hides unnecessary infrastructure details while preserving blast radius boundaries. |
| **Workload** | Service type, artifact, config profile, and deployment strategy. | Ensures the deployment method is supported. |
| **Data** | Data classification, data source, retention, backup, and restore policy. | Prevents unauthorized data copying. |
| **Access** | RBAC, workload identity, secret references, approval profile. | Permissions by actor/action/environment. |
| **Resources** | Plans, quotas, limits, resource ownership, and dependencies. | Controls capacity and budget. |
| **Observability** | Logs, metrics, traces, SLI/SLO profile, alert routing, runbooks. | Enables visibility into status and incident handling. |
| **Release gates** | Tests, scans, change approvals, progressive rollout, and rollback hooks. | Balances velocity of change with risk. |
| **Status** | Accepted, provisioning, ready, degraded, deleting, error, and reasons. | Enables self-service tracking, retries, and support. |

### Illustrative declaration example

This is a **hypothetical schema to explain design**, not a standard API of Kubernetes or any specific IDP:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentRequest
metadata:
  name: checkout-test-pr-217
spec:
  environmentClass: testing
  ownerTeam: team-checkout
  purpose: pull-request-integration
  lifecycle:
    mode: ephemeral
    ttlHours: 48
    cleanupOn: pull-request-closed
  targetProfile: shared-sandbox
  region: region-a
  data:
    classification: synthetic
    fixtureSet: orders-contract-tests-v3
  access:
    developerRole: contributor
    workloadIdentityProfile: test-restricted
  resources:
    cpuPlan: small
    databasePlan: ephemeral-small
  observability:
    profile: test-standard
~~~

A similar request for **production** may be rejected if the user lacks permission, lacks an owner, specifies an invalid region, or policy requires additional approvals and data protection. **Simply changing `environmentClass` from `testing` to `production` must not be allowed to bypass guardrails.**

### Returning status as an asynchronous operation

~~~json
{
  "requestId": "env-req-217",
  "environmentId": "checkout-test-pr-217",
  "environmentClass": "testing",
  "status": "provisioning",
  "statusUrl": "https://platform.example.org/environments/checkout-test-pr-217",
  "ownerTeam": "team-checkout"
}
~~~

Addresses and identifiers are illustrative only. **Provisioning does not mean Ready.** Once created, required conditions must be verified: network/IAM are active, database and secret references are usable, the runtime target is ready, and policies have been applied.

## 7. Isolation Level: Part of the Contract, Not Just Network Config

**Isolation** answers “where can a fault, change, or permission in this environment have impact?”. It must be evaluated across multiple dimensions:

| Isolation dimension | Design question | Reference mechanism |
| --- | --- | --- |
| **Compute** | Can a load spike in one workload exhaust resources for another? | Separate clusters/pools, quotas, limits, node isolation. |
| **Network** | Can a testing environment call or connect to production resources? | Network policies, accounts/VPCs, firewalls, private endpoints. |
| **Identity** | Can dev credentials write to production? | Scoped IAM roles, federation, short-lived credentials. |
| **Data** | Can real data be accessed or modified? | Separate databases, data access controls, masking/synthetic data. |
| **CI/CD control plane** | Does a test pipeline have permission to release to prod? | Protected environments, separation of duties, scoped tokens. |
| **Observability** | Can logs/metrics leak data across tenants? | RBAC, tenant isolation, retention, and standard labels. |
| **Cost/capacity** | Can tests exhaust shared quotas or budgets? | Budgets, per-team quotas, TTLs, scheduling, throttling. |
| **Failure domain** | Do control plane, zone, or region outages cascade? | Deployment zone partitioning, shared vs. dedicated infrastructure. |

### Common separation tiers

1. **Same runtime, different namespace/project:** low cost, fast provisioning, but may share the control plane and failure domain.
2. **Different node pool or network segment:** reduces some resource/network impact; does not fully separate governance.
3. **Different cluster or account:** increases isolation and control, while increasing cost and operational overhead.
4. **Different region/provider:** serves data locality or disaster recovery requirements, but introduces latency risk and orchestration complexity.

There is no rule that **each environment class must have exactly one dedicated cluster**. Choose the isolation tier based on data, incident impact, permissions, compliance, SLO, and cost. High-risk production environments typically require stronger boundaries than a dev sandbox, but the decision must be justified.

## 8. Configuration and Secrets Must Be Bound to the Environment, Not Hardcoded into the Artifact

An application may use the same source code and artifact but need **different endpoints, feature flags, sizing, secret references, and data retention policies** per environment.

A healthy design separates three parts:

- **Immutable artifact:** a built, tested, scanned, and signed/digest-tracked package.
- **Non-secret configuration:** values managed per service/environment, with versioning, validation, and change permissions.
- **Secrets and workload identity:** issued through an authoritative system, never embedded in the image or repository.

### Example per-environment configuration

~~~yaml
# Illustrative configuration example, containing no secrets.
serviceId: orders-api
configProfiles:
  testing:
    logLevel: debug
    upstreamMode: stub
    replicas: 1
    maxCheckoutAmountForTest: 1000
  preproduction:
    logLevel: info
    upstreamMode: sandbox-external
    replicas: 2
  production:
    logLevel: info
    upstreamMode: live
    replicas: 6
    featureFlags:
      newCheckoutFlow: false
~~~

Values like `maxCheckoutAmountForTest` are **application parameters**, not platform policy. The platform provides the distribution mechanism, schema checks, auditing, and config rollback; the application owner decides the business semantics of each field.

### Design principles

1. **Do not rebuild the same code just to change endpoints** if environment-specific configuration can be provided. Using the same artifact limits drift caused by different builds/compilations.
2. **Do not embed passwords, tokens, or private keys in images, Git, or API responses.** Use secret references and appropriate protection systems.
3. **Do not copy production identities to staging.** Each environment needs its own permission scope and least-privilege principle.
4. **Version and audit configuration.** Every significant change must be traceable to actor, changed values, and timestamp.
5. **Define how changes are applied:** hot reload or restart/rollout; how to handle incompatible new configurations.
6. **Block out-of-policy changes** at the backend/IAM/CI/CD layers; hiding options in the portal is not enough.

**Caution:** environments may differ intentionally; “parity” does not mean using the same secrets, traffic, data, or permissions.

## 9. Managing Test and Preprod Data Safely

Development and testing need meaningful data to catch bugs, but **taking an unmodified copy of production data** is a dangerous choice for security, privacy, and compliance.

### Data strategies

| Strategy | Value | Risks / conditions |
| --- | --- | --- |
| **Synthetic fixtures** | Reproducible fake data; suitable for unit/integration/e2e. | May miss real distributions and rare edge cases. |
| **Deterministic seeded data** | Repeatable test results, easy to debug and reset. | Dataset must be versioned alongside tests/specs. |
| **Generated representative datasets** | Simulates volume, edge cases, sizes, and data relationships. | Must be designed to be representative, avoiding meaningless data. |
| **De-identified/masked production-derived data** | Can preserve distribution characteristics needed for verification. | Simple masking may still allow re-identification; requires security and legal review. |
| **Isolated external sandbox** | Tests integrations with payment/email/partner APIs. | Must prevent side effects, costs, and sending real customer data. |
| **Read-only or controlled replay** | Helps reproduce hard bugs within an approved scope. | Permissions, retention, data leakage, and side effects must be tightly controlled. |

### Data boundary questions to ask

- What is the **data source**, and who has authority to copy/process it?
- Does the data contain personally identifiable, financial, trade secret, or other sensitive information?
- Does the test goal require production-level fidelity, or is synthetic data sufficient?
- Does the masking/anonymization mechanism **verify re-identification risk**?
- Are there reset, retention, deletion, TTL, and audit mechanisms when the environment expires?
- Is there any risk of sending real emails/SMS, charging money, or updating real external systems from tests?

The golden path should default to **synthetic data** and sandbox integrations; any exception using production-derived data must go through approval and appropriate practical controls.

## 10. Preprod Parity: What Should Match Production?

Pre-production is often expected to be “just like production,” but copying everything 1:1 can be very expensive, impractical, and unsafe. A better question is: **which differences would invalidate a release test?**

| Aspect | Should be similar in preprod | Can differ when risks are understood |
| --- | --- | --- |
| **Build artifact** | Same digest as the candidate to be promoted. | Should not rebuild just to switch environments. |
| **Runtime and versions** | Runtime family, networking config, and critical rollout mechanisms. | Replica counts and capacity settings can be smaller. |
| **Schema and migrations** | Schema versions and migration paths that can be tested. | Data size can be smaller; separate tests are needed for performance at scale. |
| **Auth/IAM model** | Same identity principles, roles, least privilege, and enforcement. | Specific accounts/permissions must be separated from production. |
| **External integrations** | Same contracts/API versions and critical error paths. | Sandbox endpoints, test accounts, simulated side effects. |
| **Telemetry** | Logging, tracing, health, alerts needed to verify the release. | Retention, sampling, alert routing can differ intentionally. |
| **Data behavior** | Edge cases, relationships, and sizes important for testing. | Real customer data, secrets, and retention should not be copied indiscriminately. |
| **Security controls** | Production checks relevant to releases and IAM. | User access levels may differ to permit testing. |

Preprod can **catch many bugs before production**, but it does not replace production verification: traffic, data, quotas, dependencies, networking, and user behavior may differ. Therefore, production deployments should have telemetry and controlled rollouts.

### Avoid “staging secretly used as production”

If staging serves real users, stores sensitive data, or becomes a mandatory dependency of production, it must be **classified and protected according to its real risk**. Calling it `staging` does not reduce security or reliability responsibilities.

## 11. Release Flow: Build Once, Promote with Control

A useful principle is to **build an immutable artifact**, verify it at appropriate steps, and then promote **the same artifact digest** across environments while managing configuration separately.

~~~mermaid
flowchart LR
    COMMIT["Commit / Pull request"]
    BUILD["Build + tests + scan"]
    ART["Immutable artifact + digest"]
    TEST["Testing environment"]
    PRE["Pre-production"]
    GATE{"Production policy gates"}
    PROD["Production rollout"]
    OBS["SLI / health / alerts"]
    COMMIT --> BUILD --> ART
    ART --> TEST
    TEST -->|"pass tests / contracts"| PRE
    PRE -->|"smoke / readiness / migration checks"| GATE
    GATE -->|"pass permissions, policy, risk"| PROD
    PROD --> OBS
    GATE -->|"fail"| HOLD["Hold release, remediate"]
    OBS -->|"degraded"| MIT["Stop rollout / mitigate / rollback"]
~~~

This is **a reference path**, not a mandatory sequence for every application. For example, preview environments may build branch-specific artifacts, whereas production candidates must be identified and tested. Risk-based approval gates may vary, and emergency patches may have their own controlled path.

### What must be preserved throughout

1. **Artifact identity:** digest/version traced from build to each deployment.
2. **Provenance:** commit, pipeline run, test results, and scan results accompanying the release.
3. **Configuration profile:** each environment has different configs and secrets per policy.
4. **Authorization:** who can promote, approve, change config, or rollback?
5. **Evidence:** policy version, test reports, change record, and risk assessment when required.
6. **Observed rollout state:** backend confirms the deployment is actually ready, not just accepted.

### Why not rebuild in every environment?

If the same commit is built multiple times with different dependencies or configurations, the artifact deployed to production may no longer be the artifact tested in preprod. **Promoting digests** reduces this class of risk, though differences in configuration, data, and infrastructure must still be verified.

## 12. Guardrails and Permissions by Environment

An environment needs a **policy profile** so developers know what is self-service and what requires additional checks/authorization.

| Action | Development | Testing | Pre-production | Production |
| --- | --- | --- | --- | --- |
| **Create environment** | Usually self-service within quota. | CI/team self-creates using approved profile. | Appropriate team permissions, controlled. | Narrow permissions, risk and ownership requirements. |
| **Deploy** | Flexible, optimized for feedback loop. | CI per test contracts. | Verified release candidate. | Verified artifact, risk-based policy and approval. |
| **Read secrets** | Separate secrets, minimal permissions. | Restricted workload/test identity. | Secrets separated from prod, audited. | Tightly controlled workload identity/secret access. |
| **View data** | Synthetic or permitted data. | Test fixtures per authorization. | Approved/processed representative data. | Per business authorization and data policy. |
| **Network changes** | Per sandbox policy. | Per test isolation policy. | Reviewed for major impact. | Stricter policy, audited. |
| **Delete environment** | Can auto-delete after TTL. | Cleanup per run/PR. | Per process and owner. | Verify dependencies, data, backups, approval. |

**This table is not a ready-to-use IAM policy.** Specific production permissions and scopes must be decided by the organization.

### Authorization model

A decision can evaluate:

> **actor × action × environment class/instance × resource × context**

For example, “a developer in `team-checkout` can deploy `orders-api` to `checkout-dev-shared`, but cannot directly delete a production database shared by multiple services.”

**Permissions must be enforced at the API, CI/CD, IAM, and runtime layers** depending on the action. The portal can hide invalid buttons to improve UX, but hiding a button alone does not create a security boundary.

### Exceptions

Exceptions must have a justification, owner, scope, expiration time, and audit trail. A permanent admin role should not be used to solve every unusual request; instead, grant scoped permissions or an evaluated specialized golden path.

## 13. Environment Lifecycle: Create, Ready, Use, Reclaim

An environment is an **object with a lifecycle**, not just a set of resources created once.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: policy / input invalid
    Validating --> Provisioning: authorized
    Provisioning --> Ready: contracts verified
    Provisioning --> Failed: execution error
    Failed --> Provisioning: safe retry
    Ready --> Degraded: health / dependency issue
    Degraded --> Ready: recovered
    Ready --> Updating: config / resource change
    Updating --> Ready: verified
    Updating --> Failed: error
    Ready --> Deleting: expiration / approved cleanup
    Degraded --> Deleting: approved cleanup
    Deleting --> Deleted: resources reconciled
    Deleted --> [*]
    Rejected --> [*]
~~~

The diagram is only an example. Real systems must distinguish **environment status** from **deployment status**: an environment can be `Ready` while a service's rollout is `Failed`; conversely, a healthy service does not prove all environment resources have been provisioned correctly.

### Creation contract

- Validate actor, owner, class, TTL/quota, target, IAM, and data profile before granting permissions.
- Have a **request ID** and idempotency key so retries do not create duplicates.
- Track each created resource and step-level errors; support reconciliation when cloud APIs time out.
- Only report `Ready` after published technical criteria are met.

### Update contract

- Manage changes to config, size, network, policy version, secret references, and targets.
- Enable drift detection and know which changes require downtime/restart.
- If an update partially fails, provide status and an appropriate remediation or rollback path.

### Decommissioning contract

- Verify owner, dependencies, data/backups, and retention policies.
- Distinguish deleting a **deployment**, an **environment**, and a **shared resource**.
- For preview environments, TTL and automatic cleanup can be the default.
- For production, deletion must be controlled, verifying consumers, data retention, and auditing.
- Do not assume deleting a namespace will safely delete all external resources or secrets.

## 14. Preview and Ephemeral Environments

Temporary environments per branch/pull request can shorten integration and testing time, but they easily create orphaned resources without a lifecycle.

### Example pull request journey

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Git as Git / CI
    participant API as IDP Environment API
    participant Pol as IAM / Policy / Quota
    participant WF as Provisioning workflow
    participant Run as Runtime / Data fixtures

    Dev->>Git: Open PR #217
    Git->>API: Request testing environment for PR
    API->>Pol: Check owner, quota, TTL, data policy
    alt Rejected
      Pol-->>API: Reason
      API-->>Git: Rejected + remediation
    else Valid
      Pol-->>API: Authorized
      API->>WF: Create run with idempotency key
      API-->>Git: Accepted + request ID
      WF->>Run: Create isolation, database, seed synthetic data
      Run-->>WF: Ready
      WF-->>Git: Preview URL + test links
      Git->>Run: Integration / E2E tests
      Run-->>Git: Test results
      Dev->>Git: Merge or close PR
      Git->>API: Cleanup environment
      API->>WF: Reconcile & delete per TTL/policy
      WF-->>API: Deleted or error needing handling
    end
~~~

### How to prevent “infrastructure sprawl”

| Mechanism | What is required |
| --- | --- |
| **Stable request identity** | The same PR/revision/request does not create infinite environments when CI retries. |
| **TTL / expiration** | Defined lifespan, with valid extensions when needed. |
| **Owner and cost attribution** | Team, project, branch/PR, environment, and cost are traceable. |
| **Quota** | Limit on total concurrent environments and resources per team. |
| **Cleanup on events** | Merge/close PR triggers cleanup, with handling for lost events. |
| **Periodic reconciliation** | Find expired environments, orphans, and resources outside IDP infrastructure. |
| **Data safety** | Synthetic fixtures, sandbox credentials, prevent calls to production payment/email. |
| **Observability** | Logs/test results persist long enough for investigation but not indefinitely. |

Ephemeral environments are **not always necessary**. If an application is very expensive or has many shared resources that are hard to isolate, shared integration test environments with appropriate reset and authorization mechanisms can be chosen instead.

## 15. Topology Mapping: Logical Differs from Physical and Tenant

The relationship between logical environments and execution infrastructure often changes over time.

~~~mermaid
flowchart TB
    subgraph LOGIC["Logical environments"]
      D["checkout-dev"]
      T1["orders-test-pr-217"]
      T2["orders-test-pr-218"]
      P["orders-preprod"]
      PROD["orders-production"]
    end
    subgraph TARGETS["Execution targets"]
      SAND["Sandbox cluster / account"]
      STAGE["Preprod account / cluster"]
      RA["Production region A"]
      RB["Production region B"]
    end
    D --> SAND
    T1 --> SAND
    T2 --> SAND
    P --> STAGE
    PROD --> RA
    PROD --> RB
~~~

This is only **one option**. For multi-region production, the deployment entity can be modeled by service + environment + region/target, while `environmentId` still describes the overall production target. If multiple tenants require isolation, tenant/scope must be added to relationship keys and policies.

### Anti-pattern: env = cluster name

Suppose operations moves staging from `cluster-old` to `cluster-new`. If the environment ID is also the cluster name, the catalog, IAM, deployment records, and dashboards may all have to change at once. Separating **environment identity** from **execution target mapping** allows infrastructure migration without changing what the environment means to developers.

### Anti-pattern: environment = branch name

Branch names can change, contain invalid characters, or live longer than expected. The system should have a stable instance ID, branch/PR source labels, and TTL; do not use a branch string as the sole access control or resource owner.

## 16. Service Catalog and Environment-Scoped State Observation

The service catalog helps developers discover services, owners, existing environments, running versions, logs, dashboards, and related resources.

A service entry can answer:

| Attribute | Example | Recommended authoritative source |
| --- | --- | --- |
| Service identity/owner | `orders-api` / `team-checkout` | Team registry and governed metadata. |
| Environment class/instance | `preproduction` / `orders-preprod` | Environment registry/IDP control plane. |
| Desired release | Artifact digest requested to deploy | GitOps desired state or release controller. |
| Observed release | Artifact digest currently running | Runtime/deployment provider. |
| Resource bindings | Databases, queues, secret references | IaC/resource inventory/cloud APIs. |
| Health/readiness | Deployment ready/degraded | Runtime and monitoring. |
| SLI/SLO | Latency, availability, error budget | Monitoring/SLI provider. |
| Policy/assessment | Do quota/IAM/backups meet standards? | Policy evaluator and evidence. |
| Lifecycle/expiration | When does the preview expire | Environment controller. |

**Do not turn the catalog into a competing source of truth**: the catalog can aggregate snapshots and deep links, but it must clearly state `source`, `observedAt`, freshness, and scope. Desired release differs from observed release; healthy tests do not prove healthy production.

### Example status across two environments

~~~json
{
  "serviceId": "orders-api",
  "deployments": [
    {
      "environmentId": "orders-preprod",
      "environmentClass": "preproduction",
      "desiredArtifact": "sha256:releasecandidate01",
      "observedArtifact": "sha256:releasecandidate01",
      "status": "healthy",
      "source": "runtime-controller",
      "observedAt": "2026-11-20T09:30:00Z"
    },
    {
      "environmentId": "orders-production",
      "environmentClass": "production",
      "desiredArtifact": "sha256:stablebuild02",
      "observedArtifact": "sha256:stablebuild02",
      "status": "healthy",
      "source": "runtime-controller",
      "observedAt": "2026-11-20T09:29:00Z"
    }
  ]
}
~~~

Artifact digests and timestamps here are illustrative only. Actual contracts require valid digest formats for the tools the organization uses. A production service spanning multiple regions should also represent status per region/target if they differ.

## 17. Desired State, Observed State, and Configuration Drift

An environment model must distinguish three things:

1. **Desired state:** the configuration and release the control system wants to achieve.
2. **Observed state:** the actual resources, deployments, and behavior reported by observation sources.
3. **Policy state:** mandatory conditions or compliance evaluations for the corresponding state.

For example: GitOps declares `orders-api` production using image digest A with 4 replicas. Runtime reports 3 replicas ready and one pod continuously restarting. This is **drift or an unconverged state**, not simply “deploy succeeded” or “Git is right.”

### Drift must be measured and handled

| Drift type | Example | Appropriate response |
| --- | --- | --- |
| **Release drift** | Desired artifact differs from observed artifact. | Trace rollout, reconcile, and block false completed status. |
| **Infrastructure drift** | Cloud resource modified outside IaC. | Detect, diff, and review before modifying/deleting. |
| **Config drift** | Production config changed directly without recording in managed source. | Identify actor, risk, restore desired or update with review. |
| **Policy drift** | Network/IAM/backup no longer meets controls. | Classify severity, remediate, or request audited exception. |
| **Metadata drift** | Catalog owner, env target, or resource binding is stale. | Sync from authoritative source and flag mismatched records. |

**Do not blindly auto-reconcile** production changes that involve data or major impact. The controller should have controlling policies, conflict detection, auditing, and manual intervention paths when needed.

### Do not use the environment to “hold” release state

The production environment exists before and after many deployments. When rolling back from release B to A, **the environment ID does not change**; the deployment/release history changes. A model that merges environment and release into a single object makes tracing or recovery difficult.

## 18. Reliability and Operations Differ by Environment

SRE and operations teams need to help Platform Engineering define **what must be observed and what level of support applies** in each environment type.

| Topic | Dev/test | Preprod | Prod |
| --- | --- | --- | --- |
| **SLO** | Can use specific platform/test targets; do not default to customer-facing SLOs. | Has targets for release verification capability. | SLI/SLO based on user needs and criticality. |
| **Alerting** | Focus on workflow errors, quotas, stuck resources, test failures. | Release candidate failure signals, readiness, and dependencies. | Incidents/customer impact, SLI burn, saturation, and recovery. |
| **Support** | Can be business hours, internal SLA per agreement. | Support aligned with release schedules and risk levels. | On-call and response aligned with service criticality. |
| **Backup** | Can reset synthetic data or retain briefly. | Suitable for testing restore/migration. | Per RPO/RTO, retention, and data policies. |
| **Capacity** | Quotas/TTLs to protect shared resources. | Suitable for required verification checks. | Sized for real load, redundancy, resilience, and scaling plans. |
| **Audit** | Logs of requests and permissions during provisioning. | Traceability of release/policy tests. | Traceability of changes, authorization, and incident handling per policy. |

### Two different layers of reliability

The **SLO of the IDP environment capability** might measure the percentage of testing environment requests completed according to contract. The **SLO of `orders-api` production** might measure the percentage of successful orders over a 30-day window. A healthy preprod environment does not replace production SLOs; a healthy platform workflow does not prove the application has no business bugs.

### “Ready” criteria should be explicit

For an environment instance: network, identity, resources, config, and permissions are ready for deployment. For a deployment: the workload achieves defined health/readiness. For an end-to-end business flow: tests or SLIs confirm user behavior. The three conclusions are related but not identical.

## 19. During an Incident: Find the Exact Environment, Artifact, and Owner

Suppose `orders-api` production throws 5xx errors after a rollout. A good environment model helps answer questions quickly:

- In which **`environmentId` and region** did the incident occur, and is staging affected?
- What are the **desired artifact** and **observed artifact**? What was the previous version?
- Did any **config or secret version** change with the release?
- Which database/queue/network resources are bound to that deployment?
- Which SLIs, alerts, incidents, and source logs reflect the impact?
- What are the responsibilities of the application team, platform capability owner, and on-call?

### Collaboration by root cause

| Symptom | Typical lead owner | Data to inspect |
| --- | --- | --- |
| New code causes business logic errors | Application owner | Commit/artifact, traces, business metrics, and rollback strategy. |
| Shared runtime fails to schedule workload | Platform/infra owner | Target, quota, node capacity, controller status. |
| Insufficient production permissions | Platform/IAM with security; application provides requirements | Policy decision, actor, workload identity, denied action. |
| Database migration breaks compatibility | Application/database owners collaborating | Schema version, migration history, data, and recovery constraints. |
| Catalog monitoring adapter fails | Platform/catalog owner | Source, freshness, error logs, mapping, and deep links. |

**Do not assume rolling back an image rolls back data.** An incompatible database migration may not reverse safely. Golden paths should encourage expand-and-contract patterns, backward-compatible schema changes, proper backup/recovery, and impact mitigation plans.

## 20. Common Architectural Choices and Trade-offs

### Shared cluster or dedicated clusters?

If a single cluster serves dev/test, the benefits are lower cost and faster environment provisioning. The risks are resource contention and a shared failure domain. Separating clusters or accounts provides stronger authorization and isolation but increases cost, operations, and upgrade overhead.

**Do not choose topology solely by the words dev/test/prod.** Base it on risk, tenancy, SLO, data classification, and capacity.

### Long-lived or ephemeral test environments?

A shared test environment can be appropriate when dependencies are complex and expensive. Ephemeral environments increase test isolation per PR, but require strong quota, data, and cleanup management. You can combine them: unit/contract tests in CI, previews for UI changes, and shared integration for expensive systems.

### How close should staging be to production?

Prioritize **parity for verification goals**; do not force copying all data or scale. To evaluate production performance and load capacity, a dedicated test plan is better than a very small staging environment.

### Must every change promote through every environment?

A `test → preprod → prod` path suits many organizations, but is not a technical law. Some applications may not need a long-lived preprod environment, instead using automated tests + guarded production canaries. What matters is that **quality evidence, permissions, and recovery capability** match the identified risk.

## 21. Measuring Developer Experience and Environment Capability Quality

The IDP is an internal product; success is not “we created four nicely named environments,” but that developers can **create, use, deploy, and reclaim** safely and reliably for their intended purpose.

| Metric | Suggested definition | Notes |
| --- | --- | --- |
| **Environment provisioning lead time** | From valid request to environment `Ready`. | Separate queue, approval, provisioning, and verification. |
| **Self-service completion rate** | Percentage of valid environment requests completed via self-service. | Do not exclude failed/canceled/abandoned from the denominator. |
| **Time to first test/deploy** | From environment creation to first successful test run or deploy. | Segment by class/workload for fair comparison. |
| **Provisioning error/stuck rate** | Rate of errors or stuck workflows per step. | Distinguish valid policy rejections from backend errors. |
| **Environment drift rate** | Number of environments with actionable drift over total tracked objects. | Define “actionable,” scope, and observation window. |
| **Isolation violations** | Events crossing IAM/network/data boundaries or quotas. | Security outweighs raw speed. |
| **Ephemeral cleanup effectiveness** | Percentage of expired environments reclaimed on time with no leaked resources. | Measure by actual resources/billing, not just deleted namespaces. |
| **Metadata/owner coverage** | Percentage of envs/deployments/resources with valid owners and mappings. | Owners can change; periodic reconciliation is needed. |
| **Promotion fidelity** | Percentage of deployments using the exact verified artifact digest. | Clearly define hotfix exceptions. |
| **Recovery readiness** | Restore/rollback/test drills succeeding per policy. | For data, do not equate image rollback with database recovery. |
| **Developer satisfaction** | Ease of use, autonomy, clarity of permissions and status, support effectiveness. | Combine telemetry with user interviews. |

### Baseline design and segmentation

Segment by **development/testing/preproduction/production**, **ephemeral/shared**, **workload type**, **resource plan**, **team**, and **risk level** before comparing. It is unreasonable to compare the creation time of a preview namespace with that of an isolated production account without noting differences in policy and resources.

### Example measurement with hypothetical numbers

A pilot creating a preview environment via ticket took **5 hours of wait time** and **25 minutes of manual work**; after self-service, it took **8 minutes of backend wait** and **7 minutes of declaration**. Assuming sequential steps, lead time dropped from **325 minutes** to **15 minutes**. These numbers only illustrate the method; they are not evidence from a real system.

Wait time does not equal total labor hours saved. To calculate economic impact, separate manual support costs, interruption frequency, and time to get features into testing.

## 22. Roadmap to Implement the Environment Model in an IDP

**Step 1 — Observe the current state.** Pick a real service and map where development, testing, staging, and production currently happen. Document cloud accounts, clusters, namespaces, data, permissions, owners, and creation time.

**Step 2 — Define taxonomy.** Agree on class names and purposes, distinguishing class from instance and execution target. Start with the classes actually needed for common workloads without forcing every team to rename everything immediately.

**Step 3 — Design the contract.** Define ID, owner, purpose, policy, quota, region, data, resources, config, release gates, status, lifecycle, and support. Only expose choices in the UI/API that developers actually need to decide.

**Step 4 — Pick the first self-service entry point.** For example, creating a testing preview environment or deploying a staging service. Use golden paths, templates, and stateful APIs/workflows before expanding to production.

**Step 5 — Guardrails before broad permissions.** Authenticate actors, IAM scopes, quotas, network/data isolation, secret references, auditing, TTL, approval exceptions, and deletion permissions. Do not use a single shared admin credential across all environments.

**Step 6 — Integrate CI/CD and observability.** Attach artifact digests, config versions, deployment status, logs, SLIs/alerts, resource bindings, and owners to the catalog; keep clear authoritative sources for each attribute.

**Step 7 — Test failure scenarios.** Cloud API timeouts, partial resource creation, request retries, quota exhaustion, missing secrets, policy rejections, lost PR-close events, production rollbacks, and non-directly-recoverable data.

**Step 8 — Measure and expand.** Gather a baseline, guide a pilot group through real journeys, measure lead time, errors, reliability, compliance, and DX; improve before scaling to more workloads/regions.

### Acceptance criteria for an environment golden path

- Authorized developers can **create or use an environment** per the documented contract.
- The system returns a request ID, real status, understandable errors, and a support path.
- Resources have owners, quotas, data classification, and policy-compliant secret handling.
- Deployments use traceable artifacts; config is environment-scoped without leaking secrets.
- The catalog links to the correct deployments, resources, runtime health, and owners.
- There are mechanisms for updates, appropriate rollbacks, resource cleanup, and lifecycle management.
- Limitations (e.g., staging only, single region only) are transparently published.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| **Environment = cluster** | Hard to change topology, cannot support multiple instances/regions. | Use logical `environmentId` and separate target mapping. |
| **Four names dev/test/stage/prod are enough** | Unknown permissions, data, owners, or readiness conditions. | Environment contracts and policy profiles. |
| **Same secret for all environments** | A dev vulnerability can impact production. | Scope identities and secrets per environment. |
| **Copying raw production data to test** | Privacy risk and unauthorized access. | Synthetic data or processed data with appropriate review/approval. |
| **Rebuilding the image at each stage** | Production artifact is no longer the tested build. | Promote artifact digest and separate configuration. |
| **Calling deployment `accepted` `healthy`** | False status, hard for developers to debug. | Distinguish accepted/provisioning/ready from observed readiness. |
| **Small staging claiming full production parity** | Fails to catch capacity/performance bugs. | Define parity dimensions and supplemental tests. |
| **Deleting namespace equals complete cleanup** | External databases/cloud resources remain. | Resource inventory and lifecycle reconciliation. |
| **Previews without TTL/owner/quota** | Orphaned resources and budget overruns. | Expiration, governance, cleanup events + reconciliation. |
| **One CI account with unlimited prod and test permissions** | Cross-boundary risk, hard to audit. | Scoped identities, policy gates, and proper separation. |
| **Every production change requires a ticket even when policy passes** | Increases queues, reduces self-service. | Risk-tiered approvals; transparent exception approvals. |
| **Catalog stores manual health** | Competing sources of truth, stale status. | Use runtime/monitoring with provenance and freshness. |
| **Treating image rollback as data rollback** | Migrations can lose or corrupt data. | Compatible schemas, restore/recovery plans, migration tests. |
| **Configuring business rules in core platform** | Platform team becomes a domain bottleneck. | Platform distributes config; applications own semantics. |
| **No support contract for environment API** | When provisioning fails, developers bounce between teams. | Owner, runbook, step-level status, safe retries. |

## 24. Case Study: Designing an Environment Model for orders-api

A company has **six backend teams**. Each team currently uses a dedicated dev namespace in a shared cluster. Integration tests run manually in the same cluster; staging has a shared database; production runs across two regions. When opening a pull request, developers typically wait for the infrastructure team to provision a namespace. Some test pipelines use production secrets to connect to external services. Sometimes staging reports “healthy” even though a migration has not completed.

Leadership wants to build an IDP so users can **self-provision test environments and deploy** without increasing data risk.

### Requirements

1. **Taxonomy:** distinguish environment classes, instances, and execution targets. Propose stable IDs for dev, PR-217 test, preprod, and multi-region production.
2. **Data model:** list `serviceId`, `environmentId`, `deploymentId`, `artifactDigest`, `ownerTeam`, resource bindings, and policy profile, explaining their relationships.
3. **Isolation:** decide whether shared-cluster testing satisfies policy; what IAM, network, quota, and data isolation must be added?
4. **Data/secrets:** replace production connections with sandboxes and appropriate data; describe the process if representative data is needed for hard cases.
5. **Golden path:** outline the workflow to create a preview environment from a PR, run tests, return status, generate dashboard links, and clean up after the PR closes.
6. **Promotion:** explain why promoting the same artifact digest with environment-specific config helps, yet production verification is still required.
7. **Preprod parity:** identify factors that must be close to production to test migrations and rollouts, and factors that can be intentionally smaller or different.
8. **Failure handling:** if the namespace succeeds but database provisioning fails, what must a retry do to avoid duplicates? If the PR close webhook is lost, how does cleanup happen?
9. **Responsibility:** who handles business code bugs, shared runtime failures, policy rejections, and stale catalog status?
10. **KPIs:** select metrics for lead time, self-service completion, cleanup, policy compliance, and satisfaction; define denominators and the “Ready” milestone.

### Solution outline

One option is using a **testing class** with preview instances that have stable IDs, owners, and TTLs; instances map to namespaces with isolated network/IAM/quotas in a sandbox runtime. The IDP receives PR requests, checks permissions, provisions a dedicated database or sandbox resource per contract, seeds synthetic data, and returns a request ID. CI runs integration tests, displays results, and the environment is reconciled for deletion upon expiration. Preprod uses the same artifact and critical deployment constraints as production while keeping data, secrets, and access separate. Production has two deployment targets by region, policy gates, and independent rollout/observability.

**There is no single solution**: if shared-cluster risk is unacceptable, separate accounts/clusters may be required; if previews are too costly, shared test environments with strong reset/cleanup can be combined. Decisions must be backed by evidence of workloads, data, risk, and cost.

## 25. Takeaways

- **An environment is a logical context** tied to purpose, permissions, data, policies, resources, and lifecycle; it is not synonymous with a cluster, namespace, or cloud account.
- **Development, testing, preproduction, and production have different goals**: fast development, repeatable testing, release verification close to production, and serving real users.
- **Separate class, instance, execution target, service, deployment, and resource binding** to support preview environments, multi-region setups, and shared resources without losing ownership.
- **The environment contract is the foundation of self-service**: inputs, Ready outputs, identity, quotas, secrets, data policies, release gates, status, retries, lifecycle, and support.
- **Enforce IAM/network/data boundaries**; never assume production credentials and real data can be used in tests. Guardrails must be enforced at the backend and authoritative systems.
- **Promote immutable artifacts with per-environment config** and verify desired/observed state; preprod parity focuses on characteristics needing verification, not copying everything.
- **Ephemeral environments require TTLs, quotas, owners, and reconciliation**; cleanup must account for resources outside the runtime.
- **Health, deployment, SLO, and policy are distinct types of state.** The catalog links to the right source, timestamp, and scope.
- **Measure IDP outcomes** through provisioning/deployment lead time, self-service completion rate, quality and reliability, isolation level, cleanup, compliance, and developer experience.

**Self-review question:** If a team wants to move a service from preprod to production across two regions, describe **which identifiers, artifacts, configs, secrets, permissions, policy gates, data, statuses, and recovery mechanisms** must be managed; explain why simply renaming a namespace from `staging` to `production` does not create a safe environment model.
