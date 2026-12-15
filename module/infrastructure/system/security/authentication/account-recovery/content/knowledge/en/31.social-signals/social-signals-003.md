# Contact invitation security

## 1. Recovery contact invitation is a security operation

In account recovery, a **recovery contact** is a contact set up in advance to assist the account owner when they lose a password, MFA, passkey, or authentication device. Before that person can assist, the system must determine who is invited, who created the invitation, and whether the recipient genuinely agrees to the role.

**Contact invitation security** is the protection of the process of establishing this relationship. A hijacked invitation or one bound to the wrong person can create a recovery path controlled by an adversary, even though the normal sign-in flow still uses MFA.

For example, Lan wants to invite Minh as a recovery contact. If someone holding a session of Lan's can replace the recipient's address with their own and self-accept, the system could inadvertently turn temporary access into the ability to retake the account later.

NIST SP 800-63B-4 describes recovery contacts as the addresses of trusted acquaintances designated to receive recovery codes. The document also requires the ability to view and manage these contacts. [Source: NIST, Recovery Contacts](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-contacts).

This lesson builds an invitation model with explicit confirmation to analyze implementation risks. The states, data structures, and activation conditions below are illustrative designs. They are neither a mandatory NIST invitation protocol nor an implication that every service must implement contact-based recovery.

## 2. Distinguish three easily conflated events

| Event | Meaning | Privileges not yet implied |
| --- | --- | --- |
| Sending an invitation | The service created a request to an intended recipient | The recipient has seen, agreed, or is currently an active contact |
| Accepting an invitation | The policy-identified recipient agreed to participate | A specific recovery request has been approved |
| Assisting with recovery | An eligible contact participates in a separate recovery case | The contact has permission to sign in, read data, or change MFA arbitrarily |

Do not reuse a single token across all three events. An invitation acceptance token should only allow completing a specific relationship setup step. It is not a recovery code, an access token, or a blanket approval vote for all future recoveries.

An "email sent successfully" response is also not proof that the recipient controls the address. Even when mailbox access is verified, the system still has not automatically proven the real-world relationship between the two people.

Contact count does not automatically create multiple independent sources. Three addresses managed by one person or one mailbox do not implicitly equal three confirmers.

## 3. Risks to address right when creating an invitation

| Risk | Example | Key control point |
| --- | --- | --- |
| Account owner session hijacked | Adversary adds themselves as a contact | Appropriate re-authentication, configuration-change authorization check, and risk state |
| Invitation sent to wrong person | Mistyped address or bound to wrong tenant | Destination confirmation and server-side recipient binding |
| Link forwarded | Someone else opens the link and takes the role | Verify whether the accepting actor matches the intended principal |
| Token misused for wrong purpose | Invitation link fed into recovery completion endpoint | Separate purpose, endpoint, and privileges |
| Auto-acceptance during link scanning | Email scanner accesses URL before user | Do not mutate relationship state via GET or HEAD |
| Resend revives old link | Two different emails can both activate the role | Invitation generation and revocation of prior tokens |
| Race with revocation | Accept clicked concurrently with account owner cancellation | Transactions and current-state checks |
| Mail sending abuse | One account sends thousands of invitations | Rate limits by sender, recipient, and relationship |
| Impersonation in content | Display name makes recipient think it is an acquaintance | Display trustworthy context and instructions to decline |

No single attribute like "sufficiently long token" solves the entire table. Unpredictable tokens can still be forwarded; a valid signature can still accompany an invitation created by a hijacked session.

## 4. Who is allowed to create and modify invitations?

Adding a recovery contact is a security configuration change. The server must determine whether the caller is authorized to perform that operation for the exact account and organizational scope.

A policy may require recent re-authentication close to the time the invitation is created, using a method suited to the risk level. Do not rely solely on the browser having a long-lived session cookie. In particular, the restricted permissions of an incomplete recovery session should not automatically permit setting up a new contact and then using that very contact to bypass the missing step.

Useful constraints include:

- Derive the account owner ID from the server-authenticated and authorized context, without trusting an arbitrary `ownerUserId` in the body.
- Check the tenant, account type, and corresponding recovery contact policy.
- Do not let an "in-recovery" state automatically expand contact management privileges.
- Do not treat a newly added contact as pre-established evidence for an open case.
- Separate permission to send invitations from permission to modify other recovery conditions.

If a service allows setting up a contact during a special support workflow, that authority must come from independent evidence and a separate authorization step. The reasoning "need recovery in order to add someone to help recover" must not turn into a self-validating loop.

When an account shows signs of compromise, recently modified recovery data must be treated cautiously. OWASP emphasizes using independent, pre-established recovery evidence in suspected compromise scenarios. [Source: OWASP, Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

## 5. Bind to the right recipient and the right relationship

### 5.1. Delivery address is not an immutable identifier of a human

An email or phone number can change owners, be shared, or be forwarded. A display name is also not a secure identifying key.

An invitation should preserve a clear relationship:

```text
invitation_id
    ├── tenant_id
    ├── owner_user_id
    ├── intended_recipient_binding
    ├── relationship_id
    ├── purpose = RECOVERY_CONTACT_ENROLLMENT
    ├── generation
    ├── owner_security_epoch
    ├── issued_at / expires_at
    └── status
```

`intended_recipient_binding` is a server-managed reference to the intended destination or principal, not a client string that can be arbitrarily altered during acceptance.

If the recipient already has an account in the service, signing in and matching against verified identifiers can be required per policy. Do not just compare a display name or an email address self-entered by the recipient on the acceptance screen.

In federated identity systems, a subject must be interpreted together with its issuer and appropriate tenant scope. Do not treat two identical subject strings across two different providers as the same person.

### 5.2. Recipients without an account

A service may design confirmation via a contact channel rather than forcing everyone to register an account. In that case, the assurance level must be clearly stated: the system confirms channel access and procedural consent, without automatically verifying real-world identity.

A bearer-style link can be forwarded by the recipient. If policy requires preventing someone else from claiming the role via a forwarded link, holding the token alone is insufficient; an additional step binding to the right principal or confirming the intended channel per design is required.

If the mailbox is already compromised or the mailbox owner actively forwards all codes, additional email checks do not create an independent assurance source. This limitation must be recognized when deciding how much authority a contact is permitted to assist with.

Do not arbitrarily merge addresses by stripping dots, suffixes after plus signs, or applying one provider's rules to every domain. Misrouting due to improper normalization can result in misbinding privileges.

## 6. Invitation tokens carry only invitation-acceptance authority

Tokens should be generated by a cryptographic random generator, be sufficiently unpredictable, have an expiration, and be invalidated upon use. These are also the principles OWASP specifies for tokens in password reset flows; applying them to invitations is a design choice here. [Source: OWASP, General Security Practices](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

An illustrative design uses an opaque token generated from 32 random bytes, Base64url-encoded. This number is an implementation example for invitations, not a specific NIST requirement on invitation tokens.

The server must check simultaneously:

1. The token matches the invitation record.
2. Purpose is `RECOVERY_CONTACT_ENROLLMENT`.
3. Tenant, account owner, relationship, and recipient match the record.
4. The invitation generation is still current.
5. The status still permits acceptance and has not expired per server clock.
6. The account owner's security conditions have not invalidated the invitation.
7. The accepting actor satisfies the recipient binding policy.

Merely storing `expires_at` in a signed token is insufficient for early revocation. A JWT may be used in a suitable design, but revocation, single-use, and stale-generation protection still require server-side state or an equivalent mechanism.

With high-entropy random tokens, the invitation store can store a digest for verification instead of storing raw tokens. This differs from handling passwords or low-entropy answers. Storing a digest does not reduce the responsibility to protect token copies in mail delivery systems, logs, and queues.

If a queue needs to hold the full link for delivery, that data must be protected, with restricted access and retention lifecycle. Do not claim "hashes only" while an outbox table holds raw links indefinitely.

Invitation lifetime, activation waiting period, and recovery code lifetime are three different parameters. Do not take a recovery code's lifetime and blindly apply it to every invitation link.

## 7. Opening a link is not synonymous with consent

Email scanners, message previewers, or browsers may automatically access links. If `GET /contact-invitations/accept?token=...` directly activates the relationship, a preview request may be mistaken for the recipient's consent.

RFC 9110 defines GET and HEAD as methods with safe semantics, intended for retrieval rather than requesting state changes. [Source: RFC 9110, Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

A more appropriate flow is:

1. GET opens a page explaining the invitation and checks usability as needed.
2. The recipient signs in or verifies the channel per policy.
3. The page displays the role, the inviter, and choices to accept or decline.
4. The recipient deliberately submits a CSRF-protected POST.
5. The server re-checks all conditions before recording consent.

GET or HEAD must not consume the token, accept the invitation, decline on the user's behalf, or activate the contact. Creating a short-lived presentation context or logging access must be separated from mutating security relationship state.

Do not merely switch GET to POST and auto-submit a form as soon as the page loads. That approach still lacks explicit consent and can be triggered by automated tasks.

POST also does not automatically prevent CSRF. When using session cookies, appropriate defenses such as session-bound CSRF tokens and request-origin checks per application architecture are needed. The confirmation page must also be protected from UI framing to prevent clickjacking.

### Protecting links during navigation

Several implementation measures need to be designed together:

- Use HTTPS and a reliably configured link-sending domain.
- Do not let caller input determine the host or redirect to an arbitrary domain.
- Restrict third-party content on pages containing tokens.
- Apply an appropriate referrer policy, such as `Referrer-Policy: no-referrer`, and avoid caching pages containing secrets.
- Exclude tokens from access logs, analytics, error reports, and session replay data.
- Do not put the entire URL containing the token into redirect parameters sent to sign-in pages or identity providers.

Invitation context can be stored on the server and passed along via a narrowly scoped opaque reference. Redirecting back must bind to the exact flow and session, rather than using an arbitrary `returnTo` parameter to leak tokens to other websites.

Scrubbing the URL after opening does not erase copies already written to logs or intermediate infrastructure. Leakage must be reduced right at the point requests are received.

## 8. Separate invitation state from contact state

An invitation model may include:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACCEPTED: Valid recipient agrees
    PENDING --> DECLINED: Recipient declines
    PENDING --> REVOKED: Account owner cancels
    PENDING --> EXPIRED: Past expiration
    PENDING --> SUPERSEDED: New generation issued
```

`ACCEPTED` records the acceptance event. The contact relationship has its own lifecycle:

```text
PENDING_ACTIVATION -> ACTIVE -> SUSPENDED or REVOKED
```

In this model, acceptance creates a `PENDING_ACTIVATION` relationship. The relationship only transitions to `ACTIVE` when the service's activation conditions are met. Depending on policy, conditions may include notification over an existing channel, additional confirmation, or a predetermined waiting period.

There is no universal waiting period suitable for every service. What matters is that the server enforces that condition and does not let the client self-submit `active=true`.

If a service allows immediate activation upon acceptance, that must still be explicitly represented as a policy decision; do not let "email opened" accidentally serve as the activation decision.

An accepted invitation should not act as a permanent relationship management tool. When a contact wants to withdraw from the role, the system uses a separately authorized operation to revoke the relationship. Do not let someone holding an old link arbitrarily enable, disable, or change recipients later.

## 9. Reference flow from sending to acceptance

```mermaid
sequenceDiagram
    participant O as Account Owner
    participant S as Server
    participant D as Delivery Channel
    participant C as Contact

    O->>S: Request to invite contact after appropriate auth step
    S->>S: Check authorization, rate limits, and security config
    S->>S: Create PENDING invitation and delivery record
    S->>D: Send narrowly scoped link
    D-->>C: Invitation
    C->>S: GET open page
    S-->>C: Explain role, consent not recorded yet
    C->>S: Sign in or verify channel
    C->>S: POST accept with required evidence
    S->>S: Re-verify and consume token in transaction
    S->>S: Create PENDING_ACTIVATION relationship
    S-->>C: Choice recorded
    S-->>O: Notify contact change
```

Notifications to the account owner should go to appropriate established notification channels, rather than solely to the newly entered address. Content needs a way to review and report unauthorized changes.

Do not include passwords, MFA codes, recovery codes, or sensitive data of the account owner in the invitation email. The recipient needs to understand they are invited to assist with recovery, without needing permission to view private account contents.

User-chosen inviter names must be displayed safely and must not give the impression that the service has verified a real-world relationship. The invitation should also explain that the service never asks the recipient to provide the inviter's password.

## 10. Resending, revocation, and concurrency handling

### 10.1. Resending does not create multiple valid tokens

One implementation approach is incrementing `generation` on re-issuance, transitioning the prior invitation to `SUPERSEDED`, and allowing only the current generation to be accepted.

Delivery records sitting in queues must also be handled. An older email may arrive after a newer email. The server must still reject the old token, even if delivery ordering leads the user to think it is the newest link.

Mail delivery workers should check current status and generation before sending when possible. However, an email already handed off to a provider can still arrive after revocation. Therefore, safety must not depend on being able to recall an email from a mailbox.

Do not reassign the destination of an old token when the inviter edits the address. Changing the recipient must be treated as a new invitation, with a new binding and new token per policy.

### 10.2. Revocation must win over late operations in a consistent order

If the account owner revokes an invitation and the recipient accepts nearly simultaneously, the two operations must be serialized via locks or appropriate conditional updates.

- If revocation takes effect first, the acceptance operation must not re-activate it.
- If acceptance completed first, the cancellation request must handle the newly created relationship under revocation policy, rather than only looking for an invitation still in `PENDING`.
- If an activation job runs after a relationship revocation, it must read the current state and not restore that relationship.

A security configuration version, such as `owner_security_epoch`, can help invalidate pending invitations when configuration changes or risk events occur. Version comparisons must occur inside the same synchronization mechanism as the write operation; reading once before the transaction and relying on it forever does not resolve races.

### 10.3. Single-use still requires clear retry behavior

Two identical POSTs due to network retries should not create two contacts. The server may return the current status to the right recipient after verifying the binding, without triggering additional security side effects.

If the invitation had been accepted and the relationship was subsequently revoked, retries must reflect the revocation. Do not return a historical result that misleads the client into thinking the relationship is still active.

## 11. Example of recording consent server-side

The following is **pseudocode in Java syntax**. It illustrates the order of checks, not a complete implementation or library API.

Before calling the function, the HTTP handler layer must check CSRF, session authentication or recipient evidence, input limits, and appropriate rate limits. `actor` is a server-verified context, not a self-declared client object.

```java
ContactState acceptContactInvitation(
        String invitationId,
        String rawToken,
        VerifiedActor actor,
        Instant now) {

    // Lock both invitation and relevant owner policy/relationship state.
    return repository.inEnrollmentTransaction(invitationId, tx -> {
        var invitation = tx.invitation();
        var ownerPolicy = tx.ownerSecurityPolicy();

        tokenVerifier.requireMatch(rawToken, invitation.tokenDigest());

        if (!invitation.purpose().equals("RECOVERY_CONTACT_ENROLLMENT")
                || !recipientBinding.matches(invitation, actor)
                || !ownerPolicy.belongsTo(invitation.ownerUserId(),
                                         invitation.tenantId())) {
            throw new InvitationNotUsable();
        }

        // A retry reports current state; it never recreates a revoked relation.
        if (invitation.acceptedBySameActor(actor)) {
            return tx.currentRelationshipState();
        }

        if (!invitation.pending()
                || !now.isBefore(invitation.expiresAt())
                || !tx.isCurrentGeneration(invitation)
                || invitation.ownerSecurityEpoch() != ownerPolicy.epoch()
                || !ownerPolicy.contactEnrollmentAllowed()) {
            throw new InvitationNotUsable();
        }

        var relationship = tx.createPendingContactIfAbsent(
            invitation.relationshipId(),
            invitation.ownerUserId(),
            actor.verifiedRecipientBinding()
        );

        tx.markInvitationAccepted(invitation.id(), actor.id(), now);
        tx.enqueueBoundedNotification(relationship.id());
        tx.recordConsentEvent(invitation.id(), relationship.id(), actor.id());

        return relationship.state(); // PENDING_ACTIVATION in this example
    });
}
```

The transaction must ensure that creating the relationship, consuming the token, and recording consent are not split into steps that can partially complete. The relationship record also needs appropriate unique constraints to handle concurrent or retried requests.

Notification delivery records can use a transactional outbox. The notification dispatcher must resist duplicate processing and must not revive a revoked invitation. Failed notifications must be tracked, and whether a relationship may activate before notification succeeds must be governed by explicit service activation conditions.

Do not merely check the token and then trust the remaining IDs in the body. A recipient could hold a valid token for one invitation and try to apply it to another account. All bindings must be retrieved from or checked against the server-side invitation record.

## 12. Abuse prevention, privacy protection, and privilege limits

### 12.1. Limit invitation sending as a harassment channel

Rate limits can be applied per sender, target account, destination address, and relationship pair. Limiting by IP alone easily affects users sharing networks while still missing distributed senders.

Resending must not continuously extend an invitation indefinitely or bypass the recipient's decline choice. There must be ways to ignore, report, or block invitations within an appropriate scope.

API callers should not receive excessive details like "this address has an account", "currently suspended", or "already a contact for three other people". Even if recipients must sign in, the invitation flow should still avoid becoming an account enumeration oracle.

### 12.2. Store and display only necessary data

An audit trail record may include invitation ID, relationship ID, creator, acceptor, generation, policy version, and state transition timestamps. There is no need to log raw tokens or full mailbox contents.

Inviters must be able to manage their contacts. Recipients also need to know the role, how to withdraw from the role, and the scope of shared information. Do not display the account owner's address book or other contacts just because a recipient opened an invitation.

Inviting someone to be a recovery contact does not automatically grant permission to import or read their address book. If external integrations exist, access permissions must fit the purpose and minimize required data.

### 12.3. Eligibility to participate in a recovery case is checked separately

When a future recovery request occurs, the server must determine whether the relationship is eligible for that specific case: established at the right time, still active, not revoked, and satisfying current policy.

A relationship snapshot used for a case helps identify expected evidence sources, but should not be a reason to ignore a subsequent revocation or new compromise indicators. Historical conditions and current conditions must be evaluated together.

Three typical scenarios:

**Recipient opens link but does not click agree:** the relationship is still not accepted. Do not send recovery assistance requests as if that person were enrolled.

**Link is forwarded to someone else:** the server checks recipient binding; a valid token does not automatically permit changing the participant.

**Contact newly added during recovery:** do not automatically use the new relationship to prove authority for a case lacking evidence. Handle through permitted processes to avoid creating a self-confirming source.

Secure invitations establish a relationship with clear principals, consent, scope, and lifecycle. Account recovery remains a separate decision based on all required evidence and policies.