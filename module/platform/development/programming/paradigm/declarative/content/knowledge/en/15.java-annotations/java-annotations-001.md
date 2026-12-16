# Annotations Store Metadata and Do Not Execute Behavior Themselves

In Java, an annotation is a way of attaching metadata to elements such as a class, method, field, parameter, package, or data type. This metadata can describe the author's intent, provide information to the compiler, annotation processors, build tools, libraries, or frameworks.

For example, @Override informs the compiler that a method is intended to override an inherited method. @Deprecated marks an API as no longer recommended. @Entity can provide metadata for a JPA provider to map a class to an entity. @Test helps a test engine recognize a test method.

An annotation itself only declares metadata. It does not contain a method body to run on its own when the program encounters an annotated class or method. Behavior only emerges when another component reads the metadata and interprets it: the compiler performs checks, an annotation processor generates code, Reflection reads annotations at runtime, or a framework creates proxies and invokes corresponding logic.

This is an example of declarative thinking: the author describes properties or intent; tooling is responsible for understanding the metadata and deciding how to process it. To understand the mechanism properly, it is necessary to separate the annotation, annotation declaration, annotation processing, Reflection, and behavior executed by a framework.

## 1. Annotations Are Metadata Attached to Java Elements

An annotation begins with the @ character and the annotation name. It can be placed before a declaration:

~~~java
@Override
public String toString() {
    return "Order";
}
~~~

In the example, @Override attaches metadata to the toString method. The compiler checks whether this method actually overrides or implements a corresponding method in a supertype or interface. If not, the program fails to compile.

The annotation does not make the method run by itself, nor does it alter the method body. It provides a piece of information for the compiler to apply a validation rule.

Some representative annotations:

| Annotation | Metadata or purpose | Interpreting component |
|---|---|---|
| @Override | Method intended to override an inherited method | Java compiler |
| @Deprecated | API is no longer recommended | Compiler, IDE, and analysis tools |
| @SuppressWarnings | Category of warnings requested to be ignored | Compiler |
| @FunctionalInterface | Interface intended to have a single matching abstract method | Compiler |
| @Test | Method or element marked as a test | Test engine |
| @Entity | Class marked as a persistence entity | JPA provider |
| @Transactional | Declares transaction semantics according to the framework | Framework transaction infrastructure |

The annotations in the table do not operate in the same way. Some are handled directly by the compiler; others take effect only when the corresponding library or framework is installed and configured.

### 1.1. Metadata Is Different from Behavior

Suppose we have:

~~~java
@Deprecated
public void oldApi() {
    // implementation
}
~~~

@Deprecated does not prevent the method from being called. It marks the method as an API that is no longer recommended. The compiler or IDE may display a warning when other code uses that method.

If no tool inspects the metadata, attaching this annotation does not by itself create a mechanism to block calls.

Similarly:

~~~java
@Test
public void calculatesTotal() {
    // test body
}
~~~

@Test does not invoke the test method on its own. A test engine scans or receives a list of tests, identifies methods carrying the annotation, and decides when to call them, how to create fixtures, how to collect results, and how to report failures.

### 1.2. Annotations Are Not Comments

Comments are primarily intended for human readers or documentation tools. An annotation is a Java language construct, checked syntactically by the compiler and potentially stored in bytecode or read via Reflection depending on its retention policy.

For example:

~~~java
// This method is intended to override.
public String name() {
    return "item";
}
~~~

A comment does not cause the compiler to verify overriding. With an annotation:

~~~java
@Override
public String name() {
    return "item";
}
~~~

the compiler can detect an error if the method does not override a valid method.

Annotations have clearer structure and contracts than comments, yet they still do not execute application behavior themselves.

## 2. Declaring Annotations with @interface

Java allows defining custom annotations using the @interface syntax.

~~~java
public @interface Audited {
}
~~~

That annotation can be used on a class or method:

~~~java
@Audited
public class PaymentService {
    public void capture() {
        // capture payment
    }
}
~~~

Audited is currently just metadata without elements. To store additional information, an annotation can declare elements (annotation elements):

~~~java
public @interface Audited {
    String action();
    String category() default "GENERAL";
}
~~~

Usage:

~~~java
@Audited(action = "CAPTURE", category = "PAYMENT")
public void capture() {
    // capture payment
}
~~~

The action element is required because it has no default value. category has a default, so the user can omit it:

~~~java
@Audited(action = "REFUND")
public void refund() {
    // refund payment
}
~~~

Annotation elements have syntax similar to method declarations, but without parameters, without a method body, and without a throws clause.

### 2.1. Data Types Allowed in Annotations

The return type of an annotation element is restricted. You can use:

- Primitive types: byte, short, int, long, float, double, char, boolean.
- String.
- Class or class literal types.
- Enum.
- Another annotation type.
- Arrays of the allowed types listed above.

For example:

~~~java
public @interface Endpoint {
    String path();
    HttpMethod method() default HttpMethod.GET;
    Class<?> handler();
    String[] roles() default {};
}

enum HttpMethod {
    GET, POST, PUT, DELETE
}
~~~

You cannot use an arbitrary object such as List<String>, Map, or a business domain class as an annotation element value. Annotations are designed to carry structured metadata that can be stored in class files.

### 2.2. Default Values

An annotation element can declare a default:

~~~java
public @interface RetryPolicy {
    int attempts() default 3;
    long delayMillis() default 200;
}
~~~

Usage:

~~~java
@RetryPolicy
public void synchronize() {
}
~~~

Default values keep annotations concise. However, defaults are also part of the API contract. Changing a default in a new library version can cause the same source code to be interpreted differently when compiled or executed with another version.

Care is required for annotations used in long-lived systems: document the meaning of defaults, numeric units, and how the framework applies those values.

### 2.3. A Single Element Named value Has Shorthand Syntax

If an annotation has an element named value and the user supplies only that element, Java allows shorthand syntax:

~~~java
public @interface Roles {
    String[] value();
}
~~~

It can be used as:

~~~java
@Roles({"ADMIN", "AUDITOR"})
public class ReportService {
}
~~~

The equivalent explicit form:

~~~java
@Roles(value = {"ADMIN", "AUDITOR"})
public class ReportService {
}
~~~

This rule is purely language syntax. It does not turn value into an executable instruction.

## 3. Meta-Annotations Describe Annotations Themselves

Java provides annotations that can be attached to an annotation declaration to describe where it can be used, its storage lifecycle, and certain rules. These are called meta-annotations.

Important meta-annotations include:

- @Retention.
- @Target.
- @Documented.
- @Inherited.
- @Repeatable.

They govern how the compiler and tooling understand an annotation declaration. Not all of them have the same impact, and no meta-annotation executes business logic on its own.

## 4. Retention Policy: How Long Does an Annotation Exist?

@Retention determines at what level an annotation is retained during the compilation and execution lifecycle.

Java has three policies:

| Policy | Meaning | Readable via Reflection at runtime? |
|---|---|---|
| SOURCE | Exists only in source; discarded from the class file | No |
| CLASS | Recorded in the class file; need not be available to runtime Reflection | Not via standard Reflection APIs |
| RUNTIME | Recorded in the class file and readable via Reflection at runtime | Yes |

If @Retention is not declared, the default policy is CLASS.

### 4.1. SOURCE

For example:

~~~java
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.METHOD)
public @interface GenerateLog {
}
~~~

The GenerateLog annotation exists only in source. The compiler or an annotation processor can read it during compilation. Afterward, the annotation is not stored as a runtime annotation in the class file.

A code generation tool can use a SOURCE annotation to generate supporting files or check source code. If you want a framework to read the annotation after the application is running, SOURCE is not suitable.

### 4.2. CLASS

~~~java
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
public @interface InternalModel {
}
~~~

The annotation is written into the class file but is not exposed by standard Reflection APIs as a runtime annotation.

CLASS retention is suitable when metadata needs to be kept in bytecode for tools or post-compilation processing, without needing to be queried via Reflection while the application is running.

### 4.3. RUNTIME

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RequiresRole {
    String value();
}
~~~

A framework or application can read the annotation:

~~~java
Method method = ReportService.class
    .getMethod("export");

RequiresRole rule =
    method.getAnnotation(RequiresRole.class);

if (rule != null) {
    System.out.println(rule.value());
}
~~~

Here, Reflection reads the metadata. The code that checks roles or blocks calls must be written separately by the framework or application. The annotation only provides the data "which role is required".

### 4.4. Choosing Retention Based on Where Metadata Is Read

A common guideline:

- Needed only by the compiler or processor at compile time: SOURCE.
- Needs to remain in bytecode for class-processing tools without needing runtime Reflection: CLASS.
- Needed by a framework scanning annotations while the application runs: RUNTIME.

Do not default every annotation to RUNTIME. Runtime retention keeps metadata in class files and accessible to Reflection, but it also introduces runtime dependencies on classes, classloaders, and libraries containing the annotation.

## 5. Target: Where Is an Annotation Allowed to Be Placed?

@Target restricts the locations where Java allows an annotation to be used.

For example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD
})
public @interface Audited {
    String action();
}
~~~

The Audited annotation can be attached to a class, method, and field. If placed on a parameter or local variable, the compiler reports an error because those locations are not in the list.

Some ElementType values:

| ElementType | Location |
|---|---|
| TYPE | Class, interface, enum, annotation type |
| FIELD | Field, including enum constant |
| METHOD | Method |
| PARAMETER | Method or constructor parameter |
| CONSTRUCTOR | Constructor |
| LOCAL_VARIABLE | Local variable |
| ANNOTATION_TYPE | An annotation declaration |
| PACKAGE | Package declaration |
| TYPE_PARAMETER | Type parameter declaration |
| TYPE_USE | Data type use location |
| MODULE | Module declaration |
| RECORD_COMPONENT | Record component in Java versions supporting records |

If @Target is omitted, the annotation can be used in declaration contexts according to Java rules, though this does not automatically mean all type-use contexts are valid. When designing public annotations, explicitly declaring the target helps prevent misuse.

### 5.1. TYPE_USE and TYPE_PARAMETER Are Different

For example:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
public @interface NonNull {
}
~~~

It can be attached to a type use location:

~~~java
List<@NonNull String> names;
~~~

TYPE_PARAMETER applies to a type parameter declaration:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
public @interface ImmutableType {
}

class Box<@ImmutableType T> {
}
~~~

These two locations are different: one marks the declaration of a type parameter, while the other marks how a type is used. Nullness analysis, taint analysis, or type-checking tools can leverage that metadata.

## 6. Remaining Meta-Annotations

### 6.1. @Documented

@Documented instructs Javadoc to include the annotation in the generated API documentation in appropriate locations.

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface PublicApi {
}
~~~

It affects the generated documentation and does not change method behavior.

### 6.2. @Inherited

@Inherited allows an annotation on a class to be inherited when querying annotations on a subclass via the corresponding Reflection API.

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface ManagedComponent {
}
~~~

If a superclass is annotated with @ManagedComponent, a subclass can retrieve this annotation through Class.getAnnotation.

Important points:

- @Inherited applies only to annotations on classes.
- It does not cause annotations on interfaces to be automatically inherited like class annotations.
- It does not apply to methods or fields.
- Class.getDeclaredAnnotation looks only for annotations declared directly on the current class.
- Class.getAnnotation can return inherited annotations if the annotation type is marked with @Inherited.

For example:

~~~java
@ManagedComponent
class BaseService {
}

class BillingService extends BaseService {
}
~~~

~~~java
boolean inherited =
    BillingService.class
        .isAnnotationPresent(ManagedComponent.class);
~~~

With the ManagedComponent annotation above, the result can be true due to @Inherited. If @Inherited is removed, querying on the subclass does not automatically retrieve the annotation from the superclass.

### 6.3. @Repeatable

@Repeatable allows an annotation to appear multiple times on the same element.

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

Usage:

~~~java
@Role("ADMIN")
@Role("AUDITOR")
class ReportService {
}
~~~

The compiler represents multiple occurrences through the container annotation Roles according to Java rules. When reading, getAnnotationsByType should be used to obtain repeatable annotations:

~~~java
Role[] roles =
    ReportService.class.getAnnotationsByType(Role.class);
~~~

getAnnotation and getDeclaredAnnotation may expose the container annotation depending on the situation; getAnnotationsByType is designed to handle repeatable annotations conveniently.

## 7. The Compiler Checks Certain Annotations Directly

Several standard Java annotations have compiler-defined semantics. No separate framework is needed for them to perform checks or emit warnings.

### 7.1. @Override

~~~java
class BaseHandler {
    public void handle() {
    }
}

class JsonHandler extends BaseHandler {
    @Override
    public void handle() {
    }
}
~~~

The compiler verifies that the handle method actually overrides a corresponding method. If the method is renamed to handles, the annotation is no longer valid and compilation fails.

@Overrride does not change dispatch or the method body; Java's built-in overriding mechanism determines which method is invoked at runtime.

### 7.2. @Deprecated

~~~java
@Deprecated(since = "2.0", forRemoval = true)
public void oldExport() {
}
~~~

This annotation marks the API as deprecated and potentially subject to removal in the future. The compiler and IDEs can warn code that calls this API.

It does not automatically remove the method, block calls, or migrate code to a new API. Migration must be carried out by developers or dedicated tools.

### 7.3. @SuppressWarnings

~~~java
@SuppressWarnings("unchecked")
List<String> names = (List<String>) rawValue;
~~~

This annotation instructs the compiler to ignore a specific category of warnings within the permitted scope. It does not fix the underlying cause of the warning, nor does it make the cast safe.

Suppression scope should be limited to the smallest possible piece of code, and the reason should be explained when a warning cannot be avoided.

### 7.4. @FunctionalInterface

~~~java
@FunctionalInterface
public interface Mapper<T, R> {
    R map(T input);
}
~~~

The compiler checks that the interface conforms to the definition of a functional interface. An interface can have default methods or static methods and still have a single matching abstract method.

This annotation is a compile-time contract check; it does not create lambdas or invoke methods itself.

## 8. Compile-Time Annotation Processing

Java annotation processing allows tools to run during compilation to read annotations and generate source code, resources, or report errors.

A processor is a separate program component. The annotation only provides metadata that the processor reads. Code generation or checking behavior occurs because the processor is invoked by the compiler or build tool.

### 8.1. Example of an Annotation Read by a Processor

Annotation:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateBuilder {
}
~~~

Usage:

~~~java
@GenerateBuilder
public class Customer {
    private String name;
    private int age;
}
~~~

An annotation processor can detect that the Customer class has @GenerateBuilder and generate a CustomerBuilder class. The source annotation does not need to exist in runtime bytecode if the work has already completed at compile time.

### 8.2. A Processor Is Code Running During the Build

A processor typically extends AbstractProcessor:

~~~java
@SupportedAnnotationTypes("example.GenerateBuilder")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public class BuilderProcessor extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        for (Element element :
                roundEnv.getElementsAnnotatedWith(
                    GenerateBuilder.class)) {
            // Inspect element and generate source.
        }

        return true;
    }
}
~~~

The example above only outlines the main entry point. A real-world processor must handle many concerns:

- Checking the kind of annotated element.
- Reading annotation elements and defaults.
- Validating class structure.
- Handling multiple processing rounds.
- Generating source files using Filer.
- Reporting errors and warnings using Messager.
- Avoiding duplicate file generation.
- Handling types, generics, and nested classes.
- Coordinating with Java versions and build tools.

The processor executes during the build process. It is not the annotation itself running the code above.

### 8.3. Processing Rounds

The compiler may run annotation processing in multiple rounds. A processor generates additional source files; the new sources may contain annotations and trigger processors in the next round.

A processor must track which annotations have been processed and when no new sources remain. It should not assume there is only one round.

If a processor generates files with the same name across multiple rounds, the build may fail. Therefore, processing state must be checked and output naming must be stable.

### 8.4. Filer and Messager

Filer is the API for a processor to create source files, class files, or resources in the annotation processing environment. Messager enables emitting diagnostics such as NOTE, WARNING, or ERROR.

Conceptual example:

~~~java
processingEnv.getMessager().printMessage(
    Diagnostic.Kind.ERROR,
    "Class must have an appropriate constructor",
    element
);
~~~

A processor can reject a build if metadata does not satisfy the contract. This is a way to enforce declarative rules through static checks before the program runs.

### 8.5. Processors Should Not Be Confused with Runtime Frameworks

Processors operate during compilation. Runtime frameworks can read annotations stored in class files and produce behavior when the application runs.

The two mechanisms differ:

| Mechanism | Timing | Input | Common outcome |
|---|---|---|---|
| Annotation processing | Build/compile | Source elements and annotations | Generated source/resource or diagnostic |
| Reflection | Runtime | Class metadata | Reading annotations, methods, fields |
| Framework scanning | Startup or runtime | Classpath and metadata | Registering beans, routes, mappings |
| Proxy/AOP | Runtime | Metadata and bean structure | Intercepting method invocation |
| Compiler built-in checks | Compile | Standard annotations and source | Checks, warnings, or errors |

## 9. Reflection Reads Annotations at Runtime

If an annotation has RUNTIME retention, the program can read its metadata using the Reflection API.

For example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RequiresRole {
    String value();
}
~~~

Method declaration:

~~~java
class ReportService {
    @RequiresRole("REPORT_ADMIN")
    public void export() {
    }
}
~~~

Reading the annotation:

~~~java
Method method =
    ReportService.class.getMethod("export");

RequiresRole annotation =
    method.getAnnotation(RequiresRole.class);

if (annotation != null) {
    String requiredRole = annotation.value();
    System.out.println(requiredRole);
}
~~~

The snippet only reads metadata and prints the value. To protect the method, the application must have a component checking permissions before calling the method or a framework intercepting the call.

### 9.1. Commonly Used Reflection APIs

| API | Purpose |
|---|---|
| getAnnotation | Reads an annotation, potentially considering inheritance according to applicable rules |
| getDeclaredAnnotation | Reads only annotations declared directly on the element |
| getAnnotations | Gets annotations present according to the API's rules |
| getDeclaredAnnotations | Gets directly declared annotations |
| getAnnotationsByType | Reads annotations by type, supporting repeatable annotations |
| isAnnotationPresent | Checks whether an annotation is present |

Class, Method, Field, Constructor, Parameter, and other reflective elements provide corresponding APIs. Type-use annotations may require the AnnotatedType API rather than simply reading annotations from Method or Field.

### 9.2. Reflection Does Not Enforce Rules Automatically

For example:

~~~java
if (method.isAnnotationPresent(RequiresRole.class)) {
    // The application still has to check the current user's role.
}
~~~

Detecting an annotation does not automatically guarantee access control. Permission-checking code needs to know the current user, roles, resource, policy, and how to handle insufficient permissions.

If you only attach @RequiresRole without an interceptor, filter, or calling code reading the annotation, the metadata may produce no effect.

### 9.3. Performance and Observability

Reflection has overhead and must be considered in systems scanning many classes or methods. Frameworks typically scan once at startup, build a metadata cache, or create a registry to avoid repeating the same work.

Actual performance should be measured. One should neither assume all Reflection is prohibitively slow nor assume all annotation scanning is free.

## 10. Frameworks Interpret Annotations to Create Behavior

Many Java frameworks use annotations as a small DSL: the author describes metadata on classes or methods, and the framework reads the metadata and configures behavior.

### 10.1. Spring-Style Dependency Injection

~~~java
@Component
public class InvoiceService {
    private final InvoiceRepository repository;

    public InvoiceService(InvoiceRepository repository) {
        this.repository = repository;
    }
}
~~~

@Component marks a class as a candidate for Spring component scanning to discover and register as a bean, depending on application configuration.

The annotation does not instantiate the object itself. ApplicationContext and the bean factory perform scanning, bean creation, dependency resolution, and lifecycle management.

### 10.2. Transaction Annotations

~~~java
@Transactional
public void transfer(Account source, Account target, BigDecimal amount) {
    // update both accounts
}
~~~

In Spring, @Transactional supplies metadata to the transaction infrastructure. The framework can create a proxy or use an appropriate weaving mechanism to open, commit, or roll back a transaction around the method call.

This depends on how the framework is configured and how the method is invoked. Certain cases like self-invocation may bypass the proxy, so the annotation may not create a transaction as the author expects.

You must understand proxy boundaries, propagation, isolation, rollback rules, and exception types. One cannot conclude that merely adding @Transactional makes all inner operations atomic in every situation.

### 10.3. JPA Entity Mapping

~~~java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "display_name")
    private String displayName;
}
~~~

@Entity, @Table, @Id, and @Column describe the mapping between a class and tables/columns. The JPA provider reads the metadata to manage the persistence context, generate SQL, and map data.

Annotations do not connect to the database or write data on their own. EntityManager, the provider, transactions, and the datasource perform that work.

### 10.4. Test Frameworks

~~~java
class PriceServiceTest {
    @Test
    void calculatesDiscount() {
        // assertions
    }
}
~~~

@Test is metadata for the test engine to discover test methods. The engine is responsible for discovery, fixture initialization, method invocation, exception collection, and reporting results.

Without a test engine or proper configuration, the @Test annotation does not run tests by itself.

### 10.5. JAX-RS or Spring MVC Mapping

~~~java
@Path("/orders")
public class OrderResource {
    @GET
    @Path("/{id}")
    public Order getOrder(@PathParam("id") String id) {
        return service.find(id);
    }
}
~~~

The annotations describe routes, HTTP methods, and how path parameters are mapped. The runtime framework registers endpoints, receives requests, converts parameters, and invokes methods.

HTTP routing is not executed by the annotation. The dispatcher or runtime server reads metadata and routes requests.

## 11. Meta-Annotations and Composed Annotations

Frameworks can allow creating annotations composed from multiple other annotations. For example, a custom annotation can carry standard or framework annotations to reuse configuration.

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Component
public @interface ApplicationService {
}
~~~

In a framework that supports meta-annotation scanning, @ApplicationService can be understood as a stereotype similar to @Component.

This keeps the application's vocabulary closer to its business domain. Instead of repeating multiple annotations on every class, the author can create one annotation with a specific meaning.

However, how a framework searches meta-annotations, handles aliases, and merges attributes depends on the framework. The Java language does not specify that all nested annotations are merged in the same way.

### 11.1. Composed Annotations Are Not General Java Macros

A composed annotation does not replace source code or execute arbitrary commands. The framework needs logic to read meta-annotations and interpret the configuration.

If the framework does not support meta-annotations, the custom annotation may simply be unrecognized metadata.

### 11.2. Aliases and Attribute Overrides

Some frameworks allow custom annotations to map their attributes to meta-annotation attributes. This alias mechanism is a framework feature, not a general Java rule.

When using it, carefully read the precedence, default, and conflict rules. If two meta-annotations declare conflicting attributes, the framework may reject them or apply a specific rule.

## 12. Annotations and the Declarative Programming Model

An annotation is metadata; it can serve as part of a declarative DSL when another component understands that metadata.

For example:

~~~java
@Route(path = "/orders", method = HttpMethod.GET)
public Order getOrder() {
    return service.findCurrent();
}
~~~

The author declares the route and HTTP method. The dispatcher interprets the metadata to register the endpoint.

However, the method body remains imperative or functional code depending on how it is written. An annotation does not make the entire method declarative.

We can distinguish:

| Component | Role |
|---|---|
| Annotation declaration | Defines the metadata type and elements |
| Annotation usage | Attaches metadata values to a class/method/field |
| Processor or framework | Reads and interprets metadata |
| Generated code/proxy/registry | Mechanism that may be created from metadata |
| Method body | Actual logic executed when the method is called |

An application can combine declarative metadata and imperative implementation. This is common in Java: annotations describe configuration or intent; the framework handles boilerplate; business code still performs concrete processing.

### 12.1. Annotations Do Not Replace Schemas or Type Systems

The compiler checks annotation syntax and certain constraints. However, custom annotations do not automatically add type checking for all business rules.

For example, a project-defined @NonNull does not automatically prevent null at runtime. A supporting static analyzer, annotation processor, compiler plugin, or framework is required to interpret it.

Similarly, @Range(min = 1, max = 10) does not validate data on its own without a Bean Validation provider or validation code.

### 12.2. Metadata Can Declare Policies, but There Must Be an Enforcement Point

An annotation like @RequiresRole only provides meaningful protection when calls pass through an enforcement point. If a method is called directly without going through an interceptor, or a code path bypasses the framework, the policy may not be enforced.

Security design must identify the authoritative check point. Annotations help describe policy; the interceptor or security service layer applies the policy.

## 13. Limitations and Risks of Using Annotations

### 13.1. Annotations Are Poorly Suited for Large Configurations

Annotation elements have data type restrictions and are typically stored in class metadata. If you need dynamic configuration, large lists, secrets, queries, or complex expressions, a configuration file or separate registry is usually more appropriate.

For example, a list of thousands of tenants or hourly changing policies should not be embedded in annotation declarations. Annotations are better suited for relatively stable metadata tied to source code.

### 13.2. Metadata Can Diverge from Actual Behavior

A method may be annotated with @Transactional yet not go through a proxy. An endpoint may carry @RequiresRole while an internal call path bypasses the interceptor. A class may carry @Entity yet not be registered with a persistence unit.

Therefore, both metadata and actual framework wiring must be verified.

### 13.3. Reflection Depends on Retention and Classloaders

If an annotation lacks RUNTIME retention, standard Reflection cannot read that annotation while the application is running.

In multi-classloader, plugin, or module environments, frameworks must ensure they scan the right classpath and use the right class identity. Two classes with the same name loaded by two different classloaders are not necessarily the same type.

### 13.4. Changing an Annotation API Can Affect Compatibility

Annotations are used as part of a public API. Changing element names, types, defaults, targets, or retention can impact source compatibility, binary compatibility, or runtime behavior.

For example, adding a required element without a default can prevent older source code from compiling. Changing retention from RUNTIME to CLASS can prevent frameworks from reading metadata at runtime.

Versioning and migration must be managed just like with other APIs.

### 13.5. Too Many Annotations Make Configuration Hard to Follow

If a class carries many annotations from multiple frameworks, processing order, meta-annotations, aliases, and precedence can become hard to trace.

Use domain-meaningful annotations, keep configuration in appropriate places, and avoid repeating values that can be inferred or set at a shared level.

### 13.6. Annotation Processing Can Impact Builds

Processors execute code during compilation and can read source metadata, generate files, or report errors. Buggy processors, compiler-version incompatibilities, or unstable code generation can break builds.

Pin processor versions, inspect generated sources, and keep builds reproducible. Processors should not rely on uncontrolled external state if deterministic builds are desired.

## 14. Testing Annotations and Interpreting Components

Testing should separate properly declared metadata from the behavior produced by a processor or framework.

### 14.1. Testing Annotation Structure

You can verify:

- Does the annotation have the right @Retention?
- Does @Target restrict to the right locations?
- Are required elements and defaults correct?
- Is the repeatable container valid?
- Is @Inherited actually needed?
- Are enum, class literal, and array values validly declared?

Some errors are caught by the compiler, yet tests for critical metadata contracts are still worthwhile.

### 14.2. Testing Annotation Processors

Processors should be tested with source fixtures:

- Source with valid annotations.
- Missing required elements.
- Annotation placed on a disallowed target.
- Class with unsupported structure.
- Multiple processing rounds.
- Colliding generated file names.
- Generated source compiles successfully.
- Diagnostics have useful locations and messages.

You can use the Java Compiler API or annotation processor testing frameworks to compile sample sources and verify outputs.

### 14.3. Testing Reflection

For RUNTIME annotations:

~~~java
@Test
void readsRoleMetadata() throws Exception {
    Method method =
        ReportService.class.getMethod("export");

    RequiresRole annotation =
        method.getAnnotation(RequiresRole.class);

    assertNotNull(annotation);
    assertEquals("REPORT_ADMIN", annotation.value());
}
~~~

You should also test absent annotations, inheritance, repeatable annotations, and type-use annotations if the system uses them.

### 14.4. Testing Framework Behavior

If an annotation is used for transactions, routing, dependency injection, or security, integration tests are needed to prove the framework actually applies the behavior:

- Requests to the right route invoke the right handler.
- Transactions roll back on configured exceptions.
- Beans are created and dependencies are injected.
- Security interceptors reject unauthorized users.
- Entity mappings read and write data correctly.
- The test engine discovers test methods.

Merely verifying an annotation's presence does not prove the framework executed the intended behavior.

### 14.5. Test Without Depending on Annotations When Possible

If an important business rule can be tested through standalone service or domain logic, test that logic outside of annotation integration tests. This helps separate bugs in business rules from framework wiring bugs.

## 15. Putting It Together: Declaring a Policy and an Interceptor

We define an annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RequiresRole {
    String value();
}
~~~

Use on a service:

~~~java
public class ReportService {

    @RequiresRole("REPORT_ADMIN")
    public void export() {
        // Generate report
    }
}
~~~

An interceptor can read metadata before allowing the call:

~~~java
public Object invoke(
        Object target,
        Method method,
        Object[] args) throws Exception {

    RequiresRole rule =
        method.getAnnotation(RequiresRole.class);

    if (rule != null &&
            !currentUserHasRole(rule.value())) {
        throw new SecurityException("Access denied");
    }

    return method.invoke(target, args);
}
~~~

This is a simplified example. A real system needs to handle inherited methods, interfaces, bridge methods, proxies, exception wrapping, user context, and call paths that bypass the interceptor.

Key takeaways:

1. @RequiresRole stores metadata.
2. Reflection reads metadata.
3. The interceptor interprets the required role.
4. The security service determines whether the current user has the role.
5. The interceptor decides whether to allow or deny the call.

If the interceptor is removed, the annotation remains on the method, but no enforcement occurs.

## 16. Workflow for Designing an Annotation

1. **Define the metadata purpose.** What does the annotation describe and who will read it?
2. **Choose the target.** Should the annotation be allowed on classes, methods, fields, parameters, or type-use?
3. **Choose retention.** Is the metadata needed only in source, in class files, or at runtime?
4. **Design minimal elements.** Include only needed values; pick valid types and meaningful defaults.
5. **Define semantics.** What are each element's unit, default, precedence, and applicable scope?
6. **Choose the interpretation mechanism.** Will the compiler, processor, Reflection, or a framework read the metadata?
7. **Identify the enforcement point.** If metadata represents a policy, which component ensures the policy is applied on every call path?
8. **Manage versioning.** Changes to elements, retention, target, or defaults require a compatibility strategy.
9. **Test across multiple layers.** Test declarations, processors, Reflection, and framework behavior.
10. **Document limitations.** State clearly when the annotation has no effect without a processor or framework.

## 17. Key Principles to Remember

Annotations in Java are metadata attached to program elements. @interface defines the metadata type; @Retention governs its lifecycle; @Target governs placement; other meta-annotations add rules for documentation, inheritance, or repeatability.

The compiler can check standard annotations; annotation processors can read source metadata and generate code during builds; Reflection can read RUNTIME annotations; frameworks can scan metadata to create beans, routes, transactions, mappings, or security interception. Those behaviors come from the interpreting components, not from the annotation itself.

**Annotations describe information; the compiler, processor, or framework decides how to process that information.** When designing an annotation, clearly establish who reads it, when it is read, how long the metadata persists, and which component executes or enforces the corresponding rules.
