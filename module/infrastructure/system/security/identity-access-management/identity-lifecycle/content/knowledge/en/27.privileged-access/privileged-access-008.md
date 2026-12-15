# Break-Glass Privilege in Privileged Access and the IAM Identity Lifecycle

**Break-glass privilege** is a pre-staged emergency privilege used to restore system control during severe incidents when normal access procedures fail or cannot meet recovery timelines. The name “break glass” evokes breaking glass to reach emergency gear: **used only with exceptional justification, tightly monitored, and subject to post-incident review**.

For instance, a widespread Identity Provider (IdP) outage prevents administrators from logging in via Single Sign-On (SSO). An emergency account engineered independently of the failing login path lets responders restore configuration, yet must never become an everyday admin account.

In **Identity and Access Management (IAM)**, break-glass must respect **least privilege as far as feasible**, appropriate authentication, separation of duties, credential management, time bounds, and audit trails. It connects directly to the **Joiner–Mover–Leaver (JML)** lifecycle: emergency responders change over time, emergency access must be re-verified on role changes or departure, and no residual access may linger.

## 1. How Break-Glass Privilege Differs From Everyday Administration

| Criterion | Normal Administration | Break-Glass Privilege |
| --- | --- | --- |
| Purpose | Routine operations and maintenance | Recovery or response in exceptional situations |
| Usage conditions | Duties, roles, and workflow approvals | Severe incidents and explicit activation criteria |
| Access path | IdP/SSO/PAM and standard policies | May be independent of a failing component |
| Duration | Shift-based or JIT where available | Strictly for necessary recovery window |
| Privilege | Per routine duties and scope | Sufficient to restore service, no broader than designed need |
| Monitoring | Routine audits and monitoring | High-priority alerts, live oversight, and post-use review |
| Post-use | End work session | Revoke, handle credentials, inspect changes, restore normal state |

**Do not equate break-glass with “permanent super-admin for everyone.”** An emergency mechanism may require elevated privileges, yet accounts, rights, and scope must be bounded per platform. Design balances **recovery capability during failures** against **risks of high-privilege credentials**.

## 2. Situations That May Require Break-Glass

Legitimate scenarios are typically defined in incident response and disaster recovery plans:

- **IdP/SSO outage:** admin authentication path unavailable; tenant or federation recovery needed.
- **PAM outage:** on-demand privilege system down while emergency remediation is urgent.
- **Misconfigured MFA or access policies:** all legitimate admins locked out of critical systems.
- **Severe permission misconfiguration:** no active admin remains to revert a service-breaking change.
- **Security incidents:** isolating resources, locking credentials, or restoring controls per approved plans.
- **Infrastructure recovery:** minimal admin-layer access needed to bring authentication back online.

A forgotten employee password, wanting convenience software installs, or routine support tickets **are not default grounds for break-glass**. Everyday operational needs belong on RBAC, delegated rights, Just Enough Administration (JEA), or Just-in-Time (JIT).

## 3. Threat Model: Risks of Emergency Mechanisms

| Risk | Consequence | Necessary Controls |
| --- | --- | --- |
| Break-glass credential stolen | Attacker gains high privilege | Strong storage, limited custodians, monitoring |
| Operators use it routinely | Bypasses PAM, MFA, or SoD | Emergency usage policy, alerts, post-use review |
| Account depends on failing SSO | Inaccessible when truly needed | Design and test properly independent access paths |
| Nobody knows how to activate | Slow recovery or errors | Controlled runbooks, periodic drills |
| Rights broader than recovery need | Larger damage if compromised | Split by system and recovery scope |
| Unrevoked after incident | Privilege persistence | Close sessions, rotate, reconcile state |
| No independent auditing | Cannot verify who did what | Logs/alerts outside impacted admin path |
| Custodian engineer Leaver | Ex-employee still knows access path | Hand over custodians, revoke and rotate credentials |

**Break-glass is an intentional potential weak spot to ensure resilience**, so it must be guarded by independent protection layers and realistic drills. An unmonitored high-privilege account becomes a prime target.

## 4. Reference Architecture

```mermaid
flowchart TD
    I[Incident affecting normal admin path] --> D{Meets break-glass criteria?}
    D -->|No| N[Use normal PAM/JIT process]
    D -->|Yes| A[Log incident and activation authority]
    A --> C[Retrieve credential from secure storage]
    C --> B[Log in via rehearsed emergency path]
    B --> R[Recover within task scope]
    R --> L[Independent logs and alerts]
    L --> V[Verify normal admin path restored]
    V --> X[Close sessions, revoke, and rotate credentials per policy]
    X --> P[Post-review, reconciliation, and update runbook]
```

Some platforms require emergency accounts to use specific identity types and auth mechanisms. Concrete designs depend on platform capabilities and vendor guidance; **no single break-glass recipe fits every IdP, Active Directory, cloud service, or network gear**.

**Separating emergency paths** does not mean dropping all authentication. If standard MFA depends on the failing component, select strong backup methods usable during outages and protect credentials per reviewed design.

## 5. Break-Glass Design Principles

1. **Define activation criteria:** scenarios, severity levels, approval rules, and response authority.
2. **Ensure independent availability:** identify single points of failure shared with SSO, PAM, network, and MFA.
3. **Separate accounts from everyday identities:** limit confusion, sharing, or cross-privilege grants.
4. **Minimize count and scope:** enough emergency accounts to recover, never created arbitrarily.
5. **Specially protect credentials:** use vaults or approved storage media, access controls, and tested recovery.
6. **Alert on use:** observe every login, permission change, and sensitive operation.
7. **Assign clear accountability:** business owner, technical owner, credential custodians, and contact channels.
8. **Restore clean state post-incident:** close sessions, strip elevated rights, rotate secrets, verify zero invalid access remains.
9. **Train and drill:** confirm procedures work when dependent systems genuinely fail.
10. **Review periodically:** update after architecture, staffing, or incident changes.

**Never store emergency passwords in public wikis, tickets, chat groups, or deployment scripts.** Runbooks may reference where credentials are retrieved under control without printing plaintext credentials.

## 6. Activation Conditions and Approvals

Policies can define severity tiers and approvers. Example:

| Condition | Action |
| --- | --- |
| IdP unavailable while another standard admin path works | Prefer working standard admin path |
| Critical admin system loses all valid access paths | Evaluate activation per incident runbook |
| Risk of data loss or severe service disruption | Activate under defined authority |
| Approver unreachable | Apply pre-defined emergency rules, never improvise |
| Normal admin path restored | Stop break-glass, switch back to standard PAM/SSO |

During network/system outages, workflows may need **out-of-band approvals** or pre-authorized delegations. Never require accessing the very broken IdP/PAM to approve emergency accounts.

Some environments use **dual control**: two independent people authorize credential retrieval or special actions. Assess continuity even if one staff member is unavailable. Organizations must specify responder counts and approval levels rather than assuming fixed numbers for all incidents.

## 7. Protecting Credentials and Custodians

Break-glass accounts can hold major privileges, so credential custody must be engineered as a sensitive security asset.

- **Inventory:** account ID, tenant/system, privilege scope, owner, custodians, and status.
- **Storage:** protect via vaults or approved media/mechanisms; restrict retrieval access.
- **Access control:** limit who can fetch credentials, managed via JML.
- **Recovery:** provide ways to retrieve details when everyday logins fail.
- **Rotation:** change credentials after use or suspected exposure while preserving availability.
- **Testing:** test retrieval and login procedures without leaking secrets to logs.
- **Evidence:** log timestamps, reasons, who received and used rights, and session closure outcomes.

**Never share emergency accounts untraceably** when individual attribution options exist. When a platform forces one shared emergency account, compensate with retrieval controls, incident IDs, session logs, and independent monitoring.

If a credential custodian becomes a Leaver, **changing the assignee does not invalidate old credentials**. Handle storage media, vault rights, and rotate credentials whenever ex-staff might know the secret.

## 8. Relationship With MFA and Conditional Access

Strong MFA is normally vital for special privileges. However, an emergency path may need to bypass **a condition dependent on the failing service** to guarantee recovery.

Handle this through **bounded, pre-approved exception design**, never by “disabling MFA tenant-wide.”

For example, standard conditional access applies to normal admins, while break-glass accounts use a dedicated emergency login path with special monitoring and periodic audits. Exact technical settings depend on the platform.

**“Exempt from one policy” does not mean “exempt from all controls.”** Apply compensating layers: credential custody, access conditions, event monitoring, scope limits, and post-use cleanup.

## 9. Break-Glass With JEA, JIT, and Least Privilege

| Mechanism | Purpose | During Emergencies |
| --- | --- | --- |
| **Least privilege** | Grant only needed rights | Choose rights sufficient for recovery rather than unneeded superpowers |
| **Just Enough Administration (JEA)** | Bound operations/commands | If admin plane still works, prefer restricted endpoints |
| **Just-in-Time (JIT)** | Time-bound activation | Use when PAM/JIT remains available |
| **Break-glass** | Emergency path when normal tools break/lag | Use only after verifying activation criteria |
| **Separation of Duties (SoD)** | Separate conflicting rights | Maintain independent approvals/post-reviews where feasible |

**Break-glass does not replace JIT/PAM.** It is a fallback for abnormal events. Once systems stabilize, return to on-demand, time-bound, scoped privileges.

In some incidents, emergency rights must be broad enough to fix misconfigured policies. Thus **restricting to a single command is not always possible**; document rationale, assess risk, and scale monitoring accordingly.

## 10. Scenario: IdP/SSO Outage

Suppose an enterprise uses a cloud IdP for apps and admin portals. A config update locks all administrators out.

Illustrative response flow:

1. **Triage:** verify failure stems from IdP/SSO or policy, not an individual account error.
2. **Incident:** open incident, define scope, severity, and coordinator.
3. **Decision:** confirm normal recovery paths fail; verify break-glass criteria.
4. **Retrieve:** fetch credential via protected workflow outside the affected admin plane.
5. **Authenticate:** use emergency account on the exact tenant via rehearsed method.
6. **Recover:** fix the broken setting without making arbitrary changes to unrelated policies.
7. **Verify:** standard admins can log in again via IdP/SSO under standard security rules.
8. **Close:** stop break-glass, handle sessions/credentials, reconcile all changes.
9. **Review:** identify root cause, improve testing, approvals, and alerts.

Without logging who used the account, when, and what changed, security cannot distinguish **valid recovery** from **privilege abuse**.

## 11. Break-Glass for Active Directory, Infrastructure, and Cloud

Platforms offer different recovery mechanisms:

- **Active Directory Domain Services:** address domain admin accounts, domain controller recovery, and admin workstation security. Never use domain admin as an everyday service account.
- **Cloud IdP or tenant:** may need emergency accounts isolated from broken federation/conditional access per supported design.
- **Networks, hypervisors, databases:** may carry local administrators or recovery identities stored separately.
- **Kubernetes, CI/CD platforms:** govern cluster admin rights, recovery methods, and workload identity paths.
- **Vault/PAM:** maintain recovery plans when the credential store or privilege service itself goes down.

Never reuse the same **shared account and password** across all systems. Cross-platform credential reuse magnifies blast radius if one system is breached.

## 12. Joiner–Mover–Leaver Lifecycle for Authorized Activators

### Joiner — Designating Responders

Not every new employee should access break-glass credentials. Adding responders requires identity verification, training, approval, duty separation, and system scoping.

Responder rosters and contact channels can be prepared beforehand. **Being authorized for incident response does not mean holding standing emergency admin rights in daily work sessions.**

### Mover — Responsibility Changes

When engineers transfer departments, evaluate whether they still need access to vaults, secret media, restricted runbooks, or break-glass approver groups.

Updating `department` in HRIS or IdP groups may fall short: **previously viewed or copied credentials do not self-expire**. Review secret-store rights, out-of-band channels, and credential rotation per risk.

### Leaver — Revoking All Emergency Paths

When a custodian separates, you must:

1. Revoke access to credentials/vaults, hardware tokens, or physical safes.
2. Remove obsolete emergency approver rights and contacts.
3. Rotate or replace secrets the individual may have known.
4. Review active admin sessions and valid tokens.
5. Replace responder staffing and test remaining usage controls.
6. Save revocation evidence and reconcile target entitlements.

**Disabling a Leaver's SSO account does not prove they cannot use break-glass**, especially when emergency credentials operate independently of SSO.

## 13. Service Accounts and Workloads Should Not Borrow Break-Glass

Automated jobs may fail when IdP or PAM goes down, yet **never hand break-glass credentials to workloads to keep automation running**. That turns emergency accounts into long-lived admin keys prone to leaking in pipelines, scripts, or logs.

Machine-to-machine integrations should use **dedicated service identities, workload federation, or managed credentials** with appropriate owners, scopes, expirations, and revocation.

When a service account needs recovery, responders can use emergency rights to **fix config or re-issue least-privilege credentials**, then return the workload to standard authentication. Never let scheduled jobs run routinely on break-glass rights.

## 14. Handling Surviving Sessions, Tokens, and Residual Rights Post-Use

Ending an emergency login does not mean all side effects are cleared:

| Item | What to Check |
| --- | --- |
| **Admin sessions** | Terminated or invalidated per platform capabilities? |
| **Refresh/access tokens** | Are any incident-issued tokens still valid? |
| **Roles/groups/ACLs** | Were any temporary or direct assignments left behind? |
| **API keys and secrets** | Were new credentials minted during recovery? |
| **Policy exceptions** | Were any control-bypass rules left unreverted? |
| **Local accounts** | Were any secondary recovery accounts left unmanaged? |
| **Audit/monitoring** | Were there logging gaps or silenced alerts? |

Self-contained tokens may stay valid until expiry unless APIs support state checks or instant revocation. **Changing a break-glass password alone does not necessarily kill all issued sessions/tokens.** Act per platform capability and confirm via access-denial tests.

## 15. Independent Monitoring and Auditing

Any break-glass usage must trigger high-priority alerts. Proper monitoring tracks:

- Successful and failed logins using emergency accounts.
- Credential retrievals from vaults or out-of-band workflows.
- Timestamps, connection sources, and target systems.
- Changes to accounts, roles, groups, keys, policies, or security configs.
- Token/secret creation and permission edits during recovery.
- Session closures, credential rotations, and exception handling.
- Diffs between pre- and post-incident states.

Logs should bind **incident IDs** and accountable individuals where possible, ensure integrity, and reside outside the emergency user's easy edit/delete reach. Never write plaintext passwords, recovery codes, tokens, cookies, or private keys into logs/tickets.

**Alerting cannot wait until after the incident ends to be turned on.** Design monitoring paths to survive or recover when parts of IAM fail.

## 16. Testing and Drilling Break-Glass

An emergency account only matters if it **works when needed**. Drills should cover positive and negative scenarios:

| Scenario | Expectation |
| --- | --- |
| Primary IdP/SSO unavailable | Emergency path remains accessible as designed |
| Unauthorized user | Cannot retrieve credentials |
| Emergency account login outside incident | Triggers alert and investigation |
| Credential custodian Mover/Leaver | Loses retrieval rights or old credential invalidated |
| Break-glass used within scope | Can recover target system |
| Out-of-scope use | Blocked if platform supports; at minimum detected and handled |
| Post-recovery | Sessions, tokens, exceptions, and temporary rights cleared |
| Process relies on absent individual | Valid continuity fallback exists |
| Primary monitoring fails | Fallback evidence preservation and forwarding plan exists |

**Drills do not mean disrupting production.** Use test environments, restricted scopes, or approved test plans. If testing on production, apply change control and non-disruptive actions.

## 17. Break-Glass Operations Runbook

A runbook must be clear under high pressure without containing secrets:

1. **Trigger:** which conditions authorize break-glass?
2. **Scope:** which systems, tenants, incident types, and recovery rights?
3. **Authority:** who activates, who approves, who monitors?
4. **Secure retrieval:** where to fetch credentials under access control, without printing secrets in docs.
5. **Authentication:** how to reach the rehearsed fallback login path.
6. **Allowed actions:** minimal recovery operations permitted.
7. **Recordkeeping:** incident ID, operator, timestamps, and change evidence.
8. **Exit:** criteria to stop use and restore normal admin paths.
9. **Cleanup:** close sessions, rotate, revoke rights, restore policies, reconcile.
10. **Post-incident review:** root cause analysis, controls, and improvements.

Keep protected, accessible offline/backup copies of runbooks in case wikis or ticketing systems go down. Yet **runbook access does not imply permission to read emergency credentials**.

## 18. Metrics for Evaluating Control Quality

Metrics to track:

- **Break-glass usage frequency:** activations outside test schedules.
- **Unauthorized-use alerts:** logins lacking valid incident bindings.
- **Recovery availability:** percentage of drills proving fallback paths work.
- **Time to revoke emergency access:** time to clear sessions/credentials post-incident.
- **Credential custody coverage:** share of accounts with verified owners and protection workflows.
- **Post-use review completion:** share of uses completing post-review.
- **JML custody drift:** Movers/Leavers retaining retrieval access.
- **Residual privileged entitlement count:** un-reverted roles, ACLs, or policy exceptions.
- **Detection latency:** delay from break-glass login to alert.
- **Runbook test freshness:** time since last successful drill.

Interpret metrics in context. **Low break-glass usage is not automatically good** if the mechanism was never drilled and nobody knows whether it still works.

## 19. Self-Check Questions

**Scenario A:** Staff need to restart a service while PAM works normally. Should they use break-glass to go faster? **No.** Use JEA/JIT or delegated permissions through normal workflows.

**Scenario B:** Break-glass accounts log in via the very IdP that breaks. Is this sound? **Poorly meets contingency goals** without a properly independent authentication path.

**Scenario C:** A departed engineer had SSO disabled yet knew the emergency password. Is Leaver complete? **Not necessarily.** Handle independent credentials and retrieval rights.

**Scenario D:** An emergency account was used without an incident ID or audit. Acceptable? **No.** Investigate, preserve evidence, and fix controls.

**Scenario E:** Account password changed post-incident while access tokens and admin sessions keep working. Is revocation done? **No.** Handle sessions/tokens per platform and verify.

**Scenario F:** A CI/CD job asks to store break-glass credentials to keep deploying if workload federation fails. Appropriate? **No.** Build dedicated workload recovery instead of using emergency accounts for routine jobs.

## Key Takeaways

**Break-glass privilege** is **pre-staged emergency privilege with activation conditions, retrieval controls, monitoring, and post-use review** to restore systems when normal admin paths fail. It is never a convenient daily admin account nor a permanent security bypass. In **IAM Joiner–Mover–Leaver**, govern custodians, credentials, sessions/tokens, roles, and policy exceptions; coordinate **IdP/SSO, PAM/JIT, SCIM, RBAC/ABAC, service identities, auditing, and reconciliation** so emergency rights stay **ready when needed** without leaving **residual access post-incident**.
