# Email link action scope — Limiting Action Authority via Email Links

## 1. A Link Can Carry Business Authority

Links in emails can take users to order details, address verification, password resets, or approving an expense request. These actions carry different risk levels and authorization requirements.

A common flaw is creating a validly signed token and allowing it to be used across multiple endpoints. For example, a token for viewing an expense request is used to approve it; an email verification token is used to change a payout address; or an approval token keeps working after the recipient lost authority over the object.

In the Email Business Rules chapter of the business logic security module, **email link action scope** is the exact boundary an email link is permitted to support: which action, on which resource, for which principal, in which tenant, during what time window, and under what business conditions.

Lesson objectives:

- Distinguish a link locating a resource from evidence authorizing an action.
- Design narrow tokens scoped by purpose, object, principal, and state.
- Enforce current permissions, separation of duties, and invariants when the user clicks the link.
- Consume authority once inside a transaction while handling retries safely.
- Test email forwarding, link scanning, token reuse, and object mutations after issuance.

## 2. Distinguishing Locator Links, Capability Links, and Opener Identity

### 2.1. Three Non-Interchangeable Concepts

| Concept | Role | What It Does Not Prove |
| --- | --- | --- |
| URL with resource ID | Identifies the object to view or act on | That the opener has permission on that object |
| Capability-bearing token | Proves the bearer holds a narrow designed right | That the bearer is the exact individual emailed |
| Authenticated login session | Identifies the principal using the application | That the principal is authorized for every action in the link |

An unguessable URL is not a complete authorization mechanism. A `subject=user-17` claim inside a token also does not authenticate the opener as `user-17` if the endpoint lets anyone holding the token use it.

If a link is a bearer capability, anyone forwarded the email can exercise the authority it carries. This property must be intentionally accepted and bounded, not dismissed merely by adding a signature.

### 2.2. Choosing the Right Model for the Action

| Action | What the Link Should Support | Additional Checks Required |
| --- | --- | --- |
| View an invoice in account | Resource locator after login | Current read permission on exact tenant and invoice |
| Verify a pending email address | Narrow capability for one challenge | Exact pending address, challenge generation, expiry, and state |
| Reset password | Narrow capability for recovery flow | Purpose, account, validity, anti-reuse, and recovery policy |
| Approve an expense request | Navigate to authenticated approval page | Current permission, right approver, reviewed content, and separation of duties |
| Accept organization invitation | Identify a specific invitation | Eligible identity, organization, granted roles, and invitation validity |
| Unsubscribe from low-risk email type | Narrow capability for that subscription if policy permits | Exact tenant, principal, channel, and subscription type; never expand to other actions |

Do not require a user resetting a forgotten password to hold an old login session just because other links require login. Recovery flows need their own authority model. Conversely, never apply low-risk link handling to skip authentication on a financial approval command.

## 3. Invariants for Email-Initiated Actions

1. A token for purpose A cannot be used for purpose B.
2. A token acts only on the bound object and tenant.
3. When individual identity is required, the actor must be properly authenticated; possessing the email does not replace this requirement.
4. Permissions and business conditions remain valid at execution time, not merely when the email was sent.
5. Never approve content different from what the token or confirmation session bound.
6. Opening the page or prefetching the link never triggers sensitive side effects.
7. A single-use right never produces multiple effects under concurrent requests or retries.
8. Expired, revoked, consumed, or old-generation tokens cannot be resurrected.
9. Email delivery failures never mean verification, approval, or action completion.

These invariants must hold across web, mobile apps, legacy endpoints, ops tools, and workers. An alternate path capable of parsing the same token must never become a bypass around purpose checks.

## 4. Designing Token or Action Ticket Scope

An **action ticket** is a server-side record describing a link's narrow authority. The URL token can simply be a random secret used to look up the ticket rather than carrying all data inside the token.

| Attribute | Role |
| --- | --- |
| `ticketId` | Internal identifier linking audits and execution results |
| `tokenDigest` | Lookup value for a high-entropy secret; avoid storing raw tokens unnecessarily |
| `purpose` | Single purpose such as `EXPENSE_APPROVE` or `EMAIL_VERIFY` |
| `audience`, `environment` | Target application and allowed environment |
| `tenantId`, `subjectId` | Bound organization and principal boundaries |
| `resourceType`, `resourceId` | Single object or narrow defined object set |
| `expectedBusinessVersion`, `snapshotDigest` | Business content to which the action applies |
| `issuedAt`, `expiresAt` | Validity window per server time |
| `generation` or `challengeId` | Current lifecycle generation for re-issuance/revocation |
| `status`, `consumedAt`, `resultReference` | State and durable result after use |
| `issuedUnderPolicyRevision` | Evidence of policy at issuance; never freezes current permissions |

Not every flow needs every attribute, but any attribute determining authority or action semantics must be explicitly represented and verified.

Tokens must not be predictable sequences or derived from email and timestamp. A common choice is a strong random secret from a cryptographic random generator, URL-safely encoded, with its digest stored server-side. If using signed tokens, standard signature verification is required alongside solutions for revocation, single-use, and current authority checks.

A signature protects token-content integrity; it does not prove the grant has not been revoked, the resource has not changed, or the principal has not lost their role.

## 5. Running Scenario: Approving an Expense Request

Suppose an employee submits an expense request of 2,000,000 VND for Vendor A. The manager receives an email with a "Review and approve" button.

Designed scope:

```text
Purpose: EXPENSE_APPROVE
Tenant: tenant-1
Subject: manager-17
Resource: expense-91
Content: specific amount, currency, beneficiary, attachments, and business version
Action: record one valid approval decision
Excludes: editing the request, changing the beneficiary, or approving another request
```

The link only brings the manager to a page to review content and confirm. The domain service verifies current permissions on the expense, approval limits, and the rule that creators cannot self-approve.

If the employee edits the amount to 20,000,000 VND after the email is generated, the old token cannot approve the new version. If the manager transfers to another department and loses authority, an unexpired token is still insufficient to proceed.

Approval is a separate business decision. Executing payment afterward must follow its own execution workflow, permissions, transactions, and idempotency; never infer that every approval link directly carries money-transfer authority.

## 6. Binding the Action to the Exact Content

### 6.1. Snapshots Must Cover Business Meaning

For an expense request, a snapshot or business version may need to cover:

- Tenant, request, and creating principal.
- Amount, currency, and related calculations.
- Beneficiary and validated payment destination details.
- Supporting documents or conditions forming the approval basis.
- Other components whose change would alter the decision's meaning.

Never bind the token solely to `expenseId` and then read all latest fields at execution. That allows a request presented as low-risk to mutate into a different transaction before confirmation.

If using a generic `recordVersion`, an unrelated change might invalidate the link. That can be an acceptable conservative choice; if finer granularity is desired, define an explicit business version or snapshot rather than skipping critical fields to reduce confirmation failures.

### 6.2. Never Re-Accept Sensitive Data from Links or Bodies

Dangerous design:

```text
POST /email-actions/approve
token = valid token for expense-91
expenseId = expense-92
amount = 20000000
beneficiary = another-account
```

The server must never treat the token as an `isTrusted` flag and trust the remaining fields. The target and action semantics must come from the ticket and verified domain data. If the body includes target identifiers, they must match strictly, or the client should not be allowed to send them at all.

Similarly, an `EXPENSE_APPROVE` token must not be accepted by reject, delete, or edit endpoints merely because those endpoints share a signature-verification helper. Endpoints must declare their expected purpose as a server-side constant.

## 7. Opening Links, Authenticating, and Confirming Are Separate Steps

```mermaid
sequenceDiagram
    participant M as Email or link scanner
    participant W as Action page
    participant U as Authenticated user
    participant D as Domain service
    participant DB as Database
    M->>W: GET link
    W-->>M: Safe page, no approval and no right consumed
    U->>W: Review exact content, confirm action
    W->>D: Change command with ticket and auth context
    D->>DB: Lock/verify ticket, permissions, version, invariants
    DB-->>D: Check results in transaction
    D->>DB: Write decision, consume ticket, save result and outbox
    D-->>U: Action receipt
```

### 7.1. GET Does Not Perform Sensitive Side Effects

Email apps, anti-phishing tools, or previewers may open URLs ahead of the user. If GET approves immediately or consumes the token, a scanner can trigger unintended decisions or invalidate the recipient's link.

GET may display an authorization-appropriate intermediate page or prompt for sign-in. It must never mark approved, reset passwords, or consume a state-changing capability merely because the URL was visited.

### 7.2. POST Still Requires Intent and Appropriate Protections

Changing GET to POST solves only part of the problem. Sensitive flows still require principal authentication, current permissions, request-forgery protection matching the session design, clear action summary, and intentional confirmation.

If the currently logged-in user differs from the bound principal, never switch identities automatically, never grant them the recipient's permissions, and never consume the ticket as a failed attempt of the rightful principal. You can offer a clear account-switch flow while avoiding leaking resource details to unauthorized users.

Never use an IP address as sole identity proof. Network changes or email scanners can change IPs; supplemental risk signals do not replace required authorization and authentication.

## 8. Checking Current Permissions at Execution Time

Issuing a ticket when the recipient held permissions does not guarantee those permissions persist until the ticket expires.

Mutable conditions that must be verified:

- User and tenant membership remain active.
- Current roles, limits, and object scope.
- Recipient is not the creator if separation of duties applies.
- Request remains in an approvable state.
- Content still matches the presented snapshot and version.
- Current policy requires additional approvers or step-up auth.
- Ticket is unrevoked, unexpired, and belongs to the current generation.

If policy changes, the old revision in the ticket only explains the issuance context. Never select the old policy from the token to bypass newer rules. When continuing safely is not possible, require re-evaluation or re-issuance per workflow.

Concurrent permission revocation and action execution require a consistency mechanism. Locks, conditional revision checks, or an authoritative decision service can be used. Never claim immediate revocation if endpoints keep honoring stale permission caches.

## 9. Single-Use Consumption and Transactional Idempotency

### 9.1. Never Separate Check and Consumption into Two Independent Steps

Dangerous design:

```text
if ticket unused:
    approve request
    mark ticket used
```

Two concurrent requests can both observe the ticket as unused. A crash after approval but before marking used also leaves the ticket looking unconsumed.

Coordinate inside a single transaction or consistent protocol:

```text
Lock/verify ticket and resource
  → verify scope, current permissions, and invariants
  → record business decision
  → consume ticket
  → save result reference
  → write outbox if applicable
  → commit
```

Uniqueness constraints on the decision or business operation must match the real domain model. A single-use ticket does not replace object-level invariants, because multiple distinct tickets can point to the same request.

### 9.2. Retries Are Not New Approvals

If a response is lost after commit, the user may click again. The system must recognize the existing result and not re-execute the effect.

A valid policy for authenticated flows is letting the actor read the prior receipt while still holding read permission, based on the consumed ticket and stored result. A consumed token neither re-grants action authority nor creates read authority by itself; read permission is checked against current identity. The system may also provide a separate post-login lookup endpoint.

Never require a completed retry to re-satisfy the "awaiting approval" source state, since the first execution changed that state. However, every fresh execution must still pass all current conditions.

## 10. Illustrative Java Flow for Email Approval

This is Java-style pseudocode. Repositories, locks, and transactions are conceptual interfaces, not a complete application.

```java
ApprovalReceipt approveFromEmail(VerifiedActor actor, String rawToken) {
    TokenDigest digest = tokenCodec.digestAfterShapeValidation(rawToken);
    TicketReference reference = tickets.findReferenceByDigest(digest);

    return transaction.required(() -> {
        // Keep lock ordering consistent with related edit/revoke flows.
        Expense expense = expenses.lockWithinTenant(
                reference.resourceId(), reference.tenantId());
        ActionTicket ticket = tickets.lockByDigest(digest);

        ticket.requireExactScope(
                Purpose.EXPENSE_APPROVE,
                ApplicationAudience.APPROVAL_UI,
                currentEnvironment(),
                expense.tenantId(), expense.id());
        ticket.requireSubject(actor.subjectId());
        authorization.requireCurrentResourceAccess(actor, expense);

        if (ticket.isConsumed()) {
            ApprovalReceipt previous = receipts.load(ticket.resultReference());
            authorization.requireCanReadReceipt(actor, previous);
            return previous;
        }

        ticket.requireActiveAt(serverClock.instant());
        challenges.requireCurrentGeneration(ticket);
        authorization.requireMayApproveNow(actor, expense);
        approvalPolicy.requireSeparationOfDuties(actor, expense);
        expense.requireAwaitingApproval();
        expense.requireMatchingBusinessSnapshot(
                ticket.expectedBusinessVersion(), ticket.snapshotDigest());

        ApprovalDecision decision = expense.approve(actor.subjectId());
        ApprovalReceipt receipt = receipts.store(decision);
        ticket.consumeWithResult(receipt.reference());
        outbox.appendExpenseApproved(decision.id());
        return receipt;
    });
}
```

Key points to preserve in implementation:

- If no ticket is found or scope is wrong, return an appropriate error without leaking out-of-scope resources.
- The lookup reference grants no permissions. The ticket and resource relationship must be re-verified inside the consistent processing block.
- Related memberships, grants, generations, and policies must be protected against concurrent changes as required by the business, not just locking the ticket row alone.
- Distinguish checking permission for a new action from reading a completed result. The retry branch must never create another decision.
- Ticket consumption, decision, receipt, and outbox commit or roll back together when in the same database.
- Workers executing subsequent steps still perform their own checks; email approval does not automatically turn into unlimited payment authority.

Never call payment services or send emails synchronously while holding these locks. Persist the durable intent and execute external side effects via a dedicated protocol with idempotency, unknown-outcome handling, and reconciliation if needed.

## 11. Token Lifecycle, Re-Issuance, and Address Changes

### 11.1. Expiration and Revocation

Lifetimes must match risk and workflow rather than applying one TTL to every purpose. Use authoritative server time; client timestamps never determine token validity.

Events that can invalidate a token include:

- The resource is cancelled, modified, or already handled via another channel.
- The recipient loses permissions or leaves the organization.
- The challenge is superseded, already used, or revoked.
- A pending verification address is replaced with another address.
- Related credentials or recovery factors are detected as compromised per policy.

Do not rely solely on `expiresAt` when the business requires early revocation. Even with signed self-contained tokens, a state mechanism or version check is required to enforce revocation.

### 11.2. Re-Issuance Must Have Explicit Generations

If issuing a new link and policy requires invalidating the old one, increment generation in a mechanism synchronized with creating the new ticket. Two concurrent resend requests must not leave both links looking like the current generation when only one active link is allowed.

Generation should be appropriately scoped by principal, purpose, and resource/challenge. Resending an email verification link must not accidentally re-authorize an approval link or revive an old password-reset token.

The email worker must verify the ticket remains eligible before sending. Delivery retries must never create a new ticket, extend validity, or resurrect a used challenge.

### 11.3. Verifying the Exact Pending Address

Suppose a user requests changing email to address A and then requests changing to B. A link generated for A must not verify B merely because the endpoint reads the latest `pendingEmail` field.

Tokens must bind to the corresponding challenge, pending address, or revision. On redemption, match against the exact issued content. Proving access to A creates no proof of access to B.

Similarly, an email verified once does not permanently prove identity or organizational authority. Membership policies and object permissions remain independent of past mailbox-ownership proof.

## 12. Protecting Secrets in URLs and Redirect Targets

Tokens in links can leak via logs, browser history, forwarded emails, analytics tools, or redirect targets. Minimize blast radius through both narrow authority design and link-handling controls.

Practical measures:

- Build URLs from server-managed origins and routes; never take arbitrary hosts from requests to build recovery emails.
- Avoid placing amounts, payment destinations, or full personal data in query strings unnecessarily.
- Redact tokens from access logs, telemetry, errors, and support records.
- Restrict third-party content on capability-handling pages and control data passed via referrer.
- When exchanging a URL token for a short-lived server-side processing context, explicitly design the new context's permissions, lifetime, and reusability.
- Allow return targets only within managed routes/origins; never forward tokens to an arbitrary `returnTo`.
- Never display raw tokens in operational previews or responses to unauthorized viewers.

Illustrative URL example:

```text
https://app.example.invalid/email-actions/expense-approval?t=<opaque-secret>
```

The server must know inherently that this is the endpoint for `EXPENSE_APPROVE`; never let a query string switch it to `purpose=PASSWORD_RESET` or select a broader handler.

URL controls do not turn a bearer link into personal identity proof. When an action requires the right manager, still authenticate and verify the exact subject and current permissions.

## 13. Common Logic-Abuse Patterns

| Abuse Vector | Design Flaw | Control to Maintain |
| --- | --- | --- |
| Using detail-view token to approve | Checking only a generic signature | Exact purpose and action at endpoint/domain |
| Swapping object ID or tenant | Token merely marks request trusted | Scope binding resource and tenant relationship |
| Forwarding email to someone else | Bearer token treated as personal identity | Subject authentication for actions needing the right person |
| Changing amount/beneficiary before click | Ticket unbound to snapshot | Business version and checking presented content |
| Clicking link after losing role | Permissions checked only at send time | Check current grant, membership, and policy |
| Two requests using the same token | Non-atomic check-then-act | Transactions, locks/conditional updates, durable outcome |
| Using two tickets for the same request | Preventing reuse only per token | State and decision invariants on the object |
| Email scanner opens URL | GET triggers changes or consumes rights | Safe landing page and dedicated confirmation flow |
| Using old link after resend | Missing generation/revocation | Check current challenge generation |
| Verifying B with A's link | Endpoint reads latest field without matching | Bind address/revision in challenge |
| Using unsubscribe link to edit account | Multi-purpose token | Narrow capability scoped by subscription, channel, and target |
| Generating recovery URL pointing to another host | Trusting caller-controlled host or redirect | Trusted origin and redirect-target restrictions |

Issuance and token-attempt rate limits reduce abuse but do not replace scope checks. A valid yet overly broad token can cause harm on its very first use.

## 14. Testing Action Scope and Contention

Create test data with two tenants, two managers, a request creator, and multiple resource states. Include valid, expired, revoked, consumed, stale-generation, and wrong-purpose tokens.

| Scenario | Outcome to Observe |
| --- | --- |
| Right person, right object, valid permissions, matching snapshot | One valid decision; ticket consumed with result |
| Email verification token calls approval endpoint | Rejected; no business state change |
| Swapping object/tenant in URL or body | Out-of-scope resource is not processed |
| Different user logs in and opens forwarded link | Does not exercise recipient's authority; does not unintentionally invalidate ticket |
| Creator opens their own approval link | Separation-of-duties rule holds |
| Amount, beneficiary, or critical content changed | Token cannot approve the new content |
| Role or limit revoked before commit | Outcome obeys defined permission-effectivity mechanism |
| GET from scanner or preview | Does not approve, reset, or consume action rights |
| POST lacking required intent/auth/session protection | Effect is not executed |
| Two concurrent requests using one ticket | One effect and one business outcome |
| Two distinct tickets targeting one request | Does not violate state invariants or allowed decision count |
| Response lost after commit then retry | Not re-executed; receipt readable only with current permission |
| Old-generation link used after re-issuance | No new action executed |
| Verification link for A used after pending address changed to B | Does not verify B |
| Email reported delivered while user hasn't verified | Does not mark account verified |
| Production token used in another environment/service | Rejected by audience and environment |
| `returnTo` pointing externally or carrying token | Does not leak secret to unauthorized destination |
| Delivery retry after ticket consumed/expired | Does not resurrect token or extend lifetime |

Concurrency tests must create real contention on the ticket, resource, or generation. Mocking a function to return `isValid=true` does not prove atomic consumption or protection against double approval.

After each test, inspect domain decisions, ticket state, generation, receipt, and outbox. Also verify no out-of-scope payment commands or resource mutations were emitted. A rejection HTTP code is insufficient if an effect already committed before returning the error.

## 15. Auditing and Operations Without Spreading Tokens

Audit logs should link:

- Ticket ID, purpose, audience, tenant, and resource.
- Bound principal and authenticated acting principal, where applicable.
- Generation, expiration, and relevant policy revision.
- Business version/snapshot of the confirmed content.
- Allow or deny decision with a stable reason code.
- Consumption timestamp, outcome, and correlation ID across domain/outbox.

Never log raw tokens, new passwords, or recovery secrets. User-facing errors should not allow enumerating out-of-scope resources. Attempt limits, wrong-purpose indicators, and cross-tenant attempts should be monitored in a secure context.

Operational permissions to revoke or re-issue tickets must be separated from authority to perform the ticket's action. Support staff must never approve on a user's behalf merely because they can resend emails.

If a link is suspected leaked, revoke the appropriate scope, inspect any effects that occurred, and re-issue per workflow. Revocation does not erase an already committed decision; that decision must be assessed and handled by separate authorized business processes.

## 16. Pre-Deployment Checklist

- [ ] Every link has a clear purpose, object, tenant, and identity model.
- [ ] Endpoints verify expected action, audience, and environment against server-side constants.
- [ ] Sensitive actions never rely solely on the opener holding a token.
- [ ] Current permissions, limits, separation of duties, and domain state are checked at execution time.
- [ ] Tokens bind critical content and never approve a different version.
- [ ] GET/preview never executes or consumes sensitive state-changing rights.
- [ ] Confirmation flows verify intent and include protections matching the auth mechanism.
- [ ] Ticket consumption and business decisions are consistent; retries create no new effects.
- [ ] Multiple tickets targeting one object still obey object invariants.
- [ ] Expiry, revocation, generation, and re-issuance have durable enforcement mechanisms.
- [ ] Origins, redirects, logs, and intermediate pages never leak secrets.
- [ ] Tests cover link forwarding, content edits, revoked permissions, and concurrent requests.

A secure email link must carry just the authority needed for one specific purpose while preserving every check the business requires at execution time. The token binds intent; identity, current permissions, the state machine, and transactions decide whether the action is permitted and recorded exactly once in the system.
