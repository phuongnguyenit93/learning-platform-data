# Multi-Document YAML and `spring.config.activate.on-profile`

A Spring Boot application typically has default configuration alongside values that need to change across environments such as `development`, `staging`, or `production`. You can split each environment into a separate file, or place multiple YAML documents inside the same file and declare activation conditions so Spring Boot loads only the documents matching the active profiles.

Spring Boot supports the second approach through multi-document YAML syntax and the `spring.config.activate.on-profile` property. This organization keeps related settings together in one file, reduces the number of files to manage, and makes the activation condition for each property group explicit. To use it effectively, you need to understand YAML document boundaries, how profiles are activated, and precedence order when multiple sources declare the same property.

## 1. What Is Multi-Document YAML?

A typical YAML file contains a single document. YAML allows multiple consecutive documents inside the same file; the `---` separator at the beginning of a line starts a new document. Each document can hold an independent YAML mapping tree and values.

Example:

```yaml
app:
  name: order-service
  timeout: 2s
---
app:
  name: inventory-service
  timeout: 3s
```

The snippet above contains two YAML documents. When read as a Spring Boot configuration file, these documents become distinct property sources processed by Spring Boot according to order and activation conditions. The `---` marker must appear at the start of the line, not indented as a child property.

In a Spring Boot configuration file, each document typically represents a configuration layer:

- The first document contains shared default values.
- Subsequent documents contain values that apply only when a condition is met.
- Multiple conditional documents can exist in the same file.

YAML also allows `...` to end a document, though Spring Boot configuration normally only needs `---` to start the next document. There is no need to insert `...` between sections.

## 2. Activating Documents by Profile

The `spring.config.activate.on-profile` property declares the profile expression required by the current document. If the expression matches the active profiles, the document is included in configuration loading; if it does not match, the properties in that document are not applied.

Example `application.yml` file:

```yaml
server:
  port: 8080

logging:
  level:
    root: INFO
---
spring:
  config:
    activate:
      on-profile: staging

server:
  port: 8081

logging:
  level:
    root: DEBUG
---
spring:
  config:
    activate:
      on-profile: production

server:
  port: 8080

logging:
  level:
    root: WARN
```

When neither `staging` nor `production` is active, the first document supplies port `8080` and log level `INFO`. When the `staging` profile is active, the staging document is loaded and overrides matching keys with port `8081` and log level `DEBUG`. When the `production` profile is active, the production document sets the log level to `WARN`.

The activation property lives inside the conditional document itself. Because the first document has no `spring.config.activate.on-profile`, it serves as the default configuration. Subsequent documents declare which profiles they apply to.

`spring.config.activate.on-profile` is used with Spring Boot Config Data starting in Spring Boot 2.4. Projects on older versions should check the migration guide and syntax for their version; do not copy newer syntax into an older application without verifying compatibility.

## 3. Selecting Active Profiles

Document conditions are evaluated only against the application's active profiles. Profiles can be activated from multiple Spring Boot configuration sources, for example:

**In the unconditional document of `application.yml`:**

```yaml
spring:
  profiles:
    active: staging
```

**Via an environment variable:**

```bash
SPRING_PROFILES_ACTIVE=staging
```

**Via a command-line argument:**

```bash
java -jar order-service.jar --spring.profiles.active=staging
```

In practice, deployment environments typically choose profiles using environment variables or launch arguments. This lets the same packaged artifact run across multiple environments without modifying the configuration file bundled inside the application.

Note: `spring.profiles.active`, `spring.profiles.default`, `spring.profiles.include`, and `spring.profiles.group` must only be declared in profile-independent documents. Do not place these properties inside a document already activated by `spring.config.activate.on-profile` or inside a profile-specific file. Conditional documents provide properties for selected profiles; they do not modify the list of active profiles themselves.

## 4. Profile Expressions

`spring.config.activate.on-profile` supports expressions so a document can be activated based on one or more conditions. Common operators:

| Syntax | Meaning | Example |
|---|---|---|
| Profile name | Matches when that profile is active | `staging` |
| `!` | Negates the condition | `!test` |
| `&` | Both conditions are true | `production & eu-west` |
| `|` | Either condition is true | `staging | development` |
| `(...)` | Groups conditions to express logical precedence | `production & (eu-west | eu-central)` |

Example enabling a configuration group only for production in one of two regions:

```yaml
---
spring:
  config:
    activate:
      on-profile: "production & (eu-west | eu-central)"

app:
  payment:
    strict-validation: true
```

Quote complex expressions for readability and to avoid YAML syntax ambiguity. When combining `&` and `|`, use parentheses to make condition grouping explicit. An expression only decides whether a document is activated; it does not create profiles or replace profile settings in the deployment environment.

## 5. Application Order and Property Overrides

Multiple YAML documents can declare the same property. When multiple documents are loaded, a later document can override values from an earlier document. For example:

```yaml
app:
  request-timeout: 2s
  retry-count: 2
---
spring:
  config:
    activate:
      on-profile: production

app:
  request-timeout: 5s
```

With the `production` profile, `app.request-timeout` becomes `5s`, while `app.retry-count` remains `2` because the production document does not redeclare that property. Overrides occur per property, meaning the entire `app` mapping from the earlier document is not discarded.

Ordering within a multi-document file is only part of the overall precedence rules. Spring Boot also processes profile-specific files, imported configuration, environment variables, command-line arguments, and other property sources. The exact precedence depends on the source type and load location. Do not deduce a final value solely by reading one YAML file if the application also receives configuration from elsewhere.

Practical guidelines:

- Put shared default values in the first document.
- Override only the properties that actually differ in conditional documents.
- Use profile-specific files such as `application-production.yml` when you prefer separate files; Spring Boot supports both separate files and multi-document files.
- Check the effective property sources when multiple configuration layers exist, especially when combining local configuration with Spring Cloud Config.

## 6. Combining with Spring Cloud Config

In a multi-application system, Spring Cloud Config Server can read configuration from Git and serve it to Config Clients. A client sends its application name, profile, and label to request the matching configuration set. These concepts relate to multi-document YAML but serve different roles:

| Component / Concept | Role |
|---|---|
| YAML document (`---`) | Splits one file into multiple configuration documents |
| `spring.config.activate.on-profile` | Profile condition to activate a document in Config Data |
| Profile | Selects configuration variants by environment or runtime purpose |
| Application name | Selects application-specific configuration, such as `order-service` |
| Label | Selects a configuration version in the backend, typically a Git branch, tag, or commit |
| Config Server | Reads the backend and supplies property sources to clients |

For example, a Git repository may organize files as:

```text
config-repo/
├── application.yml
├── order-service.yml
├── order-service-staging.yml
└── order-service-production.yml
```

With this structure, Config Server can distribute shared configuration as well as application- and profile-specific configuration. If you choose multi-document YAML instead of separate files, verify how your Spring Cloud Config version reads, filters, and returns those documents to clients. Spring Boot Config Data's local document activation and Config Server's process of building an Environment from Git are two distinct steps in the loading pipeline; verify behavior against the actual server and client versions in use.

In particular, do not confuse `spring.config.activate.on-profile` with the profile in a Config Server request. The request profile determines which configuration set Config Server looks up for the client; the `on-profile` condition describes when a YAML document is activated by profile in Config Data processing. The two mechanisms are related, but they should not be treated as the same property or the same processing layer.

## 7. Common Errors

| Error | Cause | Fix |
|---|---|---|
| Environment-specific document is not loaded | Conditional profile is not active or name is misspelled | Check `spring.profiles.active`, environment variables, and the `on-profile` expression |
| Default property is overridden unexpectedly | Multiple documents or property sources declare the same key | Check document order and higher-precedence configuration sources |
| Placing `spring.profiles.active` in a conditional document | Active profile setting declared inside a profile-specific document | Move active/include/group declarations to an unconditional document or launch settings |
| `---` does not split documents as expected | Separator is indented or file is not loaded as YAML Config Data | Place the separator at the start of the line and check file name/location |
| Behavior differs between local machine and Config Server environment | Client also receives values from env vars, CLI args, or server | Inspect all property sources and verify behavior on the exact Spring Boot/Spring Cloud versions |
| Hard-to-read profile expression | Combining multiple operators without grouping conditions | Use parentheses and quotes to clarify intent |

An effective diagnostic workflow is to verify the active profiles first, then check which documents match the condition, and finally identify the highest-precedence source supplying the property under inspection. You can use Actuator `env` or `configprops` in development environments to observe configuration sources, but these endpoints can expose sensitive details and must be secured in deployments.

## 8. Complete Multi-Environment Example

Suppose `order-service` needs shared default timeouts, verbose logging in staging, and stricter production limits. You can write a single `application.yml` file as follows:

```yaml
# Default document
spring:
  application:
    name: order-service

app:
  checkout:
    timeout: 2s
    max-retries: 2

logging:
  level:
    root: INFO
---
# Applies only in staging
spring:
  config:
    activate:
      on-profile: staging

app:
  checkout:
    timeout: 5s

logging:
  level:
    root: DEBUG
---
# Applies only in production
spring:
  config:
    activate:
      on-profile: production

app:
  checkout:
    timeout: 2s
    max-retries: 1

logging:
  level:
    root: WARN
```

Expected results:

| Active Profile | `app.checkout.timeout` | `app.checkout.max-retries` | `logging.level.root` |
|---|---:|---:|---|
| Neither `staging` nor `production` | `2s` | `2` | `INFO` |
| `staging` | `5s` | `2` | `DEBUG` |
| `production` | `2s` | `1` | `WARN` |

When deploying to staging, the platform sets `SPRING_PROFILES_ACTIVE=staging`; when deploying to production, it sets `SPRING_PROFILES_ACTIVE=production`. The application uses the same configuration file and artifact, while conditional documents supply the environment-specific differences.

In this example, database passwords, tokens, and private keys are not placed in the YAML documents. Those values must come from an appropriate secret management source. Profile configuration only selects which environment settings the application uses; it is not an access control mechanism for secrets.

## 9. Learning Outcomes

After this lesson, learners should be able to:

- Explain how a single YAML file can hold multiple documents and the role of the `---` separator.
- Write default documents and conditional documents using `spring.config.activate.on-profile`.
- Activate profiles via configuration, environment variables, or command-line arguments.
- Read and write profile expressions using negation, AND, OR, and grouping parentheses.
- Explain how later documents override matching keys and why all property sources must be considered.
- Distinguish YAML documents, profiles, application names, and labels when working with Spring Cloud Config.
- Diagnose cases where a document is not activated or a property is unexpectedly overridden.

**Self-Check:** With the example file above, if `SPRING_PROFILES_ACTIVE=staging`, determine the final values for timeout, retry count, and log level. Then switch to `production` and explain why `max-retries` changes while `timeout` returns to `2s`. If another environment variable also sets `APP_CHECKOUT_TIMEOUT`, check the precedence order of that configuration source before concluding which value the application receives.
