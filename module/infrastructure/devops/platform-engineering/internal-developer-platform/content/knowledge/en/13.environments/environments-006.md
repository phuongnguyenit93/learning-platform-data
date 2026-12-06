# Linking Environments with Application Versions and Dependent Resources

Suppose a developer opens the **orders-api** page in the Internal Developer Platform (IDP) and sees the application running in testing, preproduction, and production. That information alone cannot answer critical questions: **Which exact version is running in each environment? Which build was just promoted? Which databases, queues, and payment services are in use? Are any resources shared? If the application rolls back, are data and dependencies still compatible?**

A deploy command might return “success” before workloads have updated every replica. A repository might declare a new image version while runtime still serves the previous one. A service might run the same artifact in staging and production while using **different configs, data, access keys, database engines, and dependent APIs**. If the IDP only attaches an `environment = prod` label to a deployment, developers struggle to know what is actually running and what will be affected by a change.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is built as an **internal product**: developers self-create services, provision resources, and deploy via **golden paths**, while the platform publishes contracts, policies, a service catalog, support paths, and observability. This topic dives into representing **the relationships among logical environments, deployed application versions, and consumed resources/dependencies** so they can be traced, verified, released, rolled back, and reclaimed safely.

Overarching principle:

> **An environment does not “have a version” in a simplistic sense; versions belong to artifacts and deployments, while dependent resources have their own identities, versions, ownership, and lifecycles. The IDP must connect these objects with meaningful relationships, states, and authoritative sources.**

This lesson covers the data model, architectural diagrams, declaration patterns, versioning rules, dependency bindings, desired/observed states, multi-environment releases, guardrails, drift detection, incidents, KPIs, and a complete design exercise.

## 1. Why Knowing Only Environment Name and Version String Is Not Enough

A record like “orders-api / prod / v2.4.1” is a good starting point for readers, yet can mislead unless clarified:

1. **What is `v2.4.1`?** A Git tag, image tag, image digest, Helm chart version, API version, or in-app declared version?
2. **Desired or executed?** Does GitOps want to run `v2.4.1`, or has runtime confirmed every target is running it?
3. **Which scope?** Do production region A and region B have the same version? How much traffic is canary receiving?
4. **Which configuration?** One artifact can run with two versions of feature flags or config.
5. **Which data and dependencies?** What database schema, message contract, and upstream service version?
6. **At what timestamp?** When was the snapshot taken, is it stale, and is it rolling out or rolling back?
7. **Who is accountable?** Who are the application owner, database owner, and platform owner?

Separate two questions:

- **“What should this environment run?”** — desired state defined by the organization's release/config controller.
- **“What is this environment actually running and connected to?”** — observed state from runtime, cloud/resource APIs, telemetry, and authoritative sources.

When the two diverge, the IDP should **surface the discrepancy** instead of silently treating whichever value was written last as truth.

## 2. Identity Model: Service, Environment, Release, Deployment

To design a linking system, define non-conflated objects.

| Entity | Semantics | Illustrative example |
| --- | --- | --- |
| **Service** | Logical application/component with an owner and business goal. | `orders-api` |
| **Environment class** | Environment group with purpose and policy. | `development`, `testing`, `preproduction`, `production` |
| **Environment instance** | Specific logical context with owner, scope, lifecycle, and target. | `checkout-preprod`, `checkout-prod` |
| **Execution target** | Physical/technical execution location. | `account-a` / `cluster-east` / `namespace-orders` |
| **Artifact** | Immutable build output with specific content. | OCI image identified by SHA-256 digest |
| **Release candidate** | Bundle of artifacts and evidence proposed for promotion. | `release-2026-12-01-1` |
| **Deployment** | An application/instance of artifact + config to an environment/target. | `deploy-2084` |
| **Rollout** | Multi-step process shifting workload/traffic to a change. | Canary 10% → 50% → 100% |
| **Configuration revision** | Authoritative configuration version. | `cfg-orders-prod-42` |
| **Resource** | Database, queue, bucket, identity, cache, load balancer... | `postgres-orders-prod-01` |
| **Resource binding** | Scoped relationship between a consumer and a resource. | `orders-api` production uses primary DB |
| **Dependency** | Component called or required by a service to operate. | `payment-api`, broker, managed PostgreSQL |

**Environment instance** is not synonymous with **deployment**. The environment remains `checkout-prod` across many releases; deployment history changes continuously. An environment can run multiple services, a service can exist in multiple environments, and a service within production can have multiple deployments by region, tenant, or rollout strategy.

### Identifier keys that should remain stable

Prefer **`serviceId`, `environmentId`, `deploymentId`, `artifactDigest`, `resourceId`, and `providerRef`** over display names alone. For example, renaming a cluster or moving a namespace to another cluster does not change the logical `environmentId`. Stable keys ensure the catalog, APIs, and audits track the exact right objects.

## 3. Relationship Diagram: A Service Has More Than One Version

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    ENVIRONMENT_CLASS ||--o{ ENVIRONMENT : profiles
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
    SERVICE ||--o{ DEPLOYMENT : runs_as
    ARTIFACT ||--o{ DEPLOYMENT : deployed_by
    DEPLOYMENT ||--o{ CONFIG_BINDING : configured_with
    CONFIG_REVISION ||--o{ CONFIG_BINDING : provides
    DEPLOYMENT ||--o{ RESOURCE_BINDING : consumes
    RESOURCE ||--o{ RESOURCE_BINDING : bound_to
    SERVICE ||--o{ SERVICE_DEPENDENCY : depends_on
    ENVIRONMENT ||--o{ EXECUTION_TARGET : mapped_to
    RELEASE ||--o{ RELEASE_ARTIFACT : includes
    ARTIFACT ||--o{ RELEASE_ARTIFACT : packaged_in
~~~

The diagram depicts a **conceptual model**, not requiring every entity to map 1:1 to a physical table. One resource can be used by multiple deployments; one deployment can hold multiple config/secret references; and one release can include multiple artifacts. For multi-region deployments, **target placement, traffic allocation, tenant/scope, and observed replica sets** may also be needed.

### Many-to-many relationships to manage

1. **Service ↔ Environment:** a service operates in many environments; an environment hosts many services.
2. **Artifact ↔ Deployment:** an artifact promotes across environments; a service can run two artifacts concurrently during a canary.
3. **Deployment ↔ Resource:** deployments use different DBs/queues/caches; shared resources have multiple consumers.
4. **Service ↔ Service dependency:** an API calls multiple services; a service has multiple consumers.
5. **Release ↔ Artifact:** a system release can combine an API image, worker image, migration bundle, or frontend assets.

Collapsing these into one “environment version” column prevents the IDP from answering accurately when a rollout is partial, a shared dependency changes schema, or one region still runs an old version.

## 4. Application Versions Span Multiple Layers

In practice, the word “version” can refer to many distinct levels. Store **version type and source** explicitly.

| Version type | Description | Typical authoritative source |
| --- | --- | --- |
| **Source revision** | Commit SHA or revision in Git. | Git hosting/repository. |
| **Source tag/release tag** | Name assigned by release workflows. | Git/release tooling; tags can move if unprotected. |
| **Build run ID** | Specific build and test execution. | CI/build system. |
| **Artifact digest** | Immutable content identity of an artifact. | Artifact/container registry and build provenance. |
| **Artifact tag** | Convenient label like `v2.4.1` or `pr-217`. | Registry; may be mutable depending on policy. |
| **Deployment revision** | Specific revision rolled out. | CD/GitOps/deployment controller. |
| **Configuration revision/hash** | Applied non-secret configuration set. | Config service/GitOps and runtime observation. |
| **Secret version/reference** | Permitted credential version. | Secret manager; never store plaintext in catalog. |
| **Database schema version** | Schema/migration milestone of a data store. | Migration tooling and DB actual schema/version table. |
| **API/contract version** | Communication contract with consumers/upstreams. | API spec/contract registry and compatibility tests. |
| **Dependency engine version** | Running PostgreSQL, Redis, Kafka, runtime... | Provider/runtime/resource inventory. |

A service might report **2.4.1** on `/version`, yet its image digest might differ from the intended build if a pipeline rebuilt it. Use **artifact digest and build provenance** as the technical key for what is deployed, paired with **business release version** for human readability.

### Does Semantic Versioning solve every relationship?

No. Semantic Versioning is a helpful convention when products/contracts have clear public API policies. Many internal services, database schemas, and managed services do not follow the same convention. **Do not infer compatibility solely from minor or major version bumps**; contract tests, compatibility declarations, migration strategies, and real evidence are required.

## 5. Distinguishing Desired, Applied, and Observed State

When a developer clicks Deploy, there are at least three distinct moments:

1. **Desired:** the release controller accepts a request for `orders-api` digest B in preprod.
2. **Applied/accepted:** the pipeline or Kubernetes API receives the manifest and starts rolling out.
3. **Observed/verified:** runtime actually serves digest B across designated targets/traffic, and health and policy checks pass criteria.

A semantics-free `deployed=true` record can mask critical discrepancies.

| Item | Desired | Observed | Meaning |
| --- | --- | --- | --- |
| Image digest | B | A | Rollout has not converged or is blocked. |
| Replicas ready | 4 | 3 | One replica not ready; not necessarily an immediate rollback. |
| Runtime target | region A + B | A updated, B not | Multi-region rollout incomplete. |
| Config hash | `cfg-42` | `cfg-41` | Config unapplied or drifted. |
| DB schema | version 18 | version 17 | Migration not run or failed. |
| Policy result | required pass | last assessment stale | No confirming evidence yet. |

**Observed does not strictly mean “all pods running.”** During rolling deployments or canaries, a target can intentionally serve multiple versions concurrently. Contracts must express **sets of active artifacts and traffic/replica shares**, not force a single scalar value.

## 6. Linking with Immutable Artifacts and Build Provenance

When releasing across environments, a useful practice is **build once, promote the same artifact digest**, supplying configs and secret references per environment.

~~~mermaid
flowchart LR
    SRC["Git revision + code review"]
    CI["CI tests + scan + build"]
    REG["Immutable artifact / digest + provenance"]
    TEST["Testing deployment"]
    PRE["Preproduction deployment"]
    GATE{"Release / policy gates"}
    PROD["Production rollout"]
    OBS["Runtime observations + SLI + audit"]
    SRC --> CI --> REG
    REG --> TEST
    TEST -->|"contract / integration tests"| PRE
    PRE -->|"release evidence"| GATE
    GATE -->|"allow"| PROD --> OBS
    GATE -->|"deny"| HOLD["Hold / repair / exception"]
~~~

**Digests must be verified at enforcement points.** Container tags like `orders-api:v2.4.1` help humans recognize releases, yet can be repointed unless registry immutability policies prevent it. Record the exact artifact digest on deployments and verify observed images.

### Provenance links worth storing

- Git repository ID and source commit.
- CI build/run ID, test/scan result references.
- Artifact registry/reference and digest.
- Release candidate ID and approving person/automation.
- Deployment request/run ID, actor, policy decision.
- Environment ID, config revision, and target.
- Observed artifact/status and observation timestamp.

The platform should not duplicate full build logs, artifacts, and audit data into the catalog when **references to authoritative sources** suffice.

## 7. Environments and Deployments Do Not Share the Same Lifecycle

A staging environment is long-lived while deployments change constantly. A preview environment may live 24 hours and receive 5 revisions from the same PR. A production environment may run canary A/B concurrently and then roll back.

### Different events

| Event | Objects that change | Objects that can stay unchanged |
| --- | --- | --- |
| Create preview | Environment instance, target, resource bindings. | Service identity. |
| Build new PR revision | Artifact and build run. | Environment and many resource bindings. |
| Deploy new artifact | Deployment/revision, observed runtime state. | Environment ID, database ID if still fitting. |
| Change config/feature flag | Config revision; may alter observed behavior. | Artifact digest may remain unchanged. |
| Scale service | Desired/observed replica count and capacity. | Artifact and environment identity. |
| Database migration | Schema version and data. | Another artifact may be running in parallel. |
| Add new region | Execution target and new deployments. | Logical production environment ID. |
| Delete preview | Environment lifecycle, bindings, resources per ownership. | Service identity and policy-retained release history. |

Therefore, APIs must never assume **“change environment = change version”** or **“delete deployment = delete entire database.”**

## 8. What Types of Dependent Resources Exist?

A **Dependency** is any component a service needs to deliver its intended behavior. Some dependencies are platform-provisioned resources; some are services owned by other teams; some are external SaaS/APIs.

| Dependency group | Example | Identity/version to manage |
| --- | --- | --- |
| **Database** | Managed PostgreSQL, `orders` schema. | Provider resource ID, engine version, schema version, ownership. |
| **Message infrastructure** | Queue, topic, broker, DLQ. | Namespace/topic ID, message contract version, consumers. |
| **Object storage** | Receipt image bucket or test attachments. | Resource ID, region, access policy, retention. |
| **Cache/search** | Redis, search index. | Instance/index, engine version, data isolation. |
| **Internal API** | `payment-api`, `inventory-service`. | Service ID, endpoint reference, API contract/version, environment. |
| **External API** | Payment sandbox/live, email provider. | Provider, account/mode, API version, authorization, side effects. |
| **Identity/secrets** | Workload identity, secret reference, certificate. | Role/scope, secret ref/version, rotation, and validity. |
| **Networking** | Gateway, ingress, DNS, routes. | Route ID, network zone, policy, target. |
| **Runtime platform** | Cluster, namespace, PaaS app, serverless target. | Target ID, platform/runtime version, health. |
| **Observability** | Logs/metrics/traces, SLO dashboard. | Source provider, dashboard/alert refs, environment labels. |

Do not conflate **declared dependencies** with **dependencies actually observed via traffic**. An API may declare calling `inventory-service` yet never invoke it during an observation window; conversely, traffic may reveal an unregistered dependency. Both are useful when tagged with source and timestamp.

## 9. Resource Binding: A Relationship with Purpose, Permissions, and Lifecycle

A **resource binding** should say more than “linked to DB.” It must specify **who consumes it, for what purpose, in which environment, whether it is owned/deletable, and which source confirms the relationship**.

| Binding field | Meaning | Example |
| --- | --- | --- |
| **`bindingId`** | Stable identifier of the relationship. | `bind-orders-prod-db` |
| **`consumerServiceId`** | Service consuming the resource. | `orders-api` |
| **`environmentId`** | Logical environment of the consumer. | `checkout-prod` |
| **`deploymentScope`** | Specific deployment/target/tenant if needed. | `production` / `region-a` |
| **`resourceRef`** | Provider + account + region + resource ID. | `db-provider/account-a/region-a/db-42` |
| **`role`** | Resource role for the consumer. | `primary-database` |
| **`accessMode`** | Desired access level. | `read-write` via workload identity |
| **`ownership`** | Dedicated, shared, externally-managed, retained. | `dedicated` |
| **`lifecyclePolicy`** | Rules for provisioning, changing, and reclaiming. | `never-delete-with-deployment` |
| **`sourceRef`** | Ownership/observed binding source. | `provision-run-804` |

**Resource bindings do not contain plaintext secrets.** They reference only the identity/secret manager and contract. Provider identities must distinguish identically named resources across cloud accounts, regions, or tenants.

### Shared resources differ from dedicated resources

A queue broker may serve 30 services, each with its own topic and IAM. When `orders-api` staging is deleted, revoke only **staging-owned topics/bindings** per policy—never delete the shared broker. Dedicated test databases can be deleted after TTL; production databases may require retention even after deployments vanish.

**Consumption relationship and deletion ownership are two separate properties.**

## 10. Dependency Graph: Impact Map of Changes

A dependency graph helps answer **which service depends on which component** and **which environments are impacted**. Yet the graph needs edge types and observation confidence, not generic arrows.

~~~mermaid
flowchart TB
    ORDER["orders-api / production"]
    DB["orders-postgres / prod"]
    PAY["payment-api / prod"]
    INV["inventory-api / prod"]
    TOPIC["orders-events / prod"]
    BROKER["Shared messaging cluster"]
    SECRET["orders-prod workload identity"]
    EXT["External live payment provider"]
    ORDER -->|"read-write DB"| DB
    ORDER -->|"HTTP API contract v2"| PAY
    ORDER -->|"HTTP stock lookup"| INV
    ORDER -->|"publishes event schema v3"| TOPIC
    TOPIC -->|"hosted on"| BROKER
    ORDER -->|"identity binding"| SECRET
    PAY -->|"authorized integration"| EXT
~~~

An accurate graph answers: if **`payment-api` production** changes its API contract, does `orders-api` production need re-verification? If the **shared messaging cluster** has an outage, which services may be affected? If **`orders-postgres`** is proposed for deletion, are there remaining consumers or data to preserve?

### Do not infer impact solely from an edge's existence

A service may tolerate dependency errors via caching, retries, or degraded modes. Relationship maps show **propagation risk**, not proof an incident propagated. Combine with runtime telemetry, traces, SLIs, observation windows, and recovery contracts.

## 11. Desired Dependencies and Observed Dependencies

The IDP can learn dependencies from multiple sources:

| Source | What it tells you | Limitations |
| --- | --- | --- |
| **Software template / service metadata** | Dependencies the service declares it needs. | Can go stale if code/config changes. |
| **IaC / environment request** | Resources workflows intend to provision and bind. | Does not prove provider created them or app uses them. |
| **GitOps / release manifest** | Desired endpoints/bindings/configs in a release. | Runtime may not have converged or may have drifted. |
| **Cloud / DB / IAM provider** | Existing resources and actual bindings/permissions at provider. | Does not know full business semantics of each relationship. |
| **Tracing / network telemetry** | Calls or traffic observed in a window. | Absent traffic does not mean no dependency; sampling can miss calls. |
| **Contract registry** | Published API/message schema versions. | Does not guarantee all consumers actually comply. |
| **Application owner input** | Intent and criticality of dependencies. | Needs verification against runtime and periodic updates. |

A sound design records **provenance** on relationship edges: declared, provisioned, observed, inferred; with `source` and `observedAt`. When sources disagree, display supplemental info or drift alerts instead of overwriting one source with a newer timestamp.

### Do not infer from “absent in traces”

A dependency invoked by a nightly job may not appear in a 15-minute trace window. If the system auto-deletes a binding due to missing traffic, the job will fail later. **Lifecycle decisions come from authoritative ownership and contracts**, not missing telemetry alone.

## 12. Dependency Versions Are Not Application Versions

A release of `orders-api` may be compatible with payment API `v2-v3`, database schema `17-19`, and message schema `v3`. That matters more than merely knowing the dependency runs “latest.”

| Dependency | What needs versioning | What must be verified |
| --- | --- | --- |
| **Internal HTTP API** | API contract version, endpoint/method schema. | Backward/forward compatibility, consumer-driven contract tests. |
| **Message event** | Event schema and read/write semantics. | Can old consumers tolerate new fields and semantic changes? |
| **Database** | Schema migration version, engine version, features. | Can old and new app versions coexist during rollout? |
| **In-artifact libraries** | Dependency lockfile and SBOM/provenance. | Did the build use the exact verified dependencies? |
| **Managed service** | Engine family/version, enabled capabilities. | Driver compatibility, maintenance/upgrade windows. |
| **Secrets / certificates** | Reference/version and expiry. | Do clients reload, and are issuer/audience and permissions right? |
| **Network interface** | Routes, DNS targets, policy revisions. | Connects to the right environment and is authorized. |

**The latest version is not always compatible.** Inspect contracts and test evidence; a database engine or API upgrade may require coordinating across multiple services.

## 13. Schema Migrations: The Hard Part of Rollbacks

Rolling back a container image is usually simpler than rolling back data. If deploying app B runs a migration dropping a column app A still needs, reverting to image A **does not restore the lost column or data**.

### Expand-and-contract strategy

Suppose you want to rename `customer_name` to `buyer_name`:

1. **Expand:** add the new column/field without breaking old consumers.
2. **Transition:** new app reads/writes compatibly; backfill data in a controlled manner.
3. **Observe:** verify both old and new deployments work during the rollout window.
4. **Contract:** drop the old field only once all relevant consumers have migrated and the rollback window allows.

### Example compatibility table

| App version | DB schema 17 | DB schema 18 | DB schema 19 |
| --- | --- | --- | --- |
| `orders-api` A | Supported | Supported if additive | Unsupported after breaking removal |
| `orders-api` B | May be unsupported | Supported | Supported if contract preserved |
| `orders-worker` A | Supported | Supported if additive | Must evaluate before dropping field |

This table is illustrative only, **not a truth about any real software**. In practice, compatibility must be proven with tests and schema policies. The IDP should record **database schema version per resource/environment**, link migration runs, and know which app versions still consume the data.

### Migration ownership

The platform can provide workflows, backups, policies, secret access, and audits; the **application/data owner** owns migration contents, domain compatibility, and data preservation strategies. Never let an IDP controller treat a business migration as reversible just because deployment has a Rollback button.

## 14. Message Contracts and Asynchronous Compatibility

With queues/topics, old and new consumers often process the same stream during releases. Therefore, manage:

- Topic/queue resource identity and environment scope.
- Publisher service and consumer service identities.
- Schema version and registry reference.
- Producer/consumer compatibility policies.
- Consumer groups, offsets/backlog, and retry/DLQ semantics.
- Data retention and replay/duplicate handling.
- Publish/subscribe permissions by identity and environment.

**Changing an event schema** can affect more consumers than changing a direct HTTP API, because older messages remain queued and get processed even after code rolls back. Before retiring a topic or deploying a breaking schema, know the consumers, pending backlog, and contract history.

### Prevent cross-environment links

`orders-api` testing must never accidentally publish to **`orders-events` production** due to matching topic names or credentials. Resource bindings must carry provider/account/tenant/environment and IAM/network enforcement; **do not rely solely on a `test-` name prefix**.

## 15. External Dependencies and Sandbox/Live Modes

Production services may call a live payment provider while preproduction uses a sandbox. Even with the same artifact, **side-effect behavior must be controlled per environment**.

| Binding field | Illustrative example | Notes |
| --- | --- | --- |
| Provider/account | `payment-provider` / `sandbox-account` | Never write secrets into metadata. |
| Environment scope | `checkout-preprod` | Cannot auto-switch to production account. |
| Endpoint reference | `sandbox-payment-api` | Declaration alone is insufficient; network policy must align. |
| API contract/version | `payments-v2` | Run contract tests and error handling checks. |
| Identity reference | `secret://checkout/preprod/payment` | Permissions usable only in the exact workload/environment. |
| Side-effect policy | `no-real-charges` | May need negative tests to guarantee. |
| Observability link | `dashboard/sandbox-payment` | Check permissions, source, and timestamp. |

A `paymentMode=sandbox` setting expresses **intent**, yet creates no security boundary if the workload still holds live credentials and network access to the real endpoint. The IDP must enforce permissions at **secret manager, IAM, network, and integration profiles**.

## 16. Configuration and Secrets Are Part of the Deployment

The same artifact digest behaves differently when:

- Config profiles change retry budgets, timeouts, feature flags, log levels, or destinations.
- Secret references point to different credentials/versions.
- DNS/network routes shift to different upstreams.
- DB schemas and data change.

Thus, a deployment record must link **artifact version + config revision + secret references + dependency bindings**.

### Example release manifest declaration

~~~yaml
# Illustrative schema for an IDP, not an existing standard CRD/API.
apiVersion: platform.example.org/v1alpha1
kind: ServiceEnvironmentRelease
metadata:
  name: orders-api-preprod-rc42
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  environmentId: checkout-preprod
  targetSelector:
    region: region-a
  source:
    repositoryId: repo-orders-api
    revision: commit-abc123
    buildRunId: build-8042
  artifact:
    reference: registry.example.org/orders-api
    digest: sha256:example-placeholder
  configuration:
    profile: preproduction
    revision: cfg-orders-preprod-42
  workloadIdentityRef: identity://checkout/preprod/orders-api
  dependencyBindings:
    - role: primary-database
      resourceRef: db://account-preprod/region-a/orders-pg
      requiredSchema: orders-schema-v18
      access: read-write
    - role: event-publisher
      resourceRef: mq://sandbox-cluster/orders-events-preprod
      requiredContract: orders-event-v3
      access: publish
    - role: payment-gateway
      serviceRef: external://payments/sandbox
      requiredContract: payments-v2
  verification:
    requireRuntimeReady: true
    requireDependencyChecks: true
    requirePolicyAssessment: true
~~~

IDs, URLs, digests, and resource schemes are **custom instructional examples**, not directly deployable. The placeholder digest is not a valid OCI hash. `requiredSchema`/`requiredContract` are **desired constraints**: the backend must check compatibility against real sources, never trusting a client claiming “passed.”

### What must the declaration omit?

- Plaintext DB passwords, API tokens, or private keys.
- Cloud admin rights or arbitrary policy-bypassing roles.
- Live payment credentials in preprod.
- Manually entered “health=green” evidence.

**Secret refs** may appear as permissioned metadata, while actual secret values stay in the secret manager; workload identities access only authorized credentials.

## 17. Self-Service API Contract Linking Environments and Releases

A self-service API should let developers request **deploying a verified artifact to a valid environment**, where resource bindings are provisioned or verified by the platform.

### Key steps

1. **Authenticate requester:** actor and owner team.
2. **Validate target:** environment ID, class, region, tenant, lifecycle, and status.
3. **Authorize action:** allowed to deploy, change config, and bind resources?
4. **Validate artifact:** digest, provenance, scan/test evidence, and release policy.
5. **Resolve dependencies:** check resource refs, environment scopes, access modes, and availability.
6. **Check compatibility:** DB schema, API/message contracts, and config revision.
7. **Admit capacity/policy:** quotas, IAM, network/data restrictions, change windows when applicable.
8. **Start workflow:** return request ID and async status.
9. **Observe rollout:** desired/observed versions, traffic split, health, and errors.
10. **Publish result:** links to runtime, deployment, resource inventory, config, and support contacts.

### Example response upon request acceptance

~~~json
{
  "requestId": "deploy-req-8042",
  "serviceId": "orders-api",
  "environmentId": "checkout-preprod",
  "status": "accepted",
  "desiredArtifact": "sha256:example-placeholder",
  "configRevision": "cfg-orders-preprod-42",
  "statusUrl": "https://platform.example.org/deployments/deploy-req-8042",
  "links": {
    "catalog": "https://platform.example.org/catalog/orders-api"
  }
}
~~~

**Accepted is not Ready.** Monitor the workflow until runtime confirms the exact artifact/config and required dependencies pass verification. Sample data does not represent a real system.

## 18. Provisioning Resources and Deploying Apps: Coordinate Without Merging Permissions

A golden path may let developers “Create service + PostgreSQL + Deploy preprod” in one request, yet the backend must preserve permission boundaries:

| Action | Authority potentially needed | Why separate |
| --- | --- | --- |
| Create environment | Environment control plane, IAM, and quota. | Prevent every deployer from creating unlimited accounts/clusters. |
| Create PostgreSQL | Provisioning service/IaC/cloud policy. | Enforce data classification, backups, resource plans. |
| Bind DB to service | IAM/network/secret manager and resource owner. | Prevent test services from pointing at production DBs. |
| Migrate schema | Application/data owner and migration workflow. | Can make irreversible data changes. |
| Deploy artifact | CI/CD policy, application owner, runtime authorization. | Control provenance, target, risk, and rollout. |
| Change quota/region | Platform/capacity authority. | Can impact cost, data locality, and SLOs. |
| Delete resource | Lifecycle controller and data/retention policy. | Avoid deleting shared resources or data requiring retention. |

**One screen does not mean one credential.** Developers are authorized to request a standard workflow; the backend uses **distinct, narrowly scoped machine identities**, auditing every decision.

## 19. Execution Flow and Final State Verification

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP Release API
    participant IAM as AuthZ / Policy
    participant INV as Environment + Resource Registry
    participant DEP as Dependency / Provider APIs
    participant CD as CD / GitOps
    participant RUN as Runtime / Monitoring
    participant CAT as Catalog

    Dev->>API: Deploy artifact B to checkout-preprod
    API->>IAM: Check actor, service, environment permissions
    IAM-->>API: Allow / deny + policy decision
    API->>INV: Resolve environment, config, and resource bindings
    INV-->>API: IDs, scope, owner, version references
    API->>DEP: Verify DB schema, API contract, permissions, and status
    DEP-->>API: Compatibility/availability evidence
    alt Fails contract/policy
      API-->>Dev: Rejected + reason / remediation
    else Valid
      API->>CD: Start deployment run + desired version
      API-->>Dev: Accepted + request ID
      CD->>RUN: Apply artifact B + scoped config / identity
      RUN-->>CD: Observed artifact, readiness, rollout status
      CD->>INV: Update deployment observations/references
      CD->>CAT: Publish version, environment, dependency links
      CD-->>API: Ready / Degraded / Failed
      API-->>Dev: Status + logs + evidence links
    end
~~~

Key point: **a passing dependency check at admission time does not guarantee the dependency stays healthy**. Post-rollout, monitoring must track SLIs/alerts and runtime state; if a dependency breaks contracts or fails, the catalog updates its projection with provenance.

### Completion conditions can vary by workload

For an HTTP API: exact digest, replicas ready, routing active, smoke tests passing. For a worker: consumer registration, queue permissions, safe test-event handling. For a batch job: job run completes, outputs verified. The platform should support **per-workload-type contracts** rather than forcing one generic HTTP check on every service.

## 20. Release Record: Auditable Snapshot, Not a Live State Table

When investigating yesterday's incident, operators need to know **what was deployed and what it depended on at that time**, not merely current state.

An **immutable or append-only release/deployment record** can store:

- `serviceId`/`environmentId`/`target(s)`, requested release, and artifact digest.
- Source commit/build provenance and test/scan evidence.
- Config revision/hash, feature flag references, and metadata-level identity/secret refs.
- List of dependency bindings and policy/compatibility decisions at deploy time.
- Deployment start/end, rollout steps, actor, and approvals.
- Observed versions, health, and verified state per target.
- Subsequent changes (rollbacks, drift, remediation) as separate event records.

**Never copy plaintext secrets or customer data into release records.** If a resource is recreated with the same name yet a different ID, history must distinguish the two resource incarnations.

### “Point-in-time snapshot” and “current state” are two data products

Release history is evidence of what was decided and observed over a specific period; the catalog's current view gives access to the latest state. Both datasets must **cross-reference each other** without merging into one continuously overwritten field.

## 21. Multi-Region, Canary, and Blue-Green Models

A production environment can hold multiple runtime targets and serve two artifact versions concurrently during changes.

~~~mermaid
flowchart TB
    PROD["Environment: checkout-production"]
    R1["Region A"]
    R2["Region B"]
    STABLE["Stable orders-api artifact A"]
    CANARY["Canary orders-api artifact B"]
    DB1["Orders DB region A"]
    DB2["Orders DB region B / replica"]
    PAY["payment-api production contract"]

    PROD --> R1
    PROD --> R2
    R1 -->|"90% traffic"| STABLE
    R1 -->|"10% traffic"| CANARY
    R2 -->|"100% traffic"| STABLE
    STABLE --> DB1
    CANARY --> DB1
    STABLE -. "region scoped access" .-> DB2
    CANARY --> PAY
~~~

This diagram is illustrative only; the dashed arrow between stable service and DB region B shows a potential relationship requiring authorization, **not implying every replica can write or data can be accessed cross-region arbitrarily**.

### States to display

| Scope | Artifact | Traffic | Observed status |
| --- | --- | --- | --- |
| Production / region A / stable | A | 90% | Healthy |
| Production / region A / canary | B | 10% | Degraded |
| Production / region B / stable | A | 100% | Healthy |

If the catalog merely displays “Production version B,” incident responders will not realize **region B still runs A** and only 10% of region A traffic hits B. Show **sets of deployment/traffic targets** and observation timestamps; an “overall” label should appear only when its aggregation rules are published.

### Blue-green does not mean two independent logical environments

Blue/green can be **two deployment slots/target groups inside the same production environment**, shifting traffic between them. It can also be implemented as two independent environments depending on architecture. The IDP model must explicitly record **logical environment, deployment slot, routes, and resource bindings** rather than guessing from the words `blue`/`green`.

## 22. Cross-Environment Connections Are Structural Errors Needing Guardrails

One of the biggest risks is **a testing deployment binding to a production DB, queue, or secret** due to a config typo.

Appropriate controls:

1. **Resolve by resource ID and metadata scope**, not just a `DB_HOST` string.
2. **Validate environment/tenant/account/region** at admission prior to binding.
3. **Protect via IAM/workload identity:** test workloads have zero permissions on prod resources.
4. **Protect via network policies/egress controls:** no unauthorized network paths exist.
5. **Data classification:** synthetic/test data and production data carry distinct requirements.
6. **Verify side effects:** live payments, real emails/SMS, and events to production topics require dedicated policies.
7. **Negative tests:** probe forbidden paths using safe canary targets; verify denial.
8. **Audit:** actor, policy decision, and actual runtime resource bindings.

A `environment=testing` or `paymentMode=sandbox` config alone **is insufficient** if the machine identity holds production rights and the network remains open. Guardrails must be enforced at systems that actually hold authority.

### Intentional sharing cases

There are approved cases for non-production reading statistical data or safe read-only endpoints. These require clear **scope, purpose, data classification, approval, lifespan, auditing, and revocability**. Never let a valid exception turn cross-environment access into the default.

## 23. Which Data Should the Catalog and Environment Registry Own?

The service catalog is the discovery point for “who owns this service, where does it run, which version is live, what does it depend on.” Yet **authoritative sources are usually distributed**.

| Attribute | Typical authoritative source | What the catalog displays |
| --- | --- | --- |
| Service identity/owner | Organization-selected team registry/service metadata. | Owner and team contacts, source links. |
| Environment ID/class/lifecycle | Environment registry/control plane. | Environment list, TTL, profiles, and links. |
| Desired artifact/config | GitOps/release/config service. | Desired revision/hash, rollout links. |
| Observed artifact/replicas/target | Runtime/deployment controller. | Observed version/status/timestamp per target. |
| Resource IDs, existence, engine versions | Cloud/provider/IaC inventory. | Resource bindings and source links. |
| DB schema | Migration tooling and database actual state. | Schema version + evidence/migration link. |
| API/message contracts | Contract/schema registry and tests. | Version/ref, compatibility results. |
| Identity and secrets | IAM/secret manager. | References, permissions, and viewable status only. |
| Health/SLI/alerts | Monitoring/alerting. | Summaries with `observedAt`/freshness, deep links. |
| Policy compliance | Policy evaluation engine. | Outcomes, policy version, timestamp, evidence. |

**The catalog can store caches/snapshots** for fast search, yet requires provenance, scope, timestamps, TTL/freshness, and viewing permissions. Never allow editing `production version=2.4.1` via a text box if runtime/CI is the confirming source. Manual metadata entry is valid for attributes the catalog is assigned to own (e.g., service description), not for infrastructure/compliance states.

## 24. Presenting a Current View Without Creating a Competing Source of Truth

An entry for `orders-api` can display:

~~~text
Service: orders-api                 Owner: team-checkout

Environment: checkout-preprod
  Desired artifact: B                Source: GitOps
  Observed artifact: B               Source: runtime / 09:31 UTC
  Config revision: cfg-42            Source: config service
  Database: orders-pg-preprod        Engine: PostgreSQL (provider)
  Schema: orders-schema-v18          Source: migration registry
  Message topic: orders-events-preprod, contract v3
  Payment integration: sandbox, API contract v2
  Deployment: Ready                  Source: deployment controller
  Health/SLO: see monitoring         Last observed: 09:31 UTC

Environment: checkout-production
  Region A: artifact A stable, B canary; rollout in progress
  Region B: artifact A stable
  Database and integrations: production-scoped bindings

Links: release history | dependencies | resource inventory |
       runtime | configuration | alerts | policies | runbook
~~~

This is a hypothetical display model. It lets developers navigate **environment → deployments/artifacts → dependencies/resources** and open source systems when remediating issues. Never claim **all dependencies are healthy** simply because the app deployment reports Ready.

### Freshness and conflicts

- **Desired B / Observed A:** show rollout pending or drift per controller, not “B deployed.”
- **Runtime healthy / SLI degraded:** two distinct state dimensions.
- **DB schema assessment stale:** show last checked and verification path; never auto-flip to pass.
- **Provider unavailable:** show Unknown/Stale; never silently assume “no dependencies.”
- **Two sources with differing semantics:** never use “last write wins” to overwrite discrepancies.

## 25. Production Incidents: Tracing Back Through Releases and the Dependency Graph

When 5xx errors spike post-deploy, on-call responders need to know not only “new code” but **everything that changed across the environment**.

### Suggested investigation journey

1. Open the affected **`serviceId` + `environmentId` + region/tenant**.
2. Identify desired/observed artifacts, config revisions, rollout steps, and traffic allocation.
3. Find recent deployment runs and release candidates around the failure onset.
4. Compare dependency bindings, DB schemas, API contracts, and secret references before/after.
5. Inspect telemetry: application traces, dependency latency/errors, resource/queue health, policy changes.
6. Identify primary owner: application, dependent service, DB/data, runtime, or platform binding.
7. Choose mitigation: stop canary, shift traffic back, roll back artifact, adjust config, failover... per risk.
8. Evaluate **data, schema, and message compatibility** rollbacks before destructive changes.
9. Update the incident, audit, and later harden golden paths/checks if the failure was preventable.

### Root cause classification table

| Symptom | Hypothesis | Evidence to look for |
| --- | --- | --- |
| 5xx spikes only on canary B | Bug or config difference in B. | Traces, config diff, traffic split, deployment ID. |
| Both A and B fail after DB migration | Schema/data change affecting multiple versions. | Migration run, schema version, active consumers. |
| One region fails, other does not | Regional target/DB/network/secrets. | Region-scoped resource bindings, provider health. |
| Service healthy yet payment failures rise | Upstream dependency or live integration issue. | API contracts, upstream SLIs, response errors. |
| Test environment calls production topic | Wrong resource binding/identity/network policy. | IAM logs, provider resource IDs, policy decisions. |

**A dependency edge alone does not prove root cause.** Correlate timestamps and telemetry evidence; avoid blaming a service merely because an edge exists in the graph.

## 26. App Rollback, Config Rollback, and Data Rollback Differ

A UI with a “Rollback” button must state clearly **which object is being reverted**:

| Rollback type | What it can do | What it does not fix automatically |
| --- | --- | --- |
| **Artifact rollback** | Revert workload to digest A. | Schemas or data already altered by migrations. |
| **Config rollback** | Restore previous config revision. | Credentials already rotated/revoked, newly written data. |
| **Traffic rollback** | Drain canary traffic, shift to stable slot. | Bugs in shared DBs, queues, or dependencies. |
| **Dependency version rollback** | Revert API/engine to supported version if provider allows. | Data/contract compatibility, downtime, and data loss risk. |
| **Data restore** | Restore snapshot/backup per runbook. | Transactions after snapshot, downstream consumer sync, RPO/RTO. |

The IDP can support rollback workflows, yet must publish **preconditions**, permissions, and risks for each type. In production, a single button silently rolling back the database without checking data/consumers is a dangerous design.

### “Rolled back” needs observed evidence

The release controller issuing a revert to A is not enough; runtime must confirm A serves the intended targets, config matches the right revision, errors/latency are acceptable, and dependencies are compatible. Append event history rather than erasing traces of the faulty release.

## 27. Drift and Reconciliation Across Environments, Artifacts, and Resources

**Drift** is divergence between managed state and actual state, or between metadata/bindings and authoritative sources.

| Drift | Example | How to handle |
| --- | --- | --- |
| **Release drift** | GitOps desires B, runtime remains A past convergence window. | Check rollout/policies, controlled reconciliation. |
| **Config drift** | Production uses an endpoint differing from desired config. | Compare version/hash, actor, policy, and roll back if fitting. |
| **Resource drift** | IaC expects DB X, provider moved it or DB is missing. | Reconcile provider ID, state, and backups; never blindly recreate. |
| **Binding drift** | Catalog says service uses test DB while IAM/runtime points to prod DB. | Prioritize security investigation, isolate bad permissions, fix mapping. |
| **Dependency contract drift** | Payment API contract changed without checking consumers. | Contract tests, rollout gates, and version policies. |
| **Schema drift** | Actual DB schema differs from migration expectations. | Inspect migration history, data integrity, remediation plan. |
| **Ownership drift** | Service moved teams yet DB/secret policies were not updated. | Transfer workflow, IAM and billing reconciliation. |

### How to reconcile

~~~mermaid
flowchart LR
    DES["Desired: GitOps / release / config"]
    ENV["Environment + resource inventory"]
    OBS["Observed: runtime / cloud / DB / IAM"]
    COMP["Compare scoped IDs, versions, timestamps"]
    DEC{"Drift? Risk level?"}
    SAFE["Safe auto-reconcile / retry"]
    REVIEW["Review plan, approval, recovery"]
    REPORT["Update status, evidence, catalog"]
    DES --> COMP
    ENV --> COMP
    OBS --> COMP
    COMP --> DEC
    DEC -->|"No"| REPORT
    DEC -->|"Yes, safe and within policy"| SAFE --> REPORT
    DEC -->|"Yes, data/destructive permissions"| REVIEW --> REPORT
~~~

Do not auto-fix every discrepancy. A controller with admin permissions can cause data loss by replacing a database or deleting a shared resource. **Reconciliation must follow risk tiers, ownership, resource retention, and rollback/restore plans.**

## 28. Events, Snapshots, and History Reconciliation

An IDP typically ingests events from CI, GitOps, runtime, cloud, and policy engines. Events can be **duplicated, dropped, delayed, or out of order**. When updating the relationship graph:

1. **Stable IDs and generations/versions:** every deployment/resource binding has its own version.
2. **Event IDs and source revisions:** deduplicate repeated events.
3. **`observedAt` and `ingestedAt`:** distinguish when the source measured from when the IDP received it.
4. **Ordering policy:** prevent stale events from overwriting newer state in the same scope.
5. **Idempotent updates:** retries never create two deployment records or two resource bindings.
6. **Periodic reconciliation:** compare inventory with providers to catch dropped events.
7. **Tombstones/retention:** retain traces of deleted resources per policy without showing them as active.
8. **Source ownership:** define which source owns each field; never substitute “latest timestamp” for authority.

### Delayed event example

Deployment B became Ready at 09:05. An “A Ready” webhook from an old rollout arrives at 09:06. If the IDP uses **last event received wins**, the catalog reports version A even though runtime serves B. Compare deployment generation, source event version, and observed state, or query the source directly when unsure.

### “Unknown” is a valid state

If a cloud API is unreachable, do not mark the resource “deleted.” If traces show no upstream calls, do not delete the dependency. **Unknown/Stale** is far more valuable than a false green badge or a graph missing real edges.

## 29. Security and Authorization When Aggregating the Relationship Graph

Dependency information can expose topology, account IDs, internal networks, identity roles, data storage locations, or security control details. A catalog with broader permissions than underlying providers can become a leak vector.

### Rules to enforce

- **By actor and scope:** which services/environments can a user view? Can they view config/secret references or related incidents?
- **Least-privilege adapters:** integration accounts read only needed metadata.
- **Minimize sensitive values:** never store DB passwords, tokens, private keys, or raw customer data in the catalog.
- **Source authorization:** links to cloud/secret managers must still enforce source system permissions; viewing the catalog grants no extra access.
- **Tenant isolation:** cache keys and queries separate team, environment, tenant, and region.
- **Audit:** who viewed/updated bindings and who executed deploy/bind/unbind/delete actions.
- **Policy at enforcement points:** IAM, runtime, cloud, and deployment APIs; hiding a portal button creates no boundary.
- **Incident data:** restrict security incident details and audit evidence by authorization.

### Cross-environment access must be negatively tested

A testing workload **must be denied** when using its identity to access production DBs, prod topics, or prod secrets (unless under a governed exception). Run negative tests against canary/test-only targets to verify guardrails safely without touching real customer data.

## 30. Lifecycle Management: Deleting a Deployment Does Not Mean Deleting Dependencies

Proper linking enables safe decommissioning. When a preview hits TTL, its dedicated deployment, namespace, test database, DNS, and identity can be deleted; yet a shared broker must remain if other consumers exist.

### Reclamation flow

1. Verify service/environment ID, owner, lease, and deletion rights.
2. List deployment slots, resource bindings, consumer graph, and retention policies.
3. Stop ingress, background jobs, and new access where appropriate.
4. Preserve required test/incident evidence per separate data retention policies.
5. Remove bindings, revoke test identities/secret access, and delete dedicated resources in dependency order.
6. Never delete shared resources while consumers remain or authority is missing.
7. Query provider/runtime to verify deletion; handle pending and partial failures.
8. Update tombstones, catalog, audits, quotas, and costs based on verified resource inventory.

A resource marked `ownership=shared` or `retained` per policy is not an “orphan.” Conversely, a database still running without a valid environment/owner is drift requiring investigation.

### Handling races with new releases

If an environment is deleting when a new deployment request arrives, the backend needs **generation/fencing** to avoid reusing stale IDs or provisioning resources onto a terminating environment. Create a new incarnation only after reconciliation or under explicit rules.

## 31. Measuring Effectiveness: Release Confidence and Developer Experience

The product goal is not “we built a graph” or “the catalog shows a version number”; it is **helping developers release, diagnose, and change resources more safely**.

| Goal | Suggested metric | What to define |
| --- | --- | --- |
| **Version traceability** | Rate of deployments with complete source revision, artifact digest, config revision, and owner. | Segment by service/environment/target. |
| **Dependency coverage** | Rate of services/deployments with verified bindings to critical dependencies. | Do not count arbitrary edges. |
| **Mapping accuracy** | Rate of resource bindings matching real provider IDs and scopes on reconciliation. | Missing, stale, and false mappings all matter. |
| **Desired/observed convergence** | Time from deploy intent to verified state. | Separate active rollouts from abnormal drift. |
| **Cross-env isolation** | Count of verified IAM/network/data violations. | Never trade security to boost adoption. |
| **Release compatibility** | Rate of releases passing schema/API/message contract checks. | Measure unknown/skipped checks and policy exceptions too. |
| **Change failure rate** | Rate of changes causing failures requiring defined remediation. | Categorize change types rather than inferring from alert counts. |
| **Incident triage speed** | Time to identify offending version, dependency, and owner. | Measure real tasks, not just page views. |
| **Rollback confidence** | Rate of rollback/recovery drills meeting criteria. | App rollback differs from data recovery; track separately. |
| **Metadata freshness** | Rate of observations within freshness budget. | Per provider, not one TTL for everything. |
| **Environment cleanup correctness** | Rate of expired environments cleaned accurately without breaking shared data. | Resource inventory + provider verification. |
| **Developer experience** | Task success, time to find info, support requests. | Combine telemetry and interviews. |

### Example version completeness definition

If there are 200 active deployments and 184 records have valid **service ID, environment ID, observed artifact digest, config revision, and source timestamp**, version completeness is:

\[
\text{Version completeness}
=\frac{184}{200}\times100\%=92\%
\]

These numbers are purely illustrative. High coverage **does not prove versions are accurate** if data sources are stale, mappings duplicate, or runtime observation is wrong. Supplement with accuracy/reconciliation checks and scenario tests.

### Measure DX with real tasks

Give a developer the task: **“Identify which digest `orders-api` production region A is running, which database schema, which payment API contract, and who owns that resource; then assess whether rolling back to artifact A is safe.”** Measure accuracy, time, number of tools opened, and whether Unknown/partial states were visible.

## 32. Roadmap to Introduce the Capability into an IDP

You do not need a complete multi-cloud graph on day one. Roll out incrementally across outcome gates:

### Phase 1 — Identify a user journey

For example, “Find the running version in preprod/prod and the databases/queues needing verification before deploy.” Observe developers, SREs, and app owners to identify the fields that actually drive decisions.

### Phase 2 — Standardize identities and owners

Align on `serviceId`, `environmentId`, deployment ID, artifact digest, resource IDs, and owner team. Separate logical environments from clusters/namespaces. Designate authoritative sources per attribute.

### Phase 3 — Start with critical bindings

Pull deployment info from CI/CD/runtime; bind databases, queues, upstream services, and workload identities per environment. Provide properly scoped deep links; no need to auto-collect every dependency via telemetry yet.

### Phase 4 — Declare contracts and self-service

Offer versioned release/environment manifests with policies/quotas and dependency requirements. Add deploy APIs with async responses and Ready status backed by observed evidence.

### Phase 5 — Verify security and compatibility

Run schema/API/message contract tests, negative cross-environment access tests, source freshness checks, and partial-failure scenarios. Never let untrusted PR code run with provisioner privileges.

### Phase 6 — Expand via reconcilers and catalog UX

Track events, reconcile desired/observed states, resource drift, canaries/regions, rollback history, incident links, and lifecycle cleanup. Measure traceability, data accuracy, lead time, and DX before scaling to more providers/teams.

~~~mermaid
flowchart LR
    A["Identity + source-of-truth contracts"]
    B["Service / environment / artifact mapping"]
    C["Critical resource/dependency bindings"]
    D["Self-service deploy + compatibility gates"]
    E["Observed runtime + drift reconciliation"]
    F["Catalog UX + release history + metrics"]
    A --> B --> C --> D --> E --> F
    F -. "feedback / extend" .-> A
~~~

### Pilot acceptance criteria

- Developers can find both **desired and observed** versions of a service in at least two environments.
- Every test deployment has clear artifact digest, config revision, and owner.
- Links exist to critical databases/queues/upstreams with accurate provider IDs, scopes, and permissions.
- Incompatible schemas are detected or blocked per policy.
- Cross-environment test workloads cannot access production resources.
- When a rollout fails, UI never shows false Ready or erases release history.
- All aggregated data carries source, timestamp/freshness, and support channels.

## 33. Common Mistakes

| Anti-pattern | Why it is wrong | Proper design |
| --- | --- | --- |
| **One environment has exactly one version string.** | Cannot represent canaries, multi-region, or config revisions. | Service/environment/target/deployment/artifact relationships. |
| **Treating tag `v2.4.1` as an immutable digest.** | Tags can be repointed if policy allows. | Pin digests, store build provenance and observed artifacts. |
| **CI success equals deployment ready.** | Runtime may fail or not finish rolling out. | Distinguish accepted/applied/observed verified. |
| **Treating desired state as runtime state.** | GitOps may not have converged or drifted. | Display desired vs. observed and timestamps. |
| **Storing only DB names for dependencies.** | Name collisions across accounts/regions, hard to authorize/delete. | Provider ID, scope, owner, binding role. |
| **Auto-deleting shared resource when one service expires.** | Breaks other consumers. | Ownership/consumer graph and lifecycle policy. |
| **Treating telemetry graphs as 100% complete.** | Scheduled/rarely used dependencies are missed. | Combine declared, provisioned, and observed with provenance. |
| **Equating image rollback with DB rollback.** | Breaking migrations may have altered data. | Compatibility matrix and separate recovery plans. |
| **Checking API versions while ignoring message schemas.** | Queues hold old messages; async consumers differ. | Contract registry, versioned events, compatibility tests. |
| **Testing points to prod DB via misconfiguration.** | Real data risk and side effects. | Enforced IAM/network/data boundaries, negative tests. |
| **Catalog lets users manually edit current health/version.** | Competes with runtime as source of truth. | Read-only projection with provenance/deep links. |
| **Not recording config/secret refs on deploy.** | Cannot explain why the same artifact behaved differently. | Config revisions, secret metadata (no plaintext), audits. |
| **Polishing dashboards before identities.** | Links point to the wrong service/environment. | Stable IDs, source authority, and mapping validation first. |
| **Last event received wins.** | Late old events overwrite newer state. | Generations, source revisions, and reconciliation. |
| **Measuring only edge counts in the graph.** | Large graph may be wrong, stale, and unhelpful. | Critical coverage, accuracy, freshness, DX task success. |
| **Blaming the platform for every dependency bug.** | Blurs ownership and domain boundaries. | Clear resource/application/contract owners and support paths. |

## 34. Case Study: Releasing orders-api Across Three Environments

An enterprise has **six backend teams**. `orders-api` uses PostgreSQL, the `orders-events` queue, `payment-api`, and `inventory-api`. It runs in **testing**, **preproduction**, and **production**; production spans two regions. CI/CD builds image tag `v2.4.1` without recording digests in metadata. Teams store configs across multiple YAML files, while the service catalog just says “orders-api production = v2.4.1.”

Recent incidents:

- The build pipeline for tag `v2.4.1` was rerun after a dependency changed, producing a different artifact digest.
- Preprod GitOps declared B, yet runtime still ran A due to readiness failure.
- Production region A runs canary B at 10% traffic while region B stays 100% A.
- A migration bumped PostgreSQL schema to version 19; `orders-worker` A was incompatible with the breaking change.
- Preprod payment sandbox uses contract v2, while live production integrates v3.
- A shared queue was proposed for deletion when a test environment hit TTL despite active consumers.
- Fork PR code could run inside a CI job holding production deployment permissions.
- On-call could not tell which version was running during an error spike; users saw only a single version string.

### Requirements

1. **Modeling:** sketch relationships across service, environment class/instance, execution target, artifact, release, deployment, config, resources, and dependencies.
2. **Identity:** pick stable IDs for service/environment/deployment/resources and specify each ID's authoritative source.
3. **Artifact:** fix build/release pipelines to store source revision, build run, digest, and provenance; explain why tags are insufficient.
4. **Desired/observed:** represent preprod desiring B while runtime remains A; avoid false deploy-success reporting.
5. **Canary/multi-region:** model artifacts and traffic splits by target; explain why showing only “production v2.4.1” fails.
6. **Dependency bindings:** inventory DB, queue, `payment-api`, `inventory-api` with source, owner, scope, shared/dedicated, and permissions.
7. **DB migration:** build a compatibility matrix for `orders-api` A/B, `orders-worker` A/B, and schema 18/19; design expand-and-contract.
8. **External API:** verify v2 sandbox / v3 live and prevent preprod from calling live payments outside policy.
9. **Release gates:** propose checks for artifacts, schema/API/message contracts, IAM/network, config, and runtime.
10. **Rollback:** if canary B errors, can traffic drop back to A immediately? What conditions apply to DB migrations and in-flight messages?
11. **Security:** fix the fork PR CI workflow so untrusted code lacks privileged deploy tokens.
12. **Lifecycle:** when testing hits TTL, which resources may the controller delete, which only detach bindings, and why?
13. **Catalog:** sketch views for testing/preprod/prod with observed versions and source/timestamps.
14. **Metrics:** choose metrics for traceability, dependency mapping accuracy, compatibility coverage, convergence time, cross-env violations, and DX task success.

### A solution direction

Define **immutable release records keyed by artifact digest**, an environment registry for logical IDs, a per-target deployment view, and a scoped/owned resource binding registry. Preprod must show desired B / observed A; production must show stable A and canary B by region. Schema migrations must maintain compatibility while both A and B run; never treat image rollback as data recovery. Payment integrations bind per sandbox/live policy and separate workload identities. Shared queues cannot be deleted when one consumer stops. The catalog links to CI, runtime, migration, IAM, and monitoring sources rather than owning those states itself.

**There is no one topology for every organization**, yet a sound solution clarifies **identities, version semantics, dependency relationships, data sources, permissions, readiness criteria, and recovery paths**.

## 35. Practical Checklist

### Identity and versioning

- [ ] Distinguish environment class, instance, target, deployment, release, and artifact.
- [ ] Stable `serviceId`/`environmentId`/`deploymentId`/`resourceId`.
- [ ] Every release traces source revision, build run, and artifact digest.
- [ ] Desired vs. observed versions stored/displayed per target and timestamp.
- [ ] Config revisions and secret references linked without storing plaintext credentials.

### Dependencies and data

- [ ] Resource bindings specify role, owner, provider/account/region/tenant, scope, and lifecycle.
- [ ] Distinguish dedicated, shared, externally-managed, and retained resources.
- [ ] API/message contract versions and DB schema/migration versions tracked where applicable.
- [ ] Compatibility checks run before changes risking consumer breakage.
- [ ] Mechanisms exist to detect divergence among declared, provisioned, and observed dependencies.

### Safeguards and operations

- [ ] IAM/network/data environment boundaries enforced at backend/provider.
- [ ] Untrusted PR code has zero provisioning/admin credentials.
- [ ] Release gates, rollbacks, and data recovery have clear owners/conditions.
- [ ] Catalog shows sources, timestamps, freshness, and deep links.
- [ ] Duplicate/lost/out-of-order webhooks and reconciliation handled.
- [ ] Cleanup checks ownership graph, shared consumers, and retention before deleting.
- [ ] Runbooks, support owners, and metrics measuring real developer value are in place.

## 36. Takeaways

- **Environments are logical contexts, artifacts are build contents, deployments are target rollouts.** Never collapse them into “environment version.”
- **One service can run multiple versions in the same environment**, especially during canary, blue-green, or multi-region rollouts.
- **Use artifact digests and provenance** to pinpoint running code; tags and release names are merely supplemental without immutability policies.
- **Desired, applied, and observed are distinct states.** Confirm Ready only when actual outcomes pass contract verification.
- **Resource bindings need scope, owner, role, and lifecycle**, especially to separate dedicated from shared resources.
- **Dependencies carry multiple version dimensions**: API contracts, message schemas, database schemas, managed engines, config/secret refs; never infer compatibility from version strings alone.
- **Image rollback does not revert databases or emitted events.** Manage compatibility and data across overlapping releases.
- **The service catalog is a discovery and linking hub** to Git/CI, runtime, providers, policy engines, and monitoring; never build a competing source of state.
- **Security guardrails and negative tests** stop testing/preprod from reaching production data, queues, tokens, or live external services.
- **An IDP succeeds when developers are autonomous and make better decisions**, measured via traceability, dependency accuracy, convergence, reliability, change safety, and time to find answers.

**Self-review question:** When `orders-api` production is rolling out canary B in one region while another region runs A, both access a PostgreSQL database migrated to a new schema, and the production payment API has its own version, describe **the minimum entity IDs, artifact/config/schema/API versions, resource bindings, desired/observed states, policy checks, source links, and rollback constraints** the IDP must expose so developers know exactly what is running and can act safely.
