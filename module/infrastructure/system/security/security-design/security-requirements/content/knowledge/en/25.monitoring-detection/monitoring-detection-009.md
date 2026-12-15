# Correlating across events

## 1. From isolated events to a hypothesis needing investigation

A system records a privilege change, a successful authentication, and a data export across three separate services. Each event alone may be legitimate. When tied to the same principal, exact tenant, and a short timeframe, they can form a signal warranting review.

**Event correlation** is the process of linking events under a contract of identities, relationships, timing, and semantics to recognize behavioral patterns or reconstruct context.

Correlation does not prove causation, operator intent, or that an incident occurred. It produces an output with evidence and bounds that authorized people or systems can verify further.

In the Monitoring and Detection chapter, requirements must answer: which events link, by which keys, in which windows, trusting which sources, how missing data is handled, and what evidence supports alerts.

After this lesson, learners will be able to:

- Distinguish identifier links, entity relationships, and temporal correlation.
- Select join keys matching principal roles and tenant scopes.
- Specify event time, deduplication, late data, and state bounds.
- Avoid turning missing data or one matching attribute into certain conclusions.
- Translate detection patterns into traceable requirements, architectures, and test criteria.

## 2. Common forms of correlation

| Link form | Example | Appropriate conclusion level |
|---|---|---|
| Same business object | Requested, materialized, and delivery milestones of one export ID | Observations belonging to the same lifecycle per ID contract |
| Same execution flow | Service spans or events sharing a trusted trace ID | Same instrumented flow; not necessarily the same security decision |
| Same mapped principal | Privilege change and action of one principal within a tenant | Relates to the same entity under verified mappings |
| Same time window | Export near a privilege change | Temporally related within known clock precision |
| Explicit origin reference | Job spawned by request or event with parent reference | Source-declared link verified under contract |
| Shared weak attribute | Same IP, device group, or user agent | Shared context; insufficient to equate identities |

Do not assign equal confidence to all forms. Two users sharing a network address may be unrelated; two requests carrying the same stolen token also do not prove the same human is acting.

Explicit references carry value when producers and generation rules are trusted. A caller setting its own `correlationId` does not turn events bearing that value into a trustworthy chain.

### 2.1. Correlation IDs are not credentials

Correlation IDs aid reconciliation; they do not grant permissions to read logs, download artifacts, or execute actions. Never use session cookies, access tokens, or signed URLs as correlation keys.

If client-supplied IDs are retained, treat them as untrusted data with separate bounds and semantics. Trusted components must generate or establish IDs used for internal security relationships.

## 3. Normalizing semantics before joining

### 3.1. Identical event names do not mean identical semantics

One service logs `login_success` when a password passes; another logs it only when full MFA completes. Joining both under one label can fabricate invalid authentication chains.

Similarly, `export_success` might mean job accepted, file created, or data sent. Rules must use the exact state required rather than convenient string names.

Each event type needs:

- The fact it represents and its point of origin.
- The producer or boundary authoritative for that fact.
- Principal roles and impacted targets.
- Outcome, timing, and measurement semantics.
- Schema version and interpretation rules when schemas change.

### 3.2. Normalization must not invent data

Multiple sources can map to a common schema, but provenance must remain traceable to original sources and semantics. Missing fields must not be filled with plausible-looking values just to satisfy schemas.

For example, missing tenant does not mean global tenant; unknown outcome does not mean success; missing subject does not mean default admin service.

Inferred fields should carry distinct sources and statuses. Never mix producer-verified facts with detector-predicted values and present everything as equal truth.

### 3.3. Privilege-change event example

```json
{
  "schemaVersion": 1,
  "eventType": "PRIVILEGE_GRANTED",
  "sourceRef": "identity-admin-service",
  "eventId": "02fd8b19-bd5f-4074-bf71-7e99772e77cd",
  "tenantRef": "tenant-fixture-A",
  "actorRef": "administrator-fixture-3",
  "targetSubjectRef": "subject-fixture-17",
  "resourceScopeRef": "customer-data-scope",
  "outcome": "SUCCEEDED",
  "effectiveAt": "2026-11-27T07:00:00Z",
  "occurredAt": "2026-11-27T07:00:00Z",
  "policyRevision": "access-policy-r11"
}
```

All values are synthetic. `actorRef` is who granted the privilege; `targetSubjectRef` is who received it. A rule searching for subsequent actions by the privilege recipient must join `targetSubjectRef` to the action's initiator—never `actorRef` to initiator.

## 4. Choosing exact keys and entity roles

### 4.1. Do not use one generic user field for every meaning

| Role | Meaning | Typical join mistake |
|---|---|---|
| Actor | Principal performing the action | Confused with whose privileges changed |
| Target subject | Account being acted upon | Should not replace the executing principal of all steps |
| Initiator | Principal initiating a request or job | Lost when workers run under a service account |
| Executor | Technical executing principal | Collapses all users into one worker |
| Effective subject | Principal whose permissions apply in delegation | Obscures true initiator in impersonation flows |

Rules must state explicit field relationships. "Join by user ID" is underspecified if sources use "user" for different roles.

### 4.2. Identifiers need namespaces and scopes

A subject ID unique only within one tenant or issuer must not be joined globally as a raw string. Combine tenant, namespace, and normalized identifiers as needed.

If the system maps to internal principals, mappings must be verified with stable semantics. Never treat two matching emails from untrusted sources as the same account.

Aliases, renames, and account links can change over time. Historical correlation needs mappings active at the relevant time or appropriate stable references—not merely looking up current names to reinterpret the past.

### 4.3. Different ID types serve different scopes

| ID | Appropriate linkage scope |
|---|---|
| Event ID | One logical event within a locked source namespace |
| Request ID | One request or processing turn per system contract |
| Trace ID | Instrumentation flow, potentially spanning services |
| Authentication ID | One identity acceptance per state machine |
| Session reference | One session by non-authenticating reference |
| Job or operation ID | Lifecycle of a job or business operation |
| Export ID | Stages of one logical export |

Two events sharing a request ID are not necessarily the same event and must not be deduplicated into one. Conversely, an asynchronous job may relate to an original request long after that request returned.

## 5. Writing an implementable correlation pattern

### 5.1. Illustrative scenario

| Source timestamp | Event | Related roles |
|---|---|---|
| 07:00 | Privilege granted successfully | Actor is admin, target is U17 in tenant A |
| 07:03 | Authentication accepted by app | Principal is U17 in tenant A |
| 07:08 | Export artifact materialized | Initiator is U17, executor is report worker, tenant A |

This pattern can emit a candidate alert: "export near privilege grant." Authentication events can serve as enrichment if linkage holds, yet do not prove the export used that exact session merely because subject and timestamps align.

Linking to a specific session or authentication requires appropriate references and trusted context propagation. If only nearby candidates exist, keep conclusion level as candidate.

### 5.2. Illustrative rule contract

```text
Purpose:
  Find sensitive data exports near a privilege change involving the same subject.

Event A:
  Privilege granted and active per authoritative source.

Event B:
  Export artifact materialized, not merely job accepted.

Join key:
  A.targetSubject = B.initiator within the same tenant and normalized namespace.

Scope:
  Resource or privilege groups within the set the rule cares about.

Fixture timing:
  B.occurredAt falls within [A.effectiveAt, A.effectiveAt + 15 minutes],
  inclusive on both bounds under this example's contract.

Result:
  Candidate alert with references A, B, rule revision, and evidence quality.
```

Fifteen minutes is a fixture value, not a universal threshold for every product. Test before-boundary, on-boundary, and out-of-bounds cases against actual rules.

Equal timestamps fall within this example's window yet do not prove the privilege change truly preceded the export. If goals require strict ordering, need sufficient resolution, precision, or state relationships; never rely on sorting two timestamp strings.

### 5.3. Proximity in time does not prove the new privilege caused the export

The subject may already have held export permissions from another source. A recent change might be unrelated to the exported data.

Stronger conclusions require evidence of authorization decisions, permission scopes, and the exact policy version used. Even when linking that decision, malicious intent remains a separate investigative question.

Alert titles must reflect evidence levels, avoiding turning "temporally near per rule" into "abused newly granted privileges."

## 6. Timing, late data, and window closure

### 6.1. Separating time types

- `occurredAt`: event time per source contract.
- `effectiveAt`: time when a change took effect, if different from record time.
- `observedAt` or `ingestedAt`: time received by the observability layer or collector.

An event occurring earlier but arriving later must not be dropped merely because detectors process network arrival order. Rules must specify event time vs. ingest time and why.

If different producers have clocks insufficiently accurate for the comparison span, require uncertain states or defined tolerance policies. Never add arbitrary margins and claim actual order is proven.

### 6.2. Watermarks are progress rules, not omniscience

In event-time processing systems, watermarks express progress used to decide when windows qualify for closure per policy.

Behaviors are still required for events arriving past bounds: update results, emit supplemental records, route to historical analysis, or record out-of-window drops per contract. Never silently drop and claim complete history.

With multiple sources, a stalled or delayed source must reflect in window quality. If advancing due to source timeout, record degraded status; never turn a disconnected source into proof of zero events.

### 6.3. Replay and backfill need explicit modes

Replays must retain original timestamps and source identifiers. Never turn new ingestion times into new behavior times.

Specify whether replays update existing incidents, emit historical alerts, or evaluate rules only. Never let a backfill blast thousands of live notifications as if everything just occurred.

State must be retained long enough for windows and defined late-data policies. If needed events were already purged, emit explicit outcomes or limits rather than asserting no link existed in complete history.

## 7. Architecture and state of a correlation engine

An illustrative pipeline:

```text
Authenticated sources
  -> validate schema, semantics, and quality
  -> normalize entities with provenance
  -> detect duplicate deliveries and ID conflicts
  -> partition by scope, maintain window state
  -> evaluate relationships and rules
  -> produce minimized evidence outputs
  -> update alerts or incidents
  -> deliver notifications and store triage feedback
```

### 7.1. Deduplication must not erase distinct events

Deduplication keys usually require source or namespace plus event ID per contract. Identical event IDs from two producers do not automatically represent the same event.

If identical source IDs carry conflicting core payloads, detect conflicts rather than silently keeping first or last. Edits from normalization versions or valid enrichments must carry separate provenance so they are not confused with altered source facts.

Never use subject ID, request ID, or timestamp alone as dedup keys across all event types.

### 7.2. Many-to-many joins need policies

One export may sit near multiple privilege changes; one privilege change may relate to multiple exports. Joining every pair and notifying per pair can explode volume and noise.

Specify whether rules retain all matching evidence, pick one relationship by concrete criteria, or group into the same incident. Never arbitrarily pick "nearest event" if it might fall outside the relevant privilege scope.

Fan-out limits, state size limits, and retention limits must emit signals when hit. Truncating candidates while still claiming full evaluation produces wrong conclusions.

### 7.3. Asynchronous context and origin references

Jobs must carry permitted references and delegated principals, not solely the new worker's trace ID. Never copy credentials into messages just for convenient correlation.

When using parent events or causation references, verify sources, link types, and scopes. Self-references, cycles, or cross-tenant links need validation behavior. A field named `causedBy` remains a claim to assess by source, not self-proving fact.

## 8. Java example: joining exact target, initiator, and tenant

This example uses Java 17+. Both event types are pre-filtered for outcomes and normalized from trusted sources. The helper evaluates one pair within a window, not a full correlation engine.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class PrivilegeExportCorrelation {
    private PrivilegeExportCorrelation() {}

    public enum EvidenceQuality {
        COMPARABLE,
        UNCERTAIN
    }

    public enum Decision {
        MATCHED,
        NOT_MATCHED,
        INDETERMINATE
    }

    // Subject reference normalized within this example's tenant scope.
    public record PrincipalRef(UUID tenantRef, UUID subjectRef) {
        public PrincipalRef {
            Objects.requireNonNull(tenantRef);
            Objects.requireNonNull(subjectRef);
        }
    }

    public record GrantEvent(PrincipalRef targetSubject, Instant effectiveAt) {
        public GrantEvent {
            Objects.requireNonNull(targetSubject);
            Objects.requireNonNull(effectiveAt);
        }
    }

    public record ExportEvent(PrincipalRef initiator, Instant occurredAt) {
        public ExportEvent {
            Objects.requireNonNull(initiator);
            Objects.requireNonNull(occurredAt);
        }
    }

    public static Decision correlate(
        GrantEvent grant,
        ExportEvent export,
        Duration maxGap,
        EvidenceQuality quality
    ) {
        Objects.requireNonNull(grant);
        Objects.requireNonNull(export);
        Objects.requireNonNull(maxGap);
        Objects.requireNonNull(quality);

        if (maxGap.isNegative() || maxGap.isZero()) {
            throw new IllegalArgumentException("INVALID_WINDOW");
        }
        if (!grant.targetSubject().equals(export.initiator())) {
            return Decision.NOT_MATCHED;
        }
        if (quality != EvidenceQuality.COMPARABLE) {
            return Decision.INDETERMINATE;
        }

        Duration gap = Duration.between(
            grant.effectiveAt(), export.occurredAt()
        );
        if (gap.isNegative() || gap.compareTo(maxGap) > 0) {
            return Decision.NOT_MATCHED;
        }
        return Decision.MATCHED;
    }
}
```

Key design choices:

- Grant's target is matched against export's initiator, not administrative actor.
- Principal references combine normalized tenant and subject.
- Window is inclusive on both bounds under this example's contract; zero gap counts as within boundary.
- Insufficient basis for comparison returns `INDETERMINATE` instead of defaulting to non-match.
- Neither IPs nor credentials are used as join keys.

`EvidenceQuality.COMPARABLE` must follow pipeline-established criteria, including time semantics and mappings. Never let clients send this flag to upgrade their own data quality.

`MATCHED` states only that the pair satisfied the helper's conditions. It does not assert new privileges were used, data was downloaded, or abuse was intended. `NOT_MATCHED` also speaks only to the checked pair and window, not that the principal is safe in all contexts.

The sample does not yet cover granular privilege scopes, event IDs, dedup, clock uncertainty, watermarks, multiple candidates, or notifications. Those must live in the external engine's contract and tests.

## 9. Missing data and absence-based patterns

### 9.1. Not found does not mean non-existent

A detector seeing no MFA events cannot conclude a user bypassed MFA. Events may fall outside collection scope, be sampled, arrive late, or use another event type.

Similarly, seeing no privilege-revocation event does not prove privileges remain active. Identify the authoritative state source and its relationship to event streams.

### 9.2. Conditions for absence-checking rules

An absence-based rule must lock down:

- Which event is expected and why it must occur.
- Whether sources, scopes, and delivery provide adequate coverage.
- Wait periods, lateness limits, and window-closing conditions.
- How to distinguish lost telemetry from business events not happening.
- Behavior when sources are unhealthy or state expires.

If those conditions are unmet, emit undetermined results or quality alerts per contract. Never turn missing data into accusatory or safe conclusions.

### 9.3. Linkage quality differs from risk level

A rock-solid link via export ID may describe routine work. A high-risk pattern joined solely by weak attributes must explicitly state its evidence bounds.

Separate match rationale, priority, and linkage quality. Never present an internal score as account-compromise probability without valid calibration supporting that interpretation.

## 10. Correlation outputs need evidence and semantics

### 10.1. Output contents

| Component | What to record |
|---|---|
| Rule | ID, revision, and purpose |
| Scope | Tenant, namespace, and permitted principal references |
| Relationship | Linked fields and relationship type |
| Event references | Sources plus event IDs or traceable references |
| Timing | Window, used timestamps, tolerances, and late data if applicable |
| Quality | Mappings, missing sources, and unproven aspects |
| Conclusion | Which pattern matched; what remains unproven |
| Handling | Owner, status, and matching runbook |

Retain evidence references sufficient for authorized re-verification. Never attach full requests, tokens, or export files to alerts just so recipients skip opening investigation tools.

### 10.2. An event sequence is not automatically one incident

Multiple rules may consume the same events. Define how candidates group into alerts or incidents, how evidence appends, and escalation conditions.

Never deduplicate all results for the same subject and hide a new action or different data scope. Nor resend the full sequence each time a duplicate event arrives.

Keep update histories, rule revisions, and suppression reasons. Skipping a new notification should not erase underlying evidence.

### 10.3. Notification is a separate stage

Correlation matched does not mean alerts were delivered or acknowledged. Require delivery states, retries, and safeguards preventing multiple incidents per logical outcome.

Replays or re-evaluations under new rule revisions need separate policies for updating incidents. Never silently rewrite old alert reasons so investigators lose track of why they originally fired.

## 11. Privacy and boundaries of linking

### 11.1. Correlation creates new behavioral information

Individual events may keep minimal metadata, yet linking them can reveal work schedules, cross-system relationships, or sensitive action sequences.

Define purpose, permitted viewers, and retention for both state and alerts. Pseudonymous references can still link back to individuals, especially when shared globally.

Never assume hashing emails creates anonymous data or reliable mappings. Guessability, semantic collisions, normalization, and lookup rights still require assessment. Prefer registry-governed references over inventing uncontrolled global keys.

### 11.2. Blocking cross-tenant links and access

Engines must enforce scope across partitions, keys, and evidence queries. Identical string subject IDs must never join across tenants unless contracts explicitly define that relationship.

If a centralized monitoring role has authority to analyze across tenants, define that permission explicitly. Without centralized authority, never widen scopes just to inflate matches.

APIs reading alerts, relationship graphs, and investigative exports require separate permission checks. Knowing an event ID or correlation ID is insufficient to fetch histories.

### 11.3. Do not put secrets in join keys or metrics

Never use tokens or session credentials as proof of "same session." Use non-authenticating references from trusted contexts.

Operational metrics should use rule IDs, error types, priorities, or statuses from controlled sets. Subjects, event IDs, and correlation IDs are unsuitable as unbounded per-series labels.

## 12. Verifiable security requirement set

These IDs are sample project specifications, not acceptance outcomes of a product.

| ID | Requirement | Evidence |
|---|---|---|
| COR-01 | Each source and event type has a contract for semantics, outcomes, timing, and authority | Schema registry and source mappings |
| COR-02 | Rules state entity roles and namespaces to link | Field relations and actor/target/initiator fixtures |
| COR-03 | Tenant scope is enforced in normalization, state, joins, and read access | Duplicate-ID and cross-tenant access tests |
| COR-04 | Keys, windows, boundaries, resource scopes, and conclusions are specified per revision | Rule registry and boundary cases |
| COR-05 | Late data, insufficient clock precision, replays, and watermarks have explicit behaviors | Timing fixtures and processing history |
| COR-06 | Deduplication uses appropriate source identifiers without merging distinct-meaning events | Repeat-delivery and event-ID conflict tests |
| COR-07 | Many-to-many joins, fan-out, and state limits never handle overflow by silent drops | Load fixtures and limit signals |
| COR-08 | Missing data and absence-based rules never fabricate certain conclusions | Source-loss, sampling, and state-expiry tests |
| COR-09 | Outputs preserve evidence references, quality, and contracted conclusion strength | Alert payload inspection and reconciliation |
| COR-10 | Notification delivery, suppression, and incident updates stay separate from rule matches | Channel failures, retries, and new developments |
| COR-11 | Events, state, alerts, and investigative exports never leak secrets or excess PII | Canaries, schema allowlists, and permission matrices |
| COR-12 | Backlogs, source health, mapping errors, and state evictions emit operational signals | Fault injection and observability data |
| COR-13 | Changing rules, mappings, or schemas defines policies for old state and re-evaluation | Revision-switch and replay tests |
| COR-14 | Acceptance binds to build, rules, mappings, sources, and coverage limits | Fixture dossiers and unverified items |

### 12.1. Detailed specification for grant-and-export correlation

```text
Scope:
  Listed privilege-grant and materialized-export events.

Semantics:
  Grant is an active effective change; export is a materialized artifact.

Join:
  Grant target subject matches export initiator within the same scope.
  Privilege and data scopes satisfy rule conditions.

Timing:
  Milestones, windows, boundaries, and comparison criteria per locked revision.

Conclusion:
  Candidate regarding export near privilege change; does not assert abuse.

Evidence:
  References to both sources, mapping revision, timing, and quality.

When basis is insufficient:
  Preserve undetermined or quality-degraded state per contract.
```

If needing to assert the newly granted privilege itself was used, add corresponding evidence types and rules. Never strengthen conclusion phrasing merely by rewriting alert titles.

## 13. Testing with synthetic event sequences

### 13.1. Illustrative test matrix

| Case | Trigger condition | Pass condition |
|---|---|---|
| TC-COR-01 | Grant target and export initiator match scope within window | Output matches exact rule with references and conclusion level |
| TC-COR-02 | Admin actor matches initiator while target differs | Does not wrongly join grantee role |
| TC-COR-03 | Identical subject ID across different tenants or namespaces | No out-of-contract link created |
| TC-COR-04 | Events before, on, and after window boundaries | Timing conditions accurate; no strict ordering inferred from equal timestamps |
| TC-COR-05 | Export arrives before grant on network while event times match | Engine handles arrival order per policy without missing valid links |
| TC-COR-06 | Events arriving past watermark or historical replay | Updates, backfills, and notifications follow contract |
| TC-COR-07 | Redelivered events, duplicate IDs across sources, or conflicting payloads | Accurate dedup and conflict signals without arbitrary merging |
| TC-COR-08 | Insufficient clock or mapping basis | Does not overclaim ordering or identity beyond evidence |
| TC-COR-09 | Multiple requests sharing IP or user agent | Not automatically equated to the same principal |
| TC-COR-10 | One export matches multiple candidate grants | Enforces locked many-to-many policy and fan-out limits |
| TC-COR-11 | Lost sources, sampling, or expired needed state | Never turns missing events into certain proof |
| TC-COR-12 | Client spoofs correlation ID, subject, or source | Self-asserted data never promoted to authoritative source |
| TC-COR-13 | Job via worker using shared service principal | Preserves initiator, executor, and delegation semantics |
| TC-COR-14 | Canaries in tokens, requests, or evidence URLs | Never emitted in prohibited state, alerts, metrics, or exports |
| TC-COR-15 | Channel failures, suppressions, and new risky developments | Retries create no false duplicates; suppressions do not hide new actionable evidence |
| TC-COR-16 | Rule/mapping revision change or state restore | Outputs preserve provenance without silently reinterpreting history |

### 13.2. Oracles must check both true links and wrong links

A test suite containing only expected `MATCHED` sequences fails to catch an engine joining all nearby events indiscriminately. Include cases sharing IP but different people, same actor but different targets, and identical subject IDs across tenants.

Conversely, an engine dropping every event creates zero wrong links yet fails its detection duty. Include positive cases with known valid sources and relationships.

Fixtures should record event IDs, sources, entity roles, timestamps, arrival order, schemas, and mapping revisions. That enables reproducibility instead of a lone alert screenshot.

### 13.3. Proving failure and quality branches actually executed

If a mapping cache still returns valid hits, turning off the registry might not have exercised the missing-mapping branch. If events stay inside allowed lateness, out-of-bounds late-event behavior remains untested.

Confirm active configs, state, watermarks, and source health in each test. Unobserved limitations must be recorded separately rather than lumped into PASS.

Real accounts or secrets are unnecessary. Use synthetic subjects, tenants, sources, and relationships; anti-leak canaries carry no real access capability.

## 14. Operations and rule changes

### 14.1. Monitoring engine visibility

Signals may include backlogs, per-source latency, unmapped events, schema conflicts, late-event volumes, evicted state, capped fan-outs, and undelivered notifications.

A rule firing zero alerts may reflect zero risky patterns, or stalled sources or changed join keys. Verify via fixtures, controlled replays, or appropriate reconciliation signals.

Never take low alert counts as proof of system safety or detector effectiveness. Evaluation requires test sets, label quality, and scope bounds.

### 14.2. Revision transitions require state plans

Changing join keys, windows, or mappings can break semantic compatibility with old state. Decide whether to migrate, isolate state by revision, run in parallel, or reset while recording gaps.

Never reuse old state without compatibility checks and let new alerts carry shifted meanings. Nor replay with new rules and overwrite old outcomes as if those rules always existed.

Re-evaluations can create new historical results with clear provenance. Notification rules, incident retention, and data TTLs must align with that choice.

### 14.3. False positives must drive justified changes

If many alerts stem from legitimate work, check which scopes, roles, schedules, or contexts are missing. Do not merely allowlist all admin accounts or widen windows arbitrarily.

Exceptions need conditions, expiration, and owners. Investigation outcomes add context without automatically marking all future activity of that subject safe.

## 15. Tracing from risk to acceptance evidence

An illustrative chain:

```text
Risk:
  Rule joins grant actor with export initiator,
  missing the grantee and blaming administrators.
    -> COR-01, COR-02, COR-03, COR-09
    -> schema separating actor, target, initiator, and executor
    -> sourced normalization with namespaces
    -> TC-COR-01, TC-COR-02, TC-COR-03, TC-COR-13
    -> logical events, mappings, and referenced correlation outputs
    -> conclusion tied to tested build, rules, and mappings
```

Acceptance dossiers need source catalogs, schemas, mappings, rule revisions, timing, lateness configs, state limits, fixtures, and per-case outcomes.

A measurable criterion might be:

> Across listed sources and rules, positive cases produce accurate links and evidence; wrong-role or wrong-scope cases are not joined; missing data and insufficient timing basis carry contracted statuses; dedup, replays, notifications, and read permissions meet policy. Unverified items are recorded separately and do not count as PASS.

This confirms system behavior within test scope; it does not prove all correlated event sequences share one root cause or that all risky behaviors are detected.

## 16. Specification practice for a multi-tenant platform

A platform has an identity service, a privilege administration service, and a report worker. Services use the `user` field with different meanings, events arrive out of order, and workers share one service account. The current detector joins by IP within 10 minutes and fires an alert "account abused new privilege" whenever privilege changes appear near exports.

Create a specification containing:

1. Semantics for each event and authoritative state sources.
2. Schemas separating actor, target, initiator, and executor alongside tenant and namespace.
3. Trusted identity mappings and handling of aliases or time-varying links.
4. Rules with join keys, scopes, timestamps, boundaries, and appropriate conclusion levels.
5. Policies for late events, clock uncertainty, watermarks, and replays.
6. Deduplication by source and event ID, plus behavior when core payloads conflict.
7. Limits on many-to-many joins, state, and signals when coverage degrades.
8. Alerts holding investigative references without carrying tokens or sensitive payloads.
9. Test cases for wrong roles, colliding IDs across tenants, shared IPs, and lost sources.
10. Plans for rule-revision transitions, acceptance, and explicit conclusion limits.

A finished dossier must show others why events were linked, which sources confirmed relationships, what timing and quality were accepted, what remains unknown, and where authorized reviewers should verify next.
