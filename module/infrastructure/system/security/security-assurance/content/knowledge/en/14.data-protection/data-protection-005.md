# Data Minimization – Minimizing Data in Design and Security Assurance

## Learning Objectives

After this lesson, you will be able to:

- Explain **data minimization** and distinguish it from purpose limitation, retention, masking, pseudonymization, anonymization, access control, and encryption.
- Define **explicit processing purposes** and justify why each data field, record set, granularity, timeframe, and replication point is necessary.
- Identify over-collected or over-propagated data across forms, APIs, databases, message queues, logs/traces, analytics, exports, backups, and third-party integrations.
- Design **verifiable security controls** for Java/Spring Boot, DTO separation, query scoping, log contents, and asynchronous messages.
- Assess risks of improper minimization: secret leakage, cross-tenant boundary breaches, expanded blast radius, purpose misuse, or accidental deletion of still-needed information.
- Build an **evidence chain** from security objectives and risk scenarios to requirements, control implementation, tests, runtime evidence, findings, and remediation/retests.
- Sustain data minimization through schema changes, new feature rollouts, operational data usage, audits, and the continuous development lifecycle.

## 1. What Is Data Minimization?

**Data minimization** is the principle and practice of **limiting data collected, generated, used, accessed, shared, and retained to what is adequate, relevant, and necessary for a defined processing purpose**. Minimization does not mean blindly picking the fewest fields at all costs; what matters is being able to **justify and verify the need for using the data**.

Example: A customer checks delivery status. The support API only needs to identify the **authorized order** and return status and update timestamp. If the API pulls payment card numbers, full billing addresses, access history, and phone numbers and forwards them to the support app, that may represent **excess data** for status lookup.

In the **SECURITY_SECURITY_ASSURANCE** module, the inquiry does not stop at "we follow minimization." We must evaluate **with evidence** that the system satisfies security objectives by linking:
**risk assessment -> data requirements -> security controls -> tests -> audit/evidence -> findings -> remediation and retest**. An architecture doc stating "only necessary data is used" does not prove live production responses, queue messages, or logs comply.

### Minimizing Across Multiple Dimensions

| Dimension to Reduce | Right Question | Example |
| --- | --- | --- |
| **Attributes/fields** | Is every single one of these fields needed? | API returns `orderId` and `status` only, omitting phone number |
| **Record count** | Are all customers needed or just the relevant subset? | Query one authorized order instead of exporting the whole table |
| **Granularity** | Can aggregated/bucketed values replace raw data? | Daily statistics instead of individual transactions |
| **Precision** | How precise do timestamps/addresses need to be? | Birth month instead of full date of birth if only age bracket is needed |
| **Frequency** | Must every request resend data or only when needed? | Do not attach full profile to every status event |
| **Duration** | How long must data exist at each location? | Delete temporary export files on a dedicated schedule |
| **Copy/recipient count** | Which systems genuinely require a copy? | Avoid copying entire profiles into queues/logs |
| **Accessible subjects** | Which services/personnel must view the data? | Only services with that duty read sensitive fields |
| **Derived data** | Can derived data be re-linked or re-identified? | Embeddings, hashes, feature vectors also require classification |
| **Linkability** | Is a global ID needed across every system? | Use local/purpose-scoped IDs where appropriate |

Because data crosses multiple boundaries, **minimization is not just form UI design**. An app that omits phone numbers from a new form yet writes entire legacy payloads to logs still fails the objective.

## 2. Distinguishing Minimization from Other Data Protection Measures

| Concept | Primary Goal | Relationship to Minimization |
| --- | --- | --- |
| **Purpose limitation** | Use data only for defined, valid purposes within applicable context | Purpose provides the basis to decide which data is genuinely needed |
| **Data minimization** | Reduce types, volume, detail, propagation paths, and processing scope | Must be applied across the entire lifecycle |
| **Retention limitation** | Do not keep data longer than approved conditions/purposes/obligations | Addresses the **time** dimension; does not replace reducing collection |
| **Encryption** | Protect data confidentiality at rest or in transit | Encrypted data can still be over-collected data |
| **Access control** | Restrict who can use data and which actions they may take | Does not legitimize unnecessary collection/propagation |
| **Masking/redaction** | Hide/strip sensitive values at an output or copy | Must check origins and whether raw data persists elsewhere |
| **Pseudonymization** | Replace direct identifiers while retaining re-linking capability | Data may remain sensitive and subject to protection obligations |
| **Anonymization** | Render data unidentifiable per practical criteria/capabilities | Requires re-identification risk assessment; renaming fields is not anonymization |
| **Aggregation** | Summarize multiple records into statistics | Can reduce detail, yet small groups or joined data still cause exposure |
| **Data loss prevention** | Detect/prevent data leaving unauthorized boundaries | Aids detection; does not replace deciding whether to collect upfront |
| **Deletion/purge** | Delete when no retention reason remains and conditions are met | Final step; cannot undo harm from having shared excess data |

**Encrypting the entire payload does not make the payload minimal.** If a microservice only needs order status yet receives full customer profiles, TLS only protects transit; data still spreads to an unnecessary recipient.

**Minimization also does not replace authentication/authorization.** An API returning just two fields can still leak information if a tenant A user reads a tenant B order.

### Conditional "Necessity" Principle

Some rarely used data has valid reasons to be kept, such as transaction evidence under applicable obligations, reconciliation data, or security logs for investigation. Never delete or strip fields on a whim if doing so breaks evidence integrity or recoverability. Decisions must weigh **obligations, purpose, risk, and authorized decision-makers**.

This lesson does not prescribe a universal retention period or legal basis across all systems. When applying privacy regulations or sector obligations, consult applicable texts, scopes, and appropriate Legal/Privacy/Compliance specialists.

## 3. Start with Purpose, Not with the Schema

A 35-column `customers` table does not mean every service handling customers needs 35 columns. The right flow starts from **business use case and purpose** to arrive at the minimal dataset.

### Questions to Answer for Each Field

1. **What is the explicit purpose?** E.g., displaying shipping status—not "for future analytics."
2. **Which task uses this field?** Where in processing is it needed? Is it actually used in code?
3. **Without this field, can the task still complete properly?** Is there a lower-data alternative?
4. **Can less detailed data be used?** Age bracket, total value, or boolean flag instead of raw values?
5. **Who needs to view it and for how long?** Backend permission does not mean UI, logs, and vendors all need it.
6. **Where does it come from and how is it updated?** Can it be fetched from a trusted source when truly needed rather than storing an extra copy?
7. **Risk if leaked or corrupted?** Assets, tenants, fraud vectors, sensitivity, combinability.
8. **Are there retention or audit obligations?** Keep only the exact fields/records required for that obligation.
9. **Who confirms the need?** Data Owner, Product Owner, Security, Legal/Privacy depending on scope.
10. **What evidence proves the rule works?** Contracts, queries, tests, schemas, sanitized runtime sampling.

### Purpose-Data Matrix

Suppose customer support has three use cases:

| Data Field | Check Order Status | Verify Delivery Address Change | Approved Fraud Investigation |
| --- | --- | --- | --- |
| `orderId` | Needed | Needed | May be needed |
| `orderStatus` | Needed | May be needed | Scenario-dependent |
| `deliveryAddress` | Not needed just to show status | Needed via proper protection workflow | Only if within investigation scope |
| `customerPhone` | Not needed by default | May be needed for specific delivery channel | Only within approved scope |
| `paymentCardNumber` | Not needed | Not needed | Not by default; requires special justified solution/source |
| `createdAt` | Truncated version may suffice | Workflow-dependent | Per investigative question |
| `internalFraudScore` | Not needed on UI | Not by default | Only authorized personnel/systems and valid purpose |

**"Needed" does not automatically permit sharing:** every field must still pass caller permission checks, specific purpose, and data policies. New purposes or new data require review rather than relying on prior approvals.

### Expected Output

Each field needs a **decision record**: keep, drop, reduce precision, compute elsewhere, restrict to authorized access only, or evaluate further. Record rationale and accountable parties, avoiding decisions driven solely by "this field might come in handy."

## 4. Data Inventory and Data Flow: Finding Replicated Data

To minimize, you must first know where data resides and **where it travels**. Looking only at the primary database commonly misses logs, tracing, caches, event buses, data lakes, backups, file exports, and integrations.

### DFD for "View Order Status" Use Case

~~~mermaid
flowchart TD
    U["Tenant A/B User"] --> GW["API Gateway"]
    GW --> API["Spring Boot orders-api"]
    API --> DB[("Orders Database")]
    API --> CACHE[("Status Cache")]
    API --> LOG["Logs / Traces / Metrics"]
    API --> EVENT["Event Bus"]
    EVENT --> ANALYTICS["Analytics / Warehouse"]
    API --> VENDOR["Shipping Partner"]
    DB --> BACKUP[("Backup / Replica")]
    API --> U
~~~

**Mark trust boundaries:** client-API, tenant A-tenant B, app-database, app-partner, production-analytics, production-log collector, live data-backup/DR. For each arrow, ask:

- What is the **actual** payload? Just `orderId/status` or the entire `Customer`?
- What **action** does the recipient take with that field? Is every field justified?
- Do caches/retries/dead-letter queues/replays/backups retain raw originals?
- Do copies have different lifecycles, owners, and permissions than the primary source?
- Is real data used in non-prod or third-party observability tools?
- Is there sufficient evidence about flows in the **currently running production version** rather than only design docs?

### Flow-Level Inventory

| Flow ID | Source -> Destination | Purpose | Needed Data | Excess Data to Inspect |
| --- | --- | --- | --- | --- |
| FLOW-01 | Browser -> orders-api | View status | Order ID from route; identity from valid session | Unnecessary phone/address sent by client |
| FLOW-02 | orders-api -> database | Look up authorized order | ID, tenant/owner, and status | `SELECT *` pulling payment, address, notes |
| FLOW-03 | orders-api -> browser | Return status | ID, status, needed timestamp | Returning full Entity/Customer profile |
| FLOW-04 | orders-api -> logs | Operational tracing | Correlation ID, action, outcome, minimal metadata | JSON bodies, Authorization headers, PII |
| FLOW-05 | orders-api -> analytics | Performance metrics | Events/aggregates needed for approved KPIs | Full addresses and customer profiles |
| FLOW-06 | orders-api -> vendor | Shipping request | Only data required to complete delivery | Purchase history, internal scoring, user tokens |
| FLOW-07 | production -> backup | Policy-driven recovery | Datasets within approved backup scope | Ownerless, unbounded dumps/test copies |

This is a **model template**. When assessing, reconcile code, database queries, message schemas, middleware, storage lifecycles, and **sanitized payloads** from authorized observable live flows.

## 5. Designing for "Minimum Necessary," Not Just "Minimum Technically Possible"

### 5.1. Collect Only When a Defined Need Exists

Do not add extra form fields simply because "we might need them later." If order lookup uses user identity already available from the login session, do not ask them to re-enter email, date of birth, or ID numbers without an independent approved purpose.

**Progressive collection** helps: collect data at the exact moment a task requires it rather than collecting everything at sign-up. However, never use "collect later" to evade purpose/eligibility requirements.

### 5.2. Do Not Copy Data Just to Avoid API Design

A worker needs **job ID, job type, authorized resource, and minimal processing context**. It typically does not need an entire customer profile inside the queue. If additional lookups are needed, evaluate risks from inter-service calls and design valid authorization.

There is no absolute rule between **carrying data in messages** versus **referencing data by ID**. Referencing reduces queue data volume yet introduces availability, consistency, and downstream read-permission demands. Evaluate business goals and risks rather than declaring one pattern universally safe.

### 5.3. Expose Only Data Needed for the Current Role

An API reusing the same Entity for support staff, customers, and admins easily returns excess fields. Designing **separate response DTOs per use case/actor** clarifies data contracts. Still, a DTO with fewer fields must still verify **which records may be viewed**.

### 5.4. Reduce Precision Where Appropriate

If a chart only needs customer counts by broad region, use regions rather than exact street addresses. When measuring daily activity, millisecond timestamps are unnecessary for every record shipped to analytics. Yet precision reduction must be tested so it neither breaks business logic nor introduces bias.

### 5.5. Watch Out for Easily Re-Linkable Data

Replacing email with a consistent hash across all services may still allow **correlating one individual's behavior** and risks guessing attacks without proper safeguards. Pseudonymous IDs shared across logs, analytics, and CRM can also assemble detailed profiles.

Minimization designs must evaluate **join keys, metadata, timestamps, and outlier data**, not only obvious columns like `fullName` and `email`.

## 6. Controlling Data in Java/Spring Boot APIs

A common anti-pattern is letting frameworks deserialize full JSON straight into a JPA entity and then serialize that entity back out. This creates risks of **over-posting/mass assignment**, leaking excess fields, and making data flows hard to audit.

### 6.1. Designing Minimal API Contracts

Use case: An authenticated customer creates a support request regarding an order. Only `orderId`, issue category, and a brief description are needed. Customer identity is read from the **verified security context**, never from a client-supplied `userId`.

Approved request:

~~~json
{
  "orderId": "ORD-132",
  "category": "DELIVERY_DELAY",
  "message": "Order has not been delivered on schedule"
}
~~~

Approved response:

~~~json
{
  "ticketId": "TCK-883",
  "status": "OPEN"
}
~~~

No need to return the entire customer entity, shipping address, tokens, payment methods, or log the payload to complete the task.

### 6.2. DTO Example with Clear Validation and Boundaries

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record NewSupportTicketRequest(
        @NotBlank String orderId,
        @NotBlank String category,
        @NotBlank @Size(max = 2000) String message) {}

public record NewSupportTicketResponse(
        String ticketId,
        String status) {}
~~~

Illustrative controller:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/support/tickets")
public class SupportTicketController {
    private final SupportTicketService tickets;

    public SupportTicketController(SupportTicketService tickets) {
        this.tickets = tickets;
    }

    @PostMapping
    public ResponseEntity<NewSupportTicketResponse> create(
            @Valid @RequestBody NewSupportTicketRequest request,
            Authentication authenticatedActor) {

        // Subject comes from Spring Security-verified Authentication;
        // do not use a client-supplied userId field in the request.
        String actorId = authenticatedActor.getName();
        String ticketId = tickets.createForAuthorizedOrder(
                actorId,
                request.orderId(),
                request.category(),
                request.message());

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new NewSupportTicketResponse(ticketId, "OPEN"));
    }
}
~~~

The example assumes **`SupportTicketService` implements appropriate methods and authorization logic**, Spring Validation is configured, and the endpoint is protected by Spring Security. This code is an **illustrative design snippet**, not a standalone runnable app.

**Strength of DTOs:** The public API contract contains only chosen fields. **Limitation to remember:** a free-text `message` field may still carry personal data or secrets typed voluntarily by users. Manage UI guidance, size limits, access permissions, content handling, and appropriate retention; never assert absolute minimization merely because the DTO has three fields.

### 6.3. Avoiding Mass Assignment and Out-of-Contract Fields

If a client also sends `isAdmin`, `customerPhone`, or `paymentToken`, the application needs an explicit **policy for handling unexpected fields**. DTOs constrain what services actively bind, yet whether requests with extra properties are **silently ignored or rejected** depends on JSON configuration.

In Spring Boot apps using Jackson, one option to **reject unknown properties** is enabling the appropriate feature within a tested scope:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JsonContractConfiguration {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer strictInputFields() {
        return builder -> builder.featuresToEnable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    }
}
~~~

This configuration affects mappers created by the corresponding builder; if an app has custom mappers, diverse clients, or legacy backward-compatible APIs, **verify actual scope** and assess impact. The policy can alternatively use appropriate schema validation; what matters is that **client-supplied fields never silently become privileges or extra persisted data**.

### 6.4. Use Response DTOs; Do Not Serialize Entities

Never return `Customer` or `OrderEntity` directly just because the framework can serialize them to JSON. An Entity may contain:
- Administrative fields like `fraudFlag`, `internalNote`.
- Lazy/eager loaded JPA relationships.
- Addresses, emails, phone numbers, hashed tokens, or technical metadata.
- Future added fields that the API contract never intended to expose.

Response DTOs must enforce a **purpose-based public field allowlist** alongside regression tests guarding against data leakage if the Entity expands.

## 7. Query-Level Minimization: Fetch Only Needed Rows and Columns

Even when API responses are minimal, the backend might **read too much** from the database, loading sensitive data into memory, ORM caches, or debug logs. Minimize data **on the query path** where appropriate.

### 7.1. Comparing Queries

Over-fetching approach:

~~~sql
-- Anti-pattern illustration: fetching all unnecessary columns/rows
SELECT *
FROM orders;
~~~

Closer to the "view one order's status" purpose:

~~~sql
-- tenantId must originate from trusted authorization context.
-- orderId uses parameter binding, never arbitrary SQL concatenation.
SELECT o.id, o.status, o.last_updated_at
FROM orders o
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId;
~~~

**Insufficient to conclude safety:** if `tenantId` comes directly from an unverified client header, this filter can be bypassed logically. Use authenticated identity and policies determining the actor's tenant, and enforce object ownership/role checks as required.

### 7.2. DTO Projections in Spring Data JPA

Assume domain model and repository are defined:

~~~java
public record OrderStatusView(
        String id,
        String status,
        java.time.Instant lastUpdatedAt) {}
~~~

A repository can use a query projection based on explicit mapping:

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface OrderRepository extends JpaRepository<OrderEntity, String> {
    @Query("""
        select new com.example.orders.OrderStatusView(
            o.id, o.status, o.lastUpdatedAt)
        from OrderEntity o
        where o.id = :orderId and o.tenantId = :tenantId
        """)
    Optional<OrderStatusView> findStatusForTenant(
        @Param("orderId") String orderId,
        @Param("tenantId") String tenantId);
}
~~~

Package names, Entities, `status` types, and properties in code are **hypothetical**. Real implementations must synchronize mappings/queries with the JPA model. **Never use this example to let clients dictate `tenantId`**; services calling the repository must run authorization from trusted context.

Projections make read columns transparent; they do not inherently prove row filtering is sufficient, do not protect the entire database across other query paths, and do not replace authorization.

### 7.3. Do Not Confuse "Not Returned" with "Not Processed"

An API may load a large Entity and map it down to a small DTO. This reduces fields sent to clients, yet the backend still touches unnecessary columns. For sensitive data, inspect **data access patterns, query projections, caching, ORM dirty tracking, query logs, and alternate export paths**. Performance optimizations can reinforce minimization, though trade-offs must be evaluated if extra queries broaden privileges or system load.

## 8. Minimization in Messaging, Queues, and Event-Driven Architecture

A message often passes through brokers, retry stores, dead-letter queues (DLQs), consumer logs, and multiple subscribers. Consequently, one sensitive field put into an event can **replicate far wider than intended**.

### 8.1. Anti-Pattern vs. Purpose-Aligned Design

Overly broad event:

~~~json
{
  "eventType": "OrderStatusChanged",
  "order": {
    "id": "ORD-132",
    "status": "SHIPPED",
    "customerName": "Example Customer",
    "customerEmail": "example@invalid.test",
    "phone": "000000",
    "billingAddress": "example only",
    "paymentDetails": "not-for-this-event"
  }
}
~~~

Minimal event for status-update purposes:

~~~json
{
  "eventType": "OrderStatusChanged",
  "eventId": "EVT-923",
  "orderId": "ORD-132",
  "newStatus": "SHIPPED",
  "occurredAt": "2026-11-28T00:00:00Z"
}
~~~

This models **data fields**, not an assertion that every event recipient may see `orderId`. If recipients need tenant/ownership info, design protected context and verify permissions at each trust boundary.

### 8.2. Event Schemas Must Not Mirror Entire Entities

An event schema needs:
- **Business purpose and approved consumers**.
- Field allowlist; sensitivity classification and rationale.
- Versioning and reviews when adding fields.
- Owners and time-to-live for messages, retries, DLQs, and replays.
- Consumer permissions per topic/queue, not just producers.
- Handling for schema evolution, logs, tracing, and analytics copies.
- Evidence from actual data along controlled observable production paths.

Never emit personal data just because **"some consumer might need it."** If a new consumer needs data, review purpose and authorization; consider controlled lookup APIs or dedicated topics/delivery modes.

### 8.3. Message References Also Require Protection

If an event sends only `orderId` for downstream lookup, the consumer's identity must hold permission to **read that specific order**. Never use wildcard service accounts and claim minimization passed because messages are short. Reducing data in queues and authorizing at APIs/databases are **two distinct controls**.

## 9. Logs, Tracing, Metrics, and Operational Support

Observability systems are frequently less strictly controlled copies than source databases, especially when multiple teams view them or SaaS tools are integrated.

### 9.1. What to Keep Out of Logs

- Raw `Authorization` headers, access tokens, refresh tokens, API keys, passwords, session cookies.
- JSON requests/responses containing identifiers, addresses, transaction details, or message bodies unnecessary for investigation.
- Query parameters holding sensitive data; URLs containing tokens.
- Stack traces carrying payloads/SQL parameters or info beyond monitoring needs.
- Full object dumps via `toString()`, ORM logs, debug middleware, and automatic trace attributes.
- Import/export file contents or data piped to AI/analytics for debugging without justification.

Not every log containing `userId` is prohibited; establish **security/traceability purpose**, minimal data, permissions, retention limits, and linkability-reduction measures where suitable.

### 9.2. Purposeful Logging Example

Avoid:

~~~java
// Anti-pattern: object may contain personal data or secrets.
log.info("Create ticket request: {}", request);
~~~

Prefer logging **events and outcomes** with necessary metadata:

~~~java
// traceId must come from a controlled tracing context.
// Do not include message or tokens in the event.
log.info("support_ticket_created traceId={} category={} result={}",
        traceId, validatedCategory, "success");
~~~

In real code, `traceId` and `validatedCategory` must be defined and verified free of unnecessary sensitive data. If `category` is client-supplied, validate/normalize against an approved value set. Never assume a sample log is "secure" merely because `email` is absent from the format string.

### 9.3. Limitations of "Redaction"

Log pipeline redaction is a helpful defense layer, yet:
- Requests may already be written at agents, proxies, queues, or debug files **before** reaching the collector.
- Regex patterns can miss new formats, encoded values, or nested fields.
- Fields non-sensitive individually become sensitive when combined.
- Leaving excess payloads at the source and relying on collector masking is **late-stage protection**.

Prioritize **not logging at the source**; use redaction as an added layer tested against schemas and actual operational paths.

## 10. Data Minimization for Analytics, Machine Learning, and Reporting

Analytics may need data for KPIs, fraud detection, or operations. Goals must state **which data, frequency, granularity, audience, retention, and linking rights**.

### 10.1. From Raw Events to Aggregates

Suppose the product team wants on-time delivery rates by day and region. They may only need:
- Date or time bucket.
- Region at an approved granularity.
- Count of on-time orders / total orders.
- Minimal business filters.

By default, names, phone numbers, exact street addresses, individual payment amounts, or raw historical payloads are unnecessary.

### 10.2. Re-Identification Risk

**Aggregates do not automatically guarantee anonymity.** A summary cell containing a single customer or combined with other data can expose that person's behavior. Controls may include:
- Group size thresholds, region/time bucketing, or suppressing overly small groups.
- Limiting repetitive/overlapping queries on sensitive datasets.
- Pseudonymization with managed keys/mappings and linkability restrictions.
- Re-identification risk assessments using real datasets and threat models.
- Appropriate statistical/privacy-preserving techniques if required, reviewed for utility and risk.

Never declare "we used hashes so data is no longer sensitive," nor promise absolute guarantees merely from seeing an aggregate table.

### 10.3. Derived Data, Embeddings, and Feature Stores

Vector embeddings, feature profiles, scores, or metadata can **retain user traces or enable reverse inference/linking**. Require inventories, classification, purposes, access controls, retention limits, and mechanisms handling deletion requests. Minimization applies equally to **data generated during processing**, not only raw form inputs.

### 10.4. Intentional Sampling

Sampling can reduce observability and analytics volume, yet also risks **dropping critical security events**. For example, audit events for administrative actions may need complete retention per requirements, while high-detail debug traces can be sampled. Separate **business analytics telemetry**, **performance traces**, and **security audit logs** before reducing volume.

## 11. Minimization in Multi-Tenant Systems

A particularly dangerous flaw is **collecting, processing, or returning another tenant's data**. It is both an authorization failure and an expansion of the data population beyond purpose.

### Harm Paths to Check

| Path | Failure Example | Paired Control |
| --- | --- | --- |
| Database query | Query by order ID without tenant filter | Trusted tenant scope, data access policies, query tests |
| API response | DTO returns orders across multiple tenants | Object-level authorization, response contracts |
| Export | Worker builds CSV from entire table instead of approved filter | Verified job ownership and export scope |
| Cache | Cache key uses order ID only, omitting necessary context | Cache isolation, access checks prior to return |
| Queue | Message carries full customer profiles across tenants | Minimal event schemas, producer/consumer policies |
| Logs | One tenant allowed to download another tenant's debug trace | Log segregation/authorization and content minimization |
| Analytics | Aggregate dashboard allows drill-down to unauthorized records | Dataset/row/column scope and query controls |
| Support tooling | Operator sees full profile fields when only status is needed | Role/field-level access and business purpose reviews |

**Minimization does not fix authorization**, and proper authorization does not prove data was minimally collected. Both objectives require independent verification along the same flow.

### Example Risk Scenario

**RISK-DM-01:** A `GET /orders/{orderId}/status` API returns email, address, and payment history via a DTO shared across multiple use cases; a valid client or proxy log can obtain data unnecessary for the feature, amplifying impact if the client/token/log is compromised.

- **Asset:** Customer data and order details.
- **Actor:** Client authorized to view status, or actor accessing logs out of purpose.
- **Trust boundary:** Backend -> client; API -> log collector.
- **Primary objective:** Return only fields needed for status lookup and only to authorized actors.
- **Controls:** Response DTO allowlist, entity projection, logging policy, authentication/authorization.
- **Tests:** Response contract, cross-tenant negative test, sanitized log sampling, query review.
- **Residual risk:** Caches, traces, analytics, or legacy endpoints may hold unverified copies.

## 12. Building Requirements and Controls for Data Minimization

Every requirement needs a **measurable criterion**, not merely "collect reasonably." The table below is an illustrative requirement set to adapt per organizational risk assessments and policies.

| Requirement ID | Verifiable Requirement | Control | Primary Test/Evidence |
| --- | --- | --- | --- |
| **DM-REQ-01** | Every sensitive data field in critical flows has documented purpose and owner | Purpose-Data Matrix, data inventory, approvals | Field catalog and schema diff reviews |
| **DM-REQ-02** | Status lookup API accepts and returns only fields in the approved contract | Request/response DTOs, schema validation | API contract tests, unexpected-field negative tests |
| **DM-REQ-03** | Queries read only rows/attributes needed for the authorized use case and tenant | Projections, query scoping, authorization | SQL/JPA reviews, integration tests |
| **DM-REQ-04** | Queues/events transmit no fields beyond approved schema/consumer purpose | Event schema allowlists and compatibility checks | Contract tests, sanitized message samples |
| **DM-REQ-05** | Logs/traces contain no secrets or PII outside approved scope | Structured events, source-level logging redaction | Synthetic events, collector sampling, field scans |
| **DM-REQ-06** | Exports generate only authorized populations/columns; temporary copies have lifecycles | Export policies, job ownership, storage lifecycles | Positive/negative export tests, object checks |
| **DM-REQ-07** | Third-party integrations receive only approved data for specific purposes | Vendor contract mapping, outbound schemas | Contracts, API payload tests, data-flow reviews |
| **DM-REQ-08** | Analytics uses aggregation/granularity aligned with goals and governs join keys | Dataset governance, aggregation rules | Data product reviews, query/data tests |
| **DM-REQ-09** | Data retired from a use case is handled across copies and pipelines per policy | Inventory, retention/purge, reconciliation | Copy inventory, deletion/retention evidence |
| **DM-REQ-10** | Adding fields or consumers triggers purpose, risk, and control reviews | Schema change gates, owner reviews | PRs, approvals, updated DFDs, runtime retests |
| **DM-REQ-11** | No cross-tenant access paths expand data outside purpose | Actor/resource/tenant authorization | Negative access tests, deployment evidence |
| **DM-REQ-12** | Evidence specifies environment/version/scope; missing data recorded as gaps | Evidence register and assurance reviews | Assessment records, source completeness, findings |

**Core point:** Never conclude DM-REQ-05 passes just because the API response DTO was trimmed; gateway, worker, or connector logs may still capture full payloads.

## 13. Testing Minimization: Beyond Counting Fields

Simple checks can verify output contracts. However, risks also reside in **dataflows and copies**, requiring multi-layered testing.

### 13.1. Unit/Contract Tests for Responses

With `OrderStatusView` and an appropriately configured Jackson `ObjectMapper`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;
import org.junit.jupiter.api.Test;

class OrderStatusViewContractTest {
    private final ObjectMapper mapper =
            new ObjectMapper().findAndRegisterModules();

    @Test
    void responseContainsOnlyApprovedFields() throws Exception {
        var view = new OrderStatusView(
                "ORD-132", "SHIPPED",
                Instant.parse("2026-11-28T00:00:00Z"));

        JsonNode json = mapper.readTree(
                mapper.writeValueAsString(view));

        Set<String> fields = StreamSupport.stream(
                ((Iterable<String>) () -> json.fieldNames()).spliterator(),
                false).collect(Collectors.toSet());

        assertEquals(Set.of("id", "status", "lastUpdatedAt"), fields);
        assertFalse(json.has("email"));
        assertFalse(json.has("billingAddress"));
        assertFalse(json.has("paymentDetails"));
    }
}
~~~

This example tests JSON fields emitted by the record; real projects require the Jackson `JavaTimeModule` dependency and **HTTP response tests** under the active mapper configuration. This test does not prove the code avoided reading excess database columns or writing data to logs.

### 13.2. API, Database, Queue, and Logging Tests

| Test ID | Test | Expected Outcome |
| --- | --- | --- |
| **DM-T01** | Call status API as valid user | Response includes only permitted fields |
| **DM-T02** | Send extra `isAdmin`, `customerEmail` in unsupported request | Rejected or safely ignored per approved policy; does not alter permissions or saved data |
| **DM-T03** | Read tenant B order status as tenant A user | Returns no unauthorized data |
| **DM-T04** | Review queries/projections and measure DB retrieval | Reads no sensitive rows/columns outside needed scope per defined criteria |
| **DM-T05** | Publish event with new schema / added sensitive field | CI schema/purpose review catches out-of-contract field |
| **DM-T06** | Send synthetic request with safe sensitive test marker | Marker never appears improperly in in-scope API logs/traces/collectors |
| **DM-T07** | Run export from one tenant with granted filter | CSV contains only approved columns/records |
| **DM-T08** | Export file expires or DLQ holds payload | Copies handled per appropriate lifecycle and holds |
| **DM-T09** | Add new field to JPA Entity | Public API contract does not automatically expand |
| **DM-T10** | Change APM/logging config on deployment | Does not re-enable raw body/header logging against policy |
| **DM-T11** | API calls vendor for deliverable order | Vendor receives only approved fields; no user tokens or internal scoring |
| **DM-T12** | Query an aggregate with a very small group | Sensitive-output protection policy applied; re-identification risk assessed |
| **DM-T13** | Collector/scanner loses read permission on some sources | Never report PASS from empty results; report INCONCLUSIVE and log finding |
| **DM-T14** | Redeploy legacy build or legacy API route | No out-of-scope response/queue paths remain active |

### 13.3. Test Data for Minimization Must Also Be Minimized

Never copy real customer tables to test "does the API leak data" when **mock data or approved fixtures** suffice. Avoid placing personal data into CI reports, screenshots, or tickets. If a test verifies redaction tools, use **synthetic test markers**, never active secrets.

### 13.4. Negative Tests and Permissions

A three-field response can still leak the status of another tenant's order. Tests must include **permitted and denied conditions**, especially for exports, support access, and async workers. Minimization is a property of **payloads and populations**; authorization is a property of **actor permissions**. Verify both concurrently while reporting them separately.

## 14. Minimization Metrics and Common Misinterpretations

| Metric | Useful to Track | Limitation |
| --- | --- | --- |
| % fields with documented purpose/owner | Inventory level and data explainability | Having an owner does not prove necessity |
| Count of sensitive fields in API/queue contracts | Surface area crossing boundaries | Field count ignores sensitivity weight or record volume |
| Count of data stores/consumers holding copies | Data propagation breadth | One store with few copies yet broad permissions poses high risk |
| % APIs using response allowlist DTOs | Contract minimization adoption | DTOs may still include excess fields or rely on over-fetching queries |
| Count of flows lacking confirmed purpose | Gaps needing closure | Lowering the count by excluding from inventory is invalid |
| % logging checks free of sensitive fields | Log sampling coverage | Does not guarantee every path or debug mode was inspected |
| % field-adding changes reviewed | Control durability across releases | Rubber-stamp approvals do not prove sound decisions |
| Data retention/deletion backlog | Ability to process expired copies | Deleting lots of rows does not prove proper minimization or no accidental deletions |
| Re-linking risk in analytics | Risk signal from joined datasets | Cannot be distilled into one intuitive number without methodology |

A KPI like "50% fewer data fields" **does not directly prove a 50% risk reduction**. One payment account field can outweigh ten status fields. Prioritize by **asset, purpose, sensitivity, access audience, and harm paths**.

### Measuring Coverage Rather Than Just Counting Defects

Separate:
- **Total flows in scope:** How many APIs/queues/logging/exports/vendors/data products need checking?
- **Flows assessed:** How many flows have both design and runtime evidence?
- **Flows PASS/FAIL/INCONCLUSIVE:** Assessment outcomes.
- **Known exclusions:** Approved exceptions and limitations.
- **Last verified:** Does evidence still reflect the active version and environment?

Never move a flow to PASS when a connector returns an empty list due to missing permissions or because inspection relied solely on OpenAPI without checking actual routes.

## 15. Evidence Records for Security Assurance

Strong conclusions state a clear **claim** rather than asserting broadly "we collect minimally."

### Example Assurance Case

| Link | Content |
| --- | --- |
| **RISK-DM-01** | Status API transmits unnecessary customer data, heightening leakage risks via clients/logs. |
| **OBJ-CONF-01** | Disclose and process only attributes relevant to status lookup for authorized actors. |
| **DM-REQ-02** | Status API requests/responses strictly match the approved allowlist. |
| **DM-REQ-03** | Data access retrieves only rows/columns needed for the valid use case and tenant. |
| **CTRL-DM-01** | Response DTOs, JPA projections, authorization, and schema reviews. |
| **CTRL-DM-02** | Structured logging omitting payloads; gateway/APM logging policies. |
| **TEST-DM-01** | Contract tests + negative cross-tenant + payload/log inspection. |
| **EV-DM-01** | OpenAPI/schemas, PRs, CI runs, deployments, test reports, sanitized runtime evidence. |
| **FIND-DM-01** | Raised if gateway still logs raw responses or legacy APIs return full entities. |
| **RETEST-DM-01** | Verify API/gateway/collectors on the exact post-fix deployment. |

If DM-REQ-02 PASSES while DM-REQ-03 remains untested, never record "all data processing for the status use case is minimized." Split claims by layer and conclude within justified scope.

### Sample Evidence Record

Values inside `<...>` are placeholders; this record **is not actual evidence**:

~~~yaml
assessment_id: DM-ASSURANCE-001
module: SECURITY_SECURITY_ASSURANCE
service: orders-api
environment: production
risk_id: RISK-DM-01
control_ids: [CTRL-DM-01, CTRL-DM-02]
requirement_ids: [DM-REQ-01, DM-REQ-02, DM-REQ-03, DM-REQ-05]
claim: "Status flow exposes only approved fields and authorized orders"
scope:
  endpoint: "GET /orders/{orderId}/status"
  data_class: "customer-order-status"
  actors: ["authorized-order-viewer"]
  destinations: ["browser-client", "gateway-log", "application-log"]
  excluded_flows: "<KNOWN_UNASSESSED_FLOW_LIST>"
purpose:
  id: "<APPROVED_PURPOSE_ID>"
  data_owner: "<AUTHORIZED_DATA_OWNER>"
  field_allowlist: ["id", "status", "lastUpdatedAt"]
  field_decision_ref: "<PURPOSE_DATA_MATRIX_VERSION>"
implementation:
  api_contract_ref: "<OPENAPI_OR_SCHEMA_VERSION>"
  source_commit: "<COMMIT_ID>"
  artifact_digest: "<IMAGE_OR_ARTIFACT_DIGEST>"
  deployment_id: "<RUNTIME_DEPLOYMENT_ID>"
  query_ref: "<DB_PROJECTION_REVIEW>"
verification:
  observed_at: "<ISO_8601_UTC>"
  contract_test_ref: "<CI_TEST_RUN>"
  cross_tenant_test_ref: "<NEGATIVE_AUTHZ_TEST>"
  log_trace_test_ref: "<SANITIZED_PIPELINE_CHECK>"
  result: "<PASS_FAIL_INCONCLUSIVE>"
  reviewer: "<ASSESSOR>"
findings: ["<FINDING_IDS_IF_ANY>"]
residual_risk: "<RISK_ASSESSMENT_AND_DECISION>"
limitations: "<UNTESTED_CACHES_LEGACY_ROUTES_OR_VENDORS>"
reassessment_triggers:
  - "Field/DTO/entity schema change"
  - "New consumer, logger, trace exporter or data store"
  - "Tenant policy, ingress, incident or finding change"
~~~

**Retaining evidence must not undermine minimization goals.** Evidence can store **field names, schema hashes, counts, synthetic markers, sanitized query outputs, and version/config references** instead of full customer payloads. Evidence stores require access controls, retention, integrity, and owners.

### Three Evidence Layers

| Layer | Must Prove | Cannot Be Auto-Inferred |
| --- | --- | --- |
| **Design** | Approved purpose, field catalog, data flows, classification, and policies | Code/runtime actually enforces them |
| **Implementation/testing** | DTOs/schemas/queries, CI tests, reviews, and image builds | Production lacks legacy routes or drift |
| **Operational effectiveness** | Actual responses, in-scope queue/log/vendor fields, permissions, versions | Every copy, every day, and unexamined paths are safe |

**DTO unit test results** alone do not prove CDNs, gateways, or tracing libraries avoid logging entire post-serialization responses. Assessors must tie evidence to **live deployments and real boundaries**.

## 16. Governing Schema and Data Changes

New features frequently add fields for immediate needs; over several releases, an Entity/DTO/event can balloon into an accumulated dataset where no one can verify why each field exists.

### Pre-Addition Gate for Fields

A Pull Request adding `customerBirthDate` to a service should answer:

1. Which user story/task requires this value? What is the **evidence of need**?
2. To what extent is the field personal or sensitive data?
3. Can it be computed or fetched with lower precision, only when needed?
4. Who receives the data across APIs, events, logs, exports, analytics, and vendors?
5. Does it alter permissions/tenants/retention or introduce a new storage system?
6. Must legacy data be migrated/deleted or existing copies handled?
7. Does it increase dataset linkability or re-identification risk?
8. Which positive/negative tests and runtime evidence require updating?
9. Which Data Owner, Security, Legal/Privacy, or system owners must review?
10. If the field is retired after an experiment, **how is it deleted or stopped from collection**?

A schema change approval is meaningful only when **field semantics, consumer lists, and risks have been read**—not merely checking code formatting.

### CI/CD and Policy-as-Code

Automated checks can:
- Diff OpenAPI/JSON schemas to spot new fields on sensitive endpoints.
- Detect JPA Entities serialized directly in controllers.
- Scan code/log patterns risking secret or raw body logging.
- Check event schemas/contracts against approved allowlists.
- Run JSON output tests and regression checks on model changes.
- Generate data-flow change reports requiring reviews for new consumers/vendors.

Automation supports discovery yet **cannot decide data necessity on its own**: only Business/Data Owners hold purpose context, while Security/Privacy evaluate corresponding risks and mandatory obligations.

### Drift Scenarios

IaC might state "do not log request bodies," yet a production debug flag, APM agent, or out-of-band proxy configuration still records them. Compare **desired state vs. actual state**, send synthetic test events, inspect collection sinks, and mark gaps when evidence falls short.

## 17. Retention and Purging Pre-Existing Excess Data

Reducing collection today does not clean up copies of data already collected yesterday. Once a field is deemed unnecessary:

- Stop collecting and transmitting that field at the source, including legacy APIs.
- Identify all places stored/transmitted: databases, search, analytics, caches, logs, object storage, queues, DLQs, backups, and vendors.
- Identify applicable holds and retention obligations prior to deletion; **never blindly wipe** evidence or records required to be kept.
- Plan deletion, anonymization, or precision reduction at each store/consumer while protecting data integrity and recoverability.
- For immutable copies/backups, document real lifecycle mechanics and deletion limits; address the risk of deleted data reappearing on restore.
- Reconcile outcomes and retain evidence **without re-copying full sensitive details**.

If only the response DTO changes while the data lake/warehouse and logs retain legacy data accessible to everyone, UI-tier minimization may have improved, yet **full lifecycle handling cannot be claimed complete**.

### Separating Three Conclusions

- **Collection minimized:** New data is collected within approved bounds.
- **Processing/sharing minimized:** Each flow and recipient processes only necessary data.
- **Retention/removal verified:** Data across stores/copies is retained and disposed of end-of-lifecycle per policy.

A claim may PASS in one aspect and be INCONCLUSIVE/FAIL in another. Never lump them together simply under "data protection."

## 18. Roles and Decision Authority

| Role | Responsibility | Evidence / Output |
| --- | --- | --- |
| **Business/Product Owner** | Defines features/purposes and business data criteria | Use cases, acceptance criteria, purpose decisions |
| **Data Owner / Steward** | Classifies data, approves fields/datasets for purpose, owns copy governance | Data catalog, Purpose-Data Matrix, approvals |
| **Developer / Tech Lead** | Designs DTOs, query projections, event schemas, logging, and tests | Source/PRs, contract tests, integration results |
| **Ops/SRE/Platform** | Manages gateways, APM, queues, data stores, backups, runtime configs, and evidence | Actual state, pipeline configs, deployments, monitoring |
| **Security/AppSec** | Threat models, risk scenarios, control objectives, positive/negative tests, remediation | Risk assessments, control/test plans, findings |
| **Legal/Privacy/Compliance** | Evaluates legal bases, obligations, data rights, and usage/retention/sharing terms | Advisory reviews and applicable requirements |
| **Risk/Service Owner** | Decides remediation priorities or residual risk within authority | Risk treatments, exceptions, and deadlines |
| **Assessor/Audit** | Verifies claims, scope, evidence sources, findings, and retests | Assessments and audit trails |

**The developer writing a DTO does not unilaterally hold authority over which data fields may be kept**, especially regarding personal data, obligations, or secondary purposes. Conversely, Data Owners define necessity, while Developers/Ops must prove the system genuinely enforces it.

## 19. Case Study: A Support Endpoint Causing Data Bloat

### Context

An e-commerce platform runs `orders-api` (Spring Boot), `support-service`, an event bus, and a data warehouse. Customer care needs to check delivery status. To ship fast, the team builds `GET /support/orders/{id}` returning the raw `OrderEntity`, containing address, email, phone number, fraud score, and internal notes. The Support UI displays only status and a truncated address; the gateway access log dumps response bodies when debugging. An analytics consumer reuses the `OrderUpdated` event carrying the full customer profile.

Initial security checks all "PASSED" because the API requires authentication and TLS transit.

### Risk Analysis

| Finding | Why Does It Relate to Minimization? | What Must Be Verified? |
| --- | --- | --- |
| **F-DM-01:** API returns raw Entity | Backend exposes many fields unneeded for order status | Response schema, actor/tenant, field classification |
| **F-DM-02:** Gateway logs response bodies | Sensitive data copies appear in log stores | Runtime logging config, safe log samples, permissions, and retention |
| **F-DM-03:** Event contains customer profile | Consumers receive data beyond purpose across multiple copies | Event schema, subscriber inventory, DLQ/replay |
| **F-DM-04:** Query loads entire Entity | Backend processes columns beyond need | SQL/JPA paths, logs, and caches |
| **F-DM-05:** Access tests only check HTTP 200 | Does not prove data minimization or tenant boundaries | Negative tests, response allowlists, and scope |
| **F-DM-06:** Data already spread to warehouse | Fixing the endpoint does not remove historical data | Data catalog, purpose, lifecycle, and access controls |

### Improvement Plan

1. **Scope purpose:** Product/Data Owner specifies exact fields needed for "displaying delivery status" by role.
2. **Map actual data flows:** List endpoints, queries, caches, gateway/APM, event subscribers, warehouse, backups, and owners.
3. **Create dedicated response DTO:** Only `orderId/status/lastUpdatedAt` (plus any explicitly justified approved fields), never returning raw Entities.
4. **Narrow queries:** Select exact columns and rows belonging to authorized tenants and objects; verify query/authorization separately.
5. **Slim down events:** Split into purpose-specific schemas, update consumers, and drop unnecessary customer profiles.
6. **Adjust logging:** Disable raw response body logging where unjustified; use structured security events and test collectors.
7. **Handle legacy copies:** Per retention policies and obligations, plan deletion/detail-reduction across warehouse, DLQs, and caches; manage backups separately.
8. **Deploy and retest:** CI contract/negative tests, check live gateway, deployment ID, datasets, and logs with test markers.
9. **Audit/close findings:** Assessor verifies fixed scope; if the warehouse remains unaddressed, track a separate finding/residual risk with a deadline.

### Why Authentication and TLS Are Not Enough

AuthN verifies client identity, and TLS protects transit; neither **answers which fields should be shown** nor **how many destinations receive the data**. A fully valid client can still receive excess fields, or an authorized log processor lacking business need can capture full responses.

### A Verifiable Claim

> **CLAIM-DM-01:** In the evaluated production deployment, the order status endpoint returns to authorized actors strictly the fields in the Data Owner-approved allowlist, does not log bodies into inspected logging pipelines, and queries retrieve only needed rows/columns. Out-of-scope data stores and consumers are listed separately.

This phrasing stays **truthfully scoped**, avoiding claiming all production data is minimized while uninspected copies remain.

## 20. Practical Exercise

**Scenario:** A team adds an "order journey tracking" feature to a Java/Spring Boot application. Users only need to see status and estimated delivery time. Data currently flows as follows:
- Form collects `orderId`, email, phone number, and date of birth.
- API runs `SELECT *` on the orders database.
- API returns raw `OrderEntity` holding address, payment history, support notes, and `riskScore`.
- Event `TrackingUpdated` pushes full customer details to five consumers.
- Gateway/tracing stores raw requests/responses for "debugging."
- Analytics stores shared global identifiers and precise delivery coordinates.
- Export worker has permissions to read all orders across tenants.
- Backups and DLQs hold years of accumulated data.

### Requirements

1. Write the **processing purpose** and build a Purpose-Data Matrix for at least six fields.
2. Point out at least **six areas of excess data/propagation** and their corresponding risks.
3. Design input/output DTOs and query projections aligned with tracking; explain why authorization is still necessary.
4. Propose an event schema **containing only info needed for specific consumers**; outline an approach if one consumer legitimately needs additional authorized data.
5. Design **five security controls** and **eight tests**, covering request field injection, cross-tenant, logs/traces, queue/DLQ, exports, and the data warehouse.
6. Draft an evidence record capturing purpose, owner, approved fields, build/deployment, sources, test runs, reviewer, and untested limitations.
7. Explain how to handle historical data in backups and the warehouse without accidentally deleting data subject to retention obligations.
8. Specify who may approve adding `customerBirthDate` to the feature later, and which changes trigger reassessment.

### Sample Guidance

| Issue | Remediation Direction | Required Evidence |
| --- | --- | --- |
| Form collects DOB/phone | Remove unless independently justified; use session identity/`orderId` per workflow | Form contract, API request validation, field decision |
| `SELECT *` | Query projection for exact columns/rows, tenant-scoped from authenticated context | SQL/JPA review, integration query tests |
| Returning Entity | Minimal status DTO, schema allowlist, and negative tests | JSON contract tests, deployment evidence |
| Overly broad events | Segregate consumers, purpose-driven schemas, avoid default profiles | Event schemas, sanitized queue/payload sampling |
| Raw body in logs/traces | Disable at source, structured events, inspect gateway/APM | Synthetic markers, collector/trace inspection |
| Detailed location in analytics | Assess purpose and aggregation, granularity/re-identification | Data product review, query/dataset assessment |
| Over-privileged worker | Narrow IAM and job scope; enforce tenant/resource checks | Effective policies, allowed/denied tests |
| Old data in backups/DLQs | Inventory, retention/holds, dedicated lifecycles, reconciliation | Backup policy, purge/restore tests, gap records |

**Advanced question:** If the team switches the API to a two-field DTO while the backend still logs raw requests and emits customer details in events, can `DATA_MINIMIZATION=PASS` be recorded?

**Guidance:** Only **response contract** minimization improved; the **end-to-end flow** fails or lacks evidence. Logs, events, data access/copies must be fixed and retested within scope before concluding compliance.

## 21. Common Mistakes

| Unfounded Claim | Why Is It Dangerous? | Better Practice |
| --- | --- | --- |
| "Data is encrypted, so we can collect as much as we want." | Encryption does not justify collection or sharing | Purpose-Data Matrix, limit fields and copies |
| "Authentication exists, so returning the Entity is fine." | Valid actors can still receive data beyond purpose | Response allowlists and resource-level authorization |
| "Hiding fields on the UI achieves minimization." | APIs, logs, storage, and queues still hold the data | Inspect entire data flows, not just UI screens |
| "Returning a small DTO means the backend processes minimally." | The Entity may still be fully loaded into memory/logs | Query projections, data access reviews |
| "Hashing email makes data anonymous." | Static hashes enable guessing and cross-linking | Assess re-identification risk, govern join keys |
| "Using aggregates eliminates privacy risk." | Small groups/overlapping queries can still leak data | Aggregation policies and re-identification assessment |
| "All event consumers are trusted." | Trusted transport does not mean recipients need all fields | Consumer purposes and topic/schema separation |
| "Collector redaction catches all log leaks." | Data may already be saved at sources/proxies upstream | Avoid logging excess at source; test end-to-end |
| "Adding Entity fields won't affect the API." | Direct Entity serialization or generic mappers auto-expose fields | Explicit DTOs, contract regression tests |
| "Scan found no sensitive data, so none exists." | Scanner lacked permissions or sampling missed coverage | Check health/completeness; use INCONCLUSIVE |
| "Pseudonymous data is completely harmless." | Can be re-linked across multiple datasets | Restrict linkability, permissions, and retention |
| "Deleting a database row finishes minimization." | Backups, logs, caches, warehouses, and DLQs keep copies | Copy inventories, retention/purging, and reconciliation |
| "An exception makes the requirement PASS." | Risk acceptance does not alter technical controls | Separate statuses, residual risk, reviewer, and expiry |
| "Fewer fields cut risk proportionally." | Risk depends on data sensitivity, actors, and harm paths | Assess by asset, sensitivity, and threat scenarios |
| "Security logs cannot be minimized because of audits." | Logs can and should strip unnecessary sensitive payloads | Classify events, keep sufficient audit metadata, set proper retention |
| "Reviewing schemas once is enough." | Features, consumers, APM, policies, and stores evolve | Change-driven triggers, runtime checks, and retests |

## Key Takeaways

- **Data minimization** limits data across **purpose, fields, record sets, granularity, duration, copy counts, linkability, and recipients** throughout the lifecycle.
- **Processing purposes must be defined first**, then determine which fields are needed; a field lacking rationale does not deserve to stay merely because it sits in a database.
- **Encryption, access control, pseudonymization, and retention** support data protection yet do not replace deciding whether data should be collected or propagated.
- Java/Spring Boot APIs should use **explicit request/response DTOs, constrained database queries**, authorization checks, and managed schemas/events/logs; never serialize raw Entities by default.
- **Logs, traces, queues, analytics, exports, backups, and vendors** can all create out-of-purpose copies; fixing API responses alone is insufficient to prove a flow is minimized.
- Evidence must link **risk -> requirement -> control -> positive/negative tests -> runtime evidence -> findings -> remediation/retest**, with clear owners, versions, environments, timestamps, and limitations.
- **Security assurance must operate continuously** whenever fields, APIs, consumers, roles, or data stores are added or logging/configs change; controls can drift, invalidating past PASS conclusions.
