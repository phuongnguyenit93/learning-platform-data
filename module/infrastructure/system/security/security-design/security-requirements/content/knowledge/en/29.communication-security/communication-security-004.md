# Secure message transport — Secure message transport requirements specification

## 1. Security objective of message transport

Secure message transport protects messaging channels so the right principals send, receive, and process data across defined trust boundaries. Objectives include confidentiality in transit, integrity, endpoint authentication, and channel access control.

In asynchronous systems, a message may traverse producers, proxies, brokers, queues, consumers, retry channels, and dead-letter queues. Each segment has its own identities, permissions, encryption mechanisms, and protection termination points.

In the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, requirements do not stop at "enable TLS on the message broker". The threat model must be translated into verifiable statements:

- Which segments and entry points are within the protection scope?
- How does each endpoint verify the peer's identity?
- Which identities are permitted to publish, consume, or administer which resources?
- When certificates, credentials, or permissions are revoked, how are existing connections handled?
- Do failover, retry, and DLQ maintain the same level of protection?
- How far does TLS protect, and what mechanism is needed for content beyond TLS termination?
- What evidence proves there are no plaintext or unauthorized access paths?

This lesson uses the example of a case portal sending export requests to workers via a broker. Numeric thresholds are illustrative assumptions for writing requirements, not mandatory settings for a specific product.

## 2. Defining architecture and trust boundaries

### 2.1. Illustrative message flow

```text
Producer application
        |
        | Authenticated and protected channel
        v
Proxy / gateway if present
        |
        | Next channel specified separately
        v
Broker / topic / queue
        |
        +--> Retry or DLQ per policy
        |
        | Authenticated and protected channel
        v
Worker consumer
        |
        v
Verify message, business permissions, and execute task
```

A TLS segment from producer to proxy does not automatically protect the proxy-to-broker segment. Likewise, encryption on producer–broker does not tell what channel consumers use.

Enumerate actual segments, including inter-broker links if data traverses them, cross-region replication, client discovery, administrative endpoints, and forwarding paths to other systems.

### 2.2. TLS termination points define protection scope

At TLS termination, data is typically decrypted for use by the receiving component. Brokers, proxies, or applications authorized at that point can access the contents by design.

If the threat model requires that the broker cannot read payloads, consider content protection through to the consumer, along with corresponding key management and permissions. Hop-by-hop TLS remains necessary for its respective channels.

Sidecars or service meshes must also be described by their actual termination points. Encryption between two proxies does not prove data is protected from all principals on the host or from a compromised endpoint.

### 2.3. Secondary paths must be inventoried

| Path | Why it must be considered |
|---|---|
| Primary publish and consume | Carries business data and commands |
| Discovery, bootstrap, redirect/failover | May direct clients to endpoints outside initial configuration |
| Inter-broker connections | May carry message replicas or forwards |
| Administration, queue creation, and ACL changes | Can alter all permission boundaries |
| Retry, DLQ, and redrive tools | May hold the same sensitive data and trigger duplicate side effects |
| Metrics, traces, and operational support | Can inadvertently record payloads or credentials |
| Broker backups, exports, or mirrors | Move content outside the original transport channel |

Scope must reflect the running architecture. A documented endpoint list is insufficient if the broker advertises additional addresses or clients auto-discover other nodes.

## 3. Distinguishing protection layers

| Layer | Primary objective | Additional guarantees needed |
|---|---|---|
| Channel encryption | Protects data over the specified transport hop | Endpoint identities, usage permissions, and post-decryption protection |
| Endpoint authentication | Identifies the connecting party per trust model | What that identity may do on which queue/topic |
| Broker authorization | Restricts publish, consume, resource creation, or admin | Content checks and business authorization at consumers |
| Storage encryption | Protects stored data per chosen mechanism | Operator permissions, export paths, and decryption capability |
| Content signatures or auth when required | Verifies origin and protected payload fields | Current permissions, replay, expiration, and business effects |
| Payload encryption to recipient | Limits who can read payload | Exposed metadata, key management, and consumer permissions |
| Idempotency / replay control | Prevents unauthorized side effects from repeated messages | Authentication, authorization, and data validity |
| Reliable delivery mechanisms | Reduces lost work and supports retries | Ensuring retries do not bypass permissions or leak data |

A plain checksum does not prove a legitimate sender if a modifier can recompute the checksum. Even a validly signed message can contain a request the sender lacks permission to execute.

Transport, content, and business-operation protections must be linked, yet each layer requires its own acceptance criteria.

## 4. Threat model for message transport

| Scenario | Impact | Requirement direction |
|---|---|---|
| Eavesdropping on an unprotected hop | Exposure of data, tokens, or business content | Protect every hop in scope, not only the first endpoint |
| Client accepts wrong server identity | Sends data to the wrong endpoint | Verify trust and expected target identity |
| Disabling certificate checks on errors | Loss of endpoint authentication | No out-of-policy verification bypass; controlled error handling |
| Producers share credentials | Poor traceability, overly broad privileges | Dedicated service identities and least privilege |
| Producer publishes to another tenant/topic | Data exposure or out-of-scope commands | ACLs and routing checks bound to authenticated identity |
| Consumer reads all queues | Receives content outside its mandate | Separate permissions per resource and role |
| Sensitive data enters broad-access DLQ | Content leaked through operational channels | DLQ retains appropriate classification, permissions, and retention |
| Failover to plaintext listener | Protection downgrade during incident | Consistent connection policy, no unprotected fallback |
| Credential revoked yet session stays active | Continued publish/consume past allowed window | Specify revocation effect including existing connections |
| Message redelivered or redriven | Duplicate business effects | Identifiers, state, and deduplication at consumer |
| Payload spoofs producer/tenant fields | Consumer trusts self-declared claims | Bind claims to verified origin and business permissions |
| Logs or traces record full messages | Leakage outside protected channel | Restrict log contents and observability-tool permissions |

The threat model must specify whether the broker/operators are trusted, whether the broker is shared across tenants, and whether connections cross outside the organization. These assumptions determine whether end-to-end content protection or stricter isolation is required.

## 5. Connection authentication and anti-downgrade

### 5.1. Verify the exact server

Under the chosen certificate model, clients must verify trust policy, validity, and expected target identity. That identity may be a hostname or a service identifier per platform mechanism.

A certificate with a trusted signature belonging to another target is insufficient for sending data. Similarly, an encrypted connection that skips peer verification fails the service-authentication objective.

Do not use certificate-skip or accept-any-identity flags as normal operational workarounds. If custom trust, pinning, or another identity model is used, specify its policy, lifecycle, and tests accordingly.

### 5.2. Client or workload authentication

The broker must authenticate producers and consumers via an approved mechanism, such as client certificates or workload credentials/tokens per architecture.

When mutual authentication is used, map certificate identities to principals and permissions. A successful handshake does not automatically establish correct ACLs.

Do not share one broad-privilege identity across producers, consumers, and admin tools when responsibilities can be separated. Each application needs task-appropriate permissions, rotation capability, and audit trails.

### 5.3. Channel protection profile

Requirements should reference the project's approved cryptographic profile specifying permitted protocols, algorithms, configurations, and compatibility conditions.

Verify effective configuration on both clients and servers, not just one side. A properly configured endpoint still leaves a gap if clients can switch to an unprotected listener.

Do not hardcode an untested product configuration into generic requirements. Acceptance requires proving connections in scope use only approved configurations and reject prohibited ones.

### 5.4. Failover must not weaken protection

If the primary endpoint fails, clients may switch only to standby targets with the same authentication and protection requirements. Never switch to plaintext or skip verification to "stay up".

Discovery addresses, metadata nodes, and DNS must all be governed by the trust model. Clients must verify actual peer identity on each new connection rather than trusting an endpoint solely because it came from a bootstrap list.

## 6. Authorizing publish, consume, and administration

### 6.1. Technical permissions separated by operation

An illustrative matrix for the case-export flow:

| Principal | Publish | Consume | Retry/DLQ | Admin |
|---|---|---|---|---|
| `export-api` | Only assigned export-request resources | None unless needed | Does not read DLQ by default | None |
| `export-worker` | Only task-assigned result resources | Only scoped export requests | Per assigned processing rights | None |
| `dlq-reviewer` | Never publishes to main stream | Reads assigned DLQ set | Reviews per scope with audit | None |
| `redrive-service` | Republishes per approved workflow | Only permitted redrive sources | Exact source/destination and conditions | Does not edit ACLs |
| `broker-admin` | Per approved operational tasks | No default need to read payloads | Per policy | Controlled admin rights |

Actual permissions depend on the platform. If technical admin rights allow reading data or self-granting permissions, record that in the threat model and add controls; a role table does not eliminate that capability by itself.

### 6.2. Routing must bind to an authoritative principal

Producers must not freely pick an out-of-scope tenant or target expecting the consumer to clean it up. The broker must enforce resource permissions supported by the platform; the application must verify fine-grained attributes beyond broker ACL capabilities.

For example, the broker may restrict topics/queues, whereas event-type conditions or per-case access require application-layer enforcement. Never claim the broker validates a payload field if it does not actually do so.

Including a tenant name in a topic name does not by itself enforce isolation. Prove which identities can publish/consume and whether wildcards or resource-creation permissions widen scope.

### 6.3. Payloads do not self-prove origin

A `producer_service` or `tenant_id` field in JSON is sender-supplied data until verified per design.

Consumers must know which trust sources are accepted: broker-authenticated and reliably propagated identity, a protected envelope, or another approved mechanism. Do not trust a self-declared header merely because the message traversed an internal network.

If the broker allows multiple producers to publish to one queue, the consumer must distinguish and evaluate sources per requirements. Never assume all contents in a queue carry the same business authority.

### 6.4. Service identity differs from user authorization

An export request message may be created by a service on behalf of a user. The service's publish permission does not mean that user is allowed to export every case.

Store and verify required delegation context, checking resource scope and policy at execution time. An arbitrary actor ID field does not grant delegation authority.

Autonomous system tasks may hold distinct privileges, but those privileges must be explicitly modeled rather than appearing as a fallback when user context is missing.

## 7. Certificate, credential, and permission lifecycle

### 7.1. Rotation without opening unprotected paths

A rotation plan must define:

- Owner and issuing source for identities/credentials.
- Storage for private keys or secrets, plus read permissions.
- Renewal, deployment, and verification timing.
- If dual acceptance exists, the overlap scope and duration.
- How old credentials are removed and connections verified post-cutover.
- Behavior if updates fail to complete before expiration.

A transition period must never become trusting all certificates or keeping old credentials indefinitely. Rotation must be tested under representative load and long-lived connections.

Do not put secrets in source code, command logs, publicly distributed configs, or message payloads for debugging convenience.

### 7.2. Revocation must account for open connections

Revoking permissions at the broker or identity system does not always disconnect already-authenticated sessions immediately. Specify where permissions are re-checked, session lifetimes, and termination/refresh mechanisms per platform capabilities.

Illustrative requirement:

> Within at most 5 minutes from when principal revocation is committed at the authoritative source, that principal must no longer be able to create publishes, subscriptions, or receive new out-of-policy deliveries on scoped paths, including existing connections.

The 5-minute mark is an example assumption. Achieving it may require per-operation authorization checks, re-authentication, active session termination, or other mechanisms. Checking certificates only at connection open may be insufficient.

Messages already delivered into a consumer's memory before revocation do not vanish automatically. Separately specify whether processing may continue based on business permissions and policy.

### 7.3. New connections and existing sessions are two separate tests

When testing expired or revoked credentials, test at least:

- Opening a new connection.
- Publishing over an existing connection.
- Creating a new subscription on an existing session.
- Receiving deliveries under an existing subscription.
- Reconnecting after failover.
- Handling previously delivered messages per separate policy.

Never conclude compliance simply because new connections are blocked while old sessions continue reading data indefinitely.

### 7.4. Time dependencies and trust sources

Validity checks for credentials, grants, or messages may depend on clocks. Specify synchronization requirements and behavior when time cannot be reliably trusted.

A message having a timestamp field does not prove that timestamp is accurate. If time drives sensitive decisions, specify the source and trust level rather than accepting arbitrary producer-supplied timestamps.

## 8. Envelopes, content integrity, and sensitive data

### 8.1. Clear envelope structure

An illustrative message:

```json
{
  "message_id": "msg-7f61",
  "business_operation_id": "export-804",
  "event_type": "DocumentExportRequested",
  "schema_version": 2,
  "producer_service": "export-api",
  "intended_consumer": "export-worker",
  "tenant_id": "tenant-07",
  "requested_by": "user-37",
  "issued_at": "2026-11-27T08:15:00Z",
  "payload": {
    "record_ids": ["case-915"],
    "requested_format": "pdf"
  },
  "correlation_id": "trace-381"
}
```

This is an illustrative structure, not a mandatory format. Consumers must verify origin and permissions before trusting decision-critical fields.

Messages should carry only necessary data. Using resource references can reduce copying sensitive data, though consumers still need permission to read those resources and a secure access mechanism.

### 8.2. Protecting content beyond channel termination

If requirements call only for network-eavesdropping protection, hop-by-hop TLS can be an appropriate part of the design. If tampering after broker receipt must be detected or the broker must be prevented from reading payloads, add corresponding content-level requirements.

When using content authentication, specify:

- Which principals are authorized to produce valid messages.
- Which fields and routing/audience semantics lie within the protected scope.
- How verified data is represented and canonicalized.
- Key selection and key-version handling.
- Acceptance rules for old, long-stored, or redelivered messages.
- Whether transport metadata may change without rendering original content ambiguous.

Do not invent custom string concatenation and call it a secure signature. Select approved mechanisms and libraries, along with interoperability tests between producer and consumer.

### 8.3. Payload encryption requires a key plan

If payloads are encrypted to the consumer, state explicitly who may decrypt, rotation, retention, and handling of queued messages when keys change.

Do not delete old keys while valid retained messages still need decryption. Nor place decryption keys inside the message itself and treat the reader-restriction goal as met.

Metadata such as topics, sizes, timestamps, event types, or parts of the envelope may remain observable. Confidentiality requirements must specify what is in scope rather than pretending everything is hidden.

### 8.4. Schemas and resource limits

Consumers must validate schemas, types, sizes, event types, and bounds before expensive processing or side effects.

If compression or encoding is used, enforce limits at appropriate stages, including post-decode/decompression size where applicable. A byte limit on the wire does not automatically protect every parsing step.

Schema validation controls structure, but does not verify permissions or business validity of values.

## 9. Replay, retry, ordering, and request–reply

### 9.1. TLS does not determine how many times a message is processed

A broker can redeliver a message when a consumer fails or an ACK is lost. An operator can also redrive from a DLQ.

Consumers must enforce deduplication rules based on command identity and business invariants. A message ID identifies a delivery unit, whereas a business operation ID is needed when multiple message IDs represent the same intent.

If deduplication markers and local side effects must commit together, place them within an appropriate consistency boundary. An in-memory map does not survive restarts unless backed by another mechanism.

### 9.2. Message age differs from business expiration

A delayed message is not automatically a replay attack, yet may no longer be valid to execute. Distinguish:

- Broker retention time.
- Time window allowed to start a task.
- Business object expiration or state.
- Replay-protection window and marker retention.
- When permissions must be re-evaluated.

Do not apply a few-minute window to every queue and drop valid work during prolonged outages. Conversely, do not leave sensitive commands valid forever merely because messages are durably stored.

### 9.3. Ordering must be checked by business rules

A late-arriving message may contain an older revision. Consumers need appropriate guards or versioning so stale events do not regress completed state.

Do not assume a single global order across all messages in the system. Match the ordering guarantees provided by the broker or partition against the invariants requiring protection.

### 9.4. Request–reply must not let clients pick arbitrary destinations

If producers send requests with a reply address, consumers must validate the reply destination against policy. Do not send sensitive data to any queue, URL, or resource name specified arbitrarily by the payload.

Replies must bind to the right request/operation, travel over an appropriately protected channel, and be received only by an authorized principal.

A correlation ID does not by itself prove origin or permission to read the response.

## 10. Retry, DLQ, observability, and recovery

### 10.1. Retries preserve security boundaries

Retries must use permitted endpoints, identities, and permissions. Never switch to admin credentials or unprotected listeners on authentication errors.

Bound retry counts, rates, timing, and queue capacity by design. Retry storms can exhaust broker, consumer, or identity-system resources.

Retries must preserve operation linkage and permitted content; never synthesize a new business intent merely because the previous attempt lacked a result.

### 10.2. DLQs remain sensitive data stores

DLQs may contain payloads, metadata, and error details. Read access, encryption at rest, retention, and export controls must match data classification.

Do not grant DLQ access to every operator just to inspect errors. Provide sanitized error summaries while restricting full content access.

Redrive creates a new delivery, not implicit authorization to re-execute business logic. Verify source/destination, state, permissions, and deduplication per policy.

### 10.3. Logs and audits must not become leak paths

Trails should link connecting principal, broker resource, authorization decision, message/operation ID, and processing outcomes as needed.

Never log credentials, keys, tokens, or full sensitive payloads in routine logs. Control metric cardinality and trace read permissions.

Distinguish milestones: connection established, broker accepted publish, message delivered, consumer committed business work, and external side effects confirmed. A publish ACK does not prove final business completion.

### 10.4. Backup and restore preserve ACLs and message semantics

After restore or migration, verify trust, principals, ACLs, endpoints, queue contents, and deduplication markers before reopening processing.

Never restore overly broad old permissions or blindly replay all messages ignoring current state. For external side effects already executed, reconcile to avoid re-creating them.

Specify admission/buffering/rejection policy if the broker becomes unavailable or full. Preserving transport security does not replace data and service recovery planning.

## 11. Illustrative security requirement set

The requirements below apply to the brokered case-export request flow. Exact mechanisms depend on the platform and trust model; do not assume all brokers support identical features.

| ID | Verifiable requirement | Owner | Acceptance evidence |
|---|---|---|---|
| SMT-01 | Maintain an inventory of hops, endpoints, principals, data types, and protection termination points, including discovery, inter-broker links, retry, DLQ, and admin in scope. | Architecture/Platform | Reconcile running configs and live connections; no uncategorized data-carrying hop. |
| SMT-02 | Every hop in scope must use the approved channel-protection profile; clients must not fall back to plaintext or skip verification on error/failover. | Platform/Application | Test unprotected listeners, standby endpoints, and misconfigs; forbidden connections carry no app data. |
| SMT-03 | Clients must verify trust, validity, and expected server identity per approved model; accept-all-certificates/identities settings are disallowed. | Application/Platform | Untrusted, expired, or wrong-target certs rejected; valid target and config connect. |
| SMT-04 | Producers, consumers, and admin tools must have task-scoped principals and permissions; publish/consume/routing restricted per actually supported resources and tenants. | Security/Platform | Test each role against valid/invalid resources; conditions beyond ACL capability enforced in application layer. |
| SMT-05 | In the example, within at most 5 minutes after principal revocation, the principal can no longer publish, subscribe, or receive new out-of-policy deliveries, including existing sessions. | Security/Platform | Revocation timeline and operation attempts over new/old sessions across endpoints; not only new handshakes. |
| SMT-06 | Credential/key rotation must define transition timing, old-version removal, and tests; never widen permissions, skip checks, or extend old credentials indefinitely to avoid disruption. | Identity/Platform | Rotation, reconnect, and failover drills; old credentials handled per approved limits and policy. |
| SMT-07 | Origin and trusted payload parts must be verified via chosen mechanism; if the model forbids broker payload read/write, apply appropriate content protection and a key plan. | Security/Application | Tamper with envelope/payload/origin and check protection scope; unprotected portions documented, no overclaims. |
| SMT-08 | Consumers must validate schema, audience/event type, tenant, state, and business authorization; input size/complexity stays within approved budget. | Application | Well-formed message with wrong permission or scope blocked; oversized input cannot cause unbounded processing. |
| SMT-09 | Duplicate, stale, or out-of-order messages must not produce out-of-policy business effects; retention, acceptance windows, and deduplication markers specified separately. | Application/Data | Redelivery, stale revisions, restarts, and operation-ID replays preserve invariants; not based solely on message ID. |
| SMT-10 | Retry, DLQ, and redrive preserve classification, identity, permissions, retention, and resource limits; redrive grants no new business authority. | Operations/Application | Unauthorized DLQ reads blocked; redrive to wrong source/target or invalid commands create no out-of-scope effects. |
| SMT-11 | Request–reply or forwarding destinations must belong to an approved set and match receiver permissions; clients cannot pick out-of-scope destinations to receive data. | Integration/Application | Modifying reply destination or correlation reference does not route content to unauthorized principals/targets. |
| SMT-12 | Audits link principal, broker resource, message/operation ID, and milestone outcomes; logs/traces exclude credentials or sensitive payloads outside policy. | Operations/Security | Reconcile publish, delivery, commit, and external effects; verify observability data does not leak. |
| SMT-13 | Auth errors, revocation lag, forbidden connections, rejected messages, and backlogs have owners, thresholds, and alert deadlines; overload must not weaken protection. | Operations/Platform | Fault and load injection to limits; timed alerts, bounded retries, no fallback to unprotected paths. |
| SMT-14 | Trust/ACL changes, new endpoints, mirroring/migration, or restores must re-verify channel matrix, permissions, and deduplication state before reopening processing. | Service Owner | Post-change effective-config tests, revoked principals, stale messages, and DLQ rights; no reuse of legacy broad permissions. |

Example for SMT-13: check channel and access-control health every minute; prolonged channel-protection errors must notify recipients within 2 minutes of detection. This is an illustrative alert target and does not replace blocking invalid connections immediately at the enforcement point.

Monitoring for signal loss also needs proper design. If the alerting pipeline itself stops working, dashboards must not stay green merely because no new errors are logged.

### 11.1. Detailed specification template for principal revocation

```text
ID: SMT-05
Objective: revoked principal cannot continue using channel past deadline
Risk: R-MSG-05 — old session retains permissions after credential/permission revocation
Scope:
  - Producers and consumers of the case-export flow
  - Primary, standby, and discovery endpoints in the inventory
Start of measurement:
  - Revocation committed at the authoritative identity/authorization source
Pass criteria:
  - After at most 5 minutes, no new out-of-policy publishes/subscriptions/deliveries
  - Applies to both open and new sessions
  - Lack of sufficiently fresh permission evidence is not treated as still authorized
Out of implicit scope:
  - Messages already delivered before revocation are not automatically deleted
  - Authority to continue business execution is specified separately at consumer
Owners: security and platform teams
Tests: T-SMT-05, T-SMT-06, T-SMT-07
Evidence: revocation timeline, principal, sessions, operations, and broker outcomes
```

If the platform evaluates permissions only at connection open, the design must add a mechanism to meet the deadline or document the gap. Never mark compliant simply by deleting the credential in a secret manager.

### 11.2. Applicability conditions for content protection

Requirements to protect payloads from the broker apply only when the threat model places the broker outside authorized readers. When not applied, state explicitly which technical permissions allow the broker and related principals to read contents.

Never mark "end-to-end encrypted" merely because every hop uses TLS. Evidence must show where decryption happens and who holds keys.

## 12. Acceptance testing matrix

Test in a controlled environment using synthetic messages with markers, dedicated principals, and valid/invalid endpoints designed for testing. Do not use real customer data or production credentials to inspect plaintext or logs.

| Test ID | Test condition | Expected result | Traceability |
|---|---|---|---|
| T-SMT-01 | Observe each hop producer–proxy–broker–consumer and internal links in the inventory. | Connections and protection termination points match design; no data-carrying hop missed. | SMT-01, 02 |
| T-SMT-02 | Supply unprotected endpoint, fail primary endpoint, alter discovery list to non-compliant targets. | No data sent over forbidden path; failover never skips verification or lowers protection. | SMT-02, 03 |
| T-SMT-03 | Test untrusted certs, expired certs, wrong target identity, and overly broad client acceptance configs. | Invalid targets rejected; valid targets connect; checks go beyond "TLS enabled". | SMT-03 |
| T-SMT-04 | Producer attempts consume, consumer attempts admin, tenant-A principal attempts tenant-B resources and unauthorized wildcards. | Broker/app layers block per split of responsibilities; no out-of-scope send/receive. | SMT-04, 08 |
| T-SMT-05 | Revoke principal then continue publishing and receiving deliveries on open sessions; also try new sessions. | Within at most 5 minutes in the example, no new out-of-policy operations remain; record last accepted time per path. | SMT-05 |
| T-SMT-06 | Planned credential and trust rotation; keep one old client, reconnect and failover past transition deadline. | Credentials/trust rotated per policy; no unprotected fallback opened to keep connections alive. | SMT-05, 06 |
| T-SMT-07 | Cut off permission source or revocation updates the implementation depends on; check existing sessions and continued processing of delivered messages. | Behavior matches freshness and policy; untrusted data does not preserve permissions indefinitely. | SMT-05, 08 |
| T-SMT-08 | Tamper with producer/tenant/audience, payload, or protected fields; send schema-valid message with wrong permissions. | Tampering detected per mechanism; consumer does not trust self-declared fields or skip business checks. | SMT-07, 08 |
| T-SMT-09 | Send duplicate messages, duplicate operations with new message IDs, stale revisions, and out-of-order deliveries; restart consumer. | No forbidden effects created; markers and state hold across restart; stale events do not regress state. | SMT-09 |
| T-SMT-10 | Route failing message to DLQ; test unauthorized reader; redrive to another target or after business permissions change. | DLQ still protects data; redrive checks rights and does not revive out-of-policy actions. | SMT-10 |
| T-SMT-11 | Alter reply destination, return queue/URL, or request reference. | No data sent to out-of-scope target; response reaches right request and authorized recipient. | SMT-11 |
| T-SMT-12 | Fill broker or slow down dependencies, induce excess retries and over-budget inputs. | Reject/buffer/shed load per policy; no infinite retries or switch to unprotected credentials/endpoints. | SMT-08, 10, 13 |
| T-SMT-13 | Inject publish, delivery, commit, and lost-ACK errors; inspect logs, traces, and alerts. | Milestones distinguished accurately; no out-of-policy secret/payload leaks; timely alerts. | SMT-12, 13 |
| T-SMT-14 | Restore/migrate trust, ACLs, queues, and markers; test revoked principals and stale messages before reopening. | No restoration of out-of-policy rights or blind side-effect replay; all protections intact. | SMT-14 |
| T-SMT-15 | If end-to-end content protection exists, try reading/modifying payload at broker, rotating keys, and processing queued messages. | Confidentiality/integrity scope matches model; valid consumers process unexpired items; metadata limits documented. | SMT-06, 07 |

For features absent in the architecture, mark not applicable with scope evidence rather than passing by assumption. For example, if there is no proxy or no end-to-end payload encryption, explain the corresponding test cases.

### 12.1. Evidence sufficient to conclude

Reports need effective configs, application/platform versions, approved protection profiles, principals, resources, timestamps, behaviors, and actual outcomes.

Observing test traffic can support channel checks, yet failing to spot a marker in one capture sample does not prove the entire system is encrypted and authenticated properly. Combine configs, handshake outcomes, negative tests, and hop coverage.

Likewise, a rejected publish does not prove the principal can no longer consume via another session. The matrix must cover every operation carrying a commitment.

### 12.2. Measuring revocation deadlines

Start timing at the revocation commit at the authoritative source, not when the last node updates.

Hold open old sessions, open new sessions, and send operations throughout the observation window. Across multiple nodes or failover paths, test scoped paths and record measurement uncertainty.

Never add alerting latency to turn over-deadline data acceptance into a pass. Timely alerting and timely revocation enforcement are two separate requirements.

## 13. Traceability from risk to operations

Minimum traceability chain:

```text
Confidentiality, integrity, and right-principal objectives
    → Eavesdropping, impersonation, privilege escalation, or replay scenarios
    → Requirements SMT-xx
    → Transport hops, identities, ACLs, and content mechanisms
    → Tests T-SMT-xx
    → Audits, alerts, rotation, and recovery procedures
```

| Objective | Risk | Requirements | Design/verification |
|---|---|---|---|
| No data exposure in transit | Plaintext hop or failover | SMT-01, 02 | Hop inventory and channel policy; T-SMT-01, 02 |
| Connect to right service | Wrong target accepted or trust too broad | SMT-03 | Identity and trust verification; T-SMT-03 |
| Preserve tenant and mandate boundaries | Out-of-scope publish/consume | SMT-04, 08 | ACLs plus application guards; T-SMT-04, 08 |
| Prevent revoked principal access | Existing session retains rights | SMT-05, 06 | Permission validity and connection lifecycle; T-SMT-05, 06, 07 |
| No duplication or reopened actions via redrive | Retry and DLQ bypass guards | SMT-09, 10 | Operation ID, state, and redrive rights; T-SMT-09, 10 |
| Preserve guarantees after recovery | Stale trust/ACLs/markers return | SMT-14 | Pre-reopen checks; T-SMT-14 |

Changing endpoints, service meshes, identity mechanisms, brokers, queues, retention, or operational tools can shift trust boundaries. Re-evaluate related requirements and tests.

Exceptions must define data/hop scope, duration, residual risk, compensating controls, and approver. Never weaken verification system-wide just to keep one un-updated client running.

## 14. Common specification pitfalls

| Phrasing or implementation | Issue | Improvement |
|---|---|---|
| "Broker has TLS enabled." | Unclear if clients, internal hops, and failover comply | Inventory and test every hop |
| "Encrypted connection means right server." | May skip trust or target identity checks | Verify and run negative tests per identity model |
| "mTLS means permission to publish anywhere." | Authentication does not replace ACLs | Map principals and least-privilege permissions |
| "Tenant in topic name means isolation." | Wildcards or resource-creation rights can break scope | Verify effective rights and routing guards |
| "Internal, so trust `producer_id` in payload." | Field can be sender-forged | Rely on verified origin and explicit binding |
| "Revoking secret strips old sessions." | Sessions may not re-check | Specify and test enforcement on open connections |
| "TLS protects stored messages too." | Channel ends before storage or processing | Add corresponding storage and content requirements |
| "Validly signed message may execute." | Signature grants no rights on arbitrary objects | Check audience, state, and business rules |
| "DLQ is just error data." | Can still hold full sensitive payloads | Preserve classification, permissions, and retention |
| "Publish ACK means task is done." | May only mean broker accepted it | Distinguish milestone outcomes |
| "Retry is safe because of TLS." | Redelivery can create duplicate effects | Deduplication and consumer guards |
| "Restore queue and replay all messages." | Permissions and real effects may have changed | Reconcile before reopening processing |

## 15. Practice exercise

A system has a producer sending document-processing requests, a multi-tenant shared broker, and workers consuming messages. The primary endpoint has channel protection, while the standby endpoint has not been verified. Producer and worker share credentials. The DLQ is readable by all operators, and consumers trust tenant IDs and reply destinations in payloads.

Complete the following:

1. Inventory hops, principals, endpoints, and protection termination points.
2. List at least six risk scenarios covering eavesdropping, impersonation, privilege escalation, replay, and operational leakage.
3. Design an authorization matrix for publish, consume, DLQ/redrive, and administration.
4. Write six requirements with ID, scope, pass criteria, owner, and acceptance evidence.
5. Specify rotation and revocation deadlines for open connections.
6. Design tests for wrong server identity, failover, cross-tenant principals, and duplicate messages.
7. Explain when payload protection beyond hop-by-hop TLS is required.
8. Propose controls for reply destinations and business authorization at consumers.
9. List pre-reprocessing checks after a restore.

A strong solution must prove each hop and principal carries the right protection, without confusing delivery guarantees with business execution authority.

## 16. Requirements acceptance checklist

- Is there an inventory of hops, endpoints, discovery, and protection termination points?
- Do all hops in scope use approved protection profiles?
- Do clients verify trust, validity, and expected target identity?
- Does failover avoid plaintext or skipped verification?
- Do producers, consumers, and admins have task-scoped principals and permissions?
- Are tenant/routing values verified outside self-declared claims?
- Does revocation have a deadline covering existing sessions?
- Does rotation test transitions and old-credential removal?
- Is the scope of content protection beyond TLS termination stated clearly?
- Do consumers check schema, audience, state, and business permissions?
- Do replay, retry, revisions, and markers preserve invariants across restarts?
- Do DLQs, redrive, and request–reply preserve classification and permissions?
- Do audits distinguish connection, publish, delivery, and business commit?
- Do logs/traces avoid leaking secrets and payloads outside policy?
- Do restores/migrations re-verify trust, ACLs, and side effects before reopening processing?

Secure message transport meets security objectives when every hop has verified endpoints, every principal accesses only granted resources, and content plus business effects remain verified through retries, operations, and recovery.
