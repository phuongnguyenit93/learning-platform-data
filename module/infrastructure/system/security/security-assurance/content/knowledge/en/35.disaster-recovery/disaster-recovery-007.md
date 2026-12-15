# Recovery Runbook: Executable, Measurable, and Verifiable Recovery Procedures

## 1. Learning Objectives

After this lesson, learners can:

- Explain a **recovery runbook** in **disaster recovery (DR)**, distinguishing it from a business continuity plan, disaster recovery plan, incident response playbook, and standard operating procedures.
- Translate **Business Impact Analysis (BIA)** outputs, **RTO/RPO** objectives, and dependency maps into recovery steps with **accountable owners, preconditions, approval authority, completion criteria, and branch plans**.
- Design runbooks for region loss, database corruption, ransomware, or inaccessible identity/control planes; weighing failover, rebuild, restore, degraded mode, and failback.
- Prove post-recovery data is **sufficiently fresh, consistent, intact, and accessible only by authorized identities** rather than relying solely on "service running" status.
- Build **security gates**, evidence protection mechanisms, audit trails, periodic testing, and procedures for handling failed actions or conditions diverging from assumptions.
- Evaluate exercise outcomes via measurements of time, data loss, minimum service, and security control assurance; tracking findings until retest evidence is obtained.

This lesson belongs to the **Disaster recovery** chapter in `SECURITY_SECURITY_ASSURANCE`. The service aims to establish **evidence-based** evaluation that systems meet security objectives—from risk analysis, requirements, and security controls to testing, auditing, and remediation. Thus, a runbook must not only help operations "get the system back up," but also generate a trail sufficient to prove **the business service recovered to the right state and security boundaries remain intact**.

## 2. What Is a Recovery Runbook?

A **recovery runbook** is a structured operational document—often paired with automation—guiding an authorized team to restore **a specific system, service, or business function** during a disruption exceeding normal operating conditions.

A runbook may cover:

1. When is it activated, and who holds decision authority?
2. What are the incident scenario, system scope, and assumptions?
3. To what minimum level must the service recover, and by what deadline?
4. Which dependencies and access permissions must work first?
5. What are the recovery steps, ordering, verification checkpoints, and error-handling actions?
6. How are data, access permissions, logs, and connectivity confirmed accurate?
7. When is traffic reopened, normal operation resumed, failback started, or DR closed?
8. What evidence must be preserved for post-incident or post-exercise review?

### 2.1. Distinguishing Related Documents

| Document | Primary Question | Example |
|---|---|---|
| **Business Continuity Plan (BCP)** | How does the business continue delivering minimum capabilities during disruption? | Manual workflows or restricted payment functionality |
| **Business Impact Analysis (BIA)** | What impact does disruption cause, and what are priorities and time targets? | Checkout 60-minute RTO, 5-minute RPO |
| **Disaster Recovery Plan (DRP)** | What are the technology recovery strategy, organization, resources, and DR scenarios? | Failover to standby region and data restore |
| **Recovery runbook** | Which team executes which steps, under what conditions/order, and how are results verified? | Traffic switchover and order database reconciliation procedure |
| **Incident response playbook** | How are compromises detected, analyzed, contained, eradicated, and investigated? | Revoking leaked credentials, preserving forensic evidence |
| **Standard operating procedure** | How are recurring tasks executed under normal conditions? | Rolling restarts on a healthy system |
| **Architecture/dependency map** | Which resources, identities, data, and partners does the service depend on? | Checkout → database → KMS; checkout → payment gateway |

Runbooks must align with the DRP and BIA, yet never punt actionable steps with "see DRP." On-call engineers during an incident must identify the **exact action, exact asset, approver, and expected output** even when regular management infrastructure is disrupted.

### 2.2. "Recovered" Has Multiple Tiers

A runbook must state the recovery target clearly:

- **Infrastructure available:** machines, networks, clusters, or databases have booted.
- **Application available:** endpoints respond and basic dependencies are connected.
- **Business function restored:** users can execute critical workflows; data is accurate.
- **Minimum service restored:** minimum functional tier approved by the BIA, potentially still restricted.
- **Full service restored:** normal capacity and full scope restored after verification.

For example, HTTP 200 from a health endpoint is **insufficient** to prove orders persist durably, payments are not double-processed, or personal data protections are restored. Runbooks require **business verification**, not just infrastructure checks.

## 3. Building Runbooks from Risk, BIA, and Recovery Objectives

A sound recovery document starts with the **business service to protect**, not a list of commands.

### 3.1. Defining Measurable Objectives

| Metric | Meaning | What Must Be Measured and Recorded |
|---|---|---|
| **RTO – Recovery Time Objective** | Maximum target time to restore functionality to a defined level | Disruption start milestone and actual verified functional milestone |
| **RPO – Recovery Point Objective** | Maximum acceptable data loss, measured in time | Committed transaction timestamp and consistent recovery point |
| **MTPD/MAO** | Maximum disruption threshold tolerable per BIA methodology | Risk when exceeding threshold, escalation criteria |
| **Minimum service level** | Minimum functionality or throughput required in DR | User journeys, permitted operations, capacity, and limits |
| **Security recovery criteria** | Mandatory controls before reopening systems | IAM, encryption, auditing, network policies, clean data |
| **Reconciliation objective** | How in-flight transactions and ambiguous states are reconciled | Reconciliation tables, record counts, idempotency, and sign-off |

These figures are approved **targets**. Do not log "RTO met" merely because a drill finished under the deadline if the test excluded decision time, identity prep, data restoration, and security checks.

### 3.2. Hypothetical Example

An ordering system has BIA-approved targets:

| Service / Function | RTO | RPO | Minimum Service in DR |
|---|---:|---:|---|
| Order intake | 60 minutes | 5 minutes | Orders durably persisted with traceable IDs |
| Order status lookup | 4 hours | 30 minutes | Returns latest data with timestamp label |
| Refund approval | 2 hours | 5 minutes | Safely queues requests without auto-disbursing when state is uncertain |
| Management reporting | 24 hours | 24 hours | Uses latest reconciled snapshot |

**Critical assumption:** if the external payment gateway is unavailable, business policy may allow accepting **orders pending payment** while prohibiting recording **payment succeeded**. The runbook must distinguish business outcomes and guarantee idempotency so retries do not double-charge.

### 3.3. Critical Path and Real Time

Recovery duration can include: detection, DR declaration, approvals, gaining access, provisioning dependencies, data restore, traffic shift, business validation, and security checks. Counting only **database restore time** is insufficient.

Some steps can run in parallel if **preconditions** are met, avoiding two teams altering the same resource or making conflicting decisions. Actual RTO must be measured using explicit start/end conventions while disclosing any parts excluded from the test.

## 4. Scenario Classification: One Runbook Does Not Fit Every Disaster

| Scenario | Are Assets Likely Still Trusted? | Strategy to Consider | Risk of Using the Wrong Runbook |
|---|---|---|---|
| Availability zone loss | Usually trusted absent compromise | Shift workloads, capacity, and network paths | Recovery zone lacks resources |
| Region loss | May depend on global services and replication | Cross-region failover, data reconciliation | Misses RPO or loses control plane |
| Database corruption | Data integrity is suspect | Point-in-time restore, safe replay | Restores tampered state |
| Ransomware/compromise | Part or entire trust boundary may be lost | Contain, investigate, eradicate, clean rebuild then recover | Brings malware/leaked credentials to DR site |
| Cloud credential leak | System may still run, yet privileges are untrusted | Revoke rights, rotate, audit, clean control-plane path | Attackers destroy the recovery region too |
| SaaS/IdP/DNS outage | Application infra may remain healthy | Degraded mode, alternate provider, break-glass | Unable to log in/administer or reroute |
| Data-center power/network outage | Hardware and links unavailable | Switch locations, carriers, alternate access | Unidentified shared network links |

**Critical rule:** when compromise is suspected, **never automatically sync data or credentials from a suspect environment to a clean one**. Coordinate with incident response to assess compromise timing, evidence preservation, trusted backup sources, and recovery authorization conditions.

## 5. Trust Boundaries and Dependencies That Must Appear in Runbooks

A two-region plan can still fail if both regions rely on a single identity provider, key manager, DNS, artifact registry, or approval system.

```mermaid
flowchart TB
    B["Business service: checkout"] --> E["Edge / DNS / Load Balancer"]
    B --> A["Application workloads"]
    B --> D["Orders database"]
    A --> I["Workload identity / IAM"]
    A --> Q["Message broker"]
    D --> K["KMS / Encryption keys"]
    D --> R["Replica / Backup / Restore"]
    E --> N["Network connectivity"]
    R --> C["Cloud control plane / DR permissions"]
    C --> ID["Admin identity / Break-glass"]
    B --> G["Security monitoring / Audit"]
    B --> P["External payment provider"]
```

*This is an illustrative dependency diagram.* Arrows indicate the service or recovery step needs another component; they do not imply every component must run synchronously on every normal request.

### 5.1. Distinguishing Runtime vs. Recovery Dependencies

- **Runtime dependencies:** databases, service identities, network routes, or payment gateways needed to serve transactions.
- **Startup dependencies:** registries, DNS, secret managers, or schedulers needed when workloads restart.
- **Recovery-only dependencies:** resource creation rights, KMS to decrypt snapshots, backup catalogs, cloud quotas, failover approvers.
- **Security gate dependencies:** audit sinks, network policies, signing keys, access controls required before reopening traffic.
- **Human/vendor dependencies:** on-call engineers, approvers, vendor support, and out-of-band communication channels outside the failed infrastructure.

Seeing no registry calls in traces while an app runs does **not** prove the registry is unneeded when creating new Pods after an outage. Analysis must cover cold starts, restores, failovers, and failbacks.

### 5.2. Reviewing Common Points of Failure

- Primary and secondary share cloud privileges that could be revoked or locked out.
- KMS keys exist only in—or cannot be used outside—the primary region.
- Backups are cross-region, yet admins cannot sign in when the IdP fails.
- DNS switches elsewhere, yet clients cache old records longer than expected.
- Traffic switches, yet partners have not allowlisted standby region IPs.
- Standby compute has enough replicas when idle, yet lacks throughput under load.
- Logging/security monitoring works in primary but is absent in DR.
- Services share CI/CD artifacts lacking provenance checks.

Every critical dependency edge needs an **owner, evidence source, confidence level, and corresponding test scenario**.

## 6. Mandatory Structure of a Recovery Runbook

Runbooks should include the information groups below, under version control and linked from incident management tooling.

| Section | Minimum Content |
|---|---|
| **Identity** | `runbook_id`, version, service name, environment, asset scope, owner |
| **BIA/priority** | RTO, RPO, minimum service, priority tier, risk classification |
| **Activation** | Trigger signals/scenarios, DR declarer, decision authority |
| **Contacts** | Incident commander, service owner, platform, data, IAM, security, vendors, business |
| **Trusted access** | How to obtain emergency rights, break-glass procedure, channels independent of failed site |
| **Preconditions** | Conditions verified prior to execution, data sufficiency, security gates |
| **Dependencies** | Registry, KMS, backups, DNS, networking, IAM, cloud APIs, providers |
| **Actions** | Step ID, actor, tool, target, timing, pre/post-checks, expected output |
| **Decision branches** | How to stop, fall back, roll back, or escalate when conditions fail |
| **Evidence** | Audit trails, snapshots/screening, test logs, checksums, approvals, timestamps |
| **Validation** | Functional, data integrity, capacity, security, external integrations |
| **Exit/handback** | Traffic opening approval, degraded mode, owner sign-off, heightened monitoring |
| **Failback** | If and when returning to primary, data sync direction, completion criteria |
| **Maintenance** | Last drill, last reviewed, architectural changes, known gaps, next review |

Separate **secrets lists, credentials, and sensitive details** from widely accessible runbooks. Runbooks should direct authorized personnel to the proper credential manager—never embed API keys, passwords, or recovery codes into Markdown or ordinary tickets.

### 6.1. Every Step Requires a Verification Status

A useful step is never just "restore database." It needs:

```text
STEP ID: DR-DATA-04
Goal: Restore Orders DB in recovery region
Preconditions: KMS access READY; backup integrity VERIFIED;
               target network READY; restore approval RECORDED
Owner: Database recovery lead
Action: Run approved restore procedure with backup/point-in-time ID
Expected: DB running, data consistent, restored to selected point
Verify: Check restore job, DB readiness, log/transaction position,
        integrity checks, application-level reconciliation
Evidence: Job ID, snapshot/backup ID, timestamps, result, reviewer
Failure branch: STOP traffic cutover; open finding, choose alternate restore point
Status: PENDING / IN_PROGRESS / VERIFIED / FAILED / BLOCKED
```

This is an **action template**, not an actual result. Mark `VERIFIED` only after inspecting **real evidence** matching exit criteria.

## 7. Roles, Decision Authority, and Coordination in DR

DR should never operate on "whoever is at the keyboard decides everything." Define permissions in advance to shorten recovery time and prevent conflicts.

| Role | Primary Responsibility | Delegated Decisions |
|---|---|---|
| **Incident/DR commander** | Coordination, prioritization, timeline, escalation | Declare/close DR within delegated scope |
| **Business service owner** | Confirm minimum service level and impact | Accept degraded functionality per policy |
| **Platform/Cloud lead** | Infrastructure, routing, compute, clusters, quotas | Execute approved operations |
| **Database/Data lead** | Backups, restores, replication, reconciliation | Propose recovery points and verify integrity |
| **IAM/Security lead** | Emergency access, permissions, and security gates | Confirm security readiness; escalate residual risk to authority |
| **Application lead** | Deploy and test user journeys | Confirm application functionality recovered |
| **Communications lead** | Internal, customer, and partner notifications | Issue communications per authority |
| **Scribe/Evidence custodian** | Record timeline, decisions, tasks, evidence | Protect records and audit quality |
| **Vendor contact** | Coordinate external vendor support | Per contract/delegation |

In smaller organizations, one person may hold multiple roles, yet **who approves** and **who executes** must remain distinct; enforce separation of duties for sensitive changes where appropriate.

### 7.1. Communication Channels When Normal Systems Fail

- Protected and up-to-date emergency contact lists.
- Fallback communication channels not entirely reliant on IdP, VPN, or email in the affected region.
- A resilient, access-controlled place to record the **decision log**.
- Standardized UTC timestamps, incident numbers, and step codes to avoid misdirected commands.
- Notification rules: who must be informed, when, and how much sensitive detail can be shared.

Test live reachability during tabletops; a months-old phone directory does not prove staff will be reachable in an outage.

### 7.2. Break-Glass Access

Recovery often requires broader privileges than daily operations. Break-glass accounts and mechanisms must:

- Be managed separately, purpose-scoped, and time-bounded.
- Use authentication and credential protection resilient to IdP outages.
- Be tested periodically under authorized procedures.
- Maintain audit trails and post-use reviews.
- Support revoking sessions/credentials and returning to least privilege post-DR.

Never design a "shared unlogged account" as a fallback solution.

## 8. Activation: When to Declare Disaster and Start the Runbook

A runbook needs **clear triggers** and an authorized decision point. Triggers may include:

- Critical business service exceeds outage threshold or is projected to miss RTO if waiting for in-place repair.
- Region/zone/provider cannot recover in sufficient time.
- Data loss or integrity loss requires restoring from backups/replicas.
- Security incident leaves primary below sufficient trust to reopen.
- Loss of management infrastructure, identity, or networking needed for operations.
- Proactive decision to shift services ahead of a forecasted disaster risk.

### 8.1. Operational States

| State | Description | Who Decides the Next Step |
|---|---|---|
| `MONITORING` | Alerts firing, insufficient conditions to declare DR | On-call and incident lead |
| `ASSESSING` | Analyzing impact, scope, and estimated duration | Incident/DR commander |
| `DECLARED` | DR officially activated; lock scope and coordinate | Authorized DR declarer |
| `PREPARING` | Checking trust, backups, permissions, networking, dependencies pre-cutover | Technical leads |
| `RESTORING` | Rebuilding, restoring data, standing up components | Task owners |
| `VALIDATING` | Running functional, data, security, capacity tests | Business + technical + security reviewers |
| `ACTIVE_DR` | Switched to DR, serving under heightened monitoring | Commander + service owner |
| `FAILBACK_PLANNING` | Evaluating return to primary vs. staying in DR | Owner and change authority |
| `CLOSED` | Operational handover, evidence, and findings recorded | Commander per exit policy |

Do not equate **DECLARED** with **service restored**. Every state transition needs a recorded timestamp and decision.

### 8.2. Go/No-Go Decision

Before irreversible steps such as switching database writers or routing all users, hold a **GO/NO-GO** gate based on current conditions: trusted recovered data, permissions, networking, fencing, capacity, operators, and rollback. If a condition fails, record STOP or take an approved alternative; never skip checks due to time pressure.

## 9. Checking Preconditions Before Changing Systems

A preflight table reduces mid-incident failures.

| Precondition | Verification Method | Action When Missing |
|---|---|---|
| BIA/DR targets current | Verify service version, owner, and approved objectives | Pause cutover choice or request updated decision |
| Primary isolated/assessed | Network/identity/state checks per scenario | Risk of split-brain or reinfection |
| Recovery site has capacity | Cloud quotas, compute/storage availability, load test evidence | Pick degraded mode or provision extra resources |
| Backups/replicas available and usable | Catalog, integrity, encryption/key access | Choose alternate restore point or strategy |
| IAM/break-glass valid | Permissions granted and safe auth test passes | Escalate via emergency access workflow |
| KMS/secrets/certificates valid | Metadata, access checks, expiry, and DR scope | Unable to decrypt or authenticate yet |
| DNS/network/endpoints clear | Routes, firewalls, vendor allowlists, name resolution | Do not cut over traffic if misconfigured |
| Observability/auditing operational | Collector health and canary events | Mitigate blind spots, make risk decision if needed |
| Forensic evidence preserved | Evidence custodian sign-off per incident | Block destructive actions until authorized |
| Stakeholders coordinated | Decision log, on-call acknowledgments | Escalate, avoid conflicting parallel fixes |

An `UNKNOWN` state is a meaningful finding; never interpret "no error seen" as `PASS`.

## 10. Designing Recovery Sequence and Parallel Tasks

Dependencies dictate what must come first; exact sequencing depends on architecture and incident state.

```mermaid
flowchart TD
    A["Declare DR + scope + evidence"] --> B["Trusted access / incident security decision"]
    B --> C["Recovery network + IAM + KMS / secrets"]
    C --> D["Recover authoritative data + validate consistency"]
    C --> E["Capacity / compute / cluster readiness"]
    D --> F["Applications + queues / consumers"]
    E --> F
    F --> G["Functional + data + security validation"]
    G --> H{"Recovery gate passed?"}
    H -->|"Yes"| I["Controlled traffic cutover"]
    H -->|"No"| J["Stop / remediate / alternate plan"]
    J --> G
    I --> K["Heightened monitoring + reconciliation"]
    K --> L["Service owner handover / failback planning"]
```

Some steps can run in parallel—preparing networks while checking backups, building compute while preparing data—yet KMS/identity dependencies can block both. **Critical path** analysis must rely on observed exercise timings, including waiting for approvals and tests.

### 10.1. Circular Dependencies

If A starts only when B is running and B requires A to fetch configuration, the system has a **recovery dependency cycle**. Design an independent bootstrap mode or seed configuration, and exercise a **cold start** from all components stopped. Restarting a single Pod in a healthy cluster does not test this case.

### 10.2. Stateful Resources and Queue Processing

For databases, event buses, queues, and job workers, verify:

- Active writer and **split-brain** prevention mechanism.
- Replication lag and durably written transaction logs.
- Consumer offsets, in-flight states, and replay mechanics.
- Idempotency keys for payments, invoicing, and external side effects.
- Unacknowledged message counts, poison messages, and retry policies.
- Data reconciliation between databases and external systems.

Enabling consumers before database and offset states are verified can cause duplicate processing, dropped messages, or inconsistent writes.

## 11. Data: Selecting Trusted Recovery Points and Proving RPO

For many services, **data** is the hardest part of recovery. A successful backup job does not prove data restores accurately, is untampered, or meets RPO.

### 11.1. Data Evaluation Sequence

1. Identify the **source of truth** per data type, owner, and effective transaction timestamp.
2. Select the **restore point**/replica and verify its consistency milestone.
3. Verify backup catalog, access rights, encryption keys, and integrity status.
4. Assess whether backups/replicas contain tampered data or malware in compromise scenarios.
5. Restore into an appropriate environment without opening write traffic yet.
6. Run structural checks, constraints, application invariants, and business reconciliation.
7. Calculate **data loss window** based on transactions confirmed before disruption, not merely backup file timestamps.
8. Log missing, pending, or replay/reconciliation-needed transactions with assigned owners.

### 11.2. RPO Calculation Example

Suppose at **10:00 UTC**, primary suffers total loss. Based on trusted sources, the system confirmed transactions up to 10:00. The standby region holds consistent state up to **09:57 UTC**. In this simple example, the recovery point gap is **3 minutes**, within the 5-minute RPO target.

However, the conclusion holds only if:

- Timestamps reflect **actual commit points and data**, not when the backup process started.
- All data stores participating in the business workflow are consistent at the chosen point.
- Transactions reported successful to users but absent in DR are reconciled.
- Requests sent to external providers like payments are not assumed "rolled back" when the DB restores.

If transaction IDs, log positions, or reconciliation sources are insufficient to determine committed data, record **UNKNOWN** for data loss instead of claiming RPO is met.

### 11.3. Multi-Layer Data Verification

| Layer | Checks |
|---|---|
| **Restore operation** | Restore job succeeded, matching backup ID and target |
| **Engine consistency** | Database opens, crash recovery/replay finishes, key constraints hold |
| **Business consistency** | Orders, payments, ledgers, inventory, and invoices match rules |
| **Security** | Data decrypted properly, permissions and auditing accurate, no known unauthorized payloads |
| **External reconciliation** | Do payment providers/partners hold succeeded transactions absent from local records? |
| **Read/write safety** | Only one writer authorized; new transactions do not corrupt recovery logic |

`SELECT 1` succeeding proves the database answers queries, **not** business integrity.

### 11.4. Risks When Restoring After Ransomware

Backups can harbor malware, backdoor accounts, startup scripts, or data altered before attack discovery. Coordinate with incident response to identify the **compromise window**, clean environments, and credentials/keys needing rotation. A snapshot "taken prior to detection date" is not automatically clean.

## 12. Traffic Switching: Failover, DNS, Sessions, and Split-Brain

**Failover** shifts serving to an alternate system or region. It is never just updating one DNS record.

### 12.1. Pre-Cutover Confirmations

- **Primary writer is prevented from writing** or consistent fencing prevents two authoritative sources.
- DR system has sufficient capacity, quotas, and network connectivity.
- DNS, load balancers, API gateways, CDNs, private endpoints, and external allowlists are addressed.
- TLS certificates, identities, secrets, and backend policies are valid.
- Data is restored and reconciled per policy.
- Job/queue consumers do not duplicate work or trigger unintended side effects.
- Health checks and monitoring evaluate real user journeys, not just TCP ports.
- A **GO** decision-maker and a failure-handling plan exist if cutover fails.

### 12.2. TTL and Client Caching

Lowering DNS TTL before DR helps some clients switch faster, yet **does not guarantee all clients switch addresses immediately**. Resolver caches, long-lived connections, pinned IPs, proxy devices, and third-party services behave differently. Runbooks must test realistically and handle traffic still arriving at primary.

### 12.3. Split-Brain and Double Writes

Dangerous scenario: primary loses reachability to part of the system, operations promotes secondary to writer, yet primary still receives writes from another group of clients. **Two independent diverging data states** emerge.

Use system-specific mechanisms such as fencing, leases/leader election, database failover controls, and procedures halting old writers. Never infer from "primary won't answer my laptop" that the entire primary has stopped. If fencing cannot be verified, escalate to authority and keep read-only/restricted modes rather than enabling dual writes.

## 13. Security Gates: Do Not Trade Control for Continuity

Restoring a system with IAM, encryption, or auditing disabled can trigger **a follow-on security incident**. Runbooks must state the minimum security controls required before proceeding.

| Security Gate | Expected State | Verification Evidence |
|---|---|---|
| **Trusted infrastructure** | Approved images/artifacts, not suspected compromised | Build provenance, digests, baselines, appropriate scans |
| **IAM and service identities** | Least privilege and approved accounts; governed break-glass | Effective permissions, session audits, IAM state |
| **Secrets/KMS/certificates** | Valid keys, unexpired certs, narrow access rights | Metadata, access tests, TLS checks, key access |
| **Network segmentation** | Only approved flows permitted; no admin ports exposed publicly beyond baseline | Effective firewalls/routes, network path tests |
| **Audit logging** | Mandatory events generated, reaching sink, and queryable | Canary events, collector health, retention configs |
| **Detection/monitoring** | Key rules and alert pipelines functioning | Safe canaries/simulations, routing tests, data health |
| **Data integrity** | Restored data consistent, reintroducing no compromise conditions | Restore/reconciliation reports, security checks |
| **Change control** | Sensitive tasks logged with authorized decisions | Incident logs, approval refs, execution records |
| **Backup protection** | Trusted copies, appropriate modify/delete rights and keys | Backup catalogs, permissions, integrity evidence |

### 13.1. PASS, FAIL, UNKNOWN, and Exception Statuses

- `PASS`: gate met within scope and verification time, with evidence.
- `FAIL`: evidence shows mandatory conditions unmet.
- `UNKNOWN`: missing data, collector down, or insufficient permissions to check; never treat as PASS.
- `NOT_APPLICABLE`: gate does not apply to a specific asset/function, with justification.
- `EXCEPTION_APPROVED`: risk accepted by authorized party, with expiration and compensating controls.
- `PENDING_VALIDATION`: fixed or deployed, awaiting recheck.

A runbook may mandate **no-go when critical gates are FAIL/UNKNOWN**. If an emergency requires running in a restricted mode, obtain a **separate risk acceptance decision** with expiration and monitoring; never change `UNKNOWN` to `PASS`.

### 13.2. Security Incidents Differ from Infrastructure Outages

If the cause is ransomware or compromised cloud admin accounts, reusing primary credentials, pipelines, images, or backups can carry the threat actor into the DR environment. Establish a **clean recovery path**: preserve forensic evidence, verify clean sources, revoke exposed identities, segment the DR environment, and check post-restore privilege states.

The DR team must never declare eradication successful solely because functionality returned. Trust conditions provided by incident response and security owners must sit inside the recovery gate.

## 14. Examples of Safe Read-Only Verification Commands in Runbooks

The commands below **only read state**, illustrating technical evidence collection. They do not replace vendor failover/restore commands and are **not a production checklist** without confirming cluster/context and permissions.

```bash
# Verify exact Kubernetes context and resources.
kubectl config current-context
kubectl get namespaces
kubectl -n checkout get deployments,services,pods -o wide

# Inspect rollout status and live running resources.
kubectl -n checkout rollout status deployment/checkout-api --timeout=30s
kubectl -n checkout get pods -l app=checkout-api -o json

# Check NetworkPolicies and workload identities.
kubectl -n checkout get networkpolicies
kubectl -n checkout get serviceaccounts

# Check current principal's permissions (within selected context only).
kubectl auth can-i get pods -n checkout
```

Notes:

- `kubectl config current-context` is vital to avoid touching the wrong cluster. `kubectl get` proves partial desired/deployed state, not full effective runtime security.
- `kubectl rollout status` waits on controller rollout reporting; it does **not** prove user journeys, data integrity, or encryption.
- `-o json` outputs may contain metadata, env details, or internal configs; retain only necessary fields in an access-controlled evidence vault.
- Never confuse read commands with real fault tests. Testing blocked connectivity must run from **authorized test sources and targets** with explicit evidence.

### 14.1. How to Document State-Changing Commands in Production Runbooks

For mutating actions like restoring backups, updating DNS, or promoting replicas, production docs should specify:

- **Tools and versions** used, environment, account, region, target.
- **Preconditions** requiring confirmation and **approvers**.
- **Commands/templates** pulled from trusted config management, with validated parameters and scoped permissions.
- **Dry-run/plan**, where supported and meaningful.
- **Expected responses** and independent runtime verification post-API success.
- **Stop/rollback/fallback** when responses deviate from expectations.

Never place hypothetical commands containing realistic-looking resource IDs in training docs while encouraging running them directly on live systems.

## 15. Complete Structured Runbook Example

This is **a YAML example for documentation**, not a standard schema for a specific DR tool, and triggers no resources.

```yaml
runbook_id: DR-CHECKOUT-REGION-01
version: "1.0.0"
title: "Recover checkout when primary region is unavailable"
status: "DRAFT_FOR_VALIDATION"
scope:
  business_service: checkout
  environment: production
  primary_region: region-a
  recovery_region: region-b
  minimum_service: "Accept and durably persist orders; handle payments per permitted state"
objectives:
  rto_minutes: 60
  rpo_minutes: 5
owners:
  commander: incident-management
  business: commerce-operations
  platform: platform-dr
  database: data-platform
  security: security-assurance
activation:
  criteria:
    - "Primary cannot meet minimum service within BIA thresholds"
    - "Incident commander has declared DR"
  requires_approval: true
preconditions:
  - id: PRE-01
    check: "Recovery-region access and quotas sufficient"
    owner: platform-dr
  - id: PRE-02
    check: "Restore point, KMS, consistent data verified"
    owner: data-platform
  - id: PRE-03
    check: "Primary writer fenced"
    owner: data-platform
  - id: PRE-04
    check: "IAM, network, auditing, and security gates evaluated"
    owner: security-assurance
steps:
  - id: DR-01
    description: "Record activation decision and lock scope"
    owner: incident-management
    depends_on: []
    evidence: "Incident log + approval"
  - id: DR-02
    description: "Check KMS and prepare restore point"
    owner: data-platform
    depends_on: [DR-01]
    success: "Backup integrity and key access VERIFIED"
  - id: DR-03
    description: "Fence old writer and restore data in region-b"
    owner: data-platform
    depends_on: [DR-02]
    success: "DB consistent, transaction position confirmed"
    on_failure: "STOP; do not open write traffic; switch to alternate plan"
  - id: DR-04
    description: "Verify application capacity and external dependencies"
    owner: platform-dr
    depends_on: [DR-01]
    success: "Cluster/capacity/network READY"
  - id: DR-05
    description: "Run functional, data, and security validation"
    owner: commerce-operations
    depends_on: [DR-03, DR-04]
    success: "All required gates VERIFIED or covered by risk decision"
  - id: DR-06
    description: "Controlled traffic cutover"
    owner: incident-management
    depends_on: [DR-05]
    requires_go_no_go: true
    on_failure: "Halt traffic opening; inspect errors and mitigation plan"
  - id: DR-07
    description: "Heighten monitoring, reconcile, and hand over operations"
    owner: commerce-operations
    depends_on: [DR-06]
    success: "Minimum service and auditing stable per gate"
postconditions:
  - "RTO/RPO measured and recorded per definition"
  - "Evidence and findings logged for unmet gates"
  - "Failback or continued DR plan established"
known_gaps:
  - "Full capacity at peak traffic not yet fully proven"
last_reviewed_at: "2026-11-28T05:00:00Z"
```

**Never promote `DRAFT_FOR_VALIDATION` to "production-ready" merely by finishing the YAML.** Runbooks must undergo owner reviews, tests, timing measurements, and bindings to authoritative operational assets/parameters.

### 15.1. Sub-Runbooks and Decomposition

A service-level runbook can invoke sub-runbooks:

- `DR-IAM-BREAKGLASS`: emergency authentication/administration.
- `DR-DATA-PITR`: database restoration and reconciliation.
- `DR-CLOUD-FAILOVER`: networking/routing/compute in the recovery region.
- `DR-K8S-WORKLOAD`: workload deployment and checks.
- `DR-SECURITY-GATES`: IAM, logging, TLS, networking, artifacts, and evidence.
- `DR-FAILBACK`: safe return to primary.

Every sub-runbook needs a version and owner; avoid vague references to "the latest doc" while executing a version-pinned incident response.

## 16. Execution Logs and Preserving Evidence During Recovery

During live DR, responders often focus on fixing systems and forget to record **what changed**. That makes it impossible to distinguish evidenced conclusions from operator memory.

### 16.1. Recovery Task Log

Each step should log:

| Field | Meaning |
|---|---|
| `incident_id` / `runbook_version` | Exact incident and procedure version |
| `step_id` / `attempt_no` | Specific step and attempt count |
| `actor` / `approver` | Who executed, who authorized |
| `started_at` / `finished_at` | UTC timestamps for reconstruction |
| `resource_ids` | Assets, regions, clusters, databases |
| `precheck` | Evidence of preconditions |
| `action_ref` | Query, template, change record, or job ID |
| `expected` / `observed` | Criteria and actual output |
| `status` | SUCCESS_VERIFIED / FAILED / BLOCKED / UNKNOWN |
| `evidence_refs` | Safely stored logs, tests, snapshots |
| `next_action` | Next branch, fallback, escalation, or rollback |

For example, a restore step returning an API success response whose integrity check has not yet run must remain **PENDING_VALIDATION**, not `SUCCESS_VERIFIED`.

### 16.2. Chain of Custody and Data Protection

- Record source, time, collector, and collection method for evidence.
- Protect outputs with proper access controls, retention, checksums, or integrity mechanisms where needed.
- Never place plaintext secrets, keys, tokens, customer data, or backup dumps into general reports.
- Keep links to **trusted originals** and describe normalization/extraction for investigation.
- For security incidents, coordinate with forensic custodians so evidence is not destroyed before tearing down resources.

A log file's hash only verifies whether a collected record was modified; it **does not prove log completeness**. Combine with data source coverage and audit pipeline health checks.

## 17. Testing Recovery Runbooks: From Tabletop to End-to-End

A runbook is an operational hypothesis until exercised under sufficiently representative conditions.

### 17.1. Testing Tiers

| Tier | Test | What It Proves | What It Does Not Prove |
|---|---|---|---|
| **Document review** | Cross-check owners, IDs, requirements, permissions, and dependencies | Document lacks obvious gaps | Executability under pressure |
| **Tabletop** | Simulate decisions and communications | Participants understand roles and branches | Actual restore times and data integrity |
| **Component restore** | Restore one DB, backup, or service in a test environment | Tools and artifacts work in scope | Full business journey meets RTO/RPO |
| **Failover rehearsal** | Shift app/data in DR staging | Dependencies and technical gates can operate | Production load or real supplier behavior if untested |
| **Integrated DR exercise** | From declaration through business/security validation | Partial end-to-end capability with timestamps | Uncovered scenarios |
| **Controlled production exercise** | Test approved scope in production | Closer real-world verification | Does not represent all disasters or attackers |

Every fault-injection test must be planned with bounded blast radius, approvals, safety stops, and rollback. Never cut networks/KMS, disable auditing, or delete production resources for a "quick runbook test."

### 17.2. Illustrative Test Matrix

| ID | Scenario | Acceptance Criteria |
|---|---|---|
| `DR-T01` | Primary region unavailable | Minimum service runs in recovery region within target RTO |
| `DR-T02` | Replica lags 7 minutes against 5-minute RPO | Does not auto-PASS; picks appropriate recovery/investigation path |
| `DR-T03` | KMS/secret access from DR denied | Halts restore; escalates and records blocker |
| `DR-T04` | Primary SSO unreachable | Break-glass procedure works, bounded and audited |
| `DR-T05` | Payment gateway rejects new IP | Does not mark transactions "paid"; enters controlled degraded mode |
| `DR-T06` | A workload lacks NetworkPolicy in DR | Security gate FAILS; blocks opening traffic beyond allowed bounds |
| `DR-T07` | Audit collector fails to deliver events to sink | Records UNKNOWN/FAIL, alerts health, and remediates |
| `DR-T08` | Primary unexpectedly comes back post-failover | Zero dual writers; fencing and failback decisions enforced |
| `DR-T09` | Unconsumed events/queues exist at cutover | Zero duplicate processing; idempotent reconciliation passes |
| `DR-T10` | Two approvers in chain are both unavailable | Escalates to authorized alternates with proper privileges |

### 17.3. Do Not Grade "Pass" Simply Because Steps Finished

Every test needs **expected → observed → decision**, anchored with timestamps, task IDs, and traceable evidence. If functionality passes while security checks fail, report **overall FAIL or gate unmet** per policy; never mask results behind availability percentages.

Prioritize testing **negative paths**: unusable KMS keys, wrong region, missing permissions, untrusted backups, insufficient quorum, and expired approvals. Complete runbooks specify **safe stops**, not just "happy paths."

## 18. Measuring RTO, RPO, Consistency, and Service Outcomes

### 18.1. Calculating RTO per Defined Milestones

Suppose an exercise simulates outage start at **10:00 UTC**, declaration at 10:08, traffic cutover at 10:44, and user journey + security gate validation finishes at **11:12**.

If the target is **verified functional recovery within 60 minutes** of outage start, **observed recovery time = 72 minutes**, **RTO FAIL**. Never cite the 44-minute cutover timestamp as PASS when checkout lacked business and security verification.

If an organization starts RTO at a different milestone, disclose and approve it explicitly; never shift milestones post-test to flatter results.

### 18.2. Measuring RPO Requires Data Milestones

Suppose at outage, primary's last confirmed transaction was at 10:00; the recovery dataset is consistent up to 09:56. The time gap is **4 minutes**. This metric is interpretable only after reconciling confirmed transactions, transaction logs, related data stores, and external side effects.

If authoritative commit watermarks are unavailable or transactions require manual reconciliation, conclusions must state **uncertainty bounds and reconciliation plans**, not merely a "replication lag" number.

### 18.3. Multi-Dimensional Outcome Reporting

| Metric | Target | Hypothetical Observed | Conclusion |
|---|---:|---:|---|
| Checkout RTO | ≤ 60 minutes | 72 minutes | FAIL |
| Order RPO | ≤ 5 minutes | 4 minutes reconciled | PASS within tested scope |
| Minimum service | Record orders and return IDs | Reached at 72 minutes | Functionally met, missed RTO |
| Payment integration | Zero double charges | 2 transactions need reconciliation | PENDING_VALIDATION |
| IAM/security | Permissions, TLS, auditing, network fit | Audit sink delayed; network passed | Overall security gate unmet |
| Capacity | Serve 60% peak load | Tested at 30% only | UNKNOWN for 60% target |

**Never collapse mixed outcomes into a single "DR PASS"** while metrics remain FAIL/UNKNOWN. Summaries must state next decisions, owners, and residual risks.

## 19. Case Study: Shifting Checkout to a Standby Region

**Hypothetical Context:** an e-commerce platform runs in Region A with DR resources in Region B. BIA requires 60-minute Checkout RTO and 5-minute RPO. Faults in Region A prevent order writes; database replication to Region B is asynchronous.

### 19.1. Observed Conditions

- Region B has a Kubernetes cluster, never load-tested at minimum capacity.
- Database snapshots and replicas exist; KMS key policies need verification in DR.
- DNS can switch to Region B's load balancer.
- The payment provider uses IP allowlists.
- Some workloads share IdP and secret managers.
- Cloud and application audits must continue shipping to secure observability sinks.
- Primary could recover at any moment, so split-brain must be prevented.

### 19.2. Sample Step Sequence

| Step Group | Actions | Gate / Output |
|---|---|---|
| **S0** | Declare DR, lock scope, owners, start milestone | Approved declaration and timeline |
| **S1** | Assess primary, fencing, and trust assumptions | Zero unauthorized writers or documented risk decision |
| **S2** | Check quotas, IAM, KMS, DNS, external allowlists | Preconditions satisfied |
| **S3** | Select restore point and restore consistent data | Restore evidence and RPO calculation |
| **S4** | Start API, queues, and workers in dependency order | Resources and versions verified |
| **S5** | Verify order writes, zero double charges, auditing, TLS, networking, privileges | Recovery gates passed within scope |
| **S6** | GO/NO-GO, shift traffic gradually | Canary/ramp-up and rollback criteria |
| **S7** | Measure errors, latency, capacity, backlogs, and reconciliation | Evidenced minimum service |
| **S8** | Hand over DR operations, communicate, plan failback | Owner sign-off, residual risk |

### 19.3. A Branching Scenario

At step S3, the replica holds consistent data **9 minutes** behind outage start while target RPO is 5 minutes. Responders **must not unilaterally flip RPO to PASS**. Options may include:

- Locating other transaction logs/backups to narrow data loss.
- Using replay and transaction reconciliation if trusted sources exist.
- Operating in degraded mode without recording risky writes.
- Escalating RPO breach acceptance to proper authority if policy permits, documenting impact and customer obligations.

For payments already succeeded at third parties, losing the local record **does not** void the payment. Reconcile instead of re-submitting payments without idempotency keys.

### 19.4. Assurance Lessons

A complete runbook document remains **design evidence** only. Real timestamps, data reconciliation results, IAM/TLS/audit/network checks, payment flow tests, and approvers are needed to conclude. For untested items like peak load or IdP outage, mark `UNKNOWN` and schedule follow-up tests.

## 20. Failback: Safely Returning to Primary

Runbooks do not end when the DR site takes traffic. Later, the organization may stay in DR or **fail back** to primary.

### 20.1. Risks to Assess Before Failback

- Has primary restored **trustworthiness**, especially after a cyber incident?
- Has new data generated in DR synced back to primary in the right direction?
- How is **source of truth** defined to avoid dual writes?
- Are there replication lags, transaction backlogs, or third-party transactions needing reconciliation?
- Are primary networking, DNS, TLS, IAM, KMS, auditing, and security policies still valid?
- Does production risk reinfection from old images, secrets, or pipelines?
- Can failback be reversed if errors occur; when must we STOP?

### 20.2. Failback Rules

1. BIA and business owner confirm timing and downtime tolerance.
2. Security/incident owner confirms primary meets the trust gate.
3. Data team confirms sync direction, data watermarks, and fencing procedures.
4. Platform team checks networking, capacity, DNS, and security configurations.
5. Test with restricted traffic; verify data and privileges.
6. Switch writer/traffic via a single verified procedure.
7. Monitor stability and confirm states across all related systems.
8. Revoke unnecessary emergency privileges/configs; update runbooks and evidence.

Never automatically "return to primary once primary is online" while data divergence remains unresolved. Failback is a **separate risk-bearing change** requiring dedicated gates and approvals.

## 21. Security Assurance Evidence for Recovery Runbooks

Runbooks can be assessed along the chain:

**BIA/risk → Dependency map → Runbook/version → Preconditions → Execution decisions → Observed recovery → Security/data validation → Findings → Recheck/approval.**

### 21.1. Illustrative Assessment Record

```yaml
assessment_id: DR-ASMT-2026-024
runbook_id: DR-CHECKOUT-REGION-01
runbook_version: "1.0.0"
exercise_id: DR-EXERCISE-2026-09
environment: staging-dr
service: checkout
scenario: primary-region-unavailable
objectives:
  rto_minutes: 60
  rpo_minutes: 5
timestamps_utc:
  outage_start: "2026-11-28T10:00:00Z"
  dr_declared: "2026-11-28T10:08:00Z"
  traffic_cutover: "2026-11-28T10:44:00Z"
  business_security_verified: "2026-11-28T11:12:00Z"
observed:
  recovery_minutes: 72
  data_loss_minutes: 4
  minimum_service: "VERIFIED"
  capacity_at_target: "NOT_TESTED"
  iam_gate: "PASS"
  network_gate: "PASS"
  audit_gate: "UNKNOWN"
results:
  rto: FAIL
  rpo: PASS
  security: "PARTIALLY_VERIFIED"
  overall: FAIL
findings:
  - DR-FINDING-2026-032
  - DR-FINDING-2026-033
evidence_refs:
  - "evidence://dr/exercise-2026-09/timeline"
  - "evidence://dr/exercise-2026-09/data-reconciliation"
  - "evidence://dr/exercise-2026-09/security-gates"
owners:
  business: commerce-operations
  technical: platform-dr
  assurance: security-assurance
```

This record and all timestamps are **simulated examples**, not evidence from a real exercise. Pass/fail verdicts must follow policies and measurement methods approved prior to testing.

### 21.2. Evidence Quality Criteria

| Criterion | Evaluation Question |
|---|---|
| **Traceability** | Which BIA, objectives, dependency maps, controls, and findings does the runbook link to? |
| **Scope** | Were the right services, regions, accounts, data, and minimum service tested? |
| **Version** | Which versions of runbooks, apps, images, backups, policies, tools, and schemas ran? |
| **Time** | Were start/end milestones and clocks recorded consistently? |
| **Independent validation** | Were runtime/data/security checked from sources independent of execution commands? |
| **Coverage** | Were all critical steps and failure branches tested or marked UNKNOWN? |
| **Integrity** | Is evidence protected with identifiable sources and collectors? |
| **Authorization** | Did sensitive decisions receive proper approvals and auditing? |
| **Residual risk** | Do unresolved/untested items have owners and deadlines? |
| **Reproducibility** | Can an independent party re-verify conclusions under matching conditions? |

A `PASS` in **staging** proves capability only in staging under tested conditions; never automatically extrapolate it as a guarantee that production meets RTO/RPO and security gates.

## 22. KPIs and Runbook Lifecycle Governance

| Metric | Usage | Interpretation Warning |
|---|---|---|
| **Critical-service runbook coverage** | Critical services with approved runbooks / total critical services in BIA | Never drop unowned services from denominator |
| **Runbook exercise coverage** | Runbooks exercised in period / runbooks requiring testing | Counting runs without outcomes is misleading |
| **RTO attainment** | Share of tested scenarios recovering within target | Must apply identical milestone definitions |
| **RPO attainment** | Share of tested scenarios with consistent data within loss threshold | Replication lag alone is insufficient |
| **Security-gate completion** | Mandatory gates verified / total applicable gates | UNKNOWN is not PASS |
| **Step success/retry rate** | Failing steps, retry counts, wait durations | High retries extend the critical path |
| **Decision latency** | Time waiting for DR declaration, GO/NO-GO, and approvals | Optimize beyond just command execution |
| **Map/runbook freshness** | Verification age relative to latest architecture change | Updating timestamps alone is insufficient |
| **Failure-branch coverage** | Share of critical failure branches tested | Happy-path tests create false readiness |
| **Verified remediation lead time** | Finding to passing retest | Closing tickets does not replace retesting |

For instance, out of 20 critical services, 16 have runbooks, only 10 were exercised end-to-end in the period, and 3 missed RTO. Reports should clearly separate **80% documentation coverage**, **50% exercise coverage**, and **7/10 tests meeting RTO**. Never say "80% of systems are DR ready" when major verification gaps exist.

### 22.1. Triggers for Updating Runbooks

Review and retest periodically when:

- Architecture, clusters/regions, databases, replication, backups, or data flows change.
- IdP, KMS, secrets, certificates, networking, DNS, or firewalls change.
- Third-party payment providers, contracts, or allowlist rules change.
- Owners, approvers, on-call rotations, break-glass, or contact channels change.
- RTO/RPO or minimum service requirements shift following a BIA.
- Findings arise from audits, incidents, DR exercises, or new vulnerability/threat models.
- Cloud providers change APIs, quotas, or recovery capabilities.
- Automation tooling or sub-runbooks change behavior.

After each change, assess **impacts on dependency order, security gates, and target times**; updating docs alone is insufficient without retesting new assumptions.

## 23. Common Mistakes and How to Avoid Them

1. **Runbook is just a command list:** lacks preconditions, owners, approvals, and expected outcomes.
2. **Recording only "restore succeeded":** database reaches ready state while business transactions are lost or inconsistent.
3. **Measuring only VM/DB startup time:** omits declaration, IAM access, data integrity, and functional/security verification.
4. **Unclear RPO measurement origin:** confusing backup job completion times with committed data points.
5. **Ignoring third-party data:** payment replays can double-charge customers.
6. **Skipping writer fencing:** failover creates split-brain and diverging data across regions.
7. **Assuming old backups are unconditionally clean:** may hold persistence or pre-detection data tampering.
8. **Reusing credentials from compromised environments:** opens re-entry paths into the DR site.
9. **Testing only the happy path:** missing scenarios for denied permissions, broken KMS, bad backups, blocked supplier IPs, DNS caching.
10. **Missing emergency capacity:** owners unreachable, SSO down, break-glass untested.
11. **Assuming multi-region = sufficient DR:** shared IdP/KMS/control planes and capacity gaps remain.
12. **Trusting HTTP 200:** fails to prove user journeys, data, TLS, IAM, auditing, and payment semantics.
13. **Treating lost audit collection as "no incident":** mark UNKNOWN, fix telemetry, and reconcile.
14. **Skipping IaC/image provenance:** rebuilds may recreate weak configs or compromised artifacts.
15. **Applying staging passes to production:** fails to disclose scope and load differences.
16. **Missing STOP/rollback branches:** pushing ahead when mandatory gates fail.
17. **Auto-returning to primary:** failback before syncing data breaks integrity.
18. **Storing passwords and tokens in runbooks:** leaks credentials when shared broadly.
19. **Omitting decision logs:** loses traceability of who accepted risks and why.
20. **Closing findings on doc edits:** requires retesting and runtime evidence to prove improvement.
21. **Failing to update post-release:** runbooks match only legacy architectures and credentials.
22. **Turning UNKNOWN into PASS:** green dashboards despite missing verification or missing owners.

## 24. Practical Exercise: Building a Runbook for a Transactional App

**Simulated Scenario:** an ordering system runs on Kubernetes in Region A with standby in Region B. Orders DB replicates asynchronously, the payment gateway uses IP allowlists, customers sign in via IdP, and backups are KMS-encrypted. BIA sets: order intake 60-minute RTO, 5-minute RPO; the app must never mark payments succeeded while provider state is unknown.

During an exercise:

| Code | Observation |
|---|---|
| A | Region A disrupted at 10:00; DR declared at 10:12 |
| B | Region B replica holds consistent data up to 09:53 |
| C | KMS key in Region B lacks permissions for the DR identity |
| D | Payment provider has not allowlisted Region B outbound IPs |
| E | Some Region B Pods run old images; NetworkPolicy deviates from baseline |
| F | Region B audit collector stopped sending logs for 25 minutes |
| G | Primary might come back online while Region B takes traffic |
| H | Uncertain whether failback approvers can reach SSO |

### 24.1. Tasks

1. Write a **runbook header** covering service, owner, BIA, objectives, scope, scenario, version, and activation criteria.
2. Draw a dependency graph of at least 12 nodes, clearly marking runtime, startup, recovery-only, and security gate dependencies.
3. Design **preconditions** for identity, KMS, backups, writer fencing, networking, vendors, artifacts, auditing, and approval rights.
4. Write 8–12 steps with `step_id`, `owner`, `depends_on`, `action`, `expected`, `verify`, `evidence_ref`, `on_failure`.
5. Analyze RPO from 09:53 data vs. 10:00 disruption; explain what evidence is needed before concluding actual data loss.
6. Explain why full payment cutover must wait while C, D, or E fails, and how to enter safe degraded mode if approved.
7. Design two **STOP/GO** branches and a handling plan if primary unexpectedly returns.
8. Propose tests checking orders, idempotent payments, data reconciliation, RBAC, TLS, NetworkPolicy, auditing, and alert routing.
9. Calculate observed RTO if all final business/security checks pass at 11:09; distinguish traffic cutover from business recovery.
10. Build an assessment record separating PASS/FAIL/UNKNOWN and remediation owners; state retest criteria before closing findings.
11. Design a failback plan once Region A stabilizes and Region B holds new transactions.
12. List situations requiring Incident Response trust confirmation before DR may proceed.

### 24.2. Self-Assessment Hints

- **A:** RTO measures from the defined baseline; delayed declaration consumes time available for recovery.
- **B:** the gap between 09:53 data and 10:00 outage is 7 minutes—exceeding the 5-minute RPO target **if this is truly the recovered consistent point and confirmed transactions occurred in that window**. Reconcile commits/acknowledgments to conclude fully.
- **C:** encrypted data cannot be restored without key access; STOP KMS-dependent steps.
- **D:** missing allowlists must be fixed or restricted functions chosen; never auto-mark payments succeeded.
- **E:** image and policy drift are security gate gaps; inspect all runtime Pods in scope.
- **F:** lost auditing means missing evidence; log UNKNOWN/FAIL per control rather than assuming zero unauthorized access.
- **G:** apply writer fencing and approved failback procedures; never allow two concurrent writers.
- **H:** break-glass and fallback approval channels must be tabletop-tested.
- **Duration:** 10:00 to 11:09 is **69 minutes**, missing the 60-minute RTO in this exercise if 11:09 marks verified business recovery.
- **Completeness:** a quality runbook links **objectives → dependencies → permissions/conditions → actions → measurements → security → evidence → next decisions**.

## 25. Summary

A **recovery runbook** bridges business continuity objectives and infrastructure recovery actions. It must specify **who decides, what to do, when, under what preconditions, expected outputs, how to stop/branch on failure, and what evidence proves the outcome**.

In `SECURITY_SECURITY_ASSURANCE`, runbooks are not judged merely by document existence or technical steps completing. A credible DR capability must prove **business services meet defined recovery tiers, RTO/RPO are measured accurately, data is consistent, security controls remain effective, evidence gaps are disclosed, and findings are fixed and retested**. Only when version-controlled, exercised, and continuously reconciled with reality does a recovery runbook become an assurance tool for operations and security rather than a static document on a shelf.
