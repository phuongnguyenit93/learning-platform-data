# Segregation of Duties Between Requester and Approver in Secure Network Operations

## 1. Why Must Requester and Approver Be Separated?

A network engineer receives a request to open connectivity from an application subnet to a database, modify a VPN policy, add a DNS exception, or temporarily disable an IDS/IPS rule. The technical edit may take only a few minutes, yet that change can open a path for attackers, blind monitoring, disrupt service, or hinder investigations.

If **one person creates the request, approves it themselves, pushes it to production, and marks it verified**, the organization lacks an independent control point to catch scope mistakes, conflicts of interest, invalid purposes, or dangerous configurations. This is the risk of lacking **Segregation/Separation of Duties (SoD)**.

**Separating requester and approver duties** means that a change carrying risk must be evaluated and authorized by **an authority independent of the proposer** before implementation. The approver must have enough context to make an informed decision, not merely click “Approve” out of habit.

This topic belongs to the **Secure Network Operations Governance** chapter in the **SECURITY_NETWORK_SECURITY** module, supporting configuration management and operations across network defense layers such as segmentation, firewalls, VPN/ZTNA, IDS/IPS, DNS protection, Wi-Fi appliances, cloud infrastructure, management channels, and intrusion monitoring networks.

Lesson objectives:

- Understand the purpose, limits, and design of SoD, maker-checker, four-eyes, and dual control.
- Distinguish the roles of **requester, asset owner, reviewer, approver, implementer, verifier, and auditor**.
- Design approval workflows for changes to firewalls, ACLs, VPN, DNS, IDS/IPS, cloud networking, and privileged accounts.
- Apply RBAC, ABAC, IAM, PAM, GitOps/IaC, policy-as-code, and auditing to prevent self-approval, post-approval payload tampering, or workflow bypasses.
- Identify when two individuals, two independent teams, or automated approval against pre-approved policy are appropriate.
- Handle emergency changes, small teams, after-hours work, and exceptions without turning “emergency” into a permanent shortcut.
- Measure control effectiveness via evidence, turnaround times, policy violations, and change failure rates.

> **Principle:** The requester must present **the goal and proposed change**; the approver must evaluate **necessity, scope, and risk**; the implementer must apply **only the exact approved version**; the verifier checks **actual state and side effects**.

## 2. Terminology: SoD, Maker-Checker, Four-Eyes, Dual Control

These related concepts are not identical:

| Term | Meaning | Example in Network Operations |
|---|---|---|
| **Separation of Duties (SoD)** | Separating functions that could create conflicts or let one individual complete a risky action chain alone | The creator of a firewall rule cannot approve that same rule |
| **Maker-checker** | The change author and the reviewer/approver are two distinct principals | An engineer opens a pull request; an independent reviewer inspects the diff and approves |
| **Four-eyes principle** | A critical action is reviewed or confirmed by at least two people | Modifying management routes/ACLs requires confirmation by a second person |
| **Dual control** | An action executes only with participation or authorization from at least two principals, sometimes simultaneously | Unlocking a sensitive operation using two separate credentials/authorizations |
| **Least privilege** | Each principal holds only the permissions needed for the duration needed | A requester can file tickets but lacks permission to push to production |
| **Peer review** | Technical evaluation by someone else; can serve as an SoD step | Checking whether an ACL exposes the management subnet |
| **Change approval** | Formal decision authorizing deployment under defined conditions | Asset owner and security approver sign off on opening a port for 24 hours |
| **Post-change verification** | Verifying actual outcome and unintended side effects after deployment | Checking expected traffic, IDS/IPS logs, and rollback readiness |

**Important distinction:** Two-person review does not automatically guarantee SoD if both share an account, both can bypass controls, or the requester can edit the approver list. Conversely, SoD does not require two people typing on a device simultaneously; one person can request, another can approve, and automation can deploy after verification.

SoD is **a combined governance and technical control**. It does not guarantee a change will always be error-free, does not wholly prevent collusion, and does not replace configuration testing or incident investigation.

## 3. Risks When Segregation of Duties Is Missing

### 3.1. Typical Failure Cases

1. **Firewall:** an engineer adds a rule allowing `0.0.0.0/0` to management ports and self-approves; one mistyped CIDR turns a management network into a public target.
2. **VPN/ZTNA:** an administrator elevates themselves into an infrastructure admin group without validated need.
3. **IDS/IPS:** an on-call engineer disables a noisy signature causing false positives, blinding detection of real attacks without independent scope review.
4. **DNS security:** an individual allowlists a new domain and marks it permanent with no owner and no expiration.
5. **Cloud:** someone authorized to create security groups can also edit rules and delete audit logs, obscuring accountability.
6. **Routing:** a mistaken BGP or static route pulls traffic away from monitored inspection paths.
7. **Wi-Fi/NAC:** an operator loosens guest SSID policy to reach internal services, bypassing segmentation.
8. **Certificates/secrets:** one individual issues, approves, distributes, and revokes certificates for critical controllers.

Not every operation carries equal risk. Updating a device description label may fit a standard change; opening Internet access to the management plane demands tighter controls.

### 3.2. Which Risks Does SoD Mitigate?

| Risk | Effect of Independent Approval | Additional Controls Still Needed |
|---|---|---|
| Accidental misconfiguration | Reviewer catches wrong source/destination, port, or rule order | Linting, policy tests, canary, rollback |
| Unnecessary privilege creep | Approver demands business justification and minimal scope | IAM least privilege, JIT, access reviews |
| Ownerless changes | Forces owner, ticket, expiration, and risk acceptor | CMDB, inventory, periodic reviews |
| Self-approved fraud/abuse | Requires independent principal sign-off | Anti-bypass, immutable audit, independent monitoring |
| Divergence between approved and deployed | Binds approval to exact diff/version | CI/CD gates, artifact signing, deployment attestation |
| Missing incident accountability | Records who requested, approved, and executed | Change logs, NTP, SIEM, chain of custody |
| Lingering unrevoked exceptions | Approver sets expiration, closure criteria, and review | Auto-expiration, reconciliation |

**The goal of SoD is not maximizing signatures**, but establishing an independent check capable of shaping decisions before risk enters live environments.

## 4. Roles in a Network Change

A controlled workflow commonly separates several logical roles:

| Role | Key Privileges and Duties | What They Should Not Do Alone |
|---|---|---|
| **Requester / Maker** | States business need, assets, proposed rules, duration, impact, and test info | Self-approve their own change |
| **Service/Asset Owner** | Confirms asset, purpose, SLO, flow ownership, and acceptable scope | Approve risk for systems outside their authority |
| **Technical Reviewer** | Checks config logic, rule order, NAT, routing, security impact, rollback | Rubber-stamp alerts out of trust in the requester |
| **Security Approver / Risk Owner** | Evaluates risk, exceptions, and guardrail impact; approves or rejects within authority | Exceed role bounds or alter approval evidence |
| **Change Manager / CAB** | Coordinates schedules, dependencies, blackout windows, and conflicting changes | Replace substantive technical review with formalistic stamps |
| **Implementer / Deployer** | Executes the exact approved version, logs steps, watches canary, rolls back | Alter payload post-approval and deploy without re-approval |
| **Verifier / Validator** | Checks live state, traffic, monitoring, drift, and post-change impact | Mark PASS without evidence |
| **Auditor / SOC** | Monitors compliance, detects bypasses, audits trails and unauthorized events | Delete or alter audit records of activities under review |

One person may be **requester on ticket A** and **approver on ticket B** if the two changes are genuinely independent, they hold proper authority, and policy allows it. SoD does not necessarily forbid one individual from holding multiple roles in every context; what must be blocked is **conflicting privileges on the same object or workflow**.

### 4.1. Sample RACI

| Activity | Requester | Asset Owner | Security Approver | Implementer | Verifier |
|---|---|---|---|---|---|
| Define business objective | R | A | C | C | I |
| Assess service impact | C | A/R | C | R | C |
| Assess security risk | C | C | A/R | C | C |
| Approve deployment | I | A/C per policy | A by risk tier | I | I |
| Execute change | I | I | I | A/R | I |
| Post-change verification | C | A/C | C | R | R |
| Accept residual exception | I | A or C | A or R per governance | I | C |

*R: Responsible; A: Accountable; C: Consulted; I: Informed.* This matrix is illustrative. Organizations must assign a clear single **Accountable** party for each decision to avoid ambiguous dual sign-off where no one owns the outcome.

### 4.2. Independence Means More Than Different Names

Real independence must be verifiable:

- Requester and approver use **distinct individual accounts**; shared accounts cannot prove identity.
- Requesters **cannot assign themselves as approvers** or edit IAM/Code Owners groups governing their own tickets.
- Approvers hold **authority and competence to assess risk**, not merely a random peer's click.
- When two peers share delivery pressure or strong conflicts of interest, involve an independent Security/Risk reviewer.
- Implementers cannot routinely use admin privileges to bypass policy gates without triggering alerts and dedicated reviews.
- Audit trails are protected by system permission boundaries, not an editable comment field.

## 5. Standard Workflow: From Request to Verification

~~~mermaid
flowchart TD
    A["Requester creates change request"] --> B["Validate scope, owner, mandatory fields"]
    B --> C["Classify risk and assign approvers"]
    C --> D["Technical/security review and policy checks"]
    D --> E{"Complete info, meets baseline?"}
    E -->|"No"| F["Return to requester for revision"]
    F --> B
    E -->|"Yes"| G["Independent approver reviews exact change version"]
    G --> H{"Approve?"}
    H -->|"Reject"| I["Record rationale; do not deploy"]
    H -->|"Approve"| J["Stamp version/hash, TTL, and conditions"]
    J --> K["Deployment gate verifies active approval"]
    K --> L["Implementer/automation deploys exact artifact"]
    L --> M["Post-change verification: config, traffic, logs"]
    M --> N{"Passes and within scope?"}
    N -->|"No"| O["Pause/rollback per runbook; open incident if needed"]
    N -->|"Yes"| P["Record evidence, owner, expiry; close ticket"]
~~~

### 5.1. Step 1 — Propose with Sufficient Context

A firewall rule request should include at minimum:

- **Change ID**, requester, asset/service owner, and business justification.
- **Source and destination** by asset ID/CIDR/FQDN as appropriate, ingress/egress zone, port, protocol, and traffic direction.
- **Current policy and proposed policy**, exact diff (including rule order, NAT, IPv4/IPv6).
- **Data classification**, environment (lab/staging/prod), and dependent assets.
- **Duration** needed, expiration for exceptions, and UTC execution window.
- **Impact/risk**, mitigations, concurrent changes, and observers.
- **Test plan**, acceptance criteria, rollback, and operational metrics to watch.
- **Evidence links** to inventory, threat models, or architecture diagrams.

“Open network so the app runs” is never enough. Define **which service, from where to where, why, and for how long**, preventing `any-any` rules from slipping through due to vague requests.

### 5.2. Step 2 — Classify Risk Tier

Illustrative tiers:

| Tier | Example | Suggested Approval Mechanism |
|---|---|---|
| **Standard/pre-approved** | Repeatable templated change, low impact, pre-approved methodology | Automated workflow enforcing policy checks and audit; not unvalidated self-approval |
| **Normal/medium** | Allow internal service across managed segments; add monitoring source | Asset owner and independent reviewer per matrix |
| **High risk** | Expose port to Internet, alter management plane, bypass security control | Authorized Security/risk approver, potentially two approval tiers |
| **Emergency** | Urgent service recovery, emergency block of active malicious flow | Bounded emergency workflow with mandatory post-review |
| **Prohibited** | Disable all auditing to “save load,” open all subnets without cause | Reject; admissible only via formal executive/risk exception if legally/policy permitted |

This classification is illustrative. Each organization must set exact thresholds using risk appetite, data classification, regulatory obligations, and fault tolerance.

### 5.3. Step 3 — Approver Evaluation

Reviewers/approvers should ask:

1. Are the asset owner, business need, authorized assets, and scope accurate?
2. Is a **lower-privilege option** available: narrower source, narrower port, shorter TTL, access via bastion/ZTNA, or mTLS?
3. Does it affect sensitive segments, customer data, DNS/DHCP, monitoring, IDS/IPS, or management paths?
4. Are there duplicate rules, shadowed rules, pre-existing allows, or overlooked NAT/routing effects?
5. Could it create bypasses via IPv6, VPN split tunneling, cloud security groups, or guest Wi-Fi?
6. Is dual approval needed: source owner **and** destination owner, or Security as well?
7. Are test cases included for both **permitted traffic** and **blocked traffic**?
8. Are rollback steps and an OOB channel ready if management is accidentally locked out?
9. Are expiration and exception revocation steps explicit?
10. Does the approved item match the **exact diff/version** going to production?

**Approval must bind to specific content**, not merely a ticket number. If the requester widens a source from `/32` to `/0` after approval, the prior approval is void.

### 5.4. Step 4 — Execute Only the Approved Version

Prior to deployment, the system or implementer must verify:

- The ticket remains **approved**, unexpired, and unrevoked.
- Requester and approver are **distinct independent identities**, and the approver holds sufficient authority.
- Target, scope, environment, time window, and artifact hash match the approved record.
- No new commits, config drift, or dependency shifts have invalidated the risk assessment.
- No active incident, freeze window, or stop condition blocks rollout.
- The deployment tool operates with **least privilege**, audit logging, and rollback support.

Automation should deploy only **verified artifacts**, never recompute configurations from unapproved inputs and silently broaden scope.

### 5.5. Step 5 — Post-Change Verification

“Command succeeded” is insufficient. Verify:

- **Desired vs. actual:** effective configuration on the exact firewall/device/region/tenant, including rule order and backends.
- **Expected traffic:** authorized connections work and policy-prohibited connections stay denied; test from relevant source zones.
- **Observability:** firewall/IDS/IPS/DNS/VPN logs, alerts, NTP, and SIEM ingestion experience no unintended loss.
- **Stability:** latency, packet loss, session tables, CPU, client error rates, and application behavior.
- **Exception lifetime:** auto-expiry/revert or scheduled review with owner and date.
- **Evidence:** verifier identity, UTC timestamp, config version, test IDs, outcomes, discrepancies, and close/rollback decision.

## 6. SoD Must Be Enforced Through Access Controls

A paper checklist fails if a requester still holds permissions to self-deploy and alter audit logs. Permission architecture must prevent **toxic combinations**—privilege pairings that let a single principal complete an unreviewed high-risk chain.

### 6.1. Toxic Permission Combinations Matrix

| Toxic Combination | Abuse Example | Restraining Mechanism |
|---|---|---|
| Create change + Approve same change | Proposer self-approves | Workflow identity check, `requester != approver` policy |
| Approve + Edit approved payload | Widen CIDR/port post-approval | Immutable revision, digest binding, invalidate approval on edit |
| Create access + Grant own role | Elevate self to network-admin | PAM/IAM role separation, JIT, external approval |
| Deploy production + Disable audit | Alter rule and erase logs | Separate log-storage privileges, SIEM/Cloud Audit alerts |
| Manage approval group + Self-approve | Add self to reviewers group | Independent entitlement admin, access reviews |
| Modify CI/CD pipeline + Bypass gate | Strip reviews to run pipeline | Protected branches, signed builds, restricted runner perms |
| Update firewall + Alter evidence | Modify device and delete config diff | Off-device audit, immutable/retained evidence |
| Create + Approve + Close risk exception | Make temporary exception permanent | Independent risk owner, TTL, periodic review |

Not every pairing is strictly forbidden in every organization; however, if small staffing forces combined privileges, **document the risk and auditable compensating controls**—never pretend full SoD exists.

### 6.2. RBAC, ABAC, and Dynamic Separation

- **RBAC (Role-Based Access Control):** separate roles for requester, approver, implementer, and auditor; prevents arbitrary approver selection.
- **ABAC (Attribute-Based Access Control):** evaluates asset owner, risk tier, site, environment, data sensitivity, time, and relationship to requester.
- **Static SoD:** a single user cannot hold two conflicting roles simultaneously within the same scope.
- **Dynamic SoD:** a user may hold multiple roles across the organization, yet **cannot perform two conflicting actions on the same ticket/artifact or transaction chain**.
- **PAM/JIT:** grants production deployment privileges only against a valid approval, for a short window, with session recording and auto-revocation.
- **Identity lifecycle:** upon transfer or departure, revoke roles, certificates, tokens, VPN/ZTNA memberships, and active sessions.

Checking `created_by != approved_by` alone fails if one individual owns multiple accounts or shared service accounts. Bind identities to real principals via the IdP and prevent any individual from controlling both identity management and approval workflows.

### 6.3. Approval Authority Is a Privileged Permission

Anyone empowered to approve can alter security boundaries without touching a CLI. Therefore:

- Scope approver roles by **asset scope and risk tier**, rather than granting blanket approval rights to every senior staff member.
- Require MFA/step-up authentication for sensitive approvals where platforms support it.
- Constrain approver delegation; record delegate, owner, timeframe, and reason.
- Monitor rubber-stamping (instant approvals without review), bulk approvals, and reciprocal pairs approving solely for each other.
- Revoke approval rights on role change and perform periodic access certifications.

**A signature on a ticket** does not provide independent oversight if the signer lacks authority or never saw the diff and risk impact.

## 7. Binding Approval Decisions to Exact Deployment Content

A classic failure is **approve at T1, alter config at T2**, while the system still displays “approved.” Approvals for older revisions must never authorize modified payloads.

### 7.1. Change Data Model

~~~yaml
change_id: CHG-NET-2026-005
requester:
  principal_id: "idp:user:requester-17"
  role: "network-engineer"
asset_owner: "team:payments"
risk:
  tier: high
  rationale: "Open port between two segmented zones"
environment: production
target:
  device_group: "firewall-east"
  scope: "app-zone to db-zone"
change_artifact:
  revision: "rev-4"
  sha256: "<digest of generated deployment payload>"
  type: "policy-diff"
  repository_ref: "protected-repo/changes/CHG-NET-2026-005"
approvals:
  - principal_id: "idp:user:security-approver-2"
    decision: approved
    bound_revision: "rev-4"
    bound_sha256: "<same payload digest>"
    approved_at_utc: "2026-11-28T09:00:00Z"
    valid_until_utc: "2026-11-28T10:00:00Z"
    justification: "Scope, owner, and rollback verified"
deployment:
  status: pending
  only_if_exact_artifact_matches: true
  allowed_window_utc: "2026-11-28T09:15:00Z/2026-11-28T10:00:00Z"
  execution_identity: "service:network-deployer"
  require_audit: true
~~~

This is an **instructional model**, not a real event or vendor schema; hashes only hold value when computed over a canonical artifact representation and verified at the deployment gate.

### 7.2. Mandatory Deployment Gate Conditions

Illustrative policy logic:

~~~text
function mayDeploy(change, approval, actor, now):
    require change.status == "APPROVED"
    require approval.decision == "approved"
    require approval.request_id == change.id
    require approval.approver_identity != change.requester_identity
    require approval.approver_is_authorized_for(change.asset, change.risk)
    require approval.subject_revision == change.current_revision
    require approval.subject_digest == digest(change.actual_deploy_artifact)
    require now within change.approved_window
    require now < approval.expiration
    require not approval.revoked
    require actor.has_time_bounded_deploy_permission(change.target)
    require no_blocking_freeze_or_stop_condition
    return true

On any failed requirement:
    do_not_deploy()
    log_decision_with_reason()
~~~

Pseudocode does not cover every security check: reliable identity, secret protection, replay protection, and race-condition prevention are required so gate status and artifact integrity are re-verified **at apply time**, not only when queued.

### 7.3. Re-Approval and Post-Approval Edits

Modifying any of the following:

- Source/destination, CIDR, port, protocol, NAT/routing.
- Environment, account/region, network zone, or device group.
- Privilege breadth, duration, or traffic direction.
- Rule precedence, IDS/IPS bypasses, or DNS filtering rules.
- Application configurations that change security exposure.

...must **invalidate** prior approvals and return to review. Never rely purely on a “minor change” label; base re-approval requirements on **risk and semantic diff**.

Purely cosmetic comment changes may be handled differently if policy defines it, provided the system clearly tracks which artifact is bound to approval, which fields affect behavior, and how auditing occurs. Without reliable semantic diffing, the safe choice is requiring re-approval.

## 8. Applying SoD in GitOps, IaC, and CI/CD

Many organizations manage firewall policies, cloud security groups, Kubernetes NetworkPolicies, or DNS configs as code. **Pull requests (PRs) + protected branches + deployment pipelines** can enforce SoD effectively when carefully engineered.

### 8.1. Secure GitOps Workflow

~~~mermaid
flowchart TD
    A["Engineer creates branch and PR"] --> B["Automated lint / policy-as-code / diff"]
    B --> C{"Violates guardrails?"}
    C -->|"Yes"| D["Block and require fix"]
    C -->|"No"| E["Owner + independent security reviewer"]
    E --> F{"Approve current commit?"}
    F -->|"No"| G["Reject / request changes"]
    F -->|"Yes"| H["Protected merge; commit/release reference"]
    H --> I["CI/CD verifies approval and artifact provenance"]
    I --> J["Deploy canary/waves using service identity"]
    J --> K["Post-change policy/traffic tests"]
    K --> L["Config hash, applied version, audit, close"]
~~~

**Critical requirements:**

- PR authors cannot self-approve; reviewers are assigned via Code Owners/asset ownership with proper authority.
- Pushing new commits after approval must invalidate prior reviews per policy; the system must never keep “approved” on modified content.
- Branch protections block force-pushes, gate bypasses, unapproved merges, and edits to pipeline/Code Owners files aimed at circumventing controls.
- Pipeline runners/service identities hold only environment-scoped least privilege, with no shared admin credentials leaked in build logs.
- Deployed artifacts carry verifiable IDs/hashes; pipelines must not pull unreviewed external configs at runtime.
- Live config on devices/cloud must be reconciled post-deployment; merging a PR does not guarantee enforcement updated.
- Even admins with emergency bypass authority must generate dedicated audits, tight bounds, and mandatory post-reviews.

### 8.2. Two Control Layers: Preventive and Detective

**Preventive controls:** policy gates, RBAC/IAM, branch protections, two-person reviews, scoped API tokens, and change binding block non-compliant actions before execution.

**Detective controls:** daily log reviews, config drift detection, alerts on out-of-pipeline production changes, SIEM correlation, access reviews, and independent audits catch bypasses, defects, or collusion.

Never rely on preventive controls alone: ad-hoc admin accounts, backdoor APIs, manual device edits, or cloud console changes can create alternate paths. Reconcile **desired state (source of truth)** against **observed actual state**.

## 9. Approval Workflows by Defense Layer

### 9.1. Firewalls, ACLs, and Network Segmentation

**Sample request:** `app-prod` needs to reach `db-prod` on `5432/tcp` for a new workload.

The requester must demonstrate:

- Source and destination are specific assets confirmed by owners.
- Only required ports/protocols are opened; no `any-any`.
- NAT, routing, stateful rules, cloud security groups, and IPv6 are assessed.
- Testing from the right source zone, allow/deny test plan, and rollback exist.
- Duration is explicit; temporary exceptions include expiration.

Approvers (asset/security) review purpose, lateral movement risk, rule breadth, data sensitivity, conflicting policies, and lower-privilege alternatives. Implementers verify the approved diff and use canary rollout where possible; verifiers check live rules, traffic, and logs.

**Common pitfall:** the reviewer reads only “Open 5432” and misses that the source CIDR widened from `10.40.2.0/28` to `10.0.0.0/8`.

### 9.2. VPN/ZTNA and Administrative Access

**Request:** grant an engineering team management network access during incident handling.

- Requester/asset owner specifies users, devices, and duration.
- Independent approver verifies need, roles, MFA, device posture, bastion usage, and auditing.
- IAM/PAM grants **time-bound** access; never let the requester assign themselves approval rights or elevate their own account.
- Afterward, verify permissions revoked, sessions closed where required, and full audit trail retained.

In particular, separate permission to **add users to approver groups** from permission to **approve access grants**. If an IAM admin can edit roles and self-approve grants, independent compensating controls and monitoring are mandatory.

### 9.3. IDS/IPS, WAF, and Detection Systems

**Request:** downgrade a blocking signature due to false positives.

- Evidence: alerts, timestamps, traffic samples, false-positive rate, and impact.
- Security reviewer checks whether disabling/bypassing the signature blinds detection of other attack techniques.
- Prefer narrow exceptions scoped by application/host/path/timeout; never turn off the entire IPS when safer options exist.
- Approver sets expiration and compensating monitoring conditions.
- Post-change: monitor both false positives and true-positive detection coverage, not merely reduced CPU load.

**Toggling a single signature in a GUI** remains a security policy change requiring independent approval despite being a one-click operation.

### 9.4. DNS Filtering and Resolvers

**Request:** allowlist a currently blocked domain.

- Verify the domain/FQDN, application owner, business function, and triggered threat category.
- Distinguish the apex/exact host from all subdomains; avoid unintended wildcard expansion.
- Check split DNS, DNSSEC/DoH/DoT, TTLs, caching, and per-network/tenant policies.
- If approved as an exception, assign an owner, expiration/review date, and outbound connection monitoring.
- Post-change, reconcile query logs, resolver responses, and behavior across multiple client zones.

### 9.5. Wireless, NAC, and Guest Networks

**Request:** allow contractor devices on guest Wi-Fi to reach an internal service.

This crosses the guest-to-internal boundary. The requester identifies the devices/contractors, purpose, data type, and duration; internal asset owners and Security review segmentation, 802.1X/NAC, client isolation, network policies, ACLs, and least-privilege access options. Implementers must never bridge a guest SSID into an internal VLAN; verifiers test from the actual guest network and confirm other internal paths remain blocked.

### 9.6. Cloud, Kubernetes, and IaC

**Request:** update security groups, firewall policies, API gateways, Kubernetes NetworkPolicies, or IAM roles so a workload can reach another service.

Evaluate:

- Account/subscription/project, VPC/VNet, region, namespace, label selectors, and owners.
- Network exposure via route tables, load balancers, NAT, transit gateways, or service meshes.
- Service account/CI runner privileges, direct cloud console edits, Terraform state access, and drift controls.
- PR/plan/approval pinned to the exact revision; avoid `terraform apply` when the plan changed post-approval.
- Verify **actual state** post-apply in target regions/clusters, not just pipeline logs.

Cloud attributes are dynamic: IPs, pods, endpoints, labels, and target groups change over time. Bind approvals to defined assets or conditions and re-verify when the environment shifts significantly.

## 10. Risk-Based Approval, Not Signature Counting

Not every change warrants a full CAB meeting. Overly slow workflows incentivize bypasses, whereas unbounded auto-approvals undermine SoD. A balanced model:

1. **Standard changes:** templates pre-approved by authorized roles, enforced by policy-as-code guardrails, deployed and logged automatically per run. Requesters cannot supply unconstrained inputs outside the template.
2. **Normal changes:** requester produces a diff; independent reviewers/owners inspect within SLA; deploy once approvals complete.
3. **High-impact changes:** add Security/Risk owners, two approval layers, or require canary/maintenance-window rollout.
4. **Emergency changes:** dedicated fast-track with clear accountability, stop conditions, and mandatory retroactive review.
5. **Unauthorized changes:** all out-of-workflow edits are detected, classified, and investigated; never rubber-stamped retroactively.

**SoD can be satisfied via automated controls designed, approved, and governed by independent roles** for low-impact standardized operations. Yet automation is not “independent” if the requester can alter the automation's rules or disable approval gates on their own ticket.

### 10.1. Approval SLAs and Escalation

Maintain:

- Response SLAs by risk tier and support hours.
- Backup approvers when primaries are on leave or unreachable.
- Escalation rules for stalled tickets—never auto-approve on timeout.
- Minimal decision-ready context for approvers, avoiding bloated approval chains where nobody reads details.
- Distinct statuses `requested`, `needs-info`, `approved`, `rejected`, `deployed`, `verified`, `expired`, `rolled-back` instead of collapsing everything into “done.”

Measure approval wait times and operational impact to improve workflows rather than opening unguarded shortcuts.

## 11. Emergency Cases: Boundaries Still Apply

During incident response, a broken firewall rule may need immediate rollback or an essential path may need temporary opening to restore service. Waiting for a full CAB may worsen impact. Organizations need a pre-approved **Emergency Change Procedure**.

### 11.1. Recommended Flow

~~~mermaid
flowchart TD
    A["Detect incident / urgent threat"] --> B["Verify severity, impact, and owner"]
    B --> C{"Authorized on-call approver available?"}
    C -->|"Yes"| D["Fast review; approve minimal scope and TTL"]
    C -->|"No"| E["Break-glass per pre-approved policy"]
    E --> F["Log actor, rationale, bounds, and independent alert"]
    D --> G["Bounded deployment; prefer safe rollback"]
    F --> G
    G --> H["Continuously monitor impact and protect logs"]
    H --> I["Retroactive review by independent reviewer within policy deadline"]
    I --> J["Revoke exception; update runbook and action items"]
~~~

**Essentials to preserve:**

- Invoke emergency track only when severity/impact criteria genuinely trigger, recording the incident ID.
- Obtain rapid approval from an independent on-call approver whenever feasible; otherwise, break-glass must rely on **pre-established delegation**, temporary privileges, real-time alerts, and mandatory post-review.
- Actions must be minimal, time-bounded, rollback-ready, and monitored; never expand scope beyond immediate remediation.
- Retain records of who invoked break-glass, who executed, commands/configs, UTC timestamps, rationale, impact, and post-reviewers.
- Once stable, an independent party reviews necessity, resulting changes, and residual risk; exceptions must never linger indefinitely.

**Retroactive approval does not make an unauthorized act authorized at the time it occurred.** That is why pre-approved emergency bounds and procedures are essential. If an actor exceeded authority, record and address it transparently—never forge timestamps or fabricate approvals.

### 11.2. “Segregation of Duties” with a Single On-Call Engineer

Small teams or night shifts may lack a second engineer immediately at hand. Ways to mitigate risk:

- Staff **two-line** on-call rotations (operations and security/risk) or rotating off-hours approvers.
- Pre-approve standard emergency actions: e.g., rollback to last-known-good only, bounded by device, TTL, and criteria.
- Use PAM/JIT for short-lived privileges tied to an incident/ticket, with session recording and alerts to an independent channel.
- Restrict standing production write rights and require **independent post-change review** within policy timelines.
- Label this explicitly as a **compensating control**, never claiming full SoD when one individual performed every step.
- Narrow on-call blast radius and reduce ad-hoc exceptions through automation and standardized templates.

One person logging in sequentially under two different accounts does not constitute “two people.”

## 12. Exceptions, Delegation, and Conflicts of Interest

### 12.1. Conditional Delegation

Primary approvers may delegate authority during absences. Delegation records must capture:

- Delegator, delegate, covered asset groups, and permitted risk tiers.
- Timeframe, rationale, and who verifies the delegation.
- Change types excluded from delegation.
- Conflict rule: a delegated approver cannot be the requester on the same ticket.
- Revocation upon expiry; auditing of decisions made under delegated authority.

Never let a requester pick an arbitrary colleague and have the system automatically grant them approver permissions.

### 12.2. The “Mutual Approval” Pattern

Suppose engineer A files ticket X and engineer B approves; B files ticket Y and A approves. This is **not automatically a violation** if the two changes are independent and both hold authority. However, a closed, repetitive approval loop or approvals lacking real review evidence warrant oversight.

Additional controls:

- Require an independent risk owner for sensitive changes.
- Monitor approval turnaround times, rejection/change-request rates, and self-bypass rates.
- Conduct random audits, approval-graph analysis, and config drift checks.
- Rotate reviewers where practical, without substituting unqualified staff for technical reviewers.
- Separate administration of approver groups from production deployment privileges.

### 12.3. Rules When the Approver Is Also the Beneficiary

If an approver would personally receive elevated access or is the sole owner of the modified system, evaluate potential conflict of interest. Policy may require a higher-level or independent approver, added security risk review, or formal risk acceptance. Never allow the recipient of privileges to approve their own access.

## 13. Auditing, Evidence, and Independent Verification

A trustworthy approval chain must capture **who, when, what exact content was approved, under which authority, and what outcome occurred**.

| Evidence | Required Details |
|---|---|
| Request | Ticket/change ID, requester identity, business reason, owner, source/destination, risk |
| Review | Reviewer identity, artifacts/diffs inspected, comments, test outcomes, decision |
| Approval | Approver identity, authority at approval time, revision/hash, UTC, conditions, TTL |
| Deployment | Service/implementer identity, artifact ID, UTC, target scope, results and errors |
| Actual state | Config version/hash, applied rule, policy precedence, asset/region |
| Validation | Verifier identity, test IDs, test source, allow/deny, performance and monitoring |
| Exception | Risk acceptor, scope, rationale, expiration, and review |
| Emergency | Incident ID, break-glass event, temporary privileges, alerts, retroactive review |
| Closure | Recovery/rollback outcome, ticket closure sign-off, action items |

### 13.1. Properties of an Audit Trail

- **Tamper resistance:** store audits behind independent permission boundaries with appropriate versioning/immutability, logging privilege edits/deletions.
- **Time integrity:** UTC, NTP/clock skew tracking, and distinguishing event time, ingest time, and collection time.
- **Identity binding:** tie user/service identities to accountable principals, never just IPs or shared admin logins.
- **Traceability:** link request → approval → exact artifact → deployment → observed state → verification.
- **Confidentiality:** keep tokens, private keys, credentials, and sensitive configs out of general tickets/CI logs.
- **Retention:** align with purpose, legal obligations, and policy, supporting legal holds without hoarding data forever “for audit.”

A comment saying “approved” does not prove approver authority, exact approved content, or accurate enforcement. Correlate logs across workflow, IAM, CI/CD, and target appliances.

### 13.2. Recommended Alerts

- Self-approval or approval by another account tied to the same person.
- Approval records created by accounts lacking approval rights.
- Deployment occurring without approval, on expired approval, or with mismatched digest.
- Direct production API/console access bypassing the pipeline.
- Implementers modifying Code Owners, branch protections, approver groups, or policy gates.
- Repeated break-glass activation outside incidents/schedules, or unrevoked emergency privileges.
- Policy changes lacking a matching change ID or missing deployment audit.
- Overdue exceptions, ownerless exceptions, or repeated automated renewals.
- Config changes originating from accounts authorized to alter audit collectors or log retention.

Verify that real alerts are triaged; avoid noisy rubber-stamp alerts that desensitize SOC analysts.

## 14. Measuring SoD Control Effectiveness

An organization can have thousands of “Approved” tickets and still lack effective control. Track meaningful metrics:

| Metric | Meaning | Careful Interpretation |
|---|---|---|
| % of in-scope changes with valid approval | Workflow coverage | High ticket count does not prove review quality |
| % of self-approvals blocked | Rule enforcement rate | High block counts may reflect poor UX/rules or bypass attempts |
| % of deployments matching approved revision/hash | Integrity from approval to deploy | Measure against actual deployed artifacts, not just PRs |
| % of out-of-pipeline changes detected | Drift control effectiveness | Unknown undetected bypasses limit accuracy |
| Review cycle time p50/p95 | Coordination latency | Slice by risk tier; never trade controls for raw speed |
| Change failure rate | Share of changes causing incidents/rollbacks | Normalize by complexity, service type, and traffic |
| Emergency/break-glass frequency | Reliance on expedited paths | Spikes require root-cause and scope analysis |
| Exception overdue rate | Discipline in retiring exceptions | Track both valid renewals and overdue backlog |
| % of changes with post-check PASS | Verification thoroughness | PASS is incomplete if negative tests were skipped |
| Audit completeness | End-to-end linkage request–approve–deploy–verify | Periodically sample records for completeness and integrity |

### 14.1. Reference Formulas

~~~text
Approval compliance rate =
  In-scope changes with valid pre-deployment approval
  / Total in-scope changes requiring approval

Artifact binding rate =
  Deployments matching the exact approved revision/hash
  / Total deployments requiring binding

Emergency review completion rate =
  Emergency changes independently reviewed on time
  / Total emergency changes

Exception expiry compliance =
  Exceptions expired or validly re-approved on time
  / Total exceptions due for review
~~~

Report metrics alongside denominators, time windows, risk tiers, data sources, and known measurement gaps. Never treat approval rates as the sole security metric; pair them with incidents, misconfigurations, exposure, detection latency, and verification quality.

## 15. Case Study: Firewall Rule for a Payments Application

### 15.1. Hypothetical Context

The application team needs payment app nodes in segment `10.40.2.0/28` to reach a database at `10.40.8.10` on `5432/tcp`. Current policy blocks this traffic. An engineer proposes opening the rule at 09:00 UTC with a canary rollout off-peak.

This is a **learning scenario** using illustrative private addresses; it does not describe a real system or provide production change commands.

### 15.2. Initial Proposal

~~~yaml
change_id: CHG-NET-2026-005
purpose: "Allow payments app to access DB"
requester: "network-engineer-17"
service_owner: "payments-owner"
environment: "production"
requested_rule:
  source_cidr: "10.40.2.0/28"
  destination_ip: "10.40.8.10"
  protocol: "TCP"
  destination_port: 5432
  action: "ALLOW"
reason: "Workloads need DB access over internal network"
expected_duration: "persistent unless reviewed"
test:
  permitted: "app subnet -> DB:5432"
  denied: "user subnet -> DB:5432"
rollback: "restore prior approved policy revision"
status: "DRAFT_EXAMPLE"
~~~

**Review findings:** the source is an entire subnet rather than specific workloads; what TLS/mTLS or identity controls does the DB enforce? Could rule precedence accidentally allow user subnets via NAT? Can an identity-based policy replace raw CIDRs? “Persistent unless reviewed” needs an owner and review interval; production requires explicit risk understanding before approval.

### 15.3. SoD Workflow Execution

1. **Requester** creates the ticket and policy diff, attaching network paths and owner details.
2. **Payments owner** confirms business need, DB scope, timing, and data involved.
3. **Independent security approver** evaluates CIDRs/ports, segmentation, TLS, NAT, direction, deny boundaries, and data exposure risk.
4. **Technical reviewer** verifies syntax, rule order, matching cloud/security groups, rollback readiness, policy-as-code output, and tests.
5. System **stamps the revision/hash** of the approved configuration and locks the deployment window.
6. **Deploy service** applies the exact artifact in a canary wave without privileges to edit approvals or audit logs.
7. **Verifier** checks permitted and denied connections, effective firewall config, IDS/IPS logs, and application health.
8. **Ticket** closes after owner confirmation and evidence archival; if anything fails, roll back and log an incident if impacted.

### 15.4. Defect Caught by the Gate

After approval on revision `rev-2`, the requester alters `source_cidr` to `10.40.0.0/16` in `rev-3` “to avoid editing it again later.” The CI/CD pipeline detects an **artifact hash mismatch against the approval**, blocks deployment, and requires re-approval.

This demonstrates the core value of SoD: **the reviewer is not merely a second person—the approval is bound to the exact authorized content**.

### 15.5. What If an Incident Still Occurs?

Suppose an accurately approved rule disrupts connectivity due to policy ordering and NAT:

- Trigger stop conditions and roll back per runbook.
- Preserve logs, config diffs, UTC timestamps, deployed version, actor, and recovery outcomes.
- Post-incident review examines test coverage, rule ordering, approval quality, and verification steps.
- Update policy-as-code tests and playbooks rather than concluding “just add another signature.”

SoD is one link within change management and defense in depth.

## 16. Mini Case Study: IDS/IPS Exception During an Incident

A business application is falsely blocked by IPS, and operations wants to disable the entire IPS policy.

**Improper handling:** an engineer opens a ticket, self-approves, disables the sensor, declares “service restored,” sets no expiration, and records no evidence.

**Risk-aligned SoD handling:**

1. Incident commander confirms urgency and engages the service owner; the engineer provides log samples, signature ID, and exact flow.
2. Independent security/on-call approver evaluates a narrower exception scoped by source/app/zone/signature for the minimum duration.
3. If feasible, switch only that signature to detection mode **without disabling the entire sensor**; specify alert collection and expiration.
4. Link the incident ID to the change revision, JIT privilege, audit, and effectiveness monitoring.
5. Post-recovery, another reviewer investigates the false positive, evaluates detection gaps, revokes the exception when ready, and files follow-up actions.
6. If break-glass is unavoidable because no approver can be reached, act strictly within pre-authorized emergency bounds, preserve evidence, and complete independent retroactive review.

This protects **availability** without recklessly undermining **detection integrity**.

## 17. Common Failure Modes

| Situation | Problem | Improvement |
|---|---|---|
| Ticket reads “Approved” with no reviewer identity | Unverifiable who decided | Enforce named identities and immutable decision logs |
| Requester adds themselves to approver group | SoD bypassed via IAM | Separate entitlement administration; run independent access reviews |
| Different names using the same shared account | No individual accountability | Individualize identities, enforce MFA, eliminate shared admins |
| Approval granted before a new commit | One version approved, another deployed | Invalidate approval on edit; bind to digest |
| Approver sees only prose summary, not the diff | Insufficient basis to judge risk | Display semantic diff, tests, owner, and impact |
| Deployment reports success but live rule differs | Missing reconciliation/rollback | Verify applied state, config hash, and live traffic |
| Emergency track used for routine tickets | Bypass becomes normal operations | Fix SLAs, staff backup on-call, audit emergency usage |
| Two engineers rubber-stamp each other instantly | Signals lack of real independence | Risk-based audits and cross-team reviewer rotation |
| Approver lacks service/cloud topology context | Superficial review misses NAT/IPv6/VPC | Assign qualified reviewers or add domain experts |
| Pipeline lets admins bypass unlogged | Enforcement gate has holes | Protected branches, PAM, independent alerts, reviews |
| Requester sets multi-year policy expiration | Exceptions never retire | Enforce risk-based TTL/review ceilings |
| Execution privilege sits in a standing role | Can deploy without tickets | Use JIT deployment privileges gated by change approval |
| Audit logs capture secrets/private keys | Auditing creates new exposure risk | Redact, use secret vaults, restrict audit access |
| Verifier tests only allow paths | Unintended over-permission missed | Test denied paths, IPv4/IPv6, and multiple zones |

## 18. Standardized Runbook for Network Operations

~~~text
PREPARE
  1. Identify asset/service owner, ticket ID, and purpose.
  2. Capture baseline and describe policy diff, source/dest/port/zone.
  3. Record risk, duration, impact, test plan, and rollback.

REVIEW
  4. Workflow selects approver by authority/risk/asset ownership.
  5. Block requester == approver and conflicting privilege pairs.
  6. Technical/security review; return for info if incomplete.
  7. Record approve/reject with identity, UTC timestamp, and revision/hash.

DEPLOY
  8. Verify approval remains valid with unchanged diff/asset scope.
  9. Grant time-bounded deploy privilege and deploy the approved artifact.
 10. Monitor canary, logs, policy convergence, and stop conditions.

VERIFY
 11. Reconcile desired vs. applied; test allow/deny across zones.
 12. Check resources, SLOs, IDS/IPS, DNS, VPN, and audit events.
 13. On failure: pause, roll back, log incident, notify owners.

CLOSE
 14. Revoke JIT/exception access; close test accounts/sessions.
 15. Archive evidence, owner sign-off, and retention/expiry.
 16. Review KPIs, bypass attempts, review quality, and action items.
~~~

### 18.1. Pre-Approval Checklist

- [ ] Requester, approver, and asset owner identities/roles are clear; no self-approval.
- [ ] Asset, zone, tenant, account, source/destination, port/protocol are accurate.
- [ ] Business rationale exists and lower-privilege alternatives were evaluated.
- [ ] Security assessment covers NAT, routing, IPv6, and sensitive data.
- [ ] Diff/version/hash of the exact deployment payload is attached.
- [ ] Allow **and** deny tests, rollback, maintenance window, and observers are defined.
- [ ] Expiration, owner, and revocation steps exist for any exception.
- [ ] Approver holds proper authority and viewed complete supporting evidence.

### 18.2. Deployment and Verification Checklist

- [ ] CI/CD/PAM verified approval, identity, version, expiration, and scope.
- [ ] No unmonitored console/API or admin role bypass occurred.
- [ ] Deployed using a least-privilege audited identity.
- [ ] Live config matches approved content by version/hash or snapshot.
- [ ] Permitted flows work; out-of-scope flows remain blocked.
- [ ] No abnormal impact on firewalls, VPN, DNS, IDS/IPS, or services.
- [ ] Exceptions/JIT revoked on time; logs verified free of secrets.
- [ ] Outcome confirmed by appropriate owners and ticket closed with full traceability.

## 19. Self-Check Questions

**1. Two distinct accounts belong to the same person; one creates the ticket and the other approves. Is SoD satisfied?**

No. SoD requires **distinct independent principals with authority**, not merely different usernames. IdP/auditing must prevent one person from requesting and self-approving across two accounts; govern service accounts and delegation properly.

**2. An approver authorizes opening port 443 to a `/32`, then before deployment the requester edits it to `/16`. Does the old approval remain valid?**

It must not remain valid. Scope expanded; recompute the diff/hash and require fresh risk-based approval.

**3. Must every operational action carry two human signatures?**

No. Low-impact standard changes can use pre-approved templates and automated guardrails/auditing. Changes altering privileges or sensitive networks require independent approval per policy.

**4. Why must an approver understand applications and topology rather than just checking port numbers?**

The same port can reach broad subnets, management zones, or sensitive data services. NAT, routing, IPv6, proxies, and rule order can create impacts far beyond a one-line summary.

**5. Does using break-glass at night mean SoD was satisfied?**

Not automatically. It may be an exception/compensating control; it requires pre-authorized emergency scope, JIT, auditing, alerts, bounded impact, and independent post-stabilization review.

**6. A GitOps PR has two approvals, yet the runner can edit both source policy and logs—is that safe enough?**

No. Protect branches/pipelines, constrain runners, separate audit privileges, bind exact artifacts, and detect production edits made outside the standard pipeline.

**7. After deploying a firewall rule, the appliance returns “success.” Can the ticket close immediately?**

No. Verify applied config, permitted and denied flows, logs, availability, and rollback readiness. API success never replaces post-change verification.

**8. An approver misses the SLA. Should the ticket auto-approve on timeout?**

No by default. Escalate to backup approvers or follow qualified emergency procedures. A timeout is never a risk-acceptance decision.

**9. Does SoD completely prevent two people from colluding?**

No. Pair SoD with independent audits, least privilege, risk reviews, access certifications, monitoring, and live testing. SoD prevents unilateral action and establishes accountability, rather than serving as an absolute control.

**10. Why distinguish “approved revision” from “applied revision”?**

Because appliances or pipelines can deploy a different version, partially deploy, or roll back. Auditing must prove **what was approved** equals **what is enforced**, or explain any discrepancy.

---

**Key takeaway:** Segregation of Duties is not merely adding a second signature. It means structuring **requesting, approving, and deploying authority across independent boundaries**, binding approvals to **exact content and timeframes**, blocking bypasses, and proving **actual post-change operational state**. Combined with RBAC/PAM, GitOps, auditing, testing, and disciplined emergency handling, SoD lowers the risk of erroneous or unauthorized network changes while supporting safe operations.
