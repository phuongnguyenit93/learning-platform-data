# Validation, Error Messages, and Service-Layer Handling Boundaries

In the **SPRING_DATA_KEY_VALUE** module, applications work with entities through keyspaces, IDs, `KeyValueTemplate`, and repositories. Even though the Map adapter makes storing and reading data in memory simple, applications still need to validate input data, enforce business rules, and handle errors occurring during store access.

A maintainable design places each responsibility at the right boundary: the API validates incoming data structure, the domain/service layer enforces business rules, the repository executes storage operations, and the API layer translates errors into appropriate caller messages. As a result, errors carry clear meaning, avoid leaking internal details, and prevent services from depending on how a particular adapter implements its Map.

## 1. Layering Validation and Error Handling

A request passes through multiple layers before data is persisted. Each layer should own a specific set of checks:

```mermaid
flowchart TD
    A[HTTP request / input] --> B[Controller: structure and format]
    B -->|Valid| C[Service: business rules]
    B -->|Invalid input| X[400 Bad Request]
    C -->|Valid| D[Repository / KeyValueTemplate]
    C -->|Rule violation| Y[Domain exception]
    D -->|Success| E[Response]
    D -->|Storage error| Z[Infrastructure exception]
    Y --> H[Exception handler]
    Z --> H
    H --> I[Appropriate error message]
```

| Boundary | Responsibility | Example |
|---|---|---|
| Controller/API | Validate format, required fields, request limits | Non-blank ID, valid email format |
| Domain/Service | Enforce business rules and valid state | Disallow updating a non-existent customer |
| Repository/Adapter | Execute save, read, delete operations and report access errors | Error when the adapter/backend cannot complete an operation |
| API exception handler | Map exceptions to HTTP status codes and safe payloads | 404 for a non-existent resource |

Do not place all validation inside the controller. Services can also be invoked by schedulers, message consumers, or tests without going through HTTP; therefore, critical business rules must be guarded in the service/domain layer.

## 2. Distinguishing Input Validation from Business Rules

Input validation checks whether the request has the shape and format accepted by the API. For example:

- The ID must not be blank.
- The name must not exceed the allowed length.
- The email must have a valid format.
- Quantities must fall within an accepted value range.

Business rules check whether an action is valid in the system's current state. For example:

- Disallow updating a customer that does not exist.
- Disallow changing an entity's ID after creation.
- Allow state transitions only along defined business steps.
- An operation must not delete data still referenced by business rules.

A request may be syntactically valid yet violate a business rule. Conversely, a business rule should not rely solely on DTO annotations because the service may be called from many different entry points.

## 3. Validating Requests with Bean Validation

In Spring MVC APIs, you can use Jakarta Bean Validation to declare constraints on DTOs. The controller must trigger validation with `@Valid` (or the equivalent mechanism for the parameter type and Spring version in use).

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
        @NotBlank String id,
        @NotBlank @Size(max = 100) String name,
        @NotBlank @Email String email
) {
}
```

The controller receives the validated DTO:

```java
@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService customerService;

    public CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @PostMapping
    public CustomerResponse create(
            @Valid @RequestBody CreateCustomerRequest request) {
        Customer customer = customerService.create(
                new CreateCustomerCommand(
                        request.id(), request.name(), request.email()
                )
        );

        return CustomerResponse.from(customer);
    }
}
```

When a request violates a constraint, Spring MVC can reject it before calling the service and throw a validation error such as `MethodArgumentNotValidException`. A Bean Validation implementation must be present on the classpath for the annotations to execute. Merely putting `@NotBlank` on a DTO without enabling validation is not enough.

## 4. Protecting Invariants in the Domain and Service

Entities or domain factories should guard conditions that must always hold, even when objects are created outside HTTP flows.

```java
public record CreateCustomerCommand(
        String id,
        String name,
        String email
) {
}

public class InvalidCustomerException extends RuntimeException {

    public InvalidCustomerException(String message) {
        super(message);
    }
}
```

The service validates data before saving:

```java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public Customer create(CreateCustomerCommand command) {
        if (command == null) {
            throw new InvalidCustomerException("Invalid customer information");
        }
        if (command.id() == null || command.id().isBlank()) {
            throw new InvalidCustomerException("Customer ID must not be blank");
        }
        if (command.name() == null || command.name().isBlank()) {
            throw new InvalidCustomerException("Customer name must not be blank");
        }

        Customer customer = new Customer(
                command.id().trim(),
                command.name().trim(),
                command.email()
        );

        return customerRepository.save(customer);
    }

    public Customer getRequired(String id) {
        return customerRepository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }
}
```

The example illustrates placing checks in the service; in real applications, conditions can be consolidated into a domain factory or validator to avoid duplication. Rules should live where sufficient information exists to evaluate them and must not be bypassed by non-controller call paths.

## 5. Defining Exceptions with Business Meaning

Do not use one generic exception for every situation. Clearly named exceptions help callers distinguish failures and decide how to respond.

```java
public class CustomerNotFoundException extends RuntimeException {

    public CustomerNotFoundException(String id) {
        super("Customer not found with ID: " + id);
    }
}

public class CustomerConflictException extends RuntimeException {

    public CustomerConflictException(String message) {
        super(message);
    }
}

public class CustomerStoreException extends RuntimeException {

    public CustomerStoreException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Common error categories:

| Category | Example | How to Handle |
|---|---|---|
| Validation | Blank ID, malformed email | Return a correctable input error |
| Domain | Invalid state transition | Reject the action and explain the rule |
| Not found | No entity for the given ID | Return 404 in an API or equivalent outcome in other protocols |
| Conflict | Current state conflicts with request | Return 409 when using HTTP |
| Storage/infrastructure | Adapter or backend throws an access error | Log internally and return an appropriate server error |
| Unexpected | Unforeseen error | Handle in a fallback handler without leaking internal details |

Exception names should reflect the actual condition. Do not throw `CustomerConflictException` merely because `save` receives an existing ID if the adapter has upsert/overwrite semantics; define the application's rule explicitly and enforce it in the right layer.

## 6. Handling Missing Entities

Methods like `findById` return `Optional<T>`. The service should clearly decide whether missing data is a normal empty result or a business error.

```java
public Customer getRequired(String id) {
    return customerRepository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));
}
```

For a single-customer detail API, not found is typically mapped to HTTP 404. For a list search query, an empty result is normally valid and should not throw an exception.

Do not throw an exception for every empty result. Choose the representation based on business meaning: "no search results" differs from "request to update a non-existent resource."

## 7. Special Considerations for IDs and KeyValue `save` Semantics

In a key-value store, the keyspace and ID pair identifies the entity's location. With Map-backed storage, saving a new entity with the same keyspace and ID as an existing entry usually has replacement semantics at that key. Do not assume the adapter provides unique constraints or rejects duplicate records like a relational database.

If business rules require the ID to be unused, you can check before saving:

```java
if (customerRepository.existsById(command.id())) {
    throw new CustomerConflictException("Customer ID is already in use");
}

return customerRepository.save(customer);
```

This check yields a clear response in simple flows, but does not guarantee uniqueness when multiple threads or multiple instances create data concurrently. Two requests can both observe "does not exist" and then both write. With the Map adapter, `existsById` and `save` are two separate operations and do not form a single atomic operation.

If uniqueness is a strict requirement, you need an ID issuance mechanism or atomic conditional write suited to the backend. Do not rely on a check-then-save pair to replace a unique constraint or transaction from a supporting datastore.

## 8. Boundary Between Service and Repository

The repository should focus on data operations: finding by ID, saving, deleting, and supported queries. The service coordinates business logic and decides when repository operations run.

Example updating a customer:

```java
public Customer rename(String id, String newName) {
    if (newName == null || newName.isBlank()) {
        throw new InvalidCustomerException("New name must not be blank");
    }

    Customer current = customerRepository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    current.rename(newName.trim());
    return customerRepository.save(current);
}
```

The service ensures the entity exists and the new name is valid before calling `save`. The repository should not decide API messages or convert errors into HTTP responses.

When a business workflow comprises multiple repository operations, the service coordinates them. However, do not assume placing multiple calls inside one method automatically creates a transaction with rollback on the Map adapter. Transactions are meaningful only when the backend and transaction manager actually support the corresponding guarantees.

## 9. Handling Storage Errors at the Service Boundary

Adapter/backend access errors differ from validation and business errors. For instance, an out-of-process backend may lose its connection or reject an operation. The service can translate a known infrastructure exception into an application exception so the API layer does not depend on the backend type.

Spring provides the `DataAccessException` hierarchy for data access errors. Catch this type only when the adapter or access layer actually translates errors into that hierarchy:

```java
public Customer save(Customer customer) {
    try {
        return customerRepository.save(customer);
    } catch (DataAccessException ex) {
        throw new CustomerStoreException(
                "Unable to save customer information", ex
        );
    }
}
```

Not every error from every `KeyValueAdapter` is guaranteed to be converted into the same `DataAccessException` subtype. A custom adapter may throw its own exceptions. Check the adapter contract and translate only well-understood errors.

Avoid wrapping the whole service in `catch (RuntimeException)` and turning every error into `CustomerStoreException`. That can mask `InvalidCustomerException`, `CustomerNotFoundException`, programming bugs, or configuration errors. When handling backend-specific errors, catch the specific type and preserve the original `cause` for logging and diagnostics.

## 10. Mapping Exceptions to HTTP Responses

In REST applications, `@RestControllerAdvice` centralizes mapping exceptions to statuses and payloads. For example:

```java
public record ApiError(String code, String message) {
}

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(CustomerNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(
            CustomerNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ApiError("CUSTOMER_NOT_FOUND", ex.getMessage()));
    }

    @ExceptionHandler(InvalidCustomerException.class)
    public ResponseEntity<ApiError> handleInvalid(
            InvalidCustomerException ex) {
        return ResponseEntity.badRequest()
                .body(new ApiError("INVALID_CUSTOMER", ex.getMessage()));
    }

    @ExceptionHandler(CustomerConflictException.class)
    public ResponseEntity<ApiError> handleConflict(
            CustomerConflictException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ApiError("CUSTOMER_CONFLICT", ex.getMessage()));
    }

    @ExceptionHandler(CustomerStoreException.class)
    public ResponseEntity<ApiError> handleStoreFailure(
            CustomerStoreException ex) {
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(new ApiError(
                        "CUSTOMER_STORE_ERROR",
                        "Unable to complete operation at this time"
                ));
    }
}
```

This example maps the defined business exceptions. In production applications, add handlers for Bean Validation errors, general not-found errors, and unexpected failures, while keeping response structures aligned with the API contract.

Do not return stack traces, internal class names, driver exception messages, or adapter configuration details to clients. Detailed technical information should go into controlled server-side logs.

## 11. Error Messages Should Be Helpful and Safe

A good error message tells callers what happened and what can be fixed, while avoiding disclosing sensitive data.

Example:

| Situation | Appropriate Message | Avoid |
|---|---|---|
| Blank ID | `Customer ID must not be blank` | Returning validation stack traces |
| Name too long | `Customer name must not exceed 100 characters` | Returning the entire request object |
| Not found | `Customer not found` | Exposing file paths or internal Map structure |
| Business conflict | `Customer ID is already in use` | Claiming a unique constraint exists if the backend does not enforce one |
| Adapter error | `Unable to complete operation at this time` | Returning host details, credentials, or driver exceptions |

For multi-field validation errors, you can return a list of field errors such as `field`, `code`, and `message`. Do not include sensitive field values in responses or logs unless necessary.

## 12. Do Not Swallow Errors or Mask Them with Default Values

The following pattern leads to hard-to-detect bugs:

```java
try {
    return customerRepository.save(customer);
} catch (Exception ex) {
    return customer;
}
```

This snippet returns the entity as though the save succeeded even though the operation failed. Callers have no way to know the data was never persisted.

A clearer approach is to log at the appropriate boundary, translate known exceptions, or let exceptions propagate to the proper handler:

```java
try {
    return customerRepository.save(customer);
} catch (DataAccessException ex) {
    log.error("Failed to save customer with id {}", customer.getId(), ex);
    throw new CustomerStoreException(
            "Unable to save customer information", ex
    );
}
```

Do not log the exact same exception at every layer. Choose one boundary responsible for thorough logging to avoid duplicate log entries for the same failure.

## 13. Testing Validation and Error Boundaries

Tests should be structured by layer:

| Test Type | What to Verify |
|---|---|
| DTO/validator unit test | Malformed data is rejected |
| Service unit test | Business rules are enforced; repository is not called on invalid input |
| Service data-error unit test | Not-found and storage errors are represented properly |
| Web/API test | Exceptions map to the right HTTP status and payload |
| Adapter integration test | Real Map adapter behavior with IDs, keyspaces, and save/delete operations |

Example testing that the service does not invoke the repository when the ID is blank:

```java
@Test
void rejectsBlankIdBeforeSaving() {
    CustomerRepository repository = mock(CustomerRepository.class);
    CustomerService service = new CustomerService(repository);

    CreateCustomerCommand command =
            new CreateCustomerCommand(" ", "Lan", "lan@example.com");

    assertThrows(InvalidCustomerException.class,
            () -> service.create(command));

    verifyNoInteractions(repository);
}
```

Example testing the not-found case:

```java
@Test
void throwsNotFoundWhenCustomerDoesNotExist() {
    when(repository.findById("cus-404")).thenReturn(Optional.empty());

    assertThrows(CustomerNotFoundException.class,
            () -> service.getRequired("cus-404"));
}
```

With the Map adapter, also test the semantics of saving two entities with the same ID in the same keyspace, saving the same ID across two different keyspaces, and data persistence across the adapter lifecycle. These tests clarify exactly what the adapter guarantees versus what the service must enforce.

## 14. Map Adapter Limitations That Error Handling Must Reflect

Map-backed storage suits small, transient, reconstructible data. It does not inherently provide constraints or guarantees commonly expected from databases:

- No automatic unique constraints on business attributes such as email.
- No automatic multi-record transactions with rollback and isolation.
- No automatic data synchronization across multiple application instances.
- No automatic persistence across restarts or built-in backups.
- No automatic capacity bounds or expiration of stale entries.

Consequently, the service must not assume the backend will catch every business violation. Important invariants must be checked in the domain/service layer, and if atomic guarantees are needed, select a backend that supports the corresponding mechanism. With the Map adapter, pre-save checks only provide early detection and do not replace concurrency locks or atomic uniqueness mechanisms.

## 15. Validation and Exception Boundary Design Checklist

| Question | What to Determine |
|---|---|
| Is the input properly formatted? | DTO constraints and active validation |
| Where do business rules live? | Domain/service, independent of HTTP controllers |
| Does the entity exist? | Choose between returning empty or throwing a domain exception per use case |
| Could the ID be overwritten? | Understand keyspace + ID semantics and adapter save rules |
| What kind of storage error occurred? | Verify actual exceptions thrown or translated by the adapter |
| Does the service swallow errors? | Translate selectively and preserve `cause` |
| What message does the API return? | Safe error code, HTTP status, and message content |
| Are internal details exposed? | Never return stack traces, credentials, or backend structure |
| Are atomic transactions/uniqueness required? | Choose a suitable backend and mechanism; do not rely on default Map |
| Have boundaries been tested? | Test validation, domain, repository, adapter, and API handler |

Validation, exception handling, and service boundaries enable Spring Data KeyValue applications to verify data before saving, give clear feedback when business rules are violated, and isolate adapter error details. Keep the controller responsible for transport, the service/domain responsible for business rules, the repository responsible for data access, and the exception handler responsible for building responses. With the Map adapter, understand its limits regarding uniqueness, transactions, synchronization, and durability so you never rely on guarantees the backend does not provide.
