# Untrusted browser state — Do not use browser state as business authority

## 1. The browser stores intent and display state, not business truth

**Untrusted browser state** is the principle of not treating state held in or sent from the browser as authoritative simply because the frontend application created, displayed, or validated it.

The DOM, hidden fields, JavaScript variables, framework state, `localStorage`, `sessionStorage`, and values sent in requests all reside on the client side. A user can use a different client, modify requests, or resend stale data without going through the expected UI flow.

It is not necessary to assume every browser component can be read or modified by JavaScript. For example, an `HttpOnly` cookie has its own script access restrictions. The principle is that the server must know the **source and evidence** of each fact, rather than using its storage location in the browser as proof of authorization.

This lesson belongs to the **Client Trust** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is on preventing price tampering, privilege spoofing, approval step bypassing, or duplicate execution via client state.

For example, suppose the frontend holds:

```json
{
  "selectedTenantId": "tenant-a",
  "role": "REVIEWER",
  "canApprove": true,
  "approvalCompleted": true,
  "totalMinorUnits": 100000,
  "workflowStep": 4
}
```

Those values can help render the UI, but they do not by themselves prove that the actor is a reviewer, that the order has been approved, that the total amount is correct, or that prior steps have completed.

The backend must obtain identity from verified authentication, verify tenant/permissions, read authoritative state, and decide the operation according to current invariants.

## 2. Mapping client state to its corresponding source of truth

| Browser state | What can it serve? | Authoritative source of decision |
| --- | --- | --- |
| DOM, hidden/readonly fields | Display, collecting selections | Validated command and server data |
| `isAdmin`, `canApprove` variables | Enabling/disabling UI affordances | Action authorization on the specific resource |
| Local draft, cart state | Restoring incomplete actions | Server re-validates fields, references, quantities, and state |
| Price/total calculated on frontend | Estimation, fast feedback | Valid server price/policy or quote |
| `selectedTenantId` | Requesting workspace selection | Verified membership/service scope |
| `workflowStep`, `approvalCompleted` | Progress bar, current screen | State machine and persisted decisions |
| `expiresAt`, countdown timer | Communicating remaining time | Authoritative deadline and time on the backend |
| Received Version/ETag | Precondition for detecting stale state | Current version and write condition on the server |
| Session ID/token | Transporting credentials or evidence | Credential verification per trust contract |
| Success callback/return URL flags | Navigation and preliminary display | Verified backend result from the relevant source |

“The client has no authority” does not mean all data sent by the client is useless. Product ID, quantity, notes, or expected version can still be valid inputs. They must be understood as **intent or preconditions to be verified**, not conclusions the server must accept.

## 3. Why frontend mechanisms do not create an authorization boundary

### 3.1. Hiding a button does not prevent calling an action

The UI can hide a button when the user lacks sufficient permissions. This makes the experience clear, but a caller can still send a request directly to the endpoint.

```javascript
// Can be used for display, not as the final control.
if (browserState.canApprove) {
  showApproveButton();
}
```

The backend must not skip checks just because it assumes only that button calls the API. The request sender may not have loaded the page, may be using a stale tab, or may be using a program that does not execute the application's JavaScript.

### 3.2. `disabled`, `readonly`, hidden, and HTML validation are UI aids

`min`/`max` limits, locked fields, or omitting fields from a form do not exempt the server from checking. DOM attributes do not determine whether a caller is allowed to modify price, ownership, or state.

A request to edit a draft should only accept fields belonging to that command. Do not bind all properties of an entity simply because the frontend “has no input box” for sensitive fields.

### 3.3. A legitimate frontend build does not prove every request came through that build

Minifying/obfuscating code, checking application names, `User-Agent`, or custom headers does not prove the caller ran a trusted frontend version.

HTTPS protects transit according to the TLS model; it does not prevent the party at the client end from crafting a different request. An `X-Requested-With` header or an app version string does not become approval authority over a resource either.

### 3.4. Client checks still have value in their proper role

The frontend should validate to report errors early, display permissions from the server, and help users avoid actions that cannot be completed. However, those checks are a supporting layer; the backend still enforces the corresponding conditions before creating side effects.

## 4. Browser storage is an input store, not a permissions ledger

### 4.1. LocalStorage, sessionStorage, and client databases

Applications can store UI preferences or drafts for convenience. When reading them back, they must be treated as data that may be wrong, stale, or modified, especially when the data is subsequently sent to the server.

OWASP warns that data in local storage can be read or written by code running in the page context; data from client storage should not be used as authentication/authorization evidence. [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).

Do not use the following keys as server-side authority:

```text
localStorage["role"] = "ADMIN"
localStorage["approvedOrderIds"] = [...]
sessionStorage["remainingQuota"] = 999999
IndexedDB record: { approvalRequired: false }
```

Even a value originally returned by the server is only a copy if the client sends it back later without appropriate protection/verification mechanisms. It may no longer reflect the current state.

### 4.2. Client-side encryption or encoding does not create a new source of authority

Base64 or an unkeyed checksum does not prove data has not been modified. If the client has all the keys needed to self-generate evidence that the server accepts as authority, anyone controlling the client can use that same capability.

Encryption serves its specific purpose; one must not infer “encrypted therefore authorized”. When integrity protection is needed for server-issued state, use standard mechanisms with keys and verification on the authoritative side, accompanied by necessary binding and context checks.

Do not invent a custom state-signing algorithm using a secret string embedded in JavaScript to replace authorization.

### 4.3. Logging out or switching users does not automatically transfer drafts to the new user

A browser may still hold local state from a previous account or tenant. Namespacing caches/drafts by principal and tenant helps avoid UI confusion, but does not replace backend permission checks.

When restoring or syncing a draft, the server must verify the exact object, owner/relationship, tenant, and allowed fields. Do not blindly upload an entire local object into an entity of the newly logged-in session.

## 5. Cookies and tokens: verify specific evidence, do not trust arbitrary state

### 5.1. A cookie carrying a session ID differs from a cookie self-declaring a role

An opaque session ID can be looked up by the backend to identify a server-managed session. Trust comes from session verification and system policy, not from the fact that the value resides in a cookie.

A `role=ADMIN` cookie without corresponding verification does not become authority. A server-signed cookie can protect a specific payload from unauthorized tampering, but permissions inside the payload may still be a stale snapshot and must be used according to its validity contract.

### 5.2. Cookie attributes protect different aspects

| Mechanism | Related effect | Does not prove by itself |
| --- | --- | --- |
| `HttpOnly` | Restricts script access to the cookie via corresponding DOM APIs | Every request using the session is business-valid |
| `Secure` | Restricts the browser to sending the cookie over a secure connection | Client-declared role, price, or workflow state is correct |
| `SameSite` | Restricts cookie sending in certain cross-site contexts | Object-level permissions or all CSRF protection requirements of the application |

Cookies can still be sent by the browser when issuing matching requests. XSS or CSRF and trusting business state are related risks that require separate controls. OWASP clearly explains the scope of cookie attributes and that TLS does not prevent client-side tampering. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

### 5.3. Decoding a JWT is not validating a JWT

Being able to read the payload only shows what the token claims. The backend needs to verify the token according to the chosen profile: allowed keys/algorithms, matching issuer and audience, subject, time validity, and necessary constraints.

RFC 8725 emphasizes checking issuer/subject and audience to prevent using a token in an unintended context. Even that does not turn every business claim into unconditional authority over every resource. [RFC 8725: JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.8).

Do not treat an access token, quote token, and confirmation token as the same kind of evidence just because they are all signed strings. Each type needs its own purpose, issuer, audience, and usage rules.

## 6. Classifying inputs: intent, preconditions, and bound evidence

### 6.1. Valid intent must still be decided by the server

For example, a user selects a product, quantity, or shipping address within an allowed set. The backend parses/validates and verifies permission to use those references.

Fields like `isAdmin`, `approvedBy`, `remainingLimit`, `total`, or `skipApproval` must not be assigned to an entity just because the frontend sends them alongside valid fields.

### 6.2. Version is a precondition, not a new version set by the client

The client sends `expectedVersion = 12` to say “I am operating on version 12”. The server compares this against the current version upon writing; if it differs, it handles the conflict per contract.

Do not copy `expectedVersion` or a `version` field onto the entity and treat the save as valid. Similarly, `clientObservedAt` can assist investigation but does not replace server time for deciding expiration.

### 6.3. Server-issued evidence must be used within the right scope

A server-locked quote can serve as the price basis if policy allows locking prices within a window. However, it must be verified that it belongs to the right tenant, object/content, allowed user or scope, currency, and action.

It is not mandatory for everything to reload from a current price if the quote contract allows keeping the old price. What matters is using the allowed source and validity conditions, not trusting a client-written number as a “locked price”.

## 7. Server-side state machines prevent faking workflow progress

### 7.1. Reaching the final screen does not prove prior steps passed

An SPA can store `currentStep = 4`, `reviewed = true`, or `approvalCompleted = true`. A caller can open the final route directly or send the final request before completing the remaining steps.

The backend needs to persist and verify transition preconditions:

```text
CONFIRM is accepted
    => source state is allowed
    AND content/version matches
    AND required approvals are valid
    AND actor has permission on the exact resource
    AND time/resource conditions are met.
```

Do not use `workflowStep`, review flags, or approval flags in the browser as evidence for those conditions.

### 7.2. Approved data must be the data used

If a user is asked to confirm a total amount or a reviewer approves a snapshot, the quantity, price, recipient, and meaningful facts must be properly bound to the decision.

Modifying a local object after previewing and then sending it to the final action must not alter the approved content without re-verification. The server needs to use the finalized data or detect that the version/hash is no longer valid.

OWASP recommends enforcing transaction authorization on the server with checks tied to the final execution step, rather than letting the client dictate authorization outcomes via control parameters. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 7.3. Deadlines do not depend on client countdown timers

A browser can have an inaccurate clock or keep a tab open past a deadline. Pausing JavaScript, editing `expiresAt`, or reopening the page does not extend action authority.

The backend checks time from an authoritative source at the policy-defined decision point, especially after steps that may wait on locks. Do not treat a positive countdown on the UI as a reason to proceed.

## 8. An order confirmation flow that takes no truth from the browser

### 8.1. Small public command with clear semantics

For example, the confirmation body contains only:

```java
public record ConfirmOrderBody(
    @NotNull UUID quoteId,
    @NotNull @Min(0) Long expectedVersion
) {}
```

The order ID is taken from the route as a selector; the idempotency key is taken from the designated location. The actor is constructed from verified credentials, and the tenant is selected and verified according to policy.

The command has no `total`, `approvalCompleted`, `actorId`, `newState`, `remainingStock`, or `confirmed = true`. Under a strict contract, fields outside the allowed set are rejected by the configured adapter/parser and tested accordingly.

### 8.2. Trust boundary of the flow

```mermaid
flowchart TD
    A["Browser: input, local state, and display representation"] --> B["Parse command with allowlist"]
    B --> C["Authenticate actor and tenant context"]
    C --> D["Read or lock order and quote in proper scope"]
    D --> E["Authorization, state, and content binding"]
    E --> F["Check deadline, price/policy, and resources"]
    F --> G["Write result, audit, outbox, and idempotency"]
    G --> H["Commit then return authoritative representation"]
    H --> A
```

The server response helps the frontend update its display representation. If the user modifies the response or local state, the next command must still pass through the exact same verification boundary.

### 8.3. Java application service skeleton

The example uses Spring's `TransactionTemplate`; repositories and policies are illustrative contracts, not a complete copy-and-run program.

```java
public ConfirmationReceipt confirm(
        ConfirmOrderCommand cmd, TrustedActor actor) {

    return transactions.execute(tx -> {
        VerifiedTenantContext tenant = tenantContexts.resolve(
            actor, cmd.selectedTenantId());

        PurchaseOrder order = orders.lockByTenant(tenant, cmd.orderId());
        receiptAccess.requireReadable(actor, tenant, order);

        IdempotencyClaim claim = idempotency.claim(
            tenant.id(), actor.principalId(), "CONFIRM_ORDER",
            cmd.idempotencyKey(), fingerprints.confirmOrder(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        authorization.requireCanConfirm(actor, tenant, order);
        order.requireExpectedVersion(cmd.expectedVersion());
        workflow.requireReadyForConfirmation(actor, order);

        StoredQuote quote = quotes.lockByTenantAndOrder(
            tenant, order.id(), cmd.quoteId());

        resources.lockForConfirmation(tenant, order);
        Instant decisionAt = databaseClock.currentInstant();

        quoteRules.requireUsableAt(
            quote, actor, tenant, order, decisionAt);
        resourceRules.requireAvailableFor(order);

        resources.reserveAlreadyLockedOrThrow(tenant, order);
        orders.confirmWithQuoteOrThrow(order, quote, decisionAt);
        quotes.markConsumedOrThrow(quote, order);

        ConfirmationReceipt receipt = audit.appendOrderConfirmed(
            tenant, actor, order, quote, decisionAt);
        outbox.appendOrderConfirmed(receipt);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

Contracts to clearly understand:

- Tenant/order/quote are queried within the proper scope; an ID in the command does not self-prove ownership or usage rights.
- `workflow` reads persisted state and decisions, not completion flags from the browser.
- `quoteRules` checks content/version/currency binding and pricing conditions, actor/scope, expiration, and unconsumed status per the example's quote profile.
- Required resource rows are locked in a consistent order before the final check point. A single-database model does not automatically encompass external HTTP calls or services.
- Quantities used for inventory reservation and confirmed content come from the server-finalized order/quote, not from an accompanying supplemental local object.
- State/version, reservation, quote consumption, audit, outbox, and idempotency result commit or roll back together. Verify affected row counts appropriately and do not swallow persistence exceptions.
- The replay branch requires permission to read the current receipt per chosen policy; it does not create an extra confirmation or transition state again.

If permissions or resources still rely on external sources/caches, freshness and corresponding protocols must be defined. Putting code inside a transaction alone does not guarantee atomicity across all such sources.

## 9. How far can signed browser state be trusted?

### 9.1. Integrity is not every kind of authority

Suppose the server signs a state containing order ID, content hash, total, and expiry and sends it to the browser to hold. Upon receiving it back, the server can verify that evidence according to the defined profile.

This differs from trusting raw JSON from `localStorage`. However, a signature is only meaningful if the key, algorithm, issuer, purpose, and verification procedure are correct. It also does not automatically resolve changes that occurred after issuance.

### 9.2. Contextual checks that are still required

| Attribute | Question to verify |
| --- | --- |
| Purpose/token type | Is this a quote, session, or confirmation for which action? |
| Tenant and resource | Does it match the scope and object currently being operated on? |
| Content/version | Do the signed quantity and facts match the content being used? |
| Subject or usage rights | Is this caller allowed to use that evidence? |
| Time | Is it still within the validity window according to the server source? |
| State | Has the order been canceled, quote consumed, or workflow closed? |
| Replay | Could the same evidence be used to create additional effects? |
| Permission freshness | How do ownership changes, role revocations, or membership changes affect it? |

If one-time use is required, consumed state or an equivalent mechanism must be enforced atomically. A `used = true` field stored only in the browser does not prevent copying the token elsewhere and resending it.

### 9.3. Opaque references also need scope and authorization

An unguessable quote ID or random session ID does not mean “anyone who knows it can do anything”, unless the system intentionally designs such a capability with clear limits.

When using a reference, look up the server data and verify relationships/permissions. When using self-contained state, verify the evidence and usage conditions properly. Both have revocation, stale state, and replay models that must be designed.

## 10. Stale tabs, offline state, and optimistic UI

### 10.1. An honest browser can still send stale data

No attacker is needed: a user opening two tabs, navigating back to an old page, losing network connectivity, or restoring a session can produce requests based on state that is no longer current.

For example, tab A sees order version 12. Tab B changes the quantity and the server saves version 13. Tab A sending a confirmation for version 12 must be handled according to the precondition/quote policy, not silently overwriting the new quantity or using the old quote.

Conflicts should cause the frontend to reload and help the user understand what changed. The server should not unilaterally pick a convenient local version to make the action succeed.

### 10.2. Optimistic UI does not create a commit

The frontend can show “saving” or update optimistically for fast feedback. That display state must be reconciled against the authoritative result from the backend.

Do not treat a resolved client promise, an executed JavaScript callback, or a set flag as proof that the business transaction committed. For requests whose response is lost, the outcome may be unknown; the client should query/retry using the exact idempotency key rather than creating a new operation.

### 10.3. Offline sync is a new command requiring verification

When the browser sends a batch of offline changes, each change must be checked for permissions, state, version, and field allowlists according to the sync contract.

Do not merge an entire cached object onto an entity, especially for roles, owner, approval state, totals, and authoritative timestamps. Conflicts must not be “resolved” by letting the latest client version by device clock blindly overwrite all data.

### 10.4. Already-viewed data cannot be revoked by changing the UI

When permissions are revoked, the backend must prevent new accesses/side effects according to the freshness policy. It cannot make the user forget data already read or destroy all downloaded copies just by hiding a screen.

Applications need storage/caching policies matching data sensitivity. Simply flipping a local `loggedOut` flag or deleting a client object is not proof that the server-side session/credential has expired.

## 11. What do supporting browser mechanisms protect?

| Mechanism | Protective value | Limitation regarding client trust |
| --- | --- | --- |
| HTTPS | Protects exchange in transit | Does not prove input was generated by a specific UI |
| Same-origin/CORS | Controls certain cross-origin browser interactions | Does not replace caller authorization on resources |
| CSRF protection | Binds requests to anti-forgery context per design | Does not make client-declared quantity/price/decisions true |
| XSS prevention/proper CSP | Reduces likelihood of unwanted code running in page | Does not replace backend checks if caller sends requests directly |
| HttpOnly/session controls | Partially protects credentials and session lifecycle | Does not grant permission to bypass the state machine |
| Frontend validation | Improves UX, catches common errors early | Not the final control for business commands |

These protective layers should not be removed just because the backend validates. Nor should their presence be used to skip server-side authorization, content checks, or idempotency.

A request with a valid-looking `Origin`, proper app headers, and a valid session can still request an unauthorized action or use stale state. What matters is whether the credentials and command are permitted in the current context.

## 12. Testing by modifying state, bypassing the UI, and resending stale data

### 12.1. Establish a reconcilable baseline

Prepare a clear order, actor permissions, quote/version, and workflow state. Send a valid request first to know the expected data, reservations, and events.

Then mutate client state or the request without changing the corresponding server evidence. The goal is to prove the backend holds invariants on its own, even when the frontend supplies false conclusions.

| Scenario | Outcome to guarantee |
| --- | --- |
| Change `canApprove`, `isAdmin`, or role in state/storage | No backend privilege escalation |
| Remove `disabled`, edit hidden/readonly fields | No unauthorized field writes or actions |
| Open final route directly or fake `workflowStep` | Server preconditions are not bypassed |
| Send `approvalCompleted = true` without a decision | Not treated as approved |
| Edit total, currency, or unit price in browser | Authoritative price source is not replaced |
| Edit tenant selector or resource ID | Membership and object permissions are still checked |
| Use draft/storage from a previous user or tenant | Out-of-scope data is not merged into current session |
| Decode token only, alter payload, or use wrong token type | Profile/context verification blocks invalid evidence |
| Cookie self-declaring role or unverified claim | Not used as authorization |
| Integrity-valid quote belonging to another order/actor/tenant | Blocked by binding/authorization |
| Validly signed quote that is expired, used, or on canceled object | Creates no new side effects |
| Change quantity after obtaining quote or approval | Decision is not applied to different content |
| Alter device clock/countdown | Does not extend server deadline |
| Permission revoked after page opened | Execution obeys current permission/freshness policy |
| Two tabs with different versions | Does not overwrite or confirm stale content |
| Send request directly without loading frontend | Same authorization and invariants enforced |
| Frontend displays success while transaction rolls back | Server state/receipt still reflects failure/uncommitted state |
| Response lost after commit then retried with same key | Does not confirm, reserve stock, or emit events again |
| Use a new key to replay the same quote/order | State/one-time use and constraints still prevent duplicate effects |
| Offline sync containing server-only fields | No mass assignment onto entity |
| Token verification failure or insufficient permission evidence | Does not fall back to browser flags/permissions |
| Cookie has protective attributes but invalid business payload | Backend still rejects based on permissions/values/workflow |

### 12.2. Verify data and side effects, not just the UI

For blocked requests, reconcile tenant/owner/state/version, approval decisions, totals, reservations, idempotency, and outbox. There must be no unauthorized business mutations even if the UI displays an error afterward.

For successful requests, actor, time, and authoritative data must come from the proper sources. Do not log client-declared values in audit records as if they were server-verified truth without evidence.

For concurrency, use real transactions or an appropriate integration environment to create contention among content changes, expiration, permission revocation, and confirmation. A test that merely edits `localStorage` and observes a button hiding/showing does not prove the backend is safe.

### 12.3. Log enough for investigation without copying secrets

Audit logs can record the action, verified actor/tenant, object/version, quote reference, reason code, policy version, and command/correlation ID. If client timestamps need to be kept, name them to indicate they are unverified observed data.

Do not log access tokens, session IDs, full payloads, or `localStorage` dumps just to prove client state was tampered with. Limit size and read permissions for investigation data.

The Java skeletons and matrices in this lesson are design illustrations; they have not been run as a complete application.

## 13. Applied exercise

An SPA stores role, current tenant, order total, approval flag, and quote in `localStorage`. The frontend only enables the confirm button when `approvalCompleted = true`. After opening the page, the user's role is revoked, another tab edits the quantity, and the quote also expires. The user resends the old request using another tool with a smaller total.

Design:

1. Which fields are merely display/intent data and which facts require server evidence or sources?
2. What minimal inputs should the public confirm command accept, and where are actor/tenant obtained?
3. At what point before final side effects are state, content version, quote, deadline, and permissions checked?
4. What does the quote signature protect and what does it not protect on its own in this scenario?
5. What handling of stale tabs, conflicts, and lost responses preserves the content the user agreed to without duplicate execution?
6. At what layers do cookies, CORS, CSRF protection, and frontend validation help, and which invariants must the backend still uphold itself?
7. What records and tests prove the server does not trust flags or amounts concluded by the browser?

Not trusting browser state means maintaining the boundary between client intent and server decision authority. Data may be received, temporarily stored, or carry protected evidence, but may only create business side effects after its source, scope, validity, and relevant invariants have been verified.
