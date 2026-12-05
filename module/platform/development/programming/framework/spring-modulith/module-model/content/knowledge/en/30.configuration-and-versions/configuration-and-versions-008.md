# Configuration and Versions

## Reading the Appendix to Detect Deprecated Properties

When upgrading Spring Modulith, a YAML configuration may still look valid even if a property name is outdated. If a team only reads examples in a tutorial, it is easy to miss properties that have been replaced or differences between versions. The Spring Modulith documentation appendix is the centralized reference for checking compatibility, configuration properties, library modules, and migration details.

The goal of reading the appendix is to determine **which properties are supported by the project's version, which are deprecated, what the replacement properties are, and what needs to be verified before removing old configuration**. Do not upgrade by batch-renaming properties without cross-referencing the version and the meaning of the configuration.

### 1. What Information Does the Appendix Contain?

The Spring Modulith appendix is divided into sections answering different questions. Section names and numbering can vary across documentation versions, so read the table of contents for the exact version your project uses.

| Section | Content | Question to answer |
|---|---|---|
| Spring Boot Compatibility | Version matrix for Spring Modulith, Spring Boot, and jMolecules | Is the chosen library version compatible with the platform? |
| Spring Modulith Configuration Properties | Property list, default values, and descriptions | What is the exact property name, default value, and scope of impact? |
| Spring Modulith modules | Starters and component JARs along with typical scopes | Should you use a starter or individual dependencies, and do they belong in compile, runtime, or test? |
| Event publication registry schemas | Required schemas for supported databases | Does the table or collection structure match the current configuration? |
| Migration information | API, package, or usage changes from previous versions | Which source code or configuration needs updating during an upgrade? |

In this lesson, the Configuration Properties section is the primary focus for spotting deprecated properties. The remaining sections help confirm that properties are read in the right version and library module context.

### 2. Always Open the Appendix for the Exact Version

The default documentation page typically points to the latest version, whereas a project may be on an older Spring Modulith branch. A property marked deprecated in the 1.4 docs may no longer appear in the 2.2 property table; conversely, a new property in the current version might not exist in an older version.

Before looking things up, identify the actual version from your project's dependency management:

```kotlin
dependencies {
    implementation(platform(
        "org.springframework.modulith:spring-modulith-bom:<modulith-version>"
    ))

    implementation("org.springframework.modulith:spring-modulith-starter-core")
}
```

If the project uses Spring Boot dependency management or a version catalog, check where the Spring Modulith version is managed there. Do not infer the version solely from starter names or from whichever docs page happens to be open.

Then open the appendix corresponding to that release line. Read the Spring Boot Compatibility matrix first to check the platform. When the Spring Modulith version is managed transitively, inspect the dependency tree or dependency insight to find the actually resolved version.

### 3. Finding Deprecation Signs in the Configuration Properties Table

In the Configuration Properties section, each row typically includes the full property name, default value, and description. When scanning the table, look for phrases such as:

- `Deprecated as of ...`: the property was marked deprecated starting in the stated version.
- `Prefer ...`: the docs indicate the recommended replacement property.
- `Use ... instead` or `replaced by ...`: the new name or API to migrate to.
- `Removed in ...`: indication that the property was removed in a specific version, if explicitly noted in the docs or migration notes.

For example, in the Spring Modulith 1.4 appendix, the following property is marked deprecated as of 1.3:

```properties
spring.modulith.republish-outstanding-events-on-restart=true
```

The description specifies the replacement property:

```properties
spring.modulith.events.republish-outstanding-events-on-restart=true
```

This is a relocation of the property under the `events` namespace. Setting `true` still expresses the intent to republish outstanding event publications when the application restarts. The docs also note not to enable this option indiscriminately in multi-instance deployments, as another instance may still be processing the events.

In YAML, the configuration should be migrated as follows:

```yaml
# Old name: deprecated since Spring Modulith 1.3
spring:
  modulith:
    republish-outstanding-events-on-restart: true
```

```yaml
# Recommended new name
spring:
  modulith:
    events:
      republish-outstanding-events-on-restart: true
```

When migrating, delete the old configuration once you have verified the new configuration binds properly. Avoid leaving both names across multiple files or profiles, as future maintainers will struggle to tell which property is the primary source of configuration.

### 4. Comparing Changes Across Appendices

A good example of reading version history is comparing the 1.4 appendix with the current appendix. The 1.4 docs explicitly state that the old `spring.modulith.republish-outstanding-events-on-restart` property is deprecated as of 1.3 and recommend the new `events`-prefixed property. The 2.2 appendix lists the new property in the main configuration table.

| Documentation version | How it appears | How to interpret |
|---|---|---|
| 1.2 | Old property is listed as a configuration property | The old name is still the published name in this version's docs |
| 1.4 | Old property has a `deprecated as of 1.3` note and states replacement | Migrate configuration to the new name when upgrading |
| 2.2 | Configuration table lists the new property | Use the new name as the standard configuration; check metadata and migration notes if you need to determine backward compatibility of the old alias |

**Do not conclude that a property has been removed just because it no longer appears in the newer version's table.** The appendix table is a reference for published configuration and does not always list every backward-compatible alias. Also check configuration metadata, API constants, or release notes before concluding the old property no longer binds.

This is especially important for deprecated properties: a version may continue accepting the old name to aid migration, even though the documentation only recommends the new name. Keeping a compatible alias does not mean the team should continue using that alias in new configuration.

### 5. Checking Spring Boot Configuration Metadata

Spring Boot supports metadata describing properties provided by libraries. Metadata is typically packaged in `META-INF/spring-configuration-metadata.json`. IDEs can read this metadata to suggest properties, data types, default values, and deprecation warnings.

A deprecated property can have metadata like:

```json
{
  "name": "spring.modulith.republish-outstanding-events-on-restart",
  "type": "java.lang.Boolean",
  "deprecation": {
    "level": "warning",
    "reason": "Use the events-specific property instead.",
    "replacement": "spring.modulith.events.republish-outstanding-events-on-restart",
    "since": "1.3"
  }
}
```

This is an illustrative example of Spring Boot's deprecation metadata structure; read the actual contents from the JAR and dependency version used in your project.

Key metadata fields:

| Field | Meaning |
|---|---|
| `level` | `warning` or `error` |
| `reason` | Reason why the property was deprecated |
| `replacement` | Full replacement property name, if any |
| `since` | Version when deprecation began, if provided |

`warning` means the property still binds but should be replaced. `error` means the property is no longer managed and does not bind. Thus, a deprecation warning does not automatically mean the application has stopped working; it signals that configuration should be migrated before the alias is removed.

When the IDE does not display a warning, inspect the metadata inside the actual dependency JAR. A library might not provide complete metadata for every property; in that case, also cross-reference the appendix, release notes, and source code of the exact version.

### 6. Property Audit Process Before Upgrading

You can run a short audit pass before every Spring Modulith upgrade:

1. Record the current version and target version from the BOM or dependency management.
2. Open Appendix A of both versions to confirm Spring Boot compatibility.
3. Open Appendix B and list all `spring.modulith`-prefixed properties configured by the application.
4. Flag rows with deprecation notices, replacements, or default value changes.
5. Cross-reference JAR metadata and migration notes to determine whether each property still binds or has been removed.
6. Migrate configuration to the new names, update operational documentation, and remove old aliases.
7. Check configuration across all profiles, YAML files, environment variables, and command-line arguments.
8. Run startup checks or integration tests to confirm the new properties bind and actual behavior remains correct.

For example, search for Spring Modulith properties in config directories using ripgrep:

```bash
rg -n "spring\.modulith" src/main/resources src/test/resources
```

Then inspect `application-*.yml`, `application-*.yaml`, and `application-*.properties` files, as well as configuration passed through the deployment environment. A property might have been updated in `application.yml` while still retaining the old name in a production profile or Helm values.

Create an audit table with clear statuses:

| Current property | Status per appendix | Replacement | Action |
|---|---|---|---|
| `spring.modulith.republish-outstanding-events-on-restart` | Deprecated as of 1.3 | `spring.modulith.events.republish-outstanding-events-on-restart` | Switch to the new name and verify restart behavior |
| `spring.modulith.events.republish-outstanding-events-on-restart` | Published property in the new version | — | Use as the standard configuration name |

### 7. Verifying After Renaming Properties

Renaming a property is a runtime configuration change. Tests that merely check whether a YAML file exists are not sufficient; verify that Spring Boot binds the value and that the component consuming the property exhibits the expected behavior.

For properties bound via `@ConfigurationProperties`, you can write a context test to inspect the value after the application context initializes. For properties controlling event publication behavior, test the corresponding behavior in an integration test: whether outstanding event publications are handled according to the new configuration, and whether listeners or the registry operate properly.

Example checking an application-specific property with `@SpringBootTest`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

@SpringBootTest(properties = {
    "spring.modulith.events.republish-outstanding-events-on-restart=true"
})
class EventConfigurationTests {

    @Autowired
    Environment environment;

    @Test
    void usesTheCurrentPropertyName() {
        assertThat(environment.getProperty(
            "spring.modulith.events.republish-outstanding-events-on-restart",
            Boolean.class)).isTrue();
    }
}
```

The test above confirms Spring's `Environment` sees the property under its new name. It does not prove the entire republish mechanism works correctly; that behavior requires an integration test with an appropriate event publication registry and listener. When testing library properties, prefer assertions on the behavior controlled by the property rather than merely reading back the same string from `Environment`.

### 8. Reading Default Values and Descriptions Alongside Deprecation

A non-deprecated property can still change its default value or semantics between versions. When reading Appendix B, compare all three aspects:

- Property name and namespace.
- Default value.
- Behavior description and operational limitations.

For example, `spring.modulith.events.republish-outstanding-events-on-restart` defaults to `false`. Switching from the old name to the new name is not a reason to automatically enable the property. Enable it only when the system needs to recover outstanding publications and multi-instance deployment risks have been evaluated.

Similarly, `spring.modulith.runtime.verification-enabled` defaults to `false` and requires the `spring-modulith-runtime` artifact on the classpath. Adding the property to YAML without the runtime dependency will not create the desired startup check mechanism.

### 9. Common Mistakes When Reading the Appendix

| Mistake | Consequence | How to avoid |
|---|---|---|
| Reading the latest appendix instead of the project's version | Using properties not yet available in the current dependency | Determine the version from dependency management first |
| Searching only property names and skipping descriptions | Missing deprecations or default value changes | Read both the Description column and migration sections |
| Treating deprecated as already removed | Making false assumptions about binding behavior | Check the deprecation level and actual metadata |
| Seeing a property disappear and concluding it was definitely removed | May overlook backward-compatible aliases | Check release notes, metadata, and APIs of the exact version |
| Renaming in only a single configuration file | Other profiles still use the old property | Audit all configuration sources and deployment environments |
| Keeping both old and new properties | Hard to tell which configuration source takes effect | Keep only the standard name once migration is verified |
| Not reading default values | Runtime behavior changes even when the property name stays the same | Compare defaults and write tests for critical behavior |

### 10. Pre-Completion Upgrade Checklist

- [ ] Current Spring Modulith version and target version have been identified.
- [ ] Appendices of both versions have been cross-referenced.
- [ ] All `spring.modulith.*` properties in use have been inventoried.
- [ ] Deprecated properties have a replacement or a clear handling decision.
- [ ] Deprecation metadata has been checked where needed to distinguish `warning` vs `error`.
- [ ] Profile files, environment variables, and deployment configuration have been audited.
- [ ] Default values and property semantics have been compared.
- [ ] Tests confirm new properties bind and critical runtime behaviors remain correct.
- [ ] Legacy configuration and migration notes have been removed or updated.

Reading the appendix is a small yet crucial step in every upgrade. Combining the compatibility table, configuration properties list, deprecation metadata, and migration notes allows teams to detect outdated configuration early, move to supported property names, and keep application behavior predictable.

### References

- [Spring Modulith — Appendix (latest stable)](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith 1.4 — Appendix](https://docs.spring.io/spring-modulith/reference/1.4-SNAPSHOT/appendix.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Boot — Configuration Metadata Format](https://docs.spring.io/spring-boot/specification/configuration-metadata/format.html)
