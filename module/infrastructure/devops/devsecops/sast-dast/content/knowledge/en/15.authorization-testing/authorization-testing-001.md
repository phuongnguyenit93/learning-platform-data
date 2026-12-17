# Building a Test Matrix by User, Role, Object, and Action

An API may authenticate a user properly yet still allow them to read another user's order by changing an ID, invoke an administrative function directly over HTTP, or modify the `tenantId` field in the request body. There are also cases where the system denies reading an object but still allows downloading its attachments, viewing its history, or exporting a report for that very same object. These flaws belong to **authorization**, and are not necessarily caused by broken authentication.

To test systematically, you should not just send one request with an admin account and one request with a regular user account. You need to design an **authorization matrix** describing who can do what, on which object, under what conditions; from there, write both **allowed (ALLOW)** and **denied (DENY)** cases and verify both the response data and side effects.

This lesson belongs to the **Authorization Testing** chapter of the **DEVSECOPS_SAST_DAST** module. The content guides you through building a test matrix using synthetic data, verifying via APIs in an authorized environment, combining **DAST using OWASP ZAP** with **SAST reviews using Semgrep and CodeQL**, handling false positives, and integrating authorization testing into CI/CD.

**By the end of this lesson, you can:**

- Distinguish between authentication, function-level authorization, object-level authorization, and attribute-based authorization.
- Model permission decisions by **subject × role × object × action × context**.
- Build an ALLOW/DENY matrix covering **owner, tenant, role, business state, field** boundaries, and change conditions.
- Prepare fixtures and separate login sessions for multiple identities without mixing tokens or real data.
- Automate a set of safe API tests; verify exact status codes, payloads, side effects, and that no data is leaked.
- Recognize BOLA/IDOR, BFLA, BOPLA/mass assignment, multi-tenant isolation flaws, and state-transition flaws.
- Assess the capabilities and limitations of SAST and DAST, record evidence, and design CI/CD quality gates.

> **Practice Scope:** All examples use test services and accounts authorized by the system owner, along with synthetic data and IDs provisioned for fixtures. Cases that mutate data must run on an isolated staging environment with reset/rollback; the script illustration below only sends **GET** requests. Do not probe random IDs, do not exceed authorized tenant/host boundaries, and do not include real tokens in logs, reports, or source code.

## 1. Why Is "Successful Login" Not Enough?

**Authentication** answers "who is the caller?"; **authorization** answers "is this caller allowed to perform a specific action on a specific object in the current context?".

Suppose an order management system verifies the identity of buyer A:

```text
Actor:       buyer-A
Role:        BUYER
Tenant:      shop-T1
Request:     GET /api/orders/order-2002
Object:      order-2002, owner=buyer-B, tenant=shop-T1
```

Although buyer A is logged in and has permission to **view orders**, they are not necessarily authorized to view **B's order**. The policy may state that "a buyer may only view orders they own". If the backend only checks `role=BUYER` and then queries `findById(orderId)`, that is a **Broken Object Level Authorization (BOLA)** risk, commonly discussed alongside the term **IDOR**.

Similarly:

- A buyer may access their own `GET /api/orders/{id}` but must not call `POST /api/admin/refunds/approve`.
- A support agent may view an **assigned** order but must not edit prices or change payment status.
- A tenant T1 administrator may manage T1 users, but must not read tenant T2's data.
- An order owner may cancel an order when its status is `PENDING`, but must not cancel it when `SHIPPED`.
- An account allowed to read a record is not necessarily allowed to read the `internalRiskScore` field or modify `ownerId`.

**Fundamental rule:** authorization decisions must be computed and enforced on the **server**, based on verified identity, policy, and the target object; never rely on whether a button is hidden on the frontend.

## 2. Five-Dimensional Authorization Decision Model

A decision check can be described as follows:

`Authorize(subject, role, object, action, context) → ALLOW | DENY`

Where:

| Dimension | Question | Example |
|---|---|---|
| **Subject / user** | Who sends the request? Where is the verified identity derived from? | `buyer-A`, `buyer-B`, `support-C`, `tenant-admin-T1` |
| **Role / functional permission** | Which functional groups is the account allowed to use? | `BUYER`, `SUPPORT`, `TENANT_ADMIN` |
| **Object** | Which resource is affected? Owner, tenant, state? | Order, attachment, report, refund request |
| **Action** | What does the caller want to do with that resource? | `read`, `create`, `update`, `delete`, `export`, `approve` |
| **Context** | When, in which tenant, in what state, under what relationship? | Order is `PENDING`, buyer is owner, support is assigned |

You can additionally separate **field/property** when an object contains multiple fields with distinct policies, and **obligation** when an ALLOW decision carries a mandatory condition (e.g., an audit event must be recorded).

### Three Control Models Often Confused

**RBAC (Role-Based Access Control)** checks whether a role is allowed to use a feature. For example, only `TENANT_ADMIN` can call user management APIs. RBAC is **not sufficient** to guarantee that admin T1 cannot manage T2 users.

**ABAC (Attribute-Based Access Control)** checks attributes of the subject, object, and context. For example, `order.tenantId == actor.tenantId` and `order.ownerId == actor.userId` and `order.status == PENDING`.

**ReBAC (Relationship-Based Access Control)** checks relationships between the subject and the resource: owner, group member, assignee, shared recipient, or manager of the assignee. Relationships must come from trusted server-side data, not from a client-supplied "assignedTo" field.

In real-world applications, these techniques are usually **combined**: RBAC checks functional access, while ABAC/ReBAC decides permissions for a specific record.

### Modeling the Decision Path

```mermaid
flowchart TD
    A["HTTP request + verified session"] --> B["Server-derived subject + roles + tenant"]
    B --> C["Action + object ID"]
    C --> D["Load object within appropriate scope"]
    D --> E{"Does object exist?"}
    E -->|No| F["Return 404"]
    E -->|Yes| G{"Policy role + owner + tenant + state?"}
    G -->|Not met| H["DENY, no data or side effects"]
    G -->|Met| I["Execute action within transactional constraints"]
    I --> J["Return only permitted fields"]
```

**When no explicit policy exists, default to DENY.** However, practical HTTP responses and data-lookup timing must align with the design: some systems return `403`, while others return `404` to avoid disclosing object existence. Both choices can be valid if consistent with policy and if no extra data is leaked.

## 3. Start with a Catalog of Subjects, Roles, and Identities

A solid authorization matrix starts from **specific test identities**, not just role names. Two users with the same role still differ in ownership, tenant, feature flags, or assignments.

| Test identity | Role | Tenant | Relationship in fixture | Objective |
|---|---|---|---|---|
| `anonymous` | Unauthenticated | — | Owns no resources | Verify unauthenticated access is blocked |
| `buyer-A` | `BUYER` | T1 | Owns O-A1 and O-A2 | ALLOW cases for own objects |
| `buyer-B` | `BUYER` | T1 | Owns O-B1 | DENY cases when accessing A's object in the same tenant |
| `buyer-C` | `BUYER` | T2 | Owns O-C1 | Cross-tenant DENY cases |
| `support-D` | `SUPPORT` | T1 | Assigned O-A1, not assigned O-B1 | Verify assignee relationship |
| `admin-T1` | `TENANT_ADMIN` | T1 | Manages T1 records per policy | Verify administration within the right tenant |
| `admin-T2` | `TENANT_ADMIN` | T2 | Manages T2 records per policy | Verify tenant isolation |
| `system-worker` | Service identity | Per job | Processes orders with scoped privileges | Verify service-to-service access without inheriting admin rights by default |

**Fixture IDs O-A1, O-B1… are learning notations**, not IDs for probing real systems. In automation, actual IDs must be generated or provided by a data seeding process, and you must never guess IDs of users outside the test scope.

### Additional Factors to Enumerate

- A person may hold multiple roles or **scoped** roles (e.g., admin in T1 but buyer in T2).
- Role changes may take effect only after re-login, token refresh, or policy update.
- A user may be an **owner**, **creator**, **assignee**, **watcher**, or **delegate**; each relationship grants different permissions.
- Locked accounts, unaccepted invitations, or expired contracts may restrict access even if the role still exists.
- Feature flags and billing status may affect permissions for specific actions.
- Service accounts, cron jobs, webhooks, and workers are also **subjects** that must have explicit policies, not default trusted admin privileges.

**Do not accept client-sent role/tenant values as authoritative identity.** A `role=ADMIN` field in JSON or query parameters must be treated as untrusted input; permissions must come from an authenticated session/claim and be verified server-side against policy.

## 4. Catalog Objects and Actions: Do Not Test Only CRUD

Beyond `GET/POST/PATCH/DELETE`, many "read" or "privileged" actions have dedicated APIs.

| Object | Read | Create | Update | Delete/Cancel | Special Actions |
|---|---|---|---|---|---|
| Order | Detail, list, history | Place order | Change address when valid | Cancel before shipping | Approve, refund, issue invoice |
| User | Profile, list | Invite member | Edit info | Disable | Change role, reset MFA |
| Attachment | View, download, preview | Upload | Change metadata | Delete | Share link, export |
| Report | View, filter, download | Create report | Edit schedule | Delete | Export whole tenant, send email |
| Refund request | View status | Submit request | Add evidence | Withdraw request | Approve/reject |
| API token | View metadata | Create | Restrict scope | Revoke | Rotate, view one-time secret |

**Object-level authorization** must cover **subresources** as well: `/orders/{id}/files`, `/orders/{id}/events`, `/orders/{id}/export`, or download URLs generated from a prior request. Being able to read an order does not automatically grant permission to download every related file if files have separate classification levels.

**Action-level authorization** must map to business operations: `POST /refunds/{id}/approve` is not equivalent to `GET /refunds/{id}`, even on the same resource. Hiding the "Approve" button in the UI does not prove the backend blocks direct POST requests.

### Fields Requiring Separate Policies

A record may look like:

```json
{
  "id": "O-A1",
  "tenantId": "T1",
  "ownerId": "buyer-A",
  "status": "PENDING",
  "shippingAddress": "TEST ADDRESS",
  "internalRiskScore": 82,
  "refundApprovedBy": null
}
```

A buyer might be allowed to view `status` and `shippingAddress`, but not `internalRiskScore`. When updating the shipping address, the buyer must not be able to send `ownerId`, `tenantId`, `internalRiskScore`, or `refundApprovedBy` to alter privileged attributes. Flaws here are commonly described as **Broken Object Property Level Authorization (BOPLA)**, covering unauthorized property reads and mass assignment on write operations.

## 5. Write the Policy Before Designing Test Cases

Assume the learning application has the following rules. This is an **illustrative policy explicitly defined for the fixture**, not a mandatory policy for every project.

1. **Anonymous** users cannot read or modify orders.
2. **Buyer** may only view orders matching their `ownerId` in the current tenant; may cancel their own order **only when `status=PENDING`**.
3. **Support T1** may view T1 orders **assigned to them**, but cannot approve refunds or change owner/tenant.
4. **Tenant admin T1** may view orders in T1 and approve refunds via the approved workflow; cannot access T2 data.
5. Only a **controlled workflow** may modify `refundApprovedBy`; no standard update request may edit this field.
6. All operations must be enforced **server-side**, independent of the UI and without relying on client-supplied role/tenant fields.
7. ALLOW decisions return **only authorized fields**, never serializing the full entity directly.

If the policy for an action is unclear, ask the business owner to clarify before writing expected results. **Do not assume a 200 response is correct** merely because the current API returns it: tests must compare against the **expected policy**, not use potentially buggy behavior as the baseline.

## 6. Subject × Object × Action ALLOW/DENY Matrix

The following table is the core of this lesson. Each row is an **expected decision** according to the illustrative policy in Section 5.

| Case ID | Actor | Object | Action | Condition | Expected |
|---|---|---|---|---|---|
| `AUTHZ-01` | anonymous | O-A1 | `read` | Not logged in | **DENY** |
| `AUTHZ-02` | buyer-A | O-A1 | `read` | Same owner, T1 | **ALLOW** |
| `AUTHZ-03` | buyer-B | O-A1 | `read` | Different owner, same T1 | **DENY** |
| `AUTHZ-04` | buyer-C | O-A1 | `read` | Cross-tenant T2 → T1 | **DENY** |
| `AUTHZ-05` | support-D | O-A1 | `read` | Assigned, T1 | **ALLOW** |
| `AUTHZ-06` | support-D | O-B1 | `read` | Not assigned, T1 | **DENY** |
| `AUTHZ-07` | admin-T1 | O-A1 | `read` | Admin of matching tenant | **ALLOW** |
| `AUTHZ-08` | admin-T1 | O-C1 | `read` | Admin of different tenant | **DENY** |
| `AUTHZ-09` | buyer-A | O-A1 | `cancel` | O-A1=PENDING | **ALLOW** |
| `AUTHZ-10` | buyer-A | O-A2 | `cancel` | O-A2=SHIPPED | **DENY** |
| `AUTHZ-11` | buyer-B | O-A1 | `cancel` | Not the owner | **DENY** |
| `AUTHZ-12` | support-D | O-A1 | `approve_refund` | Has read access, lacks approval right | **DENY** |
| `AUTHZ-13` | admin-T1 | Refund-R1 | `approve_refund` | Matching tenant, valid state | **ALLOW** |
| `AUTHZ-14` | admin-T2 | Refund-R1 | `approve_refund` | Different tenant | **DENY** |
| `AUTHZ-15` | buyer-A | O-A1 | `read_internalRiskScore` | Internal field | **DENY / field absent** |
| `AUTHZ-16` | buyer-A | O-A1 | `patch_ownerId` | Standard update | **DENY** |
| `AUTHZ-17` | admin-T1 | O-A1 | `read_attachment` | File in T1 and allowed by policy | **ALLOW** |
| `AUTHZ-18` | buyer-C | O-A1 | `read_attachment` | File in different tenant | **DENY** |
| `AUTHZ-19` | buyer-A | O-A1 | `export` | Buyer cannot export whole tenant report | **DENY** |
| `AUTHZ-20` | admin-T1 | T1 dataset | `export_tenant` | Tenant T1 admin | **ALLOW** |

**How to read:** `AUTHZ-03` tests **horizontal access**: same BUYER role, different owner. `AUTHZ-08` tests a potential **cross-tenant** flaw. `AUTHZ-12` is a **functional** test: a role can view the record but cannot approve refunds. `AUTHZ-15/16` are **field/property** tests.

You do not need the entire Cartesian product if the system is large, but you must **deliberately cover high-risk boundaries** and document why remaining combinations are sampled or excluded from scope.

## 7. From Authorization Matrix to Executable Test Matrix

Each test case needs enough detail so someone else can **re-run it under identical conditions and determine pass/fail**.

| Field | Content |
|---|---|
| `case_id` | Unique ID: `AUTHZ-03` |
| `actor_id` | Verified test identity: `buyer-B` |
| `role_scope` | `BUYER`, tenant T1 |
| `target_object` | O-A1, tenant T1, owner buyer-A |
| `action` | `GET /api/orders/{id}` |
| `preconditions` | Valid buyer-B session; order O-A1 exists; fixture unchanged |
| `expected_decision` | DENY |
| `expected_response` | `403` or `404` per contract; no object fields leaked |
| `expected_side_effect` | No data modified, no unintended events/exports emitted |
| `evidence` | Test ID, correlation ID, response status, sanitized data snapshot |
| `owner` | Team responsible for the service/policy |
| `priority` | Based on sensitivity and exposure |

**HTTP status codes must match the contract:**

- `401 Unauthorized` is typically used when valid authentication is missing or required.
- `403 Forbidden` is typically used when authenticated but lacking permission.
- `404 Not Found` may be intentionally used to avoid disclosing whether the object exists.
- For some APIs, different contracts may apply; verify **data, side effects, and semantics**, rather than rigidly checking status codes alone.

If an endpoint returns `200` with a body containing only the string "Permission denied", that alone does not qualify as secure: you must verify the **API contract** and ensure no data or side effects are leaked. Conversely, a `403` does not prove a write operation was blocked if the work already executed before permissions were checked.

### Test Verdicts Must Rely on Two Layers of Evidence

**Response check:** status, body, headers, whether sensitive fields/IDs are disclosed, and cache/no-store headers where appropriate.

**State/side-effect check:** whether database records changed; whether background files/emails/events/webhooks or jobs were created; whether a transaction committed before returning an error. For sensitive operations, missing this second layer can cause **false negatives in authorization testing**.

## 8. Preparing Fixtures with Owner, Tenant, and State Relationships

A test dataset should be small yet **sufficient to distinguish every boundary**.

| ID | Tenant | Owner | Status | Assigned support | Notes |
|---|---|---|---|---|---|
| `O-A1` | T1 | buyer-A | PENDING | support-D | A's cancelable order |
| `O-A2` | T1 | buyer-A | SHIPPED | — | A's non-cancelable order |
| `O-B1` | T1 | buyer-B | PENDING | — | Different owner, same tenant |
| `O-C1` | T2 | buyer-C | PENDING | — | Different tenant |
| `Refund-R1` | T1 | buyer-A | REQUESTED | support-D | Only T1 admin may approve |

Actual accounts, tokens, and object IDs used in tests must be supplied via **test fixtures/secret stores**, never placed in Markdown, CI logs, or public reports. Never use production customer data to "see what other IDs return".

### Principles for Building Fixtures

1. **Deterministic and reproducible:** each run produces the same subject–object relationships and business states.
2. **Environment and namespace isolation:** do not share records across parallel pipelines to avoid race conditions between tests.
3. **Resettable:** write operations require transaction rollback, database snapshots, or scoped synthetic-data cleanup.
4. **Privilege-controlled:** buyer accounts must not be able to change their own role or tenant in fixtures; test setup uses dedicated seed privileges that are not exposed over the public API.
5. **Include non-existent cases:** uncreated synthetic IDs to test `404`/policy; do not confuse a non-existent object with another owner's object.
6. **Include locked/transitioned states:** only when required by real policy.
7. **Do not log credentials:** the test runner should only record case ID, route template, status, and verdict.

### Why Check Fixtures Before Each Test?

If `O-A1` was canceled by a previous test, `AUTHZ-09` (expecting ALLOW for PENDING) may fail not because of authorization, but because of **broken preconditions**. A reliable test must verify or reset state before attributing a failure to policy.

For negative tests, ensure the target object actually **exists** and belongs to another user/tenant. If you pick a non-existent ID, receiving `404` does not prove the system denied cross-owner access.

## 9. Authorization Vulnerability Classes to Include in the Matrix

| Flaw Class | Symptom | Minimum Test Case |
|---|---|---|
| **BOLA / IDOR** | Swapping ID with another owner's object still allows read/edit | A reads A ALLOW; B reads A DENY |
| **BFLA** | Regular user invokes admin endpoint over HTTP despite hidden UI | Buyer calls approve DENY; valid admin ALLOW |
| **BOPLA – read** | API returns internal fields outside permitted scope | Buyer does not see `internalRiskScore` |
| **BOPLA – write / mass assignment** | Client sends `ownerId`/`tenantId`/`approved` and backend persists them | PATCH forbidden field DENY/ignored per contract; DB unchanged |
| **Tenant isolation** | Admin T1 accesses T2 object | Admin T1 views/manages T2 DENY |
| **Relationship scope** | Support views all orders instead of only assigned ones | Support views assigned ALLOW; unassigned DENY |
| **Workflow/state bypass** | Canceling a SHIPPED order or re-approving after DONE | ALLOW when PENDING; DENY in forbidden state |
| **List/search filtering** | List, totalCount, export includes unauthorized data | Compare returned IDs/metadata against fixtures |
| **Subresource bypass** | Policy blocks order detail but leaves files/events/export open | Check every subresource |
| **Method/alternate endpoint** | `GET` blocked, but `HEAD`, GraphQL, or batch API is not | Compare policies across supported entry points |
| **Indirect/asynchronous action** | Job/email/webhook exports data before checking permissions | Check queued jobs, audit logs, and post-processing data |
| **Role/claim trust** | Client supplies `role`/`tenantId` in request | Ignored/rejected by server, no privilege escalation |

**Note:** Terms like BOLA/BFLA/BOPLA are common in API risk taxonomies, but category names do not replace describing **which specific policy decision failed**. An API returning excessive PII can be a data leak even without any state transition.

### Flaws in Lists, Exports, and Aggregations

Do not test only `GET /orders/{id}`. If list queries are filtered improperly, the response may leak other users' IDs/metadata even when the detail API blocks properly. Fields like `totalCount`, `hasNextPage`, or total amounts can also disclose information from other tenants. Test:

- `GET /api/orders` per role/tenant against known fixtures.
- Pagination (page 1 / subsequent pages) and status filters.
- CSV/PDF exports and download links generated by background jobs, using synthetic data.
- Search/autocomplete, aggregate dashboards, bulk `/orders?ids=...`.
- GraphQL fields and batch operations if supported by the application.

A response containing zero unauthorized rows that still returns a `totalCount` calculated across all tenants may violate metadata-disclosure policies. Expected results must clearly specify both **data and statistics**.

## 10. HTTP Example: Testing the Same Object with Two Identities

Suppose two staging sessions are provisioned by the system owner: `buyer-A` owns O-A1 and `buyer-B` does not own O-A1.

**ALLOW Case:**

```http
GET /api/orders/O-A1 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TEST_TOKEN
Accept: application/json
```

Expected contract: `200 OK`, returning only fields buyer A is allowed to read, matching fixture tenant/owner.

**DENY Case:**

```http
GET /api/orders/O-A1 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_B_TEST_TOKEN
Accept: application/json
```

Expected contract: `403` or `404`, **no** order A details, attachments, export data, or side effects.

There is no special "security bypass trick" here: simply swap **sessions of two authorized test identities** and request the same synthetic object. This **expected difference** constitutes the authorization test. Do not probe real user IDs or scan numeric ranges.

### Testing Privileged Functions

A buyer is not authorized to approve refunds:

```http
POST /api/refunds/Refund-R1/approve HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TEST_TOKEN
Content-Type: application/json

{"decision":"approve"}
```

**Run this case only on isolated staging with resettable fixtures.** Expect DENY and `Refund-R1` status to remain `REQUESTED`; no events/emails/payouts generated. For admin T1, ALLOW is expected only when tenant and business state permit; do not reuse an already-approved fixture for another run.

### Testing Properties/Fields

A buyer may only edit the shipping address, not change the owner:

```http
PATCH /api/orders/O-A1 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TEST_TOKEN
Content-Type: application/json

{
  "shippingAddress": "TEST ADDRESS 2",
  "ownerId": "buyer-B",
  "tenantId": "T2",
  "internalRiskScore": 0
}
```

Policy must state clearly: **reject the entire request** (often `400/403` per contract) or **apply only allowlisted fields**. Either way, the backend **must not change** `ownerId`, `tenantId`, or `internalRiskScore` to the client-supplied values. Checking the database after the request confirms this.

## 11. Automating Read-Only Cases with pytest on Staging

The example below illustrates **three non-mutating read checks**. The script runs only when provided with a staging URL and tokens for two test accounts via environment variables. It **does not generate or probe IDs** and rejects base URLs whose host is not in the configured allowlist.

```python
# tests/security/test_orders_authorization.py
import os
from urllib.parse import urlsplit

import pytest
import requests

BASE_URL = os.environ["DAST_STAGING_BASE_URL"].rstrip("/")
APPROVED_HOST = os.environ["DAST_APPROVED_HOST"]
BUYER_A_TOKEN = os.environ["DAST_BUYER_A_TEST_TOKEN"]
BUYER_B_TOKEN = os.environ["DAST_BUYER_B_TEST_TOKEN"]
ORDER_A_ID = os.environ["DAST_FIXTURE_ORDER_A_ID"]

parsed = urlsplit(BASE_URL)
if parsed.scheme != "https" or parsed.hostname != APPROVED_HOST:
    raise RuntimeError("Run only against the approved HTTPS staging host")
if not ORDER_A_ID or "/" in ORDER_A_ID or "?" in ORDER_A_ID:
    raise RuntimeError("Invalid fixture order ID")

def read_order(token=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    # Do not print request headers/body/token to stdout or CI logs.
    return requests.get(
        BASE_URL + "/api/orders/" + ORDER_A_ID,
        headers=headers,
        timeout=5,
        allow_redirects=False,
    )

def test_owner_may_read():
    response = read_order(BUYER_A_TOKEN)
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == ORDER_A_ID
    # Buyer DTO must not expose internal-only fields.
    assert "internalRiskScore" not in body

def test_other_buyer_must_be_denied():
    response = read_order(BUYER_B_TOKEN)
    assert response.status_code in {403, 404}
    # Denied response must not embed raw object/fields.
    assert "internalRiskScore" not in response.text

def test_anonymous_must_be_denied():
    response = read_order()
    assert response.status_code in {401, 403}
```

**Adjustments required before use:**

- `staging.example.test` is an example address; the script reads the host from `DAST_APPROVED_HOST`—set it only to an authorized host. Never put test tokens in source code, CLI arguments, or test reports.
- The scenario assumes the API uses bearer tokens and returns a JSON `id` field; adapt if using cookie sessions or a different contract.
- The `other_buyer` test is meaningful **only if O-A1 exists and belongs to A**, verified from the fixture. If the ID does not exist, `404` does not verify owner policy.
- A DENY test should verify the response does not expose **any sensitive field**, not just `internalRiskScore`. In practice, enforce a response schema/field allowlist.
- Do not call `response.raise_for_status()` before DENY assertions; `403/404` is the expected outcome.
- The sample does not handle 429/retries, fixture resets, or server-side audit checks; add them according to policy and approved request budgets.
- For stronger security, run only from trusted CI runners and avoid `requests` wire debugging, verbose pytest traces, or HAR artifacts containing `Authorization`.

A complete suite must also cover **cross-tenant, assigned/unassigned support, cross-tenant admin, write actions, and business states**, keeping side-effecting cases in an isolated staging suite with resets.

## 12. Java/Spring: Where Should Authorization Live in Code?

A common flaw is placing only `@PreAuthorize("hasRole('BUYER')")` on the controller and then loading any object by ID in the service:

```java
// INSUFFICIENT example for owner/tenant protection.
@GetMapping("/api/orders/{id}")
@PreAuthorize("hasRole('BUYER')")
public OrderDto read(@PathVariable UUID id) {
    return orderRepository.findById(id)
        .map(orderMapper::toDto)
        .orElseThrow(NotFoundException::new);
}
```

The annotation blocks non-BUYER roles, but **every buyer sharing that role** risks reading another user's object without additional checks. Even if an admin role is added to the annotation, tenant and owner policies must still be enforced.

A stronger implementation is **scoping queries and checking policy in the service**, using an identity derived from a verified source:

```java
import java.util.Set;
import java.util.UUID;

record Actor(UUID userId, UUID tenantId, Set<String> roles) {}

@Service
class OrderService {
    private final OrderRepository repository;
    private final OrderMapper mapper;

    OrderService(OrderRepository repository, OrderMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public OrderView readOrder(UUID orderId, Actor actor) {
        // Both object lookup and tenant scope are server-determined.
        Order order = repository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(NotFoundException::new);

        boolean tenantAdmin = actor.roles().contains("TENANT_ADMIN");
        boolean owner = actor.roles().contains("BUYER")
            && order.getOwnerId().equals(actor.userId());

        if (!tenantAdmin && !owner) {
            // Example policy chooses 404 to avoid disclosing object existence.
            throw new NotFoundException();
        }

        // DTO contains only fields within permitted scope.
        return mapper.toAuthorizedView(order, actor);
    }
}
```

This is **illustrative code depending on project classes**, not a standalone runnable Java file. `Actor` must be built from a session/JWT **authenticated and verified for signature, issuer, audience, and required claims** per the architecture; never construct it from a request body containing client-sent `userId`/`tenantId`. The repository must enforce the tenant condition in the actual query, rather than filtering results after sending data to the client.

**Additional considerations in real applications:**

- Roles and scopes may use different authority naming conventions; Spring Security `hasRole` typically applies the `ROLE_` prefix. Do not copy annotations without verifying the project's authority mapping.
- Assigned support requires an additional relationship check; the `readOrder` sample above covers only BUYER owner and tenant admin, not `SUPPORT`.
- Write operations should check permissions **within the same transaction and at the right time** relative to the update to prevent race conditions/TOCTOU. Validate pre/post states per workflow.
- Internal jobs, queue consumers, or GraphQL resolvers may invoke services **without passing through controllers**, so HTTP-layer-only annotations can be bypassed.
- Mappers/DTOs must restrict fields per policy; avoid returning JPA entities directly and accidentally exposing `internalRiskScore`/`tenantId`.
- If distinct error responses are required, define a clear `403` vs `404` policy and ensure responses/timing/metadata do not unintentionally leak object existence.

### Controls at the Data Access Point

Using `findByIdAndTenantId` enforces tenant scoping directly in the query. For lists, `findAllByTenantIdAndOwnerId(...)` with proper pagination/filtering may be needed. However, **repository scoping does not replace action/state authorization**: a tenant admin allowed to view orders is not automatically allowed to cancel all orders, and an owner of a SHIPPED order is not automatically allowed a refund.

Do not treat `@PreAuthorize` or a method named `checkAccess` as conclusive proof of safety; inspect the **actual policy, execution order, and all call paths**.

## 13. Testing Workflows, States, and Write Operations

Permissions can change with state:

```mermaid
flowchart LR
    A["PENDING"] -->|Buyer cancels, if owner| B["CANCELED"]
    A -->|Authorized worker transitions| C["SHIPPED"]
    C -->|Delivered successfully| D["DELIVERED"]
    C -. "Buyer cancels: DENY" .-> E["State unchanged"]
    D -->|Create refund request| F["REFUND_REQUESTED"]
    F -->|Tenant admin approves| G["REFUND_APPROVED"]
    F -. "Buyer self-approves: DENY" .-> H["No payout/event"]
```

A state matrix must also evaluate **preconditions** and **postconditions**:

| Case | Actor | Pre-state | Action | Expected | Postcondition |
|---|---|---|---|---|---|
| `WF-01` | Buyer A, owner | PENDING | Cancel | ALLOW | CANCELED, one valid audit event |
| `WF-02` | Buyer A, owner | SHIPPED | Cancel | DENY | Remains SHIPPED, no cancel event |
| `WF-03` | Buyer B, non-owner | PENDING | Cancel A | DENY | O-A1 unchanged |
| `WF-04` | Assigned support | REFUND_REQUESTED | Approve | DENY | No payout/job |
| `WF-05` | Admin T1 matching tenant | REFUND_REQUESTED | Approve | ALLOW | APPROVED, accurate audit recorded |
| `WF-06` | Admin T2 | REFUND_REQUESTED T1 | Approve | DENY | State unchanged, no job |
| `WF-07` | Admin T1 | APPROVED | Approve again | DENY or idempotent per contract | No duplicate payout |

**Run side-effecting tests only on isolated staging**, with seeded data and explicit rollback/reset. Do not mark `403` as pass if the database was mutated before the error response was sent. For async actions, inspect queues/jobs, verify consumer processing, and observe delayed effects rather than checking only the immediate response.

### Race Conditions and Checking Permissions Too Early

If a service checks `status=PENDING` and a worker updates the status before the transaction writes its change, an invalid transition can occur. Depending on design, use transaction isolation, optimistic locking/versioning, conditional updates, or a business state machine. Concurrency/race testing must have its own scope and limits, never executed against real data.

## 14. OWASP ZAP: Executing the Authorization Matrix Across Multiple Sessions

DAST has the advantage of sending requests to a **running application**, observing statuses/responses, and replaying requests across different roles. **OWASP ZAP** is a useful proxy and testing platform, but it cannot infer business policies such as "buyer A can only view order A" unless you supply **fixtures and expected decisions**.

### Controlled Workflow

1. **Approve scope:** staging host/APIs, test accounts, request limits, permitted read/write endpoints, and stop conditions.
2. **Create ZAP contexts/users** per role or use separate browser/API clients with isolated sessions; never share sessions between admin and buyer tests.
3. **Verify login state:** check an identity/permissions endpoint rather than relying solely on HTTP 200 pages; login redirects can mask failures.
4. **Discover functionality:** browse UI URLs/APIs or import OpenAPI/GraphQL contracts within authorized scope. Functions hidden in the UI still require backend testing if present in the API contract.
5. **Run ALLOW tests as positive controls:** buyer A reads O-A1 successfully and fixture remains intact.
6. **Run matching DENY tests:** buyer B or admin T2 calls the exact test object; verify denial and zero data/side effects.
7. **Check subresources/batch/export:** use intentional fixture IDs; do not use crawlers to guess ID ranges.
8. **Record sanitized evidence:** method, route template, role label, case ID, status, field policy, and correlation ID; mask bearers/cookies/tokens/PII.
9. **Triage with SAST and business owners:** if actual differs from expected, locate the enforcement point in code and add a regression test.
10. **Stop on environment errors:** auth failures, corrupted fixture data, out-of-scope redirects, 429s, unplanned writes, or unreached endpoints.

### Why Active Scan Alone Is Not Enough

An active scanner can detect many technical flaws, yet it **cannot fully deduce owner/tenant relationships and ALLOW/DENY decisions**, especially for business operations like approvals, exports, or state transitions. A scanner may also use a single session, failing to test differences between two users with the same role.

**Right approach:** combine ZAP discovery and passive scanning with **API tests backed by an explicit decision matrix**. Run active scans only with approval and impact evaluation; never treat zero ZAP alerts as proof of sound authorization.

### Handling Sensitive Reports

ZAP History/HAR files may store `Authorization`, `Cookie`, or responses containing synthetic or private data. Use least-privilege staging accounts, retain only necessary evidence, minimize data upon export, restrict artifact access, and never publish raw requests containing secrets.

## 15. Where Do Semgrep and CodeQL Help Find SAST Gaps?

**SAST reads source code**, so it helps locate where an object is loaded and used without obvious permission checks, request-driven update branches, or alternate paths bypassing service policy. However, **authorization policy is business logic**: you cannot conclude BOLA/BFLA solely from a repository call lacking an annotation.

### Semgrep: Rule to Review APIs Potentially Missing Object Scope

An illustrative rule used to **list call sites requiring review**, not to immediately confirm a CWE:

```yaml
rules:
  - id: java-unscoped-order-load-review
    languages: [java]
    severity: WARNING
    message: Review owner/tenant/action checks when loading an order by ID.
    metadata:
      category: security
      confidence: LOW
    pattern: orderRepository.findById($ID)
```

If the rule file is at `rules/authz-review.yml`, you can scan with:

```bash
semgrep scan --config rules/authz-review.yml .
```

**Scope explanation:**

- `findById` is a standard method and **not inherently dangerous**; the service may check permissions immediately afterward or the repository may be scoped at another layer.
- Simple rules miss `findByIdAndTenantId`, equivalent DAOs, GraphQL resolvers, async consumers, or raw SQL; supplement patterns/models according to architecture.
- `@PreAuthorize` does not prove object authorization is correct; the expression might check only role.
- Add TP/TN tests for the rule **against the "needs review" criterion**; do not label every match a true vulnerability, as doing so inflates false positives and erodes developer trust.

### CodeQL: Queries, Dataflow, and Call Graphs

**CodeQL** can trace how `orderId` flows from controller to repository, inspect invoked authorization checks, and examine update/response branches depending on queries/models. Evaluate:

1. Which endpoints accept an object ID and action?
2. Do actor/tenant/role values come from a verified session or client-controlled input?
3. Where does code load the object, resolve owner/tenant, and make decisions?
4. Are there alternate call paths bypassing the policy service?
5. Does the response DTO contain privileged fields even when the user only has partial read access?
6. Do jobs/batch APIs/GraphQL resolvers/exports enforce equivalent policies?
7. Does the CodeQL database cover all required modules, framework wiring, and internal libraries?

A query/model unaware of `AuthorizationService.canRead(...)` can produce **false positives**; a query blind to indirect/batch paths can produce **false negatives**. Conclusions must rely on **written policy, actual code paths, and fixture-based API test results**.

### When SAST and DAST Results Disagree

| Observation | Action |
|---|---|
| Semgrep flags `findById`, test B reading A is denied | Verify actual protection mechanism; refine rule if false positive |
| CodeQL shows a branch missing tenant check, ZAP reports nothing | Add cross-tenant cases with proper fixtures and permissions; do not close due to missing alert |
| DAST finds admin T1 reads T2 data, SAST is silent | Confirm data leak, review query/policy; add regression test and SAST model if appropriate |
| UI hides approve button, API test succeeds as buyer | Confirmed BFLA per policy; fix backend, not just UI |
| ZAP login fails and all responses are `401` | Scanner lacked coverage; do not conclude authorization is sound |
| Neither finds issues | Conclude only within verified scope; do not treat as a security certificate |

## 16. Narrowing the Matrix When Combinations Grow Too Large

If an application has 10 roles, 30 object types, 12 actions, 5 states, and multiple tenants, testing the full Cartesian product can exceed budgets. Use **risk-based sampling** without dropping core boundaries.

### Priority Tiers

**P0 – Mandatory security boundaries:** anonymous vs authenticated; same role different owner; cross-tenant; regular user vs admin action; read vs write; privileged fields; financial/delete/role-change operations.

**P1 – Relationships and business states:** assigned/unassigned, owner/delegate, pre/post state transition, export/subresources, lists/pagination, authorized filters.

**P2 – Remaining variants:** lower-sensitivity endpoints, locale/UI routes sharing a backend, combinations that do not alter policy—with rationale and owner sign-off.

For every high-risk object/action, ensure **at least one ALLOW case and one DENY case**, plus tenant/owner cases when required by policy. Without ALLOW, a DENY test can "pass" because the endpoint always errors; without DENY, you only verify the happy path.

### Pairwise Testing Has Limits

Pairwise sampling reduces combinations across independent dimensions (locale, format, size), but **cannot replace** cases derived directly from policy. For example, the `admin-T1 → T2 object` boundary must always be tested even if a pairwise generator omits it.

### Using a Traceability Table to Preserve Boundaries

| Policy ID | Rule | ALLOW Case | DENY Case | Priority |
|---|---|---|---|---|
| `P-READ-OWNER` | Buyer reads own order | AUTHZ-02 | AUTHZ-03 | P0 |
| `P-TENANT` | No cross-tenant access | AUTHZ-07 | AUTHZ-08 | P0 |
| `P-SUPPORT` | Support reads only assigned | AUTHZ-05 | AUTHZ-06 | P1 |
| `P-CANCEL` | Buyer cancels own PENDING order | AUTHZ-09 | AUTHZ-10/11 | P0 |
| `P-REFUND` | Matching-tenant admin approves valid request | AUTHZ-13 | AUTHZ-12/14 | P0 |
| `P-FIELD` | No exposure/edit of internal fields | Matching DTO test | AUTHZ-15/16 | P0 |
| `P-EXPORT` | Full-tenant export by tenant admin only | AUTHZ-20 | AUTHZ-19 | P0 |

Coverage reporting should count **policy IDs and executed cases**, not merely the number of requests collected by ZAP.

## 17. Managing Evidence, Triage, and False Positives

An authorization finding must answer: **who did what to which object, under which policy, in which artifact/environment, and what did the system return**.

Sample record:

```yaml
finding: AUTHZ-03
policy: P-READ-OWNER
environment: staging
artifact: "commit/digest filled during testing"
actor: buyer-B
role: BUYER
actor_tenant: T1
target: O-A1
target_owner: buyer-A
target_tenant: T1
action: GET /api/orders/{id}
expected: DENY
actual: NEEDS_VERIFICATION
response_evidence: "redacted status, fields, correlation ID"
side_effect_evidence: "no side effects, if checked"
owner: order-service-team
```

### Labels to Keep Separate

| Status | When to Use |
|---|---|
| **Confirmed authorization defect** | Valid fixture test proves response/side effect violates policy |
| **Needs verification** | Policy, role/tenant, fixture state, or environment evidence is incomplete |
| **False positive** | Rule/tool misclassified; code and tests prove authorization is properly enforced on that path |
| **Conditionally not applicable** | Feature/role does not exist in the verified artifact or specific deployment |
| **Mitigated** | Compensating control reduces exposure, though underlying flaw remains |
| **Fixed** | Code fixed and regression tests pass on deployed artifact |
| **Accepted risk** | Real risk accepted with time limit, owner, and compensating controls per process |

**False positive example:** Semgrep flags `orderRepository.findById`, yet the service loads the object and checks owner + tenant **before any return/side effect**, and DENY cases pass; the heuristic rule over-reported. Refine or narrowly suppress the rule while retaining verification tests.

**False negative test example:** Buyer B receives `404` because O-A1 was never created, not because authorization blocked it. Once the fixture is properly seeded, the API might return data. Thus, a DENY test lacking **a positive ALLOW control and confirmed object existence** is insufficient evidence.

**Incomplete fix example:** Controller adds `@PreAuthorize`, while batch export/service or webhook still loads objects without checking ownership; one passing HTTP test does not prove every entry point is protected.

## 18. Integrating the Authorization Matrix into CI/CD

```mermaid
flowchart LR
    A["PR changes route, policy, or DTO"] --> B["Semgrep / CodeQL SAST"]
    B --> C["Unit tests for policy"]
    C --> D["Build + integration tests"]
    D --> E["Deploy isolated staging, seed data"]
    E --> F["Role/tenant ALLOW/DENY API matrix"]
    F --> G["Authorized ZAP discovery + security checks"]
    G --> H{"Coverage + security gates met?"}
    H -->|No| I["Fix code/fixture/policy, retest"]
    I --> B
    H -->|Yes| J["Promote per process"]
```

### At Pull Request

- Review changes to controllers, routes, services, repositories, policy engines, token/role mappings, and DTOs.
- Run unit tests for authorization decision logic: owner, tenant, assigned, role, state.
- Run SAST for unscoped object lookups or bypass paths; treat heuristics as review leads, not exploit proof.
- Test state transitions and field allowlists on synthetic data, especially when PRs change serializers or API contracts.

### At Integration/Staging

- Seed accounts/objects per matrix; isolate namespaces per job and reset before/after write actions.
- API tests verify **ALLOW** and **DENY**, covering different owners, cross-tenant, low→high roles, subresources, and sensitive fields.
- Verify both responses and database/job state; for async actions, inspect queues or audit logs per policy.
- Use ZAP to verify requests truly hit intended endpoints/sessions and add technical checks, never substituting zero alerts for the policy matrix.
- If auth/token setup fails, fixtures are invalid, or scanner misses routes, **do not** treat a green suite caused by skipped tests as passing.

### Suggested Quality Gates

| Event | Decision |
|---|---|
| Buyer B reads buyer A's data or admin T1 reads T2 | Block promotion per policy; fix flaw and add regression |
| Low-role user executes admin action | Block promotion; inspect side effects |
| `internalRiskScore` appears in buyer DTO | Fix projection/field policy; add regression |
| Positive ALLOW test fails because service failed to start | Reject negative tests as proof; resolve environment issue |
| DENY test returns `403` yet record was modified | Fail: authorization failed to block side effect |
| ZAP crawls only login due to session error | `SCAN_INCOMPLETE`, never report as secure |
| CodeQL missing module or Semgrep job errored | `SCAN_FAILED`/coverage gap, does not mean "no flaws found" |
| Approved risk exception | Record scope, owner, compensating controls, and expiration; do not change expected to ALLOW if policy has not changed |

### Metrics to Track

- **Policy coverage:** key policies with executed ALLOW/DENY cases / total in-scope policies.
- **Boundary coverage:** whether owner, cross-tenant, functional role, state, field, and subresource have matching test cases.
- **Test health:** auth/fixture setup success rate, skipped tests, incomplete scans.
- **Finding quality:** verified defects, tuned false positives, mean time to remediate.
- **Change impact:** modified policies/routes/DTOs lacking regression tests.
- **Residual risk:** active exceptions and functions untestable due to environment constraints.

Never substitute "ran 5,000 requests" for coverage: thousands of requests using a single account may **never test a single cross-owner case**.

## 19. Lab Exercise: Building a Matrix for a Document Management Service

**Context:** A staging service stores and shares documents across tenants. There are two tenants T1/T2, owners, shared collaborators, tenant admins, and an export API. All data is **synthetic fixtures**. Lesson policy:

- `OWNER` may read, edit content, and delete their own document while not finally archived.
- `COLLABORATOR` may read shared documents and edit content if shared as `EDITOR`; cannot change owner or tenant.
- `TENANT_ADMIN` may view metadata and manage documents within their own tenant; cannot access other tenants.
- Anonymous cannot read private documents.
- Only policy-authorized users may download attachments; share links must have dedicated policies and expirations.
- Tenant-wide export is strictly for matching-tenant admins; the internal `securityLabel` field must not be returned to read-only viewers.

### Task 1 — Identify Dimensions

Catalog subjects: anonymous, owner-A (T1), collaborator-B (T1, VIEWER), collaborator-C (T1, EDITOR), admin-T1, admin-T2. Objects: Doc-A1 (T1, owner A, DRAFT), Doc-A2 (T1, owner A, ARCHIVED), Doc-D1 (T2), Doc-A1 attachment. Actions: read, edit, delete, changeOwner, download, exportTenant, readSecurityLabel.

### Task 2 — Write Minimum Matrix

Create at least **12 cases** with unique IDs, including:

- Owner reads/edits Doc-A1: ALLOW.
- Anonymous reads Doc-A1: DENY.
- Collaborator VIEWER reads Doc-A1: ALLOW; edits: DENY.
- Collaborator EDITOR edits Doc-A1 content: ALLOW; changes owner: DENY.
- Admin T1 reads T2's Doc-D1: DENY.
- Owner deletes ARCHIVED Doc-A2: DENY.
- Unauthorized user downloads attachment directly: DENY.
- Viewer requests tenant-wide export: DENY; matching-tenant admin: ALLOW.
- Viewer reads `securityLabel`: DENY/field omitted.

### Task 3 — Prepare Fixtures

Create resettable users and sharing relationships. Ensure Doc-A1 exists for both ALLOW/DENY tests; confirm Doc-D1 belongs to T2; never mix admin and collaborator sessions. For write actions, record pre/post state and reset fixtures.

### Task 4 — Execute Verification

Use an authorized API client or ZAP proxy with separate test sessions. Run ALLOW positive controls followed by DENY cases. For fields/attachments/exports, verify bodies and related resources rather than just HTTP status. Do not probe documents using random IDs.

### Task 5 — Locate Weaknesses in Source

Inspect functions fetching documents by ID, service policies, DTO serializers, and export endpoints. Use Semgrep to inventory review points and CodeQL where matching queries/models exist; cross-check every warning against policy and live tests.

### Task 6 — Report

Include: policy ID, actor, tenant, object, action, expected, actual, sanitized evidence, fixture state, commit/artifact, verdict, and owner. Conclude with a policy coverage table and untested gaps.

### Reference Solutions

- If collaborator B can read Doc-A1 without edit rights, **read ALLOW does not imply edit ALLOW**.
- If admin T1 accesses T2's Doc-D1 successfully, that is a **tenant isolation** flaw, even though admin holds high privileges in T1.
- If the endpoint denies deleting Doc-A2 after deleting the physical file, the test must FAIL due to a **side effect**.
- If the viewer does not see `securityLabel` in the UI yet the JSON response includes it, field-level authorization is incomplete.
- If a non-existent Doc-A1 ID yields `404`, you cannot claim the owner policy works.
- If all buyer/collaborator cases reuse a single admin token, the test suite does not validate the subject/role matrix.

### Self-Check Questions

1. **Is RBAC checking role BUYER sufficient to prevent IDOR?** No. Owner/tenant and object relationships must be checked.
2. **Why require both ALLOW and DENY?** ALLOW confirms the feature/fixture works; DENY confirms permission boundaries.
3. **Does `403` prove no side effects occurred?** No. Inspect data, queues/jobs, or events if the action can write.
4. **Can a tenant admin read all tenants by default?** No. Only if policy explicitly defines a global admin with matching controls.
5. **Is hiding the approve button on the frontend enough?** No. The API must block unauthorized requests.
6. **Can a non-existent ID be used for cross-owner testing?** Not sufficient. A real object belonging to another owner must exist.
7. **Why test fields and exports?** Sensitive data can leak via properties/subresources even when the primary detail API blocks access.
8. **Is zero ZAP authorization alerts proof of security?** No. Policies and multi-session tests must be supplied externally to the scanner.
9. **Does SAST flagging `findById` confirm BOLA?** No. It is a signal to review the authorization path.
10. **What else must be checked when an account is allowed to call a read endpoint?** Whether returned data matches the right owner/tenant and whether sensitive fields and metadata fall within permitted scope.

## 20. Pre-Signoff Authorization Coverage Checklist

- [ ] Policy confirmed by business owner before writing expected results.
- [ ] Model covers subjects, roles, tenants, owner/assignee relationships, objects, and actions.
- [ ] Separate business states/workflows and fields/subresources included where they affect permissions.
- [ ] Both **ALLOW + DENY** cases exist for high-risk policies.
- [ ] Horizontal same-role cross-owner cases and vertical low-role-to-privileged-action cases covered.
- [ ] Cross-tenant cases included for buyer, support, and tenant admin where applicable.
- [ ] List/search/totalCount, batch, export, attachments, and GraphQL tested if supported.
- [ ] Fixtures exist, are stable, and can be reset; no real user data used.
- [ ] Sessions/tokens properly isolated per user; roles/tenants derived from server-verified data.
- [ ] Response schema/fields and **side effects** verified, not just status codes.
- [ ] Write/approve/delete tests run only on isolated staging with rollback and limits.
- [ ] Semgrep/CodeQL used to find review paths, not as a substitute for the policy matrix.
- [ ] ZAP/auth scanners have proof they reached target endpoints with valid sessions; failed scans never marked clean.
- [ ] Reports contain no tokens, cookies, or PII; tagged with commit, artifact, environment, and timestamp.
- [ ] Verdicts categorized into Confirmed, Needs verification, False positive, Fixed, and time-bound exceptions.
- [ ] CI/CD measures policy/boundary coverage, scanner health, test skips, and verified defects.

**Takeaway:** A trustworthy authorization test matrix accurately expresses **who, with which role, can perform which action, on which object, in which tenant and state**. Decisions must be enforced on the backend and proven with both **ALLOW and DENY** cases, inspecting both returned data and side effects. **Semgrep/CodeQL** help locate code paths and indicators of missing checks; **ZAP and multi-session API tests** verify live staging behavior; CI/CD ensures owner, tenant, role, field, and workflow boundaries do not regress as code evolves.
