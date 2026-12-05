# Cross-Checking Querydsl Versions and Compatible Library Lines

Integrating Querydsl with Spring Data is not just picking a version number and adding a dependency. A working setup must align simultaneously with the project's Spring Data release train, store module, Querydsl distribution branch, persistence namespace, annotation processor, and JDK.

Two dependencies having the same artifact name or the same version number are not enough to conclude compatibility. Conversely, Java imports still starting with `com.querydsl` do not prove the JARs come from the same distribution branch either.

This lesson guides building a compatibility matrix and spotting mismatches across Q-type generation, compilation, and repository execution. Version placeholders in the examples are slots to fill from a verified dependency set, not a recommendation for a single latest version across all projects.

## 1. Objectives and Scope

After this lesson, you will be able to:

- Distinguish Spring Data versions from Querydsl versions.
- Identify the original artifact branch and fork branches via dependency coordinates.
- Cross-check the `javax.persistence` and `jakarta.persistence` namespaces in JPA integration.
- Align core, adapter, and annotation processor to a suitable release set.
- Explain why a successful IDE build does not prove runtime and CI use the same library set.
- Pick the right evidence when troubleshooting missing Q-types, missing classes, or mismatched method signatures.

The shared scope belonging to Spring Data Commons includes abstractions such as `QuerydslPredicateExecutor`, predicates, and repository infrastructure. Querydsl execution is supported by the store module; do not assume every Spring Data module has the same integration capabilities.

The sections on EntityManager namespaces and JPA classifiers apply only to JPA integration. Querydsl SQL or an adapter for another store type must be cross-checked against its own artifact set.

## 2. Which Versions Must Be Cross-Checked?

A project may contain several independent version systems:

| Component | What to Identify? | Why It Matters? |
| --- | --- | --- |
| Spring Boot, if used | Version and dependency management applied | May manage Spring Data versions alongside other dependencies |
| Spring Data release train | Release set selected by the project | Keeps Spring Data modules within a compatible set |
| Spring Data Commons | Actual resolved version | Provides repository contracts and shared integration |
| Store module | For example, JPA module or another module in use | Provides implementation and Querydsl support scope |
| Querydsl | Group, artifact, version, and classifier | Identifies the exact expression library and adapter |
| Annotation processor | Branch, version, and processor path configuration | Generates Q-types from the domain |
| Persistence API and provider | Appropriate namespace and version | Determines EntityManager type and annotations used |
| JDK and build tool | Versions used on developer machines and CI | Affects compilation and annotation processing |

Do not pick Querydsl by matching Spring Data's major version number. The projects have separate release cycles and versioning schemes.

If using Spring Boot, start from the dependency management and documentation of the Boot version in use. Do not assume the BOM manages every artifact of every fork or every dependency on the processor path.

If not using Boot, you still need a consistent Spring Data version set via an appropriate dependency management mechanism. Avoid picking individual Spring Data modules merely because each has a newer standalone release.

## 3. Distinguishing Artifact Branches and Java Packages

### 3.1. Dependency Coordinates Identify the Distribution Source

Two coordinate families to recognize in the Querydsl ecosystem:

| Distribution Family | Common Group | Sample Artifacts |
| --- | --- | --- |
| Original Querydsl | `com.querydsl` | `querydsl-core`, `querydsl-jpa`, `querydsl-apt` |
| OpenFeign Querydsl fork | `io.github.openfeign.querydsl` | Corresponding Querydsl artifacts released by that branch |

Which family a Spring Data release supports or is tested against, and to what extent, must be checked in that specific release's documentation and release notes. Do not infer from a fork's existence that every Spring Data version supports all of the fork's features.

Nor should you compare version numbers across two branches as if they shared a single release axis. A higher number on one branch does not by itself prove it directly replaces every version on another branch.

### 3.2. A Different Group Does Not Mean Different Java Packages

A fork may preserve compatible Java packages such as:

```java
import com.querydsl.core.types.Predicate;
import com.querydsl.core.types.dsl.BooleanExpression;
```

Therefore, switching a dependency group to `io.github.openfeign.querydsl` does not mean changing imports to a Java package named after the new group.

Packages and API signatures must be verified against the actual library. An unchanged class name only indicates the same class identifier; it does not prove every constructor, method, and behavior is identical.

### 3.3. Mixing Two Branches Can Cause Duplicate Classes

Consider a dependency graph containing:

```text
com.querydsl:querydsl-core:VERSION_A
io.github.openfeign.querydsl:querydsl-core:VERSION_B
```

Because the two coordinates have different groups, dependency management tools do not automatically treat them as two versions of the same module to pick one and evict the other.

If both JARs contain the same fully qualified class names, the classpath can suffer class duplication. Depending on packaging and classloading order, the application might load a different class from the one expected.

Consequences can include compilation errors, duplicate-class warnings, or runtime linkage errors such as `NoSuchMethodError`. Never rely on classpath ordering as a "works for now" configuration.

The rule is to choose one Querydsl family appropriate for your integration stack, then control transitive dependencies that pull the other family in. Any combined exception must rest on verified compatibility, not on the fact that the application started once.

## 4. The JPA Namespace Is a Separate Compatibility Axis

### 4.1. javax.persistence and jakarta.persistence Are Two Different Types

These two imports do not represent the same Java type:

```java
import javax.persistence.EntityManager;
```

```java
import jakarta.persistence.EntityManager;
```

A Querydsl JPA API compiled against EntityManager from one namespace does not automatically accept an EntityManager from the other namespace merely because their short names match.

Cross-check all of these together:

- Entity annotations, such as `Entity` and `Id`.
- The persistence API on the compile classpath.
- The JPA provider and Spring Data JPA module integration.
- The `querydsl-jpa` variant in use.
- The annotation processor recognizing the corresponding entity annotations.

Do not fix namespace errors by adding both persistence APIs to the classpath and calling it a compatible migration. Doing so can hide missing-class errors while leaving two incompatible type systems in place.

### 4.2. Classifiers or Packaging Depend on Branch and Version

Some Querydsl distributions provide the Jakarta variant via a classifier. Example coordinates look like:

```text
com.querydsl:querydsl-jpa:Q_VERSION:jakarta
com.querydsl:querydsl-apt:Q_VERSION:jakarta
```

This is a pattern for releases that actually publish those variants. Check the artifacts and classifiers of your chosen version; do not copy classifier conventions from one branch blindly to every version or every fork.

Similarly, do not mechanically attach the `jakarta` classifier to every artifact. The expression core and the JPA adapter have different roles, and published variants must be checked per artifact.

Your cross-check matrix should capture:

| Domain and Provider | Matching Adapter | Matching Processor |
| --- | --- | --- |
| JPA stack using javax.persistence | Variant accepting javax JPA types | Variant recognizing corresponding javax annotations |
| JPA stack using jakarta.persistence | Variant accepting jakarta JPA types | Variant recognizing corresponding jakarta annotations |
| Non-JPA integration | Adapter for the store type in use | Suitable code generation mechanism, if needed |

The rows above describe compatibility conditions, not a single fixed version number for all projects.

## 5. The Annotation Processor Must Match the Chosen Library Set

Q-types such as `QCustomer` are typically generated during the annotation processing step. This is a separate compatibility layer, not merely a matter of having runtime dependencies.

At least three component sets must be distinguished:

| Component Set | Role |
| --- | --- |
| Application compile classpath | Compiles domain, repositories, and code using Q-types |
| Annotation processor path | Loads processor and its dependencies to generate code |
| Runtime classpath | Runs the application and query implementations |

These three sets can be resolved independently. Having the right persistence API on the application's compile classpath does not guarantee the processor sees that API.

Verify:

1. Which Querydsl family the processor belongs to.
2. Whether the processor version matches the core and adapter set.
3. Which namespace's domain annotations the processor recognizes.
4. Whether the processor has all dependencies it needs on the processor path.
5. Whether the generated sources directory is included in the compilation source set.

### 5.1. Do Not Rely on the Processor Always Being Auto-Discovered

How annotation processing is triggered depends on the JDK, build tool, and compiler plugin. Configure the processor path or equivalent mechanism explicitly according to your toolchain.

An IDE might run a processor on its own or retain Q-types from an earlier build. Therefore, an error-free IDE does not prove a clean CI environment will generate code.

A clean build is meaningful when it recreates Q-types from source and declared configuration rather than accidentally reusing stale output.

### 5.2. Stale Q-types Can Mask Version Mismatches

After switching branches, namespaces, or versions involved in code generation, regenerate Q-types using the selected processor set.

Do not manually bulk-edit Q-types to make them appear compatible with new dependencies. The next generation pass will overwrite those edits while the broken configuration remains.

Generated source is the output of a pipeline. For stable results, preserve the inputs, processor, and versions of that pipeline.

### 5.3. The Generated Annotation Is Not Enough to Identify the JPA Namespace

You may see in generated code:

```java
import javax.annotation.processing.Generated;
```

This annotation belongs to the JDK's annotation processing API, not JPA's Entity or EntityManager. Seeing `javax` here does not by itself prove a Jakarta project is using the wrong JPA variant.

Inspect the actual persistence types involved. Do not blindly replace every import starting with `javax` with `jakarta`; many packages have different histories and roles.

## 6. Building an Evidence-Based Compatibility Matrix

Instead of writing a single line "Querydsl version X is compatible," build a table with full context:

| Cross-Check Axis | Value to Record | Required Evidence |
| --- | --- | --- |
| Platform | Boot or other dependency management mechanism | Parent/BOM and effective dependency management |
| Spring Data | Release train, Commons, and specific module | Actual resolved versions |
| Support scope | Which integration patterns the module supports | Version-matched documentation and release notes |
| Querydsl family | Chosen artifact group | Full coordinates in the dependency graph |
| Querydsl stack | Core, adapter, and processor | Versions and classifiers resolved on each classpath |
| JPA namespace | javax or jakarta, if using JPA | Domain imports, APIs, and actual provider |
| JDK/build | JDK, toolchain, and compiler plugin | Configuration used in official build and CI |
| Q-types | How they are generated and compiled | Generated sources created from a clean build |
| Runtime | Packaged JAR set | Runtime dependency contents and minimal run result |

For any component lacking evidence, mark it explicitly as unverified rather than filling it in by guessing from framework names.

### 6.1. Order for Reviewing Documentation

A sound sequence:

1. Identify the platform release and module in use.
2. Read documentation or release notes for that exact release to determine Querydsl support scope.
3. Cross-check the corresponding Querydsl branch's documentation for JDK, adapter, classifier, and processor.
4. Verify whether the BOM or dependency management actually manages the declared coordinates.
5. Cross-check against the resolved dependency graph and actual classpaths.

Documentation defaulting to the latest version may describe a different stack from your project's. Record the matching documentation or release version when documenting technical decisions.

An example from another project is only a lead to investigate. If it differs in release train, namespace, or Querydsl branch, that example is not compatibility evidence.

### 6.2. Full Coordinates Matter More Than a Standalone Version Number

Record all components:

```text
groupId : artifactId : version : classifier (if any)
```

Also inspect packaging type if the project's resolution mechanism distinguishes variants by that attribute.

Example structural descriptor for an original Querydsl release with a corresponding Jakarta variant:

```text
Compile/runtime:
  com.querydsl:querydsl-core:Q_VERSION
  com.querydsl:querydsl-jpa:Q_VERSION:jakarta

Annotation processor path:
  com.querydsl:querydsl-apt:Q_VERSION:jakarta
  Persistence API and dependencies required by the processor
```

`Q_VERSION` must be replaced with a verified version. This layout does not certify any specific version and does not apply verbatim to the packaging of every fork.

Within a synchronized release set, keep core, adapter, and processor on the same published compatible set. If there is a reason to mix versions, gather concrete compatibility evidence—do not rely merely on all three artifacts resolving.

### 6.3. Two Namespace Variants Can Also Cause Duplicate Classes

Risk is not limited to differing groups. Two variants such as:

```text
A default querydsl-jpa from the release
A querydsl-jpa with a classifier for another namespace
```

can both contain Querydsl JPA classes with identical names.

If the dependency manager treats them as distinct coordinates or variants, both can land on the classpath. Inspect exact artifacts together with classifiers rather than just counting whether a single Querydsl version number appears.

## 7. Check Resolved Versions, Not Just Declared Versions

Dependency declaration files express intent. The final result can be affected by:

- BOMs, parents, and constraints.
- Transitive dependencies.
- Version overrides.
- Exclusions and dependency substitution rules.
- Lockfiles or resolution configurations.
- Separate classpaths for annotation processors and tests.

For example, a project might declare the adapter from one family while an intermediate library pulls core from another family into runtime. Reading only the declared adapter line misses this issue.

When inspecting the dependency graph, answer concrete questions:

1. Does any Querydsl artifact appear under both groups?
2. Which set do core and adapter come from?
3. Are both JPA variants present?
4. Do the processor path and compile classpath share the same branch and namespace?
5. Does packaged runtime differ from compile or test classpaths?
6. Have any dependencies been substituted, excluded, or forced?

A dependency convergence rule checking only matching group and artifact can fail to detect two JARs with different groups but overlapping packages. When needed, use duplicate-class checks or inspect classpath contents directly.

The annotation processor is usually needed only at compile time. Putting it and all its dependencies into runtime is not a substitute for configuring the processor path properly, and can drag in unintended libraries.

## 8. Diagnosing Failures by Root-Cause Layer

One symptom can have multiple causes. The table below points to what needs inspection:

| Symptom | Possibilities to Check | Evidence to Gather |
| --- | --- | --- |
| `QCustomer` not found at compile time | Processor did not run, annotations not recognized, wrong output or source set | APT config and generated sources from a clean build |
| Processor cannot find persistence types | Processor path missing API or wrong namespace used | Processor-specific dependencies and domain annotations |
| Cannot pass EntityManager into Querydsl JPA API | Adapter and application use two different namespaces | Full parameter types and actual constructors |
| `NoClassDefFoundError` involving javax/persistence or jakarta/persistence | Missing runtime library or wrong variant loaded | Runtime dependency graph and JAR containing caller class |
| `NoSuchMethodError` in a Querydsl class | Runtime class differs from API compiled against | Actual JAR sets at compile time and runtime |
| Duplicate classes in Querydsl packages | Mixed branches or mixed variants | List of JARs containing the same class names |
| Works in IDE but fails on clean CI | Uses stale output, different JDK, or different processor config | Toolchain, build config, and regenerated output |
| Repository fails to initialize | Module lacks support or integration misconfigured | Root cause error and module support scope for exact version |

Do not treat every error by bumping the Querydsl version. A lingering dependency under another group, a wrong classifier, or a processor path missing an API will not fix itself simply because the version number increases.

### 8.1. Distinguishing Missing-Class Errors from Signature Mismatches

`NoClassDefFoundError` indicates a required class could not be loaded, though you must examine the full cause and which class is referencing it.

`NoSuchMethodError` usually indicates code compiled against one API, while the class loaded at runtime does not provide that signature. This is why inspecting runtime matters rather than looking only at directly declared dependencies.

If you need to locate the source of a class in a diagnostic environment, you can inspect code source information:

```java
Class<?> type = com.querydsl.core.types.Predicate.class;

java.security.CodeSource source =
    type.getProtectionDomain().getCodeSource();

System.out.println(
    source == null
        ? "No code source information"
        : source.getLocation()
);
```

This helps identify where a class is loaded from in a specific environment. It does not replace inspecting the entire dependency graph, especially with special packaging or classloaders.

### 8.2. Verify You Imported the Right Type

Identical short names can mislead:

```text
Querydsl's Predicate
    differs from java.util.function's Predicate

javax.persistence's EntityManager
    differs from jakarta.persistence's EntityManager
```

Errors from wrong imports are not necessarily version errors. Check fully qualified class names before changing dependencies.

## 9. Process for Selecting or Upgrading a Compatible Stack

### Step 1: Identify the Target Platform to Keep

Specify the JDK, Spring Data release train, and store module the application will use. If upgrading the platform, pin down the target stack before choosing Querydsl artifacts.

### Step 2: Choose a Querydsl Family Supported by the Target Stack

Consult the exact release documentation. Record full group, version, and module support scope.

Do not switch families merely because you saw an example with a higher version number. Base decisions on compatibility and actual project needs.

### Step 3: Align Adapter and Namespace

For JPA, align domain, provider, persistence API, and Querydsl JPA variant. For other store types, use the matrix for the corresponding adapter.

### Step 4: Synchronize Processor and Classpaths

Pick core, adapter, and processor from the same verified set. Check transitive dependencies, classifiers, and the standalone processor path.

When removing artifacts from an old family, trace every path pulling them into the dependency graph rather than only editing one direct dependency.

### Step 5: Regenerate Q-types via the Standard Build Process

Regenerate sources from declared configuration. Ensure CI can run the exact same process with the intended JDK and toolchain.

Do not take the fact that old Q-types still compile as sufficient proof for a new processor set.

### Step 6: Verify Actual Integration per Module

Compilation proves partial compile-time API compatibility. Repository initialization and executing a minimal query provide evidence for the runtime integration path.

Then verify capabilities the application actually uses, such as nested-field predicates, sorting, pagination, or projections. A single simple query succeeding does not prove the entire API is supported.

### Step 7: Record the Final Set

Document version decisions and resolved dependencies according to project conventions. The final set must contain enough detail to reproduce in CI rather than relying on IDE caches or accidental classpath ordering.

## 10. Example: Verifying the Commons Integration Path

Assume domain `Customer` has a `country` property and `QCustomer` has been generated properly.

Repository:

```java
import org.springframework.data.repository.Repository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface CustomerRepository
        extends Repository<Customer, Long>,
                QuerydslPredicateExecutor<Customer> {
}
```

Query snippet inside a component injected with the repository:

```java
import com.querydsl.core.types.Predicate;

QCustomer customer = QCustomer.customer;

Predicate inVietnam = customer.country.eq("VN");

boolean found =
    customerRepository.exists(inVietnam);
```

This verification path touches:

1. Q-type generated and compiled.
2. Predicate type present with the right API.
3. Module repository implementation configured.
4. Adapter able to translate and execute the condition on the store.

Whether the result is true or false depends on data; either can be valid. The goal here is testing the integration path, not asserting a specific dataset must exist.

This is not a test of every Querydsl feature. If the application needs direct queries via the adapter's API, custom projections, or deeper query constructs, verify those exact usage paths additionally.

## 11. Three Cross-Check Scenarios

### Scenario A: Jakarta Domain, Adapter Still Using javax

Symptoms might be a constructor rejecting the application's EntityManager, or persistence classloading errors at runtime.

Resolution path:

- Confirm the namespace of domain and provider.
- Select the matching adapter variant within a supported branch.
- Re-check processor and persistence dependencies.
- Regenerate Q-types with the new configuration set.

Adding both persistence APIs just to make missing-class errors disappear does not resolve the mismatch between two EntityManager types.

### Scenario B: Adapter Group Changed, but Runtime Still Holds Old-Branch Core

Imports still start with com.querydsl so source code looks consistent. Yet the dependency graph may hold two JARs defining the same classes.

The resolution path is to locate the dependency path bringing in the lingering artifact, adjust dependency management or intentional exclusions, and then re-verify compile, processor, and runtime classpaths.

Bulk-changing imports to match the new artifact group will not solve duplicate classes.

### Scenario C: Works in IDE, but Fails to Generate Q-types on CI

Possibilities to check include processor not triggered, missing dependencies on the processor path, a different JDK, or stale generated sources masking errors.

The resolution path is to make the official build declare all required inputs and regenerate code in a clean environment. Choosing another version only makes sense after confirming a real compatibility mismatch.

## 12. Self-Check Exercise

1. Are two artifacts with the same version number but different groups guaranteed to belong to the same Querydsl branch?
2. Why can a fork with group io.github.openfeign.querydsl still use `import com.querydsl`?
3. If the domain uses jakarta.persistence, can that EntityManager be passed into an API accepting only `javax.persistence.EntityManager`?
4. Why are correct runtime dependencies still not enough to guarantee Q-type generation?
5. Does the appearance of `javax.annotation.processing.Generated` in a Q-type automatically prove the wrong JPA namespace is used?
6. Why should classifiers be checked when looking for duplicate artifacts?
7. What should be checked when an IDE build succeeds but clean CI fails?
8. Does `QuerydslPredicateExecutor` compiling guarantee every store module can execute it?

Suggested answers:

1. No. Distribution family and full coordinates must be identified.
2. Because dependency group and Java package are separate identifiers; a fork can preserve packages.
3. No. Those are two distinct Java types.
4. The processor has its own classpath, dependencies, and activation configuration.
5. No. That annotation belongs to the JDK's annotation processing API.
6. Variants can contain identical class names while resolving as distinct coordinates.
7. JDK, toolchain, processor path, APT configuration, source sets, and regenerated output.
8. No. The module must provide the corresponding implementation and support.

The guiding principle for selecting a library set is cross-checking the entire chain from platform, Querydsl branch, and namespace down to code generation and runtime. A compatible configuration must be reproducible via an explicit build process and capable of executing the query paths the application uses.