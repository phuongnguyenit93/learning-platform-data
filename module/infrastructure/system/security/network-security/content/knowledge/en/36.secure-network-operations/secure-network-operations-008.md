# Managing Configuration with Version Control

## 1. Why Must Network Configurations Be Managed as Source Code?

In a network environment, a small edit to a **firewall rule, VLAN, VRF, BGP route policy, VPN peer, DNS resolver, Wi-Fi access policy, or cloud security group** can disrupt services, open unauthorized access paths, or blind monitoring systems. Managing configurations with **version control** gives every change history, accountability, diff visibility, testing, and the ability to roll back to a known-good revision when needed.

In the **Secure Network Operations Governance** chapter of the **SECURITY_NETWORK_SECURITY** module, this practice connects multiple defense layers: network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networks, and cloud infrastructure. The objective is not merely storing config files in Git, but building an end-to-end **configuration change-control workflow** from policy proposal to verifying live runtime state.

For example, an engineer wants to open TCP/443 from the application network to the payment API. Editing the firewall rule directly and mentioning it in chat leaves operations unable to prove who approved it, why, since when, or whether an entire subnet was exposed needlessly. Using Git, pull requests, policy reviews, testing, and monitored deployment binds every change to a concrete business need and security boundary.

**Expected lesson outcomes:**

- Distinguish **desired configuration**, **effective/running configuration**, **startup/saved configuration**, and backups.
- Structure repositories, branches, versions, environments, and governance metadata properly.
- Design workflows incorporating approvals, testing, deployment, drift reconciliation, and rollback.
- Protect configuration secrets, access keys, CI/CD runners, and Git repositories.
- Apply version control across routers, switches, firewalls, VPNs, DNS, IDS/IPS, cloud, and Kubernetes.
- Define audit evidence, operational metrics, and stop conditions for safe rollouts.

**Principle:** Git provides history and reviewability, yet **does not by itself guarantee that a configuration is secure, was applied accurately to devices, or yields a restorable backup**.

## 2. Configuration States That Must Be Distinguished

| State | Meaning | Key Question |
|---|---|---|
| **Desired state** | Approved target configuration in Git/IaC | Which revision is the source of truth, and who approved it? |
| **Rendered state** | Configuration generated from templates, inventory, and environment variables | Does the final output resolve exact objects and values? |
| **Candidate state** | Staged edits ready to apply on devices supporting transactions/commits | How does it differ from running state? |
| **Running/effective state** | Configuration actively enforced on the device or service | What policy is the device truly enforcing right now? |
| **Startup/saved state** | Configuration loaded on reboot, depending on platform | Does it differ from running state and risk breakage on reboot? |
| **Observed state** | Behavior proven through logs, metrics, flows, and live tests | Do real allow/deny traffic outcomes match expectations? |
| **Backup/snapshot** | Point-in-time copy for recovery or forensics | Does it contain needed secrets/dependencies, pass integrity checks, and restore cleanly? |

A commit can serve as the source of truth for **configuration intent**, yet fail to reflect out-of-band emergency edits made on a device. Conversely, a configuration pulled from one router is not necessarily deployable verbatim to another because it may contain **IPs, interfaces, serial numbers, secrets, or session-specific parameters**.

### 2.1. Version Control vs. Backups

| Aspect | Git / Version Control | Configuration Backup |
|---|---|---|
| Primary role | Change control, review, provenance, version comparison | Restoring device/service state after an outage |
| Best-suited content | Policies, templates, storable configs, and decision records | Full exports including required dependencies and state |
| History | Commits, diffs, tags, pull requests | Recovery points, snapshots, retention |
| Secret handling | Use secret references and external vaults | May need to store encrypted secrets in controlled vaults |
| Proof of live state | Does not prove successful deployment | Does not alone prove the device is currently running it |
| Device recovery | Requires pipeline, matching platform, secrets, firmware | Requires restore tests, decryption keys, and hardware compatibility |

Avoid pushing **raw running configs containing credentials** into a repository and treating it as both backup and version control. Maintain a **sanitized policy repository** alongside a separate **encrypted, access-controlled backup vault** for full disaster recovery.

## 3. Scoping Configurations Under Management

Different asset classes have distinct configuration models and dependencies.

| System Type | Content Suited for Version Control | Considerations |
|---|---|---|
| **Router, switch** | VLANs, VRFs, interface templates, routing policies, ACLs, QoS, NTP/syslog | Dynamic routes and neighbor state are not desired config |
| **Firewall/NGFW** | Security zones, objects, rules, NAT, logging policies, IDS profile references | Rule order, rule IDs, and implicit/default deny are critical |
| **VPN** | Tunnel parameters, peer references, routes/policies, auth methods | PSKs, private keys, and cert material require separate vaults |
| **DNS/DHCP** | Zone definitions, forwarders, resolver ACLs, DHCP ranges, policies | Serial/TTL, split-horizon, and TSIG secrets if used |
| **Wi-Fi/NAC** | SSID policies, VLAN mappings, 802.1X/RADIUS integration | Devices, certificates, and controller databases may sit elsewhere |
| **WAF/LB/API gateway** | Listeners, backend/service mappings, routes, WAF rules, TLS profile refs | Never commit TLS private keys or secrets |
| **IDS/IPS/NDR** | Rule enable/disable, thresholds, justified exceptions, sensor routing | Signature tuning and false positives require review |
| **Cloud network** | VPC/VNet, subnets, route tables, SGs/NSGs, gateways, IAM boundaries | Cloud API state and resource IDs may mutate dynamically |
| **Kubernetes/CNI/mesh** | NetworkPolicy, Gateway/Ingress, mesh auth policies, namespace labels | Confirm CNI support; policies depend on label selectors |
| **Automation/collector** | Inventory schemas, templates, validation rules, deploy workflows | CI tokens and runtime credentials belong in secret stores |

**Do not cram everything into Git merely because it exports as text.** Dynamic routing tables, ARP/NAT sessions, transient pod IPs, private keys, tokens, passwords, and customer payloads differ in lifecycle, sensitivity, and semantics. They belong in telemetry or encrypted backups, never plaintext Git.

### 3.1. Choosing the Unit of Change

A change unit might be one firewall rule, an entire device config, a DNS record, or a multi-account cloud policy. Good change boundaries provide:

1. Clear ownership.
2. Business context for reviewers.
3. Reproducible testing.
4. Rollback without overwriting unrelated changes.
5. Minimal merge conflicts across teams.

Splitting policies by **zone, service, and environment** works better than a single monolithic file for an entire enterprise—provided tooling validates the **combined rendered policy** to catch conflicts, duplicates, and ordering interactions.

## 4. Core GitOps / Configuration-as-Code Architecture

~~~mermaid
flowchart TD
    R[Business/network owner requests change] --> PR[Git branch + pull request]
    PR --> V[Lint, schema, security policy, and diff]
    V --> A{Valid review + approval?}
    A -->|No| X[Revise request or reject]
    A -->|Yes| M[Merge into protected branch]
    M --> B[Render config using trusted inventory]
    B --> S[Staging / canary / policy simulation]
    S --> D{Tests and change gate pass?}
    D -->|No| X
    D -->|Yes| P[Deploy with least-privilege identity]
    P --> O[Read back effective config + traffic tests]
    O --> C{Expected state and zero unintended impact?}
    C -->|Yes| E[Archive deployment evidence + monitor drift]
    C -->|No| RB[Halt / controlled rollback]
    RB --> E
~~~

This is a reference workflow; **GitOps** emphasizes managing desired state in Git with automated reconciliation. Not every network appliance supports Kubernetes-style atomic transactions or safe reconciliation. For CLI-driven appliances, certain changes execute only as **ordered, dependency-sensitive commands**, requiring dedicated change plans, testing, and rollback procedures.

### 4.1. Components and Least-Privilege Boundaries

| Component | Role | Privileges to Restrict |
|---|---|---|
| Git repository | Source of truth for approved definitions | Control merge/delete/tag and read visibility |
| Inventory/IPAM/CMDB | Asset ID, site, zone, role, version, owner | Render only from verified data sources |
| Secret manager/PKI | Credentials and certificate material | Keep raw keys out of repos and logs |
| CI validation | Checks syntax, schema, policy, diff, threat rules | Needs zero write access to production |
| CD/reconciler | Applies approved policies to target assets | Scoped by environment/asset with audit logs |
| Device/network API | Enforces and verifies configurations | Read/commit/rollback per role and approval |
| Telemetry/monitoring | Measures allow/deny, connection errors, drift, health | Read-only access and log tamper protection |
| Backup repository | Stores recovery points and full device data | Isolated from Git and production delete rights |

**A single pipeline authorized to modify every firewall, VPN, DNS server, and cloud IAM role** is a prime high-value target. Bound automation blast radius using strict trust boundaries, scoped identities, and auditing.

## 5. Repository Structure and Environment Isolation

This directory tree is an architectural illustration, not a rigid standard:

~~~text
network-config/
  README.md
  schemas/
    firewall-policy.schema.json
  inventories/
    sites.yml
    devices.yml
  policies/
    common/
      dns-egress.yml
      log-forwarding.yml
    staging/
      segmentation.yml
    production/
      segmentation.yml
  templates/
    firewall-policy.j2
    router-interface.j2
  checks/
    required-controls.yml
  docs/
    change-guidelines.md
    rollback-runbook.md
  .gitignore
~~~

**Never store private keys, PSKs, plaintext secrets, cloud access tokens, or raw password-bearing backups in this tree.** Reference secrets needed during rendering or deployment via IDs pointing to an access-controlled secret vault. Naming and layout vary by team, vendor, and change tooling.

### 5.1. Repository Topology Models

- **Monorepo:** simplifies shared policies, cross-service changes, and holistic testing; requires strict CODEOWNERS and access scoping.
- **Per-domain/site/team repos:** limits blast radius and isolates permissions; requires managing cross-repo dependencies.
- **Separate policy and deployment repos:** separates policy reviewers from deployment runner privileges; requires strict artifact provenance mapping.

Choose based on **ownership boundaries, dependencies, and audit requirements** rather than personal Git preference, then verify permissions across both the Git server and CI/CD platform.

### 5.2. Environment Isolation

Separate staging and production using **both repository structure and pipeline identities/credentials**. A folder named `staging` will not stop a script holding production credentials from modifying live devices. Each environment needs:

- Explicit permitted accounts/tenants/projects.
- Distinct asset IDs.
- Protected branch/environment approval gates.
- Credentials scoped solely to that environment's assets and operations.
- Separate change windows, test gates, and rollback procedures.

## 6. Protecting Secrets, Sensitive Info, and Git History

Device config files may reveal hostnames, internal subnets, access rules, SNMP communities, password hashes, private keys, VPN PSKs, API tokens, or certificate material. **Even a private Git repository can leak** via clones, developer laptops, CI artifacts, forks, caches, or compromised tokens.

### 6.1. Data Handling Rules

| Data Type | Recommendation | Rationale |
|---|---|---|
| Secret-free policies/rules | Version control under scoped read access | Enables clean diffs and review |
| Templates and secret references | Commit reference IDs/URIs, never secret values | Separates policy reading from secret decryption |
| Private keys, VPN PSKs, service tokens | Store in secret manager, PKI, or dedicated encrypted vault | Enables rotation, auditing, restricted access |
| Raw running configs with secrets | Dedicated encrypted, access-controlled backups | Used for restore, not distributed via Git |
| Config diffs containing secrets | Redact reports; keep originals in restricted storage | Prevents leakage in PRs, bots, and logs |
| IaC plans/state | Restrict access and encrypt; state may hold secrets | Never treat plans/state as harmless text |

Tools like **SOPS with KMS**, sealed secrets, or encryption-at-rest help in specific setups, yet **do not replace key governance, IAM, auditing, and rotation**. Understand who holds decryption rights, how revoking access affects old commits, and whether secrets leak during rendering or logging.

### 6.2. `.gitignore` Does Not Erase History

**`.gitignore` only prevents untracked files from being added normally**; it does not scrub committed data. If a secret is accidentally committed:

1. Halt distribution/deployment of artifacts holding the secret per incident procedures.
2. **Rotate or revoke the secret**; never delete one commit and declare it safe.
3. Audit clones, CI logs/artifacts, forks, and caches where the secret may have replicated.
4. Scrub Git history per organizational procedure and authority in coordination with repo users.
5. Log the incident and add secret scanning and review checks to prevent recurrence.

Never commit real secrets into instructional examples or “temporarily before deleting.” **Git history, caches, and mirrors retain prior objects.**

### 6.3. Securing Workstations and Identities

Enable MFA/SSO and branch protections; review repo access periodically; prohibit force-pushes on deployment branches outside controlled procedures. Signed Git commits or signed artifacts help verify byte provenance when key infrastructure is trusted, yet **do not prove a configuration is secure or adequately reviewed**.

CI runners should hold minimal network privileges, separate build/test from deployment, use short-lived tokens where possible, and mask credentials from outputs. Never run untrusted pull-request code on runners carrying production secrets.

## 7. Pull Request Workflow and Change Control

A production change PR should state:

1. **Why?** Ticket, incident, or business requirement.
2. **What?** Policy, assets, zones, ports, protocols, and environment.
3. **Who?** Requester, owner, approvers, implementer.
4. **Impact?** Existing traffic, user groups, dependencies, return paths.
5. **Testing?** Positive, negative, failure-path, and config validation tests.
6. **Recovery?** Pre-change backup, prior revision, rollback duration, and recovery access.
7. **Observability?** Logs/metrics proving the change preserved service health.

### 7.1. Responsibility Matrix

| Role | Privileges and Duties |
|---|---|
| Requester / service owner | Confirms business need and flow scope |
| Network engineer | Authors config, analyzes topology/NAT/routing |
| Security reviewer | Checks least privilege, boundaries, auditing, and risk |
| Change approver | Authorizes deployment within a specific window |
| Pipeline identity | Renders/applies exact artifact to exact assets |
| NOC/SRE/on-call | Watches impact, triggers halt/rollback |
| Auditor | Traces version, approval, deployment, and readback |

Enforce **separation of duties** commensurate with risk: change authors must not bypass reviews, grant themselves privileges, and alter audits. Lab changes need not follow the full production process; tailor gates to asset sensitivity.

### 7.2. Pull Requests Need Semantic Diffs

Raw text diffs help yet fall short for rule-ordered appliances, object references, or implicit defaults. A solid PR surfaces:

- Which rules were added, modified, or deleted; positions and priorities.
- Source/destination zones, subnets/CIDRs, protocols/ports, and actions.
- Whether scope widened from a single host to a whole subnet or **any-to-any**.
- Whether NAT, routing, DNS, VPN, logging, IDS/IPS, or management access changed.
- Whether rendered config matches expectations and how IPv6/UDP/QUIC are affected.
- Newly permitted flow counts, identities, and exception expirations.

A one-line YAML edit can expand thousands of rendered rules. Reviews must inspect **final rendered outputs** alongside owners of impacted assets.

## 8. Basic Git Practice for a Configuration Change

The commands below apply **strictly to an authorized test repository**, never pushing straight to live devices. Assume the directory is a Git repository with main branch **main** and an existing policy file:

~~~bash
# Check current branch and modified files.
git status
git branch --show-current

# Sync working branch per team workflow.
git switch main
git pull --ff-only

# Create a branch for an approved change.
git switch -c change/segmentation-payment-042

# Inspect only the policy diff and whitespace checks before committing.
git diff -- policies/production/segmentation.yml
git diff --check

# Stage only the verified policy file free of secrets.
git add -- policies/production/segmentation.yml
git diff --cached

# Record rationale with the change ticket ID.
git commit -m "CHG-042: limit payment ingress to approved source"

# Publish branch to remote per permissions;
# open a pull request for review—DO NOT push straight to production.
git push -u origin change/segmentation-payment-042
~~~

In this example, the engineer must **deliberately edit the policy file before `git add`**; these commands do not generate or alter rules themselves. Teams may use different branch names or GitOps flows.

`git diff --check` catches whitespace errors rather than validating firewall semantics. `git commit` records local history—it does not test connectivity, deploy, or restore anything.

### 8.1. Reading History and Inspecting Revisions

~~~bash
# View commit history for the specific file.
git log --oneline -- policies/production/segmentation.yml

# Compare changes between two selected revisions.
git diff <prior-revision> <next-revision> -- policies/production/segmentation.yml

# View exact contents at a specific revision (read-only, no deployment).
git show <revision>:policies/production/segmentation.yml
~~~

`<prior-revision>`, `<next-revision>`, and `<revision>` are placeholders; substitute verified commit hashes or tags before running. When viewing revisions holding sensitive topology details, restrict output storage and access.

## 9. Flow-Based Policy Example: Shrinking Privilege Instead of Opening Blanket Ports

Suppose the **APP** zone may call **Payment API** only on TCP/8443; **GUEST** has no direct access; and Payment service alone can reach Payment DB. The YAML below uses an **illustrative organization-defined schema, not syntax accepted directly by any vendor firewall**:

~~~yaml
policy_id: payment-segmentation
version: 2
owner: network-security
environment: production
default_action: deny
rules:
  - id: allow-order-to-payment-api
    source:
      service: order-service
      zone: APP
    destination:
      service: payment-service
      zone: PAYMENT
    protocol: tcp
    port: 8443
    action: allow
    log: true
  - id: allow-payment-to-db
    source:
      service: payment-service
      zone: PAYMENT
    destination:
      service: payment-db
      zone: DATA
    protocol: tcp
    port: 5432
    action: allow
    log: true
~~~

**Clarifications for real implementations:**

- `service` values must resolve to trusted asset/workload identities or addresses, never raw user inputs.
- Verify **default deny** behaves as intended in the target engine; rule order, statefulness, NAT, and return paths matter.
- Account for dependencies: DNS, NTP, identity, health checks, telemetry, and management planes.
- If IPv6 or UDP/QUIC is active, define matching policies instead of assuming TCP/IPv4 covers everything.
- Ports are illustrative; real services may use different ports.

**Pairing policies with test cases** shows reviewers what the config is expected to prevent rather than reading `action: deny` in a vacuum.

### 9.1. Policy Verification Matrix

| Test ID | Source → Destination | Expectation | Evidence |
|---|---|---|---|
| T01 | Order service → Payment API TCP/8443 | Allow | Access log + firewall/CNI flow |
| T02 | Guest → Payment API TCP/8443 | Deny | Firewall deny + test from guest zone |
| T03 | Order service → Payment DB TCP/5432 | Deny | Firewall/NetworkPolicy and database audit |
| T04 | Payment service → Payment DB TCP/5432 | Allow | DB connection + principal audit |
| T05 | Non-allowlisted workload → Payment service | Deny | Policy/flow log |
| T06 | Authenticated admin → management plane | Approved permissions only | PAM/AAA audit |
| T07 | DNS/telemetry dependencies | Matches architecture | Resolver/syslog metrics |
| T08 | Failover or asymmetric route (lab) | Creates no bypass | Route/session logs |

**Test only on authorized systems.** A passing TCP/8443 connection does not prove the app handled the request or enforced caller permissions; check authentication and authorization at the application layer too.

## 10. CI Automation: Pre-Merge Validation Gates

Run cheap, non-invasive checks before expensive, environment-dependent gates:

| Control Gate | Example Check | On Failure |
|---|---|---|
| Syntax/format | YAML/JSON parse, schema, naming, whitespace | Block merge with clear error |
| Inventory references | Assets/zones/services exist; valid owners | Block orphan rules or cross-env typos |
| Secret scanning | Detect tokens, private keys, PSKs, credential patterns | Block and trigger secret incident handling if real |
| Least privilege | No `any-to-any`, exposed admin ports in wrong zones, expired exceptions | Block or require justified approval |
| Semantic diff | Rule order, NAT, routing, DNS, security groups, identities | Surface impact to reviewers |
| Render/compile | Templates build valid vendor/version output | Do not deploy |
| Policy tests | Positive, negative, conflict, default deny checks | Block merge or deploy |
| Simulation/lab | Traffic and protocol tests in staging | Halt production rollout |
| Drift/preflight | Live device diverges from baseline or concurrent change underway | Pause to investigate and reconcile |
| Approval | Owner/security/change gates signed off | Prevent production job execution |

**Never run untrusted pull-request code with production credentials.** A CI workflow executing scripts from a repo could be edited in a PR to dump tokens, exfiltrate data, or tamper with build outputs. Separate **untrusted validation** from **trusted deployment**, pin dependency versions, restrict egress, and enforce artifact provenance.

### 10.1. Example Rule-Validation Logic (Pseudocode)

~~~text
input: approved_policy, inventory, expected_matrix

assert approved_policy.schema_is_valid
assert policy.owner in trusted_owners
for each rule in approved_policy.rules:
    assert rule.source and rule.destination are resolvable
    assert rule.action in {allow, deny}
    assert rule.priority/order is deterministic
    reject broad admin access from untrusted zones
    reject unknown or expired exceptions

render policy for target vendor/version/environment
assert compiled policy has no unexpected broad allow
assert tests for allowed flows pass
assert tests for forbidden flows pass
produce sanitized diff + test report for human review
~~~

This is **process pseudocode**, not an executable interpreter. Business rules like “never allow SSH from GUEST” must become explicit tests evaluated against **effective policy**, not merely source YAML.

## 11. Safe Configuration Deployment: Merging Is Not Enough

A deployment must link **Git commit → rendered artifact → target devices → live state**.

### 11.1. Pre-Apply

1. Lock artifact hash, commit ID, change ticket, target asset IDs, and environment.
2. Read back active/saved configs to ensure no unresolved drift exists.
3. Capture a valid recovery point and confirm out-of-band management access.
4. Check power, HA/failover health, routing, security policies, and NTP/DNS/AAA reachability.
5. Notify NOC/SOC and owners; define metrics and **stop conditions**.
6. Where devices support candidate/transactional commits, use vendor-native validation, commit-confirmed, or rollback features.

Never assume every appliance supports atomic commits or `commit-confirmed`. A management ACL edit can drop your SSH session before the next corrective command arrives.

### 11.2. During Apply

**Prefer canary rollouts, site-by-site, or small asset batches** rather than pushing sensitive configs everywhere simultaneously. For multi-step changes, order commands so DNS, identity, routing, management, and HA sync stay intact. Ensure the pipeline deploys the **exact approved revision**—never re-resolve unpinned dependencies after approval.

### 11.3. Post-Apply

Read back **running/effective state** via vendor-appropriate methods; compare against rendered output and document any legitimate variance. Verify flows:

- **Positive tests:** permitted traffic works.
- **Negative tests:** blocked traffic remains blocked.
- **Operational tests:** DNS, VPN, syslog, NTP, management, and HA stay healthy.
- **Failure-path tests:** failover, return paths, and tunnels where in test scope.

Archive deployment ID, policy version, UTC timestamp, approvers, status, log references, and verification results. **Pipeline success does not prove end-to-end behavior.**

## 12. Drift Detection: Catching Out-of-Band Changes

**Configuration drift** is divergence between governed desired state and live enforced state. Drift stems from manual edits, competing automation, firmware updates, self-modifying controllers, cloud changes, or emergency fixes.

### 12.1. Detection Flow

~~~mermaid
flowchart LR
    G[Git desired config] --> R[Render with inventory and secret refs]
    R --> N[Normalize config for comparison]
    D[Device effective config readback] --> N2[Vendor-aware normalization]
    N --> CMP[Semantic comparison]
    N2 --> CMP
    CMP --> Q{Significant difference?}
    Q -->|No| OK[In sync within checked scope]
    Q -->|Yes| C[Alert, owner review, and change lookup]
    C --> E{Valid authorized change?}
    E -->|Yes| A[Update Git via review]
    E -->|Unclear / dangerous| I[Investigate and preserve evidence]
~~~

**Never blindly overwrite every detected drift immediately.** An emergency hotfix might be keeping production alive; blind reconciliation could re-trigger the outage. Before remediating, determine the owner, ticket, cause, and blast radius.

### 12.2. Separating True Drift from Noise

Devices insert dynamic timestamps, counters, dynamic routes, line ordering, defaults, or session IDs. Raw text diffs trigger noisy false positives. Use parsers, vendor APIs, or **semantic diffs** that understand syntax, ordering, and references.

Dynamic fields can be normalized in **comparison copies**, never by altering raw backups. In particular, **firewall rule ordering** must never be sorted arbitrarily, because reordering changes allow/deny outcomes.

### 12.3. When to Auto-Remediate?

Consider automated drift remediation only when:

- Policy and blast-radius limits are explicit.
- Checks confirm the change is not a valid active emergency fix.
- Asset scope is verified safe against causing outages.
- Canary rollout, rollback, and audit logs exist.
- The organization formally accepts auto-remediation risk for that config class.

For settings that could lock out the management plane or shift wide routing, default to **alerting and human review** instead of auto-forcing overwrites.

## 13. Rollback, Restore, and Emergencies

**Git revert** creates a commit reversing source edits; it does not automatically restore packet paths or device state. **Device rollback** reloads a prior config revision via platform-native mechanisms. **Restore** rebuilds a device/service from backups, potentially requiring firmware, licenses, certificates, and secrets.

| Mechanism | Best Used When | What Must Be Verified |
|---|---|---|
| Git revert | Reversing desired config through standard review/deploy | Do newer changes depend on it? |
| Native rollback / commit confirmed | Appliance supports transactional config rollback | Does management and session state remain intact? |
| Redeploy last-known-good artifact | Previous config is tested and fits current infrastructure | Are secrets, policies, and dependencies still valid? |
| Backup restore | Appliance lost config/failed and needs rebuild | Model, firmware, license, PKI, and restore test |
| Manual emergency correction | Preserving service during incident when automation is down | Incident commander, audit trail, post-event Git sync |

**Common mistake:** restoring connectivity by rolling back to an older commit, inadvertently deleting unrelated rules approved afterward. Always inspect semantic diffs, live state, and cumulative impact rather than treating Git history as a blind “Undo production” button.

### 13.1. Break-Glass and Post-Incident Reconciliation

When pipelines, IdP, or Git are unavailable, organizations need MFA-protected emergency admin or audited, scoped, approved break-glass access. Post-recovery:

1. Preserve incident state and logs.
2. Confirm the emergency config currently enforced.
3. Diff against Git desired state and investigate discrepancies.
4. Port valid changes back into Git through review.
5. Revoke emergency access and ensure the next deploy does not accidentally revert the fix.

Never hide emergency edits by rewriting Git history or purging audits.

## 14. Integrity, Provenance, and Audit Trails

To trace a production rule from intent to enforcement, link:

~~~text
Requirement / Incident / Change ticket
       ↓
Pull request, reviewers, and decision
       ↓
Git commit + build/render artifact hash
       ↓
CI policy/syntax/negative tests
       ↓
Deployment ID, identity, asset IDs, UTC timestamp
       ↓
Device effective config readback / backup ID
       ↓
Network telemetry and post-change validation
~~~

### 14.1. Minimum Metadata

| Field | Example | Purpose |
|---|---|---|
| `change_id` | CHG-EXAMPLE-042 | Links purpose and approvals |
| `git_revision` | Commit hash from repo | Pinpoints exact source |
| `artifact_hash` | SHA-256 of approved rendered output | Prevents building different content than reviewed |
| `asset_id` | fw-app-01 | Identifies device in inventory |
| `platform/version` | Vendor OS/firmware revision | Verifies compatibility |
| `deployment_time_utc` | Timestamp with UTC offset | Correlates logs |
| `deploy_identity` | Least-privilege service identity | Attributes actions |
| `pre_change_backup_id` | Verified recovery point | Rollback/restore |
| `policy_test_result` | Matrix ID and outcome | Compliance evidence |
| `readback_reference` | Post-deploy live config file/log | Verifies enforcement |
| `incident/rollback reference` | Incident ID or rollback record | Closes operational loop |

Git commit IDs and file hashes verify byte integrity only when the source system is trusted. **Matching hashes do not prove a policy was approved, safe, or properly enforced.** Protect audit logs from alteration or deletion by the same account that executes deployments.

### 14.2. Both Git Backups and Device Backups Are Needed

Protect the Git repository (redundant remotes, access controls, backups, DR), while also retaining **encrypted, restore-tested device configuration backups**. Losing Git must not erase policy history; losing an appliance must not leave only YAML devoid of PKI/firmware dependencies. Store at least one backup copy outside the primary failure domain, using immutable/offline storage per risk and policy.

## 15. Technology-Specific Nuances

### 15.1. Firewalls, ACLs, and NAT

Rule order, object/group expansion, source/destination zones, NAT precedence, and implicit defaults carry security consequences. Reviewing only a line diff misses the impact of an expanded address group. Test both permitted and prohibited traffic from **actual sources and paths**.

### 15.2. Routers, BGP, VLANs, and VRFs

Policy routing, route redistribution, BGP filters, VRF leaking, and interface templates must be checked against live topology. **Clean configs do not guarantee expected forwarding tables**, since dynamic routes and neighbor state change over time. Use simulations/labs or vendor show-state checks post-deploy.

### 15.3. VPNs and PKI

Tunnel definitions belong in version control, while private keys, PSKs, and certificate material stay in dedicated vaults. Check routing policies, peers, cipher/proposal compatibility, certificate lifecycles, and split tunneling; backup/restore plans must account for **re-issuing or recovering identities**. Keep secrets out of diffs and pipeline logs.

### 15.4. DNS

DNS zones involve records, TTLs, serials, and dynamic update permissions. For authoritative DNS, manage serials consistently with live zone mechanics so replication stays intact. **Dynamic updates** and managed DNS APIs can create drift against desired files; pick one clear source of truth. Test from multiple resolvers/views, covering both A and AAAA for split horizon.

### 15.5. IDS/IPS, WAF, and Monitoring

New IDS or WAF rules can cause false positives or drop legitimate traffic. Pair version control with baselines, shadow/detection mode where supported, traffic tuning, and alert-quality tracking. **Never disable entire rulesets** merely to silence noise, and never use site-wide bypasses when a single flow needs tuning.

### 15.6. Cloud and Kubernetes

Cloud IaC declares resources, yet **state files, resource IDs, IAM permissions, and API eventual consistency** govern rollout. Terraform plans can hold sensitive data; keep artifacts private. Kubernetes NetworkPolicies manage cleanly via GitOps, provided you verify **CNI enforcement**, separate ingress/egress directions, and platform exceptions for node/host-network traffic.

Service-mesh mTLS and authorization authenticate workloads yet do not replace DB/app authorization. Because pod IPs are ephemeral, target verified selectors or identities rather than hardcoding transient pod IPs.

## 16. Case Study: PR Unintentionally Expanding a Firewall Rule

### 16.1. Context

An ordering system spans **APP** and **PAYMENT** zones. By design, only `order-service` may call `payment-service` on TCP/8443. Operations needs to add one new `order-service` instance; in the PR, the author accidentally swaps the source from the **`order-service` workload group** to the **entire APP subnet**.

~~~text
Before (approved intent):
  Source: order-service identity / approved endpoints
  Destination: payment-service TCP/8443
  Action: allow

After (erroneous proposal):
  Source: entire APP subnet
  Destination: payment-service TCP/8443
  Action: allow
~~~

In real environments, policies may match IPs, security groups, or workload identities. This snippet illustrates **logical intent**, not firewall syntax.

### 16.2. Catching It Pre-Deployment

| Gate | Observation | Outcome |
|---|---|---|
| Text diff | Source object swapped from service group to APP subnet | Privilege scope widened |
| Semantic policy check | Count of workloads able to reach `payment-service` spiked | Halt for review |
| Negative test | An unrelated APP workload succeeded in connecting | Violates least privilege |
| Reviewer | No change ticket authorizes opening the entire subnet | Reject PR |
| CI gate | Blocks merge until rule is fixed and tests pass | Stops bad edit before production |

After revising the PR to target the right workload/identity, the pipeline re-runs positive and negative tests and reviewers approve per policy. Archive the PR, commit, and approved test report.

### 16.3. What If the Divergence Already Reached Production?

Suppose an engineer edited the firewall directly during an outage and forgot to update Git. Drift detection flags that live source differs from desired source. **Do not immediately auto-revert** if it is a valid active emergency fix. Network confirms the incident ticket, impact, and closure plan; once decided, execute a controlled remediation, retest flows, and update Git history. An overbroad rule is a security risk, yet blind reversion can take down production.

### 16.4. Required Evidence

- Desired policy at the approved commit.
- Rendered config and semantic diff.
- Reviewer/approval logs and CI test outputs.
- Device readback, firewall session/deny logs, and deployment ID.
- Pre-change backup and post-change verification results.
- Drift records, handler, UTC timestamps, and incident closure actions.

## 17. Configuration Management Operational Metrics

| Metric | Meaning | Caveats |
|---|---|---|
| **Asset coverage** | Critical devices governed under version control | Having a repo does not equal live verification |
| **Change approval coverage** | Changes with reviewers and change references | Include emergency exceptions |
| **Deploy success + validation pass** | Clean rollout with passing positive/negative tests | Command success alone is insufficient |
| **Drift age and drift count** | How long discrepancies persist and across what scope | Filter benign runtime config noise |
| **Time to detect unsafe change** | Elapsed time from change to alert | Requires accurate event timestamps |
| **Time to rollback/recover** | Measured configuration recovery speed | Distinguish revert, rollback, and restore |
| **Policy test coverage** | Share of network requirements covered by checks | Do not count raw rule numbers alone |
| **Failed pipelines and secret alerts** | Automation defects and exposure risks | Investigate root causes, not raw alert counts |
| **Unreviewed exceptions** | Emergency rules awaiting formalization or expired | Assign owners and closure dates |
| **Device state accuracy** | Semantic match rate between desired and effective state | Document semantics and comparison scope |

Slice metrics by device criticality and zone. A payment firewall matters far more than a lab switch; aggregate averages can hide unmanaged high-risk assets.

## 18. Common Mistakes

| Mistake | Harm | Fix |
|---|---|---|
| Committing raw backups with secrets | Leaks credentials, topology, and keys | Use separate encrypted backup vaults; secret references |
| Assuming private repos are safe enough | Clones, CI, tokens, or artifacts still leak | MFA, least privilege, secret scanning, vaults |
| Using `.gitignore` to “delete” committed secrets | Secrets persist in Git history/mirrors | Rotate/revoke; scrub history per procedure |
| Checking only templates, ignoring rendered output | One template edit silently opens many paths | Diff and test final compiled policies |
| Having Git commits yet deploying different manual edits | Cannot trace production back to source | Pin artifacts, track deployment IDs, read back live state |
| Diffing raw running-config text and triggering drift storms | Dynamic fields cause false positives | Vendor-aware semantic normalization |
| Auto-overwriting every drift | Wipes out valid emergency fixes or locks out management | Owner review and canary before remediation |
| Testing only allow cases | Misses unintended privilege expansion | Negative tests and default-deny matrices |
| Ignoring NAT/return paths/IPv6/QUIC | False confidence in segmentation | Test from actual zones across relevant protocols |
| Giving CI runners production access on untrusted PRs | Leaks tokens or enables malicious deploys | Isolate validation from deployment trust boundaries |
| Merging and deploying everywhere simultaneously | Single bug causes global outage | Canary, phased waves, and stop conditions |
| Rolling back Git without touching live devices | Desired state changes while production stays broken | Native rollback, readback, and live traffic validation |
| Lacking backups or recovery credentials | Cannot recover if routing, IdP, or PKI fails | Independent backups, break-glass, restore drills |
| Forgetting DNS/NTP/AAA/syslog dependencies | Default deny breaks operations | Inventory and test infrastructure dependencies |
| Omitting owners or change tickets | Creates orphan rules and permanent exceptions | CODEOWNERS, ADRs, exception expirations |
| Reusing one credential across environments | Compromising one pipeline impacts everything | Separate tokens, tenants, approvals, and blast radius |

## 19. Architecture Decision Record (ADR) Template

Use this template to document why version control is adopted rather than merely writing “use Git.”

~~~markdown
# ADR-EXAMPLE-008: Managing Network Security Configurations with Git

Status: Proposed
Owner: Network Security + Platform Operations
Date: 2026-11-28

## Context
- Multiple firewalls, VPN gateways, routers, and cloud network policies.
- Manual edits occur, making review and drift verification difficult.
- Devices differ in running/saved configs and rollback mechanisms.

## Objectives
- Desired policies carry owners, change references, reviews, and versions.
- Zero raw secrets stored in Git.
- CI runs syntax/semantic/negative tests and captures deployment evidence.
- Backups and recovery runbooks operate independently of Git.

## Options
- A: Manual management with device backups only.
- B: Git for policies and reviews, with controlled phased deployments.
- C: Automated GitOps reconciliation across all assets.

## Proposed Decision
- Adopt B for traditional network appliances and sensitive production zones.
- Pilot C on platforms supporting safe policy reconciliation.

## Risks / Trade-offs
- CI/CD and collectors require access control, on-call support, and patching.
- Drift from emergency fixes must enter formal review.
- Not all vendors support atomic apply or rollback.

## Acceptance Criteria
- PR approvals + codeowner/security review aligned with risk tier.
- CI secret scanning, policy diffs, and positive/negative tests.
- Device readback confirming effective config.
- Scheduled restore drills and failover checks.

## Review Triggers
- Opening new cloud accounts/sites, changing IAM/PKI, or major vendor firmware shifts.
- Deployment incidents, secret exposure, or rising drift rates.
~~~

ADRs must be approved by real owners and updated across the decision lifecycle. They do not replace change tickets for individual firewall edits.

## 20. Checklist for Adopting Version Control on Network Configs

- [ ] Assets, service owners, trust boundaries, and criticality are mapped.
- [ ] Desired, rendered, candidate, running, startup, and observed states are distinguished.
- [ ] Policies/templates belonging in Git are separated from full device backups.
- [ ] Repo structure reflects owners/environments/assets clearly with restricted access.
- [ ] Secrets, PSKs, private keys, tokens, and sensitive raw backups never sit plaintext in Git.
- [ ] Branch protections, CODEOWNERS, MFA, approvals, and signing/provenance controls are active.
- [ ] Pull requests record change tickets, rationale, scope, risk, tests, and rollback plans.
- [ ] CI enforces schema, references, semantic diffs, secret scanning, and dangerous broad-allow blocks.
- [ ] Positive, negative, dependency, and failure-path tests cover critical policies.
- [ ] Build artifacts pin to approved commits; untrusted PR runners hold no production privileges.
- [ ] Deployments target exact environments/assets with canary/concurrency limits and stop conditions.
- [ ] Pre-change backups, OOB recovery access, and vendor-appropriate rollback steps exist.
- [ ] Post-deploy verifies readback effective configs, traffic tests, audits, and health metrics.
- [ ] Drift detection uses semantic comparison and routes emergency edits through review.
- [ ] Firewall/NAT, DNS, VPN, Wi-Fi/NAC, IDS/IPS, cloud, and Kubernetes have tailored policies.
- [ ] Git repos and backup vaults are protected, stored in separate failure domains, and restore-tested.
- [ ] Logs/metrics capture UTC timestamps, identities, policy versions, and change statuses.
- [ ] Owners/on-call contacts, exception expirations, and review schedules are defined.

**Conclusion:** managing configurations with version control is far more than dropping files into Git. It is a secure governance mechanism uniting **approved sources of truth, semantic policy checks, controlled rollouts, live state reconciliation, and recoverability**. When Git, automation, access controls, backups, and telemetry work together, changes across firewalls, VPNs, DNS, routing, IDS/IPS, and cloud become explainable, verifiable, and recoverable without trading network security for speed.
