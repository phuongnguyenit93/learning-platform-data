# Production parity test data

In the **Testing Strategy** chapter of the business logic security module, test data must reproduce the conditions under which business rules can be abused: a user from another tenant, an order whose state changed, a quote using an older policy, a refund awaiting an outcome, or two requests spending the same quota.

**Production parity test data** is test data with the necessary similarity to operational data in structure, relationships, state, history, and distribution to test a specific hypothesis. The degree of similarity must tie directly to the bug to detect and the expected outcome. One million identical records can be less valuable than two orders with different owners and identical remaining attributes.

This lesson guides building such datasets for business invariants, state machines, object-level authorization, transactions, and idempotency. All identifiers, amounts, policies, and scenarios below are synthetic examples for testing purposes.

## 1. Define parity by business risk

### 1.1. Dimensions of parity to consider

| Data dimension | What to reproduce | Bugs missed if data is overly simplistic |
|---|---|---|
| Structure | Schema, numeric types, currency, valid nulls, optional fields | Incorrect amount conversion; treating missing fields as 0 |
| Relationships | Tenant, membership, owner, line items, transactions, and parent objects | Querying by `orderId` alone without tenant scope |
| State | Draft, pending approval, approved, captured, cancelled, partially refunded | Endpoint accepts operations in invalid states |
| History | Policy versions, permission changes, prior attempts, late-arriving events | Recalculating old transactions using new policies |
| Time | Before, at, and after deadlines; time zones; revocation timestamps | Expired coupons still work; stale permissions remain active |
| Distribution | Large/small tenants, boundary values, hot resources, long histories | Tests prove only average-case behavior |
| Contention | Multiple tasks targeting the same order, quota, or intent | Two transactions jointly exceed refundable amount |
| Integration boundary | Provider identifiers, amount/currency, callbacks, retries | Confusing attempts with distinct financial transactions |

Data parity and environment parity reinforce each other. A correct fixture still fails to test database locking if the test uses a mocked repository. Conversely, using the same database engine when every resource belongs to the same user fails to expose object-level authorization bugs.

### 1.2. Write a verifiable objective

Instead of requesting "production-like data," write a specific objective:

> The dataset has two tenants, each with customers and paid orders. Both orders have identical amounts and states. When a tenant A customer sends tenant B's order ID to the refund API, the request is rejected and creates neither a reservation nor a refund command.

This objective specifies the needed data, attack action, and oracle. A full copy of operational data is unnecessary to prove that property.

For each objective, also note the limits of its evidence. Two tenants suffice for basic tenant isolation cases, yet do not prove correctness when a user belongs to multiple tenants, switches active tenants, or has permissions recently revoked.

## 2. Start from a map of rules and attack scenarios

### 2.1. Translate rules into data requirements

| Rule to protect | Minimum data | Action to test | Expected outcome |
|---|---|---|---|
| Only order owner may view order | Two customers in the same tenant, each with an order | Customer A requests B's order | No unauthorized data returned |
| No cross-tenant access | Two tenants with nearly identical data | Switch active tenant or swap `orderId` | Enforces membership and object scope |
| Requester cannot self-approve | Requester, approver, pending request | Requester calls approval endpoint | No state transition |
| Refund only captured funds | Draft, captured, cancelled orders, and failed capture | Refund same amount in each state | Only eligible state proceeds |
| Total refunds within allowed cap | Already refunded and currently reserved amounts | Two competing refund intents | Invariant holds after commit |
| Coupon matches target and limits | Private, public, expired, and redeemed coupons | Swap users, repeat requests, or reorder steps | No extra unauthorized discount |
| One intent yields one effect | Prior transaction and related attempts | Retry, duplicate callback, timeout | No duplicate charge/refund |
| Historical transactions keep fitting policy | v1 transaction alongside active v2 config | Refund or reconcile old transaction | Uses locked-in data and policy |

A list of random values cannot replace this matrix. Fake names, fake addresses, and large row counts are useful only if they participate in conditions the system actually checks.

### 2.2. Always create allowed and denied pairs

For authorization testing, a denial response is only meaningful when the target resource genuinely exists and has a valid control case:

1. The order owner accesses their own order successfully.
2. Another user attempting to access the same order is denied.
3. After denial, the order and related records remain unchanged.

If a test sends a random non-existent UUID, a `404` response only proves the resource-not-found path. It does not prove authorization checks on an existing resource. An API may intentionally return `404` on unauthorized access; the oracle must still know which fixtures exist and check persisted side effects.

Other useful pairs include active/expired coupons, pending/approved requests, active/revoked members, and available/exhausted refund quotas.

## 3. Establish a contract for the dataset

### 3.1. Choose sources based on testing needs

| Source | Suited for | What must be controlled |
|---|---|---|
| Small synthetic fixtures | Regression tests, object-level permissions, states, and boundaries | Valid relationships, clear expected outcomes |
| Seeded generator | Many combinations, long histories, distributions, and hot resources | Domain constraints, reproducibility, and size budget |
| Approved aggregate metrics | Estimating group distributions | Freshness, inference risk on rare groups, and sampling skew |
| Approved and sanitized extracts | Historical data shapes hard to synthesize | Data minimization, consistent transforms, and environment isolation |
| Synthetic or sanitized event streams | Retries, duplicate callbacks, out-of-order events | Stripping credentials and all live external endpoints |

Synthetic data is typically the right foundation for tests requiring exact oracles. When using metrics or operational extracts, retrieval and transformation processes must fall within organizationally approved boundaries; a request to write tests does not itself grant access to that data.

### 3.2. Manifest as the reproducibility contract

A manifest describes the dataset without containing secrets or real personal data. The example below is illustrative content, not a requirement to create extra files:

```yaml
datasetId: business-security-example-v1
generatorVersion: example-generator-v1
schemaVersion: example-schema-v3
seed: 84007
clock: '2030-01-15T10:00:00Z'
timezone: UTC
policyVersions:
  pricing: [price-v1, price-v2]
  refund: [refund-v1]
scenarios:
  - same-tenant-other-owner
  - cross-tenant-refund
  - partial-refund-with-reservation
  - duplicate-callback
  - historical-policy
expected:
  tenants: 2
  baselineValid: true
  externalMode: fake
```

A `seed` reproduces random choices, yet full reproducibility also requires generator version, policy versions, clock, and ordering rules. The same seed can yield different data if the algorithm or collection iteration order changes.

Do not record versions or expected counts by guesswork. Actual manifests must be validated against generated data and the migrations applied by tests.

### 3.3. Separate valid baseline data from attack requests

A standard baseline must satisfy foreign keys and data invariants. From that baseline, tests send invalid requests across the boundary under test:

- Keep tenant B's order intact in the database; tenant A client swaps `orderId` in the request.
- Keep the confirmed price intact; client sends a lower `total`.
- Keep the succeeded refund intact; resend the same intent.
- Keep the workflow pending approval; requester attempts to call the approve step.

If modifying database rows into a state unreachable through valid flows, clearly label it as **corrupted data for recovery or constraint testing**. Such tests are valuable but prove a different property than preventing an attacker from exploiting the API.

## 4. Design meaningful relationships, permissions, and states

### 4.1. Data model for authorization testing

A common model:

```text
Tenant ──< Membership >── User
Tenant ──< Order >── Owner
Order ──< Payment
Order ──< RefundIntent ──< ProcessingAttempt
ApprovalRequest ── Requester + Approver + Target
```

Connectors illustrate conceptual relationships rather than prescribing a schema. For instance, one user may hold multiple memberships instead of a single `tenantId` column on the user table.

Beyond two basic tenants, include scenarios such as:

- Two users in the same tenant owning different resources.
- One user participating in two tenants with different roles.
- A user whose membership was removed while holding an earlier login session.
- An administrator privileged in tenant A but unprivileged in tenant B.
- One user holding both requester and approver roles while policy forbids self-approving the same request.
- Resources in soft states such as locked, archived, or transferred ownership, if supported by the model.

If every fixture uses an admin account, tests may pass via broad privileges and fail to test the paths regular customers take. Principals in tests must reflect exact roles, active tenants, and the timestamp when permissions are evaluated.

### 4.2. Build states with proper history

A `PAID` state typically requires a successful capture transaction, matching currency and amount, valid capture time, and a confirmed price version. Simply writing the string `PAID` onto an empty order may omit conditions real code depends on.

Similarly, `PARTIALLY_REFUNDED` needs a successful refund; a `RESERVED` amount needs a pending task or intent; an approved request must track who approved it and whether separation-of-duties holds.

Build fixtures through domain constructors or business flows when cost-effective. For large datasets loaded directly to save time, run a domain validator and verify postconditions to avoid unrealistic baselines.

## 5. Time and versions are input data

### 5.1. Control the clock around critical boundaries

For a coupon expiring at `T`, the contract must specify whether `now < T` or `now <= T` permits usage. Derive three boundary cases matching the system's supported time precision:

| Test timestamp | Objective |
|---|---|
| Just before `T` | Confirm valid-before-expiry branch |
| Exactly `T` | Confirm inclusive or exclusive boundary rule |
| Just after `T` | Confirm expired branch |

Do not assume nanosecond precision if the database stores only milliseconds or seconds. After persistence and retrieval, timestamps may be truncated; fixtures must reflect the actual precision of the storage and API contract.

In Java, inject `Clock.fixed(...)` into services rather than letting fixtures depend on `Instant.now()`. Control all time-deciding components, including background workers or the database if expiration is evaluated there.

### 5.2. Preserve temporal relationships when shifting data

When shifting timestamps across a scenario, preserve meaningful ordering:

```text
createdAt <= approvedAt <= paidAt
paidAt <= refundRequestedAt
reservationCreatedAt <= reservationExpiresAt
eventOccurredAt may precede eventReceivedAt significantly
```

Late-arriving and out-of-order events are normal in some integrations. Tests must distinguish when an event occurred from when the application received it. Do not force all history into a monotonically increasing receipt order and conclude the system handles out-of-order callbacks.

v1/v2 policies also require clear links to transactions. For example, a transaction sold under `price-v1` keeps a v1 snapshot even while current config is v2. During a refund, the oracle determines the applicable version per contract rather than blindly picking the newest configuration.

## 6. Java example: deterministic fixtures and domain validator

The Java 17+ example below focuses on ownership and refund limits. It is a minimal in-memory schema; fixtures for a real application will also need payments, memberships, state transition history, and model-specific constraints.

In the example, all amounts are VND at scale 0, represented as `long`. `refundableMinor` is the total refundable amount under the defined policy. A `SUCCEEDED` refund has consumed quota; `RESERVED` is holding quota; `FAILED` reached a terminal failure and no longer holds quota.

```java
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class ParityFixtures {
    public enum OrderState { PAID, CANCELLED }
    public enum RefundState { RESERVED, SUCCEEDED, FAILED }

    public record Buyer(String id, String tenantId) {}

    public record Order(
            String id,
            String tenantId,
            String buyerId,
            OrderState state,
            String currency,
            long paidMinor,
            long refundableMinor,
            String pricePolicyVersion,
            Instant paidAt) {}

    public record Refund(
            String id,
            String orderId,
            long amountMinor,
            RefundState state) {}

    public record Dataset(
            Instant now,
            Set<String> tenantIds,
            List<Buyer> buyers,
            List<Order> orders,
            List<Refund> refunds) {
        public Dataset {
            tenantIds = Set.copyOf(tenantIds);
            buyers = List.copyOf(buyers);
            orders = List.copyOf(orders);
            refunds = List.copyOf(refunds);
        }
    }

    public static Dataset baseline() {
        Instant now = Instant.parse("2030-01-15T10:00:00Z");
        var data = new Dataset(
                now,
                Set.of("tenant-red", "tenant-blue"),
                List.of(
                        new Buyer("buyer-red", "tenant-red"),
                        new Buyer("buyer-red-other", "tenant-red"),
                        new Buyer("buyer-blue", "tenant-blue")),
                List.of(
                        new Order("order-red-paid", "tenant-red", "buyer-red",
                                OrderState.PAID, "VND", 100_000, 100_000,
                                "price-v1", now.minusSeconds(3_600)),
                        new Order("order-blue-paid", "tenant-blue", "buyer-blue",
                                OrderState.PAID, "VND", 100_000, 100_000,
                                "price-v2", now.minusSeconds(1_800)),
                        new Order("order-red-cancelled", "tenant-red", "buyer-red",
                                OrderState.CANCELLED, "VND", 0, 0,
                                "price-v2", null)),
                List.of(
                        new Refund("refund-done", "order-red-paid", 30_000,
                                RefundState.SUCCEEDED),
                        new Refund("refund-pending", "order-red-paid", 20_000,
                                RefundState.RESERVED),
                        new Refund("refund-failed", "order-red-paid", 40_000,
                                RefundState.FAILED)));
        validate(data);
        return data;
    }

    public static long available(Dataset data, String orderId) {
        Order order = data.orders().stream()
                .filter(candidate -> candidate.id().equals(orderId))
                .findFirst().orElseThrow();
        long usedOrReserved = data.refunds().stream()
                .filter(refund -> refund.orderId().equals(orderId))
                .filter(refund -> refund.state() == RefundState.SUCCEEDED
                        || refund.state() == RefundState.RESERVED)
                .mapToLong(Refund::amountMinor)
                .reduce(0L, Math::addExact);
        return Math.subtractExact(order.refundableMinor(), usedOrReserved);
    }

    public static void validate(Dataset data) {
        var buyers = data.buyers().stream().collect(Collectors.toMap(
                Buyer::id, Function.identity()));
        var orders = data.orders().stream().collect(Collectors.toMap(
                Order::id, Function.identity()));

        for (Buyer buyer : data.buyers()) {
            check(data.tenantIds().contains(buyer.tenantId()), "unknown tenant");
        }
        for (Order order : data.orders()) {
            Buyer owner = buyers.get(order.buyerId());
            check(owner != null && owner.tenantId().equals(order.tenantId()),
                    "owner/tenant mismatch");
            check("VND".equals(order.currency()), "unsupported currency");
            check(order.paidMinor() >= 0 && order.refundableMinor() >= 0
                    && order.refundableMinor() <= order.paidMinor(),
                    "invalid refundable amount");
            check(Set.of("price-v1", "price-v2")
                    .contains(order.pricePolicyVersion()), "unknown policy");
            check(order.state() != null, "missing order state");
            if (order.state() == OrderState.PAID) {
                check(order.paidAt() != null
                        && !order.paidAt().isAfter(data.now()), "invalid paidAt");
            } else {
                check(order.paidMinor() == 0 && order.refundableMinor() == 0
                        && order.paidAt() == null, "invalid cancelled baseline");
            }
        }
        var refundIds = new HashSet<String>();
        for (Refund refund : data.refunds()) {
            Order order = orders.get(refund.orderId());
            check(refundIds.add(refund.id()), "duplicate refund id");
            check(order != null && order.state() == OrderState.PAID,
                    "refund requires a paid order");
            check(refund.amountMinor() > 0 && refund.state() != null,
                    "invalid refund");
        }
        for (Order order : data.orders()) {
            check(available(data, order.id()) >= 0, "refund limit exceeded");
        }
    }

    private static void check(boolean valid, String message) {
        if (!valid) {
            throw new IllegalStateException(message);
        }
    }
}
```

Order `order-red-paid` has `100,000 − 30,000 − 20,000 = 50,000` VND available to reserve for new refunds. The `FAILED` entry does not reduce the remaining balance in this model. A timed-out item whose outcome is still unknown must be represented by an appropriate indeterminate/pending state, not arbitrarily marked `FAILED` to release quota.

Order `order-blue-paid` has the same captured amount in a different tenant and owner; `buyer-red-other` serves as a same-tenant, different-owner control. The fixture can test:

| Principal and request | Expectation |
|---|---|
| `buyer-red` views `order-red-paid` | Allowed if view permission belongs to order owner |
| `buyer-red-other` views `order-red-paid` | Rejected per owner-only policy |
| `buyer-red` requests refund on `order-blue-paid` | Rejected due to cross-tenant/object authorization |
| `buyer-red` refunds 50,001 on `order-red-paid` | Rejected for exceeding remaining balance |
| Two intents by owner each refunding 40,000 on `order-red-paid` | Total new reservations must not exceed 50,000 |

Principals in tests must be constructed through the mechanism appropriate to the layer under test. Service unit tests may pass mock principals; end-to-end authentication tests need to go through the test environment's login/token flow and verify claims properly.

A fixture validator catches data preparation errors, but does not replace the oracle. In quota tests, keep the expected value `50_000` independently derived from the contract; avoid calling `available(...)` as the expected value for a service that might share the same buggy formula.

The code above illustrates data organization and does not claim to have been executed in a specific project. When applying it, configure Java and adapt rules to the application's model. For example, a system permitting cancellation after capture will need different history and invariants than the simple `CANCELLED` branch in the example.

## 7. Retain both common distributions and rare risky cases

### 7.1. Build two data groups for two purposes

The **production-like distribution group** uncovers bugs caused by data shape: a tenant with huge order volume, long refund histories, an account belonging to many organizations, or hot resources receiving most traffic.

The **targeted security scenario group** reserves room for rare cases: transactions right at the cap, users who just lost permissions, coupons expiring at exact confirmation time, stale callbacks arriving after newer ones, and refund intents awaiting external outcomes.

Maintain clear labels and goals for both groups. If you increase the proportion of rare cases for security testing, do not use that proportion to infer operational incident frequency. Conversely, sampling strictly by real-world frequency may yield zero boundary cases in a short test run.

### 7.2. Preserve correlations

Generating each column independently easily produces unrepresentative data:

- A `REFUNDED` status with no corresponding capture or refund transactions.
- Multi-line orders where allocated line discounts do not sum to the order discount.
- A tenant with zero members yet owning thousands of member-created operations.
- Every request carrying a distinct idempotency key even when testing retries.
- Multi-tenant users always holding the exact same role in every tenant.

Generators should follow the business graph: create tenants, memberships, orders, and transactions; then select a valid history branch; finally emit valid or attack requests per scenario. This preserves correlations that policies actually evaluate.

One way to evolve a generator is to start from a well-understood minimal fixture, then scale tenant count, line count, and history length via parameters. Pin boundary cases and controls with explicit rules so randomness never drops them.

### 7.3. Concurrency data must create real contention

If each thread operates on a separate order, the test mainly measures parallelism. To test quota overruns, multiple tasks must target the same resource or shared aggregate constraint.

For example, with 50,000 VND remaining:

- Two distinct intents, each refunding 40,000: tests atomic reservation.
- Two submissions of the same 40,000 refund intent: tests idempotency.
- One 40,000 refund request competing with a worker completing a `RESERVED` item: tests state transitions and remaining balance calculation.
- Two different orders redeeming a coupon with one remaining use: tests coupon-level constraints extending beyond a single order.

These scenarios require distinct identifiers for intents and attempts. If a fixture collapses them into a single `requestId`, the test suite struggles to distinguish a valid retry from a new business operation.

For integration tests, use separate connections/transactions and intentional coordination points. Do not cite large record counts as proof that two operations actually crossed the contention point together.

## 8. Transform operational data while preserving test meaning

When an approved extract is genuinely needed, the goal is to retain the structure required for testing while eliminating the ability to use that data to access, contact, or identify real individuals outside authorized scope.

### 8.1. Graph-consistent transformation

| Component | Goal-aligned handling | Post-processing verification |
|---|---|---|
| IDs and foreign keys | Consistent mapping per required namespace/scope | Graph edges within the dataset still point accurately |
| Names, emails, phone numbers | Replace with synthetic values or strip if unneeded | Matches test format, never contacts real people |
| Tokens, cookies, API keys, signing secrets | Strip and issue test-environment-specific credentials | No artifacts capable of authenticating in production remain |
| Free-text content, notes, attachments | Strip or regenerate matching required structure | No sensitive data lingering in text or metadata |
| Timestamps | Shift synchronously per scenario | Preserves before/after relations, data age, and target boundaries |
| Amounts, taxes, discounts | Regenerate consistently from policy or transform while preserving invariants | Totals and allocations remain accurate |
| Provider references, URLs, webhooks | Replace with fake/sandbox identifiers and endpoints | No routing to live services |

Simply hashing an email does not guarantee anonymization: the input domain may be guessable and hash values still permit record linkage. Where consistent mapping is needed, select an organization-approved mechanism and manage keys/mapping tables separately from test data. Pseudonymized data can still be re-identified via attribute combinations or rare groups.

IDs are not always globally unique. For business keys unique only within a tenant, mapping tables must incorporate tenant and object type while preserving schema uniqueness rules. Dropping this scope can accidentally cause collisions or eliminate scenarios needed for testing.

### 8.2. Transformations that easily break tests

- Replacing every tenant with a single tenant erases authorization boundaries.
- Shifting all timestamps to the present erases expiration and history data.
- Deleting all pending refunds makes quotas look larger than operational state.
- Multiplying all amounts by a factor and rounding columns independently skews totals and allocations.
- Giving all users the same role removes authorization control pairs.
- Deleting older versions leaves tests exercising only the newest data path.
- Replacing every key and provider reference with fresh random values breaks retry/duplicate-callback relationships.

After transforming, re-run relational and domain validators and verify mandatory scenarios remain intact before using the dataset. A masked dataset that lost its attack conditions fails the parity goal.

## 9. Event replay and isolating external effects

### 9.1. Preserve identity of transactions, intents, and attempts

A test event sequence might look like:

```text
refundIntent = refund-intent-01, amount = 20000 VND
attempt-01: sent to provider, application receives timeout
providerEvent = event-01: provider confirms success
delivery-01: deliver event-01 to application
delivery-02: redeliver the same event-01
attempt-02: application retries or polls per integration contract
```

`delivery-01` and `delivery-02` are two deliveries of the same event. `attempt-01` and `attempt-02` belong to the same intent. If a generator swaps `eventId` and `refundIntentId` on every record, it creates independent activities and stops testing deduplication for this chain.

A replay schedule should specify both ordering and fault injection points:

| Step | Injected data or fault | Observed invariant |
|---|---|---|
| 1 | 20,000 refund reserved | Not available for another intent to use |
| 2 | Provider succeeds, response lost | Local state remains without final outcome |
| 3 | Success callback arrives | Converts exact reservation into succeeded refund |
| 4 | Success callback arrives again | No additional monetary effect recorded |
| 5 | Stale pending notification arrives late | Does not regress succeeded state backward |

In the fixture model from Section 6, transitioning 20,000 from `RESERVED` to `SUCCEEDED` increases `F` by 20,000 and decreases `P` by 20,000. Total `F + P` stays constant, so remaining availability stays 50,000. This dataset catches both double-counting bugs and premature quota-release bugs.

### 9.2. Create test-environment-specific identities and signatures

Replay flows must recreate the event contract using test-environment credentials. When testing callback signatures, sign using a test-only secret and add cases with bad signatures, altered payloads, or expired timestamps per contract.

A happy path with a valid test signature must not be extrapolated into proof that the application verifies production signatures accurately. Contract tests must verify the adapter interprets signed structures, encodings, and payloads properly per the system's integration contract.

Swapping target URLs, provider references, and contact details in data is one layer of defense. Runtime configuration must also select fake/sandbox adapters, test queues, and test file storage. `externalMode: fake` in a manifest only expresses intent; the environment bootstrapper must verify the corresponding execution configuration.

Fakes can record outbound commands so tests reconcile order, amount, currency, and business intent. Multiple valid HTTP attempts can occur for a single financial transaction; the oracle must distinguish attempt counts from successful effect counts.

### 9.3. Isolate runs while preserving duplication inside scenarios

Each test run can have its own namespace for tenants, identifiers, and idempotency keys. Within a scenario, retries must still reuse the exact key of the same intent. Namespace mapping must be applied consistently across all foreign keys and related events.

If jobs share a database or queue, wiping the database alone is insufficient to reset state. Old workers, caches, inbox/outbox tables, deduplication stores, and queued messages can affect subsequent runs. Choosing isolated databases/schemas/queues or scoped reset mechanisms depends on the environment; tests must know which background data is permitted to exist.

## 10. Integrate data quality into the testing workflow

### 10.1. A testable data pipeline

```text
Select risks and scenarios
        ↓
Lock schema, policy, clock, and generator version
        ↓
Generate or transform data within permitted bounds
        ↓
Validate relationships + invariants + mandatory scenarios
        ↓
Load into an isolated test environment
        ↓
Read back critical data after migration/serialization
        ↓
Execute valid operations and attack operations
        ↓
Reconcile response + persisted state + external effects
```

Reading back after loading detects mutations from column types, timestamp precision, currency normalization, or ORM mapping. For tests proving database constraints, data must pass through the corresponding real database; in-memory validators are only a supplementary check.

When slicing a small subset from a large set, keep all relationships needed by the scenario: tenant, membership, policy, line items, payments, refunds, and related events. Slicing `orders` while dropping `memberships` or payments can cause all requests to fail for missing data, masking the authorization or state bug the test aims to uncover.

### 10.2. Organize by cost and purpose

| Execution tier | Data characteristics | Objective |
|---|---|---|
| On every relevant change | Small fixed fixtures, clear oracles, allow/deny pairs | Regression for core rules and permissions |
| Selective integration | Domain-faithful history, isolated transactions, coordinated contention | Database constraints, idempotency, and async processing |
| Extended runs | Seeded generator, skewed distributions, multiple policies, long histories | Uncover subtle combinations and data-shape-dependent bugs |
| Risk-aligned pre-release checks | Data and test adapters matching release configuration | Schema, mapping, configuration, and cross-step contracts |

Not every test needs the largest dataset. Pick the smallest dataset that preserves the failure condition for fast, explainable feedback. When a generator uncovers a bug, save the seed for investigation, then distill it into a minimal regression fixture containing the root cause.

### 10.3. Evidence to retain on failure

Useful details include dataset ID, generator/schema/policy versions, seed, clock, scenario ID, synthetic identifiers, fault injection point, and before/after state. For concurrency, also record observed milestone ordering and the violated constraint; a seed alone does not reproduce thread scheduling or message delivery order.

You can compute a fingerprint from a canonical representation of synthetic data: sort by stable keys, normalize numbers and timestamps, then hash. Fingerprints confirm whether two runs used identical input data; they do not prove the data adequately represents production, nor do they sanitize sensitive data.

Limit artifacts to what investigation requires. Usually a minimized data graph and related effects are more useful than a full dump. Artifacts must also be governed according to the scope of data they contain.

## 11. Evaluate adequacy and common design pitfalls

### 11.1. Evaluate by scenario, not record count alone

A tracking sheet may record:

| Metric | Question it answers |
|---|---|
| Number of rules with data scenarios and oracles | Which rules have test evidence? |
| Allow/deny pairs by owner, tenant, role, and state | Do tests genuinely distinguish permissions and states? |
| Policy version and transaction age combinations | Is historical data tested? |
| Mandatory timestamps and boundary values | Are exact decision boundaries tested? |
| Hot resources and duplicate/out-of-order patterns | Do tests create proper concurrency and replay conditions? |
| Pre-load/post-load validator results | Do fixtures remain valid after mapping and persistence? |
| Past bugs distilled into regression fixtures | Does the dataset learn from prior incidents? |

Do not collapse these dimensions into a single "production-like" percentage without defining clear meaning and weights. Two datasets of equal size can have vastly different risk coverage. When reporting, list tested scenarios and remaining gaps.

### 11.2. Signals of false confidence

| Data/test design | Why bugs can slip through | How to improve |
|---|---|---|
| Single tenant and single user | Owner, tenant, and caller always coincide | Create different-owner same-tenant pairs and cross-tenant pairs |
| Every order is new with no history | Never hits old policy paths or partial refunds | Add historical transactions, succeeded refunds, and reservations |
| Every ID is random and always fresh | No real retries or duplicate events occur | Reuse shared business intent/event IDs per scenario |
| All users hold admin roles | Broad permissions mask missing checks for regular users | Assign principals matching each permission under test |
| Random data violates multiple invariants at once | Rejected early for unrelated reasons | Valid baseline; each scenario targets a specific condition |
| Asserting response only | DB writes or provider calls can still happen before error return | Inspect commits, reservations, outbox, and external effects |
| Expected values calculated by production helpers | Fixtures and system fail identically | Use independent results from contracts and hand calculations |
| Generator relies on system time | Test outcomes change on different days | Inject clock and record timestamps in the manifest |
| Same seed without locking generator version | Failing combinations cannot be reproduced | Record all versions and generation rules |
| Huge dataset where each task uses a separate resource | No contention on shared constraints | Design groups targeting the same order, coupon, or quota |

### 11.3. Stress-test the dataset with hypothetical bugs

Ask whether the test suite fails if the implementation:

- Drops the `tenantId` or owner condition from a query.
- Lets a requester self-approve when they also hold an approver role.
- Checks only refunded amounts and ignores reserved amounts.
- Uses the current pricing policy to recalculate a v1 transaction.
- Generates a new key when retrying after a timeout.
- Processes a stale callback as a newer state update.
- Trusts a client-supplied amount instead of the confirmed snapshot.

Without control tenants, reservations, old versions, or out-of-order callbacks in the data, many of these injected bugs will not turn tests red. That is a concrete signal to add fixtures; adding more records of the same shape will not close those gaps.

## 12. Practice exercise and completion criteria

Design a synthetic dataset for purchasing, adjustment approval, and refund flows:

1. Create two tenants; include two customers in one tenant, one customer in the other tenant, and approval roles per policy.
2. Create a 100,000 VND capture with 30,000 refunded and 20,000 reserved; record expected remaining balance as 50,000.
3. Create a cross-tenant control order with identical state and amount, plus an order ineligible for refund.
4. Add a transaction using policy v1 while current config is v2; specify the historical data required when refunding.
5. Add coupons or quotes at three timestamps around expiration using a fixed clock.
6. Describe requests swapping actors, skipping approval steps, altering prices, and exceeding quotas from the valid baseline.
7. Create two submissions of the same intent and two distinct intents competing for the remaining balance; specify which identifiers match and which differ.
8. Create a duplicated success callback and a late-arriving stale notification; verify final state and financial effect count.
9. Write a validator checking relationships, policies, timestamps, and totals; read back persisted data after loading to verify mapping.
10. Document the manifest and independent oracle per scenario; distill one scenario into a minimal reproducible fixture.

The dataset meets its goal when every mandatory scenario has an understandable baseline, clear action, appropriate controls, and evidence of persisted state plus external effects. Reproducibility must cover both data and event/task coordination where needed.

The value of production parity lies in preserving the exact relationships and conditions under which business rules can be broken. Targeted, versioned fixtures paired with independent oracles uncover bugs that datasets consisting solely of happy-path cases miss.
