# Shared Service Accounts: When Multiple Parties Share a Service Account

A service account lets software access resources using a machine identity. When multiple applications, scripts, or teams use that same account, creating fewer accounts may feel convenient initially, yet permission boundaries, accountability, and incident response easily get muddled.

A **shared service account** is a service account used by multiple parties. To assess whether it is appropriate, determine whether those parties genuinely belong to the same workload with the same purpose and permissions, or are independent workloads merged into one identity.

This lesson focuses on how sharing affects least privilege, traceability, credential lifecycles, and plans to split accounts while keeping services operational.

## 1. "Sharing" Takes Multiple Forms

One cannot judge solely by the number of processes using an account. One must inspect purpose, environment, trust level, lifecycle, and credential issuance.

| Case | What is being shared | Points to evaluate |
| --- | --- | --- |
| Multiple replicas of the same production service | One logical identity for the same workload | Do replicas share permissions, is instance distinction needed, and how are credentials issued |
| Reporting app, payment job, and backup tool | One principal across independent workloads | Permissions accumulate, hard to revoke individually, and blast radius expands |
| Production and testing environments | Identity across two environments | Less-protected environment can become an entry point into production resources |
| Multiple engineers holding the same service key | Credential usable to impersonate the service | Hard to tell who used the key; hard to revoke per person |
| A broker called by multiple apps | An intermediary service with its own identity | Does the broker authenticate each caller and restrict operations, or merely forward broad access |

### 1.1. Multiple replicas are not necessarily mis-scoped sharing

Ten replicas of `inventory-api` may jointly represent one service, operated by the same team, requiring the same permission set. A stable service identity can fit that model.

However, sharing a logical identity does not require copying a long-lived private key into all ten replicas. The platform may issue distinct, short-lived credentials per execution instance that still map to the same authorized principal. This capability depends on the workload identity mechanism in use.

If per-instance permission isolation or auditing is required, a shared principal may be insufficient. Decide identity granularity from real requirements, rather than assuming every process needs its own account or all processes should share one.

### 1.2. Same operating team does not mean same workload

Two applications managed by one team can still process different data, run in different environments, and have independent lifecycles. Separating accounts by application or task boundary supports independent permission control and revocation even when the owner is the same team.

## 2. The Risk of Accumulated Permissions

Suppose three workloads have different needs:

| Workload | Actual need |
| --- | --- |
| `report-reader` | Read one reporting view |
| `payment-scheduler` | Create payment orders within approved scope |
| `backup-restorer` | Read and decrypt a backup set for recovery |

If all three authenticate as `svc-automation-shared`, that account may have to be granted all of the permissions above. In a simple model without extra conditions or denies, the granted permission set takes the form:

```text
Permissions(shared)
    = Permissions(report-reader)
    ∪ Permissions(payment-scheduler)
    ∪ Permissions(backup-restorer)
```

Receivers seeing only the shared principal cannot tell on their own which application sent the current request in order to apply a distinct permission set. If the shared credential enables exercising all of those permissions, an attacker controlling the reporting app could try invoking payment or backup permissions as well.

Grant conditions, audience, token scopes, or an independent enforcement point can narrow permissions in some designs. Yet the restriction must actually be enforced by the system, not rely on a convention that "the reporting app will only call the reporting API."

```mermaid
flowchart LR
    A[Reporting application] --> S[Shared service account]
    B[Payment job] --> S
    C[Restore tool] --> S
    S --> R[Report read permission]
    S --> P[Payment creation permission]
    S --> K[Backup read and decrypt permission]
```

The diagram illustrates a merged authentication boundary. Actual blast radius still depends on access conditions, network segmentation, and other controls, yet applications self-limiting their features does not replace least-privilege grants.

Google Cloud notes three challenges when multiple applications share a service account: differing lifecycles, diverging permission needs over time, and difficulty tracing activity back to the right application. Its documentation recommends dedicated service accounts per application. [Source: Best practices for using service accounts securely](https://docs.cloud.google.com/iam/docs/best-practices-service-accounts).

## 3. How Does Traceability Degrade?

An audit entry showing only principal `svc-automation-shared` tells which identity authenticated, yet may not tell which application or person caused the action.

For instance, an anomalous write at 02:00 could originate from a legitimate job, a manually run script, or a stolen credential copy. If all three use the same credential and access path, resource logs may lack enough detail to distinguish them.

To investigate effectively, systems may need to correlate details such as:

- Authenticated workload identity at the credential issuer or request receiver.
- Related execution session, job, deployment, or pipeline.
- Pipeline initiator when an action has a human origin.
- Request identifier, timestamp, and affected resource.
- Delegation or impersonation info where supported and recorded by the platform.

Evidence sources must be collected and protected properly. An `X-Application-Name` header arbitrarily sent by a caller may help lookup during normal operation, yet does not prove call origin once the caller is compromised. Do not use a self-declared label as an authorization basis without trustworthy binding.

Similarly, do not assume every form of impersonation erases user attribution. Some platforms can record the requesting principal and delegation chain. Verify log types, collection configs, and what target services actually store. Sharing one private key across multiple people differs from an impersonation flow with personal authentication and auditing.

## 4. Shared Credentials Create Operational Coupling

### 4.1. Rotation affects multiple parties

When multiple workloads share a secret, rotating it requires knowing every location that received a copy and when each switches to the new version. An infrequently run script or an out-of-inventory config may fail weeks later.

Keeping both old and new secrets active too long to avoid disruption extends the window during which the old secret can be abused. Revoking the old version too early breaks unmigrated workloads. The problem lies in shared coupling, not just rotating a credential string.

### 4.2. Difficult selective revocation during incidents

If credentials leak in `report-reader`, disabling the shared principal can halt payments and recovery too. If the principal is kept active to avoid outage, there must be a way to block the compromised credential or access source; one cannot simply hope a new credential replaces all old copies.

Per-workload credentials can enable more selective revocation if supported by the platform, yet one must distinguish:

- Does revoking one credential block tokens or sessions already issued from that credential?
- Do two credentials under the same principal still receive identical resource permissions, or are other constraints enforced?
- Can the compromised party still request new credentials?

### 4.3. Account lifecycle mismatches application lifecycles

When one of three applications is retired, the shared account must remain alive for the other two. Permissions added for the old application are easily forgotten. If later nobody knows which permission serves which application, reviews struggle to decide on permission reductions.

Assigning a clear owner helps coordinate, yet an owner does not automatically eliminate these dependencies. Records must still document every consumer and the justification for each permission.

## 5. Choosing Appropriate Identity Boundaries

A useful starting point is a service account serving one clear purpose in one environment with one defined permission scope. Adjust from there based on risk, platform capabilities, and governance requirements.

| Criterion | Sign that identities should be separated |
| --- | --- |
| Business purpose | One party only reads reports while another modifies transactions |
| Environment | Development or staging uses an identity with production permissions |
| Code trust level | Less-controlled scripts share permissions with sensitive services |
| Owner and change cadence | Two teams deploy, review, and handle incidents independently |
| Lifecycle | A short-term project task shares an account with a long-lived system |
| Data or tenant isolation | Parties need isolated permissions and must prove no cross-access |
| Investigation needs | Activity must be attributed per workload where shared principal logs are insufficient |

There is no need to create a new service account for every HTTP request merely to increase identity counts. Account count is not a measure of isolation. What must be proven is that each party receives only needed permissions, credentials are not carelessly scattered, and lifecycles remain manageable.

Separating service accounts while allowing every workload to impersonate all new accounts can preserve the exact same privilege escalation paths. Both resource permissions and permissions to use, create credentials for, or modify policies of each service account must be controlled.

## 6. Ways to Reduce Credential Sharing

### 6.1. Workload-bound identities

Where supported by the platform, workloads can obtain short-lived credentials based on runtime identity or environment proof. This reduces copying long-lived secrets across applications.

Issuance conditions must accurately distinguish workloads and environments. If any application can claim a privileged account's identity, removing secret files does not create the required permission boundary.

### 6.2. Dedicated accounts and separate credential management

If application-managed credentials must be used, separate them by appropriate purpose, store them in a controlled system, and let only the exact workload read its own credential. Do not place credentials in source code, shared documents, or team chat channels.

Separate credentials under the same principal can reduce copying a single secret across places, yet do not automatically separate the principal's permissions. If two applications have distinct permission needs, usually either the identity model or receiver-enforced scoping restrictions must change.

### 6.3. Human access through controlled flows

Engineers troubleshooting incidents should start with an authenticated personal identity and an approved access mechanism. If acting under a service account is needed, that permission must be scoped, time-bound, and backed by risk-appropriate evidence.

Do not hand the same service key to every team member simply because it is "the team's account." When someone leaves the team, revoking vault access does not erase copies of the key they may have saved.

### 6.4. Brokers or intermediary services

A broker can authenticate each caller, verify operation permissions, and expose a narrow interface to a backend system. This helps when the target system limits account count or authentication protocols.

However, the broker becomes a critical security boundary. Broker admin permissions must be controlled, callers authenticated, methods and resources restricted, backend credentials protected, and evidence preserved linking initial requests to target actions.

If a broker simply returns the same privileged bearer token to every caller, callers can still exercise shared permissions within that token's scope. If a broker forwards arbitrary URLs or operations without validation, it can become a broad permission proxy for callers.

## 7. When a Legacy System Forces a Single Shared Account

A legacy product or service provider may support only one integration account. When immediate replacement is impossible, document this as a technical limitation and manage it as a time-bound exception.

The exception record should specify consumers, owner, purpose, permissions, why separation is not yet feasible, blast radius, and a remediation plan. Any new application seeking to use the shared account must be reviewed; do not treat that account as the default integration route for every project.

Compensating controls may include:

- Reducing the shared account's permissions to the approved minimum set.
- Restricting which workloads can connect to the target system using appropriate network and identity controls.
- Routing access through a control point that authenticates callers and restricts operations.
- Centralizing credential management, limiting where copies can be read or exported.
- Logging links between each caller's activity and backend requests.
- Scheduling reviews and preparing migration off the account once the product supports better options.

Each control solves only part of the problem. Network restrictions do not isolate permissions between two workloads both allowed to connect. A vault reduces credential-storage risk, yet if both applications can read the same privileged secret, shared-permission risk persists.

## 8. Migrating from a Shared Account to Dedicated Accounts

Migration must be based on real dependencies, not just creating new accounts and renaming configs.

### Step 1: Inventory consumers

List applications, scripts, pipelines, periodic jobs, and manual operations that may use the shared account. Reconcile inventories, configs, and logs within authorized administrative scope. Pay attention to month-end, seasonal, and disaster-recovery jobs.

Record how each consumer receives credentials, which resources it accesses, and who is accountable. Do not copy secrets into the inventory sheet.

### Step 2: Design purpose-to-identity mapping

For instance, `svc-automation-shared` can be replaced with the following identities:

| Workload | Target identity | Intended permissions |
| --- | --- | --- |
| `report-reader` production | `svc-report-reader-prod` | Read designated reporting views |
| `payment-scheduler` production | `svc-payment-scheduler-prod` | Create orders via approved payment interface |
| `backup-restorer` for recovery | `svc-backup-restorer-recovery` | Access backup sets and restore operations under defined conditions |

This is an illustrative model. Actual permissions must be expressed at the resource and action level enforceable by the platform. Do not blindly copy all permissions of the old account onto all three new accounts.

### Step 3: Establish credential issuance paths and usage permissions

Each workload must only receive or use its corresponding target identity. Review deployment pipelines, credential-store access, impersonation permissions, and binding-modification rights so one workload cannot switch to another's identity.

Keep protected resource identifiers constant when verifying permissions. Merely renaming an environment variable while the app still loads the shared secret from elsewhere will not complete migration.

### Step 4: Migrate workloads one by one and test both ways

Execute a small-scope cutover before expanding. Verify legitimate tasks still run and out-of-scope operations are denied. For example, `report-reader` must read needed views yet must not create payment orders with its credentials.

Check audit logs to confirm the new identity is used at the target system, not only in config files. Monitor unmigrated workloads to avoid mistakenly assuming the old account has no remaining dependencies.

### Step 5: Narrow and then retire the old account

Once a permission group is no longer needed by any consumer still on the shared account, review revoking it. After all dependencies migrate or end, disable credential issuance and handle remaining credentials, permissions, tokens, or sessions per system mechanics.

Do not treat deleting a secret from one deployment file as proof all copies disappeared. Do not assume disabling an account always invalidates already-issued tokens immediately.

### Step 6: Close migration with evidence

Confirm target identities have owners, properly scoped permissions, working logs, and that the old account was handled per plan. Document any remaining exceptions along with accountable parties and resolution deadlines.

Rollback plans must be defined beforehand. If a temporary fallback to the old account is needed during a deployment incident, know which permissions remain, the allowed duration, and how to terminate the temporary path. Never retain a privileged shared account indefinitely under the name of fallback.

## 9. Common Design Pitfalls

| Practice | Why it fails to solve the problem | Better approach |
| --- | --- | --- |
| Renaming a shared account after the main app | Other workloads still use the same principal | Inventory and replace actual identity-issuance paths |
| Creating multiple keys on the same account and calling it separation | Keys may still inherit identical principal permissions | Separate principals or enforce receiver-side scoping restrictions |
| Creating separate accounts while letting all pipelines impersonate all | A pipeline can still use another workload's permissions | Restrict usage paths per individual identity |
| Storing a shared secret in a vault and assuming isolation | Parties reading the secret still share the credential | Reduce recipients; separate identities and permissions by need |
| Relying on an application name header for authorization | Callers can spoof or alter the header | Tie permissions to verified identities or attributes |
| Verifying only successful jobs after migration | May have copied excessive permissions | Test both allowed access and expected denials |
| Deleting the account after a few days with no logs | May miss long intervals or logging gaps | Check dependencies and evidence completeness |

## 10. Self-Check Questions

**Must every service account used by multiple processes be split immediately?**

No. Replicas of the same workload can share a logical identity if permission models and audit requirements fit. Avoid lumping parties with different purposes, environments, or trust boundaries together without proper controls.

**If each app has its own credential under the same principal, is least privilege achieved?**

Not conclusively. Separate credentials can aid management or selective revocation, yet resource permissions may remain a shared union. Effective permissions for each access path and enforced conditions must be inspected.

**Why does a shared account make an incident in a low-privilege app more severe?**

Because if that app obtains credentials representing a principal with accumulated permissions, an attacker controlling it can use permissions meant for other workloads. Blast radius is no longer limited to the function that app normally performs.

**Can application logs completely compensate for sharing an identity?**

Logs assist investigation, yet do not enforce permissions and are not trustworthy if a caller can spoof identifying data. Evidence tied to authentication, protected logs, and real access controls is required.

**What indicates account separation succeeded?**

Each workload uses its exact target identity, receives only required permissions, cannot arbitrarily assume other identities, and has clear ownership and lifecycle. Valid tasks operate, out-of-scope access is denied, and legacy shared-account paths have been retired with evidence.
