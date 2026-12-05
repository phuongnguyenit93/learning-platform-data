# Input Normalization Differs from Silently Changing Data Meaning

When a user enters a value into Spring Shell, the framework needs to convert the input string into the Java type requested by the command. This process can include parsing syntax, normalizing representation, converting types, and validating constraints. These steps are related, yet they are not synonymous.

**Normalization** brings representations defined as equivalent into a single uniform form. **Type conversion** transforms a value from one representation to another, such as converting the string `"42"` into the integer `42`. **Validation** determines whether the converted value satisfies command and business constraints.

An important boundary is never silently modifying data just to make it look valid. If an account code is case-sensitive, automatically converting lowercase to uppercase can point to a different account. If a monetary amount uses a comma as the decimal separator, stripping all commas can turn `12,50` into `1250`. If a boolean value is mistyped, turning it into `false` hides the input error.

This article uses Spring Shell 4.x and Spring `ConversionService`. Examples focus on commands receiving explicitly typed data, custom converters, and the rules that must be published before normalizing.

## 1. Distinguishing Syntax, Normalization, Conversion, and Validation

A value traveling from the command line into business logic typically passes through these steps:

~~~mermaid
flowchart TD
    A["User-entered string"] --> B["Spring Shell parses option/argument"]
    B --> C["Normalize per data contract"]
    C --> D["ConversionService converts to Java type"]
    D --> E["Bean Validation and business checks"]
    E --> F["Command calls application service"]
    D -->|Cannot convert| G["Clear input error"]
    E -->|Violates constraints| H["Validation error"]
~~~

| Step | Question | Example |
|---|---|---|
| Syntax parsing | Which token is an option, and which is an argument? | `--quantity 12` |
| Normalization | Which representation differences are permitted to be ignored by the contract? | Trimming leading/trailing whitespace on an environment code if allowed by specification |
| Type conversion | Which Java type can this string represent? | `"12"` to `Integer.valueOf(12)` |
| Validation | Does the typed value satisfy bounds? | Quantity must be greater than `0` |
| Business check | Is the value valid under current system state? | Does the warehouse have enough stock to ship? |

Not every command needs a normalization step. If input syntax is already unambiguous and data must remain verbatim, direct conversion followed by validation is sufficient. Whenever normalization is needed, state its exact rules and scope clearly.

## 2. Normalizing Representation Is Not Arbitrary Content Modification

Several operations are loosely grouped under "data cleaning", yet they can alter meaning:

| Operation | When Appropriate | Risk If Applied by Default |
|---|---|---|
| `strip()` leading/trailing whitespace | Contract states surrounding whitespace has no meaning | Data loss if whitespace is part of the value |
| Case folding | Enum names or codes are defined as case-insensitive | Alters case-sensitive IDs |
| Stripping separators | Input format defines exactly which separator is a grouping symbol | Merges digits wrongly or removes decimal points |
| Rounding numbers | Domain explicitly specifies rounding method and timing | Alters monetary amounts or measurements |
| Guessing date formats | Only a single published format exists | Swaps day and month |
| Unicode normalization | Contract defines equivalent Unicode forms | Collapses strings that should remain distinct |
| Replacing invalid values with defaults | Default value is a published business behavior | Hides input errors and triggers unintended actions |

Ask one question before every transformation: **Are these two representations defined by the domain as the exact same value?** If there is no clear answer, do not normalize automatically.

For example, if the contract allows whitespace around environment names, `" staging "` can be normalized to `"staging"`. Yet if the user types `"stagng"`, the converter must report an error. Never guess that they meant `"staging"`.

## 3. How Does Spring Shell Convert Strings to Java Types?

Command method parameters are declared using **@Option**, **@Argument**, or **@Arguments**. Spring Shell 4 uses Spring's type conversion mechanism to supply typed values to methods. Common types such as strings, numbers, enums, and collections are supported through corresponding converters.

Spring Framework defines **Converter<S, T>** for a conversion with a source type and target type. Example:

~~~java
public interface Converter<S, T> {
    T convert(S source);
}
~~~

`Converter<String, Integer>` accepts a string and returns an integer. If the source cannot be converted, the converter should throw `IllegalArgumentException` to report invalid input. Converters are shared across threads, so avoid holding mutable per-call state.

In Spring Shell 4, command methods are executed via **MethodInvokerCommandAdapter**. The adapter receives a **ConfigurableConversionService** to convert parameters and a **Validator** to check constraints. When you need to explicitly supply converters for a method-backed command, the application can construct the adapter programmatically and pass the configured conversion service to its constructor.

### 3.1. Example Custom Converter with Explicit Rules

Suppose a deployment command accepts a target in the format:

~~~text
<environment>@<region>
~~~

The example contract specifies:

- Leading and trailing whitespace around the entire value is ignored.
- Environment names are case-insensitive and normalized to lowercase.
- Region must be entered in standard lowercase form; the converter does not rewrite the region.
- Only `dev`, `staging`, and `prod` environments are accepted.
- Invalid syntax or unsupported values report an error; never pick a default environment automatically.

First, create the data type representing the deployment target:

~~~java
public record DeploymentTarget(String environment, String region) {
}
~~~

The converter is responsible for enforcing that exact contract:

~~~java
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class DeploymentTargetConverter
        implements Converter<String, DeploymentTarget> {

    private static final Set<String> ENVIRONMENTS =
            Set.of("dev", "staging", "prod");

    private static final Pattern REGION_PATTERN =
            Pattern.compile("[a-z]{2}-[a-z]+-\\d+");

    @Override
    public DeploymentTarget convert(String source) {
        String value = source.strip();
        String[] parts = value.split("@", -1);

        if (parts.length != 2) {
            throw new IllegalArgumentException(
                    "Use format <environment>@<region>, e.g., staging@ap-southeast-1"
            );
        }

        String environment = parts[0].toLowerCase(Locale.ROOT);
        String region = parts[1];

        if (!ENVIRONMENTS.contains(environment)) {
            throw new IllegalArgumentException(
                    "Environment must be dev, staging, or prod"
            );
        }

        if (!REGION_PATTERN.matcher(region).matches()) {
            throw new IllegalArgumentException(
                    "Region must use lowercase format, e.g., ap-southeast-1"
            );
        }

        return new DeploymentTarget(environment, region);
    }
}
~~~

Results:

| Input | Result |
|---|---|
| `staging@ap-southeast-1` | `DeploymentTarget("staging", "ap-southeast-1")` |
| `" STAGING@ap-southeast-1 "` | Same target value as above per the published contract |
| `stagng@ap-southeast-1` | Reports error because environment is unsupported |
| `staging@AP-SOUTHEAST-1` | Reports error because region does not match standard format |
| `staging` | Reports error because region is missing |

Here, the converter changes only two things permitted by the contract: outer whitespace and the casing of the environment. It does not fix typos, alter the region, or guess missing parts.

### 3.2. Supplying the Converter to the Command Execution Adapter

To show clearly which conversion service the command uses, the following example creates **DefaultConversionService**, adds **DeploymentTargetConverter**, and passes that service to **MethodInvokerCommandAdapter**. The adapter still invokes a normal Java method and reads option annotations on parameters:

~~~java
import java.lang.reflect.Method;

import jakarta.validation.Validator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.support.DefaultConversionService;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.adapter.MethodInvokerCommandAdapter;

@Configuration
class DeploymentCommandConfiguration {

    @Bean
    Command deployCommand(
            DeploymentCommands target,
            DeploymentTargetConverter deploymentTargetConverter,
            Validator validator) throws NoSuchMethodException {

        DefaultConversionService conversionService =
                new DefaultConversionService();
        conversionService.addConverter(deploymentTargetConverter);

        Method method = DeploymentCommands.class.getMethod(
                "deploy", DeploymentTarget.class);

        return new MethodInvokerCommandAdapter(
                "deploy",
                "Deploy application.",
                "Deployment",
                "Use --target=<environment>@<region>.",
                false,
                method,
                target,
                conversionService,
                validator
        );
    }
}
~~~

**DefaultConversionService** already registers Spring's standard conversions; calling **addConverter()** adds conversion for **DeploymentTarget**. Beans of type **Command** are automatically placed into **CommandRegistry** by Spring Shell 4. If the application already has a shared adapter or conversion service, register the converter into that service instead of creating a conflicting set of conversion rules for the same data type.

The target method lives inside a Spring bean:

~~~java
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    private final DeploymentService deploymentService;

    DeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    public String deploy(
            @Option(longName = "target", required = true)
            DeploymentTarget target) {

        deploymentService.deploy(target);
        return "Submitted deployment request to "
                + target.environment() + "@" + target.region();
    }
}
~~~

User invocation:

~~~text
deploy --target=staging@ap-southeast-1
~~~

The method receives a structured object instead of splitting strings in every command. As a result, parsing and normalization rules stay centralized and independently testable.

## 4. Normalization Cases That Easily Alter Meaning

### 4.1. Whitespace: Strip or Preserve?

**strip()** removes leading and trailing whitespace according to Java's whitespace definition. It does not remove whitespace in the middle of a string:

~~~java
String input = "  North  Zone  ";
String normalized = input.strip();
// "North  Zone"
~~~

This suits environment codes or option names if the contract specifies outer whitespace is insignificant. For passwords, tokens, API keys, signatures, or values where every character matters, never strip automatically.

If a display name requires collapsing repeated spaces, that is a different rule. For example, turning `"North  Zone"` into `"North Zone"` modifies the interior of the string, so only apply it if the product specifies it explicitly.

### 4.2. Casing and Locale

If a value is defined as case-insensitive, use a stable locale:

~~~java
String normalized = input.toLowerCase(Locale.ROOT);
~~~

Do not call no-argument `toLowerCase()` on technical identifiers, because it depends on the host machine's default locale. Case-mapping rules vary across languages—for instance, the letter `I` in the Turkish locale.

Apply case folding only to data types explicitly defined as case-insensitive. Customer codes, file names, user names, or resource keys may be case-sensitive. Changing casing without a contract can cause a different identifier to be accessed.

### 4.3. Unicode and Lookalike Characters

A visible character can be represented by a single code point or multiple combining code points. Unicode normalization in **NFC** form can bring canonically equivalent strings into a uniform representation.

However, **NFKC** also merges compatibility characters, such as full-width and standard forms. That is not merely a storage representation change; it can collapse two strings the system ought to keep distinct.

Only apply Unicode normalization when the identifier's contract explicitly defines the canonical form. Be especially cautious with passwords, tokens, digital signatures, signed payloads, or data needing exact byte/code-point preservation. When an audit trail of input is needed, keep both the raw input string and the normalized value produced.

### 4.4. Numbers and Decimal Separators

**BigDecimal** can parse decimal strings using a dot:

~~~java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("1250.75");
~~~

Do not remove commas unconditionally:

~~~java
// Do not do this without defining an input convention:
String normalized = input.replace(",", "");
~~~

For input `"1,25"`, the comma may be a decimal separator in some locales. Stripping commas produces `125`, completely different from `1.25`. For `"1,250"`, the comma may be a thousands grouping separator. You cannot tell the meaning from punctuation alone without a locale/format rule.

For currency or measurements, publish a stable CLI format, such as a dot as decimal separator and no grouping separators. If locale support is required, accept an explicit locale or configure the command's locale; the parser must validate the entire read string rather than accepting a valid prefix and ignoring trailing junk.

Do not use `double` for monetary calculations needing decimal precision. Use `BigDecimal`, specify scale, and round only according to business policy. `setScale(2, RoundingMode.HALF_UP)` is a business decision; do not bury it silently inside a shared converter.

### 4.5. Dates, Times, and Time Zones

A date like `03/04/2026` can mean April 3 or March 4. Never guess the format from the server locale.

For calendar dates without a time of day, use an unambiguous format such as ISO:

~~~java
import java.time.LocalDate;

LocalDate date = LocalDate.parse("2026-04-03");
~~~

For an instant that must be fixed globally across the system, require a time zone or offset:

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;

Instant timestamp = Instant.parse("2026-04-03T10:15:30Z");
OffsetDateTime eventTime =
        OffsetDateTime.parse("2026-04-03T17:15:30+07:00");
~~~

Do not silently attach the machine's default time zone to a timezone-less value if the domain requires an absolute instant. **LocalDate** represents a calendar date, whereas **Instant** represents a point on the timeline; converting between them requires a specific time zone.

### 4.6. Booleans and Default Values

**Boolean.parseBoolean()** returns `true` if the string equals `"true"` case-insensitively; every other string returns `false`. Consequently, if a custom converter or manual parser calls this method, `"treu"`, `"yes"`, or an empty string silently becomes `false` without any error.

If the contract permits only `true` and `false`, parse strictly:

~~~java
static boolean parseStrictBoolean(String source) {
    String value = source.strip();

    if ("true".equalsIgnoreCase(value)) {
        return true;
    }
    if ("false".equalsIgnoreCase(value)) {
        return false;
    }

    throw new IllegalArgumentException(
            "Boolean value only accepts true or false"
    );
}
~~~

Never use default values to mask input mistakes. If a command parses a force flag manually and the user types `--force=treu`, the parsing logic must report an error instead of silently interpreting it as `false`.

## 5. Type Conversion and Validation Solve Two Different Problems

Converters answer the question: **Can this string represent the target type?** Validation answers the question: **Does the typed value satisfy constraints?**

Examples:

- `"12"` converts successfully to the integer `12`.
- `12` converts cleanly yet fails a minimum quantity constraint of `20`.
- `"twelve"` cannot convert to an integer, so `@Min` validation has no integer to inspect.

Spring Shell 4 integrates Bean Validation and runs validation on command parameters before executing the method. Constraints can be declared directly:

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "set-limit", description = "Configure processing limit.")
public String setLimit(
        @Option(longName = "name", required = true)
        @NotBlank
        String name,
        @Option(longName = "quantity", required = true)
        @Min(1)
        int quantity) {

    limitService.update(name, quantity);
    return "Limit updated";
}
~~~

In this example, the converter is responsible for converting `quantity` into `int`. Bean Validation verifies that quantity is at least `1` and `name` is non-blank. The service still checks state-dependent conditions, such as whether the limit name already exists or whether the user has permission to update it.

Do not place database queries, API calls, or complex permission checks inside converters. Converters should be deterministic transformations from a representation to a data type. State-dependent business rules belong in application services or domain models.

## 6. Data That Should Not Be Converted to Numbers

A string containing only digits is not necessarily a number meant for arithmetic. The following are typically identifiers:

| Data | Why Keep as String or Value Object |
|---|---|
| Account code `001234` | Leading zeros are significant and must be preserved |
| Phone number `0901234567` | Not used for addition/subtraction; leading zero matters |
| Postal code `01234` | Leading zero is part of the identifier |
| SKU `00042-A` | May combine letters, digits, and case sensitivity |
| Customer code | May be non-contiguous and carry no numeric semantics |
| Version `1.10` | Not equivalent to decimal `1.1` under version comparison rules |

If you force account code `001234` into an `Integer`, the value becomes `123` (or `1234`); the original information is lost and cannot be reliably recovered. Create **AccountId**, **PhoneNumber**, or **PostalCode** types when specialized behavior is needed, rather than treating them as arithmetic numbers simply because they contain digits.

## 7. Designing Safe Converters

A long-lived converter should have these qualities:

1. **Explicit contract:** document accepted formats, whitespace, casing, locale, and aliases.
2. **Deterministic conversion:** the same input and rules yield the same output.
3. **Side-effect free:** no database writes, remote service calls, or application state mutations.
4. **Clear errors:** invalid values must raise an error instead of returning a default value.
5. **Data preservation:** normalize only differences confirmed by the contract to be insignificant.
6. **Thread safety:** converters do not store per-call temporary data in mutable fields.
7. **Independently testable:** test valid inputs, invalid inputs, and edge cases directly.

If legacy input formats must be supported, define aliases explicitly:

~~~java
import java.util.Locale;

enum Environment {
    DEV, STAGING, PROD
}

static Environment parseEnvironment(String source) {
    return switch (source.strip().toLowerCase(Locale.ROOT)) {
        case "dev", "development" -> Environment.DEV;
        case "staging", "stage" -> Environment.STAGING;
        case "prod", "production" -> Environment.PROD;
        default -> throw new IllegalArgumentException(
                "Environment must be dev, staging, or prod"
        );
    };
}
~~~

These aliases form part of the CLI contract. If legacy aliases need to be retired later, emit a deprecation warning before removal. Do not use fuzzy matching to auto-correct close values, as it can silently target the wrong environment or resource.

## 8. Common Input Normalization Mistakes

| Symptom | Cause | How to Fix |
|---|---|---|
| Account code loses leading zeros | Converted an identifier into an integer | Keep as a string or create a value object |
| User enters invalid boolean yet command still runs | `Boolean.parseBoolean()` treats any string other than `true` as `false` | Parse strictly and report an error |
| Monetary amount changes after stripping commas | Locale and decimal separator were unspecified | Publish numeric grammar or require an explicit locale |
| Monetary fraction changes unexpectedly | Converter performs rounding automatically | Keep `BigDecimal`; round in business step per policy |
| Day and month get swapped | Ambiguous format or machine locale used | Use ISO format or require an explicit pattern |
| Usernames stop being case-sensitive | Called `toLowerCase()` unconditionally | Apply case folding only when identifiers are defined case-insensitive |
| Converter accepts partial string | Parser did not validate the entire input | Parse the whole string and reject trailing characters |
| Input error triggers a default action | Caught exception and returned a fallback value | Preserve conversion error and show command correction guidance |
| Password is altered before authentication | Applied global `strip()` or Unicode normalization | Preserve exact input per authentication policy |
| Converter alternates between working and failing across commands | Stored previous call state in shared fields | Write stateless converters or ensure thread safety |

## 9. Testing Normalization and Conversion

Do not test only a single valid string. Test boundary cases as well and verify the converter leaves preserved data untouched.

For **DeploymentTargetConverter**, you can use the following cases:

| Group | Input | Expected Result |
|---|---|---|
| Canonical valid | `staging@ap-southeast-1` | Creates `staging` target |
| Valid with outer whitespace | `" staging@ap-southeast-1 "` | Normalizes per contract |
| Valid with different environment casing | `STAGING@ap-southeast-1` | Normalizes environment to `staging` |
| Non-existent environment | `stagng@ap-southeast-1` | Throws error |
| Wrong region casing | `staging@AP-SOUTHEAST-1` | Throws error |
| Missing region | `staging@` | Throws error |
| Extra separator | `staging@ap-southeast-1@extra` | Throws error |
| Empty string | whitespace | Throws error |

Test example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

import org.junit.jupiter.api.Test;

class DeploymentTargetConverterTests {

    private final DeploymentTargetConverter converter =
            new DeploymentTargetConverter();

    @Test
    void normalizesOnlyTheAllowedParts() {
        DeploymentTarget target =
                converter.convert(" STAGING@ap-southeast-1 ");

        assertThat(target.environment()).isEqualTo("staging");
        assertThat(target.region()).isEqualTo("ap-southeast-1");
    }

    @Test
    void rejectsUnknownEnvironment() {
        assertThatIllegalArgumentException()
                .isThrownBy(() -> converter.convert("stagng@ap-southeast-1"));
    }

    @Test
    void rejectsNonCanonicalRegion() {
        assertThatIllegalArgumentException()
                .isThrownBy(() -> converter.convert("staging@AP-SOUTHEAST-1"));
    }
}
~~~

Beyond unit tests for the converter, add command integration tests verifying Spring Shell uses the right **ConversionService**, passes **DeploymentTarget** into the method, and displays input errors when conversion fails. Test validation constraints separately after conversion. Finally, test the service to confirm business rules remain enforced.

A complete test suite should distinguish:

- Syntactically malformed string: converter rejects.
- Syntactically valid yet unconvertible string: converter rejects with an appropriate message.
- Convertible value violating constraints: Bean Validation rejects before command execution.
- Type-valid and constraint-valid value invalid under system state: application service rejects.
- Fully valid value: command calls service and returns result.

## 10. Decision Workflow Before Normalizing

Before adding `strip()`, `toLowerCase()`, separator stripping, or rounding, walk through these steps:

1. **Identify the data kind.** Is this a numeric value for math, a date/time, an identifier, display text, or an authentication secret?
2. **Publish the grammar.** Is whitespace allowed? Is it case-sensitive? What is the decimal mark? Are aliases supported?
3. **Choose the target type.** Use `Integer`, `BigDecimal`, `LocalDate`, `Instant`, an enum, or a value object matching the data's semantics.
4. **Normalize conditionally.** Ignore only differences explicitly defined as insignificant.
5. **Convert strictly.** Parse the entire string; reject trailing junk or ambiguous values.
6. **Validate.** Check structural constraints and bounds before execution.
7. **Check business rules.** Verify permissions and system state in the service.
8. **Audit when required.** When auditing is needed, preserve the raw value alongside the normalized value and applied rules.

Good normalization makes data consistent while preserving its exact meaning. Whenever a transformation could cause two distinct inputs to become the same value, that is a data-contract decision that must be published, tested, and reviewed as part of the CLI design.

## References

- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — declaring options/arguments and how Spring Shell maps command parameters.
- [Spring Shell 4.0.4 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html) — Bean Validation on command parameters before execution.
- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — registering bean-based and programmatic commands.
- [Spring Shell 4.0.4 API — MethodInvokerCommandAdapter](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html) — constructor accepting method, target bean, `ConfigurableConversionService`, and `Validator`.
- [Spring Framework 7 — Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) — `Converter`, `ConverterFactory`, `GenericConverter`, and `ConversionService`.
- [Java SE — BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html) — exact decimal numbers and scale.
- [Java SE — DateTimeFormatter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html) — formatting and parsing dates and times.
