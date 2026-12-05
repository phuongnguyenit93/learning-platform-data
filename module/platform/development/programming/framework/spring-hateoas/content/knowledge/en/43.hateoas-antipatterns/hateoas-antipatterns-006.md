# Business logic inside the assembler

## Objectives

A RepresentationModelAssembler is responsible for converting an object or projection into a representation model and attaching the necessary links. When an assembler begins querying repositories, calling remote services, mutating entities, or making business rule decisions itself, it is taking on the responsibilities of the application service and domain layer.

This is an anti-pattern because business logic gets mixed with HTTP representation logic. An assembler may run across multiple controllers or be reused by multiple clients, while business decisions depend on transactions, the caller, tenant, and data state. The usual result is code that is hard to test, N+1 queries, and inconsistent representations.

After this lesson, you will be able to:

- Identify signs that an assembler contains business logic.
- Distinguish representation mapping from business decision-making.
- Move queries and policies into application/domain services.
- Pass prepared projections into the assembler.
- Build conditional links from policy results without re-invoking business logic.
- Test policies, assemblers, and HTTP representations separately.

## The proper responsibility of an assembler

In Spring HATEOAS, RepresentationModelAssembler<T, D> takes a source object of type T and converts it into a representation model of type D. Its primary method is toModel(T). The interface also supports converting a source collection into a CollectionModel via toCollectionModel(...).

An assembler typically performs the following tasks:

- Select the fields to publish in the response.
- Convert domain/projection data into a DTO or representation model.
- Construct the self link and resource links based on controller mappings.
- Attach links according to capabilities already determined by the application layer.
- Build a collection representation from item representations.

An assembler may decide how to present an already-computed result. For example, if OrderView has canCancel=true, the assembler adds the cancel relation. It should not load the order itself, query permissions in the database, evaluate state transition conditions, and only then decide the value of canCancel.

Practical boundaries:

| Responsibility | Appropriate place |
|---|---|
| Loading orders and related data | Repository/query service |
| Checking tenant, owner, and business permissions | Authorization/domain policy |
| Checking whether the state permits cancellation | Domain model or domain policy |
| Coordinating queries and policies for a use case | Application service |
| Selecting DTO fields, building self/action links | Representation assembler |
| Authenticating and authorizing actual requests | Spring Security and application/domain layer |

You do not need to split a trivial mapping method into multiple layers. The problem arises when the assembler becomes the place where use cases execute or where decisions with business meaning are made.

## Signs of business logic inside an assembler

Common indicators include:

- Injecting repositories just to look up entities or related data inside toModel(...).
- Injecting a REST client or WebClient to call another service per item.
- Opening transactions, saving entities, or invoking state-mutating methods.
- Deciding on its own whether an order can be cancelled, refunded, or approved.
- Reading the security context and executing complex authorization queries itself.
- Calculating totals, fees, limits, or pricing rules while building representations.
- Issuing a separate query per item when assembling a collection.
- Containing deeply nested business branches that make toModel(...) hard to read and test.

Example of an assembler doing too much:

~~~java
@Component
class OrderAssembler {

    private final OrderRepository orders;
    private final CustomerClient customerClient;
    private final OrderAuthorization authorization;

    EntityModel<OrderResponse> toModel(
            UUID orderId,
            CurrentUser currentUser) {

        Order order = orders.findById(orderId).orElseThrow();
        Customer customer = customerClient.getCustomer(order.customerId());

        boolean canCancel = authorization.canCancel(currentUser, order);
        if (canCancel && order.status() == OrderStatus.PENDING) {
            order.markCancellationRequested();
            orders.save(order);
        }

        OrderResponse response = new OrderResponse(
                order.id(),
                order.status().name(),
                customer.displayName());

        EntityModel<OrderResponse> model = EntityModel.of(response);
        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.id()))
                .withSelfRel());
        return model;
    }
}
~~~

This snippet has several flaws:

1. toModel accepts an ID instead of an object already prepared by a query service.
2. Every assembly can trigger database queries and network calls.
3. The outcome depends on CustomerClient latency and failures.
4. Simply reading a representation can mutate the order's state.
5. Cancellation rules live inside a class meant for data conversion.
6. Building large collections without triggering N+1 queries becomes difficult.

In particular, a canCancel condition must never cause a side effect inside an assembler. Publishing an action link merely describes a capability; it is not an instruction to execute the action.

## Separating application services and policies

The application service orchestrates the data required for the representation-reading use case. The domain policy or domain model evaluates business conditions. The assembler receives the prepared result and simply turns it into a representation.

Example of a pure policy:

~~~java
class OrderPolicy {

    boolean canCancel(Order order, CurrentUser user) {
        return user.hasAuthority("orders:cancel")
                && order.tenantId().equals(user.tenantId())
                && order.status() == OrderStatus.PENDING
                && !order.hasShipment();
    }
}
~~~

The policy only inspects state and returns a decision. It creates no links, does not depend on Spring MVC, and has no awareness of whether the response uses HAL or another media type.

The query service loads data and builds a projection dedicated to the representation:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

record OrderView(
        UUID id,
        String status,
        BigDecimal total,
        String customerName,
        boolean canCancel) {
}

record OrderResponse(
        UUID id,
        String status,
        BigDecimal total,
        String customerName) {
}
~~~

~~~java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderQueryService {

    private final OrderRepository orders;
    private final OrderPolicy policy;

    OrderQueryService(OrderRepository orders, OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    @Transactional(readOnly = true)
    OrderView findView(UUID orderId, CurrentUser currentUser) {
        Order order = orders.findDetailedByIdAndTenantId(
                        orderId,
                        currentUser.tenantId())
                .orElseThrow(OrderNotFoundException::new);

        return new OrderView(
                order.id(),
                order.status().name(),
                order.total(),
                order.customerName(),
                policy.canCancel(order, currentUser));
    }
}
~~~

This example assumes the repository has a query that fetches all needed data and filters by tenant directly at the database. If customer data resides in another service, the application service can coordinate batch retrieval or use an appropriate read model. Avoid calling an external service once per item inside the assembler.

The OrderView projection contains the policy outcome canCancel. This value is computed during the read use case, not inferred by the assembler from role names or order statuses.

## Keeping the assembler focused on mapping and links

The assembler receives OrderView, maps fields to the response DTO, and builds links from controller mappings:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(OrderView view) {
        OrderResponse response = new OrderResponse(
                view.id(),
                view.status(),
                view.total(),
                view.customerName());

        EntityModel<OrderResponse> model = EntityModel.of(
                response,
                linkTo(methodOn(OrderController.class)
                        .findById(view.id()))
                        .withSelfRel());

        model.addIf(view.canCancel(), () ->
                linkTo(methodOn(OrderController.class)
                        .cancel(view.id()))
                        .withRel("cancel"));

        return model;
    }
}
~~~

The assembler does not need to know how canCancel was computed. It uses the boolean solely to decide whether to publish the relation. addIf(...) defers link construction until the condition holds, while the business decision itself was already prepared before calling the assembler.

The controller coordinates the two layers:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderQueryService queries;
    private final OrderCommandService commands;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderQueryService queries,
            OrderCommandService commands,
            OrderModelAssembler assembler) {
        this.queries = queries;
        this.commands = commands;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> findById(
            @PathVariable UUID id,
            @AuthenticationPrincipal CurrentUser currentUser) {
        return assembler.toModel(queries.findView(id, currentUser));
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(
            @PathVariable UUID id,
            @AuthenticationPrincipal CurrentUser currentUser) {
        commands.cancel(id, currentUser);
        return ResponseEntity.noContent().build();
    }
}
~~~

OrderCommandService.cancel(...) must re-check permissions and state inside the write use case. canCancel in the projection only helps the representation advertise accurate capabilities at read time; it does not replace authorization on the command endpoint.

Example of a command service reusing the policy while loading the latest state inside a transaction:

~~~java
import java.util.UUID;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService {

    private final OrderRepository orders;
    private final OrderPolicy policy;

    OrderCommandService(OrderRepository orders, OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    @Transactional
    void cancel(UUID orderId, CurrentUser currentUser) {
        Order order = orders.findDetailedByIdAndTenantId(
                        orderId,
                        currentUser.tenantId())
                .orElseThrow(OrderNotFoundException::new);

        if (!policy.canCancel(order, currentUser)) {
            throw new AccessDeniedException("Order cannot be cancelled");
        }

        order.cancel();
    }
}
~~~

The domain method order.cancel() must still protect state transition invariants. If multiple requests can update the same order concurrently, use optimistic locking or an appropriate concurrency mechanism to avoid acting on stale state.

## Avoid side effects during representation assembly

An assembler may be invoked multiple times for the same entity: in detail endpoints, collections, embedded resources, tests, or export jobs. Therefore, toModel(...) should act as a deterministic transformation: given the same input and request context, it produces the corresponding representation without modifying business state.

Avoid the following inside an assembler:

~~~java
order.cancel();
repository.save(order);
paymentClient.refund(order.id());
eventPublisher.publishEvent(new OrderViewedEvent(order.id()));
~~~

If reading a resource must write an audit log or update lastViewedAt, model that explicitly as use-case behavior in the application service. Do not hide side effects inside an assembler, because callers will not expect JSON serialization to mutate data.

Some representation steps may need to format dates, currencies, or display statuses. Pure conversions that neither mutate the domain nor call infrastructure can remain in a mapper or assembler when simple. When formatting logic grows large or is shared, extract it into a mapper/presentation component.

## Avoiding N+1 queries when building collections

An assembler holding repositories frequently triggers N+1 queries:

1. A query fetches a list of 100 orders.
2. Each order's toModel call queries its customer.
3. Each iteration may also query shipment, permissions, or invoice data.

Instead, the query service should fetch needed data in batches using projections, fetch joins, or targeted queries. Afterward, the assembler simply converts each view into a model.

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

List<OrderView> views = orderQueryService.findViews(
        filter,
        currentUser);

CollectionModel<EntityModel<OrderResponse>> collection =
        assembler.toCollectionModel(views);
~~~

If a collection self link or pagination links are needed, the controller or a dedicated resource assembler can add them after the collection is built. Never re-query data just to construct a link.

Do not blindly apply fetch joins to every association when paginating. Check the actual query plan and row counts; projections or batch loading are often better suited for read models.

## Handling permission-based conditional links

Conditional links are a valid part of representations. What to avoid is having the assembler build or execute the entire security policy itself.

Two common approaches exist:

1. The application query service computes canCancel, canApprove, or the set of available actions and places them in the view.
2. A dedicated policy service is called at the application layer, and its result is passed into the assembler.

For large collections, do not call a remote authorization service per item. Use batch policy evaluation, scope queries by tenant, or resolve permissions once per request when semantics permit.

Avoid having the assembler read SecurityContextHolder directly and query roles/tenants per item. Doing so creates hidden dependencies on the request context, making unit tests harder and limiting reuse outside HTTP requests.

Even when an action link is omitted, the command service must still verify authorization and domain invariants. Users can call the endpoint directly or follow a link saved from an older response.

## Testing along the proper boundaries

Separating tests helps detect which layer is taking on too many responsibilities:

| Layer | What to test |
|---|---|
| Domain policy | Permission, tenant, owner, and state rules. |
| Query/application service | Properly scoped queries, data assembly, and accurate projections. |
| Assembler | Field mapping and adding/omitting relations based on the projection. |
| Controller/MockMvc | HTTP status, media type, hrefs, and HAL serialization. |
| Command service | Direct requests are still rejected when permissions are missing or state is invalid. |

Example policy unit test:

~~~java
@Test
void cannotCancelOrderFromAnotherTenant() {
    Order order = orderForTenant(tenantA, OrderStatus.PENDING);
    CurrentUser user = userWithAuthority(tenantB, "orders:cancel");

    assertThat(policy.canCancel(order, user)).isFalse();
}
~~~

Example query service test verifying the projection includes the policy outcome:

~~~java
@Test
void returnsCancelAvailabilityInOrderView() {
    given(orders.findDetailedByIdAndTenantId(orderId, tenantId))
            .willReturn(Optional.of(pendingOrder));
    given(policy.canCancel(pendingOrder, currentUser)).willReturn(true);

    OrderView view = queries.findView(orderId, currentUser);

    assertThat(view.canCancel()).isTrue();
}
~~~

Example MockMvc test verifying the representation:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.hateoas.MediaTypes;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Test fixture provides CurrentUser as principal and configures the query service
// to return an OrderView with canCancel=true.
mockMvc.perform(get("/api/orders/{id}", orderId)
                .with(authentication(
                        new UsernamePasswordAuthenticationToken(
                                currentUser,
                                null,
                                List.of(new SimpleGrantedAuthority("orders:read")))))
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.cancel.href").exists());
~~~

For the case where canCancel=false, assert that $._links.cancel does not exist. Also add a direct POST test to the cancel endpoint to verify server-side authorization is enforced even when the relation is hidden.

There is no need to mock repositories in assembler tests because the assembler should not depend on repositories. When you want to verify that URIs are generated accurately from controller mappings, use MockMvc so a real request context is present.

## Common mistakes

- **Assembler accepts an ID and loads the entity itself:** move the query to a query/application service and pass the prepared projection or entity to the assembler.
- **Assembler calls a REST client:** coordinate external data at the application layer, preferring batching or read models.
- **Assembler mutates entities:** side effects belong to commands/use cases, not representation assembly.
- **Assembler makes business decisions itself:** place policies in the domain/application layer and pass results in the view.
- **Assembler reads SecurityContextHolder directly:** pass user context explicitly into the use case; avoid hidden request dependencies.
- **Assembler triggers N+1 queries:** load data in batches or projections before calling toCollectionModel(...).
- **Relying on link visibility as authorization:** command endpoints must still check permissions and state.
- **Excessive mocking in assembler tests:** keep the assembler simple so mapping is easy to test; test infrastructure at the query service and HTTP boundary.
- **Pushing every formatting helper into application services:** pure presentation conversions can stay in mappers/assemblers; extract them only when logic is complex or shared.

## Roadmap for refactoring an assembler containing business logic

1. List all dependencies currently injected into the assembler.
2. Classify each behavior: query, policy, command, integration call, or mapping.
3. Move queries and orchestration into the application/query service.
4. Move invariants and business decisions into the domain model or policy.
5. Create a projection/view holding the data and capability flags required by the representation.
6. Keep the assembler focused on field mapping and link construction.
7. Audit collection paths to eliminate N+1 queries.
8. Split unit tests for policies, application services, and assemblers; add MockMvc contract tests.
9. Verify that command endpoints enforce authorization and state checks independently of links.

An assembler is not the place to execute use cases. It is the boundary that converts prepared data into a representation clients can understand and navigate. When application services coordinate data, domain policies decide business rules, and assemblers focus strictly on mapping and link creation, code becomes easier to test, collections avoid repeated queries, and representations never trigger unexpected side effects.

## References

- Spring HATEOAS Reference Documentation, Representation models: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models
- Spring HATEOAS API, RepresentationModelAssembler: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html
- Spring HATEOAS API, RepresentationModel: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html
- Spring Framework Reference Documentation, Data Access: https://docs.spring.io/spring-framework/reference/data-access.html
- Spring Data JPA Reference Documentation, Projections: https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html
