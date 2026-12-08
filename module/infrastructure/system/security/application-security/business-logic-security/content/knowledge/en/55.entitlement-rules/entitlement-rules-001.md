# Entitlement grant — Granting feature usage rights from valid business grounds

## 1. Purpose and scope

In the **Entitlement Rules** chapter of the business logic security module, an **entitlement grant** is the granting of a right to use a feature or benefit to a subject, based on business grounds accepted by the system. The grounds may be an active subscription period, a contract, a trial program, or an approved exception.

A secure grant must answer: **granted to whom, which feature, under what scope, from when until when, based on what source, and executed by what authority?** Without these constraints, a syntactically valid request could grant rights to the wrong workspace, grant extra features outside a plan, or extend validity by replaying events.

This lesson uses a hypothetical SaaS product: a workspace purchases the `REPORT_EXPORT` right to export advanced reports. The illustrative schema and rules focus on boolean toggle entitlements; seat-based or usage-count-based rights are distinguished where necessary, but are not considered fully implemented in this schema.

After this lesson, you will be able to:

- Distinguish between a grant, an effective entitlement, a user role, and a feature flag.
- Identify authoritative sources for granting entitlements and protect the relationship between the source and the receiving subject.
- Design invariants, state machines, transactions, and idempotency to prevent incorrect or duplicate grants.
- Handle validity periods, multiple grant sources, late-arriving events, and entitlement revocation.
- Test scenarios involving ID tampering, approval bypass, replay, and race conditions.

## 2. A grant is not equivalent to all access rights

### 2.1. Four concepts to keep separate

| Concept | Question it answers | Example |
| --- | --- | --- |
| Entitlement grant | On what basis is this feature granted to this subject? | Contract H grants `REPORT_EXPORT` to workspace A for one year |
| Effective entitlement | At the current time, is the feature allowed to be used? | The grant is still valid, the source is not suspended, and the workspace is not blocked |
| Actor authorization | Is the caller permitted to perform the operation on that data or object? | Lan may export reports of workspace A, but may not read reports of B |
| Feature flag | Is the feature deployed or enabled in this operational context? | The report export capability is enabled for the corresponding deployment region |

A workspace having an entitlement does not mean every member may export every report. An actor holding an administrative role also does not automatically create commercial entitlements that the workspace has not been granted. A feature flag used to roll out a feature is not proof that the customer has purchased that feature.

An illustrative enforcement condition:

```text
can_export(actor, report, now) =
    actor is permitted to EXPORT the exact report
    AND report belongs to the right workspace/tenant
    AND workspace has effective entitlement REPORT_EXPORT at now
    AND all mandatory operational conditions are satisfied
```

Do not replace AND with OR, such as allowing the operation merely because the actor is an admin or the feature flag is enabled.

OWASP recommends denying by default and checking permissions on every request. For entitlements, actor-level data authorization must still be enforced at the point of feature use, in addition to evaluating the workspace's entitlement. [Source: OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 2.2. The receiving subject may differ from the payer and the operator

```text
actor_id           = person or workload performing the action
billing_account_id = account bearing payment obligations
workspace_id       = entitlement-receiving subject in the example
source_id          = business basis authorized to grant rights
feature_key        = stable feature identifier
```

One billing account may purchase for multiple workspaces, but the allocation relationship must be managed by the backend. Knowing an invoice ID or managing a billing account does not necessarily grant permission to assign any purchased line item to an arbitrary workspace.

In systems that grant rights to individuals, the subject may be a user or an organization account. In that case, the correct subject type and scope must be modeled. Do not use `actor_id` as the entitlement-receiving subject merely because that person clicked the purchase button.

## 3. What grounds are allowed to create a grant?

### 3.1. Defining authoritative grant sources

| Source type | Required business evidence | Insufficient input to grant |
| --- | --- | --- |
| Purchase or subscription | Transaction has met applicability conditions; matching customer, product, and entitlement period | Successful browser redirect or a `paid=true` field |
| Trial | Valid trial decision and one-time benefit properly reserved/consumed according to policy | Unused cookie or a new email address |
| Contract | Active contract or addendum, matching subject and feature scope | Self-declared contract number in the request |
| Manual grant | Active approval, matching subject, feature, validity period, and authority | A `reason` string or a `force=true` flag |
| Promotional campaign | Campaign rules, eligibility conditions, and valid benefit history | Promo code exists without verifying eligibility |

Not every grant requires a cash payment. An invoiced contract or a trial can be a valid source. Policy must specify what evidence suffices for each source type, rather than using a single `isPaid` boolean for every case.

In this lesson, the system normalizes these pieces of evidence into `grant_source`: an internal source with a stable identifier, target subject, state, version, validity interval, and a snapshot of feature mappings. Only the service authoritative for each source type may create or confirm that record. Renaming a payload field to `grant_source` does not make it trustworthy.

### 3.2. Separating technical privileges from business granting authority

A workload with database connectivity should not be able to grant any feature to any tenant on its own. The granting point must verify at least:

- The identity of the requesting service or staff member.
- The source type, tenant, and actions that identity is permitted to handle.
- That the grant source is verified and has not been revoked or superseded outside policy.
- The source-to-subject relationship and the list of features permitted by the source.
- The time range, quantity, or other limits of the benefit.

For example, a trial worker may grant configured trial features; it must not use an Enterprise contract's `sourceId` to grant perpetual rights. A support agent may create an exception request, but might not have authority to approve or apply that request themselves.

Source code must recompute sensitive values from server-side data and enforce the proper workflow. OWASP describes this as a core requirement to prevent business logic abuse, even when requests are authenticated and contain no injection flaws. [Source: OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 4. Invariants of the granting operation

### 4.1. Correct tenant, subject, and source

In a model where a source grants only to a single workspace:

```text
trusted_tenant = grant_source.tenant = entitlement_grant.tenant

trusted_workspace = grant_source.workspace = entitlement_grant.workspace

grant.feature_key belongs to the feature set of the exact source_item

grant.valid_from >= source.valid_from

grant.valid_until <= source.valid_until
    when the source has a finite end time
```

If a source has no end date, granting indefinite rights must still be explicitly permitted by policy. Do not turn a missing value into a perpetual right by default.

The validity interval uses the half-open convention `[valid_from, valid_until)`: entitled at the start time, no longer entitled at the exact end time. Timestamps are determined on the backend and stored with time zones; do not rely on the browser clock.

A grace period, if any, must be modeled in the source entitlement or an approved policy. Do not automatically add a few days to every grant after the source expires.

### 4.2. One effect per root benefit

Illustrative business key:

```text
(tenant_id, source_id, source_item_key, feature_key)
```

In this design, `source_id` already fixes the workspace; `source_item_key` is the stable benefit line within the source. The same source line and feature produce only one grant, regardless of whether the client changes the idempotency key or the same event is delivered multiple times.

Do not include a notification's `event_id` or `policy_version` in the unique key if doing so turns the same root benefit into multiple new grants. The policy version should be stored to explain the decision, but publishing a new policy does not automatically authorize re-issuing all benefits.

Recurring sources need explicit entitlement period identifiers. For example, a new subscription period can be a new source created by the backend from the corresponding billing period. Another approach is extending an existing grant via a versioned modification command. These are two designs with distinct semantics; retrying an initial grant must not silently become a renewal command.

### 4.3. Grant data must not mutate on retries

```text
retry of the same command -> same receipt, no additional grant

same business key, same terms -> already granted previously

same business key, different terms -> conflict or requires a modification command

replay after revocation -> must not transition the grant back to issued state
```

A common bug is setting `valid_until = now + 14 days` every time a trial event is re-received. A caller can extend the trial even when the system has only one grant row. The validity period must come from a defined entitlement period or an authorized renewal command.

## 5. Issued records and effective entitlements

### 5.1. Minimal persisted states

This lesson uses three durable states:

| Grant state | Meaning |
| --- | --- |
| `ISSUED` | Granted on valid grounds; still subject to time, source, and subject checks |
| `SUSPENDED` | Temporarily suspended; may only be resumed via an authorized command |
| `REVOKED` | Permanently revoked for this grant; retries must not restore it |

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Issued from valid source
    ISSUED --> SUSPENDED: Suspended with valid cause
    SUSPENDED --> ISSUED: Resumed via valid command
    ISSUED --> REVOKED: Revoked
    SUSPENDED --> REVOKED: Revoked
    REVOKED --> [*]
```

In this model, "not yet active", "currently active", and "expired" are time-computed outcomes, without waiting for a state-updating job. An `ISSUED` grant whose `valid_until` has passed no longer permits feature usage even if the cleanup job has not yet run.

Resuming a `SUSPENDED` grant must re-verify the source, validity period, and version. `REVOKED` is a terminal state; if the business genuinely re-grants access, it requires new grounds or an explicitly modeled re-issuance workflow, rather than calling the old issuance endpoint again.

### 5.2. Effective entitlement formula

For a workspace's boolean entitlement:

```text
usable(grant, time) =
    grant.state == ISSUED
    AND grant.valid_from <= time
    AND (grant.valid_until is infinite OR time < grant.valid_until)
    AND the grant's source is approved
    AND time is still within the source's validity range

has_feature(workspace, feature, time) =
    workspace is not blocked
    AND there exists at least one usable grant for the feature
```

If the system also has feature-level bans or other safety policies, the precedence order must be published; do not arbitrarily apply an "allow wins all" rule. The illustrative example applies workspace-wide blocking before evaluating grants.

### 5.3. Multiple valid sources are not duplicate grants

Workspace A has two sources granting `REPORT_EXPORT`:

```text
G1: Team subscription, valid until end of month
G2: Add-on contract, valid until end of year
```

Revoking G1 does not remove the feature if G2 remains valid. Therefore, do not handle every subscription cancellation event with a global `feature_enabled=false` command. You must terminate the specific source or grant and recompute entitlements from the remaining sources.

For quantitative entitlements, separate combination rules are needed. Two base plans do not necessarily add seat counts together; add-ons may be additive per policy, while two alternative sources may take the maximum. This lesson's boolean schema does not yet protect quota consumption or per-seat allocation; those operations also require atomic reservation and deduction.

## 6. Designing APIs so callers cannot fabricate grounds

### 6.1. An easily abused endpoint

```http
POST /api/entitlements/grant
Content-Type: application/json

{
  "workspaceId": "WORKSPACE-B",
  "featureKey": "REPORT_EXPORT",
  "paid": true,
  "expiresAt": null,
  "approvedBy": "ADMIN"
}
```

Even when the caller is authenticated, these fields do not prove workspace B is entitled to receive the feature. A client-sent `approvedBy` is not an approval; `expiresAt=null` does not prove a perpetual right.

An insecure example:

```java
if (request.paid() || currentUser.isAdmin()) {
    grants.save(request.workspaceId(), request.featureKey(), request.expiresAt());
}
```

This snippet conflates the actor's administrative role with commercial grounds, trusts client data, and allows out-of-scope subject selection.

### 6.2. Granting from a confirmed source

A narrower internal command:

```http
POST /internal/grant-sources/SOURCE-A/entitlement-issuances
Idempotency-Key: issue-source-a-v3
Content-Type: application/json

{
  "expectedSourceVersion": 3
}
```

The service authenticates the workload, looks up the source within the tenant the workload is permitted to handle, and retrieves the workspace, source items, features, and validity period from server data. The `/internal` segment in the URL is not a security mechanism; the route still requires authentication and authorization checks.

In this example, the issuance endpoint creates the set of grants permitted by the source rather than accepting an arbitrary list of features. If the business requires selecting a subset of benefits, that selection must also be validated against the source and remaining limits.

Manual grants should start from an exception proposal containing the workspace, feature set, time range, and justification. The approval workflow must bind to that exact data. Changing the workspace or extending the validity period after approval must not reuse the old approval.

## 7. Illustrative schema for sources and grants

The following DDL uses PostgreSQL. It models only boolean workspace entitlements. Identity, membership, catalog, command, audit, and outbox tables are assumed to exist; during implementation, add appropriate foreign keys and write-privilege restrictions.

```sql
CREATE TABLE entitlement_subject (
    tenant_id            UUID NOT NULL,
    workspace_id         UUID NOT NULL,
    state                TEXT NOT NULL CHECK (state IN ('ENABLED', 'BLOCKED')),
    entitlement_version  BIGINT NOT NULL DEFAULT 0
                         CHECK (entitlement_version >= 0),
    PRIMARY KEY (tenant_id, workspace_id)
);

CREATE TABLE grant_source (
    tenant_id          UUID NOT NULL,
    id                 UUID NOT NULL,
    workspace_id       UUID NOT NULL,
    kind               TEXT NOT NULL CHECK (kind IN (
                           'PURCHASE', 'TRIAL', 'CONTRACT', 'MANUAL')),
    source_ref         TEXT NOT NULL,
    version            BIGINT NOT NULL CHECK (version > 0),
    state              TEXT NOT NULL CHECK (state IN (
                           'CONFIRMED', 'SUSPENDED', 'ENDED')),
    mapping_revision   TEXT NOT NULL,
    feature_snapshot   JSONB NOT NULL,
    valid_from         TIMESTAMPTZ NOT NULL,
    valid_until        TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, kind, source_ref),
    UNIQUE (tenant_id, id, workspace_id),
    FOREIGN KEY (tenant_id, workspace_id)
        REFERENCES entitlement_subject (tenant_id, workspace_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from)
);

CREATE TABLE entitlement_grant (
    tenant_id               UUID NOT NULL,
    id                      UUID NOT NULL,
    workspace_id            UUID NOT NULL,
    source_id               UUID NOT NULL,
    source_item_key         TEXT NOT NULL,
    feature_key             TEXT NOT NULL,
    state                   TEXT NOT NULL CHECK (state IN (
                                'ISSUED', 'SUSPENDED', 'REVOKED')),
    valid_from              TIMESTAMPTZ NOT NULL,
    valid_until             TIMESTAMPTZ,
    source_version_at_issue BIGINT NOT NULL
                            CHECK (source_version_at_issue > 0),
    mapping_revision        TEXT NOT NULL,
    issue_fingerprint       TEXT NOT NULL,
    issued_by               TEXT NOT NULL,
    version                 BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, source_id, source_item_key, feature_key),
    FOREIGN KEY (tenant_id, source_id, workspace_id)
        REFERENCES grant_source (tenant_id, id, workspace_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from)
);
```

Protections and limitations:

- The composite foreign key binds the grant to the exact tenant, source, and workspace of the source. Changing the workspace on a grant cannot point to another workspace under the same source.
- Uniqueness on `kind, source_ref` prevents a single root basis from being imported as multiple sources simply because the system re-receives notifications. `source_ref` must identify the root benefit within the correct environment and integration account.
- Uniqueness on grants applies to revoked records as well. Do not use a partial index covering only active grants if the goal is to prevent replays from restoring revoked rights.
- The `feature_snapshot` JSON requires schema and business validation; the JSONB type does not itself prove its contents are permitted by the catalog.
- The feature–source item relationship, time bounds between source and grant, and issuer authority must still be checked at enforcement points. This DDL does not automatically guarantee them.
- A source's target workspace and root benefit identifier must not be modified via ordinary CRUD. Moving rights to another workspace requires a dedicated allocation or transfer workflow.

PostgreSQL provides `NOT NULL`, `UNIQUE`, `CHECK`, and foreign keys for different kinds of constraints. `CHECK` does not enforce conditions that depend on data in other rows; do not use it as a substitute for a consistent source-and-grant update protocol. [Source: PostgreSQL 18 — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

## 8. Transactions and idempotency when granting

### 8.1. Two layers of deduplication

**Command-level idempotency** ensures retrying the same request returns the same receipt. For example:

```text
command_scope = (tenant_id, issuer_id, operation, idempotency_key)

request_hash = hash(canonical_encode(
    tenant_id, source_id, expected_source_version, operation
))
```

The actor or workload is re-authenticated before reading the receipt. Reusing the same key with a different source or expected version must be rejected as a conflict. The command fingerprint is based on the original request, not recomputed from the source's current state after the previous command has completed.

**Benefit-level uniqueness** uses the business key on the grant. It continues to prevent duplicate grants when the caller changes the key, switches workers, or when two events with different IDs describe the same benefit.

Similarly, an inbox that deduplicates re-delivered events is only one layer. An inbox does not replace grant uniqueness or stability of the root benefit source.

### 8.2. Lock the subject and source before deciding

Suppose a granting transaction runs concurrently with a source revocation transaction. If the source check occurs outside the transaction, the granting flow might rely on stale data and insert a new grant after revocation.

A convention within the same database:

```text
lock issuer permission if policy requires coordinating authority revocation
-> lock entitlement_subject
-> lock grant_source
-> claim/read command and write grants in a consistent order
```

Flows that modify sources, suspend, revoke, and issue grants must all follow a compatible protocol. Locking the subject also provides a coordination point for projections and entitlement-consuming operations that require atomicity.

```sql
SELECT tenant_id, workspace_id, state, entitlement_version
FROM entitlement_subject
WHERE tenant_id = :trusted_tenant_id
  AND workspace_id = :server_workspace_id
FOR UPDATE;

SELECT id, workspace_id, version, state,
       mapping_revision, feature_snapshot, valid_from, valid_until
FROM grant_source
WHERE tenant_id = :trusted_tenant_id
  AND id = :source_id
  AND workspace_id = :server_workspace_id
FOR UPDATE;
```

If the source does not yet exist, a query returning zero rows must not be treated as having locked "source space". Creating a source requires a stable unique key or an appropriate coordination row. Similarly, locking only existing grants does not protect the case where a grant has not yet been created.

PostgreSQL holds `FOR UPDATE` row locks until the end of the transaction and forces conflicting writes or locks to wait. Lock ordering must be standardized, deadlocks handled, and waiting on network services while holding locks avoided. [Source: PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

### 8.3. Insert does not imply automatic overwrite permission

After verifying the source and deriving candidates from the server-side snapshot:

```sql
INSERT INTO entitlement_grant (
    tenant_id, id, workspace_id, source_id, source_item_key,
    feature_key, state, valid_from, valid_until,
    source_version_at_issue, mapping_revision, issue_fingerprint, issued_by
) VALUES (
    :tenant_id, :grant_id, :workspace_id, :source_id, :source_item_key,
    :feature_key, 'ISSUED', :valid_from, :valid_until,
    :source_version, :mapping_revision, :issue_fingerprint, :issuer_id
)
ON CONFLICT (tenant_id, source_id, source_item_key, feature_key)
DO NOTHING
RETURNING id;
```

If no new row is returned, read the grant by the same business key and compare the original issuance terms. Matching fingerprints mean the benefit was already granted; do not update `state='ISSUED'`, and do not reset the expiration date. Different fingerprints must report a conflict or go through an authorized modification command.

`issue_fingerprint` includes the subject, source item, feature, validity interval, and a snapshot of issuance terms. It reflects the terms **at issuance**, not the grant's current state. Thus, a revoked grant can still be recognized as having been previously issued without being restored.

PostgreSQL `ON CONFLICT` resolves conflicts based on unique constraints. `DO NOTHING` only skips the duplicate insert; the application must still decide whether the existing record matches the requested semantics. [Source: PostgreSQL 18 — INSERT](https://www.postgresql.org/docs/18/sql-insert.html).

### 8.4. What must commit together

Within a local granting transaction:

1. Verify issuer authority and scope.
2. Lock subject and source; verify version, state, and grounds.
3. Claim the idempotency command or return the previously stored receipt if authorized to read it.
4. Create the exact set of grants from the source and check all conflicts.
5. If changes occurred, increment the subject's `entitlement_version`.
6. Persist the command result, business audit, and outbox if external consumers exist.
7. Commit before returning success.

If a source grants multiple features as an atomic bundle, failure on the last feature must roll back the entire set rather than returning success after partial issuance. If the product intentionally allows partial issuance, separate operations and progress states are needed to represent that.

Do not publish events to a broker before commit and hope the transaction succeeds. An outbox keeps grant writes and event publishing schedules synchronized; consumers still need to handle duplicate deliveries.

## 9. Java service sketch

This is Java pseudocode illustrating the repository contract and check ordering; it is not a class ready to copy and run. The example assumes the source is already verified and stored in the same database as the grants.

```java
record IssueRequest(long expectedSourceVersion) {}

IssueReceipt issue(TrustedIssuer ctx, UUID sourceId,
                   String key, IssueRequest request) {
    // The entire method body runs inside a single local transaction.
    validateKeyAndVersion(key, request.expectedSourceVersion());

    // Read only immutable routing information within the issuer's scope.
    SourceRoute route = sources.lookupAuthorizedRoute(ctx, sourceId);
    IssuerPermission permission = authority.lockIssuePermission(ctx, route);
    Subject subject = subjects.lockScoped(ctx.tenantId(), route.workspaceId());
    GrantSource source = sources.lockScoped(
        ctx.tenantId(), sourceId, subject.workspaceId());

    String requestHash = canonicalRequestHash(
        ctx.tenantId(), sourceId, request.expectedSourceVersion(), "ISSUE");
    CommandClaim command = commands.claimOrLoad(ctx, key, requestHash);
    if (!command.isNew()) {
        requireSameRequestHash(command, requestHash);
        requireCanReadReceipt(ctx, permission, command);
        return command.storedReceipt();
    }

    // The following conditions apply to executing a new command.
    requireSubjectAllowsNewGrants(subject);
    requireExpectedSourceVersion(source, request.expectedSourceVersion());
    requireConfirmedSource(source);
    requireIssuerCanIssueSourceKind(permission, source.kind());

    List<GrantCandidate> candidates = policy.deriveFromTrustedSnapshot(source);
    requireCandidatesMatchSourceSubjectAndBounds(candidates, source);
    requireFeatureMappingsAllowed(candidates, source.mappingRevision());

    List<UUID> issuedIds = new ArrayList<>();
    boolean changed = false;
    for (GrantCandidate candidate : stableOrder(candidates)) {
        InsertOutcome outcome = grants.insertOrLoadByBusinessKey(candidate, ctx);
        if (!outcome.inserted()) {
            requireSameOriginalIssueTerms(outcome.existing(), candidate);
            // Do not modify state, scope, or validity of the existing grant.
        }
        issuedIds.add(outcome.grantId());
        changed |= outcome.inserted();
    }

    if (changed) {
        long version = subjects.advanceEntitlementVersion(subject);
        outbox.appendEntitlementsChanged(subject, version);
    }
    IssueReceipt receipt = IssueReceipt.recorded(issuedIds);
    commands.complete(command, receipt);
    audit.recordIssuance(ctx, permission, source, receipt, changed);
    return receipt; // Commit before sending the receipt externally.
}
```

The receipt states which grants were recorded; it does not guarantee they remain active at every subsequent point in time. Retries after revocation may receive the old historical receipt; feature usage must check current effective entitlements.

Handling replays before conditions that only hold on first execution avoids erroneously rejecting an already-completed command after the source changes. However, permission to read the receipt must still be checked against current policy.

`deriveFromTrustedSnapshot` must not make network calls inside a transaction holding locks. The snapshot should be normalized from an authoritative source in a prior step, or fetching external facts must use a dedicated version-checking and reconciliation protocol.

Commands that modify validity periods, resume after suspension, or change feature mappings must have their own operation types, version checks, and terms. Do not hide such changes inside `insertOrLoadByBusinessKey`.

## 10. Enforcing entitlements at the point of feature use

### 10.1. Computing rights from current sources

A reference boolean query:

```sql
SELECT EXISTS (
    SELECT 1
    FROM entitlement_subject s
    JOIN entitlement_grant g
      ON g.tenant_id = s.tenant_id
     AND g.workspace_id = s.workspace_id
    JOIN grant_source src
      ON src.tenant_id = g.tenant_id
     AND src.id = g.source_id
     AND src.workspace_id = g.workspace_id
    WHERE s.tenant_id = :trusted_tenant_id
      AND s.workspace_id = :authorized_workspace_id
      AND s.state = 'ENABLED'
      AND g.feature_key = :server_required_feature
      AND g.state = 'ISSUED'
      AND g.valid_from <= :decision_time
      AND (g.valid_until IS NULL OR :decision_time < g.valid_until)
      AND src.state = 'CONFIRMED'
      AND src.valid_from <= :decision_time
      AND (src.valid_until IS NULL OR :decision_time < src.valid_until)
) AS entitled;
```

`authorized_workspace_id` comes from the object that has already been authorized, not an arbitrary workspace from the request body. `server_required_feature` is the feature the operation actually requires; the client must not substitute a free feature to bypass the check.

`decision_time` must come from a consistently chosen backend clock. In PostgreSQL, note that transaction-scoped time functions can reflect the start of the transaction; long-running sensitive operations should take an appropriate check timestamp at the decision point rather than implicitly using an old timestamp.

This query does not replace role, membership, or report-level permission checks. It also does not lock rows to provide atomicity between the check and a subsequent write effect.

### 10.2. Check-then-use can also race

If a report export operation is queued, an entitlement valid when creating the job may have been revoked by the time the job runs or when the user downloads the result.

Decision points must be defined:

- Should a job continue if accepted before revocation, or must it stop?
- May an already generated result be published or downloaded after revocation?
- How is expiration during processing handled?

For a write effect in the same database, you can lock the subject before checking and hold the lock until writing. The revocation flow must also contend on that subject to establish a clear acceptance ordering. Simply placing `@Transactional` around two operations without coordinating locks does not automatically provide this guarantee.

For long-running jobs, re-check actor permissions, source, time, and required versions before publishing or downloading results according to policy. Comparing only `entitlement_version` is insufficient: an entitlement can expire over time without any transaction incrementing the version.

A pre-signed direct download URL may remain usable until the URL expires if the infrastructure does not support revocation. To revoke faster, design a download check gate, token, or corresponding infrastructure mechanism; instant revocation cannot be promised solely by updating a grant row.

## 11. Events, projections, and entitlement revocation

### 11.1. Prevent old events from re-granting access

Consider the business sequence:

```text
Source confirmed -> grant issued -> source ended -> grant deactivated
```

Later, an old "confirmed" notification is re-delivered. The consumer must not create a new source with a random ID, reset the source to `CONFIRMED`, or upsert the grant back to `ISSUED` while ignoring the current state.

Two layers of defense are needed:

1. An inbox that detects duplicate deliveries within the exact provider account and environment scope.
2. Root benefit provenance, versions, and state transitions that prevent duplicate or backward business effects.

If the provider supplies a trustworthy revision, apply it according to that source's revision rules. Event IDs or event creation timestamps are not inherently complete sequences. If the provider lacks an adequate revision, read the authoritative state, serialize/reconcile by object, and document consistency bounds; local transactions do not create total ordering for external systems.

Stripe is a practical example: webhooks may be delivered more than once and arrival order is not guaranteed. Applications must verify event authenticity, deduplicate events, and avoid relying on network ordering to decide entitlements. [Source: Stripe — Webhooks](https://docs.stripe.com/webhooks).

### 11.2. Read projections should not be a sourceless boolean

An `effective_entitlement` projection can speed up reads, but it needs to store or trace the contributing grants and sources. When G1 is revoked, the system must recompute from the remaining sources rather than flipping the entire feature off.

In a design that computes projections in the same database, grants, projections, and versions can be updated in the same transaction. If projections are updated asynchronously, latency must be accepted and bounded, with a more authoritative check path for operations requiring fast revocation.

Stripe Entitlements documentation illustrates mapping products to features, notifying on entitlement changes, and retrieving active entitlement lists for in-app provisioning. When integrating, external customers still need to be mapped to the exact internal subject. The documentation also notes that webhook summaries contain at most 10 entitlements; longer lists must be fetched completely via pagination. [Source: Stripe — Entitlements](https://docs.stripe.com/billing/entitlements?dashboard-or-api=api).

Do not treat a page of data missing an item as proof that the entitlement was revoked. Only reconcile absences after confirming the full dataset has been received according to the provider's snapshot semantics. If data can change during pagination and the API does not provide a consistent snapshot, handle the uncertainty and reconcile rather than promising absolute instant accuracy.

### 11.3. Caches must bound both staleness and validity time

Entitlement caches must be keyed by the exact tenant, subject, and feature. If the cache also stores decisions by actor or data scope, those dimensions must also be bound appropriately.

A fixed 15-minute TTL can allow expired or revoked entitlements to be used during that window. You need to design:

- Cache lifetime not exceeding the next time-based transition that has an effect, including grant or source start/end dates.
- Invalidation or versioning for active changes such as revoke, suspend, or block.
- Rules for reading the primary source or performing fresh checks for operations requiring tighter revocation guarantees.
- Handling of cache/service errors; never default to returning `true` on timeout.

Versions are only useful if checking version freshness is also reliable. Reading an old grant and an old version from the same lagging replica does not prove the entitlement has not been revoked. Short token lifetimes limit the staleness window, but do not provide instant revocation for already-issued tokens.

## 12. Modifications, exceptions, and multi-source scenarios

### 12.1. Renewals require new grounds or a versioned modification command

A renewal command must verify that the source permits the new period, the operator's authority, and `expectedGrantVersion`. Extending `valid_until` must not originate from a client-requested number of days or the current timestamp of a retry.

When the catalog changes, existing grants may retain old terms or migrate to new terms per policy. Mapping revisions must be stored and approved migrations implemented; do not silently infer that all legacy customers have a new feature merely because the current mapping is broader.

### 12.2. Cancellations or refunds must affect the exact benefit

Refunding an add-on does not necessarily cancel the base plan. Canceling one source does not mean deleting all of the subject's grants. The handler must locate the exact root source and recompute effective entitlements according to policy.

If a source is shortened or suspended, entitlement reads must reflect the change according to the defined consistency guarantees. Do not only update the invoice or subscription while forgetting to update the grant source state used by the system.

Keeping history of revoked grants supports explainability, replay prevention, and reconciliation. Deleting rows to "clean up" can cause an old notification to re-create the benefit as if for the first time.

### 12.3. Manual grants require clear boundaries

A manual proposal can include:

```text
workspace + feature allowlist + valid_from + valid_until
requester + approver + justification
approval expiration + application count limit + approved data version
```

If policy requires separation of duties, the backend must ensure the requester differs from the approver. The apply command verifies the real identity from the session, not `approvedBy` from the request. Wildcard features or non-expiring entitlements require separate authority if the product permits them.

Access to support systems should not imply unlimited granting privileges. Migrations and recovery jobs also need sources, versions, and audits; an internal script can violate invariants just like a public endpoint.

## 13. Testing logic attack scenarios

Prepare two tenants, each with at least two workspaces. Create a confirmed source, a pending source, an expired source, and a suspended source; have a workspace receive the same feature from two different sources. Prepare regular user actors, workspace admins, support staff, and workloads with differing grant scopes.

| Scenario | Observable outcome required |
| --- | --- |
| Actor tampers with workspace or source ID outside scope | Rejected; no grant created and no out-of-scope source data leaked |
| Tenant A source attached to a grant for tenant B | Cannot commit a cross-tenant relationship |
| Source tied to workspace A but request picks B in same tenant | No grant issued to B |
| Trial worker picks a contract source or a feature outside allowlist | Rejected based on authority and mapping |
| Inject `paid`, `approvedBy`, `state`, `validUntil=null` | No grounds or benefits created from self-declared fields |
| Apply an unapproved manual proposal or one modified after approval | No grant created |
| Grant rights before the source meets business conditions | Not issued merely because checkout or operation was created |
| Same command/key/payload sent multiple times | One effect and the same stored receipt |
| Same key but changed source or expected version | Conflict; new request not executed |
| Same benefit but changed key or event ID | Uniqueness on source–item–feature continues to block duplicate grants |
| Same business key but different validity or terms | Reports conflict or requires modification command; does not silently overwrite |
| Replay trial over multiple consecutive days | Expiration date does not slide with retry timestamps |
| Replay after grant revocation | Grant does not transition back to `ISSUED`; historical receipt does not grant current access |
| Concurrent source grant and revocation | Final state obeys decision order; no usable right remains from an ended source |
| Granting a multi-feature bundle fails on the last feature | Rolls back the entire set in an atomic issuance model |
| Expires at exact `valid_until` while cleanup job has not run | Feature cannot be used at or after the end timestamp |
| Revoke G1 while G2 still grants the same feature | Feature remains usable via G2 if other conditions are met |
| Revoke the last source or block workspace | Feature cannot continue to be used via projection/cache beyond the committed window |
| User without report read permission uses an entitled workspace | Blocked by data authorization checks |
| Feature flag enabled without a valid grant | Cannot use a feature that requires an entitlement |
| Job starts before revocation, publishes result after revocation | Obeys defined check policy at publish/download |
| Old webhook arrives after source-ended event | Does not regress state or restore grant |
| Snapshot missing a paginated page | Does not revoke entitlements merely because they were not in the loaded page |
| Cache or fact source fails | Does not auto-grant; error is handled per policy and observable |

Race condition tests require two real concurrent transactions or clients and a barrier at the contention point. Running twice sequentially does not prove locking or uniqueness works under concurrency.

After transactions finish, reconcile on a consistent snapshot:

```text
no two grants share the same business key

every grant links to the right tenant, workspace, and source

every issued grant has evidence of mapping and terms at issuance

every currently permitted right has at least one still-valid source/grant
    and is not blocked by an applicable deny policy

replays do not alter state, scope, or validity of old grants

projections and caches converge according to published version/time rules
```

## 14. Audit, reconciliation, and design checklist

Audits should record tenant, workspace, issuer, source kind, source ref, source item, feature, validity interval, source version, mapping revision, grant ID, command ID, and before/after states. For exceptions, store links to the proposal and approval.

Business audits of committed changes should accompany the transaction or appropriate outbox. Diagnostic logs before commit are not proof that a grant was successfully issued. Restrict read access to audits and avoid logging tokens, integration secrets, or full sensitive profiles when unnecessary.

Reconciliation should detect grants with invalid sources, grants whose terms exceeded the source at issuance, ended sources where projections still allow access, rights existing only in cache, or out-of-scope manual grants. Distinguish historical grants from active grants to avoid falsely flagging every expired record as a bug.

When fixing discrepancies, use a justified and audited workflow. Do not delete all grants and re-import from an incomplete snapshot; doing so can destroy revocation evidence or open the door to replays.

- [ ] Receiving subject is separated from actor and billing account.
- [ ] Every grant has an authoritative source, source item, and explicit time bounds.
- [ ] Every granting path checks issuer, tenant, target subject, and feature allowlist.
- [ ] Sensitive values come from the server; requests cannot self-confirm payment or approval.
- [ ] Uniqueness on the root benefit protects revoked grants as well.
- [ ] Idempotency checks the fingerprint, without replacing business uniqueness rules.
- [ ] Retries do not extend validity or restore revoked states.
- [ ] Grants, versions, audits, and outbox commit or roll back atomically.
- [ ] Points of use evaluate both actor permissions and effective entitlements.
- [ ] Expiration is checked by time, independent of cleanup jobs.
- [ ] Multiple sources and quantitative rights have explicitly defined combination rules.
- [ ] Webhooks, projections, caches, and long jobs have explicit latency/revocation bounds.
- [ ] Manual grants, renewals, and migrations use dedicated authorized operations.
- [ ] Tests cover ID tampering, replay, step skipping, concurrency, and mid-transaction failures.

An entitlement grant is protected when it has the **right source, right subject, right feature, right scope, and right validity period**. The system must preserve those conditions from issuance through usage, while remaining able to explain every time a right begins, changes, or ends.
