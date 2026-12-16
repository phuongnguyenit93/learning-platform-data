# Declaring Annotations Alongside Semantic Contracts for Each Attribute

Java annotations are metadata attached to declarations or type uses to describe information that the compiler, annotation processors, libraries, or frameworks can read and interpret. Annotations help express intent declaratively: the author states that a method should be checked for overriding, a field should be validated, a class mapped to a table, or an operation given a retry policy. The consuming component decides what that metadata means and what behavior must be executed.

Declaring an annotation is therefore not just picking names and types for a few attributes. Each element needs a clear contract: what the value represents, which unit is used, what range is allowed, what the default value means, who reads the metadata, and what happens when configuration is conflicting or invalid.

## 1. Annotations Are Declarative Metadata

An annotation does not perform behavior merely because it appears on a class or method. For example:

~~~java
@Deprecated
public void oldApi() {
    // ...
}
~~~

@Deprecated describes that the API is outdated or no longer recommended. The compiler and tools can warn when other code uses that API. The annotation does not remove the method or block calls at runtime.

Similarly:

- @Override tells the compiler that a method is intended to override an inherited method; the compiler checks that.
- @SuppressWarnings provides instructions to the compiler regarding groups of warnings to ignore.
- @Entity or @Column from Jakarta Persistence provide metadata for a persistence provider.
- @Test from JUnit marks a method for the test engine to recognize and run according to framework rules.

Practical meaning comes from the contract between the annotation and the consumer. If no compiler, processor, or framework reads a custom annotation, that annotation is just metadata and does not alter the program by itself.

## 2. Declaration Syntax with @interface

An annotation type is declared using the @interface keyword:

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Audited {
    String action();
    String category() default "GENERAL";
}
~~~

This declaration creates an annotation type named Audited with two elements:

- action is required because it has no default.
- category is optional because it has the default GENERAL.

Usage:

~~~java
@Audited(action = "CREATE_ORDER")
public void createOrder() {
    // ...
}
~~~

Users of the annotation must provide action. If category is omitted, the default value GENERAL is used.

Annotation elements look similar to methods, but take no parameters and have no method body. They are implicitly public and abstract. You cannot declare constructors, generic methods, or elements with a throws clause inside an annotation type.

Common terms are annotation element or annotation member. These are the metadata pieces consumers can read using reflection or annotation-processing APIs.

## 3. Valid Data Types for Annotation Elements

Java restricts the return types of annotation elements so metadata values can be represented according to language rules.

Permitted types include:

- A primitive type: byte, short, int, long, float, double, char, or boolean.
- String.
- Class or a Class type with an appropriate wildcard parameter.
- An enum type.
- An annotation type.
- A one-dimensional array of one of the valid types above.

For example:

~~~java
public @interface Mapping {
    String path();
    int version() default 1;
    Class<?> handler();
    HttpMethod method() default HttpMethod.GET;
    String[] tags() default {};
}
~~~

~~~java
public enum HttpMethod {
    GET, POST, PUT, DELETE
}
~~~

You cannot directly use List<String>, Map, Optional, BigDecimal, or an arbitrary class as an element type. Annotations also do not support multidimensional arrays.

There is no null value for an annotation element. If a piece of information can be absent, choose one of these approaches:

- Provide a clear default, such as an empty string or empty array.
- Use a documented sentinel value, if truly needed.
- Split cases into separate enums or annotations.
- Use a Class element with an intentional sentinel type, if the contract needs to represent an unconfigured state.

Avoid arbitrary default values that make it difficult for consumers to distinguish between unconfigured and valid configurations.

## 4. Annotation Values Must Be Suitable Constants

Values assigned to elements are not arbitrary Java expressions evaluated when the application starts. Values must follow the forms permitted by the language in annotations:

- Compile-time constants for primitives and String.
- Enum constants.
- Class literals such as String.class or IOException.class.
- A nested annotation.
- Arrays of the corresponding valid values.

For example:

~~~java
public @interface CachePolicy {
    int ttlSeconds() default 60;
    Class<?> keyType() default String.class;
    CacheMode mode() default CacheMode.LOCAL;
}
~~~

You cannot call a method to compute an annotation value:

~~~java
// Invalid: annotation values cannot call runtime methods
// int ttlSeconds() default loadTtlFromConfig();
~~~

This has a design implication: annotations suit static metadata that can be read and analyzed before or during execution. If a value must depend on runtime configuration, a database, or user state, use a configuration object, provider, or API rather than forcing dynamic values into annotations.

## 5. Required Elements, Defaults, and value Syntax

Elements without defaults are required at every annotation usage site. Elements with defaults may be omitted.

~~~java
public @interface Endpoint {
    String path();
    String method() default "GET";
    boolean authenticated() default true;
}
~~~

~~~java
@Endpoint(path = "/orders")
public void listOrders() {
}

@Endpoint(
    path = "/orders",
    method = "POST",
    authenticated = false
)
public void createOrder() {
}
~~~

If an annotation has an element named value and all other elements have defaults, shorthand syntax can be used when supplying only value:

~~~java
public @interface Permission {
    String value();
    String scope() default "RESOURCE";
}

@Permission("orders:read")
public void readOrders() {
}
~~~

The equivalent full syntax is @Permission(value = "orders:read"). The convention of using value generally fits annotations with one primary value; if an annotation has multiple important attributes, explicit naming makes call sites easier to read.

Defaults are part of the contract. For example, changing the authenticated default from true to false can alter the behavior of legacy code even if annotation usage sites do not change. Thus, defaults should not be treated as internal details.

## 6. Semantic Contract for Each Element

An element must describe both its data type and its semantics. A name like delay is not clear enough: is it milliseconds or seconds, wait time before the first attempt or between attempts, and does it include execution time?

When designing an annotation, define:

| Contract aspect | Questions to answer |
|---|---|
| Meaning | What does the element control or describe? |
| Unit | Milliseconds, seconds, bytes, percentage, or another unit? |
| Valid domain | What are the min/max values? Are negative numbers or 0 allowed? |
| Default | When omitted, what specific behavior is applied? |
| Scope | Does the element apply to a class, method, field, or type use? |
| Interactions | Does this element have conditions or conflicts with other elements? |
| Consumer | Which compiler, processor, framework, or library interprets it? |
| Timing | Checked at compile time, initialization, or method invocation? |
| Errors | Does misconfiguration cause a compile error, startup error, warning, or runtime error? |

A good contract avoids vague terms like fast, large, default, or automatic without explaining exact behavior.

## 7. Example: Designing a Retry Annotation

Suppose an application needs to mark a method that can be retried on transient failures. The annotation can be declared as:

~~~java
import java.io.IOException;
import java.lang.annotation.*;

public enum Backoff {
    FIXED,
    EXPONENTIAL
}
~~~

In actual code, Backoff and Retry are two separate public types, so place them in their respective source files or adjust access modifiers if placing them in the same file.

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.ANNOTATION_TYPE})
public @interface Retry {
    int maxAttempts() default 3;
    long initialDelayMillis() default 100;
    long maxDelayMillis() default 2000;
    Backoff backoff() default Backoff.FIXED;
    Class<? extends Exception>[] retryOn()
        default {IOException.class};
}
~~~

Usage:

~~~java
import java.util.concurrent.TimeoutException;

@Retry(
    maxAttempts = 4,
    initialDelayMillis = 250,
    maxDelayMillis = 2000,
    backoff = Backoff.EXPONENTIAL,
    retryOn = {IOException.class, TimeoutException.class}
)
public Receipt sendPayment(Payment payment) {
    // ...
}
~~~

Just looking at element types and names is not enough to know how consumers should execute retries. The semantic contract needs to define:

- maxAttempts is the maximum total number of invocations, including the initial call; a value of 4 means at most three retries.
- maxAttempts must be greater than or equal to 1.
- initialDelayMillis is the wait time before the first retry, measured in milliseconds.
- maxDelayMillis is the upper bound on wait time between retries and must not be less than initialDelayMillis.
- FIXED uses the same wait interval for every retry.
- EXPONENTIAL increases the wait time exponentially: if n starts at 1 for the first retry, the wait time is initialDelayMillis multiplied by 2 to the power of (n - 1), capped at maxDelayMillis.
- retryOn lists Exception types eligible for retry; an exception matches if it is an instance of one of the listed types.
- InterruptedException, task cancellation errors, and Error are not retried under the consumer's default policy.

This is an example of a verifiable contract. The Java compiler checks annotation types and syntax, but does not automatically enforce maxAttempts >= 1 or maxDelayMillis >= initialDelayMillis. The consumer or an annotation processor must perform those semantic checks.

## 8. @Target Defines Allowed Usage Locations

@Target restricts where an annotation can appear. For example:

~~~java
@Target(ElementType.METHOD)
public @interface ReadOnly {
}
~~~

The ReadOnly annotation can only be placed on method declarations. Placing it on a field or parameter causes a compile error.

Common ElementType values:

| ElementType | Applicable location |
|---|---|
| TYPE | Class, interface, enum, record, or annotation type declaration. |
| FIELD | Field declaration, including enum constants. |
| METHOD | Method declaration. |
| PARAMETER | Formal parameter declaration. |
| CONSTRUCTOR | Constructor declaration. |
| LOCAL_VARIABLE | Local variable declaration. |
| ANNOTATION_TYPE | Annotation type declaration. |
| PACKAGE | Package declaration. |
| TYPE_PARAMETER | Type parameter declaration. |
| TYPE_USE | Data type use location. |
| MODULE | Module declaration. |
| RECORD_COMPONENT | Record component declaration. |

RECORD_COMPONENT was introduced in Java 16. MODULE in Java 9. TYPE_USE and TYPE_PARAMETER were added in Java 8.

If @Target is not declared, the annotation can be used in declaration contexts under Java's default rules, but does not automatically apply to all type-use contexts. Explicitly declaring @Target helps restrict usage and makes the contract clearer.

### TYPE and TYPE_USE Are Not the Same

~~~java
@Target(ElementType.TYPE)
public @interface EntityModel {
}

@Target(ElementType.TYPE_USE)
public @interface NonNull {
}

@EntityModel
class Customer {
    private @NonNull String email;
}
~~~

EntityModel describes the class declaration. NonNull in this example attaches to the type use of String. TYPE_USE annotations can appear on return types, generic types, casts, or other type-use positions per Java grammar.

A TYPE_USE annotation does not automatically create a null check. A static analyzer, compiler plugin, or framework needs to read and apply its semantics.

## 9. @Retention Determines How Long Metadata Persists

@Retention specifies at which stage an annotation is kept:

| RetentionPolicy | Meaning | Common consumption |
|---|---|---|
| SOURCE | Present only in source; discarded from class files after compile. | Compiler and annotation processors. |
| CLASS | Written in class files, not kept available for runtime reflection. | Bytecode tools, post-compile analyzers, or build tools. |
| RUNTIME | Kept in class files and readable via reflection when running. | Frameworks, dependency injection, ORM, test engines. |

If @Retention is not specified, the default is CLASS. Choose the retention level based on the actual consumer:

- Annotations used only for compile-time checks can choose SOURCE.
- Bytecode analysis tools may need CLASS.
- Frameworks reading annotations via reflection need RUNTIME.

RUNTIME does not mean the annotation runs by itself. It only means metadata remains available for runtime code to read.

Example reading an annotation at runtime:

~~~java
Method method = PaymentService.class
    .getDeclaredMethod("sendPayment", Payment.class);

Retry retry = method.getAnnotation(Retry.class);
if (retry != null) {
    int attempts = retry.maxAttempts();
}
~~~

If Retry only has CLASS or SOURCE retention, getAnnotation(Retry.class) does not provide runtime metadata as expected. Choosing the wrong retention is a contract bug between the author and consumer.

## 10. @Documented, @Inherited, and @Repeatable

### @Documented

@Documented instructs the Javadoc tool to include the annotation in generated API documentation. It is useful when the annotation is part of the public contract that library users need to see.

@Documented does not change how the compiler checks code, does not extend retention, and does not produce runtime behavior.

### @Inherited

@Inherited allows an annotation on a class declaration to be inherited when querying subclass annotations if the subclass does not declare that annotation directly.

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AuditedType {
}

@AuditedType
class BaseService {
}

class OrderService extends BaseService {
}
~~~

With reflection, OrderService.class.getAnnotation(AuditedType.class) can return the annotation inherited from BaseService.

The scope of @Inherited is quite narrow:

- Applies only to annotations on class declarations.
- Does not apply to methods, fields, constructors, or parameters.
- Does not inherit annotations from interfaces implemented by a class.
- Does not mean every annotation on a superclass is automatically copied onto subclasses.

If method or interface inheritance rules are needed, a framework must define its own hierarchy traversal and override handling.

### @Repeatable

@Repeatable allows the same annotation type to appear multiple times at the same location:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
public @interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Roles {
    Role[] value();
}
~~~

~~~java
@Role("reader")
@Role("writer")
class ReportService {
}
~~~

The compiler represents repeated annotations via the container annotation Roles. When reading via reflection, use getAnnotationsByType(Role.class) to retrieve the unpacked repeated annotations, even when stored via the container.

The container must have a value element returning an array of the repeatable annotation. Retention and target of the container must be compatible with the repeatable annotation; detailed rules are verified by the Java compiler.

## 11. Meta-Annotations and Composed Annotations

A meta-annotation is an annotation attached to an annotation type to describe how that annotation is used or processed. @Target, @Retention, @Documented, @Inherited, and @Repeatable are Java's standard meta-annotations.

Frameworks can allow a custom annotation to carry other annotations:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface AuditRead {
}
~~~

A framework can define AuditRead as a composed annotation, and then look up metadata on that annotation type when reading methods. However, core Java does not mandate that a custom annotation inherits or merges the semantics of meta-annotations inside it. Consumers must implement lookup rules, precedence, and conflict handling.

This is an important point when designing framework annotations: if composed annotations are supported, document whether the consumer searches meta-annotations recursively or reads only direct annotations.

## 12. Annotation Types Do Not Validate All Semantic Conditions Automatically

The compiler catches many structural errors:

- Do elements have valid types?
- Is the annotation used at a location allowed by @Target?
- Are all required elements supplied?
- Are values of the right type and valid constant forms?
- Does a repeatable annotation have a valid container?

However, the standard Java compiler does not know domain-specific rules such as:

- maxAttempts must be greater than 0.
- maxDelayMillis must be greater than or equal to initialDelayMillis.
- If mode is REMOTE then endpoint must be configured.
- Two annotations must not appear simultaneously on the same method.

These conditions need to be checked by an annotation processor, framework bootstrap validator, or runtime consumer. Decide early when to report errors so misconfigurations do not silently reach production.

## 13. Consumers Read Annotations and Enforce the Contract

There are three common consumer groups:

| Consumer | Timing | Role |
|---|---|---|
| Compiler or annotation processor | During compilation. | Validate metadata, emit warnings/errors, generate code or resources. |
| Bytecode tool | Post-compile or in build pipeline. | Read metadata in class files to analyze or transform bytecode. |
| Framework/runtime reflection | At startup or while the application runs. | Create dependencies, validate objects, map persistence, run tests, or apply policies. |

A good consumer needs to:

1. Identify the exact annotation type to read.
2. Define the search scope: declared elements, superclasses, interfaces, or meta-annotations.
3. Read defaults and provided values according to the contract.
4. Validate whether value combinations are valid.
5. Define precedence when multiple annotations affect the same target.
6. Report errors with location and enough details to fix.
7. Avoid performing side effects before verifying required metadata.

For example, a retry framework may read @Retry on a method when building a proxy or interceptor. The consumer must know whether maxAttempts is total executions or retries after the first attempt. If two frameworks interpret this differently, the same annotation produces incompatible behavior.

## 14. Example: Validator Reading a Custom Annotation

Suppose we need a Range annotation for numeric fields:

~~~java
import java.lang.annotation.*;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
public @interface Range {
    long min();
    long max();
}
~~~

Usage:

~~~java
class ProductRequest {
    @Range(min = 1, max = 100)
    int quantity;
}
~~~

A reflection consumer can read the metadata:

~~~java
Field field = ProductRequest.class.getDeclaredField("quantity");
Range range = field.getAnnotation(Range.class);

if (range != null) {
    long min = range.min();
    long max = range.max();
    // Validator uses min/max to check the actual value.
}
~~~

The annotation only supplies min and max. It does not read the field value, cast types, or reject requests on its own. The validator must define which data types are supported, how nulls are handled, inaccessible fields, and how errors are returned.

If the annotation allows placement on multiple field types, the consumer must check whether the field type is compatible. For instance, Range on String or BigDecimal needs an explicit conversion policy; otherwise, restrict the annotation to the numeric types the validator supports.

## 15. Compile-Time Annotation Processing

The Java annotation processing API allows processors to read annotations during compilation. Processors can:

- Check additional rules unknown to the compiler.
- Emit diagnostic warnings or errors attached to elements.
- Generate source code, classes, or resources.
- Create registries or metadata so runtime does not need full-classpath reflection scanning.

Processors typically operate via APIs in javax.annotation.processing and javax.lang.model. They process the program's element model rather than parsing source text manually with regex.

For example, a processor for @Retry could emit a compile error if maxAttempts is less than 1 or maxDelayMillis is lower than initialDelayMillis. This catches bad configuration before running the application.

A processor should:

- Process only the annotations and elements it supports.
- Report clear errors with location, element, and violated condition.
- Not assume all types can be loaded via reflection during compilation.
- Handle multiple rounds when generating additional sources.
- Avoid depending on unguaranteed processing order.
- Have dedicated compile tests verifying diagnostics and generated output.

## 16. Reflection, Performance, and Metadata Caching

If retention is RUNTIME, reflection can read annotations:

- getAnnotation retrieves annotations according to the API's lookup rules, potentially considering inheritance for class annotations marked with @Inherited.
- getDeclaredAnnotation retrieves only annotations declared directly on the element.
- getAnnotationsByType handles repeatable annotations and containers.
- getDeclaredAnnotationsByType considers only directly declared annotations and unpacks corresponding containers.

Frameworks must choose the API matching desired semantics. Use getAnnotation when class inheritance is wanted; use getDeclaredAnnotation when only directly declared metadata is accepted.

Reflection metadata generally does not change during the lifetime of a loaded class. Frameworks can scan and cache metadata at startup instead of repeating reflection on every request. Caches must be managed appropriately for class loaders, hot reload, or plugin lifecycles to avoid retaining old class loaders in memory.

If an annotation is needed only for compile-time validation, choosing SOURCE or a processor reduces the need to keep runtime metadata. If a runtime framework must read it, RUNTIME must be chosen.

## 17. Designing Evolvable Annotations

Annotations frequently become part of a library or framework's public API. Changing declarations can impact source code and compiled binaries.

Several principles:

- Adding a new element with a default is usually more compatible than adding a new required element.
- Renaming or changing an element's type can break source compilation or binary compatibility.
- Changing a default can alter the behavior of existing annotation usages that omit that element.
- Narrowing @Target can render existing code invalid.
- Changing retention can prevent processors, bytecode tools, or runtime frameworks from seeing metadata as before.
- Changing an element's semantics while keeping its type intact can still break behavioral compatibility.
- If an annotation has a repeatable container, changes to the container structure must be considered alongside the base annotation.

Do not add numerous elements just because you can. An annotation with too many Boolean flags easily produces contradictory combinations. When configuration involves complex branches and dependencies, a configuration object or DSL may fit better.

## 18. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Vague element name like timeout | Users do not know units or when it applies. | Use timeoutMillis or timeoutSeconds and document semantics. |
| Undocumented defaults | Users omit elements without knowing resulting behavior. | Document default values and their meaning clearly. |
| Omitting @Target | Annotations can appear where they have no meaning. | Specify concrete targets. |
| Choosing SOURCE when framework needs reflection | Runtime cannot read the annotation. | Use RUNTIME or move processing to compile time. |
| Assuming annotations create behavior themselves | Metadata exists without a consumer. | Build and test the consumer. |
| Stuffing dynamic logic into annotations | Runtime-dependent values cannot be expressed as element values. | Use configuration objects/providers. |
| Too many Boolean flags | Many conflicting combinations, hard to validate. | Use enums, nested annotations, or another config structure. |
| Undefined annotation merging rules | Frameworks process multiple annotations in unclear order. | Specify precedence and conflict policies. |
| Using @Inherited on methods/interfaces | Wrong expectations about metadata inheritance. | Implement hierarchy lookup explicitly in the consumer. |
| Not validating related values | Syntactically valid annotations are semantically broken. | Use processors or startup validators. |

## 19. Testing Annotation Contracts

Testing should cover both declarations and consumers.

### Structural Tests

- Does the annotation have the right @Target?
- Does retention match the consumer?
- Are required elements and defaults correct?
- Are element types within the set allowed by Java?
- Does the repeatable container have a valid structure?

### Semantic Tests

- Do defaults produce the expected behavior?
- Are units and value ranges validated?
- Can elements form contradictory combinations?
- Does the consumer handle absent annotations properly?
- Does the consumer distinguish direct, inherited, and meta-annotations?
- Are multiple repeated annotations read in the right order and with right semantics?

### Compile-Time and Runtime Tests

- Write compile tests for valid and invalid usages.
- Verify annotation processors emit accurate diagnostics.
- Verify generated sources/resources if any.
- Test reflection with SOURCE, CLASS, and RUNTIME using appropriate tools.
- Test getDeclaredAnnotation and getAnnotation according to inheritance requirements.
- Test getAnnotationsByType for repeatable annotations.
- Test compatibility when adding elements or changing defaults.

For framework annotations, end-to-end tests should prove metadata is actually interpreted by the consumer into intended behavior. Checking only that an annotation compiles is insufficient.

## 20. Annotation Design Process

1. Define the declarative intent the annotation needs to express.
2. Identify the consumer that will read the metadata and at what timing.
3. Choose @Target matching the exact declaration or type-use context.
4. Choose @Retention according to compile-time, bytecode, or runtime needs.
5. Choose element types within Java's limits.
6. Define required elements, defaults, units, valid ranges, and semantics.
7. Define relationships between elements and rules for invalid combinations.
8. Specify @Inherited, @Repeatable, or meta-annotations only if truly needed.
9. Define how the consumer discovers, merges, caches, and reports metadata errors.
10. Test compile time, reflection, framework behavior, and API compatibility.

A good annotation is small enough to be understood right at the usage site, yet its contract is clear enough for every consumer to process consistently.

## Remember

Annotations are declarative metadata; @interface defines elements, while the compiler, annotation processor, bytecode tool, or framework determines how to interpret them. Element types are restricted by Java and values must be of valid forms; defaults, @Target, and @Retention are part of the public contract. @Documented affects documentation, @Inherited applies only to class annotations under narrow rules, and @Repeatable uses containers to represent multiple occurrences. When designing annotations, document meaning, units, ranges, checking time, consumers, and error reporting; then test both metadata and consumer-produced behavior.
