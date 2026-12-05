# Distinguishing Framework Defaults from Business Defaults

When a user omits an option, the application may still need a value to proceed. For example, `report list` might display at most 20 rows by default; when creating an invoice, the due date might be calculated from the customer's payment terms. Both cases produce a value when input is not supplied, yet they belong to two different layers.

Spring Shell supports declaring default values for options right at the command layer. The framework fills in that value when the user omits the option, converts it to the Java type, and passes it to the handler method. This is a **framework default**. A **business default** is an application or domain rule that determines a meaningful value when no specific choice is provided, which may depend on the customer, policy, time, or data state.

Spring Shell provides several ways to declare options: the legacy `@ShellOption` annotation, the newer `@Option` annotation, and programmatic registration via `CommandRegistration`. All three models can express default values, though their syntax and option declarations differ. This lesson helps you choose the right layer for placing defaults and avoid letting CLI configuration accidentally dictate business rules.

After this lesson, you will be able to:

- Distinguish default values filled by Spring Shell from defaults decided by services or the domain.
- Declare default values with `@ShellOption`, `@Option`, and `CommandRegistration`.
- Distinguish required options, optional options without defaults, and options with defaults.
- Understand the meaning of `ShellOption.NONE` and `ShellOption.NULL` in the legacy API.
- Place business defaults in the proper layer so non-CLI channels follow the same rules.
- Test both default values and user-supplied inputs.

## 1. Two Types of Defaults Solve Two Different Problems

Suppose an application has a `report list` command. When the user does not pass `--limit`, the CLI can pick 20 rows so output is not overly long. The number 20 is a convenience choice for presenting results in the CLI.

Conversely, when creating an invoice for a customer, the due date may depend on agreed payment terms. Customer A pays within 15 days, Customer B within 30 days. If the user does not pass `--due-date`, the application must apply that specific customer's terms. That is a business rule.

| Criterion | Framework default | Business default |
|---|---|---|
| Responsible layer | Spring Shell and command declaration | Service, domain, or application policy |
| Purpose | Makes CLI syntax convenient and supplies an input value when an option is omitted | Ensures business logic has a valid value per domain rules |
| Example | `--limit` defaults to `20`, `--format` defaults to `table` | Due date from customer terms, initial invoice status is `DRAFT` |
| Scope of application | When invoking the command through Spring Shell | All channels invoking the same logic: CLI, REST, batch, message consumer |
| Can depend on business data? | Normally no; value is declared statically in command metadata | Yes; can depend on customer, contract, policy, and current time |

An easy rule to remember: framework defaults make commands easier for users to invoke; business defaults help the application make the right decision even without a command-line interface.

## 2. Framework Defaults in Spring Shell

Spring Shell lets you declare `defaultValue` for an option. When the user does not supply the option, the framework uses the declared default value to build the parameter for the command target.

Example:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ReportCommands {

    @ShellMethod(key = "report list", value = "List reports.")
    public String list(
            @ShellOption(value = {"-l", "--limit"},
                    defaultValue = "20",
                    help = "Maximum number of rows to display.") int limit) {
        return "Displaying up to " + limit + " reports.";
    }
}
```

The two invocations below produce `limit` values:

```text
report list
report list --limit 5
```

In the first invocation, Spring Shell fills in `20`. In the second, the user-supplied value `5` takes precedence. The `list()` method receives the resolved value; it does not need to check whether the option was entered in order to apply the default value.

### Default Values Are Strings Before Type Conversion

In the legacy API, `@ShellOption.defaultValue` is defined as a text value before conversion. Therefore, the default value must be valid for the parameter type:

```java
@ShellMethod(key = "report recent", value = "List recent reports.")
public String recent(
        @ShellOption(value = "--days", defaultValue = "7") int days) {
    return "Finding reports from the last " + days + " days.";
}
```

The string `"7"` is converted to `int`. For enums, dates, or custom domain types, the default value must also use a format understood by `ConversionService` or the corresponding converter. If a default cannot be converted or violates validation, the command may fail even when the user does not pass that option.

### Same Meaning Across Three Registration Models

Spring Shell 3.x can declare default values in three ways:

**Legacy annotation – `@ShellOption`:**

```java
@ShellMethod(key = "report list", value = "List reports.")
public String list(
        @ShellOption(value = "--limit", defaultValue = "20") int limit) {
    return "Limit: " + limit;
}
```

**New annotation – `@Option`:**

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command
public class ReportCommands {

    @Command(command = "report list", description = "List reports.")
    public String list(
            @Option(longNames = "limit", defaultValue = "20") Integer limit) {
        return "Limit: " + limit;
    }
}
```

**Programmatic registration – `CommandRegistration`:**

```java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration reportListCommand() {
    return CommandRegistration.builder()
            .command("report list")
            .withOption()
                .longNames("limit")
                .type(Integer.class)
                .defaultValue("20")
                .and()
            .withTarget()
                .function(context -> {
                    Integer limit = context.getOptionValue("limit");
                    return "Limit: " + limit;
                })
                .and()
            .build();
}
```

All three examples place the default value in option metadata. Choose the syntax matching the registration model your project uses; there is no need to mix models just to declare the same value.

## 3. Required, Optional, and Defaulted Are Three Distinct States

An option can be required or optional. An optional option can return `null`, or the framework can supply a default value. Do not treat "optional" and "has a default value" as the same concept.

| State | When user omits option | Meaning |
|---|---|---|
| Required | Framework reports missing option; target is not called | The user must provide a value. |
| Optional, no default | Absent value is represented by `null` or an unset state depending on target | The application decides how to handle absence. |
| Has default value | Framework supplies the declared value | Target receives the default value in place of omitted input. |

### Legacy API: `ShellOption.NONE` and `ShellOption.NULL`

On `@ShellOption`, the default of the `defaultValue` attribute is `ShellOption.NONE`. This value signifies no default, making the parameter required. Use `ShellOption.NULL` to mark an option as optional so the value received when omitted is `null`:

```java
@ShellMethod(key = "customer search", value = "Search customers by keyword.")
public String search(
        @ShellOption(value = "--keyword",
                defaultValue = ShellOption.NULL) String keyword) {
    if (keyword == null || keyword.isBlank()) {
        return "No keyword provided.";
    }
    return "Searching customers by: " + keyword;
}
```

Users can run `customer search` without passing `--keyword`. The method receives `null` and decides the response. If `defaultValue = "all"` were declared, Spring Shell would pass the string `all` when the option is omitted; the method could then no longer detect absence from the `keyword` value alone.

### New Annotations and Programmatic Registration

With the new annotation model, use `@Option(required = false)` for optional options without defaults and `@Option(required = true)` for required options. With programmatic registration, use `.required(false)` or `.required()` accordingly:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command
public class CustomerCommands {

    @Command(command = "customer search")
    public String search(@Option(longNames = "keyword", required = false)
                         String keyword) {
        return keyword == null ? "No keyword provided." : "Keyword: " + keyword;
    }
}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class CustomerProgrammaticCommands {

    @Bean
    CommandRegistration customerSearchCommand() {
        return CommandRegistration.builder()
                .command("customer search")
                .withOption()
                    .longNames("keyword")
                    .type(String.class)
                    .required(false)
                    .and()
                .withTarget()
                    .function(context -> {
                        String keyword = context.getOptionValue("keyword");
                        return keyword == null ? "No keyword provided." : keyword;
                    })
                    .and()
                .build();
    }
}
```

When a default value is needed, declare `defaultValue` instead of letting the target infer one from a sentinel value. When you need to clearly distinguish "user did not pass it" from "user passed a value", keep the option optional and handle `null` in the appropriate layer.

## 4. Boolean Defaults and Toggle Flags

Booleans are often used as flags. With primitive `boolean`, flag-style options have a default arity of 0: when omitted, the value is usually `false`; when the flag is passed, the value becomes `true`. If you need to accept an explicit `false` value as well, set arity to 1:

```java
@ShellMethod(key = "report export", value = "Export report.")
public String export(
        @ShellOption(value = "--dry-run", arity = 1, defaultValue = "true") boolean dryRun) {
    return dryRun ? "Simulation only, no data written." : "Executing report export.";
}
```

With default `true`, users who omit `--dry-run` still receive `true`. The example sets `arity = 1` so the option takes an explicit value; when ready to actually execute, the user invokes `report export --dry-run false`. Without configuring arity, boolean options usually act as flags taking no value token. Therefore, for action flags, choose defaults carefully to avoid a command appearing to have run when it only simulated, or vice versa.

`boolean` and `Boolean` can behave differently when an option is absent, especially across targets/resolvers. In the programmatic model, Spring Shell's data types documentation shows that `Boolean` without a default value can receive `null`, whereas primitive `boolean` receives `false`. If a three-state "unspecified / on / off" representation is needed, use the `Boolean` reference type or an explicit representation type and test against your project's exact API.

## 5. Business Defaults Belong to Services or the Domain

Suppose an `invoice create` command lets users enter a due date. If they omit it, the due date is determined by the customer's payment terms. Those terms are a business rule, varying by customer and changing with contracts.

In the command, declare an optional option without a default:

```java
import java.time.LocalDate;

@ShellComponent
public class InvoiceCommands {

    private final InvoiceService invoiceService;

    public InvoiceCommands(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @ShellMethod(key = "invoice create", value = "Create an invoice for a customer.")
    public String create(
            @ShellOption("--customer-id") long customerId,
            @ShellOption(value = "--due-date",
                    defaultValue = ShellOption.NULL) LocalDate requestedDueDate) {
        Invoice invoice = invoiceService.create(customerId, requestedDueDate);
        return "Created invoice #" + invoice.id()
                + ", due date " + invoice.dueDate();
    }
}
```

The service decides the actual value:

```java
import java.time.LocalDate;

public class InvoiceService {

    private final CustomerRepository customerRepository;
    private final InvoiceRepository invoiceRepository;

    public InvoiceService(CustomerRepository customerRepository,
                          InvoiceRepository invoiceRepository) {
        this.customerRepository = customerRepository;
        this.invoiceRepository = invoiceRepository;
    }

    public Invoice create(long customerId, LocalDate requestedDueDate) {
        Customer customer = customerRepository.findById(customerId)
                .orElseThrow(() -> new IllegalArgumentException("Customer not found."));

        LocalDate effectiveDueDate = requestedDueDate != null
                ? requestedDueDate
                : customer.paymentTerms().calculateDueDate(LocalDate.now());

        return invoiceRepository.save(new Invoice(customerId, effectiveDueDate));
    }
}
```

Here, Spring Shell only converts `--due-date` to `LocalDate` or passes `null`. `InvoiceService` is where the due date is decided when input is missing, based on the customer's payment terms. If invoices are created from a REST API or batch job, those channels call the same service and receive the same rule.

Do not declare `defaultValue = "2026-12-31"` on the command in this case. That value is static, knows nothing about which customer is being billed, and can become wrong the very next day. If the rule is configurable per organization, the service can inject a policy from Spring configuration; the decision still belongs in the application/business layer rather than duplicating values across commands.

## 6. Three Layers of Defaults in an Application

In larger systems, besides framework defaults and business defaults, there are application configuration defaults:

| Layer | Example | Where it lives |
|---|---|---|
| CLI/framework | `--limit` defaults to `20` to cap output | `@ShellOption`, `@Option`, or `CommandRegistration.defaultValue()` |
| Application configuration | Default page size for APIs or system data loading limits | `application.yml`, `@ConfigurationProperties`, or environment-specific config |
| Business/domain | Payment due date based on customer terms; initial status `DRAFT` | Service, domain policy, or domain object |

A value can be configured in an environment file while still carrying business meaning. For example, `invoice.default-payment-days` can be read into a policy bean used by the service. The configuration file only supplies the parameter; the rule applying that parameter to each invoice still belongs to the business layer.

### Decision Flow When an Option Is Omitted

```mermaid
flowchart TD
    A[User invokes command] --> B{Option passed?}
    B -- Yes --> C[Spring Shell converts entered value]
    B -- No --> D{Command declares framework default?}
    D -- Yes --> E[Spring Shell converts default value]
    D -- No --> F[Optional option receives null or missing error if required]
    C --> G[Command calls service]
    E --> G
    F --> G
    G --> H{Business rule exists for absent value?}
    H -- Yes --> I[Service/domain computes value by policy]
    H -- No --> J[Keep null or reject per business contract]
    I --> K[Continue business logic]
    J --> K
```

If the framework already filled in a default, the service simply receives that value and usually cannot tell whether the user typed it or the framework supplied it. If the service needs to decide based on domain data, do not set a framework default for that same parameter.

## 7. Choosing the Right Layer for Defaults

Ask yourself these questions before declaring a default value:

1. Does this value only make CLI syntax more convenient? If yes, set `defaultValue` in the option declaration.
2. Must this value apply across every channel invoking the same use case? If yes, place it in the shared service/domain or policy.
3. Does this value vary by deployment environment? If yes, put it in application configuration and inject it into the service or policy.
4. Does the application need to know whether the user omitted the option? If yes, do not let the framework fill a default; use an optional option and preserve the absent state.
5. Could the default value violate validation or domain rules? If yes, validate both the default and user-supplied inputs.

### When Can a Framework Default Be Used for a Seemingly Business Value?

If the command is the sole entry point for the feature and the default value does not vary by data or policy, declaring it directly in Spring Shell lets users see it immediately in help output. For example, `--format table` for a CLI that outputs tables is a reasonable choice.

However, if the same use case is invoked from multiple places or the value must stay consistent with domain rules, move the default into the service. Avoid having the REST API, CLI, and batch jobs each define different defaults.

## 8. Validation on Default Values

A default value is still command input. It must be convertible to the Java type and satisfy validation just like user-entered values.

For example, `limit` defaults to `20` but only accepts values from 1 to 100:

```java
@ShellMethod(key = "report list", value = "List reports.")
public String list(
        @ShellOption(value = "--limit", defaultValue = "20") int limit) {
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("limit must be between 1 and 100.");
    }
    return "Displaying up to " + limit + " reports.";
}
```

In this example, the default `20` is valid. If it is later changed to `200`, the command will fail validation even when the user simply types `report list`. Therefore, whenever changing a default, re-check constraints and add tests for invoking without the option.

With validation annotations, Spring Shell 3.x can integrate Bean Validation for command parameters. Verify your application's validation dependencies and configuration, and also keep critical business invariants inside the service/domain so they do not depend on whether the command executes validation.

## 9. Testing Defaults

A test suite should verify both framework-supplied values and business decisions.

| Case | Input | What to verify |
|---|---|---|
| Framework default | Omit `--limit` | Command method receives `20`. |
| User override | `--limit 5` | Method receives `5`. |
| Invalid input | `--limit 0` | Validation rejects the value. |
| Wrong-typed default | Default declared as `"abc"` for `int` | Conversion fails; command does not execute business logic. |
| Optional option without default | Omit `--due-date` | Command receives `null`, service computes due date. |
| Business option with explicit value | Pass `--due-date 2026-12-31` | Service keeps the requested date if business rules allow. |
| Service invoked from another channel | REST/batch passes no date | Service applies the same due-date policy. |

Service unit tests should verify business policies independently of Spring Shell. Shell integration tests should verify `defaultValue`, conversion, and how values are passed to the target. These two test layers complement each other.

## 10. Common Errors

| Symptom | Possible cause | Solution |
|---|---|---|
| Option omitted yet framework reports missing | Option is required with no default | Declare a default or mark as optional if business rules permit absence. |
| Method unexpectedly receives `null` | Optional option has no default | Check `ShellOption.NULL`, `@Option(required = false)`, or `.required(false)` and handle absent values. |
| Service fails to apply default rule | Framework already filled a default at the command layer | Remove the framework default and let the service receive `null` or an explicit unspecified state. |
| CLI and REST behave differently | Business default placed separately inside the command | Move the rule to a shared service/domain. |
| Default fails to convert | Default string mismatches parameter type or missing converter | Fix format or register a converter for the type. |
| Default violates constraints | Default value fails validation | Adjust the default and add a test invoking without the option. |
| Boolean yields unexpected result | Confusing `boolean`, `Boolean`, arity, and default value | Check target type, flag syntax, and exact API behavior. |
| Default needs to vary by environment | Policy requiring configuration was hard-coded | Move the parameter to application configuration and inject into policy/service. |

## 11. Default Design Checklist

- Determine whether the value is a CLI syntax default, an application configuration default, or a business default.
- Only place `defaultValue` in Spring Shell when the value fits the command's contract.
- Use a required option when the user must make an explicit choice.
- Use an optional option without a default when the service needs to know the input was omitted.
- With legacy annotations, clearly understand `ShellOption.NONE` and `ShellOption.NULL`.
- Verify defaults convert cleanly to the Java type and satisfy validation.
- Place rules depending on customers, contracts, or state in the service/domain.
- Do not duplicate the same business default across multiple commands or API channels.
- Write tests for default values, overridden values, and omitted inputs.
- Check help output so users know which options have defaults and what those defaults are.

## 12. Practice Exercise

Build `invoice list` and `invoice create` commands with these requirements:

1. `invoice list` has `--limit` defaulting to `20` and `--format` defaulting to `table`. These are defaults serving the CLI interface.
2. `invoice create` accepts a required `--customer-id` and an optional `--due-date` with no framework default.
3. When `--due-date` is omitted, `InvoiceService` calculates the due date from the customer's payment terms.
4. When the user passes `--due-date`, the service validates that date against business rules before saving.
5. Invoke the same service from a test without Spring Shell and confirm the default due date is still applied.
6. Try an invalid `--limit` default and observe validation rejecting it even when the user omits the option.
7. Inspect help output to distinguish options with defaults from required options or optional options without defaults.

Upon completion, explain why `--limit` can have its default at the framework layer, whereas the due date must be decided at the business layer.

## References

- [Spring Shell 3.3 – Default Value](https://docs.spring.io/spring-shell/reference/3.3/options/default.html): declaring default values programmatically, via annotations, and via legacy annotations.
- [Spring Shell 3.3 – Optional Value](https://docs.spring.io/spring-shell/reference/3.3/options/optional.html): distinguishing required and optional options across three registration models.
- [Spring Shell 3.3 – Types](https://docs.spring.io/spring-shell/reference/3.3/options/types.html): type conversion and behavior of `boolean` and `Boolean`.
- [Spring Shell ShellOption API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellOption.html): meaning of `defaultValue`, `NONE`, and `NULL`.
- [Spring Shell CommandRegistration.OptionSpec API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandRegistration.OptionSpec.html): configuring `defaultValue`, `required`, and option types in programmatic registration.
