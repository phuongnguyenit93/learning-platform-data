# Recovery versus Authentication: How Account Recovery Differs from Authentication

A login system can check passwords, MFA, and passkeys very strictly and still suffer account takeover through the "I no longer have this device" button. Therefore, when designing account recovery, the first question is not how to send a code, but: **is this flow authenticating a still-valid credential, or is it allowing replacement of the basis used for authentication?**

This lesson distinguishes authentication from account recovery, shows the relationship between the two mechanisms, and explains how to set permission boundaries when a user loses a password, MFA, a passkey, or an authentication device.

## 1. Two Different Purposes, Possibly Using the Same Kind of Evidence

**Authentication** is the process of checking whether a principal satisfies the account's current authentication policy. For example, the system accepts a registered passkey or requires a password combined with an MFA factor.

**Account recovery** is the process of regaining access or re-establishing authentication capability when the user can no longer complete the normal path. This flow may allow setting a new password, replacing an MFA factor, re-enrolling a passkey, or handling total device loss.

Authentication asks:

> "Does this request present evidence accepted by the current policy to sign in?"

Recovery asks:

> "In a situation where normal evidence is missing, what basis is sufficient to allow restoring access or changing how the account is authenticated?"

Recovery still must verify evidence. It is not an unauthenticated free pass. The difference lies in **the role of the evidence and the permissions granted after verification**, not merely whether the UI has a code-entry box.

For example:

- A user still has a valid passkey and signs in with that passkey: this is authentication.
- A user no longer has the required login factor and uses a pre-issued recovery code to replace the lost factor: this is a recovery path.
- An email link can be a product's primary sign-in method, or it can only permit resetting a password. Two links can look identical while serving two different policies.

Button labels like "Sign in", "Forgot password", or "Recover account" are not enough to determine the security nature of a flow.

### Authentication Is Also Not Synonymous with Authorization

**Authorization** decides what a principal is allowed to do after providing evidence.

Signing in successfully does not necessarily allow changing all security settings. To change a recovery email, remove MFA, or add a passkey, the system may require re-authentication, fresher evidence, or a higher assurance level.

Similarly, successfully verifying a recovery link does not automatically mean being allowed to read all data or execute transactions. Permission to replace a password must be granted intentionally.

## 2. Comparison by Security Decision

| Aspect | Normal Authentication | Account Recovery |
| --- | --- | --- |
| Problem to solve | Verify sign-in ability under the active policy | Handle the user lacking necessary means to access |
| Starting point | Has credentials matching a supported sign-in path | Missing part or all of the credentials for the normal access path |
| Evidence | Password, passkey, MFA factor, or configured mechanism | May use remaining factor, recovery code, pre-registered channel, or additional verification process |
| Primary decision | Accept or reject the authentication request | To what extent to allow recovery, and which factor may be replaced |
| Typical outcome | A session with a defined authentication context | Limited permission for a recovery operation, then credential update per policy |
| Prominent risks | Credential theft, MFA bypass, session hijacking | Replacing victim's credentials with attacker-controlled ones |
| Necessary controls | Factor checks, brute-force protection, session protection | Alternative evidence checks, permission scoping, abuse prevention, controls over factor changes and old sessions |

This table describes design roles; it does not assert that every product must implement a separate recovery flow. One mechanism may support multiple purposes, but the server side must still know **what it is deciding**.

For instance, someone who forgot their password but still has a passkey can sign in normally. If they want to set a new password afterward, they go through the credential-change policy. One should not assume every "forgot password" case needs to use a weaker evidence path.

## 3. Consider What the User Still Controls

"Lost device" does not adequately describe the security situation. That device might contain a passkey, an MFA code-generator app, an email app, an active login session, or all of these.

Three questions must be separated:

1. Which normal sign-in paths accepted by policy does the user still have?
2. Which pre-registered or pre-approved recovery evidence does the user still have?
3. Which change permissions is that evidence sufficient for?

| Situation | What Needs to Be Determined | Potentially Suitable Handling |
| --- | --- | --- |
| Forgot password, valid passkey remains | Does the passkey satisfy the account's sign-in policy? | Sign in with passkey; apply password-change policy if the user needs one |
| Has password, lost MFA app | Is there another MFA factor or registered recovery code? | Use the approved alternative path; if none exists, initiate recovery |
| Lost phone containing passkey | Is there a passkey on another device, an accessible synced copy, or another valid factor? | Determine remaining sign-in capability before allowing passkey replacement |
| Active session remains on old computer | Does the session have sufficient trust and fresh evidence to allow changing factors? | May support part of the process; do not assume an old session has enough authority to remove MFA |
| Lost all factors, only email access remains | What is email used for, and is it sufficient for this risk level? | Apply corresponding recovery policy, add controls, or reject if grounds are insufficient |
| Account locked due to policy violation | Is the lock due to forgotten credentials or an administrative decision? | Separate recovery from the unlock review process |

Successfully recovering a password does not automatically reverse an account suspension decision, restore admin roles, or reinstate a revoked permission.

### A Recovery Code Is a Security Secret

A pre-issued recovery code can serve as an alternative credential in a product's design. It must be protected commensurately with the permissions it unlocks.

If a user stores the code in the same mailbox used to receive password reset links, both sources of evidence can be lost together when the mailbox is compromised. One should not simply count "two steps" and conclude they are two independent layers of protection.

## 4. Evidence of a Communication Channel Is Not Full Proof of the Account Holder

In recovery, it is very easy to jump from a narrow conclusion to an overly broad decision.

| What Was Just Checked | Conclusion That Can Be Drawn | What Has Not Been Proven |
| --- | --- | --- |
| Entered correct code sent to registered email | Principal can access that email channel at verification time, within that mechanism's limits | Principal is the legitimate user, mailbox is uncompromised, all other factors may be removed |
| Entered correct SMS code | Principal received the code via that phone number at that time | No number porting, SIM swap, or unauthorized forwarding occurred |
| Holds cookie of an existing session | Request carries session information recognized by the server | Active operator is the account holder or just performed fresh authentication |
| Knows date of birth, address, or company name | Principal knows those data points | Principal has control over the account |
| Has matching identity documents | Part of an identity-checking requirement may be met | Sender of the document is the legitimate principal, document is not stolen, document binds firmly to this account |
| Provided valid recovery code | Principal possesses a previously issued recovery secret | That secret was not copied or taken from a compromised storage location |

Not all of the above evidence is useless. The point is to record the exact scope of the conclusion and apply the proper policy.

**Identity proofing** also differs from authentication. Checking documents or profile information can assist identity verification, but it still must answer how that document relates to the account requesting recovery. For a service using pseudonyms that never checked real-world identity, a document bearing a real name does not automatically create an account ownership link.

Signals like a familiar device, location, or usage history can support risk assessment. They should not silently become the sole basis for bypassing a missing authentication factor.

## 5. Recovery Creates Another Access Path to the Same Account

Suppose an account's sign-in policy is:

```text
Normal sign-in:
    password + registered MFA factor

Improperly implemented recovery:
    email link -> set new password -> remove MFA -> full session
```

An attacker who controls the mailbox can bypass the normal sign-in path's MFA requirement by choosing recovery.

The problem does not lie in the email link alone. The problem is that the system granted narrow-scope evidence the power to **replace all remaining barriers**.

When evaluating security, paths must be placed side by side:

```text
Account
├── Sign in with normal credentials
├── Sign in with an approved alternative factor
├── Recover via backup codes or registered channel
└── Recover via support, if the product has this process
```

An attacker can choose the easiest path to bypass. A manual support path can weaken MFA if staff are permitted to remove factors based merely on easily discoverable data.

This does not mean every recovery path can achieve the exact same assurance level as the strongest sign-in method. When all strong factors are lost, the system must acknowledge the evidence gap and decide the acceptable risk level.

Several measures can reduce the likelihood or impact of abuse:

- Limit permissions during and after recovery.
- Require multiple bases chosen by policy, accounting for dependencies between them.
- Delay sensitive changes in appropriate situations.
- Notify via pre-registered channels and provide a way to report unusual requests.
- Apply additional review or approval for high-privilege accounts.
- Reject recovery when sufficiently trustworthy evidence is unavailable.

A waiting period does not itself prove identity. Notifications also cannot save an account if every notification channel is controlled by the attacker. These are supplementary controls whose effects must be understood accurately.

## 6. Designing Recovery as a Stateful, Scoped Transaction

One secure way to organize this is to treat recovery as a separate transaction. The transaction is bound to the account, purpose, verified evidence, and allowed operation.

```mermaid
flowchart TD
    A["Recovery request"] --> B["Create transaction and determine policy"]
    B --> C["Collect and verify evidence"]
    C --> D{"Eligible for requested operation?"}
    D -->|"No"| E["Reject or continue additional steps"]
    D -->|"Yes"| F["Grant limited recovery permission"]
    F --> G["Prepare replacement credential"]
    G --> H["Re-verify and commit change"]
    H --> I["Handle old factors, sessions, and notifications"]
    I --> J["Sign in under post-recovery policy"]
```

This is a logical model for separating responsibilities. Each system may merge or split steps depending on policy, but must not drop server-side permission checks.

### 6.1. Identifying an Account Is Not Verifying Ownership

Entering an email address or username helps the server locate the transaction to process. It is not evidence that the principal has permission to modify the account.

Public responses should be designed to limit disclosing whether an account exists. At the same time, the system must control requests to send emails, send codes, and try codes to avoid becoming an enumeration or harassment tool.

### 6.2. Separating the Recovery Context from a Full Sign-In Session

The example below is conceptual data managed by the server, not a token for the client to self-declare and be trusted:

```json
{
  "contextType": "RECOVERY",
  "accountId": "account-742",
  "transactionId": "recovery-58",
  "verifiedEvidence": ["PRE_REGISTERED_RECOVERY_CODE"],
  "allowedActions": ["REPLACE_LOST_MFA_FACTOR"],
  "expiresAt": "<server-defined-expiration-timestamp>",
  "state": "PROOF_ACCEPTED"
}
```

This context does not contain permissions to read profiles, change emails, or execute transactions. APIs serving those activities must require appropriate permissions, rather than merely checking that a cookie exists.

The server must bind recovery permissions to:

- The right account and transaction.
- The right purpose, such as password reset or MFA factor replacement.
- Expiration and current state.
- Verified evidence along with additional conditions.
- Allowed actions and conditions to commit the action.

An "email verified" state should not turn into a generic flag named `authenticated = true` that every API accepts.

### 6.3. Single-Use Tokens Only Solve Part of the Problem

A secret, unpredictable, expiring, single-use token can help prove access to a recovery path. But it does not itself decide that the token holder is permitted to remove MFA or change email.

For a random-secret token issued by the server, the design must consider at minimum:

- Generation using a cryptographically suitable random source.
- Binding to the account, transaction, and purpose.
- Protecting the verification value at rest; avoid storing plaintext when a secure verification form can be used.
- Not putting tokens in logs, analytics messages, or data readable by unrelated parties.
- Checking expiration, cancellation, prior use, and policy conditions.
- Replay protection and handling concurrent requests via atomic state updates.

A short-lived token can still be used by an attacker before the user. Single-use only prevents reuse; it does not prove the first user is the legitimate account holder.

One design may consume the token when exchanging it for a limited recovery session. Another may check and consume the token at the commit step. Whichever is chosen, do not allow a used token or ended transaction to continue granting permissions.

### 6.4. Committing Changes Is a Security Boundary

Before committing, the server must re-check the transaction's permissions and the account's state. Do not rely solely on the fact that an earlier step succeeded.

For example, two concurrent requests using the same MFA-replacement transaction must not produce two independent replacements. A mechanism is needed to ensure the transaction completes only once and related updates are consistent.

If there is a step to enroll a replacement factor, the new factor can be held in a pending state until commit conditions are met. This avoids disabling the old factor prematurely in an unfinished flow. When the old factor is already confirmed compromised, policy may require immediate revocation and handling access under the corresponding incident branch.

Do not lock the account or remove factors merely because someone knows an email and submits an unverified recovery request.

### 6.5. Session Decisions Must Be Explicitly Specified

After changing credentials, determine:

- Which sessions are kept, revoked, or required to re-authenticate?
- How are refresh tokens, trusted devices, and "remember MFA" grants handled?
- When does the recovery session end?
- If a new session is created, what permissions is it granted and what temporary restrictions apply?
- Which old credentials or recovery codes need to be invalidated?

When handling a suspected account takeover, merely changing the password while leaving an attacker with an active session may fail the goal of regaining control.

At the same time, updating password data does not automatically invalidate all sessions. Session checking and revocation mechanisms must actually be implemented by the system.

A session created via recovery must reflect the actual evidence verified. Do not record that the user just authenticated with MFA or a passkey if they only completed email verification.

## 7. Three Scenarios That Help Distinguish the Right Flow

### 7.1. Minh Forgot His Password but Still Has a Passkey

Minh has a passkey accepted by the system for sign-in. He uses the passkey and accesses the account successfully.

This is authentication using a still-valid credential. Minh not remembering his password does not turn signing in with a passkey into recovery.

If Minh wants to reset his password, the server continues applying the credential-change policy. For instance, the system may require a sufficiently recent authentication with the passkey before committing the change. Do not equate a long-lived existing session with just having re-authenticated.

When a passkey is an approved full sign-in path, there is no reason to automatically route Minh to email verification just because he clicked the "Forgot password" link.

### 7.2. Lan Remembers Her Password but Lost Her MFA App

Lan enters the correct password but cannot complete the MFA factor under the account's policy. The system does not yet have sufficient basis to issue a normal session.

If Lan has a valid pre-issued recovery code and policy permits using that code to replace the lost factor, the system can open a corresponding recovery transaction.

Granted permissions must be specific. "Replace lost MFA factor" does not automatically include "change recovery email" or "add a new administrator."

When Lan registers the new factor, the server must verify the enrollment and commit the change per policy. Afterward, it must handle the old factor, the used code, and related sessions. Skipping MFA simply because the password is correct turns incident handling into a way to disable MFA.

If the system already supports a still-valid backup MFA factor, Lan can complete normal authentication using that factor. It is necessary to identify which path is actually being used.

### 7.3. An Lost His Phone and No Longer Has Access to His Old Email

An no longer has a passkey, MFA, recovery code, or registered contact channel. He asks support staff to send a link to a newly provided email address.

Verifying that An controls the new email only proves control of the new address. It does not prove a relationship with the old account. If accepted, anyone could present an email they control and ask to transfer the account.

Staff must follow a predefined recovery process with appropriate evidence, limited authority, and processing logs. Organizational accounts may have a separate delegated administration mechanism; that mechanism also needs grounds, authorization, and abuse controls.

If no sufficiently trustworthy evidence remains, the outcome may be unrecoverable. Promising that every account can be retrieved regardless of what was lost creates pressure on the system or staff to accept insufficiently strong evidence.

## 8. Permission Boundaries Should Appear in Both APIs and UI

Separating screens is not enough. The server must check the right context for each operation.

| Request State | Reasonable Permission Under a Scoped Design | Permissions That Do Not Implicitly Arise |
| --- | --- | --- |
| Just submitted recovery request | Continue process under anti-abuse policy | View account data, change password, remove MFA |
| Checked one piece of evidence, not yet meeting policy | Complete designated additional step | Full sign-in or factor replacement |
| Eligible to reset password | Set new password for the right account in the right transaction | Remove MFA, change email, escalate privileges |
| Eligible to replace lost MFA factor | Enroll and confirm replacement factor within granted scope | Add arbitrary factors or change account ownership |
| Completed recovery | Sign in or receive session per post-recovery policy | Default access to all sensitive permissions without checking context |

This is an example of boundaries for building policy, not a permission table to copy verbatim to every product.

The UI should also reflect those boundaries. After email verification, a message like "Email verified for password reset request" is more accurate than "Identity fully verified."

If the account still requires MFA after changing the password, inform the user of the next step. Conversely, if policy allows one type of evidence to replace MFA, that must be decided explicitly and implemented consistently on the server.

## 9. Common Mistakes When Mixing Authentication and Recovery

### Using All Token Types in the Same Place

An API that accepts sign-in tokens, email verification tokens, and recovery tokens interchangeably can let a narrowly purposed token unlock broad permissions.

The context type, purpose, subject, and permission for the specific operation must be checked. A valid signature or matching secret value is not enough to decide permission to use a token across every API.

### Assuming Multiple Steps Always Create Multiple Independent Factors

Sending an email code and then asking personal data can make the flow longer without adding much ability to distinguish the account holder from an attacker.

Evaluate what evidence each step contributes, whether the data is easily known, and whether the steps share dependence on a single compromised account or device.

### Resetting a Password While Bypassing All Remaining Factors

This is a decision to alter the authentication policy, even if the UI only says "Reset password." If the goal is solely to change the password, other factors must be handled under separate policy.

Do not let side effects of a password-reset function silently delete MFA or add trusted devices.

### Trusting a Newly Changed Recovery Channel

An attacker might try changing the email first, then use that very email to satisfy recovery. If changing the channel only required a weak session or also relied on the flow being recovered, the evidence becomes circular.

The history and trust conditions of the channel used for the transaction must be established. Registering a recovery channel is itself a security change that must be protected.

### Routing Every Hard Case to Manual Support Without Policy

Support staff become part of the access control system when they can change sign-in factors.

Evidence rules, permission scopes, escalation conditions, and audit trails must be specified. Do not let a caller's persuasiveness become the standard for deciding ownership.

### Countering Attacks by Locking Accounts Too Easily

If any recovery request locks the account, an attacker can use this flow to cause disruption for others.

Distinguish between evidence attempt limits, notification sending limits, and actions that alter account state. Decisions to lock or revoke must have grounds commensurate with their impact.

## 10. Analysis Template for a Recovery Path

Before building screens or choosing token lifetimes, describe the recovery path with concrete answers:

| Question | Example Answer for Lost MFA |
| --- | --- |
| What does the user still have? | Correct password and one pre-issued recovery code |
| What did the user lose? | Access to the MFA app on the old phone |
| What role does accepted evidence play? | Satisfies policy permitting replacement of the lost MFA factor |
| What is the temporary permission? | Only enroll and confirm one replacement factor in this transaction |
| When does the transaction complete? | When the new factor is verified and changes are committed consistently |
| What is revoked? | Used code, transaction recovery permission, and old factor per policy |
| How are sessions handled? | Apply explicit decision on revocation, re-authentication, or new session creation |
| Which notification channels are used? | Remaining suitable registered channels; log sending failures |
| What happens when evidence is insufficient? | Proceed to permitted additional step or reject; do not silently lower requirements |
| What must logs help answer? | Who requested, what type of evidence, what permission was granted, and which factor changed |

Logs do not need to contain recovery codes, secret tokens, or passwords to answer these questions. Transaction identifiers, evidence types, timestamps, check outcomes, and performed operations can be used.

A design that clearly separates authentication from recovery can explain both: **why the request has sufficient grounds to proceed, and why granted permissions stop at that scope**. This is the foundation for both helping users regain access and limiting attackers from using the recovery mechanism itself to replace the account holder.
