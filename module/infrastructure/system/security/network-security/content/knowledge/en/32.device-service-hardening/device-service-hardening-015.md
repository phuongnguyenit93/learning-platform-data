# Periodic Review of Unused Rules and Accounts

Within the **SECURITY_NETWORK_SECURITY** module, secure network architecture does not stop at initially deploying firewalls, segmentation, VPNs, IDS/IPS, and management access controls. Environments evolve continuously: applications retire, IP addresses are recycled, servers move zones, staff change roles, contractors finish engagements, and automation accounts get replaced. If legacy **access rules** and **accounts** linger, excess privileges accumulate into attack paths where policies no longer reflect real business needs.

The **“Periodic Review of Unused Rules and Accounts”** lesson, part of the *Network Device and Service Hardening* chapter, guides you through inventorying, verifying usage evidence, assessing impact, approving, and revoking unneeded access. The focus is shrinking the attack surface while preserving operations, backup connectivity, and incident recovery.

> **Principle:** “No observed activity” is a signal **to investigate**, not automatic proof of “no longer needed”. Decisions to keep, narrow, disable, or delete must rest on owners, business justification, technical evidence, and recovery plans.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish unused rules, duplicate rules, shadowed rules, overly broad rules, and expired rules; distinguish inactive accounts, orphaned accounts, and special-purpose accounts.
2. Gather inventory data from firewalls, ACLs, VPNs, network devices, service hosts, AAA/IdP systems, and cloud environments.
3. Use hit counters, session logs, flow logs, audit logs, CMDB, and change requests to identify **review candidates**.
4. Design risk-tiered review cadences with explicit owners and confirmation evidence.
5. Execute a change sequence with testing, approval, and rollback before revoking access.
6. Distinguish disabling an account from lingering tokens, SSH keys, API keys, active sessions, or delegated rights.
7. Measure review effectiveness using verifiable metrics.

## 2. Scope: What Do “Rules” and “Accounts” Include?

### 2.1. Rules to Inventory

“Rule” in hardening should be understood by **access-control function**, not merely a line in a firewall file.

| Rule/Policy Type | Examples | Review Triggers |
|---|---|---|
| L3–L4 Firewall/ACL | Source A to server B on TCP 22/443 | Retired source/dest, broader than needed, long-term zero hits |
| Management access | SSH ACLs, local-in policies, trusted hosts, API allowlists | Bastion IP changed, admin moved teams |
| VPN/Remote access | VPN groups allowed into management subnets | Unowned group, excessive access scope |
| Security groups/NSGs/cloud firewalls | Inbound from CIDRs or other security groups | Deleted workloads, orphaned SGs, public rules |
| Segmentation policies | VLANs/VRFs, microsegmentation, Kubernetes NetworkPolicies | Retired app flows, overly wide inter-zone allows |
| NAT and service publishing | DNAT/port-forwarding to internal systems | Decommissioned backend, mappings pointing to reassigned resources |
| API gateways/reverse proxies/WAFs | Admin endpoint allowlists, protection exceptions | Exceptions surviving after underlying bugs were patched |
| Infrastructure services | SNMP collector allowlists, DNS zone transfer ACLs | Decommissioned collectors or partners |

**Deny rules, IDS/IPS detection rules, and allow rules serve different purposes.** For instance, a deny rule with zero hits may still be a vital defensive guardrail; an IDS rule firing rarely may simply mean no attack hit that signature. Never apply one blanket “zero hits → delete” rule to every policy type. Decision criteria below apply primarily to **permissive allow access** and privilege-expanding exceptions; block/detection rules must be evaluated against their respective control goals.

### 2.2. Account Types to Inventory

| Account/Identity Type | Examples | Risk If Overlooked |
|---|---|---|
| Individual | Firewall, VPN, Wi-Fi controller admins | Departed or transferred staff retain access |
| Privileged | Superusers, config-change accounts, local admins | Full device takeover |
| Contractor/partner | Time-bound maintenance accounts | Access outlives contract end |
| Service/automation | Config backup, CI/CD, Ansible, API bots | Machine-to-machine access stays valid without interactive logins |
| Local/fallback | On-device accounts for AAA outages | Hard to track in central IdP |
| Break-glass | Sealed/controlled emergency accounts | Intentionally unused for long periods **by design**, yet workflow needs testing |
| Cloud identities | Service accounts, IAM users, roles, service principals | Unrevoked credentials, role bindings, or stale secrets |
| Machine credentials | SSH authorized keys, certificates, API tokens | Can still authenticate even after base account disabled elsewhere |

An **inactive account** shows no observed activity within a defined window. An **orphaned account** lacks a valid responsible person or team. **Excessive privilege** means permissions exceed approved needs; actively used accounts can still carry excessive privilege.

## 3. Why Periodic Reviews Reduce Risk

### 3.1. Stale Rules Can Become New Attack Paths

Suppose an old rule permitted operations subnet `10.10.8.0/24` to reach router TCP 22. Later, operations moved to a new bastion, and the old subnet was reassigned to laptops or test VMs. If the rule remains, a compromised host on that recycled subnet can reach router SSH.

Common risk patterns:

- **Accumulated broad permissions:** wide ranges like `10.0.0.0/8` or `0.0.0.0/0` on management ports.
- **Temporary exceptions turned permanent:** rules opened for incidents or maintenance and never revoked.
- **Shadowed or duplicate rules:** complex rulebases obscuring which rules actually enforce traffic.
- **NAT and IP reuse:** original targets vanished, yet addresses still match rules.
- **Bypass paths:** segmentation fixed on one firewall while a management API or IPv6 leaves another path open.

### 3.2. Old Accounts Bypass Current Governance

An employee changed departments yet stays in the admin VPN group; a backup service account still holds firewall-edit privileges; an API token with no expiration still sits on an old server. Attackers can exploit these lingering rights even after policies tighten active accounts.

In incident investigations, link **identity → granted privileges → network path → actual operations**. Checking only “did anyone log in” misses API keys, certificates, or group-inherited rights.

## 4. Building a Traceable Inventory

Do not start by hunting for a *Delete* button. First build a unified inventory reflecting **currently effective configurations**, cross-checked against assets and current needs.

### 4.1. Minimum Fields per Rule

| Info Group | Suggested Fields | Reason Needed |
|---|---|---|
| Identification | `device_id`, `rule_id`, `policy_version` | Identify exact rule and compare before/after |
| Scope | `zone_in`, `zone_out`, `interface`, `direction` | Pinpoint actual paths governed by the rule |
| Match conditions | `source`, `destination`, `service`, `protocol` | Detect excessive permissions |
| Action | `action`, `nat_ref`, `priority/order` | Distinguish allow/deny, NAT effects, rule ordering |
| Accountability | `owner`, `business_justification`, `ticket_id` | Know who confirms ongoing need |
| Lifecycle | `created_at_utc`, `last_reviewed_utc`, `expires_at_utc` | Spot overdue rules |
| Evidence | `hit_counter`, `counter_since_utc`, `last_match_utc`, `log_ref` | Evaluate activity alongside observation window |
| Change tracking | `proposed_action`, `approval_ref`, `rollback_ref` | Track decisions and recovery options |

A rule showing 0 hits since yesterday's reboot cannot be treated as 0 hits over three months. **When counting started** matters just as much as the counter value.

### 4.2. Minimum Fields per Account

| Info Group | Suggested Fields | Reason Needed |
|---|---|---|
| Identity | `principal_id`, `account_type`, `identity_store` | Distinguish local, IdP, IAM, and service accounts |
| Ownership | `owner`, `manager_or_system_owner` | Verify accountability |
| Lifecycle | `created_at_utc`, `contract_end_utc`, `review_due_utc` | Flag unneeded accounts |
| Status | `enabled`, `locked`, `mfa_state` | Avoid confusing temp lockouts with revocations |
| Privileges | `role`, `groups`, `device_scope`, `privilege_level` | Measure effective and inherited rights |
| Activity | `last_interactive_login_utc`, `last_noninteractive_use_utc` | Avoid missing automation/API usage |
| Credentials | `ssh_keys`, `api_tokens`, `certificates`, `last_rotated_utc` | Ensure no lingering auth paths remain |
| Exceptions | `break_glass`, `approved_exception`, `approval_ref` | Avoid disabling backup recovery accounts by mistake |
| Decision | `review_status`, `disabled_at_utc`, `change_id` | Maintain action audit trail |

Sensitive-data note: inventory **metadata, IDs, statuses, and owners**—never copy plaintext passwords, private keys, or raw tokens into review spreadsheets.

### 4.3. Normalizing Timestamps for Comparison

Data from firewalls, VPNs, IdPs, Linux, Windows, SIEM, and cloud may record UTC or local timezones. Normalize to UTC while retaining raw timestamps and field semantics. A `lastSeen` field in SIEM may reflect **ingest time** rather than true session time. If source clocks drift or logs arrive delayed, do not compute “days inactive” blindly without checking.

For accounts used quarterly or in recovery drills, a 30-day window is inadequate. Inventories must record **observation window start/end dates** and evidence limitations.

## 5. Establishing “Unused” Across Multiple Data Sources

### 5.1. Zero-Hit Rules: Signal, Not Conclusion

Reasons hit counters read 0 or fail to update:

1. Counters reset after reboots, HA failovers, policy imports, or configuration edits.
2. The rule sits on a different processing branch than measured; higher-priority rules, NAT, routing, or app policies intercept traffic first.
3. Only one HA node processes the flow, or nodes track counters independently.
4. Valid traffic occurs rarely: maintenance, quarterly backups, disaster recovery, or failover flows.
5. Policies log only at session **close**, not start; logging may be sampled or disabled per rule.
6. Pre-existing sessions remain in stateful connection tables depending on firewall semantics.

Therefore, classify candidates using **counters over a verified window + flow/session logs + operational calendars + owner confirmation**. Long-term zero-hit rules warrant priority review, not blind auto-deletion.

### 5.2. Duplicate, Shadowed, and Overly Broad Rules

- **Duplicate:** multiple rules with equivalent match conditions and actions in the same evaluation context.
- **Shadowed:** in first-match rulebases, an earlier rule completely covers a later rule's traffic. Exact behavior depends on the platform's evaluation engine.
- **Overly broad:** source, destination, or service exceeds real application requirements, even if the rule gets hits.
- **Unowned/expired:** rules that may still see hits yet lack valid ongoing approval.

For example, `allow source=any → management-ip TCP/22` is a high-priority candidate **even if hit daily**: identify true sources, migrate valid flows to a bastion, and tighten the rule. Conversely, a rarely matched deny rule is not redundant.

**Never declare a rule “shadowed” by name or list order alone**: firewalls evaluate zones, policy layers, identities, applications, pre/post-NAT, routing, and platform-specific ordering. Analyze **effective policy** against actual platform behavior.

### 5.3. Accounts Lacking Recent Logins

Evidence sources include:

- Authentication logs from TACACS+/RADIUS, LDAP/AD, SSO/IdP, and PAM.
- VPN and bastion logs showing whether operators opened management sessions.
- Audit logs on routers/switches/firewalls, API gateways, cloud IAM, and hosts.
- Usage of tokens, SSH keys, service principals, or background task accounts.
- HR/contractor records, CMDB, handoff tickets, and active system catalogs.

**Lack of interactive logins** does not prove a service account is idle. A backup agent authenticating nightly via API token generates zero “interactive login” events. Conversely, an active employee logging in daily while retaining admin privileges from a prior role represents **excessive privilege**, requiring role cleanup rather than account deletion.

Some `lastLogon` attributes experience replication lag across domain controllers or miss standalone-auth apps; `lastLogonTimestamp` in Active Directory is not designed for minute-level precision. Cross-check multiple sources and record confidence levels.

### 5.4. Classifying Candidates by Evidence Quality

| Finding | What Can Be Inferred | What Cannot Yet Be Inferred | Next Step |
|---|---|---|---|
| Rule 0 hits in 90 days, stable counter | No matching traffic observed in window | Flow is unneeded during DR | Ask owner, check failover schedules and flow logs |
| Rule allowing `any` to mgmt net with many hits | Rule is actively used | Every hitting source is authorized | Analyze sources, narrow match conditions |
| Departed user still enabled | Identity lifecycle conflict | Tokens and sessions are revoked | Verify HR/IdP, execute offboarding |
| Service account 120 days with no interactive login | No interactive login logs | No backup/API calls occurring | Inspect job schedules and credential usage |
| Break-glass account 180 days without login | Likely following design | Recovery workflow still works | Check seal, MFA, and approved drills |
| Unowned rule | Missing accountability | No business flow relies on it | Trace CMDB/tickets and system owners |

## 6. Establishing Risk-Based Review Cadences

No single interval fits every organization or asset class. Cadences depend on sensitivity, churn, compliance rules, log retention, and operational cycles. The table below is a **suggested starting point**, not a rigid mandate:

| Target | Suggested Frequency | Immediate Trigger Events |
|---|---|---|
| Firewall, VPN, core gear, privileged IAM admin rights | Monthly, or per major change | Staff departure, suspected leak, bastion/VPN change |
| Management-plane rules or Internet-facing allow rules | Monthly | New service enabled, mgmt net shift, port exposure alert |
| Cross-zone / cloud boundary rules | Quarterly | App retirement, IP changes, segmentation updates |
| Temporary exceptions, contractor rights | At expiration date and post-task | Maintenance end, contract expiration |
| Service accounts, API tokens, SSH keys | Quarterly or per secret lifecycle | App/runner swap, secret leak, owner change |
| Break-glass accounts | Frequent inventory; test per drill schedule | Admin turnover, auth-mechanism changes |
| Infrequent DR-critical rules | Per risk-review/drill schedule | DR exercises, backup architecture updates |

Initial detection thresholds might flag **0 hits in 90 days**, **accounts inactive for 90 days**, or **rules unconfirmed by owners for 180 days**. Thresholds only generate a **verification queue**. Disabling decisions must weigh real lifecycles, log retention, job frequencies, and exceptions.

Raise priority when management rules face the Internet, bridge sensitive zones, or grant network-device config rights. High-impact access warrants early review even before inactivity thresholds expire.

## 7. Review Workflow with Clear Accountability

```mermaid
flowchart TD
    A["Snapshot configs and inventory accounts"] --> B["Gather evidence: hits/sessions/audit/HR/CMDB"]
    B --> C["Flag candidates: excess rights, expired, orphaned, inactive"]
    C --> D["Owner confirms business need and dependencies"]
    D --> E{"Access still needed?"}
    E -->|"Yes, right scope"| F["Keep and log justification; set next review date"]
    E -->|"Yes, too broad"| G["Propose narrowing access"]
    E -->|"No longer needed"| H["Propose disable/revoke"]
    E -->|"Unclear"| I["Extend monitoring, grant time-bound exception"]
    G --> J["Assess impact, approve, prepare rollback"]
    H --> J
    J --> K["Apply change per process; monitor"]
    K --> L{"Tests pass?"}
    L -->|"Yes"| M["Record evidence, update inventory, close ticket"]
    L -->|"No"| N["Rollback and investigate root cause"]
    N --> D
```

### 7.1. Role Assignments

| Role | Responsibilities |
|---|---|
| **Security/Network Operations** | Capture effective policies, counters/logs; propose and deploy changes |
| **Application/Service Owner** | Confirm traffic flows and ops schedules, including backups/DR |
| **Identity/IT Operations** | Inventory accounts, groups, rights, keys/tokens, offboarding status |
| **HR/Vendor Management** | Provide personnel and contract end-date updates via approved feeds |
| **Change Approver** | Approve risk, change window, impact, and rollback |
| **Audit/Security Assurance** | Verify evidence, exceptions, and process compliance |

In smaller teams one person may wear multiple hats, yet independent review/approval proportional to privilege and risk remains essential. System owners must verify business need before blocking low-frequency flows.

### 7.2. Decisions Must Carry Clear Statuses

Each review item should hold one clear status:

- **KEEP:** active need, appropriate scope, valid owner and evidence.
- **TIGHTEN:** needed, yet source/destination/port/privilege or expiry must be narrowed.
- **DISABLE / REVOKE:** unneeded, approved for access removal.
- **REMOVE:** past observation window, ready for config/object deletion per process.
- **EXCEPTION:** special need, documented rationale, and fixed review/expiry date.
- **INVESTIGATE:** conflicting evidence or unresolved dependencies.

Never equate “emailed the owner” with “review completed”. Require explicit decisions, confirmers, and completion deadlines.

## 8. Runbook for Safely Reviewing and Revoking Rules

### Step 1. Freeze Pre-Change Evidence

Capture current config/policy, rule IDs, ordering, referenced objects, counters, sessions/logs, and extraction timestamps. On HA pairs, snapshot all relevant nodes. Record checksums or version IDs of exported configs and link the change ticket.

Never edit evidence files to make them look “clean”. Make changes only in operational configs after capturing originals.

### Step 2. Check Dependent Flows

Analyze permitted flows: source, destination, protocol, application, forward/return paths, NAT, routing, and interfaces. Check infrequent tasks: backups, certificate issuance, time sync, DNS updates, SNMP monitoring, HA failovers, incident management, and backup VPNs.

Example: a rule letting a backup server SSH to a firewall on TCP 22 might fire only during quarterly recovery drills. Zero hits in 60 days does not justify deletion.

### Step 3. Assess Impact and Design Replacements

If a rule is overly broad, prefer **tightening match criteria** over deleting when valid flows exist:

- Narrow sources to bastion/runner IPs or exact identity groups.
- Narrow destinations to active server IPs or workload groups.
- Permit only genuinely needed protocols/ports.
- Remove temporary exceptions and enforce expirations.
- Verify both IPv4 **and** IPv6 rules, plus secondary interfaces/APIs.

For shadowed or duplicate rules, remove them only after confirming evaluation order and shared-object impact across the device.

### Step 4. Approve and Prepare Rollback

Before modifying:

1. Owner confirmation, risk assessment, maintenance window, and designated monitor.
2. Config backups, exact restore steps, and console/OOB paths if management is affected.
3. Positive tests (flows that must work) and negative tests (flows that must be blocked).
4. Rollback decision-maker and abort thresholds on monitoring errors.
5. Where supported, use **commit confirmed**, phased rollouts, or rule disabling prior to permanent deletion.

**Note:** disabling a rule or editing an ACL breaks **new** sessions immediately, while established sessions may persist depending on stateful tracking. Test both new connection setup and active session behavior per requirements.

### Step 5. Execute, Monitor, and Delete Once Qualified

Apply changes per approval; watch service errors, connection rates, deny logs, VPN auth, DNS, SNMP, SSH, and related automation jobs. If tests fail, roll back and record **FAILED/ROLLED_BACK** without silently erasing evidence.

A risk-appropriate lifecycle might follow:

```text
CANDIDATE
  → OWNER_CONFIRMED
  → APPROVED
  → RULE_DISABLED (with rollback)
  → OBSERVATION_WINDOW_PASSED
  → RULE_REMOVED
  → POST_CHANGE_VERIFIED
```

There is no universal “magic waiting period” guaranteeing safety: observation windows must span critical business cycles or be backed by owner sign-off and drills.

## 9. Runbook for Unused Accounts and Credentials

Network-related account revocation must address **interactive logins**, **automation**, and **lingering credentials**.

### 9.1. Individual and Contractor Accounts

1. Reconcile active personnel lists, groups/roles, and approved admin needs.
2. Check last authentication across IdP, AAA, VPN, bastion, device logs, and SIEM.
3. When staff change roles, strip unneeded **admin roles/groups** first; base accounts may stay active for regular work.
4. When accounts are invalid, disable/revoke per offboarding workflows; revoke active tokens/sessions/credentials per platform support.
5. Check local device accounts, SSH authorized keys, VPN certs, and cloud roles not synced from central IdP.
6. Confirm the account cannot establish **new sessions** and retains no rights via nested groups; log evidence and completion date.

Disabling an account in one IdP does not necessarily kill active sessions or API tokens elsewhere immediately. Evaluate session revocation, token lifetimes, federation, and independently issued credentials.

### 9.2. Service and Automation Accounts

Service accounts may run on sparse schedules or only during failovers. Safe steps:

- Identify the app/job, owner, schedule, and calling hosts/runners.
- Check scheduler, API gateway, vault, and SSH/API logs rather than relying on `last interactive login`.
- If rotating, issue a new least-privilege identity/secret, update consumers, and test jobs before revoking old credentials.
- Post-cutover, verify job success and zero requests using old credentials over an adequate window.
- Revoke old keys/tokens/certs and unneeded roles rather than leaving dual credentials active forever.

Every machine-to-machine account needs a named human/team owner. “No human logs in” never means “no owner”.

### 9.3. Break-Glass, Local, and Recovery Accounts

Emergency accounts need dedicated protection: vault storage, restricted checkout, usage logging, activity alerts, and scheduled drills. These accounts may show **zero recent logins by design**. Never apply automated age-based lockout/deletion to them.

The goal is preventing hidden backdoors while preserving recovery when IdPs, VPNs, or AAA fail. Duplicate local accounts, unowned local accounts, or those outside emergency workflows are high-priority review targets.

## 10. Practical Example: Enterprise Network Review Cycle

A fictitious enterprise runs DMZ firewalls, a management VLAN, employee VPN, SNMPv3 collectors, and DNS servers. Operations extracts configs and correlates logs, producing the list below. **Values are educational examples**, not a live environment.

| ID | Target | Observed Data | Initial Classification | Proposed Action |
|---|---|---|---|---|
| F-014 | Allow `10.90.0.0/16 → 10.20.0.1 TCP/22` | 0 hits in 120 days; subnet repurposed | Inactive, overly broad rule | Confirm owner, replace with bastion `10.90.5.10/32` if needed, test, disable old rule |
| F-019 | Allow `10.40.4.20 → 10.20.0.5 TCP/22` | 0 hits in 60 days; quarterly DR job | Likely still needed | Keep provisionally, confirm DR schedule, test safely |
| F-022 | Allow `any → 10.20.0.2 TCP/443` | Hits from LAN and regular VPN | Overly broad admin access | Narrow to bastion; check local-in and IPv6 |
| F-025 | Deny `WAN → management subnet` | 0 hits in current window | Protective rule | Keep per segmentation policy |
| U-031 | `contractor_admin` | Contract ended; VPN account still enabled | Expired access | Verify HR records, lock access, revoke credentials, audit logs |
| U-044 | `svc_config_backup` | No interactive login; monthly API calls | Active service account | Keep, verify owner, least privilege, rotation schedule |
| U-051 | `breakglass_fw` | No login in 180 days; emergency record exists | Intentional exception | Keep with controls, drills, and monitoring |

Address ranges in the table are fictitious internal examples; substitute actual managed addresses, roles, and rule names in production.

### 10.1. Handling F-014

Even with zero hits over 120 days, operations must verify:

- Did counters truly cover 120 days without resetting?
- Does a quarterly or incident-only DR path rely on it?
- Does `10.90.0.0/16` still belong to operations or was it reassigned?
- Do the new bastion path and SSH accounts work?
- Are IPv6 or secondary interfaces exposing equivalent unguarded admin paths?

Once the owner confirms only bastion `10.90.5.10` needs SSH, deploy the narrower rule, test from both the bastion and old subnet, then disable the broad rule with rollback ready. Final deletion awaits observation and business-cycle sign-off.

### 10.2. Handling U-031

For an expired contractor account, check VPN groups, device privileges, SSH keys, local accounts, and separately issued API tokens. Post-revocation, attempt a **new session** via prior paths to confirm rejection; never rely on unauthorized live-environment login probes.

If recent logins occurred after contract expiration, escalate as anomalous access under incident response while enforcing risk-appropriate containment.

### 10.3. Why Keep F-019 and U-051?

Backup policies or break-glass accounts can sit idle for months because production is stable. Deleting them solely for low activity risks failure during incident recovery. Instead, govern owners, access paths, protections, drill schedules, and next review dates; revoke via change control only if the need truly ends.

## 11. Tools and Queries for Reviews

Commands below primarily gather **read-only evidence**. Exact syntax varies by firmware/OS; require authorized viewing access and follow organizational workflows.

### 11.1. Network Devices and Firewalls

On devices supporting Cisco IOS/IOS XE syntax, reference commands include:

```text
show access-lists
show ip access-lists
show ip interface
show running-config | section access-list
show users
```

`show access-lists` may display counters, though counter meaning, reset timestamps, and hardware-offload accuracy depend on platform. `show users` shows active sessions rather than full login history. On NGFWs, export policy + hit counts + session/traffic logs and inspect local-in, NAT, and HA scopes. Never assume every platform evaluates rules top-down identically.

### 11.2. Linux: Inspecting Rulesets and Service State

```bash
# Inspect active nftables ruleset with handles for cross-referencing.
sudo nft -a list ruleset

# List listening TCP/UDP sockets on the host.
sudo ss -lntup

# Check whether a local account exists.
getent passwd svc_backup

# View SSH login events if using systemd journal and matching unit name.
sudo journalctl --utc -u ssh --since "2026-08-01" --until "2026-11-28"
```

`journalctl -u ssh` may need `-u sshd` or another log source depending on distribution. `getent passwd` does not tell whether an account was active, what privileges it holds, or from which networks it can log in. Inspect `authorized_keys`, PAM/SSSD/LDAP, groups, and auth logs without placing secret contents into reports.

### 11.3. IdP/IAM and Cloud

Export users, groups, roles, service accounts, access keys, secret metadata, and last-used records within **platform-supported retention and scope**. Some platforms retain only recent activity or log subsets of API calls; an empty `last_used` field may mean **missing data** rather than “never used”.

For security groups/NSGs, correlate:

1. Active inbound/outbound rules and referenced objects.
2. Attached workloads/ENIs/NICs.
3. Flow logs over an appropriate observation window.
4. Application maps, infra changes, and owners.
5. Higher-level org policies, NACLs, or network firewalls where present.

Unattached security groups are signals to investigate, though provisioning plans, templates, failovers, and scheduled environments must be checked.

### 11.4. Querying Candidates: Illustrative SQL Example

Suppose a **normalized, reconciled inventory** stores `rules.rule_id`, `rules.owner`, `rules.action`, `rules.last_match_utc`, and `rules.observation_start_utc`. The query below generates a review list without deleting or disabling anything:

```sql
-- SQL pseudocode: :cutoff_utc parameter supplied by system.
SELECT
    rule_id,
    owner,
    action,
    last_match_utc,
    observation_start_utc
FROM rules
WHERE action = 'allow'
  AND (
      owner IS NULL
      OR last_match_utc < :cutoff_utc
      OR last_match_utc IS NULL
  );
```

This query surfaces **candidates** only. `last_match_utc IS NULL` might indicate disabled logging, unsupported query telemetry, or unsynced data. Check window length, log completeness, and business need before deciding. You can add categories for unowned rules, expired rules, overly broad rules, and emergency flags.

### 11.5. Sample Review Record

```yaml
review_id: REV-2026-Q4-042
asset: branch-firewall-01
object_type: firewall_rule
object_id: F-014
business_owner: "Network Operations"
observation:
  window_start_utc: "2026-08-01T00:00:00Z"
  window_end_utc: "2026-11-28T00:00:00Z"
  log_sources:
    - "policy-export-2026q4"
    - "flow-logs-2026q4"
  counter_reset_verified: true
finding: "Legacy rule shows zero hits; source subnet repurposed"
proposed_action: "tighten_then_disable"
decision: "owner_review_required"
risk: high
evidence_refs:
  - "POLICY-SNAPSHOT-001"
  - "FLOW-ANALYSIS-032"
rollback_plan_ref: "CHG-2026-312"
next_review_utc: "2026-12-05T00:00:00Z"
```

This sample uses fictitious references/IDs. In production, store records under change-management standards and restrict access commensurate with data sensitivity.

## 12. Testing, Measurement, and Audit Evidence

### 12.1. Pre/Post-Change Testing

| Test Category | Expected | Evidence |
|---|---|---|
| **Retained** network flows | Apps, DNS, VPN, SNMP, and automation continue functioning | Synthetic transactions, job logs, flow/connection logs |
| **Revoked** flows | Cannot initiate new out-of-policy connections | Deny counters, firewall logs, authorized source tests |
| Valid management paths | Bastion and OOB paths function | Login/account logs, controlled sessions |
| Disabled accounts | Cannot establish new auth across related systems | IdP/AAA/VPN/API logs, session/token checks where supported |
| Revoked credentials | Old keys/tokens fail to open new sessions | Key/token audit, authorized integration tests |
| Expired temporary rules | Access gone and live config matches approved revision | Config diff, change ticket, policy snapshot |
| Post-change fault | Rollback executes per prepared playbook | Drill record and post-recovery state |

Never mistake **missing connectivity** due to routing, DNS, or stopped services for a deny rule blocking traffic as intended. Verify both ends plus rule logs/counters at enforcement points.

### 12.2. Useful Metrics

Metrics to steer a review program:

- **Owner coverage rate:** rules/accounts with confirmed owners ÷ total in-scope objects.
- **On-time review completion rate:** objects with decisions and evidence before deadline ÷ objects due.
- **Unneeded permissions revoked:** broken down by object type, risk tier, and environment.
- **Active and overdue exceptions:** separating temporary permissions from break-glass accounts.
- **Offboarding revocation latency:** time from departure to effective access removal.
- **Service errors and rollbacks from rule cleanup:** gauges dependency-check rigor.
- **Overly broad rules narrowed:** e.g., shrunk management-plane source CIDRs.

Example: if 180/200 due rules have owners, decisions, and evidence on time, on-time completion is **90%**. Yet if the remaining 20 are all management admin rules exposed to WAN, risk remains high; never report aggregate percentages alone.

### 12.3. Evidence to Retain

A complete review record contains at minimum:

1. Timestamp, configuration version, system scope, and reviewer identity.
2. Pre-change data, log sources, data retention bounds, and observation limits.
3. Findings, owner confirmations, keep/modify/revoke decisions, and rationale.
4. Approval tickets, implementer, and change schedule.
5. Config diffs, test outputs, monitoring logs, and rollback records (if triggered).
6. Post-change inventory state, next review deadline, and open exceptions.

Auditors must be able to reconstruct **why decisions were made**, not merely see a “reviewed” checkbox.

## 13. Common Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| Deleting every zero-hit rule | Breaks DR, backup, or low-frequency monitoring flows | Verify counters, observation window, and owner |
| Checking only last interactive login | Breaks automation or misses API tokens | Check non-interactive activity and credentials |
| Inventorying accounts only in IdP | Misses local device accounts and SSH keys | Cross-check AAA, devices, PAM, and cloud |
| Ignoring IPv6/NAT/HA | Rules look “unused” due to measuring wrong point | Inspect actual paths and effective policies |
| Deleting rules without backup admin paths | Self-lockout from editing configs | OOB/console, rollback, and positive/negative tests |
| Omitting owners or expirations on exceptions | Temporary access persists indefinitely | Attach tickets, expirations, and owner sign-off |
| Reporting only count of deleted rules | Incentivizes reckless deletion without risk reduction | Measure scope reduction and incident impact |
| Treating unused break-glass accounts as orphaned | Loses emergency recovery path | Govern exceptions, run drills, and keep logs |

## 14. Applied Exercises and Self-Check Questions

**Exercise 1 — Rule classification.** A rule permits TCP 443 from `0.0.0.0/0` to a firewall management IP and logged 2,000 hits in 30 days. Can it be kept simply because it is “in use”?

*Hint:* Insufficient grounds to keep as-is. This is overly broad management access. Identify legitimate sources, restrict to bastion/management VPN, inspect local-in and IPv6, and prepare tests/rollback.

**Exercise 2 — Incomplete data.** Rule R-008 shows counter = 0. The system rebooted three days ago, while a DR job runs semi-annually. Is there sufficient proof to delete it?

*Hint:* No. Counter history covers only three days, missing the DR cycle. Gather historical logs, owner confirmation, and drill/test plans first.

**Exercise 3 — Machine-to-machine account.** Account `svc_dns_sync` shows no `lastInteractiveLogin` for 180 days, yet scheduler logs show DNS sync running nightly at 02:00. How should this be handled?

*Hint:* Keep the needed function, verify owner, scope, and credentials, and test dependencies before rotating/revoking. Lack of interactive logins is normal for machine identities.

**Exercise 4 — Approval and rollback.** An engineer disabled an SSH rule after seeing 0 hits. At month-end config backup, the backup job failed. Identify gaps in impact analysis, business calendars, owner confirmation, testing, and monitoring. Propose remediation and process fixes.

**Self-check questions:**

1. How do a “zero-hit rule”, “shadowed rule”, and “overly broad rule” differ?
2. Why record when counters started counting alongside the policy version?
3. What can go wrong if a local account is deleted solely because SSO logs show no activity?
4. Which credentials and sessions must be checked after disabling an account?
5. Why must a departing employee's VPN access be revoked beyond merely removing them from an employee directory group?
6. When should an account inactive for six months still be retained?
7. What elements belong in a rollback plan for a management ACL change?
8. How do you verify a blocked connection reflects policy rather than a network outage?
9. What are the limits of the KPI “many rules deleted”? Which metrics should supplement it?
10. Why must owner catalogs and expiration dates be updated alongside technical changes?

An effective hardening program preserves **evidence of genuinely needed access**, detects excess privilege early, revokes safely, and never sacrifices recoverability. Periodic reviews of rules and accounts are therefore an engineering discipline combining change governance, identity management, and traffic analysis—not just occasional config housekeeping.
