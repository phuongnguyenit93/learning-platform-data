# Dividing Responsibilities Between the IDP and CI/CD, IaC, and GitOps Systems

## 1. An Internal Developer Platform Cannot Replace Every Tool

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-serve services, provision resources, and deploy and operate applications along **golden paths**. An IDP typically integrates tools an organization already has: Git, CI/CD systems, Infrastructure as Code (IaC) tools, GitOps, cloud providers, Kubernetes, and identity management systems.

When responsibilities are poorly divided, a single service-creation request can flow through multiple places that all hold rights to mutate resources. The portal runs Terraform directly; the CI pipeline modifies the Deployment; GitOps overwrites it; another script alters labels. As a result, developers struggle to understand what is happening, and platform engineers struggle to identify the source of truth when investigating incidents.

Within the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** architecture, distinguish four responsibilities:

- **IDP:** provides the self-service experience, service catalog, templates, requester identity, guardrails, API, orchestration, and operation status from the developer's perspective.
- **CI/CD:** tests and packages software, manages artifacts, enforces release controls, and executes or triggers deployment steps.
- **IaC:** describes infrastructure as code, generates plans/diffs, applies infrastructure resource changes, and manages state and resource lifecycles within assigned scope.
- **GitOps:** uses declarative configuration managed in Git as the desired state, reconciles it against target systems, and reports sync/health/drift.

These four capabilities **collaborate**, though they do not have to be four separate physical systems. A CI runner may execute IaC, a CD pipeline may generate GitOps changes, and the IDP may call adapters to read progress. Exact boundaries must be defined by **who decides, who executes, who owns data, and what evidence proves the outcome**.

> Core point: **the IDP is responsible for the product promise to developers**; specialized systems are responsible for executing the work they manage best. Do not turn the IDP into a brand-new CI engine, IaC state engine, or GitOps reconciler when reliable systems already exist.

## 2. Comparing Duties by the Questions Each System Answers

Suppose the `payments` team wants to create `billing-api` on `staging` with a repository, pipeline, PostgreSQL, and Kubernetes Deployment.

| System | Question It Must Answer | Key Inputs | Outputs or Evidence |
| --- | --- | --- | --- |
| IDP | Who is permitted to create what, using which template, and has the self-service promise completed? | Caller, owner team, template/version, environment, resource profile | Operation ID, policy decision, execution steps, and resource links |
| CI | Does source code at this commit pass tests and package into a valid artifact? | Repository, commit SHA, build config | Build run ID, test reports, image digest |
| CD | Which artifact advances through release gates to which environment? | Approved artifact, release policy, deployment target | Release/deploy run ID, approvals, rollout results |
| IaC | What infrastructure resources are needed, what changes will be made, and how were they applied? | Module/version, variables, state backend | Plan, apply result, state reference, external IDs |
| GitOps | Does current target configuration match the selected Git revision? | Git revision, manifests, policy/controller config | `Synced`/`OutOfSync`, observed revision, health conditions |

Separating **CI** from **CD** clarifies that a passing build does not prove a successful deployment. Continuous Delivery typically keeps software releasable, whereas Continuous Deployment may deploy automatically when criteria pass; gate organization depends on the system.

### Logical Diagram

~~~mermaid
flowchart TD
    Dev["Developer / CLI / Portal"] --> API["IDP API: AuthN, AuthZ, policy"]
    CAT["Catalog + golden-path templates"] --> API
    API --> OP["Operation store / audit"]
    OP --> WF["IDP workflow orchestrator"]
    WF --> Git["Git repository / source"]
    Git --> CI["CI: test, build, artifact"]
    CI --> Registry["Artifact registry: digest"]
    WF --> IaC["IaC runner: plan / apply"]
    IaC --> Cloud["Cloud: database / network / IAM"]
    Registry --> CD["CD: release gate"]
    WF --> CD
    CD --> Desired["GitOps desired config in Git"]
    Desired --> GitOps["GitOps reconciler"]
    GitOps --> K8s["Kubernetes: actual state"]
    Cloud --> Observed["Observed resource conditions"]
    K8s --> Observed
    CI --> Feedback["Run IDs and outcomes"]
    IaC --> Feedback
    GitOps --> Feedback
    Observed --> Feedback
    Feedback --> WF
    WF --> OP
    OP --> API
~~~

This is **one reference approach**: CD updates Git desired state, and GitOps applies it. Another architecture might have CD deploy directly without using GitOps for the same resource. What matters is avoiding two mechanisms **simultaneously managing the same attribute** without agreeing on a source of truth.

## 3. IDP Boundaries: Developer Experience and Intent

### 3.1. Capabilities the IDP Should Own

**Service catalog** describes services, owners, systems/domains, repositories, documentation, dependencies, dashboards, and runbooks. The catalog helps users find and understand resources, yet does not replace runtime state or IaC state.

**Template/golden path registry** defines how approved service types or environments are created. A template needs an input schema, version, safe defaults, steps to execute, policies, and a **completion contract**.

**Identity and policy** authenticate callers and enforce permissions by team/service/environment, quotas, cost, and approvals. The API must never trust a user-supplied `ownerTeam` as proof of authorization.

**Self-service API** accepts structured actions from portal/CLI/automation, validates inputs, creates durable operations, and returns tracking IDs. Long-running actions must return acknowledgments rather than holding HTTP requests open across multi-step provisioning.

**Workflow/orchestrator** coordinates repository creation, CI triggers, IaC requests, GitOps config preparation, readiness waiting, and error/compensation handling. Workflows should use adapters rather than embedding every cloud SDK detail inside API handlers.

**Experience state and audit** retain the requester, template/policy version, step status, provider run IDs, resource bindings, final outcome, processing duration, and failure reasons.

### 3.2. The IDP Does Not Need to Reinvent Existing Tools

An IDP should not replace:

- CI build machines, test runners, caches, and artifact registries.
- CD-specific release pipelines and history.
- IaC provider dependency graphs, state locking, and plan/apply engines.
- GitOps Git-watching loops and long-term reconciliation.
- Runtime autoscalers, ingress routers, database engines, or dedicated logging systems.

The IDP can **invoke** CI/CD/IaC/GitOps via APIs, events, Git PRs, or adapters; it should store **reference IDs and evidence** to interpret progress, rather than copying all internal data from other tools into a central database.

### 3.3. The Completion Contract Belongs to the IDP

For instance, a "Create service skeleton" action may finish once a repository is created from the right template with CI config. A "Create usable staging environment" action may have to wait for the database to become available, Deployment Ready, and smoke tests to succeed.

This distinction cannot be inferred from a single build or apply command. **The IDP must publish the level of success promised to developers and verify it with appropriate signals.**

## 4. CI: Responsibility for Building, Testing, and Artifacts

**Continuous Integration (CI)** processes source code and returns reproducible check results per commit.

Typical steps:

1. Check out code at a commit SHA or PR reference.
2. Build and run unit/integration tests.
3. Run quality, dependency, or security gates per policy.
4. Package a container image or binary.
5. Publish the artifact to a registry and record an immutable digest.
6. Return run ID, test reports, artifact reference, and status.

A provider-independent pseudo-pipeline:

~~~yaml
# Design example, not standard syntax for every CI tool.
pipeline: billing-api-build
trigger:
  events: [pull_request, push]
steps:
  - checkout:
      revision: commit-sha
  - run: ./gradlew test
  - run: ./gradlew build
  - build_container:
      repository: registry.example.internal/payments/billing-api
  - push_artifact:
      immutable_digest: true
outputs:
  - build_run_id
  - test_report
  - commit_sha
  - image_digest
~~~

Artifacts produced by CI should have an **immutable identifier**, such as an image digest. A mutable tag like a dev version name or `latest` can be overwritten to point at another artifact and harm reproducibility. When the IDP requests a deployment, it should pass an artifact reference verified by CI.

### How Do the IDP and CI Communicate?

The IDP can take a user-selected commit, trigger a CI run, and wait for results by run ID. In a new-service golden path, the IDP might simply create the repository with CI config and stop there; **whether the first pipeline run is executed** must be stated in the completion contract.

When tests fail, CI owns test logs and domain-specific failures; the IDP owns **showing that the operation failed at the build step**, linking to the report, and guiding how the developer continues. There is no need to copy all CI logs into the catalog.

## 5. CD: Responsibility for Releasing and Deploying

**Continuous Delivery/Deployment (CD)** moves artifacts that have passed gates into target environments.

Depending on the organization, CD can:

- Verify artifact digests and test/security criteria.
- Enforce release policies, approvals, and change windows.
- Select target environments and deployment strategies.
- Deploy directly via APIs, or update Git desired config for GitOps to apply.
- Record release IDs, deployment runs, approvers, and rollout outcomes.
- Trigger smoke tests and rollback workflows under defined conditions.

### Two Common CD Integration Patterns

**Pattern A: CD deploys directly.** The CD runner calls Kubernetes API/Helm or cloud providers. Suitable when the organization makes pipelines the owner of deployments. Target permissions, audits, and drift must be controlled; never run another GitOps controller overwriting the same objects in parallel.

**Pattern B: CD updates desired state for GitOps.** CD writes the image digest/config to a repository via an approved PR or commit, and the GitOps controller applies it to the cluster. Suitable when Git is the source of desired state and long-term reconciliation is desired.

| Aspect | CD Direct Deploy | CD Updates Git for GitOps |
| --- | --- | --- |
| Who applies changes to cluster | CD runner | GitOps controller |
| Source of desired state | Specified pipeline/deploy config | Git revision |
| Required permissions | Runner has deploy rights at target | Runner has Git write rights; controller has apply rights |
| Evidence | Deployment run and runtime status | Git commit, sync revision, and runtime status |
| Post-deploy drift | Needs a separate mechanism to detect/fix | GitOps keeps reconciling per policy |
| Risks | Broad runner tokens, state outside Git | Sync lag, conflicts, slow merges/approvals |

The IDP selects the **standard path** for each golden path and records triggered actions. CI/CD retains authority over artifacts and release processes; the IDP aggregates results within the developer's operation.

## 6. IaC: Describing and Managing Infrastructure as Code

**Infrastructure as Code (IaC)** uses declarative or programmatic configuration to manage resources such as networks, databases, IAM, clusters, and cloud services. Terraform/OpenTofu is an example tool with modules, plans, applies, state, and providers.

### Core Responsibilities of IaC

- Define standard modules and versions for allowed resource profiles.
- Compute planned changes: create, update, replace, or destroy resources.
- Enforce plan reviews before risky operations.
- Apply changes via providers using authorized workload identities.
- Maintain state and resource addresses/external IDs for lifecycle management.
- Handle state locking, provider errors, and drift detection within assigned scope.

Example request from the IDP at the **logical** level:

~~~yaml
# Standardized input from IDP, containing no cloud credentials.
resourceRequest:
  logicalId: payments/billing-api/staging/postgres
  kind: ManagedPostgres
  ownerTeam: payments
  environment: staging
  profile: small
  moduleVersion: 4.2.0
~~~

The IaC adapter translates the request into inputs for an approved module:

~~~hcl
# HCL illustrating module usage.
module "billing_db" {
  source  = "registry.example.internal/platform/postgres"
  version = "4.2.0"

  name        = "billing-api-staging"
  owner_team  = "payments"
  environment = "staging"
  profile     = "small"
}
~~~

This is purely an educational example; real usage also includes provider configuration, state backends, permissions, networking, backups, and organizational policies.

### IaC Does Not Replace the IDP

IaC is not where you decide how forms render, which team may request resources, or whether other self-service steps have completed. Those belong to the IDP/policy layer. Conversely, the IDP should not rebuild IaC's dependency graph, resource addressing, and state locking.

### State Locking and Concurrency

Two operations modifying the same state or resource concurrently cause contention. Agree on:

1. How state is partitioned by account, environment, tenant, or resource group?
2. During plan/apply, who holds the lock and what is the timeout/lock-release mechanism?
3. Does the IDP operation wait, retry, or report a conflict?
4. How are production apply rights and data-resource destroy rights controlled?
5. Where do apply results store the run ID, state reference, and external resource IDs?
6. When an apply times out with unclear outcome, how are resources reconciled before retrying?

IaC state or plans may contain sensitive data depending on the resource/provider. **Never place raw state, passwords, tokens, or secrets in operation logs or the service catalog.**

### Successful Apply Does Not Guarantee a Ready Application

A successful IaC apply may only prove the provider processed the change according to that tool's semantics. A database may need time to become available; the application may still lack networking or secrets to connect. The IDP must define **verification conditions** to wait for beyond the apply result.

## 7. GitOps: Managing Desired State and Reconciliation Loops

**GitOps** uses a designated Git repository as the source of desired state for managed objects. A controller watches Git revisions and **reconciles** them against the actual state of the cluster or target system.

Capabilities:

- Pick up reviewed application configuration revisions.
- Render manifests/Helm/Kustomize along standard paths.
- Apply Kubernetes objects within the controller's owned scope.
- Track sync status, observed revisions, and health conditions.
- Detect drift or conflicts and converge resources toward desired state per policy.
- Keep operating after an IDP deployment operation has finished.

GitOps is often implemented with tools like Argo CD or Flux. The IDP does not need to duplicate the reconciliation loop inside an everlasting workflow.

Example simulated Deployment manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: payments-staging
  labels:
    app: billing-api
    owner-team: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      containers:
        - name: billing-api
          image: registry.example.internal/payments/billing-api:1.2.3
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 10
~~~

In real deployments, **pinning by image digest** identifies artifacts more reliably than tags that can be overwritten. Least-privilege permissions and secret management must also apply; manifests must never hold raw secret values directly.

### Do Not Equate GitOps Synced with a Healthy Application

| Signal | What Can Be Concluded | What Remains Uncertain |
| --- | --- | --- |
| Commit merged | Git desired config has a new revision | Whether the controller picked up the revision |
| GitOps saw revision | Reconciler registered the configuration | Whether resources were applied or Ready |
| `Synced` | Configuration applied/synced per tool semantics | Whether workload passed readiness checks |
| `Healthy`/`Ready` | Resource conditions are satisfied | Whether a full business transaction works properly |
| Smoke test passed | Tested usage path succeeded | Long-term quality still requires runtime SLOs |

The IDP must verify conditions fitting the golden path. If an action promises "an environment with a reachable URL", **a merged commit or `Synced` alone is insufficient**.

## 8. Dividing Responsibilities with an Ownership Matrix

For the **Create `billing-api` staging** action, one assignment matrix looks like this:

| Step | System Owning the Decision | Executing System | Evidence the IDP Should Persist |
| --- | --- | --- | --- |
| Choose template, owner, profile | IDP | Portal/CLI | Template ID/version, inputs |
| Authenticate caller | IDP and identity provider | API | Verified subject/team |
| Check quota/approval | IDP policy | API, workflow | Decision/version, approval |
| Create operation | IDP | Operation DB/outbox | Operation ID and status |
| Create repository skeleton | IDP selects template | Git adapter/provider | Repository ID, commit |
| Build/test code | CI policy/pipeline | CI runner | CI run ID, test report |
| Create artifact | CI | CI + registry | Immutable image digest |
| Provision database, network, base identity | IaC module/policy | IaC runner/provider | IaC run/state reference, resource IDs |
| Choose artifact/release path | CD release gate | CD | Release run, approved digest |
| Write desired deployment config | CD or workflow per ownership | Git automation/PR | Commit SHA, PR approval |
| Apply Kubernetes config | GitOps | GitOps/Kubernetes controller | Sync status, revision |
| Wait for Deployment Ready | IDP completion contract | Observer and controller | Conditions by revision |
| Smoke test | Golden path definition | CI/CD job or dedicated verifier | Test run/result |
| Publish catalog metadata | IDP/catalog owner | Catalog importer/API | Service entity ID, links |
| Finalize operation | IDP | Workflow | `SUCCEEDED` and outputs |
| Monitor subsequent drift | Resource spec owner | GitOps/IaC/controller | Drift and observed conditions |

A function may be **delegated for execution** while the **business decision** remains in the IDP. For example, IDP policy permits creating a small staging database; the IaC runner applies the matching module; the cloud provider retains final authority to reject due to real quota or IAM permissions.

## 9. End-to-End Flow: From Self-Service to a Running Application

Follow an operation creating `billing-api` from the `java-http-api` golden path in `staging`.

1. Developer selects template and environment in the portal, confirming owner team `payments`.
2. IDP API authenticates, checks catalog, policy, and quota; persists durable operation, returns `202` and operation ID.
3. Workflow uses the pinned template version to create a Git repository and CI config, saving repository ID and commit SHA.
4. CI builds/tests the commit per standard config, produces an image, and pushes its digest to the registry.
5. Workflow invokes IaC plan/apply for the PostgreSQL profile, recording IaC run ID, state reference, and database external ID.
6. CD selects the qualified image digest and opens/commits a GitOps desired manifest change via PR or commit.
7. GitOps controller detects the new revision and applies the Deployment, Service, and scoped resources.
8. Observer verifies database available, GitOps sync, Kubernetes rollout/readiness, and smoke tests.
9. IDP updates service catalog metadata, publishing repository, pipeline, database reference, staging URL, and runbook links.
10. Operation transitions to `SUCCEEDED` only when golden path mandatory conditions pass; controllers continue reconciling their owned resources afterward.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API / Workflow
    participant Git as Git
    participant CI as CI Pipeline
    participant IaC as IaC Runner
    participant Cloud as Cloud Provider
    participant CD as CD Pipeline
    participant Ops as GitOps Controller
    participant Cluster as Kubernetes
    participant Catalog as Service Catalog

    Dev->>IDP: Create billing-api staging
    IDP->>IDP: AuthN, AuthZ, template and policy
    IDP-->>Dev: 202 Accepted + operationId
    IDP->>Git: Create repository from template
    Git-->>IDP: Repository ID + commit SHA
    IDP->>CI: Build and test commit
    CI-->>IDP: CI run + image digest
    IDP->>IaC: Plan/apply PostgreSQL module
    IaC->>Cloud: Ensure infrastructure
    Cloud-->>IaC: Resource references + phase
    IaC-->>IDP: IaC run + external ID
    IDP->>CD: Release approved artifact
    CD->>Git: Update desired deployment config
    Git-->>Ops: New Git revision
    Ops->>Cluster: Reconcile Kubernetes resources
    Cluster-->>Ops: Observed state + conditions
    Ops-->>IDP: Sync revision + health
    IDP->>IDP: Verify readiness and smoke test
    IDP->>Catalog: Register service metadata
    IDP-->>Dev: SUCCEEDED + verified outputs
    Note over Ops,Cluster: Controller continues reconciling after operation finishes
~~~

This diagram is a **reference architecture** where CD writes Git and GitOps applies resources. If an organization chooses direct CD deployment, the diagram and ownership contracts must be adjusted accordingly.

### Mid-Flight Status Example

~~~json
{
  "operationId": "op-2194",
  "action": "service.create",
  "target": "payments/billing-api",
  "status": "WAITING_EXTERNAL",
  "currentStep": "verify-workload-ready",
  "links": {
    "repositoryRef": "repo-491",
    "ciRunId": "ci-782",
    "iacRunId": "iac-506",
    "databaseRef": "db-274",
    "gitDesiredRevision": "commit-8ab3"
  },
  "conditions": [
    {"type": "BuildPassed", "status": "True"},
    {"type": "InfrastructureProvisioned", "status": "True"},
    {"type": "GitOpsSynced", "status": "True"},
    {"type": "WorkloadReady", "status": "False", "reason": "ReadinessProbeFailed"}
  ]
}
~~~

This example **cannot transition to `SUCCEEDED` yet** if the golden path requires WorkloadReady. Keep the operation waiting or transition to `FAILED`/`NEEDS_ATTENTION` per timeouts and error types; the UI should provide investigation links.

## 10. Integration Contracts Between the IDP and Specialized Systems

Responsibility boundaries must be paired with **versioned API/event contracts**. Integrations must not rely on directly reading internal database tables of CI/CD/IaC/GitOps tools.

### 10.1. Adapter Input

~~~yaml
# Logical request from IDP to IaC adapter.
operationId: op-2194
stepId: provision-postgres
logicalResourceId: payments/billing-api/staging/postgres
module:
  id: managed-postgres
  version: 4.2.0
parameters:
  ownerTeam: payments
  environment: staging
  profile: small
~~~

The adapter receives **policy-evaluated intent and profile**, translating them into tool-specific variables and commands. Credentials are managed via runner/service identities, never passed from the portal as payload fields.

### 10.2. Output from Target System

~~~json
{
  "operationId": "op-2194",
  "stepId": "provision-postgres",
  "provider": "iac-runner",
  "providerRunId": "iac-506",
  "phase": "APPLYING",
  "logicalResourceId": "payments/billing-api/staging/postgres",
  "externalResourceId": "db-274",
  "observedAt": "2026-12-01T09:55:00Z"
}
~~~

These fields are **contract examples**, not Terraform/OpenTofu APIs. If the provider has not yet determined an external ID, status must show pending/unknown—avoid fabricating placeholder data to mark success.

### 10.3. Identifiers That Must Link Together

| Identifier | Primary Owner | Role |
| --- | --- | --- |
| Service ID, owner team | Catalog/IDP | Discovery and authorization |
| Operation ID, step ID | IDP | History of a single request |
| Repository ID, commit SHA | Git | Source and configuration |
| CI run ID, image digest | CI/registry | Tested artifact |
| CD release/deployment run | CD | Release history |
| IaC run ID, state ref, external resource ID | IaC/provider | Real infrastructure resources |
| Desired Git revision | Git | Target GitOps configuration |
| Observed revision/Ready conditions | GitOps/Kubernetes | Applied state and current health |
| Correlation/trace ID | IDP and integrated systems | Cross-system tracing |

### 10.4. Receiving Results via Callback, Event, or Polling

- **Callback/webhook:** fast updates, but require source authentication, replay protection, and correlation/run ID validation.
- **Event bus:** supports multiple consumers; must tolerate duplicate messages, late arrivals, and schema evolution.
- **Polling:** useful when providers only expose read APIs; needs backoff, timeouts, and load limits.
- **Push via Git PR:** good for review/reconciliation, though approval status, merge conflicts, and wait times must be handled.

A late-arriving "build completed" webhook must not overwrite the status of an operation already deploying a newer version. Compare **operation ID, run ID, and commit/digest/revision**.

## 11. Source of Truth: Who Owns Which Data?

One of the most important decisions is **the authoritative source for each state type**:

| Data | Typical Authoritative Source | Projection in IDP |
| --- | --- | --- |
| Service owner, system, repository | Designated catalog metadata source | Searchable entity/links |
| User/team membership | Identity provider/directory | Verified caller context |
| Templates and versions | Template registry or standard Git source | Operation template snapshot |
| Source code | Git repository | Repository URL/commit |
| Test/build results | CI | CI run status/report URL |
| Image bytes and digest | Artifact registry | Gate-approved artifact reference |
| IaC config and module versions | Versioned IaC configuration | Logical resource specification |
| IaC state | Protected state backend | Run/state reference, external resource binding |
| GitOps desired manifest | Designated Git repository | Desired revision |
| Kubernetes actual state | Kubernetes API/observability | Observed conditions with timestamps |
| Self-service request history | IDP operation store | Operations, steps, decisions, outputs |
| Runtime availability | Observability/runtime telemetry | Permission-filtered links/summaries |

**The catalog is not an authoritative replica of every source of truth.** If catalog sync lags after IaC creates a database, the IDP can surface the resource output from the operation while noting metadata sync is pending. Never re-run IaC just because the catalog has not displayed the resource yet.

### Avoiding Multiple Writers Modifying One Attribute

**Example A:** CI/CD deploys an image directly to Kubernetes while GitOps sets the image from Git. GitOps may overwrite the freshly deployed version. Solution: have CD update the Git desired revision and let GitOps apply it, or move ownership entirely to the pipeline.

**Example B:** IaC and GitOps both manage namespace labels/RBAC. The two tools may apply conflicting values. Solution: assign one owner per namespace or define strict field-level ownership rules.

**Example C:** Portal directly patches replicas on a cluster even though GitOps treats replicas in Git as authoritative. The controller will revert it. Solution: self-service actions update desired state in the authoritative source, await reconciliation, and report results.

## 12. Identity, Policy, and Secrets Across Layers

A developer permitted to request a staging database must not receive a cloud admin token. Separate principals:

| Principal | Reasonable Permission Scope |
| --- | --- |
| Developer | Request actions and read resources/operations within permitted teams |
| IDP API | Verify auth and policy, persist operations, read catalog |
| Workflow service | Trigger runs and read results scoped to operations |
| CI runner | Read source, build/test, push artifacts to assigned registry |
| CD runner | Manage release gates, update GitOps config or designated targets |
| IaC runner | Plan/apply specific workspaces/accounts/profiles |
| GitOps controller | Reconcile clusters/namespaces/resources within scope |
| Application workload | Least-privilege access to business databases/secrets |

**Policy spans multiple points:** IDP enforces team/ownership/quotas/approvals; CI/CD enforces quality/release gates; IaC enforces module/plan/provider IAM; GitOps/Kubernetes enforces RBAC/admission/network policies. Critical limits must be enforced at **the actual resource-mutation path**, because callers might bypass the portal.

Prefer short-lived workload identities/federated credentials. Never store cloud keys, kubeconfigs, passwords, or raw Terraform state in operation records, the catalog, or logs. If the IDP needs to return connection info, provide a **secret reference** that the application uses with appropriate runtime permissions.

### Where Are Approvals Evaluated?

The IDP may decide production actions need approval; CD may store release approvals; IaC may require approval for risky plans. Select **the authoritative source for each decision** and propagate references for cross-step auditing. Never accept a caller-supplied `"approved=true"` string as proof.

If a workflow waits for hours, **team membership, quota, policy, and approval validity** may have changed. Recheck before sensitive steps.

## 13. Failure Handling: One Green Component Does Not Mean End-to-End Green

| Failure Scenario | Primary Detection Point | What Should the IDP Do? |
| --- | --- | --- |
| CI unit tests fail | CI pipeline | Report build step failed, link test report |
| Registry cannot push/pull image | CI/CD and registry | Bounded retry, retain run ID and error |
| IaC plan deletes data-bearing DB | IaC plan + policy | Block apply or require proper approval |
| IaC state locked | IaC backend | Wait/record error with reason; do not break locks arbitrarily |
| Cloud DB create times out | IaC/provider | Look up resource by logical/external ID before retrying |
| GitOps misses new revision | GitOps | Wait with deadline, inspect source/branch/access |
| GitOps `Synced` but pods CrashLoop | Kubernetes/GitOps health | Do not report Ready if completion contract requires it |
| Catalog not yet synced | Catalog/importer | Retry metadata separately; do not duplicate resources |
| Duplicate CI/CD webhook | IDP event consumer | Deduplicate by run/operation/revision |
| IDP worker restarts | Operation store | Resume from checkpoint and observed state |
| GitOps continually reconciles field changed by IaC | Ownership authority | Block conflicting write path, unify source of truth |

### Idempotency and Retries

Protect at **three layers**: API request (idempotency key + payload hash), workflow step (checkpoints/leases), and provider ensure (logical ID/external ID). Queues can often deliver messages multiple times. **Never assume exactly-once effects** merely from using a queue or outbox.

If cloud times out after a create call, the worker does not know whether the resource was created. Sending another create can produce duplicates. Observe via external references, tags/owner/logical ID, and use provider idempotency tokens where supported.

**Retry budgets** should be partitioned: the IDP should not infinitely retry the whole workflow while CI/IaC/GitOps also retry internally. Backoff, rate limits, and permanent/transient error classification prevent retry storms.

### Partial Failures and Safe Cleanup

Suppose the repository and database exist, yet Deployment fails to become Ready. A `FAILED` operation does not mean all resources rolled back. The IDP must store **partial outputs**, owner info, and cleanup policies. Resources may be kept for debugging or safe parts compensated. **Databases holding data must never be auto-deleted** merely because a rollout step failed.

## 14. Operations and Measuring Developer Experience Across Tools

| Observation Angle | Metrics | Data Source |
| --- | --- | --- |
| IDP API | Acceptance latency, request failures/denials | API |
| Golden path | Submit-to-ready p95, operation success, stuck steps | IDP operation store |
| CI | Queue time, build/test success, artifact availability | CI/registry |
| CD | Release duration, approval wait, deployment outcomes | CD |
| IaC | Plan/apply duration, lock contention, provider errors | IaC runner |
| GitOps | Sync lag, drift age, observed revision, degraded status | GitOps/controller |
| Runtime | Availability, error rate, request latency | Kubernetes/monitoring |
| Developer experience | Time to first deploy, support tickets, action abandonment | IDP/support feedback |
| Resource lifecycle | Orphan resources, cleanup lag, quota utilization | Cloud inventory/IDP bindings |

A self-service API returning `202` in a few hundred milliseconds does not mean developers get environments fast. **Submit-to-ready** must measure from request acceptance until promised completion conditions are met. Likewise, green CI does not prove deployment succeeded, and GitOps `Synced` does not prove healthy business transactions.

### Operational Dashboards Should Link

- Operation ID, caller/team, template version, policy/approval decisions.
- Repository/commit, CI run, and image digest.
- IaC plan/apply run, state reference, and permission-scoped external resource IDs.
- CD release and Git desired revision.
- GitOps sync, observed revision, Kubernetes conditions, and smoke-test results.
- Error reason, retryability, runbook, and resources still remaining after failure.

Each source keeps its own detailed logs; the IDP shows summaries and links by **correlation ID**, while enforcing read authorization.

## 15. Architectural Options by Scale

### Early Stage

An IDP may only need a portal, service catalog, one API with an operation store, one workflow worker, a few standard templates, and adapters for CI/CD/IaC/GitOps. Worth investing in early: **action contracts, identity/policy, trace IDs, deduplication, and completion conditions**.

No need to build a new CI runner, IaC state engine, or GitOps reconciler if the organization already has reliable systems.

### Scaling Across Teams and Environments

Additional needs emerge:

1. **Adapter contracts/versioning:** swap underlying providers while keeping API/UX stable.
2. **Tenant isolation:** resource scopes, quotas, account/cluster boundaries, and workload identities.
3. **Policy-as-code:** ensure consistent rules across API, workflows, and actual resource mutation points.
4. **Workflow resilience:** outbox, queues, checkpoints, compensation, and partial-failure states.
5. **Source-of-truth mapping:** prevent IaC/GitOps/CD from modifying the same fields.
6. **Cross-system observability:** correlation, step latency, drift, and business outcomes.
7. **Product metrics:** ticket counts, golden-path adoption, time-to-first-deploy, and developer satisfaction.

Cleanly bounded architecture allows the platform team to replace a CI provider, IaC runner, or GitOps target with minimal disruption to developers.

## 16. Common Architectural Pitfalls

1. **Portal executing commands directly with admin rights:** hard to audit, hard to recover, overly broad privileges. Needs a durable API/workflow and dedicated adapters.
2. **CI pipelines holding all owner/quota info:** scattered policies, inconsistent per repo. Needs authoritative policy/catalog sources.
3. **Using IaC state as developer operation history:** lacks actors, approvals, Git/CI/CD progress, and UX messaging. Needs a separate operation store.
4. **Having CD apply directly alongside GitOps:** prone to overwriting each other. Needs clear desired-state boundaries.
5. **Treating GitOps `Synced` as workload Ready:** ignores health and smoke tests. Needs proper completion contracts.
6. **Checking only catalog presence to decide whether to create:** catalog can lag. Needs logical IDs and binding/provider lookups.
7. **Using one service account for every step:** huge blast radius. Needs least privilege per runner/controller.
8. **Stacking all retries in the IDP:** multiple layers retrying cause request storms. Needs layered retry budgets.
9. **Not pinning image/module/template versions:** hard to reproduce an operation when configs change. Must save versions/digests/commits.
10. **Measuring green pipelines instead of user experience:** ignores whether developers can actually use provisioned resources. Measure submit-to-ready and real feedback.

## 17. Practical Exercise: Golden Path for Preview Environments

**Context:** An organization has Git repositories, a CI/CD system, Terraform/OpenTofu, Kubernetes, and GitOps. The IDP must provide a **Create pull request preview environment** action. The environment includes a namespace, temporary database, container image from the PR commit, DNS/TLS, and URL. Each team may run at most **three** active previews, and each preview expires automatically after **72 hours**.

### Tasks

1. Build a responsibility matrix: what inputs IDP, CI, CD, IaC, and GitOps receive, what they change, and what evidence they return.
2. Design the request schema and how team/PR permissions are verified from trusted sources.
3. Define an **atomic quota reservation** mechanism when two requests compete for the last slot.
4. Diagram the flow **CI build → IaC provisions database → CD updates Git config → GitOps sync → readiness/smoke test → IDP publishes URL**.
5. Choose sources of truth for image digest, DB external ID, desired revision, runtime health, and operation history.
6. Handle CI test failures, IaC timeouts after create, GitOps out-of-sync, and catalog sync lag.
7. Design TTL-based cleanup **independent of the portal staying open**, protecting data and avoiding orphan resources.
8. Propose experience metrics: submit-to-ready, completion rate, ticket counts, convergence/cleanup lag.

### Solution Hints

- **IDP:** verify caller, owner, policy/quota; persist operation/outbox; orchestrate and surface clear status.
- **CI:** build/test exact commit, push image with digest and test report.
- **IaC:** plan/apply database/network profile using approved modules, record state/resource bindings.
- **CD:** promote permitted digest into Git desired config via review workflow.
- **GitOps:** reconcile namespace/deployment/service by revision, report status and health.
- **IDP verifier:** wait for DNS/TLS/DB/Deployment Ready and smoke test before `SUCCEEDED`.
- **Cleanup:** dedicated scheduler/controller or workflow handles TTL, confirms deletion per owner/retention before releasing quota; record incomplete states if cleanup fails.
- **Observability:** operation ID links CI runs, IaC runs, Git commits, GitOps revisions, and resource conditions.

Check whether the team accidentally lets **CI/CD and GitOps both edit Deployment** or **IDP and IaC keep separate sources of truth for the database**. If so, fix ownership boundaries before implementation.

## 18. Architecture Review Checklist

- Does the **IDP** have clear self-service contracts, permissions, catalog, templates, and operations?
- Does **CI** own build/test and return immutable artifact references?
- Does **CD** own release gates and have a designated deployment path?
- Does **IaC** own modules/plan/apply/state with state locking and proper permissions?
- Does **GitOps** own desired Git config and reconciliation within its scope?
- Is **ownership** of every resource/field clearly documented across IaC, CD, and GitOps?
- Are **IDs** across operation, commit, image digest, IaC run, Git revision, and external resources linked?
- Are **policies** enforced at real resource mutation points, not just in the UI?
- Does **verification** distinguish accepted, applied, synced, ready, and smoke tests?
- Can **retries** and timeouts handle cases where the provider created a resource but returned an unclear response?
- Does **partial failure** retain resource bindings and perform cleanup matching data policies?
- Does **DevEx** measure submit-to-ready, ticket counts, and user feedback beyond tool uptime?

## 19. Conclusion

Within **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is the **internal product unifying the self-service experience**: capturing intent, verifying permissions, enforcing policy, selecting templates, orchestrating workflows, showing progress, and verifying outcomes. **CI/CD** tests, packages, and releases software; **IaC** manages infrastructure configuration and resource lifecycles; **GitOps** applies and reconciles desired state for the resources it owns.

A reference golden path can follow: **IDP accepts request → CI produces tested artifact → IaC provisions infrastructure → CD updates Git desired config → GitOps reconciles → IDP verifies readiness and publishes outcomes**. When each step has a clear source of truth, ownership, and evidence, developers enjoy a simple experience while the platform team can swap tools, recover from failures, and operate the system safely.
