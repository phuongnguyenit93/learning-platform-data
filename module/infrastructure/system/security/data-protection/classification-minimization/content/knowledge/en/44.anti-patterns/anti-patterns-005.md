# Labels Without Controls

Within the **Anti-pattern** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **"Labels Without Controls"** describes an architectural and operational flaw: an organization has inventoried and labeled data sensitivity—such as `Public`, `Internal`, `Confidential`, or `Restricted`—yet **lacks rules and trustworthy enforcement points that turn labels into concrete protective behavior**. A system can flash a `Restricted` badge on a dashboard while its API returns raw phone numbers to any authenticated account, a service account bulk-exports CSVs, the logging pipeline writes full bodies verbatim, caches and search indexes ignore permissions, or backups and AI indexes hold copies without retention.

The module context covers **designing data classification and minimization policies from inventorying and sensitivity labeling to defining processing purposes and sharing scope; applying masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the full lifecycle**. Accordingly, a label has operational value only when **bound to purpose, actor, action, recipient, data field/record, lifecycle obligations, policy version, and actual enforcement**. Labels support policy decisions, yet cannot enforce controls on their own.

Running example: a delivery tracking system has an `orders` table where `recipientPhone` is classified `Confidential` and `paymentCredentialRef` is `Restricted` under an illustrative taxonomy. A customer order-status API needs only `orderRef`, `deliveryStatus`, and `estimatedDeliveryAt`. The admin UI displays a `Confidential` badge beside `phone`, yet the controller returns the entire `OrderEntity`, exposing `recipientPhone`, `paymentCredentialRef`, and `supportNote`. Reviewers check the catalog and mark `"Classification complete"`; in practice, anyone permitted to view status can read data outside the approved purpose. That is **label-only security**—governed on the surface while the data plane remains unprotected.

> **Core principle:** A label is a **policy input**, not enforcement itself. Connect **trusted classification → purpose/recipient/action → decision point → enforcement point → effective access/representation → verification/evidence → correction**. Never infer `"labeled = protected"` from metadata columns, UI icons, vendor claims, or a DLP scanner reporting zero findings.

All policy names, label levels, roles, durations, and code in this lesson are **illustrative**—no single threshold or default control set fits every organization. Data owners, security/privacy, records, application, and platform owners must approve designs aligned with real obligations. `SPECIAL_NOTE` was left empty, so this lesson introduces no extra external constraints beyond its defined scope.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the "labels without controls" anti-pattern, its warning signs, and misleading conclusions in audits.
2. Distinguish data label, classification decision, purpose, policy rule, PDP, PEP, guardrail, authorization, masking, DLP, encryption, monitoring, and audit.
3. Analyze failure modes: **decorative tags, fail-open behavior, stale labels, broken inheritance, missing policy bindings, wrong actor/action, missing field granularity, and bypasses via exports, logs, AI, and copies**.
4. Build mapping tables across **label × actor × action × purpose × recipient × representation × lifecycle** without confusing labels with permissions.
5. Identify mandatory enforcement across input collection, DB queries, API outputs, event brokers, ETL/exports, logs/APM, SaaS, AI/RAG, non-production, and backup/restore.
6. Evaluate `Unknown`, proposed, inherited, conflicted, overridden, stale, and downgraded labels using provenance, policy versions, and reviewer authority.
7. Design **Policy Decision Points (PDPs)** and **Policy Enforcement Points (PEPs)** with fail-safe behavior, especially in high-risk contexts.
8. Practice defending against BOLA/IDOR, cross-tenant leaks, mass assignment, direct object exports, and unauthenticated/overbroad caching.
9. Author YAML/JSON policy contracts, SQL/PostgreSQL metadata schemas, Java/Spring Boot service/controller skeletons, Mermaid diagrams, and test logic.
10. Design negative and positive integration tests proving real data is blocked, masked, or omitted per profile.
11. Track metrics for **labeled-but-unenforced requirements, control coverage, policy drift, Unknowns, denied attempts, DLP findings, copies, and deletion/retention outcomes**.
12. Build evidence-backed remediation plans, incident runbooks, and reviewer checklists without closing tickets solely because labels were assigned.

## 2. Proper Definition: A Label Is Only Metadata

A **data label** is a descriptive or classification attribute—for instance, "this field holds sensitive contact info," "this document carries sharing limits," or "this dataset follows a retention schedule." Labels typically live in data catalogs, schema registries, DB column metadata, object tags, document labels, or policy stores.

A **control** is a mechanism that **alters actual runtime behavior**: blocking unauthorized readers, returning masked representations for appropriate roles, omitting unneeded fields from responses, curbing exports, checking egress recipients, stripping secrets before logging, enforcing retention/deletion or holds, gating backup restores, and producing proof of effectiveness.

| Component | Function | Protects data on its own? |
|---|---|---|
| `Confidential` label | Describes sensitivity | **No** |
| `Restricted` icon in UI | Raises visibility/awareness | **No** |
| Catalog label policy | Declares how labels are assigned | Not necessarily |
| Data owner approval | Confirms taxonomy, purpose, scope | Not technically enforced yet |
| PDP decision | Permits, denies, or picks representation by context | Requires a PEP to enforce |
| PEP | Blocks, masks, or omits at API, DB, export, logs, storage | Potentially, at that boundary |
| IAM/ABAC/RBAC | Bounds actor, action, and resource | Requires effective-rights verification |
| DLP | Detects/blocks egress on supported channels | Does not cover the entire system |
| Encryption | Protects content in transit/at rest | Does not replace minimization or authorization |
| Retention/deletion job | Executes data lifecycle per policy | Requires copy, hold, and restore checks |
| Runtime test/monitor | Proves behavior within scope | Does not replace enforcement |

### 2.1. Label-Only Example

An `order_events` table holds metadata `sensitivityLabel=Restricted`, yet consumers across every team can subscribe to the topic; raw phone numbers sit in both message keys and payloads. The label is **accurate**, yet topic ACLs, payload field projections, consumer-specific contracts, and matching DLP/retention controls are missing.

### 2.2. Policy-Bound Control Example

The backend verifies customers read only orders matching their identity/tenant, queries project just the 3 required fields, serializers apply an explicit response DTO allowlist, exports require separate authorization, and logs emit metadata only; tests confirm phone numbers never appear on success or error paths. The label informs action/representation decisions, while **PEPs** guard the boundary.

### 2.3. Labels Can Be Accurate While Controls Remain Insufficient

A `Confidential` phone number may be permitted inside an active courier task, yet forbidden on a customer status API; the exact same field faces **different actions and recipients**. You cannot deduce `"Confidential → mask everywhere"` or `"Confidential → readable by any employee"`.

### 2.4. "Already Encrypted" Does Not Solve the Anti-Pattern

TLS, encryption at rest, or secret vaults mitigate specific threat surfaces; an API authorized to decrypt and hand raw records to the wrong actor still leaks data. Privacy minimization and policy enforcement remain independent requirements.

## 3. Signals That a System Is Label-Only

Signals to verify rather than trusting a screenshot alone:

1. The data catalog carries labels with zero **policy-to-PEP mapping** table.
2. Services or controllers return persistence entities directly, lacking per-actor/action response profiles.
3. Object/DB labels never influence queries, `SELECT *`, or file exports.
4. Only frontend CSS blurs or hides fields while network JSON still ships raw bytes.
5. DLP runs solely on email while Kafka, HTTP, logs, cloud drives, and AI tools go uninspected.
6. Service accounts run `SELECT`/bulk exports across everything while `Restricted` sits on a wiki page.
7. Cloud objects carry `Confidential` tags while bucket policies or public links stay open.
8. Labels fail to propagate across CDC, batch ETL, caches, warehouses, CSVs, PDFs, RAG chunks, or backups.
9. When classifiers fail or return `Unknown`, applications default to `Public` or permit access.
10. Label downgrades or overrides skip approvers, rationales, expiry, and auditing.
11. Logging, APM, and exception handlers dump full payloads because `"internal only"`.
12. Retention, hold, and deletion schedules lack real execution across data copies.
13. Metrics boast `"100% sources classified"` without tracking access rights or leftover fields.
14. Tests merely verify labels exist without testing unauthorized or cross-tenant reads.
15. Audit tickets close on `"label assigned"` without runtime readback.

### 3.1. One Symptom Can Have Multiple Causes

An API returning a raw phone number is not always a bug if the actor and purpose are approved. Confirming an anti-pattern requires checking the data owner, purpose, tenant, active policy, and actual PEP behavior.

### 3.2. Never Treat Zero DLP Alerts as Proof

Detectors can lack permissions, skip unsupported file formats, exhaust quotas, or run monitor-only. Zero findings do not mean zero exposure.

### 3.3. Missing Labels Must Not Turn into Implicit Allow

An `Unknown` label state may require blocking raw exports or routing to human review per approved risk policy—never auto-tag `Public` or suppress checks for code convenience.

## 4. Reference Protection Model: Classification → Decision → Enforcement → Evidence

~~~mermaid
flowchart TD
    A["Trusted data inventory and label provenance"] --> B["Purpose + necessity + recipient policy"]
    C["Verified actor, resource, action and tenant context"] --> D["Policy Decision Point"]
    B --> D
    A --> D
    D --> E{"Decision + obligations"}
    E -->|Deny| F["PEP rejects access/egress"]
    E -->|Masked| G["PEP returns approved masked representation"]
    E -->|Minimal allow| H["PEP projects only necessary fields"]
    E -->|Review| I["PEP blocks or quarantines per approved rule"]
    F --> J["Metadata-only audit and verification"]
    G --> J
    H --> J
    I --> J
    J --> K["Monitor drift, missing coverage, copies and reviews"]
    K --> A
~~~

### 4.1. What Is the PDP?

The PDP can be a dedicated authorization policy service or trusted policy logic inside the application; it takes trusted actor attributes, resource labels, purpose, action, state/time, recipient, and `policyVersion`. Never accept client-asserted `label=Public`.

### 4.2. What Is a PEP?

A PEP is where decisions **take effect**: API gateways/backend methods, SQL row/column filters, broker producer/consumer boundaries, export workers, cloud IAM, object access, log instrumentation, AI retrieval gateways, backup restore services, and deletion pipelines.

### 4.3. Missing PEP = Ineffective Label at That Boundary

A PDP returning `DENY` while a controller serializes the full entity is an enforcement failure. Likewise, updating a catalog to `Restricted` while Kafka producers omit field allowlists leaves the stream exposed.

### 4.4. Decisions Can Carry Obligations

Beyond `ALLOW`/`DENY`, policies can specify `OMIT_FIELDS`, `MASK_FIELDS`, `RESTRICT_EXPORT`, `SET_RETENTION`, `AUDIT_ACTION`, `NO_EXTERNAL_RECIPIENT`, and `REQUIRE_REVIEW`. Applications must ensure obligations are never ignored when building responses.

### 4.5. Evidence Does Not Replace Enforcement

A log line reading `"access denied"` is only a claim; verify actual HTTP, DB, or object reads were blocked. Conversely, verifying one path denies access does not prove bypass paths are closed.

## 5. Threat Model: Who Can Bypass Labels?

Threats go beyond external attackers to legitimate users, operators, background jobs, vendors, and overly broad tools.

| Actor / entry point | Bypass path | What to check |
|---|---|---|
| Authenticated customer | Swaps `orderRef`/`tenantRef` in URL | BOLA/IDOR, record-scoped backend checks |
| Support operator | Bulk export or raw reveal | Separate `EXPORT_RAW` from `READ_MASKED` |
| Internal microservice | Calls trusted endpoint with broad service identity | Purpose, audience, and resource scope |
| Data analyst | Queries raw table instead of approved view | DB row/column grants and query audits |
| ETL runner | `SELECT *` dumped into staging | Source projection and staging copy guards |
| Kafka consumer | Subscribes to topic holding full raw entities | Topic ACLs, event schemas, keys/headers |
| Cloud operator | Lists/downloads objects tagged `Restricted` | IAM/resource policies, effective access |
| CI developer | Downloads production snapshots | Nonprod copy approvals, synthetic defaults |
| Observability vendor | Captures full request/response bodies | Collector SDK/gateway sink allowlists |
| AI agent/tool | Calls broad SQL or CSV retrieval tools | Server tool authZ + RAG ACLs |
| Backup/DR operator | Restores legacy labeled data under broad ACLs | Restore gates, holds, and tombstones |
| External processor | Keeps exported CSVs past link expiry | Recipient copy ledgers/disposition |

### 5.1. Misuse Without Malice

Developers often add debug logs or support exports simply to troubleshoot issues rather than steal data. Controls must curb accidental oversharing, not solely active adversaries.

### 5.2. Internal Does Not Mean Trusted for Every Purpose

An internal service holding valid mTLS certificates can still pull raw PII for an unapproved purpose. Service-to-service authorization requires resource, action, and recipient scopes—not just a valid client cert.

### 5.3. Copies and Replay Prolong Risk

Even after patching an API bug, old Kafka events, caches, PDFs, BI extracts, screenshots, and backups may still hold raw data. Labels on the source never automatically clean historical copies.

## 6. Building a Control Contract from Labels and Context

A control contract captures an approved **data class + purpose + action + actor/recipient + representation + lifecycle**. A simplistic `"Restricted → deny"` rule lacks enough context to operate.

| Attribute | Must specify clearly | Common pitfall to avoid |
|---|---|---|
| `dataFieldRef` / `recordFamilyRef` | Canonical identity | Renames hiding semantic identity |
| `sensitivityLabelRef` | Trusted label + version/provenance | `Unknown` defaulting to `Public` |
| `purposeRef` | Specific task | Overbroad `"Analytics"` |
| `actorProfileRef` | Verified role/service/tenant | Client-supplied roles |
| `resourceRef` | Record, dataset, source, or copy | Omitted tenant boundaries |
| `actionRef` | `READ_MASKED`, `READ_RAW`, `EXPORT`, `DELETE` | Treating `READ` = `EXPORT` |
| `recipientRef` | Browser, vendor, broker, model | Internal = unlimited |
| `necessaryFieldsRef` | Exact fields needed for purpose | `SELECT *` |
| `representation` | `OMIT`, `MASK`, `RAW`, `AGGREGATE`, `TOKENIZE` | Null/hidden = removed |
| `controlPoints` | API, DB, export, logs, broker | Policy exists with zero PEPs |
| `retentionRuleRef` | TTL, anchor, hold, disposal | Source differing from copies |
| `evidencePlanRef` | Positive/negative tests and readbacks | Ticket merely checked off |
| `exceptionRef` | Scope, reason, approver, expiry | Permanent bypass |
| `policyVersion` | Immutable decision context | Undetected drift |

### 6.1. Never Treat Labels as Self-Contained Permissions

A `Restricted` document may be viewed raw by an assigned handler within scope, yet denied to everyone holding a generic `"RestrictedAccess"` tag. Policies must express **who may do what to which resource and why**.

### 6.2. Targets Differ from Sources

When a source validly holds phone numbers for couriers, the status read model does not need phones. Classification guides output projection design rather than forcing the system to ship raw data everywhere and mask afterward.

### 6.3. Policy Version vs. Deployment Version

A policy update tightening external exports must propagate across every relevant PEP; if policy `v3` is approved while the export worker still enforces `v1`, effective security lags behind the catalog.

## 7. Granularity: Dataset Labels Cannot Drive Field-Level Controls

An `orders` table holds `orderRef`, `status`, `recipientPhone`, `paymentCredentialRef`, and `supportNote`. Labeling the whole table `Confidential` sets an access floor, yet fails to tell the customer status API which fields to **omit**.

### 7.1. Levels of Classification

- Data source/dataset/table: owners and baseline restrictions.
- Column/field/nested path: field minimization, masking, and labels.
- Record/tenant: access rules, legal holds, and consent/context.
- Document/object version: unstructured content, sharing, and retention.
- Event type/version and envelope: keys, headers, bodies, and consumer scopes.
- Derived output/embedding: source lineage and re-identification risk.
- Copy/recipient edge: data flows and external vendor/backup disposition.

### 7.2. Mixed Data Labels

A dataset mixes `Public` product descriptions with a `Restricted` credential ref. Applying dataset-wide `Public` by "majority" leaks the credential; returning the whole dataset as `Restricted` creates friction and over-exposure. Combine trusted field labels with context-specific projections.

### 7.3. Nested JSON and Dynamic Maps

A `Map` or `additionalProperties` lets new fields slip in absent from the registry; parent-level labels will not strip unmapped dynamic keys during serialization. Enforce strict schemas, nesting rules, unknown-field handling, and actual payload tests.

### 7.4. Record-Level Restrictions Can Override Field Defaults

A record under legal hold or owned by another tenant must not be served just because a field is `Internal`. Record context, subject rights, and retention evaluate separately.

### 7.5. Label Typing and Canonical Field Identity

Renaming `recipientPhone` to `mobileContact` keeps the same sensitive semantics. If policies match only legacy column names, renames bypass controls; tracking canonical identity and lineage is vital.

## 8. Label Lifecycle: `Unknown`, Inherited, Stale, and Conflicted

Both the label value and the **label state** shape enforcement decisions.

| Label state | Meaning | Policy behavior to define |
|---|---|---|
| `VERIFIED` | Owner/rule trusted, matches current source scope | Apply approved controls |
| `PROPOSED` | Suggested by classifier | No automatic downgrade |
| `INHERITED_VALID` | Backed by trusted parent/rule lineage | Enforce and monitor propagation |
| `INHERITED_UNVERIFIED` | Metadata copied with unclear lineage | Route to review |
| `STALE` | Schema, content, or policy changed post-verification | Reclassify/invalidate dependent decisions |
| `CONFLICTED` | Source, target, owner, or rules disagree | Quarantine and resolve |
| `UNKNOWN` | Unable to verify | Safe fallback/review per risk |
| `EXCEPTION_APPROVED` | Scoped deviation carrying an expiry | Compensating controls + review |
| `OVERRIDE_PENDING` | Manual override awaiting approval | Must not grant bypass |
| `DOWNGRADE_REQUESTED` | Requesting `Restricted` → `Public` | Independent authority when required |

### 8.1. Detector "Found Nothing" Does Not Mean `Public`

Scanners fail on encrypted ZIPs, image/PDF OCR has false negatives, SaaS connectors lose scopes, and pagination stops early. `Unknown` is a real state requiring an owner and next step.

### 8.2. Parent Labels Do Not Automatically Cross Tools

CSV exports, Kafka serializers, cloud copies, RAG chunks, and BI views frequently drop object tags. Verify both target labeling **and** actual target enforcement after every transform or copy.

### 8.3. Uncontrolled Overrides Break Every Control

If developers set `label=Public` in YAML to push an export pipeline through, classification degrades into an authorization bypass. Overrides require rationale, bounded scope, approver, expiry, audit, and rollback.

### 8.4. Classification Differs from Retention and Holds

`Restricted` does not automatically mean keep longer, nor does `Public` mean delete immediately; legal holds, purposes, and record families govern retention via dedicated authorities.

## 9. API Symptoms of "Right Label, Wrong Permissions"

An API can verify login identity while failing to **authorize the target resource** or **filter fields by purpose**. Catalog labels cannot protect a broken endpoint.

### 9.1. Anti-Pattern: Serializing Entities Directly

~~~java
// Illustrative anti-pattern, not production guidance.
@GetMapping("/orders/{orderRef}/status")
public OrderEntity status(@PathVariable String orderRef) {
    return repository.findByOrderRef(orderRef).orElseThrow();
}
~~~

This controller can leak `recipientPhone`, `paymentCredentialRef`, or `internalRiskScore` whenever the entity defines them. It also skips principal/tenant checks; frontend response masking cannot rescue it.

### 9.2. The Right Remediation Path

Backends must verify actor, tenant, record, and action, returning a **purpose-specific DTO** while querying projected columns whenever feasible. Verify error payloads, GraphQL resolvers, dynamic JSON serializers, and debug logs.

### 9.3. Authenticated Does Not Equal Authorized

Signed-in users do not automatically hold access to every `orderRef` in the platform. Cross-tenant and BOLA vulnerabilities occur independently of classification labels.

### 9.4. Successful Audit Logs Do Not Prove Correct PEPs

Controller logs emitting `"ACCESS_GRANTED"` might actually be documenting overbroad permissions. Pair logging with negative authorization tests and data-plane readbacks rather than merely counting allow/deny events.

## 10. Spring Boot: Evaluating Decisions by Actor, Resource, Action, and Purpose

This Java 17+ / Spring Boot 3 example treats injected interfaces as **trusted authorities**. Do not mistake sample code for complete authorization: adapters must supply verified identities, tenant/resource ownership, TOCTOU handling, database isolation, and auditing.

### 10.1. Context and Decision Types

~~~java
public enum DataAction {
    VIEW_STATUS,
    VIEW_MASKED_CONTACT,
    REVEAL_CONTACT,
    EXPORT_RAW,
    UPDATE,
    DELETE
}

public enum ExposureDecision {
    DENY,
    ALLOW_MINIMAL,
    ALLOW_MASKED,
    ALLOW_RAW
}

public record VerifiedActorContext(
    String principalRef,
    String tenantRef,
    String activePurposeRef
) {}

public record ClassifiedResourceContext(
    String resourceRef,
    String ownerTenantRef,
    String classificationRef,
    String labelState,
    String policyVersionRef
) {}

public record DataPolicyDecision(
    ExposureDecision effect,
    String policyVersionRef,
    String reasonCode
) {
    public boolean permitted() {
        return effect != ExposureDecision.DENY;
    }
}

public interface DataAccessPolicy {
    DataPolicyDecision evaluate(
        VerifiedActorContext actor,
        ClassifiedResourceContext resource,
        DataAction action
    );
}
~~~

### 10.2. Policies Must Distinguish Actions

`VIEW_STATUS` may yield `ALLOW_MINIMAL`; `VIEW_MASKED_CONTACT` may return `ALLOW_MASKED` for an assigned support case; `REVEAL_CONTACT` and `EXPORT_RAW` require distinct controls and approvals. One boolean `canRead` cannot express obligations.

### 10.3. Never Trust `actorContext` from Request Bodies

Principals and tenant scopes must originate from authenticated security contexts, server-side memberships, and trusted attributes. A client can POST `role=admin` or `label=Public`; trusting those turns labels into bypasses.

### 10.4. Decision Versioning and Freshness

If a label upgrades to higher sensitivity while an authorization cache lingers, stale grants remain dangerous. Policy engines need versioned invalidation, bounded TTLs, and fresh revalidation prior to bulk exports or high-risk actions.

### 10.5. Fail-Safe Need Not Wreck Availability Arbitrarily

If the PDP errors out, never fail open to `ALLOW_RAW`. Policies may specify constrained fallbacks—such as cached public-safe masked profiles for approved continuity scenarios—without inventing ad-hoc bypasses on outages.

## 11. Spring Boot: PEP Returning Scoped DTOs Instead of Entities

Enforcing policy in the service layer before serialization keeps raw contacts out of customer status APIs. Samples resolve principals and resources on the server without accepting client-declared `tenantRef`.

~~~java
import java.time.OffsetDateTime;
import org.springframework.stereotype.Service;

public record OrderStatusView(
    String orderRef,
    String deliveryStatus,
    OffsetDateTime estimatedDeliveryAt
) {}

public record OrderStatusProjection(
    String orderRef,
    String tenantRef,
    String deliveryStatus,
    OffsetDateTime estimatedDeliveryAt
) {}

public interface VerifiedOrderScope {
    VerifiedActorContext currentActor();
    ClassifiedResourceContext requireResource(
        String orderRef,
        String verifiedTenantRef
    );
}

public interface OrderStatusReader {
    OrderStatusProjection getStatusProjection(
        String orderRef,
        String verifiedTenantRef
    );
}

@Service
public final class ProtectedOrderStatusService {
    private final VerifiedOrderScope scope;
    private final DataAccessPolicy policy;
    private final OrderStatusReader reader;

    public ProtectedOrderStatusService(
        VerifiedOrderScope scope,
        DataAccessPolicy policy,
        OrderStatusReader reader
    ) {
        this.scope = scope;
        this.policy = policy;
        this.reader = reader;
    }

    public OrderStatusView view(String orderRef) {
        VerifiedActorContext actor = scope.currentActor();
        ClassifiedResourceContext resource =
            scope.requireResource(orderRef, actor.tenantRef());

        DataPolicyDecision decision =
            policy.evaluate(actor, resource, DataAction.VIEW_STATUS);

        if (decision.effect() != ExposureDecision.ALLOW_MINIMAL) {
            throw new org.springframework.security.access.AccessDeniedException(
                "ACTION_NOT_PERMITTED"
            );
        }

        OrderStatusProjection projected =
            reader.getStatusProjection(orderRef, actor.tenantRef());

        if (!actor.tenantRef().equals(projected.tenantRef())) {
            throw new org.springframework.security.access.AccessDeniedException(
                "TENANT_SCOPE_MISMATCH"
            );
        }

        return new OrderStatusView(
            projected.orderRef(),
            projected.deliveryStatus(),
            projected.estimatedDeliveryAt()
        );
    }
}
~~~

### 11.1. Projections Read Only Needed Columns

The DAO/reader queries solely `order_ref`, `delivery_status`, `estimated_delivery_at`, and the verification tenant key—never an entity holding `paymentCredentialRef`. Client responses omit internal `tenantRef` unless explicitly approved.

### 11.2. Never Rely on One Java Check Alone for Tenant Isolation

`requireResource` and the query must both enforce tenant, record, and action boundaries; test races, cross-tenant joins, and RLS independently. Checking `tenantRef` after reading rows does not undo having queried another tenant's data.

### 11.3. Error Handling Never Echoes Raw Data

`AccessDeniedException` uses bounded reason codes rather than embedding request bodies, phones, raw resource IDs, or credentials in exception messages or traces. Gateways and exception handlers also enforce field allowlists.

### 11.4. Sample Code Does Not Replace Spring Security Config

Wire up the `DataAccessPolicy` bean, authentication filters, request authorization, CSRF protections where applicable, API scopes, and secure auditing. Integration tests must exercise the real Spring configuration.

### 11.5. Masking Belongs on the Server

If support roles need masked phone numbers, create a separate `MaskedContactView` gated by `VIEW_MASKED_CONTACT`—never ship raw phone numbers and blur via CSS. A `GET status` endpoint should not include phone fields simply because support holds permission on another route.

## 12. SQL and Databases: Row/Column Access Does Not Follow Labels Automatically

Adding `COMMENT ON COLUMN ... IS 'Restricted'` never blocks a `SELECT` statement; schema comments aid tooling and reviews only. Databases require explicit grants, RLS, or approved views/projections paired with application authorization.

### 12.1. Anti-Pattern

~~~sql
-- Metadata/comment alone does not stop this query.
COMMENT ON COLUMN orders.recipient_phone
IS 'Confidential';

-- Unsafe when used by broad status service:
SELECT * FROM orders WHERE order_ref = :order_ref;
~~~

### 12.2. Purpose-Matched Projection

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM orders AS o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.lifecycle_state = 'ACTIVE';
~~~

### 12.3. Right Columns Can Still Return Wrong Rows

Selecting only 3 columns does not stop customer A from reading customer B's order if tenant/record filters are missing. Field minimization and row/tenant authorization are complementary mandatory controls.

### 12.4. Database Grants Differ from App Route Grants

If a service account holds `SELECT *` on `orders`, minimal controller DTOs will not stop scripts or debug endpoints from pulling raw data. Least-privilege DB grants and separate views/roles block downstream bypasses.

### 12.5. RLS Does Not Replace Purpose Policies

PostgreSQL row-level security isolates tenant rows, yet neither hides `Restricted` columns automatically nor prevents repurposing data internally. Column projections/grants and policy evaluation stay mandatory.

### 12.6. Data Warehouses and Analytic SQL

A BI view may select 3 columns while raw staging tables remain readable to all analysts. Audit effective grants across warehouse tables, views, materialized datasets, notebook outputs, and exports; tags alone enforce nothing.

## 13. Mass Assignment: Labels Do Not Protect Input Mutations

`POST`/`PATCH` endpoints binding request JSON directly onto persistence entities allow callers to overwrite `tenantRef`, `isAdmin`, `internalRiskScore`, or `classificationRef` even when hidden from the UI.

### 13.1. Anti-Pattern

~~~java
// Illustrative unsafe pattern: never bind untrusted input
// to a persistence entity with sensitive properties.
@PatchMapping("/orders/{orderRef}")
public void update(
    @PathVariable String orderRef,
    @RequestBody OrderEntity input
) {
    repository.save(input);
}
~~~

### 13.2. Input DTO Allowlist

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record DeliveryPreferenceChange(
    @NotBlank @Size(max = 40) String deliveryInstructionCode
) {}
~~~

The server verifies actor/action/record rights, confirms each field is necessary for purpose, and rejects client-supplied sensitivity, owner, or tenant fields. Reject unknown fields via strict schemas; if ignored, never log raw request bodies.

### 13.3. Label Metadata Is Protected

Callers must never `PATCH classification=Public`, `consentState=Granted`, or `retentionRule=NeverDelete`. Control metadata updates strictly through authorized workflows with auditing and versioning.

### 13.4. Null vs. Absent Differs in `PATCH`

Preserve semantics during minimization: absent typically means unchanged, `null` may request clearing, and empty strings may be valid or invalid. Define clear field-level mutation policies and validation.

### 13.5. Error Logs Can Still Leak Input

If the server rejects an unmapped `paymentCredentialRef` while validation handlers log the full JSON payload, sensitive input still hits observability sinks. Verify both input validation and error logging paths.

## 14. Masking, Redaction, and Tokenization: Cannot Merely "Display Differently"

Some systems slap labels on columns and rely on frontend CSS blur. That leaves raw data completely open in network payloads, browser caches, clipboards, DevTools, API clients, and exports.

| Measure | Where real control resides | What it does NOT solve alone |
|---|---|---|
| UI blur / CSS hide | Presentation layer only | Raw JSON still transmitted |
| Server-side masked DTO | API output representation | Source DB reads and copies |
| Output field omission | API field minimization | Retained historical exports |
| Tokenization | Scoped reversible/irreversible mapping per design | Token lookup and linkability |
| Encryption | Storage/transit confidentiality | Authorization and purpose |
| PDF redaction | Strips underlying content and hidden layers | Archived originals |
| Email hashing | Transformed representation | Dictionary and linkability attacks |
| Aggregation | Lower downstream granularity | Small-cohort inference |
| Differential access | Actor/action/tenant-scoped PEPs | Prior historical leaks |

### 14.1. Never Count `maskedCount` as `removedFieldCount`

Masking `recipientPhone` to `****123` retains the field in masked form rather than deleting it from the schema. Report raw-exposure reduction within that boundary via separate metrics.

### 14.2. Redaction Must Handle Multiple Layers

PDF and Office files contain underlying text layers, comments, hidden tabs, EXIF/metadata, and revision histories; drawing black boxes leaves raw text copyable. Use true redaction tools/workflows and inspect output artifacts rather than previews alone.

### 14.3. Tokenization Requires Governing Lookup Authority

Tokens like `customerContactRef` remain personally linkable; token vaults and lookup APIs require field, action, and tenant authorization plus retention and deletion propagation. Never default to calling tokens anonymous.

### 14.4. Masking Policies Follow Purpose

Active courier tasks may need raw contacts, whereas customer status views need zero contact fields. Avoid inventing a masked phone field on the status API merely under a rule `"if Confidential then mask"`—**omit** unneeded fields outright.

## 15. Exports and Downloads: A Major Label-Only Bypass

A UI hides raw values while CSV/XLSX/PDF exports, scheduled reports, or bulk APIs emit every column. This is one of the commonest ways decorative labels fail in production.

### 15.1. Separate `VIEW` from `EXPORT`

`READ_MASKED` never grants `EXPORT_RAW`; `EXPORT_AGGREGATE` and `EXPORT_PII` remain separate actions. Policies must specify purpose, actor, recipient, field/row bounds, watermarks, rate/volume limits, retention, and tracking.

### 15.2. Export Workers Must Act as PEPs

When generating files, export workers must load trusted policy snapshots, enforce field allowlists in queries and serializers, verify record rights, attach output classification metadata, apply storage ACLs, and bound signed URLs—never just hide a Download button in the UI.

### 15.3. Issued URLs Act as Capabilities

Expiring signed URLs do not stop recipients from downloading and cloning files while active. Enforce recipient scope, content minimization, auditing, revocation semantics, and per-copy retention.

### 15.4. Old Exports Keep Living

Changing policy today does not erase CSVs downloaded yesterday. Track object versions, CDNs, browser caches, cloud drives, vendor copies, and backups across `Verified`, `Pending`, `Held`, and `Unknown`.

### 15.5. Filenames Can Leak PII Too

Exports named `customerEmail-orderRef.csv` leak personal identifiers into URLs, proxy logs, and bucket listings. Use opaque `objectRefs` and metadata-only audit entries.

## 16. Event Buses, CDC, and Message Envelopes

A catalog marks an event field `Restricted`, yet the producer broadcasts full `OrderEntity` payloads onto a topic consumed by dozens of teams. Labels neither restrict subscriptions, shrink payloads, nor govern retention or DLQs.

### 16.1. Purpose-Aligned Producer Schemas

`DeliveryStatusChanged` should emit `eventRef`, `orderRef`, `status`, `occurredAt`, and `schemaVersion`. When courier services need contacts separately, provide scoped events or authorized lookup paths rather than broadcasting phones to every subscriber.

~~~json
{
  "eventRef": "evt-synthetic-017",
  "orderRef": "ORDER_FAKE_123",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-30T08:00:00Z",
  "schemaVersion": "v2"
}
~~~

### 16.2. Keys and Headers Can Leak Raw Data

Kafka `key=email`, `Authorization` headers, or trace baggage carrying PII still leak even with minimal JSON bodies. Audit envelope keys, headers, broker ACLs, topic retention, DLQs, replay paths, and consumer grants.

### 16.3. Schema Registry Labels Do Not Equal Broker ACLs

Labels inside AsyncAPI, Avro, or Protobuf support governance, yet broker topics, consumer groups, and service identities require actual ACLs and subscription enforcement.

### 16.4. CDC Before/After Images

CDC events frequently carry full before/after row snapshots containing deleted or changed restricted fields; consumers must filter/protect per use case and enforce tombstone/correction replay guards.

### 16.5. Historical Event Versions

Shipping producer `v2` without raw fields does not purge `v1` events sitting in DLQs or archives. Report new egress reduced while keeping legacy copies `pending`, `held`, or `disposed` per policy.

## 17. Logging, Tracing, Metrics: Labels Do Not Stop Observability Copies

A database enforces `Restricted` labels while HTTP debug loggers, exception handlers, SQL tracers, APM SDKs, and API gateways capture full request and response bodies. Log sinks follow distinct retention, IAM, regions, and vendor contracts.

### 17.1. What Should Status Lookup Log?

~~~json
{
  "eventType": "ORDER_STATUS_LOOKUP",
  "routeTemplate": "/v1/orders/{orderRef}/status",
  "statusFamily": "2xx",
  "durationMs": 27,
  "decision": "ALLOW_MINIMAL",
  "requestRef": "opaque-random-ref",
  "policyVersionRef": "POLICY_DEMO_V3"
}
~~~

Never record raw `Authorization` headers, cookies, phones, `paymentCredentialRef`, full query strings, or `supportNote`.

### 17.2. Collector Scrubbing Is Insufficient If Upstream Writes Raw Bytes

Pipelines writing raw payloads to local disk or buffers before downstream redaction still spawn sensitive copies. Minimize at the producer, maintain defense-in-depth at collectors, and verify error paths and retention.

### 17.3. Sampling Does Not Remove Sensitive Fields

Lowering trace sampling from 100% to 1% cuts volume while still leaking raw secrets inside captured traces. Strip banned fields from schemas and emitters prior to sampling.

### 17.4. Security Audits Have Their Own Purpose

Never wipe security logs under a false "zero data" slogan: auditors may need `verifiedActorRef`, `resourceRef`, `action`, `decision`, timestamp, and reason codes. Capture strictly needed metadata behind integrity, retention, and hold controls.

### 17.5. Prometheus Labels

Never stuff `userRef`, phones/emails, `orderRef`, raw paths, or signed URLs into metric labels; source labels will not protect time-series indexes. Stick to bounded category, risk, and boundary labels.

## 18. Object Storage, SaaS, and Cloud Access

A cloud tag `data_class=Restricted` never locks down a public object on its own. IAM/resource policies, ACLs, bucket configurations, signed URLs, sharing links, and third-party integrations dictate effective access.

### 18.1. Separate Object Tags from IAM Policies

Tag-based ABAC works only if IAM/PDPs actively evaluate trusted tags for **the exact action and resource**. When every role holds `s3:GetObject` regardless of tags, tags remain purely decorative. Never infer runtime behavior from cloud marketing brochures.

### 18.2. Test Effective Public and Anonymous Access

Verify effective public access across policies and authorized environments, covering current and noncurrent object versions, prefixes, CDNs/caches, and signed link behaviors—never rely solely on a `"Private"` badge in the console.

### 18.3. Cross-Provider Copies Drop Labels

Object transfers, ETL jobs, and SaaS imports often strip metadata tags or target incompatible taxonomies. Map labels explicitly and verify target enforcement and readbacks.

### 18.4. SaaS Roles and External Recipients

A helpdesk tool shows `Restricted`, yet all agents hold export privileges and vendor backups sit externally. Internal sponsors must audit contracts, purposes, recipients, retention, and backups rather than trusting labels inside a vendor UI.

### 18.5. Managed Encryption Does Not Replace Authority

KMS encryption at rest neither stops authorized services from decrypting and oversharing nor fixes overly broad KMS grants. Review effective resource, action, and field privileges alongside audits.

## 19. DLP and Policy Drift: Detectors May Watch Without Blocking

DLP systems operate in monitor, quarantine, block, or warn modes. Even when dashboards show `Confidential`, an email DLP rule running monitor-only leaves Slack, file uploads, webhooks, and event buses unprotected.

### 19.1. Control Coverage Matrix

| Channel | Label source | Decision / PEP | Evidence |
|---|---|---|---|
| Browser / API response | API field registry | Backend DTO / authZ | HTTP negative tests |
| Email attachment | DLP classifier / catalog | Mail gateway policy | Synthetic egress test |
| Cloud drive sharing | Object / document metadata | Sharing ACL / PDP | Link/access readback |
| Kafka event | Schema / field lineage | Producer projection / topic ACL | Consumer contract tests |
| Logs / APM | Structured log catalog | SDK / gateway allowlist | Canary across sinks |
| BI export | Warehouse catalog | Query / export permission | Export negative test |
| SaaS CSV | Vendor / processor register | Approved recipient + scope | Copy ledger |
| AI tool / RAG | Source label + ACL lineage | Retrieval gateway / tool PEP | Cross-tenant synthetic tests |
| Backup restore | Source label / hold metadata | Recovery IAM / restore gate | Isolated restore verification |

### 19.2. Stale DLP Rules Lag Behind Taxonomy Updates

An updated taxonomy introduces a regulated category while DLP patterns stay unchanged; the catalog looks accurate while egress gates ignore the new class. Trigger regression reviews whenever labels, rules, recipients, or versions shift.

### 19.3. Precision, Recall, and `Unknown`

Regex detectors miss items and raise false alarms; OCR skips unreadable scans. Test synthetic gold sets, channel support, pagination, quotas, `lastHealthyAt`, and exceptions—never treat zero findings as total safety.

### 19.4. Overrides and Exceptions

An admin creating a permanent `"Allow all Restricted"` rule to quiet false positives reverts the system to label-only security. Exceptions require bounded actor/resource/channel scope, business justification, approver, expiry, compensating controls, and re-reviews.

### 19.5. Blocking Everything Breaks Legitimate Work

Clinicians, couriers, and authorized payment workers require raw fields for approved actions. Universal blocks damage availability and integrity; policies must grant context-specific permitted actions alongside safe representations.

## 20. Retention, Data Deletion, and Legal Holds: Labels Are Not Schedulers

Marking a field `Confidential` neither creates a retention schedule nor deletes data once purpose expires. Labels may feed lifecycle rules, yet **record families, purposes, statutory/contract obligations, retention anchors, holds, and physical copies** require dedicated management.

### 20.1. Anti-Pattern: `RETAIN_30_DAYS` Tag With No Execution Job

A table carries `retention_tag=30d` while the cleanup job is disabled, points at the wrong timestamp column, or overlooks noncurrent object versions. Expired data lingers despite clean metadata.

### 20.2. Anti-Pattern: Resetting Clocks at Every Copy

Source rows carry `eventAt` from last year; ETL writes `importedAt=now` in the warehouse and runs TTLs from `importedAt` without approval, silently extending retention. Preserve authoritative anchors and record families rather than trusting copy timestamps.

### 20.3. Legal Holds Do Not Grant Open Access

Holds compel preservation rather than handing every team raw read/export permissions. Lifecycle controls must keep preservation separate from access, restores, transfers, and post-release disposition.

### 20.4. Deleting Primary Rows Spares Downstream Copies

Purging a primary DB row fails to clear raw CSV exports, Kafka history/DLQs, BI extracts, SaaS stores, browser caches, immutable backups, or AI indexes. Maintain copy ledgers with per-copy statuses and follow-up actions.

### 20.5. Separate Distinct Lifecycle Outcomes

| State | What you CAN conclude | What you CANNOT conclude |
|---|---|---|
| `DELETE_REQUEST_ACCEPTED` | Provider queued the request | Data is gone |
| `PENDING_DISPOSITION` | Action remains queued | Control compliant |
| `VERIFIED_DISPOSED` | Confirmed via readback in copy scope | All unmanaged copies vanished |
| `VERIFIED_RESTRICTED` | Access curtailed within scope | Physical erasure completed |
| `HELD_APPROVED` | Active hold and access limits enforced | Immediate deletion allowed |
| `FAILED` | Action failed | Review ready to close |
| `UNKNOWN` | Visibility lacking | Data absent |

### 20.6. Labels Can Inform Retention Routing

For example, `Restricted` financial records map to an approved record-family schedule and hold registry, executed by lifecycle controllers across sources and copies. Even then, pass checks strictly after verifying actual TTLs, deletions, and backup/restore readbacks.

## 21. Backups, DR, Restore, and Replay: Frozen Labels in Time

Backups preserve snapshots from earlier points in time. Labels, IAM rules, retention clocks, and deletion states inside backups **frequently diverge from live policy**; restoring without reconciliation resurrects raw records or exposes data inside test environments.

### 21.1. Backup Encryption Alone Is Not Complete Access Control

Encrypted backups paired with overbroad roles or wide KMS decrypt grants still leak plaintext. Audit least-privilege restore identities, key usage logs, storage regions, and external copies.

### 21.2. Restores Must Reapply Current Policies

Before serving restored data, apply current classifications, ACLs, purposes, retention rules, legal holds, deletion/correction tombstones, and quality checks. Never re-open a `v1` public endpoint over restored data now classified `Restricted`.

### 21.3. Immutable Backups Do Not Purge on Primary Deletion

Lawful retention or holds keep immutable snapshots intact per schedule. Never delete entire vaults or shared KMS keys just to turn dashboards green; log `HELD`/`RETAINED_APPROVED` with restore controls and next review dates.

### 21.4. CDC Replays Are Not Inherently Safe

Old events carry raw `recipientPhone` in keys/headers from before masking rolled out. Replay consumers must evaluate current ACLs, field selections, and deletion tombstones rather than honoring stale source metadata.

### 21.5. Isolated DR Rehearsal

DR drills restore into isolated environments scoped to synthetic or authorized restricted datasets—never serve live customer traffic prior to verification or fire real customer notifications from restored snapshots.

## 22. Dev and Test Data: Production Labels Do Not Travel With Dumps

Engineers clone `Restricted` production DBs onto laptops, CI runners, preview environments, or load clusters. In nonprod targets, tags vanish, IAM widens, logs upload as public artifacts, and retention disappears.

### 22.1. Synthetic-by-Default

Tests use fake `orderRef` values, synthetic phones/emails, dummy credentials, fake tenants, and mock sinks blocking real SMS/email traffic. Schema realism never justifies live customer records.

### 22.2. "Swapped Names" Rarely Anonymizes

Replacing names while keeping addresses, timestamps, rare events, and stable customer IDs remains trivially re-identifiable. Pseudonymization/de-identification demands threat models, approved purposes, recipients, linkability analyses, and copy lifecycles.

### 22.3. CI Artifacts Are Data Sinks

Test stdout, stack traces, browser screenshots, videos, coverage reports, heap dumps, local DB snapshots, build caches, and uploaded support files frequently retain raw bytes. Labeling the test dataset will not block CI artifact uploads.

### 22.4. Dangerous Debug Flags

A flag enabling full request logging in test accidentally toggled in production breaks all masking. Enforce sink/producer allowlists, secret canary tests, config reviews, release gates, and drift alerts.

### 22.5. "Freshly Cloned from Prod" Proves Nothing About Labels

Even if source tags copied over, nonprod users, service identities, and egress targets differ; verify actual access and egress tests, enforce TTLs/cleanup on local copies, and strip production credentials.

## 23. Analytics, BI, and Derived Data: Tags Never Substitute for Purpose

Datasets marked `Confidential` for delivery flow into warehouses, feeding marketing segmentation, BI exports, or ML training. Existing labels do not validate **new processing purposes**.

### 23.1. Materialized Views and Notebooks

A BI dashboard queries safe aggregates while analysts' notebooks still query raw staging tables full of contact details. Check effective grants, field projections, and export rights at every layer.

### 23.2. Combined Derived Columns Retain Sensitivity

`CONCAT(name, phone) AS contactLine` cuts column count from 2 to 1 while retaining full raw PII. Enforce semantic lineage and content inspection instead of celebrating bogus column reductions.

### 23.3. Cohort Size and Inference

Aggregated outputs are not automatically `Public` if tiny groups or joins with external datasets enable singling out subjects. Classify derived data by linkability, recipient, context, and policy review.

### 23.4. Separate BI Viewers from Raw Exporters

An analyst permitted to view charts need not download row-level CSVs. Never collapse `READ_AGGREGATE` and `EXPORT_RAW` under a generic `"Analyst"` role.

### 23.5. Model Feature Stores

Features like `riskScore` or embeddings can reveal personal attributes despite opaque names. Propagate lineage/labels, version features, and evaluate consumer purpose in model access policies.

## 24. AI, RAG, and Tools: Labeled Sources Feeding Raw Context to Models

A RAG pipeline indexes documents labeled `Restricted` in the catalog, yet the vector store drops ACLs, retrieval queries ignore tenant/source filters, and tools pass full support tickets to external models. Labels remain unenforced.

### 24.1. System Prompts Are Not PEPs

Prompt instructions like `"do not disclose sensitive info"` may guide tone, yet the model already ingested raw PII/tokens. Enforce minimization inside the **retrieval and tool gateway** using verified actor/action/purpose, field projections, and document ACLs beforehand.

### 24.2. Embeddings and Chunks Are Tracked Copies

Documents deleted or upgraded in sensitivity still expose stale text if vector indexes and caches lag behind. Track `sourceRef`/version lineage, propagate ACL/label updates, sync deletions, and enforce retention.

### 24.3. Inspect Model Outputs Too

Even with filtered inputs, generated outputs or tool calls can leak inferred contacts; apply output guardrails and permission-aware response tests without treating model refusals as system-wide security proof.

### 24.4. Training Differs from Operational Purpose

Data authorized for support does not authorize model training or sharing with external AI vendors. Shared sensitivity labels never replace explicit purpose/recipient/contract approvals.

### 24.5. Deleting Training CSVs Is Not Unlearning

Removing training files never guarantees model weights forgot those records. Require model risk reviews, retraining/unlearning/retirement plans, and honest limitations rather than claiming universal deletion.

## 25. Mapping Labels to Controls Demands a Matrix, Not Icons

Organizations need a concrete **policy enforcement coverage matrix**. Without it, classification stays purely cosmetic regardless of how complete the catalog looks.

| Data scope | Action / recipient | Required control | Runtime evidence |
|---|---|---|---|
| `Confidential` `recipientPhone` | Customer `VIEW_STATUS` | **OMIT** | API response contract + negative test |
| `Confidential` `recipientPhone` | Assigned courier task | `RAW` only during active task if approved | Authorization + scope/TTL tests |
| `Confidential` `recipientPhone` | Support `VIEW_CONTACT` | `MASKED` | Server response non-raw |
| `Restricted` `paymentCredentialRef` | Customer `VIEW_STATUS` | `DENY`/`OMIT` | Query/JSON tests |
| `Restricted` `paymentCredentialRef` | Payment reconcile job | Minimal approved reference | Service IAM + query audit |
| `Unknown` `supportNote` | External vendor export | `REVIEW`/`BLOCK` pending policy | Export contract/recipient test |
| `Confidential` client request | Diagnostic logs/APM | Zero raw bodies/headers | Synthetic canary sink scan |
| `Restricted` export | Cloud object | Restricted ACL, expiry, ledger | Provider effective-access readback |
| Classified event | Unapproved subscriber | Block subscription/field egress | Broker ACL + consumer tests |
| Classified RAG chunk | Different-tenant user | Exclude before model | Retrieval negative test |
| Held record | Deletion worker | Scoped hold-aware preservation | Hold decision/readback |
| Expired record without hold | Lifecycle job | Approved disposition | Per-copy verification |
| Prod-like test data | CI artifact | Synthetic/approved minimization | Artifact/provenance scan |

### 25.1. Multiple Controls Often Apply Together

One raw field in Kafka demands producer minimization, broker ACLs, consumer grants, retention/DLQ rules, and logging guards. One line claiming `"Kafka protected"` hides missing coverage.

### 25.2. Apply Only Where Source/Recipient Flows Exist

Endpoints that never touch phone numbers need not implement fake masking logic for absent fields. Drive controls from purpose/need profiles to prevent bloat or inventing extra fields just to mask them.

### 25.3. Unknown Paths Are Coverage Gaps

Where dynamic JSON maps lack enumeration, never paint controls green; require contracts, scanner capability, and owner review before allowing egress.

### 25.4. Clear Control Ownership

Data owners determine semantics/necessity, security/privacy approves risk controls, app/platform owners implement PEPs, and independent verifiers validate per policy—never dump everything onto the dashboard team.

## 26. Governance: Where Do Labels Come From, and Who Can Change Them?

Label-only systems frequently lack not only enforcement code, but also **owners, provenance, versions, exception workflows, and event-driven invalidation**.

### 26.1. Trusted Label Registry

Every label assertion records `sourceRef`/`fieldRef`/`dataScope`, `taxonomyVersion`, `labelState`, `provenanceRef`, `ownerRef`, `verifiedAt`, and expiry/review triggers where needed. Never embed raw data-subject values inside `labelKey`.

### 26.2. Reject Client-Controlled Labels

If requests pass `sensitivityLabel:Public` and servers trust it to pick `MASK` vs. `OMIT`, attackers downgrade labels effortlessly. Resolve labels exclusively from trusted server catalogs bound to verified resources.

### 26.3. Separation of Duties on Downgrades

`Restricted` → `Internal`/`Public` downgrades, unmask exceptions, or external raw exports require independent approvers, rationales, evidence, and time-boxed scope—never let developers edit YAML and self-approve.

### 26.4. Policy Updates Trigger Enforcement Sync

Taxonomy, label, purpose, or recipient edits must invalidate cached decisions and check PEP versions across apps, DB views, exporters, broker consumers, DLP rules, RAG indexes, and backup restores—never stop at updating the catalog.

### 26.5. Review Cadence and Evidence

Scheduled reviews must check both **label validity and runtime enforcement**, while event-driven reviews trigger on schema edits, public shares, new vendors, SDK updates, AI tools, hold/deletion shifts, or incidents. `"Review completed"` does not equal verified remediation.

## 27. Distinguishing Control Maturity Levels

Claiming `"we have a policy"` hides wide gaps in operational readiness.

| Stage | Evidence | Valid conclusion |
|---|---|---|
| `DISCOVERED` | Sources/fields inventoried | Sources known |
| `LABELED` | Catalog/metadata tagged | Classification label exists |
| `REVIEWED` | Owner/policy approved label | Label approved in scope |
| `CONTROL_MAPPED` | Expected controls/PEPs chosen | Design documented |
| `CONFIGURED` | IAM/DTO/DLP rules saved in config | Configured, runtime unproven |
| `DEPLOYED` | Releases/configs pushed live | Potentially active |
| `RUNTIME_OBSERVED` | Probes observed behavior on tested paths | Proven along tested paths |
| `NEGATIVE_VERIFIED` | Unauthorized actors denied/omitted | Denials verified |
| `POSITIVE_VERIFIED` | Valid actors receive required fields | Functional correctness |
| `SINK_VERIFIED` | Gateways, brokers, logs, exports checked | Tested sink scope |
| `COPY_VERIFIED` | Known copies carry retention/disposition proof | Known-copy outcomes |
| `FULLY_VERIFIED_WITHIN_SCOPE` | All relevant gates passed | Strictly within documented scope |
| `PARTIAL` / `UNKNOWN` | Missing capabilities, versions, or paths | Cannot claim full protection |

### 27.1. Configured Does Not Equal Enforced

DLP rules might stay monitor-only; label-based IAM might bind the wrong role; code annotations might bypass filters at runtime. Demand data-plane readbacks and effective permission checks.

### 27.2. One Negative Test Does Not Cover Every Path

User A getting `403` on `GET B` never proves `EXPORT_RAW`, `SEARCH`, `GRAPHQL`, error handlers, legacy routes, or signed object URLs are secure. Maintain a full boundary coverage matrix.

### 27.3. Scope-Bound Verification Never Lasts Forever

Right after verification, schemas, recipients, actors, caches, policies, or restores can drift. Timestamp evidence, set freshness SLOs, wire invalidation triggers, and document blind spots.

## 28. Map Threats to Controls Before Writing Code

Sound engineering reviews ask: **at which boundary can labels be ignored, who touches the bytes, what stops exposure, and how do we test it?**

| Threat | Label-only symptom | PEP / guardrail | Verification proof |
|---|---|---|---|
| Cross-tenant BOLA | UI displays `Restricted` badge | Record/tenant authorization | Cross-tenant `403` + allowed `200` |
| Field oversharing | Full entity serialized | Response DTO / field policy | Forbidden fields absent in JSON/errors |
| Mass assignment | Column tagged in schema | Strict request DTO / action ACL | Client cannot write protected attributes |
| Raw SQL read | Column comment `Restricted` | Scoped projections / DB grants | Query and grant inspection |
| Bulk export | Download hidden only in UI | Export service authorization | Negative export tests |
| Kafka leak | Schema field tagged | Producer schema / topic ACL | Consumer envelope readback |
| Raw logging | Catalog says `Confidential` | Producer logging allowlist | Synthetic sink canaries |
| Public cloud object | Tag says `Restricted` | IAM / ACL / bucket guardrails | Anonymous reads denied |
| SaaS recipient drift | Export inherits label | Vendor purpose/region/field contract | Recipient/copy ledgers |
| RAG ACL bypass | Source doc `Restricted` | Pre-model retrieval filters | Other-tenant chunks absent |
| Over-retention | Retention tag attached | TTL/hold-aware executors | Verified disposition readback |
| Backup resurrection | Backup tagged `Restricted` | Restore + tombstone gates | Deleted records stay absent |
| Nonprod leak | Prod sensitivity tag noted | Synthetic defaults / CI guards | Artifact/provenance scans |
| Scanner outage | Dashboard shows `"0 findings"` | Source health / coverage gates | No false greens on `403` |

### 28.1. Inspect Secondary Paths Too

Cover beyond happy paths: admin routes, direct object URLs, autocomplete suggestions, webhook retries, debug traces, ad-hoc exports, DR failovers, and rolled-back versions.

### 28.2. Balance Authority and Availability

Minimization policies must preserve legitimate safety, payment, and support workflows. Negative deny tests and positive functional tests form two halves of one contract.

### 28.3. Guard Against Rubber-Stamp Evidence

If reviewers can flip `"Verified"` flags without runtime proof, control mappings collapse into green theater. Back `evidenceRef` with tamper-evident provenance and independent reviewers where risk warrants.

## 29. JSON Contract: Labels + Control Expectations + Verification

Data control contracts separate classification truth, expected control obligations, and observed proof. Metadata-only example below **contains zero personal data**:

~~~json
{
  "controlContractRef": "ORDER_STATUS_CONTROL_DEMO_V3",
  "subjectRef": "ORDER_STATUS_API_RESPONSE",
  "environment": "production",
  "tenantScopeRef": "OPAQUE_TENANT_GROUP",
  "dataOwnerRoleRef": "orders-data-owner",
  "policyRef": "DATA_PROTECTION_POLICY_V3",
  "taxonomyRef": "DATA_LABELS_V5",
  "sourceSchemaRef": "orders-v5",
  "currentDeploymentRef": "order-service-release-opaque-17",
  "purposeRef": "CUSTOMER_VIEW_DELIVERY_STATUS",
  "actorProfileRef": "VERIFIED_ORDER_CUSTOMER",
  "actionRef": "VIEW_STATUS",
  "recipientRef": "AUTHORIZED_CUSTOMER_CLIENT",
  "requiredFields": [
    "ORDER_REF",
    "DELIVERY_STATUS",
    "ESTIMATED_DELIVERY_AT"
  ],
  "excludedFields": [
    {
      "fieldRef": "RECIPIENT_PHONE",
      "classification": "CONFIDENTIAL",
      "labelState": "VERIFIED",
      "requiredEffect": "OMIT",
      "policyDecisionRef": "DECISION-OPAQUE-114"
    },
    {
      "fieldRef": "PAYMENT_CREDENTIAL_REF",
      "classification": "RESTRICTED",
      "labelState": "VERIFIED",
      "requiredEffect": "OMIT",
      "policyDecisionRef": "DECISION-OPAQUE-115"
    },
    {
      "fieldRef": "SUPPORT_NOTE",
      "classification": "UNKNOWN",
      "labelState": "PENDING_REVIEW",
      "requiredEffect": "NO_EGRESS_FOR_STATUS",
      "policyDecisionRef": "DECISION-OPAQUE-116"
    }
  ],
  "controlPoints": [
    "SERVER_RECORD_AUTHORIZATION",
    "QUERY_PROJECTION",
    "RESPONSE_SERIALIZATION",
    "ERROR_RESPONSE_SCHEMA",
    "GATEWAY_LOGGING"
  ],
  "verification": {
    "decision": "PARTIAL",
    "verifiedPaths": [
      "GET_ORDER_STATUS_SUCCESS",
      "GET_ORDER_STATUS_FORBIDDEN"
    ],
    "unverifiedPaths": [
      "LEGACY_V1_ERROR_HANDLER",
      "PARTNER_STATUS_WEBHOOK"
    ],
    "sourceHealth": "COMPLETE_FOR_TESTED_SCOPE",
    "evidenceRef": "CONTROLLED-EVIDENCE-OPAQUE-44",
    "verifiedAt": "2026-11-30T08:00:00Z"
  },
  "historicalCopies": {
    "includedInThisVerification": false,
    "copyLedgerRef": "COPY-LEDGER-OPAQUE-33"
  },
  "containsRawPersonalValues": false
}
~~~

### 29.1. Never Call `PARTIAL` Complete

Because the `v1` error handler and partner webhook remain untested, this contract verifies `v2` scope without claiming service-wide safety. Owners need clear visibility into gaps and follow-ups.

### 29.2. Excluded Fields Do Not Mean Source Deletion

Omitting `RECIPIENT_PHONE` from status responses leaves it intact in the DB for courier tasks. Never report `"erased everywhere"` from `excludedFields`.

### 29.3. Client-Supplied JSON Is Never Authoritative

`classification=RESTRICTED`, `labelState=VERIFIED`, or `requiredEffect=OMIT` must resolve from trusted server catalogs and policies—never from caller-submitted JSON flags.

### 29.4. `evidenceRef` Requires Access Controls

Arbitrary URIs can leak signed access to raw logs. Use opaque controlled references protected by actor/action ACLs, auditing, and retention; even contract metadata reveals system and field names.

## 30. Policy-as-Code YAML: Binding Labels to Runtime Behavior

YAML serves as an **illustrative specification**, not an autonomous runtime engine. Applications require parsers, evaluators, approval flows, cache invalidation, PEP adapters, and contract tests.

~~~yaml
policy_id: LABEL_TO_CONTROL_ENFORCEMENT_EXAMPLE
version: 3
approval_state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
lesson: Labels without controls

governance:
  source_inventory_ref: TRUSTED_DATA_ASSET_AND_COPY_REGISTRY
  label_registry_ref: APPROVED_LABEL_PROVENANCE
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  role_action_registry_ref: VERIFIED_ACTOR_ACTION_ASSIGNMENTS
  retention_registry_ref: APPROVED_RETENTION_AND_HOLDS
  copy_registry_ref: DATA_COPY_AND_RECIPIENT_LINEAGE
  high_risk_decision_approver: data_security_with_owner
  classification_downgrade_requires_review: true

labels:
  taxonomy_version: LABELS_V5
  allowed_states:
    - VERIFIED
    - PROPOSED
    - INHERITED_VALID
    - STALE
    - CONFLICTED
    - UNKNOWN
    - EXCEPTION_APPROVED
  unknown_handling: NO_RAW_EGRESS_AND_REVIEW_FOR_HIGH_RISK
  stale_label_handling: RE_EVALUATE_BEFORE_HIGH_RISK_ACTION
  declassification: AUTHORIZED_VERSIONED_WORKFLOW_ONLY

decision_contract:
  required_dimensions:
    - trusted_actor_identity
    - tenant_and_record_scope
    - resource_and_field_identity
    - action
    - purpose
    - recipient
    - classification_and_provenance
    - data_lifecycle_state
    - current_policy_version
  default_for_missing_authority: DENY_OR_SCOPED_SAFE_FALLBACK
  client_supplied_label_as_authority: prohibited
  raw_export_from_view_masked_permission: prohibited

control_obligations:
  customer_status:
    purpose_ref: VIEW_DELIVERY_STATUS
    action_ref: VIEW_STATUS
    fields_allowed:
      - ORDER_REF
      - DELIVERY_STATUS
      - ESTIMATED_DELIVERY_AT
    forbidden_raw_fields:
      - RECIPIENT_PHONE
      - PAYMENT_CREDENTIAL_REF
      - SUPPORT_NOTE
    peps:
      - RECORD_TENANT_AUTHORIZATION
      - DATABASE_FIELD_PROJECTION
      - SERVER_OUTPUT_DTO
      - ERROR_SCHEMA
      - GATEWAY_LOG_ALLOWLIST
  support_contact:
    purpose_ref: ASSIGNED_SUPPORT_CASE
    action_ref: VIEW_MASKED_CONTACT
    representation: SERVER_MASKED
    raw_export: requires_separate_action_and_approval
  event_status:
    purpose_ref: INTERNAL_STATUS_SYNC
    envelope_check: BODY_KEY_HEADERS
    peps:
      - PRODUCER_FIELD_ALLOWLIST
      - BROKER_SUBSCRIBER_AUTHORIZATION
      - CONSUMER_RETENTION_AND_DLQ
  external_export:
    purpose_ref: APPROVED_RECIPIENT_USE
    peps:
      - EXPORT_SERVICE_PDP
      - FIELD_AND_ROW_ALLOWLIST
      - OUTPUT_OBJECT_ACCESS
      - COPY_LEDGER_AND_DISPOSITION
  rag_tool:
    purpose_ref: AUTHORIZED_SUPPORT_ANSWER
    peps:
      - SOURCE_ACL_RETRIEVAL_FILTER
      - TOOL_OUTPUT_FIELD_MINIMIZATION
      - MODEL_RECIPIENT_AND_RETENTION_APPROVAL

lifecycle:
  source_and_copies_have_distinct_retention: true
  record_hold_overrides_destructive_action_when_authorized: true
  restore_reapplies_current_labels_and_tombstones: true
  deletion_accepted_not_equal_verified: true
  historical_vendor_copies: REPORT_PENDING_HELD_UNKNOWN_EXPLICITLY

verification:
  schema_presence_not_equal_runtime_enforcement: true
  actual_effective_permissions: required
  positive_business_tests: required
  negative_tenant_and_field_tests: required
  api_success_and_error_paths: required
  event_log_export_and_ai_sinks: when_applicable
  source_health_and_coverage: required
  high_risk_independent_verification: as_approved
  verified_scope_and_policy_version: always_report

metrics:
  - labeled_sources
  - labeled_but_unenforced_controls
  - verified_pep_coverage
  - unknown_or_stale_label_count
  - excess_sensitive_output_fields
  - source_connector_unhealthy
  - missing_policy_to_pep_bindings
  - raw_export_denials_and_verified_grants
  - historical_copy_outcomes
  - retention_and_deletion_failures

review_triggers:
  - new_field_or_schema_version
  - classification_or_taxonomy_changed
  - actor_role_or_tenant_mapping_changed
  - new_export_or_recipient_or_vendor
  - logging_apm_or_dlp_rule_changed
  - ai_tool_or_rag_index_changed
  - backup_restore_or_cdc_replay
  - retention_hold_or_data_subject_request
  - control_bypass_or_incident
  - scanner_missing_or_partial
~~~

### 30.1. Do Not Equate Higher Labels with Blind "Allow Less"

Labels inform control duties, while actor, action, and purpose decide access. Valid payment workflows still need transaction refs; customer status endpoints never do even if the caller holds an out-of-scope `"admin"` role.

### 30.2. YAML Enforcement Requires Technical Delivery

Merging YAML proves neither that servers parse the policy, that PEPs shipped, nor that object ACLs updated. Reviewers must inspect effective configs, live behavior, and negative/positive tests.

### 30.3. Never Generalize `Unknown` Handling from Toy Examples

The snippet states `"no raw egress for high risk"`; production authorities must calibrate fallbacks against real risks, critical availability, and statutory duties without inventing deadlines or legal tags.

### 30.4. Separate Policy Binding Gaps from Detector False Positives

If detectors tag `Restricted` accurately while PEPs ignore the rule, that is an enforcement gap. If detectors mislabel data, that is a classification-quality issue. Both can happen simultaneously with distinct fixes.

## 31. PostgreSQL: Recording Labels, Control Bindings, and Verification Facts

Eliminating label-only designs requires tracking **labeled subjects, expected control points, and actual verification outcomes**. The DDL below is illustrative PostgreSQL; production needs tenant-aware composite FKs/RLS, indexes, retention, event auditing, enum constraints, and write permissions restricted to trusted evaluators.

~~~sql
CREATE TABLE governed_data_subjects (
    data_subject_ref       TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    subject_kind           TEXT NOT NULL,
    source_system_ref      TEXT NOT NULL,
    source_version_ref     TEXT NOT NULL,
    accountable_owner_ref  TEXT,
    purpose_profile_ref    TEXT,
    created_at             TIMESTAMPTZ NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_label_assignments (
    label_assignment_ref   TEXT PRIMARY KEY,
    data_subject_ref       TEXT NOT NULL,
    canonical_field_ref    TEXT,
    taxonomy_version_ref   TEXT NOT NULL,
    sensitivity_label_ref  TEXT NOT NULL,
    label_state            TEXT NOT NULL,
    label_provenance_ref   TEXT,
    verified_owner_ref     TEXT,
    observed_at            TIMESTAMPTZ,
    verified_at            TIMESTAMPTZ,
    FOREIGN KEY (data_subject_ref)
      REFERENCES governed_data_subjects(data_subject_ref)
);

CREATE TABLE governed_control_requirements (
    requirement_ref        TEXT PRIMARY KEY,
    data_subject_ref       TEXT NOT NULL,
    canonical_field_ref    TEXT,
    actor_profile_ref      TEXT NOT NULL,
    purpose_ref            TEXT NOT NULL,
    action_ref             TEXT NOT NULL,
    recipient_ref          TEXT NOT NULL,
    expected_effect        TEXT NOT NULL,
    target_pep_ref         TEXT NOT NULL,
    control_policy_ref     TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    state                  TEXT NOT NULL,
    FOREIGN KEY (data_subject_ref)
      REFERENCES governed_data_subjects(data_subject_ref)
);

CREATE TABLE governed_control_verifications (
    verification_ref       TEXT PRIMARY KEY,
    requirement_ref        TEXT NOT NULL,
    deployment_version_ref TEXT,
    verification_state     TEXT NOT NULL,
    tested_actor_profile   TEXT,
    tested_action_ref      TEXT,
    tested_boundary_ref    TEXT,
    tested_source_health   TEXT,
    evidence_ref           TEXT,
    verified_at            TIMESTAMPTZ,
    verifier_role_ref      TEXT,
    FOREIGN KEY (requirement_ref)
      REFERENCES governed_control_requirements(requirement_ref)
);

CREATE TABLE governed_control_findings (
    finding_ref            TEXT PRIMARY KEY,
    requirement_ref        TEXT NOT NULL,
    risk_tier              TEXT NOT NULL,
    category               TEXT NOT NULL,
    owner_ref              TEXT,
    remediation_ref        TEXT,
    finding_state          TEXT NOT NULL,
    first_detected_at      TIMESTAMPTZ NOT NULL,
    latest_observed_at     TIMESTAMPTZ,
    evidence_ref           TEXT
);
~~~

### 31.1. "Subject" Here Means Governed Asset, Not Natural Person

`governed_data_subjects` uses `subjectRef` to denote **governed targets** (datasets/APIs/fields), not personal data subjects. Production schemas should use clearer names like `governed_assets` to avoid privacy terminology collisions.

### 31.2. Label Presence and PEP Verification Are Distinct Facts

A label assignment may be `VERIFIED`, yet out of 4 `control_requirements`, only 2 reach `SINK_VERIFIED`. Report the 2 missing controls rather than claiming `"protected"` just because the label exists.

### 31.3. Verification History Demands Immutable Event Logs

Latest-state rows can be overwritten; maintain append-only event records detailing approver, timestamp, `ruleVersion`, and actual readbacks. The simplified DDL omits full event journaling.

### 31.4. Tenant Isolation

Foreign keys on `data_subject_ref` alone do not align parent and child tenants automatically; add tenant-aware composite keys, RLS/ABAC, and server-side authorization. Never accept caller-supplied `tenantRef` as authority.

### 31.5. Evidence Can Be Sensitive

`tested_boundary`/`fieldRef` names, source registries, and `evidenceRef` expose system architecture and data flows; enforce read/export ACLs, audits, and retention. Never persist raw matched phones or passwords in these tables.

## 32. SQL: Finding Control Requirements Lacking Effective Verification

This query fetches the latest verification state per requirement within backend-authorized tenant scope. It **does not independently verify** data-plane runtime behavior; it summarizes evaluator records.

~~~sql
WITH latest_verification AS (
    SELECT DISTINCT ON (v.requirement_ref)
        v.requirement_ref,
        v.verification_state,
        v.tested_source_health,
        v.evidence_ref,
        v.verified_at
    FROM governed_control_verifications AS v
    ORDER BY
        v.requirement_ref,
        v.verified_at DESC NULLS LAST,
        v.verification_ref DESC
)
SELECT
    r.requirement_ref,
    r.data_subject_ref,
    r.canonical_field_ref,
    r.action_ref,
    r.expected_effect,
    r.target_pep_ref,
    r.policy_version_ref,
    COALESCE(v.verification_state, 'UNVERIFIED')
      AS verification_state,
    v.verified_at,
    v.tested_source_health,
    v.evidence_ref
FROM governed_control_requirements AS r
JOIN governed_data_subjects AS s
  ON s.data_subject_ref = r.data_subject_ref
LEFT JOIN latest_verification AS v
  ON v.requirement_ref = r.requirement_ref
WHERE s.tenant_scope_ref = :authorized_tenant_scope_ref
  AND r.state = 'ACTIVE'
  AND (
      v.verification_state IS NULL
      OR v.verification_state <> 'VERIFIED_IN_SCOPE'
      OR v.evidence_ref IS NULL
      OR v.tested_source_health <> 'HEALTHY'
      OR v.verified_at < :freshness_cutoff
  )
ORDER BY r.action_ref, r.data_subject_ref;
~~~

### 32.1. `VERIFIED_IN_SCOPE` Requires Exact Boundaries

Verifying the `v2` API success path does not verify the `v1` error path or Kafka. Queries assume evaluators isolate `requirementRef` by exact PEP + profile + tested boundary and enforce freshness/version checks.

### 32.2. Newer Smoke Tests Cannot Overwrite Unrelated Policy Gaps

A newer smoke test on another `deploymentVersion` must not mask missing verification on the live release. Production queries must filter exact live `deploymentVersion`/`policyVersion` and qualified verification types rather than timestamps alone.

### 32.3. Zero Evidence Does Not Mean Zero Requirements

If policies failed to materialize `control_requirements` for a new source, queries return empty sets. Run an **expected control obligation reconciliation** from trusted inventories and owner-approved matrices instead of counting existing rows only.

### 32.4. Keep `OVERDUE` and `UNKNOWN` Visible

When scanners receive `403`, set `verification_state` to `PARTIAL`/`UNKNOWN`; source health is first-class. Never mark `VERIFIED` because a query returned empty after an access error.

## 33. SQL: Measuring Labeled-but-Unenforced Obligations

A metric contract can define **labeled-but-unenforced requirements** as active control requirements on labeled subjects lacking **qualified fresh verification**. Note this counts *control–boundary requirements*, not unique field identities.

~~~sql
WITH latest_per_requirement AS (
    SELECT DISTINCT ON (requirement_ref)
        requirement_ref,
        verification_state,
        tested_source_health,
        verified_at,
        evidence_ref
    FROM governed_control_verifications
    ORDER BY
        requirement_ref,
        verified_at DESC NULLS LAST,
        verification_ref DESC
)
SELECT
    r.action_ref,
    r.expected_effect,
    COUNT(DISTINCT r.requirement_ref)
      AS total_control_requirements,
    COUNT(DISTINCT r.requirement_ref) FILTER (
      WHERE v.verification_state = 'VERIFIED_IN_SCOPE'
        AND v.tested_source_health = 'HEALTHY'
        AND v.evidence_ref IS NOT NULL
        AND v.verified_at >= :freshness_cutoff
    ) AS currently_verified,
    COUNT(DISTINCT r.requirement_ref) FILTER (
      WHERE v.verification_state IS NULL
         OR v.verification_state <> 'VERIFIED_IN_SCOPE'
         OR v.tested_source_health IS DISTINCT FROM 'HEALTHY'
         OR v.evidence_ref IS NULL
         OR v.verified_at < :freshness_cutoff
    ) AS unenforced_or_unverified
FROM governed_control_requirements r
JOIN governed_data_subjects s
  ON s.data_subject_ref = r.data_subject_ref
JOIN governed_label_assignments l
  ON l.data_subject_ref = s.data_subject_ref
LEFT JOIN latest_per_requirement v
  ON v.requirement_ref = r.requirement_ref
WHERE s.tenant_scope_ref = :authorized_tenant_scope_ref
  AND r.state = 'ACTIVE'
GROUP BY r.action_ref, r.expected_effect
ORDER BY r.action_ref, r.expected_effect;
~~~

### 33.1. `unenforced_or_unverified` Does Not Always Mean Proven Vulnerability

A PEP may be blocking properly yet lack fresh test proof. Separate `PROVEN_BYPASS`, `CONFIGURED_UNVERIFIED`, `PARTIAL`, `UNREACHABLE`, and `VERIFIED_OK`—never flag every missing test as a confirmed breach.

### 33.2. Watch Out for Double Counting on Field-Label Joins

Joining label assignments can multiply rows when subjects span multiple fields or versions. `COUNT(DISTINCT requirement_ref)` helps, while production queries must join exact `fieldRef`, current schema, and current policy to exclude stale labels.

### 33.3. Expected Obligations Come from Outside the Requirements Table

If a new service carries `Restricted` labels with zero rows in `control_requirements`, SQL shows zero gaps. Materialize expected obligations from independent inventories and owner-reviewed matrices, comparing expected vs. actual.

### 33.4. Zero Denominators Yield `N/A`

When `total = 0`, verification rate is `N/A`, never `100%`. Whenever source inventories contain unknowns, report explicit coverage limits.

## 34. Java: Policy Gate Detecting Missing Labels or Missing PEPs

This Java 17+ gate evaluates **control readiness**. Trusted adapters must populate booleans from policy stores, deployments, runtime access checks, and evidence—never directly from HTTP callers.

~~~java
import java.util.Objects;

enum ControlGateEffect {
    READY_FOR_SCOPED_USE,
    HOLD_FOR_REVIEW,
    BLOCK
}

record TrustedLabelFacts(
    String resourceRef,
    String classificationRef,
    String labelState,
    boolean ownerAndProvenanceCurrent,
    boolean purposeAndRecipientApproved
) {}

record EnforcementFacts(
    boolean policyBindingExists,
    boolean pepConfiguredForAction,
    boolean pepDeployedAtBoundary,
    boolean actualNegativeAccessTestPassed,
    boolean actualPositiveBusinessTestPassed,
    boolean sensitiveOutputFieldsAbsentWhenNotNeeded,
    boolean sinkAndErrorPathScopeVerified,
    boolean connectorHealthSufficient,
    boolean verificationEvidenceCurrent
) {}

record ControlGateResult(
    ControlGateEffect effect,
    String reasonCode
) {
    boolean ready() {
        return effect == ControlGateEffect.READY_FOR_SCOPED_USE;
    }
}

public final class LabelToControlGate {

    public ControlGateResult evaluate(
        TrustedLabelFacts label,
        EnforcementFacts controls
    ) {
        Objects.requireNonNull(label, "label");
        Objects.requireNonNull(controls, "controls");

        if (label.resourceRef() == null
            || label.resourceRef().isBlank()
            || label.classificationRef() == null) {
            return hold("RESOURCE_OR_LABEL_UNKNOWN");
        }
        if (!"VERIFIED".equals(label.labelState())
            || !label.ownerAndProvenanceCurrent()) {
            return hold("LABEL_NOT_TRUSTED_OR_STALE");
        }
        if (!label.purposeAndRecipientApproved()) {
            return block("PURPOSE_OR_RECIPIENT_NOT_APPROVED");
        }
        if (!controls.policyBindingExists()) {
            return block("LABEL_WITHOUT_POLICY_BINDING");
        }
        if (!controls.pepConfiguredForAction()) {
            return block("POLICY_WITHOUT_PEP");
        }
        if (!controls.pepDeployedAtBoundary()) {
            return block("PEP_NOT_DEPLOYED");
        }
        if (!controls.connectorHealthSufficient()
            || !controls.verificationEvidenceCurrent()) {
            return hold("CONTROL_EVIDENCE_NOT_CURRENT");
        }
        if (!controls.actualNegativeAccessTestPassed()
            || !controls.sensitiveOutputFieldsAbsentWhenNotNeeded()
            || !controls.sinkAndErrorPathScopeVerified()) {
            return block("EFFECTIVE_ACCESS_OR_DATA_EGRESS_FAILED");
        }
        if (!controls.actualPositiveBusinessTestPassed()) {
            return block("NECESSARY_FUNCTIONALITY_BROKEN");
        }
        return new ControlGateResult(
            ControlGateEffect.READY_FOR_SCOPED_USE,
            "TRUSTED_LABEL_AND_BOUNDARY_CONTROLS_VERIFIED"
        );
    }

    private static ControlGateResult hold(String reason) {
        return new ControlGateResult(
            ControlGateEffect.HOLD_FOR_REVIEW, reason
        );
    }

    private static ControlGateResult block(String reason) {
        return new ControlGateResult(
            ControlGateEffect.BLOCK, reason
        );
    }
}
~~~

### 34.1. Gates Never Approve Solely Because Source Tags Exist

`policyBindingExists`, deployed PEPs, runtime tests, and source health must all hold; the code intentionally separates `LABEL_NOT_TRUSTED_OR_STALE` from `LABEL_WITHOUT_POLICY_BINDING`.

### 34.2. Evidence Scope Follows Action

Passing a `VIEW_STATUS` test never approves `EXPORT_RAW`. Production evaluators must match exact `policyVersion`, actor/action, resource/tenant, recipient, tested paths, deployment/version, and freshness.

### 34.3. `READY_FOR_SCOPED_USE` Is Not Universal Compliance

Results cover only the verified scope. Historical copies, external recipients, backups, and deletions carry separate control obligations requiring independent checks.

### 34.4. Missing Labels Need Not Kill All Availability

High-risk actions and raw exports may block or require review, whereas public-safe operations with approved fallbacks can proceed per authority. While the example returns `HOLD`, real deployments align fallbacks with policy and safety budgets.

### 34.5. Zero Raw Values Inside Decisions

Records carry opaque references and booleans—zero phone numbers, tokens, or payloads. Bounded reason codes keep logs and audits leak-free.

## 35. Spring Boot: Integrating the Gate Across Trusted Fact Sources

A governance endpoint may surface control readiness to operators, yet clients must never supply `VERIFIED` flags. The backend pulls facts from authoritative catalogs, policy stores, and adapters inspecting actual PEPs.

~~~java
import org.springframework.stereotype.Service;

public interface TrustedClassificationProvider {
    TrustedLabelFacts requireCurrentLabel(String controlledSubjectRef);
}

public interface EffectiveControlEvidenceProvider {
    EnforcementFacts loadEffectiveEvidence(
        String controlledSubjectRef,
        String actorProfileRef,
        String actionRef,
        String policyVersionRef
    );
}

public interface AuthorizedGovernanceCaller {
    void requireControlReviewPermission(String controlledSubjectRef);
    String actorRef();
}

public interface ControlDecisionAudit {
    void appendDecision(
        String subjectRef,
        String actorRef,
        String reasonCode
    );
}

public record ScopedControlResult(
    String controlledSubjectRef,
    String effect,
    String reasonCode
) {}

@Service
public final class DataLabelControlReviewService {

    private final TrustedClassificationProvider classification;
    private final EffectiveControlEvidenceProvider effectiveControls;
    private final AuthorizedGovernanceCaller caller;
    private final ControlDecisionAudit audit;
    private final LabelToControlGate gate;

    public DataLabelControlReviewService(
        TrustedClassificationProvider classification,
        EffectiveControlEvidenceProvider effectiveControls,
        AuthorizedGovernanceCaller caller,
        ControlDecisionAudit audit,
        LabelToControlGate gate
    ) {
        this.classification = classification;
        this.effectiveControls = effectiveControls;
        this.caller = caller;
        this.audit = audit;
        this.gate = gate;
    }

    public ScopedControlResult assess(
        String controlledSubjectRef,
        String actorProfileRef,
        String actionRef,
        String policyVersionRef
    ) {
        caller.requireControlReviewPermission(controlledSubjectRef);

        TrustedLabelFacts label =
            classification.requireCurrentLabel(controlledSubjectRef);

        EnforcementFacts evidence =
            effectiveControls.loadEffectiveEvidence(
                controlledSubjectRef,
                actorProfileRef,
                actionRef,
                policyVersionRef
            );

        ControlGateResult result = gate.evaluate(label, evidence);

        audit.appendDecision(
            controlledSubjectRef,
            caller.actorRef(),
            result.reasonCode()
        );

        return new ScopedControlResult(
            controlledSubjectRef,
            result.effect().name(),
            result.reasonCode()
        );
    }
}
~~~

### 35.1. This Is a Review Service, Not Runtime Request Authorization

It assesses control readiness and verification posture; live **API, DB, broker, and export PEPs** must enforce every request in real time. Yesterday's green readiness report never excuses today's runtime bypass.

### 35.2. Wiring the Spring Bean

`LabelToControlGate` is plain Java; register it via `@Bean` or `@Component` alongside authentication, RLS, input validation, API scopes, and typed error handlers. Snippets illustrate structural separation only.

### 35.3. Scoping Attacks

If Reviewer A submits a `controlledSubjectRef` belonging to Tenant B, `requireControlReviewPermission` must deny before loading sensitive evidence. Constrain actor profiles and policy versions to approved review scopes so callers cannot spoof verdicts.

### 35.4. Caching, Transactions, and Policy Drift

Label and PEP evidence can change mid-assessment. Pin exact versions and `snapshotRef`, revalidate upon change, and avoid confusing proof from deployment `v2` with live PEP `v3`. Never swallow audit write failures as false completions.

### 35.5. Minimal Responses

Keep raw field samples and secret-bearing policies out of governance APIs; `effect`, `reasonCode`, and opaque refs suffice for workflows while full evidence lives in protected stores.

## 36. JUnit: Catching Label-Only, `Unknown`, and Broken Functionality

Unit tests run on Java 17+ and JUnit Jupiter using synthetic metadata helpers. They verify gating logic rather than **replacing integration tests against deployed PEPs**.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class LabelToControlGateTest {

    private final LabelToControlGate gate = new LabelToControlGate();

    private TrustedLabelFacts trusted() {
        return new TrustedLabelFacts(
            "synthetic-resource",
            "CONFIDENTIAL",
            "VERIFIED",
            true,
            true
        );
    }

    private EnforcementFacts controls(
        boolean binding,
        boolean pepDeployed,
        boolean deniedWrongActor,
        boolean positiveBusinessWorks
    ) {
        return new EnforcementFacts(
            binding,                  // policy binding exists
            true,                     // configured PEP
            pepDeployed,              // deployed PEP
            deniedWrongActor,         // negative test
            positiveBusinessWorks,    // positive test
            true,                     // no unnecessary fields
            true,                     // sink/error paths
            true,                     // source health
            true                      // fresh evidence
        );
    }

    @Test
    void labelAloneDoesNotPermitSensitiveAccess() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(false, false, false, true)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals("LABEL_WITHOUT_POLICY_BINDING", result.reasonCode());
    }

    @Test
    void configuredButNotDeployedPEPIsNotEnough() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, false, false, true)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals("PEP_NOT_DEPLOYED", result.reasonCode());
    }

    @Test
    void actualUnauthorizedReaderMustBeDenied() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, true, false, true)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals(
            "EFFECTIVE_ACCESS_OR_DATA_EGRESS_FAILED",
            result.reasonCode()
        );
    }

    @Test
    void missingNecessaryFunctionIsNotGoodMinimization() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, true, true, false)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals("NECESSARY_FUNCTIONALITY_BROKEN", result.reasonCode());
    }

    @Test
    void staleOrUnknownLabelNeedsReview() {
        TrustedLabelFacts unknown = new TrustedLabelFacts(
            "synthetic-resource",
            "UNKNOWN",
            "UNKNOWN",
            false,
            false
        );
        ControlGateResult result = gate.evaluate(
            unknown,
            controls(true, true, true, true)
        );
        assertEquals(
            ControlGateEffect.HOLD_FOR_REVIEW,
            result.effect()
        );
    }

    @Test
    void trustedLabelWithVerifiedPEPsMayPassInScope() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, true, true, true)
        );
        assertTrue(result.ready());
        assertEquals(
            "TRUSTED_LABEL_AND_BOUNDARY_CONTROLS_VERIFIED",
            result.reasonCode()
        );
    }

    @Test
    void unhealthySinkCannotBeCalledVerified() {
        EnforcementFacts stale = new EnforcementFacts(
            true, true, true, true, true,
            true, true,
            false, // unhealthy connector
            false  // stale evidence
        );
        ControlGateResult result = gate.evaluate(
            trusted(), stale
        );
        assertEquals(
            ControlGateEffect.HOLD_FOR_REVIEW,
            result.effect()
        );
    }
}
~~~

### 36.1. Negative and Positive Tests Both Act as Exit Gates

Even with valid labels, if unauthorized users read raw bytes, fail. Equally, if deny-all breaks legitimate courier or payment tasks, fail. Proper controls **block invalid paths while serving strictly needed data to authorized flows**.

### 36.2. Test Provider and Metadata Spoofing

Write integration tests sending `classification=Public`, another user's `tenantRef`, `action=EXPORT_RAW`, stale `policyVersion`, and forged `evidenceRef`. Verify the backend never treats them as authoritative.

### 36.3. Test Effective PEPs Against Real Payloads

Unit gates mock booleans; runtime suites must call live endpoints, verify raw paths/values are absent from bodies, inspect downstream log/broker/export sinks, and verify source health.

### 36.4. Fallback and Error Modes

Inject PDP outages, stale caches, I/O faults, monitor-only DLP, GraphQL resolver fallbacks, and service-account bypasses. Verify approved policy never fails open to `ALLOW_RAW`.

## 37. Integration, Contract, and End-to-End Verification

A test strategy against label-only architectures covers **policy semantics**, **runtime PEPs**, **copy protection**, and **operational health**.

### 37.1. API Tests

- Authorized customer `GET status` returns only the 3 required fields—never `recipientPhone`, `paymentCredentialRef`, or `supportNote`.
- Tenant A user cannot read Tenant B orders even with a known `orderRef`.
- Support receives masked contacts on assigned cases without bulk raw exports.
- `400`/`403`/`500` error responses never echo request bodies, headers, or debug traces carrying sensitive data.
- Nested GraphQL resolvers, pagination, search autocomplete, and legacy `v1` endpoints offer zero bypasses.
- Inspecting network JSON with CSS disabled exposes zero unneeded client fields.

### 37.2. DB/Query Tests

- Status queries never execute `SELECT *`; actual SQL uses projected columns.
- Service DB principals hold no blanket raw column grants beyond scope.
- Row-level/tenant isolation is enabled and verified under actual application DB roles.
- Query logs, slow-query traces, and bind captures omit unauthorized sensitive values.
- Derived columns like `contactLine` preserve semantic PII lineage.

### 37.3. Export/Event/Log Tests

- Exports enforce dedicated authorization; denied users generate neither files nor signed URLs.
- Kafka event bodies, keys, headers, DLQs, and archives match policy.
- Synthetic canaries never appear inside app logs, gateways, APM traces, or third-party sinks.
- Object storage denies effective public access while preserving tags and bound IAM rules.
- Vendor deletion `accepted` never auto-promotes to `VERIFIED_DISPOSED`.
- Replays and restores never resurrect deleted/corrected records or stale downgraded labels.

### 37.4. AI and Non-Production Tests

- Different-tenant RAG chunks never enter retrieved tool responses before the model.
- Vendor/tool outputs receive no raw notes beyond approved purpose.
- Live production data is never cloned casually into CI; fake canaries and credentials never call external providers.
- Training datasets stay strictly separated from approved operational uses under owner sign-off.
- AI index deletions and label upgrades propagate per `sourceVersion` and copy ledgers.

### 37.5. Governance and Observability Tests

- New sources/fields automatically materialize expected control obligations instead of vanishing from dashboards.
- `Unknown`, conflicted, and stale labels never default to `Public`.
- DLP `403`s or truncated pagination raise explicit coverage gaps.
- Policy downgrades and exceptions enforce authorized approvers and expiries.
- Stale evidence or PEP drift revokes `fully verified` claims.
- Exceptions and holds preserve audit trails and lawful retention.

## 38. CI/CD Gates: Checking "Labels Have PEPs" Prior to Release

Policy or schema edits must trigger test and enforcement plans rather than merely updating catalog tags.

~~~mermaid
flowchart TD
    A["Schema / source / classification change"] --> B["Trusted field and purpose diff"]
    B --> C["Expected control obligations materializer"]
    C --> D{"Every required boundary has PEP mapping?"}
    D -->|No| E["Block or route scoped review"]
    D -->|Yes| F["Compile policy and API/event/export contracts"]
    F --> G["Static DTO/SQL/IAM/DLP checks"]
    G --> H["Synthetic positive + negative runtime tests"]
    H --> I{"PEP and business tests pass?"}
    I -->|No| J["Reject release with finding"]
    I -->|Yes| K["Deploy with version pinning"]
    K --> L["Verify actual target/sink state"]
    L --> M{"Evidence + source health sufficient?"}
    M -->|No| N["Partial/Unknown and escalation"]
    M -->|Yes| O["Verified within documented scope"]
    O --> P["Monitor drift, new copies and exceptions"]
~~~

### 38.1. Never Hardcode Unreviewed Blanket Denies

Build gates can block high-risk raw egress while applying approved policy-aware handling across other environments and actions. Where statutory availability duties apply, provide governed escalations rather than letting developers disable tests silently.

### 38.2. Using Sample Data Safely

Use synthetic marker tokens and fake tenants while blocking external egress. Never dump live production rows into CI stdout, test reports, or issue trackers to demonstrate a leak.

### 38.3. A Green Build Does Not Guarantee Healthy Production

Deployment configs, roles, and gateway versions can drift from CI; run live effective-access checks, target ACL readbacks, and canary tests post-deploy. Never equate `codeMerged=true` with `control_verified=true`.

### 38.4. Policy Drift Triggers

Taxonomy changes, source schema updates, new model providers, new SaaS recipients, APM SDK upgrades, bucket policy edits, backup restores, and exception expiries must invalidate impacted evidence and trigger re-reviews.

## 39. Metrics: Measuring Control Coverage Separately from Label Coverage

Never rely on `"percentage of labeled assets"` as your sole data-protection KPI. Sound programs track **expected controls and verified runtime outcomes**.

| Metric | Numerator / denominator | Meaning |
|---|---|---|
| Classified asset coverage | Verified-labeled assets / expected in-scope assets | Label breadth |
| Field label coverage | Verified field identities / eligible field identities | Field coverage |
| Expected control coverage | Materialized PEP bindings / expected policy obligations | Control design completeness |
| Deployed PEP coverage | Obligations with deployed PEPs / expected obligations | Deployment progress |
| Verified PEP coverage | Passing tested requirements / eligible requirements | Enforcement proof |
| Labeled-but-unenforced | Labeled requirements lacking passing effective PEPs | Direct anti-pattern indicator |
| High-risk residual fields | `Restricted`/`Unknown` fields still exposed out of purpose | Risk priority |
| Evidence freshness | Current verified evidence / required evidence | Trustworthiness |
| Unknown/partial source coverage | Unobservable/partial scopes / planned scopes | Visibility gaps |
| Newly added unreviewed fields | Schema diffs lacking trusted policy bindings | Drift |
| Export access violations | Denials/grants by actual purpose and actor | Egress oversight |
| Historical copy outcomes | `Verified`/`Pending`/`Held`/`Unknown` per copy | Lifecycle tracking |
| Retention/deletion failures | Overdue verified disposition actions | Lifecycle integrity |
| Regression/recurrence | Previously fixed bypass paths reopening | Operational resilience |

### 39.1. Illustrative Formulas

Let \(O\) be expected control obligations within scope and \(V\subseteq O\) be obligations backed by **valid current runtime verification**:

\[
\text{ControlCoverage} = \frac{|V|}{|O|},\quad |O|>0.
\]

\[
\text{LabeledButUnenforced} = |\{o\in O: \operatorname{label}(o)\text{ present} \land o\notin V\}|.
\]

Whenever \(|O|=0\), report `N/A`—**never** `100%`. Whenever expected obligations remain incomplete due to inventory blind spots, state `Unknown` and explicit coverage limits.

### 39.2. "Unverified" Differs from "Exploitable"

An active PEP missing recent tests reads `CONFIGURED_UNVERIFIED`/`PARTIAL`. A failing check exposing raw data reads `PROVEN_BYPASS`. Both need remediation at distinct priorities.

### 39.3. Risk-Tier Breakdown

One `Restricted` field leaking out of bounds outweighs a hundred untested `Public` rules; slice metrics by classification, action, recipient, boundary, and live incidents rather than showing one blended percentage.

### 39.4. Business Correctness

Never award high control coverage to a broken deny-all gate halting authorized workflows. Track necessary-field completeness and legitimate-transaction success alongside denials.

## 40. Prometheus / PromQL: Aggregates and Source Health

Exporters publish aggregate counts and gauges from **one consistent snapshot**. Never emit `fieldRef`, `customerRef`, raw URLs, `orderRef`, or `evidenceRef` inside time-series labels.

~~~text
label_control_expected_requirements{environment="production",boundary_type="api_response",risk_tier="high"} 40
label_control_verified_requirements{environment="production",boundary_type="api_response",risk_tier="high"} 31
label_control_unverified_requirements{environment="production",boundary_type="api_response",risk_tier="high"} 9
label_control_proven_bypasses{environment="production",boundary_type="api_response",risk_tier="high"} 1
label_control_unknown_sources{environment="production",source_type="saas"} 2
label_control_excess_sensitive_fields{environment="production",risk_tier="restricted"} 1
label_control_copy_pending{environment="production",copy_type="external"} 3
label_control_snapshot_timestamp_seconds{environment="production"} 1796040000
~~~

### 40.1. Verified Control Coverage

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_verified_requirements
)
/
sum by (environment, boundary_type, risk_tier) (
  label_control_expected_requirements
)
~~~

Zero denominators or missing time series must surface `N/A` and health alerts—never mistake a dead exporter for zero gaps.

### 40.2. Proven Bypass Alerts

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_proven_bypasses
) > 0
~~~

Approved incident policy dictates severity thresholds and routing; one exposed high-risk public field demands urgent action even at 99% coverage.

### 40.3. Staleness

~~~promql
time()
-
label_control_snapshot_timestamp_seconds{
  environment="production"
}
~~~

Freshness targets depend on source criticality and churn—avoid hardcoding one arbitrary minute or day window across all systems.

### 40.4. Gauges vs. Counters

Verified counts can drop after schema/policy changes or lost sensors, making them snapshot gauges—avoid `rate()` or `increase()`. If counting incidents per hour, emit dedicated deduplicated idempotent event counters.

### 40.5. Source Outage Alerts

A dashboard reading `"0 PII leaks"` lies whenever a scanner hits `403` or DLP switches to disabled. Export source health, `lastHealthyAt`, planned inventory coverage, and `Unknown` counts, and alert on silence.

## 41. Prioritizing Unenforced Labels

Control gaps range from architecture debt to live security incidents. Rank remediation by **effective exposure, sensitivity, recipient, exploitability/context, volume, and current obligations** rather than labels alone.

| Scenario | Example | Appropriate response |
|---|---|---|
| Live raw `Restricted` exposure | Public cloud object holding credentials | Incident containment / secret rotation |
| Cross-tenant data readable | Customer API BOLA | Incident / security response |
| Unauthorized external raw export | Vendor CSV copy | Halt egress, log copy ledger, engage sponsor |
| Configured yet untested PEP | Internal dashboard lacking negative tests | Verification backlog with due date |
| `Unknown` label on unscannable docs | Encrypted archive | Conservative access and owner review |
| Stale policy cache | Raw access survives label upgrade | Cache invalidation / revalidation fix |
| UI-only masking | Network returns `Confidential` phone | Backend DTO remediation |
| Monitor-only DLP on risky channel | Alerts without blocking where required | Enforce and test channel policy |
| Broken deletion job | Expired records/copies linger | Lifecycle fix / hold verification |
| Unauthorized backup restore | Legacy raw records re-served | Restore-gate incident review |
| Unapproved analytics repurposing | Operations dataset used for marketing | Purpose/recipient governance |
| Static low-risk document untested | Minor internal doc | Scheduled assurance |

### 41.1. Never Treat Every Evidence Gap as a Breach

Missing proof yields `UNVERIFIED`/`UNKNOWN` with risk-driven investigation deadlines. Confirmed unauthorized raw exposure triggers formal escalation and immediate containment.

### 41.2. Security Incidents Differ from Scheduled Reviews

Active leaks follow incident response immediately instead of waiting for quarterly classification cycles. Review calendars handle root-cause remediation and lingering copies.

### 41.3. Real Content Outranks Stale Catalog Labels

Active tokens exposed in public logs pose critical risk even if the source catalog marked them `Internal`. Severity stems from actual content and context rather than source-label ceilings.

## 42. Runbook: When Labeled Data Still Leaks

1. **Record exact scope:** `sourceRef`/`fieldRef`/record family, trusted label/version, actor/action/purpose/recipient, observed boundary/deployment, `detectedAt`, severity, and controlled `evidenceRef`. Never paste raw values into tickets.
2. **Classify the signal:** confirmed raw egress, config-only gap, failed test, missing PEP mapping, `Unknown`/stale label, or scanner outage.
3. **Escalate live exposure:** public `Restricted` objects, cross-tenant reads, active credentials, and external raw exports warrant immediate containment.
4. **Contain the boundary:** disable unsafe endpoints/exports, tighten object/role grants, revoke risky links, deploy server-side projections, and rotate exposed secrets where appropriate while preserving safe legitimate operations.
5. **Verify actual actors:** test verified principals, resource permissions, tenants, actions, and recipients—distrust UI badges and client-declared labels.
6. **Trace policy bindings:** audit expected control matrices, PDP versions, PEP deployments, cache invalidation, audit logs, and exceptions.
7. **Sweep every egress channel:** API success/error handlers, GraphQL, direct DB/exports, Kafka bodies/keys/headers/DLQs, gateways/APMs, SaaS, AI tools, caches, and legacy API versions.
8. **Inventory affected copies:** sources, snapshots, exports, local downloads, external recipients, logs, warehouses, RAG indexes, and backups using per-copy statuses instead of sweeping erasure claims.
9. **Check retention, holds, and deletion:** avoid rashly purging records under holds or DR dependencies; execute authorized disposition and restore gates.
10. **Fix root cause:** record/field authorization, DTO projections, DLP PEP bindings, service IAM, event schemas, log allowlists, and vendor controls rather than tweaking catalog badges.
11. **Prevent regression:** enforce strict schemas and CI checks combining negative access, positive business workflows, synthetic sink canaries, source health, and drift alerts.
12. **Revalidate in production scope:** confirm effective grants and target ACLs across active versions with timestamps and independent verification per policy.
13. **Separate closure tracks:** governance reviews may conclude with action plans while remediation continues; containment never proves historical copies are disposed.
14. **Report transparently:** document verified fixed paths, residual `Unknown`/`Pending`/`Held` items, blind spots, root causes, policy updates, and next owners/actions.
15. **Wire review triggers:** rerun affected checks whenever labels, schemas, recipients, SDKs, policies, restore paths, or export features change.

### 42.1. Never Use Destructive Shortcuts to Close Fast

Deleting backup vaults, shared KMS keys, or production logs outside hold/DR policies destroys evidence and availability. Follow incident evidence rules and approved disposition workflows.

### 42.2. Never Leak More Payloads During Investigation

Use synthetic canaries and controlled forensic vaults instead of pasting real phones or secrets into Slack, tickets, or metrics; investigation copies also require lifecycles.

### 42.3. Closure Gates Demand Data-Plane Proof

Merged PRs, edited YAML, or new tags do not close issues. Reviewers must observe actual blocked access, omitted fields, and live source/sink health, as labels and traces go stale.

## 43. Case Study: Delivery API Labeled `Confidential` Still Emits Raw Data

### 43.1. Technical Context

A hypothetical platform runs Order Service (Spring Boot), PostgreSQL, Redis cache, Kafka topics, a data warehouse, cloud exports, Support SaaS, an APM/log collector, a backup vault, and a RAG support bot. The catalog marks `recipientPhone=Confidential`, `paymentCredentialRef=Restricted`, `supportNote=Unknown`, and `deliveryStatus=Internal`. Product wants customers to view order status **without** exposing courier or payment workflow data.

### 43.2. Behavior Prior to Fix

~~~json
{
  "orderRef": "ORDER_FAKE_01234",
  "deliveryStatus": "IN_TRANSIT",
  "estimatedDeliveryAt": "2026-11-30T12:00:00Z",
  "recipientPhone": "SYNTHETIC_PHONE_ONLY",
  "shippingAddress": "SYNTHETIC_ADDRESS_ONLY",
  "paymentCredentialRef": "SYNTHETIC_TOKEN_REF",
  "supportNote": "SYNTHETIC_TEST_NOTE",
  "internalRiskScore": 42
}
~~~

The API serializes the full `OrderEntity`; the frontend renders only the first 3 fields. The catalog claims `"100% fields classified"`, yet responses ship 5 unapproved fields. Meanwhile a service account runs bulk CSV exports, logs capture query parameters, and legacy `v1` Kafka events put `recipientPhone` in the message key.

### 43.3. False-Green Reporting

Dashboards report `8/8` labeled fields and zero email DLP alerts. Yet `API_RESPONSE` lacks a PEP binding, the export worker checks only `isAuthenticated`, Kafka brokers fail to isolate subscribers, and gateways log raw URLs. **100% classification coverage** tells you nothing about absent enforcement.

### 43.4. Control Matrix to Enforce

| Boundary | Purpose / actor | Expected enforcement | Test |
|---|---|---|---|
| Customer status API | `VIEW_STATUS` customer | Omit 5 excess fields; check owner | Network JSON + BOLA |
| DB read | Status service identity | 3-field projection + tenant filter | Actual query/grants |
| Support contact | Assigned support case | Server-masked profile | Zero raw bytes on network |
| Courier task | Active task / courier | Scoped raw contact if approved | Authorized case + expiry |
| Payment job | Approved reconciliation | Minimal payment reference | Job grants |
| Bulk export | Separate export actor/approval | Block raw export via `VIEW_STATUS` | Export negative test |
| Kafka delivery event | Status consumers | Minimal body, key, headers | Consumer schema test |
| App/gateway/APM | Diagnostics | Metadata only | Synthetic canary across sinks |
| RAG support bot | Authorized support retrieval | Source ACL + tool projection | Cross-tenant retrieval test |
| Redis/CDN | Status client | Purge/restrict stale raw entries | Access and copy ledger |
| Backup vault | DR/records | Hold-aware restricted restore | Isolated restore test |

### 43.5. Remediation Sequence

1. Data owner confirms necessary status fields: `orderRef`, `deliveryStatus`, `estimatedDeliveryAt`.
2. Security confirms phone, payment refs, and notes are excess for status, and `Unknown` `supportNote` cannot leave externally.
3. Backend ships a scoped status DTO, SQL projection, and verified record-level authorization.
4. Export workers enforce independent `EXPORT_RAW` policies; support raw reveals use a dedicated action.
5. Kafka `v2` status events drop raw contacts from body, key, and headers; legacy `v1` history/DLQs follow retention rules.
6. App, gateway, and trace SDKs stop logging raw payloads; audits log bounded decision metadata.
7. Stale `v1` Redis/cache entries invalidate or lock down per copy plan; external vendors map to owners and receipts.
8. RAG chunks, indexes, and source ACLs undergo review; AI tools lose raw broad DB queries.
9. Synthetic negative/positive tests exercise runtime boundaries and sinks, storing version-pinned evidence.
10. Independent reviews cover `Restricted`/`Unknown` risks while monitoring watches for regressions.

### 43.6. Illustrative Measurement Outcome

`v1` responses held **8** leaf fields; `v2` returns exactly **3**. Confirming all 5 excess fields vanish at `API_STATUS_RESPONSE` yields **5/8 = 62.5%** field-reduction baseline at that boundary. Yet that neither equates to a 62.5% risk drop, proves source deletion, nor covers logs, Kafka, exports, or backups.

If the portfolio spans **12 expected high-risk control obligations** (API response, DB query, export, Kafka envelope, logs, copies, AI, restore, etc.) and only 8 hold valid runtime proof, **verified control coverage = 8/12 ≈ 66.67%**, leaving 4 pending/unknown—never claim `"all data protected"`.

### 43.7. `Unknown` and Retained Copies

- Partner already pulled `v1` CSV → `EXTERNAL_COPY_UNKNOWN`; sponsor follows up.
- Lawfully immutable backups under retention/holds → `HELD_OR_RETAINED_APPROVED` with restore limits.
- Legacy `v1` Kafka history → `PENDING_RETENTION_DISPOSITION`.
- APM sink checked metadata only without testing error paths → `PARTIAL_EVIDENCE`.
- `v2` status API verified by tests → `VERIFIED_IN_SCOPE`.

These states **coexist**—never flatten them into a binary `"COMPLETE/INCOMPLETE"`.

### 43.8. Scope-Accurate Status Statement

"On `v2` status API calls for verified customer profiles, 5 excess fields were eliminated and clients receive only the 3 required fields. Pending control obligations across exports, Kafka, logs, and historical copies remain tracked with assigned owners, risk tiers, and next actions. No claim is made of universal historical copy erasure."

## 44. Test Matrix: Labels Present, Are Controls Actually Enforced?

| Test case | Expected result |
|---|---|
| Data asset labeled `Restricted` with no PDP rule | `POLICY_BINDING_MISSING` |
| PDP returns `DENY` yet endpoint returns raw body | PEP enforcement failure |
| Catalog says `Confidential`, UI hides phone yet JSON is raw | Backend output still exposed |
| Customer A reads Order B in same tenant without assignment | Record scope denied |
| Customer A reads Tenant B's order | Cross-tenant denial |
| Verified actor submits spoofed `tenantRef` | Server ignores/rejects |
| Client submits `classification=Public` | Zero authority bypass |
| Client forces older `policyVersion` | Server enforces trusted current policy |
| Raw `PaymentCredentialRef` inside status DTO | `OMIT`/deny check fails |
| Optional error path echoes request phone | Error schema failure |
| Nested GraphQL resolver emits raw fields | Field-policy failure |
| Legacy `v1` API stays live serializing full entity | Version coverage gap |
| Support `VIEW_MASKED` holds bulk raw export rights | Action scope failure |
| `EXPORT_RAW` merely hides frontend button | Server export denial missing |
| Signed URL stays reachable past expected revocation | Link access failure |
| Public cloud object carries `Restricted` tag | IAM/ACL incident candidate |
| Object tag copies over while target IAM ignores tags | Label-only target gap |
| Kafka body minimal while key holds phone | Envelope data leak |
| Kafka header holds bearer token | Secret exposure |
| Unapproved Kafka subscriber reads events | Broker authorization fail |
| CDC old image carries raw `Restricted` fields | CDC recipient policy review |
| DLP blocks email yet allows webhook exports | Channel coverage gap |
| DLP runs monitor-only when policy requires blocking | Deployment mode mismatch |
| Scanner hits `403`, zero findings | `UNKNOWN`, never safe |
| Classifier fails on encrypted PDFs | Unscannable gap |
| Image OCR yields false negatives | Detector QA/coverage issue |
| Auto-suggested `PROPOSED` label used as verified | Provenance error |
| Child copy drops inherited labels | Propagation gap |
| Column rename `rawPhone` → `mobileContact` | Canonical identity preserved |
| Merging name + phone into `contactLine` | Still sensitive data |
| Hashed email declared anonymous | Linkability review |
| Field masked downstream while upstream still runs `SELECT *` | Separate DB-read gap |
| Every employee allowed token vault lookups | Tokenization control failure |
| SQL `SELECT *` serves status view | Projection failure |
| SQL selects right columns for wrong tenant | Record authorization failure |
| Broad grants on warehouse raw staging | Source/copy exposure |
| BI chart viewers export row-level CSVs | Export action policy fail |
| `Restricted` source copied into nonprod | Test-data approval required |
| CI report leaks raw synthetic canary | Sink protection regression |
| Production PII inside CI screenshots | Nonprod copy incident review |
| App logs clean while APM collector captures raw bodies | Log sink still exposed |
| Prometheus label holds `customerEmail` | Metric privacy/cardinality fail |
| RAG retriever omits tenant filtering | Retrieval authorization fail |
| Model tool runs `SELECT *` on support table | Tool field/purpose scope failure |
| Source document deleted while embeddings survive | Derived copy lifecycle gap |
| Dataset trains model outside approved purpose | Purpose governance finding |
| Purge job deletes held backup | Lifecycle hold control failure |
| Backup restored with stale public role | Restore access regression |
| Restore resurrects deleted record | Tombstone/correction failure |
| Vendor returns `202 Accepted` on deletion | Pending, not verified |
| CSV downloaded prior to signed-link revocation | External copy unresolved |
| `retention=30d` tag active while cleanup cron stopped | Actual retention failure |
| `Internal` flipped to `Public` without approver | Unauthorized downgrade |
| Approved exception missing expiry | Governance failure |
| Actor views masked contacts yet cannot reveal raw | Both positive and negative pass |
| Deny-all breaks valid courier tasks | Functional acceptance fails |
| Connector times out mid-scan | Partial evidence |
| Expected control obligations never materialized | Coverage/materializer defect |
| Old `v1` test evidence reused after `v2` deploy | Evidence invalidated |
| Label updated while policy cache stays stale | Cache invalidation failure |
| Two microservices run mismatched PEP versions | Cross-service drift |
| High-severity alert suppressed indefinitely | Exception governance gap |
| Review ticket `Done` while raw path stays open | Remediation unverified |
| Audit log saves raw invalid request JSON | Evidence/log exposure |
| Author self-approves check requiring independent verifier | SoD violation |
| Dynamic `Map` field lacks label | `Unknown` handling / conservative scope |
| One `Restricted` field leaks while 99 `Public` drop | Risk priority independent of field counts |
| Staging tests pass while production IAM differs | Live verification needed |
| Data copied to cloud region lacking residency policy | Recipient/residency review |
| AI provider keeps prompts beyond approved rules | External copy/contract review |

### 44.1. Tests Must Track Actor/Action/Recipient Context

Omitting phones for customers is right, whereas authorized courier tasks may legitimately require raw phones. Do not force identical field sets across every profile.

### 44.2. Prove Both Absence and Availability

Negative checks confirm forbidden fields are absent; positive checks confirm allowed fields/statuses return accurately. Endpoints returning `500` or blank payloads never count as valid minimization.

### 44.3. Check Source Health Before Issuing Verdicts

Any `403` error or truncated pagination forces `PARTIAL`—never treat unscanned fields as verified absent.

### 44.4. Never Use Real Production Values as Proof

Use synthetic canaries and fake tenants; keep real customer data, live passwords, and private support notes out of CI logs, vendor sandboxes, and test reports.

## 45. Common Anti-Patterns and Root Fixes

| Mistake | Why it fails | Remediation |
|---|---|---|
| Label in wiki = "protected" | Zero runtime enforcement | Policy-to-PEP bindings |
| `Restricted` object tag with public ACL | Effective access stays open | IAM/ACL verification and readback |
| "Internal network" = open reads | Identity ≠ resource/purpose authority | Service ABAC / least privilege |
| 100% classification = 100% security | Ignores control enforcement | Runtime obligation metrics |
| CSS blur / UI masking suffices | Raw JSON still transmitted | Server-side projections |
| Reuse ORM entity as DTO | New columns leak automatically | Purpose-specific DTOs |
| Rename columns to dodge scanners | Raw semantics stay exposed | Canonical lineage |
| `null` / empty = deleted | Keys/ingests still persist | Defined field-removal semantics |
| Encryption = minimization | Excess collection/processing persists | Necessity and projection |
| Hashed email = anonymous | Dictionary and linkability risks | Re-identification assessments |
| RLS = column policy | RLS mainly filters rows | Column grants and projections |
| `SELECT *` then filter in code | DB and in-memory exposure remain | Early projection |
| `VIEW` = `EXPORT` | Bulk egress escapes purpose | Separate actions and approvals |
| Monitor-only DLP reported as blocked | Rules do not enforce | Effective-mode tests |
| No alerts = no leaks | Detectors can fail silently | Coverage and health metrics |
| Labels auto-inherit everywhere | CSV/event/AI copies drop tags | Target relabeling and readbacks |
| Zero matches = auto downgrade | Detector false negatives | Owner review and `Unknown` |
| Immortal overrides | Permanent bypasses | Bounded scope, expiry, auditing |
| Logs dump full request bodies | Secondary sensitive copies | Producer allowlists |
| Untested error handlers | Exceptions echo PII | Negative error-schema tests |
| Clean Kafka body suffices | Keys, headers, DLQs still leak | Envelope and copy coverage |
| Vendor transfer = safe | Contracts/retention/recipients unverified | Flow approvals and copy ledgers |
| Expired URL = erased file | Prior downloads linger | Recipient disposition tracking |
| Encrypted backup = safe restore | Stale KMS/roles/policies | Restore gates |
| Retention tag = deleted | Jobs fail or copies linger | Actual disposition readbacks |
| Hide `Unknown` from metrics | Inflated KPIs | Count `Unknown` in denominators |
| Green static checks = safe deploy | Production differs from CI | Live runtime PEP verification |
| Honor caller-supplied `"approved"` | Metadata spoofing | Trusted server authorities |
| One negative test covers all routes | Misses roles/endpoints | Actor/action/version matrix |
| Ticket `Done` = remediated | Zero data-plane proof | Independent verified closure |
| AI prompt as security barrier | Model already saw raw bytes | Tool/retrieval PEPs |
| Synthetic tests ignore external egress | Logs/vendors still leak | Scoped sink canaries |

### 45.1. Do Not Settle for Green Dashboards

Systems covered in labels yet lacking controls have architectural flaws—more badges fix nothing. Establish owners, policies, deployed PEPs, verification evidence, and copy remediation.

### 45.2. Never Turn Controls into Blind Total Bans

When couriers need raw contacts inside active delivery tasks, grant strictly scoped access to the right actor, time, and purpose; universal bans break availability and safety.

### 45.3. Closing One Leak Does Not Wipe Historical Copies

Stopping raw logging today leaves yesterday's log archives intact. Run dedicated inventory, retention, and deletion copy workflows with honest state tracking.

## 46. Case Drills and Solutions

### A. `Restricted` Bucket Has a Public URL

**Question:** Why did the label fail? **Hint:** Object tags do not rewrite IAM/ACLs; check effective anonymous access, contain immediately, and audit object versions and copies.

### B. Phone Hidden in UI

**Question:** Network inspector still reveals phones—root cause? **Hint:** Frontend-only masking; implement server projections/masked DTOs plus role and purpose checks.

### C. Same Tenant User Lacks Order Ownership

**Question:** Does checking tenant suffice? **Hint:** No; verify record-level ownership/assignments and action authorization.

### D. Zero DLP Alerts All Week

**Question:** Proof of zero leaks? **Hint:** No; verify source health, modes, channels, pagination, false negatives, and canary tests.

### E. Support `VIEW_MASKED` Exports Raw CSV

**Question:** What went wrong? **Hint:** `EXPORT_RAW` was conflated with `READ_MASKED`; export workers must run independent PEPs.

### F. Kafka Schema Tagged `Restricted`

**Question:** Will open broker ACLs block raw reads? **Hint:** No; enforce topic consumer/action ACLs, producer projections, and key/header/DLQ controls.

### G. ETL Copies `Restricted` Source to Lake

**Question:** Source stays `Restricted` while lake objects read `Internal`—next steps? **Hint:** Flag label conflict / broken inheritance, quarantine, trigger owner review, and inspect target ACLs.

### H. `PROPOSED` Field Used as `Public`

**Question:** What failed? **Hint:** Missing trusted approval/provenance, `Unknown` fail-safe, and policy versioning.

### I. API Projects 3 Fields While Warehouse Holds `SELECT *`

**Question:** Does verifying the API secure the warehouse? **Hint:** No; enforce separate DB/warehouse boundaries and roles.

### J. New Logging SDK Dumps `Authorization` Header

**Question:** Does labeling the token `Restricted` fix it? **Hint:** No; enforce producer/sink allowlists, secret canaries, and incident key rotation if leaked.

### K. Backup Under Legal Hold

**Question:** Delete anyway to hit `"retention targets"`? **Hint:** No; preserve under scoped holds, restrict access, gate restores, and dispose only after release.

### L. RAG Retriever Pulls Raw `supportNote`

**Question:** Does a `"don't reveal"` prompt protect it? **Hint:** No; enforce retrieval ACLs, tool field minimization, and vendor purpose/retention limits.

### M. Source Labeled `v3`, API Running `v4`

**Question:** Does last year's evidence hold? **Hint:** Re-evaluate schemas, purposes, and mappings; invalidate stale evidence and test `v4` live.

### N. Dropped 20 `Public` Fields, 1 `Restricted` Still Leaks

**Question:** Did risk drop 95%? **Hint:** No; excess sensitive exposure operates completely independently of field-reduction counts.

### O. `POST` Sets Metadata Status `VERIFIED`

**Question:** What must change? **Hint:** Fix the trust boundary—pull labels and proofs from authoritative stores and audit reviewers.

### P. Courier Role Needs Phones on Active Tasks

**Question:** Is banning phones everywhere right? **Hint:** No; authorize by scope, purpose, action, and time, testing both positive tasks and negative status/export leaks.

## 47. Maturity Roadmap for Fixing the Anti-Pattern

### 47.1. Stage 0: Reporting-Only Labels

Organizations have `Public`/`Internal`/`Confidential`/`Restricted` tables with zero PEP inventories, field maps, or tests. Pick one **high-risk flow** with an owner and purpose, define obligations, and measure actual exposure before decorating dashboards.

### 47.2. Stage 1: Control Obligation Matrix

Map `label + actor/action/purpose/recipient → PEP` across exact boundaries. Materialize expected obligations from trusted inventories rather than merely counting existing rules.

### 47.3. Stage 2: Hard Enforcement and Least Privilege

Ship scoped server DTOs/queries, record/field authZ, export gating, broker ACLs, log allowlists, cloud IAM, channel-specific DLP, and retention/holds. Separate safe fallbacks from fail-open defaults and govern exceptions.

### 47.4. Stage 3: Runtime Verification

Test success, error, optional, legacy, and GraphQL paths across authorized and unauthorized personas, sink canaries, target ACL readbacks, source health, and vendor/copy outcomes. Report `Verified`/`Pending`/`Partial`/`Unknown` rather than ticking config boxes.

### 47.5. Stage 4: Continuous Governance

Enforce change triggers across schemas, labels, recipients, policies, SDKs, and AI vendors; track sensor health, risk-weighted backlogs, independent high-risk reviews, historical copy cleanup, drift alerts, and scheduled audits.

### 47.6. Avoid Review Fatigue

Do not force stable `Public` assets through identical review cadence and heavy checks as live `Restricted` exports. Apply risk-tiered profiles while keeping `Unknown` visible and refusing arbitrary downgrades.

## 48. Design Checklist: From Labels to Enforcement

### 48.1. Data, Labels, and Context

- [ ] Data source and copy inventories include owners and accurate scopes.
- [ ] Dataset, field, document, record, and event labels record provenance and version.
- [ ] Sources never default to `Internal` or `Unknown` → `Public`.
- [ ] Inherited, proposed, stale, and conflicted labels track clear states.
- [ ] Source-to-target lineage preserves semantic field identity across renames and transforms.
- [ ] Purposes, actions, recipients, actors, tenants, and record scopes carry owner sign-off.
- [ ] Retention, holds, corrections/deletions, and record families have dedicated mappings.
- [ ] External SaaS, cloud, AI, and test copies sit inside the inventory.

### 48.2. PDP/PEP Enforcement

- [ ] Policy decisions use trusted actor and resource attributes.
- [ ] Clients cannot self-assert classifications, tenants, or roles as authority.
- [ ] Decisions enforce action granularity: `VIEW_MASKED`, `REVEAL_RAW`, `EXPORT`, `DELETE`.
- [ ] Responses enforce DTO allowlists and record-level authorization.
- [ ] Queries project strictly needed fields inside verified tenant scopes.
- [ ] Error, optional, and legacy paths echo zero raw PII.
- [ ] Broker event keys, headers, bodies, and consumer ACLs are enforced.
- [ ] Logs, APM, gateways, and metrics avoid capturing out-of-purpose raw fields.
- [ ] Cloud object IAM, ACLs, and sharing links undergo effective-access verification.
- [ ] AI retrieval and tool gateways filter by source ACLs prior to models.
- [ ] Backup, restore, retention, and deletion jobs enforce labels, context, and hold gates.
- [ ] PDP/connector outages follow policy-defined safe fallbacks—never `ALLOW_RAW`.
- [ ] Zero bypasses survive via overly broad service accounts or admin exports.

### 48.3. Evidence and Accountability

- [ ] Every expected control has an assigned PEP mapping, deployment, and evidence owner.
- [ ] Live positive and negative runtime tests pass per actor, action, and profile.
- [ ] Config files alone are never reported as effective runtime protection.
- [ ] Source health, scan capabilities, and verification timestamps stay recorded.
- [ ] `Partial`/`Unknown` gaps hold owners, policy-aligned deadlines, and next steps.
- [ ] High-risk downgrades and exceptions carry approvals, expiries, and audit trails.
- [ ] Test artifacts omit live customer records and real active secrets.
- [ ] Findings and fixes declare clear acceptance criteria and independent readbacks.
- [ ] Access, reads, and exports of audit evidence follow access control and retention rules.
- [ ] Dashboards separate label coverage, control coverage, and active incidents.

## 49. Operations Checklist, Self-Check Questions, and Conclusion

### 49.1. Pre-Rollout

- [ ] Verified label registry, purposes, and affected fields match current versions.
- [ ] Verified static policy bindings and actor/action/tenant-specific PEPs.
- [ ] Confirmed mandatory legitimate business flows remain operational.
- [ ] Executed negative raw-field, BOLA, export, and signed-link tests.
- [ ] Ran synthetic log/APM/Kafka/AI/CI sink canary tests where applicable.
- [ ] Verified effective target ACLs in cloud/SaaS—not merely tags.
- [ ] Confirmed error handling, fail-safe modes, and monitoring health.
- [ ] Prepared cutover, rollback, and restore plans that never reopen raw access.
- [ ] Secured backup, retention, hold, and historical copy inventories.

### 49.2. In Operations

- [ ] Monitor drift across schemas, labels, purposes, recipients, and roles.
- [ ] Interpret zero DLP alerts only alongside verified source health and coverage.
- [ ] Alert on newly exposed high-risk excess fields independently of blended percentages.
- [ ] Trigger re-reviews whenever SDKs/APMs, schemas, or SaaS/AI vendors change.
- [ ] Keep confirmed bypasses, config gaps, partial evidence, and `Unknown` separated.
- [ ] Track raw data lingering in logs, exports, copies, warehouses, AI, and history.
- [ ] Confirm rollbacks and backup restores never revive legacy labels or stale ACLs.
- [ ] Route live exposures straight to incident response rather than waiting for periodic reviews.
- [ ] Report policy versions, exact scopes, boundaries, and evidence limits accurately.
- [ ] Confirm incident findings hold accountable owners and closure proof.

### 49.3. Self-Check Questions

1. Why does a `Restricted` catalog tag fail to stop an API from returning raw data?
2. What happens when a PDP emits `DENY` without an active PEP?
3. Does an authenticated customer automatically have rights to view every order?
4. When should you `OMIT` a field instead of `MASK`ing it?
5. Why does `READ_MASKED` differ from `EXPORT_RAW`?
6. If a broker schema tags a payload `Confidential` while the Kafka key holds raw phone numbers, what control is missing?
7. Why do zero scanner alerts fail to prove zero leaks?
8. Labels inherit into RAG chunks while source ACLs drop—what breaks?
9. When an immutable backup holds data under legal hold, does deleting primary rows prove full erasure?
10. Why does low classifier confidence never authorize auto-labeling `Public`?
11. If a status API omits raw fields while its SQL query still runs `SELECT *`, is the flow fully minimized?
12. If a PEP deployed without negative tests or source-health checks, what is its verification status?
13. Why might audit metadata remain necessary despite data minimization goals?
14. When does prior `"Verified"` proof expire after schema or policy updates?
15. If one `Restricted` field still leaks, does 99% label/control coverage let you call the system safe?

### 49.4. Conclusion

A data label is a **governance signal and policy input**, not a technical barrier. It creates value only when wired into **context-aware decisions and observable enforcement** across exact actors, actions, tenants, resources/fields, purposes, recipients, and lifecycles. Mature classification programs go beyond tagging to enforce **field minimization, effective authorization, masked/omitted projections, DLP/egress checks, safe logging, synthetic test data, governed AI/derived outputs, retention/holds, copy deletion, and safe restores**.

**Key takeaway:** **"Labels Without Controls" is an anti-pattern because catalogs can glow green while data is read, exported, logged, or cloned out of purpose.** Connect **trusted labels/provenance → purpose/actor/action/recipient → PDP policies → PEPs at every data boundary → positive/negative runtime verification → copy/lifecycle proof and drift monitoring**. Never treat UI badges, policy YAML, encryption at rest, zero DLP findings, merged PRs, or `Completed` tickets as enforcement proof. Surface `Unknown`/stale labels and connector outages candidly instead of flipping them to `Public` or safe. Successful remediation **seals real leak paths while preserving authorized business workflows**, honestly states lingering `Pending`/`Held`/`Unknown` copies, and pairs named owners and policy versions with verified readbacks and clear scope bounds.
