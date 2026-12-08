# Anonymous Visitor Actor

## 1. An anonymous visitor is a business actor

An **anonymous visitor actor** is a subject interacting with the application when the application has not authenticated them as a user account. In this lesson, the actor model describes the subjects participating in a business flow and the basis on which the system authorizes actions.

An anonymous visitor can browse products, search, create a cart, or place an order if policy allows. Therefore, "unauthenticated" is still a context that requires designed permissions, data scopes, and usage limits.

Three things must be distinguished:

- **Account unauthenticated:** the application lacks appropriate evidence to treat the request as belonging to an account.
- **Guest context present:** the server recognizes a session or limited access authority issued to a guest.
- **Real-world identity known:** a separate requirement that does not arise merely from having a cookie, IP, submitted email, or account.

A visitor may be a legitimate buyer, a scraping bot, someone probing IDs, or an automated process. Policy must not rely on the assumption that every visitor goes through the UI and uses features as intended.

This lesson belongs to the **Actor Model** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. After this lesson, you will be able to:

- Describe the permissions and limits of an anonymous visitor.
- Distinguish public data from private data protected by a guest context.
- Design permissions on carts, orders, and temporary guest resources.
- Preserve invariants across checkout, retries, expiration, and transition to a logged-in account.
- Build test cases for price tampering, owner swapping, resource hoarding, and step skipping.

## 2. What the system knows and does not know

### 2.1. Having no account does not mean having no state

A catalog view may not require creating a session. When a guest needs their own cart, the server can create a protected guest context.

| Context | What the system can know | What cannot be inferred |
|---|---|---|
| Visit without a session | Request, access channel, network info within trusted scope | That this is a single individual or a specific returning guest |
| Valid guest session | Request carries a credential of a server-issued guest session | That the person has an account, verified an email, or has access to other sessions |
| Email entered into a form | The caller wants to use that address as data | That they control the mailbox or own an account with that email |
| Contact verification challenge completed | Proof of channel control within the scope of the challenge | All permissions of an account or all orders with the same address |
| Valid capability for an order | Limited permissions granted by that token | Permission to read all orders or administrative permissions |

A **session credential** is a secret or proof that the server verifies to bind a request to an issued context. A **guest subject ID** is an internal identifier serving ownership. These two roles should be kept distinct in design and in logs.

If the system uses a random ID as a bearer credential, that value must be protected as a secret. It must not be simultaneously treated as "just a public ID" and have knowledge of the ID alone used to grant access.

### 2.2. One cookie does not equal one person

One person can clear cookies, open another browser, or use multiple devices. Multiple people can share one device or one IP address.

Therefore:

```text
Limits per guest session
do not automatically become
limits per real person.
```

Similarly, a User-Agent or device fingerprint is a limited signal and does not by itself prove ownership of a cart.

If network addresses are used in anti-abuse mechanisms, they must be taken from a trusted path and proxy configuration. Do not trust an arbitrary IP header sent by the client.

## 3. Designing guest permissions by action and object

### 3.1. Public policy must be explicitly defined

A route that does not require login still needs to specify which data is public, which objects can be acted upon, and which conditions must be satisfied.

Example for a store that allows guest checkout:

| Action | Guest may be allowed | Protection conditions |
|---|---|---|
| View product | Yes | Only published products and data fields in the corresponding store |
| View selling price | Yes | Effective price under public policy; do not expose cost price or drafts |
| Search | Yes | Query limits, pagination, and returned data bounds |
| Create cart | Yes | Server-issued guest context, appropriate resource limits |
| Edit cart | Yes, on own cart | Correct guest subject, store, and state |
| Apply promo code | Yes if the promotion allows | Backend checks eligibility, usage count, and scope; the code does not grant permission by itself |
| Hold inventory | Depends on policy | TTL, quotas, concurrency control, and participation conditions |
| Place order without account | Yes if supported | Valid cart, valid contents, duplicate submission prevention, and required confirmation steps |
| View guest order details | Possibly | Credential or verification flow sufficient for the specific order and specific action |
| Approve refund or edit internal price | Not a default guest permission | Requires a separate subject and authorization policy |

This table is an illustrative policy, not a requirement that every application allow placing orders or holding resources while unauthenticated.

Every granted permission should have a specific reason. The principles of deny-by-default and per-request authorization checks are presented in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 3.2. Public access and access to private resources differ

Two guests A and B are both allowed to view the same public product. However, that does not allow B to view A's shipping address, private promo code, or checkout contents.

All guest carts must not be represented with `ownerId = null` and then inferred that all unauthenticated requests share the same owner.

A model that can be used:

```text
Guest cart:
ownerKind = GUEST
ownerId   = guest context identifier verified by the server

Account cart:
ownerKind = ACCOUNT
ownerId   = authenticated account identifier
```

The owner kind helps prevent confusion between the two identity domains. Policy also needs to account for the store, organization, or relevant data scope.

### 3.3. A resource ID is a lookup address, not proof of authorization

Example:

```http
PATCH /carts/cart-842/items/item-7
Content-Type: application/json

{
  "quantity": 2,
  "ownerId": "guest-of-another-browser",
  "unitPrice": 1
}
```

The backend must derive the subject from the verified credential, check permissions on the cart, and compute the price from an authoritative source. It does not accept `ownerId` as authority to change ownership or use `unitPrice` as the accepted price.

An unpredictable UUID does not replace authorization checks. If the system intentionally uses a secret token as a capability, it must design and protect the token according to its role as a credential, rather than treating it merely as an object ID.

## 4. Invariants for guest flows

A specification can start with the following rules:

- **ANON-01 — Public scope:** guests only receive data published for the right store and context.
- **ANON-02 — Guest resource isolation:** each private cart or draft can only be acted upon by the appropriate subject or issued authority.
- **ANON-03 — Authoritative data:** the client must not decide the price, owner, balance, promo eligibility, or payment status.
- **ANON-04 — Hoarding limits:** creating a new session must not implicitly grant unlimited holds on scarce resources.
- **ANON-05 — Single business execution:** checkout retries do not create additional orders or charges outside policy.
- **ANON-06 — Grounded authority transfer:** logging in or entering an email does not automatically allow claiming arbitrary old carts and orders.
- **ANON-07 — No step skipping:** the guest must complete required conditions before the system issues the corresponding outcome.

Each rule needs an enforcement point and verification evidence. For example, ANON-02 applies to reading, editing, deleting, exporting, canceling, and extending, not just the cart view page.

## 5. Issuing a guest context and protecting credentials

### 5.1. Server-issued and server-verified

A server-side session design can operate as follows:

1. The guest reads public data without needing a dedicated session yet.
2. When private state is needed, the server creates a guest subject along with an unpredictable random credential.
3. The client sends the credential via the designed mechanism.
4. The server checks validity, expiration, revocation status, and scope.
5. The use case receives the verified subject ID, not the session secret as a business field.

Do not accept an arbitrary `guestId` in the body or URL as ownership authority. The client can send a valid credential, but the server decides which subject and permissions that credential maps to.

An appropriately implemented session or token mechanism should be used, with a cryptographic random source and a clear lifecycle policy. Do not treat a predictable string, timestamp, or email as a guest session credential.

### 5.2. Cookies are only part of the barrier

In a browser application using cookies, an illustrative configuration is:

```http
Set-Cookie: guest_session=<opaque-secret>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The value above is a placeholder, not a usable token. Cookie scope, SameSite, and lifetime need to be chosen based on the actual flow; do not widen `Domain` arbitrarily.

Credentials must travel over HTTPS. Cookie attributes help protect transport and browser access, but do not replace authorization, state checks, or XSS prevention.

Session lifetime, cart retention duration, and inventory hold TTL must be separated. A cart may remain stored after the credential expires, but that does not mean a request without a credential can read that cart again. Conversely, a still-valid session does not extend an inventory hold indefinitely.

### 5.3. Unauthenticated flows still require CSRF consideration

If the browser automatically sends cookies for cart-modifying operations, another site may attempt to cause the browser to send unintended requests. CSRF protection must not be skipped just because there is no account.

Choose an appropriate mechanism such as a CSRF token or request origin verification according to the deployment model. SameSite is part of the design, not a replacement for all checks. See the [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Do not use GET to perform business actions such as adding items, canceling orders, or consuming a single-use code. GET has safe semantics per [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#name-safe-methods), and may be invoked by link previewers or prefetchers.

If a credential is explicitly attached in a header rather than automatically sent via cookies, evaluate that model properly. CORS does not grant permission on a cart by itself, and a request using JSON does not prove the sender is authorized.

## 6. Java illustration: representing a guest explicitly

Do not use `userId = null` as the sole basis for all authorization decisions. The following Java 17 example distinguishes a visit without private context, a valid guest session, and an authenticated account.

Actor objects must be constructed by the server-side authentication/session layer after verifying credentials. Controllers must not deserialize them directly from a client-sent body.

```java
import java.util.Objects;
import java.util.UUID;

public final class CartAccessPolicy {
    private CartAccessPolicy() {
    }

    public sealed interface Actor
            permits Visitor, Guest, Member {
    }

    public record Visitor() implements Actor {
    }

    public record Guest(UUID subjectId) implements Actor {
        public Guest {
            Objects.requireNonNull(subjectId, "subjectId");
        }
    }

    public record Member(UUID accountId) implements Actor {
        public Member {
            Objects.requireNonNull(accountId, "accountId");
        }
    }

    public enum OwnerKind {
        GUEST, ACCOUNT
    }

    public enum CartState {
        OPEN, CHECKOUT_PENDING, ORDER_CREATED, MERGED, EXPIRED
    }

    public record CartSnapshot(
            UUID cartId,
            UUID storefrontId,
            OwnerKind ownerKind,
            UUID ownerId,
            CartState state,
            long version) {
    }

    public static boolean canEdit(
            Actor actor,
            CartSnapshot cart,
            UUID expectedStorefrontId) {

        if (!cart.storefrontId().equals(expectedStorefrontId)) {
            return false;
        }

        if (cart.state() != CartState.OPEN) {
            return false;
        }

        if (actor instanceof Guest guest) {
            return cart.ownerKind() == OwnerKind.GUEST
                    && cart.ownerId().equals(guest.subjectId());
        }

        if (actor instanceof Member member) {
            return cart.ownerKind() == OwnerKind.ACCOUNT
                    && cart.ownerId().equals(member.accountId());
        }

        return false;
    }
}
```

The example assumes the snapshot and its required fields have already been checked to be non-null. `expectedStorefrontId` is the store scope determined and accepted by the backend for the current flow.

The method expresses three decisions:

- A visit without a subject has no permission to edit a private cart.
- A guest session may only edit an open cart belonging to its own subject.
- An account may only edit a cart belonging to the account under the illustrative policy; other delegated permissions are not modeled here.

This is a check on a snapshot. On write, the repository must also guard the corresponding owner, state, and version so that concurrent changes do not cause a stale decision to be misapplied.

An in-memory `Guest` object is not proof if any layer is allowed to construct it freely from an arbitrary `guestId`. The value of the model comes from controlled actor construction paths and every entry point into a use case enforcing the policy.

For endpoints requiring an account, an invalid authentication credential must not silently downgrade to a guest and pass through a broader branch. For an expired guest cookie, the system may create a new context under public policy, but must not automatically reconnect old data using an ID from the request.

## 7. Guest checkout must still uphold business rules

### 7.1. Assumptions of the example

The illustrative store allows guests to create a cart and place an order without an account. However:

- The guest subject must have permission on the cart.
- The backend validates active products, quantities, and promotion conditions.
- Prices are determined from authoritative data or a valid quote accepted by the system.
- Resources are confirmed only according to inventory policy.
- Each logical checkout creates at most one order under the contract.
- Successful payment is recorded only from appropriately verified evidence.
- Contact information is processed as required by the flow; it does not implicitly become an account identity.

Another store may require contact verification or login before placing an order. Those steps must be backend conditions, not merely UI screens.

### 7.2. Cart state and authentication state are two different dimensions

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CHECKOUT_PENDING: Accepted to start checkout
    CHECKOUT_PENDING --> ORDER_CREATED: Order created successfully
    CHECKOUT_PENDING --> OPEN: Checkout canceled per conditions
    OPEN --> MERGED: Merged into account with valid basis
    OPEN --> EXPIRED: Ended per policy
```

`ORDER_CREATED` does not mean paid or delivered. Orders have their own lifecycle.

Logging in does not automatically return a `CHECKOUT_PENDING` cart to `OPEN`. Allowing arbitrary state transitions to merge could reopen a cart that already created an order or replay promotions.

### 7.3. Do not trust decision fields from the client

A payload such as the following is not business evidence:

```json
{
  "cartId": "cart-842",
  "guestId": "guest-17",
  "totalVnd": 1,
  "emailVerified": true,
  "stockReserved": true,
  "paymentStatus": "PAID"
}
```

The backend must load the cart within the verified permission scope, compute or validate prices, and look up contact verification, reservation, and payment evidence from authoritative sources.

If the API accepts an expected total amount to detect changes, that is comparison data. A mismatch may lead to requesting re-confirmation, not making the client's price the amount to charge.

Legacy endpoints, mobile APIs, and checkout continuation jobs must also go through the same appropriate barriers.

### 7.4. Transactions and idempotency

A local flow can coordinate:

1. Check the actor, cart permissions, CSRF protection if applicable, and input conditions.
2. Claim processing ownership of the idempotency key scoped to the store, guest subject, and action.
3. Load and guard the open cart version; check contents and current policy.
4. Check or create the resource hold without duplicating an existing reservation.
5. Create the order with a snapshot of accepted contents and a stable checkout identifier.
6. Transition the cart state, store the idempotency result, and record necessary event intents.
7. Commit the data residing in the same transaction.

The same key with changed contents must be detected. Two concurrent requests must not both create orders before the idempotency record exists.

A new key must not allow creating another order from an already converted cart. Therefore, a constraint on the cart or checkout operation is needed alongside request deduplication.

If calling an external payment provider, the database transaction does not automatically cover the charge. A stable payment identifier, retry handling, and reconciliation when the outcome is unknown are needed.

If the guest session expires while the response is lost, do not rely solely on the idempotency key to return private data to anyone who knows the key. An appropriate recovery policy or access proof is needed.

## 8. Limiting abuse when identity is weak

### 8.1. Creating a new session is a cheap operation

If every guest session receives a promotion or holds a seat, an abuser can create many sessions. Protecting per subject is necessary for consistency, but insufficient to enforce a "once per person" limit.

Assets and quantities that need limits must be identified:

| Asset or flow | Limits that may be needed |
|---|---|
| Session and cart creation | Creation rate, object count, size, and retention duration |
| Resource-intensive search | Complexity, pagination, rate, and processing budget |
| Inventory or slot holds | Total active holds, TTL, extensions, and eligibility conditions |
| Promo codes | Campaign scope, total quota, subject conditions |
| Sending email or SMS | Count per destination, time window, total budget, and request evidence |
| Creating unpaid orders | Count and cost the system must sustain |
| Order lookup | Attempt count, data scope, and authorization verification |

Aggregate quotas must be updated atomically when multiple requests contend. Do not merely read the current count and simultaneously accept more.

### 8.2. Combining signals and business conditions

Session scope, target resource, network, contact channel, behavior, and system-wide budget can be combined. Do not treat a single signal as a certain identity.

For high-value or scarce resources, policy may require an additional verification step or restrict guest privileges. Adding a step must be tied to a specific goal and enforced on the backend.

CAPTCHA can help reduce some automated behavior, but it does not establish cart ownership, grant approval authority, or protect inventory atomicity. If using a challenge result, the server must still verify scope and validity per the deployment mechanism.

OWASP API6 emphasizes identifying sensitive flows and the business harm from excessive use. See [Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

### 8.3. Restricting information enumeration

A public route should not return the entire internal object. Returning a projection containing only published fields helps avoid exposing account data, cost prices, draft states, or operational details.

For lookups of orders or private resources, choose responses that limit existence disclosure while controlling attempt rates. Do not return addresses, phone numbers, or order lists simply because the caller entered a matching email.

Uniform error responses do not replace object-level authorization. Even if the API always returns the same error code, the backend must still ensure no unauthorized side effects occur.

## 9. From guest to account: authority transfer must be grounded

### 9.1. Login and cart merge are two separate decisions

Login establishes the account context according to the authentication mechanism. Cart merge is a business operation that transfers or combines data. The two need to coordinate, but login should not be treated as an order to claim every cart listed by the client.

Dangerous example:

```text
Login succeeds.
Receive sourceCartId from body.
Change owner of sourceCartId to the newly logged-in account.
```

Without proving ownership of the source cart, a user can claim someone else's cart. Their successful login does not fix that omission.

### 9.2. What must be verified during merge

A safe flow for the lesson's model requires:

1. Obtain the target account from the verified authentication context.
2. Identify the source guest subject via a valid credential and a server-protected handoff context.
3. Check permissions on the source cart and permission to edit the target cart.
4. Only merge permitted states; do not reopen an in-progress checkout or an already created order.
5. Apply quantity, price, promotion, and resource rules after combining.
6. Record the merge result once, mark the source as finished, and store the necessary conversion link.
7. Prevent the old credential from being used to access account data.

Do not accept a session ID supplied by a URL or form and elevate it. Session fixation can allow a party who knew the credential beforehand to keep controlling the context after the victim logs in.

Rotate the session ID when privilege levels change and protect the relationship between pre- and post-authentication state. See the [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

Identifying the source guest subject must be a controlled part of the login/merge flow, not an arbitrary lookup by `guestId` after login.

### 9.3. Data merging also has invariants

If both carts contain the same SKU, summing quantities may exceed purchase limits. If both carts carry promotions that cannot be combined, keeping all of them may produce an unauthorized discount.

The following must be decided clearly:

- How quantities are combined and how exceeding limits is handled.
- Whether any prices or quotes are re-applied.
- Promotion eligibility after the subject changes.
- How reservations are kept or transferred without double-holding.
- What happens if one cart is in checkout or was just modified.
- How to respond when user confirmation of the new contents is required.

A local transaction can protect the source cart version, target cart version, related changes, and the `MERGED` state. If multiple systems are involved, corresponding states and recovery handling must exist; do not assume the session store and business database share a single transaction.

Merging the same source cart again must not add quantities a second time. A stable conversion identifier and a constraint that the source is consumed only once are required.

### 9.4. Late-arriving requests must be properly restricted

An old tab may still be sending cart edits while another tab logs in and merges. If authorization is checked first and then written without checking version/state, the stale request can add items to an already converted source.

The write barrier must reflect that the source is `MERGED` and can no longer be edited as before. Changing the cookie in the browser alone is not enough to stop a request that has already reached the server.

In the illustrative model, the guest credential participating in the merge is revoked after appropriate processing; it does not become an account credential. If the system continues keeping a guest context for another purpose, the remaining scope must also be clearly defined.

Login can succeed while cart merge requires conflict resolution. That situation should not be hidden by silently changing the owner, resetting state, or skipping contents that require confirmation.

### 9.5. Do not claim old orders solely by entered email

The contact email of a guest checkout is business data. All orders with the same email string must not be automatically attached to an account simply because the client submitted that email.

Even with contact channel verification, the order-claiming policy must determine sufficient proof for the specific order, the risk of address control changes, and the scope of accessible information. Merging a cart does not automatically grant access to entire order histories or refunds.

After transitioning from guest to account, retries of an old checkout must still preserve the business identifier and valid permission relationship. Merely changing the idempotency key scope from guest to account can inadvertently allow re-creating the operation if constraints on the cart or checkout operation are missing.

## 10. Order lookup and limited guest permissions

An application may allow a guest to view an order using a capability: a credential granting narrow permissions for a specific resource and action.

An example scope might be:

```text
Object: order-842
Action: view order summary
Scope: corresponding store
Validity: per server-checked expiration and state
Other permissions: not implicitly inferred
```

Knowing an order number and email is not necessarily sufficient proof. Order numbers can be public on receipts or guessed; emails can be learned from other sources.

A capability must be unpredictable or protected by an appropriate protocol, have a clear scope, support expiration/revocation by design, and undergo server-side state checks. Permission to read a summary does not implicitly grant changing the address, canceling, downloading all documents, or requesting a refund.

If using a link containing a secret, control exposure risks via logs, history, referrer, or link sharing. Do not log raw secrets to analytics systems. A design may exchange the token for a narrow context and continue the flow per policy.

For state-changing actions, a page opened from a link should lead the user to an appropriate confirmation step rather than executing directly via GET. Link scanners should not accidentally cancel an order or consume a single-use mutation authority.

Single-use authority must be consumed atomically when the action is actually accepted. Read permissions may have a different reuse policy; the same rule does not need to apply to every type of capability.

## 11. Private data, caching, and guest resource lifecycle

### 11.1. Guest data can still be sensitive

Carts, shipping addresses, emails, phone numbers, and checkout details can be private even before being tied to an account. Do not log entire requests merely because the actor is anonymous.

Investigative logs may include:

- Actor type and internal subject ID or appropriate correlation ID.
- Store, resource ID, action, and decision outcome.
- `operationId`, `requestId`, version, and state transitions.
- Denial or conflict reason codes.

Do not log raw session tokens, capability secrets, OTPs, or secret payment data. A subject ID used in audit should not simultaneously serve as a secret credential.

Session trails help reconstruct a sequence of actions within the limits of available evidence. They do not by themselves prove that a real individual performed every request.

### 11.2. Do not shared-cache private responses

An endpoint `/cart/current` has the same URL for many guests but returns different data. If a shared cache keys solely by URL, guest B may receive A's response even when the origin policy is correct.

Distinguish public responses from private responses. For sensitive cart or checkout data, an appropriate choice may be:

```http
Cache-Control: no-store
```

Application, reverse proxy, and CDN configurations must be consistent with that choice. Having `Set-Cookie` alone is not a basis for assuming every layer will avoid caching the response.

`no-store` semantics and caching rules are described in [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html). Cache headers are a data distribution barrier, not a replacement for authorization checks.

### 11.3. Data cleanup must not lose business obligations

Creating many empty carts can incur storage costs. Appropriate limits and expiration processes are needed, but links required to handle late payments or active reservations must not be arbitrarily deleted.

Session expiration, cart cleanup, and reservation expiration are different events. If policy requires releasing resources upon termination, it must be executed once via a stateful process; deleting a cookie does not automatically return inventory.

Data that must be retained for created orders has its own lifecycle. Deleting a source cart must not lose the checkout identifier, authorization evidence, or the ability to handle a late-arriving payment outcome.

## 12. Representative abuse scenarios

| Scenario | False assumption | Required barrier |
|---|---|---|
| Changing cart ID to another guest's cart | Unauthenticated means all carts are public | Subject and per-cart authorization |
| Sending owner ID in body | The client gets to decide who it is | Actor from verified credential |
| Modifying price or verified flags | Valid JSON types are enough | Authoritative data on the backend |
| Clearing cookies to claim a "per-person" promo | One session equals one person | Subject definition adequate for policy and multi-scope limits |
| Hoarding inventory across many sessions | One small reservation is harmless | Total quotas, expiration, and eligibility conditions |
| Using old guest session after login | Just attach account ID to current session | Credential rotation and grounded authority transfer |
| Merging the same cart twice | Callbacks or retries happen only once | Single-consumption source and idempotent merge |
| Using order-view token to cancel order | Access to an object implies all actions | Action-scoped capability |
| Calling API directly after skipping verification screen | UI is a mandatory step | Backend state machine and guards |
| Loading cart response from shared cache | Unauthenticated means public response | Cache policy matching privacy sensitivity |

Each row reflects a specific rule. This entire class of issues cannot be fixed simply by making users click a CAPTCHA or adding a header check at the gateway.

## 13. Guest actor test matrix

| Scenario | Business expectation |
|---|---|
| Sessionless visitor views published product | Receives exact public projection |
| Visitor tries reading draft product by ID | Receives no out-of-policy data |
| Create cart with valid guest credential | Cart bound to correct subject and store |
| Two guests A/B access each other's cart | Blocked on all private actions, not just reads |
| Client sets guest ID or account ID itself | Does not change authoritative actor |
| Guest and account carts have colliding ID values across domains | Owners are not confused |
| Send forged price, promo eligibility, or payment status | Does not affect decisions from authoritative sources |
| Guest cookie expired while cart ID is still valid | Does not restore access via ID alone |
| State-changing request from disallowed origin in cookie model | Blocked per CSRF design |
| Checkout retry with same key | No extra orders, holds, or charges outside policy |
| Two new keys check out the same cart version | Cart/checkout operation constraints still hold |
| Multiple guest sessions contend for shared resource quota | Shared quota and atomicity still hold |
| Log in and merge a cart not belonging to source guest | Does not claim that cart |
| Duplicate or concurrent merge callbacks | Does not double quantities or re-apply promotions |
| Stale tab edits just-merged cart | Blocked by current state/version and permissions |
| Use pre-login guest credential to read account cart | Not granted account permissions |
| Enter another person's email to look up order | Receives no private data from email alone |
| Summary-view-only token used to cancel or edit order | Blocked by action scope |
| Store A token used with store B resource | Does not cross scope |
| Shared cache serves same URL to two guests | Private responses are not mixed |
| Cart cleanup coincides with late payment processing | Does not lose business references or re-create operation |

Tests must observe permissions, state, order count, reservations, charges, and emitted events. An HTTP 403 does not prove safety if the backend caused side effects before rejecting.

Unit tests can verify policy and state. Integration tests must confirm actor construction paths, object-level permissions, conditional updates, and idempotency. Browser or realistic flow tests help evaluate cookies, CSRF, session transitions, and caching.

## 14. Specification template for a public feature

When opening a feature to guests, specify:

1. **What guests can do:** public reads, editing private resources, or initiating transactions?
2. **What proof is required:** no session, guest session, contact verification, or capability?
3. **Object scope:** store, cart, order, resources, and granted actions.
4. **Authoritative data:** where prices, promo eligibility, state, and owner come from.
5. **Usage limits:** per request, per session, target resource, and shared budget.
6. **Lifecycle:** expiration, retries, account merge, and credential revocation.
7. **Atomicity:** which operations must commit together and which object prevents duplicate execution.
8. **Returned data:** public fields, private fields, and caching policy.
9. **Verification evidence:** which state, counts, and side effects prove the rule holds.

For example: "guests can edit carts" must be made concrete as "a valid guest subject only edits an open cart belonging to itself in the corresponding store; prices and promotions are verified by the backend; checkout and cart merge use stable identifiers; old guest credentials do not grant account permissions."

## 15. References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — least privilege, deny-by-default, and per-request checks.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session credentials, cookie protection, and rotating sessions on privilege level changes.
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — protecting state-changing browser requests.
- [OWASP API6:2023 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/) — abuse of sensitive flows.
- [RFC 9110, Section 9.2.1: Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-safe-methods) — safe method semantics.
- [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) — controlling response storage and reuse.

The guest checkout permissions, states, and Java classes in this lesson are illustrative. When implementing, replace them with the guest policy, data relationships, and authentication/session mechanisms of your specific system.
