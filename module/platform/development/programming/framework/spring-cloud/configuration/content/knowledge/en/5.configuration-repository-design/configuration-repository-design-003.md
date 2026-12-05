# Choosing YAML or Properties and Standardizing Key Naming Conventions

A Spring Cloud Config repository is typically managed in Git and read by multiple Spring Boot applications through Config Server. When a repository has many files, multiple profiles, and multiple teams making changes, the file format and key naming style directly affect how easily configuration can be searched, reviewed, reused, and operated.

Spring Boot supports both YAML and Java properties. Both formats can express the same set of properties, but their syntax and common pitfalls differ. What matters is choosing a clear convention for the repository, keeping key names consistent across files, profiles, and applications, and validating configuration using Spring Boot's own binding mechanism.

After this lesson, you will be able to:

- Compare YAML and `.properties` in terms of structure, readability, and editing risks.
- Express the same configuration group in both formats.
- Design key names with clear prefixes, kebab-case, and hierarchy.
- Organize shared files, application-specific files, profiles, and labels in a Git repository.
- Validate configuration with `@ConfigurationProperties` and an automated review workflow.

## 1. The Role of Format and Naming Conventions

YAML and properties are simply two ways of representing configuration data. When Spring Boot loads them, values are placed into `Environment` as property name/value pairs. Mechanisms such as `Environment`, `@Value`, and `@ConfigurationProperties` read properties from that environment regardless of whether the application wrote them in YAML or properties.

With Spring Cloud Config, Config Server reads files from the Git repository and returns property sources matching the application name, profile, and label requested by the Config Client. For example, a client might fetch configuration for `order-service`, profile `prod`, label `release-2026-11`. In that scenario, the same key naming convention must apply to both shared configuration and service-specific configuration.

You can visualize the flow as follows:

```mermaid
flowchart LR
    G["Git repository"] --> F["YAML or properties"]
    F --> S["Spring Cloud Config Server"]
    S --> C["Config Client: application/profile/label"]
    C --> E["Spring Environment"]
    E --> B["@ConfigurationProperties / @Value"]
    B --> A["Application code"]
```

Choosing a format helps teams standardize how files are written. Key naming conventions help teams standardize the meaning and placement of each property. These two decisions should be made together.

## 2. How Do YAML and Properties Differ?

| Criterion | YAML (`.yml` / `.yaml`) | Java properties (`.properties`) |
|---|---|---|
| Structure | Hierarchical via indentation | Flat, hierarchical via dots in key names |
| Readability of config groups | Strong when there are many nested groups | Easy to read for small files or short key lists |
| Lists | Written as sequences with leading dashes | Uses indices like `items[0]`, `items[1]` |
| Multiline values | Has block scalars `\|` and `>` | Requires escaping or line continuation |
| Editing risks | Wrong indentation, scalar typing, duplicate keys | Character escaping, line continuation, duplicate keys |
| Editing tools | YAML editors and YAML linters | Text editors, properties linters |
| Best suited for | Hierarchical configuration, groups, and lists | Flat, simple configuration needing direct syntax |

Neither format is universally better. YAML is generally easier to read when configuration has many nested groups or lists. Properties often suit short, flat key sets that are easy to grep. Both can express Spring Boot configuration; choose based on actual complexity and CI validation capabilities.

## 3. The Same Configuration in Both Formats

Suppose the order service needs a fulfillment endpoint, connection timeout, retry count, and a list of supported regions.

### YAML Format

```yaml
order:
  fulfillment:
    endpoint: "https://fulfillment.internal"
    connect-timeout: 2s
    retry:
      max-attempts: 3
      backoff: 500ms
    supported-regions:
      - "ap-southeast-1"
      - "ap-northeast-1"
```

YAML expresses parent-child relationships through indentation. The `order.fulfillment` group contains the endpoint, timeout, retry settings, and region list. When reading the file, operators can see the structure without repeating the prefix on every line.

### Properties Format

```properties
order.fulfillment.endpoint=https://fulfillment.internal
order.fulfillment.connect-timeout=2s
order.fulfillment.retry.max-attempts=3
order.fulfillment.retry.backoff=500ms
order.fulfillment.supported-regions[0]=ap-southeast-1
order.fulfillment.supported-regions[1]=ap-northeast-1
```

Properties represent the same data using full key names. This makes it easy to search for a specific key and works well for flat configuration files. For lists, element indices must be specified in the syntax supported by the binder.

The two examples above have the exact same meaning to the binder when the configuration class declares the appropriate types. For instance:

```java
import java.net.URI;
import java.time.Duration;
import java.util.List;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "order.fulfillment")
public record FulfillmentProperties(
        URI endpoint,
        Duration connectTimeout,
        Retry retry,
        List<String> supportedRegions) {

    public record Retry(int maxAttempts, Duration backoff) {
    }
}
```

The configuration class must be registered with Spring, for example using `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(FulfillmentProperties.class)`. For production configuration, add validation for required values and valid bounds. If using validation annotations, the application needs a Bean Validation implementation dependency compatible with the Spring Boot version.

## 4. Key Naming Conventions

Key names should clearly describe the functional domain, component, and meaning of the value. A useful convention is hierarchical names in lowercase using kebab-case for each segment:

```text
<domain>.<component>.<setting-name>
```

Examples:

```text
order.fulfillment.endpoint
order.fulfillment.connect-timeout
order.fulfillment.retry.max-attempts
order.fulfillment.retry.backoff
order.fulfillment.supported-regions
```

### Use Prefixes by Functional Domain

Each configuration group should have a prefix representing its business domain or technical component—for example, `order`, `payment`, `inventory`, `notification`. Prefixes prevent collisions when multiple libraries or modules share generic names like `enabled`, `timeout`, or `endpoint`.

Avoid making prefixes unnecessarily deep when intermediate levels add no meaningful grouping. For example, `order.fulfillment.retry.max-attempts` has a clear structure; adding redundant intermediate levels makes keys long and awkward to use.

### Standardize on kebab-case

In configuration files, prefer canonical lowercase property names with words separated by hyphens:

- Use `connect-timeout`; do not mix `connectTimeout`, `connect_timeout`, and `connect-timeout` in the same repository.
- Use `max-attempts`; do not introduce alternate variants for the same meaning.
- Keep prefixes and spelling consistent across shared configuration, profile-specific configuration, and application-specific configuration.

Spring Boot provides relaxed binding to map several property name variants, but accepting multiple spellings is not a reason to create multiple aliases for the same setting. When overriding via environment variables, follow Spring Boot's conversion rules: dots become underscores, hyphens are removed, and names are uppercased. For example, `order.fulfillment.connect-timeout` maps to `ORDER_FULFILLMENT_CONNECTTIMEOUT`. For lists, element indices are placed between underscores. Always verify the final resolved value in the actual deployment environment. Consistent canonical names make searching, documentation, validation, and migrating configuration between YAML, properties, and other sources much easier.

### Name by Meaning, Not Current Location

Key names should describe a stable business or technical meaning. For example, `payment.gateway.endpoint` is much clearer than `payment.url1`. Avoid embedding hostnames, pod names, personal accounts, or temporary deployment details in key names unless they are genuinely part of the configuration contract.

Use clear boolean names like `enabled`, `read-only`, `require-signature`. Avoid double negatives like `disable-validation` when a positive name like `validation-enabled` expresses the intent more clearly. In code, reading `if (properties.validationEnabled())` is easier to reason about than interpreting a negated flag.

### Express Units and Data Types

The key name or data type should help readers understand what the value measures. For durations, prefer unit-qualified representations such as `2s`, `500ms`, `3m` and bind them to `Duration`. For sizes, specify units explicitly or use an appropriate type to avoid confusing bytes, KB, and MB. Never write a bare `2000` without clarifying whether it represents milliseconds, seconds, or some other limit.

If a library already supports `Duration` or `DataSize`, leverage Spring Boot's type conversion instead of parsing strings manually across business classes.

## 5. Specific Notes for Writing YAML

YAML is readable thanks to its indentation structure, yet the parser handles scalar types and special characters according to YAML rules. A few guidelines help prevent mistakes:

- Use spaces for indentation; never mix tabs and spaces.
- Sibling elements at the same level must align vertically.
- Do not declare duplicate keys within the same mapping.
- Quote values that must remain strings—especially identifiers with leading zeros or strings that could be interpreted as booleans, null, or numbers.
- Quote strings containing special characters such as `#` where it could start a comment, `:` followed by whitespace, or tokens with YAML syntax; ordinary whitespace inside a scalar does not strictly require quotes.
- Do not use `yes/no` or `on/off` for booleans; use explicit `true/false`.
- Choose block scalars `|` or `>` intentionally when storing multiline content; verify whether newlines are preserved or folded as expected.

For example, the identifier `00127` must be preserved as a string:

```yaml
customer:
  external-code: "00127"
  enabled: true
  description: "Channel #2: priority orders"
```

If quotes around a code with leading zeros are omitted, the parser may interpret it as a number and corrupt the identifier format. Similarly, a string like `null` needs quotes if the intended value is the four literal characters rather than a null value.

Do not overuse YAML anchors and aliases in configuration maintained by multiple teams. They can reduce repetition, but they make merged output harder to inspect and not all YAML tooling handles them identically. For critical configuration, prefer explicit and reviewable content.

## 6. Specific Notes for Writing Properties

Properties use one line per key and value. Either `=` or `:` can separate key and value; `#` or `!` at the start of a line marks a comment. Special characters and leading whitespace in keys or values follow specific escaping rules. A trailing backslash at the end of a line acts as a line continuation, so be careful when a value genuinely ends with a backslash.

Example:

```properties
# Connect to fulfillment service
order.fulfillment.endpoint=https://fulfillment.internal
order.fulfillment.connect-timeout=2s
order.fulfillment.retry.max-attempts=3
order.fulfillment.retry.backoff=500ms
```

Key reminders:

- Keep one key per line for clean diffs and reviews.
- Avoid defining the same key multiple times in the same file or across files of the same scope without a clear reason.
- Properly escape delimiters, leading spaces in values, `#`, or backslashes when they are literal data.
- Use index syntax for lists and verify that the binder preserves the intended element order.
- Do not add arbitrary whitespace into key names; keep canonical key names consistent.

Because properties lack indentation structure, large groups can become hard to read unless prefixes are well organized. When files grow long, use section comments by functional domain and keep keys sharing a prefix grouped together.

## 7. Organizing Files in Config Server's Git Repository

Spring Cloud Config typically uses filenames to select shared configuration, application configuration, and profile-specific configuration. A repository can be structured as follows:

```text
config-repo/
  application.yml
  application-prod.yml
  order-service.yml
  order-service-prod.yml
  inventory-service.yml
  inventory-service-prod.yml
```

Common meanings:

| File | Scope |
|---|---|
| `application.yml` | Default values shared across applications |
| `application-prod.yml` | Shared values when the `prod` profile is active |
| `order-service.yml` | Configuration specific to `order-service` |
| `order-service-prod.yml` | Configuration specific to `order-service` under the `prod` profile |
| `inventory-service.yml` | Configuration specific to `inventory-service` |

A Config Client identifies the application via `spring.application.name`, the profile via active profiles, and the label via the branch, tag, or commit it requests. Labels select the repository revision; profiles select the configuration set by environment or runtime mode.

You can use `.properties` with the same filename conventions, such as `order-service-prod.properties`. Within a repository, choose one standard format for files of the same scope. Avoid defining the same key redundantly in both `order-service-prod.yml` and `order-service-prod.properties`, as multiple sources may be loaded simultaneously and make it hard for operators to determine the final value. If you need to switch formats, migrate in a controlled manner and remove the old file after verification.

Do not place plaintext secrets in Git. Credentials should be supplied from a secret manager or an appropriate protection mechanism; if using Spring Cloud Config encryption, the decryption key must be managed separately from the configuration repository.

## 8. Adopting One Standard Across the Team

An effective convention must be concrete enough for authors and reviewers to apply identically. For example, a team can agree on:

1. Configuration files use YAML as the standard; use properties only when there is an explicit compatibility requirement.
2. Key names always follow canonical kebab-case and dot-separated hierarchy.
3. Each configuration group has a prefix based on functional domain or component name.
4. Lists use YAML sequences or properties indices in the same logical order.
5. Durations use unit suffixes such as `ms`, `s`, `m`; values are bound to typed fields.
6. String values that could be parsed as other types must be quoted.
7. Every key has a clear owning source; avoid duplicating keys between shared and application-specific files unless overriding intentionally.
8. Configuration changes are reviewed like source code changes: with designated owners, syntax checks, and profile impact checks.

If an organization chooses properties instead of YAML, all principles regarding prefixes, kebab-case, data types, profiles, and ownership remain unchanged. Only the representation of hierarchy and lists changes.

## 9. Consistency Checks Before Merging

Do not rely solely on files looking right to the eye. A pipeline can validate multiple layers:

- **Syntax checks:** parse YAML or properties to catch bad indentation, escaping, and structure.
- **Duplicate key checks:** detect keys defined multiple times in the same file or across overlapping-scope files.
- **Convention checks:** flag keys not in kebab-case, invalid prefixes, or keys without an owner.
- **Type and value checks:** bind configuration into `@ConfigurationProperties` and use validation for required values, retry bounds, timeouts, and endpoints.
- **Profile checks:** boot application contexts with key profiles such as `dev`, `staging`, `prod` to catch missing keys or unexpected overrides.
- **Config Server output checks:** call the endpoint by application/profile/label in a test environment and confirm property sources contain expected values.

For example, you can use a validated configuration class:

```java
import java.net.URI;
import java.time.Duration;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "order.fulfillment")
@Validated
public record FulfillmentSettings(
        @NotNull URI endpoint,
        @NotNull Duration connectTimeout,
        @NotNull @Valid Retry retry,
        @NotEmpty List<String> supportedRegions) {

    public record Retry(
            @Min(1) int maxAttempts,
            @NotNull Duration backoff) {
    }
}
```

This Java class matches the YAML and properties structure from earlier: `retry.max-attempts`, `retry.backoff`, and `supported-regions` bind into nested fields and the list. When using validation annotations, the application needs a Jakarta Bean Validation implementation, typically added via `spring-boot-starter-validation`.

## 10. Common Design Mistakes

| Issue | Consequence | Fix |
|---|---|---|
| Each application invents its own key names | Hard to share and search configuration | Standardize prefixes and canonical key names |
| Mixing camelCase, snake_case, and kebab-case | Increases confusion during reviews and source migration | Use kebab-case in configuration files |
| Using generic names like `timeout` across domains | Easy collisions and unclear context | Add a prefix such as `payment.gateway.timeout` |
| Invalid YAML indentation or duplicate keys | Parser failures or silent unintended overrides | Use formatters, linters, and duplicate-key checks |
| Invalid escapes or continuations in properties | Resolved value differs from intended content | Check special characters and keep one key per line |
| Same key in both YAML and properties | Hard to explain the final resolved value | Pick one standard format and remove duplicate definitions |
| Profile-specific config missing required keys | Runtime failures or unsafe defaults | Use validation and test each profile |
| Using plain strings for timeouts or sizes | Comparisons and calculations break easily | Bind to `Duration` or `DataSize` |
| Storing plaintext secrets in Git | Credential leakage | Use a secret manager or encryption with separate key management |

## 11. Self-Check

1. When is YAML easier to maintain than properties? When are properties the right choice?
2. How do the YAML and properties examples in this lesson represent the list of supported regions?
3. Why should you name a key `order.fulfillment.connect-timeout` instead of `timeout`?
4. Does relaxed binding mean a team should use multiple spellings for the same key? Why or why not?
5. In a Config Server repository, how does `application-prod.yml` differ from `order-service-prod.yml` in configuration scope?
6. Why should the same key not exist simultaneously in both YAML and properties files of the same scope?
7. What checks should be run before merging a configuration change?

Pick a real service configuration group, write it in both YAML and properties, and compare readability, diffs, and validation. Then standardize on one format for the repository, apply canonical kebab-case to all keys, and test binding across every profile the service deploys with.
