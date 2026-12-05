# Designing DTOs and Validating Before Accessing Data

## Context

In a Spring Boot application using Spring Data KeyValue, data typically flows from an HTTP request through the controller and service before reaching `KeyValueTemplate`, the repository, and the adapter. If you accept an entity directly from the request, clients may send fields that the API did not intend to allow them to modify, bypass business rules, or introduce malformed data into the store.

A DTO (Data Transfer Object) establishes a clear contract between the API and the application layer. Bean Validation checks that contract before the service performs read/write operations. With the Map adapter, the in-memory store does not automatically enforce a schema or data constraints the way some databases do; therefore, validation at the application boundary is especially important.

The `SPRING_DATA_KEY_VALUE` module focuses on entities, keyspaces, `KeyValueTemplate`, repositories, Map storage, querying, and application integration. This lesson guides you through designing request/command/response DTOs, validating data in controllers and services, handling nested and cross-field validation, bounding query inputs, mapping errors, and writing tests to ensure invalid requests are blocked before accessing data.

## 1. Why Not Accept Entities Directly from Requests?

An entity is Spring Data's persistence and mapping model. A DTO is the data exchange model over the API. The two models may share several field names, yet they serve different purposes.

Suppose an entity has the following properties:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;
    private int age;
    private boolean active;
    private String internalNote;

    // Constructor, getters, and setters omitted.
}
```

If the controller accepts `Customer` directly:

```java
@PostMapping("/customers")
public Customer create(@RequestBody Customer customer) {
    return repository.save(customer);
}
```

a client could send `id`, `active`, or `internalNote` even though the customer creation API should not allow clients to dictate those fields. This is a mass assignment risk: input data can overwrite internal state if the object is bound directly.

DTOs let you declare only the fields permitted as input—for example, accepting only name, email, and age. The service generates the ID, default status, and internal fields itself. The entity thus remains under the application's control.

## 2. Distinguishing Request DTOs, Commands, and Response DTOs

DTOs can be organized by purpose:

| Type | Data Direction | Purpose |
| --- | --- | --- |
| Request DTO | Client → Controller | Describes the payload and validation of the HTTP API |
| Command | Controller → Service | Expresses the business intent to be executed |
| Response DTO | Service → Client | Returns only the fields the API allows to be public |

In small applications, the request DTO and command may share a single type. When API rules differ from business rules or when multiple adapters/APIs exist, separating the two types avoids letting HTTP annotations dictate the service layer.

Response DTOs should also not return the entity directly. Dedicated mapping helps the application control which fields are exposed publicly, avoiding leaking internal notes, internal versions, or store metadata.

## 3. Declaring DTOs with Bean Validation

With Spring Boot 3 and Jakarta Validation, you can use records to define immutable requests:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
        @NotBlank(message = "Customer name must not be blank")
        @Size(max = 120, message = "Customer name must be at most 120 characters")
        String fullName,

        @NotBlank(message = "Email is required")
        @Email(message = "Email format is invalid")
        @Size(max = 254, message = "Email is too long")
        String email,

        @Min(value = 18, message = "Customer must be at least 18 years old")
        @Max(value = 120, message = "Age exceeds limit")
        int age) {
}
```

The annotations declare rules right next to each field:

- `@NotNull`: the value must not be null.
- `@NotBlank`: the string must not be null, empty, or consist only of whitespace.
- `@NotEmpty`: the string, collection, or map must not be null or empty.
- `@Size`: bounds string length or collection size.
- `@Email`: checks email address syntax according to the validator.
- `@Min`, `@Max`: bounds numeric values.
- `@Positive`, `@PositiveOrZero`: constrains the sign of a number.
- `@Pattern`: constrains a string against a regular expression.

`@Email` validates the string's format according to the validator; it does not confirm that the mailbox exists, can receive mail, or belongs to the user. If email serves as a business identifier, add a separate verification workflow.

For required numeric or boolean fields, consider using wrapper types such as `Integer` or `Boolean` if you need to distinguish "client omitted the field" from `0` or `false`. Primitives cannot represent null; during deserialization, a missing field typically receives the primitive's default value.

Spring Boot 2 typically uses the `javax.validation.*` namespace; Spring Boot 3 and later use `jakarta.validation.*`. Choose imports matching your application's major version and do not mix both namespaces in the same DTO.

## 4. Activating Validation in the Controller

Place `@Valid` on the request body so Spring MVC runs Bean Validation before invoking the controller method:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CustomerController {

    private final CustomerService customerService;

    CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @PostMapping("/customers")
    @ResponseStatus(HttpStatus.CREATED)
    CustomerResponse create(
            @Valid @RequestBody CreateCustomerRequest request) {
        return customerService.create(request);
    }
}
```

If the request violates constraints, Spring MVC raises a validation error and does not invoke the controller method body under the normal binding/validation flow. Consequently, the service is not called and the repository/`KeyValueTemplate` is never accessed.

For Bean Validation to work, the project needs an implementation provider, typically included via Spring Boot's validation starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

If the provider is missing, annotations still compile when the API is on the classpath, but runtime validation may not trigger as expected. Check the dependency graph and write endpoint integration tests.

## 5. Separating DTO Mapping from the Entity

The service receives validated data and then maps it to the entity. For example:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public CustomerResponse create(CreateCustomerRequest request) {
        String id = UUID.randomUUID().toString();

        Customer customer = new Customer(
                id,
                request.fullName().trim(),
                request.email().trim().toLowerCase(java.util.Locale.ROOT),
                request.age(),
                true);

        Customer saved = operations.insert(id, customer);

        return new CustomerResponse(
                saved.getId(),
                saved.getFullName(),
                saved.getEmail(),
                saved.getAge(),
                saved.isActive());
    }
}
```

`operations.insert(id, customer)` expresses creation intent and avoids relying on `save` classifying a new entity by ID or version. With the Map adapter, `insert` reports a duplicate if the key already exists. When the ID is a newly generated UUID, collisions are very rare, but it is still good practice to let the adapter enforce the proper contract.

Response DTO:

```java
public record CustomerResponse(
        String id,
        String fullName,
        String email,
        int age,
        boolean active) {
}
```

This example assumes the entity has a corresponding constructor and getters. Mapping is performed explicitly so the service determines the ID, default status, and email normalization before writing.

## 6. Validation Must Align with Data Normalization

Many applications normalize data before saving, such as trimming whitespace or lowercasing emails. Validation rules must be consistent with the normalization policy.

A pipeline may consist of:

1. Checking whether the payload has the expected structure and data types.
2. Checking basic constraints such as required, length, and format.
3. Normalizing according to published rules.
4. Checking business constraints on the normalized values.
5. Converting to an entity and executing the data operation.

For example, if an email is normalized by trimming and lowercasing, uniqueness checks must use the normalized value. If `@Email` validation runs before trimming, an email with leading or trailing spaces may be rejected; that may be the intended policy, or you may need an explicit canonicalization step before validation. Do not silently alter input in ways clients cannot predict.

A safe approach is for the API specification to require emails without leading or trailing whitespace, validate directly, and then canonicalize before storing. If you want automatic trimming prior to validation, implement a tested binding/normalization step and ensure error messages reflect the processed value accurately.

## 7. Validation for Nested DTOs and Collections

If a request contains an address or a list of tags, use `@Valid` to trigger nested validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import java.util.List;

public record AddressRequest(
        @NotBlank
        @Size(max = 80)
        String city,

        @NotBlank
        @Size(max = 20)
        String postalCode) {
}

public record CreateCustomerWithAddressRequest(
        @NotBlank @Size(max = 120) String fullName,
        @NotBlank @jakarta.validation.constraints.Email String email,
        @Valid AddressRequest address,
        @NotEmpty @Size(max = 20)
        List<@NotBlank @Size(max = 40) String> tags) {
}
```

`@Valid` on `address` instructs the validator to recurse into the child object. Type-use constraints on list elements validate each tag, while `@Size(max = 20)` bounds the number of elements.

If the address is required, add `@NotNull` alongside `@Valid`. `@Valid` by itself does not mean the object must be present; it only requests cascading validation when the object is non-null.

Do not accept unbounded collections from clients. A payload containing hundreds of thousands of elements can exhaust memory before the service ever touches the store. Bound element counts, string sizes, and total request body size both in DTOs and in appropriate HTTP configurations.

## 8. Cross-Field Validation

Some rules depend on multiple fields—for example, `startDate` must precede `endDate`, or at least one of `email` and `phone` must be provided. You can use a class-level constraint with a custom validator.

Annotation:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Target(TYPE)
@Retention(RUNTIME)
@Constraint(validatedBy = DateRangeValidator.class)
public @interface ValidDateRange {
    String message() default "Start date must be before end date";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Validator:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, DateRangeRequest> {

    @Override
    public boolean isValid(
            DateRangeRequest value,
            ConstraintValidatorContext context) {

        if (value == null || value.startDate() == null || value.endDate() == null) {
            return true;
        }

        return value.startDate().isBefore(value.endDate());
    }
}
```

DTO:

```java
import jakarta.validation.constraints.NotNull;
import java.time.LocalDate;

@ValidDateRange
public record DateRangeRequest(
        @NotNull LocalDate startDate,
        @NotNull LocalDate endDate) {
}
```

The validator returns `true` when either field is null so that `@NotNull` constraints report their own errors separately. That way, a "missing date" error is not masked by a date comparison error. For more complex rules, you can attach the violation to a specific property using `ConstraintValidatorContext`.

## 9. Validation at the Service Boundary

Controller validation protects HTTP endpoints, but a service may also be invoked by message consumers, scheduled jobs, command-line runners, or other services. If a rule must hold for every caller, enforce it at the service boundary as well.

Spring method validation can be enabled with `@Validated` on the bean together with a Bean Validation provider:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

@Service
@Validated
public class CustomerApplicationService {

    public void updateEmail(
            @NotBlank String customerId,
            @Valid UpdateCustomerEmailCommand command) {
        // Only access the repository after method validation succeeds.
    }
}
```

Example command:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record UpdateCustomerEmailCommand(
        @NotBlank @Email String email) {
}
```

Method validation relies on Spring proxies; internal calls from one method to another within the same object (self-invocation) may bypass the proxy and fail to trigger validation. When validation is a mandatory invariant, invoke the validator explicitly inside the service or structure bean boundaries to avoid relying on self-invocation.

Not all validation can complete prior to any data access. Syntax, format, value range, and cross-field checks can run before reading the store. However, checks that depend on current state—such as "is this email already taken?" or "does this customer exist?"—require reading the store. Distinguish pure input validation from data-dependent business checks.

## 10. Validating IDs Before Accessing the KeyValue Store

IDs from path variables or requests should be validated before calling the repository or template:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record CustomerIdRequest(
        @NotBlank
        @Pattern(regexp = "[A-Za-z0-9-]{1,64}")
        String id) {
}
```

For endpoints using path variables, you can place constraints on controller parameters when method validation is enabled:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@Validated
@RestController
public class CustomerLookupController {

    private final CustomerService customerService;

    CustomerLookupController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @GetMapping("/customers/{id}")
    CustomerResponse get(
            @PathVariable @NotBlank @Size(max = 64) String id) {
        return customerService.getById(id);
    }
}
```

Pattern rules should reflect the real ID format. If IDs are UUIDs, use a UUID parser and return a clear error rather than using an overly broad regex. Do not use a null or blank ID to represent "not found"; a syntactically valid ID with no stored value is a distinct case, typically mapped to 404.

The snippet uses class-level `@Validated` to illustrate proxy-based method validation. In Spring Framework 6.1 and later, if you prefer built-in MVC method validation and receiving `HandlerMethodValidationException`, omit `@Validated` from the controller; constraints on handler parameters will be handled by MVC. If you keep `@Validated`, proxy method validation may take precedence and exceptions will follow the proxy's method validation mechanism.

## 11. Bounding Filters, Sorting, and Paging

Search requests also need DTOs and validation. For example:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;

public record CustomerSearchRequest(
        @Size(max = 254) String email,
        Boolean active,
        @Min(18) @Max(120) Integer minimumAge,
        @Min(0) Integer page,
        @Min(1) @Max(100) Integer size,
        CustomerSortField sortBy,
        SortDirection direction) {
}

enum CustomerSortField {
    EMAIL, AGE, FULL_NAME
}

enum SortDirection {
    ASC, DESC
}
```

Enums constrain which sort fields and directions the API accepts. When constructing a `Sort` or Querydsl `OrderSpecifier`, the service maps the enum to fixed properties or paths. Never pass client-supplied property names directly into query expressions.

Bounding page size helps prevent requests from accidentally reading the entire keyspace. With the Map adapter, filtering, sorting, and paging may be processed in memory; a small page size does not necessarily mean the adapter scans only that many entries. If you need predictable performance on large datasets, evaluate a backend with server-side indexing and paging.

## 12. Business Checks That Require Accessing the Store

Some rules can only be verified by reading current data:

- Does the email already exist in the `customers` keyspace?
- Does the entity with that ID exist for updating?
- Does the current status permit transitioning to the new status?
- Has the record count reached the quota?

Perform pure data validation first, then read the store to check state-dependent rules. For example:

```java
public CustomerResponse updateEmail(String id, UpdateCustomerEmailCommand command) {
    validateId(id);
    validateEmail(command.email());

    Customer customer = operations.findById(id, Customer.class)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    String normalizedEmail = command.email()
            .trim()
            .toLowerCase(java.util.Locale.ROOT);

    customer.setEmail(normalizedEmail);
    Customer saved = operations.update(customer);

    return mapper.toResponse(saved);
}
```

`validateId` and `validateEmail` should run before `findById` so malformed requests do not trigger store access. Confirming that the customer exists requires reading the store. If you check uniqueness and then write, a race condition still exists when concurrent requests create or update the same email; you need a backend unique/atomic mechanism or appropriate synchronization if strict guarantees are required.

## 13. Mapping Validation Errors to HTTP Responses

Do not return stack traces or internal exceptions to clients. Use `@RestControllerAdvice` to standardize errors:

```java
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<Map<String, Object>> handleValidation(
            MethodArgumentNotValidException exception) {

        Map<String, String> errors = exception.getBindingResult()
                .getFieldErrors()
                .stream()
                .collect(Collectors.toMap(
                        error -> error.getField(),
                        error -> error.getDefaultMessage(),
                        (first, second) -> first));

        return ResponseEntity.badRequest().body(Map.of(
                "status", 400,
                "error", "VALIDATION_FAILED",
                "fieldErrors", errors));
    }
}
```

This is an example for request body binding/validation errors. In Spring Framework 6.1 and later, controller method validation may be represented by `HandlerMethodValidationException`; service method validation may throw `ConstraintViolationException`. Handle the exception types appropriate to your application's version and actual validation mechanism.

Common HTTP conventions:

| Scenario | Suggested HTTP Status | Application Error Code |
| --- | --- | --- |
| Malformed payload or missing required field | 400 Bad Request | `VALIDATION_FAILED` |
| Valid ID but entity does not exist | 404 Not Found | `CUSTOMER_NOT_FOUND` |
| Creating an entity with an existing key | 409 Conflict | `DUPLICATE_CUSTOMER` |
| Caller lacks permission to perform operation | 403 Forbidden | `ACCESS_DENIED` |
| Store temporarily unavailable | 503 Service Unavailable | `STORE_UNAVAILABLE` |

Do not return HTTP 400 for every backend failure. Input validation, duplicate keys, not found, and infrastructure failures have different causes and require distinct responses.

## 14. Validation Groups for Multiple Use Cases

An entity or DTO might be used across multiple flows, but you should not lump all rules into one annotation set when create and update have different requirements. Bean Validation supports groups to apply constraints by use case.

Example marker interface declarations:

```java
import jakarta.validation.groups.Default;

public interface CreateOperation extends Default {
}

public interface UpdateOperation extends Default {
}
```

DTO:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Null;
import jakarta.validation.constraints.Size;

public record CustomerMutationRequest(
        @Null(groups = CreateOperation.class)
        @NotBlank(groups = UpdateOperation.class)
        String id,

        @NotBlank
        @Size(max = 120)
        String fullName) {
}
```

When using groups, select the group when invoking validation via `@Validated(CreateOperation.class)` or `@Validated(UpdateOperation.class)`. Constraints without an explicit group belong to `Default`; if only a custom group is activated, `Default` constraints are not automatically applied unless a group sequence or inheritance is designed accordingly. For clear APIs, two separate DTOs for create and update are often easier to understand than one DTO with multiple groups.

## 15. Testing to Ensure Validation Happens Before Data Access

Do not only assert a 400 response; verify that the repository or `KeyValueOperations` is not invoked when input is invalid.

Example controller/service unit test with mocks:

```java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(CustomerController.class)
class CustomerControllerValidationTest {

    @Autowired
    private MockMvc mvc;

    @MockBean
    private CustomerService customerService;

    @Test
    void rejectsInvalidEmailBeforeCallingService() throws Exception {
        mvc.perform(post("/customers")
                .contentType("application/json")
                .content("""
                        {
                          "fullName": "An Nguyen",
                          "email": "not-an-email",
                          "age": 25
                        }
                        """))
                .andExpect(status().isBadRequest());

        verify(customerService, never()).create(
                org.mockito.ArgumentMatchers.any());
    }
}
```

The example uses text blocks and therefore requires Java 15 or later. In Spring Boot 3.4 and later, `@MockBean` has been deprecated in favor of the new bean override mechanism; use the annotation appropriate for your project version. Test slices must also import the necessary MVC/validation configuration.

Additional tests to include:

- Required fields that are null, empty, and whitespace-only.
- Strings exceeding `@Size`.
- Numeric values outside permitted ranges.
- Nested DTOs and individual collection elements.
- Cross-field rules.
- Malformed IDs blocked before `findById`.
- Oversized page sizes rejected before querying.
- Consistent email normalization during uniqueness checks and persistence.
- Duplicate/not-found errors mapped differently from validation errors.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Accepting entities directly from requests | Clients can overwrite internal fields or IDs | Use request DTOs with a field allowlist |
| Adding annotations without `@Valid` | Request body constraints do not execute at the boundary | Add `@Valid` and test the endpoint |
| Validating only in the controller | Other callers can bypass validation | Enforce invariants at the service boundary when needed |
| Assuming `@Valid` means required | Null objects skip cascading validation | Combine `@NotNull` with `@Valid` |
| Using primitives for optional fields | Cannot distinguish missing field from 0/false | Use wrapper types and appropriate constraints |
| Allowing unbounded filters/sorting/paging | Wastes heap and CPU, especially with Map adapter | Allowlist fields and cap page/filter sizes |
| Concatenating request properties into queries | Can produce unintended query expressions | Map enums to fixed properties/paths |
| Checking email existence only before writing | Race condition between check and write | Use unique/atomic primitives if the backend supports them |
| Returning entities directly | Leaks internal fields and couples API to mapping | Use response DTOs |
| Assuming Map adapter validates schema | Invalid data can go straight into the store | Validate at the application boundary and in the service |

## 17. Recommended Integration Flow

```mermaid
flowchart TD
    A[HTTP request] --> B[Deserialize request DTO]
    B --> C[Bean Validation]
    C -->|Invalid| D[400 Validation response]
    C -->|Valid| E[Map DTO to command]
    E --> F[Service validation and authorization]
    F -->|Violates pure data rules| G[Business validation error]
    F -->|Needs state check| H[Read KeyValue repository/store]
    H --> I[Apply business rules]
    I --> J[Map command to entity]
    J --> K[KeyValueTemplate / Repository]
    K --> L[Map entity to response DTO]
    L --> M[HTTP response]
```

This flow separates validation that can run prior to accessing the store from business checks that depend on current state. Pure data constraints should run as early as possible; reading the store happens only after the request passes basic validation.

## Conclusion

DTOs define precisely what data an API is allowed to accept and return. Bean Validation checks structure, format, value ranges, nested objects, and cross-field relationships before the service accesses the repository or `KeyValueTemplate`. The service continues to guard business invariants for callers that do not go through an HTTP controller.

With Spring Data KeyValue and the Map adapter, do not expect the store to enforce a schema automatically. Separate requests, commands, and responses from entities, bound filters/sorting/paging, normalize data under a clear policy, and validate IDs before reads and writes. Rules that depend on current state, such as uniqueness, still require accessing the store and must account for race conditions. Tests should prove that invalid input is blocked before reaching the repository while distinguishing validation errors from not-found, duplicate, and infrastructure failures.

## References

- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Jakarta Bean Validation — Specification](https://jakarta.ee/specifications/bean-validation/)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
