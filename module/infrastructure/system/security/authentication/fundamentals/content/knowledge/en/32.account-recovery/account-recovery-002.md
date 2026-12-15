# Recovery Factors — Factors Used to Recover Account Access

> **Chapter:** Account recovery  
> **Topic:** Recovery factor

A **recovery factor** is an accepted piece of evidence or method used by a system to help users regain access when they have lost, forgotten, or can no longer use their primary credentials. Examples include recovery codes, backup email addresses or phone numbers, a secondary authenticator, a passkey on another device, a backup security key, and a verified support workflow. A recovery factor can save users from permanent account lockout, but it can also become a shortcut for attackers to bypass passwords, MFA, or passkeys if it is substantially weaker than the primary sign-in method.

Recovery design must answer three questions: **what evidence shows the requester controls the account, how strong is that evidence, and after recovery, which credentials and sessions must be retained, replaced, or revoked?** Not every contact channel is an independent authentication factor. Email can be compromised alongside a password; SMS can be hijacked via SIM swap; recovery codes can be stored on the very device that was lost. Both independence and the likelihood of an attacker compromising multiple factors simultaneously must be evaluated.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting account recovery with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, SSO, and enrollment. The focus is on selecting, enrolling, protecting, using, and revoking recovery factors; defending against recovery abuse; and recovering accounts without weakening the overall authentication model.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain recovery factors and distinguish them from login credentials, contact channels, and identity proofing.
2. Evaluate the strength, independence, and compromise risks of each recovery factor type.
3. Design a backup recovery factor set tailored to account value and user capabilities.
4. Safely enroll, verify, store, rotate, and revoke recovery codes or backup authenticators.
5. Design a recovery flow bound to subject, purpose, expiration, and attempt limits.
6. Prevent attackers from using email, SMS, helpdesk, or account linking as a bypass around MFA/passkeys.
7. Apply step-up, delays, notifications, session restrictions, and risk-based review.
8. Build a test plan covering factor loss, factor compromise, replay, race conditions, and recovery abuse.

## 2. What Is a Recovery Factor?

When a user cannot sign in via normal methods, the system needs an alternative verification mechanism to determine whether they are authorized to recover the account. A recovery factor is one such piece of evidence. It may be a pre-issued secret, another authenticator, a verified contact channel, or evidence evaluated through a support workflow.

A recovery factor is not necessarily used for everyday sign-in. A recovery code may be used only once when a security key is lost; a backup email may only receive recovery notifications or links; a recovery contact may assist with confirmation in a multi-party workflow.

### 2.1. Distinguishing Key Concepts

| Concept | Role | Example |
| --- | --- | --- |
| **Primary authenticator** | The method the user normally uses to sign in | Passkey on a phone |
| **Backup authenticator** | A second authenticator to continue signing in if the primary device is lost | Backup security key |
| **Recovery factor** | Evidence used in an access recovery workflow | Recovery code or backup channel |
| **Contact channel** | Channel used to send notifications or instructions | Email, phone number |
| **Identity proofing** | Verifying the requester is the individual or organization they claim to be | Cross-checking records against an authoritative source |
| **Recovery process** | The end-to-end workflow for deciding and executing recovery | Verification, waiting period, revoking old factors, issuing new factors |

A verified email does not automatically constitute strong identity evidence. It only proves the user can access the mailbox at the time of verification, within the risk profile of the email provider and how that email account is protected.

### 2.2. Recovery Is Not Simply a Password Reset

A user might lose a passkey while still knowing their password; lose a phone while still holding a security key; lose all authenticators while still having recovery codes; or suffer an account compromise where the attacker changed the recovery channel. Each case requires a different workflow.

Recovery may involve restoring identity, issuing new credentials, revoking old credentials, terminating sessions, auditing linked identities, and restoring memberships. Changing only a password may not suffice if an attacker still holds refresh tokens, passkeys, or API keys.

## 3. Recovery Factor Design Principles

### 3.1. Do Not Create a Weaker Bypass

If sign-in requires a phishing-resistant passkey but recovery only requires email access, an attacker can bypass the passkey by compromising the mailbox. In that case, the effective assurance of the account is bounded by the weakest recovery path.

Recovery must provide assurance commensurate with the account's impact. If sufficiently strong recovery factors cannot be provisioned, human review, waiting periods, post-recovery privilege restrictions, or supplemental verification may be needed.

### 3.2. Evaluate Independence

Two factors increase confidence only when their compromise risks do not completely overlap. For example:

- A password and an email account reusing the same password can be compromised together;
- A phone hosting an email app, SMS, and TOTP does not constitute three independent devices;
- Recovery codes stored on the same lost phone can be lost alongside the authenticator;
- Two security keys kept in separate physical locations typically provide better physical independence.

Do not merely count factors. Examine where they are stored, who has access to them, whether they share a recovery path, and what happens if one device is compromised.

### 3.3. Availability and Accessibility

Recovery must remain usable under real-world failure conditions. Do not rely exclusively on a single phone number when users may change numbers or lose a SIM; do not depend exclusively on a single device when that is the exact device lost. Provide sufficiently secure backup options along with storage guidance before an incident occurs.

### 3.4. Restrict Privileges After Recovery

Immediately following successful recovery, the system can enforce a protection window:

- Revoke old sessions and refresh tokens;
- Require re-enrolling MFA/passkeys;
- Temporarily restrict changing email, payment destinations, or administrative roles;
- Send notifications through a still-trusted old channel;
- Monitor sign-ins and sensitive actions for a defined period.

Waiting periods or restrictions must be risk-based, clearly explained, and paired with an escalation path for legitimate cases.

## 4. Types of Recovery Factors

No single factor fits every user. Each option carries distinct strengths, limitations, and operational requirements.

| Type | Usage | Strengths | Risks/limitations |
| --- | --- | --- | --- |
| **Recovery code** | Enter a pre-issued single-use code | Independent of network or the lost device | Can be photographed or stored insecurely; must be protected as a secret |
| **Backup passkey** | Use a passkey on another device or authenticator | Phishing-resistant when WebAuthn is implemented properly | Can be lost with the device; passkey sync depends on the ecosystem account |
| **Backup security key** | Use a second physical key | Isolated from the primary device; can be phishing-resistant | Can be lost or damaged; must be stored safely |
| **Backup TOTP** | Use a second authenticator or backup secret | Works offline | Seed is a long-lived secret; codes can be phished/relayed |
| **Email recovery** | Receive a link or confirmation at a backup mailbox | Easy to use and widely available | Mailbox can be compromised; not inherently stronger than MFA |
| **Phone/SMS recovery** | Receive an OTP via a verified number | Common and accessible | SIM swap, port-out, SMS forwarding, number loss |
| **Recovery contact** | A designated person confirms per workflow | Can help users who lost all devices | Social engineering, collusion, contact unavailability |
| **Helpdesk/administrator review** | Staff verify following policy | Supports cases where all factors are lost | Insider risk, impersonation, and inconsistent processes |
| **Certificate/PKI recovery** | Use a certificate or certificate re-issuance flow | Fits managed device environments | Requires PKI, revocation, and private key protection |

## 5. Recovery Codes

A recovery code is a pre-generated random secret issued to users for use when they lose their primary sign-in method. It is often a practical option because it does not require a working phone, mobile network, or mailbox at recovery time.

### 5.1. Code Generation

- Use a CSPRNG with sufficient entropy;
- Generate one or more distinct codes; never use sequential codes;
- Do not embed user IDs, email addresses, or predictable values;
- Display once upon creation or regeneration;
- Do not send recovery codes over unprotected email or chat;
- Never write plaintext codes to logs, analytics, or support tickets.

### 5.2. Server-Side Storage

If the server only needs to verify user-submitted codes, it can store a secure hash of each recovery code instead of plaintext. When the user submits a code:

1. Normalize the format according to defined rules;
2. Find the matching record via a secure lookup mechanism;
3. Compare hashes using an appropriate method;
4. Verify account, purpose, state, and expiration;
5. Atomically consume the code;
6. Write an audit entry without logging the code.

For high-entropy codes, an appropriate cryptographic hash can be used for lookup storage; do not mechanically apply slow password hashing if the design requires looking up random tokens. Choose the scheme based on your threat model and vetted libraries.

### 5.3. One-Time Use and Anti-Replay

A recovery code must only be accepted once. Checking and marking the code as consumed must be atomic so two concurrent requests cannot use the same code. Rate-limit failed attempts by account, IP/device signals, and service-wide.

### 5.4. Regenerating Code Sets

When a user generates a new set of recovery codes:

- Invalidate all remaining codes from the old set;
- Display the new set once;
- Require sufficiently strong authentication before issuance;
- Send a notification to the registered channel;
- Record the timestamp and actor.

Do not leave old and new sets active indefinitely if the user believes the old set was exposed.

## 6. Backup Passkeys and Security Keys

Passkeys/WebAuthn can serve as either primary sign-in or a backup mechanism. Users can enroll multiple passkeys across different devices or add a physical backup security key.

### 6.1. Backup Passkeys

Backup passkeys should be enrolled while the user still holds a trusted authentication method. The RP verifies the registration ceremony per WebAuthn: challenge, origin, RP ID hash, credential ID, and flags according to policy. The private key stays on the authenticator; the server stores the public key and required metadata.

Ecosystem-synced passkeys can assist recovery when changing devices, though usability depends on the sync account, device, and provider policies. Never assume every passkey is synced or every device recovers identically.

### 6.2. Backup Security Keys

For high-value accounts, two security keys can be provisioned:

- One key for daily use;
- One backup key stored in a separate, secure location;
- Both enrolled on the same account through an authenticated workflow;
- Labeled so the user can identify and revoke the right key;
- Periodically tested to ensure the backup key still works.

Do not keep the backup key permanently plugged into the primary device if the goal is physical risk separation.

### 6.3. Losing One Passkey

If another passkey remains, the user can authenticate with the remaining key, revoke the lost credential, and enroll a replacement. If no factor remains, transition to another recovery flow with appropriate assurance; never allow support to attach a new passkey based solely on email.

## 7. TOTP and Backup Authenticators

TOTP can serve as a recovery option if the user has enrolled an independent authenticator. The TOTP secret is a long-lived secret; anyone holding the seed can generate valid codes.

### 7.1. Using a Secondary Authenticator

Users can enroll TOTP on a backup device while signed in and verified. Each authenticator should have its own record so users can remove a single device without resetting all MFA.

### 7.2. Storing Secrets

The server must protect TOTP seeds with appropriate encryption and separate key management. Never log provisioning URIs or seeds. If the system keeps only one copy of the secret, database backups and key management must be accounted for in disaster recovery.

### 7.3. Limitations of TOTP

TOTP is easy to deploy, but codes can be phished or relayed in real time. Do not treat TOTP as phishing-resistant. For privileged accounts, prefer passkeys/security keys or methods offering stronger assurance.

## 8. Email Recovery

Email recovery typically sends a link or code to a previously verified address. This is a useful channel, but its strength depends on mailbox security and whether the email account itself is protected by MFA/passkeys.

### 8.1. Usage Conditions

- The email must already be verified and bound to the account;
- Do not allow changing the email and immediately using the new email to recover the old account;
- Links/codes must have a dedicated purpose, short TTL, and single-use semantics;
- Never include passwords or new credentials in emails;
- Never create a privileged session solely from opening a link;
- Notify the old channel when recovery begins or completes.

### 8.2. Compromised Mailboxes

If an attacker controls the email account, email recovery becomes a takeover path. For sensitive accounts, require an independent factor, waiting periods, review, or post-recovery action restrictions. Never treat email recovery and email notification as two independent pieces of evidence.

### 8.3. Loss of Email Access

Users who no longer have access to their mailbox must have an alternative workflow such as a backup authenticator, recovery codes, or identity proofing/support. Never require them to access the very lost email account to prove they lost access to it.

## 9. Phone and SMS Recovery

SMS OTPs are accessible, but carry specific risks:

- SIM swap or port-out;
- Carrier staff subjected to social engineering;
- SMS forwarding or malware;
- Phone number recycling to another person;
- Roaming, lack of signal, or losing the number.

### 9.1. Managing Phone Numbers

Phone numbers must be verified before becoming a recovery factor. Changing a number must require authentication with an existing factor or a sufficiently strong recovery workflow. Never allow a user to change their phone number within an incomplete recovery session and then use the new number to self-verify.

### 9.2. OTP Controls

- Short TTL;
- Attempt and resend limits;
- Rate limiting by account, destination, and request source;
- Never reuse OTPs across purposes;
- Never log plaintext OTPs;
- Cooldowns and SMS bombing detection;
- Never let error messages leak whether an account exists.

### 9.3. Avoid Using SMS as a Universal Fallback

If policy requires phishing resistance, SMS OTP does not meet that requirement. SMS may be used for low-risk accounts or as one signal in a controlled recovery flow, but do not automatically downgrade every account's assurance level to SMS.

## 10. Recovery Contacts and Social Recovery

Some systems let users designate trusted contacts or a group of people to assist with recovery. This can help when users lose all devices, but care is needed to avoid turning friends or family into an easily social-engineered takeover point.

### 10.1. Designing Recovery Contacts

- Contacts must accept the invitation and verify their identity;
- Adding or changing recovery contacts requires strong authentication from the account owner;
- Notify existing channels whenever the contact list changes;
- Enforce a waiting period before a newly added contact can be used;
- Define how many contacts must confirm and quorum rules;
- Do not expose sensitive account data to contacts;
- Audit every request and decision.

### 10.2. Quorum and Independence

Where multiple contacts are needed, requiring two out of three can reduce single-contact compromise risk. However, contacts may belong to the same household, share devices, or be tricked together; headcount alone does not guarantee independence. Evaluate relationships, communication channels, and verification methods for each contact.

### 10.3. Preventing Collusion and Social Engineering

Recovery contacts only supply evidence according to workflow; they must never directly grant roles or credentials. Waiting periods, owner notifications, and independent verification may be needed before changing authenticators.

## 11. Helpdesk and Administrator-Assisted Recovery

The helpdesk can assist users who have lost all factors, but it represents a high-risk target for social engineering and insider abuse.

### 11.1. Required Workflow

- Verify identity using organization-approved evidence;
- Separate request intake from approval for sensitive accounts;
- Never rely on security questions based on public data as sole evidence;
- Never ask users to read out passwords, OTPs, or recovery codes;
- Never allow staff to know or set new passwords;
- Use time-bounded, purpose-bound, and audited recovery transactions;
- Send notifications to the old channel if still reachable;
- Restrict post-recovery privileges and revoke suspected sessions/tokens.

### 11.2. Do Not Turn Support into a Bypass

If someone can call the helpdesk, provide a name, email, and a few personal details to strip MFA, attackers will target the helpdesk. Workflows must resist impersonation, log exception justifications, review actions, and monitor anomalous requests.

### 11.3. Break-Glass Accounts

Organizations may need emergency accounts for IdP outages or authentication system failures. These accounts must be few in number, least-privileged, stored with controlled credentials, subject to dual approval, independently audited, and periodically rehearsed. Never use break-glass accounts as an everyday recovery convenience.

## 12. Evaluating Recovery Factor Strength and Independence

Factors should not be ranked solely by a rigid strong/weak table. Evaluation depends on the account, threat model, device, channel, and workflow.

| Factor | Phishing resistance | Device/channel dependency | Key considerations |
| --- | --- | --- | --- |
| Recovery code | Not inherently phishing-resistant | Depends on storage location | High-entropy secret, one-time use |
| Passkey/WebAuthn | Can be phishing-resistant via RP ID/origin | Authenticator and accessibility | User verification, sync, and backup devices |
| Security key | Can be phishing-resistant | Physical key | Independent storage and revocation workflow |
| TOTP | Weak against phishing | App and seed | Seed compromise, relay, and backups |
| Email link | Not inherently phishing-resistant | Mailbox | Email security and account linking |
| SMS OTP | Weak against phishing | Number/SIM/carrier | SIM swap, port-out, and number recycling |
| Recovery contact | Depends on workflow | Contacts and their channels | Social engineering and collusion |
| Helpdesk | Depends on proofing/controls | Staff and workflow | Insider risk, consistency, and audit |

For high-value accounts, recovery typically requires layered evidence and post-recovery restrictions. For low-risk accounts, simpler flows may be acceptable, though replay, brute-force, and account enumeration defenses are still required.

## 13. Recovery Flow and Transaction Binding

A recovery factor is only one part of the workflow. A general flow:

~~~mermaid
flowchart TD
    A["User requests recovery"] --> B["Create recovery transaction"]
    B --> C["Check account state and rate limit"]
    C --> D["Select appropriate factor/evidence"]
    D --> E["Verify proof and purpose"]
    E --> F{"Meets policy?"}
    F -->|"No"| G["Reject / review / try valid option"]
    F -->|"Yes"| H["Apply delay or approval if needed"]
    H --> I["Revoke or replace lost credential"]
    I --> J["Create new credential and limit session"]
    J --> K["Notify, audit, and monitor"]
~~~

### 13.1. Recovery Transaction

Transactions should bind:

- Subject/account reference;
- Specific purpose: reset password, replace MFA, recover passkey, or change contact;
- Factor used and verified evidence;
- Creation and expiration timestamps;
- Attempt count and status;
- Tenant/client if the account spans multiple organizations;
- Intended recovery action;
- Actor or reviewer, if any.

A password recovery link must not be allowed to add a passkey or change an email if its purpose does not permit it. If the user changes goals mid-flow, create a new transaction and re-verify per policy.

### 13.2. Account Binding

Do not let a user enter an email address and receive a recovery token without proving its association with the account. Tokens must be bound server-side to a resolved subject, not merely to an email string from the request.

### 13.3. One-Time Consumption and Race Conditions

Factor verification, state updates, and token consumption must be atomic. Two concurrent requests must not both recover an account or issue two new credentials from a single proof. Provide idempotency for retries after timeouts without permitting replay.

## 14. Post-Recovery Actions

Successful recovery does not mean everything returns to its prior state. Credentials and sessions that an attacker may have controlled must be addressed.

### 14.1. Revocation Based on Cause

- Lost phone: revoke authenticators/credentials tied to that device;
- Lost security key: revoke the corresponding credential ID and check remaining keys;
- Compromised email: stop trusting that email; consider changing contacts and revoking sessions;
- Suspected password exposure: reset password, revoke refresh tokens and sessions per policy;
- Full account compromise: revoke all related sessions/tokens/API keys/certificates and inspect linked IdPs.

### 14.2. Post-Recovery Sessions

A limited recovery session may be issued permitting only:

- Setting a new password or passkey;
- Enrolling backup MFA;
- Viewing recovery status;
- Completing mandatory steps.

Do not allow a recovery session to access sensitive data or change payment destinations/roles before enrollment and any required protection window are completed.

### 14.3. Notifications and Alerts

Notify channels registered prior to recovery if still trusted, as well as new channels once verified. Messages should state the timestamp, changes made, and how to report if the user did not initiate the request. Never include passwords, OTPs, recovery codes, or tokens.

### 14.4. Waiting Periods

For high-risk changes, a cooldown may apply before permitting subsequent actions. Waiting periods do not replace verification; they create an opportunity to detect and respond if recovery was initiated by an attacker. Provide an escalation path when users genuinely need emergency access.

## 15. Account Recovery in SSO and Multi-Tenant Environments

In federated systems, an RP might not manage user passwords. Recovery typically happens at the IdP; the RP must handle its own sessions, linked identities, and memberships.

### 15.1. Recovery at the IdP

Users recover their accounts at the IdP. The RP only receives a fresh authentication result after the IdP verifies them. The RP should not create its own weaker recovery path that bypasses IdP policy when identities are centrally managed.

### 15.2. Lingering RP Sessions

A user may recover their account at the IdP while old RP sessions remain active. Organizations need logout/revocation protocols, session versioning, or account state checks to revoke old sessions within SLA.

### 15.3. Multiple Tenants

A user may hold memberships across multiple tenants. Global account recovery must not automatically reinstate a membership previously revoked in a specific tenant. After recovery, the RP must still check current membership and authorization.

### 15.4. Compromised Linked Identities

If a linked IdP is compromised, consider unlinking it, revoking sessions, and requiring re-verification. Never automatically transfer ownership to another IdP solely because email addresses match.

## 16. Attacks Against Recovery

| Threat | How it happens | Controls |
| --- | --- | --- |
| **Email takeover** | Attacker compromises mailbox and uses recovery link | Independent factors, notifications, and delays |
| **SIM swap** | Attacker hijacks the phone number | Do not rely solely on SMS; verify number changes |
| **Recovery code theft** | Codes photographed or stored on the same device | Display once, hash server-side, revoke/regenerate |
| **Helpdesk social engineering** | Impersonating user so staff reset MFA | Proofing, dual control, audit, and training |
| **Recovery contact collusion** | Contacts deceived or colluding | Quorum, delays, owner notifications |
| **Account pre-hijacking** | Attacker pre-registers email/identity | Claim flow, identity binding, and credential reset |
| **Token replay** | Recovery link/code reused | TTL, purpose binding, one-time atomic consumption |
| **Enumeration** | Probing accounts via recovery responses | Generic responses and rate limits |
| **Brute force** | Guessing OTPs/recovery codes | Entropy, attempt limits, and monitoring |
| **Session persistence** | Attacker retains session after recovery | Revoke sessions/tokens and check version |
| **Factor replacement race** | Two requests replace recovery factor concurrently | Transactions/locks and reauthentication |
| **Recovery bypass** | Recovery weaker than sign-in | Commensurate assurance, review, and post-recovery limits |

## 17. Audit, Privacy, and Recovery Factor Governance

Recovery factors are sensitive security data. Systems must manage their lifecycle from enrollment through revocation.

### 17.1. Audit Events

Record:

- Factor enrolled, verified, used, replaced, or revoked;
- Recovery transaction started, approved, rejected, or expired;
- Actor, reviewer, tenant, and purpose;
- Timestamp, outcome, and reason code;
- Sessions/tokens revoked;
- Notifications sent and delivery status;
- Policy version and proofing method.

Never log raw recovery codes, OTPs, TOTP seeds, private keys, activation tokens, session cookies, or refresh tokens.

### 17.2. Displaying Factors to Users

Security settings pages can display:

- Factor type;
- User-defined label;
- Registration and last-used timestamps, if available;
- Active/revoked status;
- Guidance for creating or storing backup options.

Do not display old secrets or recovery codes. Do not present user-agent strings or IP locations as definitive device names.

### 17.3. Retention and Access Control

Restrict who can view recovery events. Retain audit logs long enough for investigations per policy, without holding raw proofs or identifying data beyond their purpose. Periodically review helpdesk/admin permissions and revoke access when staff change roles.

## 18. Recovery Factor Pseudocode

### 18.1. Using a Recovery Code

~~~text
use_recovery_code(account_ref, code, transaction):
    require transaction.account_ref == account_ref
    require transaction.purpose == ACCOUNT_RECOVERY
    require transaction.status == PENDING
    require now < transaction.expires_at
    enforce_attempt_limits(account_ref, request_context)

    begin transaction
    record = find_recovery_code_for_update(account_ref, secure_lookup(code))
    require record exists
    require record.status == UNUSED
    verify_code_hash(code, record.hash)
    mark_code_consumed(record)
    mark_recovery_proof_verified(transaction)
    commit

    continue_recovery_with_limited_session(transaction)
~~~

### 18.2. Replacing a Lost Factor

~~~text
replace_lost_factor(account, old_factor_ref, new_factor_proof):
    require account_is_eligible_for_recovery(account)
    require recovery_policy_satisfied(account)
    verify_new_factor_registration(new_factor_proof)

    begin transaction
    lock_account_security_state(account)
    require old_factor_belongs_to_account(old_factor_ref, account)
    revoke_factor(old_factor_ref)
    bind_new_factor_to_account(new_factor_proof, account)
    revoke_sessions_and_tokens_required_by_policy(account)
    record_audit_without_secrets(account)
    commit

    notify_existing_verified_channels(account)
~~~

This pseudocode illustrates principles only. Implementations must handle factor uniqueness, concurrent updates, notification retries, key management, recovery policy, idempotency, and external operations outside the database.

## 19. Testing Recovery Factors

Test in staging with simulated accounts, factors, and contacts. Never use real users' recovery codes or OTPs.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Recovery code | Valid unused code | Accepted for the intended purpose |
| Code replay | Reusing a consumed code | Rejected |
| Concurrent use | Two requests using the same code | Only one succeeds |
| Wrong account | Code from account A used for account B | Rejected |
| Wrong purpose | Email link used to add a passkey | Rejected |
| Expiry | Expired recovery token | Rejected |
| Brute force | Repeated incorrect guesses | Rate limiting/cooldown applied |
| Regeneration | Generating a new set of recovery codes | Old set invalidated |
| Backup passkey | Using a valid backup passkey | Verified for correct subject and RP |
| Lost key | Lost and revoked security key | That credential ID is no longer accepted |
| TOTP backup | Valid unrevoked backup seed | Verified per time window/policy |
| Email takeover | Mailbox controlled, but account requires independent factor | Cannot bypass policy |
| SIM swap | Phone number ownership transferred | Does not automatically swap recovery factor |
| Helpdesk | Caller knows only public information | MFA is not reset |
| Recovery contact | One contact confirms when policy requires quorum | Does not complete until quorum is met |
| Contact change | Email changed and immediately used for recovery | Blocked per policy/cooldown |
| Session revoke | Recovery due to compromise | Old sessions/tokens revoked within SLA |
| Limited session | Recovery succeeded but enrollment incomplete | Can access only permitted recovery functions |
| Tenant | Global account recovered after leaving tenant A | Does not reinstate tenant A membership |
| Notification | Factor added or recovery completed | Notification sent without secrets |
| Logging | Debug/trace enabled | No secrets, OTPs, codes, or tokens logged |

### 19.1. Security Invariants

- Recovery factors must be bound to the correct account and purpose;
- Single-use factors cannot be replayed or consumed twice;
- Recovery must not reduce assurance below account policy;
- New factors must not activate before the corresponding transaction is verified;
- Suspected sessions/tokens are handled per post-recovery policy;
- Helpdesk and recovery contacts cannot unilaterally grant access bypassing workflow;
- Membership/authorization is evaluated independently of account recovery;
- Never record recovery secrets in logs or notifications.

## 20. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Email as sole recovery for passkey accounts | Compromised mailbox bypasses passkeys | Independent factor or supplemental proofing |
| SMS as mandatory fallback for all accounts | SIM swap becomes a universal takeover path | Alternative methods aligned with assurance |
| Recovery codes not single-use | Replay and account takeover | Atomic consumption and revocation |
| Storing plaintext recovery codes | DB leak exposes all codes | Secure hash/reference |
| Generating new recovery codes while keeping old ones | Exposed codes still work | Revoke entire old set |
| Helpdesk resetting MFA by email/name | Social engineering | Proofing, dual control, and audit |
| Allowing contact changes within the same recovery | Attacker redirects channel and takes over account | Separate transactions, delays, and independent verification |
| Failing to revoke sessions after compromise | Attacker retains old session | Session/token revocation |
| Full-privilege recovery session | Attacker accesses account before enrollment finishes | Limited recovery session |
| Storing all factors on one device | Losing the device loses every factor | Diversify backup options |
| Recovery contacts without quorum | Tricking one person suffices for takeover | Quorum, delays, and owner notification |
| Recovery ignoring tenant checks | Recovered account regains prior scope improperly | Membership/authorization verification |

## 21. Production Checklist

1. **Threat model:** What is the account's value, and which factors/channels could an attacker compromise?
2. **Factor inventory:** How many active login and recovery factors does the user have?
3. **Independence:** Do backup factors share a dependency on one device, mailbox, or cloud account?
4. **Assurance:** Does recovery meet the required assurance for the account and action?
5. **Enrollment:** Are factors enrolled when the account is already strongly authenticated?
6. **Storage:** Are recovery codes/seeds/private keys protected, with secrets absent from logs?
7. **Purpose binding:** Are tokens and proofs bound to subject, tenant, purpose, and transaction?
8. **Expiry/replay:** Are TTLs, single-use semantics, atomic consumption, and attempt limits enforced?
9. **Contact security:** Are email/phone pre-verified, and do contact changes enforce reauthentication and appropriate delays?
10. **Helpdesk:** Are proofing, separation of duties, audit, and insider controls in place?
11. **Recovery session:** Are post-recovery privileges restricted until credential setup completes?
12. **Revocation:** Are lost/compromised sessions, refresh tokens, passkeys, certificates, and API keys addressed?
13. **Notification:** Do old and new channels receive appropriate secret-free notifications?
14. **Tenant:** Does recovery avoid reinstating revoked memberships or roles?
15. **Privacy:** Are evidence collection minimization, retention, and access controls clear?
16. **Testing:** Have replay, race conditions, SIM swap, mailbox takeover, helpdesk abuse, and account enumeration been tested?

## 22. Case Study Exercise

A learning platform requires instructors to sign in with a passkey. If they lose their phone, instructors can enter their email to receive a recovery link. The link lets them set a new password, add a new passkey, and keeps all existing sessions alive. Recovery codes are displayed on the profile page with no usage limit. The helpdesk can remove MFA if the caller provides an email and student ID.

**Tasks:**

1. Identify at least **eight vulnerabilities** across recovery factors, token lifecycle, helpdesk, and session management.
2. Design a backup recovery factor set for instructors: a second security key, recovery codes, and a support path.
3. Propose an email recovery workflow that does not turn the mailbox into a passkey bypass.
4. Define how recovery codes are stored, consumed, and regenerated.
5. Design a limited recovery session, old session revocation, and notifications to registered channels.
6. Write tests for replay, brute force, helpdesk social engineering, and concurrent recovery.

**Reference guidance:** Recovery must match required assurance; email cannot be sole evidence for sensitive accounts; recovery codes need entropy, hashing, and single-use semantics; helpdesk requires proofing; old sessions/tokens must be revoked per policy; recovery sessions only get restricted privileges.

## 23. Key Takeaways

- A **recovery factor** is backup evidence used to regain access; it can be a recovery code, backup authenticator, email/phone, recovery contact, or support workflow.
- Recovery weaker than sign-in becomes a bypass for attackers. Evaluate assurance, independence, and where factors are stored.
- Recovery codes need high entropy, one-time display, secure storage, attempt limits, and atomic one-time consumption.
- Email and SMS are convenient channels, but carry risks of mailbox takeover, SIM swap, and phishing; never assume they provide phishing resistance.
- Backup passkeys/security keys must be enrolled before primary factors are lost and must support individual revocation.
- Helpdesk and recovery contacts require proofing, privilege separation, auditing, delays, or quorum proportional to risk.
- After recovery, revoke lost or suspected compromised credentials, sessions, and tokens; limit sessions until new setup finishes.
- Recovery never automatically restores tenant memberships or authorization; current permissions must be checked independently.

Recovery is secure when users have genuinely usable backup options and the system ensures that **recovery evidence is sufficiently strong, bound to the right account, restricted to its intended purpose, and leaves no old credentials or sessions in an attacker's hands**.
