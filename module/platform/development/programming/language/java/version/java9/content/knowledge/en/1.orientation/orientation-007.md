# Choosing Features Based on Need Rather Than Blanket Adoption

Java 9 introduced many new tools into the platform, yet each tool solves a specific problem. A good project does not need to use every feature merely because it exists. Choosing the right feature makes code clearer, reduces bugs, and saves operational costs; choosing poorly can increase complexity and make builds, deployment, or maintenance harder.

Two things must be distinguished: **features introduced in Java 9** and **features still supported in modern JDKs**. Java 9 was a short-term release, not LTS, so you should not select JDK 9 as a new runtime. When developing or deploying today, use a vendor-supported JDK, typically an LTS release suited to the system. Java 9 APIs that still exist in modern JDKs can continue to be used after verifying target version and library compatibility.

## 1. Decision Process Before Adoption

1. **State the problem to solve clearly.** For example: a configuration list being modified unintentionally, an overly long data-processing pipeline, external service calls lacking a time limit, or an application needing clear module boundaries.
2. **Identify the actual runtime.** Check the JDK used in development machines, CI, test environments, and production. A feature is only useful if the target version supports it.
3. **Check API status.** Read the target JDK's Javadoc and migration notes. Do not pick APIs that are deprecated for removal, removed, or were only incubator.
4. **Compare with simpler approaches.** If loops, ordinary collections, or existing configuration already solve the problem well, do not add abstractions just to use a new API.
5. **Evaluate impact.** Consider code readability, performance on real data, dependency compatibility, debuggability, build, and operations.
6. **Trial on a small scope.** Write tests for edge cases, benchmark if there is a performance hypothesis, run on the exact target JDK, and expand only once the benefit is confirmed.
7. **Document the rationale.** State the problem, benefits, limitations, and conditions for revisiting. This helps maintainers understand why the feature was used.

## 2. Java 9 Features That Retain Value in Modern JDKs

### 2.1. Factory Methods for Immutable Collections

The `List.of(...)`, `Set.of(...)`, and `Map.of(...)` methods create collections that do not allow adding, removing, or replacing elements. They are suitable for default role lists, fixed state sets, small lookup maps, or one-time initialized configurations.

Choose them when data should be exposed as read-only and contains no `null`. These collections reject `null`; `Set.of` also rejects duplicate elements, and `Map.of` rejects duplicate keys. If business logic needs to modify the collection, create a mutable copy, such as `new ArrayList<>(List.of("READ", "WRITE"))`. Unmodifiability of the collection does not imply that the objects inside are deeply immutable.

### 2.2. Additional Stream Operations

Java 9 added `takeWhile`, `dropWhile`, `ofNullable`, and a bounded `iterate` overload. They are helpful when processing data in pipelines:

- `takeWhile(predicate)` takes the leading contiguous prefix while the condition holds on an ordered stream.
- `dropWhile(predicate)` drops the leading contiguous elements matching the condition.
- `ofNullable(value)` creates a single-element stream if the value is non-`null`, or an empty stream if the value is `null`.
- `iterate(seed, hasNext, next)` creates a sequence with a termination condition, avoiding manually combining an infinite loop with a limit operation.

Do not mechanically replace `filter` with `takeWhile`: `filter` checks every element, whereas `takeWhile` stops at the first element failing the condition on an ordered stream. With ordered parallel streams, `takeWhile` or `dropWhile` can be expensive because order must be preserved. Streams should also be used for clear data transformations, not relying on side effects inside intermediate functions.

### 2.3. Timeouts and Delayed Execution with CompletableFuture

The `orTimeout`, `completeOnTimeout`, and `delayedExecutor` methods help express time limits in asynchronous processing flows:

- Use `orTimeout` when expiration must be treated as an error and the future completes exceptionally with `TimeoutException`.
- Use `completeOnTimeout` when business logic has a valid default value to return upon expiration.
- Use `delayedExecutor` when you need to submit a task to an executor after a delay.

Illustrative example: `callRemoteService().orTimeout(2, TimeUnit.SECONDS)`. This is a completion time limit on the `CompletableFuture`; it does not automatically guarantee that the underlying I/O operation has stopped. Configure timeouts or cancellation mechanisms on the corresponding HTTP client, database driver, or execution API. Do not use a default value to hide errors if business logic needs to distinguish a timeout from a valid result.

### 2.4. Java Platform Module System (JPMS)

The module system fits when an application or library has multiple components and needs to explicitly declare dependencies, exported packages, and provided services. The `module-info.java` file describes relationships such as `requires`, `exports`, `opens`, and `uses/provides`.

Migrate to modules only when the team has a real need for architectural boundaries, encapsulation, or access control. Do not add a module descriptor merely to make the project look newer. Applications using many libraries on the classpath, reflection-based frameworks, or dynamic plugins may require `opens` configuration and more thorough compatibility testing. Try a small module before converting the entire system.

### 2.5. jlink to Create a Custom Runtime Image

`jlink` combines required modules and transitive dependencies to produce a custom runtime image. Choose it when the team distributes the application bundled with a runtime, wants to control the module set, or needs to optimize the deployment image. Example command form: `jlink --module-path <module-path> --add-modules <module-name> --output <runtime-dir>`.

There is no need to use `jlink` if the deployment platform already provides an appropriate JRE/JDK or if size savings are negligible. A custom runtime image is an artifact that must be updated whenever JDK patches are released; the release team must rebuild and retest the image rather than treating it as a one-off package.

### 2.6. Flow API for Data Streams with Backpressure

`java.util.concurrent.Flow` provides the `Publisher`, `Subscriber`, `Subscription`, and `Processor` interfaces following the Reactive Streams model. Requesting via `Subscription` lets subscribers control how many items are emitted, avoiding pushing unbounded data to receivers.

Use `Flow` when you need to integrate with components already communicating via these interfaces or when backpressure is a genuine requirement. If the application only processes a small list or a simple asynchronous task, collections, iterators, or `CompletableFuture` are usually easier to understand. For large reactive systems, consider the framework already used by the project for suitable operators, error management, and integrations; do not write a custom reactive framework without need.

### 2.7. Multi-Release JAR for Libraries Supporting Multiple Java Versions

Multi-release JAR allows a single JAR file to contain a shared implementation alongside version-specific classes/resources in `META-INF/versions/<N>`, enabled by the `Multi-Release: true` manifest attribute. This helps library authors who need to keep a single artifact compatible across multiple major versions while still taking advantage of newer APIs on newer runtimes.

Do not use it for applications deployed on only a single JDK version. Each version branch increases the number of combinations to build, test, and maintain; apply it only when there is a clear multi-runtime compatibility requirement.

### 2.8. JShell and Private Methods in Interfaces

JShell is useful for quickly trying out expressions, APIs, data transformations, or a small idea before writing formal classes and tests. Experiments in JShell do not replace automated tests, code review, or build verification.

Private methods in interfaces are useful when multiple default methods need to share a small piece of logic. Use them to eliminate local code duplication; if business logic is large, requires state, or needs multiple dependencies, place the logic in an appropriate class/service instead of crowding the interface.

## 3. Example: Choosing Immutable Collections While Allowing Edits When Needed

The program below uses Java 9 APIs still present in modern JDKs. The default roles list is created with `List.of`; when adding a role is needed, the program creates a separate `ArrayList`. The pipeline uses `ofNullable` to drop `null` values and `takeWhile` to take the prefix before the stop marker.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class FeatureChoiceDemo {
    public static void main(String[] args) {
        List<String> defaultRoles = List.of("READER", "EDITOR");
        List<String> editableRoles = new ArrayList<>(defaultRoles);
        editableRoles.add("AUDITOR");

        List<String> usersBeforeBob = Stream.of("alice", null, "bob", "carol")
                .flatMap(Stream::ofNullable)
                .takeWhile(name -> !name.equals("bob"))
                .collect(Collectors.toList());

        System.out.println("Defaults: " + defaultRoles);
        System.out.println("Editable: " + editableRoles);
        System.out.println("Users before bob: " + usersBeforeBob);
    }
}
~~~

Save as `FeatureChoiceDemo.java`, then compile and run:

~~~bash
javac -encoding UTF-8 FeatureChoiceDemo.java
java FeatureChoiceDemo
~~~

Exact output:

~~~text
Defaults: [READER, EDITOR]
Editable: [READER, EDITOR, AUDITOR]
Users before bob: [alice]
~~~

The example demonstrates choosing by purpose: default data that does not need modification uses an unmodifiable collection; data requiring updates uses a modifiable collection. The pipeline only takes the prefix before `bob`, so `carol` is not retained. If the requirement is to retrieve all users other than `bob`, use `filter` instead of `takeWhile`.

## 4. Legacy Components That Should Not Enter New Designs

Several components that appeared in or around Java 9 were removed in later releases. Do not include them in new designs merely because they appear in older documentation:

- Java EE and CORBA modules such as `java.xml.bind`, `java.xml.ws`, `java.corba`, and the aggregator module `java.se.ee` were removed in JDK 11. When equivalent functionality is needed, select maintained dependencies explicitly managed in the build.
- Java Applet, Java Plug-in, and Java Web Start from the deployment stack were removed in JDK 11. Do not build new application distribution mechanisms based on these technologies.
- Nashorn and the `jjs` tool were removed in JDK 15. Do not use them as a JavaScript runtime for new systems.
- The CMS garbage collector and Pack200 tools/API were removed in JDK 14. Do not configure or build new release pipelines around them.
- The incubator HTTP Client from Java 9 is not a stable API to keep in current designs. Use the standard `java.net.http.HttpClient` API standardized in Java 11 when a built-in JDK HTTP client is needed.

When maintaining legacy systems, first check JDK versions, dependencies, and migration guides to determine the upgrade path. Do not copy JVM configurations, packaging tools, or APIs verbatim from an old Java 9 tutorial into a modern environment.

## 5. Pre-Adoption Checklist for a Project

- [ ] The specific problem and desired outcome have been described.
- [ ] The target JDK is still supported and provides the needed API.
- [ ] The API is not deprecated for removal, removed, or incubator.
- [ ] Dependencies, frameworks, build tools, and deployment environment are compatible.
- [ ] Simpler alternatives have been considered.
- [ ] Edge cases, errors, timeouts, and cancellation have been tested where relevant.
- [ ] Performance is concluded only after benchmarking on a representative workload.
- [ ] The team knows how to operate, update, and maintain the new part.
- [ ] Rationale for selection and feature limitations are documented.

## 6. Common Mistakes

- **Using every new API at once:** changes too many things at once, making it hard to identify benefits and root causes of bugs. Pick one problem at a time and roll out incrementally.
- **Confusing unmodifiable collections with deep immutability:** objects inside can still mutate. If a true snapshot is needed, control the contained objects as well.
- **Using `takeWhile` like `filter`:** can drop valid elements located after the first element that fails the predicate.
- **Assuming timeouts automatically cancel tasks:** the future may have completed with a timeout while the underlying I/O operation continues running. Configure timeouts and cancellation at the execution layer.
- **Migrating to JPMS without checking dependencies:** can cause reflection access errors or unresolved modules.
- **Building a `jlink` image and forgetting to update it:** runtime images must receive security patches just like any other runtime.
- **Judging performance by intuition:** shorter syntax does not equate to faster execution; measure before optimizing.

## 7. References

- [Java SE 25 API — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Java SE 25 API — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 25 API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 25 API — Flow](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Flow.html)
- [Java SE 25 — JAR File Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html)
- [Java SE 25 — jlink command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html)
- [Oracle JDK 26 Migration Guide — Removed tools and components](https://docs.oracle.com/en/java/javase/26/migrate/removed-tools-components.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)
