# Controlling Gateway Call Counts and Preventing Network N+1 in Adapters

## Learning Objectives

After this lesson, you can:

- Recognize the N+1 pattern when a use case or adapter calls an external gateway inside a loop.
- Design output ports supporting batch queries and collect required IDs before calling a provider.
- Enforce batch size limits, handle missing results, and prevent unbounded fan-out.
- Choose caching, request-scoped loaders, or bounded concurrency for the right scenario.
- Test gateway call counts, collected IDs, and behavior when a provider fails.

In Clean Architecture, the application decides what data a use case needs; the output port describes the required capability; the adapter is responsible for calling the external service efficiently. The goal is to prevent network communication details from scaling request count with the number of iterated entities.

## 1. What Is Network N+1?

N+1 occurs when the system executes one call to fetch a list and then calls an external service once per element.

For example, an order page loads 30 orders from the database. Each order has two line items, and the adapter calls the Catalog API to fetch the product name for each line:

~~~text
GET /orders                 1 call
GET /products/p-01          1 call
GET /products/p-02          1 call
...
GET /products/p-60          60 calls
--------------------------------
Total                       61 calls
~~~

This is network N+1. It resembles ORM N+1, yet the cost is typically much higher because every request incurs DNS/TLS, serialization, network latency, rate limits, authentication, and remote failure risk.

If average per-request latency is 80 ms and requests run sequentially, 60 extra calls can add several seconds of wait time. Running unbounded parallel calls may lower wait time in some cases, yet still emits 60 requests, loads the provider, and risks hitting rate limits.

Signs to investigate:

- Outbound request count grows almost linearly with the number of processed orders, items, or resolvers.
- A single use case invokes the same gateway repeatedly with different IDs.
- Logs or traces reveal many repeated HTTP spans under one request.
- Latency spikes sharply as list size grows, even when database queries remain fast.

## 2. Identify Required Data Before Calling the Gateway

Before adding batching or caching, ask whether the use case truly needs live data from the provider.

For example, product name and price at order placement are typically historical data. `OrderLine` should store a snapshot of name, unit price, and currency at transaction time. When displaying an invoice, do not call the Catalog API to look up the current name or price; the product may have been renamed or repriced.

Call a gateway only when the use case genuinely needs external live data, such as current inventory availability, latest shipping status, or payment status. Eliminating an unnecessary dependency is usually better than optimizing call counts to that dependency.

Once needs are clear, map each piece of data per use case:

| Data | Appropriate source | Reason |
|---|---|---|
| Name and price at order time | Snapshot in `OrderLine` | Preserves transaction history |
| Current inventory | Inventory gateway | Changes over time |
| Current product name | Catalog gateway or cache | May need up-to-date catalog info |
| Shipment status | Shipping gateway | Owned by shipping system |

## 3. Express Batch Capability in the Output Port

Do not let a use case call a single-ID lookup method inside a loop. If the provider offers a multi-ID query API, represent that capability directly in the output port.

Example application data type:

~~~java
package com.acme.shop.order.application.model;

import com.acme.shop.order.domain.ProductId;

public record ProductSummary(
    ProductId id,
    String name,
    boolean available
) {}
~~~

Output port:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.application.model.ProductSummary;
import com.acme.shop.order.domain.ProductId;

import java.util.Map;
import java.util.Set;

public interface ProductCatalogPort {
    Map<ProductId, ProductSummary> findSummaries(Set<ProductId> productIds);
}
~~~

In this example, `Order` holds a `ProductId` as a reference to the external product:

~~~java
package com.acme.shop.order.domain;

public record ProductId(String value) {
    public ProductId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Product ID is required");
        }
    }
}
~~~

The repository port and result types used by the use case can be defined as follows:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Order;
import java.util.List;

public interface OrderRepository {
    List<Order> findByCustomer(CustomerId customerId);
}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.ProductId;
import java.util.List;

public record OrderLineItem(
    ProductId productId,
    String productName,
    boolean available,
    int quantity
) {}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.OrderId;
import java.util.List;

public record OrderListItem(OrderId orderId, List<OrderLineItem> lines) {}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.OrderListItem;
import com.acme.shop.order.domain.CustomerId;
import java.util.List;

public interface ListCustomerOrdersUseCase {
    List<OrderListItem> execute(CustomerId customerId);
}
~~~

The contract should state clearly:

- Input is a set of unique IDs; the port may normalize or deduplicate before calling the provider.
- Empty input returns an empty map and issues no requests.
- Results are indexed by `ProductId`, independent of response ordering.
- An ID absent from the result means the provider did not find or return that product; the application must handle missing items according to use case rules.
- Full-batch errors and partial failures must have clear semantics; never silently turn provider errors into non-existent products.

The port belongs to the application and uses internal types. Never leak provider URLs, HTTP requests, DTOs, or provider-specific enums into this signature.

## 4. Collect IDs Once in the Use Case

The use case loads the order list, gathers distinct `ProductId`s, and calls the port once:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.model.ProductSummary;
import com.acme.shop.order.application.port.out.ProductCatalogPort;
import com.acme.shop.order.domain.ProductId;
import com.acme.shop.order.application.OrderListItem;
import com.acme.shop.order.application.OrderLineItem;
import com.acme.shop.order.application.port.in.ListCustomerOrdersUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Order;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public final class ListCustomerOrdersService
        implements ListCustomerOrdersUseCase {
    private final OrderRepository orders;
    private final ProductCatalogPort catalog;

    public ListCustomerOrdersService(
        OrderRepository orders,
        ProductCatalogPort catalog
    ) {
        this.orders = orders;
        this.catalog = catalog;
    }

    @Override
    public List<OrderListItem> execute(CustomerId customerId) {
        List<Order> customerOrders = orders.findByCustomer(customerId);

        Set<ProductId> productIds = customerOrders.stream()
            .flatMap(order -> order.lines().stream())
            .map(line -> line.productId())
            .collect(Collectors.toCollection(LinkedHashSet::new));

        Map<ProductId, ProductSummary> summaries = productIds.isEmpty()
            ? Map.of()
            : catalog.findSummaries(Set.copyOf(productIds));

        return customerOrders.stream()
            .map(order -> new OrderListItem(
                order.id(),
                order.lines().stream()
                    .map(line -> {
                        ProductSummary product = summaries.get(line.productId());
                        return new OrderLineItem(
                            line.productId(),
                            product == null
                                ? "Product no longer available"
                                : product.name(),
                            product != null && product.available(),
                            line.quantity()
                        );
                    })
                    .toList()
            ))
            .toList();
    }
}
~~~

The key point is that `findSummaries` is called outside the order and line loops. If there are 30 orders containing only 12 distinct products, the use case sends 12 unique IDs rather than calling the gateway 60 times.

The result records and repository are shown to clarify the contract. Domain fixtures must construct valid `Order` objects before running the use case. When a product is absent from the map, the use case applies the defined policy—here displaying an unavailable label. If missing data prevents continuing the business flow, the use case must return an appropriate error rather than falling back to arbitrary defaults.

## 5. Adapter Executes Batches and Bounds Request Size

Providers typically cap the number of IDs per batch. The adapter must split the ID set into bounded chunks rather than sending an oversized request or reverting to single-ID calls.

For example, the provider allows at most 100 IDs per request. The adapter uses Spring `RestClient` to call the batch endpoint:

~~~java
package com.acme.shop.order.adapter.out.catalog;

import com.acme.shop.order.application.model.ProductSummary;
import com.acme.shop.order.application.port.out.ProductCatalogPort;
import com.acme.shop.order.domain.ProductId;
import org.springframework.web.client.RestClient;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class HttpProductCatalogAdapter implements ProductCatalogPort {
    private static final int MAX_IDS_PER_REQUEST = 100;

    private final RestClient client;

    public HttpProductCatalogAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public Map<ProductId, ProductSummary> findSummaries(
        Set<ProductId> productIds
    ) {
        if (productIds.isEmpty()) {
            return Map.of();
        }

        List<ProductId> ids = new ArrayList<>(productIds);
        ids.sort(Comparator.comparing(ProductId::value));

        Map<ProductId, ProductSummary> result = new LinkedHashMap<>();

        for (int start = 0; start < ids.size(); start += MAX_IDS_PER_REQUEST) {
            int end = Math.min(start + MAX_IDS_PER_REQUEST, ids.size());
            List<String> chunk = ids.subList(start, end).stream()
                .map(ProductId::value)
                .toList();

            ProviderBatchResponse response = client.post()
                .uri("/v1/products:batchGet")
                .body(new ProviderBatchRequest(chunk))
                .retrieve()
                .body(ProviderBatchResponse.class);

            if (response == null || response.items() == null) {
                throw new ProviderContractException(
                    "Provider returned an empty batch response"
                );
            }

            Set<String> requestedIds = Set.copyOf(chunk);
            Set<String> seenIds = new HashSet<>();
            for (ProviderProduct item : response.items()) {
                if (item == null || item.id() == null || item.id().isBlank()
                        || item.name() == null || item.name().isBlank()
                        || item.status() == null || item.status().isBlank()) {
                    throw new ProviderContractException(
                        "Provider returned an incomplete product"
                    );
                }
                if (!requestedIds.contains(item.id()) || !seenIds.add(item.id())) {
                    throw new ProviderContractException(
                        "Provider returned an unexpected or duplicate product ID"
                    );
                }
                if (!Set.of("ACTIVE", "INACTIVE").contains(item.status())) {
                    throw new ProviderContractException(
                        "Provider returned an unknown product status"
                    );
                }

                ProductId id = new ProductId(item.id());
                ProductSummary summary = new ProductSummary(
                    id,
                    item.name(),
                    "ACTIVE".equals(item.status())
                );
                result.put(id, summary);
            }
        }

        return Map.copyOf(result);
    }
}
~~~

The adapter translates contract violations into a dedicated exception:

~~~java
package com.acme.shop.order.adapter.out.catalog;

public final class ProviderContractException extends RuntimeException {
    public ProviderContractException(String message) {
        super(message);
    }
}
~~~

DTOs belong strictly to the adapter:

~~~java
package com.acme.shop.order.adapter.out.catalog;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

record ProviderBatchRequest(
    @JsonProperty("product_ids") List<String> productIds
) {}

record ProviderBatchResponse(List<ProviderProduct> items) {}

record ProviderProduct(
    String id,
    String name,
    String status
) {}
~~~

The example assumes the provider returns each product at most once and IDs are valid. A production adapter must validate the response: non-blank IDs, valid names, and statuses interpreted under a safe policy. If the response contains an ID outside the sent batch or duplicate IDs, reject or record a contract error per agreed semantics; never allow unexpected data to overwrite results.

With n distinct IDs and a limit of b IDs per request, the maximum number of HTTP calls is:

\[
\left\lceil \frac{n}{b} \right\rceil
\]

With 235 IDs and a limit of 100, the adapter sends 3 requests. When there are no IDs, the adapter sends 0 requests. This scales by batch count, not by per-product count.

## 6. If the Provider Lacks a Batch API

Not every provider exposes a batch query endpoint. Distinguish these techniques:

| Technique | Reduces request count? | Primary effect |
|---|---|---|
| Bulk endpoint | Yes | One request returns multiple resources |
| Collecting and deduplicating IDs | Yes when using a batch endpoint | Avoids sending the same ID multiple times |
| Request-scoped DataLoader | Yes if backend supports batching; otherwise mainly deduplicates | Coalesces loads within a single request, avoiding duplicate calls for the same key |
| Cache | Yes for cached entries | Avoids re-fetching still-valid data |
| Bounded concurrency | No | Caps concurrent requests and wait time |
| Circuit breaker | Not directly | Stops calling a failing provider |

If the provider only offers a single-product endpoint, bounded concurrency can reduce wait time, yet the request count remains N. Do not describe running 100 parallel requests as eliminating N+1; it merely changes the load pattern.

In that scenario:

- Use a semaphore or concurrency limiter to cap in-flight requests.
- Set per-request timeouts and an overall use case deadline.
- Limit retries; never retry endlessly when the provider is slow.
- Deduplicate IDs before calling so two orders referencing the same product do not issue two requests.
- Cache reusable data with appropriate TTL and invalidation.
- Discuss adding a bulk endpoint with the provider if the use case routinely needs many resources.

With GraphQL, DataLoader can coalesce keys requested by resolvers within one request into a single dispatch. DataLoader must be scoped per request to avoid leaking data across users or tenants. If the underlying batch function still calls the provider one ID at a time, HTTP request count has not dropped; a batch endpoint or an optimized adapter is still needed.

## 7. Caching Supports Batching; It Does Not Replace a Batch Contract

Caching helps when the same product is read repeatedly over a short span. You can wrap the adapter with a cache decorator or use a dedicated cache for catalog data.

Guidelines:

- Cache by `ProductId`, adding tenant, locale, or currency to the key when results depend on those attributes.
- Set TTL based on change frequency and freshness requirements.
- Invalidate upon catalog update events if fresh data is needed quickly.
- Never cache timeout errors or malformed responses as valid data.
- Never use a shared cache to store individual authorization decisions without key separation and permission revocation strategies.
- Cache misses should still gather remaining missing keys into a batch rather than falling back to per-key calls.

For example, on a page with 40 line items spanning only 8 distinct products, the cache might supply 3 products; the adapter only batches the remaining 5 missing IDs. This leverages caching while keeping request counts bounded.

## 8. Testing to Prevent N+1 Regressions

### Use Case Unit Test: Verify Port Call Count

Use mocks or fakes to verify the use case calls the port once with the deduplicated ID set. `OrderFixtures` is a project test factory building valid domain aggregates:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.port.out.ProductCatalogPort;
import com.acme.shop.order.domain.ProductId;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.CustomerId;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.mockito.ArgumentMatchers.anySet;
import static org.mockito.Mockito.*;

final class ListCustomerOrdersServiceTest {
    private static final CustomerId CUSTOMER_ID = new CustomerId("c-1");

    @Test
    void loadsDistinctProductsWithOneBatchCall() {
        var orders = List.of(
            OrderFixtures.withProducts("o-1", "p-1", "p-2"),
            OrderFixtures.withProducts("o-2", "p-1", "p-3")
        );

        var repository = mock(OrderRepository.class);
        when(repository.findByCustomer(CUSTOMER_ID)).thenReturn(orders);

        var catalog = mock(ProductCatalogPort.class);
        when(catalog.findSummaries(anySet())).thenReturn(Map.of());

        var service = new ListCustomerOrdersService(repository, catalog);
        service.execute(CUSTOMER_ID);

        verify(catalog, times(1)).findSummaries(Set.of(
            new ProductId("p-1"),
            new ProductId("p-2"),
            new ProductId("p-3")
        ));
    }

    @Test
    void doesNotCallCatalogWhenThereAreNoOrders() {
        var repository = mock(OrderRepository.class);
        when(repository.findByCustomer(CUSTOMER_ID)).thenReturn(List.of());
        var catalog = mock(ProductCatalogPort.class);

        new ListCustomerOrdersService(repository, catalog).execute(CUSTOMER_ID);

        verifyNoInteractions(catalog);
    }
}
~~~

The first test guards the use case's call count and proves duplicate IDs are removed. The second prevents pointless batch requests when there is nothing to enrich.

### Adapter Contract Test: Verify HTTP Request Count

With WireMock, stub the batch endpoint and verify the adapter sends one request for an ID set smaller than the cap:

~~~java
package com.acme.shop.order.adapter.out.catalog;

import com.acme.shop.order.domain.ProductId;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class HttpProductCatalogAdapterTest {
    private WireMockServer provider;
    private HttpProductCatalogAdapter adapter;

    @BeforeEach
    void setUp() {
        provider = new WireMockServer(options().dynamicPort());
        provider.start();
        var client = RestClient.builder()
            .baseUrl(provider.baseUrl())
            .build();
        adapter = new HttpProductCatalogAdapter(client);
    }

    @AfterEach
    void tearDown() {
        provider.stop();
    }

    @Test
    void sendsOneBatchRequestForSeveralProductIds() {
        provider.stubFor(post(urlEqualTo("/v1/products:batchGet"))
            .willReturn(okJson("""
                {
                  "items": [
                    {"id":"p-1","name":"Keyboard","status":"ACTIVE"},
                    {"id":"p-2","name":"Mouse","status":"ACTIVE"}
                  ]
                }
                """)));

        var result = adapter.findSummaries(Set.of(
            new ProductId("p-1"),
            new ProductId("p-2")
        ));

        assertEquals(2, result.size());
        provider.verify(1, postRequestedFor(
            urlEqualTo("/v1/products:batchGet")
        ).withRequestBody(equalToJson("""
            {"product_ids":["p-1","p-2"]}
            """)));
    }

    @Test
    void returnsEmptyMapWithoutCallingProviderForNoIds() {
        var result = adapter.findSummaries(Set.of());

        assertTrue(result.isEmpty());
        provider.verify(0, postRequestedFor(
            urlEqualTo("/v1/products:batchGet")
        ));
    }

    @Test
    void chunksTwoHundredAndOneIdsIntoThreeRequests() {
        provider.stubFor(post(urlEqualTo("/v1/products:batchGet"))
            .willReturn(okJson("{\"items\": []}")));

        Set<ProductId> ids = IntStream.range(0, 201)
            .mapToObj(index -> new ProductId("p-" + index))
            .collect(Collectors.toSet());

        adapter.findSummaries(ids);

        provider.verify(3, postRequestedFor(
            urlEqualTo("/v1/products:batchGet")
        ));
    }
}
~~~

Include chunking tests: with 201 IDs and a cap of 100, the adapter must issue exactly 3 requests; with 100 IDs it must issue 1 request. Also test responses with missing IDs, unexpected IDs, unknown statuses, empty responses, and HTTP errors. These cases prove the adapter respects the contract rather than optimizing only the happy path.

### Performance Testing and Production Observability

Unit tests protect call counts inside a use case; integration tests verify real HTTP behavior against the contract. In production, track:

- Gateway calls per use case or trace.
- Average and p95 batch size, plus fraction of batches hitting the cap.
- Unique IDs versus total requested IDs.
- Cache hits/misses, timeouts, retries, and provider errors.
- Use case duration as a function of input list size.

A helpful metric is `gateway_calls_per_use_case`. If this grows nearly linearly with the number of orders or products, inspect loops and resolvers again. Never look solely at total requests per minute, because growing user traffic increases that too.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling gateway inside entity loop | N+1 requests and latency scaling with list size | Gather IDs and call batch port |
| Simply running N requests in parallel | Still generates N requests and can exceed rate limits | Prefer bulk API; if unavailable, cap concurrency |
| Keeping provider DTOs in application | External schema leaks into use cases | Map via adapter and output port |
| Unbounded batch size | Oversized requests, timeouts, or provider rejections | Chunk per published limit |
| Not deduplicating IDs | Fetches same data repeatedly | Use `Set` or distinct before calling |
| Assuming response always includes every ID | Missing data causes nulls or wrong results | Specify semantics for missing IDs |
| Caching without tenant/locale | Serves data from wrong context | Design complete cache keys |
| Using current catalog data for old invoices | Breaks historical accuracy | Store snapshot at transaction time |

## 10. Review Checklist

- [ ] Use case identifies what external data is actually needed and avoids calling the gateway for historical snapshots.
- [ ] Output port supports batching when business flows routinely need multiple resources.
- [ ] Use case gathers and deduplicates IDs before calling the port.
- [ ] Gateway is never called inside entity or resolver loops.
- [ ] Adapter chunks per provider limit and returns results indexed by ID.
- [ ] Rules for missing IDs, unexpected IDs, new enum values, and partial errors are defined.
- [ ] If no batch endpoint exists, concurrency, timeouts, and retries are bounded.
- [ ] Cache keys, TTL, and invalidation match tenant and freshness requirements.
- [ ] Unit tests verify port call counts; adapter tests verify HTTP request counts.
- [ ] Telemetry tracks call counts, batch sizes, latency, and errors per use case.

## 11. Practice Exercise

An order-history screen displays 25 orders. Each order averages 3 line items. Currently, the use case loads the orders and calls the Catalog API once per line item. There are 75 lines across only 18 distinct `ProductId`s. A new provider supports a batch endpoint accepting up to 10 IDs per request.

Propose a Clean Architecture refactoring.

In your solution:

1. Identify which data should be stored as a snapshot in `OrderLine` and which needs to be fetched from the live Catalog.
2. Design `ProductCatalogPort` to accept a set of IDs and return a map keyed by `ProductId`.
3. Describe how the use case gathers the 18 unique IDs and invokes the port outside the loop.
4. Calculate the number of HTTP requests required when the adapter chunks by up to 10 IDs.
5. Propose a unit test verifying one port call, a contract test verifying HTTP request count, and a test handling missing products.
6. State how to handle a provider offering only a single-item API, and explain why bounded concurrency does not eliminate N+1.

A sound design keeps gateway calls bounded by batch count, keeps internal contracts independent of the provider, and proves via tests that adding more orders does not cause the adapter to emit one request per line item.
