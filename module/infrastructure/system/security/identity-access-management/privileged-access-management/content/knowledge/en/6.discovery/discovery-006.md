# Detecting Powerful Service Accounts

## Lesson Objectives

In the **Discovery** chapter of Privileged Access Management (**PAM**), detecting powerful service accounts means identifying automated identities capable of performing sensitive actions or creating major impact on systems. Targets may run applications, scheduled jobs, pipelines, backup tasks, or infrastructure management services.

The word **powerful** here describes the account's capabilities and privilege scope, not password complexity. An account using well-protected credentials can still hold overly broad privileges. Conversely, an identity with narrow privileges still needs protection if its credentials can be easily obtained or misused.

After this lesson, you will be able to:

- Build a candidate service account inventory from multiple sources and identify actual consumers.
- Evaluate effective privileges, indirect privilege paths, and impact scope for each account.
- Distinguish necessary privileges, excess privileges, and cases lacking sufficient evidence.
- Prioritize accounts requiring management via least privilege, vaults, short-lived credentials, JIT/JEA, or appropriate monitoring.
- Create finding records with owners, evidence, and next remediation steps.

## 1. What Is a Service Account in This Lesson?

**A service account is an account or identity used by software, a task, or a service to access resources.** It can be a directory account, local account, database account, or a platform-provided workload identity type.

Not all platforms use the same terminology. Service principals, managed identities, and orchestrator service accounts have different technical models. When adding them to a PAM inventory, store the exact identity type and authorization mechanism instead of treating all of them as identical password-based accounts.

There are also cases where automation runs under ordinary human user accounts. Searching only for names prefixed with `svc-` will miss those accounts.

### Do Not Determine Account Type From Name Alone

| Indicator | Indicative value | Limitation of indicator |
|---|---|---|
| Name contains `svc`, `bot`, `job`, or `automation` | Likely a service account | May be misnamed or repurposed |
| Identity declared in service configuration | Indicates intended consumer component | Config may be stale or component not yet running |
| Scheduled logins from runners or app hosts | Suggests automated activity | Insufficient to identify all consumers |
| No interactive human logins | Fits some workload types | Does not prove the account is strictly for services |
| Credential stored in secret store | Indicates one credential distribution path | Does not prove credential is used only from that store |
| Has owner and operational documentation | Provides business context | Must be reconciled against current technical state |

Initial classification should support **candidate service account** and **undetermined** states rather than forcing every identity into a rigid conclusion.

## 2. When Is a Service Account Considered Powerful?

Capabilities must be evaluated on specific resources and within specific contexts. An account with few roles that can edit organization-wide permissions may be stronger than an account with many narrowly scoped read-only roles.

Notable capabilities include:

| Capability group | Examples of impact |
|---|---|
| Identity and access management | Creating principals, altering trusts, assigning roles, or editing privileged group members |
| Credential management | Resetting, minting, exporting, or retrieving credentials of other accounts |
| Execution control | Modifying services, jobs, pipelines, or workloads running under stronger identities |
| Platform administration | Administering multiple servers, clusters, cloud accounts, or databases |
| Data impact | Bulk reading sensitive data, modifying critical data, or broad deletion |
| Weakening monitoring | Modifying audit config, affecting logs, or disrupting evidence pipelines |
| Recovery impact | Modifying, deleting, or disabling backups and recovery configurations |
| Privilege persistence or expansion | Creating long-lived credentials, new principals, or granting access to other subjects |

Not every backup account is a system-wide admin, nor is every read-only permission low risk. Check what data can be read, which resources can be reached, and how permissions combine with others.

### Power, Exposure, and Operational Criticality Are Different Dimensions

- **Power:** what the account can do and across what scope.
- **Exposure:** who or what components can retrieve credentials, control workloads, or use the identity.
- **Privilege persistence:** how long privileges last and whether new privileges can be created.
- **Operational criticality:** which services depend on the account and the impact if access is disrupted.

A powerful yet tightly constrained account still needs governance. A narrowly privileged account shared across many systems also warrants exposure investigation. Do not use a single "safe" label to replace these evaluation dimensions.

## 3. Defining Discovery Scope Before Collecting

A discovery run must clearly state:

1. Environments and systems in scope, such as production, servers, cloud, clusters, or databases.
2. Identity types covered and identity types lacking data sources.
3. Sensitive capabilities used to find powerful candidates.
4. Configuration snapshot timestamp and usage observation window.
5. Teams responsible for collecting, verifying, and receiving findings.

Identify accounts by stable IDs and system context. A `svc-backup` account on two different hosts is not necessarily the same subject. A source identity and an account used at a target must also be stored separately and linked via evidenced relationships.

For accounts deleted and recreated with the same name, the old subject's history should not be merged into the new subject merely due to matching display names.

Secret values do not need to be collected to complete the inventory. Discovery data should use credential references and needed lifecycle metadata, avoiding copying tokens, passwords, or private keys.

## 4. Finding Candidates From Both Identity Issuers and Execution Points

Exporting account lists only from a directory misses local accounts, workload identities, and application-local accounts. Reading only workload configurations can also miss existing principals without known consumers.

| Source | Data to collect | Questions to reconcile |
|---|---|---|
| Directory, IdP, and IAM systems | ID, identity type, groups, roles, status, trusts | Does the identity exist and through which paths does it receive privileges? |
| Hosts, services, and schedulers | Execution identity, service name, task, related config | Which components are intended to run under this account? |
| Cloud and orchestration platforms | Identities attached to workloads, policies, identity-assumption configs | Which workloads can use or request that identity? |
| CI/CD and runners | Jobs, pipelines, runtime environments, secret references, edit rights | Who can affect running code or issued credentials? |
| Databases and applications | Target accounts, roles, object permissions | What is the account allowed to do once connected? |
| Vaults and credential issuance mechanisms | Secret references, recipients, TTL or rotation info if available | Who can fetch credentials and what is the target usage? |
| Audit and telemetry | Executing principal, source, action, resource, outcome | Does actual usage match configuration and intended purpose? |
| Operational records | Owner, run schedule, dependencies, recovery procedures | Which needs are legitimate and who confirms them? |

For each source, record collection timestamp and coverage limits. An unreachable host cannot be counted as checked and free of powerful accounts.

### Reconciling Configuration with Execution

Configuration shows intended state. Audit shows some activity that actually occurred. The two sources complement each other:

- Config shows account, no logs yet: check run schedule, deployment status, and log coverage.
- Logs show principal, missing from inventory: find the identity source, target account, or impersonation mechanism.
- Same credential appears across multiple consumers: check sharing feasibility and accountability.
- One workload uses multiple identities: determine which identity performs which action types.

Missing logs are insufficient to conclude an account is unused or no longer needed.

## 5. Linking Accounts to Workloads, Credentials, and Owners

The inventory must answer not only "which accounts exist," but also "who uses them, who controls them, and who is accountable."

```text
Owning team
     | accountable for operations
     v
Workload / job
     | runs under or acquires identity
     v
Service account
     | uses credential or identity federation mechanism
     v
Target resource

Managing person or group
     | can edit workload, trust, or credential
     +--------------------> links above
```

Distinguish at least three responsibilities:

- **Service owner:** confirms operational duties and business impact.
- **Platform or resource owner:** confirms authorization mechanisms and permitted scope.
- **Identity/credential custodian:** manages provisioning, lifecycle, and revocation.

These responsibilities may belong to the same team, but should not be assumed so. Whoever created the account in the past is not necessarily the current owner.

### A Shared Identity Creates Two Problems

First, each consumer can inherit the combined privileges needed across different tasks. Second, audit logs under one shared principal struggle to pinpoint which workload initiated an action without correlation data.

Do not treat every secret reference as a new account. Nor should separate accounts be merged merely because of matching secret names. Store entities and relationships separately:

```text
Workload A ----> Secret reference 1 ----> Target account Z
Workload B ----> Secret reference 2 ----> Target account Z
```

In this example, two references may point to the same account Z. Verify using appropriate management metadata and configurations, without exporting secret values for comparison.

## 6. Evaluating Effective Privileges and Indirect Capabilities

For each candidate, examine direct grants, nested groups, inheritance, resource policies, conditions, and role-assumption rights. Effective evaluation depends on target system rules; never assume a simple union of all roles gives the right answer.

Next examine capabilities enabling the account to exceed its initial duties:

1. Can it modify IAM, trusts, or groups to grant additional privileges?
2. Can it reset, mint, or retrieve credentials of a stronger principal?
3. Can it alter code, jobs, or workloads running under a stronger identity?
4. Can it attach another identity to a component it controls?
5. Can it write to configs or inputs consumed by privileged processes?
6. Can it alter audits, recovery mechanisms, or controls protecting the account itself?

### Indirect Privilege Path Example

```text
svc-report
    | can modify task configuration
    v
Job export-production
    | executes under identity
    v
svc-data-admin
    | has administrative privileges
    v
Production database
```

This is a candidate path, not automatic proof that `svc-report` holds full database privileges. Confirm that edit rights affect execution logic, that configuration is used, the job can run, and no control boundary breaks the chain.

If permissions only allow editing the job's description, that path may not exist as assumed. If the job requires verified artifacts and independent approval, record those conditions in the conclusion.

### Check Who Controls the Powerful Account

Service account evaluation must include subjects able to use or control it. An account with very narrow permissions in the identity layer yet whose credentials are retrievable by many untrusted runners can still pose high risk.

Conversely, a workload using short-lived credentials can still gain overly broad privileges if trusts or issuance conditions allow too many source subjects.

## 7. Evaluating Credentials Without Collecting Secret Values

| Aspect | Discovery questions |
|---|---|
| Authentication mechanism | Password, key, certificate, token, identity federation, or platform-managed mechanism? |
| Issuer | Who can mint, replace, or reset credentials? |
| Recipients | Which workloads, users, or groups can retrieve or use them? |
| Lifecycle | Does the credential expire, have invalidation mechanisms, and follow rotation workflows? |
| Scope | On which targets, environments, and conditions does the credential work? |
| Copies and distribution | Are there storage, sync, or deployment paths outside intended governance? |
| Revocation | Does blocking new issuance invalidate already-issued credentials and target sessions? |

Platform-managed credentials reduce static secret distribution needs, yet still require checking who can attach or assume the identity and what privileges it holds.

Vaults support controlling issuance and credential lifecycles. They do not automatically narrow target account privileges or guarantee every credential use passes through a recorded session.

If unmanaged credentials are discovered, record location references and dependent consumers under appropriate access controls. Avoid placing credential contents into discovery reports, snapshots, or logs.

## 8. Reading Audit Logs in Context

Events should link executing identity, resource, action, source, and timestamp. An automation chain may involve multiple principals:

```text
Change approver
          |
          v
Pipeline / runner
          | receives credential or token
          v
Service account
          | connects
          v
Target system account or principal
```

Do not attribute target actions to the approver merely because they appear at the start of the chain. You need correlation evidence linking the run, issued credential, and executing principal.

Signals worth verifying include:

- Automation-only accounts showing interactive activity outside confirmed purpose.
- New access sources, new environments, or target systems absent from inventory.
- IAM, credential, or audit management actions outside assigned duties.
- Accounts authenticating with credentials different from declared issuance mechanisms.
- Activity after the associated workload or project was decommissioned.

These signals are investigation inputs. A recovery task may run off regular schedule; a proxy may change observed source addresses. Verify context before concluding unauthorized behavior.

If no session recording mechanism exists for that protocol or workload, explicitly document the limit. For automated tasks, application, platform, and credential-broker audits can serve as vital evidence sources.

## 9. End-to-End Example: A Shared Release Account

An organization has three pipelines: releasing app A, releasing app B, and updating app A configuration. All three use account `svc-release-shared`.

Initial inventory states only "CI/CD account, secret stored in vault." Discovery adds the following illustrative details:

| Item | Observed state |
|---|---|
| Target permissions | Administers multiple production apps; can edit certain IAM relationships |
| Consumers | Three pipelines across two runner groups |
| Credential | One long-lived credential distributed via vault |
| Control permissions | Two teams can edit different parts of the pipelines |
| Current business need | Each pipeline only needs to update its assigned app resources |
| Audit | Target operation logs exist; correlation to individual runs is incomplete |
| Owner | Platform team manages the account; individual app owners have not co-confirmed rights |

### Discovery Conclusion

`svc-release-shared` is a powerful account due to broad administration and permission-editing capabilities. Sharing expands the set of workloads capable of using the same capabilities. Audit data is insufficient to attribute every action to the right pipeline.

Do not conclude the credential is compromised merely because it is shared. Nor should all privileges be retained merely because a prior release succeeded using that account.

### Needs Analysis

Confirm required actions, resources, and conditions for each pipeline together with owners. Beyond primary release steps, review legitimate dependencies such as reading artifacts or updating related configuration.

If one pipeline needs to modify IAM in a specific duty, define its task and boundaries rather than leaving general IAM management enabled for every release.

### Handoff Direction

One option is separating identities per workload and environment, granting correspondingly narrow permission sets, then migrating to appropriate credential acquisition mechanisms. Where feasible, use short-lived credentials with clear identity-assumption conditions.

Before revoking the old account or credential, identify all dependents, verify legitimate runs under the new identities, and address legacy credential issuance paths. If credentials were ever distributed outside the vault, account for copies and remaining target usability.

For audits, add correlation metadata linking pipelines, runs, and target principals. Separating identities improves accountability but does not replace collecting context-rich logs.

## 10. Prioritizing Without Treating All Accounts Alike

Classification should rely on sensitive capabilities and evidence rather than setting one fixed role-count or unused-days threshold across all systems.

| Assessment dimension | Signals warranting early review |
|---|---|
| Impact | Managing IAM, credentials, sensitive data, audits, or recovery |
| Scope | Multiple environments, multiple apps, or org-wide reach |
| Misuse potential | Many credential recipients, unrestricted runners, or overly broad workload edit rights |
| Privilege persistence | Long-lived credentials, self-minted keys, or persistent grants |
| Lifecycle governance | Unclear owner, unknown dependent workloads, or unbounded exceptions |
| Detectability | Missing audits, inability to link actions to consumers |
| Operational dependency | Critical services, infrequent jobs, or recovery functions |

Operational criticality shapes safe remediation, not a default excuse to keep broad privileges forever. A recovery account may need strong capabilities yet still requires an owner, usage conditions, and appropriate checks.

### Separating Risk Level from Certainty

An account with a candidate path to organization-wide admin may warrant high verification priority despite incomplete conclusive evidence. An account verified to hold broad rights inside an isolated test environment may sit at a different priority.

Verification states can be recorded as:

- **Strong candidate:** indicators present, but permissions and conditions not yet fully evaluated.
- **Supported by configuration:** permissions, scope, and conditions cross-checked within defined scope.
- **Observed in use:** audit confirms a capability was used in a specific context.
- **Insufficient data:** missing sources or key links remain unexplained.

A used privilege does not prove it is still needed. An unused privilege also does not prove it can be immediately revoked.

## 11. Creating Handover-Ready Finding Records

Records need enough detail for receiving teams to understand where the account is powerful, why that conclusion was reached, and what remains unclear.

| Information group | Minimum content |
|---|---|
| Identifiers | ID, identity type, system, and environment |
| Usage relationships | Verified workloads, jobs, runners, or services |
| Owners | Service team, platform team, and credential custodian |
| Business need | Confirmed tasks, actions, and resources |
| Capabilities | Effective privileges, indirect paths, scope, and conditions |
| Credential | Mechanism, reference, lifecycle, and authorized recipients; no secret values |
| Evidence | Snapshots, policies, audits, timestamps, and sources |
| Limitations | Uncovered areas, unknown dependents, certainty level |
| Handoff | Priority, lead owner, next steps, and verification method |

The example below is an **illustrative record**, not a tool configuration:

```yaml
finding:
  id: pam-service-account-example-006
  identity:
    reference: iam-example/svc-release-shared
    type: automation-account
    environment: production
  owners:
    platform: platform-operations
    business_need_confirmation: application-owners-pending
  consumers:
    - pipeline-application-a-release
    - pipeline-application-b-release
    - pipeline-application-a-config
  capabilities:
    - administer-multiple-production-applications
    - modify-selected-iam-bindings
  credential:
    reference: vault-example/release-shared
    lifecycle: long-lived
    distribution_coverage: requires-confirmation
  verification: supported-by-configuration
  evidence_ref: protected-evidence/service-account-discovery-006
  limitations:
    - incomplete-run-to-target-audit-correlation
  next_actions:
    - confirm-required-capabilities-per-workload
    - design-separated-identities-and-scopes
    - plan-credential-and-session-transition
```

In real records, each sensitive capability must point to corresponding evidence. Never use role name as sole evidence of admin level. For multi-timestamp data, check whether relationships coexisted during the conclusion window.

## 12. From Discovery to PAM Controls

Discovery provides inputs for remediation; it does not replace dependency analysis and business-need confirmation. Controls must fit the workload type.

| Finding | Control direction | Points to verify |
|---|---|---|
| Privileges exceeding duties | Least privilege by action, resource, and environment | Legitimate tasks still work; excess capabilities removed |
| One identity for multiple workloads | Separate identities and credential scopes | No workload unintentionally inherits another's privileges |
| Widely distributed static credentials | Vaulting, managing copies, and planned rotation | Old credentials can no longer be used per change goal |
| Workloads able to fetch short-lived credentials | Issue credentials by appropriate identity and conditions | Trusts, request sources, and scopes disallow out-of-duty privileges |
| Sensitive tasks occurring periodically | JIT or controlled temporary grant mechanisms | Issuance, expiration, sessions, and resulting permissions handled |
| Admin duties with defined operation sets | JEA or constrained task interfaces | Parameters, targets, and execution code do not reopen arbitrary access |
| Consumers unknown | Locate owners and dependencies; follow unowned account workflow | Do not auto-delete based solely on missing logs or owner names |
| Missing usage evidence | Add audit logging and per-workload correlation | Sensitive actions link to the right identity and run |

### Automation Requires Appropriate Grant Mechanisms

Do not assume every service account run must wait for an interactive human approver. For legitimate workloads, grant conditions can rely on source identity, environment, task type, and approved policies.

Protect those conditions themselves. If a party can freely alter workloads and identity-assumption conditions, short-lived credentials can still grant broad privileges for off-duty behavior.

### Credential Rotation Does Not Reduce Effective Privileges

Rotation changes the credential, whereas least privilege changes allowed capabilities. Both complement each other. Changing the password of a broad admin account does not make it narrowly privileged.

Similarly, blocking new secret retrieval from a vault does not necessarily invalidate copied secrets or terminate target sessions. Revocation mechanisms must be verified per platform.

### Act According to Actual Urgency

If signs indicate credential exposure or account abuse, escalate to incident response, evidence preservation, and impact containment rather than waiting for full reviews.

Without incident indicators, transitions need dependency and operational recovery plans. Where broad rights must temporarily remain, record owner, rationale, compensating controls, expiration, and exception exit criteria.

## 13. Common Mistakes

### Searching Only for Service Account Names

Name prefixes are hints, not verification mechanisms. Find human user accounts used by automation and passwordless workload identities too.

### Searching Only for Direct Admin Roles

Rights to alter trusts, retrieve stronger credentials, or control privileged jobs can create indirect power. Document every link and condition rather than inferring from one edge.

### Marking Low Risk Because Secrets Are in a Vault

Check who can retrieve secrets, what privileges the target principal holds, and whether credentials can be used outside intended flows.

### Revoking Solely Based on "Last Used"

Quarterly jobs, recovery tasks, or gaps in audit coverage may not appear in the observation window. Check job schedules, configuration data, and owner confirmation.

### Counting Only Total Accounts Found

Finding many accounts does not prove full system coverage or privilege understanding. Track unscanned sources, unowned accounts, and unevaluated privileges too.

### Reducing Privileges While Ignoring Credentials, Trusts, and Sessions

Current grants and already-issued access states are separate layers. Verify remaining paths after changes, especially when migrating off shared identities.

## 14. Self-Assessment Scenario

A discovery run finds four accounts:

| Account | Available information |
|---|---|
| A | Can edit production IAM; uses short-lived credentials; multiple runners can assume identity |
| B | Read-only access to data in one test store; long-lived credentials; unclear owner |
| C | Has recovery admin rights; no logs in observation window; documented emergency procedures |
| D | No direct admin roles; can edit logic of a job running under a stronger account |

### Sample Analysis

**A:** strong candidate due to production IAM editing rights. Short-lived credentials do not eliminate that power. Verify assumption conditions, allowed runners, and privileges created during valid sessions.

**B:** no evidence of a powerful account within known scope yet, but has ownership and credential-lifecycle issues. Confirm data is truly low-sensitivity, scope is accurate, and no undiscovered consumers exist.

**C:** holds sensitive capabilities that may serve legitimate needs. Missing logs are insufficient for revocation. Confirm owner, usage conditions, recovery readiness, and credential protection.

**D:** has an indirect privilege path needing inspection. Verify whether D's edits enter execution runs, whether reviews or boundaries block the chain, and where the executing account's privileges apply.

There is insufficient data to impose an absolute ranking across all four. However, A's IAM management capability and D's candidate path warrant early verification; B and C should be handled according to their distinct risks and dependencies.

## 15. Required Outputs After a Discovery Run

A discovery run is ready for handoff when:

- Scope, data timestamps, and uncovered sources are explicitly stated.
- Accounts are identified in the right systems with accurate identity types.
- Links to workloads, owners, and credentials exist; unverified items are flagged.
- Sensitive capabilities are backed by evidence of actions, resources, scopes, and conditions.
- Indirect paths are separated from direct rights and under-evidenced hypotheses.
- Priorities, recipients, and next verification or reduction steps are defined.
- Records contain no usable credential values.

Helpful governance metrics include owner-verified account rate, privilege-analyzed rate, count of shared powerful accounts, and count of unhandled findings. Use clear denominators: percentages over discovered accounts do not prove full infrastructure coverage.

Update discovery when workloads, groups, roles, trusts, credentials, or owners change. An identity once narrowly scoped can become powerful after role expansion or moving a workload into a sensitive environment.

The key takeaway is that **a service account's power lies in its actual capabilities, impact scope, and the subjects able to control it**. A sound inventory connects those elements to business needs and evidence so PAM has a firm basis for privilege reduction and sustainable access control.
