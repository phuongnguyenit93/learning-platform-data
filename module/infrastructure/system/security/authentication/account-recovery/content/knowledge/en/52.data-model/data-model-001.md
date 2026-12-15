# Recovery Request Entity in the Account Recovery Data Model

## 1. What Does a Recovery Request Represent?

A **recovery request** is the entity that represents a recovery transaction with a clear purpose, target account, status, and expiration window. It records the process by which the system reviews and then executes an action such as resetting a password, replacing an MFA method, or re-registering a passkey according to policy.

This entity helps answer questions that a single standalone token cannot fully answer:

- Which account and which action is the transaction targeting?
- How far along has the verification of related evidence progressed?
- Can the request still proceed, or has it expired, been cancelled, or been rejected?
- Has authorization to perform the action been granted, and is it still valid?
- Has the actual action completed, or has the user only passed one verification step?

A single request may involve multiple code deliveries, multiple challenges, or a manual review branch. Therefore, "request created", "code sent", "code valid", and "account recovered" should not be conflated into the same state.

For example, a user loses their MFA device but still has access to email. The system can accept the request, verify evidence via email, and then require additional evidence. A single successful verification does not implicitly allow bypassing MFA or issuing a full session.

## 2. Entity Boundaries

The recovery request is the coordination hub, not the container for all sensitive data in the workflow.

| Data | Appropriate Location |
| --- | --- |
| Target account, purpose, status, overall deadline | Recovery request |
| Codes sent via email or SMS, verification tokens, and per-challenge attempt counts | Challenge entity linked to the request |
| Verified contact methods | Account contact entity |
| Backup codes and used status | Backup code store or corresponding evidence record |
| Authoritative evaluation or approval result | Linked evaluation, evidence, or decision record |
| State transition history | Separate audit event |
| Notification delivery jobs | Appropriate dispatch record or outbox |

Do not put plaintext tokens, OTPs, new passwords, passkey private keys, or entire verification dossiers into a shared JSON column on the request. Data with different lifecycles and access permissions must be separated for independent control.

A conceptual relational model:

```mermaid
erDiagram
    ACCOUNT ||--o{ RECOVERY_REQUEST : has
    RECOVERY_REQUEST ||--o{ RECOVERY_CHALLENGE : contains
    RECOVERY_REQUEST ||--o{ RECOVERY_EVIDENCE : links
    RECOVERY_REQUEST ||--o{ RECOVERY_EVENT : records
```

The names in the diagram and SQL in this article are illustrative models. The focus is on the request contract and the relationships that must be preserved, not the predefined structure of a specific application.

## 3. Essential Field Groups

### 3.1. Identity and Scope

| Field | Meaning |
| --- | --- |
| `id` | Unique key of the request |
| `account_id` | The account that is actually the target of the transaction |
| `purpose` | The specific action requested |
| Target object or proposed action reference | Binds the method to replace, registration proposal, or related object when required by the action |
| `policy_version` | The policy version recorded to explain the decision |

`purpose` must be specific, for example `RESET_PASSWORD`, `REPLACE_MFA`, or `REGISTER_PASSKEY`. Do not use a `recovered=true` flag to represent all account modification permissions.

In the minimal model of this article, one request has one immutable action. If the system allows multiple actions within the same transaction, a clearer scope and authorization consumption model is needed; do not expand privileges merely by changing a UI label.

Changing the target account, purpose, or action target after evidence already exists can invalidate the context of that evidence. The safe approach is to treat it as a new transaction or execute a dedicated state transition designed to revoke prior authorization and re-evaluate.

### 3.2. Status and Timestamps

| Field | Meaning |
| --- | --- |
| `status` | Current business state |
| `created_at` | Timestamp when the request was created |
| `updated_at` | Timestamp of the most recent update |
| `expires_at` | Overall deadline of the transaction |
| `authorized_at` | Timestamp when the decision authorizing the action was recorded |
| `authorization_expires_at` | Expiration time of the authorization to perform the action |
| `completed_at` | Timestamp when the action was successfully completed |
| `closed_at` | Timestamp when the request entered a terminal state |

Timestamps must have consistent semantics and be handled using a trusted server-side clock. The user's locale is only for presentation and does not determine request validity.

Do not use `updated_at` as an implicit sliding expiration. Resending a code, appending an event, or reopening a page must not automatically extend the transaction.

### 3.3. Two Different Types of Versions

- `version` is the version of the request record itself, used to detect concurrent updates.
- `account_security_version` is a snapshot of an account's security generation at the time the request is bound, if the system uses this mechanism to invalidate older transactions.

These two fields do not replace each other. A request that has not been updated by another flow can still become invalid because the account's security state has changed.

Nor does `policy_version` guarantee that an old policy will always apply until the end. A security change may force open requests to be revoked or re-evaluated according to explicitly designed transition rules.

## 4. Lifecycle: Verification, Authorization, and Completion Are Separate Milestones

An illustrative set of statuses:

| Status | Meaning |
| --- | --- |
| `PENDING` | Request has been created; verification has not started or is not yet complete |
| `VERIFYING` | Collecting and checking evidence |
| `REVIEW_REQUIRED` | Requires an authoritative review decision |
| `AUTHORIZED` | Eligible to perform the exact requested action within the allowed window |
| `COMPLETED` | Action has been successfully recorded along with authorization consumption |
| `REJECTED` | System or authorized reviewer refused to proceed |
| `CANCELLED` | Transaction was cancelled by an allowed action |
| `EXPIRED` | Transaction has been recorded as expired due to time |

The terminal states are `COMPLETED`, `REJECTED`, `CANCELLED`, and `EXPIRED`. They do not automatically revert to an open state. To start over, create a new transaction according to policy.

Not every request goes through `REVIEW_REQUIRED`. Nor should `status` be updated arbitrarily just because the new value is in the enum list. A state transition also requires the appropriate source state, evidence, timing, actor, and policy conditions.

Example:

```text
PENDING → VERIFYING → AUTHORIZED → COMPLETED
                 ↘ REVIEW_REQUIRED → AUTHORIZED

Non-terminal states can transition to
REJECTED, CANCELLED, or EXPIRED when the corresponding conditions are met.
```

The result "a valid code" belongs to the evidence or challenge. Only the policy decision layer determines whether the current set of evidence is sufficient to transition the request to `AUTHORIZED`.

## 5. Invariants to Preserve

A useful data model must clearly specify what must never be broken:

1. A request is bound to the exact account and a defined purpose.
2. Challenges, evidence, approvals, and action targets must belong to that exact request context.
3. The request expiration must be after the creation time; the action authorization expiration does not exceed the request expiration in this model.
4. The `AUTHORIZED` state must have an authorization decision and a corresponding expiration window.
5. `COMPLETED` is recorded only when the protected action has actually succeeded and the authorization has been consumed.
6. A terminal state cannot be overwritten into an open state by a late-arriving request.
7. Every sensitive operation checks current time and current conditions, not just reading the `status` field.

In a multi-tenant system, the relationship between the account and related entities must preserve the exact tenant. A foreign key on ID alone does not guarantee this if the model's keys and queries do not enforce appropriate tenant binding.

A request ID, even an unguessable ID, only identifies a record. It is not sufficient proof to view data or perform recovery. The server still needs to verify the context or restricted credential designed for that transaction.

## 6. Illustrative PostgreSQL Table Skeleton

The following example assumes an `account(id)` table exists. Challenge, evidence, and action target tables are modeled separately; they must be bound to the same account and request. The SQL focuses on overall state, timestamps, and versions.

```sql
CREATE TABLE recovery_request (
    id                          uuid PRIMARY KEY,
    account_id                  uuid NOT NULL REFERENCES account(id),
    purpose                     varchar(32) NOT NULL,
    status                      varchar(24) NOT NULL,
    policy_version              varchar(64) NOT NULL,
    account_security_version    bigint NOT NULL,
    version                     bigint NOT NULL DEFAULT 0,

    created_at                  timestamptz NOT NULL,
    updated_at                  timestamptz NOT NULL,
    expires_at                  timestamptz NOT NULL,
    authorized_at               timestamptz,
    authorization_expires_at    timestamptz,
    completed_at                timestamptz,
    closed_at                   timestamptz,

    CHECK (purpose IN (
        'RESET_PASSWORD', 'REPLACE_MFA', 'REGISTER_PASSKEY'
    )),
    CHECK (status IN (
        'PENDING', 'VERIFYING', 'REVIEW_REQUIRED', 'AUTHORIZED',
        'COMPLETED', 'REJECTED', 'CANCELLED', 'EXPIRED'
    )),
    CHECK (version >= 0 AND account_security_version >= 0),
    CHECK (expires_at > created_at),
    CHECK (updated_at >= created_at),

    CHECK (
        (authorized_at IS NULL AND authorization_expires_at IS NULL)
        OR
        (authorized_at IS NOT NULL
         AND authorization_expires_at IS NOT NULL
         AND authorized_at >= created_at
         AND authorization_expires_at > authorized_at
         AND authorization_expires_at <= expires_at)
    ),
    CHECK (
        status NOT IN ('AUTHORIZED', 'COMPLETED')
        OR authorized_at IS NOT NULL
    ),
    CHECK (
        (status IN ('COMPLETED', 'REJECTED', 'CANCELLED', 'EXPIRED')
         AND closed_at IS NOT NULL)
        OR
        (status IN ('PENDING', 'VERIFYING', 'REVIEW_REQUIRED', 'AUTHORIZED')
         AND closed_at IS NULL)
    ),
    CHECK (closed_at IS NULL OR closed_at >= created_at),
    CHECK (
        (status = 'COMPLETED'
         AND completed_at IS NOT NULL
         AND completed_at = closed_at
         AND completed_at >= authorized_at)
        OR
        (status <> 'COMPLETED' AND completed_at IS NULL)
    )
);
```

The constraints above check the shape and static relationships between values. They do not automatically validate evidence, authorized actors, or the entire state transition graph.

In PostgreSQL, a `CHECK` constraint is satisfied if the expression evaluates to `NULL`; therefore, conditions requiring a value must use `NOT NULL` or explicit `IS NOT NULL` checks. See [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

Do not write `CHECK (expires_at > now())` expecting the database to automatically close requests as time passes. Time-based validity conditions must be evaluated at the time of use; background jobs only help synchronize status labels and clean up data.

## 7. Concurrent Updates and Late-Arriving Requests

Two tabs may verify at the same time, a background job may close a request right when the user confirms, or an old request may be replayed after the request has already completed. Reading state and then unconditionally overwriting it introduces the risk of lost updates.

A statement transitioning from `PENDING` to `VERIFYING` can use the expected version:

```sql
UPDATE recovery_request
SET status = 'VERIFYING',
    updated_at = :checked_at,
    version = version + 1
WHERE id = :request_id
  AND account_id = :account_id
  AND status = 'PENDING'
  AND version = :expected_version
  AND expires_at > :checked_at
RETURNING id, status, version;
```

Parameters are bound values, and `checked_at` must come from a trusted server-side time source close to the decision point. The statement is called after verifying context; a client-supplied `account_id` does not establish authorization by itself.

Receiving zero returned rows can be due to a version conflict, wrong state, expiration, or context mismatch. The handling layer must re-read within the allowed scope and decide whether to respond or retry; do not drop the `version` condition to force success.

[PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) describes how the `WHERE` condition of an update is re-evaluated against the new row version under concurrent modifications in Read Committed mode. A conditional `UPDATE` binds the check and mutation of a single row into the same operation.

However, a single version column on the request does not protect all cross-table relationships. When a decision depends on the account, challenges, or approvals, an appropriate transaction, locking, and concurrency control mechanism must be chosen for the entire related dataset.

## 8. Completing the Request Together with the Protected Action

A critical mistake is marking `COMPLETED`, committing, and only then changing the password. If the password change step fails, the request claims it completed even though the action never happened. Doing the reverse in two separate commits can also allow the action to happen while the authorization remains reusable.

In a data model sharing a single transactional database, the final step can be structured according to this pseudocode:

```text
BEGIN TRANSACTION

  Lock account and request in a system-wide consistent order
  Re-read state and obtain a trusted timestamp after acquiring locks

  Check:
    - correct account, purpose, and action target
    - request is currently AUTHORIZED
    - both request and action authorization are still within validity window
    - account_security_version still matches the current generation
    - evidence, decision, and constraints have not been revoked

  Execute the exact authorized action
  Consume authorization and handle single-use evidence per policy
  Update request to COMPLETED, along with completed_at and closed_at
  Increment request version
  Update security generation or session state if policy requires
  Record audit event and notification intent within the same transaction

COMMIT
```

If any critical change fails, roll back the entire group of changes. Do not keep a completed status just so the UI looks successful.

`SELECT ... FOR UPDATE` is one row-locking tool that can be used in this style of processing. Keep transactions short and maintain a consistent lock order across all flows. See [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).

Do not hold database locks while waiting for a user to enter a code or waiting for an SMS provider to return a result. Notification delivery is dispatched after commit via an appropriate reliable mechanism; delivery failure must not roll back an already completed action or arbitrarily replay sensitive actions.

If the action spans multiple services or multiple data stores, a local transaction cannot guarantee atomicity across all of them. In that case, a dedicated orchestration model and execution state are required; `COMPLETED` must still be defined based on actual outcome, not merely having pushed a message.

## 9. Expiration, Cancellation, and Invalidating Stale Requests

`expires_at` governs validity at the time of use, even if the row still carries status `VERIFYING` because a background job has not run yet. Similarly, action authorization can expire before the request's overall deadline.

A system can use `account_security_version` to invalidate multiple old requests by incrementing the account's security generation. For this mechanism to be effective, all authorization and action execution paths must compare the generation under an appropriate concurrency mechanism.

Incrementing a number on the account does not automatically revoke sessions or tokens if the places consuming them do not check the generation or are not integrated with a revocation mechanism. The scope of each version type must be clearly defined.

When cancelling or rejecting, store the terminal state and internal reason at the level needed. Do not turn a detailed risk signal into a public message that helps attackers learn how to evade controls.

Do not automatically extend a request by updating `expires_at` on every code resend. If the product allows extension, there must be a clear policy on total limits, still-valid evidence, and revocation of previously granted authorizations.

## 10. Request Creation, Deduplication, and Avoiding Account Enumeration

The illustrative table requires `account_id` to be non-null, so it represents an internal transaction already bound to a target account. It does not require every public request submitting an arbitrary email to generate a request row with a real account.

The intake layer can handle rate limits, record the submission as needed, and return a consistent public response without creating fake accounts or meaningless foreign keys. Whether an internal request is created for an existing account must not leak account existence via returned data or easily distinguishable behavior.

An internal request ID should also not automatically appear in every public response if the presence or queryability of that ID exposes the account. If a public handle exists, that handle's contract must be designed for that context.

Retrying the same network request needs to be distinguished from opening a new recovery transaction. An idempotency key bound to the context and operation fingerprint, with a clear retention window, can be used. This key prevents duplicate creation; it does not prove identity or replace rate limits.

Do not add `UNIQUE(account_id, purpose)` and assume it is the right policy for every system. That constraint also forbids a history of multiple closed requests. If only one active request is allowed, a state model and concurrency coordination are needed to express that rule accurately.

## 11. Queries, Indexes, and Data Access Permissions

Two common query needs are viewing history by account and finding open requests that need expiration handling. Illustrative index examples:

```sql
CREATE INDEX recovery_request_account_created_idx
    ON recovery_request (account_id, created_at DESC);

CREATE INDEX recovery_request_open_expiry_idx
    ON recovery_request (expires_at)
    WHERE status IN (
        'PENDING', 'VERIFYING', 'REVIEW_REQUIRED', 'AUTHORIZED'
    );
```

A status-based index predicate does not need to include the current time. The background job's query adds `expires_at <= :checked_at`, while authorization checks evaluate expiration directly.

Do not treat the number of requests per account as the entirety of abuse prevention. Requests for non-existent identifiers, varying source origins, or transactions blocked before row creation still need handling at the appropriate layer.

The API should not directly serialize the entire entity. Public DTOs must restrict fields based on viewing permissions; internal statuses, policy versions, evaluation signals, and account details must not be returned to the requester by default.

Auditing should record the action, outcome, actor or executing component, and necessary linked context. Do not log plaintext tokens, OTPs, passwords, or backup codes. Identifying information and evaluation data require access control, retention windows, and handling upon account deletion according to system policy.

## 12. Operational Scenario

A password reset request has been authorized. The user opens two tabs and submits a new password in both at the same time. Simultaneously, a security operation on the account may render the old request invalid.

With a properly constrained model:

1. Each submission re-checks context, action, status, expiration, and security generation.
2. The completion flow locks or coordinates the related rows under the same rule.
3. Only one valid execution can consume the request's authorization.
4. Changing the password and marking `COMPLETED` are committed as one consistent group of changes.
5. The other tab cannot use previously read state to overwrite or execute the action a second time.
6. If another security operation invalidated the authorization before the final step was decided, the request cannot proceed merely because it previously held the `AUTHORIZED` status.

The recovery request entity must clearly express **which transaction, for which account, what is permitted, until when it remains valid, and whether the action has actually completed**. When these semantics are kept consistent across data, state transitions, and write transactions, the system has a solid foundation for recovering passwords, MFA, or passkeys without turning a progress indicator into account takeover permission.
