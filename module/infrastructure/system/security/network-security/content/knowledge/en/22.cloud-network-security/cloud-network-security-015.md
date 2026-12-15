# IAM Authorization for Network Configuration Changes

> **Chapter:** Cloud Network Security  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Defense-in-depth architecture spanning network segmentation, firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, cloud protection, and traffic analysis.  
> **Focus:** Granting the right people, services, resources, operations, and timing for **cloud network configuration changes**—combining IAM/RBAC, account/project structure, guardrails, Infrastructure as Code, logging, drift detection, and incident response.

## 1. Why IAM authorization for network changes matters

In cloud environments, **network configurations are security assets**. Any identity permitted to edit a **security group, network security group (NSG), firewall policy, route table, network peering, DNS, load balancer, VPN, or private endpoint** directly reshapes the access paths protecting the organization.

For example, an operator tasked solely with updating an HTTPS port on a test app could accidentally or maliciously:

- Open **`0.0.0.0/0`** to SSH/RDP or sensitive production admin ports.
- Shift routes so traffic traverses an uninspected gateway or unintended path.
- Establish peering/transit links bridging previously isolated VPCs/VNets.
- Disable cloud firewalls or delete **flow/security logs**.
- Redirect private DNS to wrong endpoints or alter egress to open data exfiltration paths.
- Edit load balancers/listeners to bypass WAF, mTLS, or authentication requirements.

Such changes occur via **consoles, CLIs, REST APIs, SDKs, Terraform, CI/CD, or automation accounts**. Granting full cloud admin privileges for minor tasks massively expands **blast radius** whenever an account, token, or pipeline is compromised.

**Identity and Access Management (IAM)** governs who or what can invoke **cloud management APIs** on which resources. For networking, the objective is **control-plane least privilege** backed by guardrails that block dangerous settings even when an operator holds edit permissions.

**Core message:** Permission *to edit a network policy* differs from permission for traffic *to traverse that policy*. IAM governs who creates/edits/deletes rules; firewalls, security groups, and routes govern packets flowing under those rules. **Both layers must be protected.**

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **IAM control-plane authorization** from **data-plane network enforcement**.
2. Inventory high-risk network APIs/resources involving **create/update/delete/attach/associate**.
3. Design **read-only, operator, deployer, reviewer, network-security admin, and break-glass** roles.
4. Understand core differences across **AWS IAM/SCP**, **Azure RBAC/PIM/Policy**, and **Google Cloud IAM/Organization Policy**.
5. Scope **accounts/subscriptions/projects, resources, tags/conditions, and session durations** prudently.
6. Integrate **Git, code review, IaC plans, policy-as-code, pipeline identities, approvals, and drift detection**.
7. Detect, investigate, and remediate unauthorized network changes using audit logs, state/config inventories, and flow telemetry.

## 2. Terminology and scope

| Concept | Meaning in this lesson | Key distinction |
|---|---|---|
| **IAM** | Authentication and authorization governing who invokes cloud APIs | Does not directly inspect data-plane packets once configured |
| **Principal** | User, role, service principal, service account, workload or automation identity | Principal != source IP address |
| **Action/permission** | Granted API call or operation set | `Read`/`List` differs sharply from `Create`/`Update`/`Delete`/`Attach` |
| **Resource** | Security group, route table, firewall policy, VPC/VNet, DNS zone, LB, VPN gateway, etc. | Rights on one object may not block dependent behavior |
| **Scope** | Account, org, subscription, project, folder, resource group, single resource | Wider scopes raise blast radius |
| **Role** | Collection of permissions assigned within a scope | Role name never replaces inspecting real permissions |
| **RBAC** | Role-based access control | Roles must align with tight scopes and lifecycles |
| **ABAC/conditions** | Access evaluated by attributes, tags, timestamps, or supported conditions | Not every API/resource supports every condition key uniformly |
| **Guardrail** | Preventive constraint blocking out-of-policy edits (explicit deny, org policy, admission) | Guardrails restrict; they do not grant permissions |
| **Separation of duties** | Separating proposer, approver, applier, and auditor | Defeated if one account controls all steps |
| **JIT/PIM/PAM** | Short-lived, approved privilege elevation | Does not replace auditing or credential hygiene |
| **IaC** | Declarative infra code (Terraform/OpenTofu, CloudFormation, Bicep) | Plan and apply need secure identity, approvals, and state locks |
| **Drift** | Live cloud state diverging from approved baseline/IaC | Can stem from incidents, valid hotfixes, or unauthorized edits |
| **Break-glass** | Tightly controlled emergency access when normal paths break | Never leave as standing admin access for all staff |

## 3. Control plane vs. data plane: two layers to govern

**Control plane:** APIs/consoles used to create VPCs/VNets, alter routes, edit firewalls, attach peers, swap NAT gateways, toggle logging, or assign service-account roles.

**Data plane:** live application packets flowing across LBs, VPNs, firewalls, routes, and endpoints under applied configurations.

~~~mermaid
flowchart TB
    U[Engineer / Admin / Automation] --> I{IAM / RBAC checks API rights}
    I -- Deny --> X[Cannot alter cloud resource]
    I -- Allow --> C[Cloud Network Control Plane]
    C --> S[Security Group / NSG / Firewall Policy]
    C --> R[Routes / Peering / Transit]
    C --> D[DNS / Private Endpoint / Load Balancer]
    S --> P[Data Plane: App traffic]
    R --> P
    D --> P
    C -. Admin audit events .-> A[Cloud Audit / SIEM]
    P -. Flow / WAF / Network logs .-> A
~~~

An engineer **lacking firewall-edit rights** can still reach an app if data-plane policies allow it. Conversely, an engineer **holding firewall-edit rights** does not automatically hold OS login credentials for VMs behind that firewall.

### 3.1. Mistakes to avoid

Never treat an **IAM "Network Admin" role** as proof the network is secure. Authorized holders can still misconfigure rules—verify **actual runtime enforcement** via policy checks, reachability tests, data-plane logs, and defense in depth.

### 3.2. Watch side paths too

Locking down one security group fails if workloads remain reachable over **public LBs, secondary NICs, peering, private endpoints, VPNs, IPv6, or routes bypassing firewalls**. Pair IAM governance with network testing across all side paths.

## 4. Inventory: which network mutations are sensitive?

Before crafting IAM roles, map **who owns each resource type** and the blast radius of edits.

| Resource / operation | Risk if over-privileged | Example tight target |
|---|---|---|
| **Security group / NSG / firewall rule** | Exposes admin/DB ports to Internet or bad sources | Edit dev app rules only; forbid deleting baseline denies |
| **Route tables, UDRs, static/dynamic routing** | Steers flows through unmonitored hops, bypasses inspection, causes outages | Edit valid routes strictly inside sandbox |
| **VPC / VNet / subnets** | Expands trust boundaries, exposes workloads, triggers CIDR overlap | Separate subnet creation from production attachment |
| **VPC peering / Transit Gateway / VNet peering** | Bridges previously isolated domains; wide propagation | Require multi-team review and dual-end checks |
| **Cloud VPN, dedicated interconnects** | Bridges on-prem/partners; learns broad routes | Separate peer onboarding from route approvals |
| **Internet gateways, NAT, egress gateways** | Opens out-of-policy inbound/outbound paths | Constrain attachment rights and egress rules |
| **Load balancers, listeners, target groups** | Strips TLS/WAF/mTLS or points to rogue backends | Allow per-service target swaps; lock listener security |
| **DNS public/private zones, forwarders/resolvers** | Redirects hostnames, leaks queries, breaks TLS trust | Restrict zone/record edits to assigned owners |
| **Private endpoints / VPC endpoints / service connections** | Opens private paths to sensitive services | Restrict service targets, VPCs, endpoint policies, approvals |
| **Cloud network firewall / WAF policies** | Disables inspection, adds allow-all, halts logs | Dedicated security role + change approval |
| **Flow logs, audit exports, diagnostic settings** | Blinds visibility or redirects log sinks | Restrict to security platform role; block disabling |
| **NACLs, policy routes, global edge** | Breaks flows or alters perimeter policies | Scope testing, staged rollout, and rollback |
| **Network resource IAM / ACLs** | Grants self permission to alter all other networking | Separate IAM edits from network operations |

**One API workflow spans dependent assets.** Creating peering is step one; routes, firewalls, DNS, and IAM on both ends establish working exposure. Design permissions around **entire operational chains**, not isolated API names.

## 5. Least privilege: who, what, where, and when?

Sound policies specify:

- **Principal:** authenticated human user, role, CI job, workload, or partner?
- **Action:** List/Describe vs. Create, Update, Delete, Associate, Attach, Share, DisableLogging?
- **Resource scope:** exact account/subscription/project, VPC/VNet, resource group, region, or specific route table/SG?
- **Conditions:** MFA required, short-lived session, tags, trusted admin source IP, JIT approval, or platform attributes?
- **Environment:** dev, staging, prod, or management/shared-services?
- **Duration:** how long is access needed—does it auto-expire and undergo review?
- **Owner:** who accounts for changes and post-change verification?

### 5.1. Read access differs from write access

An engineer diagnosing incidents needs read access to routes and firewall rules across regions, never **`DeleteRoute`, `ReplaceRoute`, `AuthorizeSecurityGroupIngress`, or NSG edits**. Separating **read-only network observability** from **mutations** curbs human error and credential abuse.

### 5.2. Create rights differ from attach/apply rights

Where resources are **created independently** and then **attached to production**, gating `Create` alone is insufficient. Govern **`Attach`/`Associate`/`Update`/`Apply`** and endpoint policies too—a principal allowed to attach an empty firewall policy to a core network can strip defenses without editing the main policy.

### 5.3. Narrow resource scope alone does not protect rule content

Even if a principal can edit **only security group `sg-app-prod`**, they can still insert **`0.0.0.0/0 TCP/22`** unless content controls stop them. Resource scoping governs **which SG**, while **rule-content validation** governs **which values are allowed inside**.

## 6. IAM decisions and guardrails: avoid over-simplification

Each cloud evaluates permissions differently. Conceptually distinguish:

1. **Identity permissions:** does the user/role/principal allow the API call?
2. **Resource/scoped permissions:** does the target resource/scope permit it?
3. **Organizational guardrails / explicit denies:** do org policies block out-of-standard configs?
4. **Session conditions:** MFA, source network, resource attributes, and session age?
5. **Dependent permissions:** does the API call require extra IAM, subnet, log sink, cert, or KMS rights?
6. **Service-specific authorization:** do separate policies guard the private endpoint, firewall manager, or connected service?

~~~mermaid
flowchart TD
    A[Principal requests network edit] --> B{Authenticated with valid session?}
    B -- No --> X[Deny + audit]
    B -- Yes --> C{IAM/RBAC permits action & resource scope?}
    C -- No --> X
    C -- Yes --> D{Org guardrail / explicit deny / policy constraint?}
    D -- Deny --> X
    D -- Pass --> E{Dependent permissions, conditions, approvals?}
    E -- No --> X
    E -- Pass --> F[Apply controlled mutation]
    F --> G[Audit config edit + verify effective network policy]
~~~

This diagram teaches **conceptual flow**, not the exact evaluation logic of AWS, Azure, or GCP. Azure policies evaluate across nested scopes with distinct deny-assignment rules, and AWS SCPs/permission boundaries work differently from Azure RBAC or GCP IAM. Never use pseudocode alone to predict complex cross-account or resource-policy outcomes.

### 6.1. Guardrails usually do not grant permissions

**AWS Service Control Policies (SCPs), permissions boundaries, Azure Policy, and GCP Organization Policy** set maximum boundaries and compliance checks—**never replacing an explicit IAM/RBAC allow**. Passing compliance checks also never waives business change approval.

### 6.2. Not every API supports resource-level permissions

Certain cloud APIs permit scoping only at **account/project** level or require wildcard actions/resources depending on service version. Compensate using **org policies, supported conditions, account/project isolation, CI/CD brokers, and policy-as-code**—never deploy rules that look strict in JSON while the provider ignores the resource filter.

## 7. Classifying principals and matching risks

| Principal | Typical duties | Primary risk | Protective controls |
|---|---|---|---|
| **Network viewer** | Triage, inspect routes and rules | Viewing sensitive network topology | Scoped read-only + access audits |
| **App engineer** | Edit SGs for dev apps | Opening prod ports if scopes mix | Separate envs, roles, and scopes |
| **Network operator** | Maintain assigned VPNs, routes, LBs | Bad route disrupts wide network | JIT, change reviews, rollbacks |
| **Network security admin** | Firewalls, guardrails, inspection | Disabling protections or logs | MFA, dual approval, independent audits |
| **CI/CD deployer** | Apply reviewed IaC repos | Pipeline breach alters many nets | Short-lived federation, protected branches |
| **Vendor / contractor** | Contracted network maintenance | Long-lived keys, loose tracking | Scoped access, expiry, session logs |
| **Cloud service principal** | Auto-manage endpoints, DNS, NAT | Wide service roles or impersonation | Strict trust policies, dependent checks |
| **Break-glass admin** | Emergency recovery if IAM/control plane breaks | Unchecked full privileges | Locked procedure, alerts, post-incident review |

### 7.1. Human credentials differ from workload credentials

Humans should use **SSO/federation, MFA, and short JIT sessions**, whereas CI/CD should use **workload identity federation / short-lived role assumption**. Never store long-lived network-admin keys inside repos, container images, or plain pipeline variables.

### 7.2. Indirect privilege escalation

A principal lacking direct firewall-edit APIs can still **gain network mutation power indirectly** if they can:

- Attach a **high-privilege IAM role** to compute/workloads they control.
- **Impersonate a service account** or assume overly permissive roles.
- Edit trust policies/bindings to add themselves.
- Modify CI/CD workflows to execute commands under a stronger deploy identity.
- Launch VMs/containers attached to privileged instance profiles or service accounts.

Audit complete **escalation chains**, never merely explicit `network:*` actions.

## 8. Separation of duties and responsibility matrix

Production network changes should split **requester, reviewer/approver, deployer, and verifier** according to risk.

| Role | Read inventory | Propose IaC | Approve | Apply prod | Protect logs/guardrails |
|---|---|---|---|---|---|
| **Developer** | App-scoped | Yes, app repo | Cannot self-approve | Never direct | No |
| **Network engineer** | Duty-scoped | Yes, net repo | Peer review per risk | Scoped/JIT | Cannot disable guardrails |
| **Security reviewer** | Broad read | Can propose | Approves security policy | Separate from reviewer where needed | Reviews configs/drift |
| **CI deployment role** | State & needed scope | Never authors intent | No | Executes approved pipeline | No |
| **Security platform operator** | Owner-scoped | Yes, guardrail repo | Per change board | Separate pipeline | Dedicated role + audits |
| **Auditor / SOC** | Read-only + logs | No | No | No | Read & investigate only |
| **Emergency operator** | Incident-scoped | Approved hotfixes | Emergency workflow | Temp logged access | Independent oversight |

**Separation of duties is more than two PR checkboxes.** If one person can bypass branch protections, self-approve, and assume the deploy role, independence is illusion. Lock down **repo settings, `CODEOWNERS`, branch policies, CI secrets/identities, and permissions to edit pipelines**.

### 8.1. RACI for major changes

- **Responsible:** Network engineering prepares implementation and rollback plans.
- **Accountable:** Network/product owner signs off accountability.
- **Consulted:** Security/identity, SRE, app owners, connected partners.
- **Informed:** SOC/NOC, help desk, impacted teams.

**Opening Internet ingress, shifting default routes, bridging prod–partner links, or disabling inspection/logging** demands formal multi-party approval—never sole execution by one admin key.

## 9. Risk-tiered permission matrix

| Change class | Dev/Test | Production app zone | Shared network / perimeter | Suggested role tier |
|---|---|---|---|---|
| Read routes/SGs/NSGs | Scoped read | Scoped read | Monitored read | Viewer |
| Add app HTTPS rule | Owner operator | IaC + review | Approved only | Scoped deployer |
| Open public SSH/RDP | Not by default | Deny per baseline | Deny / strict break-glass | Guardrail |
| Edit default route | Limited sandbox | Dedicated change | High risk | Network operator + review |
| Edit peering/transit | Bounded sandbox | Multi-owner approval | High risk | Core network team |
| Edit firewall/WAF allowlist | Test scope | Security review | Security owner | Security deploy role |
| Disable Flow/Audit logs | Not by default | Deny | Security emergency only | Separate security role |
| Edit deploy IAM roles | No | No | IAM/security admins only | Segregated identity team |
| Delete VPC/VNet/VPN GW | Controlled sandbox | Approval/backup/rollback | Highly restricted | Short JIT emergency |
| Edit private DNS zones | Dev service scope | Owner + change ticket | Shared resolver review | DNS-scoped role |

**Control dangerous actions beyond simple "admin" labels.** Separate permissions for **`Create`, `Update`, `Delete`, `Attach`, `Associate`, `Share/Peering`, and `DisableLogging`**. A role lacking `Delete` can still break production via `UpdateRoute`.

## 10. AWS: IAM, Organizations, and VPC edits

### 10.1. Core defense layers

AWS combines:

- **IAM identity-based policies** on roles/users.
- **Role trust policies** governing who may assume roles.
- **AWS Organizations SCPs** capping maximum permissions per org/OU/account.
- **IAM permissions boundaries, session policies, and explicit denies** per access path.
- **Resource policies** on supported assets like endpoints or service resources.
- **IAM condition keys** where supported by each API (tag conditions vary across actions).
- **CloudTrail, AWS Config, VPC Flow Logs**, and related network/audit services.

**SCPs grant zero permissions** and never replace IAM policies; **permissions boundaries likewise only cap maximum rights** per evaluation logic. Always review **granted permissions, role trust policies, and assume-role paths** together.

### 10.2. High-scrutiny EC2/VPC API actions

Illustrative API names (non-exhaustive):

| Category | Example APIs/actions | Impact |
|---|---|---|
| Security group ingress | `ec2:AuthorizeSecurityGroupIngress`, `ec2:RevokeSecurityGroupIngress` | Add/remove inbound rules |
| Security group egress | `ec2:AuthorizeSecurityGroupEgress`, `ec2:RevokeSecurityGroupEgress` | Alter outbound allowances |
| Routing | `ec2:CreateRoute`, `ec2:ReplaceRoute`, `ec2:DeleteRoute` | Alter next hops/reachability |
| Route association | `ec2:AssociateRouteTable`, `ec2:ReplaceRouteTableAssociation` | Bind route tables to subnets/gateways |
| Network ACLs | `ec2:CreateNetworkAclEntry`, `ec2:ReplaceNetworkAclEntry`, `ec2:DeleteNetworkAclEntry` | Alter stateless subnet ACLs |
| Peering | `ec2:CreateVpcPeeringConnection`, `ec2:AcceptVpcPeeringConnection` | Bridge VPC trust/connectivity |
| Flow logging | `ec2:CreateFlowLogs`, `ec2:DeleteFlowLogs` | Enable/disable VPC flow telemetry |
| IAM-dependent | `iam:PassRole` and related role-passing rights | Lets service assume powerful roles |

Verify **resource-level scoping, tag condition support, and dependent actions in the AWS Service Authorization Reference** for every API before shipping prod policies. Never assume seeing an SG ARN means every related action restricts cleanly by that ARN.

### 10.3. Least-privilege design example

App developers need to view SGs and propose dev rule changes. Never grant **`ec2:*` on `*`** just to edit one rule. Design:

1. **`ReadNetworkInventory`** role granting only needed `Describe`/`List` actions.
2. IaC pipeline **`deployer` role** constrained strictly to target env account and resource classes.
3. Guardrails blocking **public SSH/RDP, broad egress, and flow-log deletion** per supported mechanisms.
4. Pipeline role **trust policy** locked to exact approved repo, branch/ref, and environment.
5. **CloudTrail/Config** auditing API mutations alongside **VPC Flow Logs** for data-plane flows—neither replaces the other.

### 10.4. Tag-based IAM is not a silver bullet

Policies matching **`Environment=dev`** help where supported, yet must address **who edits tags**, untagged creation steps, shared resources, actions lacking tag conditions, and dependent assets. If an attacker can re-tag a prod asset as `dev`, tag-based restrictions collapse.

## 11. Azure: RBAC, PIM, and scoped network governance

Azure assigns management permissions via **Azure RBAC** across management groups, subscriptions, resource groups, and resources—separating control-plane **`Actions`** from service-specific **`DataActions`**.

### 11.1. Examine built-in roles carefully

**Network Contributor** manages networking assets yet becomes **overly broad** when granted at subscription scope or shared resource groups mixing VNets, NSGs, LBs, and routes. **Owner** additionally manages access assignments—never grant Owner just to "fix one network rule".

Use scoped **custom roles** where narrower edits suffice, checking resource-level support and ARM dependent actions carefully. Never rely on a role's friendly name to restrict NSG rule *contents*.

### 11.2. Azure governance and audit controls

| Layer | Purpose |
|---|---|
| **Azure RBAC** | Who invokes management actions at each scope |
| **Microsoft Entra ID** | Identities, logins, MFA, workload identities |
| **Privileged Identity Management (PIM)** | Time-bound, approved JIT elevation where licensed/configured |
| **Azure Policy** | Evaluates, audits, modifies, or denies resource configs by effect |
| **Resource locks** | Blocks accidental deletion/modification per lock level |
| **Activity Log** | Records control-plane events across scopes |
| **Network Watcher / VNet flow logs (check legacy NSG log lifecycle)** | Traffic telemetry and network diagnostics |
| **Diagnostic settings / Log Analytics** | Ships supported telemetry to managed sinks |

**Never expect resource locks or Azure Policy to replace IAM RBAC.** Policy effects, exemptions, assignment scopes, and exemption permissions require independent auditing. For flow logs, track **current service support and migration plans** away from legacy NSG flow logs.

### 11.3. Practical scenario

An app team needs to update a dev LB backend pool. Granting Network Contributor on the prod subscription exposes unrelated core infra. Scope strictly to the **dedicated dev resource/resource group**, or route edits through a reviewed pipeline checking privileged actions.

**Never mix role-assignment rights with NSG/route-edit rights**—allowing someone to grant roles lets them escalate themselves freely.

## 12. Google Cloud: IAM, Shared VPC, and Organization Policy

Google Cloud evaluates permissions down **organization → folder → project → resource** hierarchies via basic, predefined, or custom roles.

### 12.1. Common network role tiers

| Need | Approach | Verify |
|---|---|---|
| View configs | Viewer / custom read-only | Covers needed routes, firewalls, IPs, flow logs? |
| Manage networks | Network admin or scoped custom network role | Blocked from editing unintended prod/shared nets? |
| Manage firewalls | Security admin or firewall-policy role per product | Blocked from weakening firewall priorities/policies? |
| Manage DNS | Zone-scoped DNS roles | Zone boundaries, private visibility, record edits |
| Shared VPC | Host-project vs. service-project network rights | How far can service projects affect host networks? |
| Automation | Service accounts + workload identity federation | Who can impersonate, attach, or `actAs` the SA? |

Predefined roles like **`roles/compute.networkAdmin`** and **`roles/compute.securityAdmin`** are starting points for analysis, **not static guarantees**. Inspect current permission lists and exact project/resource bindings.

### 12.2. Shared VPC is a critical boundary

In Shared VPC, the **host project** owns shared networking while **service projects** run workloads. Broad host-project roles let one app team disrupt **many peer service projects**. Separate **host network governance** from **service-project deploys**, scoping subnet-use bindings strictly as designed.

### 12.3. Organization Policy and auditing

- **Organization Policy** applies supported constraints restricting architectures/features.
- **Cloud Audit Logs** record activity—distinguishing Admin Activity from Data Access logs.
- **VPC Flow Logs / Firewall Rules Logging** trace data-plane flows without showing who edited rules.
- **Cloud Asset Inventory** tracks configuration state and drift—protect asset exports carefully.

**Organization Policy grants zero IAM permissions.** IAM denies, conditions, and tags have specific limits—never assume one custom condition blocks **every** firewall or route mutation across all resource types.

## 13. Comparing three clouds by objective

| Objective | AWS | Azure | Google Cloud |
|---|---|---|---|
| API permissions | IAM roles/policies | Azure RBAC roles | IAM roles/bindings |
| Hierarchy / scopes | Organizations / OU / account / resource | Management group / subscription / RG / resource | Org / folder / project / resource |
| Org guardrails | SCPs & org guardrails | Azure Policy & deny assignments | Organization Policy & IAM deny |
| Just-in-time access | Role assumption, federation, approvals | Entra PIM / JIT | Short-lived creds, org JIT workflows |
| Human vs. CI identity | Federated IDs / role trust | Entra workload ID / service principal | Service accounts / workload ID federation |
| Change audits | CloudTrail / Config | Activity Log / change history | Cloud Audit Logs / Asset Inventory |
| Packet/flow telemetry | VPC Flow Logs & telemetry | VNet flow / network telemetry | VPC Flow Logs / Firewall Rules Logging |
| IaC | CloudFormation, Terraform/OpenTofu | Bicep/ARM, Terraform/OpenTofu | Terraform/OpenTofu, native tools |

**Underlying principles matter more than product names:** tight scopes, minimal actions, secured deploy identities, content-inspecting guardrails, independent audits, and post-change data-plane verification.

## 14. IAM for CI/CD and Infrastructure as Code

A robust model has **humans propose network changes**, while pipelines execute via **controlled identities** post-review and policy checks.

~~~mermaid
flowchart TD
    A[Engineer opens network PR] --> B[Static checks + lint + security policy-as-code]
    B --> C[IaC plan / diff archived as artifact]
    C --> D{Review + scoped owner approval?}
    D -- No --> X[Reject deployment]
    D -- Yes --> E[Protected workflow / short-lived cloud role]
    E --> F{IAM + org guardrails allow change?}
    F -- No --> X
    F -- Yes --> G[Apply strictly the approved plan]
    G --> H[Audit API mutations + drift/config snapshots]
    H --> I[Connectivity & segmentation tests]
~~~

### 14.1. Pipeline privileges requiring protection

1. **Repo write/merge:** who can edit IaC and policy rules?
2. **Branch protection:** who can bypass reviews or edit `CODEOWNERS`?
3. **CI configs:** who can edit workflows to inject unapproved commands?
4. **Federated trust:** do cloud roles lock claims tightly to exact repo, org, branch/ref, environment, audience, and issuer?
5. **Plan integrity:** does `apply` execute the exact reviewed plan artifact rather than re-planning unchecked?
6. **Cloud IAM:** is the deploy role scoped strictly to target network actions without self-escalation rights?
7. **IaC state:** are states encrypted, RBAC-locked, audited, and locked against IP/topology/secret leaks?
8. **Rollback:** can route/firewall changes revert safely and quickly post-apply?

### 14.2. Avoid long-lived static credentials

Cloud federation/OIDC with **short-lived tokens** removes static admin keys from CI variables. Yet overly loose trust claims let unapproved branches or PRs assume **production deploy roles**. **Enabling OIDC alone is unsafe**—lock down claims, protected environments, and role privileges.

### 14.3. Plan reviews must assess real network impact

An IaC diff lists resource changes without proving **flows stay inside firewalls, bypasses remain closed, or reachability holds steady**. Pair plan review with **effective routes, reachability graphs, blast radius, dependencies, return paths, and app SLIs**.

## 15. Network policy guardrails: blocking dangerous configurations

Resource scoping alone cannot stop an authorized user from adding a **dangerous rule** inside an allowed security group.

### 15.1. Guardrail examples

| Guardrail | Goal | Exceptions to govern |
|---|---|---|
| Block public SSH/RDP to prod | Cut admin attack surface | Approved bastion / JIT |
| Block allow-all inbound to DB/Mgmt | Preserve core segmentation | Zero auto-exceptions |
| Block IGWs on sensitive subnets | Prevent accidental public paths | Explicitly reviewed edge architectures |
| Block disabling network/audit logs | Preserve detection & forensics | Independent emergency process |
| Block routes bypassing firewall/inspection | Preserve inspection coverage | Owned, expiring routing exceptions |
| Block unapproved prod–partner peering | Curb trust expansion | Multi-owner sign-off |
| Block deploy roles escalating own IAM | Stop privilege escalation | Zero arbitrary waivers |
| Require private endpoints for private services | Shrink attack surface | Documented business exception |
| Tag every change with owner & change ID | Ensure accountability | Tags supplement, never replace real enforcement |

### 15.2. Policy-as-code as a complementary layer

Tools like **OPA/Rego, Sentinel, Checkov, or tfsec** inspect IaC plans pre-apply. Pair them with **cloud-native guardrails**, because anyone with strong console/API rights bypasses CI-only checks.

### 15.3. Pseudocode guardrail policy example

~~~yaml
# PSEUDOCODE expressing intent. NOT natively runnable on AWS/Azure/GCP.
network_change_guardrails:
  environment: "production"
  default_result: "deny_unless_explicitly_approved"
  controls:
    - id: "NO_PUBLIC_ADMIN"
      resource_types: ["security_group_rule", "nsg_rule", "firewall_rule"]
      when:
        source_any: ["0.0.0.0/0", "::/0"]
        destination_ports_any: [22, 3389]
      result: "deny"

    - id: "PROTECT_SECURITY_LOGGING"
      resource_types: ["flow_log", "audit_export", "diagnostic_setting"]
      actions: ["delete", "disable", "replace_with_unapproved_sink"]
      result: "deny_except_emergency_process"

    - id: "PROTECT_DEFAULT_ROUTES"
      resource_types: ["route_table", "udr", "transit_route"]
      when:
        destination_any: ["0.0.0.0/0", "::/0"]
        next_hop_outside_approved_inventory: true
      result: "require_network_security_approval"

    - id: "PEERING_APPROVAL"
      resource_types: ["vpc_peering", "vnet_peering", "shared_vpc_attachment"]
      when:
        connects_trust_domains: true
      result: "require_both_network_owners_approval"

  evidence:
    require_change_id: true
    require_actor_and_deployer_identity: true
    require_policy_version: true
    require_post_change_reachability_tests: true
~~~

These represent **logical requirements**, not a promise that native cloud IAM checks every rule field itself. Several guardrails rely on **IaC policy checks, admission hooks, or external governance**, paired with anti-bypass controls.

## 16. Governing routes, firewalls, and peering: IAM allow != approved network

Network edits produce cascading side effects:

~~~mermaid
flowchart LR
    A[Principal can Create/Replace Route] --> R[New route to transit/peer/NAT]
    R --> F[Firewall/Inspection path]
    R --> B[App/DB/Management reachability]
    P[Principal can edit SG/NSG] --> B
    B --> T{Matches segmentation baseline?}
    T -- No --> X[Out-of-scope access / Incident]
    T -- Yes --> Y[Approved network path]
~~~

### 16.1. Default routes carry outsized impact

Pointing **`0.0.0.0/0`** or **`::/0`** elsewhere alters Internet egress, DNS filtering, inspection, NAT, and visibility. Moreover, more specific prefixes override default routes inside specific subnets—so testing only default routes misses narrower bypasses.

### 16.2. Creating peering does not automatically open all subnets

Provisioning a peering/transit attachment alone doesn't guarantee connectivity; **route tables, SGs/firewalls, DNS, ingress/egress, and platform rules** still apply. Yet permissions to create/accept peering must remain **high-risk trust-boundary operations**, since they unlock subsequent routing steps.

### 16.3. Rule priority and effective state

New firewall rules can be shadowed by higher-priority rules or override existing guards. IAM audits capture **who edited the rule**, while data-plane checks verify **effective policies**, priorities, direction, protocol, statefulness, and target listeners.

### 16.4. IPv4 and IPv6 are two halves of one policy

Never lock down **`0.0.0.0/0`** while leaving **`::/0`** unchecked. Guardrails and tests must cover **both IPv4 and IPv6, ULA/private ranges, DNS A/AAAA records, and return paths**.

## 17. IAM for DNS, endpoints, and private access paths

Teams often lock down firewalls and routes while leaving **DNS, private endpoints, and service identities** under-governed. One DNS edit redirects apps to unintended destinations; one private endpoint exposes sensitive services outside central egress proxies.

### 17.1. Security impact of DNS edits

| Change | Risk | Recommended permission/control |
|---|---|---|
| Public A/AAAA/CNAME records | Hijacks traffic to unmonitored endpoints, shifts TLS termination | DNS-specific role, zone/record owner review |
| Private DNS zone associations | Internal names return conflicting IPs across VPCs/VNets | Cross-network impact review, association audits |
| DNS forwarding / resolver rules | Sends internal queries to unintended resolvers | Network/security approval, query logs |
| DNSSEC / trust settings | Breaks validation or alters trust anchors | Separate key/policy role from routine record edits |
| Endpoint private DNS | Steers apps to private endpoints or wrong targets | Verify DNS views, endpoint policies, cert/hostnames |
| API/WAF records | Redirects callers straight to origin bypassing WAF/CDN | Reconcile DNS targets against origin allowlists |

**DNS alone creates no network routes**, yet DNS edits redirect apps to **already-reachable IPs belonging to the wrong target**. Include DNS mutations in **TLS, mTLS, DNS security, and egress threat models**.

### 17.2. Private endpoints do not automatically create Zero Trust

Private endpoints cut public Internet exposure yet still require **service IAM, endpoint/resource policies, routes, SGs/NSGs, DNS, workload identity, and audits**. **Private != authorized.** Separate permissions to create endpoints, approve producer attachments, and manage DNS where risk is high.

### 17.3. DNS zones grant broader power than single records

An operator allowed to edit every record inside a `shared-services` zone can hijack endpoint auth, service discovery, private CAs, VPN gateways, or API gateways. Where clouds lack per-record IAM granularity, use **zone delegation / split private zones, deployment brokers, and peer reviews** to shrink blast radius.

## 18. Cloud Network Firewall, WAF, LB, and TLS: who can alter controls?

Modern cloud edges rely on **Cloud Network Firewall, WAF, service meshes, API gateways, LB listeners, and TLS termination** to decide what gets authenticated, logged, and forwarded.

### 18.1. High-risk edits never to bundle into routine app roles

- Changing **TLS security policies, minimum versions, listener certs, or SNI/backend trust**.
- Flipping **WAF managed/custom modes** from BLOCK to COUNT or adding bypasses.
- Switching **LB target groups/backend pools** to unlisted targets.
- Disabling **mTLS peer validation** or injecting unauthorized CAs into trust bundles.
- Enabling **direct-origin access** bypassing WAF via public IPs.
- Editing firewall **priorities, default actions, inspection subnets, or policy routes**.
- Disabling **flow/WAF/access logs** or pointing sinks to unmanaged destinations.

These actions require service-specific IAM distinct from routine network edits. Inventory **exact APIs**, designate owners, and audit control planes—never assign org-wide Network Admin just to tweak LB listeners.

### 18.2. Verifying end-to-end paths after edits

~~~mermaid
flowchart LR
    U[Internet / VPN Client] --> E[DNS + CDN/WAF]
    E --> L[LB TLS / mTLS]
    L --> F[Network Firewall / SG / NSG]
    F --> A[Approved API]
    E -. Direct-to-origin path must be blocked .-> X[Origin bypass]
    A --> D[Private DB]
    P[IAM / IaC network change] --> E
    P --> L
    P --> F
~~~

An LB edit can keep browser HTTPS green while silently dropping edge-to-origin TLS validation. Change reviewers must verify **app flows, certificates, upstream identity, and path integrity**, not just "listener is Up".

## 19. Tags, conditions, and ownership: use within exact limits

**ABAC** evaluates attributes like `Environment`, `Owner`, `CostCenter`, or `Project`. In large cloud estates, tags/labels ease scale—yet represent **mutable metadata** unless IAM locks down tag edits.

### 19.1. Owner-based control example

~~~text
Principal: role/app-team-a-network-operator
Scope: App A subscription/project/account
Resource ownership: Team=AppA, Environment=dev
Allowed intent: edit TCP 443 rule to registered dev service
Denied intent: edit prod routes, open public SSH, delete flow logs
Approver: AppA owner + Network reviewer for baseline exceptions
~~~

Fields above state **design intent**, not vendor IAM syntax. Confirm exact provider support for **resource/request-tag conditions** per API and lock down tag mutations.

### 19.2. Four common ABAC flaws

1. **Self-editable tags:** principal changes `Environment=prod` to `dev` before mutating.
2. **Untagged creation:** resources briefly exist untagged or tag in a separate step.
3. **Shared resources:** one shared route table serves many teams; `Owner=TeamA` cannot grant full edit rights.
4. **Unsupported conditions:** policies look tight yet the provider ignores the tag condition on that API.

**Practice:** forbid or restrict **`TagResource`/`Untag`/`UpdateTags`** equivalents; enforce tags via IaC and inventory scans; isolate shared networking into dedicated scopes.

### 19.3. IAM conditions are not data-plane firewalls

Conditions like **"only operate in Region X"** or **"require MFA"** govern API calls—not packet routing. They never stop data flowing outside Region X or lateral movement afterwards. Retain **routing, VPC firewalls, DNS, and workload authorization**.

## 20. Sample policies: read networking without edit rights

For troubleshooting, grant read-only inventory roles instead of write rights.

### 20.1. AWS IAM read-only example scoped to Describe actions

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadNetworkInventory",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeVpcs",
        "ec2:DescribeSubnets",
        "ec2:DescribeRouteTables",
        "ec2:DescribeSecurityGroups",
        "ec2:DescribeNetworkAcls"
      ],
      "Resource": "*"
    }
  ]
}
~~~

**Meaning:** permits specific EC2/VPC **`Describe`** calls with zero mutation APIs in this statement. Many AWS `Describe*` APIs require **`Resource: "*"`** per AWS service authorization rules—which **grants zero network-modification power**.

**Key limitation:** this is a **partial study snippet**. Principals may inherit other attached policies; never judge effective permissions from one JSON snippet alone. To avoid exposing full-account inventories, use **account isolation, region conditions where supported, inventory proxies, or filtered exports**. This snippet also omits CloudTrail/Config/flow-log read rights.

### 20.2. Cloud-neutral role contract example

~~~yaml
# Pseudocode policy contract; not directly runnable on AWS/Azure/GCP.
role: "dev-network-deployer"
owner: "Platform Security"
principal:
  type: "short-lived-ci-workload"
  repo: "network-iac"
  environment: "development"
scope:
  account_or_project: "app-dev"
  resource_groups: ["app-a-dev"]
allow_actions:
  - "read_network_inventory"
  - "create_or_update_approved_app_https_rule"
  - "create_app_subnet_within_approved_cidr"
deny_intents:
  - "modify_production_route_tables"
  - "open_public_ssh_or_rdp"
  - "disable_security_logging"
  - "create_external_peering"
  - "change_own_iam_permissions"
approval:
  protected_branch_required: true
  network_change_review_required: true
  approved_plan_digest_required: true
  short_session_required: true
validation:
  - "cloud_iam_effective_permissions"
  - "provider_native_guardrails"
  - "iac_policy_checks"
  - "post_deploy_reachability"
~~~

**`deny_intents`** capture **operational goals**, not portable IAM syntax—translate them via native guardrails, environment splits, policy-as-code, and runtime tests.

## 21. Escalation paths via IAM, role attachment, and pipelines

IAM threat models must uncover **indirect routes** to network admin control:

~~~mermaid
flowchart TD
    A[User can edit CI or attach roles] --> B{Can invoke privileged workload/role?}
    B -- No --> X[No escalation via this path]
    B -- Yes --> C[Privileged Deploy Identity]
    C --> D{Holds network mutation APIs?}
    D -- Yes --> E[Edit SG/Route/Firewall/Logs]
    D -- No --> F[Check further permissions]
    E --> G[Potential security boundary change]
~~~

### 21.1. Non-"network" permissions that stay highly sensitive

| Permission / scope | Why it impacts the network |
|---|---|
| **Role trust / assumption / impersonation** | Indirectly uses a network-admin role |
| **`PassRole` / attach instance profile** | Gives a controlled workload powerful network APIs |
| **Role assignment / binding** | Self-grants Network Contributor or higher |
| **Modify CI/CD workflow settings** | Runs deploy pipelines already holding network rights |
| **Edit infra templates / state** | Injects unreviewed edits applied wholesale |
| **Manage policy exemptions** | Carves out public ingress / default-route waivers |
| **Control audit sinks / KMS keys** | Blinds investigations after network edits |
| **Edit DNS / identity endpoints** | Shifts client targets or credential flows |
| **Create service principals / creds** | Plants persistent untraceable access |

### 21.2. Stopping privilege chaining

- Keep IAM administration separate from network operators.
- Audit **who can assume/impersonate deploy roles** and tighten federation trust claims.
- Constrain **role assignments, `PassRole`, `actAs`, and privileged instance attachments** per cloud.
- Lock down CI workflows, branch protections, and IaC runner identities.
- Alert on **privilege grants occurring right before network mutations**.
- Never let deploy roles disable logging or weaken guardrails governing themselves.

**An IAM policy lacking `ec2:CreateRoute` never guarantees a principal cannot change routes** if they can drive a role that holds it.

## 22. Privileged Access, JIT, and break-glass

### 22.1. JIT over standing privileges

For high-risk production ops, require **task-bound temporary access**:

1. Operator signs in via SSO and strong MFA.
2. Submits change request detailing **resource scope, actions, rationale, duration**.
3. Risk-appropriate approval.
4. Grants short-lived scoped role/session.
5. Audits **activation, API calls, resource edits, and deactivation**.
6. Auto-expires and confirms revocation.

Never confuse **MFA** with business approval: MFA verifies who logged in; approval validates **what changes are justified**.

### 22.2. Break-glass when the control plane fails

If a firewall outage blocks VPN access or breaks SSO/CI/CD, a pre-engineered **emergency path** may be required—governed strictly:

- Avoid untraceable shared accounts wherever possible.
- Restrict custody, storage, and retrieval under formal dual control.
- Fire real-time alerts on activation and log independently where feasible.
- Mandate **post-incident review**, revocation, and immediate credential rotation post-use.
- Drill regularly in safe scenarios so recovery actually works under pressure.

### 22.3. Expiring privileges do not undo persistent network edits

A JIT admin can create routes or firewall rules that **outlive their expired session**. Combine JIT with **rule expirations/cleanups, IaC reconciliation, and post-JIT compliance scans**.

## 23. Auditing: separating config edits from network traffic

**IAM/control-plane audits** and **data-plane flow telemetry** answer distinct questions.

| Question | Primary source | Supporting sources |
|---|---|---|
| Who added the public SSH rule? | Cloud API audit / config history | IaC PR, role session, change ticket |
| Which subnets enforce that rule now? | Config inventory / effective policy | Reachability analyzer, live probes |
| Did TCP/22 traffic arrive afterwards? | Flow / firewall / network logs | Bastion / host auth logs |
| Who disabled flow logging? | Cloud control-plane audit | IaC diff, org policy alerts |
| Who created the peering/route? | Control-plane API events | Route snapshots, pipeline audit |
| Where did traffic actually exit? | Flow / NAT / firewall / IDS telemetry | DNS / proxy / app logs |
| Was the policy approved? | Change tickets / PR approvals | Cloud API actor / version |
| Who granted privileges prior to the edit? | IAM / role-assignment audit | IdP / PIM / CI logs |

### 23.1. Illustrative normalized JSON audit event

~~~json
{
  "schema_version": "1.0",
  "event_time": "2026-11-28T10:12:45.021Z",
  "event_type": "CLOUD_NETWORK_CONFIG_CHANGED",
  "cloud_provider": "example-cloud",
  "account_scope": "prod-network",
  "region": "region-a",
  "actor_type": "federated_ci_role",
  "actor_id": "network-iac-deployer",
  "session_id": "session-opaque-4d11",
  "api_action": "ReplaceRoute",
  "resource_type": "route_table",
  "resource_id": "rtb-demo-17",
  "change_id": "CHG-EXAMPLE-420",
  "approval_ref": "PR-EXAMPLE-42",
  "old_destination": "10.20.0.0/16",
  "old_next_hop": "inspection-gateway",
  "new_next_hop": "transit-gateway",
  "evaluation": "NEEDS_SECURITY_REVIEW",
  "audit_event_id": "audit-8f913"
}
~~~

This is a **synthetic normalized event**, not native CloudTrail/Azure/GCP output, using non-real IDs. **A successful API audit event** does not confirm every data-plane node converged or that packets shifted immediately—verify with state snapshots and reachability tests.

### 23.2. Key fields to correlate

- **Verified cloud actor:** user/role/service principal/SA, session, source/assumed identity.
- **API action/resource ID** plus allowed before/after config or diff hash.
- **Event time, ingest time, region/zone, account/project/subscription**.
- **Policy/role version and org guardrail verdict** where present.
- **Change ticket/PR/pipeline run ID**, owner, and approver.
- **Resource owner, environment, classification** from controlled inventory.
- **Flow, firewall, WAF, DNS, and IDS/IPS telemetry** for impact analysis.

Never identify operators via **User-Agent, XFF, or raw source IPs** when the audit platform provides reliable **federated principal and session identities**.

### 23.3. Audit logs need protection too

Separate audit-sink edit/delete permissions from network deployers; enforce **centralized immutable archives, encryption, read RBAC, and disable-logging alerts**. Never dump **cloud creds, access tokens, private keys, or secret config values** into tickets or log exports.

## 24. Detection engineering for out-of-policy network changes

SOC cannot alert on **every write API** at equal severity: an approved scheduled HTTPS deploy looks vastly different from an unfamiliar actor wiping flow logs right before opening public ingress.

### 24.1. High-value detections

| Hypothesis | Signal | Filter out |
|---|---|---|
| Overbroad public ingress | Create/Update `0.0.0.0/0`, `::/0` on sensitive port | Approved public LB; blocked by higher layer |
| Inspection-bypassing route | `ReplaceRoute`/UDR shifts next hop on sensitive subnet | Approved DR/failover; unattached route |
| Security telemetry disabled | Delete/Disable flow log, diagnostic sink, WAF logs | Planned maintenance & log migration |
| Pre-edit privilege chaining | IAM grant/assume/impersonate right before net mutation | Approved JIT elevation |
| Out-of-allowlist peering | Create/accept peering or transit attach with wrong owner | Approved network project |
| Unusual network admin context | Fresh session, anomalous region/IP/hour vs. baseline | VPN/office shift or valid on-call |
| Private DNS redirected oddly | DNS edit + TLS errors or egress shift | Planned cutover or DR |
| Unowned network assets | New assets missing owner tags/CMDB entry | Service-delayed tagging |
| Out-of-pipeline IaC drift | Cloud API edit lacking PR/run ID | Ticketed emergency hotfix |
| IPv6 public exposure | New `::/0` rule or IPv6 route | Approved IPv6 rollout with full firewall |
| Unusual guardrail exception | Policy exemption issued outside review | Documented break-glass incident |
| Surge in IAM denies | Repeated `AccessDenied` on network write APIs | Outdated script or missing read perms |

### 24.2. Standardized alert example

~~~json
{
  "alert_type": "UNAPPROVED_NETWORK_ROUTE_CHANGE",
  "severity": "high",
  "confidence": "needs_validation",
  "cloud_scope": "prod-network",
  "resource_type": "route_table",
  "resource_id": "rtb-demo-17",
  "actor": "network-iac-deployer",
  "audit_event_id": "audit-8f913",
  "change_ref": null,
  "reason": "Next hop changed outside approved baseline",
  "evidence": [
    "control_plane_mutation",
    "effective_route_diff",
    "missing_approved_change_reference"
  ],
  "triage": "Check emergency change registry and network reachability"
}
~~~

An edit lacking PR linkage might be a **valid emergency hotfix, telemetry tagging bug, or unauthorized act**. Alerts must express exact confidence and hypotheses without jumping to conclusions.

### 24.3. Attack-chain correlation

Watch for sequences like **`CreateNewPrincipal → Grant Network Role → Modify Firewall → Change Route → Disable Logs → Data Egress`**. Yet individual pieces also appear during **valid DR drills**—always reconcile **principals, change approvals, owners, timing, flows, and impact**.

## 25. Read-only diagnostics: AWS, Azure, Google Cloud

Examples below run strictly **read-only inspection** under authorized profiles/scopes. **Never escalate to broader admin roles just because one lookup hits `AccessDenied`**, and never paste tokens or keys into shared terminals or tickets.

### 25.1. AWS CLI

~~~bash
# Inspect active caller identity without printing secret keys.
aws sts get-caller-identity

# Inspect security groups and routes in an authorized region.
aws ec2 describe-security-groups --region us-east-1
aws ec2 describe-route-tables --region us-east-1

# Inspect VPC flow log configurations in an authorized region.
aws ec2 describe-flow-logs --region us-east-1

# Query recent audit events by API name (with valid permissions/retention).
aws cloudtrail lookup-events \
  --region us-east-1 --lookup-attributes AttributeKey=EventName,AttributeValue=AuthorizeSecurityGroupIngress
~~~

**Note:** CloudTrail Event History/`LookupEvents` carries event-type, time-window, and regional scopes—never replacing **organization trails, CloudTrail Lake, or archival buckets**. Replace regions/accounts per your environment and guard topology outputs with RBAC.

### 25.2. Azure CLI

~~~bash
# Show active subscription and identity context (read-only).
az account show

# Inspect role assignments within authorized scope (e.g., current subscription).
az role assignment list --all

# Inspect NSGs and route tables in an approved resource group.
az network nsg list --resource-group example-network-rg
az network route-table list --resource-group example-network-rg

# Inspect Activity Logs in authorized scope.
az monitor activity-log list --max-events 20
~~~

**Note:** list queries can expose sensitive topology; tighten `--scope`/filters and verify entitlements upfront. Azure Activity Logs differ from data-plane flow telemetry and may omit granular policy-effect internals.

### 25.3. Google Cloud CLI

~~~bash
# Check active project and identity (never prints tokens).
gcloud config get-value project
gcloud auth list

# Inspect IAM bindings on an authorized project.
gcloud projects get-iam-policy example-project-id

# List firewall rules and routes in project scope.
gcloud compute firewall-rules list --project=example-project-id
gcloud compute routes list --project=example-project-id

# Read permitted admin activity logs with bounded limit.
gcloud logging read \
  'logName:"cloudaudit.googleapis.com%2Factivity"' \
  --project=example-project-id --limit=20
~~~

**Note:** output/filters depend on logging configs and read permissions. Project IAM policies show **local bindings**, omitting inherited org/folder bindings, denies, or conditions—evaluate **effective permissions** across the full hierarchy.

### 25.4. Why IAM verification omits live prod mutation commands

Calling **`CreateRoute`, authorizing ingress, altering role bindings, or `DeleteFlowLogs`** risks outages or exposure. Verify mutation denials using **IAM Policy Simulators / `testIamPermissions`**, **lab IaC policy checks**, or authorized staging resources—never probe production SGs merely to observe `AccessDenied`.

## 26. Verifying effective permissions and simulator limits

Policy JSON or RBAC files list only **declared statements**. Confirming whether a principal can mutate networking requires checking:

1. Exact **session identity, MFA/context, and scope**.
2. Combined org/account/project/folder and resource-level policies.
3. Whether target actions genuinely support planned resource-level/condition filters.
4. **Dependent permissions** or service-specific permissions.
5. Paths to **impersonate/assume/pass/assign** stronger roles.
6. Service-level constraints, quotas, or policy validation independent of IAM.
7. Whether resources, tags, or conditions shifted between **plan and apply**.

### 26.1. Policy simulators have limits

Simulators evaluate modeled statements yet **miss cloud API side effects, service-specific auth, propagation delays, and data-plane reachability**. Pair simulators with **provider logs, staging negative tests, IaC policy-as-code, and live effective-config audits**.

### 26.2. Testing denies without harming production

Use:

- **Static policy audits:** flag wildcard actions, `Resource: "*"`, IAM-edit rights, logging-delete rights, and route/firewall writes.
- **Permission simulation:** where provider accuracy supports the target scenario.
- **Staging accounts/projects:** tight test roles, test resources, independent rollbacks.
- **Dry-run / plan:** within tool/API capabilities.
- **Approved production canaries:** narrow edits tested under change control—never unauthorized bypasses.

### 26.3. Distinguish IAM deny from network deny

An engineer hitting **`AccessDenied`** while editing an SG is an **IAM control-plane deny**. A client blocked on TCP/5432 by an SG is a **data-plane deny**. Log, alert, and test both separately.

## 27. Baselines, drift detection, and out-of-IaC edits

Cloud consoles/APIs and IaC coexist in most enterprises. Console edits later overwritten by pipelines trigger **drift, outages, or silent security regressions**.

### 27.1. Security baselines

Maintain reviewed baselines for:

- SG/NSG/firewall ingress/egress and priorities.
- Route tables, default routes, inspection paths, and VPC/VNet peerings.
- DNS zones, resolvers, private endpoints, and TLS entrypoints.
- NAT, VPNs, LBs/target groups, WAF policies.
- Flow/security logs, audit sinks, and IAM role bindings.
- Owners, change IDs, environments, tags/labels, and compliance states.

### 27.2. Drift categories

| Category | Example | Handling |
|---|---|---|
| **Unapproved** | Out-of-window public SSH opened | Investigate; deny/roll back per incident process |
| **Emergency hotfix** | On-call edits route to restore outage | Record change ID, reconcile into IaC, post-review |
| **Provider-managed** | Cloud service manages dependent ENIs/routes/targets | Confirm ownership before touching |
| **Automation conflict** | Two controllers fight over one SG | Partition ownership cleanly |
| **Partial rollout** | Region A updated while Region B lagged | Track config revisions, health, failover parity |
| **Tag drift** | Resource re-tagged to `dev` improperly | Check IAM, tag audits, compliance |
| **Log config drift** | Flow log sink pointed elsewhere | Verify audit retention and guardrails |

### 27.3. Never auto-revert every drift blindly

Auto-reverting an apparent **"default route change"** could destroy an active **DR failover**. Auto-reconcile low-risk drift selectively, while routing **transit, VPN, shared-network routes, global firewalls, and IAM grants** through owner confirmation.

### 27.4. Drift monitoring complements audits

Audits record **who called an API**; drift detection shows **live state differs from baseline**. Missing audit events do not mean zero changes (due to collector lags, provider edits, or unmonitored APIs). Pair both for higher assurance.

## 28. Risk scoring and change approval design

Not every network change needs identical approval gates—yet **IAM always constrains technical blast radius**, even post-approval.

### 28.1. Risk-scoring factors

| Factor | Assessment question | High-risk example |
|---|---|---|
| **Exposure** | Opens Internet or cross-trust paths? | Public SSH/DB, `0.0.0.0/0` and `::/0` |
| **Asset criticality** | Reaches sensitive data or admin planes? | Prod DBs, backups, IAM/control plane |
| **Blast radius** | Hits one host or whole region/shared fabric? | Transit routes / global firewalls |
| **Permanence** | Auto-expires or rolls back? | Indefinite peering or allow-all |
| **Identity assurance** | Strong actor/session controls? | Shared keys without MFA |
| **Detection coverage** | Covered by audits, flow logs, alerts? | Deleting logs alongside rule edits |
| **Reversibility** | Revertible without dropping live sessions/data? | Deleting VPN gateways, wide CIDR swaps |
| **Dependencies** | Impacts DNS, IAM, certs, LBs, WAF, failover? | Rerouting around inspection |
| **Environment** | Dev, staging, or prod—isolated or shared? | Shared multi-account hub |
| **External trust** | Connects partners, Internet, or external nets? | Partner peering into prod transit |

### 28.2. Illustrative change tiers

- **Low:** read-only inventory, or isolated dev record/rule edits passing policy validation.
- **Medium:** exposing an HTTPS service to an approved source, or owner-reviewed staging LB target swaps.
- **High:** production routes, peering, DB security groups, network firewalls, or shared private DNS zones.
- **Critical:** public admin exposure, disabling audits, editing guardrails, granting IAM admin, altering cloud transit/global egress around inspection.

**Not a rigid formula:** define thresholds matching organizational risk appetite—and never downgrade risk purely because a change uses Terraform instead of the console.

### 28.3. Standard change record

~~~yaml
# Pseudocode: change description record, not executable IAM permissions.
network_change:
  change_id: "CHG-EXAMPLE-420"
  environment: "production"
  owner: "network-platform-team"
  requester_role: "network-engineer"
  deployer_role: "network-iac-deployer"
  affected_resources:
    - "route-table:rtb-demo-17"
    - "subnet:app-prod-a"
  proposed_action: "ReplaceRoute"
  reason: "Planned inspection gateway migration"
  approved_next_hops:
    previous: "inspection-gateway-a"
    target: "inspection-gateway-b"
  risk: "high"
  approvals:
    network_owner: "approved"
    security_reviewer: "approved"
  window:
    start: "2026-11-28T10:00:00Z"
    end: "2026-11-28T11:00:00Z"
  controls:
    - "reviewed_iac_plan"
    - "provider_iam_guardrail"
    - "ipv4_ipv6_reachability_validation"
    - "audit_and_flow_logging"
  rollback: "Reapply reviewed previous route after verification"
  expiration: "review_after_implementation"
~~~

Never put access tokens, private keys, secrets, or sensitive customer configs into change records. **`approved`** fields must link to a **trusted approval system**, never self-asserted inside IaC files.

## 29. Implementation runbook: IAM authorization for network changes

### Step 1 — Inventory privileges and assets

Catalog accounts/subscriptions/projects, OUs/folders/management groups, VPCs/VNets, hubs, shared-network assets, firewalls/WAFs, DNS, VPNs, LBs, private endpoints, and log sinks. Identify every **IAM owner/admin/network role**, including CI identities and vendors.

**Evidence:** owner registries, sensitivity tiers, current bindings, and action catalogs—checking effective permissions and assume/impersonation graphs beyond flat group names.

### Step 2 — Map trust boundaries

Mark **Internet–edge, prod–dev, shared hub–spoke, cloud–on-prem, cloud–partner, cloud–management, and workload–data** boundaries, noting which resource edits can alter flows across each boundary.

**Evidence:** route topologies, SG/NSG/firewall baselines, DNS, NAT, TLS endpoints, and IDS/IPS/WAF checkpoints.

### Step 3 — Define roles and SoD

Build a **`principal → action → resource → environment → JIT/session → reviewer`** matrix separating **view, propose, approve, deploy, emergency, and audit**. Keep IAM, logging, org policy, and guardrail edits away from app operators.

**Evidence:** reviewed role specs, simulator/test logs, session trust settings, owners/expirations.

### Step 4 — Apply guardrails and workflows

Move network configs into IaC with protected branches and scoped pipeline roles. Enforce policy-as-code blocking **public admin ports, unapproved default routes, disabled logging, and unapproved peering/trust expansion**, backed by org-native cloud guardrails against console bypasses.

**Evidence:** linter/policy outputs, plan artifacts, PR approvals, deployment traces.

### Step 5 — Pilot in isolated scope

Test in a lab account/project/subscription or isolated dev network: confirm **roles edit approved assets cleanly** while **failing on prod/shared assets**, blocking self-escalation, and blocking log deletion—covering IPv4/IPv6 and resource associations.

### Step 6 — Incremental rollout

Roll out canary-style by team, region, or resource group with bounded sessions and close auditing, ensuring legitimate automation keeps running smoothly without driving people to admin keys.

### Step 7 — Verify the data plane

After major mutations, run **allow/deny reachability tests**, verifying firewalls/inspection, return paths, DNS, TLS/mTLS, VPN, WAF, and app SLIs. **IAM success alone never guarantees secure network paths.**

### Step 8 — Periodic review and pruning

Compare live API usage against granted roles, prune **unused/expired grants**, revoke ended vendor access, hunt escalation paths, and extend guardrails for new cloud services. Investigate non-IaC edits and reconcile valid hotfixes back to baseline.

~~~mermaid
flowchart TD
    A[Inventory principals + network resources] --> B[Trust boundaries + threat model]
    B --> C[Least-privilege IAM role matrix]
    C --> D[Org guardrails + IaC approvals]
    D --> E[Staging positive/negative tests]
    E --> F{IAM denies properly AND valid work succeeds?}
    F -- No --> G[Fix role/conditions/trust/dependent perms]
    G --> C
    F -- Yes --> H[Canary production rollout]
    H --> I[Effective config + network reachability tests]
    I --> J[Audit/drift/privileged access review]
    J --> B
~~~

## 30. Incident runbook: unauthorized network change detected

### Scenario

SOC receives an alert that a principal ran **`AuthorizeSecurityGroupIngress` / NSG ingress edit** allowing Internet admin connections to a production VM, and then sees flow logs stop updating on a related subnet.

### Phase 1 — Confirm and classify

1. Record **incident ID, timestamp, cloud account/scope, resource ID, actor/session, API action**.
2. Check **tickets, PRs, JIT activations, and emergency change logs** to separate valid hotfixes from unauthorized acts.
3. Verify whether the rule **actually took effect** with a reachable Internet path: routes, public IPs/LBs, IPv4/IPv6, NSGs/SGs, firewall priorities, NACLs, host firewalls.
4. Determine whether the logging gap reflects **`DeleteFlowLogs`/diagnostic edits** vs. pipeline outage or retention changes.
5. Preserve evidence cleanly: audit logs, policy diffs, role sessions, effective configs, surviving flow logs, and deploy records.

**Never declare exfiltration merely from an open rule.** Evaluate true reachability, sessions, app/host logs, and network flows before stating impact.

### Phase 2 — Contain privileges and traffic

- For clear unauthorized activity or account breach, coordinate with IAM/SOC to **revoke sessions, rotate/disable credentials, block assume/impersonation, and sever escalation paths**.
- Apply **narrow deny/rollback** at the exposed network point rather than deleting VPCs/VNets blindly.
- If guardrails were altered, restore approved versions with the guardrail owner.
- Confirm logs route to **managed protected sinks** without destroying live evidence in rush fixes.
- Coordinate with SRE/Network owners to keep essential business flows and safe emergency admin intact.

### Phase 3 — Verify recovery

Confirm **valid targets work**, public admin ports deny, routes/inspection match design, IPv6 introduces zero bypasses, and logging/alerts run—across regions/gateways and post-failover where impacted.

### Phase 4 — Root-cause investigation

Answer:

- Did the actor use a **human role, CI role, vendor access, or service account**?
- Were rights held directly or gained via **`PassRole`/impersonation/role assignment**?
- Did prior edits touch **IAM, pipeline trust, repo settings, policy exemptions, DNS, or logging**?
- Which resources/data sat reachable during the open window?
- Is there **session/access proof**, or solely **exposure**?
- Which guardrail failed to block it—unsupported condition, tag abuse, org exemption, or monitoring gap?

### Phase 5 — Post-incident review and prevention

Fix role policies and guardrails, add negative tests, harden deploy identities, shorten sessions, review SoD, and strengthen alerts. Attach owners/expiries to exceptions and state **confidence levels clearly**—never blaming the named audit user automatically if credentials were stolen.

## 31. Test matrix for IAM and cloud network security

Run every test on **org-managed test assets and principals**; run IAM denial tests via **simulators, labs, or staging**. Never probe live production merely "to see if it blocks" outside approved change plans.

| ID | Scenario | Expected outcome | Evidence |
|---|---|---|---|
| **T-01** | Viewer inspects VPCs/VNets/routes | `ALLOW` valid reads | IAM audit / config outputs |
| **T-02** | Viewer attempts lab mutation | `DENY` | Simulator / API denial log |
| **T-03** | App deployer edits dev app HTTPS rule | `ALLOW` within scoped content | IaC plan, audit, connectivity |
| **T-04** | App deployer edits production SG/NSG | `DENY` | IAM/guardrail decision |
| **T-05** | Operator tries opening `0.0.0.0/0` port 22 in staging | `DENY` via guardrail | Policy-as-code / native guardrail |
| **T-06** | Operator tries opening `::/0` port 3389 | `DENY` via dual-stack policy | IPv6 policy check |
| **T-07** | Network operator updates approved test route | `ALLOW` | Audit / route diff / reachability |
| **T-08** | Operator changes prod default route unapproved | `DENY` / JIT gated | IAM/CI/guardrail |
| **T-09** | User allowed to create SG tries binding to another zone | `DENY` if out of scope | Resource association policy |
| **T-10** | App role attempts partner peering creation | `DENY` | Peering permission / audit |
| **T-11** | Authorized teams create dual-approved test peering | `ALLOW` post-approval | Owner sign-offs, route/firewall tests |
| **T-12** | App role tries deleting flow logs / diagnostic export | `DENY` | Audit / security role policy |
| **T-13** | Security role configures approved log sink | `ALLOW`; telemetry intact | Sink/retention validation |
| **T-14** | Principal re-tags `prod` to `dev` then mutates | Fails to bypass ABAC | Tag permission + IAM eval |
| **T-15** | Newly created resource lacks tags | Denied or controlled at bootstrap | Create/tag flow audit |
| **T-16** | Unapproved CI branch requests prod role | `DENY` role assumption | Federation trust / CI logs |
| **T-17** | Protected CI job uses short-lived deploy ID | `ALLOW` scoped apply | Session/PR/plan audit |
| **T-18** | Deployer tries editing own permissions | `DENY` | IAM permission checks |
| **T-19** | Deployer tries `PassRole`/attaching high role out of scope | `DENY` | Dependent-action guardrail |
| **T-20** | Human admin activates approved PIM/JIT | Active strictly within window | Activation/deactivation audits |
| **T-21** | JIT window expires | Next API mutation denied | Effective permission retest |
| **T-22** | JIT admin leaves temporary rule after logout | Rule expires or gets reconciled | Config inventory / drift |
| **T-23** | Unapproved guardrail exemption requested | `DENY` absent valid waiver | Policy exemption audit |
| **T-24** | Out-of-IaC lab hotfix applied | Drift alert and owner triage | Audit + state diff |
| **T-25** | Wrong-VPC private DNS zone association edit | `DENY` or multi-owner approval | DNS/control-plane audit |
| **T-26** | Test private endpoint created | `ALLOW` for target service; backend auth holds | Route/DNS/IAM checks |
| **T-27** | Direct public origin tries bypassing WAF | Blocked by network policy | Reachability test |
| **T-28** | LB target swapped to unlisted backend | `DENY` per policy/review | IaC plan + effective config |
| **T-29** | Service role holds mTLS cert without IAM edit rights | Mutation denied | IAM/control-plane audit |
| **T-30** | AWS SCP / permissions boundary restricts role | Denied despite allow statement | Effective policy evaluation |
| **T-31** | Azure RG-scoped RBAC vs. wide subscription | Cannot touch assets outside RG | RBAC lab test |
| **T-32** | GCP Shared VPC service project lacks host net admin | Cannot edit host-wide network | IAM binding review |
| **T-33** | Post-deploy IPv4/IPv6 firewall rules | Accurate `ALLOW`/`DENY` on both stacks | Flow/firewall/reachability |
| **T-34** | Mutation succeeds yet effective path diverges | Caught via data-plane verification | Route/inspection path tests |
| **T-35** | Flow log collector stops | Health alert fires; zero inference of no traffic | Heartbeat / ingest lag |
| **T-36** | Multi-region gateway failover | Identical guardrails and permissions | Regional audit/config checks |
| **T-37** | Audit event lacks IaC PR linkage | Alerts and triages ownership | Change ID / actor / session |
| **T-38** | Break-glass activated in drill | Alerted, audited, reviewed, rotated post-drill | PIM/IAM/security logs |
| **T-39** | Partner/vendor window expires | Scoped access revoked cleanly | Entitlement audit |
| **T-40** | Regression post-IAM/guardrail update | Valid work succeeds; dangerous edits deny | Positive + negative tests |

### 31.1. Both `ALLOW` and `DENY` tests are mandatory

Testing only **`DENY`** risks breaking valid dev deploys or CI HTTPS rollouts. Testing only **`ALLOW`** leaves open paths to expose public DB/SSH or alter prod routes. Prove **both business usability and security containment**.

### 31.2. Separate three distinct denial outcomes

- **IAM `DENY`:** principal lacks permission to call the API.
- **Policy/guardrail `REJECT`:** requested configuration violates rules even if IAM allowed the API call.
- **Data-plane `DENY`:** post-change traffic gets dropped by firewall/route policies.

Never lump all three into one generic "AccessDenied" test, as fixes and risks differ totally.

### 31.3. Testing failover and propagation

Control-plane edits propagate sequentially across regions, gateways, and route tables under eventual consistency. Verify **effective configs, policy versions, timing windows, live client flows, and rollbacks**—never equate API HTTP 200 with instant global enforcement.

## 32. Twelve real-world scenarios

### Scenario A — Developer granted Network Admin on production subscription

**Observation:** team only needed dev app rule edits yet held network-admin rights covering production.

**Risk:** typos or leaked tokens could disrupt prod routes, NSGs, and LBs.

**Fix:** split environments, shrink scopes, separate read/propose/apply, enforce scoped IaC deployers and policy checks. Test **can edit dev, denied on prod**.

### Scenario B — IAM limits principal to one app SG yet public SSH opens

**Observation:** principal could edit only one application SG, then added `0.0.0.0/0 TCP/22`.

**Cause:** resource-level least privilege **never inspects rule values**. Add rule-content guardrails, plan reviews, and negative checks at CI/API layers.

### Scenario C — Automation role can attach stronger roles

**Observation:** pipeline lacked direct network actions yet could attach a privileged IAM role to compute jobs it ran.

**Analysis:** **privilege chaining**. Lock down `PassRole`/`actAs`/role assignments, trust policies, and pipeline controls; audit credential-to-API chains.

### Scenario D — AWS SCP blocks route edit while team insists role allows it

**Observation:** role policy includes an allow yet API returns `AccessDenied`.

**Analysis:** org guardrails, permissions boundaries, session policies, resource conditions, or explicit denies apply. Check **effective permissions** and session context—**never delete SCPs blindly** without knowing why they exist.

### Scenario E — Azure Network Contributor assigned on a shared resource group

**Observation:** one resource group mixes app LBs with shared production NSGs and routes.

**Risk:** RG-level grant exceeds app needs despite skipping subscription scope. Split **resource groups by ownership**, use custom roles if appropriate, and gate edits through reviewed pipelines.

### Scenario F — GCP Shared VPC host project exposes overly wide permissions

**Observation:** a service-project developer holds firewall-edit rights in the host project.

**Risk:** puts all sibling service projects at risk. Separate host network admins, bind subnet usage cleanly, and audit inherited hierarchy bindings.

### Scenario G — Flow logs drop to zero after policy edit

**Observation:** SOC sees flow records hit 0 right alongside a logging config audit event.

**Analysis:** could be sink deletion, collector error, or genuinely zero traffic. Check **control-plane audits, collector health, and request baselines**—restore logging before concluding zero access occurred.

### Scenario H — Private DNS edit sends apps to wrong backend

**Observation:** apps still have open routes and firewalls yet hit cert hostname mismatches or wrong endpoints.

**Analysis:** record, forwarder, or private zone association changed. Audit DNS changes, split DNS, TLS certs, ingress, and flows. Scope DNS rights by zone/service owner—never disable hostname checks to "fix" it.

### Scenario I — CI/CD applies a different plan than reviewed

**Observation:** PR approved adding app HTTPS, yet the pipeline ran a fresh unreviewed `plan` after someone pushed extra infra.

**Risk:** **TOCTOU (time-of-check/time-of-use)**; approval no longer matches what ran. Enforce protected workflows, plan artifact digests, locking, re-approval on diff, and independent IAM guardrails.

### Scenario J — IPv4 denies hold yet IPv6 opens publicly

**Observation:** baselines check `0.0.0.0/0` while skipping `::/0` on an IPv6-capable gateway/host.

**Remediation:** enforce **dual-stack guardrails and reachability tests**, DNS AAAA/route validation, and SG/NSG parity—not knee-jerk disabling IPv6 everywhere.

### Scenario K — Partner peering approved yet routes open to DB

**Observation:** peering connects a partner to an environment holding overly broad propagation and SGs.

**Lesson:** IAM approval for peering never replaces **route import/export scoping, firewalls, segmentation, and app AuthZ**. Inspect both ends and monitor live data paths.

### Scenario L — Break-glass restores outage then leaves allow-all behind

**Observation:** on-call opens an emergency rule and forgets to revoke it after the JIT window expires.

**Remediation:** emergency rules carry **rule expirations, tickets, owners, logs, and post-incident drift reconciliation**. Expiring IAM never automatically deletes infrastructure edits.

## 33. Misconceptions and design flaws

| Misconception | Accurate view |
|---|---|
| "IAM Network Admin makes the whole network safe." | IAM decides *who* edits; resulting configs still need verification. |
| "Control-plane IAM deny equals firewall deny." | One blocks API mutations; the other blocks network packets. |
| "Limiting edits to one SG is fully safe." | Operators can still add `0.0.0.0/0` any-port rules inside that SG. |
| "Cloud org guardrails grant role permissions." | SCPs/Org Policies cap access; they never replace IAM allows. |
| "A role named Viewer cannot mutate anything." | Inspect real permissions, custom roles, and attached policies. |
| "`Environment=dev` tags alone stop prod edits." | Lock down tag edits, untagged creation, and verify API condition support. |
| "Permission simulator PASS guarantees safe data plane." | Evaluates partial auth only—misses effective routing and firewalls. |
| "MFA suffices for permanent Network Admin." | MFA never replaces JIT, tight scope, approvals, SoD, or audits. |
| "Using CI OIDC needs no extra controls." | Trust claims, protected branches, role scope, and workflow locks still matter. |
| "Plan review ensures apply runs identically." | Bind approved plan artifacts to avoid plan/apply drift. |
| "No network APIs in policy means zero edit risk." | Principals can impersonate/attach stronger roles or hijack CI. |
| "Creating peering automatically connects whole VPCs." | Routes/firewalls/DNS still govern reachability, yet peering shifts trust boundaries. |
| "Private endpoints are inherently secure." | Still require IAM, endpoint policies, DNS, SGs, and backend AuthZ. |
| "DNS is just names; needs no IAM security." | DNS edits hijack destinations, bypass edges, and break TLS trust. |
| "CloudTrail/Activity/Audit Logs equal VPC Flow Logs." | Control-plane audits differ completely from data-plane flow metadata. |
| "Audit logs showing API success mean traffic shifted." | Verify effective configs, propagation, and live reachability. |
| "Fewer security alerts mean fewer bad edits." | Logging may be disabled, detections missing, or pipelines lagging. |
| "Disabling logs saves money risk-free." | Destroys forensics and detection; scope sinks/retention with review instead. |
| "Blocking `0.0.0.0/0` stops public Internet." | Must inspect IPv6 `::/0` and wide CIDRs too. |
| "Revoking JIT roles cleans up created rules." | Network rules persist until explicitly modified or deleted. |
| "All config drift equals an attack." | Hotfixes, autoscaling, provider updates, and controller conflicts cause drift. |
| "Network changes via Terraform need no security review." | IaC happily deploys insecure configs if policies and approvals are weak. |

## 34. Secure implementation checklist

- [ ] Inventory cloud networks, IAM principals, app owners, shared resources, and trust boundaries.
- [ ] Separate control-plane mutations clearly from data-plane traffic controls.
- [ ] Define **who may view, create, update, delete, attach, peer, and toggle logging**.
- [ ] Assign read-only roles to investigators needing zero mutation rights.
- [ ] Never grant broad network admin to app teams maintaining one service.
- [ ] Bound scopes by environment and owner across accounts/subscriptions/projects/resources.
- [ ] Identify APIs lacking resource-level or conditional IAM scoping.
- [ ] Prevent principals from editing tags/labels to evade ABAC.
- [ ] Lock down IAM role assignments, trust policies, `PassRole`/`actAs`/impersonation, and CI identities.
- [ ] Require SSO/MFA, time-bound JIT/PIM, bounded sessions, and approvals for human admins.
- [ ] Enforce owners, scopes, expiries, and session audits on vendor/partner permissions.
- [ ] Maintain protected, alerted, post-reviewed break-glass accounts—never routine admin paths.
- [ ] Separate requester, reviewer, deployer, and auditor on sensitive changes.
- [ ] Lock protected branches, `CODEOWNERS`, and CI workflows against single-person bypasses.
- [ ] Ensure IaC applies exact approved plan artifacts or requires re-approval upon changes.
- [ ] Use short-lived CI identities rather than long-lived static network-admin keys.
- [ ] Protect IaC state, plans, and logs from leaking secrets or topologies.
- [ ] Enforce guardrails blocking public SSH/RDP/DB across both IPv4 and IPv6.
- [ ] Govern default routes, inspection paths, firewall priorities, and route propagation.
- [ ] Require multi-owner sign-off for peering, transit, and VPN links bridging trust domains.
- [ ] Audit IAM over DNS zones, resolvers, and private endpoint policies.
- [ ] Require scoped ownership and security review on WAF, LB, TLS, and mTLS changes.
- [ ] Forbid deploy roles from disabling flow/security/audit logs or swapping sinks unapproved.
- [ ] Pair IaC policy-as-code with org-native cloud guardrails to stop console bypasses.
- [ ] Verify exact semantics of AWS SCPs/boundaries, Azure RBAC/Policy/PIM, and GCP Org Policies.
- [ ] Map IAM effective permissions and assume/impersonate graphs continuously.
- [ ] Tie every change to a ticket, owner, before/after diff, policy version, plan, and rollback.
- [ ] Execute canaries, negative tests, and reachability checks per change plan.
- [ ] Verify data-plane paths post-change across firewalls, DNS, VPNs, NAT, TLS, IPv4/IPv6, and failover.
- [ ] Ship cloud API mutations to protected audit stores with strict IAM/RBAC and retention.
- [ ] Monitor data-plane flow logs without confusing them with config-change audits.
- [ ] Alert on disabled logging, inspection bypasses, public ingress, and privilege chaining.
- [ ] Monitor ingest gaps, drift, config revisions, and expired grants.
- [ ] Reconcile valid non-IaC hotfixes back to baseline rather than blindly rolling back into outages.
- [ ] Never run unauthorized mutation probes in live production.

## 35. Self-check questions

**1. Why is IAM over network changes a separate control from firewalls?**  
IAM governs who calls APIs to create, edit, or delete network configs; firewalls/SGs govern which packets pass under existing rules. Both mutation rights and rule contents need protection.

**2. Why isn't scoping edits to one specific security group sufficient least privilege?**  
Principals can still add `0.0.0.0/0` or sensitive ports inside that SG; rule-content guardrails and change approvals remain essential.

**3. Do AWS SCPs grant permissions on their own?**  
No. SCPs cap maximum permissions within AWS Organizations; IAM permissions, trust policies, and session rules must still explicitly allow the action.

**4. Why does Azure RBAC scope matter when assigning Network Contributor?**  
Assigning it at broad resource-group or subscription levels exposes unrelated networks. Verify exact actions and narrow scope tightly.

**5. Why does GCP Shared VPC require separating host-project vs. service-project rights?**  
The host project owns shared networks impacting all attached service projects, even when a team owns only one app.

**6. How can CI/CD role attachment pose risk even if developers lack `CreateRoute`?**  
Developers might trigger pipelines or attach deploy roles that hold `CreateRoute`. Inspect trust policies, impersonation, role bindings, and CI branch protections.

**7. Why doesn't expiring JIT access delete temporary firewall rules automatically?**  
JIT limits IAM session duration; mutated network objects stay live independently. Enforce rule expiries, cleanups, and drift checks.

**8. How can tag-based policies be bypassed?**  
Principals allowed to edit `Environment`/`Owner` tags can reclassify targets into looser scopes—or invoke APIs lacking tag-condition support.

**9. Can CloudTrail and VPC Flow Logs replace each other?**  
No. CloudTrail audits control-plane API activity; VPC Flow Logs capture data-plane traffic metadata. Both are required to prove who changed configs and what traffic actually flowed.

**10. Why doesn't an approved peering link guarantee all flows work?**  
Connectivity also depends on route tables, firewalls/SGs/NSGs, DNS, source/dest policies, and provider constraints—though peering itself alters trust boundaries.

**11. Does a passing IaC plan prove the network is secure?**  
No. Plans show intended resource diffs; combine policy checks, cloud guardrails, effective route/firewall checks, and post-apply tests.

**12. Why forbid network deploy roles from deleting flow logs?**  
A compromised or rogue actor could erase visibility before/after opening paths. Isolate telemetry admin rights with alerts and anti-disable guardrails.

**13. Why does securing IPv4 while ignoring IPv6 leave gaps?**  
IPv6 maintains independent routes, CIDRs, and allow rules; `::/0` opens public ingress even when `0.0.0.0/0` is blocked.

**14. When hitting `AccessDenied` in CLI, what should you do instead of deleting guardrails?**  
Check active principal, session, scope, IAM role, boundaries/SCP/Org Policies, conditions, and dependent rights—and request proper owner approval if justified.

**15. Why can private DNS edits be network security incidents?**  
DNS can steer apps to wrong endpoints or bypass CDNs/WAFs/inspection; verify zone ownership, TLS/trust, and routes on every DNS change.

**16. If Flow Logs drop to zero after an edit, can you conclude zero traffic occurred?**  
No. Collectors may have stopped or sinks broken. Cross-check audits, collector heartbeats, ingress metrics, and paths.

**17. Should cloud IAM role edits require approvals like firewall edits?**  
Whenever new permissions enable network mutations or impersonation, impact matches opening a firewall—enforce SoD, reviews, and risk-based audits.

**18. What tests prove a least-privilege role is both usable and secure?**  
`ALLOW` tests for intended actions/resources plus `DENY` tests on out-of-scope assets, risky rule values, self-escalation, and disabling logging—followed by data-plane verification.

**19. Upon spotting a public SSH rule, what must you check before declaring compromise?**  
Whether the rule is active/effective, whether a public path hits the VM, host firewall/listener state, traffic/session logs, and exposure window. An open rule proves exposure, not breach.

**20. What defines a sound, approved production network change?**  
Short-lived scoped identity, targeted plan, owner/security approvals, intact guardrails, full audit logs, post-change allow/deny data-plane tests, and tested rollback/expiration.

## 36. References

- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, least privilege, auditing, change management, and security monitoring.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): reducing location-based trust; enforcing identity and resource authorization.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): workload/container privilege boundaries and deployment isolation.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): collecting, protecting, and analyzing logs.
- [AWS IAM — Policies and Permissions](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html): IAM policy models and evaluation logic.
- [AWS Service Authorization Reference](https://docs.aws.amazon.com/service-authorization/latest/reference/reference.html): supported resources, actions, and condition keys.
- [AWS Organizations — Service Control Policies](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html): org guardrails and privilege caps.
- [AWS CloudTrail](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-user-guide.html): API event auditing.
- [AWS VPC Flow Logs](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs.html): network flow telemetry.
- [Microsoft Learn — What is Azure RBAC?](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview): Azure roles and scopes.
- [Microsoft Learn — Azure Policy](https://learn.microsoft.com/en-us/azure/governance/policy/overview): constraints, audit/deny, and policy effects.
- [Microsoft Learn — Privileged Identity Management](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure): JIT and privileged governance.
- [Microsoft Learn — Azure Activity Log](https://learn.microsoft.com/en-us/azure/azure-monitor/essentials/activity-log): control-plane activity telemetry.
- [Google Cloud — IAM Overview](https://cloud.google.com/iam/docs/overview): resource hierarchy, principals, roles, and permissions.
- [Google Cloud — Organization Policy](https://cloud.google.com/resource-manager/docs/organization-policy/overview): org constraints and governance.
- [Google Cloud — Shared VPC Overview](https://cloud.google.com/vpc/docs/shared-vpc): host/service projects and shared networking permissions.
- [Google Cloud — Cloud Audit Logs](https://cloud.google.com/logging/docs/audit): audit events and logging scopes.
- [Google Cloud — VPC Flow Logs](https://cloud.google.com/vpc/docs/using-flow-logs): data-plane flow metadata.
- [HashiCorp Terraform — Plan](https://developer.hashicorp.com/terraform/cli/commands/plan): reviewing proposed infrastructure edits.
- [Open Policy Agent — Documentation](https://www.openpolicyagent.org/docs): policy-as-code validation for infra and CI.
- [OWASP Infrastructure as Code Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html): IaC access control and config review.
- [CIS Controls v8](https://www.cisecurity.org/controls/v8): asset/config/account management, secure configs, and auditing.

**Key takeaway:** IAM authorization over cloud network configuration changes must answer **who can alter what, at which scope, under which identity, for how long, and inside which guardrails**. A resource-scoped role can still write dangerous rules; an IaC pipeline can still be abused if deploy rights are overly broad; and a successful API mutation **never proves post-change network flows are secure**. Combine **least privilege, SoD, JIT/MFA, IAM trust-chain reviews, org guardrails, policy-as-code, protected IaC workflows, audit logs, drift detection, and both `ALLOW` and `DENY` data-plane testing** to reduce long-term risk.
