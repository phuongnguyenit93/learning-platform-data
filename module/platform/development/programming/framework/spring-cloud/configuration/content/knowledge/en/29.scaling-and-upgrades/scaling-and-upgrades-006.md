# Evaluating Behavioral Changes Across Config Server and Client Versions

Upgrading Spring Cloud Config is not just changing dependency version numbers. Config Server and Config Client participate together in a protocol: the client issues requests by application/profile/label, the server reads its repository and returns an `Environment`, the client merges property sources into the Spring `Environment`, and then binding and refresh affect running beans. A change at any step can cause an application to read the wrong configuration, fail startup, or stop applying refreshes as before.

Therefore, before upgrading, you need to evaluate **Spring Boot–Spring Cloud compatibility, configuration loading mechanism, client–server request/response, precedence order, retry/failover, refresh, backend, and security** together. This lesson provides a comparison framework with examples of key behavioral changes across Spring Cloud Config generations.

## 1. Starting from the Release Train Compatibility Matrix

Spring Cloud is released in release trains. Do not arbitrarily pair a new Spring Cloud Config version with any Spring Boot version just because Maven/Gradle resolves dependencies cleanly. Choose the release train matching your Spring Boot generation first, then use the train's BOM to manage Spring Cloud modules.

At the time of writing (November 27, 2026), Spring documentation lists the following main lines:

| Spring Cloud Release Train | Corresponding Spring Boot | Spring Cloud Config in Current Train |
| --- | --- | --- |
| 2026.0.x (Paddington) | 4.2.x | 5.1.x |
| 2025.1.x (Oakwood) | 4.0.x; 4.1.x from 2025.1.2 | 5.0.x |
| 2025.0.x (Northfields) | 3.5.x | 4.3.x |
| 2024.0.x (Moorgate) | 3.4.x | 4.2.x |
| 2023.0.x (Leyton) | 3.2.x; 3.3.x from 2023.0.2 | 4.1.x |
| 2022.0.x (Kilburn) | 3.0.x; 3.1.x from 2022.0.3 | 4.0.x |

Spring Cloud 2026.0.0 reached GA on November 20, 2026, built on Spring Boot 4.2.0 and carrying Spring Cloud Config 5.1.0. The table above provides release-train guidance; before upgrading, check service releases, support status, and per-module requirements in the official documentation.

### Using the BOM Instead of Managing Individual Module Versions

Maven example:

```xml
<properties>
    <spring-boot.version>4.2.0</spring-boot.version>
    <spring-cloud.version>2026.0.0</spring-cloud.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Gradle example:

```kotlin
extra["springCloudVersion"] = "2026.0.0"

dependencies {
    implementation(platform(
        "org.springframework.cloud:spring-cloud-dependencies:${property("springCloudVersion")}"
    ))
    implementation("org.springframework.cloud:spring-cloud-config-server")
    implementation("org.springframework.cloud:spring-cloud-starter-config")
}
```

The illustrative versions must be replaced according to the project's target release train. Avoid overriding `spring-cloud-config`, `spring-cloud-commons`, `spring-cloud-stream`, or Spring Framework individually without a verified compatibility reason.

## 2. Mapping Current Behavior Before Comparing Versions

To compare two versions, first record the behavior currently in use. Not every application uses every feature of Config Server/Client.

| Area | Questions to Record |
| --- | --- |
| Bootstrap/Config Data | Does the client use `bootstrap.yml` or `spring.config.import`? Is legacy bootstrap enabled? |
| Request contract | How are application, profile, label, multiple labels, and URLs constructed? |
| Response contract | Are `Environment`, `propertySources`, `version`, `label`, and source names consumed by other applications? |
| Precedence | Do remote property sources beat local ones or vice versa? Are override flags used? |
| Retry/failover | How many attempts, what backoff, when does it switch to another Config Server URL? |
| Backend | Git, Vault, JDBC, composite, or another backend; are SSH, search paths, or clone caches used? |
| Refresh | Uses `/actuator/refresh`, `busrefresh`, `@RefreshScope`, or `@ConfigurationProperties` rebinding? |
| Security | Basic Auth, OAuth2, mTLS, SSH host keys, encryption endpoints, and Actuator policies? |
| Build/runtime | Are AOT/native image, profile activation, custom RestClient, or custom repositories used? |

Record actual values for representative application/profile/label combinations. This serves as the baseline for comparing responses and behavior after upgrading.

## 3. Major Change: Config Data API and Legacy Bootstrap

A major shift in the Spring Boot ecosystem is the Config Data API introduced in Spring Boot 2.4. It is the modern default way for Config Client to connect to Config Server.

### Config Data Import

Example:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "configserver:https://config.internal:8888"
```

Using `optional:` allows the application to proceed when Config Server is unreachable:

```yaml
spring:
  config:
    import: "optional:configserver:https://config.internal:8888"
```

Omit `optional:` so Config Client fails when Config Server cannot be loaded. A URL specified directly in the import location takes precedence over `spring.cloud.config.uri`.

Config Data resolves configuration in two phases:

1. Loads configuration with the `default` profile to gather values that may activate additional profiles.
2. After determining active profiles, loads profile-specific configuration.

Consequently, the client may call Config Server multiple times during startup. This is normal Config Data behavior, unlike the older model which usually made a single bootstrap request. More requests are not necessarily an error; they allow server-side configuration to activate profiles and then fetch the corresponding configuration.

### Legacy Bootstrap

Older applications can continue using bootstrap by adding `spring-cloud-starter-bootstrap` or setting `spring.cloud.bootstrap.enabled=true` via system property/environment variable. When enabled, the client uses `bootstrap.yml` or environment properties to declare `spring.cloud.config.uri` and loads remote property sources in a bootstrap context.

The two mechanisms have different lifecycles and loading orders. Do not enable legacy bootstrap simultaneously with Config Data import for the same Config Client flow if the version does not support that combination. During migration, pick one mechanism, move URI/credentials/profiles/labels, and re-verify property source ordering.

| Behavior | Legacy Bootstrap | Config Data |
| --- | --- | --- |
| Activation | Bootstrap starter/property | `spring.config.import` |
| Bootstrap file required | Yes when using a bootstrap config file | Not required just to import Config Server |
| Loading stage | Bootstrap context | Config Data phase |
| Profile activation from remote config | Capabilities and lifecycle per bootstrap | Loads `default`, then loads active profiles |
| Startup request count | Usually one in basic flows | Potentially multiple requests during profile resolution |
| Optional/fail-fast | Based on bootstrap/fail-fast config | `optional:` prefix controls whether it is required |

## 4. Multi-Label Handling Change Since Config Client 4.2.0

One change to check when upgrading client/server is how label lists are sent.

Prior to Spring Cloud Config 4.2.0, when `spring.cloud.config.label` contained a comma-separated list, the client tried each label in separate requests and stopped upon finding a matching label. Subsequent labels were not necessarily combined in a single response.

Since 4.2.0, if the client sets `spring.cloud.config.send-all-labels=true`, the client sends the label list in a single request. For the server to return property sources for all labels, Config Server must also be 4.2.0 or newer. The `send-all-labels` property defaults to `false` to preserve backward-compatible behavior.

Example:

```yaml
spring:
  cloud:
    config:
      label: feature-billing,develop
      send-all-labels: true
```

If `send-all-labels=true` is enabled against a server older than 4.2.0, the server may treat the string `feature-billing,develop` as a single literal label instead of splitting it into multiple labels. This can lead to missing configuration or unexpected responses.

When upgrading incrementally:

1. Keep `send-all-labels=false` while server/client capabilities are not yet aligned.
2. Upgrade the server to a supporting version first.
3. Test responses with a label list against a live endpoint.
4. Upgrade clients and enable `send-all-labels` if a combined single request is desired.
5. Compare property source ordering when multiple labels contain the same key.

## 5. Retry Changes in Config Client 5.1

In versions prior to Spring Cloud Config 5.1, startup retries were typically enabled by adding Spring Retry to the classpath. Starting in 5.1, Config Client uses Spring Framework's retry support; Spring Retry is no longer a required mechanism. To keep retry behavior, explicitly enable it:

```yaml
spring:
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1s
        multiplier: 1.1
        max-interval: 2s
```

The defaults currently documented are 6 attempts, comprising the initial call and up to 5 retries; initial backoff 1000 ms, multiplier 1.1. Configure these explicitly according to your application's startup SLO rather than relying on defaults across upgrades.

If `spring.config.import` resides in a profile-specific file such as `application-prod.yml`, retry settings may need to be placed as query parameters on the import location so they are present when Config Data processes the location:

```properties
spring.config.import=configserver:https://config.internal:8888?fail-fast=true&max-attempts=10&max-interval=1500&multiplier=1.2&initial-interval=1100
```

Current documentation also marks `spring.cloud.config.retry.useRandomPolicy` as deprecated. When upgrading, check deprecation warnings and stop relying on properties slated for removal.

## 6. Failover Changes When Declaring Multiple Config Server URLs

Clients can specify multiple Config Server URLs to improve availability:

```yaml
spring:
  cloud:
    config:
      uri: https://config-a.internal:8888,https://config-b.internal:8888
```

Per current documentation, `spring.cloud.config.multiple-uri-strategy` defaults to `always`: the client tries URLs in order until one configuration fetch succeeds. If set to `connection-timeout-only`, the client only fails over when Config Server is down or the connection times out; errors such as HTTP 500 or 401 will not necessarily move to the next URL because they may indicate application or credential errors.

An important distinction: when declaring multiple URLs as separate locations in `spring.config.import`, locations are processed in order and later locations have higher precedence. `multiple-uri-strategy` does not apply when multiple URLs are declared as separate import locations. If `fail-fast=true`, the client may abort when the first call fails; if `false`, the client tries subsequent locations per Config Data rules.

Do not check only whether a URL is alive. Verify that every server shares the same repository, label, and revision. Failing over to a server serving a stale revision can cause applications to receive different configuration depending on which URL is picked.

## 7. Evaluating Property Source Precedence After Upgrading

An application may start successfully yet receive different values after an upgrade because property source ordering changed or due to migrating from bootstrap to Config Data.

With Config Data, imported configuration has higher precedence than the document declaring the import. When multiple locations appear in `spring.config.import`, locations declared later have higher precedence than earlier ones. High-priority Spring Boot sources such as command-line arguments, system properties, and environment variables can still override imported values.

With legacy bootstrap, remote property sources typically have higher precedence than local config and disallow local overrides by default. The flags `spring.cloud.config.allow-override`, `override-none`, and `override-system-properties` govern how overrides are permitted. These flags must be placed in the remote property source; putting `allow-override` in local config does not grant permission to override remote sources.

Remote property source example:

```yaml
spring:
  cloud:
    config:
      allow-override: true
      override-none: false
      override-system-properties: false
```

Do not blindly port bootstrap flags to Config Data without re-verifying the outcome. Write tests placing the same key in remote config, `application.yml`, environment variables, and command line, then verify the final value under each model.

## 8. Checking the Config Server Response Contract

Config Server serves configuration via endpoints of the form:

```text
/{application}/{profile}/{label}
```

Example:

```bash
curl -sS \
  https://config.internal:8888/billing-api/prod/release-2026
```

When upgrading, compare response fields:

- `name`: resolved application.
- `profiles`: profiles processed by the server.
- `label`: selected label/revision.
- `version`: backend revision if present.
- `propertySources`: names, ordering, and contents of property sources.

Do not compare only the final merged values. Property source names and ordering can also affect diagnostics, auditing, or custom client code. If applications parse JSON responses directly or depend on source names, treat that as a contract requiring testing.

In newer Config Clients, Config Data may issue a `default` request followed by a profile-specific request. Verify the server handles both requests properly, especially when remote config sets `spring.profiles.active` or `spring.profiles.include`.

## 9. Security and OAuth2 Changes in Newer Releases

Spring Cloud Config 2026.0.0 adds OAuth2 support in Config Client so clients can authorize access to Config Server via access tokens. This feature requires configuring OAuth2 client registration and the Spring Security OAuth2 Client dependency according to the release train's documentation; do not assume setting `issuer-uri` alone on the client is enough.

Conceptual configuration example:

```yaml
spring:
  cloud:
    config:
      uri: https://config.internal:8888
      oauth2:
        enabled: true
        client-registration-id: config-client
  security:
    oauth2:
      client:
        registration:
          config-client:
            client-id: ${CONFIG_CLIENT_ID}
            client-secret: ${CONFIG_CLIENT_SECRET}
            authorization-grant-type: client_credentials
        provider:
          config-client:
            token-uri: https://identity.internal/oauth/token
```

The client requires `spring-boot-starter-oauth2-client` or the corresponding artifact specified in that version's documentation. Credentials must be supplied from a secret manager; never commit them to Git.

### Security Advisories to Include in the Upgrade Assessment

On November 19, 2026, Spring published advisories for Spring Cloud Config:

| CVE | Issue | Action |
| --- | --- | --- |
| CVE-2026-59435 | Git/SVN backend URIs containing userinfo credentials can leak credentials in response property source names | Do not embed credentials in URIs; use SSH keys or dedicated username/password properties and upgrade to patched versions |
| CVE-2026-59436 | Certain property-based SSH configurations do not verify host keys as expected | Upgrade to patched versions; review `ignoreLocalSshSettings`, `hostKey`, `hostKeyAlgorithm` |
| CVE-2026-59437 | Property-based Git SSH configurations lacking explicit host keys can disable strict host key checking | Declare/pin host keys and upgrade to patched versions |

Spring lists affected lines including Config 5.0.0–5.0.6, 4.3.0–4.3.5, 4.0.0–4.2.9, and 3.1.0–3.1.15. Corresponding fixes are published in 5.0.7, 4.3.6, 4.2.10, and 3.1.16; some versions fall under Enterprise Support. Check the advisory page to confirm the exact distribution channel and support status before picking a patch.

Git HTTPS example separating credentials from the URI:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.internal/platform/config-repo.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_PASSWORD}
```

For property-based SSH, when enabling `ignoreLocalSshSettings=true`, declare host key/algorithm per documentation and verify strict host key behavior. Never disable host key verification to work around connection errors.

## 10. Notable Changes in Spring Cloud 2026.0.0

At the time of writing, 2026.0.0 (Paddington) is the new GA release train, based on Spring Boot 4.2.0 and Spring Cloud Config 5.1.0. Key items to evaluate:

- Spring Cloud Bus is no longer a standalone project in this release train and is integrated into Spring Cloud Stream. Existing Bus artifact coordinates are retained to minimize impact on dependent projects.
- Config Client adds OAuth2 support for authorizing against Config Server.
- Config Server adds an HTTP property path notifier.
- Git backend supports Azure DevOps workload identity.
- Google Cloud Storage is added as a Config Server backend.
- Plain text and binary resources can be retrieved from Config Server via `ConfigResourceClient`.
- AWS S3 environment repository can consume an `S3Client` bean from the application context.
- `ConfigServerRestClientHolder` is made public so applications/libraries can reuse the `RestClient` used to load configuration.

Not every change requires code edits. Categorize items into new APIs, behavior changes, security fixes, and dependency changes, and update only the parts your application actually uses. Specifically, moving Bus's project location does not mean you must manually alter every artifact or topology; inspect the release notes and dependency tree before making changes.

## 11. AOT and Native Image

Spring Cloud Config Client supports Spring AOT transformations and GraalVM native images starting from the 4.0 line. However, Config First Bootstrap/legacy processing is not supported in AOT/native per current documentation.

Limitations to check:

- Use Config Data import instead of legacy bootstrap when running AOT/native.
- `@RefreshScope` is not supported in native images; set `spring.cloud.refresh.enabled=false`.
- Configuration sources the client connects to during the AOT build must be available as required by the build.
- Values affecting bean creation must be consistent between build time and runtime.
- Native startup still requires time to connect to Config Server to fetch configuration; application startup time is not solely process initialization time.

Example:

```yaml
spring:
  config:
    import: "configserver:https://config.internal:8888"
  cloud:
    refresh:
      enabled: false
```

When using native images, do not treat successful refresh on the JVM as proof that the native runtime shares the same capability.

## 12. Server and Client Do Not Need to Upgrade Simultaneously

In large environments, upgrades can be rolled out in stages. Before decoupling deploy schedules, determine protocol compatibility between client and server versions.

Certain features require support on both sides—for example, multi-label requests from Config Client 4.2.0 require Config Server 4.2.0 or newer to return property sources for multiple labels. A newer client can talk to an older server in default compatibility mode, but enabling new protocol features may cause the older server to misunderstand the request.

Safe upgrade strategy:

1. Select a valid release train/Spring Boot pair and identify target server/client versions.
2. Read release notes for Config Server, Config Client, and relevant Spring Cloud Commons/Stream modules.
3. Keep new protocol features disabled or at defaults until the entire server pool supports them.
4. Upgrade servers via rolling deployment, verifying response contracts and backends.
5. Upgrade a canary group of clients, verifying startup, precedence, retries, and refresh.
6. Expand client rollouts in waves after confirming no behavioral drift.
7. Enable new features requiring server/client alignment last.

The exact sequence may differ if a migration requires simultaneous server and client changes. Do not apply a blanket "always upgrade server first" rule to every release; rely on the compatibility notes of the features being enabled.

## 13. Pre- and Post-Upgrade Test Matrix

Build a contract test suite that runs against both the current version and target version:

| Group | Test Case | Outcomes to Compare |
| --- | --- | --- |
| Startup | Config Data import, optional/mandatory | Startup success/failure matches policy |
| Profile | Default profile, active profiles, remotely activated profiles | Request sequence and property sources match |
| Label | Branch, tag, commit, label list | Label/version and property source order |
| Precedence | Remote/local/env/system/command-line sharing keys | Final value does not change unexpectedly |
| Retry | Config Server timeout, 401, 500, server unavailable | Attempt count, backoff, failover, and startup duration |
| Multi URL | One server down, one server returning error | URL selected according to `multiple-uri-strategy` |
| Backend | Non-existent Git branch, remote offline, wrong SSH key | Status, fallback, logs, and revision |
| Security | Basic, OAuth2, TLS, Git SSH host key | Authentication/authorization and no leaked credentials |
| Encryption | `{cipher}` decryption success/failure | Plaintext does not appear in logs or malformed responses |
| Refresh | `/actuator/refresh`, Bus events, `@RefreshScope` | Environment and bean lifecycle remain intact |
| Native/AOT | Native build and startup if used | Support, loading time, and startup configuration |
| Health | Config Client health indicator | Status, cache TTL, and backend outage behavior |

Save sanitized sample responses with secrets stripped, revision metadata, masked logs, latency metrics, and bean binding results. Compare structurally rather than just glancing at startup logs.

## 14. Contract Test Example for Config Server Responses

An HTTP test can query representative endpoints before and after an upgrade and compare critical fields. Pseudocode:

```java
record ConfigSnapshot(
        String name,
        List<String> profiles,
        String label,
        String version,
        Map<String, Object> effectiveProperties) {
}

void assertConfigContract(ConfigSnapshot actual,
                          ConfigSnapshot expected) {
    assertThat(actual.name()).isEqualTo(expected.name());
    assertThat(actual.profiles()).containsExactlyElementsOf(expected.profiles());
    assertThat(actual.label()).isEqualTo(expected.label());
    assertThat(actual.effectiveProperties())
            .containsAllEntriesOf(expected.effectiveProperties());
}
```

This is illustrative pseudocode; actual JSON responses contain `propertySources` and backend-dependent `version` structures. Do not store ciphertext or plaintext secrets in test reports. With a Git backend, pin a commit SHA to keep moving branches from altering test outputs.

In addition to response tests, boot a sample Config Client using the exact target Boot/Cloud versions and verify `@ConfigurationProperties` beans. This catches bugs invisible to HTTP-only checks, such as conversion, validation, or precedence changes.

## 15. Phased Upgrade Process

### Phase A — Inventory and Baseline

- Record Spring Boot, Spring Cloud train, Config Server, Config Client, and binder versions.
- Record usage of bootstrap/Config Data, URIs, names, profiles, labels, retries, security, and refresh.
- Capture baseline responses for critical application/profile/label combinations.
- Inventory custom `EnvironmentRepository` implementations, custom client interceptors, `RestTemplate`/`RestClient`, and response parsing code.

### Phase B — Read Release Notes and Classify Changes

Classify each change:

- **Breaking:** requires configuration or code edits.
- **Behavior change:** API still runs, but output/order/timing shifts.
- **Deprecation:** still works, but needs a replacement plan.
- **Security fix:** requires urgent upgrade or mitigation.
- **New feature:** enable only after server/client and operational workflows support it.

### Phase C — Compatibility Testing

- Run contract tests with new server/old client and new server/new client if rollouts require cross-version support.
- Check labels, property source precedence, retries, failover, and authentication.
- Test Git backends when remote is offline, SSH host key mismatches, and repository is not yet cloned.
- Verify Bus and refresh events across multiple instances.

### Phase D — Canary and Rollout

- Upgrade Config Server in small batches, observing latency, error rates, and revisions.
- Upgrade a canary client with a representative application/profile/label.
- Compare final configuration values and bean bindings.
- Expand in waves; maintain rollback capability to known artifacts and config revisions.

### Phase E — Enable New Features and Clean Up Migration

- Enable multi-label requests, OAuth2 client, or new behaviors once sufficient servers/clients are ready.
- Remove legacy bootstrap or Spring Retry dependencies if no longer used.
- Remove deprecated properties and unnecessary compatibility shims.
- Update runbooks, dependency catalogs, and supported version matrices.

## 16. Rollback and Configuration Compatibility

Rolling back binaries does not automatically roll back configuration. If a new version already read configuration with a different schema or wrote new values to the backend, the older version may fail to understand that configuration.

A rollback procedure needs to:

1. Record artifact versions and Config Server labels/revisions prior to rollout.
2. Maintain backward-compatible configuration during transition windows.
3. Avoid deleting legacy keys until every old client has been replaced.
4. When rolling back, restore both binary and config label if necessary.
5. Verify startup, property precedence, bean binding, and refresh on the rolled-back version.

For configuration schema changes, apply the expand–migrate–contract pattern: add new keys while keeping old keys, deploy code able to read both, switch writers, and only delete old keys in a later release.

## 17. Upgrade Evaluation Checklist

- [ ] Spring Boot and Spring Cloud release train fall within the compatibility matrix.
- [ ] BOM is used consistently without arbitrary module overrides.
- [ ] Release notes for Config Server, Config Client, and the release train have been read.
- [ ] Config Data vs. legacy bootstrap mode is clearly identified.
- [ ] Startup request count and profile activation have been verified.
- [ ] Property source precedence and override flags have been verified.
- [ ] Single/multi-label handling and `send-all-labels` have been verified.
- [ ] Retry, backoff, fail-fast, and `multiple-uri-strategy` have been verified.
- [ ] `Environment` responses, property source names/order, version, and label have been verified.
- [ ] Git/Vault/backends, caches, SSH host keys, and credentials have been verified.
- [ ] Security advisories have been addressed and patched versions adopted.
- [ ] OAuth2, Basic Auth, TLS, and per-application authorization have been verified.
- [ ] Actuator, refresh, Bus, and bean lifecycles have been verified.
- [ ] AOT/native has been verified if deployed.
- [ ] Contract tests, canary, binary rollback, and config revision rollback are in place.
- [ ] Runbooks and internal version matrices have been updated.

## 18. Official References

- [Spring Cloud — Version compatibility](https://spring.io/projects/spring-cloud/): release train and Spring Boot compatibility matrix.
- [Spring Cloud 2026.0.0 release announcement](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/): Spring Boot 4.2.0, Config 5.1.0, OAuth2 client, and release train changes.
- [Spring Cloud Config Client reference](https://docs.spring.io/spring-cloud-config/reference/client.html): Config Data, bootstrap, retry, labels, multiple URLs, security, and AOT.
- [Spring Cloud Context](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html): bootstrap property sources and remote override behavior.
- [Spring Cloud Config security advisory CVE-2026-59435](https://spring.io/security/cve-2026-59435/): Git/SVN credential exposure in property source names.
- [Spring Cloud Config security advisory CVE-2026-59436](https://spring.io/security/cve-2026-59436/): SSH host key verification.
- [Spring Cloud Config security advisory CVE-2026-59437](https://spring.io/security/cve-2026-59437/): MITM risk when using Git SSH.

Evaluating Config Server and Config Client upgrades must rely on observed behavior from both sides. The compatibility matrix narrows down valid version pairs; contract tests validate requests, responses, precedence, and retries; backend, security, and refresh checks uncover changes outside the wire protocol. Upgrading in phases, maintaining backward-compatible configuration, and preparing rollbacks for both binaries and config revisions will reduce risk when changing release trains.
