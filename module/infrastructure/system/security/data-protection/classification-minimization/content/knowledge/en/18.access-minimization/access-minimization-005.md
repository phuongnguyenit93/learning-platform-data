# Least Privilege: Minimizing Data Access Privileges by Purpose and Task

## Learning Objectives

After this lesson, learners can:

1. Explain **least privilege** in the context of **access minimization**, distinguishing it from authentication, data classification, data masking, and collection/storage minimization.
2. Design permissions based on **subject, asset, operation, purpose, record scope, fields, conditions, and duration**, rather than granting broad role-based privileges alone.
3. Compare **RBAC, ABAC, ReBAC**, tenant-based permissions, ownership/assignment, and purpose-based policies; choose an effective combination for systems handling sensitive data.
4. Enforce boundaries across **APIs, services, databases, data catalogs, events, BI/exports, CI/CD, logs, backups, and partner systems** to prevent bypass leaks.
5. Apply **field projection, record-level authorization, JIT access, temporary elevation, break-glass, separation of duties, and access reviews** in the right context.
6. Design workflows for provisioning, modifying/revoking permissions, auditing, and responding when granted privileges exceed need.
7. Write policies, Java/Spring Boot examples, SQL/pseudocode, and tests proving users or workloads **cannot read/modify/export out-of-scope data**.

> **Principle:** A subject should be granted **only the necessary privileges, on the necessary data, to perform an authorized task, for the necessary duration**. Being logged in, running on an internal network, or storing a field in the same table **does not prove that a person or service is authorized to access it**.

This lesson belongs to the **Access Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on data classification and minimization policies from inventory and sensitivity labeling to processing purpose and sharing scope; practicing masking, collection restriction, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. In that context, least privilege is the control layer governing **who may use which portions of data**, complementing decisions on **whether to collect or retain the data**.

## 1. What Is Least Privilege?

**Least privilege** is the security principle requiring every subject—users, staff, administrators, applications, services, pipelines, or partners—to receive **the minimum access capabilities necessary for an authorized task**.

In data governance, least privilege does not stop at "only admins may view sensitive data." A delivery partner may need **addresses for assigned orders**, yet does not need every customer's address, payment details, support notes, or purchase history. A report only needs **order counts per region**, not permission to read plaintext addresses.

### 1.1. What Dimensions Comprise Privilege Minimization?

| Dimension | Question | Example boundary |
|---|---|---|
| **Subject** | Who or which workload? | Authenticated delivery partner |
| **Object/asset** | Which data or resource? | Assigned order, not the whole `orders` table |
| **Action** | What may be done? | `READ_DELIVERY_DESTINATION`, not `EXPORT_ALL` |
| **Field** | Which attributes may be seen? | Needed address and contact channel, not `payment_reference` |
| **Record scope** | Which records? | `order_id` within an active assignment |
| **Purpose** | For what purpose? | `PHYSICAL_DELIVERY` |
| **Context** | Under what state/conditions? | Order in transit, task not yet completed |
| **Time** | Until when? | Access ends when assignment closes |
| **Environment** | Where? | Authorized production workload; not staging by default |
| **Volume/export** | How much and via what channel? | View individual needed orders, no bulk downloads |

A role-restricted permission without **record scope** can still be too broad. A permission limited to the right person's records that returns **all fields** can still expose unneeded data.

### 1.2. How Least Privilege Differs from Related Concepts

| Concept | Objective | Relationship to least privilege |
|---|---|---|
| **Authentication** | Identify/verify the subject | Establishes who is accessing; does not decide what they may view |
| **Authorization** | Decide if an action is permitted | Where least-privilege rules are enforced |
| **Data classification** | Identify data type/sensitivity level | Indicates protection level to consider; does not grant access |
| **Data labeling** | Record metadata on assets/fields | Supplies attributes to the policy engine |
| **Collection minimization** | Avoid collecting unneeded data | Reduces total data requiring authorization |
| **Storage minimization** | Do not keep longer than needed | Reduces the window during which data can be accessed |
| **Masking/redaction** | Limit displayed values | A measure executing an access decision |
| **Segregation of duties** | Separate privileges that create risk when combined | Prevents a subject from granting and using privileges on themselves |
| **Need-to-know** | Access only data needed for the task | A vital expression of least privilege |
| **Zero trust** | Never trust solely by network/location | Supports continuous verification; does not replace policy definitions |

**Successful login** does not mean **permission to export data**. **Data encryption** does not prove a keyholder is authorized to use the data for any purpose.

## 2. Why Does Access Minimization Require Independent Protection?

Even when a system collects only required fields, different groups within the same organization often have **different purposes and scopes of work**.

Suppose Order Service stores:

~~~text
order_id
product_group
order_status
customer_email
recipient_phone
shipping_address
payment_reference
support_note
completed_at
~~~

If support staff hold **SELECT * FROM orders**, they can view addresses, payment references, and notes unrelated to their tickets; a report with similar privileges could also export granular data.

**Access minimization** addresses the remainder: who needs which privileges **once data legitimately exists**.

### 2.1. Consequences of Overly Broad Privileges

- Unassigned personnel can view customer contact info or locations.
- A compromised account can access more records than its intended scope.
- APIs let users alter IDs to view others' objects (**BOLA/IDOR**).
- Service accounts can export entire tables merely for a few reporting fields.
- BI/notebooks can store plaintext in multi-user environments.
- Logs, caches, and backups become accessible via accounts that do not need source-data rights.
- Partners retain long-term access after tasks conclude.
- An admin account holding read, policy-edit, and audit-delete permissions makes abuse hard to detect.

Not every case above immediately results in a real incident. However, bounding privileges reduces **potential impact** when mistakes, bugs, or credential leaks occur.

### 2.2. Distinguishing Technical Privileges from Business Need

Being able to connect to a database does not mean needing read rights to entire tables. Being able to run a build job does not mean CI runners need production credentials. Holding a system administrator account does not mean always being allowed to read every customer's private content.

Permissions must be **decomposed by task**; admin privileges, when needed, require dedicated mechanisms with appropriate scope, conditions, and auditing.

## 3. Modeling Access Privileges

A general decision model:

~~~text
decision = authorize(
    subject,
    object,
    action,
    purpose,
    recordScope,
    fieldSet,
    context,
    time
)
~~~

Outputs should distinguish:

- **DENY:** disallow the action.
- **ALLOW:** allow operation within verified scope.
- **ALLOW_WITH_PROJECTION:** return only permitted fields.
- **ALLOW_MASKED/DERIVED:** return only reduced-detail or masked values per policy.
- **REQUIRE_APPROVAL/JIT:** not immediately allowed; requires workflow and additional conditions.
- **ERROR/INDETERMINATE:** missing trusted facts; handle via safe fail-closed rules.

**ALLOW** should never imply returning the entire entity. Decisions must specify exactly which data and operations are permitted.

### 3.1. Subject

Can be:

- End users accessing their own profiles.
- Support agents handling assigned tickets.
- Finance staff processing a transaction.
- Delivery partners fulfilling an order.
- Reporting workloads reading aggregates only.
- Retention jobs authorized only to delete eligible fields.
- Administrators handling incidents within approved scope.
- AI/automation tools receiving an approved context set.

A **service account** is also a subject requiring governance. Avoid shared accounts that obscure workload identity whenever more specific identification and authorization options exist.

### 3.2. Object and Action

Objects can be rows, fields, files, documents, tickets, events, reports, or snapshots. Actions can include **READ, CREATE, UPDATE, DELETE, SHARE, EXPORT, DERIVE, RESTORE, GRANT_ACCESS**.

**READ_ONE** differs from **READ_BULK**. **VIEW_MASKED** differs from **EXPORT_RAW**. **CREATE** does not entail **UPDATE_OWNER** or **DELETE_AUDIT**.

### 3.3. Context

Conditions may include:

- Is the order currently in delivery state?
- Is the actor assigned to the ticket or order?
- Is the account suspended or revoked?
- Is the processing purpose approved?
- Is the recipient under contract and within defined scope?
- Is the workload running in the right environment?
- Is a temporary grant still valid?
- Does a bulk export request have additional approval?

Context must come from **trusted server-side sources**, never solely from fields self-asserted by the client.

## 4. RBAC, ABAC, and ReBAC Models

No single authorization model solves every case automatically.

### 4.1. RBAC — Role-Based Access Control

**RBAC** grants permissions based on roles.

Example:

| Role | Proposed permissions |
|---|---|
| CUSTOMER | View certain order data belonging to their own account |
| DELIVERY_PARTNER | Read delivery details for exact assigned orders |
| SUPPORT_AGENT | View data for assigned tickets |
| FINANCE_OPERATOR | Reconcile payment references per task |
| REPORTING_WORKLOAD | Read aggregated views/datasets |
| SECURITY_AUDITOR | Read permitted metadata/audits; not all customer data by default |

**Advantages:** easy to understand, well suited to stable tasks.

**Limitations:** a role like **SUPPORT_AGENT** does not specify **which tickets**, which fields, or until when the agent may view them.

### 4.2. ABAC — Attribute-Based Access Control

**ABAC** incorporates attributes of the subject, data, operation, and environment into decisions.

Example:

~~~text
ALLOW READ shipping_address
IF subject.role == DELIVERY_PARTNER
AND subject.partner_id == order.assigned_partner_id
AND order.status IN [DISPATCHED, IN_DELIVERY]
AND purpose == PHYSICAL_DELIVERY
AND temporary_access.is_valid
~~~

These conditions are illustrative. Real designs must define order states clearly, specify how assignments are verified, and bound recipients.

**Advantages:** flexible across context, fields, and time.

**Limitations:** many rules become hard to audit without a catalog, policy versioning, tests, and owners.

### 4.3. ReBAC — Relationship-Based Access Control

**ReBAC** relies on relationships: a user **owns**, **is assigned to**, **belongs to an organization**, or **participates in** a resource.

Example:

~~~text
support_agent -> assigned_to -> ticket_42
delivery_partner -> assigned_to -> shipment_123
customer -> owns -> order_567
~~~

An **owns** relationship also requires verification. Never trust a client-supplied `owner_id` in the request when deciding access.

### 4.4. Combining Models

A strong policy may combine:

**RBAC (role) + ReBAC (relationship) + ABAC (state/time/label) + purpose-based restriction**.

For instance, a delivery partner needs:

- An appropriate role.
- Assignment to the order.
- Order still in a task phase needing the address.
- Permission for the `READ_DELIVERY_DESTINATION` action.
- Receiving only required fields.
- No bulk exports or reading out-of-task history.

There is no need to pick a single acronym as the sole solution. Quality lies in **correctness, verifiability, and enforcement**.

## 5. Deny by Default and Bounding Access by Design

### 5.1. Default Deny When Justification Is Lacking

A new field lacking a label or purpose rule must not automatically become PUBLIC or exportable.

Baseline rules:

~~~text
If actor identity cannot be verified -> DENY
If asset or field policy is missing -> DENY/REVIEW
If purpose is unapproved -> DENY
If record does not belong to actor's allowed scope -> DENY
If operation exceeds permission -> DENY
If temporary grant has expired -> DENY
If required authorization context is unavailable -> DENY_OR_SAFE_DEGRADED_MODE
~~~

In critical services, design error handling to avoid unnecessary downtime, yet never **fail open** on sensitive data solely to bypass policy service failures.

### 5.2. Privileges Do Not Inherit Unconditionally

- Viewing an order summary does not imply viewing payment details.
- Viewing one ticket does not imply exporting all tickets.
- Updating delivery status does not imply editing addresses after lock time.
- Reading label metadata does not imply reading underlying source data.
- Holding backup restore rights does not imply exporting customer profiles for analytics.
- Managing CI does not grant use of production secrets.

Permissions should be expressed as **specific operations**, avoiding a single **ADMIN** role at every layer.

### 5.3. Read Permission Differs from Export Permission

A screen displaying 10 records does not mean the user needs permission to:

- Download CSVs of millions of records.
- Call paginated APIs without bounds.
- Bulk-download file attachments.
- Trigger background exports and send public links.
- Share data with third parties.
- Copy data into test environments.

**Bulk exports** carry distinct impact and require query, scope, volume, channel, and approval controls.

## 6. Least-Privilege Matrix for an Order System

Suppose the application holds:

~~~text
orders(
  order_id,
  customer_id,
  product_group,
  order_status,
  customer_email,
  recipient_phone,
  shipping_address,
  payment_reference,
  support_note,
  created_at,
  completed_at
)
~~~

Roles and tasks must be separated.

| Subject | Purpose | Permitted records | Needed fields/representation | Not granted by default |
|---|---|---|---|---|
| **Customer** | View own orders | Orders tied to verified account | Summary, delivery location per approved UX | Other customers' orders |
| **Delivery Partner** | Fulfill assigned delivery | Orders currently under assignment | Destination, contact channel when needed | Payments, `support_note`, customer history |
| **Support Agent** | Handle ticket | Assigned tickets/orders | Status and case-relevant data | Whole DB or unrelated info |
| **Finance Operator** | Reconcile payments | Transactions in scope | Payment reference, amount/status if needed | Home address, free-form notes |
| **Analytics Workload** | Regional/periodic reports | Approved views/aggregates | Region, period, count | Raw contact/location |
| **SRE/Operator** | Infrastructure operations | Needed technical metadata | Health, error codes, authorized traces | Raw PII in logs, plaintext secrets |
| **Retention Worker** | Lifecycle processing | Assets eligible per policy | Restrict/delete operations | Arbitrary reading/exporting |
| **External Vendor** | Approved contractual task | Exact assigned subset | Contract or field allowlist | Cloning entire dataset |

### 6.1. What Must the Data Owner Approve?

- Field inventory and sensitivity levels.
- Processing purpose and necessity per recipient.
- Record scope, conditions, and access duration.
- Output masking/omission/transformation rules.
- Export flows and post-receipt retention.
- Emergency privilege rules and verification.

Rows in the table serve as **design guidance for learning examples**, not claims that those privileges are permitted by regulation in any specific organization.

### 6.2. One Field, Multiple Representations

For `customer_email`, options include:

- **OMIT:** Reports do not need it.
- **MASK:** Staff need to confirm a partial contact channel.
- **RAW:** Approved email-sending service acting for the right purpose.
- **REFERENCE:** A system needing only a linking ID to the notification service.

**Less data** is generally better than **granting view access and hiding in the UI**. Projection decisions must be applied on the server before returning responses or emitting events.

## 7. Field-Level and Record-Level Access Must Work Together

### 7.1. Field-Level Access

Field-level restrictions limit columns/attributes of data.

For example, a reporting service needs **product_group, order_day, count**, not source emails or addresses. If the entire entity is serialized, field labels have no effect without enforcement.

### 7.2. Record-Level Access

Record-level restrictions limit which records a subject may access.

A delivery partner permitted to read `shipping_address` still must not fetch:

~~~text
GET /orders/another-partners-order/shipping-address
~~~

Swapping `order_id` in the URL or body to view someone else's data is a form of **Broken Object Level Authorization (BOLA)/IDOR**.

### 7.3. Four Combinations to Control

| | In-scope record | Out-of-scope record |
|---|---|---|
| **Permitted field** | Allowed conditionally per purpose and status | **DENY** |
| **Forbidden field** | **DENY/OMIT/MASK** per policy | **DENY** |

Checking only role and fields without checking ownership/assignment allows a user to access **the right field for the wrong person**.

### 7.4. Do Not Trust Client-Asserted Record Scope

Request:

~~~json
{
  "order_id": "DEMO_ORDER_123",
  "purpose": "PHYSICAL_DELIVERY",
  "partner_id": "PARTNER_A"
}
~~~

Client-submitted values are only **inputs**. The backend must look up the assignment of **DEMO_ORDER_123**, authenticate partner identity, and verify task status from trusted sources.

## 8. Purpose-Based Access and Data Necessity

A subject may have technical access to read a field yet **not need the field for the current request's purpose**.

### 8.1. Purpose–Field Matrix

| Field | PHYSICAL_DELIVERY | ORDER_NOTIFICATION | OPERATIONS_REPORT | INCIDENT_DIAGNOSTICS |
|---|---|---|---|---|
| shipping_address | Per assigned order | Not needed | Derived zone only if needed | Do not log raw |
| recipient_phone | Conditional | Per chosen channel if needed | Not needed | Do not log raw |
| customer_email | Not needed by default | Per task | No raw needed | Do not log raw |
| payment_reference | Not needed | Usually not needed | Only in approved reports | Do not log raw |
| product_group | May be needed per task | May need order description | Aggregatable | Minimal metadata usable |
| support_note | Not needed by default | Not needed | Not needed | Do not log raw |

**Necessity** may be `REQUIRED`, `CONDITIONAL`, `DERIVED_ONLY`, or `NOT_NECESSARY` per purpose. Sensitivity labels alone do not make a field necessary.

### 8.2. Purpose Is Not a "Password" for Privileges

Never accept a client sending:

~~~json
{
  "purpose": "AUDIT",
  "export_all_customers": true
}
~~~

and grant access merely because the purpose string sounds legitimate. Purpose must tie to **verifiable workflows, applications, tasks, and approvals**.

### 8.3. Restricting Reuse After a Task Ends

An employee previously assigned to handle an order must not continue accessing all customer information once the assignment ends, unless another defined task or valid basis exists.

**Legitimate data retention** does not mean **maintaining every previously granted access privilege**.

## 9. Connecting Data Labels with Least Privilege

Data labeling tells the policy engine what category a field belongs to and how it must be protected.

### 9.1. Reference Metadata

~~~yaml
asset_id: commerce.orders.shipping_address
asset_type: FIELD
data_category: PERSONAL_LOCATION
classification: CONFIDENTIAL
data_owner: order_data_owner
label_review_state: NEEDS_REVIEW
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    allowed_actions: [READ_ASSIGNED_ORDER]
    allowed_subject_types: [FULFILLMENT_SERVICE, ASSIGNED_DELIVERY_PARTNER]
    record_scope: ASSIGNED_ACTIVE_ORDER
    allowed_representation: RAW_ONLY_WHEN_NEEDED
  - purpose_id: OPERATIONS_REPORT
    necessity: DERIVED_ONLY
    allowed_subject_types: [APPROVED_REPORTING_WORKLOAD]
    allowed_representation: APPROVED_DELIVERY_ZONE_AGGREGATE
    raw_field_export_allowed: false
  - purpose_id: INCIDENT_DIAGNOSTICS
    necessity: NOT_NECESSARY
    raw_field_export_allowed: false
access_policy_id: ORDER_ADDRESS_ACCESS_V1
retention_policy_id: ORDER_ADDRESS_RETENTION_V1
review_triggers:
  - NEW_CONSUMER
  - NEW_PURPOSE
  - ROLE_CHANGE
  - SCHEMA_CHANGE
  - CLASSIFICATION_CHANGE
  - CONTRACT_END
~~~

This is an **illustrative schema**, not an auto-enforced policy definition. **NEEDS_REVIEW** means permissions must not be inferred yet. IDs must link to approved rules and decisions in real systems.

### 9.2. Why Not Use Classification Alone?

Two fields can both be `CONFIDENTIAL`:

- **shipping_address** is needed for delivering orders.
- **payment_reference** is needed for payment reconciliation.

If policies only state "which role may view CONFIDENTIAL," two systems could receive each other's data outside purpose. Evaluate **category, purpose, operation, field, record scope, and recipient**.

### 9.3. Labels of Derived Data

A BI dataset containing **order counts by region/week** may be assessed differently from raw addresses. Yet if a region has only one order or the dataset retains `order_id`, results can still identify individuals.

**Never downgrade labels and open permissions** solely because hashing, masking, or aggregation occurred without evaluating context.

## 10. Multi-Layered Enforcement Architecture

Least privilege does not live in a single UI button.

~~~mermaid
flowchart LR
    U["User/Workload"] --> ID["Identity + Authentication"]
    ID --> API["API Gateway / BFF"]
    API --> PEP["Policy Enforcement Point"]
    PEP --> PDP["Policy Decision: actor, purpose, resource, context"]
    PDP --> CAT["Data Catalog + Approved Labels"]
    PDP --> ASS["Ownership / Assignment Registry"]
    PDP --> PUR["Purpose + Access Policy"]
    PEP --> S["Domain Service"]
    S --> DB[("Scoped Database / View")]
    S --> EV["Minimal Event Contracts"]
    S --> LG[("Filtered Logs / Traces")]
    DB --> AGG["Controlled Aggregation"]
    AGG --> BI[("Approved Reporting Dataset")]
    DB --> BK[("Protected Backup")]
    S --> VEN["Assigned External Recipient"]
~~~

### 10.1. Policy Enforcement Point and Policy Decision Point

- **PEP:** point blocking/restricting an action, e.g., middleware, method authorization, database view, or export worker.
- **PDP:** component evaluating decisions against policies and trusted facts.
- **PIP/attribute sources:** sources of attributes such as identity, assignment, policy, owner, order status.
- **Catalog:** describes categories, classifications, purposes, and approved rules.

Logical separation makes policies auditable, yet organizations are **not required** to deploy a separate central product or service. A small application can enforce this properly with clear code and tests.

### 10.2. Do Not Treat the Internal Network as Sufficient

Even when services run in the same cluster or VPC, authenticate workloads and restrict permissions. A compromised pod or account should not be able to read every secret and data table.

### 10.3. Defense When One Layer Is Bypassed

An API may enforce per-order permissions while the reporting DB role can only `SELECT` from aggregated views. If a developer accidentally adds a field to a DTO, **contract tests or database privileges** help detect or mitigate the risk.

Never assume a single layer suffices, especially for sensitive data or bulk exports.

## 11. Implementation Examples in APIs and Spring Boot

### 11.1. Do Not Serialize Entities Directly

Anti-pattern:

~~~java
// Illustrates what to avoid when an endpoint's task is only "view summary".
@GetMapping("/orders/{id}")
public OrderEntity getOrder(@PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Potential design flaws:

- Does not show **authorization** by order ownership/assignment.
- Returning entities directly can leak unneeded fields when schemas evolve.
- Does not distinguish views for customers, support, partners, or reporting.
- Checking only the `CUSTOMER` role can still expose BOLA with someone else's ID.

### 11.2. Purpose-Specific DTOs

~~~java
record OrderSummaryResponse(
    String orderId,
    String status,
    String productGroup
) {}

record AssignedDeliveryResponse(
    String orderId,
    String destination,
    String contactChannel
) {}
~~~

DTOs limit which fields can be returned, yet **do not solve record-level authorization on their own**. Combine with policy checks.

### 11.3. Service Authorized by Assignment

~~~java
// Illustrative Java/Spring-style pseudocode.
// Omits repository implementation, transactions, and exception handling.
public AssignedDeliveryResponse readAssignedDelivery(
        AuthenticatedActor actor,
        String orderId) {

    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    boolean authorized =
        actor.isDeliveryWorkload()
        && assignmentService.isAssignedAndActive(actor.subjectId(), orderId)
        && order.isInDeliveryPhase()
        && purposePolicy.permits(
            actor, "PHYSICAL_DELIVERY",
            "READ_DELIVERY_DESTINATION", order);

    if (!authorized) {
        throw new AccessDeniedException("Not authorized");
    }

    return new AssignedDeliveryResponse(
        order.id(),
        order.deliveryDestinationForAssignedParty(),
        order.necessaryContactChannel()
    );
}
~~~

This is **pseudocode**; do not copy verbatim as production code. Real implementations must handle queries, multi-tenant scope, races between check and use, non-leaking logging, and changing order states.

### 11.4. Consider Avoiding Loading Unneeded Data

In the snippet above, the repository reads the full `Order` object before building the DTO. In sensitive systems, design queries returning **only permitted fields and scoped records**.

Example:

~~~text
lookupAssignedDelivery(
    authenticatedPartnerId,
    requestedOrderId,
    currentActiveAssignment,
    approvedFieldProjection
)
~~~

Restricting data right in the query reduces plaintext spreading into memory, debug logs, or unnecessary mappers.

### 11.5. Method Security and Business Permissions

Spring Security can verify roles/permissions at endpoints or methods. However, an annotation like **`hasRole('SUPPORT')`** is insufficient when you must know **which tickets are assigned** or which fields are viewable.

Combine method guards with business checks in services/queries and test across alternate access paths.

### 11.6. Error Responses Must Also Restrict Data

Do not return:

~~~json
{
  "error": "Access denied",
  "requested_order": {
    "id": "DEMO_ORDER",
    "customer_email": "test@example.invalid",
    "shipping_address": "DEMO_ADDRESS"
  }
}
~~~

Error messages should never include plaintext the caller is **not authorized to view**. Returning 403/404 must also be designed consistently so out-of-scope resource existence is not disclosed when that poses a risk.

## 12. Enforcement at the Database

### 12.1. Column Privileges and Views

Schema example:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    product_group VARCHAR(80) NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    customer_email VARCHAR(254),
    shipping_address TEXT,
    payment_reference VARCHAR(128)
);
~~~

Reporting workloads only need aggregates:

~~~sql
CREATE VIEW order_reporting_summary AS
SELECT product_group, order_status, COUNT(*) AS order_count
FROM orders
GROUP BY product_group, order_status;
~~~

Permission intent (exact syntax varies by DB):

~~~sql
-- Illustrative SQL pseudocode: roles, schemas, and privileges
-- must be configured per the actual database management system.
REVOKE ALL ON orders FROM reporting_role;
GRANT SELECT ON order_reporting_summary TO reporting_role;
~~~

An aggregate view **is not sufficiently secure on its own** if `reporting_role` still holds read access on the source table via another role, can alter the view definition, or owner privileges permit bypasses.

### 12.2. Row-Level Security (RLS)

RLS can bind rows by tenant or assignment where supported by the database. However:

- Check whether owner/admin roles can **bypass** the policy.
- Tenant/actor attributes must come from trusted identities.
- Avoid session variables that clients can freely set to pick another tenant.
- With connection pools, context attributes must be **reset and properly transaction-scoped** to prevent cross-request leakage.
- Check SELECT, UPDATE, DELETE, INSERT, views, and functions.
- Test across multiple tenants, roles, service accounts, and direct SQL paths.

Do not claim **enabling RLS** solves field-level protection or processing purpose; views/projections and business policies are usually still required.

### 12.3. Read-Only Differs from Less Data

Granting **SELECT** on an entire table prevents edits yet still permits extracting sensitive data. Least privilege encompasses **breadth and quantity of data**, not only read vs. write.

### 12.4. Queries Preventing BOLA at the Data Layer

A query can fetch a record with **order_id + owner/tenant/assignment** in a single operation rather than reading everything and checking late.

However, if assignments can change concurrently, consider transactions, isolation, and access decision consistency.

## 13. Event-Driven Architecture and Access Minimization

### 13.1. Do Not Broadcast Full Entities to Every Consumer

Anti-pattern:

~~~json
{
  "event_type": "OrderCreated",
  "order": {
    "order_id": "DEMO_ORDER",
    "customer_email": "test@example.invalid",
    "shipping_address": "DEMO_ADDRESS",
    "payment_reference": "DEMO_PAYMENT",
    "support_note": "DEMO_NOTE"
  }
}
~~~

If the inventory consumer only needs to know a new order exists, the payload is far too broad.

Task-scoped version:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_reference": "DEMO_ORDER",
  "state": "CREATED"
}
~~~

### 13.2. Event Consumers Also Need Authorization

Even minimal events can be sensitive when containing linkable identifiers. Ensure:

- Topic/subscription permissions per workload.
- Distinct consumer identities, no shared credentials.
- Publish only fields approved for the event's purpose.
- Restrict replays and historical read permissions.
- Govern DLQs, retries, and event archives as data copies.
- Check schema evolution so new fields do not appear automatically.

**Encryption in transit** does not solve consumers receiving data beyond their needs.

### 13.3. Stopping Fan-Out Leakage

A message broadcast to ten consumers spreads data across ten processing surfaces, potentially creating separate logs and backups. Therefore **payload data minimization** and **subscription least privilege** must work together.

## 14. Least Privilege for Service Accounts and Workloads

Both human privileges and system privileges require governance.

### 14.1. Minimum Scope by Workload

| Workload | Needed read/write access | Privileges to avoid for stated task |
|---|---|---|
| **Notification Service** | Read contact channel needed for approved notifications | Full payment history and addresses |
| **Fulfillment Service** | Read/edit delivery data of active orders | Exporting all user histories |
| **Reporting Job** | Read aggregated views/datasets | Direct `SELECT` on raw customer tables |
| **Retention Worker** | Evaluate and act on policy-eligible data | Arbitrary reading/exporting of all data |
| **CI Build Runner** | Read source and dependencies for builds | Unrelated production secrets |
| **Deployment Runner** | Deploy artifacts to specified environments | Organization-wide admin rights |
| **Backup Agent** | Read data for backups per policy | Exporting for analytics reuse |
| **Monitor** | Technical metrics and health | Raw PII, tokens, passwords |

### 14.2. Avoid Overly Broad Static Credentials When Better Options Exist

Use workload identities, short-lived tokens, or dynamic credential mechanisms if infrastructure supports them. Regardless of approach:

- Authenticate issuers and recipients.
- Bound scopes and lifetimes.
- Manage secrets via dedicated secret stores where appropriate.
- Never commit credentials into source code.
- Never print tokens in CI logs, traces, or error responses.
- Maintain rotate/revoke procedures and test revocation.
- Segregate production/test environments to prevent cross-issuance.

**Short-lived tokens** shrink the abuse window yet do not fix overly broad permission scopes.

### 14.3. OAuth Scope Is Not Full Authorization

An access token with scope **`orders.read`** may allow calling an order-reading API, yet the backend must still verify **which orders and which fields** are permitted. Never use a coarse scope to skip tenant, assignment, and purpose checks.

### 14.4. CI/CD and Untrusted Code

A job executing code from pull requests or untrusted sources should not receive production secret/release permissions like production release jobs. Isolate runners, credential scopes, artifacts, repository permissions, and deployment paths according to risk.

A secret leaked via CI cannot be considered safe merely because the pipeline later stopped. Assess **revoke/rotate**, logs, and copies per procedure.

## 15. Time-Bound Privileges: JIT, JEA, and Temporary Elevation

### 15.1. Just-in-Time (JIT) Access

**JIT access** grants permissions for the duration needed for a task instead of maintaining standing access.

For example, an SRE needs read access to production metadata for a bounded window to diagnose an outage. Permissions can be granted after review, auto-expire, and be audited.

### 15.2. Just Enough Administration (JEA)

The idea of JEA is providing **only the exact administrative operations needed**, rather than full superuser privileges.

Examples:

- Allow running a tool to check backup status.
- Do not grant permission to download backups containing customer data.
- Allow retrying a failed deletion job.
- Do not allow altering retention policies without authority.

### 15.3. Temporary Elevation Must Have Criteria

| Attribute | Purpose |
|---|---|
| requester | Who is requesting? |
| approver | Who holds authority to approve? |
| purpose/ticket | Specific task |
| scope | Resources, fields, tenant, operations |
| start/end | Effective and expiration timestamps |
| conditions | Environment or additional controls |
| logging/evidence | Proof of issuance and usage |
| revocation | How to revoke before expiry |
| post-review | Verify used privileges stayed within scope |

**JIT does not mean anyone can self-grant admin for an hour.** Decisions must rely on identity, purpose, and proper approval workflows.

## 16. Break-Glass and Emergency Access

Sometimes severe incidents prevent standard workflows from responding fast enough. **Break-glass** is a controlled exception mechanism for emergency recovery or response, not a permanent admin role.

### 16.1. Principles

1. Define incident types permitted to trigger it.
2. Separate emergency credentials/grant paths from regular flows.
3. Bound resources, operations, and duration wherever possible.
4. Record reason and usage evidence.
5. Alert and review post-incident.
6. Revoke privileges/rotate credentials when needed.
7. Never allow break-glass to access data merely due to missing routine approval.

### 16.2. Emergency Access Still Needs Data Minimization

When restoring a service, admins may only need health, replication status, and configuration info; they do not by default need to download full customer records.

**Emergency access** does not eliminate purpose, accountability, or data protection obligations.

## 17. Separation of Duties and Preventing Dangerous Privilege Combinations

Someone able to:

- Create access requests themselves.
- Approve their own requests.
- Export data themselves.
- Delete audit logs themselves.

creates high risk due to the lack of independent control.

### 17.1. Role Separation Examples

| Action | Suggested role | Independent control |
|---|---|---|
| Propose dataset sharing | Business Requester | Data Owner review |
| Approve purpose and fields | Data Owner + domain roles when needed | Decision history |
| Provision role/grant | IAM/Platform Operator | Does not self-justify data rights |
| Execute export | Approved Export Service | Allowlist, scope, audit |
| Review access logs | Appropriate Security/Audit | Read-only/restricted permissions |
| Modify retention policy | Data Governance Owner | Versioning, approval, and tests |
| Run purge | Lifecycle Workload | Cannot lift holds or alter policies |

Do not over-engineer multi-step bureaucracy for every minor task; separate duties commensurate with **impact and abuse potential**.

### 17.2. Policy-Editing Privileges Are as Dangerous as Data Read Privileges

An actor without direct `SELECT` access who can edit policies to grant themselves access can still obtain data indirectly. Protect **IAM administration, catalogs, policies, and approval workflows** as well.

## 18. Data Access in BI, Analytics, and Exports

BI frequently creates **broad dataset-level privileges**, especially when analysts want to write free-form SQL.

### 18.1. Read Aggregates Instead of Plaintext

Suppose only order counts by group and week are needed:

~~~sql
SELECT
    product_group,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS order_count
FROM approved_reporting_source
GROUP BY product_group, DATE_TRUNC('week', completed_at);
~~~

`DATE_TRUNC` syntax and privileges depend on the database. Reporting workloads should be granted access to **approved datasets/views**, not default reads on tables holding raw emails and addresses.

### 18.2. Protecting Derived Datasets

Even for aggregates, check:

- Are groups too small, making individuals easily inferable?
- Are `order_id`/`user_id` or overly granular regions present?
- Can the dataset be JOINed to re-identify individuals?
- Is there drill-down access back to plaintext?
- Can files be downloaded in bulk or shared via external links?

Viewing a report in a dashboard does not mean the viewer needs permission to download source data.

### 18.3. Restricting Notebooks and Analytics Accounts

Notebooks can store queries, output cells, CSV files, and tokens; source read permissions differ from result export permissions. Maintain:

- Minimal-privilege datasets.
- Team-scoped workspaces/roles.
- No credentials stored in notebooks.
- Separately governed file export and sharing permissions.
- Purpose-based retention and deletion of outputs/artifacts.
- Reviews when adding new sources, purposes, or recipients.

## 19. Logs, Traces, and Audit Data

Least privilege applies to both **writers** and **readers of logs**.

### 19.1. Minimize Content at Source

By default, logs may only need:

~~~json
{
  "event_type": "ORDER_ACCESS_DECISION",
  "actor_reference": "DEMO_ACTOR",
  "resource_reference": "DEMO_ORDER",
  "action": "READ_DELIVERY_DESTINATION",
  "decision": "DENY",
  "reason_code": "OUT_OF_ASSIGNMENT",
  "occurred_at": "2026-01-01T09:00:00Z"
}
~~~

Addresses, emails, tokens, raw request bodies, or ticket contents are unnecessary to record that a request was denied.

### 19.2. Audit Metadata Can Still Be Sensitive

Actor references, resource references, and timestamps can link personal behaviors. Therefore audits also need:

- Policies on who may read them and why.
- Obligation/purpose-based retention.
- Export controls.
- Integrity protection.
- Separate edit/delete privileges from read privileges.
- Restrictions on viewing other tenants'/users' logs when unnecessary.

### 19.3. Do Not Put Denied Data into Logs

A blocked request may still carry sensitive data. Do not log full request bodies solely to analyze `DENY` reasons. Use **reason codes, scopes, and minimal identifiers** sufficient for auditing.

### 19.4. Prevent Logs from Becoming a Bypass Path

If the UI/API masks addresses while APM or a reverse proxy lets staff read raw requests/responses, application-layer least privilege is broken. Inspect all sinks, log forwarders, and observability accounts.

## 20. Backups, Restores, and Test Data

### 20.1. Backup Privilege Differs from Data Viewing Privilege

Backup operators need backup/restore capability per task. That does not automatically grant permission to read, extract, and analyze all customer records.

Controls include:

- Separate backup/restore roles.
- Restricted snapshot download permissions.
- Properly scoped encryption and key management.
- Approved restore-environment creation permissions.
- Restrictions against using backups to create test datasets.
- Restore audits and review of recovered data.

### 20.2. Restores Must Respect Current Policies

Old backups may contain data deleted or revoked after the backup timestamp. When restoring, **reconcile deletion/restriction decisions and current permissions** before data is served again.

Never treat snapshot validity as grounds to reopen all past access rights.

### 20.3. Non-Production Does Not Automatically Read Production PII

Developers frequently need data for testing. Prefer **synthetic fixtures** modeling structures and edge cases. If an exception for production-derived data is approved, restrict:

- Fields, record counts, and sources.
- Accessing people and workloads.
- Environment, network, and duration.
- Transformations/masking and residual linking risk.
- Test-environment logs, artifacts, notebooks, and backups.
- Deletion actions upon task completion.

A test copy remains an asset needing classification and controls, never automatically PUBLIC.

## 21. Partners and External Services

### 21.1. Minimal Sharing by Task

A delivery partner may need addresses for **orders actually being delivered**. They do not need:

- Entire customer profiles.
- Multi-year address histories.
- Payment details or support notes.
- Data from other partners' orders.
- Continued access after contracts/tasks end.

### 21.2. Contracts Do Not Replace Technical Controls

A non-disclosure agreement may be necessary, yet you must still design:

- Partner/assignment-scoped APIs.
- Needed field allowlists and representations.
- Distinct tokens/certificates per recipient.
- Read/expiration and revocation controls.
- Anti-bulk-query controls beyond purpose.
- Data-minimized auditing.
- Retention/deletion, return, and recipient-copy policies per obligations.

Do not assume TLS or network allowlists suffice to protect **unauthorized data fields**.

### 21.3. Identifying AI Workloads as Recipients

AI tools, coding assistants, or external model providers may receive prompts, files, logs, or context. Determine:

- Which data categories the tool may receive?
- Is plaintext needed or only excerpts stripped of sensitive data?
- Who is authorized to invoke and supply context?
- Is data retained or reused under specific settings/contracts?
- Does it have access to the whole repository or only authorized files?
- What data could outputs and derived copies disclose?

Never claim a specific tool always retains or always deletes data without verifying the exact configuration. Least privilege for AI covers **context read rights, tool invocation rights, and exported output scope**.

## 22. Permission Lifecycle: Granting, Modifying, Reviewing, and Revoking

### 22.1. Granting Process

```mermaid
flowchart TD
    A["Access request"] --> B["Verify identity, task, asset, action"]
    B --> C{"Valid purpose/necessity and policy?"}
    C -- "No" --> D["DENY or request more info"]
    C -- "Yes" --> E["Define scope: field, record, time, recipient"]
    E --> F{"Additional approval needed?"}
    F -- "Yes" --> G["Owner/approver evaluates by risk"]
    G --> H{"Approved?"}
    H -- "No" --> D
    H -- "Yes" --> I["Grant minimal privilege with expiry"]
    F -- "No" --> I
    I --> J["Enforce + audit + monitor"]
    J --> K["Review when role, assignment, or purpose changes"]
    K --> L{"Need still valid?"}
    L -- "Yes" --> J
    L -- "No" --> M["Revoke + verify"]
```

### 22.2. Employees Changing Roles

When an employee leaves the support team, old ticket permissions must be evaluated/revoked. Never just **add a new role** while keeping all old ones, causing **privilege accumulation/privilege creep**.

### 22.3. When Tasks End

Revocation triggers:

- Order delivered and assignment closed.
- Ticket reassigned to another employee.
- Partner contract ends.
- Project/shift finishes.
- JIT grant expires.
- Owner or policy changes.
- Account locked or employee leaves organization.
- Data reclassified as more sensitive.
- Processing purpose no longer applies.

**Access expiry** differs from **data deletion**. Revoking permissions does not delete existing exports; separate copy management and retention workflows are required.

### 22.4. Periodic and Event-Driven Access Reviews

Reviews should answer:

- Which roles still hold unused permissions?
- Who holds bulk export or raw sensitive access rights?
- Do old service accounts still have active tokens?
- Are there cross-tenant rights or standing admin privileges?
- Do permissions in BI, logs, object storage, and backups match tasks?
- Was emergency access revoked and reviewed?
- Are permissions inherited through nested groups unknown to owners?

Do not inspect only role lists; evaluate **effective permissions**, including groups, indirect rights, wildcards, and service-granted privileges.

## 23. Detecting and Remediating Over-Privileged Access

### 23.1. Signs of Overprivilege

- Accounts reading datasets unrelated to their function.
- Services granted wildcard privileges across all databases.
- Support role able to `SELECT` raw payment tables.
- Partners able to view unassigned orders.
- CI runners holding production secrets while running only unit tests.
- Analysts able to export raw contacts when only aggregates are needed.
- Admin privileges left open after support sessions end.
- Inactive accounts retaining high privileges.
- One role holding both **GRANT_ACCESS** and **APPROVE_OWN_GRANT** without controls.

### 23.2. Remediation

1. Verify effective permissions and their grant source.
2. Estimate affected assets, actions, duration, and recipients.
3. Reduce/revoke unneeded privileges via safe procedures.
4. Inspect access/export history to assess usage scope.
5. If signs of improper data use/leakage exist, trigger incident response and relevant obligations.
6. Fix policies, groups, roles, or provisioning mechanisms.
7. Re-verify direct and indirect paths.
8. Record evidence and owner without storing unneeded plaintext sensitive data in tickets.

### 23.3. Do Not Conclude Safety Merely by Revoking a Token

Tokens or privileges may persist in sessions, authorization caches, other services, or previously downloaded export files. Evaluate **revocation across enforcement points and copies** accounting for real-system mechanisms and latency.

## 24. Testing Least Privilege

Tests must include both **allow cases** and **deny cases**, because testing only valid roles misses cross-boundary privilege flaws.

### 24.1. Right Role, Wrong Record

~~~text
GIVEN partner_A has DELIVERY_PARTNER role
AND partner_A is assigned to order_A only
WHEN partner_A requests order_B.shipping_address
THEN access is denied
AND raw address does not appear in response or logs
~~~

### 24.2. Right Record, Wrong Field

~~~text
GIVEN partner_A is assigned to order_A
WHEN partner_A requests order_A.payment_reference
THEN the field is denied or omitted by policy
AND only permitted delivery fields are returned
~~~

### 24.3. Right Field, Wrong Purpose

~~~text
GIVEN reporting_service is approved for OPERATIONS_REPORT
WHEN reporting_service requests raw customer_email
THEN the request is denied
AND the service can access approved aggregates only
~~~

### 24.4. Expired Permission

~~~text
GIVEN a temporary production role expires at T
WHEN the role is used after T
THEN the privileged action is denied
AND no cached authorization continues granting it
~~~

### 24.5. Assignment Revocation

~~~text
GIVEN support_agent was assigned ticket_A
WHEN ticket_A is reassigned
THEN support_agent's previous access is revoked
AND reads through API, search index and exports are restricted
~~~

### 24.6. Tenant Isolation

~~~text
GIVEN customer_A belongs to tenant_A
WHEN customer_A requests a resource under tenant_B
THEN the request is denied across GET, UPDATE, DELETE and EXPORT
~~~

### 24.7. Mass Assignment and Policy Tampering

~~~text
GIVEN an ordinary user submits an update
WHEN payload contains "role=ADMIN" or "policy_override=true"
THEN server does not apply those protected fields
AND unauthorized privilege escalation is denied
~~~

### 24.8. Database/View Bypass

~~~text
GIVEN reporting_role has access to order_reporting_summary
WHEN reporting_role attempts SELECT on raw orders table
THEN direct access is denied

GIVEN privileged database operations are needed
WHEN a non-approved service account requests them
THEN access is denied
~~~

### 24.9. Log and Error Paths

~~~text
GIVEN test request includes controlled fake sensitive markers
WHEN allow/deny/error paths execute
THEN raw markers do not appear in approved log sinks
AND error responses do not expose restricted fields
~~~

### 24.10. Backup/Test and Restore

~~~text
GIVEN a developer has access to synthetic test data
WHEN the developer requests production backup
THEN the request is denied unless separately authorized

GIVEN a backup is restored
WHEN application access resumes
THEN current role, assignment and deletion restrictions are enforced
~~~

### 24.11. Schema Change / New Field

~~~text
GIVEN an API adds field "recipient_personal_note"
WHEN a consumer uses the existing permission scope
THEN the new field is not automatically exported
AND label, purpose and access review are required
~~~

### 24.12. Bulk Export

~~~text
GIVEN actor can view one assigned order
WHEN actor requests bulk export of all orders
THEN view permission does not authorize export
AND the request follows a separate approved policy
~~~

These examples are **test specifications**; conclude PASS only after executing against real code, databases, tokens, pipelines, and permissions. Use synthetic data and controlled test principals, never real production customer accounts or info for unapproved testing.

## 25. Metrics for Tracking Access Minimization

| Metric | What to know |
|---|---|
| **Privileged account count** | How many people/workloads hold high privileges? |
| **Standing privileged access** | How many high privileges remain permanently active? |
| **Excess permission findings** | Count of verified over-privileged entitlements |
| **Access review coverage** | How many roles/services/assets were reviewed by owners? |
| **Time to revoke** | Duration from task/role end to completed revocation |
| **JIT access usage** | Share of privileged tasks using temporary grants instead of standing rights |
| **Break-glass review completion** | Were emergency access uses reviewed? |
| **BOLA/IDOR test pass rate** | Share of access paths passing record-scope tests |
| **Field projection coverage** | Share of APIs/events/exports enforcing purpose-based allowlists |
| **Unexpected raw field exports** | How many export paths contain out-of-task data? |
| **Service account wildcard grants** | How many workloads hold overly broad privileges |
| **Dormant accounts with privileges** | Privileges remaining on inactive accounts |
| **Cross-tenant access findings** | Any tenant boundary violations? |
| **Log/BI/backup access exceptions** | Uncontrolled bypass paths |
| **Policy decision errors** | Rate of missing context, fail-open, or inconsistencies |
| **Effective permission drift** | Effective rights changing due to group nesting/policy updates |

### 25.1. Metrics Need Context

A high **DENY** count does not automatically prove strong security; it could indicate buggy clients or misconfigured policies. Low DENY counts do not prove absence of abuse either.

Combine:

- Allow/deny testing.
- Effective grant reviews.
- Restrictions on actual returned data.
- Row-level and field-level permissions.
- Revocation evidence.
- Observability across SQL/export/log paths within appropriate audit scope.

### 25.2. Do Not Optimize Only for Role Count

A system with few roles where each reads all data can be less secure than one with more explicit task-scoped permissions. The goal is **proper scope**, not minimizing policy lines at any cost.

## 26. End-to-End Scenario: Order Platform and Overly Broad Access

Suppose an e-commerce system has:

- Customer API.
- Order Service and Orders Database.
- Delivery Integration.
- Support Portal.
- Payment Adapter.
- BI/reporting.
- CI/CD, logs, backups, and staging.
- External delivery partners.

### 26.1. Initial State

Operations uses one **ORDER_READER** role across support, delivery, and reporting. That role holds **`SELECT` on the entire `orders` table**. APIs return full `OrderEntity` objects; BI runs raw SQL directly; partners pass arbitrary `order_id`s; logging middleware dumps request bodies.

Potential consequences:

1. Partners can read unassigned orders if the API lacks checks.
2. Support views `payment_reference` and addresses for unrelated tickets.
3. BI retains plaintext addresses/emails despite needing only aggregates.
4. Logs capture large amounts of request data.
5. One compromised `ORDER_READER` credential impacts vast records.
6. Adding a role for a small need risks sharing data out of scope.

### 26.2. Target Design

| Component | Improved permissions |
|---|---|
| Customer API | Ownership checks, feature- and tenant-scoped DTOs |
| Support Portal | Ticket assignment + case-scoped field projection |
| Delivery Integration | Assigned active shipments, required delivery data, distinct tokens |
| Payment Adapter | Transaction scope and needed references |
| BI | Read-only reviewed views/aggregates, no raw contact reads |
| CI/CD | Job- and environment-scoped permissions, no unneeded production secrets |
| Logs/Traces | Technical metadata, restrict raw payloads and viewers |
| Backups | Backup/restore privileges separated from data query/extract rights |
| Staging | Synthetic fixtures, no production copying by default |

### 26.3. Before/After Comparison Matrix

| Question | Before | After |
|---|---|---|
| Who reads the `orders` table? | Shared role across many groups | Purpose-scoped roles/workloads, scoped views/queries |
| Which orders do partners read? | Client-submitted arbitrary IDs | Server-verified assignments |
| Which fields do APIs return? | Serialize full entity | Purpose-scoped DTOs/field projections |
| What data does BI receive? | Broad source columns | Approved aggregates/regions |
| How long do admins hold privileges? | Standing privileges | JIT or time-bounded scope where appropriate |
| How are permissions changed? | Manual grants with little audit | Approvals/owners/versions and access reviews |
| What is tested? | Happy path only | Deny wrong row/field/tenant/purpose and bypass paths |

### 26.4. Phased Implementation Process

1. **Inventory:** List roles, service accounts, APIs, tables, views, events, logs, BI, backups, partners.
2. **Classify:** Assign field/category and protection levels; identify owners.
3. **Purpose/necessity matrix:** Who needs which fields to achieve outcomes.
4. **Effective access review:** Inspect real permissions via groups, tokens, DB, and exports.
5. **Design policies:** Role + assignment + context + purpose.
6. **Split DTOs/queries/contracts:** Reduce data at the source.
7. **Implement enforcement:** API, database, message broker, storage, BI.
8. **Deny testing:** BOLA, wrong fields, tenants, expired grants, mass assignment, bulk exports.
9. **Revoke legacy privileges:** Remove wildcards, standing admins, and shared service accounts.
10. **Observe and re-review:** Appropriate audits, revocation lag, schema/purpose changes.

### 26.5. Responding When Broad Permissions Were Used

If logs show a service exported raw emails or addresses outside its task, determine **which data, which recipients, timeframe, and copies**. Revoking access and patching the API is only part of the response; incident handling, retention, deletion, or recipient recall may be needed per policy and applicable obligations.

## 27. Common Mistakes with Least Privilege

| Mistake | Why it falls short | Remediation |
|---|---|---|
| "Authenticated means allowed to view" | Identity does not define data scope | Authorize by resource, field, purpose |
| "Having SUPPORT role means viewing all tickets" | Lacks assignment/record scope | ReBAC or ownership checks |
| "Masked in the UI" | API, SQL, exports still hold plaintext | Server-side projections and DB controls |
| "Read-only is minimal privilege" | Can still read/export all PII | Restrict fields, rows, volume, recipients |
| "All internal services are trusted" | Compromised workloads access broad data | Service identities and minimal scope |
| "JWT scope `orders.read` covers every order" | Coarse scope fails to stop BOLA | Verify per resource |
| "Encryption is enough" | Authorized decryptors can still over-access | Purpose authorization and minimization |
| "Just label it CONFIDENTIAL" | Labels do not enforce blocks alone | Policy enforcement and testing |
| "Partner API key reads all orders" | Lacks record/task bounds | Partner assignment + field allowlist |
| "Export is just read" | Scale and impact exceed single-record views | Separate bulk policies, scope, approvals |
| "Keep old permissions after changing teams" | Privilege creep | Lifecycle-driven revocation |
| "Admins need permanent rights for speed" | Expands abuse window | Controlled JIT/JEA and break-glass |
| "Self-approving one's own access" | Conflict of interest | Separation of duties |
| "RLS solves everything" | Does not govern fields, purposes, or admin bypass | Combine views, service policies, tests |
| "Shared service account for convenience" | No accountability or tight scope | Distinct workload identities, bounded tokens |
| "Once granted, never review" | Purposes, assignments, and schemas evolve | Periodic and trigger-based access reviews |
| "No need to test deny cases" | Misses BOLA/IDOR | Negative tests per field/record/tenant |
| "Logs are just technical data" | May contain PII/secrets | Log allowlists, access control, retention |
| "Staging can use real data since it's internal" | Expands people and copies | Synthetic data / narrow exceptions |
| "Backup operators need readable full data" | Restore differs from content analysis | Restore roles, encryption, access reviews |
| "Revoking tokens deletes all copies" | Exports/files already exist | Data maps, retention, copy handling |
| "New fields auto-visible to old roles" | Schema evolution leaks PII | Field reviews and allowlists |
| "AI assistant is internal so it reads all repos" | Context/tool privileges may exceed task | Assess recipients, scope, transmitted data |
| "Approved policy means enforcement is done" | Policies may be unenforced or bypassed | Test real paths and collect evidence |

## 28. Practical Exercise: Designing Least Privilege for Order Data

A system includes:

- Customers viewing their own orders.
- Support staff handling assigned tickets.
- Delivery partners fulfilling assigned orders.
- Finance reconciling payments.
- BI workloads counting orders by region.
- SREs operating APIs and backups.
- CI/CD deploying code.
- An AI tool assisting with ticket summaries under a separately reviewed purpose.

Currently all groups share **`orders.read`**; some services also hold **`orders.export`**. The database uses a shared role with `SELECT` on all columns. `OrderUpdated` events emit full `OrderEntity` payloads. Departed staff still retain dashboard access.

### 28.1. Requirements

1. Write **purpose statements** and desired outcomes for at least six groups.
2. Build a permission matrix by **actor, resource, action, record scope, field set, and duration**.
3. Distinguish **`VIEW_SUMMARY`, `READ_CONTACT`, `UPDATE_STATUS`, `READ_PAYMENT_REF`, `EXPORT_AGGREGATE`, `BULK_EXPORT`**.
4. Identify at least three BOLA/IDOR or cross-tenant access risks.
5. Design DTOs/responses for customers, delivery partners, and support agents.
6. Propose DB views/roles for BI avoiding raw table `SELECT`.
7. Describe how to issue tokens for CI and workloads without sharing overly broad credentials.
8. Design JIT access for an SRE task, including duration and auditing.
9. Identify privileges to revoke when assignments, contracts, or employee roles change.
10. Write at least five deny-case tests and two allow-case tests.
11. Identify where API permissions can be bypassed via logs, caches, events, backups, or exports.
12. Design metrics and evidence to verify post-deployment improvement.

### 28.2. Suggested Permission Matrix

| Subject | Action | Scope | Needed fields | Timing |
|---|---|---|---|---|
| Customer | READ_OWN_ORDER | Orders of verified customer | Summary and feature-appropriate UI fields | While account/access basis is valid |
| Delivery Partner | READ_ASSIGNED_DELIVERY | Currently assigned orders | Address and contact when needed | During task |
| Support Agent | READ_ASSIGNED_TICKET | Assigned tickets | Case-related data | While assignment is active |
| Finance | RECONCILE_PAYMENT | Authorized transactions | Payment ref/needed status | During task |
| Reporting Workload | EXPORT_APPROVED_AGGREGATE | Approved views/datasets | Region, period, metrics | Per permitted job |
| SRE | VIEW_OPERATIONAL_HEALTH | Assigned systems | Health, metrics, safe audits | Per shift/task/JIT |
| CI Runner | BUILD_OR_DEPLOY_SCOPED_ARTIFACT | Permitted repo/job/env | Dedicated needed source/credentials | During job |
| AI Support Tool | SUMMARIZE_APPROVED_TICKET | Tickets in approved cases | Minimal filtered context | Per separate purpose and policy |

This table is **guidance** and does not grant rights to these groups in real systems.

### 28.3. Sample Tests

~~~text
GIVEN delivery_partner_A is assigned only order_A
WHEN delivery_partner_A requests order_B.shipping_address
THEN access is denied

GIVEN support_agent_B handles ticket_B
WHEN support_agent_B requests payment_reference unrelated to ticket_B
THEN access is denied or field omitted by policy

GIVEN reporting_service needs weekly regional aggregates
WHEN reporting_service requests raw customer_email
THEN access is denied and only approved aggregate is returned

GIVEN an SRE temporary elevation expired
WHEN SRE attempts privileged backup download
THEN access is denied and an audit event is recorded

GIVEN a new field appears in OrderResponse
WHEN an existing partner client calls the API
THEN the new field is absent until independently reviewed and approved
~~~

### 28.4. Expected Evidence

- Approved data inventory and classification/field labels.
- Purpose–actor–field–record–operation matrix.
- Policy versions, decision owners, and approvals.
- Effective grants in IAM, databases, object stores, event brokers, and BI.
- Code/API contracts and test results for BOLA, masking, and exports.
- Token/grant lifetimes and revocation verification results.
- Inspection results for logs/traces, backups, staging, and AI data flows.
- Access audits and justified exceptions.
- Reports on revoked legacy rights and copy checks.

The exercise is complete when backed by **enforcement controls and evidence**, not merely role diagrams.

## 29. Least Privilege Implementation Checklist

- [ ] Every subject (human and workload) has a verifiable identity.
- [ ] Inventoried resources/fields, data categories, classifications, purposes, and owners.
- [ ] Separated privileges by **action**: read, update, delete, export, share, grant, restore.
- [ ] Enforced both **field scope and record scope**, not just roles.
- [ ] Verified tenant, ownership, or assignment authorization on the server.
- [ ] Verified purpose and necessity per task; never trusted client-sent strings.
- [ ] Unknown fields/labels/policies are never auto-exported or defaulted to PUBLIC.
- [ ] API responses, DTOs, events, and exports enforce field allowlists.
- [ ] Tested against BOLA/IDOR, cross-tenant access, and mass assignment.
- [ ] DB roles, views, RLS (where used), and service accounts are restricted and bypass-tested.
- [ ] Reporting/BI reads only needed datasets, never raw customer tables by default.
- [ ] Service tokens, CI/CD secrets, and workload identities have proper scope, environment, and TTLs.
- [ ] Privileged access uses JIT/JEA or commensurate controls where appropriate.
- [ ] Break-glass access has conditions, alerts, audits, bounds, and post-use reviews.
- [ ] Requesters cannot self-approve high-risk access where separation of duties applies.
- [ ] Role/group memberships are reviewed upon task and organizational changes.
- [ ] Expired assignments, contracts, or channels trigger verifiable revocation.
- [ ] Partners receive only task-necessary data for exact records and durations.
- [ ] Logs/traces/errors exclude denied raw data; log viewers have separate permissions.
- [ ] Backup/restore rights do not become read access for unrelated purposes.
- [ ] Non-production prefers synthetic data; real-data exceptions require approval, expiry, and cleanup.
- [ ] AI/tool context is bounded by purpose, fields, recipients, and effective permissions.
- [ ] Schema/purpose/recipient/classification changes trigger access reviews.
- [ ] **Allow and deny** tests cover API, DB, event, export, log, and restore paths.
- [ ] Audits, metrics, owners, and evidence exist for elevated privileges and exceptions.
- [ ] Access revocation is distinguished from deletion; copies still follow separate retention/deletion.
- [ ] Effective permissions—including group nesting, wildcards, and service tokens—are reviewed.
- [ ] Decisions are verified in live implementations rather than existing solely in policy documents.

**Key takeaway:** **Least privilege** in **access minimization** means granting the **right subject, right fields and records, right operations, right purpose, and right time**. A single role or sensitivity label is never enough; combine **RBAC/ABAC/ReBAC, task-based authorization, field projection, API and database controls, workload/partner scoping, JIT/revocation, and deny testing**. Combined with **collection limits, retention, masking, classification, and copy governance**, systems reduce both **the volume of data exposed to misuse** and **the duration and blast radius** of over-granted access.
