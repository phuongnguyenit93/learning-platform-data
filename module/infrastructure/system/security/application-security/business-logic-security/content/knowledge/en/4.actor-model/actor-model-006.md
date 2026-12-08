# Service account actor

A background worker can read many orders, call payment providers, and process jobs when no user is directly interacting. If the system treats "called by an internal service" as sufficient to perform any action, a user-created request could be executed by the worker with far broader privileges than that user holds.

A **service account actor** is an actor identified by an account or identity designated for software. In the **Actor Model** chapter, the goal is to model this actor in business decisions: what the service is permitted to do, on which objects, on whose behalf, and under what conditions.

This lesson places service accounts in the context of protecting approvals, pricing, object-level permissions, transactions, and idempotency. "Actor" here means a subject participating in business operations and security decisions; not the concurrency programming model using actors.

## 1. What does a service account represent?

A service account can represent an integration application, worker, scheduled job, or automated processing component. It allows the system to identify software requesting an action rather than using an employee's personal account.

Examples:

| Service actor | Work it may be assigned | Permissions that do not automatically follow from that work |
| --- | --- | --- |
| `payment-worker` | Execute eligible payment obligations | Self-approving orders, editing prices, or changing payout recipients |
| `export-worker` | Generate files within permitted request scope | Exporting all data merely because it can read the whole database |
| `notification-service` | Send notifications to valid recipients | Arbitrarily choosing recipients or exposing all internal fields |
| `inventory-sync` | Synchronize stock data per integration contract | Changing selling prices or granting user permissions |
| `scheduled-billing` | Initiate work per schedule and configured policy | Bypassing organization limits or re-charging completed obligations |

A service name is not a complete policy. Two systems both having `payment-worker` may grant it different permissions. Describe concrete capabilities rather than inferring from the name.

Identity layers must also be separated:

- **Business identity of the service:** subject used in authorization and audit decisions.
- **Instance or workload identity:** specific running process or execution session.
- **Authentication credentials:** tokens, certificates, or other mechanisms proving identity.
- **Infrastructure accounts:** accounts accessing databases, brokers, or file stores.

A database account with read access to many tables does not mean APIs may expose those tables to every caller. Technical privileges serving execution and business permissions must be linked intentionally.

## 2. Distinguishing initiator, approver, and executing service

Suppose a buyer creates a payment request; another person approves the order; then a worker calls the provider.

Three roles must be kept distinct:

| Role | Example | Meaning |
| --- | --- | --- |
| Initiator | `user-17` | Submits the request or starts the initial workflow |
| Approval decision maker | `user-42` | Accepts specific content per permissions and policy |
| Executing actor | `payment-worker` | Performs granted work within permitted scope |

If audit records only `payment-worker`, the system loses track of the initiator. If the worker is recorded as the approver, the system misinterprets an execution step as a business decision.

Under a policy prohibiting creators from self-approving, a worker running on behalf of the creator must not be treated as an independent person eligible to approve. Conversely, if the product has a genuine automated approval mechanism, define separate permissions, conditions, and an automated decision type. Do not disguise execution by a technical account as independent human approval.

A context may retain:

```json
{
  "initiator": {
    "type": "USER",
    "id": "user-17"
  },
  "executor": {
    "type": "SERVICE",
    "id": "payment-worker"
  },
  "tenantId": "organization-a",
  "workflowId": "workflow-909",
  "approvalId": "approval-325",
  "operationId": "payment-operation-771"
}
```

This is an illustrative data model. Fields must be server-created, validated, or retrieved from appropriate trusted sources. A JSON containing all these fields does not by itself prove the context is valid.

## 3. Two permission modes: autonomous and delegated execution

### 3.1. Service performs autonomous work

A scheduled task may have no user present at run time. For example, a service generating recurring invoices based on active contracts.

Its authority comes from an allowed system policy or business configuration:

```text
Service is permitted to
  generate invoices for eligible contracts,
  within managed organization scope,
  for valid billing periods,
  with amounts determined by server rules,
  when no corresponding obligation was previously created.
```

There is no need to invent a fake user as the initiator. The origin can explicitly record a scheduled task and reference the schedule, contract, or policy that granted authority.

"Autonomous" does not mean able to do everything. The service still has bounds by action, object, timing, state, and budget.

### 3.2. Service performs work on behalf of a user or workflow

A user requests an export and a worker runs later. The worker's broad technical permissions must not automatically expand the set of records the user is allowed to export.

One way to reason about this mode is:

```text
Permitted action
= capability granted to the service
  AND scope of the valid command or grant
  AND business conditions on the object.
```

The delegation scope can be decided from the requester's current permissions or a previously granted job-execution authority per policy. The contract must be chosen explicitly, especially when user permissions change while the job waits to run.

Do not use the formula "service permissions plus user permissions" to allow everything either party can do. A worker having broad infrastructure access is no reason for a restricted user request to become an all-privileged operation.

### 3.3. Do not mix the two modes when data is missing

If a delegated job loses initiator info or scope, do not default to converting it into a system job to keep running with broad privileges.

Similarly, an autonomous task with its own policy should not depend on an employee account that happened to create the schedule and later lost permissions. The durable authority of the schedule and conditions to revoke or modify it must be defined.

## 4. Service authentication is not yet business authorization

Authentication answers: "Which software is calling?" Authorization must also answer: "Is that software permitted to perform this action on this object in the current context?"

A decision may require the following layers:

| Check layer | Example |
| --- | --- |
| Recognized identity | Workload belongs to a registered and active service |
| Right audience and environment | Credentials intended for the API and environment being served |
| Right capability | Permitted to request payment execution, lacks approval permission |
| Right organization and object | Job is bound to organization A's order |
| Right work source | Command comes from an allowed producer or workflow |
| Right state and content | Order is approved and content is unchanged |
| Right impact limits | Amount, recipient, expiration, and budget remain valid |
| Corresponding effect not yet performed | Retries do not create a new charge |

A valid token, mTLS connection, or internal network channel can contribute to authentication at the corresponding boundary. They do not automatically verify all remaining business conditions.

Fields such as `X-Service-Name`, `isInternal=true`, or `role=SYSTEM` that an untrusted party could self-send must not be used as identity evidence. If a gateway attaches identity info, ensure only the verified gateway or channel can produce that authoritative context.

Identities and permissions must have clear environment scopes. A test workload must not receive production permissions merely by sharing the same service name.

## 5. Confused deputy flaw: using a service as a privileged executor

**Confused deputy** occurs when a privileged component is tricked into exercising its authority for a request lacking corresponding authority.

For example, an API lets users create an export with payload:

```json
{
  "tenantId": "organization-b",
  "requestedBy": "admin",
  "includeInternalFields": true,
  "filter": {
    "status": "ALL"
  }
}
```

A worker reads the queue with a broad-privilege account and trusts the fields above. A user in organization A can make the worker export organization B's data or include internal fields.

The flaw does not lie in the worker having technical ability to read data. The flaw lies in using that ability without binding it to the business request's permissions.

A design must:

1. Identify subject and organization at the authenticated boundary.
2. Check which dataset the requester has permission to create that job type over.
3. Store a scoped command or grant in a trusted source.
4. Have the worker check the command, source, and effective policy before executing.
5. Query within the exact scope and produce only permitted output data.
6. Protect both where results are stored and the download step.

An "internal" queue does not automatically make every message valid. You must know who has permission to publish, what the producer guarantees, and what the consumer still has to verify.

## 6. Writing invariants for service account actors

| Code | Invariant | Violation example |
| --- | --- | --- |
| S1 | Actions are bound to a verified service identity | Trusting a service name sent by the client |
| S2 | Service permissions are bounded by capability and object scope | Payment worker can also call the self-approval API |
| S3 | Autonomous vs delegated mode is explicitly defined | Job missing requester automatically escalates to a system task |
| S4 | Organization, object, and effect parameters bind to a valid command | Swapping `orderId` in a job to pay a different order |
| S5 | Service must not bypass object invariants | Executing payment when approval is stale |
| S6 | Initiator, approver, and executor are not conflated | Worker treated as an independent approver simply because it has another account |
| S7 | Retries or concurrency do not duplicate effects | Two workers both collect money for one obligation |
| S8 | Revocation, expiration, and permission changes have clear execution semantics | A revoked grant is still usable via job retry paths |
| S9 | Decisions and effects are traceable without logging authentication secrets | Logs contain tokens yet lack the corresponding order or operation |

These invariants apply across all relevant call paths: APIs, messages, schedules, and operational tools. Adding a new service account must not create a write path bypassing guards already present in user flows.

## 7. Example: worker only executes eligible payments

Suppose an order has states:

```text
DRAFT -> PENDING_APPROVAL -> APPROVED -> PAYMENT_PENDING -> PAID
```

The organization mandates that creators cannot self-approve. Approval binds to content version, amount, and currency. The worker only has the capability to initiate execution of already-approved obligations; it has no authority to edit prices or create approval decisions.

A flow can be organized as follows:

```mermaid
flowchart TD
    U[User requests] --> C[Scoped business command]
    A[Authorized approver] --> P[Content-bound decision]
    C --> W[Worker with verified identity]
    W --> G[Check service authority, command, and state]
    P --> G
    G --> T[Transaction writes PAYMENT_PENDING and outbox]
    T --> E[Execute with provider]
    E --> R[Confirm or reconcile outcome]
```

Conditions at the start step include:

- The service is active and permitted to perform the action type.
- The command belongs to an accepted source, correct organization, and correct order.
- Delegation basis or system policy remains sufficiently valid per contract.
- The order is in the appropriate state, with current content matching approved content.
- Amount, currency, and recipient are obtained from authoritative sources.
- The obligation has not been completed or is recognized as the same processing attempt.
- Relevant limits and financial conditions still hold.

Do not accept `amount` or `beneficiary` in a message as the sole decision source if they are merely client-influenceable data. Those values can be used for cross-checking, yet the decision must rely on content records, contracts, and data managed authoritatively by the system.

### 7.1. Java service illustration

The following snippet illustrates boundaries between service identity, verified command, and business state. Types and repositories must be implemented per application; this is not a complete payment processor.

`VerifiedWorkloadActor` comes from the service authentication layer. `VerifiedJobContext` is constructed after verifying source, scope, and command contents; it is not a renamed request body.

```java
@Transactional
public PaymentStartResult startPayment(
        VerifiedWorkloadActor workload,
        VerifiedJobContext job) {

    policy.requirePaymentExecutor(workload);
    policy.requireValidExecutionAuthority(workload, job);

    Order order = orders.findForUpdate(job.tenantId(), job.orderId())
            .orElseThrow(OrderNotVisibleException::new);

    policy.requireMayExecuteOn(workload, job, order);

    var existing = paymentOperations.findInScope(
            job.tenantId(), job.operationId());

    if (existing.isPresent()) {
        return replayPolicy.authorizedResult(
                workload, job, order, existing.get());
    }

    order.requireApprovedContent(job.expectedContentRevision());
    policy.requirePaymentLimits(order, job);

    PaymentOperation operation = paymentOperations.createFor(
            order.approvedPaymentTerms(),
            job.operationId(),
            job.initiator(),
            workload.principalId());

    order.markPaymentPending(operation.id());
    orders.save(order);
    outbox.append(PaymentRequested.from(operation));

    return PaymentStartResult.from(operation);
}
```

Critical contracts behind the code:

- Queries and related records must stay within organization scope.
- Replay results are returned only when matching the operation, business-meaningful content, and allowed access policy. One key must not be used to retrieve another operation's result.
- Approval guards check both current state and valid content, not merely a boolean flag set in the past.
- Creating the operation, transitioning state, and writing the outbox must share the appropriate transaction.
- Identifier constraints and anti-contention state conditions are needed; locking an order is effective only when update paths coordinate compatibly.
- If limit checks rely on shared resources outside the order, coordinate that data as well.
- Errors must roll back according to the application's transaction configuration.

In the example, the provider call occurs from a post-commit message-processing flow. A local transaction does not automatically roll back money already collected in an external system.

### 7.2. Do not treat timeout as proof of non-execution

If the provider collected money while the worker lost the response, retries must not create an independent collection merely because the service account still holds permissions.

Obligations, execution attempts, and deduplication identifiers per provider contract must be linked if available. Unknown outcomes must be queried or reconciled. A valid service identity does not eliminate the uncertainty of external effects.

## 8. Asynchronous commands, delegation, and permission changes

A job may run minutes or hours later. Meanwhile, the user loses permissions, the order changes content, or the grant is revoked.

Two policy styles usually need distinguishing:

| Policy | Meaning |
| --- | --- |
| Check current permissions | Job runs only if required subject and permission relationships remain valid at execution decision time |
| Pre-issued scoped execution grant | A stored decision permits performing specific work under dedicated conditions and expiration |

No single choice fits every workflow. A sensitive data report may require re-checking permissions at runtime and at download. A contractual obligation may continue processing under system authority even if the employee who submitted the request left the company.

If using grants, specify at minimum:

- Who has authority to grant and under which policy.
- Which service or actor group may use it.
- Specific organization, object, and action.
- Limits such as amount, data fields, usage count, or content version.
- Expiration and revocation mechanism.
- How to prevent reuse for another object or effect.

A valid grant is not blanket authority to bypass the state machine. Changed content or an already completed obligation can still make the work non-executable.

Long-lived user tokens should not be kept in payloads just so workers can run later. Command references or scoped execution grants can be stored for the worker to use under its own identity, while protecting reference data per design.

## 9. Service account and credential lifecycle

### 9.1. Permissions must bind to clear functions

Using one `system-admin` account for all workers makes limiting privileges and identifying which service actually caused effects difficult. Separate by function and environment when components have different authority levels.

Both identity issuance, mapping to application principals, and authorization decision points must be managed. A name string in a token or certificate only has meaning after its issuer, validity, and corresponding scope are verified.

Do not let missing organization configuration default to "access all organizations." If a multi-tenant service exists, that broad scope must be an explicitly granted permission, paired with per-job object checks.

### 9.2. Credential rotation must not create new benefits

Replacing tokens or certificates can change authentication credentials without changing the service's stable business identity.

Subject-scoped limits such as quotas or idempotency scopes should not accidentally reset every time credentials change or a new instance starts. Separate stable principal, executing instance, and authentication session.

Conversely, if a new service has different permissions, do not merge it with an old service merely because their display names match.

### 9.3. Revocation needs effectiveness boundaries

Disabling an account, revoking a grant, or rotating keys can affect new requests, still-valid tokens, permission decision caches, and running jobs differently.

Define what the system guarantees: blocking new job intake, checking before each effect, or halting executing work when an appropriate mechanism exists. Setting `disabled` in one table alone does not guarantee every consumer has stopped accepting that actor.

Authentication credentials must be provisioned and stored using appropriate protection mechanisms. Do not log raw tokens, keys, or connection strings into audit, tracing, or broadly readable payloads.

## 10. Tracing service account actions

A business event should link:

```text
Organization and object.
Action and content version.
Initiating person or source.
Executing service and instance if needed.
Command, grant, or policy creating authority.
Related approval decision.
Logical operation, attempt, and direct cause.
Actual outcome: committed, rejected, or unconfirmed.
```

For example, "payment-worker called API successfully" does not tell which order was paid, which charge relates, or whether the amount matched approved contents.

Audit must distinguish autonomous actions from delegated actions. If a service executes on behalf of a user, do not erase the service's trace from history and record only the user as if they called the provider directly.

Audit data also needs appropriate access controls. Someone viewing history must not read other organizations' info or receive authentication secrets merely for holding operational support rights.

For changes requiring mandatory trails, the design must bind audit to committed state rather than emitting a "succeeded" line before the transaction finishes.

## 11. Testing from the service actor perspective

| Scenario | How to set up | Property to verify |
| --- | --- | --- |
| Right-function service | Valid workload executes eligible job | In-scope effect with origin trail |
| Spoofed identity | Client sends service name or header | Not granted authority solely from self-declared data |
| Right identity, wrong action | Payment worker calls approval or edits price | Rejected even though authentication succeeds |
| Wrong environment or audience | Use out-of-scope credentials | Not accepted as credential for current API |
| Wrong organization | Modify organization in job or command | Does not operate outside granted scope |
| Wrong object | Use grant for order A on order B | Mismatched binding detected |
| Missing authority source | Delegated job loses initiator or grant | Does not silently promote to all-privileged system task |
| Self-approval via worker | Creator triggers service to approve on their behalf | Creator–approver separation policy is not bypassed |
| Changed content | Job references stale revision | Does not execute against stale approval |
| Tampered effect | Change amount or recipient in message | Does not use unauthorized values |
| User loses permissions | Permissions change while job awaits execution | Outcome matches current policy or defined grant |
| Grant expired or revoked | Re-run job with unusable grant | Not accepted via retry path or another consumer |
| Retries and concurrency | Two workers pick up same operation | Does not duplicate effects; replay has right semantics |
| External system timeout | Effect occurred, response lost | Does not create unauthorized new execution attempt |
| Credential rotation | Service receives new credentials | Does not reset quota or split same operation into a new attempt |
| Operational paths | Re-run from admin tool or dead-letter queue | Preserves permission scope, state, and trails |

Unit tests suit authorization decisions and scope construction. Integration tests must check boundary authentication, principal mapping, transactions, and race conditions. Asynchronous flows must test producer, consumer, command data, retries, and external effects.

Do not check HTTP codes alone. Verify whether objects changed, whether out-of-scope operations or files were created, how many actual effects occurred, and whether audit accurately recorded subjects.

## 12. How to model a service account actor

For a new service, the contract can be described in order:

1. **Identification:** which identity represents the service, which mechanism verifies it, and which environments are accepted?
2. **Capabilities:** which business actions are permitted; which belong to other actors?
3. **Scope:** which organization, object, and impact limits apply to each job?
4. **Authority source:** is the service autonomous per policy or executing a workflow's command or grant?
5. **Guards:** which state, approved content, object-level permissions, and limits must be checked before effects?
6. **Duplication and failures:** how is the same operation identified; how are timeouts and concurrency handled?
7. **Lifecycle:** what semantics do credential rotation, permission revocation, and pending jobs have?
8. **Evidence:** can audit link initiator, approver, executing service, and outcome?

A concrete contract might be:

> Payment worker may only initiate execution of granted payment obligations within verified organization and order scope. Amount and recipient come from authoritative data; current content must match the approval decision. The service has no permission to self-approve or edit prices. Retries preserve the operation identifier and create no additional charges.

A service account is an actor with concrete responsibilities and limits. Properly modeling identity, scope, and authority provenance keeps business rules intact as work moves from users to APIs, queues, workers, and external systems.
