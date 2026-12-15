# Ignoring service accounts

## 1. Anti-pattern: managing human logins while forgetting identities running systems

A Privileged Access Management (PAM) program may tightly govern administrator accounts while letting applications, agents, and scheduled jobs exercise broad uninventoried rights. This is the **ignoring service accounts** anti-pattern: treating service accounts as application operational details lying outside privileged access governance.

A service account is an identity used by a service, process, or automated job to access resources. Depending on the system, it may be an OS account, database user, application identity, cloud account, or workload principal. Platforms do not all call these objects by the same name.

A service account is not necessarily privileged. However, it requires assessment if it can read sensitive data, write critical configs, modify permissions, manage credentials, deploy code, or affect vital infrastructure. PAM scope should rest on **actual capabilities and paths to sensitive privileges**, not merely an "admin" label.

For instance, a company onboards all human admins to a vault and records SSH sessions. Meanwhile, a reconciliation app uses a database account holding full schema-management rights, an unrotated multi-year password, shared across both production and staging. Reporting "100% of admin accounts managed by PAM" stays true under the old denominator yet completely misses this access path.

Key lesson: privileged access governance must cover both human and machine identities. Controls must match how each identity type operates.

## 2. Distinguishing identity, credential, workload, and privilege

Ignoring service accounts often starts by equating an account with a password string. Full governance requires separating these components:

| Component | Question to answer | Example |
|---|---|---|
| Identity | Which subject does the system recognize? | Principal of production reconciliation service |
| Workload | Which process or task uses the identity? | Nightly reconciliation job |
| Credential | How does the workload prove its identity? | Password, private key, certificate, or token |
| Privileges | Post-auth, what may the subject do? | Read transactions and write reconciliation results |
| Trust relationship | Which subjects may obtain or use the identity? | A workload in the right environment issued tokens |
| Owner | Who is accountable for purpose and lifecycle? | Payments service operations team |

Components interrelate yet do not substitute for each other:

- Putting a password in a vault does not narrow the account's rights.
- Rotating a password does not fix multiple apps sharing one identity.
- Using short-lived tokens does not guarantee requesting workloads come from valid origins.
- Naming an owner does not prove that owner verified dependencies or reviewed rights.
- Having vault access logs does not prove target resource operations were logged.

Credentials can also confer indirect access. A read-only account accessing a config store may retrieve secrets belonging to stronger accounts. Inspect secret access, pipeline edit rights, and trust-relationship changes rather than listing direct roles alone.

## 3. Why are service accounts easily missed?

### 3.1. Human-biased inventory criteria

Inventories often pull from employee directories, admin groups, or accounts permitted interactive login. Background identities do not appear in those sources or get filtered out as "no human user."

Lacking human login sessions does not remove the ability to read data, alter systems, or use credentials. It only changes how authentication and accountability must work.

### 3.2. Fear of outages leads to indefinite exemptions

A legacy application may rely on a password embedded in configuration. Operations does not know every usage site, so they hesitate to rotate passwords or trim permissions. Initial exemptions to keep services running gradually become the default state.

Maintaining availability is a practical requirement. The mistake is failing to turn ignorance of dependencies into a tracked remediation task with an owner, scope, and deadline.

### 3.3. Deployment-time privileges are never dialed back

During installation, an app may need to create tables, modify schemas, or register components. Post-deployment, the same account continues running routine tasks with all initial privileges intact.

Consequently, a process needing only to read and write business data retains power to administer schemas or alter system policies.

### 3.4. Fragmented responsibility

App teams manage configs; platform teams manage accounts; security manages the vault; data teams grant database rights. Each group holds part of the picture, yet nobody owns the end-to-end view.

When trouble hits, everyone knows the account exists, yet nobody knows who has authority to disable it, test rotations, or verify consumer cutovers.

### 3.5. Naming creates a false sense of security

Names like `svc-report`, `backup-agent`, or `readonly-bot` describe naming intent. They are not proof that effective rights are read-only, that only one consumer uses the account, or that credentials are properly protected.

## 4. Consequence: persistent privilege with weak accountability

Suppose a reporting export service shares an account with a backup system:

```text
Reporting service ─┐
                   ├── svc_shared ── reads customer data
Backup agent      ─┘              └─ manages backup vault
```

If the credential leaks from the reporting service's config, blast radius is no longer confined to reporting. Anyone holding the credential may reach the backup vault depending on actual permissions, access conditions, and other safeguards.

Sharing also degrades investigations. A log saying "svc_shared executed operation" does not indicate which application, deployment instance, or specific process initiated it.

Typical consequences include:

| Missing control | Potential consequence |
|---|---|
| No active owner | Accounts linger after services are retired |
| Identity shared across workloads | Hard to split privileges and pinpoint action sources |
| Long-lived credentials, multiple copies | Hard to find everywhere needing revocation after exposure |
| Deployment rights kept for runtime | Runtime bugs can impact beyond business needs |
| Production and test share credentials | Incidents in less-controlled environments can hit production |
| Untested rotation | Missing dependencies surface only during forced emergency changes |
| Logging solely at the vault | Misses direct actions at databases, OS hosts, or target services |
| Exceptions lacking review dates | Control gaps persist without reassessment |

Do not assume a leaked credential automatically yields every consequence above. Impact depends on permissions, networks, trust relationships, and credential usability. Those exact factors must be inventoried to size risk.

## 5. Identifying service accounts across multiple sources

A single account directory is usually insufficient. Cross-reference configurations and usage evidence across authorized inventory scope.

Helpful sources may include:

- OS service definitions, scheduled tasks, and operational agents.
- Database principals and grants.
- Workload identities, app roles, and platform trust policies.
- Secret references in deployment configs, pipelines, and config management tools.
- Vault secret metadata and credential issuance logs.
- Authentication logs, resource access logs, and permission change history.
- Application catalogs alongside business and operational owners.

The goal is finding **identities and usage relationships**, never harvesting secret values into reports. Inventories should record safe references like secret object paths or credential IDs—never copying passwords, private keys, or tokens.

### 5.1. Separate "configured" from "observed"

Two evidence types serve different roles:

- Configuration shows a workload intends to use an identity.
- Logs show specific activity occurred during the observation window.
- Owners explain purpose and confirm expected usage.
- Controlled testing verifies infrequently triggered code paths.

Seeing zero logins over a week does not prove an account is unused if a job runs only at month-end. Conversely, missing an account in main configs does not mean auxiliary jobs or deployment overrides do not use it.

### 5.2. Minimum inventory fields

| Field | What to record |
|---|---|
| Identity ID | Stable identifier in the identity management system |
| Identity type | OS, database, application, workload, or equivalent type |
| Workload and environment | Which service uses it, production or non-production |
| Owner and backup contact | Accountable team, not just a single person's name |
| Purpose | Business function or system operation required |
| Resources and privileges | Accessible targets, direct rights, and related grant mappings |
| Auth mechanism | Static secret, certificate, short-lived token, or other method |
| Credential reference | Management reference; never store secret values |
| Consumers and dependencies | Related processes, jobs, connectors, caches, or deployments |
| Usage evidence | Log source, observation window, confirmed runs |
| Lifecycle controls | Provisioning, rotation, revocation, and review processes |
| Exceptions | Reason, scope, approving owner, review date, remediation plan |

When a field is unknown, clearly record "unverified" alongside follow-up actions. Guessing an owner or last-used date makes reports look full while hurting incident response.

## 6. Mapping dependencies before making changes

A service account password may be used by more components than expected: scheduled jobs, stale deployments, connection pools, standby agents, or recovery systems.

Mapping must answer four relationships:

```mermaid
flowchart LR
    O[Owner team] -->|accountable for| W[Workload]
    W -->|uses| I[Service identity]
    I -->|granted rights on| R[Resources]
    C[Credential or token issuer] -->|authenticates| I
    W -->|fetches or receives| C
```

For each path, know how to update and confirm cutover. For example:

| Consumer | How credential is received | What to check when changing |
|---|---|---|
| Continuously running app | Loaded at startup | Supports hot reload or requires redeploy? |
| Month-end job | Read at job start | Can execution path be tested before month-end? |
| Connection pool | Opens connections with loaded credential | How do fresh connections vs. open ones react? |
| Standby agent | Separate config at DR site | Easily missed when updating primary site? |
| Deployment pipeline | Fetches secrets via runner identity | Which runners may fetch and do logs mask secrets? |

Do not merely check "app still returns HTTP 200." Old connections may stay healthy while every new connection fails. Testing must exercise behaviors actually affected by credential changes.

If dependencies remain insufficiently clear, do not bulk-revoke just to raise completion percentages. Narrow change scope, add observation and testing, and track unverified parts.

## 7. Prioritizing remediation by privilege and impact

Not all service accounts warrant identical controls or priority order. An account writing low-sensitivity aggregate stats differs from one managing backups, secret stores, or identity infrastructure.

Consider these factors jointly:

1. **Impact:** which data and functions suffer if the identity is misused?
2. **Privilege scope:** one resource, one environment, or multiple systems?
3. **Credential reachability:** are there many copies, config embeds, or shared workloads?
4. **Trust relationships:** who can request tokens, assume roles, or modify workloads using it?
5. **Detectability:** can action sources and anomalous behaviors be spotted?
6. **Revocability:** are all consumers known and cutover workflows tested?
7. **Inventory certainty:** has an owner confirmed purpose and full operational cycles?

A high-impact account with unclear dependencies generally prioritizes **controlled clarification and risk reduction**, not immediate blind disabling.

A sample sequence for an over-privileged shared account might be: confirm owner → map dependencies → restrict secret retrieval → separate consumers → narrow rights → enable rotation. Exact sequencing depends on system architecture and change flexibility.

## 8. Designing workload-appropriate permissions

### 8.1. Separate identities along accountability boundaries

A practical rule is splitting identities whenever privileges, lifecycles, or attribution need separation. Generally, independent applications and environments with differing trust levels should not share credentials.

Avoid mechanically creating an identity per sub-process if platforms already provide fitting identity models. What matters is explaining boundaries: who manages it, which workloads use it, what it accesses, and whether it revokes independently.

### 8.2. Separate deployment privileges from runtime privileges

Illustrative example:

```text
Deployment identity:
- Runs approved migrations.
- Operates only inside controlled deployment flows.
- Never used by runtime applications.

Runtime identity:
- Reads required tables.
- Writes business results within defined scope.
- Does not create users, grant rights, or alter schemas unless needed.
```

The list above describes design, not grant syntax for a specific product. When deploying, inspect effective rights, inherited rights, and indirect capabilities on target platforms.

### 8.3. Restrict interactive usage intentionally

If an account exists solely for background execution, control whether humans can use it interactively. However, do not bulk-apply login locks or shell changes without understanding how the OS and platform launch services.

Human operational work should use personal identities with suitable privileges and traceability. If a situation requires acting under a service identity, define scope, accountable owner, and evidence for that occurrence.

### 8.4. Apply JIT/JEA in ways workloads can operate

Just-in-Time (JIT) and Just Enough Administration (JEA) express the goal of right-time, right-sized privilege. For workloads, this translates to time-bound credentials or rights, constrained operations, and policy-driven automated issuance.

An hourly background job cannot wait for human approval every run like an interactive admin session. Pre-approve task policies and govern issuance by workload identity, resource scope, duration, and execution conditions.

If a service runs continuously, designs must include renewal before expiration, failure handling, and tolerance for credential-issuer outages. Short lifetimes do not replace availability engineering.

## 9. Selecting authentication and protecting credential issuance

Where platforms support it, verified workload identities and short-lived credentials reduce distributing static long-lived secrets. Yet issuance mechanics must be governed too, not solely token lifetimes.

Clarify these points:

- Which proof must the workload present to verify its origin?
- Are trust relationships pinned to the right app, environment, and execution location?
- For which target resources or audiences are tokens issued?
- Do received permissions match task scope?
- Which components can alter issuance policies or spoof workflow inputs?
- Upon suspected compromise, how are new issuances blocked and already issued credentials handled?

Where static secrets remain necessary, vaults govern access, distribution, rotation, and retrieval logging. Workloads should fetch only their needed secrets—never read entire folders or whole vaults for convenience.

The "secret zero" problem must also be solved. If a long-lived vault token sits embedded beside the app with broad rights, moving target passwords into a vault shifts only part of the risk.

Never force interactive human MFA onto background accounts mechanically. Policy approvals and admin changes can still require strong human auth; workloads need verifiable machine authentication checking origin.

## 10. Rotation must cover consumers and recovery

Rotation means replacing credentials and transitioning consumers under control. Updating a value in the vault alone does not prove rotation finished.

A general workflow may include:

1. Confirm owner, consumer list, and resource scope.
2. Check target constraints: multiple concurrent credentials supported or single only?
3. Determine new-value delivery, cache behavior, and fresh connection creation.
4. Execute change within tested scope.
5. Confirm each consumer uses the new auth path.
6. Invalidate the old credential once transition criteria are met.
7. Confirm the old path fails authentication and monitor related tasks.
8. Retain evidence alongside items still needing follow-up.

### 10.1. When overlap transitions are supported

If systems allow two credentials or two identities concurrently for a brief period, transition consumers in waves. Overlap windows must be bounded and closed with owner confirmation.

Never infer that every platform supports two concurrent passwords per account. Sometimes an alternate identity with verified equivalent rights is needed; sometimes a maintenance window is required.

### 10.2. When only one credential is valid

Coordinate change timing and consumer updates, preparing service recovery steps if errors arise. Pre-testing, watching fresh connections, and verifying infrequent jobs become especially critical.

Rollback does not default to restoring the old credential. If the old value leaked or is suspected leaked, restoring it reopens unwanted access paths. Recovery plans should use another fresh credential or adjust configs per incident plan.

### 10.3. Invalid credentials may leave active sessions alive

Changing a password or revoking a key prevents new authentications yet does not necessarily drop already authenticated sessions. Already issued tokens may also stay valid depending on resource verification mechanics.

Consequently, revocation plans must distinguish:

- Preventing further credential issuance.
- Blocking fresh logins with old credentials.
- Handling still-valid tokens.
- Terminating active sessions or connections where needed and supported.
- Re-checking altered rights or trust relationships.

These are distinct conditions; never collapse them into a single "rotated" checkmark.

## 11. Monitoring behavior and retaining multi-layer evidence

Many service account activities lack SSH/RDP sessions for video capture. Appropriate evidence lies in credential issuance logs, application logs, auth logs, resource audits, and policy change history.

A helpful correlation chain is:

```text
Workload execution
    → identity or credential issuance
    → authentication request at resource
    → executed operation
    → outcome and resulting changes
```

Depending on the platform, correlate via workload ID, deployment ID, job/run ID, principal ID, or correlation IDs. Never log token values or secrets to create links.

### 11.1. Notable anomalies

| Signal | What to inspect |
|---|---|
| Identity appears in new environment | Legitimate deployment or credential misused elsewhere? |
| Interactive behavior from background account | Approved operational procedure or out-of-purpose use? |
| Access to out-of-scope resources | Excess rights, misconfiguration, or unauthorized behavior? |
| Spike in auth errors post-rotation | Unmigrated consumers or stale caches? |
| Trust policy or secret-read changes | Who executed, with approval and deployment proof? |
| Rarely active account suddenly accesses bulk data | Valid periodic job or warrants investigation? |
| Old credential continues seeing use | Missed consumer or unauthorized usage source? |

A single signal does not prove an attack. Cross-reference job schedules, approved changes, and workload profiles before concluding.

### 11.2. Audit evidence

A service account management record may include confirmed owner, intended use, approved rights, consumer map, rotation evidence, revocation test outcomes, and exception history.

Such evidence must record scope and timestamps. A passing rotation report today does not prove dependencies remain complete after next month's deployment.

Logs and reports require proper protection since they can hold system IDs, secret paths, or business context. Secret values are never needed to prove controls work.

## 12. Scenario: fixing the anti-pattern for a reconciliation job

### 12.1. Initial state

A 02:00 reconciliation job and a month-end report both use `svc_reconcile`. This account holds database admin privileges granted during installation. The secret sits in both consumers' configs; only the daily job is listed in the app catalog.

The PAM team initially planned to put the secret in a vault and set daily rotation. Executing immediately could break the month-end report still using an old copy.

### 12.2. Clarify before changing

The app team confirms operations needed by both job and report. Data teams inspect effective rights. Operations matches logs against schedules, uncovering both the month-end consumer and a standby environment.

Inventory findings:

| Item | Finding | Required change |
|---|---|---|
| Privileges | Runtime holds admin rights | Split deployment and business runtime rights |
| Identity | Shared by two consumers | Split where separate privileges and lifecycles apply |
| Credential | Old config copies exist | Adopt controlled delivery mechanism |
| Owner | Installer transferred teams | Assign ownership to current service team |
| Dependencies | Month-end job undocumented | Add schedule and test approach |
| Revocation | Fresh logins untested post-rotation | Make fresh-auth checks acceptance criteria |

### 12.3. Phased transition

First, the team deploys a least-privilege tested runtime identity for the reconciliation job. Migrations use a separate identity within deployment flows.

Next, the team switches the daily job, checking fresh connections and business outputs. The month-end consumer is tested via a controlled run with safe data rather than waiting until month-end to find bugs.

Only after confirming known consumers and standby routes does the team retire the old path as planned. They watch for lingering connections or tasks using the old identity across required cycles.

### 12.4. Completion criteria

Work does not finish at "secret is in the vault." Completion criteria must include:

- Current owner confirmed purpose and accountability.
- Consumers and operating cycles inventoried within defined scope.
- Runtime rights fit tested tasks.
- Credentials distributed via controlled mechanics with no known unplanned copies remaining.
- Rotation and revocation tested across relevant paths.
- Logs suffice to trace actions to workloads within platform support.
- Residual limits or exceptions carry tracking records.

No single log source guarantees finding every secret copy. Conclusions must explicitly state usage evidence, inventoried config sources, and observation limits.

## 13. Handling legacy apps and controlled exceptions

Legacy apps lacking short-lived tokens or dynamic secret retrieval do not necessarily have to shut down immediately. Pick measures within system limits paired with gap-reduction plans.

For example, while awaiting upgrades, split dedicated app accounts, trim resource rights, restrict where credentials work, lock down config read access, heighten monitoring, and rotate via tested maintenance workflows.

Exception records should answer:

| Element | Requirement |
|---|---|
| Technical reason | What specific constraint blocks target controls? |
| Scope | Which identities, workloads, and resources fall under the exception? |
| Owner | Who is accountable and who accepts risk? |
| Current controls | Which measures reduce impact or misuse likelihood? |
| Revocability | How can it be handled if the credential leaks? |
| Review deadline | When must it be re-evaluated and under what conditions? |
| Remediation plan | Action items, dependencies, and exit criteria |

"PAM does not apply to service accounts" is not a technical reason. An exception may be valid for concrete limitations, yet must stay inside inventories and monitoring.

If no owner can be found, handle the account as unowned. Next steps verify consumers, purpose, and impact—never silently ignoring it, nor auto-deleting based solely on odd names or zero interactive logins.

## 14. Responding when a service credential is suspected leaked

Response must balance cutting unauthorized access with understanding service impact. Actions depend on urgency and identity privileges, yet workstreams stay distinct:

1. **Scope impact:** which credentials, identities, consumers, and resources are involved?
2. **Preserve evidence:** capture relevant logs and timestamps per process without leaking secrets in response chats.
3. **Block continued access:** consider locking secret-issuance sources, tightening trust policies, or blocking invalid usage routes.
4. **Replace and transition:** issue new credentials via controlled paths, update valid consumers, and confirm health.
5. **Revoke old validity:** handle keys, tokens, sessions, and connections per platform capability; never assume one click handles all.
6. **Hunt persistence:** new rights, new principals, modified deployment configs, or altered trust policies.
7. **Restore and monitor:** verify business jobs, watch auth errors, and check old access routes.
8. **Update inventory:** add missed consumers and fix root causes enabling exposure.

Where active unauthorized access is evident, isolation or revocation may precede finishing full inventory. That is an impact-driven response decision, not an excuse to skip logging actions or service recovery.

Conversely, routine scheduled rotation should not be run like an emergency outage without signs of compromise. The two scenarios carry different priorities and downtime tolerances.

## 15. Measuring to expose gaps rather than hide them

Metrics require explicit denominators, scopes, and timestamps. "Managed 50 accounts" fails to reveal how many identities remain undiscovered or ownerless.

Usable metrics include:

| Metric | Interpretation |
|---|---|
| Confirmed-owner rate | Identities with valid confirmed owners / inventoried identities in scope |
| Verified-dependency rate | Identities with verified consumers and usage cycles / total identities in scope |
| Privilege-review rate | Identities with permissions checked in period / total due for review |
| Verified-rotation rate | Identities passing both consumer transition and old-path revocation / due rotations |
| Shared static credential count | Tracks cases where multiple workloads share one secret value |
| Overdue exception count | Exceptions past review deadline without handling or valid renewal |
| Tested revocation latency | Time from revocation decision to meeting defined effective closure conditions |

Never blend "discovered," "onboarded to vault," and "fully controlled" into one status. An identity may sit inside a vault while holding excessive rights or untested revocation.

Ratios do not replace impact assessments either. One unmanaged account controlling entire backup stores can outweigh dozens of completed narrow-privilege accounts. Inspect distribution by impact tier and insufficiently evidenced items too.

## 16. Practice: inventory and propose cutover for an account

Suppose an organization has `svc_ops` used by three components:

```text
backup-agent       runs continuously
inventory-sync     runs daily
recovery-check     runs during drills

svc_ops:
- Accesses backup management system.
- Reads asset details.
- Performs certain recovery actions.
- Credential declared across multiple configs.
```

Create a worksheet holding only metadata and references—never credential values. For each consumer, specify owner, resources, required actions, credential retrieval, usage cadence, and evidence to collect.

Next, propose identity boundaries. For example, inventory sync likely needs a read-only identity separate from recovery rights. Backup agents and drill tasks need evaluation by actual function; never assume identical privileges just because they belong to operations.

Cutover plans should state:

- Which consumer transitions first and why.
- Which privileges are kept, dropped, or split.
- How new credentials are tested via fresh connections or runs.
- How drill-only tasks are verified safely.
- Criteria to revoke the old credential.
- Recovery steps if a consumer fails.
- Remaining unverified limits and assigned owners.

A sound plan explains both control gains and operational impact. Answering merely "put everything in the vault" misses privilege boundaries, consumers, and lifecycles.

## 17. Fixes that easily morph into new anti-patterns

| Practice | Why it falls short | Adjustment |
|---|---|---|
| Ignore because account lacks human users | Workloads still perform sensitive actions | Evaluate actual rights and resources |
| Move secret to vault and declare done | Excess rights and old copies may remain | Verify rights, consumers, and old validity |
| Enable interactive MFA on all service accounts | Breaks automated execution | Use fitting workload authentication |
| Mass-rotate passwords to hit KPIs | Unclear dependencies can cause outages | Transition per verified scope and test |
| Use one service account for all apps | Hard to split rights, trace, and revoke independently | Split by privilege, environment, and lifecycle boundaries |
| Assume short-lived tokens suffice | Loose trust policies let wrong subjects obtain tokens | Control issuers, audiences, and scopes |
| Delete accounts lacking recent logins | Can miss rare jobs or fallback routes | Cross-check configs, cadences, and owners |
| Paste secrets into logs/tickets as proof | Creates extra credential stores | Save references and verification outcomes |
| Keep exceptions forever for legacy apps | Gaps cease getting assessed | Assign owners, review dates, and remediation plans |

Service accounts are well governed when organizations know which workloads they serve, who owns them, what rights they hold, how they authenticate, and how they revoke. Avoiding this anti-pattern brings machine identities into the same privileged access lifecycle using controls suited to automation.
