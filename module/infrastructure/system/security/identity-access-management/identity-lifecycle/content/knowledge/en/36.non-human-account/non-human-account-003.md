# Batch Account in IAM: Identity and Access Control for Batch Jobs

A **batch account** is a non-human identity used to **execute or access resources on behalf of a batch job**, typically without interactive human login. These jobs may run on a schedule, on events, by controlled operator trigger, or via an orchestrator workflow. Examples include end-of-day report aggregation, data synchronization, payment reconciliation, file imports, ETL runs, periodic billing, backups, or purging expired records.

The **"Batch account"** lesson belongs to the **Non-human account** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module focuses on identity lifecycle management under **Joiner–Mover–Leaver (JML)**—from verification, account creation, and permission grants to review/revocation on role changes. For batch accounts, JML corresponds to **job onboarding – schedule, data, manager, or environment changes – job shutdown/decommissioning**. Furthermore, JML for the **human owner of the job** must trigger responsibility handovers, revocation of control rights, and prevention of residual access. This lesson connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and methods to prove permissions were truly revoked.

**Introductory scenario:** A job named **daily-invoice-export** runs at 02:00 to send statistics from the Finance API to reporting. The original author used a personal admin account and stored the password in the script. After transferring departments, the job kept running with the old credentials and full customer-data read access. The task only needed summary reports for one tenant for 20 minutes daily. Proper design requires a **dedicated batch principal**, current owner, narrow read permissions, protected/rotated credentials, failure monitoring, and a revocation plan once the job is no longer needed.

## 1. Nature of a Batch Account

A batch account answers **"Under which identity is an unattended task running, and what is it permitted to do?"** Not every system creates an object literally named "BatchAccount"; the identity may be:

- **An OS account** used by cron, systemd timers, Windows Task Scheduler, or batch runners.
- **A service account/workload identity** bound to a pod, container, job runner, or serverless function.
- **A service principal/OAuth confidential client** allowing a batch process to obtain access tokens and call APIs.
- **A database account** dedicated to ETL/reconciliation with restricted schema/table privileges.
- **An application/SaaS technical account** dedicated to imports/exports or built-in schedulers.
- **A pipeline-specific identity** triggered for a stage, tenant, project, or environment.

The common thread is that **purpose and permissions are governed per job/workload**, not tied to an interactive user at runtime.

### Why Do Batch Accounts Need Dedicated Governance?

| Characteristic | Security Consequence |
| --- | --- |
| Runs automatically overnight/end-of-period. | Sensitive access can occur with no human watching live. |
| Runs for minutes/hours with retries. | Tokens/credentials may expire mid-run; writes may repeat. |
| Reads/writes large data volumes. | High blast radius even from a single principal. |
| Depends on schedulers and deployments. | Anyone editing schedules, images, commands, or inputs alters job behavior. |
| No human MFA per execution. | Requires proper workload auth, trust, and runtime controls. |
| Has human/team owners. | Owner Mover/Leaver can leave principals forgotten. |
| Job may stop running yet retain rights. | Creates orphaned credentials and long-lived residual access. |

**A batch account is not a default exemption to share passwords**, nor a license to skip auditing because the job runs automatically.

## 2. Distinguishing Batch Accounts from Other Identity Types

| Concept | Primary Subject | Relationship to Batch |
| --- | --- | --- |
| **Human identity** | Employee, contractor. | May be job owner or triggerer; should not default to runtime principal. |
| **Service account** | Non-human account of a service. | A batch account may use a service account, though not all service accounts run batches. |
| **Application identity** | Identity representing an app calling APIs. | Batch jobs often use application identities to call downstream services. |
| **Workload identity** | Identity bound to workload/runtime. | Prefer when platform supports it to reduce static secrets. |
| **Scheduler identity** | Identity orchestrating schedules, triggers, or job definitions. | May differ from the identity the task uses while running. |
| **Runtime/execution principal** | Subject under which the process/pod executes. | Needs scoped OS, volume, network, and cloud/API permissions. |
| **Target/data-source credential** | Identity accepted by DB/API/SaaS. | May be separate from runtime identity; requires independent protection and revocation. |
| **Interactive admin identity** | Operator/approver of changes. | Never use as a long-lived credential inside batch scripts. |

**A single batch job can traverse multiple identities.** For example, a scheduler uses an orchestration account to launch a Kubernetes Job; the pod runs under a ServiceAccount; workload federation exchanges an assertion for a cloud credential; Finance API accepts the service principal's token. Disabling the scheduler account **does not necessarily** immediately revoke tokens already obtained by the pod.

## 3. Three Identity Layers That Must Be Distinguished

~~~mermaid
flowchart TD
    O["Owner / Operator<br/>Human identity + approval"] --> SCH["Scheduler / Orchestrator<br/>Orchestrating identity"]
    SCH --> JOB["Batch execution runtime<br/>OS account / Kubernetes ServiceAccount"]
    JOB --> ISS["Managed identity / OAuth AS / STS<br/>Issues credentials or access tokens"]
    ISS --> API["Downstream API / Database / SaaS<br/>Identity accepted by target"]
    API --> PEP["PEP: action, resource, tenant, time"]
    SCH --> AUD["Audit / Monitoring"]
    JOB --> AUD
    PEP --> AUD
~~~

### Layer 1 — Control-Plane/Scheduler

Who is allowed to **create, edit, delete schedules, alter commands, swap images, inject environment variables, or trigger the job**? This is an administrative permission that can indirectly lead to high privilege even if the orchestrator identity cannot read Finance API directly.

### Layer 2 — Runtime/Execution

Under which account does the batch process execute? Can that account read files, secrets, sockets, or volumes belonging to other jobs? Can it run as root, mount host paths, hit the cluster API, or use unrestricted network egress?

### Layer 3 — Downstream/Application/Resource

When calling an API or database, **which principal's token or credential** does the job present? Do audience, scopes, DB roles, tenants, and resource-level policies match the task? Even an isolated runtime poses danger if target credentials are overprivileged.

**Secure design evaluates each layer and escalation paths between them**, rather than looking solely at the cron user name.

## 4. Batch Job Types and Risk Levels

| Job | Typical Need | Risk Points |
| --- | --- | --- |
| **Read-only reporting** | Read summary data, build reports. | May export bulk PII, cross-tenant data, or save to public files. |
| **ETL/import** | Read source, transform, write target. | Data poisoning, wrong schema writes, rights across two systems. |
| **Billing/payment settlement** | Calculate charges, settle transactions. | Financial impact, SoD, duplicate runs, irreversible effects. |
| **Backfill/migration** | Fix/read historical data. | Temporarily broad rights; needs change windows and TTLs. |
| **Cleanup/retention** | Delete data per policy. | Accidental deletion, exceeding retention rules, hard recovery. |
| **Backup/restore** | Back up or restore data. | Full data access; must protect encryption keys and privileged restores. |
| **CI/CD automation** | Build, release, deploy. | Can alter code/config to seize production identities. |
| **External SaaS sync** | Sync over APIs. | Residual tokens after contract/integration ends. |
| **Security scan/audit export** | Read policies, logs, findings. | Sensitive permissions and ops data; needs no write/delete rights. |

Therefore, **never classify every batch account as LOW risk** simply because no human interacts with it. Classify by **action, data, blast radius, timing, authentication method, runtime, and revocability**.

## 5. Designing Identities per Job and Environment

Each batch workflow needs a **stable job ID**, owner, and principal scoped to responsibility boundaries. Example:

~~~text
Business function: finance-daily-report
  ├─ dev:     batch-finance-report-dev
  │           read test reports only
  ├─ staging: batch-finance-report-stg
  │           read staging tenant, synthetic data
  └─ prod:    batch-finance-report-prod
              read reports tenant-vn, no export/admin
~~~

### When Should Principals Be Separated?

- **Two jobs have different owners or tasks**, so revoking job A does not break job B.
- **Two environments have different trust levels**: dev/staging must never use production credentials.
- **One read-only job and one write/delete job**: may require separation of duties and blast radius.
- **Two tenants/customers require isolation**.
- **Jobs handling restricted/privileged data** distinct from jobs on shared runners.
- **Temporary migrations** should have dedicated principals and TTLs rather than adding rights onto standing accounts.

An organization may share a principal across a few jobs with identical lifecycles and permissions, provided it **proves accountability boundaries, permission scoping, audit attribution, and independent revocability**. "Fewer accounts" is not a security KPI on its own.

## 6. Minimum Inventory of a Batch Account

| Field | Purpose |
| --- | --- |
| jobId / jobName / version | Identifies the task, code/image, or executed configuration. |
| applicationId / serviceId | Links the job to its application and business system. |
| ownerTeam / sponsor / contact | Assigns approvers, incident handlers, and decommissioning leads. |
| scheduler / trigger type | Cron, event, manual approval, workflow orchestrator. |
| schedule / timezone / change window | When it runs, time or volume constraints. |
| runtimePrincipal / executionEnvironment | OS account, ServiceAccount, pod, VM, serverless function. |
| targetPrincipal / credentialRefs | Account/token/DB role accepted downstream. |
| authenticationMethod | Managed identity, federation, mTLS, private_key_jwt, secret, or API key. |
| targetResources / tenant / environment | Permitted APIs, DBs, buckets, namespaces, tenants. |
| approvedActions / entitlementRefs | Only needed read/write/export/delete; policy version. |
| effectiveFrom / expiresAt | Special privilege lifecycle, job start/end dates. |
| dataClassification / retention | Input/output sensitivity, protection for logs and output files. |
| credentialRotation / revocation | Owner, expiry, handling old keys and issued tokens. |
| lastSuccessfulRun / observedUse | Supports ops and access reviews, paired with telemetry confidence. |
| dependency / rollback / runbook | Ensures halting/revoking does not break other jobs. |
| audit / targetVerification | Evidence for grant, allow/deny, revoke, decommission. |

Inventories must key on **stable principal IDs**, not merely mutable emails, hostnames, or cron names. Never store raw **passwords, tokens, private keys, or secret-bearing connection strings** in the catalog.

## 7. Threat Model for Batch Accounts

### Attack Surfaces and Misconfigurations

1. **Hard-coded passwords** in shell scripts, properties, images, or repositories.
2. **Shared admin accounts** across unrelated jobs.
3. **Altered cron/scheduler control-plane**, executing unapproved commands.
4. **World-readable logs/environments/files** exposing credentials or exported data.
5. **Stale secrets/keys** remaining usable post-rotation or owner Leaver.
6. **Wildcard DB/API rights** instead of specific required resources.
7. **Cross-environment/tenant trust**: staging assuming production identity.
8. **Replays/retries** causing duplicate writes or repeat payments.
9. **Job deleted while credentials/grants remain**, leaving orphaned access.
10. **Overprivileged job runner/root**, reading secrets of other workloads.
11. **Policy enforced in UI while async worker bypasses PEP**, processing data unlawfully.
12. **"Unused" accounts forgotten** due to missing owners or missing logs.

### Security Outcomes to Verify

Every risk needs a **positive test** confirming legitimate work succeeds, and a **negative test** confirming out-of-scope operations are denied. For write jobs, verify **zero side effects** on policy DENY; for retried jobs, verify **idempotency** rather than relying solely on schedules.

## 8. Authenticating Batch Accounts: Prefer Workload Identity Over Shared Passwords

A job has no human sitting at a keyboard entering MFA on each run. That **does not mean skipping authentication**, but rather using a **non-interactive workload authentication** mechanism.

| Mechanism | Appropriate When | What to Check |
| --- | --- | --- |
| **Managed identity** | Job runs on a platform providing runtime identities/tokens. | Access to metadata/token endpoints, principal bindings, and role scopes. |
| **Workload identity federation** | Kubernetes/CI/CD emits trusted assertions exchanged for short-lived credentials. | Strict issuer–subject–audience–environment trust; no org/cluster-wide wildcards. |
| **mTLS / client certificate** | APIs or service mesh support certificate peer auth. | Private key custody, certificate expiry, identity mapping, and endpoint authorization. |
| **private_key_jwt** | Confidential OAuth client with protected key and supporting AS. | Assertion validation, key rotation, and zero private key leakage. |
| **Client secret** | Platform does not yet support stronger methods. | Vault, scopes, TTL/rotation, secret read limits, and log protection. |
| **Database-specific credential** | Legacy DB lacks IAM/federation support. | Minimal DB role, TLS, secret storage, network limits, rotation. |
| **Windows gMSA** | Windows/domain environments supporting Group Managed Service Accounts. | Authorized hosts for gMSA, logon as batch/service rights, and ACLs. |
| **Local OS service account** | Cron/systemd or process runner executes under a dedicated UID. | Filesystem permissions, sudo rights, isolation, and outbound credentials. |

**"Credentialless" in the sense of avoiding manually stored long-lived secrets does not mean zero tokens or keys.** The runtime/issuer still passes short-lived credentials; misconfigured token endpoint access or trust lets attackers impersonate the batch job.

### When Static Secrets Must Be Used

Place secrets in a secure store with restricted read access, inject via platform-appropriate channels, and **keep them out of command lines, stdout/stderr, crash dumps, stack traces, CI logs, and git history**. On some platforms, environment variables leak through process inspection, debug snapshots, or instrumentation; never treat environment variables as a vault by default.

## 9. Least Privilege for Batch Jobs: Permissions by Function, Not Just Schedule

A batch account may run only 5 minutes daily while its permissions **exist 24 hours a day**. Separate:

- **Standing rights**: entitlements active continuously regardless of whether the job is running.
- **Temporarily activated rights (JIT/eligible)**: active within a defined window with a revocation process.
- **Token/credential lifetime**: authentication validity, not necessarily equal to role duration.
- **Job runtime**: how long the process actually executes.
- **Authorization per request**: API/DB decision by action, resource, tenant, and state.

~~~text
Job schedule:          02:00 daily
Expected run:          02:00–02:20
Approved capability:   finance.summary.read, tenant VN
Production admin:      not needed
Access design:         short-lived token + narrow app role
Optional JIT window:   only if target/IAM supports and revocation is verified
~~~

**Never slap a one-hour TTL on a ticket and assume access is bounded** if the target app retains permanent roles or old JWTs stay valid for hours.

### Permissions to Evaluate

| Layer | Example Permission | Control |
| --- | --- | --- |
| Scheduler | Create jobs only from approved definitions. | Block command/image edits and self-triggering elevated privileges. |
| Runtime | Read config files, write dedicated output directory. | Non-root if unneeded; restrict host access. |
| Vault | Read only this job's secrets. | Scope secret paths; never read entire vault. |
| Database | SELECT reporting view; INSERT staging table. | No DROP/GRANT; no access to unrelated customer tables. |
| API | `reports.read` in one tenant. | Token audience/scope and ABAC at Resource Server. |
| Storage | Write output bucket/prefix. | No read/delete across all buckets or cross-tenant. |
| Network | Connect to required endpoints. | Egress restrictions; does not replace identity authorization. |
| Observability | Write job logs/metrics. | No permission to arbitrarily alter/delete audit logs. |

### Output Data Access Permissions

A job with only **read** access at the source can still leak data if it **writes to a public bucket or directory**. Thus the threat model must span the **end-to-end data path**, covering classification, encryption, storage ACLs, retention, forwarding, and who may download reports.

## 10. Linux Cron: Using a Dedicated Execution Account

One option on traditional Linux is creating a **non-interactive system account** and running jobs under that user via a governed scheduler.

**Conceptual configuration example**:

~~~text
Job name: finance-report-export
OS identity: batch-finance
Interactive login: disabled by account/login policy
Working directory: /var/lib/finance-report
Command: /opt/finance-report/bin/run-report
Schedule: 02:00 daily in managed timezone
Allowed output: /var/lib/finance-report/output
Secrets: referenced through approved secret manager, not crontab
~~~

If using crontab, schedules should not pass passwords/tokens in arguments, command lines, or hard-coded environments. Syntax example in a system cron file:

~~~cron
# /etc/cron.d/finance-report — syntax example, not a deployment command
# min hour day-of-month month day-of-week user command
0 2 * * * batch-finance /opt/finance-report/bin/run-report
~~~

### What Must Be Protected

1. **Anyone able to edit cron files/scripts** can alter batch behavior, so review it as an escalation path.
2. Binaries/scripts and directories must not be **writable by users outside approved owners**.
3. Batch accounts need no interactive shell or normal sudo; **nologin/lock** policies must fit the OS job runner's behavior.
4. Output files need dedicated permissions and retention; never place PII files in public directories.
5. Cron runs in a minimal environment: use explicit paths, controlled PATH, and explicit timezone configuration.
6. Jobs should not read every secret on the host simply by residing on the same server.
7. Maintain **exit-code monitoring, timeouts, lock/concurrency controls, and alerts** for missed or failed runs.

**Note on "nologin":** a nologin shell blocks interactive login sessions, yet whether a scheduler can run processes as that account depends on setup. Verify on the actual platform; never confuse "cannot log in interactively" with "account completely disabled."

## 11. systemd Timer/Service: Account and Sandbox Boundaries

On Linux with systemd, separating **timer** (schedule) and **service** (execution) allows configuring identity and sandboxing in the service unit.

~~~ini
# finance-report.service — illustrative; verify against actual systemd version
[Unit]
Description=Generate the daily finance summary

[Service]
Type=oneshot
User=batch-finance
Group=batch-finance
ExecStart=/opt/finance-report/bin/run-report
WorkingDirectory=/var/lib/finance-report
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/finance-report/output
TimeoutStartSec=30min
~~~

~~~ini
# finance-report.timer — illustrative
[Unit]
Description=Run the daily finance summary

[Timer]
OnCalendar=*-*-* 02:00:00
Persistent=true
Unit=finance-report.service

[Install]
WantedBy=timers.target
~~~

**Do not treat this as production-ready.** Check read permissions on executables/configs, directory ownership, required writable paths, timezones, catch-up behavior of `Persistent=true`, platform hardening, and secret injection. `Persistent=true` can trigger catch-up runs after downtime; if the job is not idempotent, catch-up runs can cause unintended effects.

### systemd DynamicUser?

`DynamicUser=true` allocates dynamic UIDs to reduce standing accounts, yet some workloads need persistent data, stable file ownership, or external authentication; `StateDirectory`/`CacheDirectory` and constraints must be designed accurately. **Do not combine DynamicUser with a fixed User without understanding deployment goals**; select one identity model suited to the required lifecycle and permissions.

## 12. Windows Task Scheduler and Group Managed Service Accounts

On Windows, jobs can run via **Task Scheduler**, dedicated domain accounts, or **Group Managed Service Accounts (gMSA)** when domain/platform supports them. The goal is avoiding stored employee passwords or Domain Admins.

### Control Layers

| Control | Question |
| --- | --- |
| **Task ownership** | Who can edit XML/task actions, triggers, credentials, run levels? |
| **Execution identity** | Which account does the task use, and which resources can it access? |
| **Log on as a batch job** | Does the identity hold only task-appropriate logon rights and nothing broader? |
| **Managed credential** | Is gMSA domain-managed and restricted to authorized hosts? |
| **Run with highest privileges** | Is an elevated token genuinely required? |
| **Resource ACLs** | Are folders, shares, SQL servers, and secrets scoped strictly to the task? |
| **Remote API authentication** | Uses Kerberos/cert/OAuth within proper trust boundaries, without opening all services. |
| **Task history/monitoring** | Detects missed, failed, repeated, or modified tasks. |

**gMSA does not automatically grant database or API access.** It is a Windows/AD-supported account/credential model; target applications still require separate grants and authorization checks.

When a host is removed from job execution scope, check **host eligibility, task definitions, principal usage, and credential/access revocation**. Never leave a decommissioned server able to use a gMSA to hit production outside its purpose.

## 13. Kubernetes CronJob and Dedicated ServiceAccounts

In Kubernetes, a **CronJob** creates scheduled Jobs/Pods. A manifest can assign a dedicated `serviceAccountName` to the pod, separating its identity from whoever created the CronJob.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: finance-report-batch
  namespace: finance-prod
automountServiceAccountToken: false
---
apiVersion: batch/v1
kind: CronJob
metadata:
  name: finance-daily-report
  namespace: finance-prod
spec:
  schedule: "0 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          serviceAccountName: finance-report-batch
          automountServiceAccountToken: false
          restartPolicy: Never
          containers:
            - name: finance-report
              image: registry.example.internal/finance-report:1.0.0
              command: ["/app/run-report"]
              resources:
                requests:
                  cpu: "100m"
                  memory: "128Mi"
                limits:
                  cpu: "500m"
                  memory: "512Mi"
~~~

This is an **illustrative manifest, not a complete production deployment template**. `timeZone` requires matching Kubernetes version/support. Add image integrity/provenance, `securityContext`, network policies, deployment governance, data storage, telemetry, and proper workload token retrieval mechanisms.

### Distinguishing Commonly Confused Settings

- **ServiceAccount** identifies the pod inside Kubernetes; it does not grant Finance API access.
- **Kubernetes RBAC** grants permissions against the Kubernetes API, not application OAuth/DB permissions.
- `automountServiceAccountToken=false` avoids mounting default tokens, though workload federation requires a **dedicated projected token** with matching audience/TTL and trust.
- `concurrencyPolicy=Forbid` prevents overlapping **Jobs of that CronJob** per scheduler behavior; it does not prevent duplicates from manual triggers, rescheduling, or external systems.
- `backoffLimit` introduces Job/Pod retries: **job code still needs idempotency**.
- `startingDeadlineSeconds` may drop overdue runs, requiring monitoring and missed-run handling.
- Deleting a CronJob **does not automatically delete ServiceAccounts, cloud grants, tokens, or app credentials**.

### Projected Token for Federation

A workload may mount a ServiceAccount token intended for exchange with STS/Authorization Server:

~~~yaml
# Illustrative snippet in pod spec.
volumes:
  - name: workload-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
            audience: finance-workload-exchange
~~~

This token must match the **issuer, subject, audience, and expiry** in the trust contract. Never pass a Kubernetes token to external APIs as an arbitrary bearer token; it usually requires **token exchange/federation** when targets expect different credentials.

## 14. Batch Accounts Accessing Databases: Separate DB Roles from Orchestrators

An ETL job may use a runtime principal on the batch host and a **separate database principal** to connect to the DB. DB permissions should target specific **views/schemas/tables/procedures**, never using a DBA account just to read data.

### Illustrative PostgreSQL Permission Example

Suppose the job only needs `SELECT` on an owner-approved reporting view:

~~~sql
-- PostgreSQL illustration; do not run verbatim in production.
-- Creating roles/logins and granting permissions must go through change control.
CREATE ROLE batch_report_reader LOGIN;

GRANT CONNECT ON DATABASE finance_reporting TO batch_report_reader;
GRANT USAGE ON SCHEMA reporting TO batch_report_reader;
GRANT SELECT ON TABLE reporting.daily_finance_summary
    TO batch_report_reader;

-- Do not grant admin roles like SUPERUSER, CREATEROLE,
-- CREATEDB, and do not GRANT SELECT on all schemas out of habit.
~~~

**Pre-deployment checks:**

- Views/tables and schemas exist, and `USAGE`/`SELECT` rights are not inherited unexpectedly.
- Principal has an appropriate DB auth method; `CREATE ROLE` above specifies neither password nor TLS config.
- Default privilege policies or role memberships grant no extra permissions.
- Role cannot `GRANT` to other principals or read unrelated PII tables.
- Network/TLS and DB credentials are never exposed via command line.
- When the job retires, remove memberships/grants/credentials and check active sessions/connection pools per DB semantics.

**Revoking GRANT does not necessarily terminate all running transactions or sessions immediately.** Understand how your specific DBMS evaluates privileges, connection/session lifetimes, transaction isolation, and revocation behavior.

### Note on ETL with Write Access

If a job must `INSERT` into a staging table, grant writes on staging **rather than UPDATE/DELETE system-wide**, constrain source data, validate schemas, cap batch sizes, and use idempotency to avoid duplicate writes.

## 15. Batch Accounts Calling APIs with OAuth Client Credentials

When a job does not act for a logged-in user, **OAuth client credentials** can be an appropriate app-only mechanism if supported by the Authorization Server and the confidential client is authenticated.

~~~mermaid
sequenceDiagram
    participant J as Batch job
    participant AS as Authorization Server
    participant R as Report API / RS
    participant POL as Policy + Resource State
    J->>AS: Authenticate workload + request app token
    AS-->>J: Short-lived access token for report-api
    J->>R: GET /daily-summary + access token
    R->>R: Verify issuer, token, audience, expiry
    R->>POL: Can this batch principal read this tenant/report?
    POL-->>R: ALLOW / DENY
    R-->>J: Authorized result only
~~~

### What Must the API Verify?

1. Trusted issuer; valid JWT signature/key/algorithm and timestamps or accurate introspection.
2. Access token is **for this Resource Server**, never accepting a CRM token at Finance API.
3. Principal/application grant type fits the app-only flow per provider contract.
4. Scope or app role grants only `report.read`, never opening read-all/export/admin.
5. Tenant/resource/classification fall within approved scope from backend sources.
6. Token is unexpired, and current grant/account state is checked when required.
7. Secondary API paths like **async export, pagination, and bulk download** also enforce PEPs.

**OIDC ID tokens do not replace access tokens for API calls**; `client_id` is typically a public identifier, not a credential. Never hard-code long-lived tokens in crons, job manifests, or images.

### App-Only Is Not Delegated Access

If a human triggers a batch job to process their own resources, the system must decide whether **the job runs under app authority** or **user-delegated authority**. With broad app-only tokens, the API or intermediary must verify **the requester has access to that exact resource** before executing; otherwise a **confused deputy** vulnerability arises.

## 16. Batch Accounts and RBAC/ABAC: Permissions by Workload, Tenant, and Time

An illustrative policy:

~~~yaml
ruleId: finance-daily-batch-read
subjectType: WORKLOAD
subject:
  workloadId: finance-report-prod
  environment: production
  ownerTeam: finance-platform
action: reports.summary.read
resource:
  tenantId: tenant-vn
  classificationAtMost: INTERNAL
context:
  tokenAudience: finance-report-api
  runtimeBindingVerified: true
  lifecycleStatus: ACTIVE
effect: PERMIT_IF_ALL_MATCH
default: DENY
~~~

This is **conceptual policy-description YAML**, not syntax for a specific IdP/OPA/cloud vendor. **workloadId, environment, tenant, and classification** must come from trusted or verified sources. Never trust client-asserted workload-name or tenantId headers.

### Time Windows Alone Are Insufficient Authorization

Restricting runs to 02:00–02:30 reduces exposure, yet:

- Clock/timezone, daylight saving, catch-up runs, and retries must be handled.
- Time-based gates do not replace workload auth or resource-level authorization.
- Jobs may overrun windows due to large datasets or outages; design expiry/continuation.
- Rights must be measured at the **target**, not just "the scheduler stopped."

When using **time-bound access**, bind it to an **approved job execution/lease** or clear policy with completion/retry handling and fail-safe revocation.

## 17. SoD for Batch Processing and Sensitive Tasks

A job poses human-equivalent risk if permitted to **both initiate and approve** a transaction.

| Action A | Action B | Example Conflict |
| --- | --- | --- |
| Create payment | Approve that payment | No independent maker–checker. |
| Change bank beneficiary | Approve settlement post-edit | Funds can be diverted to wrong payee. |
| Build artifact | Self-approve production release | Bypasses independent change control. |
| Create app principal | Self-grant admin to that principal | Self-escalation of privileges. |
| Edit audit policy | Delete activity trails | Ability to conceal abuse. |
| Import record | Self-confirm reconciliation match | Masks data errors without independent check. |

### Two Batch Accounts Do Not Guarantee Separation of Duties

If one operator or pipeline **controls both `batch-creator` and `batch-approver`**, two usernames are purely cosmetic. Inspect **effective controllers, IAM role assumption, secret reads, repo writes, deployment approvals**, and who can change the logic of both jobs.

### Transaction-Level SoD Rules

A payment app must verify actors/provenance in the backend:

~~~text
DENY payment.approve IF
    creatorPrincipal == currentApproverPrincipal
 OR originatingHuman == currentHumanApprover
 OR conflict in material-change history
 OR action violates approved workflow/tenant/risk policy
~~~

These conditions are an **illustrative model**; formal rules must be defined by the process owner. For automation with delegated user context, log both **technical actor** and **business initiator** rather than mistaking two service principals for two independent human controls.

## 18. Access Requests and Approvals for Batch Accounts

Batch job permissions must be governed as deliberate access requests, not DBAs/DevOps creating accounts and granting permissions ad hoc.

### Proposed Fields

| Field | Example | Related Decision |
| --- | --- | --- |
| Requester/sponsor | Finance Platform Team. | Who holds business accountability? |
| Beneficiary | Workload `finance-report-prod`. | Which identity receives access? |
| Job/source | `daily-finance-report` v2, repo/deployment ref. | Which code may use the identity? |
| Schedule | 02:00 daily, max 30 minutes. | When must it run? |
| Target | Finance API production. | Which environment and resources? |
| Entitlement | `reports.summary.read`, tenant VN. | What minimum permissions? |
| Auth method | Workload federation. | Suitable trust/secret lifecycle? |
| Expiry/review | Active project, periodic review. | When is recertification due? |
| SoD/risk tier | Data exposure, export, privilege paths. | Who must approve? |
| Revocation capability | Disable grant/trust, target probe. | Can access be blocked on job closure? |

### Approval Routing

**Business owner** confirms need; **API/data owner** verifies action/resource/tenant; **platform/IAM owner** provisions principal/trust; **security/SoD reviewer** assesses high privilege/exceptions per risk. Production admin or data deletion may require higher independent routing. **Never let job-definition editors self-approve all target privileges** if policy demands separation of duties.

### Possible Decisions

- **APPROVE** exact scope and ownership.
- **REDUCE_SCOPE**: use summary view instead of full-DB `SELECT`.
- **TIME_BOUND/JIT**: migration rights strictly during change window if target enforces it.
- **REQUIRE_REVIEW**: sensitive target or missing owner/trust.
- **DENY**: shared admin account, unapproved cross-tenant, non-waivable SoD.
- **INVESTIGATE**: cannot determine active principal or revocation method.

Approved snapshots should bind **subject, target, entitlement version, tenant, TTL, and job definition/version**; if a script is later changed to export raw data instead of summaries, risk must be re-evaluated.

## 19. Batch Account Joiner: Controlled Onboarding

A onboarding flow may follow:

1. **Register the job**: business purpose, owner, source code, schedule, target, and duration.
2. **Verify workload provenance**: who builds/deploys the job; are repo/namespace/runner approved?
3. **Select dedicated runtime principal** and restrict scheduler/definition edit permissions.
4. **Select target authentication**: managed/federated identity if feasible, or securely managed secret.
5. **Design entitlements** by action, tenant, schema, prefix, environment, and data classification.
6. **Analyze SoD and privilege escalation**: can the job self-approve, `grantRole`, export, or read out-of-scope secrets?
7. **Authoritative approval** and freeze permission snapshot.
8. **Provision accurately** (account/role/trust), never granting temporary wildcards "for testing."
9. **Verify at target**: read back actual grants and token/DB permissions.
10. **Positive/negative probes**: legitimate task ALLOWs; other tenants/admin/export DENY.
11. **Configure operations**: retries, idempotency, alerts, file outputs, retention, DLQ if any.
12. **Enter into inventory and access reviews**: owner, TTL, next review, rotation, decommissioning.

### Joiners Need Not Be Granted Interactive User Roles

A batch account should generally restrict **interactive login** or lack user login support per platform. Do not rely on blocking login as a sufficient control, since the job can still obtain API tokens whose permissions must be protected separately.

## 20. Mover: Job Changes Schedule, Permissions, Tenant, Runner, or Owner

Batch Mover occurs when:

- Schedule shifts from daily to event-driven, increasing runtime.
- Job shifts from **read-only** to **write/export/delete**.
- Promoting staging to production, adding new tenants or data sources.
- Migrating runners from VMs to Kubernetes/cloud.
- Changing repository, branch, service account, or federation issuer/subject.
- Transferring owner from team A to team B.
- Replacing client secrets with managed identity or mTLS.

### Change Workflow

~~~mermaid
flowchart TD
    A["Change request / Mover event"] --> B["Inventory current identity, grants, trust, owner"]
    B --> C["Compute desired permissions and revoked permissions"]
    C --> D["Risk/SoD approval + change/version freeze"]
    D --> E["Prepare new identity or narrowly scoped grant"]
    E --> F["Verify new job ALLOW only authorized actions"]
    F --> G["Revoke old grants, secrets and trust bindings"]
    G --> H["Readback old target + DENY probes"]
    H --> I{"All required paths verified?"}
    I -->|Yes| J["Update owner/catalog/audit"]
    I -->|No| K["Remediation + containment"]
~~~

**Avoid stacking new grants indefinitely onto old rights.** Some tasks need brief overlap for zero-downtime migration, but enforce an expiry, scope, and revocation check; for sensitive systems, SoD may require **revoke-before-grant**.

### Owner Mover or Leaver Does Not Mean Job Leaver

Jobs retaining valid purpose must undergo **ownership handover**, checking whether the departed person still has rights to edit schedulers, repos, secrets, and cloud trusts. Consider rotating credentials if the former owner could read/copy them. Never delete a customer-serving job just because an employee owner left.

## 21. Leaver: Stopping Batch Jobs and Revoking Identities

When a batch job is genuinely no longer approved, perform a **full decommission**, not merely deleting a crontab line.

### Handling Checklist

1. **Confirm dependencies and data to retain**: consumers, outputs, schedules, legal retention.
2. **Stop schedules/triggers and in-flight runs** safely; never abandon transactions mid-flight without control.
3. **Revoke runtime principals**, host/namespace eligibility, and definition edit rights.
4. **Revoke target DB roles, OAuth app grants, API keys/PATs, and cloud IAM bindings**.
5. **Remove corresponding workload federation trusts/managed identity associations**.
6. **Revoke/rotate client secrets, certificates, service tokens**, and credentials the job used.
7. **Clean up direct ACLs, scheduler-local accounts, queues/jobs, and alternate credentials**.
8. **Assess still-valid tokens/DB connections** even after grants or secrets are removed.
9. **Test at PEP/DB** that revoked actions return DENY while other valid jobs still ALLOW.
10. **Store audit evidence**, partial-failure states, and remediation owners; never log secrets.

### Execute in Proper Order

For payment jobs, ensure **no partial business write is abandoned mid-way**, with idempotency/reconciliation and rollback/post-processing. During credential-exposure incidents, **containment** per incident policy may outweigh zero-disruption goals.

### Residual Access After Deleting a CronJob

Deleting a CronJob does not delete OAuth clients, remove cloud roles, or invalidate issued JWTs. Leaver completes when **required targets** are read back, token/trust behavior is verified per architecture, and **effective access is blocked within SLA**.

## 22. Credential Management: Rotation, Caching, and Secret Exposure

A batch account may hold **multiple valid credentials** during migration; adding a new credential does not auto-revoke the old one. Manage both **issuer/grant** and **tokens accepted by the target**.

### Routine Rotation Workflow

~~~mermaid
sequenceDiagram
    participant O as Credential Owner
    participant V as Vault / IdP / STS
    participant J as Batch Runtime
    participant T as Target API / DB
    O->>V: Create new credential/trust
    O->>J: Update runtime via secure channel
    J->>V: Authenticate with new credential
    V-->>J: New token/session or valid auth result
    J->>T: Positive test + negative out-of-scope test
    T-->>J: Appropriate ALLOW / out-of-scope DENY
    O->>V: Revoke old credential/trust
    O->>T: Probe old credential/token per target capability
    T-->>O: Verified outcome / residual exposure
~~~

**Note:** never use real production secrets as test fixtures. Distinguish **revoked client credentials** from **previously issued access tokens**: self-contained JWTs remain valid until expiry unless the Resource Server performs additional revocation checks.

### When Credential Compromise Is Suspected

Do not maintain overlap solely for "zero downtime" at all costs. Playbooks must identify:

- Impacted principals, target grants, audiences, tenants, and consuming jobs.
- Blocking capabilities at Authorization Server, Resource Server, DB, and network.
- Previously issued access tokens/sessions that may remain alive.
- Incident owner and recovery via a narrower new identity/permission set.
- Evidence of APIs/DBs rejecting old credentials within acceptable SLA.

**Never log credential values in audits/tickets during investigation**; use credential IDs, safe token IDs/correlations, timestamps, and protected evidence references.

## 23. Retries, Idempotency, and Concurrency: Correctness Is Part of Security

Batches commonly face failures:

- Scheduler triggers twice.
- Pod/job crashes after DB write before confirming success.
- API times out though downstream committed.
- Message queue redelivers an event.
- Catch-up run executes after downtime or daylight-saving shifts.
- A new version runs concurrently with an old version.

If a job holds **write, payment, delete, or export** rights, duplicate execution causes damage even when identity and authorization are valid.

### Minimum Design Measures

| Measure | Purpose | Limitation |
| --- | --- | --- |
| **Business idempotency key** | Same business period/operation takes effect once per contract. | Poorly scoped keys can skip or mis-block work. |
| **Unique constraint / upsert** | Prevents duplicate DB rows. | Does not prevent side effects in external systems. |
| **Transaction/outbox** | Ties DB commits to emitted events. | Needs idempotent consumers and proper retries. |
| **Distributed lock/lease** | Limits parallel runs of one batch scope. | Requires handling lease expiry/clock drift; locks do not replace idempotency. |
| **Concurrency policy** | Controls scheduler-level overlap. | Does not cover manual triggers, other runners, or orphan jobs. |
| **Deadline/timeout** | Prevents hung processes holding credentials indefinitely. | Mid-transaction cancellation needs recovery. |
| **Reconciliation run** | Detects missing/duplicate output post-retry. | Never an excuse to drop authorization controls. |

### Idempotency Key Example

~~~text
jobId        = finance-daily-report
businessDate = 2026-11-23
tenant       = tenant-vn
operation    = generate-summary

idempotencyKey = stableHash(jobId, businessDate, tenant, operation)
~~~

The key must stay stable so retries of the same task do not duplicate writes, while differentiating intentionally new runs. Never generate a random new key on every retry if the goal is business deduplication.

### Do Not Equate Exactly-Once Scheduling with Exactly-Once Effect

Even when a scheduler normally launches one job on schedule, **runtimes can retry, networks can time out, and external systems can commit before acknowledgements arrive**. Correctness must be guaranteed via **business transaction semantics, idempotency/reconciliation**, and fault testing.

## 24. Data Risks: Inputs, Outputs, Logs, Staging, and Retention

A batch account must be authorized across the **entire data flow**, not only source reads.

~~~mermaid
flowchart LR
    IN["Data source<br/>Tenant / Classification"] --> B["Batch process<br/>Validation + transforms"]
    B --> ST["Staging / Temp files"]
    B --> OUT["Output bucket / DB / API"]
    B --> LOG["Metrics + Logs"]
    IN --> P["Data Owner Policy"]
    P --> B
    P --> OUT
    P --> ST
~~~

### End-to-End Controls

1. **Input authorization:** job cannot read data outside approved tenant, time range, or classification.
2. **Data validation:** never blindly trust input files or events, especially when the batch writes to production.
3. **Staging permissions:** temp files are never world-readable; purge post-processing per retention.
4. **Encryption:** TLS in transit and encryption at rest per data policy.
5. **Output ACLs:** only authorized groups/apps receive reports; avoid public buckets/share links.
6. **Logging:** avoid pushing PII/secrets into error stack traces, debug CSVs, and monitoring.
7. **Deletion authority:** cleanup jobs must honor retention holds/legal rules, never deleting broadly just because SQL DELETE exists.
8. **Downstream access:** if moving data to BI/SaaS, verify recipient tenant/data-processing policies.

**Read-only at the source does not mean low risk** if the job can export millions of records into poorly protected storage.

## 25. Monitoring a Batch Account: "Did Not Run" Is Also an Event

IAM often watches only when a principal **uses permissions**. Batch jobs must also monitor **expected run schedules**, because missed runs omit financial/compliance tasks and cause owners to forget accounts.

| Signal | Question |
| --- | --- |
| Scheduled/expected run | Did the job trigger on schedule and timezone? |
| Started/completed/failed | Was there one clean run or abnormal retries? |
| Duration/timeout | Is the job running abnormally long or hanging with credentials? |
| Execution principal ID | Did account/runtime change outside approved deployments? |
| Token issuance | Were tokens requested off-hours, from strange hosts/issuers, or different scopes? |
| Resource access | Were API/DB actions outside business need, tenant, or dataset? |
| Output integrity | Are reports/records complete, non-duplicated, and properly classified? |
| Credential use | Were old keys used post-rotation or secrets used in another environment? |
| Owner review | Who handles alerts, are they ACTIVE, and do they know the runbook? |
| Decommission drift | Is the job retired while credentials are still being used? |

### Difference Between "Unused" and "Unobserved"

If legacy API keys lack logs, **no observed usage** does not prove the credential is dormant. For annual jobs, a 90-day window is not representative either. Reviews must record **measurement window, telemetry sources, coverage, and periodic cadence**.

### Minimum Audit Event

~~~yaml
eventType: BATCH_EXECUTION_AUTHORIZATION
jobRef: finance-daily-report
runRef: run-20261123-0200
runtimePrincipalRef: batch-finance-prod
targetPrincipalRef: finance-api-client-report
action: reports.summary.read
targetRef: finance-api
tenantRef: tenant-vn
policyVersion: report-batch-v3
decision: ALLOW
observedAt: "2026-11-22T19:00:00Z"
credentialRef: workload-trust-17
tokenValueLogged: false
~~~

This is an illustrative **descriptive schema, not a standard audit format**. Recording both runtime and target identities separates **orchestrator, job, and API principal permissions**, aiding investigation if credentials are used outside the scheduler.

## 26. Readback, Effective Access, and Revocation Verification

**The completion criterion for a revocation task is not merely sending a disable/delete command.**

### Three Layers of Evidence

| Layer | Example Evidence | Limitation |
| --- | --- | --- |
| **Control-plane command** | Ticket approved; IdP/SCIM/API returns success. | Shows only that the change request was received/processed. |
| **Target readback** | Principal/grant/role/trust/key no longer in config. | Caches, tokens, sessions, or other paths may still ALLOW. |
| **Effective authorization proof** | API/DB denies out-of-policy actions in scope, with zero side effects. | Requires testing PEP paths with sufficient coverage on right target. |

**Concluding VERIFIED requires adequate evidence across required targets.** If a legacy target lacks readback support, mark UNVERIFIED with compensating controls rather than assuming access is gone.

### Typical Revocation Timeline

~~~text
16:00  Decommission approved, desired access = none.
16:01  Scheduler disabled.
16:03  OAuth app grant removed.
16:04  Federation trust disabled.
16:05  Target configuration readback confirms grant removed.
16:10  Legacy PAT still allows export via old endpoint.
16:12  PAT revoked.
16:14  Probe old endpoint returns policy DENY, no output created.
~~~

If the policy deadline was 16:10, the task **breached SLA**, even though verified at 16:14. Reporting 16:03 as the completed revocation timestamp is inaccurate.

### Verifying True DENY

An HTTP 503 from an API outage or timeout does not prove authorization denial. Use a **positive control** proving the API is healthy alongside a **negative test** on the same authorization logic, verifying no files, updates, or queue messages are produced out of bounds.

## 27. Java Pseudocode: Batch Job Fetching Tokens, Scoping, and Idempotency

The model below shows the **client side** of a job using a workload credential provider. This is **pseudocode**, not a runnable SDK.

~~~java
import java.time.LocalDate;

record ApprovedJobContext(
    String jobId,
    String tenantId,
    LocalDate businessDate,
    String expectedAudience
) {}

interface TrustedWorkloadCredentialProvider {
    String getAccessToken(String targetAudience, String approvedScope);
}

interface ReportApi {
    ReportData getSummary(
        String accessToken,
        String tenantId,
        LocalDate businessDate
    );
}

final class DailyReportBatch {
    private final TrustedWorkloadCredentialProvider credentials;
    private final ReportApi api;
    private final RunDeduplicationLedger ledger;
    private final ReportOutput output;

    void execute(ApprovedJobContext context) {
        // Context must originate from the approved job definition, never
        // accepting arbitrary tenantId or target from untrusted inputs.
        String key = context.jobId() + ":"
            + context.tenantId() + ":" + context.businessDate();

        if (!ledger.tryStartAtomically(key)) {
            return; // Duplicate run; handle retries per ledger contract.
        }

        try {
            String token = credentials.getAccessToken(
                context.expectedAudience(), "reports.summary.read");
            ReportData report = api.getSummary(
                token, context.tenantId(), context.businessDate());

            output.publishAtomically(key, report);
            ledger.markCompleted(key);
        } catch (Exception error) {
            ledger.markRetryableFailure(key);
            // Log error safely; never log tokens or sensitive data.
            throw error;
        }
    }
}
~~~

### What Production Implementations Must Add

- **Ledger** must persist state durably with concurrency control and distinguish failures occurring after output commits.
- **publishAtomically** needs an idempotent contract with storage/APIs; external operations rarely share one transaction.
- **Credential provider** must use trusted SDKs/identity platforms, never custom assertion parsing that skips signature verification.
- **Token expiry** must be handled for long-running jobs; never cache indefinitely in a singleton.
- **Tenant/resource authorization** is both client policy and target API/DB responsibility; client validation never replaces PEPs.
- **Exception handling** must prevent infinite retries and keep secrets/PII out of logs.

**This structure illustrates responsibility layers** and does not claim exactly-once distributed side effects from the ledger method alone.

## 28. Java Pseudocode: Target API Checking the Batch Principal

The Resource Server must validate **tokens at the framework layer first**, then decide based on verified app principal, action, tenant, and resource.

~~~java
import java.util.Set;

record VerifiedAppPrincipal(
    String principalId,
    String tokenAudience,
    Set<String> grantedScopes,
    boolean trustedToken,
    boolean active
) {}

record ReportResource(String tenantId, String classification) {}

final class ReportAuthorization {
    boolean canReadSummary(
        VerifiedAppPrincipal app,
        ReportResource resource) {

        if (app == null || resource == null) {
            return false;
        }

        return app.trustedToken()
            && app.active()
            && "finance-report-prod".equals(app.principalId())
            && "finance-report-api".equals(app.tokenAudience())
            && app.grantedScopes() != null
            && app.grantedScopes().contains("reports.summary.read")
            && "tenant-vn".equals(resource.tenantId())
            && "INTERNAL".equals(resource.classification());
    }
}
~~~

**`VerifiedAppPrincipal` must be constructed only after middleware validates issuer, signature/keys or introspection, expiry, audience, and token type**; never populate it from arbitrary client HTTP headers. The resource checks shown are **illustrative**; real policies evaluate classification levels, purpose, entitlement versions, and application rules.

## 29. Governance Record and Lifecycle States

A batch account management record may look like this:

~~~yaml
batchIdentityId: batch-finance-report-prod
job:
  id: daily-finance-summary
  applicationId: finance-reporting
  businessPurpose: Generate internal financial summary report
  schedule:
    expression: "0 2 * * *"
    timeZone: Asia/Ho_Chi_Minh
    maxExpectedRuntimeMinutes: 30
  ownerTeam: finance-platform
  businessOwnerRef: finance-data-owner
  versionRef: finance-report-v3
runtime:
  environment: production
  orchestrator: kubernetes-cronjob
  namespace: finance-prod
  serviceAccountName: finance-report-batch
targetAccess:
  target: finance-report-api
  workloadPrincipalRef: finance-report-prod
  tenantId: tenant-vn
  approvedActions: [reports.summary.read]
  approvedGrantRef: ar-batch-208
authentication:
  method: WORKLOAD_IDENTITY_FEDERATION
  trustRef: finance-prod-trust-04
  noStaticSecret: true
controls:
  interactiveLoginDisabledWhereApplicable: true
  riskTier: MEDIUM
  runIdempotencyRequired: true
  nextAccessReview: "2027-02-23"
lifecycle:
  state: ACTIVE
  startedAt: "2026-11-23T00:00:00Z"
  decommissionTrigger: application-retirement
verification:
  lastPositiveTestRef: report-allow-741
  lastNegativeTestRef: report-deny-742
~~~

This is an **illustrative schema**, not a universal standard across schedulers/IdPs. Some platforms do not support every field shown. Flags like **noStaticSecret** and **interactiveLoginDisabledWhereApplicable** are meaningful only when verified, not self-proving.

### Proposed States

| State | Meaning | Expected Effective Access |
| --- | --- | --- |
| **REGISTERED** | Need and owner recorded; no grants issued yet. | No runtime access. |
| **APPROVED** | Trust/permissions approved by business and IAM. | Not active until provisioned. |
| **PROVISIONING** | Connector/scheduler creating runtime/target accounts. | Not yet declared complete. |
| **ACTIVE_VERIFIED** | Policy, trust, grants, and API tests pass. | ALLOW in scope, DENY out of scope. |
| **SUSPENDED** | Job paused per policy/incident. | Sensitive access blocked within SLA. |
| **CHANGING** | Mover for owner, environment, grant, credential, or schedule. | Old and new rights do not overlap against policy. |
| **DECOMMISSIONING** | Stopping runs and revoking permissions/trusts. | Residual tokens/credentials may persist; monitor. |
| **DECOMMISSIONED_VERIFIED** | Required targets proved access removed. | DENY revoked actions, except approved exceptions. |
| **UNVERIFIED/REMEDIATION** | Full confirmation impossible or access persists. | Must not be reported safely closed. |

Systems may use different state names, yet must **separate governance decisions, execution, and verification**. Deleting a job in the scheduler does not automatically transition all access to `DECOMMISSIONED_VERIFIED`.

## 30. Practical Scenario: Daily Reconciliation Batch

### Context

A company uses **Finance API, PostgreSQL reporting, and object storage**. Job **finance-daily-report** runs daily at 02:00, aggregating VN tenant invoices and writing an internal CSV report. The job is migrating from a cron VM to a Kubernetes CronJob.

Business requirements:

- Read only **approved summary data** of tenant VN.
- Write results to **storage prefix `finance/reports/daily/`** with restricted download access.
- No permission to approve payments, export unauthorized PII, or delete source data.
- Generate **one logical report** per business date, even across retries.
- Assign accountable owner/on-call and alert on missed runs.

### Step 1 — Inventory Current Risks

| Current State | Issue | Required Change |
| --- | --- | --- |
| Cron runs under shared admin account. | Many jobs share credentials; unclear attribution. | Create dedicated runtime/target principal for `finance-daily-report`. |
| Script embeds DB password. | Secret may leak in repos/backups/logs. | Move to workload identity or vault; rotate exposed password. |
| DB role has schema-wide SELECT and UPDATE on source data. | Overbroad permissions. | Grant only required view; remove source UPDATE. |
| Writes files to shared drive. | Reports downloadable by unauthorized users. | Dedicated bucket/prefix with classification-appropriate ACLs/encryption/retention. |
| No run ID/idempotency. | Retries create duplicate reports or corrupt state. | Stable key by job+businessDate+tenant. |
| Former owner transferred teams. | No one accountable for credentials or incidents. | Hand over ownership; revoke old repo/vault access. |

### Step 2 — Define Desired State

~~~text
Job               = finance-daily-report
Runtime           = Kubernetes namespace finance-prod
K8s ServiceAccount= finance-report-batch
Target principal  = finance-report-prod
Auth model        = workload federation (if platform supports)
Finance API       = reports.summary.read, tenant-vn
PostgreSQL        = SELECT reporting.daily_finance_summary (if DB still used)
Output            = write-only appropriate prefix + readback/validation
Schedule          = 02:00 in approved timezone
Business key      = tenant + businessDate + report type
Owner             = finance-platform + finance-data-owner
~~~

Design does not automatically grant Finance API access merely because the pod uses a Kubernetes ServiceAccount; separate **federation trust and app/API grants** are required.

### Step 3 — Provision, Verify, and Hand Over

1. IAM verifies owner/job version/runtime mapping and approves narrow app grants.
2. Platform creates ServiceAccount, workload binding, and reviewed CronJob configuration.
3. Finance API accepts only tokens with matching issuer/audience/client.
4. Data owner verifies tenant policy and source classification.
5. Storage owner verifies prefix/download permissions, avoiding public output.
6. Job runs on test data: VN tenant reports **ALLOW**, SG tenant **DENY**.
7. Verify **raw PII export, payment approval, and DB DROP/GRANT** are denied.
8. Scheduler retries the same business date: no duplicate logical report produced.
9. System audits principal, run ID, owner, and policy version without credentials.

### Step 4 — Mover: Changing Function and Ownership

A quarter later, Finance wants the job to also push data to BI SaaS. Do not simply add BI credentials into the old job:

- Check the BI service principal has narrow audience/permissions and the right tenant.
- Determine if PII is present and which consent/data-processing policies apply.
- Evaluate splitting **extract/transform** from **publish** jobs to limit credential exposure.
- Verify output/encryption/retention on the BI side, not just source read success.
- Owner/team or trust changes must revoke former owner rights and unneeded grants.

If BI import is a separate workload, do not assume it needs direct access to Finance API or PostgreSQL.

### Step 5 — Leaver: Decommissioning and Finding Residual Tokens

Once reporting is replaced by a built-in Finance Portal feature, the business owner approves stopping the job:

~~~text
08:00  Decommission approval effective.
08:02  CronJob suspended / no new runs expected.
08:05  Finance API grant revoked.
08:07  Federation trust binding disabled.
08:08  K8s ServiceAccount and obsolete config removed after dependency check.
08:10  Target readback reports no active grant.
08:15  Legacy DB credential unexpectedly still authenticates.
08:20  DB credential revoked and session access checked.
08:23  Verified DENY at required API/DB paths.
~~~

**Never conclude the job lost access at 08:02 or 08:05.** Account for legacy DB paths and actual API/DB denials. If the SLA deadline was before 08:20, record an **SLA breach** even though verification finished at 08:23.

### Scenario Conclusion

What matters is not choosing cron vs. Kubernetes, but **binding identity to the job, least privilege across layers, owner/JML governance, reliable operations, and verified deprovisioning**.

## 31. Second Scenario: Settlement Batch with Duplicate-Execution Risk

### Context

An event-driven settlement batch creates end-of-day payouts. It requires **`payment.settle`**, distinct from an independent checker's **`payment.approve`**. If the job restarts after a timeout, a payout may have transitioned state while the success callback was lost.

**Safety conditions:**

- Settlement job processes only **APPROVED** payments within authorized tenant/limits.
- Service principal cannot create or self-approve payments.
- Transaction operations use a **stable idempotency key** by payment ID and operation.
- Backend verifies status/limits and version **inside an appropriate transaction**.
- If downstream committed without an ack, reconciliation detects it rather than creating a new transaction.
- Job owner and process owner are independent under approved SoD.
- Audits record technical actor, originating payment approval, and external settlement reference.

### Negative Cases to Test

| Case | Expected Result |
| --- | --- |
| Settlement not yet approved. | DENY, no external payment. |
| Job replays same settlement key. | No double payout. |
| Staging token calls production settlement. | DENY. |
| Job edits beneficiary then settles itself. | DENY per SoD/business policy. |
| AS/STS outage prevents token fetch. | Never fall back to shared admin secret. |
| API times out post-commit. | Reconcile via idempotency key; never blindly create new payment. |
| Credential revoked mid-run. | Respect token/state checks and incident SLA; no bypass. |

**Proper authorization is insufficient if business effects can repeat and cause financial loss.** Batch accounts must pair IAM controls with transaction integrity and idempotency.

## 32. Batch Account Testing Matrix

To verify security controls, use **test principals, synthetic data, and authorized environments**, testing actual execution paths. Never extract production secrets or execute real financial transactions outside authorized test scopes.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| BA01 | Job uses approved workload identity, calls `reports.summary.read` for right tenant. | ALLOW. |
| BA02 | Knows only `client_id`, lacks matching secret/trust. | AS issues no token. |
| BA03 | Token carries untrusted issuer or signature. | Resource Server rejects. |
| BA04 | Token meant for CRM API used at Finance API. | DENY due to audience mismatch. |
| BA05 | Access token expired or not-before not yet reached. | DENY per verifier. |
| BA06 | Read-only job requests export/delete. | DENY at endpoint/PEP. |
| BA07 | Tenant VN job requests tenant SG data. | DENY at resource tenant boundary. |
| BA08 | Staging pod attempts to assume production role via federation. | Trust policy denies. |
| BA09 | Runtime outside approved namespace/repository. | Not issued production credentials. |
| BA10 | K8s ServiceAccount exists without Finance API grant. | Cannot automatically read Finance. |
| BA11 | User permitted to edit CronJob tries unapproved image/command change. | Admission/approval/control-plane guard blocks unapproved change. |
| BA12 | Job configured to run as root without needing privilege. | Policy/hardening review flags and requires privilege reduction. |
| BA13 | Cron script file writable by unauthorized user. | File permission/change review FAILS. |
| BA14 | systemd service exposes credential in command line. | Finding requires remediation/rotation. |
| BA15 | Windows gMSA used by a host outside allowlist. | Host eligibility/access blocks it. |
| BA16 | DB batch role SELECTs view, attempts DROP table. | Database DENY. |
| BA17 | DB batch role SELECTs report, attempts reading unapproved PII table. | Database DENY on exact object. |
| BA18 | Job has source read rights, output bucket is public. | Data flow/security review FAILS. |
| BA19 | App-only API token; user requests object they lack rights to. | Backend blocks confused deputy. |
| BA20 | Batch logs print access token/DB password on exception. | Security regression FAILS; redact and handle secret exposure. |
| BA21 | New credential works, old credential still authenticates. | Do not close rotation; continue revoke/verify. |
| BA22 | Old secret revoked, old access token still ALLOWs at RS. | Log residual exposure and remediate within SLA. |
| BA23 | Human owner Leaver while batch job keeps business purpose. | Transfer owner, revoke former human access, do not auto-delete valid job. |
| BA24 | Job stopped running while principal retains cloud admin role. | Access review/decommission finding. |
| BA25 | CronJob deleted while local PAT still exports via SaaS. | REVOKE not VERIFIED; handle PAT. |
| BA26 | Stale Mover event arrives post-decommission and recreates grant. | Current revision/idempotency blocks regrant. |
| BA27 | Two runs for the same business date run concurrently. | Idempotency/concurrency guard prevents double effect. |
| BA28 | DB commit succeeds, API times out, scheduler retries. | Reconciliation prevents duplicate business writes. |
| BA29 | Catch-up run triggers post-downtime via persistent timer. | Business date/idempotency policy ensures accurate outcome. |
| BA30 | CronJob concurrencyPolicy Forbid while manual Job also runs. | Business-layer guard prevents duplicates. |
| BA31 | Job exceeds active deadline after partial data writes. | Recovery/transaction reconciliation prevents data corruption. |
| BA32 | Batch can create and approve the same payment. | SoD/transaction control denies conflicting chain. |
| BA33 | Two differently named service accounts controlled by one person to self-approve. | SoD review evaluates effective controller, not just differing usernames. |
| BA34 | Reviewer self-approves grant for principal they manage when policy forbids. | Approval API rejects self-approval. |
| BA35 | Target API returns 503 on negative probe. | Do not count as VERIFIED DENY; distinguish outage. |
| BA36 | Target role removed via SCIM, cache/local ACL still ALLOWs. | Remediation continues; do not close revocation. |
| BA37 | Batch idle 90 days yet is a valid annual tax/DR job. | Do not auto-delete just for dormancy; inspect owner and runbook. |
| BA38 | API policy returns DENY while async export still writes file. | FAIL no-side-effect; enforce PEP on worker/async paths. |
| BA39 | Scheduler trigger fails with no run record. | Missed-run alert triggers; owner remediates. |
| BA40 | Legacy target cannot read back keys/trusts. | Display UNVERIFIED with controls/risk owner. |

### Test Oracle and Coverage

**PASS/FAIL expectations must derive from current policy/approvals/owners**, never treating the production authorization engine's own output as the sole oracle. Each suite needs:

1. A **positive control** proving the endpoint/DB is healthy.
2. A **negative probe** for out-of-scope actions, tenants, and resources.
3. Verification of **zero side effects** on write/delete/export jobs when denied.
4. Verification of **principal mapping** across scheduler, runtime, Authorization Server, and target.
5. Tests for **both current permissions and post-Mover/Leaver permissions** by snapshot and effective timestamp.
6. Failure/retry/idempotency tests under **network timeouts, process crashes, and duplicate triggers**.
7. Recording **environment, version, effectiveAt, observedAt, and evidence references**, never tokens.

### Accurate Failure Classification

A job exiting with **code 0** might have over-read or written to the wrong tenant; an API returning **403** could be an authorization deny or a gateway block upstream of the business PEP; an API returning **503** is an outage, not proof of policy DENY. Testing must evaluate **security outcomes and business effects**, not status codes alone.

## 33. KPIs and Measuring Batch Account Control

| Metric | Meaning | Pitfall |
| --- | --- | --- |
| **Owner coverage** | Share of batch principals with valid owner and contact. | Owner became Leaver while catalog stays stale. |
| **Identity separation coverage** | Share of jobs with properly bounded runtime/target identities. | Shared admin principals serving many jobs can hide. |
| **Standing privileged grants** | Sensitive rights active outside execution windows. | Running a few minutes does not mean short-lived entitlements. |
| **Unapproved/wildcard permissions** | App/DB/cloud grants exceeding approved need. | Comparing role names alone is insufficient; measure effective capability. |
| **Credential age/rotation compliance** | Secrets/keys/certs policy-compliant with verified rotation. | Minting a new key does not invalidate the old one. |
| **Legacy shared-account count** | Accounts shared across multiple jobs/owners. | Never cut access causing downtime before mapping dependencies. |
| **Dormant batch principals** | No observed runs/API calls within observation window. | Annual jobs or log gaps are not automatically excess. |
| **Scheduler drift** | Command/image/trigger differs from approved job definition. | Do not inspect only job/cron names. |
| **Cross-env trust findings** | Staging/dev able to assume/access prod against policy. | Must cover identity providers and target resources. |
| **JML residual access** | Batch/job/owner Leaver while grants/keys remain usable. | Must measure at target and PEP. |
| **Verified deprovision latency** | Time from `effectiveAt` to verified DENY at required targets. | Never use CronJob deletion or HTTP success as endpoint. |
| **Unverified target coverage** | APIs/DBs/SaaS where actual access cannot be verified. | Unknown does not equal zero risk. |
| **Missed-run/duplicate-run rate** | Operational schedule and retry defects. | Not purely identity posture, yet impacts business integrity. |
| **Unauthorized side-effect count** | Out-of-scope job still wrote files/updates/payments. | Separate attempted DENYs from completed violations. |

### Revocation Latency Measurement Example

~~~text
decommission effectiveAt = 2026-11-23 08:00:00
last required target verifiedAt = 2026-11-23 08:23:00
revocation latency = 23 minutes
~~~

If only two of three targets have negative evidence, **there is no final `verifiedAt` for the full scope**, and latency cannot be published as complete. Track **verified subset, missing targets, critical grants, and owners** separately.

### Illustrative Formula

\[
\text{Verified Revocation Coverage} =
\frac{\text{Required targets with DENY evidence}}
{\text{Total required targets in scope}}
\times 100\%
\]

If 9/10 targets are verified, coverage is **90%**, not "100% revocation succeeded." The one unchecked target might be the highest-impact production admin path, so track **risk-weighted coverage** alongside raw counts.

## 34. Common Mistakes in Managing Batch Accounts

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using employee login for jobs. | Leaver/rotation breaks jobs; ambiguous ownership. | Dedicated runtime/target service principals. |
| Using one shared admin account for all crons. | Huge blast radius; unclear which job used rights. | Split by risk/task/environment; remove excess grants. |
| Reviewing only cron job names, ignoring commands/owners. | Altered scripts/commands go undetected. | Approve/version definitions and control-plane edit rights. |
| Treating OS `nologin` as blocking API access. | Tokens or credentials remain usable. | Check each identity/credential at the target. |
| Hard-coding passwords in scripts or images. | Secrets replicate across CI/backups. | Vault/workload federation and rotation. |
| Letting dev assume production roles. | Dev compromise opens production. | Strict issuer/subject/env trusts and deny tests. |
| Giving batch accounts full-DB SELECT for convenience. | Data leaks/unneeded SQL capabilities. | Minimal view/table/procedure permissions. |
| Treating an issued token as permitting all API calls. | Missing resource/tenant enforcement. | PEP validates tokens and authorizes per action. |
| Setting role expiry when target does not enforce it. | Residual rights outside the window. | Revoke capabilities, readback, and SLAs. |
| Deleting scheduler tasks and calling it decommissioned. | App grants/secrets/API keys remain. | Revoke all paths and run negative probes. |
| Sharing secrets across many jobs. | Impossible to rotate/revoke independently; weak attribution. | Separate principals or credentials by scope. |
| Checking only source reads, ignoring output ACLs. | Data leaks via buckets/reports. | End-to-end data-flow review through outputs and logs. |
| Assuming `concurrencyPolicy` means exactly-once. | Duplicate triggers/timeouts cause double writes. | Idempotency, ledgers, reconciliation, transaction controls. |
| Retrying with a brand-new key every time. | Creates duplicate transactions instead of deduplicating. | Stable idempotency key per business operation. |
| Ignoring credential expiry mid-run. | Job fails or falls back insecurely. | Controlled SDK refresh/TTL handling. |
| Deleting jobs immediately when human owner leaves. | Disrupts legitimate business operations. | Transfer owner, revoke personal rights, evaluate rotation. |
| Skipping batch account reviews because "not a person." | Orphaned principals and standing admin rights. | Inventory, owner attestation, access reviews. |
| Reading only IdP/SCIM, ignoring DB/SaaS API keys. | Local permissions go ungoverned. | Target inventory, reconciliation, and revoke proofs. |
| Treating 503 as DENY evidence. | Outages mistaken for security enforcement. | Positive controls and policy decision evidence. |
| Logging tokens in audits for easier debugging. | Creates a new credential store. | Safe refs/correlation IDs, redaction, retention. |
| Counting batch accounts instead of permissions. | One global admin account masks severe risk. | Measure effective rights and risk-weighted blast radius. |
| Failing to track missed runs. | Job stops running while account and rights linger. | Schedule monitoring, health alerts, owner escalation. |

## 35. Batch Account Implementation and Acceptance Checklist

1. **Clear job identification:** job ID, business purpose, code/version, owner, and lifecycle state.
2. **Three identity layers separated:** scheduler/control plane, runtime principal, downstream API/DB principal.
3. **Purpose-built non-human accounts:** no personal passwords or shared admins by default.
4. **Environments and tenants:** dev/staging/prod, test/prod data, and customer tenants isolated by risk.
5. **Valid owners:** active business owner, technical owner, on-call, and escalation.
6. **Change authorization:** only authorized staff edit schedules, commands, images, service accounts, and secret refs.
7. **Workload provenance:** issuer/subject/audience/runtime bindings verified when using federation.
8. **Credential protection:** vault/KMS/managed credentials; no secrets in source, CLI args, env snapshots, or logs.
9. **Credential rotation:** owner, expiry, cutover plan, old-key revocation evidence, and incident response.
10. **Least privilege:** action/resource/schema/prefix/tenant permissions exact; no wildcards.
11. **DB permissions:** no DBA if SELECT-only; proper TLS/connection policies, role memberships, and views.
12. **Target API authorization:** issuer, signature/keys, audience, token type, time, and resource-level policies checked.
13. **Kubernetes/OS isolation:** dedicated ServiceAccount/UID, file/volume permissions, runtime hardening, host/network controls.
14. **Interactive login restrictions:** interactive login disabled where applicable; never confused with blocking execution.
15. **SoD and delegated control:** no self-creation/approval or log tampering; evaluate controllers spanning multiple technical principals.
16. **Scheduling:** timezone, triggers, deadlines, retries, backfills, change windows, and schedule drift monitored.
17. **Idempotency:** business keys, transaction consistency, deduplication, and timeout/duplicate handling.
18. **Data protection:** input/output classification, temp files, output ACLs, encryption, retention, and audit redaction.
19. **Access requests/approvals:** grants and trusts approved per snapshot with risk/SoD owners.
20. **Joiner:** credentials/trusts/grants provisioned accurately; positive/negative probes pass.
21. **Mover:** changing job/owner/tenant/runner requires re-approval and revoking old rights/trusts.
22. **Owner Leaver:** transfer ownership and revoke departing person's access without auto-deleting valid workloads.
23. **Job Leaver:** deleting schedules is one step; remove related principals, grants, trusts, API keys/PATs, and sessions/tokens.
24. **Effective revoke verification:** target readback + API/DB DENY within scope and SLA; never equate HTTP 200/204 with VERIFIED.
25. **No breakage of valid functions:** positive controls confirm other jobs keep running post-deprovision.
26. **Fault tests:** scheduler outages, token expiry, stale caches, policy timeouts, retries, network partitions, and event replays.
27. **Monitoring:** expected runs, failures, runtime, token issuance, anomalies, unapproved grants, and critical coverage gaps.
28. **Auditing:** job/run IDs, trusted principals, policy versions, actions, decisions, timestamps, and secret-free evidence refs.
29. **Access reviews:** owner attestation, dormant/unowned principals, credential age, privilege-hours, and wildcards.
30. **Closure/sign-off:** mark PARTIAL/UNVERIFIED if required targets cannot be verified; never hide residual access.

**Acceptance principle:** A batch account is well governed when **the legitimate job runs its exact task on schedule**, while **the identity cannot perform actions out of scope, cross-tenant, cross-environment, or after access must be revoked**.

## 36. Self-Check Questions

**Q1.** What is a batch account? Must every batch job use a single account type named BatchAccount?

**Answer:** A batch account is a non-human identity concept for batch-processing jobs. Implementations may be OS accounts, Windows gMSAs, Kubernetes ServiceAccounts, OAuth service principals, DB logins, or other workload identities; no single object type fits every platform.

**Q2.** Why separate scheduler identity, execution identity, and target principal?

**Answer:** Who edits schedules/commands, the process running at runtime, and the principal accepted by APIs/DBs are **three distinct privilege boundaries**. Revoking one layer does not guarantee the other layers lost access.

**Q3.** Does a job running 15 minutes daily automatically qualify as time-bound access?

**Answer:** No. OAuth grants, DB roles, or credentials may remain usable 24 hours a day even if the scheduler launches the process for 15 minutes. Separate runtime duration, token TTL, and entitlement expiry.

**Q4.** Why shouldn't an employee's admin account run background jobs?

**Answer:** Credentials get shared, creating excessive privilege, weak auditing, and HR dependency. When that person becomes a Leaver, the job either breaks or keeps using uncontrolled residual credentials.

**Q5.** What does gMSA provide, and does it grant Finance API permissions?

**Answer:** gMSA helps manage Windows identities/credentials in supporting environments. It does not grant API/DB permissions; targets still require separate grants and authorization checks.

**Q6.** Can a Kubernetes CronJob using a ServiceAccount automatically access cloud/Finance APIs?

**Answer:** No. A Kubernetes ServiceAccount is a cluster identity. Cloud/API access requires trust/federation or separate credentials, plus dedicated grants/scopes and resource policies.

**Q7.** Why isn't `concurrencyPolicy: Forbid` enough to guarantee payouts occur once?

**Answer:** It affects only CronJob scheduler overlap; manual triggers, retries, timeouts, or external commits can still occur. Idempotency keys, transaction guards, and reconciliation are needed.

**Q8.** Can a batch job with `reports.read` export all data across all tenants?

**Answer:** No. Resource Servers must check audience, scopes/app roles, tenants, and resources/classifications; APIs must never treat a broad scope as permission to read all objects.

**Q9.** Why does disabling interactive login not prove an account is safe?

**Answer:** App-only credentials/tokens can still call APIs or DBs. Protect secrets/trusts and verify actual target permissions.

**Q10.** When a batch account's owner leaves, should the job be deleted immediately?

**Answer:** No, if the business still needs it. Transfer ownership, remove the former person's rights on schedulers/repos/vaults/trusts, consider rotating credentials, and preserve continuity for valid jobs.

**Q11.** After deleting a CronJob and revoking an OAuth grant, why check local API keys?

**Answer:** API keys/PATs may be managed by SaaS/legacy targets independently of the scheduler or OAuth AS. If a key still works, the batch identity retains a residual access path.

**Q12.** Does an HTTP 503 when probing an old token prove policy DENY?

**Answer:** No. That is an availability error; you need a positive control and authorization DENY evidence from a healthy target.

**Q13.** How can a batch account violate SoD?

**Answer:** One bot might both create and approve payments, or one human might control two distinct service principals to bypass an independent approval step. Evaluate business actors, effective controllers, and enforce checks in backend transactions.

**Q14.** Should a job unused for 90 days always be deleted?

**Answer:** No. It could be a year-end/DR job or suffer from missing log coverage. Verify owner, business calendar, approved need, and risk before revoking; prioritize investigating ownerless/unapproved access.

**Q15.** When can a batch account be reported as successfully decommissioned?

**Answer:** When the job/dependencies are stopped or safely handed over, scoped principals/grants/trusts/credentials are revoked, and required targets have **readback + effective-access DENY evidence** within SLA. Any unverified targets must be explicitly reflected in the status.

**Q16.** Why can read-only permissions still pose severe risk?

**Answer:** A job can read large volumes of sensitive data and write them to an unprotected bucket or share. Check source reads, destination writes, classification, retention, and who can download outputs.

---

**Key takeaway:** **A batch account is an identity serving automated tasks, not a human user's password placed in cron.** Separate **scheduler/control-plane identity, execution/runtime identity, and downstream application/database principals**, enforcing least privilege, workload authentication, secret protection, SoD, schedule/retry/idempotency controls, and data-flow governance. Under the **Joiner–Mover–Leaver** lifecycle, batch jobs have **owners and identities independent of employees**, requiring controlled onboarding, review and revocation of old rights upon changes, and **evidence-backed decommissioning at APIs/DBs/PEPs**. Legitimate work keeps running, while **excess and residual access** are blocked per policy and SLA.
