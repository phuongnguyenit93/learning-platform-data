# Data and contracts between layers

## Deciding when to use layer-specific data types versus shared types

In the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` — **Learning how to organize software using layered architecture** — data crosses multiple boundaries: from an HTTP request into the application, through the domain model, to the persistence structure; then results flow back to the client. Each layer has its own purpose and reasons to change, so a data type suited to one layer is not necessarily suited to another.

Deciding whether to use separate types or shared types is a decision about **contracts and coupling**. Creating separate types lets each layer protect its own representation and lifecycle, but introduces mapping and conversion code. Sharing reduces conversion, yet can force multiple layers to change together and leak details of one layer into another.

This lesson uses a product creation flow in Java/Spring to establish selection criteria. There is no rule that every layer must always have its own DTO, nor is there a rule that one class should be used across the entire system. Choose based on the meaning of the data, the boundaries to protect, and the practical cost of change.

## 1. One piece of data can have multiple representations

Suppose a client sends a request to create a product. At different boundaries, the system may need the following types:

| Data type | Typical owning layer | Purpose |
| --- | --- | --- |
| HTTP request/response DTO | Presentation | Represents the communication contract with the client, JSON format, and API version |
| Command/query/result model | Application | Represents the input and result of a use case |
| Entity, value object, domain service | Domain | Protects business concepts and rules |
| Persistence entity/row | Data access | Represents the schema, relationships, and how the ORM or SQL stores data |

These types may contain some fields with similar names but do not carry the same meaning. For instance, `price` in the request is raw data sent by the client; `Money` in the domain is a validated monetary value carrying rules about amount and currency; `price_amount` in the table is a storage column. Having similar names or values does not make them the same contract.

A data type should be treated as a contract when another party relies on its structure, meaning, and rules. When sharing a single class, all parties depend on that contract and may be affected whenever the class changes.

## 2. When should each layer use its own types?

Create separate types when layers have different reasons to change, semantics, or constraints. Several key indicators:

### External contracts need independent stability

A public API may need to preserve field names, nested structures, and compatibility rules while the domain model or database schema evolves. `CreateProductRequest` and `ProductJpaEntity` should not become one class merely because both have `name` and `price`.

### Each layer needs different data

The client only needs the product ID, name, and display price; the use case may additionally require the requester, operation source, or audit metadata; the domain model may require status, policies, and value objects; the persistence entity may require foreign keys, audit columns, and a version field for optimistic locking.

### Validation rules differ

Presentation validates input structure and format—for example, ensuring a name field is not blank or a monetary string can be parsed as a number. Domain validates business invariants—for instance, price must be non-negative, currency must be valid, or a product cannot be activated when required information is missing. The persistence layer enforces schema constraints. These checks can complement one another, but request validation should never be treated as the sole protection for the domain.

### Avoiding framework or technology coupling

If the domain model carries Jackson or JPA annotations, or structures from a web library, framework changes can leak into business logic. A persistence entity often needs specific constructors, ORM relationships, annotations, and state management; a domain model may need an immutable API and methods that guard invariants.

### Security or data restriction requirements

Do not return an entire internal object to the client if it contains private data, administrative fields, or technical details. Response DTOs allow explicitly exposing only permitted fields and prevent accidentally leaking newly added fields on internal models.

### Independent evolution or versioning is needed

The API may keep `displayName` while the domain uses `name`; the schema may store `product_name`. Each side has its own history and pace of change. Separate types establish explicit translation points so a change on one side does not force every layer to change simultaneously.

## 3. When can data types be shared?

Sharing can make sense when parties genuinely share the same semantics, the same lifecycle, and the same change expectations. For example:

- An immutable value object such as `Money`, `EmailAddress`, or `ProductId` used between application and domain within the same internal boundary.
- A small, stable result type containing no framework details and holding the exact same meaning for all consumers.
- A simple CRUD application whose domain model and persistence entity are nearly identical, with no need for independent change or complex APIs.
- An internal event contract co-owned by parties and versioned under a clear agreement.

Before sharing, ask yourself:

1. Do the layers genuinely understand the data fields with the exact same meaning?
2. Can the parties accept the same pace of change and the same compatibility rules?
3. Is this type independent of any single layer's framework, schema, or protocol?
4. Would sharing this type expose sensitive fields or internal details?
5. Is the cost of mapping if separated greater than the independence benefits gained?

If the answers show a stable contract and uniform semantics, sharing can reduce boilerplate without creating significant coupling. If only the field names or current structure match, that is not a strong enough reason to share.

## 4. Example: product creation flow with separate types at boundaries

A product creation API might accept a name, price, and currency. Presentation uses a request DTO to describe the HTTP protocol:

```java
public record CreateProductRequest(
    @NotBlank String name,
    @NotNull @PositiveOrZero BigDecimal amount,
    @NotBlank String currency
) {}
```

The controller converts HTTP data into an application command. The command reflects the information needed to execute the use case, without JSON annotations or structure:

```java
public record CreateProductCommand(
    String name,
    BigDecimal amount,
    String currency
) {}
```

```java
@RestController
class ProductController {
    private final CreateProductService createProduct;

    ProductController(CreateProductService createProduct) {
        this.createProduct = createProduct;
    }

    @PostMapping("/products")
    ResponseEntity<CreateProductResponse> create(
            @Valid @RequestBody CreateProductRequest request) {
        var command = new CreateProductCommand(
            request.name(), request.amount(), request.currency());
        var result = createProduct.handle(command);
        var response = new CreateProductResponse(
            result.id().value().toString(), result.name(),
            result.amount(), result.currency());
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

The application service orchestrates the use case and creates the domain model; the persistence contract used by the application can be declared as follows:

```java
public interface ProductRepository {
    void save(Product product);
}
```

The service creates the domain model and invokes that contract:

```java
public record CreateProductResult(
    ProductId id,
    String name,
    BigDecimal amount,
    String currency
) {}

@Service
class CreateProductService {
    private final ProductRepository products;

    CreateProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    CreateProductResult handle(CreateProductCommand command) {
        var product = Product.create(
            command.name(),
            Money.of(command.amount(), command.currency()));
        products.save(product);
        return new CreateProductResult(
            product.id(), product.name(),
            product.price().amount(), product.price().currency());
    }
}
```

The data adapter converts the domain model into a persistence entity. `ProductRepository` is the contract used by the application; `JpaProductRepository` implements the contract and works with Spring Data JPA:

```java
@Entity
@Table(name = "products")
class ProductJpaEntity {
    @Id
    private UUID id;
    private String name;
    private BigDecimal amount;
    private String currency;

    protected ProductJpaEntity() { }

    static ProductJpaEntity fromDomain(Product product) {
        var row = new ProductJpaEntity();
        row.id = product.id().value();
        row.name = product.name();
        row.amount = product.price().amount();
        row.currency = product.price().currency();
        return row;
    }
}
```

`CreateProductResponse` is the response type intended for the client:

```java
public record CreateProductResponse(
    String id,
    String name,
    BigDecimal amount,
    String currency
) {}
```

These code snippets illustrate structure and mapping, omitting imports, constructors, repository implementations, and domain model details to focus on contracts. In a real application, you must clearly define how `ProductId` is created, the rules of `Money`, identifier generation, and error handling. `@PositiveOrZero` on the request only validates HTTP input; `Money.of` or `Product.create` must still enforce invariants so other callers cannot create invalid data.

The conversion flow can be summarized as:

```text
HTTP JSON
   |
   v
CreateProductRequest       (Presentation)
   | mapping
   v
CreateProductCommand       (Application)
   | use case / factory
   v
Product + Money            (Domain)
   | repository port
   v
ProductJpaEntity           (Data Access)
   |
   v
Database

Result flows back through CreateProductResult -> CreateProductResponse -> HTTP JSON
```

Each type may share only a subset of similar fields, yet each protects a distinct contract. If the HTTP field name changes from `amount` to `price`, the domain and schema do not need to change; if the schema changes how money is stored, the API response can remain unchanged.

## 5. Where should mapping live?

Mapping should reside at the boundary where two representations meet, and the party owning that boundary is responsible for the conversion:

| Conversion | Typically suitable location | Reason |
| --- | --- | --- |
| HTTP request DTO -> application command | Controller or presentation mapper | Tied to protocol and API structure |
| Application command -> domain object | Application service or domain factory/constructor | Application orchestrates; domain protects invariants during object creation |
| Domain object <-> persistence entity | Data repository/adapter | Hides schema, ORM, and storage details |
| Application result -> HTTP response DTO | Controller or presentation mapper | Selects data and format exposed to the client |

There is no need to create a separate mapper class for every pair of types. Simple mappings of a few fields can be written directly at the boundary for readability. When mappings become complex, repetitive, or carry specific rules, a dedicated mapper makes responsibilities clearer. Whether using MapStruct or another library, keep mapping ownership clear and test critical conversions.

## 6. Risks of over-sharing

### One class becomes the contract for too many layers

If `Product` simultaneously serves as the request DTO, domain model, JPA entity, and response JSON, changing one field can impact the API, business logic, schema, and serialization. Jackson or JPA annotations can also make the domain model depend on frameworks.

### Data and access leaks

When returning a domain object or persistence entity directly, a newly added internal field may accidentally appear in JSON. Response DTOs enable intentionally exposing only permitted fields.

### Changes in one layer break another

The schema might need normalization or relationship changes while the API does not need to change. If layers share the same entity, persistence refactoring can force changes to controllers or clients.

### Shared data types become a dumping ground

A `common` module containing DTOs, entities, requests, responses, helpers, and framework types for all layers easily turns into a broad shared dependency. Only share types that have stable semantics and clear ownership; do not lump classes into one place merely to avoid mapping.

## 7. Risks of over-separating types

Creating many identical types also has costs:

- Long mapping code that is easy to forget updating when adding fields.
- Structurally duplicate types with no semantic difference force readers to navigate across many files.
- Converting through multiple DTO layers can increase complexity without establishing real boundaries.
- If every layer defines a type for the same contract without independent evolution needs, changes must be updated manually in multiple places.

Therefore, do not create new types just to make package names look symmetrical. Separate when the new type represents a distinct contract, semantics, lifecycle, or reason to change. If two sides co-own a stable concept without pulling in unwanted dependencies, sharing can be the simpler choice.

## 8. How to make decisions in a project

When adding a data type or considering reusing an existing class, follow these steps in order:

1. Identify the sender and receiver of the data; note which boundary is being bridged.
2. Describe the meaning of each field in each side's context rather than only comparing Java names and types.
3. Check differences in validation, security, serialization, persistence, and lifecycle.
4. Estimate the likelihood that the sides will need to evolve independently in the near future.
5. If separating, place the mapping at the boundary and test critical conversions.
6. If sharing, identify the contract owner, scope of use, and compatibility rules.

| Situation | Usually reasonable choice | Things to keep in mind |
| --- | --- | --- |
| Public API and domain model have different lifecycles | Use separate request/response DTOs | Keep API stable, do not leak internal fields |
| Domain model and JPA entity have separate mappings, annotations, or evolving schemas | Separate the persistence entity | Incurs mapping and mapping test costs |
| Application and domain share an immutable value object with the same semantics | Can be shared | Do not let the value object pull in frameworks or reverse dependencies |
| Small CRUD app with simple model and low likelihood of independent evolution | Can share model with persistence | Explicitly accept coupling and control API data |
| Two DTOs share a few fields but have different purposes and rules | Keep separate types | Structural overlap does not mean contract overlap |

## 9. Testing contracts and mappings

When using separate types, tests should focus on what can go wrong at boundaries:

- Controller tests verify the request DTO accepts the right format, input validation works, and the response contains only public fields.
- Application tests verify the command triggers business behavior and the result contains required data.
- Mapper tests verify amounts, currencies, identifiers, statuses, and null values are converted properly.
- Repository integration tests verify persistence entities are saved and restored back into domain models accurately.
- API compatibility or contract tests verify DTO changes do not break clients under version commitments.

There is no need to test every getter/setter or every trivial assignment. Prioritize conversions with rules, error-prone fields, sensitive data, and contracts used by many parties.

## Self-check

1. Do two classes sharing fields `name` and `price` provide enough reason to share them? What else needs to be considered?
2. Why should HTTP request DTOs and persistence entities typically be two separate types?
3. Under what conditions can an immutable value object like `Money` be shared between application and domain?
4. Where should mapping from a domain model to a JPA entity reside, and why?
5. When does the cost of creating separate DTOs and mappings outweigh the isolation benefits they provide?
