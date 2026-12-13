# Support request velocity

## 1. Why do support workflows need business-logic limits?

**Support request velocity** is the rate at which actions occur within a support request workflow: creating tickets, sending replies, reopening requests, uploading files, and triggering notifications. Protecting this workflow requires looking at the actual workload and side effects generated, rather than merely counting calls to a URL.

A single ticket creation request can simultaneously:

- Write data and store attachments.
- Enqueue work for triage, file scanning, or search indexing.
- Send confirmation emails and notify followers.
- Assign agents, start response-time SLAs, and consume handling time.

Suppose each ticket requires an average of six minutes of initial triage. One hundred unnecessary tickets can generate roughly ten hours of triage work, even though the API only takes a few seconds to accept them. This hypothetical example illustrates how business resources can be exhausted long before server resources.

In the **Rate Limit Abuse** chapter, this topic connects directly to protecting business rules: who may request support for which object, which actions create new work, which state transitions are permitted, and how many side effects a single retry may produce. The goal is to preserve the ability to receive and process legitimate requests, even under automated abuse.

OWASP API4 covers both infrastructure resources and pay-per-call services such as email, SMS, and external calls. Support workflows can consume all of those simultaneously; see [OWASP API4:2023 — Unrestricted Resource Consumption](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/).

After this lesson, learners should be able to formulate invariants for support request velocity, select trustworthy rate-limit keys, handle retries and concurrency, and test tickets, queues, and resulting notifications together.

## 2. Identifying the units to count

Not every request has the same cost, and not every request creates a new ticket.

| Unit | Examples | Appropriate controls |
|---|---|---|
| Incoming request | API calls, webhook replays, status polling | Request budgets, input size caps, timeouts |
| New ticket | Creating an independent support case | Creation limits per principal and tenant |
| Reply | Adding content to an existing ticket | Limits per sender and per ticket |
| Ticket reopen | Moving a resolved request back to active handling | State checks, authorization, and work-recreation budgets |
| Active requests | Tickets in states defined as unresolved | Active-count quotas, updated transactionally |
| Attachments | Uploading images, documents, error logs | Limits on file count, bytes, duration, and processing jobs |
| Outbound notifications | Confirmation emails, reminders, SMS | Budgets per event, recipient, tenant, and provider |

Three distinct quantities must be separated:

```text
Input rate: number of new actions within a time window.
Active backlog: volume of unresolved requests at a given moment.
Processing rate: number of items completed by workers or staff over time.
```

An account creating one ticket per hour can still accumulate too many unresolved requests. Conversely, a customer experiencing multiple genuinely independent issues should not be treated as abusive merely for having several open tickets. Quotas and exception workflows should reflect service tiers, contracts, and operational capacity.

## 3. Abuse models and trust boundaries

A common scenario is a caller submitting many nearly identical requests, altering titles, or switching channels to evade counters. They may use a valid account; successful authentication does not prove the volume of work created is legitimate.

Scenarios to consider include:

1. **Queue flooding:** creating tickets faster than triage capacity, forcing real requests to wait.
2. **Notification amplification:** each reply sends emails to many followers or triggers paid service calls.
3. **Abusing someone else's identity:** entering a victim's email address to spam them or exhaust their quota.
4. **Object-hopping evasion:** repeatedly creating new tickets once an existing ticket hits its reply limit.
5. **Channel-splitting evasion:** distributing traffic across web, mobile, email, and partner APIs.
6. **State-transition abuse:** closing and reopening tickets to trigger notifications, reset SLAs, or push tickets to the top of the queue.
7. **Retries with duplicate side effects:** a single customer submission turns into multiple tickets due to timeouts, webhook replays, or worker retries.

Trust boundaries must be explicitly defined:

- Client-supplied `customerId`, `tenantId`, `priority`, `assignee`, or `status` do not automatically become authorized data.
- A ticket ID is not proof of permission to view or reply to a ticket.
- An email service verifying a webhook proves only the webhook source under the integration contract. It does not prove the email sender is authorized to act on every ticket referenced in the message.
- The email address in the `From` field, quoted body text, and thread headers do not grant access to private content.
- An anti-bot token is a signal; it does not grant additional ticket permissions or bypass business quotas.

## 4. Writing concrete invariants

A policy can start from the following invariants:

```text
Only authorized principals may create or reply to requests for the relevant object.
Every channel creating the same type of work must pass through the shared business policy.
Accepted new actions must not exceed defined budgets.
Active tickets must not exceed quota if the business applies such a quota.
An idempotent operation produces at most one corresponding business outcome.
Event retries do not multiply notifications or state changes.
Clients cannot self-escalate priority, add unauthorized recipients, or assign staff arbitrarily.
```

Illustrative policy example for one type of authenticated account:

| Scope | Hypothetical policy | Notes |
|---|---|---|
| New ticket creation per account | Max 3 tickets in any 10-minute window | Blocks rapid bursts |
| New ticket creation per account | Max 12 tickets in any 24-hour window | Curbs sustained abuse |
| Replies per account | Max 8 replies in any 1-minute window | Aggregated across tickets and channels |
| Replies on a single ticket | Separate threshold for traffic targeting one object | Does not replace sender authorization checks |
| Active tickets | Quota based on service tier and defined needs | Not a time window |
| Requests, uploads, notifications | Separate per-resource budgets | One ticket does not permit unlimited side effects |

The thresholds above are solely for illustration, not default settings. They must be derived from legitimate traffic distributions, product incident spikes, customer needs, and support team capacity. Enterprise accounts sharing an organization may need per-member models combined with organizational quotas.

With an exact sliding window, a creation limit can be written as:

```text
For every principal s and every point in time t:
newTicketsAdmitted(s, interval (t - 10 minutes, t]) <= 3
```

`newTicketsAdmitted` is the number of new operations granted permission to proceed to ticket creation. If ticket persistence fails after consuming a slot, the limiter may conservatively count more than the actual number of persisted tickets. Do not refund a slot by default when it is unknown whether the request produced side effects.

An active-ticket quota requires an independent definition, such as:

```text
activeTickets(s) = count of tickets for s in state OPEN or WAITING_SUPPORT
activeTickets(s) <= activeTicketLimit(s)
```

This is merely an illustrative set of states. If `WAITING_CUSTOMER` also consumes quota, it must be included in the counted state set. Any state transition affecting quota must be handled consistently with the ticket record.

## 5. Action-weighted costing and amplification limits

Counting one request as one unit can miss the real workload. An API accepting ten requests in a batch must not create ten tickets on the budget of one ticket.

Weighted workload budgets can also be used. Illustrative example:

```text
Create new ticket: 4 work units.
Add reply: 1 work unit.
Reopen ticket: 2 work units.
```

With a budget of 20 units over a chosen interval, three new tickets and four replies consume `3 × 4 + 4 × 1 = 16` units. The server must determine the action type and weight from policy; clients must not declare a ticket as a reply to pay a lower cost.

Weights are a management model and do not measure exact human handling minutes. They require calibration and do not replace other limits:

- Maximum recipients per notification.
- Total upload bytes per request, principal, and time window.
- Decompressed size and scanning or conversion cost when handling archives.
- Number of background jobs spawned by a single action.
- Retry counts and concurrently executing jobs.
- Budgets for sending email, SMS, or calling external services.

Notification recipients must be derived from authorized ticket followers and server-side policy. Never use an arbitrary `cc` list from the client directly to send support content. Permission to add followers must also be checked, because tickets can contain sensitive data.

Rate limiting deliveries to a single address helps protect recipients from message floods. However, an address entered in anonymous requests must never exhaust the ticket-creation quota of the account owning that address. **The identity creating work** and **the notification destination** are two separate control scopes.

## 6. Choosing rate-limit keys from trusted data

For logged-in users, business keys can be:

```text
tenantId + authenticatedSubjectId + SUPPORT_CREATE
tenantId + authenticatedSubjectId + SUPPORT_REPLY
```

These two budgets are independent per action, yet each covers all channels linked to the same principal. A combined total-work budget can be added to prevent switching back and forth between action types to generate excessive load.

| Scope or signal | Role | Limitation of signal |
|---|---|---|
| Authenticated principal | Links actions across sessions, devices, and IPs | One person may hold multiple accounts, or accounts may be shared |
| Tenant or organization | Protects capacity and fairness across customers | One abusive member can impact colleagues if only tenant keys exist |
| Ticket | Caps replies and state transitions on one request | Creating new tickets can evade this without a principal key |
| IP via trusted proxy | Blocks excessive sources before identity is established | NAT mixes multiple real users; source addresses can change |
| Guest session | Groups a portion of unauthenticated activity | Recreating sessions breaks linkage |
| Integration or partner app | Manages webhook and machine-to-machine API traffic | Must distinguish valid retries from new work |
| Notification recipient | Prevents flooding a single destination | Cannot be used as proof of who submitted the request |

Do not use only a composite `IP + subjectId` key for all controls. If every pair gets a fresh budget, changing IPs resets the limit for the same account. Separate budgets per account and per network source are needed when policy requires both.

Trust forwarding address headers only from a configured trusted proxy chain. An arbitrary `X-Forwarded-For` header set by the caller is not a valid basis for determining request origin.

For guest users, require address verification or step-up verification when risk is high. Prior to verification, restrict the ability to send notifications to third parties and do not grant account permissions solely from an entered email address. Never automatically merge private tickets from callers who supplied the same email string without adequate proof.

If replying to tickets via email using tokens is supported, the token is a capability that must be designed and protected: unguessable, scoped to the exact ticket and action, with expiration or revocation aligned with the threat model. It is not a master key to view all of a customer's requests.

## 7. Unified enforcement across channels and instances

A support service often has multiple entry points:

```text
Web form -> support API
Mobile app -> support API
Inbound email -> mail intake -> support command
Partner -> webhook or API -> support command
```

Adapters should translate inputs into server-defined business commands such as `CreateSupportTicket`, `AppendSupportReply`, or `ReopenSupportTicket`. The shared policy must be enforced before writing new work or triggering external side effects.

Never subject web forms to quotas while leaving the email channel unthrottled. When an email sender has not been securely linked to an account, apply policies for unverified sources and the corresponding integration budgets; do not claim unified per-user quotas are enforced.

Algorithm choice must match how the policy is specified:

- **Fixed window:** simple, but allows two bursts right around window boundaries.
- **Exact sliding window:** fits requirements like "at most three times in any ten minutes," at the cost of storing and updating appropriate state.
- **Approximate sliding window:** requires documenting and testing acceptable error margins.
- **Token bucket:** permits bursts up to bucket capacity and refills at a steady rate; not equivalent to a strict sliding-window limit.

A bucket of capacity three can admit three tickets immediately and continue issuing tokens over time. Do not describe it as "never more than three tickets in any ten minutes" if the refill rate allows another token within that period.

Across multiple instances, slot consumption must be atomic in a shared scope:

```text
tryConsume(trustedScope, action, serverCalculatedCost)
  -> ALLOWED
  -> DENIED(retryAfter)
  -> UNAVAILABLE
```

Never split this into `read count -> if below limit -> increment`, as concurrent requests can all be admitted simultaneously. Per-process counters also multiply total budget when scaling out instances.

The state store must have appropriate TTLs, reliable clock handling, and policies for timeouts, failovers, and evictions. Never take client timestamps to determine windows. Never rotate key formats on every deployment in a way that accidentally resets everyone's budgets.

If multiple keys are checked sequentially, budget on earlier keys may be consumed before a later key rejects the request. This conservative counting can be acceptable if explicitly defined. Do not perform uncoordinated compensating refunds. If all-or-nothing semantics are required, the atomic boundary must genuinely cover all keys within the storage architecture, including sharding or deployment region constraints.

Exact active-ticket quotas should rely on durable business data and transactions. Volatile rate-limit counters are not a reliable single source of truth for the count of existing tickets.

## 8. State machine controls and object-level authorization

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> OPEN: Valid ticket creation
    OPEN --> WAITING_SUPPORT: Intake or triage
    WAITING_SUPPORT --> WAITING_CUSTOMER: Customer input needed
    WAITING_CUSTOMER --> WAITING_SUPPORT: Valid customer reply
    WAITING_SUPPORT --> RESOLVED: Agent resolves
    RESOLVED --> WAITING_SUPPORT: Reopen per policy
    RESOLVED --> CLOSED: Close per policy
```

The diagram does not mean everyone may trigger every transition. Each state transition requires an authorized principal, a valid prior state, preconditions, and corresponding side effects.

For example:

- Customers can reply to their own or validly shared tickets, but must not create internal staff notes.
- Only authorized roles may change assignees, official priority, or resolution status.
- Closing a ticket does not clear the history of creation-rate counters.
- Reopening a ticket requires budget and state checks; it is not a free way to repeatedly bump a request to the front of the queue.
- Never reset SLA deadlines merely because a client requests a state change. SLA calculations must follow server-side rules with an audit trail.

If a ticket in a state excluded from the active quota is reopened, that action must reclaim an active slot in the same transition transaction. If no slot remains, the system follows an explicit policy, such as temporary rejection or routing to a controlled review flow.

For closed tickets that cannot be reopened, a follow-up request can be created and linked to the old ticket. The follow-up remains subject to standard work-creation policies; linking to an old ticket does not grant an unlimited budget.

Customer-reported priority should only be treated as input metadata. The server must triage and verify before granting access to priority queues. If anyone can set `priority=CRITICAL` to bypass rate limits, standard limits become ineffective.

## 9. Idempotency, deduplication, and transactions

### 9.1. Separating retries from new work

When customers submit a request and receive no response, they may retry. When a provider receives no webhook acknowledgment, it may also redeliver. Customers should never be forced to guess whether their previous attempt created a ticket.

| Scenario | Expected handling |
|---|---|
| Same idempotency key, same principal, same payload | At most one operation executed; replay existing result where appropriate |
| Same key but different payload or target object | Reject with conflict; do not silently discard the new payload |
| Same key still processing | Return processing status or ask client to check back per contract |
| New key, similar content | Still subject to new-work budget; may suggest using the existing ticket |
| Same provider event redelivered | Deduplicate by event ID within the trusted integration scope |
| Worker receives the same event again | Do not re-apply already processed business side effects |

The idempotency scope should include tenant, principal or integration, action type, and key. The payload fingerprint must cover meaningful fields such as target ticket, content, related objects, and file references. Allowed fields and canonicalization rules must be explicitly defined.

Never use a global key across the entire system and return someone else's ticket on collision. Also never use the idempotency key as the primary quota key, as callers can generate new keys continuously.

For webhooks, verify signatures or credentials and replay protection per the provider contract before trusting event IDs. For emails, do not assume sender-supplied `Message-ID` headers are globally trustworthy identifiers. Deduplication must be scoped to verified connectors and sources, combined with intake system rules.

Content similarity comparison can help detect spam or suggest merging requests, but it does not replace exact idempotency. Two different customers can report the same product bug using the exact same phrasing. Never automatically merge their private data solely because the text matches.

### 9.2. Transaction for ticket creation and quota reservation

For active-ticket quotas, an unprotected "count existing then insert" pattern can exceed the threshold under concurrency.

One option is a conditional update on a quota row initialized from trusted policy:

```sql
UPDATE support_active_quota
SET active_count = active_count + 1
WHERE tenant_id = :tenantId
  AND subject_id = :subjectId
  AND active_count < active_limit;
```

Proceed only if exactly one row is updated. The quota update, ticket insert, outbox event insert, and idempotency record completion must occur within the same database transaction. If the ticket insert fails, the quota increment rolls back as well.

This is an illustrative pattern for databases with appropriate transactional and locking semantics. Handle missing quota rows, isolation levels, deadlocks, retries, and service-plan changes. Do not assume a counter column stays accurate forever if other write paths bypass it; control every state-transition path and run reconciliation.

The following Java pseudocode illustrates the core sequence. The APIs represent a design contract, not a copy-paste runnable library:

```java
SupportReceipt createTicket(Principal principal, CreateSupportCommand input) {
    inputBounds.check(input);
    var scope = trustedScope.from(principal);
    var command = commands.allowlistedAndNormalized(input);
    authorization.requireCanCreate(scope, command.relatedObject());

    // Replayed requests are still subject to intake budgets.
    enforce(requestBudget.tryConsume(scope, "SUPPORT_REQUEST", 1));

    var claim = idempotency.claim(scope, "SUPPORT_CREATE",
                                  command.key(), command.fingerprint());
    if (claim.isCompleted()) {
        return receipts.requireAccessible(scope, claim.result());
    }
    if (claim.isProcessing()) {
        throw operationInProgress();
    }

    // Only the holder of the processing claim proceeds to new work.
    // Crashes and timeouts are recovered under the claim/lease contract.
    enforce(createBudget.tryConsume(scope, "SUPPORT_CREATE", 1));

    return transactions.required(() -> {
        idempotency.requireCurrentOwnership(claim);
        authorization.recheckRelevantState(scope, command.relatedObject());
        activeQuota.reserveOrReject(scope);

        var ticket = tickets.insertWithUniqueCommandId(
            claim.commandId(), scope, command,
            priorityPolicy.derive(scope, command));

        outbox.insertTicketCreated(ticket.id(), claim.commandId());
        var receipt = receipts.created(ticket);
        idempotency.completeInSameTransaction(claim, receipt);
        return receipt;
    });
}
```

`enforce` must distinguish between exceeding the threshold and being unable to determine budget state. Beyond this core snippet, failure handling is needed so claims do not remain stuck forever. Recovery logic must distinguish committed, uncommitted, and unknown-outcome transactions; never delete keys and blindly re-run.

Durable claims, leases, current ownership checks, and unique constraints on command IDs handle cases where two workers both believe they hold execution rights after a timeout. If the contract permits re-running the admission step after a crash, the rate budget may conservatively be charged an extra time; tickets and active quotas must still never be duplicated.

Never send emails inside a database transaction assuming a rollback will recall the message. The outbox records the intent to send in the same transaction as the ticket, and workers handle external side effects afterward. Because outbox publishing and event consumption can repeat, consumers require deduplication and delivery-state tracking.

### 9.3. Decrementing quota at most once

When transitioning from a quota-counted state to an excluded state, the quota decrement must accompany the state transition. Two concurrent close commands for the same ticket must not decrement twice. Use row locking, versioning, or conditional updates keyed on the prior state.

On reopen, perform the reverse: claim a slot, transition state, and record the event in the same transaction. Never refund the creation-rate budget simply because a ticket was closed; doing so would allow a create–close loop to grant unlimited creation capacity.

## 10. Protecting queues and asynchronous side effects

Offloading work to a queue makes responses faster, but it does not make the work disappear. If intake rate exceeds processing rate for a sustained period, the backlog will grow until hitting storage limits or service-level deadlines.

```mermaid
flowchart TD
    A[Intake channel] --> B[Request rate limit and authorization]
    B --> C[Idempotency and new-work budget]
    C --> D[Transaction: quota, ticket, outbox, command result]
    D --> E[Bounded queue and fair scheduling]
    E --> F[Worker with concurrency and retry limits]
    F --> G[Notification and provider budgets]
    G --> H[Authorized email or notification]
```

Controls should cover:

- Limits on queued and running jobs per tenant or service tier.
- Scheduling so one heavy sender cannot occupy all workers.
- Timeouts, retry caps, and backoff with jitter for appropriate errors.
- Distinguishing transient errors from data errors unrecoverable via retries.
- Dead-letter queues or manual review paths with explicit capacity, retention, and operational handling.
- Budgets for file scanning, conversion, automated triage, or external service calls.

Input rate limiting alone is insufficient if a single event fans out into many subtasks. Worker limits alone are insufficient if the system still admits unbounded new tickets into durable storage.

For automated emails, prevent loops between confirmation emails, auto-responders, and replayed notifications. The system should recognize messages it generated itself, track processed events, and cap notifications spawned from a single thread. Self-declared headers can assist policy classification but are not authorization proof.

Notification workers need stable identifiers, such as `(eventId, recipientId, notificationType)`, along with state and concurrency handling. If the external provider supports idempotency, use it per their contract. If not, a timeout after sending leaves an uncertain outcome: the message may have been delivered even though the worker did not record success. Never claim absolute "exactly-once" delivery solely due to an outbox.

Per-recipient budgets help contain amplification. When batching or deferring low-priority notifications, preserve the ticket and status visibility per contract; never drop valid requests just to reduce email volume.

OWASP recommends performing cheaper input checks first, bounding resources, and designing for graceful degradation when part of the system fails. The queuing controls above apply those principles to support workflows; see [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html).

## 11. Responses on threshold breach and system errors

When a rate budget is definitively exhausted, the API may return:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
Cache-Control: no-store
Content-Type: application/json

{
  "code": "SUPPORT_CREATE_RATE_LIMITED",
  "message": "You have sent too many requests in a short time. Please try again later.",
  "retryAfterSeconds": 120
}
```

The value `120` is illustrative. Wait time must be computed from the policy actually blocking the request. If multiple limits apply, reflect the earliest time satisfying all known conditions. Do not fabricate a wait time for an active-ticket quota, as the system cannot know when an existing ticket will be resolved.

The UI should preserve drafts and valid file references so users do not have to re-enter data. It may suggest appending to an existing ticket if they have access, though appending remains subject to its own policy.

Other scenarios require distinct responses:

| Scenario | Appropriate behavior |
|---|---|
| Defined rate budget exceeded | Return 429 per contract, do not create a new ticket |
| Active-ticket quota reached | Inform user of quota status and next steps; HTTP status per API contract |
| Limiter store unavailable | Return transient error such as 503 or engage designed bounded fallback |
| Same key with different payload | Report conflict; do not silently discard new payload |
| Durably accepted for async processing | May return 202 with tracking ID and state accurately reflecting acceptance |
| Unauthorized for ticket | Reject per resource protection policy without leaking private contents |

Never return "submitted successfully" and drop the request without state or trace. If risky requests are routed to a review queue, persist them durably with bounded capacity, lifecycle rules, and operations matching what the system reported.

When the limiter store fails, failing open for every request can overwhelm the entire support team. A policy might pause new creation on standard channels while maintaining status reads and a constrained intake path. If using a local fallback limiter, recognize that total budget scales with instance count and restarts.

Support flows for locked-out accounts must be designed specifically around that risk. Do not require login as the sole condition for reporting login issues. This path still requires evidence checks, budgets, anti-spoofing, and operational handling; tagging a request "urgent" must not automatically waive all limits.

If users are directed to an alternate channel when rate-limited, that channel must enforce the same policy or an intentionally designed alternative. Switching from a form to email must not accidentally create an unlimited work-creation path.

## 12. Distinguishing abuse from a real incident

During a widespread product outage, many customers may submit requests within a short span. That can be legitimate traffic requiring intake, even though its shape resembles a spam burst.

A design can coordinate:

- Announcing known incidents to reduce duplicate submissions.
- Linking reports to a shared incident once appropriately verified.
- Fair-share queue scheduling across tenants instead of letting one source monopolize capacity.
- Keeping private contents and verification details isolated per customer.
- Controlled, time-bounded threshold adjustments with policy versioning.
- Verified exceptions for genuine support needs exceeding standard thresholds.

Never automatically close all tickets sharing keywords, as they may reflect distinct impacts. Never expose ticket counts, account existence, or other people's content to explain limiter decisions.

If priority mechanisms exist by service tier or major incident, the deciding attributes must come from trusted systems. Clients must not pick a header to enter an unthrottled queue.

## 13. Observability and protecting support data

| Metric | Question to answer |
|---|---|
| Requests by channel and action type | Where is traffic coming from; are callers shifting channels to evade controls? |
| Accepted new tickets, replies, and reopens | How much actual work is the system creating? |
| Idempotent replays, key conflicts, duplicate events | Is volume driven by retries or new operations? |
| Policy rejections and limiter errors | Are budgets exhausted or is the system unable to evaluate budgets? |
| Oldest item age, processing rate, active tasks | Is the queue keeping up with intake? |
| Notifications per event and per destination | Is there notification amplification or a loop? |
| Active quota vs. actual ticket states | Have business counters drifted after errors or transitions? |
| Rate of legitimate users blocked, dropping off, or switching channels | Is the policy blocking access to support? |

Alert thresholds should tie to capacity and service quality, not just CPU. A queue with steadily rising oldest-item age is a critical signal even when network traffic is low.

Support content often includes account details, screenshots, or customer data. Do not log full bodies, files, cookies, bearer tokens, or contact addresses in limiter logs by default. When principal correlation is needed for investigation, use internal identifiers or pseudonymization with proper access control and retention.

Never use ticket IDs, emails, IPs, or per-user identifiers as unbounded metric labels. Metrics must have bounded cardinality; investigative logs need separate access controls and storage caps. Deduplication, idempotency, and similarity-detection stores also require TTLs and storage quotas.

## 14. Testing abuse behavior and invariants

Test only in authorized environments, using test targets for email or SMS delivery. Observe data, quotas, events, and external side effects together; receiving HTTP 429 does not prove a ticket was not created.

### 14.1. Concurrent rate-limit test

Suppose the test policy allows three new creations in any ten minutes under an exact sliding window, with sufficient active quota and other budgets. Use a controllable clock so requests fall within the same window.

```text
Setup:
  One authenticated account with zero creations in the window.
  Ten ticket-creation commands, each with a distinct key.
  Distribute requests across instances enforcing the same policy.

Execution:
  Send all ten commands concurrently at test time t0.

Expectations with no infrastructure failures:
  Three commands are admitted and commit three tickets.
  Seven commands are rejected by the rate budget.
  Exactly three TicketCreated intents exist in the outbox.
  Active quota increases by exactly three if the initial state is counted.
  Rejected commands create neither tickets nor notification intents.
```

Before the three existing entries leave the window, a new command must continue to be blocked. Separately test the exact ten-minute boundary according to the `(t - 10 minutes, t]` convention. For token buckets, base expectations on capacity and refill rate rather than copying sliding-window expectations.

### 14.2. Bypass test matrix

| Scenario | Behavior to verify |
|---|---|
| Rotate IP or session while keeping account | Does not reset account budget |
| Switch from web to mobile or securely linked email | Same action type remains under shared budget |
| Send unverified email naming a victim's address | Does not consume victim's quota or grant access to their tickets |
| Supply another `tenantId` or `customerId` in body | Cannot alter the command's trusted scope |
| Use someone else's ticket ID to reply | Rejected by authorization; creates no reply or notification |
| Send one batch containing multiple requests | Budget charged per work item; batch size is bounded |
| Send many replies across multiple tickets | Principal budget still caps total activity |
| Close and reopen repeatedly | Enforces state machine, active quota, and reopen budget |
| Self-assign high priority or specific agent | Cannot escalate privileges or bypass controls |
| Add many recipients or followers | Checks permissions and amplification limits |
| Upload many files or high-processing-cost files | Bounded before generating excessive background work |
| Same key, same payload sent concurrently | Single business outcome; no duplicate tickets or outbox entries |
| Same key, different payload | Reports conflict instead of discarding or overwriting payload |
| Same webhook or event redelivered | Does not recreate replies or recorded side effects |
| Worker redelivery or timeout after sending email | Handled per deduplication and provider contract; uncertain outcomes recorded |
| Limiter store error, reset, or failover | Does not default to unlimited admission |
| Scale out instances or deploy new version | Does not multiply a principal's budget |
| Many legitimate customers behind shared NAT | Evaluates false positives and verification/recovery paths |
| Many customers reporting the same real incident | Admitted per capacity and policy; does not merge and leak private data |

### 14.3. Quota and mid-step failure tests

1. Set active quota to one remaining slot and send two concurrent creation commands with different keys. At most one ticket takes the slot; counts and tickets must match.
2. Force the ticket insert to fail after reserving the slot inside the transaction. Quota must not remain incremented, and no outbox entry may exist for a nonexistent ticket.
3. Kill the process after commit but before sending the HTTP response. Retrying with the same key must locate the created ticket without spawning a new one.
4. Replay outbox and consumer events. No duplicate replies, state transitions, or unauthorized delivery intents may be created.
5. Send two concurrent close commands for the same ticket. Quota decrements at most once, never goes negative, and never frees extra slots.
6. Reopen a ticket when active quota is full. Must not enter a counted state while bypassing slot acquisition.
7. Simulate a limiter store timeout with an uncertain admission result. System handles conservatively per policy, without refunding and granting extra slots on retry.
8. Let a processing claim expire and allow the stale process to continue. Ownership checks and data constraints must prevent two business outcomes for the same command.
9. Take the email provider offline. Retries are bounded, backlog is observable, and one tenant does not starve all workers.

## 15. Designs that commonly miss business logic

| Design | Issue | Remediation |
|---|---|---|
| Only disabling the submit button for a few seconds | API can be called directly | Enforce controls server-side |
| Rate limiting only by IP at the gateway | Fails to track principals across IPs and blocks NAT users | Combine identity, tenant, and object keys |
| Limiting only the ticket-creation endpoint | Reply, reopen, or email spam still generates load | Inventory every work-creating action |
| Charging quota using client-supplied email | Outsiders can exhaust a victim's quota | Separate verified identity from notification destination |
| Counting slots only after notification finishes | Parallel requests already triggered side effects before blocking | Reserve slots upfront and persist state appropriately |
| Per-instance independent quotas | Scaling infrastructure multiplies work-creation allowance | Coordinate at policy scope |
| Unbounded queues | Shifts resource exhaustion to storage and operations | Bound intake, backlog, concurrency, and retries |
| Refunding quota on close without checking prior state | Duplicate closes can grant extra slots | Update atomically with state transition |
| Trusting CAPTCHA or urgent tags to skip all quotas | Weak signals become an unlimited work-creation path | Keep authorization, budgets, and appropriate verification |
| Returning success and dropping risky requests | Loses legitimate requests and breaks intake contract | Record and respond accurately with actual state |

## 16. Design exercise

A platform has a web form, a mobile app, and support email. Each organization has multiple members. Creating a ticket sends a customer confirmation, creates a triage task, and may scan attachments. Resolved tickets can be reopened within a policy-defined timeframe.

Design and explain:

1. Which actions share a budget, which have separate budgets, and why.
2. How keys are selected by member, organization, ticket, integration, and recipient without letting outsiders lock a victim's quota.
3. The rate-limiting algorithm and exact meaning of windows or bursts.
4. The state machine, roles authorized for each transition, and impact on active quotas.
5. Transaction boundaries for tickets, quotas, outbox, and idempotent results.
6. How worker retries, duplicate events, and uncertain email delivery outcomes are handled.
7. Policies when the limiter or notification provider fails, plus an intake path for users locked out of their accounts.
8. Metrics and tests proving work is not multiplied across channel switches, concurrency, or crash retries.

A design must make clear how much work an action generates, who owns each budget, and which side effects are recorded at most once. Customer support availability is protected when rate limiting works alongside object-level authorization, valid state transitions, consistent data, and fault recovery.
