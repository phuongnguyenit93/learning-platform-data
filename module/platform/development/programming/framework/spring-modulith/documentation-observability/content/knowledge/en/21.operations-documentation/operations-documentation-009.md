# Keeping documentation aligned with production configuration

## 1. Goal

Operational documentation must reflect the configuration that the Spring Boot application actually uses in production, including property sources, profiles, secret references, Actuator, and deployment revision.

~~~yaml
spring:
  profiles:
    active: prod
~~~

Do not conclude this file is the final configuration source: environment variables, JVM properties, and command-line arguments can override values in the file.

## 2. Three configuration layers to document

| Layer | Content | Common sources | Question to answer |
| --- | --- | --- | --- |
| **Declared configuration** | Defaults and property structure supported by the application | `application.yaml`, `@ConfigurationProperties`, metadata | Which properties does the application understand? |
| **Deployed configuration** | Values/sources attached to the environment workload | Helm values, Deployment, ConfigMap, Secret references | Which configuration does this release intend to supply? |
| **Effective configuration** | Values actually used by Spring Environment and bound beans | `/actuator/env`, `/actuator/configprops`, startup diagnostics | Which value is the running instance using and where did it come from? |

Operational documentation must connect all three layers. Simply copying `application.yaml` into a wiki is insufficient to describe production if deployments apply overrides.

Every operational page should record service name, Spring Boot/Spring Modulith version, Java runtime, image digest, Git commit, Helm chart/deployment revision, active profiles, verification timestamp, and configuration owner team. Never use “latest” as the sole version; operators must know which release's binary and configuration the documentation describes.

## 3. Understanding Spring Boot property precedence

Spring Boot builds the `Environment` from multiple `PropertySource` entries. If the same key exists in multiple sources, the higher-precedence source determines the final value.

At a high level, common sources are ordered by increasing precedence:

1. Default properties set via `SpringApplication`.
2. `@PropertySource` on configuration classes.
3. Config data such as `application.yaml`, profile-specific files, and imported files.
4. `RandomValuePropertySource`.
5. OS environment variables.
6. Java system properties (`-D...`).
7. JNDI and servlet context/config parameters if the application runs in such an environment.
8. `SPRING_APPLICATION_JSON`.
9. Command-line arguments (`--property=value`).
10. Test property sources in test contexts.

This is a condensed list for guiding investigations; consult the Spring Boot reference guide for your deployed version for the exact order and details of each group. Test property sources apply only to tests, not production configuration.

### 3.1. Ordering inside Config Data

Config data files are typically processed in groups:

- Application files packaged inside the JAR.
- Profile-specific files packaged inside the JAR.
- Application files outside the JAR.
- Profile-specific files outside the JAR.

Location groups, `spring.config.import`, `spring.config.location`, and `spring.config.additional-location` can alter grouping and overrides. Profile-specific files generally override non-profile files within the same location rule; if multiple profiles are active, a last-wins rule applies.

Example sources that may simultaneously define a datasource URL:

~~~text
application.yaml
application-prod.yaml
/etc/shop/application.yaml
/etc/shop/application-prod.yaml
SPRING_DATASOURCE_URL
--spring.datasource.url=...
~~~

Do not assume the value in `application-prod.yaml` is definitely the final value. An environment variable or command-line argument may override it.

### 3.2. Profiles are activation conditions, not proof of effective configuration

~~~yaml
# application-prod.yaml
management:
  tracing:
    sampling:
      probability: 0.05
~~~

A profile can be activated by deployment configuration:

~~~yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
~~~

`spring.profiles.active` follows property precedence rules like any other property. Do not place it inside a profile-specific document or a document activated by `spring.config.activate.on-profile`; configure active profiles from a profile-independent source.

Production documentation must record both the active profiles and the source activating them.

## 4. Relaxed binding and environment variable names

For environment variables, the canonical property conversion rules are typically:

1. Replace dots with underscores.
2. Remove dashes.
3. Convert to uppercase.

| Canonical property | Environment variable |
| --- | --- |
| `spring.datasource.url` | `SPRING_DATASOURCE_URL` |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |
| `management.endpoints.web.exposure.include` | `MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE` |
| `management.tracing.sampling.probability` | `MANAGEMENT_TRACING_SAMPLING_PROBABILITY` |
| `spring.task.execution.pool.max-size` | `SPRING_TASK_EXECUTION_POOL_MAXSIZE` |

Keep canonical property names in documentation and record environment variable names in a separate column. For collections, maps, and indexed properties, verify actual binding rather than guessing variable names. For example, list indexes are typically surrounded by underscores:

~~~text
my.service[0].other
MY_SERVICE_0_OTHER
~~~

## 5. Creating a production configuration inventory

A configuration inventory should contain:

| Column | Content to record |
| --- | --- |
| Property key | Canonical name per Spring Boot |
| Purpose | Which behavior it affects |
| Type/unit | Boolean, integer, URI, duration, bytes, enum... |
| Default | Application/framework default value |
| Production source | ConfigMap, Secret reference, environment variable, config tree, JVM argument... |
| Effective value | Verified value; for secrets record only status or reference |
| Scope | Service, module, instance, or environment |
| Restart/reload | Restart, rolling restart, or specific refresh mechanism |
| Validation | Validity constraints and operational limits |
| Owner | Responsible team |
| Verification | Endpoint, command, or test used to verify |
| Last reviewed | Revision and latest cross-check date |

Abbreviated inventory example:

| Property | Purpose | Production source | Verification |
| --- | --- | --- | --- |
| `spring.application.name` | Service identity | Deployment env | `/actuator/env` |
| `spring.profiles.active` | Enable production profile | Deployment env | Startup logs and `/actuator/env` |
| `spring.datasource.url` | JDBC endpoint | ConfigMap/secret reference | `/actuator/env`, without exposing credentials |
| `spring.datasource.hikari.maximum-pool-size` | Connection pool limit | Helm values/ConfigMap | `/actuator/configprops` |
| `management.endpoints.web.exposure.include` | Exposed Actuator endpoints | App config + deployment override | `/actuator/env` and actual route |
| `management.tracing.sampling.probability` | Trace sampling rate | Profile/ConfigMap | `/actuator/env` and trace backend |
| OTLP exporter property per Boot version | Trace collector address | ConfigMap | `/actuator/env`, without recording credentials |

Exporter property names can change across Spring Boot lines. Record the exact key for the service's version; do not use a single generic configuration table across all versions.

## 6. Managing defaults, overrides, and secrets separately

A common organization pattern:

~~~text
application.yaml
  └── safe defaults usable locally

application-prod.yaml
  └── non-sensitive production differences

Deployment / Helm values
  └── profiles, resource limits, non-secret environment variables

ConfigMap
  └── endpoints and non-secret environment configuration

Secret manager / Kubernetes Secret
  └── credentials, tokens, certificate material
~~~

Never write real secrets into Markdown, READMEs, command examples, issues, or Actuator screenshots. Documentation should only record secret names/secret-manager paths, required keys, namespace/environment, managing team, rotation procedure, and how to verify binding without printing values.

| Property | Secret reference | Notes |
| --- | --- | --- |
| `spring.datasource.username` | `shop-db-credentials / username` | Secret provisioned by platform team |
| `spring.datasource.password` | `shop-db-credentials / password` | Do not record value in documentation |
| `payment.provider.api-key` | `payment-provider / api-key` | Rotate per provider procedure |

### 6.1. Using configuration trees for mounted secret files

Spring Boot supports `configtree:` to map filenames in a mounted directory to properties:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/"
~~~

If the directory contains files `spring.datasource.username`, `spring.datasource.password`, and `payment.provider.api-key`, each file's contents are bound to the corresponding property. For required production secrets, do not use `optional:` just to let the application start when a secret is missing; let validation/startup fail clearly.

Config trees can be used with Kubernetes Secrets or Docker secrets mounted as volumes. Documentation must record the exact mount path and key names without copying secret file contents.

## 7. Using @ConfigurationProperties as a configuration contract

For application-specific configuration, group related properties into a type instead of scattering `@Value` annotations across code. Type-safe configuration supports relaxed binding, metadata, and validation.

~~~java
package com.example.shop.payments;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties("shop.payment")
public record PaymentProperties(
        @NotNull URI baseUrl,
        @NotNull Duration timeout,
        @Min(1) int maxAttempts) {
}
~~~

Register the property type using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class ShopApplication {
}
~~~

A Bean Validation implementation must be on the classpath for constraints like `@NotNull` and `@Min` to be enforced. For nested properties requiring cascade validation, annotate the corresponding field/record component with `@Valid`.

~~~yaml
shop:
  payment:
    base-url: "https://payments.example.internal"
    timeout: 3s
    max-attempts: 2
~~~

When configuration is missing or invalid, the application should fail immediately at startup rather than waiting until the first request.

### 7.1. Generating configuration metadata

Declare `spring-boot-configuration-processor` on the annotation processor path so IDEs and tooling can autocomplete supported keys. Example with Gradle:

~~~groovy
dependencies {
    annotationProcessor("org.springframework.boot:spring-boot-configuration-processor")
}
~~~

With Maven, declare the artifact in `annotationProcessorPaths` of `maven-compiler-plugin` per the Spring Boot guide. Metadata helps discover application-defined properties, field descriptions, and inferred defaults. It does not replace production documentation: metadata has no knowledge of override values in Kubernetes, Secret Manager, or runtime.

## 8. Verifying effective configuration with Actuator

| Endpoint | Content |
| --- | --- |
| `/actuator/env` | Property sources in Spring Environment, properties, and contributing origins |
| `/actuator/configprops` | Bound `@ConfigurationProperties` beans and bindable properties |
| `/actuator/conditions` | Auto-configuration conditions and why configurations matched or did not apply |

Query examples:

~~~bash
curl -s http://localhost:8080/actuator/env/spring.profiles.active
curl -s http://localhost:8080/actuator/env/management.tracing.sampling.probability
curl -s http://localhost:8080/actuator/configprops
~~~

The `env` endpoint reveals which source contributed a property; `configprops` shows bound beans; `conditions` helps investigate auto-configuration. Combine these three sources to find root causes instead of reading only a single YAML file.

### 8.1. Keeping sensitive endpoints safe

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
~~~

In production, do not broadly expose `env` and `configprops` purely for debugging convenience. If required, restrict network and access controls while keeping `show-values: never` unless an approved administrative workflow dictates otherwise. These endpoints can still reveal property names, application structure, and configuration sources even when values are sanitized.

If an organization needs admins to view non-sensitive values, `when-authorized` with an explicitly configured role can be used; never use `always` in production. Secrets must still be sanitized by appropriate policies.

Do not place raw responses of `/actuator/env` or `/actuator/configprops` into public tickets or version-controlled documentation. When archiving evidence, strip credentials, tokens, sensitive internal hosts, and protected identifiers.

## 9. Documenting Spring Modulith observability configuration

For this service, production configuration must describe both the module architecture and the observability pipeline:

| Item | Required documentation content |
| --- | --- |
| Modulith Insight | Dependency/starter and version managed by BOM |
| Module detection | Package/module arrangement and custom detection conventions |
| Module actuator | `/actuator/modulith` endpoint, access policy, and management port |
| Module observations | Whether module entries are instrumented; how metric/span handlers are registered |
| Event metrics | Which publication counters are enabled, and any customizer-added tags |
| Tracing | Bridge/exporter, collector endpoint, sampling, and resource/service name |
| Context propagation | Which executors have task decorators; Reactor mode if the app is reactive |
| Prometheus | Scrape path, interval, histograms, and relabeling policies |
| Logs | Correlation IDs, structured format, and retention |

The Spring Modulith Insight starter provides Actuator and observability support; sending telemetry to monitoring backends still requires appropriate registry/exporter dependencies. Documentation must clearly state both parts—never assume adding the Insight starter alone provides complete remote trace export.

If the application customizes application module detection, those customizations must reside in production sources so runtime actuator/observability sees the exact same module structure that the development team tests.

### 9.1. Recording properties by version

| Concept | Property or source | What to record |
| --- | --- | --- |
| Active profile | `spring.profiles.active` | Profile values and supplying source |
| Actuator exposure | `management.endpoints.web.exposure.include` | Actual endpoint list |
| Sampling | `management.tracing.sampling.probability` | Value, policy, and environment |
| OTLP endpoint | Exporter property per Boot version | Protocol, host/path, TLS/auth reference |
| Prometheus histogram | `management.metrics.distribution.percentiles-histogram.*` | Meter name, buckets, and cardinality impact |
| Module graph | `/actuator/modulith` | Module list, dependency types, and version |

Property names for tracing exporters and module integrations can change across Spring Boot/Micrometer versions. Record the exact key accepted by the binder in the production version; when upgrading versions, update the table and re-verify via Actuator.

## 10. Keeping configuration and documentation in the same change workflow

~~~mermaid
flowchart TD
    Change["Propose property change"] --> Impact["Identify module/service/environment"]
    Impact --> Update["Update config source and documentation"]
    Update --> Validate["CI: parse, bind, validate, policy checks"]
    Validate --> Review["Owner + operations review"]
    Review --> Deploy["Deploy immutable release/config revision"]
    Deploy --> Verify["Verify effective config and runtime behavior"]
    Verify --> Record["Record revision, timestamp, and outcome"]
    Record --> Docs["Production docs match runtime"]
~~~

In a pull request, describe added/changed/removed properties; defaults and production overrides; affected environments; restart/refresh behavior; secret reference changes; risks, dashboards/alerts, and rollback conditions; and where operational docs were updated.

Do not merge a production property change without knowing who owns the key and how to verify it post-deployment.

## 11. Checking for configuration drift in CI

CI cannot know every runtime value without connecting to the deployment system, but it can validate configuration contracts and Git-managed differences.

Useful checks:

1. Parse YAML/Helm values and validate schemas.
2. Build the application to verify `@ConfigurationProperties` binding.
3. Run test contexts with representative profile/environment fixtures.
4. Confirm required properties are present and within valid ranges.
5. Check for keys deprecated or removed in the current version.
6. Compare the property inventory against generated configuration metadata.
7. Verify documentation contains accurate property keys and source references.
8. Detect literal secrets or token patterns in committed documentation and configs.
9. Inspect Helm render output or rendered Kubernetes manifests before deploying.
10. Record image digest, chart version, and config revision in the release record.

### 11.1. Binding and validation tests

A context test can verify valid configuration:

~~~java
class PaymentPropertiesTest {

    @Test
    void bindsProductionLikeConfiguration() {
        new ApplicationContextRunner()
            .withUserConfiguration(PaymentConfiguration.class)
            .withPropertyValues(
                "shop.payment.base-url=https://payments.example.internal",
                "shop.payment.timeout=3s",
                "shop.payment.max-attempts=2"
            )
            .run(context -> {
                assertThat(context).hasNotFailed();
                PaymentProperties properties =
                    context.getBean(PaymentProperties.class);
                assertThat(properties.maxAttempts()).isEqualTo(2);
            });
    }
}
~~~

This is a binding test example; declare `ApplicationContextRunner`, AssertJ, and the configuration class matching your project. The test does not prove production used the right ConfigMap/Secret; it proves the application understands and validates configuration according to its contract.

### 11.2. Checking drift after deployment

| Revision | Obtained from | Purpose |
| --- | --- | --- |
| Git commit | Release artifact metadata | Code/default config |
| Deployment/config revision | Helm release, GitOps commit, or manifest revision | Desired configuration |
| Runtime identity | `/actuator/info`, deployment labels, or release metadata | Actual running instance |

If the deployment revision does not match the GitOps source of truth, treat it as drift requiring investigation. Do not blindly overwrite manual changes before identifying who or which automation made them and why.

## 12. Kubernetes, ConfigMaps, and Secrets: verifying without exposing values

A runbook can use the following commands to inspect configuration sources:

~~~bash
kubectl get deployment shop-service -n production -o yaml
kubectl describe deployment shop-service -n production
kubectl get configmap shop-service-config -n production -o yaml
kubectl get secret shop-service-credentials -n production -o jsonpath='{.metadata.name}{"\n"}'
kubectl rollout history deployment/shop-service -n production
~~~

These commands are examples; substitute namespace and resource names for your environment. Never run `kubectl get secret -o yaml` to copy secret values into logs or tickets. Inspect only metadata, key names, references, and access permissions; secret values must remain protected.

When verifying container environment variables, read variable names and `configMapKeyRef`/`secretKeyRef` sources in the Pod spec. Avoid printing secret values from process environments.

### 12.1. A ConfigMap change does not mean the app received the new config

- Environment variables are assigned at container creation; editing a ConfigMap does not automatically update the environment of a running process.
- Volume mounts from ConfigMaps/Secrets may be updated by Kubernetes according to volume mechanics, but Spring Boot does not automatically rebind all beans/properties merely because a file changed.
- Unless the application has an explicitly designed refresh mechanism, use a rollout/restart so the process starts with the new configuration.
- If using Spring Cloud refresh or a config client, documentation must record the trigger, scope of refreshed beans, and limitations of that mechanism.

Do not document “configuration auto-reloads” if the application only reads Config Data at startup.

## 13. Configuration rollout and rollback procedures

### 13.1. Before rollout

1. Confirm property keys exist in the running Spring Boot version.
2. Check defaults, overrides, and property precedence.
3. Confirm secret references exist and mount permissions are correct.
4. Run validation/binding tests and render manifests.
5. Record the current configuration and revision for rollback.
6. Identify dashboards/alerts to monitor.
7. Agree on the restart strategy and maintenance window if required.

### 13.2. After rollout

1. Verify the deployment rollout succeeded and pods run the expected image/config revision.
2. Check startup logs, active profiles, and application identity.
3. Use `/actuator/env` or `/actuator/configprops` within authorized access to verify effective properties.
4. Check `/actuator/health`, `/actuator/metrics`, `/actuator/prometheus`, and `/actuator/modulith` per exposed endpoints.
5. Verify trace exporters, log correlation, and module metrics remain functional.
6. Monitor latency, error ratio, connection pools, queues, and related alerts.
7. Update the release record with verification results and timestamp.

### 13.3. During rollback

- Roll back the application image and compatible configuration revision together.
- Do not roll back only the ConfigMap if newer code requires new properties or removed old properties.
- If secrets were rotated, determine whether the older application version can still read the new secret or whether the matching secret version must be restored.
- After rollback, verify effective config and health/runtime behavior just like a fresh deployment.
- Record the root cause and update the runbook if actual rollback steps differed from documentation.

## 14. Recommended operational documentation structure

| Section | Content |
| --- | --- |
| Service identity | Service name, owner, repository, version, environment |
| Module architecture | Module list, dependency graph, public entry points |
| Runtime topology | Replicas, ports, dependencies, network paths |
| Configuration inventory | Property, source, default, override, validation, owner |
| Secrets | Secret references, rotation owner, mount path; never record values |
| Actuator and access | Exposed endpoints, management port, authorization |
| Observability | Module metrics, traces, sampling, log correlation, exporters |
| SLO and alerts | Availability, latency, error ratio, cardinality, event backlog |
| Deployment | Image/chart version, rollout strategy, config revision |
| Runbooks | Startup failure, config drift, database, collector, event listeners |
| Recovery | Rollback, restore, secret recovery, incident escalation |
| Change history | PR, deployment revision, reviewer, verification date |

### 14.1. Configuration inventory template

~~~markdown
| Property | Purpose | Default | Production source | Effective value/reference | Reload | Owner | Verification |
|---|---|---|---|---|---|---|---|
| shop.payment.timeout | Provider timeout | 3s | ConfigMap | 3s | Restart | Payments | /actuator/configprops |
| shop.payment.api-key | Provider credential | none | Secret payment-provider/api-key | Secret reference only | Restart | Platform | Startup/health check |
~~~

Never place secret values in the Effective value column; record the secret reference and binding verification outcome instead.

## 15. Signs that documentation has drifted from production

| Sign | Risk | Action needed |
| --- | --- | --- |
| Docs specify profile `prod`, runtime runs `production` | Profile-specific file is not activated as expected | Verify `spring.profiles.active` and profile groups |
| Property in file differs from `/actuator/env` | Higher-precedence source is overriding it | Check property source/origin |
| `/actuator/configprops` lacks expected bean | `@ConfigurationProperties` not scanned/registered or condition did not match | Check binding and `/actuator/conditions` |
| Deployment env var missing from inventory | Documentation lacks an override source | Update inventory from manifests/source of truth |
| ConfigMap revision changed but pods not restarted | Process still runs old configuration | Perform rollout restart per procedure |
| Docs list Modulith endpoint but `/actuator` does not advertise link | Wrong dependency/exposure/management context | Check Insight/Actuator and security |
| Docs list old OTLP endpoint | Trace export may fail or send to wrong collector | Check effective property and exporter logs |
| Old properties remain in docs after version upgrade | Operators apply keys that no longer take effect | Check deprecation/migration guides and remove old guidance |
| Docs contain secret values | Long-term credential exposure risk | Rotate secrets, purge history, and fix documentation |
| Runbook omits restart behavior | Changes may not take effect | Document clearly whether startup-bound or dynamic refresh |

## 16. Runbook: investigating configuration drift

When production behavior differs from documentation, follow this sequence:

1. **Pin down the instance:** record service name, pod, image digest, application version, and deployment revision.
2. **Pin down profiles:** determine active profiles from startup logs and property sources.
3. **Identify the key:** pick a concrete property linked to the unexpected behavior.
4. **Inspect Environment:** check `/actuator/env/{property}` within authorized access; record property source/origin without copying secrets.
5. **Inspect binding:** check `/actuator/configprops` to confirm the bean receives the property.
6. **Inspect conditions:** if a bean/feature is absent, inspect `/actuator/conditions`.
7. **Compare desired config:** check against Helm/ConfigMap/Secret references and GitOps revision.
8. **Hunt for unexpected overrides:** environment variables, JVM arguments, command line, or `SPRING_APPLICATION_JSON`.
9. **Determine load timing:** startup-only, volume mount update, or refresh mechanism.
10. **Fix the source of truth:** bring the proper change back into Git/config management; do not leave manual hotfixes in an unmanaged state.
11. **Roll out and verify:** restart/refresh per design, verify effective config and metrics/logs/traces.
12. **Update documentation:** record revision, owner, verification outcome, and rollback steps.

Do not conclude “Spring Boot ignored the property” before checking property source order, canonical keys, profile activation, and binding targets.

## 17. Hands-on exercise: synchronizing documentation with a production-like environment

**Context:** a Spring Modulith application has modules `orders`, `payments`, and `inventory`. Local uses default config; staging uses a separate profile; production receives several values from environment variables, a ConfigMap, and mounted Secrets.

Tasks:

1. Create a configuration inventory for `spring.application.name`, active profile, datasource pool, tracing sampling, OTLP endpoint, Actuator exposure, and module observability.
2. Move custom business configuration into a validated `@ConfigurationProperties` type.
3. Enable the configuration metadata processor so IDEs and reviewers recognize valid properties.
4. Create `application.yaml` for defaults and `application-prod.yaml` for non-sensitive differences.
5. Create an illustrative manifest supplying `SPRING_PROFILES_ACTIVE`, `SPRING_DATASOURCE_URL`, and a Secret reference; do not include real credentials.
6. If using mounted secret files, configure `spring.config.import` with `configtree:` and verify property binding.
7. Expose `/actuator/env` and `/actuator/configprops` only in a protected test environment; confirm values are sanitized.
8. Intentionally set different values for a property in a file and an environment variable; verify which source wins via `/actuator/env/{property}`.
9. Update a ConfigMap in the test environment and observe whether the process picks up the new value or requires a restart.
10. Add CI checks verifying property keys, validation, manifest rendering, and documentation inventory together with changes.
11. Test a wrong or missing key and confirm the application fails startup with an actionable message.
12. Perform a test rollout/rollback, recording image/config revisions and verification results.
13. Cross-check `/actuator/modulith`, module metrics, and the trace exporter to ensure observability documentation matches the running configuration.

Acceptance table template:

| Check | Expected outcome |
| --- | --- |
| Configuration inventory | Includes property, source, owner, scope, and reload behavior |
| Property precedence | Winning source identified when overrides exist |
| Profile | Active profile matches deployment |
| Validation | Missing/invalid key causes clear startup failure |
| Secret handling | Only references recorded, no secret values stored |
| Actuator | `env`/`configprops` protected and sanitized |
| Drift check | Differences detected across Git, manifests, and runtime |
| Rollout | Effective config verified post-deployment |
| Rollback | Application/config revisions restored in sync |
| Modulith observability | Module endpoint, metrics, and traces match production config |

**Completion criteria:** ability to explain which source produces each production value, verify bound values, detect drift, handle secrets properly, and update documentation alongside release revisions.

## 18. Key takeaways

~~~text
DECLARED CONFIG
  application.yaml + @ConfigurationProperties
        ↓
DEPLOYED CONFIG
  profile + environment + ConfigMap + Secret reference
        ↓
EFFECTIVE CONFIG
  Spring Environment + bound configuration beans
        ↓
RUNTIME VERIFICATION
  Actuator + metrics + logs + traces
        ↓
DOCUMENTATION UPDATE
  owner + revision + verification date + rollback
~~~

Operational documentation must state **which property is used, which source supplies it, how the effective value is verified, who owns it, and whether changes require a restart**. Never record secret values, never assume config files are the final source, and never leave production hotfixes outside the source of truth.

For Spring Modulith, also document module structure, Insight/Actuator support, module observations, event metrics, and tracing exporters for the exact version. When production configuration changes, update documentation in the same change/release and verify runtime behavior after deployment.

### References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — property source precedence, profile files, environment variables, configuration trees, and type-safe binding.
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html) — active/default profiles and profile-specific configuration.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — endpoint exposure, access control, and sanitization.
- [Spring Boot — Production-ready Features](https://docs.spring.io/spring-boot/reference/actuator/index.html) — Actuator operations and runtime inspection.
- [Spring Boot — Configuration Metadata Annotation Processor](https://docs.spring.io/spring-boot/specification/configuration-metadata/annotation-processor.html) — generating metadata for `@ConfigurationProperties`.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Insight starter, Modulith Actuator, and observability.
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — managing non-sensitive configuration.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — providing sensitive data to workloads.

> **Version note:** property precedence, Actuator endpoints, validation configuration, and tracing exporters can change across Spring Boot/Spring Modulith versions. Consult the reference guide for your exact production version before editing runbooks. Drafted in STEP 4; technical Content QA belongs to a separate step.

> **Version note:** property precedence, endpoint names, `show-values`, starters, and tracing exporters can change across Spring Boot/Spring Modulith versions. Consult the reference guide for your exact production version; do not copy properties from documentation of another version. Drafted in STEP 4; technical Content QA belongs to a separate step.
