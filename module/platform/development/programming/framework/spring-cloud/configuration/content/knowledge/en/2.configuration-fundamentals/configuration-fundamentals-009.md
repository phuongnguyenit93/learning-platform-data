# Distinguishing Missing Keys, Empty Values, and Default Values

In centralized configuration management, a property can appear across multiple files and sources: `application.yml`, service-specific files, profile-specific files, environment variables, or configuration fetched from Spring Cloud Config Server. To understand the final value an application receives, you must distinguish three commonly confused states: a key is not declared, a key is declared with an empty value, and a key has no explicit value so the application uses a default value.

This distinction directly affects configuration inheritance across profiles, overriding shared configuration, toggling features, and handling changes during refresh. Removing a YAML line, setting a string to `""`, and initializing a default value in Java can produce three different outcomes.

## 1. Three States to Distinguish

### Missing Key

If a property source does not declare a key, that source supplies no value for the property. When Spring searches for the property across multiple sources in precedence order, it continues checking lower-precedence sources. Only if no source supplies a value does the application fall back to its default mechanism or remain unset.

For example, the production profile file does not declare `checkout.retry-limit`:

```yaml
checkout:
  enabled: true
```

Omitting `retry-limit` from this file does not guarantee the property becomes `null` or `0`. A shared configuration file, an environment variable, or an application-level default can still supply that value.

### Empty Value

An empty value is a zero-length string value. In YAML, write it explicitly with quotes:

```yaml
checkout:
  banner: ""
```

In a `.properties` file, the equivalent notation is:

```properties
checkout.banner=
```

The key still exists, and its value is an empty string. When this value comes from a higher-precedence source, it can override a string from a lower-precedence source. The application receives `""`; it does not automatically revert to a default value simply because the string is empty.

For example, if shared configuration sets `checkout.banner` to `"Welcome"`, while the production file sets `checkout.banner: ""`, the production value intentionally clears the inherited banner text.

### Default Value

A default value is a fallback declared at some layer, such as:

- In a shared configuration file like `application.yml`.
- In an application's property declaration, such as a field initializer in a `@ConfigurationProperties` class.
- In a placeholder, such as `${checkout.retry-limit:2}`.
- In application business logic when no matching configuration is present.

A default value is used only when resolution finds no effective value according to that layer's rules. An explicitly declared value—including `false`, `0`, or an empty string—replaces the default value. Therefore, do not write checks like "if the value is false, use the default" when `false` is a valid configuration choice.

## 2. Example with Spring Cloud Config and Profiles

Suppose Config Server reads a Git repository with this structure:

```text
config-repository/
├── application.yml
├── order-service.yml
└── order-service-prod.yml
```

`application.yml` contains shared configuration across applications:

```yaml
checkout:
  banner: "Shared notice"
  retry-limit: 3
  enabled: true
```

`order-service-prod.yml` declares only the values production needs to change:

```yaml
checkout:
  banner: ""
  enabled: false
```

When `order-service` fetches configuration with the `prod` profile, you can read the per-property results as follows, assuming property sources are combined under normal Config Server rules:

| Property | Shared File | Production File | Expected Result |
|---|---|---|---|
| `checkout.banner` | `"Shared notice"` | `""` | Empty string overrides the shared value |
| `checkout.retry-limit` | `3` | Not declared | Inherits `3` from the shared source |
| `checkout.enabled` | `true` | `false` | `false` overrides the shared value |

The key point is that **omitting a key** and **declaring an empty string** have different meanings. If production omits `banner`, the shared configuration remains in effect. If production declares `banner: ""`, the application receives an empty value representing an explicit intent to clear the inherited content.

Config Server routes configuration by application name, profile, and repository label. Profiles select the file set matching the runtime context; labels select the Git revision to read. Selecting a profile or label does not turn a missing key into an empty string. The outcome still depends on the property sources Config Server and Spring Boot add to the environment and their precedence order.

## 3. Default Values in Spring Boot

You can set default values inside a `@ConfigurationProperties` class via field initializers:

```java
@ConfigurationProperties(prefix = "checkout")
public class CheckoutProperties {

    private String banner = "Default in-app notice";
    private int retryLimit = 2;
    private boolean enabled = true;

    public String getBanner() {
        return banner;
    }

    public void setBanner(String banner) {
        this.banner = banner;
    }

    public int getRetryLimit() {
        return retryLimit;
    }

    public void setRetryLimit(int retryLimit) {
        this.retryLimit = retryLimit;
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
```

If no property source supplies `checkout.retry-limit`, the initial value `2` is preserved. If configuration supplies `checkout.retry-limit: 5`, the binder assigns `5`. Similarly, `checkout.enabled: false` is an explicit value and replaces the default `true`.

For string properties, if configuration supplies `checkout.banner: ""`, the `banner` field is assigned the empty string. The initializer `"Default in-app notice"` is not used to replace an empty string. Keep this behavior in mind when using field initializers as defaults for `@ConfigurationProperties`.

Placeholders also support default syntax:

```java
@Value("${checkout.banner:Default notice}")
private String banner;
```

If `checkout.banner` is not resolved from any configuration source, the part after `:` is used as the default. If the property resolves to an empty string, the result remains an empty string. Placeholder defaults do not act as fallbacks for empty or whitespace-only strings.

## 4. Distinguishing Empty Strings from YAML Null

YAML has a common pitfall: leaving the value blank after `:` does not mean an empty string.

```yaml
checkout:
  banner: ""       # Empty string
  subtitle:        # Null value per YAML syntax
  footer: null     # Explicit null value
```

To represent an empty string, use `""` or `''`. Both `subtitle:` and `footer: null` represent null. In Spring Cloud Config's property source model, a null value does not prevent a lower-precedence property source from supplying a value. The resolver can treat null as absent when resolving properties. Therefore, do not use YAML null expecting it to clear a string declared in shared configuration.

If your goal is to override an inherited string with an empty string, declare it explicitly:

```yaml
checkout:
  banner: ""
```

If your goal is to disable a feature, use an explicit boolean value:

```yaml
checkout:
  banner-enabled: false
```

Do not use empty strings, null, or key deletion as a signal to disable a feature when the configuration model can express it clearly with `enabled: false`.

## 5. False, Zero, and Whitespace-Only Strings

Not every value that "looks like nothing" is a missing value:

| Value | Meaning |
|---|---|
| `false` | Valid boolean value, typically used to disable an option |
| `0` | Valid numeric value; domain meaning depends on the property |
| `""` | Intentional empty string |
| `"   "` | String containing whitespace, not an empty string |
| Not declared | Current property source does not supply the key |
| `null` | Null value; resolution depends on the property source and binder |

For example, `retry-limit: 0` may mean no retries are allowed. If the application automatically replaces `0` with a default of `3`, it disobeys the operator's configuration. Likewise, `enabled: false` must preserve its meaning of disabling the feature.

For strings that must contain text, an empty or whitespace-only string is usually invalid configuration. You can enforce this with Bean Validation:

```java
@NotBlank
private String paymentGatewayUrl;
```

`@NotBlank` verifies that the string is non-null and contains at least one non-whitespace character. `@NotEmpty` only requires a non-empty string or collection, so a string made solely of spaces can still pass. Choose constraints matching the property's semantics and validate when the application binds configuration.

For numeric or boolean properties where you must distinguish "not provided" from `0` or `false`, wrapper types such as `Integer` and `Boolean` represent the unset state more clearly than primitives. Even then, define defaults and validation explicitly rather than relying on Java's implicit primitive defaults like `0` or `false`.

## 6. How to Inspect the Effective Value

When a property receives an unexpected value, inspect in the following order:

1. Confirm the application name, profile, and label used by Config Client.
2. Check the shared file, application-specific file, and profile-specific file in Git.
3. Search for duplicate declarations in environment variables, JVM properties, command-line arguments, and other property sources.
4. Determine which source has higher precedence under Spring Boot's configuration and active Spring Cloud Config override options.
5. Distinguish missing keys, empty strings, null, `false`, and `0` at the exact source supplying the value.
6. Check defaults in `@ConfigurationProperties`, placeholders, or application logic; verify whether the default is actually being used or overridden by another source.

Spring Boot Actuator provides `env` and `configprops` endpoints to inspect the property environment and bound configuration when enabled. These endpoints can reveal sensitive property names or operational details, so restrict access and configure value masking appropriately. Never expose management endpoints publicly just for debugging convenience.

Do not rely on looking at a single YAML file to determine the final value. The same key can appear in multiple property sources, and precedence is also affected by how configuration is imported and any override settings. Always check the resolved value in the actual runtime environment.

## 7. What Happens When You Delete a Key or Set It Empty and Refresh?

Suppose `application.yml` provides `checkout.banner: "Shared notice"` and `order-service-prod.yml` previously set `checkout.banner: "Service-specific notice"`.

- If you delete the key from the production file, once the application receives the updated configuration, the shared value may return because the production file no longer provides an override.
- If you change the production value to `checkout.banner: ""`, the empty string overrides the shared value.
- If you set `checkout.banner: null`, do not expect null to erase the shared value under Spring Cloud Config's property source resolution.
- If you delete the key from every source, the application may fall back to defaults in `@ConfigurationProperties` or placeholders; if no default exists, the property becomes unset and validation or runtime usage may fail.

A new commit in Git does not automatically update running instances. Clients need a restart or an appropriate refresh workflow. Spring Cloud Bus can broadcast refresh notifications to multiple instances, but only beans and properties supporting the refresh mechanism update as expected. After refreshing, verify bound values and actual service behavior; do not assume every object in memory updates automatically.

When deleting a key, also consider whether the old value is still held inside a bean or cache. If the application uses `@RefreshScope`, verify the bean is actually recreated on refresh. If configuration was copied into self-managed objects or custom caches, implement an appropriate update mechanism.

## 8. Governance Conventions to Follow

- Use omitting a key to inherit from lower-precedence property sources or fall back to defined defaults.
- Use `""` when you intentionally want a string property to be empty and have verified application code handles that case.
- Use `false`, `0`, or explicit values for boolean and numeric choices; do not treat them as missing configuration.
- Do not rely on YAML null to erase an inherited value in Spring Cloud Config.
- Place defaults at an intentional layer, document whether defaults live in shared configuration files or application code, and avoid conflicting defaults.
- Use validation such as `@NotBlank`, `@Min`, or `@Max` for constrained properties; error messages should identify the configuration key without exposing secrets.
- When changing or deleting keys in Git, review impacts across other profiles, refresh behavior, fallbacks, and rollback before applying to production.

Distinguishing missing keys, empty strings, and default values enables teams to control configuration inheritance and overrides predictably. In Spring Cloud Config, an omitted key allows lower-precedence sources to supply a value, an empty string explicitly overrides an inherited string, and defaults apply only when no effective value exists. Understanding null, `false`, `0`, and refresh workflows ensures Git configuration is distributed consistently without unintended operational changes.
