# Account Recovery Terminology for Learners

## 1. Why Is Accurate Terminology Necessary?

In an account recovery flow, the statement "the user has been verified" is usually not clear enough. Did the system verify that the person received an email, possesses a registered key, matches a real-world identity, or is permitted to replace MFA? These outcomes are related but cannot be used interchangeably.

Similarly, "change password," "account recovery," and "sign out all devices" describe different changes. If a specification uses them as synonyms, development teams may inadvertently grant broader permissions than intended or leave active sessions behind.

This lesson belongs to the **Recovery Foundations** chapter, providing the vocabulary to read, discuss, and design recovery flows when losing a password, MFA, a passkey, or an authentication device. Every term must be understood alongside the object it affects and what it actually proves.

After this lesson, you should be able to:

- Distinguish account, identifier, identity, credential, and authenticator.
- Explain the differences among authentication, authorization, and identity proofing.
- Correctly use words for recovery codes, tokens, links, and requests.
- Distinguish credential changes from session revocation and access revocation.
- Read a flow description and point out vague phrases needing clarification.

## 2. Terminology for Accounts and Principals

### 2.1. Account, Account Identifier, and Identity

| Term | Vietnamese Equivalent | Meaning in Account Recovery |
| --- | --- | --- |
| Account | Tài khoản | Record in the service, bound to data, credentials, permissions, and activity history |
| Account identifier | Định danh tài khoản | Value used to look up or reference an account, such as username, login email, or account ID |
| Identity | Danh tính | Set of attributes describing a principal in a context; may be an in-service identity or real-world identity |
| Account holder | Chủ tài khoản | Principal authorized to use or control the account under the service's model |
| Claimant | Người đưa ra yêu cầu xác thực hoặc khôi phục | Principal asserting access rights; the system cannot assume that assertion is true by default |
| Principal | Chủ thể bảo mật | Entity to which the system attaches actions and permissions, such as a user or service account |

**An identifier helps locate an account; it does not itself prove account control.** Knowing someone's email does not mean being permitted to reset their password.

An email can also serve multiple roles: login identifier, contact address, and recovery channel. These roles must be distinguished even when using the same value. Changing a notification address does not necessarily permit changing the login identifier or recovery evidence.

An in-service identity may be merely a pseudonym. A document bearing a real name does not automatically prove a link to a pseudonymous account if the service has no trustworthy prior linkage basis. When hearing "identity verified," ask further: which identity, by what method, and linked to which account?

### 2.2. Credential, Authenticator, and Authentication Factor

These three terms are often lumped together as "login info," yet they express three distinct aspects.

| Term | Practical Understanding | Examples |
| --- | --- | --- |
| Credential | Authentication information | Password or key information used in an authentication mechanism; exact usage varies by protocol |
| Authenticator | Authentication device/component | Component the user uses or controls to authenticate, such as an OTP generator app, security key, or on-device authenticator |
| Authentication factor | Factor category | Evidence type: something the user knows, something they possess, or an inherent characteristic |
| Authentication method | Method of authentication | Way authentication is carried out, such as password, OTP, or passkey |

A security key is an authenticator, capable of managing multiple credentials for different services. One phone can hold multiple authenticators or methods: an OTP app, passkeys, and an email session. Thus, losing one device can remove multiple access paths simultaneously.

Do not count screens to infer factor count. A password followed by a security question still relies primarily on something the user knows. An authenticator may also require local unlocking via PIN or biometrics; which authentication requirements it satisfies depends on actual mechanism and policy.

## 3. Terminology for Verification and Authorization

### 3.1. Authentication and Authorization

**Authentication** is the process of checking evidence to establish the accessing principal under the system's mechanism. **Authorization** is deciding what that principal is permitted to do.

For example, successfully checking a recovery token may permit the requester to set a new password. It does not implicitly permit exporting data, changing email, or granting admin roles. The permitted scope must be decided separately.

In technical discussions, say "authenticated using method X" and "authorized to perform operation Y" rather than a vague phrase like "passed security."

### 3.2. Verification and Identity Proofing

**Verification** is a broad term. State the object being checked: email verification, signature verification, code verification, or document information verification.

**Identity proofing** is the process of establishing confidence that a principal corresponds to a claimed identity. Depending on the model, the process may check identity evidence and the binding between that evidence and the requester. This is not an alternate name for every sign-in.

| Verification Outcome | What Can Be Stated? | What Should Not Be Implicitly Inferred? |
| --- | --- | --- |
| Code sent to email is valid | Requester can retrieve codes on that channel under the process's conditions | Entire account and devices are safe |
| Signature from registered key is valid | Requester can use the corresponding key per the authentication mechanism | Person holding the device is certainly the account holder in all circumstances |
| Documents checked | Part or all of identity checking per process completed | That identity automatically owns every account with the same name |
| Agent approved request | A review decision was made under authority | All credential changes succeeded |

### 3.3. Assurance, Evidence, and Risk Signal

- **Evidence:** information or check results used to support a decision, such as using a registered key or valid backup code.
- **Assurance:** the level of confidence a process provides for a specific conclusion. Avoid phrasing it as "absolute certainty."
- **Risk signal:** contextual data aiding threat evaluation, such as repeated consecutive requests, recent recovery channel change, or a new device.
- **Risk assessment:** the process of evaluating abuse likelihood and impact to choose suitable handling.

A familiar IP can be a favorable signal, yet does not itself become evidence sufficient to disable MFA. A new device can increase verification needs, yet is also normal for someone who just lost a device. Signals must be placed in context, not used as conclusions of account ownership.

## 4. Terminology for Passwords, MFA, and Passkeys

### 4.1. Password, OTP, and MFA

| Term | Explanation | Common Confusion |
| --- | --- | --- |
| Password | A secret used in knowledge-based authentication | Changing a password does not automatically invalidate all old sessions |
| OTP — One-Time Password | A single-use password or code in an authentication mechanism | Not every OTP is a recovery code; nor is every OTP sent via SMS |
| TOTP — Time-based One-Time Password | OTP computed from a shared secret and time | Code is valid for a time window; should not be described as a password reset link |
| MFA — Multi-Factor Authentication | Authentication using factors of different categories under the applied mechanism | Two screens in the UI are not necessarily two factors |
| 2FA — Two-Factor Authentication | Two-factor authentication case | The name does not specify whether the method is SMS, OTP, or security key |
| Backup authenticator | Pre-configured backup authenticator | May be a valid login path, not necessarily a special recovery procedure |

"One-time" is a property that must be enforced by the corresponding mechanism. For example, a TOTP code within its time window could be resubmitted; the system must have appropriate reuse controls. One cannot conclude strong replay protection solely from the word OTP in the name.

### 4.2. Passkey and Security Key

A **passkey** is a key-pair-based credential used in a public-key authentication mechanism. The service verifies using the public key and related data; the private key is used via the authenticator and is not sent to the service like a password.

A **security key** typically refers to a dedicated authentication device. This device can store and use passkeys. Thus, passkey and security key are not synonyms: one denotes a credential, the other typically denotes an authenticator.

Distinctions to keep clear:

- **Synced passkey:** can be made available across devices via a provider's sync mechanism. Regaining access depends on that provider's mechanism and conditions.
- **Device-bound passkey:** bound to the device per implementation mechanism. Losing the device may lose the ability to use this passkey.
- **Local user verification:** checks on the authenticator, such as PIN or biometrics. The service receives the protocol result, not fingerprint or facial templates merely because the user signed in with a passkey.

Losing a phone does not mean all passkeys are lost. Check whether another registered passkey remains or a synced copy is usable. Conversely, do not promise the service can reconstruct a device-bound passkey's private key solely from an account name.

### 4.3. Recovery Code and Backup Code

**Recovery code** and **backup code** are commonly used by products to name pre-issued codes stored and used when normal methods cannot be used. In some products, the two names refer to the same code type; in others, they have different scopes.

Read the specific policy to know whether the code:

- Substitutes for an MFA step or starts a separate recovery process.
- Must be used alongside a password or other evidence.
- Is single-use, gets replaced as a new batch, or is invalidated under certain conditions.

Do not infer that holding a backup code grants full permission to change email, password, and MFA. The code's name alone does not determine the permissions it grants.

## 5. Terminology for Recovery Flows

| Term | Understanding | Examples or Limits |
| --- | --- | --- |
| Account recovery | Restoring authentication and access capability for an existing account when normal paths fail | May include replacing lost factors; does not automatically grant extra business roles |
| Password change | Changing password within an already-established authorized context | Signed-in user chooses to change password and meets re-authentication requirements |
| Password reset | Resetting password via a permitted path when current password is unusable | Does not implicitly disable MFA |
| MFA reset | Resetting or replacing MFA configuration within an authorized scope | The word "reset" must specify which factor is removed and re-enrollment conditions |
| Account unlock | Unlocking an account from a restricted state | Does not mean resetting password or concluding the account was not compromised |
| Account reinstatement | Restoring active status of a suspended account per policy | May belong to violation handling or governance, separate from proving access rights |
| Compromised-account recovery | Recovering when account takeover is suspected or known | Must examine channels, factors, and sessions potentially belonging to the attacker |
| Re-enrollment | Registering an authentication method or authenticator again | Adding a new OTP app after being permitted to replace the old factor |
| Recovery channel | Channel used in a recovery process | Email or other channel set up per policy; not implicitly equivalent to a strong factor |
| Recovery contact | Person or contact point assisting recovery per product model | Their authority depends on design; not implicitly granted full account takeover power |

"Device recovery" must also specify its target. Restoring a phone backup, recovering an account at a sync provider, and recovering access to an application are three processes that may belong to three different systems.

In federated sign-in, the **Identity Provider (IdP)** is responsible for the authentication it supplies. Applications consuming authentication results still manage their own account links, sessions, and permissions. Recovering an account at the IdP does not automatically resolve every session or change inside the application.

## 6. Terminology for Requests, Codes, and Tokens

### 6.1. A Recovery Request Is Not a Recovery Token

A **recovery request** is a business object or record representing that someone requested an action for an account. It may have a request ID, creation time, purpose, state, and processing history.

A **Request ID** helps look up that object. Unless the system intentionally designed it as an authorization secret, knowing a request ID must not be treated as sufficient permission to execute an operation. Specifications should separate lookup identifiers from capability-granting secrets.

A **recovery token** is a value used in a recovery step for a defined purpose. The token may be sent inside a link or entered as a code. Actual permissions depend on the server checking the token and related state.

A **recovery link** is typically a URL bringing the user to the process and may carry a token. The link is the transport or flow-opening vehicle; the token is the sensitive value inside if the design uses one. Loading a page via a link does not necessarily mean account changes have completed.

### 6.2. Attributes Commonly Associated with Tokens

| Term | Meaning | Question to Answer |
| --- | --- | --- |
| Secret | Confidential value | Which value must be protected from unauthorized parties? |
| Bearer token | Token whose usage right relies on possessing it and passing related checks | If leaked, what can someone else do with it? |
| Scope or purpose | Permitted boundaries or intent | Does the token only allow changing password, or also replacing MFA? |
| Binding | Association constraints | Which account, request, and operation is the token bound to? |
| Expiration | Expiration timestamp | After what time must the server reject the token? |
| TTL — Time To Live | Validity duration under defined rules | Does TTL start from issuance or another milestone? |
| Single-use | Usable only once | When is the permission consumed and how is reuse prevented? |
| Invalidation | Rendering invalid | When is a token invalidated early or due to state changes? |
| Entropy or unpredictability | Unpredictability of the secret value | Can an attacker guess a valid value under practical conditions? |

An unexpired token is not necessarily still usable: it may have been used, cancelled, or invalidated after a security event. Thus, "valid" is usually the result of multiple checks, not just a timestamp comparison.

String length also does not guarantee unpredictability. A long value generated from easily known account data can still be predictable. Likewise, encoding representation does not itself create additional evidence or permissions.

### 6.3. Challenge, Replay, and Atomic Consumption

A **challenge** is data or a request used by a verifier to check a response in a specific context. For example, a service might ask an authenticator to sign a challenge. A challenge is not implicitly a capability-granting secret like a bearer token.

**Replay** is reusing prior evidence or a prior message in an attempt to be accepted again. The word "one-time" only carries security meaning when the mechanism genuinely prevents reuse as required.

**Atomic consumption** describes the requirement to check and mark usage such that two concurrent operations cannot both consume a single-use permission to perform two independent changes. This term concerns execution consistency; it is not merely the UI disabling a button.

**Idempotency** describes sending the same operation again without creating additional business effects beyond the intended one. It helps when a browser retries after a network error, but does not replace authorization checks or a token's single-use property.

### 6.4. Hashing, Encryption, and Encoding

These three terms frequently appear when discussing how secrets are stored or transmitted:

- **Hashing:** producing a digest via a function; not a decryption mechanism to recover the input. Appropriate hashing depends on data type, unpredictability, and protection goal.
- **Encryption:** transforming data into a form requiring an appropriate key to recover the content.
- **Encoding:** changing representation, such as Base64 or URL character encoding; does not itself keep data confidential.

Do not say "the token is encrypted so it's safe" if it was actually only Base64-encoded. Hashing also cannot save a code with too small a guessing space without suitable protections.

## 7. Terminology for Sessions and Post-Recovery Permissions

### 7.1. Session, Cookie, Access Token, and Refresh Token

| Term | Explanation | Inferences to Avoid |
| --- | --- | --- |
| Session | State or context allowing subsequent requests to associate with an established access | A session does not necessarily exist only in one browser tab |
| Session cookie | Cookie used to reference or carry session-related data per design | Deleting cookies in one browser does not automatically revoke all sessions on the server |
| Access token | Token used to access resources within applicable scope and expiration | A recovery token is not automatically an access token |
| Refresh token | Token used to request new access tokens per applicable mechanism | Revoking it does not guarantee all issued access tokens immediately become invalid |
| Recovery session | Session serving part or all of the recovery process | Must specify permissions; not implicitly granted all permissions of a normal session |
| Restricted session | Session with limited permissions or functionality | Restrictions must be enforced at APIs, not just by hiding buttons |
| Step-up authentication | Additional authentication to meet higher requirements for an action | Having a session does not mean skipping all extra checks |
| Reauthentication | Authenticating again before an operation or after an event | May require a method suited to risk, not just clicking confirm |

Cookies and tokens can relate within the same design but are not synonymous. A cookie is a storage and transport mechanism in browsers; a token is a value meaningful per protocol or application. Mechanism choices affect protection and revocation, which cannot be inferred solely from the word "session."

### 7.2. Credential Revocation and Session Revocation

**Credential revocation** makes a credential no longer accepted. For example, disabling a registered passkey on an account causes the service to reject using that credential in subsequent authentications.

**Session revocation** terminates the ability to use a session under the system's mechanism. A session created before a passkey was revoked may need separate handling. Revoking a passkey also does not mean the private key was deleted from the device or from all synced copies.

**Logout** may only end the current session. **Global logout** must have its scope defined: which applications, which token types, and what enforcement latency. Do not use this phrase if only deleting cookies on the current machine.

**Remembered device** is typically a trust or convenience state stored by the service to tailor authentication experience. It does not itself prove the device is currently used by the right person and must be reviewed when handling a lost device.

## 8. Terminology for States and Decisions

A recovery request typically spans multiple steps. Understanding state names accurately avoids confusing "allowed" with "completed."

| State or Decision | Meaning |
| --- | --- |
| Initiated or requested | Request has been created; says nothing yet about whether requester has rights |
| Pending verification | Waiting to complete evidence checks |
| Pending review | Waiting for review per workflow |
| Approved or authorized | Decision made permitting a specific operation scope; change may not yet be executed |
| Completed | Change and completion conditions executed per flow definition |
| Rejected or denied | Request rejected per conditions or applied decision |
| Expired | Request or permission has expired |
| Cancelled | Request cancelled per permitted mechanism |

Exact names vary by system. What matters is that state transition conditions are explicit and enforced on the server.

```text
REQUESTED
    → PENDING_VERIFICATION
    → AUTHORIZED_FOR_MFA_REPLACEMENT
    → COMPLETED

Other branches per policy: PENDING_REVIEW, REJECTED, EXPIRED, CANCELLED.
```

In this example, `AUTHORIZED_FOR_MFA_REPLACEMENT` clearly expresses permission to replace MFA. Writing only `VERIFIED` leaves readers unsure what was checked and what may be done next.

**Cooldown** is a policy-driven delay before an action or next attempt. **Rate limiting** is controlling the quantity or speed of operations across chosen dimensions. Both can combine, yet a UI countdown does not create server-side rate limiting.

## 9. Terminology for Risks and Abuse

| Term | Meaning in Recovery | Illustrative Example |
| --- | --- | --- |
| Account takeover — ATO | Unauthorized takeover of account control | Attacker replaces password and MFA via a weak recovery path |
| Account enumeration | Probing which accounts exist | Comparing messages or behaviors of the forgot-password feature |
| Phishing | Tricking users into revealing secrets or acting in a spoofed context | Fake page asking for backup codes |
| Social engineering | Manipulating people to bypass procedures or disclose info | Impersonating an urgent user asking staff to remove MFA |
| SIM swap | Transferring control of a phone number to a SIM used by someone else | Attacker receives SMS originally sent to victim's number |
| Brute force | Trying many values to find a valid secret or code | Repeatedly guessing recovery codes with a small value space |
| Replay attack | Reusing existing evidence or messages | Resubmitting a used token to attempt additional changes |
| Race condition | Outcome depends on improperly controlled interleaving of concurrent ops | Two requests both check a code is usable and both change data |
| Recovery abuse | Misusing recovery functionality to cause effects outside legitimate intent | Sending thousands of emails or creating tickets to overload support |
| Denial of service | Degrading or blocking service usability | Abusing lockout mechanisms so legitimate users cannot access |

**Threat** denotes a source or scenario capable of causing harm; **vulnerability** is an exploitable condition; **impact** is the consequence if the event occurs. "Compromised email" may be a threat scenario, while letting that email disable all factors is a design choice that must be evaluated in risk context.

Not every failed recovery is an attack. Users may mistype codes, use old links, or hit network errors. Categorizing events helps operations provide suitable responses without leaking extra sensitive data to unauthenticated parties.

## 10. Terminology for Notifications, Logs, and Manual Handling

**Notification** is the action of informing a party that an event occurred or is about to occur. Sending an MFA-change notification to an old email can help detect unauthorized changes. It does not mean the account holder read or approved the change.

**Audit log or audit trail** records events and decisions needed for traceability: which request, which operation type, which outcome, acting principal, and timestamp. Logs should not contain raw tokens, passwords, or reusable backup codes.

**Manual review** is an authorized person evaluating a request per procedure. **Escalation** routes a situation exceeding current authority or complexity to an appropriate handling tier. Both require conditions and limits, never meaning staff can arbitrarily skip all checks.

**Exception** must be expressed as a grounded, authorized mechanism if the product supports it. "Agent finds it reasonable" is too vague to specify evidence, accountability, or granted permissions.

## 11. Example: Reading a Flow Using Learned Terminology

### 11.1. Scenario

Minh loses his phone containing a TOTP app and a passkey. Minh still remembers his password, has backup codes stored separately, yet no longer has email access on the phone. The service specifies a backup code can substitute for the OTP step after a valid password, then permit re-enrolling MFA per policy.

### 11.2. Step-by-Step Interpretation

1. **Minh enters login email.** Email is used here as an `account identifier`. This step locates the account; it does not yet prove Minh is the account holder.
2. **System checks password.** One authentication piece of evidence was verified. That does not automatically permit dropping the second factor.
3. **Minh provides a backup code.** Under this example's policy, this substitutes for the OTP step. The server checks scope, state, and code reuse.
4. **System allows replacing MFA.** This is an `authorization` decision for a specific action. If using a restricted session, session permissions must be enforced across relevant functions.
5. **Minh registers a new method.** This is `re-enrollment`. The old factor is handled under change-commit conditions to avoid removing the old one without having a new one.
6. **System handles assets on the lost device.** Disabling the registered passkey is `credential revocation`; revoking related sessions is `session revocation`. The two must be distinguished.
7. **System records and notifies.** The `audit trail` serves traceability; `notification` helps detect changes. They do not replace the evidence used to authorize the earlier step.

If no backup code or other accepted evidence remains, the process may require review or be unrecoverable. No terminology turns missing evidence into sufficient permission merely by calling a request "urgent."

### 11.3. A Conceptual Record

```text
request_id: R-EXAMPLE-42
account_id: A-EXAMPLE-18
purpose: REPLACE_LOST_MFA
evidence_result: PASSWORD_AND_BACKUP_CODE_ACCEPTED
state: AUTHORIZED_FOR_MFA_REPLACEMENT
granted_scope: ENROLL_REPLACEMENT_MFA
session_policy: RESTRICTED_UNTIL_COMPLETION
```

This illustrates specification language, not a mandatory data structure or production code. The record contains no passwords, backup codes, or raw tokens. Field names help readers separate the request object, verified evidence, decision, and granted permission.

## 12. Replacing Vague Statements with Verifiable Statements

| Misleading Statement | Clearer Phrasing |
| --- | --- |
| "User verified" | "Verified code sent to registered email channel; result used for email verification step" |
| "Valid token so let into account" | "Token satisfies account, purpose, expiration, and state checks; grants password reset permission only" |
| "Security reset" | "Replaced old OTP method with new method; session handling policy applied separately" |
| "Signed out all devices" | "Revoked sessions and tokens within defined scope; explicitly states remaining valid token types and latency if any" |
| "Two steps so it's MFA" | "Must specify which factor categories both steps use and whether mechanism satisfies MFA policy" |
| "Passkey recovered" | "Regained ability to use passkey via sync mechanism" or "enrolled new passkey after recovery" |
| "New email verified so account owner changed" | "Verified ability to receive code at new email; permission to change account email needs separate evidence and decision" |
| "Support approved, so done" | "Request approved; change still needs execution and completion conditions satisfied" |

When reading a product requirement, look for four parts: **target object**, **evidence**, **granted permission**, and **effective change**. Missing one part usually makes a description hard to implement or verify.

## 13. Terminology Self-Check

### Question 1: Is a Request ID a Recovery Secret?

Support staff give a user an ID to track progress. Should the user be allowed to use that ID to change their password?

**Hint:** Do not infer permission to change a password from lookup ability. Distinguish a `request ID` from secrets or evidence designed to grant recovery permissions.

### Question 2: Is Email Verification Identity Proofing?

Someone enters the right code received via email. Has the system proofed that person's real-world identity?

**Hint:** One cannot conclude that. The check outcome relates to ability to retrieve codes on the email channel. Real-world identity proofing and linking identity to the account are different conclusions.

### Question 3: Is Removing a Passkey Signing Out a Device?

A passkey is disabled on an account. Are sessions created earlier on the lost phone guaranteed to stop working?

**Hint:** Not guaranteed. `Credential revocation` and `session revocation` act on different objects. One must know the session handling mechanism and policy.

### Question 4: Do Two Steps Equal Two Factors?

A user enters a password and then answers a secret question. Can this immediately be called 2FA?

**Hint:** Should not be. Both rely primarily on something the user knows. Step count does not itself prove independent factor categories.

### Question 5: Is an Unexpired Token Necessarily Still Usable?

A user reopens a link after finishing setting a new password. The expiration time has not arrived yet. Must the system allow continued use?

**Hint:** No. Expiration is only one condition. A consumed single-use token must be rejected for reuse, even before expiration time.

## 14. Pairs to Remember

- **Identifier / evidence:** knowing which account differs from proving access rights to that account.
- **Authentication / authorization:** verifying a principal differs from permitting an action.
- **Channel verification / identity proofing:** receiving a code does not automatically prove real-world identity or full ownership.
- **Credential / authenticator / factor:** what is used to authenticate, the component using it, and the evidence category must be expressed separately.
- **Request ID / recovery token:** tracking progress differs from holding a capability-granting secret.
- **Password reset / MFA replacement:** two changes with different purposes and conditions.
- **Credential revocation / session revocation:** preventing future authentication differs from stopping continued use of already-granted access.
- **Approval / completion:** a decision permitting something differs from the change having been fully executed.
