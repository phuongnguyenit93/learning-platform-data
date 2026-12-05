# Documenting Configuration Keys and Maintenance Responsibilities

A Git configuration repository can hold hundreds of keys consumed by multiple Spring Boot applications. When a value changes, teams need to know what that key means, which applications read it, which environments are affected, who has permission to edit it, and how to verify the result. If maintenance relies solely on reading key names or inspecting each service's source code, it quickly becomes dependent on tribal knowledge and can lead to out-of-scope edits.

Therefore, designing a Spring Cloud Config repository must be paired with key documentation and defined maintenance responsibilities. Config Server serves property sources by application, profile, and label; team documentation supplies the context that YAML files alone cannot fully express—such as business/technical purpose, owner, sensitivity level, change workflow, and rollback plan.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why configuration keys need documentation in a shared repository.
- Identify the fields to record for each key: purpose, data type, unit, default value, scope, profile, source, sensitivity, and change impact.
- Design naming conventions and documentation structure so maintainers can locate keys and understand how to use them.
- Distinguish business owners, application owners, the platform team, and secret administrators.
- Establish workflows for reviewing, validating, releasing, refreshing, rolling back, and deprecating keys.
- Keep documentation synchronized with source code and deployed configuration versions.

## 2. Why Document Configuration Keys?

A key name like `payment.gateway.timeout` may suggest its purpose, yet it does not tell you whether the timeout is measured in milliseconds or seconds, which values are valid, which services consume it, or who is authorized to change it. Even a well-named key can be misused without contextual information.

Good documentation helps teams:

- **Onboard quickly:** newcomers know what a key controls and where it is configured.
- **Edit within the right scope:** authors see which applications, profiles, and environments are impacted.
- **Reduce contention:** teams know who owns a key and who must review changes.
- **Operate predictably:** on-call engineers understand valid ranges, refresh impact, and rollback steps.
- **Control secrets:** documentation states whether a key is sensitive and how to obtain its value without exposing the secret.
- **Support auditing:** keys can be traced to commits, tickets, approvers, and change history.

Spring Cloud Config does not automatically generate a complete catalog of every key's meaning and owner. Config Server delivers configuration; project teams must build and maintain the accompanying documentation and governance workflow.

## 3. Information to Include in Key Documentation

Each critical key should be described using a consistent set of fields. Not every key needs its own page; you can use a catalog table, per-application READMEs, or documentation auto-generated from metadata. What matters is that required fields are discoverable and updated alongside configuration changes.

| Documentation Field | What to Record | Illustrative Example |
| --- | --- | --- |
| Key name | Full hierarchical key name | `platform.http.read-timeout` |
| Purpose | Which behavior the key controls | Read timeout for internal HTTP calls |
| Consuming applications | Client names that read the key | `order-service`, `payment-service` |
| Scope | Shared, application-specific, or environment-specific | Shared default, overridable per service |
| Data type | Type bound and expected by the application | `Duration` |
| Unit / format | How the value is formatted | `2s`, `500ms` |
| Default value | Default in repository or in code | `5s` in `application.yml` |
| Required | Whether the application can run without the key | Yes, must be supplied in production |
| Valid range | Bounds and accepted values | Greater than `0`, at most `30s` |
| Profile / label | Applicable source or version | `application.yml`, `order-service-prod.yml`, release label |
| Provisioning source | Git, environment variable, secret manager, or deployment platform | Git for ordinary values; secret manager for tokens |
| Sensitivity | General internal, restricted, or secret | Non-sensitive |
| Owner | Team responsible for semantics and changes | Platform team |
| Reviewers | Group required to approve changes | `order-service` owners |
| Impact | Behavior that changes upon update | Increases wait time and request processing duration |
| Application mode | Startup-only or refreshable | Refreshable if consuming component supports it |
| Verification | How to validate a proper value | `Duration` validation and HTTP client tests |
| Lifecycle status | Active, deprecated, or removed | Active |

For simple keys, a single table row may hold enough information. For sensitive or high-impact keys, provide fuller details on provisioning, access control, rollout plans, and rollback.

### Default Value vs. Effective Value

Documentation should distinguish:

- **Repository default value:** the value declared in `application.yml` or another configuration file.
- **In-code default value:** the fallback value set by the application when the property is not provided.
- **Effective value:** the result after Spring Boot merges all property sources—including remote configuration, local files, environment variables, and other sources in actual precedence order.

These three values can differ. If documentation states a single value without specifying which kind it is, operators may misread what is actually running. For critical keys, document both the source and how to inspect the effective value.

## 4. Key Naming Conventions

Key names should express structure and semantics rather than merely mirroring variable names inside one Java class. A common convention is lowercase segments separated by dots:

```text
<domain>.<component>.<property>
```

Example:

```yaml
platform:
  http:
    connect-timeout: 2s
    read-timeout: 5s

payment:
  gateway:
    base-url: https://sandbox.example.invalid
    retry-count: 2

order:
  inventory:
    max-connections: 20
```

Conventions should standardize the following points:

- Use meaningful group names such as `platform`, `payment`, `order`, or the corresponding domain name.
- Use property names that convey purpose, such as `read-timeout` rather than `timeout2`.
- Add unit suffixes when helpful to prevent confusion, or standardize on a unit-aware type such as `Duration`.
- Do not encode environments into key names when profiles already serve as the separation dimension—for instance, avoid creating `payment.prod.base-url` alongside `payment.gateway.base-url` without a clear reason.
- Never reuse the same key name for two different meanings across applications.
- Keep names stable; if a rename is necessary, treat it as a configuration contract change with a migration plan.

Spring Boot supports relaxed binding when mapping properties to typed configuration. Even so, the repository should keep a single consistent style—usually kebab-case in YAML—so searching and reviewing stay straightforward.

## 5. Linking Keys to the Repository Structure

Documentation should make clear where a key is declared and why it belongs in that scope. Example repository structure:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

Reference convention:

- `application.yml`: technical defaults that are genuinely shared.
- `application-{profile}.yml`: shared values across applications for a given profile.
- `{application}.yml`: configuration specific to one application, applied across profiles unless overridden.
- `{application}-{profile}.yml`: application-specific configuration in a specific profile.

In key documentation, record the corresponding file path, profile, and consuming application. If the same key appears in multiple files, explain the override intent clearly. Never merely write “configured in Git,” because that does not help maintainers locate the exact source.

Example compact catalog:

| Key | Source File | Profile / Scope | Notes |
| --- | --- | --- | --- |
| `platform.http.read-timeout` | `application.yml` | Shared | Technical default |
| `order.inventory.max-connections` | `order-service.yml` | `order-service`, all profiles | Can be overridden if an environment needs different limits |
| `payment.gateway.base-url` | `payment-service-dev.yml`, `payment-service-prod.yml` | Profile-specific | Sandbox and production endpoints |

Config Server returns property sources by application name, profile, and label. Labels select the repository version; release documentation should record the label or commit used in an environment so configuration state can be reproduced.

## 6. Documenting Precedence Order and Overrides

A key may be declared in multiple sources. Documentation should specify which location is the authoritative baseline, where overrides are permitted, and who has authority to make changes.

Document at least:

1. Which file holds the baseline value.
2. Which applications/profiles are allowed to declare a different value.
3. Which sources are allowed to override which under the current client configuration.
4. How to inspect property sources and the effective value.
5. Who approves changes with a broad blast radius.

For example, `platform.http.read-timeout` defaults to `5s` in `application.yml`; `order-service.yml` might set `3s` due to how it calls inventory. If a production profile requires `8s`, documentation must state that the override is intentional, who owns it, and which tests justify the value.

Do not describe one universal precedence order as an immutable law across every application. Property source order depends on Config Server's response, the Spring Boot/Spring Cloud version, and the Config Client's override policy. When conflicts arise, inspect the Config Server endpoint and the sources inside the client's `Environment` using secured diagnostic tools.

## 7. Sensitivity Classification and Documenting Secrets

Documentation must tell operators whether a key holds sensitive data. Teams can standardize on three levels:

| Level | Meaning | Handling |
| --- | --- | --- |
| General internal | Non-secret technical values | Store in Git under repository access permissions |
| Restricted | Values that may reveal architecture or operational details | Limit readership; avoid printing in logs or public docs |
| Secret | Passwords, tokens, private keys, credentials | Store in a secret manager or approved secret mechanism; never write real values in docs or Git |

For secret keys, documentation should record only:

- The reference name or secret name—never the actual value.
- Which secret management system supplies the value.
- Which applications or identities are allowed to read it.
- The owner/team and the access request workflow.
- The rotation cadence and how to respond when a secret is exposed or expires.
- How the application receives the value, such as an environment-resolved placeholder or secret manager integration.

Safe documentation example:

| Configuration Key | Reference | Source | Read Access |
| --- | --- | --- | --- |
| `spring.datasource.password` | `secret/orders/database-password` | Platform secret manager | `order-service` identity |
| `payment.gateway.api-key` | `secret/payments/gateway-api-key` | Platform secret manager | `payment-service` identity |

Never put real secret values in examples, screenshots, build logs, tickets, or review comments. Marking a key as “secret” in documentation does not by itself protect the value; access controls and distribution mechanisms must be enforced in the live systems.

## 8. Defining Owners and Maintenance Responsibilities

Every critical key needs an owner responsible for its meaning and value correctness. Responsibilities can be divided as follows:

| Role | Primary Responsibilities |
| --- | --- |
| Application owner | Defines which keys the application needs, valid value ranges, and impact on application behavior |
| Platform / SRE team | Maintains Config Server, Git integration, repository conventions, access permissions, and distribution reliability |
| Business owner | Approves values reflecting business policies or quotas |
| Security team | Defines classification rules, access grants, rotation, and secret incident response |
| Repository maintainer | Keeps documentation, file structure, change history, and review workflows consistent |
| Change approver | Evaluates risk, impact scope, and test evidence before merging |

One person may wear multiple hats in a small team, yet responsibilities must be explicitly assigned. Never leave a critical shared key in an “unowned” state, because during an incident nobody will know who can confirm its intended value and impact.

### Example Responsibility Matrix

| Activity | Application Owner | Platform / SRE | Security | Business Owner |
| --- | --- | --- | --- | --- |
| Define application timeout key | Accountable / Responsible | Consulted | — | — |
| Change shared config across multiple services | Consulted | Accountable / Responsible | — | May be consulted |
| Change access secret | Consulted | Coordinates distribution | Policy owner | — |
| Change business quota/limit | Coordinates testing | Supports distribution | — | Approval owner |
| Update docs after changing a key | Owns application section | Owns repository section | Updates secret section | Updates business meaning |

This matrix is a reference template. Teams should tailor it to their organization and clearly designate final approvers in the repository or change management workflow.

## 9. Documenting Data Types, Units, and Constraints

A key name and an example value are not enough to specify how an application uses a property. Documentation must state the data type and unit—especially for measurements, durations, capacities, ratios, and limits.

Example:

| Key | Type | Unit | Example Constraint |
| --- | --- | --- | --- |
| `platform.http.read-timeout` | `Duration` | seconds or milliseconds | Greater than `0`, at most `30s` |
| `order.inventory.max-connections` | `Integer` | connection count | Between `1` and `200` |
| `payment.gateway.retry-count` | `Integer` | retry attempts | Between `0` and `5` |
| `platform.feature.new-checkout-enabled` | `Boolean` | none | `true` or `false` |

If documentation states `timeout=5000` without specifying a unit, one reader may assume 5 seconds while another component treats it as 5 milliseconds. Prefer unit-aware types such as `Duration` and express values clearly in YAML, such as `5s` or `500ms`.

With typed configuration, teams can use `@ConfigurationProperties` and validation to verify data at application startup:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "platform.http")
public record HttpProperties(
        Duration connectTimeout,
        Duration readTimeout) {
    public HttpProperties {
        if (connectTimeout == null || connectTimeout.isZero() || connectTimeout.isNegative()) {
            throw new IllegalArgumentException("connect-timeout must be positive");
        }
        if (readTimeout == null || readTimeout.isZero() || readTimeout.isNegative()) {
            throw new IllegalArgumentException("read-timeout must be positive");
        }
    }
}
```

The example uses a compact constructor to check directly that `Duration` is greater than 0. If using Jakarta Bean Validation, write an appropriate constraint validator for `Duration`; do not apply `@Positive` directly because that constraint targets supported numeric types rather than `Duration`. Actual bounds must fit the application and be tested.

Documentation should link each key to its configuration class or consuming component if that helps maintainers locate where the value is bound and applied. Whenever a key is renamed, update the repository, configuration class, tests, and documentation together.

## 10. Specifying Impact and How Changes Take Effect

Not every key has the same impact when changed. Documentation should clarify:

- Which applications and instances read the key.
- Whether the new value affects open connections, pools, caches, or in-flight requests.
- Whether the application can pick up the new value via refresh or requires a restart.
- Whether the change can roll out incrementally across instance groups or requires system-wide synchronization.
- Which metrics, logs, or business behaviors to monitor after the change.
- Which configuration version serves as the rollback point.

For example, changing `platform.logging.level` can have a very different impact from changing `spring.datasource.url`. Some beans pick up new values after a refresh; existing database connections may require pool recreation or an application restart. Never state generically that “every key is refreshable.” Verify how the consuming component is implemented.

With Spring Cloud Bus, a refresh event can be broadcast to many clients. Documentation should specify which group of applications receives the event, what conditions beans require to update values, and which management endpoints may be invoked. Refreshing does not replace configuration review or approval.

## 11. Workflow for Changing a Key

A configuration change should pass through traceable steps:

1. **Create a request:** record the key, current and proposed values, rationale, affected applications/profiles, target timing, and requester.
2. **Identify owners:** locate the person responsible for key semantics and the authorized approver.
3. **Assess impact:** identify consuming clients, property source origin, sensitivity level, refresh capability, and failure risk if the value is invalid.
4. **Update configuration and documentation together:** edit the right files and update the key catalog, valid ranges, owner, profiles, and operational guidance.
5. **Review and validate:** run YAML checks, schema or validation checks, application tests, secret scanning, and impact-scope review.
6. **Release in a controlled way:** merge per workflow, select a label/commit, apply in a test environment first, then expand according to plan.
7. **Verify post-change:** inspect effective values, logs, metrics, health, and business behavior; confirm instances received the expected version.
8. **Record outcome:** log the commit, ticket, approver, refresh timestamp, and verification results.

For broad changes in `application.yml`, identify all applications that could receive that value. A shared value can cause unintended side effects in a service the author did not originally have in mind.

## 12. Managing Key Lifecycle: Adding, Renaming, and Deprecating

Configuration keys also have a lifecycle. Without lifecycle management, repositories accumulate stale keys, near-duplicate names, or properties that applications no longer read.

### Adding a New Key

- Define purpose, data type, unit, scope, and owner.
- Choose a safe default value or explicitly mark the key as required.
- Update `@ConfigurationProperties` classes, validation, and tests as needed.
- Add documentation and non-secret examples.
- Test behavior when the key is missing or has an invalid type.

### Changing a Value or Meaning

If only changing a value within its valid range, still assess impact and update operational notes. If the meaning or unit changes, treat it as a breaking contract change: introduce a new key or follow a transition plan instead of silently changing how the old key is interpreted.

### Renaming a Key

Renaming can prevent older applications from reading configuration. A safe transition approach is:

1. Add the new key and have the application support both old and new names during a transition phase.
2. Update the repository to supply the new key while keeping the old key as long as older application versions need it.
3. Deploy the application version reading the new key and monitor usage of the old key.
4. Confirm all clients have migrated to the new key.
5. Mark the old key deprecated, announce a removal milestone, and remove it after the transition period ends.

Do not delete the old key immediately upon editing source code if older application instances or versions are still running.

### Deprecating and Removing a Key

Documentation should record the `deprecated` status, reason, owner, replacement key/version, and target removal date. Before removing it, check source code, tests, dashboards, pipelines, operational scripts, and other applications that may still read the key. Once removed, clean up configuration declarations, bindings, validation, examples, and related documentation.

## 13. Keeping Documentation Synchronized with Git

Configuration documentation should live close to the configuration repository or in a place clearly linked to repository versions. It can be organized like this:

```text
config-repo/
├── README.md
├── docs/
│   ├── configuration-catalog.md
│   ├── ownership.md
│   └── change-process.md
├── application.yml
├── order-service.yml
└── payment-service.yml
```

This is a suggested layout; teams can use a single document or an internal documentation system. Either way, link documentation to the corresponding configuration commit or label so operators know which version's guide they are reading.

Practices that prevent documentation from going stale:

- Update keys and documentation in the same pull request.
- Use `CODEOWNERS` or an equivalent mechanism to require the right team to review critical files.
- Use a checklist or pull request template requiring reason, scope, secret classification, testing, and rollback notes.
- Automatically check whether declared keys are documented if the repository can extract metadata.
- Periodically scan for unreferenced keys and confirm with owners before deleting them.
- Record the last updated date or commit for catalogs subject to audit requirements.

Avoid maintaining two conflicting manual catalogs. If metadata lives in a structured source and documentation is generated automatically, clearly designate the source of truth and verify generated output in CI.

## 14. Key Documentation Template

The following template can be used in `configuration-catalog.md` or inside a pull request:

```markdown
### `payment.gateway.retry-count`

- **Purpose:** Number of retry attempts when the payment gateway returns a transient retryable error.
- **Applications:** `payment-service`.
- **Scope:** Application-specific; may vary by profile.
- **Source:** `payment-service.yml`, overridable in `payment-service-prod.yml`.
- **Type:** Integer.
- **Unit:** Number of retries after the initial attempt.
- **Default value:** `2`.
- **Required:** No; uses default if omitted.
- **Constraints:** From `0` to `5`.
- **Sensitivity:** General internal.
- **Owner:** Payment team.
- **Review:** Payment owner and operations team for production changes.
- **Impact:** Higher values can increase latency and request volume sent to the payment gateway.
- **Application mode:** Check refresh support on the retry component; if refresh is unsupported, redeploy instances.
- **Verification:** Test retry count, backoff, and non-retryable error cases.
- **Rollback:** Revert to a verified configuration label/commit.
- **Status:** Active.
```

This example uses illustrative data only. Default values, valid ranges, and retry behavior must be verified against the application's actual implementation before being used as official documentation.

## 15. Operational Scenario: Changing a Shared Timeout

Suppose the platform team wants to change `platform.http.read-timeout` from `5s` to `8s` in `application.yml`. The key catalog shows that `order-service`, `payment-service`, and `inventory-service` inherit the shared value, while `order-service` overrides it to `3s`.

Before merging, the team must:

1. Confirm the list of applications inheriting the shared value and existing overrides.
2. Check with each application owner regarding the impact of a longer timeout—especially request retention time and connection resources.
3. Verify valid bounds in `@ConfigurationProperties` and integration tests.
4. Determine which applications pick up the value via refresh and which require a restart or rollout.
5. Test in staging while monitoring latency, timeout rates, and queued/active requests.
6. Record the new label/commit and retain the previous version for rollback.

If a service has distinct needs, the service owner can maintain a documented override. Do not remove overrides merely to force all services onto one shared value.

## 16. Documentation and Configuration Change Review Checklist

- [ ] Every critical key has a clear purpose, data type, and unit.
- [ ] Default value is documented and distinguished from effective value.
- [ ] Source file, application, profile, and relevant label/scope are specified.
- [ ] Valid range, required status, and validation rules are documented.
- [ ] Sensitivity is classified; documentation contains no real secrets.
- [ ] Appropriate owner and reviewers are assigned.
- [ ] Impact, refresh/restart behavior, and rollback plan are evaluated.
- [ ] Documentation is updated in the same change as the repository or application code.
- [ ] Post-release verification evidence and commit/label are recorded.
- [ ] If a key is being replaced, a transition plan and removal milestone for the old key are defined.

Documenting keys and maintenance responsibilities turns a configuration repository into an understandable, controllable contract across teams. When every key has a clear meaning, source, scope, owner, and change workflow, Spring Cloud Config can distribute configuration more consistently while giving operations teams the information they need to assess impact and resolve incidents.
