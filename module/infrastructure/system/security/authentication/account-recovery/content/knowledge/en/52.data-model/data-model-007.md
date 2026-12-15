# Recovery Audit Entity in the Account Recovery Data Model

## 1. What Does a Recovery Audit Entity Record?

A **recovery audit entity** represents a structured event in the account recovery process: what was observed or performed, who or which component performed it, which transaction it relates to, and what confirmed outcome occurred.

In flows for lost passwords, MFA, passkeys, or authentication devices, this history helps explain sensitive changes. For example, a request was accepted, a code verification was rejected, a staff member approved a review branch, or an MFA replacement action actually completed.

An audit record must answer the following questions:

- What type of event is it, and what is its exact meaning?
- By what mechanism was the actor identified, or was the actor still unauthenticated?
- Which account and request are the relevant subjects, if already identified?
- Was the outcome a success, a denial, or a processing failure?
- When did the event occur, when was it recorded, and where does it sit in the processing sequence?

Auditing describes an event that happened; it does not grant recovery permission on its own. A row named `RECOVERY_ACTION_AUTHORIZED` does not replace checking permissions and the current state of the transaction.

## 2. Distinguishing Audit from Request State, Logs, and Outbox

| Component | Core Question | Characteristics |
| --- | --- | --- |
| Recovery request | What state is the transaction in now, and what can still be done? | Can be updated via valid state transitions |
| Recovery audit event | Which events occurred and why? | Append new events, restrict modifying history |
| Operational logs | Where is the system running or encountering technical errors? | For diagnostics; may have different retention periods |
| Outbox | Which events or notifications need to be forwarded? | Has dispatch, retry, and delivery handling states |
| User-visible history | What is the user permitted to know? | Presentation filtered by permissions and disclosure level |

Do not update an audit record to "sent" every time a worker retries. Delivery state belongs in the outbox or a separate delivery record. The event itself retains its original meaning and identifier.

Do not use a free-form log message like "user recovered" as the sole proof that an account was recovered. It lacks action scope, transaction outcome, actor, and relationship to prior events.

A service may produce both audit events and operational logs, but should not copy all sensitive data into both. Each data type requires a clear purpose, contract, and access control.

## 3. Core Field Groups

### 3.1. Identity and Event Semantics

| Field | Role |
| --- | --- |
| `id` | Stable, unique identifier of the event |
| `schema_version` | Data contract version of the event |
| `event_type` | Event type code with defined semantics |
| `outcome` | Outcome specifically for the operation the event describes |
| `reason_code` | Standardized internal reason when needed |
| `purpose` | Related recovery action scope |

`outcome=SUCCESS` only means success within the scope of `event_type`. For example, successfully creating a request does not mean resetting the password succeeded. A provider accepting an SMS send request also does not prove the user received or controls the phone number.

Event codes must remain stable across UI languages. Do not store Vietnamese sentences as enums and query on those sentences. Human-readable descriptions can be generated from codes and display-permitted data.

### 3.2. Actor, Subject, and Context Links

| Field | Role |
| --- | --- |
| `actor_type` | Actor classification: unauthenticated, account, operator, or service |
| `actor_ref` | Server-established actor reference, if present |
| `subject_account_id` | Account that is the subject of the event, if identified |
| `request_id` | Related recovery transaction, if it already exists |
| `request_event_seq` | Sequence number assigned within the scope of the request |
| `correlation_id` | Links operations within a processing context |
| `causation_event_id` | References the causal event when a clear relationship exists |
| `source_service` | Component emitting the event |

The actor and the subject can be different. A support operator can make a decision affecting a user's account; a service can close an expired request; an unauthenticated caller can submit invalid evidence.

Do not set `actor_ref` to the account ID merely because the caller entered that account's email. A claimed identifier does not prove actor identity. If the context only identifies the subject, the actor may still be `ANONYMOUS`.

### 3.3. Timestamps and Additional Data

`occurred_at` describes when the event was observed or performed by a trusted source. `recorded_at` describes when it was recorded at the audit store. They can differ due to asynchronous processing or latency.

Do not assume two clocks on two services are perfectly synchronized. Causal ordering requires additional links or appropriate sequences; sorting by timestamp alone does not provide definitive proof of execution order.

`metadata` contains only fields defined for each event type. It is not a dumping ground for entire HTTP requests, exceptions, or verification dossiers.

## 4. Event Catalog Needs Clear Semantics

An illustrative catalog:

| `event_type` | When Recorded | What Must Not Be Inferred |
| --- | --- | --- |
| `RECOVERY_REQUEST_CREATED` | Internal request created successfully | Requester has been verified |
| `RECOVERY_CHALLENGE_CHECKED` | An evidence check produced a result | One valid piece of evidence satisfies all conditions |
| `RECOVERY_REVIEW_DECIDED` | Valid review decision saved | Every operator can grant recovery permission |
| `RECOVERY_ACTION_AUTHORIZED` | Permission to perform a specific action granted | Permission remains valid indefinitely |
| `RECOVERY_ACTION_COMPLETED` | Protected action actually committed successfully | Other actions have also completed |
| `RECOVERY_REQUEST_CLOSED` | Request cancelled, rejected, or closed due to expiration | Credentials were changed |
| `RECOVERY_DELIVERY_ACCEPTED` | Delivery infrastructure accepted the send job | User received or used the code |

Outcomes like `SUCCESS`, `DENIED`, and `FAILURE` can be used, but boundaries must be defined. `DENIED` describes a disallowing decision; `FAILURE` describes processing not completing due to an error. Do not lump all wrong codes and database connection errors into a single "recovery failed" category.

`reason_code` should be a controlled code, such as `INVALID_PROOF`, `REQUEST_EXPIRED`, or `POLICY_REQUIREMENT_NOT_MET`. Internal codes are not returned to the user by default and do not prove malicious intent by the sender.

If the semantics of an event change significantly, a new contract version or new event code is needed. Do not reinterpret all historical data under a new meaning without a distinguishing marker.

## 5. Illustrative PostgreSQL Table Skeleton

In this example, account and request IDs are stored as stable references. The table does not place foreign keys on business data to allow audit retention policies independent of request detail retention. The writing component must verify the validity of links before creating an event.

```sql
CREATE TABLE recovery_audit_event (
    id                      uuid PRIMARY KEY,
    schema_version          smallint NOT NULL,
    event_type              varchar(64) NOT NULL,
    outcome                 varchar(16) NOT NULL,
    reason_code             varchar(64),
    purpose                 varchar(32),

    actor_type              varchar(16) NOT NULL,
    actor_ref               varchar(128),
    subject_account_id      uuid,
    request_id              uuid,
    request_event_seq       bigint,
    correlation_id          uuid NOT NULL,
    causation_event_id      uuid,
    source_service          varchar(64) NOT NULL,

    occurred_at             timestamptz NOT NULL,
    recorded_at             timestamptz NOT NULL,
    policy_version          varchar(64),
    from_state              varchar(24),
    to_state                varchar(24),
    metadata                jsonb NOT NULL DEFAULT '{}'::jsonb,

    CHECK (schema_version > 0),
    CHECK (outcome IN ('SUCCESS', 'DENIED', 'FAILURE')),
    CHECK (actor_type IN ('ANONYMOUS', 'ACCOUNT', 'OPERATOR', 'SERVICE')),
    CHECK (
        (actor_type = 'ANONYMOUS' AND actor_ref IS NULL)
        OR
        (actor_type <> 'ANONYMOUS'
         AND actor_ref IS NOT NULL
         AND length(actor_ref) > 0)
    ),
    CHECK (
        (request_id IS NULL AND request_event_seq IS NULL)
        OR
        (request_id IS NOT NULL
         AND request_event_seq IS NOT NULL
         AND request_event_seq > 0)
    ),
    CHECK (jsonb_typeof(metadata) = 'object'),
    CHECK (octet_length(metadata::text) <= 4096),
    UNIQUE (request_id, request_event_seq)
);
```

The `4096`-byte metadata limit is an illustrative size choice. It does not guarantee the contents inside are permitted for storage. Producers must still validate the field list and schema for each `event_type`.

Optional fields allow recording an event before a request exists or before the account is known. Do not create a fake account or an invalid request just to satisfy audit relationships.

If choosing to use foreign keys in another design, retention periods and deletion methods must be coordinated. Do not default to `ON DELETE CASCADE` from accounts or requests down to audit history. Conversely, keeping IDs in audit also does not permit keeping identifying information forever without a policy.

## 6. Example of an Action Completion Event

An event can be represented as follows; IDs and timestamps are all illustrative data:

```json
{
  "id": "8e073b14-324e-47c6-a823-0ba1dbe5ea41",
  "schema_version": 1,
  "event_type": "RECOVERY_ACTION_COMPLETED",
  "outcome": "SUCCESS",
  "purpose": "RESET_PASSWORD",
  "actor_type": "SERVICE",
  "actor_ref": "account-recovery",
  "subject_account_id": "4b67c8aa-862e-42a9-a013-c26f51df920d",
  "request_id": "6bc97bb9-c7c3-4c1c-9cd7-cac01107ff11",
  "request_event_seq": 7,
  "correlation_id": "40788f19-77f4-40a7-859b-0b6218385692",
  "source_service": "account-recovery",
  "occurred_at": "2026-11-23T08:00:00Z",
  "recorded_at": "2026-11-23T08:00:00Z",
  "policy_version": "recovery-policy-v3",
  "from_state": "AUTHORIZED",
  "to_state": "COMPLETED",
  "metadata": {
    "operation": "PASSWORD_REPLACED"
  }
}
```

The actor here is the service performing the change, not an assertion that a user already holds a full login session. Earlier events and causal links can record the initiator or the decision that authorized the service to act.

If both the initiating actor and the executing component need to be recorded on the same event, define two separate field groups. Do not replace an operator ID with a service name when handing off to asynchronous processing and lose accountability.

The example contains no old passwords, new passwords, tokens, OTPs, or full evidence data. A reference ID with appropriate access control is usually more useful than copying sensitive dossiers into multiple places.

## 7. Consistency Between Account Changes and Audit

For a sensitive change considered mandatory to audit, the success event should be bound to the same transaction outcome as the action. In a shared transactional database, pseudocode can be:

```text
BEGIN TRANSACTION

  Check and coordinate locks on account, request, and action grant
  Confirm state, expiration, scope, and evidence remain valid
  Execute the protected action
  Consume authorization and update request state
  Allocate request_event_seq under the request's concurrency mechanism
  INSERT recovery_audit_event for the success result
  INSERT outbox referencing the same event_id if forwarding is needed

COMMIT
```

If the transaction rolls back, the success event in that transaction must not persist as a committed change either. If mandatory audit cannot be saved, do not silently commit the sensitive action hoping to reconstruct history later.

Events about a denial or failure must be designed differently: if inserted inside the transaction and the whole thing rolls back, the denial history also disappears. The event can be recorded after rollback using a separate audit transaction, with accurate semantics about what was observed. Do not turn this event into proof that an account change occurred.

For forwarding audit events to an analytical store, an outbox prevents situations where business updates succeed but event emission work is lost. Workers may retry, so consumers must handle duplicates. See [AWS — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Do not call a remote logging system while holding locks and treat that call as atomic with the database. If stores do not share a transaction, an initial durable storage point, forwarding method, failure detection, and recovery strategy must be defined.

## 8. Ordering, Sequencing, and Deduplication

Audit `id` is the event identifier, not the number of times a worker dispatches it. When forwarding the same event again, keep the same ID. Consumers can rely on ID to recognize duplicates rather than creating a new business event every time a message arrives.

If an ID already exists but the new payload differs from the old payload, do not overwrite arbitrarily with `UPSERT`. This is a conflict requiring handling and investigation per contract, because the same ID is being used for two different contents.

`request_event_seq` must be allocated under an appropriate concurrency mechanism. For example, a per-request audit counter incremented inside a transaction holding a lock on the request. Do not compute `MAX(seq) + 1` outside a protected transaction and expect every thread to get a distinct number.

Do not equate audit sequence with request `version`. A single state transition can generate multiple events, while a rejected check may not change business state at all.

In a multi-producer model, there must be agreement on who allocates the request's sequence. Each service cannot increment its own separate counter and then interpret those numbers as a shared order. Events not attached to a request may only have IDs, timestamps, and causal links, without necessarily having a global total order.

Analytical stores may receive events out of order due to delivery. Source-store `recorded_at`, target-store ingest time, and per-request sequence are separate concepts; do not alter original timestamps to make data appear to have arrived in order.

## 9. Limiting Sensitive Data and Untrusted Sources

Account recovery audits can become a very sensitive data store if over-logged. Data must be selected for investigative and control purposes, rather than logging everything just in case it might be useful later.

Do not store recovery tokens, OTPs, backup codes, passwords, session cookies, authorization headers, or private keys. Do not copy full URLs if the query string can contain tokens. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) covers excluding secrets and sensitive data from logs.

Specific design principles:

- Use internal references for accounts, challenges, or decisions instead of copying whole objects.
- Record controlled reason codes instead of raw exception messages that may contain input.
- If network or device signals are needed, clearly define purpose, granularity, read permissions, and retention window.
- Do not treat client-declared actor IDs or correlation IDs as verified facts.
- If receiving source addresses through a proxy, define trusted proxy boundaries before interpreting related headers.
- Do not create a simple hash of an email and assume the data is no longer identifiable; the value space may be easy to guess.

The metadata field needs whitelisting. A call like `metadata = serialize(httpRequest)` can inject secrets into audit even though the SQL schema remains valid.

Structured data must still be rendered safely in dashboards and exports. Do not concatenate client-supplied data into a log line and let newline characters forge fake records; do not render audit strings as trusted HTML.

## 10. Protecting History and Separating Write, Read, and Maintenance Privileges

At the application level, the model usually permits only appending new events. To correct information, create an addendum event referencing the original event, along with reason and authoritative actor; do not silently edit history.

Table-level permission example, assuming roles have been created:

```sql
REVOKE ALL ON recovery_audit_event FROM PUBLIC;

GRANT INSERT ON recovery_audit_event
    TO recovery_audit_writer;

GRANT SELECT ON recovery_audit_event
    TO recovery_audit_reader;

REVOKE UPDATE, DELETE, TRUNCATE ON recovery_audit_event
    FROM recovery_audit_writer;
```

The writer should not be the table owner or inherit a role with broader privileges. Direct privileges, role-inherited privileges, and owner privileges must be evaluated together. See [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html).

This restricts certain principals; it is not a guarantee that database administrators cannot modify data. If the threat model includes tampering with the primary store, additional administrative separation, suitable retention backups, or independent tamper-detection mechanisms are required.

A hash column does not make history immutable if the same actor can alter both the content and the hash. When using hash chains or signatures, key protection, trusted anchor points, and detection of deleted or truncated history must be defined.

Retention and policy-based deletion jobs may require separate privileges. These maintenance exceptions must be controlled and logged; do not grant delete privileges to the regular writer just for cleanup convenience.

## 11. Queries, Read Permissions, and Retention Periods

Querying the history of a request can use the sequence:

```sql
SELECT id, request_event_seq, event_type, outcome,
       actor_type, occurred_at, reason_code
FROM recovery_audit_event
WHERE request_id = :request_id
  AND request_event_seq > :after_seq
ORDER BY request_event_seq
LIMIT 100;
```

The unique key `(request_id, request_event_seq)` in the table skeleton supports this retrieval pattern. The calling layer must still verify permission to view the request; knowing an ID does not grant permission to read history.

Indexes can be added per investigative needs, for example:

```sql
CREATE INDEX recovery_audit_subject_time_idx
    ON recovery_audit_event (subject_account_id, occurred_at, id);
```

Ordering by `(occurred_at, id)` provides a deterministic sort order for queries, but does not replace causal relationships. Nor should full metadata query access be opened to all support staff simply because they can view filtered history.

If the system is multi-tenant, tenant must be established from trusted context and paired with appropriate write constraints, queries, indexes, or access policies. Do not accept tenant from a parameter and treat it as proof of permission to view audit logs.

Retention periods for requests, challenges, audit logs, analytical replicas, and backups may differ. Define the minimal data kept after transaction details are purged, how to unlink identifiers when needed, and how policies apply across replicas.

Reading or exporting sensitive audit logs must also be monitored per policy. A separate access-audit stream can be used to avoid infinite recursion when the write mechanism audits itself.

## 12. Operational Scenario

A user reports losing their MFA device. A request is created, two evidence checks are rejected, and then a review branch is approved. After conditions are met, the service completes the MFA replacement. The worker forwarding the final event encounters a network error and retries.

An appropriate audit model will show:

1. The two rejected checks are two separate events, not overwritten by the latest successful attempt.
2. The actor of the approval is the established authorized operator or component, not the self-declared user.
3. The authorization decision and the actual action completion are two events with distinct semantics.
4. The completion event and the business change are persisted consistently; a rollback leaves no false success behind.
5. Resending the same event to the analytical store preserves the event ID and is not counted as two MFA replacements.
6. The history is sufficient to connect the steps without containing plaintext OTPs, tokens, or sensitive dossiers.

The recovery audit entity must clearly preserve **event semantics, actor provenance, transaction linkage, confirmed outcomes, and limits on stored data**. When those elements are preserved, auditing supports investigating and explaining the recovery process without becoming a source of authorization or a second secret store.
