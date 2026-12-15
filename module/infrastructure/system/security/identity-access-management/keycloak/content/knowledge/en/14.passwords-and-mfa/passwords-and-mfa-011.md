# Preventing account recovery from downgrading authentication assurance

An account protected by a password and WebAuthn can still be taken over if someone calling support only needs an email, name, and employee ID to have MFA removed and enroll a new factor. The attacker never has to defeat WebAuthn; they walk through a weaker recovery path.

Account assurance must therefore be evaluated across the **entire credential lifecycle**: enrollment, use, replacement, revocation, and recovery. A strong login flow cannot compensate for a factor re-issuance workflow lacking strong evidence.

In Keycloak, tools such as credential reset, required actions, recovery codes, and session administration are building blocks for workflows. They do not automatically determine who is entitled to recover an account in every business situation.

This lesson explains how to design those boundaries in a centralized identity platform, independent of application languages or frameworks.

## 1. Start from what was lost and what proof remains

Do not lump every request into "reset MFA." Users may be in very different situations:

| Situation | Proof that may still exist | Problem to solve |
|---|---|---|
| Forgot password, still has WebAuthn or eligible factor | Bound credential still usable | Bind replacement credential per policy |
| Lost OTP phone, still has backup method | Password and recovery code or another credential | Replace the lost factor |
| Lost all factors, still has established recovery channel | Recovery codes/channel and appropriate verification data | Recover account commensurate with risk |
| Lost all factors and recovery channels | No sufficient online proof remains | Re-proofing or controlled support workflow |
| Suspected copied secret or stolen device | May still have valid access but compromise risk exists | Revoke credential and handle related sessions |
| Still has factors, wants to switch devices | Can authenticate at required level | Routine credential management, no weaker path needed |

NIST distinguishes replacing a credential while still able to authenticate from recovering access after losing the ability to authenticate at the target level. It also describes recovery methods such as recovery codes, recovery contacts, and identity re-proofing under matching conditions. [Account recovery in NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html).

Proper classification avoids two extremes: forcing users who still hold strong proof through unnecessary manual support, or letting users who lost all proof regain full privileges via an overly easy operation.

## 2. Assurance comes from the binding chain, not credential count

After recovery, an account might once again have a password and an OTP. That does not prove recovery preserved the original assurance level.

Consider this chain:

```text
Attacker controls email
        ↓
Uses email to set a new password
        ↓
Uses same email to get old OTP deleted
        ↓
Enrolls OTP on attacker's device
        ↓
Account still has two factors, now under new ownership
```

The weakness lies in the evidence accepted for changing credentials, not the OTP math.

Every time a new factor is bound, answer:

- Who is requesting the change?
- What proof links the requester to the account?
- Is that proof independent of the lost or suspected compromised factor?
- What does the result allow, and with what time bounds?
- Is the account owner notified through appropriate channels?

A successfully created new credential only proves the new device can use that credential. It does not prove the registrant is the legitimate owner if authorization to register was bypassed.

## 3. Commonly missed downgrade paths

| Weak path | Why it creates risk |
|---|---|
| Password alone lets user delete second factor | Anyone with the password can strip the remaining defense |
| Same email resets both password and MFA | One channel becomes the skeleton key to every credential |
| Helpdesk asks public facts | Outsiders can know or look up the answers |
| User changes recovery channel then immediately uses it | Temporary session hijacker redirects recovery to themselves |
| Deleting OTP in a Conditional MFA realm | Leaving zero credentials causes the MFA group to be skipped |
| Assigning registration required action treated as old MFA | Newly enrolled proof equated with previously provisioned factor |
| Weak fallback still receives high ACR | Apps and APIs cannot tell assurance was lowered |
| Password reset leaves risky sessions alive | Holders of old sessions or tokens keep access |
| Notification sent only to the newly changed address | True owner never learns recovery occurred |

Not every row happens in default Keycloak setups. These are hypotheses to test against your actual flows, account policies, and support procedures.

## 4. Tailor recovery policies to account level and actions

An account used only to read public content and a realm administrator account carry different takeover impacts. Policies should protect scopes proportionally rather than exposing one generic reset button for everyone.

Conceptual example:

| Group | Design requirements |
|---|---|
| Standard accounts | Pre-established backup methods and attempt limits |
| Sensitive-data accounts | Recovery proof and post-recovery privileges gated by risk |
| Administrators or privileged accounts | Stricter support flow; limited and monitored admin reset rights |
| Accounts with committed assurance standards | Recovery methods must satisfy the actually applicable profile/standard |

Never invent an internal LoA number and claim it equals a certified AAL level. To meet a profile like NIST, evaluate all requirements of that profile—including recovery methods, credential management, and notifications—not just a claim label.

While sufficient proof for sensitive access is still missing, systems can maintain a recovery-pending state permitting only operations needed to finish recovery. Enforce that at the backend or API, never solely by hiding UI buttons.

## 5. Prepare backup methods before losing factors

Recovery is far easier to control when accounts already hold backup paths issued inside a sufficiently strong context.

Options include a second credential, recovery codes, or a pre-verified recovery channel per policy. Each requires its own lifecycle: issuance, storage, replacement, revocation, and usage limits.

### Recovery codes in Keycloak

Keycloak supports Recovery Authentication Code Form as a second-factor backup inside configured flows. Codes are consumed using the feature's single-use mechanism. [Keycloak recovery codes](https://www.keycloak.org/docs/26.5.7/server_admin/index.html).

This is not a blanket bypass around all conditions. If policy demands password plus either OTP or recovery code, a recovery code satisfies only the permitted obligation in that slot.

Check that:

- Codes are issued while the user is in an authorized context.
- Users know how to store them safely, avoiding single points of failure with the primary factor.
- Consumed codes cannot grant access again later.
- Generating a new set handles the old set per policy.
- Wrong code attempts face limits and observability.

### Backup methods can share single points of failure

Two OTP apps cloning the same secret on two devices are not two independently revocable credentials. A recovery code stored inside the very phone that gets lost cannot assist recovery.

Similarly, recovery email, email password, and synced OTP backups tied to one cloud account can create concentrated risk. Evaluate true source independence rather than just counting method names.

## 6. Design recovery as explicit states

Use an architectural model like this:

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> RecoveryRequested: Recovery requested
    RecoveryRequested --> EvidenceChecked: Evidence verified
    EvidenceChecked --> RestrictedRebinding: Scoped credential replacement allowed
    RestrictedRebinding --> CredentialVerified: New credential verified
    CredentialVerified --> Normal: Policy completed and related state handled
    RecoveryRequested --> Rejected: Ineligible
    EvidenceChecked --> Rejected: Evidence insufficient
    RestrictedRebinding --> Expired: Timed out or abandoned
```

State names are suggestions for integrated systems, not built-in default Keycloak states.

### Recovery requested

Generate an internal transaction ID, look up the account while limiting enumeration, and classify the incident. Never grant credential replacement rights simply because someone knows a username.

### Evidence checked

Apply policy based on remaining factors, established channels, and account risk. If manual support is involved, require clear evidence and accountable operators.

### Scoped rebinding permission

Temporary rights should permit only the necessary action, carry short expiration, bind to the exact account/transaction, and never grant full application privileges.

### Verify new credential

Users must finish registration and test usage per appropriate mechanisms. Merely opening the configuration page is not completion.

### Complete and clean up related state

Revoke or replace old factors as decided, handle related sessions/tokens, send notifications, and commit audit records. Restore sensitive access only after all conditions pass.

Steps may span multiple systems. Handle errors and dropouts so an abandoned flow never leaves an account with full access despite incomplete verification.

## 7. Inspect the exact Keycloak mechanisms in use

### Reset Credentials flow

Forgot-password flows can include steps affecting other credentials. Never assume it only changes the password and always leaves OTP intact. Open the bound flow and inspect every execution, condition, and configuration.

Keycloak documentation notes that reset paths can prompt users to reconfigure OTP after following an email link. Thus, whether email access allows replacing both password and second factor must be evaluated against organizational policy. [Credential management and recovery in Keycloak](https://www.keycloak.org/docs/26.7.0/server_admin/).

### Required actions

Configure OTP or WebAuthn registration actions create credential-binding paths. They do not decide whether the person at the keyboard holds strong enough proof to deserve a new factor.

Assigning a required action after deleting an old factor can let someone holding only a password obtain a new factor. That may be intentional for onboarding, yet cannot be assumed to preserve the same assurance level for all accounts.

### Deleting credentials under Conditional MFA

If a flow prompts for OTP only when configured, deleting OTP causes the condition to evaluate false and skips the MFA group. A support action intended as a "device reset" ends up altering the authentication path.

After deleting or resetting credentials in lab tests, test login with remaining proofs to confirm no policy-bypass path opened.

### Account Console and AIA

Self-service adding or removing credentials must be guarded by re-authentication and appropriate levels. An old SSO session may not suffice to allow factor replacement.

When using Application Initiated Actions, check completion vs. cancellation, authentication recency, and effective policy. Never treat returning to the callback URL as proof a credential change succeeded.

## 8. Protecting recovery links and channels

Email links or recovery codes carry authorization to act. Anyone holding the link can exercise whatever scope the system grants.

Define:

| Property | What to protect |
|---|---|
| Purpose | Permit only the specific intended action |
| Account | Target cannot be switched to another user |
| Lifetime | Long enough for the workflow, never arbitrarily prolonged |
| Reuse | Check and block replay per supported mechanism |
| Redirect | Return only to permitted addresses |
| Transaction binding | Avoid cross-request or multi-tab confusion |
| Storage and logs | Never log raw action tokens or codes |

Verify single-use and expiration behavior on your exact Keycloak version and action token type. Do not assume every emailed link shares an identical lifecycle just because it arrives via email.

### Changing a recovery channel is sensitive

If a user can switch their email to a new address and immediately use that address to reset all factors, changing email becomes part of an account takeover path.

Protect adding or changing channels, verify new channels, and notify previously known channels per policy. Never use control over a freshly supplied address as the sole link to the original account.

## 9. Helpdesk must not become an arbitrary factor

Support agents empowered to delete credentials effectively hold part of the decision over who enters an account. Design that privilege accordingly.

Practical rules:

- Scope admin permissions by realm, user groups, and allowed support operations.
- Separate intake from sensitive decisions when risk requires it.
- Use previously known contact channels, never just a phone number or email the caller just supplied.
- Never treat manager names, dates of birth, department names, or public data as strong secrets.
- Log transaction IDs, evidence categories, operators, and outcomes for audit.
- Provide escalation paths when proof falls short instead of skipping steps ad hoc.

Manager approval can serve as business context, not cryptographic proof that the person holding a new device is the account owner. Clarify exactly what role it plays in decisions.

Never ask users to share passwords, current OTPs, QR secrets, or private keys with support. Recovery must verify eligibility to replace factors without turning helpdesk into a collector of long-term secrets.

Privileged accounts may need independent approval or waiting periods under organizational policy. Enforce and log those controls; a written note saying "be careful" creates no real boundary.

## 10. Post-recovery review must include sessions and tokens

Revoking a credential does not mean active sessions terminated. Password resets must also not be relied on under a blanket assumption that all API access tokens are instantly rejected.

Procedures must explicitly settle:

| State | Post-recovery questions |
|---|---|
| Old credential | Revoked, retained, or only one specific credential replaced? |
| Backup credentials | Suspected exposed in same incident and needing replacement? |
| SSO sessions | Which sessions must end within scope? |
| Application sessions | Do clients receive and honor logout? |
| Refresh tokens | Can they keep minting fresh tokens? |
| Offline access | Requires separate incident handling? |
| Issued access tokens | By what mechanism and timeline do APIs stop accepting them? |
| Admin sessions or IdP links | Are other access paths still affected? |

If an incident is a misplaced device with no sign of unauthorized access, scope may differ from a leaked secret. Record the decision rather than assuming one reset fixes every layer.

For APIs validating JWTs locally, old tokens may remain accepted until expiration without supplemental revocation checks. When policy demands immediate cutoff of sensitive access, implement corresponding enforcement in apps/APIs.

### Never auto-elevate authentication context after recovery

A temporary session issued merely to re-enroll a credential must not receive a strong context ACR before qualifying conditions pass. Refreshing a token must not convert weak recovery into a fresh MFA event solely because the token has a new timestamp.

If using a status like `recovery_pending`, manage it on a trusted component and enforce it in backends/APIs by design. That is an integration choice, not an automatic protection gained just by writing a profile attribute.

## 11. Notifications and auditing detect fraudulent recovery

Notifications do not replace evidence verification, yet they alert account owners to unauthorized changes.

Define events requiring notification per policy:

- Recovery request accepted.
- Credential added, replaced, or revoked.
- Recovery channel modified.
- Backup codes re-issued.
- Recovery workflow completed or contested.

NIST requires notifications during account recovery and describes alerting previously recorded addresses to detect fraud. When adopting that profile, implement all related requirements rather than sending a single email only to the address that just received the reset link. [Account recovery notifications per NIST](https://pages.nist.gov/800-63-4/sp800-63b.html).

Notifications must state event type, timestamp, how to contest, and official support channels. Never include OTP secrets, backup codes, or reusable admin links.

Audit logs should correlate requester, operator, categorized evidence type, affected credential, session scope handled, and outcome. Avoid storing documents or personal data beyond organizational policy needs just to make logs verbose.

## 12. Testing with simulated account-takeover scenarios

| Test case | What to prove |
|---|---|
| Knows password only, lost OTP | Cannot self-delete or replace factor outside policy |
| Controls recovery email only | Does not gain blanket ability to swap every factor |
| Delete OTP in Conditional flow | Does not open login path violating MFA requirement |
| Configure OTP after reset | Distinguish fresh enrollment from authenticating with prior credential |
| Valid recovery code | Satisfies only permitted scope and consumes cleanly |
| Invalid or reused recovery code | Rejected and subject to attempt limits |
| Expired or reused link | Cannot continue replacing credentials |
| Change recovery address then reset immediately | Blocked by channel-change protections |
| Transaction A using account B's data | Cannot alter wrong credential or identity |
| Canceled or replayed callback | Does not record false completion or duplicate action |
| Abandoned mid-way after factor deletion | Account not left with full access lacking proof |
| Revoked old credential | Cannot authenticate outside policy |
| Compromised actor's old sessions/tokens | Handled within committed scope and timeline |
| Token in recovery state | Cannot call sensitive APIs like a completed session |
| Out-of-scope support agent | Cannot reset accounts outside responsibility |
| Contested notification | Handling workflow exists and is observable |

Use control accounts and isolated lab data. For example, after resetting OTP for U1, verify U2 is untouched and U1 has not regained elevated levels before meeting criteria.

Do not inspect only the "recovery complete" screen. Send direct requests to sensitive resources using sessions and tokens from before, during, and after the process to prove actual boundaries.

## 13. An evaluable sample workflow

Suppose a user lost their OTP device yet still has their password and pre-issued backup method:

```text
1. User initiates recovery transaction through an official channel.
2. System verifies remaining proofs per policy.
3. Grant short-lived, scoped permission strictly for binding a new credential.
4. Handle lost credential per revocation decision.
5. User enrolls and verifies new credential.
6. Re-check conditions to restore sensitive privileges.
7. Handle sessions/tokens per incident scope.
8. Send notifications and finalize audit log.
```

If step 2 lacks sufficient proof, the workflow branches to re-proofing or controlled support. It never silently degrades to "password only" just because the backup is unavailable.

If the user lost all methods, do not copy the workflow above and simply skip the backup-proof step. A decision grounded in alternative evidence matching account tier and identity-proofing history is required.

Assurance holds when credential-replacement rights stem from sound proof, recovery states carry no excessive privileges, and existing sessions are addressed deliberately. Keycloak provides the identity primitives, while end-to-end policy must guard both the login door and the door that binds new factors to an account.