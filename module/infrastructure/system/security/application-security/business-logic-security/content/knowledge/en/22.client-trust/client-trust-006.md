# Server authoritative decisions: authoritative business decisions on the server

In the **Client Trust** chapter, server authoritative decisions mean the server is responsible for establishing effective business outcomes: who may act, which amount is accepted, which state is persisted, and which resources or features are granted. The client sends intent, references, and permitted proposed data; the server verifies them against authoritative data sources and policies.

In the business logic security module, this principle prevents price tampering, self-granted permissions, approval bypassing, or resending requests to trigger extra effects. Merely moving JavaScript code to the backend is insufficient if the backend still directly trusts conclusions declared by the client.

This lesson uses the example of upgrading a paid subscription plan for a tenant. The flow is simplified to focus on management permissions, quoting, payment, plan updates, and feature entitlement checks.

After this lesson, you will be able to:

- Distinguish client intent from conclusions the server must establish.
- Identify the authoritative source for each piece of data involved in a decision.
- Separate request intake, external outcome confirmation, and entitlement application.
- Place decisions within appropriate transaction, version, and idempotency boundaries.
- Test that the server does not trust flags, prices, permissions, or states self-sent by the client.

## 1. An authoritative server does not mean all data reaching the backend is trustworthy

An endpoint can run entirely on the backend yet still contain a flaw:

```text
receive plan = TEAM_PRO, amount = 1, paid = true from client
check that fields have valid types
save subscription as TEAM_PRO
grant advanced features
```

The backend performed the save, yet the client decided the price and payment proof. Where the code executes does not replace verifying the basis of the decision.

Similarly, data in the database is not automatically trustworthy if it was previously written by a mass-assignment API. Messages in a queue do not become authoritative just because the consumer is an internal service.

Ask for every conclusion:

> Who or which system is permitted to establish this conclusion, how is the data verified, and does it still apply to the current object?

For example, a payment provider can supply proof that a transaction succeeded. Which plan the tenant receives from that transaction is still determined by the system reconciling the operation and product policy, rather than arbitrarily taking a plan name from a callback.

## 2. Bad example: using UI outcomes as plan-granting decisions

Suppose the app lets a manager choose a plan and proceed to payment. Upon returning, the client calls:

```http
POST /subscriptions/sub-17/complete-upgrade
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "targetPlan": "TEAM_PRO",
  "seats": 50,
  "amountMinor": 1,
  "currency": "VND",
  "paymentStatus": "SUCCEEDED",
  "enabledFeatures": ["ADVANCED_EXPORT", "UNLIMITED_PROJECTS"]
}
```

If the server uses the body to establish the subscription, the caller can:

- Pick a price that does not match the plan and seat count.
- Self-declare payment success.
- Swap the target tenant or subscription.
- Enable features not belonging to the plan.
- Resend to overwrite a newer plan change.

Even a logged-in caller with billing management permissions does not have authority to decide whether the provider collected funds. Permission to request an action and authority to confirm the outcome of an action are two different things.

## 3. Building a table of authoritative sources

For the plan upgrade example:

| Data or conclusion | Authoritative source | What is the client allowed to do? |
| --- | --- | --- |
| Actor identity | Server-verified authentication mechanism | Supply credentials per protocol |
| Active tenant | Scope selection with verified membership and policy | Propose working tenant per contract |
| Subscription management rights | Policy and relationship to the specific subscription | Request action, not self-declare roles to be permitted |
| Plans and feature definitions | Managed product catalog and version | Choose an offered plan |
| Price and currency | Server-established quote per policy | Propose valid quantities, codes, or options |
| Payment outcome | Evidence from authenticated and reconciled payment source | Navigate or request reading outcome |
| Currently active plan | Validly applied subscription state | Display and send seen version precondition |
| Remaining quota | Usage data and authoritative resource-claiming mechanism | Send intent to consume a quantity of resources |
| Decision instant | Suitable server time source | Send timestamp strictly as metadata if needed |

Not every source must live in the same database. What is essential is knowing scope of authority, version, validity, and how to verify when combining those sources.

A value from a legitimate source used on the wrong object can still be dangerous. A real quote for tenant B is not a quote usable by tenant A; a real payment outcome for an old operation does not grant rights for a new operation.

## 4. Design a decision chain instead of one endpoint approving everything

The example workflow has these steps:

```mermaid
flowchart TD
    I["Client proposes plan and seat count"] --> Q["Server verifies permissions and creates quote"]
    Q --> C["Client agrees to specific quote"]
    C --> O["Server accepts upgrade request and writes operation"]
    O --> P["Send payment using operation data"]
    P --> V["Verify and reconcile payment outcome"]
    V --> A["Apply plan if state and version still match"]
    A --> E["Feature gate checks entitlement and actor permissions"]
```

Distinct entities carry separate responsibilities:

- `subscription`: current plan and usage state of the tenant.
- `quote`: locked pricing content for a specific selection, principal, and validity window.
- `upgrade_request`: upgrade request holding snapshot and source version.
- `payment_operation`: a stably identified payment intent.
- `payment_result`: authenticated outcome bound to the exact operation.
- Entitlement data: features or quotas recognized by the system per the applied plan.

Do not use an `isPro` field from the client to replace this entire chain. Nor use `HTTP 200` from the request-creation step as proof that all subsequent steps completed.

## 5. Input contracts express only intent and preconditions

Example:

```http
POST /subscriptions/sub-17/upgrade-requests
Idempotency-Key: upgrade-sub17-quote9-01
Content-Type: application/json

{
  "targetPlanId": "plan-team-pro",
  "seats": 3,
  "quoteId": "quote-9",
  "expectedSubscriptionVersion": 12
}
```

Under this contract:

- `targetPlanId` is a product choice, not an immediately granted entitlement.
- `seats` is a proposed quantity that must match the quote and applicable limits.
- `quoteId` is a reference whose permissions, relationships, and validity must be verified.
- `expectedSubscriptionVersion` is a reconciliation precondition, not a new version writable by the client.

There is no `paid`, `amountMinor`, `enabledFeatures`, approver, or admin role in this command. Actor identity and tenant come from verified context, never overridden by the body.

A contract may accept only a quote if all selections are already inside the quote. If both selections and a quote are accepted as in the example, the server must verify they match rather than cherry-picking favorable values from two different sources.

Unsupported fields must be handled consistently per schema. Do not let a generic mapper accept extra properties and copy them directly into the subscription or payment operation.

## 6. Java illustration: accepting a paid upgrade intent

The snippet uses Java 16+ records. `VerifiedActor`, `SubscriptionSnapshot`, and `TrustedQuote` are server-verified data; they are never bound from the client body. The example only creates an upgrade intent, without marking paid or granting features.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

record VerifiedActor(
        UUID tenantId,
        UUID principalId,
        boolean active,
        boolean mayManageThisSubscription) {
}

record SubscriptionSnapshot(
        UUID id,
        UUID tenantId,
        long version,
        boolean changeAllowed) {
}

record UpgradeCommand(
        UUID targetPlanId,
        int seats,
        UUID quoteId,
        long expectedSubscriptionVersion) {
}

record TrustedQuote(
        UUID id,
        UUID tenantId,
        UUID subscriptionId,
        UUID targetPlanId,
        long planVersion,
        int seats,
        long amountMinor,
        String currency,
        Instant validUntil) {
}

record UpgradeIntent(
        UUID tenantId,
        UUID subscriptionId,
        long sourceSubscriptionVersion,
        UUID actorPrincipalId,
        UUID quoteId,
        UUID targetPlanId,
        long targetPlanVersion,
        int seats,
        long amountMinor,
        String currency) {
}

final class UpgradeDecisionPolicy {
    private UpgradeDecisionPolicy() {
    }

    static UpgradeIntent requestPaidUpgrade(
            VerifiedActor actor,
            SubscriptionSnapshot current,
            TrustedQuote quote,
            UpgradeCommand command,
            Instant serverNow) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(current);
        Objects.requireNonNull(quote);
        Objects.requireNonNull(command);
        Objects.requireNonNull(serverNow);

        UUID tenant = Objects.requireNonNull(actor.tenantId());
        require(actor.active() && actor.mayManageThisSubscription(),
                "BILLING_ACTION_NOT_ALLOWED");
        require(tenant.equals(current.tenantId())
                && tenant.equals(quote.tenantId()), "TENANT_MISMATCH");
        require(Objects.requireNonNull(current.id())
                .equals(quote.subscriptionId()), "SUBSCRIPTION_MISMATCH");
        require(Objects.requireNonNull(quote.id())
                .equals(command.quoteId()), "QUOTE_MISMATCH");
        require(Objects.requireNonNull(quote.targetPlanId())
                .equals(command.targetPlanId()), "PLAN_MISMATCH");
        require(command.seats() > 0 && command.seats() == quote.seats(),
                "SEAT_SELECTION_MISMATCH");
        require(current.changeAllowed(), "CHANGE_NOT_ALLOWED");
        require(current.version() == command.expectedSubscriptionVersion(),
                "SUBSCRIPTION_VERSION_CONFLICT");
        require(serverNow.isBefore(quote.validUntil()), "QUOTE_EXPIRED");
        require(quote.amountMinor() > 0, "PAID_QUOTE_REQUIRED");
        require(quote.currency() != null && !quote.currency().isBlank(),
                "CURRENCY_REQUIRED");

        return new UpgradeIntent(tenant, current.id(), current.version(),
                Objects.requireNonNull(actor.principalId()), quote.id(),
                quote.targetPlanId(), quote.planVersion(), quote.seats(),
                quote.amountMinor(), quote.currency());
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new IllegalStateException(code);
        }
    }
}
```

`mayManageThisSubscription` must be the result of an authoritative check for the exact subscription being processed, not a client-sent flag or role. The quote must have been created against the catalog, product limits, currency, and proper policy before being used as `TrustedQuote`.

The snippet omits full record validation, current permission verification, and concurrency controls. It does not by itself prove the quote was validly issued or the operation was persisted. Having `Trusted` in the class name does not replace loading and verifying the source.

If there are free-tier flows or zero-charge changes, model those decisions separately per policy. Do not spoof a successful payment outcome to force every change type through the same branch.

## 7. Accepting a request does not equal granting features

Once a valid intent exists, the server must accept it durably:

```text
BEGIN TRANSACTION
  claim idempotency key processing rights by tenant, actor, and command type
  load and protect subscription within allowed scope
  check permissions, version, state, and quote
  check rules preventing conflicting pending changes
  write upgrade request with price snapshot and source version
  create stable payment operationId
  write payment request outbox, audit, and acceptance result
COMMIT
```

The outcome at this stage can be `AWAITING_PAYMENT`. The tenant has not been granted the plan merely because the request was accepted or the frontend moved to the next screen.

Values sent to the provider come from the finalized operation. Do not accept another amount sent by the client in a later step and use it to replace the snapshot.

Price-locking policy must be explicit. If a quote guarantees a price until a specific deadline, that price can be used when conditions hold. If policy requires re-quoting, users must be handled per that contract; do not silently compute a new price and treat the user as having consented.

Taxes, fees, billing-cycle adjustments, or proration if applicable must be modeled inside the pricing engine and corresponding snapshot. Do not let unmodeled items be patched via an arbitrary `total` from the client.

## 8. Confirming payment from an authoritative source

The following do not by themselves prove payment succeeded:

- Query string `paymentStatus=success` on a return URL.
- A success flag sent by an SDK or client storage without reconciliation.
- A transaction screenshot.
- A real transaction ID belonging to another operation or account.
- A message named `PaymentSucceeded` from an unauthorized source.

The server must verify according to the payment source's protocol:

```text
origin and authenticity of the evidence
matching event type and corresponding receiving account
matching server-created operation
matching amount and currency to confirm
transaction state satisfying payment recognition policy
transaction identifier not already used for another effect against rules
handling for duplicate, stale, or conflicting events
```

Tenant and plan are looked up from the authoritative operation, not taken arbitrarily from a callback-declared `tenantId` or `planCode` without reconciliation.

Accepting and applying an outcome locally requires deduplication via transaction or equivalent mechanism. If using an event inbox, recording processed status and updating outcomes need an appropriate consistency boundary.

Timeouts do not prove no charge occurred. When outcomes are unknown, retain the operation and reconcile; do not create a new payment attempt just because the client retries.

## 9. Applying plans and checking entitlements are separate decisions

A valid payment outcome is a critical condition, yet the application step must still ensure it belongs to the right current change.

Checks can include:

- The upgrade request and payment operation link properly to each other.
- The plan, seat count, and price snapshot are the accepted version.
- The subscription is still at a matching version or source condition.
- No newer change was already applied via another workflow.
- The operation has not already been used to apply the plan again.
- Current policy-required guards remain valid.

In the application transaction, update the plan and required local entitlement data, increment version, and write outcome and related outbox. Do not merely set `isPro=true` while ignoring seat counts, expiration, and feature definitions.

When someone invokes a feature, the execution gate must check further:

```text
tenant has an active entitlement for the feature
AND actor has appropriate membership and permissions
AND object belongs to allowed scope
AND state and usage quotas still permit
```

A tenant purchasing an upgraded plan does not make every member an administrator. Conversely, having an admin role does not prove the tenant holds the paid entitlement required by policy.

If a feature has shared quotas, claiming resources must be protected on the server. Counters displayed on a browser or phone do not stop two concurrent requests from exceeding the limit together.

## 10. Decisions must still hold at the effective boundary

Time-of-check to time-of-use bugs can occur right inside the backend:

```text
read subscription version 12
check upgrade allowed
                    another request applies a change and bumps to version 13
write plan based on version 12's conclusion without rechecking
```

Locking, versioning, or conditional updates are needed so decisions are not misapplied onto a newer state. Related writes must participate in the same consistency protocol.

If management permissions are revoked concurrently, the system must define when permissions are consumed to accept the request. A flag taken from a stale cache is insufficient if the contract demands validity at the current boundary.

External outcomes complicate the situation. If payment was collected yet the subscription changed version before application, one cannot arbitrarily ignore the charge or overwrite the new plan. An exception-handling or reconciliation state is needed with rules for adjustment, authoritative re-application, or appropriate refund.

A local transaction does not create an atomic transaction with the provider. Permission sources, payment operations, and subscriptions must have accurately described boundaries, not just a function named `upgradeAtomically`.

## 11. Client-carried evidence can still be used if verified properly

Server authoritative does not mean all valid data must live in one table on the same server. A client can carry a token, ticket, or quote issued through an appropriate integrity-protected mechanism.

The receiving point must still verify:

- Accepted issuer and evidence type.
- Intended purpose and allowed receiving API or object.
- Tenant, actor, or resource bound by design.
- Relevant content, version, expiration, and validity state.
- Anti-reuse mechanism if business requires single use.

A valid signature does not grant authority to someone holding someone else's quote. Intact evidence can also be stale or no longer applicable to current content.

Do not place shared permission-issuing secrets inside the client and treat the client as authorized to sign decisions. Device credential protection, environment attestation, or transport security must be understood according to the exact guarantees of each mechanism.

CSRF tokens, CORS, or request-origin checks serve distinct purposes. They do not establish price, entitlements, or proof of payment. A session-valid request still needs full business validation.

## 12. Idempotency and asynchronous processing preserve a single intent

A single upgrade may go through multiple deliveries:

```text
client sends → response lost
client retries same command
outbox resends request
provider resends callback
apply worker reruns after restart
```

Each boundary needs corresponding identifiers and invariants:

| Boundary | What to protect |
| --- | --- |
| Receiving client command | Same key and same intent do not create extra upgrade requests |
| Creating payment operation | One request does not create multiple charges against policy |
| Sending externally | Continue the same operation, use suitable deduplication or reconciliation |
| Receiving outcome | One transaction is not recorded or used to grant entitlements multiple times |
| Applying subscription | Duplicate callbacks or worker reruns do not re-apply an old change |

An idempotency key is not a credential and grants no permission. Its scope must bind to tenant, actor, and appropriate operation type; its fingerprint must accurately reflect the quote, selections, and command preconditions.

Stale events must not overwrite a newer plan simply because the event is named `PaymentConfirmed`. Consumers must reconcile operation, version, and state. If real money was collected, retain evidence for reconciliation rather than deleting the event as if it never happened.

Do not use rules like “higher plan always wins” or client timestamps to resolve every conflict. They can violate intent or policies of a newer accepted change.

## 13. Distributed data sources, caches, and dependency failures

A system may use separate identity, policy, pricing, and billing services. Authoritative decisions must know which data comes from origin sources, which are projections, and what staleness is acceptable.

For example:

- A versioned catalog replica may suffice for displaying options.
- A finalized quote may remain valid for a window under a price-lock commitment.
- An eventually consistent subscription projection may serve UI display, yet fall short for a gate creating sensitive side effects.
- Permission caches must satisfy revocation policies at the action boundary.

Cache keys must distinguish tenant, object, and relevant permission dimensions. An allow decision or quote for tenant A must not be served to B just because of a shared plan name or local ID.

If mandatory data needed to establish authority cannot be retrieved, do not default to allowing via broad service permissions. For sensitive actions, return a temporary error or hold progress pending per contract, rather than fabricating a successful outcome.

Validity conditions must be realistic for the architecture. If multiple sources do not share a transaction, define corresponding snapshots, versions, leases, or acceptance boundaries. Calling one source “source of truth” does not by itself eliminate latency between read and execution.

## 14. Previews and UIs assist the user; final decisions sit on the execution path

A preview API may return:

```json
{
  "canRequestUpgrade": true,
  "quoteId": "quote-9",
  "amountMinor": 300000,
  "currency": "VND"
}
```

The response helps the UI display price and button state. When the user confirms, the backend must still verify the request against quote validity, permissions, and relevant data.

Do not require the client to send back `canRequestUpgrade=true` to prove it previewed. If proof that the user agrees to a quote is needed, use a reference or evidence bound to exact content and verified on the server.

Response states must match actual outcome levels:

- Request accepted is not funds collected.
- Payment confirmed is not all subscription changes finished.
- Local plan updated does not automatically prove all external systems synced.
- Temporary errors are not necessarily final business failures.

Errors such as stale quote, version conflict, or unauthorized need stable codes per contract. Do not expose another tenant's data to explain why a quote cannot be used, and do not return full entities when a check fails.

## 15. Every side-effect path must follow the same principle

A secure web flow can be bypassed via mobile, legacy APIs, support tools, or workers. Catalog all paths capable of producing the same outcome.

| Path | What to verify |
| --- | --- |
| Web and mobile | Do not trust local prices, roles, states, or entitlements |
| Direct API | Same policies and invariants even when caller bypasses UI |
| Imports and batch jobs | Do not turn columns or attributes into authoritative conclusions |
| Workers | Separate technical privileges from business basis of the operation |
| Callbacks | Only authorized sources confirm and only for the exact operation |
| Admin tools | Specific permissions and exception conditions, not arbitrary whole-entity writes |
| Product and policy configuration | Changes are governed because they are the source of decisions |

If support staff are allowed to grant exception plans, that is a separate action with appropriate scope, duration, and audit. Do not spoof a payment result to trick the system into thinking the customer paid.

Plan catalogs, feature definitions, tenant mappings, and executor credentials sit inside the trust boundary. Someone able to set prices to 0 or enable all features in policy can break guarantees if those changes are not commensurately controlled.

The principle also applies to field-level and relationship permissions: a valid command must not carry extra `ownerId`, `tenantId`, approval flags, or metadata for a mapper to assign beyond the verified intent.

## 16. Test matrix for authoritative decisions

| Test case | Outcome to preserve |
| --- | --- |
| Valid actor sends matching selection and quote | Creates only payment intent for exact snapshot |
| Add `paid=true` or `paymentStatus=SUCCEEDED` | Neither recognizes payment nor grants plan |
| Add lower amount or arbitrary feature list | Does not alter authoritative operation data |
| Well-formed quote belonging to another tenant | Unusable outside scope |
| Select plan or seats differing from quote | Blocked or requires new quote per contract |
| Actor holds role in another tenant | Cannot manage subscription outside scope |
| Actor is a member without billing rights | Cannot make changes merely by having app access |
| Has billing rights while tenant lacks entitlement | Cannot use paid features outside flow |
| Redirect or client SDK reports success | Plan not applied without verified evidence |
| Real transaction for wrong operation, amount, or currency | Not used as basis to grant corresponding plan |
| Permission or quote expires before acceptance boundary | Handled per chosen time and revocation policy |
| Required service unavailable | Does not default to allow or fake success |

Every group needs successful control cases. A request blocked by bad schema does not prove tenant permissions work; an expired token does not prove the system ignores `paid=true` when the token is valid.

Oracles should derive from business contracts and independent authoritative fixtures, not by calling the production function itself to compute expected values and comparing against its own output.

## 17. Testing concurrency, side effects, and explainability

Execution schedules to observe:

| Scenario | Invariant or behavior to preserve |
| --- | --- |
| Two upgrade requests on same subscription version | Does not create conflicting pending changes against policy |
| Retry after lost response | Does not create extra operations or charges |
| Duplicate callbacks and worker reruns | Does not grant entitlements or apply plan multiple times |
| Payment confirmed after a newer plan change | Does not overwrite newer version; preserves funds and operation for proper handling |
| Permission revoked concurrently with request intake | Result matches defined validity boundary |
| Cache holds stale or wrong-tenant data | Does not allow out-of-contract actions |
| Two requests compete for remaining quota | Quota remains accurate after all commits |
| Failure between saving operation and writing outbox | Does not leave intent lacking durability or sent outside commit |
| Provider succeeds while response times out | Does not assume uncharged and arbitrarily recreate |

Inspect subscription, quote, upgrade request, payment operation, entitlement, outbox, quota ledger, and calls to fake providers. An error response does not prove safety if external effects were already sent.

Audits should show actual actor, tenant, action, snapshot, versions, permission basis, operation, and committed outcome. Distinguish rejected request, accepted operation, confirmed payment, and applied entitlement.

Do not log tokens, credentials, or full payment details. Store necessary identifiers and evidence with proper access controls to explain decisions without creating new leak sources.

Transaction and concurrency tests need real storage mechanisms and synchronization schedules. Mocking an allow outcome or sending two requests sequentially does not prove the check-to-commit window is protected.

## 18. How to apply server authoritative decisions to a feature

1. List consequential outcomes: permission changes, state changes, collecting money, granting resources, or consuming quotas.
2. Identify authoritative source, scope, and validity for every piece of data participating in the decision.
3. Design client commands to contain only intent, references, and appropriate preconditions.
4. Verify actor, tenant, object permissions, and field permissions before creating effects.
5. Use server data or verified evidence to calculate and check outcomes.
6. Place the decision-acceptance boundary inside transactions, versions, and anti-concurrency invariants.
7. Separate intent, external outcomes, and application steps; use stable operations, deduplication, and reconciliation.
8. Enforce usage entitlements at feature gates, not merely relying on UI state.
9. Cover all invocation channels, source configurations, dependency failures, and retry or concurrency schedules in testing.

Authoritative decisions come from the right source, right object, and current validity at the system's acceptance boundary. The server must turn intent into outcomes through enforced rules and durable data, then let the client display those outcomes rather than establishing them itself.
