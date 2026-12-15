# Recovering Administrative Access Through a Controlled Procedure

Losing Keycloak administrative access is an identity control-plane incident: an organization's applications may still log users in normally, yet administrators cannot edit configurations, lock accounts, or handle another incident. Recovering administrative access must therefore satisfy two goals simultaneously: regaining operational control and proving the recipient of privileges is authorized. One successful login with a high-privilege account is insufficient to conclude safe recovery.

This lesson presents a workflow for a centralized identity management platform, applying to the Admin Console, Admin REST API, realm admin accounts, `master` accounts, MFA, and external identity providers. The workflow is independent of the programming language of applications using Keycloak.

## 1. Understanding the Exact Type of Lost Access

Distinguish four issues that often exhibit similar symptoms:

| Symptom | Cause Group to Check | Initial Direction |
|---|---|---|
| Admin page fails to load; DNS, TLS, or proxy error | Access path, certificates, load balancer, hostname config | Fix approved administrative path; do not alter identities or roles yet |
| Login fails before establishing a session | Lost MFA, disabled account, brute-force lockout, IdP or federation failure | Verify account status and authentication cause |
| Login succeeds, but operations are denied | Roles, group mappings, fine-grained admin permissions, or wrong realm | Check effective permissions in the exact scope |
| No valid administrative identity remains | Accidental admin deletion, sweeping permission change, lost fallback credentials | Activate privileged recovery procedure |

A `403` error is not proof that a password must be reset. An IdP redirect loop does not mean the database lost accounts. Immediately creating a new administrator can mask the real fault and introduce an uncontrolled access path.

Determine affected scope as well:

- One person lost an MFA device while colleagues can still administer.
- One tenant lost administration of its own realm.
- All administrators depend on the same failing IdP or federation service.
- System-wide administration from `master` is no longer available.
- Signs indicate an attacker altered administrative identities.

An incident in one realm does not automatically authorize granting system-wide privileges. `master` holds special significance in Keycloak administration; privileges granted there must be treated as broad-impact changes.

## 2. Non-Negotiable Principles

### 2.1. Recovery Authorization Needs an Independent Trust Source

If Keycloak itself has lost administrative authentication capability, a login session to that system cannot serve as the sole proof to approve recovery. Organizations need a pre-established alternative verification source: on-call roster, in-person verification, emergency communication channel, or a privileged access management system with an appropriate trust domain.

A chat message saying “I am the admin, please reset MFA” is insufficient, even with the right display name and avatar. An attacker could compromise that person's mailbox, device, or chat account.

### 2.2. Temporary Privileges Must Have an Owner and Revocation Deadline

Every identity granted for recovery must be tied to an incident ID, recipient, approver, permission scope, and expiration deadline. If the chosen mechanism does not auto-expire, that deadline must be enforced via a verifiable task or a mandatory revocation step in the runbook.

Renaming an account to `temporary-admin` does not make it auto-expire. Writing an expiration time in a ticket does not automatically revoke roles, sessions, or credentials.

### 2.3. Choose the Least-Privileged Recovery Path Sufficient for the Cause

Prefer using a still-active administrator to repair an account before using an emergency account. Prefer a pre-tested emergency account before creating a new privileged identity. Use offline recovery mechanisms only when lighter paths are unavailable or no longer trustworthy.

Do not directly edit database tables to assign roles or insert credentials. Such edits can corrupt relational integrity, bypass product controls, and erase change explainability.

### 2.4. When Intrusion Is Suspected, “Regaining Access” Is Not “Regaining Trust”

An attacker may still hold sessions, tokens, client secrets, group permissions, or a secondary admin identity. The procedure must inspect those persistence paths. Changing only the locked-out administrator's password does not prove the attacker is gone.

## 3. Pre-Incident Preparation

A controlled procedure must be built while the system is healthy.

### 3.1. Role Assignment

| Role | Responsibility |
|---|---|
| Incident commander | Determines scope, priority, and criteria to escalate to stronger recovery paths |
| Verifier and approver | Confirms recipient identity, business justification, and time limit |
| Operator | Executes approved technical steps |
| Reviewer | Cross-checks results, permission scope, and revocation of temporary access |

One person may wear multiple hats in small organizations, yet creating or using high-privilege administrators should have independent review. On-call emergency rules must state clearly when action may proceed first and who reviews afterward; never leave responders improvising exceptions mid-incident.

### 3.2. Emergency Account Design

A break-glass account is a backup identity used when routine administrative flows are unavailable. A sound design typically includes:

- No sole dependency on the IdP or user federation protecting daily logins.
- Separate, strong credentials stored in a secret vault with audited retrieval.
- MFA if supported by the flow and account type; recovery material stored independently from daily devices.
- Access restricted strictly to permitted administrative network paths.
- Alerting on every use, tied to an incident or drill.
- Periodic testing, including verifying on-call staff can retrieve credentials when SSO or dependent stores are degraded.

Do not create a local “just in case” account and leave its password in shared docs. An always-active, unmonitored backup account becomes the easiest takeover path.

If the organization selects a service identity for part of the workflow, explicitly define how its keys or secrets are authenticated and stored. Human user MFA does not automatically apply to client authentication flows. Service identities must also have bounded permissions, lifetimes, and auditing.

### 3.3. Preparing a Runbook for the Deployed Version

The runbook must specify:

- Current Keycloak version, distribution, and deployment method.
- Relevant realms, clusters, and database domains.
- Where to obtain confirmed compatible admin tools and operational documentation.
- Administrative path via VPN, bastion, or internal ingress.
- How to stop and start all nodes if an offline procedure is required.
- How to verify database, schema, encryption settings, and connection secrets for recovery operations.
- How to verify post-change state, revoke temporary credentials, and preserve evidence.

Bootstrap options and recovery-admin creation methods vary across versions. Runbooks must record the exact commands rehearsed for the running version. Never pull a sample command off the internet and run it in production without verifying applicability conditions.

## 4. General Decision Flow

```mermaid
flowchart TD
    A[Detect loss of admin access] --> B[Verify requester and open incident record]
    B --> C{Network path or service failure?}
    C -->|Yes| D[Fix infrastructure within authorized scope]
    C -->|No| E{Valid administrator still available?}
    D --> E
    E -->|Yes| F[Restore account or permissions within needed scope]
    E -->|No| G{Break-glass usable and trustworthy?}
    G -->|Yes| H[Activate monitored emergency access]
    G -->|No| I[Approve version-appropriate recovery procedure]
    I --> J[Execute offline procedure if required by mechanism]
    F --> K[Verify permissions and system operation]
    H --> K
    J --> K
    K --> L[Revoke temporary rights, handle sessions, preserve evidence]
    L --> M[Independent review and close incident]
```

Signs of intrusion trigger heightened verification and containment at any step. Do not wait until recovery finishes to start preserving logs or identifying suspicious changes.

## 5. Phase 1: Intake, Verification, and Containment

### 5.1. Create a Record Before Modifying Permissions

At minimum, the record needs an incident ID, timestamp and timezone, requester, affected realm, failure symptoms, last known successful login, and business impact. Then record the verifier, verification basis, approver, planned method, and permission bounds.

Never record passwords, OTPs, recovery codes, private keys, or tokens in the record. If error responses must be saved, strip cookies, `Authorization` headers, authorization codes, and sensitive parameters.

### 5.2. Verify Identity Through Established Channels

For example, the on-call engineer calls back a phone number in a managed directory, checks the shift roster, and confirms the request with an authorized approver. Never use a new phone number supplied inside the request message itself as the sole callback basis.

For MFA reset requests, distinguish a user who genuinely lost a device from someone coerced into approving or an account recently hijacked. Indicators such as device changes, unfamiliar access sources, and immediate prior password changes must factor into the recovery decision.

### 5.3. Check the Administrative Path

Inspect DNS, certificates, proxies, configured public URLs, and cluster reachability over permitted internal paths. If the fault lies in an ingress rule, fix that rule within necessary scope.

Do not expose the Admin Console to the internet for a “quick test,” disable TLS verification, or treat dropping hostname checks as identity recovery. Also do not assume the management port serving health or metrics is the Admin Console login port; use the deployment's actual admin endpoint.

### 5.4. Preserve Evidence Early

Collect the relevant timeframe from reverse proxy logs, server logs, login events, and admin events if enabled. Also save secret-vault retrieval logs, bastion logs, and orchestration actions when those components are involved.

Events that were not enabled or have already expired cannot be recreated simply by turning logging on post-incident. Explicitly note evidence gaps rather than concluding “no unauthorized changes occurred” from incomplete data.

## 6. Phase 2: Recovery Using a Remaining Valid Administrator

This is typically the lowest-impact option. The executor must hold rights for the exact target object and realm.

### 6.1. When MFA Is Lost or Changed

After verifying identity, an authorized admin handles the lost credential via supported mechanisms and requires re-registration of an appropriate authentication factor. If the credential may have been stolen, treat this as compromised-credential revocation, not routine user support.

Before asking the user to re-register, inspect login flows and required actions. If configuration still demands the exact factor the user just lost before reaching registration, simply deleting the credential may fail to restore access.

Temporary entry paths must be designed in the runbook, limited to the exact user and duration. Afterward, confirm the new factor works and the old factor is no longer accepted. Never disable MFA realm-wide to fix one account.

### 6.2. When Roles or Group Mappings Are Lost

Compare effective permissions against standard configuration and change history. Check directly assigned roles, group-derived roles, composite roles, and fine-grained admin permissions if used.

In regular realms, administrative privileges typically involve the `realm-management` client, though exact required roles depend on the operation and authorization model. Do not assume creating an arbitrary realm role named `admin` grants administrative privileges. For administration via `master`, evaluate cross-realm permissions and scope accurately.

Restore only the minimum permissions needed. If a user needs to manage one account group, do not automatically grant realm-wide admin rights for convenience. Record before and after states via descriptions or secret-filtered exports.

### 6.3. When Locked Out by Brute-Force Protection

Investigate the cause of lockouts before clearing them. If failed logins continue arriving from suspicious sources, repeatedly unlocking may simply hand attackers more attempts.

Address the attack source or an old credential stuck in an automated job before unlocking per policy. Keep realm protection active; never disable brute-force protection globally to unlock one account.

### 6.4. When an IdP or Federation Fails

Determine whether it is a connectivity fault, mapping bug, trust change, or lost source account. Remaining active admins can fix integration config within approved scope. If using local break-glass access to enter the system, do not convert all federated users to local accounts or mass-issue new passwords.

Once the IdP recovers, test the normal flow. Logging in with an emergency account does not prove enterprise user login is restored.

## 7. Phase 3: Activating Break-Glass Access

When no routine administrator remains usable, the incident commander authorizes activating the emergency path under pre-defined criteria.

Execution sequence:

1. Reconfirm required administrative scope, operator, and mandatory termination time.
2. Approve credential retrieval or identity activation from the secure vault.
3. Access via a trusted workstation and administrative network path; log actions per policy.
4. Log in with the emergency account and verify exact cluster and realm before making changes.
5. Fix the root cause or re-establish routine administrative paths under least privilege.
6. Test routine administration with a fresh session.
7. End the emergency session, and revoke or rotate used credentials per organizational design.
8. Independently verify final state and break-glass usage alerts.

If a break-glass password was disclosed to multiple people during handling, rotate it before closing the incident. Update the secret vault and test usability per procedure to avoid leaving a backup account nobody knows the password for.

Shared accounts complicate accountability. When sharing is unavoidable, secret-retrieval logs, bastion sessions, and operator records must tie technical account usage back to real individuals.

## 8. Phase 4: No Trustworthy Administrative Path Remains

This is the branch with the highest risk and operational impact. Use the recovery mechanism supported for your deployed Keycloak version.

### 8.1. Distinguish Initial Bootstrap from Existing System Recovery

First-startup admin creation settings do not automatically create extra admins in an installation that already has a `master` realm. Adding bootstrap environment variables and restarting the cluster is not a universal recovery method.

Versions may provide mechanisms to create a temporary recovery admin using dedicated tools. Older versions have different mechanisms and constraints. Operators must cross-check the runbook against the current version before acting. This lesson does not give a generic command because an out-of-context command can hit the wrong database or violate cluster prerequisites.

### 8.2. Preparing for Offline Operations

If the chosen mechanism requires Keycloak nodes to stop, stop all connected nodes before running it, including replicas in other locations sharing the database. Also pause autoscaling, self-healing, and rollout jobs so no node restarts mid-procedure.

Clarify impact: offline operations can interrupt both authentication and token issuance. Applications may still accept already-issued tokens depending on their verification method, yet that does not guarantee logins, refreshes, or logouts work normally.

Before changing anything, confirm:

- Outage approval and communications match incident procedures.
- Backups and rollback plans fit the database model, keys, and version.
- The recovery tool uses the exact version, configuration, and target database.
- Temporary identity names are distinct and do not collide with existing identities.
- Secrets are supplied via supported secure mechanisms, never saved in shell history or pipeline logs.
- Off-Keycloak records like ticketing, bastion, and orchestration remain available.

Do not test on a default configuration and infer production was fixed. A tool launched with the wrong configuration can connect to a different database and give the illusion of successful recovery.

### 8.3. Creating a Temporary Identity and Returning to Service

Execute the confirmed recovery mechanism accurately, then restart the cluster per the runbook. Verify the cluster points to the right database, nodes reach ready state, and the controlled administrative path works.

Use the temporary identity to fix what caused loss of admin access and re-establish routine admin identities. Never turn a recovery identity into a permanent personal account by renaming it while keeping high privileges.

If the version provides a temporary recovery account with functional limits or dedicated warnings, preserve those bounds and complete the recovery purpose. Never treat the word “temporary” as a guarantee an account or credential will vanish automatically; verify actual expiration mechanics and execute revocation per the runbook.

### 8.4. When to Consider Restoring from Backup

Full database restoration is for severe data or configuration corruption, not the first option when only an admin account is lost.

Restoring an old backup can reintroduce passwords, roles, client secrets, sessions, or configs revoked after the backup timestamp. It can also erase legitimate changes across multiple tenants. Decisions must weigh recovery point objectives, downtime, key states, and post-restore data reconciliation plans.

Never manually edit password hashes or insert permissions into the database to skip approval steps. If no confirmed supported option exists for the running version, engage product support channels or organizationally approved recovery procedures.

## 9. Verifying Outcomes via Effective Permissions

A successful Admin Console login test proves only part of the outcome. Use a fresh session and verify both allowed capabilities and required restrictions.

| Check | Required Outcome |
|---|---|
| Login with routine admin | Succeeds with expected MFA and identity source |
| Approved admin actions | Work in the exact realm and resource types |
| Out-of-scope actions | Denied; no excess privileges via roles or group mappings |
| Other tenant access | Not broadened beyond design |
| Representative app login and refresh | Operate within communicated impact bounds |
| Temporary accounts or credentials | Revoked upon completion |
| Emergency access path | Returned to designed storage and monitoring state |
| Logs and records | Link executor, changes, timestamps, and reviewer |

Prefer authorized test accounts or resources when verifying actions to avoid unnecessary changes to real users. If write operations must be used, document reversal steps and verify post-reversal state.

When intrusion is suspected, expand verification to new admins, service accounts, client roles, group memberships, MFA changes, IdP settings, and changes affecting token issuance or consumption. Investigation scope follows evidence; never assume only the reporting account was affected.

## 10. Revoking Temporary Privileges and Handling Sessions

Revocation spans multiple layers, each addressing a different form of persistence:

1. Revoke roles or group memberships granted during the incident.
2. Disable or delete temporary identities per applicable mechanisms and policies.
3. Terminate administrative sessions, affected account sessions, and offline sessions if within scope.
4. Rotate passwords, client secrets, keys, or recovery codes that may have been exposed.
5. Revoke temporary secret-vault access and temporary network openings.
6. Re-verify with a fresh request post-revocation.

Distinguish Keycloak sessions, application-local sessions, refresh tokens, and access tokens. Logging out of Keycloak does not guarantee applications terminated local sessions. A JWT access token validated locally by an application may continue being accepted until expiration depending on state checks and application policy.

Therefore, never declare “all tokens are immediately invalid” solely because a temporary account was deleted or sessions ended. Determine the remaining token validity window, logout or state-check capabilities of involved applications, and supplementary containment measures when needed.

Likewise, revoking admin privileges does not invalidate secrets that holder read earlier. If evidence or reasonable possibility indicates a client secret was exposed, handle that secret's lifecycle separately.

## 11. Example: SSO Failure Locks Out the Admin Team

An organization has multiple tenants. Routine admins log in through the corporate IdP. After an IdP certificate change, the entire admin team fails login, while some apps still accept already-issued access tokens. There is no evidence of database corruption.

Controlled handling:

1. Open an incident, confirm errors began after the IdP change, and verify the admin network path remains operational.
2. Verify on-call personnel via an independent directory; an authorized approver approves break-glass use.
3. Retrieve credentials from the controlled vault and log in over the internal admin path with an account independent of that IdP.
4. Inspect and fix the relevant integration within approved scope, or coordinate reverting the IdP change with the owning team.
5. Test routine admin login with a fresh session; verify at least one representative app on the affected flow.
6. End emergency access, handle used credentials, and preserve evidence.
7. Review why certificate-change testing missed the impact on administration.

In this situation, creating a new system-wide admin or restoring the database fails to address the actual cause. The fallback path lets you fix the integration while preserving scope and change history.

## 12. Record Template and Control Gates

The template below is illustrative operational metadata, not a configuration to import into Keycloak:

```yaml
incident_id: IAM-2026-042
scope:
  environment: production
  realm: tenant-a
  required_action: restore_realm_administration
identity_verification:
  requester: operator-17
  verifier: duty-manager-03
  method: approved_callback_and_roster_check
approval:
  approver: incident-commander-02
  recovery_path: existing_authorized_administrator
  permission_scope: tenant-a_only
  revoke_by: 2026-11-30T11:00:00Z
execution:
  operator: iam-engineer-08
  credential_reference: vault-record-reference-only
  before_state_reference: evidence-reference-01
  after_state_reference: evidence-reference-02
verification:
  fresh_login: pending
  allowed_operation: pending
  out_of_scope_denied: pending
  temporary_access_revoked: pending
closure:
  reviewer: security-reviewer-04
  completed_at: null
```

`pending` values must be replaced with actual results and matching evidence. Never close an incident while temporary accounts remain active or reviewers have not confirmed permission scope.

Use these control gates to avoid skipping steps under time pressure:

| Gate | Criterion to Proceed |
|---|---|
| G1: Authorize handling | Requester identity and approval authority verified |
| G2: Authorize privilege use | Plan, scope, owner, and deadline established |
| G3: Confirm recovery | Routine admin works, effective permissions match, and related apps verified |
| G4: Authorize closure | Temporary rights and related secrets handled; evidence and independent review complete |

## 13. Drills and Post-Incident Improvement

Drills should cover lost MFA devices, lost permissions via group mappings, unavailable IdPs, and scenarios where no active admin remains. Offline branches should be practiced in representative environments matching version and configuration model; never test them for the first time in production during an emergency.

Measure recovery duration per phase: verifying the requester, obtaining approval, gaining a valid admin path, restoring normal flows, and revoking all temporary rights. Measuring only up to login success can hide hours of lingering excess privileges afterward.

After every break-glass usage, answer: what caused lost access, who could trigger the same outage, which controls detected usage, were temporary rights truly revoked, and does the runbook work when dependent services fail simultaneously?

A complete procedure concludes when the organization regains routine admins with appropriate permissions, emergency paths return to controlled states, and evidence suffices for an independent reviewer to explain the entire sequence.
