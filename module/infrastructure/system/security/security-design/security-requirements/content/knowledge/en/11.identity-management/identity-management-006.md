# Service account

## 1. What is a service account?

A **service account** is an account or principal representing software when that software needs to interact with a protected resource. The entity using the account may be a backend application, scheduled job, integration process, deployment pipeline, or infrastructure component. It is a form of **non-human identity**: the system needs to know which program is calling, rather than merely which human user is signed in.

For example, the `daily-sales-report` job needs to read sales data and write outputs to a reporting store. If the job uses a developer's personal account, access may break when that person leaves; if it shares an admin account with other applications, a vulnerability in the reporting job could expose the entire system. Service accounts separate the job's responsibilities and permissions from personal accounts as well as from unrelated workloads.

In security requirements design, the question does not stop at "has a service account been created?". Determine:

- Which workload, in which environment, does the account represent, and who is accountable for it?
- What evidence allows the workload to use that identity?
- What may it do, on which resources, and under which conditions?
- How far can an attacker go if they compromise the workload or obtain its credentials?
- When revocation is needed, how long until actual access stops and how is it proven?

The goal of this lesson is to turn these questions into concrete, measurable requirements with acceptance criteria.

### 1.1. Distinguishing components often lumped together as "account"

| Component | Meaning | Example |
|---|---|---|
| Workload | The software actually running | Revenue report aggregation job |
| Service account/principal | The identity the system recognizes | `sales-report-prod` with a stable ID |
| Credential | Evidence proving the right to use the identity | Private key, password, certificate, or runtime assertion |
| Access token | Access evidence issued for a specific duration and scope | Token targeting the reporting API |
| Permission/policy | Rules deciding what the identity may do | Read-only access to aggregated revenue dataset |
| Owner | Person or team accountable for business and operations | Data Reporting team |

A credential is not the whole identity. Replacing a credential does not necessarily change the principal; deleting a key does not automatically invalidate all tokens issued from that key. Likewise, a workload having its own service account does not mean its permissions are appropriate.

Names vary across platforms: service principal, application identity, managed identity, workload identity, or technical account. What must be verified is the actual mechanism: which identity is authenticated, who manages credentials, and which resource enforces authorization.

### 1.2. Service accounts vs. human user accounts

Humans can perform interactive authentication, confirm via a device, or undergo account recovery. Workloads typically must run automatically, even with no human present. Thus, user password and MFA requirements cannot simply be copied onto service accounts as adequate protection.

For workloads, control the execution environment, credential issuer, trust constraints, token acquisition privileges, and revocation capability. Humans administering service accounts must still authenticate and be authorized using appropriate personal accounts. Do not share service account credentials to mask manual administration.

## 2. Choosing identity boundaries aligned with risk boundaries

### 2.1. One identity for one manageable responsibility

Typically, separate identities by **logical workload, environment, and privilege boundary**. For example:

```text
sales-report-dev        -> test data, dev reporting store
sales-report-prod       -> aggregated production data, prod reporting store
invoice-export-prod     -> separate invoice dataset and target endpoint
deployment-prod         -> production application deployment within approved scope
```

Horizontal replicas of the same workload may share a principal when they share the same responsibility and trust scope. If per-run or per-instance traceability is needed, add execution ID, instance ID, and session metadata. Creating a permanent account for every short-lived container is not strictly necessary.

Conversely, two workloads with different permissions, owners, or trust levels should not share an identity just because the same team wrote the code. A test pipeline must never inherit the production identity of a release pipeline.

Overly broad identity boundaries increase blast radius upon compromise. Overly granular boundaries without automated management can spawn thousands of ownerless, unused, hard-to-revoke accounts. Requirements should express separation principles and how inventory is maintained, rather than merely dictating account counts.

### 2.2. Three privilege types to examine separately

A design listing only data read/write permissions often misses identity control permissions.

| Privilege type | Question to answer | Risk if overly broad |
|---|---|---|
| Resource privileges | What can the account read, write, delete, or execute? | Data exposure, destruction, or business tampering |
| Identity usage privileges | Who may fetch tokens, impersonate, or attach the identity to a workload? | Someone with deploy rights borrows production privileges |
| Identity admin privileges | Who may create keys, change trust policies, or add roles? | Self-issuing credentials and persistent escalation |

For instance, a developer lacking customer-data read access may still be permitted to attach any service account to a machine they control. If they attach an account with customer-read permissions, machine management becomes a bypass path to data. Hence authorization requirements must cover **attach**, **impersonate**, **issue credential**, and **modify policy**, not just business APIs.

## 3. Threat model for service accounts

The scenarios below connect risks to design requirements. Not every system shares the same impact level; each project must select fitting scope and thresholds.

| Scenario | Condition leading to incident | Requirements to consider |
|---|---|---|
| Credential leaked into source code or logs | Static secrets copied and stored long-term | Secure provisioning, restrict credential export, log controls, and revocation |
| Workload compromised | RCE, malicious dependency, or overly broad shell access | Least privilege, network restrictions, short-lived tokens, and workload isolation |
| Another workload steals tokens | Overly permissive credential or metadata endpoint access | Bind identity to runtime environment and block cross-workload access |
| Untrusted pipeline gets prod privileges | Trust policy accepts overly broad subjects | Validate issuer, audience, subject, and trusted issuance context |
| Account stays active after app retired | No owner or missing offboarding workflow | Inventory, orphaned account detection, and lifecycle revocation |
| Account disabled yet requests succeed | Old tokens still valid or caches stale | Define actual blocking time at privilege enforcement points |
| Unable to trace source of changes | Multiple workloads or humans share one account | Separate identities and audit usage origin |

Short-lived tokens reduce the usable window of a stolen token. However, if an attacker still controls the workload and the workload remains entitled to request fresh tokens, they can continue access. Response must block both new token issuance and usage of existing tokens per system requirements.

## 4. Specifying ownership and inventory requirements

Every service account needs a management record sufficient to answer who is accountable, why it exists, and how to stop it safely.

A sample inventory record may contain:

```yaml
# Illustrative governance data sample, not configuration for a specific IAM product.
principalId: svc-7b43
displayName: sales-report-prod
principalType: service-account
workload: daily-sales-report
environment: production
businessPurpose: Generate daily aggregated revenue reports
ownerTeam: data-reporting
technicalContact: reporting-oncall
approvalRef: ACCESS-1842
credentialMode: federated-workload-identity
allowedResources:
  - sales-aggregate-view
  - report-output-prefix
reviewDueDate: 2027-02-01
lifecycleState: active
```

Stable IDs link permissions and audits; display names serve humans and may change. Never rely on display names as sole proof of identity, since names can change or be reused.

Good requirements specify mandatory fields, authoritative storage, and missing-data checks. For example:

> Every production service account must have workload, environment, owner team, and approval reference in the inventory before receiving permissions. Provisioning workflows reject requests missing any mandatory field.

The owner should be a team with ongoing maintenance accountability and a clear support contact. When a team disbands or transfers a workload, someone must assume ownership before retaining permissions. Owners do not automatically hold authority to self-approve every privilege the workload requests.

An account inactive for a period is not always unused: it could be a quarter-end job or a recovery mechanism. Inactivity signals must be cross-checked against schedules, purpose, and owner. If kept, record justification and next review date; if revoked, verify known dependencies.

## 5. Authentication requirements: prefer workload-bound credentials

### 5.1. Reduce static secrets when suitable mechanisms exist

Where supported by the platform, a workload can prove identity using runtime-provided mechanisms and receive time-bound tokens. The application needs no long-lived key inside source code or deployment images.

```mermaid
sequenceDiagram
    participant W as Approved workload
    participant I as Identity/token issuer
    participant R as Protected resource
    W->>I: Identity proof and token request
    I->>I: Verify trust policy and identity usage rights
    I-->>W: Token with audience, scope, and expiration
    W->>R: Request with token
    R->>R: Validate token and check resource permissions
    R-->>W: Result or denial
```

This model reduces static secret sprawl, though it does not eliminate trust governance. Specify which workloads may obtain the identity, which component issues tokens, and which resource validates them. "No password in config" does not prove other workloads cannot borrow the identity.

Requirements commonly needing clarification:

- Only registered environments and workloads may obtain tokens for the corresponding account.
- Federated assertions must be validated, including issuer, audience, and claims needed for trust decisions.
- Subject mapping rules must be narrow enough to distinguish approved workloads or pipelines from unapproved ones.
- Tokens must carry an audience matching the target resource; tokens for service A must not be accepted by service B merely because they share an issuer.
- Token issuance, impersonation, and trust policy modification privileges are granted separately and audited.

For pipelines, verify the trustworthiness of repository, branch, environment, or event type attributes used by policies. A caller-declared branch name does not carry the same trust as a claim verified by a trusted issuer. Pipelines processing untrusted changes require separate assessment before receiving production privileges.

### 5.2. When static secrets are unavoidable

A legacy system may support only username/password or long-lived API keys. In that case, specify residual risks and management controls:

1. Credentials are generated via a controlled workflow and stored in an appropriate secret management system.
2. Only approved workloads and operational components have read access to credentials; secret store admin privileges are also controlled.
3. Credentials must not enter repositories, images, error messages, URLs, or logs. Runtime injection must consider exposure via process arguments, environment variables, files, dumps, and diagnostic tools.
4. Establish periodic rotation per risk policy and immediate rotation upon suspected compromise; the process must prove old credentials stop working across relevant components.
5. Maintain a way to restore operations after rotation without preserving old credentials indefinitely.

Putting secrets into a vault does not answer the initial question: how does the workload authenticate to the vault? Vault access credentials also require controlled provisioning, permission scoping, and revocation. If an app uses a fixed "master secret" to fetch all others, the single point of concentrated risk remains.

## 6. Authorization requirements: from role names to effective permissions

### 6.1. Describe by action, resource, and conditions

Saying "service accounts only have necessary permissions" points the right direction but is insufficient for acceptance. Describe permissions across three parts:

```text
Principal: sales-report-prod
Action: read aggregated sales data
Resource: sales-aggregate-view in production
Conditions: only from the approved reporting workload

Principal: sales-report-prod
Action: create report objects
Resource: prefix /daily-sales/ in production output store
Conditions: per defined retention policy
```

Then explicitly state denied operations: reading raw customer tables, modifying transactions, deleting reports, or editing IAM policies. If the platform's permission model cannot express the exact scope, document the limitation and choose another measure, such as an intermediate view or API with a narrower contract.

Least privilege means **effective permissions**, not just directly assigned roles. Account for groups, inherited roles, resource policies, impersonation paths, and self-configuration rights. An account lacking direct data-admin privileges can still become admin if permitted to attach a stronger role to itself.

### 6.2. Separate operational privileges from business privileges

A report-processing workload normally needs no permission to create service accounts, mint keys, or grant itself roles. Control-plane operations belong in separate administrative workflows with approvals and change provenance.

Deployment rights also need boundaries. If someone authorized to edit production code can run arbitrary code under the app's identity, they can effectively execute whatever actions that identity permits. Design must consider this in separation of duties, release controls, and operator privilege reviews.

Do not use a high-privilege account to "get it running first and tighten later" without an expiration and revocation owner. Exceptions require justification, scope, owner, expiration time, and confirmation that excess rights were removed.

### 6.3. When applications act on behalf of users

A backend API may access a data store via a service account while serving requests from many users. Successful backend authentication does not prove the current user may view every record the backend can read.

Requirements must specify the model:

- For system-owned background jobs, the service account is the direct business principal within approved scope.
- For user-delegated operations, the application must also verify user permissions and matching tenant/resource scope before accessing or returning data.
- If delegation/impersonation mechanisms exist, preserve the initiating principal and delegation chain needed for authorization and auditing.

Never trust an arbitrary header like `X-User-Id` merely because a request is internal. The source of user context must be authenticated and protected against callers spoofing another user.

## 7. Lifecycle, rotation, and revocation

### 7.1. Lifecycle needs checkpoints

```text
Request -> Approval -> Provision identity/permissions -> Usage and monitoring
        -> Review or change -> Revocation -> Verification and record closure
```

When a workload changes function, review the account instead of merely adding new permissions. When a workload retires, handle the account, credentials, federation links, impersonation rights, resource permissions, and runtime configs still referencing the identity.

Deleting the inventory record before completing revocation erases tracking trails without guaranteeing access has stopped. Governance records and audits must follow system retention policies to explain actions that occurred before account closure.

### 7.2. Routine rotation vs. credential compromise response

In routine rotation, a bounded overlap window between new and old credentials may be needed to avoid downtime. Illustrative sequence:

1. Create new credentials via controlled admin privileges.
2. Deliver new credentials to the right workload and verify access within the right scope.
3. Migrate running instances and scheduled jobs still using old credentials.
4. Disable old credentials before the defined overlap deadline.
5. Verify old credentials are rejected, new ones work, and no old copies remain in use.

If compromise of old credentials is suspected, keeping them accepted during an overlap window may be inappropriate. Incident response must pick isolation, revocation, and recovery ordering per approved impact level. Operational rollbacks must never automatically re-enable suspected compromised credentials.

Private keys, certificates, passwords, and access tokens have distinct lifecycles. Rotating a source signing key does not invalidate all previously issued tokens. Verify each layer rather than broadly noting "account rotated."

### 7.3. Define revocation where requests are accepted

A revocation requirement must answer at least three questions:

1. After disabling an account, when can it no longer obtain new credentials or tokens?
2. How long do existing tokens, active connections, and cached permissions remain usable?
3. What mechanism ensures target resources begin rejecting requests within the required timeframe?

Self-contained tokens verified offline may stay accepted until expiration unless resources have a matching early-revocation mechanism. Closing the account at the issuer does not guarantee blocking requests using that token. If business requirements demand blocking faster than token lifetimes, architecture needs extra enforcement such as status lookups, permission updates at resources, or access-path isolation. The concrete solution must fit the system being built.

Measurable requirement example:

> During incident response for the production reporting workload, from the moment the control plane records a successful disable request, every new read request using that identity must be denied at the data API within at most 5 minutes, including tokens issued prior to disablement.

The 5-minute figure here is an **illustrative target**, not a universal default. If architecture guarantees at most 30 minutes, revise the architecture or the risk decision; never write an unprovable target.

"New requests" must also be defined for long-lived connections, streams, and started tasks. Blocking future access cannot recall already-downloaded data. For running jobs, requirements may add job cancellation, connection closure, or compute isolation.

## 8. Auditing and anomaly detection

Audits should tie resource actions back to the identity, workload, and the person or process that modified relevant configuration.

Key events include account provisioning, owner changes, permission additions/removals, trust policy edits, credential issuance or revocation, impersonation, and sensitive resource access. Not every resource logs all operations identically; requirements must define log sources and required coverage.

Example access event:

```json
{
  "eventType": "resource.access",
  "eventTime": "2027-01-10T01:30:00Z",
  "principalId": "svc-7b43",
  "workloadId": "daily-sales-report",
  "environment": "production",
  "executionId": "run-d91f",
  "action": "sales.aggregate.read",
  "resourceId": "sales-aggregate-view",
  "decision": "ALLOW",
  "correlationId": "req-c842"
}
```

If an initiator or delegation chain exists, record matching authenticated context. Never log raw tokens, passwords, private keys, or sensitive payloads just to "have enough logs." Credential reference IDs, timestamps, and issuers are far more useful than storing actual credentials.

Conditions suitable for detection requirements:

- Production identity used from an execution source outside allowed scope.
- New credentials or trust policy changes occurring outside approved workflows.
- Closed accounts or accounts without valid workloads still generating requests.
- Denied access attempts to resources the workload never needed to use.
- Effective permissions increasing beyond the approved baseline.

Every alert needs a recipient, accountable owner, and appropriate response SLA. A dashboard without an intake process does not constitute a complete detection requirement. Meanwhile, forensic logs must be protected from edit/deletion by the very monitored account.

## 9. Example: turning risks into requirements and acceptance criteria

Suppose `daily-sales-report` runs in production, reads aggregated revenue data, and creates reports. It needs no customer personal data, does not edit transactions, and does not administer IAM. Thresholds below only illustrate how to specify; real projects must lock values against actual requirements.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| SA-01 | Production identities have workload, environment, owner team, and approval ref before receiving permissions | Provisioning requests missing any field are denied; valid records carry complete data |
| SA-02 | Dev workloads must not use production identities | From dev environment, attempting to obtain prod tokens or impersonate prod is denied |
| SA-03 | Only the approved reporting workload may use `sales-report-prod` | Right workload receives token; other workloads on same platform receive no token for this identity |
| SA-04 | Identity reads only aggregated revenue view and creates files under defined output prefix | Verify allow on the two actions; deny reading customer tables, editing transactions, writing outside prefix, and editing IAM |
| SA-05 | Tokens intended for the reporting API are rejected at the admin API | Sending a token with wrong audience to admin API is denied before business execution |
| SA-06 | After successful disable request intake, data API blocks all new reads by that identity within at most 5 minutes | Use pre-issued tokens and request new ones; measure until all enforcement points in scope deny |
| SA-07 | All permission or trust policy changes trace to the actor/component and approval ref | Sample event carries actor, target, timestamp, result, and ref; managed account cannot delete evidence |
| SA-08 | Each report run traces reads/writes via principal ID and execution ID | Cross-check one run against API and report store audits using corresponding IDs |
| SA-09 | Active accounts are reviewed at least every 90 days | Inventory shows owner confirmation, kept/revoked permissions, and timestamps; overdue records flagged |

For federated workloads, SA-03 criteria must cover real trust attributes: wrong issuer, wrong audience, out-of-scope subject, expired assertion, and untrusted issuer source. Testing only a wrongly named workload does not verify the full trust policy.

For SA-04, test indirect privileges too. For example, the account must not edit a policy to subsequently access customer tables. If final permissions depend on multiple layers, acceptance evidence must reflect effective combined permissions at test time.

### 9.1. Revocation acceptance scenario

```gherkin
Feature: Revoking the reporting service account

  Scenario: Issued tokens do not exceed required revocation window
    Given the production workload holds an unexpired token prior to account disablement
    And that token can read the revenue view under granted permissions
    When the controller records successful account disablement at time T0
    Then new token issuance for the account must be blocked within the specified time
    And within at most 5 minutes from T0, all new read requests must be denied
    And tests reuse old tokens across enforcement points in scope
    And audits correlate the disable operation with denial decisions
```

When measuring, record where `T0` comes from, which enforcement points were tested, clock skew, and cache/connection state. Testing once on a single node does not prove the entire system meets the upper limit. These are criteria for future design and acceptance; authoring the lesson does not replace testing on the real system.

### 9.2. Non-disruptive routine rotation acceptance scenario

Where static secrets are required, specify:

> During routine rotation, the workload must switch to new credentials within the approved overlap window; once the window closes, all authentication attempts using old credentials are denied. Evidence must cover running instances and scheduled jobs in scope, alongside confirmation of operations under new credentials.

If availability targets also exist, separately define acceptable error rates or downtime. "Zero disruption" should not be inferred merely because one instance managed to use the new credential.

## 10. Common specification errors

### "One account per application is enough"

One application may contain payment processing, reporting, and infrastructure deployment workloads with different privilege boundaries. Separate by actual responsibility and risk, while separating environments appropriately. Creating distinct account names that share credentials or broad admin rights still fails isolation goals.

### "With managed identity, no need to worry about credentials"

Credentials may be platform-managed, yet a compromised workload can still use the identity within its granted scope. Protect the runtime, token acquisition paths, and identity-attachment rights. Specifically evaluate metadata/credential endpoints when designing against SSRF and cross-workload access.

### "Credentials are in a vault so any app may read them"

A vault protects only within its access policy. Overly broad secret read rights erase identity boundaries. Grant permissions per exact secret and workload, and audit both secret access and store administration rights.

### "Disable account means immediately blocking every request"

This depends on tokens, sessions, caches, and enforcement points. Requirements need explicit measurement markers and time bounds covering existing credentials/tokens. Simply seeing `disabled` in an admin screen is insufficient.

### "Having a principal ID in logs traces everything"

If multiple workloads or humans share a principal, that ID identifies only the group of activities. Separate identities appropriately and preserve initiator origin, execution ID, or delegation context where needed. Audit data must originate from trusted sources, not solely caller-declared inputs.

### "Delete inactive accounts immediately"

A quarterly job may not appear in a short observation window. Cross-check owners and usage history against declared purpose, then perform controlled revocation. Conversely, "might still be used" is insufficient to keep an account indefinitely without an owner and review schedule.

## 11. Self-check questions

1. Why can a workload-dedicated account still become a privilege escalation path if attach or impersonate permissions are overly broad?
2. In the design under review, how do principal, credential, and access token lifecycles differ?
3. If a token remains unexpired after an account is disabled, what mechanism does the target resource rely on to meet revocation goals?
4. When a backend uses a service account to read data on a user's behalf, where are user permissions and tenant scope checked?
5. Can least privilege be proven by looking solely at directly assigned roles?
6. For a pipeline permitted to federate a production identity, which attributes are verified by the issuer and which are caller-controlled?
7. If an owner leaves or a workload stops running, who assumes accountability and what process ensures credentials, permissions, and trust mappings are completely cleaned up?

A verifiable service account specification must connect **workload → identity → authentication evidence → effective permissions → resources → audit and revocation**. Every link needs an owner and evidence matching the risk the workload introduces.
