# Partner data ownership — Partner data ownership boundaries

In partner integrations, a valid API key only identifies the caller. Deciding whether to allow reading or modifying data also depends on tenant, per-object relationships, individual fields, business state, and permission validity at the moment the operation executes.

This lesson belongs to the **Partner Integrations** chapter within the business logic security scope of module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**. The focus is translating "partner data" into enforceable business invariants to prevent cross-data reads, price tampering, self-approval, ownership hijacking, and duplicate request application.

After this lesson, learners will be able to:

- Distinguish data providers, authoritative confirmers, and authorized data consumers.
- Design permission boundaries by tenant, partner, object, and attribute.
- Combine state machines, transactions, concurrency controls, and idempotency to maintain those boundaries.
- Identify logic-attack test cases across APIs, webhooks, and background jobs.

## 1. "Ownership" must be translated into explicit permissions

In this lesson, **ownership is a technical control relationship over data**. A column named `owner_partner_id` does not by itself settle commercial ownership or data usage rights. Those matters must be specified separately in policies and integration agreements.

A single record can hold data from multiple parties and be subject to different kinds of permissions:

| Aspect | Question to answer | Example |
|---|---|---|
| Data source | Who submitted or generated this value? | Partner submits available stock quantity |
| Authoritative party | Who is authorized to confirm official values? | Platform approves selling price |
| Tenant boundary | Which organization scope does the data belong to? | Same partner integrating with two distinct merchants |
| Technical ownership | Which partner may operate on the record? | Partner A manages offer A-01 |
| Field read/write rights | Which attributes may be viewed or edited? | Can edit stock, cannot edit approval status |
| Delegation | Who may act on behalf, and for how long? | Operations partner may only read a subset of attributes |
| Data lifecycle | When partnership ends, how do access and copies change? | Halt new exports, handle stored data per policy |

Three dangerous assumptions are:

1. "Because the partner created the record, they can edit every field."
2. "Read access implies export, sharing, or deletion rights."
3. "Because access existed earlier, already-queued tasks are always allowed to run."

Every permission must be described by **subject, action, resource, attributes, and conditions**, rather than bundled into an `isOwner` flag.

## 2. Running example: supplier offers

Suppose the platform serves multiple tenants that are merchants. Each tenant can integrate with multiple suppliers, and one supplier can serve multiple tenants.

The `partner_offer` object represents a supplier's offer within a tenant:

~~~text
tenant_id             = T1
owner_partner_id      = PARTNER_A
external_offer_id     = SKU-42
partner_sku           = A-RED-42
available_quantity    = 120
proposed_unit_price   = 150000
approved_unit_price   = 159000
state                 = ACTIVE
version               = 7
owner_epoch           = 1
~~~

Business rules for the example:

- A may update stock on offers owned by A in T1 while both the integration and the offer are active.
- A may propose prices via a separate flow; a proposed price is not yet an approved price.
- The platform controls `approved_unit_price` and approval state transitions.
- A must not directly modify `tenant_id`, `owner_partner_id`, `owner_epoch`, or approved prices.
- B may use the same `external_offer_id = SKU-42`, but it is a distinct record.
- A's permissions in T1 do not extend to T2.

The permission matrix must be defined before implementing endpoints:

| Data or operation | Owning partner | Shared partner | Authorized platform |
|---|---|---|---|
| Partner SKU | Read; edit via allowed flow | Read if grant includes field | Manage per policy |
| Available quantity | Read; update when eligible | No write by default | Adjust via separate business flow |
| Proposed price | Submit proposal | No read by default | Read and process proposals |
| Approved price | Read if published | Read if granted | Modify via approval flow |
| Approval state | Read published portion | No default access | Transition per state machine |
| Tenant, owner | Cannot change directly | Cannot change | Only via controlled transfer flow |
| Internal risk score | No read access | No read access | Authorized internal principals only |

"Authorized platform" is itself an authorization condition—it does not mean every staff account or internal service has access.

## 3. Abuse vectors to recognize

### 3.1. Swapping identifiers to access another party's data

This endpoint can still be vulnerable even when requiring a token with scope `offers:write`:

~~~http
PATCH /partner/offers/8ca4d121-67b0-4d21-a168-f51c31f2f010/inventory
Authorization: Bearer <token-of-A>
Content-Type: application/json

{
  "availableQuantity": 50,
  "expectedVersion": 7
}
~~~

If the server simply calls `findById(offerId)` and updates, A can substitute B's ID. Hard-to-guess UUIDs do not replace authorization checks.

OWASP classifies permitting operations on out-of-scope objects as **Broken Object Level Authorization**; checks must bind to the specific action and object. [OWASP API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

### 3.2. Modifying sensitive fields on one's own object

A sends its own valid ID, but includes extra fields:

~~~json
{
  "availableQuantity": 50,
  "expectedVersion": 7,
  "ownerPartnerId": "PARTNER_B",
  "approvedUnitPrice": 1,
  "state": "ACTIVE"
}
~~~

Record-level ownership checks remain insufficient if the server automatically binds the entire body onto the entity.

OWASP distinguishes property-level flaws as **Broken Object Property Level Authorization**: applications must control both readable and modifiable fields. [OWASP API3:2023](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

### 3.3. Abusing external identifiers

Two partners both use code `SKU-42`. A consumer looks up the record with:

~~~sql
SELECT *
FROM partner_offer
WHERE external_offer_id = :externalOfferId;
~~~

A validly signed webhook from A can still overwrite B's data if the mapping query lacks scope.

The proper lookup key must include at least:

~~~text
(tenant_id, partner_id, external_offer_id)
~~~

If a partner has multiple integration accounts and external codes are unique only per account, include `partner_account_id` or `integration_id` in the scope. Scope must mirror the actual namespace of the code issuer.

### 3.4. Using stale or shared permissions to hijack ownership

A job is created while A holds permission, but executes after the integration is revoked. Or B holds a read grant and sends a request changing `owner_partner_id` to B.

Neither case can be solved solely by authenticating the initial request. The system must manage permission lifecycles and recheck wherever business effects are applied.

## 4. Write business invariants before writing controllers

For the example stock-update flow, the following invariants apply:

| Code | Invariant |
|---|---|
| INV-01 | Every read, write, and external-code mapping stays within the server-verified tenant |
| INV-02 | Direct stock updates apply only to records owned by the calling partner |
| INV-03 | The integration must be active at the data-write decision point |
| INV-04 | Stock-update bodies cannot change owner, tenant, approved price, or approval state |
| INV-05 | Offers allow stock updates only in policy-permitted states |
| INV-06 | Updates rely on a valid version; concurrent requests cannot silently overwrite each other |
| INV-07 | Re-received business events must not produce a second side effect |
| INV-08 | Read grants or webhook permissions do not imply transfer, delete, or re-sharing rights |
| INV-09 | After transfer or revocation, stale permissions cannot apply queued work |

A general authorization decision model:

~~~text
allow =
  authenticated_principal
  AND verified_tenant_context
  AND active_integration
  AND required_scope
  AND (direct_owner_relation OR matching_active_grant)
  AND allowed_action
  AND allowed_fields
  AND allowed_business_state
  AND current_authorization_generation
~~~

In this lesson's direct stock-update endpoint, the `matching_active_grant` branch is unsupported: the caller must be the technical owner. If delegated writes are supported later, define a dedicated policy for that action; do not loosen all ownership checks.

Scopes describe credential capability groups. Ownership or grant relations describe specific resources. State machines describe when an action is meaningfully valid. All three layers participate in the decision.

## 5. Separate integration lifecycle from data lifecycle

Integrations and offers have two independent state machines.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: Verify and provision access
    ACTIVE --> SUSPENDED: Suspend
    SUSPENDED --> ACTIVE: Review and reinstate
    PENDING --> REVOKED: Cancel registration
    ACTIVE --> REVOKED: Terminate access
    SUSPENDED --> REVOKED: Terminate access
    REVOKED --> [*]
~~~

In this model, a `REVOKED` integration cannot be reopened directly. If partnership resumes, the provisioning flow creates a new authorization generation.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_REVIEW: Partner submits for review
    PENDING_REVIEW --> ACTIVE: Platform approves
    PENDING_REVIEW --> DRAFT: Changes requested
    ACTIVE --> SUSPENDED: Platform pauses
    SUSPENDED --> ACTIVE: Platform permits activity
    ACTIVE --> ARCHIVED: End offer
    SUSPENDED --> ARCHIVED: End offer
    ARCHIVED --> [*]
~~~

Partners must not use the stock-update endpoint to move `DRAFT` to `ACTIVE`. An `ACTIVE` offer likewise forbids updates if the owner's integration is `SUSPENDED`.

Price changes need a separate proposal and approval workflow. If new proposals must not affect currently active prices, store proposals separately from approved prices and record which proposal version was approved. Do not apply generic JSON merges across both kinds of data.

## 6. Data model preserving ownership boundaries

The PostgreSQL example below illustrates only the relevant tables. Tenant, partner, authentication account catalogs, and foreign keys to them belong to the platform core.

~~~sql
CREATE TABLE partner_integration (
    tenant_id      UUID NOT NULL,
    partner_id     UUID NOT NULL,
    status         VARCHAR(16) NOT NULL,
    authz_epoch    BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, partner_id),
    CHECK (status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'REVOKED')),
    CHECK (authz_epoch > 0)
);

CREATE TABLE partner_offer (
    id                    UUID PRIMARY KEY,
    tenant_id             UUID NOT NULL,
    owner_partner_id      UUID NOT NULL,
    external_offer_id     VARCHAR(128) NOT NULL,
    partner_sku           VARCHAR(128) NOT NULL,
    available_quantity    INTEGER NOT NULL,
    proposed_unit_price   NUMERIC(19, 2),
    approved_unit_price   NUMERIC(19, 2),
    state                 VARCHAR(24) NOT NULL,
    version               BIGINT NOT NULL DEFAULT 0,
    owner_epoch           BIGINT NOT NULL DEFAULT 1,

    FOREIGN KEY (tenant_id, owner_partner_id)
        REFERENCES partner_integration (tenant_id, partner_id),

    UNIQUE (tenant_id, owner_partner_id, external_offer_id),
    UNIQUE (tenant_id, id),

    CHECK (available_quantity >= 0),
    CHECK (proposed_unit_price IS NULL OR proposed_unit_price >= 0),
    CHECK (approved_unit_price IS NULL OR approved_unit_price >= 0),
    CHECK (version >= 0),
    CHECK (owner_epoch > 0),
    CHECK (state IN (
        'DRAFT', 'PENDING_REVIEW', 'ACTIVE', 'SUSPENDED', 'ARCHIVED'
    ))
);
~~~

Rationale behind these choices:

- `tenant_id` enforces the organization boundary; `owner_partner_id` preserves the partner relationship within that tenant.
- Composite foreign key prevents linking an offer to an unregistered tenant–partner pair.
- Namespaced unique constraint lets A and B share identical external codes without record confusion.
- `version` detects concurrent data updates.
- `authz_epoch` marks the integration's authorization generation.
- `owner_epoch` marks the record's ownership generation, useful during transfers or handling stale jobs.

Epoch columns take effect only when incremented at the right transitions and compared wherever operations apply. They do not automatically revoke credentials or jobs.

Foreign keys do not verify that an integration is `ACTIVE`. Check constraints do not know who is calling the API. Those conditions must still be enforced in the business layer or via specifically designed database mechanisms.

For child tables, use composite foreign keys such as `(tenant_id, offer_id)` referencing `(tenant_id, id)`, rather than linking only by `offer_id` and assuming the tenant always matches.

### 6.1. Queries must express authorization scope

For direct updates by the owner:

~~~sql
SELECT id, available_quantity, state, version, owner_epoch
FROM partner_offer
WHERE tenant_id = :verifiedTenantId
  AND owner_partner_id = :authenticatedPartnerId
  AND id = :offerId
FOR UPDATE;
~~~

Never let the request body decide the first two parameters. If the URL allows selecting a tenant, the server must verify the subject holds an active integration relationship with that tenant.

This scoping must also appear in list, search, count, export, attachment download, and batch processing queries. Getting the detail endpoint right does not guarantee search endpoints are safe.

### 6.2. Row-level security as an additional layer

PostgreSQL Row-Level Security can supplement row isolation. Check the application's database role: superusers and roles with `BYPASSRLS` bypass RLS; table owners also bypass it unless `FORCE ROW LEVEL SECURITY` is applied. [PostgreSQL 16 — Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html).

If policies rely on connection context, the context must be safely set by the server, scoped to the transaction, and never leak to other requests across a connection pool. RLS also does not replace field-write checks, approval state checks, or idempotency.

## 7. Java illustration: updating stock in one transaction

The following snippet illustrates a Spring-style service structure, not a standalone program. Repositories, exceptions, policies, audit, and outbox are application components to be implemented.

Assumptions:

- `PartnerPrincipal` is created after credentials are verified and mapped to server-managed tenant, partner, scopes, and authorization generation.
- Endpoints use dedicated DTOs configured to reject undeclared JSON properties. Never bind requests directly into entities.
- The `@Transactional` method is invoked through the application's transaction mechanism; rejection exceptions below trigger rollback.
- Repositories share the same database transaction and lock rows via `SELECT ... FOR UPDATE`.

~~~java
public record StockChange(
        int availableQuantity,
        long expectedVersion
) {}

public record PartnerStockView(
        UUID offerId,
        int availableQuantity,
        long version
) {}

@Transactional
public PartnerStockView changeStock(
        PartnerPrincipal principal,
        UUID offerId,
        StockChange command
) {
    policy.requireScope(principal, "offers:inventory:write");

    if (command.availableQuantity() < 0
            || command.expectedVersion() < 0) {
        throw new InvalidCommandException();
    }

    UUID tenantId = principal.verifiedTenantId();
    UUID partnerId = principal.partnerId();

    // Always lock the integration before locking the offer.
    Integration integration = integrations
            .lockByTenantAndPartner(tenantId, partnerId)
            .orElseThrow(AccessDeniedException::new);

    if (integration.status() != IntegrationStatus.ACTIVE
            || integration.authzEpoch() != principal.authzEpoch()) {
        throw new AccessDeniedException();
    }

    Offer offer = offers
            .lockOwnedOffer(tenantId, partnerId, offerId)
            .orElseThrow(ResourceNotFoundException::new);

    if (offer.state() != OfferState.ACTIVE) {
        throw new InvalidBusinessStateException();
    }

    if (offer.version() != command.expectedVersion()) {
        throw new VersionConflictException();
    }

    long previousVersion = offer.version();
    offer.changeAvailableQuantity(command.availableQuantity());

    // Execute scoped UPDATE; increment version exactly once.
    int affected = offers.updateStock(
            tenantId,
            partnerId,
            offer.id(),
            offer.ownerEpoch(),
            previousVersion,
            offer.availableQuantity()
    );

    if (affected != 1) {
        throw new VersionConflictException();
    }

    long newVersion = previousVersion + 1;

    audit.appendStockChanged(
            principal, offer.id(), previousVersion, newVersion
    );

    outbox.appendStockChanged(
            tenantId, partnerId, offer.id(), newVersion
    );

    return new PartnerStockView(
            offer.id(), offer.availableQuantity(), newVersion
    );
}
~~~

The `updateStock` contract can be implemented with parameterized SQL:

~~~sql
UPDATE partner_offer
SET available_quantity = :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND owner_partner_id = :partnerId
  AND id = :offerId
  AND owner_epoch = :ownerEpoch
  AND version = :expectedVersion
  AND state = 'ACTIVE';
~~~

The example holds row locks to verify state and write within the same transaction. Version and ownership conditions in the `UPDATE` statement further enforce the write contract; never ignore the affected row count.

Success audits and outbox records are persisted alongside the stock change. Outbox publishers may redeliver events, so consumers still need duplicate protection. Never call external partner APIs while holding transaction locks.

The response returns only three approved fields. Returning the whole entity ties read permissions to whatever columns are added in the future.

This snippet focuses on ownership and concurrency control. It does not yet persist results by idempotency key; a retry with an old version may receive a conflict error. If the API contract requires returning the prior result on retry, add the mechanism from Section 9.

## 8. Permission revocation and the check-to-write gap

An easily overlooked scenario:

~~~text
t1: Request reads integration status as ACTIVE.
t2: Administrator revokes the integration.
t3: Request proceeds to write stock using the check result from t1.
~~~

Adding `@Transactional` alone does not prevent this scenario. Synchronization between the revocation flow and write flows is required.

In the example, both flows lock the same `partner_integration` row before making changes:

| Flow | Steps within transaction |
|---|---|
| Stock update | Lock integration → verify status and epoch → lock offer → verify and write → commit |
| Integration revocation | Lock integration → set REVOKED and increment authz_epoch → write audit/outbox → commit |

Within one database and with every write path following this rule:

- If revocation commits first, subsequent updates observe the revoked integration and are rejected.
- If the update acquires the lock first, revocation waits; that update completes prior to revocation taking effect at commit.

This is a concrete definition of effective ordering. If the product requires halting operations the instant an operator clicks revoke, a different mechanism and operational contract are needed; do not claim row locking satisfies that requirement.

Locking a single integration row for every write can become a bottleneck. This is an easily verified illustrative approach; high-throughput systems can use alternative designs so long as they still prove ordering between revocation and business effects.

In distributed systems, row locks in the HTTP-receiving service do not protect another service's database. Consumers applying changes must recheck permissions or fencing tokens where writes occur. Define clearly which effects committed prior to revocation are kept and which unexecuted effects must be cancelled.

## 9. Webhooks, idempotency, and event ordering

A valid webhook signature proves the message matches a verified credential. It does not prove the sender may modify arbitrary resources or that the event remains valid in the current state.

### 9.1. Event-processing pipeline

~~~mermaid
flowchart TD
    A[Receive message] --> B[Verify credential or signature]
    B --> C[Map tenant and partner from trusted config]
    C --> D[Check integration and authz epoch]
    D --> E[Look up resource in proper namespace]
    E --> F[Check owner or matching grant]
    F --> G[Check fields, state, and source version]
    G --> H[In transaction: inbox, mutate data, audit, outbox]
    H --> I[Commit and return result]
~~~

Early checks can reject malformed requests, but mutable permission checks and resource versions must be reconfirmed inside the transaction applying the data.

The body may contain `partnerId` for consistency cross-checks. That value must never select which party owns the credential. Header-based routing must also match server authentication configuration.

If no external-code mapping exists yet, never assume another party's record belongs to the sender. Creation endpoints, if supported, require separate creation permissions and assign tenant and owner from trusted context.

### 9.2. Deduplication keys need scope

An example inbox key:

~~~text
(tenant_id, partner_id, event_id)
~~~

If `event_id` is unique only per account or source, include that source identifier. Also store:

~~~text
event_type
resource_binding
payload_fingerprint
received_at
applied_at
authorization_epoch_at_acceptance
owner_epoch_at_acceptance
result_reference
~~~

The "at acceptance" epochs are recorded by the server after verification, never trusted from sender-declared values.

`payload_fingerprint` is computed from a canonical representation of business-significant data, including operation type and target resource. Do not treat two JSON payloads differing only in whitespace as different operations; nor omit fields that can alter business outcomes.

Processing rules:

| Case | Expected outcome |
|---|---|
| New key, valid permissions and state | Apply once and store result |
| Same key, same fingerprint | No new side effects; return prior result if still permitted to read |
| Same key, different fingerprint | Reject as conflict, log investigative signal |
| Two concurrent requests, same key | Unique constraint arbitrates; only one transaction applies |
| Same `event_id`, different tenant or partner | Distinct namespaces, must not cross-return results |
| Permissions revoked | Do not use idempotency record to bypass current permission checks |

One implementation inserts the inbox record, applies business logic, writes the result, and appends to the outbox in one transaction. Upon a unique conflict, the losing transaction handles it per library/database semantics and reads the committed result rather than continuing business writes. If the first transaction rolls back, a retry can still process normally.

Never mark "processed" in a separate transaction before updating business data. A crash between two transactions can mark an event complete when the business change never happened.

Inbox or idempotency retention must span the committed retry/replay window. Deleting deduplication records allows old events to be reaccepted as new; critical operations require durable business identifiers or watermarks.

### 9.3. Idempotency does not resolve out-of-order events

Suppose two snapshot events for the same offer are:

~~~text
source_version = 21, available_quantity = 40
source_version = 20, available_quantity = 90
~~~

If event 20 arrives later, it must not overwrite snapshot 21 merely because it has a new event ID.

Distinguish between:

- **Full snapshot:** newer versions can be accepted and older ones ignored; skipping gaps is valid only if the source contract permits it.
- **Delta:** a "subtract 5" event is not equivalent to a snapshot. If strict ordering is required, wait on missing versions, fetch fresh state, or reconcile; do not skip missing events and treat the result as accurate.
- **Timestamp:** does not guarantee ordering when clocks skew or events share timestamps.

A partner's `source_version` and internal `version` are two distinct concepts. Source versions must bind to the exact resource and binding generation; a large number grants no right to overwrite another party's record.

## 10. Scoped sharing and ownership transfer

### 10.1. Grants are not ownership transfers

A read grant for B should explicitly state:

~~~text
tenant             = T1
resource           = offer-01
grantee            = PARTNER_B
actions            = [READ]
readable_fields    = [partner_sku, available_quantity]
valid_until        = expiration timestamp
grant_epoch        = current generation
status             = ACTIVE
~~~

The server verifies the grantor's authority, grantee's integration status, expiration, and allowed attributes. B cannot expand the grant or re-share without delegation authority.

A read grant must not work on stock-update endpoints. When APIs accept dynamic filters or field lists, the server must verify every requested field lies within the allowed set. Also control filters and sorts so hidden field values cannot be inferred from search results.

### 10.2. Transferring ownership is a separate business workflow

Never offer shortcuts like:

~~~http
PATCH /partner/offers/offer-01

{"ownerPartnerId": "PARTNER_B"}
~~~

A transfer workflow can consist of:

1. Create a request specifying tenant, resource, current owner, target owner, reason, and expected version.
2. Collect approvals per policy; if separation of duties applies, the requester cannot self-approve.
3. In a transaction, lock involved integrations in a stable order, then lock the resource.
4. Reverify approvals, state, version, current owner, and target party's eligibility to receive data.
5. Resolve external-code namespace conflicts, update ownership, and increment `owner_epoch` and `version`.
6. Invalidate or review old grants; write audit and outbox in the same transaction.
7. After commit, handle caches, search indexes, and pending tasks; execution points must still compare epochs.

Do not hardcode a fixed approval count as a universal rule; approval thresholds are policies driven by business impact.

If B already has `SKU-42` in the same tenant, define new mapping rules before transferring. Never overwrite old records or "upsert for convenience."

Define separately which data follows the resource and which remains tied to A, such as source history or unpublished commercial proposals. Transferring technical ownership does not grant B access to all of A's history.

Changing owners and changing tenants are also distinct operations. This example permits transfers only between partners within the same tenant; cross-tenant transfers require separate design and approval.

## 11. Ownership must follow data outside the database

### 11.1. Caches and search indexes

A cache key containing only `offerId` is insufficient for permission-dependent responses. Keys or serve-time checks must consider tenant, partner or grant, field sets, and relevant authorization generations.

An owner view cache key might look like:

~~~text
partner-offer:{tenantId}:{partnerId}:{offerId}:{authzEpoch}:{viewPolicyVersion}
~~~

This illustrates only the owner view. Grant-based views must also consider grant and ownership generations. If permissions are revoked yet caches continue serving against stale contexts without revalidating, adding epochs to keys still does not solve the problem.

Search indexes must store tenant labels and permission relationships sufficient to filter before returning results. Hit counts, snippets, and autocomplete suggestions can also leak data.

### 11.2. Exports, batches, and downloads

- Export jobs must record the requesting subject, tenant, data scope, and permission version; reverify at execution and download times.
- Export files must not be placed in shared locations protected only by hard-to-guess URLs.
- Issued pre-signed URLs may remain usable until expiry depending on storage mechanics. If immediate revocation is required, use an authorization-checking download gateway or appropriate invalidation.
- Batch endpoints must explicitly define all-or-nothing versus per-item results. Never mutate unauthorized records and only afterward return a generic error.
- Attachment metadata must carry tenant and resource boundaries; knowing a storage object key is not proof of download authorization.

### 11.3. Offboarding

Offboarding workflows must define at least:

- Halting reads, writes, webhooks, and new data distribution.
- Revoking or rotating credentials per design; incrementing authorization epochs to invalidate stale work when required.
- Stopping or re-evaluating pending jobs, retries, sync schedules, and related grants.
- Handling caches, replicas, exports, and data retention per defined policy.
- Recording what data was shared and procedures for copies outside the system.

Revoking access does not equate to deleting all data. Nor should systems promise that changing integration status automatically deletes copies partners already downloaded.

## 12. Auditing to reconstruct authorization decisions

Success audits need enough information to answer: who did what, under what authority, to which record, at which version?

~~~text
request_id / correlation_id
actor_type and actor_id
tenant_id and partner_id
resource_type and resource_id
action
authorization_basis: DIRECT_OWNER or grant_id
authz_epoch and owner_epoch
previous_version and new_version
changed_field_names
outcome and reason_code
event_id or idempotency_reference if present
~~~

Do not log tokens, secret keys, or full sensitive payloads. If before/after values must be kept, define which fields are stored, who may read them, and retention periods.

Success audits should commit alongside business mutations. Logs for denied operations require a separate mechanism since business transactions roll back; never assume audit rows inside a failed transaction survive.

Signals worth monitoring include:

- One credential probing multiple out-of-scope IDs.
- Frequent request bodies containing `ownerPartnerId`, `approvedUnitPrice`, or `state` on stock endpoints.
- Same idempotency key with different fingerprints.
- Jobs or webhooks repeatedly using stale epochs after revocation or transfer.
- Unusual spikes in exports or data access attempts.

Logs provide investigative evidence; they do not replace enforcement checks at read and write sites.

## 13. Logic-attack testing matrix

The table below specifies tests to build during implementation. Check not just HTTP status codes, but also database state, success audits, outbox entries, and side effects.

| Scenario | Required outcome |
|---|---|
| A updates A's stock in T1, valid version | Succeeds; increments version once; price and ownership unchanged |
| A uses B's offer ID in T1 | Rejected; no data changes or success events emitted |
| A in T1 uses an ID from T2 | No cross-tenant read or write |
| Body declares another tenant or partner | Auth context unchanged; rejected if violating request contract |
| A adds approved price or owner fields | Request rejected by schema; protected fields unchanged |
| A edits stock while offer is pending review | Rejected by state machine |
| Valid scope but integration is SUSPENDED | Rejected |
| A and B share identical external code | Each party's webhook maps only records in its own namespace |
| B holds READ grant but calls stock update | Rejected |
| Grant allows two fields but internal field requested | No out-of-grant data returned |
| Two requests share same `expectedVersion` | Only one succeeds; the other conflicts |
| Replay same event and payload | No second side effect |
| Replay same event with different payload | Conflict; no business change |
| Same `event_id` from another partner | Does not receive first partner's result or resource |
| Stale snapshot arrives after newer snapshot | Does not revert data to older source version |
| Revocation commits before update transaction | Update transaction rejected |
| Update acquires lock before revocation request | Update commits first; revocation takes effect afterward per contract |
| Job queued prior to ownership transfer | Cannot write using old ownership epoch |
| Failure between business write and outbox write | Transaction rolls back; retry can safely reprocess |
| Replay after permissions revoked | Idempotency record does not expose results no longer permitted |
| Export created before, downloaded after revocation | Download mechanism enforces published revocation policy |
| Batch contains both permitted and unauthorized IDs | Follows atomic or partial contract; no unauthorized writes |

Concurrency tests must use at least two real transactions, synchronized via barriers or latches. Calling two functions sequentially or inserting random sleeps does not prove locking and commit ordering.

If RLS is used, test using the exact database role the application runs under, not just a database administrator account.

## 14. Decisions to finalize before implementation

An ownership design is ready to implement once these questions are answered clearly:

1. What is the exact namespace of each external identifier?
2. Who holds authority over each field; which fields are only proposals?
3. Does each action require direct ownership or allow grants?
4. Where and in which transaction are state and version preconditions confirmed?
5. At what exact moment does revocation take effect; how are in-flight tasks handled?
6. How long are deduplication markers kept, and how are out-of-order events handled?
7. How do transfers affect history, grants, namespaces, and pending work?
8. Which caches, exports, and replicas may persist after permissions change?

For the example in this lesson, the target outcome is concrete: A can update stock only for A's offers within the verified tenant while both integration and record allow it; A cannot use the same request to alter approved prices, self-approve, or transfer ownership. Those constraints must continue holding across retries, transaction contention, late webhooks, and partner-relationship changes.
