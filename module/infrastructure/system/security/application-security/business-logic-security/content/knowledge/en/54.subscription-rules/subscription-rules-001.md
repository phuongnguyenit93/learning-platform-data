# Subscription ownership: protecting subscription ownership

## 1. Who owns the subscription, who pays, and who is allowed to use it?

In the **Subscription Rules** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module, this lesson focuses on subscription ownership from a business logic security perspective. The system must prevent taking over another account's subscription, self-assigning billing authority, performing invalid ownership transfers, or continuing to use revoked access.

A paid subscription typically involves multiple principals:

- **Business owner**: the individual or organization account that the subscription serves.
- **Administrator**: the person permitted to change plans, seat counts, renewal settings, or billing configuration.
- **Payer**: the individual or organization providing the payment method, which may differ from the owner.
- **Consumer (end user)**: a member receiving feature access from the subscription.
- **Transaction initiator**: the person who initiates a purchase or renewal session at a given point in time.

These roles may overlap, but they must not be assumed to be identical by default. Knowing a subscription ID, receiving invoice emails, or paying on someone else's behalf does not grant permission to transfer ownership, cancel the service, or read the organization's data.

For example, Company A purchases 20 seats. Employee Lan initiates checkout using a company account, while the finance department completes payment. The subscription must belong to Company A; Lan leaving the company must not automatically transfer the subscription into Lan's personal property or leave it ownerless.

The goal of this lesson is to design invariants, object-level authorization, state machines, transactions, idempotency, and tests to protect this ownership relationship. The billing rules, grace periods, and transfer rules below are illustrative choices for a sample product, not universal rules for every subscription service.

## 2. Data model: ownership is a controlled relationship

One modeling approach is to use **Account** as the principal that holds the subscription. An Account can represent an individual or an organization. In a multi-tenant system, an account usually resides within a tenant or serves as the tenant boundary itself; the design must clearly define that relationship.

The example in this lesson treats each account as a business tenant:

```text
User ── Membership(role, status) ── Account
                                      │
                                      ├── Subscription
                                      │      ├── BillingCommand
                                      │      ├── Entitlement
                                      │      └── OwnershipHistory
                                      │
                                      └── BillingProfile
```

| Data element | Security meaning |
| --- | --- |
| `Account.id` | Stable owning principal, independent of email or creator |
| `Membership` | Current relationship between a user and an account, including role and status |
| `Subscription.owner_account_id` | The single account currently owning the subscription |
| `Subscription.created_by` | Initiator; only a historical trace, does not automatically grant permanent permissions |
| `Subscription.ownership_version` | Version of the ownership relationship, incremented upon ownership transfer |
| `Subscription.version` | Concurrency control version for aggregate mutations |
| `BillingProfile` | Billing context and payment provider customer reference |
| `ProviderMapping` | Maps an external ID to an internal subscription, along with environment and provider account |
| `Entitlement` | Service access rights derived from the subscription, owner, and policy |
| `OwnershipTransfer` | Ownership transfer request containing requester, recipient, expiration, and status |

`created_by`, the invoice email address, and `provider_customer_id` must not be used in place of `owner_account_id`. They serve different purposes and can change independently.

For individual subscriptions, a personal account can still be used as the owning principal. This avoids having to change the entire semantics of ownership fields when organizations or multi-user support are added later.

### 2.1. Data relationships must also preserve scope

A seat allocation table needs to prove that the user granted a seat belongs to the subscription's account. If membership is identified by `(account_id, user_id)`, a composite foreign key can be used to keep this relationship scoped within the account.

Foreign keys cannot automatically verify whether a membership is still active or what its current role is. Those conditions still need to be checked in the seat-assignment command and at access-enforcement time if policy requires it.

Do not place a unique constraint solely on `owner_account_id` if the product allows an account to have multiple subscriptions. If the rule is one active subscription per account and per product, constrain the exact combination along with the set of statuses considered active. Provider statuses and internal statuses must be mapped explicitly before designing constraints.

## 3. Invariants to protect

| Code | Business invariant | Risk if violated |
| --- | --- | --- |
| O1 | Each subscription has exactly one owning account at any point in time | Two parties exercise concurrent control, or the subscription becomes ownerless |
| O2 | Every administrative command must verify authorization on the account owning the subscription | IDOR/BOLA, modifying or canceling another party's subscription |
| O3 | Ownership fields only change through an authorized ownership transfer workflow | Mass assignment or self-claiming a subscription |
| O4 | Usage rights are granted only to the proper scope and valid recipients | Using another tenant's paid plan |
| O5 | Membership changes do not alter the subscription's owning account | A departing member takes rights away, or the service is lost |
| O6 | Mapping from a payment transaction to an internal principal must be created and verified server-side | Hijacking another party's transaction to receive service |
| O7 | Ownership transfer never allows two accounts to simultaneously hold rights from the same exclusive entitlement | Service duplication or data leakage |
| O8 | Replayed commands and duplicate events do not create extra subscriptions, transfers, or duplicate grants | Repeated side effects on timeout or retry |
| O9 | Every critical state change has appropriate status, versioning, and audit records | Inability to determine who changed permissions |

The baseline condition for an administrative command can be written as:

```text
canManage(actor, subscription, action) =
    actor is authenticated
    AND membership(actor, subscription.owner_account_id) is active
    AND membership role permits action
    AND subscription state permits action
    AND no business block applies to action
```

An internal support path or service account requires a separate policy with explicit scope and evidence. Do not replace the expression above with `isAdmin || isOwner` if `isAdmin` is only a broad role that has not been scoped to intervene in customer accounts.

## 4. Distinguishing administrative permissions from usage rights

### 4.1. Illustrative permission matrix

| Action | Account owner | Billing admin | Member | Billing viewer |
| --- | --- | --- | --- | --- |
| Use features per assigned seat | Per entitlement | Per entitlement | Per entitlement | Per entitlement |
| View plan info within allowed scope | Yes | Yes | Limited | Yes |
| View invoices | Yes | Yes | No | Yes |
| Change plan or seat count | Yes | Yes | No | No |
| Request renewal cancellation | Yes | Yes | No | No |
| Propose transferring subscription to another account | Yes | No | No | No |
| Transfer account owner role to another user in the same account | Per account governance workflow | No | No | No |

This is an example policy. Another product may split permissions differently, but the backend must be able to express each action individually. Permission to view invoices does not imply permission to change plans; billing administration permission does not automatically imply permission to read all business data.

`Account owner` in the table is a member's role, whereas `owner_account_id` is the subscription's ownership relationship. When the account owner role is handed over from Lan to Minh within the same company, `owner_account_id` does not change.

### 4.2. Object-level checks on every access path

Both read and write paths must enforce scope checks:

```http
GET  /accounts/{accountId}/subscriptions/{subscriptionId}
POST /accounts/{accountId}/subscriptions/{subscriptionId}/cancel-renewal
POST /accounts/{accountId}/subscriptions/{subscriptionId}/change-plan
GET  /accounts/{accountId}/invoices/{invoiceId}/download
```

`accountId` in the URL is only request input. The server must verify that the caller is an authorized member of that account, and that the subscription or invoice actually belongs within the authorized scope.

Do not protect only the detail endpoint while leaking the same data through search, exports, GraphQL nodes, file download URLs, or a billing portal. The endpoint creating a billing portal session must also resolve the customer for the exact account from internal mappings rather than accepting an arbitrary `provider_customer_id` from the client.

Unpredictable UUIDs reduce enumeration risk, but they do not replace object-level authorization. An ID can appear in browser history, logs, support links, or shared invitations.

## 5. Binding the right owner at subscription creation

### 5.1. Secure checkout flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Internal API
    participant D as Database
    participant P as Payment Provider
    U->>A: Select account and plan
    A->>D: Verify membership, purchase authority, and product rules
    A->>D: Create PurchaseIntent bound to account, plan, price version
    A->>P: Create checkout using server-determined data
    P-->>A: Checkout session identifier
    A->>D: Save checkout mapping to PurchaseIntent
    A-->>U: Checkout URL
    P->>A: Payment event
    A->>D: Verify, deduplicate, reconcile mapping, and grant entitlements
```

The purchasing account can be selected by the user, but permission to purchase on behalf of that account must be verified. The server selects the plan, price, and customer from controlled data; it must never trust client-supplied fields such as `ownerId`, `isPaid`, `planPrice`, or `entitlementLevel`.

A `PurchaseIntent` should bind at least:

- The receiving account and the initiating actor.
- Product, plan, seat count, currency, and price version per the selected rules.
- External checkout identifier and internal processing state.
- Expiration or completion conditions if policy requires them.
- A deduplication key within the appropriate business scope.

If the external checkout creation call times out, look up or retry using a stable command identifier supported by the provider. Do not repeatedly create unrelated checkout sessions and hope only one gets paid.

### 5.2. Never claim a subscription via the return page

A `success?session_id=...` page is a navigation signal, not proof of ownership or payment. A user can open the URL manually or paste someone else's transaction ID.

The backend must never execute logic like:

```text
Read session_id from URL
→ find it is paid
→ set subscription.owner = currently logged-in user
```

The checkout session must be reconciled against the `PurchaseIntent` already bound to the account beforehand. Being logged in as a different user when opening the success page must not alter the already established owner.

The payer's email is also not a key for claiming a subscription. Emails can be edited, shared, differ from the login email, or belong to a department paying on behalf of the organization.

If the initiator's membership is revoked while payment is in progress, a clear completion rule is needed. The transaction must not automatically shift to that person's personal account. Depending on policy, it may either complete for the recorded account or enter a pending state; the departing user's administrative permissions must still be revoked.

## 6. Enforcing administrative commands on the backend

### 6.1. Avoid updating entities directly from payloads

The following code illustrates a design flaw:

```java
// Unsafe: having an entity does not mean having permission over it.
var subscription = repository.findById(request.subscriptionId());
mapper.copyAllFields(request, subscription);
repository.save(subscription);
```

If the payload contains `ownerAccountId`, `providerCustomerId`, `status`, or `paidThrough`, bulk mapping can allow callers to claim ownership or activate service themselves.

Use a command-specific DTO instead. For example, a cancel-renewal command only needs the target ID, expected version, and idempotency key; it does not need the client to set the final billing status.

### 6.2. Java pseudocode for a cancel-renewal command

The snippet below is **pseudocode**, illustrating validation order and transaction boundaries. The functions describe an application contract, not a ready-made library API:

```java
CancelReceipt requestCancelRenewal(Actor actor, CancelCommand command) {
    return transactions.required(() -> {
        var route = subscriptions.readRoute(command.subscriptionId());

        // All membership modification and ownership transfer paths must coordinate on the same lock.
        accounts.lockAuthorizationScope(route.ownerAccountId());
        var sub = subscriptions.lock(command.subscriptionId());
        sub.requireSameOwnerAs(route);

        var membership = memberships.requireActive(
            actor.userId(), sub.ownerAccountId());
        authorization.require(membership, CANCEL_RENEWAL);

        var key = idempotency.claimOrLock(
            sub.ownerAccountId(), actor.userId(), "CANCEL_RENEWAL",
            command.idempotencyKey());
        key.requireSameFingerprint(fingerprint(command));

        if (key.isCompleted()) {
            // Current authorization has already been verified before returning the receipt.
            return key.savedReceipt();
        }

        sub.requireVersion(command.expectedVersion());
        sub.requireNoPendingOwnershipTransfer();
        sub.requireCancellationAllowed();

        var billingCommand = billingCommands.createUniqueCancelRenewal(
            sub.id(), sub.ownershipVersion(), command.idempotencyKey());
        sub.markCancelRenewalRequested();
        sub.incrementVersion();
        audit.appendCancelRequested(actor, sub, billingCommand);
        outbox.appendBillingCommand(billingCommand);

        return key.complete(CancelReceipt.pending(billingCommand.id()));
    });
}
```

Accompanying conditions:

- `readRoute` is not an authorization check. Data is only returned to the caller after scope verification; error responses should not disclose out-of-scope objects.
- Locking the account in the example is a synchronization protocol for current permissions. Membership modification paths must also acquire the corresponding lock; otherwise, this lock does not guard against races with permission revocation.
- Ownership transfer needs to lock both accounts in a fixed order before locking the subscription. If the route changed after the initial read, the command aborts or restarts from the beginning; never proceed under the old owner's authority.
- `claimOrLock` must rely on a unique constraint and concurrent-request handling, not merely checking existence and then inserting.
- The transaction only records the cancellation intent, audit, and outbox. Whether the provider has actually canceled renewal is a state that must be confirmed separately.

Do not hold a transaction open while waiting on a long network call. A worker dispatches the command after commit, using a stable identifier for retries and result reconciliation. When applying the response, verify whether the command, state, and ownership generation are still valid.

Because internal data and the payment system do not share a single local transaction, the API must clearly distinguish `REQUESTED`, `CONFIRMED`, and `FAILED` instead of returning final success as soon as the intent is created.

## 7. Subscription lifecycle differs from ownership lifecycle

A minimal billing state machine might look like:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> ACTIVE: Valid transaction completed
    PENDING_PAYMENT --> EXPIRED: Wait timeout expired
    ACTIVE --> PAST_DUE: Due without payment per policy
    PAST_DUE --> ACTIVE: Valid payment recovered
    ACTIVE --> CANCELLED: Effective cancellation time reached
    PAST_DUE --> CANCELLED: Terminated per policy
```

This is an illustrative model. A payment provider may have different statuses; the backend needs an explicit mapping and must never let clients choose statuses arbitrarily.

The ownership relationship persists when a subscription is `PAST_DUE`, `CANCELLED`, or `EXPIRED` to support historical visibility and business handling. A cancelled status does not mean the subscription becomes an unowned object free for anyone to claim.

Similarly, canceling renewal at period end differs from immediate service termination. The system should represent cancellation intent and effective time separately, avoiding accidentally cutting off the entire organization's access the moment a renewal-stop request is submitted.

### 7.1. User deletion and leaving an organization

When a person leaves an account:

- Membership is deactivated, so that person's administrative and usage permissions must terminate according to the revocation policy.
- The subscription remains owned by the original account; it does not follow `created_by`.
- That person's seat is revoked or reallocated via a controlled command.
- Active tokens, caches, and sessions must be accounted for in the permission revocation mechanism.

If the product requires at least one active account administrator at all times, prevent deleting or demoting the last administrator without a valid handover. Two concurrent commands demoting two administrators could leave an account without an administrator if count checks are only done before the transaction.

Account deletion is a separate workflow that may involve pending payments, unsettled usage, and retention policies. Never cascade-delete an entire organization's subscription simply because the creator's user record was deleted.

## 8. Ownership transfer is a dedicated business workflow

### 8.1. Distinguish two kinds of handover

**Administrative handover within the same account** changes the person holding an administrative role; the subscription, data, and owning account remain unchanged.

**Transferring a subscription to another account** changes the entity receiving the service and may involve billing obligations. This is a different operation from editing a membership. A product might not support it; when unsupported, the backend must reject it rather than letting a generic update endpoint perform it.

If supported, clearly establish:

- Which subscriptions and products are eligible for transfer.
- Who may initiate the proposal and who on the receiving side may accept it.
- The cutover timing, billing preconditions, and provider capabilities.
- Which data moves with the service and which data remains with the source account.
- How in-flight billing commands, plan changes, or open disputes are handled.

### 8.2. State machine for an ownership transfer request

```text
REQUESTED → ACCEPTED → COMPLETED
    │           │
    ├→ REVOKED  ├→ EXPIRED
    └→ EXPIRED  └→ FAILED or controlled recovery flow
```

A transfer record should bind:

```text
transfer_id
subscription_id
source_account_id, target_account_id
expected_ownership_version
requested_by, accepted_by
status, expires_at
precondition_snapshot or related evidence identifier
```

The invitation email is only a communication channel. Upon acceptance, authenticate the recipient and verify their authorization on the **exact target account**. Never infer the target account from an email address or let anyone holding the link pick an arbitrary account to receive the subscription.

If invitation tokens are used, tokens must be unpredictable, time-bound, and consumed strictly per the workflow. A token does not replace checking the recipient's current authorization. For workflows requiring two independent parties, a user holding roles in both accounts must be handled according to a defined separation-of-duties policy.

### 8.3. Conditions at completion time

Before committing the ownership change, re-verify:

1. The subscription still belongs to the source account and `ownership_version` still matches the transfer request.
2. The request has not expired, been revoked, or already completed.
3. Consent evidence from both parties remains valid per policy. In this example, the requester's and acceptor's permissions are also re-verified at completion.
4. There are no unresolved billing commands or service changes that could spill over onto the new owner.
5. Mandatory commercial and technical preconditions for transfer have been met.

To simplify, a product can block plan changes, cancellations, and other transfers while a transfer is pending. Current usage rights remain with the source account until the designated cutover point.

Inside the internal cutover transaction, lock the source and target accounts in deterministic ID order, then lock the subscription and the transfer request. Atomically update `owner_account_id`, increment `ownership_version`, terminate or recreate necessary entitlement allocations, and write history and outbox records.

Two transfer requests targeting the same subscription for two different accounts must contend on the same aggregate; only one request can complete for the expected ownership version. The remaining request must never automatically chain-transfer from the new owner to the second target.

### 8.4. Do not pull along all source account data

Transferring a subscription does not automatically grant access to the source account's documents, users, invoices, or activity logs. Data with its own owning entity requires separate migration workflows and access controls.

For example, invoices already issued to Company A still maintain a historical relationship with A; updating the current `owner_account_id` must not let Company B view all past invoices. The accountable account at issuance time can be stored on the billing document rather than inferring access retroactively from the subscription's current owner.

If the payment provider does not support moving billing objects between corresponding customers or accounts, a single internal database update will not solve the problem. Supported flows are required, such as closing the old subscription and creating a new one, or orchestrating the transition according to actual provider capabilities. Never declare completion before mandatory external preconditions are confirmed.

## 9. Usage rights must follow the current owner

Entitlement is the result of multiple conditions, not just a `subscription.active` flag:

```text
canUseFeature(user, account, feature, now) =
    membership(user, account) is active
    AND user is assigned a seat if required by the product
    AND a valid entitlement exists for account and feature
    AND entitlement matches status, plan, and valid time window
    AND entitlement belongs to the valid current ownership generation
```

One product may allow usage during a `PAST_DUE` grace period; another may partially restrict features. Rules must be enforced consistently rather than assuming all `PAST_DUE` states lose access or retain unlimited access.

### 9.1. Caches and tokens can retain stale permissions

If cached by `userId` without the relevant account and version, the same person belonging to two organizations might use Company A's paid entitlement while accessing Company B's data.

Caches should be scoped tightly enough, such as by account, user (when access depends on the user), feature, and appropriate entitlement version. `ownership_version` is useful when entitlements derive from a transferable subscription. When multiple subscriptions contribute to the same account, a version or invalidation mechanism for the account's entitlement set is needed.

An unexpired JWT does not prove a membership has not been revoked. Depending on requirements, check the current permission version, perform online lookups for sensitive operations, or use short permission lifetimes with a clearly accepted revocation delay.

If you must guarantee zero overlap where both parties can simultaneously use an exclusive right after an ownership transfer, merely publishing cache-eviction events is insufficient due to event propagation latency. Enforcement points must check the current generation or use a revocation mechanism with equivalent guarantees. When the authority source is unreachable, do not fail open on operations requiring those guarantees.

### 9.2. In-flight usage rights also need rules

Background jobs, long file downloads, or long-running sessions may start before rights are revoked. You must define which operations re-check permissions at execution time, when writing results, or when delivering results to the user.

For example, an export job started by a member recently removed from an account should not automatically email a link to account data to that person's personal email after their membership has expired. Permission to create a job and permission to receive its output are two distinct checkpoints to consider.

## 10. A trusted webhook sender is not enough to change ownership

Signature verification or an equivalent authentication mechanism verifies that an event originated from an accepted source. It does not prove that the external subscription belongs to the requesting user or to an account recorded in an arbitrary metadata field.

When receiving an event:

1. Authenticate the sender over the exact request payload per the provider's protocol.
2. Verify the environment and provider account; never mix test data with production data.
3. Deduplicate by event identifier within the appropriate provider scope.
4. Look up the internal mapping created via a trusted flow.
5. Reconcile object type, customer, product, and required conditions against the internal purchase intent.
6. Apply valid state transitions while handling late or out-of-order events.

Backend-written metadata can be useful reconciliation data if all paths capable of modifying it are controlled. Never use client-sourced metadata as the sole source for granting permissions. Events without a matching mapping should be held for investigation or reconciliation rather than automatically attached to an account with a similar email.

The external mapping key needs sufficient scope, such as:

```text
(provider, provider_account, environment, external_subscription_id)
    → internal_subscription_id
```

Do not assume every external ID is unique across test environments, production environments, and connected accounts.

### 10.1. Stale events after ownership transfer

A billing event arriving after an ownership transfer must not overwrite `owner_account_id` from old metadata. Current ownership must be managed by the defined internal workflow.

For payment state, determine which contract or billing generation the event belongs to. If the transfer created a new external subscription, events from the old subscription only update relevant historical records and must not activate entitlements for the new subscription.

If the same external object is reused across an ownership transfer, event routing must rely on authoritative mappings and transition state. Financial cutoffs and ownership cutover times must be modeled explicitly rather than inferred from HTTP arrival order.

Deduplicating by `eventId` only eliminates repeats of the exact same event. It does not stop an older event with a different ID from rolling back state. You may need object versioning, re-querying authoritative state, or state machine rules aligned with the actual protocol; never treat received timestamps as a global ordering guarantee.

## 11. Concurrency and idempotency must also protect ownership

### 11.1. Races to consider

| Two competing operations | Outcome to protect |
| --- | --- |
| Membership revocation and plan change | Do not accept commands after the revocation point per serialization rules |
| Ownership transfer and renewal cancellation | Prevent old owner's commands from taking unauthorized effect after transfer |
| Two ownership transfer requests | One ownership generation has only one valid transfer outcome |
| Two invitations assigning the last seat | Never assign beyond the allowed seat limit |
| Two administrators leaving the account simultaneously | Never lose the last administrator if the invariant requires one |
| Checkout completing twice via retry or webhook | Never create two grants or two subscriptions violating rules |

Locking the subscription row is not sufficient for every row in every table. Seat quotas require a protected counter or allocation set; memberships need an appropriate synchronization protocol; per-account-per-product uniqueness needs constraints on the exact scope.

### 11.2. Anti-duplication constraints

Examples of constraints that can be used:

```text
ProviderMapping:
    UNIQUE(provider, provider_account, environment, external_subscription_id)

WebhookInbox:
    UNIQUE(provider, provider_account, environment, event_id)

SeatAssignment:
    UNIQUE(subscription_id, user_id)

IdempotencyRecord:
    UNIQUE(account_id, actor_id, operation, idempotency_key)
```

These constraints assume subscription IDs are globally unique. If IDs are only unique within an account, include the account in the keys and relevant foreign keys. Additional protection is needed for total seat counts; per-user uniqueness alone does not stop multiple distinct users from exceeding the seat limit.

### 11.3. Distinguishing retries from new commands

The idempotency fingerprint must include the subscription, action, business parameters, and expected version if part of the command. Reusing the same key while changing the target account or plan must be rejected.

Resending the same key after commit may return the stored receipt, but current access permissions must still be verified. Someone who has left the account must not use an old key to read billing data. Denying the receipt return must not allow re-executing the side effect.

Idempotency key retention expiration must not allow an old ownership transfer command to run again. Ownership version, request status, and data constraints must continue to block a second transfer.

A transactional outbox ensures commands or events are not lost after commit, but consumers must still handle duplicates. Commands dispatched to providers also need stable retry keys or result lookup mechanisms to avoid triggering billing effects multiple times.

## 12. Common business logic attack scenarios

| Abuse attempt | Exploited design flaw | Required control |
| --- | --- | --- |
| Changing `subscriptionId` to another account's ID | Authenticating login only without object checks | Scoped query and current authorization check |
| Sending `ownerAccountId` in a plan-change request | Mass assignment | Command-specific DTO, forbidding ownership mutation through this path |
| Pasting another person's checkout session into the success page | Assigning owner based on logged-in session at callback | Immutable PurchaseIntent mapping to the receiving account |
| Using an invoice email to claim a subscription | Equating billing email with owning identity | Stable internal IDs and dedicated verification flows |
| Creating a billing portal session with an arbitrary customer ID | Trusting client-chosen external ID | Resolve customer from internal mapping after authorization check |
| Regular member increasing seats or canceling service | Conflating usage rights with administrative rights | Explicit action and role checks |
| Departed employee using an old token to change plans | Trusting permissions embedded in an unexpired token | Revocation via membership or current permission version |
| Old owner sending a pending cancel command then transferring ownership | Not binding commands to ownership generation | Block or settle in-flight commands before cutover |
| Replaying an old webhook to reactivate entitlements | Missing deduplication or unprotected state transitions | Inbox, state machine, and authoritative source reconciliation |
| Ownership transfer exposing old invoices or data | Deriving all historical access from current owner | Distinct ownership relationships and access controls per data type |
| Cache returning Account A's plan while working in B | Cache missing tenant scope | Key caches and verify entitlements against the exact account |

Attempting to change emails, create new accounts, or transfer ownership to claim trials again is also a form of abuse if prohibited by policy. Trial eligibility must bind to an eligible principal per product rules rather than relying solely on a mutable email string. Do not expand identity linking beyond permitted data scopes and policies.

## 13. Testing ownership with real data and side effects

### 13.1. Minimal test dataset

Create two accounts A and B, with subscription SA for A and SB for B. Set up an owner of A, a billing admin of A, a member of A, an owner of B, and a user belonging to both accounts with different roles.

The multi-account user is an important test case: the system must not combine A's owner role with objects belonging to B when that user is only a member in B.

### 13.2. Authorization, lifecycle, and checkout tests

| Scenario | Outcome to verify |
| --- | --- |
| Member of A calls API to read or modify SB | No data returned and no unauthorized state changes created |
| Billing viewer of A requests cancellation of SA | No billing command or cancel outbox entry created |
| User who is owner in A but only member in B modifies SB | Only B's permissions apply; A's role grants no access |
| Injecting `ownerAccountId` into a plan-change command | Field is not used to change owner; request handled per DTO contract |
| Downloading A's old invoice after subscription transfers to B | B does not automatically gain read access to A's historical invoices |
| Creator of SA is deleted or leaves A | SA remains owned by A; that user loses rights per policy |
| Reopening success URL as a different user | Does not reassign owner and does not grant extra entitlements |
| Callback using ID from a different environment or provider account | Does not match mapping; does not auto-grant rights |
| Valid webhook without a trusted PurchaseIntent or mapping | Routed to reconciliation handling; not auto-claimed by email |
| Old token after membership revocation | Cannot execute commands requiring current authorization |

Inspect both responses and persisted data: owner, version, billing commands, entitlements, audit logs, and inbox/outbox. An error status code alone does not prove safety if the system saved a plan-change command before detecting unauthorized access.

### 13.3. Race condition tests

Example of two ownership transfer requests:

```text
Given:
    SA belongs to A, ownership_version = 4
    Transfer T1 exists from A to B
    Transfer T2 exists from A to C
    Both were created based on ownership_version = 4

When:
    Two transactions race at the completion step

Then:
    Only one request becomes COMPLETED
    SA has exactly one owner and ownership_version = 5
    The other request does not auto-apply on the new ownership generation
    Exclusive entitlements are not simultaneously active for both B and C
```

Use barriers or transaction coordination mechanisms to create real contention; do not just invoke sequentially or use random delays. Test against a database with transaction semantics matching the deployment environment; mock repositories do not prove locking behavior.

Additional races to test:

- Membership revocation racing with plan change, per the chosen lock order and serialization point.
- Cancel-renewal command racing with ownership transfer: no stale command bypasses blocking conditions or affects the wrong generation.
- Two users concurrently assigned the last seat: seat limit is never exceeded.
- Last two administrators leaving the account simultaneously: remaining-admin invariant holds if required by the product.
- Reading entitlements from cache during ownership transfer: meets committed revocation latency; if immediate revocation is required, generation is checked at enforcement time.

### 13.4. Retries, events, and mid-flight failures

- Send the same command with the same key twice: single side effect, consistent receipt while caller still has permission.
- Send the same key but change target subscription or account: conflict, new command not executed.
- Simulate lost response after commit then retry: no extra ownership transfer or billing command created.
- Inject failure after updating owner but before writing outbox: transaction rolls back owner, history, and related internal entitlements together.
- Replay the same webhook: no extra entitlement grant or double payment processing.
- Send two events with different IDs in reversed old/new order: state does not regress against rules.
- Simulate worker crash after provider processing but before saving result: recover using the same command identifier or lookup, without defaulting to issuing a new command.
- Send a stale payment event after ownership transfer: does not overwrite owner and does not grant rights to the wrong account.

For multi-step systems, generate sequences of commands such as purchase, invite member, assign seat, revoke access, cancel, transfer ownership, retry, and receive webhooks. After each sequence, verify invariants O1–O9 along with the product's chosen seat count and payment state invariants.

## 14. Audit and self-check questions

Business audit logs should be sufficient to explain a change: actual actor, target account, subscription, action, before/after owner, `ownership_version`, `version`, related transfer or billing command, server-generated timestamp, and correlation ID.

Audits for successful changes should commit alongside business data. Blocked cross-account access attempts or attempts to tamper with ownership fields can be logged via an appropriate security logging channel; avoid logging invitation tokens, webhook secrets, payment method details, or full invoices.

Monitor signals such as repeated attempts against out-of-scope IDs, requests trying to modify owner via standard endpoints, unmapped checkouts, commands left hanging across an ownership transfer, and entitlements mismatched with the current owner. Reconciliation should detect subscriptions with conflicting mappings, entitlements still granted to an old account, or external commands lacking internal outcomes.

Before considering a design to have protected ownership, answer clearly:

1. Is the owner a stable account, or is it inferred from the creator, payer, or email?
2. Does every command verify the exact object, current permissions, and state?
3. Which fields can clients never set themselves?
4. Do checkout, callbacks, portals, and webhooks all use the same trusted internal mapping?
5. Does leaving an organization or changing administrators keep the subscription with the right account?
6. Does ownership transfer verify both parties, versioning, in-flight commands, and historical data boundaries?
7. Do caches, tokens, and background jobs honor revocation or ownership transfer?
8. Under retries, duplicate events, or concurrent processing, does the system preserve a single owner and exact entitlement scope?

Subscription ownership is a business relationship maintained across the entire service lifecycle. When the owning account, administrative permissions, payment source, and usage rights are clearly modeled, the system has a solid basis to verify every action and prevent unintended privilege transfer.
