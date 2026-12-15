# AAA for Network Devices: Authentication, Authorization, and Accounting

When managing routers, switches, firewalls, VPN gateways, wireless controllers, or security appliances, a strong SSH password alone is not enough. An organization needs to know **who accessed the device**, **what they are permitted to do**, and **which actions they performed**. These three questions form the **AAA model: Authentication, Authorization, and Accounting**, a vital hardening layer for the network device *management plane*.

This lesson focuses on AAA for **human administrators and automated device-management services** within the scope of network security, segmentation, firewalls, VPNs, IDS/IPS, and infrastructure monitoring. User network access AAA via 802.1X is related, but must be distinguished from AAA for SSH/console sessions or device management APIs.

## 1. Three Components of AAA

| Component | Control Question | Common Mechanisms | Example |
| --- | --- | --- | --- |
| **Authentication** | Is the claimed identity verified? | Username/password, SSH keys, certificates, MFA integrated via identity systems | An admin logs into a switch over SSH; the system verifies the account and additional auth factor. |
| **Authorization** | Is that identity permitted to enter this mode or perform this action? | Roles/privileges, groups, policies, per-call command checks | NOC staff may view port status but cannot edit firewall configurations. |
| **Accounting** | Who did what, when, on which device, and with what outcome? | Session and command logs, AAA accounting, syslog, audit trails | The system records session start time, target device, and config-modifying commands. |

These three steps are closely linked yet serve distinct purposes. An **authenticated** user is not necessarily **authorized** to run a command. Even an authorized command must be **logged** for incident investigation and auditing. Accounting shows actions were recorded; by itself, it does not prevent unauthorized actions.

Example: account `noc-readonly` validly logs into switch `SW-CORE-01`. AAA authenticates the account, assigns a read-only role, denies a VLAN configuration command, and logs the denial event. Denying the command is **authorization**; recording the event is **accounting**.

## 2. AAA Architecture on the Management Network

```mermaid
flowchart LR
    U[Administrators / Automation Systems] -->|SSH / Management API| D[Router / Switch / Firewall]
    D -->|Authentication request| S[(AAA server / cluster)]
    S -->|Verify identity / MFA / groups| I[(Identity provider)]
    S -->|Auth result and privileges| D
    D -->|Authorization check| S
    D -->|Session / command accounting| S
    D -->|Supplemental syslog / audit| L[(SIEM / log store)]
    S -->|Forward logs| L
```

Components to distinguish:

- **AAA client / Network Access Server (NAS):** The network device enforcing access control; in device administration, routers/switches/firewalls act as clients to the AAA server.
- **AAA server:** A TACACS+ or RADIUS server enforcing policy and optionally communicating with LDAP, Active Directory, an IdP, or an MFA platform depending on the product.
- **Identity system:** Manages accounts, groups, personnel lifecycle, and authentication conditions. Do not assume every AAA protocol supports MFA directly in the same manner.
- **Audit/SIEM system:** Collects logs from both devices and AAA servers for cross-checking if one source loses logs or is compromised.

Typical login flow: (1) an admin connects over SSH from the management network; (2) the device forwards the auth request to AAA; (3) the server verifies identity and, if configured, prompts for MFA; (4) the device starts a session with granted privileges; (5) actions are authorized and logged; (6) upon exit, session termination is recorded.

**Critical point:** The device must genuinely enforce the authorization result rather than just displaying roles in an AAA UI and assuming control exists. Per-command checking also depends on device OS and protocol support.

## 3. TACACS+ vs. RADIUS: Which Protocol to Use?

| Criterion | TACACS+ | RADIUS |
| --- | --- | --- |
| Common use case | AAA for network device administrators | Network access, VPN, Wi-Fi/802.1X; some devices also support it for admin AAA |
| Common transport | TCP, port 49 | UDP 1812 for authn/authz and UDP 1813 for accounting; TLS protection (RadSec) available where supported |
| Service model | Separate message types for authentication, authorization, and accounting | Authorization tied to Access-Request/Access-Accept exchanges and returned attributes; accounting via separate messages |
| CLI command authorization | Often well-suited for per-command authorization when supported by device | Commonly uses role/privilege attributes; per-command control is vendor-dependent and should not be assumed |
| Data protection | Traditional TACACS+ obfuscates parts of packets but **does not provide strong encryption/authentication like TLS** | Traditional RADIUS/UDP has security limits; requires a protected management network and secure transport where supported |
| Operational choice | Often chosen for CLI management needing granular audit/authorization | Appropriate when RADIUS infrastructure exists and devices support required admin policies |

**TACACS+** per RFC 8907 fits per-command authorization models, though actual command-checking support and logging detail depend on device hardware, OS version, AAA server, and config. Traditional TACACS+ relies on shared-secret obfuscation and **cannot replace a modern end-to-end secure channel**. Keep TACACS+ traffic inside an isolated management network and add architectural transport protection—such as IPsec—when traversing untrusted zones.

**RADIUS** per RFC 2865/2866 is widespread for access authentication. Never assume traditional RADIUS/UDP shared secrets sufficiently resist eavesdropping, spoofing, or tampering on untrusted networks. RadSec (RADIUS over TLS, RFC 6614) can add transport protection in supported environments. Always verify server compatibility, firmware, cryptographic policy, and fallback options before deployment.

**Do not confuse two scenarios:**

- *Administering a switch via SSH:* an admin logs in to view/modify config; AAA authenticates the admin account and restricts commands.
- *A user plugging a laptop into an 802.1X switch port:* the switch acts as an authenticator forwarding EAP exchanges over RADIUS to decide network access; that is network access control (NAC), not automatically switch CLI administration authorization.

## 4. Authorization Policy: Least Privilege and Separation of Duties

**RBAC (role-based access control)** design starts from the tasks a role must perform, not from whichever account group makes granting `admin` easiest.

| Example Role | Appropriate Permissions | Required Limits |
| --- | --- | --- |
| `noc-viewer` | View interface status, routes, and permitted ops logs | No config edits, no viewing secrets, no device reboots |
| `network-operator` | Limited operational commands per runbook | Cannot alter AAA, management ACLs, or core routing policy without approval |
| `network-admin` | Modify device configuration within assigned scope | Cannot disable auditing, elevate own privileges, or delete evidence by default |
| `security-admin` | Manage security policies, permissions, and event review | Separated from self-approving changes and log-store admin where feasible |
| `automation-bot` | Only API/CLI actions needed for automated tasks | Dedicated machine identity, no human account reuse, rotated secrets, scoped rights |
| `break-glass-admin` | Emergency recovery rights when central AAA is down | Securely vaulted, monitored, periodically tested, logged and rotated/revoked after use |

Policies should enforce **least privilege**, **separation of duties**, device/zone scoping, time windows when needed, and change approvals. Exact command filtering can be nuanced in practice: an allowed view command might expose secrets, and the same config command can have different impacts depending on context. Test on the **actual OS version and CLI mode**.

Never share one `admin` account across the entire team. Individual accounts enable personal attribution; when automation accesses devices, use dedicated service identities so human and machine actions do not blur. For management APIs (RESTCONF/NETCONF/vendor APIs), verify the server enforces authorization per operation; CLI command limits do not automatically translate equivalently to APIs.

## 5. Hardening AAA Flows and the Management Plane

### 5.1. Restricting Access Paths

- Place management interfaces on a **management VLAN/VRF** or separate out-of-band (OOB) network controlled by ACLs/firewalls. Only bastions/jump hosts, automation systems, and approved admin hosts may connect.
- Use **SSH with securely supported algorithms and keys** and HTTPS/TLS for web/API management; disable Telnet and redundant management services. Do not relax access just because AAA packets are protected: AAA does not encrypt the CLI session itself.
- Enforce MFA for admin sessions via IdP, AAA server, bastion, or vendor-verified mechanisms. Verify MFA coverage across SSH, web, console/OOB, APIs, or automation paths per policy.
- Deploy at least two AAA servers across appropriate fault domains; test routing, ACLs, DNS if used, source VRFs, and timeouts. Place AAA servers in a trusted zone, permitting only registered devices to connect.
- Protect shared secrets/credentials in a secret vault with restricted read access and rotation plans. Never embed real secrets in documentation, tickets, or repositories.

### 5.2. Distinguishing Authentication Rejection from Service Outage

A common security flaw involves **fallback to local accounts**. Distinguish carefully:

- **AAA server reachable and returns reject:** the identity or policy was explicitly denied; *never* fall back to local auth to bypass that rejection.
- **AAA server unreachable / system error:** if policy allows, the device may try a local emergency account under controlled constraints; exact behavior depends on method lists and vendor.
- **Server allows login but grants no proper privileges:** avoid automatically escalating privileges or granting full CLI access.
- **Accounting interrupted:** whether to allow operations to proceed or block them requires system-specific risk assessment; either way, raise alerts and keep supplemental logs. Do not assume every device halts sessions when accounting fails.

Local fallback easily becomes a backdoor if emergency credentials are widely known or trigger under the wrong conditions. Emergency accounts must be stored separately, never used daily, governed by strict procedures, and **must not inadvertently bypass explicit rejections**. Test console/OOB recovery where possible so policy changes do not lock out devices.

### 5.3. Log Integrity

Accounting can capture `start`, `stop`, config changes, CLI commands, and denied records, though **event-type support varies by platform**. Test empirically. At minimum capture: `event_time_utc`, `device_id`, `source_ip`, `username` or service principal, `session_id`, SSH/console/API channel, action class, authorization decision, execution outcome (if available), request/command ID, and log source.

Synchronize clocks with NTP or a trusted time service, monitor drift, ship logs to a central SIEM, restrict edit/delete permissions, and retain logs from **both AAA servers and devices**. On-device logs can vanish upon reset or erasure by high-privilege actors; an independent observation source is essential. Avoid writing passwords, tokens, or secret contents into command logs or operational events.

## 6. Vendor-Neutral Logical Policy Template

The example below is **pseudo-configuration for policy design**, not syntax to paste directly into Cisco IOS, Junos, FortiOS, or any OS:

```yaml
management_plane:
  allowed_sources: ["jump-host-subnet", "automation-subnet"]
  protocols: ["ssh", "https"]
  reject_telnet: true
  aaa:
    authentication:
      primary: ["tacacs-a", "tacacs-b"]
      require_mfa_for_humans: true
      on_explicit_reject: "deny"
      on_all_servers_unreachable: "documented-break-glass-only"
    authorization:
      default_role: "deny"
      exec_policy: "role-by-device-scope"
      command_policy: "per-command-where-supported"
    accounting:
      sessions: "central-aaa-and-device-syslog"
      commands: "all-security-relevant-supported-actions"
      forward_to: "central-audit-collector"
```

This policy map must be translated into exact syntax for each firmware and device family. For instance, a device supporting TACACS+ authentication without command authorization must be mitigated using restricted local roles and other controls; never assume a pseudo-config guarantees per-command enforcement.

Safe deployment process:

1. **Inventory** device types, firmware, management protocols, operations groups, and AAA/authz/accounting support.
2. **Design roles** and permission matrices; separate daily ops, automation, and emergency access.
3. **Stand up AAA servers** with redundancy, time sync, identity directories, and MFA policies; generate shared secrets via a secret manager.
4. **Protect communication paths** to AAA over the management VRF/ACL, verify NAS identities, and restrict allowed client requests.
5. **Pilot on one device with console/OOB recovery**, keeping an active management session open; enable authentication, session authorization, command authorization, and accounting incrementally.
6. **Test each role's permissions** with both allowed and prohibited actions across SSH and API/web where present.
7. **Test failure modes:** server timeout, explicit reject, single-node loss, full-cluster outage, accounting unavailable, MFA failure, and OOB paths.
8. **Roll out in waves**, collect logs, monitor login/authorization errors during a burn-in period, and keep platform-specific rollback steps ready.

## 7. Illustrative Scenario: NOC Denied ACL Changes

Suppose `SW-DIST-02` is a switch in a segmented zone; account `linh.noc` holds the `noc-viewer` role. At `2026-11-28T03:15:10Z`, the administrator logs in via the jump host. Illustrative events:

| UTC Time | Event | Expected Outcome |
| --- | --- | --- |
| `03:15:10` | `linh.noc` connects via SSH, MFA succeeds | Authentication **allow**; session-open logged. |
| `03:15:14` | Requests interface status | Authorization **allow**; non-sensitive data shown per role. |
| `03:15:21` | Attempts ACL configuration outside role | Authorization **deny**; ACL unchanged; denied command logged if platform supports it. |
| `03:16:03` | Session ends | Accounting logs session close and duration details. |

Example normalized audit event (fictitious data):

```json
{
  "event_time_utc": "2026-11-28T03:15:21Z",
  "device_id": "SW-DIST-02",
  "source_ip": "192.0.2.25",
  "username": "linh.noc",
  "session_id": "ssh-8821",
  "channel": "ssh-cli",
  "action_class": "acl-modification",
  "authorization_decision": "deny",
  "reason": "role-noc-viewer"
}
```

The log shows an ACL modification request was **blocked** at the authorization layer. It does not by itself prove malicious intent: it could be human error, a scripted command, or a compromised account. If another log shows the ACL actually changed, check for another management path, another account, or a policy enforcement bug.

## 8. Mandatory Pre-Acceptance Test Suite

| Test | Expected | Sign of Misconfiguration |
| --- | --- | --- |
| Valid user, right role | Login succeeds with exact privilege scope | Logs in but lands in default superuser |
| Wrong password/MFA | Denied and logged | Bypasses MFA via an unpermitted path |
| Locked/revoked user | Cannot open new management session | Former staff member can still log in |
| Out-of-scope command | Blocked, device unchanged | Read-only role executes config commands |
| Server A down, B alive | Continues per redundancy policy | Single node loss breaks all administration |
| All AAA servers unreachable | Only approved break-glass method applies | All legacy local users automatically get admin |
| AAA returns explicit reject | Denied; no fallback to local auth | Local password succeeds despite server rejection |
| Accounting disrupted | Raises alert, fallback logging, follows policy | Silent failure, prolonged audit blind spot |
| CLI and API paths | Consistent policy enforced on each channel | CLI blocks action while API still allows it |
| Clock/path skew | Alert triggered, issue diagnosable | Logs cannot correlate or show wrong timestamps |

After each test, check **device state and logs on both sides**. An AAA server logging `deny` means little if the device executed the command; conversely, a device denying a command with no server record may mean local role fallback or misconfigured logging.

## 9. Common Failures and Safe Troubleshooting

| Symptom | Cause Categories to Check | Safe Verification |
| --- | --- | --- |
| All admin logins fail | AAA server unreachable, wrong VRF/source IP, ACL, shared secret, cert/TLS, clock | Check connectivity from management VRF, AAA server logs, and device logs; recover via OOB if needed |
| Single user fails | Locked account, wrong group/role, MFA failure, policy denial | Cross-check event ID, authn outcome, and directory state |
| Login succeeds but cannot enter exec mode | Exec/role-mapping authorization error | Inspect returned attributes and role policy on exact firmware |
| Can view but cannot configure | Command authz deny or wrong privilege mapping | Compare permitted/prohibited commands and authz logs by timestamp |
| Missing command accounting | Accounting type not enabled, unsupported on device, collector failure | Run safe test command and check AAA/SIEM events |
| Device unexpectedly uses local auth | Timeout, broken route to AAA, wrong fallback policy | Inspect logs for timeout/reject flags and chosen AAA method |
| Logs fail to correlate | Clock skew, timezone mismatch, NAT/proxy, missing session ID | Normalize to UTC, match session/request IDs and actual paths |

When troubleshooting, avoid widening roles globally or disabling AAA just to log in quickly. Prefer OOB access, policy inspection, and single-device rollback; afterward, review emergency account usage and anomalous logs.

## 10. Residual Threats and Limitations of AAA

- **AAA server or IdP compromise:** can enable unauthorized logins or improper privilege grants. Enforce separate AAA admin rights, MFA, patching, policy-change monitoring, and independent log protection.
- **Session or management-workstation hijacking:** AAA does not replace workstation/jump-host hardening; tokens, SSH keys, or active sessions can be abused.
- **Over-privileged service accounts:** automation cannot easily use interactive MFA; use machine identities, short-lived or rotated credentials, device/command scoping, and action auditing.
- **Firmware flaws or paths bypassing AAA:** can bypass AAA checks altogether. Lock down management ports, disable legacy protocols, inventory local accounts, patch OS firmware, and verify API permissions.
- **Missing or tampered logs:** accounting does not guarantee all actions are captured if devices disconnect, are compromised, or omit unsupported actions. Use central syslog and config-diff reconciliation.
- **Device lockout risk:** central AAA depends on connectivity and servers; maintain redundant clusters, OOB paths, and tested break-glass procedures.

AAA delivers **identity and action control**; overall infrastructure security still demands segmentation, management ACLs, firewalls, IDS/IPS, traffic visibility, patching, and configuration management. Never consider a device hardened merely because TACACS+ or RADIUS is enabled.

## 11. Practical Deployment Checklist

- [ ] Permit management only from management VRF/VLAN/OOB or controlled jump hosts.
- [ ] Use properly configured SSH/HTTPS; disable Telnet and redundant management services.
- [ ] Individual admin accounts with appropriate MFA; eliminate everyday shared accounts.
- [ ] Roles designed by job function with limited privileges; verified across CLI, API, and web if present.
- [ ] Redundant AAA servers and paths; client/NAS entries and shared secrets securely managed.
- [ ] Explicit rejections never fall back to local accounts to bypass policy.
- [ ] Break-glass credentials vaulted, monitored, rehearsed, with post-use rotation/revocation workflows.
- [ ] Session accounting, sensitive action logs, and denied logs verified; independent collector in place.
- [ ] Synchronized clocks; logs include device, identity, session, source, outcome, and UTC timestamp.
- [ ] Tested server outage, authorization failures, log loss, MFA failures, and OOB recovery.
- [ ] Rollback plan, change control, and periodic reviews of groups/privileges and firmware.

**Operational principle:** AAA is effective when every management access is authenticated, execution rights match job duties, and actions remain auditable. Test failure and recovery paths so controls remain resilient during infrastructure disruptions.

## References

- [RFC 8907 — The TACACS+ Protocol](https://datatracker.ietf.org/doc/html/rfc8907): the TACACS+ protocol covering authentication, authorization, and accounting services.
- [RFC 2865 — Remote Authentication Dial In User Service (RADIUS)](https://datatracker.ietf.org/doc/html/rfc2865): RADIUS authentication/authorization exchanges and attributes.
- [RFC 2866 — RADIUS Accounting](https://datatracker.ietf.org/doc/html/rfc2866): recording RADIUS accounting events.
- [RFC 6614 — Transport Layer Security (TLS) Encryption for RADIUS](https://datatracker.ietf.org/doc/html/rfc6614): transporting RADIUS over TLS in supported deployments.
- [RFC 3748 — Extensible Authentication Protocol (EAP)](https://datatracker.ietf.org/doc/html/rfc3748): the EAP framework used in many network access authentication systems.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): AC (access control), IA (identification and authentication), and AU (audit and accountability) control families.
