# Consumers Read Annotations at Compile Time, Startup, or Runtime

## Objectives

After this lesson, you will be able to:

- Explain annotations as declarative metadata attached to a Java program.
- Distinguish three points in time when a tool can read annotations: compile time, application startup, and runtime.
- Understand the roles of the compiler, annotation processors, bytecode tools, framework bootstrap, and reflection.
- Choose an appropriate RetentionPolicy for where the metadata is consumed.
- Use Target and meta-annotations to specify allowed locations, inheritance, and repeatability.
- Design custom annotations with valid element types and default values.
- Understand how annotation processors validate code and generate code across compilation processing rounds.
- Recognize the cost of scanning annotations at startup and runtime.
- Write tests to ensure annotations are retained, read, and interpreted properly at the right stage.

## 1. Annotations Are Declarative Metadata

An annotation in Java is metadata attached to a declaration or a language-permitted location. It can describe intent, contracts, rules, or supplementary information about a class, method, field, parameter, package, module, or type-use position.

For example:

~~~java
@Override
public String toString() {
    return "Order";
}
~~~

The Override annotation tells the compiler that this method is intended to override a method from a superclass or interface. The compiler can check that intent and report an error if the method does not actually override anything.

Another example:

~~~java
@Deprecated
public void oldCalculatePrice() {
    // old API
}
~~~

Deprecated marks the API as outdated or discouraged for new code. Build tools, IDEs, or documentation tools can use this metadata to warn callers.

Annotations describe information; another component decides how to interpret that information. An annotation by itself does not execute statements, call APIs, or change program behavior automatically.

This connects directly to declarative programming: source code describes a property or intent, while the compiler, processor, framework, or runtime reads the metadata and executes the corresponding rules.

## 2. Three Points in Time for Consuming Annotations

An annotation can be read at different stages in the software lifecycle. One must distinguish when an annotation is declared from when a tool consumes it.

~~~text
Java source
    |
    v
Compilation
    |
    +--> Compiler checks
    |
    +--> Annotation processors
    |       |
    |       +--> Diagnostics
    |       +--> Generated source / resources
    |
    v
Class files
    |
    +--> Bytecode / class-file tools
    |
    v
Application startup
    |
    +--> Framework scans metadata
    +--> Builds registries / dependency graph
    |
    v
Application runtime
    |
    +--> Reflection reads runtime annotations
    +--> Application invokes behavior
~~~

Three commonly referenced milestones:

1. **Compile time**: the compiler or annotation processors read annotations while building the program.
2. **Startup**: a framework or container scans metadata to build registries, routes, dependency graphs, or configuration.
3. **Runtime**: code uses reflection or equivalent APIs to read annotations and decide behavior during execution.

Not every annotation is present at all three stages. Readability depends on retention, how the tooling operates, and whether that tool is configured to process the annotation.

## 3. Compile Time: Compiler and Annotation Processors

### 3.1. The Compiler Reads Annotations to Check Contracts

Java includes standard annotations supporting the compiler and development tools.

For example:

~~~java
@Override
public void execute() {
    // ...
}
~~~

If the class has no matching method to override, the compiler reports an error. Annotations help express intent and enable catching mistakes early.

~~~java
@FunctionalInterface
interface PriceRule {
    long calculate(long amount);
}
~~~

FunctionalInterface marks an interface intended to have a single abstract method fitting a functional interface. The compiler enforces this contract.

~~~java
@SuppressWarnings("unchecked")
List<String> names = (List<String>) rawValue;
~~~

SuppressWarnings instructs the compiler to suppress or omit a warning category within the specified scope. This is not a way to fix the root cause of the warning; it only controls warning reporting.

The compiler may have built-in rules for standard annotations. Giving a custom annotation a similar name or structure does not automatically make the compiler understand that meaning.

### 3.2. What Do Annotation Processors Do?

Annotation processing is a mechanism allowing tools to run during compilation to analyze metadata and generate additional source files, class files, or resources.

For example, a processor can:

- Verify that classes have required annotations.
- Detect duplicate routes.
- Check whether data types are compatible with an annotation.
- Generate adapters or serializers.
- Generate registries so a framework does not have to scan the classpath at runtime.
- Generate type-safe access code instead of using reflection.

Processors work against the program model via APIs in the javax.annotation.processing and javax.lang.model packages.

A processor typically declares the set of annotation types it supports, reads the annotated program elements, and emits diagnostics or generates output files.

### 3.3. Example of an Annotation and a Processor

Declaring an annotation:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateTableAdapter {
    String table();
}
~~~

Using the annotation:

~~~java
@GenerateTableAdapter(table = "orders")
public class Order {
    private long id;
    private long total;
}
~~~

An annotation processor can read table and Order class information to generate an adapter or metadata registry.

Conceptually, the processor performs:

~~~text
Find elements annotated with GenerateTableAdapter
             |
             v
Read annotation values and type information
             |
             v
Validate class structure
             |
        +----+----+
        |         |
        v         v
   Report error  Generate adapter source
                    |
                    v
               Compile generated source
~~~

Annotations with SOURCE retention are suitable when metadata is needed only during compilation and does not need to be saved into class files for runtime reading.

### 3.4. Processors Do Not Directly Modify Authored Source

Annotation processors typically create new files via Filer rather than modifying input source files directly. They can generate supplementary code for the compiler to compile in subsequent processing rounds.

This allows the build process to track generated files and prevents processors from silently altering developer-written source code.

Processors should produce deterministic output from given inputs. If output depends on the current time, network, or local machine state, builds can become hard to reproduce.

### 3.5. Annotation Processing Rounds

A single compilation can involve multiple processing rounds:

1. The compiler locates annotations to be processed.
2. Processors analyze existing elements.
3. Processors generate sources or resources.
4. The compiler picks up the generated files and continues into the next processing round.
5. Processors can process annotations appearing in the newly generated code.
6. When no new sources remain to be processed, the process finishes.

Processors must avoid regenerating the same file across multiple rounds. If two processors attempt to create the same filename, the build may fail due to collision.

### 3.6. Configuring Processors in the Build

Annotation processors must be configured in the build tool or compiler invocation. One should not assume every processor on the classpath automatically runs across all JDK versions and configurations.

Explicitly manage:

- Processor dependencies and versions.
- Processor path or module path.
- Annotation types supported by the processor.
- Java source versions understood by the processor.
- Generated files and output directories.
- How incremental builds handle changes to inputs.

For projects with multiple processors, pin versions and verify clean builds to avoid discrepancies between developer machines and CI.

## 4. RetentionPolicy Determines How Far Metadata Persists

The Retention meta-annotation specifies how long an annotation is stored. Java has three primary policies:

| RetentionPolicy | After compilation | Runtime reflection | Common use cases |
|---|---|---|---|
| SOURCE | Not stored in class file | Not readable | Checking or processing during source compilation |
| CLASS | Stored in class file | Not readable via standard runtime reflection | Bytecode tools or class-file analysis tools |
| RUNTIME | Stored in class file | Readable via reflection | Frameworks or applications needing metadata at runtime |

### 4.1. SOURCE

~~~java
@Retention(RetentionPolicy.SOURCE)
public @interface InternalCheck {
}
~~~

The annotation only needs to exist during source compilation. After compilation, it is not stored in the class file.

The compiler or annotation processors can read the annotation during compilation. A tool that only inspects class files afterward will not find this annotation.

Annotations such as Override and SuppressWarnings are examples of annotations meaningful at the source/compiler stage.

### 4.2. CLASS

~~~java
@Retention(RetentionPolicy.CLASS)
public @interface BytecodeMarker {
}
~~~

CLASS is the default retention if an annotation does not explicitly declare Retention.

The annotation is written into the class file but is not exposed via standard runtime reflection. Tools reading bytecode or class-file metadata can still analyze it.

This policy is useful when metadata needs to remain in artifacts for build tools or bytecode transformers to process, without requiring applications to query it via reflection.

### 4.3. RUNTIME

~~~java
@Retention(RetentionPolicy.RUNTIME)
public @interface AuditedOperation {
}
~~~

The annotation is stored in the class file and can be read via reflection while the program runs.

Frameworks can scan classes, methods, or fields to find annotations, then register handlers or apply policies.

RUNTIME makes metadata available to the application, though it does not automatically mean a framework will scan it. Code or a library must consume the annotation.

### 4.4. Choosing Retention Based on the Consumer

Start by asking: which component needs to read the metadata and at what stage?

- Only the compiler or processor needs to read it: SOURCE is usually appropriate.
- Post-compile class-file tools need metadata, but runtime reflection does not: consider CLASS.
- The application or framework needs reflection at startup/runtime: use RUNTIME.

Do not default to RUNTIME for every annotation. Unnecessary metadata can bloat class files and introduce extra dependencies on reflection.

Conversely, if a framework requires reflection while the annotation only has SOURCE or CLASS, the annotation will not be available via reflection APIs and lookups will fail.

## 5. Startup: Frameworks and Containers Read Metadata

A framework can use annotations to construct application structure before handling requests or primary workloads.

For example:

- Discovering controllers and routes.
- Discovering managed components.
- Resolving dependency injection.
- Registering serializers and validators.
- Creating mappings between entities and database tables.
- Registering listeners or scheduled tasks.
- Building proxies or interceptors.

A framework can read annotations via reflection, read class files using a bytecode library, or use a registry generated at compile time.

### 5.1. Example of Route Registration at Startup

Suppose we have an annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface GetRoute {
    String path();
}
~~~

A controller:

~~~java
public class OrderController {
    @GetRoute(path = "/orders")
    public List<Order> listOrders() {
        return service.findAll();
    }
}
~~~

The framework can scan methods, find GetRoute, and build a routing table:

~~~text
Scan controller classes
        |
        v
Find methods with GetRoute
        |
        v
Read path = "/orders"
        |
        v
Validate duplicate routes
        |
        v
Build route registry
        |
        v
Start HTTP server
~~~

When a request arrives, the server looks up the prebuilt route table. The framework does not need to re-scan the entire classpath on every request.

### 5.2. Startup Scanning and Runtime Invocation Are Distinct

We can distinguish:

- **Startup scanning**: reading annotations, validating structure, and building a metadata registry.
- **Runtime invocation**: using that registry to invoke methods, instantiate objects, or apply interceptors when requests arrive.

An annotation may be read once at startup yet affect a great many subsequent executions.

This avoids confusing "annotations read at startup" with "annotations that only affect startup". Metadata read once can still shape runtime behavior.

### 5.3. Metadata Errors Should Be Detected Early

If two methods register the same route, the framework should report an error at startup rather than waiting until a request arrives to discover it.

Checks that should typically run when building a registry:

- Do annotation values pass validation?
- Are there duplicate routes?
- Does the method have a compatible signature?
- Do required dependencies exist?
- Do multiple beans satisfy a single condition?
- Are annotation configurations contradictory?

Failing fast ensures structural errors are caught before the system receives real traffic.

## 6. Runtime: Reflection Reads Annotations

Reflection allows a program to inspect classes, methods, fields, constructors, and metadata at runtime.

For example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String value();
}
~~~

Attaching the annotation:

~~~java
@Feature("order-export")
public class OrderExporter {
}
~~~

Reading via reflection:

~~~java
Feature feature =
    OrderExporter.class.getAnnotation(Feature.class);

if (feature != null) {
    System.out.println(feature.value());
}
~~~

If the annotation does not exist or does not have RUNTIME retention, the reflection API does not return the expected annotation.

### 6.1. Reading Annotations on a Class

Commonly used APIs:

~~~java
Class<?> type = OrderExporter.class;

Feature direct = type.getDeclaredAnnotation(Feature.class);
Feature visible = type.getAnnotation(Feature.class);
Feature[] all = type.getAnnotations();
~~~

Notable differences:

- getDeclaredAnnotation searches for annotations declared directly on the element.
- getAnnotation can consider inherited annotations according to @Inherited rules for classes.
- getAnnotations returns annotations present according to the element's reflection rules.

Choose the API matching the semantics you need to check. To know whether the current class directly declares an annotation, use the corresponding declared API.

### 6.2. Reading Annotations on a Method

~~~java
Method method =
    OrderController.class.getDeclaredMethod("listOrders");

GetRoute route = method.getAnnotation(GetRoute.class);

if (route != null) {
    register(route.path(), method);
}
~~~

Reading method annotations is not the same as reading class annotations. The @Inherited rule does not automatically propagate annotations on a method from a superclass method to an overriding method.

If a framework needs to look up annotations on superclass or interface methods, it must define its own lookup rules and test those rules.

### 6.3. Reflection Has Costs

Reflection can be useful, but it is not free:

- Scanning a large classpath increases startup time.
- Repeatedly constructing metadata can consume CPU and memory.
- Accessing restricted members can run into module access issues.
- Dynamic reflection makes static analysis and optimization harder.
- Native images or ahead-of-time packaging environments may require explicit reflection metadata configuration.

If metadata rarely changes, frameworks typically scan once and cache the registry. Some systems use annotation processors to generate registries at compile time, reducing reflection work at startup.

## 7. Target and Meta-Annotations

Annotations can themselves be described by other annotations. Annotations used to describe annotations are called meta-annotations.

### 7.1. Target Restricts Where an Annotation Can Be Used

~~~java
@Target({
    ElementType.TYPE,
    ElementType.METHOD
})
public @interface Audited {
}
~~~

Target specifies what kinds of elements an annotation is permitted to be attached to.

Some common ElementType values:

| ElementType | Location |
|---|---|
| TYPE | Class, interface, enum, record, annotation interface |
| FIELD | Field, including enum constant |
| METHOD | Method |
| PARAMETER | Method or constructor parameter |
| CONSTRUCTOR | Constructor |
| LOCAL_VARIABLE | Local variable |
| ANNOTATION_TYPE | Annotation type declaration |
| PACKAGE | Package declaration |
| MODULE | Module declaration |
| TYPE_USE | Type use location |
| TYPE_PARAMETER | Type parameter declaration |
| RECORD_COMPONENT | Record component |

Target helps the compiler check that annotations are placed in valid locations. It does not validate the full business semantics of the annotation.

### 7.2. Type-Use Annotations

An annotation can be attached to a type-use position:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
public @interface NonNull {
}

List<@NonNull String> names;
~~~

Type-use annotations can describe properties of a type at a specific location, such as nullability or information for static analysis.

The Java compiler does not automatically turn a custom NonNull annotation into a null-checking mechanism. A static analyzer, annotation processor, IDE, or runtime consumer is needed to understand that annotation.

### 7.3. Documented

Documented instructs Javadoc to include the annotation in generated documentation where applicable.

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface PublicApi {
}
~~~

This meta-annotation affects how documentation presents the annotation; it does not alter runtime logic on its own.

### 7.4. Inherited

Inherited allows an annotation on a class to be inherited when querying annotations on subclasses via the appropriate reflection APIs.

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RequiresAudit {
}
~~~

If a superclass is marked RequiresAudit, subclasses can observe that annotation through getAnnotation under inheritance rules.

Important limitations:

- @Inherited applies only to annotations on classes.
- It does not cause annotations on methods, fields, or interfaces to be automatically inherited.
- It does not copy the annotation into the subclass's source code.
- The getDeclaredAnnotation API searches only for annotations declared directly.

Do not rely on Inherited if a framework needs complex inheritance rules across interfaces, overridden methods, or multi-level hierarchies. In such cases, implement dedicated lookup rules.

### 7.5. Repeatable

Repeatable allows the same annotation to appear multiple times on a single element.

~~~java
@Repeatable(Roles.class)
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Roles {
    Role[] value();
}
~~~

Usage:

~~~java
@Role("reader")
@Role("exporter")
public class ReportService {
}
~~~

When reading, you can use getAnnotationsByType to retrieve repeatable annotations uniformly:

~~~java
Role[] roles = ReportService.class.getAnnotationsByType(Role.class);
~~~

The container annotation must be declared compatibly with the repeatable annotation and have matching target/retention scope as required by Java.

## 8. Designing Custom Annotations

An annotation type is declared using the @interface keyword.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Retry {
    int attempts() default 3;
    long delayMillis() default 100;
}
~~~

Usage:

~~~java
@Retry(attempts = 5, delayMillis = 250)
public void callRemoteService() {
    // ...
}
~~~

Annotation elements resemble parameterless methods and have restricted return types.

Valid types generally include:

- Primitive types such as int, long, boolean.
- String.
- Class or appropriately parameterized Class types.
- Enum.
- Annotation types.
- Arrays of the valid types listed above.

You cannot use arbitrary objects such as List, Map, or business instances as annotation values.

### 8.1. Default Values

An element can have a default:

~~~java
public @interface CachePolicy {
    int ttlSeconds() default 60;
}
~~~

When using it, the author can omit elements that have defaults:

~~~java
@CachePolicy
public String loadCatalog() {
    return "...";
}
~~~

Defaults are part of the annotation contract. Changing a default can alter the meaning of existing source code when recompiled.

### 8.2. Annotation Values Must Be Valid Constant Expressions

Annotation values are not places to call functions or read runtime configuration:

~~~java
// Invalid: annotation values cannot call runtime functions
// @Retry(attempts = calculateAttempts())
~~~

If a value must depend on the environment or change at runtime, use configuration or an appropriate runtime mechanism. Annotations are suitable for stable metadata tied to program declarations.

### 8.3. Naming and Designing Annotation APIs

An annotation should express a clear concept. Elements should have meaningful names, sensible defaults, and constrained data types.

Avoid annotations with too many unrelated Boolean flags:

~~~java
@Operation(
    enabled = true,
    async = false,
    secure = true,
    cache = true,
    audit = true
)
~~~

An overly broad annotation can mix multiple policies and make the consumer harder to understand. You can split it into multiple annotations or use a schema-backed configuration when data is large and complex.

## 9. Reading an Annotation Does Not Mean Executing It

Suppose a class has:

~~~java
@Retry(attempts = 5)
public void callRemoteService() {
    // call external service
}
~~~

The Retry annotation does not loop the method five times by itself. There must be a consumer:

- An annotation processor generating a wrapper at compile time.
- A framework scanning methods at startup and creating a proxy.
- A runtime interceptor reading the annotation before calling the method.
- A testing library reading the annotation to decide how to run a test.

Without a consumer, the annotation is merely metadata attached to the program.

This is a key boundary when reading framework code: to understand what an annotation does, find the component that reads it and the rules the consumer applies.

### 9.1. Proxy or Interceptor

A framework may create a proxy wrapping the method:

~~~text
Caller
  |
  v
Proxy / interceptor
  |
  +--> Read Retry metadata
  |
  v
Invoke target method
  |
  +--> Retry on eligible failure
  |
  v
Return result
~~~

Retry behavior is performed by the interceptor. The annotation merely supplies parameters such as retry attempts or delay duration.

One must also understand the limits of proxy mechanisms: some frameworks only apply interceptors when calls go through the proxy. Internal calls within the same object may bypass the proxy and therefore not apply the annotation as expected. Specific rules depend on the framework.

## 10. Choosing Compile-Time Processing or Runtime Reflection?

The two approaches have different trade-offs.

| Criterion | Annotation processor | Runtime reflection |
|---|---|---|
| Timing | Build/compile | Startup or runtime |
| Error detection | Can fail the build early | May fail at startup or upon invocation |
| Code generation | Yes | Not the primary purpose |
| Ability to use runtime data | Limited | Can combine with runtime state |
| Runtime cost | Can be reduced via pre-generated code | Has reading/scanning cost if uncached |
| Best suited for | Structural checks, generating adapters, registries | Flexible frameworks, metadata needed at runtime |

There is no single right choice for every system.

Compile-time processing fits when metadata is stable, structure can be verified upfront, and errors should surface during builds.

Runtime reflection fits when applications need flexibility, plugins can be loaded at runtime, or decisions depend on deployed components.

A framework can also combine both: a processor generates a metadata index, and startup reads the index to build a registry.

## 11. Annotation Consumers and When They Read

The same annotation can be consumed by multiple tools, though each consumer requires its own retention and rules.

| Consumer | Timing | Common reading approach | Retention to consider |
|---|---|---|---|
| Java compiler | Compile time | Language and compiler rules | Standard or compiler-specific annotations |
| Annotation processor | Compile time | Processing API / language model | Typically reads annotations from source rounds |
| Bytecode analyzer | Post-compile or build | Class-file parser | CLASS or RUNTIME |
| Framework bootstrap | Startup | Reflection or class-file scanner | RUNTIME if using reflection; scanners may read class-file metadata |
| Application code | Runtime | Reflection | RUNTIME |
| Javadoc | Documentation generation | Doclet and metadata | @Documented controls inclusion in docs |

This table is a generalization. Specific tools may have distinct mechanisms and do not necessarily use the same APIs.

### 11.1. One Annotation Can Have Multiple Consumers

For example, a Route annotation may be:

- Checked for duplicate paths by a processor at build time.
- Scanned at framework startup to build a route registry.
- Read by a documentation tool to generate an API list.

If both a processor and a framework need to read the metadata, retention and packaging must satisfy both. Another solution is having the processor generate a registry so startup does not need to re-scan the entire classpath.

### 11.2. Do Not Confuse Retention with Execution Timing

RUNTIME does not mean an annotation is only read while handling a request. Frameworks may read it at startup.

CLASS does not mean an annotation is processed while the application runs. It simply means metadata is saved in class files; a bytecode tool can analyze it before the application starts.

SOURCE does not mean the compiler cannot see the annotation. On the contrary, the compiler and processors can read it before metadata is stripped from the class file.

## 12. Performance, Packaging, and Deployment Environments

### 12.1. Classpath Scanning Cost

Scanning thousands of classes for annotations can slow down startup, especially when frameworks scan many packages or dependencies.

Ways to reduce the cost:

- Restrict packages to scan.
- Cache metadata results.
- Generate an index at compile time.
- Use explicit registration when the component set is small.
- Avoid repeated scanning on every request.

### 12.2. Reflection in Ahead-of-Time Packaging Environments

Some ahead-of-time compilation or packaging environments require knowing beforehand which classes, constructors, or methods will be accessed via reflection.

If an application relies on runtime scanning but packaging strips metadata or lacks knowledge of which members need reflection, functionality can fail in the final artifact.

When using native images or similar environments, you must:

- Declare reflection metadata as required by the platform.
- Verify that annotations are still preserved in the artifact.
- Verify that accessed classes and members are included in the image.
- Run integration tests against the packaged artifact, not just the development JVM.

### 12.3. Module Boundaries and Access Permissions

Reflection does not bypass all access restrictions of the Java module system. Accessing private members or unopened packages can be restricted.

Frameworks need to use appropriate APIs, configure module access properly, or adjust designs to avoid relying on unstable internal access.

## 13. Testing Annotations at the Appropriate Stage

Testing should align with the consumer. A reflection unit test cannot prove an annotation processor ran during the build; conversely, a processor test does not prove a runtime scanner finds the right method.

### 13.1. Compile-Time Testing

For annotation processors:

- Build valid source and verify generated files.
- Build rule-violating source and verify clear diagnostics.
- Verify the processor does not generate duplicate files across multiple rounds.
- Verify source version and processor path.
- Run clean builds so you do not rely on files generated from a previous build.

### 13.2. Retention Testing

You can inspect class files or use reflection to verify the right retention:

- SOURCE: no annotation metadata in the class file.
- CLASS: metadata present in the class file, not available via standard runtime reflection.
- RUNTIME: metadata readable via reflection.

Do not merely check that source has the annotation and assume consumers will see it.

### 13.3. Startup Scanning Testing

Start the framework in a test environment and verify:

- Components or routes are registered.
- Invalid metadata causes appropriate startup errors.
- Duplicate mappings are detected.
- Classes outside the scan scope are not unintentionally registered.
- Registries are built once or cached by design.

### 13.4. Runtime Reflection Testing

Verify:

- Annotations are present on the target class, method, or field.
- getDeclaredAnnotation and getAnnotation return results matching their semantics.
- Inherited applies only within the expected scope.
- Repeatable annotations are read completely using the proper API.
- Missing or invalid annotation values are handled safely.

### 13.5. Testing Packaged Artifacts

If a framework relies on reflection or classpath scanning, run tests on the final JAR, container image, or native image. A class may work in an IDE yet fail to be packaged or have metadata stripped during optimization steps.

## 14. Common Misconceptions

**"Annotations execute logic themselves."** Incorrect. Annotations are metadata; the compiler, processor, framework, or runtime code is the consumer executing the rules.

**"All annotations can be read with reflection."** Incorrect. Standard runtime reflection only reads annotations with RUNTIME retention.

**"CLASS means the compiler does not see the annotation."** Incorrect. The compiler and processors can read annotations in source; CLASS only describes metadata retained in the class file.

**"RUNTIME means the framework must read it on every request."** Incorrect. A framework can scan once at startup and cache a registry.

**"Omitting Retention defaults to RUNTIME."** Incorrect. The default retention is CLASS.

**"@Inherited causes method annotations to be inherited."** Incorrect. It applies only to class annotations according to Java rules.

**"@Target validates annotation logic."** Incorrect. Target restricts allowed placement locations; processors or consumers validate deeper semantics.

**"Having an annotation processor in dependencies guarantees it runs."** Incorrect. The build must properly configure and enable the processor.

**"Annotation processors can edit existing source files."** Do not rely on that. Processors typically generate new files and diagnostics via the provided APIs.

**"Startup annotation scanning has zero cost."** Incorrect. Classpath scanning, proxy creation, and registry building can impact startup time and memory.

**"Reflection unit tests are enough to prove an annotation works."** Insufficient. You must test the actual consumer at compile time, startup, or runtime.

## 15. Workflow for Designing Annotations and Consumers

When creating a new annotation, follow this sequence:

1. **Define metadata meaning**: what intent or contract does the annotation describe?
2. **Identify consumers**: compiler, processor, bytecode tool, framework startup, or runtime code?
3. **Choose retention**: SOURCE, CLASS, or RUNTIME according to timing and reading mechanism.
4. **Choose target**: class, method, field, parameter, type-use, or appropriate locations.
5. **Design elements**: valid data types, clear names, and intentional defaults.
6. **Define validation rules**: which values are disallowed, which annotations conflict or must appear together?
7. **Write the consumer**: the processor, scanner, or reflection code responsible for interpreting metadata.
8. **Define errors and diagnostics**: catch mistakes at build time, startup, or runtime?
9. **Assess performance**: scan once, cache, or generate an index?
10. **Test at the right stage**: compile tests, class-file tests, startup tests, and runtime tests matching the consumer.
11. **Verify deployment artifacts**: ensure required metadata and classes remain intact.
12. **Document the contract**: annotation users need to know scope, retention, and actual effects.

## Conclusion

Annotations are declarative metadata attached to Java programs. Their meaning is determined by consumers: the compiler can verify contracts, annotation processors can analyze and generate code at compile time, frameworks can scan metadata at startup, and applications can read annotations with reflection at runtime.

RetentionPolicy determines how far metadata persists: SOURCE for source processing, CLASS retains metadata in class files without exposing it through standard runtime reflection, and RUNTIME enables reading via reflection. Target and other meta-annotations specify placement, documentation, inheritance, or repeatability.

To make annotations produce predictable behavior, clarify who reads them, at which stage they are read, and which rules apply. Testing at the right stage, managing processors and classpaths, limiting scanning overhead, and verifying final artifacts make declarative metadata a reliable part of compilation and operations.
