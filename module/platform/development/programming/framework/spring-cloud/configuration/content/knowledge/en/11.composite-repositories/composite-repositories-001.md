# When to Combine Multiple EnvironmentRepositories

Spring Cloud Config Server retrieves configuration through an `EnvironmentRepository`. A single backend can read from Git, the filesystem, Vault, or another supported source. In a multi-application system, a single backend sometimes cannot satisfy every need: shared configuration lives in Git, a team's specific configuration sits in another repository, and secrets are managed in a secret store. In that case, Config Server can combine multiple `EnvironmentRepository` instances into a single `Environment` result via a **composite environment repository**.

A composite repository fits when configuration sources need to be distributed through the same API and the same application, profile, and label tuple. However, the more backends you combine, the more clearly priority order, accessibility, error handling, and configuration ownership must be defined.

## 1. What Is an EnvironmentRepository?

`EnvironmentRepository` is the server-side component in Config Server responsible for looking up configuration for a request. The client sends an application, profile, and label; the repository uses this information to locate matching property sources and return an `Environment`.

Some common backends:

| Backend | Data Source | Use Case |
| --- | --- | --- |
| Git | Git repository | Configuration with commit history, reviews, and branch/tag-based releases |
| Native | Filesystem or classpath | Local configuration, development environments, or configuration mounted into the server |
| Vault | HashiCorp Vault secret store | Secrets, credentials, and data requiring centralized access control |
| JDBC | Relational database | Configuration managed via database tables |
| SVN | Subversion repository | Systems still using SVN-based configuration management workflows |

Each backend has its own authentication mechanism, revision selection, and operational requirements. A composite repository allows multiple backends to contribute property sources to a single response instead of forcing all data into the same storage type.

## 2. When Should You Combine Multiple Repositories?

Combining multiple `EnvironmentRepository` instances is useful when there is a clear boundary between configuration groups:

1. **Shared configuration and service-team configuration:** one Git repository stores shared values; another repository stores configuration specific to the billing or inventory team.
2. **Application configuration and deployment-environment configuration:** Git stores reviewable configuration; a native repository supplies certain values mounted on the host or container.
3. **Regular configuration and secrets:** Git stores timeouts, feature flags, or non-sensitive endpoints; Vault supplies passwords, tokens, or credentials.
4. **Phased backend migration:** a new source can be added to the composite while the system gradually migrates off the old backend, provided precedence and key-collision behavior are controlled.
5. **Ownership separation:** teams can manage separate repositories with different read permissions and change lifecycles, while applications still query through a single Config Server.

Do not add a backend just to include one small configuration file if the benefit does not outweigh the operational cost. Every new repository introduces dependencies on networking, authentication, availability, monitoring, and error handling. If a source can be organized cleanly in an existing repository without breaking security or lifecycle boundaries, a single backend is usually easier to operate.

## 3. Enabling the Composite Environment Repository

To use a composite repository list, Config Server activates the `composite` profile and declares each backend under `spring.cloud.config.server.composite`.

Example combining two Git repositories and one native repository:

```yaml
server:
  port: 8888

spring:
  application:
    name: configuration-server
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/billing-config.git
            default-label: main
            clone-on-start: true
          - type: git
            uri: https://git.example.com/platform/shared-config.git
            default-label: main
            clone-on-start: true
          - type: native
            search-locations:
              - file:/etc/config-server/defaults
```

In this example:

- The first Git repository provides configuration specific to the billing team.
- The second Git repository provides shared configuration.
- The native repository provides default values available on Config Server's filesystem.
- `type` specifies the `EnvironmentRepository` type used by each entry.
- The remaining properties are configured per backend, such as `uri`, `default-label`, `clone-on-start`, or `search-locations`.

The `composite` profile tells Config Server to create a composite repository. Each item in the list is initialized according to its declared backend type. Ensure the corresponding dependency is present in the server application and each backend's configuration is valid.

## 4. Repository Order Determines Precedence

When multiple repositories provide the same key, the order of the sources determines which value takes precedence in the composite result. In the standard composite repository ordering, property sources from an earlier repository have higher precedence than property sources from a later repository.

Suppose three repositories return:

```yaml
# billing-config.git
acme:
  billing:
    connect-timeout: 4s
```

```yaml
# shared-config.git
acme:
  billing:
    connect-timeout: 2s
    currency: VND
```

```yaml
# native defaults
acme:
  billing:
    connect-timeout: 1s
    retry:
      max-attempts: 3
```

With the billing, shared, native declaration order in the previous example, the `connect-timeout` value from the earlier billing repository takes precedence. `currency` still comes from the shared repository because billing does not declare that key. `retry.max-attempts` comes from native because the two earlier sources do not provide this key.

Precedence order only matters when repositories provide the same key. It does not mean the entire content of an earlier repository wipes out keys that only exist in a later repository. Non-overlapping keys can still be merged into the `Environment`.

To avoid confusion, use a test key with different values in each repository, call the Config Server API, and inspect the `propertySources` order along with the corresponding values. Do not infer precedence solely from repository names or Git structure.

## 5. Keeping Application Boundaries with Patterns

In a multi-team system, not every repository needs to serve every application. Composite repositories support pattern configuration to restrict which applications a repository applies to. For example, a repository only serves applications whose names start with `billing-`:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/billing-config.git
            pattern: billing-*
          - type: git
            uri: https://git.example.com/platform/shared-config.git
```

Patterns help select repositories by application name. When multiple patterns can match the same application, verify the matching rules and actual results of the version in use. Do not treat patterns as a security boundary: repository read permissions must still be configured in Git/Vault, and Config Server must be protected with authentication, authorization, and network controls.

## 6. Labels and Compatibility Across Sources

With the Git backend, a label is usually a branch, tag, or commit. When a composite request carries a label, the participating Git repositories must be able to resolve that label. If one repository does not have the requested branch/tag or cannot check out the revision, the entire request may fail.

Therefore, when combining multiple Git repositories, standardize your label strategy:

- Create the same release branch or tag name across repositories that need synchronized releases.
- Record each repository's individual commit SHA if you need to reproduce the exact full configuration set.
- Verify read permissions and label checkout capability on all repositories before rollout.
- Define how to handle a repository that updates more slowly than the remaining repositories.

Not every backend shares Git's concept of a label. The native repository primarily reads from declared config locations; Vault or JDBC has its own way of partitioning data. Therefore, check each backend's semantics instead of assuming a label means the same thing across all sources.

## 7. What Happens When One Repository Fails?

By default, a composite repository typically treats an error from one member repository as a failure of the composite request. For example, if the shared Git repository works but the billing Git repository is unreachable, the composite request may fail even though part of the configuration can still be read.

In supported versions, you can configure `spring.cloud.config.server.fail-on-composite-error: false` to allow ignoring an error from one member repository and continuing with the remaining sources:

```yaml
spring:
  cloud:
    config:
      server:
        fail-on-composite-error: false
```

This choice directly affects configuration completeness. If the billing repository holds a required timeout or endpoint, ignoring its error could cause the application to receive a default value from another repository or miss a required property. When considering partial-continuation mode, clearly identify which backends can be skipped, which keys are required, how to detect responses missing a source, and how to alert on them.

Do not treat `fail-on-composite-error: false` as a safe automatic fallback mechanism. It can help some applications still receive configuration during degraded conditions, but it can also mask backend failures and alter final values. Test against your exact Spring Cloud Config version and use validation on the Config Client to reject configurations missing required properties.

## 8. Security When Combining Git and a Secret Store

A major reason to use a composite repository is to separate regular configuration from secrets. For example, Git can hold:

```yaml
acme:
  billing:
    endpoint: https://billing.internal.example
    connect-timeout: 4s
```

Vault or a secret manager supplies passwords and tokens for the application. This organization gives credentials their own access policies, auditing, and rotation. However, once Config Server aggregates the sources, the API response can still contain sensitive data. Composite does not automatically mask or protect secrets.

Principles to maintain:

- Grant separate read permissions for each repository and secret path.
- Use TLS and authentication between Config Client and Config Server, as well as between Config Server and backends.
- Never commit passwords, tokens, or private keys to Git.
- Never include secret values in logs, traces, sample responses, or diagnostic reports.
- Restrict Config Server endpoints by application and authorized client group.
- Review masking policies and access permissions on Actuator/management endpoints.

If multiple teams share one Config Server but have different secret permissions, verify authorization capabilities at the Config Server layer or deploy separate servers/repositories. Merging multiple backends into a single response does not automatically create per-client access boundaries.

## 9. Inspecting the Composite Response

After starting Config Server, call the endpoint for a representative application:

```bash
curl -i "http://localhost:8888/billing-api/prod/main"
```

Check the metadata fields and `propertySources`:

1. Do `name`, `profiles`, and `label` match the request?
2. Does `propertySources` include sources from all expected backends?
3. Do property source names help identify the repository or source location?
4. For overlapping keys, which repository comes first and which value is selected?
5. If a backend is disconnected, do the HTTP response and logs reflect the error or skipped source?
6. Is `version` provided; if there are multiple Git repositories, record each source's revision if metadata allows.

Example inspecting overlapping keys with `jq`:

```bash
curl -sS "http://localhost:8888/billing-api/prod/main" \
  | jq '.propertySources[] | {name, value: .source["acme.billing.connect-timeout"]}'
```

This command shows which source provides `acme.billing.connect-timeout` and the value at each source. Only share output after stripping sensitive information.

## 10. Procedure for Testing a Single Backend Failure

In an isolated test environment, you can verify composite behavior in sequence:

1. Set up at least two repositories with the same key but different values.
2. Call the endpoint while both backends are healthy; confirm property source order and winning value.
3. Disconnect one backend by stopping the test service or revoking the test credential.
4. Call the endpoint again and record the HTTP status, errors in logs, remaining property sources, and final value.
5. Repeat with `fail-on-composite-error` in default mode and in error-ignoring mode if supported by your version.
6. Restore the backend and confirm the next request contains all property sources.
7. Start a new Config Client and verify validation to ensure the application refuses to start with missing required configuration.

Do not perform network disconnections or credential revocations on production repositories. Use non-sensitive data, dedicated backends, and logs with credentials masked.

## 11. Trade-offs of Operating Composite

| Aspect | Benefit | Cost / Risk |
| --- | --- | --- |
| Separating data sources | Each configuration type uses an appropriate backend | More connections, credentials, and operational policies |
| Precedence order | Shared values can be overridden by specialized config | Easy to cause confusion when keys overlap without conventions |
| Multiple Git repositories | Teams have separate ownership and change history | More complex label/revision synchronization |
| Ignoring a single source error | Can preserve partial functionality | Returned config may be incomplete or change values unexpectedly |
| Separating secret store | Improves secret auditing and rotation | Config Server still needs secret access and must protect responses |

Composite also increases request latency if multiple backends must be accessed or refreshed. Measure response times, fetch counts, per-backend errors, and the rate of responses missing sources. Configure timeouts, retries, and circuit breakers according to each backend's capacity, while avoiding aggressive retries that amplify load when a repository is failing.

## 12. When to Use Composite vs. Separate Config Servers

Use composite when sources need to be merged for the same group of clients, can share an authentication policy, and have a clear precedence order. Use separate Config Servers or deployments when application groups need different access boundaries, require fault isolation, or have independent release lifecycles to the point where merging becomes hard to control.

Before adding a repository, answer:

- Which keys or data types does the new source provide?
- Do any keys overlap with existing sources, and which source must win?
- How are labels, profiles, and applications mapped in the new backend?
- What happens if the new backend is offline or returns incomplete data?
- Who owns the credentials, reviews changes, and handles incidents?
- Which clients are allowed to receive data from this source?

## 13. Implementation Checklist

- [ ] Business reason for needing multiple `EnvironmentRepository` instances is defined.
- [ ] `composite` profile is enabled and dependencies for each backend are added.
- [ ] Separate URI, search path, label, and credentials are declared for each source.
- [ ] Precedence order is defined and overlapping keys are verified with actual responses.
- [ ] Labels/revisions are standardized across Git repositories requiring synchronized releases.
- [ ] Behavior when a backend fails is decided; error-ignoring is not enabled without assessing missing config.
- [ ] Read permissions, TLS, secret store, and response protection are verified.
- [ ] Offline backend, missing-source response, and Config Client validation are tested.
- [ ] Per-backend logs, metrics, and alerts are set up.

Combining multiple `EnvironmentRepository` instances lets Config Server gather configuration from places with different lifecycles and purposes. The benefit only holds when the team controls precedence order, label compatibility, failure behavior, and access permissions. A well-designed composite repository makes the origin of every value clear and keeps configuration distribution across multiple Spring Boot applications consistent.
