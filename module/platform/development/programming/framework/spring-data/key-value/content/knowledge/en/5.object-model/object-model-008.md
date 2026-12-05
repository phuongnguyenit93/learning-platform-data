# Designing Data Boundaries and Service-Layer Validation

In an application using Spring Data KeyValue, repositories help save and read entities by keyspace and ID. However, repositories should not become the sole place deciding which input data is accepted. A clean design separates data crossing the application boundary, business rules, and the persisted model.

For example, in a product-creation feature, data arriving from an HTTP request or an external message should be mapped into a command/DTO. The service layer validates the data and business rules, constructs a valid entity, and then invokes the repository. Organizing the flow this way ensures the same rules apply whether the operation comes from a REST API, a background job, a message consumer, or another execution path.

## 1. Defining Data Boundaries

The processing flow can be divided into four parts:

1. **Ingress boundary:** receives external data and maps it into a command or DTO. This data reflects the communication structure and does not necessarily match the entity.
2. **Service layer:** validates input data, applies business rules, checks authorization, and orchestrates the required operations.
3. **Entity:** represents the domain state to be persisted. The entity enforces core invariants so meaningless state cannot be constructed through valid domain entry points.
4. **Repository and adapter:** save, find, and delete data according to the Spring Data KeyValue contract. They form the storage-access boundary.

~~~mermaid
flowchart TD
    A[HTTP / Message / Job] --> B[Command DTO]
    B --> C[Service layer]
    C --> D[Bean Validation]
    D --> E[Business rules]
    E --> F[Valid entity]
    F --> G[ProductRepository]
    G --> H[KeyValueTemplate / Adapter]
    H --> I[(Keyspace and Map or other store)]
~~~

Do not reuse an entity as a request model merely because its fields resemble the incoming payload. Requests may carry communication-specific fields, whereas entities hold internal state or properties that clients must not control. A dedicated DTO limits which data external callers can alter.

## 2. KeyValue Entities Represent Managed Data

Spring Data KeyValue uses `@KeySpace` to identify the data group and `@Id` to mark the entity's identifier. The keyspace-and-ID pair determines an object's location in the storage model.

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("ID must not be blank");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Product name must not be blank");
        }
        if (price == null || price.signum() <= 0) {
            throw new IllegalArgumentException("Product price must be greater than 0");
        }

        this.id = id.trim();
        this.name = name.trim();
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

The constructor enforces the minimum invariants of `Product`. This acts as a domain safeguard: if another code path constructs a `Product` bypassing the command or service layer, the entity still rejects invalid states.

Checks inside the entity should focus on conditions that are always true for the entity itself, such as a non-blank ID, non-blank name, and positive price. Rules that depend on use-case context, caller permissions, or the state of multiple entities normally belong in the service layer.

The repository can be declared with `KeyValueRepository`:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

The repository provides save and retrieval operations. It does not decide on its own whether a request is valid under business rules.

## 3. Command DTOs Describe Input Data

A command describes the caller's intended action. For example, creating a product only needs an ID, a name, and a price:

~~~java
import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateProductCommand(
    @NotBlank
    String id,

    @NotBlank
    @Size(max = 120)
    String name,

    @NotNull
    @DecimalMin("0.01")
    BigDecimal price
) {
}
~~~

The annotations describe data constraints:

- `@NotBlank` requires the string to contain at least one non-whitespace character.
- `@Size(max = 120)` limits the length of the name.
- `@NotNull` requires a non-null value.
- `@DecimalMin("0.01")` requires a minimum decimal value of 0.01.

These annotations are metadata for Bean Validation. They are enforced only when a component invokes the validation engine, such as `Validator.validate(...)`, or when an integration point is configured to trigger validation. Simply placing annotations on a record or entity does not mean every repository save will automatically be validated.

## 4. Performing Validation in the Service Layer

The service layer is the right place to protect use cases from invalid inputs across different types of callers. The example below injects Jakarta `Validator`, validates the command before constructing the entity, and saves it:

~~~java
import java.util.HashSet;
import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;
    private final Validator validator;

    public ProductService(
            ProductRepository products,
            Validator validator) {
        this.products = products;
        this.validator = validator;
    }

    public Product create(CreateProductCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("Command must not be null");
        }

        Set<ConstraintViolation<CreateProductCommand>> violations =
            validator.validate(command);

        if (!violations.isEmpty()) {
            Set<ConstraintViolation<?>> allViolations =
                new HashSet<>(violations);
            throw new ConstraintViolationException(allViolations);
        }

        String id = command.id().trim();

        if (products.existsById(id)) {
            throw new IllegalStateException(
                "Product already exists with ID: " + id);
        }

        Product product = new Product(
            id,
            command.name().trim(),
            command.price()
        );

        return products.save(product);
    }
}
~~~

A Bean Validation provider must be on the classpath along with an injectable `Validator` bean. In a Spring Boot application, you can use the validation starter matching your Boot version. In a plain Spring application, configure the provider and validator according to your project's Jakarta Validation stack.

In the example, the service layer performs three steps in order:

1. Reject a null command.
2. Run Bean Validation and reject commands with constraint violations.
3. Enforce the use-case rule that the ID does not already exist, then construct and save the entity.

Checking `existsById` produces a clear error in typical scenarios. However, a check-then-save sequence does not by itself create an atomic uniqueness constraint. Two concurrent requests may both observe that the ID does not exist and both write. If uniqueness is strictly required in a multi-threaded or multi-instance environment, use atomic guarantees from the store or an appropriate coordination mechanism; do not rely solely on this check.

## 5. Dividing Rule Categories

Not every rule belongs in the same place. The table below helps decide where to enforce each check:

| Rule Type | Example | Appropriate Location |
|---|---|---|
| Data shape | Non-blank name, max length, valid price range | DTO/command via Bean Validation |
| Use-case rule | ID must not already be in use on creation | Service layer, paired with store atomicity guarantees if needed |
| Entity invariant | A Product always has an ID, name, and positive price | Entity constructor or domain methods |
| Access permission | Caller is authorized to edit products in their scope | Service layer or appropriate authorization mechanism |
| Storage constraint | Unique identifier, transactions, atomicity | Adapter/store if supported; verify actual limitations |

For instance, `@NotBlank` is well suited to checking that a name is non-blank before running a use case. By contrast, a rule like "this user may only edit products belonging to their store" requires user context and business state, so it cannot be expressed simply as an annotation on an entity.

Some rules may appear in multiple layers for different purposes. DTOs fail fast on bad inputs; entities protect invariants even when constructed via another code path. Such intentional overlap should not turn into duplicating the entire set of business rules across controllers, services, and repositories.

## 6. Validation in Controllers and Services

In a web application, a controller can use `@Valid` to validate a request body before calling a service:

~~~java
import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Product create(
            @Valid @RequestBody CreateProductCommand command) {
        return products.create(command);
    }
}
~~~

Controller-level validation is helpful because invalid requests can be rejected immediately at the HTTP boundary. However, services may also be invoked by message consumers, schedulers, tests, or other services. Therefore, if a use case requires all inputs to be validated, enforce checks in the service or configure an equivalent method-validation mechanism for every caller.

Two common ways to trigger validation:

- Call `Validator.validate(command)` directly inside the service, as shown earlier. This is explicit and does not depend on method-validation proxies.
- Use method validation with `@Validated` on the bean and `@Valid` on parameters, together with configured method-validation infrastructure. This is convenient when declaring constraints directly on method signatures, though it requires understanding how Spring proxies apply validation.

Do not assume `@Valid` on a controller automatically runs again when the service is called from elsewhere. Likewise, do not rely on annotations on an entity to conclude that `repository.save(entity)` necessarily runs Bean Validation.

## 7. Mapping Results Out of Entities

Entities are persistence and domain models. When returning data over an API, you can define a response DTO to control which fields are exposed:

~~~java
import java.math.BigDecimal;

public record ProductView(
    String id,
    String name,
    BigDecimal price
) {
}
~~~

The service or a mapper converts the entity into the response:

~~~java
public ProductView toView(Product product) {
    return new ProductView(
        product.getId(),
        product.getName(),
        product.getPrice()
    );
}
~~~

This prevents the storage structure from unintentionally becoming the API contract. When internal fields are added to the entity, the API does not automatically expose them. When the API changes, storage layout does not necessarily have to change.

In systems with legacy data or multiple application versions writing to the same store, also check whether records read back conform to current invariants. Validation at request-ingress time cannot repair old records already persisted earlier. You may need read-time validation, a migration workflow, or explicit handling policies for invalid legacy records.

## 8. Data Boundary Design Checklist

- [ ] Identify external inputs and create a dedicated command/DTO for the use case.
- [ ] Use Bean Validation for structural checks such as required fields, lengths, and value ranges.
- [ ] Enforce business rules and orchestrate operations in the service layer.
- [ ] Place always-true entity invariants inside constructors or domain methods.
- [ ] Keep repositories focused on storage operations by keyspace and ID.
- [ ] Do not assume `repository.save()` runs Bean Validation automatically.
- [ ] Check adapter concurrency limits if rules require atomicity.
- [ ] Map entities to response DTOs when exposing data externally.
- [ ] Have a strategy for handling legacy records that are no longer valid.

When boundaries are clearly separated, Spring Data KeyValue handles saving and retrieving entities, while the service layer controls which inputs are permitted into each use case. Entities guard core invariants, keeping persisted state more consistent even when the application has multiple ingestion paths.
