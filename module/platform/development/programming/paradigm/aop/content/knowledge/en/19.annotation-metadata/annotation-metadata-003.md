# Annotating at Type, Method, or Parameter Level in AOP

## 1. Why Does Annotation Placement Matter?

In **Aspect-Oriented Programming (AOP)**, an **aspect** describes a cross-cutting concern; a **pointcut** specifies the set of selected **join points**, while **advice** performs additional behavior before, after, or around those join points. **Annotations** are a form of **declarative metadata** that often express the source author's intent instead of guessing solely from method names or packages.

For example, the same audit idea can be marked in three places:

~~~java
@AuditedType
class PaymentOperations {

    @AuditedOperation
    void transfer(@SensitiveValue String account, long amount) {
        // Money transfer logic
    }
}
~~~

This is an **illustrative snippet**, not a standalone program. The three annotations here are not yet defined; a complete Java 17 example appears later.

**The three annotation levels express three different meanings:**

1. **Type level:** describes the role, default policy, or scope for an entire class/interface/annotation type.
2. **Method level:** describes a specific operation: requiring audit, retry, timing, access control, validation, or tracing.
3. **Parameter level:** describes **a declared parameter**: sensitive data, tenant identifier, value needing validation, or a parameter used as a cache key.

Crucially, an annotation is only **metadata**. Placing `@AuditedOperation` or `@SensitiveValue` **does not automatically run advice**, does not create security checks, and does not redact sensitive data. A compiler/weaver/interceptor/metadata processor must actually understand and enforce that rule.

This lesson focuses on **general AOP**, from selecting join points via metadata to reading runtime metadata, precedence, inheritance, overrides, proxies, weaving, validation, concurrency, and testing. Java 17 is used to illustrate annotations/reflection in runnable form; pointcut expressions in explanations are **conceptual pseudocode** and do not assume all AOP languages share the same syntax.

## 2. How Annotations Differ from Comments, Naming Conventions, and Marker Interfaces

| Expression Form | Strengths | Limitations |
|---|---|---|
| Comment | Easy to explain intent | No automatic compiler/runtime semantics without a processor |
| Name like `saveAudited` | Human-readable | Ambiguous, fragile across renames and overloads |
| Marker interface | Represents a **type relationship** | Cannot naturally describe a single parameter or individual method |
| Type annotation | Clear policy on class/interface | Does not necessarily express every method; needs inheritance/override rules |
| Method annotation | Clear specific operation | Must identify which method declaration is inspected |
| Parameter annotation | Attaches metadata to exact parameter | Needs reflection/binding and a way to enforce policy |
| External configuration | Keeps source code free of extra metadata | Mapping to types/methods can drift on refactors |

A marker interface can alter type hierarchy; an annotation usually describes metadata without necessarily changing inheritance. In AOP, selecting by annotation can be cleaner than selecting by name, though **no single approach is best for all cases**.

### 2.1. Annotations Are Declarations; Advice Is Action

~~~text
Source code
   |
   +-- Annotation metadata
   |
   v
Compiler / runtime metadata
   |
   v
Pointcut matching / metadata lookup
   |
   v
Advice selected?
   |
   +-- No ---> Target executes along normal path
   |
   +-- Yes --> Before/Around/After per engine semantics
~~~

If an annotation is not retained or if the target is outside weaving scope, the marker may lead to none of the expected behavior.

## 3. Components of an Annotation Definition in Java

A custom annotation is a special type declared with `@interface`.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD, ElementType.PARAMETER})
@interface PolicyMark {
    String value();
}
~~~

This is an illustrative snippet; it can run when placed inside a valid source file with the required imports and declarations.

Components:

- **@interface:** defines the annotation type.
- **@Target:** restricts which declaration locations are permitted to carry the annotation.
- **@Retention:** specifies until which stage the annotation persists.
- **Annotation elements:** `value()`, `name()`, `enabled()`... describe the attached data.
- **Default value:** provides a fallback for an element when the annotation usage omits that value.

### 3.1. @Target Is Not AOP Type-Checking

`@Target` helps the compiler validate where the **annotation is placed**. It does not by itself state that an AOP pointcut will match those places; matching is still governed by the AOP language and join point model.

### 3.2. Annotation Elements Have Type Restrictions

In Java, annotation elements cannot arbitrarily be `Object`, `List`, or a mutable `Strategy` instance. Allowed types include primitives, `String`, `Class` literals, enums, annotation types, and one-dimensional arrays of allowed types. Annotation values must satisfy compile-time constant rules.

If a policy needs complex data structures, attach a **policy ID or enum** and resolve it to an immutable `Policy` object in a registry. Do not turn annotations into an unvalidated, ad-hoc configuration language.

## 4. Type Level: @Target(TYPE)

Type-level annotations can be placed on classes, interfaces, enums, records, or annotation types depending on `@Target` and language rules.

~~~java
@AuditedType
class InventoryService {
    void receive() { }
    void ship() { }
}
~~~

This is an illustrative snippet; `@AuditedType` is not yet defined.

An AOP interpretation might be: every operation **within types carrying `@AuditedType`** is a candidate for audit advice, unless excluded by policy. Another rule might simply record metadata so a registrar knows the class has a capability.

### 4.1. Is Type Level a Default Policy or Mandatory?

Distinguish between:

- **Default:** the type-level annotation applies to all methods unless a valid override exists.
- **Mandatory:** every method with significant effects must obey the policy; method annotations cannot turn it off.
- **Scope:** only methods with their own annotation are selected, while the type annotation specifies the group/tenant.
- **Registration:** only registers the type for a build/runtime tool to scan, without automatically selecting every method.

Semantics cannot be guessed from the name `@AuditedType`; the actual rules must be documented.

### 4.2. Type Level Is Not a Declaration on Every Method

A class having an annotation **does not make that annotation appear on the `Method` objects** of each method in Java reflection. A tool may combine method metadata with declaring/runtime type metadata to infer inherited/default policies, but that is **tool logic**, not Java cloning annotations.

## 5. Method Level: @Target(METHOD)

Method-level annotations express **a single operation** precisely.

~~~java
class PaymentService {
    @Measured
    void charge() { }

    void lookup() { }
}
~~~

This is an illustrative snippet; `@Measured` is not yet defined.

An AOP mechanism can select the execution of `charge()` without applying to `lookup()`. It is useful for policies such as:

- Tracking latency per operation.
- Auditing an important state-mutating action.
- Conditionally retrying an idempotent operation.
- Authorization at trusted entrypoints.
- Rate limiting processing.
- Transaction boundaries as required.
- Classifying event schemas for an API.

### 5.1. Method Annotations Do Not Necessarily Equal Call Join Points

An AOP language can distinguish:

- **call join point:** at the site calling a method.
- **execution join point:** when the method body executes.
- **constructor execution:** not a normal `METHOD` annotation.
- **field get/set:** not a method execution.

If the goal is **every time a method executes**, you must understand whether the pointcut selects execution or call. An annotation on a method declaration does not determine the join point kind by itself.

### 5.2. Method Annotations and Overloads

Two overloads:

~~~java
void save(String id) { }
void save(String id, boolean force) { }
~~~

can carry different annotations. Matching solely by the name `save` easily picks the wrong one. When distinguishing methods accurately, inspect the name, declaring type, parameter types, return signature, and annotations of the **exact `Method`**.

### 5.3. Getters, Bridges, and Compiler-Generated Methods

The compiler can generate **bridge methods** for generic overrides or covariant returns. When scanning via reflection and selecting join points, there is a risk of seeing bridge/synthetic methods with different metadata.

Check `Method.isBridge()` and `Method.isSynthetic()` when needed and define whether policy applies to the logical user method or generated bridge. Do not assume all runtimes/compilers propagate annotations to bridge methods using the same strategy.

## 6. Parameter Level: @Target(PARAMETER)

Parameter-level annotations attach to a **parameter declaration**:

~~~java
void transfer(
    @SensitiveValue String accountId,
    @ValidatedAmount long amount,
    @CorrelationId String traceId
) { }
~~~

This is an illustrative snippet. Annotations must be defined separately.

Use cases:

- **Redaction:** do not log the value of a sensitive parameter.
- **Validation:** check nonblank, range, or format of a parameter.
- **Context extraction:** extract a tenant ID or correlation ID from the right position.
- **Cache key selection:** specify which parameters contribute to building the key.
- **Metrics tags:** use only whitelisted fields.
- **Authorization:** which parameter represents the resource ID; still requires a trusted context.
- **Data classification:** distinguish PII/secrets from public data.

**A parameter annotation is not an annotation on the runtime value.** If a method has `@SensitiveValue String token`, the metadata belongs to the parameter's declaration, not attached onto the passed `String` object.

### 6.1. Parameter Index and Parameter Name

Reflection returns `Parameter` objects corresponding to declaration positions; indices and annotations can be inspected. **Parameter names** are not necessarily retained reliably in bytecode by default; for reflection to see source names, you generally compile with **`javac -parameters`**.

`-parameters` is not needed to read runtime-retained annotations; the two mechanisms are independent. A processor can use parameter position instead of name when identifying the corresponding value.

### 6.2. Parameter Annotations and Arrays

Java reflection can use:

~~~java
Parameter[] parameters = method.getParameters();
for (Parameter parameter : parameters) {
    // Read annotations declared on each parameter.
}
~~~

Or `getParameterAnnotations()`. However, you must ensure the right `Method` has been resolved, especially when interface methods, implementation methods, bridge methods, or proxy methods carry different metadata.

### 6.3. TYPE_USE Is Not the Same as PARAMETER

`@Target(PARAMETER)` allows marking a **parameter declaration**. `@Target(TYPE_USE)` allows annotations at a **type usage location**, such as on a generic type argument or a type use position within a declaration.

~~~java
void handle(@SensitiveValue String token) { }
List<@NonNullType String> ids;
~~~

These are illustrative snippets; annotation types must be defined with matching targets. The `@NonNullType` annotation on the generic type argument requires `TYPE_USE`, not just `PARAMETER`.

With type-use annotations, reading metadata may require **`AnnotatedType`/`AnnotatedParameterizedType`** instead of just `Method.getParameterAnnotations()`. AOP languages do not necessarily support all type-use annotations as pointcut conditions.

## 7. Retention: SOURCE, CLASS, RUNTIME

Java `@Retention` has three main values:

| Retention | Present in Source? | Present in Class File? | Directly Visible to Runtime Reflection? |
|---|---|---|---|
| **SOURCE** | Yes | Usually not stored | No |
| **CLASS** | Yes | Yes, as class-file annotations | Usually not via core reflection API |
| **RUNTIME** | Yes | Yes | Yes, within supported reflection scope |

Key points to understand:

- **SOURCE** fits source analyzers, annotation processors, or compiler checks.
- **CLASS** fits binary tooling or weavers reading class files without needing runtime reflection visibility.
- **RUNTIME** is required if using Java runtime reflection to read annotations via `getAnnotation`/`getAnnotationsByType`.

### 7.1. Not Every AOP Approach Needs RUNTIME

A **compile-time weaver** can read metadata from source/class files to weave advice and produce final bytecode, without requiring runtime reflection to see the annotation. Conversely, a **runtime reflection-based interceptor** typically requires `RUNTIME` retention if it reads annotations through core reflection.

Thus choose retention according to **when and by which tool metadata is read**, rather than a blanket rule "AOP always needs RUNTIME."

### 7.2. Default @Retention

If `@Retention` is omitted, a Java annotation type defaults to **CLASS retention**. Do not assume a handwritten annotation will be readable with `getAnnotation` at runtime.

### 7.3. Do Not Confuse RUNTIME with Runtime Behavior

`@Retention(RUNTIME)` only retains metadata; it does not make an annotation call advice or policies by itself. Without a consumer processing it, the annotation has no effect.

## 8. @Inherited Supports Only a Narrow Kind of Inheritance

**@Inherited** is a meta-annotation supported by Java reflection for **class-level annotation inheritance** under defined conditions.

Example:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Category { String value(); }

@Category("base")
class BaseTask { }

class DerivedTask extends BaseTask { }
~~~

This is an illustrative example, requiring imports.

When looking up `Category` on `DerivedTask.class`, an appropriate reflection query can see `Category` inherited from the superclass even though `DerivedTask` does not declare it directly.

However, there are three limitations:

1. **Does not automatically inherit annotations from an interface** to an implementing class under Java `@Inherited` rules.
2. **Does not apply to method annotations** just because a subclass overrides a method.
3. **Does not apply to parameter annotations** of a method overriding another method.

An annotation type having `@Inherited` while also allowing `TYPE`/`METHOD`/`PARAMETER` **does not make method/parameter annotations automatically inherited**.

### 8.1. Metadata Inheritance Differs from Behavior Inheritance

Java inheritance can allow a subclass to use an inherited method body. If the subclass does not override the method, reflection looking up the method via an appropriate API may return the inherited `Method` object carrying the superclass's annotation. But if the subclass **overrides the method without annotating it**, the annotation on the overriding declaration is not automatically propagated from the base method.

These two cases differ:

~~~text
Child does not override -> calls inherited Base.execute method.
Child overrides without annotation -> Child.execute is a new declaration.
~~~

### 8.2. Why Is This Dangerous for AOP?

If a security rule only checks direct annotations on the concrete override, it may miss security annotations on the base declaration. Yet if it always falls back to the base, it may enforce an old policy that the subclass intended to change.

There is no universal default rule; **metadata merging rules across a hierarchy must be defined, tested, and governed**. For mandatory enforcement, avoid inferring "missing annotation means allow."

## 9. @Repeatable: Multiple Rules at the Same Location

If a method needs multiple independent labels:

~~~java
@Rule("audit")
@Rule("timed")
void transfer() { }
~~~

The `Rule` annotation must declare **`@Repeatable(Container.class)`** and an appropriate container annotation.

In Java, when needing to retrieve **all repeated annotations**, use:

~~~java
Rule[] rules = method.getAnnotationsByType(Rule.class);
~~~

instead of calling only `getAnnotation(Rule.class)` and assuming it returns everything.

### 9.1. The Container Annotation Is Not Just a Syntax Detail

The compiler represents repeated annotations using a container when necessary. The container needs compatible target/retention; if class-level inheritance of repeated annotations is desired, pay attention to `@Inherited` on both the repeatable type and container per Java rules.

### 9.2. Precedence When Multiple Rules Exist

A method with `@Rule("audit") @Rule("timed")` does not predefine advice ordering. There may be multiple independent aspects, or a consumer aggregating rules and applying a strategy. Advice order must come from explicit AOP semantics/precedence, not by treating annotation declaration order as a contract if the tool does not guarantee it.

## 10. Runnable Java 17 Example: TYPE, METHOD, PARAMETER, @Inherited, and @Repeatable

This example includes:

- A `@Rule` annotation usable on `TYPE`, `METHOD`, and `PARAMETER`.
- `@Retention(RUNTIME)` so reflection sees it.
- `@Inherited` to verify **class-level inheritance**.
- `@Repeatable(Rules.class)` to attach two rules to one method.
- An annotated interface whose implementing class does not auto-inherit it.
- An annotated base method; the `Child` override does not auto-inherit it.
- `Base` parameter annotations do not automatically appear on the `Child` override.
- Compiler flag **`-parameters`** to print source parameter names.

**This is a reflection demo; it does not automatically weave AOP advice.** The output identifies the metadata an AOP integration may need to read before enforcing policies.

Create the file **AnnotationScopeDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedElement;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.util.Arrays;
import java.util.stream.Collectors;

public class AnnotationScopeDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD, ElementType.PARAMETER})
    @Inherited
    @Repeatable(Rules.class)
    @interface Rule {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD, ElementType.PARAMETER})
    @Inherited
    @interface Rules {
        Rule[] value();
    }

    @Rule("type:parent")
    static class Parent {
        @Rule("method:audit")
        @Rule("method:timed")
        public String execute(@Rule("param:redact") String secret,
                              @Rule("param:positive") int count) {
            return "parent:" + count;
        }
    }

    static class Child extends Parent {
        @Override
        public String execute(String secret, int count) {
            return "child:" + count;
        }
    }

    @Rule("type:interface")
    interface Contract {}

    static class ContractImpl implements Contract {}

    static String labels(AnnotatedElement element) {
        return Arrays.stream(element.getAnnotationsByType(Rule.class))
                .map(Rule::value)
                .collect(Collectors.joining(", ", "[", "]"));
    }

    static String parameterNames(Method method) {
        return Arrays.stream(method.getParameters())
                .map(Parameter::getName)
                .collect(Collectors.joining(","));
    }

    public static void main(String[] args) throws Exception {
        Method parentMethod = Parent.class.getDeclaredMethod(
                "execute", String.class, int.class);
        Method childMethod = Child.class.getDeclaredMethod(
                "execute", String.class, int.class);
        System.out.println("Parent.type=" + labels(Parent.class));
        System.out.println("Child.type=" + labels(Child.class));
        System.out.println("Child.declared=" + Arrays.toString(
                Child.class.getDeclaredAnnotationsByType(Rule.class)));
        System.out.println("ContractImpl.type=" + labels(ContractImpl.class));
        System.out.println("Parent.method=" + labels(parentMethod));
        System.out.println("Child.method=" + labels(childMethod));
        System.out.println("Parent.param0=" + labels(parentMethod.getParameters()[0]));
        System.out.println("Parent.param1=" + labels(parentMethod.getParameters()[1]));
        System.out.println("Child.param0=" + labels(childMethod.getParameters()[0]));
        System.out.println("Parent.parameterNames=" + parameterNames(parentMethod));
        System.out.println("Child.execute=" + new Child().execute("hidden", 2));
    }
}
~~~

Compile and run on JDK 17:

~~~bash
javac --release 17 -parameters AnnotationScopeDemo.java
java AnnotationScopeDemo
~~~

**Verified exact stdout:**

~~~text
Parent.type=[type:parent]
Child.type=[type:parent]
Child.declared=[]
ContractImpl.type=[]
Parent.method=[method:audit, method:timed]
Child.method=[]
Parent.param0=[param:redact]
Parent.param1=[param:positive]
Child.param0=[]
Parent.parameterNames=secret,count
Child.execute=child:2
~~~

### 10.1. Why Does Child.type Have `type:parent`?

Both `Rule` and `Rules` carry `@Inherited`. `Parent` has `@Rule("type:parent")`, `Child` extends `Parent`, so querying `getAnnotationsByType` on **`Child.class`** sees the inherited annotation under the demo's conditions.

### 10.2. Why Is Child.declared Empty?

`getDeclaredAnnotationsByType` only reads annotations **directly declared** on `Child`, excluding inherited annotations. Because `Child` is not separately annotated, the result is `[]`.

### 10.3. Why Is ContractImpl.type Empty?

The `Contract` interface has `@Rule("type:interface")`, but `@Inherited` does not propagate type annotations from an **interface** to a class implementing it. An AOP consumer wanting annotations from interfaces must **actively traverse interfaces** and have a conflict resolution policy.

### 10.4. Why Does Parent.method Have Two Rules?

`Parent.execute` carries two `@Rule` annotations and the annotation is repeatable, so `getAnnotationsByType` returns both per reflection semantics.

### 10.5. Why Is Child.method Empty?

`Child` overrides `execute` without declaring `@Rule` on the overriding method. Java reflection does not automatically copy method annotations from `Parent.execute` to `Child.execute`. Similarly, the annotation on parameter 0 does not automatically appear on the parameter declaration of `Child.execute`.

### 10.6. Why Does Parent.parameterNames Have `secret,count`?

The demo is compiled with **`-parameters`**, allowing reflection to see source parameter names in the class file. Without this flag, names can be `arg0`/`arg1`; parameter annotation metadata is still retained by `@Retention(RUNTIME)`, independently of parameter names.

### 10.7. Why Is Child.execute `child:2`?

This is simply the result of Java overriding and method invocation. The `@Rule` annotation on `Parent.method` does not make `Child`'s code automatically call logging, audit, or validation. An AOP engine must be configured to act.

## 11. How to Use Annotations as Pointcuts

An AOP design might have conceptual conditions:

~~~text
Candidate executions within types marked @AuditedType
    AND/OR
Executions of methods marked @AuditedOperation
    AND/OR
Method execution whose parameter declaration carries @SensitiveValue
~~~

**This is pseudocode**, not universal pointcut syntax.

### 11.1. Selecting by Type

If an aspect cares about all public operations in types carrying `@Observed`, a type-based pointcut can define the general scope. However, it must clarify whether annotations are read from:

- Declaring type of the method.
- Runtime receiver class.
- Parent superclass.
- Interface declaration.
- Proxy/generated subclass.
- A prebuilt metadata index.

These choices **are not identical** when inheritance/overrides/proxies exist.

### 11.2. Selecting by Method

A method-annotation pointcut can mark a specific execution. If the annotation is on an **interface method** and the implementation method is unannotated, the matcher must know whether it reads the interface declaration or the concrete implementation.

A proxy-based interception model might see the **interface `Method` object**; an execution weaver might select the **concrete implementation method**. Do not claim an annotation on an interface always matches implementation execution across all engines.

### 11.3. Selecting by Parameter

Not every AOP engine has a built-in pointcut primitive for "method whose second parameter has `@SensitiveValue`." If not directly supported, you can:

1. Select a sufficiently narrow set of method executions.
2. Resolve metadata on the **exact `Method` declaration**.
3. Read annotations on each `Parameter` by index.
4. Match against invocation arguments per contract.
5. Apply policy determining which arguments may be observed/logged/validated.
6. Execute advice behavior within the proper lifecycle.

Varargs, bridge methods, overloaded methods, and proxy interface signatures must be handled if the system uses them.

## 12. Combining Three Annotation Levels into One Effective Policy

In real designs, a method can receive policies from type, method, and parameter simultaneously.

Example:

~~~text
Type:    @Audit(enabled=true, mode=SUMMARY)
Method:  @Audit(mode=FULL)
Param 0: @Sensitive
Param 1: @PublicField
~~~

Desired behavior:

- Type defines default audit.
- Method can override mode according to rules.
- Parameter annotations restrict **which fields are allowed to be recorded**.

A **metadata merging order** can be:

~~~text
Global mandatory constraints
        |
        v
Type-level defaults
        |
        v
Method-level specialization
        |
        v
Parameter-level data classification
        |
        v
Effective policy validated
        |
        v
Advice execution
~~~

This is **an architectural choice**, not the default annotation inheritance rule of Java or all AOP languages.

### 12.1. Must Distinguish Allowed Overrides from Mandatory Invariants

For example, a type `@AuditRequired` may require every operation to be audited. A method-level `@NoAudit` must not be allowed to disable a mandatory requirement just because it is "at a more specific level."

Conversely, a type `@ObserveDefault` can be overridden by a method `@IgnoreMetric`. Clearly model **non-overridable mandatory policies** vs **overridable default policies**.

### 12.2. Do Not Use Implicit Policy Merging

When two interfaces declare the same method with different annotations, an implementation can receive two conflicting policies if the matcher traverses both. There must be a conflict rule: fail the build, choose published precedence, or merge via a deterministic operation. Do not let reflection iteration order decide access control.

### 12.3. Data Classification Is a Bound on Observation

If a parameter is `@Sensitive`, a method-level annotation requesting "log full arguments" must not arbitrarily write raw secrets. Redaction/PII constraints can be higher-priority rules, not options easily overridden.

## 13. Important Reflection APIs

| API | Purpose |
|---|---|
| `Class.getAnnotation(X.class)` | Finds annotation type per Java reflection inherited semantics |
| `Class.getDeclaredAnnotation(X.class)` | Only directly declared annotations |
| `AnnotatedElement.getAnnotationsByType(X.class)` | Retrieves repeatable annotations, including associated semantics |
| `AnnotatedElement.getDeclaredAnnotationsByType(X.class)` | Retrieves directly declared repeatable annotations |
| `Method.getParameters()` | Retrieves `Parameter` objects |
| `Method.getParameterAnnotations()` | Retrieves annotation arrays for each parameter position |
| `Parameter.getAnnotation(X.class)` | Annotation on a parameter declaration |
| `Parameter.getName()` | Parameter name if metadata was stored |
| `Method.isBridge()` | Identifies compiler bridge methods |
| `Method.isSynthetic()` | Identifies synthetic methods |
| `Class.getDeclaredMethods()` | Methods declared directly on the class |
| `Class.getMethods()` | Public methods by contract including inherited methods |

### 13.1. Annotation Scanning Needs Controlled Caching

If AOP calls run very frequently, looking up reflection metadata on every invocation can cost CPU and allocations. You can resolve an **immutable policy descriptor** per logical method and cache it.

However, the cache key must account for:

- Declaring class/method signature.
- Class loader identity.
- Proxy/target mapping.
- Bridge/synthetic method resolution.
- Policy/config version.
- Reload/instrumentation lifecycle.

Do not cache by method name alone since overloads differ. Do not use an unbounded global strong-reference cache that keeps every plugin `ClassLoader` alive forever.

### 13.2. When Metadata Changes at Runtime?

Java annotations on class definitions are generally not a mutable map to toggle arbitrarily. If runtime policy changes are needed, use a **versioned immutable policy registry** keyed by annotation IDs or operation IDs instead of faking metadata mutation.

## 14. Interface and Implementation: Pinpointing the Right Annotation Location

Suppose:

~~~java
interface Repository {
    @Traced
    void store(String key);
}

final class RepositoryImpl implements Repository {
    @Override
    public void store(String key) { }
}
~~~

These are illustrative snippets; `@Traced` is not defined.

An interface-based proxy can intercept through the `Repository.store` `Method`, while the implementation class method lacks `@Traced`. A direct execution matcher may look at `RepositoryImpl.store` and find no direct annotation.

**Same operation, different metadata sources.** The design must specify a choice:

1. Annotations placed on the interface form the contract and are actively traversed by the resolver.
2. Annotations must be placed on the implementation for the execution pointcut to match.
3. Both are supported, with explicit merge rules.
4. A build-time validation layer ensures interface and implementation stay consistent.

Do not claim every runtime automatically copies annotations from interface to implementation.

## 15. Inheritance and Overrides: Special Cases

If `Parent.method` has an annotation and `Child` does not override it, a call to the inherited method can use the `Parent` declaration, so metadata on `Parent.method` remains the metadata of the executing method.

If `Child` overrides without an annotation, metadata on `Child`'s declaration differs from `Parent`'s. Any resolver reading only the concrete method will see empty metadata.

If `Child` overrides with a different annotation, decide:

- Does the `Child` annotation completely replace the `Parent` policy?
- Merge the two policies?
- Does `Parent` carry a mandatory invariant?
- Is `Child` allowed to opt out?
- If overriding generics generates a bridge, which `Method` object is the logical declaration?

For security policies, default behavior when an annotation is missing must be chosen deliberately and usually cannot be "allow" if the operation requires enforcement.

## 16. Parameter Annotations and Redaction in Logging Advice

Suppose an operation:

~~~java
void authenticate(
    @SensitiveValue String password,
    @PublicField String clientVersion
) { }
~~~

This is an illustrative snippet.

An argument-logging advice must not call:

~~~text
log("args=" + Arrays.toString(args))
~~~

because it can expose `password`.

Solution:

1. Resolve correct method metadata.
2. Build an argument classification policy using **parameter indices**.
3. For parameters marked sensitive, replace the value with a fixed placeholder.
4. Serialize only fields authorized to be logged, within size/time limits.
5. Do not let logger failures hide business exceptions unintentionally.
6. Do not print raw `Throwable` messages/stack traces containing secrets if policy forbids it.

### 16.1. Fail-Closed for Sensitive Data

If method metadata is inaccessible, parameter names are absent, or the resolver picked the wrong `Method`, logging that may handle sensitive data should generally **omit logging arguments** rather than log all of them. This is a conservative choice that must be documented in the policy.

### 16.2. Parameter Annotations Do Not Automatically Validate Values

Attaching `@PositiveAmount` to a parameter does not make the Java compiler or JVM reject `-5` by default. A validator/advice must contain checking logic and decide to throw an exception at the proper boundary.

### 16.3. Do Not Trust Metadata Alone for Security

A `@TenantId` annotation on a parameter only identifies **which parameter is called the tenant ID**; it does not prove the tenant value sent by the caller is authorized for the actor. Authorization must rely on authenticated context and resource state.

## 17. Annotations and Authority to Apply Advice

Annotations should be viewed as **a selection criterion**, not an absolute source of authority.

For example, a method needs authorization, yet a developer forgets to add `@RequiresPermission`. If protection relies solely on this annotation, the method can be called without a check.

Ways to reduce risk:

- Enforce mandatory security checks at a trusted boundary.
- Run build-time checks for operations that must be annotated.
- Test positive and negative pointcut coverage.
- Use deny-by-default for operation classes lacking policies.
- Separate optional audit/telemetry from mandatory authorization.
- Use static annotations as a clear descriptive layer, not as a replacement for a threat model.

### 17.1. Annotations Can Be Misplaced

`@RequiresPermission` on a private helper is not equivalent to placing it on the API entrypoint if the interceptor only observes public interface calls. Weaver/proxy scope must be verified.

### 17.2. Self-Invocation and Direct Target Access

In some proxy-based mechanisms, a call from one method to another **on the target itself** or via a direct target reference may not pass through the proxy. The annotation still sits on the method, yet advice does not run. Binary weaving at execution join points may behave differently.

Do not use an annotation as proof that behavior is always enforced when bypass paths exist.

## 18. Annotation Inheritance Does Not Resolve Aspect Precedence

Suppose a type annotation requires tracing, a method annotation requires a transaction, and a parameter annotation requires redaction. That metadata does not automatically determine:

~~~text
Tracing(Transaction(Business))
~~~

versus:

~~~text
Transaction(Tracing(Business))
~~~

Outer/inner advice order depends on the engine's precedence rules and configuration. When transaction commit throws, outer tracing sees the commit failure; inner tracing has already finished before commit.

An annotation can carry a `priority` field, but **policy priority** and **execution precedence** only align if the engine is designed to apply that field.

### 18.1. Multiple Annotations on a Method

`@Audit` + `@Retry` + `@Timed` do not specify ordering by themselves. Tests are needed for:

- Number of business proceeds.
- Number of audit events.
- Start/stop timing points.
- Original exceptions and cleanup errors.
- Transaction boundaries.
- Cases where policies only match certain operations.

Do not assume annotations operate independently; nested advice can alter observed outcomes.

## 19. Retry Annotations Require Idempotency Control

Putting `@Retryable` on a method does not make the method safe to execute multiple times. If the method produces side effects (sending email, charging money, publishing a message), a failure may occur **after the side effect has already completed**.

Retry policies must consider:

- Which exceptions are retryable.
- Maximum attempts.
- Backoff/jitter.
- Deadline/cancellation.
- Idempotency keys.
- Transaction per attempt.
- External side-effect compensation.
- Interaction with logging/audit advice.

Do not treat an annotation as a promise that "the method can be safely re-run harmlessly" if the business logic has not verified that.

## 20. Async, Threads, and Context Propagation

A method annotation may sit on a method returning `CompletableFuture` or an asynchronous handle.

~~~text
@Timed
CompletionStage<Result> fetchAsync(...)
~~~

An after-returning advice on the method may run immediately after the method returns the handle, **before the real task completes**. If policy requires measuring actual completion, the completion boundary must be instrumented.

Parameter-level annotations like `@CorrelationId` can indicate which parameter carries the correlation ID, but **they do not automatically propagate `ThreadLocal` across Executor workers**.

You need to:

- Capture valid immutable context.
- Perform explicit propagation across tasks/RPCs when permitted.
- Restore worker thread context in `finally`.
- Not retain thread-bound resources beyond their proper lifetime.
- Define when to log success/failure/cancellation.
- Check whether retried tasks share a logical correlation while having distinct attempt IDs.

## 21. Combining Annotations with Runtime Configuration

An annotation like `@Policy("PAYMENT_AUDIT")` can hold just a policy ID. A runtime registry maps the ID to an immutable policy snapshot.

Benefits:

- Source expresses intent.
- Detailed policies change via validated configuration.
- No code recompile needed whenever a threshold changes.
- Can attach versions for auditing.
- Keeps metadata small and type-safe rather than an annotation with dozens of flags.

Risks:

- Annotation points to a nonexistent policy ID.
- Runtime registry fails or policy reloads mid-invocation.
- Two nodes have different versions.
- Callers might attempt to select an invalid policy ID if APIs allow overrides.
- Build-time metadata did not validate the mapping.

An invocation should capture **one consistent policy snapshot** if before/after/failure need the same rule version. For mandatory security/audit, missing-policy behavior must be defined and tested.

## 22. Annotation Processing vs Runtime AOP

There are two different stages:

### 22.1. Build-Time Validation/Processing

An annotation processor or compiler tool can:

- Detect methods missing mandatory annotations.
- Check that `@SensitiveValue` is only placed on valid parameters.
- Generate a metadata index.
- Check whether an annotation ID is configured.
- Report errors when annotations conflict.
- Catch some errors before deployment.

However, a processor that only runs at build time **does not implicitly intercept every method at runtime**.

### 22.2. Weaving or Runtime Interception

An AOP weaver/interceptor uses metadata to select join points and execute advice. It can operate at compile time, post-compile, load time, or via a proxy/runtime mechanism, depending on technology.

A program with an annotation processor but without appropriate weaving/interception **does not run AOP advice automatically**.

## 23. Cost of Annotation-Based Matching

Costs can arise in:

- Scanning type/method/parameter metadata at startup.
- Reflection resolution and class loader lookup.
- Resolving implementation `Method` from interface `Method`.
- Caching policy descriptors.
- Runtime checks with dynamic context.
- Advice body: logging, metrics, serialization, remote policy.
- Allocation and GC of event/context objects.

### 23.1. Static Matching Can Reduce Overhead

A compile-time weaver can decide many join points from metadata early and only weave matching locations. A runtime proxy can inspect metadata and cache it to reduce reflection work.

Do not claim all annotation-based AOP performs reflection scans on every call or is always zero-cost.

### 23.2. Caches Need Exact Keys

A method signature includes name and parameter types; caching only by method name mixes two overloads together. With interface/implementation mismatches, the key may need to resolve logical operation identity across both the concrete class and the invoked method.

ClassLoader-scoped caches can cause memory retention if holding `Class`/`Method` references with unbounded strong references. Lifecycle or weak-reference policies are needed when supporting plugins/reloads.

### 23.3. Measure with Real Workloads

When optimizing, distinguish metadata lookup cost from advice body cost. Do not benchmark a logger using `System.out` and blame all latency on annotation reflection. You can benchmark with JMH and inspect p95/p99 via profiling.

## 24. Annotation Testing Matrix by Placement

| Scenario | What to Verify |
|---|---|
| Annotation on class | Type-level selection is accurate |
| Annotation on interface | Does the resolver support interface policies |
| Unannotated subclass | `@Inherited` applies class annotation per rules |
| Subclass overrides method | Method annotation is not auto-inherited |
| Overridden parameter | Parameter annotation is not auto-copied |
| Method overload | Exact declaration is matched |
| Generic bridge/synthetic method | Selects logical method per policy |
| Repeatable annotations | `getAnnotationsByType` returns all rules |
| `@Retention(SOURCE)` annotation | Invisible to runtime reflection |
| `@Retention(CLASS)` annotation | Not visible by default to core reflection |
| `@Retention(RUNTIME)` annotation | Visible to reflection when queried properly |
| Parameter names without `-parameters` | Resolver still relies on valid indices |
| `@Target(TYPE_USE)` | Read via `AnnotatedType` if required |
| Proxy interface vs target method | Metadata resolution is accurate |
| Direct target/self-invocation | Does not bypass enforcement unexpectedly |
| Type + method policy | Precedence/merge is verified |
| Parameter redaction | Does not log raw secrets |
| Missing mandatory policy | Fails closed per contract |
| Async handle return | Does not confuse scheduling with task completion |
| Multiple aspects | Advice precedence is accurate |
| Repeatable conflict | Resolver errors or merges per rule |
| Negative target | Unannotated methods are not mismatched |
| Class loader changes | Reflection/cache does not confuse types |
| Policy reload | Single invocation sees consistent version |

### 24.1. Testing Negative Paths

Testing that an `@AuditedOperation` emits an event is not enough. You must test methods that **should not** emit events, or must not evade enforcement, to prevent overly broad or narrow pointcuts.

### 24.2. Fault Injection

Deliberately inject errors inside the target, before proceed, after proceed, in logging sinks, in policy lookup, and in context cleanup. Verify the original exception is preserved, resource context is restored, and sensitive arguments are never exposed on any path.

## 25. Common Mistakes

**Mistake 1 — Annotations execute logic on their own.** No, a consumer/weaver is needed.

**Mistake 2 — `@Target(TYPE)` means every `Method` is automatically annotated.** No; class metadata differs from method metadata.

**Mistake 3 — `@Retention(RUNTIME)` guarantees advice runs.** It only guarantees metadata is runtime-accessible via the proper API.

**Mistake 4 — Default annotation retention is RUNTIME.** Java's default is `CLASS`.

**Mistake 5 — `@Inherited` propagates interface annotations to implementations.** Not under Java reflection rules.

**Mistake 6 — `@Inherited` propagates method annotations across overrides.** No.

**Mistake 7 — `@Inherited` propagates parameter annotations across overrides.** No.

**Mistake 8 — Placing `@SensitiveValue` on a parameter automatically masks logged data.** It is only metadata; redaction advice is needed.

**Mistake 9 — `PARAMETER` and `TYPE_USE` are identical.** No; type-use annotations have separate metadata APIs.

**Mistake 10 — `getAnnotation` always returns all repeated annotations.** Use `getAnnotationsByType` when needing all of them.

**Mistake 11 — `-parameters` is required for reflection to read parameter annotations.** No, it mainly concerns source parameter names.

**Mistake 12 — Annotations on interface methods always appear on concrete overrides.** Not by default.

**Mistake 13 — An `@Audited` class means the transaction committed.** No; distinguish boundaries and outcomes.

**Mistake 14 — An `@Retryable` method proves idempotency.** No.

**Mistake 15 — A method name is a sufficient cache key.** Overloads and class loaders can collide on names.

**Mistake 16 — Proxy and target share the same `Method` object/type metadata.** They can differ.

**Mistake 17 — Runtime parameter annotations follow the argument object.** They belong to the parameter declaration, not the object.

**Mistake 18 — Multiple annotation order determines advice precedence.** Not unless the language/tool states so.

**Mistake 19 — Policy from annotations is always trusted for authorization.** It does not replace authenticated actor/resource checks.

**Mistake 20 — Reflection scans on every call are negligible.** They can be costly on hot paths; measure and cache sensibly.

**Mistake 21 — Changing config updates annotations on already-loaded classes.** No.

**Mistake 22 — No annotation always means allow.** This is dangerous for mandatory enforcement.

## 26. Process for Designing an Annotation-Driven Aspect

1. **Identify the concern:** audit, trace, metrics, validation, security, or retry.
2. **Choose placement:** `TYPE` for group/default, `METHOD` for operation, `PARAMETER` for field-specific policy.
3. **Declare `@Target` accurately**, without expanding it arbitrarily.
4. **Choose `@Retention` appropriately** for compile-time weavers, class-file scanners, or runtime reflection.
5. **Decide whether `@Inherited`/`@Repeatable`** are genuinely needed.
6. **Define metadata semantics** instead of merely naming annotations.
7. **Define merging policies** for type/method/parameter and policy precedence.
8. **Distinguish mandatory from overridable**, especially security and redaction.
9. **Define matching points**: call/execution, interface/concrete implementation, overload/bridge.
10. **Define how arguments are passed** by exact indices and data classification.
11. **Design exception/finally/async semantics** of the advice.
12. **Build a cached metadata resolver** with proper keys and lifecycle.
13. **Validate policy IDs and configurations** at the build/deploy boundary.
14. **Write positive and negative tests** for inheritance/override/interface/proxy.
15. **Check privacy/security** across success, errors, and logs.
16. **Measure performance** if advice lies on a hot path.
17. **Document engine limitations** so users do not mistakenly think annotations perform magic.

## 27. Review Questions with Answers

**Question 1.** Why does an annotation on a class not mean an annotation on each `Method`?

**Answer:** Class and method metadata are declared on different elements; tools may merge them per policy, but Java does not copy them automatically.

**Question 2.** Does `@Target(PARAMETER)` force a validator to run before the method?

**Answer:** No; it only restricts where the annotation may be placed.

**Question 3.** What retention does runtime reflection generally need to read custom annotations?

**Answer:** `RUNTIME`.

**Question 4.** Does a compile-time weaver necessarily need `RUNTIME` retention?

**Answer:** No; it can use source/class-file metadata depending on the tool.

**Question 5.** What is the default for a Java annotation omitting `@Retention`?

**Answer:** `CLASS`.

**Question 6.** Does `@Inherited` apply to overriding methods?

**Answer:** No, per Java annotation inheritance semantics.

**Question 7.** `Child` extends `Parent`, which has an `@Inherited` type annotation; does `getDeclaredAnnotationsByType` on `Child` return the inherited value?

**Answer:** No; it only considers directly declared annotations.

**Question 8.** Does a class implementing an annotated interface auto-inherit the type annotation from the interface?

**Answer:** Not under `@Inherited`; supporting it requires traversing interfaces or a custom mechanism.

**Question 9.** Why use `getAnnotationsByType` for repeatable annotations?

**Answer:** To retrieve all annotation instances rather than a single representation.

**Question 10.** Without compiling with `-parameters`, are runtime parameter annotations lost?

**Answer:** Not due to that flag; the flag affects parameter names, whereas retention controls annotation visibility.

**Question 11.** Does a parameter annotation sit on the `String` object passed to the method?

**Answer:** No, it sits on the parameter declaration.

**Question 12.** How does `TYPE_USE` differ from `PARAMETER`?

**Answer:** `TYPE_USE` marks a type usage location; `PARAMETER` marks a parameter's declaration.

**Question 13.** Is an annotation on an interface method guaranteed to match concrete execution?

**Answer:** Not automatically; it depends on the method metadata resolver and engine.

**Question 14.** Why not cache metadata by method name alone?

**Answer:** Overloads, declaring types, and `ClassLoader`s can differ.

**Question 15.** Is `@SensitiveValue` enough to prevent secrets from leaking in logs?

**Answer:** No; logging advice must actively redact and handle errors/diagnostics properly.

**Question 16.** Can an `@Retryable` method be safely re-run after external side effects?

**Answer:** Only if the retry policy and idempotency/compensation truly guarantee it, not because of the annotation.

**Question 17.** Type `@AuditRequired` and method `@DisableAudit` conflict; is there an automatic rule?

**Answer:** There is no universal rule; the design must specify mandatory policies and conflict resolution.

**Question 18.** When a method returns `CompletableFuture`, has after-returning proved task success?

**Answer:** Not yet; async completion must be observed if that is the outcome to measure.

## 28. Summary Diagram

~~~text
                   SOURCE DECLARATIONS
                            |
           +----------------+-----------------+
           |                |                 |
           v                v                 v
       @TypeRule        @MethodRule        @ParamRule
       class/type       operation         parameter
           |                |                 |
           +----------------+-----------------+
                            |
                            v
               Compiler / class file
                            |
                    Retention / Target
                            |
                            v
              Annotation metadata resolver
              - inheritance/interface rules
              - override/bridge/proxy mapping
              - repeatable annotations
              - parameter index classification
                            |
                            v
                    Effective policy
                   validated and safe
                            |
                            v
              Pointcut + AOP advice engine
                 before / around / after
                            |
                            v
                Result / exception / audit
                 cleanup / async completion
~~~

**Conclusion:** Annotating metadata at the **type, method, and parameter levels** helps AOP describe cross-cutting concerns accurately and purposefully. However, these three placements have distinct semantics: type-level usually represents scope/defaults, method-level selects an operation, and parameter-level classifies each argument declaration. Understanding `@Target`, `@Retention`, `@Inherited`, `@Repeatable`, reflection, and differences across interfaces/overrides/proxies is essential before writing pointcuts. Annotations do not enforce policies on their own; **real weavers/interceptors**, accurate metadata resolution, test coverage, redaction, and exception semantics determine system correctness.

## References

- [Java Language Specification SE 17 — Annotations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html#jls-9.6): annotation declarations, meta-annotations, and rules.
- [Java SE 17 — ElementType](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/ElementType.html): TYPE/METHOD/PARAMETER/TYPE_USE.
- [Java SE 17 — Retention](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Retention.html): retention semantics.
- [Java SE 17 — Inherited](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Inherited.html): class annotation inheritance.
- [Java SE 17 — Repeatable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Repeatable.html): repeatable annotations.
- [Java SE 17 — AnnotatedElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): `getAnnotationsByType` and declared variants.
- [Java SE 17 — Parameter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Parameter.html): parameter metadata.
- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): pointcuts/advice, type/method annotation matching in an AOP language.
