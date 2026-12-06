# Preserving Business Invariants When Creating Objects from External Data

JSON received from HTTP requests, message queues, files, or partner systems is external data. Such data can omit fields, contain `null`, have wrong types, use invalid formats, or be syntactically valid yet violate business rules. Jackson can turn JSON into Java objects, but successful deserialization does not prove an object is valid to enter business logic.

When using Jackson to create objects, you must ensure **business invariants** are always preserved. An invariant is a condition that must hold true throughout an object's lifecycle—such as an amount being positive, source and destination accounts being different, a currency code being valid, or an order status transitioning only through allowed steps.

A safe design typically follows these steps:

```text
External data (JSON)
       |
       v
Jackson parse + deserialize
       |
       v
Input DTO (incoming data)
       |
       v
Check fields, types, validation
       |
       v
Domain factory / constructor
       |
       v
Domain object satisfying invariants
```

Jackson is responsible for structural and type conversion. Domain classes are responsible for protecting valid state. These two responsibilities are closely related, yet should never be conflated.

## 1. What Is a Business Invariant?

Suppose a system implements money transfers. A transfer transaction might need to guarantee:

- Source and destination accounts must exist as valid identifiers.
- Source account must not equal destination account.
- Amount must be greater than 0.
- Currency unit must belong to the system's supported list.
- Once created, a transaction's amount or accounts cannot be modified arbitrarily.

These are domain conditions. Once a `Transfer` object exists, downstream code should be able to trust that these conditions always hold.

For example, an object like the following is dangerous:

```java
public class Transfer {
    public String sourceAccount;
    public String destinationAccount;
    public BigDecimal amount;
}
```

Any code can reassign fields after the object is created:

```java
Transfer transfer = new Transfer();
transfer.amount = new BigDecimal("100");
transfer.amount = new BigDecimal("-500");
```

If the object is saved to a database or sent to another service after the second assignment, business logic can receive an invalid state. Validating data only in a controller or right after deserialization is insufficient, because internal code elsewhere could still construct or mutate the object incorrectly.

## 2. Distinguishing JSON Errors, Data Errors, and Business Errors

A request can fail at multiple layers:

| Layer | Example Error | Typical Handler |
|---|---|---|
| JSON syntax | Missing `}`, invalid quotes | Jackson parser |
| Type mapping | String cannot convert to `BigDecimal`, object shape mismatches target type | Jackson deserializer |
| Input data | Missing account ID, empty string, null amount | Input validation |
| Domain invariant | Source account equals destination account, non-positive amount | Constructor or domain factory |
| Rules depending on system state | Account does not exist, insufficient balance, transaction rejected by current state | Domain service / application service / database |

Not every rule can be checked inside a constructor. For example, whether an account has sufficient balance depends on changing system data and typically requires a transaction or domain service. Nevertheless, intrinsic object invariants must still be enforced by the constructor or factory.

## 3. Separating Input DTOs from Domain Objects

A common pattern is deserializing JSON into a dedicated input DTO. The DTO reflects the external communication contract; the domain object reflects the valid business state permitted by the system.

Example request JSON:

```json
{
  "source_account": "ACC-001",
  "destination_account": "ACC-002",
  "amount": 250000,
  "currency": "VND"
}
```

DTO for Jackson:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

import java.math.BigDecimal;

public class CreateTransferRequest {
    @JsonProperty("source_account")
    private String sourceAccount;

    @JsonProperty("destination_account")
    private String destinationAccount;

    private BigDecimal amount;
    private String currency;

    public CreateTransferRequest() {
    }

    public String getSourceAccount() {
        return sourceAccount;
    }

    public String getDestinationAccount() {
        return destinationAccount;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

Reading JSON:

```java
ObjectMapper mapper = new ObjectMapper();
CreateTransferRequest request = mapper.readValue(json, CreateTransferRequest.class);
```

At this step, Jackson only creates `CreateTransferRequest`. Successfully creating the DTO does not mean a valid transfer has been created. Fields can still be null or contain values that violate business rules.

DTOs can adapt flexibly to the API contract—for example accepting legacy field names via `@JsonAlias`, supporting optional fields, or using nested structures. There is no need to burden domain objects with external API compatibility complexity.

## 4. Validating Input Data Before Calling the Domain Factory

Validation verifies request conditions before converting the request into a business object. Depending on the application, you can use Jakarta Bean Validation or explicit checks.

### 4.1. Validation with Jakarta Bean Validation

Example annotated DTO:

```java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import java.math.BigDecimal;

public class CreateTransferRequest {
    @NotBlank
    private String sourceAccount;

    @NotBlank
    private String destinationAccount;

    @NotNull
    @DecimalMin("0.01")
    private BigDecimal amount;

    @NotBlank
    @Pattern(regexp = "[A-Z]{3}")
    private String currency;

    // constructor, getters, and setters
}
```

Annotations describe data constraints. They do not run automatically just because Jackson deserializes the object. The application must invoke a Validator or rely on framework validation integration at the request entry point.

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;

import java.util.Set;

try (ValidatorFactory factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();
    Set<ConstraintViolation<CreateTransferRequest>> violations =
            validator.validate(request);

    if (!violations.isEmpty()) {
        throw new IllegalArgumentException("Invalid transfer request");
    }
}
```

This snippet omits translating individual violations into specific API errors. Real applications should return errors with field/path and clear messages while avoiding logging sensitive data. A Jakarta Validation implementation, such as Hibernate Validator, is required on the classpath.

### 4.2. Explicit Validation Without Bean Validation

For small applications or simple rules, you can write a method converting the DTO to a domain object and validate inputs there:

```java
public Transfer toDomain() {
    if (sourceAccount == null || sourceAccount.isBlank()) {
        throw new IllegalArgumentException("Source account is required");
    }
    if (destinationAccount == null || destinationAccount.isBlank()) {
        throw new IllegalArgumentException("Destination account is required");
    }
    if (amount == null || amount.signum() <= 0) {
        throw new IllegalArgumentException("Amount must be positive");
    }

    return Transfer.create(
            sourceAccount,
            destinationAccount,
            amount,
            currency
    );
}
```

Checking in the DTO provides user-friendly input errors. Even so, `Transfer.create()` must still enforce core invariants. Domain objects must never rely on the assumption that every caller went through the exact DTO validator.

## 5. Protecting Invariants in Domain Constructors or Factories

Domain objects should restrict arbitrary state mutations. A constructor or factory acts as a centralized checkpoint ensuring every instantiated object is valid.

Example:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public final class Transfer {
    private final String sourceAccount;
    private final String destinationAccount;
    private final BigDecimal amount;
    private final Currency currency;

    private Transfer(String sourceAccount,
                     String destinationAccount,
                     BigDecimal amount,
                     Currency currency) {
        this.sourceAccount = sourceAccount;
        this.destinationAccount = destinationAccount;
        this.amount = amount;
        this.currency = currency;
    }

    public static Transfer create(String sourceAccount,
                                  String destinationAccount,
                                  BigDecimal amount,
                                  String currencyCode) {
        String source = requireText(sourceAccount, "sourceAccount");
        String destination = requireText(destinationAccount, "destinationAccount");

        if (source.equals(destination)) {
            throw new IllegalArgumentException(
                    "Source and destination accounts must be different");
        }

        Objects.requireNonNull(amount, "amount is required");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        String code = requireText(currencyCode, "currencyCode");
        Currency currency = Currency.getInstance(code);

        return new Transfer(source, destination, amount, currency);
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value.trim();
    }

    public String getSourceAccount() {
        return sourceAccount;
    }

    public String getDestinationAccount() {
        return destinationAccount;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public Currency getCurrency() {
        return currency;
    }
}
```

The constructor is private so callers cannot bypass the factory. Fields are `private final` with no setters; once created, the object cannot be mutated into a negative amount or identical accounts through public setters.

`Currency.getInstance()` also validates the currency code against JDK-supported currencies. If the domain only permits a subset such as VND, USD, and EUR, check the business-approved list as well; a JDK-valid code is not necessarily valid for the product.

### 5.1. Converting DTOs into Domain Objects

A service coordinates the two steps:

```java
public Transfer createTransfer(CreateTransferRequest request) {
    validateRequest(request);

    return Transfer.create(
            request.getSourceAccount(),
            request.getDestinationAccount(),
            request.getAmount(),
            request.getCurrency()
    );
}
```

Even when a batch job, message consumer, or unit test invokes `Transfer.create()` directly, invariants remain protected. That is a major advantage of enforcing rules inside the domain object.

## 6. When Should Jackson Invoke a Constructor Directly?

An intermediate DTO is not always necessary. For small, immutable data types whose JSON structure matches the domain structure directly, you can let Jackson call a constructor annotated with `@JsonCreator`.

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.math.BigDecimal;
import java.util.Objects;

public final class PositiveAmount {
    private final BigDecimal value;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public PositiveAmount(
            @JsonProperty(value = "value", required = true) BigDecimal value) {
        Objects.requireNonNull(value, "value is required");
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        this.value = value;
    }

    @JsonProperty("value")
    public BigDecimal getValue() {
        return value;
    }
}
```

JSON:

```json
{
  "value": 125.50
}
```

Deserialization:

```java
PositiveAmount amount = mapper.readValue(json, PositiveAmount.class);
```

Jackson reads the `value` property, converts it to `BigDecimal`, and passes it to the constructor. The constructor checks conditions before assigning the field. If JSON contains `null` or a negative number, object creation fails; Jackson typically wraps creator exceptions in a mapping/instantiation exception that includes JSON path context.

`@JsonProperty(required = true)` is useful for creator properties, but should not be treated as complete validation for every case. The constructor still needs to check null and value bounds. In particular, distinguish missing fields from null fields when the contract requires different handling.

### 6.1. `@JsonCreator` with Multiple Parameters

For multi-parameter constructors, explicit JSON names help Jackson map accurately:

```java
public final class Coordinate {
    private final double latitude;
    private final double longitude;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Coordinate(
            @JsonProperty(value = "latitude", required = true) double latitude,
            @JsonProperty(value = "longitude", required = true) double longitude) {
        if (!Double.isFinite(latitude) || latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException("Invalid latitude");
        }
        if (!Double.isFinite(longitude) || longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("Invalid longitude");
        }
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public double getLatitude() {
        return latitude;
    }

    public double getLongitude() {
        return longitude;
    }
}
```

This suits small value objects: the constructor can verify all invariants purely from its arguments. For large aggregates needing repository queries, permission checks, or coordination across services, do not inject those dependencies into a constructor invoked by Jackson. Deserialize a DTO and use an application or domain service to build the aggregate.

## 7. Missing Fields, `null`, Default Values, and Primitives

One common cause of broken invariants is failing to distinguish input states.

Both JSON:

```json
{}
```

and JSON:

```json
{
  "quantity": null
}
```

can produce Java null or default values depending on target types and settings. For primitives, a missing field usually keeps a default like `0` or `false`; this can trick the application into treating omitted data as a valid value.

To distinguish omitted fields, null fields, and fields equal to 0, use wrapper types like `Integer`, `Long`, `Boolean`, or `BigDecimal` in DTOs:

```java
public class CreateItemRequest {
    private Integer quantity;

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

After deserialization:

| JSON | Typical DTO Value Received |
|---|---|
| `{}` | `quantity == null` |
| `{"quantity": null}` | `quantity == null` |
| `{"quantity": 0}` | `quantity == 0` |
| `{"quantity": 5}` | `quantity == 5` |

If you also need to distinguish missing from explicit null, a simple wrapper field is not enough because both become null. You can use a DTO with presence-tracking setters, a custom deserializer, `JsonNode`, or a three-state representation. Only add this complexity when the contract genuinely defines different behavior for missing vs. explicit null.

### 7.1. Features to Reject Missing/Null Data

Jackson 2.x offers features to tighten creator-based object instantiation:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

- `FAIL_ON_MISSING_CREATOR_PROPERTIES`: rejects creator properties omitted from JSON.
- `FAIL_ON_NULL_CREATOR_PROPERTIES`: rejects creator properties with null values.
- `FAIL_ON_NULL_FOR_PRIMITIVES`: rejects null assigned to primitives instead of silently substituting defaults.

These policies affect the mapper globally. Enabling them globally may break legacy payloads or optional fields. Evaluate the API contract before applying them. For policies targeting a single endpoint, consider a separate mapper/reader or DTO validation.

## 8. Do Not Let Public Setters Break Invariants

An object with a validating constructor that still exposes setters can be placed into an invalid state after creation:

```java
public class BankAccount {
    private BigDecimal balance;

    public BankAccount(BigDecimal balance) {
        if (balance.signum() < 0) {
            throw new IllegalArgumentException("Negative balance");
        }
        this.balance = balance;
    }

    public void setBalance(BigDecimal balance) {
        this.balance = balance; // Does not re-check invariant
    }
}
```

This code only protects object creation. Callers can still invoke `setBalance(new BigDecimal("-1"))`. If an attribute must change during its lifecycle, expose meaningful domain behavior and check preconditions before updating:

```java
public void debit(BigDecimal amount) {
    Objects.requireNonNull(amount, "amount is required");
    if (amount.signum() <= 0) {
        throw new IllegalArgumentException("Debit amount must be positive");
    }
    if (balance.compareTo(amount) < 0) {
        throw new IllegalStateException("Insufficient balance");
    }
    balance = balance.subtract(amount);
}
```

Do not provide generic setters for rule-bound state. Provide methods expressing business actions such as `debit()`, `activate()`, `cancel()`, or `changeAddress()` and enforce preconditions inside those operations.

## 9. Using Records for Input Data and Value Objects

Java records represent DTOs concisely. Jackson 2.12+ supports deserializing records on record-capable JDKs:

```java
public record CreateTransferRequest(
        String sourceAccount,
        String destinationAccount,
        BigDecimal amount,
        String currency) {
}
```

Records generate final fields and accessors, though that does not automatically make data valid. You can validate directly inside a compact constructor:

```java
public record PositiveAmount(BigDecimal value) {
    public PositiveAmount {
        Objects.requireNonNull(value, "value is required");
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
```

When Jackson creates a record, it invokes the canonical constructor, so checks inside the compact constructor run as well. This fits small, immutable value objects that have no external dependencies.

However, request DTOs and domain value objects serve different purposes. A DTO record may accept invalid input so validation can collect multiple errors for the client; a domain record should protect invariants right in its constructor. Do not confuse field immutability with value validity.

## 10. Distinguishing Local Validation from System-State Rules

Some conditions depend solely on the object's own data and can be checked inside a constructor or factory:

- Amount must be greater than 0.
- End date must not precede start date.
- Country code must match the expected format.
- Two endpoints of a relationship must not be identical.

Other conditions require external data:

- Whether an account exists or is locked.
- Whether the current user is authorized to create the transaction.
- Whether inventory has enough stock.
- Whether the current balance covers payment.
- Whether an identifier already exists in the database.

Do not call repositories, HTTP clients, or external services from a constructor just to check these conditions. Constructors should stay simple, deterministic, and side-effect-free. Application services or domain services perform queries and coordinate transactions; domain methods then transition state based on the result.

Example transfer creation flow:

```text
Controller
   |
   v
ObjectMapper / HTTP message converter
   |
   v
CreateTransferRequest
   |
   v
Input validation
   |
   v
Application service
   |-- check permissions
   |-- load source/destination accounts
   |-- check status and balance inside transaction
   v
Transfer.create(...)
   |
   v
Valid domain object
   |
   v
Persist / publish event
```

State-dependent checks must execute within appropriate transaction boundaries to prevent race conditions. For instance, checking balance outside a transaction before debiting could allow two concurrent requests to pass the check against the same stale balance.

## 11. Handling Errors When Creating Objects from JSON

When Jackson calls a constructor or factory directly, domain exceptions may be wrapped in `ValueInstantiationException` or a related mapping exception. When deserializing into a DTO and then calling a domain factory, Jackson errors and domain errors happen at separate stages, making classification clearer.

A request handler can distinguish:

| Error | Typically Appropriate Response |
|---|---|
| Malformed JSON syntax | HTTP 400 with invalid payload message |
| Failed data-type conversion | HTTP 400, noting field and expected type when safe |
| DTO missing required field or invalid format | HTTP 400 with list of validation errors |
| Domain invariant violation | HTTP 400 or 422 per API conventions |
| Account missing or ineligible | Business error according to defined error codes |
| Database or infrastructure failure | Appropriate server error; do not turn into an input error |

Never return stack traces, internal class names, or database details to clients. Retain the root cause in internal logs with a correlation ID for investigation.

## 12. Avoiding Overly Broad Deserialization for Untrusted Data

When receiving JSON from clients or partners, map only to predefined DTO or domain types. Never enable broad default typing arbitrarily for untrusted data. Polymorphic deserialization can let Jackson instantiate subtypes based on type metadata inside JSON; without a strict allowlist, the attack surface widens.

If polymorphism is truly needed, declare allowed subtypes explicitly using `@JsonSubTypes`/`@JsonTypeInfo` or use a version-appropriate `PolymorphicTypeValidator`. Permit only necessary types and validate data after instantiation. Type metadata is also untrusted input, not proof that an object is authorized to perform arbitrary actions.

## 13. Key Takeaways When Creating Objects from External Data

Jackson reads JSON and maps values into Java types. Input validation returns clear data errors. Domain constructors or factories protect invariants so no caller can construct an invalid object. For small, immutable objects verifiable solely from their parameters, `@JsonCreator` or record compact constructors can be suitable. For aggregates needing repositories, authorization, or system state, use DTOs and application/domain services.

An object should enter business workflows only after satisfying its intrinsic conditions. Designing boundaries this way stops invalid JSON data at the system edge while letting the domain operate on consistent state.
