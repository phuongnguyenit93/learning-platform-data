# Validating Payloads and Separating Input Objects from Persistence Entities

## 1. A Payload Is an Operation Contract; an Entity Is Persistence State

In the **Web Filters and Payloads** chapter of the **SPRING_DATA_COMMONS** module, objects received over HTTP must describe what the client is permitted to request. Entities describe the data and metadata the system manages for storage.

Both objects may contain some of the same fields, yet they do not share the same responsibilities.

Product creation example:

- The client is allowed to submit SKU, name, price, and initial stock according to business permissions.
- The server determines the tenant from the authenticated context.
- The store or application assigns the ID per the chosen strategy.
- Version and auditing metadata are managed according to the persistence lifecycle.
- A status such as approved is not accepted directly from a regular creation request.

Intentional flow:

~~~text
JSON or form
    → input DTO
    → validate structure and input values
    → business command
    → check permissions and state-based rules
    → create/update aggregate within permitted scope
    → repository and store constraints
    → response DTO
~~~

Spring Data provides common repository, query, and metadata abstractions. It does not decide which fields a user may modify or automatically turn every syntactically valid payload into a valid business command.

## 2. Why Not Accept the Entity and Save Directly?

The short snippet below hides many decisions:

~~~java
@PostMapping("/products")
public Product create(@RequestBody Product product) {
    return repository.save(product);
}
~~~

If Product later gains tenantId, approved, version, or internal metadata, this signature causes the input contract to expand alongside entity evolution.

Risks to consider:

| Issue | Scenario |
| --- | --- |
| Assigning unauthorized fields | Request attempts to alter tenantId or approval status |
| Wrong create/update lifecycle | Creation request carries the ID of an existing record |
| Overwriting omitted data | Payload omits fields, leaving null or defaults on the new entity |
| Loss of metadata | Replacement mapping wipes out version, createdAt, or owner |
| Misused constraints | Storage-oriented constraints do not fit every web operation |
| Schema-coupled API | An entity change inadvertently alters accepted input or response fields |

The actual impact also depends on mappers, accessors, and configuration. Never rely on assuming sensitive fields "will probably be ignored".

A DTO containing only permitted fields makes input boundaries more visible. Even so, you must still map deliberately and enforce permissions at the business layer.

## 3. Distinguishing Validation Layers

| Layer | Example | Appropriate location |
| --- | --- | --- |
| Reading and conversion | Malformed JSON, string cannot convert to number | HTTP message converter |
| Input constraints | Non-blank name, positive price, list not too long | DTO and Bean Validation |
| Access permissions | Which tenant is the caller allowed to create products for? | Security and service |
| Business rules | Can a locked product have its price changed? | Domain / service |
| Concurrency integrity | Two requests creating the same SKU | Unique constraint, version, or appropriate store mechanism |

Validation does not replace authorization. Transactions do not grant permissions. Unique constraints also do not automatically produce an API-friendly error message.

The examples use Java 17, Spring MVC on Spring Boot 3.5, and jakarta.validation. The application must have a compatible Bean Validation provider and configuration; merely adding annotations to source code does not enable validation on every call path. [Bean Validation in Spring](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)

## 4. A Dedicated DTO for Creation

~~~java
package com.example.catalog;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
        @NotBlank
        @Pattern(regexp = "[A-Z0-9][A-Z0-9_-]{2,31}")
        String sku,

        @NotBlank
        @Size(max = 120)
        String name,

        @NotNull
        @DecimalMin("0.01")
        @Digits(integer = 10, fraction = 2)
        BigDecimal price,

        @NotNull
        @Min(0)
        Integer initialStock) {
}
~~~

The example contract:

- SKU is 3 to 32 characters, starting with an uppercase letter or digit; remaining characters may include underscores or hyphens.
- Name must have non-whitespace content and at most 120 characters per the chosen constraint.
- Price is at least 0.01, with at most 10 integer digits and 2 fractional digits.
- Initial stock is required as a non-negative integer.

There is no id, tenantId, approved, or createdBy in this DTO.

### 4.1. Null Constraints Must Be Understood Separately

Many size, format, or range constraints accept null so they can be paired with NotNull when needed. NotBlank inherently includes the requirement that the string be non-null and contain non-whitespace characters.

Therefore, placing only Min(0) on Integer does not express "must be supplied". Using wrapper Integer combined with NotNull distinguishes null from 0 in this creation case. Primitive int typically cannot retain null state after deserialization.

Bean Validation also supports container element constraints and cascade validation. [Jakarta Bean Validation Specification](https://jakarta.ee/specifications/bean-validation/3.0/jakarta-bean-validation-spec-3.0.html)

The DTO above does not distinguish missing from explicit null once both deserialize to null. For create, both are rejected on required fields; for PATCH, a different contract is needed.

### 4.2. Normalization Requires an Explicit Policy

The example chooses to reject lowercase or whitespace-containing SKUs via the format constraint. Do not silently uppercase every SKU without considering business semantics.

Product name can be trimmed of leading/trailing whitespace before constructing the aggregate. Decide whether constraints apply before or after normalization, and preserve the same semantics across other call paths.

Avoid turning invalid data into a default value just to make persistence succeed. Negative prices should not silently become 0 unless business rules explicitly dictate that.

## 5. Controller Triggers Validation and Maps to a Command

The command describes the business operation and carries no JSON-mechanism annotations:

~~~java
package com.example.catalog;

import java.math.BigDecimal;

public record CreateProductCommand(
        String sku,
        String name,
        BigDecimal price,
        int initialStock) {
}
~~~

Controller maps explicitly:

~~~java
package com.example.catalog;

import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PostMapping("/products")
    public ResponseEntity<ProductView> create(
            @Valid @RequestBody CreateProductRequest request) {

        var command = new CreateProductCommand(
                request.sku(),
                request.name(),
                request.price(),
                request.initialStock());

        ProductView created = service.create(command);

        return ResponseEntity
                .created(URI.create("/products/" + created.id()))
                .body(created);
    }
}
~~~

RequestBody goes through an HTTP message converter; Valid triggers validation before processing the input object. With this simple signature, body constraint violations typically raise MethodArgumentNotValidException and are handled as HTTP 400. [RequestBody and validation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html)

Explicitly mapping four fields forms an allowlist of fields for the create command. Never copy all matching properties from payload to entity and hope future schema changes will not introduce sensitive fields.

The command must still be validated in the domain/service because it can arrive from non-HTTP call paths. Valid on the controller does not protect every caller.

## 6. Aggregate and Repository: Illustrated with Spring Data JDBC

The persistence layer below uses Spring Data JDBC for illustration. The Table annotation belongs to relational mapping, while Id and Version belong to Spring Data. This is not a JPA entity configuration.

~~~java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.relational.core.mapping.Table;

@Table("catalog_product")
public record Product(
        @Id Long id,
        UUID tenantId,
        String sku,
        String name,
        BigDecimal price,
        int stock,
        @Version Long version) {

    public static Product create(
            UUID tenantId, CreateProductCommand command) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(command, "command");

        if (command.sku() == null
                || !command.sku().matches(
                        "[A-Z0-9][A-Z0-9_-]{2,31}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        if (command.name() == null
                || command.name().isBlank()
                || command.name().length() > 120) {
            throw new IllegalArgumentException("Invalid name");
        }

        BigDecimal price = command.price();
        if (price == null
                || price.compareTo(new BigDecimal("0.01")) < 0
                || price.scale() > 2
                || (long) price.precision() - price.scale() > 10) {
            throw new IllegalArgumentException("Invalid price");
        }

        if (command.initialStock() < 0) {
            throw new IllegalArgumentException("Invalid stock");
        }

        return new Product(
                null,
                tenantId,
                command.sku(),
                command.name().strip(),
                price,
                command.initialStock(),
                null);
    }
}
~~~

The factory guards creation even when callers bypass MVC. Keep checks pure; do not call repositories from a simple constraint meant only to validate field format.

DTO constraints and domain invariants overlap somewhat, yet serve different boundaries. Shared constants or rules can be reused where appropriate to prevent drift between the two layers; do not force the domain to depend directly on every web detail.

Test schemas and mappings must match: IDs are generated per backend strategy, UUID types are supported, and version is properly configured. For JPA, MongoDB, or other stores, use their corresponding mapping and metadata mechanisms.

Repository:

~~~java
package com.example.catalog;

import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {

    boolean existsByTenantIdAndSku(UUID tenantId, String sku);

    Optional<Product> findByIdAndTenantId(Long id, UUID tenantId);
}
~~~

Derived queries include tenant in the method name to express the scope that must be enforced. They do not supply a trusted tenant themselves: the service must obtain the right value from server context.

## 7. Service Resolves Tenant and Coordinates Creation

An abstraction retrieving the current tenant:

~~~java
package com.example.catalog;

import java.util.UUID;

public interface CurrentTenant {

    UUID requireId();
}
~~~

Implementations must verify the caller and active tenant using the application's authentication mechanism. Never implement requireId by trusting an arbitrary query parameter or header sent by the client.

Response DTO can be independent of the entity:

~~~java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductView(
        Long id,
        String sku,
        String name,
        BigDecimal price,
        int stock,
        Long version) {
}
~~~

Illustrative service:

~~~java
package com.example.catalog;

import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ProductService {

    private final ProductRepository repository;
    private final CurrentTenant currentTenant;

    public ProductService(
            ProductRepository repository,
            CurrentTenant currentTenant) {
        this.repository = repository;
        this.currentTenant = currentTenant;
    }

    @PreAuthorize("hasAuthority('catalog:write')")
    @Transactional
    public ProductView create(CreateProductCommand command) {
        UUID tenantId = currentTenant.requireId();
        Product product = Product.create(tenantId, command);

        if (repository.existsByTenantIdAndSku(
                tenantId, product.sku())) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT,
                    "SKU is already in use");
        }

        Product saved = repository.save(product);

        return new ProductView(
                saved.id(),
                saved.sku(),
                saved.name(),
                saved.price(),
                saved.stock(),
                saved.version());
    }
}
~~~

The example assumes method security is enabled, transaction infrastructure is configured, and calls pass through appropriate beans/proxies. Real systems may use a domain-specific business exception instead of ResponseStatusException to decouple further from HTTP.

Never take tenantId, ID, or initial version from the creation DTO. For immutable aggregates, use the instance returned by save to read the persisted ID and metadata. CrudRepository explicitly states that save may return a different instance from the input instance. [CrudRepository.save contract](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html)

### 7.1. exists Followed by save Still Has a Race Condition

Two transactions can both observe that an SKU does not yet exist, then both proceed to insert it.

If business rules require unique SKUs per tenant, the schema also needs a unique constraint on the tenant and SKU pair. Logical SQL example when mapping uses the corresponding columns:

~~~sql
ALTER TABLE catalog_product
ADD CONSTRAINT uq_product_tenant_sku
UNIQUE (tenant_id, sku);
~~~

Syntax and migrations must fit the actual database. For document stores or other store types, use their corresponding uniqueness mechanisms.

An exists check enables early feedback, but does not replace concurrency constraints. The final uniqueness violation may surface during write execution or transaction commit. Mapping it to 409 requires recognizing the specific known constraint at an appropriate boundary.

Do not turn every DataIntegrityViolationException into "Duplicate SKU": that exception can stem from another constraint, schema mismatch, or a separate root cause requiring its own handling.

## 8. Standardizing Payload Errors Without Leaking Input Data

The API should distinguish errors from an unreadable body from constraint violations on an already parsed object.

A controller advice for the example's simple body signature:

~~~java
package com.example.catalog;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class PayloadErrors {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> invalid(
            MethodArgumentNotValidException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "Payload does not satisfy input requirements");

        problem.setTitle("Invalid input data");
        problem.setProperty("code", "INVALID_PAYLOAD");

        var errors = exception.getBindingResult()
                .getAllErrors()
                .stream()
                .map(error -> new Violation(
                        error instanceof FieldError field
                                ? field.getField()
                                : "$",
                        error.getDefaultMessage()))
                .toList();

        problem.setProperty("errors", errors);
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ProblemDetail> unreadable(
            HttpMessageNotReadableException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "Unable to read payload in requested format");

        problem.setProperty("code", "UNREADABLE_PAYLOAD");
        return ResponseEntity.badRequest().body(problem);
    }

    public record Violation(String path, String message) {
    }
}
~~~

The example omits rejected values, the full request body, and internal parser messages from the response. Clients can fix fields based on path and message, while the system can still use stable error codes and its chosen localization mechanism.

The advice above does not cover every validation type across all controller signatures. When placing constraints directly on method parameters, Spring MVC may throw HandlerMethodValidationException. Proxied method validation also has its own error path. Map all cases that your application actually uses. [Validation levels in Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html)

If a controller accepts BindingResult directly to handle errors, check for errors before calling the service. Never observe errors and still proceed to save as normal.

## 9. Undeclared Fields in the DTO Need an Explicit Policy

A request might attempt to send extra fields:

~~~json
{
  "sku": "BOOK_001",
  "name": "Spring Data",
  "price": 100.00,
  "initialStock": 5,
  "tenantId": "tenant-other",
  "approved": true,
  "version": 999
}
~~~

CreateProductRequest has no tenantId, approved, or version fields. Even so, the HTTP response still depends on deserializer configuration:

- Strict policy: reject unknown properties.
- Extensible policy: ignore unknown properties without mapping them into internal state.

Both must be tested; do not assume a field being absent from the DTO always guarantees HTTP 400.

With Spring Boot 3.5 and Jackson 2 as used in the examples, a strict configuration option is:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

This is an example configuration for an application using this lesson. Its effect must be confirmed against the actual mapper/converter, especially when customizing mappers or supporting multiple media types. [Boot 3.5 Jackson integration](https://docs.spring.io/spring-boot/3.5/reference/features/json.html)

Accepting a Java type does not necessarily mean the JSON originally used the matching literal type: mappers may have coercion rules. If the API requires price to be a JSON number rather than a convertible string, configure and test that exact rule.

### 9.1. JSON Body and Form Binding Do Not Share Every Mechanism

WebDataBinder can configure allowed fields for compatible property-binding paths. This is useful for model attributes/form objects. However, do not assume setAllowedFields automatically filters properties in JSON RequestBody deserialized by Jackson.

Input DTOs and explicit mapping still help express the contract on every data ingestion path. [WebDataBinder and InitBinder](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-initbinder.html)

## 10. Nested Payloads, Collections, and Cross-Field Constraints

An API creating multiple products can use a wrapper DTO:

~~~java
package com.example.catalog;

import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record BatchCreateProductRequest(
        @NotEmpty
        @Size(max = 50)
        List<@NotNull @Valid CreateProductRequest> products) {
}
~~~

Both the container and its elements must be validated:

- NotEmpty requires the list to be non-null and contain at least one element.
- Size caps the element count per contract.
- NotNull on the type argument rejects null elements.
- Valid triggers nested validation on each child request.

Valid alone does not mean every child object must be non-null. If child objects are required, add the corresponding null constraint.

For rules like startDate not after endDate, per-field constraints are insufficient. Use class-level constraints or appropriate business checks, and return errors with clear paths/conventions.

Do not run an expensive query per element solely for basic format validation. For batch operations, decide clearly whether all items succeed together or individual item results are allowed; transactions and errors must reflect that decision.

Collection Size limits are checked after the body has been deserialized into an object. Request size limits, parser complexity limits, or element limits prior to object instantiation are separate mechanisms when infrastructure requires them.

## 11. Create, Replace, and PATCH Require Distinct Contracts

Using the same large DTO for every operation often leads to many "conditionally required" fields. Validation groups can be used where genuinely appropriate, but per-operation DTOs usually clarify edit permissions and field semantics better.

| Operation | Questions to settle |
| --- | --- |
| Create | Which fields are required, and which are server-assigned? |
| Replace | Does the request represent the full slice of state the client may replace? |
| PATCH | How does an omitted field differ from an explicit null? |
| State transition | Who is allowed to transition from which state to which state? |

### 11.1. Do Not Overload null with Two Meanings at Once

Example of updating a name:

| Payload | A PATCH policy might choose |
| --- | --- |
| Name omitted | Keep current name |
| Name has valid string | Rename |
| Name is null | Reject because name cannot be null |
| Name is blank string | Reject per invariant |

A record with only String name cannot preserve the difference between an omitted field and an explicit null if both deserialize to null.

You need a mechanism that records field presence or a designed and tested patch format. Do not treat Optional as an automatic solution for all missing/null semantics.

### 11.2. Updating an Aggregate Already Authorized for Reading

An update path should:

1. Accept the ID from the API-specified location and a DTO containing only allowed changes.
2. Obtain tenant/actor from server context.
3. Load the aggregate by both ID and permitted scope.
4. Check status and expected token/version if required by the contract.
5. Apply changes deliberately while preserving protected metadata.
6. Save within an appropriate transaction boundary and handle concurrency conflicts.

Do not construct a new Product from an update request and arbitrarily assign the old ID and a null version. That can break new-entity detection, update lifecycles, or module optimistic locking.

If the API accepts expectedVersion or uses If-Match, that value is a concurrency precondition to verify. It does not grant the client permission to write arbitrary version metadata onto the record.

Checking client-known version and checking version at write time can guard different intervals. Designs must preserve both meanings when business rules require them.

## 12. Server-Managed Metadata and Auditing

A field ownership policy should be written down clearly:

| Field | Management source in the example |
| --- | --- |
| SKU, name, price, initial stock | Validated payload and authorized actor |
| Tenant | Authenticated tenant context |
| ID | Application/store ID assignment strategy |
| Version | Storage module concurrency mechanism |
| CreatedBy, LastModifiedBy | Actor from trusted auditing infrastructure |
| CreatedDate, LastModifiedDate | Time source from auditing infrastructure |
| Approval status | Authorized use case and state transition rules |

Spring Data provides auditing abstractions for creator/modifier and timestamps, but they must be configured per store. Adding fields to an entity or omitting them from a DTO does not automatically enable auditing. [Auditing in Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/auditing.html)

The Product JDBC example above only illustrates ID and version, without full auditing configured. Do not assume creator/timestamp metadata is automatically persisted in that example.

Auditing also does not replace authorization. Having createdBy in stored data does not mean every query is automatically scoped to the current user.

Response DTOs can expose version to support conditional updates when the contract requires it. Never expose the entire entity, tenant, or internal metadata in every response simply for that reason.

## 13. Payload Projections and Filter DTOs Also Need Separate Boundaries

Spring Data supports reading payloads via projections in certain web integrations, such as ProjectedPayload with data-extraction expressions. The ability to extract a value does not prove that value is validated, authorized for use, or suitable for update semantics.

If using interface projections for input, verify how constraints on getters, nested objects, and missing-field errors behave under your actual infrastructure. Do not assume identical behavior to record DTOs across all configurations. [Web databinding and payload projection](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)

For search filters, use a dedicated DTO instead of reusing CreateProductRequest or binding directly to the entity as criteria. Entity defaults, metadata fields, or client-supplied tenants can skew search semantics.

Derived queries or Query by Example help express queries; access permissions must still be enforced in the query scope or appropriate policy. A valid payload must never widen data scope on its own.

## 14. Testing Invalid Bodies Before the Service Is Called

MVC test example based on Boot 3.5, with Spring Security Test and Mockito. The test adopts the policy rejecting unknown properties:

~~~java
package com.example.catalog;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@WebMvcTest(
        controllers = ProductController.class,
        properties =
                "spring.jackson.deserialization.fail-on-unknown-properties=true")
@Import(PayloadErrors.class)
@WithMockUser(authorities = "catalog:write")
class ProductPayloadTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ProductService service;

    @Test
    void invalidValuesDoNotReachService() throws Exception {
        mvc.perform(post("/products")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "sku": "BOOK_001",
                                  "name": "   ",
                                  "price": -1,
                                  "initialStock": null
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_PAYLOAD"))
                .andExpect(jsonPath("$.errors").isArray());

        verifyNoInteractions(service);
    }

    @Test
    void unknownServerManagedFieldIsRejected() throws Exception {
        mvc.perform(post("/products")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "sku": "BOOK_001",
                                  "name": "Spring Data",
                                  "price": 100.00,
                                  "initialStock": 5,
                                  "tenantId": "tenant-other"
                                }
                                """))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }
}
~~~

WithMockUser and csrf serve test environments with matching security setup; when using custom authentication mechanisms, configure the appropriate test context. Do not disable security filters and assume tests reflect the fully protected API.

MockitoBean replaces the service bean in the context with a mock. Therefore, this test verifies the MVC boundary, not whether the real service's permissions, tenant scoping, domain factory, or transactions work. [Bean overriding with MockitoBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)

These code snippets illustrate test design, not a report of a specific environment having been executed successfully.

### 14.1. Evidence Still Required at Other Layers

| Case | Required evidence |
| --- | --- |
| Valid payload | Command carries only allowed fields and response matches contract |
| Price with too many digits | Constraint rejects the exact field |
| Batch with null or invalid element | Cascade and container constraints operate |
| Non-HTTP caller sends invalid command | Domain/service rejects before writing |
| Product creation | Tenant is taken from trusted context |
| Two tenants use the same SKU | Behavior matches chosen uniqueness scope |
| Two requests in same tenant create same SKU | Store constraint protects uniqueness |
| Updating another tenant's object | Cannot modify resources outside permission |
| PATCH omitted field vs. explicit null | Distinct outcomes per contract |
| Concurrent update | Version / concurrency preconditions are respected |
| Auditing | Fields cannot be overwritten by payload; actor/time sources are accurate |
| Response | No internal out-of-contract fields appear |

A mocked repository does not prove the database has a unique constraint. A repository test does not prove controller validation works. Every test layer must match what it actually observes.

## 15. Common Design Mistakes

| Practice | What to fix |
| --- | --- |
| RequestBody is the entity and saved immediately | Use an input DTO and operation-specific mapping |
| Relying solely on Valid on the controller | Protect non-HTTP business call paths as well |
| Trusting tenantId or createdBy from JSON | Obtain values from authenticated server context |
| Ignoring null vs. missing in PATCH | Track presence information and define semantics |
| Copying all properties onto the entity | Allowlist fields or configure mappers explicitly |
| Using exists as the sole proof of uniqueness | Enforce concurrency constraints at the store |
| Resetting version on update | Preserve proper lifecycle and optimistic locking conditions |
| Reusing the same DTO for create, approve, and search | Separate by permissions and semantics of each operation |
| Turning all database errors into user errors | Map only clearly identified causes |
| Returning full exceptions or rejected values | Use safe error codes/paths per contract |

## 16. Self-Check

1. Why should an entity that already has constraints still not automatically serve as a request DTO?
2. How do NotNull and Min(0) protect two different things?
3. Does Valid on a controller protect a service call coming from a background job?
4. Why should tenant, ID, and auditing metadata never be copied from creation JSON?
5. How can two requests that both pass existsByTenantIdAndSku still cause a conflict?
6. What information is missing in a DTO containing only String name when handling PATCH?
7. How does client-supplied expected version differ from permission to overwrite version metadata?
8. Why does an MVC test using a mocked service not prove database constraints or authorization work?
9. When using payload projections, what additional behaviors must be verified?

A clear input boundary defines what data clients may send, how that data is validated, and what permissions the operation requires. Dedicated DTOs, explicit mapping, business invariants, and store constraints work together so Spring Data repositories and metadata are used accurately within the capabilities of each store type.
