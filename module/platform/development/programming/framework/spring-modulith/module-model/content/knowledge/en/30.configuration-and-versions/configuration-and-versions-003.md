# Checking the Spring Boot Compatibility Matrix

When adding Spring Modulith to a Spring Boot application, you need to choose a release train compatible with the Spring Boot generation the application uses. The two projects release versions independently: Spring Boot has its own version, and Spring Modulith has its own version. Therefore, you cannot deduce the Modulith version simply by copying the Boot version number.

The Spring Modulith compatibility matrix helps identify the Spring Boot baseline a release train was compiled against and the versions on which the project's examples were tested. Reading these two columns properly avoids confusing the technical baseline with the example test coverage.

## 1. Distinguishing `compiled against` and `examples tested against`

Spring Modulith's compatibility appendix has two columns directly related to Spring Boot:

| Column | Meaning |
|---|---|
| Spring Boot Version (compiled against) | The baseline version against which the Spring Modulith release train is compiled and developed |
| Spring Boot Version (examples tested against) | The Spring Boot versions on which the documentation examples were tested |

These two columns do not mean the same thing. For example, Spring Modulith 1.4 is compiled against Spring Boot 3.5, while its examples are tested against Boot versions 3.1 through 3.5. That does not mean every combination of libraries, plugins, and application dependencies is equally guaranteed to be compatible across the entire range.

When choosing a version for a new project, prioritize the release train built for the Spring Boot generation the application uses. The `examples tested against` column is supplemental information about documentation test coverage and should not be interpreted as a support guarantee for every possible combination.

## 2. Matching a Spring Boot Generation with a Spring Modulith Release Train

The table below summarizes the release train pairings by Spring Boot baseline. For 1.x lines, the baseline is documented in Appendix A. For 2.x lines, combine the GA release announcements of each generation because the current Appendix A table still retains an older snapshot row.

| Spring Boot generation | Matching Spring Modulith release train | Published baseline |
|---|---|---|
| 4.2.x | 2.2.x | Spring Modulith 2.2 is built with Boot 4.2 and Framework 7.1 |
| 4.1.x | 2.1.x | 2.1 moved to Boot 4.1 |
| 4.0.x | 2.0.x | 2.0 set the baseline to Boot 4 and Framework 7 |
| 3.5.x | 1.4.x | 1.4 is compiled against Boot 3.5 |
| 3.4.x | 1.3.x | 1.3 is compiled against Boot 3.4 |
| 3.3.x | 1.2.x | 1.2 is compiled against Boot 3.3 |
| 3.2.x | 1.1.x | 1.1 is compiled against Boot 3.2 |

This is a pairing by release train and baseline, not a statement that any patch releases can be mixed arbitrarily. For an application using a specific patch version, check the release notes and dependency management of that exact version before upgrading.

Examples of stable releases as of November 27, 2026:

| Release train | Published release |
|---|---|
| Spring Modulith 2.2 | `2.2.0` GA |
| Spring Modulith 2.1 | `2.1.3` |
| Spring Modulith 2.0 | `2.0.10` |

For a Spring Boot 4.2 application, Spring Modulith 2.2.0 is the latest release train at this time. For an application still on Boot 4.1 or 4.0, choose the corresponding Modulith branch rather than upgrading Modulith alone to 2.2 while keeping an older Boot version.

## 3. Notes on the Current Appendix A Table

The Spring Modulith Appendix page carries the 2.2.0 version header, yet the Appendix A table at the time of writing still displays a `2.0 (snapshot)` row compiled against `4.0 SNAPSHOT`. That row is old snapshot data and does not reflect the baseline of Spring Modulith 2.2 GA.

To cross-reference 2.x release trains, read the corresponding GA announcements:

- Spring Modulith 2.0 GA confirms the project raised its baseline to Spring Boot 4 and Spring Framework 7.
- Spring Modulith 2.1 M1 moved to Spring Boot 4.1; 2.1 GA continues on that generation.
- Spring Modulith 2.2 GA is built with Spring Boot 4.2 and Spring Framework 7.1.

Therefore, do not copy the snapshot row verbatim from Appendix A and conclude that Spring Modulith 2.2 uses Boot 4.0. When overview docs and release announcements are out of sync, use the latest GA release notes to determine a release train's baseline and document the reference source clearly.

## 4. Reading the Detailed 1.x Table

Appendix A publishes the baselines and tested example ranges for 1.x release trains as follows:

| Spring Modulith | Boot compiled against | Boot examples tested against | jMolecules compiled |
|---|---:|---|---:|
| 1.4 | 3.5 | 3.1, 3.2, 3.3, 3.4, 3.5 | 2023.2 |
| 1.3 | 3.4 | 3.1, 3.2, 3.3, 3.4, 3.5 | 2023.1 |
| 1.2 | 3.3 | 3.1, 3.2, 3.3, 3.4 | 2023.1 |
| 1.1 | 3.2 | 3.1, 3.2, 3.3, 3.4 | 2023.1 |

The matrix also records the jMolecules versions tested alongside it. If the application uses jMolecules, check both the compiled and tested jMolecules columns rather than checking Spring Boot alone. When the project does not use jMolecules, this column is not a deciding factor for choosing the Modulith release train.

For example: a Boot 3.5 application should start with Modulith 1.4 because that is the release train compiled against Boot 3.5. Even though Modulith 1.3's examples were tested on Boot 3.5, that does not change the 3.4 baseline of the 1.3 branch.

## 5. Why Does Spring Modulith 2.x Require the Boot 4 Generation?

Spring Modulith 2.0 is a major release with a foundational baseline change. The project upgraded to Spring Boot 4 and Spring Framework 7. Subsequent release trains in the 2.x line continue following the corresponding Boot 4 generations:

```text
Spring Boot 4.0  ──> Spring Modulith 2.0
Spring Boot 4.1  ──> Spring Modulith 2.1
Spring Boot 4.2  ──> Spring Modulith 2.2

Spring Boot 3.5  ──> Spring Modulith 1.4
Spring Boot 3.4  ──> Spring Modulith 1.3
Spring Boot 3.3  ──> Spring Modulith 1.2
Spring Boot 3.2  ──> Spring Modulith 1.1
```

Do not treat Modulith's major version as merely a feature number. When the Boot or Framework baseline changes, underlying APIs, auto-configuration, transitive dependencies, and integration behavior can change with it. Upgrading from Modulith 1.x to 2.x generally needs to be evaluated as a Spring Boot platform upgrade, not just changing a number in a dependency.

If an application is on Boot 3.5 and has no plan to upgrade to Boot 4 yet, use the matching Modulith 1.4 branch. When you want to move to Modulith 2.x, plan the upgrade to Boot 4 and Framework 7 and review the relevant migration notes beforehand.

## 6. Using the Spring Modulith BOM to Synchronize Artifacts

Spring Modulith consists of multiple separate artifacts, such as `spring-modulith-core`, `spring-modulith-events-jdbc`, `spring-modulith-events-jpa`, `spring-modulith-docs`, and `spring-modulith-test`. An application may use several artifacts at once. If you assign versions to each artifact manually, it is very easy to end up with a mix from different release trains.

Spring Modulith provides the `spring-modulith-bom` BOM to manage versions of artifacts belonging to the same release train. Declare the BOM once and omit versions on individual Modulith dependencies.

### Maven

Example for an application using Spring Boot 4.2 and Spring Modulith 2.2.0:

```xml
<properties>
    <spring-modulith.version>2.2.0</spring-modulith.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>${spring-modulith.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The Spring Boot parent or `spring-boot-dependencies` BOM continues to manage Boot's core dependencies. The Spring Modulith BOM manages Modulith artifacts. Both BOMs have complementary responsibilities.

### Gradle Kotlin DSL

```kotlin
dependencies {
    implementation(platform("org.springframework.modulith:spring-modulith-bom:2.2.0"))

    implementation("org.springframework.modulith:spring-modulith-starter-core")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
```

If using Gradle Groovy DSL, the equivalent declaration is:

```groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')

    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Replace `2.2.0` with the release train matching your application's Spring Boot version. Do not declare one Modulith version in the BOM and a different version on an individual artifact, unless conducting a controlled dependency experiment.

## 7. Choosing Starters and Artifacts by Feature

Spring Modulith allows using individual artifacts or starters to declare common feature groups. Some options:

| Need | Commonly used artifact/starter |
|---|---|
| Module model and runtime core | `spring-modulith-starter-core` |
| Testing application modules | `spring-modulith-starter-test` in test scope |
| Event Publication Registry with JDBC | `spring-modulith-starter-jdbc` |
| Event Publication Registry with JPA | `spring-modulith-starter-jpa` |
| Event Publication Registry with MongoDB | `spring-modulith-starter-mongodb` |
| Generating PlantUML and module documentation | `spring-modulith-docs` in test scope; the test starter also includes this artifact |
| Actuator support for module structure | `spring-modulith-starter-insight` in runtime scope |

You do not need to add every starter. Pick the exact feature groups the application uses and let the BOM manage their versions. When adding a persistence starter for the event registry, you also need to configure the database and transactions appropriate for the chosen implementation.

## 8. Inspecting the Dependency Tree on Compatibility Errors

If the build encounters `NoSuchMethodError`, `ClassNotFoundException`, auto-configuration failures, or missing APIs, inspect the dependency tree before changing code.

Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.modulith
```

Gradle:

```bash
./gradlew dependencyInsight \
    --dependency spring-modulith \
    --configuration runtimeClasspath
```

Check both `compileClasspath` and `runtimeClasspath` if the error only occurs during compilation or startup. Look for signs such as:

- Modulith artifacts in the same group having different versions.
- A starter pulling in a transitive version not on the expected BOM release train.
- A dependency declaring a direct version that overrides the BOM-managed version.
- The project using Boot 3.x with Modulith 2.x dependencies, or Boot 4.x with Modulith 1.x dependencies.
- Another plugin or integration library requiring an incompatible Spring Framework generation.

Once the cause is identified, adjust dependency management in one central place. Avoid adding scattered exclusions or version pins before understanding which dependency is pulling in the unwanted version.

## 9. Release Train Upgrade Process

When upgrading Spring Boot or Spring Modulith, follow a controlled sequence:

1. **Identify the current baseline:** record the current versions of Spring Boot, Spring Framework, Spring Modulith, and the starters in use.
2. **Consult the compatibility matrix:** choose the Modulith release train compiled against the target Boot generation.
3. **Read the release notes:** check major/minor changes, migration notes, and upgraded foundational dependencies.
4. **Update the BOM:** change the single Modulith version in dependency management rather than updating individual artifacts piecemeal.
5. **Inspect the dependency tree:** confirm all Modulith artifacts share the same release train without version overrides.
6. **Run appropriate checks:** compile, unit tests, architecture tests, module integration tests, and startup checks in a development environment.
7. **Verify persistence/event integration:** if using JDBC, JPA, MongoDB, or externalization, confirm schema and transaction behavior align with the new release.
8. **Record the new baseline:** update technical documentation so the next upgrade has a clear reference point.

Do not upgrade Boot and Modulith in two uncoordinated waves without checking dependencies. If changing both at the same time, keep them aligned to the same release train branch and use tests to distinguish Boot platform issues from Modulith changes.

## 10. Common Pitfalls When Reading the Compatibility Matrix

| Misconception | Correct understanding |
|---|---|
| Boot 4.2 means Modulith 4.2 | The two projects are versioned independently; Boot 4.2 pairs with Modulith 2.2 |
| Use the latest Modulith for any Boot version | Choose the release train based on the Boot baseline; do not just pick the highest number |
| `examples tested against` is the same as `compiled against` | These are two distinct pieces of information in Appendix A |
| An example running on Boot 3.5 proves all 1.3 artifacts are fully compatible | Respect Modulith 1.3's 3.4 baseline and use the 1.4 release train for Boot 3.5 |
| Appendix A always reflects every latest GA | Check update dates and cross-reference release announcements; the current table still shows an old 2.0 snapshot row even though 2.2 is GA |
| Only `spring-modulith-core` needs to be aligned | Other Modulith artifacts must also share the same release train; use the BOM to manage them |
| Spring Modulith BOM replaces Spring Boot BOM | Each BOM manages a different set of dependencies |
| A successful build guarantees runtime compatibility | You still need to verify startup, auto-configuration, persistence, and integration tests |

## 11. Version Selection Checklist

- [ ] Identified the exact Spring Boot major/minor version of the application.
- [ ] Selected the Spring Modulith release train matching the corresponding Boot baseline.
- [ ] Distinguished between the `compiled against` and `examples tested against` columns.
- [ ] Checked the release notes of the target GA version.
- [ ] Accounted for snapshot rows or stale entries in the compatibility matrix.
- [ ] Declared `spring-modulith-bom` once in dependency management.
- [ ] Individual Modulith artifacts do not declare versions conflicting with the BOM.
- [ ] Spring Boot BOM and Spring Modulith BOM remain managed separately according to their responsibilities.
- [ ] Inspected the dependency tree whenever version conflicts or classpath errors occurred.
- [ ] Verified compilation, architecture tests, module integration tests, and startup after upgrading.

The compatibility matrix helps choose the right release train for your Spring Boot platform. By combining the compiled baseline, tested example range, release notes, and the Spring Modulith BOM, teams can keep artifacts on the same generation, reduce classpath errors, and plan upgrades in a controlled manner.

## References

- [Spring Modulith – Appendix A: Spring Boot Compatibility](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith – Using Spring Modulith and the BOM](https://docs.spring.io/spring-modulith/reference/)
- [Spring Boot – Spring Project Version Mappings](https://spring.io/projects/generations/)
- [Spring Modulith 2.2 GA, 2.1.3, and 2.0.10 released – November 19, 2026](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/)
- [Spring Modulith 2.1 GA – June 11, 2026](https://spring.io/blog/2026/06/11/spring-modulith-2-1-ga-2-0-7-and-1-4-12-released/)
- [Spring Modulith 2.0 GA – November 21, 2025](https://spring.io/blog/2025/11/21/spring-modulith-2-0-ga-1-4-5-and-1-3-11-released/)
- [Spring Modulith 1.4 GA – May 28, 2025](https://spring.io/blog/2025/05/28/spring-modulith-1-4-1-3-6-and-1-2-13-released/)
