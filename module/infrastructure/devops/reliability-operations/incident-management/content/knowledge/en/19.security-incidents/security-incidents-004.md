# Restricting Access and Impact Scope Through Approved Procedures

> **Chapter:** Security Incidents  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Focus:** When suspected abuse of identities, access permissions, data, or infrastructure arises, operations teams must **curb ongoing harm capability** without creating extra outages, data loss, or investigative blind spots. This lesson builds a methodology for determining *blast radius*, selecting an effective restriction scope, securing proper authority, coordinating Security IR–SRE under Incident Command, executing safely, verifying, and safely reversing controls.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **access restriction**, **blast-radius containment**, **isolation**, **credential revocation/rotation**, **long-term policy remediation**, and **service recovery**.
2. Identify the **principal, resource, action, context**, and trust relationships before proposing permission restrictions.
3. Assess suspected scope using evidence—neither assuming every service sharing a credential is compromised nor assuming everything outside initial alerts is safe.
4. Select **least-privilege** policies scoped by identity/resource/environment/region/time/network/action when technical enforcement actually supports them.
5. Distinguish **standard change approval** from **emergency containment delegation**; know who proposes, approves, executes, monitors impact, and authorizes reopening.
6. Document decisions with confidence level, evidence, duration, risk, fallback options, tests, and accountability; understand why every change must be audited.
7. Coordinate Security Incident Lead, Incident Commander, SRE/Service Owner, IAM/Platform, Data Owner, Forensics, and Communications during user-impacting events.
8. Verify **both sides post-change**: unauthorized access is blocked and legitimate journeys still work, specifically checking unexpired sessions/tokens and audit pipelines.
9. Organize rollback/re-expansion without accidentally reopening dangerous permissions, handling expiring temporary grants and residual impact.
10. Practice on a suspected abused service account scenario, classify risk, draft a change/approval record, and write test plans and runbooks.

## 2. Opening Scenario: One Shared Privilege Causing Broad Impact

Suppose a service account can read a secrets vault, execute deployments, and run reporting batches. Cloud audits show this account just created new permissions outside any change window. Security IR suspects unauthorized credential use; an engineer proposes **locking the entire production cloud account** to stop all activity.

Broad locking might stop the suspected behavior, yet could also:

- Interrupt checkout, invoicing, and batch jobs simultaneously.
- Cut permissions for backups, log collectors, or incident response tooling.
- Create pending transactions and unsafe retries.
- Sever recovery paths and incident verification pipelines.
- Make it harder to determine which credentials, sessions, and resources were actually involved.

The opposite reaction—keeping all permissions intact out of fear of downtime—is equally unsafe: a high-privilege credential can keep expanding scope or reading sensitive data while SLO dashboards stay green.

**The problem to solve:** restrict **the exact harmful capability**, with the **minimum effective scope**, deployment speed suited to the risk, clear approval authority, and independent verification. "Minimum" is an optimization target under safe conditions; if narrow containment is impossible and immediate risk is high, **broader restriction may be required under emergency playbooks**.

## 3. Standard Vocabulary: Do Not Collapse Everything Into "Lock the System"

| Concept | Goal | Example | Limitations |
| --- | --- | --- | --- |
| **Access restriction** | Reduce actions a principal can perform | Remove policy-edit permission from a role | Other sessions or identities may still exist |
| **Credential revocation** | Render a specific credential unusable per provider semantics | Disable a suspected exposed API key | Short-lived tokens or secondary credentials may remain valid |
| **Credential rotation** | Replace a secret/key with a new value and update dependents | Rotate a secret for an integration | If the old key is not disabled, risk may persist |
| **Session termination** | End or restrict an already issued session | Invalidate a suspected abused session | Does not automatically revoke all tokens/permission grants |
| **Network isolation** | Block potentially harmful connection paths | Restrict egress from a suspect workload | Does not remove IAM permissions or control-plane persistence |
| **Workload containment** | Restrict execution tasks and lateral spread | Pause intake of new jobs on affected workers | May miss already-running jobs or sessions |
| **Data access containment** | Prevent dataset reads/writes outside allowed purpose | Narrow permissions on sensitive buckets/tables | Must check indirect access and cached credentials |
| **Blast-radius reduction** | Shrink the set of resources and users potentially affected | Split accounts, tenants, regions, service identities | Technical scope may exceed inventory maps |
| **Eradication** | Remove root cause and harmful persistence | Remediate trust policies/identities/configs/artifacts per IR findings | Does not automatically prove data/SLIs recovered |
| **Service recovery** | Return user journeys to accurate/complete/available state | Shift traffic to trusted pool and reconcile residuals | Does not automatically prove all security risks are gone |

**Containment is a verified operational outcome**, not the name of a command executed. Clicking "Disable" in a UI only shows the change was requested/applied; you must prove suspected activity **actually ceased** across trustworthy sources.

## 4. Determining Scope: Who Can Do What on Which Resources?

Before blocking, describe the access relationship:

\[
\text{Effective permissions} = f(\text{principal},\text{action},\text{resource},\text{policy},\text{context},\text{session})
\]

This is a mental model, not a uniform enforcement formula across all cloud providers. Real systems involve deny/allow rules, identity policies, resource policies, role assumptions, group memberships, caching, and provider-specific mechanics.

### 4.1. Six Dimensions of Scope

| Dimension | Question | Evidence |
| --- | --- | --- |
| **Principal** | Which user account, service account, role, or workload identity is suspect? | IdP/IAM audits, owner inventory, credential issuance |
| **Action** | What was/is permitted: read, write, delete, export, change permissions, deploy? | Audit actions/outcomes, effective policy |
| **Resource** | Which datasets, buckets, keys, VMs, namespaces, tenants, or clusters are involved? | Access-controlled resource IDs, data classification |
| **Environment/failure domain** | Production or staging, which region/account, which provider? | Cloud/cluster inventory, topology |
| **Time/session** | When did activity occur; which sessions/tokens remain valid? | Issued/expires/revoked times, provider audits |
| **Trust/dependency** | How do principals/roles trust each other; which services use that permission? | IAM trust graph, secret references, deployment configs |

Exact scope cannot be determined from an unfamiliar IP address alone. Proxies, NAT, new runners, or shared tokens can mislead conclusions. Combine identity, permission, workload, resource, and approved-change sources.

### 4.2. Observed Scope Differs from Potentially Affected Scope

A log shows principal `ci-deployer` modified a role in account A. What was **observed** is the action in A. Yet that role might be trusted by B and C, making the **scope needing inspection** larger than A.

An incident map should separate:

- **Observed scope:** where direct evidence of behavior exists.
- **Potential exposure:** resources reachable under current permissions/trust.
- **Confirmed impact:** where confidentiality, integrity, or availability impact is verified.
- **Unknown scope:** resources lacking adequate audits or inventory.
- **Containment scope:** where measures have been applied and verified.

**Never assume potential exposure = confirmed compromise.** Conversely, never exclude B/C solely because the initial alert fired in A.

### 4.3. Scope Expansion Diagram

```mermaid
flowchart TD
    A[Alert: Unusual CI principal usage] --> B[Identity and credential inventory]
    B --> C[Role / trust / resource graph]
    C --> D[Observed: account A, role X]
    C --> E[Potential: trusted accounts B/C]
    C --> F[Dependencies: checkout + report batch]
    D --> G[Audit by principal/action/resource]
    E --> H[Check permission usage capability in B/C]
    F --> I[Assess impact of revoke/restriction]
    G --> J[Evidence-backed containment scope]
    H --> J
    I --> K[Recovery plan and change authority]
    J --> L[Approved decision]
    K --> L
```

Arrows represent analytical flow; they do not imply an attack occurred at every linked location.

## 5. Defining "Blast Radius" and Risk Tolerance

**Blast radius** is the scope of systems, users, data, and business operations that can be affected by **harmful activity** or **the containment measure itself**. Both scopes must be calculated separately.

### 5.1. Two Impact Maps

| Component | Blast Radius of Security Suspicion | Blast Radius of Restriction Measure |
| --- | --- | --- |
| Shared IAM role | Can access multiple services/secrets | Revoking role can break all dependent services |
| Data bucket | Could be read/exported out of policy | Locking bucket can break reporting and backups |
| CI runner | Could alter artifacts/deployments | Halting all pipelines can block urgent patches |
| Network egress | Could send data to external destinations | Broad egress block cuts valid payment providers |
| DB admin credential | Could read/edit sensitive data | Revoking can break maintenance and recovery |
| Kubernetes namespace | Could create/modify unauthorized workloads | Network deny-all can break probes or callbacks |

Weigh **hard-to-reverse** consequences like unauthorized sensitive data access or duplicate billing. Under high risk, accepting downtime may be the right call; the key is **who decides and what was evaluated**, not keeping SLOs green at any cost.

### 5.2. User Scope Example

Suppose one permission serves three flows:

| Flow | Eligible Traffic in 10 Minutes | Impact If Permission Is Completely Blocked |
| --- | ---: | --- |
| Checkout | 2,000 transactions | Risk of timeouts or pending orders |
| Invoice | 350 invoices | Risk of missing issuance deadlines |
| Analytics | 10 jobs | Delayed reports; lower risk if non-user-facing |

If the entire credential is locked, **2,360 operations/jobs may be affected** under these sets and assumptions; this is **workload scale at risk**, not guaranteed failures or unique users. Account for caching, failover, idempotency, alternate identity paths, and actual outcomes.

If you can restrict specifically **permission creation and secret reads** while keeping checkout safely running, containment blast radius drops. Even so, narrow measures are acceptable only when Security IR verifies they **block the abused capability**—never leave an equivalent path open via another role.

## 6. Principles for Choosing Restriction Scope

An actionable method is **reducing permissions in order aligned with evidence, not gut instinct**:

1. Identify the **harmful behavior**: data read/export, credential creation, policy edit, artifact deploy, egress, etc.
2. Identify the **observed principal/credential/session and execution path**.
3. Locate **effective technical boundaries**: action, resource, role, policy, namespace, account, subnet, region, tenant.
4. Check **indirect and equivalent permissions**: groups, role assumption, cached tokens, trust relationships.
5. Assess **business impact** of each option and alternatives.
6. Obtain **proper authority approval** or invoke an authorized emergency playbook.
7. Execute **under control with real verification**, monitoring user impact.
8. Keep restrictions until **reopening conditions and a new decision** apply; never auto-loosen just because alerts cleared.

### 6.1. Selection Matrix

| Scenario | Narrow Option to Consider | When Is Stronger Scope Required? |
| --- | --- | --- |
| Suspected exposed API key | Disable key, trace related sessions/keys, move valid flows to clean identity | Signs that role/account expanded or entire issuer is untrusted |
| Role holds wrong permissions on a dataset | Constrain resource/action, strip unnecessary trust links | Many equivalent roles exist that cannot be scoped in time |
| Suspected CI runner | Pause affected workflow/runner, inspect artifacts and credentials | Signing/registry pipeline also lies in suspect scope |
| Unusual pod egress | Restrict affected egress path, assess state and service account | Signs of node/cluster impact or other paths cannot be assured |
| Broken tenant authorization | Block sensitive actions on cohort, inspect policy and caches | Evidence of broader cross-tenant bug or uncertain scoping |
| Storage data export spike | Restrict principal/action/dataset, audit sources/destinations | Signs of ongoing leak where valid actors cannot be separated |

**Never treat an IP allowlist as sufficient in every situation.** Risks can originate from valid identities over legitimate paths, or proxies/egress gateways may cause multiple principals to share IPs. Similarly, blocking one domain does not necessarily block all data movement paths.

## 7. Approval Process: Standard and Emergency

### 7.1. Standard Scenario

A production permission restriction typically involves:

- **Security Incident Lead (SIL):** risk basis, containment objective, verification criteria.
- **IAM/Cloud/Platform Owner:** actual effective permission mechanics and execution rights.
- **SRE/Service Owner:** dependencies, SLIs, pending transactions, deployment lead time.
- **Incident Commander (IC):** priority, incident severity, decision cadence, cross-team alignment.
- **Data Owner/Privacy/Legal:** whenever sensitive data, obligations, and evidence are involved.
- **Evidence/Forensics Lead:** evidence at risk of loss before revoke/isolate/terminate.

Each organization defines its **change approval** and delegation rules. Never assume anyone holding technical access is authorized to self-approve high-risk actions.

### 7.2. When Harmful Activity Is Ongoing

With credible evidence of ongoing sabotage, takeover, or high-risk leakage, **waiting through a routine approval cycle may be unsafe**. Playbooks may authorize an on-call responder to take emergency action:

1. Verify pre-approved emergency triggers and action bounds.
2. Execute within authorized scope, capturing feasible evidence without dangerous delay.
3. Log timestamps, decision, actor, target, and impact.
4. Immediately notify SIL/IC/Ops and transition to verification/monitoring.
5. Conduct retrospective review and update incident/change records.
6. Reopen permissions only through authorized workflows; never self-revert containment.

**Emergency authority does not mean skipping audits or exceeding authorized bounds.** When authority is unclear, escalate to designated leads rather than inventing security shortcuts.

### 7.3. Authority Decision Matrix

| Decision Type | Accountable Approver (Illustrative) | Executor | Verification Gate |
| --- | --- | --- | --- |
| Restrict single-application key | SIL/IAM per policy | IAM owner | Security confirms usage drops; SRE confirms service |
| Narrow shared IAM role | SIL + relevant change authority | Cloud/IAM owner | Effective permissions and dependency impact |
| Isolate production workload | SIL/IC + platform authority per playbook | Platform/SRE | Risk path gone; data/state checked |
| Block outbound data export | SIL + data/network owner | Network/Data Platform | Outbound proof, false blocks, source audits |
| Pause CI/CD | SIL + release/IC per risk level | CI owner | No deploys from suspect source; hotfix path intact |
| Fail over from suspect region | IC/Ops, consulting SIL | SRE | Target region/credentials/artifacts trusted |
| Restore permissions post-incident | SIL + service/IAM owner | IAM owner | Reopen gates met; both allow and deny tested |

This table is a **training template**, not a substitute for real delegation rules. Follow additional Security, Privacy/Legal, or change board approvals if policy requires them.

## 8. Auditable Containment Request Template

### 8.1. Minimum Content

```yaml
# Illustrative training schema, not a vendor API.
change_id: "SEC-CHG-0042"
incident_id: "SEC-2026-018"
requested_at_utc: "2026-12-01T02:10:00Z"
requested_by_role: "security-incident-lead"
urgency: "emergency"
observed:
  - "CI principal created new permissions outside known approvals"
  - "Cloud audit logged secret reads from out-of-inventory runtime"
suspected_risk:
  cia: ["confidentiality", "integrity"]
  still_active: "under_investigation"
scope:
  environment: "production"
  principal_ref: "ci-role-reference"
  resources: ["secret-group-b"]
  actions_to_restrict: ["create_privileged_role", "read_sensitive_secret"]
known_dependencies:
  - "CI release workflow"
  - "reporting batch"
proposed_control: "approved-narrow-access-restriction"
alternatives:
  - "revoke-entire-role"
  - "pause-specific-runner"
evidence_refs:
  - "restricted-evidence://SEC-2026-018/EVD-001"
authority:
  approver_role: "security-incident-lead"
  change_owner_role: "iam-platform-owner"
  operations_concurrence: "service-owner"
verification:
  - "Denied: suspect principal cannot perform restricted actions"
  - "Allowed: known-good production workflows remain functional"
  - "Audit: new logs reach independent receiver"
rollback_or_reopen:
  precondition: "security-clearance-and-service-review"
  owner_role: "iam-platform-owner"
review_by_utc: "2026-12-01T03:00:00Z"
```

Paths like `restricted-evidence://...` are **hypothetical references**; never include secrets, emails, customer IDs, or sensitive personal data on broadly visible tickets.

### 8.2. Time-Bound Restrictions vs. Auto-Expiration

Containment restrictions often must remain **until Security verification completes**, never loosening automatically just because a maintenance window ended. Therefore:

- `review_by`: mandatory **re-evaluation milestone** with the owner.
- `expires_at`: used only when the control is judged **safe to auto-expire**.
- `reopen_condition`: explicit gate and approver required to relax permissions.

Never set auto-expiry on a suspected compromised credential revocation merely for ticket convenience. Conversely, a temporary test-group deny might carry an approved expiry if security risk is addressed or compensating controls exist.

## 9. Never Equate "Permission Revoked" With "Access Capability Gone"

Distributed identity systems hold multiple states:

- The root credential is revoked, yet **already issued sessions** remain valid until expiry or provider eviction.
- An account is locked, yet another **trusted service account/role** reaches the same resource.
- A resource policy permits direct reads despite identity policy edits.
- A workload holds **cached tokens** or in-memory secrets.
- A runner/app has an **alternate access path outside the restricted boundary**, e.g., via a proxy or secondary account.
- IAM/control-plane updates take time to propagate; audit feeds also lag.

### 9.1. Proper Verification Steps

1. **Control-plane state:** are policies, roles, trusts, keys, and sessions updated as intended?
2. **Effective authorization:** is the suspect principal actually denied for the **chosen actions/resources** via approved test methods?
3. **Data-plane activity:** do new events or reads/writes still occur after containment?
4. **Alternative paths:** can other principals/sessions/roles/dependencies perform equivalent capabilities?
5. **Telemetry quality:** are logs fresh, covering all accounts/regions, and trustworthy?
6. **Legitimate function:** do valid users and workflows still operate properly?

A "policy updated successfully" message only completes **step 1**. Gather evidence for the remaining steps before declaring "risk contained."

### 9.2. Do Not Generate Destructive Traffic to Test Deny

When verifying authorization, use **approved test principals, fixtures, and permitted scope**, preferring official effective-policy evaluators or controlled read-only probes. Never attempt to export customer data, delete resources, or create real admin grants just to prove denial. If safe direct testing is impossible, document the limitation and rely on audits/policy simulators plus appropriate external checks.

## 10. Layered Containment: Identity, Network, Workload, Data

No single control layer guarantees blocking every path. A defensive strategy combines layers based on evidence and risk.

| Layer | Targets to Restrict | Effectiveness Check | Unintended Risks |
| --- | --- | --- | --- |
| **Identity/credential** | Keys, tokens, roles, accounts, sessions | Post-change usage and auth decisions | Breaks shared services; lingering sessions |
| **Authorization/resource** | Actions on buckets/tables/secrets/APIs | Effective policy and access audits | Blocks backups/analytics or essential writes |
| **Network** | Sources/destinations, segments, egress | Flow logs, approved network probes | Blocks webhooks, DNS, payment providers |
| **Workload/runtime** | Jobs, pods, VMs, processes, task queues | Runtime activity, job state, agent health | Loses in-flight work, volatile evidence, duplicate retries |
| **CI/CD** | Runners, workflows, release credentials | Build/deploy audits, provenance | Blocks hotfixes, leaves partial rollouts |
| **Data/domain** | Operation classes, tenants/cohorts, publish/export | Domain audits and business outcomes | Pending transactions, data inconsistency |
| **Observability** | Shield log pipelines from suspect privileges | Expected source counts, freshness, canaries | Higher logging cost, data leaks if opened too wide |

**Avoid deny-all as a first reflex** when an action/resource-level option is effective. Yet when risk localization fails and high privileges are actively abused, policy may require immediate broad blocking; document that choice with impact and owner.

## 11. Cloud IAM: Restricting Permissions Without Losing Recovery Paths

### 11.1. Four Questions on Effective Permissions

1. **Direct permissions:** which policies attach to the principal and its groups?
2. **Trust permissions:** can it assume roles or federate into other accounts?
3. **Granting permissions:** can the principal create keys/roles, edit policies, or grant privileges to itself/others?
4. **Control-plane permissions:** are logging, backups, encryption keys, registries, identity providers, and account recovery affected?

Specifically inspect **privilege-escalation capabilities**, not just current data-read permissions. A key that has not read any data remains high-risk if it can mint admin roles or credentials.

### 11.2. Designing Scoped Changes

Suppose a reporting role normally needs only to read dataset `reporting-readonly`, yet audits reveal permissions to edit IAM and read sensitive secrets.

Conditional proposal:

- Narrow permissions to the **exact actions and resources needed**.
- Disable suspect credentials/sessions per provider mechanics and verify effectiveness.
- Separate the reporting identity from deployment/admin identities.
- Preserve audited logging, backup, and emergency access paths.
- Stand up a clean identity for legitimate jobs if the suspect role cannot stay active.
- Test both **allowed workflows** and **denied capabilities** with authorization.

Never add new trust exceptions or admin roles to "save" a service without authority; that can expand blast radius mid-containment.

### 11.3. Checking Emergency Admin Paths

When restricting privileged accounts, verify **break-glass** accounts do not share suspect secrets and enforce auditing, authorized approvers, and post-incident revocation. Never create shared, untraceable fallback accounts.

## 12. Kubernetes: Cluster, Namespace, and Service Account Scope

### 12.1. Questions Before Tightening Permissions

- Are signals at the **pod**, **node**, **namespace**, or **control-plane** level?
- Which service account does the pod use; are tokens/role bindings shared across workloads?
- Does it hold permissions to read `Secrets`, spawn privileged workloads, or edit admission/RBAC?
- Which volumes hold persistent data versus ephemeral state lost on replacement?
- Will network controls cut DNS, telemetry, queue brokers, or valid callbacks?
- Will controllers automatically recreate suspect workloads?
- Do replacement pools use trusted images, secrets, nodes, and artifacts?

### 12.2. Narrow RBAC Principle Example

The YAML below **solely illustrates permission minimization** for a service account reading one ConfigMap's status in a specific namespace—not an automated production containment configuration:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reporting
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-runtime-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-config-reader-binding
  namespace: reporting
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: reporting
roleRef:
  kind: Role
  name: report-config-reader
  apiGroup: rbac.authorization.k8s.io
```

This design **does not** grant `list`/`watch`, `Secret` reads, or RBAC edits. However, it does not revoke permissions from **other RoleBindings, ClusterRoleBindings, or identities**; evaluate the service account's global effective permissions. Never apply this manifest as an "incident fix" without verifying what the workload actually needs and which privilege is being abused.

### 12.3. NetworkPolicy Alone Does Not Solve IAM

NetworkPolicy applies per CNI/cluster support and pod traffic scope. Tight egress policies constrain network paths, yet:

- Do not revoke cloud IAM permissions.
- May not cover all control-plane or service-mesh paths as assumed.
- Can break DNS, metrics, certificate checks, or valid dependencies.
- Do not eliminate already-read tokens or secrets.
- Do not guarantee node/host-level traffic is controlled identically to pod traffic.

Test in appropriate staging environments and verify **both blocked and allowed traffic**; in emergencies, apply pre-tested playbooks and monitor impact.

## 13. Data and Tenant Boundaries: Read/Write Access Must Match Purpose

An authorization check bug can return HTTP 200 with **another tenant's data**. That is a confidentiality risk despite green availability SLIs.

### 13.1. Containment Options to Consider

| Threat | Feasible Restriction Scope | Verification |
| --- | --- | --- |
| API route allows cross-tenant reads | Controlled disable/deny on sensitive operations for route/cohort | Synthetic A/B authorization checks with dummy data |
| Service role reads entire dataset needlessly | Narrow resources/columns/operations per policy | Access audits, domain regressions |
| Export endpoint abused | Restrict exports, require quotas/approvals, limit principal scope | Export logs, valid workflows, retries |
| Single tenant suspected compromised | Control related sessions/credentials/operations | Customer impact, identity verification via proper channels |
| Misconfigured object storage policy | Remove public access or unneeded permissions with approval | Effective access, object audits, backup jobs |
| Data pipeline writing corrupted data via suspect account | Pause related write path and reconcile | Source of truth, cutoffs, completeness, correctness |

Do not **lock an entire tenant** solely from an uncontextualized anomaly if risk can be contained more narrowly. However, when unauthorized data access is ongoing and cannot be isolated by account, broader restriction may be needed immediately.

### 13.2. Extra Caution for Financial Operations

Write blocks or consumer pauses can create:

- Payment accepted without order update.
- Duplicate retries lacking idempotency.
- Queue backlogs breaching deadlines.
- Rising DLQs accidentally purged.
- Prolonged pending states causing customers to retry manually.

Reconcile using operation IDs, payment intents, ledger events, source cutoffs, and workflow states. **Never blindly retry everything** without knowing final payment states, and never treat queue depth zero as proof of zero data loss.

## 14. Network Restriction: From Anomalous Destination to Effective Control

### 14.1. Pre-Block Analysis

Increased outbound traffic from a payment worker to a new address might be:

- A valid provider switching endpoints.
- Proxies/CDNs/VPNs changing observed IPs.
- Retries caused by a failing dependency.
- Newly deployed backups or telemetry.
- Risky behavior requiring Security IR verification.

Corroborate **destination class, service account, DNS/TLS metadata, time, volume, change approvals, data classification, and log sources**. Never declare exfiltration from IP geolocation alone.

### 14.2. Controlled Blocking Plan

```text
Observed:
  Production worker shows egress to out-of-inventory destination.

Proposed scope:
  Block security-assessed risky egress paths on the affected workload.
  Do not alter the entire production subnet unless required.

Dependencies to protect:
  DNS, payment providers, queue brokers, telemetry, certificate services.

Verification:
  - Suspect egress path is no longer reachable.
  - Valid payment journeys and callbacks still complete.
  - Flow logs and security audits continue flowing.
  - No equivalent path exists via another identity/workload.

Escalation:
  If evidence shows harmful activity continues, expand containment
  under pre-approved emergency authority and record impact.
```

This is a **planning template**, not specific firewall implementation guidance; live configs depend on organizational topology and playbooks.

## 15. CI/CD and Software Supply Chain: Restricting in the Right Places

When a runner or signing key is suspected abused, "shut down all pipelines" prevents further rollouts yet also blocks safe patches.

### 15.1. Partitioning Change Scope

- Which workflows/repositories/runners show anomalies?
- Which publishing/signing/deploy tokens are involved?
- Which artifacts were built or released during the suspect window?
- Are the registry, build system, image provenance, and approvals trusted?
- Do other workflows share the same service account or secrets?
- Is an **audited emergency patch release path** needed?

### 15.2. Containment and Recovery Options

| Control Level | When Useful | Limitations |
| --- | --- | --- |
| Pause affected runner/job | Risk appears tied to one runtime | Already-issued credentials or artifacts may still be active |
| Restrict principal's publish/deploy rights | Prevent altering running code | May block urgent patches |
| Pause rollout of suspect artifact | Avoid distributing unverified artifacts | Services already running it need separate assessment |
| Audit/rotate signing/registry credentials | Restore trusted supply chain | Must verify attestations and dependent consumers |
| Use trusted emergency release path | Restore controlled hotfix capability | Never bypass approvals and provenance |

Never rebuild on the **suspect runner** and treat the output as clean. Any alternate build path requires Security/Release owner verification and approval.

## 16. Distinction Between Containment and Evidence Preservation

Restricting access can curb new activity while erasing investigative state:

- Revoking sessions can wipe volatile session context.
- Restarting pods/VMs can erase process memory or ephemeral state.
- Editing policies can hinder reconstructing permissions at the time of suspicion.
- Deleting artifacts or runners can lose build/runtime logs.
- Disabling pipelines can stop events useful for behavioral comparison.

Ask the Evidence/Forensics Lead **what must be kept before changing** and **how long safe collection takes**. In severe ongoing threats, **emergency containment may take priority over full evidence capture**; document the choice and what evidence may be lost.

### 16.1. Evidence Provenance

| Field | Example |
| --- | --- |
| Evidence ID | `EVD-0042` |
| Source | Cloud IAM audit, specific account/region |
| Event time | `2026-12-01T02:07:10Z` |
| Collected/received time | `2026-12-01T02:13:00Z` |
| Collection authority | Forensics/Security role per playbook |
| Integrity | Hash/checksum of collected copy where appropriate |
| Storage | Access-controlled, tamper-protected evidence vault |
| Chain of custody | Who collected, copied, viewed/transferred, when, and why |
| Limitations | Delayed logs, sampling, suspect source, clock skew |

**A hash does not prove the upstream source was untampered prior to collection.** Preserve provenance and assess whether sources could have been compromised. Never send dumps, tokens, or customer data over shared chats/tickets.

## 17. Controls and Monitoring Must Be Protected Together

If a suspected exposed credential can edit audit logs or alerting rules, blocking it serves as both containment and observability recovery. Still, never assume logging remains intact after permission edits.

### 17.1. Three-Layer Monitoring

1. **Access-control state:** policies, roles, sessions, and trust relationships truly changed as intended.
2. **Event/audit coverage:** all expected accounts/regions/tenants keep shipping logs on cadence, completely and with integrity checks.
3. **Outcome monitoring:** suspect behavior stopped, legitimate user workflows remain intact, and data stays accurate.

```mermaid
flowchart LR
    A[Approved containment] --> B[Control plane: policy/credential]
    A --> C[Data plane: API and sessions]
    A --> D[Service journeys: SLI/synthetic]
    B --> E[Verify effective restriction]
    C --> E
    D --> F[Verify legitimate availability and correctness]
    G[Audit presence/freshness/completeness] --> E
    G --> F
    E --> H[Security lead clearance or next action]
    F --> I[Ops lead recovery status]
    H --> J[Incident Commander decision]
    I --> J
```

### 17.2. Confusing "No Logs" With "No Activity"

A collector losing heartbeat quiets the security events table. If a key was just revoked simultaneously, it is tempting to claim activity ceased—yet the **measurement pipeline may simply be broken**.

Check `up`/heartbeats/expected source inventory, ingestion lag, third-party audits, IdP, and domain outcomes. When visibility is insufficient, record `UNKNOWN/OBSERVABILITY_DEGRADED` with an owner and alternate verification plan; never mark "contained" with false certainty.

### 17.3. Telemetry Alert Example With Dedicated Checks

```promql
# Illustrative example: audit source requires continuous heartbeat.
time() -
security_audit_heartbeat_timestamp_seconds{
  environment="production",
  source="cloud-audit"
} > 300
```

```promql
# Supplemental check for complete absence of samples over 10 minutes.
absent_over_time(
  security_audit_heartbeat_timestamp_seconds{
    environment="production",
    source="cloud-audit"
  }[10m]
)
```

A single source-wide `absent_over_time` misses one dark region while others keep reporting. Maintain expected inventory and check per group. Thresholds are illustrative; production rules depend on log cadence, retention, and acceptable lag.

## 18. Control Change Plan: Prepare, Execute, Monitor, Re-Evaluate

### 18.1. Four Phases

**A. Conditional Preparation**

- Lock signals, risk, and containment goals.
- Narrow scope by principal/action/resource/session/failure domain.
- Verify owners, approvals, and evidence to preserve.
- Define expected-denied and expected-allowed flows.
- Set thresholds to halt or expand containment.
- Prepare state reconciliation, safe rollback/fallback, and backup comms.

**B. Controlled Execution**

- Authorized executor follows runbook/approved change.
- Log timestamps, change ID, sanitized policy diff, and executor.
- Verify the change actually took effect in the control plane.
- If payments/data are immediately affected, coordinate with domain owners on in-flight work.

**C. Post-Restriction Monitoring**

- Security verifies suspicious activity ceased across trusted sources.
- SRE verifies SLIs, synthetics, and backlogs by cohort.
- IAM/Platform checks equivalent sessions/roles/credentials.
- Evidence Lead confirms log and evidence status.
- IC updates status and decides whether to hold, expand, or adjust.

**D. Re-Evaluation**

- If risk persists, expand containment or shift strategy per authority.
- If service degradation is unacceptable, find another valid path **without relaxing dangerous permissions**.
- If suspicion is legitimately explained, Security defines reopening conditions or replaces with tighter permission design.
- Record lessons, action items, and drills.

### 18.2. Pre- and Post-Change Decision Gates

| Gate | Pre-Change | Post-Change |
| --- | --- | --- |
| **Authorization** | Proper approval for exact scope? | Audit confirms who did what |
| **Threat** | Which harmful capability needs blocking? | Is that capability truly gone? |
| **Service** | Which valid workflows depend on this privilege? | Do workflows still operate properly? |
| **Data** | Pending items/replication/backups affected? | No missing/duplicate/corrupted data? |
| **Evidence** | What must be captured beforehand? | Evidence and gaps documented? |
| **Telemetry** | Are measurement sources trustworthy? | Fresh logs and working alert delivery? |
| **Rollback** | Fallback plan without reopening risk? | How is permission reopening governed? |

## 19. SLOs, RTO/RPO, and the Price of a Restriction Measure

### 19.1. Do Not Use Green SLOs to Delay Containment

A credential able to read customer data may be actively abused while APIs return HTTP 200. Confidentiality can suffer despite meeting availability and latency targets. For data/permission risks, severity cannot be decided from HTTP 5xx rates alone.

### 19.2. Do Not Ignore Users During Containment

Conversely, overly broad restrictions can trigger outages leaving thousands of transactions pending. Document:

- Affected journeys.
- Operations/transactions **at risk**, separated from confirmed failures.
- Processing deadlines for batches/webhooks/payments.
- Retry/idempotency, data consistency, queues, and DLQs.
- Safe workarounds, tested failovers, and support channels.

If **Recovery Time Objective (RTO)** must be breached because no clean safe path exists yet, the IC coordinates with business owners and Security to explain trade-offs and log policy-compliant risk acceptance. **RTO is a recovery goal, not authorization to restore uncleared permissions.**

### 19.3. Quantitative Example

Suppose restricting a shared role prevents an invoice worker from finishing jobs for 20 minutes. Baseline is 50 invoices/minute while ingress continues at the same rate:

\[
50\times20=1{,}000
\]

Up to **roughly 1,000 invoices need tracking in the window**, under the simple assumption of no failover or alternate processing. That does not mean 1,000 invoices are lost or duplicated. Use ledgers, operation IDs, state machines, and sources of truth to measure true pending counts, reconcile, and replay safely.

If 60 invoices cleared through a backup worker, the ideal-count unfinished set is \(1{,}000-60=940\), valid only when both sets share the same cohort/cutoff and have no duplicate operation IDs. Real data may require filtering retries and late-arriving records.

## 20. Special Scenarios: Restricting Permissions While Resources Are Active

### 20.1. Services Executing Live Transactions

If a worker holds in-flight operations, restricting credentials can interrupt commits. Prior to action, when **safe time allows**, check:

- Which stage transactions reached: received, authorized, settled, published, acknowledged?
- Do checkpoints or durable ledgers exist?
- Do retries use proper idempotency keys and timeouts?
- If consumers stop, will brokers redeliver and with what effect?
- Can we pause **new job intake** and process existing jobs under another valid permission?
- Is there volatile/security evidence to preserve?
- Could harmful behavior continue while waiting?

Never use "let it finish draining" to stall containment when Security assesses high ongoing risk; accepting impact and reconciling afterward may be required.

### 20.2. Backup and Recovery Dependencies

If a restricted role also grants backup or KMS permissions, consequences may be invisible in minute one yet surface during restore. Check **backup/restore capability and data integrity** after applying controls, and never reopen permissions merely to "keep backups green" if security risk remains.

### 20.3. Single Points of Failure

A shared service account, identity provider, network segment, or resource policy across systems turns containment into a **single point of failure**. In postmortems, prioritize splitting identities/tenants, enforcing least privilege, reducing coupling, and testing credential revocation in safe environments.

## 21. Case Study A: Suspected Payment Credential Abuse

### 21.1. Hypothetical Background

A payment system uses service account `payments-automation` to process callbacks, read secrets for provider B, and run reconciliation batches. Cloud audits show it changed trust policies and read a secret group outside approved scope. Checkout keeps running; short-term SLIs stay green. All timestamps and numbers below **are hypothetical training data**.

| UTC Milestone | Observation | Decision or Unknown |
| --- | --- | --- |
| **09:00** | Checkout baseline: 2,000 transactions/10 min, completion meets target | Initial business baseline |
| **09:04** | Audit logs role trust policy edited outside change window | Must verify actor and effective permissions |
| **09:06** | Principal reads sensitive secret group unrelated to standard job | High security risk; do not conclude data leak yet |
| **09:08** | Correlated alert hits Security triage with audit references | `detected_at` per policy; retain sources |
| **09:10** | Security ACKs, pages Payments SRE/IAM owner | Two coordinated workstreams |
| **09:12** | Ops sees role shared by callbacks and invoice batch | Avoid uncontrolled broad revocation |
| **09:14** | SIL/IC assess activity may still be ongoing | Weigh emergency restriction under authority |
| **09:16** | Role review shows role-creation and out-of-purpose secret read rights | Select actions/resources to block |
| **09:18** | Security and IAM owner approve restriction by principal/action/resource and review sessions | Log change, evidence, and owner |
| **09:22** | Effective restriction verified; audits remain fresh | Do not rely solely on "policy applied" |
| **09:25** | Provider B synthetic callbacks pass; invoice batch throughput drops | Separate business impact requiring handling |
| **09:32** | Invoice batch moved to a verified least-privilege identity | Do not relax suspect credential |
| **09:45** | Audits show no further suspect activity in checked scope | Containment verified within scope |
| **10:05** | Reconciliation clears pending transactions and related data | Evidence-backed service recovery |
| **Later** | Security continues evaluating credentials, artifacts, and data | Do not declare full investigation complete |

### 21.2. Comparing Three Approaches

**Option A — Lock the entire production account:** Quickly reduces risk yet brings high risk of outage, broken backups/telemetry, and collateral impact on unrelated services. If the role threatens uncontrollable lateral spread and harm is severe, this can still be the right emergency call.

**Option B — Change password only while keeping active sessions/roles:** May fail to block access keys, role assumptions, or issued sessions depending on mechanics. Never treat as complete containment without checking effective rights.

**Option C — Scoped restriction, indirect permission review, and clean-identity recovery for valid flows:** Shrinks containment blast radius, preserving business-critical rights while blocking harmful capabilities. Requires proving coverage and zero equivalent paths; if insufficient, expand containment.

### 21.3. Desired Outcomes

- Suspect IAM/secret actions can no longer execute within targeted scope.
- Related sessions, credentials, and trust relationships assessed.
- Synthetic payment callbacks and domain outcomes pass.
- Invoice backlog reconciled with zero duplicate retries/charges in verified scope.
- Fresh audits including sources outside the same failure domain where feasible.
- Evidence and decision logs stored; investigation/notifications have owners.

### 21.4. Systemic Flaws to Put in the Postmortem

- Shared account created oversized blast radius.
- Inadequate credential dependency inventory forced manual discovery.
- No controlled revocation tests in staging.
- SLIs clearly failed to measure confidentiality.
- IAM alert rules lacked change-approval linkage or owners.
- Missing expected audit sources made "no bad logs" misleading.
- Permission reopening lacked security clearance and deny/allow tests.

Never blame on-call responders for decisions made under missing data; focus on improving controls and conditions for next time.

## 22. Case Study B: Network Containment Breaking One Region

### 22.1. Hypothetical Background

Runtime detection spots anomalous egress from cluster `region-c`. On-call networking proposes blocking all cluster egress. Yet the region relies on egress for partner callbacks and workload DNS; blanket blocking could stall transaction completion.

| UTC Milestone | Signal | Coordinated Action |
| --- | --- | --- |
| **14:00** | Runtime alert and network flow anomaly on a pod group | Record principal, destination class, evidence |
| **14:03** | Security checks threat context; not all pods proven affected | Do not conclude whole region is compromised |
| **14:05** | Ops flags DNS, payment callbacks, queue brokers depend on egress | Assess containment blast radius |
| **14:07** | IC convenes SIL, Platform/Network, and Payments owner | Set severity/risk and action authority |
| **14:10** | Evidence of ongoing risk on a specific service account | Restrict related permissions and paths if effective |
| **14:13** | Workload-scoped restriction approved with fallback on failure | Maintain external verification paths |
| **14:17** | Risky egress gone in scope; regional API synthetics pass | Initial Security/Service check |
| **14:20** | Provider B callbacks partially fail due to network policy change | Open unintended-impact track |
| **14:23** | Ops tunes policy with specific approved exception without reopening risky path | Record rationale and owner |
| **14:32** | Provider B synthetics and domain completion recover | Do not forget pending transactions |
| **15:00** | Pending items reconciled and full security audits checked in scope | Transition to monitoring/recovery |

### 22.2. Lessons

- A network control can **block legitimate traffic** even when rules appear to target only "external" flows.
- Internal synthetics do not replace E2E synthetics hitting real providers and DNS/TLS.
- Exceptions must be **narrow, reviewed, and approved**—never apply allow-all for fast recovery.
- Under high risk when narrow blocks fail, blocking an entire cluster can be the right call; log impact and run user protection plans.
- Data sent/read prior to containment cannot be "recalled" merely by blocking egress; investigation and obligations can still continue.

## 23. Impact Severity and Information in Incident Command

### 23.1. Severity Must Weigh Both Security and Operational Consequences

Abuse of data-read privileges can be critical even with one user and zero 5xxs. A restriction causing a regional outage raises operational severity even after security risk is blocked.

IC should track at least:

- **CIA risk:** confidentiality, integrity, availability.
- **Current threat:** ongoing activity or purely historical signs?
- **Potential/confirmed scope:** identities, data, tenants, services, regions.
- **Service impact:** SLIs, synthetics, pending operations, deadlines.
- **Reversibility:** difficulty of recovery if data leaked or was corrupted.
- **Confidence:** observed, suspected, confirmed, unknown.
- **Visibility:** are logs/alerting trustworthy or missing?

Apply the **organization's severity policy** from there, never hardcoding severity from notification counts.

### 23.2. Internal Update Template

```text
Incident ID: SEC-2026-018
Detected: [UTC, source, and reference]
Risk: [confidentiality/integrity/availability; current/unknown]
Observed:
- [Evidence-backed principal/action/resource/outcome]
- [Confirmed scope and potential exposure]

Containment:
- [Approved change, executor, timestamp]
- [Verified effective deny scope]
- [Equivalent paths/sessions still under check]

Service impact:
- [SLIs/synthetics, pending items, data correctness, monitoring coverage]
- [Safe workaround or recovery path]

Unknown:
- [Data accessed, other accounts/regions, clock/telemetry gaps]

Decisions / next:
- [Security check owner, service check owner, review milestone]
Next update: [UTC/offset]
```

### 23.3. External Communications

Never declare a data leak solely from a credential alert, nor claim "no leak" because of HTTP 200. Customer/partner messaging is approved by authorized personnel coordinating Security, Privacy/Legal, and Communications. Focus on **verified impact, protective measures, safe user guidance, and update cadence**; avoid leaking secrets, personal data, or details increasing risk.

## 24. Confirming Containment and Recovery Effectiveness

### 24.1. Post-Change Checklist

| Axis | What Must Be Verified | Evidence |
| --- | --- | --- |
| **Control state** | Policies/credentials/sessions match intended state | Audit/config snapshot, effective permission view |
| **Threat blocked** | Suspected capability can no longer execute in scope | Authorized deny tests, fresh access audits |
| **Equivalent paths** | No other trusts/credentials reopen that capability in scope | Role/session graph, credential inventory |
| **Audit integrity** | Fresh logs across all sources/regions and active paging | Collector health, expected inventory, independent canaries |
| **Legitimate access** | Valid workflows still work under least privilege | Synthetics/controlled access tests |
| **User outcome** | SLIs/SLOs, E2E completion, and correctness pass | Domain metrics, RUM, synthetics, reconciliation |
| **Residual work** | Backlogs, retries, pending data, customer support owned | Ledgers, DLQs, tickets, job statuses |
| **Evidence** | Evidence and action logs have provenance and access controls | Evidence manifests, change/decision records |
| **Security clearance** | Authorized person concurs on holding/tuning/relaxing permissions | SIL decision and verified scope |
| **Recovery decision** | IC/Operations confirm service criteria met | Timeline, recovery gates |

### 24.2. Timestamps That Must Not Overwrite One Another

- `restriction_requested_at`: when the change was proposed.
- `restriction_approved_at`: when authorized approval was granted.
- `restriction_applied_at`: when config was executed.
- `restriction_effective_at`: when permissions were verified actually restricted.
- `security_activity_contained_at`: when risky behavior was controlled in verified scope.
- `service_impact_ended_at`: when users stopped seeing new errors.
- `residual_cleared_at`: when lingering jobs/transactions/corrupted data were cleared.
- `restriction_reviewed_at`: when the decision to hold/relax/adjust containment was reviewed.
- `incident_closed_at`: when IC closed per policy.

These timestamps may differ and need not follow the same order across every incident type. Never substitute "alert resolved" for containment effectiveness.

## 25. Relaxing Permissions Back: Also Requires Approval

When a restriction degrades service, pressure to reopen permissions runs high. Yet rolling back containment is a **new security change**, not an automatic technical undo.

### 25.1. Reopening Conditions

1. Security assessed **root risk and scope** sufficiently to decide.
2. Suspect principals/credentials/sessions and trust paths are no longer in uncontrolled abuse status.
3. A **least-privilege** design exists, rather than merely restoring old admin policies.
4. Data owner assessed data correctness and related sensitive access risks.
5. Operations proved which permissions workflows need and provided valid tests.
6. Audits/alerting cover scope with assigned post-reopening monitoring owners.
7. Authorized approver signs off, recording change and timestamp.
8. Rapid re-tightening plan exists if anomalous behavior recurs.

### 25.2. Temporary Does Not Mean "Ownerless"

A temporary permission exception requires:

| Field | Meaning |
| --- | --- |
| `requestor` | Who proposed relaxing permissions |
| `approver` | Who is authorized to approve |
| `business_justification` | Required function and deadline |
| `scope` | Principal/action/resource/environment |
| `start_at` / `review_by` | Effective window and re-evaluation time |
| `expiry_policy` | Auto-expiry only when safe and approved |
| `monitoring` | Audits/SLIs and re-tightening triggers |
| `owner` | Person responsible for revocation and follow-up review |

Never keep indefinite allowlist exceptions just because "the outage is over." Post-incident, review emergency grants and delete/narrow them per policy.

## 26. Metrics for Measuring Scope-Restriction Effectiveness

Good containment cannot be measured solely by how many roles were locked. Track metrics in both directions:

| Metric | Question |
| --- | --- |
| **Time to authorized containment** | How long from detection to control approval/execution? |
| **Time to effective restriction** | Post-apply, how long to verify suspected capability is blocked? |
| **Coverage of risky access paths** | How many equivalent roles/sessions/credentials were evaluated? |
| **False block impact** | How many legitimate workflows were unexpectedly blocked? |
| **Containment-induced availability impact** | Duration and failed transactions caused by controls? |
| **Residual access exceptions** | How many temporary grants remain, with clear owners and expiry/review? |
| **Audit/source coverage** | Are logs/monitoring complete across relevant accounts/regions? |
| **Security re-escalation count** | Were new risky paths found outside initial scope? |
| **Decision traceability** | Are approver, scope, evidence, rollback, and verification recorded? |
| **Time to safe recovery** | When did user journeys and correctness pass post-containment? |

### 26.1. Bounded Example of Calculating False-Block Rate

In a staging drill, out of 200 **approved valid test requests**, 8 were unexpectedly denied by the new policy. The false-block rate in **this test set**:

\[
\frac{8}{200}\times100\%=4\%
\]

This figure does not automatically extrapolate to 4% of production users blocked. Staging sets, distributions, tokens, and caches differ; examine cohorts, traffic, and test procedures. If one of those 8 requests was a mission-critical backup restore, actual risk outweighs a bare percentage.

Likewise, 0 false blocks does not prove the policy blocked unauthorized access; independent **deny** testing is required.

## 27. Exercise: Restricting Permissions Without Locking the Whole System

### 27.1. Hypothetical Background

A production cloud runs `checkout`, `inventory`, and `reporting`. Service account `automation-prod` is shared by all three. At 16:00 UTC:

| ID | Evidence | Context |
| --- | --- | --- |
| **A** | Cloud audit: account role gained credential-creation privilege at 15:48 | No matching change approval visible |
| **B** | Identity log: session used account from out-of-inventory runner | Could be valid new runner or leaked key |
| **C** | Secret audit: account read 12 secrets; 5 outside reporting's list | Need to check if an authorized emergency job |
| **D** | Checkout SLI 99.95%, inventory API healthy | Does not prove confidentiality safe |
| **E** | Reporting job with 300 records running, deadline 16:20 | Broad account revoke risks pending job |
| **F** | Region-b audit collector lost heartbeat for 5 minutes | Blind spot; external check needed |
| **G** | IAM owner confirms 3 workloads share account; identities can be split | Enables containment and recovery options |
| **H** | Security alerted at 16:00, SRE ACK 16:03, IC declared 16:06 | Timestamps must stay distinct |

**Tasks:**

1. Classify `observed`, `suspected`, `confirmed`, and `unknown`.
2. Build an **observed scope / potential exposure / containment scope** table for the account and three services.
3. Propose two containment options differing in scope; state criteria for choosing each.
4. Identify who approves, executes, verifies effectiveness, and owns residual data.
5. List evidence sources to preserve pre-action if safe time permits.
6. Design **expected deny** and **expected allow** checks without corrupting live data.
7. If broad revocation leaves 300 reporting records pending, describe safe reconciliation and recovery.
8. Write a status update template for IC including confidence levels and timestamps.
9. Propose how to track `region-b` audits while the collector lacks heartbeats.
10. Suggest three post-incident improvements and one drill scenario.

### 27.2. Suggested Solutions

**Question 1:** A–C are related, suspicious audit/identity events; D is availability data that does not refute abuse; E is business dependency; F is degraded observability. Credential theft or data exfiltration is not yet confirmed; unknowns include runner approval, active sessions, missing `region-b` events, and equivalent permissions.

**Question 2:** Observed scope covers roles/secrets and sessions logged in A–C; potential exposure covers all resources the account can technically reach, especially linked trusts and sessions; containment scope must align with policy and effective enforcement. Never conclude checkout/inventory are compromised solely due to the shared account.

**Question 3:**

- *Narrow option:* block credential creation and out-of-purpose secret reads, review equivalent sessions/roles, move reporting to a clean identity. Choose only if Security assesses harmful capability is severed and audits suffice to verify.
- *Broad option:* revoke the entire account/sessions and pause related jobs if ongoing risk is high or narrow containment cannot be assured. Accept service impact with a reconciliation plan.
- Which fits depends on **ongoing harm level, evidence reliability, control effectiveness, and decision authority**, not a fixed rule.

**Question 4:** SIL approves risk/controls per policy, IAM owner evaluates and executes, SRE maps dependencies and restores services, data owner reconciles reporting, Evidence Lead preserves evidence, IC aligns severity and status. Emergency authority applies only within pre-delegated scope.

**Question 5:** Save IAM/IdP/secret audit source refs, role diffs, token/session issuance, runner inventory, change records, workflows/provenance, collector health, and business outcomes. Collect per playbook with access controls and auditing; never copy raw secrets.

**Question 6:** Use authorized test principals and resources confirming blocked actions return deny and valid actions return allow; use audit/policy simulators if safe direct testing is impossible. Confirm fresh logs covering both `region-a` and `region-b`.

**Question 7:** Do not clear queues or blindly retry. Reconcile 300 records by business IDs, commit status, cutoffs, and idempotency; continue via an approved clean identity, assessing deadlines and notifying if delayed.

**Question 8:** Record detected 16:00, SRE ACK 16:03, declared 16:06; observed IAM/secret changes, suspected credential misuse, unverified leak; checked/unchecked scope, approved actions, owners, and next update.

**Question 9:** Mark `UNKNOWN` for `region-b`, check expected sources/ingestion lag and independent cloud/IdP audits, assign collector recovery owner. Never declare "activity stopped" while the target region's log source is silent.

**Question 10:** Split service accounts, test revoke/rotation alongside dependency maps, strengthen IAM approval guards and audit coverage; stage a drill where "shared role suspected exposed right at reporting deadline while one region's monitoring drops."

### 27.3. Practice Grading Rubric

| Competency | Needs Improvement | Meets Expectations |
| --- | --- | --- |
| Scope | Lock everything or do nothing by gut feel | Compares observed/potential/containment and equivalent paths |
| Authority | "Whoever has CLI access does it" | Clear proposer, approver, executor, verifier |
| Security | Checks only that policy updated | Verifies effective deny, other sessions/roles, complete audits |
| Reliability | Looks only at HTTP 200 | Synthetics, domain outcomes, pending items, and backups |
| Evidence | Omits timestamps/sources | References, provenance, timeline, chain of custody per policy |
| Communications | Claims breach or safety without evidence | Separates observed/suspected/unknown, scope, and update cadence |
| Reopen | Re-relaxes permissions on service error | Security clearance, least privilege, approval, and monitoring |

## 28. Runbook: Restricting Access Through Approved Procedures

```text
TRIGGER
- Credentials, identity, IAM, secrets, data access, workloads, or CI/CD
  show out-of-policy signals with ongoing risk.
- Security IR requires containment where production services have dependencies.
- Need to expand or relax permissions following a containment control.

INTAKE
1. Record event_time, received_at, detected_at, source/evidence IDs.
2. Record observed/suspected/confirmed/unknown, CIA risk, and urgency.
3. Identify principal/action/resource/session/environment/failure domain.
4. Page Security IR, IAM/Platform, Ops, Data, and IC per policy.

SCOPE & AUTHORIZE
5. Map observed scope, potential exposure, dependencies, containment scope.
6. Inspect trust graph, active credentials/sessions, indirect permissions.
7. Propose effective narrow option and broader fallback if risk escalates.
8. Assess impact on SLIs, queues, backups, data integrity, release paths.
9. Ask Forensics what evidence to keep pre-action if safe.
10. Identify approver, executor, change ID, fallback, and review time.
11. If urgent risk: invoke authorized emergency authority/playbook.

EXECUTE
12. Apply permission restriction per approved scope.
13. Never delete data, disable audits, or mint new admin grants for speed.
14. Log timestamps, sanitized policy diff, executor, and outcome.

VERIFY
15. Confirm policies/roles/sessions changed as intended.
16. Verify effective deny on risky actions/resources.
17. Check equivalent paths via other roles/tokens/trusts.
18. Verify audit sources are fresh, multi-region, and delivering alerts.
19. Verify expected allow on valid journeys/synthetics/domains.
20. Reconcile pending/retry/backlogs, integrity, and correctness.

REVIEW & RECOVER
21. SIL assesses contained/unknown state and new risks.
22. Ops assesses service restored; data owner confirms residuals.
23. If reopening needed: risk clearance + approval + least privilege.
24. Log security_contained_at, impact_ended_at,
    residual_cleared_at, control_reviewed_at separately.
25. Issue internal/external updates approved per policy.

LEARN
26. Blameless postmortem: dependencies, scope, authority, telemetry.
27. Assign action items and drill verifiable revoke/deny/rollback.
```

## 29. Operational Readiness Checklist

- [ ] Criteria trigger Security IR even while SLOs and HTTP latency remain green.
- [ ] On-call directory covers SIL, IC, IAM, SRE, data owner, and evidence lead.
- [ ] Standard and emergency approvals have delegation, audits, and fallbacks.
- [ ] Inventory tracks service accounts, credentials, sessions, and resource owners.
- [ ] Dependency graph links IAM/secrets/CI/network/backups to user impacts.
- [ ] Incident intake separates observed scope, potential exposure, confirmed impact, and containment scope.
- [ ] Containment measures target action/resource/principal/session where feasible.
- [ ] Narrow restrictions used only after assessing indirect rights and real enforcement.
- [ ] Stronger fallback ready when ongoing risk cannot be narrowly contained.
- [ ] Team understands limits of key revocation, token/session caches, and trust policies.
- [ ] Expected deny can be tested without destructively touching real data.
- [ ] Expected allow and E2E synthetics verify legitimate workflows.
- [ ] Trustworthy audit sources verify absence/freshness/completeness.
- [ ] Independent log path exists if accounts/collectors/alert routers are suspect.
- [ ] Every action carries change ID, approver, executor, timestamp, risk, and verification.
- [ ] Team knows how to preserve evidence before destructive changes when safe.
- [ ] Secrets, PII, and sensitive dumps are banned from notifications and shared chats.
- [ ] Worker/DB/queue containment evaluates idempotency, checkpoints, and pending state.
- [ ] Trusted emergency patch release path exists when CI/CD is paused.
- [ ] Recovery never auto-restores old roles/permissions without security clearance.
- [ ] Temporary exceptions carry owners, scopes, and appropriate review/expiry policies.
- [ ] Incident closure requires effective security controls, service SLIs, data correctness, and owned residuals.
- [ ] Communications separate observed/suspected/confirmed/unknown and identify approvers.
- [ ] Postmortems measure both security efficacy, false-block impact, and detection gaps.
- [ ] Drilled a shared-credential leak scenario and a containment-induced network outage.

## 30. Key Takeaways

**Proper access restriction is not locking as much as possible; it is blocking harmful capability with controlled scope, approval authority, evidence, and business impact.** Revoking one credential does not guarantee all sessions and trust paths are closed; updating a policy does not prove valid users still succeed; clearing dashboard alerts can simply mean lost telemetry. Separate **observed scope, potential exposure, confirmed impact, and containment scope**, then apply effective measures approved by authorized leads. Incident Command aligns Security IR, IAM/Platform, SRE, Data Owners, and Forensics to curb risk, preserve appropriate evidence, and recover services/data. **Every decision to relax permissions again likewise requires security clearance, least-privilege checks, and post-reopening monitoring.** Close only when access controls are verified, user journeys pass, residual data has owners, and investigative blind spots are transparently managed.
