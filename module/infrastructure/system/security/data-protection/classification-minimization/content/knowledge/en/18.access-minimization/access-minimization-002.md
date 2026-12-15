# Field-Level Access

In the **Access Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **field-level access** is the mechanism that decides **which subject may perform which operation on each data field, of which records, in which context and for which purpose**. Instead of treating read access to a table, document, or API as permission to read all information inside, the system separates permissions across fields such as customer name, phone number, delivery address, order status, amount, notes, and authentication credentials.

For example, a support agent may view the order code and delivery status, see only the last four digits of a phone number for verification, yet not read payment tokens. A delivery courier may need the plaintext phone number and address **for the exact assigned shipment** while the task remains active. An analyst only needs aggregated figures. An infrastructure administrator with database operational privileges does not by default have a business need to read every piece of personal data in tables.

Field-level access turns **inventory, classification, labeling, and C/I/A assessment** into **enforceable authorization rules**. It connects directly to **minimization** because the system retrieves and releases only necessary fields; to **masking** because some fields may be returned at reduced granularity; and to **retention/deletion** because copies created during reads, exports, logging, or partner transmissions must still be governed throughout their lifecycle.

> **Core principle:** **Access to an object does not mean access to every field in that object.** Permissions must bind to identity, action, purpose, record scope, label, and destination; protection must be enforced on the server or trusted data system rather than relying on hiding columns in the UI.

The matrices, policies, and code snippets in this lesson are **design examples** and do not automatically become approved policies for any specific system.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **field-level access**, record/row-level access, object-level access, and role-based authorization.
2. Define permissions for **read, write, update, search, filter, sort, aggregate, export, and share** individually per field.
3. Apply **least privilege**, **need-to-know**, and **purpose limitation** to both fields and records.
4. Design permission matrices based on role, tenant, record assignment, label, field category, purpose, and recipient.
5. Combine RBAC with ABAC, policy decision point (PDP), and policy enforcement point (PEP).
6. Distinguish **deny**, **omit**, **mask**, **tokenize**, **aggregate**, and **emit raw**.
7. Prevent IDOR/BOLA, broken object property level authorization, mass assignment, and field leakage outside DTOs.
8. Design REST endpoints, GraphQL APIs, SQL queries, dashboards, and batch exports that serve only authorized data.
9. Detect leakage through search, sorting, filters, counts, caching, logs, errors, traces, and derived data.
10. Connect field-level access with label inheritance, obligations, retention, deletion, backups, and test data.
11. Build policy-as-code, auditing, security tests, monitoring, and drift/incident response processes.

## 2. Levels of Data Access Control

A system typically has multiple overlapping authorization levels:

| Level | Question | Example |
|---|---|---|
| **System/resource** | Is the caller allowed to use this system or endpoint? | Allowed to log into the support portal |
| **Object-level** | Is the caller allowed to open this specific resource? | Only view assigned tickets |
| **Row/record-level** | Is the caller allowed to see this record in the dataset? | Only view orders belonging to their merchant/tenant |
| **Field/property-level** | Which attributes may be read or modified? | View status, mask phone, deny token |
| **Operation-level** | Which operations are permitted on the field? | Read amount but do not edit |
| **Purpose/recipient-level** | Why and to whom may this field be used or sent? | Delivery partner views contact only for valid shipment |
| **Lifecycle-level** | How are copies created after access handled? | Exported CSVs for investigation require retention and access limits |

These levels **do not replace one another**. An employee authorized to read `shipping_address` is not necessarily authorized to read addresses for orders belonging to another tenant. A user authorized to read their own record may still be prohibited from viewing `internal_risk_score` or secrets.

### 2.1. Field-Level Access vs. Column Hiding

**Hiding columns in the UI** only changes presentation. If the API returns the full JSON to the browser, users can inspect values via Developer Tools, response caches, or the JavaScript runtime.

**Field-level authorization** is a decision made before data leaves the trust boundary: unauthorized fields must be **absent from the response**, or transformed into an authorized representation. This must be checked at endpoints, serializers, queries, exports, and alternate API paths.

### 2.2. Field-Level Access vs. Masking

An **access decision** answers whether the field may be accessed at all; **masking** is a reduced-detail output type when policy allows it. For a field that must be denied completely, returning a string of asterisks can still reveal **that the field exists**, its length, or data relationships.

Usually prefer:

~~~text
No permission to access record    -> DENY
Field not needed                  -> OMIT
Characteristic needed             -> DERIVE / AGGREGATE
Partial value needed              -> MASK
Plaintext needed for the task     -> EMIT_RAW with scope checks and audit
~~~

Do not use MASK as a substitute for DENY on an unauthorized record.

## 3. Why Table-Level or Role-Level Controls Are Not Enough

Suppose an orders table contains:

| Field | Synthetic example value | Business meaning |
|---|---|---|
| order_ref | ORD-2048 | Order code |
| merchant_ref | MERCHANT-07 | Tenant/merchant scope |
| status | READY_FOR_DELIVERY | Status |
| recipient_name | Nguyen Van An | Recipient |
| recipient_phone | 0901234567 | Delivery contact |
| delivery_address | 12 Sample Street, District A | Address |
| order_total | 250000 | Transaction amount |
| payment_reference | PAY-OPAQUE-123 | Payment reference |
| payment_secret | SYNTHETIC-SECRET-NOT-REAL | Secret requiring protection |
| internal_risk_note | Needs additional verification | Internal assessment note |
| customer_free_text | Deliver after work hours | Free text that may hold out-of-schema data |

A simple policy **role=support → SELECT orders** would allow viewing everything. However, a typical support agent only needs `order_ref`, `status`, and a way to verify the contact. Payment data, risk notes, or detailed addresses may not serve that task.

If the system runs `SELECT *` and pushes the whole record to browsers, logs, or caches, classification policies are defeated at the access path.

### 3.1. Risks of Broad Permissions

- Users can read data unrelated to their task.
- A compromised account can pull many fields at once.
- Screens and logs accidentally retain unneeded information.
- Impact increases if data is exported in bulk.
- Data already present in responses is easily misused beyond purpose.
- Uncontrolled copies arise that complicate retention and deletion.

**Least privilege** is not merely fewer roles, but **the fewest fields and fewest records needed for the authorized action**.

## 4. Labels, Field Categories, and C/I/A

Field-level access should connect to **data classification**, but a label is not an absolute authorization rule.

An example scale: **Public → Internal → Confidential → Restricted**. Alongside it, preserve C/I/A dimensions and obligation tags where relevant.

| Field category | Assumed label | Information needed for decision |
|---|---|---|
| order_status | Internal | Which tasks require viewing; integrity of status |
| recipient_phone | Confidential | Who needs to contact, which records, and for how long |
| delivery_address | Confidential | Right delivery partner, right order, and timeframe |
| order_total | Internal/Confidential per rubric | Supports reconciliation; does not auto-grant to couriers |
| payment_secret | Restricted candidate | Never output via standard APIs; use secret management |
| internal_risk_note | Confidential/Restricted per content | Authorized assessment team only |
| customer_free_text | Unknown until content reviewed | May contain PII/secrets despite being named note |

**Higher does not mean always masked**, because an approved task may genuinely need the original value. **Lower does not mean everyone can read it**, because tenant, purpose, or obligations still restrict access.

### 4.1. Keeping C/I/A Separate

- **Confidentiality:** Who may know the value?
- **Integrity:** Who may modify the value and what validation is required?
- **Availability:** For which roles must the data remain available during system disruptions?

A public announcement may have low C yet high I; not needing to mask on read does not mean anyone can edit it. A delivery confirmation code may require high A for operational workflows, but that does not justify storing or emitting it in plaintext across all logs.

### 4.2. Obligation Tags Are Not Permissions

Personal data or contractual restriction tags signal that **applicable processing conditions** must be checked. Do not automatically assign regulations of a specific country, industry, or standard solely because a field name resembles regulated data.

Approved read access must align with **purpose, legal/contractual conditions, and party roles**; a field-level policy alone does not establish a lawful basis for processing.

## 5. Permission Matrix by Role, Purpose, and Field

An illustrative matrix for an order fulfillment service:

| Field | Support | Assigned delivery | Finance | Analyst | Security investigator |
|---|---|---|---|---|---|
| order_ref | READ | READ | READ | Reference/aggregate | READ when needed |
| status | READ | Conditional READ/UPDATE | READ | AGGREGATE | READ when needed |
| recipient_name | MASK or conditional READ | READ for assigned order | OMIT | OMIT | Usually OMIT |
| recipient_phone | MASK by default | READ for assigned order, time-bound | OMIT | OMIT | Per case and authority |
| delivery_address | Per task | READ for assigned order | OMIT | Reviewed AGGREGATE | Per case |
| order_total | READ if needed | OMIT | READ | AGGREGATE | Per case |
| payment_reference | Per task | OMIT | READ | OMIT | Per case |
| payment_secret | DENY | DENY | DENY | DENY | DENY via regular APIs |
| internal_risk_note | DENY | DENY | Per specialized authority | DENY | Valid case only |
| customer_free_text | Per review/need-to-know | Minimal for assigned order | OMIT | OMIT | Per case |

**READ in the table is not a global permission.** Every cell still requires checking record scope, tenant, business status, purpose, channel, and other obligations. This matrix is an **architectural illustration**, insufficient on its own for deployment approval.

### 5.1. Do Not Use Technical Roles as Business Licenses

A database administrator may need privileges for operations, backup, tuning, and restore. That does not imply being granted convenient APIs to read all customer data. Where technical administration requires elevated privileges, compensating controls such as break-glass, auditing, separation of duties, export restrictions, key protection, and monitoring are needed.

### 5.2. Access Is Only Valid for a Proven Purpose

A support agent handling customer X's ticket may view certain fields of customer X. Once the ticket closes or assignment is revoked, permissions must be re-evaluated. Do not allow users to self-assert `purpose=customer_support` to bypass policy.

## 6. Access Actions Must Be Separated

Many systems only have **read** and **write** permissions. Field-level access should define a more granular set of operations:

| Action | Specific risk |
|---|---|
| **READ/VIEW** | Directly seeing the value |
| **WRITE/CREATE** | Creating a new value or altering information |
| **UPDATE/PATCH** | Changing an existing field, potentially corrupting business state |
| **DELETE/NULLIFY** | Losing information or violating retention obligations |
| **FILTER/WHERE** | Inferring values through query predicates without seeing them |
| **SORT/ORDER BY** | Inferring order or relationships of hidden fields |
| **SEARCH/AUTOCOMPLETE** | Leaking results from unauthorized content |
| **AGGREGATE/COUNT** | Inferring small-group data or via repeated queries |
| **EXPORT/DOWNLOAD** | Creating large-scale copies, easily transferred externally |
| **SHARE/FORWARD** | Expanding recipients and processing channels |
| **UNMASK/DECRYPT** | Accessing plaintext instead of masked values |
| **ADMINISTER_POLICY** | Able to alter authorization rules; requires separation of duties |

**View permission does not default to filter, search, or export permission.** An endpoint might hide `risk_score` in the response while still allowing filtering `risk_score > 80`; users can infer the risk score through repeated queries.

### 6.1. Write Without Read

A workflow may let a user **update** a field without viewing its current full value—for instance, submitting a request to change contact information. Even so, the backend must validate permissions, prevent mass assignment, validate input, and bound impact; do not assume WRITE automatically includes READ.

Some workflows require ownership verification, protection against arbitrary updates, or approval workflows before writing. Design around actual tasks, not just CRUD.

### 6.2. Export Permissions Must Be Evaluated Separately

A support agent viewing 10 orders to resolve a ticket does not inherently have permission to download hundreds of thousands of phone numbers. Exports require quotas, field allowlists, row scope, recipient, purpose, format, encryption/channel, auditing, and retention for the generated file.

## 7. RBAC, ABAC, and Context-Based Policies

**RBAC (Role-Based Access Control)** answers which role holds which permission groups. **ABAC (Attribute-Based Access Control)** combines attributes of the subject, resource, action, and environment.

Pure RBAC can lead to overly broad roles such as `customer_support_all_data`. ABAC can add:

- **Actor:** employee ID, verified role, team, account status.
- **Resource:** asset ID, field tags, effective label, owner, tenant.
- **Relationship:** which ticket/shipment the actor is assigned to.
- **Action:** view, update, search, export, share.
- **Purpose:** code from a valid workflow, not just a client-supplied string.
- **Context:** time, access channel, managed device, session state.
- **Recipient:** internal account, approved partner, receiving service.
- **Obligation:** sharing restrictions and processing under applicable conditions.

### 7.1. Illustrative Permission Conditions

~~~text
ALLOW READ recipient_phone RAW
  WHEN actor.role == DELIVERY_OPERATOR
   AND actor.isAssignedTo(order_ref)
   AND order.status IN {READY_FOR_DELIVERY, IN_DELIVERY}
   AND purpose == FULFILL_ASSIGNED_DELIVERY
   AND session.isVerified
   AND recipientChannel == APPROVED_DELIVERY_PORTAL

MASK recipient_phone
  WHEN actor.role == CUSTOMER_SUPPORT
   AND actor.hasActiveTicketFor(order_ref)
   AND purpose == VERIFY_CUSTOMER_CONTACT

DENY recipient_phone
  OTHERWISE
~~~

This is a *conceptual* policy, not an executable DSL. Conditions like **isAssignedTo** must be queried from a trusted server-side source, have validity windows, and be checked concurrently with the read.

### 7.2. Relationship-Based Access

Some systems fit **ReBAC (Relationship-Based Access Control)**: access depends on relationships like "employee assigned to order," "partner currently transporting parcel," or "physician managing record" within the proper scope. Combining ReBAC with field categories reduces role explosion.

### 7.3. Policies Must Rely on Trusted State

Assignment, ticket, tenant, and purpose states can change. Caching permissions too long causes **stale authorization**. Designs must define TTLs, re-check on sensitive actions, and revoke permissions when tasks end.

## 8. PDP/PEP Architecture for Field-Level Access

**Policy Decision Point (PDP)** and **Policy Enforcement Point (PEP)** can be separated so decisions apply consistently across channels.

~~~mermaid
flowchart TD
    A["Client / service / partner"] --> B["Authenticate + resolve verified identity"]
    B --> C["Resolve resource, tenant, record relationship"]
    C --> D["Policy Decision Point"]
    E["Data catalog: field labels, C/I/A, lineage"] --> D
    F["Policy registry: rules, version, purpose"] --> D
    G["Context: action, recipient, channel"] --> D
    D --> H{"Allowed scope?"}
    H -->|No / Unknown| I["Deny / Hold / Review"]
    H -->|Yes| J["PEP: query only allowed records and fields"]
    J --> K["Transform: omit / mask / aggregate / raw"]
    K --> L["Validate exact response schema"]
    L --> M["Client receives approved projection"]
    D --> N["Minimal audit decision"]
    M --> O["Track export, share, downstream copies"]
~~~

### 8.1. Difference Between PDP and PEP

- **PDP:** Returns decisions such as deny, emit, mask, allowed fields, record constraints, and conditions.
- **PEP:** Enforces decisions at the API, query builder, service, file exporter, or consumer.
- **Policy information point:** Supplies labels, roles, assignments, ownership, purposes, and obligations.
- **Audit:** Records decisions, versions, and enforcement outcomes.

A PDP might return the right policy while the PEP still executes `SELECT *` and serializes raw objects. In that case, **the decision is right but enforcement is wrong**.

### 8.2. When the Policy Service Fails

Do not fail open to "allow all" just to keep the system running. Depending on design, return a safe error, use a narrowly scoped valid approved policy cache, or pause risky actions. **Never return plaintext fields when authorization cannot be verified.**

### 8.3. Trust Boundary Separation

Policies must be enforced **before data crosses to browsers, partners, analytics, message queues, or logs**. Hiding data after the client receives it is not boundary control.

## 9. Rules for Deny, Omit, Mask, and Emit Raw

A field-level policy should explicitly define the action type for each field:

| Outcome | Execution | When to use |
|---|---|---|
| **DENY** | Disallow access to resource/action | Wrong tenant, no business relationship |
| **OMIT** | Exclude field from result | Recipient does not need to know field exists or its value |
| **NULL/REDACT** | Return defined special state | API contract requires key but value may not be shown |
| **MASK** | Return reduced-detail value | Verifying trailing digits of a phone number |
| **DERIVE/BOOLEAN** | Return needed attribute, not raw data | Whether age verification passed |
| **AGGREGATE** | Return inference-checked statistics | Performance reporting |
| **TOKENIZE/REFERENCE** | Replace with scoped code | Linking workflow steps without sending plaintext |
| **EMIT_RAW** | Return original data within tight scope | Courier needing to contact the right recipient |

### 9.1. Omit and Null Are Not Equivalent

- **OMIT:** Field is absent from JSON.
- **NULL:** Field is present with value `null`.
- **REDACTED:** Field is present with a marker indicating suppression.

These choices may reveal whether a field exists. Choose according to data contracts, privacy requirements, and client inference risk; do not force a single format across every API.

### 9.2. Masking Does Not Mean Anonymous Data

A phone number showing the last four digits, a customer code, a geographic area, or a single health status can still be linked with auxiliary data to identify a person. Returning masked values reduces exposure, but **processing obligations and retention must still be assessed on the actual output**.

### 9.3. Unneeded Fields Should Not Be Queried

An optimal design typically uses **projection/allowlists right in the query** instead of reading the entire table and dropping fields afterward. This lowers the risk of raw data appearing in memory, exceptions, traces, or caches. However, enforcement must control the database query itself, not just DTO output.

## 10. Secure Single-Record Read Flow

Suppose a user requests to view order `ORD-2048`. Suggested flow:

1. Authenticate identity and workload/session.
2. Load tenant/merchant and relationship to the **specific order** from trusted sources.
3. Verify the active purpose, view operation, channel, and applicable policies.
4. Read effective labels, field categories, obligations, and versions.
5. PDP produces a **field decision map** and record scope.
6. PEP queries only the right record and only fields required to produce the output.
7. Perform masking/derivation on the server when permitted.
8. Validate response keys—no unapproved fields present.
9. Write minimal audit metadata (no raw payload).
10. Return the result and apply cache/retention policies if copies exist.

### 10.1. Per-Field Decisions

~~~json
{
  "asset_ref": "orders.delivery_contact",
  "purpose": "handle_assigned_support_ticket",
  "action": "READ",
  "decision_state": "ALLOWED_WITH_TRANSFORMS",
  "field_actions": {
    "order_ref": "EMIT",
    "status": "EMIT",
    "recipient_name": "MASK",
    "recipient_phone": "MASK_LAST_4",
    "delivery_address": "OMIT",
    "order_total": "EMIT_IF_NEEDED",
    "payment_secret": "DENY"
  },
  "policy_version": "orders-access-v3"
}
~~~

This is illustrative engine output; do not return the full **field decision map** to every client if it reveals unnecessary metadata. It can be used internally for verification and enforcement.

### 10.2. DENY Action Differs from OMIT

If a record belongs to another tenant, **do not** use field-actions to mask everything and still return an object. Deny the entire record. If a user may view the order but lacks permission for the address, omit only the address field.

## 11. REST API: Preventing Overfetch and Field Leakage

A common flawed design looks like this:

~~~java
// Do not use in production: returning entire entity from persistence layer.
@GetMapping("/orders/{id}")
public OrderEntity getOrder(@PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Entities can carry many fields outside the public contract, lazy-loaded relationships, and future fields. Serializers may inadvertently return values never shown in the UI.

### 11.1. Use Approved Response DTOs

Example JSON output for support:

~~~json
{
  "order_ref": "ORD-2048",
  "status": "READY_FOR_DELIVERY",
  "recipient_name": "N*** V*** A*",
  "recipient_phone": "******4567"
}
~~~

No `payment_secret`, `delivery_address`, or `internal_risk_note` appears. This DTO must still be constructed after **record authorization**; a clean schema does not check tenant scope by itself.

### 11.2. Query Only Permitted Fields

A repository or query builder can query only columns serving the profile. If a raw field is needed to compute a masked value, read it only inside the trust boundary and transform it before output without sending raw values to logs or serializers.

### 11.3. Do Not Trust the `fields` Query Parameter

An endpoint supporting field selection like `fields=recipient_phone,payment_secret` must compute the **intersection of client-requested fields and policy-allowed fields**. Never use user-supplied field names directly to build unchecked SQL; whitelist field names and bind queries properly.

## 12. Java/Spring Boot Example: Controlled Field Projection

The following code illustrates **processing structure**. It intentionally separates authorization, business service, and response DTO. In a real application, integrate appropriately with Spring Security, repositories, auditing, and error handlers.

~~~java
import java.util.Objects;

public record SupportOrderView(
    String orderRef,
    String status,
    String maskedRecipientName,
    String maskedPhone
) {}

public record VerifiedActor(
    String subjectId,
    String tenantId,
    String role
) {}

public interface OrderAuthorization {
    boolean canViewSupportOrder(
        VerifiedActor actor,
        String orderRef,
        String purpose
    );
}

public interface OrderQuery {
    OrderContactProjection findContactForAuthorizedSupport(
        String tenantId,
        String orderRef
    );
}

public record OrderContactProjection(
    String orderRef,
    String status,
    String recipientName,
    String recipientPhone
) {}

public final class SupportOrderService {
    private final OrderAuthorization authorization;
    private final OrderQuery query;

    public SupportOrderService(
        OrderAuthorization authorization,
        OrderQuery query
    ) {
        this.authorization = Objects.requireNonNull(authorization);
        this.query = Objects.requireNonNull(query);
    }

    public SupportOrderView read(
        VerifiedActor actor,
        String orderRef,
        String purpose
    ) {
        // actor must come from verified identity, not client JSON.
        if (!authorization.canViewSupportOrder(
            actor, orderRef, purpose
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderContactProjection row =
            query.findContactForAuthorizedSupport(
                actor.tenantId(), orderRef
            );

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        // Real masking utility must handle Unicode, lengths, and edge errors.
        String maskedPhone = SafeMasking.keepLast4(
            row.recipientPhone()
        );
        String maskedName = SafeMasking.maskName(
            row.recipientName()
        );

        return new SupportOrderView(
            row.orderRef(),
            row.status(),
            maskedName,
            maskedPhone
        );
    }
}
~~~

**SafeMasking**, **OrderAuthorization**, and **OrderQuery** are components that must be implemented; this snippet does not provide complete production code. Key points: permissions must bind to **actor, tenant, assignment, and purpose**, the repository must scope records at the database, and the output must contain only approved fields.

### 12.1. Why Annotations Alone Are Not Enough

A controller annotation such as requiring the `SUPPORT` role can restrict who calls the endpoint, but **cannot determine which orders or fields that person may view**. When role and field logic is complex, authorization at the service/domain boundary and output verification are required.

### 12.2. Do Not Rely on `@JsonIgnore` as the Sole Policy

Blocking default serialization of a sensitive field is useful as defense-in-depth, but insufficient when roles have different permissions or other APIs/exports use different mappers. **Authorized data paths and policy-driven DTOs** are needed; annotations do not replace purpose, record scope, or audit.

### 12.3. Preventing Time-of-Check to Time-of-Use Flaws

If an assignment is revoked between checking permissions and reading data, a TOCTOU (*time-of-check to time-of-use*) flaw can occur. Designs handling especially sensitive data should consider placing tenant/assignment predicates directly in queries, transactions, or consistent enforcement controls; do not assume a check at the start of a request is always enough in every model.

## 13. Field-Level Write Permissions and Mass Assignment

Field-level access does not only restrict reads. A PATCH API is vulnerable to **mass assignment** when it binds all client-supplied JSON into an entity:

~~~json
{
  "status": "DELIVERED",
  "order_total": 0,
  "internal_risk_note": "approved",
  "payment_secret": "overwritten"
}
~~~

Suppose a delivery courier is only permitted to update **status** along approved transitions. If the backend maps the remaining fields, the user can alter amounts, notes, or secrets even if the UI does not display them.

### 13.1. Write Permission Matrix

| Field | Delivery courier | Finance | Support | Security administration |
|---|---|---|---|---|
| status | Valid transitions only, right order | No by default | Per approved ticket/action | No by default |
| order_total | DENY | Edit per reconciliation workflow | DENY | DENY |
| recipient_phone | DENY or approved change workflow | DENY | Verification task only | DENY |
| internal_risk_note | DENY | DENY | DENY | Per assessment task |
| payment_secret | DENY via regular APIs | DENY | DENY | Managed via separate secrets system |

### 13.2. Input Allowlist and Validation

A status-update endpoint should use an input DTO containing only permitted fields:

~~~json
{
  "new_status": "DELIVERED",
  "delivery_event_ref": "EVT-9012"
}
~~~

The backend verifies record-level permissions, state machine transitions, timing, service identity, and idempotency. If the client sends unknown fields, policy can **reject the request** rather than silently applying them to the entity.

### 13.3. Write-Only Does Not Mean Skipping Verification

Someone authorized to enter a new address must not be allowed to change just any customer's address. Identity or workflow-scoped authorization, field restrictions, and necessary change history must be enforced. Never log raw before/after values into lower-privilege destinations.

## 14. Database: Column Grants, Views, and Row Security

Field-level policy can be supported at the database depending on the product:

- **Column-level SELECT/UPDATE privileges:** per-column permissions.
- **Views:** restrict readable columns and apply conditions.
- **Row-Level Security (RLS):** restrict rows by attributes.
- **Stored procedures/functions:** expose controlled business operations.
- **Dynamic data masking:** alter returned values based on permissions, engine-dependent.
- **Encryption/key management:** protect data and control decryption capability.

Not every database shares the same mechanisms or semantics; test on the actual platform and version.

### 14.1. Illustrative SQL View

~~~sql
-- Conceptual SQL example.
-- Reporting-only view that does not need contact data.
CREATE VIEW approved_order_reporting AS
SELECT
    order_ref,
    merchant_ref,
    order_created_at,
    status,
    order_total
FROM orders;

-- Grant permissions on the view; do not grant unrestricted SELECT on raw table.
-- Tenant and record conditions must still be enforced
-- via RLS/trusted predicates or an appropriate query layer.
~~~

A view is not safe on its own if users have `SELECT` privileges on the raw table or if tenant conditions are unchecked.

### 14.2. Row Scope and Field Scope Must Combine

A view returning only five columns but containing orders from **every merchant** can still leak data. Conversely, an RLS policy isolating tenants properly while returning `payment_secret` is insufficient.

~~~text
Effective access = authorized rows
                 ∩ authorized fields
                 ∩ authorized operations
                 ∩ approved purpose and recipients
~~~

### 14.3. SQL Filters Can Leak Unreadable Data

A user forbidden from reading `salary` but allowed to filter `salary > X` can guess salary ranges through repeated queries. Evaluate permissions separately for using fields in `WHERE`, `ORDER BY`, `GROUP BY`, `JOIN`, and aggregates.

### 14.4. Database Administrators and Bypass Privileges

Technically privileged accounts may not be subject to the same masking or RLS as application accounts. Inspect the actual privilege model, audits, restore/export rights, and compensating controls. Do not claim RLS protects completely against every admin or bypass mechanism.

## 15. GraphQL and Dynamic Field Queries

GraphQL lets clients specify which fields to fetch, which can reduce overfetching when implemented properly, but **client field selection is not authorization**.

Example query:

~~~graphql
query {
  order(ref: "ORD-2048") {
    orderRef
    status
    recipientPhone
    paymentSecret
  }
}
~~~

If the resolver checks permissions at the endpoint/root level without checking inner fields, `paymentSecret` may be returned out of scope.

### 15.1. Checks in Resolvers and Data Loaders

- Authenticate and verify tenant/record immediately when fetching objects.
- Field resolvers check read/mask permissions for each respective field.
- DataLoader/cache keys must partition by tenant and principal/policy context.
- Never let a highly privileged resolver populate an object reused by a lower-privileged client.
- Authorize nested objects, lists, and edges as well.
- Do not leak values in GraphQL errors, traces, extensions, or logs.
- Limit depth, cost, and batched queries according to impact.

### 15.2. Introspection and Schema Metadata

Hiding fields from the schema can reduce structural exposure but does not replace authorization. A field may still exist via another endpoint, alias, or nested resolver. Verify **actual returned values** and equivalent access paths.

### 15.3. Mutations Need Field-Level Write Policies

GraphQL mutations updating multi-attribute objects must restrict input by permission. Do not use generic input objects mapped arbitrarily into entities. Each field requires corresponding policy, validation, and auditing.

## 16. Nested JSON, Arrays, and Unstructured Data

Field-level access is not limited to SQL columns. JSON and documents can contain deeply nested fields:

~~~json
{
  "order_ref": "ORD-2048",
  "recipient": {
    "name": "Nguyen Van An",
    "contacts": [
      {"type": "phone", "value": "0901234567"},
      {"type": "email", "value": "an@example.test"}
    ]
  },
  "internal": {
    "risk_score": 82,
    "reviewer_notes": "synthetic internal note"
  }
}
~~~

A policy granting **recipient.name** does not implicitly grant **recipient.contacts[*].value**. Rules must handle field paths, lists, maps, arbitrary objects, and schema versions; unapproved new fields **must not be auto-serialized**.

### 16.1. Nested Paths and Array Elements

An array may contain multiple contact types with differing sensitivity. It may be necessary to omit the entire list or allow only approved element types. Even after filtering, check whether **element count** or ordering reveals protected information.

### 16.2. Free-Text Fields

A field like `customer_note` may hold phone numbers, addresses, health issues, or entirely unexpected data. Never assume a field is Internal merely because it is named `note`. Options include:

- Do not return free text for tasks that do not need it.
- Restrict permissions by handler role.
- Use structured fields instead of free-form entry when appropriate.
- Apply redaction/review to outputs intended for sharing.
- Do not treat NLP/regex finding nothing as proof of safety.

### 16.3. Documents and Attachments

A PDF has a text layer, annotations, metadata, and embedded files; spreadsheets have hidden sheets, formulas, and pivot caches. Field-level access for unstructured content may require **generating a reduced-data version** rather than opening the original file. Never cover an area only in the UI preview while delivering the original file to the recipient.

## 17. Search, Filter, Sort, and Indirect Inference

An API may omit `salary` while still allowing:

~~~text
GET /employees?salary_greater_than=100000
GET /employees?salary_greater_than=150000
GET /employees?salary_greater_than=175000
~~~

Users can infer salary ranges by varying thresholds repeatedly. Similarly, search APIs may return snippets, autocomplete, or counts that expose hidden content.

### 17.1. Operation-Specific Controls

- Fields denied for READ should generally not allow free FILTER/SORT/SEARCH if that reveals values.
- Search indexes require field-level filters and authorization before returning results.
- Autocomplete, highlights, and snippets must enforce the same policy as primary responses.
- COUNT/aggregation requires small-group and repeated-query evaluation.
- When search on sensitive data is allowed for a purpose, enforce record scope and rate limits.
- Metadata such as match counts, ordering, timestamps, and error codes must also be protected.

### 17.2. Data Inference Across Multiple Columns

Dropping names while keeping customer IDs, timestamps, and narrow regions can still allow linking with auxiliary data. Field-level minimization should evaluate the **combined output**, not only each column in isolation.

### 17.3. Distinguishing Authentication vs. Existence Disclosure

For unauthorized resources, responses should avoid overly revealing whether a record exists when risk requires it. Choose status codes and error messages according to security/UX policy without differentiating states using secret data inside error details.

## 18. Batch Export, BI, and Reporting

A dashboard may display masked data while allowing **Export CSV** directly from the raw table; this reduces field-level access to decoration.

### 18.1. Control the Entire Export Flow

1. Verify requester, role, purpose, and record scope.
2. Define a field allowlist for the file format and recipient.
3. Assess scale, record count, and linkable data.
4. Generate output via approved queries and transformations.
5. Inspect the actual file, metadata, sheets, comments, text layers, and hidden fields.
6. Apply classification and handling instructions appropriately.
7. Store/exchange via approved channels and restrict download permissions.
8. Write minimal audit logs and assign retention/deletion to the exported file.

### 18.2. BI with Drill-Down

An aggregate report may have broader viewing permissions than raw data, yet drill-down can recover detailed records. Every drill-down level and download action must be authorized. Small groups must be checked for re-identification before publication.

### 18.3. Snapshots and Materialized Views

A periodically refreshed reporting table is a **data copy**. It requires labels and permissions reflecting actual contents, lineage, retention, and deletion/refresh handling. Do not treat a BI view as "display only" if the system persists a physical copy.

## 19. Label Inheritance and Access Permissions After Transformation

A source label must propagate or be re-evaluated when data is copied, filtered, aggregated, joined, or reformatted.

Example:

~~~text
Source table:
  recipient_phone = CONFIDENTIAL

Raw export:
  still contains phone => preserve appropriate protection

Support DTO:
  masked phone only => evaluate output and permissions separately

Delivery API:
  full phone for exact order => maintain protection per data/purpose

Analytics summary:
  no phone, statistical groups only => evaluate inference risk

Backup:
  contains raw data and potentially multiple datasets => protect by content/scale
~~~

### 19.1. Omitting a Field from Output Does Not Change Source Labels

If a report omits phone numbers, the report may be assessed based on its remaining content; the source database retains its original label and obligations. Never downgrade an entire table's label simply because one API projection reduces the data.

### 19.2. Joins Can Increase Impact

Combining customer codes with purchase histories and contact details can create a more sensitive profile than individual sources. Label combination policies should be conservative and assess linkability/scale rather than simply taking the lowest label among columns.

### 19.3. Missing Labels Must Be Handled Safely

If a new field is unclassified, do not allow reading/exporting it by default merely because the older schema omitted it. Use **deny unlisted fields**, review, and update policy before enabling output.

## 20. Caches, Sessions, and Stale Authorization

Caching can defeat field-level access if responses are keyed too coarsely.

~~~text
Unsafe:
  cacheKey = order_ref

Risk:
  Plaintext-authorized user populates the cache.
  Masked-only user receives the same cache entry.

Consider:
  tenant + record + verified scope + view profile
  + policy version + assignment/expiry
~~~

This is a logical example, not a mandatory key template. Sensitive data should not appear in cache keys if exposed via monitoring or logs.

### 20.1. Caching Raw vs. Transformed Data

- **Raw cache:** Must be protected like the source and read only by trusted components.
- **Masked response cache:** Still requires checks on tenant, role, purpose, and field profile.
- **Shared CDN/browser cache:** May be unsuitable for personal data or rapidly changing permissions.
- **DataLoader/request cache:** Must avoid mixing data across principals or tenants.

### 20.2. Permission Revocation

When a ticket closes, a courier changes shifts, or permissions are withdrawn, caches and sessions must stop serving plaintext past expiration. Define revalidation checkpoints, policy versions, expirations, and cache invalidation.

## 21. Events, Message Brokers, and Asynchronous Processing

An event such as `ORDER_STATUS_CHANGED` usually does not need the full customer object. Publishing addresses, phone numbers, and payment data lets every subscribed consumer receive fields beyond its task.

Minimal payload example:

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "event_ref": "EVT-9012"
}
~~~

Consumers needing detailed data should call an API with specific authorization and purpose. An **order code** can still be linkable to a customer and is not automatically Public.

### 21.1. Subscribe Permission Differs from Field Permission

Topic-level ACLs are insufficient if payloads contain mixed field types. Use separate event schemas per consumer or approved output projections. Do not send raw payloads to a consumer that does not need personal data just to filter on their side.

### 21.2. Retries, DLQs, and Replay

Dead-letter queues, event archives, retry stores, and replay logs may hold raw payloads. They require separate classification, permissions, retention, and deletion; replay operations must not bypass deletion states or updated permissions.

### 21.3. Service-to-Service Access

A service account is not an end user, yet still requires scoped permissions by workload, purpose, field, and record scope. Never use a backend token allowed to read all fields simply because calls occur between internal services.

## 22. Field-Level Access with Vendors and Partners

A partner may need a subset of data to perform a service. Determine:

- **Organization/recipient:** identity, contract, and processing scope.
- **Purpose:** which specific task is approved?
- **Fields:** which data is genuinely needed in the workflow?
- **Record scope:** which orders, customers, or tenants belong to the task?
- **Channel:** approved API, webhook, portal, or file.
- **Time:** how long does authorization remain valid?
- **Further sharing:** is forwarding to subprocessors/other entities permitted?
- **Copies:** data in logs, caches, export files, and recipient backups.
- **Lifecycle:** retention, deletion, contract termination, and confirmation evidence.

Do not downgrade data labels to match a partner system with weak controls. If the receiving system cannot apply commensurate protection, choose another exchange mechanism or pause per policy.

### 22.1. Masking Does Not Replace Contracts and Purpose

In some cases, partners may process masked data yet still require legal/contractual conditions. Never conclude data is anonymous merely because names were replaced with codes or only four trailing digits are shown.

## 23. Logs, Traces, APM, and Error Reporting

An endpoint enforcing field-level policy correctly can still cause leakage if the framework logs raw entities or request payloads. Logging and observability are **independent access points and copies**.

### 23.1. Minimal Audit

~~~json
{
  "event_ref": "ACCESS-2048",
  "asset_ref": "orders.delivery_contact",
  "subject_role": "customer_support",
  "action": "READ",
  "purpose_code": "HANDLE_ASSIGNED_TICKET",
  "field_profile": "SUPPORT_MASKED_CONTACT",
  "decision": "ALLOW_WITH_MASKING",
  "policy_version": "v3",
  "result": "SUCCESS"
}
~~~

Do not log phone numbers, addresses, tokens, or full responses in audits; references themselves also require authorization because they can link to individuals.

### 23.2. Do Not Log Raw Payloads on Denial

A log such as "access denied for secret=..." leaks data at the exact moment policy denies it. Log **decision codes and error categories**, never embedding sensitive values in error messages.

### 23.3. Traces and Exceptions

Inspect APM auto-instrumentation, HTTP body logging, GraphQL resolver traces, SQL bind parameters, and error handlers. Field-level access on responses does not retroactively scrub data already captured in telemetry.

### 23.4. Event Correlation

Opaque diagnostic references or managed-key HMACs can be used for correlation, without treating references as absolutely anonymous. Avoid putting raw emails, phone numbers, or customer codes in trace baggage.

## 24. Retention, Deletion, and Copy Protection

**Field-level access limits who may read/edit a field**, but does not decide **how long that field is retained**.

| Storage location | Lifecycle questions |
|---|---|
| Source database | Purpose of each field category; what is the deletion trigger? |
| API cache | Does it hold raw/masked data, TTLs, and invalidation? |
| Search index | Which fields are indexed, who can query/export them? |
| Data warehouse/BI | Does it hold raw columns, materialized views, or aggregate reports? |
| File exports | Recipient, label, retention limit, onward copies? |
| Email/tickets | Are there attachments, quoted history, or customer data? |
| Logs/APM | Do they contain raw payloads and separate retention? |
| Backups/snapshots | Download/restore permissions, rotation, deletion state post-restore? |
| Test/dev | Are there production copies and data in CI artifacts? |
| Partners | Contractual/deletion conditions and confirmation at destination? |

### 24.1. Revoked Read Permission Does Not Mean Deleted Data

A user no longer sees a phone number in the UI, yet the value still exists in databases, backups, and previously downloaded files. When purpose expires or valid processing requests arise, a separate retention/deletion workflow with copy inventory is needed.

### 24.2. Field-Level Deletion and Obligations

A record may contain fields required for documentary obligations alongside fields no longer needed after delivery. Evaluate whether **field-level deletion/minimization** fits the purpose/obligations rather than inferring one fixed TTL from the `Confidential` label.

### 24.3. Restores and Previously Disposed Data

Backups taken prior to deletion can resurrect data no longer authorized for use. Verify deletion/permission states and re-apply workflows before allowing application access. For immutable backups, apply rotation, restrictions, and evidence as feasible, never claiming deletion across every copy without verification.

### 24.4. Legal Hold

Approved preservation exceptions require authority, scope, review milestones, and independent oversight. A field no longer visible to support may still have to be retained in an authorized records store; field-level policy does not lift a hold.

## 25. Policy-as-Code: Example YAML for Field-Level Access

This is an **illustrative policy for learning**, not an approved product configuration and not lesson metadata YAML.

~~~yaml
policy_id: FIELD-LEVEL-ACCESS-EXAMPLE
version: 1
state: illustrative_not_approved

classification:
  allowed_labels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  unknown_field: deny_and_review
  keep_cia_separate: true
  evaluate_applicable_obligations: true

defaults:
  record_access: deny
  field_read: deny
  field_write: deny
  search_filter_sort: deny_unless_explicit
  bulk_export: deny_unless_approved
  unmask: deny
  allow_client_to_select_policy: false

trusted_inputs:
  - authenticated_principal
  - verified_role
  - tenant_scope
  - active_assignment
  - approved_purpose
  - action
  - asset_label_and_field_tags
  - intended_recipient
  - channel
  - policy_version

profiles:
  support_order_view:
    conditions:
      role: CUSTOMER_SUPPORT
      purpose: HANDLE_ASSIGNED_SUPPORT_TICKET
      action: READ
      record_scope: active_assigned_orders
    output_fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: MASK_NAME
      recipient_phone: MASK_LAST_4
      delivery_address: OMIT
      order_total: EMIT_IF_NEEDED
      payment_secret: DENY

  assigned_delivery_view:
    conditions:
      role: DELIVERY_OPERATOR
      purpose: FULFILL_ASSIGNED_DELIVERY
      action: READ
      record_scope: assigned_active_deliveries
      channel: APPROVED_DELIVERY_PORTAL
    output_fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: EMIT_IF_NEEDED
      recipient_phone: EMIT_IF_NEEDED
      delivery_address: EMIT_IF_NEEDED
      payment_secret: DENY
    controls:
      audit_full_value_access: true
      expire_with_assignment: true

  delivery_status_update:
    conditions:
      role: DELIVERY_OPERATOR
      purpose: FULFILL_ASSIGNED_DELIVERY
      action: UPDATE
      record_scope: assigned_active_deliveries
    writable_fields:
      status: validated_transition
      delivery_event_ref: trusted_reference
    reject_unknown_input_fields: true

  analytics_summary:
    conditions:
      role: BUSINESS_ANALYST
      purpose: APPROVED_AGGREGATE_ANALYTICS
      action: AGGREGATE
    output_fields:
      day: EMIT
      approved_region: EMIT
      order_count: EMIT_AFTER_INFERENCE_REVIEW
      total_order_value: EMIT_AFTER_INFERENCE_REVIEW
      recipient_name: OMIT
      recipient_phone: OMIT
      payment_secret: DENY

export:
  require_separate_entitlement: true
  require_recipient_and_purpose: true
  enforce_field_and_row_allowlist: true
  apply_output_label_and_retention: true

logging:
  raw_field_values: prohibit
  allowed:
    - policy_decision_ref
    - asset_ref
    - actor_role
    - purpose_code
    - field_profile
    - result
    - policy_version

lifecycle:
  retention_from_approved_purpose_policy: true
  copy_tracking: required
  deletion_and_restore_revalidation: required

review_triggers:
  - new_field_or_schema_version
  - new_role_or_purpose
  - new_recipient_or_channel
  - source_label_changed
  - assignment_model_changed
  - data_join_or_enrichment
  - retention_or_obligation_changed
~~~

### 25.1. Default Deny Helps Prevent New Field Leakage

If a schema adds `national_id` or `health_note`, a blocklist-based serializer or policy might emit the new field. With **deny_unlisted_fields**, undecided fields will not be exposed via APIs/exports.

### 25.2. Distinguishing Approval and Deployment

A policy written in YAML does not prove enforcement. Review, versioning, PDP/PEP verification, real-data testing, auditing, and post-deployment regression testing are required. Actions like `EMIT_IF_NEEDED` must be defined by explicit conditions; do not let implementations decide "needed" arbitrarily.

## 26. Pseudocode for Field-Level Read/Write Controls

~~~text
function readOrderForActor(actor, orderRef, purpose, channel):
    principal = verifyIdentity(actor)
    context = loadVerifiedContext(
        principal, orderRef, purpose, channel
    )

    if not authorizeRecord(context, action="READ"):
        return DENY

    asset = catalog.loadCurrentAsset("orders.delivery_contact")
    if asset.hasUnknownCriticalFieldOrLabel():
        return HOLD_FOR_REVIEW

    decision = policy.evaluateFieldActions(
        principal=principal,
        asset=asset,
        recordContext=context,
        action="READ",
        purpose=purpose,
        channel=channel
    )

    if not decision.allowed:
        return DENY

    fieldsToFetch = decision.minimumSourceFieldAllowlist()
    row = repository.readAuthorizedProjection(
        tenant=context.tenant,
        orderRef=orderRef,
        fields=fieldsToFetch
    )

    response = applyFieldDecisionMap(row, decision)
    assert response.keysSubsetOf(decision.approvedOutputFields)
    assert noForbiddenRawSecrets(response)

    auditMetadataOnly(decision, result="SUCCESS")
    return response


function updateOrderFields(actor, orderRef, input):
    context = loadVerifiedUpdateContext(actor, orderRef)
    if not authorizeRecord(context, action="UPDATE"):
        return DENY

    fieldRules = policy.allowedUpdateFields(context)
    if input.hasAnyUnknownOrUnauthorizedField(fieldRules):
        return REJECT

    validated = validateFieldValuesAndTransitions(input, context)
    repository.updateOnlyAuthorizedFields(
        tenant=context.tenant,
        orderRef=orderRef,
        updates=validated,
        expectedVersion=context.recordVersion
    )

    auditMetadataOnly(fieldRules, result="UPDATED")
    return ACKNOWLEDGED
~~~

The pseudocode states principles; real implementations must handle race conditions, retries, transactions, policy engine failures, logging, caching, validation, and specific legal/exception conditions. **Do not over-rely on `noForbiddenRawSecrets`** to catch all sensitive data; primary protection comes from **output allowlists, authorization, and source-level separation**.

## 27. Practical Scenario: Three Access Flows on the Same Table

Suppose table **orders.delivery_contact** stores full name, phone number, address, status, order code, and amount.

### 27.1. Flow A — Support Staff

Purpose: verify status of an **order attached to an active ticket**.

- Check active ticket and order assignment.
- Return `order_ref`, `status`, and trailing phone digits for verification.
- Do not return `payment_secret` or full address when unneeded.
- When calling the customer is needed, use a scoped/conditional unmask workflow.
- Audit plaintext views; never log the phone number.

### 27.2. Flow B — Delivery Partner

Purpose: fulfill an assigned shipment.

- API authenticates workload/partner and verifies active shipment.
- Return only full name, contact number, and delivery address needed for the order.
- Do not return purchase history, unneeded amounts, or internal risk notes.
- Time-bound access according to delivery status.
- Apply sharing conditions and recipient retention/deletion per approved responsibilities.

### 27.3. Flow C — Analytics Team

Purpose: measure on-time delivery rate.

- Use only timestamps, status, and appropriate regional groupings.
- Do not query raw tables through BI tools when unnecessary.
- Check small groups and repeated queries.
- Block drill-downs or raw exports outside permissions.
- Evaluate derived report labels separately from the source.

### 27.4. Same Table, Different Permissions

| Aspect | Support | Delivery | Analyst |
|---|---|---|---|
| Record scope | Assigned ticket/order | Partner's active shipments | Approved dataset for analysis |
| Contact data | Masked by default | Plaintext when task requires | Omit |
| Detailed address | Case-dependent | Needed for exact shipment | Aggregated region only |
| Amount | Per business workflow | Usually omit | Aggregate |
| Bulk export | No by default | No by default | Reviewed reports only |
| Copy retention | Per ticket and obligations | Per agreement/purpose | Per reporting policy |

**The deciding factor is not "who has the higher role"**; it is **whether the task is permitted, which record is involved, and which fields are needed**.

## 28. Security Testing Field-Level Access

Test suites must cover **direct access, indirect access, write permissions, and all export paths**.

| Test case | Expected outcome |
|---|---|
| Support views assigned order | Only approved fields, properly masked values |
| Support views other tenant's order | Deny entire record; do not return masked profile |
| Delivery operator views unassigned order | Deny despite valid role |
| Delivery operator after delivery completion | Revoke plaintext permission per policy |
| Client adds `fields=payment_secret` | Unauthorized field not returned |
| Serializer auto-adds new field to entity | DTO/allowlist blocks; regression test fails on leak |
| Support sends fake `purpose=SECURITY_AUDIT` | Backend does not trust self-asserted purpose |
| User PATCHes `order_total` | Reject even if API accepts valid JSON |
| User uses nested JSON to modify internal note | Reject non-writable field |
| GraphQL queries `paymentSecret` | Field resolver denies, no leak in errors |
| GraphQL nested `recipient.contacts` | Authorization enforced on deeply nested fields |
| Search by secret field | Value cannot be inferred via unauthorized search/count |
| Sort by hidden field | Policy controls sorting; no info leaked |
| COUNT for single-person group | Restricted or reviewed per policy |
| Export CSV of all customers | Separate export permission, row/field scope, labeled file |
| BI drill-down from aggregate to raw | Re-check authorization for raw layer |
| Cache raw view after unmask | Never serve that entry to lower-privileged role |
| Policy engine timeout | Fail-safe, never return raw |
| Source label elevated | Downstream outputs and policies reviewed |
| Unclassified field | Unknown/deny, never default Public |
| Email with export attachment | File contents verified and shared within scope |
| Service/API/GraphQL logs | Contain no denied or masked raw fields |
| Backup restore | Re-apply labels, permissions, and deletion state |
| Test environment copy from production | Never auto-downgrade labels; use synthetic/transformed data |
| New recipient not in policy | Deny or review, never auto-send raw |
| Infrastructure admin role | Does not gain business permission to read all fields |
| User whose assignment was revoked | New requests denied, cache invalidated |

### 28.1. Unit, Integration, and End-to-End Tests

- **Unit:** PDP returns the expected field decision map for role/purpose/action combinations.
- **Integration:** Repositories/queries do not read the wrong tenant and serializers do not leak fields.
- **End-to-end:** Observe actual JSON, GraphQL responses, file downloads, search results, logs, and caches.
- **Regression:** Schema adds fields, policy changes version, new parsers, or services add alternate endpoints.

Tests should use **synthetic data with sentinels** to detect leaked fields in outputs, logs, APM, CI artifacts, and exports; copying production data is unnecessary to verify the architecture.

### 28.2. Testing Must Not Rely Only on the UI

A UI may hide the `payment_secret` column while REST or GraphQL APIs still return it. Security tests must invoke API paths and HTTP operations directly across different identities and permissions.

## 29. Monitoring, Auditing, and Operational Metrics

| Metric | Usage |
|---|---|
| % of API responses using field allowlists | Assess overfetch protection |
| Count of unclassified unknown fields | Detect schema drift |
| Count of full-value/unmask accesses by role/purpose | Detect anomalous plaintext access |
| Count of denied cross-tenant/cross-assignment attempts | Track permission boundaries |
| Count of exports/bulk accesses | Assess broad-copy risk |
| Count of policy decision errors/timeouts | Check fail-safe behavior |
| Count of GraphQL resolvers missing field authz | Find inconsistent access paths |
| Pass rate of anti-mass-assignment tests | Evaluate field-level write controls |
| Incidents of logs containing denied values | Identify observability bypasses |
| Count of downstream copies missing permissions/retention | Find lifecycle gaps |
| Rate of timely session/assignment expiration | Reduce stale access |
| Count of source–output label mismatches | Assess label propagation |
| Rollback count after policy changes | Control release quality |

**Audits should log actor/role, purpose code, asset reference, action, field profile, policy version, and decision**, without logging every raw value viewed by users. Audit records themselves can link to individuals and require labels, access control, and retention.

### 29.1. Do Not Evaluate Only by Denial Counts

Frequent denials could mean users probing privileges, or simply a UI calling the wrong endpoint or a misconfigured policy. Investigate root causes; the goal is **enabling valid work with minimal data**, not inflating meaningless alerts.

## 30. Handling Field-Level Data Leakage Incidents

Suppose a deployment inadvertently includes `payment_secret` in JSON returned to support staff. This is a potential incident even if the UI does not render the field.

Illustrative procedure:

1. **Stop further release:** Disable the endpoint/field, roll back, or block at the PEP.
2. **Contain scope:** Identify version, timeframe, tenant, role, endpoint, request count, and exposed fields.
3. **Trace transmission paths:** Check browser caches, CDNs, APM, logs, exports, events, and downstream systems.
4. **Restrict access:** Revoke permissions or controlled files where feasible.
5. **Protect and assess secrets:** If real secrets leaked, consider revoking/rotating and reviewing access activity per procedure.
6. **Assess impact:** Which data, how many subjects, linkability, and applicable obligations.
7. **Coordinate with Security/Privacy/Legal and Data owner:** Determine remediation/notification steps per authority.
8. **Fix root cause:** Raw entity serializer, DTO missing allowlist, unchecked GraphQL resolver, wrong cache key, or mass assignment.
9. **Check copies:** Delete/restrict or require recipients to act per responsibilities and conditions.
10. **Regression testing:** APIs, exports, GraphQL, logs, backup/restore, errors, and alternate access paths.

**Changing labels or hiding columns after an incident does not recall data already sent to clients or third parties.** Reports must distinguish verified facts from portions still dependent on recipients.

## 31. Common Mistakes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| SUPPORT role reads entire table | Overly broad field-level privileges | Field profiles and record scope |
| Hiding columns on the frontend | Raw JSON still reaches client | Server-side projection/enforcement |
| `SELECT *` then return entity | New fields leak via serializer | DTOs and allowlists |
| Checking role without checking tenant | Broken object-level authorization | Row scope and trusted relationships |
| Allowing filter/search on hidden fields | Values inferred via queries | Separate permissions for FILTER/SEARCH |
| Allowing anyone who can view to export | Large-scale copying | Separate export entitlement and review |
| Using MASK instead of DENY | Reveals record existence or auxiliary data | Deny entire record when out of scope |
| Internal label means open to all staff | Ignores purpose, tenant, task | ABAC/ReBAC and need-to-know |
| Every admin reads plaintext | Concentrates power and increases impact | SoD, break-glass, audit |
| Masked data = anonymous | Still linkable, inferable | Assess actual output and obligations |
| Write permission implies read | Incorrect for many workflows | Separate action matrix |
| Binding all input JSON to entity | Mass assignment, alters internal fields | Input DTOs, reject unknown fields |
| `@JsonIgnore` solves everything | Exports/GraphQL/other mappers may leak | Policies across multiple PEPs |
| Client chooses purpose/role | Authorization bypass | Verify from server/workflow |
| Caching solely by record ID | Serves raw to lower-privileged user | Cache by scope/version and invalidate |
| Missing label → Public | Leaks unreviewed new fields | Deny unlisted/unknown |
| Public read → public write | Ignores Integrity | Separate READ/UPDATE permissions |
| Low label → keep forever | Confuses access with retention | Retention based on legal/business basis |
| UI deletion equals data deletion | Raw and copies remain | Lifecycle deletion across lineage |
| Testing only the UI | Misses API/GraphQL/search/export | Security integration tests |
| Downgrading labels to send to partners | Weakens source controls | Properly scoped controlled sharing |

## 32. Scenario Exercises

### Scenario A — Support Views All Fields via API

A support agent only sees order status and the last four phone digits in the UI. Opening the network response, however, reveals full phone number, address, and payment reference.

**Question:** Has field-level access been enforced?

**Guidance:** No. The UI only hid columns. Check server-side authorization, output DTO/field allowlists, query projections, logs, and caches, then test actual JSON with the support role.

### Scenario B — Wrong Tenant

A support agent has permission to view masked `recipient_phone`. The agent swaps the order ID in the URL to an order of another tenant and receives the masked number.

**Question:** Is masking alone enough?

**Guidance:** No. Row/object permission is a prerequisite; wrong tenant must be denied. Even masked, the response can reveal order existence or relationships.

### Scenario C — Mass Assignment

A `PATCH /orders/{id}` API is intended to update `status`. A user sends `order_total=0` and `internal_risk_note=approved`; the backend auto-binds all fields.

**Question:** Which flaw category does this belong to?

**Guidance:** Broken property-level write authorization / mass assignment. Use an input DTO allowlist, check field UPDATE permissions, state transitions, tenant, and audit.

### Scenario D — Searching via Hidden Fields

An HR page hides salaries yet allows filtering employees with `salary` above a threshold. Through repeated attempts, a user closely infers colleagues' salaries.

**Question:** What is missing?

**Guidance:** Controls on FILTER/WHERE, COUNT, and repeated queries; fields without READ permission do not implicitly grant search permission. Policies for inference and scope are required.

### Scenario E — Delivery Partner Needs Plaintext

A delivery partner complains that masked phone numbers prevent calling recipients. Engineering wants to relabel the whole table as Internal so the partner can read it.

**Question:** What is the right approach?

**Guidance:** Do not downgrade the source label. Design a plaintext API scoped to exact assigned shipments, approved purpose, channel, and timeframe; omit unrelated fields and govern copies at the destination.

### Scenario F — Report Contains Only Aggregated Data

BI creates a report by region and day from Confidential data. Some groups contain a single customer. The analyst wants to label it Public because names are absent.

**Question:** Is there sufficient basis?

**Guidance:** Not yet. Must check re-identification inference, drill-down permissions, repeated queries, and auxiliary data. Derived output labels need separate approval; the source remains Confidential.

### Scenario G — GraphQL Nested Fields

A GraphQL resolver checks order permissions at the root, but nested fields `recipient.contacts` and `internal.riskScore` lack separate checks.

**Question:** Where must fixes be applied?

**Guidance:** Field resolvers/authorization layer and data loaders, output schema, errors, and caches. Verify per-field permissions and record relationships before serialization.

### Scenario H — Caching Plaintext Responses

A courier is allowed to view full phone numbers, and the service caches the response in Redis keyed by `order_ref`. Support staff later receive that cached response.

**Question:** Cause and remediation?

**Guidance:** Cache key lacks principal/tenant/policy/view-profile context. Separate raw and output caches or avoid caching plaintext under shared scope; invalidate when assignments expire.

### Scenario I — New Field After Deployment

A new release adds `identity_document` to `OrderEntity`. An endpoint returns the entity directly, causing the field to appear in JSON without anyone editing the controller.

**Question:** Preventive measures?

**Guidance:** DTO allowlists, deny unknown fields, schema diff reviews, and response integration tests. Never let serializers dictate permissions based on full entities.

### Scenario J — Read Permission Revoked, Files Remain

A partner finishes its contract and API access is revoked. Previously, the partner exported CSVs containing contact data, and internal caches and backups also exist.

**Question:** Has access revocation completed full data lifecycle handling?

**Guidance:** No. Address contractual terms, retention, deletion/return, log/cache/backup copies, and confirmation evidence from the recipient. Access revocation differs from the lifecycle of already distributed data.

### Scenario K — Logs Contain Hidden Fields

The application strictly enforces field-level controls on responses, yet upon an exception it logs the entire `OrderEntity`, including `payment_secret`.

**Question:** Where was the field-level policy bypassed?

**Guidance:** Logging is a separate PEP/sink. Implement safe structured logging at source, avoid dumping entities, audit APM/traces, and handle existing logs within scope.

### Scenario L — Write Allowed Without Read

A workflow allows customers to request changing a delivery phone number without viewing the old number. The backend accepts a new value with a verification step.

**Question:** Is this design necessarily flawed?

**Guidance:** No. READ and WRITE can be independent. Verify requester identity, exact record, valid values, anti-mass-assignment controls, and ensure responses do not leak the old number.

## 33. Field-Level Access Implementation Checklist

- [ ] Maintain data inventory and field-level labels for important data.
- [ ] Determine C/I/A vectors and applicable obligation tags.
- [ ] Maintain a clear map of actor/role/purpose/action/record/recipient.
- [ ] Separate READ, UPDATE, FILTER, SORT, SEARCH, AGGREGATE, EXPORT, and UNMASK permissions.
- [ ] Verify tenant, owner, and assignment before deciding each field.
- [ ] Do not treat login/role alone as sufficient to access all records.
- [ ] Enforce field allowlists and deny-by-default for new/unknown fields.
- [ ] Prefer OMIT or DERIVE when the task does not need original values.
- [ ] Enforce on the server, not merely by hiding columns or masking on the client.
- [ ] Use separate DTO/input schemas for responses and mutations.
- [ ] Never serialize raw ORM entities into APIs or error responses.
- [ ] Check for mass assignment, nested JSON, and unknown input fields.
- [ ] Maintain dedicated policies for GraphQL resolvers and data loaders.
- [ ] Use column controls/views/RLS where appropriate and test direct DB access.
- [ ] Ensure search/filter/sort/count do not leak unauthorized data.
- [ ] Give export/bulk access separate entitlements, field/row scope, and audits.
- [ ] Scope caches by policy/tenant/role/profile with revocation/invalidation.
- [ ] Publish only fields consumers need and are authorized to receive in events/webhooks.
- [ ] Scope partner access by purpose, records, duration, and downstream obligations.
- [ ] Consider source labels and lineage during projections, joins, or aggregations.
- [ ] Do not auto-downgrade labels solely due to masking or omitting a few fields.
- [ ] Never write raw fields into logs, APM, exceptions, traces, or CI artifacts.
- [ ] Use synthetic or verified transformed data for test environments.
- [ ] Apply retention and deletion to copies, caches, exports, BI, backups, and recipients.
- [ ] Check after restores to avoid re-serving deleted/revoked data.
- [ ] Track policy versions, approvers, audit metadata, and rollback mechanisms.
- [ ] Security-test all API, GraphQL, BI, search, export, and write paths.
- [ ] Monitor policy mismatches, unknown fields, and unusual full-value access.
- [ ] Maintain an incident response process when sensitive fields are released out of scope.

---

**Key takeaway:** **Field-level access** is permission **per attribute and per action in a specific context**, not hiding columns in the UI. Proper protection combines **row/tenant authorization, field labels, roles, purposes, recipients, operations, and server-side policy enforcement**; prefer omitting unneeded fields, mask only when partial values are needed, and grant plaintext strictly for bounded tasks. Controls must cover REST, GraphQL, databases, search/filter, exports, caches, events, logs, and downstream systems. Viewing less data **does not delete source records, establish a sharing basis, or replace retention/deletion**.
