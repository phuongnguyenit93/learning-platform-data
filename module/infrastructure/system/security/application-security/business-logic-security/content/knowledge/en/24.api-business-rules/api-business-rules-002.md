# Business query endpoint: Querying with business semantics

## 1. A business query answers a question, not just reads a data row

An API might return the order amount, a list of refunds, and individual statuses. Yet what the user truly needs to know is "how much can currently be requested for refund?" or "what conditions is this record still missing for approval?".

A **business query endpoint** is an endpoint that answers a domain-meaningful question by combining the necessary data, relationships, and rules within the scope the caller is permitted to know.

Examples:

- Viewing the approval context of a request.
- Viewing the maximum amount eligible for a refund request under the current snapshot.
- Viewing the status of an operation and its pending processing steps.
- Viewing the total cost of records within an authorized scope.
- Viewing eligible actions to build an interactive UI.

These queries are often used right before a sensitive command. If the server or client mistakes a query result for long-lived execution authority, an abuser can use a stale snapshot to exceed limits, bypass approval, or consume the same value multiple times.

The goal is to answer accurately, within proper scope, with clear freshness semantics, and without letting read results become a way to skip write-time checks.

## 2. Distinguishing query, preview, reservation, and command

| Type | Meaning | Example |
|---|---|---|
| Query | Observes a business question based on read data | How much money is currently left eligible for refund? |
| Preview | Computes the projected outcome of an unexecuted intent | If refunding 100,000, what is the projected allocation? |
| Reservation / time-bound commitment | Holds a portion of capacity or a condition under contract | Hold the right to use a promotional slot until expiration |
| Command | Requests a business state change | Create a refund request and hold the corresponding amount |

### 2.1. A preview does not reserve the outcome on its own

If a query reports 150,000 refundable, another command might claim 100,000 before the caller confirms. The query was not wrong merely because state changed after the read, but the API must not promise that 150,000 was exclusively held.

If the business needs to hold a condition, design an explicit reservation action or commitment mechanism with scope, expiration, and duplicate-use protection. Do not silently consume resources inside an endpoint meant for previewing.

### 2.2. GET should not silently execute a command

A status GET must not auto-approve, create a new payment, or redeem a coupon. Writing access logs, metrics, or presentation caches are auxiliary side effects distinct from an accepted business action.

A complex query may use POST under the application contract, but POST does not carry HTTP safe semantics by default. Regardless of which method is chosen, explicitly state whether the endpoint only computes/reads or produces effects.

### 2.3. Queries and commands can share rules but have different guarantees

Pure domain functions can be reused to compute capacity or evaluate conditions. However, a query running on a snapshot does not inherently have the atomic protection a command needs when consuming that capacity.

Do not let a command merely call a preview API outside a transaction and trust an `eligible = true` flag. Validation and consumption must be bound within the command's consistent design.

## 3. Designing the question and data contract

### 3.1. Name resources according to the meaning users need to understand

Examples of query resources:

```http
GET /tenants/{tenantId}/expense-requests/{expenseId}/approval-context
GET /tenants/{tenantId}/orders/{orderId}/refund-preview
GET /tenants/{tenantId}/payment-operations/{operationId}
GET /tenants/{tenantId}/expense-requests/summary
```

Endpoint names must be explained by the contract. `approval-context` may include the basis under review, approval round status, and disclosable conditions; it does not record an approval vote itself.

`refund-preview` may accept a prospective amount as a query parameter for calculation, but that does not turn the client's desired refund amount into a corresponding refund entitlement.

### 3.2. Responses carry domain semantics, not just raw fields

An illustrative response:

```json
{
  "orderId": "order-17",
  "orderVersion": 18,
  "refundLedgerVersion": 7,
  "currency": "VND",
  "maximumRefundable": "150000",
  "requestedAmount": "100000",
  "eligibility": "ELIGIBLE_AT_SNAPSHOT",
  "createsReservation": false,
  "dataAsOf": "2026-11-22T02:30:00Z"
}
```

This is a format example, not actual runtime output. The timestamp field must reflect the source basis as defined by the API, not simply read the current clock to give the impression that data was just synced.

`createsReservation = false` and conditional eligibility help the client understand this is a snapshot observation. Internal details should only be returned when needed for the client's decision or next action.

### 3.3. Avoid booleans that erase unknown states

A `canRefund = false` could mean ineligible, or merely that the evaluation service had a transient failure. Those two situations require different handling.

States such as eligible at snapshot, ineligible, additional data required, or unable to evaluate can be used per contract.

This applies only after read permission for the data is established. If authorization to view itself cannot be evaluated, do not return sensitive data and slap an `UNKNOWN` label on it in place of an access check.

## 4. Read permissions by tenant, object, and field

### 4.1. Side-effect-safe queries can still leak data

Balances, limits, approval statuses, payees, or record counts can all be sensitive. Do not use GET or the word "preview" as a reason to skip authentication/authorization.

Permission in tenant A must not be used to query B. Knowing an order ID, operation ID, or cursor does not grant read access.

### 4.2. Separate viewing permissions from action permissions

Someone may be allowed to view a record without being allowed to approve it. A query can return enough information for the UI to show restricted actions, without exposing all internal rules or the identities of authorized approvers.

Someone permitted to read a refund preview is not automatically allowed to issue a refund. The refund command needs its own permission along with active guards.

`availableActions` in a response is only an evaluation result serving context at read time. Do not accept that list back and treat it as an authoritative capability.

### 4.3. Restrict projections by data permission

Do not serialize the entire entity and its relationship graph. A query about record status should not necessarily return bank accounts, HR documents, or all internal audit entries.

If `fields`, `include`, or relationship expansions are supported, every option must be in an allowlist and within the scope of data the caller is allowed to know. Specifying a field name is not permission to access that field.

### 4.4. Query errors must not leak out-of-scope objects

For callers not allowed to know a resource exists, return `404` per policy. For callers allowed to know the resource exists but lacking permission to view specific parts, handle according to the appropriate contract.

Do not return the owner name, amount, or status of another tenant just to explain why a query is forbidden. Logs and support tools also require appropriate permissions.

## 5. Getting business formulas and data sources right

### 5.1. Example of remaining refundable amount

In a simple model with no other adjustments:

```text
remaining refundable capacity
    = collected amount under the applicable basis
    - successfully refunded amount
    - amounts already held for pending refunds
```

Suppose 300,000 was collected, 100,000 was refunded, and 50,000 is currently held for an unfinished refund. Remaining capacity is 150,000, not 200,000.

In practice, all ledger and policy adjustments must be identified. Do not mix the gross amount paid by the customer with the net amount received by the seller after fees, or add different currencies together as the same unit.

When a refund moves from pending to succeeded, it must not be subtracted twice by being counted in both groups. Operation states and ledger entries must have consistent semantics.

### 5.2. Inventory and budgets also require distinguishing facts

If `available` already subtracts reservations, the query must not subtract reservations again. If only `onHand` exists, held quantities and any buffer rules must be accounted for.

Similarly, total paid expenditure differs from total committed but unpaid obligations. A query determining budget usability must use the quantity appropriate to the question, not just `SUM` convenient rows.

### 5.3. Quorum is not a count of APPROVE rows

An approval-context query must examine the right round, basis, effective decisions, independent identities, and roles under policy. Do not count all votes across history.

Whether a subsequent role change by an approver keeps old decisions valid must be determined by decision-validity rules. Do not assume all old votes lose meaning, nor that every recorded vote stays valid forever.

### 5.4. Missing data is not a zero value

Failing to read the ledger does not mean 0 has been refunded. Failing to load reservations does not mean all inventory is free. Failing to evaluate roles does not mean no blocking condition exists.

If a required source is missing, return a service error or an incomplete result as permitted by the contract and established read permissions. Do not return a definitive-looking number that misleads callers.

## 6. Filters, aggregations, and pagination must preserve scope together

### 6.1. Filters only narrow an already-permitted scope

`ownerId`, `departmentId`, or `scope=all` in a query are data-selection requests, not proof that the caller is permitted to view that scope.

This can be understood as:

```text
result = scope the caller is permitted to view
         intersected with valid filter conditions
```

Do not drop the permission predicate when the client omits a filter. Do not treat a missing tenant parameter as system-wide mode on a tenant-scoped endpoint.

### 6.2. Filter before counting and aggregating

If the API filters rows only after computing `totalCount`, total amount, or statistical buckets, the aggregations can leak out-of-scope data.

Apply scope conditions to the input dataset of counts/aggregations. Also check pagination metadata and suggested facet filters, not just the final item list.

### 6.3. Example query for a membership's own records

Under an illustrative policy allowing users to view only records they own:

```sql
SELECT id, state, version, created_at, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND owner_membership_id = :verified_membership_id
  AND (:validated_state IS NULL OR state = :validated_state)
ORDER BY created_at DESC, id DESC
LIMIT :validated_page_size;
```

Exact pagination syntax depends on the database system used. Tenant and membership here come from the verified context, not a self-declared owner ID trusted directly.

The count query must use the same scope. If the policy includes sharing or department-level visibility, express that full policy rather than treating the owner-only example as a universal solution.

Joins to tenant-scoped data must preserve the corresponding tenant/object link. Do not join child tables solely on a local ID that can collide across tenants.

### 6.4. Sorting, cursors, and query limits

Allowlist sort fields, and enforce limits on page size, time windows, relationship depth, and query complexity. Safe reads can still consume significant resources.

A cursor may hold position and query criteria, but it does not grant permission to read the next page. Verify current scope and cursor constraints per contract, even when the cursor is signed.

If permission or snapshot changes prevent pagination from fulfilling its guarantee, require starting over or handle according to defined semantics. Do not use an old cursor to restore lost permission scope.

## 7. Freshness and consistency of read results

### 7.1. GeneratedAt differs from dataAsOf

A newly generated response does not prove all underlying data was just updated. A projection may lag behind the write source.

Distinguish when the response was built, the timestamp/version confirmed by the source, and the projection position if used. Only publish a watermark or version when the system actually understands what it guarantees.

### 7.2. A read transaction is not automatically a system-wide snapshot

A single transaction may read two tables in inconsistent states depending on isolation level and query pattern. A snapshot contract or consistency mechanism matching the question is required.

Across multiple services, identical timestamps do not create an atomic cross-system snapshot. Freshness bounds, per-component versions, or a read model designed for the specific semantics may be needed.

### 7.3. Projection lag must not make a command trust stale capacity

A read model may tolerate lag for dashboards. A refund command must still check authoritative ledger/reservations when creating a new obligation.

Do not use a fast but stale query as the sole condition for approving, disbursing, or granting access. If a screen needs fresher information, choose a read path meeting that requirement and show a pending state when authoritative evidence is unavailable.

### 7.4. Read-your-writes and out-of-order responses

After a command commits, a read request routed to a replica may not yet see the change. The client should not assume the command failed and submit a new one.

Read-source routing, consistency bookmarks, or bounded waits fitting the architecture can fulfill the commitment. Clients should also avoid letting late-arriving stale-version responses overwrite newer results where applicable.

These mechanisms improve UX; the server must still enforce invariants when subsequent commands arrive.

## 8. Java illustration for a non-reserving refund preview

The example assumes orders and refund ledgers can be read within an appropriate local snapshot. Dependencies represent application contracts, not ready-made library APIs.

```java
RefundPreview getRefundPreview(
        UUID tenantId,
        UUID orderId,
        RefundPreviewQuery query) {

    ActorContext actor = identity.requireTenantActor(tenantId);
    validateQueryShape(query);

    return transactions.readSnapshot(() -> {
        OrderSnapshot order = orders
                .findByTenantAndId(actor.tenantId(), orderId)
                .orElseThrow(NotFound::new);

        refundReadPolicy.requireCanViewPreview(actor, order);

        RefundLedgerSnapshot ledger = refunds.readForPreview(
                actor.tenantId(), order.id());

        RefundCapacity capacity = refundRules.calculateCapacity(
                order, ledger);

        RequestedRefund requested = refundRules.validatePreviewIntent(
                query.requestedAmount(), order.currency());

        EligibilityAtSnapshot eligibility = refundEligibility.evaluate(
                actor, order, ledger, capacity, requested, clock.instant());

        return new RefundPreview(
                order.id(), order.version(), ledger.version(),
                capacity.amount(), requested.amount(), order.currency(),
                eligibility, ledger.confirmedDataAsOf(), false);
    });
}
```

Contracts that must be properly implemented:

- `readSnapshot` genuinely provides the local consistency required by the chosen database/isolation level; the method name does not create that guarantee by itself.
- `requireCanViewPreview` checks read permissions and enforces field limits before returning sensitive data.
- The ledger accurately includes collected funds, completed refunds, and active reservations under the model; do not merely sum successful rows.
- The client's requested amount is an input for evaluation, not something that alters capacity or creates a refund right.
- `refundEligibility` may return an unevaluated status if action evaluation is optional under the contract; this must never be used to skip required read permissions.
- No refund insert, reservation, payout outbox, or business state transition occurs inside this query.
- Returned timestamps/versions have clear origins and meanings. If required data is missing, do not fabricate a snapshot with a 0 amount.

### 8.1. Commands must re-verify within the write boundary

When the client requests a 100,000 refund after previewing, the command requires authentication/authorization, valid order/currency, current capacity, and atomic capacity holding/consumption.

For instance, after previewing 150,000, another refund claims 100,000. The new command must not refund 100,000 merely because the client resubmitted the preview. It must handle the new capacity per contract without silently reducing the requested amount or ignoring conflicts.

Expected versions can be used as basis-confirmation preconditions, though versions do not grant permissions. Version checks must also cover ledgers/reservations that can change without incrementing the order version.

### 8.2. To commit capacity, use an explicit commitment mechanism

If the product wants to hold capacity or a price quote for a customer, create a reservation/quote with appropriate scope and lifetime. The subsequent command validates that basis and its consumption rules.

Merely adding a `previewId` or signature to a response does not turn a preview into a reservation. The server must define what was held, for whom, and how concurrent usage is guarded.

## 9. Available actions, workflow context, and non-binding queries

### 9.1. Available actions aid the UI, not replace execution policy

A query can return `submit`, `withdraw`, or `approve` based on snapshot state and permissions. Clients use this to build clearer interfaces.

The command still re-evaluates the action against protected evidence. Never accept `availableActions` or `canApprove` back from the client as an authoritative authorization result.

Users calling the API directly without calling the query first must still undergo full checks. Queries are not a mandatory implicit authorization step that the server fails to verify.

### 9.2. Ineligibility reasons are also data that needs protection

Authorized users may be told a record is missing documents or needs re-confirmation. Do not return the identities of all approvers, personal limits, or internal rules by default to everyone viewing the record.

Design reason codes and details according to the recipient. Never use eligibility explanations to expose an API for probing other users' permissions.

### 9.3. Business queries are not workflow shortcuts

Do not mark a step as completed simply because the client called a preview or loaded a conditions page. A query can compute the next step, but it must not record that the user accepted it.

If confirmation is needed, use an explicit command with actor, basis, timestamp, and guards. "Viewed" does not automatically mean "approved".

### 9.4. Share domain code while preserving contract differences

Functions for computing capacity, validating bases, or building breakdowns can be shared between previews and commands to reduce rule drift. Commands add concurrency control and effect persistence.

Do not copy a separate formula into the frontend and treat it as the source of truth. Nor treat an old query response as a trustworthy way to reuse domain logic during a later write.

## 10. Caching, exports, errors, and auditing

### 10.1. Cache according to permissions and data sources

A response may depend on tenant, actor, data scope, filters, locale/currency, and relevant source/policy versions. A cache key containing only resource ID or URL is unlikely to be sufficient.

Never return A's cached response to B. Verify permission to receive data under the contract before serving a cached copy that might no longer be appropriate after revocation or ownership change.

If a query supports ETags/conditional responses, read permission must still be verified before returning data or `304`. An ETag is not a credential.

### 10.2. Exports involve multiple permission boundaries

An export job may be created via a command, then polled for status and downloaded as an artifact. Each step needs a policy, rather than allowing anyone who knows the job ID to download the result.

If permissions change between creation and download, handle according to a clear contract. Old artifacts must not carry broader sharing rights than the underlying source data.

### 10.3. Do not turn errors into definitive-looking numbers

Ledger errors, lagging projections, or missing required data need appropriate outcomes. Do not return `maximumRefundable = 0` as a complete fact merely to avoid API errors.

Distinguish genuinely matching zero rows from being unable to read the source. An empty list can be a valid result; it is not the right fallback for every dependency failure.

### 10.4. Observe queries without altering business state

Sensitive data access audits, processing times, data sources, and projection lag can be logged per policy. Do not log tokens, secrets, or full private responses just for debugging.

An access log does not substitute for a decision record. If reading data must create a consequential business confirmation, that is a separate action requiring explicit permission and intent.

## 11. Testing business query endpoints

| Scenario | Expectation |
|---|---|
| User queries another tenant's/owner's record | No out-of-scope data or metadata leaked |
| Has view permission but not corresponding command permission | Query stays in scope; does not grant action permission |
| Filter requests out-of-scope owner/department | Does not expand permitted dataset |
| List is filtered while count/totals remain tenant-wide | Tests detect leaks through aggregates/metadata |
| Joins child records or memberships from another tenant | No cross-tenant data mixed into results |
| Pending refunds / reservations exist | Capacity calculated accurately, neither missed nor double-subtracted |
| Projection/ledger fails or is insufficiently fresh | Does not return fake numbers as definitive facts |
| Valid preview followed by another command consuming capacity | Subsequent command still checks atomically without trusting old preview |
| Owner/role changes after `availableActions` response | Action does not use old query result to bypass permissions |
| Two votes from same user or from different rounds/bases | Quorum query does not merely count rows |
| Cursor or ETag reused across different accounts/tenants | Does not skip authorization or restore old scope |
| Large page, wide range, deep expansion queries | Resource and field limits are enforced |
| Repeated preview/polling GETs | No new reservation, decision, or operation created |
| Command commits then read hits lagging source | Behavior matches commitment; does not falsely claim command never ran |
| Valid query by authorized actor | Returns meaningful result without blocking everything to avoid errors |

### 11.1. Business-meaningful test oracles

Compute expected values from facts and independent rules rather than calling the function under test to generate expected capacity. Include cases with pending, failed, released, and completed records to catch under-counting or double-counting.

For money, verify currency/unit, breakdowns, and totals against the formula. For scope, check items, counts, aggregations, and expanded fields together.

### 11.2. Asserting the absence of hidden commands

Compare business projections before and after queries: state, basis, decisions, reservations, and operations must not change outside contract. Auxiliary logs/caches may legitimately be written.

Observe external side-effect ports when needed. A GET response with the right amount does not prove the handler did not silently initiate a refund.

### 11.3. Controlled snapshots, caches, and races

Inject mutations between related reads to test snapshot contracts rather than assuming every transaction is consistent by default. Test two accounts sharing a cache and permission changes across pages.

With real databases, isolation levels, and queries/filters, integration tests carry more weight than unit-testing a presenter alone. For HTTP/DTO/authentication, test across the actual application boundary in use.

## 12. Self-reviewing a business query contract

Before publishing the endpoint, answer:

1. What is the exact domain question, and which facts form the answer?
2. Is the result an observation/estimate, or does it commit to holding any condition?
3. How are read permissions enforced per tenant, object, and field?
4. Do filters, pagination, counts, aggregates, and joins share the same scope?
5. Does the formula include pending/reservations and avoid double-counting?
6. What do snapshot, `dataAsOf`, projection lag, and versions actually guarantee?
7. When a required source fails, does the API avoid returning fake data or opening access?
8. Could `availableActions`/preview be mistaken for authorization for a subsequent command?
9. Do caches, ETags, cursors, and export artifacts preserve data-access permissions?
10. Do tests prove both the semantic accuracy of results and the absence of hidden business effects?

A good business query answers the right question within the right scope and clearly states the limits of the read basis. Those results help users make decisions, while commands must still establish permissions, current conditions, and consistency before producing effects.
