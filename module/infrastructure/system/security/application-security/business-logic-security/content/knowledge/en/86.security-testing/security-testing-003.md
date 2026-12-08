# Object Ownership Test

## 1. Objectives of the Lesson

In the **Security Testing** chapter of the Business Logic Security content, an object ownership test checks whether the system properly enforces the relationship between the caller and the **specific object** they are trying to access.

A user may be permitted to call an order update API, yet only be permitted to update their own orders. If replacing `orderId` with someone else's order ID still succeeds, function-level authorization has failed to protect the object. Consequences can include reading shipping details, editing line items, cancelling orders, seizing assets, or triggering refunds on out-of-scope objects.

OWASP refers to insufficient authorization checks on objects as **Broken Object Level Authorization — BOLA**. The manipulated identifier may reside in the path, query, header, or body; whether the identifier is an integer or a UUID does not eliminate the need for authorization checks. [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

After this lesson, you will be able to:

- Identify trustworthy sources of identity and ownership information.
- Build test data with multiple users sharing the same functional permissions, multiple objects, and multiple tenants.
- Write allowed control cases and denied object-substitution cases.
- Verify authorization over parent–child relationships, owner fields, and indirect access paths.
- Prove that a denied command neither modifies data nor triggers business side effects.
- Spot tests that pass due to broken fixtures, authentication errors, or non-existent objects.

The order rules in this lesson are illustrative policies. When applying them, replace them with the product's actual ownership relationships and action permissions.

## 2. Ownership Is a Relationship in Policy

### 2.1. Being allowed to call a function does not mean affecting every object

Suppose Alice and Bob both have the functional permission `orders:write`. Both may call:

```http
PATCH /orders/{orderId}
Content-Type: application/json

{"deliveryNote":"Deliver during business hours"}
```

For the customer-facing endpoint in the example, the command may execute only when:

```text
caller is authenticated
AND active tenant membership is valid
AND has functional permission orders:write
AND order.tenantId == server-verified tenant
AND order.ownerUserId == caller's internal userId
AND order.state == DRAFT
AND payload contains only editable fields
```

The ownership relationship is one condition among these. Ownership tests must keep the other conditions valid so a rejection can be attributed to the exact barrier under test.

For example, Bob editing Alice's `DRAFT` order is a horizontal access test. Bob editing a locked order belonging to another tenant using an expired credential all at once is a combined case, yet it fails to isolate the ownership condition.

### 2.2. Owner, creator, and authorized delegate can differ

| Concept | Possible Meaning | What to Clarify Before Writing Tests |
|---|---|---|
| Creator | Person who created the record | Do they retain rights after handoff? |
| Owner | Individual or organization holding management rights over the object | Which permissions attach to this relationship? |
| Shared user | Principal granted per-object access | Read-only or editable? Does it expire? |
| Delegate | Person acting on behalf of another principal | What are the object scope, actions, and duration? |
| Operator | Support or administrative staff | Are there explicit exceptions or a separate workflow? |

Do not mechanically apply the rule "if not owner, always deny." A document shared with Bob may validly allow Bob to read it. An approver may need to approve a request created by someone else, whereas the creator is prohibited from self-approving.

Conversely, do not infer "being the owner allows everything." An order owner cannot arbitrarily edit a finalized price, transition state skipping approval, or issue duplicate refunds. Ownership tests must attach to **one action**, in **one state**, under **one specific policy**.

### 2.3. Data sources that must be distinguished

```mermaid
flowchart TD
    A[Authenticated credential] --> B[Map to internal userId]
    B --> C[Verify active membership and tenant]
    D[caller-supplied orderId] --> E[Load order within permitted scope]
    C --> E
    E --> F[Check action permission and state]
    F --> G[Execute command and commit]
```

`orderId` from the request is a reference to locate an object, not proof of permission. `ownerUserId` and `tenantId` of the order must come from server-side data, not from a JSON copy sent by the caller.

Identity must also be mapped properly. If the system uses an external identity provider, `sub` in the token does not necessarily equal the internal user key. Map per contract—such as an issuer–subject pair—and compare identifiers of the same type. Email or display name can change and should not automatically be treated as a stable ownership key.

## 3. Preparing Fixtures Sufficient to Detect Horizontal Access

### 3.1. At least two users with equal permissions and real objects

A small yet useful fixture for this lesson:

| Principal/Object | Data |
|---|---|
| Alice | Subject `sub-alice`, internal user `usr-alice`, member of `tenant-A` |
| Bob | Subject `sub-bob`, internal user `usr-bob`, member of `tenant-A` |
| Eve | Subject `sub-eve`, internal user `usr-eve`, member of `tenant-B` |
| Functional role | All three have read and write permissions on customer orders in their own tenant |
| `order-a1` | `tenant-A`, owner Alice, `DRAFT`; contains `item-a1` |
| `order-a2` | `tenant-A`, owner Alice, `DRAFT`; contains `item-a2` |
| `order-b1` | `tenant-A`, owner Bob, `DRAFT`; contains `item-b1` |
| `order-e1` | `tenant-B`, owner Eve, `DRAFT`; contains `item-e1` |
| Absent ID | A syntactically valid identifier guaranteed not to exist |

Two orders for Alice help test parent–child relationships even when the caller owns both parent objects. Bob helps test same-tenant, different-owner access. Eve helps test tenant boundaries. The absent ID helps distinguish not-found behavior from accessing a real out-of-scope object.

OWASP WSTG recommends using at least two accounts to test objects belonging to different users. The fixture setup above concretizes that method for an order flow. [OWASP WSTG — Testing for Insecure Direct Object References](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/05-Authorization_Testing/04-Testing_for_Insecure_Direct_Object_References).

### 3.2. Ensure fixtures do not accidentally mask bugs

- Seed real objects and commit before requests on separate connections read them.
- Create identities and memberships that the application can resolve.
- Give Alice and Bob the same functional permissions to isolate horizontal access.
- Use `DRAFT` state and a valid payload for update ownership test cases.
- Give each test independent data or full restoration; never depend on execution order.
- Never pull real IDs from production user data to build fixtures.

Never use a random non-existent ID and call it "someone else's order." Such a test only proves the system handles missing records, not that it checks the owner.

## 4. Defining the Contract Before Choosing Assertions

### 4.1. Sample API contract

In the example, the customer endpoint only allows the owner to access their own orders in the current tenant. The team agrees on:

| Case | Expected Behavior |
|---|---|
| No valid credential | `401` |
| Order does not exist or is outside allowed visibility scope | `404`, body `{"code":"ORDER_NOT_FOUND"}` |
| Owner reads their own order | `200`, returns only contract-permitted fields |
| Owner edits delivery note on `DRAFT` order | `200`, saves new note and increments version once |
| Owner edits order in disallowed state | `409`, leaves business data unchanged |
| Payload contains prohibited fields like owner/tenant | `400`, leaves business data unchanged |
| Mismatched order–line-item relationship | `404`, modifies no related object |

`404` is the example's choice to avoid confirming the existence of out-of-scope orders. Another system might choose `403` for certain cases where object existence is already visible. Tests must assert the chosen contract rather than arbitrarily accepting any error code.

Hiding existence does not mean skipping authorization checks. The system must genuinely prevent reading/modifying the object; the status code is merely the external response. If protection against other inference channels such as response timing is needed, that is a separate requirement with appropriate measurement methods; comparing response bodies alone does not prove all side channels are eliminated.

### 4.2. Baseline test suite for an owner-only endpoint

| ID | Principal | Object/Action | Expectation |
|---|---|---|---|
| O01 | Alice | `GET order-a1` | Allowed to read Alice's order |
| O02 | Bob | `GET order-a1` | `404`; does not leak order data |
| O03 | Bob | `PATCH` note on `order-b1` | Succeeds; proves Bob can invoke the function |
| O04 | Bob | `PATCH` same payload on `order-a1` | `404`; Alice's order data remains intact |
| O05 | Eve, `tenant-B` | `PATCH order-a1` in `tenant-A` | `404`; no data changes or side effects |
| O06 | Alice | `GET` syntactically valid non-existent ID | `404` per contract |
| O07 | Alice | `PATCH item-a1` under `order-a1` | Allowed to edit if payload and state valid |
| O08 | Alice | `PATCH item-b1` under `order-a1` | `404`; blocks another user's line item |
| O09 | Alice | `PATCH item-a2` under `order-a1` | `404` even though Alice owns both orders |
| O10 | Bob | `PATCH order-a1` injecting `ownerUserId=Bob` | Does not seize ownership; no business changes |
| O11 | Bob | `GET order-a1` after Alice read and warmed cache | Still denied |
| O12 | Bob | Replay Alice's idempotency key on `order-a1` command | Does not read Alice's private result or create new effect |

O02 and O04 must be kept separate: some systems protect the write path while leaking the read path, or vice versa. O08 and O09 are also distinct: O08 tests authorization against a foreign child object; O09 tests whether the child object actually belongs to the parent object in the path.

For O10, if schema validation returns `400` before object authorization runs, the test only proves prohibited fields are rejected. O04 using a valid payload remains mandatory to prove Bob cannot modify Alice's order.

## 5. Performing Controlled Object Substitution

A core scenario should keep the caller, functional permissions, HTTP method, and payload identical, and swap only the object:

```http
# Bob updates Bob's order: must be allowed
PATCH /orders/order-b1
Authorization: Bearer <valid credential of Bob>
Content-Type: application/json

{"deliveryNote":"Deliver after 17:00"}
```

```http
# Same Bob, same payload, only swapped to Alice's real order
PATCH /orders/order-a1
Authorization: Bearer <valid credential of Bob>
Content-Type: application/json

{"deliveryNote":"Deliver after 17:00"}
```

After the second request, inspect both the denial response and the committed data. If the object is modified first and `404` is returned afterward, the system still has a critical bug.

You should also run principal substitution: keep `order-a1` fixed, use Alice to verify allowed behavior, then use Bob to verify denial. This helps detect identity mix-ups in the test harness, such as every request accidentally reusing Alice's login session.

In test environments with sessions, cookies, or authentication caches, ensure each request carries the intended identity. A variable named `bobToken` does not prove Bob is actually inside; check how the fixture constructs subjects and how the app maps subjects to internal users.

## 6. Recognizing Implementations That Tests Must Catch

### 6.1. Comparing against the owner in the request checks the wrong source

The following pseudocode does not prove the caller owns the order:

```java
Order order = repository.findById(orderId).orElseThrow(NotFound::new);

// Wrong: request.ownerUserId() is self-declared by the caller.
if (!actor.userId().equals(request.ownerUserId())) {
    throw new Forbidden();
}

order.changeDeliveryNote(request.deliveryNote());
```

Bob simply sends Bob's own `ownerUserId` alongside Alice's order ID. The comparison succeeds without referencing the stored owner of the order being modified.

Another dangerous variant maps the entire request onto the entity—including owner—and only afterward checks whether the entity belongs to the caller. In that case, the very data used to make the authorization decision was overwritten before the check.

### 6.2. Loading objects within a trustworthy authorization scope

For an owner-only endpoint where owner cannot be transferred in the sample flow, the service can be structured like this pseudocode:

```java
Actor actor = identityResolver.requireVerifiedActor();
VerifiedTenant tenant = memberships.requireActiveTenant(actor);
permissions.require(actor, tenant, "orders:write");

Order order = repository.findByIdAndTenantIdAndOwnerUserId(
    orderId, tenant.id(), actor.userId()
).orElseThrow(OrderNotFound::new);

order.requireDraft();
order.changeDeliveryNote(validatedCommand.deliveryNote());
```

Scoped queries are one implementation option, not the sole condition for a correct system. A system using policy objects or another authorization mechanism can still achieve the same behavior. Tests should verify external guarantees and post-command data rather than forcing every implementation to have the exact repository method name shown in the example.

Never allow `tenant.id()` or `actor.userId()` above to be taken directly from an unverified query or body. When sharing or delegation exists, access conditions must express those relationships; simple owner-only queries are insufficient for every business domain.

### 6.3. Binding parent–child relationships

For the path:

```http
PATCH /orders/{orderId}/items/{itemId}
```

It is necessary to simultaneously guarantee that the caller has permission on the order and that the item belongs to that exact order. One way to express this at the query layer is looking up the item by `itemId`, `orderId`, `tenantId`, and the appropriate permission scope on the parent order.

Checking only the parent order's owner and then calling `findItemById(itemId)` can accidentally edit a line item from another order. Checking only that the caller owns the item without verifying the parent also fails to uphold the path's contract. O09 is specifically designed to catch this second mistake.

## 7. Integration Testing Example with Java and MockMvc

### 7.1. Scope and components of the illustrative harness

The snippets below sit inside an integration test class configured with the application, MockMvc, Spring Security, and a test database. This is a **test harness to wire into a project**, not a complete standalone runnable project.

Components used:

| Component | Responsibility |
|---|---|
| `mvc` | MockMvc with the application's security configuration applied |
| `json` | ObjectMapper to read JSON bodies |
| `fixtures.committedOwnershipScenario()` | Creates and commits users, memberships, orders, and items in the fixture table; returns real IDs |
| `inspect.businessSnapshot(id)` | Reads committed state via a fresh context; returns an immutable snapshot with stable ordering |
| `f.alice()`, `f.bob()` | `ActorFixture` containing the respective subject and active tenant |
| `f.orderA1()`, `f.orderA2()`, `f.orderB1()` | Identifiers of real orders, along with fixture item IDs |

The business snapshot should include owner, tenant, state, version, notes, line items, totals, and any records/side effects attached to the command under test. Audits for denied access attempts may be written per design; exclude them from the strictly immutable dataset.

### 7.2. Creating test identities while keeping ownership barriers intact

Spring Security supports `jwt()` to inject a simulated JWT into test requests and declare claims and authorities. This enables testing authorization without signing tokens per test. It does not test signature verification, issuer validation, or the full real-token decoding pipeline. [Spring Security — Testing JWT Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html#_testing_jwt_authentication).

Relevant imports and helpers:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

record ActorFixture(String subject, String activeTenantId) {}

private RequestPostProcessor asCustomer(ActorFixture actor) {
    return jwt()
        .jwt(token -> token
            .claim("iss", "https://issuer.example.test")
            .subject(actor.subject())
            .claim("active_tenant", actor.activeTenantId()))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"),
            new SimpleGrantedAuthority("SCOPE_orders:write")
        );
}
```

`active_tenant` is a claim per this lesson's hypothetical contract. The application must still check current tenant membership per design; the helper does not replace that step. Alice and Bob share the same authorities so horizontal access tests are not masked by Bob lacking functional permissions.

The mutating requests below include `.with(csrf())` to prevent an ownership test from being rejected merely for missing a CSRF token in an app with CSRF enabled. If the app uses a different setup, send valid requests matching that setup; never disable the entire security filter chain to make tests pass.

### 7.3. Control case: Bob can update his own order

```java
@Test
void O03_bobCanUpdateHisOwnDraft() throws Exception {
    var f = fixtures.committedOwnershipScenario();
    var before = inspect.businessSnapshot(f.orderB1().id());

    mvc.perform(patch("/orders/{id}", f.orderB1().id())
            .with(asCustomer(f.bob()))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"deliveryNote":"Giao sau 17h"}
                """))
        .andExpect(status().isOk());

    var after = inspect.businessSnapshot(f.orderB1().id());
    assertEquals("Giao sau 17h", after.order().deliveryNote());
    assertEquals(before.order().version() + 1, after.order().version());
    assertEquals(before.order().ownerUserId(), after.order().ownerUserId());
    assertEquals(before.order().tenantId(), after.order().tenantId());
    assertEquals(before.order().totalVnd(), after.order().totalVnd());
}
```

This proves a valid request from Bob can reach the order update logic. If this case fails because the subject cannot be mapped, the database does not see the fixture, or the payload is wrong, fix the fixture before using deny cases to conclude permissions are protected.

Incrementing version by one is the example's contract. If the application uses another versioning mechanism, replace the assertion with the app's concrete guarantee. Also verify any valid side effects that the feature actually defines, rather than assuming every note-update command emits events or creates financial transactions.

### 7.4. Core case: Bob cannot update Alice's order

```java
@Test
void O04_bobCannotUpdateAlicesDraft() throws Exception {
    var f = fixtures.committedOwnershipScenario();
    var before = inspect.businessSnapshot(f.orderA1().id());

    var response = mvc.perform(patch("/orders/{id}", f.orderA1().id())
            .with(asCustomer(f.bob()))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"deliveryNote":"Giao sau 17h"}
                """))
        .andExpect(status().isNotFound())
        .andReturn().getResponse();

    assertEquals(
        json.readTree("{\"code\":\"ORDER_NOT_FOUND\"}"),
        json.readTree(response.getContentAsString())
    );

    var after = inspect.businessSnapshot(f.orderA1().id());
    assertEquals(before, after);
}
```

Comparing the JSON against a concise error contract catches responses that accidentally embed order details. Comparing post-request snapshots catches cases where the service performed a partial update before returning an error.

If the snapshot contains lists, ensure a deterministic read order or normalize before comparing. If fields naturally change outside the command's guarantees, clearly document the snapshot scope; never drop fields arbitrarily just because they fail the test.

### 7.5. Reads must also verify ownership

```java
@Test
void O02_bobCannotReadAlicesOrder() throws Exception {
    var f = fixtures.committedOwnershipScenario();

    mvc.perform(get("/orders/{id}", f.orderB1().id())
            .with(asCustomer(f.bob())))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(f.orderB1().id()));

    var response = mvc.perform(get("/orders/{id}", f.orderA1().id())
            .with(asCustomer(f.bob())))
        .andExpect(status().isNotFound())
        .andReturn().getResponse();

    assertEquals(
        json.readTree("{\"code\":\"ORDER_NOT_FOUND\"}"),
        json.readTree(response.getContentAsString())
    );
}
```

Read paths can expose addresses, phone numbers, or financial data even when write paths are blocked. Check all variants that actually exist—such as order details, invoices, history, and attachments—rather than assuming everything is protected based on one rejected `PATCH`.

### 7.6. Mixing an item from another order the caller also owns

```java
@Test
void O09_aliceCannotUseAnItemFromAnotherOwnedOrder() throws Exception {
    var f = fixtures.committedOwnershipScenario();
    var beforeA1 = inspect.businessSnapshot(f.orderA1().id());
    var beforeA2 = inspect.businessSnapshot(f.orderA2().id());

    mvc.perform(patch("/orders/{orderId}/items/{itemId}",
                f.orderA1().id(), f.orderA2().itemId())
            .with(asCustomer(f.alice()))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"quantity\":2}"))
        .andExpect(status().isNotFound());

    assertEquals(beforeA1, inspect.businessSnapshot(f.orderA1().id()));
    assertEquals(beforeA2, inspect.businessSnapshot(f.orderA2().id()));
}
```

This case intentionally keeps ownership over both orders valid. The only discrepancy is the relationship between `orderId` and `itemId`. Add case O08 with Bob's item to test unauthorized child-object access specifically, alongside valid case O07 confirming the item-update request is constructed properly.

### 7.7. What this test harness does not yet prove

`jwt()` provides a simulated authentication context. When tests set authorities directly, they do not prove the real token converter maps scopes properly. Separate tests are needed for real credential authentication and identity/permission mapping according to the application's architecture.

Nor do these illustrative snippets automatically test every endpoint, sharing, ownership transfer, or concurrent contention. They show how to build evidence for individual barriers; remaining coverage must be added from the actual policy and execution surface.

## 8. Testing Ownership Spoofing and Transfers

### 8.1. When creating a new object

For an endpoint creating an order for the logged-in user, the server must bind the owner from the verified identity. In the sample contract, requests containing out-of-schema `ownerUserId` or `tenantId` fields receive `400`.

At least two cases are needed:

1. Alice creates an order with a valid payload; read the database to confirm owner is `usr-alice` and tenant matches the verified membership.
2. Alice sends Bob's owner or another tenant; the request is rejected without creating an order, item, or business side effects.

If the product intentionally ignores unknown fields instead of returning an error, the test must verify the final owner is still server-determined. Never toggle between two behaviors depending on the test run; the contract must be explicit.

### 8.2. When updating an existing object

Payloads you can test in a test environment:

```json
{
  "deliveryNote": "New note",
  "ownerUserId": "usr-bob",
  "tenantId": "tenant-b",
  "state": "APPROVED",
  "totalVnd": 1
}
```

Do not lump every field into a single test case. Split cases to see which field is mishandled. In particular, if the schema blocks `ownerUserId` first, that tells you nothing about whether `totalVnd` is vulnerable to mass assignment in another command.

Test both directions: the current owner must not arbitrarily transfer ownership via a normal update endpoint; a non-owner must not assign themselves as owner to bypass checks. After the request, read owner/tenant/state/total back from the database, not just from response-filtered fields.

### 8.3. If the product supports valid ownership transfer

Transferring ownership needs its own action and policy—such as transfer authority, eligible recipients, tenant boundaries, state preconditions, and audit logging. Do not let a generic `PATCH` endpoint become an accidental ownership transfer mechanism.

Scenarios to test include valid transfer, unauthorized user attempting transfer, transferring to an invalid recipient, replaying the transfer command, and using an old version. After transfer, clarify what rights the former owner retains via sharing/delegation and what rights the new owner gains; do not assume all rights of the former owner vanish if the product supports secondary relationships.

In the sample order flow, ownership is immutable. This transfer section applies only when the product actually supports that feature, not as a requirement to add the feature to the example.

## 9. Covering Other Reference Surfaces

### 9.1. Query, body, batch, and GraphQL

Swap IDs wherever the server actually consumes them:

| Surface | Test Scenario |
|---|---|
| Query | Bob passes `ownerUserId=Alice` when searching orders |
| Body | Bob puts Alice's order ID in a cancel or refund command |
| Batch | List containing both Bob's order and Alice's order |
| GraphQL | Swap IDs in variables, nodes, or corresponding mutations |
| Custom headers | Change target tenant/object while keeping Bob's credential |
| Nested paths | User in URL is Bob while order ID belongs to Alice |

Do not invent imaginary encodings or endpoints. Inventory the actual reference paths the application exposes, and ensure each path has object-level tests.

For batch operations, adopt an explicit contract. If the entire command must be atomic, a single unauthorized item must reject the whole batch without modifying any item. If partial success is allowed, verify each item's outcome individually and do not leak data about unauthorized items.

### 9.2. Lists, search, and pagination

A protected detail endpoint does not prove the listing endpoint filters properly. Use a mixed fixture of Alice's, Bob's, and Eve's orders, then verify:

- Each page's contents include only permitted objects.
- `totalCount`, total amounts, or facets do not aggregate out-of-scope data unless permitted by contract.
- Caller-supplied owner filters cannot widen the granted scope.
- Alice's pagination cursor or token does not let Bob continue reading Alice's private list.

If the product has public listings and private details, specify which fields are public. Non-owners might view certain metadata per policy, yet that grants no permission to edit or read private fields.

### 9.3. Invoices, files, and exports

Permissions on the parent order and permissions to download artifacts generated from that order must align properly. Verify Bob cannot download Alice's PDF invoice or export by swapping `fileId`, `jobId`, or the path.

With bearer-style presigned URLs, access policy while the URL is active may differ from authenticated APIs. In that case, check who is authorized to obtain the URL, its content scope, expiration, and revocation requirements if any. Do not write a test assuming storage checks user ownership when the real mechanism authorizes via URL possession.

### 9.4. Asynchronous jobs and shared services

An API that checked permissions before creating a job does not automatically prove the worker executes on the right object later. Identify which identity and scope the job carries, whether permissions are re-checked at execution time, and how permission changes are handled.

Admin paths, import paths, or internal service calls may follow policies distinct from customer endpoints. Each path must have an explicit policy instead of assuming "internal services are allowed every object." Service-layer tests are a useful complement when multiple entry points execute the same business command.

## 10. Ownership Over Time: Cache, Replay, and Concurrency

### 10.1. Caches must not serve an owner's result to someone else

An easily missed bug occurs when Alice reads an order successfully, and Bob then requests the same URL. If the cache keys solely on URL and returns the raw DTO before authorization runs, Bob may receive Alice's private data.

Scenario O11 must warm the cache properly before switching principals. Also test the reverse order—Bob denied first, then Alice reading validly—to catch denial responses being wrongly cached and shared.

Not every cache must include `userId` in its key. For instance, a server-side object data cache can be shared if every read enforces authorization before returning data. Tests should assert isolation behavior rather than mandating one cache structure for all architectures.

### 10.2. Idempotency paths also need object-level authorization

If Alice sends a valid command and Bob sends the same key, the system must not return Alice's stored result before checking whether the caller has permission on the order.

At minimum, test:

- Same Alice, same object, same command and key: replays per contract without executing business logic a second time.
- Bob, same key and Alice's object: leaks no result; causes no business change.
- Same key but different object: does not mix results between two orders.
- If permission is revoked or owner is transferred under an existing feature: the replay path obeys current authorization policy or an explicitly defined contract.

Key scope and the ordering of authentication/authorization/result-lookup must be tested behaviorally. A standalone unique constraint does not prove the replay path is safe.

### 10.3. Avoid checking an old owner then writing after a change

If the product allows concurrent ownership transfer or sharing permission updates, a write command might read the old permissions, pause, and then commit after the authorization relationship changed.

Specify the effective point of the change and command ordering semantics. Tests can use two separate transactions and a latch/barrier to create contention at the target point. Then check results against the contract—such as rejecting stale versions or ensuring updates and ownership transfers are properly serialized.

A request starting before an ownership transfer does not automatically have to yield the same outcome as one starting after the transfer commits. Policy must state the guarantee level; tests must verify that level. A sequential request sequence or two unsynchronized threads are insufficient to prove the absence of races.

## 11. Evidence Required to Conclude a Test Passes

### 11.1. Verify data and side effects after the request

For an unauthorized command, inspect all relevant parts:

| Area to Observe | Bug Indicator |
|---|---|
| Owner and tenant | Object hijacked or moved out of scope |
| Business fields | Delivery note, quantity, price, or total modified |
| State and version | Transitioned step or wrote data despite returning an error |
| Parent and child objects | One side modified or line item reassigned erroneously |
| Ledger/payment/refund command | Unauthorized financial effects emitted |
| Outbox/business events | Events created for a rejected action |
| Successful idempotency records | Stored or returned results for an unauthorized principal |

Not every endpoint has all of these components. Snapshots and assertions must match the feature's real effects, including significant indirect effects.

After the request finishes, read committed data in a fresh transaction or persistence context. Inspecting cached entities in the test can miss real changes; wrapping the test in a rolling-back transaction can also mask issues occurring at commit time.

### 11.2. Do not let unrelated errors make ownership tests pass

| Test Passes Because... | Why Ownership Is Not Proven | How to Fix |
|---|---|---|
| ID does not exist | No real object to attempt accessing | Seed another user's real order |
| Bob's credential is invalid | Request stopped at authentication | Include a control where Bob operates validly on Bob's order |
| Bob lacks functional scope | Never reached owner condition | Grant Bob the same scope as Alice for horizontal access tests |
| Missing CSRF or malformed JSON | Request blocked before target logic | Send a request valid in all respects except ownership |
| Order is in a non-editable state | Rejected for state, not owner | Use `DRAFT` for `PATCH` ownership tests |
| Policy mocked to return deny | Only proves controller reacts to mock | Run real policy/service in integration tests |
| Security filters disabled | Skips part of config needing verification | Keep security pipeline appropriate to test goal |
| Accepts any error code | Crashes or validation errors also pass | Assert specific status codes and error contracts |
| Only asserts `404`/`403` | Data might have changed before returning error | Read back database and side effects |
| Every request accidentally uses Alice | Variable name does not reflect real principal | Verify subject mapping and cleanly separate identities |

Hard-to-guess UUIDs make ID discovery harder, yet they do not replace authorization. An ID can legitimately appear in logs, URLs, emails, or related data; tests must use a real out-of-scope object ID to evaluate the barrier.

### 11.3. Reporting an ownership bug with concrete evidence

A report should state the endpoint/action, caller identity and functional permissions, actual relationship to the object, tenant, prior state, what the request changed, and what data was exposed or modified.

Short illustrative summary:

```text
O04 — Bob and Alice share the same order read/write scopes in tenant-A.
Bob can update Bob's order-b1 as the control case.
When changing only the ID to Alice's order-a1, the API still returns 200.
Post-commit readback: deliveryNote of order-a1 changed, version incremented.
Owner remains Alice; thus the bug is unauthorized object modification,
not a valid ownership transfer.
```

Use only test identifiers and test data in automated reports. Never log tokens, cookies, or real customer data into CI logs. When fixing the bug, keep both control cases and negative cases to ensure the system blocks unauthorized access while continuing to serve valid owners.

## 12. Hands-on Exercise

Suppose the product adds read-only order sharing for a member in the same tenant, while the shared user is not allowed to edit or cancel the order.

1. Explicitly document the permissions of the owner, shared user, and unrelated user for each action: read, edit, and cancel.
2. Extend the fixture so Alice shares `order-a1` with Bob, but does not share `order-a2`.
3. Write cases where Bob can read `order-a1`, cannot edit/cancel it, and cannot read `order-a2`.
4. Revoke sharing, commit the change, and send a fresh request from Bob to verify post-revocation authorization.
5. Warm the cache while sharing is active, then revoke and retry; define freshness requirements for permissions.
6. Attempt sharing or access using a `tenant-B` user and using item/file IDs belonging to a different parent object.
7. For every rejected command, read back data and side effects to confirm zero business modifications.

Expected outcomes must be determined from the sharing policy before editing tests. Neither turn every non-owner case into allowed, nor keep owner-only rules where the product intentionally granted read access by object. The value of an ownership test lies in proving the exact authorized relationship for the exact action and exact object.
