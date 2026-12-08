# File download entitlement — Business Entitlement to Download Files

## 1. Objectives and Scope

**File download entitlement** is the business authorization permitting a subject to download a file or set of file versions under defined conditions. Conditions may derive from paid orders, content licenses, service plans, record permissions, approval decisions, or time-bound share grants.

In the **File Business Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, this lesson focuses on preserving those conditions against spoofing, step-skipping, repeated requests, and concurrent operations. A successfully uploaded file or a logged-in user is insufficient to grant a download.

After this lesson, learners will be able to:

- Distinguish ownership, entitlement, download sessions, and URL-based access capability.
- Model download rights by tenant, subject, file, version, time window, and grant source.
- Protect payment, approval, download-limit, and revocation conditions.
- Use transactions, state machines, and idempotency to prevent duplicate consumption or quota bypass.
- Design gateways, signed URLs, caching, and HTTP Range aligned with business commitments.
- Test access paths that could bypass entitlement decisions.

Figures, state machines, schemas, and code snippets below are **illustrative designs**. They must be tailored to product policies; in particular, explicitly define what event counts as one "download."

## 2. Four Concepts That Must Not Be Collapsed Into One

| Concept | Question Answered | Example |
|---|---|---|
| Ownership | Who manages the document and what context does it belong to? | Invoice belongs to Company A's reimbursement record |
| Entitlement | Who may receive the content, on what basis, and under what conditions? | Buyer may download purchased document bundle for 30 days |
| Download session | Which specific execution attempt is currently authorized? | One session for Lan, pinned to version V3, expiring in 10 minutes |
| Transport-layer access capability | How are bytes served? | Authenticating gateway or signed URL for an object |

A business owner may be blocked from downloading while a file is quarantined. A non-owner may still download via a valid grant. A holder of a signed URL can fetch bytes during the URL's validity window even if the application does not re-authenticate them on each storage request.

Therefore, never use any single one of these expressions as the entire policy:

```text
logged in
file.owner_id == actor.id
order exists
file.state == READY
knows file_id
valid signed URL
```

Each condition solves only part of the problem. Entitlement must bind to the specific action, specific object, and current context.

## 3. Running Scenario and the "Download Count" Contract

Consider a multi-tenant platform selling technical documents to enterprises:

- Order O101 of tenant A has line item L1 purchasing document F1.
- Only backend-verified valid payment status creates download rights.
- Entitlement applies to version V3 of F1, without automatically including future versions.
- Buyers may activate up to three download sessions within a 30-day window.
- Unactivated sessions expire after 60 seconds; activated sessions last at most 10 minutes and never exceed entitlement expiration.
- Within a session, clients may retry or use HTTP Range; individual transfer requests do not consume extra activations.
- If entitlement is revoked, new download requests through the gateway must be blocked.
- System administrators do not inherently receive content on behalf of buyers.

Here, the product counts **approved session activations**, without promising to count "how many times the user received the complete file." Activation is recorded by an intentional POST command. GET/HEAD requests to transfer or inspect content do not automatically deduct extra counts.

This contract must be communicated to users. If the network drops after activation, the system allows resuming within the same unexpired session; it does not auto-create a new session or refund counts because completion logs were absent.

For internal record files without download limits, activation budgets can be omitted. However, tenant, object-level permissions, state, and revocation checks must still remain.

## 4. Business Invariants That Must Always Hold

| Invariant | Enforcement Consequence |
|---|---|
| Entitlement has defined subject and tenant | Identity and tenant verified server-side; never taken from download params as authority |
| Granting basis must be valid | Never grant access merely because client reports payment success or sends `approved=true` |
| Rights bind to exact resource and version scope | Buying F1/V3 does not allow downloading F2 or V4 |
| Grants never override active deny conditions | Locked accounts, quarantined files, or revoked sources can block downloads |
| Metadata read access does not include byte receipt | Protect `file.download` and preview paths carrying equivalent content |
| Budget cannot be exceeded under concurrency | Reserve, consume, and release reservations via conditional transactions |
| Retries of same intent consume no extra counts | Idempotency bound to actor, operation, and specific request |
| Each session serves only authorized content | Pin immutable version; never look up "latest" arbitrarily during transfer |
| Live sessions cannot bypass revoked rights | Gateway re-checks policy; direct URLs require an accepted risk window |
| Issuing a URL does not prove download completion | Auditing distinguishes allow, activate, stream start, and observed outcomes |
| No auxiliary endpoint bypasses entitlement | HEAD, Range, previews, CDNs, and storage origins cannot become backdoors |

OWASP recommends deny-by-default and per-request authorization checks, including authorization for the exact accessed object. The invariant table above applies that principle specifically to downloads. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## 5. Designing the Entitlement Decision

### 5.1. A Decision Requires Multiple Inputs

A decision may be expressed as:

```text
allow_download(actor, file_version, session, now) =
    actor is authenticated and active
    AND tenant context is permitted
    AND valid entitlement basis exists
    AND entitlement covers exact file, version, action, and purpose
    AND actor's relationship to entitlement subject remains valid
    AND file and containing record permit serving
    AND session is valid if action requires a session
    AND no higher-priority deny condition applies
```

For creating or activating a session, add the corresponding budget check. For GET on an already-activated session, verify the session validly consumed a count; **do not require remaining count > 0**. Failing to distinguish these two cases blocks the final session right after it consumes the last activation.

Validity windows should have clear semantics, for example:

```text
valid_from <= now < valid_until
```

Use timestamps from a trusted source and appropriate timezone/instant types. Never let client-sent timestamps decide whether rights have expired.

### 5.2. Granting Bases Must Come From Authoritative Sources

| Source | What Must Be Verified |
|---|---|
| Order | Exact buyer/organization, exact line item, accepted payment state, and refund policy |
| Subscription plan | Exact plan, validity window, covered content, and suspension state |
| Business record | Membership, record relationship, record state, and permission to receive content type |
| Approval | Exact request, object, version, recipient, and approval expiration |
| Share grant | Exact action, recipient, duration, version, and revocation status |

Never treat a redirect back from a payment gateway as proof of payment. The backend verifies information from the configured payment source and links results to the exact order/line item. A client-sent `PAID` status never creates entitlement.

Post-refund behavior depends on the product contract: full revocation, revoking unused portions, or retaining issued grants. Define this policy upfront; never let logic emerge accidentally from whether a table still contains rows.

### 5.3. Rights Granted to Groups or Enterprises

An entitlement granted to a tenant or group does not mean every account ever in that group keeps access forever. As each request arrives, verify current membership or a standalone grant defined by the product.

Store `subject_type` and `subject_id` explicitly; never compare every subject type against one `userId` column. Group-member rights may differ from individual buyer rights.

If cross-tenant sharing is allowed, build a dedicated flow with explicit recipients and scope. Never remove tenant checks on general endpoints to accommodate an exception.

## 6. Minimal Data Model

### 6.1. Persistent Entitlement

A `download_entitlement` record may contain:

| Group | Illustrative Fields |
|---|---|
| Identity | `tenant_id`, `entitlement_id` |
| Subject | `subject_type`, `subject_id` |
| Resource | `file_id`, `version_scope`, `action` |
| Grant source | `source_type`, `source_id`, `source_line_id`, `source_version` |
| Timing | `valid_from`, `valid_until` |
| State | `state`, `revoked_at`, `reason_code` |
| Concurrency | `security_epoch`, `version` |
| Budget | Reference to budget or ledger per product-defined scope |

`version_scope` must have enforced semantics: a specific version, a list of released versions, or a release-coverage rule. Never store the string `"ALL"` and implicitly treat it as all content plus all future updates.

One source can spawn multiple valid entitlements, such as a multi-document bundle. Deduplication constraints must key on the business key of the **intended grant**, such as tenant, source, line item, subject, action, and content scope. Avoid overly broad unique constraints that block legitimate bundle grants.

### 6.2. Short-Lived Download Session

`download_session` includes:

- Tenant, session ID, entitlement ID, and authorized actor.
- File ID, file version ID, and server-managed immutable storage link.
- State `ISSUED`, `ACTIVE`, `EXPIRED`, or `REVOKED`.
- Checked security epoch, issuance time, activation deadline, and serving deadline.
- Reservation/charge ID plus version for conditional updates.
- Idempotency key or reference to idempotency handling record.
- Traceability markers and concurrency/bandwidth limits if applicable.

Session IDs should be unpredictable yet still undergo authorization checks. Never treat them as sole secrets sufficient to serve bytes in an account-bound gateway model.

If using opaque tokens to delegate access to unauthenticated users, that is a separate capability model. It requires sufficient entropy, secret protection, expiration, revocation, and recipient contracts; never describe a bearer token as identity-bound.

### 6.3. Budgets and Referential Integrity

Budget example:

```text
activation_limit = 3
used_activations = 1
reserved_activations = 1

used_activations + reserved_activations <= activation_limit
```

Enforce non-negative constraints, unique ledger keys per reservation/charge, and consistent tenant links across entitlement, session, and file. If file IDs are unique only within a tenant, foreign keys must include tenant.

Storage location is not a public input. Download APIs resolve it from verified file versions rather than accepting `bucket` or `objectKey` from requests.

## 7. State Machines for Entitlements and Sessions

### 7.1. Entitlement Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING: Awaiting grant source
    PENDING --> ACTIVE: Source verified valid
    PENDING --> CANCELLED: Source ineligible
    ACTIVE --> SUSPENDED: Suspended
    SUSPENDED --> ACTIVE: Validly restored
    ACTIVE --> EXPIRED: Validity window ended
    SUSPENDED --> EXPIRED: Validity window ended
    ACTIVE --> REVOKED: Revoked
    SUSPENDED --> REVOKED: Revoked
```

In this model, `REVOKED` is terminal. If business rules allow re-issuance, create a new grant or controlled dedicated transition; stale payment callbacks must never revive rights.

Time bounds must be checked directly at decision time. If a scheduler has not yet flipped `ACTIVE` to `EXPIRED`, an entitlement past `valid_until` must still not be used.

### 7.2. Download Session Lifecycle

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Reserve activation slot
    ISSUED --> ACTIVE: Activate and consume count
    ISSUED --> EXPIRED: Expired unused
    ISSUED --> REVOKED: Cancelled or revoked
    ACTIVE --> EXPIRED: Session expired
    ACTIVE --> REVOKED: Rights revoked
```

The model avoids a `COMPLETED` state for automatically refunding/deducting counts. The server can observe stream completion, yet that does not prove the user saved or opened the full file. Transfer telemetry is stored separately with appropriate confidence levels.

An `ACTIVE` session is not a permanent license. It still depends on entitlement, actor, file version, and active deadlines.

## 8. Controlled Session Issuance and Activation Flow

The illustrative flow separates budget-mutating operations from transfer requests:

```mermaid
sequenceDiagram
    actor U as User
    participant API as Download API
    participant DB as Entitlement, budget, session
    participant G as Download gateway
    participant S as Private storage
    U->>API: POST create download session + Idempotency-Key
    API->>DB: Verify rights and reserve atomically
    DB-->>API: Session ISSUED
    API-->>U: Session ID, activation deadline
    U->>API: POST activate session
    API->>DB: Re-check, consume reservation, ACTIVE
    DB-->>API: Commit activation outcome
    API-->>U: Session content endpoint
    U->>G: GET content or GET Range
    G->>DB: Verify actor, rights, session, and current version
    G->>S: Read exact immutable content
    S-->>G: Bytes of permitted version
    G-->>U: Content per still-valid rights
```

### 8.1. Creating Sessions: Reserve Instead of Read-Then-Count

A public request may contain:

```http
POST /files/F1/download-sessions
Idempotency-Key: 2b1a-example-key
Content-Type: application/json

{
  "fileVersionId": "V3",
  "purpose": "PURCHASED_DOCUMENT"
}
```

Actor, tenant, source order, budget, and deadlines are determined or verified server-side from authoritative sources. A `purpose` string does not grant rights merely by having a valid name.

Inside the transaction:

1. Check idempotency key and hash of canonicalized payload.
2. Verify permission to create a session for the file/version in current context.
3. Reserve one count via atomic update.
4. Create `ISSUED` session bound to actor, entitlement, version, and epoch.
5. Save idempotency result, audit, and required events.
6. Commit before returning session ID.

Reservation example:

```sql
UPDATE download_budget
SET reserved_activations = reserved_activations + 1,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND budget_id = :budget_id
  AND used_activations + reserved_activations < activation_limit;
```

Proceed only if exactly one row updates. SQL alone does not replace authorization; entitlement, reservation, and session must coordinate within the same transaction under chosen lock/version rules.

A standalone `SELECT` to check remaining counts followed by `INSERT session` allows two requests to claim the final slot. When a budget is shared by a group, different actors must also contend properly on the shared budget.

Reservations carry expirations to prevent indefinite slot locking. Limiting open unactivated sessions and rate limiting deter reservation hoarding that blocks other users.

### 8.2. Activation: Final Gate Before Issuing Byte Capabilities

Endpoint:

```http
POST /download-sessions/{sessionId}/activate
```

Permissions must be re-evaluated because payment, membership, approval, or file state may have changed since session creation.

Inside a short transaction:

- Load/lock session, entitlement, budget, and required authoritative states.
- Check actor/tenant, epoch, timestamps, grant source, and content version.
- If session is already `ACTIVE`, return the same result per current rights without extra deduction.
- If still `ISSUED`, verify activation deadline and reservation.
- Convert reservation to used count; insert unique charge ledger entry for the session.
- Transition session to `ACTIVE` and save serving deadline bounded by entitlement.
- Commit before returning endpoint or download capability.

Budget rule upon activation:

```text
reserved_activations := reserved_activations - 1
used_activations     := used_activations + 1
```

Both mutations and session transition must commit together. Never release a reservation first and increment used counts in a separate transaction.

### 8.3. Two-Level Idempotency

For create-session, use:

```text
UNIQUE (tenant_id, actor_id, operation, idempotency_key)
```

Same key with changed file, version, or entitlement scope must return conflict. Two requests with the same key and same payload create only one session and one reservation.

For activate, session ID already provides a business identifier for activation. A unique charge key per session plus conditional state transition guarantees no second consumption, even if the client changes the idempotency key.

Stored result records must never become an authorization bypass. If an actor lost membership after a prior success, replays must not return a live URL without re-checking.

If the transaction commits yet the client loses the response, retries recognize the existing outcome. Never refund counts due to client-side timeouts.

## 9. Java Skeleton for Activation and Content Serving

The following snippets show design contracts. Repositories, policy engines, and streaming layers are components to implement, not ready-made APIs.

### 9.1. Activation in a Short Transaction

```java
@Transactional
public DownloadSessionView activate(
        ActorContext actor,
        UUID sessionId) {

    UUID tenantId = actor.requireVerifiedTenant();

    // Load and lock related records in a consistent order
    // across activate, expire, revoke, and budget updates.
    ActivationContext context =
        repository.lockActivationContext(tenantId, sessionId)
            .orElseThrow(NotFoundException::new);

    Instant now = repository.databaseNow();

    // Check current session usage rights without requiring "remaining count"
    // for a session already activated and charged earlier.
    policy.requireMayUseSession(actor, context, now);

    DownloadSession session = context.session();

    if (session.isActive()) {
        session.requireNotExpired(now);
        return DownloadSessionView.from(session);
    }

    session.requireIssuedAndActivationDeadlineValid(now);
    session.requireMatchesSecurityEpoch(context.entitlement());
    context.reservation().requireLiveFor(session.id(), now);

    policy.requireMayActivate(actor, context, now);

    context.budget().consumeReservation(context.reservation());
    charges.insertUniqueActivationCharge(session.id(), 1);

    Instant expiresAt = policy.computeServingDeadline(context, now);
    session.activate(now, expiresAt);

    repository.saveActivation(context);
    audit.appendActivated(actor, session);
    outbox.appendActivated(session);

    return DownloadSessionView.from(session);
}
```

Key constraints:

- `requireMayUseSession` checks subject, tenant, entitlement, file/version, deny conditions, and current epoch. It does not merely trust decisions stored at creation.
- Permissions and states protected in the transaction must come from locked data or matching version checks.
- If the permission source sits in a remote system, DB locks do not synchronize that source. Implement epoch/event sync and define latency bounds.
- If an exception rolls back the transaction, all budget and session mutations roll back too. Unused reservations are reclaimed by expiration handling, never charged twice.
- Never call storage to stream files inside this transaction.
- If URL generation fails post-commit, retry reuses the activated session without creating a new charge.

### 9.2. GET Content Never Reuses a Bare "Approved" Boolean

```java
public DownloadResponse content(
        ActorContext actor,
        UUID sessionId,
        ContentRequest request) {

    ServingContext context = repository.loadServingContext(
        actor.requireVerifiedTenant(), sessionId
    ).orElseThrow(NotFoundException::new);

    Instant now = clock.instant();

    policy.requireMayServe(actor, context, now);

    // Authorization precedes HEAD, cache conditionals, and Range errors
    // that could disclose resource metadata.
    context.session().requireActiveAndNotExpired(now);

    ImmutableObjectRef object = context.pinnedFileVersion().objectRef();
    return gateway.serveAuthorizedVersion(object, request, context);
}
```

In real deployments, define when this decision holds. If a grant is revoked right after the check and before the first byte, a Java check alone does not eliminate the TOCTOU window.

If strict enforcement at stream start is required, the gateway may need an admission step coordinated with the permission source and checking epoch at admission. Cutting off running streams additionally requires revocation signals or chunk-level serving leases. Even those mechanisms cannot retract already-sent bytes.

Never cache a context and reuse it indefinitely across multiple GET requests. Every new request must meet the product's chosen authorization and freshness contract.

## 10. Revocation and Grant-Source Synchronization

### 10.1. Events That Can Alter Entitlement

Examples: order cancelled/refunded per policy, grant revoked, account locked, member leaves group, file quarantined, or record classification changed.

A durable revocation flow can:

1. Update the source or entitlement state using valid version checks.
2. Increment `security_epoch`.
3. Block new download decisions based on current state/epoch.
4. Revoke sessions and release unused reservations exactly once.
5. Write audit/outbox entries to invalidate caches and notify gateways.
6. Track incomplete side effects via reconciliation.

Never wait for a batch job updating all sessions before blocking downloads. Gateways should verify the underlying entitlement or trusted revocation state so sessions not yet touched by batches cannot bypass restrictions.

### 10.2. Duplicate and Out-of-Order Events

If billing redelivers the same event, consumers must not create duplicate entitlements or duplicate budget refunds.

If a stale "payment succeeded" event arrives after a "revoked" event, it must never reactivate rights just because it arrived later. Use event IDs for deduplication and authoritative source version/state to establish valid ordering.

Deduplicating by event ID alone does not solve out-of-order delivery. Consumer arrival timestamps also do not prove business ordering. When a source provides no reliable version, query authoritative state directly or use reconciliation.

### 10.3. Freshness Policies Must Be Stated Honestly

| Model | What Can Be Committed |
|---|---|
| Permission source and admission share transaction | Admission can linearize with revocation updates under shared locking |
| Event-synchronized read model | Has a lag window; measure, bound, and define behavior under lag |
| Gateway checks permissions per request | Blocks new requests once revocation is visible; open streams are separate |
| Already-issued direct download URL | May remain usable within URL validity window absent other revocation controls |

An epoch-keyed cache helps only if the checker knows the current epoch. Reading a stale epoch from an uninvalidated cache still grants stale rights.

When permissions cannot be verified because policy services error or read models violate freshness bounds, deny or return temporary errors per policy. Never treat timeouts as allow.

## 11. Gateway or Signed URL?

### 11.1. Authorizing Gateway

Gateways fit requirements needing account binding, per-request re-checks, and session limits. Storage origins must allow access only from authorized gateways or services; a public object URL breaks this boundary.

Trade-offs include bandwidth, long-lived connections, Range handling, resilience, and concurrency limits. Entitlement checks do not replace resource protection: one valid session can generate many high-load requests.

Add concurrent-stream and bandwidth limits per actor/session/tenant. If using stream leases, lease expiration and release must tolerate crashes; an incremented counter that never decrements can lock a session permanently.

### 11.2. Signed URLs

In S3, presigned URLs are bearer tokens, reusable multiple times while valid, and bounded by the signing credentials. Anyone possessing the URL can exercise the granted capability; storage does not verify the user's application entitlement. [Amazon S3 — Presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)

Issue URLs only after activation and current-permission verification. Bind URLs to the exact object/version and HTTP method. Validity must stay within policy bounds:

```text
effective_expiry <= min(
    session_expiry,
    entitlement_expiry,
    product_short_ttl_cap,
    signing_credential_expiry
)
```

Unbounded conditions are governed by policy, never replaced with arbitrary client-supplied durations.

Never log URLs into application logs, analytics, notifications, or public channels. Protect the URL-issuing API, redirects, and final content paths. Depending on design, old URLs may remain usable after application rights are revoked; short TTLs shrink windows but do not yield instant revocation.

S3 validates URL expiration when the request begins. A download started before expiration may continue past expiration; do not promise TTL cuts off streams at the exact expiry second. [Amazon S3 — Expiration time for presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html#PresignedUrl-Expiration)

### 11.3. "One-Time Token Exchange" Differs From "Single File Receipt"

A single-use token redirecting to a reusable storage URL limits only **token exchanges**. It does not limit GET calls against the final URL, verify the holder's identity, or prevent copying the file once received.

If the product genuinely requires a single session, a gateway must manage sessions along with retries/Ranges and concurrent transfers. Even then, recipients cannot be prevented from copying bytes. Entitlement is access control, not DRM.

## 12. HTTP Range, HEAD, and Caching Must Not Create Backdoors

### 12.1. Resuming Must Pin the Exact Version

HTTP Range permits requesting portions of a representation; successful responses may be `206 Partial Content` with `Content-Range`. `If-Range` helps clients handle representation changes. These are transport mechanisms that do not grant entitlement. [RFC 9110 — Range Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-14)

In the illustrative design:

- Every Range request must use the same valid session and same actor.
- Sessions pin immutable file versions; never switch to "latest" mid-download.
- Every new request still checks entitlement, revocation, and deadlines.
- Ranges within one session consume no new activation counts.
- Cap range counts, concurrent streams, and bandwidth to prevent abuse.
- Once a session expires, clients cannot continue merely because bytes remain; issuing new sessions obeys the budget contract.

Never treat every `206` response as a completed download. Also never sum range lengths to conclude the user received the whole file: ranges can overlap, responses can abort, and bytes written by the server do not prove the client saved them.

If Range is unsupported, choose not to advertise support via HTTP; ensure full-download fallbacks still pass through authorization. Never expose a separate Range route reading storage directly while skipping permission checks.

### 12.2. HEAD and Conditional Requests Also Need Authorization

HEAD can leak filename, size, MIME type, or ETag. Requests carrying `If-None-Match` can also confirm a resource exists. Check permissions before returning such metadata or `304 Not Modified` responses.

In the POST-counted activation model:

- HEAD neither reserves nor consumes counts.
- GET, Range GET, and conditional GET create no new counts.
- Clients must hold an `ACTIVE` valid session to use the content endpoint.
- Range errors revealing file size are returned only after the caller is authorized to see that information.

This also prevents link scanners, prefetchers, or browsers auto-probing URLs from accidentally draining user counts. With cookie authentication, protect session-creation and activation POSTs under the application's CSRF defenses.

### 12.3. Cache Directives Have Distinct Meanings

Per RFC 9111, `private` restricts shared caches, `no-cache` requires revalidation before reusing stored responses, and `no-store` forbids storing responses. They are not interchangeable synonyms. [RFC 9111 — Cache-Control Response Directives](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2)

For sensitive files served through a gateway, a configuration may be:

```http
Cache-Control: private, no-store
Content-Type: application/pdf
Content-Disposition: attachment; filename="document.pdf"
```

Filenames and headers must be safely constructed server-side from accepted metadata. These headers do not prevent determined recipients from saving bytes; they direct caching behavior of compliant components.

Apply appropriate policies to content responses, including partial content, as well as URL/redirect responses if they carry sensitive data. `Cache-Control` on a `302` response does not control caching of the final object response from storage or CDN.

### 12.4. CDNs and Storage Origins

If a CDN serves cached content without checking permissions on cache hits, origin gateway checks become insufficient. Design must enforce edge access decisions or route relevant traffic through the gateway.

Never share public cache entries across per-recipient watermarked copies. Even for shared content, caching shared bytes must remain separate from authorization to receive bytes.

Protect origins so users cannot bypass CDNs/gateways and fetch object URLs directly. CORS does not replace authorization: non-browser HTTP clients can still call origins if origins permit access.

## 13. Expiration, Cancellation, and Partial Failures

### 13.1. Refunding Unused Reservations Exactly Once

When an `ISSUED` session expires, the processor runs inside a transaction:

```text
lock or CAS session still ISSUED and past deadline
-> mark EXPIRED
-> transition reservation from RESERVED to RELEASED
-> decrement reserved_activations exactly once
-> write audit/outbox
```

Expiration and activation must contend through the same data mechanism. If activation wins, expiration must not refund a reservation already converted to used count. If expiration wins, activation must not create a charge.

Never just evict a session from cache and decrement a counter. Two workers might process the same session; a reservation must still release only once.

### 13.2. Cancelling Activated Sessions

In the illustrative contract, cancelling an `ACTIVE` session blocks subsequent requests without automatically refunding the count. This business rule prevents activating, downloading most of a file, cancelling, and reclaiming full budget.

If a product requires refunding counts due to service errors, execute a compensating workflow with:

- Explicit execution permissions and conditions.
- Original charge reference and reason code.
- Deduplication key preventing duplicate compensation.
- Consistent audit and budget updates.

Never decrement `used_activations` solely because the frontend sends "download failed." Clients are not trusted sources for whether data was received.

### 13.3. Failure Points Requiring Explicit Contracts

| Failure Point | Safe Behavior |
|---|---|
| Create session commits, response lost | Retry with same key returns old session if still permitted |
| Activate commits, response lost | Never charge twice; read existing state/ledger |
| URL signing fails after activate | Re-issue for same still-authorized session without new count |
| Storage lacks pinned object | Return controlled error; never swap to another version outside entitlement |
| Network drops mid-stream | Allow resume within unexpired session; never auto-refund count |
| Outcome of transaction unknown | Read state by business identifier; never guess rollback |
| Expire worker receives duplicate message | Never decrement reservation twice |
| Policy service unreachable | Return temporary error per policy; never bypass authorization |
| CDN retains stale URL | Evaluate per chosen edge/TTL mechanism; never treat DB revoke as total revocation |

Session-count budgets do not bound total transfer costs. One session can retry repeatedly; add bandwidth budgets or operational limits if required by the product.

## 14. Download Rights Across Indirect Paths

An entitlement is meaningful only if every path capable of returning content enforces corresponding rules.

| Access Path | What Must Be Protected |
|---|---|
| Preview or thumbnail | Can disclose equivalent information despite not being called a download |
| OCR or text extraction | Never allow reading full text via derived endpoints when original is blocked |
| Historical versions | Rights on V3 do not automatically include V1, V2, or newer versions |
| Batch download/ZIP | Check each item, pin versions, and never accept storage keys from client |
| Record export | Export rights do not automatically grant access to every embedded attachment |
| Watermarking/format conversion | Output jobs inherit recipient limits and source permissions |
| Notification links | Route only to authenticated flows or deliberately scoped capabilities |
| Support operations endpoints | Require elevated permissions and auditing; never use service privileges to read on callers' behalf |

For batch ZIPs, choose all-or-nothing or omit unauthorized items per explicit contract. Never silently drop files and report "complete" when business rules require a complete dossier.

If building ZIPs asynchronously, permissions may change while queued. Check before processing, before publishing, and at download time per chosen policy. Never let bundled results serve indefinitely after source entitlements are revoked.

For individually watermarked documents, sessions must bind to the output generated for that exact subject. Reusing a shared output file for another user violates both policy and watermarking attribution.

## 15. Auditing and Observability With Accurate Confidence Levels

Distinguish these events:

- `ENTITLEMENT_GRANTED`, `ENTITLEMENT_SUSPENDED`, `ENTITLEMENT_REVOKED`, `ENTITLEMENT_EXPIRED`.
- `DOWNLOAD_SESSION_ISSUED`, `DOWNLOAD_SESSION_ACTIVATED`, `DOWNLOAD_SESSION_EXPIRED`.
- `DOWNLOAD_AUTHORIZED`, `DOWNLOAD_DENIED`.
- `DOWNLOAD_RESPONSE_STARTED`, `DOWNLOAD_STREAM_ENDED`, `DOWNLOAD_STREAM_ABORTED`.
- `DOWNLOAD_ACTIVATION_COMPENSATED` if compensation workflows exist.

Each record may contain tenant, actor, entitlement, source/version, file/version, session, reservation/charge, epoch, reason code, correlation ID, and timestamp.

Never log tokens, signed URLs, file contents, or sensitive payment details. Grant source IDs and filenames also require appropriate audit read controls.

Events carry distinct meanings:

| Event | What Can Be Concluded |
|---|---|
| Entitlement granted | Business rights recorded from accepted source |
| Session activated | An activation count was approved and charged to budget |
| URL issued | Download capability issued; does not prove URL was used |
| Response started | Server began writing response |
| Stream ended | Stream finished as observed by logging component |
| Client reported downloaded | Client signal; insufficient alone for settlement |

Monitor patterns such as repeated requests for unpurchased versions, different actors using the same session, repeated unactivated reservations, excessive Range requests, abnormal compensation counts, or high revocation-source lag.

Abuse-detection rate limits protect resources; they do not fix serving an unauthorized request.

## 16. Testing Logic Attack Scenarios

Every test should verify both returned outcomes and persisted effects: entitlement, session, budget, charge ledger, issued URLs, and actual ability to receive content.

| Scenario | Test Setup | Expected Outcome |
|---|---|---|
| Payment spoofing | Client sends `paid=true` or directly visits success URL | Creates no entitlement |
| Wrong line item | Order buys F1 but requests F2 | No session issued |
| Wrong version | Buys V3, sends V4 or omits version to grab latest | Cannot exceed version scope |
| Wrong tenant | Tenant B actor uses A's file/session | Leaks no metadata or bytes |
| Wrong subject | Another user uses a known session ID | Blocked in account-bound model |
| Uploader without grant | Uploader attempts to download record-restricted file | Ownership does not override entitlement rules |
| Expired entitlement before state flip | Leave state ACTIVE, advance clock past `valid_until` | No new create/activate/serve |
| Revoked while ISSUED | Revoke after create, before activate | Cannot consume for new access; reservation handled properly |
| Revoked while ACTIVE | Post-activate, call new GET via gateway | Blocked per committed freshness contract |
| Two requests share key | Concurrent create calls | One session and one reservation |
| Alter payload under old key | Same key, different file/version | Conflict, no new side effect |
| Last-count race | Two valid actors reserve when 1 slot remains | Only one reservation succeeds |
| Duplicate activate | Send concurrent activates for one session | One charge, single ACTIVE session |
| Activate vs. expire | Pit two transactions against each other | Never both refund reservation and consume it |
| Last count consumed | GET inside session that just used final count | Still served if other rights remain valid |
| Lost commit response | Drop response after committed activate | Retry deducts no extra count |
| Duplicate source event | Redeliver same payment event | Creates no duplicate grant or budget |
| Out-of-order events | Deliver old success event after revocation | Does not wrongly revive rights |
| Unauthorized HEAD | Call HEAD without download rights | Leaks no size, ETag, or filename |
| Conditional request | Use stale ETag post-revocation | Never returns 304 confirming unauthorized resource |
| Range bypass | Hit separate Range route or switch session | Still passes through entitlement |
| Resume across versions | Change current version between Range calls | Session pins granted version or blocks clearly |
| Issued URL | Revoke in DB, try still-valid direct URL | Behaves within documented risk window |
| Cross-user cache | Unauthorized actor requests after valid cache hit | Never receives previous actor's content |
| Origin bypass | Call object URL directly | Cannot bypass gateway/edge policy |
| Preview/OCR bypass | Blocked on original, call derivative endpoint | Corresponding policy still enforced |
| Fake client error | Receive data then report "failed" | Never auto-refunds count |
| Duplicate compensation | Resend same compensation workflow | Budget changes only once |
| Batch with forbidden file | Include unauthorized file in ZIP | Matches batch contract; leaks no forbidden bytes |
| Policy service failure | Inject timeout during grant or serve | Never fails open to default allow |

Use barriers/latches in test harnesses for race conditions rather than random sleeps. Final-slot budget test example:

```text
Given:
  activation_limit = 3
  used_activations = 2
  reserved_activations = 0
  actors A and B both hold valid entitlements

When:
  A and B concurrently create sessions with two distinct idempotency keys

Then:
  only one reservation commits
  used_activations + reserved_activations <= 3
  no ISSUED session exists without a valid reservation
  losing request receives no usable URL or download capability
```

Activate vs. expire race test example:

```text
Given:
  S1 ISSUED, holding reservation R1
  trusted clock near activation deadline

When:
  an activate transaction and an expire transaction concurrently process S1

Then:
  if activate wins:
      S1 ACTIVE, R1 consumed, exactly one charge
      expire does not decrement reserved again
  if expire wins:
      S1 EXPIRED, R1 released exactly once
      activate returns no usable endpoint/capability
```

Test against real databases for lock/unique constraints and real HTTP/storage adapters for route bypasses. Unit tests mocking all repositories struggle to prove budget races are eliminated.

## 17. Design Flaws to Spot Quickly

| Practice | Business Bug | Fix |
|---|---|---|
| Order existing grants download | Unpaid orders or wrong line items still work | Valid source, subject, and line-item basis |
| Buying file grants latest | Exceeds purchased version scope | Version scope and immutable content |
| Having session skips checks | Stale session bypasses revocation | Check state, deadline, epoch, and current rights |
| Requiring remaining count on GET | Last count locks out valid session | Separate session creation from serving already-charged session |
| Deducting count on every GET | HEAD/prefetch/retry/Range corrupt budget | Explicit, idempotent activate command |
| Incrementing used after stream finishes | Concurrent requests exceed limit; crashes lose accounting | Durable admission/reservation before download capability |
| One-time token redirects to long-lived URL | Actual capability reusable repeatedly and longer than intended | Clear capability contract or gateway session control |
| Blocking only URL-issuing API | Old URLs, caches, or origins still serve | Control full delivery path and validity windows |
| Refunding counts on client error reports | Users can download then report errors for unlimited use | Justified, deduplicated compensation workflow |
| Last-received event grant wins | Stale events resurrect revoked rights | Source version, state transitions, and reconciliation |

## 18. Applied Exercise

Design download entitlement for audit reports under these conditions:

- Reports belong to tenants and specify authorized recipients within an approved group.
- Approvers must not simultaneously be requesters.
- Approvals bind to the exact report version, without automatically covering new versions.
- Each person may activate up to two sessions within 24 hours post-approval.
- Each session allows resuming for up to five minutes without exceeding entitlement expiry.
- Revoking approval must block new requests via the gateway.
- Operators may view status without inherently downloading content.

Produce:

1. An entitlement model and decision table for create-session, activate, HEAD, GET, and Range.
2. State machines for approval, entitlement, session, and reservation.
3. Transactions for reservation, activation, expiration, and revocation.
4. Policies for permission freshness, caching, origins, and handling in-flight streams.
5. At least ten tests, covering last-count races, out-of-order events, and lost responses after commit.

Self-evaluation criterion: no stale step, repeated request, or auxiliary download path enables receiving content outside granted scope.

## 19. Key Takeaways

Entitlement is the business condition to receive content, distinct from ownership and storage access capability. Decisions must bind to subject, tenant, action, grant source, version, and point in time.

Download limits can only be enforced clearly when the counted event is defined accurately. Reservations, transactions, and idempotency protect budgets; current-permission checks protect against revocations and context changes.

Gateways, signed URLs, Range, and caching carry different limits. Choose mechanisms matching real commitments while protecting both grant-issuing paths and every path capable of returning bytes.
