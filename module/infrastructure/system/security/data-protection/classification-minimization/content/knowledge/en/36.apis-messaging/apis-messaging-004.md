# Field projection

## 1. Opening scenario: API displays only three fields yet still sends the entire profile

A learning platform runs a Spring Boot REST API serving learners, instructors, support staff, and training partners. The `learner_profile` table holds `learner_ref`, `full_name`, `email`, `birth_date`, `guardian_phone`, `status`, and `verification_document_ref`. A controller loads the JPA entity and returns JSON:

```java
// Anti-pattern: an internal entity is not an API contract.
@GetMapping("/learners/{id}")
public LearnerProfileEntity getLearner(@PathVariable String id) {
    return learnerRepository.findByLearnerRef(id).orElseThrow();
}
```

The UI displays only `fullName` and `status`, yet the actual response can still contain `birthDate`, `guardianPhone`, or document references. Another service receives a `LearnerUpdated` event holding the entire entity, even though the consumer only needs to know the learner became ACTIVE. On failure, the message payload lands verbatim in a dead-letter queue and diagnostic logs carry longer retention than the source data.

Every team claimed "masked on the UI" and "only uses two fields" in business docs, **yet unnecessary data crossed the API/broker boundary**. This is the problem **field projection** solves.

**Field projection** is the deliberate selection of fields from a data source to produce a smaller result/contract aligned with **purpose, recipient permissions, authorized data use, and processing timeframe**. In APIs, it defines effective response/request fields; in messaging, it defines event/message payloads and metadata sent to each audience/consumer.

Field projection is not simply `SELECT col1, col2` or `@JsonIgnore`. Proper projection traverses **authorization, field classification, purpose, context, schema version, serializations, downstream copies, and actual output verification**.

This lesson belongs to the **APIs and messages** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module covers data classification and minimization across the entire lifecycle—from inventory, sensitivity labels, purpose/sharing scope definition, masking, collection limits, retention, and deletion to protecting logs, copies, and test data. Field projection is a key enforcement control linking metadata to API/messaging execution.

### Learning objectives

After this lesson, learners can:

1. Distinguish projection at source reads, business processing, API DTOs, serialization, message envelopes, and consumer read models.
2. Design output contracts by purpose, actor, tenant, audience, classification, and schema version.
3. Understand how **field allowlists** and **deny by default** differ from denylists or serializing full entities.
4. Select projection strategies suited for REST, GraphQL, gRPC/Protobuf, webhooks, Kafka/RabbitMQ, CDC, and batch exports.
5. Distinguish field omission, masking, redaction, pseudonymization, tokenization, and aggregation; understand residual risks.
6. Control nested fields, dynamic JSON paths, aliases, derived attributes, attachments, and metadata.
7. Practice Spring Boot/JPA/Jackson, policy-aware DTOs, schema contracts, and minimal domain events.
8. Manage message schema evolution, replays, legacy consumers, DLQs, logs, tracing, and retries without exposing extra PII.
9. Test positive/negative paths from source → output → recipient without inferring access rights from the UI.
10. Apply case studies, threat models, metrics, incident response, exercises, and deployment checklists.

## 2. Where projection sits in the data flow

### 2.1. Distinct boundaries

```mermaid
flowchart LR
    DB[("Restricted database")]
    Q["Source query projection"]
    DOMAIN["Domain processing + authorization"]
    DTO["Contract DTO / field policy"]
    SER["Serialization + output validation"]
    API["REST / GraphQL / gRPC recipient"]
    OUTBOX[("Minimal durable outbox")]
    BROKER[("Broker / topic / queue")]
    CONSUMER["Scoped subscriber"]
    LOG[("Protected minimal telemetry")]
    DB --> Q --> DOMAIN --> DTO --> SER --> API
    DOMAIN --> OUTBOX --> BROKER --> CONSUMER
    SER --> LOG
    OUTBOX --> LOG
```

A solid design does not necessarily need every layer on every request, yet maintains independent control points:

- **Source projection:** Query only fields required for the business operation.
- **Domain projection:** Drop data unneeded for the use case after valid processing.
- **Contract projection:** Map into specific DTOs/messages with approved fields.
- **Security projection:** Check roles, resource ownership, tenant, purpose, and field classification.
- **Serialization projection:** Verify actual data written onto HTTP/brokers.
- **Consumer projection:** Each consumer stores/reads needed fields, avoiding raw event storage unless necessary.

### 2.2. Different from hiding fields on the frontend

If a React/Vue UI does not render `email` while the API response carries `email` in the Network tab, that field **has reached the client**. Even if JavaScript skips rendering or CSS sets `display:none`, this is not field-level protection.

### 2.3. Different from encryption

TLS protects data in transit; encryption at rest protects bytes against actors lacking keys. Once an authorized client receives and decrypts a full profile, those fields are exposed to that client. **Projection reduces data disclosure**, while encryption protects transmission/storage under a threat model; the two complement each other.

### 2.4. Different from database Row-Level Security

RLS filters rows. Field projection filters fields. An instructor may view `score` for their assigned class, not `email` or `verification_document_ref` for every learner in that class. Row authorization and field authorization must work together.

### 2.5. Different from masking

Masking transforms a value, such as `a***@example.test`. Projection **omits** the field entirely if purpose does not need it. When email is unneeded, dropping email completely beats sending a masked version. Masked values can still preserve linkability, domains, or identifying hints.

### 2.6. Different from "events contain everything so consumers can pick"

A topic holding full learner profiles spawns PII copies across brokers, DLQs, schema registries, logs, replay stores, all subscribers, and backups. A consumer dropping fields after deserialization **does not undo receipt**. Minimizing at the publisher/output boundary is essential.

## 3. Threat model and field-based leakage patterns

### 3.1. Recipients and auxiliary data sources

| Recipient/actor | Capability | Risk |
| --- | --- | --- |
| Legitimate learner | Own profile API | New field accidentally leaks other records |
| Instructor | Read grades for assigned class | Exposure of contact/identity for other purposes |
| Support agent | Handle assigned tickets | Using profile API to browse all profiles |
| External partner | Receive aggregate completion reports | Per-person identifiers, group inference |
| Analytics consumer | Read event topics | Unnecessary contact/assessment data |
| Vendor webhook | Receive status notifications | Payload carries phone/email or signed URLs |
| Compromised subscriber | Holds broker read credentials | Reads numerous events holding full profiles |
| Caller customizing fields | REST/GraphQL selections | BOLA, field escalation, enumeration |

### 3.2. Frequent failures

- **Excessive data exposure:** API returns more fields than contracted.
- **Broken object/property-level authorization:** Callers select out-of-scope fields/records.
- **Mass assignment:** API accepts unauthorized editable fields.
- **Schema drift:** New fields added and automatically emitted by serializers.
- **Cross-tenant mix-up:** Field projection is right, yet another tenant's rows leak.
- **Envelope leak:** Payload is minimal, yet keys/headers/paths/traces hold email.
- **Consumer amplification:** A data-rich event is copied across multiple stores.
- **Replay exposure:** Old events with PII persist long-term and new consumers read them.
- **Error-path leak:** Stacktraces, DLQs, or debugging dumps record full messages.
- **Re-identification:** Tokens/hashed IDs or small groups remain linkable.

### 3.3. Questions before selecting fields

1. **Who** is the actor/requester and the data subject?
2. **What** action: read, mutate, notify, export, sync, aggregate, or troubleshoot?
3. **Which resource**, tenant, and classification apply?
4. **Which purpose** is approved, and is every field necessary?
5. **Who receives** it: public, named partner, internal worker, or vendor?
6. **Which schema/contract version** is authorized?
7. **What might derived data and logs** still reveal?
8. **How long retained**, and across which copies must deletion/revocation apply?

### 3.4. A clean API response does not guarantee a clean request

`GET /learners/{id}?email=user@example.test` pushes email into access logs/proxy metrics; a bearer-like lookup ID in a URL can also leak. Queries, paths, headers, bodies, responses, and telemetry must all be treated as distinct surfaces.

### 3.5. No PII does not equal public

Fields like `risk_score`, `policy_override_reason`, or `partner_contract_rate` can be sensitive even without names/emails. Field projection must be driven by **classification and purpose**, not merely PII regexes.

## 4. Projection contracts by purpose and classification

### 4.1. Designing a role–purpose–field matrix

| Consumer | Purpose | Needed fields | Do not return |
| --- | --- | --- | --- |
| Learner portal | Self-service profile | Preferred name, status, notification preference | Auth secrets, internal flags, other learner data |
| Instructor | Course grading | Learner display ref, score, feedback for assigned class | Guardian phone, identity docs |
| Support | Assigned case assistance | Masked contact, case status, safe notes | Unrelated full academic history |
| Notification service | Dispatch approved message | Opaque `recipientRef` or contact when needed at send boundary | Grades, identity documents |
| Partner analytics | Cohort outcomes | Course group, quarter, approved counts | Learner IDs, raw scores, email |
| Certificate renderer | Issue approved certificate | Name/title/date per policy | Support notes, account security settings |
| Security case reviewer | Investigate authorized case | Restricted evidence refs, reason codes | Full profiles outside case |

A single role can have multiple purposes; never conclude "support_staff can view email" ⇒ every request from `support_staff` returns email.

### 4.2. Versioned field contract

```yaml
api_projection_contract:
  contract_ref: learner-summary-v2
  endpoint: GET /v2/learners/{learnerRef}/summary
  audience_ref: authenticated-learner-self
  purpose_ref: SELF_PROFILE_VIEW
  source_asset_ref: learner-profile-restricted
  allowed_response_fields:
    - displayName
    - accountStatus
    - notificationPreferences.emailEnabled
  forbidden_response_fields:
    - rawEmail
    - guardianPhone
    - passwordHash
    - verificationDocumentRef
    - internalRiskScore
  resource_scope: verified-subject-only
  classification_policy_ref: learner-column-policy-v4
  schema_version_ref: api-schema-v2
  unknown_fields: DENY
  review_state: APPROVED_FOR_SCOPE
```

YAML is an illustrative contract and does not automatically take effect in Spring or API gateways. Enforcement must draw actor/resource data from trusted sources and verify actual responses.

### 4.3. Two layers of allowlists

**Static contract:** which endpoints/event types may carry which fields in v2.

**Dynamic authorization:** whether the specific caller is permitted to view those fields on the exact resource, tenant, purpose, and time. For instance, `score` belongs in the instructor-grade DTO, yet the system must still verify the instructor is assigned to that class.

### 4.4. Classification alone is not permission

A `CONFIDENTIAL` field may be viewable by an authorized learner, yet barred from partners. A `PUBLIC_APPROVED` field in document version A does not automatically make unreviewed version B public. Policies require classification, audience, and actual version.

### 4.5. Unknown field behavior

When a source gains an unreviewed field `emergencyContactPhone`:

- Never auto-add the field to external DTOs/events.
- Quarantine candidates or flag schema drift.
- Request data owner/classification decisions when needed.
- Record safe audits of field paths and policies/versions.
- Never assume unknown means `PUBLIC`.

### 4.6. Binding to actual artifacts

Approvals must tie to contract/schema versions and, for export files, can bind to actual artifact content/schema digests. Changing a JSON serializer or event mapper to expose new fields requires re-verification; never reuse a single boolean `isApproved` across all outputs.

## 5. Field projection across API stages

### 5.1. Request projection: accept minimal fields

In POST/PATCH, clients should submit only operation-valid fields. Mass assignment occurs if deserializing full entities including `role`, `verified`, `tenantRef`, or `riskOverride`:

```json
{
  "displayName": "Example Learner",
  "role": "ADMIN",
  "verificationStatus": "APPROVED",
  "tenantRef": "ANOTHER-TENANT"
}
```

Servers must use request DTOs/mappings and authorization, rejecting/ignoring unapproved fields per contract rather than applying inputs directly via reflection/entity merges. For security-sensitive fields, **rejecting unknown/sensitive inputs** typically surfaces misuse better than silently ignoring them, depending on API compatibility policy.

### 5.2. Domain processing

A service might join `learner_ref` to verify permissions or deduplicate before aggregating. That does not mean the field should travel to the HTTP response. Bound its lifetime in memory/caches, avoid raw logging, and process per purpose.

### 5.3. Response projection

A `/summary` endpoint should return a DTO containing only `displayName`/`accountStatus` instead of the entity. Even a DTO omitting email must be checked for derived fields/ID linkability, missing resource authorization, and serializer behavior.

### 5.4. Projection does not replace row authorization

`GET /learners/B/summary` returning three fields of B is still a leak if User A lacks permission. Always verify the actor–resource relationship before emitting data.

### 5.5. Content negotiation

A REST endpoint may return JSON, XML, CSV, or alternate media types. Checking only the JSON field set while a CSV serializer calls entity `toString()` still leaks data. Audit every supported representation, not just the happy path.

### 5.6. Error responses are output contracts

`404`/`403`/`409` should not echo full entities/SQL errors/raw field values. Use normalized error codes, opaque `requestRef`, and messages concealing resource existence when policy requires. Avoid logging exceptions holding headers/tokens.

### 5.7. Dynamic fields APIs

`GET /learners/1?fields=status,email` can save bandwidth, yet must allow only fields in a server-side allowlist and authorized for the caller. Never convert query params straight into SQL select lists or GraphQL resolver permissions.

### 5.8. BFFs, gateways, and caches

A backend-for-frontend can tailor projections for mobile/web, yet if upstream/gateway caches are keyed without tenant/auth scope, one client can receive another's response. Protect cache keys, response headers, private data CDN policies, and end-to-end tests.

## 6. Field-level authorization and distrusting client inputs

### 6.1. Identity, tenant, and resource must be verified

A request passing `learnerRef=L-017`, `tenantRef=T-A`, and `fields=[score]` does not prove the actor is authorized. The server needs:

- Authenticated principal/workload identity from a trusted Spring Security context.
- Tenant mapping verified against the authenticated principal.
- Verified resource ownership, assignment, or relationship.
- Purpose determined by business/authorization logic, not merely a client-asserted string.
- Approved field set per current schema/classification.
- Reason/outcome metadata in audit logs without raw payloads.

### 6.2. Mass assignment on updates

```java
// Illustrative anti-pattern:
BeanUtils.copyProperties(clientJsonMappedEntity, persistedEntity);
repository.save(persistedEntity);
```

If the entity has `role`, `tenantRef`, `isVerified`, or `deletionHold`, callers can alter sensitive fields. Use request-specific DTOs and allowlisted mapping, checking both field permissions and transition rules.

### 6.3. Property-level authorization differs from object-level

After verifying the actor may view `Learner L-017`, still verify permission to read `gradeResult`, `guardianPhone`, or `riskFlag`. Object access does not grant every property.

### 6.4. Delegated access

A support agent accessing on behalf of a learner for case C-123 might see only masked email and status. Audits record verified actor, on-behalf-of, `caseRef`, approved purpose, fields/categories, and outcome; never just `actor=learner`.

### 6.5. Tenant boundaries in joins

```sql
-- Illustrative tables and columns.
SELECT c.course_group, r.score
FROM learning.assessment_result AS r
JOIN learning.course_enrollment AS c
  ON c.tenant_ref = r.tenant_ref
 AND c.learner_ref = r.learner_ref
 AND c.course_ref = r.course_ref
WHERE r.tenant_ref = :verified_tenant_ref
  AND c.assigned_instructor_ref = :verified_actor_ref;
```

This is not a complete policy if an instructor holds multiple roles or complex assignment history. Verify constraints, effective assignments, authorization services, multi-tenant tests, and DB permissions. **Right field projection with a wrong row join still leaks data.**

### 6.6. Server-driven projection

Rather than callers choosing raw DB field names, apps select a published projection ID, such as `LEARNER_SELF_SUMMARY_V2` or `PARTNER_COHORT_AGGREGATE_V1`. Callers may request a view while the server evaluates permissions and content contracts; dynamic choices stay within explicit bounds.

### 6.7. Unknown fields and compatibility

When POST/PATCH hits an out-of-contract field, return a validation error with a non-sensitive field/path code. Never echo entire JSON bodies into errors. For compatibility, separate versioned optional fields from unapproved fields; **never auto-bind new fields onto entities**.

### 6.8. Authorization caching

Field-level decisions may be cached, but keys must include identity/tenant/resource/action/purpose and policy version (plus expiry where appropriate). Reusing another user's decision or stale policy leads to improper access.

## 7. SQL/JPA projection: reducing data at the source

### 7.1. Explicit `SELECT` fields

```sql
-- Do not use SELECT * for objects needing only status.
SELECT learner_ref, account_status
FROM learning.learner_profile
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref = :authorized_learner_ref;
```

Queries need external or DB authorization so `authorized_learner_ref` comes from verification, not an unchecked path variable. Table privileges/RLS add defense-in-depth.

### 7.2. JPA projection interfaces

```java
package com.example.learning.profile;

public interface LearnerSummaryView {
    String getLearnerRef();
    String getDisplayName();
    String getAccountStatus();
}
```

```java
package com.example.learning.profile;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface LearnerProfileRepository
        extends JpaRepository<LearnerProfileEntity, Long> {

    @Query("""
        select p.learnerRef as learnerRef,
               p.displayName as displayName,
               p.accountStatus as accountStatus
          from LearnerProfileEntity p
         where p.tenantRef = :tenantRef
           and p.learnerRef = :learnerRef
        """)
    Optional<LearnerSummaryView> findSummary(
            @Param("tenantRef") String verifiedTenantRef,
            @Param("learnerRef") String authorizedLearnerRef);
}
```

Tables, entities, and types are hypothetical. Check actual generated SQL across Spring Data versions, joins, and fetch behavior; never assume interface projections always reduce physical reads in every configuration.

### 7.3. JPQL constructor projections

```java
@Query("""
    select new com.example.learning.profile.LearnerStatusDto(
        p.displayName, p.accountStatus)
      from LearnerProfileEntity p
     where p.tenantRef = :verifiedTenant
       and p.learnerRef = :authorizedLearner
    """)
LearnerStatusDto getStatusDto(
        String verifiedTenant, String authorizedLearner);
```

The DTO constructor must exist with a matching signature; `verifiedTenant` and `authorizedLearner` originate from server-trusted flows. JPQL constructor expressions can avoid hydrating full entities in simple cases, yet joins/caches/connection permissions still require review.

### 7.4. Source projection differs from output projection

A report counting distinct learners may need `learnerRef` in SQL grouping/deduplication, while outputs hold only `courseGroup`, `quarter`, and counts. Reading a key inside controlled compute can be valid without permitting sending that key to partners.

### 7.5. Do not confuse the `SELECT` list with authorization

`SELECT display_name` is unsafe if the query returns someone else's name. Actor→resource checks, DB RLS where fitting, and scoped credentials remain necessary. **No single SQL projection solves tenant/row/field authorization alone.**

### 7.6. Hidden columns in filters and joins

`WHERE email=:email` still uses email even when absent from output. If query logs/proxies/slow traces capture bind values, email gets copied. Minimize input fields/processing, protect parameter logging, and limit direct query access.

### 7.7. N+1/eager-loading

ORMs may load extra PII-bearing relationships due to eager/lazy mappings, serializers, or interceptors. Inspect generated queries and SQL/profiler logs using synthetic data; avoid assuming a small DTO means every layer touches few fields.

### 7.8. Database-level privileges

In PostgreSQL, column-level `GRANT SELECT` and row-level RLS can combine with views and application policies. Inspect table grants, role inheritance, owner/`BYPASSRLS`, functions, and read replicas; never treat `COMMENT ON COLUMN 'PII'` as automatic DB security.

## 8. Java/Spring Boot: DTOs for requests and responses

### 8.1. Never return JPA entities directly

Entities can hold new fields, lazy properties, audit columns, and relations. Returning entities from controllers risks serialization exposure or cyclic references. Build versioned **use-case records/DTOs**:

```java
package com.example.learning.profile;

public record LearnerSelfSummaryResponse(
        String displayName,
        String accountStatus,
        boolean emailNotificationsEnabled
) {}
```

There is no `email`, `guardianPhone`, or `passwordHash`. DTOs clarify the contract, yet subject authorization is still required before building responses.

### 8.2. Dedicated request DTOs

```java
package com.example.learning.profile;

import jakarta.validation.constraints.Size;

public record UpdateLearnerPreferenceRequest(
        @Size(max = 80) String displayName,
        Boolean emailNotificationsEnabled
) {}
```

Exclude `role`, `tenantId`, and `identityVerificationStatus` from request objects. Validation constraints check shapes, not whether the actor may edit those fields; controllers/services still need authz.

### 8.3. Service controller skeleton

```java
package com.example.learning.profile;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v2/learners")
public class LearnerSelfController {
    private final LearnerSelfService service;

    public LearnerSelfController(LearnerSelfService service) {
        this.service = service;
    }

    @GetMapping("/{learnerRef}/summary")
    public LearnerSelfSummaryResponse summary(
            @PathVariable String learnerRef) {
        return service.getAuthorizedSummary(learnerRef);
    }
}
```

`LearnerSelfService` is an app-specific service that must obtain the actor from Spring Security's verified principal, verify ownership/tenant, and return minimal fields. Never treat route paths as authority.

### 8.4. Allowlisted mappers

```java
public LearnerSelfSummaryResponse toResponse(
        AuthorizedLearnerSummary source) {
    return new LearnerSelfSummaryResponse(
            source.displayName(),
            source.accountStatus(),
            source.emailNotificationsEnabled()
    );
}
```

Constructing DTOs via explicit constructors makes fields obvious to reviewers. Avoid `BeanUtils.copyProperties(entity, responseBean)` or auto-all mappers when releasing sensitive data; if using MapStruct or similar, enforce explicit mapping with compile-time tests.

### 8.5. Jackson annotations do not replace permissions

`@JsonIgnore` may omit a field in one representation/config, but cannot prevent DB reads, logging, CSV exports, or other broker serializers. `@JsonView` builds JSON views by config, yet misconfiguration or missing annotations easily breaks it. For high-risk APIs, **separate response DTOs and actual JSON tests** are clearer than one entity with many views.

### 8.6. Serialization rules

Decide explicitly:

- Are null fields omitted or preserved?
- Do new optional fields auto-appear in JSON?
- Can nested DTO serialization emit sensitive children?
- Do enums/`toString()` expose raw tokens?
- Are unknown request properties rejected or ignored?
- Do error wrappers echo objects?

Document rules per contract and test wire bytes. A DTO class field list is insufficient if custom serializers, filters, or dynamic maps exist.

### 8.7. Sensitive data in `toString`/logging

Java records generate default `toString()` printing all components, so PII-bearing DTOs can accidentally enter logs. Never call `log.debug("{}", payload)` on sensitive DTOs; audit safe references and reason codes under protected log policies.

### 8.8. Validation of outbound fields

For sensitive exports/partner APIs, test schemas/headers/actual payloads pre-release, and post-deploy with synthetic checks. Never let `@JsonAnyGetter` or `Map<String,Object> extras` append unclassified columns.

## 9. Policy-aware projection in application services

### 9.1. Separate authorization and mappers

```text
HTTP request
  -> trusted actor context
  -> resource/tenant/role/purpose authorization
  -> load approved projection contract + version
  -> execute scoped source query
  -> map approved fields
  -> validate output contract
  -> return/emit + safe audit
```

Checking permissions after pushing raw objects onto the network or caches misses the boundary.

### 9.2. Illustrative types

```java
package com.example.learning.security;

import java.util.Set;

public record VerifiedActor(
        String actorRef,
        String tenantRef,
        Set<String> grantedCapabilities
) {}

public record ProjectionContract(
        String contractRef,
        String schemaVersion,
        String audienceRef,
        Set<String> approvedFields,
        String policyRef
) {}
```

Never let HTTP callers instantiate these objects. `VerifiedActor` must come from trusted authn/workload mapping; `ProjectionContract` from a reviewer-approved catalog.

### 9.3. Business service

```java
package com.example.learning.profile;

import java.util.Objects;

public final class AuthorizedLearnerSummaryService {
    private final VerifiedActorProvider actorProvider;
    private final LearnerAuthorizationPolicy accessPolicy;
    private final LearnerProjectionRepository repository;
    private final SafeAuditWriter audit;

    public AuthorizedLearnerSummaryService(
            VerifiedActorProvider actorProvider,
            LearnerAuthorizationPolicy accessPolicy,
            LearnerProjectionRepository repository,
            SafeAuditWriter audit) {
        this.actorProvider = Objects.requireNonNull(actorProvider);
        this.accessPolicy = Objects.requireNonNull(accessPolicy);
        this.repository = Objects.requireNonNull(repository);
        this.audit = Objects.requireNonNull(audit);
    }

    public LearnerSelfSummaryResponse getAuthorizedSummary(
            String requestedLearnerRef) {
        var actor = actorProvider.requireVerified();
        var decision = accessPolicy.evaluate(
                actor, requestedLearnerRef, "SELF_PROFILE_VIEW");
        if (!decision.allowed()) {
            audit.record(actor.actorRef(), "LEARNER_SUMMARY",
                    "DENY", decision.reasonCode());
            throw new ResourceAccessDeniedException();
        }

        var summary = repository.findAuthorizedSummary(
                actor.tenantRef(), decision.authorizedLearnerRef());
        audit.record(actor.actorRef(), "LEARNER_SUMMARY",
                "ALLOW", "READ_COMPLETED");
        return new LearnerSelfSummaryResponse(
                summary.displayName(), summary.accountStatus(),
                summary.emailNotificationsEnabled());
    }
}
```

Interfaces/classes like `VerifiedActorProvider`, `LearnerAuthorizationPolicy`, `LearnerProjectionRepository`, `SafeAuditWriter`, and exceptions are **app-specific pseudo-implementations**, not built into Spring Boot. Production requires handling missing records, exceptions, transaction semantics, audit durability, and resource state/version races; service roles/grants must not exceed purpose.

### 9.4. Audits are not full payloads

An audit event can record `actorRef`, `tenantRef`, `resourceRef` (scoped), `projectionContractRef`, decision/outcome/time, and `requestRef`, without raw emails/scores. Protected evidence if needed requires separate permissions/retention.

### 9.5. TOCTOU and stale authorization

If a projection decision is computed for resource version v3 while the query returns v4 with new fields or revoked permissions, the result is wrong. In high-risk flows, use trusted version binding, transactional/optimistic checks, cache expiries, and pre-publish policy revalidation.

### 9.6. Caution with dynamic return types

A `Map<String,Object>` API gives flexibility yet makes field allowlists easy to break as features grow. If dynamic fields are needed, map strictly from registry field IDs → approved functions/serializers, never from arbitrary property names/request strings.

## 10. GraphQL: query projection alone is not security

### 10.1. Callers choose fields

GraphQL allows queries like:

```graphql
query {
  learner(ref: "SYNTH-L-017") {
    displayName
    accountStatus
    guardianPhone
    verificationDocumentRef
  }
}
```

If the schema exposes sensitive fields and resolvers skip field/object authorization, attackers can fetch them even if the UI never queries them. Enforce per-resolver/field and per-resource permissions, not merely generic login.

### 10.2. Public vs private schemas

GraphQL schemas can separate:

- Public catalog omitting profile/grade fields.
- Learner-self types for verified learners.
- Instructor assessment types with row/field authorization.
- Support case types with masked contacts and case scope.

Never auto-expose full JPA entities and all relations via `@SchemaMapping` without review.

### 10.3. Query complexity and depth

Flexible projections risk nested traversals, aliases/fragments, batching, memory/complexity abuse, and enumeration. Enforce depth/complexity/field budgets, rate/abuse controls, and per-resource authorization. Complexity limits curb DoS, **not field authz**.

### 10.4. Fragments/aliases can expose fields

```graphql
query {
  learner(ref: "SYNTH-L-017") {
    safeName: displayName
    privateContact: guardianPhone
  }
}
```

The alias `privateContact` does not turn the field into another type; policies must inspect field identity/schema coordinates, not caller-chosen alias names.

### 10.5. DataLoader/cache

A resolver loading raw entities to serve varying fields can stash full PII inside per-request/shared caches; keys lacking tenant/permission scopes cause cross-tenant reuse. Enforce typed projections and scoped caches instead of trusting UI selection sets.

### 10.6. Introspection is not security

Disabling schema introspection reduces discovery in some contexts, yet does not block field access if resolvers remain callable. Real security lies in authorization and operation contract enforcement.

### 10.7. Mutation fields

GraphQL input objects also suffer mass assignment: clients sending `role:"ADMIN"` or `tenantRef`. Separate input types and enforce per-action/field permissions; never bind mutation inputs onto unchecked entities.

### 10.8. Testing

Test direct field queries, aliases/fragments, nested relations, other-tenant references, batch queries, error messages, introspection behavior, and unauthorized fields. Pass only when **resolvers keep sensitive raw values out of unauthorized responses/contexts/logs**, not just UI omission.

## 11. gRPC/Protobuf: message schemas are not universal allowlists for all actors

### 11.1. Response schema

```proto
syntax = "proto3";
package learning.profile.v2;

message LearnerSummaryRequest {
  string learner_ref = 1;
}

message LearnerSummaryResponse {
  string display_name = 1;
  string account_status = 2;
  bool email_notifications_enabled = 3;
}

service LearnerProfileService {
  rpc GetSelfSummary(LearnerSummaryRequest)
      returns (LearnerSummaryResponse);
}
```

This illustrates a minimal contract, not authn/authz implementation. `learner_ref` in requests still needs verified ownership/tenant validation on the server.

### 11.2. Protobuf unknown fields

Protobuf implementations support unknown fields in many runtimes; parse/forward/serialize behavior varies by runtime, version, and transformations. **Never assume ignored unknown fields are stripped when forwarding messages**. Test exact runtime behavior, schema compatibility, and egress.

### 11.3. `FieldMask`

Google API-style `FieldMask` can request field selections/partial updates; a client-supplied mask is merely **intent**, not permission. Servers must allowlist permitted paths, enforce field-level authz, reject sensitive paths, validate nested paths, and block mass assignment.

### 11.4. Message evolution

Adding `guardian_phone = 4` to a shared response message can alter visibility for legacy clients depending on runtimes/clients/proxies; prefer dedicated response DTOs/protos per purpose. Keep field numbers stable and reserve removed numbers/names per Protobuf guidelines during evolution.

### 11.5. Metadata and trailers

gRPC metadata can carry tokens, tenant labels, trace headers, and error details. Keep full PII and bearer credentials out of diagnostic trailers/traces; mTLS/interceptors protect transport without replacing payload minimization.

### 11.6. Streaming

A server-streaming RPC emits multiple messages over time. Authorization can change mid-stream; define revalidation, cancellation/backpressure, and mid-stream error handling. Never treat initial `ALLOW` as perpetual permission for future stream items.

### 11.7. Backward compatibility and security

Wire-compatible changes are not necessarily privacy-compatible. Adding an optional field may not break client parsers yet still discloses new data. Schema reviews must assess **who receives the bytes** before labeling an upgrade "non-breaking."

## 12. Contract projection in REST: response profiles, PATCH, and exports

### 12.1. Endpoints by purpose

Instead of one endpoint returning the whole profile to every actor, consider:

```text
GET   /v2/me/summary
GET   /v2/instructor/courses/{courseRef}/gradebook
GET   /v2/support/cases/{caseRef}/learner-contact
POST  /v2/reports/cohort-completions
PATCH /v2/me/preferences
```

Each endpoint has explicit purpose/field contracts and security policies, without implying splitting into one endpoint per field. Designs must balance operability, versioning, and least privilege.

### 12.2. JSON response example

```json
{
  "displayName": "Synthetic Learner",
  "accountStatus": "ACTIVE",
  "emailNotificationsEnabled": true
}
```

Never return:

```json
{
  "learnerRef": "SYNTH-017",
  "displayName": "Synthetic Learner",
  "accountStatus": "ACTIVE",
  "email": "synthetic@example.test",
  "guardianPhone": "+00-0000-0000",
  "verificationDocumentRef": "SYNTH-DOC-017",
  "passwordHash": "NOT-A-REAL-HASH",
  "role": "STUDENT",
  "internalRiskScore": 0.82
}
```

Synthetic example data only, representing no real records. Never allow "the UI only renders three fields" as justification to return full objects.

### 12.3. PATCH and absent vs null distinctions

In PATCH, an `absent` field may mean "keep unchanged" while `field:null` may mean "clear", depending on the contract. Never let a mapper reset security/purpose fields via null. Editable fields must be allowlisted and checked for transitions/authorization; distinguish JSON Patch vs Merge Patch semantics when used.

### 12.4. Partial responses do not determine scope

`fields=displayName,status` can still expose someone else's information across tenants. Enforce resource ownership/assignment before projection; then restrict allowed fields.

### 12.5. API pagination/filtering/sorting

An endpoint returning safe fields while allowing filters on `email` or sorting by `riskScore` lets callers infer attributes via response differences/timing/counts. Field authorization must cover **predicates, ordering, `groupBy`, and count metadata**, not merely emitted fields.

### 12.6. ETags, caches, and metadata

ETags can leak information through private resource mutations if misused; cache keys lacking identity/tenant/permission scope can serve another user's response. Review headers (`Cache-Control`, `Vary` where relevant), CDN/proxy configs, signed links, and stable identifiers.

### 12.7. HTTP errors

`400 Validation failed: email=...` or error JSON carrying `rejectedValue` can leak raw inputs. Use paths/categories/`reasonCode` without echoing secrets/PII. Logs containing request details are also data copies to restrict.

### 12.8. OpenAPI is documentation, not enforcement

OpenAPI schemas describe fields and security schemes, yet backends can still serialize extra properties if implemented improperly. CI should compare actual response JSON against contracts, detect additional properties, and review schema drift.

## 13. Message/event projection: "event occurred" differs from "full row changed"

### 13.1. Domain events vs data snapshots

A `LearnerStatusChanged` domain event typically needs to transmit:

```json
{
  "eventType": "LearnerStatusChanged",
  "eventId": "EVT-SYNTH-017",
  "learnerRef": "L-OPAQUE-SYNTH-017",
  "newStatus": "ACTIVE",
  "occurredAt": "2026-11-30T08:45:00Z"
}
```

Do not attach:

```json
{
  "eventType": "LearnerStatusChanged",
  "learner": {
    "learnerRef": "L-OPAQUE-SYNTH-017",
    "email": "synthetic@example.test",
    "guardianPhone": "+00-0000-0000",
    "birthDate": "1997-05-17",
    "assessmentHistory": [91, 87],
    "supportNotes": "synthetic restricted example"
  }
}
```

If subscribers only need to trigger status updates, the whole snapshot is overcollection. Events carrying `learnerRef` remain linkable and require classification, access/retention; never label them "anonymous" simply because the reference is opaque.

### 13.2. Notification events vs delivery addresses

An event triggering email can carry `recipientRef` and `templateRef`; the notification service is authorized to query the contact service within exact purpose to obtain email right at the send boundary. This minimizes how many consumers see email, though increasing dependencies and requiring proper idempotency/authorization/retention. Never turn consumers into public lookups for arbitrary IDs.

### 13.3. Message types

| Type | Needed payload | Risk |
| --- | --- | --- |
| Domain event | ID, action, minimal business change | Consumers demand full snapshots |
| Integration event | Approved external contract fields | Broad audience/long retention |
| Command | Parameters needed to execute action | Client self-authorized role/tenant |
| CDC change record | Before/after column images per connector | Raw PII/secret replication |
| Notification | Minimal recipient/template/context | Addresses/bodies copied to broker |
| Audit event | Actor/resource/action/decision/outcome refs | Raw requests/responses in logs |
| DLQ entry | Failure category + message pointer/controlled payload | Sensitive originals retained |

### 13.4. Message audience is part of the contract

A private broker topic serves multiple consumer groups. Adding a new consumer widens actual data sharing; never assume every internal subscriber may read full payloads. Design audience-specific topics/contracts or policy-filtered delivery paired with access reviews.

### 13.5. Do not let producers set `classification=PUBLIC` arbitrarily

If publishers set metadata to bypass gateways/DLP, classifications become untrustworthy. Metadata must come from trusted catalogs/policies tied to producer identity/version, with downstream enforcing trusted policies.

### 13.6. "Send only changed fields" is not always enough

A delta event holding only the changed field `email` still leaks email if the recipient does not need it. Define events by consumer purpose and business operation rather than merely swapping full snapshots for generic partial row updates.

### 13.7. Event streams have history

Today's messages may hold minimal fields while last year's topic history holds raw profiles. Granting ACLs to new consumers can expose old offsets, snapshots, and DLQs. Governance must examine **historical versions** and replay capabilities, not just current event schemas.

### 13.8. Pub/sub contracts and semantic versioning

Do not reuse the same `LearnerUpdated` name when it once meant "profile changed" and now means "status approved"; consumers can misinterpret it. Version event contracts by semantics, deprecation plans, and subscriber migrations.

## 14. Event envelopes and metadata can contain sensitive data

### 14.1. Separating envelope/payload

```json
{
  "eventId": "EVT-SYNTH-051",
  "eventType": "CourseEnrollmentCompleted",
  "schemaVersion": "2.0",
  "producerRef": "enrollment-service",
  "occurredAt": "2026-11-30T09:10:00Z",
  "tenantRef": "SYNTH-TENANT-07",
  "correlationRef": "REQ-OPAQUE-051",
  "purposeRef": "COMPLETION_REPORTING",
  "dataClassification": "CONFIDENTIAL",
  "payload": {
    "enrollmentRef": "ENROLL-SYNTH-019",
    "courseGroup": "BACKEND",
    "completionState": "FINAL"
  }
}
```

Hypothetical example. No single universal envelope standard exists; schemas need contract ownership, producer trust, versioning, and validation. `tenantRef`, `correlationRef`, and `enrollmentRef` remain linkable metadata.

### 14.2. Message keys are data fields

If a Kafka message key is an email or phone number, broker logs/compaction/monitoring/connectors can persist it independently of the payload. Use opaque routing IDs only when ordering/partitioning is needed, classify keys, set retention, and audit logs. Hashing email as a key still carries dictionary/linkage risks.

### 14.3. Headers can expose secrets

Avoid placing:

- Access/refresh tokens.
- Full emails/phones.
- Signed object URLs.
- Raw SQL parameters.
- Confidential case narratives.
- Full HTTP Authorization headers.

into Kafka headers, AMQP properties, or tracing baggage. Headers routinely get copied across middleware, DLQs, and observability agents.

### 14.4. Correlation IDs do not equal anonymous

An opaque ID can link dozens of events or map back to a person via internal catalogs; least privilege and purpose still apply. Never build high-cardinality PII metric labels from `correlationRef`.

### 14.5. Envelope and payload classification

Envelope classification should reflect both payload and metadata per policy; never assume the whole envelope is safe simply because the payload lacks direct PII. If an event body is stripped yet headers carry `guardianPhone`, disclosure still occurs.

### 14.6. Ordering/sequence metadata

Per-aggregate event sequences aid consistency, yet keys/subject refs risk re-identification. Bound query scopes and retention; keep raw identities out of route/topic names.

### 14.7. Sensitive event types

A name like `LearnerMedicalSupportRequested` can by itself reveal category membership even when the payload holds only `eventId`. Review topic access/naming/metadata classification and who reads event headers.

### 14.8. Multi-hop forwarding

Messages moving from source → broker A → integration middleware → broker B can retain unknown fields, headers, or raw payloads. Consumer projection at the final step does not mean intermediaries never saw raw data. Test all hops, serializer behaviors, and egress boundaries.

## 15. Publisher-side projection and transactional outbox

### 15.1. Publishers bear primary responsibility

Do not delegate all data minimization to consumers. Producers know the domain operation and intended integration contract and must construct a **minimal message object** before serializing/writing to the outbox.

### 15.2. Dedicated event records

```java
package com.example.learning.events;

import java.time.Instant;
import java.util.UUID;

public record LearnerStatusChangedV2(
        UUID eventId,
        Instant occurredAt,
        String learnerRef,
        String tenantRef,
        String newStatus,
        String policyRef
) {}
```

Never embed JPA entities in records or serialize `Map<String,Object> entityAsJson`; explicit constructors/mappers and schema tests are easier to review. Values like `learnerRef` remain sensitive/linkable.

### 15.3. Mapping at the domain boundary

```java
public LearnerStatusChangedV2 toEvent(
        VerifiedStatusTransition transition) {
    return new LearnerStatusChangedV2(
            transition.eventId(),
            transition.committedAt(),
            transition.learnerRef(),
            transition.tenantRef(),
            transition.newStatus(),
            transition.policyRef()
    );
}
```

`VerifiedStatusTransition` is an app-specific type produced by an authorized, committed business operation. Never emit a `SUCCEEDED` event merely because an HTTP request was accepted or policy returned ALLOW if the actual state change has not committed.

### 15.4. Transactional outbox

```mermaid
sequenceDiagram
    participant API as Spring Boot service
    participant DB as Business DB
    participant OB as Outbox table
    participant PUB as Outbox publisher
    participant MQ as Broker
    participant C as Consumer
    API->>DB: Transaction begin / update scoped state
    API->>OB: Insert minimal approved event
    DB-->>API: Commit atomically with outbox
    PUB->>OB: Poll pending events
    PUB->>MQ: Publish eventId + schema payload
    MQ-->>PUB: Broker ack
    PUB->>OB: Mark published (may retry)
    MQ->>C: Deliver minimal event
    C->>C: Validate/authz/idempotent effect
```

For genuine single-transaction semantics, business rows and the outbox must reside in **the same transactional resource**. Storing the outbox in a separate DB or publishing directly to Kafka inside a JPA transaction without a proper distributed transaction/protocol does not guarantee atomicity.

### 15.5. Sample SQL outbox

```sql
CREATE TABLE app_outbox (
    event_id         UUID PRIMARY KEY,
    event_type       VARCHAR(120) NOT NULL,
    schema_version   VARCHAR(30) NOT NULL,
    tenant_ref       VARCHAR(160) NOT NULL,
    purpose_ref      VARCHAR(160) NOT NULL,
    payload_json     JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL,
    publish_state    VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    attempt_count    INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMPTZ
);
```

Outboxes **are not storage for full raw entities**. `payload_json` must be validated against the minimal event schema, free of secrets, arbitrary headers, or out-of-contract free text. Enforce IAM, encryption, TTL/reconciliation, retries, and monitoring.

### 15.6. SQL mutation alongside outbox

```sql
BEGIN;

UPDATE learning.learner_profile
SET account_status = :approved_status
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref = :authorized_learner_ref
  AND account_status = :expected_prior_status;

-- The application or stored procedure must confirm affected row count = 1
-- before inserting the event and committing.
INSERT INTO app_outbox (
    event_id, event_type, schema_version,
    tenant_ref, purpose_ref, payload_json, created_at
)
VALUES (
    :event_id, 'LearnerStatusChanged', '2.0',
    :verified_tenant_ref, 'STATUS_NOTIFICATION',
    :validated_minimal_event_json, NOW()
);

COMMIT;
```

The SQL snippet does not itself check row counts; **the application must roll back** if not exactly one row changed or policy/state is invalid. Emit events describing only exact outcomes. On rollback, the outbox record rolls back in the same transaction; denied attempts may require separate auditing per policy.

### 15.7. Exactly-once is not automatic

The outbox publisher can publish successfully and crash before marking published, causing duplicate deliveries. Consumers need idempotency by `eventId`/`operationRef`, aggregate version, deduplication, and state transition checks. Never claim "end-to-end exactly-once" merely because an outbox is used.

### 15.8. Delivery ack differs from business outcome

A broker ack confirms arrival at a broker boundary; it does not prove an email was sent, a consumer stored data, a user read a notification, or a downstream DB committed. Audit stages with distinct semantics: `CREATED`, `PUBLISHED`, `CONSUMED`, `APPLIED`, `DELIVERED`/`UNKNOWN`.

## 16. Consumer projection and least privilege

### 16.1. Each consumer has different needs

`LearnerStatusChangedV2` might flow to:

- Notification worker: `recipientRef` + `newStatus`.
- Analytics: course/aggregate counts after approved transformations.
- Search index: status indicator per resource ACL.
- Security audit: safe action/status/actor refs.

Do not force every consumer to receive full profiles just to pick 2 fields. Consider distinct event contracts, audience-specific channels, or an internal enrichment API with scoped authorization.

### 16.2. Consumer-side minimization remains necessary

Even after receiving a minimal event, a consumer should:

- Persist only needed fields into its read model.
- Keep payloads out of logs.
- Never forward unknown/unapproved fields to vendors.
- Enforce retention and subject/tenant scoping.
- Delete downstream caches when sources update/delete.

Publisher projection **does not replace** consumer processing restrictions.

### 16.3. Enrichment must not break purpose

A consumer receiving `learnerRef` and calling learner-service to pull **the full profile** represents out-of-contract data expansion. Enrichment APIs must be purpose-scoped, field-allowlisted, and audited; never let `eventRef` become a general-purpose data access token.

### 16.4. Versioned consumption

Consumers must validate required fields, event type/version, producer identity, and tenant scope rather than deserializing arbitrary JSON into internal entities; unknown fields must not auto-copy into outgoing events. On incompatibility, quarantine/review and log coverage gaps rather than silently dropping.

### 16.5. Consumer group isolation

Kafka topic ACLs / AMQP exchanges/queues should reflect producer/consumer identities, data classification, and audience. A worker needing only notification events must not read topics holding grades, support notes, or identity documents.

### 16.6. Consumer caching/read models

A projected read model holding stable IDs or status history still carries retention and access rules. Each service has backups/replicas/search indexes; deleting the source does not erase all downstream copies.

### 16.7. Replayed events

Replaying old events through a new consumer may surface legacy schemas containing PII or deleted subjects. Enforce replay authorization, schema handling, retention policies, and deletion tombstones/epochs so lawfully deleted data is never recreated.

### 16.8. Consumer error paths

Never log whole deserialization failure payloads. Emit `eventId`, `schemaRef`, validation reason, `producerRef`, safe field paths, and protected evidence refs. If raw payloads are truly needed for forensics, hold them under restricted short-lived access and case audits.

## 17. Message schema evolution: compatible does not mean minimized

### 17.1. Three dimensions to review

1. **Wire/serializer compatibility:** Can old/new readers parse it?
2. **Business/semantic compatibility:** Did field/event meanings change?
3. **Privacy/security compatibility:** Can new/old audiences observe unauthorized fields?

Adding an optional `guardianPhone` field to a JSON event may be parse-compatible yet privacy-breaking if the topic holds consumers barred from seeing contacts.

### 17.2. JSON Schema and `additionalProperties`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "LearnerStatusChangedV2",
  "type": "object",
  "required": ["eventId", "eventType", "schemaVersion", "learnerRef", "newStatus"],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "LearnerStatusChanged" },
    "schemaVersion": { "const": "2.0" },
    "learnerRef": { "type": "string", "maxLength": 160 },
    "newStatus": { "enum": ["ACTIVE", "SUSPENDED", "CLOSED"] }
  },
  "additionalProperties": false
}
```

`additionalProperties:false` validates one object under this schema when the validator actually executes. It **does not replace** authz, payload classification, nested schemas, or actual serialization; JSON Schema `format` behavior also varies by validator/config.

### 17.3. Avro

Avro schemas define fields/defaults and compatibility rules per registry/subject config. Consumers may read new fields or skip them depending on writer/reader schemas; never conclude serializers strip sensitive data at the broker. Inspect exact topic/subject versions and payload bytes.

### 17.4. Protobuf

Keep field numbers stable; reserve numbers/names per Protobuf guidance when removing fields. Yet a new schema adding a sensitive field—even if parse-compatible—still requires recipient authorization and egress review.

### 17.5. Event semantic drift

`courseCompleted=true` might once mean "passed all exams" and later change to "watched all videos." Without updating contract/semantic versions, consumers make flawed decisions. Versioning protects both parsers and business/data integrity.

### 17.6. Deprecation vs deletion

Removing a field from a new schema does not remove old events in retained topics/DLQs/backups. Inventory historical versions, retention, consumer replay compatibility, and incident/disposition steps if retired fields were sensitive.

### 17.7. Optional fields and defaults

A missing field must not default to `classification=PUBLIC` or `decision=ALLOW`. Use unknown/review states when security-relevant metadata is missing; defaulting for compatibility is valid only if it preserves security semantics.

### 17.8. Schema review gate

```yaml
event_schema_review:
  event_type: LearnerStatusChanged
  version: "2.0"
  producer_ref: learner-domain-service
  purpose_ref: status-notification
  authorized_audiences:
    - notification-worker
  allowed_payload_fields:
    - learnerRef
    - newStatus
  forbidden_payload_fields:
    - email
    - guardianPhone
    - assessmentResults
    - supportNotes
    - credentialMaterial
  forbidden_metadata_fields:
    - authorizationHeader
    - signedObjectUrl
  schema_compatibility_review: PASS_FOR_TESTED_CONSUMERS
  privacy_review_state: APPROVED_FOR_SCOPE
```

Both reviews must be verified by the pipeline, not merely a YAML file. Adding a new consumer group requires assessing audience and historical event access.

## 18. CDC and database change events: prime sources of excess data copying

### 18.1. CDC is not a default domain projection

Change Data Capture typically mirrors row-level updates from DB/transaction logs. Events can hold before/after images, table/schema names, keys, operation codes, timestamps, and source metadata. If the learner table stores email, phone, and document refs, CDC can push them onto the broker even when consumers only want `status`.

### 18.2. Before/after images

```json
{
  "op": "u",
  "before": {
    "learnerRef": "SYNTH-L-017",
    "accountStatus": "PENDING",
    "email": "synthetic@example.test"
  },
  "after": {
    "learnerRef": "SYNTH-L-017",
    "accountStatus": "ACTIVE",
    "email": "synthetic@example.test"
  }
}
```

Synthetic CDC-style JSON, not a specific connector's raw contract. Even though `email` didn't change, it appears in both before and after payloads and may remain under long retention.

### 18.3. Projection and filtering

Some connectors/transforms support column/field include/exclude or table routing, though semantics vary by version. Verify:

- Source snapshot phase and streaming phase.
- Before/after availability per DB replica identity/config.
- Message keys, headers, and schema registry metadata.
- Rebalancing/resnapshot/replay behavior.
- Failure DLQs and raw original copies.
- Auto-inclusion of newly added database columns.

Never assume an allowlist config covers snapshot history or internal connector logs.

### 18.4. Never use full CDC topics as partner APIs

CDC serves data synchronization within restricted trust zones. Partners should receive separately reviewed integration events/data products rather than subscribing directly to raw learner table streams for convenience.

### 18.5. Topic partitioning/keys

Using `learnerRef` as a Kafka key may ensure per-learner ordering yet introduces linkability; never use email as a key. Review category, producer/consumer roles, retention, and partitioner/monitoring visibility. If hashing, remember digests remain linkable.

### 18.6. Tombstones and log compaction

Kafka compacted topics keep the latest value per key, with tombstones supporting deletion semantics in certain setups; retention/compaction timing does not guarantee immediate deletion across disk backups/mirrors/DLQs. Consumers must handle delete events/idempotency and replays per purpose.

### 18.7. Schema drift

When a source adds `guardian_phone`, CI/CD must prevent raw CDC from auto-pushing that field onto partner topics without review. Separate internal CDC from external projection channels and verify live messages and field allowlists.

### 18.8. Snapshot re-ingestion

A resnapshot after restore can re-emit lawfully deleted records if taken from an older snapshot. Require deletion ledger/epoch reconciliation, versioned catalogs, and consumer postconditions rather than relying solely on Kafka consumer offsets.

## 19. DLQs, retries, broker logs, and telemetry

### 19.1. DLQs can become unintended PII stores

When serialization/validation fails, middleware often writes **the entire message** into a dead-letter queue with error headers. If the source topic carries sensitive data, the DLQ may be readable by broader operators or kept longer. Enforce classification, IAM, retention/TTL, encryption, and payload minimization.

### 19.2. Minimal error logging

```json
{
  "eventType": "EVENT_SCHEMA_REJECTED",
  "eventRef": "EVT-SYNTH-051",
  "producerRef": "learner-service",
  "schemaRef": "LearnerStatusChanged-v2",
  "reasonCode": "FORBIDDEN_FIELD_PRESENT",
  "fieldPath": "$.payload.guardianPhone",
  "quarantineRef": "RESTRICTED-QUARANTINE-017",
  "rawPayloadInLog": false
}
```

If raw events must be retained for legitimate error remediation, store them in quarantined storage with separate permissions/TTL, never copying into error strings/tickets/chats. `rawPayloadInLog=false` is a descriptive field, not a substitute for inspecting actual logs.

### 19.3. Retries must not over-enrich

A retry middleware receiving an event ID and calling `GET /learners/{id}` for the whole entity to rebuild a message causes PII amplification. Replays must use minimal approved events or protected exact references per contract, never widening data for debugging ease.

### 19.4. Broker error headers

Serialization exceptions can carry full messages/truncated bytes or sensitive field names/values; client libraries/connectors have varying options. Inspect actual emitted logs/test errors using synthetic canaries.

### 19.5. Tracing baggage

Never put `email`, `nationalId`, or whole message payloads into OpenTelemetry span attributes/baggage or metric labels. Use opaque `correlationRef`/`eventRef` and safe reason codes; baggage propagates across many downstream services and easily exceeds purpose.

### 19.6. High-cardinality metrics

Metrics should count `eventType`/`schemaVersion`/producer/outcome, never label per-person email/tokens. High cardinality wastes resources and exposes behavioral metadata.

### 19.7. DLQ reprocessing and redaction

If an event schema changes, re-driving a DLQ must revalidate against current contracts/recipient policies. Never republish raw legacy events just because a newer parser "tolerates" the fields. Require idempotency, provenance, and retention/incident controls.

### 19.8. Monitoring gaps

If a projector/validator goes down while raw producers keep publishing, leaks occur before detectors recover. Pick safe failure policies per risk tier: block/defer high-risk outbound, use a restricted durable queue where appropriate, alert, and report coverage. Never silently fail open on external releases.

## 20. Masking, redaction, tokenization, and aggregate projection

### 20.1. Dropping a field usually beats masking it

If a notification worker only needs `recipientRef` to call a scoped contact service, do not pass a masked email; it cannot deliver notifications and stays linkable. If a support UI needs partial address verification, masking helps without exposing excess data to the entire backend.

### 20.2. Masking by actor/purpose

| Field | Learner self | Assigned support | Partner reporting |
| --- | --- | --- | --- |
| Email | Full if needed by use case | Masked/truncated when sufficient | Omit |
| Grade | Learner themselves, per rights | Omit if unrelated | Aggregate only |
| Guardian phone | Per policy/authorization | Omit or masked per case | Omit |
| Learner ref | Context/internal | Opaque case ref if needed | Omit |
| Completion date | Record-level per rights | Omit | Quarter/group |
| Support note | Authorized case only | Assigned case redacted as needed | Omit |

Illustrative scenarios; apply age/legal/parental rights under specific governing policies.

### 20.3. HMAC/hashing is not automatically anonymous

`SHA-256(email)` remains vulnerable to dictionary lookups; `HMAC_k(email)` resists guessing by actors lacking the key, yet stable outputs still link events and key holders can reverse-map. Never use stable hash pseudonyms as default public event keys.

### 20.4. Dynamic masking differs from static DTOs

A role-aware mapper might replace an email with a partially masked string; however, the field still exists in the response and rules must match the exact principal/tenant/purpose. For unneeded data, **omitting** the field is preferable.

### 20.5. Aggregate outputs

```sql
SELECT
    course_group,
    date_trunc('quarter', completed_at) AS quarter_start,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
GROUP BY course_group, date_trunc('quarter', completed_at);
```

The query uses `learnerRef` inside restricted compute to deduplicate without emitting IDs in results. Business denominators, small-cell/differencing reviews, prior releases, and authorization still apply. An aggregate count of 1 is not automatically safe to publish.

### 20.6. Differential privacy

If statistical outputs require formal DP, select the unit of privacy, adjacency, contribution bounds, mechanism, $\varepsilon/\delta$, composition, and budget tracking. Adding arbitrary random noise to counts is not DP; DP does not protect raw payloads in message logs.

### 20.7. Free-text redaction

`supportNote` can contain names/addresses even if the schema specifies `TEXT`. Regex/NER/LLM-assisted redaction has false negatives; best practice is omitting free text from events when unneeded. When needed, restrict processing and review contextual identifiers without logging matched raw values.

### 20.8. Over-minimization can break business utility

An instructor must see exact grades for assigned classes; never randomize real grades to reduce PII. Choose authorized views with accurate data; partner reporting uses aggregates or controlled research access where appropriate.

## 21. Nested fields, collections, maps, and derived properties

### 21.1. Nested JSON

```json
{
  "displayName": "Synthetic Learner",
  "preferences": {
    "theme": "dark",
    "contact": {
      "email": "synthetic@example.test"
    }
  },
  "customAttributes": {
    "emergencyPhone": "+00-0000-0000"
  }
}
```

A mapper dropping top-level `email` while returning all of `preferences` still leaks nested contacts. Contracts must enforce nested paths and unknown keys, not only root field names.

### 21.2. Recursive projection

A `CourseDto` holding `InstructorDto`, `LearnerDto[]`, and nested `contactInfo` can leak data through relationships. Apply field policies across **the entire output graph**; never allowlist the root while ignoring child serializers.

### 21.3. Dynamic maps

`Map<String,Object> customFields` can introduce keys without migration notices. For external APIs, enforce typed JSON Schemas, allowlists/transforms, reject unapproved paths, and fall back conservatively to `REVIEW_REQUIRED`.

### 21.4. Arrays and cardinality

A `students[]` list can disclose membership even with opaque IDs; array length/counts can reveal small cohorts. Classification must assess values, collection sizes, and cross-query differences.

### 21.5. Derived fields

`dropoutRisk`, `lastActiveAt`, `averageGrade`, `contactHash`, and embeddings can be sensitive/linkable. Never treat outputs as `PUBLIC` merely because a derived function stripped direct identifiers.

### 21.6. Field aliases

`contactKey` renamed from email; `userFingerprint` built from IP/device; `riskIndicator` derived from support notes. Column-name scanners miss these. Rely on semantic lineage and domain reviews rather than trusting aliases.

### 21.7. Null/missing fields

A `null` value can reveal an unverified/non-participating user; error differences can leak via inference. Define contracts for omitted/null/default states so they neither create side channels nor break business semantics.

### 21.8. Nested projection testing

Seed synthetic records with direct PII at root, child objects, arrays, arbitrary JSON keys, and string values. Verify all serializers/representations, including exceptions/traces, rather than checking only header fields.

## 22. Attachments, binary data, and signed URLs

### 22.1. File references are not inherently harmless

A `verificationDocumentRef`, `certificateDownloadUrl`, or `supportAttachmentId` can lead to PII-bearing documents. Never emit raw object storage paths or signed URLs to unauthorized consumers. A reference's classification depends on reachability, resolvers, and content.

### 22.2. Signed URLs are capabilities

A signed URL grants anyone holding the link access within its TTL/scope. Never log or emit full URLs/query signatures in unauthorized HTTP responses, broker payloads, logs, or traces. Where needed, use `issuanceRef`/`assetRef`, expiration, and trusted server-side authorization.

### 22.3. Embedded secondary file contents

PDFs hold text layers/comments/metadata; XLSX files hold hidden sheets/formulas; images hold EXIF; ZIPs hold nested files. An API projecting JSON metadata while letting users download raw files can expose much more. Run content transformation/review before producing public versions.

### 22.4. Streaming exports

For CSV/XLSX/ZIP, validate approved fields/rows before streaming to public/partners. Streaming first and catching a forbidden field at the end means earlier data already reached the recipient and cannot be recalled. Design private candidate → validate → approve → publish exact artifact.

### 22.5. Thumbnails/previews

A response carrying only a thumbnail URL might point to originals, metadata, or preview caches with looser ACLs. Verify effective access, CDN caches, object versions, and deletion/retention.

### 22.6. Webhook attachments

Never send full gradebook PDFs in "course completed" webhooks. Send `eventRef`/approved status and let recipients call a scoped API if the document is genuinely needed. URL fetches must enforce authz; never grant anonymous raw file access.

### 22.7. Error feedback must not echo content

If a file scan fails, errors should report category/format/`assetRef` and `UNINSPECTABLE`, never appending base64 bytes or OCR text to logs. Never treat unscannable content as clean.

### 22.8. Binary message codecs

Protobuf/Avro/binary encodings do not make content confidential; they only change representation. Message classification and projection still apply as in JSON, even when opaque to monitoring pipelines.

## 23. Field classification in requests, headers, URLs, and message metadata

### 23.1. Locations to inventory

| Surface | Example risk | Mitigation |
| --- | --- | --- |
| URL path | Raw email/account identifiers | Opaque resource refs, scoped lookup |
| Query params | Sensitive filter values | Avoid PII in URLs, safe logging |
| Request body | Role/tenant mass assignment | Typed request DTO + authorization |
| HTTP headers | Authorization, cookies, API keys | No logging/forwarding outside purpose |
| Response body | Excessive DTO fields | Output contract/projection |
| Response headers | Signed links, unsafe cache metadata | Header validation and cache policy |
| Broker payload | Full entity/CDC row image | Minimal event contract |
| Broker key | Email as partition key | Opaque scoped key, access review |
| Broker headers | JWT/raw URLs/PII | Safe metadata allowlist |
| Schema registry | Descriptions/examples with real PII | Synthetic examples, restricted metadata |
| DLQ/errors | Original payload + stacktrace | Restricted quarantine, safe error metadata |
| Metrics/traces | Per-user labels/raw prompts | Aggregate tags and protected evidence |

### 23.2. Request source security

Servers must not only ban raw PII in responses, but also restrict input collection. If an API needs only `courseRef`, never ask clients for full learner profiles. Contract validation can reject extraneous sensitive fields before processing/storage.

### 23.3. Sensitive identifiers in URLs

Opaque IDs avoid direct PII yet can still be enumerated or mapped via public sources. APIs must check authz and disallow querying arbitrary IDs. Hard-to-guess IDs alone are not access control.

### 23.4. Query filter side channels

Users can infer email/`riskScore` via `?filter=email=="x"` plus counts/latency even if the field is never returned. Restrict filters/sorts/predicates by classification and purpose, and control count metadata, rate limits, and query combinations.

### 23.5. Headers and tracing propagation

A reverse proxy can copy request headers into tracing baggage/tickets/debug logs. Enforce structured allowlists (e.g., `traceRef`, `serviceRef`), strip `Authorization`/`Cookie`/signed credentials, and audit third-party APM integrations.

### 23.6. Topic names and routing keys

Never create `topic.learner.EMAIL` or routing keys holding national IDs. Topic metadata/ACLs/retention exist independently of bodies and may be broadly visible. Use stable non-PII topic names and approved routing references.

### 23.7. Message schema examples

Never copy production event samples with real emails/grades into registry docs/tests. Use synthetic fixtures and safe field names, governing retention of schema snapshots and change history.

### 23.8. End-to-end field inventory

A field can change names along the path: `email → contact → recipient → deliveryAddress`. Classification and data lineage must follow semantics rather than vanishing at aliases or transformations; review copies/retention at every hop.

## 24. Retention, deletion, and copies spawned from projections

### 24.1. Projection does not delete the original

An API returning three fields does not erase source columns, read replicas, or full entities in caches. A publisher filtering event fields does not erase old events or CDC streams. Maintain a data lifecycle inventory:

| Asset | Lifecycle to govern |
| --- | --- |
| Database source | Retention by field/category and holds |
| API cache | Auth/tenant-scoped keys, TTL, invalidation |
| HTTP gateway logs | Safe metadata retention, no raw PII |
| Durable outbox | Minimal event payloads, retry windows, expiry |
| Broker topic | TTL/compaction, ACLs, historical versions |
| Consumer read model | Purpose-specific data, deletion propagation |
| DLQ/quarantine | Restricted raw exceptions, retention and access |
| BI/warehouse | Data lineage, derived fields, archived copies |
| Object exports | Exact approved versions, recipients, expiry |
| Backups/replicas | Restore controls, deletion reconciliation |
| AI datasets/vector indexes | Source linkage, deletion and reindexing |
| External vendor | Contractual disposal/confirmation, limitations |

### 24.2. Data minimization reduces deletion blast radius

When events hold only `status` and opaque `subjectRef`, downstream has fewer sensitive values to purge. Nevertheless, `subjectRef` remains linkable and events hold behavioral history; retention/rights still apply.

### 24.3. Deletion events

```json
{
  "eventId": "EVT-SYNTH-DEL-041",
  "eventType": "LearnerDataDispositionRequested",
  "schemaVersion": "2.0",
  "deletionCaseRef": "DEL-SYNTH-017",
  "subjectRef": "OPAQUE-SUBJECT-017",
  "tenantRef": "SYNTH-TENANT-07",
  "scopeRef": "CONTACT_AND_LEARNING_FEATURES",
  "reasonCode": "APPROVED_RETENTION_EXPIRY"
}
```

Never send the whole profile slated for deletion or raw email inside deletion events. This event is only a **request/dispatch**; it does not prove target DBs, feature stores, or broker history are purged.

### 24.4. Deletion state machine

```text
DELETION_SCOPE_RESOLVED
  -> RETENTION_AND_HOLD_EVALUATED
  -> TARGET_DISPATCHED
  -> TARGET_EXECUTION_ACKNOWLEDGED
  -> TARGET_POSTCONDITION_VERIFIED
  -> CASE_PARTIAL_OR_COMPLETE
```

Distinguish `PENDING`, `FAILED`, `UNKNOWN`, `VERIFIED_IN_SCOPE`, and exceptions. A consumer ack is not proof of physical purge; backups/versioned objects may remain pending disposition.

### 24.5. Event replay can resurrect data

A consumer rebuilding a read model from retained Kafka topics can recreate deleted contacts/grades if tombstones/deletion ledgers and replay ordering are missing. On restore/replay, synchronize authoritative deletion/hold state **before serving requests**.

### 24.6. Data subject corrections

If a grade is corrected for data-entry error, old events hold stale values in history. Consumer projections must distinguish current truth from historical events and handle correction/retraction semantics, avoiding emitting old wrong grades into new API reports.

### 24.7. Retention by purpose, not arbitrary day counts

Audit events, notification deliveries, academic records, user preferences, and restricted support notes carry distinct purposes/obligations. Set durations with data owners, legal/contractual rules, and threat models rather than picking one global TTL for convenience. Valid holds can preserve minimal evidence without permitting secondary use/training.

### 24.8. External recipients and offline copies

Revoking API keys/links stops future access within system control, yet does not delete already-downloaded CSVs/messages. Pre-release projection and contract/recipient inventories are crucial; state limitations instead of claiming "revoked = all copies destroyed."

## 25. Multi-tenancy, row/field scope, and service identities

### 25.1. Tenant is a boundary and sensitive metadata

A tenant ID may not be a personal identifier itself yet can link organization/user activity. Servers trust only verified tenant mappings; client-supplied `tenantRef` cannot authorize queries/publishes.

### 25.2. Per-tenant topics or shared topics?

| Architecture | Pros | Risks/questions |
| --- | --- | --- |
| Shared topic, `tenantRef` in event | Simple, scales well | Topic-wide consumer ACL can read many tenants |
| Per-tenant topics | Clearer topic-level isolation | Many topics, metadata names, operational lifecycle |
| Per-category/audience topics | Clear purpose sharing | Requires accurate routing/filtering |
| Internal CDC + published integration topics | Keeps raw inside trust zone | Needs audited projectors/release gates |

No setup is automatically safe everywhere. With shared topics, payload minimization does not replace **broker/consumer-level tenant isolation**; separate topics/queues or trusted intermediaries may be required.

### 25.3. Partition keys are not authz

Keying by tenant aids ordering/sharding, yet a consumer with topic read access can read across partitions. Never treat partitioning as an ACL unless the product enforces real boundaries and is tested.

### 25.4. Service identities

Publishers/consumers/notification workers need scoped credentials:

- Producers publish only to approved topics.
- Notification workers consume only allowed events.
- Reporting workers lack raw profile DB roles.
- External webhook publishers lack full outbox access.
- Quarantine operators cannot read all raw messages by default.

### 25.5. Propagating verified context

In async processing, Spring Security request context/ThreadLocal does not automatically follow background threads/messages. Pass signed/trusted minimal work contexts or re-authorize via workload identity and resource ownership. **Never embed raw JWTs/cookies** into events to "keep the actor."

### 25.6. Delegation and business purpose

If an admin acts on behalf of a learner, events can record initiating actor/workload/`onBehalfOfRef`/approved purpose separately. Never forge `actor=learner`; wrong attribution corrupts forensics and access policies.

### 25.7. Cross-tenant negative tests

Test:

1. Tenant A caller cannot read B's profile even if only `displayName` is requested.
2. Tenant A cannot filter/sort by B's private score.
3. Topic subscriber A cannot read B's events if policy requires segregation.
4. DLQ operator does not inadvertently gain privileges across all tenants.
5. RAG/analytics consumers cannot join A/B via a stable pseudonym.
6. Cache keys never return B's response to A.

### 25.8. Unknown tenant/state

An event missing `tenantRef` in a tenant-required workflow must not default to `GLOBAL` and be forwarded. Quarantine/deny/review with a safe reason rather than stripping context and publishing to a broad audience.

## 26. Governance: from classification to verifiable projection

### 26.1. Who decides whether a field may be emitted?

| Role | Responsibility |
| --- | --- |
| Domain/data owner | Purpose and meaning of fields |
| Privacy/security reviewer | Classification, misuse/PII risk, audience |
| API/event contract owner | Field sets, versioning, migration |
| Backend/producer engineer | Safe projection, authz, tests |
| Broker/platform operator | Topic ACLs, retention, keys, DLQs |
| Consumer owner | Purpose-specific use, downstream retention |
| QA/ML/statistics reviewer | Semantic correctness, aggregate/model utility |
| Auditor | Evidence within scope, no arbitrary raw PII |

Smaller organizations may combine roles, yet require approvals, audits, or independent reviews for high-risk releases.

### 26.2. Catalog/projection lineage

```yaml
field_lineage:
  - source_column_ref: learning.learner_profile.email
    classification: CONFIDENTIAL
    projections:
      - output_field_ref: supportMaskedContact.emailHint
        transform_ref: masked-email-v2
        audience_ref: assigned-support-agents
      - output_field_ref: notificationDispatch.recipientRef
        transform_ref: scoped-recipient-lookup
        audience_ref: notification-worker
    forbidden_outputs:
      - partnerCohortReport.rawEmail
      - publicCourseEvent.contactEmail
```

Metadata does not self-enforce. Schema lineage must drive CI/release reviews and actual data-path verification, while protecting the catalog from unauthorized access or relabeling.

### 26.3. Sample policy as code

```yaml
field_projection_policy:
  policy_ref: field-egress-v4
  default_unknown_field: DENY
  data_categories:
    - name: AUTH_SECRET
      forbidden_channels: [PUBLIC_API, PARTNER_EVENT, TELEMETRY]
    - name: PII_DIRECT
      allowed_purposes: [VERIFIED_SELF_SERVICE, APPROVED_NOTIFICATION]
      raw_external_export: DENY
    - name: ACADEMIC_RECORD
      require_resource_authorization: true
      public_release: DENY_BY_DEFAULT
  contract_validation:
    reject_additional_properties: true
    validate_nested_fields: true
    validate_headers_and_keys: true
  broker:
    require_consumer_audience_review: true
    dlq_classification_inherits_original: true
```

This is a policy illustration, not runnable Spring/Kafka/OPA syntax. Define evaluation precedence, trust, error handling, rollout, and comprehensive tests.

### 26.4. Classification drift and schema drift

When a data owner upgrades `contactHash` to CONFIDENTIAL, update:

- API/event contracts using the field.
- Consumer lists, BI, and partner data products.
- Topic history/caches/older versions.
- DLP/egress rules, logs, and tests.
- Access/retention/review decisions.

Never just edit a catalog tag while leaving existing subscriptions untouched.

### 26.5. Subscriber access approval

A new consumer subscribing to a PII-bearing topic represents new data sharing. Require purpose justification, ACLs, field necessity, retention, vendor/region/contract review, and access approval. Never equate "on the same internal network" with authorized.

### 26.6. Declassification is never automatic

Derived/masked/aggregate data may be less sensitive yet still linkable or business-confidential. Review data/recipients/small cohorts/cross-releases and tie decisions to exact versions; never downgrade solely because a `hash()` function or `anon` alias ran.

### 26.7. CI + runtime guards

CI verifies contract diffs, forbidden fields, nested schemas, and tests. Runtime verifies authenticated actor/resource policies, serializer outputs, audience/topic permissions, and drift alerts. Never treat a one-time CI pass as proof every deployed integration is correct.

### 26.8. Decision evidence

```json
{
  "eventType": "PROJECTION_RELEASE_REVIEWED",
  "contractRef": "partner-cohort-report-v2",
  "reviewedSchemaRef": "partner-report-schema-v2",
  "actorRef": "APPROVED-REVIEWER-TEST",
  "purposeRef": "COHORT_ANALYTICS",
  "audienceRef": "NAMED_PARTNER",
  "decision": "REVIEW_REQUIRED",
  "reasonCode": "CROSS_RELEASE_DISCLOSURE_UNASSESSED",
  "rawPersonalValuesIncluded": false
}
```

Never treat `rawPersonalValuesIncluded=false` as self-proving; require actual output validation/evidence, access control, and audit integrity.

## 27. Case study A: REST learner summary returns excess profile

### 27.1. Context

An app exposes `GET /v1/learners/{ref}` returning a JPA entity. Frontend renders only learner name and status, yet the API returns:

```json
{
  "learnerRef": "SYNTH-L-019",
  "displayName": "Example Learner",
  "accountStatus": "ACTIVE",
  "email": "student@example.test",
  "guardianPhone": "+00-0000-0000",
  "assessmentResult": 91,
  "verificationDocumentRef": "SYNTH-DOC-019"
}
```

Synthetic JSON. A PATCH using entity binding also allows callers to submit `role=ADMIN`. Risks include excessive data exposure, object/property authz failures, and mass assignment.

### 27.2. Field-by-field classification

| Field | Classification | Learner self summary |
| --- | --- | --- |
| `displayName` | Personal/linkable | Allow for verified self |
| `accountStatus` | Internal personal/account | Allow for verified self |
| `email` | CONFIDENTIAL contact | Omit if purpose does not need it |
| `guardianPhone` | CONFIDENTIAL contact | Deny |
| `assessmentResult` | CONFIDENTIAL academic | Deny in summary |
| `verificationDocumentRef` | RESTRICTED identity | Deny |
| `role` | Security-critical attribute | Deny update |

### 27.3. Fixing the API contract

```json
{
  "displayName": "Example Learner",
  "accountStatus": "ACTIVE",
  "emailNotificationsEnabled": true
}
```

Backend must query a projection for the authorized subject and return a typed DTO. If User A requests B's ID, the response must deny/return not found per policy, not merely return three of B's fields.

### 27.4. Fixing the mutation

`PATCH /me/preferences` accepts only `displayName` and `emailNotificationsEnabled`. Unknown/security fields are rejected, mapping is manual, and verified actor/account state is checked. Never bind request bodies straight onto JPA entities.

### 27.5. DB/ORM layer

Add scoped DB grants/RLS where fitting, test generated SQL selects only required columns, keep entities out of error/log paths, and key caches by identity/policy. Never rely on `@JsonIgnore` as the sole protection layer.

### 27.6. Testing

```text
Given verified learner A:
  GET A summary -> allowed fields only
  GET B summary -> denied, no B values
  PATCH A preference -> only approved fields change
  PATCH role=ADMIN -> rejected
  Error path -> no raw PII in response/logs
  Serializer/schema updated -> additional sensitive fields blocked
```

### 27.7. Investigating if v1 was already released

Identify versions, endpoints, raw fields, callers, logs/caches/CDNs, external client copies, and retention. A buggy response schema does not prove every client called it, yet logs and known gaps must be assessed. Never conclude "no leak" just because UI didn't render it.

### 27.8. Lesson

**API projection must be enforced prior to serialization and combined with object/property authorization.** UI masking is insufficient, and request projection is also needed to block mass assignment.

## 28. Case study B: Kafka `LearnerUpdated` broadcasts full profiles to many consumers

### 28.1. Context

A Spring Boot service publishes `LearnerUpdated` by serializing a JPA entity after every update. The topic is subscribed to by a notification worker, reporting worker, search indexer, and monitoring job. Payloads hold `email`, `birthDate`, `guardianPhone`, `supportNotes`, and `riskScore`. The topic has long retention; DLQ copies raw events.

### 28.2. Flawed flow

```mermaid
flowchart LR
    DB[("Full learner entity")]
    EV["Generic LearnerUpdated full snapshot"]
    TOP[("Shared event topic")]
    N["Notification worker"]
    BI["Analytics worker"]
    IDX["Search indexer"]
    DLQ[("DLQ raw payload")]
    DB --> EV --> TOP
    TOP --> N
    TOP --> BI
    TOP --> IDX
    TOP --> DLQ
```

Each subscriber reads the full event before discarding fields; this creates unnecessary data copies. Broker keys/headers may also carry email.

### 28.3. Analyzing consumer needs

| Consumer | Needs | Does not need |
| --- | --- | --- |
| Notification | `recipientRef`, approved template/status | Birth date, grades, support notes |
| Reporting | Cohort/category/count data | Email, phone, per-person risk |
| Search index | Approved searchable fields, tenant scope | Auth secrets, identity docs |
| Monitoring | Event type/version, processing outcome, safe refs | Full message body |

### 28.4. Redesign

- Business-oriented domain events instead of full row snapshots.
- Minimal `LearnerStatusChangedV2` payload.
- `NotificationRequestedV2` with scoped recipient lookup.
- Separate approved cohort aggregation contract.
- Restricted internal CDC if DB sync requires raw rows; separate broker ACL/retention.
- Same-DB-transaction outbox and idempotent consumers.
- Header/key allowlists; no email as Kafka key.
- DLQs/quarantine with matching classification/retention.

### 28.5. Compatibility migration

A legacy consumer may need `email`. Rather than keeping full events forever, migrate it to an approved contact API or purpose-specific notification flow; use a migration plan, time-boxed dual-read/emit if truly required with **clear expiry and scope**. Never broadcast PII to all subscribers solely for backward compatibility.

### 28.6. Synthetic test

```text
Given source entity has:
  email, guardianPhone, scores, notes, learnerRef, status

When:
  status transition commits and outbox publishes

Then:
  broker event contains exact approved schema
  broker key/headers contain no email/tokens
  subscriber not entitled to contact gets no raw contact
  DLQ diagnostics contain no raw values
  duplicate delivery does not duplicate downstream effects
  retained legacy history is protected/migrated by policy
```

### 28.7. Incident scope if old topics already contain PII

Distinguish topic log segments, DLQs, mirror clusters, consumer stores, BI exports, Kafka Connect sinks, monitoring captures, and backups; offline copies may be unrecallable. Inspect access logs/evidence, rotate credentials if needed, and verify retention/hold obligations and vendor contracts. Never blindly delete audit evidence when preservation duties apply.

### 28.8. Lesson

**Publisher-side event projection reduces copies right at the source**, yet still requires consumer authorization, historical topic/metadata review, and lifecycle management. "Consumers drop fields" does not fix raw payloads stored in the broker.

## 29. Case study C: partner webhooks and GraphQL field selection

### 29.1. Context

A training partner wants notifications when learners finish courses. A developer builds `CourseCompletedWebhook` with `learnerId`, `email`, `score`, `completionDate`, `certificateSignedUrl`, plus a GraphQL query letting partners pick fields dynamically. The partner's actual purpose only needs completion counts by period and an authorized verifiable certificate reference.

### 29.2. Three risks

1. Webhook leaks per-learner email/score beyond purpose.
2. Signed URL acts as a capability unlocking documents and persists in logs/retries.
3. GraphQL selection of `score`/`email` works because the parser permits it, yet recipients lack resource/property authorization.

### 29.3. Redesigning the contract

```json
{
  "eventId": "EVT-SYNTH-COMP-041",
  "eventType": "ApprovedCohortCompletionPublished",
  "schemaVersion": "2.0",
  "partnerScopeRef": "PARTNER-SYNTH-07",
  "quarter": "2026-Q4",
  "courseGroup": "BACKEND",
  "approvedReportRef": "COHORT-REPORT-v3"
}
```

If business purpose needs only aggregates, stop sending per-person notifications. `ReportRef` points to an authenticated, approved data product, not an anonymous signed raw file link. Cohort counts/report contents still require small-group/differencing reviews.

### 29.4. When individual certificate verification is required

Another flow may require verifying a certificate shared/consented by the learner. Build a dedicated endpoint using a verified `certificateRef`, scoped proof, audit, expiry, and no raw grades/support info. Never turn `CourseCompletedWebhook` into a general-purpose personal profile export.

### 29.5. GraphQL

Partner GraphQL schemas expose only approved aggregate types; the server checks partner scope, purpose, query complexity, filters/grouping, and cross-release disclosure. Never map a partner's `fields=score,email` straight onto internal learner entities.

### 29.6. Webhook retries/signatures

Webhooks need authentication/signature verification, replay defense, and retries/idempotency by design. **Signatures verify origin/integrity, not reducing data sensitivity**: logging full signed bodies or URLs still exposes PII. Minimize payloads prior to signing/sending, and restrict delivery logs and receiver retention.

### 29.7. Testing

```text
Partner receives:
  approved reportRef, quarter, courseGroup, safe metadata

Partner must not receive:
  learner email, raw score, support notes, signed raw file URL

GraphQL:
  disallowed field selection -> authorization error
  approved aggregate query -> expected output
  tiny cohort overlap -> disclosure control triggered
```

### 29.8. Lesson

**APIs/GraphQL and webhooks require separate purpose-specific projections**, even when reading the same source table. Signed transfers, authentication, and parse compatibility do not replace minimization/authorization.

## 30. Field projection acceptance testing matrix

### 30.1. HTTP REST and object/field authorization

| Test | Scenario | Expectation |
| --- | --- | --- |
| Basic DTO | Learner A views A's summary | Approved fields only |
| Other subject | Learner A calls B | Deny/approved not-found behavior |
| Other tenant | Tenant A calls record B | Zero B values |
| Instructor assignment | Instructor of C-07 views C-09 grades | Deny |
| Support purpose | Support has valid case | Masked/approved fields only |
| Caller fields | `fields=email,status` | Email denied if unauthorized |
| Request mass assignment | POST/PATCH `role=ADMIN` | Reject; role unchanged |
| Unknown input | `verificationStatus=APPROVED` | Reject/controlled contract handling |
| JSON additional properties | Serializer adds raw field | Schema test fails |
| Nested field | `preferences.contact.email` | Nested allowlist applies |
| Array field | Collection of learner refs | Object-level authz for each |
| Null/absent | PATCH semantics | Never resets security fields |
| API errors | SQL/exceptions carry email | Safe error body |
| Query filter | Filter by private risk | Authorization/restriction |
| Sort/count side channel | Private score filter | Inference risk reviewed |
| Caching | A's response reused for B | Tenant/auth-scoped cache |
| Content negotiation | JSON/CSV/XML | Same approved field contract |
| OpenAPI | Declared schema vs bytes | Runtime matches reviewed spec |
| Entity serialization | New JPA property | Not auto-exposed |
| Legacy endpoint | /v1 still active | Explicit migration/containment |

### 30.2. Source projection and Spring Boot

| Test | Input | Expectation |
| --- | --- | --- |
| JPA query | DTO fields status/name | SQL avoids unnecessary select columns when supported |
| Lazy relation | Mapper accesses contact | Detect overfetching |
| Direct JDBC path | Bypasses service projection | DB permissions/contract still apply |
| Native SQL | Uses wildcard | Guardrails/review |
| Query bind logs | Synthetic email parameter | No raw value in logs |
| Verified actor | Client sends `X-Actor` | Ignore spoofed header |
| Verified tenant | Request param changes | Scope from trusted identity |
| Data contract version | Approved v2, response v3 | Recheck/block |
| Unknown classification | New field | `REVIEW_REQUIRED` |
| Model-derived field | Risk score output | Classify/authorize |
| Scoped cache | Shared Redis | Correct keys/TTL |
| Debug `toString` | Raw DTO in exception | No PII spill |

### 30.3. GraphQL/gRPC

| Test | Scenario | Expectation |
| --- | --- | --- |
| GraphQL sensitive field | `guardianPhone` selected | Field authorization denies |
| GraphQL aliases | `p:guardianPhone` | Cannot bypass via alias |
| Nested resolver | Contact via course/learner | Same permission |
| Fragments | Sensitive field in fragment | Same permission |
| Batch queries | Many learner refs | Resource scope per item |
| DataLoader | Shared/tenant key | No cross-tenant reuse |
| Query depth | Deep traversal | Controlled budget |
| Introspection disabled | Field still callable | Server enforces authz |
| Mutation | Role in input | Request allowlist blocks |
| gRPC `FieldMask` | Sensitive path | Deny/reject field |
| Protobuf unknown | Unknown fields forward | Test runtime; no blind re-export |
| Protobuf evolution | Add phone field | New privacy review |
| Streaming | Permission revoked mid-stream | Defined revalidation/cancel policy |
| gRPC metadata | Authorization/token | No raw diagnostic logging |

### 30.4. Broker/event/contracts

| Test | Scenario | Expectation |
| --- | --- | --- |
| Domain event | Status changes | Minimal approved payload |
| Full entity serializer | New sensitive property | Fails producer contract test |
| Event key | Email routing key | Reject |
| Event headers | Token/signed URL | Reject |
| Historical topic | Legacy PII events | ACL/retention/replay review |
| New consumer | Unapproved purpose | Deny subscription/route |
| Missing tenant | Required scope absent | Quarantine/deny |
| Schema version | Old/new readers | Compatible or controlled migration |
| Optional sensitive field | Added to v2 | Privacy review, not just parser pass |
| Outbox atomicity | DB update rolls back | No false committed event |
| Outbox publisher crash | Publish ack before mark | Idempotent replay |
| Duplicate delivery | Same `eventId` twice | No duplicate business side effect |
| Event ordering | B before A | Causal/version check |
| Consumer enrichment | Requests full profile | Scoped field API enforced |
| DLQ | Reject schema with PII | Protected quarantine/no raw logs |
| CDC before/after | Unchanged email copied | Filtering/segregation |
| CDC snapshot | New field appears | Drift caught |
| Compaction | Delete/tombstone | Test lifecycle/retention assumptions |
| Vendor webhook | Unauthorized field | Block egress |
| Signature | Tampered webhook | Verify while minimizing payload |

### 30.5. Privacy and lifecycle

| Test | Scenario | Expectation |
| --- | --- | --- |
| Hashed email | Stable digest | Linkability review, not `PUBLIC` |
| Masked email | Initial/domain remains | Restricted by audience |
| Aggregated count | Cohort of one | Disclosure review |
| Repeat filters | Differencing | Query/release controls |
| Free text | Synthetic PII in notes | Omit/redact/review |
| Nested JSON | Unknown key added | No auto-exposure |
| Attachment | Identity document ref | No unauthorized link |
| Signed URL | Contains bearer query | Not emitted/logged |
| Prompt/context | RAG uses raw notes | Permission boundary enforced |
| Telemetry | Raw event in span | Fail |
| Test fixtures | Production clone | Not automatically safe |
| Deletion | Raw source deleted | Downstream reconciliation |
| Restore/replay | Deleted record reappears | Tombstone/deletion replay |
| Vendor copy | Recipient retains file | Contract/disposition + documented limitations |
| Security incident | Raw PII in broker | Scope/logs/copies remediation |

### 30.6. Positive tests

Security is not only blocking:

- Learner A sees their own summary accurately.
- Assigned instructors see exact grades they must score.
- Notification workers notify the right recipients without profile snapshots.
- Partners download approved aggregate reports of the right version.
- Message consumers handle valid retries without duplicating side effects.
- Privacy/retention updates do not accidentally purge legally retained data.
- Legacy consumers migrate cleanly without losing business semantics.

### 30.7. Synthetic fixtures

```yaml
field_projection_acceptance_fixture:
  environment: synthetic-integration
  tenant_refs: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-01, SYNTH-LEARNER-02]
  approved_fields:
    - displayName
    - accountStatus
  seeded_forbidden_fields:
    - email
    - guardianPhone
    - assessmentResults
    - credentialMaterial
    - nestedContact.email
  checks:
    - object_and_property_authz
    - response_schema_allowlist
    - request_mass_assignment_rejected
    - event_body_key_headers_minimized
    - dlq_does_not_log_raw_values
    - outbox_retries_idempotent
    - schema_drift_detected
    - cross_tenant_access_denied
    - deletion_replay_reconciled
```

Use only fake emails/IDs/secrets in test data; never copy production PII so CI "looks realistic."

### 30.8. Minimum evidence

A `GET summary` test returning valid JSON does not prove GraphQL/CSV/legacy v1 routes are safe. Attach test scope, endpoint/event versions, actor/tenant roles, actual serializers, code/deploy versions, negative and positive results, and coverage gaps; never claim 100% completion solely from unit tests.

## 31. Metrics and operating Field projection

### 31.1. Indicators to track

| Metric | Supports decision | Limitation |
| --- | --- | --- |
| `projection_contract_coverage` | How many endpoints/events have approved contracts | Unknown routes may lack inventory |
| `unapproved_output_field_findings` | Excess fields in payloads | Detectors miss some data |
| `unknown_schema_paths_count` | Drift in nested JSON | Does not prove confirmed leak |
| `mass_assignment_rejections` | Attempts sending forbidden fields | Could be client bugs |
| `property_authz_denials` | Field-level access rejected | Denial does not equal attack |
| `cross_tenant_test_failures` | Tenant boundary violations | Scoped only to run tests |
| `broker_topic_audience_drift` | New subscribers/topics | Does not prove payloads read |
| `legacy_event_version_count` | Older schemas still retained | Not automatically a breach |
| `raw_dlq_payload_findings` | DLQ contains excess data | Depends on scan coverage |
| `outbox_pending_lag` | Event delivery delay | Does not prove consumer applied |
| `release_version_mismatch` | Artifact differs from approval | Requires runtime/block verification |
| `retention_overdue_copies` | Overdue copies | Does not prove physical deletion |

### 31.2. Coverage denominator

Never announce "100% APIs projected" after scanning only REST controllers while skipping GraphQL, gRPC, webhooks, batch CSV, server-sent events, legacy APIs, or message topics. Report:

```text
known REST endpoints: 42
known gRPC methods: 10
known GraphQL fields: 73
known broker event types: 18
known webhooks: 6
unscanned legacy routes: 3
coverage: PARTIAL — not system-wide
```

Simulated numbers. When a source cannot be observed, report `UNKNOWN_COVERAGE` rather than counting zero issues.

### 31.3. Detecting field drift

Combine:

- OpenAPI/GraphQL/Proto/JSON Schema diffs.
- JPA/entity/DTO diffs and serialization tests.
- Event schema registry changes and topic consumer ACL reviews.
- Catalog/lineage classifications.
- Runtime synthetic canaries + outbound payload contract validation.
- Old versions/legacy route inventories.

### 31.4. CI release gates

A PR adding a field to `LearnerSummaryResponse` should declare:

1. Field category/classification.
2. Business purpose/consumer necessity.
3. Object/property authorization.
4. Schema version/breaking change impact.
5. PII disclosure/retention implications.
6. Tests including wire serialization and error paths.
7. Audience approval/re-review.

### 31.5. Monitoring broker audiences

Monitor topic ACL changes, new consumer groups, schema compatibility, DLQ access, replication/mirror configs, and retention changes. Never treat internal Kafka as an inherently safe trust boundary.

### 31.6. Rate/response anomalies

An actor repeatedly hitting denials querying `guardianPhone` requires triage; it may be an outdated API client or probing. Do not immediately conclude malicious intent; apply context, evidence, and policy-appropriate responses.

### 31.7. Failure semantics

When policy/catalog is unavailable, high-risk partner exports should deny/defer or serve only valid approved immutable artifacts; never fail open to full entities. For low-risk services, design bounded degraded modes with timeouts/owners and audit coverage.

### 31.8. Measured reporting

```yaml
projection_control_review:
  review_ref: PROJ-TEST-2026-017
  service_ref: learning-platform-api
  covered_versions: [rest-v2, learner-status-event-v2]
  unobserved_versions: [legacy-webhook-v1]
  confirmed_findings:
    - old_rest_entity_serializer_exposes_extra_fields
  remediations_verified:
    - new_rest_dto_contract
    - event_body_and_headers_allowlist
  state: PARTIAL_REVIEW
  next_owner_ref: security-data-steward
```

Never change `PARTIAL_REVIEW` to `PASS` while legacy webhooks remain uninspected. Reports store safe refs, never copying raw affected learner payloads.

## 32. Incident response when projection fails

### 32.1. Common signals

- HTTP responses return raw email/phone outside approved fields.
- GraphQL resolver allows querying nested contacts of another tenant.
- PATCH request alters internal roles/verification flags.
- Kafka producer serializes full entities or raw notes.
- DLQ holds full events with secrets under broad access.
- CDC resnapshot pushes new columns into partner pipelines.
- Signed document URLs show up in webhooks, message keys, or traces.
- A serializer upgrade exposes fields unreviewed by data owners.
- Caches/CDNs serve another actor's responses.
- Restore/replay resurrects deleted data.

A finding is a risk or confirmed control failure, not automatic proof an external actor read the data. Assess actual exposure, access logs/coverage, and recipient copies.

### 32.2. Response workflow

```mermaid
flowchart TD
    D["Detect unauthorized field disclosure"]
    S["Scope endpoints/events, versions, tenants, actors"]
    C["Contain active route/topic/export"]
    E["Preserve minimal protected evidence"]
    L["Trace lineage: source, caches, DLQ, consumers, recipients"]
    R["Repair projection, authz, serializer, schema policy"]
    T["Negative/positive tests and actual-output verification"]
    V["Evaluate past exposure, retention, rights/obligations"]
    P["Postmortem, drift controls and monitoring"]
    D --> S --> C --> E --> L --> R --> T --> V --> P
```

Containment and evidence preservation may proceed in parallel. If live signed URLs/tokens leaked, revoke/rotate per policy; never write those secrets into broad incident reports.

### 32.3. Endpoint exposure

For `GET /learners/{id}`:

1. Identify routes/HTTP methods, versions, and content types.
2. Retrieve deployed serializer/DTO schemas.
3. Identify disallowed fields and authorized audiences.
4. Check access logs **within coverage**, plus caches/CDNs/exports.
5. Assess whether logs captured raw request/response values.
6. Roll out safe projections/authorization and verify.
7. Handle copies/notifications under security/privacy policies.

Never export all learner profiles to an Excel sheet for investigation when metadata and protected case queries suffice.

### 32.4. Broker/topic exposure

Audit topic ACLs, consumer groups, historical offsets, DLQs, mirrors/replication, Connect sinks, schema versions, broker keys/headers, and retained copies. Never consider a producer hotfix sufficient while legacy events persist long-term or were replayed.

### 32.5. Decision vs effect

A `PROJECTION_POLICY_DENIED` event indicates the policy blocked that request; it does not prove all alternate paths were blocked. A `BROKER_PUBLISHED` event does not prove consumers received or read it. Report findings by exact semantics and known gaps.

### 32.6. Unknown evidence

If gateway logs were sampled or topic retention expired, mark uncheckable history `UNKNOWN_COVERAGE`. Never state "nobody downloaded it" simply because logs are absent during gaps.

### 32.7. Detecting secondary exposure

A raw field can sit in:

- APM/tracing spans.
- Browser/mobile caches.
- API gateway/reverse proxy logs.
- Message DLQs, event replay files.
- BI exports, CSV attachments.
- Dev/test copies and CI artifacts.
- Provider/vendor logs.

Each copy has a distinct owner, permissions, retention, and disposal evidence. An app-level "delete event" button does not erase all of them.

### 32.8. Postmortem

Outcomes should improve:

- Versioned field contracts.
- Explicit DTO/event mappers.
- DB/source projections.
- Policy-aware object/field authz.
- Serializer/body/header/key validation.
- CI schema diffs and synthetic canaries.
- Topic audience and retention reviews.
- Incident/restore/delete lineage.

Never accept "added `@JsonIgnore`" as proof of a complete fix while GraphQL, CSV, Kafka, or cached legacy responses remain.

## 33. Common mistakes and anti-patterns

| Misconception | Why wrong | Solution |
| --- | --- | --- |
| "UI hides it so it's not sent." | Network responses can still carry raw fields | Backend DTO/output projection |
| "Serialize JPA entities for speed." | New fields/lazy relations can leak | Purpose-specific DTOs |
| "`@JsonIgnore` protects the whole system." | Covers only one serialization context | DB/API/broker tests + authz |
| "Authentication alone suffices." | Object/property/tenant permissions differ | Verified resource and field authz |
| "User can view record so can view all fields." | Field sensitivity/purpose differs | Property-level decisions |
| "Client `role=ADMIN` is valid if JSON parses." | Mass assignment | Input DTOs and transition authz |
| "`FieldMask` is permission." | Client controls selection | Server-approved paths |
| "GraphQL selection set is authorization." | Callers pick fields arbitrarily | Resolver-level authz |
| "Renaming GraphQL alias protects the field." | Aliases don't change underlying fields | Identity-based field policies |
| "Hiding introspection suffices." | Resolvers remain callable | Field/resource enforcement |
| "Protobuf binary is private." | Codecs are not encryption/access control | Classification + mTLS/IAM |
| "Unknown protobuf fields are definitely dropped." | Runtime forwarding semantics differ | Test actual parsing/re-serialization |
| "Adding optional fields is non-breaking." | Can be privacy-breaking | Audience/field security reviews |
| "`SELECT *` affects only performance." | Reads/copies unnecessary fields | Explicit projections |
| "3-field DTO means DB doesn't read PII." | ORM eager loads/joins/logs | Inspect generated SQL |
| "`COUNT(*)` returns all columns." | Counts rows, unlike wildcard `SELECT` | Understand SQL semantics |
| "Row-level permission hides phone automatically." | RLS filters rows, not fields | Column/DTO restrictions |
| "An opaque ID is anonymous." | IDs are linkable and mapped | Purpose/classification controls |
| "Hashed email can be public." | Dictionary/cross-release joins | Pseudonym risk review |
| "Masked email = no longer personal data." | Domain/initials/context remain | Risk and audience assessment |
| "Aggregates are always safe." | Small cells/differencing | Disclosure controls |
| "Source events send full entities to save calls." | Brokers/consumers get excess PII | Minimal domain events |
| "Consumer dropping fields protects data." | Payload already hit broker/consumer | Publisher projection first |
| "Kafka keys/headers aren't payload." | Metadata leaks PII too | Header/key allowlists |
| "Internal topics are open to everyone." | Consumer groups/replicas/vendors | Least privilege/topic segmentation |
| "Schema registry compatible = privacy safe." | Wire vs privacy compatibility differ | Separate privacy reviews |
| "Broker ack means learner received notification." | Ack only confirms broker | Separate delivery outcomes |
| "Outbox guarantees exactly-once everywhere." | Retries/consumer failures happen | Idempotent effects/reconciliation |
| "Deleting new messages cleans old topics." | Retained history/DLQs/mirrors remain | Lifecycle inventory and disposition |
| "Keeping full payloads in DLQs aids debugging." | Spawns sensitive data copies | Restricted quarantine/minimal errors |
| "Logging full events provides full audit." | Secrets/PII enter telemetry | Safe references, reason codes |
| "Tracing baggage may hold emails." | Propagates across services | Opaque correlation refs |
| "Rate limits block all differencing." | Query combinations still infer | Disclosure policies/budgets where applicable |
| "Signed URLs are mere metadata." | Can be bearer capabilities | Treat as secret-like access paths |
| "Email in topic names doesn't matter." | Broker metadata/monitoring is readable | Non-PII routing labels |
| "Zero events means zero incidents." | Coverage/sampling/outage gaps | Unknown state + reconciliation |
| "One JSON serializer test covers the API." | XML/CSV/gRPC/webhooks differ | Multi-representation tests |
| "v2 approval covers all v3." | Field/schema drift | Version-bound approvals |
| "Retention done when DB row deleted." | Outboxes/topics/backups/replays remain | Per-target deletion verification |
| "Staging is synthetic because named fake." | May still copy production values | Independently generated fixtures |
| "Full recipient profile needed to send one email." | Can use scoped late lookups | Purpose-bound enrichment |
| "Feature vectors lack names so are public." | Embeddings/risk predictions linkable | Derived data classification |
| "Security approval means app enforces it." | Policy docs ≠ runtime | Actual-output/permission tests |
| "100% coverage because controllers scanned." | GraphQL/brokers/legacy remain | Inventory all egress surfaces |

## 34. Frequently asked questions

**Q1. What is field projection?** Selecting and governing fields for a defined purpose/actor/audience across read, processing, API, and messaging boundaries. It requires classification, authorization, and output verification.

**Q2. Is field projection the same as masking?** No. Projection omits unneeded fields; masking transforms values while still sending partial information. When purpose doesn't need a field, omitting beats masking.

**Q3. Is writing explicit `SELECT` columns enough?** No. SQL cuts source columns, yet row/property authorization, output DTOs, serialization, logs, caches, and other API paths remain required.

**Q4. Is `@JsonIgnore` enough to protect an entity?** No. It depends on serializers/paths and does not prevent DB reads, logging, GraphQL, CSV, or broker routes. Use typed DTOs/contracts and tests.

**Q5. Can REST clients choose fields dynamically?** Yes, if the server enforces allowlists/permissions per field/resource/purpose. Never build SQL identifiers or property access directly from arbitrary inputs.

**Q6. Does field selection replace authentication/authorization?** No. A few-field response belonging to someone else still violates object access; actors need proper resource/tenant/field rights.

**Q7. Do API requests also need projection?** Yes. Avoid accepting whole entities/unknown properties to stop mass assignment on `role`/`tenant`/`verified`/`hold` fields.

**Q8. How should unknown JSON fields be handled?** Per contract: reject or handle safely, especially for high-risk data. Never silently bind onto internal entities or auto-re-emit.

**Q9. Do GraphQL selection sets make data safe?** No. Callers choose arbitrarily; every field/resolver and object still needs authz, including fragments/aliases/nested queries.

**Q10. Does disabling GraphQL introspection replace authz?** No. Hiding schemas does not stop unprotected resolvers from being called.

**Q11. Is Protobuf `FieldMask` an access permission?** No. It only describes requested/updated fields; servers must allowlist and enforce property authorization.

**Q12. Do Protobuf unknown fields vanish?** Depends on runtime/parse/re-serialization—never assume so. Test actual forwarding and schema evolution behavior.

**Q13. Can an optional event field be privacy-breaking?** Yes. Old parsers might not break, yet new/old subscribers may receive unapproved sensitive fields.

**Q14. Why should publishers project payloads before the broker?** Because brokers, retries, DLQs, mirrors, and all subscribers can persist whole messages; consumer stripping happens too late.

**Q15. How do domain events differ from CDC?** Domain events reflect business semantics with intentional fields; CDC reflects DB changes and can hold raw before/after rows/metadata. CDC needs restricted channels and field reviews.

**Q16. Can whole entities be used as Kafka events?** Maybe in closed, strictly controlled contexts, yet by default it breeds coupling and overexposure. For personal data/integration audiences, purpose-specific minimal contracts are safer and easier to review.

**Q17. Can message keys be sensitive data?** Yes. Emails/IDs in keys expose data in logs, compaction, routing, and downstream; keys require classification.

**Q18. Can message headers carry access tokens?** Avoid placing bearer/refresh tokens, signed URLs, and raw PII in event metadata; restrict/audit secrets across middleware.

**Q19. What if a consumer needs email to send notifications?** Use a purpose-specific contact event or scoped recipient lookup at the notification boundary, avoiding broadcasting email to all subscribers.

**Q20. Does outbox guarantee exactly-once delivery?** Not automatically. It closes gaps between DB commits and publishes within one transaction; publishers can retry, so consumers must be idempotent.

**Q21. Is a broker ack confirmation of delivery?** No. An ack covers one stage, distinct from consumer commits, email provider acceptance, or recipient reads.

**Q22. Can DLQs contain PII?** Yes, if raw rejected messages are retained. Require ACLs, retention, encryption/quarantine, and safe diagnostic metadata.

**Q23. Why avoid logging entire payloads on errors?** It spawns PII/secret copies in logs/observability/tickets under different permissions/retention. Use `reasonCodes` and protected evidence refs.

**Q24. Does projection make hashed learner IDs anonymous?** No. Stable digests remain linkable, dictionary-guessable, or joinable against other sources; conduct privacy risk reviews.

**Q25. Can aggregate counts reveal individuals?** Yes, via small groups, filter overlaps, and release differencing. Apply disclosure controls per purpose/audience.

**Q26. Can allowed output fields still let callers filter on forbidden fields?** Filters/sorts/aggregates can infer data through counts/latency; govern fields in predicates, not only `SELECT` outputs.

**Q27. Why does JPA still read many columns despite a small-field projection?** Eager ORM relations, entity hydration, or joins; check generated SQL and source-level least privilege.

**Q28. Does RLS replace field projection?** No. RLS governs rows; field projection/column grants/DTOs govern attributes.

**Q29. What must API response caches consider?** Identity/tenant/resource/policy scopes in keys and TTLs, private cache headers, and invalidation/revocation. Misconfigured caches can serve another user's response.

**Q30. Are signed file URLs ordinary fields?** No. They can act as bearer capabilities opening documents; issue only with authority, scope, and TTL, keeping raw URLs out of logs/events.

**Q31. Does removing a field in schema v3 delete data in v1?** No. Retained topics/DLQs/backups/legacy clients still hold history; manage lifecycles and migrations.

**Q32. Is deletion complete once a deletion event fires?** No. Track execution, per-target acks, postcondition verification, and remaining copies/holds.

**Q33. Can GraphQL errors leak data?** Yes, if exceptions/extensions echo raw values or nested resolver payloads; error contracts also need minimization.

**Q34. Does a multi-tenant Kafka shared topic isolate tenants?** Not automatically. Consumers with normal topic reads can see multiple tenants; apply ACLs/segmentation/enforcement appropriately.

**Q35. What must be reviewed when adding a new consumer?** Purpose, field necessity, classification, audience/topic ACLs, retention, historical event versions, and vendors/subprocessors if any.

**Q36. What audit metadata is needed?** Event/API ref, actor/tenant/resource (opaque, scoped), action, purpose, contract/policy version, decision/outcome/time—never raw payloads.

**Q37. Why bind content/schema versions?** So v2 approvals do not authorize v3 artifacts/schemas carrying new fields or different recipients.

**Q38. What if schema validators fail to execute?** Never assume payloads are clean; apply `UNKNOWN`/`REVIEW_REQUIRED`, quarantine, or deny/defer egress per risk, and report coverage.

**Q39. Does field projection solve all privacy risks?** No. Still inspect QIs, small groups, model outputs, authz, retention, vendor copies, and logging.

**Q40. When is a re-review required?** Whenever source fields, schemas, audiences, purposes, producers/consumers, topic ACLs, serialization, model outputs, retention, or threat models change.

**Q41. Can one shared event serve all purposes?** Technically yes, yet it risks over-disclosure; evaluate audiences/purposes first and consider splitting minimal integration events/channels.

**Q42. Why is replay risky?** New consumers may read old events carrying PII or rebuild deleted data; require version-aware replay and deletion reconciliation.

**Q43. Is field projection needed on request headers too?** Yes, as metadata minimization/allowlists and logging/forwarding policies—not limited to JSON bodies.

**Q44. Does "100% tests pass" prove zero leaks?** Only across the tested routes/versions/tenants/serializers and coverage; unknown legacy paths still need review.

**Q45. What is the single best way to start?** Identify the use case/recipient and required fields, build typed DTOs/minimal events, verify authz and actual outputs, then protect copies and test every entrypoint.

## 35. Applied exercises

Assume a learning system with Spring Boot REST/GraphQL/gRPC, PostgreSQL, Kafka, a notification worker, data warehouse, BI portal, internal RAG, and partner webhooks. Sources hold `learner_profile`, `assessment_result`, `support_ticket`, `learning_completion`, and `certificate_artifact`. Use **synthetic data and authorized environments only** when practicing.

### 35.1. Concepts and field contracts

1. Distinguish source SQL projection, DTO projection, serializer projection, and consumer projection.
2. Explain why frontend field hiding does not reduce HTTP response bytes.
3. Compare projection, masking, redaction, tokenization, and aggregation.
4. Design a role–purpose–field matrix for learner, instructor, support, and partner.
5. Classify email, guardian phone, score, auth token, and dropout risk.
6. Design a `LearnerSelfSummaryV2` contract omitting raw contacts.
7. Identify required dependencies usable inside restricted compute without being emitted.
8. Propose behavior when a source adds an unclassified field.
9. Distinguish input allowlists from output field allowlists.
10. Explain why field contracts need schema versions and review authority.
11. Describe a case where a field `PUBLIC` in one artifact must not be public in another.
12. Write a JSON Schema with `additionalProperties:false` for a minimal event.
13. Identify semantics impossible to verify with JSON Schema alone.
14. Map field lineage from DB email to the contact notification boundary.
15. Write policy pseudocode evaluating actor/resource/field/purpose/audience.

### 35.2. REST/Spring Boot/SQL

16. Write a response DTO returning only `displayName`, `accountStatus`, `emailNotificationsEnabled`.
17. Write a `PATCH preferences` request DTO omitting `role`/`tenantRef`.
18. Use synthetic JSON to test `role=ADMIN` mass assignment.
19. Write a `SELECT` query fetching only required columns for learner summary.
20. Compare SQL query projection and JPA entity hydration.
21. Use Spring Data projection/constructor expressions and inspect generated SQL.
22. Design server-side verified tenant/actor lookup without trusting query parameters.
23. Test Learner A cannot read Learner B even when the API returns only two fields.
24. Test Instructor C-07 cannot read grades for course C-09.
25. Explain why `COUNT(DISTINCT learner_ref)` may require IDs inside restricted compute.
26. Test CSV/JSON/XML outputs do not auto-add columns from serializers.
27. Test API errors/exceptions do not echo email or signed URLs.
28. Design filter/sort allowlists preventing private score inference.
29. Design cache keys incorporating tenant/resource/authorization scope.
30. Describe when a streaming response must be re-authorized.

### 35.3. GraphQL and gRPC

31. Design a GraphQL schema with a learner-self view separate from internal profiles.
32. Attempt querying sensitive `guardianPhone` using aliases/fragments.
33. Verify field-level resolvers and object-level access for nested relations.
34. Reproduce a synthetic DataLoader cross-tenant cache bug; write a negative test.
35. Design complexity/depth controls and explain why they do not replace authz.
36. Write minimal Protobuf `LearnerSummaryRequest`/`Response`.
37. Submit a client `FieldMask` requesting `verificationDocumentRef` and test denial.
38. Investigate/explain unknown-field limits when forwarding Protobuf messages.
39. Explain how an additive protobuf field can be wire-compatible yet privacy-breaking.
40. Verify gRPC metadata/trailers store no raw tokens/PII.

### 35.4. Producers, outboxes, brokers, and consumers

41. Refactor full `LearnerUpdated` snapshots into minimal `LearnerStatusChangedV2`.
42. Analyze consumer needs: notification, search, analytics, and audit.
43. Design an event envelope holding `eventId`/`schemaVersion`/purpose/classification safe refs.
4. Explain why Kafka message keys are a surface requiring minimization.
45. Design an event header allowlist stripping tokens/signed URLs.
46. Write an outbox table schema holding minimal JSON event payloads.
47. Describe committing business state + outbox in a single transaction.
48. Simulate publisher crash after broker ack before marking published; prove idempotency.
49. Design idempotent consumer effects by `eventId`/aggregate version.
50. Distinguish `PUBLISHED`, `CONSUMED`, `APPLIED`, and `DELIVERED`.
51. Explain why a consumer enrichment API must not return full profiles.
52. Design topic ACLs and audience reviews for new subscribers.
53. Describe evolving event schemas v1→v2 without re-emitting raw emails to all consumers.
54. Design compatibility testing for JSON Schema/Avro/Protobuf incorporating privacy reviews.
55. Test legacy event unknown fields when consumers republish outgoing messages.

### 35.5. CDC, DLQs, and lifecycle

56. Design CDC output filters avoiding full before/after profiles.
57. Compare internal CDC topics and external domain integration events.
58. Explain why Debezium-style snapshots need separate schema field reviews.
59. Test source adds `guardianPhone` without projectors auto-emitting it to partner topics.
60. Design DLQs with safe error fields and protected quarantine references.
61. Test serializer exceptions do not print whole raw events.
62. Verify APM/traces carry no full request/message payloads.
63. Describe why deletion events must not hold the deleted user's full data.
64. Design consumer replays that never resurrect deleted subjects post-restore.
65. Inventory data across caches, broker logs, DLQs, BI exports, vendors, and backups.
66. Distinguish revoking signed URLs from physical deletion of offline copies.
67. Design distinct retention for status-event topics vs support-case events.
68. Build an incident response plan when full entities hit multiple subscribers.
69. Build a negative test verifying Consumer B receives no Tenant A private events.
70. Design safe event audits logging `contractRef`/decision/outcome instead of raw payloads.

### 35.6. Integrated mini-lab

A suggested sequence:

1. Create synthetic tenants A/B and learners A1/B1.
2. Build a full JPA entity with fake sensitive fields.
3. Write `LearnerSelfSummaryResponse` and `UpdatePreferenceRequest` DTOs.
4. Write scoped Spring Data queries/projections and authorization checks.
5. Test GET A succeeds, GET B denied, PATCH role rejected.
6. Inspect actual JSON responses and SQL statements in a test environment.
7. Write event contract `LearnerStatusChangedV2` with a field allowlist.
8. Perform business update + outbox insert in one DB transaction.
9. Simulate publisher retrying twice; consumer applies state transition once.
10. Attempt including email in payload/key/headers; event validator must reject.
11. Simulate DLQ with a synthetic invalid event; logs record only reason/path/ref.
12. Add `guardianPhone` to the entity; regression tests keep it out of REST/events.
13. Simulate a partner webhook requesting grades, scores, and signed URLs; deny/re-scope.
14. Simulate deleting Learner A; replay old events and verify deleted data does not return.
15. Write a test coverage report across routes/event versions/tenants, marking `UNKNOWN` where untested.

### 35.7. Acceptance criteria

An implementation passes when **data emission points are governed by purpose and audience**, identity/resource/field authorization comes from trusted context, source queries/DTOs/events hold no excess fields, headers/keys/errors leak no secrets, schema evolution and old events are reviewed, outboxes/consumers handle failures/idempotency properly, retention/deletion propagate, negative/positive tests check actual outputs, and all conclusions are bounded by coverage.

## 36. Field projection implementation checklist

### A. Purpose, inventory, and field classification

- [ ] Identified API/event consumers, purposes, data owners, and audiences.
- [ ] Inventoried REST, GraphQL, gRPC, SSE/streaming, webhooks, and batch exports.
- [ ] Inventoried domain events, CDC topics, DLQs, brokers, mirrors, and replay stores.
- [ ] Labeled `PII_DIRECT`, `PII_QUASI`, academic records, secrets, and derived attributes.
- [ ] Inspected fields across bodies, URLs, queries, headers, broker keys, and metadata.
- [ ] Examined free text, nested JSON/arrays, attachments, and reference links.
- [ ] Defined required vs unnecessary fields per purpose.
- [ ] Established unknown-classification fallback and review owners.
- [ ] Defined versioned contracts and retention/data lineage.
- [ ] Never automatically treated masked/hashed/embedded values as `PUBLIC`.

### B. API inputs, object/property authorization

- [ ] Request DTOs do not bind whole entities or accept privileged fields.
- [ ] Unknown fields are rejected/handled per approved contract, preventing mass assignment.
- [ ] Authenticated actor/tenant derive from verified server contexts.
- [ ] Object ownership/assignment/tenant checks execute before responses.
- [ ] Field/property permissions are evaluated after object scope.
- [ ] Roles, purposes, actions, audiences, and policy versions are trusted inputs.
- [ ] Filter/sort/grouping/count metadata cannot infer unauthorized private attributes.
- [ ] REST error responses never echo raw inputs/SQL/headers.
- [ ] Cache keys/TTLs/headers differentiate actor/tenant/policy.
- [ ] GraphQL aliases/fragments/nested resolvers enforce field/resource authorization.
- [ ] gRPC `FieldMask` is treated only as request intent, not permission.
- [ ] Streaming responses have policies for mid-stream authorization changes.

### C. Source queries, DTOs, and serialization

- [ ] SQL/JPA reads only fields strictly needed when aligned with business semantics.
- [ ] Source dependencies remain inside restricted compute without auto-export.
- [ ] Never return JPA entities/full domain objects in public/partner APIs.
- [ ] Explicit typed DTOs/constructors/mappers enforce field allowlists.
- [ ] Actual SQL/joins/ORM fetch behaviors are verified in tests.
- [ ] Never rely solely on `@JsonIgnore`/`@JsonView` as security controls.
- [ ] Never auto-add properties from arbitrary maps/serializers.
- [ ] JSON/CSV/XML/gRPC outputs all match approved contracts.
- [ ] New fields/schema versions cannot ship under old approvals.
- [ ] Errors/exceptions/`toString`/tracing hold no raw sensitive values.
- [ ] Attachments/URLs/references enforce effective resource authorization separately.

### D. Producers, brokers, and consumers

- [ ] Publishers use minimal domain/integration events, never full rows/entities.
- [ ] Event schemas clearly state type/version/owner/purpose/audience.
- [ ] Payloads, message keys, headers, and routing metadata all undergo field checks.
- [ ] Topic/consumer ACLs follow classification and audience, never "all internal."
- [ ] Reviews cover new subscribers, old event history, and vendor connectors.
- [ ] CDC before/after images are evaluated and filtered at the proper boundary.
- [ ] Outbox payloads are minimal and same-transaction guarantees are tested where applicable.
- [ ] Idempotency handles retries/at-least-once deliveries.
- [ ] Broker acks are never confused with final business delivery/recipient reads.
- [ ] Consumer enrichment calls only purpose-scoped APIs, never full profiles.
- [ ] DLQs/quarantine are classified, permission-restricted, and retention-bound.
- [ ] Re-drives/replays never forward unapproved legacy fields.
- [ ] Schema evolution across Avro/JSON Schema/Proto includes privacy compatibility reviews.

### E. Minimization, retention, and deletion

- [ ] No emails/phones/tokens/signed URLs in logs, baggage, or broker keys/headers.
- [ ] Masking/redaction used only when a field is genuinely needed; otherwise omit.
- [ ] Tokens/HMACs/opaque IDs still evaluated for linkability.
- [ ] Aggregates checked for small cohorts and cross-release differences.
- [ ] Free text/raw documents kept out of unneeded events.
- [ ] Raw DBs, caches, outboxes, topics, DLQs, warehouses, and exports carry separate retention.
- [ ] External recipients have approved purposes, contracts, and disposition scopes.
- [ ] Deletion requests carry minimal refs, never the full data slated for deletion.
- [ ] Consumers/restores/replays coordinate with deletion ledgers/tombstones.
- [ ] Revocation limits with offline copies/backups are explicitly understood.
- [ ] Incident evidence has permissions/TTLs without multiplying raw PII.

### F. Tests, monitoring, and operations

- [ ] Unit tests verify DTOs/schemas/field allowlists, nested and unknown paths.
- [ ] Integration tests verify source queries + actual serialized wire bytes.
- [ ] Negative tests cover mass assignment and unauthorized object/property access.
- [ ] Negative tests cover cross-tenant API, GraphQL, and subscriber paths.
- [ ] Positive tests cover legitimate learner/instructor/support/partner flows.
- [ ] Tests cover GraphQL aliases/fragments/nested resolvers and gRPC `FieldMask`.
- [ ] Tests cover topic keys/headers, CDC, legacy schemas, and new consumer subscriptions.
- [ ] Tests cover outbox rollback/publisher crashes/idempotent duplicate deliveries.
- [ ] Tests verify DLQs/exceptions/trace logs hold no full raw payloads.
- [ ] Tests cover signed URLs/attachment links and response caching.
- [ ] Tests cover v2→v3 schema drift and version-bound release approvals.
- [ ] Tests cover deletion/retention, replays, and backup restore reconciliation.
- [ ] Coverage tracks all inventoried endpoints/events, not merely REST.
- [ ] Reports flag `UNKNOWN_COVERAGE` when source/runtime is unobservable.
- [ ] Incident runbooks exist for excess exposure via APIs/topics/DLQs.
- [ ] Final reports state **exact routes/event versions, principals/tenants, conditions, and limitations**.

## 37. Remember

**Field projection in APIs and messaging is the decision to emit or process only strictly necessary, authorized fields at the right place under the right data contract version.** It reduces overcollection and excessive data exposure, yet does not replace authentication, row/object/property authorization, data classification, masking where needed, encryption, retention, or deletion.

For the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the workflow is **inventory fields and API/message boundaries → classify and define purposes/audiences → design versioned output/request/event contracts → enforce trusted actor/resource/tenant/field authorization → implement query projections/typed DTOs/producer-side minimal events → inspect bodies, nested content, headers/keys, attachments, and actual wire bytes → protect outboxes/brokers/consumers/DLQs/logs → check schema drift and historical replays → apply retention/deletion/restore across copies → test, audit, and re-review whenever use cases or data flows change**.

Three key takeaways:

1. **UI field hiding does not mean HTTP skipped sending; consumer field dropping does not mean the broker never received it.** Projection must occur before data crosses a trust boundary.
2. **Schema compatibility does not equal privacy compatibility.** A new field may keep parsers happy while breaking privacy; a three-field output can still return the wrong row/tenant.
3. **Minimization requires enforcement evidence.** Source queries, serializers, broker payloads, topic metadata, errors, old versions, caches, and downstream copies must all be verified within scope; unobservable areas must be marked `UNKNOWN`.

**Guiding references:** OWASP API Security Top 10 (especially object/property authorization and excessive data exposure), OWASP Authorization/Logging/Data Protection Cheat Sheets; Spring Boot, Spring Security, Spring Data JPA/Jackson; REST/OpenAPI, GraphQL, gRPC/Protocol Buffers, JSON Schema, Apache Kafka/Avro/AMQP, transactional outbox, and database/CDC connectors; NIST Privacy Framework and data minimization/classification guidance. All SQL, Java, JSON, YAML, Proto, GraphQL, Mermaid, synthetic IDs, and policies herein **are educational examples only**, not production-ready code, compliance proof, or legal advice. Verify runtime versions, connector semantics, security boundaries, and applicable laws/contracts before deployment.
