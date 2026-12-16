# Bean Validation in Java and Executor Responsibilities

Bean Validation lets you declare validity conditions directly on data types, properties, parameters, or return values. Instead of writing a chain of repetitive `if` statements everywhere data is received, developers describe constraints such as "must not be null", "string must not be blank", "number must be positive", or "end date must not be before start date". The executor (validation provider) reads that metadata, evaluates the conditions on a concrete object, and returns the set of violations.

This is an example of declarative programming: annotations describe the data contract, while the provider handles locating constraints, invoking validators, traversing related objects, and producing results. Annotations by themselves do not run checks. The application needs a provider and a validation execution point, such as calling `Validator.validate(...)` directly or integrating with a web framework, CDI, or an appropriate persistence mechanism.

This article uses Jakarta Bean Validation 3.x with the `jakarta.validation` package. Older applications using Bean Validation 2.0 or earlier typically use the `javax.validation` package; do not mix the two package families in the same application. Choose compatible API, provider, and framework versions.

## 1. How Is a Data Contract Declared?

Suppose an API receives a request to create an account. The input contract requires a non-blank username, an email in basic valid format, and a non-negative age:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;

public record CreateAccountRequest(
    @NotBlank
    @Size(max = 60)
    String username,

    @NotBlank
    @Email
    String email,

    @PositiveOrZero
    Integer age
) {}
```

Annotations declare conditions attached to data members. They do not contain request-reading logic, error rendering, or database persistence. A request class can be used in multiple places; keeping the validation contract alongside the data type lets entry points share the metadata.

The example uses a Java record, requiring Java 16 or later. For earlier Java versions, regular classes with constrained fields or getters can be used; the declaration and execution principles remain the same.

However, `@Email` only checks address syntax as defined by the provider; it does not prove the mailbox exists or that the user owns it. To verify email ownership, the application needs a workflow that sends a verification code or link. Each constraint guarantees only the exact scope of the condition it is defined to check.

## 2. The API and Validation Provider Have Different Responsibilities

Jakarta Bean Validation is an API specification. It defines annotations, the `Validator`, `ValidatorFactory`, `ConstraintValidator` contracts, metadata, and the `ConstraintViolation` structure. A provider implements that specification and performs the actual checking.

| Component | Responsibility |
|---|---|
| Constraint annotation | Declares condition type, message, groups, and payload |
| `Validator` API | Provides operations to validate objects, properties, values, or executables |
| `ConstraintValidator` | Implements checking logic for a specific constraint |
| Validation provider | Reads metadata, selects validators, orchestrates cascade/groups, collects violations |
| Framework integration | Decides when validation is invoked during a request, method invocation, or lifecycle |
| Application | Decides how to handle results, map errors, and enforce business invariants |

A common provider is Hibernate Validator. It is an implementation of Jakarta Bean Validation; Hibernate ORM and Hibernate Validator are related within the ecosystem, yet they are two components with distinct responsibilities. Do not assume that merely adding annotations causes every object to be validated automatically everywhere.

The provider is typically discovered through the API's bootstrap mechanism and dependencies present in the application. The application can configure the provider, message interpolator, traversable resolver, constraint validator factory, parameter name provider, or clock provider as needed. Specific configuration depends on the API and provider versions.

## 3. Bootstrapping a Validator and Execution Points

In plain Java, an application can bootstrap a validator directly:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import jakarta.validation.ConstraintViolation;

try (ValidatorFactory factory =
         Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();

    CreateAccountRequest request =
        new CreateAccountRequest("", "not-an-email", -2);

    var violations = validator.validate(request);

    for (ConstraintViolation<CreateAccountRequest> violation : violations) {
        System.out.println(
            violation.getPropertyPath() + ": " + violation.getMessage()
        );
    }
}
```

`Validation.buildDefaultValidatorFactory()` creates a factory using default configuration and the discovered provider. The factory produces a `Validator`. The application calls `validate` to request checking a concrete object. The result is a set of `ConstraintViolation`s, empty if there are no violations.

In long-running applications, `ValidatorFactory` is typically created once at startup and `Validator` is reused rather than creating a factory per request. The factory is a resource that must be closed when the application shuts down. `Validator` is designed to be thread-safe per the API contract; follow provider guidelines for extensions and custom validators.

With web frameworks, validation can be invoked automatically at the request boundary when a parameter is marked appropriately, such as `@Valid` or `@Validated` depending on the framework. This mechanism is framework integration with Bean Validation, not behavior that arises automatically from merely declaring annotations.

## 4. How Does the Provider Execute Validation?

The general process can be visualized as follows:

```text
Object / property / method arguments
                 |
                 v
        Validator API invoked
                 |
                 v
      Read constraint metadata
                 |
                 v
       Select groups to validate
                 |
                 v
      Evaluate each constraint
                 |
                 v
    Cascade to related objects
                 |
                 v
    Collect ConstraintViolations
                 |
                 v
    Return result to application
```

At a high level, the provider needs to:

1. Resolve metadata for beans, properties, executables, and container elements.
2. Determine the requested validation groups.
3. Obtain or instantiate a `ConstraintValidator` matching the constraint and value type.
4. Invoke the checking logic with the current value and corresponding context.
5. Follow relationships marked with `@Valid` and check container elements if declared.
6. Record violations with property path, message, and constraint metadata.
7. Return the result set to the caller.

This is a model of responsibilities, not a guarantee that every provider uses the exact same internal order or a specific algorithm. Applications should not rely on constraint execution order if the specification does not guarantee it. If ordering between check groups is needed, use a group sequence.

## 5. Built-In Constraints and the Meaning of Null

Jakarta Bean Validation provides commonly used constraints such as:

| Constraint | General Meaning |
|---|---|
| `@NotNull` | Value must not be `null` |
| `@NotBlank` | String must be non-null and contain at least one non-whitespace character |
| `@NotEmpty` | String, collection, map, or array must be non-null and non-empty per supported type |
| `@Size(min, max)` | Size lies within declared bounds |
| `@Min`, `@Max` | Numeric value is not below/above the bound |
| `@Positive`, `@PositiveOrZero` | Numeric value is positive or non-negative |
| `@Email` | String value has email syntax per provider check |
| `@Pattern` | String matches a regular expression |
| `@Past`, `@Future` | Date/time is before or after the current instant per supported type |

An important point: many constraints do not treat `null` as a violation. For instance, `@Email`, `@Size`, and `@Positive` commonly allow `null` so they can be combined with `@NotNull` when a property is required to have a value.

```java
public record UpdateProfileRequest(
    @NotNull
    @Email
    String email,

    @NotNull
    @Positive
    Integer age
) {}
```

Using only `@Email` may not produce a violation for a `null` value. If the field is required, add `@NotNull`. `@NotBlank` and `@NotEmpty` already include non-null requirements under their respective semantics.

Do not assume constraints with similar names are equivalent. `@NotBlank` checks whitespace-only strings; `@NotEmpty` checks length or element count; `@NotNull` checks only for `null`. Choose the constraint matching the contract.

## 6. Field Access and Property Access

Constraints can be placed on fields or getters. Example of field access:

```java
public class CustomerForm {
    @NotBlank
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }
}
```

Or property access:

```java
public class CustomerForm {
    private String displayName;

    @NotBlank
    public String getDisplayName() {
        return displayName;
    }
}
```

The provider determines how to access properties based on declaration locations and bean metadata. With JavaBeans, getters following the convention can be used as properties. Avoid placing the same constraint on both the field and the getter unless intentional, as the provider may evaluate both locations and produce duplicate or confusing results.

In an inheritance hierarchy, metadata can come from superclasses, interfaces, or subclasses per the specification's inheritance rules. When overriding methods, pay attention to rules for merging constraints on executables; do not arbitrarily strengthen method preconditions in a subclass.

## 7. Cascade Validation with `@Valid`

An object often contains child objects. Calling `validate` on the root object alone does not by default validate the entire object graph. To traverse into a relationship, declare cascading with `@Valid`.

```java
public class Address {
    @NotBlank
    private String street;

    @NotBlank
    private String city;
}

public class RegistrationRequest {
    @NotBlank
    private String name;

    @Valid
    @NotNull
    private Address address;
}
```

When `validator.validate(registrationRequest)` is called, the provider checks the constraints of `RegistrationRequest`. Because `address` has `@Valid`, the provider continues checking the constraints of the `Address` object. `@NotNull` on `address` is still necessary if the child object must exist; `@Valid` by itself does not mean non-null.

Cascading helps describe contracts across object structures. It does not mean every relationship in a domain model should cascade. Only mark relationships that the root object's contract actually requires validating.

## 8. Container Element Constraints

For collections, maps, `Optional`, or generic containers, constraints can be placed directly on element types using type-use annotations.

```java
public record CreateOrderRequest(
    @NotEmpty
    List<@NotNull @Valid OrderLineRequest> lines,

    Map<@NotBlank String, @NotNull @Positive Integer> quantities
) {}
```

In the example:

- `@NotEmpty` requires the `lines` list to have elements.
- `@NotNull` on the element disallows a null element.
- `@Valid` continues cascading into each `OrderLineRequest`.
- Map keys must be non-blank strings.
- Map values must be non-null and positive.

Container element validation requires an appropriate value extractor so the provider can read values inside the container. Jakarta Bean Validation defines extractors for many common types; for custom containers, the application may need to register a `ValueExtractor`.

Type-use constraints express contracts closer to generic types, rather than writing a manual validator just to loop over elements. Ensure the Java version, API, and provider support the container types used.

## 9. Custom Constraints: Declaring Domain-Specific Rules

When built-in constraints do not fully express a requirement, the application can create custom annotations. For example, a promo code must match a specified pattern:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.FIELD;
import static java.lang.annotation.ElementType.PARAMETER;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Constraint(validatedBy = PromoCodeValidator.class)
@Target({ FIELD, PARAMETER })
@Retention(RUNTIME)
public @interface ValidPromoCode {
    String message() default "Invalid promo code";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

The validator implements the condition:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class PromoCodeValidator
        implements ConstraintValidator<ValidPromoCode, String> {

    @Override
    public boolean isValid(
            String value,
            ConstraintValidatorContext context) {
        if (value == null) {
            return true;
        }
        return value.matches("[A-Z]{3}-[0-9]{4}");
    }
}
```

`@Constraint` links the annotation to one or more validators. `message`, `groups`, and `payload` are required attributes under the constraint annotation contract. `isValid` receives the value and context, returning `true` if valid.

The example allows `null` to separate responsibilities from `@NotNull`. If the promo code is required, use `@NotNull` or `@NotBlank` alongside `@ValidPromoCode`. Do not make custom validators handle requiredness if standard constraints can be reused.

Custom validators should check data deterministically without side effects. Avoid calling external services, writing to the database, or sending notifications inside `isValid`: the provider may invoke the validator multiple times, across multiple threads, or in phases where transactions are not ready. If a rule needs dynamic data or access control, consider extracting it into an application/domain service with an explicit contract.

## 10. Checking Multiple Properties Together

Some conditions depend on multiple fields, e.g., the end date must be after the start date. This condition cannot be expressed accurately with a constraint on a single value alone. A class-level constraint can be used:

```java
@ValidDateRange
public record BookingRequest(
    @NotNull LocalDate startDate,
    @NotNull LocalDate endDate
) {}
```

The validator receives the entire object:

```java
public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, BookingRequest> {

    @Override
    public boolean isValid(
            BookingRequest value,
            ConstraintValidatorContext context) {
        if (value == null
                || value.startDate() == null
                || value.endDate() == null) {
            return true;
        }

        return !value.endDate().isBefore(value.startDate());
    }
}
```

This is an abbreviated example; `@ValidDateRange` must be defined similarly to the custom constraint in the previous section with target `TYPE`. Because `startDate` and `endDate` already have their own constraints, the class-level validator can skip when either is null to avoid duplicate error reports.

If the violation needs to be attached to a specific property, `ConstraintValidatorContext` allows disabling the default violation and creating a violation with the corresponding property node. Then the API can return a path like `endDate` instead of only reporting a generic object-level error.

For rules depending on multiple objects or requiring data queries, class-level constraints can become hard to maintain. Consider a domain service or dedicated business logic rather than turning Bean Validation into a container for all domain logic.

## 11. Validation Groups: Same Object, Multiple Contracts

An object can be used in multiple situations. On creation, email may be required; on partial update, some fields may not need to appear. Validation groups allow selecting which set of constraints to evaluate based on context.

```java
public interface CreateChecks {}
public interface UpdateChecks {}

public class AccountCommand {
    @NotNull(groups = UpdateChecks.class)
    private Long id;

    @NotBlank(groups = CreateChecks.class)
    private String username;

    @Email(groups = { CreateChecks.class, UpdateChecks.class })
    private String email;
}
```

Invoking validation with specific groups:

```java
Set<ConstraintViolation<AccountCommand>> createErrors =
    validator.validate(command, CreateChecks.class);

Set<ConstraintViolation<AccountCommand>> updateErrors =
    validator.validate(command, UpdateChecks.class);
```

Constraints without an explicit group belong to `Default`. Calling only `validate(command)` makes the provider check the `Default` group; it does not automatically run all application-defined groups. If a constraint must apply to multiple cases, declare the appropriate groups or use a group sequence as designed.

Groups should reflect meaningful use cases or validation stages. Using too many groups to model every endpoint combination can make contracts hard to read; sometimes separating request DTOs by use case is clearer.

## 12. Group Sequence: Specifying Order Between Groups

If you want to check a basic group first and only check deeper groups when the basic group has no errors, you can define a group sequence:

```java
public interface BasicChecks {}
public interface BusinessShapeChecks {}

@GroupSequence({BasicChecks.class, BusinessShapeChecks.class})
public interface OrderedChecks {}
```

When calling:

```java
validator.validate(command, OrderedChecks.class);
```

the provider evaluates groups in sequence order. If an earlier group has violations, later groups in the sequence are not evaluated. This is the specified mechanism for controlling validation order; do not rely on annotation order or field order to achieve the same effect.

Group sequences do not replace good error design. If basic and business groups do not genuinely need staged separation, using one simple group is easier to understand.

`@ConvertGroup` can convert groups when cascading to child objects, allowing child objects to use contracts suited to the parent object's context. Design conversions intentionally so cascading does not run the wrong group or skip constraints.

## 13. Validating Method Parameters and Return Values

Bean Validation supports declaring constraints on parameters and return values of constructors or methods. However, in plain Java, annotations do not automatically intercept every method call. You must call the executable validation API or use an integrating framework/interceptor.

```java
public class TransferService {
    @NotNull
    public Receipt transfer(
            @NotNull @Positive Long sourceAccountId,
            @NotNull @Positive Long targetAccountId,
            @NotNull @Positive BigDecimal amount) {
        // Execute transfer business logic
        return new Receipt("TX-1001");
    }
}
```

Parameters can be validated manually via `ExecutableValidator`:

```java
import jakarta.validation.executable.ExecutableValidator;
import java.lang.reflect.Method;

ExecutableValidator executable = validator.forExecutables();
Method method = TransferService.class.getMethod(
    "transfer", Long.class, Long.class, BigDecimal.class);

Object[] arguments = { 10L, 20L, new BigDecimal("-50") };

var parameterViolations = executable.validateParameters(
    transferService, method, arguments);
```

After the method executes, the application can call `validateReturnValue(...)` to check the return value if the method declares corresponding constraints. The API also provides operations to validate constructor parameters and constructor return values.

In applications using CDI or web/service frameworks, interceptors can automatically invoke executable validation when methods are called through a proxy or integration mechanism. Direct calls on plain objects do not guarantee interceptors run. Understand how framework proxies, self-invocation, and method invocation boundaries affect validation.

## 14. Preconditions, Postconditions, and Limits of Bean Validation

Constraints on parameters can express part of preconditions: the method accepts only values satisfying the conditions. Constraints on return values express part of postconditions: the returned result must satisfy the contract.

However, Bean Validation is not a full Design by Contract system. It does not automatically express all relationships between before and after states, does not guarantee transaction rollback when a postcondition fails, and does not prove that a method preserves domain invariants.

For example, `@Positive amount` checks that the amount is positive. It does not prove the source account has sufficient balance, the target account is allowed to receive funds, or that the debit and credit operations are atomic. Those conditions require domain logic, authorization, transactions, and appropriate concurrency mechanisms.

A complete contract can combine:

- Bean Validation for input/output structure and conditions checkable at boundaries.
- Domain models for invariants that must always hold throughout the object lifecycle.
- Database constraints for integrity that must be protected right at storage.
- Transactions and concurrency control for changes requiring atomicity and consistency.

## 15. What Information Does `ConstraintViolation` Provide?

When validation fails, the provider returns `ConstraintViolation` objects. Each violation can provide:

- `getMessage()`: the interpolated message for human readers.
- `getMessageTemplate()`: the message template before interpolation.
- `getPropertyPath()`: path to the offending property or node.
- `getInvalidValue()`: the invalid value.
- `getRootBean()` and `getLeafBean()`: the root object and the object at the violation site.
- `getConstraintDescriptor()`: metadata of the violated constraint.
- For executable validation, access to the related parameters or return value via the corresponding API.

Applications typically transform violations into a structured response:

```json
{
  "type": "validation_error",
  "errors": [
    {
      "field": "email",
      "code": "Email",
      "message": "Invalid email format"
    },
    {
      "field": "age",
      "code": "PositiveOrZero",
      "message": "Age must be greater than or equal to 0"
    }
  ]
}
```

This is an illustrative application response, not a mandatory Bean Validation format. The API does not mandate a specific HTTP status or JSON schema. The web layer is responsible for mapping violations into the appropriate protocol.

Do not return `invalidValue` mechanically. That value could be a password, token, personal data, or sensitive content. Return only fields, error codes, and safe messages; internal logs must also mask sensitive data.

## 16. Message Interpolation and Multilingual Messages

Constraint annotations can provide a message template:

```java
@Size(min = 8, max = 30,
      message = "{account.password.size}")
String password;
```

Messages can be placed in `ValidationMessages.properties`:

```properties
account.password.size=Password must contain between {min} and {max} characters.
```

The provider uses a message interpolator to substitute placeholders such as `{min}` and `{max}` and interpolate messages according to the configured bundle/locale. Applications can supply locale-specific bundles to return messages appropriate to users.

Messages should help users fix data, not reveal internal details such as table names, SQL statements, secrets, or system structure. For public APIs, stable error codes are generally more useful than forcing clients to parse message strings.

## 17. Customizing `ConstraintValidator` and External Dependencies

`ConstraintValidatorFactory` is responsible for creating validator instances. In integrated environments, the provider/framework may support dependency injection so validators receive required services. However, being able to inject a service does not mean every rule should query the database or network inside `isValid`.

A validator querying the database to check if an email already exists has a problem: the result can become stale right after validation finishes. Two concurrent requests can both see the email does not exist and both pass validation. If the database lacks a unique constraint, both may write duplicates.

Therefore:

- Pure format and value-domain checks suit Bean Validation.
- Checks depending on current data can use application/domain services.
- Uniqueness or integrity conditions must be protected in the database with appropriate unique/check/foreign key constraints.
- If a validator depends on a clock, use the `ClockProvider` mechanism instead of calling the system clock directly so time can be tested and configured consistently.

Validators should avoid shared mutable state and side effects. The provider manages validator lifecycles; do not assume a new validator is created per call or called only once.

## 18. Integration with Persistence and Lifecycles

Some persistence providers can integrate Bean Validation into entity lifecycles, e.g., validating before persist or update according to configuration and corresponding groups. However, behavior depends on JPA/provider, configuration, and operation type. Do not assume every field assignment or every SQL statement runs validation automatically.

Bulk updates using JPQL or direct SQL typically bypass individual entity lifecycles unlike ordinary entity persist/update operations. Therefore, validation at the entity lifecycle does not replace database constraints. If data can be written from multiple applications or access paths, the database must still protect critical invariants.

Avoid two design patterns:

- Validating only input DTOs while letting domain objects enter invalid states via other internal call paths.
- Relying only on entity annotations while forgetting that batch jobs, bulk SQL, or other services can bypass that execution path.

Contracts must be placed at the right boundaries and protected in the layer with authority over the data.

## 19. Bean Validation and Other Checking Layers

Not every condition should be written as a Bean Validation constraint.

| Checking Layer | Example | Appropriate Place |
|---|---|---|
| Structural validation | Required field, length, format, positive number | DTO/API boundary and Bean Validation |
| Cross-field validation | End date after start date | Class-level constraint or domain validator |
| Domain invariant | Paid order cannot edit line items | Domain model/service |
| Authorization | Does user have permission to edit this account? | Security/application service |
| State-dependent business rule | Is credit limit sufficient at transaction time? | Domain/application service and transaction |
| Referential integrity | Foreign key must point to an existing record | Database foreign key |
| Uniqueness under concurrency | Email does not duplicate between two concurrent requests | Database unique constraint, combined with early check if needed |

Bean Validation suits conditions expressible and evaluable on existing values or object graphs. It does not by itself resolve race conditions, access control, or transaction atomicity.

## 20. Testing Validation at Each Level

A strong test suite verifies individual constraints, cascading, groups, and integration points:

1. **Constraint unit tests:** boundary values, null, empty strings, whitespace, min/max, and invalid formats.
2. **Custom validator tests:** valid, invalid, and null cases per contract.
3. **Object graph tests:** cascading via `@Valid`, collections, maps, and container elements.
4. **Group tests:** constraints run only in matching groups; group sequences stop properly when an earlier group fails.
5. **Executable tests:** parameters and return values checked via `ExecutableValidator`.
6. **Integration tests:** the framework actually invokes validation at HTTP/controller/service boundaries as configured.
7. **Error mapping tests:** property paths, error codes, locale messages, and responses not leaking sensitive data.
8. **Concurrency tests:** uniqueness rules or database-dependent limits are protected even when multiple requests run concurrently.

Example of testing an object:

```java
Set<ConstraintViolation<CreateAccountRequest>> violations =
    validator.validate(new CreateAccountRequest(
        " ", "wrong-format", -1));

assertThat(violations)
    .extracting(v -> v.getPropertyPath().toString())
    .contains("username", "email", "age");
```

Do not assert only the violation count if order or constraint sets may change with configuration. Verify property paths and key condition types. If messages are interpolated by locale, test locales explicitly.

## 21. Performance and Provider Responsibilities

Validation typically runs at request boundaries or in certain lifecycles. Cost depends on constraint count, object graph size, cascade depth, container elements, and custom validators.

Providers can cache parsed metadata to avoid repeated annotation scanning. Therefore, creating a factory once and reusing the validator is usually more efficient than creating new ones per object. Applications should also:

- Avoid unnecessary cascading into huge object graphs.
- Never perform I/O or database queries in pure constraint validators.
- Limit input data depth and size at boundaries.
- Avoid duplicating the exact same validation across multiple layers without a reason related to invariant protection.
- Measure cost by profiling on realistic requests and object graphs.

Some providers offer a fail-fast option to stop immediately on the first violation. This is usually a provider-specific extension, not portable behavior every application can assume. If clients need all errors to fix a form, do not enable this mode without understanding its impact.

## 22. Common Design Mistakes

- **Assuming annotations run by themselves:** annotations only provide metadata; an invocation point or real integration is needed.
- **Using `@Valid` like `@NotNull`:** cascading does not require a child object to exist.
- **Using `@Email` to verify an email exists:** the constraint only checks syntax.
- **Putting database queries inside validators:** results can go stale and create race conditions.
- **Using groups instead of separate DTOs in every situation:** contracts become hard to read when combinations proliferate.
- **Relying on constraint order:** normal evaluation order is not a contract; use a group sequence when order is needed.
- **Validating only at the web layer:** internal call paths can bypass that boundary.
- **Validating only in the application:** writes from batch jobs or other services can still violate rules; database constraints are needed for critical invariants.
- **Exposing invalid values in API responses:** can leak passwords, tokens, or personal data.
- **Mixing `javax.validation` and `jakarta.validation`:** incompatible API/providers may fail to recognize metadata as expected.

## 23. How to Read a Bean Validation Contract

When inspecting a bean or request DTO, determine in order:

1. Which constraints are declared on the class, fields, getters, parameters, or return values?
2. Does each constraint allow `null`? Does it need `@NotNull` combined with it?
3. Which provider implements the API and is the package `javax` or `jakarta`?
4. Who calls `Validator.validate` or executable validation? Which framework integration participates?
5. Which object graphs are cascaded via `@Valid`?
6. Which container elements and value extractors are checked?
7. Which groups run, and are there group sequences or group conversions?
8. Are custom validators pure, deterministic, and free of side effects?
9. How are violations mapped into application/API errors?
10. Which invariants still require domain logic, authorization, transactions, or database constraints?

Bean Validation creates a readable, reusable contract by placing conditions alongside data types. The API defines how to declare and request validation; the provider is responsible for interpreting metadata, invoking validators, cascading, and producing violations; the framework decides when validation triggers; the application decides how to handle results. Distinguishing these responsibilities clearly avoids expecting annotations to protect every data path on their own, while placing each type of check in the layer capable of guaranteeing it.
