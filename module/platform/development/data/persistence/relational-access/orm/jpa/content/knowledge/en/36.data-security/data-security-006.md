# Using DTOs for Inbound and Outbound Data

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge group:** Data Security

A JPA entity is designed to describe and manage persisted data, whereas the data an application **allows clients to send in or receive back** is an entirely different contract. If an API accepts entities directly or serializes entities as responses, internal attributes such as **ownerId**, **role**, **passwordHash**, **internalCost**, **deleted**, **version**, **audit metadata**, and lazy associations can unintentionally become part of the public API. That is the root cause of many security flaws: **mass assignment/overposting**, personal data leaks, internal identifier exposure, modifying fields without permission, overly broad graph serialization, and unintended queries.

A **Data Transfer Object (DTO)** is a data structure dedicated to a communication boundary. In a JPA application, it is usually best to use at least two groups of DTOs:

- **Input DTOs:** accept only the fields the caller is permitted to supply for a specific use case, such as `CreateProductRequest` and `UpdateProductPriceRequest`.
- **Output DTOs:** emit only the fields the caller is permitted to see, such as `ProductPublicResponse` and `ProductAdminResponse`.

An API to create a product should accept:

~~~json
{
  "name": "Mechanical Keyboard",
  "sku": "KB-001",
  "price": 1290000.00
}
~~~

rather than the entire storage object:

~~~json
{
  "id": 9001,
  "name": "Mechanical Keyboard",
  "sku": "KB-001",
  "price": 1290000.00,
  "internalCost": 650000.00,
  "ownerTenantId": "another-tenant",
  "approved": true,
  "deleted": false,
  "createdBy": "administrator",
  "version": 43
}
~~~

Even if a client tries to send these sensitive fields, the API must never automatically turn them into entity write permissions. A solid design pairs **DTO allowlists + domain methods + authorization + database constraints** across their respective layers.

This lesson covers **why JPA entities must not be API contracts**, how to design and map input/output DTOs, data validation, preventing overposting and data leaks, handling lazy associations/projections, multi-tenancy, partial updates, concurrency, mapping tools, performance, testing, and common mistakes.

## 1. Assign the right roles: Entity, DTO, and Domain

### 1.1. JPA entities serve persistence

Entities may contain:
- Table/column mappings via `@Entity`, `@Table`, `@Column`;
- `@Id`, `@GeneratedValue`, and `@Version`;
- `@ManyToOne`, `@OneToMany`, `@ManyToMany` relationships;
- Lazy proxies and collections;
- Technical fields: `deletedAt`, `createdBy`, `internalStatus`;
- Invariants and domain methods;
- Metadata for auditing, indexing, or schema.

These characteristics are valuable in the persistence layer, yet **do not mean clients need to see or be allowed to modify them**.

### 1.2. DTOs serve use cases and contracts

Example of different DTOs for one `Product` entity:

~~~text
                   Product entity
                  /      |       \
                 /       |        \
                v        v         v
    CreateProductRequest  UpdatePriceRequest  ProductPublicResponse
       client → API          client → API          API → client

                                              ProductAdminResponse
                                                  API → admin
~~~

Even though they access the same `Product`, each DTO has its own scope. Field names, data types, validation, and detail level can vary by permission and use case.

### 1.3. DTOs do not have to be mutable classes

With Java 17+, records can be used:

~~~java
public record CreateProductRequest(
    String name,
    String sku,
    BigDecimal price
) {}
~~~

With frameworks capable of binding records, records are concise and keep DTO state immutable at the reference level. However:
- A record does not automatically guarantee data validity;
- Nested objects/collections can still be mutable;
- A record does not automatically authorize callers;
- Never keep passwords/plain secrets indefinitely in records just because they are immutable.

In older Java/framework versions, DTOs can be classes with fields/getters/setters/constructors.

### 1.4. Why do entities and DTOs evolve at different paces?

Adding `internalRiskScore` to the schema does not mean the public API should expose it. Conversely, renaming an API field `displayPrice` may be purely a presentation change without renaming database column `price`.

Separating entities and DTOs helps:
- Prevent leaking new fields by default;
- Version the API independently of schema;
- Enforce read/write permissions per use case;
- Reduce serialization of lazy relations;
- Simplify validation/error contracts;
- Optimize query projections;
- Ease security reviews when fields are added.

### 1.5. A DTO is not encryption

A DTO is an **explicit definition of data crossing a boundary**, not automatic encryption, hashing, masking, or authorization. If a DTO contains `passwordHash` or someone else's data, using a record does not stop leaks. Security comes from **picking the right fields, verifying permissions, checking context, and withholding out-of-scope data**.

## 2. Running example model: Product in a multi-tenant system

For illustration, consider a catalog system holding customer data, public selling prices, and information restricted to management staff.

### 2.1. Product entity

~~~java
package com.example.catalog.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_products_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Version
    private Long version;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal sellingPrice;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal internalCost;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private ProductStatus status;

    @Column(nullable = false)
    private boolean deleted;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant updatedAt;

    protected Product() {}

    public Product(
            String tenantId,
            String name,
            String sku,
            BigDecimal sellingPrice,
            BigDecimal internalCost,
            Instant now) {

        this.tenantId = Objects.requireNonNull(tenantId);
        this.name = requireText(name, "name");
        this.sku = requireText(sku, "sku");
        changeSellingPrice(sellingPrice);
        this.internalCost = requireNonnegative(
            internalCost, "internalCost"
        );
        this.status = ProductStatus.DRAFT;
        this.deleted = false;
        this.createdAt = Objects.requireNonNull(now);
        this.updatedAt = now;
    }

    private static String requireText(
            String value, String field) {

        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field);
        }
        return value.trim();
    }

    private static BigDecimal requireNonnegative(
            BigDecimal value, String field) {

        if (value == null || value.signum() < 0) {
            throw new IllegalArgumentException(field);
        }
        return value;
    }

    public void rename(String nextName, Instant now) {
        this.name = requireText(nextName, "name");
        this.updatedAt = now;
    }

    public void changeSellingPrice(
            BigDecimal nextPrice) {
        this.sellingPrice = requireNonnegative(
            nextPrice, "sellingPrice"
        );
    }

    public void activate(Instant now) {
        if (sellingPrice.signum() <= 0) {
            throw new IllegalStateException(
                "Product needs a positive price to activate"
            );
        }
        this.status = ProductStatus.ACTIVE;
        this.updatedAt = now;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getTenantId() { return tenantId; }
    public String getName() { return name; }
    public String getSku() { return sku; }
    public BigDecimal getSellingPrice() { return sellingPrice; }
    public BigDecimal getInternalCost() { return internalCost; }
    public ProductStatus getStatus() { return status; }
    public boolean isDeleted() { return deleted; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
}
~~~

Enum:

~~~java
public enum ProductStatus {
    DRAFT,
    ACTIVE,
    ARCHIVED
}
~~~

This is an illustrative entity. Real systems still need complete transaction policies, audit handling, precision/scale, unique constraints, domain lifecycles, and schema migrations. The security point is that **tenantId**, **internalCost**, **deleted**, **version**, and internal status details do not all belong on the public API.

### 2.2. Database constraints are still needed

Conceptual PostgreSQL DDL example:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    name VARCHAR(200) NOT NULL,
    sku VARCHAR(64) NOT NULL,
    selling_price NUMERIC(19,2) NOT NULL,
    internal_cost NUMERIC(19,2) NOT NULL,
    status VARCHAR(24) NOT NULL,
    deleted BOOLEAN NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,

    CONSTRAINT uk_products_tenant_sku
        UNIQUE (tenant_id, sku),

    CONSTRAINT ck_products_selling_price
        CHECK (selling_price >= 0),

    CONSTRAINT ck_products_internal_cost
        CHECK (internal_cost >= 0)
);
~~~

SQL column names in the example must match the effective JPA naming strategy or `@Column` mappings; DDL requires real migrations and DB/provider version specifics.

**DTO validation does not replace database NOT NULL/CHECK/UNIQUE/FK**, especially when SQL jobs or writers outside JPA exist.

### 2.3. Required DTO classes

We can split into:
- **CreateProductRequest:** `name`, `sku`, `sellingPrice`.
- **UpdateProductPriceRequest:** `sellingPrice`.
- **ProductPublicResponse:** `id`, `name`, `sku`, `sellingPrice`.
- **ProductManagementResponse:** `id`, `name`, `sku`, `sellingPrice`, `status`, `updatedAt`, `version`.
- **ProductCostResponse:** `internalCost`, present only in a use case for authorized roles.

Do not create a single shared “FullProductDto” containing all fields and hope every controller remembers to hide what should stay private.

## 3. Biggest threat when accepting entities: mass assignment/overposting

**Mass assignment** happens when an application automatically binds multiple fields from external input onto a storage object without allowlist control. In many cases this causes **Broken Object Property Level Authorization**.

### 3.1. API accepting an entity directly

A dangerous controller:

~~~java
@PostMapping("/products")
public Product create(@RequestBody Product product) {
    return repository.save(product);
}
~~~

Clients can try sending:

~~~json
{
  "name": "Keyboard",
  "sku": "KB-001",
  "sellingPrice": 1000,
  "internalCost": 0,
  "tenantId": "tenant-victim",
  "status": "ACTIVE",
  "deleted": false,
  "version": 0
}
~~~

Even if some fields are marked `insertable=false`/`updatable=false` by JPA, that **must not be treated as an authorization layer**. Object binding, domain callbacks, cascades, and other write paths can still cause side effects or unintended state changes.

### 3.2. `@Column(updatable=false)` does not replace an input DTO

~~~java
@Column(updatable = false)
private String tenantId;
~~~

This setting controls whether the provider includes the column in SQL UPDATEs; it does not:
- Authenticate the tenant from the user;
- Prevent the client from setting the field on the Java object;
- Protect INSERTs if `insertable` remains true;
- Stop other endpoints from mishandling the field;
- Check whether the caller may edit the Product.

**Authorization must be a server-side business decision**, not delegated to a persistence mapping flag.

### 3.3. Safe way: DTO allowlist

~~~java
public record CreateProductRequest(
    String name,
    String sku,
    BigDecimal sellingPrice
) {}
~~~

Only three fields are declared for the create use case. **`tenantId`** comes from the authenticated context, **`internalCost`** from a separate management workflow or policy, **`status`** is decided by the domain, and **`version`** is managed by JPA.

### 3.4. Do not use `BeanUtils.copyProperties` broadly

Dangerous:

~~~java
BeanUtils.copyProperties(request, managedProduct);
~~~

if a generic request DTO holds many fields and the tool copies by property name. Elsewhere in code, an automatic mapper could copy **`ownerId`**, **`approved`**, **`deleted`**, or associations if mapping rules are uncontrolled.

Even when the request currently lacks sensitive fields, **adding a new property later** can silently alter the behavior of a “copy all” mapper.

### 3.5. Allowlist instead of denylist

Denylist: “Copy everything except `passwordHash`, `tenantId`, `internalCost`.” When the entity adds a new field `bankAccount`, a developer may forget to update the denylist.

Allowlist: “Create uses only `name`, `sku`, `sellingPrice`.” New fields **never cross the API** by default until explicitly designed and reviewed.

### 3.6. Never simply omit fields from an HTML form

Even if the frontend does not display `status` or `ownerTenantId`, clients can craft arbitrary JSON payloads. The server must enforce **allowed fields** independently of the UI.

### 3.7. Do not derive permissions from a client-supplied role

Never accept:

~~~json
{
  "requestedRole": "ADMIN",
  "tenantId": "tenant-victim"
}
~~~

and treat those two fields as authorization. Effective role/tenant must come from a server-trusted authentication/authorization context verified against policy.

## 4. Data leaks when returning JPA entities directly

### 4.1. Entity-returning responses can grow fields over time

~~~java
@GetMapping("/products/{id}")
public Product get(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
~~~

Initially `Product` had only `id`/`name`/`price`. Six months later, the entity adds:
- `internalCost`;
- `vendorDiscount`;
- `supplierAccount`;
- `auditInternalNote`.

If the serializer picks up the new getters automatically, **the response expands unintentionally** without anyone touching the controller. That is a data exposure risk.

### 4.2. `@JsonIgnore` is only a serialization-layer mitigation

You can add:

~~~java
@JsonIgnore
private BigDecimal internalCost;
~~~

yet that:
- Couples the entity to one serializer;
- Fails to define distinct clear views (public/admin/internal);
- Can diverge between the JSON serializer and other event serializers;
- Does not protect input binding without separate policies;
- Is fragile under refactors/annotations/mixins.

**Explicit response DTOs** are usually a far clearer boundary to review.

### 4.3. Serialization can trigger lazy queries

If `Product` has lazy `Category` and `OrderLines`, a serializer walking getters can:
- Issue unpredictable extra SQL;
- Cause N+1 queries;
- Access collections holding sensitive data;
- Throw `LazyInitializationException` after the transaction;
- Create infinite reference loops in bidirectional relations.

DTO mapping/projection selects the exact fields to return and fetches data before the response phase.

### 4.4. “Entity loaded” does not mean “permitted to return everything”

A repository may read a row to run business logic while the API caller is allowed to see only a few fields. Enforce **property-level visibility policies**; DTOs restrict the projection, while authorization ensures the caller may access the row/operation.

### 4.5. Example of response scopes

Public:

~~~json
{
  "id": 42,
  "name": "Keyboard",
  "sku": "KB-001",
  "sellingPrice": 1290000.00
}
~~~

Management:

~~~json
{
  "id": 42,
  "name": "Keyboard",
  "sku": "KB-001",
  "sellingPrice": 1290000.00,
  "status": "DRAFT",
  "version": 4,
  "updatedAt": "2026-11-15T03:00:00Z"
}
~~~

Cost review (only when authorized):

~~~json
{
  "id": 42,
  "internalCost": 650000.00,
  "currency": "VND"
}
~~~

These DTOs represent three separate contracts. A token permitted to view selling price does not automatically gain permission to view `internalCost` just because it shares the same Product ID.

## 5. Designing Input DTOs per action

Do not use a single request DTO for creating, repricing, changing status, deleting, and viewing a Product. Each use case has **distinct write permissions, validation, and workflows**.

### 5.1. `CreateProductRequest`

~~~java
package com.example.catalog.api.dto;

import jakarta.validation.constraints.*;
import java.math.BigDecimal;

public record CreateProductRequest(

    @NotBlank
    @Size(max = 200)
    String name,

    @NotBlank
    @Pattern(regexp = "[A-Z0-9-]{3,64}")
    String sku,

    @NotNull
    @PositiveOrZero
    @Digits(integer = 17, fraction = 2)
    BigDecimal sellingPrice
) {}
~~~

Meaning:
- Clients can supply only `name`, `sku`, `sellingPrice` per DTO contract.
- Excludes **`id`**, **`tenantId`**, **`internalCost`**, **`status`**, **`deleted`**, **`version`**.
- `@PositiveOrZero` does not forbid null on its own, so `@NotNull` is needed when price is required.
- `@NotBlank` forbids null, empty strings, and whitespace-only strings.
- `@Digits` constrains fractional digits, yet must align with database precision/scale and monetary rounding policies.

Validation must reflect real requirements; for example, price 0 may be valid in `DRAFT`, while `ACTIVE` requires a positive price.

### 5.2. `UpdateProductPriceRequest`

~~~java
public record UpdateProductPriceRequest(
    @NotNull
    @PositiveOrZero
    @Digits(integer = 17, fraction = 2)
    BigDecimal sellingPrice
) {}
~~~

The DTO omits `name`, `sku`, `internalCost`, and `status`. An endpoint using only this DTO keeps a narrow write path: **changing selling price**.

### 5.3. `RenameProductRequest`

~~~java
public record RenameProductRequest(
    @NotBlank
    @Size(max = 200)
    String name
) {}
~~~

Splitting DTOs by command clarifies audits, prevents accidental price resets, and simplifies permission checks.

### 5.4. Activation is an action, not editing an arbitrary enum

Design:

~~~text
POST /products/{id}/activate
~~~

The client requests activation, while the server checks:
1. Caller has permission to activate;
2. Product belongs to the permitted tenant;
3. Current state is eligible;
4. Current price is positive;
5. Approval workflow if any.

Then the service calls domain method **`product.activate(now)`**. There is no need to accept raw `status="ACTIVE"` and copy it straight onto the entity.

### 5.5. Reference ID fields also need authorization

A structurally valid field:

~~~json
{
  "categoryId": 500
}
~~~

can still be unauthorized if Category#500 belongs to another tenant. `@NotNull`/`@Positive` do not verify whether Category belongs to the caller's tenant. The application service must load/reference Category under the proper tenant and visibility policy.

### 5.6. Dedicated DTOs for internal jobs

A system may use:
- `CreateProductRequest` for the public API;
- `ImportProductCommand` for ETL;
- `AdminCorrectProductRequest` for administration.

Internal jobs must also validate data and enforce authorization/scope where appropriate; “internal” does not mean every payload is trustworthy.

## 6. Designing Output DTOs by audience

### 6.1. Public response

~~~java
package com.example.catalog.api.dto;

import java.math.BigDecimal;

public record ProductPublicResponse(
    Long id,
    String name,
    String sku,
    BigDecimal sellingPrice
) {}
~~~

This DTO omits `internalCost`, `tenantId`, `deleted`, and `version`.

### 6.2. Management response

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record ProductManagementResponse(
    Long id,
    String name,
    String sku,
    BigDecimal sellingPrice,
    String status,
    Long version,
    Instant updatedAt
) {}
~~~

`ManagementResponse` is returned only after verifying management permission. `version` can support an optimistic concurrency contract, yet clients must never arbitrarily overwrite JPA's version field.

### 6.3. Cost response

~~~java
public record ProductCostResponse(
    Long id,
    BigDecimal internalCost
) {}
~~~

This endpoint requires a dedicated permission such as `PRODUCT_COST_READ`. The mere existence of a DTO does not grant every caller access to internal costs.

### 6.4. Data minimization principle

Never put `passwordHash`, API key digests, reset tokens, refresh tokens, private keys, or unrelated personal data into DTOs just because they sit on the entity. Even admins do not automatically need to see high-risk fields.

### 6.5. Having a DTO does not make things safe on its own

If `ProductPublicResponse` is built from another tenant's `Product`, it is still a data leak. Combine:
- Authentication;
- Object-level authorization;
- Property-level authorization;
- Tenant/resource scoping;
- Explicit response mapping;
- Tests for both allowed and denied callers.

## 7. Explicit mapping to restrict fields

### 7.1. Entity → public response

~~~java
public final class ProductPublicMapper {

    private ProductPublicMapper() {}

    public static ProductPublicResponse toResponse(
            Product entity) {

        return new ProductPublicResponse(
            entity.getId(),
            entity.getName(),
            entity.getSku(),
            entity.getSellingPrice()
        );
    }
}
~~~

This is an **explicit allowlist**. If the entity adds `getInternalCost()`, the response does not emit the new field automatically.

### 7.2. Entity → management response

~~~java
public final class ProductManagementMapper {

    private ProductManagementMapper() {}

    public static ProductManagementResponse toResponse(
            Product entity) {

        return new ProductManagementResponse(
            entity.getId(),
            entity.getName(),
            entity.getSku(),
            entity.getSellingPrice(),
            entity.getStatus().name(),
            entity.getVersion(),
            entity.getUpdatedAt()
        );
    }
}
~~~

A mapper is not an authorization engine. Call this mapper only inside use cases already authorized to return management information.

### 7.3. Input DTO → domain action

~~~java
public Product createProduct(
        CreateProductRequest request,
        String authorizedTenantId,
        BigDecimal trustedInternalCost,
        Instant now) {

    return new Product(
        authorizedTenantId,
        request.name(),
        request.sku(),
        request.sellingPrice(),
        trustedInternalCost,
        now
    );
}
~~~

`TenantId` comes from a verified authenticated context. `InternalCost` comes from an authorized server-side policy/internal source, not public JSON.

### 7.4. Updating a managed entity via domain method

~~~java
Product product = repository
    .findByIdAndTenantIdAndDeletedFalse(
        productId,
        authenticatedTenantId
    )
    .orElseThrow(ProductNotFoundException::new);

product.changeSellingPrice(
    request.sellingPrice()
);
~~~

This mutates the exact single attribute on a **managed entity**. Never build a detached `Product` from a client-supplied ID and merge all fields just to update one value.

### 7.5. Version and concurrency contract

An application can read the current version and compare it with the client's expected version:

~~~java
if (!Objects.equals(
        product.getVersion(),
        expectedVersion)) {

    throw new ProductVersionConflictException();
}
~~~

This early check **does not replace** optimistic locking at JPA flush/commit because state can change concurrently right after the check. Expected version is a concurrency precondition, not permission to edit the JPA version column.

### 7.6. Avoid blanket property copying

~~~java
BeanUtils.copyProperties(request, managedProduct);
~~~

can cause fields outside the use case to be written if the request class grows later. With MapStruct or other mapping frameworks, design explicit allowlists/update methods; never rely on an exclude-list easily forgotten when adding fields.

## 8. Controller: accept DTO, validate, call service, return DTO

Example using Spring Boot 3, Spring Web, and Jakarta Validation. Referenced classes/services are explained below; adjust imports to your real packages.

### 8.1. POST and GET

~~~java
@RestController
@RequestMapping("/products")
public class ProductController {

    private final CreateProductService createService;
    private final ProductReader reader;

    public ProductController(
            CreateProductService createService,
            ProductReader reader) {
        this.createService = createService;
        this.reader = reader;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ProductPublicResponse create(
            @Valid @RequestBody CreateProductRequest request) {

        return createService.create(request);
    }

    @GetMapping("/{id}")
    public ProductPublicResponse get(
            @PathVariable Long id) {
        return reader.findPublicById(id);
    }
}
~~~

Two principles:
- Never accept **`@RequestBody Product` entity**.
- Never return **`Product` entity** directly from the controller.

### 8.2. What does `@Valid` do?

When Jakarta Bean Validation is integrated:
1. Spring binds JSON into `CreateProductRequest`;
2. Evaluates the DTO's constraints;
3. On violation, triggers request binding/validation error handling;
4. If valid, calls the service.

However, **`@Valid` does not authorize creating a Product**, does not pick the tenant automatically, and does not prevent concurrent `UNIQUE` races from other transactions. DTOs and validation are only two layers of a security architecture.

### 8.3. Error responses must also not leak entities

If the success path returns DTOs while the exception handler serializes `Throwable`/SQL parameters, data still leaks. Error handlers should return only **error codes, safe descriptions, and correlation IDs**, never publicly serializing entities or stack traces.

### 8.4. API versions can evolve independently of database schema

API v1 uses `sellingPrice`, while API v2 adds `currency` or `priceBreakdown`. There is no need to rename JPA entity properties or SQL columns whenever response representations change. Separating DTOs lets API contracts evolve intentionally.

## 9. Application service: authorize before querying/writing

DTOs **do not replace authorization**. The service must verify caller, tenant, resource ownership, and operation.

### 9.1. Illustrative `CreateProductService`

~~~java
@Service
public class CreateProductService {

    private final ProductJpaRepository repository;
    private final TenantContext tenantContext;
    private final InternalCostPolicy costPolicy;
    private final Clock clock;

    public CreateProductService(
            ProductJpaRepository repository,
            TenantContext tenantContext,
            InternalCostPolicy costPolicy,
            Clock clock) {

        this.repository = repository;
        this.tenantContext = tenantContext;
        this.costPolicy = costPolicy;
        this.clock = clock;
    }

    @Transactional
    public ProductPublicResponse create(
            CreateProductRequest request) {

        String tenantId =
            tenantContext.requireAuthorizedTenant(
                "PRODUCT_CREATE"
            );

        BigDecimal trustedCost =
            costPolicy.initialCostForDraft(tenantId);

        Product product = new Product(
            tenantId,
            request.name(),
            request.sku(),
            request.sellingPrice(),
            trustedCost,
            clock.instant()
        );

        repository.save(product);

        return ProductPublicMapper.toResponse(product);
    }
}
~~~

**`TenantContext`**, **`InternalCostPolicy`**, and the repository are application-defined dependencies; the snippet illustrates boundaries rather than a compile-ready project without implementations.

**Transaction note:** With standard Spring `@Transactional`, commit happens after the method body returns. If a `UNIQUE` constraint fails at commit, the exception must be handled at the outer boundary. Never treat the method body returning as proof the commit succeeded.

### 9.2. `TenantContext` must be trustworthy

Tenant context can derive from:
- Authenticated principal;
- Token claims after verifying signature, issuer, audience, and expiry;
- Verified session;
- Authenticated internal service identity.

**Never take raw `tenantId` from JSON** as a basis to write to an arbitrary tenant.

### 9.3. Tenant-scoped queries

~~~java
public interface ProductJpaRepository
        extends JpaRepository<Product, Long> {

    Optional<Product> findByIdAndTenantIdAndDeletedFalse(
        Long id,
        String tenantId
    );
}
~~~

A read service must:
- Check `PRODUCT_READ` permission;
- Resolve the permitted tenant;
- Query by ID, `tenantId`, and `deleted=false`;
- Map to public DTO;
- Return not-found/forbidden per security policy without leaking other tenants.

Never call `findById(id)` and serialize the object before verifying ownership.

### 9.4. Object-level authorization, IDOR, and BOLA

If Product#42 belongs to Tenant A and Product#43 belongs to Tenant B, user A changing the URL from 42 to 43 must never receive B's data. This is **Broken Object Level Authorization**, not just a serializer concern.

DTOs restrict fields, yet do not block accessing the wrong object. Query scoping and authorization must stop unauthorized access even when the response contains only ID and name.

### 9.5. Property-level authorization

Someone with `PRODUCT_READ` may view `sellingPrice` without having `PRODUCT_COST_READ`. Someone with `PRODUCT_PRICE_UPDATE` does not automatically get to edit `internalCost` or `status`.

Coordinated design:
- Separate permissions per endpoint;
- Request DTO contains exact writable fields;
- Output DTO contains exact readable fields;
- Service verifies permission per resource;
- Positive and negative authorization tests.

### 9.6. Viewing an object does not permit all operations

A user permitted to view their tenant's Product may lack permission to delete it. Both **row-level access** and **action-level permissions** matter.

### 9.7. Distinguishing 403 and 404

When an object exists yet the caller is barred from seeing it, the API may return 403 or 404 to hide existence per security policy. Never tell unauthorized callers “Product 43 with SKU X belongs to Tenant B”.

## 10. Update DTOs: edit only permitted fields

### 10.1. Accepting an entity in PUT/PATCH is risky

Dangerous:

~~~java
@PutMapping("/{id}")
public Product update(
        @PathVariable Long id,
        @RequestBody Product input) {

    input.setId(id);
    return repository.save(input);
}
~~~

Risks:
- Client controls unauthorized fields;
- Omitted fields may turn into null/defaults;
- Merging a detached entity can overwrite state;
- Tenant/owner/status can be tampered with;
- Associations can be altered via nested objects;
- Optimistic locking gets mishandled.

### 10.2. Updating one field inside a transaction

~~~java
@Transactional
public ProductPublicResponse updatePrice(
        long productId,
        UpdateProductPriceRequest request) {

    String tenantId = tenantContext
        .requireAuthorizedTenant("PRODUCT_PRICE_UPDATE");

    Product product = repository
        .findByIdAndTenantIdAndDeletedFalse(
            productId, tenantId
        )
        .orElseThrow(ProductNotFoundException::new);

    product.changeSellingPrice(
        request.sellingPrice()
    );

    return ProductPublicMapper.toResponse(product);
}
~~~

`Product` is a managed entity. JPA dirty checking syncs changes per transaction/flush policy; there is no need to construct a detached entity from JSON and merge.

### 10.3. Status changes must go through domain transitions

If `status` requires an approval workflow, never call `setStatus(request.status())` from raw input. Use `activate()`, `archive()`, `restore()` with authorization and business invariants.

### 10.4. Narrow input DTOs support auditing

An endpoint changing only `sellingPrice` can audit:
- Operation `PRODUCT_PRICE_UPDATE`;
- Product ID;
- Actor ID from authenticated context;
- Old/new price if policy allows;
- Timestamp and request ID.

No need to log the entire `Product` entity or unrelated raw request fields.

### 10.5. Never merge client-sent nested graphs

Dangerous:

~~~json
{
  "name": "Product",
  "category": {
    "id": 8,
    "tenantId": "another-tenant",
    "approved": true
  }
}
~~~

Instead, the DTO takes `categoryId`. The service loads `Category` by ID and authorized tenant, then assigns the managed association per policy.

## 11. PATCH: distinguishing absent fields, null, and values

A partial update problem: **omitting a field** differs from **sending null to clear a field**, and also differs from **sending a new value**.

### 11.1. Three distinct payloads

Omitting `name`:

~~~json
{
  "sellingPrice": 150000.00
}
~~~

Sending `name` as null:

~~~json
{
  "name": null
}
~~~

Sending a new `name`:

~~~json
{
  "name": "New Keyboard"
}
~~~

If using a record:

~~~java
public record PatchProductRequest(
    String name,
    BigDecimal sellingPrice
) {}
~~~

standard JSON binding may produce Java `null` for both an **absent field** and an **explicit null**. Such a DTO record does not preserve presence information automatically.

### 11.2. Does null mean unchanged or clear?

If Product has an optional `description`:
- Field absent: keep unchanged;
- `description=null`: clear description;
- `description` has string: replace description.

A mapper:

~~~java
if (request.description() != null) {
    product.changeDescription(request.description());
}
~~~

does not support clearing `description` via null. That is not automatically wrong, yet must match the API contract.

### 11.3. Ways to represent presence

Options include:
- **JSON Merge Patch** per RFC 7396;
- **JSON Patch** per RFC 6902;
- Wrapper representing absent/null/value;
- DTO with a `clearDescription` flag;
- Dedicated action endpoint to clear description.

Pick semantics that are clear, easy to validate, and testable.

### 11.4. JSON Merge Patch

JSON Merge Patch treats absent members as untouched and null members as removed from the document:

~~~json
{
  "description": null
}
~~~

When translating onto a JPA entity:
1. Check content type/parser;
2. Restrict writable paths;
3. Authorize per operation/property;
4. Validate final state;
5. Invoke domain methods;
6. Never reflection-copy arbitrary fields from patch onto entity.

A patch targeting `tenantId`/`status`/`internalCost` must never apply just because the JSON syntax is valid.

### 11.5. JSON Patch requires a path allowlist

Valid for one use case:

~~~json
[
  {
    "op": "replace",
    "path": "/sellingPrice",
    "value": 150000.00
  }
]
~~~

Forbidden:

~~~json
[
  {
    "op": "replace",
    "path": "/tenantId",
    "value": "tenant-victim"
  },
  {
    "op": "replace",
    "path": "/deleted",
    "value": false
  }
]
~~~

Allowed patch paths are a **write-permission allowlist**, not whatever the patch engine happens to support.

### 11.6. Validate whole state after patching

Price 0 may satisfy `@PositiveOrZero` yet be invalid when Product is `ACTIVE` and the domain requires a positive price. Check domain invariants against the **overall state**, not only DTO fields.

### 11.7. PUT also must not write internal fields

PUT is typically replacement per public API contract, covering only **writable public properties**. HTTP PUT grants no right to overwrite `tenantId`, `version`, or `internalCost`.

## 12. Protecting against mass assignment during JSON deserialization

### 12.1. Do not trust the frontend

The frontend hiding `role` or `tenantId` does not stop clients from crafting JSON with those fields. The server must bind to a specific DTO type, use allowlisted fields only, and check authorization.

### 12.2. Unknown JSON properties: reject or ignore?

Client sends:

~~~json
{
  "name": "Keyboard",
  "sku": "KB-001",
  "sellingPrice": 1000,
  "approved": true
}
~~~

Two policies:
- **Reject unknown fields:** return an error, making misuse/probing easy to spot;
- **Ignore unknown fields:** supports forward compatibility in some APIs.

Either way, `approved` must never become a writable entity property automatically. Configure the JSON mapper/framework policy deliberately and test it.

### 12.3. Jackson annotations do not replace DTOs

`@JsonIgnore`, `@JsonProperty(access = READ_ONLY)`, `@JsonView`, and `@JsonIgnoreProperties` can help control serialization/binding, yet:
- Couple persistence entities to a serializer;
- Scale poorly across multiple audiences;
- Fail to protect writers outside JSON;
- Break easily under config/mixins/refactors;
- Do not replace object/property authorization.

Explicit DTOs are usually easier to review when sensitive fields exist.

### 12.4. Denylists easily miss new fields

An exclude-list “copy all except `passwordHash`/`tenantId`” can miss `newSecurityFlag`, `approvedBy`, or `bankAccount` added later. An allowlist on the mapper keeps new fields **unexposed and non-writable** until explicitly decided.

### 12.5. Limit request size and nested graph depth

Clients can send tens of thousands of nested objects, arrays, or huge strings, exhausting resources during parsing, validation, cascades, and SQL. Enforce:
- Request body size limits;
- Max collection sizes;
- Max nesting depth if supported by the parser;
- Bean Validation `@Size`;
- Business batch limits;
- Rate limiting/quotas;
- Never deserialize recursive JPA graphs directly.

### 12.6. Negative overposting test

An HTTP test should attempt sending `id`, `tenantId`, `internalCost`, `status`, `deleted`, `version`, and unauthorized nested associations. After the request, inspect the database via a trusted context to confirm security fields **did not change** and responses do not leak them.

### 12.7. Admin DTOs still require separate permissions

`AdminUpdateProductRequest` having `internalCost` does not mean anyone reaching `/admin` may edit it. The service must verify permissions and record audits per business policy.

## 13. Input DTO validation: necessary, not sufficient

### 13.1. Jakarta Bean Validation

~~~java
public record ProductInput(
    @NotBlank
    @Size(max = 200)
    String name,

    @NotBlank
    @Pattern(regexp = "[A-Z0-9-]{3,64}")
    String sku,

    @NotNull
    @PositiveOrZero
    @Digits(integer = 17, fraction = 2)
    BigDecimal sellingPrice
) {}
~~~

At the HTTP boundary use `@Valid`; in application/internal pipelines use `Validator`:

~~~java
Set<ConstraintViolation<ProductInput>> errors =
    validator.validate(input);
~~~

`Validator.validate` returns a **set of violations**; it does not verify whether the caller is allowed to create a Product.

### 13.2. Choose semantically accurate constraints

| Requirement | Common Bean Validation | Note |
|---|---|---|
| Non-null | `@NotNull` | Does not forbid empty strings |
| Non-whitespace string | `@NotBlank` | Fits names/SKUs |
| Text/collection length | `@Size` | Keep server-side bounds |
| Non-negative number | `@PositiveOrZero` | Add `@NotNull` when required |
| Greater than 0 | `@Positive` | Still needs `@NotNull` against null |
| Integer range | `@Min`/`@Max` | Check data type |
| `BigDecimal` digits | `@Digits` | Does not define rounding |
| Character pattern | `@Pattern` | Does not replace authorization |
| Nested DTO | `@Valid` on nested property | Control graph size |
| Email syntax | `@Email` | Does not prove email ownership |
| Cross-field rule | Class-level/domain invariant | Validate holistic state |

### 13.3. Valid structure can still violate permissions

`categoryId=123` is a positive number yet Category#123 may belong to another tenant. Validation is not tasked with verifying authorization. The application must query the reference within the permitted scope.

### 13.4. Database constraints are still required

DTO `@NotNull`/`@PositiveOrZero` do not replace SQL `NOT NULL`/`CHECK`. A JDBC/ETL writer or migration can bypass Java validation. A DB `UNIQUE` constraint prevents concurrent duplicate SKUs.

### 13.5. Normalization requires its own policy

For SKU:
- Trim?
- Uppercase?
- Which Unicode normalization?
- Is DB collation case-sensitive?
- Block control characters or excessive length?

Input DTO validation, domain normalization, and DB unique indexes must align. Never let one endpoint uppercase SKU while a batch import stores lowercase, creating business duplicates.

### 13.6. Validation layers

~~~text
HTTP JSON / queue message
           |
           v
Input DTO constraints
           |
           v
Application authorization
           |
           v
Domain invariants / methods
           |
           v
JPA Bean Validation callbacks (if configured)
           |
           v
Database constraints
           |
           v
COMMIT
~~~

Each layer has its own scope. If a layer rejects data, transaction outcomes and exceptions must be handled per policy.

### 13.7. Do not serialize `invalidValue` indiscriminately

Jakarta `ConstraintViolation` can carry `invalidValue`. For passwords, tokens, or PII, logging/returning raw violations can expose data. Return field name, error code, and a safe message.

### 13.8. Create, Update, and Activate can use separate DTOs

Validation groups can be used, yet per-use-case DTOs expose exactly which fields are writable and are usually easier to review than one massive input class.

## 14. Nested DTOs and JPA relationships

### 14.1. Entity graph is not a JSON graph

Suppose Product has:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "category_id")
private Category category;

@OneToMany(mappedBy = "product")
private List<ProductImage> images;
~~~

Returning the entity can make a serializer traverse `Category`, then `Category.products`, then `Product`..., causing recursive serialization, N+1 queries, or leaking unintended data.

### 14.2. Nested output DTO

~~~java
public record ProductDetailResponse(
    Long id,
    String name,
    BigDecimal sellingPrice,
    CategoryBriefResponse category,
    List<ProductImageResponse> images
) {}

public record CategoryBriefResponse(
    Long id,
    String name
) {}

public record ProductImageResponse(
    Long id,
    String url,
    int displayOrder
) {}
~~~

Include only necessary fields. If Category has `internalNote` or supplier contracts, nested DTOs do not expose them by default.

### 14.3. Nested input does not require a nested entity

~~~java
public record CreateProductWithCategoryRequest(
    @NotBlank String name,
    @NotBlank String sku,
    @NotNull @PositiveOrZero BigDecimal price,
    @NotNull Long categoryId
) {}
~~~

Service:
1. Resolve authorized tenant;
2. Query `Category` by ID and tenant scope;
3. Confirm `Category` is active/usable;
4. Create `Product` and assign `Category` via domain method;
5. Persist inside transaction.

Never deserialize a `Category` with client-supplied owner/status and merge it.

### 14.4. Prevent IDOR on every nested reference

`categoryId`, `supplierId`, `imageId`, `warehouseId`, and `assignedUserId` can all be indirect object references. Check permissions and tenant on **every relation added, replaced, or removed**.

### 14.5. Avoid circular serialization

A has B, B has A. The DTO can let A carry `BBriefResponse`, while `BBriefResponse` holds only `id`/`name` without a collection of A. Never serialize the full persistence graph.

### 14.6. `LazyInitializationException` signals unclear boundaries

If a controller returns an entity after the transaction closes, a serializer hitting a lazy relation can fail. Enabling Open Session in View is not the default fix: it hides N+1 queries and lets the view layer hit the DB uncontrollably.

Query the exact data, map to DTOs inside the right boundary, and never let JSON serializers walk entity graphs arbitrarily.

### 14.7. Mappers can also trigger N+1

~~~java
new ProductDetailResponse(
    product.getId(),
    product.getName(),
    product.getSellingPrice(),
    mapCategory(product.getCategory()),
    mapImages(product.getImages())
);
~~~

When `Category`/`Images` are lazy, getters can trigger extra SELECTs. DTO mapping bounds output, yet **does not optimize SQL automatically**. Design fetch plans or projections matching the response shape.

### 14.8. Paginating nested collections

If a Product has 10,000 images, do not dump all of them into a default response. Provide a paginated images endpoint or enforce clear item caps.

### 14.9. Output URLs also need a policy

If `ProductImage.url` originates from input:
- Validate scheme/host as needed;
- Never return long-lived tokens/internal storage URLs improperly;
- If signing temporary URLs, set TTL/scope;
- Avoid logging secrets in query strings;
- Never server-side fetch user-supplied URLs without SSRF protections.

DTOs pick fields; they do not validate URLs or content access rights automatically.

## 15. Direct projections: reading only the fields to return

For lists of many Products, hydrating full entities before mapping to DTOs can be wasteful. JPA can use **constructor projections** selecting only response fields.

### 15.1. JPQL constructor projection

~~~java
public record ProductListItemResponse(
    Long id,
    String name,
    BigDecimal sellingPrice
) {}
~~~

JPQL:

~~~java
List<ProductListItemResponse> items =
    em.createQuery(
        """
        select new com.example.catalog.api.dto.ProductListItemResponse(
            p.id, p.name, p.sellingPrice
        )
        from Product p
        where p.tenantId = :tenantId
          and p.deleted = false
          and p.status = :status
        order by p.id
        """,
        ProductListItemResponse.class
    )
    .setParameter("tenantId", authorizedTenantId)
    .setParameter("status", ProductStatus.ACTIVE)
    .setMaxResults(50)
    .getResultList();
~~~

This is a JPQL constructor expression; package/class/constructor parameter types must match. JPQL uses **JPA property names**, not SQL column names.

### 15.2. Projections do not authenticate permissions automatically

If the query omits the tenant predicate, a DTO containing only `id`/`name`/`price` still leaks another tenant's data. **Query scoping and authorization remain mandatory.**

### 15.3. Select only required fields

The projection above fetches only `id`/`name`/`sellingPrice`, skipping `internalCost` and lazy graphs. This reduces JDBC data transfer and mapping/serialization work. Still, the DB may read physical pages/indexes per execution plan; do not claim the database never touches sensitive storage data.

### 15.4. `CriteriaBuilder.construct`

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<ProductListItemResponse> cq =
    cb.createQuery(ProductListItemResponse.class);

Root<Product> root = cq.from(Product.class);

cq.select(cb.construct(
    ProductListItemResponse.class,
    root.get("id"),
    root.get("name"),
    root.get("sellingPrice")
));

cq.where(
    cb.equal(root.get("tenantId"), authorizedTenantId),
    cb.isFalse(root.get("deleted"))
);

List<ProductListItemResponse> items =
    em.createQuery(cq)
      .setMaxResults(50)
      .getResultList();
~~~

`Root.get` takes **persistent attribute names**; physical SQL column names belong to mapping metadata.

### 15.5. Spring Data interface projections

~~~java
public interface ProductSummaryView {
    Long getId();
    String getName();
    BigDecimal getSellingPrice();
}
~~~

Spring Data supports interface/DTO projections depending on repository/query methods. Nested projections can trigger extra joins or data loading, so inspect the generated SQL.

### 15.6. Page responses

~~~java
public record PageResponse<T>(
    List<T> items,
    long total,
    int page,
    int size
) {}
~~~

If returning `total`, the count query must apply the **same tenant/visibility predicates**. Never load all Products and filter client-side; that wastes memory and risks out-of-scope leaks.

### 15.7. Sort/filter allowlists

Public APIs should support only sort keys such as `name`, `sellingPrice`, `createdAt`. Never concatenate raw user input into SQL identifiers or JPQL expressions. Use whitelist mappings and check field visibility; sorting by `internalCost` can leak information indirectly even when cost is absent from output.

### 15.8. When to load entities vs. projections?

| Use case | Load entity then map | DTO projection |
|---|---|---|
| Updates with business methods | Suitable | Lacks state for updates |
| Needs JPA dirty checking | Yes | No |
| Public product list | Can be excessive | Usually suitable |
| Complex domain invariants | Entity holds behavior | DTO is data only |
| Query reports | Memory-heavy | Usually better |
| Read-only responses | Usable | Lower footprint |
| Authorization | Still mandatory | Still mandatory |
| Lazy relations | Needs fetch plan | Explicit field selection |

Never use a DTO constructor projection as an entity for `em.persist`/`em.merge` just because it holds an ID; a DTO is not a managed entity.

## 16. MapStruct and mapping frameworks: controlled automation

When DTOs have many fields or a project has numerous endpoints, manual mapping gets verbose. **MapStruct** generates compile-time mappers from interfaces, yet still requires allowlists and authorization just like hand-written code.

### 16.1. Output mapper with explicit fields

Illustrative MapStruct interface:

~~~java
import org.mapstruct.BeanMapping;
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;
import org.mapstruct.ReportingPolicy;

@Mapper(
    componentModel = "spring",
    unmappedTargetPolicy = ReportingPolicy.ERROR
)
public interface ProductApiMapper {

    @BeanMapping(ignoreByDefault = true)
    @Mapping(target = "id", source = "id")
    @Mapping(target = "name", source = "name")
    @Mapping(target = "sku", source = "sku")
    @Mapping(
        target = "sellingPrice",
        source = "sellingPrice"
    )
    ProductPublicResponse toPublic(Product product);
}
~~~

Meaning:
- Only listed fields are mapped in this method;
- Does not pull `internalCost` into `ProductPublicResponse`;
- `componentModel = "spring"` registers the mapper as a Spring bean when annotation processing is configured;
- `ReportingPolicy.ERROR` catches some unmapped targets, yet **`ignoreByDefault` intentionally ignores unlisted fields in the method**; do not simultaneously claim every new field will automatically trigger a compile error under this configuration.

### 16.2. Do not let mappers check authorization

Mappers only transfer data per mapping rules. They know nothing about principals, permissions, or tenant policy unless provided context; even then, authorization at the service/read boundary must stay explicit. Avoid assuming “toAdmin DTO” protects an endpoint by itself.

### 16.3. Input mappings should use domain methods

The illustrative `Product` entity uses constructors and invariant-enforcing methods without public setters for internal fields. That is an advantage: request mappers struggle to overwrite security state accidentally when the entity API is narrow.

For `UpdateProductPriceRequest`, the service calls:

~~~java
product.changeSellingPrice(request.sellingPrice());
~~~

which is simpler and clearer than an auto-update method copying arbitrary properties onto a managed `Product`.

### 16.4. If using `@MappingTarget`

MapStruct can update an existing target object, e.g.:

~~~java
void updateEntity(
    UpdateProductRequest source,
    @MappingTarget Product target
);
~~~

Yet if `Product` exposes broad setters, this method opens unintended write paths. Ensure:
- Mappings are explicitly listed;
- `id`, `tenantId`, `status`, `deleted`, `internalCost` are excluded;
- Null strategies are checked;
- Domain methods are chosen for invariant-heavy workflows;
- Negative overposting tests are written;
- Update mappings never replace authorization.

### 16.5. `NullValuePropertyMappingStrategy` is not write permission

A mapper option ignoring nulls can support partial updates. Yet ignoring nulls does not distinguish absent vs. explicit null in JSON across all DTOs. Nor does it block clients from editing forbidden properties if target mappings are misconfigured.

### 16.6. Avoid mapping recursion

With bidirectional `Category.products`/`Product.category`, auto-mappers can recurse infinitely or trigger many lazy queries. Response DTOs should use nested brief projections, IDs, or explicit graph depths. **Never map the entire entity graph by default.**

### 16.7. DTO classes and compiler warnings

Compile-time mappers catch type mismatches and some missing mappings, yet:
- Security rules are not verified by the compiler;
- Reporting/ignore settings can suppress warnings;
- Optional fields/normalization require tests;
- API contract changes require review.

MapStruct is a **boilerplate-reduction tool**, not an authorization framework.

## 17. Sensitive data, PII, and response DTOs

### 17.1. Password and credential fields

A `User` entity may contain `passwordHash`, `resetTokenHash`, or MFA state. **Never** return password hashes thinking “it's hashed so it's safe”—hashes remain sensitive and enable offline brute-force attacks if leaked.

### 17.2. Dedicated account registration DTOs

~~~java
public record RegisterUserRequest(
    @NotBlank String email,
    @NotBlank String password,
    @NotBlank String displayName
) {}

public record UserProfileResponse(
    Long id,
    String email,
    String displayName
) {}
~~~

In the service, validate password policies, hash passwords appropriately, and never store plaintext in DB/logs. After registration, return only the profile DTO. Verify email ownership via a separate workflow; `@Email` only checks basic syntax.

### 17.3. Never keep plaintext secrets in events

An event such as `UserCreated` must never hold plaintext passwords. Audit logs, tracing, error messages, and queue payloads need the same data minimization as HTTP responses.

### 17.4. Redaction and masking

If a support DTO needs to show a partial phone or account number, expose `maskedPhone`/`maskedAccount` with an explicit masking policy. Never return the full value in the DTO expecting the frontend to hide it with CSS.

### 17.5. Today's public field can become sensitive tomorrow

A business field's classification can change by jurisdiction, tenant, or product. Audience-specific DTOs make policy updates reviewable without modifying every site touching entity getters.

### 17.6. Encryption does not replace authorization

An encrypted-at-rest database field does not mean every endpoint may return decrypted plaintext. DTO mappings must pick appropriate fields and services must verify read permissions.

### 17.7. Logging request/response bodies

Middleware logging raw HTTP JSON can record passwords, addresses, phones, and financial fields even when controllers use safe DTOs. Apply:
- Redaction/field allowlists;
- Content-type/body limits;
- Log levels and retention;
- Avoiding secrets in URLs;
- Log access permissions;
- Avoiding uncontrolled `Throwable`/entity serialization in error logs.

### 17.8. Data minimization at the database query too

If a public API needs only `id`, `name`, `sellingPrice`, a DTO projection avoids pulling `internalCost` from the DB into application memory unnecessarily. This complements security policy while also improving performance.

## 18. Concurrency, `@Version`, and DTOs

DTOs control what clients may submit; they also help define **preconditions** when multiple users edit the same Product.

### 18.1. `@Version` on the entity

~~~java
@Version
private Long version;
~~~

JPA uses the version field for optimistic locking on managed entity updates. When a transaction updates an entity from a stale version, the provider throws `OptimisticLockException` at flush/commit.

**Version is concurrency metadata**, not a field clients may assign arbitrarily via mass assignment.

### 18.2. Outputs may expose version publicly for appropriate use cases

~~~java
public record ProductEditResponse(
    Long id,
    String name,
    BigDecimal sellingPrice,
    Long version
) {}
~~~

Only authorized edit endpoints need `version` if the UI uses optimistic conflict detection. Public read-only APIs do not necessarily need `version`.

### 18.3. Inputs should express expected version

An update request:

~~~java
public record UpdateProductPriceRequestWithVersion(
    @NotNull @PositiveOrZero BigDecimal sellingPrice,
    @NotNull Long expectedVersion
) {}
~~~

The service checks `expectedVersion` against the current managed JPA entity, then calls the domain method. **Never copy `expectedVersion` into `entity.version`.**

### 18.4. HTTP `If-Match`

An API can use `ETag`/`If-Match` instead of putting version in the JSON body:
- GET returns an ETag representing version;
- PUT/PATCH requires `If-Match`;
- On mismatch, the server returns `412 Precondition Failed` per HTTP semantics;
- If conflict occurs at JPA flush, the transaction rolls back with an appropriate response.

An ETag can be an opaque token instead of exposing raw DB version numbers. Policy must align across caching, HTTP, and JPA concurrency.

### 18.5. Never retry stale detached DTOs by unconditional merge

If a client edits `name` at version 5 while an admin changed `price` at version 6, building a detached entity from the DTO and merging can revert `price` to the stale value. With narrow input DTOs, the service loads the current entity and applies only the permitted field while verifying version/intent.

### 18.6. DTOs do not eliminate `UNIQUE` races

Two `CreateProductRequest`s can both be valid and want SKU `KB-001`. Both may pass validation and pre-checks, yet the database `UNIQUE` constraint causes one transaction to fail. Map constraint violations to an appropriate business conflict; never try solving concurrency with DTO validation.

### 18.7. When domain invariants span multiple fields

For instance, an `ACTIVE` Product must have `sellingPrice > 0`. A price-update DTO carries only `sellingPrice`, so the service must check **current status** to avoid updating an `ACTIVE` product to 0. Single-field validation is insufficient; domain methods must enforce invariants.

## 19. Error responses: never expose persistence details

### 19.1. Do not return raw JPA exceptions

Dangerous if the API returns:

~~~json
{
  "error": "org.hibernate.exception.ConstraintViolationException",
  "sql": "insert into products ...",
  "constraint": "uk_products_tenant_sku",
  "details": "tenant_id=tenant-private, sku=KB-001"
}
~~~

Responses can leak table/column names, tenant identities, SQL, and existing values. Clients rarely need those details.

### 19.2. Stable Error DTO

~~~java
public record ApiError(
    String code,
    String message,
    String requestId,
    List<FieldErrorDto> fields
) {}

public record FieldErrorDto(
    String field,
    String code,
    String message
) {}
~~~

Response example:

~~~json
{
  "code": "PRODUCT_SKU_CONFLICT",
  "message": "Product SKU cannot be used.",
  "requestId": "req-7f4c",
  "fields": [
    {
      "field": "sku",
      "code": "CONFLICT",
      "message": "Product SKU is already in use."
    }
  ]
}
~~~

Use specific messages only when security policy permits disclosing SKU existence within the caller's scope. In some use cases, generic responses are better to avoid enumeration.

### 19.3. DTO validation errors

When `@NotBlank` on `name` fails, the handler can return:
- `code=VALIDATION_FAILED`;
- `field=name`;
- safe `message`;
- `requestId`.

Never return raw `BindingResult`/`ConstraintViolation` objects, as they can expose rejected values or internal serializer state.

### 19.4. SQL constraint errors are not always caused by users

DB `CHECK`/`NOT NULL` violations can indicate server bugs or schema drift. Never map every `DataIntegrityViolationException` to HTTP 400. Classify by constraint/operation/context; unexpected errors must be logged internally and return a safe response.

### 19.5. Authorization failures and not-found

If a Product belongs to another tenant, never return:
- Owner's `tenantId`;
- Product name;
- Cost;
- “You may not view product with SKU X in tenant Y”.

Pick 403/404 per policy, ensuring responses never become a resource-existence oracle.

### 19.6. Never leak persistence errors via log-style responses

A global exception handler must never do:

~~~java
return ResponseEntity.status(500)
    .body(exception.toString());
~~~

Return a generic `ApiError` with a correlation ID. Stack traces and SQLStates belong only in access-controlled, sensitive-data-scrubbed internal logs.

### 19.7. Error DTOs are also part of API versioning

Error codes are more stable than raw messages that may be localized. Clients should rely on published codes/fields, not parse English exception messages from Hibernate/DB.

## 20. Input DTOs in use cases with complex permission relationships

### 20.1. Assigning a Product to a Category

~~~java
public record AssignProductCategoryRequest(
    @NotNull Long categoryId
) {}
~~~

The service must verify:
- Caller has `PRODUCT_CATEGORY_EDIT` on the Product;
- Product belongs to the authorized tenant;
- Category belongs to the permitted tenant/scope;
- Category is active;
- Relationship is valid;
- No cross-tenant FK is created;
- Audit if required.

### 20.2. Ownership transfer is a special command

An input:

~~~json
{
  "ownerTenantId": "tenant-b"
}
~~~

must not be accepted in a generic `UpdateProductRequest`. If the business supports ownership transfers, build a dedicated use case with:
- High-privilege authorization;
- Source/target tenant checks;
- Auditing;
- Reference/cascade policies;
- Transaction consistency;
- Explicit transfer command.

### 20.3. Delete/restore actions

`deleted` must not be modified arbitrarily via public JSON. Deleting and restoring usually require:
- Dedicated action endpoints;
- Dedicated permissions;
- Soft-delete policy;
- Retention/legal hold checks;
- Auditing;
- Versioning/concurrency;
- Never letting regular users set `deleted=false`.

### 20.4. Approve/reject workflows

If a Product requires moderation, `approvedBy` or `status` do not belong in generic create/update DTOs. Only the moderation service assigns the approver from the authenticated principal and records server timestamps.

### 20.5. Reference IDs must guard against races

When a client sends a valid `categoryId`, the Category might be deleted or disabled before transaction commit. Authorization/service pre-checks must pair with DB FKs, transaction isolation, or state checks per business rules. DTOs do not guarantee a reference stays valid through commit.

## 21. DTOs across event and message boundaries

HTTP is not the only boundary. Publishing a JPA entity directly to Kafka/RabbitMQ or serializing it in an outbox can leak sensitive fields and couple consumers to the persistence model.

### 21.1. Never publish entities directly

Dangerous:

~~~java
eventPublisher.publish(product);
~~~

if the event serializer walks the whole entity. When the entity adds `internalCost` or `newSecretField`, message payloads expand automatically. Lazy relations can also trigger queries or fail.

### 21.2. Explicit event DTO contracts

~~~java
public record ProductCreatedEventV1(
    String eventId,
    String productPublicId,
    String sku,
    String name,
    Instant occurredAt
) {}
~~~

Include only fields consumers are authorized to use; in some systems, even SKU may be sensitive depending on the trust boundary.

### 21.3. Internal events are not automatically safe

An internal consumer may run in another environment, retain logs longer, or be readable by many services. **Internal** does not mean private. Require event schema reviews, permissions, encryption/trust policies, and data minimization.

### 21.4. Outbox and transaction boundaries

If you create a Product and publish an event before database commit, the event can escape even if the transaction rolls back. A **transactional outbox** writes the event DTO/record in the same DB transaction; a publisher reads the outbox after commit and dispatches. Consumers must be idempotent since delivery can duplicate.

### 21.5. Never let event consumers merge raw entities

A consumer receiving `ProductUpdatedEvent` and hydrating a detached `Product` JPA entity to merge can overwrite fields absent from the event. Apply **allowlisted command/event fields** and domain transitions with versioning/idempotency.

### 21.6. Event versioning

`ProductCreatedEventV1` can stay stable while the `Product` database schema changes. When consumers need new fields, use backward-compatible evolution or a V2 event per policy. Decoupling event DTOs from entities reduces coupling.

## 22. DTOs and security boundaries between microservices

### 22.1. Service-to-service requests should also avoid entities

Another service sending:

~~~json
{
  "productId": 42,
  "internalCost": 100
}
~~~

does not automatically earn permission to alter internal costs. The receiving service must authenticate caller identity/scope and accept only permitted commands. Use DTOs tailored to the internal trust boundary.

### 22.2. Do not reuse a JPA entity as a shared library schema

If multiple microservices share a `Product` entity class:
- `@Column`/mapping changes force coordinated releases;
- Lazy proxies or ORM dependencies leak across services;
- JSON representations depend on internal persistence fields;
- Consumers misinterpret `version`/`status`;
- Security reviews become difficult.

Shared API schemas/DTO contracts or event schemas fit bounded contexts far better than sharing ORM entities.

### 22.3. Do not let upstreams declare arbitrary tenant metadata

If an upstream sends `tenantId`, the downstream must determine whether it is trusted in that context; typically this requires delegated identity/scopes, mTLS/service auth, or signed claims. Having `tenantId` in an internal DTO does not grant tenant authority automatically.

### 22.4. Contract tests must accompany authorization tests

A JSON schema test verifies fields/types, yet does not prove caller A cannot receive tenant B's cost field. Write negative authorization tests at the service boundary.

### 22.5. DTOs do not replace transport security

HTTPS/mTLS, authentication, network policies, encryption at rest, and auditing remain required per threat model. DTOs constrain payloads; they do not replace the rest of the security stack.

## 23. Unit tests: DTOs, validation, and mappers

DTO security can and must be verified. Never assume a record/class DTO leaks nothing merely by looking at it.

### 23.1. Validating `CreateProductRequest`

JUnit 5 example with Jakarta Validator:

~~~java
import jakarta.validation.*;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.util.Set;
import static org.junit.jupiter.api.Assertions.*;

class CreateProductRequestValidationTest {

    @Test
    void rejectsBlankNameAndNegativePrice() {
        try (ValidatorFactory factory =
                Validation.buildDefaultValidatorFactory()) {

            Validator validator = factory.getValidator();

            CreateProductRequest input =
                new CreateProductRequest(
                    "  ",
                    "KB-001",
                    new BigDecimal("-5.00")
                );

            Set<ConstraintViolation<CreateProductRequest>> errors =
                validator.validate(input);

            assertTrue(errors.stream().anyMatch(v ->
                v.getPropertyPath().toString().equals("name")
            ));

            assertTrue(errors.stream().anyMatch(v ->
                v.getPropertyPath().toString()
                    .equals("sellingPrice")
            ));
        }
    }
}
~~~

The test requires a Jakarta Bean Validation provider dependency. This is a DTO unit test—it does not verify SQL `CHECK` or tenant authorization.

### 23.2. Null vs. zero

~~~java
@Test
void nullAndZeroHaveDifferentOutcomes() {
    CreateProductRequest missing =
        new CreateProductRequest("Item", "KB-001", null);

    CreateProductRequest zero =
        new CreateProductRequest(
            "Item", "KB-002", BigDecimal.ZERO
        );

    assertFalse(validator.validate(missing).isEmpty());
    assertTrue(validator.validate(zero).isEmpty());
}
~~~

This snippet assumes `validator` is an initialized fixture. `@PositiveOrZero` permits zero; an `ACTIVE` domain rule may require price > 0.

### 23.3. Testing manual mappers

~~~java
@Test
void publicMapperExposesOnlyWhitelistedFields() {
    Product product = new Product(
        "tenant-a",
        "Keyboard",
        "KB-001",
        new BigDecimal("1000.00"),
        new BigDecimal("650.00"),
        Instant.parse("2026-01-01T00:00:00Z")
    );

    ProductPublicResponse response =
        ProductPublicMapper.toResponse(product);

    assertEquals("KB-001", response.sku());
    assertEquals(
        new BigDecimal("1000.00"),
        response.sellingPrice()
    );
}
~~~

The test checks the mapper returns the right selling price. To confirm **internal fields do not leak** through JSON, test the real serializer.

### 23.4. Testing JSON output shape

~~~java
@Test
void publicJsonHidesInternalFields() throws Exception {
    ProductPublicResponse dto =
        new ProductPublicResponse(
            42L,
            "Keyboard",
            "KB-001",
            new BigDecimal("1000.00")
        );

    String json = objectMapper.writeValueAsString(dto);

    assertFalse(json.contains("internalCost"));
    assertFalse(json.contains("tenantId"));
    assertFalse(json.contains("deleted"));
    assertFalse(json.contains("version"));
}
~~~

Use an **`ObjectMapper` configured like production**, as naming strategies, mixins, or serialization modules can alter output.

### 23.5. Testing that mapping does not trigger lazy graphs

The public mapper needs only ID/name/sku/sellingPrice, not `Category`/`images`. Use Hibernate SQL statistics/JDBC proxies in tests to count queries and verify the mapper avoids unintended graph traversal. Never assume calling a getter issues no SQL unless mapping/fetch behavior is verified.

### 23.6. Testing `expectedVersion` as a precondition

If the client sends `expectedVersion=4` while DB version is 5, the service returns a conflict. Never assign `entity.version=4` from the DTO to “pass validation”; `@Version` belongs to JPA concurrency mechanics.

## 24. HTTP tests: overposting, IDOR, and response leakage

### 24.1. Request carrying fields outside the DTO

~~~java
@Test
void extraInternalFieldsAreNotWritable() throws Exception {
    String body = """
        {
          "name": "Keyboard",
          "sku": "KB-001",
          "sellingPrice": 1000,
          "internalCost": 0,
          "tenantId": "tenant-victim",
          "status": "ACTIVE",
          "deleted": false,
          "version": 999
        }
        """;

    mockMvc.perform(
        post("/products")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body)
    )
    .andExpect(status().is4xxClientError());
}
~~~

Expecting 4xx only fits if the API chooses **reject unknown fields**. With an ignore policy, the test expects success and checks the DB did not record internal fields. **The security goal is preventing out-of-allowlist fields from being written**, not a specific HTTP status code.

### 24.2. Test that tenant is not taken from JSON

Authenticated user belongs to `tenant-a`; JSON sends `tenantId=tenant-b`. After the request:
- If rejecting unknown → request fails;
- If ignoring unknown → stored Product must belong to `tenant-a`;
- Never store client-declared `tenant-b`.

Verify via a trusted query/EntityManager after commit, not merely the response.

### 24.3. Public GET does not leak

~~~java
mockMvc.perform(get("/products/42"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(42))
    .andExpect(jsonPath("$.internalCost").doesNotExist())
    .andExpect(jsonPath("$.tenantId").doesNotExist())
    .andExpect(jsonPath("$.deleted").doesNotExist());
~~~

The fixture must have Product#42 owned by the caller with read permission. Besides positive tests, negative tests are required.

### 24.4. Testing cost-read permissions

- User with `PRODUCT_READ` lacking `PRODUCT_COST_READ` → cost endpoint must not return `internalCost`;
- User with `PRODUCT_COST_READ` in the right tenant → receives cost response;
- Public endpoint never returns cost even to admins if the public contract includes only minimal fields.

### 24.5. Testing object-level authorization

Seed Product#42 in `tenant-a` and Product#43 in `tenant-b`. User A:
- `GET 42` succeeds;
- `GET 43` is denied/hidden;
- `PATCH 43` makes no DB change;
- Error details never disclose `tenant-b` or cost.

### 24.6. Testing cross-tenant nested references

Send a `categoryId` belonging to `tenant-b` inside `tenant-a`'s `CreateProductRequest`. The service must reject or hide per policy. A simple foreign key only proves the reference exists, not cross-tenant rules.

### 24.7. Testing PATCH allowlists

JSON Patch modifying `/sellingPrice` succeeds for authorized callers; patching `/tenantId`, `/internalCost`, or `/deleted` must not write. Inspect DB state after the request.

### 24.8. Testing absent/null/value

For optional `description`:
- Omit `description` → preserved;
- `description=null` → cleared if contract allows;
- `description` with string → replaced.

If a simple nullable DTO cannot preserve absent vs. null, tests expose the contract defect.

### 24.9. Testing payload size/depth limits

Send huge nested collections or deeply nested JSON; the API must reject cleanly instead of cascading/persisting policy-violating data volumes.

### 24.10. Error responses must not leak SQL

Trigger validation/`UNIQUE` errors. Assert public responses contain no raw SQL, stack traces, Hibernate exception class names, internal tenant IDs, rejected passwords, or tokens.

## 25. JPA and database integration tests

### 25.1. Real database and real migrations

Test against PostgreSQL/Testcontainers or a production-like DB with migrations:
- `NOT NULL`;
- `CHECK selling_price >= 0`;
- `UNIQUE(tenant_id, sku)`;
- Foreign keys;
- Optimistic locking.

Do not rely solely on H2 auto-generated schemas.

### 25.2. Test that DTO validation does not replace CHECK

Run a JDBC `INSERT` with negative price into the test database. SQL `CHECK` must reject it even without Java DTO validation.

### 25.3. Concurrent duplicate SKU

Two `CreateProductRequest`s in the same tenant may both pass validation and pre-checks. Database `UNIQUE` must stop duplicates; service/handler maps the conflict to a stable response without exposing constraint names/raw SQL.

### 25.4. Test updates preserve internal fields

Create Product with `internalCost=650`, `status=DRAFT`, `tenantId=tenant-a`. Call price update `sellingPrice=1200`, then inspect the DB:
- New price is correct;
- `internalCost` remains 650;
- `tenantId` remains `tenant-a`;
- `status` remains `DRAFT`;
- JPA version behaves as expected.

This is a regression test against blanket copying and dangerous detached merges.

### 25.5. Optimistic conflict

Use two independent EntityManagers/transactions; B commits `@Version` before A flushes. Assert A gets a conflict and B's data is not overwritten.

### 25.6. Projections must be tenant-scoped

Database holds Products for `tenant-a` and `tenant-b`. Querying `ProductListItemResponse` for `tenant-a` returns only authorized rows matching `deleted=false` and status policy. Count query must share identical tenant/visibility predicates.

### 25.7. N+1 and lazy fetching

Enable provider SQL statistics in tests to see whether DTO mapping fires extra SELECTs for `Category`/`images`. Do not assert exact raw SQL strings across dialects.

### 25.8. Response caches need security scope

If caching `ProductManagementResponse`, cache keys/authorization must distinguish tenant, audience, and permissions. Never serve a cached admin response to a public caller just because Product ID matches.

### 25.9. Transaction boundaries

If a service builds a DTO before the `@Transactional` proxy commits, a `UNIQUE` error at commit must be caught by the outer-boundary handler. Test via real requests, not just asserting the service method body returns.

### 25.10. Outbox and event DTOs

When create rolls back, zero `ProductCreated` events are committed in the outbox. Message consumers use event DTOs rather than serializing whole entities.

### 25.11. New schema fields do not leak automatically

Add `internalRiskScore` to the `Product` entity. Public JSON snapshot/regression tests must still lack that field if the DTO did not change. This directly proves the benefit of decoupling entities from APIs.

## 26. Architectural rules to keep entities inside boundaries

Guardrails can be enforced via code reviews, static analysis, or architecture tests.

### 26.1. Controllers never use JPA entities as public request/response types

In the API package:
- No `@RequestBody` on JPA entities;
- Never return JPA entities directly;
- Never expose lazy proxies from controllers;
- Never return `repository.findAll()` directly as JSON without scope/DTOs.

Some systems have custom serializer/binding policies, yet explicit DTOs are usually easier to review.

### 26.2. Java getters are not HTTP read permissions

`Entity.getInternalCost()` may be used by domain/internal reports; a public getter does not mean API callers may view costs. Authorization and response DTOs govern what is returned.

### 26.3. Organize code by ownership

One separation model:
- API owns request/response DTOs;
- Application owns commands/services;
- Domain holds invariants;
- Persistence adapter owns JPA mappings/repositories;
- Mappers sit at clear boundaries.

Not every project needs identical package names; what matters is **responsibilities stay unmixed**.

### 26.4. Audience-specific DTOs

Avoid a `FullProductDto` with an `includeSensitiveFields` boolean passing through controllers where security policies easily blur. Prefer `ProductPublicResponse`, `ProductManagementResponse`, and `ProductCostResponse` with clear permissions.

### 26.5. Do not blindly add `Serializable` to every DTO

HTTP JSON DTOs do not automatically need Java `Serializable`. If Java serialization is used, evaluate deserialization risks, class compatibility, and schema evolution; the name “DTO” alone is no reason to implement `Serializable`.

### 26.6. API contract testing

OpenAPI/JSON Schema generated from DTOs can:
- Verify fields/types;
- Catch breaking changes;
- Review newly added fields;
- Ensure `internalCost` never slips into public contracts;
- Keep API versions decoupled from database schemas.

Schema contract tests do not replace authorization tests; a schema-valid payload can still leak another tenant's data.

### 26.7. Security regression suite

Check overposting, excessive response fields, BOLA/IDOR, property-level permissions, cross-tenant references, PATCH paths, unknown JSON fields, error leakage, cache scoping, tenant-filtered projections, and event DTO minimization.

## 27. Anti-patterns and fixes

| Anti-pattern | Risk | Replace with |
|---|---|---|
| `@RequestBody Product` entity | Mass assignment | Input DTO allowlist |
| Returning entity directly from GET | Leaks internal fields | Explicit output DTO |
| `Repository.findAll` serialized | Leaks other tenants' rows | Scoped query + DTO |
| Relying only on `@JsonIgnore` on entity | Serialization coupling | Audience-specific DTOs |
| One DTO holding all entity properties | Fake boundary | Use-case-specific DTOs |
| One response shared by admin/public | Exposes fields beyond role | Public/Management/Cost DTOs |
| Copy whole DTO onto managed entity | Overwrites internal fields | Domain methods + allowlists |
| Uncontrolled `BeanUtils.copyProperties` | Overposting when fields added | Explicit field mapping |
| Auto-mapper mapping all properties | New fields auto-writable | Allowlist + tests |
| Accepting `tenantId` from raw JSON | Cross-tenant corruption | Authenticated tenant context |
| Using `@Column(updatable=false)` as auth | Does not authorize caller | Service authorization |
| Treating `@Valid` as security | BOLA still exists | Resource/property checks |
| Unscoped `findById` without tenant | IDOR | Tenant-aware query |
| Client sets `role`/`status`/`approvedBy` | Privilege escalation | Server-side workflow |
| Client writes `@Version` | Broken optimistic semantics | Expected-version precondition |
| Merging detached DTO entity | Lost updates/internal overwrites | Managed entity + domain method |
| PATCHing arbitrary JSON paths | Modifies `tenantId`/`deleted` | Path allowlist |
| PATCH null indistinguishable from absent | Alters semantics | Presence-aware model |
| Nested entity from client | Cross-tenant association | ID + scoped lookup |
| Serializing lazy graph | N+1/recursion/leak | DTO/projection/fetch plan |
| Enabling OSIV just to serialize | Blurred layers, surprise queries | Map inside transaction |
| Treating `@JsonView` as authorization | Wrong view/scope | Service permissions |
| Returning raw SQL errors | Leaks schema/PII | Safe `ApiError` DTO |
| Logging `invalidValue` | Leaks passwords/tokens | Redaction and field codes |
| Publishing entities as events | Coupling and data leaks | Versioned event DTO |
| Projection without tenant filter | Data exposure | Authorized predicates |
| Caching only by Product ID | Cross-tenant/audience leaks | Scoped cache keys |
| Public sorting by `internalCost` | Indirect data leak | Sort/filter allowlist |
| Entity changes auto-alter API | Breaking changes/leaks | Explicit DTO versions |
| Using UUID instead of authorization | IDOR still possible | Ownership checks |
| Testing only happy paths | Misses regressions | Negative authorization tests |

Even when IDs are hard to guess, they can leak through links, logs, or other workflows. **Never rely on “unguessable IDs” as the sole object protection.**

## 28. Comparison of DTO creation approaches

| Approach | Pros | Limitations | Best fit |
|---|---|---|---|
| Manual mapper | Explicit allowlist, readable | Boilerplate | Security-sensitive APIs |
| JPQL constructor | Selects only chosen fields | Constructor/query coupling | Public lists |
| Criteria construct | Dynamic queries | Verbose | Dynamic reports |
| Spring Data interface projection | Minimal code | Nested queries need checking | Simple read endpoints |
| Explicit MapStruct | Compile-time mapping | Needs allowlist config | Many DTOs |
| Reflection property copy | Quick to write | Overposting | Avoid at sensitive boundaries |
| Entity + `@JsonIgnore` | Legacy mitigation | Serializer coupling | Temporary support |
| Entity + `@JsonView` | Multiple views | Complex policies | Only with strict controls |
| Generic PATCH mapper | Flexible | Paths, tri-state, auth tricky | Only with allowlists |
| Versioned event DTO | Clear contract | Must manage evolution | Async messaging |

### 28.1. Choose by threat model

If an entity has many sensitive fields and public responses are small, manual mappers or DTO projections are easy to review. With dozens of screens, explicit MapStruct reduces boilerplate. **Least code does not equal safest.**

### 28.2. Choose by workload

For large Product lists, DTO projections cut entity-graph loading. When updates enforce domain invariants, loading managed entities and invoking domain methods fits best. A DTO projection is data, not an entity to merge.

### 28.3. Choose by audience and ownership

Even the best mapping tool does not decide which role may read `internalCost`. Services and authorization policies own those decisions; mappers simply execute the chosen field list.

## 29. Practice exercises

The exercises require explaining **which fields are accepted, which are returned, where authorization sits, how mapping reaches the entity, and how to test**—not merely writing a class ending in `Dto`.

### Exercise 1. Distinguish Entity and DTO

Given a `Product` entity with `id`, `tenantId`, `name`, `sku`, `sellingPrice`, `internalCost`, `status`, `deleted`, and `version`, design `CreateProductRequest` and `ProductPublicResponse`. Explain why these two DTOs differ from `Product`.

### Exercise 2. Mass assignment

Controller accepts `@RequestBody Product`; client sends `status=ACTIVE`, `deleted=false`, `tenantId=tenant-victim`. Describe the risks. Replace the controller with a `CreateProductRequest` allowlist and server-side tenant context.

### Exercise 3. `@Column(updatable=false)`

Entity has `@Column(updatable=false)` on `tenantId`. Can it serve as authorization allowing clients to send arbitrary `tenantId`? Explain both INSERT and Java-side handling prior to UPDATE.

### Exercise 4. `@JsonIgnore` vs. DTO

A team puts `@JsonIgnore` on `internalCost` while returning the `Product` entity. When `supplierBankAccount` is added to the entity, what risk appears? Design an explicit `ProductPublicResponse`.

### Exercise 5. Public and admin views

Public users may see `id`, `name`, `sellingPrice`; admins may see `status`, `version`; finance may see `internalCost`. Write three DTO types and state the corresponding permissions to check.

### Exercise 6. `@NotNull`, `@NotBlank`, and `@PositiveOrZero`

`CreateProductRequest` has `name`, `sku`, `sellingPrice`. Choose matching constraints. How are inputs `name="   "`, `price=-10`, and `price=null` handled differently?

### Exercise 7. Validation is not authorization

Client sends numerically valid `categoryId=123`, yet Category belongs to another tenant. Why do `@NotNull`/`@Positive` not solve this? Write service pseudocode querying Category by authenticated tenant.

### Exercise 8. Never take tenant from client

A `tenant-a` user sends JSON `tenantId=tenant-b`. If the parser ignores unknown fields, which `tenantId` must the new Product carry? If it rejects unknown fields, what response is expected? Verify with a database test.

### Exercise 9. Updating one field

An endpoint updates only `sellingPrice`. Design `UpdateProductPriceRequest` and a service loading the managed `Product` by ID+tenant and calling `changeSellingPrice`. Why not merge a detached `Product` containing all fields?

### Exercise 10. Entity overwrites via merge

Client sends `Product` ID=42 with a new `name` and no `internalCost`/`status`. `Repository.save` may merge detached state. Which fields risk becoming null/default? How do you avoid this?

### Exercise 11. Adding a new field to an entity

After deployment, `Product` adds `internalRiskScore`. If the controller returns the entity, what happens when the serializer sees the new getter? If the controller returns an explicit `ProductPublicResponse`, does the response change?

### Exercise 12. From create to activate

`DRAFT` allows `price=0`, `ACTIVE` requires `price>0`. Design `CreateProductRequest`, an `activate` endpoint, and a domain method. Why disallow `status=ACTIVE` in the generic create request?

### Exercise 13. Renaming a product

Write `RenameProductRequest` containing only `name` and its update service. If a client also sends `deleted=true`, handle it per unknown-field policy without allowing `deleted` to be modified.

### Exercise 14. Nested category entity

A JSON request includes `category:{id,tenantId,approved}`. Why shouldn't you deserialize into a managed `Category` and merge? Design a DTO taking only `categoryId` and list required checks.

### Exercise 15. Nested Category output

`Product` has a `Category` with `internalSupplierNotes`. Design `CategoryBriefResponse` with only `id`/`name`. Why not embed the `Category` entity directly inside `ProductDetailResponse`?

### Exercise 16. JPA circular references

`Category.products` and `Product.category` form a bidirectional relation. If a serializer traverses entities, what cycles/SQL occur? Design nested DTOs eliminating the cycle.

### Exercise 17. `LazyInitializationException`

Controller returns `Product` entity after transaction closes; serializer calls `getImages()`. List potential failures. Fix via controlled fetch plans/projections/DTO mapping.

### Exercise 18. N+1 in DTO mappers

A mapper calls `getCategory().getName()` across 1,000 Products. How can SQL query counts grow? Propose projections or batch fetching and how to measure.

### Exercise 19. JPQL constructor DTO

Write JPQL `select new ProductListItemResponse(p.id,p.name,p.sellingPrice)` with tenant/deleted/status filters. Why shouldn't the query select `p.internalCost`?

### Exercise 20. Criteria DTO projection

Use `CriteriaBuilder.construct` to build `ProductListItemResponse`. Why is `root.get("sellingPrice")` the Java property rather than SQL column `selling_price`?

### Exercise 21. Interface projections

Create a Spring Data interface with `getId`/`getName`/`getSellingPrice`. If adding a nested Category projection, which JOIN/lazy issues must be tested?

### Exercise 22. Sort/filter leaks

A public API hides `internalCost` yet allows `sort=internalCost`. Can this leak information indirectly? Design a sort-key allowlist.

### Exercise 23. Pagination tenant scope

The data query has a `tenantId` predicate, while the count query lacks it. The API returns the total count across all tenants. Is that a data leak? Fix query consistency.

### Exercise 24. Product IDOR

A `tenant-a` user changes the URL from Product#42 to `tenant-b`'s Product#43. The public DTO has only `name`/`price`. Is this safe? Design a 403/404 and DB-unchanged test.

### Exercise 25. Property-level permission

User has `PRODUCT_READ` but lacks `PRODUCT_COST_READ`. Design two separate endpoints and test that the caller cannot extract cost through any response or error path.

### Exercise 26. Unknown JSON fields

A `CreateProductRequest` receives JSON containing `approved=true`. Compare reject-unknown and ignore-unknown policies. In both cases, what must never happen in the database?

### Exercise 27. PATCH absent and null

`Product.description` is currently `"old description"`. Send `PATCH {}` and `PATCH {"description":null}`. State expected behavior under JSON Merge Patch semantics. Can a plain nullable record preserve the difference?

### Exercise 28. JSON Patch path allowlist

Client sends replace operations for `/sellingPrice`, `/tenantId`, and `/deleted`. Which operation is permissible on a public price-change endpoint? Design path validation and service logic.

### Exercise 29. Domain invariant after PATCH

An `ACTIVE` Product has `price=100`. Client PATCHes `sellingPrice=0`. `@PositiveOrZero` passes. Where must the domain block this, and how should the response represent the error?

### Exercise 30. Version and ETag

Product is at `version=8`; client sends `expectedVersion=7`. Should you write `entity.version=7` or return a precondition/conflict error? Explain `@Version`'s role at flush/commit.

### Exercise 31. Concurrent duplicate SKU

Two requests with the same SKU both pass DTO validation and `existsBySku` pre-checks. Why is DB `UNIQUE` still mandatory? Design a safe error DTO when the error surfaces at commit.

### Exercise 32. Error codes and SQL leakage

A Hibernate exception contains table name, constraint, and SKU. Which fields should the API return in `ApiError`? What belongs strictly in secured logs?

### Exercise 33. Bean Validation `invalidValue`

A request contains a malformed password/token. The error handler serializes the `ConstraintViolation` object including `invalidValue`. What is the risk? Design `FieldErrorDto` with `field`/`code`/`message`.

### Exercise 34. `RegisterUserRequest` and `UserProfileResponse`

A User entity has `passwordHash` and `resetTokenHash`. Design the registration DTO and profile response DTO. Why shouldn't even admin APIs return `passwordHash` by default?

### Exercise 35. Password policy

Client sends plaintext password in `RegisterUserRequest`. What must the service do before saving? Why can't you rely on an immutable record DTO to protect plaintext in logs/memory?

### Exercise 36. MapStruct allowlist

Write interface `ProductApiMapper` using `@BeanMapping(ignoreByDefault=true)` mapping only `id`/`name`/`sku`/`sellingPrice`. If `Product` adds a new `internalCost`, does the output leak it automatically?

### Exercise 37. MapStruct `@MappingTarget`

A mapper updates an entity from a generic `ProductUpdateDto`. List risks of `id`/`tenantId`/`status` getting overwritten. Propose separate domain methods or explicit mappings.

### Exercise 38. Client-supplied URLs

`ProductImageRequest` contains `imageUrl`. If the server fetches a user-supplied URL, what protections are needed (SSRF, scheme/host, network restrictions)? Can the DTO verify these alone or are policy/service checks needed?

### Exercise 39. DTOs in events

A service publishes the entire `Product` entity to Kafka. When `internalCost` or a token field is added, what might consumers receive? Design `ProductCreatedEventV1` with only required fields.

### Exercise 40. Outbox and transactions

Service persists `Product`, publishes an event, and then a DB `UNIQUE` error triggers rollback. What does the consumer see? Propose writing an event DTO to an outbox in the same transaction with idempotent consumers.

### Exercise 41. Cross-tenant caching

Product#42 of `tenant-a` has both a Public DTO and an Admin DTO. What bugs can a cache keyed only by `42` cause? Propose cache scoping by tenant/audience/permission/version.

### Exercise 42. Schema evolution

The JPA entity renames an internal column and adds a new field. The public API needs no changes. Explain how DTOs decouple API contracts from schema migrations.

### Exercise 43. Error path leaking entities

Success GET returns a safe DTO, yet a catch block returns `exception.getMessage` containing SQL/internal fields. Write a safe error response and a test ensuring no raw SQL/stack traces appear.

### Exercise 44. Testing against overposting

Use MockMvc to send `tenantId=tenant-victim`, `internalCost=0`, `status=ACTIVE` into `CreateProductRequest`. Present both expected outcomes when the parser rejects vs. ignores unknown fields; verify DB states in both cases.

### Exercise 45. Complete Product API design

Design a system with:
1. `CreateProductRequest`;
2. `UpdateProductPriceRequest`;
3. `RenameProductRequest`;
4. `ProductPublicResponse`;
5. `ProductManagementResponse`;
6. `ProductCostResponse`;
7. `Product` entity with `@Version`, `tenantId`, `internalCost`;
8. Service authorization across tenant/object/action;
9. DTO allowlist mapper or projection;
10. PATCH absent/null/value semantics;
11. Database `UNIQUE`/`CHECK`/`FK`;
12. Safe error DTO;
13. Auditing/outbox event DTO;
14. HTTP/unit/integration security tests.

Explain **why each DTO contains only its chosen fields**, rather than merely listing class signatures.

## 30. Checklist for designing safe DTOs in JPA applications

### 30.1. Choosing the right models and data

1. **Is an entity being used directly as `@RequestBody`?**
2. **Is an entity being returned directly from a controller?**
3. **Are input DTOs and output DTOs separated by purpose?**
4. **Are there distinct DTOs for public/admin/finance when audiences differ?**
5. **Are fields in each DTO chosen strictly by actual need?**
6. **Is a single `FullEntityDto` holding all properties avoided?**
7. **Is it clear that a DTO is an API contract, not a JPA managed entity?**
8. **Are entity associations/proxies kept out of DTOs?**
9. **Are there explicit schemas/versioning for external events?**
10. **When the entity adds a sensitive field, do DTOs remain unchanged by default?**

### 30.2. Input and mass assignment

11. **Do request DTOs omit `id`/`tenantId`/`internalCost`/`role`/`deleted`/`version` when clients may not write them?**
12. **Does `tenantId` come from the authenticated context instead of JSON?**
13. **Are `actor`/`approvedBy` derived from server identity instead of requests?**
14. **Are allowlist mappings used instead of blanket property copying?**
15. **If using MapStruct, are mappings explicitly controlled?**
16. **Is merging detached entities from raw requests avoided when updating single fields?**
17. **Are managed entities loaded before invoking domain methods?**
18. **Are endpoints split for repricing, renaming, activating, and deleting?**
19. **Is the unknown JSON property policy defined and tested?**
20. **Are frontend-hidden fields never mistaken for security controls?**
21. **Are nested object/array sizes bounded against resource exhaustion?**
22. **Is accepting client-sent nested entity graphs to cascade/merge avoided?**

### 30.3. Object, property, and relationship authorization

23. **Is caller/principal authenticated on every endpoint?**
24. **Are permissions checked per operation?**
25. **Are ownership/tenant checks run before returning objects?**
26. **Do repository queries include tenant/soft-delete/visibility predicates?**
27. **Is IDOR prevented when callers tamper with path IDs?**
28. **Is there a separate permission for `internalCost` or sensitive data?**
29. **Do errors avoid disclosing the existence of other tenants' resources?**
30. **When receiving `categoryId`/`supplierId`, are lookups scoped by tenant?**
31. **Are permissions checked for every modified nested reference?**
32. **Are ownership/tenant transfers designed as dedicated use cases?**
33. **Is relying on `@Column(updatable=false)` in place of authorization avoided?**
34. **Are concurrent changes between pre-checks and commit accounted for?**

### 30.4. Validation and domain rules

35. **Are `@Valid` or `Validator` applied properly to request DTOs?**
36. **Are `@NotBlank`, `@NotNull`, `@PositiveOrZero`, `@Digits` used accurately?**
37. **Is Bean Validation paired with database constraints?**
38. **Are SKU/email normalization and DB collation aligned?**
39. **Are cross-field/cross-state invariants checked after updates?**
40. **Is validation distinguished from access control?**
41. **Is logging `invalidValue`/secrets in validation errors avoided?**
42. **Are monetary scale/rounding policies clearly defined?**
43. **Are request/collection/nesting sizes bounded?**
44. **Are categories/references verified within the tenant before attaching associations?**

### 30.5. Output, serialization, and performance

45. **Do output DTOs explicitly list readable fields?**
46. **Are `passwordHash`/`resetTokenHash`/API secrets excluded from responses?**
47. **Is serializing managed JPA entity graphs avoided?**
48. **Are circular references avoided in nested DTOs?**
49. **Do queries/fetch plans match response shapes?**
50. **Are N+1 queries measured when mappers access lazy relations?**
51. **Are DTO projections used for lists/reports when appropriate?**
52. **Do DTO projection queries carry tenant/visibility predicates?**
53. **Do pagination count queries share the same security scope?**
54. **Are public sort/filter keys whitelisted?**
55. **Are nested collections paginated/bounded?**
56. **Is output serialization tested with the production `ObjectMapper`?**
57. **Is enabling Open Session in View just to serialize returned entities avoided?**

### 30.6. PATCH, PUT, and concurrency

58. **Are PATCH absent/null/value semantics clearly specified?**
59. **Avoid losing presence info via plain nullable DTOs?**
60. **Are JSON Patch paths allowlisted?**
61. **Does JSON Merge Patch block internal fields?**
62. **Does PUT replace only writable fields rather than the entire entity?**
63. **Are `expectedVersion`/`If-Match` treated as preconditions?**
64. **Is letting clients assign JPA `@Version` directly prevented?**
65. **Are `OptimisticLockException`s handled at flush/commit?**
66. **Are unconditional retries of stale detached snapshots avoided?**
67. **Do business keys have database `UNIQUE` constraints against races?**

### 30.7. Errors, auditing, and sensitive data

68. **Do error responses have stable codes/fields/`requestId`?**
69. **Are raw SQL/stack traces/provider classes kept out of public responses?**
70. **Are constraint errors classified by context instead of returning 400 for everything?**
71. **Are HTTP logs, validation values, and traces redacted?**
72. **Are sensitive changes audited with server-side actor identity?**
73. **Are events kept from publishing pre-commit or routed via an outbox?**
74. **Do event payloads have versioning and data minimization?**
75. **Are URLs/tokens in nested responses protected?**
76. **Do stored/cached DTOs have security policies?**
77. **Do cache keys include tenant, audience, and permission scope where needed?**

### 30.8. Testing and operations

78. **Are there unit tests for Bean Validation and mapper fields?**
79. **Are there JSON serialization tests for public DTOs?**
80. **Are there HTTP overposting tests with extra fields?**
81. **Are there negative IDOR tests across two tenants?**
82. **Are there property-level permission tests for `internalCost`?**
83. **Are there PATCH absent/null/path tests?**
84. **Are there cross-tenant nested reference tests?**
85. **Are there JPA integration tests ensuring fields outside DTOs stay untouched?**
86. **Are there concurrency tests for `UNIQUE` and `@Version`?**
87. **Are there DB migration tests for `NOT NULL`/`CHECK`/`FK`/`UNIQUE`?**
88. **Are there pagination count/filter scope tests?**
89. **Are there query count/N+1 tests where needed?**
90. **Are error JSON responses verified not to leak SQL/PII?**
91. **Are events/outbox verified not to carry entity secrets?**
92. **Are cache hits tested not to leak management DTOs to public callers?**
93. **Are breaking API changes reviewed during entity refactors?**
94. **Are request bodies and nested graph depths bounded?**
95. **Is ownership of authorization/data-visibility decisions clearly located?**

## 31. Decision tree for using Input/Output DTOs

~~~text
              A JPA API needs to read or write data
                            |
                            v
                 Input from client or output?
                        /          \
                      Input        Output
                        |             |
                        v             v
              Pick specific      Pick audience
              use case           public/admin/finance
                        |             |
                        v             v
              Request DTO        Response DTO
              writable fields    readable fields
                        |             |
                        v             v
              Bind + validate    Authorized query
                        |             |
                        v             v
              Authentication     Tenant/row scope
              + authorization           |
                        |               v
                        v        DTO projection
             Load managed        or entity→mapper
             entity right tenant        |
                        |               v
                        v        Never serialize
             Domain methods       raw JPA entity
                        |               |
                        +-------+-------+
                                |
                                v
                      Transaction/DB constraints
                                |
                                v
                     Safe error/response contract
                                |
                                v
                       Security regression tests
~~~

## 32. Quick reference table by scenario

| Scenario | Input DTO | Output DTO | Security notes |
|---|---|---|---|
| Create Product | `CreateProductRequest` | `ProductPublicResponse` | Server-side tenant |
| Change selling price | `UpdateProductPriceRequest` | `ProductPublicResponse` | Price-change permission |
| Rename | `RenameProductRequest` | `ProductPublicResponse` | Only `name` writable |
| Activate Product | Action request or small body | `ProductManagementResponse` | Domain transition/permission |
| Public list | Not needed | `ProductListItemResponse` | Tenant/status filters |
| Public detail | Not needed | `ProductDetailResponse` | Nested brief DTO |
| View cost | Not needed | `ProductCostResponse` | `PRODUCT_COST_READ` |
| Admin adjustment | Command-specific admin request | Management DTO | Audit and role |
| Assign Category | Category ID request | Product detail DTO | Cross-tenant reference check |
| Register user | `RegisterUserRequest` | `UserProfileResponse` | Never return `passwordHash` |
| Change password | `ChangePasswordRequest` | Empty/success response | Never log secrets |
| PATCH description | Presence-aware patch DTO | Product detail DTO | Absent/null semantics |
| Concurrent update | Expected version/`If-Match` | Version/ETag if needed | JPA `@Version` |
| Async publish | Command/event data | `ProductCreatedEventV1` | Never publish entities |
| Report/export | Filters DTO | Dedicated export DTO | Row/field authorization |
| Error | N/A | `ApiError` | Never leak SQL/PII |

## 33. Summary

**Using DTOs for inbound and outbound data** is an essential design practice when building JPA APIs, especially for entities with many internal fields, complex relationships, or multi-tenant data.

### 33.1. Four boundaries to remember

1. **Input boundary:** Accept only fields the client is allowed to supply. Create/Update/PATCH use DTOs tailored to each use case; never bind the whole `Product` entity or copy all fields onto managed state.
2. **Authorization boundary:** Authenticate callers and check tenant/resource/action/property permissions. DTOs do not prevent IDOR/BOLA automatically and do not replace domain rules.
3. **Persistence boundary:** JPA entities, `@Version`, relationships, dirty checking, database constraints, and transaction lifecycles still carry their own responsibilities; input DTOs do not replace `UNIQUE`/`FK`/`CHECK` or optimistic locking.
4. **Output boundary:** Return only readable fields via explicit response DTOs/projections. Never serialize entity graphs or sensitive fields by default.

### 33.2. Short example

Input:

~~~java
public record CreateProductRequest(
    @NotBlank String name,
    @NotBlank String sku,
    @NotNull @PositiveOrZero BigDecimal sellingPrice
) {}
~~~

Server-side creation:

~~~java
Product product = new Product(
    authorizedTenantId,
    request.name(),
    request.sku(),
    request.sellingPrice(),
    trustedInternalCost,
    clock.instant()
);
~~~

Output:

~~~java
public record ProductPublicResponse(
    Long id,
    String name,
    String sku,
    BigDecimal sellingPrice
) {}
~~~

Mapping:

~~~java
return new ProductPublicResponse(
    product.getId(),
    product.getName(),
    product.getSku(),
    product.getSellingPrice()
);
~~~

Fields such as `tenantId`, `internalCost`, `status`, `deleted`, or `@Version` must never be editable by clients merely because they exist on the entity. If an administrative API needs to view or manipulate them, provide a **separate DTO/use case and authorization**.

### 33.3. DTOs are not the only security layer

~~~text
JSON/Request
   |
   v
Input DTO allowlist
   |
   v
Bean Validation + size limits
   |
   v
Authentication + authorization
   |
   v
Domain methods + invariants
   |
   v
JPA Entity + DB constraints + transaction
   |
   v
Authorized query / explicit projection
   |
   v
Output DTO allowlist
   |
   v
Safe JSON/API response
~~~

Without authorization, a DTO can still leak someone else's data. Without domain rules, a valid DTO can still produce an invalid business state. Without database constraints, SQL writers outside JPA can corrupt data. Without tests, a refactor or new mapper config can slip sensitive fields back into responses.

**Final principle:** **Entities describe stored data and persistence lifecycles; Input DTOs describe what callers are allowed to ask to change; Output DTOs describe what callers are allowed to receive.** These three contracts should be designed explicitly alongside authorization, domain validation, JPA/SQL constraints, and security testing to prevent overposting, data leaks, and unnecessary coupling to ORM internals.
