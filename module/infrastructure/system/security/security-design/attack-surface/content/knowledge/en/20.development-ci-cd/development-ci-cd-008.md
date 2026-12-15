# Infrastructure as code: the attack surface of code-managed infrastructure

**Infrastructure as code (IaC)** is the practice of describing, provisioning, and managing infrastructure using configuration files, source code, and automated pipelines. Instead of manually creating servers, networks, identities, databases, buckets, or policies in a cloud console, teams declare a desired state and use tooling to plan and apply changes. Common ecosystems include Terraform/OpenTofu, AWS CloudFormation/CDK, Azure ARM/Bicep, Google Cloud deployment tooling, Pulumi, and configuration automation tools like Ansible.

IaC makes infrastructure changes reviewable, repeatable, and traceable. However, IaC code can provision access permissions, network paths, and data stores at massive scale. A single bad edit can expose a bucket to the Internet, grant broad administrative permissions, disable logging, write secrets into state, or alter firewalls across multiple environments. Pipelines with apply privileges are also pathways into cloud control planes. If repositories, modules, providers, state backends, or CI identities are compromised, attackers can turn a commit into live infrastructure changes.

In managing the development and CI/CD attack surface, teams must inventory IaC code, dependent modules/providers, state and plan artifacts, pipeline identities, runners, verification policies, approvals, cloud accounts/projects, managed resources, and drift detection processes. The goal is to ensure every infrastructure change originates from trusted sources, is inspected and approved, executes with only required permissions, remains traceable, and can recover per plan.

## How does IaC work?

An IaC workflow typically consists of declarative code, providers or API adapters, state storing mappings between configurations and live resources, plans describing proposed changes, and apply operations sending changes to the platform's control plane.

~~~mermaid
flowchart LR
    DEV[Developer] --> REPO[Version-controlled IaC]
    REPO --> REVIEW[Pull request and review]
    REVIEW --> CI[CI runner]
    CI --> SCAN[Lint, validate, secret and IaC scan]
    SCAN --> POLICY[Policy as code]
    POLICY --> PLAN[Plan / change set]
    PLAN --> APPROVAL[Protected approval]
    APPROVAL --> APPLY[Apply identity]
    APPLY --> CLOUD[Cloud control plane]
    CLOUD --> RESOURCES[Network, compute, data and IAM]
    STATE[(Remote state)] <--> CI
    STATE <--> APPLY
    CLOUD --> DRIFT[Drift detection]
    DRIFT --> REPO
    CI --> EVIDENCE[Logs, artifact and provenance]
    APPLY --> EVIDENCE
~~~

This is a generalized model. CloudFormation change sets, Bicep what-if, Terraform plans, and similar mechanisms differ in detail. What they share is that source code and pipelines can modify live infrastructure, while state/plans and pipeline credentials are sensitive assets requiring protection.

### Key components

- **IaC source:** configuration files, templates, scripts, variables, modules, and policies.
- **Modules/components:** reusable configuration units, either internal or from external registries.
- **Providers/plugins:** components communicating with cloud APIs or target platforms.
- **State:** data mapping configured resources to managed live resources, potentially holding sensitive attributes.
- **Plans/change sets:** descriptions of impending changes, potentially containing sensitive values and infrastructure details.
- **Pipelines/runners:** environments running validation, scanning, planning, approvals, and applies.
- **Identities/credentials:** identities and permissions used by runners to read state or modify cloud resources.
- **Policy as code:** rules blocking or requiring approval for non-compliant configurations.
- **Cloud control plane:** APIs managing resources, IAM, networking, storage, databases, and logging.
- **Drift detection:** comparing actual live state against declared/managed state.

## Why is IaC part of the attack surface?

IaC does not merely describe servers. It can create or alter security boundaries:

- **Identity and access:** IAM roles, service accounts, trust policies, keys, permissions, and workload identities.
- **Network exposure:** VPCs/VNets, routes, firewalls, security groups, load balancers, private endpoints, and DNS.
- **Data protection:** buckets, databases, encryption keys, backups, snapshots, and retention.
- **Logging and monitoring:** audit trails, log sinks, alerts, metrics, and log access permissions.
- **Compute and runtime:** VMs, container clusters, serverless functions, images, metadata services, and bootstrap scripts.
- **Secrets and configuration:** secret managers, parameter stores, environment variables, and deployment configs.
- **Supply chain:** modules, providers, plugins, packages, container images, and external scripts.
- **Change authority:** repository permissions, branch protections, CI workflows, runner identities, and approvals.

An IaC file may look simple, yet applying it can provision numerous linked resources and permissions. Therefore, assessments must trace the ultimate impact across cloud APIs and data rather than merely reading configuration lines in isolation.

## Trust boundaries in IaC workflows

Boundaries to identify:

| Boundary | Data or permissions crossing | Risks |
|---|---|---|
| Developer workstation -> repository | Code, credentials, commits, and reviews | Secrets committed, developer account compromised |
| Repository -> CI runner | Source, workflows, dependencies, and scripts | Untrusted code runs inside privileged runner |
| Runner -> module/provider registry | Plugins, modules, and packages | Dependencies substituted or fetched from spoofed sources |
| Runner -> state backend | State, locks, and credentials | State read/altered, secrets leaked, or state corrupted |
| Plan -> reviewer/approval | Proposed changes and plan artifacts | Reviewers miss impact or plan swapped post-review |
| Apply runner -> cloud control plane | Short-lived identities and API requests | Over-privileged or hijacked pipeline |
| IaC -> provisioner/external program | Shell commands, files, and networks | Unexpected command execution or network calls |
| Cloud control plane -> resources | IAM, networks, storage, and configurations | Public exposure or privilege escalation created |
| Actual cloud state -> drift workflow | Out-of-band resource modifications | Unreviewed configurations or erroneous overwrites |

Do not assume every step in the workflow is equally trustworthy. For instance, a pull request from a fork may contain modified workflows or modules; the runner processing it must not automatically receive production credentials. Similarly, the person able to edit workflows and the person approving applies can create a concentrated control path without separation of duties.

## Repository, module, and provider supply chain

### Protecting IaC repositories

IaC repositories are typically the source of truth for infrastructure. Write access to the repository can equate to proposing changes to production networks, IAM, or data.

Controls:

- Use branch protection and require reviews for deployment branches.
- Require code owners or specialized reviewers for IAM, networking, data, and security policy directories.
- Do not let one individual modify, self-approve, and apply sensitive changes.
- Enable secret scanning and inspect commit history; deleting secrets from files does not invalidate already-leaked secrets.
- Restrict admin permissions, bot tokens, and deploy keys.
- Enforce phishing-resistant MFA for accounts with write or administrative permissions.
- Keep CI workflows within reviewed scope; restrict permissions to edit pipeline files.
- Bind commits, pull requests, reviewers, and releases to deployment evidence.
- Do not use movable branches or tags as sole identifiers for critical releases.

### External modules and providers

Modules can create far more resources and permissions than the caller visibly sees. Providers are code executing inside the runner environment, capable of sending API requests using pipeline credentials. A substituted dependency can directly impact cloud accounts.

Principles:

1. Use only registries or sources trusted and owned by the organization.
2. Pin module versions; for Git sources, prefer immutable commit SHAs over floating branches.
3. Declare controlled provider constraints and commit provider lock files where supported by tooling.
4. Inspect checksums/signatures/provenance per registry and ecosystem capabilities.
5. Review source, release notes, permissions, and bundled scripts before upgrading versions.
6. Scan dependencies and monitor security advisories.
7. Do not load modules/providers from arbitrary URLs supplied via inputs or tickets.
8. Use private registries/mirrors when source control and availability require it.
9. Remove unused dependencies.

With Terraform, `.terraform.lock.hcl` records provider selections and checksums so repeated `init` runs are more consistent; it does not automatically pin every module's version. Modules must be pinned individually by version or source ref. Lock files also do not prove providers are safe; source control and reviewed updates remain essential.

### Provisioners, scripts, and external data sources

Some IaC tools allow running scripts or invoking external programs. In Terraform, `local-exec` and `remote-exec` provisioners can execute commands during apply; external data sources can invoke programs when reading data. These features expand the execution surface:

- Shell commands can be affected by interpolation or untrusted input data.
- Scripts can read environments, credential files, or runner metadata.
- External programs can call networks or cloud APIs outside intended scope.
- Provisioners may be non-idempotent and make actual state unpredictable.
- A module can hide scripts running with pipeline privileges.

Prefer native resources/providers over provisioners whenever possible. If scripts are necessary, review contents, pin dependencies, restrict networks and filesystems, pass parameters safely, avoid interpolating inputs into shell commands, and run on isolated runners. Do not let untrusted PRs execute scripts with production credentials.

## State backend: an asset to protect

State stores information so tools know which resources are managed and their attributes. State can contain internal hostnames, account IDs, network topologies, resource identifiers, user data, connection details, and secrets depending on the provider/resource.

### Why is state sensitive?

- It may contain passwords, tokens, or secrets supplied through resource arguments/data sources.
- It can disclose resource names, subnets, private endpoints, roles, and environment topology.
- If modified, state can cause tools to mis-map resources or propose wrong changes.
- If deleted or rolled back to the wrong version, pipelines may lose safe management capability.
- If multiple workspaces share broad state permissions, readers of one state can view another environment's data.

Attributes marked `sensitive` are typically masked in certain UI outputs, yet values may still exist in state or plans. Do not treat `sensitive` flags as encryption or mechanisms preventing secret storage.

### Protecting remote state

- Use supported remote backends protected with encryption at rest.
- Protect connections with TLS and verify endpoints.
- Grant state read/write permissions per workspace/environment and pipeline identity.
- Separate production state from development via backends, accounts/projects, or appropriate permission boundaries.
- Enable versioning/recovery if supported by the backend and protect historical versions as well.
- Enable locking/concurrency controls to prevent simultaneous writers.
- Monitor accesses, downloads, updates, deletions, and policy changes on state stores.
- Restrict retention and protect backups at the same security level.
- Do not share state files via chat, email, or public artifacts.
- Do not commit state, plan files, or working directories holding caches/credentials into repositories.

State locking prevents certain concurrent updates; it does not authenticate users, encrypt data, or replace backend authorization.

### State recovery

When state is corrupted or altered, do not simply delete state and run apply to "start over." First identify the backend, workspace, last trusted version, cloud changes that occurred, and lingering locks. Follow a reviewed recovery procedure with backups and accountable owners. If live resources changed out-of-band, reconcile/import via official tooling and procedures rather than guessing mappings.

## Plan files and change sets

A plan or change set is evidence of intended changes and serves as input for approval. It can contain sensitive values, resource names, internal addresses, and permission details.

Controls:

- Generate plans from reviewed commits and defined workspaces/environments.
- Store plan artifacts in locations with ACLs, encryption, retention, and auditing.
- Do not post full plan JSON to public logs or PR comments if secrets/resource details may appear.
- Review creates, updates, replacements, deletes, IAM changes, network exposure, and data policies.
- Require separate approvals for production and high-impact changes.
- Bind approvals to exact commits, states/workspaces, input variables, policy results, and plan artifacts.
- Protect artifact integrity between plan and apply.
- Set plan expirations; regenerate if code, state, or environmental conditions changed.
- Do not apply stale plans simply because they were previously approved.

With Terraform, saved plans can hold sensitive data and require protection similar to state. Commands outputting plans as JSON can also expose values. Redact before sharing, and do not assume `sensitive` fields are stripped from artifacts.

## CI/CD identities and cloud permissions

Pipelines typically need to read state, query cloud APIs to generate plans, and create/modify/delete resources during apply. Using one long-lived administrative credential for every step lets any compromised workflow or dependency wield equivalent privileges.

### Separating permissions by stage

| Stage | Appropriate permissions | Permissions to avoid |
|---|---|---|
| Lint/format | Read repository and run local tools | Cloud credentials |
| Validate/unit test | Read code, pinned dependencies, and fixtures | Cloud write permissions or reading production state |
| IaC security scan | Read configs and suitably redacted plans | Unnecessary production secrets |
| Plan | Read permissions for needed resources/APIs and matching state | Broad apply permissions if unnecessary |
| Apply | Permissions to modify assigned account/project and resource scope | Unrestricted organization-wide admin privileges |
| Drift detection | Read live state and state backend | Permissions to auto-remediate all resources if workflow only reports |
| Break-glass | Incident-bound, time-limited emergency permissions | Routine usage or unaudited credentials |

Some providers require supplemental read permissions to generate plans; determine requirements against actual APIs. Apply roles should be issued per environment and workload. Where supported by platforms, use workload identity federation/OIDC to issue short-lived tokens instead of static access keys.

### Constraining OIDC federation trust

OIDC alone does not make pipelines safe. Trust policies must bind issuer, audience, and claims such as repository, organization, branch/tag, workflow, or protected environment per platform capabilities. Do not let any workflow or branch in the organization exchange tokens for a production role. Token permissions must be restricted by account/project and purpose.

### Runner isolation

- Prefer ephemeral runners or cleanly recreated runners between jobs.
- Do not share workspaces where artifacts or credentials of other jobs could be read.
- Separate production apply runners from runners processing untrusted PRs.
- Restrict outbound network access to provider/registry requirements.
- Do not run privileged jobs in Docker/container modes holding unnecessary host privileges.
- Purge workspaces, credential caches, and temporary files after jobs.
- Restrict permissions of the runner service account on the runner machine itself.
- Record image/versions of runners and toolchains.

Pull requests from forks or untrusted contributors can modify workflows, scripts, and modules. Do not grant production secrets or cloud write identities to jobs executing unreviewed code.

## Secure pipeline: plan, review, and apply

A pipeline can be organized in this sequence:

1. Verify commit origin, branch protection, and reviewers.
2. Run formatting, syntax validation, and module unit tests.
3. Scan for secrets, dependencies, IaC misconfigurations, and licenses per policy.
4. Initialize providers/modules from pinned sources and verify locks/checksums.
5. Generate plan using an appropriately scoped identity.
6. Run policy-as-code against source and plan.
7. Display a redacted change summary for reviewer assessment.
8. Require approvals suited to the environment and risk level.
9. Apply the exact approved plan artifact using a scoped identity.
10. Verify post-deploy status, audit events, security posture, and drift.

~~~mermaid
flowchart TD
    PR[Pull request] --> TRUST{Trusted source and protected branch?}
    TRUST -->|No| SAFE[Unprivileged validation only]
    TRUST -->|Yes| CHECK[Format, validate, tests and scans]
    SAFE --> CHECK
    CHECK -->|Fail| BLOCK[Block and report]
    CHECK -->|Pass| PLAN[Plan with read-scoped identity]
    PLAN --> POLICY[Policy evaluation]
    POLICY -->|Deny| BLOCK
    POLICY -->|Pass| REVIEW[Review exact change summary]
    REVIEW --> APPROVE{Required approval?}
    APPROVE -->|No| BLOCK
    APPROVE -->|Yes| APPLY[Apply approved artifact]
    APPLY --> VERIFY[Post-deploy verification and audit]
    VERIFY --> DRIFT[Drift and exposure monitoring]
~~~

Pipelines should not rely on a single scan command. Formatting/validation catches syntax or structural defects; IaC scanners spot risky patterns; policy-as-code enforces organizational requirements; human review evaluates context and impact; post-deploy checks verify live state.

## Policy as code and guardrails

Policy-as-code turns security requirements into automated rules evaluating source or plans. Examples:

- Do not create public storage without an approved exception.
- Do not open SSH/RDP or management ports to the Internet.
- Do not grant wildcard admin permissions to regular workloads.
- Production databases must enable encryption, backups, and appropriate auditing.
- Internet-facing workloads require TLS and logging.
- Do not allow production resources to use unapproved images or modules.
- Do not allow IAM trust policy or key policy edits without specialized reviewers.
- Do not allow disabling logging, encryption, or public access blocks without exceptions.

Policies should:

- Have owners, versions, and test cases.
- Have clear deny rules for prohibited configurations.
- Have exceptions tied to tickets, approvers, scopes, and expiries.
- Apply consistently across source scans, plan reviews, and post-deploy controls where appropriate.
- Avoid excessive false positives that drive teams to bypass checks.
- Provide clear deny reasons and actionable remediation.
- Have update workflows when platforms or requirements evolve.

Policy scans do not prove the whole system is safe. A properly configured resource can still be accessed via IAM, network paths, or another application. Combine policies with architecture and runtime monitoring.

## Secure-by-default for cloud resources

### Identity and permissions

- Create dedicated roles per service and environment.
- Use specific action/resource scopes instead of wildcards.
- Restrict trust relationships and assume-role conditions.
- Avoid long-lived access keys; prefer workload identities.
- Do not grant workloads permissions to create roles, policies, or credentials unnecessarily.
- Separate identity administration permissions from application deployment permissions.
- Control service account tokens and metadata endpoints.

### Networking

- Private by default; expose public endpoints only with justification and owners.
- Configure security groups/firewalls by specific source, destination, and port.
- Restrict management ports and unnecessary egress.
- Separate subnets/zones and environments by trust boundary.
- Inspect routes, peering, transit gateways, NAT, and private endpoints.
- Do not assume private subnets are unreachable.
- Protect DNS, load balancers, ingress, and API gateways.

### Storage and databases

- Block public access by default.
- Enable encryption at rest and TLS in transit.
- Use KMS keys and key policies aligned with data classification.
- Enable versioning/backups/retention where needed and restrict delete permissions.
- Do not store secrets in user data, tags, outputs, or logs.
- Scope bucket/container/database permissions per workload.
- Separate backup identities from runtime identities.

### Logging and recovery

- Enable audit logs for critical control plane and data accesses.
- Ship logs to independent storage with restricted edit/delete permissions.
- Configure retention and alerts for IAM/network/storage changes.
- Test backup restores, key recovery, and disaster recovery.
- Never grant pipelines permission to disable or delete evidence without guardrails.

## Terraform example: creating a private bucket and enforcing TLS

The example below illustrates a bucket storing internal artifacts. It enables public access blocking, versioning, encryption at rest, and a policy denying non-TLS requests.

~~~hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "org-prod-build-artifacts-example"

  # Do not enable force_destroy for production buckets.
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket                  = aws_s3_bucket.artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_policy" "require_tls" {
  bucket = aws_s3_bucket.artifacts.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource = [
        aws_s3_bucket.artifacts.arn,
        "${aws_s3_bucket.artifacts.arn}/*"
      ]
      Condition = {
        Bool = {
          "aws:SecureTransport" = "false"
        }
      }
    }]
  })
}
~~~

This is an illustrative configuration example; check AWS provider versions, naming conventions, ownership, logging, lifecycle/retention, and organizational encryption requirements. For sensitive data, customer-managed KMS keys, key policies, access logging, or Object Lock may be required. Bucket policies are only one layer; IAM identity policies, organization policies, access points, and account settings can still affect access permissions. Do not put real data or secrets in bucket names, tags, or outputs.

## Secrets in IaC and runtime configurations

IaC often needs to reference secrets to create integrations, databases, or services. How secrets enter configurations determines where they persist.

Avoid:

- Hardcoding passwords, tokens, API keys, or private keys in `.tf`, YAML, JSON, templates, or scripts.
- Placing secrets in default variables, committed `tfvars`, outputs, or tags.
- Passing secrets via command-line arguments where process lists or logs might expose them.
- Printing environments or full plans for debugging.
- Storing secrets in user data or cloud-init if readable from metadata/configs.
- Using data sources to pull plaintext secrets into Terraform state unnecessarily.
- Reusing the same secret across multiple accounts, services, and environments.

Prefer:

- Creating secrets inside secret managers or dedicated key management systems.
- Using IaC to create policies/references so workloads retrieve secrets at runtime.
- Using workload identities for workloads to authenticate against secret managers.
- Separating permissions to create/rotate secrets from permissions to read secrets.
- Scoping secrets by environment and workload.
- Enabling access auditing, rotation, and revocation.
- Inspecting state/plans/logs prior to sharing or archiving.

Terraform's `sensitive` field masks values in certain outputs, but does not guarantee secrets stay out of state or plans. Ephemeral/write-only features can reduce storing values in state for supported resources and versions; verify exact resource/provider semantics. They do not replace secret managers and state access controls.

## Environment separation and blast radius

Do not use a single state, credential, or cloud account for all environments if doing so expands blast radius.

Separate by:

- Development, test, staging, and production.
- Cloud account/subscription/project.
- State backend and workspace.
- Apply identity and secret namespace.
- Network boundary and data classification.
- Approval policies and accountable owners.
- Logging, backups, and key management.

Terraform workspaces can help manage multiple configuration instances, but do not create security boundaries if all workspaces share backend credentials, cloud roles, or state read permissions. When strong isolation is required, use separate backends/accounts/projects and identity policies.

## Drift detection and out-of-band changes

Drift is divergence between managed configuration and actual live state. Drift can arise from manual operations, auto-scaling, cloud provider default changes, incident response, or another pipeline.

Risks:

- Actual configurations are more public than source code.
- Operators alter IAM or firewalls outside review.
- Subsequent pipeline applies overwrite emergency changes.
- State fails to reflect live resources.
- Attackers alter cloud resources via console/API, bypassing repository reviews.

Controls:

- Run scheduled drift detection using read-only identities.
- Alert on changes to IAM, networking, storage, logging, and keys.
- Classify drift: authorized change, out-of-process change, or indicator of compromise.
- Do not auto-apply all drift without understanding root causes.
- For emergency changes, document incident/change records and bring final state back into IaC after review.
- Use cloud audit logs to identify actor, API action, and timestamp.
- Reconcile state and resources through controlled procedures.

Drift detection sees only resources and attributes readable by the tool/provider. Combine with cloud configuration monitoring and audit trails to detect out-of-state changes.

## Destructive changes, rollbacks, and recovery

IaC can delete resources or replace resources when immutable attributes change. A single plan can contain numerous delete/create operations; reviewers must identify data loss and downtime impacts.

Controls:

- Carefully inspect resource replacements and deletions in plans.
- Use deletion protection, retention, or lifecycle guardrails for critical resources.
- Do not treat `prevent_destroy` or similar flags as absolute security boundaries; anyone able to edit configs can remove the guardrail.
- Back up/restore and test recovery prior to high-risk changes.
- Require extra approvals for databases, keys, core networking, and logging.
- Establish maintenance windows and communication plans.
- Prepare forward-fix or restore plans; do not assume applies can automatically roll back.
- Post-apply, verify health, data integrity, access policies, and audits.

An IaC apply can partially succeed before failing. Identify which resources changed and their state status before re-running or reverting. Never delete state or run `destroy` to handle poorly understood errors.

## IaC testing and security scanning

A strong verification pipeline has multiple layers:

| Inspection layer | Examples | Limitations |
|---|---|---|
| Format/lint | Formatters, linters, naming rules | Does not prove configurations are safe |
| Syntax/validate | Template parsing, provider schema validation | Does not verify full permissions or runtime behavior |
| Unit/module tests | Input/output checks, resource contracts | Requires meaningful fixtures and assertions |
| Static IaC scan | Public storage, wildcard IAM, unencrypted DBs | Can miss context or produce false positives |
| Secret scan | Secrets in source/history/configs | Cannot guarantee catching all runtime secrets |
| Dependency scan | Provider/module versions and advisories | Does not prove artifact origin is trusted |
| Policy-as-code | Organizational/security rules | Must be tested, owned, and support exceptions |
| Plan review | Proposed live impact | Depends on plan quality and reviewers |
| Integration/post-deploy | Live resource and access path checks | Requires scoped testing and read-only permissions |
| Drift/config monitoring | Runtime divergence from IaC | May miss unmanaged resources |

### Critical test cases

- Buckets/storage cannot be accessed publicly outside policy.
- Security groups/firewalls do not open management ports to the entire Internet.
- IAM roles lack wildcard admin outside approved exceptions.
- Databases enable encryption, backups, and network restrictions per classification.
- Logs/audits cannot be deleted or disabled by regular workloads.
- Secrets are absent from source, public plan artifacts, or pipeline logs.
- Pipelines from untrusted PRs cannot obtain cloud production credentials.
- Applies alter only in-scope accounts/projects and resources.
- Plan artifacts remain unaltered between approval and apply.
- Drift in IAM/networking/storage triggers alerts.
- Destructive changes have approvals and recovery evidence.

Do not rely solely on scanner results. For critical resources, verify via read-only API queries post-deployment and validate actual access paths.

## Designing an IaC inventory

Every stack or module needs a record identifying owners, permissions, and deployment impact.

| Field | Information to record |
|---|---|
| IaC stack ID | Identifier of stack, root module, or deployment unit |
| Repository/path | Repository, folder, and source reference |
| Owner | Responsible team and reviewers |
| Toolchain | IaC tool, version, providers, and plugins |
| Modules/dependencies | Registry/source, version, commit/checksum, and owners |
| Environment | Account, subscription, project, region, and workspace |
| State backend | Backend reference, encryption, locking, versioning, and access policy |
| Plan artifact | Storage, retention, integrity, and approval reference |
| CI workflow | Workflow ID, runner pool, trigger, and protected environment |
| Pipeline identity | OIDC subject/audience, role, and permission scope |
| Apply authority | Who/what conditions permit apply and separation of duties |
| Resource scope | IAM, networking, compute, data, keys, logs, and backups |
| Secret handling | Secret manager references, runtime delivery, and rotation |
| Policy/scanning | Rule sets, scanners, exceptions, and last results |
| Drift monitoring | Cadence, read identity, alerts, and owners |
| Recovery | Backups, restores, state recovery, and rollback/forward-fix plans |
| Evidence/lifecycle | Commits, approvals, apply records, tests, status, and review date |

Do not store raw secret values, raw state, or unredacted plans in the inventory. Use references to appropriately access-controlled backends and artifact stores.

## Infrastructure as code discovery and assessment workflow

### 1. Define IaC scope

List repositories, stacks, root modules, templates, toolchains, environments, cloud accounts/projects, owners, and managed resources. Include shared modules, providers, scripts, state backends, pipelines, and policy systems.

### 2. Trace dependencies and supply chain

Determine where modules/providers come from, whether versions/refs are pinned, whether lock files are committed, whether checksums/provenance are checked, and who can publish dependencies. Review provisioners, external data sources, and pipeline scripts.

### 3. Assess state, plans, and secrets

Identify state backends, read/write permissions, encryption, TLS, locking, versioning, backups, and audits. Check for secrets in source, variables, state, plans, logs, outputs, and artifacts. Do not download or copy sensitive state outside authorized boundaries.

### 4. Assess pipeline identities and runners

Check triggers, branch protection, fork PRs, runner isolation, OIDC trusts, token lifetimes, cloud roles, and separation between plan/apply. Verify workflows do not hand production credentials to unreviewed code.

### 5. Assess plans, approvals, and policies

Check that plan artifacts bind to commits/environments, reviewers can see creates/updates/deletes/replacements, and policies block public exposure, wildcard permissions, and encryption/logging downgrades. Review exceptions and expiries.

### 6. Assess resources and blast radius

Trace impacts on IAM, networking, storage, databases, keys, compute, logging, backups, and runtime. Inspect environment isolation, permission boundaries, resource deletions, and reachability from the Internet or other workloads.

### 7. Test and observe

Use sandboxes or non-applying plans. Verify scanners/policies, artifact integrity, permission denials, state access, drift alerts, and post-deploy queries. Test malformed inputs or dependencies in isolated runners; never apply destructive changes to production.

### 8. Document, prioritize, and update inventory

Record stacks, sources, dependencies, states, plans, identities, runners, policies, resources, owners, evidence, and priorities. Track remediation and update whenever toolchains, providers, modules, pipelines, cloud accounts, or permissions change.

## Example: Terraform pipeline deploying production storage

An application team uses Terraform to provision storage buckets holding build artifacts. The repository enforces branch protection; CI runs formatting, validation, secret scanning, and IaC scanning for every pull request. Pull requests from forks run checks without cloud credentials. After review, the pipeline uses a read-only identity to generate a plan. Policies check public access, encryption, and TLS. The plan artifact is stored in a protected artifact store, and approval binds to the commit and environment.

Once approved, the apply job runs on an ephemeral runner inside a protected environment. The job obtains a short-lived token via OIDC with a subject restricted to the permitted repository, branch, and workflow; the role holds only required permissions in the production account. Post-apply, the pipeline verifies bucket policies, encryption, versioning, and audit events. A scheduled drift job holds read-only permissions and alerts on out-of-repository changes.

| Scenario | Expected outcome |
|---|---|
| Fork PR edits workflow to steal secrets | Job has no production secrets or cloud write identity |
| Module source uses an unpinned branch | Review/policy requires pinning version or commit |
| Plan proposes a public bucket | Policy blocks prior to approval |
| Plan artifact altered post-review | Integrity/binding check fails |
| Apply token requests another account | Trust policy rejects |
| Regular user reads production state | Backend authorization denies |
| Cloud console alters public access out-of-IaC | Drift/config monitoring alerts |
| Critical resource proposed for destruction | Supplemental approval and recovery review required |

This example shows securing IaC requires combining repositories, dependencies, state, CI identities, plan artifacts, approvals, cloud policies, and drift monitoring. A single layer is insufficient to protect the full chain.

## Prioritizing infrastructure as code risks

Factors to consider when ranking:

- Who can modify repositories, workflows, module registries, and provider sources?
- Which production permissions, secrets, or state can runners read?
- Which secrets or infrastructure details could state/plans contain?
- Which accounts/projects can apply identities modify, and do wildcards exist?
- Are modules/providers pinned by version and trusted source?
- Are plan artifacts protected and bound to approvals?
- Are there public resources, IAM wildcards, or logging/encryption downgrades?
- Can scripts/provisioners or external programs run with runner privileges?
- Are drift monitoring and cloud audit logs enabled?
- Can changes delete data, keys, backups, or network boundaries?

| Priority | Indicative signs | Actions |
|---|---|---|
| Critical | Compromised pipeline/credentials with production admin; exposed state/secrets; IaC opening sensitive data publicly | Revoke identities/sessions, block affected applies, investigate cloud audits, remediate exposure |
| High | Overly broad apply roles, untrusted dependencies, untrusted PRs holding credentials, or approvals unbound to plans | Separate permissions, isolate runners, pin dependencies, protect artifacts |
| Medium | Incomplete drift detection, scan coverage, state recovery, policy exceptions, or reviews | Complete guardrails, audits, and time-bound processes |
| Low | Repositories, dependencies, state, identities, and applies have clear owners, policies, and evidence | Maintain reviews and periodic updates |

Effective priority depends on managed resources, pipeline privileges, data, accessibility, and change impact. A shared module used across multiple production accounts can have a larger blast radius than a standalone stack despite fewer lines of code.

## Testing and verification after remediation

Tests should prove the entire chain from commit to live resources:

- Branch protection and code owners are enforced for sensitive changes.
- Providers/modules are pinned and fetched from approved sources.
- Lock files/checksums are verified per toolchain.
- Secret scans catch fixture secrets and pipelines never print secrets.
- State backends enforce encryption, TLS, access control, locking, and auditing.
- Fork PRs cannot access cloud production credentials.
- OIDC trust restricts repository, branch/workflow/environment, and audience.
- Plan roles cannot apply changes beyond granted permissions.
- Apply roles affect only the exact account/project/resource scope.
- Plan artifacts cannot be swapped post-approval undetected.
- Policies block public storage, wildcard admins, and logging/encryption downgrades.
- Provisioners/scripts do not accept untrusted inputs or excessive runner privileges.
- Drift changes raise alerts with actor/source in audit logs.
- Destructive changes require approvals and recovery evidence.
- Post-deploy checks validate encryption, network exposure, IAM, logging, and backups.
- State recovery is rehearsed using copies in test environments.

Use sandboxes or plan-only modes for testing. Never run apply/destroy or deliberately expose public resources in production to prove scanners. When testing permissions, use test roles and owned synthetic resources.

## Maintaining the IaC inventory across the lifecycle

The IaC attack surface evolves whenever resources, modules, providers, pipelines, or cloud accounts are added. Update the inventory when:

- Adding repositories, root modules, templates, or deployment stacks.
- Changing IaC tools, providers, modules, plugins, or versions.
- Changing source registries, Git refs, lock files, or signing/provenance policies.
- Changing state backends, workspaces, encryption, locking, or permissions.
- Changing plan artifact stores, approval flows, or protected environments.
- Changing runner images, networks, isolation, or credential delivery.
- Changing OIDC trusts, cloud roles, permission boundaries, or apply scopes.
- Adding IAM, networking, storage, database, key, logging, or backup resources.
- Changing policy-as-code, scanners, exceptions, or drift cadences.
- Detecting secret leaks, unauthorized applies, dependency compromise, or drift.

Integrate IaC scans, secret scans, dependency reviews, policy checks, and plan reviews into CI/CD. Periodically review permissions across repositories, registries, runners, and state backends. When retiring stacks, determine which resources to retain/delete, back up state and data, revoke identities, purge artifacts per retention, and verify no pipelines or roles remain capable of applying.

Useful metrics include percentage of stacks with owners, percentage of pinned providers/modules, count of state backends lacking encryption/locking, count of secrets detected in repos/plans, percentage of applies using short-lived identities, percentage of production applies with approvals, count of overdue policy exceptions, mean time to detect drift, and percentage of passing post-deploy security checks.

## Common misconceptions

- **IaC is just configuration files.** IaC also encompasses providers/plugins, modules, scripts, state, plans, pipeline identities, and cloud APIs.
- **Reviewed source code guarantees safe applies.** Dependencies, state, runners, input variables, and live environments can still change.
- **The `sensitive` flag protects secrets from state.** It typically masks only certain outputs; values can still persist in state or plans.
- **State locking protects state from attackers.** Locks only coordinate concurrent writers; encryption, authorization, auditing, and recovery are still required.
- **Plan artifacts can be posted publicly because they are just diffs.** Plans can contain secrets and topology/resource details.
- **Pinning modules/providers guarantees trust.** Version pinning improves repeatability, not the safety of the publishing origin.
- **OIDC federation eliminates all credential risks.** Broad trust policies can still issue production tokens to untrusted workflows.
- **PR validation can share production runners.** PR code can execute scripts/providers; isolate runners and withhold sensitive credentials.
- **Read-only plan roles carry no risk.** They can still read state, metadata, or secrets if permissions are overly broad.
- **Drift should always be auto-applied to bring cloud back to code.** Drift may be an emergency fix or indicator of compromise; identify root cause first.
- **`prevent_destroy` guarantees resources cannot be deleted.** Anyone able to edit IaC or alter policies can remove the guardrail; require approvals and cloud-side protections.
- **IaC scanner PASS means the cloud is safe.** Scanners miss runtime paths, identity mappings, data, and out-of-state modifications.
- **Rollbacks always restore infrastructure.** Applies can partially succeed, and certain data deletion operations are irreversible.

## Self-check questions

1. What components beyond config files form the IaC attack surface?
2. Why are modules/providers part of the software supply chain?
3. What information can state and plans disclose?
4. What protective limitations does Terraform's `sensitive` flag have?
5. Distinguish plan and apply permissions; why must they be separated?
6. Which attributes must OIDC trust policies restrict?
7. Why should PRs from forks not receive production credentials?
8. What risky configurations can policy-as-code block?
9. How does drift detection differ from post-deploy security monitoring?
10. Why do IaC rollbacks not always restore prior state?

## Conclusion

Infrastructure as code turns infrastructure changes into reviewable, automated software changes while bringing repositories, dependencies, state, plans, runners, and CI identities into the attack surface. Secure management requires protecting the module/provider supply chain, state, and plans; separating plan/apply privileges; using short-lived workload identities; isolating runners; evaluating policies before apply; restricting resource permissions and exposure; and monitoring drift and audits post-deployment. Owned inventories, approvals bound to exact artifacts, and tested recovery procedures limit blast radius when code or pipelines are abused.
