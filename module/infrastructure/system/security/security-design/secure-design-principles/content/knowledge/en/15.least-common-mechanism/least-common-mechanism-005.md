# Shared Credentials and Loss of Attribution

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **least common mechanism** principle: reducing shared mechanisms and permissions across principals when shared dependencies create cross-impact paths.
2. Analyze why **shared credentials** expand compromise blast radius, break action attribution, and make permission revocation difficult.
3. Distinguish identities of **humans**, **workloads**, **services**, **jobs**, **tenants**, and **delegated end users**; identify where each must be verified.
4. Design authentication, authorization, and audit flows able to explain **who/what did what, on which resource, under which privileges, and when**.
5. Replace or contain shared credentials using dedicated identities, short-lived credentials, scoped grants, controlled proxies, and separation of duties.
6. Test attribution, revocation, authorization, and single-component compromise scenarios; record architectural trade-offs before deployment.

## 1. Scenario: One API Key for Everyone

An enterprise operates a document management platform. For convenience, five engineers share a single API key `ops-production-key` during production maintenance. Two file-processing workers and a reporting service also share a single database account `app_shared`.

One day, a sensitive record is exported outside approved workflows. The logs show only:

```text
2026-12-03T08:15:10Z  actor=ops-production-key  action=document.export
2026-12-03T08:15:11Z  db_user=app_shared       rows_read=18000
```

The team does not know which engineer or service used the key, where the change originated, whether it was a legitimate job, or whether the key leaked externally. If they immediately disable `ops-production-key`, all five engineers lose maintenance access; if they rotate `app_shared`, multiple applications may go down.

The problem has two sides:

- **Loss of attribution:** logs prove which credential was presented, not necessarily which actual principal performed the action.
- **Overly broad shared coupling:** when multiple people and systems share one credential, an incident, permission change, or revocation in one place impacts all others.

> **Design rule:** Principals with different responsibilities and trust levels should not share a credential carrying broad action capabilities. Reduce unnecessary shared mechanisms and preserve identity, permission scope, and access evidence across every boundary.

## 2. Least Common Mechanism: Fewer Unnecessary Shared Mechanisms

**Least common mechanism** recommends reducing mechanisms depended upon by multiple users or trust domains, since shared parts can become sites of **unintended interaction**, **information leakage**, **resource contention**, or **multi-principal compromise**.

Examples of shared items:

| Shared Mechanism | Prominent Risk | How to Reduce Dependency |
| --- | --- | --- |
| One API key for multiple people | Cannot distinguish operators; hard to revoke individually | Personal identities, MFA, role-based permissions, time-bound access |
| One service account for multiple apps | Compromising one service exposes another's permissions | Workload identities per function/environment |
| One database user reading all tenants | RCE in one component can query data outside its task | Narrow DB roles, Data APIs, tenant/resource scoping |
| One signing key for all token types | Key exposure impacts many audiences and purposes | Separate keys/purposes/issuers or scope per design |
| One message topic broadcasting all data | Unrelated consumers receive sensitive payloads | Per-purpose topics, ACLs, and minimal payloads |
| One CI credential deploying all environments | Compromising test pipeline impacts production | Per-environment identities, trust policies, and separate release gates |
| One cache without tenant binding | Data may be served to another principal | Scoped cache keys and authorization checks on return |
| One account able to delete all audits/backups | Attackers can both cause damage and erase evidence | Separated privileges, retention controls, and independent audit paths |

**Not all sharing is bad.** Well-managed standard libraries, IdPs, secret managers, or brokers can lower complexity and support consistent controls. What to avoid is **sharing credentials, security state, and excessive permissions**, especially when principals have different trust levels.

### 2.1. How Does Least Common Mechanism Differ from Least Privilege?

- **Least privilege** asks: *What should principal A be allowed to do?*
- **Least common mechanism** asks: *Which mechanisms do principals A and B depend on or share, and does that sharing create cross-risk?*

Two applications may both hold minimal permissions yet share **the same secret**. When that secret leaks, you cannot revoke just one application; that is a shared-mechanism issue. Conversely, giving each app its own credential while granting both `admin` still violates least privilege.

Good design needs **both**: narrow permissions and identity/credential boundaries that are not needlessly lumped together.

## 3. How Shared Credentials Break Action Attribution

A credential proves **a secret or private key was presented**, not **who held it at that moment**.

Suppose engineers A, B, and C all know an admin password. A successful login with that password cannot prove A logged in. IP addresses, timestamps, or user-agents may assist investigation, yet rarely identify an individual uniquely.

### 3.1. Levels of Evidence to Distinguish

| Evidence | What Can Be Concluded | What Is Not Proven |
| --- | --- | --- |
| `api_key_id=shared-01` | Request presented an accepted credential | Which engineer or app actually holds/used the key |
| `db_user=app_shared` | DB executed an action under a database principal | Which end user/worker/job triggered the query |
| `source_ip=10.0.1.15` | Request arrived via an observed network address/path | Specific individual, especially behind NAT/proxies |
| `request_id=req-42` | Logs can be correlated under one ID | ID itself is not proof of identity or integrity |
| `user_id` inside JSON payload | Sender **asserted** a user ID | Whether that user ID was genuinely authenticated/delegated |
| Verifier-checked access token | Issuer/audience/expiry/signature or introspection satisfies policy | That principal is authorized on every resource or token wasn't stolen |
| Workload identity via authenticated channel | API identifies calling workload | End user or job behind workload unless trusted context is propagated |
| Audit at enforcement point | Action, principal, and outcome recorded by enforcer | Causes outside visibility or whether identity itself was compromised |

**Good attribution does not guarantee legal non-repudiation.** Even audits with individual identities need protection against spoofing, account takeover, log tampering, clock skew, and unmonitored bypass paths.

### 3.2. Which Identities Must Be Traced?

In multi-tier systems, distinguish at least:

1. **Human actor:** the person clicking a button, approving a release, or running maintenance.
2. **Authenticated user:** the identity authenticated by the system for a session/request.
3. **Workload principal:** the service, pod, or process making the call.
4. **Delegated actor:** the user or system a service represents via a verified delegation mechanism.
5. **Job/task identity:** the specific approved task, with state and scope.
6. **Tenant/resource:** the affected organization and asset.

A DB query from `report-service` does not mean an operations engineer ran it directly. Audits should distinguish **initiator**, **executing service**, **delegated action**, and **decision point** rather than collapsing all of them into one `user` field.

## 4. Threat Model: When a Shared Key Leaks

Suppose a shared API key is copied across three services, two environments, and team runbooks. An attacker obtains a copy from CI logs.

```mermaid
flowchart TD
    LEAK["Shared key leaked<br/>from CI/logs/config"]
    A["Impersonate multiple workloads"]
    B["Call APIs outside task"]
    C["Hard to tell which consumer was compromised"]
    D["Revoking key disrupts<br/>all legitimate consumers"]
    E["Expands affected data / permissions"]
    LEAK --> A
    LEAK --> B
    LEAK --> C
    A --> E
    B --> E
    C --> D
    E --> D
```

**Blast radius** depends on more than how many places store the key. It depends on **actions the key is granted**, **resources it reaches**, **network paths**, **lifetime**, and **ability to re-mint or escalate privileges**.

A shared token valid for five minutes that can read all tenants is still dangerous for those five minutes. A per-service key that can also edit IAM and delete audits is also inadequate. Evaluate the **overall effective power of the credential**.

### 4.1. When Can a "Shared Identity" Be Acceptable?

Multiple replicas of the **same logical workload** can share one service identity—for example, several replicas of Document API deployed for availability. That is **different** from humans or two services with different jobs sharing a password.

When replicas share a workload identity:

- The identity's permissions match the replicas' **common function**.
- Each instance emits distinct telemetry for diagnostics, though instance IDs do not replace workload identity.
- Credentials should be provisioned automatically, short-lived, hard to extract, and never shared outside scope.
- If one replica is compromised, **all permissions of that workload identity are at risk of abuse**; enforce data limits, network rules, and detection.

Every pod need not hold its own permanent role if that adds complexity without meaningfully lowering risk. Right-sized boundaries depend on **function, environment, trust level, and compromise impact**.

## 5. Architectural Examples With and Without Identity Boundaries

### 5.1. Over-Shared Design

```mermaid
flowchart LR
    H["Engineers A/B/C"]
    CI["CI/CD"]
    API["Document API"]
    WORK["Preview Worker"]
    KEY["One shared credential<br/>broad permissions"]
    DB[("Database<br/>all tenants")]
    H --> KEY
    CI --> KEY
    API --> KEY
    WORK --> KEY
    KEY --> DB
```

In this architecture, the DB typically sees only the same `db_user`. When a dangerous change happens, audits struggle to pinpoint origin, and one leaked credential exposes the pipeline, API, and workers alike.

### 5.2. Design With Identities, Scope, and Audit

```mermaid
flowchart LR
    U["Users / staff<br/>individual identity + MFA as needed"]
    API["Document API<br/>workload identity"]
    JOB["Job Service<br/>job ID + scope"]
    WORK["Preview Worker<br/>dedicated identity"]
    DATA["Data API<br/>policy at receiving point"]
    DB[("Narrow DB roles<br/>tenant/resource policy")]
    SEC["IdP / Workload Identity<br/>time-bound credentials"]
    AUD[("Independent audit<br/>actor + workload + job + action")]

    U -->|"Authenticated request"| API
    API -->|"Authorized job request"| JOB
    JOB -->|"Approved job"| WORK
    API -->|"User/resource permissions"| DATA
    WORK -->|"Exact job grant"| DATA
    DATA --> DB
    API -. "Authenticates" .-> SEC
    WORK -. "Authenticates" .-> SEC
    DATA -. "Decision and outcome" .-> AUD
    JOB -. "Job creation / status" .-> AUD
```

Here, **workload identity** tells which service called; verified **user/job context** tells who initiated and why it was permitted; **Data API/DB** blocks out-of-scope access. Layers must be enforced via real access controls, not merely name tags in logs.

## 6. Separating Human Identities from Service Credentials

### 6.1. Human Access

For production administrative actions, prefer:

- Individual or uniquely attributable admin identities, never shared passwords.
- Risk-appropriate strong authentication, such as MFA, plus session protection.
- RBAC/ABAC or policies matching action/resource scope.
- Time-bound elevated access (*just-in-time*), requiring independent approval where warranted.
- Auditing at the target system itself, capturing verified actor, action, and resource.
- Offboarding processes: losing status or leaving the team revokes **only that person** without rotating passwords for the whole group.

Rotating a shared password after an employee leaves is easy to forget, leaves unclear who kept copies, and disrupts everyone else.

### 6.2. Workload Access

A backend calling a database, secret manager, or cloud API should prefer platform-verified **workload identity** instead of static passwords copied into images, repositories, or shared config files.

Technical options include runtime identities, federated identities, mTLS, or short-lived tokens from IdP/KMS/secret managers depending on platform. Verify for every option:

1. Which workload does the issuer actually authenticate?
2. Do tokens/credentials carry proper **audience, permissions, environment, and expiration**?
3. Can one workload obtain credentials meant for another?
4. Does the target service independently verify identity and scope?
5. If an instance is compromised, can permissions be revoked and re-issuance blocked?
6. Can deployment config edits let a workload switch itself to a higher identity?

A short-lived token adds little safety if a workload can request new admin-level tokens on demand or edit trust policies to escalate.

## 7. Tracing Users Across Multiple Services Without Creating Spoofing Channels

A user request travels Gateway → Report Service → Data Service. Data Service needs to know:

- **Which workload** called (`report-service`)?
- **Which user** initiated (`user-42`)?
- **Which action** was authorized (`report:export`)?
- **Which resource/tenant** (`tenant-A`, `report-17`)?
- **What evidence** proves those attributes are trustworthy?

### 7.1. Never Trust Caller-Asserted User IDs

Insecure example:

```http
POST /internal/reports/export HTTP/1.1
X-User-Id: admin
X-Tenant-Id: tenant-B
X-Role: owner
```

If Data Service trusts these headers without authentication and delegation boundaries, callers can impersonate anyone.

The Gateway may strip client-sent headers and inject trusted ones **only when** the backend accepts traffic solely from the authenticated gateway with zero bypass paths. For service-to-service architectures, use delegation proof or tokens issued by a trusted issuer and validated by the resource server for audience, scope, and expiration.

### 7.2. Distinguishing Delegation from Impersonation

**Delegation** grants a principal permission to perform a constrained set of actions on behalf of another user or system. **Impersonation** acts directly as another identity, generally carrying higher risk and requiring stricter controls/logging.

Do not simply forward a broad-privilege token across every service or let any backend set an arbitrary `sub`. When delegation is required, bound audience, scope, resource, expiration, and issuance paths while recording both **executing actor** and **represented user**.

Standards such as OAuth token exchange fit certain architectures, but use only supported libraries/platforms properly configured—never invent custom signing schemes for raw user-ID payloads and treat them as secure tokens.

### 7.3. Trace IDs Are Not Proof of Identity

`trace_id`, `request_id`, or `correlation_id` stitch execution chains across services. They do not prove who the user is, nor do they protect logs from tampering.

Client-supplied trace IDs can collide or be chosen deliberately; validate formats, never use them as access credentials, prevent logging sensitive payloads, and protect telemetry stores.

## 8. Audit Pattern: Recording Actor, Executor, and Decision

A useful audit event captures **verified provenance, what happened, and the outcome**:

```json
{
  "eventId": "evt-811",
  "occurredAt": "2026-12-03T08:15:10Z",
  "actor": {
    "type": "user",
    "subjectId": "user-42",
    "issuer": "trusted-idp"
  },
  "executor": {
    "type": "workload",
    "subjectId": "report-service-prod"
  },
  "delegation": {
    "jobId": "job-708",
    "authorizationId": "grant-120"
  },
  "action": "report.export",
  "resource": {
    "tenantId": "tenant-A",
    "reportId": "report-17"
  },
  "decision": "ALLOW",
  "outcome": "SUCCEEDED",
  "requestId": "req-912",
  "policyVersion": "report-policy-5"
}
```

This is a **schema example**, not a real authentication event. `actor.subjectId`, `executor.subjectId`, and `authorizationId` must come from **verified** sources. If a service logs arbitrary self-asserted actors, logs can still contain forged events.

### 8.1. Where Are Logs Trustworthy?

| Location | Useful For | Limitations |
| --- | --- | --- |
| Gateway | Evidence of incoming request authentication and routing | Cannot verify what DB actually did if bypass paths exist |
| Service | Business intent, user/job context, outbound calls | If compromised, service can skip, falsify, or wipe local logs |
| Data API / DB audit | Actual data operations at execution point | Needs trusted actor context if DB sees only service DB user |
| IdP/KMS/Secret Manager | Credential issuance/usage and key operations | May not know the final business resource |
| CI/CD and control plane | Who changed images, configs, roles, or policies | Does not replace runtime data audits |
| Independent audit store | Controlled aggregation, retention protection, forensics | Still needs clock sync, ingest control, and source integrity |

Logging **at the authorization enforcement point** is especially vital: merely logging "service checked permissions" while giving DB credentials read access across every table fails to prove actual data access boundaries.

### 8.2. What Should an Audit Event Exclude?

Never record raw access tokens, refresh tokens, passwords, private keys, session cookies, full document contents, or DB connection strings. On denials, log violation type, principal, and resource at permitted granularity without capturing sensitive payloads from unauthorized requests.

Separate audit retention/deletion permissions from the application accounts being monitored. If the same credential can both export data and wipe export logs, attribution collapses when that credential is compromised.

## 9. TypeScript Example: Verifying Context and Auditing After Decisions

The following is **boundary-illustrating pseudocode**, not a complete identity or audit library. It assumes middleware verified tokens/workloads and produced a `VerifiedRequestContext` from trusted sources.

```ts
type VerifiedRequestContext = {
  actorId: string;
  actorIssuer: string;
  executorWorkloadId: string;
  tenantId: string;
  requestId: string;
  jobId?: string;
};

type ExportDecision = {
  allowed: boolean;
  policyVersion: string;
  authorizationId?: string;
};

async function exportReport(
  context: VerifiedRequestContext,
  reportId: string
): Promise<ExportedReport> {
  if (!context.actorId || !context.executorWorkloadId ||
      !context.tenantId) {
    throw new UnauthorizedError();
  }

  // Tenant scope derived from verified identity/delegation.
  const report = await reportRepository.findInTenant(
    context.tenantId,
    reportId
  );
  if (!report) {
    throw new NotFoundError();
  }

  const decision: ExportDecision = await reportPolicy.evaluate({
    actorId: context.actorId,
    executorId: context.executorWorkloadId,
    tenantId: context.tenantId,
    jobId: context.jobId,
    action: "report:export",
    report
  });

  // Log decision at accountable component, free of secrets.
  await securityAudit.recordDecision({
    actorId: context.actorId,
    actorIssuer: context.actorIssuer,
    executorId: context.executorWorkloadId,
    tenantId: context.tenantId,
    reportId,
    action: "report:export",
    allowed: decision.allowed,
    requestId: context.requestId,
    jobId: context.jobId,
    authorizationId: decision.authorizationId,
    policyVersion: decision.policyVersion
  });

  if (!decision.allowed) {
    throw new ForbiddenError();
  }

  // Export storage/DB must still enforce bounds at read and write time.
  return reportExporter.exportAuthorized({
    tenantId: context.tenantId,
    reportId: report.id,
    authorizationId: decision.authorizationId
  });
}
```

### 9.1. What This Snippet Does Not Automatically Guarantee

1. **Context authenticity:** a TypeScript type does not stop other code from instantiating the object. AuthN and delegation proof must occur at authoritative boundaries.
2. **TOCTOU:** an authorization decision can go stale before export actually reads data. For long jobs, use time-limited grants and check state/resources at time of use.
3. **Audit availability:** if mandatory auditing cannot persist durably, define explicit behavior (e.g., reject highly sensitive actions or use a reliable durable audit queue). Never silently treat failed logging as recorded evidence.
4. **Exported data bounds:** repositories or storage must still enforce tenant/resource limits. Calling `reportPolicy.evaluate` alone does not block a repository exposing a global query path.
5. **Audit writer permissions:** workloads must not modify or delete events after writing. A self-reported log ID never substitutes for verification at the Data API.
6. **Final outcome:** `recordDecision` records the decision; knowing whether the export succeeded or failed requires an outcome event clearly linked to the decision and job, avoiding conflating `ALLOW` with "data exported."

Systems with strict audit requirements should design event emitters, durable persistence, ordering, outcome reconciliation, and dedicated failure policies rather than calling a generic logger.

## 10. Shared Database Accounts: A Common Place Attribution Breaks

A DB account `app_shared` shared by APIs, workers, analytics, and migrations typically causes three problems:

1. **Excess privilege:** if the account holds broad grants, every component inherits the full privilege set.
2. **Ambiguous audits:** the DB sees only `app_shared` even when actions come from many systems.
3. **Painful revocation:** changing the password or killing sessions can break every consumer simultaneously.

### 10.1. Options to Reduce Sharing

| Model | Attribution Capability | Impact Scope | Trade-Offs |
| --- | --- | --- | --- |
| One DB user for all services | Mostly shows only shared principal | Usually broad if grants are pooled | Minimal setup, large compromise risk |
| Dedicated DB role per service | DB identifies source service at role level | Bounded by table/schema/action | Managing grants, migrations, and pools |
| Data API owning the data | Can verify actor/workload/job before data access | Centralized data policy and clear scope | Latency, availability, API ops |
| DB role/tenant isolation, RLS where fitting | Adds storage-layer controls if configured properly | Can cut cross-tenant access | Role, transaction, context, and policy complexity |
| Per-service short-lived credentials | Easy per-service revocation and shorter lifetime | Depends on credential's grants | Issuance, rotation, pooling, and observability |

### 10.2. Example DB Permission Principles

```sql
-- Illustrative example of function-separated roles;
-- run via authorized DB management workflow, not an app account.
GRANT USAGE ON SCHEMA reports TO report_service;
GRANT SELECT ON reports.authorized_views TO report_service;

GRANT USAGE ON SCHEMA notifications TO notification_service;
GRANT SELECT, INSERT, UPDATE
ON notifications.delivery_state TO notification_service;

-- Do not grant notification role read access to full report tables,
-- user identities, secrets, or all-tenant data.
```

This is a conceptual pattern, not a complete DB provisioning script. Inspect default privileges, role inheritance, public grants, view/function owners, migration accounts, and engine-specific policy bypasses. **A dedicated role with `SELECT` across all tables still falls short of least privilege.**

### 10.3. When a Shared DB Account Must Be Used

Some platforms use one database principal across connections while enforcing user permissions in a Data Service/repository, or face legacy constraints that cannot change immediately. In such cases:

- Never treat `db_user` as the end-user identity.
- Record business audits with verified principal and correlation IDs; at the data layer, log actual executed operations.
- Minimize DB privileges as tightly as possible; separate maintenance/migration accounts.
- Enforce tenant/resource-scoped queries and appropriate DB policies; test bypass paths.
- If using session variables for tenant context, set them inside trusted transaction scopes and reset them on pool return.
- Clearly document **residual limits**: a compromised process holding DB credentials can bypass app-level authz code unless the DB enforces independent bounds.

Storing end-user context in a database session variable **does not prove that end user was authenticated**. If a compromised app can set the variable freely, stronger data boundaries are needed per the threat model.

## 11. Shared Credentials in Kubernetes, Cloud, and CI/CD

### 11.1. Kubernetes ServiceAccounts

A Kubernetes `ServiceAccount` represents workload identity in a cluster. Multiple Pods of **one logical application** may share a ServiceAccount, yet one high-privilege ServiceAccount must not be shared across unrelated namespaces, jobs, and services.

Common risks:

- A ServiceAccount bound to a broad RoleBinding, reused by multiple services.
- Pods able to switch to a privileged ServiceAccount due to weak deploy/admission controls.
- Kubernetes API tokens mounted even when the workload never calls the API.
- CI/CD identities permitted to edit `RoleBinding`, `serviceAccountName`, or self-governing admission policies.

Example worker that does not call the Kubernetes API:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: preview-worker-example
  namespace: documents
spec:
  serviceAccountName: preview-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: example.invalid/preview-worker:reviewed
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
```

This manifest is illustrative and incomplete for production. Disabling default API token mounting closes one path, yet **does not revoke cloud IAM permissions** attached via other workload-identity bindings or protect data the worker already holds. Verify RBAC, admission controls, pod identities, and effective data permissions.

### 11.2. Cloud Identities and API Credentials

For cloud services, prefer provider-supported workload/federated identities where suitable, with trust policies binding **exact source, environment, resource, and audience**. Avoid baking long-lived access keys into images or sharing secrets across environments.

If staging and production share keys, a staging leak becomes production access. Separating identities and policies per environment cuts propagation paths.

### 11.3. CI/CD

A single CI token able to build, sign artifacts, deploy production, edit IAM, and wipe audits is a concentrated point of compromise. Separate:

- **Build identity** permitted to read source and produce artifacts.
- **Release/deploy identity** limited to deploying approved artifacts within its target environment.
- **IAM/policy identity** changing permissions via dedicated workflows.
- **Audit identity** holding separate retention/query rights.

Never let every workflow use a secret merely because CI already stores it. Use time-bounded credentials, per-environment identities, and release conditions. Audit workflows, runners, branches, and who can edit approval paths.

## 12. Shared Third-Party Provider Keys: When Immediate Avoidance Isn't Possible

An external API provider may issue **only one key per organization account**, without per-app or per-user identities. Never solve that by distributing the raw key to all frontends, workers, and employees.

An impact-reducing architecture:

```mermaid
flowchart LR
    U["User / Component A/B<br/>separate identities"]
    P["Integration Gateway<br/>AuthN + AuthZ + quota"]
    VAULT["Secret Manager<br/>provider key"]
    EXT["Third-party API<br/>sees only provider key"]
    AUD[("Internal audit<br/>actor/workload + action")]
    U -->|"Scoped request"| P
    P -->|"Fetch secret at runtime"| VAULT
    P -->|"Bounded provider call"| EXT
    P -. "Correlated event" .-> AUD
```

The **Integration Gateway** holds the provider credential and permits only authorized operations from verified principals. Quotas, rate limits, tenant checks, actions, payloads, and auditing are enforced here.

### 12.1. What Can and Cannot Be Proven

When the provider sees only a shared key, **provider logs cannot distinguish** which internal user or component initiated a call. Internal Integration Gateway audits provide supplemental evidence, depending on whether:

- All provider calls are genuinely forced through the gateway.
- The raw provider key never leaked to let someone call the provider directly around the gateway.
- The gateway verifies caller and scope, prevents context spoofing, and logs accurately.
- Provider request/response IDs can be correlated with internal transactions.

This is a **compensating control**, not equivalent to a provider supporting per-actor identities. Document this risk in an ADR, restrict provider key scopes/features if supported, and consider changing plans/providers when risk exceeds control capacity.

### 12.2. Avoid Turning the Gateway into a "New Super-Privilege"

A central gateway lowers key copies yet can become a **single point of compromise** if it:

- Accepts any request without user/workload AuthZ.
- Lets callers pick arbitrary URLs, HTTP methods, or provider privileges.
- Logs raw keys or sensitive payloads.
- Holds admin rights to unrelated systems.
- Lacks load limits, timeouts, tenant partitioning, or monitoring.

Reducing shared mechanisms must balance against **new risk concentration**. Design the shared component to be small, narrowly privileged, observable, and testable.

## 13. Lifecycle Management: Rotation Does Not Replace Revocation

| Action | Goal | With Shared Credentials |
| --- | --- | --- |
| **Provisioning** | Issue valid credential to the right actor/workload | Each copy widens exposure surface |
| **Rotation** | Transition to a new credential/key | Must coordinate across many consumers and versions |
| **Revocation** | Invalidate old credential at points of use | Can cut off all consumers at once |
| **Actor removal** | Stop one person/service from acting | Hard to isolate if everyone shares one secret |
| **Audit/investigation** | Scope misuse | Logs may show only one credential name |
| **Copy cleanup** | Remove secrets from repos/logs/images | Does not invalidate the key at the provider/IdP |

**Key point:** deleting `SHARED_API_KEY` from a secret manager or Git does not invalidate a stolen copy. You must check and revoke the credential at the system **actually accepting the credential**.

### 13.1. Playbook When a Shared Key Leaks

1. Map every consumer, permission scope, environment, and connection path using the credential.
2. Assess urgency: can the key read data, alter config, sign tokens, or wipe logs?
3. Reduce exposure immediately: disable/revoke at target systems where feasible; restrict allowed sources and actions.
4. Migrate legitimate consumers to separate identities/credentials in waves with continuity planning.
5. Verify the old key is rejected; never rely solely on vault update messages.
6. Investigate audits across gateways, target services, IdP, DB, KMS, CI, and relevant stores; never guess individuals solely from a shared key name.
7. Narrow permissions, purge copies from images/logs/repos, and fix the leak path.
8. Establish a long-term plan to eliminate shared credentials across independent principals.

Not all providers support multiple simultaneous active keys. Plan cutover windows against security urgency, testing transition steps and rollback plans **that never reuse a compromised credential**.

## 14. Audits Must Survive Failure Scenarios

A system with distinct identities that stores logs only locally inside each service still loses attribution when a service is compromised or a node terminates. Design audit logs as a **security asset**.

### 14.1. Minimum Properties

- **Provenance:** verify event origin; separate client-claimed actor fields from verified identities.
- **Completeness:** capture sensitive operations and key bypass paths, not only main endpoints.
- **Integrity:** protect against unauthorized edits/deletes; enforce retention and separate permissions.
- **Correlation:** link requests, jobs, token grants, DB ops, and provider calls via trusted identifiers.
- **Freshness:** manage clocks, ordering, retries, and duplicate events.
- **Confidentiality:** prevent audits from becoming stores of passwords, tokens, raw documents, or unnecessary PII.
- **Availability:** pre-define behavior when the audit sink fails, especially for permission changes and sensitive exports.

### 14.2. Fail Securely and Audit Outages

Do not shut down an entire system on every logging hiccup; equally, never silently permit ultra-sensitive operations when mandatory auditing is down.

Classify actions:

| Action | Audit Outage | Applicable Handling |
| --- | --- | --- |
| Reading public content | Low sensitivity | Continue per policy and track monitoring errors |
| Exporting customer data | Sensitive | Require durable audit persistence or reject if unmet |
| Modifying IAM/RBAC permissions | Highly sensitive | Refuse changes lacking mandatory audit evidence |
| Processing approved jobs | Depends on data and contract | May use a durable audit outbox/queue as designed |
| Break-glass | High privilege | Alert and record evidence via an independent redundant channel |

A transactional outbox coordinates data mutations with event emission in some architectures, yet **does not automatically ensure all logs are accurate or tamper-proof**. Inspect outbox delete permissions, retry behavior, lag, and evidence at target sinks.

## 15. Testing Authorization and Attribution Across Multiple Paths

| Scenario | Test Path | Expected Result |
| --- | --- | --- |
| Engineers A and B both act | Admin access using separate identities | Audit distinguishes each verified actor |
| Engineer A loses permissions | Revoke A's role while B stays valid | A is denied; B suffers no unintended disruption |
| Worker A compromised | Use A's identity to access B's resources | Denied by service/DB/IAM |
| Token issued for service A | Sent to service B with different audience | Verifier B rejects |
| Tenant A user requests tenant B export | Via Report Service/Data API | Denied; no unauthorized content returned |
| Caller spoofs user header | Sends `X-User-Id: admin` directly | Untrusted without authentication/delegation |
| Job cancelled | Worker uses revoked job grant | No new out-of-scope access per policy |
| Shared provider key exposed | Controlled direct call to provider in test env | Evaluates limits of internal audits and revocation response |
| Signing key compromised | Assess forged token paths and rotation | Revoke per strategy; verify old/invalid tokens blocked |
| API uses shared DB role | Check effective perms via cross-tenant query | Sees no out-of-scope data; document residual RCE risk |
| Audit service fails | Simulate audit sink unavailable | Sensitive actions follow approved failure policy |
| CI token exposed | Attempt to edit IAM, audit, and deploy out of scope | Denied by target systems |
| Logs contain sensitive data | Trigger auth/DB/CI errors and inspect logs | Zero raw credentials/tokens/secrets recorded |
| Offboarding | Revoke single user and their credentials | No shared key rotation needed for remaining staff |

### 15.1. Negative Testing at Enforcement Points

A unit test checking `canAccess()` returns false is necessary, not sufficient. Test with **the worker/service's real credentials** against the Data API, KMS, database, broker, or cloud API. If a service can still connect directly to the DB with a shared admin password, controller tests do not prove complete mediation.

**Attribution must also be tested:** trigger two authorized requests from two different principals to the same API, then reconcile source and enforcement-point audits. If both show only `app_shared` with no trusted context evidence, attribution requirements fail.

### 15.2. Testing Concurrent Operations and Consistency

A system might log "ALLOW" and then fail before writing the file. Distinguish **decision**, **execution start**, and **completion outcome** using correlation IDs and reliable event delivery.

For long-running jobs, permissions can change after enqueueing. Designs must define re-evaluation timing, TTL-bound job grants, revocation handling, and acceptable revocation lag. Never let storing a user ID in a queue replace authorization checks.

## 16. Drift: How Separate-Identity Designs Gradually Collapse into Sharing

In operations, temporary exceptions easily become permanent:

- Creating `shared-prod-admin` for an incident, then every engineer keeps the password.
- Two services sharing one Kubernetes ServiceAccount from copy-pasted manifests.
- CI using a production token in staging to cut setup time.
- A service granted `secrets:readAll` or DB admin after a migration error.
- A team generating a provider API key and pasting it into chat for multiple services.
- Logs configured to capture only generic account names without actor/job context.
- Admins able to edit policies themselves and delete their own action history.

### 16.1. Inventory by Asset and Owner

For every sensitive credential or shared mechanism, record:

| Attribute | Question |
| --- | --- |
| **Owner** | Who is responsible for provisioning, rotating, revoking, and incident response? |
| **Consumers** | Which people, services, instances, and environments use it? |
| **Purpose** | Why is it shared, and can it still be separated? |
| **Permissions** | Actions, resources, and validity window? |
| **Storage/distribution** | Does the credential sit in vault, images, CI, laptops, or logs? |
| **Audit** | Do logs attribute actor, workload, and job independently? |
| **Rotation** | Can one consumer rotate independently, or does it disrupt multiple consumers? |
| **Revocation** | Where are permissions enforced, and what is revocation lag? |
| **Failure impact** | If exposed/unavailable, which compartments are impacted? |

Monitor **desired state** (approved policies) against **actual state** (IAM/RBAC, secret consumers, CI bindings, pod identities, DB grants, live credentials). Clean boundary diagrams on paper do not prove production remains clean after months of hotfixes.

## 17. Practice Exercise: Redesigning a Shared-Key System

### 17.1. Context

A multi-tenant reporting service currently looks like this:

```text
Human access:
  6 engineers share the prod-admin password.
  Audit records only actor=prod-admin.

Runtime:
  report-api, export-worker, notification-worker
  all use DB_USER=app_shared with SELECT/UPDATE on all tables.
  All Pods use Kubernetes ServiceAccount=default.

Integration:
  One provider API key lives in frontend builds and CI variables.
  Every consumer knows the raw key and calls the provider directly.

Jobs:
  Queue carries { userId, tenantId, reportIds }.
  Worker trusts payload and skips re-checking permissions at runtime.

CI/CD:
  One token can deploy, edit IAM/RBAC, and delete audit logs.
```

### 17.2. Tasks

1. Identify at least **seven paths** sharing credentials or mechanisms that break attribution or widen blast radius.
2. Build an identity matrix for **humans, report API, export worker, notification worker, CI build, CI deploy, IAM admin, and audit**.
3. Diagram a request/export path from user to DB/provider preserving **actor, executor, job, action, tenant, and authorization decision**.
4. Propose replacements for `app_shared` or compensating controls, stating residual limits if DB roles cannot be split immediately.
5. Design a proxy for the shared provider key: only the gateway holds the raw key; consumers authenticate with distinct identities and scopes.
6. Write at least **six negative tests** and two positive tests, including revoking engineer A while engineer B continues operating.
7. Write a phased migration/rotation plan, incident steps if the old credential is suspected leaked, and audit reconciliation notes.
8. Identify two remaining **common-mode failure** scenarios, e.g., compromise/outage of the IdP, KMS, or Integration Gateway.

### 17.3. Reference Solution Approach

**Weaknesses:** shared admin password; audits cannot identify individuals; shared over-privileged DB account; default Kubernetes ServiceAccount reused across workloads; provider key exposed to frontends; CI able to modify security boundaries; queues trusting sender-asserted user/tenant; no per-job authorization; rotating one credential disrupts multiple consumers.

**Proposed design:** engineers use individual identities with time-bounded access; workloads use function/environment identities; Data API or DB roles restrict by service, tenant, and job; an integration gateway holds the provider key while validating callers/scopes and auditing; build/deploy/IAM/audit pipelines separate privileges.

**Testing:** notification worker cannot read sensitive reports; export worker cannot read tenant B using a tenant A grant; spoofed `X-User-Id` rejected; offboarded user A cannot log back in; user B unaffected; CI deploy cannot alter IAM; provider key absent from client bundles; legitimate exports fully trace actor/workload/job.

**Residual limits:** the external provider may still see only the shared key; internal logs must be protected and cannot prove who called the provider directly if the raw key ever leaks. A central IdP, KMS, or proxy concentrates authority and needs hardening, rate limiting, monitoring, separation of duties, and incident plans.

## 18. Migration Plan Without Breaking the Evidence Chain

For systems migrating off shared credentials, coordinate **live paths, audits, and revocation** together:

1. **Inventory and classify:** document every consumer, current permission, secret location, and log; block onboarding new consumers onto the legacy credential.
2. **Design target identities/policies:** separate human, workload, environment, and IAM/DB permissions; standardize actor/executor/job audit schemas.
3. **Stand up controlled new paths:** provision least-privilege identities, wire tests against Data API/provider proxy; confirm logs and correlation before shifting traffic.
4. **Migrate in waves:** move lower-risk consumers onto dedicated credentials, verify positive/negative tests, and prevent any actor from self-escalating.
5. **Shrink old permissions:** revoke migrated scopes; restrict allowed sources/issuance, set hard cutoff dates, and monitor legacy key usage.
6. **Disable old credentials at enforcement points:** re-test to ensure the old key is actively rejected—not merely deleted from the vault.
7. **Maintain audit continuity:** link request/job IDs across old and new paths; explicitly document historical periods where only shared identities were logged.
8. **Purge copies:** clean CI variables, logs, images, repo history, docs, and backups per policy.
9. **Post-migration drill:** test revoking a single actor/workload, simulate key exposure, verify policy effectiveness, and document residual risk.

If a provider allows only one active key at a time, schedule dedicated cutover windows and account for availability. If a key is suspected compromised, never roll back to the leaked key merely to restore service quickly.

## 19. Sample Architecture Decision Record

```text
ADR-063: Eliminate Shared Credentials Across Independent Principals

Context:
- Human admins and multiple workloads currently share credentials.
- Database/provider logs cannot reliably attribute actors and jobs.
- One leaked/revoked key impacts multiple services and tenants.

Decision:
- Human admins use individual identities, MFA, and time-bound permissions.
- Workloads use function/environment identities with minimal scope.
- Do not share a single DB admin account across APIs, workers, and analytics.
- Requests carry verified actor + executor + delegation/job context.
- Resource APIs/DBs enforce permissions at point of use, ignoring client metadata.
- Shared provider keys (if mandatory) reside solely in an integration gateway,
  never distributed to clients or arbitrary workers.
- Separate build, deploy, IAM policy administration, and audit permissions.
- Audits record decisions and outcomes, protected with retention and delete controls.
- Rotation, revocation, and privilege-separation tests are operational requirements.

Rejected Alternative:
- Keep one shared password/API key/DB user system-wide.

Rationale:
- Cannot pinpoint actual users; offboarding/individual revocation is painful.
- Compromising one consumer lets attackers abuse permissions of many others.

Trade-offs:
- More workload identities, DB roles, and trust policies to manage.
- Requires token/grant issuance, observability, and delegation testing.
- Gateway/provider and IdP remain shared dependencies concentrating risk.

Acceptance Tests:
- Revoking actor A does not strip actor B's legitimate permissions.
- Wrong-audience/scope/tenant tokens and revoked jobs are rejected.
- Notification worker cannot read out-of-task DB data.
- API and DB audits distinguish workload, job, and actor where evidenced.
- CI deploy cannot edit IAM or delete audits.
- Legacy shared keys are rejected at enforcement points post-migration.

Residual Risk:
- Providers supporting only one shared key may lack per-actor provider audits.
- If the integration gateway or identity issuer is compromised, attackers could
  forge multiple requests; requires independent defenses and monitoring.
```

## 20. Pre-Deployment Architecture Review Checklist

- [ ] Identified all shared credentials, shared DB accounts, shared signing keys, service accounts, and CI/CD rights.
- [ ] Distinguished personal, workload, job, and delegated user identities.
- [ ] Human admins do not share passwords/API keys where individual identities are available.
- [ ] Each workload holds permissions scoped to its function, environment, resources, and duration.
- [ ] Production keys are never shared with staging, tests, frontends, or unneeded accounts.
- [ ] Service-to-service calls verify caller, issuer/audience/scope, and delegation where applicable.
- [ ] Clients cannot spoof user/tenant/role via headers or queue payloads.
- [ ] Data APIs/repositories/DBs enforce permissions by tenant, resource, and action.
- [ ] DB roles and Kubernetes ServiceAccounts are not granted broad rights for convenience.
- [ ] ServiceAccount tokens are not mounted if the workload never calls the Kubernetes API.
- [ ] CI build, deploy, IAM, and audit are not collapsed into one system-wide credential.
- [ ] Shared provider keys (if unavoidable) are not distributed to consumers; guarded by proxy/scope/quota/audit.
- [ ] Audits store actor, executor, delegation/job, action, resource, decision, and outcome from trusted sources.
- [ ] Correlation IDs aid tracing but are never used as identity proof.
- [ ] Logs are protected against unauthorized tampering/deletion and never contain raw secrets/tokens.
- [ ] When mandatory policy/audit fails, sensitive operations fail securely.
- [ ] Rotation, revocation, and single-actor/service offboarding are implemented and tested.
- [ ] Audited effective permissions and checked for leftover key copies in images, CI, logs, vaults, and backups.
- [ ] Negative tests cover DB, API, IAM, CI, and provider integrations.
- [ ] Simulated single-credential compromise and assessed blast radius.
- [ ] Shared dependencies such as IdP, KMS, and proxies are hardened with incident response plans.
- [ ] An ADR documents why any unavoidable shared credential remains and its compensating controls.

## 21. Self-Assessment Questions

1. How does least common mechanism differ from least privilege, and why combine both?
2. If audits show only `db_user=app_shared`, can we definitively identify which engineer exported data?
3. Is a ServiceAccount shared by replicas of the same service equivalent to an admin password shared by multiple people?
4. Why do `X-User-Id` or `trace_id` headers fail to solve identity attribution?
5. How should actor, executor, delegated user, and job identity be distinguished?
6. Why does a short-lived token with `admin` rights still carry a large blast radius?
7. When a provider offers only one shared key, what does an Integration Gateway solve and what can it not prove?
8. During a credential leak, how do rotation, revocation, and deleting secret copies differ?
9. Why does a separate DB role per service still fail to protect tenants if each role's grants are overly broad?
10. If requests pass through a service cleanly, what RCE risk remains when the DB account holds system-wide rights?
11. How should a system respond when mandatory auditing fails during a sensitive data export?
12. Which tests prove revoking one person or workload does not unnecessarily disrupt other principals?

**Remember:** **Shared credentials are a clear sign of a shared mechanism that weakens privilege separation and attribution.** Minimize sharing identities/secrets across distinct principals, restrict permissions at receiving points, preserve verified actor–executor–job context, and maintain independent audits. When a shared credential is unavoidable, apply compensating controls and document the limits of attribution evidence. Combining least common mechanism with least privilege, complete mediation, defense in depth, and fail securely keeps minor incidents from escalating into broad breaches.
