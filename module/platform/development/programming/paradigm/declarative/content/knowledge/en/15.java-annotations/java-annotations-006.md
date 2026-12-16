# Reading Metadata with Reflection and Runtime Processing Costs

## 1. Annotations Are Metadata Attached to Programs

In Java, annotations allow attaching metadata to classes, methods, fields, parameters, packages, modules, type uses, and certain other locations. Annotations describe structured information for the compiler, build tools, frameworks, or applications to read and use.

For example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
    boolean enabled() default true;
}
~~~

An annotation can be attached to a class:

~~~java
@Feature(name = "checkout", enabled = true)
public class CheckoutService {
}
~~~

Annotations do not execute behavior themselves. They supply metadata. A framework can read this metadata via reflection and register services, create routes, apply policies, or configure dependency injection.

For example, an annotation describing a route:

~~~java
@HttpEndpoint(method = "GET", path = "/orders")
public List<Order> listOrders() {
    return orderService.findAll();
}
~~~

The framework needs to find methods carrying the annotation, read the HTTP method and path, and then build a routing table. The author declares intent via the annotation; the framework decides how to map requests to methods.

Within declarative programming, annotations are a form of structured metadata. Reflection is one of the mechanisms for reading that metadata while the program is running.

## 2. What Is Reflection?

Reflection is the ability of a program to inspect its own structure and interact with its own components at runtime. Java provides APIs in the java.lang.reflect package and related types in java.lang.

Through reflection, a program can:

- Obtain a Class object representing a type.
- Read annotations on classes, methods, fields, constructors, and parameters.
- List methods, fields, constructors, and supertypes.
- Read modifiers, generic types, and type information.
- Invoke methods or access fields based on metadata.
- Instantiate objects using constructors discovered at runtime.
- Inspect information about record components and annotated types.

Example reading an annotation on a class:

~~~java
Feature feature = CheckoutService.class.getAnnotation(Feature.class);

if (feature != null && feature.enabled()) {
    System.out.println("Register feature: " + feature.name());
}
~~~

The Class object is a common starting point. It represents the type loaded by a class loader, not a specific object instance.

Reflection can be useful for general-purpose frameworks, plugins, serializers, dependency injection, test runners, and configuration systems. For ordinary business logic, direct method calls or typed data access are usually easier to read and safer.

## 3. Retention Determines Where Metadata Remains

Annotations use the Retention meta-annotation to specify the metadata lifecycle:

~~~java
public enum RetentionPolicy {
    SOURCE,
    CLASS,
    RUNTIME
}
~~~

| Retention | Present in source | Present in class file | Readable by core reflection at runtime |
| --- | --- | --- | --- |
| SOURCE | Yes | No | No |
| CLASS | Yes | Yes | No |
| RUNTIME | Yes | Yes | Yes |

### SOURCE

The annotation exists only in source code and is discarded from the class file after compilation. It fits information meant for the compiler, linters, or annotation processors.

For example:

~~~java
@Retention(RetentionPolicy.SOURCE)
public @interface GeneratedFromSchema {
}
~~~

An annotation processor can read this annotation during compilation and generate code. An application running after compilation cannot use Class.getAnnotation to read a SOURCE annotation.

### CLASS

Metadata is written into the class file but is not exposed through standard runtime reflection. This is the default retention if an annotation does not declare @Retention.

CLASS is useful when bytecode-processing or build tools need metadata, yet the application does not need to read annotations at runtime.

### RUNTIME

Metadata is saved in the class file and can be read via reflection. If a framework needs to locate annotations at runtime to configure behavior, the annotation must have RUNTIME retention.

For example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface TransactionalAction {
}
~~~

If RUNTIME is forgotten, calling getAnnotation may return null even though the source code has the annotation. This is a common design mistake when frameworks define custom annotations.

## 4. Target Specifies Where Annotations Can Be Attached

The Target meta-annotation restricts valid placement locations:

~~~java
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD
})
public @interface Audited {
}
~~~

Some common ElementType values:

| ElementType | Location |
| --- | --- |
| TYPE | Class, interface, enum, annotation interface |
| METHOD | Method |
| FIELD | Field |
| CONSTRUCTOR | Constructor |
| PARAMETER | Parameter |
| LOCAL_VARIABLE | Local variable |
| ANNOTATION_TYPE | Annotation interface |
| PACKAGE | Package |
| MODULE | Module |
| TYPE_USE | Type use location |
| TYPE_PARAMETER | Type parameter declaration |
| RECORD_COMPONENT | Record component |

Target only states where an annotation is allowed to appear. It does not determine whether the annotation is retained in class files or readable at runtime; that belongs to Retention.

If Target is not declared, the annotation can be used in many declaration contexts according to Java rules. When designing framework annotations, restrict target so the compiler catches misuse early.

## 5. Reading Annotations on a Class

Class implements AnnotatedElement, providing methods to read annotations:

~~~java
Feature declared = CheckoutService.class.getDeclaredAnnotation(Feature.class);
Feature visible = CheckoutService.class.getAnnotation(Feature.class);
Annotation[] all = CheckoutService.class.getAnnotations();
Annotation[] declaredAll = CheckoutService.class.getDeclaredAnnotations();
~~~

Meaning:

- getAnnotation searches for an annotation of the requested type; for Class, it can consider inherited annotations per @Inherited rules.
- getDeclaredAnnotation searches only for annotations declared directly on the class.
- getAnnotations returns annotations present on the element under API rules, including inherited annotations if applicable.
- getDeclaredAnnotations returns only directly declared annotations.

The order of annotations in returned arrays should not be treated as business priority unless the framework contract explicitly defines its own rule.

An example:

~~~java
for (Annotation annotation : CheckoutService.class.getDeclaredAnnotations()) {
    System.out.println(annotation.annotationType().getName());
}
~~~

Do not scan all annotations and guess behavior by simple name. Compare exact annotation types or check metadata according to a defined contract.

## 6. Reading Annotations on a Field

Field reflection enables reading annotations attached directly to a field:

~~~java
public class Customer {
    @NotBlank
    private String email;
}
~~~

Reading metadata:

~~~java
Field email = Customer.class.getDeclaredField("email");
NotBlank rule = email.getDeclaredAnnotation(NotBlank.class);
~~~

getDeclaredFields returns fields declared directly on the class. getFields returns only accessible public fields according to Java inheritance rules. Do not confuse these two APIs when a framework needs to inspect private fields as well.

The order of returned fields is not guaranteed to match source declaration order. If a framework needs deterministic processing order, it must define explicit ordering rather than relying on the reflection array.

## 7. Reading Annotations on Methods and Constructors

Methods can contain annotations describing routes, transactions, authorization, mappings, or execution rules:

~~~java
public class OrderController {
    @HttpEndpoint(method = "GET", path = "/orders")
    public List<Order> list() {
        return List.of();
    }
}
~~~

Reading methods:

~~~java
for (Method method : OrderController.class.getDeclaredMethods()) {
    HttpEndpoint endpoint = method.getDeclaredAnnotation(HttpEndpoint.class);
    if (endpoint != null) {
        System.out.println(endpoint.method() + " " + endpoint.path());
    }
}
~~~

getDeclaredMethods returns only directly declared methods. getMethods returns accessible public methods, including inherited methods. Choose the API matching the scope the framework intends to scan.

Constructor is also an AnnotatedElement:

~~~java
Constructor<?> constructor =
    OrderService.class.getDeclaredConstructor(OrderRepository.class);

Inject inject = constructor.getDeclaredAnnotation(Inject.class);
~~~

Do not assume a class has only one constructor. A framework must specify clearly how to select a constructor—such as an annotated constructor, a single constructor, or a concrete precedence rule.

## 8. Reading Annotations on Parameters

Parameters can be annotated to describe binding, validation, or injection:

~~~java
public void createOrder(
    @RequestBody CreateOrderRequest request,
    @CurrentUser User user
) {
}
~~~

Reading annotations:

~~~java
Method method = OrderController.class.getDeclaredMethod(
    "createOrder",
    CreateOrderRequest.class,
    User.class
);

for (Parameter parameter : method.getParameters()) {
    for (Annotation annotation : parameter.getDeclaredAnnotations()) {
        System.out.println(annotation.annotationType().getSimpleName());
    }
}
~~~

Parameter names are not always preserved in class files. To read source names with Parameter.getName, the program typically must be compiled with the -parameters option. Parameter.isNamePresent indicates whether names were retained.

Frameworks should not rely on parameter names if the build does not guarantee this metadata. Explicit annotations or configuration usually provide a more stable contract.

## 9. Type-Use Annotations Differ from Declaration Annotations

Java supports TYPE_USE for attaching annotations at type-use positions:

~~~java
List<@NonNull String> names;
~~~

This annotation sits on the element type String inside the generic type, rather than simply on the field declaration. Consequently, calling Field.getAnnotation(NonNull.class) does not necessarily return that type-use annotation.

Reading annotated types:

~~~java
Field field = Example.class.getDeclaredField("names");
AnnotatedType annotatedType = field.getAnnotatedType();

if (annotatedType instanceof AnnotatedParameterizedType parameterized) {
    AnnotatedType[] arguments = parameterized.getAnnotatedActualTypeArguments();
    Annotation[] annotations = arguments[0].getAnnotations();
}
~~~

Java provides specialized AnnotatedType subtypes for arrays, parameterized types, wildcards, and type variables. Frameworks must traverse the appropriate structure to read annotations nested inside generic types.

## 10. Annotations on Record Components

Since Java 16, record components can be accessed via RecordComponent:

~~~java
public record UserRequest(
    @NotBlank String username,
    @Email String email
) {
}
~~~

Reading metadata:

~~~java
for (RecordComponent component : UserRequest.class.getRecordComponents()) {
    System.out.println(component.getName());
    for (Annotation annotation : component.getDeclaredAnnotations()) {
        System.out.println(annotation.annotationType().getSimpleName());
    }
}
~~~

A record component is associated with a field, accessor, and canonical constructor parameter. Annotations propagate to those locations according to target and Java application rules. Frameworks should specify which abstraction they read metadata from to avoid applying the same rule twice.

## 11. @Inherited Applies Only to Class Annotations

@Inherited allows an annotation type to be inherited when reading annotations on a subclass if the subclass does not declare that annotation directly:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Audited {
}
~~~

For example:

~~~java
@Audited
class BaseService {
}

class PaymentService extends BaseService {
}
~~~

PaymentService.class.getAnnotation(Audited.class) can find the inherited annotation. However, getDeclaredAnnotation on PaymentService returns null because the subclass did not declare it directly.

Important limitations:

- @Inherited applies only to annotations on classes.
- Annotations on interfaces are not inherited under this mechanism.
- Annotations on methods, fields, and parameters are not automatically inherited.
- If the subclass declares an annotation of the same kind, the direct annotation is used instead of the superclass annotation according to lookup rules.

Do not assume annotation metadata behaves like Java method or field inheritance.

## 12. Repeatable Annotations and Containers

An annotation can be declared repeatable so it can appear multiple times on the same element:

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
@Role("auditor")
class ReportService {
}
~~~

To read all annotations of type Role, use getAnnotationsByType or getDeclaredAnnotationsByType:

~~~java
Role[] roles = ReportService.class.getDeclaredAnnotationsByType(Role.class);
~~~

The ByType APIs handle repeatable containers according to Java rules. If a framework uses getDeclaredAnnotation(Role.class) or iterates over the raw annotation array, it may not see individual Role instances as expected because class files may represent them via the Roles container.

## 13. Meta-Annotations and How Frameworks Discover Rules

Annotations can also carry other annotations. For example, a specialized annotation marked as transactional:

~~~java
@Transactional
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface ReadOnlyTransaction {
}
~~~

A framework can read ReadOnlyTransaction and then look up Transactional metadata on the annotation type to discover the underlying rule.

However, core Java reflection does not automatically traverse all meta-annotations recursively to produce a merged model. A framework must define:

- Whether to search meta-annotations.
- How many levels deep to search.
- How to handle cycles among annotation types.
- Whether direct annotations take precedence over meta-annotations.
- How to merge attributes and default values.
- Whether inherited annotations participate in meta-rules.

If multiple meta-annotation paths lead to a configuration, a conflict resolution rule is needed. Results should not depend on the order returned by reflection.

## 14. Annotation Instances Are Runtime-Provided Metadata Objects

When calling getAnnotation, the program receives an object implementing the annotation interface. The runtime provides behavior for reading annotation elements such as name(), enabled(), or handler().

~~~java
Feature feature = CheckoutService.class.getAnnotation(Feature.class);

if (feature != null) {
    String name = feature.name();
    boolean enabled = feature.enabled();
}
~~~

Code should depend only on the annotation interface and specified values. Do not cast an annotation instance to an internal implementation class or assume the runtime uses a specific proxy type.

Annotation interfaces contain parameterless member methods. Return types are restricted to types permitted by Java for annotations: primitives, String, Class, enums, annotations, or one-dimensional arrays of those valid types.

You cannot declare an annotation element returning List, Map, or an arbitrary object. If complex structure is needed, the annotation can reference a handler class or combine multiple annotations.

### Default Values

If an annotation element has a default value and the user omits it, calling the accessor returns the default value:

~~~java
public @interface Feature {
    String name();
    boolean enabled() default true;
}
~~~

With @Feature(name = "checkout"), feature.enabled() returns true. The default value comes from the current annotation definition. Changing a default in a library version can change the behavior of previously compiled classes without recompiling classes using the annotation. Therefore, default values are part of the compatibility contract.

## 15. Errors That Can Arise When Reading Annotations

Annotation metadata may reference types or enums that no longer exist at runtime. When reading or accessing values, errors can occur such as:

- TypeNotPresentException when a referenced type cannot be found.
- EnumConstantNotPresentException when an enum constant no longer exists.
- IncompleteAnnotationException when a required element is missing in metadata.
- AnnotationFormatError when an annotation in a class file is invalid.
- LinkageError or other class-loading errors when there are class loader or dependency issues.

Do not catch Throwable broadly and silently ignore annotations. Doing so can let a framework boot with missing configuration without anyone noticing.

An appropriate policy may be:

- Annotations required for registering routes or security policies: fail startup with a clear message.
- Optional plugin annotations: log a structured error and skip that plugin if the contract permits.
- Informational or UI hint annotations: may be ignored in certain scenarios.

Policies should be defined according to the criticality of the metadata.

## 16. Reflection Is More Than Reading Annotations

Frameworks typically read annotations and then continue analyzing related members:

~~~java
for (Method method : controllerType.getDeclaredMethods()) {
    HttpEndpoint endpoint = method.getDeclaredAnnotation(HttpEndpoint.class);
    if (endpoint == null) {
        continue;
    }

    Class<?>[] parameterTypes = method.getParameterTypes();
    Parameter[] parameters = method.getParameters();
    Type returnType = method.getGenericReturnType();

    // Build route metadata and invocation plan.
}
~~~

getDeclaredMethods can also return compiler-generated methods, such as bridge methods used to preserve dispatch with generic types or covariant return types. Frameworks registering endpoints typically need to avoid processing the same business method twice. You can check isBridge() and isSynthetic(). The registry example below adopts a simple policy of registering only directly declared methods that are neither bridge nor synthetic; frameworks needing metadata from interfaces or superclasses must resolve overridden and bridge methods before filtering them out. Do not filter mechanically if the framework contract requires keeping metadata at those levels.

One analysis pass may involve:

1. Finding managed classes.
2. Listing methods and fields.
3. Reading annotations.
4. Reading parameter types, return types, and generic types.
5. Checking modifiers and visibility.
6. Determining how to instantiate the class.
7. Building a method invocation plan.
8. Storing normalized metadata for later use.

Costs usually come from the entire process of discovery, class loading, metadata construction, and invocation—not just a single getAnnotation call.

## 17. Classpath Scanning Can Be Expensive

A framework may need to find all classes bearing an annotation such as @Component. A straightforward way is walking every entry on the classpath, finding .class files, and attempting to load and check annotations.

Scanning the entire classpath can be time-consuming because:

- There are many JARs and class directories.
- Many classes are unrelated.
- Reading metadata from archives and the filesystem creates I/O.
- Loading classes triggers resolving dependent types.
- Some classes cannot load if dependencies are missing or environments are special.
- Repeated scanning across modules duplicates work.

Not every class file needs to be loaded to inspect annotations. Some frameworks use bytecode metadata readers or build-time generated indexes to avoid mass class loading.

### Limiting Scan Scope

Instead of scanning every package, you can:

- Require explicit root packages.
- Scan only declared modules/plugins.
- Use service providers or explicit registries.
- Generate an index at build time.
- Analyze only classes belonging to a known set of artifacts.

An explicit scan scope makes startup time predictable and reduces accidentally discovering classes outside the application.

## 18. Class Loading and Initialization Are Different

Class.forName has an overload allowing control over initialization:

~~~java
Class<?> type = Class.forName(
    "com.example.CheckoutService",
    false,
    classLoader
);
~~~

Passing false instructs loading the class without initializing it in the Class.forName sense. This avoids running static initializers merely to inspect metadata.

If the default Class.forName(name) is used, the class can be initialized. Static initializers might perform I/O, open connections, or cause side effects; do not trigger them merely to scan annotations.

Reading annotations may still cause the runtime to load annotation types or resolve referenced types when accessing values. Therefore, metadata scanning should not be viewed as completely free of class-loading impact.

## 19. What Costs Does Reflection Invocation Have?

Direct method call:

~~~java
service.process(order);
~~~

Call via reflection:

~~~java
Method method = serviceType.getDeclaredMethod("process", Order.class);
Object result = method.invoke(service, order);
~~~

Method.invoke involves extra work:

- Access permission checks.
- Parameter count and type checks.
- Packing parameters via Object array/varargs.
- Boxing or unboxing primitive types when needed.
- Returning the result as Object.
- Wrapping exceptions thrown by the target method in InvocationTargetException.

These steps can make reflection invocation costlier than direct calls in certain scenarios. However, the gap depends on the JDK, JIT, call site, method shape, usage pattern, and workload.

Do not assume reflection is always hundreds of times slower or always a bottleneck. If reflection runs only once at startup to build a route table, its cost is usually small relative to overall benefits. If invoking via reflection millions of times inside a hot loop, measure and evaluate alternatives.

## 20. Separating Metadata Discovery from Invocation

An effective design is parsing annotations once and producing normalized metadata:

~~~java
record RouteMetadata(
    String httpMethod,
    String path,
    Method method,
    Class<?>[] parameterTypes
) {
}
~~~

Discovery phase:

~~~java
RouteMetadata inspect(Method method) {
    HttpEndpoint endpoint = method.getDeclaredAnnotation(HttpEndpoint.class);
    if (endpoint == null) {
        return null;
    }

    return new RouteMetadata(
        endpoint.method(),
        endpoint.path(),
        method,
        method.getParameterTypes()
    );
}
~~~

Request handling uses the existing RouteMetadata instead of re-discovering annotations and scanning methods on every request.

~~~java
Object invoke(RouteMetadata route, Object controller, Object[] arguments)
        throws ReflectiveOperationException {
    return route.method().invoke(controller, arguments);
}
~~~

Here invocation still uses reflection, yet discovery and metadata parsing are not repeated. Invocation can be optimized separately if profiling proves it is a hot spot.

## 21. Caching Metadata by Class

Annotation metadata generally remains unchanged for the lifetime of a loaded Class. Therefore, frameworks can cache analysis results keyed by Class:

~~~java
final class MetadataRegistry {
    private static final ClassValue<List<RouteMetadata>> ROUTES =
        new ClassValue<>() {
            @Override
            protected List<RouteMetadata> computeValue(Class<?> type) {
                List<RouteMetadata> result = new ArrayList<>();

                for (Method method : type.getDeclaredMethods()) {
                    RouteMetadata metadata = inspect(method);
                    if (metadata != null) {
                        result.add(metadata);
                    }
                }

                return List.copyOf(result);
            }
        };

    private static RouteMetadata inspect(Method method) {
        HttpEndpoint endpoint =
            method.getDeclaredAnnotation(HttpEndpoint.class);
        if (endpoint == null || method.isBridge() || method.isSynthetic()) {
            return null;
        }

        return new RouteMetadata(
            endpoint.method(),
            endpoint.path(),
            method,
            method.getParameterTypes()
        );
    }

    static List<RouteMetadata> routesFor(Class<?> type) {
        return ROUTES.get(type);
    }
}
~~~

ClassValue binds cached values to a Class. It is typically well suited for class-level metadata in applications with isolated class loaders or plugins that can be loaded and unloaded.

The cache key should be the Class object, not merely the fully qualified class name. Two classes with the same binary name loaded by different class loaders are distinct types in the JVM; annotation types must also be identified by class identity. Caching by string name can mix up metadata from two plugins or two application versions.

computeValue should only analyze metadata and build the result, without registering listeners, opening connections, or performing side effects. In multithreaded environments accessing a class for the first time, do not rely on the assumption that computation will only be requested once; initialization should be safe under contention.

### Why Not Always Use a Static Map<Class<?>, Metadata>?

A static map holding strong references to Class objects can prevent the garbage collector from reclaiming class loaders. In hot-reload environments, application servers, or plugin systems, a global cache can pin an entire class loader and all classes it loaded.

ClassValue is designed for values associated with a class and generally avoids pinning classes via a simple global map. Even so, cached values should not register global back-references if unloading is to be supported.

If using ConcurrentHashMap, implement a lifecycle strategy, entry eviction, or partitioning per class loader. WeakHashMap does not solve every problem either if values strongly reference keys.

## 22. What Should Be Cached?

Caching can happen at multiple levels:

| Cache level | Contents | Benefit |
| --- | --- | --- |
| Annotation lookup | Annotation instance or present/absent result | Avoids repeated lookups |
| Reflection metadata | Method, Field, Constructor, Parameter | Avoids repeated listing and analysis |
| Normalized metadata | Normalized route, rule, mapping | Avoids repeated annotation interpretation |
| Invocation plan | Prepared MethodHandle or calling adapter | Reduces per-call work |
| Full registry | Map of endpoints, components, or serializers | Fast runtime lookup |

Usually it is better to cache normalized results rather than just raw annotations. For instance, a route framework needs the HTTP method, normalized path, parameter types, and binding policy; that information can be constructed once.

Do not over-cache if registries are huge or plugins change frequently. Caches need bounds and lifecycle policies.

## 23. Immutability, Thread Safety, and Invalidation

Analyzed metadata should be published as immutable whenever possible:

- Use List.copyOf or unmodifiable structures.
- Do not expose internal mutable arrays.
- Fully initialize before sharing across threads.
- Use thread-safe caching mechanisms.
- Avoid unsynchronized lazy initialization.

Annotation instances have immutable metadata semantics under Java's model, yet framework objects built from metadata must still be designed to be thread-safe.

When classes are loaded normally, annotations do not change during a class's lifecycle. However, environments supporting hot reload, plugin refresh, or class-loader replacement can introduce new class identities or require rebuilding registries.

Caches should be tied to the appropriate class loader or application context. When a plugin stops, release registries, listeners, executors, and references holding the class loader if the framework manages plugin lifecycles.

## 24. MethodHandle as an Option for Prepared Invocation

MethodHandle provides a way to invoke methods or other operations with well-defined type signatures. A handle can be created from a Method:

~~~java
Method method = OrderService.class.getDeclaredMethod("process", Order.class);

MethodHandle handle = MethodHandles.lookup().unreflect(method);
~~~

After preparing the handle, a framework can store it in invocation metadata and invoke it later:

~~~java
Object result = handle.invoke(service, order);
~~~

This is a conceptual example; actual invocation must match MethodType, access context, and exception contracts. invokeExact requires exact type signature matching at the call site; invoke can perform adaptations.

MethodHandle can be suitable when a framework needs flexible invocation while wanting a better-optimized call site or wanting to check access once upfront. It is not automatically faster than reflection across all workloads.

### Lookup and Access Permissions

MethodHandles.Lookup carries contextual access privileges. privateLookupIn can create a lookup in another class if modules and access rules permit. Do not try to bypass module boundaries arbitrarily.

Choose MethodHandle when clear type signatures, reusable invocation plans, or handle API integration are needed. If invoking a method infrequently, Method.invoke may be simpler and sufficient.

## 25. Java Module System and Member Access

With the Java Platform Module System, reflection access is governed by modules:

- Exported public APIs are accessible under normal rules.
- Unexported packages may not be accessible from other modules.
- Deep reflection into private members may require an opened package.
- trySetAccessible may return false if disallowed.
- setAccessible(true) may throw InaccessibleObjectException when blocked.

For example:

~~~java
Field field = Customer.class.getDeclaredField("email");

if (!field.trySetAccessible()) {
    throw new IllegalStateException(
        "Cannot access Customer.email; check module openness"
    );
}
~~~

Frameworks should prefer public constructors, accessors, or explicitly opened APIs. Do not ask users to open entire packages with broad JVM flags when only specific access points are needed.

When deploying a framework on Java modules, documentation must state which packages need to be exported or opened and why.

## 26. Reflection Metadata and Annotation Processing

Not all metadata needs to be read at runtime. Java provides the annotation processing API in javax.annotation.processing and the language model in javax.lang.model to process annotations at compile time.

Annotation processors can:

- Validate annotation structure and usage.
- Report errors immediately during compilation.
- Generate source code or resources.
- Create registries or indexes for runtime to read.
- Generate typed adapters instead of reflection invocation.

For example:

~~~java
@SupportedAnnotationTypes("com.example.HttpEndpoint")
@SupportedSourceVersion(SourceVersion.RELEASE_21)
public class EndpointProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {
        // Inspect annotated elements and generate metadata.
        return false;
    }
}
~~~

This is an illustrative processor skeleton; a real processor must handle TypeElement, ExecutableElement, Messager, Filer, and multiple processing rounds.

### Comparing Compile-Time and Runtime

| Criterion | Annotation processing | Runtime reflection |
| --- | --- | --- |
| Timing | At compile time | When the application runs |
| Input | Source model and annotation processor API | Loaded classes and reflection metadata |
| Structural errors | Can report right at compile time | Often discovered at startup or first use |
| Code generation | Yes | Can generate dynamic proxies/adapters, not equivalent to compile-time generation |
| Runtime scanning | Can be reduced via indexes/generated code | May require discovery and caching |
| Flexibility | Usually tied to build artifacts | Can discover plugins or new classes via runtime class loaders |
| SOURCE retention | Readable by processors | Not readable by reflection |

If the set of classes is known at build time, annotation processing can generate a registry to avoid runtime scanning. If the application needs user-installed plugins after build, runtime discovery may still be necessary.

## 27. Classpath Indexes and ServiceLoader

One way to reduce scan costs is generating an index during build. For example, an annotation processor writes the list of annotated classes to a resource:

~~~text
META-INF/example/components.idx
~~~

Runtime reads the index rather than traversing every class across all JARs. Indexes must be regenerated when artifacts change and handle duplicates across dependencies.

ServiceLoader is Java's standard mechanism for discovering service implementations via provider configuration. It does not replace all annotation scanning, yet fits well when the problem is genuinely finding plugins implementing an interface.

If only an explicit registry is needed, ServiceLoader or a configuration list can be simpler than scanning the entire classpath and inferring components from annotations.

## 28. Runtime Costs Should Be Broken Down by Stage

When evaluating performance, measure separately:

1. **Discovery:** locating relevant classes or resources.
2. **Class loading:** loading and resolving classes.
3. **Metadata parsing:** reading annotations, methods, generic types, and modifiers.
4. **Normalization:** turning metadata into internal configuration.
5. **Cache population:** building registries and publishing them safely.
6. **Lookup:** looking up metadata for a request or object.
7. **Invocation:** invoking a method or constructor.
8. **Lifecycle:** retaining, refreshing, and releasing caches when applications/plugins stop.

If startup takes a long time, optimizing per-request invocation may not help significantly. If every request scans methods, caching metadata can yield greater improvements than switching from Method.invoke to MethodHandle.

### What Costs Does Runtime Retention Have?

RUNTIME annotations must be kept in class files, and corresponding metadata may be accessed when runtime loads classes. This cost is generally not a repeated per-request overhead.

Larger costs usually come from how frameworks use metadata: scanning many classes, resolving types, creating proxies, building registries, or repeating reflection. Do not blame all startup costs solely on RetentionPolicy.RUNTIME.

## 29. Estimate and Measure Costs Instead of Guessing

A simple measurement with System.nanoTime can help with initial investigation, yet is insufficient as a reliable microbenchmark:

~~~java
long start = System.nanoTime();

for (int i = 0; i < iterations; i++) {
    method.invoke(target, argument);
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

This snippet is easily skewed by JIT warmup, dead-code elimination, allocations, GC, tiered compilation, CPU frequency, and data setup.

For Java benchmarks, use JMH:

- Includes warmup so the JIT optimizes code before measurement.
- Uses multiple measurement iterations.
- Uses forks to reduce JVM state interference across benchmarks.
- Uses Blackhole or consumes results to prevent dead-code elimination.
- Keeps representative inputs and isolates setup from the measured region.
- Measures allocations if needed.
- Runs on similar JDK, CPU, and production configurations.

### Cases Worth Comparing

A useful benchmark might compare:

- Direct method invocation.
- Method.invoke with a pre-resolved Method.
- Finding Method and invoking on every call.
- Prepared MethodHandle.
- Repeatedly reading annotations.
- Reading cached metadata.

Do not bundle full classpath scanning into an invocation benchmark if you want to isolate method call cost. Nor should you measure a single tiny operation and extrapolate whole-application performance.

## 30. Avoiding Flawed Benchmarks

Common mistakes:

- Measuring only once before the JVM warms up.
- Using loops that are too short and taking a single number.
- Resolving Method or annotation metadata inside the measured region while labeling the result as invocation cost.
- Discarding results so the JIT eliminates the work.
- Comparing two approaches with different data or parameter types.
- Ignoring boxing, array allocation, and exception costs.
- Running benchmarks concurrently with heavy background load.
- Omitting JDK version, JVM flags, and hardware details.

Benchmark results must include units, distributions or variance, configuration, and workload. A good measurement answers a specific question; it does not produce a universal ranking for every application.

## 31. Designing Annotation Registries as Startup-Only

A framework can construct its registry at startup:

~~~text
Startup
  |
  v
Discover candidate classes
  |
  v
Read runtime annotations
  |
  v
Validate combinations and access
  |
  v
Build immutable metadata
  |
  v
Publish registry
  |
  v
Request handling uses registry
~~~

Checks to perform before accepting requests:

- Do annotations have suitable retention and target?
- Are required attributes valid?
- Do two routes conflict in method/path?
- Do methods have supported visibility and signatures?
- Can constructors or dependencies be instantiated?
- Do modules allow required access?
- Are there conflicting repeatable annotations or meta-annotations?

If configuration is invalid, failing startup with a clear message is usually better than letting the first request uncover the error.

## 32. Handling Conflicts and Metadata Ordering

Reflection does not guarantee method, field, or annotation order across all APIs. Frameworks must define their own rules:

- Does method annotation take precedence over class annotation?
- Do direct annotations override meta-annotations or merge?
- If two annotations configure the same route, error or pick one?
- If multiple interceptors have ordering, which metadata supplies the order?
- If both superclass and subclass declare annotations, what are the override rules?

Do not use the array order from getDeclaredMethods or getDeclaredAnnotations as an implicit precedence mechanism. If order matters, add an explicit order attribute or define a stable sorting rule.

## 33. Annotations Do Not Replace Type Systems or Domain Models

Annotations can describe metadata, yet not every business rule should become an annotation. For example:

~~~java
@MaxAmount(1000000)
public void transfer(Money amount) {
}
~~~

This annotation can be useful for static policies. However, if limits depend on accounts, currency types, customer status, or runtime data, simple annotations cannot express the entire rule.

Distinguish between:

- Static metadata on classes or methods.
- Structural request validation.
- Invariants of domain objects.
- Context-dependent policies.
- Authorization by principal and resource.
- Runtime behavior and side effects.

Annotations can serve as input to a checking engine, but should not replace typed models or services holding business logic that depends on dynamic data.

## 34. Security and Reliability When Using Reflection

Reflection introduces dynamic access capabilities and therefore requires boundaries:

- Scan only permitted packages or modules.
- Do not automatically load arbitrary untrusted classes.
- Do not invoke arbitrary methods merely because an annotation is present.
- Verify classes implement expected interfaces or types.
- Restrict package access and module openness.
- Do not let annotations from plugins grant privileges bypassing security policy.
- Validate constructor and method signatures before serving requests.
- Do not let metadata errors leak stack traces or sensitive data.

Annotations are not security boundaries. Marking a method @AdminOnly does not prevent direct method invocation. Frameworks must enforce authorization at protected entry points and not rely on metadata as the sole protection mechanism.

## 35. Runtime Annotation Design Checklist

Before shipping a framework annotation, answer:

1. Does the annotation need to be read at runtime?
2. Should retention be SOURCE, CLASS, or RUNTIME?
3. Which targets are truly necessary?
4. Are @Inherited or @Repeatable needed?
5. Are default values stable across versions?
6. Does the framework read annotations on declarations or type uses?
7. Are meta-annotations and precedence rules clearly defined?
8. Does discovery run once at startup or repeatedly?
9. Is metadata cached by Class or class loader?
10. Can caches hold class loaders past their lifecycle?
11. Which packages must modules export or open?
12. Can an annotation processor or build-time index be used?
13. Is reflection invocation on a hot path?
14. Has performance been measured with JMH on representative workloads?
15. Are metadata errors reported early and structurally?

## 36. Putting It Together: Registering Endpoints from Annotations

Annotation declaration:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface HttpEndpoint {
    String method();
    String path();
}
~~~

Controller:

~~~java
public class OrderController {
    @HttpEndpoint(method = "GET", path = "/orders")
    public List<Order> list() {
        return List.of();
    }
}
~~~

Discovery and validation:

~~~java
List<RouteMetadata> routes = new ArrayList<>();

for (Method method : OrderController.class.getDeclaredMethods()) {
    HttpEndpoint endpoint =
        method.getDeclaredAnnotation(HttpEndpoint.class);

    if (endpoint == null) {
        continue;
    }

    if (!Modifier.isPublic(method.getModifiers())) {
        throw new IllegalStateException(
            "Endpoint method must be public: " + method.getName()
        );
    }

    if (endpoint.path().isBlank()) {
        throw new IllegalStateException(
            "Endpoint path must not be blank: " + method.getName()
        );
    }

    routes.add(new RouteMetadata(
        endpoint.method(),
        endpoint.path(),
        method,
        method.getParameterTypes()
    ));
}
~~~

After discovery, check for duplicate routes and build an immutable registry. Request handlers look up routes by HTTP method and path, bind parameters, and invoke the method. Class scanning and annotation reading do not need to repeat on every request.

In production applications, you also need to handle inherited methods, generic return types, parameter binding, exception mapping, authorization, async return types, and module access. The example above illustrates only the boundary between metadata declaration and the runtime engine.

## Conclusion

Annotations provide structured metadata; Retention determines whether metadata remains at runtime; Target restricts valid placement locations; meta-annotations such as Inherited and Repeatable alter how frameworks interpret metadata. Reflection enables reading annotations on classes, fields, methods, constructors, parameters, record components, and type uses.

Runtime cost does not reside solely in getAnnotation or Method.invoke. Classpath scanning, class loading, metadata normalization, registry construction, and invocation can all contribute. A solid design scopes discovery, validates configuration early, normalizes metadata once, caches by Class lifecycle, and optimizes invocation only when profiling proves it is needed.

If metadata is known at build time, annotation processing or pre-generated indexes can reduce runtime work. If dynamic plugins are required, reflection remains useful. Measure with appropriate benchmarks such as JMH, keep module and security boundaries explicit, and select strategies matching the application's actual lifecycle.
