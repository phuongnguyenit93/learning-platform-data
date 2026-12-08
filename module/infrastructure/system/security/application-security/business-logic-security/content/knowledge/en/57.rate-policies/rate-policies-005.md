# Rate policy exception: managing rate limit exceptions safely

## 1. An Exception Is a Bounded Business Decision

In the **Rate Policies** chapter, a rate policy exception is a decision allowing a rate limit different from the default policy to apply within a specific scope. For example: increasing data import throughput for a partner for 15 minutes, supporting a scheduled migration, or temporarily granting extra capacity for an approved task.

An exception is not merely a performance setting. It alters the capacity to generate actions, consume resources, and affect other users, so it must be protected like a sensitive privilege.

Running example:

~~~text
Tenant: ACME
Subject: integration application CRM_SYNC
Action: IMPORT_CUSTOMERS
Default: 10 requests/second, burst 20
Exception: 30 requests/second, burst 60
Duration: 15 minutes
Change scope: rate bucket for this application and action

Controls that remain active:
  Permission to import data into the target project
  Shared tenant ceiling
  Record-count rate limit
  Total period record quota
  Concurrent job limit
  Platform protection ceiling
~~~

Increasing request rate does not mean importing data without authorization or bypassing workload limits. If each request contains many records, the record-count controller may still be the actual bottleneck.

The goal of this lesson is to design exceptions so they can be granted properly, enforced properly, expired properly, and revoked, while preventing clients, retries, or configuration changes from turning them into a bypass around business rules.

## 2. Distinguishing Exceptions from Similar Mechanisms

| Mechanism | Meaning | Key Constraint |
| --- | --- | --- |
| Default policy | Normal limit for a type of subject and action | Must come from a trusted configuration source |
| Temporary exception | Modifies a subset of parameters within an approved scope | Has subject, ceiling, duration, and justification |
| Plan or contract change | Adjusts long-term entitlements | Goes through commercial workflows and matching permissions |
| Quota | Total resource consumption entitlement over a scope/period | Does not automatically increase merely because rate increased |
| Concurrency limit | Number of concurrently active jobs | Not equivalent to requests/second |
| Arbitrary exemption | Skips all controls | Not a bounded exception model |

A dangerous implementation is adding `if (isVip) return ALLOW;` before all checks. That approach does not specify which limits are bypassed, until when, or who approved it.

In this lesson, an exception is a **scoped parameter override** of the selected policy. It does not produce an unconditional allow result.

### 2.1. Request Rate vs. Business Cost

If each import request accepts up to 100 records, a 30 requests/second limit can correspond to a far larger workload than a request reading a single record.

Distinguish the meters:

~~~text
REQUEST_ATTEMPTS      : number of API calls
CUSTOMER_IMPORT_ITEMS : number of records admitted for processing
ACTIVE_IMPORT_JOBS    : number of currently active jobs
PERIOD_IMPORT_QUOTA   : total records in the period
~~~

An exception on `REQUEST_ATTEMPTS` does not alter other meters unless an explicit separate decision permits it. Batches, filter parameters, or job types must not turn a rate-raised request into unbounded work.

## 3. Business Invariants of an Exception

### 3.1. Right Subject, Right Action, Right Scope

An exception is valid only when all of the following match simultaneously:

~~~text
tenant
subject or service identity
action/policy dimension
resource scope if applicable
approved policy version
validity time window
approval and revocation state
~~~

An exception for CRM_SYNC does not automatically apply to every application in ACME. An exception for importing data does not apply to exporting data or changing admin permissions.

For specific resources, object-level authorization is still checked independently. Matching a policy exception does not prove the actor is allowed to operate on that resource.

### 3.2. Only Modify the Approved Policy Dimension

The final decision has the form:

~~~text
allow =
    valid authentication
    AND valid object-level authorization
    AND business state permits
    AND sufficient remaining quota
    AND concurrency permitted
    AND all mandatory rate policies allow
~~~

An exception transforms only the policy in the granted dimension. Remaining controls continue to apply under their current versions.

Do not take a minimum across limits with different units and assume they are properly combined. Requests/second, records/second, and concurrent jobs each require their corresponding checks.

### 3.3. Clear Ceilings and Expiration

A bounded exception uses the interval:

~~~text
starts_at <= decision_time < expires_at
~~~

At exactly `expires_at`, the exception is no longer selected. Status-update workers that have not yet run must not extend that window.

Parameters require bounds under the exception management policy:

- Maximum rate and maximum burst.
- Maximum duration.
- Eligible subject and action scopes.
- Maximum total increase acceptable for a tenant or service group.
- Approval authority matched to the increase size and risk.

Do not interpret a missing expiration date as "never expires". Long-term needs should be managed as formal policy or entitlement changes, not via unreviewed chains of indefinite exceptions.

### 3.4. Changes Must Not Mint Extra Budget Outside the Decision

Re-issuing, toggling, or changing an exception's revision must not automatically refill the bucket. If every policy change creates a fresh bucket full of tokens, someone able to request multiple exceptions can continuously obtain new bursts.

Nor may a request pick whichever matching exception still has the most tokens left, or stack all matching exceptions together.

Counters must have a stable identity by meter and business scope. Revisions and exception IDs serve policy resolution, not as a backdoor to create a new balance.

### 3.5. Decisions Must Be Traceable

Each exception must link:

- Who requested it, who approved it, and under what authority.
- Approved content and version.
- Start, end, and revocation timestamps.
- Source policy along with mandatory ceilings.
- Which revision each enforcement point received.
- Decisions that applied or rejected the exception.

A free-text note like "agreed to raise rate" is insufficient to specify the exact increase and permitted scope.

## 4. Trust Boundaries and Threat Model

### 4.1. Clients Must Not Self-Select Exempt Status

The following fields are not evidence:

~~~json
{
  "tenantId": "other-tenant",
  "isInternal": true,
  "isVip": true,
  "rateLimitExempt": true,
  "approved": true,
  "allowedRate": 999999,
  "expiresAt": "2099-01-01T00:00:00Z"
}
~~~

Clients may request an increase, but the approved value used for enforcement must be determined by the server from authoritative data.

A header `X-Rate-Exception: true` or an exception ID in the request does not make an exception valid. The resolver must independently verify actor, tenant, action, scope, and time.

If IP is used as an identifying dimension, rely only on addresses determined through trusted ingress/proxies with clear header-handling rules. Do not use an arbitrary caller-sent `X-Forwarded-For` as grounds to grant an exception.

### 4.2. Control Plane and Data Plane Have Different Privileges

The **control plane** creates, approves, modifies, and revokes exceptions.

The **data plane** applies policies to actual requests or jobs.

A service permitted to call the data import API is not automatically permitted to modify rate-limit policies. Support staff who can view configurations are not automatically permitted to approve exceptions.

| Principal | Illustrative Capability | Condition |
| --- | --- | --- |
| Tenant operator | Request rate increase | Valid tenant and managed application |
| Approver | Approve within authority | Valid scope, increase ceiling, and duration |
| Enforcer | Read policy and consume tokens | Cannot widen the approved spec |
| Responder | Revoke or handle emergency exceptions | Dedicated authority and audit |
| Auditor | Read decisions and history | Read permission for relevant scope |

If policy requires separation between requester and approver, enforce that relationship in the approval command. Two different role names held by the same person can still violate separation-of-duties requirements.

### 4.3. Typical Abuse Behaviors

| Behavior | Exploitable Vulnerability | Control |
| --- | --- | --- |
| Swapping tenant or subject | Exception looked up by ID alone | Authorization and tenant-scope binding |
| Sending spoofed internal headers | Trusting client input | Authenticated identity, trusted ingress |
| Using import exception for another API | Overly broad URL or prefix matching | Server-canonicalized action/policy keys |
| Requesting many small exceptions | Stacking or arbitrarily picking highest limit | Overlap rules and aggregate budgets |
| Toggling on/off repeatedly | Each revision creates a full bucket | Stable meter key and state-preserving transitions |
| Rotating API keys | Bucket bound only to short-lived credential | Stable business subject and parent ceilings |
| Editing after approval | Approval sign-off not bound to content | Immutable spec or approved revision/hash |
| Calling during cache errors | Fail-open skips all checks | Defined fallback preserving mandatory ceilings |
| Resending approve/extend | Retries keep adding duration | Idempotency and business identity |
| Expired yet node holds cache | Relying solely on APPROVED status | Time predicate and version control |

### 4.4. Canonicalize Actions Before Matching

A business action can traverse multiple routes, API versions, or background tasks. If each route uses a different policy key, callers can split load across equivalent paths.

The server should map classified requests to canonical actions and meters. Request content can affect weights, but must not rename meters to dodge a throttled bucket.

Do not use an unnormalized URL string, a client-declared action name, or a debug label as the sole source for exception decisions.

## 5. Lifecycle, Approval, and Modification of Exceptions

### 5.1. Decision State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: Submit request
    PENDING --> APPROVED: Approve specific spec
    PENDING --> REJECTED: Reject
    APPROVED --> REVOKED: Revoke
    APPROVED --> EXPIRED: Record expiration
    REJECTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

`APPROVED` does not mean active at all times. An approved exception before `starts_at` must not be used; an exception past `expires_at` must also not be used even if its status field has not yet changed.

Propagation to enforcement points has its own timeline. "Approved in the database" and "all enforcement points have received the policy" are not the same event.

### 5.2. Approval Must Bind to the Full Spec

The spec must include at minimum:

~~~text
tenant, subject, action, scope
policy dimension
base policy revision
rate, burst, and units
starts_at, expires_at
reason and capacity justification
which limits can and cannot be relaxed
~~~

An approval stamp on the exception ID alone is insufficient if the fields above can still be edited directly.

A hash of the canonicalized spec can be stored alongside the approved revision. Hashing binds content within the workflow; it does not replace authorization, write-path protection, or proving any given actor has approval authority.

### 5.3. Modifying Content After Approval

If subject, action, rate, burst, or expiration changes:

1. Create a new revision/spec or a new decision.
2. Re-evaluate ceilings and approval authority.
3. Approve the exact new content.
4. Activate per the designed replacement rules.
5. Retain history of the old revision.

Do not mutate `expires_at` in place while keeping the old "approved" proof as if nothing changed.

Extensions are changes requiring authority. Retrying the same extend command must not add another time increment each time.

### 5.4. Approval Is Not a Single-Use Entitlement

A rate exception typically applies across many requests during its validity window. Do not "consume the approval" after the first request like a one-time payment command.

What requires deduplication are operations to create, approve, extend, and any separate budget-increase grants if applicable. Using multiple requests remains governed by rate, burst, quotas, and related limits.

Confusing the two models causes opposite bugs: either the exception stops working after the first request, or a single approval is reused to spawn endless new exceptions.

## 6. Data Model and Management Commands

### 6.1. A Minimal Spec

Illustrative PostgreSQL schema for exceptions by tenant, subject, action, and one policy dimension:

~~~sql
CREATE TABLE rate_policy_exception (
    tenant_id UUID NOT NULL,
    exception_id UUID NOT NULL,
    subject_id UUID NOT NULL,
    action_code TEXT NOT NULL,
    dimension_code TEXT NOT NULL,
    base_policy_revision BIGINT NOT NULL CHECK (base_policy_revision > 0),
    spec_revision BIGINT NOT NULL CHECK (spec_revision > 0),
    refill_units_per_second NUMERIC(18, 6) NOT NULL
        CHECK (refill_units_per_second > 0),
    burst_units BIGINT NOT NULL CHECK (burst_units > 0),
    starts_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('DRAFT', 'PENDING', 'APPROVED',
                  'REJECTED', 'REVOKED', 'EXPIRED')
    ),
    requested_by UUID NOT NULL,
    approved_by UUID,
    approved_spec_hash BYTEA,
    approved_at TIMESTAMPTZ,
    reason TEXT NOT NULL,
    PRIMARY KEY (tenant_id, exception_id),
    CHECK (expires_at > starts_at),
    CHECK (approved_by IS NULL OR approved_by <> requested_by),
    CHECK (
        state NOT IN ('APPROVED', 'REVOKED', 'EXPIRED')
        OR (
            approved_by IS NOT NULL
            AND approved_spec_hash IS NOT NULL
            AND approved_at IS NOT NULL
        )
    )
);
~~~

This example schema enforces separation between requester and approver. If the product follows different rules, model the corresponding authorization rather than dropping checks merely to make a particular command run.

Maximum limits, maximum duration, approver eligibility, resource scope, and subject permissions still require server-side policy checks. Composite foreign keys should preserve tenant-scoped relationships appropriately.

Do not use binary floating-point types for parameters if tokens must be computed accurately in smallest units. The enforcer can use fixed-point or a numeric representation with defined precision.

### 6.2. The Approval Command Must Be a Transaction

Reference flow:

1. Authenticate actor and verify approval authority within the tenant.
2. Acquire idempotency processing ownership.
3. Lock the policy scope or coordination record for the relevant scope.
4. Lock the exception and verify revision/state.
5. Validate spec, exception ceilings, and overlapping exceptions.
6. Persist approval proof bound to the exact spec.
7. Record the new policy revision and deployment outbox entry.
8. Write audit and idempotency result.
9. Commit before returning the result.

Locking only the exception row does not prevent two exceptions with different IDs from being approved concurrently for the same scope. A shared coordination point or equivalent constraint is required to enforce overlap rules and total budgets.

### 6.3. Command-Layer Pseudocode

~~~java
ApprovalResult approve(Actor actor, ApproveExceptionCommand cmd, String key) {
    TenantId tenant = actor.verifiedTenant();
    access.requireCanAttemptApproval(actor, tenant, cmd.exceptionId());

    return transactions.required(() -> {
        IdempotencyDecision idem = idempotency.claimOrReplay(
            tenant, actor.id(), "APPROVE_RATE_EXCEPTION_V1",
            key, requestHash.of(cmd)
        );

        if (idem.isReplay()) {
            access.requireCanReadApproval(actor, idem.result());
            return idem.result();
        }

        ScopeKey scope = exceptions.readVerifiedScope(tenant, cmd.exceptionId());
        policyScopes.lock(scope);
        RateException exception = exceptions.lock(tenant, cmd.exceptionId());

        policy.requireScopeUnchanged(scope, exception);
        access.requireCurrentApprovalAuthority(actor, exception);
        policy.requirePendingRevision(exception, cmd.expectedRevision());
        policy.requireWithinExceptionCeilings(exception);
        policy.requireNoConflictingApprovedScope(exception);
        policy.requireSeparationOfDuties(actor, exception);

        Instant decisionTime = databaseClock.currentInstant();
        policy.requireStillApprovable(exception, decisionTime);

        ApprovedSpec approved = approvals.bindExactSpec(actor, exception);
        PolicyRevision revision = policyScopes.advanceRevision(scope);
        exceptions.markApproved(exception, approved, revision);
        outbox.appendPolicyUpdate(scope, revision);
        audit.appendApproval(actor, exception, approved);

        ApprovalResult result = ApprovalResult.accepted(
            exception.id(), revision, "PENDING_ENFORCEMENT"
        );
        idempotency.complete(idem.requestId(), result);
        return result;
    });
}
~~~

This is pseudocode. Repositories must genuinely implement the described locking protocol and tenant scoping. If scope is read before locking, verify it has not changed as shown; an alternative design can make scope immutable from creation.

Calls to the enforcement system stay outside the SQL transaction. The outbox makes updates deliverable and retryable, but it does not make every enforcement point update instantaneously.
