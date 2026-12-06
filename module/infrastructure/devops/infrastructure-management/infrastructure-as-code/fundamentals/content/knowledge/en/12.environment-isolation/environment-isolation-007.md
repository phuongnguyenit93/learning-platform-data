# Shared Resources and Per-Environment Responsibilities

An IaC system typically has multiple environments such as development, testing, staging, and production. These environments require some of the same foundational components, yet must be controlled independently so an experimental change does not disrupt live services or expose production data.

The challenge is not merely creating separate directories. You must determine which resources belong solely to each environment, which resources are shared, who is responsible for managing them, and how environments connect to one another. A sound boundary limits blast radius, assigns permissions properly, and enables controlled change releases.

This article uses Terraform and cloud platforms for illustration. The principles regarding isolation, ownership, and promotion flows apply equally to other IaC tools.

## 1. What Does Environment Isolation Mean?

**Environment isolation** means designing technical and operational boundaries so that activity in one environment does not cause unintended impact in another.

An environment typically includes:

- Cloud account, subscription, project, or tenant.
- Identities and deployment permissions.
- Networks, subnets, routes, firewalls, and endpoints.
- Compute, storage, database, and application service resources.
- State or deployment management metadata.
- Configurations, variables, secrets, and certificates.
- Logs, metrics, alerts, and audit data.
- Pipelines, approvals, and recovery procedures.

Isolation does not necessarily mean every component must be duplicated completely. Some foundational services can be shared if access boundaries, ownership, and usage mechanisms are clear. What must be avoided is one environment accidentally modifying, deleting, or reading another environment's data.

The primary boundaries can be visualized as follows:

~~~mermaid
flowchart TB
    ORG["Organization / Control Plane"]
    SHARED["Controlled shared platform"]
    ORG --> SHARED
    SHARED --> DEV["Development"]
    SHARED --> STG["Staging"]
    SHARED --> PROD["Production"]
    DEV --- DEVNET["Separate network, state, identity, and data"]
    STG --- STGNET["Separate network, state, identity, and data"]
    PROD --- PRODNET["Separate network, state, identity, and data"]
~~~

Each environment maintains its own boundary for components that need protection. Shared services provide platform capabilities through controlled interfaces.

## 2. Why Isolate Environments?

### Limiting blast radius

A mistake in a development variable file, a faulty plan, or an accidental apply must never be able to delete a production database. Separating accounts, state, identities, and pipelines reduces blast radius when errors occur.

### Protecting data

Production may hold personal data, transaction records, or sensitive business information. Development and testing typically require synthetic or de-identified data. Separating environments limits which users and workloads can access real data.

### Controlling permissions

Development teams may need permission to deploy to development without needing write access to production. Operations teams or production pipelines can be granted dedicated permissions, used only during approved deployment steps.

### Testing changes under control

Staging can reflect production architecture at an appropriate scale to verify application versions, configurations, and deployment procedures. Teams can catch issues before promoting to production.

### Managing costs and lifecycles

Development can be shut down automatically after hours, use smaller resources, or be recreated frequently. Production typically requires availability, backups, monitoring, and stricter change workflows. Separating environments enables applying policies suited to each lifecycle.

## 3. Classifying Dedicated vs. Shared Resources

Not every resource should be duplicated, nor should everything be shared just to reduce costs.

**Environment-dedicated resources** typically include:

- Application databases and data.
- Compute serving the environment's workloads.
- Dedicated network segments, security groups, or firewall rules.
- Application secrets, certificates, and keys.
- State of the root configuration managing the environment.
- Logs and alerts containing environment-specific data or access controls.
- DNS records, queues, buckets, or storage holding private data.

**Potentially shared resources** typically include:

- Organizational identity management systems or SSO services.
- Container registries or artifact repositories with per-repository authorization.
- Centralized secret management systems with per-environment policies.
- CI runner platforms or build systems.
- Centralized logging services receiving data from multiple environments.
- Organization-level DNS zones, if record creation and editing permissions are separated.
- Central network connectivity services or hub networks.
- Centralized policy, inventory, and monitoring tools.

The following table helps frame questions before deciding to share:

| Resource Type | Usually Should Be Separated | Can Be Shared When |
|---|---|---|
| Databases and application data | Each environment has its own database or schema and data | A multi-tenant data service has explicitly designed isolation and controls |
| Compute workloads | Separated per environment | The compute platform has appropriate namespaces, quotas, and isolation policies |
| Networking | Separate segments and rules per environment | A controlled hub/spoke, routing, and firewall design is in place |
| IaC state | Separated by root configuration and environment | A single state should not be shared across environments with different lifecycles or permissions |
| Container registry | Registry can be shared | Repository permissions, tags/digests, and promotion are controlled |
| Secret manager | Service can be shared | Secret paths, keys, roles, and policies are separated per environment |
| Logging | Collection platform can be shared | Tenants, indexes, read permissions, and retention periods are separated |
| CI/CD | Platform can be shared | Credentials, runner permissions, approvals, and deployment targets are isolated |

A shared resource still requires an owner and a change policy. "Shared" does not mean every team has administrative privileges.

## 4. Choosing Isolation Level: Account, Project, Network, or Namespace?

Isolation has multiple levels. The right level depends on data sensitivity, compliance requirements, blast radius, and operational capability.

### Account or subscription separation

Separating accounts, subscriptions, or projects provides a strong boundary for many organizations. It separates:

- IAM permissions and deployment identities.
- Quotas and billing.
- Networks and resources.
- Organizational policies.
- Audit logs and administrative scope.

For example, AWS Organizations can organize separate accounts for development, staging, production, and shared services. Azure can use separate subscriptions; Google Cloud can use separate projects within the same organization or folder.

This increases isolation, but also requires managing more accounts, quotas, network connections, policies, and operational workflows. Teams should standardize account and role provisioning via IaC or a centralized governance platform.

### Network separation

If environments reside in the same account or project, you can separate VPCs/VNets, subnets, route tables, firewall rules, and security groups. Inspect both inbound and outbound paths, including peering, transit gateways, VPNs, private endpoints, and DNS.

Creating separate subnets alone is insufficient if routes still allow development to reach the production database. Network isolation must be verified through rules and actual connectivity tests.

### Cluster or namespace separation

In Kubernetes, namespaces divide workloads and resource names within the same cluster. You can add RBAC, NetworkPolicy, ResourceQuota, LimitRange, admission policies, and per-namespace secret management.

A namespace is not equivalent to the security boundary of an independent cluster. If workloads have differing trust levels or require strong isolation, consider separate clusters or additional isolation measures.

### Choosing level by risk

| Isolation Level | Separation Scope | Appropriate When |
|---|---|---|
| Configuration separation | Variable files, modules, and pipelines | Low-risk test environments sharing administrative authority |
| State separation | Separate backend keys or states | Needing to avoid cross-state operations and separate lifecycles |
| Network separation | VPCs/VNets, subnets, firewalls | Needing to control connection flows between workloads |
| Account/project separation | IAM, quotas, billing, and resource scope | Needing strong permission boundaries and blast-radius limits |
| Cluster or platform separation | Control plane and workloads | High security, compliance, or reliability requirements |

These levels can be combined. For example, production may have its own account, network, state, roles, and cluster; development and testing may share a non-production account while still separating state, namespaces, and data.

## 5. Organizing Shared Resources and Ownership

A common model has a dedicated shared services scope. The platform team owns shared services; each environment consumes those services via published interfaces.

Example:

~~~mermaid
flowchart TB
    SHARED["Shared Services Account"]
    ID["Identity / SSO"]
    REG["Artifact Registry"]
    LOG["Central Logging"]
    HUB["Network Hub"]
    SHARED --> ID
    SHARED --> REG
    SHARED --> LOG
    SHARED --> HUB
    HUB --> DEV["Dev VPC"]
    HUB --> STG["Staging VPC"]
    HUB --> PROD["Prod VPC"]
    REG --> DEV
    REG --> STG
    REG --> PROD
    DEV --> LOG
    STG --> LOG
    PROD --> LOG
~~~

Services such as identity, registries, and logging can be shared, provided access permissions are separated by environment. The network hub requires explicit routes and firewall policies so no unintended paths form between spokes.

A responsibility matrix can be established:

| Resource | Owner | Consumers | Change Permissions |
|---|---|---|---|
| Org-level Identity/SSO | IAM team | Environments | IAM team manages core configuration; environments use issued roles |
| Artifact registry | Platform/build team | Per-environment pipelines | Build team manages repositories; pipelines pull or push per permissions |
| Network hub | Network/platform team | Environment VPCs/VNets | Network team manages routes and connections |
| Log platform | Observability team | Workloads and ops teams | Workloads send logs; read permissions scoped by team and environment |
| Production database | Production service owner team | Authorized production apps | Change permissions restricted to team and production workflow |
| Dev state | Corresponding dev team | Dev pipeline | Only dev identity may write that state |

A resource must have one primary lifecycle management source. Other teams can read outputs or call APIs, but should not declare and manage the same resource across multiple states.

## 6. Isolating State and Backends per Environment

IaC state is critical operational data. If dev and prod share a single state, an apply from the wrong root configuration or identity can affect unintended resources.

With Terraform, separate root configurations or states for environments with different lifecycles and permissions. Example:

~~~text
environments/
├── dev/
│   ├── main.tf
│   └── backend.hcl.example
├── staging/
│   ├── main.tf
│   └── backend.hcl.example
└── prod/
    ├── main.tf
    └── backend.hcl.example
~~~

Each environment has its own backend configuration. Example backend file configuring different keys in the same backend bucket:

~~~hcl
bucket       = "org-iac-state"
key          = "dev/application/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Staging and production configurations use separate keys, or can use separate buckets/accounts/backends depending on authorization and recovery requirements. Sample backend files contain no access keys or secrets; authentication should use roles or workload identity.

Initialize the root configuration with the corresponding backend:

~~~bash
terraform init -backend-config="backend.hcl"
terraform plan -var-file="dev.tfvars"
~~~

The production pipeline must use the production backend, production identity, and production variables. Do not rely on operators remembering to switch workspaces or edit a variable manually before apply.

### Why workspaces are not enough in every case

Terraform workspaces create multiple state instances from the same configuration. This mechanism is useful when instances share permissions, backends, and operational models. However, workspaces do not automatically separate cloud accounts, roles, backend permissions, networks, or approval workflows.

If production needs separate read/write permissions and control processes, design the corresponding backends and identities. Do not use workspace names as the sole security measure.

### Protecting and recovering state

- Enable encryption at rest and in transit.
- Restrict state read permissions since state can contain sensitive data.
- Use locking or concurrency prevention mechanisms.
- Enable versioning and backups according to policy.
- Test recovery procedures.
- Do not commit state or sensitive plan files to Git.
- Log who and which pipelines read or modified state.

## 7. Isolating Accounts and Deployment Identities

Separate cloud accounts do not create real isolation if every pipeline still uses the same administrative access key. Execution identities must be constrained by environment.

One design approach:

- The development role can only deploy to the development account or project.
- The staging role can only deploy to staging.
- The production role can only be used by the production pipeline after approval.
- Roles reading data or artifacts have narrow permissions without resource write access.
- Administrative permissions for shared services belong to the platform team.

CI/CD should use OIDC or workload identity to obtain short-lived credentials when supported by the platform. Avoid storing long-lived access keys in repositories or unprotected pipeline variables.

Example of Terraform receiving a role ARN from environment configuration:

~~~hcl
variable "deployment_role_arn" {
  description = "Role permitted to deploy to this environment"
  type        = string
}

variable "aws_region" {
  description = "Deployment region"
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
~~~

A role ARN is not a secret, yet the permissions granted by the role must be controlled. Actual credentials should be supplied by the pipeline's authentication mechanism, not embedded in provider configurations.

Before apply, the pipeline can verify the current account ID, subscription, or project ID against the expected value. This check catches cases where environment variables are right while the authenticated identity points to a different account.

## 8. Isolating Networks and Intentional Connections

Networking is often an important boundary between environments. A simple design can use separate VPCs/VNets for dev, staging, and prod. If connections to shared services are needed, those connections must be permitted for specific directions and ports.

Example hub-and-spoke topology:

~~~mermaid
flowchart LR
    HUB["Network Hub"]
    DEV["Development VPC"]
    STG["Staging VPC"]
    PROD["Production VPC"]
    REG["Shared Registry"]
    DEV --> HUB
    STG --> HUB
    PROD --> HUB
    HUB --> REG
    DEV -. "No direct route" .- PROD
~~~

Controls to consider:

- Route tables advertise only necessary networks.
- Security groups and firewall rules follow the principle of least privilege.
- Private endpoints for platform services where appropriate.
- DNS resolvers and zone associations are explicitly managed.
- Egress is restricted so workloads cannot freely connect to every network.
- Kubernetes network policies restrict traffic between namespaces.
- Connections from shared services to production are inspected and logged.

Do not allow dev direct access to the production database merely for testing convenience. If sample data is needed, create synthetic datasets or de-identified copies. If production support access is required, use a temporary, approved, audited access workflow.

## 9. Environment-Specific Data, Secrets, and Configurations

Each environment needs data and secrets matching its trust level.

### Data

- Production uses real data under data protection policies.
- Development and testing prioritize synthetic or de-identified data.
- Staging receives approved datasets only if parity testing is required.
- Production backups require dedicated access permissions and retention policies.
- Do not automatically copy production data to less trusted environments.

If staging data needs refreshing, the pipeline should use a controlled export, masking, verification, and import process. Verify that de-identified data no longer contains personally identifiable information or business secrets per organizational requirements.

### Secrets

Secrets should be stored in a secret manager and separated by path, namespace, project, or environment policy. Do not share a database password between dev and prod.

Principles:

- Each environment has its own secrets and keys when lifecycles or access permissions differ.
- Pipelines read only the secrets needed for the current job.
- Prefer short-lived credentials and workload identity.
- Do not put secrets in Git, logs, plans, or unnecessary outputs.
- Maintain rotation and revocation procedures.
- Audit secret reads and changes.
- Do not use production secrets in development.

### Configuration

Values such as endpoints, resource sizes, CIDRs, replica counts, and retention can differ per environment. Pass them via variable files or managed configuration systems, and record the configuration version used for each deployment.

## 10. Promotion from Development to Production

Isolating environments does not mean building a different artifact for each environment. A reliable promotion workflow usually builds an artifact once, tests it, and advances that same identified artifact across environments.

~~~mermaid
flowchart LR
    SRC["Source code commit"] --> BUILD["Build artifact"]
    BUILD --> DIGEST["Attach version and digest"]
    DIGEST --> DEV["Deploy dev"]
    DEV --> TEST["Testing"]
    TEST --> STG["Promote to staging"]
    STG --> ACCEPT["Testing and approval"]
    ACCEPT --> PROD["Promote to production"]
    PROD --> VERIFY["Verify and monitor"]
~~~

For container images, for example, pipelines should reference immutable digests rather than mutable tags that can be overwritten. Development, staging, and production deploy the same digest, while environment parameters such as endpoints, secrets, replicas, and quotas are supplied separately.

A promotion workflow can include:

1. Commit is reviewed and merged.
2. Pipeline builds the artifact and generates a digest.
3. Artifact undergoes security scanning and testing.
4. Deploy to development.
5. Functional and integration tests.
6. Promote the same artifact to staging.
7. Acceptance, performance, or migration tests.
8. Production approval.
9. Deploy the same artifact to production.
10. Monitor health, logs, and metrics post-deployment.

Do not rebuild the application independently for each environment if the goal is to verify the exact same artifact. Rebuilding can produce different contents despite identical source code due to changing dependencies, timestamps, or build environments.

## 11. Per-Environment IaC Configuration While Reusing Modules

One organizational approach is maintaining separate root configurations per environment with shared modules in a separate directory:

~~~text
infrastructure/
├── modules/
│   ├── network-spoke/
│   └── application/
└── environments/
    ├── dev/
    │   ├── main.tf
    │   ├── providers.tf
    │   ├── variables.tf
    │   └── backend.hcl.example
    ├── staging/
    │   ├── main.tf
    │   ├── providers.tf
    │   ├── variables.tf
    │   └── backend.hcl.example
    └── prod/
        ├── main.tf
        ├── providers.tf
        ├── variables.tf
        └── backend.hcl.example
~~~

Each root configuration calls the same module while passing appropriate values. Example:

~~~hcl
module "application" {
  source = "../../modules/application"

  environment   = var.environment
  subnet_ids    = var.application_subnet_ids
  instance_type = var.instance_type
  min_size      = var.min_size
  max_size      = var.max_size
}
~~~

The module does not pick an account or backend based on the environment name. Root configurations and pipelines supply properly scoped providers, backends, variables, and identities.

An environment variable can help set tags and select configurations, but it should not be the sole mechanism isolating production. Account, role, network, and state boundaries must be designed independently.

## 12. Shared Resources Require Usage Contracts

When an environment needs to consume resources managed by another team, define clear consumption terms.

A usage contract should specify:

- Which resource or service is provided.
- Where IDs, endpoints, or identifiers are published.
- Which environments are allowed to use it.
- What read, write, or connection permissions are granted.
- Load limits, quotas, or cost boundaries.
- SLA or support level, if applicable.
- Who is responsible when the shared service experiences an incident.
- Procedures for interface changes or permission revocation.

For example, a shared artifact registry may allow dev and staging pipelines to pull images, while only the build pipeline can push. Production may pull only approved digests. Registry write permissions do not need to be granted to every environment.

For shared logging, workloads only need permission to ship logs to the right tenant or stream. Production log query permissions should be granted separately according to operations teams and audit requirements.

## 13. CI/CD Controls to Prevent Deploying to the Wrong Environment

The pipeline connects code, variables, state, identities, and apply actions. A shared pipeline can serve multiple environments, but each job must explicitly identify its deployment target.

Recommended controls:

**Explicit deployment target.** Jobs receive the environment from protected configuration or validated parameters, rather than inferring it arbitrarily from branch names.

**Separate credentials.** Each environment uses its own role or workload identity. Dev jobs cannot obtain production credentials.

**Separate backends.** Jobs select the right backend and state key before planning. Pipelines can verify account/project and state keys prior to apply.

**Risk-based approvals.** Development can deploy automatically; production requires review and approval per change policies.

**Plan and apply with identical inputs.** Apply the exact approved plan with the same commit and variable set. If inputs or state change, generate a new plan.

**Artifact promotion.** Deploy the same artifact digest across environments. Do not allow production to pull mutable tags without an approval step.

**Audit.** Record commit, approver, execution identity, environment, plan, and verification outcomes.

A pre-apply confirmation step can check:

- Desired environment name.
- Account, subscription, or project ID.
- Region and provider aliases.
- Backend and state key.
- Role or service identity.
- Commit and artifact digest.

If any value mismatches, the pipeline should halt before modifying infrastructure.

## 14. Testing Isolation Levels

Do not conclude environments are isolated based solely on directory structure or account names. Test actual permissions and connectivity paths.

Tests can include:

| Check | Expected Outcome |
|---|---|
| Development job attempts to write production resource | Denied by IAM or policy |
| Production job uses development backend | Detected and halted before apply |
| Dev workload connects to prod database | Denied by network policy or firewall |
| Dev user reads production secret | Unauthorized |
| Production pipeline pulls artifact | Pulls only approved artifacts |
| Shared services module change | Reviewed and tested against consumers |
| Environment state recovery | Restores only the target environment's state |
| Workload log shipping | Lands in right tenant/stream with matching read permissions |

Conditions such as account IDs, backend keys, provider aliases, and environment variables can be checked automatically in pipelines. Network and access checks should be verified via connectivity tests or appropriate policy tests.

## 15. Handling Shared Resources and Wide-Impact Changes

Shared resources can become high-blast-radius points. For instance, changing a network hub, identity provider, registry, or central logging can impact multiple environments.

Before modifying a shared service:

1. Identify consuming environments and workloads.
2. Review backward compatibility of interfaces.
3. Check quotas, load, and service limits.
4. Generate a plan and assess impact.
5. Test changes in a sandbox or representative consumer.
6. Notify and coordinate deployment schedules with relevant teams.
7. Have a rollback or roll-forward plan.
8. Verify each consumer afterward.

If an incompatible change is required, deploy the new interface alongside the old one, migrate consumers incrementally, and then remove the old interface. This reduces the risk of breaking all environments simultaneously.

Application teams should not modify shared resources directly just because they have technical permissions. Changes must go through the resource's owner and workflow.

## 16. Common Pitfalls When Isolating Environments

| Mistake | Consequence | Prevention |
|---|---|---|
| Separating only directories while sharing admin credentials | One environment's pipeline can modify another | Separate roles and least privilege |
| Sharing state between dev and prod | Plan/apply can affect the wrong scope | Separate backends and state per environment |
| Using workspaces as the sole security boundary | Does not separate accounts, roles, or backend permissions | Separate identities, backends, and accounts/projects |
| Allowing dev networks to reach the prod database | Increases data leak or tampering risk | Network segmentation and connection policies |
| Sharing secrets across environments | Secret leak in lower-trust environment impacts production | Separate secrets, rotation, and per-environment policies |
| Copying production data to dev | Exposes sensitive data | Use synthetic or de-identified data |
| Building a different artifact per environment | Hard to prove the same version was tested | Build once and promote by digest |
| Unowned shared services | Uncoordinated changes, difficult incident handling | Assign owners and usage contracts |
| Pipeline guessing the environment | Can deploy to the wrong target | Explicit environment selection and account/backend verification |
| Changing shared resources without checking consumers | Multiple environments fail simultaneously | Compatibility testing and phased rollouts |

## Environment Isolation Design Checklist

- [ ] Each environment has a clear purpose, owner, and resource scope.
- [ ] Dedicated and shared resources are classified.
- [ ] Every resource has a single primary lifecycle management source.
- [ ] Accounts, subscriptions, or projects are separated according to risk level.
- [ ] Networks, routes, firewalls, and DNS allow only necessary connections.
- [ ] State/backends are separated by environment with locking, backups, and access controls.
- [ ] Deployment identities and credentials are separated; short-lived credentials preferred.
- [ ] Secrets, keys, certificates, and data are partitioned by environment.
- [ ] Production data is not copied to lower-trust environments without controls.
- [ ] Artifacts are built, identified by version/digest, and promoted under control.
- [ ] Shared resources have owners, usage contracts, and change workflows.
- [ ] Pipelines verify environment, account, region, role, and backend before apply.
- [ ] Production has review/approval steps per policy.
- [ ] Cross-environment access permissions and connectivity are tested.
- [ ] Recovery plans and post-change verification exist for shared services.

Effective environment isolation starts with defining who owns resources, which environments are allowed to use them, and which boundaries must be verified. When state, identities, networks, data, and pipelines are properly separated, environments can share platform capabilities while bounding blast radius and maintaining safe deployment workflows.
