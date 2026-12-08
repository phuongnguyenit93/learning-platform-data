# Browser to application boundary

## 1. The boundary appears when an intent becomes a request sent to the server

In the **Trust Boundaries** chapter of the **Business Logic Security** module, a **trust boundary** is where data or authority crosses between components that have different levels of control and different assumptions.

The browser displays products, receives selections, and sends requests. The server-side application is responsible for deciding whether a request is allowed to create a business effect. When a request moves from the browser into the application, user-supplied data must be verified before it becomes the basis for prices, entitlements, state, or access rights.

This remains true even when:

- The user is already logged in.
- The page is loaded over HTTPS.
- The UI is built by the application development team itself.
- The request is sent from a button with client-side validation.
- The value lives in a hidden input, local storage, or a frontend-generated header.
- The API is only called in a pre-designed screen sequence.

A user can call the API using a different client, modify client-controlled data, replay requests, or change the order of operations. Therefore, UI-level flow and checks must be translated into server-enforceable conditions.

After this lesson, you should be able to:

- Identify the facts crossing the browser–application boundary and their level of authority.
- Distinguish between syntax validation, authentication, authorization, business rules, and consistency mechanisms.
- Prevent clients from setting prices, choosing subjects, bypassing approvals, or deciding state.
- Design commands, quotes, and checkout workflows with explicit bindings.
- Test directly at the API, including retries and concurrent requests.

## 2. The server receives proposals; authority depends on each field

The basic flow can be viewed as follows:

~~~mermaid
flowchart LR
    subgraph CLIENT[Client side]
        UI[UI and JavaScript]
        STORE[Client-side stored data]
        REQUEST[Constructed request]
        UI --> REQUEST
        STORE --> REQUEST
    end
    subgraph APP[Authoritative application side]
        ENTRY[Ingestion and authentication]
        AUTHZ[Actor and object checks]
        RULES[Business rule evaluation]
        COMMIT[Consistent commit]
        ENTRY --> AUTHZ
        AUTHZ --> RULES
        RULES --> COMMIT
    end
    REQUEST -->|Trust boundary| ENTRY
~~~

The server does not have to reject every value from the client. Customers need to pick products, enter addresses, and propose quantities. The issue is **whether a field is treated as a preference/proposal or as authoritative truth**.

| Data received from browser | What can it mean? | What the server must determine |
| --- | --- | --- |
| Product ID | Proposal to buy that product | Does the product exist, is it sold in the tenant, and is it eligible? |
| Quantity | Quantity the customer wants to buy | Is it positive, within limits, and still available to allocate? |
| Promotion code | Proposal to apply a campaign | Is it valid for the subject, timeframe, scope, and quota? |
| Shipping address | Selection or user-entered data | Is the caller allowed to use the saved address, and what are the shipping terms? |
| Total amount | Value displayed or expected by frontend | Where is the authoritative total calculated or locked? |
| Order, record, or payment ID | Object the user wants to act on | Does it match the tenant, relationship, and allowed action? |
| Desired state | Intent to perform a step | Is the state transition valid and are its preconditions met? |
| Client-side timestamp | Information for UI interaction | What is the authoritative clock used to evaluate expiration? |
| Idempotency key | Identifies a retry intent per the API contract | What are the corresponding scope, fingerprint, and business constraints? |

A request with valid JSON does not prove that the values have valid meaning. A request actively sent by the user themselves also does not prove they have the authority to produce every outcome described in it.

### 2.1. HTTPS protects the transport within its scope

HTTPS protects data in transit and authenticates the peer under the TLS model. The user still controls the selections and data that their client sends.

If a client sends `unitPrice=1` over a valid HTTPS connection, the protected connection does not turn `1` into a selling price accepted by the business. The application must still calculate or verify the price from an authoritative source.

### 2.2. Tokens and cookies must be interpreted after verification

A server-issued cookie or token may contain protected information. The server must verify its validity, context, expiration, and corresponding conditions before using that information.

We should not treat every byte coming from the browser as tamperable while still remaining cryptographically valid. Conversely, nor should a valid token be treated as a blanket license for every business operation:

- A token may be reused in an unintended scope if the application omits object-level checks.
- Permissions or relationships may have changed under current policy.
- An identity authentication token does not by itself validate prices, budgets, or order state.
- Signed data still needs to match the subject, tenant, purpose, and usage conditions.

The validity of a piece of evidence only carries meaning within the scope of what that evidence actually proves.

## 3. What the UI cannot guarantee on behalf of the server

### 3.1. Hiding, locking, or disabling controls

Hiding an "approve" button, making an input read-only, or disabling a payment button helps guide interaction. A caller can still send requests to the endpoint if they know the protocol.

For example, the cancel-order button disappearing after shipping starts does not guarantee the cancel endpoint checks order state. That condition must exist in the server-side business operation.

Do not put secrets, privileged thresholds, or shared credentials in JavaScript and rely on users rarely reading code to protect them.

### 3.2. Frontend-only data validation

The frontend can prevent negative quantities or display errors early. The server still needs to validate data types, value ranges, lengths, and related rules.

Furthermore, "positive quantity" is not enough. The quantity may exceed product limits, promotion budgets, or the remaining returnable quantity from the original transaction.

Valid choices in the UI are typically a snapshot at a point in time. By the time the user submits the request, the product, state, or permissions may have changed.

### 3.3. Screen sequence

A wizard has the steps:

~~~text
Enter info -> Review -> Confirm -> Execute
~~~

If the execution endpoint only requires `confirmed=true`, a caller can skip all preceding steps.

The server must know what decision the review step produced, for which object and content, and whether it is still valid. When material data changes after approval, the old decision must not automatically apply to the new content.

### 3.4. Browser-stored data

Local storage, session storage, application state, and form data can be used for user experience. They do not by themselves become the source of truth for balances, ownership, or paid status.

Even data originally sent by the server, when sent back by the client, requires an appropriate verification or reconciliation mechanism. One cannot infer "the server previously issued this value" merely because a field looks like an earlier response.

A signed field or quote token can help bind content, but requires careful scope design and replay protection; a later section analyzes this.

## 4. Running example: checkout with client-selected data

Consider cart CART-42 belonging to customer C42 in tenant T1:

| Component | Server-determined value |
| --- | ---: |
| Product P1, price 250,000 VND, quantity 2 | 500,000 VND |
| Eligible discount | -50,000 VND |
| Shipping fee per locked terms | +30,000 VND |
| Total payable | 480,000 VND |

A request is dangerous if the application directly trusts the following fields:

~~~json
{
  "cartId": "CART-42",
  "customerId": "C99",
  "unitPrice": 1,
  "discountAmount": 500000,
  "totalAmount": 2,
  "paymentStatus": "PAID",
  "approved": true
}
~~~

These fields represent multiple kinds of boundary violations:

- Selecting a different customer instead of using the verified context.
- Choosing prices and discount entitlements.
- Self-asserting that payment has been completed.
- Self-granting an approval decision.

Not every API with a monetary field is wrong. A payment API might accept an expected amount for comparison, or a staff API might allow proposing an adjustment. What matters is that the server enforces proper authority and does not take that number as the final decision merely because the request is well-formed.

### 4.1. Client-intent command

A checkout command might look like:

~~~json
{
  "cartId": "CART-42",
  "expectedCartRevision": 8,
  "quoteId": "Q9",
  "shippingAddressId": "ADDR-7",
  "idempotencyKey": "one-key-for-this-checkout-intent"
}
~~~

Where:

- The effective actor and tenant come from the authentication context and verified relationships.
- `quoteId` references a server-issued quote.
- The address must have a permitted usage relationship and match the quote terms.
- The revision is a condition to detect whether the cart has changed.
- The idempotency key supports recognizing retries, not granting payment authority.

The server may choose to recalculate all prices at checkout instead of issuing a prior quote. Both designs require a clear policy on when prices are locked, changes to terms, and how to respond when the price is no longer valid.

## 5. Verification layers needed at the ingestion point

A processing flow can be organized into the following layers. Exact ordering depends on architecture, but a required layer must not be skipped just because another layer succeeded.

| Layer | Question to answer | Example bug if omitted |
| --- | --- | --- |
| Structure and domain | Does the request match the schema, size limits, and value types? | Negative quantity, oversized string, or overflowing number |
| Authentication | Who is the caller according to accepted evidence? | Spoofing via self-declared header |
| Actor context | Which tenant and customer profile is the caller acting within? | Selecting an unrelated tenant or subject |
| Object-level authorization | Is the caller allowed to perform the action on the specific object? | Viewing or checking out someone else's cart |
| Cross-object relationships | Do the IDs belong together in a valid business combination? | Using a quote from another cart or an unauthorized address |
| Rules and state | Do values, entitlements, and current step permit the action? | Using an expired code or bypassing approval |
| Write consistency | Do conditions still hold under concurrency and retries? | Two orders simultaneously consuming a single-use promotion |
| Response | Does the result accurately describe the completed effect? | Reporting paid when only a payment order was created |

### 5.1. Validation must match business semantics

For monetary amounts, currency and unit must be explicit, using integers in minor units or exact decimals per policy. Do not use floating-point numbers for financial decisions.

For quantities, beyond positive values there are limits by product, order, subject, or inventory. For IDs, valid formatting only suffices for intake; access rights must still be checked.

For attributes with multiple representations, normalize consistently before evaluation and fingerprinting. Avoid letting different layers interpret decimals, null values, duplicate fields, or data types differently.

Request size limits and processing cost also carry business significance: a request with thousands of line items might be valid JSON yet exceed processing capacity or policy.

### 5.2. Avoid updating entities directly from the request

If the entire body is bound into an order entity, a client can accidentally or intentionally send extra privileged fields. This is commonly described as the risk of assigning attributes beyond the intended scope.

Action-specific commands help limit the input surface. How unsupported fields are handled must be configured deliberately: reject or ignore per contract, while ensuring they do not pass through another mapping path and get written to the entity.

An allowlist of fields does not by itself guarantee business correctness. For instance, `shippingAddressId` is a valid field yet must still belong to the right subject and meet shipping conditions.

### 5.3. Headers also require a trusted source

An application must not trust a header like `X-User-Id` merely because its name looks internal. If a gateway authenticates and attaches identity for the backend, the path between them must be protected, client-supplied headers must be handled, and paths bypassing the gateway must be blocked.

Similarly, a tenant header is only an input preference until membership is verified. Network address information through proxies is also only meaningful under a trusted proxy configuration model and does not by itself prove identity or ownership.

A multi-hop boundary must clearly define which component is permitted to emit each fact and what evidence the backend uses to trust that component.

## 6. Server-issued quotes: binding content and scope

A quote is a way to lock transaction terms for the customer to review and confirm. In the example, Q9 may contain or reference:

~~~text
quoteId: Q9
tenant: T1
customer: C42
cartId: CART-42
cartContentRevision: 8
shippingAddressId: ADDR-7
shippingAddressRevision: 3
currency: VND
itemsSubtotal: 500000
discount: 50000
shippingFee: 30000
total: 480000
pricingPolicyVersion: a specific version
validUntil: timestamp per server policy
usage: single checkout within defined scope
~~~

This is authoritative data stored or protected by design. The browser can display it, but must not arbitrarily alter its contents and ask the server to treat it as Q9.

### 6.1. The quote must match the current object

At checkout, check:

- Correct tenant and customer or permitted relationship.
- Correct cart and content revision affecting pricing.
- Correct address or relevant shipping condition snapshot.
- Matching currency and product conditions.
- Still valid at the defined evaluation time.
- Not revoked or used outside the permitted scope.

If quantity, product, shipping terms, or promotions change, the old quote may no longer apply. Policy must define which changed fields require a new quote.

If market prices change after issuance, the system can honor the quote within its validity window or require recalculation per published policy. Do not let the result depend randomly on whether a service reads an old or new price cache.

### 6.2. A quote does not automatically reserve all resources

Holding a price does not mean inventory or promotion uses are reserved. If the quote does not include reserving those entitlements, checkout must claim them atomically at the authoritative source.

If there is a hold or reservation token, check that it belongs to the right transaction, is still valid, and has not been used beyond its limit. Do not grant extra entitlements just because the customer re-sends an old readable token.

### 6.3. Signed quotes or tokens only solve part of the problem

Signed data or a MAC can replace part of state lookup. The secret key must remain within the server-controlled boundary; putting a shared key in the frontend defeats the protection.

The receiver must verify both content and scope: subject, tenant, cart, revision, currency, expiration, and intended purpose. A plain hash of client-constructed JSON does not prove it is a server-issued quote.

A valid token can still be replayed. Consumption state, uniqueness, or appropriate budgets are needed if the token grants a limited entitlement. A signature does not reserve inventory on its own and does not replace idempotency.

## 7. Java illustration: checkout via a scoped command

The following snippet is **architectural skeleton code**, not a standalone runnable application. It illustrates a model where related data participates in a local transaction. If inventory or promotions live in another service, a separate reserve-and-confirm protocol is required; one must not assume this transaction spans network calls.

~~~java
record CheckoutCommand(
        String cartId,
        long expectedCartRevision,
        String quoteId,
        String shippingAddressId,
        String idempotencyKey) {}

record CheckoutReceipt(
        String orderId,
        String status) {}

public CheckoutReceipt checkout(
        CustomerActor actor,
        CheckoutCommand command) {

    validateCommand(command);

    return transactions.required(() -> {
        var cart = carts.lockByTenantAndCustomer(
                actor.tenantId(),
                actor.customerId(),
                command.cartId());

        permissions.requireCurrentCheckoutCapability(actor, cart);

        var scope = new IdempotencyScope(
                actor.tenantId(),
                actor.subjectId(),
                actor.customerId(),
                "CHECKOUT");

        var fingerprint = fingerprints.forCheckout(command);
        var replay = idempotency.claimOrReplay(
                scope, command.idempotencyKey(), fingerprint);

        if (replay.isPresent()) {
            return replay.get();
        }

        cart.requireOpen();
        cart.requireContentRevision(command.expectedCartRevision());

        var quote = quotes.lockIssuedQuote(
                actor.tenantId(), command.quoteId());
        var address = addresses.lockUsableCustomerAddress(
                actor, command.shippingAddressId());

        quote.requireUsableFor(
                actor, cart, address, serverClock.instant());

        benefits.reserveForCheckout(actor, cart, quote);
        inventory.reserveAllForCheckout(cart, quote);

        var order = orders.createUniqueForCheckout(
                cart.checkoutCycleId(),
                actor.customerId(),
                quote.amounts(),
                address.snapshot());

        quote.markConsumedBy(order.id());
        cart.markCheckedOut(order.id());
        quotes.save(quote);
        carts.save(cart);
        outbox.appendOrderAwaitingPayment(order.id());

        var result = new CheckoutReceipt(
                order.id(), "AWAITING_PAYMENT");

        idempotency.complete(scope, command.idempotencyKey(), result);
        return result;
    });
}
~~~

Key contracts of the skeleton code:

1. `CustomerActor` is constructed from authentication and verified relationships. It is not taken directly from JSON.
2. The cart repository scopes by tenant and customer and locks the right data. All paths modifying the cart must use compatible concurrency control.
3. Checking permissions before replay ensures the actor is authorized to read the result. Preconditions for creating a new checkout, such as the cart being open, are checked after replay so a retry does not fail merely because the first attempt closed the cart.
4. `claimOrReplay` uses storage with a unique constraint, verifies the fingerprint, and handles concurrency. A request key does not grant arbitrary permission to read someone else's result.
5. `requireUsableFor` matches the quote against the actor, cart, content, and valid address. The address snapshot used for the order must not change later simply because the address profile is updated.
6. Reserving promotions and inventory are atomic operations on shared budgets or quantities. Failure at any step must roll back related local changes.
7. `checkoutCycleId` is a stable business identifier for a single checkout cycle of the cart. Together with state and uniqueness constraints, it prevents a new request key from creating another order from the same checkout right.
8. Amounts in `quote.amounts()` are locked by the server with explicit units and rounding rules; they must not be replaced by a client-submitted total.
9. The order, reservations, quote consumption state, outbox, and idempotency result commit or roll back together in this model.
10. The `AWAITING_PAYMENT` result only confirms creation of an order awaiting payment. It does not confirm funds have been collected.

If two requests creating the same idempotency record cause a conflict that aborts the transaction, the orchestration layer must terminate that transaction before re-reading or retrying. Do not continue using a failed transaction.

The skeleton does not implement payment initiation, result handling, or reservation release. Those flows must protect state and prevent duplicate effects according to their own contracts.

## 8. Concurrency and retries bypass what the UI sees

### 8.1. Disabling buttons does not prevent parallel requests

A user can open two tabs, a client can retry after a lost response, or two devices can send requests close together. Another job can also modify the cart or consume a promotion during checkout.

Therefore, checking and claiming the right to change state must be tied to a consistency mechanism. Simply wrapping code in a default transaction does not prove invariants are preserved if transactions still read the same stale state.

When locking multiple records, use a consistent lock ordering to reduce deadlocks. If using optimistic locking or isolation levels that can report conflicts, bounded retries must preserve the original semantics and not create extra effects.

### 8.2. Idempotency requires scope and fingerprint

Same key, scope, and content: return the stored result or in-progress status per contract.

Same key but different cart, quote, or address with business significance: treat as a conflict, do not silently return an old result for new content.

Changing the key does not grant additional inventory, promotion uses, or checkout rights. Business uniqueness and overall budgets are needed alongside idempotency.

If results are cached at a layer close to the browser or gateway, cache keys and policies must prevent returning another actor's data. Short-lived idempotency caches also do not replace longer-lived constraints where entitlements are created.

## 9. Payment results passing through the browser must be verified

After paying externally, the browser may return to the application via a URL containing a transaction ID or display status.

Do not update to `PAID` merely upon receiving:

~~~text
/checkout/return?orderId=O810&status=success
~~~

The application needs an authoritative result per the payment contract: a verified response, a checked event, or an appropriate status query. At the same time, reconcile the correct order, payee, amount, currency, and recorded effect.

A properly authenticated callback carrying data that does not match the transaction must still not automatically complete the order. A duplicate event arriving must also not credit funds or fulfill goods twice.

The return page can show "verifying" and call a server-managed status-reading API. The UI state should reflect what the system knows, rather than fabricating financial truth.

If the provider executed the operation but the application lost the response, keep a stable command ID and reconcile per contract. A local transaction cannot undo an external effect merely by rolling back.

## 10. Browser protection mechanisms address different layers

Web-layer technical mechanisms are essential, but each has its own scope.

| Mechanism | What it helps protect | What must still be checked in business logic |
| --- | --- | --- |
| HTTPS | Transport and peer authentication under TLS | Prices, permissions, state, budgets |
| Session or token auth | Identity per the chosen mechanism | Permissions on each object and action |
| CORS | Cross-origin resource access rules in browsers | Non-browser callers and business permissions |
| CSRF protection | Limits forged requests relying on automatically sent credentials | Abusive requests intentionally crafted by the user themselves |
| XSS mitigation | Limits unwanted script execution in page context | Server-side invariants for any validly authenticated request |
| Input validation | Structure, value domains, and declared limits | Object relationships, total entitlements, and concurrency |

### 10.1. CORS is not a list of users allowed to perform business actions

CORS is enforced by the browser under the origin model. It does not prevent a non-browser client from calling the API and does not replace authentication or authorization.

Some types of requests can be sent even when scripts are not allowed to read the response. Therefore, CORS configuration should not be treated as the sole defense for operations using session cookies.

The `Origin` header can be useful within a request-origin checking policy. It still does not prove the caller owns the cart or is entitled to set transaction prices. Non-browser clients are not subject to the same browser origin enforcement.

### 10.2. CSRF and abuse by the account owner are two different scenarios

If credentials are automatically sent by the browser, another site may try to make the browser issue unwanted requests. The application needs appropriate CSRF protection, such as tokens and origin checks per architecture, along with corresponding cookie configuration.

Do not use read requests like GET to create business effects contrary to their semantics. Cookie attribute configuration must consider how the application operates across sites; do not assume a single setting solves every scenario.

Even when a request properly passes CSRF checks, the customer themselves can still send wrong prices or repeated requests. Authorization, pricing, state, and uniqueness checks from earlier sections are still required.

### 10.3. XSS affects the boundary but is no reason to skip server checks

Code running in the page context can act within the permissions available to the page and current session. XSS mitigation protects users and the browser context.

Server-side checks are still required to bound business impact: code able to run on the page must not automatically turn into permission to approve refunds or choose prices. An application should also not treat every same-origin request as an approved business decision.

## 11. Responses returning to the browser must also have accurate meaning

### 11.1. UI-supporting data is only point-in-time information

A response may contain:

~~~json
{
  "orderId": "O810",
  "state": "CONFIRMED",
  "canRequestCancellation": true
}
~~~

The frontend uses this information to display the cancel button. When the cancel request arrives, the server must still check permissions and current state. A worker may have started shipping after the response was generated.

Do not let the client send back `canRequestCancellation=true` and treat it as evidence. If you genuinely want to issue a deferred capability, a decision mechanism with clear bindings, expiration, and consumption rules is required.

### 11.2. Return only data within the permitted scope

Customer-facing responses should not accidentally include integration credentials, other customers' data, or admin attributes due to shared entity serialization.

Listing, search, file download, and status-reading endpoints all require matching permission scoping. Protecting checkout while leaving a read endpoint returning everyone's quotes still leaks data and can aid abuse.

Error messages should be helpful without disclosing details about unauthorized objects. Internal traces can record more specific reasons under separate access controls.

### 11.3. Caching must preserve actor boundaries

An improperly scoped cached personalized response can return data to another user. Cache keys and policies must reflect tenant, actor, or conditions that vary the response by design.

If caching permission or state check results, know what staleness is acceptable. A display copy should not become the decision source for a financial operation requiring current data.

## 12. Testing directly at the browser–application boundary

Perform testing in authorized environments and scopes. Call APIs directly, not only through paths currently exposed by the UI.

| Scenario | Test action | What must be proven |
| --- | --- | --- |
| Price tampering | Send client-chosen total, unit price, or discount | Server does not use them to expand entitlements |
| Subject tampering | Add or replace `customerId`, tenant, role | Authoritative context is not replaced |
| Someone else's ID | Use an unauthorized cart, order, quote, or address | No unauthorized effect or data exposure |
| Relationship mismatch | Quote from cart A with cart B, or address with different terms | Mismatching binding is detected |
| Step skipping | Call final endpoint without required prior decision | No out-of-workflow state transition |
| Self-declared state | Send `PAID`, `approved=true`, or completion flags | Authoritative state cannot be created from client |
| Editing after quote | Change quantity or address then use old Q9 | Policy requiring re-quoting is enforced |
| Expired or reused quote | Send structurally valid but invalid/expired token or quote | Not used outside scope |
| Boundary values | Negative, huge quantities, wrong-scale or overflowing amounts | No unintended effects or miscalculations |
| Duplicate request | Re-send same key and content after lost response | No duplicate orders, holds, or payment commands |
| Same key, different content | Change quote or address within the same key scope | Conflict handled per contract |
| New key | Send multiple keys for the same checkout | Does not expand checkout rights or promotion uses |
| Resource race | Two checkouts competing for the last inventory or promotion use | Accepted only within valid budget |
| Spoofed headers | Self-send identity headers or bypass gateway if allowed in test | Backend does not trust unverified source |
| Payment return | Call success URL before authoritative result exists | Not marked as paid |
| Secondary API paths | Call older version, batch, or another endpoint with same effect | Invariants are not bypassed |
| Changed permissions | Keep old session or response after losing required relationship | Current validity policy is enforced |
| Web request forgery | Test CSRF per actual credential mechanism | Unauthorized request origin blocked while keeping business checks |

For concurrency testing, synchronize threads so they genuinely contend. Two sequential calls do not prove atomicity. Mock repositories are insufficient to verify locks, uniqueness, or rollback.

After each scenario, check more than the HTTP status code:

- How many orders, decisions, and outbox records exist?
- How did the cart, quote, inventory, and promotion uses change?
- Are the order's total and address snapshot accurate?
- Do the recorded actor and tenant match the verified context?
- Were any external commands issued, duplicated, or left in an uncertain state?

Sequence-generation tests can be added: edit cart, fetch quote, change address, checkout, retry, expire, receive callback. After every committed transaction, invariants on price, permissions, state, and total entitlements must hold.

You do not need to start with a complex exploit payload. Often it suffices to ask: "If I bypass the UI and send a request differing in order, object, or value, what guarantees the outcome remains valid?"

## 13. Traces to track how data is promoted into decisions

A useful correlation chain:

~~~text
requestId
  -> actor context reference
  -> cartId + cartContentRevision
  -> quoteId
  -> orderId
  -> paymentExecutionId
  -> externalTransactionId
~~~

Traces should show what the client proposed and what the server decided, without copying the entire request if it contains sensitive data.

Reason codes can be recorded for:

- Wrong relationship or tenant.
- Quote mismatch or expiration.
- Cart revision changed.
- Insufficient promotion or inventory.
- Idempotency key conflict.
- Rejected state transition.
- Mismatched or pending-verification payment result.

Do not log credentials, full tokens, integration secrets, or unnecessary payment details. If reconciling a quote token is needed, prefer an identifier or appropriate reference.

Signals such as repeated attempts on unauthorized IDs, multiple keys for the same cart, or mismatched callbacks aid investigation. They do not replace enforcing invariants at write time and do not by themselves prove fraud.

## 14. Fixes that easily leave boundary bypasses

| Fix | What is still missing | Path to completion |
| --- | --- | --- |
| Change price input to hidden or readonly | Price is still sent by the client | Compute or verify price on the server |
| Only show valid buttons on frontend | Other callers can still call the API | Enforce permissions and state machine in business logic |
| Add positive-number validation | Positive numbers can still violate permissions or totals | Check value source and related invariants |
| Enable HTTPS then trust entire request | Valid transport does not prove permitted content | Define authority per field |
| Configure CORS to only allow own website | Does not cover all callers or CSRF | Authenticate, prevent request forgery, and authorize at the right layer |
| Sign quotes then drop all state | Token can still have wrong scope or be replayed | Binding, validity, consumption, and budgets |
| Use idempotency without business uniqueness | A new key can create additional entitlements | Stable constraints per intent and asset |
| Trust headers from any ingress path | Caller can spoof identity source | Protect trusted hop and block bypass paths |
| Treat success URL as proof of payment | Browser can invoke or replay the URL | Verify authoritative result and reconcile transaction |
| Check in a single controller | Legacy path, job, or other endpoint may bypass | Maintain invariants at business and data boundaries |

## 15. Self-check exercises

### Exercise 1: price previously returned by the server

The frontend receives a price of 250,000 VND, stores it in state, and sends it back at checkout. The backend accepts it because "this price originally came from the backend."

**Answer hint:** a new request does not by itself prove the origin or current validity of a price. Recalculate from an authoritative source or use a protected quote bound to the exact content, subject, and expiration.

### Exercise 2: signed quote submitted from another account

A quote token with a valid signature contains the total amount and expiration, but does not bind customer, cart, or usage scope. Another user applies that token to their own cart.

**Answer hint:** a signature only protects the signed content. Because the content lacks binding, it does not prove entitlement to apply to a new transaction. Define and verify exact scope, along with consumption conditions and related entitlements.

### Exercise 3: if CSRF passes, do we still need to recalculate prices?

A request has a valid session and passes CSRF checks, yet the user altered the total amount before sending.

**Answer hint:** yes. CSRF protection addresses another source exploiting automatically sent credentials; it does not stop the account owner from intentionally sending advantageous values. Prices and entitlements must still be determined or verified by the server.

### Exercise 4: success callback displayed in the browser

The return page has `status=success`. The backend immediately sets the order to `PAID` without querying or verifying the payment result.

**Answer hint:** browser-side status is not authoritative evidence. Verify the result per the integration contract, reconcile the transaction, and prevent duplicate application. The UI can display verifying while a certain result is not yet available.

## 16. Key takeaways

The browser–application boundary is where a proposal from the user-side environment enters a system authorized to create effects. Each piece of data must be used in its proper role: customer selection, evidence needing verification, or server-determined value.

A verifiable design must authenticate the actor, check permissions and object relationships, bind prices or approvals to exact content, enforce the state machine, and preserve invariants under concurrency or retries. Web mechanisms and transport protections support specific layers of this model.

The core question is: **Which data is being promoted from a client assertion into a business decision, and what mechanism proves that promotion of authority is valid?**
