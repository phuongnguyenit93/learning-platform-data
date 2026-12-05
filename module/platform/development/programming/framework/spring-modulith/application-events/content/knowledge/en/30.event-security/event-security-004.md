# Consume Authorization

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable Spring Modulith modules to communicate through business occurrences, reducing direct coupling and protecting business boundaries. When a component receives and processes an event, the system must determine whether that component is permitted to read the topic, register a listener, or access the data referenced by the event. **Consume authorization** restricts consumers by identity, event type, data scope, and permitted business actions.

Authorization must be placed at the right boundaries. Internal Spring application events are dispatched within the same application context; a Kafka consumer reads messages from a broker over a connection with its own identity and permissions. Spring Modulith helps enforce module structure and dependency contracts, but a listener registering for an event is not itself an ACL mechanism. When events traverse a broker, permissions must be enforced at the broker and verified again at the application layer before performing business operations.

## 1. Identifying Who May Consume Events

Before configuring permissions, identify who the consumer is and what data the event contains. A consumer can be a listener inside a module, a standalone service, or an integration application reading a Kafka topic.

| Consumer Type | Identity to Establish | Primary Control Boundary |
| --- | --- | --- |
| Internal Spring Modulith listener | Running module/application and listener component | Module boundaries, exposed APIs, and business permission checks inside handlers |
| Kafka consumer service | Workload service principal or certificate | Kafka broker ACLs and application-level authorization |
| Multi-tenant consumer | Service identity with verified tenant context | Tenant-level permissions and per-resource access rights |
| Operations/analytics consumer | Authorized workload or user identity | Permitted topics, viewable fields, and retention policies |

Do not grant permissions solely based on a listener class name, pod name, or a client-supplied group ID. Authenticate identity through trusted mechanisms such as SASL/SCRAM, OAuth, or mTLS at the broker, then map that identity to explicit permissions.

## 2. Distinguishing Authentication and Authorization

Authentication verifies who the consumer is. Authorization determines what that consumer may do. The two steps complement each other:

- Authentication: Kafka authenticates the service using SASL/SCRAM, OAuth, or TLS client certificates.
- Authorization: the broker verifies whether the principal has permission to read the topic and join the consumer group.
- Application authorization: the handler checks whether the event is permitted to be processed in the current business context.
- Data authorization: queries and mutations access only the tenants, accounts, or resources the consumer is authorized to handle.

A successfully authenticated Kafka connection does not mean the principal can read every topic. Likewise, having permission to read a topic does not mean every event in that topic is allowed to mutate every piece of business data.

## 3. Authorization for Internal Application Events

For Spring application events within the same process, `ApplicationEventPublisher` dispatches events to matching listeners registered in the application context. The standard dispatch mechanism has no per-listener or per-event-type ACL. If two compatible listeners register for an event, both can be invoked according to dispatch configuration.

Therefore, design permissions across these layers:

1. **Module boundary:** expose only the event contracts and APIs that other modules are allowed to use.
2. **Deployment boundary:** package and instantiate only the listeners belonging to the application responsible for receiving the event.
3. **Business authorization:** handlers verify preconditions and access rights before reading or mutating data.
4. **Data authorization:** repositories/queries always scope by tenant, owner, or resource boundary.

For example, the Order module publishes `OrderConfirmed`. Inventory's listener can reserve stock; Notification's listener can send a notification. The fact that Inventory receives the event does not allow it to read full customer profiles or access Customer's internal repositories. It should only use data in the event and APIs exposed for that use case.

Spring Modulith helps define and verify module structure, yet module boundaries do not replace authorization. If all modules run in the same process with the same database credentials, a bug or improper repository call could still bypass architectural intent. When stronger security boundaries are required, consider separating workloads or data into distinct security boundaries.

## 4. Consume Authorization at the Kafka Broker

With Kafka, the broker can enforce which principals are allowed to read which topics and join which consumer groups. The principle is least privilege per logical subscriber:

- Grant `READ` permission on the topic to consume.
- Grant `READ` permission on the corresponding consumer group so the consumer can join the group and commit offsets per broker mechanics.
- Grant `DESCRIBE` on topics or groups only when actually required by client operations and broker configuration.
- Never grant `WRITE` or `CREATE` to a read-only consumer.
- Do not share a single principal across services with different data scopes when independent auditing and revocation are needed.

For instance, the Inventory service reads `orders.events` using group `inventory-service`; Analytics reads the same topic using group `analytics-projection`. Both services should have distinct principals and ACLs. Inventory does not need read access to `payments.private.events` if its use case does not require it.

Illustrative ACL command with Kafka CLI:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka.example.internal:9093 \
  --add \
  --allow-principal "User:inventory-service" \
  --operation READ \
  --topic orders.events \
  --group inventory-service
~~~

This is an example ACL configuration; exact syntax and principal management depend on the Kafka version, authorizer, and deployment environment. Verify effective ACLs after applying them, including permissions inherited from wildcards or broader permission groups.

Never grant `ALL` to a consumer just to avoid permission errors. Broad privileges can allow a service to read out-of-scope data, write to topics, alter configurations, or run administrative actions the workload does not need.

## 5. Consumer Groups Are Part of Authorization

Kafka governs both topic read permissions and consumer group usage permissions. A group ID is not proof of authentication; a client can declare any group ID in configuration. The broker must verify that the principal is allowed to use that group.

For example:

| Principal | Topic READ | Group READ | Expected Outcome |
| --- | --- | --- | --- |
| User:inventory-service | orders.events | inventory-service | Allowed to read topic for the Inventory subscriber. |
| User:analytics-service | orders.events | analytics-projection | Allowed to read the same topic as an independent subscriber. |
| User:inventory-service | payments.private.events | inventory-service | Denied if not granted permission on the topic. |
| User:unknown-service | orders.events | inventory-service | Denied if the principal lacks topic/group permissions. |

When multiple instances of the same Inventory service run concurrently, they share the same granted principal and group ID. Do not generate a new group ID per pod if the goal is load-sharing within one subscriber; doing so creates independent subscribers and causes duplicate application-level event processing.

When changing a group ID, grant permissions for the new group before rollout. When revoking an old group, verify no legitimate instances still use it. Avoid broad group wildcards when each workload needs an isolated consumption scope.

## 6. Configuring Kafka Identity in Spring

Spring Boot/Spring Kafka configures connections and listeners; actual authentication/authorization is enforced by the Kafka client and broker. Illustrative example using SASL/SCRAM over TLS:

~~~yaml
spring:
  kafka:
    bootstrap-servers: kafka.example.internal:9093
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: org.apache.kafka.common.security.scram.ScramLoginModule required username="inventory-service" password="INJECT_FROM_SECRET_MANAGER";
    consumer:
      group-id: inventory-service
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
~~~

This example illustrates configuration structure only. Secrets must be supplied via a secret manager or environment security mechanism; never commit passwords to repositories, log JAAS configs containing secrets, or put secrets into event headers. Serializer/deserializer configuration must constrain type mappings and trusted packages according to the consumer contract.

The listener declares the topic and group:

~~~java
@Component
class OrderEventsConsumer {

    @KafkaListener(
        topics = "orders.events",
        groupId = "inventory-service"
    )
    void on(OrderConfirmedPayload event) {
        // Verify context and business permissions before processing.
    }
}
~~~

The `KafkaListener` annotation identifies the destination and group; it does not automatically create ACLs on the broker. The Kafka client's principal must be granted permissions at the broker. If configuring the group ID in the annotation, ensure ACLs match that value and avoid unintended overrides of group ID in consumer properties.

## 7. Checking Business Permissions Inside Handlers

Broker ACLs restrict which topics a service can read, but cannot replace business rules. A schema-valid event may still not be permitted to mutate a specific account, tenant, or order.

For example, a handler processes only events belonging to tenants the service is permitted to serve:

~~~java
@Component
@RequiredArgsConstructor
class TenantOrderListener {

    private final TenantAccessPolicy accessPolicy;
    private final OrderProjectionService projections;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        accessPolicy.requireAllowedTenant(event.tenantId());
        projections.apply(event);
    }
}
~~~

`TenantAccessPolicy` is an application-implemented authorization component. In multi-tenant systems, do not check `tenantId` once in the listener and then execute unscoped queries. Read/write operations must continue binding `tenantId` or ownership inside queries and transactions to prevent IDOR or cross-tenant access bugs.

If a consumer processes events under a service identity, verify the service's permissions for the operation type and data. Never assume the user who triggered the event is still signed in or that a user token can be safely used when an event is processed asynchronously minutes later.

## 8. Security Context in Asynchronous Processing

With `ApplicationModuleListener` or asynchronous listeners, the handler can execute on another thread after the publisher's transaction has committed. The initial request's `SecurityContext` does not automatically become a trusted identity for the listener.

Do not rely on `SecurityContextHolder` to infer the current user in asynchronous listeners. If business logic needs to know who initiated an action, the event can carry `actorId` or `initiatedBy` as audit data. That value aids traceability, but it is not a credential and grants no permissions by itself.

For authorization, explicitly choose one of two models:

- **Service authorization:** the listener performs work under a service identity's privileges and checks the service's permissions against target resources.
- **Delegated authorization:** if business logic genuinely requires preserving user privileges, use a time-bound, verifiable delegation mechanism such as token exchange or narrow-scoped capabilities; never pass long-lived access tokens in event payloads.

Never transmit an entire `SecurityContext`, session cookie, or bearer token in events. These items can be persisted in the publication store, broker, dead-letter topics, logs, or message copies, increasing credential-exposure risk.

## 9. Authorization by Event Type and Sensitive Data

Not every consumer needs every event. Separating topics or event contracts by data scope makes ACLs clearer. For instance, `orders.events` carries shareable order statuses; `payments.private.events` carries payment data restricted to Payment and Accounting.

Design principles:

- Put only fields consumers genuinely need into a topic.
- Never publish full card numbers, CVV, access tokens, or authentication secrets.
- Use separate event DTOs for public and internal consumers when data sensitivity differs.
- Choose topic names and event types that clearly reflect data scope.
- Grant ACLs per specific topic; avoid granting read access across an entire namespace unnecessarily.
- Validate schemas and event types before invoking business handlers.

A shared topic can be convenient for fan-out, yet if it mixes events of different sensitivity levels, `READ` permission on that topic lets consumers read every record in the topic. When record-level authorization is unavailable at the broker, split topics along security boundaries or design payloads to contain only data all subscribers are permitted to receive.

## 10. Never Trust Self-Declared Producer Metadata

Fields such as `tenantId`, `actorId`, `role`, `scope`, or a header like `authorized=true` can be written into payloads/headers by a producer. Consumers must not treat them as proof of authorization simply because they are present in the message.

Verify:

- Was the producer principal authenticated by the broker and authorized to write to the topic?
- Was the event created by a trusted source conforming to the contract?
- Do the tenant and business key match data the consumer is permitted to access?
- Is `actorId` strictly for auditing, or backed by a signed/validated delegated authorization mechanism?
- Could the payload have been tampered with or replayed from an untrusted source?

If proving event provenance across multiple systems is required, use digital signatures or integrity mechanisms suited to the architecture. Signatures detect tampering and authenticate origin against trusted keys; they still do not replace checking whether the consumer is authorized to act on specific resources.

## 11. Permission Revocation and Principal Lifecycle Management

Consume permissions must be managed across the service lifecycle:

1. Create a dedicated principal per workload.
2. Grant least-privilege ACLs on required topics and groups.
3. Deploy the consumer and verify connectivity/assignments.
4. Monitor authorization failures and denied access attempts.
5. When changing topics or groups, grant new permissions before migrating the workload in a controlled manner.
6. When retiring a service, revoke unused ACLs, credentials, and certificates.

For rotatable credentials, support a brief overlap period so rollouts do not disrupt consumers. Once all instances use the new credential, revoke the old one. Never share one password across multiple services, as that obscures access attribution and complicates selective revocation.

When revoking ACLs, note that running consumers may hold open connections or assignments until the next authentication/authorization check depending on the broker and security mechanism. Verify your Kafka environment's behavior and have procedures to disconnect/restart clients when needed so revocations take effect as expected.

## 12. Testing Authorization

Authorization tests must cover both allowed and denied cases. Simply testing that a consumer can read messages does not prove ACLs are least-privilege; verify that a principal cannot read out-of-scope topics or groups.

Cases to test:

| Scenario | What to Verify |
| --- | --- |
| Valid principal, topic granted READ | Consumer subscribes and reads records. |
| Principal lacking topic READ | Broker rejects the consume operation. |
| Principal has topic READ but lacks group READ | Consumer cannot use the restricted group. |
| Consumer requests out-of-ACL topic | Broker denies; no out-of-scope data is returned. |
| Principal with READ only | Cannot write to topics or perform out-of-scope admin operations. |
| Two services with separate groups | Each subscriber reads at its own offset without sharing unneeded privileges. |
| Unauthorized tenant | Handler rejects before reading/writing that tenant's resources. |
| Valid tenant but unauthorized resource | Data authorization prevents resource access. |
| Event with forged role/authorized header | Consumer does not treat that header as proof of permission. |
| Rotated/revoked secret | Consumer uses new credential; old credential is rejected per procedure. |
| Asynchronous listener | Authorization does not rely on a lost request `SecurityContext` or another thread. |

Include integration tests against a broker with real security enabled or an equivalent test environment. Unit tests for policy services remain valuable, but they cannot verify broker ACLs, principal mapping, TLS, or consumer group permissions.

## 13. Monitoring and Investigating Authorization Errors

Track authentication and authorization errors separately from deserialization or business errors. Useful signals include:

- Authentication failure count by principal.
- Authorization denied count by topic, group, and operation.
- Consumer groups unable to join or commit offsets due to missing permissions.
- Access attempts against topics outside the allow-list.
- Tenant/resource authorization denials inside handlers.
- Expiring credentials or expiring certificates.
- Changes to ACLs, principals, and group permissions.

Logs should record the broker-authenticated principal, topic, group, operation, and authorization error code. At the application layer, log `eventId`, `eventType`, validated `tenantId`, and policy decision; never log credentials or full sensitive payloads.

When investigating why a consumer fails to read events, check in sequence: authentication mechanism, principal seen by the broker, topic ACLs, group ACLs, topic subscription, group ID, and listener container errors. If the broker permits consumption but the handler rejects a tenant/resource, investigate application policy separately rather than unnecessarily loosening topic ACLs.

## 14. Consume Authorization Checklist

- Each workload has a dedicated principal and reliable authentication mechanism.
- Broker ACLs restrict `READ` to the exact required topics and consumer groups.
- Consumers lack `WRITE`/`CREATE`/`ALTER`/`ALL` unless explicitly required.
- Group IDs are stable per logical subscriber; instances of the same subscriber share a group.
- Topics with sensitive data are separated along security boundaries or payloads are minimized.
- Internal Spring application events are correctly understood as in-context dispatches without default per-listener ACLs.
- Module boundaries and public event contracts are verified, but never mistaken for authorization substitutes.
- Handlers check business permissions and tenant/resource scope before performing side effects.
- Asynchronous `SecurityContext` propagation is never assumed to occur safely automatically.
- Actor/tenant metadata is used only for its defined purpose; self-declared producer roles or authorized headers are never trusted.
- Secrets are managed outside source code with rotation/revocation procedures.
- Integration tests cover allow, deny, group, topic, tenant, and credential-rotation cases.
- Audit logs and dashboards monitor principals, topics, groups, and authorization decisions.

Consume authorization must combine workload identity, broker ACLs, and business permission checks inside consumers. When each service reads only required topics and groups, handlers validate tenant/resource access before processing, and event payloads carry neither credentials nor self-asserted privileges, application-event communication can scale while preserving clear security boundaries.
