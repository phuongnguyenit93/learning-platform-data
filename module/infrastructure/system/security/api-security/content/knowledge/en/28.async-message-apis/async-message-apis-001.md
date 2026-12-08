# Producer Authentication and Authorization

## 1. Why Must Producers Be Authenticated and Authorized?

In an asynchronous system, a producer is the component that creates and sends messages/events to a broker, queue, topic, exchange, or an event-receiving API. A message may be processed milliseconds or hours later, across multiple workers and services. Once a message has been accepted by the broker, consumers typically treat it as input to execute business logic.

If a producer is spoofed or granted overly broad publish permissions, an attacker can forge events, trigger payments or notifications, alter data state, pollute the event stream, or move data from one tenant to another. Because asynchronous processing is decoupled from the initial request, tracing who created a message and why it was accepted is also harder if provenance is not recorded from the start.

Common risks include:

- An unrelated service can publish to a topic containing payment commands or permission changes.
- A client sends arbitrary `producerId`, `tenantId`, or `eventType` fields in the payload and the server trusts those fields.
- A producer is allowed to write to every topic or exchange because it shares a single broker credential.
- The API authenticates the caller but does not check whether that caller is authorized to emit events for the specific object.
- A relay/outbox worker uses overly broad credentials, allowing a bug in one flow to emit messages across multiple domains.
- A consumer assumes that a message arriving from the broker means the producer was granted business authorization.
- A message is schema-valid but spoofs the actor, tenant, or business state.

A sound design must separately answer four questions:

1. Who is calling the API or opening the broker connection?
2. Which message types and which resources is that principal/workload authorized to publish to?
3. Which actor or tenant's action does the message represent, and how is that information verified?
4. To what extent can the consumer verify the origin and integrity of the message?

Authentication establishes identity. Authorization decides what that identity may publish, where, and in what context. Schema validation and business rule checks determine whether the message is valid in terms of data and state. These layers complement one another.

## 2. Distinguishing Caller, Producer Workload, and Business Actor

A publish flow may involve multiple distinct identities:

| Identity | Meaning | Example |
|---|---|---|
| Caller / client principal | The person or application calling the API | User, mobile app, partner client |
| Producer workload | The service or process actually sending the message | order-service, outbox-relay |
| Business actor / subject | The person or entity that the business action represents | User creating an order, merchant, automated system |
| Tenant context | The organization owning the data or business operation | Verified tenant |
| Broker principal | The identity authenticated by the broker for the publish connection | Service account or workload identity |

These identities are not necessarily the same. For example, user Alice calls the create-order API; `order-service` authenticates Alice, verifies Alice has permission to create orders in tenant A, and then the outbox relay uses its own workload identity to publish `OrderCreated`. The business actor remains Alice, the producer workload is `order-service`/relay, and the tenant is A.

Do not collapse all of these into a single `producerId` field. If the consumer needs to know who initiated the action, store the verified actor. If it needs to know which service emitted the message, store the producer workload. If it needs to know which broker principal published it, obtain that from broker audit/connection identity. Never take these values from caller-declared payload fields.

## 3. Two Common Publish Models

### 3.1 Client Calls API, Service Publishes Message

~~~text
Client
  |
  | HTTPS + access token
  v
API Gateway / Application
  |  authenticate caller
  |  authorize action + object + tenant
  |  validate command
  v
Database transaction + Outbox
  |
  v
Outbox Relay (workload identity)
  |  authenticate to broker
  |  authorize publish to approved topic
  v
Message Broker
  |
  v
Consumer
~~~

This model is appropriate when external clients do not need direct access to the broker. The API checks business permissions; the relay is only authorized to publish events created by the application in the outbox. Clients must not be allowed to choose arbitrary broker topics or set producer identity themselves.

### 3.2 Internal Service Publishes Directly to Broker

~~~text
Producer service
  |  workload identity / mTLS / broker credential
  v
Broker authentication
  |
  v
Broker ACL: principal -> topic/exchange + publish
  |
  v
Message Broker
~~~

In this model, the broker authenticates the workload and checks resource access permissions. The application must still perform business authorization before creating the message. A broker ACL proves the service is allowed to publish to a topic; it does not prove the service is authorized to perform every business action contained inside the message.

## 4. Authenticating Callers at the Command-Receiving API

If a producer flow starts from an HTTP API, the API must authenticate the caller using an appropriate mechanism:

- OAuth 2.0 access token with explicit issuer, audience, expiry, and scope.
- OIDC identity for users, combined with session/token verification.
- API key for partner or application identity, with lifecycle, scope, and quota controls.
- mTLS or workload identity for service-to-service communication.
- Webhook/request signature if the integration protocol requires sender verification.

Do not treat an API key or client ID as an end-user identity. A partner client may represent multiple users or organizations; the actor and tenant must be determined according to the integration contract.

For JWTs, verify the signature using trusted keys, as well as issuer, audience, expiration, not-before, and allowed algorithms. Do not blindly select the algorithm from the token, do not trust unverified claims, and do not accept tokens intended for another service.

A scope such as `events:publish` may authorize calling a general publish endpoint. That scope alone is not sufficient to grant permission to emit every event or operate on every object. The API must still check resource and business action permissions.

## 5. Authenticating Producer Workloads with the Broker

The broker needs to know which workload is opening a connection and sending messages. Choose a mechanism based on the broker, environment, and identity management capabilities:

| Mechanism | How It Works | Notes |
|---|---|---|
| mTLS | Broker verifies client certificate and maps certificate identity to a principal | Manage CA, SAN, expiry, rotation, and revocation |
| SASL/SCRAM | Client proves knowledge of a registered secret | Secrets must be stored securely, rotated, and scoped per principal |
| OAuth/OIDC token | Producer sends an access token with audience targeting the broker | Short-lived tokens, secure refresh, and scope/claims verification |
| Cloud workload identity/IAM | Runtime issues a workload identity to the broker or managed messaging service | Attach roles per service account; avoid shared roles |
| Username/password | Broker authenticates credentials | Use only when necessary; never hardcode or share across services |

Do not expose a public broker with anonymous publish enabled unless the use case explicitly requires it. If there is a public endpoint accepting messages, it must have dedicated authentication and quotas; do not infer that a schema-valid message is authorized to be sent.

Producer credentials must be bound to a specific workload, have an owner, and be revocable. Avoid using one shared broker account for all services, because audit logs will not identify the source and a compromise of one service will affect all producers.

## 6. Authorization at the Broker: Resource-Based Publish Permissions

After authentication, the broker must verify which operations the principal is allowed to perform on which resources. Resources may include topics, queues, exchanges, routing keys, namespaces, streams, or subscriptions.

Permissions should be separated:

- Connect/authenticate.
- Publish/write message.
- Consume/read message.
- Create/delete topic, queue, exchange, or subscription.
- Bind/unbind queues or modify routing.
- Configure retention, partitions, policies, or schemas.
- Admin/describe resource.

A typical producer only needs publish/write permission on a specific set of resources. Do not grant consume, delete, create, or admin permissions if the service does not need them. Broker administration permissions should belong to a separate operations team, be audited, and use separate credentials.

Conceptual policy example:

~~~text
principal: service:order-service
allow:
  publish:
    - topic: orders.created.v1
    - topic: orders.cancelled.v1
deny:
  consume: *
  create-topic: *
  delete-topic: *
  admin: *
~~~

This is an illustration independent of Kafka, RabbitMQ, or cloud broker syntax. It must be configured using the platform's actual ACL/IAM mechanisms.

Do not grant publish permissions using broad wildcards such as `events.*` if the service only needs two topics. If using tenant-prefixed topics, verify that the broker supports prefix-based authorization and do not allow producers to choose tenant prefixes outside their scope.

## 7. Publish Permission Does Not Mean Permission to Emit Every Event

A service may be allowed to publish to a topic yet only be permitted to emit certain event types. For example, `order-service` may publish `OrderCreated` and `OrderCancelled`, but must not spoof `PaymentCaptured` or `UserRoleChanged`.

Application-level checks:

- Allowlist event types per producer/service.
- Map business commands to server-generated events.
- Do not accept an arbitrary `eventType` from a client and forward it as-is.
- Define allowed schemas/versions per producer.
- Validate actor, object, tenant, and business state.
- Do not allow producers to choose routing keys or partition keys that could cross isolation boundaries.

Broker ACLs typically restrict resources and do not necessarily inspect event types inside the payload. If multiple event types share a topic, consumers and the schema registry must control event types; the producer service must also restrict the event types it creates.

## 8. Object-Level and Business Authorization Before Publishing

A valid access token and an `events:publish` scope do not prove the caller is authorized to perform a specific action. Before creating a message, the API must verify:

1. The principal is authenticated and still active.
2. The principal has permission to execute the command, such as `orders:create` or `payments:refund`.
3. The object belongs to the appropriate tenant/context.
4. The principal has a relationship or delegated permission on that object.
5. The business state permits the transition.
6. Sensitive fields are computed or retrieved server-side, without trusting caller-supplied values.

For example, a user may have permission to create orders in tenant A but not cancel orders belonging to tenant B. Publishing `OrderCancelled` must happen only after the service loads the order within tenant scope and verifies the user is authorized to cancel it in its current state.

Do not create the event first and hope the consumer will check permissions on behalf of the API. Consumers need their own business protections, but authorization at the producer stops unauthorized messages at the source.

## 9. Do Not Trust `producerId`, `tenantId`, and `actor` in the Payload

A message envelope may contain:

~~~json
{
  "eventId": "evt-01J...",
  "eventType": "OrderCreated",
  "producerId": "order-service",
  "tenantId": "tenant-a",
  "actor": {
    "type": "user",
    "id": "user-42"
  },
  "occurredAt": "2026-11-18T10:00:00Z",
  "data": {
    "orderId": "order-123"
  }
}
~~~

The envelope is a data structure example, not proof of authentication. The producer must construct `producerId` from the workload identity, `tenantId` from the verified tenant context, `actor` from the verified principal/business context, and `occurredAt` from the server clock. Never copy these values from the raw request.

Consumers should not trust `producerId` in the body merely because the broker principal has publish permission. When strong auditing is required, cross-check the broker principal/connection identity against the producer identity in the envelope, or use a message signature backed by the producer's dedicated key.

If a message is relayed across multiple tiers, distinguish the original producer, the current publisher/relay, and the actor. A relay should not overwrite the original producer with itself and lose provenance.

## 10. Tenant Isolation in Producer Authorization

In a multi-tenant system, the tenant context must be verified before publishing:

- Obtain the tenant from verified membership/delegated grants or from a resource loaded within tenant scope.
- Do not trust `tenantId` in the body, query string, or headers without verifying authorization.
- Restrict producers to publishing to tenant-specific topics/partitions according to policy.
- Do not let tenants arbitrarily choose topics, routing keys, or namespaces.
- Attach the tenant context to the outbox row and message envelope from server-side sources.
- Verify the tenant context at the consumer before reading or writing data.
- Enforce per-tenant quotas and rate limits to prevent noisy-neighbor issues.

If using dedicated per-tenant topics, control topic creation and tenant-to-topic mapping on the server. If using shared topics, consumers must enforce tenant filtering and storage isolation; never rely on `tenantId` in the message as the sole condition for data access.

A tenant ID is not a secret. Protection comes from verifying membership and enforcing isolation, not from hiding the tenant string.

## 11. Delegation and Publishing on Behalf of Another Principal

Some systems allow a service to publish on behalf of a user, partner, or another service. This is delegated publishing and must clearly represent:

- Subject: the identity on whose behalf the action is performed.
- Actor: the principal executing or initiating the action.
- Producer: the workload directly sending the message.
- Delegation grant: who granted the permission, with what scope, and for how long.
- Audience: the service/broker/consumer authorized to accept the assertion.

Do not allow clients to send arbitrary `actorId` or `subjectId` values and insert them into events. The service must verify the delegated grant, tenant membership, and action scope. If using token exchange / on-behalf-of flows, the new token must have an appropriate audience, scope, and lifetime; do not forward the user's access token indiscriminately to every service.

Consumers need to distinguish an automated service performing a task from a service acting on behalf of a user. Audit trails should retain both the actor and the producer for investigation.

## 12. Schema Validation and Pre-Publish Message Controls

Authorization does not replace validation. Before publishing:

- Verify the event type is in the allowlist.
- Verify the schema/version is compatible with the topic.
- Limit message size, nesting depth, element count, and field lengths.
- Validate data types, enums, timestamps, and identifiers.
- Reject server-controlled fields that the caller attempts to overwrite.
- Do not include credentials, access tokens, passwords, or unnecessary sensitive data in events.
- Use field allowlists or DTO mapping to prevent mass assignment.
- Verify referenced objects exist and belong to a valid tenant.

A schema registry can enforce compatibility and schema IDs, but a valid schema does not prove the producer is authorized to emit the event. A schema-valid `PaymentCaptured` payload is still unauthorized if the producer is not permitted to emit that event.

If the broker or registry supports subject-level permissions, only grant producers permission to register/write schemas in the required namespaces. Do not allow every producer to modify shared schemas or change compatibility policies.

## 13. End-to-End Message Integrity and Provenance

TLS/mTLS protects the channel between producer and broker. Broker authentication/ACLs control who can publish. However, if a message passes through relays, mirrors, export/import pipelines, or multiple brokers, consumers may need message-level proof of origin.

When required by the threat model, envelopes can be signed:

- Canonical serialization is clearly defined.
- The signature covers event ID, event type, producer identity, tenant, timestamp, and payload hash.
- Key ID allows selecting the correct public key.
- Consumers verify the signature and key status.
- Key rotation includes an overlap window and revocation support.
- Signature version is explicitly recorded to support migration.

Do not design custom signature algorithms or canonicalization schemes. Use vetted standards/libraries and avoid signing one representation while the consumer interprets a different representation.

Message signatures do not replace broker ACLs. A mis-authorized producer can still sign a forged message with its own valid key. A signature primarily proves that the message was not modified and was created by the holder of the corresponding key.

## 14. Replay, Duplicates, and Idempotency

A valid message may be resent due to retries, redelivery, replay, or credential abuse. Authentication alone does not prevent replay.

Producers should:

- Assign a unique and stable event ID to a logical event.
- Use an idempotency key for commands/APIs that clients may retry.
- Avoid generating a new event on each retry of the same command if business logic requires a single outcome.
- Record domain-appropriate timestamps/sequences/versions.
- Use the transactional outbox pattern to avoid committing to the database without publishing, or publishing before a transaction rolls back.

Consumers need idempotent handling or deduplication by event ID/aggregate version. A timestamp alone is insufficient against replay because messages can be replayed within the validity window or node clocks may drift.

If signatures include a timestamp/nonce, verify the replay window and persist nonce/idempotency state according to policy. Do not confuse broker exactly-once semantics with authorization or a guarantee that a business side effect happens only once across all systems outside the broker.

## 15. Transactional Outbox and Relay Identity

For APIs that update a database and then publish an event, dual writes can cause inconsistencies:

- The database commits, but broker publishing fails.
- Broker publishing succeeds, but the database transaction rolls back.

Transactional outbox writes the business change and the event record within the same database transaction. A relay reads the outbox and publishes to the broker.

Permissions should be separated:

| Component | Required Permissions |
|---|---|
| API/application | Authenticate caller, authorize command, write business data and outbox |
| Outbox relay | Read/claim required outbox rows, publish to approved topics |
| Broker | Authenticate relay and enforce write ACLs |
| Consumer | Consume only granted topics/subscriptions |
| Schema registry | Producer only reads or registers schemas in allowed namespaces |

The relay does not need permission to update arbitrary business tables or broker admin permissions. If a relay is shared across multiple domains, consider separating identities or policies per topic/domain to reduce blast radius.

The outbox row must contain tenant, event type, and producer context created within the transaction from verified data. Do not allow callers to write directly to the outbox table or specify arbitrary topics.

## 16. Producer Authorization Across Broker Types

ACL names and semantics vary by platform. Map permissions to actual resources and operations:

| Broker Model | Resources/Operations to Consider |
|---|---|
| Kafka-like log broker | Principal, cluster, topic, WRITE/READ/CREATE/DESCRIBE, transactional ID, consumer group |
| RabbitMQ-like broker | User, vhost, exchange write, queue read, configure, routing/binding permissions |
| Cloud pub/sub | Project/namespace, topic publish, subscription consume, service account/IAM role |
| AMQP/message service | Namespace, entity/topic/queue, send/listen/manage |

Do not copy a policy between different brokers simply because both call a resource a "topic." For example, permission to publish to an exchange may differ from permission to send to a queue; routing keys and bindings can affect message routing.

Set granular permissions:

- Producers only publish to designated topics/exchanges.
- Do not grant consume if the producer does not need to read.
- Do not grant create/delete/configure to runtime producers.
- Restrict transactional IDs or producer identities if supported by the broker.
- Keep consumer group permissions on consumer roles rather than bundling them with producers.
- Separate schema registry permissions from publish permissions where the platform allows.

## 17. Java Example: Checking Permissions Before Creating an Event

Pseudo-code example:

~~~java
public OrderResponse createOrder(
    Principal principal,
    TenantId requestedTenant,
    CreateOrderRequest request
) {
    TenantContext tenant = tenantAccess.requireMembership(
        principal,
        requestedTenant
    );

    policy.require(principal, "orders:create", tenant);

    Customer customer = customerRepository
        .findByIdAndTenantId(request.customerId(), tenant.id())
        .orElseThrow(NotFoundException::new);

    orderPolicy.requireCanCreateFor(principal, customer);
    orderPolicy.validateItems(request.items(), tenant);

    return transactionTemplate.execute(status -> {
        Order order = orderRepository.save(
            Order.create(tenant.id(), customer.id(), request.items())
        );

        OutboxEvent event = OutboxEvent.create(
            eventIdGenerator.next(),
            "OrderCreated",
            tenant.id(),
            principal.subjectId(),
            order.id(),
            "order-service"
        );

        outboxRepository.save(event);
        return mapper.toResponse(order);
    });
}
~~~

This example illustrates the flow; actual repository/policy APIs depend on the framework. Key takeaways:

- `requestedTenant` is only the tenant selected by the user; membership is verified.
- The customer is loaded within the tenant scope.
- Business permissions are checked before creating the event.
- Event type, producer, and actor are assigned by the server.
- The outbox row is written in the same transaction as the business change.
- The relay uses its own identity to publish.

Never build messages from raw request DTOs and forward the raw payload directly to the broker.

## 18. Producer Authorization Policy Example

A policy registry can describe permissions across multiple layers:

~~~yaml
producer:
  workload: order-service
  brokerPrincipal: svc-order-publisher
  allowedResources:
    - topic: orders.created.v1
      operations: [publish]
    - topic: orders.cancelled.v1
      operations: [publish]
  allowedEventTypes:
    - OrderCreated
    - OrderCancelled
  allowedTenantScope: verified-request-context
  maxMessageBytes: 262144
  credentialAudience: messaging-broker
~~~

This is an illustrative policy structure, not a standard broker schema. It must be implemented using appropriate ACL/IAM rules and application policies.

Policies must be reviewed like code: with owners, versions, approvals, deny-by-default tests, and change audits. Avoid namespace-wide wildcard permissions just to get a new service running quickly.

## 19. Handling Authentication and Authorization Errors

Distinguish errors at the API and the broker:

| Scenario | Handling |
|---|---|
| Caller lacks credentials or has an invalid token | API returns 401 according to contract |
| Caller is valid but lacks command/object permission | API returns 403 or 404 per resource-hiding policy |
| Invalid tenant membership | Reject before writing business changes or outbox rows |
| Producer workload fails broker authentication | Relay logs operational error, retries with limits, and alerts |
| Broker authenticates successfully but ACL denies topic | Do not retry indefinitely; report misconfiguration/permission error |
| Invalid schema or event type | Reject before publishing or quarantine according to policy |
| Broker temporarily unavailable | Retry with backoff via outbox; do not report publish success before broker confirmation |

Never return credentials, detailed ACL rules, internal topic names, or broker endpoints in error responses to callers. The API may return an operation ID if the command has been durably accepted, but it must clearly distinguish a committed command from a broker-published event.

## 20. Auditing and Observing Producers

Auditing must answer who initiated the command, which service published it, which message was sent, which tenant was involved, and which policy was applied.

Recommended fields:

- Request/correlation ID.
- Verified principal subject/client ID.
- Producer workload identity and broker principal.
- Verified tenant context.
- Event ID, event type, schema version, and topic/resource.
- Object/aggregate ID in an appropriate format.
- Authorization decision and policy version.
- Publish attempts, broker acknowledgement, retry count, and final outcome.
- Actor/delegation context if the message was emitted on behalf of another user or service.

Do not log access tokens, API keys, passwords, private keys, or full sensitive payloads. If forensic payloads are needed, use separate storage/audit systems with encryption, access controls, and explicit retention.

Monitor for:

- Unknown principals or new producers connecting to the broker.
- Producers publishing to topics outside their allowlist.
- Spikes in ACL denials or unusual permission changes.
- Event types or tenants mismatching the producer policy.
- Publish rate or byte volume exceeding quotas.
- Message signature or schema validation failures.
- Sudden spikes in outbox backlog, retries, and dead-letter queues.
- A single producer emitting many events for out-of-scope objects or tenants.

## 21. Testing Producer Authentication and Authorization

Testing must cover the API boundary, broker ACLs, and consumer behavior:

| Test | Scenario | Expected Result |
|---|---|---|
| Missing credential | Call API without token or open anonymous broker connection | Rejected |
| Invalid token | Invalid signature, issuer, audience, or expiry | Rejected |
| Wrong workload identity | Service A uses Service B's credentials | Authentication fails or policy rejects |
| Topic boundary | Producer publishes to a topic outside allowlist | Broker rejects |
| Wildcard privilege | Producer attempts create/delete/admin | Rejected |
| Event type spoofing | Producer/API client sets unauthorized `eventType` | API does not create event or consumer rejects |
| Producer ID spoofing | Payload declares a different producer | Producer identity taken from workload, not payload |
| Tenant spoofing | Payload/header selects a tenant without membership | Outbox/publish does not occur |
| Object authorization | Caller has scope but lacks object permission | Rejected before side effects |
| State transition | Publish event for object in invalid state | Business policy rejects |
| Schema mismatch | Invalid field, size, or version | Rejected or quarantined |
| Delegation | Actor/subject outside grant or expired grant | Rejected |
| Credential rotation | Rotate key/certificate/token | Producer transitions without unplanned downtime |
| Revocation | Revoke producer principal | New connections/publishes blocked within expected window |
| Relay identity | Relay attempts to publish to another domain's topic | ACL rejects |
| Replay/duplicate | Retry same command/event ID | Does not produce duplicate business side effects |
| Outbox failure | DB commit/broker publish fails at different points | Logical events neither lost nor duplicated |
| Direct broker access | External client attempts to connect to broker | Network/auth policy blocks |

### 21.1 Negative Permission Testing

Do not only test that a valid producer can publish successfully. For every granted permission, test adjacent ungranted permissions: other topics, consume, create, delete, configure, admin, and other tenants. This is how wildcard ACLs or excessive roles are caught.

### 21.2 Rotation and Outage Testing

Simulate expired certificates/tokens, revoked secrets, unavailable brokers, and unavailable schema registries. Verify that the producer refreshes credentials safely, does not log secrets, retries with backoff, does not mark publish as successful before acknowledgement, and can recover from the outbox.

## 22. Common Design Mistakes

1. **Authenticating only the API caller:** forgetting to authenticate the workload actually connecting to the broker.
2. **Relying solely on broker ACLs:** a producer can publish events violating business rules even when allowed to write to the topic.
3. **One shared credential:** impossible to identify the source service and the blast radius is too large.
4. **Wildcard publish permissions:** services can spoof events from other domains.
5. **Trusting `producerId`/`tenantId` in the payload:** enables spoofing.
6. **Overly broad publish scopes:** a generic scope is used in place of object-level authorization.
7. **Letting clients choose topics/routing keys:** clients control message routing.
8. **Not separating producer and consumer roles:** a single credential both writes and reads unnecessary data.
9. **Giving the relay admin permissions:** compromising the relay affects the entire broker.
10. **Not checking tenant/object/state before writing to the outbox:** unauthorized events are already created.
11. **Treating a valid schema as a trusted message:** bypasses authentication/provenance.
12. **Treating exactly-once as replay/business-duplicate protection:** side effects outside the broker can still repeat.
13. **Credentials without rotation/revocation:** leaked secrets cannot be invalidated quickly.
14. **Not auditing the broker principal:** hard to investigate who published a message.

## 23. Producer Security Design Process

For each producer:

1. Identify the caller, producer workload, business actor, tenant, and broker principal.
2. Choose appropriate authentication for API callers and broker connections.
3. Create dedicated identities per service/relay; avoid shared credentials.
4. Grant broker ACLs strictly for the required topics/resources and operations.
5. Enforce application permissions by event type, command, object, tenant, and state transition.
6. Verify delegated actors/subjects when publishing on behalf of another principal.
7. Build the event envelope from server-side context; never trust identity fields in the payload.
8. Validate schema, version, event type, size, data classification, and routing.
9. Use an outbox when atomicity between business transactions and publishing is needed.
10. Design idempotency, event IDs, replay handling, and retry budgets.
11. Manage short-lived credentials, rotation, revocation, and secret storage.
12. Protect end-to-end provenance/integrity if required by the threat model.
13. Audit producer identity, broker principal, tenant, event, and policy decisions.
14. Test both allowed and denied permissions, including outages and rotation.
15. Review ACLs and producer inventories periodically when services or topics change.

## 24. Review Checklist

- [ ] Caller, producer workload, business actor, tenant, and broker principal are clearly distinguished.
- [ ] API callers are authenticated using appropriate tokens, sessions, API keys, or mTLS.
- [ ] Producer workloads have dedicated identities; no shared credentials across multiple services.
- [ ] Broker authentication is enabled; anonymous publish is disabled unless explicitly designed for.
- [ ] Broker ACLs grant publish only to required resources/topics/exchanges.
- [ ] Producers do not have consume, create, delete, or admin permissions unless required.
- [ ] Application checks command, event type, object, tenant, and business state.
- [ ] Producer ID, actor, tenant, and timestamp in the envelope are constructed from server-side context.
- [ ] Clients cannot arbitrarily choose topics, routing keys, or partitions beyond policy.
- [ ] Schema/version/size and data minimization are checked before publishing.
- [ ] Delegated publishing has explicit actor, subject, grant, audience, and expiry.
- [ ] Relays/outboxes use dedicated identities and ACLs without admin permissions.
- [ ] Event ID/idempotency and retries handle duplicates/replays according to business rules.
- [ ] Credentials have secure storage, rotation, and revocation.
- [ ] Message signatures are used when provenance/integrity is needed and follow vetted standards.
- [ ] Audits link request, principal, workload, broker principal, tenant, and event ID.
- [ ] Negative tests exist for other topics, other tenants, spoofed event types, and admin permissions.
- [ ] Tests cover rotation, revocation, broker outage, outbox recovery, and direct broker access.

Producer security must be enforced at both the API/application and the broker. The API verifies the caller and business permissions on objects/tenants; the broker verifies the workload and publish permissions on topics/resources; the envelope preserves provenance built from trusted sources; and the relay operates with its own identity and least privilege. When these layers are consistent, asynchronous messages remain traceable and can only be created by authorized producers in the proper business context.
