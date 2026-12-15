# Link forwarding behavior — Behavior when recovery links are forwarded

## 1. Forwarding a link can forward recovery privilege too

In an account recovery flow, **link forwarding behavior** is how the system handles a link sent to one person when it is opened by someone else or in a different context. This happens when a user forwards an email to a colleague, pastes the URL into a chat, sends a screenshot containing a QR code, or asks support to open the link.

Suppose the system sends Lan:

```text
https://accounts.example.com/recovery/open?token=<secret>
```

Lan forwards the entire email to Minh. If the server only checks the token, Minh can be granted the exact same recovery privilege Lan was granted. The server sees a valid secret; it does not inherently know who originally received the email or why the URL appeared on the current browser.

The concept of a bearer token describes a type of token that the bearer can use without having to prove possession of a separate cryptographic key. This is defined in [RFC 6750, section 1.2](https://www.rfc-editor.org/rfc/rfc6750.html#section-1.2). That RFC covers OAuth; this lesson applies **the same line of reasoning** to recovery links if possessing the secret in the URL is the only required proof.

Three scenarios must be distinguished:

| Scenario | What actually changes? | Design question |
| --- | --- | --- |
| Forwarding an email or copying a URL to someone else | Additional people now know the recovery secret | Does a copy recipient have enough privilege to finish, or is independent evidence missing? |
| The rightful owner opens the link on a phone instead of a desktop | The browser context changes | Does the flow explicitly support device handoff? |
| An email gateway or previewer accesses the URL | There is a visit before the user | Does that read consume the token or alter the account? |

An HTTP redirect is a different mechanism: the server returns an address for the browser to navigate to. A redirect can lie along the link's path, but it does not solve the fact that someone has already copied the secret.

## 2. Protections that are often overestimated

Random, short-lived, single-use tokens help limit guessing or reuse. They do not identify who is holding the token.

For example, a single-use token can still be used by Minh before Lan. Single-use then stops Lan from reusing it; it does not guarantee the first user is the rightful owner.

Similarly:

- HTTPS protects transit to the endpoint, yet the recipient can still actively share the URL.
- A token signature verifies integrity, yet an intact copy still has a valid signature.
- An `accountId` field binds the token to the account to be recovered, yet does not prove the identity of the person opening the link.
- An email address recorded inside the token identifies the issuance destination; matching against that same address adds no new secret.
- A "Continue" button expresses an action, yet someone forwarded the link can also click the button.

Therefore, the guarantee must be stated accurately: **a valid link proves the sender of the current request currently possesses the link**, unless the system also requires additional evidence.

## 3. Determine what privilege the link actually grants

Before choosing anti-forwarding controls, decide what the link is allowed to do. A link that opens a recovery case carries different risk from a link allowed to delete MFA or register a new passkey.

The table below is an illustrative policy for a hypothetical product; it is not a universal requirement for every system.

| Action | Role of the email link | Additional condition in the example |
| --- | --- | --- |
| View instructions to continue recovery | Opens intake page | No credential changes |
| Reset password of a standard account | One piece of evidence in the recovery case | Apply published risk policy; keep MFA requirement on login |
| Change recovery email or disable MFA | Opens a request requiring further verification | Previously issued recovery code or appropriate independent verification method |
| Register a replacement passkey when all devices are lost | Links to the in-progress case | Complete identity recovery workflow; do not infer privilege from email alone |
| Recover an admin account | Initializes a restricted case | Stronger evidence and organization's separate approval process |

Allowing email alone to reset a password is an assurance-level decision. If that choice is accepted, operational documentation must acknowledge that anyone holding a copy of the link can use that privilege absent additional controls.

For MFA, choosing a recovery mechanism depends on the threat model and how the user lost their authentication factor. The [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) discusses recovery options and their trade-offs. Based on that, this lesson recommends separating password-reset privilege from authentication-factor replacement privilege.

## 4. A reference flow resilient to unexpected link opens

The design below is an **example proposed by this lesson**, consisting of two phases: link intake and action completion. The goal is to prevent a single URL open from automatically turning into a credential change.

```mermaid
sequenceDiagram
    participant B as Requesting browser
    participant S as Recovery service
    participant E as Registered mailbox
    participant O as Link-opening browser

    B->>S: Request recovery
    S->>E: Send link tied to a case
    O->>S: GET link-opening page
    S-->>O: Intake page, no credential change yet
    O->>S: POST continue with token and CSRF protection
    S->>S: Check case, bindings, and risk policy
    alt Additional evidence needed
        S-->>O: Require independent verification method
    else Eligible for permitted action
        S-->>O: Allow continuation in restricted recovery session
    end
    O->>S: POST complete action
    S->>S: Re-verify and update atomically
    S-->>O: Complete, guide to sign in via normal flow
```

In this example:

1. The recovery case has an internal identifier, target account, and fixed action type.
2. `GET` and `HEAD` do not reset passwords, delete MFA, or mark the token as used.
3. When the user actively continues, the server creates a short-lived recovery context if conditions permit.
4. The recovery session can only call endpoints for the granted action. It is not a normal login session.
5. At completion, the server re-checks the token, expiration, and all required evidence, then executes single-use consumption alongside the credential change.

Keeping read operations free of sensitive business actions aligns with safe-method semantics in [RFC 9110, section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1). Applying it here keeps automated visits from destroying recovery privilege. However, POST or a confirmation button still does not prove the operator is the rightful owner; do not rely on them alone to stop someone who received a forwarded link.

## 5. Binding links to context: choosing what has value

### Binding to the requesting browser

One implementation stores a random secret in a cookie on the initiating browser while storing a reference value in the case. When continuing, the server requires both the email token and this context proof.

The cookie must be verified by the server. Adding a public `requestId` to the URL without a context secret creates no anti-copy binding.

This can prevent Minh from using **just the copied URL** in Minh's browser. However, it has important limitations:

- If Minh initiated the request for Lan's account himself, Minh may already hold the initiating cookie. If Lan then forwards the link to Minh, both conditions converge again.
- Someone who obtains both the token and the browser secret can bypass this binding.
- The real user opening mail in a different browser may also lack the required cookie.

Thus, browser binding is a request-continuity control, not a definitive conclusion about identity.

### Binding to a registered device or authenticator

A still-active trusted device can provide independent evidence, such as confirming with a credential bound to the account. Yet when the user loses that very device, it cannot be required as the sole condition for every recovery flow.

A recovery branch must be designed in advance. Do not silently drop all conditions merely because a request comes from a new browser.

### Using IP and User-Agent as secondary signals

IP and User-Agent are useful for detecting context changes, not secrets proving account ownership. Users can switch networks; many users can share an IP; a User-Agent string also does not authenticate the sender.

If policy uses these signals, express the outcome as "requires additional verification" or another appropriate branch. Avoid claiming "same IP means it cannot be a forwarded link".

## 6. Supporting device switching for the rightful owner

Suppose Lan starts on a desktop computer but reads email on a phone. A policy requiring the desktop cookie at every step will block Lan even without sharing the link with anyone.

A device-switching branch can be designed as follows:

1. The phone only opens a page explaining that the request was started in another context.
2. The system indicates returning to the initiating browser, or choosing another accepted recovery method.
3. If handoff to the phone is supported, the handoff must bind to the right case and required level of evidence.
4. The old context is only replaced when handoff succeeds per policy; a plain link open does not hijack the existing context.
5. An expired case must not be revived merely because a new device opens the URL.

An on-screen pairing code can assist the device-switching UX, but the code itself can also be forwarded. One screen displaying a matching code is not enough to prove the account owner approved it.

What must be communicated to the user is an actionable next step. For example:

> This request was started on another browser. Return to that browser to continue, or choose another recovery method.

Do not provide a "Skip device protection" button if behind that button only the same forwarded link remains.

## 7. Preventing race conditions: single-use tokens must be processed atomically

If both Lan and Minh have the link, two completion requests can arrive almost simultaneously. A "read unused, change credential, then mark used" pattern can allow both to pass the read step.

A reference record:

```text
RecoveryChallenge
  id
  account_id
  purpose
  token_hash
  expires_at
  used_at
  revoked_at
  required_evidence_policy
```

`account_id` and `purpose` values are determined on the server. Do not take the target account from a form and assume any token is authorized to affect that account.

Pseudocode example for a design keeping the token unused until completion:

```text
completeRecovery(rawToken, recoveryContext, submittedChange):
    requireValidCsrfAndRequestContext()
    requireRateLimitWithinPolicy()

    begin transaction
        challenge = findByTokenHashForUpdate(hash(rawToken))
        require challenge exists
        require challenge.used_at is null
        require challenge.revoked_at is null
        require serverNow() < challenge.expires_at
        require recoveryContext.challenge_id == challenge.id
        require recoveryContext.account_id == challenge.account_id
        require recoveryContext.purpose == challenge.purpose
        require allowedChange(challenge.purpose, submittedChange)
        require evidenceSatisfies(challenge.required_evidence_policy)

        applyCredentialChange(challenge.account_id, submittedChange)
        markUsed(challenge.id)
        revokeOtherAffectedRecoveryGrants(challenge.account_id)
        applySessionRevocationPolicy(challenge.account_id)
        enqueueSecurityNotification(challenge.account_id)
    commit transaction
```

This is pseudocode, not a complete program. The example assumes core changes can execute within the same transaction boundary. If credentials or sessions live in another service, coordination and blocking usage during the transition window are needed; do not treat an asynchronous call as completed revocation.

Notifications are placed into a durable queue inside the transaction and sent after commit. Do not send a success email before the account change is actually confirmed.

Another design may consume the token when exchanging for a recovery grant. In that case, the replacement grant must continue to have its own scope, expiration, and anti-reuse mechanism. Do not consume the link only to create a grant that can be copied and used indefinitely.

## 8. Reducing ways URLs pass through places that do not need the secret

Forwarding can be intentional by humans, but can also happen through product integrations. For example, a user pastes the link into a ticket and the support system saves the raw URL into long-term history.

In the reference design:

- Security emails do not wrap links through marketing click-tracking services.
- Recovery pages do not send URLs containing tokens to analytics, error tracking, or support chat tools.
- Log filters at ingress and the application mask secret parameters before writing.
- Tokens do not appear in error messages, event names, or messages sent to support.
- Continuation endpoints navigate to fixed destinations in the application, never forwarding tokens to external URLs from user parameters.
- Sensitive pages return `Cache-Control: no-store`; do not treat this header as an ability to delete copies already created.

For referrers, the `Referrer-Policy: no-referrer` policy instructs browsers not to send referrer information from that document. This mechanism is described in [W3C Referrer Policy](https://www.w3.org/TR/referrer-policy/#referrer-policy-no-referrer). It does not prevent users from copying the address bar and does not hide the URL from the server that received the initial request.

After establishing the recovery context, the flow can redirect to a clean URL and retain only necessary secrets in server-side context. Cleaning the URL reduces subsequent exposures; it does not revoke copies of the URL others already hold.

## 9. Relation to lost MFA, passkeys, and sessions

In the account recovery module, links can be entry points for multiple access-loss scenarios. The following privileges must be kept separate:

```text
Allowed to open recovery case
    does not automatically imply
Allowed to change password
    does not automatically imply
Allowed to disable MFA or register replacement passkey
    does not automatically imply
Allowed to access account data
```

For example, a link belonging to a `RESET_PASSWORD` case must not be usable at a `REPLACE_AUTHENTICATOR` endpoint. Changing the endpoint name or passing a different `action` from the browser must not alter the granted purpose.

When the user completes recovery, both the recovery session and affected login sessions must be handled. If the system concludes the account may have been compromised, changing only the password may leave other access paths open.

OWASP recommends recovery tokens be time-limited, single-use, and after password reset the user should sign in via the normal mechanism rather than automatic login. The document also mentions the option to invalidate existing sessions. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

In this example, the completion notification is sent to a channel established by policy. The notification states only the type of change and how to respond if the user did not perform it; do not attach a token or a link with equivalent recovery privilege.

## 10. Handling cases where a user reports forwarding a link

Suppose Lan reports sending the URL into a group chat. Deleting the message from the group does not prove all recipients deleted their copies.

The reference handling is:

1. Revoke the exposed challenge and recovery grants created from that challenge.
2. If the action has not completed, start over per policy, with a new secret and required evidence.
3. If credentials have already changed, treat this as a suspected takeover situation requiring broader restoration of control.
4. Review sessions, authenticators, and recovery details changed within the relevant timeframe.
5. Keep records using internal case identifiers; do not collect raw tokens as "evidence".

Revoking a challenge is not equivalent to locking the entire account. Avoid turning the ability to submit a recovery request or open an unusual link into a denial-of-service tool against the rightful owner.

Support staff can request a non-secret case ID for lookup. If a support process asks users to send the original recovery link, that process itself is creating additional holders of the privilege.

## 11. Three scenarios to apply this reasoning

### Lan forwards the email to a colleague to ask for help reading instructions

If the link is enough to reset the password, the colleague can use that privilege. The fact that the email was originally sent to Lan's address does not invalidate the copy.

Proper design must limit the link's privileges according to the chosen assurance level, while providing secret-free instruction pages users can share when needing help.

### Lan opens the link on her phone and lacks the initiating cookie

This can be a legitimate operation. The device difference only indicates discontinuous context, not yet fraudulent behavior.

Lan should be routed into a device-switching branch or another recovery method. Neither silently drop the binding condition nor consume the token merely to return a missing-cookie error.

### A stranger uses the link before the rightful owner

If there is no other evidence and policy lets the link complete on its own, the single-use property cannot save the rightful owner. It only establishes that the privilege has already been used.

The design takeaway is: for someone holding only a copy not to be able to complete recovery, there must be a condition that the copy does not carry. That condition can be appropriate independent evidence, or binding to a verified context; the strength and limitations of each condition must be stated clearly.