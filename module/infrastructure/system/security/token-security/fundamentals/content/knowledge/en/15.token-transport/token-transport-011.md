# Tokens in message brokers

A user clicks **"Refund"** in the application. The API receives a **Bearer access token**, authenticates the caller, and enqueues a job to Kafka or RabbitMQ. So a worker can process the task minutes later, a developer copies the raw **Authorization: Bearer ...** header straight into the message. That looks convenient: the consumer simply grabs the token and calls the Payments API. Yet it pushes a **live credential** into a system built to store, replicate, retry, and replay messages. By the time the worker executes, the token may be expired, revoked, scoped to the wrong audience, or exposed via dead-letter queues and observability tools.

**Default rule: never place raw access tokens, refresh tokens, or ID tokens inside message broker payloads or headers to "forward the login."** Instead, messages should carry **minimal business context**; the consumer verifies message provenance, uses its own service identity, or obtains a **fresh access token with the right audience and scope** through an explicit authorization mechanism. The consumer must still enforce resource policies at execution time.

This lesson belongs to the **Token transport** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on trust boundaries for JWTs, opaque tokens, access tokens, refresh tokens, and OAuth 2.0/OIDC across asynchronous systems—covering **issuer, audience, scope** validation, storage, revocation, and preventing token theft or replay.

After this lesson, you will be able to:

- Distinguish **broker authentication** from **carrying authorization context inside a message**.
- Explain why queues, retries, retention, dead-letter queues, and replay make bearer tokens unsafe in messages.
- Select an appropriate **service identity**, **delegation/token exchange**, or **business authorization record** pattern.
- Design credential-free messages that still trace subject, tenant, action, and origin.
- Enforce permissions at both producer and consumer, and secure brokers, logging, and downstream API calls.
- Build negative tests for leaked tokens, wrong audiences, expiration, replay, and revoked permissions.

## 1. How do message brokers change the trust boundary?

In synchronous HTTP, the client sends an access token to the designated **Resource Server**. The API checks the token and normally completes the request while the token is still valid. In asynchronous processing, the API may merely **schedule work**, while the consumer runs seconds later, hours later, or after system recovery.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant API as Orders API
    participant B as Message Broker
    participant W as Worker
    participant P as Payments API
    U->>C: Request refund
    C->>API: Bearer access token for Orders API
    API->>API: Verify token, scope, tenant, and command
    API->>B: Publish minimal business command
    Note over B: Persists, retries, distributes, may replay
    B-->>W: Deliver message
    W->>W: Verify message provenance and policy
    W->>P: Dedicated access token for Payments API
    P->>P: Verify token and payment policy
    P-->>W: Authorized result
~~~

In the diagram, **the Orders API does not forward the client's access token through the broker**. The worker receives a business command carrying a verifiable event/job identifier and uses an authorized mechanism to call the Payments API.

Broker characteristics to keep in mind:

| Characteristic | Consequence When Messages Contain Bearer Tokens |
|---|---|
| **Durable persistence** | Tokens sit on disk, backups, and replicas long after the HTTP request finishes |
| **Retries and redelivery** | The same token passes through consumers repeatedly, even after revocation |
| **Consumer groups and fan-out** | Multiple apps/instances receive credentials they have no business holding |
| **Dead-letter queues (DLQs)** | Failing payloads—including tokens—persist in queues with broad operational access |
| **Replay/backfill** | Old messages are re-read to rebuild state even after tokens expire |
| **Observability** | Headers/payloads get logged into logs, traces, metrics, and support tools |
| **Unbounded delay** | Short-lived tokens can expire before the worker ever runs |

**A broker transporting a message does not make it the Resource Server for which the original access token was issued.** A token with **`aud=orders-api`** does not become valid for a worker or the Payments API just because the message originated from the Orders API.

## 2. Never confuse broker authentication with tokens inside messages

There are **two separate security problems**:

1. **Authenticating the connection to the broker:** producers and consumers prove their identity to Kafka, RabbitMQ, or equivalent systems via **TLS/mTLS**, SASL, or broker-supported mechanisms.
2. **Authorizing the business operation inside the message:** the consumer must verify the message came from an authorized source, matches tenant/resource/action rules, and that the worker itself is authorized to call downstream APIs.

Some brokers support **OAuth 2.0 Bearer tokens for connection authentication**, such as `SASL/OAUTHBEARER` in the Kafka ecosystem when configured. That is a **credential for the broker/authentication service itself**, transmitted during the protocol handshake—never a reason to embed end-user access tokens inside event payloads.

| Question | Appropriate Control |
|---|---|
| Which producer may connect to the broker? | Broker authentication, TLS/mTLS/SASL, workload identity |
| Which topic/queue may a producer write to? | Broker ACLs/permissions per principal and resource |
| Which topic/queue may a consumer read from? | Broker ACLs, consumer group/vhost/queue permissions |
| Did the message originate from a trusted business source? | Broker identity and publish permissions; where needed, message signatures/MACs or verifiable audit records |
| What may the consumer do with the data? | Policy over subject, action, tenant, resource, and current state |
| Which downstream API may the worker call? | Dedicated access token with proper issuer, audience, scope, and client identity |

**An authenticated broker connection does not automatically prove every field inside the message is trustworthy.** If an authorized producer is compromised or emits malformed records, the consumer must still validate schema, provenance, tenant, and policy. If messages cross multiple relays or intermediate stores, consider **end-to-end provenance proofs** rather than trusting only the final broker connection identity.

## 3. Why not forward Bearer access tokens through queues?

### 3.1. Tokens can expire before consumption

Suppose an access token is valid from 09:00 to 09:15. A command is published at 09:08, yet a backlog delays the worker until 09:40. The old token is expired. **Never skip `exp`, `nbf`, or signature validation just so queued jobs succeed.** Extending access token TTLs to days also widens the exposure window if stolen.

### 3.2. Audience usually does not match the downstream API

The user's access token may carry **`aud=orders-api`**. Later, the worker must call **`payments-api`**. The Payments API must reject the Orders API's token, even when **issuer and signature are valid**. An OAuth access token always targets specific recipients; never treat one API's token as a skeleton key for all services.

### 3.3. Scope alone does not authorize delayed execution

A token with **`scope=orders:read`** does not authorize **`payments:refund`**. Even if a token held the right scope when published, user permissions across **tenant, ownership, roles, approvals, and resource state** can change before consumption. A signed JWT reflects claims at issuance time; a valid signature does not prove policy still holds right now.

### 3.4. Replay is normal broker behavior

Brokers often provide **at-least-once** delivery and redeliver messages on retries, consumer crashes, or rebalancing. In Kafka, operators can intentionally reset offsets and replay partitions. If messages carry bearer tokens, every replay **re-exposes the credential**. Avoid using **`jti`** or a token ID as a business idempotency key; `jti` is token metadata, not a unique identifier for a refund command.

### 3.5. Tokens linger across multiple storage layers

When a message carries credentials, copies can persist in:

- Broker logs/segments, replicas, and snapshots.
- DLQs, retry queues, parking-lot queues, mirrors, and bridges.
- Consumer memory dumps, debug logs, traces, and exceptions.
- Analytics pipelines, replay tools, exports, backups, and cloned staging data.

**TLS protects transit; it does not erase token copies written to brokers or logs.** Encryption at rest mitigates raw disk theft, yet authorized consumers that decrypt messages still expose credentials.

## 4. Access tokens, refresh tokens, and ID tokens: none belong in event payloads by default

| Credential | Intended Recipient | Risk When Placed in Messages | Better Alternative |
|---|---|---|---|
| **OAuth access token (JWT)** | Matching-audience Resource Server | Replayed, expired, wrong audience; readable JWS payload | Worker obtains fresh access token when needed |
| **OAuth access token (opaque)** | Resource Server / trusted validator | Still a live bearer credential despite unreadable claims; complex cache/revocation | Keep string out of broker; pass business IDs only |
| **Refresh token** | Authorization Server / token endpoint | Can mint new access tokens; long-term persistence and DLQ leaks are severe | Authorized component holds refresh token and refreshes directly with AS |
| **OIDC ID token** | Client / Relying Party | Not for API calls; leaks identity claims | Pass principal reference or purpose-built proof only |
| **Authorization code / PKCE verifier** | OAuth code-exchange component | Leaks transient credentials or violates flow rules | Never embed in business messages |
| **Session cookie / API key** | Designated auth boundary | Session or service hijacking risk | Use workload/service identities and proper secret managers |

**JWT vs. opaque** describes format and verification, whereas **access, refresh, and ID tokens** describe purpose. Format never alters trust boundaries: **a refresh token must not enter a message just because it is an opaque string**, and **an ID token must never become an access token** regardless of a valid signature.

If asynchronous workflows genuinely require passing authorization evidence, choose **a task-specific authorization mechanism** with explicit lifetime, audience, scope, issuer, revocation, and auditing—never copy request tokens into events by habit.

## 5. Preferred pattern: Consumer uses service identity

For background work the system is authorized to execute as a **service operation** once the API accepts a valid request, the consumer can use its own **workload identity**:

1. The HTTP API validates the access token, checking **`iss`, `aud`, `exp`, `scope`**, and resource permissions.
2. The API persists a **business command** or policy-approved job record.
3. The API publishes a message containing **command ID, tenant ID, resource ID, and minimal metadata**, with zero bearer tokens.
4. The worker authenticates to the broker, receives the message, and verifies provenance, command validity, and business state.
5. The worker uses **Client Credentials** or an AS-approved workload identity to obtain a **dedicated access token for the downstream API**.
6. The downstream API validates issuer, audience, scope, and permissions of the **service principal**, without pretending it is an end user.

~~~mermaid
sequenceDiagram
    participant API as Orders API
    participant B as Broker
    participant W as Refund Worker
    participant AS as Authorization Server
    participant P as Payments API
    API->>API: Verify user and create authorized job
    API->>B: refund.requested: jobId, orderId, tenantId
    B-->>W: Deliver command
    W->>W: Check source, job state, and tenant
    W->>AS: Client credentials / workload proof
    AS-->>W: Access token aud=payments-api
    W->>P: Refund request + Bearer service access token
    P->>P: Check token, scope, refund policy, and idempotency
    P-->>W: Business result
~~~

**Important:** A service token proves **the worker/service's authority**, not that the user consented or held permission. When user approval is mandatory, the consumer must fetch a protected **authorization/approval record** that remains valid and bound to the exact order, amount, and tenant. Never treat a service account as a "superuser" that bypasses business controls.

### When should service identity be used?

- Background jobs the system executes under service roles, such as generating reports, syncing caches, or processing validated events.
- Work already **persisted as durable business state** after checking the user at request time.
- Downstream APIs enforce dedicated policies for service principals alongside object/tenant checks.

If an action **must execute strictly on behalf of a specific user**, adopt a tighter delegation model; never impersonate a user merely by writing **`sub=user-42`** into a message.

## 6. When "on behalf of user" is required: delegation and token exchange

Certain tasks must execute **under user authority**, not solely system authority—for example, a worker querying an external tenant API where a standalone service principal is barred.

**OAuth 2.0 Token Exchange (RFC 8693)** lets an authorized component swap valid credentials for a **new token with the target audience, scope, and subject/actor context** when supported by the AS. This is an option, **not an automatic privilege** of any worker.

In asynchronous processing specifically:

- Input tokens can expire before the worker runs. Never assume an old access token can still be exchanged hours later.
- The AS must verify an **active delegation grant**, worker authority, subject, resource, scope, and audience.
- For long-running tasks, design **durable, revocable delegation/approval grants** with tight scopes rather than stuffing user refresh tokens into messages.
- Workers should obtain **fresh access tokens right before calling downstream APIs** from a trusted AS, instead of carrying long-lived tokens inside queued messages.
- Downstream APIs must interpret **actor vs. subject** per the agreed profile; a service token does not silently turn into a user token.

Design guide:

| Requirement | Better Pattern |
|---|---|
| Worker runs under machine authority for internal tasks | **Client Credentials / workload identity** with minimal scope/audience |
| Worker needs live user authority at execution time | AS-approved **delegation / token exchange**, or equivalent authorization grant |
| Specifically approved work must run hours later | Verifiable **durable authorization/approval record** bound to action/resource/tenant/TTL |
| Sensitive action requires fresh confirmation | **Pause the job** and require user reauthorization/step-up rather than stretching old rights |

Never tuck a user's access token into a message to "hold permissions for later." Tokens are often bearer credentials with fixed audiences, short TTLs, and revocation lifecycles mismatched to queue wait times.

## 7. Designing credential-free message envelopes

A message should describe **business intent and essential context**, not clone an entire HTTP request.

Illustrative event/command:

~~~json
{
  "schemaVersion": 1,
  "messageId": "msg-8d21-example",
  "type": "refund.requested",
  "occurredAt": "2026-11-23T09:00:00Z",
  "producer": "orders-service",
  "tenantId": "tenant-17",
  "jobId": "refund-job-590",
  "orderId": "order-901",
  "approvalRef": "approval-72",
  "correlationId": "corr-201"
}
~~~

This is dummy illustrative data, **not self-proving authorization**. The consumer must verify that **`producer`** is genuinely permitted to emit this command type, that **`jobId`/`approvalRef`** exists in a trusted store, and that **`orderId`, `tenantId`, and action** match the business record.

### Fields never to put in envelopes or headers

~~~text
Authorization: Bearer <access-token>
refresh_token: <refresh-token>
id_token: <id-token>
Cookie: session=<credential>
client_secret: <secret>
code_verifier: <pkce-verifier>
private_key: <key>
~~~

**Message headers are stored alongside messages** and flow into DLQs, tracing, replay, and broker tools. Moving tokens from a JSON payload into Kafka headers or RabbitMQ properties **does not make them safe**.

### Which context may accompany a message?

| Attribute | Allowed? | Conditions |
|---|---|---|
| **`messageId` / `jobId`** | Yes | Server-generated or verified; used for deduplication and audit |
| **`tenantId` / `resourceId`** | Yes | Identifiers only; must match trusted records upon consumption |
| **`initiatedBy` / `subjectRef`** | Conditional | Not authentication proof; verify against approval records or trusted identity stores |
| **`approvalRef`** | Yes | Reference to a stateful authorization record with TTL, action, and resource |
| **`correlationId`** | Yes | Must contain no tokens; bound PII and length |
| **Scope/role snapshot** | Restricted | Never treat self-asserted metadata or stale snapshots as live authority |
| **Access/refresh/ID tokens** | **No by default** | Obtain tokens/authorization fresh at execution time instead |

Even identifiers like **`subjectRef`** or **`tenantId`** can be sensitive data requiring retention, read-access, and purpose controls. **Not being a credential** does not mean unlimited logging or sharing is acceptable.

## 8. What must the consumer verify before executing?

Consumers must treat broker data as **untrusted input for authorization decisions**, even when broker ACLs exist.

Architectural flow:

~~~mermaid
flowchart TD
    A["Consumer receives message"] --> B{"Permitted broker/topic/producer source?"}
    B -->|No| X["Reject / quarantine safely"]
    B -->|Yes| C{"Valid schema, size, and messageId?"}
    C -->|No| X
    C -->|Yes| D{"Message/job already processed?"}
    D -->|Yes| Y["Idempotent ack without re-executing"]
    D -->|No| E["Load job and approval from trusted store"]
    E --> F{"Tenant/resource/action and state match?"}
    F -->|No| X
    F -->|Yes| G{"Current policy at consume time permits?"}
    G -->|No| Z["Deny/cancel/escalate job"]
    G -->|Yes| H["Obtain audience-matched service/delegated token"]
    H --> I["Call API with idempotency and right scope"]
    I --> J["Persist result durably, ack"]
~~~

Required checks:

1. **Provenance:** which services are authorized to publish to this topic/queue? Are broker ACLs, producer identities, vhosts, and consumer groups enforced?
2. **Integrity:** do schema, version, size, required fields, types, and origin match? Across partially trusted relays, enforce end-to-end message authenticity.
3. **Idempotency/replay:** has `messageId`/`jobId` already been processed? Redelivery must never cause duplicate side effects.
4. **Tenant boundary:** does the message reference a resource inside the database-verified tenant/workspace?
5. **Business authorization:** does the command have a valid approval matching action, resource, limits, expiration, and state?
6. **Permission freshness:** does policy demand live user/delegation rights, or honor an approval frozen at submission? Define and audit the rule explicitly.
7. **Downstream tokens:** obtain access tokens of the **exact type, issuer, audience, and scope** right before calling the Resource Server.
8. **Failure handling:** never leak tokens into retry/DLQ messages; distinguish transient errors from permanent denials.

**A message carrying `subjectId`, `scope`, and `role` is neither a verified JWT** nor a valid authorization decision. If an attacker with publish rights sets **`role=ADMIN`**, the consumer must never trust that field to bypass policy.

## 9. When to check permissions: at publish time or consume time?

In asynchronous flows, hours can separate publishing and consumption. Define **job authorization semantics** clearly:

| Strategy | Best Suited For | Risks and Controls |
|---|---|---|
| **Check on submit and re-check on consume** | Sensitive actions, fast-changing privileges | User loses access → job denied or requires fresh approval |
| **Lock an authorization record at submit** | Explicitly approved jobs meant to complete even offline | Record must bind action/resource/amount/TTL and support revocation; consumer checks record status |
| **Service permissions only** | Periodic system-owned tasks | Never borrow machine authority to bypass user approval rules |
| **Require reauthorization at execution** | High-value operations or step-up compliance | Job pauses until fresh authorization evidence arrives |

Suppose a user is authorized to request a refund at 09:00, has their role revoked at 09:05, and the worker runs at 09:10. If policy requires **live permissions**, reject it. If business rules honor a **committed approval decision**, the job proceeds **only if** the approval record remains active, unrevoked, and matches the exact amount and order. Holding a stale access token inside the message cannot substitute for this policy choice.

Key point: **AuthN/AuthZ at ingress and AuthZ at execution answer different questions.** Permission to submit a request does not always equal permission to execute a delayed task once users, tenants, or resource states change.

## 10. Securing brokers, DLQs, retries, and replays

### 10.1. Connections and access control

- Use **TLS/mTLS** or broker-supported transport security with proper certificate validation and separate secret management.
- Authenticate producers and consumers by application/workload identity with **least-privilege publish/consume ACLs** per topic, queue, routing key, vhost, or consumer group.
- Isolate dev/staging/production environments and sensitive tenants where access models demand it.
- Encrypt at rest and guard keys/backups; prevent operations accounts from reading full payloads unnecessarily.
- Alert on ACL changes, new consumer registrations, replay/backfill runs, and DLQ access.

### 10.2. Retries and dead-letter queues

Failing messages route to **retry topics** and **dead-letter queues**. If the initial message held credentials, every derivative copy inherits them. **Preventing credentials in the initial envelope** is the strongest defense.

Distinguish error classes:

- **Transient errors** (e.g., downstream API returning 503): retry with bounded backoff/jitter, never persisting freshly acquired tokens back into messages.
- **Authorization errors** (wrong-audience tokens or revoked approvals): do not retry endlessly; deny, cancel, or escalate.
- **Malformed schemas or untrusted sources**: quarantine per policy without dumping full payloads or secrets to logs.
- **Completed jobs**: ack/mark idempotently so redelivery never triggers a second refund.

### 10.3. Retention and replay

In brokers with long retention or replay, messages must remain **meaningful in business terms when re-read** without relying on the original HTTP token. Consumers should inspect **message versions**, job state, idempotency, and current policy. If a command already completed, replay should at most rebuild state or no-op—**never re-execute side effects**.

**Framework/broker "exactly-once processing"** does not guarantee a downstream HTTP call to Payments API happens only once across crashes, timeouts, and cross-system retries. Always pair with **business idempotency keys** and downstream transactional guards.

## 11. Safe consumer handling pattern

The pseudocode below illustrates responsibility flow, **not runnable Kafka/RabbitMQ code**:

~~~text
handleRefundRequested(message, brokerContext):
    if not trustedProducerForTopic(brokerContext, "refund.requested"):
        rejectOrQuarantineWithoutLoggingPayload()

    command = parseAndValidateSchema(message)
    if command.invalid or containsForbiddenCredentialFields(command):
        rejectOrQuarantineWithoutLoggingPayload()

    if idempotencyStore.wasCompleted(command.jobId):
        acknowledgeWithoutReExecuting()

    job = jobRepository.find(command.jobId)
    approval = approvalRepository.find(job.approvalRef)
    if job missing or approval missing:
        denyJob()

    if not identifiersMatch(job, command.tenantId, command.orderId):
        denyJob()

    if not approval.allows("refund", job.orderId, job.amount):
        denyJob()

    if approval.revoked or approval.expired or not currentPolicyAllows(job):
        cancelOrEscalateJob()

    # Token is obtained just in time, never read from the message.
    serviceAccessToken = authorizationServer.obtainAccessToken(
        clientIdentity = trustedWorkerIdentity,
        audience = "payments-api",
        scopes = ["payments:refund"]
    )

    response = paymentsApi.refund(
        orderId = job.orderId,
        amount = job.amount,
        idempotencyKey = job.jobId,
        accessToken = serviceAccessToken
    )

    recordResultAndAcknowledgeAccordingToDeliverySemantics(response)
~~~

Critical implementation notes:

- **`trustedProducerForTopic`** must never trust the JSON **`producer`** string alone; derive it from broker connection identity/ACLs, signed sources, or securely retrieved approval records.
- **`containsForbiddenCredentialFields`** is strictly secondary; the primary defense is an **allowlist schema with zero token fields** and never logging raw messages for debugging.
- **`currentPolicyAllows`** must follow your chosen authorization model, including validity rules for frozen approvals.
- **`authorizationServer.obtainAccessToken`** is conceptual; never embed client secrets in messages—authenticate the worker cleanly without privilege escalation.
- **`idempotencyStore`** and downstream must handle concurrency races: marking completed before the side effect risks losing jobs; marking after without downstream idempotency risks duplicate side effects.

### Outbox and transaction boundaries

When the Orders API writes a job/approval to a database and publishes a message, those two steps can fail independently. The **transactional outbox** pattern records **business state and the pending event record** in the same database transaction, letting a separate publisher relay events to the broker.

An outbox does not replace token verification or authorization, yet ensures consumers have a **durable job/approval record** to re-verify instead of cramming proof and bearer tokens into messages.

## 12. Two HTTP-and-broker designs: wrong vs. right

### Flawed design

The client sends an access token meant for the Orders API. The producer copies the raw Authorization header into the message:

~~~json
{
  "type": "refund.requested",
  "orderId": "order-901",
  "headers": {
    "Authorization": "Bearer <user-access-token-for-orders-api>"
  },
  "refreshToken": "<user-refresh-token>"
}
~~~

All values are placeholders, not real credentials. Architecturally, this message:

1. Carries a bearer credential to recipients other than the intended API.
2. Persists on the broker and DLQs past token expiration.
3. Hands the client's refresh token to an unauthorized worker.
4. Encourages the worker to call the Payments API with a wrong-audience token.
5. Leaks credentials across logs, traces, replays, and backups.

### Safer design

~~~json
{
  "schemaVersion": 1,
  "messageId": "msg-refund-01",
  "type": "refund.requested",
  "jobId": "refund-job-590",
  "tenantId": "tenant-17",
  "orderId": "order-901",
  "approvalRef": "approval-72"
}
~~~

The consumer retrieves job/approval records from a trusted store, checks policy, and fetches the worker's own **`aud=payments-api`** access token at execution time. If user delegation is required, use an AS-approved delegation/grant mechanism. **Never treat `approvalRef` as blindly tamper-proof:** validate issuer, status, and server-protected records.

## 13. Observability and incident response when tokens reach a queue

### Safe logging and tracing

Never log:

~~~text
Authorization: Bearer <raw-token>
refresh_token=<raw-refresh-token>
id_token=<raw-id-token>
Kafka message payload=<entire-message-with-secrets>
RabbitMQ headers=<raw-headers-with-credentials>
~~~

Log only approved metadata instead:

~~~json
{
  "event": "refund_job_consumed",
  "message_id": "msg-refund-01",
  "job_id": "refund-job-590",
  "consumer": "refund-worker",
  "result": "denied",
  "reason_code": "APPROVAL_REVOKED"
}
~~~

Even **`tenantId`, `subjectRef`, and `messageId`** may require privacy controls. For metrics, prefer **counters by topic, operation, result, and reason code** rather than raw tokens or user IDs in metric labels.

### If credentials are discovered inside a broker

1. **Stop the leak:** fix publishers, schemas, and interceptors so new messages and headers contain zero tokens.
2. **Scope the exposure:** identify broker partitions, topics, queues, DLQs, retries, replicas, mirrors, traces, logs, backups, exports, and who has consume rights.
3. **Assess validity:** determine token type, expiration, audience/scope, sender-constraining, and whether replay occurred.
4. **Revoke appropriately:** revoke access/refresh tokens or token families via AS mechanisms and incident policy; restrict consume/read access and protect remaining stored data.
5. **Address copied data:** apply retention, purge, or quarantine procedures with system owners; **deleting the primary message does not erase every replica**.
6. **Verify remediation:** run negative tests with dummy tokens across broker headers, DLQs, logs, and telemetry, and enforce schema guardrails to prevent recurrence.

**Revoking a bearer token blocks future system acceptance; it does not erase claims or copied data.** For standard signed JWTs, any party holding a copy may already have decoded its payload.

## 14. Message broker security test matrix

| Scenario | Expected Outcome |
|---|---|
| Valid message from authorized producer with active job/approval | Worker executes per policy without reading tokens from payload |
| Message contains **`accessToken`** or **`Authorization`** field | Rejected by schema/guardrail or handled safely without logging raw credentials |
| Message contains **`refreshToken`** in headers | Never used to mint tokens; blocked from DLQ/log exposure |
| Unauthorized producer attempts to publish to topic | Broker rejects via ACL |
| Unauthorized consumer attempts to read topic or DLQ | Broker rejects via ACL |
| Message self-claims **`producer=trusted-service`** from untrusted broker source | Consumer rejects or quarantines |
| Message **`tenantId`** mismatches job record | Execution denied |
| Approval revoked prior to consumption | Denied, cancelled, or handled per policy |
| User's JWT expired before worker runs | Never bypass `exp`; worker uses dedicated authorization mechanism |
| Worker calls Payments API using **`aud=orders-api`** token | Payments API rejects |
| Worker holds dedicated **`aud=payments-api`** token lacking refund scope | Payments API rejects |
| Message redelivered after successful refund | No duplicate refund thanks to idempotency |
| Retries move message to DLQ | DLQ contains no bearer/refresh tokens and enforces tight ACLs |
| Backfill/replay of month-old message | Grants no access from stale claims; checks job state idempotently |
| AS or downstream connection fails | Bounded retries, fails closed, never logs access tokens |
| Debug HTTP/message tracing enabled | Zero credentials in payloads, headers, spans, or crash reports |
| Downstream token issuer or signing key revoked | Tokens from disabled source are rejected |

**Tests must observe real side effects**, not just ACK/NACK responses. Processing a message twice where both attempts ACK "success" is still a critical failure if two refunds occur.

## 15. Implementation checklist

1. **Message schema:** have access tokens, refresh tokens, ID tokens, cookies, codes, verifiers, and secrets been banned from both payloads and headers?
2. **Trust boundary:** are producers and consumers authenticated to the broker with least-privilege topic/queue/vhost/consumer-group ACLs?
3. **Token purpose:** are broker-auth credentials cleanly separated from Resource Server access tokens?
4. **Producer checks:** did the HTTP API verify issuer, audience, scope, and object permissions before creating the job?
5. **Provenance:** does the consumer verify message origin independently of self-asserted producer fields?
6. **Authorization at consume:** does policy specify live permissions vs. valid revocable approvals, tenant/resource/action checks, and explicit TTLs?
7. **Downstream access:** does the worker fetch fresh tokens matching target issuer/audience/scope just in time rather than forwarding HTTP request tokens?
8. **Delegation:** when acting on behalf of a user, is there an AS-approved, revocable grant/token exchange or authorization record?
9. **Idempotency:** are retries, redeliveries, offset resets, replays, and concurrent consumers guarded by `jobId`/idempotency keys?
10. **DLQ/retention:** are message replicas, retries, backups, and mirrors access-controlled, encrypted, and retention-bounded?
11. **Observability:** do logs, traces, and metrics exclude credential-bearing payloads/headers and minimize PII?
12. **Failure semantics:** are transient errors separated from authz denials, without infinite retries or failing open when AS/RS cannot verify?
13. **Incident response:** can teams revoke tokens, lock down broker readers, and locate DLQ/backup copies if credentials leak?
14. **Test coverage:** do negative tests cover rogue producers, wrong tenants, revoked approvals, expired tokens, wrong audiences, duplicate deliveries, and log leaks?

## 16. Self-assessment questions

**1. Why should Bearer access tokens not be placed inside Kafka messages for workers to use later?** Because messages are stored, retried, replayed, routed to DLQs, and read by multiple components; tokens can expire, target the wrong audience, or leak as live credentials.

**2. If Kafka/RabbitMQ authenticates producers with SASL/OAuth or mTLS, are all messages automatically safe to execute?** No. Broker authentication verifies connection identity per config; consumers still must validate schema, provenance, tenant, approval, state, and business policy.

**3. If the initial access token has `aud=orders-api`, can a worker use it to call the Payments API?** No. The Payments API requires an access token targeting itself with matching scope and enforces its own policy.

**4. Can refresh tokens sit in message headers so workers can fetch new access tokens?** Not by default. Headers are stored and replicated alongside payloads, and refresh tokens grant long-lived renewal access that only authorized components should hold.

**5. Does a worker holding a service token get to refund any order?** No. Service tokens authorize the workload identity within granted scopes; business logic still verifies order, tenant, amount, approval, and idempotency.

**6. If a message was approved at publish time, must permissions be checked on consume?** Follow your explicit policy: either enforce live permissions or validate a durable, active, revocable approval record—never blindly trust stale token/role snapshots.

**7. Does replaying the same message mean re-executing the business action?** No. Consumers must enforce idempotency and job state to prevent duplicate side effects, especially for payments and refunds.

**8. Does moving a bearer token from the JSON payload to a broker header eliminate the risk?** No. Headers still persist in records, DLQs, logs, and traces.

**9. Why are TLS and encryption at rest still insufficient?** Because authorized producers, broker operators, consumers, and pipelines reading or decrypting messages can still copy tokens, and retention/replay risks persist.

**10. What should be done when an API call must happen on a user's behalf hours later?** Use a durable, revocable delegation or authorization record, or prompt re-authentication; obtain a fresh access token right before calling the API instead of storing old bearer tokens in queues.

**Key takeaway:** **A message broker is a transport and storage medium for work, not a custodian for user access tokens or refresh tokens.** Authenticate producers and consumers to the broker, publish minimal business messages, verify provenance and policy at execution time, use service identities or AS-approved delegation to obtain fresh audience/scope-matched tokens, and build retries, DLQs, replay, and idempotency into the design from day one. Protecting tokens across asynchronous systems requires safeguarding **both credential custody and execution-time authorization**, not just encrypting the wire.
