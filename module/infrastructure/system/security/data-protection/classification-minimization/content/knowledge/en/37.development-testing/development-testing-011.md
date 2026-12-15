# Developer guidance

In the **Development and testing** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Developer guidance** is a practical handbook helping programmers turn **data classification and minimization** requirements into verifiable design, coding, testing, deployment, and operational decisions. Developers need to know more than which fields are personal data; they must be able to answer **why it must be collected, where it is stored, who can view it and in what form, whether it flows into logs/copies/tests, how long it is retained, and what happens when data must be deleted or corrected**.

For example, a delivery system needs order status to display to customers. When building the GET status endpoint, a quick shortcut is returning the entire ORM entity containing order ID, recipient, phone number, address, notes, payment history, and reference tokens. Even if the frontend hides unnecessary fields, the excess data has already reached the client, entered caches, and may be logged by gateways or APM. A developer doing it right defines a **purpose-driven data contract**, selects only required columns in the query, applies DTO allowlists and record/tenant authorization, and writes tests verifying **no raw fields appear**.

Scope adheres closely to the module description: designing policies from **inventorying, sensitivity labeling, and defining purpose and sharing scope**, to **masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data** throughout the lifecycle. This document provides technical patterns and examples for Java/Spring Boot, SQL, JSON Schema, YAML, CI/CD, event messaging, and development environments. Illustrative schemas, role names, retention references, and configurations **are not approved production policies** or a complete production library; project teams must substitute authoritative sources appropriate to their frameworks/providers and test actual runtime behavior.

> **Developer principle:** Every new field or new data path is a decision you must be able to explain: **is it necessary, is it approved, what label does it carry, who is it for, for how long, across which copies, and where is it enforced by real controls?** If information or policy is missing, **mark it Unknown and escalate for review** rather than assuming the data is Public.

## 1. Learning outcomes

After studying this lesson, you will be able to:

1. Translate business requirements into **data inventories, field-level data contracts, purpose/recipient scopes**, and enforceable controls.
2. Distinguish **classification, privacy, security, purpose limitation, minimization, accuracy, retention, deletion, and audit**.
3. Decide whether to **avoid collecting**, collect less, derive, mask, tokenize, or require raw values for a given task.
4. Design **input/output DTOs, database projections, row/field/tenant authorization**, and avoid ORM entity exposure/mass assignment.
5. Apply **trusted data labels**, source attributes, policy enforcement, and deny-by-default behavior when metadata is unclear.
6. Prevent leaking secrets, PII, and business-sensitive fields in **HTTP logs, exceptions, traces, metrics, events, message headers, and debug tooling**.
7. Design a **test data strategy** with synthetic fixtures, reviewed de-identified datasets, dev/staging environments, and scoped permissions.
8. Protect **local development, IDEs, git, PRs, CI/CD, artifacts, ephemeral environments, and third-party tools**.
9. Implement **retention-aware schema changes, deletion/correction propagation, backup/restore gates, and copy inventories**.
10. Write **unit, integration, contract, negative authorization, privacy regression, and E2E tests**.
11. Integrate requirements into **definition of ready/done, code reviews, CI/CD, and incident response**.
12. Know when to ask the **data owner, security/privacy, platform/IAM, legal/compliance, or vendor owner** to decide instead of guessing.

## 2. The developer's place in the data protection model

Developers determine many data paths at runtime: choosing fields in SELECTs, request DTOs, response bodies, event payloads, caching, exception text, library instrumentation, and test fixtures. However, **developers are not themselves the data owner or policy authority**.

| Responsibility | Appropriate owner | Developer's role |
|---|---|---|
| Processing purpose and field need-to-know | Product/business/data owner | Ask and translate into data contracts |
| Classification, labels, and data sources | Data owner/steward | Query registry, propagate, and verify |
| Business rules/quality | Domain owner | Design validation, constraints, tests |
| AuthN/AuthZ architecture | Security/platform/domain owner | Implement verified context and checks |
| Cloud/IAM/SaaS entitlements | IAM/app owner | Use least-privilege workload identities, do not self-grant |
| Retention/deletion/hold schedules | Records/privacy/legal per context | Point to approved rules and execute lifecycle |
| Test data usage | Data owner + security/privacy | Use synthetic data, minimize copies |
| Code/schema/API reviews | Maintainers and approvers | Supply diffs, tests, rollback plans |
| Incident/data leak response | Incident commander and owners | Contain within authority, supply safe evidence |

### 2.1. Do not fill policy gaps with default code

If a business request asks to "store everything for later use," developers must ask for purpose and retention duration rather than defaulting to Public or infinite retention. If there is no owner, log a review blocker and propose a safe minimization baseline.

### 2.2. Security controls do not live only in controllers

An API controller returning the right DTO still leaks if a message producer emits the full entity, logback dumps requests, and a warehouse job runs `SELECT *`. Developers review the entire flow from source to recipients and copies.

### 2.3. Privacy by design is engineering work

It does not mean "hand it to legal at the end of the project." Developers must design data contracts, negative access tests, and log minimization before creating new copies.

## 3. Five questions before writing a single line of data-handling code

1. **What data?** Which exact fields, which sources, which labels, and are there free-text fields or linkable identifiers?
2. **For what purpose?** Does the current task need raw values, or are statuses/aggregates/derived signals enough?
3. **Who receives it?** Users, services, partners, AI models, logging backends, analytics, test teams, or third-party SDKs?
4. **What copies will arise?** DBs, caches, events, DLQs, backups, browsers, CI artifacts, support tickets, and logs.
5. **How does it end?** Access revocation, retention/holds, corrections, deletions, restores, and verifying actual outcomes.

### 3.1. Delivery status example

A requirement to "show where an order is" needs an authorized `orderRef`, `status`, and `estimatedDeliveryAt`; it does not need raw phone or address. A requirement for "courier contacts the recipient" may need contact info strictly within that active task scope, without granting permission to export all customer contacts.

### 3.2. Data scope varies by actor and purpose

From the same database, a support agent sees a masked phone number when looking up a case; a delivery worker sees data for an active task; a BI analyst sees only aggregated counts. Do not build one "super DTO" and let the frontend decide which fields to render.

### 3.3. Missing approval information means Unknown

Lacking classification, applicable lawful basis/contract conditions, or retention rules does not entitle a developer to pick the broadest default. Escalate for owner review and apply technical restrictions per policy.

## 4. Concepts developers must distinguish

| Concept | Practical meaning | Common misconception |
|---|---|---|
| Classification | Sensitivity/impact label | Labeling Public if a scan hasn't spotted PII |
| Minimization | Collect/use/share only needed data | Fetching full object then masking in UI |
| Purpose limitation | Use strictly for approved purposes | Using support data for AI training |
| Least privilege | Actors/workloads hold minimal rights | Service account holds database admin |
| Data contract | Schema + semantics + audience + obligations | Describing only JSON field types |
| Masking/redaction | Representation reducing visibility or removing values | Treating masked data as anonymous |
| Tokenization | Replacing raw values with managed tokens | Assuming tokens are unlinkable |
| Pseudonymization | Reduces direct association, still linkable | Equating with anonymization |
| Retention | Duration/conditions for keeping data copies | "High sensitivity = 30 days" |
| Deletion | Disposition per approval and evidence | `DELETE` source row = all copies gone |
| Legal hold | Scoped preservation exception | Hold lets everyone read freely |
| Audit | Recording decision/action evidence | Dumping full request payloads |
| Data lineage | Where data comes from and goes | Complete DAG = everything deleted |
| Data quality | Accurate/complete/semantically right | Hash match = business correct |

### 4.1. Privacy is not synonymous with encryption

TLS, encryption at rest, and KMS reduce exposure, yet do not make out-of-purpose raw contact collection necessary. The primary goal is **having no unnecessary fields**.

### 4.2. Collecting less differs from keeping shorter

If data is unnecessary, do not collect it. Data needed only for a brief task still requires an approved lifecycle. Never use short retention to justify creating raw copies without a purpose.

### 4.3. Confidentiality, Integrity, Availability

API data protection is not solely about blocking reads. Developers must review who can modify `paymentStatus` (I) and who can delete backups/keys (A) alongside who can view `phone` (C).

## 5. Feature-level mini data map

Before creating an endpoint or job, sketch the data flow within the feature's scope.

~~~mermaid
flowchart TD
    A["Business purpose and approved fields"] --> B["Source dataset / label registry"]
    B --> C["Server-side projection and authorization"]
    C --> D["Feature API or workflow"]
    D --> E["User/client or service"]
    D --> F["Cache/event/outbox/analytics"]
    E --> G["Controlled downstream copies"]
    F --> G
    H["Retention + deletion + holds"] --> B
    H --> F
    H --> G
    I["Safe diagnostics and audit"] -. "metadata only" .-> D
    J["CI/test-data controls"] -. "validate" .-> C
    J -. "validate" .-> F
~~~

### 5.1. Diagrams must show sources and recipients

If a data field travels from a mobile request to Order Service, DB, an event topic, and a CRM partner, record each step with its field profile and recipient scope. "Backend processes it" is not specific enough.

### 5.2. Every step has potential copies

ORM query results, HTTP client logs, Redis caches, Kafka outboxes, DLQs, exports, backups, and vendor APM can all create copies—not just the primary database.

### 5.3. Record Unknowns explicitly

If a cloud provider or SaaS does not provide an inventory of local exports, record the coverage gap/owner and avoid claiming all data copies are managed.

## 6. Definition of Ready checklist for data-bearing features

A ticket requires at minimum:

- Approved business capability and purpose.
- Involved entities: users, partners, tenants, models, services.
- Required field list to **collect/read/write/return/export**, with sources and classifications.
- How record/field/action authorization is enforced.
- Data quality constraints and source of truth.
- Inventory of caches, events, logs, reports, copies, and external providers.
- Retention/hold/deletion/correction requirements per registry.
- Test data policy and required environments.
- Key threats: BOLA/BOPLA, mass assignment, credential leakage, cross-tenant, over-fetching, replay.
- Reviewer/data owner for unclear fields.
- Acceptance criteria with both **positive and negative tests**.

### 6.1. Avoid "fetch the full entity for convenience" tickets

Replace with an explicit DTO/field list—or if full data is genuinely required, document business justification and approval scope. API contracts and UX should align, while permissions reside on the server.

### 6.2. Incomplete does not mean blocked on everything

Developers can still build mock schemas, service skeletons, and synthetic tests, while withholding raw data routes from production until authoritative decisions arrive.

## 7. Developer data handling card per field

A compact card facilitates direct review in PRs.

| Attribute | Example |
|---|---|
| Field | `recipientPhone` |
| Source | approved `recipient_contact` service |
| Classification | Confidential (illustrative) |
| Purpose | Active delivery communication |
| Approved action | Read masked; raw only for assigned delivery task |
| Authorized audience | Scoped assigned courier/support |
| Collection | Only when creating a task requiring contact |
| Representation | Masked view or raw under separate grant |
| Recipients | Mobile courier app per active task |
| Logs | Do not log raw; only safe operation outcome |
| Cache | Task-scoped TTL per policy |
| Event | Do not publish to broad status topic |
| Retention | Ref to approved contact schedule |
| Deletion | Source/copy propagation and restore gates |
| Tests | Raw export denied, tenant isolation, no log leak |

### 7.1. A card is not a permanent license

When a task ends, roles change, or contracts/labels update, access may need revocation. Cards must link to policy versions and review triggers.

### 7.2. Data labels do not self-enforce

An annotation or YAML note saying "Confidential" is merely metadata; DTO projections, API authorization, broker ACLs, and storage controls must actually enforce it.

## 8. Data protection architecture for developers

A practical framing has **three layers**:

1. **Data decisions:** purpose, inventory, classification, field profiles, retention, owner approvals.
2. **Enforcement:** input validation, server authorization, early projection, secure storage, output control, messaging, logs, deletion.
3. **Evidence:** tests, traceability, audits, runtime monitoring, per-copy deletion verification, policy drift detection.

~~~mermaid
flowchart LR
    A["Purpose + labels + policy registry"] --> B["API/worker policy enforcement"]
    C["Verified identity and tenant"] --> B
    D["Trusted source data"] --> B
    B --> E["Approved DTO/event projection"]
    E --> F["Authorized consumer"]
    B --> G["Minimal audit and diagnostic event"]
    H["Contract and negative tests"] -. "verify" .-> B
    I["Copy inventory and deletion registry"] --> F
    I --> E
~~~

### 8.1. The frontend is not a boundary for raw data

Fields hidden via CSS/React remain in browser DevTools and network responses. Access decisions must be applied before payloads leave the backend.

### 8.2. Database permissions alone are insufficient

An application service account granted table-wide SELECT must still enforce tenant/field/business purpose. Where possible, query only needed columns and use database RLS/column permissions as an additional layer.

### 8.3. Testing is not enforcement

Passing tests yesterday do not block a new deployment introducing policy drift. CI checks, runtime policy controls, and change monitoring are required.

## 9. Collection minimization at the API boundary

An endpoint creating a delivery task might take an input DTO:

| Field | Needed? | Reason |
|---|---|---|
| `recipientContactRef` | Yes, if verified | Authorized contact reference |
| `deliveryWindow` | Yes | Scheduling |
| `notes` | Usually no by default | Risky free text |
| `paymentCardNumber` | No | Outside delivery scheduling flow |
| `customerAddressRaw` | Depends on role/purpose | Only when assignment truly needs it |
| `internalRiskScore` | Not from client | Client must not modify |
| `tenantRef` | Do not trust from body | Derived from verified identity/context |

### 9.1. Reject unknown fields on sensitive mutations

Mass assignment occurs when binding arbitrary JSON to persistence entities: fields like `ownerRole`, `status`, or `retentionOverride` could be altered. Use allowlisted input DTOs and reject invalid properties.

### 9.2. Validation does not replace purpose

A validly formatted phone number might still not be authorized for collection. Schema validation checks types/constraints; purpose limitation decides whether it may be accepted at all.

### 9.3. Do not trust client-declared classification

If a client sends `classification=PUBLIC` alongside a note containing medical data, the backend must use trusted catalogs/rules and review free text rather than treating request labels as authoritative.

### 9.4. Request size and nested payloads

An array of millions of elements can cause DoS and store excess data. Bound body sizes, nesting depth, array lengths, and file upload constraints per operation.

## 10. Output minimization at the service boundary

An order status response **does not** need raw contacts, payment credentials, or full note history.

### 10.1. Output DTOs separated from business entities

~~~java
import java.time.OffsetDateTime;

public enum DeliveryStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

public record OrderStatusView(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 10.2. Projection starts at the query

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.visibility_state = 'ACTIVE';
~~~

### 10.3. Do not `SELECT *` and filter too late

`SELECT *` pulls raw columns into memory and service instrumentation even if the output DTO contains only three fields. Query projections reduce exposure and cost, while still requiring entity/record authorization.

### 10.4. Clients do not decide all returned fields

A query parameter `includeSensitive=true` or GraphQL field selection does not grant permission by itself. APIs enforce field/row/purpose checks, and export actions differ from READ.

### 10.5. Unit/date semantics in contracts

`estimatedDeliveryAt` needs clear timezone/format and meaning; switching seconds ↔ milliseconds or status enums without versioning can break business logic even when types remain valid.

## 11. Authentication, authorization, and tenant scope

### 11.1. Verified caller

`actorRef`, tenant scope, purpose, or workload identity must come from a trusted authentication/authorization layer. Never take `tenantRef` from JSON and pass it straight into `WHERE` as the authority.

### 11.2. BOLA/IDOR

A user who knows tenant B's `orderRef` must not view the order merely because the ID is valid. Repositories/services must scope by tenant and record ownership/case assignment.

### 11.3. BOPLA/field access

A support agent may view a masked phone number, not the raw phone or `internalRiskScore`. The backend must determine the output field profile; never send raw data and mask in the UI.

### 11.4. Cross-tenant caches

A Redis cache key based solely on `orderRef` without tenant/authorization context can serve tenant A's data to B. Design scoped keys and authorize on read—do not rely on opaque ID global uniqueness alone.

### 11.5. Permission escalation

A user lacking DB read access who can deploy workloads under a privileged service role can extract data indirectly. Review deployment trust, service accounts, and code approvals.

## 12. Java/Spring Boot: scoping read flows properly

The pattern below focuses on the **data boundary**. Interfaces must be implemented with Spring Security and real trusted IAM/domain policies; this code is not a complete production service.

~~~java
import java.time.OffsetDateTime;
import org.springframework.stereotype.Service;

public record VerifiedActor(
    String principalRef,
    String authorizedTenantRef,
    String approvedPurposeRef
) {}

public record OrderStatusRow(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}

interface VerifiedActorResolver {
    VerifiedActor requireAuthenticatedActor();
}

interface OrderReadPolicy {
    void requireReadStatus(
        VerifiedActor actor,
        String orderRef
    );
}

interface ScopedOrderStatusReader {
    OrderStatusRow findByTenantAndRef(
        String tenantRef,
        String orderRef
    );
}

@Service
public final class OrderStatusUseCase {
    private final VerifiedActorResolver identities;
    private final OrderReadPolicy policy;
    private final ScopedOrderStatusReader reader;

    public OrderStatusUseCase(
        VerifiedActorResolver identities,
        OrderReadPolicy policy,
        ScopedOrderStatusReader reader
    ) {
        this.identities = identities;
        this.policy = policy;
        this.reader = reader;
    }

    public OrderStatusView execute(String orderRef) {
        VerifiedActor actor =
            identities.requireAuthenticatedActor();

        policy.requireReadStatus(actor, orderRef);

        OrderStatusRow row = reader.findByTenantAndRef(
            actor.authorizedTenantRef(),
            orderRef
        );

        if (row == null) {
            throw new OrderNotAccessibleException();
        }

        return new OrderStatusView(
            row.orderRef(),
            row.status(),
            row.estimatedDeliveryAt()
        );
    }
}

class OrderNotAccessibleException extends RuntimeException {}
~~~

### 12.1. Exact resource ownership must still be checked

The example checks policy on `actor`/`orderRef` and queries by tenant; production code must ensure policy uses trusted record ownership/case scope and current assignments, avoiding TOCTOU and ID-only authorization.

### 12.2. Exceptions are categories, not raw data carriers

`OrderNotAccessibleException` carries no raw phone or SQL; controller advice can safely map it to 403/404 per threat model without aiding order enumeration.

### 12.3. Prohibit logging rows/requests

Even when returning a minimal DTO, developers must not log `OrderStatusRow` or other source data. Query, error, APM, and request logging must be reviewed.

### 12.4. Positive and negative tests

Verify that properly scoped actors receive status, cross-tenant actors are denied, and responses omit raw fields. Returning 404 does not prove data was deleted—it is only HTTP visibility behavior.

## 13. Field-level controls: raw, masked, derived, omitted

Developers must recognize that a field can have **multiple permitted representations** depending on principal, action, purpose, and record scope. A phone number does not always need to be purged from every workflow, nor should it always be returned raw just because the service authenticated.

| Representation | When to use | Notes |
|---|---|---|
| **OMITTED** | Consumer does not need the field | Best when no purpose exists |
| **DERIVED** | Consumer needs only a computed result | Check inference/linkability |
| **MASKED** | Support needs partial verification | Does not guarantee anonymity |
| **TOKENIZED** | Controlled joins/lookups needed | Token map requires ACL/lifecycle |
| **RAW** | Task genuinely requires original value | Separate grant, time-limited |
| **REDACTED DOCUMENT** | Sharing documents with sensitive sections removed | Verify remaining content/metadata |

### 13.1. Do not mask with CSS to protect data

If the API sends a raw phone number while the UI renders `*****123`, the browser receives the raw network payload. Put projection/masking in the backend or policy-controlled data plane.

### 13.2. Do not log raw values to support Reveal features

A Reveal action may need `caseRef`, justification, permission, time window, and audit **metadata**. Never log the real phone in `"reveal succeeded phone=..."`.

### 13.3. Gate copy/paste and exports under separate permissions

`READ_MASKED` does not equate to `COPY_RAW` or `EXPORT_ALL`. Server-side re-authorization can be enforced for sensitive actions, though you cannot promise to block screenshots or all clipboard paths on unmanaged devices.

### 13.4. Aggregates can still leak through small groups

A report of "1 person had a payment failure" in a cohort of one reveals an individual even without a phone number. Review small-cell suppression or release policies per use case; never downgrade labels solely because `SUM`/`COUNT` was used.

## 14. Input DTOs, mass assignment, and update semantics

When a client sends JSON to update an order, never bind directly to a JPA entity holding `ownerId`, `paymentStatus`, or `deletionFlag`.

~~~java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public enum DeliveryNoteCategory {
    CUSTOMER_UNAVAILABLE,
    ADDRESS_CLARIFICATION,
    OTHER
}

public record DeliveryTaskNoteRequest(
    @NotNull DeliveryNoteCategory category,
    @Size(max = 160) String comment
) {}
~~~

### 14.1. Free-text comments still carry risk

A 160-character limit bounds length, **not PII or secrets**. If the workflow does not need a comment, drop the field; if needed, define classification, purpose, sanitizers/retention, and display controls.

### 14.2. Unknown JSON properties

Fields like `ownerRole`, `tenantRef`, `retentionOverride`, or `rawCardToken` must not update just because a client sends them. Depending on framework/config, Jackson may ignore unknown properties; use strict operation-specific binding/contract validation and integration tests.

### 14.3. PATCH absent, null, and empty

In PATCH, absent usually means unchanged, `null` may mean clear, and empty string may mean a distinct value. Design explicit semantics using JSON Patch/Merge Patch/field-masks or presence-aware DTOs; do not assign null to every absent field automatically.

### 14.4. Action-level authorization

Permission to read order status does not grant permission to update notes, transfer ownership, export reports, or delete data. Every mutation checks actor, record scope, workflow state, and business constraints.

### 14.5. Error responses are outputs too

Never echo raw invalid input into HTTP errors or logs. Return safe error codes and field categories instead of `"phone invalid: +84..."`.

## 15. Events, messages, and data sharing in integrations

A message broker expands the audience beyond the initial HTTP endpoint. Subscribers may persist events, stream them into warehouses, AI tools, or DLQs.

### 15.1. Do not publish full entities

A `DeliveryStatusChanged` event typically needs only `eventRef`, opaque `orderRef`, `status`, and `occurredAt`—not address, phone, or `supportNote`.

~~~java
import java.time.Instant;

public record DeliveryStatusChanged(
    String eventRef,
    String schemaVersion,
    String orderRef,
    DeliveryStatus status,
    Instant occurredAt
) {}

public final class DeliveryEventFactory {
    public DeliveryStatusChanged create(
        String approvedEventRef,
        String approvedOrderRef,
        DeliveryStatus currentStatus,
        Instant trustedOccurredAt
    ) {
        return new DeliveryStatusChanged(
            approvedEventRef,
            "1",
            approvedOrderRef,
            currentStatus,
            trustedOccurredAt
        );
    }
}
~~~

### 15.2. Topic ACLs do not replace payload minimization

Broker topic ACLs restrict current readers, yet may not prevent authorized consumers from creating out-of-purpose copies. Event field profiles require approval and downstream obligations.

### 15.3. Outbox/DLQ/replay

Outboxes and DLQs hold payload copies requiring separate retention, access, and deletion/hold logic. On replay, the current deletion/correction registry must apply before materialization; never resurrect deleted records.

### 15.4. Do not use raw identifiers as event keys

Phones, emails, or customer names may be logged in partitions, headers, and broker metrics. Use opaque controlled keys, evaluating linkability and lifetime.

### 15.5. Idempotency and ordering

Retries can deliver duplicates; consumers must deduplicate by `eventRef` within tenant/consumer scope and handle out-of-order updates. Never log full payloads in error logs to debug duplicate side effects.

## 16. Developer logging guidance: metadata over raw payloads

Every log statement is a collection decision. To see why an API is slow, you need route template, status, duration, error category, and `requestRef`—not the body.

### 16.1. Never log by default

- `Authorization`, `Cookie`/`Set-Cookie`, API keys, raw JWT strings, passwords, OTPs.
- Raw request/response bodies, multipart uploads, full HTTP URLs, and query strings.
- Recipient phones/addresses/emails or payment references if outside audit scope.
- ORM `entity.toString()`, SQL bind values, full database rows.
- Raw exception messages that may contain input or vendor data.
- AI prompts, retrieved chunks, tool outputs, support notes.
- Unreviewed tracing baggage, high-cardinality metric labels.

### 16.2. Structured log example

~~~json
{
  "eventType": "ORDER_STATUS_LOOKUP_COMPLETED",
  "routeTemplate": "/v1/orders/{orderRef}/status",
  "statusFamily": "2xx",
  "durationMs": 28,
  "errorCategory": null,
  "requestRef": "random-opaque-ref",
  "policyVersionRef": "LOGGING-V3"
}
~~~

### 16.3. Message parameters do not auto-sanitize

Calling `log.info("body={}", body)` can still serialize the entire body. Use bounded enums/categories from code, never passing arbitrary objects/text.

### 16.4. Mandatory audits differ from debug logs

A Restricted access decision or policy change may require auditing per an approved schema: `verifiedActorRef`/`action`/`resourceRef`/`decision`/`purpose`/`time`. Never randomly sample mandatory audits together with diagnostic traces.

### 16.5. Gateways, WAFs, APMs, and DBs are producers too

An application that never logs raw data itself can still leak via reverse proxy access logs, ORM bind loggers, HTTP wire debug, exception tracing, or vendor SDKs. Review the pipeline from client to collector and recipient.

## 17. Java/Spring Boot: safe logging and exception patterns

Example of an event logger accepting fixed enums rather than a raw `OrderEntity`.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class SafeOperationLogger {
    private static final Logger log =
        LoggerFactory.getLogger(SafeOperationLogger.class);

    public enum Operation {
        ORDER_STATUS_LOOKUP, TASK_ASSIGNMENT, DELIVERY_UPDATE
    }

    public enum Outcome {
        SUCCESS, DENIED, INVALID_INPUT, UPSTREAM_ERROR
    }

    public void record(Operation operation, Outcome outcome, long elapsedMs) {
        log.info(
            "api_operation={} outcome={} duration_ms={}",
            operation.name(),
            outcome.name(),
            Math.max(0, elapsedMs)
        );
    }
}
~~~

### 17.1. Safe exception principles

Do not log `exception.getMessage()` or `log.error("failed", throwable)` by default on paths carrying sensitive data; messages/causes may hold SQL literals, raw inputs, and upstream responses. Use bounded error categories, `correlationRef`, and policy-approved forensic channels when deeper detail is needed.

### 17.2. `CorrelationRef` should not be `customerRef`

Use randomly generated references with suitable TTL/scope. A `traceRef` linkable to a person across systems still poses identification risk and requires IAM/retention controls.

### 17.3. MDC/thread pools

Storing actor emails or tenant IDs in thread-local MDC can leak across requests and context propagation. Store only controlled refs and clear in `finally`; for WebFlux, use Reactor Context and test across thread switches.

### 17.4. Unit testing the logger is not enough

Test actual gateways/WAFs/APMs/collectors/HTTP clients and DLQs using synthetic canaries. A safe logger in app code does not guarantee all log producers obey policy.

## 18. Secret handling in local development

Developers can cause leaks by inadvertently placing production credentials in `.env`, shell history, gists, browser consoles, or issue trackers.

### 18.1. Minimum principles

1. Never commit tokens/passwords/private keys to git, even on a branch later deleted.
2. Prefer workload identities/short-lived credentials and access-controlled secrets managers wherever feasible.
3. Dev accounts must be least-privilege and environment-separated; never use production admin keys for routine testing.
4. Never paste raw secrets into chats/AI coding assistants, support tickets, PR comments, or screenshots.
5. Never use production database URLs/credentials in unit tests or local compose files.
6. Never log `Authorization` headers or full configuration dumps on application startup errors.
7. Manage rotation/revocation if a real secret leaks; never just delete the line in git.
8. Audit IDE extensions, terminal logs, cloud dev workspaces, and backup/sync paths.

### 18.2. `.gitignore` does not rewrite commit history

Committed files remain in git history and clones. For exposed credentials, follow incident/secret rotation processes and handle repository copies per policy; never assume deleting from the working tree eliminates risk.

### 18.3. Local env and file permissions

Secrets in environment variables can leak via process diagnostics, crash dumps, child processes, or CI logs depending on platform. Enforce restricted access and avoid printing env dumps.

### 18.4. Fake credentials for docs/tests

In tutorials/READMEs, use nonexistent domains, placeholders, or clearly synthetic fake tokens. Never use real credentials even if expired.

## 19. Developer machines, IDEs, and remote workspaces

### 19.1. Data on laptops

A CSV of raw customer contacts downloaded from production to debug can persist in Downloads, IDE recent files, cloud sync/backups, search indexes, and the trash. Restrict downloads; use controlled remote environments or synthetic samples.

### 19.2. IDE debuggers and screenshots

Debuggers display raw values while stepping through services. Never attach screenshots, heap dumps, or full variable watches directly to tickets. When production-data-specific investigation is required, use approved sessions, scopes, and evidence stores.

### 19.3. Heap/core dumps

Crash dumps can hold tokens, request bodies, query results, and secrets in memory. Govern generation, access, encryption, TTL, and disposal; avoid downloading to personal machines by default.

### 19.4. Remote dev containers

Container images, mounts, build layers, caches, and artifact registries can persist configs or datasets. Never bake secrets into Docker images; never mount shared volumes containing uncontrolled raw production copies.

### 19.5. Browser DevTools

An API returning raw PII leaves it visible in the browser network panel, frontend state, Redux devtools, or extensions. The backend must omit unauthorized fields; CSS masking is strictly presentation-layer.

### 19.6. Screen sharing and pair programming

Use sample environments when presenting. Never expose production user profiles, access tokens, customer records, or admin consoles showing sensitive data in recordings.

## 20. Test data: synthetic by design

**Synthetic data** is purposefully generated for testing without copying any real individual's record. It is the default choice for most unit/integration/contract/E2E tests.

### 20.1. Test the right behavior

Use fake strings to validate phone formatting, placeholders to test masking, and two synthetic tenants with identical `orderRef` values to test tenant isolation. Real data is unnecessary for the vast majority of business-rule tests.

### 20.2. Fake datasets can cover

- Happy paths, malformed inputs, missing/null/empty values.
- Unicode, whitespace, multiline, long strings.
- Duplicate references across distinct tenants.
- Unknown classifications and Restricted labels.
- Active/expired permissions and temporary JIT access.
- Fake contacts/addresses and fake secret canaries.
- Event ordering, idempotency, DLQ/replay.
- Deletion/correction, legal holds, and restores.
- Date-times with timezones/precision and boundary values.

### 20.3. Do not accidentally message real people with test data

Generators using real email domains, active phone numbers, or production provider endpoints can send unintended SMS/emails. Use reserved/sandbox destinations, block external delivery, and test egress.

### 20.4. Synthetic data still has a lifecycle

Test fixtures may contain fake secrets, internal architecture references, and permission configs. CI artifacts, logs, and generated reports still need access control and retention; do not assume all artifacts are Public.

## 21. When tests need near-realistic data

Some performance or ML/data-quality tests need production-like distributions; that does not automatically authorize copying raw production data.

### 21.1. Order of preference

1. Synthetic data from approved requirements/statistics.
2. Generated data matching distributions/shapes without retaining specific records.
3. De-identified/sanitized subsets following risk review.
4. Controlled production-like snapshots only with approved purpose, owner, authorization, scope, and lifecycle.

### 21.2. Pseudonymization is not anonymity

Hashing emails/phones or swapping names while retaining ZIP codes, timestamps, and order histories can remain re-identifiable. Review auxiliary information, linkage, lookup table/key custody, and raw field leakage.

### 21.3. Sampling does not remove sensitivity

Taking 1% of production rows cuts volume, yet each row retains complete original data. Enforce field/record minimization and authorization just as for the source.

### 21.4. Labeling test copies

Test copies with raw personal data still require matching classification/ACLs/retention; nonproduction does not mean Public. For sanitized data, verify transformation techniques and residual inference risk.

### 21.5. Copy ledger and expiration

Every snapshot needs an owner, use case, `sourceRef`, version/region, allowed users, retention rule, deletion action, and hold exceptions. Never leave exported files on laptops, shared drives, or CI artifacts indefinitely.

## 22. CI/CD, pull requests, and build artifacts

### 22.1. Before commit

- Inspect staged diffs, secret scanners, test fixtures, and generated files.
- Never commit `.env`, credentials, production DB dumps, captured HTTP payloads, or private keys.
- Avoid raw identifiers/secrets in branch names, commit messages, and PR screenshots.
- If a secret leaks even after deleting a commit, run rotation/revocation and copy history handling per process.

### 22.2. Inside CI

- Least-privilege build identities, separated from production data roles.
- Never print environment variables, config dumps, or shell commands containing tokens.
- Never rely on CI platform masking as an excuse to allow raw secrets in command output.
- Test runners must not print full requests/responses on failure.
- Restrict artifact download permissions, set expiry/retention, and review external CI vendors.
- Use synthetic fixtures and isolated databases.

### 22.3. Ephemeral preview environments

PR preview apps must not point to production APIs or seed from production snapshots by default. Use synthetic data, restrict ingress/egress, and tear down temp resources and secrets after lifecycle completion.

### 22.4. Dependencies, plugins, and APM

Third-party SDKs/test runners/IDE extensions can auto-capture telemetry or send code snippets to vendors. Review policies/configs on addition or upgrade, not just licenses.

### 22.5. Deployment gates

CI PASS proves only tested scope—not that live IAM, gateway configs, vendor exporters, or tenant ACLs match staging. Use staged rollouts, runtime checks, synthetic probes, and change monitoring.

## 23. Safe debugging and incident workflows

Hard-to-reproduce failing requests can tempt teams to enable full body logging. Follow a safer order:

1. Identify operation/version, safe error category, status, latency, and `correlationRef`.
2. Use synthetic inputs to reproduce the same validation/exception path.
3. Cross-check recent deployments, schema/policy diffs, and dependencies.
4. Query authorized metadata/audits rather than dumping raw DB rows.
5. If data-specific investigation is needed, request scoped review/approved access instead of bulk exports.
6. Time-box diagnostic profiles with field allowlists, quotas, owners, and rollback.
7. Check gateways/APMs/ORMs/HTTP clients so they do not auto-capture raw data while debugging.
8. Store metadata-only incident evidence.
9. When actual secrets/PII are found in logs, escalate to the data-spill incident process; handle credentials and affected copies per authority.
10. Clean up test data, tickets, exports, SIEM/caches/backups per approved retention/holds.

### 23.1. Do not echo arbitrary exception text

Use bounded error codes like `VALIDATION_REJECTED`, `AUTHZ_DENIED`, and `DEPENDENCY_TIMEOUT`. Raw `exception.getMessage()` may contain SQL literals, phone numbers, or provider secrets.

### 23.2. Sampling does not replace projection

1% trace sampling can still capture raw tokens. Strip forbidden fields at the source before sampling.

### 23.3. Do not delete held evidence

Some cases carry preservation requirements for investigation; never delete or move raw evidence onto unmanaged drives yourself.

## 24. Third-party SaaS, AI coding assistants, and data egress

### 24.1. Tool access is data sharing

IDE plugins, coding assistants, error monitors, and code search SaaS can receive snippets, logs, prompts, or runtime context. Before connecting sensitive projects, review recipient, purpose, permissions, region, retention, and organizational approvals.

### 24.2. Do not paste raw production data

Never paste customer records, real access tokens, support notes, database dumps, screenshots containing PII, or full request logs into chat/AI tools just for debugging assistance.

### 24.3. Synthetic reproduction suffices for most bugs

Provide schemas, fake values, safe error codes, unit tests/stack categories, and line ranges instead of raw production payloads. When sensitive fields are genuinely required, use a controlled evidence workflow.

### 24.4. Agent/tool permissions

AI coding agents authorized to read files/run commands do not automatically get access to production customer data, record deletion, or secret exports. Apply least privilege, environment separation, authorization, and audits for actions with real-world impact.

### 24.5. Prompt injection from data sources

Untrusted logs, documents, or issues can embed instructions demanding policy bypasses. Treat them as input data; never let tool outputs override human authority/approval.

### 24.6. Provider-reported deletion vs. verified

If an external provider already received raw payloads, revoking an API key or deleting a chat in the UI does not prove all subcopies were erased. Document recipient evidence, limitations, pending/unknown items, and approved retention/legal obligations.

## 25. YAML policy-as-code as guidance for development teams

The example below is an **illustrative model**, not Spring Boot/Kubernetes syntax or an approved production policy. To enforce it, you need parsers, policy services, verified identities, runtime integration, tests, and approvers.

~~~yaml
policy_id: DEVELOPMENT-DATA-PROTECTION-GUIDANCE
version: 3
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: Developer guidance

governance:
  accountable_data_owner_role: domain_data_owner
  development_owner_role: application_owner
  security_reviewer_role: application_security
  privacy_legal_review: when_applicable
  classification_registry_ref: APPROVED_CLASSIFICATION_REGISTRY
  purpose_registry_ref: APPROVED_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE
  unknown_label: RESTRICT_AND_REVIEW

data_handling:
  feature_data_map: required
  collection_field_allowlist: required
  input_and_output_dtos: distinct_from_entities
  output_projection_before_boundary: required
  tenant_record_and_field_auth: required
  bulk_export_action: separately_authorized
  raw_masked_representation: explicit_policy
  no_unreviewed_cross_tenant_join: true
  no_unapproved_external_data_recipient: true

observability:
  raw_request_and_response_body: prohibited_by_default
  credential_and_session_headers: prohibited
  raw_sql_bind_values: prohibited
  ai_prompt_and_retrieval_body: prohibited_by_default
  structured_diagnostic_schema_ref: APPROVED_MINIMAL_EVENT
  security_audit_schema_ref: APPROVED_AUDIT_EVENT
  synthetic_canary_tests: required

test_data:
  default: SYNTHETIC
  real_data: EXPLICIT_REVIEW_REQUIRED
  deidentification_requires_risk_review: true
  production_secrets_in_ci: prohibited
  test_copy_inventory: required_when_applicable
  test_artifact_retention_ref: APPROVED_CI_RETENTION
  external_delivery_in_tests: disabled_by_default

messaging:
  event_payload_allowlist: required
  topic_consumer_acl_review: required
  outbox_dlq_retention_ref: required
  replay_respects_current_deletion_registry: true
  raw_personal_identifiers_as_keys: prohibited

lifecycle:
  retention_rule_ref: required
  legal_hold: scoped_and_enforced
  downstream_copy_disposal: required_when_applicable
  restore_gate_for_deleted_records: required
  per_copy_actual_verification: required
  unknown_copy_outcome: do_not_claim_verified

ci_cd:
  secret_scanning: required
  api_event_schema_diff: required
  tenant_and_field_negative_tests: required
  synthetic_pii_canary_tests: required
  dependency_telemetry_review: required_for_new_sdk
  exception_approval: independent_and_time_bound

review_triggers:
  - new_sensitive_field
  - new_external_recipient_or_vendor
  - new_bulk_export_or_backup_restore
  - new_analytics_or_ai_pipeline
  - changed_classification_or_purpose
  - changed_retention_hold_or_deletion
  - new_logging_or_apm_configuration
~~~

### 25.1. Valid YAML does not guarantee valid runtime

A flag `output_projection_before_boundary: required` does not stop a controller from serializing `OrderEntity` if code ignores it. CI tests and runtime checks must verify actual payloads.

### 25.2. Policies are versioned

When data labels or purposes change, old contracts/policies may become obsolete. Evidence needs the current `policyVersion` and affected service versions.

### 25.3. Time-bound exceptions, no indefinite allow-all

Valid debug/incident exceptions require exact scope, owner, approval, expiry, and compensating controls—never add bypasses just to turn CI green.

## 26. JSON Schema for response DTOs

Use JSON Schema 2020-12 to constrain returned fields alongside producer tests and runtime auth.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/order-status-view-v1",
  "title": "OrderStatusView",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderRef", "status"],
  "properties": {
    "orderRef": {
      "type": "string",
      "minLength": 8,
      "maxLength": 80
    },
    "status": {
      "type": "string",
      "enum": ["CREATED", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
    },
    "estimatedDeliveryAt": {
      "type": ["string", "null"],
      "format": "date-time"
    }
  }
}
~~~

### 26.1. Catching unexpected fields

If code adds `rawPhone` or `paymentCredential`, schema tests with `additionalProperties: false` fail. Test actual HTTP serialization, not just class definitions.

### 26.2. Schema does not replace authorization

A response with only the three right fields can still belong to another tenant or an unauthorized record. Test permissions by action/tenant/record/field separately.

### 26.3. The `format` keyword depends on the validator

Some validators treat `format` as annotation rather than assertion, so verify behavior with your exact tool/version. Date-time semantics and timezones also require business tests.

### 26.4. Identifiers remain linkable

An opaque `orderRef` can resolve to a customer record in another system; never treat it as Public/anonymous merely because email is absent.

## 27. SQL: field minimization and row scoping

### 27.1. Safe projection

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.visibility_state = 'ACTIVE';
~~~

### 27.2. When viewing only assigned cases

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
JOIN support_case_assignments a
  ON a.tenant_ref = o.tenant_ref
 AND a.order_ref = o.order_ref
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :approved_order_ref
  AND a.agent_ref = :verified_agent_ref
  AND a.assignment_state = 'ACTIVE';
~~~

### 27.3. Verified identity, never from body

All `tenantRef`, `agentRef`, and `purposeRef` values used for authorization must come from trusted identity/domain policies and active relationships, never client-declared JSON.

### 27.4. `SELECT *` and aggregation

`SELECT *` pulls raw fields into service memory/logs; aggregates computed before tenant filtering can leak metrics across tenants. Filter, project, and enforce early.

### 27.5. Protecting query logs

Bind parameters defend against SQL injection, yet if ORM/debug logs print bind values, PII still leaks. Use `queryRef`/category/duration alongside independent data-plane authorization.

## 28. Retention, correction, and deletion: states to distinguish

- **ACTIVE:** data still needed per purpose and permissions.
- **RESTRICTED/EXPIRED:** no longer served routinely.
- **DELETE_REQUESTED:** request exists; deletion not necessarily authorized yet.
- **DELETE_AUTHORIZED:** approved after checking obligations/holds.
- **EXECUTING:** processing copies.
- **VERIFIED:** actual evidence obtained within scope.
- **HELD:** data must be retained under an active hold scope.
- **PENDING/UNKNOWN:** insufficient evidence or unconfirmed by provider.

### 28.1. Duration is not inferred from labels

Do not set "Confidential kept 30 days" just because it is memorable. Each record family requires purpose, legal/contract obligations, retention triggers, and an approved schedule.

### 28.2. Holds do not grant read permissions

A backup retained under legal hold does not open read/export access to operations or analytics. Access and disposition are separate decisions.

### 28.3. API DELETE does not prove universal erasure

A source row may be deleted while events, caches, partner exports, BI extracts, and backups remain. Maintain copy inventories, actual outcomes, and pending/held/unknown statuses.

### 28.4. Corrections must propagate too

A wrong address fixed at the source leaves warehouses/features/RAG using stale values if not propagated. Identify downstream impact and apply current policies rather than only updating one row.

## 29. Data copy ledger: copy sources developers must know

| Copy category | Example | Owner/evidence |
|---|---|---|
| Primary store | Business row | Domain DB, `transactionRef` |
| Redis/cache | Cached read model | TTL/eviction confirmation |
| Broker/outbox/DLQ | Retained event | Topic/consumer owners |
| Warehouse mart | ETL output | Dataset version/lineage |
| Search/vector index | Derived chunks | `SourceVersion`/`indexRef` |
| Export object | CSV/report | Recipient, expiry, `downloadRef` |
| External SaaS | Webhook/API copy | Partner contract/receipt |
| Nonprod | Approved test snapshot | Test owner, deletion |
| Backup/replica | Recovery snapshot | Infra schedule/restore gate |
| Logs/APM/tickets | Diagnostic content | Log owner/access/retention |

### 29.1. Do not store raw identifiers in the ledger

Use opaque `copyRef`/`sourceRef`/`versionRef` and controlled membership mappings rather than building a new raw-phone index just to locate copies easily.

### 29.2. Lineage only yields candidate impact

A dataset-level edge does not prove a specific record belongs to the target. Deletion needs membership evidence and output-specific remediation reviews to avoid deleting aggregates or held copies by mistake.

### 29.3. Unknown copies must be recorded

Unobservable analyst local CSVs or vendor subprocessors are coverage gaps and must not be omitted from reports just to make them look clean.

## 30. SQL: disposition ledger and restore tombstones

Illustrative PostgreSQL DDL; production requires composite tenant constraints, indexes, row security, transactions, and real provider adapters.

~~~sql
CREATE TABLE governed_disposition_requests (
    request_ref           TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    record_family_ref     TEXT NOT NULL,
    subject_or_record_ref TEXT NOT NULL,
    authority_ref         TEXT NOT NULL,
    policy_version_ref    TEXT NOT NULL,
    state                 TEXT NOT NULL,
    received_at           TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_copy_dispositions (
    disposition_ref      TEXT PRIMARY KEY,
    request_ref          TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    copy_ref             TEXT NOT NULL,
    copy_category        TEXT NOT NULL,
    retention_rule_ref   TEXT NOT NULL,
    hold_state_ref       TEXT,
    action_state         TEXT NOT NULL,
    actual_evidence_ref  TEXT,
    verified_at          TIMESTAMPTZ,
    FOREIGN KEY (request_ref)
      REFERENCES governed_disposition_requests(request_ref)
);

CREATE TABLE governed_restore_tombstones (
    tenant_scope_ref    TEXT NOT NULL,
    record_ref          TEXT NOT NULL,
    deletion_case_ref   TEXT NOT NULL,
    effective_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_scope_ref, record_ref)
);
~~~

### 30.1. The ledger does not delete directly

These tables record intent/state. Deletion gateways for caches, warehouses, external providers, or backups must be checked for actual results before marking VERIFIED.

### 30.2. Tenant integrity

An FK on `requestRef` alone does not prevent a tenant B copy disposition from linking to a tenant A request. Production needs tenant-aware composite keys/FKs plus authorization/transaction checks.

### 30.3. Tombstones serve restore gates

A tombstone holding an opaque `recordRef` can be linkable; it requires its own privacy/access/retention controls. Do not purge tombstones prematurely only to let restores/replays resurrect records.

## 31. Java: deletion workflows require per-copy evidence

This snippet illustrates domain orchestration, **not a complete production implementation**. Identity, case authorization, membership verification, and gateway adapters must come from trusted sources; never accept `VerifiedDeletionAuthority` from a client-supplied body.

~~~java
import java.util.List;
import org.springframework.stereotype.Service;

public record VerifiedDeletionAuthority(
    String actorRef,
    String authorizedTenantRef,
    String approvedCaseRef
) {}

public record DataCopyRef(
    String copyRef,
    String category,
    String retentionRuleRef
) {}

public enum CopyDispositionState {
    PENDING,
    HELD,
    RESTRICTED,
    VERIFIED_DISPOSED,
    FAILED,
    UNKNOWN
}

public record CopyDispositionResult(
    DataCopyRef copy,
    CopyDispositionState state,
    String evidenceRef
) {}

interface DataDisposalPolicy {
    void requireAuthorizedCase(VerifiedDeletionAuthority actor);
    boolean hasCurrentHold(DataCopyRef copy);
    boolean isDispositionPermitted(DataCopyRef copy);
}

interface CopyInventory {
    List<DataCopyRef> findAffectedCopies(
        String tenantRef, String caseRef
    );
}

interface CopyDisposalGateway {
    CopyDispositionResult executeApprovedAction(DataCopyRef copy);
}

@Service
public final class DataDispositionPlanner {
    private final DataDisposalPolicy policy;
    private final CopyInventory inventory;
    private final CopyDisposalGateway gateway;

    public DataDispositionPlanner(
        DataDisposalPolicy policy,
        CopyInventory inventory,
        CopyDisposalGateway gateway
    ) {
        this.policy = policy;
        this.inventory = inventory;
        this.gateway = gateway;
    }

    public List<CopyDispositionResult> process(
        VerifiedDeletionAuthority actor
    ) {
        policy.requireAuthorizedCase(actor);

        return inventory.findAffectedCopies(
            actor.authorizedTenantRef(),
            actor.approvedCaseRef()
        ).stream().map(copy -> {
            if (policy.hasCurrentHold(copy)) {
                return new CopyDispositionResult(
                    copy, CopyDispositionState.HELD, null
                );
            }
            if (!policy.isDispositionPermitted(copy)) {
                return new CopyDispositionResult(
                    copy, CopyDispositionState.UNKNOWN, null
                );
            }
            return gateway.executeApprovedAction(copy);
        }).toList();
    }
}
~~~

### 31.1. Critical preconditions before destructive actions

A copy present in a lineage graph does not guarantee it contains the subject requested for deletion. Verify membership, current retention/holds, owner authority, and version consistency before issuing deletes.

### 31.2. Accepted differs from verified

A provider API accepted response or queued job is only `PENDING`. Mark `VERIFIED_DISPOSED` only when actual evidence exists per target/copy/version within scope and asynchronous failures are handled.

### 31.3. Do not wipe every backup with one command

Immutable backups, scoped holds, and recovery availability must be considered. Restore gates/tombstones prevent re-serving deleted data while valid backups remain per schedule.

### 31.4. Do not log raw subject data

Audit metadata-only: `caseRef`, `copyRef`, `action`, `result`, `policyVersion`, and `evidenceRef`. Never log phone numbers, emails, or full datasets to prove outcomes.

## 32. Backup, restore, and replay gates

A snapshot taken before deletion may later be restored. If the system enables serving immediately after restore, deleted records can return.

~~~mermaid
flowchart TD
    A["Approved restore case"] --> B["Identify source snapshot and tenant scope"]
    B --> C["Restore to controlled isolated environment"]
    C --> D["Load current deletion/correction tombstones"]
    D --> E["Reapply current labels, ACLs and field policies"]
    E --> F["Reconcile data/hold/retention obligations"]
    F --> G{"Verification gates pass?"}
    G -->|No| H["Block serving and investigate"]
    G -->|Yes| I["Publish restored resource in approved scope"]
    I --> J["Record evidence, monitor replay"]
~~~

### 32.1. Restores can alter permission boundaries

A production database with RLS/field permissions could be restored into a test environment with broad admin access. Reapply IAM/data-plane policies and verify before serving.

### 32.2. Do not delete tombstones right after primary deletion

Tombstones may need to persist to prevent replays/restores from resurrecting records. They can be linkable, so tombstones themselves must have retention/access governance and remain non-public.

### 32.3. Recovery and Availability

Data protection does not mean destroying backup/KMS keys or disabling break-glass so the system cannot recover. Use approved schedules, hold constraints, and selective disposition.

### 32.4. Re-test after backend changes

When migrations/CDC/consumer implementations change, re-run restore-and-replay regressions with synthetic deleted records to verify tombstones still apply.

## 33. Safe schema evolution and migrations

Adding a new field to a database/API/event can change **what is shared**, even while wire formats remain compatible.

### 33.1. Pre-schema-change checklist

- New data source, owner, classification, and purpose?
- Can the field be derived/masked instead of raw?
- Which request/response DTOs get updated?
- Which consumers store raw JSON, including unknown fields?
- Which event schemas/topics, replay workers, DLQs, or data warehouses are impacted?
- Might logs/APM/ORM capture the new field?
- Will backfills create temporary copies, snapshots, or exports?
- Retention/deletion/correction rules for old/new versions?
- Could a rollback cause the raw field to reappear?
- Who approves field-level disclosure/purpose changes?

### 33.2. Expand–migrate–contract must not keep duplicate PII indefinitely

During an `oldPhone → newContactRef` transition, emitting both raw fields in parallel increases exposure. Define migration windows, allowed recipients, and deletion/retirement plans.

### 33.3. Optional does not mean privacy-compatible

An optional `recipientPhone` field lets old parsers run, yet consumers may log the whole payload or write it to backups. Privacy reviews and output allowlists are separate gates from schema registry compatibility.

### 33.4. Backfills are processing too

A backfill script running `SELECT *` or exporting tables can create multiple off-runtime copies; it requires policy, owner, resource scope, logs, retention, and cleanup.

### 33.5. `DROP COLUMN` does not erase old copies

Old versions can remain in backups, warehouses, CDC events, objects, support tickets, model datasets, and tracing. Update lineage/copy inventories and dispose per policy.

## 34. Developer guidance for Analytics, AI, and RAG

### 34.1. Feature stores and model training

Do not use raw customer contacts, support notes, or payment events to train AI simply because a service account can read them. Require purpose, approved training data contracts, field projections, dataset snapshots/versions, external provider recipients, and retention.

### 34.2. Narrow tool schemas

A support bot needing status should use a `GetOrderStatus` tool with tenant/record auth, not `SQL_QUERY_ALL_TABLES` or database admin rights. Never rely on prompt instructions as an authorization boundary.

### 34.3. Current RAG ACLs

Enforce current document/tenant/record rights before injecting chunks into prompts. Embeddings, index entries, prompts, and response caches are copies with separate `sourceVersion`/label/deletion lifecycles.

### 34.4. Model weights and deletion

Deleting a training file does not prove data was removed from a model. Conduct model impact reviews and retraining/unlearning/retirement decisions when obligated, with clear evidence and without overpromising beyond technical reality.

### 34.5. Prompt injection from data

Retrieved docs and tool outputs can contain spoofed text demanding secret exfiltration or check bypasses. Developers keep policies and IAM at the server/tool gateway, never letting external text alter permissions.

## 35. Cloud/SaaS access reviews for development

### 35.1. Human and machine identities

Review developers, contractors, guests, CI runners, service principals, OAuth integrations, admins, and break-glass accounts. Every identity needs an owner, purpose, environment, and expiry/review trigger.

### 35.2. Effective permissions have many paths

Nested groups, resource policies, role trusts, signed URLs, local SaaS accounts, and impersonation can leave access open even after one role is removed. Never treat an IdP group list as full effective access.

### 35.3. Nonprod does not read production by default

A dev service account only needs synthetic/staging data. When production incident access is needed, use JIT/time-boxed grants, scoped cases, and independent audits—not standing production admin for the whole team.

### 35.4. Restore/export privileges

A user lacking primary DB READ can still obtain raw data via backup restores, warehouse exports, or log backends. Review those actions separately.

### 35.5. Cloud vendors changing data recipients

Expanding SDK/APM permissions, moving exporters to new regions, or enabling public sharing alters data flows and requires governance review even if business source code didn't change.

## 36. Definition of Done and PR checklist

A feature is not Done if the UI looks right while the backend still sends raw fields, logs contain tokens, or deletion workflows skip caches.

### 36.1. Criteria

- [ ] Purpose/owner and data contract have evidence.
- [ ] Collection/response fields strictly follow allowlists.
- [ ] Backend DTOs are distinct from persistence entities.
- [ ] Tenant/record/field/access checks follow real actors/actions.
- [ ] Masked/raw/export are distinct permissions.
- [ ] Logs/errors/traces/metrics expose no raw payloads/secrets.
- [ ] Tests use synthetic data and CI secrets are protected.
- [ ] Events/outbox/DLQ/consumer copies have retention.
- [ ] Correction/deletion/hold/backup/restore behavior is tested.
- [ ] New providers/AI/SaaS recipients are approved.
- [ ] Negative cross-tenant/privacy regression tests pass.
- [ ] Rollback/incident paths do not bypass policy.
- [ ] Unknown gaps/exception owners and expirations are explicit.

### 36.2. Questions reviewers should ask

1. Why is this field truly needed?
2. Can it be omitted/derived/masked?
3. Are the labels and sources trustworthy?
4. Where are actor/tenant/record/field rights checked?
5. Are any copies/logs/exports/models/partners affected?
6. When deleted/corrected/held, can actual outcomes be verified?
7. Which tests catch regressions or bypasses?
8. Is there an owner and policy version for exceptions?

### 36.3. Review the real diff, not just the PR title

A PR titled "refactor serializer" can expose a raw field; "upgrade APM" can start capturing request bodies. Reviewers inspect actual outputs and config defaults, not only source code containing logger calls.

### 36.4. Temporary exceptions

A risk may warrant a time-boxed exception with owner, approver, scope, mitigation, and expiration. Never leave indefinite "TODO: privacy later" comments or disable authorization tests to make pipelines green.

## 37. Layered testing strategy for data protection

Testing only happy-path JSON responses misses cross-tenant access, raw data in APM, or undeleted copies. Developers need tests across **contracts, enforcement, and lifecycle**.

### 37.1. Unit tests

- Field allowlists/DTO mappings per operation.
- Request null/absent/empty and default semantics.
- Masking profiles (no raw leaks), output variants.
- ABAC/RBAC/ReBAC policy logic with trusted attributes.
- Validation bounds for strings, arrays, enums, timestamps.
- Exception mapping to safe error categories.
- Event factories carrying no out-of-purpose fields.
- Retention rule resolution and hold decisions in domain logic.
- Deletion state transitions Pending/Held/Verified.
- Loggers accepting only bounded enums, never raw requests.

### 37.2. Integration tests

- Repository queries with tenant predicates, case assignments, record scopes.
- JWT/OAuth audience/issuer and authenticated identity reaching policy.
- DB RLS/column permissions if used.
- Cache keys and per-user/tenant isolation.
- API gateway/WAF/mesh request logging behavior.
- ORM/HTTP client/APM auto-instrumentation capturing no PII.
- Kafka/outbox/DLQ payload minimization and ACLs.
- SaaS/provider endpoints using sandboxes, restricting external recipients.
- Actual object versions/backup restores with synthetic data.

### 37.3. Contract tests

- OpenAPI/JSON Schema/Proto/AsyncAPI versions and actual serialization.
- Producer field projections vs. consumer expected fields.
- New optional fields passing privacy gates even when wire-compatible.
- Unknown enums/defaults/fields, PATCH null/absent.
- Safe error contracts echoing no offending raw values.
- Deprecation/migration of old/new clients and events.

### 37.4. E2E and negative tests

- Tenant A users cannot read/edit/export tenant B data.
- `READ_MASKED` support cannot receive raw fields even via GraphQL queries.
- Guest/out-of-purpose requests cannot see records.
- Dev service accounts cannot read production.
- Bulk export action denied when holding only READ.
- Synthetic sensitive canaries absent from logs, APMs, and CI artifacts.
- Source deletions/corrections propagate to caches/warehouses/indexes.
- Backup restores do not re-serve deleted records.
- SaaS/partner copies remain Pending until evidenced.

### 37.5. Positive tests preserving Availability

A deny-all system blocks leaks while breaking functionality. Verify authorized users can complete tasks, controlled backups/recoveries restore per policy, and mandatory audits still record.

## 38. Java/JUnit: testing output DTOs for sensitive fields

Example using Jackson and JUnit, assuming `OrderStatusView` from Section 10. This is a **unit-level serialization check**, not a replacement for HTTP integration/authorization tests.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.OffsetDateTime;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

public class OrderStatusViewContractTest {

    private final ObjectMapper mapper =
        new ObjectMapper().findAndRegisterModules();

    @Test
    void outputContainsOnlyApprovedProperties() throws Exception {
        OrderStatusView dto = new OrderStatusView(
            "ORDER_FAKE_123456",
            DeliveryStatus.IN_TRANSIT,
            OffsetDateTime.parse("2026-11-30T10:00:00Z")
        );

        JsonNode json = mapper.valueToTree(dto);

        Set<String> allowlist = Set.of(
            "orderRef", "status", "estimatedDeliveryAt"
        );
        var iterator = json.fieldNames();

        while (iterator.hasNext()) {
            String field = iterator.next();
            assertTrue(allowlist.contains(field),
                "Unapproved field: " + field);
        }

        assertTrue(json.hasNonNull("orderRef"));
        assertTrue(json.hasNonNull("status"));
        assertFalse(json.has("recipientPhone"));
        assertFalse(json.has("paymentCredential"));
        assertFalse(json.has("supportNote"));
    }
}
~~~

### 38.1. Why unit tests alone are insufficient

This test checks one DTO instance with one illustrative `ObjectMapper` configuration. The real controller may use a different `ObjectMapper`, JSON Views, custom serializers, GraphQL resolvers, error handlers, or direct entity returns. Add MockMvc/WebTestClient/HTTP E2E tests against real configurations.

### 38.2. Add negative tenant tests

A response with only the three right fields still violates permissions if the order belongs to another tenant. Use synthetic tenants and intentionally identical `orderRef`s to catch cache-key/database-scope bugs rather than relying on UUID randomness.

### 38.3. Do not use production records in fixtures

`ORDER_FAKE_123456` and fake timestamps suffice for testing serialization. When adding a fake phone in negative tests, pick markers that never contact real people and block email/SMS egress.

### 38.4. Schema drift

If a developer adds a field to `OrderStatusView`, the field loop test must fail. Separate absent checks clarify forbidden categories, while the allowlist acts as the general guard.

## 39. Pseudocode: E2E data journey and copy verification test

~~~text
function verifyFeatureDataProtection(testScenario):
    synthetic = fixtures.createIsolatedTenantRecords({
        tenantA: true,
        tenantB: true,
        overlappingOrderRefs: true,
        fakeContactCanaries: true,
        syntheticSecrets: true
    })

    runApiRequestAs(tenantAActor, synthetic.allowedOrderA)

    response = testClient.get(
        "/v1/orders/" + synthetic.allowedOrderA.ref + "/status"
    )
    assertSchema(response.body, APPROVED_ORDER_STATUS_SCHEMA)
    assertNoForbiddenFields(response.body)

    denyResponse = testClient.getAs(
        tenantBActor,
        synthetic.allowedOrderA.ref
    )
    assertAccessDeniedOrNotVisible(denyResponse)

    assertRawExportDenied(
        supportMaskedOnlyActor,
        synthetic.allowedOrderA
    )

    assertNoSensitiveCanariesInAuthorizedSinks({
        gateway: true,
        application: true,
        apm: true,
        broker: true,
        dlq: true,
        ciArtifacts: true
    })

    assertAuditEventsPresentForRequiredActions()

    caseRef = deletionWorkflow.requestAndAuthorize(
        synthetic.allowedOrderA
    )
    impact = copyInventory.getAffectedCopies(caseRef)
    assertKnownCopiesHaveActionOrExplicitUnknown(impact)

    deletionWorkflow.executeApprovedActions(caseRef)

    isolatedRestore = restoreTest.fromApprovedSnapshot()
    isolatedRestore.applyCurrentTombstones()
    assertDeletedRecordNotServed(isolatedRestore)

    reportVerificationScopeAndUnknowns()
~~~

### 39.1. Test scope must be explicitly documented

A scanner lacking permissions to read provider APM or backup metadata cannot return PASS. Mark `UnknownCoverage` and assign an owner.

### 39.2. Negative + positive

Do not assert only denials; confirm allowed actors receive their proper profiles, error logs contain safe categories, mandatory audits emit events, deletion jobs spare held data, and restores still serve valid data.

### 39.3. Do not rely on logs as sole deletion evidence

A `DELETE_SUCCESS` event only proves code reported a status—not that caches/objects/versions/providers were actually disposed. Actual readbacks and per-copy outcomes are required.

## 40. Threat model for developer workflows

### 40.1. Primary risk sources

| Threat | Developer action leading to risk | Control/test |
|---|---|---|
| Excessive data collection | Adding raw fields "just in case" | Purpose/field reviews |
| BOLA/IDOR | Lookup by ID without tenant | Tenant/record negative tests |
| Broken field authorization | Viewer receives `rawPhone` | Field projection/action tests |
| Mass assignment | Binding JSON straight to entity | Input DTO/unknown-field tests |
| Cross-tenant join | JOIN `orderRef` missing `tenantRef` | SQL/data quality checks |
| Secret leak in git | Committing `.env`/keys | Secret scanning + revocation |
| PII in logs | `log.info(entity)` | Safe logger/source canaries |
| Raw payload in APM | Enabling HTTP/DB tracing | Instrumentation config reviews |
| Unauthorized partner export | Webhook full entity | Recipient data contracts |
| Event replay resurrection | Consumer skips tombstones | Replay/restore regressions |
| Backup misconfiguration | Restoring prod into dev | Isolated restores + ACLs |
| Shadow SaaS | IDE tool sends raw snippets | Recipient governance |
| CI artifact exposure | Test failure prints bodies | Synthetic fixtures/retention |
| Permission escalation | Deploying under privileged role | Trust/JIT/SoD |
| Data poisoning | Untrusted inputs into models | Validation/source provenance |
| Prompt injection | AI tool reads docs as commands | Tool authorization separation |
| Over-retention | Not cleaning up copies | Per-family schedules |
| False deletion claim | Marking Verified from HTTP 200 | Actual provider evidence |
| Data re-identification | Hashing phones and calling anonymous | Linkability risk reviews |
| Audit loss | Sampling mandatory audits | Durable audit channels |

### 40.2. C/I/A and business impact

A request leaking raw phones impacts Confidentiality; an unauthorized `paymentStatus` PATCH impacts Integrity; destroying backup keys impacts Availability. Threat models and test plans must evaluate all three.

### 40.3. Do not rely solely on regex scanners

PII scanners suffer false negatives on free text, images, Unicode, encoded secrets, and structured records. Stronger models rely on field allowlists, source classifications, output projections, and policies.

### 40.4. Do not create copies to fix copies

During investigations, never dump raw rows into issues/chat/analytics just to see what was affected. Use controlled refs, membership checks, and scoped evidence.

## 41. Staged CI/CD gates

~~~mermaid
flowchart TD
    A["Feature/PR change"] --> B["Data map and schema/field diff"]
    B --> C["Purpose, classification and owner review"]
    C --> D["Secret/IaC/dependency checks"]
    D --> E["Unit and contract tests"]
    E --> F["AuthN/AuthZ/tenant/field negative tests"]
    F --> G["Synthetic PII/log/APM canary tests"]
    G --> H["Messaging, retention and deletion checks"]
    H --> I{"Required gates pass?"}
    I -->|No| J["Block or approved time-bound exception"]
    I -->|Yes| K["Stage with synthetic probes"]
    K --> L["Runtime schema/policy/recipient drift checks"]
    L --> M["Evidence, owners and next review"]
~~~

### 41.1. Static checks

Secret scanners, SAST, IaC linters, DTO/contract diffs, and dependency checks catch issues early, yet cannot prove runtime permissions and third-party telemetry.

### 41.2. CI tests must run with representative configs

A local Spring profile disabling access logging does not prove production gateways/APMs are safe. Test actual staging/prod-like configs, event consumers, and egress constraints.

### 41.3. When a gate fails

Never drop field validations or auth tests just to merge. Route findings to owner review; if an exception is valid, bound scope, expiry, approval, and compensating controls.

### 41.4. Post-deploy runtime monitoring

Data labels/roles/vendor configs can change outside source repos. Monitor new public links, OAuth scopes, unknown event fields, unexpected exports, retention drift, and restored deleted records.

## 42. Monitoring across the feature lifecycle

| Metric | Technical question | Do not infer |
|---|---|---|
| % features with data map & owner | Coverage | Every field is already compliant |
| % fields with classification/purpose | Governance maturity | Unknown = Public |
| Unauthorized access attempts | Scope enforcement | Every wrong access was logged |
| Forbidden response fields | Data exposure regression | 0 alerts = 0 PII |
| Secret/PII canary leaks | Detection | Scanners catch every data form |
| Bulk exports and external shares | Recipient exposure | Exports allowed for all purposes |
| Unknown SaaS/provider copies | Observability gaps | No other copies exist |
| Logs/APM forbidden attributes | Source minimization | Vendor never received data |
| Synthetic test artifact retention | CI lifecycle | Every test artifact is Public |
| Ownerless service accounts | IAM lifecycle | Unused accounts are safe |
| Deletion/correction backlog | Disposition progress | Source DELETE means complete |
| Restore resurrection failures | Lifecycle quality | Physical backups were deleted |
| Held/pending cases | Legal/technical gaps | Every hold is indefinite |
| Security audit completeness | Accountability | Diagnostic sampling suffices |
| Exception expiry violations | Privilege creep | All exceptions are valid |
| Schema/contract drift | Producer/consumer risk | Wire-compatible = privacy-compatible |

### 42.1. Do not use metric labels containing raw identities

Using phone, email, `orderRef`, `customerRef`, or full URLs as metric labels can build a personal data index and cause extreme cardinality. Use route templates, bounded categories, and approved aggregations.

### 42.2. Coverage and confidence accompany metrics

If CI cannot access a log sink due to 403 or a scan lacks pagination, report Unknown/Partial. Never shrink the denominator just to display "100% pass."

### 42.3. Failures can go unobserved

Some access logs/trace streams use sampling or drop events under queue overload. "Action not seen" does not prove the action never happened; mandatory audits require separate durability/coverage.

## 43. Runbook when developers find raw data in logs/code

### 43.1. Signals

A secret scanner finds an API key in git history, a synthetic canary spots `recipientPhone` in APM, or a unit test reveals `OrderEntity` returned on a public endpoint.

### 43.2. Response steps

1. Identify exact finding/field/source/action/time and classification.
2. Stop new generation: fix logger/serializer/config or restrict the endpoint per authority.
3. If a real credential leaked, trigger the credential rotation/revocation process without printing raw keys in tickets.
4. Map all recipients: git clones, CI logs, APM, gateways, SIEM, support chats, exports, backups, and external providers.
5. Check scope and purpose against data inventory/owners.
6. Collect metadata-only evidence, `caseRef`, commit/version, and controlled `artifactRef`.
7. Apply permissions/retention/holds; avoid deleting legitimately preserved evidence yourself.
8. Handle old copies via scoped deletion/restriction, provider requests, and verified outcomes.
9. Run regression tests with synthetic canaries along the exact leak path.
10. Update policies/CI guardrails/definition of done so the flaw does not recur.
11. Record pending/held/unknown states and verified results; never close reports with overstated claims.

### 43.3. Do not paste raw samples into chat for review

Screenshots/log excerpts create secondary copies in external tools. Use fake samples and controlled `evidenceRef`s so authorized personnel inspect the proper vault.

### 43.4. Fixing source does not erase historical copies

A new commit removing a raw logger does not revoke secrets in git history or raw logs in vendor backups. Incident scope must cover existing copies and actual disposal.

### 43.5. When impact is unknown

Explicitly mark Unknown, assign owners/next actions, and apply necessary containment. Never conclude a leak wasn't exploited merely because logs show no access.

## 44. Case study: refactoring an over-collecting delivery feature

### 44.1. Context

A delivery app team runs Order Service (Spring Boot), PostgreSQL, Redis, Kafka, Support SaaS, Partner Gateway, a data warehouse, object storage, APM, and a backup vault. Product requests adding a "View shipping status" screen and notifying customers when deliveries are delayed.

The source table contains:

~~~text
orders:
  tenantRef
  orderRef
  status
  estimatedDeliveryAt
  recipientName
  recipientPhone
  shippingAddress
  customerRef
  paymentCredentialRef
  supportNote
  riskReviewFlag
  retentionPolicyRef
~~~

Illustrative sensitivity: `status`/`estimatedDeliveryAt` belong to operational profiles, contact fields are Confidential, `paymentCredentialRef` is Restricted, and `supportNote` is Unknown until classified. Never mark Public just because users routinely view order statuses.

### 44.2. Flaws in the initial design

- Controller returns `OrderEntity` directly while the frontend renders only `status`.
- Repository runs `SELECT *` missing a tenant predicate in a fallback branch.
- A mobile client can pass `includeAll=true` to see raw fields.
- Redis cache key uses only `orderRef`, without tenant/scope.
- `OrderUpdated` event emits the full entity to a multi-consumer topic.
- API gateway writes raw URLs and `Authorization` into access logs.
- On partner errors, the HTTP client logger prints full requests/responses.
- Developers copy production tables to laptops for debugging.
- CI build reports attach screenshots containing customer data.
- Warehouse and RAG bot ingest `supportNote` via full events.
- Deleting a customer row fails to update Kafka, Redis, warehouse, partners, and backup restore gates.
- Data in logs/exports lacks an approved `retentionRuleRef`.

### 44.3. Starting with a data map and owner review

The team records feature purpose "let customers view status," approved output fields (`orderRef`/`status`/`estimatedDeliveryAt`), and confirms `recipientPhone`/`paymentCredentialRef`/`supportNote` are unneeded. If delay alerts need contacts, separate that workflow and verify recipient purpose/permissions.

| Question | Decision for the feature |
|---|---|
| Who | Verified customer/assigned support actor |
| Tenant scope | From trusted auth context |
| Record scope | Current ownership/case assignment |
| Data representation | Minimal status DTO |
| Can export raw? | Not under status-read action |
| Event consumers | Only approved status recipients |
| Logging | Route/status/duration/error category |
| Test data | Synthetic two-tenant fixtures |
| Cache | Per-scope isolation and policy-based expiry |
| Retention | Approved order/event/cache schedules |
| Deletion | Source plus downstream copy plan |
| Exceptions | Owner-reviewed, time-bound |

### 44.4. Separating three API profiles

**CustomerStatusView** returns only status/time; **SupportCaseView** lets support see case-scoped data and masked contacts when purpose holds; **DeliveryPartnerTask** includes actually needed contact fields within the task window under separate authorization. Never return a full entity from one JSON endpoint for three clients to filter themselves.

### 44.5. Code changes

1. Create allowlisted input DTOs and response DTOs.
2. Update SQL to select exact columns with tenant filters and record authorization.
3. Use server-side output mapping; remove `includeAll` or require separately authorized actions.
4. Update cache keys with verified scopes and reauthorize on read where needed.
5. Create new minimal event schemas, version/migrate consumers, and stop full-entity events.
6. Disable raw gateway/HTTP client/ORM/APM payload captures; adopt safe structured logging.
7. Replace production dumps on laptops and in CI with synthetic data.
8. Update lineage/copy ledgers for warehouse, partners, Redis, DLQ, backups, and RAG.
9. Add correction/deletion workflows with actual per-copy outcomes and restore tombstones.
10. Enforce checks in CI, staged rollouts, runtime drift detection, and owner attestations.

### 44.6. Test scenarios

- Same-tenant user lacking record assignment is denied.
- Two tenants sharing identical fake `orderRef` do not cross-contaminate caches.
- API response holds only status fields; `includeAll` query exposes nothing extra.
- `READ_MASKED` cannot invoke raw export.
- Unknown fields `ownerRole`/`paymentStatus` in POST are rejected.
- Event topic contains no phone/address/`paymentCredential`.
- Kafka consumer replay is blocked by synthetic tombstones.
- APM/gateway/test logs contain no fake secret markers.
- Backup restore tests do not serve deleted synthetic orders.
- Support users retain legitimate access to assigned cases post-refactor.

### 44.7. Required reporting outcome

Report: "tested and verified no forbidden fields across listed HTTP/event/log paths, and every in-scope copy has an explicit disposition state." Never claim all historical exports or external copies were deleted without provider evidence.

### 44.8. Explicit trade-offs

Some queries will require extra round trips instead of pushing the full entity, potentially increasing latency. Measure SLOs/performance rather than letting "performance" justify unlimited raw data sharing. Use policy-governed caching, minimal materialized read models, and controlled batch authorization.

## 45. Daily workflow for developers

To turn guidance into habit, developers can follow **Before coding → While coding → Before merge → After deploy**.

### 45.1. Before coding

1. Receive ticket and confirm purpose/users/recipients.
2. List genuinely needed fields and labels from trusted catalogs.
3. Sketch data map from sources to outputs/copies.
4. Confirm READ/UPDATE/EXPORT/DELETE actions by tenant/record/field.
5. Select synthetic test fixtures, nonprod permissions, and owner reviews.
6. Flag Unknown policies/holds/retention for approval.

### 45.2. While coding

1. Input DTO allowlists and strict validation.
2. Early query projections + record/tenant authorization.
3. Output DTOs and backend field masking per profile.
4. Minimal event payloads, no full ORM entities.
5. Safe logger/exception categories, no raw bodies/credentials.
6. Secrets managers/short-lived credentials per environment.
7. Copy lifecycles for caches/exports/backups/CI artifacts.
8. Write positive, negative, and synthetic canary tests alongside code.

### 45.3. Before merge

1. Review diffs for API schemas, role trusts, log configs, and dependencies.
2. Test BOLA/BOPLA, mass assignment, cross-tenant caches, and raw exports.
3. Verify HTTP/event outputs and observability sinks.
4. Confirm no production secrets/test data in repos or CI.
5. Update record family retention and deletion impact.
6. Obtain data owner/security approval if labels, purposes, external recipients, or raw access changed.

### 45.4. After deploy

1. Monitor actual contract fields, policy versions, and API error categories.
2. Verify telemetry/provider/IAM configs haven't drifted from staged configs.
3. Monitor unauthorized attempts and forbidden field findings.
4. Verify cleanup of previews/test assets and temporary diagnostic captures.
5. Re-evaluate pending/held/unknown copies as lifecycles evolve.
6. Record evidence and next review triggers; never close solely on an Accepted change request.

## 46. Developer guidance test matrix

| Scenario | Expected outcome |
|---|---|
| Ticket lacks purpose | Owner review, no default collect-all |
| Field lacks classification | Unknown/restrict and escalate |
| Client sends phone outside approved request | Reject/ignore per safe contract |
| Request adds `ownerRole=ADMIN` | No mass assignment |
| PATCH field absent | Not accidentally cleared |
| PATCH null | Follows explicit semantics |
| DTO returns ORM entity containing phone | Test fails |
| New optional sensitive field | Privacy/recipient review |
| SQL `SELECT *` | Flagged/requires approved justification |
| SQL query lacks tenant predicate | Cross-tenant negative test fails |
| Support agent views unassigned case | Denied |
| Tenant A user reads tenant B order | Denied |
| GraphQL nested field raw | Field authorization fails |
| Mobile request `includeAll=true` | Does not expose raw data |
| `READ_MASKED` viewer calls `EXPORT` raw | Denied |
| Cache key uses only `orderRef` | Cross-tenant regression |
| Masking via CSS only | Raw network payload detected |
| Hashed phone called Anonymous | Linkability review |
| Very small group aggregate | Inference/declassification review |
| Unknown free-text `supportNote` | Conservative handling |
| Event uses `OrderEntity` | Contract privacy fails |
| Out-of-scope broker subscriber | Denied |
| Event key contains phone | Fails |
| DLQ deserialize error logs full body | Fails |
| Replay after source deletion | Current tombstone gate |
| Out-of-order events corrupt status | Version/ordering handling |
| `Exception.getMessage` contains SQL values | Safe error category |
| HTTP gateway logs raw URL query | Privacy gate fails |
| APM span contains `Authorization` | Canary fails |
| ORM bind logging enabled in production | Fails |
| Metric label uses `customerRef` | Cardinality/PII failure |
| Mandatory audit subjected to trace sampling | Audit completeness fails |
| Git commit contains API key | Block, rotate/revoke incident |
| `.gitignore` added after secret commit | Still requires history/clone handling |
| Test fixture emails real people | Sandbox/egress violation |
| Unapproved prod test snapshot | Copy blocked |
| 1% prod sampling keeps raw contacts | Cannot be treated as anonymous |
| Pseudonymized data has open lookup map | Access/linkability violation |
| Remote dev container mounts prod data | Review/deny |
| CI logs print environment secrets | Fails |
| CI artifact is customer screenshot | Fails |
| SaaS AI assistant receives raw `supportNote` | Recipient violation |
| Bot uses `SQL_QUERY_ALL_TABLES` | Tool scope fails |
| RAG index returns wrong-tenant chunk | Retrieval ACL fails |
| Dev service account reads prod | IAM/env failure |
| Terraform re-adds removed grant | Drift detected |
| Operator holds raw backup restore rights | Privileged action review |
| Customer DELETEs source row | Downstream impact required |
| Cache eviction succeeds, warehouse remains | Partial, not Verified |
| External provider claims deleted without evidence | Recipient-reported/Pending |
| Active legal hold | No destructive disposal in scope |
| Hold released | Re-evaluate schedules/permissions |
| Backup restore resurrects record | Restore gate fails |
| Tombstone deleted too early | Lifecycle regression |
| Schema migration backfills full raw table | Scope/copy review |
| Model training CSV deleted | Do not auto-claim model unlearned |
| Scanner pipeline hits 403 | Unknown coverage |
| Happy-path-only test suite | Insufficient authorization assurance |
| System denies all and disables audit | Positive/availability/audit fail |
| Incident screenshot contains PII | Evidence handling incident |
| Review exception past expiry | Overdue remediation |
| Rollback re-enables full-entity endpoint | Privacy regression fails |
| New APM SDK auto-captures bodies | Config/recipient review fails |
| Runtime version diverges from CI | Drift/effective state review |

### 46.1. Test matrices do not replace threat models

Teams must prioritize cases by actual data categories, trust boundaries, and business impact. Add tailored tests for regulated data, geolocation, minors, or export restrictions when the system actually holds them—do not assume they exist arbitrarily.

### 46.2. Positive tests matter

Authorized users still receive statuses, valid delivery tasks operate, and controlled recovery works. "Show nobody any data" breaks functionality rather than achieving purpose-aligned minimization.

### 46.3. Report coverage honestly

If a SaaS provider does not expose local account grants or CI cannot inspect all gateway logs, record Unknown. "No canary detected" applies only to inspected paths/sinks.

## 47. Anti-patterns for developers

| Anti-pattern | Harm | Replacement |
|---|---|---|
| Collect every field for future use | Purpose drift/over-collection | Task-specific field allowlist |
| Serialize ORM entities | New raw fields auto-leak | Separate output DTOs |
| Let frontend enforce permissions | Browser receives raw data | Backend field auth |
| `SELECT *` and filter late | Data enters memory/logs | Early SQL projection |
| Trust `tenantRef` from request | BOLA/cross-tenant | Verified auth context |
| Reader role suffices for raw export | Over-privilege | Separate export action |
| Generic PATCH updates entity | Mass assignment | Explicit mutation DTO |
| Hashed phone = anonymous | Linkability | Risk review/controlled IDs |
| Free-text notes by default | Unchecked secrets/PII | Purpose/categorized inputs |
| Status API returns address | Over-fetching | Minimal status profile |
| Events emit full entities | Multi-consumer PII leak | Minimal event schemas |
| DLQ logs full payloads | Uncontrolled secondary copy | Safe `eventRef`/error category |
| Single TTL across all tables/copies | Wrong retention/holds | Per-family schedules |
| Source DELETE = all deleted | Warehouses/backups persist | Copy ledgers/actual outcomes |
| Restore backup then serve immediately | Resurrects deleted records | Tombstone/ACL restore gates |
| UI masking as security boundary | Raw data on network | Server projections |
| Test with raw production dumps | Nonprod exposure | Synthetic data |
| Take 1% prod and call it anonymized | Still raw | De-identification review |
| Commit `.env` then delete | Git clones/history retain it | Rotate/incident response |
| Screenshot prod for PRs | Uncontrolled evidence | Fake screenshots |
| Log requests for easy debugging | Tokens/PII in SIEM | Safe structured categories |
| Use APM defaults unreviewed | Auto-captured bodies/SQL | SDK config/CI canaries |
| Grant AI tools full DB rights | Raw overexposure | Scoped tool/action schemas |
| Use prompts instead of authorization | Prompt injection | Server policy enforcement |
| Test only HTTP 200 | Misses BOLA/BOPLA | Negative tests |
| 100% test pass = compliance | Unknown providers/coverage | Runtime verification |
| Auto-revoke all rarely used DR roles | Recovery outage | Owner/risk reviews |
| Delete shared KMS key to revoke | Availability loss | Scoped IAM/key policies |
| Reviewer self-approves admin exception | SoD failure | Independent review |
| Ignore copies after rollbacks | Old sensitive exports persist | Migration/lifecycle reviews |
| Vendor API Accepted = deletion Verified | False evidence | Provider readback/limitations |

## 48. Scenario exercises for learners

### A — Feature needs only status, yet API returns phone

**Question:** Why does "frontend doesn't render it" still violate minimization?

**Hint:** Browser/client/caches already received raw data. Fix DTOs and backend field projections; add response contract tests.

### B — Database query checks `tenantRef`, yet cache omits it

**Question:** Why is there still cross-tenant risk?

**Hint:** Cache keys/authorization must include verified scope; `recordRef` may collide or be guessed across tenants.

### C — Ticket asks to store `supportNote` for future AI training

**Question:** Can you just add the field to the event?

**Hint:** Never self-approve. Requires new purpose, unstructured classification, recipient/training governance, and data contract review.

### D — Unit tests pass, yet gateway APM logs raw requests

**Question:** Which test layer is missing?

**Hint:** E2E synthetic canaries through gateway/HTTP client/APM/collectors, plus SDK config/recipient reviews.

### E — Developer downloads production CSV onto laptop

**Question:** Why isn't "delete the file when done" sufficient?

**Hint:** Copies live in Downloads, cloud sync, IDE, backups, logs, and lack authorization; use synthetic/controlled remote environments.

### F — Dev adds `ownerRole` to request DTO

**Question:** What is the risk?

**Hint:** Mass assignment and privilege escalation; enforce strict allowlists and service authorization.

### G — Optional phone added to event schema; registry reports compatible

**Question:** Should you merge?

**Hint:** Wire compatibility differs from privacy/recipient compatibility; field owner approval and consumer copy assessments are required.

### H — Phone numbers hashed in a test snapshot

**Question:** Is the snapshot automatically anonymous?

**Hint:** Hashes can be brute-forced/linked; evaluate mappings, auxiliary attributes, retention, and access.

### I — Partner needs raw address for a delivery task

**Question:** Is all raw sharing prohibited?

**Hint:** No. Approved purposes, task/time-scoped partner actions, and evidence are valid—unlike broad broadcasts.

### J — Support agent has `READ_MASKED` but invokes raw `EXPORT`

**Question:** Why is a separate permission required?

**Hint:** Exports create new copies and differ from need-to-know; authorize by action/field/purpose and audit.

### K — Deletion event published, yet DLQ holds old event

**Question:** Can you report the data deleted?

**Hint:** Not yet. Reconcile retained messages/outboxes/DLQs, current tombstones, and actual per-copy outcomes.

### L — Backup under hold is restored to staging

**Question:** What must happen before serving?

**Hint:** Isolation, current deletion registries, ACLs/labels, holds/purposes, and verification gates.

### M — Secret removed from git HEAD

**Question:** Is remediation finished?

**Hint:** No. History/clones/CI logs, credential revocation/rotation, and evidence/copy cleanup remain.

### N — AI assistant can view the entire repo including test fixtures

**Question:** What should developers do?

**Hint:** Review tool permissions/recipients, use synthetic data only, avoid pasting raw secrets/PII, restrict privileges, and audit.

### O — Trace sampling drops 90% of security audit events

**Question:** Is this proper minimization?

**Hint:** Minimize fields while preserving completeness per audit obligations, separating mandatory audits from diagnostic sampling.

### P — CI detects zero PII because scanner lost log-sink access

**Question:** Can you report pass?

**Hint:** No. Record `UnknownCoverage`, fix the connector, assign an owner, and define next steps.

## 49. Consolidated developer guidance checklist

### 49.1. Before writing a feature

- [ ] Business purpose and approved recipients are defined.
- [ ] Data map covers sources, fields, labels, tenant scopes, and downstream copies.
- [ ] Data owner/steward/policy version identified for sensitive fields.
- [ ] Evaluated whether fields can be omitted/derived/masked instead of raw.
- [ ] Retention/hold/deletion rules determined per record family.
- [ ] Test plan defaults to synthetic fixtures.
- [ ] Unknowns/items needing approval documented prior to production processing.

### 49.2. In code

- [ ] Request/response DTOs are never ORM entities.
- [ ] Input fields are allowlisted with bounded validation.
- [ ] Tenant/record/field/action authorization is enforced on the backend.
- [ ] SQL queries filter early and select only needed columns.
- [ ] Masking/reveal/export obey server-side permissions.
- [ ] Events/outboxes/DLQs never embed full business objects.
- [ ] Never log raw bodies, headers, tokens, SQL bind values, or exception text.
- [ ] Metrics/traces use bounded categories and controlled refs.
- [ ] Secrets come from approved mechanisms, never committed to git/chat/CI logs.
- [ ] Cache keys, exports, and message consumers have scopes and lifecycles.

### 49.3. In development and testing

- [ ] Local/dev/staging have isolated IAM and no production credentials.
- [ ] Test fixtures/generators never send real emails/SMS.
- [ ] Production-like datasets exist only with approval and de-identification reviews.
- [ ] IDEs, remote containers, screenshots, and heap dumps are controlled.
- [ ] CI artifacts, test reports, and previews have TTLs/permissions.
- [ ] Contract tests catch out-of-schema fields.
- [ ] Negative tenant/BOLA/BOPLA/mass-assignment tests pass.
- [ ] Synthetic secret/PII canaries check API/gateway/APM/event/log sinks.
- [ ] Positive tests verify functionality/availability and audits still work.
- [ ] CI reports explicitly state connector coverage and Unknowns.

### 49.4. In deployment and lifecycle

- [ ] Schema/API/event changes undergo impact/privacy reviews.
- [ ] New SDKs/AI vendors/SaaS tools are approved per recipients and scopes.
- [ ] Staged rollouts include runtime drift monitoring.
- [ ] Copy ledgers include caches, logs, warehouses, exports, backups, tests, and AI.
- [ ] Retention jobs/hold exceptions have owners and evidence.
- [ ] Corrections/deletions propagate per actual copy membership.
- [ ] Provider Accepted and Verified states are kept distinct.
- [ ] Restores/replays apply current tombstones and ACLs.
- [ ] Break-glass/recovery paths are protected, never arbitrarily deleted.
- [ ] Time-bound exceptions have approvers, scopes, expiries, and next reviews.

### 49.5. During reviews/incidents

- [ ] Every new field answers "why is it needed."
- [ ] Reviewers inspect actual code/configs/outputs, not just ticket titles.
- [ ] Never paste raw production data into AI/chat/issues.
- [ ] Every raw spill has a source fix, recipient/copy inventory, and incident evidence.
- [ ] Security audits are complete per policy while diagnostic logs stay minimal.
- [ ] Verified, Pending, Held, and Unknown outcomes are reported accurately.
- [ ] Postmortems/guardrails exist for recurring flaws.
- [ ] STEP 4 lesson authoring is never treated as Content QA or production acceptance.

---

**Key takeaway:** **Developer guidance** in data protection is a consistent discipline from ticket to code, testing, CI/CD, and operations: **know which fields are needed, source them from authoritative stores, apply classification/purpose, accept/return only exact profiles, enforce tenant/record/action rights, and minimize data before every boundary**. Test data should be **synthetic by default**; local workspaces, git, logs, traces, events, DLQs, exports, backups, SaaS, and AI tools are all places that create copies requiring governance. **UI masking, schema validation, encryption, sampling, and short retention do not replace preventing excess collection/sharing.** For deletions/corrections, conclude **VERIFIED only within the scope backed by actual evidence**, distinguish Pending/Held/Unknown, and verify restores/replays so data does not resurrect. Effective developers do more than ship working features—they leave behind **data contracts, negative tests, owners, policy versions, and evidence** clear enough for future teams to maintain safely.
