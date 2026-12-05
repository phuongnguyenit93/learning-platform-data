# Publish Authorization

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow a module to publish business facts so other modules can react without directly depending on each other's implementations. However, being able to call `publishEvent` does not mean being authorized to publish every event. A secure application must determine who may request a business action, which module owns the emitted fact, which process may send messages to the broker, and which destinations may receive them.

Publish authorization must be enforced at the right boundaries. User or caller permissions are checked before executing a command; event ownership is preserved in the module architecture; publisher service identities are scoped when sending to the broker; and broker ACLs control which producer can write to which destination. These layers complement one another and do not replace one another.

## 1. Distinguishing Authentication and Authorization

**Authentication** answers who the caller is. **Authorization** decides whether that caller is allowed to perform a specific action on a specific resource.

For example, a signed-in employee may be authenticated successfully yet lack permission to confirm every order. Authorization may depend on:

- Granted authorities or roles.
- Whether the user belongs to the tenant that owns the order.
- Whether the user is the order owner or a member of the order-processing team.
- Whether the order's current state allows confirmation.
- Whether the action falls within the assigned business scope and limits.

Do not use a generic role like `USER` to allow publishing all events. Permissions should be tied to business actions and resource scopes. For example, `order:confirm` may authorize requesting order confirmation; it does not automatically grant permission to emit `PaymentCaptured` or `InvoiceIssued`.

Business permissions must also be distinguished from technical broker permissions. A user may be permitted to confirm an order via the API without needing RabbitMQ or Kafka credentials. The application verifies the user's permissions and then uses a separate service identity to publish the message.

## 2. Defining Who Is Authorized to Publish Each Event Type

Every event should have a single owning module and a clear emission condition. The owning module holds the data and domain rules that determine whether that fact actually occurred.

For example:

| Event | Owning Module | Publishing Condition |
|---|---|---|
| OrderConfirmed | Orders | The order transitions to a valid confirmed state |
| PaymentCaptured | Payments | The payment provider confirms funds were captured |
| InventoryReserved | Inventory | The reservation was successfully recorded |
| InvoiceIssued | Invoicing | The invoice was issued according to domain rules |
| ShipmentDispatched | Shipping | The shipment was handed over to the carrier |

Other modules may issue commands or request the owning module to perform an action, but they should not fabricate events declaring facts governed by another module.

Spring Modulith helps organize module boundaries and verify architectural dependency rules. Module boundaries clarify where event ownership lives and which APIs may be called. However, module boundaries are not automatically a runtime authorization mechanism for individual users or individual `ApplicationEventPublisher` invocations. Applications still need permission checks in application services and broker protection at the transport layer.

## 3. Checking Permissions Before Publishing Application Events

Caller permissions should be checked in the application service handling the command. When permission is denied, the domain operation must not execute and the corresponding event must not be published.

Example using Spring Security method security:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

The application service checks order-confirmation permission before mutating state and publishing the event:

~~~java
@Service
class ConfirmOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    ConfirmOrderService(
        OrderRepository orders,
        ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @PreAuthorize("@orderAuthorization.canConfirm(authentication, #orderId)")
    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);

        order.confirm();

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            order.id(),
            order.version()
        ));
    }
}
~~~

`OrderAuthorization` is an application policy bean that checks both action permissions and resource access scope. For instance, the policy can verify that the user holds the `order:confirm` authority and that the order belongs to a tenant the user is permitted to act on.

Do not check roles only at the controller and assume every caller enters through that controller. An application service might be invoked from a REST endpoint, scheduler, message listener, or another module. Placing authorization at the command-handling boundary ensures every call path passes through the same policy.

Note that `@PreAuthorize` works via Spring proxies. Internal self-invocation calls can bypass the proxy and skip method security. Internal call paths must be designed to go through a proxied bean or perform an explicit policy check.

## 4. Distinguishing Caller Permissions from Domain Rules

Authorization determines who is allowed to request an action. Domain invariants determine whether that action is valid given the current business state. Both must be checked.

For example, an employee may have the `order:confirm` permission, yet the order has already been cancelled. The user is permitted to perform the action in general, but that specific order is no longer eligible for confirmation.

An appropriate workflow:

1. Authenticate the caller and resolve tenant/identity.
2. Check authorities and resource permissions.
3. Load the aggregate from the owning module.
4. Execute the domain method to validate state and invariants.
5. Persist changes within the transaction.
6. Publish the application event expressing the resulting fact.

Do not publish the event before the domain accepts the state transition. For example, do not publish `OrderConfirmed` merely because the caller is authorized to request confirmation; publish it only after `order.confirm()` succeeds and changes are committed under the configured transaction model.

## 5. Never Let Callers Choose Which Event Type to Publish

A dangerous API accepts an event name, class, or routing destination from a request and passes it straight to the publisher:

~~~java
// Do not use caller data to arbitrarily select an event class or destination.
publisher.publish(request.eventType(), request.payload());
~~~

If callers can arbitrarily choose `eventType`, destination, or routing key, they can forge facts belonging to another module, emit unauthorized events, or send data to unintended consumers.

Instead:

- The API accepts a specific business command schema, such as `ConfirmOrderRequest`.
- The application service decides which event to publish after handling the command.
- Event types are mapped from controlled code, never taken directly from input.
- Destinations and routing keys are configured via an allow-list.
- Payloads are constructed from verified domain data.
- Callers must never supply arbitrary Java class names, exchanges, topics, or queues.

If a system requires a shared publisher facade, the facade should accept registered event types and verify allowed modules/destinations. Even then, a facade does not replace command-level authorization and domain ownership.

## 6. Service Identity Publish Permissions

When externalizing events, the application connects to the broker using a service identity credential. This credential represents the workload or publisher, not the logged-in end user.

Assign separate identities per application or publisher group sharing the same responsibility. For example:

- The Orders publisher only has write access to the exchange/topic for order events.
- The Payments publisher only has write access for payment events.
- The Inventory consumer only has read access to the queue for Inventory.
- A service manages topology only when it genuinely needs configure permissions.

Do not use a single shared broker account with full privileges for all services. When a credential is compromised, the blast radius must be confined to the exact destinations that workload needs to use.

Service identities must be managed as workload identities:

- Store credentials in a secret manager or secret management platform.
- Use TLS for network connections to the broker.
- Rotate credentials through a controlled process.
- Revoke permissions or credentials when a service is decommissioned.
- Never write usernames/passwords, tokens, or private keys into event payloads or logs.
- Separate credentials across development, staging, and production environments.

If using workload identity, client certificates, or service-to-service authentication mechanisms, clearly define how that identity maps to publish permissions on the broker.

## 7. Restricting Permissions in RabbitMQ and Kafka

The broker is the enforcement layer for published messages. An application may validate caller permissions properly yet still rely on the broker to reject a misconfigured publisher or unauthorized credential use.

### RabbitMQ

RabbitMQ manages permissions per virtual host using configure, write, and read permissions. A publisher typically only needs write permission on permitted exchanges. It does not need configure permission to create/delete exchanges or queues, nor read permission on queues if it only sends messages.

Recommendations:

- Separate virtual hosts by environment or trust boundary where appropriate.
- Grant write permission only on specific exchanges for publishers.
- Restrict configure permission to topology management components.
- Grant read permission only on specific queues for consumers.
- Use topic permissions or appropriate routing controls when routing keys must be restricted.
- Test effective permissions using each service's actual credentials.

Do not grant broad permissions across an entire virtual host just so one publisher can send one event type.

### Apache Kafka

In Kafka, ACLs can restrict which principals are allowed to write to specific topics. A producer needs Write permission on the topic, plus additional permissions only when enabled features or configurations require them.

Recommendations:

- Use a dedicated principal per producer.
- Grant Write only on topics the producer owns.
- Grant Read only to appropriate consumer groups/topics.
- Restrict Create topic and Alter topic permissions to operational accounts.
- Use TLS/SASL or workload authentication mechanisms suited to the cluster.
- Never allow a producer to write to every topic simply because it shares the cluster.

Exact permission names and ACL configurations depend on the broker version, security plugins, and deployment model. Verify the effective policy directly on the cluster.

## 8. Tenant Authorization and Event Data

In multi-tenant systems, publish authorization must ensure callers operate only within permitted tenants. Do not trust a client-supplied tenant ID without verifying it against the authenticated identity.

For example, the policy should check:

- The principal holds the `order:confirm` permission.
- The order belongs to a tenant the principal is allowed to access.
- The tenant in the request matches the tenant owning the aggregate.
- The event is constructed with a tenant ID sourced from verified data.
- Consumers continue enforcing tenant boundaries when reading or updating data.

A tenant ID in a payload is merely metadata for routing and processing. It is not proof of authorization. Consumers must never trust an event solely because its payload contains a syntactically valid tenant ID or actor ID.

Include only necessary identity metadata in events, such as `actorId`, `tenantId`, `correlationId`, and `causationId`. Do not include access tokens, cookies, session objects, or an entire `SecurityContext` in events. Such credentials can expire, leak, or lose validity by the time an event is processed minutes later.

## 9. Asynchronous Context and Actor Identity

When a listener executes asynchronously or recovers after a restart, the original request's `SecurityContext` may no longer exist. Do not rely on a thread-local `SecurityContext` to make authorization decisions for queued work.

Distinguish two questions:

1. Was the original caller authorized to execute the command that produced the event?
2. Is the service processing the event authorized to perform its own task?

The first question is enforced at the command boundary before the event is created. The second question is enforced via the consumer's service identity and its permissions on the resources it owns.

If auditing needs to know who initiated the action, the event can carry a verified `actorId`, `tenantId`, timestamp, and `correlationId`. Consumers use this information to record audits or apply agreed business policies. Never treat `actorId` in a payload as a credential allowing the consumer to impersonate the user.

Example minimal metadata:

~~~java
public record EventMetadata(
    UUID eventId,
    String actorId,
    String tenantId,
    UUID correlationId,
    Instant occurredAt
) {}
~~~

These fields can reside in an envelope or message headers depending on the contract. Ensure actor and tenant values are taken from the authenticated context rather than blindly copied from the request.

## 10. Authorization and Externalization in Spring Modulith

Spring Modulith can connect application events to externalization through adapters and transport configuration. Marking an event for externalization—for example, using `@Externalized`—only declares that the event is routed outward according to configuration. That annotation is not an authorization policy and does not verify whether the caller is authorized to publish the event.

Illustrative externalized event:

~~~java
@Externalized("orders")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    String tenantId,
    Instant occurredAt
) {}
~~~

The `orders` destination is an illustrative name; adapters and broker destinations must be configured appropriately. Caller permissions still must be checked in the application service before publishing the event. The publisher service identity must be restricted in its write permissions at the broker.

The Event Publication Registry tracks publications to internal listeners and supports recovery as configured. The registry does not replace authorization and does not govern which broker principal may publish to which destination.

## 11. Verifying Permissions on Event Consumers

Publish authorization is insufficient if consumers blindly trust every message received. Broker ACLs restrict which principals can send messages to a destination, but consumers should still validate structure, event type, schema, and origin according to the system's trust model.

Consumers should:

- Accept only event types on an allow-list.
- Validate schema versions and required payload fields.
- Determine the tenant from a verified envelope and enforce data access controls.
- Never execute privileged commands solely based on an `actorId` or role field sent by a publisher.
- Enforce idempotency and validate state transitions.
- Quarantine messages with invalid schemas, invalid origins, or policy violations.
- Record sufficient audit logs for traceability without logging secrets.

If messages traverse multiple brokers or organizations, application-layer message signatures or origin verification mechanisms may be required. Signatures only authenticate origin and integrity; the consumer must still verify that the event is valid in the domain context.

## 12. Auditing Publish Decisions

For critical events, record who requested the action, which policy was evaluated, and the authorization outcome. Auditing aids investigation when an event is published erroneously or a caller attempts an unauthorized action.

Audit records may include:

| Field | Purpose |
|---|---|
| actorId/servicePrincipal | Authenticated caller identity |
| tenantId | Tenant scope |
| action | Requested business action |
| resourceId | Target resource acted upon |
| eventType | Event published after successful processing |
| authorizationResult | `ALLOWED` or `DENIED` |
| policy/version | Evaluated policy version |
| correlationId | Links request and event |
| occurredAt | Timestamp of decision |

Do not log access tokens, passwords, private keys, or full sensitive payloads in audits. For denied decisions, log enough detail for investigation without leaking resource data to unauthorized callers.

Event publish audits and broker access audits may live in separate systems. Correlate them using `correlationId` or `eventId` to trace from the business decision down to the broker message.

## 13. Revoking Permissions and Policy Changes

Publish permissions evolve with personnel, service, and system lifecycles. When a service is retired or credentials are compromised, you must be able to revoke permissions without impacting every other producer.

Permission management processes should include:

1. Assigning an owner to every service identity and destination.
2. Granting least privilege based on actual functionality.
3. Recording justification, expiration, and approver when granting sensitive permissions.
4. Periodically reviewing unused permissions.
5. Rotating credentials and updating secrets securely.
6. Revoking permissions when a service is decommissioned or during incidents.
7. Verifying producers continue operating properly after policy changes.

Never use production credentials in local or test environments. Development environments need dedicated broker identities and destinations so misconfigurations do not affect production data.

## 14. Testing Publish Authorization

Tests must verify both allowed and denied cases. A single test confirming an event is published for a valid user does not prove other call paths cannot bypass policy.

Cases to test:

- A user lacking the authority cannot execute the command and publishes no event.
- A user with the authority who does not belong to the resource's tenant is denied.
- A user with permission cannot trigger an event when the domain state is invalid.
- Callers cannot pass arbitrary event types or destinations.
- Service identities can only publish to granted exchanges/topics.
- Publishers lack configure/delete topology permissions unless required.
- Consumers reject event types or schemas outside the allow-list.
- Asynchronously processed events retain verified actor/tenant metadata without relying on a thread-local `SecurityContext`.
- Revoked credentials cannot continue publishing.
- Messages forging `actorId` or `tenantId` fail consumer policy checks.

Use Spring Security tests with `MockMvc` or method security test support to verify caller permissions, and integration tests with real brokers or suitable containers to verify ACLs. Mocking the publisher only proves the application service invokes the publisher; it does not prove the broker rejects under-privileged credentials.

## 15. Publish Decision Flowchart

~~~mermaid
flowchart TD
    A[Caller sends command] --> B[Authenticate principal]
    B --> C{Valid principal?}
    C -- No --> D[Reject request]
    C -- Yes --> E[Authorize action and tenant/resource]
    E --> F{Permitted?}
    F -- No --> G[Log DENIED audit]
    F -- Yes --> H[Owning module checks domain invariants]
    H --> I{Valid command?}
    I -- No --> J[Return business error]
    I -- Yes --> K[Commit changes and record event]
    K --> L[Publisher uses service identity]
    L --> M{Broker ACL permits?}
    M -- No --> N[Log delivery error and alert]
    M -- Yes --> O[Broker receives message]
    O --> P[Consumer validates event and policy]
~~~

The diagram illustrates control layers from caller to broker and consumer. Publishing internal application events and sending messages to a broker can be two distinct stages; place authorization at the command boundary and ACLs at the transport boundary accordingly.

## 16. Implementation Checklist

- [ ] Each event has an explicit owning module and publishing condition.
- [ ] Callers are authenticated before command processing.
- [ ] Authorization checks both the action and resource/tenant permissions.
- [ ] Domain invariants are validated before publishing events.
- [ ] Arbitrary event types, classes, or destinations are never accepted from callers.
- [ ] `ApplicationEventPublisher` is not mistaken for an automatic authorization mechanism.
- [ ] Publishers use dedicated service identities with least-privilege permissions.
- [ ] Broker ACLs restrict destinations and configure/read/write permissions appropriately.
- [ ] Credentials are stored in a secret manager, with TLS and a rotation procedure.
- [ ] Events carry only verified actor/tenant metadata, no tokens or sessions.
- [ ] Asynchronous listeners do not depend on the initial request's `SecurityContext`.
- [ ] Consumers validate event types, schemas, origins, and tenant boundaries.
- [ ] Audits exist for `ALLOWED`/`DENIED` decisions and published events.
- [ ] Tests cover caller permissions, broker ACLs, credential revocation, and forged messages.
- [ ] Owners and periodic permission review/revocation procedures are established.

## 17. Publish Authorization Principles

Publish authorization begins with the right to execute a business command and ownership of the fact an event declares. Callers may request actions only within their permitted authorities and resources; the owning module checks domain invariants and publishes the event once the action is valid.

When events leave for a broker, the publisher uses a dedicated service identity with least-privilege ACLs on required destinations. Spring Modulith organizes module boundaries and publications, while Spring Security and broker ACLs enforce their respective authorization layers. Combining audits, tenant isolation, consumer-side event validation, and negative test cases prevents unauthorized event publishing while maintaining reliable asynchronous communication.
