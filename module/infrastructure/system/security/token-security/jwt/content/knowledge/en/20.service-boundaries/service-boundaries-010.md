# JWT in Background Jobs, Queues, and Long-Running Requests

## 1. Why do service boundaries change how JWTs are used?

In a synchronous request, a client sends an access token to an API, the resource server verifies the token, checks permissions, and returns a result. The request usually finishes quickly and the token is used within the exact context for which it was issued.

With background jobs, message queues, or long-running operations, the work's lifecycle can far exceed the access token's lifetime. An initial request might be accepted at 10:00, the message only picked up by a worker at 10:20, and execution might continue until 11:00. During that span:

- The initial access token may have expired.
- The user's permissions may have been revoked or changed.
- The worker may run under a service identity distinct from the initiating user.
- Messages may be retried, replayed, or moved to a dead-letter queue.
- The job may cross multiple services and trust boundaries.
- Results may be produced after the original login session has ended.

Therefore, a JWT received on an HTTP request cannot be treated as an indefinite pass for all downstream workers. Clearly define **who initiated the work, which service executes it, what permissions were granted, at what point permissions are evaluated, and how long the job is allowed to run**.

JWTs can still participate in asynchronous architectures, provided the right token type, right audience, right purpose, and right lifetime are used. Message queues also need their own authentication, authorization, integrity protection, replay prevention, and retry controls.

## 2. Distinguishing initiator identity and worker identity

A job typically involves at least two principals:

| Principal | Role | Example |
| --- | --- | --- |
| Initiating subject | User or client requesting job creation | User requesting a report export |
| Executing workload | Service/worker executing the job | Worker generating the report file |

These two identities must not be merged into one. The worker is the process executing the work; the user is the principal who initiated or is represented by the work.

Example:

~~~text
User Alice
    |
    | Access token for Reports API
    v
Reports API
    |
    | Verify token, check report creation permission
    | Create job J-2048
    v
Message Queue
    |
    | Worker consumes job
    v
Report Worker
    |
    | Workload identity: report-worker
    | Original actor: Alice
    v
Storage / Data API
~~~

When the worker calls the Data API, the Data API needs to know which workload sent the request and on whose behalf the work is being performed. If only a username is passed in a JSON field, that field can be spoofed. If the worker reuses Alice's access token across all services, the token may have the wrong audience or be persisted too long.

A sound model keeps separate:

- **Actor/subject:** the initiating user or client.
- **Workload identity:** the executing service.
- **Delegation context:** permissions the workload is allowed to use on behalf of the actor, if any.
- **Job identity:** unique identifier of the job.
- **Resource context:** tenant, resources, and specific operations the job is permitted to perform.

Not every job needs user delegation. Maintenance jobs or system tasks can rely purely on workload identity with limited service permissions. Jobs accessing private user data usually need to retain actor context and corresponding delegation rules.

## 3. Why should raw request access tokens not be placed into queues?

An easy-to-implement yet risky practice is putting the raw bearer access token string into a message for a worker to reuse later. This creates multiple issues.

### 3.1. The token may expire before the worker runs

Access tokens are usually short-lived. Messages can sit in queues due to high load, broker pauses, consumer failures, or batch schedules. By the time a worker consumes the message, the token may already be expired.

Never skip `exp` checks just because the token was accepted at the API when the job was created. Being valid at submission time does not automatically make a token valid at execution time.

### 3.2. The audience may be inappropriate

An access token issued for the ingesting API typically has that API as its audience. A worker calling a different service needs a token with an audience matching the target service.

Forwarding a token to an API outside its `aud` should be rejected. If the target API accepts the token merely because it shares the same issuer without checking audience, the system suffers from confused deputy or token substitution bugs.

### 3.3. Queues expand secret storage duration and exposure

Messages can be written to disk, replicated across brokers, recorded in logs, backups, tracing, dead-letter queues, or observability tools. If a message contains a bearer token, every component able to read messages can extract the credential to call APIs.

Tokens in queues can also persist longer than expected due to retention, retries, or manual handling. That widens the blast radius if brokers, logs, or operator accounts are compromised.

### 3.4. Retries can replay tokens and actions

Queues typically provide at-least-once delivery semantics. A message can be redelivered when a worker fails to ACK, times out, or loses connectivity. If the worker triggers side effects before ACKing, the same token can be reused multiple times.

### 3.5. User tokens are not worker credentials

Workers have their own operational lifecycles and permissions. Using a user token as a long-lived credential ties worker permissions to user login sessions, refresh policies, and account status in ways that are hard to control.

**Recommended principle: queues carry the job identifier and minimal delegation context; workers authenticate using workload identity and obtain required permissions via a designed mechanism.** Pass tokens only when clearly necessary, with matching audience/profile and defined token-lifecycle protection.

## 4. Choosing an authorization model for jobs

There is no single model. Decide whether permissions are evaluated at submit time, at execute time, or at checkpoints during execution.

### 4.1. Authorization snapshot model at submit time

The ingesting API verifies the token and checks that the user is permitted to request the job. The system then persists a tightly scoped decision:

- Which actor requested the job.
- Which specific action was approved.
- Which resources/tenant are in scope.
- Parameters affecting permissions.
- Policy version or required audit details.
- Until when the job is permitted to start/run.

The worker executes the recorded decision within the approved job and constraints.

This model fits when the request represents an approved command at submission time, such as generating a report from an identified dataset.

**Trade-off:** if user permissions are revoked after the job is created, the job may still proceed under the snapshot decision. This must be intentional, bounded, and auditable.

Snapshots should not be verbatim copies of all roles/permissions from the access token. Store only the minimal decision for the exact operation, resource, and scope. Storing broad permission claims for workers to interpret later turns the snapshot into a hard-to-revoke long-lived credential.

Snapshots should also never bypass emergency stops. Systems must define override conditions such as incident account locks, suspended tenants, frozen resources, or administrator job cancellation. When an override applies, jobs must halt at a safe checkpoint even if the initial decision has not expired.

### 4.2. Re-authorize model at execution time

The worker or an authorization service checks current permissions when processing begins. If the user has been locked, access revoked, or resource ownership changed, the job can be rejected.

This model suits:

- Jobs that may sit queued for a long time before executing.
- Tasks accessing sensitive data.
- High-impact or hard-to-reverse operations.
- Policies requiring permissions to remain active at execution time.

**Trade-off:** jobs can fail even though the user held valid permissions at submission. The system needs clear statuses like `authorization_denied`, appropriate notifications, and retry policies that do not loop endlessly.

### 4.3. Hybrid model: snapshot plus re-checking

Many systems combine a snapshot decision to preserve original intent with re-checks of sensitive conditions before triggering side effects:

1. Submit: verify actor and create job within approved permission scope.
2. Execute: verify workload, job integrity, and that job conditions remain valid.
3. Before critical side effects: re-check current account status, tenant, ownership, or active policy.
4. Commit: atomically record outcome and idempotency state.

For instance, a report-export job might proceed with building a temporary file after submission, yet re-check current access permissions before publishing the file or issuing a download link.

### 4.4. Comparing the models

| Model | Decision timing | Pros | Risks/costs |
| --- | --- | --- | --- |
| Snapshot | At submit | Job stays stable even if user logs out | Revoked permissions may not stop already-approved jobs |
| Re-authorize | At execute | Respects current permission state | Jobs may fail after waiting |
| Hybrid | Submit and checkpoints | Balances initial intent with current policy | More states and rules to manage |

Do not pick snapshot merely because calling an authorization service from workers feels inconvenient. Conversely, do not mechanically re-authorize if business semantics require completing already-approved commands. Rules must follow business intent and risk level.

## 5. Ways to provide permissions to workers

### 5.1. Workload identity with limited service permissions

The worker authenticates to target services using its own workload identity, such as client credentials or platform workload identity. Worker permissions cover only the operations required to execute that job type.

Examples:

- `report-worker` may only read job-authorized data and write report files to a dedicated storage area.
- `invoice-worker` may only generate invoices from orders in an eligible state.
- `cleanup-worker` may only delete data per retention policy.

Never grant a blanket admin token to all workers just to avoid designing per-job authorization.

If the worker uses client credentials, the access token is issued for the specific workload and target resource/audience. This token represents the client/workload and does not implicitly carry the initiating user's permissions.

### 5.2. Delegated tokens or token exchange

If a worker needs to call services on behalf of a user, the system can use a delegation mechanism supported by the authorization server. OAuth Token Exchange per RFC 8693 is one example.

Conceptual pattern:

1. Ingesting API verifies the user's access token.
2. API creates the job with actor and approved scope.
3. Worker authenticates via workload identity.
4. Worker or a trusted broker requests a new token from the authorization server for the target audience/resource, with permitted delegation context.
5. The new token has a short lifetime and narrow scope suited to the target service.

Token exchange does not automatically legitimize every delegation. The authorization server must check subject token, actor/client, audience, requested scope, and policy. Resource servers must properly interpret claims/profiles representing subject and actor.

Token exchange typically requires verifying the subject token per authorization server policy, including status and expiration. If a job only starts after the original access token has expired, the worker cannot use that token as valid proof; a subject field in a message cannot replace a subject token either. For jobs needing to run past that point, the system can create a server-side job authorization grant/reference right at submit time. That grant must bind actor, workload/client, job ID, resource, scope, deadline, and policy; the worker authenticates with workload identity and requests a delegated token under that grant. This is a system-designed mechanism, not automatic behavior guaranteed by RFC 8693. Grants must be revocable and auditable.

Never place a user's refresh token into a queue for workers to refresh access tokens themselves. When extended permissions are needed, use a dedicated, revocable, and auditable delegation/job-authorization mechanism.

### 5.3. Job-scoped capabilities

Another option is issuing a credential or capability scoped strictly to a single job:

- Bound to the job ID.
- Permits only a specific set of operations.
- Applies only to the identified resource/tenant.
- Targets the worker or executing API as audience.
- Has a maximum lifetime or expiration timestamp.
- Can be revoked when the job is cancelled or policy changes.

This capability can be a custom-profile JWT or a reference checked against server-side state. If using a JWT, a signature does not make it one-time-use; the server still needs state to revoke, bound usage counts, or track job progress.

### 5.4. Comparing options

| Pattern | When to use | Control points |
| --- | --- | --- |
| Workload identity | Job performs work belonging to service responsibility | Minimal service permissions and resource boundaries |
| Delegated token/token exchange | Job genuinely requires permissions on behalf of an actor | Subject, actor, audience, scope, expiry, and delegation policy |
| Job-scoped capability | Need narrow permissions bound to a specific job | Job binding, TTL, revocation, replay, and auditing |
| Authorization snapshot | Permissions decided at submission time | Minimal decision payload, policy version, expiry, and behavior on permission changes |

Patterns can be combined. For example, a worker always authenticates with workload identity, and then uses a job-scoped delegated token to call a specific API.

## 6. Message design: pass context, not overly broad authority

Messages should carry enough data for the worker to locate the job and establish context, without needing to embed the user's full access token or refresh token.

Example message envelope:

~~~json
{
  "message_id": "msg-7f31",
  "job_id": "job-2048",
  "job_type": "report.generate",
  "initiated_by": {
    "issuer": "https://identity.example.org",
    "subject": "user-42",
    "client_id": "web-client-123"
  },
  "tenant_id": "tenant-17",
  "resource": {
    "type": "account-set",
    "id": "accounts-2026-q4"
  },
  "authorization": {
    "mode": "recheck_at_execution",
    "policy_version": "reports-policy-12"
  },
  "payload_ref": "job-payload-2048",
  "created_at": 1893456000,
  "not_after": 1893463200,
  "correlation_id": "req-98ab"
}
~~~

This is an application-defined message contract example, not a standard JWT schema. The message contains no bearer access token. The worker uses `job_id` to retrieve payload or state from a protected datastore.

### 6.1. Fields to define

- `message_id`: identifier for this message emission, used for deduplication/auditing.
- `job_id`: logical job identifier, stable across retries.
- `job_type`: task type the worker is permitted to process.
- `initiated_by`: initial actor, with an explicit issuer namespace.
- `tenant_id`/`resource`: data or resource scope.
- `authorization.mode`: snapshot, recheck, or hybrid per contract.
- `policy_version`: policy version applied, if needed for audits.
- `payload_ref`: reference to job data; avoid embedding unnecessary secrets.
- `created_at` and `not_after`: creation timestamp and processing deadline of the job.
- `correlation_id`: links logs/tracing across services.

Never trust these fields just because they appear in JSON. Producers must be authenticated, queue ACLs must restrict publish/consume rights, and messages must be integrity-protected per the threat model. Consumers must validate schema, origin, job type, job state, and required constraints.

### 6.2. Message signatures and access-token signatures are two different things

Message envelopes can be signed or wrapped with JWS to protect message integrity across boundaries. However, a message signature does not replace an access token:

- Message signatures confirm the message was created by a trusted producer/key and not tampered with per profile.
- Access tokens represent permission to access a resource per issuer/audience/scope.
- Workload authentication identifies the service publishing or consuming messages.
- Authorization decides whether the worker is allowed to execute the operation stated in the message.

If using JWT as a message envelope, maintain a dedicated profile, audience matching the consumer, lifetime, and replay-prevention rules. Never use an API access token as a generic signature across all messages.

JWS does not encrypt payloads. If messages contain sensitive data, protect confidentiality via appropriate encryption, broker/transport encryption, and payload-store access controls. Never treat message signing as hiding data.

## 7. Audience and token profiles across services

Each service receiving tokens must confirm the token was issued for it. Example:

| Component | Appropriate token/credential |
| --- | --- |
| Public API receiving requests | Access token with the API's audience |
| Queue broker | Workload credential accepted by the broker |
| Report worker | Workload token or delegated token with worker/data API audience |
| Storage API | Token with storage service audience and write permission to the right area |
| Notification service | Token with notification service audience and appropriate send scope |

Never forward an access token with API A's audience to API B just because both APIs belong to the same system or trust the same issuer. Each resource server must verify its own audience and profile.

If a worker calls multiple services, it may need multiple tokens with distinct audiences. Token exchange or per-workload/per-resource token issuance restricts privileges at each hop. Avoid overly broad audiences if services have independent security boundaries.

## 8. Tokens expiring while jobs are queued or running

Token lifetime and job lifetime are two distinct concepts:

- **Token expiry:** when a credential stops being accepted.
- **Job deadline:** when the work is no longer allowed to start or finish per business rules.
- **Lease/visibility timeout:** how long a worker temporarily holds message-processing rights before the queue can redeliver.
- **Authorization validity:** how long a permission decision or delegation remains permitted to apply.

Never extend an old token's `exp` or ignore expiration simply because a job has not finished.

### 8.1. Job starts after the initial access token expires

If authorization was snapshotted at submit time, the worker does not need the original access token for re-verification. It verifies its workload identity, job state, and the protected snapshot decision, and then executes within the approved job scope.

If policy requires re-authorizing at execution, the worker must obtain a fresh decision/token from the authorization service based on its workload identity and permitted delegation. Expired old tokens must never count as proof of current permissions.

### 8.2. Jobs running longer than access tokens

A job can run for hours or days. Do not hold user access tokens in memory or storage and keep using them after expiration. Instead:

- Use workload identity for operations belonging to worker responsibilities.
- Request fresh delegated tokens per policy when calling services on behalf of an actor.
- Break jobs into checkpointed steps and check permissions before critical side effects.
- Bound job duration with an independent deadline.
- Support job/session cancellation or revocation when business rules require.

Issuing new tokens must rely on a trusted authority and current policy. Never mint new tokens simply by copying claims from an expired old token.

### 8.3. Do approved jobs continue after logout?

Logout usually terminates a login session or disables session continuation; it does not automatically dictate that every already-submitted job must stop. Systems must define semantics:

- Snapshot jobs may continue because the command was approved prior to logout.
- Session-delegated jobs may be cancelled when the session is revoked.
- Sensitive jobs may need to check session/account state at checkpoints.

There is no universal answer. Publish the behavior, keep audits, and provide appropriate cancellation/revocation mechanisms.

## 9. Long-running operations need their own state and checkpoints

For long-running work, job state is typically managed outside JWTs:

~~~text
QUEUED
  |
  v
CLAIMED
  |
  v
RUNNING
  | \
  |  \--> RETRY_WAIT
  |          |
  |          +--> RUNNING
  |
  +--> SUCCEEDED
  |
  +--> FAILED
  |
  +--> CANCEL_REQUESTED
             |
             +--> CANCELLED
             +--> COMPLETED_WITH_WARNING
~~~

A JWT can authenticate a request or capability, but should not be the sole source storing job state. Job state should express:

- Whether the job still exists and is permitted to run.
- Which worker holds the lease.
- Which checkpoint the job has reached.
- Whether the job has been cancelled, revoked, or passed its deadline.
- Which steps have produced side effects.
- Whether results have been committed or require retry/compensation.

Workers should verify state at key checkpoints, especially before creating irreversible side effects. Calling an authorization service on every line of code is unnecessary unless policy demands it, yet checkpoints aligned with risk must exist.

## 10. Queue delivery, retries, and duplicate processing prevention

Queues typically prioritize durability and redelivery over exactly-once guarantees. A worker may process a message and crash before ACKing; the broker will redeliver it. Therefore:

- `message_id` identifies the message emission.
- `job_id` identifies the logical job.
- Per-step idempotency keys prevent duplicate side effects.
- Job state/checkpoints allow workers to resume at the right spot.

Never use an access token's `jti` as the idempotency key across all steps. One token can be valid for multiple jobs and multiple requests. Business identifiers must be tied to specific operations.

### 10.1. Safe retries

A worker should:

1. Authenticate workload and message origin.
2. Check message schema, job state, and deadline.
3. Check whether the message/job has already been processed.
4. Obtain appropriately scoped credentials and verify authorization.
5. Execute a step using a stable idempotency key.
6. Persist outcome/checkpoint.
7. ACK the message after required state has been committed.

If a worker times out after the target service executed a side effect but before the worker received the response, the worker must look up the outcome by idempotency key or operation ID before retrying. Resending a payment creation command without knowing the first attempt's outcome can create duplicate transactions.

### 10.2. Dead-letter queues

Repeatedly failing messages may be moved to a dead-letter queue (DLQ). DLQs need the same or higher level of protection as main queues because messages can contain business data and identifying metadata.

- Never allow raw access tokens, refresh tokens, or secrets inside a DLQ.
- Restrict who can read, replay, or purge messages.
- Store failure reasons and retry counts without logging credentials.
- On manual replay, verify the job remains valid, authorization still applies, and prior side effects have been reconciled.
- Never treat moving a message from a DLQ back to a queue as a newly authorized transaction.

## 11. Job cancellation, permission revocation, and policy changes

A job can keep running after the actor is locked, permissions are revoked, or resources change state. For sensitive jobs, define stop conditions:

- Actor/session revoked.
- Tenant disabled.
- Resource deleted, transferred to another owner, or changed state.
- Delegated token/capability expired or revoked.
- Job exceeded deadline or cancelled by user.
- New policy version no longer permits the action.

A cancellation request is usually an asynchronous state. The API can return `cancel_requested`; the worker stops at a safe checkpoint and updates to `cancelled`. Never promise that side effects already sent to external systems can be reversed immediately.

If a job has already produced irreversible side effects, compensation or reconciliation processes are required. For example, if a payment submission was already accepted by an external system, cancelling the internal job does not mean the payment was cancelled.

## 12. Protecting data and credentials in messages

### 12.1. Minimize sensitive data

Messages should carry references to protected payloads rather than embedding full personal data or secrets. Workers read payloads only after authenticating workload identity and checking permissions on the job.

If storing tokens or delegated credentials is necessary:

- Prefer storing server-side in a vault/credential store and putting only a reference into the message.
- Encrypt at rest and restrict read access by workload/job.
- Set appropriate TTLs and deletion policies.
- Never store refresh tokens in message queues.
- Never log tokens into application logs, traces, error reports, or DLQs.
- Audit every credential read and use.

References to credentials are also sensitive data if they allow secret retrieval. They must be namespaced, authorized, and revocable.

### 12.2. Protecting messages and brokers

- Authenticate producers and consumers using workload identity.
- Use topic/queue ACLs; never grant broker-wide publish/consume rights by default.
- Encrypt connections and stored data per threat model.
- Protect message integrity if brokers or intermediaries do not sit entirely within the trust boundary.
- Validate schemas and limit message size.
- Prevent replay/deduplicate by message ID and job ID.
- Restrict access to queues, DLQs, backups, and admin tools.

Message signatures can verify the producer, yet do not encrypt data, do not ensure messages have not been replayed, and do not replace worker-side authorization.

## 13. Auditing: preserving actor and workload chains

When a job traverses multiple services, logs recording only the subject or only the worker name miss critical information. Audits should link:

| Field | Meaning |
| --- | --- |
| `job_id` | Logical job |
| `message_id` | Message emission |
| `initiating_issuer` + `initiating_subject` | Initiating user/client |
| `client_id` | Requesting application |
| `workload_id` | Executing worker/service |
| `actor/delegation` | Represented identity, if any |
| `tenant_id` + `resource_id` | Data scope |
| `authorization_mode` | Snapshot, recheck, or hybrid |
| `policy_version` | Policy used for the decision |
| `correlation_id` | Links requests, messages, and downstream calls |
| `operation_id`/`idempotency_key` | Tracks side effects |
| `result` and timestamps | Outcome, submit/execute/finish timestamps |

Never log raw JWTs or secrets for debugging convenience. Normalized issuer, subject, `kid`, `jti`, or safe fingerprints may be logged per data policy. Logs must be tamper-evident and access-controlled.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting user access tokens into queues | Credentials stored in many places and may expire | Pass job context; use appropriate workload/delegated tokens |
| Worker using the entry API's token to call other APIs | Audience mismatch or token confusion | Issue tokens per target resource/audience |
| Treating subject name in JSON as verified identity | Actors can be spoofed | Bind messages to trusted producers and job records |
| Using admin service accounts for all jobs | Workers exceed required permissions | Workload identity and minimal scope |
| Snapshotting all user roles | Broad privileges persist long and are hard to revoke | Store minimal per-job/per-resource decisions |
| Assuming logout auto-cancels all jobs | Jobs continue unexpectedly | Define session/job semantics and cancellation |
| Re-authorizing with expired tokens | Ignores token lifecycle | Use authorization service or fresh tokens per policy |
| Signing messages while skipping queue ACLs | Any producer can still send fake messages | Authenticate producers, enforce ACLs, and verify signatures/profiles |
| Thinking message signatures protect secrecy | Payloads remain readable | Encrypt and restrict access |
| Retrying messages without idempotency | Duplicate side effects | Idempotency per job/operation/step |
| Replaying DLQs without checking permissions | Old jobs run under new policies or altered data | Revalidate state, deadline, and authorization |
| Failing to store initial actor | Audits miss who requested the action | Store actor and workload separately |

## 15. Reference workflow for an asynchronous job

A general flow can be organized as follows:

~~~text
1. Client sends request + access token
   |
   v
2. API verifies token and authorization
   |
   v
3. Create job record:
   actor, target workload, resource, policy mode,
   deadline, payload reference, job ID
   |
   v
4. Publish message per defined schema
   |
   v
5. Worker authenticates workload and message producer
   |
   v
6. Check job state, deadline, deduplication
   |
   v
7. Obtain workload/delegated credential with right audience
   |
   v
8. Re-authorize or apply snapshot per policy
   |
   v
9. Execute step with idempotency key
   |
   v
10. Persist checkpoint and result
   |
   +--> Controlled retry if needed
   +--> Halt if cancelled/revoked/deadline exceeded
   |
   v
11. Complete, audit, and notify result
~~~

This is a reference model, not a mandatory protocol. Some systems use event buses, workflow engines, or schedulers instead of queues; principles regarding identity, authorization, token lifetime, integrity, and idempotency still apply.

## 16. Testing service boundaries and job lifecycles

| Scenario | Expected result |
| --- | --- |
| Access token expires before worker receives job | Worker does not use old token as valid credential |
| Inbound token has submit API audience; worker calls data API | Wrong-audience token rejected; worker obtains proper credential |
| Message has altered actor or tenant | Integrity/schema/job binding detects and rejects |
| Unauthorized producer publishes to topic | Broker rejects |
| Worker lacks valid workload identity | Does not consume or execute job |
| User revoked after submit in snapshot mode | Behavior matches published snapshot semantics |
| User revoked before execute in recheck mode | Authorization denied |
| Job exceeds deadline while queued | Worker marks expired and starts no side effects |
| Same message delivered twice | Deduplication/job state prevents duplicate execution |
| Worker crashes after side effect before ACK | Retry checks idempotency/operation result before re-executing |
| Job cancelled between checkpoints | Worker halts at safe checkpoint |
| Delegated token has wrong audience or overly broad scope | Rejected or issued strictly per policy |
| Token/capability expires mid-job | Worker renews via valid authority or halts safely |
| Message moved to DLQ and replayed | Re-checks deadline, authorization, and prior side effects |
| Credential appears in logs/DLQ | Tests detect and remove/redact |
| Actor metadata lacks issuer namespace | Never infer identity from bare subject |

## 17. Self-check scenario

Alice has permission to create financial reports at 09:00. The API verifies her access token and enqueues the job. Due to queue backlog, the worker picks up the job at 09:30; the access token expired at 09:10. During the wait, Alice's tenant permissions were also revoked. The worker needs to call the Data API to fetch data and the Storage API to write the report.

**Question 1:** Should the worker resend the original access token even though it expired?

**Answer:** No. The token has expired and its audience may not match downstream APIs. The worker must use workload identity and the delegated/job authorization mechanism designed for the work.

**Question 2:** Can the worker continue the job after Alice's permissions were revoked?

**Answer:** It depends on the chosen semantics. Snapshot mode may allow completing a command approved at 09:00 within snapshot bounds and deadline. Recheck mode must reject when current permissions no longer exist. Hybrid mode may allow building intermediate data while re-checking before publishing the report.

**Question 3:** What if the worker receives the same message twice?

**Answer:** Job ID and operation/idempotency keys must allow the worker to recognize that the work or side effect has already been processed. Relying solely on JWT or message signatures does not stop queues from redelivering messages.

**Question 4:** Can the worker mint a new access token from Alice's subject in the message?

**Answer:** No. Subject in a message is not authorization proof. New tokens must be issued by the authorization server under delegation policy, a trusted subject token or job authorization, and the worker's workload identity.

## 18. Takeaways

Background jobs and queues extend work lifecycles across multiple services, whereas access tokens have specific lifetimes and audiences. Never treat an inbound request's token as a durable worker credential. Separate the initial actor from the executing workload, decide whether permissions are snapshotted or re-authorized, and issue credentials with the right audience at each hop.

Messages should carry job identity and minimal context, protected by workload authentication, broker ACLs, integrity/confidentiality, and replay controls. Workers must check job state, deadline, authorization, and idempotency before side effects. For long-running jobs, use checkpoints, cancellation, and controlled renewal/delegation mechanisms.

**JWT authenticates a credential in a context; it does not manage job lifecycles, replace workload identity, or guarantee once-only message processing.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying issuer, audience, algorithms, and distinguishing token profiles.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, clients, and authorization grants.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject tokens, actor tokens, and delegation/token exchange.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens and sender-constrained tokens.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics and idempotency.
