# Automating Infrastructure and Application Delivery via Terraform and GitOps

> **Chapter:** Capstone Projects  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — building and operating applications on Alibaba Cloud, from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration, emphasizing secure, scalable, observable, and cost-controlled infrastructure.  
> **Topic:** Build an auditable pipeline: **Terraform creates/manages Alibaba Cloud infrastructure**, **CI builds and tests the Java application**, **ACR stores immutable images**, and **GitOps/Argo CD reconciles desired Kubernetes state onto ACK**. The project can run in a paid sandbox or offline simulation if no cloud account is available. All IDs, endpoints, Git URLs, and thresholds are examples; never run commands creating or deleting production resources.

A team can deploy `orders-api` onto Kubernetes by pasting `kubectl set image` into a terminal. That feels fast during experimentation, yet with three environments and multiple engineers, vital questions become hard to answer: Who created the VPC/ACK cluster? Why does the running container differ from Git? Which image served customers at 10:15? How do we revert without breaking database changes? Who is permitted to edit Security Groups or delete resources? Where are NAT/ALB/EIP bills coming from?

This capstone solves those problems by **separating ownership of two lifecycles**:

- **Infrastructure lifecycle:** Terraform plans, provisions, updates, and checks drift for VPC/vSwitches, Security Groups, ACK/node pools, ACR, and supporting services.
- **Application delivery lifecycle:** CI tests/builds images and proposes changes to the **GitOps repository**; Argo CD / ACK One GitOps reads Git, compares **desired state ↔ live state**, and reconciles Deployments/Services/ConfigMaps/Ingresses per policy.

**Completion requires more than HTTP 200.** A passing submission needs source repos, reviewable configurations, an approved Terraform plan, digest-pinned images, a GitOps `Application` in `Synced + Healthy` state, rollback/drift-detection evidence, least-privilege permissions, monitoring, and cost/cleanup tracking.

## 1. Objectives, Deliverables, and Prerequisites

### 1.1. What Learners Can Do After the Project

1. Design a **minimal landing zone** for Java apps on Alibaba Cloud, separating mandatory from optional resources.
2. Structure Terraform modules, environments, remote state/locking, provider versions, temporary RAM credentials, and plan/apply approvals.
3. Provision VPC, vSwitch, Security Group, and ACK managed cluster/node pool via Terraform while checking CIDRs, quotas, and billing.
4. Build a Spring Boot image with a Dockerfile, run tests, scan, and push to Alibaba Cloud Container Registry (ACR).
5. Author GitOps Kubernetes manifests using **Kustomize or Helm**, pin images by immutable tag/digest, and configure probes, resources, rollout strategies, and namespaces.
6. Connect the repository to **self-managed Argo CD** or **ACK One GitOps**, configuring Applications and per-environment sync policies.
7. Promote dev → staging → production via PRs/approvals, measure SLOs, revert Git commits, and resolve `OutOfSync` states.
8. Protect secrets/IAM/cluster RBAC with auditing, backups/state recovery, and controls over destructive changes.
9. Triage build errors, image pulls, routing, readiness, Argo CD sync issues, Terraform drift/locks, and app data issues.
10. Write an acceptance report, estimate trial costs, and clean up without touching shared resources.

### 1.2. Illustrative Problem

Deploy `orders-demo` in Spring Boot (Java 21 chosen for the lab), exposing:

| Endpoint | Function | Criterion |
| --- | --- | --- |
| `GET /actuator/health/liveness` | Proves JVM/process is alive | Should not depend unnecessarily on RDS to avoid pointless restarts |
| `GET /actuator/health/readiness` | Proves readiness for traffic | Checks genuinely critical dependencies |
| `GET /api/v1/orders/demo` | Returns synthetic data without customer info | JSON includes `release`/`build_id` for verification |
| `GET /actuator/prometheus` (if enabled) | Exposes JVM/app metrics | Exposed only internally under valid RBAC/network rules |

Baseline release is `v1`, followed by `v2` with a small JSON change. Learners intentionally craft `v3-bad` failing readiness or returning 5xx in the lab to prove rollback works—**never push intentional defects into production**.

**Baseline data:** the core lab requires a **stateless** app. RDS and OSS are extensions simulating real data connections; adding RDS requires migration/backup/PITR design before testing rollbacks. Never use real accounts, invoices, AccessKeys, or user data.

### 1.3. Deliverables Checklist

| Deliverable | Specific Contents | Verified By |
| --- | --- | --- |
| Architecture Decision Record | Rationale for ACK, ACR, Terraform, GitOps; risk/cost limits | Reviewed ADR in Git |
| Infrastructure repo | Terraform modules, dev/staging/prod envs, secret-free backend configs | `terraform fmt -check`, `validate`, `plan` |
| State store | Private OSS bucket, Tablestore lock, recovery steps | State locking/permissions/versioning tested in sandbox |
| CI pipeline | Unit tests, SBOM/scans, build/push image, provenance/digest | Job logs, image digest |
| GitOps repo | Base/overlays, Application YAML, promotion commits | PRs, sync commits/revisions |
| ACK application | Deployment/Service, probes, resources, ReplicaSet rollouts | `kubectl rollout status` and business smoke tests |
| Policy/security | RAM roles, K8s RBAC, KMS secrets model, branch protection | Role/policy review; zero plaintext secrets |
| Observability | Metrics, logs, traces, alert thresholds, release markers | SLS/ARMS/CloudMonitor dashboard or lab proof |
| Failure tests | `ImagePullBackOff`, bad image, drift, failed rollout, rollback | Incident notes and recovery |
| Cost + cleanup | Estimates/usage, tags, retain/delete resource list | Resource inventory + review report |

## 2. Target Architecture and Terraform–GitOps Boundaries

### 2.1. End-to-End Diagram

~~~mermaid
flowchart TB
    DEV["Developer commit/PR"] --> SR["App source Git"]
    SR --> CI["CI: test, scan, build"]
    CI --> ACR["Alibaba Cloud ACR: immutable image + digest"]
    CI --> PR["Promotion PR (image digest/manifest)"]
    PR --> GR["GitOps repository: desired state"]
    GR --> ARGO["Argo CD / ACK One GitOps reconciler"]
    ARGO --> ACK["ACK cluster: Namespace/Deployment/Service"]
    ACR --> ACK
    USER["Test user / ALB"] --> ACK

    IAC["Terraform IaC repository"] --> REVIEW["Plan review + approval"]
    REVIEW --> TF["Terraform runner with RAM role"]
    TF --> VPC["VPC / vSwitch / SG / NAT"]
    TF --> CLOUD["ACK + node pool + ACR / optional RDS, OSS"]
    VPC --> ACK
    CLOUD --> ACK

    TF -. "State" .-> OSSSTATE["Private OSS bucket: Terraform state"]
    TF -. "Lock" .-> OTS["Tablestore: LockID"]
    ACK --> OBS["CloudMonitor / SLS / ARMS"]
    ARGO --> OBS
~~~

**Components shown in the diagram are neither automatically free nor created in a single Terraform apply.** ACK managed control planes/node pools, NAT, ALB, ACR Enterprise, EIP/egress, OSS, and Tablestore each carry separate pricing. In a small lab, provision only minimal resources after checking regional rates.

### 2.2. Every Object Should Have One Primary Owner

| Object | Recommended Source of Truth | Who Executes Changes | Rule |
| --- | --- | --- | --- |
| VPC/vSwitch/routes, Security Groups | Terraform IaC repo/state | Terraform runner, post-PR | Never rely on console edits as durable changes |
| ACK cluster/node pools, cloud RAM roles | Terraform | Platform/infra pipeline | Protect critical resources from accidental destroy |
| ACR registry/repository metadata | Terraform or governed setup | Platform owner | CI pushes images only; cannot widen ACLs |
| Kubernetes Namespace/Deployment/Service/Ingress | GitOps repository | Argo CD | Do not let Terraform and GitOps manage the same K8s objects |
| Workload image | ACR stores image; GitOps pins digest | CI builds, PR approves, Argo syncs | Never use `latest` where traceability matters |
| Application secrets | KMS/secret manager + approved controller | Security/platform | Never store plaintext in Terraform state or Git |
| Kubernetes RBAC, NetworkPolicy | GitOps or a governed platform layer | Platform security | Clear single owner so controllers do not overwrite each other |
| Terraform state | OSS remote backend + Tablestore lock | Terraform backend | Never treat as a hand-editable config file |

**Change boundary:** once Terraform provisions ACK and yields cluster access, it **does not manage individual Deployments by default**. When Argo CD reconciles a Deployment, Terraform must not simultaneously apply `kubernetes_deployment` on it, or the two controllers will fight.

### 2.3. GitOps and CI/CD Are Not Synonyms

- **CI** builds verifiable artifacts: unit tests, builds, scans, image pushes, and digests. CI should not need `cluster-admin` just to run tests.
- **GitOps CD** updates desired state in Git while an in-cluster/fleet controller reconciles; Git commits, PRs, and Argo events form the audit trail.
- **Terraform** updates cloud infrastructure via plan/apply and state; do not treat an Argo `Application` as a substitute for managing VPCs/RDS.
- **App rollback** can revert Git desired state and let Argo sync. **Infrastructure or data migration rollback** requires its own plan, state, and backups—never assume `git revert` undoes everything.

## 3. Scope, Cost, and Pre-Lab Safety Requirements

### 3.1. Deployment Tiers

| Mode | Scope | Evaluable Outcomes |
| --- | --- | --- |
| **Offline simulation** | Author Terraform/manifests, run fmt/validate/plan where eligible, design review | Architecture, code quality, test logic; **cannot** claim live deployment |
| **Minimal sandbox** | VPC/vSwitch, one small ACK managed cluster + node pool, suitable ACR | Real deploy/rollback, health checks, billing tracking |
| **Production-like extension** | Multi-AZ, private ingress, KMS, RDS/OSS, GitOps fleet, SLO dashboards | Resilience, separation of duties, RPO/RTO, cost review |

The lab requires an Alibaba Cloud account with billing enabled, a RAM role allowed to create resources, cluster/ECS/EIP quotas, non-overlapping VPC CIDRs, and a region supporting ACK and your chosen GitOps tool. **Learners do not need to expose Argo CD or the Kubernetes API publicly**; prefer private endpoints, VPN/bastions, and time-bound permissions.

### 3.2. Prerequisite Checklist

- Provider-compatible Terraform CLI, Git, Docker/BuildKit or CI builder, `kubectl`, and Kustomize/Helm/Argo CD CLI as selected.
- Dedicated sandbox account or resource group, budgets/cost alerts, and tags (`application`, `environment`, `owner_team`, `managed_by`, `lab_expires_at`).
- Region/zone and instance-type quotas available; VPC/vSwitch CIDRs distinct from Pod/Service CIDRs.
- Service-linked RAM roles permitted for ACK/ACR, least-privilege RAM operator roles, and zero root account use in CI.
- Choose **one** GitOps mode: self-managed Argo CD on ACK for a single-cluster lab, or **ACK One Fleet GitOps** where Fleet/clusters/permissions/billing fit.
- ACR namespace/repository with tagging, vulnerability scanning, and image retention policies.
- Private network/NAT reachability to Git repos, container registries, and required endpoints.
- Secure Kubernetes API access; store kubeconfig on authorized machines only, never committed to Git.
- Designated personnel authorized to stop/clean up lab resources without touching shared infrastructure.

### 3.3. Resources That Incur Costs Even Without Traffic

| Resource | Potential Cost Drivers | Control |
| --- | --- | --- |
| ACK managed cluster | Control-plane/cluster management by edition, ECS worker nodes, disks | Bound lab duration and verify billing |
| NAT Gateway/EIP | NAT instance/CU, EIPs, bandwidth/outbound Internet | Do not create NAT by default if unneeded; inspect plan |
| ALB/SLB | Instance and capacity/traffic charges | Create public Ingress only for E2E tests |
| ACR | Edition fee plus storage/requests/egress | Pick appropriate edition and clean up |
| OSS Terraform state | Object storage/requests and versioning | Dedicated bucket with tailored retention/backups |
| Tablestore state lock | Instance/table/request/storage | Check pricing/edition; never delete active locks |
| ACK One GitOps | Managed GitOps provisions billable ECI/SLB and related resources | Verify before enabling; tear down post-lab if authorized |
| SLS/ARMS/CloudMonitor | Log ingestion, retention, observability | Cap retention/volume and remove test resources |
| Optional RDS/OSS | Instance/storage/backups/requests | Omit unless needed and budgeted |

Per **ACK One GitOps** documentation (June 2026), enabling GitOps on a Fleet may provision billable resources such as **ECI** and **SLB**; never interpret "managed Argo CD" as entirely free.

## 4. Repositories and Branches: Separating App Source, IaC, and GitOps

### 4.1. Reference Structure

~~~text
capstone/
  app/                          # Spring Boot source, tests, Dockerfile
    src/
    pom.xml
    Dockerfile
  infra/                        # Terraform owns cloud infrastructure
    modules/
      network/
      ack/
      registry/
      optional-database/
    envs/
      dev/
        backend.tf
        backend.dev.hcl.example
        main.tf
        variables.tf
        outputs.tf
        terraform.tfvars.example
      staging/
      prod/
  deploy/                       # Argo CD owns Kubernetes desired state
    apps/
      orders-demo/
        base/
          deployment.yaml
          service.yaml
          kustomization.yaml
        overlays/
          dev/
            kustomization.yaml
          staging/
            kustomization.yaml
          prod/
            kustomization.yaml
    argocd/
      orders-demo-dev.yaml
      orders-demo-staging.yaml
      orders-demo-prod.yaml
  docs/
    adr/
    runbooks/
    test-evidence/
    cost-and-cleanup.md
~~~

You can use **three separate Git repositories** (app, infra, GitOps) or three directories in a monorepo for a lab. What matters is **distinct permissions and approval policies**, especially for production infra and GitOps desired state. Never give a single pipeline repo admin, cloud admin, and Kubernetes `cluster-admin` simultaneously unless strictly justified.

### 4.2. PRs, Reviews, and Sources of Truth

| Change | PR Target Repo | Automated Checks | Approval |
| --- | --- | --- | --- |
| VPC CIDR, node pool size, RDS | Infrastructure | fmt/validate, policy/security scan, plan | Platform + security; manual for production |
| Java code / dependencies | Application | Unit/integration tests, SAST, SBOM, image scan | App team |
| Dev image digest | GitOps `dev` overlay | Kustomize render, policy, image exists | Automated Dev CD if approved |
| Staging promotion | GitOps `staging` overlay | Diff, integration/e2e tests | Reviewer or release manager |
| Production promotion | GitOps `prod` overlay | Diff, SLO/preflight/change window | Business/operations approval |
| KMS secret policies/roles | Infra/security repo | IAM policy validation | Security owner |

**Never commit** `terraform.tfstate`, `.terraform/`, `*.tfplan`, kubeconfigs, tokens, private keys, unencrypted secrets, DB dumps, or files with secret endpoints/passwords to Git. **Commit `.terraform.lock.hcl`** to pin provider selections, and pin immutable image versions/digests in GitOps commits instead of mutable tags.

## 5. Terraform Providers, Authentication, and Remote State

### 5.1. Provider Configuration

Example `infra/envs/dev/versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = ">= 1.260.0, < 2.0.0"
    }
  }
}

provider "alicloud" {
  region = var.region
}

variable "region" {
  type        = string
  description = "Alibaba Cloud region for this environment."
}
~~~

**Note:** version constraints are illustrative; lock exact versions in `.terraform.lock.hcl` after testing compatibility. Newer provider versions can deprecate or remove fields (especially for ACK). Before `apply`, check **Terraform Registry docs for your locked provider version** rather than copying old snippets and assuming arguments still exist.

### 5.2. Authenticating Without Long-Lived AccessKeys in Git

Per 2026 Terraform Authentication docs, prefer one of:

- Instance metadata RAM role assumed by an ECS runner scoped to the target Terraform module/account.
- STS `AssumeRole` with short-lived sessions via a suitable identity broker.
- OIDC-based role assumption for CI runners supported by your CI platform and Alibaba Cloud, restricted by subject/audience.
- Supported shared credential profiles like CloudSSO/OAuth/External; never hardcode credentials in HCL.

**Separate permissions** between `plan` runners (read/refresh metadata) and `apply` runners (approved create/update/delete) where supported by your workflow. OSS/Tablestore backends also need scoped RAM rights. Never grant `AdministratorAccess` to every CI job, and never print tokens in logs or artifacts.

### 5.3. OSS Remote State + Tablestore Locking

Terraform `terraform.tfstate` records resource state and can contain **sensitive values** even when outputs are marked `sensitive`. The OSS backend enables shared state, while **Tablestore locking** prevents concurrent applies—**provided configuration and lock permissions work**.

Example `infra/envs/dev/backend.tf`:

~~~hcl
terraform {
  backend "oss" {}
}
~~~

Example `backend.dev.hcl.example` (replace placeholders with bootstrapped resources):

~~~hcl
bucket              = "REPLACE-WITH-PRIVATE-STATE-BUCKET"
key                 = "capstone/dev/terraform.tfstate"
region              = "ap-southeast-1"
acl                 = "private"
encrypt             = true
tablestore_endpoint = "https://REPLACE-WITH-OTS-ENDPOINT"
tablestore_table    = "REPLACE-WITH-OTS-LOCK-TABLE"
~~~

**Before running `init`:** create a private OSS bucket **dedicated to Terraform state** and a Tablestore instance/table for locks; per HashiCorp OSS backend docs, the lock table must define a **String primary key named `LockID`**. Bootstrapping the backend is a separate step—provisioned via approved manual steps, temporary local state migrated to remote, or a dedicated bootstrap module—and never placed in a lifecycle where `terraform destroy` can wipe out the state bucket itself.

~~~bash
# Run in infra/envs/dev after backend and identity are ready.
terraform init -backend-config=backend.dev.hcl
terraform fmt -check -recursive
terraform validate
terraform plan -var-file=dev.tfvars -out=dev.tfplan

# Never auto-apply to production; review plan and approvals first.
# terraform apply dev.tfplan
~~~

Never commit `dev.tfvars`, `backend.dev.hcl` if containing sensitive metadata, `dev.tfplan`, or `.terraform/`. Terraform OSS backend docs warn **against embedding secrets directly in backend config**, as they can persist in `.terraform` and plan artifacts. Configure versioning/encryption, object ACLs, auditing, backups/retention, and delete protections. **Never pass `-lock=false` or run `terraform force-unlock` casually** while an apply may be running; verify the lock holder first.

### 5.4. Why You Should Never Share One State Across All Environments

| Concern | Single Shared State | Per-Environment State |
| --- | --- | --- |
| Blast radius | Editing dev could replace/delete prod | Isolated to one state/environment |
| Permissions | Every CI job sees every environment's state | Separate RAM roles |
| Concurrent applies | Compete on a single lock | Independent locks per env |
| Secrets | Concentrated IDs/secrets | Scoped by environment |
| Recovery | Very hard to restore selectively | Independent versions/backups |
| Approvals | Hard to gate per environment | Manual approval for prod |

Isolate **backend keys**, accounts/resource groups, state access roles, and policies per environment. Workspaces can help organize code, yet **do not replace IAM/network/account isolation** for safe production environments.

## 6. Declaring VPC, vSwitch, and Security Groups with Terraform

**Sandbox** infrastructure example for one region/zone. Do not use sample CIDRs if they overlap corporate networks, other VPCs, or Pod/Service CIDRs; never expose cluster APIs or RDS to the Internet just for convenience.

~~~hcl
variable "region" {
  type = string
}

variable "zone_id" {
  type = string
}

variable "name_prefix" {
  type    = string
  default = "capstone-dev"
}

resource "alicloud_vpc" "lab" {
  vpc_name   = var.name_prefix
  cidr_block = "10.40.0.0/16"
  tags = {
    project     = "terraform-gitops-capstone"
    environment = "dev"
    managed_by  = "terraform"
  }
}

resource "alicloud_vswitch" "app" {
  vpc_id       = alicloud_vpc.lab.id
  vswitch_name = "capstone-app"
  cidr_block   = "10.40.1.0/24"
  zone_id      = var.zone_id
}

resource "alicloud_security_group" "app" {
  security_group_name = "capstone-app-sg"
  vpc_id              = alicloud_vpc.lab.id
  description         = "Lab only - access rules reviewed separately"
}
~~~

This is a **component example**, not a complete `main.tf`: add provider versions/auth/backend from Section 5, subnets/routes/SNAT, service-scoped Security Group rules, IAM, node pools, and cluster definitions. Never open `0.0.0.0/0` to databases/SSH, and never copy sandbox configs to prod while omitting HA/multi-zone. Whenever `terraform plan` shows a Security Group replacement or CIDR change, analyze blast radius and prepare a rollback.

### 6.1. What Belongs in Terraform Outputs?

~~~hcl
output "vpc_id" {
  value = alicloud_vpc.lab.id
}

output "app_vswitch_id" {
  value = alicloud_vswitch.app.id
}

output "app_security_group_id" {
  value = alicloud_security_group.app.id
}
~~~

Never export `kubeconfig`, tokens, database passwords, or secrets as normal outputs. Terraform `sensitive=true` only masks CLI printing—it **does not remove secrets from state**. Restrict output reads to authorized roles and export only non-sensitive IDs to wire downstream steps.

## 7. ACK Cluster, Node Pool, and ACR: Infrastructure for GitOps

### 7.1. Provisioning ACK with Terraform

**Illustrative resource API** example for compatible provider versions, attaching to Section 6's VPC/vSwitch:

~~~hcl
variable "worker_instance_type" {
  type        = string
  description = "Available ECS type for ACK worker in selected zone."
}

variable "node_login_key_name" {
  type        = string
  description = "Existing sandbox SSH keypair name; restrict node SSH access."
}

resource "alicloud_cs_managed_kubernetes" "lab" {
  name_prefix          = "capstone-gitops-"
  cluster_spec         = "ack.pro.small"
  vswitch_ids          = [alicloud_vswitch.app.id]
  new_nat_gateway      = true
  pod_cidr             = "10.60.0.0/16"
  service_cidr         = "172.21.0.0/20"
  slb_internet_enabled = false
  enable_rrsa          = true

  tags = {
    environment = "dev"
    project     = "terraform-gitops-capstone"
  }
}

resource "alicloud_cs_kubernetes_node_pool" "worker" {
  cluster_id           = alicloud_cs_managed_kubernetes.lab.id
  node_pool_name       = "capstone-workers"
  vswitch_ids          = [alicloud_vswitch.app.id]
  instance_types       = [var.worker_instance_type]
  desired_size         = 1
  key_name             = var.node_login_key_name
  system_disk_category = "cloud_essd"
  system_disk_size     = 80
  install_cloud_monitor = true
}
~~~

**Important:** this is an **illustrative lab skeleton**, not guaranteed to `terraform apply` across every zone or provider version:

- `cluster_spec`/`instance_types`, node pool images/disks, control-plane vSwitches, service-linked roles, and quotas must match docs and live region availability; `ACK Pro` carries cluster management fees.
- `new_nat_gateway = true` creates **billable NAT and egress resources**. In production, design NAT/routes/SGs explicitly and review the plan rather than blindly enabling defaults.
- `slb_internet_enabled=false` avoids exposing a public Kubernetes API, meaning `kubectl`/Argo CD runners must **reach the private endpoint** via VPC/VPN/bastion.
- Pod and Service CIDRs must **not overlap** VPC, peering/CEN, or hybrid routes; many CIDR settings cannot be changed after creation.
- `enable_rrsa=true` enables RAM Roles for Service Accounts where supported by ACK, yet **does not automatically grant secret/OSS/RDS permissions** to Pods.
- A single lab node does not survive node/zone failures; production-like setups require multi-AZ, sufficient nodes/quotas, autoscaling, and PodDisruptionBudgets.
- Terraform Registry recommends **separate node pools** instead of deprecated/removed worker fields on `alicloud_cs_managed_kubernetes`; check your locked resource schema.

**Never output kubeconfigs or certificates into Git artifacts.** Obtain client access via ACK/`alicloud_cs_cluster_credential`, keep credentials outside repos, and enforce short TTLs.

### 7.2. When to Choose Alternatives to Managed ACK

| Option | Fit | Trade-Off |
| --- | --- | --- |
| **ACK managed/pro** | Needs Kubernetes control, add-ons, node pools, policies, and standard GitOps | Cluster fees, nodes, ops, quotas, networking |
| **ACK Serverless / ACS as supported** | Wants less worker-node management for suitable workloads | Resource-usage billing and runtime constraints |
| **ECS + Docker** | Tiny lab or legacy app without K8s need | Does not practice ACK GitOps reconciliation |
| **SAE** | Java/container PaaS without direct K8s control plane | Different CD/manifest workflows |
| **ACK One GitOps** | Multi-cluster/fleet management via managed Argo CD | Requires Fleet, permissions, endpoints, and billing |

This capstone uses **ACK** so learners practice real Kubernetes reconciliation, without claiming Kubernetes is always the cheapest option for every app.

### 7.3. ACR Is the Artifact Source, Not a GitOps Controller

Per ACR documentation updated October 2026, **Personal Edition** suits learning/labs while **Enterprise Basic/Advanced** targets production scale and control. Choose an edition matching your needs, region, quotas, network/VPC ACLs, and pricing.

Implementation flow:

1. Provision a private namespace/repository via a supported Terraform resource or governed bootstrap step.
2. Pick an environment-independent image name like `REGISTRY.example.invalid/capstone/orders-demo` using your real ACR endpoint.
3. CI builds an image tagged with commit SHA, records its **OCI digest (`sha256:...`)**, and pushes to ACR.
4. GitOps manifests reference that exact digest; promoting to new environments **never rebuilds the image from source**.
5. ACK workers/Pods need registry pull access. Depending on ACR edition, account, and ACK version, use a credential-free helper/RAM role or securely managed `imagePullSecrets`.
6. Verify image existence, signing/scanning policy compliance, registry reachability, and pull permissions before Argo syncs.

**Key limitation:** 2026 ACK/ACR documentation notes the credential-free pull helper does **not** apply to **newly created ACR Personal Edition** instances (created from 2024-09-09 onward) the same way as Enterprise Edition; use `imagePullSecrets` or the product-supported auth mechanism rather than assuming "no secret needed." Remember Kubernetes Secrets are only Base64-encoded, **not encrypted by default**, so protect them with encryption-at-rest and RBAC.

## 8. CI: Testing Java, Building, and Publishing Immutable Images

### 8.1. Sample Dockerfile for Spring Boot

~~~dockerfile
# Multi-stage build example; pin base image digests and verify signatures.
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests=false verify
RUN mkdir -p target/app && cp target/*.jar target/app/app.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN useradd --uid 10001 --create-home appuser
COPY --from=build /workspace/target/app/app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This is an **academic example**, not a Dockerfile built/scanned during lesson authoring. Verify executable JAR packaging, base image provenance/digest, CPU architecture, user permissions, `JAVA_TOOL_OPTIONS`, and build caching. Never bake `application-prod.yml` with passwords into images; supply configs and secrets at runtime. Production images should pin digests, pass CVE scans, and update base layers per policy.

### 8.2. Logical CI Pipeline

~~~mermaid
flowchart LR
    P["Push app PR"] --> T["Unit + contract tests"]
    T --> S["SAST, dependency scan, policy"]
    S --> B["Build OCI image"]
    B --> V["SBOM/signature/vulnerability checks"]
    V --> ACR["Push ACR + record digest"]
    ACR --> G["Open PR to GitOps dev overlay"]
    G --> R["Manifest/security review"]
    R --> ARGO["Argo CD sync"]
    ARGO --> SMOKE["Smoke + SLO checks"]
~~~

A CI workflow needs **two tracks**:

- **Pull request validation:** tests, dependency scans, test Docker build, IaC lint, and manifest rendering—**never pushes to prod or deploys to clusters**.
- **Trusted main branch / release:** verifies all gates, publishes an immutable image digest, and opens a PR updating `deploy/apps/orders-demo/overlays/dev` instead of mutating the cluster directly.

### 8.3. Vendor-Neutral CI Pseudocode

~~~yaml
# PSEUDOCODE, not a runnable GitHub Actions/GitLab CI workflow file.
pipeline: app-build-release
on:
  - pull_request
  - protected_main_merge

jobs:
  quality:
    steps:
      - checkout
      - run_unit_and_integration_tests
      - check_dependency_licenses_and_CVEs
      - produce_SBOM

  publish:
    requires: quality
    only: protected_main_merge
    identity: temporary_RAM_role_via_supported_OIDC_or_STS
    steps:
      - verify_protected_branch
      - build_deterministic_image_with_commit_sha
      - scan_and_sign_artifact
      - push_image_to_ACR
      - capture_digest_and_provenance
      - create_GitOps_PR_for_dev_image_digest

  promote:
    requires: dev_smoke_test_pass
    steps:
      - require_staging_approval
      - create_staging_overlay_PR_reusing_same_digest
      - require_production_change_approval_before_prod
~~~

**Do not** treat this snippet as valid syntax for a specific CI product. Implement it in your chosen CI engine (GitHub Actions, GitLab CI, Alibaba Cloud DevOps, or Container Registry CI) with real OIDC trust/role bindings, registry login, and artifact handoffs. Avoid long-lived AccessKey secrets wherever STS/OIDC is supported.

### 8.4. Build SHAs and Image Digests

Distinguish clearly:

- **Commit SHA:** identifies source code revision, e.g., `git rev-parse HEAD`.
- **Image tag:** a label that can move if the registry allows overwrites, e.g., `orders-demo:git-4e5a1c`.
- **Image digest:** immutable content-addressed OCI hash, e.g., `orders-demo@sha256:REPLACE_WITH_REAL_DIGEST`.
- **Deployment Git commit:** cluster manifest revision (can alter env vars/probes/resources without rebuilding the image).
- **Release record:** ties app commit + image digest + deployment commit + environment + sync timestamp + approvals together.

**Never deploy `REPLACE_WITH_REAL_DIGEST` to a cluster.** CI must capture the actual post-push digest and verify the image is pullable. Reject `latest` tags in production because a Git commit alone cannot guarantee byte-level identity of what actually runs.

## 9. Declaring Kubernetes Desired State with Kustomize

### 9.1. Base Deployment for a Stateless App

File `deploy/apps/orders-demo/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-demo
  labels:
    app.kubernetes.io/name: orders-demo
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-demo
  template:
    metadata:
      labels:
        app: orders-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
      containers:
        - name: orders-demo
          image: REGISTRY.example.invalid/capstone/orders-demo:REPLACE_IMAGE
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 20
            periodSeconds: 10
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
~~~

This is an **illustrative base**, not a manifest tested against a live JAR. Ensure Spring Boot Actuator probes (`/actuator/health/readiness` and `/liveness`) are enabled properly. Clusters enforcing restricted Pod Security Standards may require `seccompProfile: RuntimeDefault`, read-only root filesystems, or extra permissions—check before deploying.

**Common mistakes:**

- `readinessProbe` must reflect whether the **pod can serve traffic**, not merely whether the JVM is alive.
- `livenessProbe` should avoid tight dependencies on external databases so transient DB blips do not restart every pod and cause a reconnect storm.
- `replicas=2` with `maxUnavailable=0` requires spare node capacity for rolling updates; on a single-node lab without room, rollouts can stall Pending—check scheduling and quotas.
- Resource requests/limits drive QoS, cost, and stability; profile real Java memory usage, as a `512Mi` limit can OOMKill if heap + metaspace + native overhead exceed it.

### 9.2. Service and Kustomization

File `base/service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-demo
spec:
  type: ClusterIP
  selector:
    app: orders-demo
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

File `base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
commonLabels:
  app.kubernetes.io/part-of: capstone-orders
~~~

File `overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: orders-dev
resources:
  - ../../base
images:
  - name: REGISTRY.example.invalid/capstone/orders-demo
    newName: REGISTRY.example.invalid/capstone/orders-demo
    digest: sha256:REPLACE_WITH_REAL_DIGEST
replicas:
  - name: orders-demo
    count: 1
~~~

**Syntax note:** Kustomize `digest` requires a real 64-character hex SHA-256 from CI, not a placeholder. Check your Kustomize version's handling of `commonLabels` vs. selectors; in production, scope labels/patches carefully so immutable Deployment selectors are never altered unintentionally.

Verify rendering before creating the GitOps Application:

~~~bash
kubectl kustomize deploy/apps/orders-demo/overlays/dev

# Validate manifests against your target cluster's API schema:
# kubeconform -strict ...
# kubectl apply --dry-run=server ... (only when authorized on target cluster)
~~~

**The `orders-dev` namespace must exist** for this configuration—either managed as a manifest in the GitOps repo or created via Argo CD `CreateNamespace=true` with scoped permissions. Never let both Terraform and Argo CD fight over creating/managing the same namespace.

### 9.3. Production Overlays Do More Than Change Replica Counts

For staging and production, also configure:

- Workload-calibrated `resources`, HPA, PodDisruptionBudgets, and multi-node/multi-AZ placement.
- Ingress/egress NetworkPolicies, ServiceAccounts, and RRSA or equivalent Alibaba Cloud identity mechanisms.
- Non-sensitive ConfigMaps and external secret references (never plaintext passwords).
- Startup/readiness/liveness probes tuned to Java cold starts.
- Ingress/ALB, TLS certificates, WAF, and DNS per designated owners.
- SLS/ARMS/OpenTelemetry instrumentation and sampling.
- Smoke/e2e probes, rollback alerts, and change records.

With GitOps, assign **one owner** for replica counts: if HPA adjusts replicas dynamically, prevent Argo auto-sync from resetting them by omitting hardcoded `replicas` or configuring `ignoreDifferences`. Omit HPA in the lab if metrics-server or quotas are unavailable.

## 10. Creating the Argo CD Application and Choosing a GitOps Mode

### 10.1. Two Practical Models

| Model | When to Use | Responsibilities / Cost |
| --- | --- | --- |
| **Self-managed Argo CD in ACK** | Single-cluster lab, learning controller internals | Self-install, patch, upgrade Argo; consumes cluster CPU/memory |
| **ACK One GitOps (managed Argo CD)** | Fleet/multi-cluster, managed SSO and lifecycle | Requires ACK One Fleet, associated clusters, and RAM perms per docs; ECI/SLB/resource fees |

Per 2026 ACK One GitOps guidance, managed GitOps ties to a **Fleet instance**, associated clusters, and dedicated RAM roles, with walkthroughs often assuming **multi-cluster** setups; therefore, a single-cluster ACK lab **is not automatically eligible for ACK One GitOps**. When unavailable, use self-managed Argo CD or simulate manifests/PRs while documenting the limitation.

### 10.2. Application Manifest

Example `deploy/argocd/orders-demo-dev.yaml` for Argo CD using your team's real repository URL:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-demo-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.invalid/org/capstone-deploy.git
    targetRevision: main
    path: apps/orders-demo/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
~~~

**Placeholders cannot be deployed.** Replace `git.example.invalid` with your owned repo URL. `destination.server=https://kubernetes.default.svc` applies only when Argo CD manages the **local cluster it runs inside**; for ACK One Fleet/multi-cluster, use the associated cluster's destination ID/URL and permission model. Self-managed Application CRDs typically live in `argocd`, whereas ACK One GitOps follows platform-specific namespace/project conventions.

### 10.3. Sync Policies Differ by Environment

| Environment | Suggested Sync Policy | Rationale |
| --- | --- | --- |
| Dev | Automated + self-heal; reviewed prune | Fast feedback and drift practice |
| Staging | Manual or gate-controlled auto sync | Integration/e2e checks before prod |
| Production | Manual sync or approval/window-gated automation | Prevent unapproved versions from auto-deploying |
| Critical infra add-ons | Restricted owner and `AppProject` RBAC | Prevent app manifest authors from altering cluster-wide objects |

`prune=false` reduces accidental deletions while learning; **deleting a resource from Git does not automatically clean up live resources without pruning**. Before enabling pruning in live environments, add reviews and protect PVCs/Namespaces/CRDs. `selfHeal=true` overwrites manual cluster edits—desired for declarative drift control, though incidents need an explicit "break-glass" process to stop Argo from reverting emergency mitigations.

### 10.4. `Synced` Does Not Mean `Healthy`

- **Synced:** live specs match Git desired specs per Argo CD diff rules.
- **Healthy:** controller health checks report Deployment/Service/CRD objects ready—this does not prove users can place orders.
- **Degraded / Progressing:** Deployment failed replica/readiness targets or is still rolling out; inspect with `kubectl describe` and events.
- **OutOfSync:** divergence from Git changes, manual edits, HPA, or mutating controllers; investigate before blindly clicking force-sync.

**Final acceptance gate:** Argo CD `Synced + Healthy` **plus** passing business smoke tests and p95/5xx checks.

## 11. Promotion: Moving the Same Artifact from Dev to Production

### 11.1. Four SHAs to Track in Every Release Record

| Marker | Meaning |
| --- | --- |
| `app_commit_sha` | Source code commit producing the artifact |
| `image_digest_sha256` | Byte-level immutable image pushed to ACR |
| `deploy_git_sha` | GitOps manifest commit synced by Argo CD |
| `infra_git_sha` + `tf_state_version` | Infrastructure configuration serving the environment |

Example internal record:

~~~yaml
# Release evidence, NOT an Alibaba Cloud API payload.
release_id: orders-demo-20261129-01
application_commit: 4e5a1c0_example
acr_image_digest: "sha256:REPLACE_WITH_REAL_DIGEST"
environment: staging
gitops_commit: b71f210_example
infra_commit: 9c12ff0_example
terraform_state_backend: oss
terraform_state_key: capstone/staging/terraform.tfstate
required_checks:
  - unit-tests
  - image-scan
  - kustomize-render
  - integration-smoke
  - security-approval
sync_result: not_executed
business_result: not_executed
~~~

`not_executed` is the honest status when documented on paper; **never** mark `passed` before CI/cluster execution actually occurs.

### 11.2. Promotion Flow

~~~mermaid
flowchart TD
    C["App commit / CI image digest"] --> D["PR overlay dev"]
    D --> A["Dev Argo auto sync"]
    A --> T{"Smoke + security checks?"}
    T -- "No" --> F["Fix app or revert dev PR"]
    T -- "Yes" --> S["PR overlay staging: SAME digest"]
    S --> E{"Integration/e2e + approval?"}
    E -- "No" --> F
    E -- "Yes" --> P["PR overlay prod: SAME digest"]
    P --> G{"Change approval + window?"}
    G -- "No" --> H["Hold release"]
    G -- "Yes" --> R["Prod Argo sync"]
    R --> V{"SLO + business acceptance?"}
    V -- "No" --> RB["Rollback Git desired state / incident"]
    V -- "Yes" --> O["Record evidence and close release"]
~~~

Never use `kubectl set image` directly in production as a standard deploy path: Argo CD will report `OutOfSync` or overwrite it if `selfHeal` is active. Hotfixes still require desired-state commits or a break-glass runbook explicitly reconciling changes back into Git.

### 11.3. Application Rollback

- **Before prod sync:** revert/close the GitOps PR; zero live impact.
- **After sync but before data changes:** revert the GitOps commit to the prior valid image digest, sync Argo, and verify rollout/health.
- **After DB migrations or new writes:** reverting the image may break schema/state compatibility; rely on expand–migrate–contract, backward compatibility, backups/PITR, and reconciliation.
- **If a manifest leaked a secret:** reverting Git does not purge secrets from Git history or registries; revoke/rotate the secret and scrub repo history per security policy.
- **During urgent live drift:** pause auto-sync under change approval if needed, capture diffs/events, update Git, and re-enable reconciliation.

A rollback is complete only once **Deployment rollouts, business smoke tests, SLO metrics, and logs/traces** return within acceptable thresholds.

## 12. Security: RAM, RBAC, KMS, and Registry Identity

### 12.1. Access Boundaries

| Actor | Required Permissions | Must Not Have |
| --- | --- | --- |
| Terraform plan runner | Read resources/remote state, state lock, read APIs for planning | Destroy production resources |
| Terraform apply runner | Create/update within approved scope, manage state and lock | Broad root account authority |
| CI build job | Read source/tests, push to assigned ACR repo, open GitOps PRs | Kubernetes `cluster-admin` |
| Argo CD controller | Read Git repo, apply objects in approved namespaces/clusters | RAM root, unrestricted cloud delete rights |
| Application Pod | Call specific APIs via RRSA/KMS/secret mechanisms | Long-lived AccessKeys in image |
| Developer | Open PRs, view scoped deployments/logs | Manual edits to prod VPC/RDS |
| Reviewer / security | View plans/diffs, approve, audit, review access policies | Plaintext secrets during review |

Terraform state can expose plaintext secrets and resource metadata; isolate state buckets/keys strictly and do not grant state read access to people who only need Git diffs.

### 12.2. Injecting KMS Secrets into ACK

2026 Alibaba Cloud documentation describes **`ack-secret-manager`**, **CSI Secrets Store Provider for Alibaba Cloud**, and KMS integration for ACK. Safe workflow:

1. Create secrets in KMS/secret store via a secure workflow with explicit names and versions.
2. Grant exact RAM permissions to the Pod `ServiceAccount` via RRSA or a supported mechanism, scoped to that specific secret.
3. Install the cluster/region-compatible controller or CSI driver and create `SecretStore/ExternalSecret` or CSI mount configs per docs.
4. Store only **secret references** in GitOps—never plaintext values.
5. Verify Pods mount/read secrets properly and test rotation/restart behavior.
6. Audit, revoke, and rotate whenever credentials leak or service ownership changes.

**Never Base64-encode a password and commit a Kubernetes Secret YAML.** Base64 is an encoding, not encryption. Kubernetes Secrets also require encryption-at-rest, cluster RBAC, and etcd/KMS integration where supported.

### 12.3. Network and Supply-Chain Controls

- Keep ACK API private; expose public ALB only via necessary Ingresses with TLS/certs and WAF if required.
- Private ACR repos, image scanning, signature verification/admission policies, SBOMs, and trusted base images.
- NetworkPolicies restricting egress and service-to-service traffic; verify actual CNI/dataplane enforcement.
- IaC scanners (OPA/Conftest/checkov/tfsec or equivalent) blocking public RDS, `0.0.0.0/0` SSH, weak encryption, and privileged containers.
- Branch protection, signed commits/CI provenance, and role-assumption trusts scoped by repo/ref/audience and short token TTLs.
- Never confuse `Kubernetes RBAC` with `Alibaba Cloud RAM`: RAM governs cloud APIs, Kubernetes RBAC governs in-cluster APIs, and RRSA binds workload identities to cloud roles where supported.

## 13. Monitoring Rollouts, Drift, and System Health

### 13.1. Minimal Capstone SLOs

| Metric | Illustrative Lab Target | Evidence |
| --- | --- | --- |
| Availability | `GET /api/v1/orders/demo` returns 2xx for valid tests | Smoke logs, success counts |
| Deployment readiness | Ready replicas equal desired | `kubectl get deploy`, Argo health |
| Latency | Demo endpoint p95 under team-defined threshold | ARMS/Prometheus/SLS latency |
| Error rate | 5xx below agreed post-rollout limit | Ingress/app metrics |
| Reconciliation | Argo shows `Synced` and `Healthy` after sync window | Argo UI/CLI screenshot/log |
| Image integrity | Live Pod `imageID`/digest matches release record | Pod `imageID`, ACR digest |
| IaC consistency | Post-apply `terraform plan` shows zero unexpected changes | Redacted plan artifact |
| Security | Zero privileged Pods, plaintext secrets, or public DBs | Policy scans, RBAC review |
| Cost | Lab spend within budget; all resources tagged and owned | Billing/cost alerts, cleanup list |

Example thresholds are **not Alibaba Cloud SLAs**. Every SLO requires a clear metric source, measurement window, and service scope. A rollout can look `Healthy` while failing business logic (e.g., invalid JSON schema), making contract/integration tests essential.

### 13.2. Assigning Drift to the Right Owner

| Drift | Signal | Handling |
| --- | --- | --- |
| Terraform-managed cloud resource edited in console | `terraform plan -refresh-only`/plan detects diff | Open change ticket; restore via Terraform or reviewed import/refactor |
| Kubernetes Deployment modified via `kubectl edit` | Argo `OutOfSync`; `selfHeal` may revert | Identify why manual edit happened; update Git desired state |
| HPA changes replica counts | Argo diffs `replicas` if misconfigured | Assign single scale owner; configure `ignoreDifferences` where fitting |
| Another controller mutates annotations/fields | `OutOfSync` from mutation | Add narrowly scoped ignore rules, never ignore everything |
| Registry tag overwritten | Live digest differs from expected despite matching tag | Pin digests; enforce immutable tags/signing |
| Stale Terraform state lock | Backend lock error | Verify whether another job is active before unlocking; never force blindly |

### 13.3. Dashboards, Alerts, and Release Markers

Attach controlled release metadata in labels/annotations or correlated logs: `application_commit`, `image_digest`, `gitops_revision`, `infra_revision`, and `environment`. Avoid high-cardinality metric labels and never embed tokens or PII. Use CloudMonitor/SLS/ARMS or Prometheus stacks to track:

- HTTP p95/5xx, JVM GC/memory, thread pools, DB pools if present.
- Pod restarts/`OOMKilled`, Ready/Unavailable, `Pending`/`FailedScheduling`, `ImagePullBackOff`.
- ACK node capacity, CPU/memory, ingress/ALB latency, network/data transfer.
- Argo CD sync health, reconciliation failures, repo auth errors.
- Terraform plan drift and CI state-lock failures.
- Costs/billing for NAT/EIP, ACK nodes, ACR, OSS/Tablestore, and logs.

An alert is useful only with an **owner and runbook**. During rollbacks, log timestamps for Git revert, Argo sync, ReplicaSet changes, and SLO recovery.

## 14. Gate-Checked End-to-End Practice Workflow

Deploy only inside an **authorized sandbox account or resource group**. Never run `terraform apply` against unowned environments, never upload real data, and never delete shared infrastructure. Each stage has an **entry gate**, execution steps, and **exit evidence**.

### 14.1. Stage A — Infrastructure and State Setup

**Entry:** Account, temporary RAM role, region/zone/quotas, budget alert, and naming/tags approved.

1. Initialize the three directories/repos `app`, `infra`, `deploy` per Section 4.
2. Define Terraform providers, versions, and parameterized names/CIDRs.
3. Bootstrap **remote state** via an approved workflow: private OSS bucket with versioning/encryption, Tablestore table with String `LockID`, and runner permissions.
4. Run `terraform init` with the backend config, `fmt -check`, `validate`, and `plan`; confirm the plan **creates/modifies only in-scope resources without stray deletes/recreates**.
5. Review VPC routes, SGs, ACK/node pools, NAT/EIP, control-plane access, and costs; apply to sandbox only after approval.
6. Verify non-sensitive Terraform outputs and confirm VPC/vSwitch/ACK exist in the right account/region with expected node counts.
7. Re-run plan and confirm `No changes` or document provider/cloud diffs.

**Exit evidence:** committed `.terraform.lock.hcl`, verified state key/locking, redacted plan/apply logs, and resource inventory with IDs and cost owners. If cloud infra was not provisioned, record `not_executed` honestly instead of fabricating IDs or screenshots.

### 14.2. Stage B — Container Image and ACR

**Entry:** Java app passes unit tests, Dockerfile has no secrets, and private ACR repository exists.

1. Run `mvn -B verify` (or your project's build/test command) and save test/coverage outputs.
2. Build the image in CI using commit SHA as a traceable tag.
3. Scan dependencies/images, generate an SBOM, and review critical CVEs.
4. Push to the **target private ACR repo** using short-lived credentials or supported role auth.
5. Capture the **actual post-push image digest**; never use `latest` as source of truth.
6. Verify ACK can pull the image, checking ACR Enterprise VPC ACLs, credential-free helpers, or `imagePullSecrets` per edition.
7. Create a release record linking app commit, digest, and publish time.

**Exit evidence:** test logs, image digest/checksum, ACR image listing, vulnerability report. **Push success does not prove Pod pull success**, as ACK may lack network or registry permissions.

### 14.3. Stage C — GitOps Dev

**Entry:** ACK has at least one Ready node, K8s RBAC and Argo CD are ready, and GitOps manifests render cleanly.

1. Create `base` and `overlays/dev`, pinning the real image digest.
2. Run `kubectl kustomize`, API schema/OPA policy checks, and resource request/limit reviews.
3. Configure Argo CD repo credentials with read-only deploy keys/tokens and TLS verification enabled; never skip TLS verification in production.
4. Create the Argo CD `Application` targeting the right **destination cluster** (in-cluster URL for self-managed Argo; cluster association for ACK One Fleet).
5. Enable dev auto-sync if approved; confirm namespace, ServiceAccount, and imagePullPolicy settings.
6. Observe `Synced` and `Healthy`, verify Ready Pods, service endpoints, logs/traces, and internal API responses.
7. Make a controlled config edit in Git and observe Argo auto-reconcile; never use `kubectl edit` for routine deployments.

**Read-only observation commands** from an authorized low-privilege kubeconfig environment:

~~~bash
kubectl get namespaces
kubectl -n orders-dev get deploy,rs,pods,svc
kubectl -n orders-dev rollout status deployment/orders-demo
kubectl -n orders-dev describe deployment orders-demo
kubectl -n orders-dev get events --sort-by=.metadata.creationTimestamp
kubectl kustomize deploy/apps/orders-demo/overlays/dev
~~~

`kubectl get events` retains data only within the cluster's event TTL; inspect logs and Argo history for older events. Never print raw Kubernetes Secrets in evidence.

**Exit evidence:** GitOps commit, Argo sync revision/health, Pod image digest, API JSON with release ID, and test timestamp.

### 14.4. Stage D — Staging and Production Promotion

1. Open a PR updating the `staging` overlay with the **exact same image digest** tested in dev.
2. Run contract tests, integration tests, baseline load tests, security checks, observability, and health checks in staging.
3. Run `terraform plan` separately for production infrastructure if infra changed; keep infra permissions separate from GitOps app promotion.
4. Open a PR updating the `prod` overlay without rebuilding the image, documenting settings/ingress/replica diffs and migration plans if any.
5. Collect reviewer change approval; sync prod Argo within the approved change window/gate.
6. Monitor rollback budgets: p95, 5xx, readiness, image digest, logs, and business smoke tests.
7. Archive the release record with approvers and revert target.

If the lab lacks a separate production cluster, use clearly isolated **simulated staging/prod namespaces** in the sandbox or simulate PRs/approvals—**never claim multi-cluster or production readiness based solely on creating three namespaces**.

### 14.5. Stage E — Rollback and Drift Testing

1. Keep verified `v1` and deploy valid `v2`.
2. In the sandbox, craft a controlled faulty `v3-bad` (e.g., failing readiness without deleting data).
3. Open a PR updating dev/staging overlay to `v3-bad`'s digest; observe Argo `Degraded/Progressing`, Pod readiness, and `kubectl describe`.
4. **Revert the GitOps commit** back to `v2`'s digest; let Argo resync and verify ReplicaSet rollout and business API results.
5. Test Kubernetes drift: make an approved temporary edit in dev, observe Argo `OutOfSync`/self-heal, and document the diff and recovery. Never test on shared clusters.
6. Test Terraform drift in sandbox only: edit an approved non-disruptive tag outside Terraform (or simulate via plan), run `terraform plan`, and remediate **through IaC** with approval.
7. Verify state locking using two non-destructive concurrent tests per backend docs; never use `-lock=false` to "move faster."
8. Write a runbook for cases where RDS schema/state changes block simple app rollback, recommending **roll-forward or backup/PITR** instead of blind reverts.

**Exit evidence:** before/after Argo health, Git revert commit, Pod/image status, business smoke/p95, and redacted Terraform drift plan.

## 15. Test Matrix and Failures That Must Be Caught

| ID | Test Scenario | How to Trigger / Observe in Sandbox | Expected Result |
| --- | --- | --- | --- |
| T01 | Terraform provider lockfile omitted | Repo/CI review | PR blocked or lockfile required |
| T02 | OSS backend lacks Tablestore lock | Review backend config and locking behavior | Prevent concurrent applies |
| T03 | Infra PR replaces ACK/RDS | Terraform plan diff | Destructive change flagged for senior approval |
| T04 | HCL fmt/validate fails | CI checks | Block apply |
| T05 | Overlapping VPC/Pod CIDRs | Network validation | No-go; fix design prior to creation |
| T06 | CI uses hardcoded AccessKey | Secret/policy scanner | Fail build; require STS/OIDC/roles |
| T07 | Missing registry image | Argo/K8s Pod events | `ImagePullBackOff`; never report Healthy |
| T08 | Pod lacks ACR permissions | Pod events / registry logs | Fix role/helper/secret per edition |
| T09 | Wrong readiness path | Pod conditions/events | Rollout stalls; revert Git |
| T10 | CI builds mutable `latest` tag | Manifest/image review | Enforce immutable digest |
| T11 | Dev GitOps drift from `kubectl edit` | Argo diff | Reconcile from Git or documented break-glass |
| T12 | Prod overlay auto-syncs without approval | Repo/Argo policy | Block promotion; fix sync policy/RBAC |
| T13 | HPA and Argo fight over replicas | Argo `OutOfSync` loop | Assign scale owner and reconcile strategy |
| T14 | ConfigMap contains password | Git secret scan | Block PR; move to KMS/secret ref |
| T15 | Unnecessary public Kubernetes Service | Policy scan / network inventory | Use `ClusterIP`; approve public Ingress explicitly |
| T16 | Argo `Synced` yet API returns 500 | Business smoke/metrics | Reject acceptance |
| T17 | `v3` fails readiness | Dev/staging only | Revert Git; API recovers with evidence |
| T18 | Non-backward-compatible DB migration | Schema/app compatibility tests | Do not promise simple app rollback |
| T19 | Terraform state deleted/altered | OSS versioning/permissions drill | Documented recovery; never hand-edit state |
| T20 | Cluster deleted while NAT/EIP/ALB remain | Billing/resource inventory | Owner-driven cleanup; never fake clean status |
| T21 | Logs/ARMS missing release markers | Observability check | Add tracking before prod gate |
| T22 | Pipeline deploys to K8s bypassing Git | CI audit | Route changes through GitOps PRs |
| T23 | PR opens Terraform SG to entire Internet | IaC policy + security review | Block unauthorized ingress |
| T24 | Single-node test labeled "HA" | Architecture review | Fails resilience criteria |
| T25 | GitOps controller loses repo access | Argo repo/secret alerts | Do not force sync; restore access per policy |
| T26 | Lab lacks quota or ACK One Fleet | Preflight | Switch to simulation/self-managed and document limits |
| T27 | Attempting to delete state bucket in same apply | Terraform plan + lifecycle review | Block destructive bootstrap action |
| T28 | Rollback after writing new DB schema data | Business consistency review | Require migration/restore plan, not just image revert |

Every test must record **`pass`/`fail`/`not_executed`**, timestamped evidence, and a verifier. Run failure tests **only in sandboxes or simulations**, never against production data.

## 16. Stage-by-Stage Troubleshooting

### 16.1. Terraform `init`/`plan`/`apply` Failures

| Error | Common Cause | Investigation Steps |
| --- | --- | --- |
| Provider download/version conflict | Version constraints, lockfile, proxy/TLS | Check init logs, pinned versions, network |
| Backend access denied | RAM policy, bucket ACL, OTS permissions | Verify role/session, state key/table, encryption |
| State locked | Another apply running or stale lock | Identify lock holder; wait/resolve per runbook |
| Unsupported argument | Provider version removed/deprecated field | Check exact locked version docs and migration guide |
| Invalid CIDR/zone/quota | Network planning/availability mismatch | Inspect region, zone, instance types, VPC routes |
| Partially failed apply | API quota, roles, dependencies, service-linked roles | Inspect state/plan and API events; never delete resources randomly |
| Plan wants to replace critical resource | `ForceNew` field, drift/rename | Assess blast radius, backups, change gates |
| Terraform says "No changes" yet app fails | Terraform does not manage app manifests | Troubleshoot GitOps/ACK instead |

**Never blindly run `terraform destroy` or `terraform state rm` to clear weird errors.** `state rm` only drops state tracking without deleting cloud resources, creating orphans and duplicates. Any state surgery requires backups, an owner, and review.

### 16.2. CI/ACR Failures

- Tests fail → do not push artifacts; fix code/dependencies.
- Build succeeds, push denied → check registry hostname, repo scope, RAM/ACR credentials, session expiry, and network.
- ACR pull denied → check ACR edition, ServiceAccount/`imagePullSecrets`, helper compatibility, VPC ACLs, and cross-account permissions.
- Vulnerability scan fails → block promotion; update dependencies/base image and rebuild (new digest).
- Architecture mismatch → `exec format error`; align image manifest architecture with worker node CPU.
- Private registry unreachable → inspect routes/NAT/private endpoints/certs rather than switching to public repos as a workaround.

### 16.3. Argo CD / ACK Failures

~~~text
Argo Application status?
  OutOfSync
    -> compare Git desired vs. live; check mutating controllers/HPA
  Synced but Degraded
    -> describe Pod/Deployment, check readiness, image, resources
  Repo connection error
    -> check SSH/deploy key, TLS CA, URL, revision, RBAC
  PermissionDenied
    -> check Argo AppProject / Kubernetes RBAC / cluster association
  ComparisonError
    -> invalid manifest, Kustomize/Helm render error, missing CRD
  Progressing forever
    -> PendingScheduling, ImagePullBackOff, CrashLoopBackOff,
       readiness failure, rollout strategy / node capacity
~~~

Use scoped read-only `kubectl get/describe/logs` within your authorized namespace. During incidents, never blindly disable `prune/self-heal` without a change ticket; any break-glass override must be time-bound, owned, and reconciled back to Git.

## 17. Evaluating Resilience, Costs, and Cleanup

### 17.1. Capabilities Required Before Claiming Production-Ready

- **Availability:** multi-node/multi-AZ placement, rollout budgets, proper probes, PDBs, autoscaling, and node-drain tests.
- **Security:** least-privilege RAM/K8s RBAC, KMS secrets, private control plane, image scanning/signing, network policies, auditing.
- **Recoverability:** Terraform state recovery, GitOps history, container digest retention, RDS/OSS backups/PITR, and recovery runbooks.
- **Observability:** SLS/ARMS/CloudMonitor, synthetic/health tests, alert owners, error budgets, and release ↔ incident correlation.
- **Operational control:** plan reviews, drift policy, approvals, release freezes, separation of duties.
- **Data safety:** zero-downtime app rollouts **do not** make DB schema migrations safe; enforce backward-compatible schemas, backups, and separate data cutovers.
- **Scalability/cost:** requests/limits, HPA, node pool scaling, ALB/NAT/EIP/CDT network fees, and log retention within budget.

### 17.2. Capstone Cost Model

~~~text
lab_total_cost =
    ACK_cluster_management
  + ECS_worker_nodes_and_disks
  + NAT_EIP_ALB_and_outbound_transfer
  + ACR_storage_and_network
  + OSS_state_storage_and_requests
  + Tablestore_lock_instance_table_requests
  + optional_RDS_OSS_application_data
  + GitOps_hosting_or_ACK_One_ECI_SLB
  + logging_monitoring_backup
~~~

This is a **component model**, not an official pricing formula. Services bill by fixed/hourly fees, requests, GB, throughput, storage, licenses, or subscriptions. Set daily/weekly budgets, watch **out-of-Git resources** created by ACK/Ingress/NAT, and tear down strictly within scope.

### 17.3. Controlled Cleanup

**Never run `terraform destroy` immediately after a lab if shared resources or reusable state buckets exist.** Suggested order:

1. Archive secret-free evidence; confirm owners and that no app data must be preserved.
2. Halt promotion/pipelines and disable Argo auto-sync for planned teardown.
3. Delete Argo Applications/workloads in sandbox scope per finalizers/prune rules while protecting retained PVCs/data.
4. Check `LoadBalancer` Services, Ingress/ALBs, EIPs, NATs, and lingering PV/PVCs; remove in dependency order per owner.
5. Generate and approve a destructive `terraform plan` for sandbox infra before running `destroy`; **never** delete remote-state buckets or lock tables shared across environments.
6. Confirm ACK node pools/clusters/managed add-ons, ACR image retention, and auto-created resources are cleaned up properly.
7. If ACK One Fleet GitOps was enabled for the lab, disable it per docs **after deleting Applications** and check for lingering ECI/SLB charges.
8. Retain Terraform state/versions/approval logs per retention policy before deciding to remove bootstrap state resources.
9. Check Bills / Expenses and Costs after billing settlement latency; never declare zero spend just because the console hasn't updated yet.

### 17.4. Illustrative Cleanup Record

~~~yaml
cleanup_id: CAPSTONE-DEV-20261129
environment: sandbox
owner_team: platform-learning
scope:
  - orders-demo-dev
  - capstone-dev-ack
  - capstone-dev-vpc
status: pending
requires_approval:
  - cluster_destroy_plan_review
  - remote_state_retention_decision
  - release_evidence_archived
verify:
  - no_orphan_load_balancers
  - no_orphan_eip_or_nat
  - no_unauthorized_state_deletion
  - no_leftover_registry_credentials
  - billing_check_after_settlement_delay
~~~

This YAML template is neither Terraform nor an Alibaba Cloud API. Replace `pending` with verified evidence rather than marking `completed` unchecked.

## 18. Acceptance Criteria and Grading Scale

### 18.1. 100-Point Rubric

| Category | Points | Passing Criteria |
| --- | ---: | --- |
| System design, owner boundaries, ADR | 10 | Diagram covers Terraform/CI/ACR/GitOps/ACK with clear responsibilities |
| Terraform modules/state/locking | 18 | fmt/validate/plan; OSS remote state + Tablestore lock, scoped IAM |
| VPC/ACK/ACR infrastructure | 12 | Valid network/CIDR/quotas/ACK node pool/ACR config and cost review |
| CI build/test/image provenance | 12 | Tests pass, SBOM/scan, immutable digest, pushed to right ACR |
| GitOps manifests/Argo reconciliation | 16 | Kustomize renders, Application `Synced + Healthy`, deployed from Git |
| Promotion/approval/rollback | 12 | Dev → staging → prod policy, Git revert, no duplicate image builds |
| Security and policies | 8 | Least privilege, zero plaintext secrets, private endpoints/policies |
| SLOs/observability/troubleshooting | 7 | Metrics/logs/traces, negative tests, incident evidence |
| Cost, cleanup, and reporting | 5 | Budget, resource inventory, teardown plan, honest execution status |
| **Total** | **100** | |

Suggested grading bands: **85–100** for complete sandbox-verified work, **70–84** with moderate gaps, under **70** requires rework. This is a **lesson rubric**, not an official Alibaba Cloud certification requirement.

### 18.2. Automatic Fail Conditions Regardless of Total Score

- Pushing real credentials/personal data to Git, images, Terraform state, or public logs.
- Running `terraform apply/destroy` on unauthorized accounts/resources or deleting shared resources.
- Deploying production directly via `kubectl` while claiming GitOps PR audit compliance.
- Claiming live deployment, rollback, or HA testing without execution evidence.
- Lacking a rollback path when GitOps desired state breaks the application.
- Exposing RDS/databases publicly unnecessarily or granting full admin to the entire pipeline.
- Claiming `git revert` automatically rolls back transactional DB data or deleted infrastructure.
- Deploying mutable `latest` tags without knowing which digest is actually running.

### 18.3. Submission Checklist

~~~text
[ ] Architecture diagram and ADR covering Terraform <-> GitOps ownership
[ ] Terraform modules/envs, lockfile, and backend architecture
[ ] Resource inventory, region, zone, CIDR, tags, and cost estimate
[ ] Terraform fmt/validate/plan evidence, reviewer + approval
[ ] OSS state/Tablestore lock/recovery evidence or not_executed
[ ] Java app tests, Dockerfile, image digest, security/SBOM evidence
[ ] GitOps base/overlays, rendered manifests, and Argo Application
[ ] Dev sync status, Pod readiness, image digest, smoke API result
[ ] Staging/prod promotion PR/release evidence or simulation status
[ ] Failure experiment + Git revert/rollback + SLO recovery proof
[ ] RAM/K8s RBAC/KMS/registry access policy review
[ ] Monitoring, alert, incident, and drift runbooks
[ ] Cost/cleanup plan, list of remaining resources, and owners
[ ] Clear separation between actual execution and simulated/not_executed items
~~~

## 19. Post-Capstone Extension Roadmap

1. **Multi-account/environment isolation:** Resource Directory, cross-account RAM roles, separate OSS backends and GitOps `AppProjects`, cross-account auditing.
2. **Multi-cluster GitOps:** ACK One Fleet managed Argo CD and `ApplicationSet`, distinct staging/prod policies, ECI/SLB cost evaluation.
3. **Canary/progressive delivery:** shift 5% → 25% → 100% traffic via ALB/Ingress or Argo Rollouts with metric-driven promotion and rollback.
4. **Safe database migrations:** RDS/PITR, Flyway/Liquibase expand–migrate–contract, release ordering without breaking older app versions.
5. **Cloud-native IAM:** RRSA for Pods calling OSS/KMS, CI runner OIDC, zero-downtime secret rotation.
6. **Terraform policy-as-code:** block public endpoints and open SSH, enforce encryption/tags/cost budgets, plan attestation, and destructive-action gates.
7. **Disaster recovery:** restore OSS state from versioning, rebuild ACK via Terraform, redeploy apps from Git + ACR digests, restore DB backups, and verify RTO/RPO.
8. **FinOps:** optimize node pools/spot workloads, image pull traffic, log retention, managed vs. self-managed GitOps cost, and cloud egress.
9. **Governance:** separate platform modules/APIs from application APIs, service catalogs, GitOps drift dashboards, and owner sign-offs.
10. **Supply-chain security:** artifact signing, admission verification, SBOM provenance, immutable base images, periodic dependency updates.

**Ultimate success:** someone else with proper permissions and your documentation can spin up an **equivalent sandbox**, verify `source commit → image digest → GitOps desired state → ACK live state`, execute controlled releases, and **recover from failures** without ever asking who typed what manual command on the cluster.

## 20. Official References

Documentation evolves by region, provider version, ACK/ACR edition, quotas, and date. Use these links as authoritative verification references during practice:

- [Terraform — Using the Alibaba Cloud provider](https://www.alibabacloud.com/help/en/terraform/how-to-use-terraform-provider/): write/plan/apply workflow and provider basics.
- [Terraform — Authentication methods](https://www.alibabacloud.com/help/en/terraform/terraform-authentication): STS, RAM roles, OIDC, shared profiles, and avoiding hardcoded AccessKeys.
- [Terraform — Alibaba Cloud OSS backend](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend): OSS state, Tablestore locking, and backend setup.
- [HashiCorp Terraform — OSS backend reference](https://developer.hashicorp.com/terraform/language/backend/oss): backend parameters and `LockID` lock table.
- [Terraform Registry — alicloud provider resources](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources): schema and version verification.
- [Terraform Registry — Managed Kubernetes](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/cs_managed_kubernetes): provisioning ACK managed clusters.
- [Terraform Registry — ACK node pool](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/cs_kubernetes_node_pool): managing node pools, desired size, security, and disks.
- [Alibaba Cloud — Create ACK managed cluster using Terraform](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/developer-reference/use-terraform-to-create-an-ack-managed-cluster): official Terraform cluster, network, and node pool guide.
- [ACK — Get started](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/getting-started/guidelines): RAM/RBAC permissions, clusters, and applications.
- [ACK One — GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): managed Argo CD and Fleet topology.
- [ACK One — Getting started with GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops): enabling/associating clusters, Git repos, Applications, billing.
- [ACK One — GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): ACR + GitOps CI/CD and promotion/rollback.
- [ACK One — Deploy applications using GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops): UI/CLI deployment, updates, and rollback.
- [ACR — Product overview and editions](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry): Personal/Enterprise features and scope.
- [ACK — ACR credential-free pulls](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image): eligibility by ACR edition/account.
- [ACK — Use KMS to encrypt Kubernetes Secrets](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-kms-to-encrypt-kubernetes-secrets-2): encryption-at-rest and permissions.
- [KMS — Integrate secrets with ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/integrate-kms-secrets-into-ack): `ack-secret-manager` and secret syncing.
- [Argo CD — Core concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/): `Application`, sync, health, diffs, and reconciliation.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): base/overlays and manifest rendering.
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollouts/rollbacks and availability.
- [Kubernetes — Configure liveness, readiness, startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): health checks and startup behavior.
