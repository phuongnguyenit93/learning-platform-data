# Safe method assumptions: understanding HTTP method safety assumptions correctly

## 1. A data-reading path can inadvertently execute business logic

An application uses the following link to approve a payment request:

```http
GET /expense-requests/expense-17/approve
```

The developer assumes that only authorized users can see the button, so the link will only be called when that user intends to approve. However, browsers, preview tools, link scanners, or another page can cause the request to be sent under conditions where the user has not actively confirmed the action.

If the server performs the approval via GET, it has placed a business-mutating action on a method that HTTP components have reason to treat as a safe operation.

In HTTP, a **safe method** describes the semantics of the request: the client is not requesting a state change with mutating effects like that business action. This concept does not mean the response is public, the request consumes no resources, or the server absolutely writes no data at all.

In business logic security, what matters is not letting assumptions around methods break invariants such as no self-approval, no unintended charges, no consuming a one-time entitlement merely by opening a link, and no bypassing authorization.

## 2. Distinguishing safe, idempotent, and authorized

Three properties answer three different questions:

| Property | Question | Example |
|---|---|---|
| Safe | Does the request ask for an action that changes state in that sense? | Reading record details differs from approving a record |
| Idempotent | Does repeating the same request have the same intended effect on state as doing it once? | Deleting the same resource does not mean creating another business deletion |
| Authorized | Is the subject permitted to perform the operation on this object? | Allowed to view records of one's own department, not another tenant |

### 2.1. Safe does not mean no side effects exist at all

The server may write access logs, update metrics, or populate a cache serving the requested representation. Those auxiliary side effects do not by themselves turn a read query into an unsafe business command.

What must be distinguished is the effect requested by the client under the contract. Approving, transferring money, canceling an order, changing an owner, or consuming an entitlement cannot be disguised as "just logging when opening a page".

If "viewed" is a consequential business confirmation, such as confirming that vouchers were inspected, an explicit command is needed for that intent. Do not use the access log of a GET as a substitute for the responsible person's sign-off.

### 2.2. Idempotent does not mean safe

A cancel command can be designed so that calling it again produces no additional effect. It is still a request to change state and does not become a read operation.

Similarly, adding an idempotency key to a payment command helps control retries; it does not turn the payment command into a safe method.

### 2.3. Safe does not mean authorization is unnecessary

Reading a balance, personnel record, or approval document may not change business state, yet still exposes sensitive data. GET requires appropriate authentication/authorization like any other read path.

Never set a rule such as "if the method is GET, skip tenant/owner checks." Safety with respect to effects and permission to know information are two independent boundaries.

## 3. Semantics of common methods

| Method | Safe under HTTP semantics | Idempotent under method semantics | Notes for protecting business logic |
|---|---|---|---|
| `GET` | Yes | Yes | Do not attach approve, purchase, cancel, or permission-change commands to a read path |
| `HEAD` | Yes | Yes | Having no response body does not prove there is no mutation |
| `OPTIONS` | Yes | Yes | Capability/protocol discovery must not execute business commands |
| `TRACE` | Yes | Yes | Being diagnostic does not mean it must be enabled in every system |
| `PUT` | No | Yes | Still mutates a resource; requires permissions and guards |
| `DELETE` | No | Yes | Intended effect can be idempotent even if subsequent responses differ |
| `POST` | No | Not by default | Idempotency can be built at the application level, but it remains a potentially mutating command |
| `PATCH` | No | Not by default | Idempotency depends on the patch content and contract |

The table describes semantics; it does not assert that every implementation complies. A GET handler that modifies state does not change the definition of GET; it creates an application in which other components cannot rely on method assumptions.

### 3.1. Responses do not need to be identical across calls

GET can return new data when the resource has been modified by another activity. The first DELETE may succeed while the next reports that the resource no longer exists. Idempotency refers to the intended effect of repeating a request, not requiring byte-for-byte identical responses.

Writing an access log on each call also does not mean every method immediately loses idempotency under HTTP semantics.

### 3.2. A read-only POST does not change the method's default classification

An application may choose POST for a complex query. That handler may only read data, but HTTP components cannot therefore treat every POST as safe by default.

Conversely, path names like `/view`, `/preview`, or `/status` do not prove a handler is safe if it issues a business command inside.

## 4. Why can other systems call safe methods unexpectedly?

### 4.1. Navigation, previews, and automation

Clients may follow links, prefetch content, preview documents, or check availability. Email link scanners may also open URLs before the recipient does.

If a URL contains enough capability to perform an action, the absence of user cookies may not prevent the effect. Do not design approval links such that a single GET load records the decision.

Not every automated tool carries credentials or runs like a browser. What must be protected is that a safe request must not perform a dangerous action even when it arrives in a context already authorized to read.

### 4.2. Retries, caches, and intermediary layers

Components may rely on safe/idempotent semantics to handle repetition, caching, or fetching representations without prompting the user the way a payment interface must.

If a GET creates a payment operation, repeating the request or a cache miss can cause additional commands to be issued. Conversely, a cache hit can prevent the handler from running, making the client believe the action was performed when it actually received a stale response.

Do not use caching mechanisms to decide whether a command must run. Idempotency and business state must reside on the appropriate command path.

### 4.3. Health checks and observability tools

An operational script may call a URL to check status. If an endpoint has a read-like name but contains branches like `autoApprove`, `getOrCreatePayment`, or canceling overdue jobs, the script can trigger unintended effects.

Review the actual behavior of handlers and dependencies, not just the endpoint name or UI description.

## 5. Design patterns that violate the safe assumption

### 5.1. Query parameters turning GET into a command

```http
GET /orders/order-17?action=cancel
GET /expense-requests/expense-81?approve=true
GET /users/user-9?role=ADMIN&save=true
```

Adding flags to the query does not make a mutation appropriate for a safe method. The handler must reject or not support those actions on GET per the contract; do not dispatch them as privileged commands.

A search filter in the query can be completely valid. The difference lies in the semantics being executed, not whether the URL contains a question mark.

### 5.2. GET body containing a command

Do not use a GET body to hide state, price, or commands. A GET payload has no universal application semantics for all HTTP components to infer that command, and different layers may handle it differently.

More importantly, putting the payload in the body does not turn a business-mutating request into a safe operation. Use an explicit method and command contract.

### 5.3. Read handlers modifying meaningful state on their own

Examples to examine:

- Reading a record marks it as approved or fully inspected.
- Reading checkout reserves funds, consumes a coupon, or creates a payment command.
- Reading an invitation consumes the token and grants permissions.
- Viewing job status automatically starts a new operation.

Generating a presentation cache or computing a read report is not inherently wrong. If there is an action that creates a business job/operation or consumes a meaningful entitlement, intent and contract must be properly separated.

### 5.4. Time-based progression should not depend on who opens the page

If a quote or reservation expires, the consumption path must check the deadline against an appropriate time source. Do not wait for a random GET to decide whether the entitlement is still valid.

A view can render an expired status based on the deadline without triggering external effects. Lifecycle updates or resource releases require controlled workflows/jobs, not unexpected mutation branches on a view path.

## 6. HEAD, OPTIONS, and method override

### 6.1. HEAD may traverse logic close to GET

Some stacks implement HEAD by running the corresponding GET handling path and omitting the body. If GET performs a mutation, HEAD can trigger the same effect even though the response contains no content.

Do not test HEAD merely by asserting an empty body. Verify that related state, operations, and events are also not altered contrary to semantics.

### 6.2. OPTIONS is not a business confirmation step

OPTIONS may serve capability discovery or protocol mechanisms such as preflight. Relying on it running must not create an order, consume an approval nonce, or confirm that the user agreed.

Generic route configurations should not funnel all methods into the same mutation handler. The list of supported methods must match the actual behavior of the resource.

### 6.3. Overrides must be handled consistently and with limits

If the system supports `_method` or an override header, it must be clear which methods are allowed to be overridden and how the router, authorization, CSRF, and audit layers interpret the request.

Do not allow a request using a safe method to turn into a mutation via an override. If there is a POST flow expressing another method per the contract, control layers must all use that same verified interpretation.

A typical bug is security middleware treating the request as GET and skipping controls, while the controller reads the override and executes DELETE. Fixing the policy in the controller alone is insufficient if method semantics still conflict across layers.

### 6.4. Rejecting unsupported methods

A command route that only supports POST must not fall back to a GET handler with the same mutation capability. For a method that is understood but unsupported on the resource, APIs typically use `405 Method Not Allowed` and appropriate `Allow` metadata.

Only list methods actually supported under the contract. Do not return fake success or fall back to a less-controlled path to "help the client keep running."

## 7. Authentication, CSRF, and object-level authorization are still needed separately

### 7.1. Cookies can accompany requests not originating from application buttons

In contexts where the browser automatically sends credentials, a request does not need to be crafted by legitimate frontend code to carry a session identity. If GET mutates state, merely checking that the user is logged in does not prove user intent.

Cookie policies can restrict certain contexts, but they do not replace authorization, method semantics, and anti-forgery protections appropriate to the authentication model.

### 7.2. CORS is not proof that no request occurs

Restricting cross-origin response reading does not mean all requests with side effects are blocked before being sent. If the mutation has already occurred, the requester does not need to read the response to cause consequences.

Do not rely on CORS as the sole barrier for a command authenticated by credentials that the browser can send automatically.

### 7.3. Changing GET to POST is necessary for semantics but insufficient

POST still needs to verify:

- Identity, tenant, and permissions on the specific object.
- Anti-forgery protections appropriate to the credential mechanism.
- DTO/allowlist, authoritative pricing sources, and authoritative data.
- Source state, approval, ownership, and invariants.
- Version, transaction, and idempotency when required.

A POST with client-declared `isApproved = true` can still bypass the workflow. The right method only clarifies the contract; it does not enforce the entire business logic by itself.

### 7.4. Safe reads still need to protect private data

Before returning data, HEAD, conditional responses such as `304`, or document download redirects, check the corresponding permissions. An ETag or hard-to-guess URL does not replace owner/tenant permissions.

Cached responses must be scoped to the caller. Do not return A's private representation to B simply because of the same path or same ETag.

## 8. Separating queries and commands: Java example

The following example uses a draft order with no financial impact yet. Canceling a paid order requires a separate conditional and compensating workflow. Dependencies are illustrative application contracts.

### 8.1. Reading an order does not decide cancellation or approval

```java
OrderView getOrder(UUID tenantId, UUID orderId) {
    ActorContext actor = identity.requireTenantActor(tenantId);

    OrderSnapshot order = orders
            .findByTenantAndId(actor.tenantId(), orderId)
            .orElseThrow(NotFound::new);

    orderReadPolicy.requireCanView(actor, order);
    return orderPresenter.toView(order, clock.instant());
}
```

The presenter can compute permitted display data from the snapshot/deadline. It does not call payment, create approvals, change the owner, or transition business state as a side effect of building the view.

Writing appropriate access logs or metrics is a separate matter from the commands above. A framework "read only" flag does not by itself prove all dependencies produce no effects; actual behavior must be reviewed and tested.

### 8.2. Canceling a draft is an explicit command

```http
POST /tenants/{tenantId}/orders/{orderId}/cancel-draft
Content-Type: application/json
Idempotency-Key: client-command-key

{
  "expectedVersion": 12,
  "reason": "No longer proceeding with order"
}
```

Example of the new command handler:

```java
CancelReceipt cancelDraft(
        UUID tenantId,
        UUID orderId,
        CancelDraftCommand command) {

    ActorContext actor = identity.requireTenantActor(tenantId);
    validateShape(command);

    return transactions.required(() -> {
        OrderDraft order = orders
                .lockDraftByTenantAndId(actor.tenantId(), orderId)
                .orElseThrow(NotFound::new);

        cancellationPolicy.requireCanCancel(actor, order);
        order.requireState(OrderState.DRAFT);
        order.requireVersion(command.expectedVersion());
        cancellationRules.requireNoConflictingOperation(order);

        int changed = orders.cancelDraftIfUnchanged(
                actor.tenantId(), order.id(), order.version(),
                command.validatedReason());

        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        CancelReceipt result = new CancelReceipt(
                order.id(), order.version() + 1, "CANCELLED");

        audit.appendDraftCancelled(actor, order, result);
        outbox.appendDraftOrderCancelled(actor.tenantId(), order, result);
        return result;
    });
}
```

Contracts that must be enforced:

- Queries and commands are routed using the proper methods, with no GET alias to cancel.
- Actor/tenant and object permissions are verified server-side.
- Updates include source state, version, and tenant in the condition, and check the affected row count.
- Mandatory writes share the same transaction and roll back on error per the contract.
- The idempotency branch handles retries before executing a new command by design, creating no additional obligations.
- The outbox records intent after a valid decision; there are no external effect calls before checks.

Changing the method while still using a "read and auto-modify" service for both routes will not achieve this separation.

## 9. One-time links, confirmation screens, and report-generation jobs

### 9.1. A GET opening a screen should not consume the confirmation capability

An email link may carry a token for the user to open a confirmation page. If the GET immediately consumes the token and approves, link scanners can consume the decision before the subject does.

A flow can be:

```mermaid
flowchart LR
    A[Open confirmation link with GET] --> B[Show permitted context]
    B --> C[User explicitly confirms]
    C --> D[POST command]
    D --> E[Validate identity or scoped capability]
    E --> F[Check current guards and consume atomically]
```

The GET page must not disclose beyond what the token/identity is permitted to see. The token must match the purpose, object, expiration, and reuse rules; possessing a token does not automatically grant all capabilities.

### 9.2. Auto-POSTing on page load still does not prove intent

If the GET page immediately runs JavaScript to send a mutating POST without an appropriate confirmation step, the unintended-effect issue can persist. Separating the two methods syntactically is not enough.

The design needs to represent the action the user actually accepts and verify the basis when the command executes. Do not rely on "the page was opened" to infer full consent.

### 9.3. Rendering a representation differs from creating a business job

GET can compute or cache a representation, even an expensive computation. That does not automatically require every dynamic page to switch to POST.

However, if the user requests creating an export job with a lifecycle, separate artifact, limits, or notifications, it can be split into POST to create the job and GET to read status/download results according to permissions.

Safety does not eliminate the need for resource limits. An expensive read query still needs appropriate cost and abuse controls.

## 10. Retries, idempotency, and ambiguous outcomes

### 10.1. An idempotent method does not replace domain invariants

PUT or DELETE having idempotent semantics does not permit skipping authorization, wrong-tenant access, or creating extra charges each time the handler runs.

For application commands requiring retry protection, the idempotency key must have an appropriate scope and fingerprint. The key is not a credential and does not automatically grant permission to receive the old response.

### 10.2. Do not use GET as a retry button for a command

After a payment timeout, a status GET should return the result permitted to be known from the operation, or indicate that it is pending/reconciling. Do not silently create a new payment every time the client queries.

If a retry or a new processing attempt is needed, use an explicit command and check the previous operation's state. A timeout does not prove the external effect failed.

### 10.3. Returned status can change without mutation caused by the query

A GET first returns `PENDING`, and next time returns `SUCCEEDED` because a worker processed it. That does not make GET lose its safe property.

Conversely, a GET that always returns the same body yet issues a charge command each time is not safe just because the response is stable.

### 10.4. Do not compensate effects in a read branch

When detecting mismatched data or a stuck operation, GET should not automatically refund, re-grant entitlements, or delete history to "fix state." Those actions require workflows with dedicated permissions and controls.

A query can display the status needing attention within permitted scope. Remediation must be performed by an authorized principal and traced accurately according to its true nature.

## 11. Testing assumptions around safe methods

### 11.1. Test with an actor holding sufficient permissions

To prove GET does not approve, use an actor who is actually allowed to approve via the valid command. If the test only uses an unprivileged user, the request may be blocked for lacking permission while the mutating GET handler still exists.

Similarly, test HEAD/OPTIONS under contexts that can reach the actual handler, not just a request rejected early by middleware due to bad fixtures.

### 11.2. Scenario matrix

| Scenario | Expectation |
|---|---|
| GET to a command route supporting only POST | No mutation; method error per contract |
| GET with `approve=true`, `action=cancel`, or a body containing a command | Do not dispatch unsafe actions via GET |
| HEAD to a read path with logic close to GET | No state transition/operation creation despite empty body |
| OPTIONS/preflight to a business route | Do not consume tokens or execute commands |
| Override attempting to turn a safe method into a mutation | Blocked, with no interpretation discrepancy across layers |
| Repeated GETs from prefetch/preview/retry | Read-only per contract; emit no new business effects |
| GET on a one-time approval link before user confirmation | Do not consume confirmation entitlement as a command |
| Confirmation page opened automatically | Do not treat opening the page as business consent |
| Private GET from wrong owner/tenant | No data leakage even though the method is safe |
| HEAD, ETag, or conditional request from unauthorized viewer | Do not skip authorization before response or 304 |
| Status GET when operation outcome is ambiguous | Do not automatically create a replacement operation |
| Valid POST command | Succeeds with proper permissions, guards, and version |
| Re-sending a committed command after lost response | No additional effects for the same intent contrary to contract |
| Access logs/metrics written during read | Do not confuse observability writes with business mutation |

### 11.3. Verify business projections and effect gateways

For safe requests, verify that state, owner, approval, entitlements, operations, and business outbox are not modified outside permitted semantics. Auxiliary logs or valid caches may still exist.

Observe gateways calling payments, granting entitlements, or dispatching execution commands to detect effects that occurred even if the DB did not change or the body is empty.

Do not assert only HTTP status or method annotations. Shared middleware or helpers can cause effects before the handler returns a result.

### 11.4. Do not require read responses to be identical every time

Allow a legitimate worker to update state between two GETs and verify the query still reflects data according to permissions. Tests should not equate safe/idempotent with immutable content.

For commands, test transactions and races using controlled execution schedules. For routes, HEAD fallback, and method overrides, test through the application's real HTTP stack rather than calling service methods directly.

## 12. Self-review of safe method assumptions

Before treating a route as safe, answer:

1. Is the action requested by the client genuinely read-only, or is there a business decision/change inside?
2. Is there any query flag, body, override, or helper that turns a read path into a command?
3. Can HEAD and OPTIONS pass through mutation logic or consume capabilities?
4. Do prefetching, link scanning, and retries cause unintended effects?
5. Are authentication, tenant/owner authorization, and disclosure permissions enforced on the read path?
6. Do anti-forgery protections rely on assuming a method is safe while the handler mutates state?
7. Do one-time links require a screen and active confirmation step before mutation?
8. Does the separated command have sufficient validation, state guards, transaction, and idempotency?
9. Does a status GET inadvertently retry, compensate, or create a new operation?
10. Do tests check actual effects using a sufficiently privileged actor, instead of merely checking for an empty body or error response?

The safe assumption is only valid when the route's behavior preserves that meaning. Read paths must not silently make business decisions on the user's behalf; command paths must explicitly express intent and enforce all of their protective conditions.
