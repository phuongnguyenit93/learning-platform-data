# Distinguishing Documentation, the Current API, and the API of Your Active Version

## 1. Why Might a Valid Example Still Fail to Work?

You find a Spring Data example, copy the exact imports and method signatures, yet the IDE reports that a class or method does not exist. In another situation, the code compiles cleanly yet the application fails at runtime.

The cause may lie in comparing different versions:

- Documentation is written for a specific version or release line.
- Pages labeled `current` or `latest` may point to a version different from your project's.
- The dependency actually selected at build time may differ from a version written elsewhere in configuration.
- The library present at runtime may differ from the library seen by the IDE or compiler.

With **SPRING_DATA_COMMONS**, this divergence directly affects repositories, CRUD, pagination, sorting, projections, Query by Example, metadata, and auditing. Sharing the same abstraction name does not mean its contract and usage remain immutable across every release line.

The goal of this lesson is to build a cross-checking workflow: identify the actual library, pick the corresponding documentation, verify the API contract, and then verify store module capabilities.

## 2. Distinguishing Three Things Often Collectively Called "the API"

### 2.1. Documentation Is a Version-Scoped Description

"Spring Data documentation" can refer to several kinds of content:

| Documentation type | Questions it usually answers well |
| --- | --- |
| Reference documentation | Under what model does a feature work, and what are its configuration and limits? |
| API documentation, usually Javadoc | What are the exact types, methods, generics, parameters, and contracts? |
| Release notes | What did a version add, change, or fix? |
| Migration guide | What adjustments are needed when moving from an older line to a newer line? |
| Source code and source JARs | How is that exact library version implemented internally? |
| Tutorials or examples | Completing a specific scenario with the dependency set chosen by the example |

None of these replaces the others completely. A reference guide may intentionally omit imports and generic details; Javadoc may not present full store configuration; source code on a development branch may not yet match a released artifact.

Before following a page, know at least the **module** and **version** that the page describes.

### 2.2. The "Current API" Is a Moving Reference Point

In conversation, "the current API" usually refers to the API of the latest released version or whichever version the documentation site selects by default. It does not automatically mean "the API your project is currently using."

Labels such as `current`, `latest`, `stable`, or `snapshot` must be read alongside concrete version information:

- `current` and `latest` are labels whose targets can shift over time.
- `stable` indicates release status per the documentation host's organization; you still must check the version number.
- `snapshot` describes a development build, subject to change before release.
- Some versioned pages may still update across an entire maintenance line rather than staying fixed to a single patch release.

Bookmarking a link containing the word "current" is not enough to reproduce the exact knowledge seen at the time of reading.

This lesson does not need to pin a single number as "latest." Version milestones cited in examples serve as historical benchmarks to illustrate how to read API changes.

### 2.3. The API of Your Active Version Is the Contract from Actual Dependencies

For compilation, the usable API is defined by the artifacts on the project's compile classpath or module path.

For execution, loaded types and methods must be compatible with the libraries on the runtime classpath or module path.

Thus, there are two separate questions:

1. Which version does the compiler see?
2. Which version does the running application process actually load?

In a consistently managed build, these two are usually compatible. However, packaging configuration, deployment environments, dependency exclusions, or manual JAR placement can cause them to diverge.

Documentation does not change the bytecode your application holds. A method appearing on a newer docs page does not put it inside an older JAR.

## 3. Establish the Right Scope Before Looking Anything Up

### 3.1. An Ecosystem Name Is Not Enough to Identify an API

An application may simultaneously use:

| Component | Example identifier | Role in cross-checking |
| --- | --- | --- |
| Spring Boot | Boot parent or BOM | May manage the dependency version set |
| Spring Data BOM | `org.springframework.data:spring-data-bom` | Manages Spring Data module versions |
| Spring Data Commons | `org.springframework.data:spring-data-commons` | Shared contracts and infrastructure |
| Store module | `spring-data-jpa`, `spring-data-mongodb` | Store-specific APIs and execution capabilities |
| Spring Framework | Corresponding `spring-*` artifacts | Underlying infrastructure relied upon by components |
| Java | Compilation JDK and runtime environment | Language APIs, standard library, and platform requirements |

Do not infer the Commons version number directly from the Boot version number. Nor assume the BOM's version number equals the version number of every artifact managed by that BOM.

Dependency management coordinates a version set; it does not make every library share the same version number.

### 3.2. Packages Tell You Where to Look First

| Type or API | Source to check first |
| --- | --- |
| `CrudRepository`, `Pageable`, `ExampleMatcher` | Spring Data Commons |
| `JpaRepository`, `JpaSpecificationExecutor` | Spring Data JPA |
| `MongoRepository`, `MongoTemplate` | Spring Data MongoDB |
| `EntityManager`, `@Entity` | Jakarta Persistence API or the API matching your active line |
| Spring's `@Transactional` | Spring Framework |
| `Optional`, `UUID`, `BigDecimal` | Java API of the corresponding JDK |

A method seen when using `JpaRepository` may be inherited from a Commons interface. Therefore, inspect the entire inheritance hierarchy, not just the Javadoc page of the leaf interface.

Conversely, a feature present in Spring Data JPA does not automatically become a feature of every Commons repository or every other store.

### 3.3. Distinguishing Declared Version from Selected Version

In a Boot-based project, a dependency may omit an explicit version:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
```

This XML snippet assumes the project already has appropriate dependency management. It does not immediately reveal the Commons version number.

Commons may enter the project transitively via the store module. The selected version is further shaped by the parent, BOMs, direct declarations, profiles, and the build tool's dependency resolution rules.

Useful sources of evidence:

- The resolved dependency graph.
- Effective build configuration.
- Artifact metadata the IDE attaches to the opened class.
- Dependencies and JARs inside the actual packaged application.
- Loaded class origin details when investigating runtime skew.

For a Maven project, you can run:

```shell
mvn dependency:tree "-Dincludes=org.springframework.data"
```

This command displays Spring Data dependencies in the resolved tree. When suspecting a conflict, also inspect omitted or superseded dependencies using the appropriate plugin options rather than reading only a single line in the POM.

The effective POM explains merged configuration, while the dependency tree explains selected artifacts. These two views complement each other.

Do not override the Commons version merely to make a name from the documentation appear. First determine which dependency set the project is using.

## 4. Choosing the Right Documentation for a Specific Question

### 4.1. Use the Reference Guide to Understand Behavior

Suppose you want to understand the difference between `Page<T>` and `Slice<T>`. The reference guide for your exact Spring Data line explains the intent, pagination mechanics, and potential costs.

Then consult the store documentation to see whether your query supports that return type and what limitations apply.

A Commons reference guide describes the shared abstraction; that description does not prove every query type in every store supports every combination.

### 4.2. Use Javadoc to Pin Down the Exact Contract

When writing code, check:

1. Fully qualified class name.
2. Interfaces or superclasses the type extends.
3. Exact method signature.
4. Generic types and return type.
5. Required parameters, nullability, and documented exceptions.
6. Annotations/tags such as `Since`, deprecated notices, or links to replacement APIs.

`Since` helps identify when an API was introduced, though not every doc section carries this tag. Not seeing `Since` does not prove the API existed in all prior versions.

Also pay attention to overloads: two methods with the same name can take different parameters and carry different contracts. Do not stop after searching just the method name string.

### 4.3. Use the Migration Guide When Crossing Release Lines

A change might not be adding or removing a method. It may lie in:

- Inheritance relationships between interfaces.
- Annotation packages or underlying types.
- Java or Spring Framework requirements.
- Configuration defaults.
- Repository detection mechanisms.
- Conversion, nullability, or query behavior.

Release notes state what changed; migration guides help identify what action the project must take. When upgrading across multiple release lines, inspect relevant changes across every intermediate step instead of comparing only the start and end pages.

### 4.4. Use Source Matching the Exact Release

Source on the `main` branch reflects the development state of that branch. It can differ from released JARs and from your project's dependencies.

When checking implementation details, prefer the source JAR attached to your active artifact or source at the tag/commit matching that release. Only then compare against another version to understand changes.

Implementation code is evidence of how a given library release performs work. Internal details not promised in the public contract can change; do not build application logic around an accidentally observed internal detail.

## 5. Example 1: Docs Have `ListCrudRepository`, Project Does Not

### 5.1. Scenario

An example uses:

```java
import java.util.UUID;

import org.springframework.data.repository.ListCrudRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, UUID> {
}
```

Yet the project's actual dependency belongs to the Commons 2.7 line. The IDE reports `ListCrudRepository` cannot be found.

This is an explainable version difference: `ListCrudRepository` was introduced in the 3.0 line. A documentation page showing this interface is not proof that a 2.7 JAR contains it.

The numbers 2.7 and 3.0 here serve to illustrate a historical change, not a recommendation to adopt either as a new baseline.

### 5.2. If the Goal Is to Keep the Current Dependency Line

Use the contract available in the active version:

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, UUID> {
}
```

With `CrudRepository`, `findAll()` returns `Iterable<Product>`. If the caller needs a `List`, convert it explicitly:

```java
import java.util.ArrayList;
import java.util.List;

List<Product> result = new ArrayList<>();
products.findAll().forEach(result::add);
```

This snippet assumes `products` is a repository bean configured for a store. Do not cast `Iterable` to `List`, because the implementation might not return a `List`.

This conversion loads all results into a list. It does not replace pagination when datasets are large.

### 5.3. If the Goal Is to Use the New API

Evaluate upgrading the entire related dependency set and platform:

- Spring Boot release line, if the project uses Boot.
- Spring Data BOM and store modules.
- Spring Framework.
- Corresponding Java version, persistence API, drivers, or providers.
- Changes required by migration guides.

Do not treat adding a new Commons version directly into the POM as the whole upgrade process. Doing so may silence the "interface not found" error while creating an incompatible library set.

The decision should rest on project needs: keeping the old contract may suffice; adopting new features may warrant a clearly scoped upgrade.

## 6. Example 2: Same Interface Name, Changed Inheritance Hierarchy

### 6.1. Implicit Assumption in Older Code

A repository declares only:

```java
import java.util.UUID;

import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends PagingAndSortingRepository<Product, UUID> {
}
```

In the 2.7 line, `PagingAndSortingRepository` extended `CrudRepository`. Callers could therefore use the CRUD group through this contract as well.

Starting in the 3.0 line, the corresponding sorting interfaces no longer automatically extend the CRUD group in that manner. Looking only at the interface name, you might assume the code still has all the old methods.

For example, the call:

```java
products.findById(productId);
```

may no longer compile when the repository declaration extends only the sorting interface in the newer API line.

### 6.2. Explicitly Declare Needed Capabilities

If the repository needs both CRUD and pagination/sorting:

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends CrudRepository<Product, UUID>,
                PagingAndSortingRepository<Product, UUID> {
}
```

Reading the contract becomes explicit:

- `CrudRepository` provides the CRUD operation group.
- `PagingAndSortingRepository` provides the corresponding pagination and sorting operations.

In lines offering list-returning variants, you can consider `ListCrudRepository` and `ListPagingAndSortingRepository` when appropriate and supported by the version. Inspect individual method signatures rather than batch-renaming interfaces blindly.

### 6.3. Lesson on Reading Javadoc

A method missing from a type's directly declared method list may appear via inheritance. Conversely, when inheritance relationships change, a method previously available via a parent interface may no longer belong to the current contract.

Therefore, when checking a call, trace:

```text
Declared type of the repository variable
        |
        v
Application repository interface
        |
        v
Parent interfaces in that exact version
        |
        v
Method signatures actually available
```

Do not conclude that Commons "deleted CRUD" just because a sorting interface no longer includes CRUD through its legacy inheritance hierarchy.

## 7. Example 3: Return Type Mismatch from Misreading the Contract

Suppose the application's repository extends `CrudRepository<Product, UUID>`, yet the author looked at an example of a list-returning interface:

```java
List<Product> all = products.findAll();
```

An error occurs because the return type of `CrudRepository.findAll()` is `Iterable<Product>`, not `List<Product>`.

Check:

1. With what type is `products` declared?
2. From which interface is `findAll()` inherited in that version?
3. Does the application interface redeclare the method with a valid return type?
4. Does the example being read use Commons directly, or a store interface with a different contract?

Two pieces of code both calling `findAll()` do not necessarily share the same return type at compile time.

Do not fix this error with an unwarranted cast. Choose the right receiving type, convert explicitly, or select a repository contract suited to your version and store.

## 8. Existing in Commons Does Not Mean the Store Supports Every Usage

After verifying the class and method exist in the JAR, another cross-check layer remains.

### 8.1. Three Levels of Verification

| Level | Question | Example |
| --- | --- | --- |
| API | Do the type and method exist? | `ExampleMatcher`, `Pageable`, projection interfaces exist |
| Integration | Does the store support that specific usage? | Can that query type use QBE or this projection style? |
| Behavior | Do actual results and cost meet requirements? | Does it issue count queries, fetch extra data, or depend on auditing callbacks? |

For example:

- `Pageable` expresses a pagination request; it does not guarantee every query kind executes pagination identically.
- Projection infrastructure does not guarantee every store reads only the fields appearing in the projection interface.
- `ExampleMatcher` does not turn arbitrary complex filtering into Query by Example.
- `@CreatedDate` requires store-specific auditing to be enabled and applied along the actual write path.
- Shared metadata does not replace all store-specific mappings and conversion rules.

### 8.2. Example with Query by Example

You find how to build a matcher in the Commons docs for the right version. The code constructing `Example<Product>` compiles cleanly.

Before concluding the feature is used correctly, also check:

- Whether the store module supports Query by Example.
- Supported property types and matching modes.
- Whether the repository includes the corresponding executor contract.
- Whether the probe accidentally carries default values acting as filter criteria.
- Whether string-matching behavior depends on datastore capabilities and configuration.

Version-accurate documentation resolves questions about the contract. It must still be read alongside store documentation and real data to assess behavior.

## 9. Distinguishing Source, Binary, and Behavioral Compatibility

### 9.1. Source Compatibility

Does source code continue to compile against the new library set?

The `PagingAndSortingRepository` inheritance example shows how an API change can remove a previously valid call from the contract exposed by a repository variable.

Changes to generics, overloads, or return types can also cause the compiler to resolve things differently or reject code.

### 9.2. Binary Compatibility

Does compiled bytecode link cleanly against classes and methods at runtime?

An application may compile against a method in a newer library yet be deployed with a JAR lacking that signature. When the JVM performs linkage, errors such as `NoSuchMethodError` can occur.

`NoClassDefFoundError` can relate to a class missing at runtime; it also has other causes, such as a prior class-initialization failure. Read the root cause instead of assuming every such error stems from the Commons version.

`AbstractMethodError` can also signal that components no longer match a binary contract. The error name suggests an investigation direction; it does not replace checking dependencies and stack traces.

### 9.3. Behavioral Compatibility

Does code that compiles and runs continue to satisfy business requirements?

Changes worth watching may include:

- How new entities/objects are detected.
- How nulls or invalid data are handled.
- Query, conversion, and mapping mechanisms.
- How auditing is applied.
- Query cost or fetching of related data.

Do not claim all items above change in every upgrade. They are checkpoints to inspect whenever release notes, migration guides, or application behavior indicate relevance.

These three compatibility levels represent three different kinds of evidence. A successful build is necessary, yet does not prove all runtime linkage and behavior are sound.

## 10. Cross-Checking Workflow When Docs and Project Disagree

### Step 1: Describe Precisely What Is Failing

Record:

- Full type name or import.
- Desired method signature.
- Declared type of the variable receiving the call.
- Whether the error happens in the IDE, at compile time, during context startup, or when running a query.
- Which module and documentation version the example came from.

"Repository doesn't work" is not enough to distinguish a missing dependency, missing bean, misspelled property, or API linkage failure.

### Step 2: Identify Resolved Dependencies

Cross-check at least Commons and the store module. If Boot or a BOM is present, determine which version set they manage.

When suspecting runtime issues, check both the deployed application package and the library-loading environment. A dependency tree on a dev machine does not prove the runtime environment loads the same JARs.

Do not change versions in this step. The purpose is to establish the current state so later changes have solid evidence.

### Step 3: Open Documentation for the Exact Module and Version Line

Use the version selector or locate the matching published docs. Verify the version number displayed on the page itself rather than relying solely on browser tab titles or search snippets.

If a source publishes docs per minor or maintenance line, note that scope. When a bug might relate to a patch release, check release notes and source for the specific artifact.

If a page redirected, verify the final destination. An old link may land on docs different from what the original sharer intended.

### Step 4: Verify APIs and Inheritance Relationships

Verify the class, method, parameters, return type, and parent interfaces.

Cross-check Commons APIs with store APIs if the method is inherited. Pay attention to the exact overload, avoiding copying a signature from another example solely because the method names match.

If Javadoc is unclear, inspect the source JAR or class attached by the IDE to the resolved artifact.

### Step 5: Verify Store Support and Configuration

If the API exists yet the operation fails, inspect:

- Store query capabilities and supported return types.
- Domain mapping.
- Repository registration and scan scope.
- Relevant auditing, transaction, or callback configuration.
- Platform prerequisites documented as required.

Failures in this step are not necessarily solved by upgrading Commons.

### Step 6: Choose One Targeted Remediation Path

Three common paths exist:

| Path | When appropriate | What must be clarified |
| --- | --- | --- |
| Adjust code to the available API | Current functionality meets requirements | Use the actual contract; do not rely on unavailable APIs |
| Use a store-supported alternative | Shared API does not cover the specific need | Place implementation in the right layer; accept store coupling |
| Upgrade the dependency set | New features or maintenance policies require it | Coordinate versions, read migration guides, verify changes |

Do not simultaneously change Commons, the store module, the driver, and query code without knowing the goal of each edit. When a full platform upgrade is chosen, record it clearly as a correspondingly scoped change.

### Step 7: Verify at the Required Level

After making adjustments:

1. Compile using the actual build configuration.
2. Start the context with the target repository.
3. Run the relevant operation against controlled data.
4. Inspect the packaged dependency set if the failure occurred at runtime.
5. Observe query behavior and cost if changes could affect them.

You do not need to re-test every feature just because you changed how `Iterable` is consumed. Verification scope should match the change and symptoms under investigation.

## 11. Table of Symptoms and Evidence to Gather

| Symptom | Possibilities to distinguish | Evidence to collect |
| --- | --- | --- |
| IDE cannot find class | Missing dependency, wrong import, or API absent in current version | Resolved artifact and version-matched Javadoc |
| Compiler cannot find method | Wrong variable type, wrong overload, or different inheritance hierarchy | Method signature and interface hierarchy for that exact version |
| Cannot assign `Iterable` to `List` | Misread return contract | Interface actually providing the method |
| `NoSuchMethodError` at runtime | Compile and runtime mismatch | JAR loaded at runtime vs. JAR used at build time |
| Repository fails to create | Config, repository scanning, store binding, or startup query error | Root cause in logs and related configuration |
| Derived query reports invalid property | Method name mismatches domain or mapping interpreted differently | Java properties and path recognized by the parser |
| Auditing annotations present yet fields stay null | Auditing not enabled or write path bypasses auditing | Store configuration and actual write operation |
| Fails only in deployment environment | Different artifact, runtime, or configuration | Actual packaged application and environment info |

This table helps separate version-API issues from configuration and data issues. One symptom can have multiple causes; always follow root causes rather than blaming everything on "outdated docs."

## 12. Reading Deprecations and Replacement APIs

An API marked deprecated may still exist and work in your active version. This marker communicates guidance the library authors want to convey; it does not prove the method has already been removed.

When encountering a deprecation:

1. Read the rationale and replacement link.
2. Check whether the replacement API exists in your current version.
3. Compare differences in parameters, results, and behavior.
4. Consult the migration guide if the change ties into a release-line upgrade.
5. Migrate and test the affected scope.

Metadata such as `forRemoval = true` expresses intent to remove, yet does not guarantee the API disappears in the very next release.

Do not swap a deprecated API for a new snippet simply because the names look similar. The replacement API may require different state handling, data, or configuration.

## 13. Recording Versions So Others Can Reproduce

When sharing an example or technical conclusion, record relevant details:

| Item | Information to record |
| --- | --- |
| Task under examination | CRUD, pagination, projection, QBE, auditing, or fragments |
| Dependency management platform | Boot/BOM release line and version, if applicable |
| Actual dependencies | Resolved Commons and store module versions |
| Java | Compilation JDK and runtime Java when they differ |
| Documentation | Module name, displayed version, and specific page |
| API | Fully qualified type names, method signatures, required parent interfaces |
| Outcome | Observed compilation, repository initialization, and behavior |
| Conclusion scope | What was verified and untested boundaries |

You can write a concise note such as:

> Example uses a repository extending CrudRepository and PagingAndSortingRepository. Results were cross-checked against Commons Javadoc for the exact resolved dependency line, then a paginated query was executed through the active store.

In a real record, fill in concrete version numbers instead of writing only "latest Spring Data" or "current docs."

If comparing against documentation from another version, state both your active version and the compared version. That helps readers distinguish current-state description from upgrade proposals.

## 14. Self-Check Exercises

### Scenario A: `ListCrudRepository` Is Missing

The project resolves Commons 2.7. A tutorial uses `ListCrudRepository`.

**Conclusion to draw:** the example requires an API added in 3.0, while the current JAR does not contain it. Choose `CrudRepository` and handle the return type appropriately, or evaluate upgrading the dependency set. Do not fix it by importing a similarly named class from another library.

### Scenario B: Cannot Call `findById` After Switching Release Lines

The repository extends only `PagingAndSortingRepository`. After moving to the 3.0+ API line, code calling `findById` fails to compile.

**Conclusion to draw:** check inheritance changes. If both capability groups are needed, explicitly add the appropriate CRUD contract. Do not treat this as evidence that all Spring Data repositories lost ID-lookup capability.

### Scenario C: Build Succeeds, Runtime Throws `NoSuchMethodError`

The dev machine compiles cleanly, yet the deployment package uses a JAR different from the one seen by the compiler.

**Conclusion to draw:** check the method signature and the actual JAR source loaded. Resolve the dependency or packaging skew before changing business logic.

### Scenario D: API Exists, Yet Query Is Unsupported

Commons provides the type expressing the request used by the code, yet the store does not support that combination.

**Conclusion to draw:** matching API documentation is not enough. Check the store's capabilities and choose an appropriate contract or implementation. Do not assume switching to newer Javadoc gives the datastore new capabilities.

## 15. Habits to Keep for Upcoming Lessons

Before following an example of repositories, pagination, projections, Query by Example, metadata, or auditing, identify three anchors: **which documentation version, which actual dependency version, and which store executes the operation**.

Use the reference guide to understand the model, Javadoc to pin down the contract, the migration guide to handle changes, and the dependency graph to identify actual libraries. When inspecting implementations, read the source matching the exact artifact.

This reading habit lets you learn the current API, apply knowledge accurately to your project's active version, and know clearly what needs changing before an upgrade.
