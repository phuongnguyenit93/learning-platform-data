# Link Generation Cost in Spring HATEOAS

## Lesson Objectives

After this lesson, you will be able to:

- Explain the resource-consuming stages when a REST API generates hypermedia links.
- Distinguish link generation cost from data querying cost and response serialization cost.
- Identify sources of waste when generating links for a collection of resources.
- Organize assemblers and link-generation strategies to keep responses maintainable while achieving good performance.
- Measure before optimizing and evaluate the impact of link count on the response.

## 1. Why Care About Link Generation Cost?

Spring HATEOAS helps REST responses describe the current resource and the resources or actions that a client can access next. For example, an order might include a `self` link, a link to the customer who owns the order, and a link to its line items. These links help clients navigate by the hypermedia contract instead of piecing together URLs from internal server conventions.

Every link must be built and included in the representation. For a response with only one resource and a few links, this cost is usually small. However, when an API returns hundreds or thousands of items, each with multiple links, the total number of link creation operations, intermediate objects, and JSON data can grow significantly.

That does not mean hypermedia should be removed. The goal is to understand where links are created, which stages incur cost, and how to avoid doing the same work repeatedly while preserving the API's navigability.

## 2. Components That Make Up the Cost

Generating a link in a Spring HATEOAS application typically involves the following stages:

1. **Determining the target:** the application selects the controller or handler method corresponding to the resource or action.
2. **Resolving the mapping:** Spring HATEOAS uses mapping metadata to determine the path, path variables, and related URL components.
3. **Building the URI:** parameter values are substituted into the URI; query parameters, context path, and request information may participate in this process.
4. **Creating the link object:** a relation such as `self`, `next`, or `customer` is paired with the URI to create a `Link`.
5. **Adding the link to the representation:** the link is added to an `EntityModel`, `CollectionModel`, `PagedModel`, or an equivalent model.
6. **Serializing the response:** Jackson and the media type configuration convert the representation into JSON, such as HAL JSON.

~~~mermaid
flowchart TD
    A[Entity or DTO] --> B[Select target and relation]
    B --> C[Resolve controller mapping]
    C --> D[Build URI]
    D --> E[Create Link]
    E --> F[Add to representation]
    F --> G[Serialize HAL JSON]
    G --> H[HTTP response]
~~~

Not all links cost the same. A link with a simple path generally requires less work than one with many parameters or one that depends on request information. Creating affordances to describe additional HTTP methods, inputs, and action metadata can also require extra endpoint analysis and metadata generation steps.

### 2.1. `methodOn` and Method Resolution

A familiar way to create a link is using `methodOn` together with `linkTo`:

~~~java
Link selfLink = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();
~~~

`methodOn` creates a proxy to record the controller method invocation along with its arguments. Spring HATEOAS uses that information to look up the mapping and build the corresponding URI. In this normal usage, the controller method is not executed as a real request; therefore, the snippet above should not be understood as calling the endpoint again.

Even so, creating the proxy, recording the invocation, resolving the mapping, and building the URI still incur CPU and object allocation costs. This cost is usually negligible at small scale, but it can become noticeable when repeated over a large dataset.

### 2.2. Link Count and Response Size

Suppose a response contains `n` resources and each resource generates `k` links. The number of resource-level links is approximately:

\[
L = n \times k
\]

If the response also includes navigation links at the collection or page level, those links must be added to the total. When `n = 500` and each item has 4 links, the items alone produce around 2,000 links.

More links mean more objects to create, more fields to serialize, and more bytes to transfer over the network. Therefore, two impacts should be distinguished:

- **Server-side cost:** CPU and memory used to create `Link` instances, representations, and JSON.
- **Transfer cost:** increased response size, which can increase transmission time and the amount of data the client must parse.

Pagination helps limit the number of resources in a single response. This is an effective way to control response size while still keeping the `first`, `prev`, `self`, `next`, and `last` links needed for page navigation.

### 2.3. Cost Arising from Data Fetching

`linkTo` itself is not a database query operation. However, the expressions providing arguments for the link may access related data:

~~~java
Link customerLink = linkTo(
    methodOn(CustomerController.class).one(order.getCustomer().getId())
).withRel("customer");
~~~

If `customer` is a lazy ORM association, calling `getCustomer()` or accessing its properties can trigger a query. In a loop over many orders, this risks causing an N+1 query pattern.

When investigating performance, separate data fetching time from link generation time. If each link triggers an additional query, optimizing `linkTo` will not solve the root cause.

## 3. Generating Links for a Single Resource

Suppose an order management API has an endpoint to read a single order by ID. The controller can be declared as follows:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable UUID id) {
        // Find the order and return its representation.
        // Query logic is omitted to focus on link generation.
        throw new UnsupportedOperationException("Example only");
    }
}
~~~

An assembler creates the representation and the `self` link:

~~~java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = linkTo(
            methodOn(OrderController.class).one(order.getId())
        ).withSelfRel();

        return EntityModel.of(order, self);
    }
}
~~~

The assembler centralizes the rules for converting an `Order` into an `EntityModel<Order>`. The controller can use the same assembler for both detail and list endpoints. When relations or URI construction rules need to change, the development team has one clear place to update.

The example above uses one link per resource. When adding a link to the customer, use an identifier already available in the order data or an appropriate projection:

~~~java
@Override
public EntityModel<Order> toModel(Order order) {
    Link self = linkTo(
        methodOn(OrderController.class).one(order.getId())
    ).withSelfRel();

    Link customer = linkTo(
        methodOn(CustomerController.class).one(order.getCustomerId())
    ).withRel("customer");

    return EntityModel.of(order, self, customer);
}
~~~

In this example, `getCustomerId()` represents an ID property already available on `Order`. If the real model only has an ORM association, consider a projection, an appropriate join query, or preloading the required IDs. Do not let the assembler accidentally trigger a query per item.

## 4. Generating Links for Collections Without Duplicating Work

A list endpoint typically converts many entities into models. With `RepresentationModelAssembler`, the per-item model creation logic can be reused:

~~~java
@GetMapping
CollectionModel<EntityModel<Order>> all() {
    List<Order> orders = orderService.findAll();

    return orderModelAssembler.toCollectionModel(orders);
}
~~~

When `toCollectionModel` is called, the assembler converts each item and creates the corresponding links. If each item requires a `self` link and a `customer` link, the total number of item-level links grows linearly with the number of items.

An inefficient implementation creates the same link multiple times during the same model-building process:

~~~java
// Example illustrating redundant work.
model.add(linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel());

model.add(linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel());
~~~

Both expressions above create the `self` link. The application both duplicates work and risks adding duplicate relations to the model. Create the link once, hold it in a variable, and reuse it if multiple steps within the same request need it:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();

model.add(self);
// Subsequent steps can reuse the self variable when needed.
~~~

Reusing the variable within a single representation build avoids recreating the same link object. Do not turn this into a global cache if the URI can depend on the request.

## 5. Optimizations That Have Practical Impact

### 5.1. Limit the Number of Resources per Response

If an endpoint returns too many items, review pagination and page size. Each item usually carries its own data and links, so limiting the number of items also limits the number of links to create and serialize.

For APIs using Spring Data, you can integrate `PagedResourcesAssembler` to build a `PagedModel` from a `Page`. This represents page metadata and navigation links according to the API's pagination model. Choose the page size based on real data, response size, and client needs.

### 5.2. Only Generate Links Meaningful in the Current State

Not every resource supports every action. A delivered order may no longer allow cancellation; a canceled order may no longer allow payment. Only add action links when those actions are genuinely available given the current state and user permissions.

This makes responses easier to understand and avoids creating links the client cannot use. Availability rules should be computed from already-loaded data and business policies, avoiding separate queries per link.

### 5.3. Avoid Querying Data Inside the Assembler

An assembler should focus on converting already-prepared data into a representation. If the assembler calls a repository or accesses lazy associations for each entity, list processing time can spike sharply.

Push data requirements down to the query or service layer: preload related IDs, use appropriate projections, or batch queries. Then the assembler simply reads the needed values and generates links.

### 5.4. Choose a Link-Building Approach Appropriate to Endpoint Complexity

`linkTo(methodOn(...))` keeps links tied to controller mappings, reducing path duplication in code. This is usually the most maintainable choice when endpoints have path variables or when mapping structures evolve.

For very simple endpoints, you can build from the controller mapping and append the path segment:

~~~java
Link self = linkTo(OrderController.class)
    .slash(order.getId())
    .withSelfRel();
~~~

This approach avoids the `methodOn` method-call recording step in simple cases, but it also couples the code more tightly to manual path concatenation. It is only suitable when the URL structure truly matches the controller mapping and is tested when mappings change.

Do not replace all `methodOn` usages merely on the assumption that another way is faster. Measure in the real application; small CPU gains may not be worth trading for harder-to-maintain URL logic.

### 5.5. Consider Affordances Carefully

Affordances add information about possible actions, such as HTTP methods and input metadata. They are useful when clients need to understand how to send follow-up requests from hypermedia.

Affordance metadata can enlarge representations and increase processing work when building responses. Only describe actions that are genuinely useful to the client. If a response contains hundreds of items and each carries multiple affordances, measure metadata creation time and JSON size separately to determine the impact.

### 5.6. Be Careful with Caching Links and Representations

Absolute URIs can depend on scheme, host, context path, reverse proxy configuration, or the current request. Links can also depend on tenant, user, permissions, and resource state. Therefore, caching a built `Link` or an entire representation and sharing it across all requests can return incorrect URIs or expose inappropriate actions.

Only cache representations when the factors that vary the content can be clearly identified and an appropriate cache policy is in place. For public, stable data, consider HTTP caching and ETags. For user- or request-dependent data, partition the cache properly or do not cache that representation.

## 6. Measure Before Optimizing

Do not conclude that link generation is the bottleneck simply because the API uses Spring HATEOAS. In many systems, database queries, external service calls, or serializing large payloads account for most of the time.

A measurement workflow can proceed as follows:

1. Pick an endpoint with large responses or high latency and record input data size, item count, link count, and response size.
2. Measure data query time, entity-to-model conversion time, link generation time, and serialization time if the application can separate these stages.
3. Use Java Flight Recorder or a suitable profiler to observe CPU usage, allocations, and hot methods during request processing.
4. Test with representative data scales, such as 1, 20, 100, and 500 items, in a stable environment with warm-up.
5. Change one factor at a time, such as reducing duplicate links, preloading related IDs, or adjusting page size; then compare again.

Metrics to track include:

| Metric | What to Look For |
|---|---|
| Processing time p50, p95, p99 | Typical latency and slow requests |
| CPU time | Whether link generation consumes significant CPU |
| Allocation and GC | Whether there are many temporary objects or memory pressure |
| SQL query count | Whether model creation accidentally triggers extra queries |
| Link count and JSON size | Whether the response carries excessive metadata |
| Serialization time | Whether cost lies in building models or writing JSON |

When testing, use the same type of data, the same configuration, the same request count, and the same application startup conditions. A single measurement is not enough to draw conclusions; run repeatedly and compare trends. If time is spent primarily on SQL queries, fix the queries first. If CPU and allocations concentrate in representation creation, then consider optimizing link generation.

## 7. Example Analysis of a List Response

Suppose an endpoint returns 100 orders. Each order has:

- A `self` link to the order details.
- A `customer` link to the customer.
- An `invoice` link if the invoice has been issued.
- A `cancel` link if the current state allows cancellation.

The link count is not fixed at 400 because the last two links depend on state. If each order has an average of 3 links, the response generates about 300 item-level links, plus collection or page navigation links.

When the API is slow, check in order:

- Have `customerId` and related data been batch-loaded?
- Do the visibility checks for `invoice` and `cancel` call a separate repository query for each order?
- Is any link being generated redundantly for the same resource and relation?
- Is the page size larger than what clients actually need?
- Is the JSON growing because of links or because of embedded entity payloads?

If fetching invoice status is found to issue one query per order, changing the service query to batch-load statuses usually has a much larger impact than changing `methodOn` syntax. If data is already loaded efficiently yet the profiler shows CPU time concentrated in generating thousands of links, try removing redundant links or reducing the number of items per response and measure again.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `methodOn` calls the real endpoint to get the URL | `methodOn` records the invocation on a proxy; Spring HATEOAS uses that information to resolve the mapping and build the link. |
| Link generation is always the slowest part of a response | Data queries, external services, and serialization can take more time. Use a profiler to verify. |
| Adding one more link only has a tiny effect | For large collections, link count and JSON size scale with the number of items. |
| Every link can be cached for speed | URIs and actions may depend on the request, user, permissions, or resource state. |
| Removing links always makes the API faster | Removing links can reduce navigability and force clients to infer URLs or make extra endpoint calls. |

## 9. Checklist When Designing Responses with Many Links

- [ ] Every link represents a relation or action useful to the client.
- [ ] Links are not generated redundantly within the same representation.
- [ ] Assemblers do not trigger unexpected data queries.
- [ ] IDs needed for URIs are loaded efficiently.
- [ ] Large collections are paginated with a reasonable page size.
- [ ] Action links accurately reflect current state and permissions.
- [ ] Affordances are added when clients genuinely need action metadata.
- [ ] Caching respects host, context path, tenant, user, and permissions.
- [ ] Performance is measured with representative data before and after changes.

## 10. Applied Exercise

An endpoint returns 200 orders. Each order has `self`, `customer`, `invoice`, and `cancel` links. The API latency increases sharply when the order count grows from 20 to 200.

Propose an investigation and optimization plan in order. In your answer, distinguish:

1. The cost of building URIs and `Link` objects.
2. Data queries triggered when the assembler reads linked associations.
3. The cost of serializing and transferring a response with many links.
4. The impact of pagination and conditional link visibility based on order state.

A good solution should specify which measurements will confirm the root cause before changing code. Do not remove `self` or essential navigation links just to shrink the response; identify redundant links, repeated queries, or item counts exceeding practical needs.

## Conclusion

Link generation cost in Spring HATEOAS comes from resolving mappings, building URIs, creating link objects, assembling representations, and serializing data. For small responses, this cost is usually negligible; for large collections, link counts and JSON size can grow rapidly.

Use assemblers to centralize representation rules, avoid querying data in loops, generate only meaningful links, paginate collections, and measure each stage separately. Only with real numbers can you choose effectively between optimizing queries, reducing redundant links, adjusting page size, or changing URI construction while maintaining a clear hypermedia contract.
