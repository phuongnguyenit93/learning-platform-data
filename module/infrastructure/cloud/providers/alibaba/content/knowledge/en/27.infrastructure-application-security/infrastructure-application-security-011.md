# Responding to Leaked AccessKeys or Compromised Accounts

In Alibaba Cloud operations, **AccessKeys** are commonly used by applications to call APIs managing ECS, OSS, ApsaraDB RDS, container services, or integrations. If an <code>AccessKey ID</code> and <code>AccessKey Secret</code> (AK/SK) pair leaks, anyone holding it can invoke APIs within the owning identity's permissions. For keys belonging to the **Alibaba Cloud primary (root) account** or an over-privileged RAM user, consequences can include unauthorized resource creation, privilege escalation, network changes, resource deletion, or data access.

Such incidents must be handled as a **security incident**, encompassing detection, blocking credential use, investigating past actions, restoring operations, and preventing recurrence. Simply removing the key from GitHub or changing a password and declaring the system safe is insufficient.

This lesson belongs to the **Infrastructure and Application Protection** chapter of module <code>CLOUD_PROVIDERS_ALIBABA</code>. The running example is an e-commerce platform using VPC, ECS/ACK, OSS, RDS, RAM, ActionTrail, Security Center, and Simple Log Service (SLS). The goal is keeping services secure and resilient while accounting for operational and billing impacts after credential exposure.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish leaked AccessKeys, leaked console passwords, account takeover, and leaked temporary STS tokens.
2. Execute response steps in priority order: **verify → contain → preserve evidence → investigate → recover → monitor**.
3. Disable, rotate, and delete exposed AccessKeys in RAM while controlling application impact.
4. Use **ActionTrail, Security Center, RAM, and Expenses and Costs** to assess incident scope on Alibaba Cloud.
5. Identify and remove persistence, restore secure configurations, migrate apps to RAM roles/STS, and configure alerting.

## 1. Identifying the Incident and Severity

### 1.1. Which Credential Type Leaked?

| Credential Type | Compromise Surface | Priority Action |
|---|---|---|
| **AccessKey ID** alone | Key identifier; cannot sign API calls without Secret. | Verify whether Secret, tokens, or other access leaked alongside it; query history and alerts. |
| **RAM user AccessKey ID + Secret** | Long-lived credential; scope depends on RAM policies and assume-role rights. | Restrict or disable key; rotate; investigate APIs, RAM roles, and related resources. |
| **Root account AccessKey** | Extensive account-wide resource control. | Flag as critical incident; block old key; audit entire account and all created identities. |
| **Console password / MFA / login session** | Risk of console session takeover and security setting tampering. | Recover admin access from a trusted device, change password, re-enroll MFA if compromised, audit sessions and identities. |
| **Temporary STS credentials** | Token issued by assuming a RAM role or workload identity; time-limited. | Identify role, permissions, and token expiry; revoke role policies when active tokens must be invalidated. |
| **Secrets in CI/CD, images, ACK Secrets, ECS** | Leak source may keep issuing or re-exposing new keys. | Isolate leak source, inspect hosts/pipelines, rotate affected credentials before recovery. |

**Key distinction:** seeing only an AccessKey ID does not confirm API request signing is possible; however, once **both ID and Secret** leak, treat the key as compromised even if no anomalous activity appears yet. APIs executed before disabling the key **are not automatically rolled back**.

STS tokens differ from long-lived AccessKeys: rotating the AccessKey used to call <code>AssumeRole</code> does not invalidate previously issued STS tokens. Investigate the role and active temporary sessions separately.

### 1.2. Detection Signals

- Security Center triggers **AccessKey pair leak detection**; Alibaba Cloud notifies via email, message, or console.
- Developers spot an AccessKey Secret in source code, Git history, app logs, CI/CD artifacts, <code>.env</code> files, container images, or screenshots.
- ActionTrail shows anomalous APIs: <code>CreateAccessKey</code>, <code>CreateUser</code>, <code>AttachPolicyToUser</code>, <code>CreateInstance</code>, Security Group changes, or OSS permission edits.
- Sudden billing spikes, new ECS instances in unused regions, created/deleted resources, or bucket access policy changes.
- Console sign-ins from unfamiliar devices or IPs, or changes to security phone/email, MFA, or RAM policies.
- APIs return <code>Forbidden: There is a risk of leakage of this AccessKey.</code> from Alibaba Cloud's protective API restriction mechanism.

**Alert limitations:** per leak-detection scope published September 2026, Security Center scans for AccessKey leaks on **public GitHub repositories**; alerts do not replace secret scanning across other sources. Having **zero alerts** does not prove a key is safe. Restrictive protection also blocks only certain high-risk APIs and never replaces rotating/disabling the key.

### 1.3. Determining Priority

| Scenario | Initial Assessment | Priority |
|---|---|---|
| Root account AK/SK appears publicly. | Account-wide risk, potential full takeover. | **Urgent**: use clean admin rights, isolate credential immediately; investigate multi-region/multi-service. |
| Over-privileged RAM AccessKey shows odd API calls. | Indicators of active exploitation and privilege expansion. | **Urgent**: block further use, audit resources and persistence. |
| Production app AK/SK leaked with no anomaly seen yet. | Key could be abused at any moment; immediate cut could disrupt service. | **High**: choose very short-window isolation/rotation while monitoring concurrently. |
| Only AccessKey ID leaked, no evidence of Secret exposure. | Insufficient evidence for key-pair exploitation yet. | **Investigate immediately**: check leak source, permissions, and history; heighten monitoring. |
| Lost primary account login, recovery info altered. | Risk of losing trusted administrative control. | **Urgent**: engage Alibaba Cloud Support account recovery and governance leads. |

These tiers are internal learning guidance, **not** an official Alibaba Cloud severity matrix. Responders must also factor in personal data, critical systems, cross-account permissions, and regulatory reporting requirements.

## 2. Response Workflow and Guiding Principles

~~~mermaid
flowchart TD
    A[Receive leaked account/AccessKey signal] --> B[Verify credential type, owner, evidence]
    B --> C{Signs of abuse<br/>or high-privilege key?}
    C -->|Yes| D[Block risky key/session immediately<br/>using clean admin identity]
    C -->|Unclear| E[Choose rapid isolation or rotation<br/>accounting for production dependencies]
    D --> F[Preserve evidence, trace ActionTrail]
    E --> F
    F --> G[Check persistence, resources,<br/>data, billing]
    G --> H[Rotate credentials and patch leak source]
    H --> I[Test services and re-verify monitoring]
    I --> J[Complete incident report and prevention]
~~~

In practice, **containment** and **evidence collection** run in parallel rather than waiting to finish investigating before stopping the attacker. If a key is actively causing harm, prioritize restricting or disabling API calls; timestamps, AK IDs, and traces can be queried from logs afterward. Never leave a leaked key active merely to watch what an attacker does.

### 2.1. Roles During Response

| Role | Responsibilities |
|---|---|
| **Incident commander** | Sets priority, timestamps milestones, coordinates system owners and reporting. |
| **Cloud security/IAM** | Identifies RAM identity, disables/revokes access, checks MFA, role trusts, and backdoors. |
| **SRE/Platform** | Audits ECS, ACK, VPC, security groups, updates credentials in runtime/CI/CD, restores function. |
| **App & data** | Reviews OSS/RDS/SLS access logs, potentially read/modified/deleted data, and user impact. |
| **FinOps/Account owner** | Reconciles billing, unauthorized resources, quotas, and opens support tickets when needed. |

Record who approved each change, start/end times, affected systems, and verification outcomes. Never paste plaintext AccessKey Secrets, passwords, or real STS tokens into tickets, group chats, or reports.

## 3. First Minutes: Verification and Containment

### 3.1. Open an Incident Record Safely

Record at least these fields (values below are illustrative):

~~~yaml
incident_id: INC-2026-011
detected_at_utc: "2026-11-29T05:00:00Z"
source: "Security Center alert / secret scan"
suspected_credential_type: "RAM AccessKey"
accesskey_id: "<REDACTED_ACCESSKEY_ID>"
principal: "ram-user-ci-deploy"
first_known_exposure: "repository/build log"
suspicious_events_detected: "unknown"
affected_regions: ["<region-to-check>"]
containment_status: "not-yet-verified"
decision_owner: "security-oncall"
~~~

AccessKey ID is not the Secret, yet remains an identifier requiring controlled sharing. Store alert screenshots or event JSON inside access-restricted evidence storage with timestamps, redacting sensitive values when sharing externally.

### 3.2. Identify Who Owns the Credential and Where It Runs

1. Sign into the **RAM console** using an **uncompromised** administrative identity. For RAM user AKs, look up the user and AccessKey ID. For root AKs, use the root account's AccessKey management page.
2. Check key status, last used timestamp, user/group permissions, directly attached policies, and whether the user holds <code>sts:AssumeRole</code>.
3. In **ActionTrail → AccessKey Pair Audit → AccessKey Event Query**, enter the **AccessKey ID** to inspect accessed services, events, IPs, and resources. This scopes impact quickly, though subject to delay and limited data-plane coverage.
4. Inventory legitimate consumers: ECS services, ACK Pods, serverless functions, CLIs, Terraform, Jenkins/GitHub Actions, scheduled jobs, partner systems, container images, internal apps. Contact owners before disruptive cuts if safe inspection time allows.
5. If signs of active abuse appear, **do not wait to finish a complete app inventory**: isolate immediately and organize recovery afterward.

### 3.3. Isolating a Leaked AccessKey

**RAM user AccessKey:**

- Open RAM console → Identities / Users → select RAM user → AccessKeys tab → locate exact AccessKey ID → **Disable** or **Delete** when appropriate. UI labels change over time; verify the exact ID before acting.
- When both AK/SK leaked or anomalous APIs appear, disable as soon as possible; delete the old key after confirming apps use the new credential.
- **Disable** stops subsequent API calls using that AccessKey. It does not remove resources already created and may cause auth errors in active jobs/apps using that key.
- Per RAM guidance, some disable actions require MFA and show warnings if the key was used recently. Ensure the responder's account can complete security verification.

**Root account AccessKey:**

- Open the primary Alibaba Cloud account's AccessKey management page. If unused, **disable/delete**. If actively used, migrate immediately to a least-privilege RAM user AccessKey or RAM role/STS, update app configs, then disable/delete the root key.
- Because root keys carry vast blast radius, audit all regions, RAM identities, and resources even if the alert mentioned only one app.
- Long term, eliminate root AccessKeys for daily workloads.

**Suspected leaked key that cannot yet be cut immediately in production:**

- Alibaba Cloud guidance notes you can restrict a RAM user with a **deny policy** on high-risk APIs (creating RAM users/keys/roles, attaching policies, deleting resources, editing ACLs), or apply an **AccessKey network ACL / IP allowlist** as needed; these are temporary stopgaps only.
- Pick the narrowest restriction keeping essential workloads alive, monitor key usage, and finish rotation promptly. IP allowlists fail if attackers already control an allowlisted host/runner.
- A deny policy attached to a **RAM user** affects all AccessKeys of that user; confirm principal scope and impact before applying. Never assume a RAM user policy restricts root AccessKeys.
- If attackers are actively creating resources, editing IAM, or exfiltrating data, continuing to keep the key active poses greater risk than downtime; cut API access immediately.

### 3.4. If Console Access Was Compromised

Console passwords, MFA, and login sessions use different mechanisms than AccessKeys. Disabling an AccessKey **does not guarantee** the attacker lost console access.

1. From a trusted admin device and network, recover account ownership, **change passwords** on affected root/RAM accounts, and inspect MFA plus security email/phone settings. If MFA was compromised, unbind and re-enroll per Alibaba Cloud verification steps.
2. Audit newly created identities, AccessKeys, Admin privileges, federation/SSO settings, RAM role trusts, login conditions, and active devices/sessions where console supports session management.
3. Verify and terminate suspicious sessions using supported session management features; never assume changing a password invalidates all existing sessions. Continue auditing ActionTrail.
4. If locked out of the account, never rely on untrusted recovery identities; contact **Alibaba Cloud Support** via official channels to prove ownership. Prepare billing records, resource IDs, and contacts without sending passwords/Secrets.
5. If a RAM user is frozen due to AccessKey leak protection showing <code>Authentication.Block.AccountFrozen</code>, resolve the risky key using the root account first; if still restricted, open a ticket to lift the block after mitigating risk.

### 3.5. Leaked STS Tokens or Role Credentials

STS tokens issued for a RAM role have bounded lifetimes; issuing a new token does not invalidate old tokens. If a token leaked and risk remains active, identify the exact role and services using it. Per RAM documentation on compromised STS tokens, you can **revoke policies attached to the role or delete the role** to invalidate all unexpired tokens for that role; this forceful step disrupts every workload using that role. Then recreate a clean role, restore minimal policies, and tighten trust policies plus <code>sts:AssumeRole</code> rights.

**Do not conflate:** rotating the caller's AccessKey that invoked <code>AssumeRole</code> only blocks future calls with that key; it does not revoke earlier STS sessions. Inspect STS events and target service data-plane logs.

## 4. Safe AccessKey Rotation and Post-Containment Verification

**Rotation** replaces old credentials with new ones across all consumers. For genuinely leaked keys, the end state must leave the old key **completely unusable**. Using two alternating keys on one RAM user enables controlled rollout, yet if **the RAM user itself or host runtime was compromised**, replace the identity/permissions and remediate the entry point.

### 4.1. Controlled Rotation Workflow

1. **Inventory consumers:** ECS services, ACK Pods, CronJobs, CI/CD pipelines, Terraform, desktop tools, hardcoded libraries, partners, and scheduled scripts. Identify owners, environments, secret delivery, and rollout windows.
2. **Provision replacement credentials:** prefer migrating workloads to **RAM roles/STS**. Where a long-lived AccessKey is truly unavoidable, create a new key on a least-privilege RAM user and store its Secret in a secure vault. Per RAM rules, each RAM user allows at most **two AccessKeys**, so resolve two-key limits before creating another.
3. **Update each consumer:** update secrets in secret managers or CI/CD vaults, redeploy services, restart Pods/processes that read secrets only at startup, and confirm API calls succeed under the new identity.
4. **Reconcile critical systems:** verify 2xx rates on valid jobs, watch for <code>InvalidAccessKeyId</code> / <code>SignatureDoesNotMatch</code>, and allow scheduled tasks time to execute. Across multiple regions, verify region-matched endpoints.
5. **Disable the old key:** when safe to cut over, **Disable** the exact AccessKey ID. Confirm calls with the old key fail while watching for missed dependencies.
6. **Delete the old key:** once all consumers run cleanly on the new identity, **Delete** the old key. Deleting in RAM does not scrub copies from Git, logs, artifacts, or laptops; remediate leak sources separately.

> **Risk-first ordering:** the phased flow above fits controlled rotation windows. If the key is actively exploited or overly privileged, disable/block immediately and recover affected apps afterward. Never cite routine rotation convenience to keep an actively abused key alive.

### 4.2. Multi-Layer Dependency Checklist

| Layer | Where AccessKeys Are Commonly Missed | Confirmation Signal |
|---|---|---|
| **Application** | Env vars, YAML properties, Spring Boot configs, SDK credential providers. | App logs show zero auth errors; test API calls pass. |
| **ACK/Kubernetes** | Namespace Secrets, Helm values, GitOps repos, Jobs/CronJobs, image layers. | Pods run new revision; Jobs rerun cleanly without mounting old Secrets. |
| **ECS/VM** | Systemd env files, crontabs, bastion hosts, <code>~/.aliyun/config.json</code>, background daemons. | Services reload/restart cleanly and scheduled jobs succeed. |
| **CI/CD** | Protected variables, external secrets, runner caches, pipeline artifacts/logs. | Pipelines run under new identity; old AK/SK absent from new logs/artifacts. |
| **Partners** | Credentials shared with SaaS, webhook processors, third-party deploy platforms. | Partner confirms old key retired and smoke test passes with evidence. |
| **IaC** | Terraform provider state/configs, automation scripts, resource-management jobs. | State reads/plans succeed with new credentials and no permission-skew diffs. |

**Example verification signals:** deployment pipeline runs via RAM role, ACK app reads its target OSS bucket, ActionTrail logs the expected new caller, and old AccessKey shows <code>Disabled</code> or deleted. Do not treat a single HTTP 200 health check as sufficient if background jobs or scheduled tasks run later.

### 4.3. Replace Broad Keys with Least Privilege

Suppose <code>order-service</code> only needs to read config from one OSS bucket. Never grant <code>AdministratorAccess</code> or account-wide <code>oss:*</code> for convenience. Scope a RAM policy to the exact bucket/prefix and read actions needed. On ECS, use an **instance RAM role** providing temporary credentials instead of embedding AK/SK in files. On ACK, use the workload identity / RAM role mechanism supported by your cluster version and configuration.

If one RAM user serves unrelated apps, split identities by function so one leak does not compromise every system. When an admin user's secret leaks, creating a fresh audited identity is often safer than trusting an uninspected user and workstation.

## 5. Investigation: What Did the Attacker Do?

Blocking credentials prevents future calls, yet **does not reveal prior activity**. Incident scope depends on logs, resource configurations, and supporting evidence.

### 5.1. Questions That Must Be Answered

- **Who?** Which identity invoked APIs: Alibaba Cloud account, RAM user, RAM role, or STS session? Were multiple AccessKeys/roles involved?
- **When?** Earliest likely exposure, first anomalous API call, and last call; what are timezone/log-ingestion skews?
- **From where?** Source IP, user agent, client type, region, VPC, runner, and originating resource. IP alone does not prove who acted.
- **What did they do?** Which APIs ran, succeeded or failed, targeted which resources, granted which privileges, and touched which data?
- **Any remaining entry points?** New users/keys/roles, altered policies, opened endpoints, further leaked secrets, or malware on ECS/containers?
- **What is the damage?** Unauthorized config edits, downtime, abnormal billing, lost/altered/deleted data, or suspected data exfiltration?

### 5.2. Querying ActionTrail by AccessKey ID

For a suspected leaked AccessKey ID:

1. Open **ActionTrail console → AccessKey Pair Audit → AccessKey Event Query**.
2. Search the exact AccessKey ID; record owning user/account, regions, accessed services, and last-used time.
3. Inspect **Event List**, **IP Address List**, and **Resource List** for anomalous services; compare against deploy times, legitimate app egress IPs, and approved change calendars.
4. Go to **Events → Event Query**, filter by **AccessKey ID** and time window across target regions. If trails deliver to SLS, query across longer windows and multiple regions.
5. Export/store full event records in controlled evidence storage preserving <code>eventTime</code>, <code>eventName</code>, <code>eventSource</code>, <code>sourceIpAddress</code>, <code>userIdentity</code>, <code>requestParameters</code>, and <code>responseElements</code> where recorded. Omit unnecessary sensitive fields when sharing.

ActionTrail records **management plane** events (create, modify, delete configs) and supported **data events** if explicitly enabled on trails. OSS object reads/writes or SLS data accesses **are not fully captured** in default management events; check each service's data-plane/access logs if enabled. Empty search results **do not prove zero unauthorized access**.

Per ActionTrail guidance (2026), default event queries cover **90 days**; longer retention requires configuring a trail to **SLS or OSS**. AccessKey Audit data can lag slightly; calls via **STS temporary credentials** carry temporary AccessKey IDs absent from long-lived key queries. Therefore, inspect <code>AssumeRole</code> events and role-related logs as needed.

### 5.3. High-Risk Events to Prioritize

| Trace in ActionTrail or Configuration | What to Inspect |
|---|---|
| <code>CreateUser</code>, <code>CreateAccessKey</code> | Were new users/keys approved by IAM? Could they act as backdoors after initial key revocation? |
| <code>CreatePolicy</code>, <code>AttachPolicyToUser</code>, <code>AttachPolicyToRole</code> | Was <code>AdministratorAccess</code> attached, IAM rights widened, or unauthorized <code>sts:AssumeRole</code> granted? |
| <code>AssumeRole</code>, editing RAM role trust policies | Cross-account pivoting or issuing STS tokens from new identities? |
| <code>CreateInstance</code> / bulk resource creation | Regions, instance types, new EIPs, user-data, billing; risks include cryptomining or jump boxes. |
| <code>AuthorizeSecurityGroup</code> or VPC/SG edits | Opened SSH/RDP, databases, Kubernetes API, or <code>0.0.0.0/0</code>? |
| OSS bucket policy/ACL changes | Could buckets/objects have been made public, copied, edited, or deleted? Check OSS access logs/data events. |
| Snapshot, backup, database, log pipeline edits | Potential evidence destruction, backup tampering, recovery disruption, or data exposure? |
| Short Message Service, ECS, and other billable resources | Unusual SMS bursts, unauthorized compute, or billing spikes? |

**Never judge an IP on gut feel.** Cloud NATs, CI runners, proxies, and multiple users share egress IPs. A foreign IP might belong to a legitimate partner integration. Cross-check events, owners, timestamps, service identities, and deployment evidence.

### 5.4. Searching and Aggregating Traces in SLS

If an ActionTrail trail delivers events to **Simple Log Service**, query by AccessKey ID in that trail's Logstore. Illustrative syntax per Alibaba Cloud guidance:

~~~text
event.userIdentity.accessKeyId: "REDACTED_ACCESSKEY_ID"
| select count(1) as api_call_count
~~~

To inspect details, start with the <code>event.userIdentity.accessKeyId</code> search filter and examine raw indexed fields in your live Logstore. To filter by IP or time buckets, use query syntax supported in that Logstore after checking dotted key names and JSON field types.

**Anonymized example event record** (simulated data, not verbatim Alibaba Cloud output):

~~~json
{
  "eventTime": "2026-11-29T05:11:00Z",
  "eventName": "CreateInstance",
  "eventSource": "ecs.aliyuncs.com",
  "sourceIpAddress": "203.0.113.25",
  "userIdentity": {
    "type": "ram-user",
    "accessKeyId": "<REDACTED_ACCESSKEY_ID>"
  },
  "requestParameters": {
    "regionId": "<unexpected-region>"
  }
}
~~~

<code>203.0.113.25</code> is a documentation-reserved IP and does not represent a real attacker. When building timelines, correlate timestamps with pipelines and owners. Claims like "exploited" or "data stolen" must rest on concrete evidence and explicitly state visibility gaps.

### 5.5. Cross-Checking Security Center and Resource Consoles

- **Security Center:** verify AK leak alerts, Security Alerts, ECS host health, malware, web shells, reverse shells, or anomalous changes.
- **RAM:** inspect users/roles, AccessKeys, and policy diffs; reconcile permitted lists with internal IAM records.
- **ECS / ACK / SAE:** audit instances, Pods, images, service accounts, namespaces, egress, container env vars, Jobs/CronJobs, and odd accesses.
- **VPC / Security Groups:** find new public rules, route changes, EIPs, or NATs. Restore approved configs rather than deleting rules blindly.
- **OSS / RDS / SLS:** inspect bucket permissions, sensitive objects, backups, DB accounts, access logs, and data events (if enabled).
- **Expenses and Costs:** filter anomalies by service, region, and date; estimate ongoing burn if rogue resources remain active.

If log access is missing or major fraud/billing spikes occur, escalate internally and file an Alibaba Cloud support ticket; never assume providers automatically reverse executed calls or issue refunds.

## 6. System Recovery and Closing Persistence Paths

Disabling an AccessKey does not undo changes the attacker already made—for instance, creating new RAM users, attaching admin policies, opening Security Groups, or adding public bucket policies. After blocking the initial AK, **eradication** removes unauthorized access paths and returns the environment to an approved state.

### 6.1. Inspect Before Deleting or Rolling Back

1. **Snapshot state and preserve evidence:** export RAM/role configs, policies, ECS/ACK inventories, and related events; record resource IDs, regions, timestamps, creators, tags, and owners. For compromised hosts, coordinate with IR to collect logs and forensic snapshots before destroying state where possible.
2. **Eliminate persistence:** revoke rogue AccessKeys, disable unauthorized RAM users, strip suspicious policies/roles/trusts, and revoke unauthorized `AssumeRole` rights. For compromised role STS tokens, revoke role policies appropriately and re-check post-containment events.
3. **Repair network and data configs:** remove unauthorized Security Group rules, revoke public OSS policies, reset affected secrets/DB accounts, fix routes/EIPs, and restore bucket policies or snapshots from trusted baselines.
4. **Remediate compromised hosts/workloads:** never merely rotate credentials on a host showing malware/RCE. Isolate the host, find the entry point, patch, rebuild clean images from trusted sources, and rotate every secret accessible from that host.
5. **Restore service:** reconcile against Infrastructure as Code, backup configs, deploy pipelines, least privilege, and operational metrics. Test APIs, message processing, DB migrations, object I/O, and scheduled jobs end-to-end.
6. **Post-recovery verification:** re-query new management events, Security Center alerts, regional billing, and permission diffs. Never close an incident merely because the homepage returns HTTP 200.

During rollback, protect **legitimately owned resources**. An ECS in an unfamiliar region might belong to a valid test; verify deploy records and metadata before deleting. For resources suspected of participating in exploitation, isolate networking and preserve evidence before destructive actions.

### 6.2. Recovery Matrix by Impact Type

| Confirmed Impact | Remediation Action | Verification Criteria |
|---|---|---|
| Rogue RAM user/AccessKey created | Revoke rights; disable/delete unauthorized key and user; find creator. | Zero unapproved principals or credentials remain. |
| Policy or role trust widened | Restore approved policies; audit <code>ram:*</code> and <code>sts:AssumeRole</code>. | Access review proves only authorized principals can assume roles / access resources. |
| Rogue ECS/ACK workload | Isolate network, preserve evidence, remove rogue workload; rebuild infected hosts. | Runtime inventory matches IaC/baseline; zero rogue jobs running. |
| SG/OSS public access altered | Restore standard rules, bucket ACLs/policies, and restrict access. | External/unauthorized probes fail; valid workloads still function. |
| Data altered/deleted | Assess integrity; select clean backup; restore per RPO/RTO. | Checksums, business data, and apps verified post-restore. |
| Suspected data exfiltration | Compile access logs/data events if present; assess impact and notification duties. | Evidence assessment, investigation limits, and notification decisions recorded. |
| Abnormal billing surge | Locate rogue instances/bandwidth/SMS/regions and terminate unauthorized spend. | Billing and usage trends stabilize; disputes/tickets logged if needed. |

**Caution with backups:** never assume the latest backup is clean. Use estimated compromise timestamps and backup logs to pick a clean restore point, reconcile valid business changes, and verify restore integrity before touching production.

## 7. Root-Cause Analysis and Preventing Recurrence

### 7.1. Finding the True Leak Source

An AccessKey can leak across multiple copies:

- Public repos or private repos that were briefly public; Git history, forks, pull requests, release tarballs, and packages.
- CI/CD environment secrets, job logs, build artifacts, caches, shared runner configs, deployment platforms.
- Dockerfiles, OCI image layers, Helm chart values, under-restricted K8s Secrets, registry manifests.
- ECS config files, VM backups/snapshots, Nacos/config centers, config management tools, shared drives.
- Arbitrary file-read bugs, RCE, SSRF, malware on admin laptops, browser extensions, or lost devices.
- Debug logs printing full headers/credentials, support tickets, or chat threads.

After blocking the key, scrub the credential from **current source, accessible history**, artifacts, and caches. Once a secret leaks, **rewriting Git history does not make the old secret safe again**. Always rotate before or alongside cleaning copies. Follow internal policies before force-pushing rewritten Git history and notify collaborators.

### 7.2. Redesigning Authentication

~~~mermaid
flowchart LR
    X[App on ECS/ACK] --> R[Workload RAM role]
    R --> S[Temporary STS credentials]
    S --> A[Alibaba Cloud API / OSS]
    P[CI/CD or admin] --> I[SSO / authenticated identity]
    I --> T[Narrowly scoped RAM role]
    T --> A
    Q[ActionTrail + Security Center] -. Monitor .-> A
~~~

**Prefer temporary credentials** for workloads:

1. On **ECS**, use a least-privilege **Instance RAM Role** for temporary credentials and harden instance metadata per Alibaba Cloud guidance.
2. On **ACK**, use platform-supported workload/Pod RAM roles for your cluster version; govern service accounts, namespaces, IAM trusts, and RBAC.
3. For federation-capable CI/CD, use roles whose trust policies pin exact projects, environments, and principals instead of long-lived AccessKeys.
4. Where long-lived AccessKeys are mandatory, use dedicated low-privilege RAM users, store Secrets in secret managers, enforce rotation schedules, apply AccessKey network ACLs/IP allowlists where fitting, and audit usage.

Avoid **root account** keys for deployments and routine tasks. Protect the root account with strong MFA, accurate recovery contacts, and controlled break-glass procedures.

### 7.3. Protecting Secrets and Configuring Alerts

| Control | Goal | Periodic Verification |
|---|---|---|
| **Secret scanning** pre-commit and in CI | Catch AK/SK in Git, artifacts, and configs. | Pipelines reject mock scanner fixtures; never test with real secrets. |
| **Managed secrets / KMS** | Centralize read auth, versioning/rotation, and access audits. | Only authorized workloads fetch secrets; logs remain secret-free. |
| **RAM least privilege** | Limit blast radius if a principal leaks. | Reconcile policies against required APIs via periodic access reviews. |
| **MFA and SSO login** | Cut console takeover risk. | Audit MFA enrollment across admin identities and recovery flows. |
| **ActionTrail trail → SLS/OSS** | Retain control-plane and enabled data-event evidence. | Records land in Logstore/bucket with retention and trail-tamper alerts. |
| **Security Center alerts** | Receive key-leak and anomalous host alerts. | Test SMS/email/console routing; confirm on-call receives alerts. |
| **Billing/quota alerts** | Spot abnormal ECS, bandwidth, SMS, or new resources. | Alerts reach accountable owners with workload-tuned thresholds. |
| **IaC and drift detection** | Catch out-of-band RAM/SG/OSS changes. | Compare runtime state against canonical configs. |

Do not measure security merely by how many keys were rotated. Track **how many keys exist, which principals own them, what rights they hold, which workloads use them, who is accountable, and whether they are actively used**. Unowned keys should be investigated and retired safely.

### 7.4. Communication and Closing the Incident

Closing reports must let someone uninvolved understand scope, actions, and evidence limits:

| Field | What to Record |
|---|---|
| Timestamps | Discovery, estimated first exposure, first abuse, key disabled, service recovered. |
| Systems | Accounts/regions, RAM principals, ECS/ACK/OSS/RDS/SLS, and affected pipelines. |
| Evidence | Event IDs, secure log/timeline links, secret-redacted screenshots, config diffs. |
| Actions | Rotated/deleted credentials, modified rights/resources, and approvers. |
| Impact | Downtime, data exposure, billing cost, service degradation, affected partners/users. |
| Gaps | Windows lacking logs, disabled data events, unverified source IPs. |
| Follow-up | Owners, postmortem due dates, alerts, and assigned preventive controls. |

When customer data, legal obligations, or partner notifications may apply, escalate to appropriate legal/compliance teams; never hastily claim "no data leaked" solely because ActionTrail lacked data-event records.

## 8. Scenario Exercise

### 8.1. Simulated Scenario

Platform <code>shop-platform</code> runs an order API on ACK, reporting on ECS, order data in RDS, and product images in OSS. A scanner detects the **AccessKey ID and Secret** of RAM user <code>shop-deployer</code> (holding ECS creation and several bucket permissions) in a CI/CD build log. Practice in a lab account with **simulated data**; never push real AccessKeys to GitHub or logs.

Simulated timeline:

| Time UTC | Signal | Initial Interpretation |
|---|---|---|
| 05:00 | Secret scanner finds AK/SK in build artifact. | Credential considered compromised; exploitation unknown. |
| 05:08 | ActionTrail logs <code>CreateInstance</code> in unfamiliar region. | Indicator of abnormal usage; verify owner and success status. |
| 05:09 | <code>CreateAccessKey</code> appears on a RAM principal. | Possible persistence; verify before concluding. |
| 05:12 | Incident commander orders disabling suspected leaked AK. | Blocks new API calls with old AK. |
| 05:18 | SRE finds deploy job failing on disabled AK. | Needs replacement credential and testing. |
| 06:00 | Audit IAM, resources, billing, and extra logs. | Assess damage and remaining access paths. |

### 8.2. Required Student Tasks

1. **Classification:** identify credential type, attached permissions, severity, and potentially affected systems. Draft three hypotheses to test: rogue resource creation, privilege escalation, and data leakage.
2. **Containment:** outline the disable/rotation order for the leaked AK, downtime minimization for ACK, and response if abuse is confirmed. Contrast disabling an AK with changing a console password.
3. **Investigation:** across sample events or lab logs, filter <code>AccessKey ID</code>, <code>CreateInstance</code>, <code>CreateAccessKey</code>, IPs, resources, and regions; flag events needing owner confirmation.
4. **Persistence:** list RAM users/keys/roles, SGs, new ECS, and policies to inspect. Explain why deleting the rogue ECS or rotating the old key alone is insufficient.
5. **Recovery:** describe provisioning a least-privilege RAM role or new AK for CI/CD, testing pipelines, securing artifacts/apps, and restoring SG/OSS settings if altered.
6. **Post-incident:** design at least three detection rules/alerts and a summary report listing impact, evidence, gaps, and owners.

### 8.3. Evaluation Criteria

A passing response:

- Treats a leaked AK/SK pair as untrusted, choosing containment matched to **actual risk** while weighing production dependencies.
- Identifies where to query **AccessKey ID, events, IPs, and regions** in ActionTrail and notes management-event limits vs. data-plane logs.
- Distinguishes long-lived RAM AccessKeys, console passwords, and temporary STS tokens when selecting revocation steps.
- Evaluates **persistence**: new RAM identities/keys, role trusts, security groups, and attacker-launched workloads.
- Verifies post-recovery via functional, permission, alert, and billing checks while explicitly stating unresolved gaps.

## 9. Pitfalls to Avoid

**"Deleting the secret file from Git finishes the job."** Secrets persist in Git history, forks, caches, or copies. Deleting files never makes leaked keys safe; block and rotate credentials.

**"Disabling the AK revokes all attacker access."** Already executed APIs, new RAM users/roles/keys, opened SGs, rogue ECS instances, and issued STS tokens maintain independent access.

**"No odd events means no data was stolen."** ActionTrail tracks control-plane events; data-plane activity requires enabling corresponding logs, accounting for delivery lag and retention.

**"Security Center replaces secret scanning."** Provider public-leak detection covers specific scopes; private repos, CI/CD tools, laptops, and app logs may not be covered.

**"IP allowlisting solves it completely."** Allowed IPs could be shared NATs, runners, or compromised hosts. Network ACLs are supplemental and cannot replace rotation and identity controls.

**"Rotate keys everywhere blindly without checking impact."** Disabling a shared AK can break production APIs; manage recovery and testing carefully. Conversely, during active abuse, never let fear of downtime delay containment indefinitely.

**"Close the incident once the app homepage returns 200."** Verify background jobs, pipelines, queues, IAM, resource configs, data exposure, and billing.

## 10. Reference Response Checklist

Use this checklist in real incidents, recording an assignee and evidence per item:

- [ ] Verify alert source, credential type, owner, timestamps, and affected systems.
- [ ] Open incident record and use a clean admin identity to inspect RAM/console.
- [ ] Isolate/disable compromised credentials or enforce very short-lived risk reduction until rotation finishes.
- [ ] Archive redacted AccessKey ID, ActionTrail event IDs, logs, and configs in controlled evidence storage.
- [ ] Audit root account, RAM users/keys/roles/trusts, MFA, and related STS sessions.
- [ ] Audit ECS, ACK, VPC/Security Groups, OSS, RDS, SLS across all potentially affected regions/accounts.
- [ ] Rotate credentials across apps, pipelines, and partners; prefer least-privilege RAM roles/STS.
- [ ] Disable/delete old credentials; fix unauthorized configs and initial leak vectors.
- [ ] Assess data exposure, backups, billing spikes, and reporting/notification obligations.
- [ ] Run functional tests, reconcile logs/alerts, assign follow-ups, and close the incident report.

## Official References

Use these references to verify exact operations and service limits against current console versions, account types, regions, and updated guides:

1. [Alibaba Cloud RAM — AccessKey leak response plan](https://www.alibabacloud.com/help/en/ram/user-guide/solution-to-accesskey-leakage) (updated 2026-10-13): containment/rotation workflow, consumer audit, and billing risks.
2. [Alibaba Cloud RAM — Disable a RAM user's AccessKey](https://www.alibabacloud.com/help/en/ram/user-guide/disable-an-accesskey-pair-of-a-ram-user) (updated 2026-09-28): effects of disabling keys and permission checks.
3. [Alibaba Cloud RAM — Rotate an AccessKey for a RAM user](https://www.alibabacloud.com/help/en/ram/user-guide/rotate-accesskey-pairs-of-ram-users) (updated 2026-07-10): dual keys, consumer cutover, disable, and delete.
4. [Alibaba Cloud ActionTrail — Query AccessKey logs](https://www.alibabacloud.com/help/en/actiontrail/user-guide/query-the-logs-of-an-accesskey-pair) (updated 2026-09-08): AccessKey Event Query, IP/Resource Lists, high-risk events, and STS/data-event limits.
5. [Alibaba Cloud ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): management events, data events, 90-day history, and log delivery.
6. [Alibaba Cloud Security Center — AccessKey leak detection](https://www.alibabacloud.com/help/en/security-center/user-guide/detection-of-accesskey-pair-leaks) (updated 2026-09-23): public GitHub scope, alert states, and manual handling.
7. [Alibaba Cloud RAM — FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens) (updated 2026-09-18): lifetimes, permissions, and revoking compromised role tokens.
8. [Alibaba Cloud ECS — Protect accounts and prevent credential leaks](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage): MFA, RAM roles, instance metadata, and workload protection duties.
