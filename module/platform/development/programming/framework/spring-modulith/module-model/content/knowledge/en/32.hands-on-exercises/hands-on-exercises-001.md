# Building a Spring Boot Application with Three Functional Modules

In this hands-on exercise, you will build a small e-commerce application using Spring Boot and Spring Modulith. The application has three application modules: catalog manages products, orders accepts customer orders, and inventory updates stock levels when receiving an order-placed event.

The goal is to organize the three capabilities into modules with clear boundaries inside a single Spring Boot application. The orders module uses the API exposed by catalog; the inventory module listens to events published by orders. Spring Modulith verifies that modules only depend on permitted APIs and that the dependency graph contains no cycles.

After completing this exercise, you will be able to:

- Create a Spring Boot project and add the appropriate Spring Modulith BOM and starters.
- Organize packages around three capabilities: catalog, orders, and inventory.
- Expose the Catalog API using a named interface.
- Expose the OrderPlaced event as an integration contract.
- Declare allowedDependencies to restrict which modules can be used.
- Connect modules using Spring beans and application events.
- Verify the dependency graph with ApplicationModules.verify().
- Write architecture tests, module integration tests, and end-to-end tests.

## 1. Problem Statement and Expected Outcome

The application simulates a simple order placement flow:

1. A customer sends a request to order a product.
2. The orders module looks up the product through the catalog API.
3. Orders generates an order ID, calculates the total amount, and publishes an OrderPlaced event.
4. The inventory module listens for the event, reserves the corresponding quantity, and records a reservation.
5. The API returns the order details; the inventory API reports the remaining quantity.

For example, catalog contains product book-1 priced at 19.90 and inventory initially has 20 units in stock. When ordering 2 units:

| Outcome | Expected value |
|---|---:|
| Product ID | book-1 |
| Quantity | 2 |
| Unit price | 19.90 |
| Order total | 39.80 |
| Stock before ordering | 20 |
| Stock after processing event | 18 |

In this exercise, product and inventory data are stored in memory to keep the focus on the module model and inter-module communication. When the application restarts, the demo data resets to its initial values.

## 2. Designing the Three Modules and Dependency Direction

Each module owns one capability:

| Module | Responsibility | Public contract |
|---|---|---|
| catalog | Look up product information and price | Named interface catalog::api |
| orders | Create orders and publish the OrderPlaced event | Root package API and named interface orders::events |
| inventory | Track remaining stock and reserve items on OrderPlaced | Root package API; no consuming modules in this exercise |

Code-level dependency direction:

~~~mermaid
flowchart LR
    inventory["inventory"] -->|"OrderPlaced event type"| orders["orders"]
    orders -->|"ProductCatalog API"| catalog["catalog"]
~~~

Arrows point from the source module to the target module it depends on. Therefore:

- orders depends on catalog because OrderService references ProductCatalog.
- inventory depends on orders because the listener references the OrderPlaced type.
- catalog does not depend on orders or inventory.

At runtime, the business flow publishes events in the opposite direction of one dependency edge: orders publishes OrderPlaced, and inventory receives the event. However, to compile the listener, inventory must reference the event type owned by orders, so the dependency graph has an edge inventory → orders. This distinction is important when reading the module graph.

The resulting graph is a DAG: inventory → orders → catalog. There is no dependency path leading back to the originating module.

## 3. Creating the Project and Declaring Dependencies

This example uses Java 17, Spring Boot 4.0.10, and Spring Modulith 2.2.0. Check the Spring Boot version against the Spring Modulith compatibility matrix if your project uses a different baseline.

Create a Maven project with the following initial structure:

~~~text
shop-modulith/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   └── resources/
    └── test/
        └── java/
~~~

Declare the BOM to manage versions consistently:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.0.10</version>
        <relativePath/>
    </parent>

    <groupId>com.acme</groupId>
    <artifactId>shop-modulith</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-modulith.version>2.2.0</spring-modulith.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.modulith</groupId>
                <artifactId>spring-modulith-bom</artifactId>
                <version>${spring-modulith.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-core</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-test</artifactId>
            <scope>test</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Role of each dependency:

- spring-boot-starter-webmvc provides Spring MVC and an embedded web server for the REST API.
- spring-modulith-starter-core provides the module model, annotations, and basic runtime support.
- spring-modulith-starter-test provides @ApplicationModuleTest, Scenario, and module testing utilities.
- spring-boot-starter-test provides JUnit, Mockito, AssertJ, and Spring Boot test support.

No database or event publication registry is needed for this version of the exercise. Events are sent and processed synchronously in the same process using Spring's ApplicationEventPublisher and @EventListener.

## 4. Creating the Spring Boot Application Class

Place the main class in the root package com.acme.shop. Module packages must be direct subpackages so the default direct-subpackages detection strategy recognizes them.

Create src/main/java/com/acme/shop/ShopApplication.java:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

Spring Modulith uses the package containing ShopApplication as the root. Because the three packages catalog, orders, and inventory sit directly beneath the root, they are detected as three application modules by default.

## 5. Building the catalog Module

Catalog owns product information. Other modules only need to know how to look up products and the returned data structure; they do not need to know how catalog stores its data.

Package organization:

~~~text
com.acme.shop.catalog
├── api
│   ├── package-info.java
│   ├── ProductCatalog.java
│   └── ProductDetails.java
└── internal
    └── InMemoryProductCatalog.java
~~~

Mark the api package as a named interface:

Create src/main/java/com/acme/shop/catalog/api/package-info.java:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.catalog.api;
~~~

Define the product data type in ProductDetails.java:

~~~java
package com.acme.shop.catalog.api;

import java.math.BigDecimal;

public record ProductDetails(
        String id,
        String name,
        BigDecimal unitPrice
) {
}
~~~

Define the lookup contract in ProductCatalog.java:

~~~java
package com.acme.shop.catalog.api;

import java.util.Optional;

public interface ProductCatalog {

    Optional<ProductDetails> findById(String productId);
}
~~~

Create the implementation in the internal package:

~~~java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductDetails;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.util.Map;
import java.util.Optional;

@Component
public class InMemoryProductCatalog implements ProductCatalog {

    private final Map<String, ProductDetails> products = Map.of(
            "book-1",
            new ProductDetails(
                    "book-1",
                    "Spring Modulith Workbook",
                    new BigDecimal("19.90")
            )
    );

    @Override
    public Optional<ProductDetails> findById(String productId) {
        return Optional.ofNullable(products.get(productId));
    }
}
~~~

The implementation is declared public so Spring can instantiate the bean, yet it remains inside the internal package. This package is not a named interface, so other modules are not allowed to reference the implementation type. Orders may only depend on ProductCatalog and ProductDetails via catalog::api; the orders module does not need to import InMemoryProductCatalog.

## 6. Building the orders Module

Orders accepts order requests, looks up products via the Catalog API, generates an order ID, and publishes an event. This module has two key integration points:

- Outgoing dependencies are restricted to catalog::api via allowedDependencies.
- The OrderPlaced event is exposed to the inventory module via the named interface events.

Package organization:

~~~text
com.acme.shop.orders
├── package-info.java
├── OrderService.java
├── OrderConfirmation.java
├── events
│   ├── package-info.java
│   └── OrderPlaced.java
└── web
    ├── OrderController.java
    └── PlaceOrderRequest.java
~~~

Declare that the module may only depend on catalog::api in src/main/java/com/acme/shop/orders/package-info.java:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
~~~

Define the event contract in src/main/java/com/acme/shop/orders/events/package-info.java:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

Create the OrderPlaced.java event:

~~~java
package com.acme.shop.orders.events;

public record OrderPlaced(
        String orderId,
        String productId,
        int quantity
) {
}
~~~

Create the order result in OrderConfirmation.java:

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;

public record OrderConfirmation(
        String orderId,
        String productId,
        String productName,
        int quantity,
        BigDecimal total
) {
}
~~~

Create OrderService.java:

~~~java
package com.acme.shop.orders;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductDetails;
import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.UUID;

@Service
public class OrderService {

    private final ProductCatalog catalog;
    private final ApplicationEventPublisher events;

    public OrderService(
            ProductCatalog catalog,
            ApplicationEventPublisher events
    ) {
        this.catalog = catalog;
        this.events = events;
    }

    public OrderConfirmation placeOrder(String productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        ProductDetails product = catalog.findById(productId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Unknown product: " + productId
                ));

        String orderId = UUID.randomUUID().toString();

        events.publishEvent(new OrderPlaced(
                orderId,
                product.id(),
                quantity
        ));

        BigDecimal total = product.unitPrice()
                .multiply(BigDecimal.valueOf(quantity));

        return new OrderConfirmation(
                orderId,
                product.id(),
                product.name(),
                quantity,
                total
        );
    }
}
~~~

OrderService depends only on the ProductCatalog interface. Spring injects the InMemoryProductCatalog implementation at runtime. OrderService has no knowledge of which package contains that implementation class.

The event is published after the product has been verified and the order ID generated. The event carries all the data inventory needs; the listener does not need to call back into OrderService to fetch order details.

Create the request DTO in PlaceOrderRequest.java:

~~~java
package com.acme.shop.orders.web;

public record PlaceOrderRequest(
        String productId,
        int quantity
) {
}
~~~

Create the REST controller in OrderController.java:

~~~java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderConfirmation;
import com.acme.shop.orders.OrderService;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    public OrderConfirmation place(@RequestBody PlaceOrderRequest request) {
        return orders.placeOrder(request.productId(), request.quantity());
    }
}
~~~

The controller resides in the web subpackage of the orders module. This is an internal implementation detail of the module, not a named interface for other modules.

## 7. Building the inventory Module

Inventory owns stock counts and reservations. This module does not call OrderService. It only listens to the OrderPlaced event exposed by orders.

Package organization:

~~~text
com.acme.shop.inventory
├── package-info.java
├── InventoryService.java
├── InventoryReservation.java
├── InventoryStatus.java
├── OrderPlacedListener.java
└── web
    └── InventoryController.java
~~~

Restrict inventory's dependencies to the named interface orders::events in src/main/java/com/acme/shop/inventory/package-info.java:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
~~~

Create InventoryReservation.java:

~~~java
package com.acme.shop.inventory;

public record InventoryReservation(
        String orderId,
        String productId,
        int quantity
) {
}
~~~

Create InventoryStatus.java:

~~~java
package com.acme.shop.inventory;

public record InventoryStatus(
        String productId,
        int availableQuantity
) {
}
~~~

Create InventoryService.java:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

@Service
public class InventoryService {

    private final Map<String, Integer> available = new ConcurrentHashMap<>(
            Map.of("book-1", 20)
    );

    private final Map<String, InventoryReservation> reservations =
            new ConcurrentHashMap<>();

    public void reserve(OrderPlaced event) {
        available.compute(event.productId(), (productId, current) -> {
            if (current == null) {
                throw new IllegalArgumentException(
                        "Unknown inventory item: " + productId
                );
            }

            if (current < event.quantity()) {
                throw new IllegalStateException("Insufficient stock");
            }

            return current - event.quantity();
        });

        reservations.put(
                event.orderId(),
                new InventoryReservation(
                        event.orderId(),
                        event.productId(),
                        event.quantity()
                )
        );
    }

    public Optional<InventoryReservation> findReservation(String orderId) {
        return Optional.ofNullable(reservations.get(orderId));
    }

    public InventoryStatus status(String productId) {
        return new InventoryStatus(
                productId,
                available.getOrDefault(productId, 0)
        );
    }
}
~~~

Create the listener in OrderPlacedListener.java:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final InventoryService inventory;

    OrderPlacedListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @EventListener
    public void on(OrderPlaced event) {
        inventory.reserve(event);
    }
}
~~~

The listener references only OrderPlaced—not OrderService, OrderController, or internal repositories of orders. That keeps the contract between the two modules at the event level.

InventoryService uses a Map to keep the example concise. This implementation does not handle idempotency for duplicate events, persist data durably, or coordinate transactions between orders and inventory. Treat this as a practice model for module boundaries; operational guarantees must be added when building production applications.

Create the REST controller in InventoryController.java:

~~~java
package com.acme.shop.inventory.web;

import com.acme.shop.inventory.InventoryService;
import com.acme.shop.inventory.InventoryStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/inventory")
public class InventoryController {

    private final InventoryService inventory;

    public InventoryController(InventoryService inventory) {
        this.inventory = inventory;
    }

    @GetMapping("/{productId}")
    public InventoryStatus getStatus(@PathVariable String productId) {
        return inventory.status(productId);
    }
}
~~~

Note on example scope: @EventListener processes events synchronously within the same process. This exercise does not configure an event publication registry, outbox, retries, or durable reservation storage. Those capabilities require dedicated persistence and event infrastructure when taking an application to production.

## 8. Checking the Package Tree Before Verification

After creating the classes, the main package tree should look like this:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── api
│   │   ├── package-info.java
│   │   ├── ProductCatalog.java
│   │   └── ProductDetails.java
│   └── internal
│       └── InMemoryProductCatalog.java
├── orders
│   ├── package-info.java
│   ├── OrderService.java
│   ├── OrderConfirmation.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── web
│       ├── OrderController.java
│       └── PlaceOrderRequest.java
└── inventory
    ├── package-info.java
    ├── InventoryService.java
    ├── InventoryReservation.java
    ├── InventoryStatus.java
    ├── OrderPlacedListener.java
    └── web
        └── InventoryController.java
~~~

Only the three direct packages catalog, orders, and inventory are detected as application modules. The packages api, internal, events, and web are subpackages inside their respective modules.

A module's root package is its default API (unnamed interface). Therefore, OrderService and OrderConfirmation in the orders root package, as well as InventoryService and the records in the inventory root package, are public types of their respective modules. The allowedDependencies attribute acts as an allowlist for outgoing dependencies of the declaring module; it does not block incoming dependencies from other modules. In this exercise, orders depends only on catalog::api and inventory depends only on orders::events. If you want to hide a service completely from the default API, move it into an internal subpackage and update imports within the same module. Catalog has no types in its root package; its API lives in the named interface api.

## 9. Writing an Architecture Test for the Module Model

Create src/test/java/com/acme/shop/ModuleStructureTests.java:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.assertj.core.api.Assertions.assertThat;

class ModuleStructureTests {

    @Test
    void detectsTheThreeFunctionalModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("inventory")).isPresent();

        modules.verify();
    }
}
~~~

The test verifies that the three modules are detected and calls verify() to check:

- The dependency graph has no cycles.
- orders only accesses the permitted API of catalog.
- inventory only accesses the named interface events of orders.
- No module references an internal package of another closed module.

If the test fails, read the error message to identify which type created the invalid edge or package access. Do not switch modules to OPEN just to silence errors; fix the imports and contracts between modules instead.

## 10. Writing a Module Integration Test for orders

Test orders in STANDALONE mode. This module needs ProductCatalog from another module, so use @MockitoBean to replace that dependency with a mock. The PublishedEvents parameter lets you verify events published during use-case execution without bootstrapping the catalog module.

Create src/test/java/com/acme/shop/orders/OrderModuleTests.java:

~~~java
package com.acme.shop.orders;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductDetails;
import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.math.BigDecimal;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderModuleTests {

    @MockitoBean
    ProductCatalog catalog;

    @Autowired
    OrderService orders;

    @Test
    void publishesOrderPlacedWhenOrderIsCreated(PublishedEvents events) {
        when(catalog.findById("book-1")).thenReturn(Optional.of(
                new ProductDetails(
                        "book-1",
                        "Spring Modulith Workbook",
                        new BigDecimal("19.90")
                )
        ));

        OrderConfirmation confirmation = orders.placeOrder("book-1", 2);

        assertThat(confirmation.total()).isEqualByComparingTo("39.80");

        var matchingEvents = events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, confirmation.orderId());

        assertThat(matchingEvents).hasSize(1);
    }
}
~~~

This test verifies that the orders module executes its use case and publishes the event according to contract. ProductCatalog is mocked because the test focuses solely on the orders module; the real catalog implementation does not need to be bootstrapped.

## 11. Writing a Module Integration Test for inventory

Test inventory in STANDALONE mode. The test publishes an event using ApplicationEventPublisher and verifies that the listener in the inventory module creates a reservation and reduces the remaining quantity. Because the listener uses synchronous @EventListener, state can be asserted immediately after publishEvent().

Create src/test/java/com/acme/shop/inventory/InventoryModuleTests.java:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired
    InventoryService inventory;

    @Autowired
    ApplicationEventPublisher events;

    @Test
    void reservesStockWhenOrderPlacedArrives() {
        events.publishEvent(new OrderPlaced("order-42", "book-1", 2));

        assertThat(inventory.findReservation("order-42")).isPresent();
        assertThat(inventory.status("book-1").availableQuantity())
                .isEqualTo(18);
    }
}
~~~

PublishedEvents is suited for asserting published events; ApplicationEventPublisher triggers the listener in the inventory test. If you upgrade the listener to asynchronous or transactional processing, you can use Scenario to wait for events or state changes. Scenario requires appropriate TransactionOperations and ApplicationEventProcessor beans; add transaction infrastructure when moving to that setup.

## 12. Writing an End-to-End Test Across All Three Modules

Architecture tests verify structure; module integration tests verify each module individually. Add an application-wide test to confirm that the orders → catalog flow and the orders → inventory event flow work together.

Create src/test/java/com/acme/shop/ShopFlowIntegrationTests.java:

~~~java
package com.acme.shop;

import com.acme.shop.inventory.InventoryService;
import com.acme.shop.orders.OrderConfirmation;
import com.acme.shop.orders.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ShopFlowIntegrationTests {

    @Autowired
    OrderService orders;

    @Autowired
    InventoryService inventory;

    @Test
    void placingAnOrderUpdatesInventory() {
        OrderConfirmation confirmation = orders.placeOrder("book-1", 2);

        assertThat(confirmation.total()).isEqualByComparingTo("39.80");
        assertThat(inventory.findReservation(confirmation.orderId())).isPresent();
        assertThat(inventory.status("book-1").availableQuantity()).isEqualTo(18);
    }
}
~~~

Because the event listener uses synchronous @EventListener, by the time placeOrder() returns, InventoryService has already processed the event. If you switch to an asynchronous listener, the test must wait for the state change rather than assuming the result is immediately available.

## 13. Running the Application and Testing the REST API

Run the tests:

~~~bash
mvn test
~~~

If all architecture tests and integration tests succeed, start the application:

~~~bash
mvn spring-boot:run
~~~

Send a request to place an order:

~~~bash
curl -X POST http://localhost:8080/orders -H "Content-Type: application/json" -d '{"productId":"book-1","quantity":2}'
~~~

The response looks like:

~~~json
{
  "orderId": "generated-order-id",
  "productId": "book-1",
  "productName": "Spring Modulith Workbook",
  "quantity": 2,
  "total": 39.80
}
~~~

Check the inventory stock:

~~~bash
curl http://localhost:8080/inventory/book-1
~~~

Expected result:

~~~json
{
  "productId": "book-1",
  "availableQuantity": 18
}
~~~

If you call POST one more time with quantity 1, the remaining stock becomes 17. If you send a nonexistent productId, OrderService returns a business error because catalog cannot find the product.

## 14. Reading the Module Graph and Comparing It with the Code

Once the modules are detected, the expected dependency graph is:

~~~mermaid
flowchart LR
    inventory["inventory"] -->|"orders::events"| orders["orders"]
    orders -->|"catalog::api"| catalog["catalog"]
~~~

| Edge | Type or contract creating the edge | Allowlist |
|---|---|---|
| orders → catalog | ProductCatalog, ProductDetails | catalog::api |
| inventory → orders | OrderPlaced event | orders::events |

There is no orders → inventory edge because orders does not import InventoryService and does not inject any inventory bean. Publishing events at runtime does not create a reverse code dependency from orders to inventory.

If you add an import from orders to InventoryService, Spring Modulith will detect a new edge. That would create an orders ↔ inventory cycle in the graph and cause verify() to fail. Keep communication strictly through one-way contracts.

## 15. Extension Exercises

After completing the basic version, try the following modifications:

1. **Add validation:** reject a quantity of 0 or less, check for an empty productId, and return appropriate HTTP errors.
2. **Add a named interface for the orders API:** expose a contract for querying orders, then restrict consumer modules with allowedDependencies.
3. **Add a payment module:** payment listens to OrderPlaced or OrderConfirmed events and creates a payment status. Update the graph so there is no dependency cycle.
4. **Test a boundary violation:** import InMemoryProductCatalog directly from orders. Run verify() and explain why access to the internal package is rejected.
5. **Test an allowlist violation:** create a type in orders that references another package in catalog outside catalog::api. Observe the error and switch the consumer back to the exposed API.
6. **Test a cycle:** create a reverse reference from catalog to orders. Observe the cycle error, then remove the reverse edge using a contract owned by the proper module.
7. **Upgrade event handling:** replace @EventListener with @ApplicationModuleListener and configure a JDBC or JPA publication registry to explore how Spring Modulith tracks event publications.
8. **Add persistence:** replace the Maps in catalog and inventory with repositories belonging to each respective module. Do not let other modules access those repositories directly.

## 16. Completion Criteria

- [ ] The Spring Boot project starts up cleanly.
- [ ] Exactly three application modules exist: catalog, orders, and inventory.
- [ ] Catalog exposes ProductCatalog through the named interface api.
- [ ] Orders depends only on catalog::api.
- [ ] Orders exposes OrderPlaced through the named interface events.
- [ ] Inventory depends only on orders::events.
- [ ] Inventory receives the event and updates the reservation.
- [ ] ApplicationModules.verify() completes without violations.
- [ ] OrderModuleTests verifies that the event is published.
- [ ] InventoryModuleTests verifies that the reservation is created.
- [ ] ShopFlowIntegrationTests verifies that the order placement flow updates inventory.
- [ ] The REST API returns the expected order and inventory responses.

## 17. Common Issues and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| One of the three modules is missing | Package is not placed directly under the root package | Place the module under com.acme.shop or adjust the detection strategy |
| ProductCatalog bean not found | Implementation is not component-scanned or lacks annotation | Place the implementation in a subpackage of catalog and register @Component |
| orders violates allowedDependencies | Importing a type from catalog.internal or a package other than api | Use only ProductCatalog and ProductDetails in catalog.api |
| inventory violates allowedDependencies | Listener references a type outside orders.events | Place the event contract in the named interface events and use the right package |
| verify() reports a cycle | Two modules reference each other's types or contracts | Trace the edge, pick a single API/event direction, and remove the reverse dependency |
| OrderModuleTests missing ProductCatalog bean | STANDALONE does not bootstrap the catalog module | Use @MockitoBean or choose a broader bootstrap mode when real integration is needed |
| Scenario does not receive event | Event type mismatch, listener not scanned, or test uses wrong module | Check test package, listener annotation, and event class |
| Stock does not change | Listener did not receive event or event contains a different productId | Check OrderPlacedListener and event payload |
| Tests pass but REST response fails | Malformed JSON request or nonexistent product data | Send the valid productId book-1 and a positive quantity |

## 18. Key Takeaways

A modular monolith can run inside a single Spring Boot application while still enforcing controlled module boundaries. In this hands-on exercise, catalog owns the ProductCatalog API; orders consumes that API and publishes OrderPlaced; inventory consumes the event to update stock. Named interfaces and allowedDependencies turn inter-module contracts into verifiable rules. ApplicationModules.verify() protects the dependency graph and package boundaries; module integration tests verify each module's behavior; and end-to-end tests verify the complete business flow.

## References

- [Spring Modulith 2.2 – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith 2.2 – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith 2.2 – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith 2.2 – Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith 2.2 – BOM and Artifact List](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Boot 4.0 – Developing Your First Application](https://docs.spring.io/spring-boot/4.0/tutorial/first-application/index.html)
