# MFA Requirements for Privileged Accounts and Sensitive Operations

## 1. Why Is a Different Policy Needed Compared to Normal Login?

An account that only views personal notifications and an account that can grant administrative privileges to thousands of people do not cause the same level of damage if compromised. Similarly, a user logging in to check a balance does not carry the same risk as **changing a payout beneficiary, replacing a recovery address, or disabling MFA**. Both can occur within **the same session**, yet they should not be protected solely by the authentication decision made at the start of the session.

For example: an administrator logs in during the morning with a password and an OTP code. In the afternoon, the session is still valid, but the cookie is stolen. If the system allows whoever holds the cookie to provision additional admin accounts without re-verifying **identity, assurance level, and authorization to execute the transaction**, MFA at login failed to prevent the outcome.

An appropriate policy must answer four questions:

1. **Who?** Identity, role, and current permissions; is it a privileged account?
2. **What are they doing?** Logging in, reading data, changing permissions, exporting data, or altering security mechanisms?
3. **What assurance level?** At what level and at what point must the actor prove control of an authenticator?
4. **What other conditions apply?** Second-person approval, trusted device, transaction limits, authorization checks, and audit logging?

**Learning objectives:** Identify privileged accounts, build an MFA requirement matrix by permission/action, understand the differences between MFA at login, *reauthentication*, *step-up authentication*, and transaction authorization, and protect the privileged account lifecycle along with fallback paths. This covers **general authentication security**, independent of programming languages or products.

## 2. Distinguishing Identity, Authentication, Privilege, and Approval

| Concept | Question Answered | Example | Do Not Confuse With |
|---|---|---|---|
| **Authentication** | Who currently controls the authenticator bound to the account? | WebAuthn, password + OTP | Permissions to perform actions |
| **MFA** | Is there evidence from at least two different factor categories via a valid mechanism? | Cryptographic key with PIN activation, or password + possession token | Two passwords / two UI steps |
| **Authentication Assurance Level (AAL)** | What level of confidence does the authenticated session meet per standard requirements? | AAL2, AAL3 | An 'MFA enabled' flag on the account |
| **Authorization** | Does this account have permission to perform the specific action? | Only admins can assign roles | Successful MFA automatically granting permissions |
| **Reauthentication** | Does the user continue to control the account within the current session? | Re-verifying when a session is old or before a sensitive action | Always upgrading to AAL3 |
| **Step-up** | Is stronger authentication required than what the current session holds? | Upgrading from an AAL1 session to require AAL2 for data export | Entering one more OTP automatically reaching a higher level |
| **Transaction authorization** | Did an authorized person actually approve the **exact transaction contents**? | Confirming recipient, amount, and permission scope | Merely proving login occurred |

**MFA is a condition on the actor, not a substitute for checking permissions or transaction contents.** These boundaries must be maintained end-to-end from the UI down to the executing server.

```mermaid
flowchart TD
  A[User requests an action] --> B{Authorized to perform it?}
  B -->|No| C[Deny, do not just prompt for MFA]
  B -->|Yes| D{Session meets AAL and freshness?}
  D -->|No| E[Appropriate reauthentication / step-up]
  D -->|Yes| F{Action requires content approval?}
  E --> F
  F -->|Yes| G[Bind confirmation to exact transaction]
  F -->|No| H[Execute, write audit log]
  G --> I{Details/approval valid and unexpired?}
  I -->|No| C
  I -->|Yes| H
```

## 3. Identifying Which Accounts and Permissions Are Privileged

Privileged accounts are accounts with the **ability to cause impact beyond normal day-to-day duties**, not only accounts named `admin` or `root`. They must be classified by **actual permissions** and blast radius:

| Privilege Group | Example Permissions | Consequence if Compromised |
|---|---|---|
| **Identity / IdP administration** | Reset MFA, bind authenticators, create accounts, grant roles | Opens path to compromise many other accounts |
| **Infrastructure / cloud administration** | Create access keys, modify networks, delete data or backups | Widespread disruption, secret loss, destruction of recovery capability |
| **Data administration** | View/bulk-export data, modify data policies | Leakage or alteration of sensitive information |
| **Application / financial administration** | Edit payout beneficiaries, approve large payments, alter business rules | Financial loss, fraud |
| **Support staff with sensitive permissions** | Change recovery contacts, impersonate users for support, disable controls | Account takeover via helpdesk |
| **Service or automation accounts** | Highly privileged tokens/APIs, running scheduled jobs | Privilege compromise without interactive login |

**Service accounts** do not have a human holding a phone to tap MFA. For workload identities, you must use **machine authentication with keys/certificates or mechanisms designed for workloads**, grant least privilege, limit lifetimes, and protect the human who **issues/rotates credentials** with MFA. Do not arbitrarily assign an interactive OTP prompt to an automated machine and treat it as securely protected.

### 3.1. Classify by Consequence, Not Job Title

A junior support representative who has permission to **remove MFA for an executive** can be a high-risk link. Someone permitted to *read a single authorized record* does not necessarily share the same requirements as someone permitted to *export all data*. Both **scale of impact and privilege escalation paths** must be evaluated.

Operational principle: day-to-day work accounts and privileged accounts **should be separated** where appropriate; administrative permissions should be granted **just-in-time, for short durations, for the exact task**. Strong MFA does not replace **least privilege** or **segregation of duties**.

## 4. Threat Model for Administration and Sensitive Transactions

| Attack Vector | Typical Impact | Controls to Combine |
|---|---|---|
| Password and OTP phishing | Attacker logs into admin account | Phishing-resistant MFA, alerts, session limits |
| MFA fatigue / push bombing | User approves attacker-initiated request | Anti-spam, number matching, prefer phishing-resistant cryptographic keys |
| Session cookie theft | Attacker acts after user has authenticated | Session protection, reauth for sensitive actions, session revocation |
| Admin workstation compromise | Malware acts while admin has a valid session | Hardened admin workstations, EDR, least privilege, critical approvals |
| MFA reset via helpdesk | Attacker registers a new authenticator | Strong recovery, support RBAC, independent notifications, audit |
| Changing recipient/amount after approval | Right person authenticated, wrong transaction | Bind confirmation to immutable transaction parameters and server-side checks |
| IdP or role-granting account compromise | Grants privileges across many accounts | Strong MFA for IdP admins, separation of duties, JIT, and monitoring |
| Legacy API / flow abuse | Bypasses UI prompt while still invoking functionality | Enforce permissions and MFA conditions server-side, including APIs |

**Risk signals** such as IP, location, device, or login time only help decide whether additional checks are needed; they are **not authentication factors**. Someone on the office network can still be an intruder or be using a stolen cookie.

## 5. Choosing an Assurance Level Appropriate to Special Privileges

Per **NIST SP 800-63-4 (2025)**, an organization assesses the impact if an unauthorized person impersonates each **user population**, and selects an **initial** AAL: *low impact → AAL1; moderate → AAL2; high → AAL3*. It then performs a detailed risk assessment, documenting decisions, exceptions, and supplemental controls. This is a reference framework, **not a rule that every account containing the word admin in every organization must default to AAL3**.

| Level | Key Conditions When Building Policy | Meaning for Privileged Accounts |
|---|---|---|
| **AAL1** | May use an appropriate single factor | Usually not an acceptable stopping point for sensitive permissions |
| **AAL2** | Two factor categories or a valid multi-factor authenticator; cryptographic and replay-resistant mechanisms | Verifier **must offer** at least one phishing-resistant option per NIST 2025 |
| **AAL3** | Phishing-resistant public-key protocol, **non-exportable** private key, hardware protection, and other requirements | When risk is assessed high and AAL3 is applied, **full** compliance with the standard must be verified |

**Crucial detail:** NIST SP 800-63B-4 requires **offering** a phishing-resistant option at AAL2; specifically, **federal employees, contractors, and partners accessing US federal systems** are subject to mandatory phishing-resistant usage requirements. Other organizations may set stricter policies for admins. At AAL3, authentication **must** be phishing-resistant; merely adding TOTP or SMS to a password does not achieve AAL3.

A **synced passkey** can be phishing-resistant and fit AAL2 when meeting relevant requirements, but because its private key can be synced/exported, it is **not suitable for AAL3 under NIST 2025**. A physical key labeled FIDO2 is also **not automatically AAL3-certified**: you must verify non-exportable keys, hardware protection, activation/second-factor method, authentication intent, and other standard requirements.

### 5.1. Which MFA Methods Should Be Prioritized for Privileges?

| Method | Phishing-Resistant Property | Guidance |
|---|---|---|
| **WebAuthn/FIDO2 with appropriate user verification** | Yes when protocol and RP ID/origin are properly implemented | Prioritize for sensitive privileges; verify actual AAL |
| Qualified hardware cryptographic key with non-exportable key | Yes if protocol and configuration qualify | Consider for very high assurance requirements after vetting |
| Password + TOTP (app/token) | **Does not** resist real-time code relay | Better than password alone in many cases, but does not replace phishing-resistant requirements |
| Password + SMS/voice | **Does not** resist phishing; PSTN is restricted per NIST | Avoid as a fallback path for high privileges merely for convenience |
| Push Approve or number matching | Not inherently phishing-resistant | Number matching reduces blind approval but can still be socially engineered/relayed |

Do not evaluate only the login screen; evaluate **key enrollment, lost device, factor replacement, support accounts, revocation rights, and session termination**. A very strong login method can still be neutralized by an overly permissive email reset.

## 6. Placing MFA at Three Points in the Action Lifecycle

### 6.1. MFA at Login: Establishing Initial Assurance

When logging into a high-privilege account, require MFA **before issuing a privileged session**. A regular user session should not automatically become an admin session simply because the app renders an extra admin menu.

### 6.2. Reauthentication / Step-Up: Re-Verifying Before Raising Risk

Suppose a user is viewing a dashboard with a valid session. When requesting to **export all customer data**, the system must check the current AAL, the time of the most recent strong authentication, and risk indicators. If insufficient, require **reauthentication/step-up** using a method meeting the transaction's threshold. The additional check is meaningful only if **the server validates the result and binds it to the exact session/user**.

Reauth does not mean *always raising AAL*: a user may have to reauthenticate at the **same level** simply because the session is too old. Step-up also does not automatically create AAL3 by prompting for one more OTP; authenticator and protocol quality must meet the target level.

### 6.3. Transaction Authorization: Confirming What Will Change

A transaction may require both **MFA/reauth** and **approval of specific contents**. For example:

- Changing a payout recipient: confirm recipient name, destination identifier, amount, and scope.
- Granting an admin role: confirm **the grantee**, role, system, duration, and reason.
- Disabling a security policy: confirm **which policy**, which environment, effective time, and consequences.

The server must ensure the actor **approved the exact version of the transaction** before executing. If any sensitive field changes after confirmation, re-verification/re-approval must be required. **An OTP entered after viewing a transaction does not automatically guarantee transaction binding** unless the server ties the confirmation code to the specific payload and nonce.

```mermaid
sequenceDiagram
  participant U as Authorized User
  participant S as Service
  participant V as Verifier/IdP
  participant P as Independent Approver (if needed)
  U->>S: Request sensitive operation
  S->>S: Check role, scope, AAL, session age
  S->>V: Request step-up if needed
  V-->>S: Verified authentication result
  S-->>U: Display exact transaction contents for confirmation
  U->>S: Confirm specific transaction
  S->>P: Request independent approval if policy requires
  P-->>S: Approve/reject decision
  S->>S: Re-check permissions, payload, expiry, and nonce
  S-->>U: Execute or deny, record audit
```

**Dual approval** (*four-eyes principle*) and **MFA** solve two different problems: one limits individual abuse or error, while the other increases confidence in who is using the account. For high-impact actions, **both** are often needed rather than one replacing the other.

## 7. Policy Matrix by Role and Operation

An organization should build a table prior to deployment rather than applying a blanket rule like *everyone must enter an OTP on every click*. The table below is a **policy illustration**, not AAL assignments defaulted by NIST for each business process:

| Group / Operation | Example Risk Level | Recommended MFA / Reauth | Accompanying Controls |
|---|---|---|---|
| User viewing public information | Low | Login may not be required, per service goals | Restrict public data exposure |
| User viewing personal data | Moderate depending on data | Session authenticated at appropriate level, often AAL2 considered | Session and authorization controls |
| User **changing password / recovery email** | Higher than viewing | Recent reauth at time of change; sufficient MFA | Independent notification, delay/controls on high risk |
| User **adding/removing authenticators** | High due to future takeover risk | Re-verify per binding/recovery requirements | Authenticator history log, revocation, notification |
| Staff **bulk-exporting data** | Moderate to high | MFA/step-up per risk assessment and session freshness | Volume limits, DLP, audit logging |
| Support staff **resetting MFA for others** | High | Phishing-resistant MFA for support account; verify reset target | Separate privileges, dual control for special cases |
| Admin **granting/revoking special privileges** | High | Approved high-assurance method; reauth when needed | JIT/PAM, independent approval, audit |
| Admin **disabling logging/MFA or deleting backups** | Very high | Sufficient step-up, check latest permissions | Require approval and anti-self-approval controls |
| Service account rotating keys / API credentials | High depending on token permissions | MFA for the human managing the change; separate workload auth | Rotation, scope, approval, audit |

Here *high* is a **qualitative assessment of each operation**; do not infer that every transaction in that row **mandates AAL3**. NIST selects initial AAL based on impact to a **user population**, while transaction policy may mandate additional step-up/transaction authorization. All thresholds must be documented and consistent across the system.

### 7.1. Sample Policy in Business Language

```text
WHEN a user requests granting administrative privileges:
  - DENY if they lack a role permitting privilege assignment in that scope;
  - REQUIRE an authenticated session meeting the approved assurance level,
    and fresh enough for this action type;
  - IF missing: require reauthentication/step-up via a qualifying method;
  - DISPLAY target subject, role, system, duration, and reason;
  - REQUIRE an independent approver if impact exceeds threshold;
  - RE-VERIFY permissions, payload, approval validity, and session state;
  - EXECUTE once and log event without secrets.

This is a policy description, not executable code.
```

Crucial point: all conditions must be **enforced server-side**, including requests via APIs, mobile apps, or legacy access paths. Hiding buttons in the UI is not an authorization control.

## 8. Session Age, Reauthentication, and Stolen Cookie Risks

A session can persist after the device is no longer under the user's control. MFA at login only reduces risk during **session creation**; it does not eliminate **session hijacking** or impersonated actions once a session is stolen.

Per **NIST SP 800-63B-4 (2025)**:

| Level | Rules / Recommendations Regarding Session Lifetimes |
|---|---|
| **AAL2** | Must have an overall timeout and reauthentication; **recommended** overall max 24 hours, inactivity max 1 hour; specific rules apply when only inactivity timeout expires |
| **AAL3** | Overall timeout **mandated max 12 hours**; inactivity **recommended** max 15 minutes; reauthentication must meet AAL3 requirements |

Do not cite outdated figures from the **2017 edition of NIST SP 800-63B** as current rules. Nor do these limits mean a privileged operation should wait until session expiry to step up: policy can demand fresh authentication **immediately prior to the transaction**.

When using SSO/federation, the receiving service must not trust an *MFA enabled* flag in the user profile. It must verify **evidence of the recent authentication event**, such as the corresponding AAL/authentication context, authentication timestamp, issuer, audience, and assertion/token integrity under the applicable protocol. **`amr`/`acr` or similar claims are untrustworthy if merely self-asserted by the client or misinterpreted by the service.**

After someone is demoted, suspended, or reports a lost device, evaluate **how long issued sessions/tokens remain valid**, revocation capability, authorization caching, and permission checks at action time. A still-valid session must not retain revoked privileges.

## 9. Enforcing Least Privilege and Independent Approval

The following measures **complement** MFA rather than replace it:

1. **Separate regular and privileged accounts** where appropriate, avoiding leaving an admin session open all day while reading email or browsing the web.
2. **Least privilege:** roles hold only needed permissions, scoped to specific resources and environments; avoid granting org-wide admin rights for convenience.
3. **Just-in-time (JIT) / privileged access management (PAM):** grant privileges upon valid request, expire them quickly, and revoke upon completion.
4. **Segregation of duties:** requesters cannot self-approve high-risk operations; check for conflicts of interest and indirect permissions.
5. **Protected admin workstations:** endpoint controls, patching, environment isolation, and monitoring; FIDO keys cannot block malware manipulating the UI after the admin has logged in.
6. **Meaningful audit trails:** record who, what action, scope, timestamp, policy/reauth decision, and approver; never log passwords, OTPs, session tokens, or secrets.

**Do not equate granted permission with proper use of permission.** An admin can pass MFA and still make mistakes, be tricked into editing parameters, or abuse privileges. Approval separation and transaction binding help mitigate those outcomes.

## 10. Protecting Adding, Changing, and Recovering MFA for Privileged Accounts

A weak reset path can invalidate every investment in security keys. The following events must be treated as **high-risk events**:

- Adding an authenticator, changing recovery phone/email, re-issuing a key.
- Disabling one or more factors, deleting backups, changing MFA policy.
- Unbinding a registered device or transferring authenticator management rights.
- Account recovery when all factors are lost.

Per **NIST SP 800-63B-4**, binding a new authenticator after initial enrollment must authenticate the user at **the lesser of the maximum current AAL on the account or the maximum AAL the new authenticator will be used for**; after binding, a **notification must be sent via a mechanism independent of the binding transaction**. Recovery when all authenticators are lost is a separate **account recovery** process with IAL/AAL-based requirements; a single email OTP must not be treated as a high-AAL session.

### 10.1. Required Practices

| Event | Minimum Controls to Design |
|---|---|
| Admin adds a new key | Reauth per policy, binding verification, independent notification, audit |
| Admin loses primary key | Use a **pre-registered backup meeting the required level** or formal recovery; revoke lost key |
| Helpdesk receives MFA removal request | Verify via secure process, limit helpdesk permissions, do not trust caller ID/email alone |
| Recovery email/number change | Reauthenticate, verify new address, alert to another registered channel |
| Signs of unauthorized authenticator enrollment | Suspend/investigate, review sessions and privileges, revoke invalid authenticator |

Fallback methods **must not become an intentional policy bypass**: when policy requires phishing resistance for admin privileges, a *no key? use SMS to enter with the same privileges* button must be treated as a downgrade risk, not a simple UX improvement. If no compliant authenticator is available, **restricting access and running a recovery/investigation flow** may be required before restoring special privileges.

## 11. Emergency Accounts (Break-Glass) and Accessibility

Organizations may need emergency access to recover an IdP or infrastructure during a primary authentication outage. However, **break-glass is not a permanent MFA-exempt account for convenience**.

A proper process must define:

- **Activation conditions:** which incidents truly warrant emergency access and who has authority to decide.
- **Credential protection:** an authentication method independent of the failing component when feasible, with credentials kept secure and access split.
- **Permissions and duration:** only the scope needed for recovery, with mechanisms to revoke/return to normal state.
- **Monitoring:** immediate alerts when the account is used, tamper-evident audit logs, post-incident review.
- **Drills:** periodic testing so emergency accounts actually work rather than silently becoming a backdoor.

Users who cannot use biometrics, lack smartphones, or cannot operate USB keys need **compliant and accessible options**; do not push them onto weak reset paths. Consider security keys with PINs/alternative connectors, organization-issued devices, or tested equivalent methods. Accessibility and assurance are **two requirements that must be solved together**.

## 12. Three Policy Scenarios with Solutions

### Scenario A — Support Staff Asked to Disable MFA for an Executive

A caller claiming to be an executive says they lost their phone and demands support remove MFA immediately because they are in a meeting. Helpdesk has permission to change authenticators in the system.

**Analysis:** the caller could be an impersonator; helpdesk is a de facto privileged account. Policy must require support staff to strongly authenticate themselves, verify the requester via formal recovery, log the action in audit trails, and require extra approval if impact is high. **Do not treat urgency or caller ID as proof of identity.**

### Scenario B — Logged-In Admin Suffers Cookie Hijacking

An administrative session is properly created using FIDO2. Malware later steals the session cookie and sends a request to add a new admin account.

**Analysis:** MFA protected login, but session hijacking still happened. You must check permissions, require fresh step-up/reauth for sensitive actions, confirm target/role, enforce independent approval, and detect anomalous behavior. If the system only asks *is the cookie valid?*, controls are insufficient.

### Scenario C — Payout Account Changed After Approval

An employee passed MFA to approve paying Party A, but the request payload is altered to Party B before recording the transaction.

**Analysis:** authenticating the approver does not automatically verify payload integrity. Approval must be bound to the **specific recipient, amount, and transaction ID**, re-checked at execution time, prevented from changing post-approval, and logged in history. Above high-impact thresholds, combine with second-person approval.

## 13. Pre-Deployment Policy Testing

The following checks should be tested using **lab dummy accounts and synthetic data**, never by altering real permissions in production:

| Test | Expected Result |
|---|---|
| User without role directly calls admin-grant API | **Denied**, even after passing MFA |
| User with role but only low-AAL session | Required to step up to proper level, not executed early |
| MFA succeeded but session is too old for transaction | Reauthentication enforced per policy; client flags ignored |
| Approval code/challenge reused | Replay rejected, no duplicate task created |
| Recipient or role changed after approval | Old approval invalidated, forcing re-confirmation |
| Requester self-approves a dual-control transaction | Self-approval denied |
| Account has permissions revoked while session is open | New privileged actions denied immediately once policy takes effect |
| Changing MFA via API or legacy flow | Same checks as main UI, no bypass |
| All authenticators lost | Verified recovery; high privileges not restored solely by email request |
| IdP outage | Official runbook activated, MFA not disabled broadly |

### 13.1. Operational Metrics to Monitor

- Percentage of admin logins using **phishing-resistant** methods and percentage still using weak fallbacks.
- Count of privilege grant requests, step-up successes/failures, and failures due to expired sessions.
- Duration of JIT privileges, number of privilege exceptions, and inactive privileged accounts.
- Frequency of authenticator changes/recoveries, suspicious events, and session revocation time.
- Count of transactions denied due to missing permissions, missing reauth, or insufficient approvals.

Log only data needed for **detection and auditing**, with access controls, retention periods, and user notice per policy. Never log passwords, OTPs, session tokens, or recovery secrets.

## 14. Common Policy Mistakes

| Wrong Practice | Harm | Fix |
|---|---|---|
| 'Any admin account with SMS is secure' | Vulnerable to phishing/SIM swap; fails phishing-resistant policy | Assess risk, prioritize compliant WebAuthn/FIDO2 |
| 'One MFA login is enough for all transactions all day' | Hijacked or stale sessions retain high privileges | Reauth/step-up by session age and action |
| 'Having MFA enabled gives permission to execute transactions' | Unauthorized users gain improper privileges | Separate authentication and authorization, deny by default |
| 'Approving transactions with OTP needs no payload check' | Target/amount can be altered | Confirm and bind specific transaction parameters |
| 'Two OTPs equal AAL3' | Lacks non-exportable keys, phishing resistance, and AAL3 conditions | Choose standard-compliant authenticators/protocols |
| 'Support accounts are not admins' | Helpdesk can remove MFA for others | Treat reset rights as sensitive privileges |
| 'Changing email is a harmless profile update' | Changes recovery path, opens account takeover | Reauth and independent notification |
| 'Emergency accounts need permanent exemptions' | Becomes an unmonitored backdoor | Protect, restrict, audit, and drill break-glass accounts |
| 'Check MFA only on the web screen' | APIs/mobile apps can bypass | Enforce server-side across all flows |

## 15. Self-Assessment Exercises

### Exercise 1 — Separating Permissions and Authentication Level

An employee lacks permission to assign admin roles but uses a strong WebAuthn key to log in. They send a role-grant request via API. Should the system allow or deny it? Why?

**Answer:** deny due to lack of **authorization**. A high AAL proves authenticator control; it does not create role-assignment permissions.

### Exercise 2 — Does Step-Up Really Increase AAL?

A session was created with password + TOTP. The system prompts for an additional SMS code and claims it upgraded to AAL3. Point out the flaw and required properties of AAL3 authentication.

**Answer:** manually entered OTP/SMS is not phishing-resistant; it fails non-exportable private key and other AAL3 requirements. Step count does not determine AAL.

### Exercise 3 — Approving Wrong Payload

A manager authenticates with MFA to approve a money transfer, but the amount is modified after they click approve. Propose at least three controls to add.

**Answer:** display transaction details clearly, bind approval to payload/nonce, re-verify before execution; add independent approval if impact level requires.

### Exercise 4 — Admin Lost-Key Process

An admin loses their hardware key, still has email, and has no backup. Helpdesk proposes issuing an email OTP to restore full access. What is the risk, and which process should be used?

**Answer:** email can be a downgrade path to account takeover. Switch to **controlled account recovery**, verify per IAL/AAL requirements, then bind a new authenticator, revoke the old key, and notify/audit.

### Exercise 5 — Old Session After Demotion

An administrator is demoted to a regular user role yet still holds a previously issued admin session. Design a test proving the demotion takes effect even while the cookie remains alive.

**Answer:** send an admin operation request using the old session; the server must check current effective permissions and deny. Also evaluate session/token revocation, permission caches, and anomaly logs.

## 16. Privileged MFA Policy Approval Checklist

- [ ] Privileged accounts identified by **actual permissions**, including helpdesk, IdP admins, and API credential admins.
- [ ] Assurance level selected by impact and policy, not inferred from job titles or OTP step counts.
- [ ] Appropriate privileged accounts protected by **phishing-resistant MFA**; if AAL3 is required, full standard compliance verified.
- [ ] Everyday and admin privileges separated or provisioned **just-in-time** where feasible.
- [ ] Sensitive actions enforce **permission + session + MFA/reauth/step-up** checks, including on APIs/mobile apps.
- [ ] Password changes, recovery email changes, authenticators, and MFA policies treated as sensitive operations.
- [ ] Critical transactions approved for **exact payload**, with re-checks and anti-replay/anti-tampering controls.
- [ ] Broad-impact actions require **independent approval** where mandated and disallow self-approval.
- [ ] Session policies, revocation, timeouts, and permission changes enforced server-side.
- [ ] Secure backup/recovery exists without defaulting to email/SMS to preserve full high privileges.
- [ ] Break-glass is protected, alerted, audited, drilled, and revoked after incidents.
- [ ] Bypass/API testing, metric monitoring, and periodic review schedules exist for risks and exceptions.

## Official References

- [NIST SP 800-63-4 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63.html): impact analysis by user population and initial AAL selection.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL2/AAL3 requirements, phishing resistance, non-exportable keys, and reauthentication.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session limits, inactivity timeouts, and reauthentication.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding/replacing authenticators, recovery, revocation, and notifications.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA for admins, sensitive actions, recovery, and factor changes.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication after risk events.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, server-side permission checks, and deny by default.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): binding approval to transactions, preventing payload tampering, and server-side verification.
