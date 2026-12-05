# Lazy Link Generation

## Objectives

When an API returns a collection with many elements, each representation may need a self link and several action links. If the assembler always builds every link before deciding whether to include it in the response, the server still pays the cost of creating proxies, analyzing mappings, building URIs, and allocating objects for links that end up discarded.

Spring HATEOAS supports conditional link creation through `RepresentationModel.addIf(...)` and `addAllIf(...)`. Both methods accept a `Supplier`, invoking the link-building logic only when the condition is true. This is a way to defer unnecessary work during representation assembly.

After this lesson, you will be able to:

- Identify link-generation costs in collections and representations with many affordances.
- Use `addIf(...)` to create a single link only when needed.
- Use `addAllIf(...)` to create a group of links only when needed.
- Combine `Supplier` with `MvcLink` to defer controller invocation.
- Distinguish lazy link generation from deferring response serialization.
- Use `EntityLinks` and assembler support to reduce repetitive link-building code.
- Measure performance before and after optimization while preserving the hypermedia contract.

## Why Is Lazy Link Generation Needed?

Building a link from a controller mapping typically involves several steps: creating a proxy invocation, reading mapping metadata, binding path variables and query parameters, constructing a URI, and instantiating a `Link` object. A single step may be small, but the cost multiplies when a response contains hundreds of items and each item has many links.

For example, consider a collection of 200 orders where each order can have `self`, `customer`, `invoice`, `cancel`, `approve`, and `reject`. If the assembler builds all six links for every item, the server could build 1,200 links even though most orders lack an invoice or do not allow `cancel`, `approve`, or `reject`.

Lazy link generation lets you decide first whether a link should appear. When the condition is false, the supplier is not invoked and no link-building work occurs.

~~~mermaid
flowchart TD
    A[Receive domain object] --> B[Create base representation]
    B --> C{Condition to publish link?}
    C -- No --> D[Skip Supplier]
    C -- Yes --> E[Invoke Supplier]
    E --> F[Build Link from mapping]
    F --> G[Add Link to model]
    D --> H[Return representation]
    G --> H
~~~

This is especially useful for action links that depend on state, permissions, feature flags, or related data present only in certain cases.

## addIf: Building a Single Link Only When Needed

`RepresentationModel.addIf(boolean, Supplier<Link>)` takes a condition and a link-creating supplier. When the condition is false, the supplier is never called. When the condition is true, Spring HATEOAS invokes the supplier and adds the returned link to the model.

For example, an order can only be canceled while still in `PENDING` state and when the user holds the required permission:

~~~java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

class OrderModelAssembler {

    private final OrderLinkPolicy linkPolicy;

    OrderModelAssembler(OrderLinkPolicy linkPolicy) {
        this.linkPolicy = linkPolicy;
    }

    EntityModel<OrderResponse> toModel(
            Order order,
            CurrentUser currentUser) {

        OrderResponse response = OrderResponse.from(order);
        EntityModel<OrderResponse> model = EntityModel.of(response);

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.id()))
                .withSelfRel());

        boolean canCancel = linkPolicy.canCancel(currentUser, order);

        model.addIf(canCancel, () ->
                linkTo(methodOn(OrderController.class)
                        .cancel(order.id()))
                        .withRel("cancel"));

        return model;
    }
}
~~~

The self link is always created because every item needs it. The cancel link is only built when `canCancel` is true. When the condition is false, Spring HATEOAS does not execute the `linkTo(methodOn(...))` call inside the supplier.

Compute the condition once and pass it to `addIf`. Avoid placing expensive policy calls inside multiple expressions or inside the supplier if the condition can be determined beforehand. The supplier should focus on building the link.

## addAllIf: Building a Group of Links Only When Needed

When a group of links shares the same condition, use `addAllIf(boolean, Supplier<? extends Iterable<Link>>)`. The supplier is invoked only when the guard is true; when called, it builds the list of links and Spring HATEOAS adds all of them to the model.

~~~java
import java.util.List;

import org.springframework.hateoas.Link;

boolean canManage = orderPolicy.canManage(currentUser, order);

model.addAllIf(canManage, () -> List.of(
        linkTo(methodOn(OrderController.class)
                .approve(order.id()))
                .withRel("approve"),
        linkTo(methodOn(OrderController.class)
                .reject(order.id()))
                .withRel("reject"),
        linkTo(methodOn(OrderController.class)
                .assign(order.id()))
                .withRel("assign")));
~~~

When the user lacks management permissions, the list is never constructed. If permitted, all three links are built inside the same supplier and added to the model.

You can extract link-building logic into a private helper method to keep the assembler readable:

~~~java
private List<Link> managementLinks(Order order) {
    return List.of(
            linkTo(methodOn(OrderController.class)
                    .approve(order.id()))
                    .withRel("approve"),
            linkTo(methodOn(OrderController.class)
                    .reject(order.id()))
                    .withRel("reject"));
}

model.addAllIf(canManage, () -> managementLinks(order));
~~~

Do not construct the list before calling `addAllIf`:

~~~java
// This still creates all links before the guard is checked.
List<Link> links = managementLinks(order);
model.addAllIf(canManage, () -> links);
~~~

A `Supplier` only defers work placed inside it. If a link or list has already been constructed beforehand, `addIf` and `addAllIf` cannot undo that cost.

## Combining addIf with MvcLink

Spring HATEOAS provides `MvcLink` as a concise syntax for creating a `Link` from an `MvcUriComponentsBuilder` invocation. This class has an overload accepting `Supplier<Object>`:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.mvc.MvcLink;

Link cancel = MvcLink.of(
        () -> MvcLink.on(OrderController.class).cancel(orderId),
        LinkRelation.of("cancel"));
~~~

The supplier in `MvcLink.of(...)` defers executing the controller proxy call until `MvcLink` processes the invocation. The overload without a `Supplier` requires the invocation to already be created:

~~~java
Link cancel = MvcLink.of(
        MvcLink.on(OrderController.class).cancel(orderId),
        LinkRelation.of("cancel"));
~~~

You can combine this with `addIf` to defer the entire link creation process until the condition holds:

~~~java
model.addIf(canCancel, () -> MvcLink.of(
        () -> MvcLink.on(OrderController.class).cancel(orderId),
        LinkRelation.of("cancel")));
~~~

There are two boundaries here:

- `addIf` decides whether the link needs to be created at all.
- `MvcLink.of(Supplier, relation)` defers the controller invocation until the link is constructed.

The link is still materialized while the assembler runs when the guard is true. It does not wait until Jackson serializes the response, and it is not recomputed on the client side.

`MvcLink.of(Supplier, ...)` has been available since Spring HATEOAS 1.3. If a project uses an older version, you can use `WebMvcLinkBuilder` inside the `addIf` supplier or upgrade according to the project's compatibility plan.

## What Should and Should Not Be Deferred

Lazy generation fits links that incur cost or appear only in specific cases:

- Action links available only in a particular business state.
- Administrative links exposed only to authorized users.
- Links to secondary data present only when the resource has the corresponding relationship.
- Groups of affordances with substantial metadata to analyze.
- Links shown only when a feature flag is enabled.

A self link is usually required for every item, so creating it directly is clearer. There is no need to wrap every link in a `Supplier` if it is always generated; unnecessary lambdas and abstractions also make code harder to read.

A `Supplier` should only perform link creation work. Avoid placing database queries, HTTP service calls, or domain state mutations inside a `Supplier`. If determining eligibility depends on external data, fetch and evaluate that data up front, then pass the result as the guard.

Lazy link generation also does not replace authorization. Omitting the cancel link tells clients the operation is not advertised, but the cancel endpoint itself must still verify permissions and state when a request arrives.

## Using EntityLinks for Repeated Resource Links

If multiple assemblers frequently generate links to the collection or items of the same entity type, `EntityLinks` helps create links by domain type instead of repeating controller invocations:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class OrderLinks {

    private final EntityLinks entityLinks;

    OrderLinks(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    Link toOrder(Order order) {
        return entityLinks.linkToItemResource(Order.class, order.id());
    }

    Link toOrders() {
        return entityLinks.linkToCollectionResource(Order.class);
    }
}
~~~

For the default `ControllerEntityLinks` to discover the mapping, the controller must declare `@ExposesResourceFor(Order.class)`, a class-level mapping for the collection, and a method-level mapping for the item with a path variable. `EntityLinks` is provided when hypermedia support is enabled.

`EntityLinks` reduces coupling to controller classes and centralizes link creation by entity type. It is a useful architectural choice when many places build the same kinds of links; do not assume it is always faster than `WebMvcLinkBuilder`. Measure under real workloads if performance optimization is the goal.

## Using RepresentationModelAssemblerSupport

`RepresentationModelAssemblerSupport` can instantiate a representation model and attach a self link based on the controller's mapping:

~~~java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;

class OrderAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    OrderAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.id(), order);
        model.setStatus(order.status());
        return model;
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return new OrderModel();
    }
}
~~~

`createModelWithId(...)` creates the model and adds a self link from the controller mapping and ID. By default, `instantiateModel(...)` uses reflection and requires the model to have a no-argument constructor. If reflection instantiation becomes a measurable cost, you can override this method to call a specific constructor or an appropriate factory.

Assembler support cuts boilerplate when every entity shares the same self-link rule. It does not automatically make action links lazy; still use `addIf` and `addAllIf` for links needed only under certain conditions.

## Understanding Cost in Large Collections

Suppose a page has 100 orders and each order has 5 action links. If only 15 orders qualify to display action links, eager generation can create up to 500 link objects, whereas conditional generation creates only 75 action links.

This is an illustrative model, not a benchmark. Actual cost depends on mapping count, proxy invocations, path variables, affordances, relations, serializer, JVM warm-up, and application configuration.

Factors to examine when optimizing:

- Number of items per response.
- Number of links per item.
- Percentage of links omitted due to state or permissions.
- Cost of the policy computing the guard.
- Cost of creating controller invocations and URIs.
- Cost of serializing HAL or other media types.
- Response size over the network.

Lazy generation cuts the work of building unused links. It does not shrink the size of links that are still generated, does not reduce the number of queried items, and does not by itself reduce body serialization cost.

## Measuring Before and After Optimization

Do not conclude one link-building approach is faster from intuition or a single request. Build a benchmark or load test with representative data and keep conditions identical between runs.

A measurement workflow may include:

1. Create fixtures with item counts and action-link ratios similar to production.
2. Measure an assembler that builds all links before checking conditions.
3. Measure an assembler using `addIf` and `addAllIf` with the same data.
4. Compare representation creation time, allocations/GC, and response size.
5. Measure the endpoint over HTTP to include serialization and Spring MVC components.
6. Run multiple iterations after warm-up and compare median and p95 rather than looking at a single result.

If a microbenchmark is needed, use JMH to control warm-up, forks, and JVM measurement. If you need to know user impact, load-test the endpoint with production-like concurrency and data distribution. Avoid benchmarking a single link builder call and extrapolating whole-API performance.

## Do Not Cache Absolute Links Across Requests

Links built from a request context can depend on scheme, host, port, context path, and forwarded headers. If you cache an absolute `Link` and reuse it across requests, responses may contain the host or base path from an earlier request.

Do not cache mutable representation models and share them across users or requests. Links can depend on principal, tenant, state, and feature flags. Cache domain data or stable metadata at the appropriate layer, then build representations and links for the current request.

If you need to reduce mapping lookup overhead, use abstractions like `EntityLinks` or dedicated assemblers to consolidate URI rules. Do not hold a global absolute URL unless it is genuinely a fixed public URI independent of the request.

## WebFlux and Asynchronous Link Generation

`MvcLink` and `WebMvcLinkBuilder` are for Spring MVC. In WebFlux applications, use `WebFluxLinkBuilder`; this API returns `Mono<Link>` for continued composition in a reactive pipeline.

Do not call `block()` just to obtain a link in a reactive flow. Compose `Mono<Link>` using `map`, `flatMap`, or `zip` as appropriate. Deferral in a reactive pipeline differs from `RepresentationModel.addIf`'s `Supplier`: the former describes asynchronous work, while the latter decides whether to invoke a synchronous link-building function.

## Testing Lazy Link Generation

Tests need to verify two things: the link appears when the guard is true, and the supplier is not invoked when the guard is false.

You can use `AtomicInteger` to observe how many times the supplier is called:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.assertj.core.api.Assertions.assertThat;

class LazyLinkGenerationTest {

    @Test
    void doesNotCreateLinkWhenGuardIsFalse() {
        AtomicInteger calls = new AtomicInteger();
        EntityModel<String> model = EntityModel.of("order");

        model.addIf(false, () -> {
            calls.incrementAndGet();
            return Link.of("/orders/42/cancel", "cancel");
        });

        assertThat(calls).hasValue(0);
        assertThat(model.hasLink("cancel")).isFalse();
    }

    @Test
    void createsLinkWhenGuardIsTrue() {
        AtomicInteger calls = new AtomicInteger();
        EntityModel<String> model = EntityModel.of("order");

        model.addIf(true, () -> {
            calls.incrementAndGet();
            return Link.of("/orders/42/cancel", "cancel");
        });

        assertThat(calls).hasValue(1);
        assertThat(model.hasLink("cancel")).isTrue();
    }
}
~~~

For `addAllIf`, verify that the supplier is not invoked when the guard is false and all links are added when the guard is true. For links built from controller mappings, add MockMvc tests to verify that the final `href` still matches the mapping and request context.

Testing lazy logic does not replace HTTP contract tests. A supplier test only proves work was skipped; a MockMvc test confirms the HAL response has the right relations, `href` values, and media type.

## Common Mistakes

- **Creating the link first and then calling `addIf`:** the cost has already been paid; place all link-building logic inside the `Supplier`.
- **Creating the list first and then calling `addAllIf`:** a `Supplier` returning a prebuilt list fails to defer building individual links.
- **Using `Supplier` for every link:** an always-needed self link can be built directly; only defer links that are genuinely conditional or expensive.
- **Assuming links are created during serialization:** the `Supplier` runs when the assembler calls `addIf` or `addAllIf` and the guard is true.
- **Putting database queries inside a `Supplier`:** resolve data and guards beforehand, keeping the supplier focused on link construction.
- **Skipping authorization checks on endpoints:** hiding a link only aids discovery; the server must still guard direct requests.
- **Caching absolute links across requests:** host and base path can vary by request/proxy; build links within the current request.
- **Assuming `EntityLinks` is always faster:** it is an entity-type abstraction; measure performance before choosing it for speed.
- **Forgetting reflection cost in assembler support:** override `instantiateModel(...)` if measurements show reflective instantiation is a bottleneck.
- **Non-representative benchmarks:** measure with collection sizes, action-link ratios, serialization, and concurrency close to production.

## Workflow for Applying Lazy Link Generation

1. Measure the number of links generated per item and identify links frequently omitted.
2. Compute permission and state conditions before building action links.
3. Use `addIf(...)` for a single conditional link.
4. Use `addAllIf(...)` for a group of links sharing the same condition.
5. Put all link construction inside the `Supplier`; do not prebuild `Link` or `List` instances.
6. Use `MvcLink.of(Supplier, relation)` when you want to defer controller invocations in Spring MVC.
7. Use `EntityLinks` or assembler support when they help consolidate shared link rules.
8. Test that the supplier does not run when the guard is false and that `href` is accurate when the guard is true.
9. Benchmark the assembler and endpoint after warm-up to confirm the optimization helps.

Lazy link generation helps Spring HATEOAS avoid creating links that the current representation does not need. `addIf` and `addAllIf` provide a clear deferral boundary: when the guard is false, the supplier never runs; when the guard is true, the link is built and added immediately during model assembly. Combining this technique with lean assemblers, appropriate link abstractions, and real measurements cuts unnecessary work while keeping the hypermedia contract intact.

## References

- Spring HATEOAS API, RepresentationModel: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html
- Spring HATEOAS API, MvcLink: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/MvcLink.html
- Spring HATEOAS Reference Documentation, Building links in Spring MVC: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder
- Spring HATEOAS Reference Documentation, EntityLinks: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.entity-links
- Spring HATEOAS API, RepresentationModelAssemblerSupport: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelAssemblerSupport.html
- Spring HATEOAS API, WebFluxLinkBuilder: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html
