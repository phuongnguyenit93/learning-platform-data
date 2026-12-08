# Untrusted cached state: do not use client-side cache as business basis

## 1. Data that used to be valid may no longer be usable

An application caches cart, prices, user permissions, and checkout progress in local storage. When connectivity returns, the client sends the entire cached object for the server to continue processing.

In the meantime, prices may have expired, ownership may have changed, approval permissions may have been revoked, or a payment operation may have succeeded even though the client never received the response. A user can also intentionally modify cached data before sending.

If the server trusts `cachedTotal`, `isApproved`, `isOwner`, or `lastCompletedStep` as authoritative state, a caller can use a stale or tampered copy to bypass current rules.

**Untrusted cached state** is state kept in the client environment that the server must not trust by default regarding integrity, usage context, or current validity.

Caches remain useful for fast display, keeping drafts, and working under poor connectivity. The boundary to maintain is:

```text
Client-side cache supports UX and expresses intent.
Business decisions must rely on server-accepted basis.
```

In business logic security, this relates directly to preventing self-approval, price tampering, using another tenant's permissions, skipping steps, and creating duplicate side effects upon resynchronization.

## 2. Types of state clients commonly cache

Caches can reside in application memory, local storage, local databases, files, HTTP cache, or an offline storage layer. Storage location does not automatically make data authoritative.

| Data type | Valid usage value | What the server must not blindly trust |
|---|---|---|
| User-entered draft | Preserves content for resending | That content is validated or allowed to write every field |
| Object snapshot | Displays last known state | That owner, state, or version is still current |
| Prices and promotions | Displays seen basis, references quote | That the price still applies to a new transaction |
| Roles and UI permission flags | Navigation or showing/hiding features | That the caller still has permission to act on the server |
| Workflow progress | Reopens in-progress screen | That steps truly completed and remain valid |
| Payment/job status | Shows last received outcome | That side effect has not yet occurred or already succeeded |
| Server-issued token/snapshot | May carry evidence within mechanism scope | That merely holding the token skips all current checks |

### 2.1. The client controls its own environment

One does not need to break TLS to modify data sent by the client itself. Locked UI, hidden fields, or a `readOnly` variable in JavaScript are not authorization conditions.

Nor is malicious intent required for a cache to become wrong. Two tabs, another device, background updates, and timeouts can all produce historically valid stale state that is no longer sufficient to execute a new command.

### 2.2. Data once returned by the server is still a copy when sent back

A response containing `roles`, `ownerId`, `approvedBy`, or totals may be needed for display. The client sending that entire object back does not turn every field into a writable input.

Read models and write contracts must be cleanly separated. Do not bind a cached snapshot onto an entity and save it just because the snapshot originally came from the system's own API.

## 3. Three distinct questions: integrity, binding, and validity

A cached record can only be used properly when one understands which question it answers.

| Question | Example | Why distinguish? |
|---|---|---|
| Was content altered outside allowed mechanisms? | Snapshot has verifiable signature | Integrity does not mean still allowed for use |
| Which context is the content intended for? | Quote bound to specific tenant, customer, and cart | Valid token for another cart still cannot be used |
| Are conditions still valid? | Quote unexpired, membership active | Data valid at issuance may have already expired |

### 3.1. UUIDs, timestamps, and versions are not proof of permission

An unguessable ID does not prove the caller is allowed to use the object. `lastSyncedAt` sent by the client does not prove successful synchronization. A matching version only helps reconcile data; it does not grant permission to edit.

A user may know the latest version yet still not be the owner or lack the required role. Authorization and concurrency checks must coexist.

### 3.2. Device timestamps do not extend permissions

Do not use the client clock to decide whether a coupon, delegation, quote, or authentication evidence is still valid. The device clock may be wrong or time data tampered with.

A command queued when the client believed it was still within the deadline is not automatically accepted by the server after expiration. If the business preserves rights as of a locked point in time, server-side evidence and policy are required for that.

### 3.3. A validly signed snapshot is not current state

A signature can support integrity and origin per that mechanism. It does not prove by itself that the object did not change owner, that policy did not revoke permissions, or that the snapshot was not already used for another obligation.

Conversely, a snapshot may be designed to lock prices for a duration. In that case, using a still-valid snapshot price follows the contract, and does not necessarily require replacing it with the latest catalog price. A scoped commitment must be distinguished from an arbitrary copy.

## 4. Ways stale or tampered caches break business logic

### 4.1. Price and configuration no longer match

The client cached a price for product A while the current cart has changed to variant B. If the server takes the old price and the new goods, the user may underpay.

Price basis must bind to product, quantity, currency, delivery terms, and relevant revision. Do not just keep a total number and reuse it for any configuration.

### 4.2. UI permissions turn into server permissions

The client sends `canApprove = true` or a role list taken from cache. If the backend uses them to make decisions, a single edit to local state can become self-granted authority.

The server needs to authenticate identity and read/check permission sources at the required freshness level. A token with verified claims must still be used with proper revocation and scope semantics, not a client-declared role list.

### 4.3. Workflow resumes from a self-declared step

Fields like `step = payment`, `completedSteps`, `isVerified`, or `approvalComplete` may merely reflect the last UI state.

The server must use durable history/state and corresponding evidence. Do not allow advancing to privileged steps just because the client cached that previous steps finished.

### 4.4. Owner or tenant changes while the device is offline

Someone who used to be an owner may no longer be allowed to edit. Someone belonging to multiple tenants may have switched context in another tab. Caches must not mix permissions across those scopes.

Each command needs a clear target tenant, re-verified against the principal and object. `currentTenant` stored on the client does not create membership.

### 4.5. The client assumes a network error means no side effect occurred

A timeout after the server committed or after the payment gateway processed does not prove the operation failed. If synced again as a new operation, the system may create a duplicate order or charge again.

The client only knows “no result received”. The server needs idempotency, operations, and reconciliation to know what actually happened.

## 5. Command contracts accept only permitted intent

### 5.1. Do not send a cached entity as a generic command

A dangerous request might look like:

```json
{
  "expenseId": "expense-17",
  "tenantId": "tenant-A",
  "ownerId": "member-9",
  "state": "APPROVED",
  "isValid": true,
  "completedSteps": ["submit", "review"],
  "lastSyncedAt": "2026-11-22T01:00:00Z"
}
```

Each value is readable, but the payload is not proof that the corresponding steps and permissions existed.

Instead, use specific commands with narrow inputs:

```http
POST /tenants/{tenantId}/expense-requests/{expenseId}/submit
Content-Type: application/json
Idempotency-Key: stable-client-command-key

{
  "expectedVersion": 12
}
```

The server loads the record, verifies who is allowed to submit, state, and persisted data. Do not take valid flags or target states from cache as the basis.

### 5.2. Fields the user genuinely edits still require validation

If the user edits draft content while offline, a command updating allowed fields can be sent first, and then the returned version used to send the submit command.

Fields like purpose, quantity, or product selection are intents to examine. The server validates value domains, relationships, state, and relevant price sources just as with online requests.

Do not use `isOffline = true` to relax validation or authorization requirements. The temporary storage method does not change caller permissions.

### 5.3. Expected version is a condition, not self-declared truth

The server checks the version against the record being processed. For APIs using body fields, conflicts can return `409`; for HTTP preconditions like `If-Match`, handle per the corresponding precondition contract, typically `412` when unsatisfied.

ETags or versions do not prove access rights. Perform necessary permission checks before revealing state or data that helps out-of-scope callers enumerate objects.

## 6. Java illustration: submitting from server-side state

The example focuses on a draft already saved on the server. Offline edits must pass through a valid update command beforehand. Dependencies are application-implemented contracts, not out-of-the-box library APIs.

```java
record SubmitExpenseCommand(long expectedVersion) {}

SubmitReceipt submit(
        UUID tenantId,
        UUID expenseId,
        SubmitExpenseCommand command) {

    ActorContext actor = identity.requireTenantActor(tenantId);
    validateShape(command);

    return transactions.required(() -> {
        ExpenseRequest expense = expenses
                .lockByTenantAndId(actor.tenantId(), expenseId)
                .orElseThrow(NotFound::new);

        submissionPolicy.requireCanSubmit(actor, expense);
        expense.requireVersion(command.expectedVersion());
        expense.requireState(ExpenseState.DRAFT);

        SubmissionBasis basis = submissionRules.buildFromServerRecords(
                actor, expense, clock.instant());

        int changed = expenses.markSubmitted(
                actor.tenantId(), expense.id(), expense.version(), basis);
        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        SubmitReceipt result = new SubmitReceipt(
                expense.id(), expense.version() + 1,
                basis.id(), "SUBMITTED");

        audit.appendSubmitted(actor, expense, basis, result);
        outbox.appendExpenseSubmitted(actor.tenantId(), expense, basis);
        return result;
    });
}
```

Contracts to uphold:

- Actor and tenant are verified; do not take role, owner, or membership from a cached object.
- Policy evaluates necessary current relationships, permissions within the tenant, and the specific action.
- `buildFromServerRecords` uses authoritative data, checks required receipts/relationships/values, and creates a versioned basis. It does not accept a client-computed `isValid`.
- `markSubmitted` binds tenant, ID, source state, and version/basis per implementation; checks affected row count.
- Every path modifying data that affects the basis must participate in the appropriate version/locking mechanism.
- Success audit, outbox, and state changes must share the same transaction if atomicity like the example is desired.
- Failures must roll back mandatory writes; do not return success and leave a background job to discover invalid cached state.

The example has no `cachedState`, `approvedBy`, or `lastCompletedStep` parameters. The fact that the client previously displayed those values does not grant the ability to send them as privileged commands.

### 6.1. Permission context still has its own freshness requirements

Locking the expense row does not automatically lock membership, policy, or an external identity store. If permission revocation must take effect for in-flight transactions, a synchronization protocol strong enough to match the commitment is needed.

Do not claim a local transaction turns every data source into a current snapshot. Clearly define which sources are protected and what latency is acceptable.

### 6.2. The server must return the accepted basis

Responses should indicate the written version and state per contract so the client can replace its display snapshot. Do not echo cache flags as if they were business outcomes.

After a conflict error, the client should reload data it is still permitted to view and resolve differences. Do not automatically swap in the new version and resend all changes the user has not reviewed.

## 7. Offline queues and resynchronization

### 7.1. Separate UX states from server outcomes

Clients may need labels like:

```text
saved on device
queued to send
sending
accepted by server
business action completed
conflict resolution needed
```

Do not conflate “saved offline” with “approved” or “paid”. A request accepted into a queue has also not necessarily created its final side effects.

If the product intentionally allows a type of offline business operation via granted capabilities/quotas, it must model scope, expiration, duplicate submission, and reconciliation risks separately. An arbitrary cache does not become that delegation mechanism.

### 7.2. Keep intent identifiers stable during retries

A queued command needs an appropriate identifier so retries do not become new intents each time connectivity returns. Store the idempotency key alongside the payload to send per contract, rather than generating a new key after every timeout.

The server binds the key to tenant, principal, action, object, and appropriate fingerprint. Queue contents can still be modified, so each command must be validated as untrusted input.

Same key with changed content must be detected. Changing the key must also not bypass state conditions or create extra side effects for the same obligation that the domain forbids repeating.

### 7.3. Dependent commands need confirmed results

If updating a draft and then submitting, one cannot assume the post-update version is `oldVersion + 1` in client memory under all scenarios. Another request might have run or the update command might have failed.

Only advance dependent steps upon suitable server basis. A sequence of locally stored actions does not prove every step committed.

### 7.4. No last-write-wins for every field

Merging notes may have different rules from merging amounts, recipients, owners, or approval states. Do not use device timestamps as universal override authority.

If automatic merging exists, restrict it by designed fields and semantics. Changes requiring re-confirmation or re-approval must still pass through that workflow.

### 7.5. Queues must not automatically change owner upon account switch

A command created under account/tenant A should not automatically be sent as B's intent when the user logs into another account. Retain source context and require appropriate authentication/reconciliation before syncing.

The server must still block unauthorized commands even if the client misbehaves. Queue partitioning is a supporting layer to prevent accidental sends and local data leakage.

## 8. Signed snapshots and opaque references

### 8.1. Integrity-protected data still needs the right purpose

If the server issues an integrity-protected snapshot/token, constraints required by the contract must be verified, such as:

```text
issuer/purpose + tenant + subject
+ resource + action + revision/basis
+ expiration + reuse conditions
```

A token to view a draft does not automatically grant permission to edit. A quote for cart A cannot be used for cart B. A price snapshot does not by itself prove the user currently retains permission to place a purchase order.

### 8.2. Do not embed signing secrets in the client and treat them as server evidence

A shared key available to every client build cannot turn arbitrary client requests into server business decisions. Similarly, signing or encrypting unvalidated data does not make the original content valid.

The issuance mechanism must draw from authoritative basis and enclose the right scope. Signatures protect the signed portion per that mechanism, rather than replacing all authorization and domain validation.

### 8.3. Versions inside tokens must be compared against the appropriate source

A token with `authzVersion = 10` does not prove the source has not advanced to version 11. If the server only uses the number 10 from the token to look up old permits, a cache can still allow actions outside revocation commitments.

The execution path must know which version or freshness is currently accepted. If the version source itself is cached, manage its staleness bounds rather than pushing the problem to another layer and considering it solved.

### 8.4. Opaque IDs are still just references

The client can store a quote ID, resume token, or operation ID instead of the full data. This helps keep the basis server-side, but does not create permissions.

When using the ID, still load within the right tenant, verify object linkage, and check permission to receive/execute. For bearer-style capabilities usable merely by possession, scope and revocation capabilities must be explicitly designed, not assumed to behave like an ordinary ID.

## 9. Display caches, HTTP revalidation, and cross-account privacy

### 9.1. Namespace caches by appropriate context

The client should not use a shared key like `currentOrder` or just a local ID if data can belong to multiple tenants/accounts. Partition by known context and clear/ignore data when context changes per policy.

This is a client-side UX and privacy control; the server must not use client cache keys as proof of permissions.

### 9.2. Late-arriving responses must not be written into a new context

A tab in tenant A issues a request, and then the user switches to B. A's late response could be placed into B's screen or cache if code only writes to global variables.

Capture the request's context and verify it still matches before updating UI/cache; discard or ignore results that no longer match the context per design. The server must still apply permissions independently to each request.

### 9.3. 304 and HEAD are not permission-bypass paths

Before returning content, `304 Not Modified`, `HEAD` metadata, or private file download redirects, the server needs to verify corresponding permissions. A matching ETag does not make the caller the owner.

A shared HTTP cache must not serve a response authorized for A to B. Choose cache directives such as `private`, `no-store`, or other mechanisms per data type; those directives do not equate to encryption or the ability to revoke already-downloaded copies.

### 9.4. Offline layers must obey privacy policies

A custom storage layer may proactively retain responses. Merely adding headers does not replace checking the application/offline layer's caching logic.

Upon logout, account switch, or permission loss, handle local copies according to policy and practical environment limits. Do not promise to erase every byte someone legitimately downloaded or intentionally copied.

What the server must protect is new accesses and actions per current permissions or granted scoped commitments.

## 10. Transactions, workers, and external side-effect state

### 10.1. Client copies do not protect the check-then-update window

A caller may send a valid snapshot while the data changes immediately after the server reads it. Locking or conditional updates based on domain version/basis are required.

For example, two clients both see an unused coupon or sufficient remaining budget. Both syntactically valid requests can still violate invariants if checking and consumption are separated.

Tenant constraints, uniqueness, and ledgers/reservations must maintain proper scope. Do not offload these checks to a flag in client cache.

### 10.2. Workers do not trust forwarded client state

A message with `clientSaysApproved = true` does not prove the record was approved. The worker needs to load/reconcile server-accepted basis or verify execution delegation per contract.

It must be defined whether permissions must remain valid at receipt time or at execution time. Broad service credentials must not silently compensate for a user no longer being permitted.

### 10.3. Client-sent payment status is not payment outcome

Client-displayed success, failure, or pending status is only UX data. The server confirms according to operation, authenticated result source, and attributes like amount/currency per the integration contract.

A timeout does not mean failure. If the outcome is unknown, continue reconciling the old operation; do not create a new charge just because the cache still holds `paid = false`.

### 10.4. Already-occurred outcomes must be preserved as historical truth

Permission or ownership changes do not erase money already transferred. Authorized services still need to complete/reconcile incurred obligations per workflow.

Which receipts a user is still permitted to receive is a separate access decision. Do not return full idempotency results just because they still hold the old key.

## 11. Testing tampered or stale cached state

| Scenario | Expectation |
|---|---|
| Edit role, owner, tenant, or approval flag in local state and send | Does not alter server authorization and workflow basis |
| Change snapshot price/total or currency | Does not create charges from unauthoritative data |
| Use validly committed unexpired quote while catalog changed | Handled per quote policy, not treated as tampering by default |
| Expired quote or wrong cart revision | Not used outside contract; requests refresh/re-confirmation when needed |
| Edit `completedSteps` or current screen | Does not skip server-unconfirmed steps |
| Membership/ownership changes while device is offline | New commands obey current permissions per commitment |
| Device shifts clock back/forward or fakes `lastSyncedAt` | Does not extend entitlement validity using client time |
| Two tabs edit same version | Does not overwrite newer basis outside contract |
| Queue resends same command after lost response | Does not create duplicate decisions/operations |
| Same key with modified queue payload | Content conflict detected per contract |
| Change key to resend a once-only domain obligation | State/uniqueness invariants still block repetition |
| Switch account/tenant before syncing | Does not send/display data as belonging to new context |
| A's ETag sent by B or cached response reused across contexts | Does not return out-of-scope data/304 |
| Response for A arrives after UI switched to B | Does not write to B's cache/display against design |
| Validly signed token/snapshot with wrong purpose or object | Not used outside binding |
| Required permission source or baseline unavailable | Does not fall back to client state |
| Client cache records failed payment while operation succeeded | Does not double-charge; returns/reconciles result per permissions |
| Valid draft and queue retries following contract | Legitimate flow still completes |

### 11.1. Separate client tests from server tests

UI tests can verify namespacing, account switching, pending state display, and conflict merging. API/integration tests must send modified payloads directly to prove the entire UI can be bypassed without breaking rules.

A mock client that always sends valid state does not prove the server is safe. A server returning an error is also insufficient if mutations or side effects occurred before the error.

### 11.2. Check business projections and side-effect gateways

After a blocked request, verify state, owner, basis, approval, entitlements, and operations were not modified outside the contract. Audits or technical counters may change legitimately.

For payments or external systems, observe actual operations and obligation counts, not just the number of HTTP calls sent if the protocol permits resending the same deduplicated operation.

### 11.3. Controlled testing for time and concurrency

Use test clocks for quote/delegation expirations. Control read–write ordering to reproduce owner changes, basis edits, or entitlement consumption while a command is processing.

For transactions, locks, and constraints, integration tests against the deployed database type are more valuable than merely mocking an `isStale` boolean. For cache/account switching, intentionally deliver responses out of order.

## 12. Self-reviewing client cache trust boundaries

Before using cached data to execute an action, answer:

1. Does this data only support display/intent, or is it being used as an authoritative decision?
2. From which sources does the server obtain owner, role, tenant, state, and price?
3. Are any privileged fields sent back directly from a response and bound onto an entity?
4. Are Versions/ETags checked while still preserving authorization?
5. Do snapshots/tokens have the right issuer, purpose, object, expiration, and reuse rules?
6. Does the offline queue distinguish saved locally, accepted by server, and side effects completed?
7. Can retries, conflicts, and merges lose confirmations or create duplicate obligations?
8. Do caches/UIs isolate accounts/tenants and handle late-arriving responses?
9. Do workers and callbacks reconcile server basis rather than trusting client flags?
10. When a required source fails, is there any path falling back to untrusted cache to allow the action?

Client-side cache is a copy to support usability, not business decision authority. Every action must be verified using identity, basis, and state accepted authoritatively by the server, even when the client is offline, using stale data, or retrying requests.
