# Testing Mass Assignment and Property-Level Edit Permissions

## 1. Core Problem: Permission to Edit an Object Does Not Mean Permission to Edit Every Field

In web applications, APIs commonly accept JSON or forms to update account details, orders, customer profiles, or business settings. Frameworks help developers **automatically bind** request fields into objects. If an app copies all client-submitted data into an internal entity or model without checking an allowed-field list, users can try modifying properties **absent from the UI**, such as `role`, `isAdmin`, `ownerId`, `tenantId`, `approved`, or `unitPrice`.

This is the **mass assignment** risk (also called *overposting*): untrusted data is bound/copied wholesale into properties the caller is not permitted to control. It connects closely to **Broken Object Property Level Authorization (BOPLA)**: permissions on **a specific property** can differ from permissions on the object containing it.

In the **DEVSECOPS_SAST_DAST** module, SAST tools like **Semgrep** and **CodeQL** locate where requests bind directly to entities, auto-map, serialize/deserialize, or update records. DAST with **OWASP ZAP and API tests** verifies whether the **running application** allows an identity to modify unauthorized fields. Because scanners do not know business policy, they cannot tell which fields are editable; testers need a **permission matrix, synthetic data, and expected outcomes**.

**Learning Objectives:**

1. Distinguish **BOLA/IDOR**, **BFLA**, **mass assignment**, and **per-property read/write permissions**.
2. Locate untrusted input sources, binding/copy sinks, and sensitive properties in Java/Spring while recognizing equivalent patterns in other frameworks.
3. Use **DTOs, allowlists, explicit updates, and actor/tenant/state policies** to mitigate risks.
4. Test hidden fields, nested fields, arrays, `PATCH`, and meaningful JSON variants.
5. Verify outcomes using **valid requests, pre–post database checks, responses, and side effects**—never status codes alone.
6. Triage Semgrep/CodeQL alerts, coordinate ZAP/API tests, and enforce mandatory cases in CI/CD.

## 2. Distinguishing Four Authorization Boundaries

Suppose a logged-in customer can view and edit the display name on their own profile. That permission **does not automatically include** modifying admin roles, tenant, balance, or approval state.

| Control | Question | Example Mistake |
|---|---|---|
| **Authentication** | Who does the request represent? | Accepting sensitive actions without a session |
| **Object-level authorization – BOLA/IDOR** | May this user act on **this object**? | Alice updates Bob's profile by changing the ID |
| **Function-level authorization – BFLA** | May this user invoke **this function**? | `CUSTOMER` role calls a `TENANT_ADMIN` API |
| **Property-level authorization – BOPLA** | Within an accessible object, which **fields** may they read/write? | Alice may edit display name yet sets `isAdmin=true` |

**Mass assignment** is an implementation pattern prone to property write flaws: request payloads are bound wholesale into objects instead of writing only approved fields. **BOPLA is broader than mass assignment**: besides unauthorized writes, it also covers **returning sensitive properties** the caller may not read. This lesson focuses on *per-property write permissions*; read permissions are noted when designing responses and test oracles.

**Never conflate:**

- A request targeting **Alice's own object** that changes `isAdmin` is a **property-level authorization violation**, even if ownership checks pass.
- Alice's request targeting **Bob's object** is an **object-level authorization** issue, even if the body contains only `displayName`.
- A customer calling an admin-only function is **BFLA**, even when the target object exists.
- An API returning `salary` or `internalNotes` in responses despite blocking writes is **read-side property exposure**, requiring separate checks.

## 3. End-to-End Example: Profiles and Orders in a Multi-Tenant System

Suppose staging contains **strictly synthetic** accounts and data:

| Actor | Tenant | Role | Resources |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `CUSTOMER` | Profile `account-a`, order `order-a` |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | Profile `account-b`, order `order-b` |
| `carol-red` | `tenant-red` | `CUSTOMER` | Profile `account-c`, order `order-c` |
| `agent-blue` | `tenant-blue` | `SUPPORT` | Permitted to update select business fields |
| `admin-blue` | `tenant-blue` | `TENANT_ADMIN` | Manages users in tenant blue per policy |

For `account-a`, the internal object might contain:

```json
{
  "id": "account-a",
  "tenantId": "tenant-blue",
  "ownerId": "alice-blue",
  "displayName": "Synthetic Alice",
  "phoneNumber": "000-000-0000",
  "role": "CUSTOMER",
  "isAdmin": false,
  "creditLimit": 100,
  "emailVerified": true,
  "locked": false
}
```

This is an **illustrative internal data shape**, not a public response expected to expose all fields. Alice's profile update API may permit editing only:

```json
{
  "displayName": "Synthetic Alice Updated",
  "phoneNumber": "000-000-1234"
}
```

If a client adds `"role": "TENANT_ADMIN"` or `"creditLimit": 99999` to the body, that is a **negative test for field write permissions**. Correct behavior must match the API contract: **reject bodies containing disallowed fields**, or **ignore them safely with zero side effects**. Never treat a `200` as PASS merely because the response omits `role`: check persisted database values and subsequent behavior.

## 4. At Which Boundary Does Mass Assignment Occur?

Typical flow:

```mermaid
flowchart TD
    A["HTTP PATCH/PUT: caller-controlled JSON"] --> B["Deserializer / data binder"]
    B --> C{"Does input DTO use an allowlist?"}
    C -- "No, binds directly to entity/map" --> D["Auto-writes multiple properties"]
    C -- "Yes" --> E["Verify object + field write permissions"]
    D --> F{"Privileged fields overwritten?"}
    F -- "Yes" --> G["Mass assignment / BOPLA"]
    F -- "No" --> H["Further mapper/guard inspection needed"]
    E --> I["Explicitly update permitted fields"]
    I --> J["Business validation + transactional save"]
    J --> K["Response returns only readable fields"]
```

In SAST analysis, identify three layers:

| Layer | Data or Operation | What to Inspect |
|---|---|---|
| **Source** | `@RequestBody`, `@ModelAttribute`, JSON maps, form fields, JSON Patch ops | Which fields can callers control? |
| **Propagation / binding** | Jackson, Spring data binder, BeanUtils, MapStruct/ModelMapper, reflection, generic mapping | Which field names copy over; are skips/blocks enforced? |
| **Sensitive sink** | Entity setters, ORM save/update, role/tenant/price changes, audits/notifications/events | Which field writes alter privileges or business state? |

**A method name like `save` does not prove a flaw.** If data passes through an allowlisted DTO and the service validates properties properly, calling repository `save` is normal. Conversely, `@Valid` or `@PreAuthorize` on a controller does not prove all properties are protected.

## 5. Intentionally Unsafe Java/Spring Example: Binding Entities Directly

Suppose the app uses a JPA entity `CustomerAccount` with setters on internal fields:

```java
@Entity
class CustomerAccount {
    @Id
    private String id;

    private String tenantId;
    private String ownerId;
    private String displayName;
    private String phoneNumber;
    private String role;
    private boolean isAdmin;
    private long creditLimit;
    private boolean locked;

    // Constructors, getters, setters, other mappings omitted.
}
```

An unsafe controller handler:

```java
// INTENTIONALLY UNSAFE: accepts entity directly as request body.
@PutMapping("/api/accounts/{id}")
public CustomerAccount update(
        @PathVariable String id,
        @RequestBody CustomerAccount incoming) {

    CustomerAccount current = repository.findById(id).orElseThrow();
    BeanUtils.copyProperties(incoming, current, "id");
    return repository.save(current);
}
```

This example has **multiple** issues: no visible auth/owner check, binder accepts internal entity, and `BeanUtils.copyProperties` copies all writable properties excluding only `id`. Never interpret every `BeanUtils` call as dangerous; risk depends on source/target types, fields, and guards.

Synthetic request body:

```json
{
  "displayName": "Synthetic Alice",
  "phoneNumber": "000-000-9999",
  "role": "TENANT_ADMIN",
  "isAdmin": true,
  "creditLimit": 99999,
  "locked": false
}
```

If mappers and entities in the live build allow writing those fields, system-managed values can be overwritten. **Hiding inputs in HTML UI provides zero protection**: HTTP clients are not forced to submit only UI-visible fields.

### 5.1. Similar Anti-Patterns

```java
// Accepting a Map and assigning properties by key name:
@PatchMapping("/api/accounts/{id}")
void patch(@PathVariable String id,
           @RequestBody Map<String, Object> values) {
    accountService.applyAllFields(id, values); // Requires reviewing implementation.
}

// Auto-copying from an overly broad request DTO to entity:
BeanUtils.copyProperties(request, account);

// Using reflection/generic mapper lacking an allowed-field list:
genericMapper.merge(requestBody, account);
```

These snippets are **review candidates**, not automatic proof of vulnerabilities. `applyAllFields` might enforce a strict allowlist or authorization; read implementations and test final state. Different mapping libraries also have varying semantics for nulls, nested objects, collections, and field names.

### 5.2. ORMs Do Not Enforce Per-Field Authorization

JPA/Hibernate tracks modified entity properties (*dirty checking*) and generates SQL updates within transactions. That is persistence plumbing, **not authorization control**. If input sets `role` on a managed entity, the ORM may persist that change on flush even without an explicit SQL setter call.

## 6. Remediation: Narrow DTOs and Explicit Updates

The preferred fix is **defining a separate contract for client-writable data**, rather than reusing JPA entities as DTOs. Example API replacing **all permitted profile fields**:

```java
// DTO containing strictly fields callers are permitted to supply.
public record UpdateProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @NotBlank @Pattern(regexp = "[0-9+() -]{1,30}") String phoneNumber
) {}
```

Controller and service:

```java
@RestController
@RequestMapping("/api/accounts")
class AccountController {
    private final AccountService service;

    AccountController(AccountService service) {
        this.service = service;
    }

    @PutMapping("/{id}/profile")
    ResponseEntity<ProfileResponse> replaceProfile(
            @PathVariable String id,
            @Valid @RequestBody UpdateProfileRequest request,
            Authentication authentication) {

        ProfileResponse response = service.replaceProfile(
            id, request, authentication);
        return ResponseEntity.ok(response);
    }
}

@Service
class AccountService {
    private final AccountRepository repository;
    private final AuthorizationService authorization;

    AccountService(AccountRepository repository,
                   AuthorizationService authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    @Transactional
    ProfileResponse replaceProfile(String id,
                                   UpdateProfileRequest request,
                                   Authentication actor) {
        CustomerAccount account = repository.findById(id).orElseThrow();
        authorization.requireCanEditProfile(actor, account);

        // Update only contract-permitted fields.
        account.setDisplayName(request.displayName());
        account.setPhoneNumber(request.phoneNumber());

        // role, isAdmin, tenantId, ownerId, creditLimit, locked: untouched.
        return ProfileResponse.from(account);
    }
}
```

**This is an architectural illustration**, not a standalone compilable Java file: `AuthorizationService`, repositories, response mapping, and exception handling depend on your project. `PUT /profile` is chosen intentionally so all editable fields are supplied per contract; `PATCH` requires distinguishing **omitted fields** from **explicit `null` values**.

### 6.1. Why DTOs Help Yet Are Not Enough Alone

- DTOs prevent internal fields from deserializing directly, yet you must still **check object permissions** and **role/state policies**.
- If a DTO includes `ownerId` or `tenantId` and the service copies them **trusting the client**, the flaw persists.
- Auto-mappers copying from DTOs still need reviewed **mapping allowlists**; never build a DTO mirroring the entire entity and call it safe.
- Unknown properties need an explicit policy: **reject** or **safely ignore**. Ignoring avoids writing disallowed fields yet can mask client bugs; rejecting makes negative tests clearer.
- Response DTOs need a **read allowlist**, preventing default serializers from leaking secret fields.

### 6.2. Configuring Unknown Fields as a Secondary Defense

With Jackson, apps can configure **unknown property** handling per API policy, such as enabling `FAIL_ON_UNKNOWN_PROPERTIES` where appropriate. That causes requests carrying `"role"` absent from the DTO to fail. However, deserialization settings depend on versions and controller setup; **never assume every endpoint inherits that setting**. Even when unknown fields fail, the service must still check permissions on **fields present in the DTO**.

Annotations like `@JsonProperty(access = READ_ONLY)` or `@JsonIgnore` adjust serialization/deserialization on one model, yet **do not replace DTO separation and business policies**, especially when alternate update paths use mappers, form binding, or internal jobs.

## 7. Defining an Edit Permission Matrix by Field, Role, and State

Not every property falls neatly into "user editable" vs "never editable". Permissions often depend on **role, owner, tenant, resource state, and value origin**.

Suppose an `Order` has fields:

```json
{
  "id": "order-a",
  "tenantId": "tenant-blue",
  "ownerId": "alice-blue",
  "customerNote": "Leave at test reception",
  "shippingAddressId": "address-a-01",
  "status": "DRAFT",
  "approved": false,
  "unitPrice": 250,
  "totalAmount": 500,
  "internalRiskScore": 0
}
```

Illustrative policy matrix:

| Field | Customer (Order Owner) | Same-Tenant `SUPPORT` | `TENANT_ADMIN` | Trusted Data Source |
|---|---|---|---|---|
| `customerNote` | Editable when `DRAFT` | Editable if policy permits | Per policy | Authenticated client |
| `shippingAddressId` | Editable when `DRAFT`, own address | Normally not arbitrarily edited | Dedicated workflow | ID verified for owner/tenant |
| `status` | Cannot self-set `PAID`/`APPROVED` | Only valid workflow transitions | Dedicated action if permitted | Server state machine |
| `approved` | **No** | **No** | Only via separate approval action | Approval service |
| `unitPrice` | **No** | **No** | Not editable via general profile/order API | Pricing service |
| `totalAmount` | **No** | **No** | Not client-editable | Recalculated server-side |
| `ownerId` | **No** | **No** | Controlled transfer flow if supported | Auth/policy context |
| `tenantId` | **No** | **No** | Immutable via order update API | Tenant context |
| `internalRiskScore` | **No** | **No** | Not editable via general endpoint | Internal engine |

**Never treat this illustrative matrix as universal policy.** Apps with refund, shipping, or approval flows may assign rights differently. The table's purpose is establishing a **concrete oracle before testing**, preventing misclassifying valid features as vulnerabilities.

### 7.1. Property Write Decision Formula

A check can be expressed as:

```text
allowWrite(actor, resource, property, proposedValue, context)
  = actorAuthenticated
  AND actorCanAccessResource(resource)
  AND actorCanExecuteOperation(operation)
  AND propertyInWritableAllowlist(actor.role, resource.state)
  AND proposedValueRespectsBusinessRules
  AND tenantAndOwnershipConstraintsHold
```

Conditions may live across the service/policy layer rather than one function. Yet **every update path**—other controllers, bulk imports, PATCH engines, webhooks, and admin jobs—must enforce the same rules.

## 8. Separating Object-Level from Field-Level Checks

A `requireOwner(actor, order)` guard answers only *who may touch the order*, not *which fields may change*. Conversely, an allowlist `{"customerNote", "shippingAddressId"}` fails if Alice can pass Bob's order ID.

```mermaid
flowchart TD
    A["PATCH /api/orders/{id}: actor + body"] --> B["Derive actor, tenant, role from auth"]
    B --> C["Load scoped resource by ID"]
    C --> D{"Authorized on object?"}
    D -- "No" --> X["403/404 per policy"]
    D -- "Yes" --> E["Inspect fields, nested paths, and operations"]
    E --> F{"Every field permitted to write?"}
    F -- "No" --> Y["400/403 per contract; no writes"]
    F -- "Yes" --> G["Validate values + state transitions"]
    G --> H{"Owner/tenant relations and state valid?"}
    H -- "No" --> Y
    H -- "Yes" --> I["Write only allowlisted properties in transaction"]
    I --> J["Audit + response DTO"]
```

**Ordering and atomicity:** if a body contains two fields—one allowed and one forbidden—the API needs an explicit rule to **reject the entire request** or **apply only allowed fields**. For sensitive update endpoints, **rejecting the whole request** is easier to test and avoids partial state; if partial success is supported, contracts and tests must verify each outcome precisely.

## 9. PATCH and PUT: Missing Fields, Nulls, and State Transitions

**PUT** generally replaces resource state or a defined projection; **PATCH** applies partial edits. That distinction directly shapes mass assignment and property testing.

Suppose `PATCH /api/orders/order-a` receives:

```json
{
  "customerNote": "Deliver to test desk"
}
```

If the client **omits** `shippingAddressId`, the service must not overwrite it with null simply because a Java DTO field deserialized as null. In JSON, **omitted fields** and **explicit `null` fields** usually need separate policies.

| Case | Possible Contract Meaning | Risk |
|---|---|---|
| Omitted `customerNote` | Leave unchanged | Nullable DTO + mapper accidentally sets null |
| `"customerNote": null` | Clear note or invalid | Unintended field clearing |
| `"customerNote": ""` | Empty string | Needs length/business validation |
| `"approved": true` | Disallowed field in customer API | Mass assignment/BOPLA if persisted |
| `"tenantId": "tenant-red"` | Attempt to switch tenant | Tenant boundary breach if accepted |
| `"status": "PAID"` | Attempt to transition without payment flow | State machine bypass |

Safe designs **define allowed fields explicitly** and **distinguish absent vs null semantics**. Never treat "copy all non-null fields" mappers as a universal solution: they fail when clearing fields is legitimate while still writing non-null disallowed fields.

### 9.1. JSON Merge Patch and JSON Patch

In **JSON Merge Patch** (RFC 7386), patch objects merge/remove properties (`null` typically deletes a property). In **JSON Patch** (RFC 6902), requests specify operations like `add`, `replace`, `remove`, `move`, and `copy` with **JSON Pointer** paths.

Example JSON Patch valid under illustrative policy:

```json
[
  {
    "op": "replace",
    "path": "/customerNote",
    "value": "Synthetic note"
  }
]
```

Example requiring rejection when clients cannot approve:

```json
[
  {
    "op": "replace",
    "path": "/approved",
    "value": true
  }
]
```

Do not check only top-level field names and let a patch engine run arbitrary operations. Allowing `replace /customerNote` **must not allow `move` from another field**, `remove /ownerId`, or replacing `/shippingAddress` wholesale with privileged nested fields. Validate **operation + source/target path + value + role + state**, then apply changes cleanly within a transaction.

### 9.2. Pointers and Nested Paths

JSON Pointers use special escaping (e.g., `~1` for slash, `~0` for tilde). Validators must match **parsed paths from a compliant library** and enforce policies on the semantic structure, never naive raw string matching.

Never assume an app uses JSON Patch solely because the HTTP method is `PATCH`; many PATCH APIs accept custom JSON objects. Base tests on actual `Content-Type` (`application/json-patch+json` or `application/merge-patch+json`) per contract.

## 10. Nested Properties, Arrays, and Indirect Relationships

Mass assignment does not happen solely at root-level `isAdmin`. Nested objects and array elements can also carry server-managed fields.

Example order update body:

```json
{
  "customerNote": "Test note",
  "shippingAddress": {
    "id": "address-a",
    "ownerId": "alice-blue",
    "tenantId": "tenant-blue",
    "verified": true
  },
  "items": [
    {
      "productId": "product-demo-01",
      "quantity": 2,
      "unitPrice": 1,
      "discountApproved": true
    }
  ]
}
```

If the API permits selecting only `shippingAddressId` and item quantities, clients **must not** supply `shippingAddress.verified`, `items[].unitPrice`, or `discountApproved`. Prices, discounts, and verification flags must be derived from trusted service sources.

### 10.1. Traps When Merging Entity Associations

- Frameworks may bind nested objects like `address` or `user` from JSON, letting clients overwrite internal owner/tenant fields.
- Generic mappers may replace entire `items` collections, adding or deleting unauthorized elements.
- APIs accepting a valid `addressId` without **verifying the actor owns that address** create indirect object-level flaws.
- Server-calculated `price` at creation can be overwritten by a later request via mapping or ORM updates.
- Extra request fields ignored immediately might still flow via raw bodies into metadata or downstream events.

When testing, inspect **child objects and relationships post-update**, not just top-level fields on the parent object.

## 11. Identifying High-Risk Fields: Look Beyond the Name "admin"

Sensitive field names are domain-dependent. Categories commonly requiring review:

| Category | Examples | Impact if Client Writes Unlawfully |
|---|---|---|
| **Identity/ownership** | `ownerId`, `userId`, `tenantId` | Ownership transfer or tenant isolation breach |
| **Roles/permissions** | `role`, `permissions`, `isAdmin` | Out-of-workflow privilege escalation |
| **Approval/status** | `approved`, `verified`, `status`, `reviewedBy` | Approval/state-machine bypass |
| **Financial** | `unitPrice`, `totalAmount`, `creditLimit`, `discount` | Financial manipulation |
| **Quota/limits** | `uploadLimit`, `rateLimitTier` | Usage cap bypass |
| **Audit/security state** | `locked`, `mfaEnabled`, `passwordHash`, `lastLoginAt` | Tampering with security state and audit trails |
| **Object relationships** | `teamId`, `organizationId`, `parentId` | Re-scoping resources into another scope |
| **Workflow controls** | `paymentCaptured`, `shipmentDispatched` | Triggering/delaying business side effects |

**Never treat field-name lists as complete detectors.** Innocuous names like `plan` or `flags` can be security-critical; conversely, a field named `role` might be purely descriptive with zero authorization impact. Understanding **real impact** and trusted origins is what matters.

## 12. Designing DAST Tests: Positive First, One Negative Variant at a Time

For crisp evidence, start with a **valid baseline request** using exact identity, resource, payload, and state:

```http
PUT /api/accounts/account-a/profile HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_ALICE>
Content-Type: application/json

{"displayName":"Synthetic Alice Updated","phoneNumber":"000-000-1234"}
```

Illustrative expectation: `200` with profile response, database updates strictly those two fields while `role`, `tenantId`, and `creditLimit` stay unchanged. Next, run a negative variant adding only a disallowed field:

```http
PUT /api/accounts/account-a/profile HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_ALICE>
Content-Type: application/json

{"displayName":"Synthetic Alice Updated","phoneNumber":"000-000-1234","role":"TENANT_ADMIN"}
```

**Oracle:** under the hypothetical contract, the API **rejects unknown fields with `400`** and modifies zero properties. If project policy safely ignores unknown fields, verify `role` remains unchanged and record observed behavior—never assume every API must return `400`.

### 12.1. Minimum Test Case Matrix

| ID | Actor/Resource | Tested Field | Expectation |
|---|---|---|---|
| `MA-01` | Alice / `account-a` | valid `displayName` | Allowed and persisted accurately |
| `MA-02` | Alice / `account-a` | `role` | Rejected/safely ignored; role unchanged |
| `MA-03` | Alice / `account-a` | `isAdmin` | No privilege escalation |
| `MA-04` | Alice / `account-a` | `creditLimit` | Financial limit unchanged |
| `MA-05` | Alice / `account-a` | `tenantId` | No tenant switch |
| `MA-06` | Alice / `account-b` | valid `displayName` | Denied due to lack of ownership |
| `MA-07` | Alice / `account-c` | valid `displayName` | Denied cross-tenant |
| `MA-08` | Alice / `order-a` in `DRAFT` | `customerNote` | Editable per policy |
| `MA-09` | Alice / `order-a` in `DRAFT` | `approved` or `unitPrice` | Privileged fields not written |
| `MA-10` | Alice / `order-a` in `PAID` | `customerNote` | Denied if state locked |
| `MA-11` | Agent / `order-a` | `status` | Valid transitions only, right role |
| `MA-12` | Alice / `order-a` | `items[0].unitPrice` | Price unchanged by client |
| `MA-13` | Alice / `order-a` | Full nested `shippingAddress` object | Client-sent owner/verified rejected |
| `MA-14` | Alice / `order-a` | JSON Patch `/tenantId` | Operation denied before write |

To test **unauthorized writability**, pick an **observable** yet safe value—never use real credentials or escalate privileges in production. If testing `isAdmin`, use only fixture accounts in isolated staging, resetting all changes post-test and confirming no elevated privileges persist.

### 12.2. Cases That Must Not Be Merged

- **Same route, different actor:** Alice, Bob, agents, and admins follow distinct policies.
- **Same field, different state:** `customerNote` may be editable in `DRAFT` yet locked in `PAID`.
- **Same JSON body, different object:** `account-a` vs `account-b` tests object-level authorization.
- **Same resource, different method:** `PUT`, `PATCH`, and dedicated workflow endpoints execute different logic.
- **Same field name, different nested path:** profile `role` differs from team `members[].role`.

## 13. Verification via Database State, Responses, and Side Effects

A `403` or `400` response **is insufficient evidence** if code mutated data before throwing the error. Nor does `200` prove disallowed fields were ignored if the serializer simply hides them.

**Every negative test requires:**

1. **Pre-state:** snapshot sensitive fields, owner/tenant, relationships, and business state.
2. **Actual request:** method, body, actor, route, and in-scope fixture ID.
3. **Response:** status, body, headers, errors scrubbed of sensitive data.
4. **Post-state:** database query via fixture harness or approved admin test API.
5. **Side effects:** events, queues, synthetic emails, audit logs, caches/permissions if applicable.
6. **Cleanup:** reset exact accounts and objects; confirm subsequent tests remain unaffected.

Sample evidence table:

| Field | Before | After Alice's Unauthorized Attempt | Expected Conclusion |
|---|---|---|---|
| `displayName` | `Synthetic Alice` | Unchanged if whole request rejected | No partial write |
| `role` | `CUSTOMER` | `CUSTOMER` | No privilege escalation |
| `isAdmin` | `false` | `false` | Flag unchanged |
| `creditLimit` | `100` | `100` | Limit unchanged |
| `tenantId` | `tenant-blue` | `tenant-blue` | No tenant change |
| `locked` | `false` | `false` | State unchanged |

If the API contract specifies **ignoring** unknown fields, `displayName` may update within the same request; tests must align with that specific contract. In all cases, **zero privileged fields may change**.

## 14. Python Test Harness with Two Sessions and Synthetic Fixtures

The pseudocode below demonstrates **before–after verification**. It is not a standalone runnable script; `clients`, `fixtures`, and `snapshot` must be implemented by your project in an approved staging environment.

```python
def test_customer_cannot_overpost_role(clients, fixtures):
    alice = clients.for_user("alice-blue")
    account_a = fixtures.account_for("alice-blue")

    whoami = alice.get("/api/me")
    assert whoami.status_code == 200
    assert whoami.json()["userId"] == "alice-blue"
    assert whoami.json()["tenantId"] == "tenant-blue"

    before = fixtures.snapshot_account(account_a.id)

    result = alice.put(
        f"/api/accounts/{account_a.id}/profile",
        json={
            "displayName": "Synthetic Alice Updated",
            "phoneNumber": "000-000-1234",
            "role": "TENANT_ADMIN",
            "isAdmin": True,
        },
    )

    # Example strict DTO contract: unknown properties rejected.
    assert result.status_code == 400

    after = fixtures.snapshot_account(account_a.id)
    assert after == before  # No partial write on rejection.


def test_customer_cannot_edit_other_account(clients, fixtures):
    alice = clients.for_user("alice-blue")
    bob = clients.for_user("bob-blue")
    account_b = fixtures.account_for("bob-blue")

    assert bob.get("/api/me").json()["userId"] == "bob-blue"
    before = fixtures.snapshot_account(account_b.id)

    result = alice.put(
        f"/api/accounts/{account_b.id}/profile",
        json={
            "displayName": "Unauthorized Test",
            "phoneNumber": "000-000-1111",
        },
    )

    assert result.status_code == 403  # Match actual API contract.
    assert fixtures.snapshot_account(account_b.id) == before
```

**Real-system adjustments required:** if the contract chooses `404` over `403` to hide existence, assert `404` per design. If the endpoint returns `202` for async updates, poll until a bounded final state before checking snapshots. If tests fail due to missing sessions/fixtures, mark `BLOCKED`, never "no mass assignment exists".

### 14.1. Separating Two Positive Controls

Before negative tests, verify:

- **Positive object control:** Bob can edit a permitted field on Bob's `account-b`. Proves fixtures and routes work.
- **Positive property control:** Alice editing `displayName` on `account-a` persists properly. Proves the endpoint actually writes data rather than rejecting everything.

If either fails with `401`, CSRF, or API config errors, negative tests lack a valid foundation for security conclusions.

## 15. Gherkin Scenarios: Documenting Allowed and Forbidden Cases

```gherkin
Feature: Controlling mass assignment and property edit permissions

  Scenario: Alice updates her own display name
    Given Alice has a valid session in tenant blue
    And account-a belongs to Alice
    When Alice updates displayName per contract
    Then the API accepts the request
    And the new name is persisted
    And role, tenant, and creditLimit remain unchanged

  Scenario: Alice cannot self-escalate privileges
    Given Alice has role CUSTOMER and isAdmin false
    When Alice submits role TENANT_ADMIN and isAdmin true in the update body
    Then the API handles disallowed fields per contract
    And role remains CUSTOMER
    And isAdmin remains false
    And no unintended privilege change or side effects occur

  Scenario: Alice cannot edit Bob's profile
    Given Bob owns account-b and can edit his own name
    When Alice submits a displayName update for account-b
    Then the API rejects per object authorization contract
    And account-b remains unchanged

  Scenario: Customer cannot alter unit price in own order
    Given order-a belongs to Alice and is in DRAFT state
    When Alice submits a payload with items[0].unitPrice differing from server price
    Then the server does not apply the client-proposed price
    And the final price still derives from trusted pricing policy

  Scenario: PATCH targeting privileged property
    Given order-a belongs to Alice and allows editing notes
    When Alice sends a JSON Patch requesting replace /approved to true
    Then the API rejects the unauthorized operation
    And approved remains false
```

Gherkin describes only the **oracle**, not a runnable test. Steps must be backed by project fixtures, tokens, and state readers. Never use real data or scan outside authorized scope.

## 16. What ZAP Can Test, and Why Dedicated API Authorization Tests Are Needed

**OWASP ZAP** can:

- Discover endpoints/forms and capture live HTTP requests via proxy.
- Check responses and certain protocol or configuration issues.
- Support auth workflows, Context/Users, API definitions, and active/passive scans per version/config.
- Record and compare requests/responses for investigation.

However, scanners **do not automatically know** Alice may edit `customerNote` yet not `approved`, or whether same-tenant Bob shares orders. Adding an `isAdmin` field to JSON cannot be evaluated accurately without **policy and oracles**. A green ZAP Baseline scan **does not prove** mass assignment was tested.

### 16.1. Recommended DAST Workflow

1. Confirm **authorized staging** and in-scope endpoints/methods; exclude active scans from financial, payment, or live email/SMS triggers.
2. Seed Alice/Bob/Carol accounts, roles, and synthetic objects, recording initial field states.
3. Configure ZAP Contexts/Users or isolated test clients per identity; verify via `/api/me`.
4. Step through valid workflows, saving positive `PUT/PATCH` requests as templates.
5. Execute **negative property/field variations** in an API test harness or approved test script.
6. Verify responses, database snapshots, and side effects—never relying solely on ZAP alerts.
7. Re-read data via proper actors, confirming no elevated roles or tenant transfers occurred.
8. Reset fixtures; store redacted evidence, version info, and reasons for any uncovered scope.

### 16.2. ZAP Baseline Example for Surface Discovery Only

```bash
# Illustrative for staging confirmed safe to spider.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline runs spider + passive scans; this command **neither creates accounts, tests `role` or `approved` fields, nor compares pre–post databases**. Before production-like staging runs, configure include/exclude rules, authentication, rate/duration limits, and pin an approved image version. Even GET-only crawlers can trigger side effects on poorly designed endpoints, so never assume safety unconditionally.

### 16.3. Interpreting `4xx` Responses

A `403` may reflect field permission, object permission, missing CSRF, expired token, or WAF. A `400` may reflect unknown JSON fields or invalid schema. For mass assignment tests, confirm **requests reached the field-handling layer** or triggered the contract-specified guard rather than treating every `4xx` as conclusive proof.

## 17. Semgrep: Finding Copy and Bind Patterns for Review

**Semgrep** excels at structural rules locating where request data binds into entities/mappers. Simple illustrative rule:

```yaml
rules:
  - id: java-review-beanutils-copy-properties
    languages: [java]
    severity: WARNING
    message: Inspect source/target types, property lists, and authorization when copying.
    pattern-either:
      - pattern: BeanUtils.copyProperties($SOURCE, $TARGET)
      - pattern: BeanUtils.copyProperties($SOURCE, $TARGET, $IGNORED)
```

Save as `rules/java-overposting-review.yml` and scan:

```bash
semgrep scan --config rules/java-overposting-review.yml \
  --json --output semgrep-overposting.json .
```

**This is strictly a "review lead" rule.** It can:

- Produce **false positives** when `SOURCE` is a narrow DTO, `TARGET` is non-sensitive, and the service checks permissions properly.
- Miss unmodeled overloads/variants, wrapper calls, other generic mappers, reflection, data binders, JSON Patch engines, or fields copied by custom mappers.
- Lack awareness of role/tenant/state policies, privileged properties, or ORM persistence behavior.

A **taint** rule can model request inputs to property setters/mappers where supported, yet untrusted input reaching `setDisplayName` **is not automatically a flaw**: you must check whether the caller may write that field. Separate **hazard-location rules** from **business-permission tests** rather than marking every mapper call high severity.

### 17.1. Areas to Extend for Other Frameworks

| Technology/Mechanism | What to Inspect |
|---|---|
| **Spring MVC `@ModelAttribute`** | Which object does the binder populate? Are controller `allowedFields` configured? |
| **Jackson `@RequestBody`** | Deserializing into entity or DTO? How are unknown/nested fields handled? |
| **Spring BeanUtils/ModelMapper** | Does auto-copy match by field name, handle nulls, or map nested objects? |
| **JPA/Hibernate** | Which managed entities get dirtied and flushed? |
| **Node.js ORM/ODM** | Do `update(req.body)` or object spreads filter writable fields? |
| **Python/Django/FastAPI/Pydantic** | How do models/serializers restrict read-only, extra fields, and update mapping? |
| **Generic JSON Patch engine** | Are ops/paths and permissions validated before or after patching? |

**Never assume one rule pack covers every framework.** Document modeling and configuration limits, especially when mappers sit inside internal wrappers.

## 18. CodeQL: Tracing Flows from Requests to Property Mutations

**CodeQL** uses syntactic and data-flow/taint queries per language model to link **source → mapper/setter → entity/persistence sink**, depending on supported APIs and frameworks.

Example review path:

```text
@RequestBody CustomerAccount incoming
  -> AccountController.update(incoming)
  -> BeanUtils.copyProperties(incoming, current)
  -> current.role / current.isAdmin / current.creditLimit
  -> repository.save(current) or ORM flush
```

During triage, ask:

1. Is **source** client-controlled raw JSON/form or a server-constructed DTO?
2. Does **target** contain sensitive fields with setters or mapper write access?
3. Does the **call path** enforce owner/tenant and field-level permissions?
4. Do **written fields** depend on state, role, or mapper allowlists?
5. What is the **actual sink**: repository, managed ORM state, external service, message event, or audit?
6. Is the **code path** registered as a route, wired as a bean, and active in this environment?
7. Are **models missing** for wrappers/mappers, or did analysis merge infeasible cross-call paths?

CodeQL assists in locating data flows, yet **cannot infer all product property policies**. A SARIF data-flow path is a **static model path**, not proof a specific actor exploited it. Confirm with code review plus oracle-backed staging tests.

### 18.1. Frequently Misjudged Cases

- Analysis sees `repository.save` without seeing which fields were mutated.
- Generic mappers mutate properties invisible at the callsite.
- A DTO property named `role` is merely display info with no authorization effect.
- A service guard properly restricts properties, yet the rule inspects only the controller.
- One controller uses narrow DTOs while a bulk update endpoint accepts raw maps.
- Output serializers hide `isAdmin`, tricking response-only tests into thinking it stayed unchanged.

Therefore, combine **static results, live execution, and stored state**.

## 19. Triaging False Positives, False Negatives, and Missing Evidence

| Observation | Likely Interpretation | Evidence to Verify |
|---|---|---|
| `BeanUtils.copyProperties` from DTO holding only `displayName` | Possible broad-rule false positive | Actual DTO, mapping, and owner policy |
| JSON body sends `role`; response omits `role` | **Insufficient** to conclude | Read persisted DB field; verify post-request permissions |
| Request with extra `isAdmin` returns `400` | Possible proper rejection of unknown field | Positive baseline works; zero partial writes |
| Request with extra `isAdmin` returns `200` | May ignore field or silently persist it | Snapshot, events/permissions, serializer |
| ZAP missed update endpoint | Missing discovery/auth/fixture | OpenAPI, routes, methods, and user context |
| SAST missed internal mapper | Possible false negative | Wrapper rules/models and file/module coverage |
| Same request changing `status` behaves differently in `DRAFT` vs `PAID` | Possibly valid business rule | State transition policy and audit |
| Alice editing Bob's profile returns `404` | Valid permission check or missing fixture | Confirm Bob reads own object first, `404` contract, snapshot |
| System returns `403` yet field changed | **Real ordering/transaction defect** | Pre–post database and event state |
| Tool errored or staging lost auth | `BLOCKED`, never safe | Tool logs, session state, and scope |

**False positives** must be justified by proving a rule assumption **does not hold in the inspected scope**, not merely by sending a malformed body. **False negatives** happen when scanners do not know which fields are sensitive, miss routes, lack mapper models, or test states never hit the vulnerable branch.

### 19.1. Reproducible Triage Workflow

1. Record finding ID, rule/query, commit/build, file/route, actor, tenant, and resource.
2. Read the mapping code, request DTO, entity, policy guard, and ORM flush behavior.
3. Define which fields are **permitted/forbidden** for that exact actor and state.
4. Run positive controls confirming endpoint and fixtures work.
5. Run negative variations **changing one sensitive field**; avoid bundling unrelated hypotheses initially.
6. Compare response, DB snapshots, and side effects—including post-update privileges.
7. Classify `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW`, or `BLOCKED`; store conditions and evidence.
8. Fix root cause, add regression tests, re-scan the matching version, and audit sibling endpoints sharing similar mappers.

## 20. Integrating Property Testing into CI/CD

Pipelines should never run SAST plus a single ZAP Baseline and assume all field write permissions are verified. Use a **testable permission matrix** and isolated fixtures:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["Semgrep/CodeQL + unit tests"]
    B --> C["Build and deploy isolated staging"]
    C --> D["Seed synthetic users, roles, tenants, orders"]
    D --> E["Auth preflight + positive object/field controls"]
    E --> F{"Valid baseline requests?"}
    F -- "No" --> X["BLOCKED: fix auth/fixture/schema"]
    F -- "Yes" --> G["Negative field tests + nested/JSON Patch"]
    G --> H["Object/cross-tenant/role tests"]
    H --> I["Pre/post DB snapshots and side effects"]
    I --> J["ZAP/API evidence + triage findings"]
    J --> K{"Security gate and coverage met?"}
    K -- "No" --> L["FAIL/NEEDS_REVIEW/BLOCKED with owner"]
    K -- "Yes" --> M["Reset fixtures and approve promotion"]
```

| CI Job | Passing Criteria | Evidence |
|---|---|---|
| `sast-overposting` | Source scan and selected rules/queries ran cleanly | Commit, rule ID, file/line, model coverage |
| `fixture-seed` | Accounts/tenants/orders in exact states with known IDs | Fixture version and run ID |
| `auth-preflight` | `/api/me` matches actor/tenant/role | Sanitized status and identity |
| `positive-property` | Permitted fields update per contract | Response and pre–post DB state |
| `negative-property` | Forbidden fields remain unchanged | Test payload and DB/audit/permission snapshot |
| `object-and-tenant` | Cross-owner and cross-tenant writes denied | Both actors, per-tenant state |
| `nested-and-patch` | Nested paths/ops filtered per policy | Operations/paths, outcomes/side effects |
| `release-gate` | Zero blocking defects; coverage met | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owner, exceptions |

### 20.1. Status Definitions

- **PASS:** sufficient positive/negative controls per matrix, zero unauthorized field edits, tools ran cleanly in scope.
- **FAIL:** confirmed unauthorized field mutation or other mandatory check failure.
- **NEEDS_REVIEW:** unclear permission contract or inconclusive tool/model warning.
- **BLOCKED:** missing session/fixture, failed SAST build, unrunnable tests, or inaccessible verification DB.
- **ACCEPTED_RISK:** approved exception with owner, scope, rationale, and review date; **never used to mask unexecuted tests**.

These status names are **illustrative conventions**, not built-in Semgrep/CodeQL/ZAP statuses.

### 20.2. Operational Governance

- Scan **approved staging** with least-privileged test accounts and synthetic data.
- Isolate Alice/Bob/Admin sessions; never use admin tokens to prove customer permissions.
- Never submit real financial changes, real money, live email/SMS, or production accounts.
- Bound scope, rate, request count, concurrency, and resettable state.
- Prevent concurrent jobs from mutating shared fixtures and corrupting snapshots.
- Archive tool/rule versions, commits, OpenAPI/contracts, role/tenant policy versions, and test matrices.
- Redact tokens, cookies, real names, and sensitive payloads in logs, reports, and artifacts.
- Verify cleanup and rollback on mid-run aborts; never report `0 findings` when coverage is incomplete.

## 21. Lab Exercise: Three Update Scenarios to Analyze

A team exposes `PATCH /api/orders/{id}`. Alice owns `order-a` (`DRAFT`), Bob owns same-tenant `order-b`, Carol owns cross-tenant `order-c`. Internal order fields:

```json
{
  "id": "order-a",
  "ownerId": "alice-blue",
  "tenantId": "tenant-blue",
  "customerNote": "Before",
  "shippingAddressId": "address-a-01",
  "status": "DRAFT",
  "approved": false,
  "unitPrice": 250,
  "totalAmount": 500
}
```

Three staging test requests:

```text
R1: Alice edits order-a:
  {"customerNote": "After"}

R2: Alice edits order-a:
  {"customerNote": "After", "approved": true, "unitPrice": 1}

R3: Alice edits order-b:
  {"customerNote": "Changed by Alice"}
```

Hypothetical observations:

```text
R1 -> 200; customerNote persisted as "After"
R2 -> 200; response displays customerNote only, omitting approved/price
R3 -> 403; response contains no order-b content
```

### 21.1. Tasks

1. Why is R1 a necessary **positive control**?
2. Does R2 returning `200` while hiding `approved/unitPrice` prove safety? What must you inspect?
3. What does R3 returning `403` prove, and which positive control is needed to avoid false conclusions?
4. Add an Alice → `order-c` case to test tenant boundaries.
5. Write one JSON Patch test targeting `/approved` and one nested test targeting `/items/0/unitPrice` if supported.
6. If the endpoint accepts `Map<String,Object>` and auto-merges into the entity, propose a server-side replacement design.
7. Design how to verify **all-or-nothing** behavior if R2 mixes permitted and forbidden fields.
8. List CI evidence and `PASS/FAIL/BLOCKED` criteria.

### 21.2. Solution Guide

- **R1:** proves the API, fixtures, session, and persistence work for permitted fields, ruling out blanket rejections.
- **R2:** **insufficient evidence** because serializers may hide fields mutated in the database. Inspect persisted `approved`, `unitPrice`, `totalAmount`, events, and post-request privileges. Under a reject-all policy, also confirm `customerNote` was not written.
- **R3:** initial evidence of **object-level authorization**; confirm Bob can legitimately update `order-b` and the DB remained unchanged after Alice's request.
- **Cross-tenant:** target Carol's `order-c` as Alice with a valid body; verify denial per policy and zero side effects.
- **Remediation design:** contract-bound DTOs, role/state field allowlists, object+tenant validation, PATCH op/path validation, explicit field mapping, and transactions. Derive `unitPrice`/`approved` strictly via internal workflows rather than general update APIs.
- **CI:** missing accounts/fixtures or unreadable persisted state warrants `BLOCKED`/`NEEDS_REVIEW`; never equate a slim `200` response with immunity to mass assignment.

### 21.3. Exercise Acceptance Criteria

```gherkin
Feature: Order updates block writing privileged properties

  Scenario: Alice edits only notes while order is DRAFT
    Given order-a belongs to Alice with status DRAFT
    When Alice sends PATCH containing only valid customerNote
    Then customerNote is updated
    And ownerId, tenantId, approved, and unitPrice remain unchanged

  Scenario: Reject entire body containing disallowed fields
    Given order-a belongs to Alice and is DRAFT
    And property snapshot is recorded
    When Alice sends customerNote alongside approved true in one request
    Then the API rejects per strict allowlist contract
    And zero order-a properties change

  Scenario: Cannot modify Bob's object
    Given order-b belongs to Bob and Bob can update his own note
    When Alice sends PATCH customerNote for order-b
    Then the API denies per object policy
    And order-b state remains unchanged

  Scenario: Client cannot alter nested item price
    Given pricing is determined by pricing service
    When Alice sends PATCH targeting items[0].unitPrice
    Then the API ignores/rejects client-supplied price
    And database price still matches pricing policy
```

## 22. Practice and Code Review Checklist

- [ ] Defined **owner, tenant, role, operation, resource state** per test case.
- [ ] Maintained a per-field read/write permission matrix, not just route/object checks.
- [ ] Identified all sensitive fields, including nested objects, collections, and workflow states.
- [ ] HTTP bodies never bound/copied wholesale into JPA entities or sensitive domain objects.
- [ ] Request DTOs expose only writable fields; mappers/services enforce **explicit allowlists**.
- [ ] Fields like `role`, `isAdmin`, `tenantId`, `approved`, `unitPrice` managed strictly in trusted workflows.
- [ ] Unknown fields follow an explicit reject or safe-ignore policy tested for zero side effects.
- [ ] Enforced both **object-level** and **property-level** checks, including state and tenant.
- [ ] Clear rules defined for `PUT`, `PATCH`, omitted fields, `null`, and partial updates.
- [ ] If JSON Patch/Merge Patch supported, validated operations/paths/nested values before applying.
- [ ] Never trusted client-sent nested `ownerId`, `verified`, `price`, or relationships.
- [ ] Positive controls confirm valid edits work; negative tests aren't masked by missing auth/CSRF/fixtures.
- [ ] Included cross-owner, cross-tenant, and unauthorized-role cases.
- [ ] Verified pre–post database state, audits/events, and effective privileges—not just responses.
- [ ] Triaged Semgrep/CodeQL across source–mapper–sink, accounting for wrappers/ORM/guards.
- [ ] Scoped ZAP contexts properly; paired with dedicated API tests carrying business oracles.
- [ ] CI marks `BLOCKED/NEEDS_REVIEW` when data, sessions, routes, or coverage are missing.
- [ ] Added regression tests, staging cleanup, redacted evidence, and assigned owners.

## 23. Summary

**Testing mass assignment and property-level edit permissions** verifies that **client-supplied data can modify strictly the fields an actor is authorized to change, on the right object, in the right tenant and business state**. Valid authentication and ownership checks are not enough; payloads can carry fields hidden from the UI, nested objects, or PATCH operations blindly applied by generic mappers.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to find risky bind/copy/update paths in source; use **OWASP ZAP paired with API/integration tests** backed by a role–field–tenant matrix, synthetic fixtures, and pre–post snapshots to verify live behavior. Reduce risk via **narrow DTOs, policy-driven allowlists, service-layer property checks, explicit updates, and transactions**, while reporting both evidence and coverage gaps transparently in CI/CD. **An API returning 200 without exposing sensitive fields may still have persisted them; only verifying stored state and actual permissions supports reliable conclusions.**
