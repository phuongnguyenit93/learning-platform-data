# Purpose of Use of Non-human Accounts: Why Machine Accounts Exist and How They Must Be Bounded

The **purpose of use** of a **non-human account** is the **specific technical or business task that a non-human account/identity is created to perform**, along with the **consuming workload, target systems, permitted actions, resource scope, owner, trigger conditions, and endpoint**. It is the basis on which an organization decides **whether an account should be created, which identity type to use, which permissions to grant, how to monitor it, and when to revoke it**.

For example, the `report-sync` system must write summary reports to an organizational unit's API every night. A valid non-human account can receive **short-lived credentials** and perform strictly the `reports.write` action on `org-17`. That purpose does **not** justify `tenant.admin`, exporting all customer data, or reusing the same credential across development and production.

Another example: a CI/CD pipeline needs to deploy a new release to the `orders` namespace. An appropriate purpose is **deploying approved applications within a predefined scope**, not "administering the entire cluster whenever needed." When the purpose is vague, organizations struggle to spot excess permissions, shared accounts, residual credentials, and out-of-scope behavior after staff or architectural changes.

This lesson belongs to the **Non-human account** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module explores **Joiner–Mover–Leaver (JML)** identity lifecycle management—from verification, account creation, and permission grants to review and revocation on role changes—connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. For machine accounts, the application/service lifecycle is the primary axis; human JML still applies via **owners, approvers, and credential administration rights**.

After studying this lesson, you will be able to classify purposes for using non-human accounts; write a verifiable *purpose statement*; map purpose to least privilege and authentication methods; recognize misuses like automating via employee accounts, sharing keys, and standing admin; and design workflows for verification, monitoring, purpose changes, ownership transfer, and decommissioning.

> **Core principle:** Every non-human account should have a **defined purpose, authorized workload, accountable owner, least-privilege scope, and controllable lifecycle**. "For convenience" or "in case it's needed" is never a sufficient purpose description to grant broad privileges.

## 1. What Is a Non-human Account?

A **non-human account (NHA)** is a technical account that does not directly represent an employee logging in interactively for daily work. It is typically used by a **service, application, job, robot, agent, pipeline, or system** to authenticate and execute automated operations.

Common forms:

| Form | Example | Characteristics |
| --- | --- | --- |
| **OS service account** | Account running daemon/scheduled task | Tied to a process on a host or domain |
| **Database service user** | `order_ingest` | Logs into a database to read/write schemas |
| **Application/service principal** | Principal in cloud/IdP | Can call APIs with application permissions |
| **OAuth client** | `billing-batch-client` | Recognized by authorization server via `client_id` and appropriate auth method |
| **Cloud managed/workload identity** | Identity attached to resource/runtime | Workload obtains credentials via the platform |
| **Kubernetes ServiceAccount** | `orders/order-worker` | Identity for pods/workloads in Kubernetes |
| **CI/CD deployment identity** | `deploy-orders-prod` | Automates builds, releases, or deployments |
| **SaaS integration/robot account** | Bot syncing CRM | Integrates where apps lack dedicated machine principals |
| **Monitoring/backup identity** | `metrics-collector`, `backup-reader` | Collects signals, performs backups and restores |

**There is no single uniform technology named "non-human account"** across all platforms. In one place it is an account, in another a principal, in another a service identity or trust between a workload and a token issuer.

### 1.1. Distinguishing Five Frequently Mixed Objects

| Object | Question Answered | Example |
| --- | --- | --- |
| **Workload** | Which software/job needs to execute? | `report-sync` |
| **Identity/principal** | Who does the system identify as calling the API? | `spn-report-sync-prod` |
| **Account** | Login or representative object at the target? | `reporting-db-svc` |
| **Credential/trust** | How does the workload prove its identity? | Managed identity, cert, secret, workload federation |
| **Grant/entitlement** | What is the principal permitted to do? | `reports.write` on `org-17` |

One workload may use multiple principals: a Kubernetes ServiceAccount to call the cluster API, a cloud principal to read object storage, and a DB account to write data. One principal may also hold multiple active credentials during rotation.

**Purpose of use attaches primarily to the workload and its task**, and only then maps to principals, credentials, permissions, and resources. Looking solely at the name `svc-prod` reveals nothing about actual purpose.

### 1.2. Differences from User Accounts

Humans have HR relationships, job titles, and role-based permissions. Workloads have **service catalogs, owners, environments, deployment schedules, dependencies, and application lifecycles**.

Non-human accounts must never become a way to **bypass MFA, evade SoD, or hide who initiated an action**. A human using a script logged into a machine account to approve transactions for themselves must still remain subject to required business authorization checks.

## 2. Purpose of Use Is a Security Boundary, Not Just a Description Field

A complete purpose must answer:

1. **Which workload** uses the identity and where is it deployed?
2. **Which task** is authorized: reading data, writing reports, emitting events, backing up, or deploying?
3. **Which resources** are targets: APIs, buckets, tenants, namespaces, databases, secret paths?
4. **Which actions** are allowed, and which actions must be blocked?
5. **When** is it used: continuously, on schedule, during a change window, or only during incidents?
6. **Who is accountable** for the workload's operations and permissions?
7. **Which authentication method** is used, with what credential/trust scope and lifetime?
8. **How to verify** proper operation, detect scope drift, and revoke when no longer needed?

Comparison examples:

| Vague Description | Governable Purpose Description |
| --- | --- |
| "Account for automation" | "Worker `invoice-export-prod` reads only finalized invoices in `org-17` daily at 01:00 and writes output to a designated bucket" |
| "CRM robot" | "Syncs approved contacts from CRM tenant A to helpdesk tenant A; cannot delete contacts or export other tenants" |
| "Admin for deploy" | "Pipeline deploys approved artifacts to namespace `orders` in production; cannot modify IAM, cluster-wide RBAC, or off-namespace secrets" |
| "Backup account" | "Backup agent reads source data only, writing to a controlled backup repository; cannot delete backups" |
| "Emergency account" | "Recovery identity used to restore the IdP when SSO is unavailable, per runbook, dual control, and post-review" |

**Vague purpose leads to vague permissions.** When a principal receives admin "just in case," organizations struggle to tell which permissions are truly excessive.

## 3. Common Legitimate Purposes

A non-human account may serve many categories of needs, yet **each category needs different provisioning and monitoring**.

| Purpose Category | Typical Workload | Common Needed Permissions | Mistakes to Avoid |
| --- | --- | --- | --- |
| **Service-to-service API** | Backend calling backend | Specific API scopes/permissions | Using an admin token for all endpoints |
| **Batch/data processing** | ETL, nightly jobs | Read source, write target per dataset | Reading entire database for convenience |
| **SaaS integration** | CRM → ticketing | Sync rights for exact objects/tenants | Using an MFA-enabled employee account |
| **CI/CD and deployment** | Build/release runners | Push artifacts, deploy specific environment | One global-admin key for dev and prod |
| **Monitoring/observability** | Metrics/log collectors | Scoped read on metrics/logs | Granting production config edit rights |
| **Backup/restore** | Backup agents, restore workers | Read data/write backups; separate restore workflow | Giving backup account permission to delete all copies |
| **Infrastructure automation** | IaC provisioning, config agents | Create/update approved resources | Unbounded, unreviewed admin |
| **Scheduled maintenance** | Cleanup/rotation jobs | Specific time-bound operations | Scanning/deleting across tenants without guardrails |
| **Event/message processing** | Consumers/producers | Publish/consume named topics | Administering all topics |
| **Security automation** | Key rotation, responders | Block/rotate exact targets, audited | Self-approval and hiding logs |
| **Emergency/recovery** | Break-glass automation | Time-bound high privilege, compensating controls | Turning emergency access into standing access |
| **UI robot (RPA)** | Bot driving legacy apps | Narrow process rights and attribution | Shared ownerless accounts |

Not all of these purposes require **a new account type**. For instance, cloud managed identities can replace service passwords; workload federation can reduce reliance on static client secrets.

### 3.1. Valid Purpose, Unsuitable Technical Implementation

A job with a valid data-sync task running under an **employee's username/password** carries risks:
- Dependence on the person and password/MFA resets.
- Difficulty telling whether actions were automated or human-driven.
- Leaver breaks the job or leaves previously known credentials behind.
- Potentially carries far broader permissions than the job needs.

A better option is usually a **dedicated service/workload principal**, clear owner, appropriate credential or federation, and bounded entitlements.

## 4. Purpose 1 — Service-to-Service Communication

In microservices architectures, service A must call service B's API to read or write data.

Example:

```text
order-api
    |
    |  POST /inventory/reservations
    |  principal: order-reservation-prod
    |  action: inventory.reserve
    |  scope: region-vn
    v
inventory-api
```

A valid purpose statement:

> Workload `order-api` is permitted to call `inventory.reserve` on the Inventory API in production, with order ID and tenant verified by the backend; it may not alter inventory prices or Inventory administrative permissions.

**Security notes:**
- Authenticate the **exact workload**, never sharing one API key across all services.
- Constrain token `audience`, `issuer`, resources, and actions.
- If using mTLS, still enforce **authorization** per action/resource; a valid certificate does not authorize every endpoint.
- Use short-lived credentials or managed/federated identities where supported.
- If the API serves a human user's request, check **user permissions** in business logic, not just backend permissions.

### 4.1. Acting on Behalf of a User: *Confused Deputy*

Suppose `report-api` holds app-only permission to read all reports for backend aggregation. User Binh is permitted to view only `org-17`, yet calls:

```text
GET /reports?tenant=org-99
```

If the backend checks only the **service principal's** token without verifying Binh has access to `org-99`, the app becomes a *confused deputy*: using broad machine rights to execute an action forbidden to the user.

Distinguish:
- **Client/workload authorization:** which backend may call the service?
- **End-user authorization:** what may the initiator do with the resource?
- **Business policy/SoD:** is the transaction allowed in the current context?

**Machine accounts do not replace human authorization decisions.** When using delegation or on-behalf-of flows, verify platform-specific semantics and constraints; never assume app-only tokens represent the end user.

## 5. Purpose 2 — Batch, ETL, and Scheduled Jobs

Batch/ETL jobs typically read data, transform it, and write outputs without someone logging in per run.

Example job `monthly-finance-aggregation`:
- Reads finalized transactions from `finance-read-replica` database.
- Aggregates per data policy.
- Writes summary tables to `finance-mart` reporting warehouse.
- Runs nightly or at month-end on schedule.
- Owned by Finance Data Engineering.

| Permission | Needed for This Purpose? | Reason |
| --- | --- | --- |
| `SELECT` on approved transaction view | Yes | Needed to read inputs |
| `INSERT/UPDATE` into summary table | Yes, target-scoped | Needed to write outputs |
| `DROP DATABASE` | No | Does not serve aggregation |
| `ALTER USER` | No | Unrelated to task |
| `EXPORT ALL TENANTS` | No if job serves one unit | Scope too broad |
| `READ SECRET VAULT ALL` | No | Needs only its matching secret path |

### 5.1. Permissions and Data Reliability

For sensitive jobs, govern:
- Data classification and source boundaries.
- Read/write rights per **schema, table, bucket, or view**.
- Preventing use of unapproved outputs.
- Logging runs with `jobRunId`, source/destination, and outcomes.
- Idempotency and retry controls to avoid duplicate writes or corrupted processing.
- Credential rotation plans that do not break scheduled jobs.

**Nightly jobs are not an excuse for unbounded permissions.** Access may be standing if operationally required and assessed; still prefer short-lived credentials, narrow scopes, and reviews whenever the job changes.

## 6. Purpose 3 — SaaS Integration and System Sync

An integration service may sync data across CRM, HRIS, ticketing, or reporting systems.

Example:

```text
HRIS --approved worker event--> integration-worker
integration-worker --SCIM/API--> collaboration-saas
```

**Purpose:** Create/update/disable SaaS accounts based on events from the authoritative HR source within the governed tenant.

Decisions required:
- Should the integration principal **create, update, disable** users or only read?
- May it touch **all users** or only governed org units/groups?
- Does it need admin-role assignment rights?
- Which data source is authoritative when HR and SaaS conflict?
- How to reconcile when a connector errors, returns 202, or partially succeeds?
- Can mapping errors be rolled back or handled without granting wrong permissions?

### 6.1. SCIM Supports Provisioning, Not Purpose Definition

**SCIM** provides models and protocols for managing users/groups on implementing systems. It **does not decide** which permissions a connector's non-human account should hold, nor guarantee every SaaS shares the same permission model.

An integration credential able to **disable employees** is highly sensitive. Record purpose, owner, approvals, audits, scoped limits, and test cross-tenant boundaries.

### 6.2. Never Use Personal Credentials for Connectors

If a SaaS connector supports only a user-shaped robot account, still enforce:
- Classification as a **non-human account** in inventory.
- Naming and emails/aliases distinct from real employees.
- Owning team, credential vault, and rotation.
- Restricting interactive login if supported by the app.
- MFA/SSO and auth policies per system capabilities; never build bots to bypass MFA.
- A roadmap to migrate to an application principal once supported.

## 7. Purpose 4 — CI/CD, Build, and Deployment

A pipeline may read source, build artifacts, push to registries, and deploy. These steps **need not share one identity**.

| Step | Purpose | Reasonable Permissions |
| --- | --- | --- |
| Build | Fetch dependencies, build artifacts | Read source/appropriate registry |
| Artifact publish | Push verified artifacts | Push to one registry/repository |
| Staging deploy | Update staging environment | Deploy staging scope |
| Production deploy | Apply approved release | Conditional deploy to production target |
| Infra provisioning | Provision planned IaC resources | Resource-specific create/update |
| Security scan | Read configs/artifacts to inspect | Scoped read-only |

### 7.1. Why Separate Identities by Environment?

If one secret permits both dev pull-request builds and production deployments, untrusted code can reach high privileges. Separate:
- `build-principal`.
- `deploy-staging`.
- `deploy-prod`.

Production rights should bind to **trusted branches/repositories/environments**, protected approvals, and artifact provenance.

### 7.2. Workload Federation in CI/CD

Instead of static cloud keys, a CI job can exchange an OIDC token issued for a valid job for short-lived credentials. Trust policies must constrain:
- Trusted issuer.
- Matching audience.
- Subject/job/repository/branch/environment conditions.
- Token lifetime and minimal resource roles.

**Federation is not automatically secure** if trust rules accept too broadly—for example, letting any job from an unprotected repository assume a production role.

### 7.3. Deploy Purpose Is Not Identity Administration

Unless deploying IAM infrastructure under dedicated approvals, an app deployment pipeline does not need default rights to:
- Create global admins.
- Alter org-wide security policies.
- Read all secrets.
- Delete audit logs.
- Grant permissions to itself.

If a deployment requires such sensitive actions, **separate workflows and approvals** rather than permanently expanding the "deploy" purpose.

## 8. Purpose 5 — Monitoring, Logging, and Observability

Monitoring agents collect:
- System and application metrics.
- Scoped logs.
- Health checks.
- Traces and events.
- Service status for alerting.

Normally, monitoring accounts should prefer **read-only** on specific targets. In practice, some agents write logs/metrics to observability platforms; distinguish:

| Access Path | Action | Risk |
| --- | --- | --- |
| Agent → monitored service | Read health/metrics | Can leak internal details if overly broad |
| Agent → observability backend | Write telemetry | Can inject false data if compromised |
| Dashboard user → observability | Read logs/traces | May expose PII/secrets if unredacted |
| Automation responder → target | Restart or block | **No longer read-only monitoring** |

**Key point:** a bot authorized to **execute remediation** (restart, quarantine, revoke keys) belongs to automation/remediation; it requires stricter purpose and controls than a read-only collector.

### 8.1. Do Not Let Log Readers Alter Logs

One principal able to both modify production and delete/edit logs of those changes poses an SoD risk. Separate **operator identities** and **audit/log administration identities** where policy requires.

## 9. Purpose 6 — Backup and Recovery

Backup workloads need sufficient privileges to extract data, create copies, and check integrity. Restores often require **more sensitive write/overwrite permissions**.

| Task | Reasonable Permissions | Additional Controls |
| --- | --- | --- |
| Backup | Read data, write backup destination | Protect backups from arbitrary modification/deletion |
| Verify backup | Read metadata/copies to check | Log integrity outcomes |
| Restore test | Read backup, write test environment | Never touch production resources unnecessarily |
| Production restore | Read backup and overwrite selected target | Change approval, scope/time window, post-review |
| Retention cleanup | Delete expired copies per policy | Separate from backup identity where appropriate |

### 9.1. Backups Do Not Automatically Need Deletion Rights

If a compromised backup principal can also delete the entire backup repository, organizational resilience drops sharply. Limit write rights, enforce retention/immutability per product capabilities, and separate admin/deletion privileges.

### 9.2. Recovery Identities

Some organizations need emergency principals to restore when the IdP or control plane is down. That is a **conditional emergency purpose**; never use recovery accounts for daily batches.

Define:
- When activation is allowed.
- Who holds authority and dual-control mechanisms.
- Which scopes/resources may be restored.
- How secrets are protected and tested.
- Post-incident revocation/rotation/verification.
- How to maintain a **protected rescue path** for future outages.

## 10. Purpose 7 — Infrastructure as Code and Configuration Management

IaC automation creates resources, modifies infrastructure config, and manages roles. This group is potent because **a single policy or pipeline mistake** can affect many services.

Purpose must specify:
- Which infrastructure is managed?
- Which modules/projects and environments?
- Does the change workflow include approvals and plan reviews?
- Which IAM roles/policies may the principal alter?
- Can it destroy resources or only update within scope?
- May it read plaintext secrets?
- How are change approvers and executing pipeline runs audited?

A shared `terraform-global-admin` account across dev, staging, and prod creates a **huge blast radius**. Separate principals by environment and resource domain where possible, restrict trusts/credential lifetimes, and apply proper approvals.

### 10.1. Prevent Self-Escalation

If a pipeline can modify the policy granting permissions to **its own principal**, a bug or attacker can escalate privileges. Use independent constraints: separation of duties, permission boundaries, policy checks, protected change approvals, or platform control-plane guardrails.

## 11. Purpose 8 — Security Automation and Incident Response

Security automation can:
- Lock a suspected compromised account.
- Revoke tokens or API keys.
- Quarantine a workload.
- Rotate credentials.
- Update firewall rules per playbook.
- Collect audit evidence.

Unlike monitoring, these are **security-state-changing permissions** and require:
1. Trusted triggers, rule versions, and incident scope.
2. Signal reliability checks before high-impact actions.
3. Bounded targets and modifiable rights.
4. Approvals/dual control for dangerous actions per policy.
5. Idempotency, rollbacks, and false-positive runbooks.
6. Independent auditing; automation cannot delete its own trails.
7. Time windows or JIT where appropriate.

**Never grant security accounts system-wide rights merely because "incident response might need everything."** Separate specific playbooks, privileged roles, and controlled emergency paths.

## 12. Purpose 9 — Non-human Accounts for Emergency Access

Not every machine account runs continuously. Certain **emergency/break-glass accounts** are used only when normal paths are unavailable.

Distinguish:
- **Emergency human operator account:** special technical account used by accountable humans, requiring attribution.
- **Recovery workload principal:** automation executing recovery per runbook.
- **Vault-controlled credential:** temporary credential disclosed for emergency operations.
- **JIT privileged role:** rights active strictly during an approved window.

A strong purpose statement might read:

> Recovery identity `idp-recovery-01` is used solely to restore the IdP when standard administrative sign-in is unavailable; every use requires an incident reference, independent oversight, auditing per capability, and credential revocation/rotation afterward.

### 12.1. "Emergency" Is Not a Standing Purpose

If a break-glass account is used weekly for deployments because normal workflows are inconvenient, that signals **misuse**. Fix the root cause—missing provisioning permissions, incomplete automation, or misaligned policies—rather than normalizing it with indefinite KEEP decisions.

## 13. Purposes That Should **Not** Justify a Non-human Account

Some rationales mask risk:

| Stated Reason | Why Insufficient | Proper Remedy |
| --- | --- | --- |
| "To avoid MFA" | Evades user controls | Design proper machine authentication; never bypass humans |
| "Shared across the whole team" | Destroys individual attribution | Individual or dedicated workload identities with attribution |
| "Daily backup admin account" | Standing privileges outside process | Separate daily duties from break-glass |
| "Needed to run a script" | Does not state what the script does or where | Document workflow, targets, actions, and scope |
| "For all internal apps" | No resource boundaries | Per-app principals/credentials and trust domains |
| "So jobs don't break when staff leave" | Right problem, wrong fix if reusing personal secrets | Workload identity with team owner and rotation |
| "Self-grant rights when needed" | Privilege escalation risk | Approval policies and permission boundaries |
| "Self-approve to speed up pipelines" | SoD risk | Separate request/approve/execute |
| "Non-expiring secret for stability" | Magnifies leak impact | Rotation, federation, or short-lived credentials |
| "Nobody remembers what it does" | No governance justification | Quarantine/triage owner and dependencies before deciding |

**A valid machine account must have a task independent of an individual's convenience.** Privileges cannot be retained solely due to missing documentation.

## 14. Writing Policy-Enforceable Purpose Statements

A **purpose statement** should act as a contract among business/service owners, IAM, and API/resource owners. At minimum include:

| Field | Meaning |
| --- | --- |
| `workloadId` | Actual workload using the account |
| `businessPurpose` | Business value/mission |
| `technicalOperation` | Specific APIs/actions |
| `principalType` | Service account, managed identity, OAuth client, etc. |
| `targetResources` | APIs, databases, buckets, tenants, namespaces |
| `environment` | Dev/staging/prod and trust domain |
| `allowedActions` | Minimal permitted rights |
| `explicitlyDisallowedActions` | Dangerous operations to block |
| `triggerAndSchedule` | Job, event, on-demand, incident |
| `identityOwner/backupOwner` | Managing person/team and backup |
| `resourceOwner` | Party deciding permissions |
| `authMethod` | Federation, mTLS, vault-backed secret, etc. |
| `grantSource/approvalRef` | Basis for permission grants |
| `validity/reviewSchedule` | Review cadence, grant/credential TTL if any |
| `auditRequirements` | Events, run IDs, initiators, outcomes |
| `decommissionCondition` | When the purpose ceases to be valid |

### 14.1. Illustrative Configuration Sample

This is an **internal schema example**, not a specific SCIM/OAuth or policy-engine standard:

```yaml
purposeId: purpose-report-sync-v3
workloadId: report-sync
principalId: spn-report-sync-prod
category: DATA_SYNCHRONIZATION
businessPurpose: Publish approved reporting aggregates
technicalOperation:
  - method: POST
    endpointRef: reporting-api/reports
    action: reports.write
targetResources:
  - reporting-api/org-17
environment: production
schedule: daily-01-00-utc
owner:
  teamId: analytics-platform
  technicalOwnerIdentityId: iam-user-1042
  backupOwnerIdentityId: iam-user-1180
approval:
  resourceOwnerTeamId: reporting-api
  requestRef: AR-2059
authentication:
  method: WORKLOAD_FEDERATION
  trustRef: trust-report-sync-prod
  credentialLifetimePolicyRef: short-lived-prod
authorization:
  allowedActions:
    - reports.write
  deniedActions:
    - tenant.admin
    - reports.delete
    - users.manage
  resourceScope:
    tenantId: org-17
lifecycle:
  registrationStatus: APPROVED
  reviewDueAt: "2027-02-01T00:00:00Z"
  retireWhen: workload-decommissioned
observability:
  auditCorrelationField: jobRunId
  expectedUsageProfile: scheduled-batch
```

**Permission names, endpoints, and dates are illustrative.** Real schemas must fit the API/target and distinguish **actually enforced explicit denies** from mere documentation wishes.

### 14.2. Purpose Statements Are Not Secrets

Never store passwords, private keys, or tokens inside purpose documentation. Store only **credential references/trust policy IDs** and restrict metadata viewing according to sensitivity.

## 15. From Purpose to Entitlement: Least-Privilege Mapping Process

Do not grant permissions by account name or generic team. Workflow:

1. **Identify required actions** from business logic, e.g., `reports.write`.
2. **Identify resources** and scope, e.g., `reporting-api/org-17`.
3. **Determine usage timing**, schedule, environment, and trigger conditions.
4. **Select the smallest role/entitlement** that satisfies the need.
5. **Check role inheritance**, direct grants, and resource policies for excess access.
6. **Check SoD** if the workload can create, approve, and execute a sensitive flow.
7. **Approve** by authorized owners.
8. **Provision** via appropriate API/IaC/connector.
9. **Read back** granted permissions and test critical actions.
10. **Schedule reviews and revocation** when the purpose changes or ends.

### 15.1. Needed vs. Unneeded Permissions Example

A job needs to **read logs of the `orders` service**:

| Permission | Assessment |
| --- | --- |
| `logs.read` on `orders-prod` | Needed |
| `metrics.read` on `orders-prod` | Possibly needed if purpose includes metrics |
| `logs.delete` | Not needed |
| `iam.policy.write` | Not needed |
| `secrets.readAll` | Not needed |
| `cluster.admin` | Not needed |
| Org-wide `logs.read` | Too broad if monitoring one service |

**Do not rely on a generic "viewer role"** without checking whether viewer sees sensitive data in other tenants. Least privilege spans both action and resource scope.

### 15.2. Roles Alone Cannot Express Full Purpose

RBAC provides roles; ABAC/PBAC adds conditions:
- `subject.workloadId == report-sync`.
- `resource.tenantId == org-17`.
- `environment == production`.
- Token carries trusted issuer/audience.
- Job runs within approved window if policy requires.
- No active explicit deny or incident restriction.

**A `purpose=reporting` annotation does not become a security control** unless the PDP/PEP/target actually evaluates it.

## 16. Choosing Authentication Methods by Purpose

No single method fits every machine account. Purpose and environment drive requirements.

| Mechanism | Appropriate When | Governance Focus |
| --- | --- | --- |
| **Managed identity** | Workload runs on platform supporting resource-bound identity | Native principal, role scope, runtime binding |
| **Workload federation** | CI/CD/Kubernetes/app has a trusted issuer | Issuer, subject/audience limits, trust expiry |
| **mTLS/certificate** | Service-to-service with PKI and compatible runtime | Cert issuer, trust domain, private key lifecycle |
| **OAuth client credentials** | Workload calls APIs with app permissions | Client auth, scopes/roles, token audience/expiry |
| **Vault dynamic credentials** | DB/service supports issuing temporary credentials | Lease, TTL, revocation, target scope |
| **Static secret/password** | Legacy systems lacking stronger options | Vault, rotation, narrow rights, avoid hardcoding |
| **SSH key/service account** | Controlled host automation | Host scope, key rotation, block interactive misuse |
| **Short-lived signed token** | Runtime has appropriate issuer/verification | Claims, time, audience, replay controls |

**Prefer reducing static credentials when feasible**, yet a short-lived token holding global admin remains very powerful. Good authentication never replaces authorization.

### 16.1. OAuth Client Credentials Are Not User Permissions

In OAuth 2.0 Client Credentials, the client requests access tokens based on its own identity for authorized resources. No interactive user provides approval per token request.

Therefore:
- Application permissions must be authorized by the API/resource owner.
- APIs must check `issuer`, `audience`, `scope/roles`, and policy.
- Tokens must not be forwarded to APIs outside the audience.
- Services should protect tokens/secrets; never log them.
- Never use app-only tokens to bypass checks of "which human may edit this data."

### 16.2. mTLS Authenticates Channels or Workloads, Not Business Rights

A client presenting a valid certificate proves identity, yet the server must still decide whether it may **delete data, approve payments, or change policies**. Never equate "mutual TLS succeeded" with "every API call is allowed."

### 16.3. Legacy OS/DB Accounts

If an app only supports service-user passwords:
- Restrict interactive sign-in where possible.
- Use a vault/secret manager; never hardcode in repos.
- Avoid reusing passwords across dev/prod.
- Maintain a rotation plan with a dependency inventory.
- Separate app service accounts by function/resource.
- Track account usage by service/job.

## 17. Scope and Environment: Purpose Needs Boundaries

A principal holding only `reports.write` across **every tenant** is still overly broad. Boundaries to check:
- Tenant or legal entity.
- Project/subscription/account.
- Region.
- Namespace/cluster.
- Database/schema/table.
- Bucket/prefix.
- API route/action/resource ID.
- Dev/staging/prod environment.
- Deployment, repository, branch, or job identity allowed to use the credential.

### 17.1. Dev and Production

Experimental code must never arbitrarily use production credentials. For example:
- `report-sync-dev` accesses only test data.
- `report-sync-prod` accesses only approved production APIs.
- Production trust conditions constrain token origin, protected environments, and owners.
- Vault paths are separated; dev logs never hold prod credentials.

### 17.2. Broad Scope Widens Blast Radius

When an account leaks:
- A principal reading one bucket has vastly different impact from one able to edit all IAM policies.
- A key shared across 50 services impedes incident analysis and rotation.
- A cross-tenant principal transfers risk across boundaries.

Purpose of use is the first line of defense to **block unneeded scope at request time**, before IAM provisions anything.

## 18. Ownership: Who Is Accountable When the "User" Is a Machine?

Even when accounts are non-human, **governance accountability must belong to specific people/teams**.

| Role | Responsibility |
| --- | --- |
| **Workload/service owner** | Confirms ongoing business need and workload liveness |
| **Technical owner** | Operations, credential rotation, error handling |
| **Backup owner/team** | Takes over when primary owner is away or Leaver |
| **API/resource owner** | Approves actions, data classification, tenant scope |
| **IAM/Security** | Policies, SoD, reviews, and exception monitoring |
| **Target/platform owner** | Provisions/revokes/reads back accurately in target |
| **Incident/Change owner** | Decides emergency/production changes when needed |

**The account creator is not automatically the long-term owner.** An engineer may create a principal from a ticket for another team; ownership requires documented handover evidence.

### 18.1. Do Not Rely Only on Email

Owner emails can change or disable upon Leaver. Bind **team IDs and identity IDs** with backups, instead of storing a free-form address with no accountable responder.

### 18.2. There Cannot Be an "Unowned" Purpose

If a principal lacks a verified workload/owner, the organization cannot evaluate whether it is still needed. That triggers findings like `OWNER_UNVERIFIED` or `ORPHAN_SUSPECTED`. Investigate dependencies before retiring; never mark KEEP indefinitely or delete production principals blindly.

## 19. Relationship Between Purpose and Non-human Account Lifecycle

Every purpose has a **beginning, evolution, and end**. Reference lifecycle:

| State | Meaning |
| --- | --- |
| `PURPOSE_PROPOSED` | Need raised but not yet approved |
| `PURPOSE_VALIDATING` | Checking workload, owner, scope, and risk |
| `APPROVED_FOR_PROVISIONING` | Permissions approved for defined purpose |
| `PROVISIONING` | Creating principals/credentials/grants |
| `ACTIVE_MANAGED` | Workload actively using permissions per purpose |
| `PURPOSE_CHANGED` | Task, environment, or resources changed |
| `REVIEW_REQUIRED` | Reconfirmation of owner/permissions/credentials needed |
| `DECOMMISSION_PLANNED` | Workload retiring or principal being replaced |
| `REVOKING` | Revoking permissions/trusts/credentials |
| `VERIFYING_REVOKE` | Reading back target state |
| `RETIRED_VERIFIED` | Required access paths gone, with evidence |
| `UNKNOWN/EXCEPTION` | Missing data or governed standard deviation |

**These states are design concepts**, not standard SCIM/IdP values. Track status per target/credential individually, avoiding marking overall success while a token or direct grant remains active.

### 19.1. Illustrative State Machine

```mermaid
flowchart TD
    A[PURPOSE_PROPOSED] --> B[PURPOSE_VALIDATING]
    B --> C{Owner, scope, policy valid?}
    C -- No --> N[NEEDS_INFO / REJECTED]
    C -- Yes --> D[APPROVED_FOR_PROVISIONING]
    D --> E[PROVISIONING]
    E --> F[ACTIVE_MANAGED]
    F --> G{Purpose unchanged?}
    G -- Yes --> H[RECERTIFY / MONITOR]
    H --> F
    G -- Changed --> I[PURPOSE_CHANGED]
    I --> B
    G -- Ended --> J[DECOMMISSION_PLANNED]
    J --> K[REVOKING]
    K --> L[VERIFYING_REVOKE]
    L --> M{Target verified?}
    M -- Yes --> O[RETIRED_VERIFIED]
    M -- No --> P[PARTIAL / UNKNOWN / FAILED]
    P --> K
```

Never let a stale `APPROVED_FOR_PROVISIONING` callback **re-grant access** after `RETIRED_VERIFIED` or after an incident/Leaver changed eligibility.

## 20. Purpose and Human Joiner–Mover–Leaver

**Service identities have their own lifecycles**, yet human JML tightly interacts through permissions to create, use, manage, and approve non-human accounts.

| Event | Proper Impact on NHA |
| --- | --- |
| **Joiner into ops team** | Grant workload/vault management rights per new duties; do not auto-expose all secrets |
| **Mover changing teams** | Remove old machine/CI/CD admin rights; transfer owner or reviewer |
| **Leaver** | Disable personal rights; assess known secrets, rotate when needed; transfer owner |
| **Rehire** | Never auto-restore old admin rights or credentials |
| **Contractor end** | Remove personal rights; evaluate keys/approvals they held |
| **Owner team reorg** | Confirm successor owner and review access purpose |

### 20.1. Do Not Delete a Service Account Merely Because Its Creator Became a Leaver

Suppose An created `billing-batch-prod` two years ago and just left. The job still validly serves billing. Right actions:
1. Confirm the workload is still needed.
2. Transfer ownership to the new team and owner.
3. Remove An's admin rights in IdP, CI/CD, vault, and targets.
4. Rotate/revoke credentials An could have known or exported.
5. Review principal permissions/SoD.
6. Keep the account if its purpose remains valid; plan replacement if needed.

**A service account's purpose exists independently of its creator**, yet it must never continue without an owner.

### 20.2. Never Keep Permissions Once Workload Purpose Ends

If a project ended, the principal must not retain roles simply because its owner is still an ACTIVE employee. That is **Service Leaver** under the workload lifecycle: decommission and revoke permissions whose basis ended.

## 21. Purpose Change: When a Workload Changes Function

Purpose of use can change when:
- ETL shifts to more sensitive data.
- A read-only job starts modifying/deleting.
- An integration adds a new tenant.
- A staging pipeline needs production deploy rights.
- A backup job adds restore capabilities.
- A monitoring agent receives auto-remediation rights.
- An API client switches from user-delegated to app permissions.
- One workload splits into two services.

Do not simply edit a `purpose` text string and treat old grants as valid. **Re-validate**:

| Change | Review Impact |
| --- | --- |
| New action | Permissions, SoD, and risk tier |
| New resource/tenant | Data owner and legal boundaries |
| New environment | Trust, credentials, production approvals |
| New auth method | Rotation, issuer/audience, and trust policy |
| Workload owner changed | Review/credential authority |
| Run frequency changed | Usage monitoring and rate limits |
| Business process changed | Need-to-know and continuing entitlement justification |
| Workload stopped | Decommission without waiting for review cycle |

### 21.1. Distinguish "Purpose Change" from "New Version Deployment"

A patch that does not alter function/scope may not need a full access review. If the new release adds permissions, data categories, or sensitive API paths, require **re-approval proportional to actual change**.

### 21.2. Never Quietly Broaden Trust

If CI/CD changes repository, branch, or environment, workload federation trust must update **strictly to the newly approved conditions**, never temporarily opened to all repositories to make a job pass and then forgotten.

## 22. Inventorying Purpose and Real Usage Trails

A self-declared purpose statement is valuable only when reconciled against reality.

### 22.1. Signals to Collect

- Principal native ID, canonical identity ID.
- Workload/runtime/deployment reference.
- Used APIs/resources, actions, tenants, and environments.
- Auth method, credential ID/trust ref (without storing secrets).
- Issuer/audience/subject constraints where present.
- Job run ID, CI commit/release, or incident/change ID.
- Observed time, source system, policy version.
- Result: Permit/Deny, request accepted, transaction committed where available.
- Owner and approved purpose version.

### 22.2. Illustrative Event Sample

```json
{
  "eventId": "nha-usage-8821",
  "serviceIdentityId": "spn-report-sync-prod",
  "workloadId": "report-sync",
  "purposeVersion": "purpose-report-sync-v3",
  "jobRunId": "run-20261123-0100",
  "target": "reporting-api",
  "action": "reports.write",
  "resourceScope": "org-17",
  "decision": "PERMIT",
  "requestOutcome": "COMMITTED",
  "observedAt": "2026-11-23T01:01:28Z",
  "policyVersion": "reporting-authz-v8"
}
```

Use only necessary fields. **Never log access tokens, cookies, passwords, private keys, session secrets, or unneeded sensitive data payloads.**

### 22.3. Comparing Declared Purpose Against Observed Usage

| Approved Purpose | Actual Usage | Assessment |
| --- | --- | --- |
| `reports.write` on `org-17` | Writes reports for `org-17` | Consistent within observed scope |
| Read metrics only | Calls `alerts.delete` API | Out-of-purpose usage |
| Prod deploy `orders` only | Deploys namespace `payments` | Cross-resource anomaly |
| Nightly batch only | Interactive login from personal device | Investigate credential type and actor |
| Client credentials only | Password sign-in to admin UI | Account misuse indicator |
| Staging only | Production token issued | Trust/permission drift |
| Backup only | Deletes backup repository | High risk |
| Recovery on incident only | Daily routine activity | Break-glass misuse |

**An anomalous event is an investigation signal, not automatic proof of malice.** Verify valid emergencies, mapping errors, approved tests, log reliability, and policy effective times.

### 22.4. No Logs Does Not Mean Unused

Systems may lack telemetry, jobs may run quarterly, or identities may serve DR. Before revoking for "dormancy," verify log coverage, job schedules, and owners.

## 23. Controlling Out-of-Purpose Behavior

Combine multiple controls:

| Control | Objective |
| --- | --- |
| **Permission/role boundaries** | Block principal from out-of-scope actions |
| **ABAC/PBAC** | Verify tenant, environment, resource, and context |
| **Token audience/scope** | Prevent tokens from being used at unintended services |
| **Workload federation conditions** | Only approved jobs/issuers/branches obtain tokens |
| **Network/service identity policies** | Bound connection paths and caller/callee |
| **Credential vault/rotation** | Protect auth material, reduce lifetimes |
| **Usage monitoring** | Detect off-purpose actions/targets/hours |
| **Pre-grant SoD/policy checks** | Block conflicting permission combinations |
| **Reconciliation** | Detect direct permissions and off-catalog grants |
| **Recertification** | Owners periodically attest purpose and grants |
| **Incident response** | Containment, credential revocation, misuse investigation |

**A purpose sitting in metadata is not a security control** unless target systems enforce the matching constraints.

### 23.1. Machine Accounts Might Permit Interactive Login

Depending on platform, a service account may have a password and console login capability. If its purpose is strictly running a daemon:
- Restrict interactive login where feasible.
- Use personal admin accounts + PAM/JIT for human operations.
- Audit the human initiator.
- Alert on unexpected logins.
- Never use the machine account "to quickly troubleshoot production."

## 24. SoD with Non-human Accounts

**Separation of Duties** does not vanish when tasks are automated. One pipeline can become "creator, approver, and executor" in a single flow.

Risk examples:

| Duty 1 | Duty 2 | Why Dangerous |
| --- | --- | --- |
| Create payment request | Self-approve payment | No independent party |
| Create production change | Self-approve and deploy | Bypasses change control |
| Grant IAM permissions | Self-approve own principal's rights | Privilege escalation |
| Edit security config | Delete/alter audits | Conceals changes |
| Create backups | Delete all copies | Destroys recovery ability |

### 24.1. Separate Identities and Approvals Where Appropriate

A sound design might be:
- Build pipeline produces only artifacts and test evidence.
- Change approval comes from an authorized independent human/party.
- Deployment principal deploys only approved artifacts.
- Audit sink blocks deployment principals from deleting logs.

**Two service principals do not prove two independent parties** if the same pipeline controls both and self-passes approval. Verify real authority relationships and policy enforcement.

### 24.2. Workloads Acting for Humans

If a user triggers a broadly privileged backend, SoD must evaluate the **trusted human initiator, business object, and approval actor**. Never treat "the technical actor is a service principal" as grounds to skip transaction maker/checker checks.

## 25. Non-human Accounts and IdP, SSO, SCIM

| Component | Relation to NHA | Limitations to Remember |
| --- | --- | --- |
| **IdP** | Can manage app registrations, service principals, trusts | Does not necessarily manage all local/DB/cloud accounts |
| **SSO** | Primarily serves human interactive sessions | Not every workload needs browser SSO |
| **OAuth/OIDC** | Provides client auth/authz flows and tokens | Valid tokens are insufficient if apps skip resource authz |
| **SCIM** | Syncs users/groups on supporting targets | Does not define purpose or cover all machine rights |
| **RBAC** | Maps principals to roles/permissions | Insufficient for all ABAC/SoD/object checks |
| **ABAC/PBAC** | Constrains action, tenant, environment | Effective only when PDP/PEP are properly enforced |
| **PAM/JIT** | Temporary elevated privileges and session management | Does not auto-revoke external direct grants/tokens |
| **Audit/reconciliation** | Compares purpose, policy, desired–observed–effective | Does not replace preventive controls |

### 25.1. Do Not Reuse Human Onboarding for Bots

A bot does not need a fake employee profile in HRIS. Use an appropriate **service/workload registry and ownership**. If a legacy system forces a "user object" for a robot, still classify it as NHA, adjust review workflows, and never fabricate employee identities.

### 25.2. SCIM May Update Accounts Without Immediately Revoking Tokens

When an integration account is disabled via API/SCIM per target capability, issued tokens/sessions may stay unexpired. Decommissioning must examine **effective access** and target revocation mechanisms.

## 26. Purpose and Highly Privileged Machine Accounts

Some workloads genuinely require elevated privileges to:
- Rotate keys.
- Provision infrastructure.
- Manage database schemas.
- Restore production.
- Apply security containment.

That does not justify one admin account shared across all tasks. Consider:
- Separating principals by task or trust domain.
- Granting permissions via JIT time limits where supported.
- Requiring elevated approvals for sensitive resources.
- Applying permission boundaries and scoping.
- Recording/auditing critical actions.
- Planning immediate revocation upon task completion.
- Using short-lived credentials, never static secrets in code.
- Reviewing SoD and self-escalation paths.

### 26.1. Privilege Level and Usage Timing Are Two Dimensions

A task may need high privilege **for 15 minutes**, without needing an active role 24/7. Purpose statements must specify **triggers, time windows, or TTLs**, not permissions alone.

### 26.2. Temporary Privilege Does Not Guarantee Complete Revocation on Session Close

Tokens, keys, direct roles, and target sessions follow distinct lifecycles. Verify revocation across required targets rather than inferring from a `PAM_SESSION_ENDED` flag.

## 27. Maintaining Purpose, Owner, and Dependency Inventories

Purposes should not be buried in closed tickets and forgotten. Maintain a **service identity inventory/registry** linking entities:

```mermaid
flowchart LR
    OWNER[Owner team / human approver] -->|accountable for| WORK[Workload / service]
    WORK -->|uses| ID[Non-human identity]
    ID -->|authenticates with| CRED[Credential / trust]
    ID -->|has| GRANT[Grant / role]
    GRANT -->|applies to| RES[Resource / API]
    POLICY[Approved purpose + policy] -->|defines limits| GRANT
    AUDIT[Runtime audit] -->|observes actual use| ID
    AUDIT -->|observes action| RES
    LIFE[Service lifecycle] -->|controls| WORK
```

Records should include:
- Workload/service catalog ID.
- Principal/native ID within its security boundary.
- Credential/trust refs, never raw values.
- Purpose version, source/approval.
- Grants, roles, target scopes.
- Owner/team, backup, and resource owner.
- Runtime consumers/dependencies.
- `CreatedAt`/`lastReviewedAt`/expiry.
- `DiscoveredAt`, data completeness, and confidence.
- Last observed use/source.
- Decommission plan and evidence.

**One machine account may appear across multiple sources** (cloud, vault, CI/CD, database). Use reliable canonical IDs/mappings, never merging by `displayName`.

## 28. Desired, Observed, and Effective Access

A machine account may have a valid purpose while actual permissions drift.

| Layer | Question | Example |
| --- | --- | --- |
| **Desired** | Per purpose and policy, what rights should it hold? | `reports.write` on `org-17` |
| **Observed** | At the target, what rights does the principal hold? | `reports.admin` across all tenants |
| **Effective** | What actions does the API/PEP actually permit? | Old token can still invoke `reports.delete` |

**Desired does not prove accurate provisioning, Observed does not prove every access path, and Effective depends on context** such as resource, session, and policy version.

### 28.1. Typical Drift

| Declared Purpose | Observed Signal | Finding |
| --- | --- | --- |
| Read-only job | Direct write grant in SaaS | Excess privilege |
| Staging only | Production role assignment | Cross-environment drift |
| Retired account | Principal still enabled | Residual access |
| Credential rotated | Old secret still active | Incomplete rotation |
| Single workload | Key used by multiple jobs | Shared credential misuse |
| Workload owner Leaver | No new owner | Orphan ownership |
| Incident-only use | Daily logins | Purpose misuse |
| Role revoked | API still Permits via cache/token | Effective residual privilege |

### 28.2. UNKNOWN Is Not ABSENT

If a connector times out or fails to read all scopes, record `UNKNOWN/INCOMPLETE`. Never delete grants, re-enable accounts, or mark "no permissions" based solely on missing data.

## 29. When to Edit a Purpose vs. Create a New Identity

Not every change demands a new identity, yet one principal should not be stretched across unrelated duties.

| Situation | Grounded Approach |
| --- | --- |
| Bugfix with unchanged scope | Keep principal; review change if policy requires |
| Add read-only endpoint on same service/resource | Update purpose/approval if permissions change |
| Add admin privileges | Re-approve, restrict scope; consider dedicated principal/JIT |
| Dev job starts deploying production | Separate principals/environments and trusts |
| Two workloads currently share one key | Plan identity split and key rotation |
| Cloud provider migration | Map new native IDs, trusts, and decommission old |
| Switch from password to federation | Keep or swap principal per platform; revoke old credentials |
| Workload retired | Revoke/decommission, not just updating description |
| Service changes owner with unchanged function | Transfer ownership, review credentials and permissions |
| One principal does both monitoring and remediation | Consider splitting to avoid overprivileged collectors |

**Whether creating a new identity or updating an existing one depends on target capabilities, dependencies, downtime, and SoD.** Still aim for one explainable, revocable responsibility per principal.

## 30. Scenario 1 — CRM Robot Using an Employee Account

A job syncing contacts to helpdesk runs using employee Binh's username/password. Binh leaves, the password is reset, and the job breaks. Ops proposes permanently disabling MFA so automation continues.

### 30.1. Purpose Analysis

The real purpose is **syncing approved contacts between CRM and helpdesk**, not "logging in as Binh." Human identity is the wrong implementation.

| Component | Current State | Desired State |
| --- | --- | --- |
| Workload | `crm-helpdesk-sync` | Clear owner and purpose |
| Principal | Binh's personal user | Appropriate service/application principal |
| Auth | Employee password | Protected workload auth/federation/credential |
| Permissions | All of Binh's rights | Only API reads/writes required for sync |
| Ownership | Dependent on Binh | Integration team, backup owner |
| JML | Leaver breaks job | Owner transfer independent of workload |
| Audit | Unclear if bot or Binh called API | Service principal + job correlation |

### 30.2. Remediation

1. Identify truly required APIs/permissions.
2. Request a service principal, or a dedicated robot account if the target lacks one.
3. Attach owner team, approvals, and scope.
4. Move credentials to an appropriate vault or federation.
5. Test sync and negative authorization.
6. Remove personal credentials from the job.
7. Reconcile that Binh holds zero remaining permissions post-Leaver.

**Never solve this by turning off user MFA or keeping a departed employee's account active to run bots.**

## 31. Scenario 2 — Deployment Pipeline Using a Global Admin Key

Pipeline `release-orders` uses an account-wide cloud access key to deploy `orders`. The key is shared across dev, staging, and prod.

### 31.1. Analysis

The approved purpose is solely:
- Pull signed/approved artifacts.
- Update deployments in namespace `orders`.
- Check rollout status.
- Do not modify user accounts, IAM policies, or logging.

Yet the current key can:
- Modify any resource.
- Read unrelated secrets.
- Grant permissions to itself.
- Be used across every environment.

**This is severe purpose drift**, even if the pipeline has never abused the key.

### 31.2. Better Design

- Separate build and deploy principals.
- Separate staging/prod trusts and permissions.
- Require protected release approvals for production.
- Prefer short-lived federation where platform supports it.
- Scope down to namespace/service actions.
- Rotate/revoke the old global admin key.
- Read back IAM bindings and test that out-of-scope resources cannot be modified.

### 31.3. Completion Evidence

Not merely "pipeline ran successfully." Prove:
- Pipeline deploys the intended app.
- Old broad permissions were removed.
- Old key no longer works.
- New tokens/trusts issue only under valid conditions.
- Audits tie deployments to run ID and approver.

## 32. Scenario 3 — Backup Agent Able to Delete All Backups

Backup agent `db-backup-prod` must read databases and create backups. Because it was granted `storage-admin`, it can also delete every backup object.

### Purpose-Based Permission Evaluation

| Capability | Needed? |
| --- | --- |
| Read source database | Yes, within backup scope |
| Write backup copies | Yes |
| Verify backup checksums | Yes if designed |
| Delete backups outside retention policy | Should not have |
| Alter backup repository policies | Should not have by default |
| Production restore | Needs separate approved workflow |

If the agent is compromised, attackers could wipe backups and source data if overprivileged. Separate **backup writer** from **retention/delete admin**; enforce object lock/immutability per platform, audit, and test restores routinely.

**A legitimate activity (backup) does not justify every storage-related technical right.**

## 33. Scenario 4 — Owner Leaver While Workload Keeps Running

An created `payment-notification-bot`. After Mover and then Leaver, the principal keeps sending notifications with an old API key. Inventory lists An as owner with no backup.

The fix is not deleting the principal immediately, but:
1. Locate active workloads/dependencies.
2. Confirm the team currently accountable.
3. Transfer ownership and approval routing.
4. Assess An's access across vault, CI/CD, and target.
5. Rotate the key since it may be known.
6. Narrow permissions to `notifications.send` and proper resource scope.
7. Test the job, revoke old credentials, and record evidence.
8. Set `reviewDueAt` and decommission triggers.

**Owner JML must trigger reviews and human-access removal**, while the service account continues or retires based on workload purpose.

## 34. Scenario 5 — Service Calling APIs for Users Bypassing SoD

A finance app has service principal `payment-worker` with `payment.execute`. Employee Binh can create payments but cannot self-approve. The UI dispatches jobs straight to the worker without requiring an independent checker.

| Layer | Risk |
| --- | --- |
| User role | Binh can create payments |
| Service role | `payment-worker` can execute |
| Workflow | No independent human approval record |
| Result | One person can trigger both creation and payout |
| IAM role scan | May miss conflicting pair across separate identities |

**SoD must not be satisfied by treating the worker as an independent "approver."** The backend must:
- Authenticate the trusted human initiator.
- Link transaction, creator, and approver.
- Verify a valid approval before executing.
- Block self-approval on the business object.
- Audit the actor chain and execution outcome.
- Bound service permissions, resources, and run context.

## 35. Pseudocode: Validating NHA Creation Requests by Purpose

The following pseudocode expresses rules; it is not production code:

```text
validateNonHumanAccountRequest(request):
    workload = loadTrustedWorkload(request.workloadId)
    owner = loadCurrentOwner(request.ownerTeamId)

    require(workload.existsAndApproved)
    require(owner.isActiveAndAuthorized)
    require(request.purpose.isSpecificAndTestable)
    require(request.environment in workload.allowedEnvironments)

    actions = deriveMinimalActions(request.technicalOperations)
    resources = resolveApprovedResources(request.targetResources)

    require(request.requestedPermissions subsetOf actions)
    require(request.requestedScopes subsetOf resources)
    require(not forbiddenSoDCombination(request, workload))
    require(noSelfEscalationOrUnauthorizedTrust(request))

    authMethod = selectSupportedWorkloadAuthentication(
        workload.environment, workload.platform
    )
    require(authMethodMeetsPolicy(authMethod, request.risk))

    approvals = resolveRequiredOwners(resources, request.risk)
    require(allApprovalsForExactScopeAreValid(approvals))

    identity = provisionPrincipalWithManagedMetadata(request)
    grants = provisionMinimalGrants(identity, actions, resources)
    evidence = readBackTargetAssignments(identity)

    if evidence.incomplete:
        markProvisioning(PENDING_VERIFICATION)
        openFindingWithOwner()
        return

    registerIdentityPurposeVersion(
        identity, workload, owner, authMethod, grants, evidence
    )
    scheduleReviewAndDecommissionTriggers()
```

**Key point:** `deriveMinimalActions` requires mapping based on real system permissions. Free-form text like "sync report" cannot be safely turned into permissions by keyword matching and granting admin.

### 35.1. Purpose Change Decisions

```text
onPurposeChange(serviceIdentityId, newPurpose):
    current = loadRegisteredPurpose(serviceIdentityId)
    diff = comparePurposeScopeAndRisk(current, newPurpose)

    if diff.addsActions or diff.expandsResources
       or diff.changesEnvironment or diff.raisesPrivilege:
        requireRevalidationAndApprovals(newPurpose)

    if diff.removesNeedForAccess:
        planRevocationOfNoLongerNeededGrants()

    enforceCurrentSecurityRestrictions()
    doNotRegrantFromStaleApproval()
    applyVersionedChangesAndReadBack()
```

## 36. Audits and KPIs for Purpose of Use

A system can track:

| Metric | What to Understand |
| --- | --- |
| **Purpose coverage** | How many non-human accounts have a clear, approved purpose |
| **Owner coverage** | Which principals have valid owners/teams/backups |
| **Permission-to-purpose mismatch** | How many accounts hold rights exceeding actions/scopes |
| **Cross-environment reuse** | Which principals/credentials span dev and prod |
| **Shared credential count** | Attribution clarity and blast radius |
| **Long-lived credential exposure** | High-risk static secrets/keys |
| **Unapproved purpose changes** | Permission growth without review/approval |
| **Dormant purpose verification backlog** | Low-usage accounts not yet attested by owners |
| **Interactive login by machine account** | Misuse signal when purpose forbids it |
| **Privilege escalation paths** | Workloads able to edit their own roles/policies |
| **Post-Mover/Leaver owner transfer overdue** | Outdated invalid owners |
| **Retired workload with active grants** | Residual access post-decommission |
| **Recertification completion** | Purposes and grants reconfirmed on time |
| **Credential rotation verification** | Old credentials actually blocked |
| **Effective access policy coverage** | Whether APIs enforce action/resource permissions |
| **High-risk usage outside purpose** | Signals requiring investigation |
| **Time to verified revoke** | Latency from lost justification to verified access denial |

**Do not optimize by minimizing the raw count of machine accounts.** One shared admin account can be far more dangerous than multiple independent principals with narrow permissions, clear owners, and short-lived credentials.

### 36.1. Audit Trail

Record:
- Workload and service identity native/canonical IDs.
- Purpose version and approval timestamp.
- Actor creating/editing permissions; resource owner approvals.
- Role/grant sources and scopes.
- Auth method/trust policy version.
- Credential issuance/rotation/revocation **metadata**, never storing secrets.
- Significant action invocations with workload run ID/human initiator when present.
- Owner changes and related Mover/Leaver events.
- Decommission reason, target readback, and `verifiedAt`.
- Findings, exceptions, owners, and SLAs.

## 37. NHA Purpose-of-Use Testing Matrix

| Scenario | Expected Result |
| --- | --- |
| Account creation request states only "automation" | NEEDS_INFO; no grants issued |
| Workload identified, owner no longer ACTIVE | Block/investigate ownership |
| Purpose is read-only yet requests admin | REJECT/MODIFY; no over-granting |
| Job serves tenant A yet requests all-tenant rights | Narrow scope per approval |
| CI job from untrusted branch requests prod token | Trust policy denies |
| Client credentials call API with wrong audience | API rejects token |
| Valid mTLS yet ungranted action | PEP denies per authorization |
| Bot uses Leaver employee's account | Detect misuse and migrate to service identity |
| Principal shared across dev/prod | Finding and separation plan as needed |
| Integration adds new tenant | Re-approve scope and read back |
| Monitoring principal calls `logs.delete` | Alert/deny per policy |
| Backup agent can delete backup copies | Review SoD/least privilege |
| Production restore outside change window | Enforce approval/time constraints |
| Client secret rotated yet old secret still works | Not VERIFIED_ROTATED |
| Principal holds two active credentials during rotation | Track both; do not duplicate identity |
| IaC desires read-only, target has direct admin | Drift finding |
| Connector fails to read target | UNKNOWN; never report rights ABSENT |
| Personal access token in CI | Detect and migrate to workload auth |
| Workload owner transfers teams | Update owner and admin rights |
| Owner Leaver while job keeps running | Hand over, rotate, do not delete blindly |
| Workload decommissioned while principal active | Revoke/decommission and verify |
| Stale approval callback after Leaver/incident | Do not re-grant permissions |
| Service principal edits IAM policy to self-escalate | Permission boundary/SoD blocks |
| App-only worker executes payment without checker | API/business SoD denies |
| Account assigned read role while resource policy opens write | Effective access detected |
| Emergency account used daily | Alert purpose misuse; review workflow |
| SaaS robot lacks service principal support | Robot account with owner, vault, scope, and audit |
| One workload has K8s + cloud + DB principals | All three principals linked accurately |
| One principal serves multiple workload consumers | Do not revoke while valid workloads remain; flag reuse |
| Reviewer KEEPs permission already revoked by Mover | Stale decision cannot re-grant |
| No usage logs due to telemetry outage | Do not infer dormant/unused |
| Purpose version increments while role mapping changes | Revalidate permission impact |
| Account disabled due to incident while catalog shows ACTIVE | Do not auto-re-enable on reconciliation |
| Machine permissions revoked yet old tokens still Permit | Not yet fully verified |
| Secret leaked in audit logs | Redaction/incident workflow; never copy to inventory |

**Test suites must verify declared purpose, observed permissions, API policies, and execution lifecycle together.** A unit test checking only role names cannot prove a principal is unable to perform out-of-scope actions.

## 38. Pre-Approval and Recertification Checklist

1. Are **workload/service catalog ID** and environment clearly specified?
2. Does the business purpose describe the **outcome to achieve**?
3. Does the technical purpose list **actions, APIs, resources, tenants, and schedule**?
4. Is the purpose specific enough to test Permit/Deny?
5. Are **workload, principal, account, credential, and grant** distinguished?
6. Does the principal have a stable native/canonical ID in the right security boundary?
7. Are owner/team, backup, and resource owner verified?
8. Is **who truly initiates actions** known when a backend runs for humans?
9. Does the authentication method match environment and risk tier?
10. Can **managed identity/federation/short-lived credentials** replace static secrets?
11. Do trust issuer/subject/audience restrict exact deployment/repo/branch?
12. Do permissions follow **least privilege on both action and resource scope**?
13. Could group/role inheritance, resource policies, or direct grants introduce excess rights?
14. Are dev/staging/prod separated and cross-tenant reuse blocked?
15. Does SoD prevent one pipeline from requesting, approving, executing, and deleting audits?
16. Is **interactive misuse** of non-human accounts blocked unless part of purpose?
17. Are credentials in vault/PKI or trust registry, with **no raw secrets** in metadata?
18. Are rotation/expiry, revocation plans, and dependency inventories in place?
19. Does every grant have a valid source/`approvalRef` and owner?
20. Can usage monitoring detect out-of-purpose actions?
21. Are desired/observed/effective access separated and UNKNOWNs handled properly?
22. Do triggers initiate review when purpose, permissions, environment, or owner changes?
23. Does caretaker JML trigger ownership transfer and review of known credentials?
24. Does workload retirement include blocking tokens/sessions, removing grants, and readback?
25. Are actors, run IDs, policy versions, target outcomes, and evidence audited?
26. Do special-privilege exceptions have owners, expiries, and compensating controls?
27. Were in-scope connections **and** out-of-scope denials tested?
28. Can you explain in one clear sentence **why this account exists today**?

## 39. Self-Check Questions

**Q1.** Is "account to run automated scripts" a sufficient purpose to grant permissions?

**Answer:** No. You must specify which workload the script serves, which actions and targets, scope and timing, owner, and auth method. Otherwise least privilege cannot be assessed.

**Q2.** Can a non-human account be "owned" by an employee?

**Answer:** It can have a **human technical owner** and accountable team owner, yet the account still serves the **workload**. Principal rights should not depend on whether the creator remains employed.

**Q3.** Does OAuth Client Credentials replace checking permissions of the human user calling a backend?

**Answer:** No. It proves the **client/workload's** authority. When a backend acts on a user's request, enforce the initiator's authorization and business SoD.

**Q4.** A monitoring agent holds `cluster.admin` to read metrics. Is that valid because it serves monitoring?

**Answer:** Not by default. Compare against actual required actions; normally use narrow metrics-read rights without configuration-change privileges unless justified.

**Q5.** Does using workload federation remove the need to inventory and review?

**Answer:** No. Track issuers, audience/subject conditions, workload owners, trust/grant scopes, and lifecycles. Having no static secrets does not eliminate risky permissions.

**Q6.** Should CI/CD pipelines share one principal across dev and prod to simplify operations?

**Answer:** Not by default. Separating principals/trusts by environment shrinks blast radius, limits rights, and enforces production approval gates.

**Q7.** Why shouldn't a backup agent be allowed to delete all backups simply because it "manages backups"?

**Answer:** Backup's purpose is typically reading sources and writing copies. Deletion/retention-change rights risk destroying recoverability and should be controlled separately.

**Q8.** Owner becomes a Leaver while the service remains needed in production. Should the principal be deleted right away?

**Answer:** No. Verify workload need, transfer ownership, remove the former person's rights, assess/rotate credentials, and review machine permissions. Retire only when the workload purpose ends.

**Q9.** A job shifts from reading data to deleting data. Is updating the account description enough?

**Answer:** No. That is an **action/risk expansion**, requiring re-evaluating scope, SoD, approvals, permissions, and tests before provisioning.

**Q10.** A principal's role was removed from the IdP, yet the API still accepts old access tokens. Is revocation complete?

**Answer:** No. Desired/observed and **effective access** still diverge; implement token revocation/blocking or API policy checks per platform capability and verify.

**Q11.** An NHA is named `service-payment-checker` while the pipeline is controlled by the same person creating payments. Does the account name prove SoD?

**Answer:** No. Examine **actual actors, independent approvers, and object-level policies**. Separating usernames without separating authority is merely cosmetic SoD.

**Q12.** Zero usage observed for a principal in six months. Can you conclude its purpose has ended?

**Answer:** Not automatically. Inspect telemetry coverage, owners, rare jobs, DR runbooks, and dependencies. Absence of usage is an investigation signal, not sole proof to retire.

**Q13.** An API client has only a `client_id`. Can you conclude it has a password requiring rotation?

**Answer:** No. Auth could be federation, mTLS, private-key JWT, secret, or another method; inventory the actual auth method and credentials.

**Q14.** Are a valid purpose and valid catalog permissions enough to declare a non-human account secure?

**Answer:** No. Verify principals/credentials/trusts, target grants, resource policies, permission inheritance, effective access, ownership, auditing, and retirement lifecycle.

## Conclusion

**Purpose of use is the foundation for governing non-human accounts with justification and limits.** A machine account should exist only when backed by a **defined workload and task**, appropriate action/resource scope, accountable owner, secure authentication method, and retirement plan. Purposes such as API integrations, batch/ETL, CI/CD, monitoring, backup, infrastructure automation, or emergency recovery **differ in risk**, so one shared admin/secret configuration cannot serve them all. Purpose statements must translate into **least privilege, trust restrictions, RBAC/ABAC/PBAC, SoD, behavioral monitoring, and readback/effective authorization**, rather than sitting as descriptive text. When workloads change or caretakers undergo **Joiner–Mover–Leaver**, re-examine purpose, human admin rights over the principal, credentials, and ownership; when workloads retire, decommission and verify zero residual access paths remain. Connecting **IdP/SSO, SCIM as supported, service registries, PAM/JIT, vaults, and auditing** lets organizations know **why every machine identity exists today, what it may do, and what triggers its access to disappear**.
