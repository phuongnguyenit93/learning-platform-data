# Containment: Isolating Incidents, Limiting Impact, and Proving Response Effectiveness

## 1. A Scenario: Data Exposure Detected, Yet Unclear Where to Block

A Java/Spring Boot learning platform serves multiple schools on the same Kubernetes cluster. The SOC receives an alert: a teacher account belonging to tenant A is repeatedly requesting to download grade reports of tenant B. Logs show some requests were denied, yet others succeeded through a legacy endpoint. Beyond the API, the system includes an export-processing queue, asynchronous workers, a cache, and object storage.

The on-call team proposes four actions:

- Lock all teacher accounts across the system.
- Shut down the entire cluster to guarantee no more data can be downloaded.
- Block only the requests at the newly discovered endpoint.
- Immediately restrict all paths capable of continuing data exposure, verify each path, while preserving evidence and coordinating investigation.

The first three options may be **too broad or too narrow**. Shutting down the cluster could disrupt exams across multiple schools; blocking one endpoint does not stop workers from processing already-queued jobs; locking all teachers is disproportionate to current evidence. The fourth option reflects **risk- and evidence-based containment**.

**Containment** in incident response is the set of activities aimed at **preventing or limiting a security incident from continuing to spread, causing additional damage, expanding control, or exposing/modifying data**, while responders collect evidence, determine impact scope, and prepare subsequent actions.

In the **Incident response** chapter of the **SECURITY_SECURITY_ASSURANCE** module, containment is not evaluated merely by saying "blocked the IP" or "turned off the service." One must prove **which security objectives are being protected, which harm paths were cut, which assets were verified, what residual risk remains, and what side effects the measure introduces**. This connects incident response to the continuous security assurance program.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **containment, detection, triage, eradication, recovery**, and evidence preservation activities.
2. Select containment measures suited to severity, confidence, blast radius, business impact, and authority.
3. Design **short-term** and **sustained containment**, specifying transition/revocation conditions.
4. Apply containment across identity/session, network, endpoint, cloud IAM, Kubernetes, application, database, queue, object storage, and supply chain.
5. Recognize limitations such as still-valid tokens, session caches, policy propagation delays, queued worker backlogs, and alternate access paths.
6. Build runbooks with owners, decision points, emergency escalation, rollback/roll-forward, and communication.
7. Verify effectiveness using **negative tests, runtime inventory, telemetry, before/after state, and provenance-backed evidence**.
8. Connect containment with investigation, root cause, eradication, recovery, and post-incident improvement.
9. Apply these concepts to a multi-tenant SaaS scenario using Java/Spring Boot, PostgreSQL, queues, and object storage.

## 2. Where Does Containment Fit in the Incident Response Cycle?

Incident response models may organize phases differently depending on guidance versions and organizational methods. In practice, **detect, analyze, contain, eradicate, recover, and improve** frequently **overlap**, rather than forming a rigid sequence where one step must finish completely before the next begins.

```mermaid
flowchart TD
    P["Preparation: assets, permissions, backups, runbooks"] --> D["Detect / Analyze: signals, scope, confidence"]
    D --> T{"Ongoing risk requiring blocking?"}
    T -->|Yes| C["Contain: immediately limit impact"]
    T -->|Unclear| INV["Controlled investigation, continue monitoring"]
    INV --> T
    C --> E["Preserve evidence + verify effectiveness"]
    E --> X{"Remaining harm paths?"}
    X -->|Yes| C
    X -->|Reduced per criteria| ER["Eradicate: eliminate root cause and persistence"]
    ER --> R["Recover: restore trusted service"]
    R --> M["Monitor + post-incident lessons learned"]
    M --> P
```

### 2.1. Distinguishing the Concepts

| Activity | Primary Question | Example |
|---|---|---|
| **Detection** | What anomalous signals exist? | Alert on multiple cross-tenant file download requests |
| **Analysis / triage** | Are signals reliable, and what is the impact and scope? | Confirm successful requests and test data |
| **Containment** | How to cut or limit the harm path immediately? | Disable defective export route; stop workers from consuming unauthorized jobs |
| **Evidence preservation** | How to keep reliable traces for investigation? | Preserve logs, job records, and artifact metadata |
| **Eradication** | Eliminate root cause and persistence mechanisms? | Fix BOLA, remove exposed credentials, check persistence |
| **Recovery** | Restore normal operations from a trusted state? | Roll out patched version, re-enable export under control |
| **Post-incident improvement** | How to prevent recurrence and shorten response time? | Regression tests, alert rules, hardening, runbooks |

### 2.2. Containment Does Not Mean "Fixed"

When a feature is disabled, new requests may stop causing harm, yet the defective code remains. When a server is isolated, persistence may still exist. When a secret is revoked, copies, active sessions, and prior actions may still require investigation.

Therefore:

- **CONTAINED**: ongoing risk is limited within a verified scope.
- **ERADICATED**: relevant root causes/persistence have been addressed within scope.
- **RECOVERED**: service resumes meeting security and business acceptance criteria.
- **CLOSED**: final decision approved, evidence/lessons learned complete.

Do not treat these statuses as synonymous. Organizations may use different names, yet meanings and required evidence must remain clear.

## 3. Containment Objectives: Limiting Damage with Acceptable Impact

A containment measure must serve **specific security objectives**. For example:

- **Confidentiality:** prevent actors from continuing to read/download data without authorization.
- **Integrity:** prevent unauthorized changes to data, pipelines, IAM, or artifacts.
- **Availability:** keep critical services operational while limiting overload sources.
- **Identity assurance:** block use of suspected compromised credentials/sessions.
- **Lateral movement:** restrict propagation paths from affected assets to other assets.
- **Evidence integrity:** prevent unauthorized deletion or modification of logs/evidence.
- **Scope reduction:** isolate resources, tenants, accounts, regions, or processes suspected of impact.

### 3.1. The "Smallest Sufficient" Principle

Narrow blocking is not always possible. If severe active exfiltration is indicated, broad temporary isolation may be justified. However, choose **the smallest scope capable of meeting the objective and response timeframe**, with the option to expand if evidence shows a larger blast radius.

### 3.2. Three Questions Before Acting

1. **If we do nothing for the next few minutes, what harm could continue occurring?**
2. **Which paths does the proposed action cut, and what other paths remain?**
3. **Could the action destroy evidence, disrupt business, cause side effects, or push the actor to another path?**

Containment is an operational decision under incomplete information; do not wait for every detail to be explained if damage is ongoing, yet explicitly record assumptions and review as new evidence arrives.

## 4. Decision Conditions: Urgency, Confidence, and Blast Radius

### 4.1. Key Factors

| Factor | Question |
|---|---|
| **Current impact** | Has real data already been accessed, altered, or rendered unavailable? |
| **Potential impact** | If it continues, how far could consequences spread? |
| **Confidence** | What logs/telemetry or evidence confirm the incident? |
| **Exploitability** | Is the harm path still open and easily repeatable? |
| **Time sensitivity** | Can we wait for further verification or is immediate containment needed? |
| **Blast radius** | One user, one tenant, multiple tenants, cloud account, or entire organization? |
| **Critical dependencies** | Will exam systems, authentication, payments, hospitals, etc. be impacted if blocked? |
| **Preservation requirements** | Are snapshots, live state, forensic images, or chain of custody required? |
| **Authority** | Which objects is the on-call responder authorized to block per runbook? |
| **Reversibility** | Can it be safely rolled back, or must we roll forward? |
| **Adversary reaction** | Could the actor pivot to another path upon noticing a block? |
| **Residual risk** | After containment, what tokens, jobs, sessions, copies, or routes remain? |

### 4.2. Priority Matrix Examples

| Scenario | Potentially Appropriate Initial Containment | Caveat |
|---|---|---|
| Credential confirmed exposed and in use | Revoke/restrict credential, sessions, check related activity | Must verify token/role propagation and alternate keys |
| Public bucket containing sensitive data | Block public access, check all read paths and copies | Do not edit only a single policy statement |
| Pod suspected of compromise | Isolate network/workload per runbook, preserve evidence | Deleting the pod immediately may lose volatile evidence |
| BOLA in export API | Temporarily disable or restrict unauthorized export path, worker/download | HTTP deny is insufficient if jobs are already published |
| DDoS against ingress | Controlled filtering/rate limiting, coordinate upstream/provider | Do not block all users sharing a NAT |
| Suspected ransomware spreading via file share | Isolate host/share and write permissions, protect backups | Destructive actions or restarts may lose evidence |
| Low-confidence alert with no impact yet | Verify source, increase monitoring, scoped testing | Do not lock the whole system from a single alert |

There is no **one-size-fits-all playbook** for every situation. Decisions must reflect organizational assets, risk appetite, obligations, and runbooks.

## 5. Short-Term and Sustained Containment

### 5.1. Short-Term Containment

Objective: **rapidly stop ongoing damage**, typically through measures deployable in a short timeframe.

Examples:

- Block/disable a sensitive endpoint at the gateway and service if authorized.
- Revoke credentials, sessions, or access permissions suspected of abuse.
- Block egress to suspected exfiltration destinations within a defined scope.
- Isolate suspected compromised workloads/hosts via EDR or network segmentation.
- Pause workers consuming queues with unauthorized jobs while preserving investigative data.
- Restrict bucket/object access policies or signed-link issuance.

### 5.2. Sustained Containment

Objective: **maintain risk boundaries** while investigating and implementing root-cause fixes, without keeping systems unavailable longer than acceptable.

Examples:

- Switch a feature to read-only mode if policy permits.
- Move suspected workloads into an isolated network/quarantine account with monitored access.
- Use temporary least-privilege IAM roles while monitoring transitions.
- Establish rules preventing redeployment of images/configs identified as affected.
- Add controls at queues/workers, state machines, and download gateways.
- Maintain audit logs, alerts, and daily reassessment of residual risk.

### 5.3. Comparing the Two Phases

| Criterion | Short-Term | Sustained |
|---|---|---|
| **Objective** | Immediate damage reduction | Stabilize risk boundaries during investigation/remediation |
| **Preparation time** | Short, via approved runbooks | May require deeper design/review |
| **Scope** | Sometimes broad for rapid reaction | Refined to confirmed blast radius |
| **Reversibility** | Must record revert conditions | Transitions into new architecture/policy |
| **Evidence** | Action timestamps, before/after, immediate tests | Continuous tests, monitoring, and owners |
| **Risk** | Service disruption / context loss | Exception accumulation and operational complexity |

**Sustained containment is not an indefinite substitute for eradication.** If the root cause remains, there must be an owner, deadline, compensating controls, and residual risk approval.

## 6. Decision Tree: When to Isolate Broadly vs. Scope Narrowly?

```mermaid
flowchart TD
    A["Alert or suspected incident"] --> B["Verify enough to act: source, scope, time"]
    B --> C{"Is damage ongoing or high risk?"}
    C -->|Yes| D["Urgent containment per runbook/authority"]
    C -->|Unclear| E["Heighten monitoring + time-boxed investigation"]
    E --> F{"New evidence?"}
    F -->|Yes| C
    F -->|Not yet| G["Document UNKNOWN + owner + next check"]
    D --> H{"Do measures cover all critical paths?"}
    H -->|No| I["Add containment at trust boundaries"]
    I --> H
    H -->|Yes within scope| J["Negative tests + runtime checks + evidence"]
    J --> K{"Is service impact acceptable?"}
    K -->|No| L["Coordinate with business owner to refine/roll forward"]
    L --> J
    K -->|Yes| M["Sustained containment + eradication plan"]
```

### 6.1. Do Not Use the Decision Tree as an Automated Decision Machine

The branches represent a thinking framework. Reality may involve missing data, an active actor, critical systems, or legal obligations. Authorized personnel must weigh trade-offs and record rationale; a "yes/no" answer in a tool does not replace incident command.

### 6.2. Stop Conditions

A containment plan should specify when to **halt operations or pivot**:

- Changes crash services beyond acceptable scope.
- Rapid evidence loss is detected or the actor pivots to another path.
- Actions exceed granted authority or require new approvals.
- Signs appear of out-of-scope impact on third-party/customer systems.
- Checks reveal containment is ineffective or causes unexpected side effects.

Halting a measure does not mean abandoning containment; it can be replaced with a safer, approved alternative.

## 7. Pre-Incident Preparation: Why Rapid Containment Must Be Designed Ahead of Time

Containment capability depends on **preparation**. Once an incident occurs, searching for who has permission to lock a role, who manages ingress, or which token caches the system uses delays response and increases impact.

### 7.1. Assets to Prepare

- **Inventory:** services, data classification, cloud accounts, regions, clusters, identities, owners.
- **Architecture/DFD:** data flows, trust boundaries, queues, workers, caches, storage.
- **Emergency contacts:** SOC, on-call, service owners, data/privacy owners, cloud/provider support.
- **Authority matrix:** which actions on-call may execute, and when risk/business approval is required.
- **Break-glass access:** dedicated identities with TTL, MFA, auditing, and review.
- **Isolation mechanisms:** EDR, firewalls/SGs, IAM disablement, feature flags, deployment controls.
- **Backups/recovery:** immutable/isolated backups and tested recovery procedures.
- **Forensic readiness:** logging, snapshots, evidence repositories, time synchronization, chain of custody.
- **Testing:** tabletops, game days, safe controlled containment drills, and rollback tests.
- **Communications:** incident bridges, escalation channels, and designated spokespersons.

### 7.2. Preparation Does Not Mean Permanent Broad Privileges

Do not grant every on-call user permanent full cloud administrator privileges just to stay "ready." Use short-lived access, contextual break-glass/approvals, role separation, and full auditing depending on platform capabilities.

### 7.3. Mini Drill Exercise

In staging, simulate an exposed test token:

1. Identify the owner and who holds revocation authority.
2. Execute revocation per playbook.
3. Verify new tokens/refresh tokens are handled properly by policy.
4. Verify legitimate user functionality.
5. Collect evidence and measure time from alert to verification.

Drills uncover issues with policy propagation, session caches, notifications, or operational permissions **before a real incident occurs**.

## 8. Incident Command, Approval Authority, and Coordination

Containment can affect multiple teams. If each team blocks resources independently, actions may conflict, destroy evidence, or prolong outages.

| Role | Responsibility in Containment |
|---|---|
| **Incident commander/coordinator** | Coordinate, prioritize, decide/escalate per policy |
| **SOC/IR analyst** | Verify alerts, expand investigation, preserve evidence, update timeline |
| **Service owner** | Assess business impact and appropriate technical cut points |
| **SRE/platform** | Implement network/workload isolation, monitor availability |
| **IAM/cloud security** | Revoke roles, keys, sessions, resource policies within authority |
| **Application engineering** | Feature flags, API authorization, queue/worker consistency, code paths |
| **Data/privacy owner** | Identify sensitive data, impact scope, and related obligations |
| **Legal/compliance** | Assess notification/record-preservation obligations where applicable |
| **Communications/customer team** | Approved messaging to stakeholders/customers |
| **Forensic/evidence custodian** | Procedures maintaining evidence integrity, provenance, and access controls |

### 8.1. RACI Does Not Replace Authority

An engineering owner can implement technical changes but cannot unilaterally accept residual risk affecting customer data. An analyst can open a ticket but does not necessarily have authority to disable all user accounts. Clearly define **who proposes, who approves, who executes, and who verifies**.

### 8.2. Communication Channels

If primary chat/email systems are at risk of compromise, out-of-band channels may be needed per runbook. Never send tokens, private keys, or raw sensitive data into crowded chats. Updates should separate **confirmed**, **under investigation**, and **unverified hypotheses**.

### 8.3. Minimum Timeline

Record:

- Time of detection and signal source.
- Initial evidence / confidence assessment.
- Containment decision, approver, timestamp.
- Actions taken, identity used, resource IDs.
- Before/after state and verification outcomes.
- Business impact, residual risks, accountable owners.
- Subsequent changes and handoff.

Do not edit timelines based on speculation and treat them as observed events. If a timestamp is only estimated, mark it as estimated.

## 9. Evidence Preservation: Containment Can Destroy Traces

A decision to "delete the pod immediately" may stop a running process, yet destroy volatile memory, network connections, temporary files, or investigative context. Conversely, waiting for a perfect forensic image while data continues to be exfiltrated can increase damage.

**Speed of containment and evidence preservation must be balanced** under incident command and forensic policy.

### 9.1. Volatile and Fragile Evidence Sources

| Source | Risk During Containment |
|---|---|
| **Memory/process state** | Restart/shutdown can lose volatile artifacts |
| **Ephemeral container/pod** | Pod deletion can lose filesystem and identity context |
| **Queue/in-flight messages** | Purging queues can erase chain of events or job payloads |
| **Session/token state** | Revocation can alter state needed for correlation |
| **Short-retention logs** | Pipelines may rotate or drop logs before investigation |
| **Cloud audit/config history** | Resource changes or retention limits may affect traceability |
| **Object storage** | Deletion/overwriting may lose originals, versions, metadata |
| **Endpoint network connections** | Isolation drops active connection evidence |
| **Cache/temporary files** | Flushing can erase indicators or side-effect artifacts |

### 9.2. Practical Rules

- Identify critical evidence **before making changes when conditions allow**.
- Prefer read-only snapshots, log exports, immutable evidence storage, and timestamps.
- Do not accidentally run cleanup/garbage-collection scripts that erase traces.
- Use isolation options that preserve host/pod state where feasible and aligned with risk.
- Record containment actions themselves since they alter evidence.
- Do not continue exploiting/reading unauthorized data to "gather more proof" out of scope.
- For severe incidents, coordinate with forensic specialists on chain of custody.

### 9.3. Conceptual Chain of Custody

An evidence record requires source, collector, timestamp, method, storage location, handoff trail, and appropriate integrity checks. Hashing a file detects byte alterations but **does not prove the file came from the right source**; provenance and access/audit controls are required.

### 9.4. When Must Trade-Offs Be Accepted?

If an actor is mass-deleting data, immediate isolation may outweigh capturing a memory snapshot. The rationale must be clearly documented: **what was observed, what harm needed stopping, what evidence might be lost, and who decided**. After containment, continue collecting remaining evidence per procedure.

## 10. Containment at the Network Layer

Network containment aims to **restrict communication paths that could serve intrusion, lateral movement, command-and-control, or exfiltration**.

### 10.1. Common Measures

- Quarantine hosts/workloads via EDR or dedicated network segments.
- Adjust firewalls/security groups/NSGs to restrict in-scope ingress/egress.
- Sever peering/routes or block specific destinations per authority.
- Block or restrict public ingress to a sensitive endpoint.
- Restrict outbound proxy or DNS access paths where appropriate.
- Restrict network access to secret stores/management planes.
- Apply rate limiting/WAF mitigation for evidenced traffic patterns.

### 10.2. Do Not Treat IP as Absolute Identity

In school systems, many learners may share a NAT/proxy; attackers may rotate IPs. Blocking a single IP can disrupt legitimate users while the actor switches paths. Combine verified identity/session, resource scope, and network context; never treat a standalone IP as proof of actor identity.

### 10.3. Kubernetes NetworkPolicy Has Limitations

A Kubernetes NetworkPolicy can restrict traffic **when the CNI supports enforcement**. Applied policies typically combine as a union of allowed paths. A policy named `default-deny` is insufficient if another policy permits egress or the service retains paths outside policy scope.

### 10.4. Testing Network Containment

In an authorized environment, using organization-controlled destinations/test services:

- Connections prohibited under the threat scenario no longer succeed.
- Legitimate connections to DB/queue/monitoring continue working.
- Ingress, egress, service mesh, proxies, and IPv4/IPv6 where relevant are all verified.
- Newly recreated replicas/pods still receive the corresponding policy.
- Network rule changes are audited and reconcilable with the source of truth.

Wide scans, floods, or accessing third-party networks are unnecessary to verify a control.

## 11. Identity, Credential, and Session Containment

When a credential is suspected exposed, **blocking an IP or resetting a password alone** may be insufficient. The actor may still hold access tokens, refresh tokens, API keys, session cookies, IAM role sessions, or workload impersonation rights.

### 11.1. Privilege Types to Evaluate

| Mechanism | Containment Question |
|---|---|
| **Password** | How does resetting/disabling the account affect active sessions? |
| **Session cookie** | Can server-side sessions be revoked? How are cookies managed? |
| **Access JWT** | Do self-contained tokens stay valid until expiry, or are denylists/introspection present? |
| **Refresh token** | Can the token family be revoked to prevent issuing new access tokens? |
| **API key** | Is the key active across multiple integrations, pipelines, or environments? |
| **Cloud IAM role session** | Do short-lived credentials live until expiration or policy change? |
| **Service account token** | Can workloads obtain a new token/identity after restart? |
| **OAuth client credentials** | Which secrets/certificates, scopes, grants, and sessions are affected? |
| **Workload trust policy** | Can unintended principals assume/impersonate the role? |
| **MFA/recovery factor** | Are there unauthorized changes needing revocation/verification? |

### 11.2. Specifically for Self-Contained JWTs

Many access JWTs are verified locally by resource servers via signature/expiry and claims. **Changing a password does not necessarily invalidate already-issued tokens immediately**, unless the system has proper revocation/introspection/versioning controls. Evaluate TTL, key rotation, issuer, audience, cached authorization, and session-blocking mechanisms according to the actual architecture.

### 11.3. Do Not Rotate Keys Blindly

Key rotation can affect client compatibility, encrypted data, and availability. For signing keys, rotating may invalidate unrelated tokens; for encryption keys, disabling or accidentally deleting a key can render data undecryptable. Distinguish **revoking compromised credentials**, **rotating key material**, and **recovering/re-encrypting data**, with owners and rollback/roll-forward plans.

### 11.4. Minimizing Blast Radius

A sound plan revokes the specific principal, temporarily narrows role permissions, blocks trust relationships, rotates confirmed credentials, and monitors suspicious sessions. If impact scope is unknown, expand investigation rather than locking out all users by default.

### 11.5. Evidence of Effectiveness

- Before/after identity/session states and policy versions.
- Evidence that old tokens/credentials **can no longer perform prohibited actions** in safe tests.
- Inability to issue new tokens from revoked credentials.
- Logs showing attempted use denied per expected behavior.
- Legitimate users can still log in and operate per security policy.
- Key/secret/cache propagation status and residual risks documented.

## 12. Containment on Endpoints and Suspected Compromised Workloads

A host or workload may hold an actor's running processes, credentials, tools, or connections to other systems. When compromise is suspected, an automatic reflex to "delete the instance right away" is not always appropriate.

### 12.1. Isolation Levels

| Level | Actions to Consider | Pros and Cons |
|---|---|---|
| **Enhanced monitoring** | Increase endpoint/process/network visibility | Low disruption but does not stop damage |
| **Restricted network** | Permit only approved admin/forensic channels | Preserves system for investigation, but must verify no bypass |
| **EDR isolation** | Use EDR isolation capability | May preserve certain admin channels; depends on agent/policy |
| **Service disable/quiesce** | Stop affected function/process | Reduces impact but may lose volatile state |
| **Workload quarantine** | Move to isolated control zone | Requires managing ingress/egress, identity, and data |
| **Shutdown/rebuild** | Stop or replace with trusted image | Rapidly cuts activity but easily loses evidence |

### 12.2. Decisions Depend on Threat and Evidence

For malware actively deleting data, immediate blocking may outweigh memory acquisition. For unconfirmed suspicion, network isolation can preserve investigative capability without deleting the instance. These decisions belong to authorized incident response procedures, never mechanical reflexes.

### 12.3. Do Not Trust a Suspected Compromised Host

Logs/metrics from a compromised host may be deleted/altered by the actor; corroborate with independent sources such as cloud control-plane logs, network telemetry, identity events, or protected snapshots. Do not run scripts from unknown sources on a suspected compromised host for "quick diagnosis."

### 12.4. How to Verify

- Suspected resource/workload no longer communicates with prohibited destinations.
- Authorized investigative channels continue working per runbook.
- No replacement workload auto-spawns bypassing old policies.
- Host-bound identities/credentials are reviewed separately.
- Impact on customers, autoscaling, health checks, and monitoring is documented.
- Necessary volatile evidence was preserved where conditions allowed.

## 13. Containment in the Cloud: IAM, Resources, and Control Plane

Cloud incidents can spread across services without the actor ever logging into a host. For example, an exposed workload identity with permissions to read storage, alter routes, create VMs, or assume roles into another account.

### 13.1. Containment Layers to Consider

| Layer | What to Restrict | Verification Evidence |
|---|---|---|
| **Principal/role** | Credentials, trust, effective permissions | Old credential denied, policy snapshot |
| **Resource policy** | Bucket/key/queue grants and public access | Read/write tests, actual resource policy |
| **Network/edge** | Security groups, firewalls, ingress/egress | Allowed/denied test flows |
| **Compute/workload** | VM/container/serverless execution | Revision, isolation status, runtime identity |
| **Control-plane changes** | Creating/deleting/managing new resources | Audit events, denied management actions |
| **Cross-account access** | Assume/impersonation and shared resource trust | Trust-policy review/test |
| **Evidence retention** | Logs, snapshots, audit trails | Protected log copies, chain of custody |
| **CI/CD and IaC** | Unauthorized deployments and config changes | Branch/pipeline controls, approved revisions |

### 13.2. IAM Is Not the Only Layer

Blocking one identity policy is insufficient if the attacker has another key, an active role session, a resource policy allowing another principal, or objects already copied to another location. Inventory principals, resources, sessions, and data paths per the threat model.

### 13.3. Provider Propagation and Eventual Consistency

Policy changes may take time to propagate depending on provider/service. **"Policy update API succeeded" does not mean all requests are immediately blocked.** Verify via effective permission tests using synthetic accounts/data while maintaining monitoring during state transitions.

### 13.4. Cloud Break-Glass Operations

Emergency privileges must carry auditing, time limits, approvals per policy, and post-action review. Do not leave permanent admin accounts added behind. If security accounts/identity providers show signs of compromise as well, use prepared independent channels and identities per organizational procedures.

### 13.5. Do Not Delete Resources Before Determining Investigative Needs

VM snapshots, cloud audit config history, object versions, and serverless revisions can hold vital evidence. When damage must be stopped, prefer less evidence-destructive measures if feasible; deletion/rebuild decisions must be recorded and coordinated with forensics/recovery.

## 14. Containment in Kubernetes and Container Orchestration

Kubernetes involves multiple controllers and ephemeral resources. Isolating one Pod does not guarantee a Deployment, CronJob, or HPA will not spawn a new Pod from the old template.

### 14.1. Scope to Determine

- Cluster, namespace, Deployment/StatefulSet/DaemonSet/Job/CronJob.
- Pods, init containers, sidecars, image IDs/digests, and service accounts.
- NetworkPolicies, CNI, ingress/gateway, service mesh policies.
- RBAC and workload identity linked to cloud IAM.
- ConfigMaps, Secrets, volumes, storage attachments.
- Admission policies, mutating webhooks, and controllers.
- Replicas/regions/availability zones sharing the same image/config.

### 14.2. Measures to Consider

| Action | When Helpful | Key Caveats |
|---|---|---|
| Restrict ingress to service/route | Vulnerability lies at public entry point | Direct routes, other gateways, internal callers |
| Egress quarantine for suspected compromised pods | Need to block outbound connections | CNI, other policies, DNS/proxies, allowed forensic path |
| Pause CronJob/worker consumption | Stop further processing of risky messages | Running jobs and queue backlog remain |
| Roll out privilege-restricted config | Need sustained containment | Old pods, restarts, admission, other namespaces |
| Replace workload identity | Credential/role at risk of abuse | Old tokens, cloud sessions, effective policies |
| Block affected image/config | Prevent redeploying dangerous components | Admission/CI policy, rollback side effects |
| Isolate node/host via platform controls | Suspected node/runtime compromise | SLO, control-plane impact, evidence preservation |

### 14.3. "Delete Pod" Does Not Necessarily Solve It

If a Deployment controller spawns a new Pod using the same image/config/secret, the problem can reappear. Deletion can also destroy volatile evidence. When deciding on isolation, consider the **resource controller** and deployment source, not only the running Pod.

### 14.4. NetworkPolicy Does Not Block All Traffic by Default

A default-deny policy only takes effect under supported platform conditions; multiple policies can combine additively to allow extra traffic. NetworkPolicy also has limitations regarding host/network paths and cloud services depending on the CNI. Test actual behavior and document scope.

### 14.5. Illustrative Read-Only Inventory

```bash
# Read-only commands; use only on authorized Kubernetes contexts.
kubectl -n learning get deployments,statefulsets,daemonsets,jobs,cronjobs -o wide
kubectl -n learning get pods -o wide
kubectl -n learning get networkpolicies
kubectl -n learning get serviceaccounts

# Inspect running image identities; not an isolation test by itself.
kubectl -n learning get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.imageID}{" "}{end}{"\n"}{end}'
```

These commands **do not alter the system themselves**, yet can expose sensitive topology; results must be protected. They only establish scope, without proving containment is effective.

## 15. Containment at the Application Layer and API Gateway

Many incidents do not start from infrastructure compromise, but from business logic, authorization flaws, wrong feature flags, or an under-controlled API.

### 15.1. Potential Cut Points

- Feature flag disabling a specific sensitive export/import function.
- Gateway blocking unauthorized routes/methods/actors.
- Service layer enforcing authorization and denying prior to side effects.
- Legacy API versions disabled or scope-restricted.
- Workers accepting only jobs with valid state/authorization.
- Download API checking tenant ownership/ACL before returning files.
- Idempotency and rate limits preventing repeated high-impact actions.

### 15.2. Gateway Blocking Is Insufficient If Bypass Paths Exist

A route may be invoked via service-to-service calls, workers, batch scripts, admin endpoints, GraphQL resolvers, or queues. If the gateway blocks a path while internal clients can still invoke the service, containment may be incomplete.

A **security invariant** should describe the **prohibited behavior**, not solely an HTTP response. For example: "Tenant A accounts must never create or receive Tenant B export files, including via API v1, workers, and download links."

### 15.3. Read-Only Mode Is a Conditional Option

If unauthorized data modification/deletion is suspected, switching a service to read-only may be considered. However, this mode must span database writes, asynchronous jobs, admin operations, and alternate paths; merely hiding a UI button is not trustworthy containment.

### 15.4. Avoid False-Safety Responses

```text
HTTP status: 403 Forbidden
DB:            unauthorized_export_job_created = true
Queue:         unauthorized_message_published = true
Worker:        pending / may process
Storage:       no file yet
```

The state above **has not achieved containment** because impact can continue in the backend. Control jobs/queues/workers and assess already-created files or signed URLs.

## 16. Queues, Workers, and Asynchronous Side Effects

Modern systems often create effects *after* the HTTP response. Hence containment cannot merely stop new requests.

### 16.1. Lifecycle of an Export Job

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant DB as Job DB
    participant Q as Queue
    participant W as Worker
    participant S as Object Storage
    U->>A: Request export
    A->>DB: Create job
    A->>Q: Publish
    A-->>U: 202 or error
    Q-->>W: Consume
    W->>S: Write file
    W->>DB: Completed
    Note over A,S: Containment blocking only new API calls may miss queued/in-flight jobs
```

### 16.2. States That Must Be Examined

| State | Ongoing Risk | Required Measures and Evidence |
|---|---|---|
| **New request** | API creates new unauthorized jobs | Block route/authz + negative tests |
| **Queued** | Old jobs have not run yet | Quarantine/hold by job identity, keep evidence |
| **In-flight** | Worker is currently generating file | Safe pause/cancel policy, inspect side effects |
| **Retry/dead-letter** | Job may rerun after failure | Inspect retry/dead-letter queues |
| **Completed** | File already exists | Inspect ACLs, download links, object lifecycle |
| **Signed link issued** | Link may remain usable despite new API block | TTL/revocation design, storage policy |
| **Reconciler/batch** | Scheduler may recreate jobs | Pause regeneration path per policy |
| **Cache** | Stale data/reports still served | Invalidate or restrict access with verifiable checks |

### 16.3. Do Not Blindly Purge Queues

Deleting an entire queue can destroy evidence and legitimate work. One approach is pausing consumers, snapshotting state, classifying jobs by owner/tenant/authorization, and handling per runbook. The exact option depends on queue type, durability, retention, pause capabilities, and business impact.

### 16.4. Idempotency and Event Replay

When APIs/workers reopen, retries or replays can generate unintended side effects if idempotency is not enforced. Containment handoff to recovery should require **replay controls, duplicate handling, and execution-time authorization** per business policy.

### 16.5. Understanding Revocation Policy

If a teacher's permissions are revoked after creating a legitimate job, how should the worker handle it? Some systems require re-evaluating permissions at execution time; others rely on an approved authorized snapshot. Rules must be defined beforehand rather than arbitrarily assuming one model fits every business workflow.

### 16.6. Verifying Without Destroying Real Data

In staging using synthetic jobs/data, verify the queue receives no new unauthorized jobs; workers produce no files; legitimate jobs still process after containment if permitted. Production verification must respect environment and risk, never generating exports over real student records.

## 17. Data and Object Storage: Blocking Access, Preserving Integrity

For data-related incidents, containment must address **sources**, **copies**, **distribution paths**, and **effective permissions**.

### 17.1. Frequently Missed Data Paths

- Application download APIs and legacy API versions.
- Public/private bucket policies and object ACLs.
- CDNs/caches serving stale content.
- Unexpired signed URLs or presigned access tokens.
- Storage replication, backups, or exports in other accounts/regions.
- Internal services using overly broad IAM roles.
- Data pipeline/BI/reporting integrations or scheduled exports.
- Temporary files on workers/nodes.
- Database snapshots, object versions, and data lakes.

### 17.2. Containment Objectives

| Security Property | Objective | Evidence |
|---|---|---|
| **Confidentiality** | No unauthorized actor continues reading data | Negative download/IAM tests, access logs |
| **Integrity** | No unauthorized actor continues modifying/deleting | Denied write/delete tests, object versions/states |
| **Retention** | Evidence is not accidentally deleted | Object versions, retention/hold records |
| **Recovery** | Valid data remains recoverable | Backup integrity and restore plans |
| **Tenant isolation** | No cross-tenant mixing of objects/keys | App tests + resource policies/effective identities |

### 17.3. Encryption Does Not Replace Access Containment

A bucket encrypted at rest still returns plaintext to an improperly authorized principal. Enabling SSE/KMS does not automatically block BOLA, already-issued signed URLs, or overly broad cloud IAM roles. Containment must target the actual access paths.

### 17.4. Caution Around Key Lifecycle

Disabling/deleting encryption keys may block some operations yet also make recoverable data undecryptable. Do not use key deletion as an instant containment fix without impact assessment and approval. Prefer restricting key-usage or identity permissions per policy with verification.

### 17.5. Traces of Prior Access

Containment stops **ongoing impact**; it cannot recall copies already taken beforehand. Investigate the scope of already-accessed data and notification/data-protection obligations per organizational procedures; never declare "no further leakage" merely because an endpoint was closed.

## 18. Containment for Ransomware, Data Destruction, and Lateral Movement

In incidents involving suspected ransomware or actors capable of modifying/deleting resources, the top priorities are typically **limiting spread and protecting trusted recovery copies**.

### 18.1. Core Principles

- Identify affected hosts/accounts/shares via evidence.
- Isolate propagation paths per runbook, avoiding unnecessary impact on unrelated systems.
- Restrict potentially abused credentials and privileges.
- Protect backups, immutable recovery points, and backup administration privileges.
- Do not unilaterally wipe/reinstall entire systems without forensic coordination.
- Assess external dependencies, identity providers, remote management, and backup networks.
- Check whether the actor can regain access through alternate channels.

### 18.2. Ransomware Containment Differs from "Restoring Files"

A restore can bring data back while the actor still holds credentials, persistence, or administrative access. Investigation and eradication must precede or tightly coordinate with recovery into a trusted environment. Restoring early onto a still-compromised network can lead to repeated data destruction.

### 18.3. Avoid Uncontrolled Destructive Measures

Mass power-offs, wipes, key deletions, or resets can impair evidence and availability. When an actor is causing severe ongoing damage, emergency actions may be required, yet must follow authority, prior preparation, and recorded rationale.

### 18.4. Outcomes to Prove

No additional hosts/resources enter the blast radius within monitoring scope; identified lateral movement paths are restricted; unauthorized data deletion/modification permissions are blocked in controlled tests; backups and critical systems are protected per objectives.

**A signal of "no more alerts" is insufficient**, because monitoring itself may be compromised or lack coverage across all resources.

## 19. Containment for Denial-of-Service and Resource Abuse

In DoS/DDoS incidents, overly broad blocking can cause a self-inflicted outage for legitimate users. The goal is reducing harmful traffic **while preserving capacity for critical needs**.

### 19.1. Options to Consider

- Controlled rate limits, quotas, and circuit breakers.
- Service-aligned WAF/CDN/upstream DDoS protection.
- Load shedding prioritizing non-essential endpoints.
- Limiting creation of resource-heavy jobs or duplicate exports.
- Separating queues/service tiers between critical and secondary workloads.
- Scaling capacity where appropriate to absorb legitimate traffic.
- Monitoring traffic sources and queue/DB health to locate bottlenecks.

### 19.2. Do Not Block All Users Sharing One IP

Many learners may share a school network, proxy, or NAT. An IP-based blanket block can knock out exams for an entire school. Select rate policies by identity, endpoint/action, tenant, device/session context, and business limits where appropriate.

### 19.3. Defining Success

Not simply "traffic dropped," but measuring:

- SLOs/SLAs and error rates of critical learning/exam workflows.
- API latency and queue depth.
- Volume of harmful/unauthorized requests restricted.
- Number of legitimate users impacted by mitigation.
- Continued operation of monitoring and incident response.

### 19.4. Automated Measures Require Guardrails

Auto-blocking driven by alerts with false positives can become a DoS tool itself. Enforce time limits, scope bounds, appropriate approvals, exceptions, and reversibility once traffic is confirmed legitimate.

## 20. Containment for Supply-Chain or Deployment Compromise

If artifacts, CI/CD credentials, or deployment pipelines are suspected of abuse, stopping one container may be insufficient because automated systems continue deploying the problematic image.

### 20.1. Related Surfaces

| Surface | Risk | Containment Consideration |
|---|---|---|
| **CI identity/secret** | Abuser can build/publish/deploy | Scoped revocation/restriction of permissions and tokens |
| **Artifact registry** | Forged or replaced image/package | Quarantine/restrict promotion, verify digests/provenance |
| **CD controller** | Reconciles dangerous version back | Pause or control deployment paths per policy |
| **Source repository** | Unauthorized changes/branch bypass | Restrict write/publish, audit approvals |
| **Runtime workloads** | Affected image still running | Digest inventory, isolate or roll out safe artifact |
| **Service account** | Malicious artifact may hold broad privileges | Least privilege/credential containment |
| **Rollback path** | Automated rollback reintroduces defective image | Block known-bad digests at gates/admission when appropriate |

### 20.2. Digests and Runtime Inventory

Do not record only the `latest` image tag. For container artifacts, compare digests when auditing deployed releases. Rebuilding a release candidate while an old CronJob still runs the affected image leaves containment incomplete.

### 20.3. Containment Differs from Verifying Clean Builds

Blocking new deployments reduces risk, yet does not prove source/build infrastructure is clean. Investigate and restore the trust chain, credentials, artifact provenance, release approvals, and all locations still running affected artifacts before resuming normal pipelines.

## 21. Trade-Offs: Reducing Damage vs. Keeping Systems Operational

### 21.1. Decision Comparison Table

| Option | Risk Prevention Effectiveness | Availability Impact | Evidence/Forensics | What Must Be Checked |
|---|---|---|---|---|
| Lock a suspected compromised identity | Good if identity is primary path | Low–moderate depending on permissions | Preserves logs, alters session state | Tokens/alternate identities |
| Disable export API | Blocks new requests via that API | Export feature disrupted | Logs usually preserved | Queues, workers, links, and legacy APIs |
| Isolate pod network | Limits communication | May affect jobs/health | Can preserve process state | Policies, CNI, autoscaling |
| Shut down entire cluster | Can stop many impacts | Very high | Loses volatile evidence | Recoverability and affected tenants |
| Restrict bucket policy | Blocks certain read/write paths | Impacts legitimate downloads | Versions/logs usually retained | IAM, signed URLs, replicas |
| Revoke CI credential | Restricts unauthorized deploys | Pipeline temporarily halted | Audits generally preserved | Other tokens, active sessions |
| Narrow rate limit | Curbs abuse with moderate impact | Depends on traffic | Preserves observability | False positives, shared IPs |
| Disable all authentication | Not valid containment | Destroys security control | N/A | Never use as a workaround |

### 21.2. Business Priorities Must Be an Input

During an ongoing exam, availability demands may be very high; yet exam score confidentiality is also critical. Evaluate:

- Which features can be temporarily disabled without halting the entire exam?
- Is there a temporary read-only or manual-approval option?
- Do affected users need notification, and who approves?
- Can the suspected affected tenant be isolated from other tenants?
- Do blocking measures impair audit logs or backup readiness?

### 21.3. Do Not Select Containment Based on a Single Metric

Lower request counts, fewer alerts, or normal CPU **do not prove data exfiltration was stopped**. Every decision needs explicit security properties and acceptance criteria. Operational and security signals must be reviewed together.

## 22. End-to-End Example: Containing a Cross-Tenant Scoreboard Export Incident

### 22.1. Hypothetical Architecture

A Java/Spring Boot SaaS platform hosts two school tenants A/B. Users hold learner, teacher, and tenant admin roles; the system includes:

- **Gateway/Ingress:** HTTPS routing and partial authentication.
- **Identity provider:** access/refresh tokens, sessions, and role assignments.
- **Result service:** grade lookup and updates.
- **Report service:** creates PDF export jobs.
- **PostgreSQL:** class data, ownership, and jobs.
- **Queue:** publishes/consumes export events.
- **Report worker:** generates PDFs in object storage.
- **Download service:** authorizes file downloads.
- **Cloud IAM/KMS:** identities, object permissions, and encryption.
- **Audit/logging:** security events, request IDs, cloud activity.

```mermaid
flowchart TD
    U["Teacher A / Tenant A"] --> GW["Gateway / Ingress"]
    GW --> R["Result Service"]
    GW --> API["Report API"]
    API --> DB[("PostgreSQL jobs + tenant ownership")]
    API --> Q["Export Queue"]
    Q --> W["Report Worker"]
    W --> S[("Object Storage")]
    GW --> DL["Download Service"]
    DL --> S
    ID["Identity Provider"] --> GW
    ID --> API
    IAM["Cloud Workload IAM"] --> W
    R --> AUD["Security logs / SIEM"]
    API --> AUD
    W --> AUD
    DL --> AUD
```

### 22.2. Detected Incident

Illustrative test/timeline:

| Milestone | Observation |
|---|---|
| T0 | SOC receives alert on multiple cross-tenant access attempts |
| T1 | Logs on `/api/v1/reports/{id}` show successes violating ownership |
| T2 | Some `POST /api/reports/export` requests return `403`, yet DB contains unauthorized jobs |
| T3 | Queue/workers continue processing previously published jobs |
| T4 | A file is created in object storage using **synthetic** data in staging |
| T5 | Incident commander requests restricting export/download and verifying impact paths |

Milestones are **simulated educational data**, not a real incident. In production, never use real learner data to reproduce issues.

### 22.3. Risk and Security Objectives

**Risk:** an actor from tenant A can read or export tenant B results via legacy API/async paths.

**Immediate containment objective C-01:** no new unauthorized request successfully creates a report job/file.

**Objective C-02:** already queued/in-flight jobs do not continue generating or distributing unauthorized files.

**Objective C-03:** already generated files or signed URLs can no longer be downloaded by unauthorized actors per policy.

**Objective C-04:** unrelated learning/exam flows remain operational within approved business limits.

**Objective C-05:** preserve audits, job states, object versions, and cloud changes for investigation.

### 22.4. Measures That Can Be Coordinated

| Surface | Applicable Short-Term Containment | Must Evaluate |
|---|---|---|
| **Gateway** | Restrict in-scope public routes/export methods | Internal/direct access and legacy API versions |
| **Report API** | Feature flag switching export to deny/approval-only | Config propagation and side effects |
| **Queue** | Pause/hold jobs with risk indicators | In-flight/retry/dead-letter and legitimate work loss |
| **Worker** | Block processing jobs lacking authorization via temporary rule | Enforcement across all replicas and schedulers |
| **Download** | Restrict URL issuance and enforce ownership | Existing links, CDN/cache |
| **Storage** | Restrict ACL/IAM on sensitive objects | Signed URLs, replication/backup, and admin rights |
| **Identity** | Revoke sessions/credentials with linked evidence | Other principals and token TTLs |
| **Monitoring** | Increase auditing on export/download/job states | Avoid logging PII or tokens; collector health |

In a real scenario, select an effective subset of actions rather than all simultaneously. Intervention depth must align with authority, business impact, and incident command.

### 22.5. A Feature Flag Only Has Value If Controlled

In the application, a temporary flag may restrict sensitive export functionality, **provided enforcement spans the service and alternate paths**. Illustrative logic:

```java
// Java pseudocode: interfaces and types are hypothetical.
// Not a production-ready implementation.
public ExportResult requestExport(
        AuthenticatedActor actor,
        UUID classId) {

    if (incidentControls.isExportSuspendedFor(actor.tenantId())) {
        securityAudit.record(
            actor, "EXPORT", "DENY_INCIDENT_CONTAINMENT", classId
        );
        throw new ExportTemporarilyUnavailableException();
    }

    // Authorization remains mandatory even when the flag is off.
    classPolicy.requireExportPermission(actor, classId);

    // Only after checks, create job/event within an appropriate transaction.
    return exportJobs.createAuthorized(actor, classId);
}
```

**Limitations of example:** `incidentControls`, `classPolicy`, `securityAudit`, and `exportJobs` are hypothetical abstractions. Flags must never enable bypassing authorization; backend workers/downloads must still enforce permissions by design. If the system cannot read containment configuration, define fail-safe behavior for sensitive features per availability/security requirements rather than failing open arbitrarily.

### 22.6. Blocking Before Side Effects

An endpoint may return `403` yet still have created a job beforehand. To verify containment, test:

- Are rejected requests properly aligned with policy?
- Did the DB gain any unauthorized jobs?
- Did the queue receive a new message from that request?
- Did a worker start or complete an unauthorized job?
- Did storage receive a new file or new signed URL?
- Does the audit record accurately reflect the actual outcome?

**Returning an HTTP error is not proof of containment if backend side effects still occur.**

### 22.7. Inspecting Backlogged Jobs

If the queue holds jobs predating containment:

1. Identify queues, consumers, job states, and counts within scope.
2. Preserve metadata needed for forensics and ownership investigation.
3. Classify authorized/unauthorized/unknown jobs using trusted data.
4. Pause or quarantine risky processing paths per runbook.
5. Check retry/dead-letter reprocessing and scheduled jobs.
6. After policy fixes, plan safe replay or authorized removal.
7. Record any decisions affecting legitimate users' jobs.

Do not purge the queue solely because classification is hard, unless the decision is substantiated and approved under policy.

## 23. Verification: Proving Containment Is Effective

**Containment verification** must prove **harm paths are actually restricted**, not merely that configuration changes were recorded.

### 23.1. Chain of Evidence

**Detection → risk objective → containment decision → change/action → observed runtime state → negative/positive tests → telemetry → residual risk → review.**

| Level | Question | Evidence |
|---|---|---|
| **Authorization** | Did the executor have authority to make the change? | Runbook, incident command approval |
| **Action** | Which measure was applied and when? | Change record, cloud audit, deployment event |
| **Declared state** | Did desired configuration change? | PR, policy document, feature flag revision |
| **Applied state** | Did every in-scope object receive the change? | Pod/resource inventory, active versions |
| **Effective behavior** | Does the harm path still work? | Negative access/network/worker tests |
| **Availability** | Were business-critical functions overly disrupted? | Positive tests, SLO/health metrics |
| **Evidence preservation** | Are necessary traces safely retained? | Snapshot/log retention, custody records |
| **Residual risk** | Which tokens, jobs, routes, or copies remain? | Gap inventory, owners, monitoring |
| **Continuous monitoring** | Does the measure stay effective? | Alert tests, drift, exception expiry |

### 23.2. Positive and Negative Tests Complement Each Other

**Negative tests** verify that prohibited actors/workloads can no longer perform risky actions.

**Positive tests** verify that legitimate actors/workloads continue working as policy allows, reducing the risk of rushed rollbacks or unintended outages.

| Case | Test in Simulated Environment | Expected |
|---|---|---|
| CT-01 | Teacher A exports class B | Denied with no job/message/file |
| CT-02 | Teacher A downloads tenant B report | Denied, no data returned |
| CT-03 | Already-queued unauthorized job | Not processed/output while containment applies |
| CT-04 | Retry/DLQ of unauthorized job | Causes no side effects on replay |
| CT-05 | API v1 and service-to-service path | No bypass within scope |
| CT-06 | Existing synthetic signed link expired/restricted | Access denied per policy |
| CT-07 | Teacher A reads own results | Still allowed if that function is not restricted |
| CT-08 | Health/readiness of result-service | Still meets policy or outage documented |
| CT-09 | Tenant B performs legitimate actions | Unaffected outside containment decision |
| CT-10 | New pod/restarted worker | Containment config still applied |
| CT-11 | Suspected abused workload identity | Denied out-of-scope actions using test data |
| CT-12 | Audit/monitoring receives test event | Logs/alerts continue functioning |

### 23.3. Verification Must Be Accurately Scoped

Testing on one staging replica does not prove production clusters, all regions, all service accounts, or all API versions are blocked. Record **scope, configuration version, workload identity, artifact digest, and time**. If not fully tested, record `PARTIAL/INCONCLUSIVE` per policy.

### 23.4. Checking Alternate Paths

A service may be reachable through:

- Public gateway.
- Internal ingress/service DNS.
- Admin API or legacy API versions.
- Queues/CronJobs/schedulers.
- Backoffice integrations.
- Object-storage direct links or CDNs.
- Caches/replicated data.

Blocking only one path is insufficient to conclude the **end-to-end security invariant** is protected.

### 23.5. Verification Must Not Increase Damage

Tests must stay within authorized scope using test accounts and synthetic objects; never exfiltrate real data or craft destructive payloads to "prove" a control. If production testing is mandatory, follow a plan with bounded impact and stop conditions.

## 24. Executable and Auditable Containment Runbook

A runbook is a controlled guide, not a replacement for contextual judgment. The template below focuses on decision structure rather than a script mutating live resources.

### 24.1. YAML Runbook Sample

```yaml
runbook_id: "IR-CONT-DEMO-001"
title: "Containment suspicious cross-tenant export"
version: "v1-demo"
status: "ILLUSTRATIVE_NOT_APPROVED"
scope:
  environment: "staging-isolated"
  services:
    - "report-service"
    - "report-worker"
    - "report-download"
  resources:
    - "export-jobs"
    - "export-queue"
    - "synthetic-report-storage"
trigger:
  description: "Evidence of unauthorized cross-tenant export path"
  evidence_needed:
    - "Observed request/action and ownership"
    - "Relevant job/queue/storage effects"
authority:
  incident_commander: "<assigned-incident-lead>"
  executing_teams:
    - "application-owner"
    - "platform-on-call"
  approval_reference: "<incident-authority-and-approval>"
objectives:
  - "Stop new unauthorized export side effects"
  - "Prevent queued jobs from creating unauthorized files"
  - "Preserve logs and job evidence"
  - "Keep unrelated learning/assessment services available"
steps:
  - id: "C01"
    action: "Confirm initial evidence and record resource scope"
    owner: "incident-response"
  - id: "C02"
    action: "Apply approved export restriction at relevant boundaries"
    owner: "application-owner"
  - id: "C03"
    action: "Hold or quarantine suspicious queued work safely"
    owner: "platform-on-call"
  - id: "C04"
    action: "Restrict unauthorized download/storage access"
    owner: "cloud-security"
  - id: "C05"
    action: "Preserve audit and before/after state"
    owner: "forensic-evidence-custodian"
  - id: "C06"
    action: "Run authorized negative and positive control tests"
    owner: "security-verification"
  - id: "C07"
    action: "Review residual risk and hand off to root-cause fix"
    owner: "incident-commander"
stop_conditions:
  - "Unexpected impact to non-test data"
  - "Business-critical outage beyond authorized scope"
  - "Containment validation fails"
reassessment:
  cadence: "<incident-defined-interval>"
  triggers:
    - "New affected API version or region"
    - "Token/job/file bypass"
    - "Monitoring or collector failure"
    - "Recovery or rollback action"
evidence:
  storage: "restricted-incident-evidence"
  redact_secrets_and_personal_data: true
  retain_under_policy: "<approved-evidence-policy>"
```

Values here are hypothetical; **do not treat the sample as an approved operational command**. Each organization requires accountable owners and appropriate resources/authorizations.

### 24.2. Sequential Checklist

**Before action**

- [ ] Incident ID, owner, severity/confidence, and initial scope defined?
- [ ] Execution authority and escalation/approval points confirmed?
- [ ] Ongoing harm risk and cut points identified?
- [ ] Evidence preservation plan aligned with urgency?
- [ ] List of dependencies and business-critical services available?
- [ ] Stop conditions, on-call contacts, and temporary recovery plan ready?

**During action**

- [ ] Timestamps, actions, identities, resources, and before-states recorded?
- [ ] Only objects within approved scope modified?
- [ ] Alerts, health, log delivery, and data impact monitored?
- [ ] Both primary and risky alternate paths addressed?
- [ ] Failed actions or pending propagations recorded?
- [ ] Avoided accidentally deleting evidence/jobs/snapshots?

**After action**

- [ ] Actual/effective state re-read and negative tests executed?
- [ ] Positive tests executed for out-of-scope business workflows?
- [ ] Queues, workers, caches, storage/signed URLs verified where relevant?
- [ ] Residual risks, owners, and re-verification deadlines assigned?
- [ ] Evidence linked to incident, cloud changes, and releases?
- [ ] Eradication plan, recovery criteria, and reopen rule on rollback ready?

## 25. Containment Evidence Record and Assurance Case

### 25.1. Illustrative Evidence Record

```yaml
containment_record_id: "IR-CONT-REC-DEMO-01"
incident_id: "IR-DEMO-2026-11"
security_objective: "Do not create or distribute cross-tenant reports"
scope:
  service: "report-service"
  environment: "staging"
  cluster: "<cluster-id>"
  namespace: "learning"
  tenant_fixtures: ["tenant-A", "tenant-B"]
  artifact_digest: "sha256:<observed-image-digest>"
initial_evidence:
  - "restricted://<redacted-request-and-response>"
  - "restricted://<job-queue-state-before>"
  - "restricted://<cloud-access-logs>"
decision:
  type: "short-term-containment"
  description: "Suspend affected export path and unauthorized job processing"
  decided_by: "<authorized-incident-commander>"
  approved_at: "<UTC-timestamp>"
action:
  source_change: "<reviewed-change-or-emergency-record>"
  applied_at: "<UTC-timestamp>"
  executed_by: "<authorized-workload-or-operator>"
validation:
  negative_cases:
    - "cross-tenant-new-export-denied-no-side-effects"
    - "queued-unauthorized-job-not-executed"
    - "cross-tenant-download-denied"
  positive_cases:
    - "unaffected-result-read-works"
    - "monitoring-available"
  actual_result: "NOT_RUN"
  artifacts:
    - "restricted://<observed-state-after>"
    - "restricted://<test-report>"
business_impact:
  affected_functionality: "report-export"
  accepted_by: "<authorized-business-owner>"
residual_risk:
  - "Existing signed links require further review"
  - "Production region B not yet assessed"
next_steps:
  - "Root-cause fix and independent retest"
  - "Continue monitored containment"
status: "PENDING_VERIFICATION"
```

Never populate `CONTAINED_VERIFIED` before collecting actual evidence. The sample uses placeholders for IDs/URLs/timestamps and illustrates only a staging scenario.

### 25.2. Claim – Argument – Evidence

**Claim C-CONT-01:** New requests cannot create cross-tenant export jobs within scope.

**Argument:** Gateway/service enforces appropriate restrictions; test requests from unauthorized actors/tenants are denied **before** creating DB/queue side effects.

**Evidence:** Active configuration, release ID, negative integration tests, DB/queue state, and timestamps.

**Claim C-CONT-02:** Pre-existing jobs no longer generate unauthorized files.

**Argument:** Consumer/job validation enforces containment; in-flight, retry, and dead-letter paths within scope were verified.

**Evidence:** Queue/worker inventory, job lifecycle records, negative tests, and storage state.

**Claim C-CONT-03:** Containment does not cause disruption beyond approved scope.

**Argument:** Unrelated learning/exam APIs continue operating within defined SLOs; exports are temporarily restricted per business owner decision.

**Evidence:** Functional tests, health metrics, business impact logs, and approval.

**Claim C-CONT-04:** Isolation is monitored and will be reassessed.

**Argument:** Alerts, on-call, rule health, and ownership are maintained while awaiting eradication.

**Evidence:** Synthetic alert tests, monitoring dashboards/data, runbook acknowledgements, and review timeline.

### 25.3. Verification Status Matrix

| Outcome | Meaning |
|---|---|
| **NOT_STARTED** | Measures not yet applied |
| **ACTION_APPLIED** | Change submitted/applied, effectiveness not yet proven |
| **PARTIALLY_CONTAINED** | Some paths blocked, others remain open or undetermined |
| **CONTAINED_VERIFIED** | In-scope objectives verified as met |
| **INCONCLUSIVE** | Missing data/tests or faulty collector |
| **CONTROL_FAILED** | Actual test shows measure fails to block harm path |
| **CONTROLS_DEGRADED** | Previously effective containment lost effect/drifted |
| **SUPERSEDED_BY_ERADICATION** | Root-cause fix replaced temporary control, with retest |
| **ROLLED_BACK_RISK_REOPENED** | Rollback potentially reopened the harm path |

**"Alert stopped firing" does not equal "CONTAINED_VERIFIED".** The actor may have paused, logging may be disabled, or the rule may miss another path. Negative behavior tests and evidence of actual state are required.

### 25.4. Evidence Quality

| Criterion | Question |
|---|---|
| **Relevance** | Does it prove the exact security objective? |
| **Provenance** | Who collected it, from which system and identity? |
| **Integrity** | Are edit controls and audit trails in place? |
| **Freshness** | Does it correspond accurately to the time of change/verification? |
| **Scope completeness** | Are critical regions/roles/queues/paths covered? |
| **Reproducibility** | Can tests be rerun with fixtures? |
| **Availability** | Is evidence retrievable during audits/incident reviews? |
| **Confidentiality** | Is sensitivity minimized, with proper access restrictions and retention? |
| **Honest limitations** | Are untested areas clearly stated? |

If evidence is only a screenshot of "policy enabled," it supports a point-in-time configuration claim but does not prove effective containment.

## 26. Eradication and Recovery: Handoff Conditions After Containment

### 26.1. From Containment to Eradication

Once harm paths are bounded, engineering and investigators must address root causes:

- Patch code/authz/configuration defects.
- Remove persistence and unauthorized accounts/keys.
- Review trust relationships/IAM, secret lifecycles, and alternate identities.
- Inspect artifacts/CI/CD if supply-chain compromise is suspected.
- Verify infrastructure, workload images, and data state from trusted sources.
- Investigate remaining copies or leakage paths.

**Containment does not automatically remove attacker persistence.** Never reopen a service solely because activity temporarily subsided.

### 26.2. When Is Recovery Possible?

Key conditions:

1. Root cause has an approved fix or durable mitigation.
2. Relevant privileged identities/credentials have been handled.
3. Restored artifacts/configs/resources have trusted provenance.
4. Backup/data integrity is confirmed where needed.
5. Security regression tests pass for the original threat scenario and related paths.
6. Monitoring, logging, and incident alerts are active.
7. Business owner agrees to disruption level and recovery approach.
8. Residual risk and rollback conditions are approved.

### 26.3. Phased Feature Re-Enablement

One approach is restoring in staging, then canarying limited tenants/workloads, running positive and negative tests, and expanding per approved scope. For security-sensitive functionality such as exam score exports, pay particular attention to old jobs, idempotency, signed URLs, API versions, and caches.

### 26.4. Rollback Can Reintroduce the Incident

If deploying a fix causes business regressions and operations rolls back to an old image/config, determine which containment controls must remain active. A rollback may restore availability while reopening BOLA or IAM privileges; this requires **incident/risk re-evaluation**, never automatic closure because "the service works."

### 26.5. Evidence-Backed Handoff

```text
CONTAINMENT HANDOFF
Incident / scope: IR-DEMO / report-export tenant A/B
Actions applied: restricted API + queue/worker + storage controls
Effective checks: negative + positive tests with synthetic fixtures
Evidence: timestamps, runtime versions, rule IDs, test outcomes
Known gaps: existing links, region B, historical data access
Sustained controls: owners, monitoring, review schedule
Eradication plan: root-cause fix + security regression tests
Recovery criteria: reviewed artifact + verified runtime behavior
Escalation: incident commander / service and risk owners
```

## 27. Measuring Containment Effectiveness

### 27.1. Metrics to Distinguish

| Metric | Definition | Caution |
|---|---|---|
| **Time to acknowledge** | From detection to responsible team confirmation | Ack does not mean handled |
| **Time to containment action** | From detection to action applied | Action does not guarantee effectiveness |
| **Time to verified containment** | From detection to evidence showing objectives met | Must record scope and tests |
| **Blast radius after containment** | New assets/tenants affected post-action | Depends on monitoring coverage |
| **Unauthorized activity recurrence** | Does unauthorized behavior continue? | "0 events" may be a telemetry gap |
| **Containment coverage** | Share of in-scope paths/instances verified | Do not equate resource counts with effectiveness |
| **Business impact** | Users, tenants, SLOs, and duration feature is restricted | Overly broad blocking causes damage |
| **Evidence preservation success** | Was required evidence safely preserved? | Do not count existing files if provenance is missing |
| **Containment rollback rate** | Measures reverted due to incompatibility | Learn from causes and risks |
| **Residual risk age** | How long temporary measures remain relied upon | Do not treat sustained containment as fixed |
| **Reopen rate** | Harm path reappears post-recovery? | Link to releases and policy changes |
| **Detection/collector coverage** | Do logs and audits cover the right paths? | Avoid false confidence from "no alerts" |

### 27.2. Timing Example

If an alert fires at `10:00`, containment is decided at `10:04`, policy is applied at `10:06`, and negative tests confirm in-scope paths are blocked at `10:11`:

- Time to containment action under the defined milestone may be **6 minutes**.
- Time to verified containment is **11 minutes**.
- The 5-minute interval between application and verification still carries uncertainty regarding effectiveness.

Do not report "contained within 6 minutes" as though safety were proven from application time. Real timings must be calculated from event/detection under consistent program definitions using reliable timestamps.

### 27.3. Metrics Can Be Gamed

Rewarding only "fastest isolation" encourages teams to shut down entire systems needlessly or skip evidence preservation. Measuring only "minimal outages" encourages delaying blocking an active data leak. Evaluate **speed, effectiveness, customer impact, evidence, and residual risk together**.

## 28. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Good Practice |
|---|---|---|
| Treating alerts as confirmed incidents | Overly broad blocking from false signals | Triage confidence, scope, and risk |
| Waiting for complete investigation before all containment | Damage continues | Escalation and urgent action per thresholds |
| Deleting pod/host immediately upon suspected compromise | Evidence loss, controller respawns it | Preservation and isolation per runbook |
| Blocking one IP then declaring clean | Actor switches IP, NAT harms users | Verified identity, paths, resource controls |
| Blocking gateway while ignoring internal APIs/workers | Alternate paths continue causing harm | Trust-boundary review |
| Returning `403` while still creating queue jobs | Unauthorized async side effects | Test DB/queue/worker/storage |
| Disabling service without addressing signed URLs | Files remain downloadable | Download/storage/TTL review |
| Resetting passwords without checking JWT/refresh sessions | Old tokens remain usable | Session/key lifecycle tests |
| Rotating encryption keys without a plan | Loss of ability to decrypt valid data | Key lifecycle and recovery review |
| Purging entire queues or logs to "clean up" | Loss of legitimate work and evidence | Authorized quarantine/retention |
| Using a NetworkPolicy named default-deny and trusting blindly | CNI/other policies may still allow | Effective connectivity tests |
| Forgetting autoscaling/CronJobs/replicas | New workloads reopen paths | Controller/deployment inventory |
| Failing to update IaC after hotfix | Reconciliation overwrites containment | Source-of-truth change management |
| Not monitoring telemetry gaps | "0 alerts" due to collector down | Pipeline health and synthetic checks |
| Testing only negative, not legitimate functions | Excessive outages and rushed rollbacks | Positive/negative tests |
| Closing incidents when traffic drops | Root cause/persistence unaddressed | Eradication and recovery criteria |
| Omitting scope/assumptions | Unauditable, unclear where risk remains | Scoped claims/evidence |
| Risk acceptance without owner/expiry | Temporary measures persist indefinitely | Approved exceptions + review triggers |
| Rolling back to defective version without reopening | Risk reappears | Runtime drift + incident/risk update |
| Containment damaging out-of-scope objects | Harm and authority violations | Authority, stop conditions, communication |

## 29. Case Exercise: Selecting Containment on a Multi-Tenant System

An online learning platform has three school tenants A/B/C, a Spring Boot API, PostgreSQL, queues, Redis cache, a Kubernetes `report-worker`, and cloud object storage. The SOC discovers:

1. Some requests to API v1 successfully download tenant B reports using teacher A's token.
2. API v2 denies those requests, yet the queue holds older pending export jobs.
3. Workers are configured to auto-retry up to policy limits; some jobs have already executed.
4. Generated files have still-valid signed download links.
5. `report-worker` uses a service account with broad storage permissions.
6. Developers fixed a controller, though the new build is not yet deployed.
7. A standby region has not been checked by collectors due to a cloud audit API failure.
8. The platform is in exam week; legitimate grade lookups must continue.
9. The on-call team proposes locking all tenant A users, purging the queue, and restarting the cluster.

You act as the security assurance coordinator in an **authorized drill using synthetic data**.

### Tasks

1. Write **five containment objectives** distinguishing confidentiality, integrity, availability, and evidence preservation.
2. Propose priority levels while documenting assumptions and areas needing further investigation.
3. Diagram the attack/data flow from gateway → API v1/v2 → job DB → queue → worker → storage → download.
4. Identify at least six **alternate paths or residual risks** if only the gateway is blocked.
5. Evaluate why locking all tenant A users is disproportionate without further evidence.
6. Build a table of short-term containment and sustained containment with owners, approvals, and stop conditions.
7. Analyze how to handle queued/in-flight/retry jobs without purging everything and without losing evidence.
8. Propose options for restricting already-generated files/signed links alongside verification criteria.
9. Explain how to determine effective cloud IAM permissions of the worker within test scope.
10. Distinguish `ACTION_APPLIED` vs. `CONTAINED_VERIFIED` for the case where the new controller was only merged.
11. Design a matrix of positive and negative tests for API, worker, cache, and storage.
12. Propose monitoring and alerts for **new unauthorized exports**, existing link usage, and audit collector gaps.
13. Write the residual risk entry for the DR region lacking evidence without marking it "safe."
14. Describe volatile/other evidence easily lost if Pods or queues are deleted immediately.
15. Build a containment decision timeline and criteria for reopening the service.
16. State conditions required before eradication verification and recovery.
17. Write a properly scoped assurance claim without asserting "the system is completely safe."
18. Propose two long-term improvements for authorization and incident readiness.

### Self-Assessment Hints

A strong plan must **block new requests, handle existing jobs, protect already-created files, review sessions and IAM, preserve evidence, and check bypass paths**. Never treat merging a PR, HTTP `403`, or "no more alerts" as proof of successful containment. Ensure legitimate learning/exam workflows continue if consistent with the risk decision; unverified areas must have owners and deadlines.

## 30. Review Questions, Summary, and References

### 30.1. Self-Review Questions

1. What is containment in incident response, and how does it differ from eradication?
2. Why can containment and evidence preservation conflict?
3. When should broad temporary isolation be chosen over per-service narrowing?
4. How does short-term containment differ from sustained containment?
5. Which factors influence urgent containment decisions?
6. What evidence distinguishes "action applied" from "containment verified"?
7. Why might blocking an IP fail to stop an actor, especially with school NATs?
8. What weaknesses remain if only the public gateway route is disabled?
9. How can Kubernetes controllers/autoscalers defeat single-Pod containment?
10. What conditions must hold for NetworkPolicy to actually enforce restrictions?
11. Why does changing a password not necessarily revoke already-issued access JWTs?
12. When should an encryption key not be disabled merely to block access?
13. Does a changed cloud IAM policy automatically prove effective permissions dropped immediately?
14. Why must queues, retries, dead-letter queues, and workers be included in the threat model?
15. How can an API returning `403` still continue causing damage?
16. When handling export jobs, why should the entire queue not be deleted immediately?
17. How can signed URLs or CDN caches allow data downloads to continue after containment?
18. Why does encryption at rest not replace application authorization checks?
19. For ransomware, why does restoring not equal eradication?
20. Which controls are needed to protect backups while an actor retains admin privileges?
21. How must DoS containment balance security with availability?
22. When a pipeline is compromised, why is stopping one pod insufficient?
23. What evidence proves a containment measure is effective?
24. Why are positive tests needed alongside negative tests?
25. How do you document an unverified region or API without creating a false "compliant" status?
26. How do the responsibilities of Incident Commander, service owner, and risk owner differ?
27. What minimum information is required in a handoff to eradication and recovery?
28. How can rolling back to an older version affect containment?
29. How does "time to containment action" differ from "time to verified containment"?
30. Which triggers should prompt responders to reassess isolation scope?

### 30.2. Takeaways

- **Containment aims to limit ongoing incident impact** while investigating and preparing root-cause fixes; it **is not automatically eradication or recovery**.
- Containment decisions must rest on **risk, impact, confidence, blast radius, business criticality, evidence preservation, and authority**, not alert type alone.
- Distinguish **short-term** from **sustained containment**, and set owners, review cadences, stop conditions, and residual risk.
- **An applied configuration change does not prove the security property holds.** Verify actual runtime state and blocked behavior with in-scope evidence.
- Cloud/microservices systems must treat **identity/session, gateway, application, queue, worker, cache, storage, IAM, network, backups, and CI/CD** as interconnected boundaries.
- **HTTP `403` is insufficient** when side effects can occur before or after the response; DB/queue/storage assertions are required.
- Revoking passwords/keys does not guarantee all old tokens, sessions, or role credentials expire immediately; inspect lifecycle/propagation.
- Rapid containment that destroys forensic evidence, disrupts all tenants, or respawns defective workloads can cause additional harm.
- **Assurance evidence** must record risk objective, decision, approval, action, actual/effective state, tests, timing, limitations, and monitoring.
- Recovery should rely on root-cause remediation, trusted artifacts/configs, security regression tests, business acceptance, and capability to detect recurrence.

### 30.3. Guiding References

- **NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management:** organizational framework integrating incident response into cybersecurity risk management; note current revisions and alignment with NIST CSF.
- **NIST Cybersecurity Framework (CSF) 2.0:** Govern, Identify, Protect, Detect, Respond, and Recover functions; containment operates within response and risk reduction.
- **NIST SP 800-53 and SP 800-53A:** controls and evidence assessment methods for IR, access control, auditing, configuration/change management, and monitoring.
- **NIST SP 800-86 — Guide to Integrating Forensic Techniques into Incident Response:** evidence management, data sources, and forensic considerations.
- **NIST SP 800-184 — Guide for Cybersecurity Event Recovery:** planning and executing recovery.
- **CISA Incident Response Playbooks and applicable response guidance:** reference for roles, escalation, containment, and handoffs; cross-check scope/versions.
- **MITRE ATT&CK:** describes adversary behaviors and propagation paths useful for threat modeling/incident analysis; do not treat mapping as proof of completed containment.
- **OWASP API Security Top 10 and Application Security Verification Standard (ASVS):** requirements for object authorization, business functions, and API data protection.
- **Kubernetes Documentation — NetworkPolicy, Security Context, Workloads/Controllers, Audit, and RBAC:** containment mechanisms and limitations in Kubernetes.
- **Cloud provider IAM, incident response, network isolation, and storage security guidance:** specifics on effective permissions, session/token behavior, and cloud control planes per AWS/Azure/Google Cloud or active provider.
- **FIRST CSIRT Services Framework:** reference for organizing services, roles, and incident coordination.

When applying to live systems, follow approved runbooks and authority, evaluate changes by risk, protect personal/sensitive data, and comply with applicable obligations. **Containment delivers security assurance value when it proves specific harm paths were restricted within a defined scope, side effects were managed, evidence was preserved, and eradication–recovery transitions have clear criteria.**
