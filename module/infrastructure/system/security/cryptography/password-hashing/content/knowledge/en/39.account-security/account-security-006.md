# Privileged account: protecting high-privilege accounts

## 1. Why do privileged accounts need extra protection?

In the **Account security** chapter, the **“Privileged account”** lesson focuses on accounts that can modify system configuration, access sensitive data, grant permissions to others, or control infrastructure. These include application administrators, cloud administrators, database administrators, domain/root accounts, security operators, CI/CD administrators, or emergency break-glass accounts.

A compromised regular user account may cause damage limited to one user or one service. A compromised privileged account can let an adversary:

- Read or export data across many users or tenants.
- Create new admin accounts, escalate privileges, or disable MFA.
- Modify policies, firewalls, networks, backups, or logging.
- Access secret managers, KMS, signing keys, and database credentials.
- Ship malicious software via CI/CD or alter production configs.
- Delete audit trails, backups, or recovery mechanisms.
- Retain persistent access even after one person's password is changed.

Therefore, **privileged accounts are high-blast-radius targets**. Requiring a “sufficiently complex” password alone is not enough. You must combine strong password hashing, phishing-resistant MFA, separate administrative identities, least privilege, just-in-time elevation, session controls, dual-control recovery, and tamper-resistant auditing.

The **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module teaches how to store and verify passwords securely against offline guessing, distinguish password hashing from general-purpose encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, use salts, tune work factors, upgrade hashes, and protect login flows. These principles apply to privileged accounts as well; the difference is that **the consequences of credential exposure are far greater**, demanding stricter authentication and operational controls.

### Learning objectives

After this lesson, learners can:

1. Identify human privileged accounts, emergency accounts, and machine/service identities.
2. Explain why administrative accounts require higher authentication assurance.
3. Design password verifiers with dedicated KDFs, unique salts, and benchmarked costs.
4. Combine passwords with phishing-resistant MFA, passkeys, or security keys.
5. Separate daily work accounts from administrative identities.
6. Apply least privilege, just-in-time access, approvals, and privileged access management.
7. Protect admin sessions, tokens, re-authentication, and high-risk operations.
8. Design onboarding, password changes, recovery, and break-glass without creating bypasses.
9. Protect service accounts, API keys, CI/CD identities, and secret managers.
10. Record investigation-grade audits without logging passwords, hashes, OTPs, or tokens.
11. Respond when passwords, hashes, sessions, or admin keys are compromised.
12. Build verifiable operational checklists and models.

## 2. Defining scope: which accounts are privileged?

Not every account with “admin” in its name holds the same power. Evaluate **actual permissions**, controlled resources, and privilege-escalation paths.

| Identity type | Examples | Privileges/risks |
|---|---|---|
| **Application administrator** | Tenant, user, billing, or policy admin | Can read data or change permissions inside the app |
| **Infrastructure/cloud administrator** | Cloud account owner, subscription/project admin | Creates resources, alters IAM/network, accesses workloads |
| **Operating system administrator** | `root`, local administrator, domain admin | Controls hosts, processes, files, on-machine credentials |
| **Database administrator** | DBA, database owner, superuser | Reads/modifies/deletes data, backups, roles, and extensions |
| **Security administrator** | IAM, SIEM, EDR, KMS operator | Alters policies, keys, alerts, detection, and audit access |
| **CI/CD administrator** | Pipeline owner, artifact registry admin | Deploys code/config into production |
| **Backup/recovery operator** | Backup restore, snapshot manager | Restores or accesses broad datasets |
| **Break-glass identity** | Emergency account when SSO/IdP fails | High privileges, rarely used, needs separate controls |
| **Service/workload identity** | Service principal, workload role, robot account | Automates API/DB/KMS calls; often runs unattended |
| **Delegated support identity** | Support staff with impersonation or user-reset rights | Can impact customer accounts or personal data |

### 2.1. Classify by capability, not just job title

A support agent authorized to reset MFA for thousands of accounts carries high privilege risk even without a “system administrator” title. A service account that only reads logs yet can alter data-export pipelines must also be classified by impact.

Ask:

- What data can this identity read?
- Can it alter another user's permissions?
- Can it create new credentials or identities?
- Can it disable logging, backups, MFA, or detection?
- Can it reach production, KMS, secret managers, or CI/CD?
- Can it impersonate other users or services?
- How many tenants, systems, or environments could one account compromise affect?

### 2.2. Distinguish human and machine identities

**Human privileged accounts** usually log in through IdP/SSO with MFA, sessions, and approval workflows. **Machine identities** should use workload identities, service principals, certificates, or managed service-to-service auth—never an engineer's shared password or an interactive admin account.

Machine identities still need owners, scopes, rotation/expiry, audits, and revocation workflows. A long-lived API key with administrator rights can be just as dangerous as a leaked admin password.

### 2.3. Never share one privileged account across multiple people

A shared account like `shared-admin` destroys individual accountability, makes per-person revocation hard, and forces sharing passwords/MFA. Prefer **one named admin identity per person**, binding permissions via groups/roles and recording approvers.

If a platform has system accounts that cannot be personalized, use PAM/vaults with controlled checkouts, session recording, post-use rotation, and borrower audits. Sharing passwords via chat/email or shared documents is unacceptable.

## 3. Threat model: what happens when an admin credential is compromised?

### 3.1. Common attack paths

1. **Password reuse:** an admin reuses the same password on an external forum, email, or breached service.
2. **Phishing/AiTM:** spoofed sites harvest passwords and steal session cookies or tokens.
3. **Offline cracking:** adversaries steal a hash database and test password candidates.
4. **Credential stuffing:** trying leaked passwords across multiple services.
5. **Malware/keyloggers:** stealing passwords, OTPs, cookies, or sessions from admin endpoints.
6. **MFA fatigue/social engineering:** tricking users into approving pushes or revealing codes.
7. **Recovery abuse:** exploiting helpdesks, emails, phone numbers, or weak reset flows.
8. **Session theft:** stealing refresh tokens, cookies, browser profiles, or token caches.
9. **Privilege escalation:** hijacking a regular account and abusing support/delegation rights to reach admin.
10. **Machine secret exposure:** grabbing API keys, CI secrets, cloud credentials, or tokens in repos/logs.
11. **Insider misuse:** authorized personnel acting beyond approved intent.
12. **Persistence:** creating new identities, keys, role bindings, or backdoors after compromise.

### 3.2. Why blast radius matters

One admin can alter thousands of accounts or disable defenses. Risk assessment must evaluate:

- **Privilege scope:** rights over one resource, tenant, project, or the whole org.
- **Duration:** minutes-long elevation vs. standing perpetual access.
- **Reachability:** login from the public internet, personal devices, or managed workstations.
- **Recoverability:** presence of immutable backups, secondary admins, break-glass, and external audits.
- **Separation:** whether one person can self-grant, self-approve, and erase evidence.
- **Detection:** whether anomalous actions raise independent alerts.

### 3.3. Compromise path model

~~~mermaid
flowchart TD
    A["Password reuse / phishing / malware"]
    B["Password or session exposed"]
    C{"Protected by phishing-resistant MFA?"}
    D["Attacker blocked or needs another factor"]
    E["Logs into privileged identity"]
    F["Receives admin/JIT role"]
    G["Reads data / alters IAM / creates credentials"]
    H["Disables logs or erases evidence"]
    I["Persistence via roles, keys, tokens"]
    A --> B --> C
    C -- "Yes" --> D
    C -- "No or bypassed" --> E
    E --> F --> G --> H --> I
~~~

Phishing-resistant MFA sharply cuts password-phishing risk, but does not eliminate endpoint compromise, session theft, recovery abuse, or standing admin rights. Multiple layers of control are required.

## 4. Password hashing for privileged accounts

### 4.1. Admin passwords still need a dedicated password KDF

When password login is supported, admin verifiers must use an appropriate password KDF:

- **Argon2id:** usually the preferred option for new systems when supported by libraries and policy; tune memory/time/parallelism by benchmark.
- **scrypt:** memory-hard, suitable when using maintained implementations and approved profiles.
- **bcrypt:** wide ecosystem support; watch cost factors and byte input limits (typically 72 bytes in many implementations).
- **PBKDF2-HMAC:** suitable where compatibility or compliance requires it; choose PRF and iteration count per current policy.

No single cost fits every system. Benchmark on production hardware, cap KDF concurrency, and defend logins against DoS.

### 4.2. Unique salts—never share a salt across an admin group

Each credential needs its own random CSPRNG salt. Never derive salts from usernames, emails, birthdates, tenant IDs, or fixed strings. Salts are not secrets and are normally stored alongside the encoded hash.

Two admins using the same password must still have independent verifiers with distinct salts. Never share a single hash across an “admin group” to save storage or simplify sync.

### 4.3. Never store decryptable passwords

Never store admin passwords with AES or symmetric encryption “for recovery if forgotten.” If the key leaks, every password can be decrypted. Provide identity-verified resets/recovery that generate a new verifier.

Password hashes should also never appear in logs, tickets, dashboards, or telemetry. Full encoded hashes can be cracked offline if an observability system is exposed.

### 4.4. Admin passwords must be unique and unguessable

Encourage long, random, service-unique passwords; enterprise password managers help generate and store them safely. Never force humans to memorize short variations or patterns based on company names, seasons, or years.

Screen new passwords against common/breached password lists where appropriate. Avoid arbitrary periodic password rotations without compromise signals or specific requirements; pointless rotations encourage predictable patterns. On exposure signals, run resets/revocations per incident response.

### 4.5. Upgrading admin account hashes

If an admin holds an old bcrypt cost or legacy profile, use **verify-then-rehash** after the candidate password verifies validly, generating a fresh salt and hashing under the current profile. You cannot compute `Argon2id(password)` from an old hash alone because password hashing is one-way.

For privileged accounts with overly weak or exposed profiles, enforce mandatory resets instead of keeping legacy verifiers active. Update credentials via CAS/versioning so rehashing cannot overwrite a concurrent password change. On password change or compromise, evaluate session revocation separately; transparent rehashing does not mean the password changed.

## 5. Phishing-resistant MFA: an essential layer for privileged accounts

### 5.1. Prefer phishing-resistant MFA

For administrative access, prefer **FIDO2/WebAuthn security keys or passkeys** implemented with proper RP ID/origin binding and user-verification policies. They cryptographically bind responses to the legitimate site/service, blocking many domain-spoofing phishing attacks.

Assurance varies across options:

| Factor | Characteristics | Notes for admins |
|---|---|---|
| **FIDO2 hardware security key** | Private key never leaves device, origin-bound challenge | Strong choice for admins; issue at least one backup key per policy |
| **Platform passkey** | Device-integrated authenticator, may sync per ecosystem | Suitable if device/account sync is managed and policy-approved |
| **TOTP authenticator** | Short time-based codes | Stronger than password alone, yet vulnerable to real-time phishing |
| **Push approval** | User approves challenge on device | Needs number matching/context to resist MFA fatigue; not equivalent to FIDO |
| **SMS/voice OTP** | Codes sent over telecom networks | Weak against SIM swap/interception; avoid as primary factor for high privilege |
| **Email code** | Codes via mailbox | Depends on email security, risks weak recovery loops |
| **Recovery code** | Single-use backup codes | Must stay secret, bounded, and audited upon use |

### 5.2. Two security keys for admins

For critical administrators, policy may require at least two registered authenticators: one primary device and one securely stored backup. Backup devices must be inventoried, physically secured, and periodically tested. Never carry both keys in the same bag/laptop where both can be lost together.

Never enroll a new key based only on a weak session or an unverified email reset. Modifying authenticators is sensitive and may require re-authentication with an existing factor plus approval/notification.

### 5.3. MFA does not fix weak password storage

MFA reduces the likelihood that password guessing or phishing alone yields access. Yet if the hash database leaks, adversaries can crack passwords and exploit reuse elsewhere; if tokens/sessions are stolen post-MFA, they can bypass new challenges until revoked.

Strong KDFs, unique salts, unique passwords, token protection, and session lifecycles remain indispensable.

## 6. Separating administrative identities from daily accounts

### 6.1. Two identities for two purposes

One person can maintain:

- **Daily identity:** email, chat, documents, browsing, and routine work.
- **Privileged identity:** used strictly for approved console/admin tasks.

Never use privileged identities to read email, browse arbitrarily, install software, or handle daily tasks. This shrinks the chance of routine phishing or malware reaching high-privilege sessions.

### 6.2. Dedicated admin workstations

For sensitive environments, use privileged access workstations or managed devices featuring:

- Updated OS and browsers, EDR/endpoint protection.
- Disk encryption, screen locks, and secure boot.
- Restricted browser extensions, local admin rights, and unneeded software.
- No sessions/tokens persisted in shared profiles.
- Policy controls on clipboard, file transfers, and remote access.
- Network/identity segmentation when required by the threat model.

A dedicated admin device does not replace MFA or least privilege; it reduces session and credential exposure.

### 6.3. Never sign into admin consoles from personal browser profiles

Personal browser profiles often contain extensions, password sync, session cookies, and histories from many sites. Using separate admin profiles/devices minimizes cross-context credential leakage. Never export cookies or copy tokens into debugging tools.

## 7. Least privilege, JIT, and PAM

### 7.1. Least privilege

Grant only the permissions needed for the specific task. A user-management admin does not automatically need KMS key-read rights; a DBA does not need cloud IAM modification rights; a code deployer does not need backup-deletion rights.

Authorize by:

- **Role:** job function.
- **Resource scope:** project, tenant, database, environment.
- **Action:** read, write, approve, delete, grant.
- **Condition:** device, network, time window, risk context.
- **Separation of duties:** requester, approver, and executor may need to be distinct people.

### 7.2. Just-in-time (JIT) access

JIT grants elevated rights briefly when specifically needed:

1. User signs in with a strongly authenticated identity.
2. Selects role/resource and states a reason/ticket.
3. System checks policy, device posture, and MFA.
4. Authorized approver approves if required.
5. Role is granted for a bounded duration.
6. Actions are audited; privileges auto-expire.
7. Sessions are revoked upon completion or risk signals.

JIT shrinks the window during which admin privileges exist. Yet if approvals are rubber-stamped automatically without checking context, it adds little real assurance.

### 7.3. PAM and session brokering

Privileged Access Management can handle credential checkouts, session proxying/recording, approvals, password rotation, and privileged account discovery. Distinguish:

- **Credential vault:** holds and checks out credentials by policy.
- **Session broker/proxy:** mediates connections and records sessions.
- **JIT/PIM:** grants temporary roles.
- **Approval workflow:** enforces requester/approver separation.
- **Audit:** evidence of actions and sessions.

PAM does not guarantee security if the PAM vault master key, PAM admin role, or PAM break-glass is compromised. Nor should it let multiple people learn a shared password.

## 8. Separation of duties and controlling dangerous actions

One admin account should not unilaterally execute every organization-wide action.

| Task | Appropriate control |
|---|---|
| Create global administrator | Dual approval or dedicated governance workflow |
| Change MFA/password policy | Re-authentication, change review, audit |
| Disable audit/EDR | Independent approval, out-of-band alerting |
| Bulk data export | Justification, scoping, approval, and alerts |
| Change KMS key policy | Separation of duties, review, recovery plan |
| Delete backups/snapshots | Dual control, retention locks / immutable backups |
| Change CI/CD production secrets | Approval, scoped identity, rotation |
| Impersonate customer | Reason code, time limit, session audit, and appropriate notice |

**Break-glass** is a pre-designed exception, not an excuse to drop dual control permanently. In emergencies, fast execution may be permitted while firing independent alerts, logging reasons, bounding scope, and conducting post-incident reviews.

## 9. Protecting administrative sessions and tokens

### 9.1. Login-time MFA is not enough

After MFA completes, session cookies or refresh tokens can remain valid for a long time. If stolen, an attacker can reuse that session without re-entering passwords or MFA.

Enforce:

- Session lifetimes scaled to privilege level.
- Idle timeouts and absolute lifetimes.
- `Secure`, `HttpOnly`, `SameSite` cookies when using browser cookies.
- Tight token audience, issuer, scope, and expiry bounds.
- Refresh token rotation/reuse detection where supported.
- Session revocation on account disablement, role removal, password reset, or incidents.
- Never store bearer tokens in local logs, URLs, or analytics.
- Monitor anomalous device/location sessions per privacy policy.

### 9.2. Step-up authentication

Require re-authentication before sensitive operations such as:

- Adding/removing administrators.
- Modifying MFA factors or recovery methods.
- Large-scale data exports.
- Changing KMS/IAM/CI production permissions.
- Disabling logging/monitoring.
- Deleting backups or rotating signing keys.

Step-up should use an appropriately strong factor with a short freshness window—not merely checking a session authenticated hours earlier.

### 9.3. Binding actions and context

For high-impact actions, UI/APIs should make the user explicitly confirm the resource, scope, and action. Vague “approve” prompts are vulnerable to social engineering. Display exactly what privilege is granted, to whom, in which environment, and for how long.

## 10. Login policy and defending against KDF denial-of-service

Admin accounts are prime targets for credential stuffing and brute force. Yet locking accounts immediately after a few failures lets attackers trigger denial-of-service against admins.

### 10.1. Layered defense

- Rate limit by account/identity, IP/network, device/risk signal, and tenant.
- Controlled backoff, password spraying and credential stuffing detection.
- Phishing-resistant MFA, conditional access, and compliant admin devices.
- Alerts for repeated failed logins, MFA resets, added authenticators, and role elevations.
- Never let clients pick KDF algorithm/cost.
- Bound KDF concurrency, queues, and memory budgets.
- Use appropriate public responses to minimize user enumeration.
- Identity-verified unlock workflows that do not easily bypass MFA.

### 10.2. Lockout must not become an attack tool

Use progressive delay, risk-based challenges, and multi-dimensional limits instead of indefinite hard lockouts based solely on username. When an account must be locked for risk, unlock workflows require proof of identity and auditing.

### 10.3. High KDF cost also consumes server resources

Memory-hard Argon2id/scrypt raises offline guessing costs, yet every verification also uses server capacity. For privileged logins, never configure costs beyond operational capacity or allow dummy verification to be abused.

Benchmark on real hardware; enforce bounded worker pools, bounded queues, deadlines, and backpressure. Under overload, return transient 429/503 errors per policy—**never skip password verification or lower costs for new credentials**.

## 11. Password changes, re-authentication, and rotation

Privileged password changes should require re-authentication or step-up per policy. New passwords must be unique, absent from breached-password lists, and hashed with the current profile and a unique salt.

If an old password or hash is compromised:

1. Revoke or restrict sessions/tokens per threat model.
2. Verify identity over a trusted channel.
3. Set a new password via a secure flow.
4. Check whether MFA authenticators/recovery methods were altered unauthorizedly.
5. Inspect roles, API keys, SSH keys, cloud credentials, and delegated access.
6. Audit actions within the suspected window.
7. Assess password reuse across related systems via privacy-preserving procedures.

**Do not equate human password rotation with machine secret rotation.** API keys, service credentials, SSH keys, signing keys, and KMS keys have distinct lifecycles, scopes, and revocation mechanics.

## 12. Recovery and break-glass: never let recovery become a bypass

Privileged accounts need recovery because admins can lose devices, security keys, phones, or IdP access. Yet if recovery is weaker than normal login, attackers will target the helpdesk or authenticator re-issuance flows.

### 12.1. Recovery must match the privilege assurance level

A sound recovery process requires:

- Identity verification through organization-approved independent sources.
- Never relying solely on a mailbox or phone number that might itself be compromised.
- For high privileges, requiring **dual control** or a second approver.
- Revoking old sessions/tokens and authenticators upon loss/compromise evidence.
- Enrolling new authenticators via a controlled workflow.
- Sending out-of-band notifications for critical changes.
- Recording audit events with actor, approver, scope, reason code, and outcome.
- Adding a waiting period / extra step-up under high risk where operations permit.

Never ask support to read old passwords, email new passwords, or disable MFA based solely on security-question answers.

### 12.2. Recovery codes

Recovery codes are secrets capable of restoring access. Generate high-entropy codes, display only at issuance, bound attempts, and enforce single-use. Store an appropriate verifier of the code; never log raw codes in logs, tickets, or emails.

If recovery codes are randomly generated with sufficient entropy, a keyed/HMAC verifier or suitable password hash can be selected per threat model and implementation. Never store them plaintext in the DB “because users might forget,” nor treat short predictable codes as safe simply because they are single-use.

### 12.3. Break-glass identities

Break-glass is an emergency identity used when normal IdP/SSO or authorization systems fail. Design it **before an incident**:

- Clear owner and purpose.
- Very few accounts; never used for daily work.
- Unique credentials, never reused elsewhere.
- Strong MFA if architecture permits; backup devices/secrets stored securely.
- Permissions scoped to what is needed, yet sufficient to restore systems.
- Secrets/devices stored under physical controls or a dual-control vault.
- Every use triggers independent alerts and immutable audits that the account cannot erase.
- Assigned reviewer immediately investigates every use.
- Periodically tested in controlled drills.

Never create an unmonitored admin account without MFA and with a memorable password and call it break-glass. That creates a permanent backdoor.

### 12.4. Break-glass must not depend entirely on the failing system

If SSO/IdP is down, break-glass cannot rely solely on signing in through that same SSO. Still, an independent login path must remain protected by other approved controls, physical/dual custody, and alerts. Independence does not mean skipping authentication.

## 13. Service accounts and machine identities

### 13.1. Prefer workload identities over human passwords

Services should authenticate via workload identities, service principals, certificates, managed identities, or platform-supported short-lived tokens. Avoid creating an “admin user” with a long-lived password embedded in source code or worker environments.

Machine identities need:

- A responsible team or service owner.
- Clear purpose and resource scope.
- Short-lived credentials/tokens whenever possible.
- Least-privilege permissions per operation.
- Automated rotation/renewal/revocation and alerting.
- Audits of every issuance, change, revocation, and anomalous use.
- Separation across dev/staging/prod environments.
- Interactive login disabled if the service requires no interactivity.

### 13.2. When API keys or client secrets are unavoidable

- Generate with CSPRNG, high entropy, and bound to a specific identity/service.
- Store in a secret manager—never in repositories, images, tickets, or logs.
- Constrain scope, audience, expiry, and resources.
- Never use a global admin key for a read-only task.
- Use a key ID for rotation and inventory; never use the secret itself as an identifier.
- Support time-limited overlap when rotating old keys to new keys.
- Revoke immediately on leak; inspect usage logs after the suspected window.
- Never print secrets in startup diagnostics or exceptions.

Never place API keys in URL query strings. URLs routinely land in access logs, browser histories, referrers, and telemetry.

### 13.3. CI/CD and deployment identities

Pipelines can deploy code to production and are therefore privileged identities. Protect them with:

- Federation/workload identity instead of long-lived cloud keys where feasible.
- Protected branches, signed artifacts, and production approvals.
- Environment-scoped secrets; never share one token across all repositories.
- Managed runners, job isolation, and restricted host permissions.
- Prevent untrusted pull requests from reading production secrets.
- Audit who triggered pipelines, which commits/artifacts deployed, and approvers.
- Rotate/revoke tokens if runners or repositories are compromised.

A compromised pipeline identity can inject malicious runtime code to harvest candidate passwords, tokens, or signing keys. CI/CD belongs directly in the privileged account threat model.

## 14. Auditing privileged actions without logging credentials

### 14.1. What must an audit record answer?

A useful audit record typically captures:

- **Who:** verified actor/identity.
- **What:** action and resource type.
- **When:** timestamp and time source.
- **Where:** service, environment, tenant/project, or relevant network context.
- **Why:** ticket/reason code or approval reference when needed.
- **Result:** success, denied, failed, partially completed.
- **Approval:** approver/approval workflow if applicable.
- **Session context:** designed session/correlation reference, never bearer tokens.

Example:

~~~json
{
  "event_code": "PRIVILEGED_ROLE_GRANTED",
  "actor_ref": "opaque-admin-reference",
  "target_ref": "opaque-user-reference",
  "role": "database_read_only",
  "scope": "project-alpha",
  "approval_ref": "change-4821",
  "duration_seconds": 1800,
  "result": "success",
  "correlation_id": "random-independent-id"
}
~~~

Values above are illustrative only. Never put passwords, full password hashes, OTPs, recovery codes, API keys, cookies, or raw access tokens in audit records.

### 14.2. Audit logs must be independent of the audited admin's privileges

If a global administrator can edit or delete audit events stored in the same system they administer, evidence can be wiped after takeover. For sensitive systems, ship audits to an independent, append-only/immutable sink or tamper-resistant store; separate audit administration from production operations.

Time synchronization, loss prevention, and pipeline health checks also matter. Missing or skewed audit logs undermine investigations.

### 14.3. Events to monitor

- Admin logins, failed logins, and step-up authentications.
- MFA/security key enrollments, removals, and recoveries.
- Role grants/revocations, JIT activations/expiries, and approvals.
- Password policy / KDF profile / identity provider changes.
- Creation/deletion of privileged accounts and service identities.
- Secret/key rotations, KMS policy changes, and access denials.
- Data exports, backup restores, snapshot shares, and bulk reads.
- Disabling logging/EDR/alerting, retention changes.
- Break-glass uses and post-incident reviews.
- Session revocations and refresh-token reuse detections.

### 14.4. Audit logs are not operational logs

Operational telemetry can be aggregated with shorter retention. Audits may require actor identities and longer evidence retention. Do not copy all audit fields into metric labels or broad dashboards; enforce distinct classification, access controls, and retention.

## 15. Onboarding, role changes, and offboarding

### 15.1. Admin onboarding

Before granting elevated privileges:

1. Confirm business need and resource scope.
2. Obtain owner/manager approval.
3. Create a separate admin identity if required by policy.
4. Issue managed devices and authenticators.
5. Enroll phishing-resistant MFA; configure controlled backup recovery.
6. Assign roles using least privilege/JIT.
7. Train on password managers, security keys, session hygiene, and phishing reporting.
8. Verify audit trails, alerts, and break-glass procedures.
9. Confirm the user knows how to report lost devices or suspected compromise.

Never send temporary passwords via chat/email. If bootstrap credentials exist, use one-time, short-TTL enrollment flows forcing immediate setup before granting real access.

### 15.2. Role changes (mover)

When employees switch teams or roles, review old roles alongside new permissions. Do not just add new rights while forgetting to strip old ones. Expiring JIT/role assignments curb privilege accumulation over time.

### 15.3. Offboarding

When someone with elevated privileges leaves or loses eligibility:

- Disable/revoke privileged identities per process.
- Revoke sessions, refresh tokens, API tokens, and SSH/certificate credentials.
- Remove role assignments, delegated access, and unnecessary emergency access.
- Transfer ownership of service identities, pipelines, and keys.
- Rotate any secrets the individual could have known or shared if needed.
- Reclaim devices/keys and wipe work data per policy.
- Inspect recent audit logs and unreviewed changes.
- Ensure break-glass accounts still have owners and remain usable for real incidents.

Never assume disabling email automatically revokes all cloud roles, tokens, or machine secrets an employee previously accessed.

## 16. Detecting and responding to privileged account compromise

### 16.1. Alert signals

- Logins from new devices/locations or unusual hours.
- Multiple failed logins / password spraying or MFA fatigue.
- Added authenticators, changed recovery methods, or disabled MFA.
- Role elevations, newly created admins, or broad permission grants.
- Out-of-process API keys, SSH keys, or service principals created.
- Large data exports, cross-tenant reads, or backup modifications.
- Disabled audits, EDR, alerting, or altered log retention.
- CI/CD, artifact, deployment, or KMS policy modifications.
- Token refreshes from strange origins or reuse of rotated tokens.
- Break-glass account used outside drills/incidents.

### 16.2. Response steps

1. **Contain:** lock or restrict suspected privileged identities; revoke sessions/tokens and halt JIT roles where appropriate.
2. **Preserve evidence:** protect audits in independent sinks so attackers cannot delete them using compromised rights.
3. **Verify scope:** identify actors, sessions, resources, roles, keys, and timeframe.
4. **Rotate credentials:** passwords, API keys, SSH keys, certificates, signing/KMS secrets in dependency order.
5. **Check persistence:** hunt for new admins, role bindings, tokens, service principals, pipeline runners, scheduled tasks, and backdoors.
6. **Recover safely:** verify identity and re-issue authenticators and privileges under dual control.
7. **Assess data exposure:** DB dumps, backups, exports, password hashes, PII, and secrets in logs.
8. **Review sessions:** revoke refresh/session tokens at resource servers; check live JWTs.
9. **Notify/comply:** coordinate security, privacy, legal, and system owners by impact.
10. **Harden and monitor:** re-verify MFA, JIT, KDF, endpoints, telemetry, and alerts post-recovery.

Never just change the password and declare the incident over. Attackers may have created alternate credentials or stolen long-lived tokens.

### 16.3. If an admin password hash is exposed

Determine scheme, salt, cost, profile version, and whether it was a fast/legacy hash. Slow KDF hashes raise guessing cost, yet never guarantee strong passwords cannot be cracked. Consider forced resets, session revocation, MFA/passkeys, password reuse, and credential stuffing.

Rehashing in the live database does not erase an old snapshot already stolen by an attacker. If passwords were guessed or plaintexts leaked, replace passwords and revoke related sessions rather than merely raising work factors.

### 16.4. If a session token is exposed

Revoke refresh token/session families and ensure resource servers enforce revocation status or auth epochs per architecture. Self-verifying JWTs can remain valid until expiry if APIs check only signature and expiration. Changing a password does not invalidate older JWTs automatically without linkage/revocation checks.

## 17. Example privileged access policy

A conceptual policy can state minimum requirements:

~~~yaml
privileged_access:
  identity:
    separate_from_daily_account: true
    named_human_identity: true
    shared_password_accounts: prohibited

  authentication:
    password_kdf_profiles:
      new_credentials: approved_current_profile
      legacy_credentials: verify_only_with_expiry
    unique_password_per_service: required
    phishing_resistant_mfa: required
    recovery_requires_dual_control: true

  authorization:
    default_role: none
    least_privilege: required
    just_in_time: preferred
    approval_for_global_admin: required
    privileged_session_max_age: policy_defined

  endpoint:
    managed_device_required: true
    privileged_browser_profile: separate
    endpoint_protection: required

  audit:
    privileged_actions: required
    independent_sink: required
    secrets_in_telemetry: prohibited

  emergency_access:
    break_glass_owner: required
    use_alerting: required
    post_use_review: required
~~~

This is a **sample policy**, not a drop-in configuration for every IdP/cloud. Organizations must select exact implementations, exceptions, and deadlines. Fields like session max age must reflect risk/SLOs; no single fixed value fits every admin.

## 18. Example admin privilege grant flow with step-up and JIT

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant I as Identity Provider
    participant P as Privilege Manager
    participant A as Approver
    participant R as Resource
    participant L as Audit Sink
    U->>I: Log in with admin identity
    I->>I: Phishing-resistant MFA + device policy
    I-->>U: Restricted session
    U->>P: Request role + scope + reason
    P->>I: Verify session/step-up
    I-->>P: Valid auth context
    P->>A: Approval if required by policy
    A-->>P: Approve/deny
    P->>R: Grant expiring JIT role
    P->>L: Log role grant + approver + scope
    U->>R: Perform action
    R->>L: Log privileged action
    P->>R: Revoke on expiry
    P->>L: Log role expiry/revoke
~~~

The diagram illustrates component responsibilities. Real systems must ensure approvals cannot be forged, session context is verified, resources enforce expiration, and audit sinks are independent.

## 19. Case study: cloud administrator compromised via password reuse

A hypothetical organization has:

- A global cloud administrator using a work email and a password also reused on an external service.
- The external service's database leaks with old hashes using a weak KDF.
- The cloud account enables only password + TOTP, with no security key.
- The admin uses the same browser profile for email, docs, and the cloud console.
- Global admin rights are standing and permanent, not JIT.
- Refresh tokens are long-lived; audits live inside the same account the admin can edit.
- Helpdesk can reset MFA after basic email verification.

### 19.1. Attack chain

1. Attacker obtains hashes from the external service and recovers the reused password.
2. Attacker runs real-time phishing to capture password and TOTP, or compromises email.
3. A cloud session is created and kept alive via refresh tokens.
4. Attacker uses the global role to create new API keys/service principals.
5. Disables several alerts and alters log retention.
6. With weak helpdesk recovery, the attacker can retain access even after the password resets.

### 19.2. Missing controls

- Password was not unique and legacy hash was weak.
- MFA was not phishing-resistant.
- Administrative identity and endpoint were not separated.
- Global privileges were standing with no JIT/approval.
- Session lifetimes/revocation were inadequate.
- Audits could be tampered with by the audited actor.
- Recovery relied on a single compromisable channel.
- No inventory or rotation of machine credentials.

### 19.3. Remediation plan

- Reset to unique passwords using current KDF and unique salts for affected accounts.
- Revoke sessions/refresh tokens and audit newly created API keys/service principals.
- Enforce FIDO2/WebAuthn or passkeys per policy; manage backup recovery keys.
- Separate daily/admin identities and deploy managed privileged workstations.
- Move global roles to JIT with narrow scope and independent approvals.
- Harden helpdesk recovery with dual control and auditing.
- Ship audits to an independent sink and alert on log/retention edits.
- Rotate any machine credentials that may have been accessed.
- Inspect data, backups, keys, and pipelines across the compromise window.
- Re-test end-to-end login, step-up, recovery, and session revocation flows.

### 19.4. Lessons learned

A strong password KDF lowers cracking risk from database dumps, yet does not stop password reuse, phishing, token theft, or recovery abuse. **Privileged accounts require protecting credentials, authentication factors, devices, privileges, sessions, and operational workflows together.**

## 20. Common anti-patterns

| Anti-pattern | Why it is dangerous | Remediation |
|---|---|---|
| Sharing one admin account across a team | No accountability, hard to revoke individually | Named identities and distinct roles |
| Daily account holds global admin | High phishing/browsing exposure | Separate daily/admin identities |
| Reusing admin passwords | One breach opens multiple systems | Unique passwords, password manager |
| Storing admin passwords with AES for recovery | Key exposure exposes all plaintexts | Password KDF + recovery/reset |
| Using single-round fast MD5/SHA-256 hashes | Cheap offline guessing | Approved Argon2id/bcrypt/scrypt/PBKDF2 profiles |
| Sharing a global salt | Duplicate hashes and batch-guessing optimizations | Unique random salts |
| SMS-only MFA for high privileges | SIM swap / interception risk | Phishing-resistant MFA |
| Approving pushes without context | MFA fatigue and accidental approvals | Number matching/context or FIDO |
| Non-expiring admin accounts | Persistent rights, huge blast radius | JIT and periodic access reviews |
| Email-only recovery | Email compromise leads to admin takeover | Independent verification + dual control |
| Unmonitored break-glass | Becomes a backdoor | Alerts, vaulting, tests, post-use review |
| Service accounts using human passwords | Weak rotation and attribution | Workload identity / scoped secrets |
| Admin API keys in repos | Broad exposure and hard revocation | Secret manager, scopes, expiry |
| Rehashing with lower cost under load | Dynamic downgrade | Defer rehashes if policy allows |
| Changing passwords without revoking sessions | Old tokens keep working | Auth epochs / session revocation |
| Auditing only logins, not role grants | Misses privilege escalation | Audit all privileged actions |
| Admins can delete their own audits | Loss of forensic evidence | Independent append-only sink |
| Logging raw tokens/hashes for debugging | Creates a new credential store | Event allowlists, opaque references |
| Hard lockouts by username | Attackers can self-lock admins | Progressive throttling and recovery |
| Unbounded KDF worker pools | KDF DoS/OOM | Bounded concurrency/queues |
| Disabling MFA for quick incident response | Creates a bypass | Independent break-glass, dual control |
| Offboarding disables email only | Tokens, roles, API keys remain valid | Revoke full identity/sessions/secrets |

## 21. Privileged account protection checklist

### 21.1. Identity and privileges

- [ ] Inventoried human, service, cloud, database, CI/CD, backup, and break-glass identities.
- [ ] Assigned owners and business purposes to every privileged identity.
- [ ] No shared admin passwords across multiple people.
- [ ] Daily identities separated from privileged identities.
- [ ] Roles follow least privilege with clear scopes and actions.
- [ ] JIT/PIM/JEA applied where appropriate.
- [ ] Global admin and dangerous actions enforce approval/dual control.
- [ ] Privileges are reviewed periodically and auto-expire when no longer needed.
- [ ] Offboarding revokes roles, sessions, tokens, and machine secrets.

### 21.2. Passwords and MFA

- [ ] Password logins use approved Argon2id/bcrypt/scrypt/PBKDF2, unique salts, and benchmarked costs.
- [ ] Never store decryptable passwords or single-round fast hashes.
- [ ] Admin passwords are unique, long, and generated/stored with a password manager.
- [ ] New passwords are checked against common/breached lists per policy.
- [ ] Legacy hash profiles have a verify-then-rehash/reset plan and deadline.
- [ ] Phishing-resistant MFA is mandatory for high privileges.
- [ ] Backup authenticators are securely managed.
- [ ] Recovery/MFA resets enforce independent verification and dual control.
- [ ] Never log passwords, full hashes, OTPs, recovery codes, peppers, or tokens.

### 21.3. Endpoints, sessions, and operations

- [ ] Admins use managed devices/workstations and dedicated browser profiles.
- [ ] Session lifetimes/idle timeouts match privilege levels.
- [ ] Re-authentication/step-up enforced prior to high-risk operations.
- [ ] Refresh token rotation/reuse detection and session revocation are operational.
- [ ] KDF concurrency/queues are bounded to prevent DoS.
- [ ] Service identities have scopes, owners, expiry/rotation, and auditing.
- [ ] CI/CD identities are isolated, approved, and protect production secrets.
- [ ] Break-glass is independent, monitored, and rehearsed.
- [ ] Audit sink is independent, tamper-resistant, and alerts on dangerous actions.
- [ ] Incident runbooks exist for password/hash/session/key compromise.

### 21.4. Testing and review

- [ ] Test logins with fake passwords, wrong passwords, and rate-limit boundaries.
- [ ] Test phishing-resistant MFA and recovery workflows.
- [ ] Test adding/removing authenticators and role elevation.
- [ ] Test JIT expiry, approvals, revocations, and session invalidation.
- [ ] Test break-glass while IdP/SSO is unavailable.
- [ ] Verify audits contain no secrets and cannot be deleted by a single admin.
- [ ] Test backup/restore and key/secret rotations.
- [ ] Run compromise drills for global admins or service identities.
- [ ] Verify alerts for bulk exports, role grants, MFA resets, and disabled logging.

## 22. Self-check questions

1. What gives privileged accounts a larger blast radius than regular accounts?
2. Which identities should be treated as privileged even without “admin” in their name?
3. Why do machine identities require owners, scopes, and rotation like human identities?
4. Against which threats does password hashing protect admin credentials?
5. Why is decryptable encryption inappropriate for storing login passwords?
6. What roles do unique salts and work factors play in offline guessing?
7. What operational trade-offs exist among Argon2id, bcrypt, scrypt, and PBKDF2?
8. Why should admins use unique passwords and password managers?
9. Why is phishing-resistant MFA superior to phishable OTPs for high privileges?
10. How do passkeys/security keys bind authentication to an origin?
11. Why register backup authenticators while tightly controlling recovery?
12. What risks does separating daily identities from privileged identities reduce?
13. Which controls should a privileged access workstation enforce?
14. How does least privilege differ from JIT access?
15. How do PAM, credential vaults, and session brokers differ in role?
16. Why might the requester and approver of global admin operations need to be separate people?
17. Before what kinds of actions should step-up authentication be required?
18. How can stolen session cookies/refresh tokens bypass new MFA prompts?
19. Why does changing a password not automatically revoke all issued JWTs?
20. How can username-based lockouts be abused?
21. Why does high KDF cost require bounded concurrency and queues?
22. How should break-glass remain independent of a failing IdP while still enforcing authentication?
23. What evidence/dual control should privileged account recovery require?
24. Why should human passwords never be used for service accounts or CI/CD?
25. How does an independent audit sink protect evidence from a compromised admin?
26. When an admin password hash leaks, is rehashing enough? When is a reset needed?
27. When a refresh token leaks, where must revocation occur to actually block usage?
28. Which signals can indicate an attacker established persistence after compromising an admin?
29. Besides email, what permissions and credentials must offboarding revoke?
30. How can break-glass and recovery be tested without leaving a permanent backdoor?

**Key takeaway:** **Protecting privileged accounts means protecting the entire path from identity to permissions and sessions.** Use dedicated password KDFs with unique salts and appropriate costs when password login exists; require phishing-resistant MFA; separate administrative accounts and devices; grant least privilege preferring JIT and approvals; protect sessions/tokens; build dual-control recovery and break-glass; govern machine identities; and write independent, secret-free audits. On compromise, revoke sessions and credentials, hunt for persistence, and assess every resource the account could access.
