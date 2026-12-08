# AccessKey lifecycle management and permission revocation on Alibaba Cloud

## 1. Lesson objectives and context

In a system operating on **Alibaba Cloud**, a Spring Boot service may call OSS to download documents, deployment tools may manage ECS/VPC, and scheduled jobs may access databases or event services. Every API request must be authenticated with an identity and hold appropriate permissions. If an application stores an **AccessKey** directly in source code or shares an unrotated key, exposing that key lets external parties invoke APIs under the application's identity.

**Resource Access Management (RAM)** manages identities and access permissions to Alibaba Cloud resources. Within the **CLOUD_PROVIDERS_ALIBABA** module, this lesson focuses on two routine operational tasks:

1. **AccessKey lifecycle management:** controlling everything from requirement identification, provisioning, secure storage, usage, monitoring, and rotation to disabling and deletion.
2. **Access revocation:** ending the validity of a credential or removing permissions held by a user, group, role, or access session; verifying the outcome and handling risks from remaining sessions.

After this lesson, learners can design tested rotation workflows, respond to compromised keys, distinguish disabling a key from detaching RAM permissions, and select temporary credentials for ECS, containers, serverless, CI/CD systems, or event integrations. These skills support building infrastructure that is **secure, scalable, observable, and cost-controlled**.

## 2. What is an AccessKey and why manage its lifecycle?

### 2.1. Components of an API credential

A long-term **AccessKey pair** typically has two parts:

- **AccessKey ID:** the identifier of the key pair, sent with requests so services know which credential is being used.
- **AccessKey Secret:** the secret used to generate authentication signatures for API requests; must be protected like a password carrying resource permissions.

A key pair is normally attached to a **RAM user** or a principal type supported by Alibaba Cloud. The key only proves identity; whether an operation executes still depends on **RAM permission policies, effective restrictions, and target service policies**.

**Security Token Service (STS)** can issue **temporary credentials**, typically comprising AccessKey ID, AccessKey Secret, and Security Token with an expiration. These credentials are not equivalent to a long-term AccessKey needing manual rotation: they are issued per session, expire automatically, and require an auto-refresh mechanism.

| Credential type | Lifetime and usage | Typical risk | Priority guidance |
| --- | --- | --- | --- |
| Primary Alibaba Cloud account long-term AccessKey | Tied to account with very broad permission scope | Key leakage can cause widespread impact | Avoid creating and using for apps or automation tools |
| RAM user long-term AccessKey | Persists until disabled/deleted or changed administratively | Easily lingers in pipelines, servers, environment variables | Use only when no suitable temporary identity mechanism exists; restrict permissions |
| RAM role STS credentials | Session-bounded, typically re-issued by SDK/runtime as needed | Tokens remain sensitive while valid; overly broad roles remain dangerous | Prefer for workloads, cross-account access, and federation when supported |
| Console password / MFA | Used for human sign-in authentication | Session hijacking, login phishing | Manage separately; do not confuse with API AccessKeys |

**MFA for console sign-in does not automatically protect API calls signed with an exposed AccessKey.** Stopping API risk must be carried out on the credential, permissions, or appropriate control layers.

### 2.2. Distinguishing four critical actions

| Action | Direct impact | Important reminder |
| --- | --- | --- |
| Disable AccessKey (Disable / Inactive) | Prevents that long-term key from authenticating new requests while status is effective | The RAM user identity and other permissions still exist |
| Delete AccessKey | Permanently removes the key pair from administrative config | Dependencies must be replaced before deletion per standard procedure |
| Detach/edit permission policy or group membership | Changes the permission set of a user, group, or role | The AccessKey may still remain valid for other permitted actions |
| Modify trust policy / detach role | Restricts which principals or workloads can continue assuming the role | Already-issued temporary credentials and their validity windows must still be assessed |

Therefore, **disabling an AccessKey** and **revoking RAM permissions** are not the same operation. If you only detach an OSS read policy, the key holder may still invoke other APIs the identity remains authorized for. If you only delete an AccessKey, remaining access paths of the RAM user or already-issued role sessions must be evaluated separately.

## 3. Standard lifecycle of an AccessKey

A credential governance system should treat an AccessKey as an asset with an accountable owner, purpose, and lifetime—not a secret string issued once and forgotten.

~~~mermaid
flowchart LR
    A[Propose requirement] --> B[Approve scope]
    B --> C[Create AccessKey]
    C --> D[Store securely]
    D --> E[Use and monitor]
    E --> F{Rotation due or requirement changed?}
    F -- Rotate --> G[Create replacement credential]
    G --> H[Update consumers]
    H --> I[Test then disable old key]
    I --> J[Delete old key when safe]
    F -- No longer needed --> K[Decommission consumers and revoke]
    K --> J
    J --> L[Update inventory / archive evidence]
~~~

In a **suspected key leak** scenario, prioritize disabling the affected credential immediately per the incident response runbook rather than waiting to complete normal transition procedures.

### 3.1. Requirement identification phase

Before creating a key, answer:

1. Is the API caller a **human, application, VM, container, serverless function, or CI/CD tool**?
2. Is there support for RAM roles, STS, federation, or a **workload identity** mechanism instead of a long-term key?
3. Which **Action/Resource** permissions are needed in RAM; which environment (**dev, staging, prod**) and which account?
4. Who is the operational owner; where will the secret be stored; which applications depend on it?
5. Can a **re-evaluation date**, revocation procedure, and outage plan if the key stops working be defined?

If a workload runs on ECS, evaluate an **instance RAM role** first. With ACK or serverless services, pick the role/credential mechanism fitting the product and SDK in use. A long-term key should only be a justified exception.

### 3.2. Provisioning phase

For a RAM user that genuinely requires an AccessKey:

- Create a dedicated RAM user for a traceable usage scope; avoid sharing one user across independent systems.
- Attach a **custom policy** restricting actions and resources, checking RAM admin permissions and privilege-escalation paths as well.
- Create the AccessKey via authorized management UI or API; record **AccessKey ID, owner, purpose, where used, creation time, and review period** in a secure inventory.
- Store **AccessKey Secret** immediately upon creation in an approved secrets manager. Do not expect to read the secret again from the console later.
- Never send secrets via chat, tickets, email, public shared files, shell commands recorded in history, or pipeline logs.

How many AccessKey pairs can exist simultaneously, their statuses, and exact management actions can depend on identity type and service version. **Check current limits** before designing a rotation window with two keys coexisting in parallel.

### 3.3. Storage and distribution phase

A typical choice is an access-controlled secrets store, such as Alibaba Cloud KMS **Secrets Manager** when suitable. The store must have workload-scoped read permissions, access logging, encryption policies, review schedules, and a deployment mechanism for applications to pick up new values.

Avoid leak-prone locations:

- Config files committed to Git, container images, JARs, or Dockerfiles.
- Environment files backed up, shared, or written into build artifacts without controls.
- Environment variables printed when enabling debug mode or exporting incident reports.
- URL query parameters, stdout/stderr, exception logs, and telemetry containing raw secrets.
- One shared key across many services, making isolation hard when revocation is needed.

**Environment variables** can serve as a config delivery channel on some platforms, yet are not inherently a secure secrets vault; evaluate who can inspect variables, process copies, CI/CD logs, and value-change mechanisms.

### 3.4. Usage and monitoring phase

Applications use compatible official SDKs/credential providers, communicate over TLS, restrict network access, and avoid writing custom request-signing logic unless necessary. Observe:

- API activity of the principal and AccessKey ID when recorded by services.
- Sensitive actions such as creating resources, changing policies, attaching roles, reading/deleting data, or creating additional keys.
- Spikes in request counts, authentication/authorization errors, or anomalous access from unexpected addresses or regions.
- Old credentials with unclear owners, rarely used or unused keys remaining Active.
- Applications still relying on an old key after a new key has been rolled out.

**ActionTrail** and related audit mechanisms can help investigate API operations; visibility of principal, AccessKey ID, per-service logs, and retention period depend on configuration. Record only necessary metadata; never log AccessKey Secrets or STS Security Tokens.

## 4. Credential inventory: prerequisite for safe revocation

Rotation cannot be executed reliably without knowing who uses a key. Every long-term key pair should have a minimal inventory record:

| Field | Illustrative example | Why needed |
| --- | --- | --- |
| Credential ID | Masked ID, e.g., AKID-...-7X2 | Audit correlation; contains no secret |
| Principal | RAM user: svc-legacy-report | Identifies the authorized identity |
| Owner | Reporting integration team | Recipient of alerts and decisions |
| Environment | production | Avoids confusing with dev |
| Consuming systems | Report job on external non-cloud server | Identifies where the key must be updated |
| Permissions | OSS GetObject with specific bucket/prefix | Evaluates least privilege |
| Storage | Secrets Manager / approved vault | Locates where new values are managed |
| Status | Active / Inactive / deleted | Tracks lifecycle state |
| Creation date, review period | Per actual record | Schedules reviews/rotations |
| Replacement procedure | Runbook and on-call owner | Recovery if deployment fails |
| Usage evidence | Logs/audit and last verified date | Confirms the key is truly unused |

The inventory **must never contain AccessKey Secrets**. Even if full AccessKey IDs are stored in an internal governance system, restrict view access and never turn it into a complete credential store.

A common mistake is creating a key for a small script without recording the owning system; months later no one dares disable it for fear of an outage. Recording consumers from the start makes revocation verifiable.

## 5. Rotating an AccessKey while the system is running

**Rotation** replaces an active credential with a new one while preserving business functionality. For production systems, separate **putting the new key into use** from **disabling/deleting the old key**.

### 5.1. Preparation

1. Confirm which RAM user owns the old key, whether it is Active or Inactive, its attached policies, and how many consumers use it.
2. Check concurrent AccessKey count limits and ability to create a replacement key before disabling the current key.
3. List all servers, app replicas, workers, cron jobs, CI/CD, admin tools, and recovery environments.
4. Determine how the application **re-reads secrets**: loaded at startup only, refreshed per session, or requiring restart/rollout.
5. Define positive API tests, Deny tests, auth error charts, accountable owners, and rollback plans.
6. Pick a maintenance window if the system lacks zero-downtime secret reload.

### 5.2. Controlled overlap procedure

~~~mermaid
sequenceDiagram
    participant A as RAM Admin
    participant S as Secrets Store
    participant W as Workloads / Consumers
    participant API as Alibaba Cloud Services
    A->>A: Create new AccessKey for authorized principal
    A->>S: Save new secret / new version
    S-->>W: Distribute via secure mechanism
    W->>API: Test API call with new credential
    API-->>W: Success response with right permissions
    W-->>A: Test results / rollout confirmation
    A->>A: Disable old AccessKey
    W->>API: Call again after disabling
    API-->>W: App continues using new key
    A->>A: Check audit logs, delete old key per runbook
~~~

**Execution steps:**

**Step 1 — Create new key.** Create a second AccessKey for the existing identity if product and limits allow. If two keys cannot coexist, prepare another tested transition plan (e.g., migrating consumers to a role or alternate identity) and a controlled downtime window.

**Step 2 — Store new secret version.** Write it to the secrets vault; mark the version or alias clearly. Never paste values into issue trackers or pipeline logs.

**Step 3 — Update each consumer.** Deploy the new configuration across all instances, workers, scheduled jobs, standby environments, and relevant CI/CD steps. If an application loads config only on startup, restart/roll out per procedure. Verify old processes and replicas no longer hold the old secret in memory.

**Step 4 — Verify permissions and stability.** Run a valid API call, an out-of-scope API call, and an end-to-end business task. Monitor authentication errors, STS errors (if any), latency, and correlatable audit events.

**Step 5 — Disable old key.** Only after consumers are confirmed on the new key and a reasonable rollback exists, switch the old key to Inactive/Disabled. Continue monitoring to catch any missed consumer.

**Step 6 — Delete old key.** Once the observation window and safety confirmation criteria in the runbook are met, delete the old key to reduce active credentials and prevent accidental reactivation.

**Step 7 — Update inventory.** Record replacement date, old/new statuses, test results, impacted systems, and approver. Schedule the next review cycle.

### 5.3. Rollback if new key rollout fails

If the application fails **before disabling** the old key, consumers can briefly revert to the previous secret version, investigate, and redeploy. If the old key was already disabled and rollback requires reusing it, **re-enable it only if the old key is not suspected of compromise**, after risk assessment by the accountable owner.

If rotation stemmed from a **key leakage incident**, never re-enable the old key to restore service. Fix the configuration, issue a new key or migrate to a role, and recover per incident plan.

Rollback must account for environment variables, process memory, container rollouts, caches, scheduled jobs, and standby configs. Changing the value in the secrets store alone does not ensure every consumer has reloaded it.

### 5.4. Rotation mechanisms to distinguish

| Mechanism | Advantage | What to verify |
| --- | --- | --- |
| Manual replacement with runbook | Clear human oversight and test results | Easy to miss a consumer; depends on schedules and people |
| Automated secret creation/update via approved workflow | Reduces repetitive toil | Must include tests, multi-consumer sync, rollback, and error handling |
| RAM role + STS instead of long-term AccessKey | Eliminates fixed key management in apps | Trust policy, permission policy, SDK refresh, session duration |
| Federation/SSO for human users | Reduces API keys issued to staff | IdP integration capability, personnel lifecycle, and audit logs |

Do not assume an automatic rotation feature exists out of the box for every AccessKey type or product. Verify service version, SDK, and actual configuration options.

## 6. Permission revocation: choosing the right target to block access

"Revoking permissions" can take many scopes. Clarify whether the requirement is **blocking one key**, **blocking an entire user**, **removing one action type**, **preventing new role sessions**, or **terminating access to a resource**.

### 6.1. Action and scope matrix

| Goal | Typical measure | Additional checks needed |
| --- | --- | --- |
| Stop a leaked AccessKey | Disable/delete that exact key pair | Other keys of the user; audit past actions |
| Stop a RAM user's OSS permissions | Detach/edit direct and group policies; check resource policies | User's key may still work for other remaining permissions |
| Stop all activity of a RAM user | Disable all AccessKeys, console access, and other access paths; revoke/edit policies per workflow | Authenticated sessions, assumable roles, and still-linked resources |
| Personnel leaves a team | Remove membership, detach direct policies no longer fitting | Permissions from other groups, roles/federation, and existing tokens |
| Stop an ECS app from calling OSS | Edit role permissions or detach role from ECS; close access paths if needed | Already-issued temporary credentials, apps using another credential source |
| Block partner from obtaining new cross-account role | Edit trust policy and related assume-role permissions | Already-issued sessions, other roles with the same partner |
| Block writes/deletes to a bucket | Use policy layers, resource protection settings, and appropriate security workflows | Other principals holding permissions and unintended access paths |

Do not rely on a **RAM user's name** or hostname to guess which credential is being used. Inspect the actual principal in requests, SDK environment, and audit history.

### 6.2. Policy evaluation during revocation

RAM applies **default deny when no matching Allow exists**, and an **explicit Deny** can block permission even when an Allow exists elsewhere. For example, a user in the Developers group also has an OSS read policy attached directly; merely removing them from the group may not revoke that read permission.

Before declaring permissions revoked:

1. Identify all direct policies, group-inherited policies, role policies, or other relevant constraints.
2. Check the actual request's **Action** and **Resource**, not just policy names.
3. Inspect resource policies (e.g., bucket) and special access grants such as time-limited signed URLs if the app issues them.
4. Send a test API request using the exact identity or session under evaluation; expected outcome is denial.
5. Save evidence and determine whether re-testing is needed once policy changes propagate fully.

**Note on signed URLs:** If an application issues unexpired signed OSS URLs, revoking the user's application permissions does not necessarily invalidate already-issued URLs immediately. Design URL lifetimes, signing keys, bucket policies, and blocking mechanisms per product requirements. Do not treat application-layer revocation as an instant cutoff for all cloud access paths.

### 6.3. Revoking RAM roles and temporary credentials

A RAM role has two parts to control:

- **Trust policy:** who can continue assuming the role.
- **Permission policy:** what a role session can do after assuming.

Removing a principal from a trust policy or detaching a role from ECS stops the principal from obtaining **new sessions**. However, **previously issued temporary credentials have their own expiration window**. Whether active sessions are blocked immediately depends on how permission policies are evaluated and on session revocation/limitation mechanisms supported by the service.

Therefore, when emergency access termination is required:

- Block issuance of new sessions.
- Reduce or revoke the role's permissions per incident scope.
- Apply additional controls at the resource or network layer as needed, weighing impact.
- Verify with real API requests and audits through the end of the risk window.
- Review default/maximum session durations in new designs; overly long sessions increase the exposure window.

Never promise that "deleting a role" or "deleting an AccessKey" instantaneously invalidates every issued temporary token in all cases.

### 6.4. Revocation when staff leave or change roles

Offboarding involves more layers than deleting a user:

1. Record access cutoff time, account list, and system scope.
2. Disable appropriate login paths; revoke AccessKeys owned by that person.
3. Remove group memberships and unneeded direct policies.
4. Check roles the identity could assume, federation mechanisms, and issued sessions.
5. Revoke access on secrets vaults, CI/CD, bastion/admin hosts, backups, and other tools that might still hold credentials.
6. Check automated jobs relying on personal identities; migrate them to team-managed service identities/roles.
7. Verify login/API denial at key boundaries, monitor audits, and archive evidence.

Retain audit logs per organizational policy; never delete logs simply because the user has been revoked.

## 7. Incident runbook: AccessKey leaked or suspected unauthorized use

Suppose a RAM user key for a report-generation service was pushed to a repository. This is a security incident requiring **rapid containment and revocation**, distinct from routine rotation.

### 7.1. Response sequence

~~~mermaid
flowchart TD
    A[Detect suspected key leak] --> B[Scope principal and credential]
    B --> C[Disable affected key]
    C --> D[Block other permission/session paths if needed]
    D --> E[Audit logs and impact scope]
    E --> F[Provision safe replacement identity/credential]
    F --> G[Restore consumers and test]
    G --> H[Purge leaked secret from distribution sources]
    H --> I[Post-incident review and preventive controls]
~~~

**Step 1 — Confirm the incident.** From secret-scanning alerts, partner reports, or anomalous audits, verify credential type and owner. Avoid copying the secret into new tracking systems "for cross-checking."

**Step 2 — Scope and disable.** Identify the specific AccessKey pair and disable it immediately per authorization and playbook; if unsure which credential leaked, evaluate remaining keys of the same principal. Consider temporarily restricting permissions or related principals if active abuse is detected.

**Step 3 — Check remaining access.** Inspect called APIs, policy changes, newly created AccessKeys, role assumptions, resource changes, data access, unusual activity, and temporary credentials that may have been issued.

**Step 4 — Recover safely.** Issue a new least-privilege credential or migrate the workload to a role/STS, updating the secrets vault and all consumers. Reopen business flows only after testing functionality and denied permissions.

**Step 5 — Clean up leak path.** Remove the secret from code/configs/docs, check copies in artifacts, logs, caches, pipelines, and commit history where feasible, while preserving evidence properly. **Deleting from Git does not make a leaked key safe**; disabling the key is the primary mitigation.

**Step 6 — Post-mortem.** Summarize root cause, blast radius, detection and revocation timestamps, design alerts, tighten least privilege, and improve secret distribution standards.

### 7.2. Investigation example with masked trace

~~~text
2026-11-29T10:10:00Z  finding=secret-exposed
principal=ram-user:svc-report
accessKeyId=AKID-...-7X2
source=repository-scan
action=DisableAccessKey
result=success
evidence=incident-ticket-internal
~~~

This log is **illustrative**, not Alibaba Cloud's standard audit format; it contains only enough details for traceability. In practice, verify against configured audit sources, keep timestamps in consistent timezones, and restrict access to incident records.

### 7.3. Avoid reactions that make things worse

- **Changing only the console password:** does not necessarily block APIs signed with an AccessKey.
- **Deleting only the secret line from Git:** history, forks, caches, or anyone who already copied it may still hold the value.
- **Rotating the key on only one instance:** workers, cron jobs, images, or standby systems may still use the old key.
- **Creating a new key while leaving the old key Active indefinitely:** the leaked credential remains usable.
- **Granting an Administrator policy to get the app running again:** vastly increases impact if the new credential also leaks.
- **Deleting audit evidence before investigating:** destroys the ability to determine incident scope.

## 8. Least-privilege policy and revocation condition examples

### 8.1. OSS document read permissions for a service

Suppose a Spring Boot application on ECS needs to read objects under prefix **materials/** in private bucket **learning-oss-private**. An illustrative RAM permission policy:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-oss-private/materials/*"
      ]
    }
  ]
}
~~~

This policy describes prefix-scoped object read permissions. It **does not implicitly grant** ListObjects, PutObject, DeleteObject, RAM administration, or access to other buckets. ARN structure and supplementary permissions must be verified against real APIs/regions/resources at deployment time. For an ECS application, attach this permission policy to a **dedicated RAM role for the application**, using temporary credentials instead of an AccessKey stored inside a JAR.

### 8.2. Case requiring immediate revocation of delete permissions

Suppose an operator temporarily received write permissions to run a migration. Upon completion, the procedure requires:

1. Verify the job completed and no pending writes remain.
2. Remove the corresponding write/delete permissions from the authorized policy or group/role.
3. Verify the user/role has no remaining Allow elsewhere, and apply an appropriate Deny if needed.
4. Test **PutObject/DeleteObject** in a test environment or via supported permission-checking tools; expect AccessDenied.
5. Continue monitoring logs for sensitive APIs.

**Revoking a permission** does not necessarily require deleting the AccessKey if the credential remains validly used for read operations. However, if the credential itself leaked or lacks an owner, handle the key lifecycle separately.

## 9. Hands-on practice: rotating credentials for a Spring Boot service

### 9.1. Problem statement

An application named **lesson-exporter** handles lesson document export requests. It runs on a server outside Alibaba Cloud and currently uses RAM user **svc-lesson-exporter** with a long-term AccessKey to read OSS. The team is preparing to migrate the application onto ECS/ACK, yet needs to safely rotate its current key first.

Objectives:

- Avoid exposing secrets in source code or logs.
- Maintain document-reading jobs and keep permissions restricted to the right prefix.
- Disable/delete the old key after confirming every consumer switched.
- Verify OSS write/delete operations remain denied.
- Document a future plan to migrate to role/STS when the target environment supports it.

### 9.2. Designing inventory and secret delivery path

~~~mermaid
flowchart LR
    ADMIN[RAM Admin] -->|Create new AccessKey| STORE[Controlled Secrets Store]
    STORE -->|Distribute by permission| JOB1[lesson-exporter A]
    STORE -->|Distribute by permission| JOB2[lesson-exporter B]
    JOB1 -->|oss:GetObject| OSS[(OSS: materials/*)]
    JOB2 -->|oss:GetObject| OSS
    AUDIT[Audit & Alerts] -. Monitor access .-> JOB1
    AUDIT -. Monitor access .-> JOB2
~~~

Example secret-free inventory metadata:

~~~yaml
credentialRecord:
  principal: "RAM user: svc-lesson-exporter"
  environment: production
  owner: "Learning platform operations team"
  consumers:
    - lesson-exporter-A
    - lesson-exporter-B
    - scheduled-export-task
  allowedOperations:
    - "oss:GetObject"
  resourceScope: "learning-oss-private/materials/*"
  secretLocation: "approved-secrets-store/reference"
  state: "rotation-planned"
  rollbackContact: "on-call-owner"
~~~

Names, buckets, and references here are all sample data. Field **secretLocation** is only a reference to the secrets vault; it contains no AccessKey Secret value.

### 9.3. Executing scripted rotation

| Time | Action | Evidence to collect |
| --- | --- | --- |
| T0 | Inventory consumers and permissions, select rollout window | Confirmed inventory |
| T1 | Create new key, save to secrets vault | Secret version and operator; never store secret in report |
| T2 | Update job A, job B, and scheduled task; roll out/restart as needed | All consumers loaded new version |
| T3 | Test valid object read and object delete in controlled environment | Read succeeds, delete denied |
| T4 | Disable old key | Old key status Inactive/Disabled |
| T5 | Monitor long enough to cover scheduled job cycles | No requests depending on old key, stable error rates |
| T6 | Delete old key, update records | Rotation closure record and next cycle plan |

Pick a monitoring duration covering **the schedule cycle of scheduled tasks**. If a job runs weekly, observing for a few minutes after rollout does not prove the key was replaced there; controlled test runs can be used.

### 9.4. Verifying application behavior with the SDK

Do not illustrate with source code embedding an AccessKey Secret. The Spring Boot implementation flow is described SDK-version-agnostically:

~~~text
1. Runtime receives credential reference from authorized configuration.
2. Credential provider reads secret or obtains temporary credentials via role.
3. OSS SDK signs request with current credentials.
4. App executes GetObject on object materials/chapter-01.pdf.
5. Success: process content; failure: distinguish auth, permissions, network.
6. Logs record only request id, error code, operation name, and principal where appropriate.
7. When secret version changes: provider reloads or workload rolls out again.
~~~

Automatic credential provisioning/refreshing depends on libraries, SDK version, and runtime environment. **When migrating to ECS/ACK**, the team should eliminate fixed AccessKeys from app configs using compatible roles and providers, re-running equivalent tests before deleting old keys.

### 9.5. Positive and negative test matrix

| Condition | Operation | Expected result |
| --- | --- | --- |
| New key Active, policy right | Read object in materials/ | Success |
| New key Active, no write permission | PutObject or DeleteObject | AccessDenied |
| New key Active, object outside granted prefix | GetObject outside materials/ | AccessDenied |
| Old key Inactive | Send new request signed with old key | Authentication/permission rejected per service behavior |
| Read permission revoked from principal | Send GetObject with still-Active key | Authorization denied |
| Workload still uses old credential after T4 | Run controlled scheduled task | Failure detected; roll back/fix consumer per runbook |
| Migrated to role/STS | Call API, refresh session before/after expiry | Continues operating without long-term AccessKey |

Only test destructive operations (write/delete) on **buckets, prefixes, or test objects** controlled by the team. Never use real student documents to test delete commands.

## 10. Common errors and how to investigate

### 10.1. Rotation finished yet system still errors

Common causes:

- New secret is in the vault yet the process **has not reloaded**.
- A worker/cron job or standby environment was not updated.
- New credential belongs to a different RAM user without matching policies.
- AccessKey ID and Secret are not from the same pair.
- Application uses another provider (e.g., environment variables take precedence over the secrets vault).
- STS token configuration is missing a component or the session expired.
- Policy resource restriction differs from the actual object path.
- Endpoint, network, DNS, or system clock errors are mistaken for permission errors.

When investigating, record masked **error code, request ID, Action, Resource, principal, and credential version**; never log secrets, raw Authorization headers, or tokens.

### 10.2. Difficulty distinguishing authentication errors from authorization errors

- **Authentication error:** credential missing, wrong, disabled, expired, or invalid signature. Typically occurs before the service evaluates resource permissions.
- **Authorization error:** identity is recognized yet lacks a matching Allow, hits a Deny, or fails a resource condition.
- **Infrastructure error:** cannot reach endpoint, DNS/TLS error, service quota/throttling, wrong region, or timeout.

Specific error names/codes depend on the API and SDK. Do not grab one generic error code and definitively blame a RAM policy without checking the response and audit logs.

### 10.3. Anti-patterns to avoid

**One key pair for the entire company.** Impossible to separate accountability, hard to revoke one app, and unclear which service caused anomalous access.

**Rotating only when staff remember.** Results in keys persisting for years, losing owners, and making dependency verification hard.

**Granting admin permissions to fix AccessDenied.** Masks Action/Resource bugs and creates privilege escalation risks.

**Keeping multiple keys Active indefinitely as backups.** Increases the number of exposable credentials, especially if old secrets sit in backups or test machines.

**Believing short TTL alone suffices.** Temporary credentials still require least privilege, exact principal trust, token protection, and auditing.

**Failing to verify denied requests.** One successful API call proves only that a permission was granted; it does not prove out-of-scope access is blocked.

## 11. Process controls and operational metrics

### 11.1. Periodic controls

Operations teams should maintain a review process on an organization-defined cadence, with automated checks where possible:

- Detect long-term AccessKeys lacking clear owners, lacking active consumers, or overdue for policy review.
- Detect RAM permissions broader than actual needs, especially account admin, RAM admin, OSS data access, and delete actions.
- Confirm new applications prefer roles/STS, avoiding unnecessary long-term AccessKeys.
- Track rotation progress, parallel overlap duration for new/old keys, and un-disabled old keys.
- Monitor anomalous events in audits and alerts for sensitive API access.
- Run leaked-credential revocation drills in controlled test environments.
- Review monitoring/log service costs, secret storage, and operational toil so designs stay both secure and within budget.

### 11.2. Measurable indicators

| Indicator | How to interpret | Purpose |
| --- | --- | --- |
| Ratio of AccessKeys with clear owner and consumer | Keys with complete inventory / total managed keys | Reduces "orphan" keys |
| Ratio of workloads using roles/temporary credentials | Workloads using temporary mechanisms / workloads calling APIs | Tracks reduction in long-term key reliance |
| Credential age | Time since issuance or last rotation | Prioritizes reviews per organizational policy |
| Time from detection to disabling | Response latency in suspected key-leak incidents | Evaluates incident response capability |
| Rotations still leaving old keys Active | Unclosed transition batches | Catches unfinished tasks |
| Successful Deny tests | Cases where out-of-scope permissions are truly blocked | Proves least privilege works |
| Outages from expired credentials/key swaps | Deployment or credential refresh incidents | Improves zero-downtime procedures |

These metrics are **governance suggestions**, not default Alibaba Cloud SLAs. Alert thresholds and rotation intervals should reflect security policy, regulations, and application characteristics.

## 12. Deployment checklist and self-assessment questions

### 12.1. Pre-production checklist

- [ ] Every credential has a principal, owner, environment, consumers, permission scope, and review date.
- [ ] Confirmed RAM role/STS or federation cannot be used before issuing a long-term AccessKey.
- [ ] Primary account AccessKeys are never used for routine applications.
- [ ] AccessKey Secrets are stored in an approved secrets vault and absent from Git, images, logs, or tickets.
- [ ] RAM policies attach exact Actions and Resources, never granting broad admin permissions out of habit.
- [ ] Rotation scenarios tested across always-on consumers, scheduled tasks, and standby environments.
- [ ] Verified workloads loaded the new secret before disabling the old key.
- [ ] Old keys are disabled then deleted once safety criteria are met; statuses recorded.
- [ ] Leaked-key response playbook exists and prohibits reactivating suspected compromised keys.
- [ ] Permission revocations reviewed direct policies, groups, roles, trust, bucket/resource policies, and remaining valid tokens.
- [ ] At least one allowed API and one denied API have been tested.
- [ ] Auditing, alerts, retention, and log access are appropriately configured.
- [ ] On-call owners, approvers, and recovery contacts are assigned if credential changes cause errors.

### 12.2. Review questions

1. Why does AccessKey ID not carry the same secrecy level as AccessKey Secret, yet inventories still need view access controls?
2. How do disabling an AccessKey and removing a RAM user's permission policy differ?
3. Why must **every consumer** be inventoried before rotating a production key?
4. When an AccessKey is suspected leaked on Git, why are deleting the commit or changing the console password insufficient?
5. Does changing a RAM role's trust policy guarantee every already-issued STS session is blocked immediately?
6. If a Spring Boot app only needs to read prefix materials/ on OSS, how should its policy and credentials be designed?
7. Why must both Allow tests and Deny tests be run after changing credentials or permissions?
8. In a system with a weekly job, why is monitoring for a few minutes after rotation insufficient to confirm all dependencies switched?
9. When an API returns errors after key rotation, which categories of causes must be distinguished?
10. How can an operations team measure whether it is reducing reliance on long-term AccessKeys?

**Answer hints:** (1) ID is an identifier rather than the signing secret, yet aids inference/correlation and must be managed properly. (2) Disabling blocks one credential; editing policies blocks actions/resources for the principal while the credential may stay valid. (3) Missed consumers fail when the old key is disabled. (4) Secrets may already be copied and API AccessKeys do not depend directly on the console password. (5) That cannot be assumed by default; check session lifetime and evaluation/revocation mechanisms. (6) Use role/STS when fitting and a GetObject policy scoped to bucket/prefix. (7) Must prove both allowed functionality and denied boundaries. (8) The job has not run yet and thus has not exercised the new credential. (9) Authentication, authorization, provider config, and infrastructure. (10) Track ratio of workloads using roles, key age, and active long-term AccessKey counts.

Effective **AccessKey lifecycle management and permission revocation** helps Alibaba Cloud applications and infrastructure retain identity control, reduce secret-leakage risk, respond rapidly to incidents, maintain stable operations, and keep security effort and cost predictable at scale.
