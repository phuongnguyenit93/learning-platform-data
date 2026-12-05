# BeforeBindCallback Before an Entity Is Converted to Write Parameters

## Objectives

After this lesson, you will be able to:

- Identify the exact point where `BeforeBindCallback` runs in the Spring Data Neo4j (SDN) write flow.
- Implement an imperative callback to inspect or normalize an entity before SDN maps it into write data.
- Return the same entity or a modified instance, including with immutable domain objects.
- Register callbacks as Spring beans and control execution order when multiple callbacks exist.
- Distinguish `BeforeBindCallback` from auditing, `AfterConvertCallback`, and application events.
- Choose the appropriate imperative or reactive callback.
- Test that normalized data is actually written to Neo4j.

## 1. Where does BeforeBindCallback sit in the write flow?

When an application calls `repository.save(entity)` or saves an entity through `Neo4jTemplate`, SDN must convert the domain object into data that can be bound to a Cypher statement. `BeforeBindCallback` is the extension point that allows the application to inspect or modify the domain object right before that mapping step.

Overview of the flow:

~~~mermaid
flowchart TD
    A["repository.save(entity) or Neo4jTemplate.save(entity)"] --> B["BeforeBindCallback.onBeforeBind(entity)"]
    B --> C["Neo4jEntityConverter converts entity to Map"]
    C --> D["SDN builds Cypher statement and parameters"]
    D --> E["Neo4j Java Driver executes"]
    E --> F["Neo4j persists nodes and relationships"]
~~~

The callback receives the domain object and returns a domain object. SDN uses the returned instance to create a `Map<String, Object>` record, and then uses that record to build parameters for the write statement.

Therefore, this callback is suitable for changes that need to appear in the persisted data, such as:

- Normalizing names or business codes.
- Generating search fields from existing fields.
- Checking an invariant before writing.
- Populating default values based on clear rules.
- Preparing metadata belonging to the entity itself.

The callback does not receive the Cypher parameter `Map` and does not construct Cypher statements directly. If you need control over the query, use repository queries, `Neo4jClient`, or `Neo4jTemplate` depending on the use case.

## 2. The BeforeBindCallback contract

The imperative interface resides in the package:

~~~java
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
~~~

Abbreviated signature:

~~~java
@FunctionalInterface
public interface BeforeBindCallback<T> extends EntityCallback<T> {

    T onBeforeBind(T entity);
}
~~~

Where:

- `T` is the domain entity type.
- `onBeforeBind` is invoked before the domain object is converted into a `Map`.
- The callback can return the same instance it received or a different updated instance.
- The returned instance is the one SDN uses to continue the write process.

If the entity is a mutable class with setters (for example `MutableProduct`), the callback can modify the instance in place:

~~~java
@Component
public class MutableProductBeforeBindCallback
        implements BeforeBindCallback<MutableProduct> {

    @Override
    public MutableProduct onBeforeBind(MutableProduct product) {
        product.setName(product.getName().trim());
        return product;
    }
}
~~~

For immutable entities, create and return a new instance. Never return `null`, because SDN needs a domain object to continue mapping.

## 3. Domain example: normalizing a Product name before saving

Suppose `Product` has two properties:

- `name`: display name.
- `normalizedName`: trimmed and lowercased name for searching.

Domain object:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public record Product(
    @Id String id,
    String name,
    String normalizedName
) {
}
~~~

Callback:

~~~java
import java.util.Locale;

import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
@Order(100)
public class NormalizeProductBeforeBind
        implements BeforeBindCallback<Product> {

    @Override
    public Product onBeforeBind(Product product) {
        if (product.name() == null || product.name().isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank"
            );
        }

        String displayName = product.name().trim();
        String normalizedName =
            displayName.toLowerCase(Locale.ROOT);

        return new Product(
            product.id(),
            displayName,
            normalizedName
        );
    }
}
~~~

This callback creates a new `Product` because a record is immutable. `name` has whitespace trimmed; `normalizedName` is computed from the normalized name.

When saving:

~~~java
Product product = new Product(
    "product-101",
    "  Graph Database  ",
    null
);

products.save(product);
~~~

SDN invokes the callback before mapping. The record used for writing has the following values:

| Property | Stored value |
|---|---|
| `id` | `product-101` |
| `name` | `Graph Database` |
| `normalizedName` | `graph database` |

The initial input does not need to compute `normalizedName` itself. This rule is centralized in one callback and applied every time a `Product` entity goes through SDN's write flow.

## 4. Registering a callback as a Spring bean

SDN automatically detects beans implementing `BeforeBindCallback<T>` in the `ApplicationContext`. You can register one using `@Component` as in the previous example or declare a bean in a `@Configuration` class:

~~~java
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

@Configuration
public class ProductCallbackConfiguration {

    @Bean
    BeforeBindCallback<Product> normalizeProduct() {
        return product -> {
            if (product.name() == null || product.name().isBlank()) {
                throw new IllegalArgumentException(
                    "Product name must not be blank"
                );
            }

            String displayName = product.name().trim();

            return new Product(
                product.id(),
                displayName,
                displayName.toLowerCase(Locale.ROOT)
            );
        };
    }
}
~~~

No separate annotation is required to enable callbacks. The requirement is that the callback must be registered as a bean in the Spring context used by SDN.

The generic type binds the callback to the corresponding domain type. A `BeforeBindCallback<Product>` callback is used for `Product`; avoid declaring overly broad callbacks if the logic is only meant for one specific entity.

## 5. Multiple callbacks and execution order

A domain type can have multiple callbacks. For example:

1. Normalize the name.
2. Generate a search key from the normalized name.
3. Validate data before mapping.

Declare the order using `@Order` or by implementing `Ordered`:

~~~java
@Component
@Order(100)
public class NormalizeProductCallback
        implements BeforeBindCallback<Product> {

    @Override
    public Product onBeforeBind(Product product) {
        String name = product.name().trim();

        return new Product(
            product.id(),
            name,
            name.toLowerCase(Locale.ROOT)
        );
    }
}
~~~

~~~java
@Component
@Order(200)
public class ValidateProductCallback
        implements BeforeBindCallback<Product> {

    @Override
    public Product onBeforeBind(Product product) {
        if (product.normalizedName() == null
                || product.normalizedName().isBlank()) {
            throw new IllegalArgumentException(
                "normalizedName is required"
            );
        }

        return product;
    }
}
~~~

A callback with a lower order value executes before one with a higher order value. Use explicit ordering when one callback depends on the result of a preceding callback.

Avoid creating multiple callbacks that modify the same property without an ordering rule. Otherwise, the final result depends on execution order and becomes difficult to test.

## 6. BeforeBindCallback and auditing

SDN supports auditing through Spring Data annotations:

- `@CreatedBy`
- `@CreatedDate`
- `@LastModifiedBy`
- `@LastModifiedDate`

Auditing can be enabled with `@EnableNeo4jAuditing`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing
public class Neo4jAuditingConfiguration {
}
~~~

Entity example:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class ProductAudit {

    @Id
    private String id;

    private String name;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant modifiedAt;

    // Constructors, getters, and setters omitted.
}
~~~

If using `@CreatedBy` or `@LastModifiedBy`, provide an `AuditorAware<T>` so SDN knows the current user. For reactive applications, use `ReactiveAuditorAware<T>` to retrieve the auditor within the reactive flow.

Auditing already has a dedicated callback. Therefore, you do not need to write a `BeforeBindCallback` manually just to set created or modified dates if the auditing feature meets your requirements.

Use custom callbacks for domain-specific rules; use auditing for creation and modification metadata managed according to Spring Data standards.

## 7. Distinguishing BeforeBindCallback from other extension points

| Extension point | Timing | Purpose |
|---|---|---|
| `BeforeBindCallback<T>` | Before the entity is converted into a `Map` for writing | Modify the domain object before mapping |
| `ReactiveBeforeBindCallback<T>` | Before mapping in a reactive flow | Modify the entity via a reactive pipeline |
| `AfterConvertCallback<T>` | After SDN hydrates the entity and its associations from a record | Enrich or adjust the entity after reading |
| Auditing callback | While preparing the entity for saving | Assign created/modified metadata |
| Spring application event | At the moment the event is published in the lifecycle | Notify other components about an application event |

`BeforeBindCallback` acts directly on the entity that SDN is about to map. It does not receive the converted record, nor is it a listener that runs after a database commit.

`AfterConvertCallback` is suitable when an entity needs processing after reading. It does not replace `BeforeBindCallback` for write data.

Application events are suitable for notifying other components. If the goal is to modify an entity in a deterministic order before persistence mapping occurs, an entity callback is the better choice. Application events can be processed asynchronously; you should not rely on an asynchronous listener to modify an entity before saving.

## 8. Imperative and reactive callbacks

SDN provides two separate interfaces:

- `BeforeBindCallback<T>` for imperative repositories/templates.
- `ReactiveBeforeBindCallback<T>` for reactive repositories/templates.

A reactive callback returns a `Publisher<T>`, typically implemented with `Mono<T>`:

~~~java
import java.util.Locale;

import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public class ReactiveProductBeforeBindCallback
        implements ReactiveBeforeBindCallback<Product> {

    @Override
    public Mono<Product> onBeforeBind(Product product) {
        if (product.name() == null || product.name().isBlank()) {
            return Mono.error(
                new IllegalArgumentException("Product name must not be blank")
            );
        }

        String displayName = product.name().trim();

        Product updated = new Product(
            product.id(),
            displayName,
            displayName.toLowerCase(Locale.ROOT)
        );

        return Mono.just(updated);
    }
}
~~~

Points to remember:

- Reactive callbacks execute within the reactive pipeline.
- Do not call `block()` to wait for results inside a reactive callback.
- Do not use an imperative callback in place of a reactive callback.
- If you need information from a reactive security context or another reactive source, compose publishers inside the callback instead of blocking the thread.
- Pure normalization logic can be shared between both implementations to avoid maintaining two different rules.

An application that only uses imperative repositories may only need `BeforeBindCallback`. Only register reactive callbacks when there is a reactive write flow to handle.

## 9. Limitations and what not to do inside a callback

`BeforeBindCallback` should focus on preparing the entity. Keep callbacks short, predictable, and free of external side effects.

| Task | Should it be in a callback? | Reason |
|---|---|---|
| Normalizing strings or codes | Yes | Pure, deterministic rule |
| Computing a search key from existing fields | Yes | Value is prepared before mapping |
| Checking entity invariants | Yes | Can reject invalid data before writing |
| Assigning deterministic default values | Yes | Provided rules are clear and do not overwrite valid data |
| Sending emails or to a message broker | No | These are side effects outside persistence |
| Calling HTTP APIs | No | Adds latency and creates network dependencies in the write flow |
| Calling `repository.save()` again | No | Can cause repeated callback invocations or recursion |
| Running another query to update the entity | Avoid | Introduces side effects in the callback and complicates transaction control |
| Blocking the reactive pipeline with `block()` | No | Negates the benefits of the reactive flow |

Important notes:

**Callbacks run on the entity write flow.** If the application executes a Cypher query directly via `Neo4jClient`, there is no domain entity being converted by SDN into a record through the save pipeline; therefore, do not expect `BeforeBindCallback` to handle that raw query.

**Do not generate random data or new timestamps every time unintentionally.** If a callback generates a UUID or reads the system clock on every save, the same entity could end up with different values across saves. Clarify whether the value is a new identifier, an update timestamp, or data that needs to remain stable.

**Do not change the identifier key unintentionally.** A callback can return a different instance, but it should not change the ID of an existing entity because SDN might treat it as a different entity or produce unexpected write behavior.

**Do not use callbacks as a substitute for API boundary validation.** Request validation, authorization checks, and input error reporting should happen at the appropriate layer. A callback can guard domain invariants right before mapping, but it should not become the sole place validating an entire request.

## 10. Testing callbacks in isolation

Unit tests verify transformation rules without needing a Spring context or a Neo4j server:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class NormalizeProductBeforeBindTest {

    private final NormalizeProductBeforeBind callback =
        new NormalizeProductBeforeBind();

    @Test
    void returnsNormalizedProduct() {
        Product input = new Product(
            "product-101",
            "  Graph Database  ",
            null
        );

        Product output = callback.onBeforeBind(input);

        assertThat(output.id()).isEqualTo("product-101");
        assertThat(output.name()).isEqualTo("Graph Database");
        assertThat(output.normalizedName())
            .isEqualTo("graph database");
    }

    @Test
    void rejectsBlankName() {
        Product input = new Product("product-102", "   ", null);

        assertThatThrownBy(() -> callback.onBeforeBind(input))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void doesNotMutateImmutableInput() {
        Product input = new Product(
            "product-103",
            "  Neo4j  ",
            null
        );

        callback.onBeforeBind(input);

        assertThat(input.name()).isEqualTo("  Neo4j  ");
        assertThat(input.normalizedName()).isNull();
    }
}
~~~

The last test confirms that the callback returns a new record without mutating the input instance. This is helpful for immutable domain objects.

If using mutable entities, explicitly test whether the callback mutates the instance in place or returns a new instance; do not let that behavior surprise calling code.

## 11. Integration testing through a repository

Unit tests only verify the callback logic. Integration tests must prove that SDN actually picks up the callback bean and uses its result when writing to Neo4j.

Repository used in the example:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository
        extends Neo4jRepository<Product, String> {
}
~~~

Example with repository and `Neo4jClient`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.neo4j.core.Neo4jClient;

@DataNeo4jTest
@Import(NormalizeProductBeforeBind.class)
class ProductBeforeBindIntegrationTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private Neo4jClient client;

    @Test
    void callbackValueIsTheValueStoredInNeo4j() {
        products.save(
            new Product(
                "product-201",
                "  Graph Database  ",
                null
            )
        );

        String storedName = client.query("""
                MATCH (p:Product {id: $id})
                RETURN p.name AS name
                """)
            .bind("product-201").to("id")
            .fetchAs(String.class)
            .one()
            .orElseThrow();

        String storedNormalizedName = client.query("""
                MATCH (p:Product {id: $id})
                RETURN p.normalizedName AS normalizedName
                """)
            .bind("product-201").to("id")
            .fetchAs(String.class)
            .one()
            .orElseThrow();

        assertThat(storedName).isEqualTo("Graph Database");
        assertThat(storedNormalizedName).isEqualTo("graph database");
    }
}
~~~

`@DataNeo4jTest` creates a test slice for repositories, templates, and clients. The test requires a Neo4j server, Testcontainers, or Neo4j Test Harness configured for the test environment; this annotation does not provide an embedded database on its own.

Use `Neo4jClient` in the test to read properties directly from the graph. This confirms that the value processed by the callback was genuinely written to Neo4j, rather than only checking the object on the Java side.

If you need to verify that the callback was invoked exactly once during a save, you can use a spy or a test callback that counts invocations. However, do not put mutable counters or side-effecting logging into production callbacks solely for testing.

## 12. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Callback is not invoked | Callback is not a Spring bean or targets the wrong domain type | Register the bean in `ApplicationContext` |
| Persisted data is not normalized | Callback returns the old instance or does not update the field to be written | Return the modified entity |
| Immutable entity remains unchanged | Callback computes values but discards the new instance | Create and return a new record/entity |
| Imperative callback does not run in reactive flow | Wrong callback type is being used | Implement `ReactiveBeforeBindCallback` |
| Callbacks run in unexpected order | Multiple callbacks exist without a declared order | Use `@Order` or `Ordered` |
| Property is overwritten multiple times | Multiple callbacks modify the same field | Assign clear responsibilities and declare order |
| Saving entity causes repeated callback invocations | Callback calls repository save again | Do not invoke persistence operations from a callback |
| Raw Cypher data bypasses callback | Query runs directly with `Neo4jClient` | Normalize input before querying or use the appropriate entity save path |
| Callback slows down the write flow | Making network, file, or unnecessary query calls | Keep callbacks pure and short |

## 13. Practice exercises

Build a callback for an `Article` entity with properties `id`, `title`, `normalizedTitle`, and `slug`.

Steps:

1. Create `Article` as a record or mutable class.
2. Write a `BeforeBindCallback<Article>` to trim `title` and generate `normalizedTitle`.
3. Generate `slug` from `normalizedTitle` using a simple rule, such as replacing spaces with hyphens.
4. Register the callback using `@Component` or `@Bean`.
5. Save `Article` via `Neo4jRepository`.
6. Use `Neo4jClient` to read the persisted properties directly.
7. Write unit tests for a null title, an empty string, and a title with extra whitespace.
8. Create a second callback and use `@Order` to ensure `slug` is computed after `normalizedTitle`.
9. If the application has a reactive repository, write a `ReactiveBeforeBindCallback<Article>` and verify the result in the reactive pipeline.
10. Enable auditing and compare auditing metadata with derived fields prepared by your callback.

Self-check questions:

- Does `BeforeBindCallback` run before or after the entity is converted into a `Map`?
- What data types does the callback accept and return?
- Why does an immutable entity require creating a new instance?
- How is a callback registered in the Spring context?
- When multiple callbacks target the same domain type, how do you control their order?
- Why does `BeforeBindCallback` not replace auditing?
- Can an imperative callback be used in place of a reactive callback?
- Why should you not send emails or call HTTP APIs inside a callback?
- How do you prove that the value returned by a callback was actually written to Neo4j?

## Conclusion

`BeforeBindCallback<T>` is a Spring Data Neo4j entity callback invoked before a domain object is converted into a `Map<String, Object>` to create write data. The callback can return the entity itself or a modified instance; SDN uses that instance to continue mapping and generate parameters for Cypher.

Register callbacks as Spring beans, use `@Order` or `Ordered` when explicit ordering is needed, and choose `ReactiveBeforeBindCallback` for reactive flows. Keep callbacks short, deterministic, and focused on entity normalization or validation. Use auditing for creation/modification metadata and use application events to notify other components. Combine unit tests with integration tests that read properties directly from Neo4j to verify that callbacks actually affect persisted data.

## References

- [Spring Data Neo4j 8.1.2 API: BeforeBindCallback](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j 8.1.2 API: ReactiveBeforeBindCallback](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/ReactiveBeforeBindCallback.html)
- [Spring Data Neo4j FAQ: Auditing and callbacks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Commons: Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)
