# Assembler Cost

In Spring HATEOAS, an assembler converts domain data or DTOs into a representation that clients can navigate. For a single resource, this cost is usually small. For a collection with dozens or hundreds of items, the assembler is invoked repeatedly for each item; each call may instantiate a DTO, an EntityModel, multiple Links, evaluate state checks, and read additional related data.

The expensive part rarely lies in a single EntityModel.of(...) call. High cost arises when an assembler inadvertently queries the database, triggers lazy loading, calls an external service, or repeats the same permission check per item. Therefore, optimizing an assembler starts by measuring the entire request path, then supplying the required data to the assembler in batches and keeping representation creation lean and predictable.

## Where Does a HATEOAS Request Spend Time?

A collection request typically passes through these stages:

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Query and pagination]
    B --> C[Load related data]
    C --> D[Assembler builds models]
    D --> E[Build links]
    E --> F[HAL serialization]
    F --> G[Response over network]
~~~

Each stage has a different type of cost:

| Stage | Common Cost | Signs to Investigate |
| --- | --- | --- |
| Query | SQL, database round trips, count queries | High query time or SQL count growing with item count |
| Reading associations | Lazy loading, N+1, calling repositories in a loop | Many identical SELECT statements |
| Assembler | DTO mapping, model creation, condition evaluation | CPU and allocations growing with page size |
| Link building | Resolving controller mappings, building URIs and Links | Significant CPU when links per item are high |
| Serialization | Converting models to HAL/HAL-FORMS JSON | Large JSON, deep object graphs |
| Network | Payload transfer and waiting on clients | Large response bytes or latency scaling with page size |

Do not assume the assembler is the bottleneck just because it runs once per item. An N+1 query can cost far more time than all link creation combined. Measure query time, assembly time, serialization, response size, and end-to-end latency separately.

## Assembler Responsibilities

RepresentationModelAssembler takes an input object and produces a representation containing data and links. An easily optimizable assembler usually does only three things:

1. Map already-available fields into a representation DTO.
2. Build the required links for the resource.
3. Add optional links or affordances based on precomputed information.

An assembler should avoid:

- Calling repositories or EntityManager.
- Accessing lazy relationships that may emit SQL.
- Calling REST clients or external services.
- Recomputing permissions via per-item queries.
- Performing business logic with side effects.
- Building a large object graph only for the serializer to drop fields afterward.

For example, the following assembler mixes representation creation with data access:

~~~java
@Component
class SlowOrderAssembler {

    private final CustomerRepository customerRepository;
    private final OrderPolicy orderPolicy;

    EntityModel<OrderRepresentation> toModel(
            Order order,
            Authentication authentication) {

        Customer customer = customerRepository.findById(
            order.getCustomerId()).orElseThrow();

        boolean cancellable =
            orderPolicy.canCancel(authentication, order.getId());

        OrderRepresentation body = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            customer.getName()
        );

        // Create EntityModel and links...
        return EntityModel.of(body);
    }
}
~~~

If a page has 50 orders, customerRepository.findById can add 50 queries. If canCancel also queries the database, the query count can increase by another 50. Total cost then scales with item count even though the controller only made one call to fetch the page.

The assembler should not fetch the data it needs on its own. Let the query/service layer prepare the data up front, then pass a complete DTO to the assembler.

## Using Projections to Fetch Only the Data Needed for Rendering

For read-only collections, DTO projections are often more suitable than loading full entities and letting the assembler traverse associations. Example repository using an interface projection:

~~~java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface OrderRow {
    UUID getId();
    OrderStatus getStatus();
    UUID getCustomerId();
    String getCustomerName();
}

interface OrderRepository extends JpaRepository<Order, UUID> {

    @Query("""
        select o.id as id,
               o.status as status,
               c.id as customerId,
               c.name as customerName
        from Order o
        join o.customer c
        where o.tenantId = :tenantId
        """)
    Page<OrderRow> findRowsByTenantId(
        @Param("tenantId") UUID tenantId,
        Pageable pageable
    );
}
~~~

The projection selects the required columns and joins the to-one customer association directly in the query. It does not require the assembler to call an extra repository to get the customer's name.

The service converts the projection into a dedicated DTO for the representation:

~~~java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderSummary(
    UUID id,
    OrderStatus status,
    UUID customerId,
    String customerName,
    boolean cancellable
) {}

@Service
class OrderReadService {

    private final OrderRepository orderRepository;

    OrderReadService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    Page<OrderSummary> findPage(
            UUID tenantId,
            Pageable pageable,
            Authentication authentication) {

        boolean hasCancelScope = authentication.getAuthorities().stream()
            .anyMatch(authority ->
                authority.getAuthority().equals("SCOPE_orders.cancel"));

        return orderRepository.findRowsByTenantId(tenantId, pageable)
            .map(row -> new OrderSummary(
                row.getId(),
                row.getStatus(),
                row.getCustomerId(),
                row.getCustomerName(),
                hasCancelScope && row.getStatus() == OrderStatus.PENDING
            ));
    }
}
~~~

This simplified example assumes cancellation permission depends on the orders.cancel scope and PENDING status; tenant access is already restricted in the query. If the real policy also depends on ownership, limits, or per-order permissions, fetch the allowed ID set via a batch query or a policy query over the ID list. Do not call orderPolicy.canCancel(...) with a separate query per row.

Projections also reduce the amount of data read from the database. Entities may contain many fields, associations, and collections unnecessary for the response. The DTO retains only what the representation uses.

## Building Representations from Plain DTOs

The assembler receives OrderSummary, not a JPA entity. Controller mappings are assumed as follows: OrderController has base path /orders, CustomerController has base path /customers, and OrderWorkflowController has base path /orders.

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

record OrderRepresentation(
    UUID id,
    String status,
    String customerName
) {}

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<OrderSummary,
            EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(OrderSummary source) {
        OrderRepresentation body = new OrderRepresentation(
            source.id(),
            source.status().name(),
            source.customerName()
        );

        EntityModel<OrderRepresentation> model = EntityModel.of(body);

        model.add(linkTo(OrderController.class)
            .slash(source.id())
            .withSelfRel());

        model.add(linkTo(CustomerController.class)
            .slash(source.customerId())
            .withRel("customer"));

        if (source.cancellable()) {
            model.add(linkTo(OrderWorkflowController.class)
                .slash(source.id())
                .slash("cancellation")
                .withRel("cancel"));
        }

        return model;
    }
}
~~~

The assembler only reads values already present in the DTO and builds links. Simple scope checking was computed once in the service; order status is right inside the DTO. For more complex policies, the service can pass a boolean or a batch-computed permission set.

If a route has complex mappings, query parameters, or path variables that cannot be expressed with base path and slash, use methodOn(...) to derive the mapping from the controller method:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

model.add(linkTo(
    methodOn(OrderController.class).one(source.id())
).withSelfRel());
~~~

linkTo(methodOn(...)) is convenient when you need to stay aligned with the method mapping. For simple routes with a fixed base path, linkTo(Controller.class).slash(id) can be more concise. Do not replace link builders with manual URI string concatenation just to save a few operations; CPU gains must be measured and hand-built URLs easily break when mappings change.

## Avoiding N+1 When Loading Associations

If you need to work with entities instead of projections, choose an appropriate fetch strategy. For example, when customer is a to-one association:

This is an alternative to the projection query above; in a project, add the method to the existing OrderRepository rather than declaring a duplicate interface with the same name.

~~~java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<Order, UUID> {

    @EntityGraph(attributePaths = "customer")
    Page<Order> findAllByTenantId(UUID tenantId, Pageable pageable);
}
~~~

EntityGraph directs the provider to load the required association alongside the query according to its fetch plan. Another option is a join fetch for to-one associations or a DTO projection as shown earlier.

For to-many associations, be careful when using fetch join in paginated queries. Joining a collection can duplicate rows, distort pagination results, or force Hibernate to paginate in memory. For large collections, it is usually better to:

- Query the page of IDs first, then batch-load the necessary data for that ID list.
- Use projections or aggregate queries if the response only needs a few fields.
- Use batch fetching to reduce round trips when everything cannot be loaded in a single query.
- Avoid serializing the entire child collection if the client only needs a link to child resources.

Batch fetching is a measure to mitigate N+1, not an excuse for the assembler to access lazy associations arbitrarily. Query plans still need to be measured with production-sized data.

Setting spring.jpa.open-in-view=false in an API application helps catch lazy access outside service transaction boundaries:

~~~yaml
spring:
  jpa:
    open-in-view: false
~~~

Then, the service must load sufficient data or map to DTOs before the transaction ends. The assembler will not accidentally trigger SQL during response serialization.

## Batch Authorization Instead of Per-Item Checks

Some policies cannot be computed solely from scopes and status. For example, a user may only cancel orders belonging to the store group they oversee. If canCancel(authentication, orderId) queries data for each order, the assembler creates another N+1 problem even if the main query uses a projection.

Fetch the page IDs first, then query the allowed ID set once:

~~~java
import java.util.List;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.security.core.Authentication;

Page<OrderRow> rows =
    orderRepository.findRowsByTenantId(tenantId, pageable);

List<UUID> orderIds = rows.getContent().stream()
    .map(OrderRow::getId)
    .toList();

Set<UUID> cancellableIds = orderIds.isEmpty()
    ? Set.of()
    : orderPolicy.findCancellableOrderIds(authentication, orderIds);

Page<OrderSummary> summaries = rows.map(row -> new OrderSummary(
    row.getId(),
    row.getStatus(),
    row.getCustomerId(),
    row.getCustomerName(),
    cancellableIds.contains(row.getId())
));
~~~

findCancellableOrderIds should perform a single query by ID list or a bounded batch computation. The query count no longer grows linearly with the number of items on the page. For an empty page, skip the batch query to avoid unnecessary database calls.

Do not pass an unbounded ID list into IN (...). Page size must be bounded; if a batch is very large, split it into fixed-size chunks or use a database-appropriate query mechanism.

## Using PagedResourcesAssembler for Collections

Do not iterate over a page manually and discard pagination metadata. Spring Data provides PagedResourcesAssembler to convert Page<T> into PagedModel<D> and generate navigation links:

~~~java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderReadService orderReadService;
    private final OrderModelAssembler orderModelAssembler;
    private final PagedResourcesAssembler<OrderSummary> pagedAssembler;
    private final TenantResolver tenantResolver;

    OrderController(
            OrderReadService orderReadService,
            OrderModelAssembler orderModelAssembler,
            PagedResourcesAssembler<OrderSummary> pagedAssembler,
            TenantResolver tenantResolver) {
        this.orderReadService = orderReadService;
        this.orderModelAssembler = orderModelAssembler;
        this.pagedAssembler = pagedAssembler;
        this.tenantResolver = tenantResolver;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    PagedModel<EntityModel<OrderRepresentation>> all(
            Pageable pageable,
            Authentication authentication) {

        UUID tenantId = tenantResolver.tenantId(authentication);
        Page<OrderSummary> page = orderReadService.findPage(
            tenantId, pageable, authentication);

        return pagedAssembler.toModel(page, orderModelAssembler);
    }
}
~~~

PagedResourcesAssembler invokes the assembler for each item and preserves page, size, totalElements, totalPages metadata along with navigation links. Model creation work still scales with item count, but query count should not scale with item count.

Limit page size at the API layer. A 20-item page is far easier to control than a request returning 5,000 items with tens of thousands of links. If clients need to export large datasets, provide an export flow or asynchronous job instead of turning a collection endpoint into a bulk download.

## Controlling Link Count and Embedded Resource Depth

Every Link creates an object in memory and adds JSON to the response. If a page has 100 items and each item has 8 links, the server must build and serialize roughly 800 links along with their corresponding representation objects.

Keep links that have real navigational value:

- Keep self for each item.
- Add relations to related resources if clients need to discover those relationships.
- Only add action links when the action can be performed.
- Place pagination links on the collection model instead of repeating them on every item.
- Avoid embedding a large object tree if clients can follow a link to load the resource separately.

Do not remove meaningful links just to shave a few bytes. Weigh relation count, embedded depth, payload size, and the number of follow-up requests clients would have to make. A moderately sized embedded resource can sometimes eliminate more requests than the serialization cost it adds.

## Do Not Cache Request-Bound Links

Links generated from a request can depend on scheme, host, port, context path, forwarded headers, or the principal's permissions. Do not store EntityModel or absolute Link instances in a shared application cache if they were built from an earlier request.

For cacheable data:

1. Cache the DTO or domain snapshot keyed by resource and tenant.
2. When a request arrives, obtain the current Authentication and request context.
3. Build the EntityModel and links inside the assembler.
4. Apply an appropriate HTTP cache policy to the response.

If a response is completely public and links are stable, consider caching the representation after defining the cache key and validator. For personalized links, generating links per request prevents returning one user's affordances to another user.

## Do Not Use parallelStream to Speed Up the Assembler

parallelStream() can look tempting when mapping a large page, but it is not a default optimization:

- JPA persistence contexts and entities are not safe for concurrent multi-thread access.
- WebMvcLinkBuilder relies on the current thread's request context; that context does not propagate automatically to worker threads.
- Creating many parallel tasks can increase contention and allocations.
- CPUs already busy with serialization or other requests may suffer higher contention.

If parallel processing is truly needed, load data into immutable DTOs first, explicitly capture the required base URI/context, and design a bounded executor. Measure end-to-end before deploying. For typical pages, sequential mapping is usually simpler and more predictable.

## Measuring Assembly Time with Micrometer

Separate timers for querying and assembly to see where time goes. Example measuring PagedModel creation:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

class OrderResponseFactory {

    private final PagedResourcesAssembler<OrderSummary> pagedAssembler;
    private final OrderModelAssembler orderModelAssembler;
    private final Timer assemblyTimer;

    OrderResponseFactory(
            PagedResourcesAssembler<OrderSummary> pagedAssembler,
            OrderModelAssembler orderModelAssembler,
            MeterRegistry meterRegistry) {
        this.pagedAssembler = pagedAssembler;
        this.orderModelAssembler = orderModelAssembler;
        this.assemblyTimer = Timer.builder("api.hateoas.assembly")
            .tag("resource", "order")
            .register(meterRegistry);
    }

    PagedModel<EntityModel<OrderRepresentation>> assemble(
            Page<OrderSummary> page) {

        return assemblyTimer.record(() ->
            pagedAssembler.toModel(page, orderModelAssembler));
    }
}
~~~

Place the timer precisely around assembly, excluding the query if you want to compare them separately. You can create similar timers for service queries and total endpoint time. Use low-cardinality tags such as resource name or operation; do not put orderId, userId, or tenantId into metric tags.

With Spring Boot Actuator and Micrometer, also monitor:

- http.server.requests for latency and status per endpoint.
- JDBC/Hikari metrics to detect pool exhaustion or connection waits.
- JVM memory, allocation, and garbage collection to observe model creation cost.
- Hibernate statistics or SQL tracking tools to count queries.

An assembler timer alone does not explain why things are slow. Combine it with SQL logs/profiler output and response size to pinpoint the true cause.

## Using Profilers and Benchmarks at the Right Scope

To investigate performance:

1. Run with page sizes and association counts close to production data.
2. Record query, assembly, serialization, and total request times.
3. Use Java Flight Recorder or an equivalent profiler to inspect CPU hotspots and allocations.
4. Check SQL statement counts and detect repeated per-item queries.
5. Compare before and after using the same dataset, JVM warm-up, and load.

JMH is suitable for comparing two pure representation-building approaches in isolation, such as mapper A versus mapper B. It does not simulate the database, servlet request context, serializer, network, or application contention. Use load tests or integration benchmarks for end-to-end latency.

Do not optimize methodOn, Link.of, or a string concatenation when the profiler shows time is primarily spent in queries, serialization, or the network. Optimizing the right layer usually delivers much greater gains.

## Testing That Query Count Does Not Scale with Item Count

A regression test using Hibernate Statistics can detect N+1 issues in projection queries:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import jakarta.persistence.EntityManagerFactory;

import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

@DataJpaTest(properties = {
    "spring.jpa.properties.hibernate.generate_statistics=true"
})
class OrderRepositoryPerformanceTests {

    @Autowired
    EntityManagerFactory entityManagerFactory;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void loadsPageWithBoundedStatementCount() {
        UUID tenantId = UUID.fromString(
            "d7b9b7e0-7a34-4f9d-a3b1-19d1c7a41a22");

        SessionFactory sessionFactory =
            entityManagerFactory.unwrap(SessionFactory.class);
        Statistics statistics = sessionFactory.getStatistics();
        statistics.setStatisticsEnabled(true);
        statistics.clear();

        Page<OrderRow> page = orderRepository.findRowsByTenantId(
            tenantId, PageRequest.of(0, 20));

        assertThat(page.getContent()).hasSize(20);
        assertThat(page.getTotalElements()).isGreaterThan(20);
        assertThat(statistics.getPrepareStatementCount())
            .isLessThanOrEqualTo(2);
    }
}
~~~

The test assumes fixtures have created at least 21 orders for the tenant, the first page has 20 items, and the projection query needs one data query plus at most one count query. Prepare fixtures and clear statistics before the measured block so test setup SQL is not counted. Do not run this test in parallel with other tests sharing the same SessionFactory because Hibernate Statistics are SessionFactory-scoped.

With entity graphs or batch fetching, the query count may exceed two depending on the strategy. In that case, the key goal is that query count is bounded by batch/page and does not add one query per item. You can run the test with page sizes 10 and 40 and compare statement counts to spot linear growth.

## Testing Links and Response Size

Performance is no excuse to skip contract testing. Integration tests still need to verify that required links and pagination metadata remain intact after changing an assembler:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
~~~

The relation name inside _embedded depends on the model's collection relation configuration; the example above assumes the relation is orders. You can measure body size to track payload changes:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;

private static final int MAX_ORDER_PAGE_BYTES = 64 * 1024;

MvcResult result = mockMvc.perform(get("/orders")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

int responseBytes = result.getResponse().getContentAsByteArray().length;
assertThat(responseBytes).isLessThan(MAX_ORDER_PAGE_BYTES);
~~~

MAX_ORDER_PAGE_BYTES is a threshold chosen from product requirements and measured data, not a universal constant for every API. If the payload exceeds the threshold, review page size, link count, representation fields, embedded resources, and compression before stripping information clients need.

## Common Mistakes

- Assembler calling repositories: a single page generates extra queries per item.
- Reading lazy relationships inside a mapper: serialization or mapping triggers unexpected SQL.
- Checking permissions per ID: policy evaluation creates another N+1 issue.
- Fetching full entities: reading many columns and associations the response never uses.
- Fetch joining collections while paginating: can duplicate rows and break pagination.
- Creating too many links: unnecessary relations per item increase CPU and payload size.
- Embedding deep object graphs: large responses and heavy serialization overhead.
- Manual URL concatenation: error-prone URI construction and hard to track when controller mappings change.
- Caching request-bound Links: host, scheme, or permissions may belong to a previous request.
- Using parallelStream: request context and persistence context are not safely shared.
- Measuring only the assembler while ignoring SQL: easy to optimize the wrong layer.
- Benchmarking only the mapper in JMH: results do not represent real HTTP latency.

## Assembler Cost Optimization Checklist

| Item | What to Verify |
| --- | --- |
| Query | Does SQL count stay stable relative to items per page? |
| Data loading | Does the DTO/projection contain all fields the assembler needs? |
| Lazy loading | Does the assembler accidentally trigger any queries? |
| Authorization | Are permissions computed once or in batches? |
| Link building | Are mapping builders used properly and only necessary links generated? |
| Collection | Is page size bounded and is pagination metadata preserved? |
| Payload | Are link count and embedded depth appropriate? |
| Cache | Do we avoid reusing representations carrying another request's links? |
| Measurement | Have query, assembly, serialization, response bytes, and p95 been measured? |
| Regression | Are there tests for query count and link contracts after optimization? |

Assembler cost in Spring HATEOAS grows with item count, link count, and representation complexity. Keep assemblers pure, load data with appropriate projections or fetch plans, batch authorization checks, bound page sizes, and publish only links clients need. Use Micrometer, Hibernate Statistics, and profilers to identify bottlenecks before changing how links are built. After optimizing, verify query counts, payload size, pagination metadata, and response relations to ensure performance improves while the hypermedia contract remains intact.

## References

- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring Data JPA – Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [Spring Data JPA – EntityGraph](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [Spring Data Web – PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html)
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Hibernate ORM – Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
