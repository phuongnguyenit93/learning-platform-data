# Auditing Hypermedia Responses

## Objectives

After this lesson, you will be able to identify security decisions reflected in hypermedia responses, record which relations are advertised or hidden by permission and business state, correlate those decisions with requests and principals, avoid placing sensitive data into audit logs, and test both link hiding and target-endpoint authorization enforcement.

## 1. Why audit hypermedia responses?

A hypermedia response contains more than data. Links also inform the client which resources can be discovered and which actions are advertised when the response is built.

For example, an order awaiting payment can provide a cancel link:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

If a user lacks cancellation permission, this link should not appear in their representation. Auditing hypermedia responses helps answer questions such as:

- Which principal received a link for a sensitive action?
- Which links were advertised and which were hidden?
- Which permission rule or business state determined the outcome?
- Which request and resource did that decision belong to?
- After the link was advertised, was authorization re-checked on the request calling the target endpoint?

This auditing is useful when investigating access rights, verifying policies, catching assembler bugs, and demonstrating that the API only advertises contextually appropriate capabilities.

## 2. Link visibility is a security decision

A link such as `cancel`, `approve`, `refund`, or `download-invoice` can disclose that an action exists and reveal the URI to invoke it. Therefore, adding links to a representation must depend on permissions and resource state.

Decisions can be categorized as:

| Decision | Meaning | Example |
|---|---|---|
| `INCLUDED` | Link was included in the response | User has cancel permission and the order is still in an eligible state |
| `OMITTED_NOT_AUTHORIZED` | Link was hidden because the principal lacks permission | User only has permission to view the order |
| `OMITTED_INVALID_STATE` | Action is invalid for the business state | Order is already shipped and cannot be canceled |
| `OMITTED_POLICY` | Link was hidden due to another policy | Feature is disabled for the tenant |

Distinguishing omission reasons helps operations teams see whether an issue stems from authorization or from a state transition. However, reason codes are internal audit data; you do not necessarily return detailed reasons to the client because doing so can leak policies or sensitive state.

Do not treat the absence of a link as the sole protective mechanism. Clients can save URIs from old responses, craft requests themselves, or call endpoints directly. The server must check permissions on every request to the target endpoint.

## 3. Response-building and audit flow

A processing flow can be organized as follows:

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate principal]
    B --> C[Load resource]
    C --> D[Evaluate action permissions]
    D --> E[Assembler builds representation]
    E --> F[Record included or omitted relations]
    F --> G[Serialize HAL response]
    G --> H[Record request completion]
    I[Client calls action link] --> J[Authorize target endpoint again]
```

Each component has a distinct responsibility:

- Spring Security authenticates the principal and applies request authorization.
- A service or policy component evaluates permissions for the resource and action.
- The representation assembler adds links only when policy permits and business state is suitable.
- The audit component records decisions to advertise or hide relations.
- An HTTP filter or request observability layer records request outcome, status, and correlation ID.
- The target endpoint enforces authorization independently when the client calls the link.

Auditing link-creation decisions and auditing HTTP outcomes are two separate events. The assembler knows which links it intends to place into the model; the filter knows which status code the request completed with. Correlating them by request ID helps detect cases where a representation was built but serialization or HTTP handling failed.

## 4. Fields to include in an audit event

A useful audit event needs enough context for investigation without storing the entire representation.

| Field | Purpose | Example |
|---|---|---|
| `occurredAt` | Timestamp of the decision | UTC timestamp |
| `requestId` | Correlates events of a request | Correlation ID |
| `actorRef` | Principal executing the request | Normalized or pseudonymized subject ID |
| `tenantRef` | Tenant scope if applicable | Internal tenant key |
| `resourceType` | Resource type | `Order` |
| `resourceRef` | Resource reference | Internal ID or masked identifier |
| `relation` | Link relation evaluated | Relation URI for `cancel` |
| `decision` | Outcome | `INCLUDED` or `OMITTED_NOT_AUTHORIZED` |
| `policyId` | Applied policy | `order.cancel` |
| `reasonCode` | Internal reason code | `MISSING_PERMISSION` |
| `responseStatus` | HTTP outcome when request completed | `200`, `403` |
| `mediaType` | Response format | `application/hal+json` |

Not every system needs every field. Choose a schema based on your investigation requirements, retention rules, and organizational data policies.

A minimal event can be represented as a Java record:

```java
import java.time.Instant;

public record HypermediaLinkAuditEvent(
        Instant occurredAt,
        String requestId,
        String actorRef,
        String resourceType,
        String resourceRef,
        String relation,
        String decision,
        String policyId,
        String reasonCode
) {
}
```

`actorRef` and `resourceRef` should be controlled identifiers. If the raw ID could disclose personal information or business secrets, use a pseudonymized value or an appropriate internal reference key.

## 5. Do not log full hrefs or response bodies by default

An href can contain sensitive data, such as query parameters holding emails, case numbers, download tokens, or search terms. A response body can contain PII, financial data, or business content.

Audits usually need only the relation and target type. Instead of logging:

```text
href=https://api.example.com/orders/42/invoice?access_token=eyJ...
```

log structured data:

```json
{
  "relation": "https://api.example.com/rels/invoice",
  "targetType": "Invoice",
  "decision": "INCLUDED",
  "policyId": "order.invoice.read"
}
```

Log-protection principles:

- Never log access tokens, refresh tokens, cookies, session IDs, or the `Authorization` header.
- Avoid logging query strings and fragments of hrefs.
- Never log the entire response body just to find out which links appeared.
- Do not log personal data when unnecessary for audit purposes.
- Prefer route templates or target types over concrete URLs whenever possible.
- Restrict read access to audit logs, enforce retention, and protect log integrity.
- Normalize and bound the length of input data to reduce log injection risk.

If a URI must be stored to investigate a specific case, use masking or an allowlist of permitted components. Never place tokens or credentials into events even when logs are stored in an internal system.

## 6. Placing permission checks in a shared policy component

The assembler needs to know whether to advertise an action. The controller or service executing the action must also use the same policy so links and endpoints never evaluate permissions differently.

Example policy interface:

```java
import java.util.UUID;
import org.springframework.security.core.Authentication;

public interface OrderAccessPolicy {

    boolean canCancel(Authentication authentication, UUID orderId);

    boolean canViewInvoice(Authentication authentication, UUID orderId);
}
```

The implementation can check authorities, resource owner, tenant, and business state. Do not scatter all these rules across controllers and assemblers.

Method security can protect the action-executing endpoint:

```java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;

@PostMapping("/orders/{id}/cancel")
@PreAuthorize("@orderAccessPolicy.canCancel(authentication, #id)")
public ResponseEntity<Void> cancel(@PathVariable UUID id) {
    orderService.cancel(id);
    return ResponseEntity.noContent().build();
}
```

The application needs method security enabled via `@EnableMethodSecurity` and the `orderAccessPolicy` bean registered. The bean name in the `@PreAuthorize` expression must match the actual bean name.

If an operation can be invoked from multiple controllers, message handlers, or service entry points, protect the appropriate service layer so every call path is checked. Annotations on a controller must not be the sole protective layer if the service is also called directly from elsewhere.

## 7. Recording advertised links in the assembler

The example below uses custom relation URIs for the cancel and invoice actions. If the API uses HAL CURIEs, relation URIs can be rendered using the configured shortened prefix.

```java
import java.util.UUID;

import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    private static final LinkRelation CANCEL =
            LinkRelation.of("https://api.example.com/rels/cancel");

    private static final LinkRelation INVOICE =
            LinkRelation.of("https://api.example.com/rels/invoice");

    private final OrderAccessPolicy accessPolicy;
    private final HypermediaAuditRecorder audit;

    public OrderModelAssembler(
            OrderAccessPolicy accessPolicy,
            HypermediaAuditRecorder audit) {
        this.accessPolicy = accessPolicy;
        this.audit = audit;
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(order.getId(), order.getStatus());

        model.add(linkTo(methodOn(OrderController.class)
                .getOrder(order.getId())).withSelfRel());

        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        UUID orderId = order.getId();

        if (order.canBeCancelled()
                && accessPolicy.canCancel(authentication, orderId)) {

            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(orderId)).withRel(CANCEL));

            audit.record(order, CANCEL, "INCLUDED",
                    "order.cancel", "PERMITTED");
        } else if (!order.canBeCancelled()) {
            audit.record(order, CANCEL, "OMITTED_INVALID_STATE",
                    "order.cancel", "ORDER_NOT_CANCELLABLE");
        } else {
            audit.record(order, CANCEL, "OMITTED_NOT_AUTHORIZED",
                    "order.cancel", "MISSING_PERMISSION");
        }

        if (accessPolicy.canViewInvoice(authentication, orderId)) {
            model.add(linkTo(methodOn(OrderController.class)
                    .getInvoice(orderId)).withRel(INVOICE));

            audit.record(order, INVOICE, "INCLUDED",
                    "order.invoice.read", "PERMITTED");
        } else {
            audit.record(order, INVOICE, "OMITTED_NOT_AUTHORIZED",
                    "order.invoice.read", "MISSING_PERMISSION");
        }

        return model;
    }
}
```

The example assumes `OrderModel`, `OrderController`, `OrderAccessPolicy`, and `HypermediaAuditRecorder` are defined in the application.

Key points:

1. The `self` link is added according to the endpoint's resource read policy.
2. The `cancel` link is added only when both order state and authorization allow it.
3. The `invoice` link is evaluated against invoice-reading permission.
4. Every decision is recorded with relation, policy ID, and reason code.
5. Audit events do not need to store full hrefs or response bodies.

In a real application, principal retrieval can be encapsulated in a `CurrentActor` or `AuthenticationFacade` so the assembler does not depend directly on `SecurityContextHolder`. The example above keeps retrieval explicit to highlight the authorization context.

## 8. Defining an audit recorder

The assembler should only call an abstraction responsible for recording events. It does not need to know whether events are stored in a database, shipped to a log collector, or published to a message broker.

```java
import org.springframework.hateoas.LinkRelation;

public interface HypermediaAuditRecorder {

    void record(
            Order order,
            LinkRelation relation,
            String decision,
            String policyId,
            String reasonCode
    );
}
```

An implementation can construct a structured event and forward it to an `AuditSink`:

```java
public interface AuditSink {

    void append(HypermediaLinkAuditEvent event);
}
```

The recorder can obtain the request ID from the tracing context and the actor reference from the security context, then construct the event. Handle audit sink unavailability deliberately:

- For mandatory compliance audits, durable persistence before emitting the response or a transactional outbox may be required.
- For operational telemetry, queuing or asynchronous writes may be acceptable, provided metrics track dropped events.
- Never allow a logging exception to accidentally leak data or turn an authorization decision into an allowance.

Choose a fail-open or fail-closed policy according to system requirements. Never skip permission checks just because the audit sink encountered an error.

## 9. Correlating link decisions with HTTP outcomes

Events emitted by the assembler indicate whether a link was slated for inclusion or omission. They do not prove the final response was sent successfully: serialization might fail, the client might disconnect, or an exception might change the status code.

Therefore, also emit a request-completion event at the HTTP layer using the same request ID:

| Event | Timing | Information |
|---|---|---|
| `hypermedia.link.decision` | When the assembler evaluates a relation | Actor, resource, relation, decision, policy |
| `http.request.completed` | When the request finishes | Request ID, route template, status, response media type, duration |

There is no need to capture the response body to correlate them. The request-completion event confirms the request finished; link-decision events show which relations the assembler selected.

If you need to verify the exact serialized representation sent out, check the response in integration tests or use controlled instrumentation. Avoid enabling global body logging in production merely to audit links.

## 10. Auditing collection responses without creating oversized logs

A collection can contain hundreds or thousands of items. Emitting an event for every `self` link produces huge logs with little security value.

You can apply the following rules:

- Audit only sensitive relations such as `approve`, `cancel`, `refund`, `download`, or links exposing restricted data.
- Emit events for significant decisions, rather than auditing every `self` link.
- For collections, record the item count and how many sensitive links were advertised per relation.
- When a specific item needs investigation, emit detailed events for that item per policy.
- Bound event sizes and avoid putting lists of hrefs into logs.

Example aggregate event:

```json
{
  "requestId": "req-7f3a",
  "resourceType": "OrderCollection",
  "relation": "https://api.example.com/rels/cancel",
  "decision": "COLLECTION_SUMMARY",
  "itemCount": 100,
  "includedCount": 12,
  "omittedCount": 88,
  "policyId": "order.cancel"
}
```

Use aggregates only when they satisfy your audit goals. If you must trace the decision for a specific individual item, detailed events or controlled sampling are required; do not infer every item's outcome from a single aggregate count.

## 11. Testing links by permission

Tests should verify that representations vary by principal and state. For example, a user with cancel permission receives the link:

```java
@Test
@WithMockUser(authorities = "ORDER_CANCEL")
void includesCancelLinkForAuthorizedUser() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath(
                    "$._links['https://api.example.com/rels/cancel'].href"
            ).exists());
}
```

A user without cancel permission does not receive the link:

```java
@Test
@WithMockUser(authorities = "ORDER_READ")
void omitsCancelLinkForReadOnlyUser() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath(
                    "$._links['https://api.example.com/rels/cancel']"
            ).doesNotExist());
}
```

These tests assume HAL uses full relation URIs. If the application configures CURIEs, the JSON key may use a shortened prefix such as `acme:cancel`; assert against the actual representation.

Prepare test fixtures and mock policies so tests reflect real states accurately. Do not test only broad roles if decisions also depend on owner, tenant, or order state.

## 12. Testing target endpoints independently of link visibility

A critical test is invoking the cancel endpoint directly with an unauthorized principal, even though the link was hidden from the response:

```java
@Test
@WithMockUser(authorities = "ORDER_READ")
void deniesDirectCancelRequestWithoutPermission() throws Exception {
    mockMvc.perform(post("/orders/{id}/cancel", orderId))
            .andExpect(status().isForbidden());
}
```

This test proves the endpoint enforces authorization independently of the assembler. If you only verify that the link is absent, a client holding an old URI could still call the endpoint successfully and bypass the intended policy.

Also verify that a user who is allowed to receive the link can actually execute the action at the target endpoint under valid state and data conditions. This catches drift between the link-building policy and the action-execution policy.

If the system intentionally returns `404 Not Found` instead of `403 Forbidden` to conceal resource existence, tests must reflect that concealment policy.

## 13. Testing audit events

Beyond the response, verify that the audit recorder receives the right decision and reason code. You can mock the recorder in assembler tests or use a test bean that collects events.

Example with Mockito:

```java
verify(audit).record(
        eq(order),
        eq(LinkRelation.of(
                "https://api.example.com/rels/cancel")),
        eq("OMITTED_NOT_AUTHORIZED"),
        eq("order.cancel"),
        eq("MISSING_PERMISSION")
);
```

For the permitted case, verify `INCLUDED` and `PERMITTED`. For invalid state, verify `OMITTED_INVALID_STATE` and the corresponding reason code.

Additional checks to include:

1. Each sensitive relation is evaluated once per representation.
2. Events carry a request ID to link with request-completion logs.
3. Actor references match the principal or anonymous actor per policy.
4. Events contain no tokens, cookies, authorization headers, or query strings.
5. Audit sink failures are handled according to the chosen fail-open/fail-closed policy.
6. Collection aggregate events report counts consistent with the representation.
7. Hidden links do not appear in HAL responses.
8. Target endpoints still reject unauthorized requests.

Do not merely assert that the recorder was called. Verify the event contents, because an incorrect relation or reason code renders the audit trail unhelpful.

## 14. Common pitfalls

**Assuming hiding links is enough security.** Clients can keep old URIs or call endpoints directly. Authorization must be enforced at the endpoint.

**Logging full hrefs.** Query parameters or paths can contain tokens and personal data. Log normalized relations, target types, and route templates.

**Auditing only included links.** Link omission can indicate policy changes or invalid state. Audit significant omissions with internal reason codes as well.

**Failing to distinguish permission denial from invalid state.** Both causes require different investigations. Use separate decisions and reason codes.

**Using different policies in assembler and endpoint.** Links might be advertised while endpoints reject, or hidden while endpoints allow. Share one policy component and still re-check at the endpoint.

**Logging the entire response body to find links.** Bodies can contain PII and sensitive data. Emit structured events right where link decisions are made.

**Not correlating events with requests.** Audit records become hard to tie to status codes and traces. Use a request/correlation ID throughout.

**Auditing every self link in collections.** Logs grow rapidly and add noise. Audit only sensitive relations and aggregate when appropriate.

**Letting audit failures alter authorization decisions.** Never permit an action simply because an audit event failed to record. Audit error-handling rules must remain independent of authorization outcomes.

**Assuming an advertised link remains valid forever.** Permissions and state can change after the response is built. Re-check permissions and state when the client calls the endpoint.

## 15. Design principles

- Treat advertising sensitive relations as an auditable, controlled decision.
- Share a single policy component between assemblers and target endpoints.
- Record included or omitted links alongside policy ID and reason code.
- Correlate link decisions with request completion via a request ID.
- Never write credentials, query strings, or response bodies into audit logs.
- Audit only security-relevant relations; consider aggregates for large collections.
- Protect the audit sink, log read access, retention, and data integrity.
- Define explicit behavior when the audit sink is unavailable.
- Test responses per principal and test endpoints directly.
- Assert event contents, not merely that the recorder was invoked.
- Always re-authorize when a request actually arrives at the target endpoint.

## Conclusion

Auditing hypermedia responses makes it possible to trace why a relation was advertised or hidden for a given principal and resource. Spring HATEOAS assemblers are a natural place to record link-generation decisions; the policy component must be shared with target-endpoint authorization. Audit events should store actor reference, request ID, resource, relation, decision, and reason code while avoiding sensitive hrefs or entire response bodies. Tests must verify link visibility, audit events, and that direct endpoint calls still reject unauthorized requests. This ensures the audit trail reflects both the capabilities the API advertises and the rules protecting actual operations.

## References

- [Spring Security Reference – Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html)
- [Spring Security Reference – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS Reference – Building links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
