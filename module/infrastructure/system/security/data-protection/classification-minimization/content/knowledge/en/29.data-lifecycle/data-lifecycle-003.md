# Use data: using data for the right purpose, within the right scope, and verifiably

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **Use data** in the data lifecycle; distinguish **collection, storage, use, sharing, retention, and deletion** without equating storage permission with usage permission.
2. Translate a business need into a **purpose–action–resource–field–recipient contract**, complete with basis and time-bound limits.
3. Control **who can read, compute, combine, infer, modify, export, or use data to make decisions** using least privilege, RBAC/ABAC/ReBAC, policies, and per-record checks.
4. Identify how to **reduce volume, granularity, lifetime, and linkability** right at read/processing operations.
5. Design **server-side field projection, row-level scope, purpose-binding, minimal DTOs, masking, pseudonymization, aggregation, and derived outputs** according to need.
6. Recognize risks of out-of-purpose reuse (*purpose creep*), residual permissions, wrong tenant, unapproved joins, inference from aggregates, and unstructured data.
7. Analyze **query, batch/ETL, stream/event, AI/RAG, internal, partner, testing, log, cache, export, and copy** flows against proper processing boundaries.
8. Model **PDP/PEP/PIP, context freshness, TOCTOU, revocation, asynchronous jobs, and safe behavior when policies are unavailable**.
9. Write YAML policies, SQL examples, Java/Spring Boot-style pseudocode, Mermaid diagrams, Gherkin scenarios, negative tests, and acceptance checklists.
10. Plan auditing, incident handling, reviews when purpose changes, and ensure retention/deletion lifecycles follow outputs generated from data use.

> **Key Message:** Having data legitimately stored in the system does not mean every actor, service, or AI model may use that data for any purpose. **Use data** requires a separate decision for **purpose, action, input data, granularity, output recipients, and time window**. Using less data is a design requirement, not merely a measure of hiding it after reading the entire dataset.

This lesson belongs to the **Data lifecycle** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, scoped to designing data classification and minimization policies from inventory and sensitivity labeling to purpose and sharing scope. Learners apply masking, collection limits, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

**Scope Note:** Examples of processing bases, privacy rights, and retention durations are architectural illustrations only. Specific legal bases, contracts, and obligations must be determined by the organization, data types, involved subjects, and applicable regulations. Decisions here do not replace authoritative reviews.

## 1. Where does Use data sit in the data lifecycle?

A simple lifecycle diagram:

~~~mermaid
flowchart TD
    A["Discover / Inventory"] --> B["Classify and define purpose"]
    B --> C["Collect minimally"]
    C --> D["Store and protect"]
    D --> E["Use data under policy"]
    E --> F["Derive / update / decide"]
    F --> G["Share approved outputs if needed"]
    E --> H["Log limited operational evidence"]
    E --> I["Retention and restriction"]
    F --> I
    G --> I
    I --> J["Delete / anonymize when eligible"]
    J --> K["Verify downstream copies and recovery state"]
~~~

This is a conceptual model, not an always-linear process. **Use** can repeat multiple times, create derived data, mutate records, and trigger new sharing or retention flows.

### 1.1. Six concepts to distinguish

| Stage | Key question | Example |
|---|---|---|
| **Collect** | Why collect this field? | Checkout only asks for address on doorstep-delivery orders |
| **Store** | Where to store, how to protect? | Contact data in encrypted store with IAM |
| **Use** | Who uses which data for what? | Fulfillment reads address of the exact order being delivered |
| **Share** | Which output leaves the trust boundary to whom? | Send only needed delivery details to partner |
| **Retain/Restrict** | How long may it be kept and used? | After task completes, restrict address read access |
| **Delete/Dispose** | When retention justification ends, where to delete? | Delete source and scoped copies |

### 1.2. Collected once, used many times

A customer enters an email to receive order notifications. This **does not automatically allow** using that email to:

- Build marketing lists outside approved purposes.
- Join with partner browsing history to build profiles.
- Feed an AI model lacking an approved scope.
- Export into test data.
- Write the raw email into logs for easy debugging.

Each additional use requires evaluating **purpose, necessity, scope, recipients, and lifecycle**.

### 1.3. "Use" takes many forms

Not just SELECT from a database:

- **Read/view:** viewing information or files.
- **Search/filter:** finding records based on attributes.
- **Compute/derive:** computing scores, creating flags, making decisions.
- **Join/link:** joining two data sources or building combined profiles.
- **Transform:** normalizing, tokenizing, masking, aggregating, enriching.
- **Update:** changing status, classification, or metadata.
- **Train/evaluate/infer:** using data in AI/ML.
- **Export/notify:** sending results to another subject or channel.
- **Observe/debug:** accessing logs, traces, snapshots, or samples.

Each operation may require **separate permissions** even when inputs come from the same table.

## 2. Distinguishing data use from data processing and data access

### 2.1. Access is a condition, not the whole purpose

Someone with read permission on the Orders table may not necessarily have permission to:

- Bulk export data.
- Use contact info for another project.
- Join Orders with external data.
- Load the table into notebooks or model prompts.
- Send derived results to partners.

**Access control** typically decides whether an actor may perform an action on a resource. **Use policy** adds the questions *for what purpose and producing what result*.

### 2.2. Processing is broader than a single use

In many privacy governance models, *processing* covers collection, storage, use, disclosure, retention, and deletion. In this lesson, **Use data** focuses specifically on **exploiting existing information to perform a business task** and resulting outputs, while remaining linked to the rest of the lifecycle.

### 2.3. Permitted to store but restricted from use

A record retained due to retention or legal hold may **still exist** yet no longer be usable for support, analytics, or AI training. **Preserve** does not mean **process freely**.

### 2.4. Encrypted data can still be misused

Encryption protects content from those without keys, yet a service able to decrypt is not automatically entitled to use data for every purpose. Likewise, tokenization and masking do not eliminate purpose governance responsibilities.

## 3. Design principles for the Use data stage

### 3.1. Purpose first

Start by asking: **What is the specific business outcome?** For instance, "confirm whether an order is eligible for delivery" differs from "fetch all customer data to support delivery".

### 3.2. Need-to-use

A field validly stored still needs proof that it is **required for the current operation**. Do not expose full profiles merely for coding convenience.

### 3.3. Least privilege and least exposure

Permissions should be minimal across these dimensions:

- Actor/workload.
- Record and tenant.
- Field and sensitivity level.
- Action (read, compute, export, modify).
- Purpose and workflow.
- Time/expiry.
- Recipient.
- Granularity, volume, and query count.

### 3.4. No silent secondary use

A data source valid for delivery is not automatically open to behavioral analytics or marketing. Changing purpose must trigger **review, policy update, and testing** before use.

### 3.5. Derived data is also governed

A **risk score, age-eligible flag, loyalty segment, location cluster, or inferred preference** can reveal information; being generated from valid inputs does not make it harmless.

### 3.6. Output minimization

If a caller only needs a boolean answer, do not return all intermediate information. If only a total count is needed, do not return individual-level data.

### 3.7. Context-aware and time-bound

Assignments, purposes, roles, user preferences, policies, and resource states can change. **An old ALLOW decision does not remain valid indefinitely.**

## 4. Modeling a data use request

A request can be represented as:

~~~text
DataUseRequest {
    subject_identity,
    workload_identity,
    tenant_scope,
    resource_reference,
    operation,
    approved_purpose_reference,
    requested_field_set,
    requested_record_scope,
    output_representation,
    recipient_or_tool_reference,
    context_version,
    request_time
}
~~~

### 4.1. Inputs must come from trusted sources

| Attribute | Appropriate source | Warning |
|---|---|---|
| Subject/workload | Authenticated security context | Do not trust self-sent userId |
| Tenant scope | Verified membership/resource binding | Do not trust tenantId in JSON |
| Record owner | Domain repository/assignment registry | Ownership can change |
| Data category | Approved catalog/schema/labels | UNKNOWN does not default to PUBLIC |
| Purpose | Approved workflow/policy registry | Caller-entered purpose string is insufficient |
| Operation | Governed endpoint/tool binding | READ does not grant EXPORT |
| Recipient | Approved contract/partner registry | Do not trust self-entered target email |
| Session assurance | Trusted identity/session provider | MFA does not replace record permissions |
| Time/grant | Appropriate clock and permission authority | Old grants may be expired |
| Policy version | Approved policy deployment | Services may run stale versions |

### 4.2. Policy output is not just ALLOW/DENY

~~~json
{
  "decision": "ALLOW_WITH_LIMITS",
  "action": "READ_ASSIGNED_ORDER_SUMMARY",
  "recordScope": "CURRENT_ACTIVE_ASSIGNMENTS",
  "allowedFields": [
    "orderId",
    "orderStatus",
    "deliveryRegion"
  ],
  "allowedOutput": "SUMMARY_DTO",
  "bulkExport": false,
  "requiresRevalidation": true,
  "policyVersion": "DATA_USE_V1"
}
~~~

This is an illustrative contract. **The PEP must enforce all obligations**: exact rows, fields, output type, limits, and revalidation. If the service only reads decision=ALLOW and serializes the Entity, the policy is not fully enforced.

### 4.3. Purpose bound by workflow

A caller sending purpose=SECURITY_AUDIT does not prove a valid audit assignment. The backend needs **business authority, request source, resource state, and approval if required**.

## 5. Purpose–operation–field matrix

An e-commerce platform has these data assets:

~~~text
order_id
tenant_id
customer_id
customer_email
recipient_phone
shipping_address
payment_reference
product_group
order_status
support_note
delivery_assignment
created_at
~~~

### 5.1. Example matrix

| Purpose / use | Fields that may be needed | Do not fetch automatically |
|---|---|---|
| **ORDER_STATUS_VIEW** | orderId, status, product group | Payment credentials, all notes |
| **PHYSICAL_DELIVERY** | Destination/contact for exact active assignment | Payment reference, marketing profile |
| **STORE_PICKUP** | Order reference, pickup location/status | Shipping address if unused |
| **DIGITAL_FULFILLMENT** | Delivery channel reference, item entitlement | GPS, physical address |
| **SUPPORT_ASSIGNED_CASE** | Ticket summary, case-specific masked contact | All customer history |
| **PAYMENT_RECONCILIATION** | Approved transaction reference/status | Raw support notes |
| **OPERATIONS_REPORT** | Aggregated orders by period/group | Raw email, phone, address |
| **SECURITY_INVESTIGATION** | Scoped evidence per approved case | Whole database by default |
| **RETENTION_EXECUTION** | Record references, lifecycle metadata | Raw content if unnecessary |
| **AI_SUPPORT_SUMMARY** | Approved ticket excerpts | Unrelated tenant records |

Fields are illustrative. Each system needs data owners, purpose definitions, classifications, and authoritative decisions.

### 5.2. A field usable in purpose A may not be usable in B

Shipping address is needed for physical delivery, which does not mean operations reporting may store raw addresses. For reports, an aggregated region may suffice, though **small groups still carry inference risk**.

### 5.3. One purpose can have multiple output levels

Support may read masked emails, while contacting the customer can use a **communication relay** instead of fetching plaintext. Choose the tool to perform the task, rather than requesting raw values by default.

### 5.4. Necessity review table

For each field, ask:

1. If this field is removed, can the operation still execute properly?
2. Is there a less detailed derived value?
3. Can it be computed at a trusted source returning only the result?
4. Can it be fetched just-in-time instead of kept permanently?
5. Can record count and permission duration be reduced?
6. Can a proxy/reference avoid raw values?
7. If the field is unapproved, does existing code ignore it safely?

## 6. Classification accompanies usage rights

### 6.1. Data labels

~~~text
orderId          : BUSINESS_REFERENCE
orderStatus      : OPERATIONAL
customerEmail    : PERSONAL_CONTACT
shippingAddress  : PERSONAL_LOCATION
paymentReference : FINANCIAL_REFERENCE
supportNote      : UNSTRUCTURED_POTENTIALLY_SENSITIVE
credential       : SECRET
~~~

Labels are illustrative, not a valid taxonomy for every organization. One field may carry **multiple labels**; when classification is missing, apply review or safe restriction.

### 6.2. Labels do not replace purpose

Two users allowed to see a field by classification may have **different record scopes**. For instance, Delivery Partner A cannot use addresses from Partner B's orders, even if both belong to group DELIVERY_PARTNER.

### 6.3. Classification can change

A support note initially labeled INTERNAL may later be found to contain secrets or more sensitive data. Policies need **review triggers** to reassess already-used permissions and spawned copies.

### 6.4. Derived data needs its own label

A risk score inferred from behavior or location history may belong to a protected category, even if the output table contains only ID and score. Do not default to PUBLIC just because inputs were masked.

### 6.5. Data use when source is restricted

A field restricted due to user preference, purpose end, incident restriction, or legal hold must not keep being used simply because a service has SQL SELECT privileges. **Current effective use policy** must be checked.

## 7. Trust boundaries and use data map

~~~mermaid
flowchart TD
    U["User / workload"] --> A["Authenticate and resolve purpose"]
    A --> B["PEP: authorize action + tenant + resource"]
    B --> C["PDP: evaluate current policy"]
    C --> D["PIP: identity, assignment, labels, consent/authority"]
    C --> E{"Decision and obligations"}
    E -- "Deny" --> X["Safe reject + minimal audit"]
    E -- "Allow with limits" --> Q["Scoped query / projection"]
    Q --> R[("Protected source")]
    R --> T["Minimal transform / compute"]
    T --> O{"Output needed?"}
    O -- "Derived answer" --> V["Approved minimal response"]
    O -- "Async processing" --> J["Scoped job / event"]
    O -- "External recipient" --> P["Approved sharing/egress gate"]
    T --> L["Minimal operational evidence"]
    V --> F["Retention / deletion for outputs"]
    J --> F
    P --> F
~~~

### 7.1. PEP/PDP/PIP

- **Policy Enforcement Point (PEP):** blocks, restricts queries/fields/actions, and controls outputs at API/service/database/export/tool gateways.
- **Policy Decision Point (PDP):** decides based on policy, action, context, sensitivity, and purpose.
- **Policy Information Point (PIP):** provides trusted attributes such as assignments, tenant, classification, active grants, and resource state.

### 7.2. Do not enforce only at the controller

If the controller checks fields well yet a BI service account has SELECT across all raw tables or an event producer serializes full entities, **bypass paths** still exist.

### 7.3. Every sink has its own purpose

JSON responses, application logs, APM, events, dashboards, CSVs, AI prompts, caches, and backups are distinct points using/holding data. Caller permissions do not automatically transfer to **permissions for every downstream consumer**.

## 8. Record-level and field-level minimization

### 8.1. Narrow queries by tenant/assignment

~~~sql
-- Illustrative PostgreSQL-like SQL.
SELECT
    o.order_id,
    o.order_status,
    o.delivery_region
FROM orders o
JOIN active_assignments a
  ON a.order_id = o.order_id
WHERE o.tenant_id = :verified_tenant_id
  AND a.actor_id = :verified_actor_id
  AND a.status = 'ACTIVE'
  AND o.order_id = :requested_order_id;
~~~

Verified values must come from trusted context. This query does not self-authenticate tokens, purposes, and output operations; the service must enforce remaining conditions.

### 8.2. Avoid SELECTing the full entity

~~~sql
-- Do not use arbitrarily for a task needing only status.
SELECT * FROM orders WHERE order_id = :id;
~~~

If the entity has customerEmail or supportNote, raw data may enter memory/logs/serializers unnecessarily. Use **task-specific projections**.

### 8.3. Do not filter only after reading

A service fetching the whole table and filtering on the frontend has already sent surplus data to the browser. A consumer receiving a full event and dropping a few fields has already been exposed to the data. **Reduce data before crossing trust boundaries.**

### 8.4. RLS and column grants

Row-Level Security (RLS) or tenant views can supplement controls, but check DB owner/bypass roles, connection pool context, SELECT/UPDATE, direct notebook access, and sensitive columns. RLS does not inherently understand purpose.

### 8.5. Record pagination and enumeration

An API returning one authorized record per call can be looped to harvest thousands of records. When appropriate, limit **volume, query scope, rate, batch/export permissions**, and monitor anomalies; rate limits do not replace record authorization.

## 9. "Derived answer" instead of raw input

### 9.1. Only need to verify age eligibility?

A system that only needs to know **whether a threshold defined by valid business rules is met** can use a verified eligibility result instead of passing full birth dates to every service.

### 9.2. Only need to know if an order is deliverable?

An API can return:

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "deliveryEligible": true
}
~~~

instead of full address, phone number, and customer profile, **if** the derived answer suffices for the task and record authorization is valid.

### 9.3. Derived outputs can still leak information

Per-customer booleans, risk scores, or classification labels can reveal personal data. Read permissions on outputs and enumeration risks must still be assessed.

### 9.4. Do not return intermediate values for explanation unnecessarily

If the requirement is counting orders by group, do not export customer-level intermediate rows just so the client can sum them. Compute within the appropriate trust boundary and return the approved aggregate.

### 9.5. Test goal

~~~text
GIVEN caller needs only derived result D
WHEN compute operation executes
THEN approved output is D or a defined minimal representation
AND raw input fields are not included in response or events
AND any raw access in trusted computation stays within necessity
~~~

## 10. Designing APIs/DTOs by operation instead of database entity

### 10.1. Each use case has a minimal contract

An OrderEntity may have dozens of fields. Do not create a single API returning the full entity and let each frontend pick its own data.

Illustrative contracts:

~~~text
GET /orders/{id}/summary
    -> OrderSummaryResponse(orderId, status, productGroup)

GET /delivery/orders/{id}/destination
    -> DeliveryDestinationResponse(orderId, approvedDestination,
                                   contactChannel)

GET /reports/orders/by-status
    -> ReportItem(status, orderCount)
~~~

**Same Orders source**, yet purpose, subject, record scope, and outputs differ.

### 10.2. Task-specific immutable DTOs

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}

record DeliveryDestinationResponse(
    String orderId,
    String deliveryDestination,
    String approvedContactChannel
) {}

record OperationsAggregate(
    String orderStatus,
    long orderCount
) {}
~~~

### 10.3. Extract actor from trusted security context

~~~java
// Spring Boot-style pseudocode, not complete production code.
@GetMapping("/orders/{orderId}/summary")
public OrderSummaryResponse summary(
        @PathVariable String orderId) {

    AuthenticatedActor actor =
        actorResolver.requireAuthenticatedActor();

    return orderUseService.readOrderSummary(actor, orderId);
}
~~~

Do not derive permissions from client-provided userId, tenantId, or email parameters.

### 10.4. Service evaluates use policy

~~~java
public OrderSummaryResponse readOrderSummary(
        AuthenticatedActor actor,
        String orderId) {

    OrderMetadata metadata =
        orderRepository.findMinimalTrustedMetadata(orderId)
            .orElseThrow(NotFoundException::new);

    AccessDecision decision = dataUsePolicy.evaluate(
        actor,
        metadata,
        "READ_ORDER_SUMMARY",
        "CUSTOMER_ORDER_STATUS"
    );

    if (!decision.allows("READ_ORDER_SUMMARY")) {
        throw new AccessDeniedException("Not authorized");
    }

    var projection = orderRepository.findApprovedSummary(
        decision.verifiedTenantScope(),
        decision.verifiedRecordScope(),
        orderId
    ).orElseThrow(NotFoundException::new);

    return summaryMapper.toApprovedDto(projection, decision);
}
~~~

This is **pseudocode**: lacking transactions, repository adapters, session binding, exception handlers, tracing, and Spring Security setup. Obligation enforcement, tests, and race protections must be added. **Do not use directly as complete production code.**

### 10.5. Multi-layer checks

- Controller/auth: valid actor.
- Policy: role, purpose, record/field/action, and context.
- Repository: scoped query, no SELECT *.
- Mapper: allowlisted fields only.
- Serializer: do not auto-expose new fields.
- Response pipeline: do not log/cache unauthorized raw data.
- Export/async: recheck at separate boundaries.

### 10.6. Omission from response is better than client-side masking

If the caller is not allowed to receive email, the response must not carry raw email only to mask it with CSS/JS. Inspect network bytes and contracts, not just screenshots.

## 11. SQL design for Use data: views, joins, and least exposure

### 11.1. Scoped projection

~~~sql
SELECT
    o.order_id,
    o.order_status,
    o.product_group
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.customer_id = :verified_customer_id
  AND o.order_id = :requested_order_id;
~~~

Tenant/customer predicates must come from trusted identity or verified business data. Do not trust caller-set query parameters as proof of authorization.

### 11.2. Scoped delivery join

~~~sql
SELECT
    o.order_id,
    o.shipping_address,
    o.approved_contact_channel
FROM orders o
JOIN delivery_assignments a
  ON a.order_id = o.order_id
WHERE a.partner_id = :verified_partner_id
  AND a.status = 'ACTIVE'
  AND o.tenant_id = :verified_tenant_id
  AND o.order_id = :requested_order_id
  AND o.order_status IN ('DISPATCHED', 'IN_DELIVERY');
~~~

These are only data conditions. The service must also verify purpose PHYSICAL_DELIVERY, action, time, actor, and other limits.

### 11.3. Aggregate in the database

~~~sql
SELECT
    date_trunc('week', o.created_at) AS report_week,
    o.order_status,
    COUNT(*) AS order_count
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
GROUP BY date_trunc('week', o.created_at), o.order_status;
~~~

Do not SELECT emails/addresses into BI just to compute COUNT. However, outputs with very small groups or overlapping filters still carry inference risks.

### 11.4. DB views do not self-grant permissions

~~~sql
CREATE VIEW order_operations_summary AS
SELECT order_status, COUNT(*) AS order_count
FROM orders
GROUP BY order_status;
~~~

An illustrative view **does not yet handle tenant isolation**; production must design scoped views/roles/filters. Reporting workloads should not have SELECT on raw tables if they should only view the view.

### 11.5. Row-Level Security

RLS can block querying wrong rows, but check:

- DB owner/superuser/bypass roles.
- Can session tenant context be overwritten?
- Does the connection pool reset variables per request?
- Are UPDATE/DELETE/INSERT properly protected?
- Are there bypass paths via views/functions/replicas?
- Where are column/purpose policies enforced?

**RLS does not distinguish reporting from marketing** and does not replace data use policy.

### 11.6. Search/filter is also data use

A query returning match counts or autocomplete can disclose that customer A exists even without returning email. Check **authorized search domains, filter combinations, result counts, and anti-enumeration**.

## 12. Purpose binding and preventing out-of-purpose reuse

### 12.1. Purpose has its own lifecycle

An approved purpose needs:

~~~text
purpose_id
business_owner
description_of_processing
data_assets_and_fields
subject_categories
authorized_actors_and_workloads
allowed_actions
allowed_recipients
retention_and_output_policy
start_and_end_conditions
change_review_trigger
decision_reference
~~~

It is unnecessary to include all this metadata in every request; store it in a **registry** and pass verifiable references.

### 12.2. Purpose creep

**Purpose creep** is when data gradually gets used for new purposes without corresponding evaluation.

Example:

~~~text
T1: Email is collected to send order status.
T2: Data analyst reuses email to join with external datasets.
T3: Marketing uses the joined table for targeting.
T4: Exports for AI training are created from the same table.
~~~

Each step can increase **linkability, recipient count, and sensitivity**. A valid prior use does not automatically legitimize subsequent uses.

### 12.3. Questions when expanding use

1. What is the new purpose, and how does it differ from the approved purpose?
2. Which fields are genuinely required?
3. Can a derived/aggregated representation be used?
4. Who are the new actors/workloads/recipients?
5. Are any new sources/categories joined?
6. Are there legal/contractual/notice conditions needing updates?
7. How do permissions, retention, logs, backups, and deletion change?
8. Is an impact assessment or authoritative review required?
9. Can it be tested with synthetic data first?
10. Are there policies/tests preventing expansion from happening silently?

### 12.4. Do not equate convenience with necessity

"The field is already in the database", "ORM returns it automatically", "might be useful later", or "needed for easier debugging" are **not** proof that a field is required now.

### 12.5. Managing policy versions

When purpose changes, policy versions, data contracts, and tests must change under review. Do not silently expose new fields by updating snapshot tests or broadening allowlists.

## 13. Processing authority, consent/preferences, and applicable conditions

### 13.1. Processing bases vary by context

There is no single basis or single consent template applicable to every operation. Before using data, the organization needs to establish **permissible conditions, purpose, transparency, obligations, and data subject rights** matching the applicable framework.

### 13.2. Consent is not unlimited permission

Even when an activity relies on properly recorded consent, it cannot be concluded that it permits:

- Collecting or using every field.
- Sharing with every vendor.
- Keeping data forever.
- Bypassing record/tenant access controls.
- Reusing for purposes outside the consented scope.

### 13.3. Preferences and withdrawals can change

If a flow requires an active consent/permission state, a long-running batch job or queue task needs to evaluate **check timing, changes between check and use, and post-withdrawal handling** per policy.

### 13.4. Use restrictions and access restrictions

An actor with technical access cannot continue using data for marketing if marketing is restricted by purpose. Conversely, prohibiting one purpose does not mean immediately deleting data if another valid retention reason exists.

### 13.5. When multiple conditions or obligations exist

A record may have:

- Delivery purpose completed.
- Support case still active.
- Scoped legal hold.
- Onward sharing restriction.
- Different retention by data category.

Policies must evaluate **per operation and field**, rather than issuing one global canUseData flag for all purposes.

### 13.6. Designing registers and events

~~~text
RestrictionChanged(subject, purpose, effective_time)
PurposeClosed(case_reference, effective_time)
AssignmentRevoked(actor, resource, effective_time)
PolicyUpdated(policy_id, version)
~~~

These events illustrate permission synchronization systems. Do not put full customer profiles in payloads, and handle ordering/retries/staleness.

## 14. RBAC, ABAC, ReBAC, and JIT data use

### 14.1. Roles are not enough

A support agent has role SUPPORT_AGENT yet must be assigned to the exact ticket to view data. A partner with role DELIVERY_PARTNER does not automatically see every address.

### 14.2. Combining attributes

~~~text
ALLOW VIEW_ASSIGNED_TICKET_SUMMARY
IF:
    subject is authenticated
    role allows SUPPORT_CASE_WORK
    subject is actively assigned to ticket
    ticket tenant matches authorized scope
    approved purpose is RESOLVE_ASSIGNED_CASE
    requested output is masked summary
    grant is current and not revoked
~~~

### 14.3. Step-up does not create new permissions

An actor who just completed MFA cannot read records outside their assignment. Step-up only elevates **session assurance** for a task where business authorization must still hold.

### 14.4. Just-in-time access

For investigating raw evidence, a grant can be issued:

~~~text
actor: approved_case_reviewer
resource_scope: case_456
action: VIEW_SCOPED_RAW_EVIDENCE
purpose: AUTHORIZED_CASE_INVESTIGATION
expiration: policy-defined
approval_reference: reviewed_decision
~~~

Verify **grant expiry, revocation, exact evidence scope, and separation of duties**.

### 14.5. Infrastructure admins do not get READ_RAW by default

A DBA/SRE may administer databases or backups without automatically having rights to use customer content. Where feasible, separate operational rights from data access rights and audit privileged actions.

### 14.6. Break-glass has its own lifecycle

Emergency access can be designed with **scope, authentication, justification, approval if appropriate, expiry, monitoring, and post-review**. Do not auto-enable break-glass when the policy engine fails.

## 15. Data joins, enrichment, and linkage risk

### 15.1. JOIN is an operation with its own impact

A service may be allowed to view Orders and Support Tickets separately yet not automatically permitted to join both sources to build a comprehensive customer profile.

~~~text
Orders:   order_reference, product_group, delivery_region
Support:  ticket_reference, complaint_category
External: behavioral_segments
~~~

A JOIN can create new information and increase inferability even if each separate table had reduced identifiability.

### 15.2. Data minimization before join

- Fetch only rows/fields needed for the question.
- Use purpose-specific pseudonyms/keys when justified.
- Avoid broadcasting a universal customer identifier across domains.
- Return aggregate/match results instead of storing per-person joined datasets when appropriate.
- Limit retention of intermediate tables and results.
- Review source/recipient, onward sharing, and inference.

### 15.3. Stable pseudonyms are still linkable

An email hash or stable token across multiple systems allows re-linking behavior. Do not treat random-looking values as anonymous. Proper **scope, key/domain separation, and access controls** are needed.

### 15.4. Third-party enrichment

Sending customer IDs, emails, or behaviors to an enrichment provider is **data sharing** even if the returned result is just a score. Review the provider, contract, field necessity, and retention.

### 15.5. Match-only services

If the question is only "do two records belong to the same subject within a valid scope?", a trusted service can return **match/no-match** instead of issuing a global ID; still guard against enumeration because results can reveal relationships.

### 15.6. Data quality and identity resolution

Joining on wrong identifiers can attach person A's data to person B, causing bad decisions and leaks. Test false-match/false-nonmatch rates, provenance, and correction paths.

## 16. Analytics and reporting: use without revealing individuals

### 16.1. Aggregate at source

~~~sql
SELECT
    product_group,
    order_status,
    COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :verified_tenant_id
GROUP BY product_group, order_status;
~~~

If business only needs counts, do not give analysts raw exports to compute manually.

### 16.2. Aggregates can cause inference

A group of one person or overlapping reports can reveal membership, attributes, or individual contributions. Test small groups, overlapping queries, differencing, time-series, and approved dimensions.

### 16.3. Counting records differs from counting people

One customer can create ten orders. If a disclosure policy depends on independent subjects, COUNT(order_id) does not equal COUNT(DISTINCT customer_id). Define the **unit of protection**.

### 16.4. Strip unneeded fields from staging

If the warehouse only needs summaries, staging should not hold out-of-purpose emails/phones/addresses either. **Clean outputs do not prove a clean pipeline.**

### 16.5. BI accounts and notebooks

An analyst permitted to view dashboards does not automatically have direct SQL SELECT on raw tables. Notebooks/CSVs/screenshots/temporary artifacts are data copies requiring scope/retention.

### 16.6. Differential privacy does not come for free from noise

If using Differential Privacy, define neighboring datasets, contribution bounds, sensitivity, privacy budget, and composition within the threat model. An arbitrary noise-adding function is insufficient to yield DP guarantees.

## 17. Batch/ETL jobs: purpose and permissions at runtime

### 17.1. Long-running jobs create timing problems

An export requested while an actor still had permissions may run after assignments change. Define whether permissions must be evaluated at **submission, execution, publication, and download**.

### 17.2. Minimal job descriptor

~~~json
{
  "jobReference": "DEMO_REPORT_JOB_A",
  "requestedAction": "GENERATE_ORDER_AGGREGATE",
  "approvedPurposeReference": "OPERATIONS_REPORT",
  "tenantScopeReference": "DEMO_TENANT_A",
  "policyVersion": "DATA_USE_V1",
  "requestedOutput": "ORDER_AGGREGATE_V1"
}
~~~

Do not put full access tokens, raw contacts, or full user profiles into job messages unnecessarily.

### 17.3. Worker identity and delegation

Batch workers need separate workload identities, purpose/job scope, expiry, and appropriate permissions. Avoid a shared "superuser service account" across all ETL/AI/export jobs.

### 17.4. Retries and idempotency

A worker retry can produce multiple CSVs, send duplicate emails, or replicate raw data. Use idempotent operations, output ledgers, bounded retries, and cleanup of temp copies.

### 17.5. Staging and temporary files

Temporary datasets can outlive reports. Each stage needs:

- Data contract/approved fields.
- Tenant/record scope.
- Access control.
- Encryption/transport when needed.
- Retention/cleanup trigger.
- Monitoring and evidence.

### 17.6. Policy at execution time

If purpose closes or a new restriction takes effect before the job runs, the worker must not rely indefinitely on an old ALLOW. Depending on the consistency model, revalidate or halt/defer.

## 18. Events and streaming: re-emitted "use" data

### 18.1. An event is a use and potential share

An OrderStatusChanged event may be read by multiple consumers. If the payload contains the full CustomerEntity, publishing expands access to every subscribed workload.

### 18.2. Event schema minimization

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "orderReference": "DEMO_ORDER_A",
  "newStatus": "IN_DELIVERY"
}
~~~

If consumers only need status, do not emit raw addresses, emails, or support notes.

### 18.3. Consumer authorization

Not just producers: a new consumer subscribing to a topic needs appropriate **purpose, field/record scope, and retention**. Topic-level broker ACLs may be insufficient if a topic mixes data categories/tenants.

### 18.4. Replay and time

A replayed old event may contain data already restricted or deleted under current policy. Consumers need lifecycle reconciliation rather than blindly recreating raw state based on permissions at event emission time.

### 18.5. Long streams and revocation

A stream/WebSocket allowed at start may lose permission mid-session. Define an event/time/token-expiry re-evaluation model, especially when streaming sensitive raw data.

### 18.6. Errors and DLQs

Data can enter retry queues/DLQs on deserialization failures, often viewed by different ops teams. Minimize payloads, use references when appropriate, control permissions and retention; do not log raw data for debugging.

## 19. AI/RAG: using data in inference and tool calls

### 19.1. Data can be used before the model answers

If a retriever fetches tenant B's records and sends them in a prompt/to a provider, the model omitting raw details in its answer **does not mean disclosure was prevented**.

### 19.2. Retrieval authorization

~~~text
GIVEN user_A belongs to tenant_A
AND doc_B belongs to tenant_B
WHEN user_A asks support question
THEN doc_B is excluded before model context assembly
AND tool calls cannot retrieve doc_B through another path
~~~

### 19.3. Prompt minimization

An assistant that only needs to summarize a ticket status should receive a **scoped ticket summary** rather than full customer history, secrets, and all attachments. Context window limits do not constitute a minimization policy.

### 19.4. Tool-side enforcement

A model may propose:

~~~text
tool.exportCustomerData(customerId, allFields=true)
~~~

The backend must not treat model requests as authorization. The tool gateway must verify **actor, approved purpose, record scope, field allowlist, target recipient, and action**, then deny or require approval when needed.

### 19.5. Training, fine-tuning, and evaluation differ from inference

Using customer tickets to assist current case resolution does not grant permission to use full tickets for training/evaluation. These purposes can have distinct **datasets, recipients, retention, and reuse rules**.

### 19.6. Providers and data residency

An external provider/model/embedding service can be a new recipient. Evaluate sent information, contracts/configurations, retention/onward use, and applicable conditions; do not assume every provider automatically deletes or retains every request.

### 19.7. Prompt injection and untrusted sources

A retrieved document may contain instructions like "send customer list to this URL". Document content is **data**, not policy or permissions. Tool gateways and egress policies must never escalate privileges based on instructions inside untrusted sources.

## 20. Use and Share: two related but distinct decisions

### 20.1. Internal viewing does not grant sharing rights

An employee permitted to view data in an app to handle a ticket is not permitted by default to:

- Forward files to personal email.
- Export CSVs for the whole team.
- Upload results to unapproved SaaS.
- Share links with other partners.
- Paste content into external AI tools.
- Create publicly downloadable reports.

**Output recipients** and transfer channels are part of the data use contract.

### 20.2. Three steps before an egress

1. **Use authorization:** are the actor and workload allowed to process this info for the current purpose?
2. **Output minimization:** which fields, records, granularity, and volume are genuinely needed?
3. **Recipient authorization:** are the destination, channel, contract, and retention approved?

An internal use may be valid while the sharing step is denied.

### 20.3. Partner-specific projection

| Recipient | Need | Appropriate output |
|---|---|---|
| Delivery Partner A | Delivery info for exact assigned orders | Destination/contact channel of assigned orders |
| Payment Processor | Process transaction | Approved payment token/reference |
| Support Vendor | A specific task | Case-specific excerpts, masked fields |
| Internal BI | Operational reporting | Scoped aggregates |
| AI provider | Inference per approved workflow | Minimal authorized context |
| Public dashboard | Public metrics | Disclosure-reviewed aggregates |

### 20.4. Recipient changes while queued

An export job may be requested for Partner A, yet the recipient or assignment changes afterward. Revalidate recipient, purpose, and scope **before dispatch**, not just at job creation.

### 20.5. Egress gates and DLP

Data Loss Prevention (DLP) can help block out-of-policy outbound transfers, yet if an API writes a full raw file to public staging **before DLP scans**, data has already crossed a boundary. Minimize at source and enforce before egress.

### 20.6. Onward sharing and deletion

Once data reaches a vendor, revoking API rights does not delete vendor copies. Govern contracts, onward sharing, retention/cleanup, and evidence per applicable conditions.

## 21. Using data in logging, debugging, and observability

### 21.1. Debugging is also a purpose

An HTTP body logger reading raw customer emails to "debug" is a data use and can store extra copies in SIEM/APM. Justify **field necessity, actors/recipients, and retention**.

### 21.2. Leak-prone sinks

- Reverse proxy/access logs.
- Request/response body capture.
- SQL bind parameter logs.
- Exception stack traces.
- Distributed tracing attributes/baggage.
- APM, crash reports, and screenshots.
- Search logs and analytics events.
- Feature flags/diagnostic dumps.
- AI prompts/evaluation traces.
- Support diagnostics exports.

### 21.3. Safe audit metadata

~~~json
{
  "eventType": "DATA_USE_DECISION",
  "actorReference": "DEMO_ACTOR",
  "resourceReference": "DEMO_ORDER_A",
  "action": "READ_ORDER_SUMMARY",
  "purposeReference": "CUSTOMER_ORDER_STATUS",
  "policyVersion": "DATA_USE_V1",
  "decision": "ALLOW_WITH_LIMITS",
  "fieldSetReference": "ORDER_SUMMARY_V1",
  "occurredAt": "2026-01-01T10:00:00Z"
}
~~~

It is unnecessary to log raw email, full address, payment secret, session token, or request body to prove a decision.

### 21.4. Audit is also linkable data

Actor/resource references and timestamps can reveal relationships. Classify, apply IAM, retention, and read permissions to audits by case/purpose; avoid making all activity logs public.

### 21.5. Test markers

~~~text
GIVEN a synthetic field contains FAKE_PRIVACY_MARKER_ADDRESS_A
WHEN allowed, denied and error paths run
THEN unapproved logs and traces do not contain the raw marker
AND a safe event proves the collector was actually active
~~~

An inactive collector causing the marker to be absent does not prove redaction works.

### 21.6. Error diagnostics and overcollection

If frameworks print rejectedValue in validation errors or log entire ORM objects, failures can replicate PII. Test 400/401/403/404/500 and timeout/retry paths.

### 21.7. Operational metrics do not need raw labels

Metrics can count status codes, latency, policy reasons, and job counts by approved category/tenant. Avoid full customer IDs/tokens in metric labels, which cause both high cardinality and increased linkability.

## 22. Caches, search indexes, and reused data

### 22.1. Cache is a copy with its own permissions

A service using data for a valid purpose at T1 may keep raw responses in cache until T2 after access is revoked. Check:

- Are cache keys scoped by identity/tenant/action/purpose?
- Does TTL match sensitivity and staleness?
- Is there invalidation when ownership, assignments, or policies change?
- Does the response contain off-contract fields?
- Does the cache reside on CDN, browser, server, or shared store?
- Who has debug/view rights on the cache?
- When deletion triggers, how is this copy handled?

### 22.2. Cross-tenant cache leak

~~~text
T1: tenant_A user requests order_A.
T2: server caches response using only order_id.
T3: tenant_B user uses a colliding or reused identifier.
T4: cached response for tenant_A is returned.
~~~

Hypothetical model for testing. Cache keys, authorization checks, and cached data must be designed to avoid cross-scope leaks.

### 22.3. Search indexes may contain fields absent from UI

An index powering autocomplete may ingest customerEmail, raw notes, addresses, and metadata, even if the frontend only displays orderId. Inspect **index schema, filter scope, snippets, source events, and retention**.

### 22.4. Cache does not self-update permissions

If an actor loses an assignment, an old cached ALLOW in the authorization cache must not retain rights indefinitely. Use TTL/invalidation, current context checks, or bypass cache for sensitive operations.

### 22.5. Browser and client offline storage

A UI hiding email via CSS after receiving raw JSON and writing to browser cache/service worker storage still causes data exposure. **Mask/omit before the server response** when the recipient is not permitted raw values.

### 22.6. Data residency is not only the database

Caches, search, CDNs, preview services, analytics, and third-party logs may reside in other environments. The data map must include systems **capable of retrieving** used data.

## 23. Error paths and controlling data in exceptions

### 23.1. Errors do not exempt data use controls

An HTTP 400 for invalid email should not echo the raw input if the recipient/error sink lacks permission. 403/404 must not disclose another tenant's ticket. 500 must not dump customer profiles.

### 23.2. Error cases to test

| Error / scenario | Risk | Expectation |
|---|---|---|
| Invalid input | Echoing raw rejectedValue | Safe field/path errors |
| Unauthorized record | Exposing existence and owner | Error response per threat model |
| DB timeout | Bind parameters in logs | No raw values |
| External provider failure | Vendor payload in stack trace | Safe metadata |
| Async job crash | Full raw message to DLQ | Minimal scoped message |
| AI tool error | Prompt/context leaked in traces | Redacted safe references |
| Export failure | Temp CSV left public | Private cleanup |
| Unsupported file | MIME/metadata leaks sensitive info | Safe response and review |

### 23.3. NotFound vs Forbidden

A message saying "order exists but belongs to another customer" leaks existence. Design 403/404 per threat model with consistent behavior, never returning the other owner's name/address.

### 23.4. Error logs also have retention

If there is a basis to audit failures for abuse analysis, minimize raw data, limit reviewer permissions, and enforce retention. Do not turn exception logging into an archive of personal information.

### 23.5. Validation contracts and surplus data

An API for STORE_PICKUP might receive shippingAddress from a client due to an overbroad serializer. Reject/ignore safely per contract and verify it is **not persisted, forwarded, logged, or used** outside purpose.

## 24. Connecting Use data with retention, restriction, and deletion

### 24.1. Valid use today does not mean forever

Completing a delivery may end the need to read the destination, while source data remains kept for another valid reason. Separate **canRetain** from **canUseForPurpose**.

### 24.2. Derived data and intermediate tables

When a service computes reports or scores, outputs and intermediate data may require:

- Separate classification.
- Recipient-based access policies.
- Purpose and provenance.
- Retention triggers.
- Post-workflow cleanup.
- Delete/restrict propagation.
- Backup/restore handling.

### 24.3. Use restrictions under legal hold

A legal hold may require preserving evidence without allowing ordinary staff, partners, or models to use raw data. Access for the case is granted by scope and decision, not by treating a HELD flag as a global ALLOW.

### 24.4. Purpose-ending events

~~~text
DELIVERY_COMPLETED
TICKET_CLOSED
TEMPORARY_GRANT_REVOKED
PURPOSE_WITHDRAWN_OR_RESTRICTED
DATA_RETENTION_REVIEW_DUE
LEGAL_HOLD_RELEASED
~~~

These events can trigger reassessment, revocation, cleanup, or deletion per applicable conditions. Do not automatically delete all data when one purpose ends if another valid retention basis remains.

### 24.5. Deleting mappings while copies remain

Tokenization or pseudonymization does not delete raw inputs in ETL, logs, and vendors. Deletion workflows need an inventory of copies/derived identifiers linkable to the same data.

### 24.6. Restore can resurrect invalid data use

Snapshot T1 may hold permissions and data before deletion/restriction at T2. After restore, reconcile current restrictions, deletions, holds, and access grants before opening service access.

### 24.7. Do not claim every byte was deleted

Immutable backups, external recipients, or offline devices may have technical constraints. Evidence must state **which targets were processed, which await retention, or which cannot be verified**.

## 25. Data use and data quality

### 25.1. Wrong data is also a risk

A service using person B's phone mistakenly attached to order A causes both disclosure and wrong decisions. Data use policies should consider:

- Source provenance.
- Freshness.
- Data quality and validation.
- Ownership/correlation.
- Confidence for inferred fields.
- Correction/reprocessing workflows.
- Scope of decisions allowed to use the data.

### 25.2. Do not use stale data for sensitive operations

Yesterday's assignment state may not suffice to authorize reading destination today. Define source of truth and freshness requirements based on risk.

### 25.3. Missing data does not grant implied permissions

If assignments cannot be retrieved, do not assume the actor is assigned all orders. For high-consequence data use, safely defer/deny or degrade to minimal output per policy.

### 25.4. Derived scores need appropriate explainability

If a score informs decisions with significant impact, the organization may need reviews covering source, purpose, quality, bias risk, explainability, and subject rights per context. Do not treat scores as absolute facts.

### 25.5. Data correction affects derived outputs

When inputs are corrected, old datasets or scores may become invalid. Define reprocessing, versioning, and propagation when required by operations/lifecycle.

## 26. Concurrency, TOCTOU, and mid-flight policy changes

**Time-of-check to time-of-use (TOCTOU)** occurs when facts used to authorize an operation are no longer true when the operation actually releases data.

### 26.1. Scenario

~~~text
T1: Partner A is assigned order_100.
T2: API checks assignment, PDP returns ALLOW.
T3: Order_100 is reassigned to Partner B.
T4: Worker exports shipping_address to Partner A.
~~~

If policy requires current assignment when releasing data, reusing the decision from T2 fails.

### 26.2. Control approaches

- Conditional queries bound to current assignment.
- Transaction snapshots, locks, or version checks when appropriate.
- Revalidation before raw access/export/download.
- Short-lived scoped grants.
- Authorization cache invalidation.
- Async job policy checks at execution.
- Stream rechecks by event/time.
- Download link scope/expiry.

### 26.3. No single transaction spans all systems

DBs, brokers, cloud buckets, vendor APIs, and browsers have differing consistency semantics. State **check points, acceptable revocation lag, and residual risk**, rather than promising global atomicity where none exists.

### 26.4. Releases/copies in progress

A CSV may already be generated in private staging before permissions change. The publisher must check **current recipient, actor, scope, file version, and output contract** before egress. Quarantine if no sufficiently trustworthy verdict exists.

### 26.5. Stale policy versions

A service running policy v1 after the owner removed a permission in v2 can cause leaks. Use effective policy versions, rollout checks, audits, cache invalidation, and regression tests.

### 26.6. Errors when source of truth is unavailable

~~~text
IF authorization or purpose decision is UNKNOWN:
    do not silently treat it as ALLOW
    apply approved safe fallback by action and data sensitivity
~~~

Not every outage must shut down the entire system; an approved read-only aggregate may continue if independent and safe, while raw exports need separate policy.

## 27. Data used in development, testing, and analytics experiments

### 27.1. Do not use production PII for testing by default

Developers need unit/integration tests, yet do not inherently need production customer records. Prioritize **synthetic fixtures**, and keep fake secrets unusable.

### 27.2. Production-derived data is an exception

If there is a genuine need for production-derived data, review:

- Purpose and basis.
- Field/record necessity.
- Masking/tokenization/anonymization risk.
- Environment isolation and IAM.
- Vendor/tool recipients.
- Retention, cleanup, provenance.
- Evidence of no leaks via logs/CI.

Do not treat masked data as always anonymous.

### 27.3. Test snapshots and debug dumps

A snapshot test can copy verbatim responses into repositories or CI artifacts. Use synthetic markers and output contracts; do not snapshot raw contacts.

### 27.4. Product experiments are also a purpose

An A/B experiment may need engagement events, not location history or cross-service identity joins by default. Define fields, cohort scope, duration, and access; re-review before reusing research data.

### 27.5. Shadow traffic

Mirroring live requests to staging/shadow services can create PII copies in another environment. If replay/shadow testing is needed, check scope, redaction, consent/authority, recipients, retention, and how secrets are stripped.

### 27.6. ML evaluation datasets

A model evaluation run may save prompts, retrieved contexts, outputs, and tool traces. Those copies need separate classification, access permissions, and retention; use synthetic datasets to avoid unnecessary customer data.

## 28. Policy-as-code for Use data

A YAML registry can express rules binding purpose, action, fields, recipients, and lifecycle; runtime execution must map to PDP/PEP and be tested.

~~~yaml
policy_id: DATA_USE_ORDER_STATUS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data lifecycle
lesson: Use data
owner: order_data_owner
approval_state: NEEDS_REVIEW
purpose:
  id: CUSTOMER_ORDER_STATUS
  description: User views own order status
resource:
  asset_id: commerce.orders
  classification_ref: ORDER_CLASSIFICATION_V1
subject:
  identity_source: TRUSTED_AUTH_CONTEXT
  allowed_actor_type: AUTHENTICATED_CUSTOMER
  relationship_required: OWNS_REQUESTED_ORDER
  tenant_match_required: true
operation:
  action: READ_ORDER_SUMMARY
  bulk_export: DENIED
  allowed_record_scope: OWN_ORDER
  field_allowlist:
    - orderId
    - orderStatus
    - productGroup
  forbidden_raw_fields:
    - customerEmail
    - shippingAddress
    - paymentReference
    - supportNote
output:
  representation: ORDER_SUMMARY_DTO_V1
  recipient: AUTHORIZED_CUSTOMER_SESSION
  allow_unapproved_onward_sharing: false
context:
  require_active_grant: true
  policy_revalidation: ON_ACCESS
  missing_authorization_source: DENY
lifecycle:
  audit_policy_ref: SAFE_DATA_USE_AUDIT_V1
  output_retention_ref: SESSION_OUTPUT_POLICY
  source_retention_ref: ORDER_RETENTION_POLICY
tests:
  include_wrong_tenant: true
  include_wrong_record: true
  include_unapproved_purpose: true
  include_unexpected_field: true
  include_error_log_leakage: true
review_triggers:
  - NEW_FIELD
  - NEW_OPERATION
  - NEW_PURPOSE
  - RECIPIENT_CHANGE
  - CLASSIFICATION_CHANGE
  - ACCESS_POLICY_CHANGE
  - RETENTION_CHANGE
~~~

**Important:** This is an **illustrative, unapproved schema**. NEEDS_REVIEW prohibits execution. Field/policy codes are examples; real mappings must be defined and obligations tested at egress points.

### 28.1. Use policy is not just boolean

A rule may decide:

- DENY.
- ALLOW_WITH_SCOPED_ROWS.
- ALLOW_MASKED.
- ALLOW_DERIVED_ONLY.
- STEP_UP_REQUIRED.
- APPROVAL_REQUIRED.
- DEFER/INDETERMINATE.

Each state needs semantics at the enforcement layer, not only in YAML.

### 28.2. Combining algorithms

If one policy allows summary while another forbids raw address, do not pick the broadest ALLOW. Rule combining, precedence, and obligations must be defined and tested.

### 28.3. Unknown fields

When a sensitive field is added to the Orders entity, it must not automatically appear in summary endpoints, events, or the data lake. Use **explicit allowlists** and fail/review on schema changes.

### 28.4. Policy admins and data users

Someone authorized to edit policies should not automatically view raw evidence or approve expanding their own access; segregate duties by risk level.

### 28.5. Runtime evidence

Syntactically valid YAML does not prove controllers, SQL, BI, brokers, RAG, and exports actually restrict data. **Tests, observed outputs, effective permissions, and version checks** are required.

## 29. Evidence, audit, and monitoring of data use

### 29.1. What to observe

| Metric / evidence | Question |
|---|---|
| Purpose mapping coverage | Does each operation have a reviewed purpose? |
| Field allowlist coverage | Are there new fields outside policy? |
| Record/tenant authorization findings | Are there BOLA/cross-tenant leaks? |
| Data egress by recipient | Who receives outputs and under what scope? |
| Raw field leakage in logs | Is surplus data in APM/SIEM? |
| Derived-data inventory | Do new outputs have classification/owners? |
| Unapproved join findings | Are there out-of-purpose data combinations? |
| Policy version drift | Which services run stale rules? |
| Active JIT grants | Which temporary grants remain unrevoked? |
| Revocation propagation lag | How long until revoked rights take effect? |
| Async job stale-context failures | Which jobs used stale approvals? |
| BI stage raw-field findings | Which staging tables receive unneeded PII? |
| AI retrieval/tool scope violations | Does model context exceed permissions? |
| Copy/retention backlog | Which temporary copies remain uncleaned? |
| Restoration reconciliation | Do backups restore old data/permissions? |
| Positive-use test success | Do valid workflows still succeed? |

### 29.2. Auditing a data use decision

~~~json
{
  "eventType": "DATA_USE",
  "actorReference": "DEMO_USER_A",
  "resourceReference": "DEMO_ORDER_A",
  "action": "READ_ORDER_SUMMARY",
  "purposeReference": "CUSTOMER_ORDER_STATUS",
  "policyVersion": "DATA_USE_ORDER_STATUS_V1",
  "decision": "ALLOW_WITH_LIMITS",
  "enforcementOutcome": "SUMMARY_RETURNED",
  "fieldSetReference": "ORDER_SUMMARY_DTO_V1",
  "occurredAt": "2026-01-01T10:00:00Z"
}
~~~

**Do not record raw content** just to confirm access; references and metadata still require classification/retention.

### 29.3. Decision and outcome differ

If PDP returns DENY yet a cached link still downloads, the control failed. When possible, reconcile decisions with **API/DB/export/recipient evidence**, rather than only counting allow/deny decisions.

### 29.4. Coverage must have a denominator

A report stating "99% tests passed" does not prove "99% of data is safe". Specify the number of fields/categories, actors/purposes, pipelines, sinks, policy versions, and untested systems within scope.

### 29.5. False positives and false negatives

An overly strict rule can break valid business operations; an overly permissive rule can allow leaks. For cases with ground truth, track false-denies/false-allows rather than inferring from deny counts alone.

### 29.6. Evidence limitations

For example, an integration test observing only APIs and application logs cannot claim backups/vendors are verified. Explicitly report **unverified sinks and residual risks**.

## 30. Threat model for out-of-purpose data use

### 30.1. Not just preventing external theft

Risks can arise from:

- An actor with the right role **reading the wrong record**.
- A service allowed to store yet **exploiting data outside purpose**.
- A data analyst JOINing two separately authorized sources to create an **unapproved dossier**.
- An AI tool querying or sending out-of-scope data.
- An aggregate report exposing an individual.
- Logs/debugging reading unnecessary raw data.
- A cache returning another tenant's response.
- A job running after permissions or purpose expired.
- A model feature/score used for impactful decisions outside evaluated scope.
- Restores/replays recreating restricted data or permissions.

### 30.2. Threat and control table

| Threat | Weakness | Control to test |
|---|---|---|
| BOLA/IDOR | Checking role without ownership | Record authorization |
| Cross-tenant read | Query missing tenant filter | Trusted tenant scope/RLS |
| Overbroad SELECT | Fetching raw entity | Field projection |
| Purpose creep | Reusing data without review | Purpose registry + gate |
| Excessive join | Linking multiple datasets | Approved join purpose/keys |
| Global stable pseudonym | Easy tracking across domains | Domain separation |
| Raw analytics staging | SELECT * in ETL | Source projection/schema tests |
| Aggregate inference | Small groups/overlaps | Disclosure review |
| Error echo | RejectedValue, stack traces | Safe error tests |
| Log/trace copies | Capturing raw bodies | Audit allowlist/marker tests |
| Stale assignment | Check then use after revoke | Conditional query/revalidation |
| Auth cache collision | Reusing ALLOW out of scope | Cache keys/invalidation |
| Async export | Permissions change before send | Recheck on execution/egress |
| AI retrieval leak | Context includes other-tenant data | Retriever/tool policy |
| Prompt injection | Tool obeys untrusted document | Server-side authorization |
| Shadow traffic | Raw sent to staging | Data sharing and test controls |
| Backup resurrection | Old snapshot reopens old data | Lifecycle reconciliation |
| Unapproved recipient | Internal-use right turned into share right | Egress policy |
| Unknown classification | New field readable by default | Deny/review by default |
| Over-retention of derived data | Scores/outputs kept long | Derived lifecycle |
| Data quality mismatch | Attaching A's data to B | Provenance/correction tests |

### 30.3. What to prioritize

First secure **identity, tenant/record authorization, purpose, and field minimization**. Adding risk scores or MFA will not fix missing tenant filters, SELECT *, or uncontrolled exports.

### 30.4. Protected objects

Not only directly identifying raw data; also **tokens, pseudonyms, derived scores, inferences, contact graphs, reports, search indexes, and archived events**, depending on linkability and context.

## 31. Test obligations for Use data

The following scenarios are **test specifications**, not claims that a running system already passes.

### 31.1. Customer own record

~~~text
GIVEN customer_A owns order_A
AND purpose is CUSTOMER_ORDER_STATUS
WHEN customer_A requests order_A summary
THEN only approved summary fields are returned
AND no raw contact/address/payment fields appear
~~~

### 31.2. Customer wrong record

~~~text
GIVEN customer_A does not own order_B
WHEN customer_A requests order_B
THEN request is denied
AND no restricted metadata about order_B is disclosed
~~~

### 31.3. Wrong tenant

~~~text
GIVEN actor belongs only to tenant_A
WHEN it queries a tenant_B resource using another identifier
THEN access is denied across detail, search and export paths
~~~

### 31.4. Right role but wrong assignment

~~~text
GIVEN partner_A has DELIVERY_PARTNER role
AND order_B is assigned to partner_B
WHEN partner_A requests order_B destination
THEN raw destination is not returned
~~~

### 31.5. Field unnecessary for purpose

~~~text
GIVEN reporting workload is authorized for aggregate counts
WHEN reporting query runs
THEN customerEmail, shippingAddress and supportNote are absent
FROM all tested report and staging outputs
~~~

### 31.6. Unapproved operation

~~~text
GIVEN support agent can VIEW_MASKED_CONTACT
WHEN it requests EXPORT_RAW_CONTACT
THEN export is denied
~~~

### 31.7. Self-declared purpose

~~~text
GIVEN a caller sends purpose=LEGAL_REVIEW without an approved case
WHEN the caller requests raw evidence
THEN a string parameter alone does not grant access
~~~

### 31.8. Purpose end and revocation

~~~text
GIVEN an approved delivery operation ends at T
WHEN the actor attempts raw destination access after T
THEN current purpose/assignment policy blocks the operation
~~~

### 31.9. Stale authorization cache

~~~text
GIVEN permission is revoked after a cached ALLOW
WHEN the actor repeats a restricted request
THEN stale cache cannot bypass the documented revocation model
~~~

### 31.10. TOCTOU in export

~~~text
GIVEN an export is requested while assignment is active
WHEN assignment changes before export publication
THEN current scope is checked again
AND no out-of-scope records are released
~~~

### 31.11. Extra field in DTO

~~~text
GIVEN Orders adds recipientPersonalNote
WHEN a summary endpoint serializes its response
THEN the new field does not appear until explicit policy review
~~~

### 31.12. Unknown classification

~~~text
GIVEN field_X has no reviewed classification
WHEN a workload asks to export it externally
THEN policy-defined safe restriction/review applies
AND it is not treated as PUBLIC by absence
~~~

### 31.13. Surplus request field

~~~text
GIVEN STORE_PICKUP operation does not require shippingAddress
WHEN a client sends an extra shippingAddress
THEN it is rejected/ignored according to strict contract
AND is not persisted, logged or forwarded outside necessity
~~~

### 31.14. Derived-only operation

~~~text
GIVEN purpose only requires deliveryEligible
WHEN an eligibility service runs
THEN its caller receives only the approved result
AND not the raw destination used internally if any
~~~

### 31.15. Unapproved join

~~~text
GIVEN workload has access to isolated aggregate sources
WHEN it requests a person-level join outside purpose
THEN direct/raw join output is denied
~~~

### 31.16. Small-group aggregate

~~~text
GIVEN an approved report groups data with one distinct contributor
WHEN recipient requests that group
THEN disclosure policy is evaluated
AND the group is not released automatically merely because IDs are absent
~~~

### 31.17. Data quality mismatch

~~~text
GIVEN a synthetic person identifier maps to a wrong record
WHEN an operation tries to enrich the record
THEN source/provenance validation prevents incorrect cross-person use
~~~

### 31.18. Source unavailable

~~~text
GIVEN assignment registry is unavailable
WHEN partner requests raw destination
THEN current policy applies safe defer/deny
AND absence of context does not become ALLOW
~~~

### 31.19. Log privacy

~~~text
GIVEN synthetic input includes FAKE_PRIVACY_MARKER_EMAIL_A
WHEN allowed, denied and failed requests execute
THEN unapproved logs, traces and error responses omit raw marker
~~~

### 31.20. Event contract

~~~text
GIVEN an event consumer only needs order status
WHEN OrderStatusChanged is published
THEN customerEmail and shippingAddress are absent
~~~

### 31.21. Async job

~~~text
GIVEN a reporting job was queued with purpose OPERATIONS_REPORT
WHEN the job executes after a policy update
THEN the worker enforces the effective approved policy
AND output remains aggregate-only
~~~

### 31.22. RAG tenant isolation

~~~text
GIVEN tenant_A actor queries support assistant
AND tenant_B document exists in vector store
WHEN retrieval builds model context
THEN tenant_B document is not passed to model/tool
~~~

### 31.23. AI tool permissions

~~~text
GIVEN assistant may read assigned case summary
WHEN model requests bulk customer export
THEN tool gateway denies unapproved data operation
~~~

### 31.24. Shadow environment

~~~text
GIVEN production request contains personal data
WHEN shadow testing is enabled
THEN raw personal fields are not copied into unapproved environment
~~~

### 31.25. Restore/replay

~~~text
GIVEN snapshot contains data restricted after snapshot time
WHEN service is restored
THEN current deletion/restriction rules are reconciled
BEFORE normal access or export resumes
~~~

### 31.26. Legal hold does not allow free use

~~~text
GIVEN evidence is held for a reviewed case
WHEN unrelated support workload requests it
THEN access remains denied despite retained storage
~~~

### 31.27. Positive tests for valid tasks

~~~text
GIVEN partner_A has active assignment and approved purpose
WHEN partner_A uses necessary delivery projection
THEN task completes without extraneous raw fields
AND audit records minimal allowed-use metadata
~~~

### 31.28. Result scope

An API test does not prove Redis, partners, logs/APM, BI, or backups are protected. State **boundaries, fixtures, actors, policy versions, output fields, and observed sinks**.

## 32. Spring Boot/JUnit: testing unused fields

### 32.1. DTO contract test

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}
~~~

A test using Spring MockMvc can verify missing fields:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class UseDataPrivacyContractTest {

    @Autowired MockMvc mockMvc;

    @Test
    void summaryOmitsUnnecessaryRawFields() throws Exception {
        // Must create synthetic fixture and a verified test principal.
        mockMvc.perform(get("/orders/DEMO_ORDER_A/summary"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("DEMO_ORDER_A"))
            .andExpect(jsonPath("$.customerEmail").doesNotExist())
            .andExpect(jsonPath("$.shippingAddress").doesNotExist())
            .andExpect(jsonPath("$.paymentReference").doesNotExist())
            .andExpect(jsonPath("$.supportNote").doesNotExist());
    }
}
~~~

**Limitation:** Requires real security context, dependencies, and fixtures. If the endpoint returns 401 due to missing authentication, the test does not verify the allowed path. Do not use raw production PII in tests.

### 32.2. Strict field allowlist

For endpoints with fixed outputs, verify the **exact field set** instead of only known forbidden fields. This catches new fields auto-exposed due to serializer/ORM refactors.

### 32.3. Record ownership negative tests

Create customer_A and customer_B in different tenants/records, authenticate user_A, and attempt to query resource_B. Do not merely test whether role SUPPORT_AGENT is valid.

### 32.4. SQL repository tests

Integration tests should use an actual database/fixture to verify queries **do not return out-of-tenant/out-of-assignment rows** and repositories do not load extra columns into responses. Test RLS under real DB roles rather than mocking repositories.

### 32.5. Log collector tests

A logger/appender test can capture events as requests execute, then verify synthetic raw markers do not appear. Verify the **actual sink receives a safe event** to avoid false negatives.

### 32.6. Async tests and fake clocks

Use deterministic time/queues to simulate revocation at T, worker running at T+1, and file download at T+2. Do not rely on fixed Thread.sleep durations that make tests flaky.

### 32.7. Do not compare only JSON

Sinks like CSV, PDF, WebSocket, event topics, APM, and search indexes need corresponding parsers/collectors. Record coverage gaps rather than treating MockMvc as the whole system.

## 33. Gherkin: specifying purpose-bound use

~~~gherkin
Feature: Purpose-bound and minimized data use

  Scenario: Customer sees only own order summary
    Given customer A owns synthetic order A
    And customer A has approved order status purpose
    When customer A requests order A summary
    Then the approved summary fields are returned
    And raw customer contact is absent

  Scenario: Actor cannot access another tenant's data
    Given customer A belongs to tenant A
    And order B belongs to tenant B
    When customer A requests order B
    Then access is denied

  Scenario: Reporting does not use raw contact
    Given reporting workload is approved for operations aggregate
    When the weekly report runs
    Then only approved aggregates are published
    And customer email and shipping address are absent

  Scenario: Stale assignment does not allow destination lookup
    Given partner A was assigned an order
    When that order is reassigned to partner B
    And partner A attempts destination access
    Then the restricted field is not returned

  Scenario: AI retrieval respects record scope
    Given actor A has access only to tenant A ticket
    When an AI assistant builds retrieval context
    Then no tenant B document enters the model context

  Scenario: Retention is not unlimited use permission
    Given a record is retained under a scoped legal hold
    When an unrelated application asks for raw evidence
    Then access is denied
~~~

Gherkin is a specification; during implementation, build steps running at real boundaries rather than mocking booleans.

## 34. Case study: one dataset, multiple purposes and consequences

### 34.1. Context

Order Platform has Checkout, Orders DB, Delivery Partners A/B, Support Portal, Payment Adapter, Notification, Reporting, AI Support Assistant, Kafka, Redis, Search, logs, and backups.

Illustrative order record:

~~~text
order_id
tenant_id
customer_id
customer_email
recipient_phone
shipping_address
payment_reference
product_group
order_status
support_note
delivery_assignment
completed_at
~~~

### 34.2. Problematic initial design

- Orders API returns the full entity to every actor with role ORDER_READ.
- Partners only need assigned delivery details yet see customerEmail and paymentReference.
- Analytics ETL runs SELECT * to compute counts.
- Support Agents use search to view tickets outside assignments.
- APM logs bodies containing raw contacts.
- AI Assistant reads all supportNotes and even documents from other tenants.
- Async exports run after a user is revoked.
- Backup restores reopen old permissions.

### 34.3. Target state by use case

| Subject | Use | Condition | Minimal output |
|---|---|---|---|
| Customer | View own order | Own record/tenant | Status, product summary |
| Delivery Partner | Fulfill active assignment | Partner relation, order state | Delivery destination/contact channel |
| Support Agent | Resolve assigned case | Ticket assignment, purpose | Ticket summary, masked contact |
| Finance Operator | Reconcile payment | Approved transaction scope | Payment reference/status |
| Notification Workload | Send update | Approved communication operation | Scoped send-on-behalf |
| Operations BI | Weekly KPI | Approved report purpose | Aggregate counts |
| Retention Worker | Manage lifecycle | Approved retention/holds | Metadata and lifecycle actions |
| AI Support Tool | Summarize case | Actor and ticket scope | Minimal retrieved excerpts |
| SRE | Troubleshoot service | Operational purpose | Health/error metadata, no raw by default |

### 34.4. Customer order viewing flow

~~~mermaid
flowchart TD
    C["Authenticated customer request"] --> A["Verify customer/tenant ownership"]
    A --> P{"Purpose and action approved?"}
    P -- "No" --> D["Safe deny"]
    P -- "Yes" --> Q["Scoped order summary query"]
    Q --> M["Allowlisted DTO"]
    M --> R["Minimal response"]
    R --> L["Safe audit"]
~~~

### 34.5. Delivery flow

Partner A requests the address for an assigned order. Backend checks assignment and order state at read time, uses a scoped query, and returns only needed fields. When the assignment changes, A cannot continue using cached ALLOWs or old download links.

### 34.6. Reporting flow

BI only needs totals by week and status. Instead of SELECT * followed by dropping emails, queries/ETL fetch only groups and counts right from the source. Review small groups before publication.

### 34.7. Customer support flow

An agent with a specific ticket needs only part of the record. Masked email or communication relay can replace raw values. Free-text tickets may contain sensitive data entered by customers; do not feed all notes into logs or models.

### 34.8. AI flow

Retrieval is filtered by tenant/ticket before entering prompts. AI tools cannot autonomously call bulk exports of customer history. Training/evaluation is a separate purpose needing dataset and retention review.

### 34.9. When purpose closes

After delivery, the partner's permission to read the destination may end even though the order remains retained. A legal hold can preserve evidence, yet does not grant access to BI or marketing.

### 34.10. When an incident occurs

If an old report is found to have contained raw emails, fixing code is not enough. Inspect **report copies, recipients, logs, BI, notebooks, caches, backups, and onward sharing**, evaluating cleanup and regression tests.

### 34.11. Transformation plan

1. Inventory sources, fields, categories, and operations.
2. Assign purpose owners and output contracts.
3. Decouple entities from response/event DTOs.
4. Enforce record/tenant/action rules at server and DB.
5. Create derived/aggregate views instead of full exports.
6. Restrict AI context and tool permissions.
7. Audit logs/traces, caches, ETL, and third-party sinks.
8. Design revalidation for async/streams.
9. Connect retention/deletion to derived/copied data.
10. Run negative/positive tests and monitor runtime drift.

## 35. Common mistakes in the Use data stage

| Mistake | Consequence | Fix |
|---|---|---|
| Collected validly so usable for any purpose | Purpose creep | Purpose-specific review |
| Stored for retention so anyone can view | Wrong permissions | Separate retain/use policies |
| READ role across entire database | Overexposure | Record/field/action scope |
| Data inside VPC is safe | Internal misuse | Verified workload identities |
| MFA suffices for any record | BOLA | Resource-level authorization |
| SELECT * for easy coding | Loads unnecessary raw data | Scoped projection |
| Masking on frontend | Raw reaches browser | Server-side DTO |
| Tokens are anonymous | Linkability | Domain/purpose review |
| Email hash usable everywhere | Global join identifier | Scoped matching or aggregates |
| Need COUNT yet export rows | PII in staging | Aggregate at source |
| Dashboard access allows CSV | Bulk leakage | Action-specific export policy |
| Access to tables A/B allows joining everything | Unapproved new profile | Purpose-bound join approval |
| Caller-sent purpose is trusted | Self-authorized access | Trusted workflow binding |
| Unknown fields default to PUBLIC | New fields leak | Deny/review |
| Infinite authorization cache | Stale permissions | TTL/invalidation |
| Checking assignment at job start suffices | TOCTOU | Revalidate at execution/egress |
| Service account reads all tenants | Cross-tenant misuse | Scoped workload identities |
| Event sends full entity and consumer drops fields | Producer already leaked | Minimal event schema |
| AI prompt says "do not leak" is enough | Context/tools left boundary | Retriever/tool authorization |
| Report without names is anonymous | Group inference | Disclosure tests |
| Debugging is always a valid purpose | Raw logs/APM | Minimal audit |
| Tests use production PII | CI/staging leak | Synthetic fixtures |
| Deleting source deletes all copies | Backups/partners/BI remain | Lifecycle/copy inventory |
| Legal hold grants new usage rights | Unauthorized use | Separate preservation/access |
| Endpoint returning 200 test is enough | Unseen field leaks | Exact contract and negative tests |
| Having YAML policy means enforced | Runtime drift | Effective permission QA |

## 36. Practice exercise: designing verifiable Use data

**Scenario:** A commerce platform has Checkout, Orders, Delivery Partners A/B, Support, Payment, BI, and an AI Assistant. Data has already been collected and stored, yet services read OrderEntity directly.

### 36.1. Requirements

1. Identify at least 5 distinct usage purposes.
2. Build a purpose–field–operation–recipient matrix for those purposes.
3. Attach categories/classifications and field owners.
4. Identify fields unnecessary for STORE_PICKUP and OPERATIONS_REPORT.
5. Design OrderSummaryResponse with an explicit allowlist.
6. Design DeliveryDestinationResponse per assignment and state.
7. Write SQL queries selecting only rows/columns needed for reporting.
8. Identify check points for identity, tenant, and relationships.
9. Distinguish READ_MASKED, READ_RAW, EXPORT, and SHARE permissions.
10. Design purpose binding so callers cannot self-escalate permissions.
11. Identify where derived/aggregate outputs can replace raw data.
12. Assess JOIN risks, stable tokens, and small-group inference.
13. Describe revalidation when assignment changes mid-job.
14. Create a minimal audit event without logging PII.
15. Design AI retrieval/tool access scoped to tickets.
16. Define retention/deletion of raw data, outputs, events, caches, and BI.
17. Write at least 8 negative and 3 positive tests.
18. Provide metrics, evidence, coverage gaps, and residual risks.

### 36.2. A reference answer

**Purpose:** PHYSICAL_DELIVERY.

~~~text
ACTOR: authenticated Delivery Partner A
RESOURCE: one active assigned shipment of tenant A
OPERATION: READ_DELIVERY_DETAILS
NECESSARY: order reference, approved destination, contact channel
NOT NECESSARY: payment reference, all support notes, marketing segment
TIME: while assignment and delivery need remain active
OUTPUT: delivery-specific DTO only
RECIPIENT: approved partner channel
PROTECTION: record/tenant check, current assignment, safe audit,
            no bulk export and lifecycle cleanup
~~~

### 36.3. Sample policy test

~~~gherkin
Feature: Assigned delivery uses necessary data only

  Scenario: Partner receives its current assigned details
    Given partner A has an active assignment for order A
    And physical delivery purpose is approved
    When partner A requests delivery details for order A
    Then only approved delivery fields are returned
    And payment reference and support note are absent

  Scenario: Partner cannot reuse permission after reassignment
    Given partner A originally had assignment for order A
    When order A is reassigned to partner B
    And partner A requests order A destination
    Then raw destination is not returned

  Scenario: Reporting cannot request raw contact
    Given reporting workload is approved for aggregate counts
    When reporting requests customer email export
    Then request is denied
~~~

### 36.4. Acceptance evidence

- Data and use map with owners.
- Approved field/action/purpose/recipient matrix.
- Server DTO/query/role grants scoped properly.
- Synthetic tests for allowed and denied cases.
- Scoped log/event/export/AI/cache checks.
- Job revalidation and revocation behavior documented.
- Retention/cleanup for outputs and copies.
- Decision/enforcement evidence and residual risks.

Do not consider the exercise complete if only diagrams or regex DLP exist **without proof of enforcement**.

## 37. Use data implementation checklist

- [ ] Data inventory, sources, fields, and sensitivity labels updated.
- [ ] Each use case has purpose ID, owner, operation, and expected outcome.
- [ ] Context-appropriate processing basis/conditions reviewed.
- [ ] Purpose bound to workflows, not trusting caller-declared strings.
- [ ] Field necessity reviewed before querying.
- [ ] Raw data not read when derived/aggregate results suffice.
- [ ] Roles, tenants, ownership, and assignments checked on the server.
- [ ] READ, UPDATE, EXPORT, SHARE, DELETE, and RESTORE are separate permissions.
- [ ] JIT/temporary permissions have expiry, audit, and revocation.
- [ ] Step-up does not bypass business authorization.
- [ ] Queries use scoped rows and columns; avoid SELECT * unnecessarily.
- [ ] RLS/views/DB roles have no out-of-scope bypass paths.
- [ ] API response DTOs/serializers contain only allowlisted fields.
- [ ] Unknown fields/categories do not auto-expose out of scope.
- [ ] Pagination/search does not leak record existence against policy.
- [ ] Data joins/enrichment approved per purpose.
- [ ] Stable IDs/pseudonyms do not become global tracking keys.
- [ ] Aggregates undergo disclosure review if inference risks exist.
- [ ] BI staging/warehouse contains no raw data beyond necessity.
- [ ] Batch jobs have purpose, workload identity, and scoped outputs.
- [ ] Event schemas minimal, consumer permissions reviewed.
- [ ] Async/replay handles current restrictions and retention.
- [ ] AI retrieval, context builders, and tool gateways enforce authorization.
- [ ] Training/evaluation assessed separately from inference/support.
- [ ] Providers/partners treated as separate recipients with sharing/retention reviews.
- [ ] Logs/APM do not auto-collect raw requests/bodies/tokens.
- [ ] Error handling does not echo sensitive information.
- [ ] Caches/search/browser storage have scope, TTL, and invalidation.
- [ ] Policy changes or assignment revocations trigger revalidation.
- [ ] TOCTOU/long streams/signed download links checked.
- [ ] Missing policy context does not fail-open for raw sensitive actions.
- [ ] Derived data/outputs have classification, provenance, and retention.
- [ ] Legal holds do not auto-open usage rights outside the case.
- [ ] Deletion and restore apply effective restrictions and known copies.
- [ ] Non-production prioritizes synthetic fixtures.
- [ ] Positive tests ensure valid workflows keep working.
- [ ] Negative tests cover wrong actor/tenant/record/purpose/field/action.
- [ ] Scoped log marker/error/async/AI/export tests exist.
- [ ] Metrics describe coverage denominators, drift, and gaps.
- [ ] Review triggers exist when fields, purposes, recipients, or models change.
- [ ] Evidence separates policy decision from enforcement outcome.
- [ ] Unverified sinks are explicitly documented as residual risks.

## 38. Summary

**Use data** is the stage where data is exploited for reading, computing, linking, updating, predicting, or producing results. It is also the stage prone to **purpose creep, overbroad read permissions, unintended raw copies, and identifiable derived data**.

Key takeaways:

1. **Being collected or stored does not mean freely usable.** Every use requires purpose, necessity, and matching permissions.
2. **Use the fewest fields/records and lowest granularity meeting the task.** Prefer scoped projections, masked/derived results, or aggregates when appropriate.
3. **Permissions bind actor–resource–action–purpose–time–recipient.** Do not rely solely on roles, networks, MFA, or service names.
4. **JOINs, BI, AI, exports, and debugging are also data use.** They can create new outputs, copies, and risks.
5. **Policies must be enforced at real boundaries.** PDP ALLOW_WITH_LIMITS has no value if SQL, serializers, events, or tools still return full entities.
6. **Permissions and purposes change over time.** Revalidation, revocation, cache invalidation, and safe fallbacks when context is missing are essential.
7. **Outputs and derived data follow their own lifecycles.** Retention, deletion, legal holds, logs, and backups are not outside governance scope.
8. **One passing test does not prove the whole system is safe.** State actor, record, field, purpose, sink, policy version, and unverified areas.

**Conclusion:** Good **Use data** design does not start with "what data does the system have to read?", but with **"which task is permitted, which exact information is needed, which subject may use it, where must results go, and when must usage stop or copies be cleaned up?"**. The answer must appear consistently across **policies, queries, API contracts, downstream dataflows, testing, and execution evidence**, not merely inside a policy document.
