# Search audit trail

A single search operation can expose substantial data without modifying any business record. Users can iteratively alter filters, page through results, view archived data, or use counts to probe information. If only access logs are kept, the system struggles to tell how the query was scoped by permissions and what results were actually prepared for return.

Conversely, logging verbatim queries and every result can create a new sensitive data store. Search auditing must simultaneously explain access decisions and preserve tenant isolation, log read permissions, and retention purposes.

This lesson belongs to the **Search Rules** chapter of Business Logic Security. Its focus is designing structured audit trails across the entire search flow, distinguishing processing milestones, and protecting the audit data itself.

The running example searches purchase requests and approval histories in a multi-tenant system.

## 1. What must a search audit answer?

A useful trail should help establish:

1. Who actually made the call, and were they acting on behalf of someone else?
2. Which tenant, dataset, and action were evaluated?
3. What query did the caller request, and under which contract did the server interpret it?
4. What scope, visibility, and field set were actually applied?
5. Which policy or basis allowed or blocked the request?
6. At what level were results prepared, and from which read source?
7. Which server-side response milestone was reached?
8. Who read or exported the audit records and related evidence?

Every answer need not live in a single log line. Identifiers and references must reliably link the protected facts together.

### 1.1. Distinguish types of trails

| Type | Purpose |
|---|---|
| Access log | Observe requests, routes, and technical outcomes at one layer |
| Operational log | Diagnose errors, latency, or dependency issues |
| Search audit | Explain principal, scope, authorization decision, and search milestones |
| User search history | Feature allowing users to revisit queries under separate permissions and policies |
| Result evidence | Data retained to verify which results were prepared or disclosed |

A successful route log does not prove the query enforced the right tenant predicate. A line recording a hit count also does not prove the caller received each of those records.

User-facing search history in the UI is not automatically the full business audit trail. Conversely, permission to use search does not grant permission to read arbitrary queries or result evidence in the audit store.

### 1.2. Auditing does not replace search controls

Auditing helps detect an out-of-scope query, yet it never legitimizes returning unauthorized data.

The server must still authenticate callers, authorize datasets, isolate tenants, and validate filters, fields, visibility, and cursors. Never allow broad queries on the assumption that logging them provides sufficient protection.

## 2. Distinguish milestones from request to response

One search turn can pass through:

```text
receive request
    → interpret input
    → resolve authoritative scope
    → execute query
    → verify and project permitted results
    → prepare response
    → begin sending
    → complete send operation as observable by the server
```

Each milestone proves something different.

| Milestone | What is known | What is NOT yet proved |
|---|---|---|
| Request received | An invocation occurred | Input is valid or caller is authorized |
| Query authorized | A decision was made for a specific scope | Engine ran or any hits existed |
| Engine returned candidates | Candidate data was retrieved | Every candidate is permitted for disclosure |
| Response prepared | An accepted payload or result plan was formed | Client received or viewed it |
| Server finished sending | That layer observed transfer completion per contract | A human read the contents |
| Detail-open request occurred | A follow-up access action happened | The user understood or used the information |

### 2.1. Do not equate preparing results with reading data

A connection can close after preparing a response yet before sending it. A stream can send part of a response and break mid-transfer.

Audits must reflect actual observed state. Never record `DELIVERED` simply because a query method returned or a controller built a DTO.

If client acknowledgements exist, treat them as distinct signals evaluated by their source and limitations. Never treat self-reported client signals as authoritative proof or absolute certainty that a human viewed the data.

### 2.2. Illustrative event types

```text
SEARCH_ATTEMPT_RECORDED
SEARCH_AUTHORIZED
SEARCH_REJECTED
SEARCH_RESPONSE_PREPARED
SEARCH_SERVER_TRANSFER_COMPLETED
SEARCH_RESPONSE_ABORTED
SEARCH_FAILED
SEARCH_AUDIT_READ
SEARCH_AUDIT_EXPORTED
```

Not every system needs this exact list. Event names must match what is genuinely observable and avoid lumping every failure into an authorization denial.

An error after preparation differs from an input structure error. An audit-store outage differs from a query yielding zero results.

## 3. Record both the requested query and the actual scope

There are at least three representations:

| Representation | Meaning |
|---|---|
| User input | Text, filters, sorts, views, or parameters submitted |
| Interpreted query | Canonical structure understood by the application under a contract version |
| Authoritative read plan | Query combining tenant, permissions, visibility, and projection actually applied |

Never treat raw user input as proof that the engine executed the right plan.

Example:

```text
User filter:
    state = APPROVED

Effective plan:
    tenant = tenant-A
    AND (owner = U OR assignment_to_U_is_valid)
    AND deletedAt IS NULL
    AND state = APPROVED
```

Audits need safe references or representations explaining that authoritative plan. Never record just `state=APPROVED` while dropping scope context.

### 3.1. Field groups that may be needed

```text
schemaVersion
eventId
searchSessionId
searchRequestId
correlationId
authoritative tenantId
actualActorId
effectiveSubjectId
delegationRef if present
dataset and action
queryContractVersion
normalizationVersion
queryFingerprint or protectedQueryEvidenceRef
authorizationContextRef
policyVersion and appropriate scope context
effectiveView
projectionRef
sortRef and pageSize
cursorFingerprint if needed
readModelRef or snapshotRef if present
outcome and safeReasonCode
preparedResultCount if permitted to retain
resultEvidenceRef per policy
occurredAt and recordedAt
```

Not every field is mandatory in every event. Schemas should require minimal facts per milestone and dataset.

### 3.2. Identifiers do not substitute for one another

- `eventId` identifies a single event so writing and redelivery do not duplicate it.
- `searchRequestId` identifies one request or page execution under the contract.
- `searchSessionId` can group pages belonging to one search session.
- `correlationId` supports technical tracing and is not identity or authorization.
- Query fingerprints identify representations under chosen rules and do not identify the actor.

Retrying a page may carry identical criteria after data or permissions changed. Never assume identical fingerprints imply identical result sets.

### 3.3. Actor and tenant must come from authoritative sources

A role, tenant, or `userId` inside a filter may be what the caller wants to search for, not the caller's verified identity.

When a query attempts to select another tenant, audits should distinguish verified scope from requested values. Never record a self-declared tenant as if the caller held privileges there.

If an out-of-scope object or tenant has not been verified, never run broad queries just to enrich rejection logs with sensitive details.

## 4. Preserve investigative value without over-collecting data

Queries can contain names, transaction codes, addresses, bank account numbers, or secrets pasted accidentally by users.

Avoid logging verbatim queries at every layer or embedding them in every event by default.

### 4.1. Choose evidence detail by purpose

| Level | Contents | Limitations |
|---|---|---|
| Safe summary | Dataset, filter types, authorization outcome, appropriate counts | Cannot reconstruct the exact query |
| Scoped fingerprint | Identifier computed per chosen normalization rules | Does not explain full contents; may still be sensitive data |
| Protected query reference | Query stored separately with dedicated permissions, purpose, and lifecycle | Requires access management, retention, and interpretability |
| Result evidence | IDs, revisions, projections, or snapshots as required | Increases protected data footprint; not always needed |

The appropriate level depends on the dataset and verification requirements. Never store everything upfront intending to sort out read permissions later.

### 4.2. Hashing does not automatically anonymize queries

Short or low-entropy queries can be guessed by hashing candidate values and comparing digests. Two systems can also correlate identical strings if both compute unsalted, context-free hashes.

A keyed, context-bound fingerprinting mechanism per an approved design—such as MAC-based with proper key management—may be needed. Never concatenate strings arbitrarily or treat a fingerprint as a credential.

Even when well protected, fingerprints can still correlate behavior. Read permissions and retention policies remain essential.

### 4.3. Normalization must preserve semantics

Fingerprints should derive from the interpreted query under a specific `normalizationVersion`, along with essential context components.

Never strip tenant, dataset, view, or impactful filters and collapse semantically distinct queries together. Likewise, do not equate `null` with absence or drop ordering when order matters.

If storing both an input fingerprint and an effective-plan fingerprint, name and scope their purposes clearly. The two values answer different questions.

### 4.4. Control secondary log sources

Queries can surface in gateways, URL logs, traces, exceptions, slow-query logs, analytics, or exports.

Securing a search audit table does not erase data logged broadly elsewhere. Moving parameters from one request location to another also does not automatically protect every layer.

Trace data flows end-to-end and retain values only under defined purposes, scopes, and access controls.

## 5. Place auditing cleanly in the search pipeline

A pipeline must preserve consistent actor, target, scope, and results across stages:

```text
bounded input
    → valid query
    → authorized read plan
    → candidates from source
    → verified and projected page
    → policy release decision
    → audit matching prepared page
    → adapter sends response
```

Never use an entry-point attempt event as proof that every downstream step was enforced properly.

### 5.1. Java illustration

This is Java-style pseudocode using abstract ports. The adapter already bounded input reading; parse failures prior to this method require their own safe recording path if policy mandates it.

```java
PreparedSearchResponse searchPurchaseRequests(
        SearchInput input,
        VerifiedRequest verifiedRequest) {

    ActorContext actor =
            actorContexts.fromVerifiedRequest(verifiedRequest);

    SearchAuditPlan auditPlan = auditPolicy.forAction(
            actor, Action.SEARCH_PURCHASE_REQUESTS);

    SearchAttempt attempt = searchAudit.openAttempt(
            auditPlan, actor, safeDescriptors.from(input));

    ValidatedSearchQuery query =
            searchInputs.validateAndNormalize(input);

    SearchReadPlan readPlan = searchAuthorization.requirePlan(
            actor, Action.SEARCH_PURCHASE_REQUESTS, query);

    searchAudit.recordAuthorized(
            auditPlan, attempt, readPlan.auditContext());

    CandidatePage candidates = searchSource.execute(readPlan);

    AuthorizedPage page = resultPolicy.materialize(
            actor, readPlan, candidates);

    ReleaseDecision release = responsePolicy.requireMayRelease(
            actor, readPlan, page);

    PreparedSearchEvidence evidence = evidenceFactory.capture(
            auditPlan, attempt, readPlan, release, page);

    searchAudit.recordPreparedBeforeRelease(
            auditPlan, evidence);

    return PreparedSearchResponse.of(
            page, attempt.publicCorrelationId());
}
```

Required contracts:

- `VerifiedRequest` originates from authoritative authentication, never deserialized from the body.
- `AuditPolicy` is selected server-side by action, dataset, and policy. Callers cannot disable it via `skipAudit`.
- `SafeDescriptors` never copy raw queries, credentials, or unexpected payloads into the initial event.
- `ReadPlan` retains the actually permitted tenant, scope, filters, view, projection, and read source.
- `CandidatePage` is never returned straight to callers or logged verbatim on error.
- `ResultPolicy` confirms rows, snippets, metadata, and appropriate fields before forming the authorized page.
- `ReleaseDecision` binds to the page and current context; it is not a blanket grant for other pages or requests.
- `EvidenceFactory` captures the basis and evidence level allowed by policy rather than saving everything by default.
- `RecordPreparedBeforeRelease` must meet the durability level dictated by `AuditPlan`. If mandatory auditing fails to write, do not proceed to release results.
- The method returns a prepared response, which does not prove network transfer completed. Transfer events are emitted by the adapter per actual observable state.

If scope or permissions can change mid-flow, define the decision point and consistency model. Calling `requireMayRelease` once does not automatically establish instant revocation across every source and future byte.

If the initial read plan and release decision use different contexts per policy, the audit must preserve or reference that distinction accurately. Never log a stale context as if it were the final applied scope.

### 5.2. Error paths must preserve the exact stage

Middleware or coordinators can record the stage alongside a safe error category:

```text
PARSE
VALIDATION
AUTHORIZATION
SOURCE_QUERY
RESULT_FILTERING
AUDIT_PREPARATION
RESPONSE_TRANSFER
```

Never catch every exception and label it `SEARCH_REJECTED`. An engine outage or response transmission failure does not mean the caller lacked authorization.

Secondary event-logging failures must also never cause code to return raw candidates as a fallback. Preserve the proper cause so clients and operations know results were withheld or indeterminate.

### 5.3. An empty result is a semantically meaningful result

A valid search may have zero authorized matching items. That differs from a failing source, a blocked query, or unverified visibility.

Audits must distinguish these cases without returning out-of-scope candidate counts to the client.

An event claiming a query succeeded with 0 results must never be emitted when the engine actually timed out or the policy source was unavailable.

## 6. What evidence suffices to reconstruct results?

### 6.1. Queries and counts do not prove individual records

Re-running the same query the next day can yield different results because:

- Records were edited, deleted, or restored.
- Ownership, membership, or sharing changed.
- Policies, mappings, or normalization rules changed.
- Search sources lagged or ingested new data.
- Ordering, ranking, or snapshots differed.
- Pages were read at different points in time.

Consequently, re-running a query tests only current data—it is not proof of past responses.

### 6.2. Levels of result evidence

| Level | Helps determine | Does NOT prove on its own |
|---|---|---|
| Count with context | Size of prepared page and decision scope | Specific IDs or values present |
| `RecordRef`, revision, and `projectionRef` | Objects, versions, and fields intended for return | Full payload if version history was purged |
| Protected result snapshot | Contents in recorded format and scope | That a user actually viewed or understood the contents |
| Digest or verification mark | Matches corresponding data when data and trusted source exist | Recovers lost payloads or proves business authorization |

Retain only the level required by purpose. Result evidence can hold more sensitive data than routine audit records and requires separate access controls.

### 6.3. Evidence must match the right payload

When computing digests, specify what representation they cover: logical facts, serialized response, or a defined canonical form.

Never record a digest over raw candidates and claim it evidences the filtered, field-redacted page. Likewise, do not switch representations without preserving how to interpret them.

When using snapshots, bind them to `searchRequestId`, tenant, actor context, projection, and decision point. A snapshot lacking access basis may simply preserve data that was wrongly disclosed.

### 6.4. References remain useful only while sources remain interpretable

Keeping `policyVersion` while deleting all means to understand that policy leaves investigations ungrounded. Similarly, a record revision is unhelpful if required underlying data is gone.

Coordinate retention across audits, query evidence, result evidence, and referenced sources. When portions are purged, tools must surface those bounds rather than fabricating full past responses.

Never extend retention indefinitely merely so reports appear able to reconstruct everything.

## 7. Audit durability and atomicity limits

Search engines, audit stores, and response senders rarely share a single transaction.

State clearly which guarantees are achievable:

```text
Having a durable trail of the prepared page before allowing release

differs from

Having an atomic transaction proving the client received and read the page
```

The first guarantee can be built with a pre-release audit gate. It does not automatically yield the second.

### 7.1. Separate mandatory auditing from supplementary telemetry

A dataset may require durable audit recording before releasing results. In that case, failures on the mandatory write path must block release per contract.

Diagnostic telemetry may follow a looser policy. When partial loss is permitted, state and monitor coverage accurately rather than labeling it full auditing.

Never allow debug flags, cache hits, or legacy adapters to bypass mandatory audit gates.

### 7.2. Write locally then relay to a central store

Events can be written locally with an outbox in a suitable transaction and relayed asynchronously to a central store.

When relays retry, `eventId` must remain stable so consumers do not count one event as multiple searches.

If the central store lacks an event yet, relay lag may explain it. Reconcile against the local source before concluding a search left no trace.

If policy demands central-store confirmation prior to release, that is a stronger contract requiring matching mechanisms and operational capacity.

### 7.3. Prepared write succeeds, but response transmission fails

Scenario:

```text
write SEARCH_RESPONSE_PREPARED durably
    → connection closes before transfer completes
```

The audit remains accurate that the page was prepared. Never promote that event into proof of complete client receipt.

Adapters may record `aborted`, `completed-at-server`, or `unknown` based on what is truly observable. Losing the final event does not prove zero bytes were sent.

If a logging failure occurs after data already left the server, rolling back an audit table cannot pretend the data was never sent.

### 7.4. Streaming requires proportional evidence levels

Bounded pages can be prepared completely before passing the audit gate. For large streams, define auditing at the intent level, per chunk, or per observable milestone.

If policy requires evidence before each chunk, the sender must enforce that gate per chunk. If only query scope is logged before streaming, never claim you retained an exact list of every row sent.

An interrupted stream needs an appropriate partial or indeterminate outcome—never recording the entire manifest as fully received by the user.

## 8. Access control for audits and evidence

Audit stores can contain details hidden by normal search responses: sensitive queries, searcher identities, internal scopes, or result references.

Authorize access as a dedicated dataset scoped by tenant, principal, purpose, and detail level.

| Illustrative capability | Scope to define |
|---|---|
| `READ_OWN_SEARCH_HISTORY` | Personal history details permitted for display |
| `READ_TENANT_SEARCH_AUDIT` | Events within granted tenant and field groups |
| `READ_QUERY_EVIDENCE` | Protected query contents |
| `READ_RESULT_EVIDENCE` | `RecordRef`, revisions, or result snapshots |
| `EXPORT_SEARCH_AUDIT` | Exportable scope along with permitted recipients or channels |
| `MANAGE_AUDIT_STORAGE` | Operational actions under dedicated policy |

Never assume an admin role name automatically bundles all of these permissions.

### 8.1. Search permission differs from audit permission

A user may search business data without permission to inspect colleagues' queries. An auditor reviewing events may see masked metadata without permission to open result snapshots.

Likewise, reading an old event does not grant permission to read the current records referenced inside that event.

If dedicated historical or investigative permissions are needed, model them explicitly with proper scope and auditing of those actions.

### 8.2. Event tenant boundaries must hold across all read paths

Audit list queries, counts, filters, evidence downloads, and exports must all enforce identical boundaries.

Never filter primary events by tenant and then fetch `queryEvidenceRef` through a global API that skips relationship checks. The opened evidence object must match the event and granted scope.

Cross-tenant investigations may exist, yet require separate authority. An `includeAllTenants` parameter never creates that authority on its own.

### 8.3. Personal search history also needs clear lifecycle rules

What history a user can still view after leaving a tenant or losing permissions depends on policy. Never assume past search privileges persist forever.

If restricted receipts or metadata are shown, never let them become a backdoor to load full payloads or out-of-scope results.

User-entered queries may also contain accidentally pasted sensitive data. A "My History" feature does not waive protection requirements during storage, display, or export.

## 9. Auditing pagination, metadata, caching, and indexes

### 9.1. Every page requires its actual runtime context

`searchSessionId` can group pages together, yet it is not a blanket grant for all subsequent requests.

If permissions, ownership, or visibility change between pages, later pages must follow current contracts or explicitly authorized snapshot models. Audits must reflect the exact context used for each page.

Cursors are bound navigation tokens, not proof callers may view every item that once matched. If a cursor is tampered with or mismatches the dataset, record a safe reason without fetching broad data to explain it.

Avoid logging raw cursors if they hold sensitive facts. A suitable reference or fingerprint may suffice for the defined purpose.

### 9.2. Candidate counts differ from permitted prepared results

A source may return candidates that the application filters by permissions. Pre-filter counts are not counts callers are permitted to learn.

If rejected candidate counts are needed to investigate scope bugs, restrict that data with dedicated access controls and purpose. Never dump it into general audits readable by all tenant admins.

Facets, suggestions, autocomplete, snippets, and count-only queries are also disclosure paths. Audit policies should cover relevant actions rather than only the main list endpoint.

Never turn audit events into a backchannel exposing private totals that search responses carefully hid.

### 9.3. Cache hits are still potential data disclosures

If auditing runs only when the search engine executes, cached responses leave no access trail.

Mandatory authorization checks and auditing must apply on cache paths per contract. Events should note the actual result source whenever that affects explainability.

Stale cache entries must never bypass revocations, soft deletes, or current scope. Logging an audit entry for serving bad data does not excuse an access-control violation.

When snapshots or read models lag, recording the exact reference aids investigation; it never legitimizes returning unauthorized data.

### 9.4. Re-running from history is a new request

A "rerun query" button must re-interpret the contract, re-authenticate, and re-authorize under current rules.

It may link to the prior `searchRequestId` to explain provenance. Never treat an old `ALLOW` decision as perpetual authorization.

If legacy syntax or query contracts are no longer fully supported, migrate intentionally or reject cleanly. Never drop unknown filters and run a broader query.

### 9.5. Evidence of scope anomalies must be protected

If cross-tenant or out-of-scope candidates are detected, log a security event with safe references for investigation.

Never return that raw row in an error, nor copy it into routine tenant logs as though callers were allowed to read it.

Result processing paths must never fall back to returning raw candidates when validation or mapping fails.

## 10. Detecting abuse without over-inferring

Signals worth reviewing include:

- Repeatedly switching tenant selectors or attempting out-of-scope views.
- Incrementally probing IDs, names, or sensitive filters.
- Repeatedly requesting broad scopes, many fields, or deep pagination.
- Querying counts of very narrow sets to probe existence.
- Testing cursors across scopes or reusing them after revocation.
- Downloading or exporting large volumes of query and result evidence.
- Repeated structural errors around protected permission or filter fields.

A single signal does not prove malicious intent. Investigators, batch tasks, client bugs, and technical retries can produce similar patterns.

### 10.1. Count the right units

```text
one UI search intent
    may generate multiple page requests

one request
    may emit multiple stage events

one event
    may be relayed multiple times
```

Never count every stage event as a brand-new search.

Conversely, never collapse every request sharing `queryFingerprint` into a single event. Two requests at different times represent two distinct access events with potentially different permissions and results.

Event delivery deduplication should rely on stable `eventId`. Analytics for searches, pages, retries, and user intents need separate definitions.

### 10.2. Alerts need clear grounding and scope

Alerts can combine query shape, frequency, denied scopes, and action sequences per policy. Thresholds must reflect legitimate traffic and datasets.

Avoid dumping full queries or result payloads into every alert. Alert recipients also require authorization for that detail level.

Audits provide supporting evidence for review. Never turn a caller-supplied role label or a sensitive query term into authorization authority or absolute proof of wrongdoing.

### 10.3. Do not sample and call it full coverage

Performance telemetry may use sampling by design. Mandatory access audits must meet policy-required coverage.

If systems debounce keystrokes or summarize facts for privacy and resource protection, state the intent and chosen bounds clearly. Never describe a summary as an exact log of every query and result.

When gaps occur due to outages, surface and handle them honestly rather than fabricating "successful" events from guesses.

## 11. Protect audit lifecycle and integrity

### 11.1. Append-only storage and traceable corrections

Events already used to explain actions should not be mutated arbitrarily through business endpoints.

When reclassifying or supplementing outcomes, append linked events per the model. A latest-state projection may update, yet must stay distinct from the historical source.

Append permissions do not automatically grant delete or edit rights across all events. Operational maintenance, recovery, and config changes require separate authority and trails.

A table without an edit button can still be altered via infrastructure privileges. Ensure real controls match the threat model rather than relying on an `append-only` label.

### 11.2. Retain according to purpose and interpretability

Audit events, query evidence, result evidence, and policy artifacts may have distinct retention lifecycles. Coordinate them so tools know what remains reconstructible and what has expired.

When records are purged or redacted per policy, history viewers must display those limits honestly. Never pull current values to impersonate lost historical values.

UI "clear search history" features and audit retention require an explicit contract. Never promise deletion of every copy if archives remain; likewise, never treat an audit label as justification for indefinite retention.

### 11.3. Time and ordering

`occurredAt` and `recordedAt` can diverge due to relay lag or multi-layer recording.

Retain per-request identifiers, stages, and ordering sufficient to establish relationships. Never compare raw timestamps alone across unsynchronized clocks or unequal sources to conclude a page was sent before authorization.

Client-supplied timestamps can serve as supplementary signals per contract, never authoritative server event times.

### 11.4. Bound audit inputs against resource exhaustion

Limit query sizes, error counts, metadata, evidence, and event volumes per contract.

Malformed payloads must not cause unbounded log growth or flood logs with secret values. Quotas and protections should key off verified context where appropriate, never self-declared tenants.

When mandatory audit paths run out of space or fail writes, follow data-disclosure policy strictly. Never silently drop mandatory audits while still claiming full coverage.

Auditing reads of audits must also be designed to avoid uncontrolled recursive loops. Separate read and write paths with clear responsibilities rather than letting every operation infinitely trigger itself.

## 12. Testing search audits across milestones and permissions

### 12.1. Scenario matrix

| Scenario | What to verify |
|---|---|
| Valid search in tenant A | Actor, tenant, read plan, and projection reflect authoritative sources |
| Caller claims another tenant or role | Audit never records claims as actual authority |
| Query blocked before data source | Zero prepared responses or unauthorized hits |
| Query has sensitive data followed by invalid syntax | Errors and safe descriptors never echo raw payload |
| Valid query with zero results | Distinguishable from denied, timeout, and source error |
| Engine returns out-of-scope candidates | Never disclosed or stored in routine tenant evidence |
| Sensitive field masked in response | Evidence does not store raw values as if they were returned |
| Cache hit | Preserves authorization checks and mandatory auditing |
| Permissions change between pages | Later page event uses current context rather than inheriting unbounded grants |
| Out-of-scope cursor | Rejected safely without broad queries to enrich logs |
| Mandatory audit fails to write | Results withheld per contract |
| Optional telemetry drops partially | Never reported as complete audit coverage |
| Prepared succeeds, then connection drops | Never records complete client receipt |
| Stream breaks mid-way | Never marks full expected set as completely transferred |
| Relay redelivers event | Deduplicated by `eventId`, never multiplying search counts |
| New request shares `queryFingerprint` | Distinct real accesses are not erased by wrong-level deduplication |
| Re-running query after data changes | New results are not treated as proof of old responses |
| Search permission without audit read permission | Cannot open other users' queries or evidence |
| Event read permission without result evidence permission | References do not become unauthorized download paths |
| Audit export | Enforces permitted scope, fields, and distribution channels |
| Queries appearing in gateways or traces | Controls cover all relevant logging sources |
| Client self-reports read | Classified by source, never becoming authorization or delivery proof |

### 12.2. Inject faults at critical boundaries

Test cases to inject:

1. Attempt recorded, then validation or authorization fails.
2. Authorization succeeds, then the engine fails.
3. Page built in memory, yet mandatory journal write fails.
4. Prepared event written durably, yet response transfer fails mid-stream.
5. Server records send completion, yet final event fails relay to central store.
6. Central store receives event, relay loses ack and retries.
7. Referenced query evidence or snapshot has expired.
8. Permission facts change between read plan and release milestone per contract.

Verify released data, source events, replicas, and indeterminate states. Never assert merely that a log line contains the word `search`.

If a mandatory durable write has not been confirmed, never treat it as successful to release data. Reconcile or halt per contract.

Conversely, once data has left the server, a late audit failure cannot erase those bytes. Trails must accurately reflect the limits of what is known.

### 12.3. Verify queries and results with tenant-isolated fixtures

Create distinct synthetic datasets for A and B with separate markers in both permitted and masked fields.

Run searches across different scopes and verify:

```text
response contains no out-of-scope data
events record accurate tenant and actor
plan reference identifies only applied scope
count has clear semantics without unauthorized totals
query evidence matches required protection level
result evidence matches prepared page, not raw candidates
audit readers cannot open out-of-scope evidence
errors and logs contain no sensitive markers from another tenant
```

Use synthetic fixtures; real secrets are not needed to test anti-logging controls.

### 12.4. Test historical explainability

Run a query returning results initially, then change ownership, delete items, or alter policies and rerun.

History tools must distinguish historical events from new requests. If only queries and counts were retained, tools must not claim certainty over past response values.

When record revisions or snapshots exist, verify the source still exists and the viewer holds matching permissions. If missing, surface data limitations clearly.

A history view must never reuse past search permissions to grant current read access or rerun a broader query.

### 12.5. Verify audit data invariants

Invariants may include:

- `eventId` remains stable when relaying the same event.
- `searchRequestId` and stages are not conflated with a user intent.
- Query fingerprints preserve essential semantic differences.
- Evidence references the exact prepared payload and projection.
- No event asserts a milestone that the source did not observe.
- Actual actor is never overwritten by input.
- Failures or sampling are never disguised as full coverage.
- Reading audits never triggers infinite logging loops.
- Search flows never mutate business state to work around query or audit errors.

Tests should traverse real adapters and write paths whenever guarantees depend on them. Mocking a logger that accepts messages proves neither durability, read authorization, nor accuracy of response-transfer milestones.

## 13. Applied exercise

Design auditing for purchase-request search featuring pagination, caching, and an asynchronously updated search index.

1. Identify the investigative questions to answer and minimal evidence levels.
2. Separate input queries, interpreted queries, and effective read plans.
3. Design events for attempts, authorization, prepared responses, and observable transfer milestones.
4. Choose how to protect sensitive queries, fingerprints, and `normalizationVersion`.
5. Specify when record references, revisions, or result snapshots are needed.
6. Sketch the mandatory pre-release audit gate and error handling at each stage.
7. Partition permissions separately for search history, events, query evidence, result evidence, and exports.
8. Describe pagination, cache hits, permission changes, and reruns from history.
9. Write test cases for interrupted responses, duplicate relays, and queries containing sensitive data.
10. List what auditing cannot prove when corresponding evidence is absent.

A trustworthy search audit trail accurately captures the authorized scope, prepared facts, and genuinely observed execution milestones. Evidence must suffice for verification while remaining properly authorized, protected, and lifecycle-managed so access logging never becomes a new data leak path.
