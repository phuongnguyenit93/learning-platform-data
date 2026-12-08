# Email invitation lifecycle

## 1. An Email Invitation Is a Conditional Permission Offer

An email inviting someone to join an organization, project, or workspace typically contains a link for the recipient to join. Behind that seemingly simple action lies an authorization workflow: who is allowed to invite whom, into which tenant, with which roles, within what scope, and before what deadline.

**Email invitation lifecycle** is the business lifecycle of an invitation, from proposal, approval, and issuance through acceptance, declination, expiration, revocation, or supersession. Sending the email is only an information-delivery step; it does not by itself create valid membership.

In business logic security, the primary risks include:

- Creating an invitation with higher privileges than the actor is allowed to delegate.
- Using a token from one tenant to join another tenant.
- Accepting an invitation with an account that is not the intended recipient.
- Using an old link after revocation, resend, or a role change.
- Accepting concurrently multiple times to create duplicate memberships or over-consume seat quotas.
- Confusing revoking an invitation with revoking the permissions of an already joined member.

This lesson builds the invariants, state machine, transactions, idempotency, and test scenarios for those risks.

### Running Scenario

Tenant "t-acme" has a project "project-7". A manager is allowed to invite collaborators as `READER` in this project, but cannot grant `TENANT_ADMIN` or permissions on other projects.

The manager invites the address "linh@example.net". This lesson's reference design requires the recipient to sign in with an account having a verified address matching the invitee, confirm acceptance explicitly, and satisfy current policy. Sensitive roles may require approval or step-up authentication.

This is a reference design choice. A product that uses a link as a bearer capability allowing any holder of the link to join must explicitly state the transferability scope and risks; it must never accidentally adopt that model while the UI promises "only the recipient of this email can join."

The states and schemas below are illustrative, not a mandatory standard of any email provider or identity system.

## 2. Distinguishing Invitations, Emails, Identities, and Memberships

| Object | Role | What It Does Not Prove |
| --- | --- | --- |
| Invitation | Conditional offer of a set of permissions | That the invitee has joined |
| Email delivery | Delivers content to a contact channel | That the account owner read or consented |
| Invitation token | Evidence to look up and execute the acceptance flow | That the caller may choose the tenant, role, or recipient |
| Authenticated identity | Account authenticated by the system | That the account is eligible for every invitation |
| Verified email binding | Binding between an address and an identity from a trusted source | That a single real-world person owns the mailbox |
| Membership | Permission relationship already granted in the tenant/scope | That the invitation that created it can still be reused |

Emails can be forwarded, shared in a group mailbox, or read by others. The system needs an identity model commensurate with the privilege level, rather than inferring "knowing the link" means "is the right person" in every case.

An address sharing the company's domain also does not by itself prove the user belongs to that company. If a tenant requires SSO or a specific identity source, email matching does not replace that requirement.

Once created, a membership must be managed by its own lifecycle: changing roles, suspending, revoking, or leaving the organization. Cancelling an email or deleting an invitation does not automatically reverse already granted permissions.

## 3. Write the Invariants Before Designing Endpoints

### 3.1. Tenant and Delegation Authority Invariants

~~~text
invitation.tenant_id is a tenant in which the actor has invite authority
every resource in invitation.scope belongs to that tenant
invitation.roles/scope lie within the actor's authority or delegable grants
the approver has authority over the exact proposed permission set
membership upon acceptance receives permissions only from the valid server-side invitation
~~~

Member-management permission does not implicitly include permission to grant every role. A permission matrix may be required to specify which role can invite which role, into which resources, and whether an independent approver is required.

Never accept role, tenant, or scope from the acceptance form as a source of authority. Those fields may be displayed so the recipient understands the offer; effective values must come from the verified invitation.

The default-deny principle and per-request, object-level authorization checks are presented in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). For invitations, apply them to creation, viewing, resending, modification, revocation, and acceptance—not only the initial creation endpoint.

### 3.2. Recipient Invariants

~~~text
the authenticated identity satisfies the invitation's recipient binding
the address used for matching comes from a trusted verification source
the recipient binding is not silently changed during resend
an invitation cannot be used to take over or merge another account
~~~

Do not trust an `email_verified` field submitted by the client. When receiving claims from an identity provider, verify the issuer, audience, signature, and claim semantics according to the accepted configuration.

Address normalization policy must be consistent across registration, verification, and invitations. Do not strip dots or `+tag` parts by default for every domain. Transformations that collapse two distinct mailboxes into one key can cause identity mis-binding bugs.

If the product supports multiple verified emails for one identity, define clear rules on which address may accept an invitation, verification validity, and handling when an address is removed. An account having a matching display email is insufficient if that email is unverified.

### 3.3. State and Single-Use Invariants

~~~text
Acceptable
  => state = ACTIVE
  AND token belongs to current generation
  AND token has not been revoked
  AND now < expires_at
  AND approval/grant/policy still permits
  AND recipient binding is valid

Successful acceptance
  => creates exactly one membership effect
  AND invitation transitions to ACCEPTED in the same transaction
  AND records accepted_by and membership_id that the client cannot choose
~~~

`ACCEPTED` must never transition back to `ACTIVE` via resend. A membership later revoked must also never be recreated by clicking an already used link.

Expiration must be enforced on the acceptance path. A cleanup job might not have run yet; an invitation must never remain usable merely because the database `state` column still says `ACTIVE`.

## 4. Invitation State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Proposed permissions require approval
    DRAFT --> ACTIVE: Meets issuance conditions
    PENDING_APPROVAL --> ACTIVE: Approved for exact proposal
    PENDING_APPROVAL --> REVOKED: Proposal cancelled
    PENDING_APPROVAL --> EXPIRED: Proposal expired
    ACTIVE --> ACTIVE: Resend per policy, increment generation when rotating token
    ACTIVE --> ACCEPTED: Right person, right authority, within expiry
    ACTIVE --> DECLINED: Recipient declines with appropriate authentication
    ACTIVE --> REVOKED: Revoked
    ACTIVE --> EXPIRED: Expired
    ACTIVE --> SUPERSEDED: Replaced by new invitation
    DRAFT --> REVOKED: Draft cancelled
    ACCEPTED --> [*]
    DECLINED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
~~~

Email delivery has its own lifecycle such as `QUEUED`, `PROVIDER_ACCEPTED`, `BOUNCED`, or `UNKNOWN`. Do not use `SENT` as the sole prerequisite for acceptance: a link that reached the right person may be used before the provider's callback updates.

Conversely, a `delivered` or `open` callback must not transition the invitation to `ACCEPTED`. Those signals do not prove consent to grant permissions and may originate from scanners or automated content prefetching.

`VIEWED` can be an observational attribute, not a state that invalidates the token. A user opening the link multiple times, switching devices, or returning after login must not accidentally break the workflow merely by viewing the page once.

### Sensitive Changes Must Regenerate the Basis

Changing the recipient, tenant, role, or scope can alter the nature of the offer. The reference design marks the old invitation `SUPERSEDED`, invalidates old tokens, and creates a new invitation through full authorization and approval checks.

If a product allows editing the same invitation ID, it must create a new revision/generation and invalidate tokens and approvals that no longer match. Never edit the role in a database row and let an old link grant new permissions the recipient was never informed of.

## 5. Data Model to Enforce the Constraints

| Field | Meaning |
| --- | --- |
| invitation_id, tenant_id | Identity and tenant boundary |
| recipient_email_key | Matching key per address policy |
| recipient_binding_version | Recipient binding version |
| roles, resource_scope | Immutable permission proposal within a revision |
| revision, invitation_digest | Revision and digest of permission-affecting content |
| created_by, authorizing_grant_id | Creator and authority source sustaining the invitation |
| approval_id, approval_policy_version | Approval basis if required |
| state, token_generation | Current state and token generation |
| token_digest, digest_key_id | Token verification data, not raw secret |
| issued_at, expires_at, absolute_deadline | Server-controlled deadlines |
| accepted_at, accepted_by, membership_id | Invitation consumption outcome |
| seat_reservation_id | Seat reservation if the business has member limits |
| command_id, idempotency_key_ref | Links retries to the original effect |

The invitation digest should include tenant, recipient, roles, scope, and relevant conditions in a canonical representation. Approvals must bind to that digest, not solely to an invitation ID whose contents can be edited.

Authority may attach to an organizational grant rather than permanently depending on the person who clicked create. If the creator leaves the company, policy must define whether the organization's invitation remains valid or is revoked. Never silently treat `created_by` as the entire authority source; nor ignore that the underlying grant was withdrawn.

Role IDs can also change meaning over time. For custom roles, preserve a permission version or digest and verify it upon acceptance. If effective permissions expanded, do not automatically grant the new scope based on an approval for the old content.

### Two Types of Time Limits

`expires_at` is the current deadline of the invitation or generation. `absolute_deadline` is the maximum lifetime of the invitation series per policy, used to prevent resends from extending validity indefinitely.

Illustrative example only: a generation is valid for 24 hours, while the total invitation series cannot exceed seven days from initial issuance. On resend, the new deadline must not exceed `absolute_deadline`. Products may choose different durations based on risk and purpose.

Store UTC and read server time at the decision point after acquiring locks. Never trust timestamps from the browser. This lesson's rule considers exactly `expires_at` to be already expired.

## 6. Issuing, Storing, and Protecting Tokens

Tokens must be unpredictable, have a clear purpose, bind to the exact invitation, and produce at most one acceptance effect. A straightforward design uses a sufficiently strong random secret, such as 32 bytes from a CSPRNG, encoded in a URL-safe format.

You can use a structure such as:

~~~text
https://app.example/invitations/open?id=<invitation_id>&token=<random_secret>
~~~

The invitation ID must not be treated as a secret. The secret must be checked against the stored digest and current generation. Enforce length limits, strict parsing, and an appropriate digest comparison mechanism rather than ad-hoc secret comparison.

OWASP advises that account recovery tokens be cryptographically random, securely stored, single-use, and time-limited. Those secret-management principles are useful for invitation token design; membership-granting rules must still be defined separately. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Do not reuse the same token across invitations, password resets, and email verification without purpose/audience bindings. For signed tokens, a valid signature does not replace server-side state, token generation, and revocation checks.

### Digest in the Invitation Table and Secret in the Delivery Flow

Storing only a digest for token verification limits damage if the invitation table is exposed. However, the email delivery worker still needs the secret to build the link. You cannot recover the secret from the digest and assume the outbox automatically has enough data.

One approach is:

1. Generate the secret before writing the issuance command.
2. Store the digest on the invitation.
3. Store the delivery packet containing the link encrypted or as a reference to a protected secret store.
4. Write the packet/outbox in the same transaction as the invitation.
5. Delete or revoke read access to the delivery secret after the policy-defined window.

Temporary secrets in process memory, queues, dead-letter queues, and backups also require protection policies. Never serialize raw tokens into error logs for debugging.

If using HMAC as the token lookup digest, keep the key outside the database and plan for key versioning. A high-entropy random token is not a user-chosen password; do not apply a password-hashing recipe while neglecting secret management in the delivery system.

### Protecting the Link

Use a trusted configured origin to build URLs; never assemble them from arbitrary `Host` headers or uncontrolled redirect URLs. Include only necessary data in the link, avoiding carrying roles or sensitive addresses as sources of authority.

The invitation-opening page should not load third-party resources that could receive the token via URL or referrer. Apply appropriate referrer, caching, and log-redaction policies; you may redirect to a clean URL after safe handling, provided that redirect does not consume acceptance rights.

Tokens may still linger in browser history, email clients, or compromised devices. Expiration, revocation, identity binding, and least privilege must work together; HTTPS does not solve every token leakage vector.

## 7. Creating the Invitation and Sending Email After Commit

An invitation creation command must check at least:

1. The actor has invite authority in the specific tenant and resource scope.
2. The proposed roles belong to the delegable set, not arbitrary roles declared by the client.
3. The tenant, resources, and authority source remain active.
4. Approval or step-up authentication conditions are satisfied.
5. The recipient is normalized per policy and violates no invitation rules.
6. Invitation quotas, seat limits, and send limits remain available.
7. Duplicate requests do not create extra invitations or unintended emails.

For invitations requiring approval, create `PENDING_APPROVAL` first. Never issue an immediately acceptable link and rely on the UI to hide the button before approval.

Illustrative transaction:

~~~text
BEGIN
  verify authority, policy, and relevant expected revision
  claim idempotency key, verify request fingerprint
  reserve seat or check quota per design
  INSERT invitation with accepted roles/scope/recipient
  store token digest if ready for issuance
  write protected delivery packet and outbox
  write audit and command result
COMMIT
~~~

The relay sends the email from committed data. If the transaction rolls back, no valid email is emitted from that transaction. Never call the mail provider inside the transaction and assume a database rollback can unsend the email.

If an idempotency key belongs to the same tenant, actor, and operation but the request changes email, role, or scope, return a conflict instead of reusing that key for a new effect. The request fingerprint retains meaningful content and version references without logging secrets.

The email should accurately describe the offer: organization, purpose, and invited permissions at a safe disclosure level. Avoid attaching sensitive project data prior to membership. User-supplied organization names, inviter names, and notes must be safely rendered, preventing HTML injection or content spoofing.

### Delivery Workers Must Also Check Lifecycle

Before submitting the email, check that the invitation and generation are still permitted to be sent and retain useful validity. A stale outbox entry after revocation must never regenerate a token or flip the state back to `ACTIVE`.

The email may already have been accepted by the provider before revocation, or delivered late. Never promise that old emails can be recalled from mailboxes; safety must live in the redeem step always checking current state and generation.

Bounces or timeouts belong to the delivery lifecycle. Policy may halt retries, require fixing the address via a new workflow, or notify the inviter; never auto-create membership or switch the recipient from an unauthenticated callback.

## 8. Opening the Link, Signing In, and Confirming Acceptance

### GET Only Opens the Page, Never Grants Permissions

Prefetchers, link scanners, or email clients may issue GET requests without user consent. Never design `GET /accept?...` to consume tokens and create memberships.

RFC 9110 distinguishes safe methods and requires not performing unsafe actions via safe methods, including cases where the URI contains parameters selecting an action. This aligns with keeping the invitation landing page read-only and moving acceptance to an explicit command. [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

Reference flow:

~~~text
GET opens link
  -> displays only minimal info and publishable status
  -> sign in or register via standard identity flow
  -> verify recipient binding per policy
  -> display organization, scope, and roles for user confirmation
  -> POST acceptance with CSRF protection if using session cookies
  -> transaction creates membership and consumes invitation
~~~

POST does not prove active user consent if the page auto-submits on load. The UI must require an intentional confirmation action, and the server must run full checks rather than treating the HTTP method as the sole defense.

A pre-login page must not expose member lists, documents, or internal data merely because the viewer knows the invitation ID. Even a valid secret grants only the view level allowed by policy.

### User Signed In with a Different Account

For example, the link was sent to "linh@example.net" while the browser holds a session for "an@example.org". Never take `user_id` from the current session and immediately grant permissions.

Display an appropriate prompt to switch accounts or add and verify the address through the standard workflow. Never auto-attach the invited email to the logged-in account or merge accounts by an unverified email string.

When creating a new account, complete identity requirements before granting membership. Do not create an `ACTIVE` membership and rely on an unverified-email flag hoping every downstream API checks it properly.

For tenants requiring SSO, step-up authentication, or organizational conditions, an invitation must never become a bypass around that policy. An `email_verified` claim from an issuer not accepted by the tenant is also insufficient.

### Preserving Context Safely Across Sign-In

Continuation state must bind to the invitation and session via a protected, time-limited mechanism. Never let a login callback accept a different `tenant_id` or `role` and apply it to the same token.

Post-acceptance redirects should use internal paths or an allowlist of destinations. Never forward the token to a client-supplied `return_url`. If a short-lived continuation code replaces the raw token, that code is also sensitive data requiring purpose and expiration controls.

## 9. Transactional Acceptance: Granting Permissions Exactly Once

Checks performed on the landing page are only for user experience. On POST, every condition that could have changed must be re-verified on the server.

The following Java snippet is application-layer pseudocode illustrating the contract and control ordering, not a complete compilable program:

~~~java
AcceptResult acceptInvitation(AuthContext auth, AcceptCommand cmd) {
    AuthenticatedActor actor = authentication.requireActor(auth);
    csrf.requireValidIfCookieSession(auth, cmd);
    ParsedInviteToken token = tokens.parseWithLimits(cmd.token());

    return unitOfWork.inTransaction(() -> {
        Invitation invite = invitations.lockById(cmd.invitationId());

        // Contract requires both ID and secret to match the current invitation.
        tokens.requireMatches(invite, token);
        Account account = accounts.lockByAuthenticatedId(actor.accountId());
        account.requireActive();

        if (invite.state() == ACCEPTED) {
            invite.requireAcceptedBy(account.id());
            receiptPolicy.requireCanRead(account, invite);
            return AcceptResult.alreadyApplied(invite.membershipId());
        }

        invite.requireState(ACTIVE);
        recipientPolicy.requireVerifiedBinding(account, invite);

        // Lock or version-check the underlying authorization grounds.
        GrantSnapshot grant = grants.lockAndRequireCurrentAuthority(invite);
        approvalPolicy.requireCurrentApproval(invite, grant);
        tenantPolicy.requireJoinAllowed(invite.tenantId(), account);
        rolePolicy.lockAndRequireExactAuthorizedGrant(invite, grant);

        MembershipSlot slot = memberships.lockSlot(
            invite.tenantId(), account.id());
        slot.requireNoExistingMembershipForCreate();
        SeatAllocation seats = seatPolicy.lockForAcceptance(invite);

        // Read time after steps that may wait on locks.
        Instant now = trustedClock.instant();
        invite.requireNotExpiredAt(now);
        seats.requireUsableAt(now);

        Membership member = memberships.createFromInvitation(
            slot, account.id(), invite.tenantId(),
            invite.rolesSnapshot(), invite.scopeSnapshot());

        seats.consumeFor(member.id());
        invite.markAccepted(account.id(), member.id(), now);
        invitations.save(invite);

        AuditRecord record = audit.invitationAccepted(
            actor, invite, member, grant, now);
        auditRepository.insert(record);
        outboxRepository.insertMembershipCreated(record, member);
        return AcceptResult.applied(member.id());
    });
}
~~~

Tokens may carry a public selector or generation; these must not be trusted independently of the secret and invitation state. Callers must not select tenant or role in `AcceptCommand` as an authority source.

The repositories in the example share a unit of work. Creating the membership, consuming the reservation, transitioning the invitation state, and writing audit/outbox must commit or roll back together. If an error occurs after creating the membership but before marking `ACCEPTED`, the entire transaction must roll back.

Checking recipient binding must coordinate with account email-change paths; externally verified data requires an explicit trust contract. Never assume locking a local row locks state at an external identity provider.

Lock ordering must be consistent across accept, revoke, resend, grant updates, and membership management to prevent deadlocks and TOCTOU gaps where authority is checked and then revoked. Optimistic concurrency or conditional updates can achieve equivalent guarantees if conflicts are handled completely.

### Two Concurrent Acceptance Requests

One request wins the transition from `ACTIVE` to `ACCEPTED` and creates the membership. The other must receive the already-applied result for that exact account or a safe conflict; it must not re-run permission granting.

A unique constraint on membership in the domain prevents two separate paths from creating duplicates. Locking only the invitation is insufficient when two distinct invitations target the same account.

An "already accepted" receipt is not a second token redemption granting new permissions. You may return the historical outcome to the same authenticated account after read authorization checks, but never re-enable a membership if it was subsequently revoked.

If used token digests are purged per policy, reading historical results should go through a separate authenticated, authorized receipt endpoint rather than re-issuing a link because the secret is gone.

### Acceptance Racing Against Revocation

Both operations must serialize on the invitation:

~~~text
Revoke commits first
  => accept sees REVOKED and creates no membership.

Accept commits first
  => invitation is already ACCEPTED;
     revoking the invitation must not promise that the membership never existed.
~~~

When acceptance wins, stopping access requires a separate authorized, audited membership revocation/suspension command. Never rewrite `ACCEPTED` history to `REVOKED` while leaving an active membership behind.

`expires_at` is checked at the defined decision point inside the transaction after lock waits. A check before waiting on locks is insufficient. If the system guarantees deadline enforcement at commit or in an external authorization system, design the corresponding mechanism rather than inferring that guarantee from an `if` check in a controller.

### Existing Membership

Do not default to an "upsert that overwrites role from the invitation on duplicate." That can turn an invitation into a privilege-escalation path bypassing role-change workflows.

The reference design rejects the conflict and requires a dedicated membership-modification flow. Another policy may close the redundant invitation as `SUPERSEDED`, return "already a member," and release the reservation within the transaction. In all cases, never automatically union permissions.

## 10. Resending, Changing Invitations, Expiration, and Revocation

### Resend Must Have a Clear Contract

There are two common options:

| Policy | Token Handling | What Must Be Guaranteed |
| --- | --- | --- |
| Resend same generation | Old link stays valid within original expiry | No privilege increase, no silent extension, protect secret for resending |
| Rotate token on resend | New generation replaces old generation | Old tokens and jobs lose validity; user knows the latest link |

This lesson does not assume both policies coexist by default. Choose one explicit policy per invitation type and test the full resend path.

When rotating tokens, the transaction must check permissions, quota, and expected revision; increment generation, replace the digest, cap expiry, and record a new email intent. Never emit the new token externally before the generation-updating transaction commits.

An old email may arrive after a new email. The redeem step must check the current generation, return an appropriate message for a superseded link, and never resurrect an old generation. Delivery callbacks for old emails must not overwrite the invitation either.

Automatic resends due to transport errors should not necessarily rotate a new token. If every transport retry increments generation, the system may continually invalidate links already delivered to the recipient.

### Changing Email or Role Is Not a Normal Resend

Changing the recipient from Linh to someone else changes who receives permissions. Changing `READER` to `ADMIN` changes the privilege level. Both require re-checking authority, approval, and recipient binding rather than hiding behind a "resend" endpoint.

In the new-invitation model, the old record becomes `SUPERSEDED` and old tokens are blocked. This action must be atomic with managed resources such as seat reservations, or use an explicit handoff state machine.

### Expiration Does Not Depend on Cron

Even if a job has not yet updated `state` from `ACTIVE` to `EXPIRED`, the acceptance path must reject when `now >= expires_at`. Cleanup serves display, resource release, and retention—not as the sole security barrier.

To re-invite after expiration, create a new issuance decision with current permissions. Never clear `accepted_at`, decrement generation, or arbitrarily extend the expiry of an expired token.

An `EXPIRED` record should also not be deleted immediately while replays or investigations may still occur. Retain appropriate minimal metadata, while raw secrets and delivery packets may have shorter lifetimes.

### Revoking Invitations vs. Revoking Memberships

For an unaccepted invitation, revocation prevents the link from granting permissions, stops any stoppable delivery jobs, and releases reservations per policy. The caller must have authority on the exact tenant and invitation.

For an `ACCEPTED` invitation, return a clear outcome indicating the join already happened. Removing permissions requires a separate membership command, which may include revoking sessions, tokens, or permission caches per system architecture.

Never promise that an already sent email can be pulled back from a mailbox. Invalidating the link and effective permissions are the actions controllable on the server.

## 11. Quotas, Reservations, and Multiple Concurrent Invitations

Idempotency protects retries of the same command, but does not stop an actor from issuing many different commands. Limit pending invitations, emails sent, resend counts, and delegable permission scopes.

Depending on the model, you can use these constraints:

| Constraint Scope | Purpose |
| --- | --- |
| Tenant + actor + operation + idempotency key | Retrying a request creates no extra effect |
| Tenant + recipient key + purpose/scope of active invitation | Limits meaningless duplicate offers |
| Tenant + account ID for tenant membership | Prevents duplicate memberships via two invitations |
| Invitation ID + token generation + mail kind | Prevents duplicate emails from re-receiving the same outbox event |
| Reservation ID or allocation key | Reserves/consumes/releases a seat without duplication |

Uniqueness of active invitations should not rely on a pre-read followed by an unconstrained insert. If an old record expired before cleanup ran, the creation command must resolve that state safely rather than skipping uniqueness or making cron a prerequisite for usability.

### Two Member-Quota Models

**Reserve on invite:** a pending invitation holds a bounded reservation. On acceptance, convert the reservation into an active seat in the same transaction. Revoke/expire releases it idempotently. Resend does not claim an extra seat for the same reservation.

**Check only on accept:** the invitation does not guarantee a seat will remain available. On acceptance, atomically lock/claim quota together with membership creation. If full, return a clear error without transitioning the invitation to `ACCEPTED`.

Never count members and then insert in two separate transactions. Two concurrent users could both observe the last seat and exceed the quota.

Reservation cleanup jobs and acceptance also need concurrency control. Never let a cleanup job release a seat that was just converted into a membership so a subsequent creation reuses that seat. Each reservation needs state/version and a link to its consumption outcome.

### Multiple Invitations for the Same Account

If two invitations belong to the same tenant with different scopes, they do not automatically gain authority to merge scopes into one membership. The reference design requires that no prior membership exist; changing permissions goes through a dedicated command.

If a product allows adding scopes via invitation, each addition must check authority, approval, existing permissions, and suspension status. That is an additive authorization workflow, not merely handling a duplicate-key error.

A member previously removed or banned must not return via a leftover old invitation. Tenant policy must define re-entry conditions, who may re-grant access, and required audits.

Resend applies only to `ACTIVE`, unexpired invitations whose authority remains valid per policy; it must never revive `ACCEPTED`, `REVOKED`, `DECLINED`, `EXPIRED`, or `SUPERSEDED` via an arbitrary flag.

## 12. Abuse Prevention, Information Leakage, and Audit Retention

### Do Not Turn Invitations into Spam or Enumeration Tools

Rate-limit by tenant, actor, recipient key, and operation. IP-only rate limiting is insufficient when one account invites many addresses, and can adversely affect users sharing a network.

Public messages should avoid revealing whether an account exists, which organizations it belongs to, or its current role. Authorized administrators may view management details, but that visibility must never open on unauthenticated link-landing endpoints.

Wrong tokens or guessable invitation IDs must not return the full recipient name or sensitive tenant details. Internal logs may capture exact reason codes within access-controlled boundaries.

Multiple wrong-account attempts must not automatically consume the token or revoke the invitation, because anyone holding the link could cause denial of service to the real recipient. Apply rate limits and safe contextual responses rather than arbitrarily destroying the business object.

Do not trust email open, click-tracking, or bounce callbacks as accept/decline commands. Authenticate callback sources and bind provider message IDs to the exact mail generation.

### Audit Must Reconstruct the Permission-Granting Decision

| Group | Required Data |
| --- | --- |
| Object | Tenant ID, invitation ID, revision, and generation |
| Actor | Creator, approver, resender/revoker, and acceptor |
| Offer | Role/scope snapshot or digest and protected configuration reference |
| Basis | Authorizing grant, approval, policy version, and role version |
| Recipient | Recipient binding ID/key minimized per policy |
| Timestamps | Issued, expiry, accept/revoke decision, and send times |
| Outcome | Before/after state, membership ID, reason code |
| Correlation | Command ID, request ID, outbox/mail ID, and reservation ID |

Never log raw tokens, cookies, authentication headers, or full URLs containing secrets in audit logs. Apply redaction across access logs, tracing, parse errors, email previews, and dead-letter queues—not just one application logger.

Write permission-change audits in the same business transaction. Rejected attempts or rolled-back transactions require an independent, monitored security event channel, because audit rows inside a rolled-back transaction vanish.

When administrators act on someone else's behalf, preserve both the actual actor and the represented principal. Never allow clients to submit `accepted_by`, `approved_by`, or `created_by` and treat them as truth.

APIs for viewing/exporting audits, invitations, and delivery packets must enforce tenant, object, and role authorization. Retention policies should separate investigative metadata from secrets or email bodies; do not retain all raw tokens merely for historical records.

### Operational Observability

Monitor expiration, resend, revocation, identity mismatch, stale token generation, and duplicate-accept rates. Watch for pending invitations lacking valid authority, memberships created without audit/invitation provenance, stuck reservations, and emails from superseded generations.

A high email-delivery rate does not prove the authorization flow is secure. The "accepted" metric must also come from successful membership transactions, not from link-open counts.

## 13. Logic Attack Test Matrix

Use a controllable clock, a fake mail provider, and barriers/latches for concurrency. Every test case checks API responses, invitation state, membership/grants, quota, outbox, and audit—not just HTTP status codes.

| Scenario | Test Setup | Required Assertion |
| --- | --- | --- |
| Over-privileged role grant | Actor allowed only to invite READER submits ADMIN | No invitation capable of granting ADMIN is issued |
| Wrong scope/tenant | Keep valid role but swap project or tenant | Blocked on the exact object; no cross-tenant data leak |
| Mass assignment | Send `state=ACTIVE`, `approved_by`, `accepted_by` | Privileged fields ignored/rejected from request |
| Approval bypass | Call issue/accept directly while still `PENDING_APPROVAL` | No membership and no unintended active token |
| Post-approval edit | Approve READER then edit role/destination | Old approval does not validate new offer |
| Wrong account | Linh's link opened in An's session | No membership granted to An; Linh's email not auto-bound |
| Unverified email | Account has matching email string but unverified | Insufficient for recipient binding |
| Spoofed identity claim | Client sends `email_verified=true` or other issuer | Not accepted as evidence |
| SSO bypass | Use local account when tenant requires SSO | Cannot bypass tenant policy |
| Link forwarding | Link holder signs into a non-matching account | Receives no permissions under the reference model |
| GET/prefetch | Send GET/HEAD or simulate link scanner | Does not consume token or create membership |
| CSRF accept | Send POST via session cookie without valid CSRF proof | No unintended acceptance |
| Tampered accept fields | Change role, scope, tenant, or `user_id` in body | Permissions taken strictly from valid invitation |
| Uncleaned expiration | Leave state `ACTIVE` while clock passes `expires_at` | Accept rejected even before cleanup runs |
| Expiry boundary | Test before, at, and after `expires_at` | Matches published boundary semantics |
| Two concurrent accepts | Two workers with same token and account | One membership effect; quota not deducted twice |
| Accept vs. revoke | Order with barriers around transaction | Outcome matches commit order; no fake permission revocation claim |
| Accept vs. token-rotating resend | Rotate generation concurrently with old token | Old token cannot beat current generation once resend wins |
| Late old email | Deliver old-generation mail after new mail | Old token/state not resurrected |
| Transport retry | Retry outbox with same mail key | No new invitation or business generation created |
| Reuse after ACCEPTED | Click link again after membership suspended | Does not re-enable or re-grant permissions |
| Existing membership | Accept invitation with a different role | No upsert/permission union outside dedicated workflow |
| Two invitations same account | Concurrently accept two different invitation IDs | No duplicate membership or scope escalation |
| Race for last seat | Two users accept when one seat remains | One allocation succeeds per policy; quota never exceeded |
| Mid-transaction failure | Inject failure after creating member, before marking ACCEPTED | Membership, consumption, quota, and audit all roll back |
| Infinite resend | Resend repeatedly near deadline | Cannot exceed `absolute_deadline` or bypass quota |
| Unauthorized retargeting | Use resend endpoint to change recipient email | Requires new workflow and invalidates old basis |
| Revoked grant | Withdraw authority while invitation is `ACTIVE` | Accept follows current policy, not lost authority |
| Wrong-purpose token | Supply reset/verify token to accept | Rejected |
| Token leakage | Use canary secret and inspect logs/traces/exports | No raw token or link containing secret |
| Invitation probing | Call random IDs or invalid tokens | Does not expose sensitive recipient/tenant info |
| Revoke after accept | Revoke an already used invitation | Does not claim membership was deleted; requires separate permission command |

For retries after a lost response where the transaction committed, the system must return the applied result for the exact account or allow safe receipt reading. Never create a new membership or extend invitation validity.

For races, verify membership row count, allocation count, final state, and corresponding audits. A repeated "success" API response may be valid if it points to the original effect; the failure to prevent is duplicating the permission-granting effect.

Email tests should use controlled test addresses and providers. There is no need to send real emails to uninvolved people to test tokens, prefetching, or lifecycles.

## 14. Failure Analysis and Completion Criteria

### Assumed Flaw: An Old Link Grants a New Role

An initial design stores the invitation with email and role, while the link contains only the invitation ID. An administrator changes the role from `READER` to `ADMIN` and resends. When the recipient clicks the old email, the API reads the current role, creates the member, and marks the invitation used.

The flaw is not just a guessable token. The old link points to a mutable offer, failing to bind the recipient, approved content, and granted permissions. Adding a secret to the URL while still allowing silent role edits preserves the business flaw.

Remediation requires simultaneously:

- Binding the permission offer to a revision/digest and matching approval.
- Checking that the inviter has authority to grant those exact permissions.
- On sensitive changes, replacing the invitation or generation and invalidating old grounds.
- Showing the recipient the current offer before confirmation.
- Accepting exactly once, in a transaction with membership and audit.
- Managing membership through its own lifecycle once granted.

### Questions You Must Be Able to Answer

- Who may invite whom, into which tenant/resources, and with which roles?
- Under which model is the invitation bound to an email, identity, or capability?
- At which steps are identity conditions, SSO, step-up auth, and approvals checked?
- Which state and token generation are active; how is expiration blocked even when cron has not run?
- Does resend rotate tokens, extend deadlines, or change permissions, and what are the maximum limits?
- When accept, revoke, and resend run concurrently, how are outcomes serialized?
- If a membership already exists, does an invitation have authority to alter it?
- Do quotas and reservations commit/roll back together with the permission-granting effect?
- Can old emails, late callbacks, retries, or dead-letter queues resurrect an invitation?
- Does the audit trail identify the actor, permission offer, basis, deadline, and resulting membership without leaking secrets?
