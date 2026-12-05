# Distinguishing Input Validation from Business Rule Validation

A Spring Shell command may receive all required parameters, convert every data type cleanly, and still be unable to fulfill the request. For instance, a user enters a properly formatted customer code and a positive integer quantity, yet the customer is suspended or inventory has insufficient stock. These two groups of checks answer two different questions: **does the input match the format and structure the command requires**, and **is the request permitted under current business rules**?

Within the `SPRING_SHELL` module, this topic directly relates to command declarations, argument handling, validation, help, and completion. Distinguishing these two validation layers helps place logic at the right tier, display appropriate errors, and ensure commands behave consistently whether called from a terminal, script, or another application component.

## 1. Two Types of Checks Answer Different Questions

**Input validation** checks whether user-supplied data conforms to the command contract. These conditions are typically independent of persisted system state:

- Whether a required option was provided.
- Whether a value can be converted to the parameter type.
- Whether a string is blank, too long, or fails a pattern.
- Whether a number falls within the allowed value range.
- Whether an enum belongs to the published set of choices.
- Whether fields satisfy valid structural relationships, such as an end date not preceding a start date.

**Business validation (business rules)** determines whether a request is valid according to domain rules and current system state:

- Whether the customer exists and is active.
- Whether available inventory suffices for the requested quantity.
- Whether the user is authorized to perform the operation on this resource.
- Whether an order is in a state that permits cancellation.
- Whether an account has reached its limit or quota for the current period.
- Whether a resource is already reserved or currently locked by another transaction.

| Criterion | Input Validation | Business Validation |
| --- | --- | --- |
| Question | Does input conform to the command contract? | Is the request allowed by business rules? |
| Dependent data | Values passed to the command | Inputs plus domain state, persisted data, and policies |
| Example | `quantity` must be a positive integer | Warehouse has enough stock to fulfill |
| Timing | During parsing, conversion, and parameter validation | Inside application service/domain before mutating state |
| Reusability | Tied to the command interface and input contract | Must apply to every channel invoking the same business capability |
| Error resolution | User fixes syntax or entered value | User changes the request, state changes, or an authorized user intervenes |

The boundary does not depend solely on a rule's name. A condition can be checked early to give users fast feedback, yet if it is a domain invariant it must still be enforced in the business layer. For example, the CLI can check for positive quantity with annotations, while the service still ensures no call path creates an order with an invalid quantity.

## 2. Processing Flow from Command Line to Business Logic

A command typically passes through several stages before producing side effects:

```mermaid
flowchart TD
    A[User enters command] --> B[Parse command name and options]
    B --> C[Convert data types]
    C --> D[Input validation]
    D -->|Invalid| E[Return syntax or validation error]
    D -->|Valid| F[Invoke command handler]
    F --> G[Application service and domain]
    G --> H{Business rules satisfied?}
    H -->|No| I[Return business error]
    H -->|Yes| J[Apply changes]
    J --> K[Return command result]
```

Spring Shell handles reading the command line, resolving the command, binding options/arguments, and converting values. Bean Validation constraints can be applied to command parameters or request objects. Next, the command handler calls the application service to execute the use case. The service and domain enforce rules that must hold regardless of whether the request came from the CLI, a REST API, a message consumer, or a batch job.

Do not let the command handler make every business decision itself. If inventory checking lives solely in the command class, a REST endpoint could bypass it and create invalid orders. Likewise, do not force the domain layer to know about `--quantity` option names or how users format dates on the CLI; those are CLI interface details.

## 3. Validation During Parameter Parsing and Conversion

Before running command logic, Spring Shell must identify the command name, locate options, and convert text tokens to parameter types. Errors at this stage belong to the syntax and type contract:

| Syntax | Detected Problem |
| --- | --- |
| `order create` missing required `--customer` | Missing option |
| `order create --quantity many` for an integer parameter | Type conversion failure |
| `order create --quantity 0` for a positive parameter | Value range violation |
| `order create --email abc` with an email constraint | Invalid data format |
| `order create --status UNKNOWN` for an enum type | Value not in allowed choices |

For example, if a parameter is declared as `Integer`, the parser/converter must convert the input string into an integer. If the user enters letters, the command should never have to parse that string manually as a number. For required options, declare requiredness explicitly in annotations or command configuration so the shell reports missing options before calling the method.

Not every error comes from Bean Validation. Missing options, unknown option names, or conversion failures may be caught before method validation runs. When categorizing errors, identify which stage rejected the input rather than lumping everything into a single business error.

## 4. Using Bean Validation for Input Data

Bean Validation provides standard constraints to express the data contract. In Spring Boot 3.x applications, Jakarta Validation constraints are typically supplied through the `spring-boot-starter-validation` dependency. Spring can perform method validation on beans annotated with `@Validated` when method validation is configured.

Common constraints:

| Constraint | Applicable Data Types | Meaning |
| --- | --- | --- |
| `@NotNull` | Reference types | Value must not be `null` |
| `@NotBlank` | `String` | String must have at least one non-whitespace character |
| `@NotEmpty` | String, collection, map, array | Must not be empty |
| `@Size(min, max)` | String, collection, map, array | Length or element count bounds |
| `@Min`, `@Max` | Numeric types | Lower/upper bounds |
| `@Positive`, `@PositiveOrZero` | Numeric types | Requires positive or non-negative number |
| `@Email` | `String` | Checks email address format |
| `@Pattern` | `String` | Checks string against a regular expression |
| `@Past`, `@Future` | Supported date/time types | Checks timestamp is in the past or future |

The example below uses Spring Shell 3.x's annotation model:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;
import org.springframework.validation.annotation.Validated;

@Component
@Validated
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @Command(
        command = "order create",
        description = "Create a new order."
    )
    public String create(
            @Option(longNames = "customer", required = true)
            @NotBlank
            @Pattern(regexp = "CUS-[0-9]{6}")
            String customerCode,
            @Option(longNames = "quantity", required = true)
            @NotNull
            @Min(1)
            @Max(100)
            Integer quantity) {

        Order order = orderService.create(customerCode, quantity);
        return "Created order " + order.id();
    }
}
```

In this example:

- `required = true` requires the user to pass the option.
- `@NotBlank` rejects empty or whitespace-only strings.
- `@Pattern` checks that the customer code follows `CUS-` plus six digits.
- `@NotNull`, `@Min(1)`, and `@Max(100)` ensure quantity is provided and falls between 1 and 100.

`@Validated` enables Spring to apply method validation to the bean. Ensure a Bean Validation implementation is on the classpath and method validation is enabled in the application. If a command method does not go through a Spring proxy or method validation is not configured, parameter constraints may not run as expected. For request objects, you can call `Validator` directly or use cascade validation via `@Valid`.

In Spring Shell 3.x, the example above uses package `org.springframework.shell.command.annotation` and attributes `command`/`longNames`. In Spring Shell 4.x, the new annotation model moves to package `org.springframework.shell.core.command.annotation`, `@Command` uses `name`, and `@Option` uses `longName`. Bean Validation rules belong to Jakarta Validation and continue to work on command methods once imports and API attributes are updated accordingly.

## 5. Placing Business Validation in Application Services and Domain Models

Input validation in the example above only verifies that the customer code matches the expected pattern and quantity falls within the allowed range. It does not prove the customer exists, is active, or that inventory has enough stock.

State-dependent conditions must be checked in the use case/service or domain model:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final CustomerRepository customerRepository;
    private final InventoryRepository inventoryRepository;
    private final OrderRepository orderRepository;

    public OrderService(
            CustomerRepository customerRepository,
            InventoryRepository inventoryRepository,
            OrderRepository orderRepository) {
        this.customerRepository = customerRepository;
        this.inventoryRepository = inventoryRepository;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public Order create(String customerCode, int quantity) {
        Customer customer = customerRepository.findByCode(customerCode)
                .orElseThrow(() ->
                        new BusinessRuleException("Customer does not exist"));

        if (!customer.isActive()) {
            throw new BusinessRuleException("Customer is suspended");
        }

        if (!inventoryRepository.hasAvailableQuantity(quantity)) {
            throw new BusinessRuleException("Insufficient inventory for requested quantity");
        }

        inventoryRepository.reserve(quantity);
        Order order = Order.create(customer, quantity);
        return orderRepository.save(order);
    }
}
```

This illustrates the business flow; in a production application, checking and reserving inventory must be performed atomically or with appropriate concurrency control so two concurrent requests do not both see sufficient stock and oversell inventory.

The service should never assume the command already validated data beforehand. The service must protect the use case because it may be invoked from multiple adapters. Core invariants can be reinforced inside entity/value object constructors or methods so invalid state cannot be constructed through any other code path.

## 6. Classifying Boundary Rules

Some conditions cannot be classified by name alone. Look at what each condition depends on and where it needs to be enforced.

| Condition | Early Check at Input | Mandatory Check in Business Logic |
| --- | --- | --- |
| Customer code matches `CUS-123456` | Yes, via `@Pattern` | Domain may enforce the same invariant if the code is a system-generated identifier |
| Quantity greater than 0 | Yes, via `@Positive` or `@Min(1)` | Yes, if every order-creation path must obey it |
| End date not before start date | Yes, via class-level validator or pair check | May need repeating in use case if it is a schedule invariant |
| Customer exists | Can look up early for better UX | Yes, in the use case before creating the order |
| Customer is active | Can warn early in CLI | Yes, at execution time because status may change |
| Warehouse has enough stock | Can show reference availability | Yes, inside reservation/ordering with concurrency control |
| Caller has permission to delete account | Never treat as input format check | Yes, in security layer or use case on every execution |

An early check against stored data only provides user-friendly guidance. Between check time and execution time, state can change. For instance, the CLI might show 5 units left, yet another order reserves 4 units before the current command completes. The service must re-verify and reserve within an appropriate transaction boundary.

## 7. Handling Errors So Users Know How to Fix Them

Error messages should help users identify which category the error belongs to and what action to take next.

| Error Category | Example | Appropriate Messaging |
| --- | --- | --- |
| Syntax / missing parameter | Missing `--customer` | State the required option and command syntax |
| Type conversion | `--quantity abc` | State the expected data type, e.g., integer |
| Input validation | `--quantity 0` | State the valid range, e.g., 1 to 100 |
| Business rule | Customer is suspended | State the business reason and appropriate next step |
| State conflict | Item just went out of stock | Report current state and allow retrying or choosing another quantity |
| Authorization | Caller is not allowed to delete account | State that the operation is not permitted by access policy |

Do not return stack traces or internal class names to regular CLI users. Map technical and business exceptions to short, contextual messages; log full details on the application side with a correlation ID if investigation is needed.

A single validation error may contain multiple constraint violations. When formatting messages, retain field/option names and actionable guidance, while avoiding echoing back full input values that could contain sensitive data. Emails, tokens, passwords, or personal data should not appear verbatim in error logs.

## 8. Avoiding Error-Prone Implementations

### Validating Only Inside the Command Handler

If the command checks inventory and then calls the repository to create an order, other channels can bypass the check. Move the rule into the service/domain and leave the command responsible for receiving input, enforcing the input contract, and invoking the use case.

### Using Validation as a Substitute for Authorization

`@NotBlank`, `@Pattern`, or `@Positive` do not prove the caller is allowed to execute an operation. Permission checks must rely on identity and authorities at execution time. Hiding a command or omitting it from help is not a security mechanism either.

### Returning One Generic Error for Everything

If every error turns into “Invalid data”, users do not know whether to fix syntax, adjust a value, or resolve business state. Preserve error categories and context during exception mapping.

### Trusting Earlier State Checks

A single check on inventory, limits, or account status does not guarantee the condition still holds when changes are persisted. State-dependent rules must be guarded within transactions or equivalent synchronization mechanisms.

### Duplicating Rules Across Layers Without a Single Source of Truth

Early CLI checks improve error feedback, yet domain rules must have one authoritative owner. If the quantity cap changes from 100 to 200, avoid having the command, REST API, and service enforce three different numbers.

## 9. Testing the Two Validation Groups Separately

Separating tests clarifies whether a failure comes from parsing/validation or from business rules.

**Command and input validation tests:**

- Omitting a required option.
- Passing an empty or whitespace-only string to a `@NotBlank` field.
- Passing a malformed customer code.
- Passing letters to a numeric option.
- Passing numbers below or above bounds.
- Passing valid boundary cases, such as `quantity = 1` and `quantity = 100`.
- Verifying the command handler is not invoked when input violates constraints.

**Service/domain tests:**

- Non-existent customer code.
- Suspended customer.
- Sufficient inventory and insufficient inventory.
- Two concurrent requests each ordering close to available stock.
- Caller lacks permission to perform the operation.
- Order state does not allow transitioning to the target state.

Example test case table for the order creation command:

| Input | Business State | Expected Outcome |
| --- | --- | --- |
| `--quantity abc` | Any | Type conversion error; service is not called |
| `--quantity 0` | Any | Input validation error |
| `--quantity 5 --customer CUS-123456` | Customer does not exist | Business error |
| `--quantity 5 --customer CUS-123456` | Customer is suspended | Business error |
| `--quantity 5 --customer CUS-123456` | Active customer, sufficient stock | Order created successfully |
| `--quantity 5 --customer CUS-123456` | Insufficient stock | Order rejected, no over-reservation |

In command tests, mock `OrderService` to verify it is not called on invalid input. In service tests, use fake repositories or explicit stateful fixtures to verify business rules independently of Spring Shell.

## 10. Checklist for Placing Checks in the Right Layer

- Let parser/converter handle syntax, required options, and data types.
- Use Bean Validation for format, length, value ranges, and appropriate input constraints.
- Ensure method validation is actually configured when placing constraints on command parameters.
- Use `@Valid` or `Validator` when validating nested request objects.
- Place rules depending on databases, domain state, limits, and state transitions inside service/domain layers.
- Enforce authorization in the security/use case layer; never rely on hidden commands or help text.
- Protect invariants even when services are called outside the CLI.
- Handle conflicts and concurrent changes inside transactions or appropriate synchronization mechanisms.
- Distinguish error messages for syntax, validation, business rules, and authorization.
- Test the command adapter and the application service/domain separately.

When these two groups of checks are cleanly separated, Spring Shell can provide fast, understandable feedback to users while business logic remains consistently protected across all access channels.

## References

- [Spring Shell 3.4 — Command Registration](https://docs.spring.io/spring-shell/reference/3.4/commands/registration.html)
- [Spring Shell 3.4 — Option Types](https://docs.spring.io/spring-shell/reference/3.4/options/types.html)
- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Framework — Method Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html#validation-beanvalidation-spring-method)
- [Jakarta Bean Validation — Specification](https://jakarta.ee/specifications/bean-validation/)
