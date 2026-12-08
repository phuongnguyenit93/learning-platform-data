# Metadata Retention Scope and Readability in AOP

> **Objective:** Understand the lifecycle of metadata, especially Java annotations, from source code through compilation, class files, class loading, to runtime; distinguish **retention scope** from **target placement** and **accessibility (visibility/reading mechanism)**; understand why an annotation can exist in a class file yet not be returned by Java Reflection; and understand its impact on annotation-based pointcuts, advice, weaving, proxies, inheritance, repeatable annotations, type-use, generic signatures, parameter names, and class loaders. This article presents general basic and advanced Aspect-Oriented Programming (AOP) knowledge without assuming a specific weaver or framework. Two standalone Java 17 programs are included for hands-on practice.

## 1. Practical Problem: The Annotation Exists, Yet Advice Cannot Read It

Suppose a developer marks a method:

~~~java
@MarkedForAudit
public void transfer() {
    // business logic
}
~~~

An annotation-based join-point selector may need to know whether this method has `MarkedForAudit`. However, simply seeing the annotation in source code **is not enough** to conclude it will be found via Reflection at runtime.

Ask three separate questions:

1. **Where is the annotation allowed to be placed?** On a type, method, field, parameter, constructor, type-use, or another location?
2. **Until which stage is the annotation retained?** Source only, class file, or runtime?
3. **Who reads the annotation, through what mechanism, and at what time?** Compiler/annotation processor, class-file parser/weaver, Java Reflection, or a prebuilt index?

The same annotation may suit a compile-time mechanism yet fail for an advice that relies solely on runtime Reflection. This is the root cause of many "pointcut did not match" or "metadata disappeared" issues.

## 2. What Is Metadata in the Context of AOP?

**Metadata** is data describing the program or execution activity, rather than the business result itself. Common categories:

- **Type metadata:** class/interface, generic signature, modifiers, superclass, and interfaces.
- **Member metadata:** methods, constructors, fields, names, parameters, return type, throws declarations.
- **Annotation metadata:** annotation type, element values, defaults, retention, targets, repeatable/inherited rules.
- **Source-related metadata:** debug line numbers, source filename, and certain compiler-retained information.
- **Runtime join point context:** target object, current arguments, return value, exception, call-site identity, or control-flow context if supported by the mechanism.

Do not equate **static metadata about program code** with **the dynamic context of a single execution**. An `@Audit` annotation on a method is a reusable description across many calls; the `requestId` of a single call is runtime data belonging to an execution/request scope.

An aspect can combine both: using static metadata to decide whether to intercept, then using dynamic context when the advice actually executes.

## 3. General Lifecycle of Metadata

~~~text
Java source
   |
   | parser / compiler / annotation processing
   v
Compiled class files
   |
   | binary analysis / weaving / transformation
   v
Class loading + linking
   |
   | Java Reflection or runtime metadata APIs
   v
Runtime interception / advice
~~~

Each layer has its own dataset. **Not all information from source is retained in bytecode**, and not all data present in bytecode is exposed by Reflection.

A compile-time weaver can access source or the compiler model. A class-file weaver can read attributes from binaries. An interceptor running after classes are loaded typically relies on information provided by the runtime or a dedicated index.

Thus, when an annotation-based aspect fails to select the right method, the first question should be **"which mechanism is reading metadata at which stage?"** instead of assuming the annotation was written incorrectly.

## 4. Three RetentionPolicy Levels in Java

Java has three annotation retention policies defined by `java.lang.annotation.RetentionPolicy`:

| RetentionPolicy | Main Meaning | Readable by Standard Runtime Reflection? |
|---|---|---|
| **SOURCE** | Discarded by compiler; does not exist as a runtime annotation in the class file | No |
| **CLASS** | Written into the class file, but JVM is not required to retain it for Java Reflection access | Not through standard Reflection annotation APIs |
| **RUNTIME** | Retained in the class file and exposed by the JVM for querying via appropriate Reflection | Yes, if querying the exact element and semantics |

Technical note: retention is not a pointcut "priority level." It decides **how far the annotation survives**; the AOP mechanism still must pick the right lookup location and join point kind.

### 4.1. RetentionPolicy.SOURCE

`SOURCE` annotations are useful for compile-time checking, code generation, annotation processor diagnostics, or source analysis tools.

Once the compiler strips this annotation from ordinary class files, a runtime advice using `Method.getAnnotation` will not find it.

This does not mean `SOURCE` annotations are "useless for AOP": a compile-time transformation/analysis with access to source or an appropriate compiler representation can still process them. However, to intercept at runtime afterward, you must rely on the **generated/transformed output**, rather than expecting Reflection to see `SOURCE` annotations.

### 4.2. RetentionPolicy.CLASS

`CLASS` annotations are recorded in class files, typically inside annotation attributes not exposed to runtime Reflection.

A class-file reader or weaver capable of reading binary metadata can use `CLASS` annotations to decide transformations prior to execution. However, Java Reflection such as `getAnnotation` or `isAnnotationPresent` does not return this annotation in the ordinary way.

This is a critical distinction: **existing in `.class` does not equal existing in Reflection results**.

### 4.3. RetentionPolicy.RUNTIME

`RUNTIME` annotations are recorded in class files and can be provided via the corresponding Reflection APIs, such as:

- `Class.getAnnotation`.
- `Method.getDeclaredAnnotation`.
- `Field.getAnnotations`.
- `Constructor.getAnnotation`.
- `Parameter.getAnnotation`.
- `AnnotatedType.getAnnotation` when metadata is attached to a corresponding type-use.

However, `RUNTIME` does not mean every method on every object returns the annotation. You must still pick **the right `AnnotatedElement`, the right reflection object, the right inheritance/repeatability rules, and the right class loader**.

## 5. What Is the Default When `@Retention` Is Omitted?

If an annotation type **does not declare `@Retention`**, Java applies the default retention **`CLASS`**.

Illustrative example:

~~~java
@interface InternalMarker {}
~~~

This is not equivalent to `RUNTIME`. If an AOP library relies only on runtime reflection, forgetting `@Retention(RetentionPolicy.RUNTIME)` is a very common reason annotation pointcuts fail to recognize markers.

Specify retention explicitly when designing annotations intended for runtime advice, rather than depending on an unsuitable default.

## 6. `@Retention` Itself Is Also Metadata

An annotation type declared as:

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface Audited {}
~~~

`@Retention` itself is a **meta-annotation**, meaning an annotation attached to the declaration of another annotation type.

You can query the description of the annotation type if that meta-annotation is appropriately present. However, doing so does not replace checking the annotation on a **specific method**.

Distinguish between:

- `Audited.class`: the annotation type.
- `Audited.class.getAnnotation(Retention.class)`: the retention metadata of the annotation type.
- `Method.getAnnotation(Audited.class)`: an annotation instance declared on the method, if present and readable at runtime.

Two different operations answer two different questions.

## 7. `@Target` Is Not `@Retention`

**`@Target`** specifies which locations an annotation type may be used on according to permitted `ElementType` values. Example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.TYPE, ElementType.METHOD})
@interface BoundaryMarker {}
~~~

**`@Retention`** determines retention duration; **`@Target`** determines valid placement. An annotation with `@Target(METHOD)` and `@Retention(SOURCE)` is still invisible to runtime Reflection.

Conversely, `@Retention(RUNTIME)` and `@Target(PARAMETER)` do not mean `Class.getAnnotation` will see it: the annotation is attached to a **parameter declaration**, so the corresponding `Parameter` must be queried.

### 7.1. Common ElementTypes

| ElementType | Location | Typical Runtime Lookup When Retention Is RUNTIME |
|---|---|---|
| `TYPE` | Class, interface, enum, or eligible annotation type declaration | `Class` |
| `METHOD` | Method declaration | `Method` |
| `CONSTRUCTOR` | Constructor declaration | `Constructor` |
| `FIELD` | Field declaration | `Field` |
| `PARAMETER` | Formal parameter declaration | `Parameter` |
| `ANNOTATION_TYPE` | Annotation type declaration | `Class` of the annotation type |
| `TYPE_PARAMETER` | Type parameter declaration | `TypeVariable` with annotation APIs |
| `TYPE_USE` | Type usage position, e.g., return type, generic argument | `AnnotatedType` and variants |

Do not retrieve the same annotation simply because it sits "near" a method in source. **Syntactic position and the corresponding Reflection API matter greatly.**

## 8. `TYPE_USE` Means Something Different from `METHOD`

Example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface NonNullType {}

class Example {
    public @NonNullType String display() {
        return "ok";
    }
}
~~~

This is only an illustrative snippet, not a standalone Java file.

`NonNullType` is attached to the **return type use**, not necessarily as an annotation of the method declaration. Reading via `Method.getAnnotations` may not see it; check `Method.getAnnotatedReturnType` and read the annotation on `AnnotatedType`.

If an annotation is declared for both `METHOD` and `TYPE_USE`, check its placement in source and the appropriate reading APIs. You cannot infer a method-level pointcut match from every type-use annotation placed near a signature.

## 9. Java 17 Example 1 — SOURCE, CLASS, RUNTIME, and `@Inherited`

This program places three annotations with different retentions on the same class and method. It also uses an `@Inherited` annotation on a parent class to prove:

1. Reflection can only read `RuntimeTag` among the three retention types on a class/method.
2. `@Inherited` works for **class-level annotation inheritance** per Java rules.
3. An overriding method in a subclass **does not automatically inherit the annotation declaration of the parent method**.

This is plain Java Reflection to observe metadata. It does not simulate a full AOP engine.

Save the file **RetentionVisibilityDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

public class RetentionVisibilityDemo {
    @Retention(RetentionPolicy.SOURCE)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @interface SourceTag {}

    @Retention(RetentionPolicy.CLASS)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @interface ClassTag {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @interface RuntimeTag {
        String value();
    }

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface InheritedPolicy {
        String value();
    }

    @SourceTag
    @ClassTag
    @RuntimeTag("sample")
    static class Sample {
        @SourceTag
        @ClassTag
        @RuntimeTag("work")
        public void work() {}
    }

    @InheritedPolicy("from-parent")
    static class Parent {
        @RuntimeTag("parent-method")
        public void action() {}
    }

    static class Child extends Parent {
        @Override
        public void action() {}
    }

    public static void main(String[] args) throws Exception {
        Class<Sample> type = Sample.class;
        Method work = type.getDeclaredMethod("work");

        System.out.println("[type] source="
                + type.isAnnotationPresent(SourceTag.class));
        System.out.println("[type] class="
                + type.isAnnotationPresent(ClassTag.class));
        System.out.println("[type] runtime="
                + type.getAnnotation(RuntimeTag.class).value());

        System.out.println("[method] source="
                + work.isAnnotationPresent(SourceTag.class));
        System.out.println("[method] class="
                + work.isAnnotationPresent(ClassTag.class));
        System.out.println("[method] runtime="
                + work.getAnnotation(RuntimeTag.class).value());

        System.out.println("[child] inherited="
                + Child.class.getAnnotation(
                        InheritedPolicy.class).value());
        System.out.println("[child] declared="
                + (Child.class.getDeclaredAnnotation(
                        InheritedPolicy.class) != null));

        Method overridden =
                Child.class.getDeclaredMethod("action");
        System.out.println("[override] runtime="
                + overridden.isAnnotationPresent(RuntimeTag.class));

        Method parentMethod =
                Parent.class.getDeclaredMethod("action");
        System.out.println("[parent-method] runtime="
                + parentMethod.getAnnotation(
                        RuntimeTag.class).value());
    }
}
~~~

Compile and run:

~~~bash
javac RetentionVisibilityDemo.java
java RetentionVisibilityDemo
~~~

**Deterministic stdout:**

~~~text
[type] source=false
[type] class=false
[type] runtime=sample
[method] source=false
[method] class=false
[method] runtime=work
[child] inherited=from-parent
[child] declared=false
[override] runtime=false
[parent-method] runtime=parent-method
~~~

### 9.1. Why Do Both SOURCE and CLASS Return False?

`isAnnotationPresent` uses runtime Reflection for the queried annotation type. `SOURCE` is not retained in the class file; `CLASS` may remain in the class file, yet is not a runtime-visible annotation via this API.

Both returning false here **does not mean** a compiler or binary transformer cannot read `ClassTag` when using the right tool at the corresponding stage.

### 9.2. Why Is `RuntimeTag` Readable?

`RuntimeTag` has `RUNTIME` retention, is attached to the right class/method, and is queried on the exact `AnnotatedElement`. `getAnnotation` returns the annotation instance, allowing its element value to be read.

The result reflects the **actual declaration location**, not an automatic pointcut match.

### 9.3. `@Inherited` Does Not Copy Annotations Down to Subclasses

`Child` does not directly declare `InheritedPolicy`, yet `Class.getAnnotation` can see the annotation per `@Inherited` semantics for annotation types in a class hierarchy.

`getDeclaredAnnotation` only inspects **direct declarations** on `Child`, so it returns `null` and `declared` is `false`.

Do not infer that `Child`'s class file actually has a copy of the annotation placed in its declaration. This is a lookup rule supported by the runtime.

### 9.4. Overriding Methods Do Not Auto-Inherit Method Annotations

`Child.action` overrides `Parent.action` without declaring `RuntimeTag`. Reflection on the **`Child` declared `Method`** does not see `RuntimeTag`.

`Parent.action` still has its own annotation. If a pointcut or adapter wants to treat the annotation on the original method as applying to overrides, it must **define and implement a corresponding resolution strategy**. `@Inherited` does not provide that semantics for methods.

### 9.5. Why Does This Example Not Prove Runtime Weaving?

Reflection shows metadata is readable by the JDK. An AOP engine still needs **the ability to intercept the appropriate join point** and apply its own matching rules. `RUNTIME` retention facilitates reflection-based matching, but does not automatically make a method an advisable join point in every engine.

## 10. What Can `CLASS` Retention Look Like in a Class File?

A Java class file contains attributes used to represent annotations. In practice, binary inspection tools like `javap -v` can help observe these metadata groups:

- **`RuntimeVisibleAnnotations`:** holds annotation declarations with runtime visibility.
- **`RuntimeInvisibleAnnotations`:** holds certain annotation declarations kept in the class file that are not runtime-visible.
- Corresponding attribute variants for parameter annotations and type annotations.

Attribute names are at the JVM class-file format level; this does not mean Reflection has a general API to read all `RuntimeInvisibleAnnotations`.

### 10.1. How to Inspect Binaries Yourself

After compiling Example 1, you can use a JDK tool such as:

~~~bash
javap -v RetentionVisibilityDemo
~~~

To inspect a nested class, pass the binary class name or appropriate `.class` file, for example in a shell supporting quotes:

~~~bash
javap -v 'RetentionVisibilityDemo$Sample.class'
~~~

This is an exploratory step; no fixed stdout is given because `javap -v` output is lengthy and varies by compiler/JDK build.

What to look for is that `RuntimeTag` has runtime-visible metadata, `ClassTag` can appear as runtime-invisible in the class file, and `SourceTag` has no corresponding annotation declaration entry in the class file.

## 11. At Which Stage Do Annotation Processors Read Metadata?

Java annotation processing operates during compilation, using the elements/types model provided by the compiler through the annotation processing APIs.

A processor can receive information about annotations in the source/compilation model, including `SOURCE`-retained annotations, if present at the appropriate processing round.

However, the processor does not make runtime Reflection see `SOURCE` annotations. If runtime behavior is needed, a processor can **generate code, metadata indexes, or supporting structures** for runtime use, within the designed build pipeline.

### 11.1. Do Not Confuse Annotation Processors with Runtime Advice

An annotation processor does not run every time a method is invoked. It generally runs during compilation, whereas advice is behavior at runtime join points (or transformed code).

These are two separate layers:

~~~text
Compile-time:
  annotation discovery -> validation / code generation

Runtime:
  selected join point -> advice executes
~~~

If the build does not run the processor, generated code/indexes may be missing even if the annotation type has the right retention. Check the **build configuration** too.

## 12. Class-File Weaving Can Use Data That Reflection Cannot See

A binary weaver reading bytecode before runtime can rely on `CLASS`-retained annotations, because the compiler writes them into the class file.

However, conditions apply:

1. The class is actually within the scope scanned by the weaver.
2. The tool supports reading the corresponding annotation attribute.
3. The binary still retains that annotation after prior compilers/optimizers/transformers.
4. The annotation is placed on the right element.
5. The weaver's matching rule genuinely allows selection by that metadata.
6. Weaving is applied before the class is needed under the corresponding model.

Therefore, do not claim all engines only do runtime reflection. Nor should you claim **every engine can read `CLASS` annotations**. The mechanism is the deciding factor.

## 13. `RUNTIME` Retention Does Not Guarantee Every Annotation Is Seen

Common reasons `getAnnotation` returns `null` even when the annotation type has `RUNTIME`:

- Querying the wrong `Class` instead of `Method`.
- Querying the `Method` declaration instead of the return `AnnotatedType`.
- Querying an interface method when the annotation is on the implementation method, or vice versa.
- A child method overrides without carrying the parent method's declared annotation.
- Using `getDeclaredAnnotation` when wanting to view an `@Inherited` class-level annotation.
- Repeatable annotations packed by the compiler into a container.
- Annotation placed only on another bridge/synthetic method.
- The `Class` object comes from an incompatible class loader.
- Same annotation name but different class identity.
- The AOP tool does not support the join point even though reflection reads the metadata.

**Diagnose retention, placement, reading API, and interception mechanism together.**

## 14. `@Inherited` Has Narrow Scope

`@Inherited` is a meta-annotation affecting lookup of an annotation type across a **class hierarchy** according to `Class` annotation API rules.

It does not imply:

- Overriding method annotations are automatically inherited.
- Superclass field annotations automatically become declared annotations on subclass fields.
- Annotations from interfaces are inherited by `Class.getAnnotation` in all cases.
- Type-use annotations are automatically transferred from a parent type-use position to a child.
- Annotations are copied into the subclass bytecode.

If an annotation-based pointcut needs to recognize interface metadata when the target implementation lacks a direct annotation, a **dedicated lookup rule** (or documented tool feature) is required rather than blindly relying on `@Inherited`.

## 15. Annotations on Interfaces vs Implementations

Consider the pattern:

~~~text
interface Repository:
   @Audited
   find()

class SqlRepository implements Repository:
   find()   // no annotation written here
~~~

Reflection on the `Method` object of `Repository.find` can see the annotation; Reflection on the `SqlRepository.find` method declaration does not automatically see the same annotation.

An interceptor may receive a `Method` representing the interface or the implementation depending on the proxy/call path. If an adapter reads annotations directly from whichever `Method` the runtime supplies without considering the `Method` source, behavior may change when the interception mechanism changes.

### 15.1. Design a Clear Lookup Strategy

Conceptual options:

1. **Exact declaration only:** only annotations on the `Method` under inspection.
2. **Implementation-first:** prefer concrete implementation, then check interface.
3. **Interface-first:** take the interface contract first, with separate override rules for implementation.
4. **Hierarchy walk:** traverse superclasses/interfaces via a defined algorithm.
5. **Explicit conflict:** report an error when two sources provide conflicting values.

No single strategy fits every domain. However, **precedence must be documented**, avoiding accidental "annotation changes with proxy type."

## 16. `getAnnotation` and `getDeclaredAnnotation` Differ

On `Class`:

- `getDeclaredAnnotation` selects annotations **directly declared** on that class.
- `getAnnotation` can consider inherited semantics for annotation types marked `@Inherited`.

On `Method`, `Field`, or `Parameter`, do not assume the same class-style inheritance mechanism. Declared annotations on a child method and a parent method are distinct declarations.

Additionally, there are **`getAnnotationsByType`** and **`getDeclaredAnnotationsByType`**, important for repeatable annotations. Using an API that returns a single annotation when the annotation is repeatable may yield results that omit data.

## 17. Repeatable Annotations Have Containers

Java supports declaring repeatable annotations with `@Repeatable`. When multiple annotations of the same type appear on a declaration, the compiler may represent them via a **container annotation**.

Conceptual example:

~~~text
@Rule("audit")
@Rule("trace")
void execute()
~~~

A call to `getAnnotation(Rule.class)` is not the right API to query **all** `Rule`s when they are wrapped in a container.

Use `getAnnotationsByType(Rule.class)` or `getDeclaredAnnotationsByType` depending on inheritance/declaration needs. When reading binaries, understand how containers are compiled and the corresponding retention/target constraints.

## 18. Java 17 Example 2 — Repeatable, Parameter, and Type-Use

This program demonstrates:

1. Two `@Rule` annotations read using `getAnnotationsByType`.
2. The `@Rules` container is visible on the `Method`.
3. Parameter annotations have their own API.
4. A type-use annotation on the return type is read via `getAnnotatedReturnType`.
5. Parameter name metadata is only stable when compiled with `-parameters` in this example.

Save the file **MetadataTraversalDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.util.Arrays;
import java.util.stream.Collectors;

public class MetadataTraversalDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @Repeatable(Rules.class)
    @interface Rule {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Rules {
        Rule[] value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface Argument {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface NonEmpty {}

    static class Api {
        @Rule("audit")
        @Rule("trace")
        public @NonEmpty String convert(
                @Argument("input") String input) {
            return input;
        }
    }

    public static void main(String[] args) throws Exception {
        Method method = Api.class.getDeclaredMethod(
                "convert", String.class);

        Rule[] rules = method.getAnnotationsByType(Rule.class);
        String joined = Arrays.stream(rules)
                .map(Rule::value)
                .collect(Collectors.joining(","));

        System.out.println("[method] rule-count="
                + rules.length);
        System.out.println("[method] rules=" + joined);
        System.out.println("[method] has-container="
                + (method.getAnnotation(Rules.class) != null));
        System.out.println("[method] direct-rule="
                + (method.getAnnotation(Rule.class) != null));

        Parameter parameter = method.getParameters()[0];
        System.out.println("[param] annotation="
                + parameter.getAnnotation(Argument.class).value());
        System.out.println("[param] name=" + parameter.getName());
        System.out.println("[param] name-present="
                + parameter.isNamePresent());

        boolean returnMarked =
                method.getAnnotatedReturnType()
                        .isAnnotationPresent(NonEmpty.class);
        System.out.println("[return-type] non-empty="
                + returnMarked);
        System.out.println("[method] has-type-use-as-declaration="
                + method.isAnnotationPresent(NonEmpty.class));
    }
}
~~~

Compile and run **with the exact `-parameters` flag**:

~~~bash
javac -parameters MetadataTraversalDemo.java
java MetadataTraversalDemo
~~~

**Deterministic stdout using JDK 17 and the command above:**

~~~text
[method] rule-count=2
[method] rules=audit,trace
[method] has-container=true
[method] direct-rule=false
[param] annotation=input
[param] name=input
[param] name-present=true
[return-type] non-empty=true
[method] has-type-use-as-declaration=false
~~~

### 18.1. Why Is `getAnnotation(Rule.class)` False?

Two `Rule` annotations declared on the method are represented under a `Rules` container per repeatable annotation rules. `getAnnotation(Rule.class)` does not "unwrap every container and return one of the two `Rule`s."

`getAnnotationsByType` handles directly/indirectly present annotations under Java semantics. The result includes both `Rule`s, preserving appropriate order.

### 18.2. Why Does the Container Exist?

`@Repeatable(Rules.class)` points to the container annotation type. When two `Rule`s are present, the `Method` carries the `Rules` container annotation holding two elements.

If an AOP adapter only reads `getDeclaredAnnotations` without unwrapping repeatable containers, it may fail to recognize each individual `Rule`. Choosing the appropriate reading API is a metadata lookup responsibility.

### 18.3. Why Is the Parameter Annotation Not Directly on the `Method`?

`@Argument` is attached to the formal parameter. To retrieve it, use `getParameters()[0]` and then `getAnnotation(Argument.class)`.

Do not use a method annotation lookup to infer whether a parameter is marked. A parameter-targeted annotation-based pointcut needs to know parameter-index mappings and which parameter kinds the model supports.

### 18.4. Why Does `@NonEmpty` Not Appear as a Method Declaration Annotation?

`NonEmpty` has `@Target(TYPE_USE)`. In the example it is placed on the **`String` return type use**, so `method.getAnnotatedReturnType` sees it, whereas `method.isAnnotationPresent` sees no `METHOD`-level declaration annotation.

This is the difference between **metadata about the method** and **metadata about a type inside the method's signature**.

### 18.5. Why Must `-parameters` Be Used?

Java class files can retain method parameter name metadata via the `-parameters` compiler option. Without it, Reflection can provide synthesized names like `arg0` and `isNamePresent()` returns `false`.

Parameter annotations do not themselves require `-parameters` to be read; they are two separate metadata layers. The `-g` flag adding debug information also does not directly fulfill the `Parameter.getName()` `-parameters` contract.

## 19. Difference Between Annotation Elements and Annotation Instances

An annotation type can declare elements:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface LogRule {
    String category() default "general";
    int level() default 1;
}
~~~

This is an illustrative Java snippet.

**Element values** can come from user-specified values or defaults on the annotation type. When Reflection returns an annotation instance, calling element methods like `category()` reads the effective value per runtime semantics.

This matters when building caches:

- Caching only the annotation type name can lose element values.
- Cache keys should include the specific declaration site if methods carry different values.
- Changing a default value across annotation type versions can make new results differ from old values.
- If the class file and annotation type are out of sync in version, runtime annotation parsing can fail.

Do not automatically assume two methods sharing the same annotation type have the exact same processing policy.

## 20. Metadata Can Exist Yet No Longer Be Accessible Properly

A `RUNTIME`-retained annotation in `.class` may still not be found by tooling because:

1. The tool selected the wrong method.
2. The class was loaded from a different build.
3. The runtime is using a different class loader.
4. A weaver/proxy only observes the interface method.
5. The annotation was placed on a generic bridge counterpart.
6. The annotation name was checked as a `String` rather than class identity.
7. A binary optimizer/transformer did not retain metadata as expected.
8. The annotation lookup API does not support the repeatable/type-use case in question.
9. The tool selected the wrong join point kind.
10. Annotation queries ran after metadata was snapshotted under engine-specific rules.

Separate a **pure JDK Reflection check** from an **actual AOP pointcut selection test** to pinpoint which layer failed.

## 21. A Reflected `Method` Object Is Not Necessarily the Implementation Method

In some interface-based proxy mechanisms, an interceptor may receive a `Method` from the interface. With class-level weaving or direct reflection on the target, it may receive a `Method` on the concrete class.

If `@Audit` is placed on the implementation while the queried `Method` belongs to an unannotated interface, `isAnnotationPresent` can return `false`.

A lookup strategy may have to resolve the concrete method by:

- Name.
- Actual parameter types or descriptor.
- Declaring type and runtime target type.
- Visibility/override rules.
- Bridge/synthetic method handling.
- Interface hierarchy policy.

Do not look up solely by method name, because **overloads** can share a name while having different annotations.

## 22. Annotations on Superclass Methods and Overrides

Case:

~~~text
Base.process() has @Logged
Child.process() overrides with no annotation
~~~

Java does not copy `@Logged` down to `Child.process`. An AOP policy may want to inherit annotation semantics from `Base`, but that is a **system-defined selection rule**.

Clarify:

- Does the annotation on `Base` remain effective on overrides?
- Does an annotation on `Child` override or add to it?
- If `Base`/Interface have conflicting annotations, which wins?
- If `Child` does not override and inherits the method, which reflected `Method` is queried?
- If the class has bridge methods, which logical method should normalization target?

An unclear rule can cause adding an override to silently drop auditing without anyone noticing.

## 23. Bridge and Synthetic Methods in Java Generics

The Java compiler can generate **bridge methods** to preserve polymorphism after type erasure. They are real runtime methods in bytecode and can show up in Reflection.

If an AOP tool observes method execution, a call may pass through a bridge before reaching the implementation method depending on bytecode and dispatch. They should not automatically be counted as two separate business operations if policy intends one logical invocation.

When looking up annotations:

- `Method.isBridge()` helps distinguish bridge methods.
- `Method.isSynthetic()` indicates a compiler-synthesized method in certain cases.
- Generic signature and erased descriptor differ.
- Annotations may reside on the logical declaration or be handled by the compiler under specific rules.

Do not assume every compiler copies all annotations identically onto bridge methods, especially across compiler versions. Use a clear lookup strategy and test against real compiled classes.

## 24. `TYPE_PARAMETER` and `TYPE_USE` Annotations in Generic APIs

An annotation can attach to a type variable declaration or generic type usage site, for example:

~~~text
class Container<@BoundTag T> { ... }
List<@NonNullType String> values
~~~

This is a conceptual description; annotation definitions and type bounds must be valid accordingly to compile.

Reflection uses different APIs: `TypeVariable` can serve as an `AnnotatedElement` for `TYPE_PARAMETER` annotations; `AnnotatedParameterizedType` and `AnnotatedType` variants provide info on `TYPE_USE` annotations on type arguments.

A method-level pointcut reading only `Method.getAnnotation` may miss annotations on **type parameters or nested type-uses**. That does not mean every AOP engine must support them as join-point selection criteria; that is a separate capability.

## 25. Parameter Annotations and Parameter Names Are Two Metadata Layers

For example, a method with two parameters:

~~~text
update(@Sensitive String token, int retries)
~~~

The `@Sensitive` annotation can be stored as a parameter annotation given suitable retention. The parameter names `token` and `retries` may **be absent** in Reflection if the compiler did not emit `MethodParameters` as required.

That means:

- You can know **parameter 0** is marked `Sensitive`.
- Yet you might not be able to read the name `token`.
- An argument-redacting advice should prefer **confirmed position/annotation metadata**, not rely wholly on parameter names when names are unavailable.
- If a source-reading index uses names while runtime lacks them, mappings must be built consistently.

In security code, never skip redaction just because `Parameter.getName()` returns `arg0`.

## 26. Reflection Does Not Automatically Provide All Source Information

The compiler can write source filenames and line numbers into debug attributes; some data is stripped when optimizing or compiling with different flags.

Standard Reflection does not directly provide full line numbers or pointcut origins like an AST. Other bytecode tools or runtime diagnostics can use class-file attributes to show line/file info, though details can be missing or inaccurate on generated code.

Especially with lambdas, synthetic methods, and transformed bytecode, do not treat "source line = unique join point identity" when defining AOP policies.

## 27. Class Loaders and Annotation Type Identity

In the JVM, a type's runtime identity depends on its **binary name and defining class loader**. Two annotation classes with the same name loaded by different class loaders are not necessarily the same type.

When using:

~~~java
element.getAnnotation(Audited.class)
~~~

`Audited.class` is a **specific `Class` object**. If the annotation in target metadata is resolved via another loader and type identity is incompatible, lookup may not behave as expected.

Complex contexts such as plugin containers, isolated modules, or dynamic loading need testing on the actual class loader topology; do not conclude castability/queryability just from printed annotation names.

## 28. Module Boundaries and Access Constraints

Java modules and visibility can affect how Reflection code accesses declarations and invokes members. **Reading annotation metadata** and **accessing/calling a private method** are two distinct operations with separate constraints.

An AOP runtime may have bytecode instrumentation privileges different from a Reflection library running from another module.

Do not treat `@Retention(RUNTIME)` as permission to bypass module accessibility, security policies, or class loader boundaries. Interception scope must be verified independently of metadata visibility.

## 29. Annotations Are Not Execution Directives

Placing `@Timed` on a method does not measure time by itself. Placing `@Audit` does not emit audit events by itself. Annotations are only metadata; some component must understand and enforce the policy:

~~~text
Annotation declaration
    |
    +-- compiler/processor recognizes it
    |
    +-- weaver uses it as selection/transform rule
    |
    +-- runtime interceptor queries it
    |
    +-- application code reads it explicitly
~~~

Without an appropriate consumer, an annotation may simply be documentation or a marker.

A successful Java Reflection query also does not prove a method is automatically intercepted; join point selection and advice invocation must cover the actual runtime path.

## 30. Annotation-Based Pointcuts Must Define "Where Is the Annotation?"

A rule like "intercept `@Audited` methods" is ambiguous unless it states:

- Is the annotation placed on the method **declaration** or the class?
- If the annotation is on an interface method, does the implementation count?
- If on an overridden parent method, does it count?
- If repeatable, are all rules read?
- If the annotation is a meta-annotation on another annotation, is it considered?
- If the method has a bridge or synthetic counterpart, which method is chosen?
- Is the runtime target type checked or only the declared type?
- If the annotation is on a return type-use, does it match?

A good annotation-driven pointcut has **clear lookup semantics**, rather than relying on a generic `@Audited` name and hoping every framework interprets it alike.

## 31. Meta-Annotations Are Not Automatically Direct Annotations

Example:

~~~text
@AuditStereotype
@interface CriticalAction {}

@CriticalAction
void transfer()
~~~

If `AuditStereotype` is attached to the **`CriticalAction` annotation type**, then `transfer` directly has `@CriticalAction`, not `@AuditStereotype` on the method itself.

A tool may support **meta-annotation search**, by reading the annotation types of annotations directly on the method and continuing to inspect their metadata. However, that is a **separate traversal feature**, not the default behavior of `Method.getAnnotation(AuditStereotype.class)`.

Depth limits, cycle/duplicate handling, and precedence are needed if building custom traversal logic. Annotation types also carry standard meta-annotations; system-level metadata should not all be treated as business metadata.

## 32. Caching Metadata: Correctness Before Performance

Static metadata is often used repeatedly. An AOP runtime can cache resolution results to avoid repeated Reflection on hot paths.

Keys that may be needed:

- `Method` object or full method descriptor.
- Declaring type and runtime target type when semantics depend on them.
- Class loader identity.
- Annotation type or query type.
- Inheritance/interface resolution strategy.
- Whether repeatable/type-use lookup is required.

If a cache keys only on method name, two overloads with different annotations can collide. If a cache holds strong references to `Class`/`Method` of an unloaded plugin, the cache can keep the class loader alive unintentionally.

A design should consider weak keys, lifetime scoping, and cache invalidation aligned with the actual class-loading model.

### 32.1. Beware of Caching Across Class Loaders

Two classes with the same fully-qualified name in different loaders can carry different annotations. A cache key using only `String` names makes results from one environment leak into another unsafely.

In AOP with load-time transformations or plugin reloads, verify whether metadata structure changes across class/runtime versions.

## 33. Precompiled Indexes and Generated Metadata

An alternative to runtime Reflection is generating a **metadata index** at build time:

~~~text
Source / class files
    |
    v
Index generator
    |
    v
Metadata registry
    |
    v
Runtime interceptor lookup
~~~

Potential benefits:

- Reduces Reflection on hot paths.
- Can use data accessible to build-time tools.
- Easy to run static consistency checks.
- Can build mappings from annotations to rule IDs.

However, you must manage:

- Index version relative to the class files actually running.
- Class loader/module mapping.
- Method descriptors for overloads/bridges.
- Data transformed after build.
- Invalidations on deploy/reload.
- Security of the registry and sensitive data.

Do not assume every AOP system uses an index or that an index is always accurate. Across mixed compilations, a stale index can be worse than slower-but-accurate Reflection.

## 34. Choosing Retention Based on the Actual Consumer

| Need | Option to Consider |
|---|---|
| Compile-time validation only | `SOURCE` may suffice |
| Binary tool reading annotations in class file before runtime | `CLASS` may fit |
| Java runtime Reflection needing to find annotation on method/type | `RUNTIME` usually needed |
| A code-generation tool processing annotations at compile time | `SOURCE`, `CLASS`, or `RUNTIME` per pipeline |
| Runtime matching against transformed annotations | Check retention, transformation, and lookup strategy |
| Annotation solely as a marker in source documentation | `RUNTIME` not necessarily needed |
| Type-use metadata needing runtime reading | `RUNTIME` + `TYPE_USE` + proper `AnnotatedType` API |

Choosing retention **should not simply be "keep it as long as possible."** `RUNTIME` metadata carries class-file/runtime overhead and exposes metadata API publicly. However, if a runtime interceptor genuinely relies on Reflection, `SOURCE`/`CLASS` will not suffice.

## 35. Cost of Metadata When Used Widely

Costs can include:

- Class-file size when storing annotations/attributes.
- Loading/parsing metadata at runtime.
- Repeated Reflection lookups inside advice.
- Hierarchy and interface traversal.
- Unpacking repeatable containers.
- Parsing generic `AnnotatedType` trees.
- Creating/copying annotation values.
- Caches holding `Class`/`Method`/class-loader references.
- Dynamic pointcut matching time if metadata resolution repeats.

Ways to optimize:

1. Normalize method keys once.
2. Cache static results per appropriate class loader/lifetime.
3. Avoid Reflection per invocation when unnecessary.
4. Traverse hierarchies only per defined rules.
5. Do not serialize raw annotations into every log.
6. Measure latency before/after under real weaving conditions.
7. Avoid unbounded cache entries under dynamic class loading.

Do not optimize before ensuring **accurate annotation lookup semantics**.

## 36. Security and Protecting Metadata

Annotation values can contain:

- Endpoint names or internal resource paths.
- Data classification info.
- Policy IDs or poorly designed tenant names.
- Logging control parameters.
- Class references, enum constants, or arrays.

Never put passwords, raw tokens, or secrets into annotation source and expect `SOURCE` retention to "hide" data inside a source control system. Metadata must be controlled from **creation, storage, to display**.

If an adapter logs all annotation values, it may accidentally leak configuration data. Shared handlers should receive only metadata allowlisted/redacted per policy.

## 37. Common Mistakes

**Mistake 1 — Omitting `@Retention` when Reflection is needed.** Default is `CLASS`; `method.getAnnotation` returns `null`.

**Mistake 2 — Confusing `@Target` with `@Retention`.** `METHOD` does not mean `RUNTIME`.

**Mistake 3 — Querying class annotations through `Method`.** Choose the right `AnnotatedElement`.

**Mistake 4 — Querying type-use annotations through `Method.getAnnotations`.** The corresponding `AnnotatedType` is needed.

**Mistake 5 — Using `getAnnotation` for repeatables.** May fail to read all indirect annotations inside the container.

**Mistake 6 — Assuming `@Inherited` applies to method overrides.** No such automatic rule exists.

**Mistake 7 — Placing annotations on interface methods while querying only the implementation `Method`.** A resolution strategy is needed if the contract expects interface inheritance.

**Mistake 8 — Picking the wrong method when overloads exist.** Name alone is insufficient; parameter types/descriptors are needed.

**Mistake 9 — Ignoring bridge/synthetic methods.** Pointcuts may mis-select invocations or metadata lookup may diverge.

**Mistake 10 — Believing an annotation guarantees the engine has a matching join point.** Metadata visibility and interception coverage differ.

**Mistake 11 — Thinking `CLASS` annotations cannot be read by anything.** Reflection does not return them, but class-file readers can.

**Mistake 12 — Thinking `SOURCE` annotations must appear in `.class`.** They are typically stripped at compilation.

**Mistake 13 — Omitting `-parameters` while expecting `Parameter.getName`.** May return `arg0` instead of the real name.

**Mistake 14 — Caching by class name alone.** Fails to handle class loaders/versioning.

**Mistake 15 — Generating a build-time index and never refreshing it.** A stale index does not reflect current binaries.

**Mistake 16 — Logging all metadata.** Can leak info and add overhead.

**Mistake 17 — Understanding `@Inherited` as copying into subclass bytecode.** It is lookup semantics for class-level annotations.

**Mistake 18 — Confusing compiled class metadata with runtime arguments.** Annotations do not replace per-call data context.

## 38. Annotation-Based AOP Testing Matrix

| Test Case | What to Verify |
|---|---|
| `SOURCE` annotation on method | Reflection does not see it; compile-time tools can process it |
| `CLASS` annotation on method | Can exist in binary, invisible to Reflection |
| `RUNTIME` annotation on method | Reflection on the right `Method` sees it |
| `RUNTIME` annotation on class | Reflection on the right `Class` sees it |
| Undeclared `@Retention` | Defaults to `CLASS` |
| `@Target` forbids location | Compiler rejects invalid usage |
| `@Inherited` on `TYPE` | Subclass lookup works per contract |
| `getDeclaredAnnotation` on subclass | Does not return superclass-only annotation |
| Unannotated overriding method | Not treated as directly annotated by default |
| Annotation on interface method | Lookup strategy behaves properly |
| Repeatable annotation | `getAnnotationsByType` returns exact elements |
| Parameter annotation | Correct parameter index has metadata |
| Parameter name | `-parameters` semantics accurate |
| Return `TYPE_USE` annotation | `AnnotatedReturnType` accurate |
| Two overloaded methods | Annotations are not mixed |
| Bridge/synthetic methods | Resolution does not miscount |
| Proxy method differs from implementation | Matching is specified |
| Different class loader | Does not rely on `String` name alone |
| Runtime cache | Does not hold stale metadata |
| Build-time index | Matches binary version |
| Weaving scope | Only supported classes/joins receive advice |

### 38.1. Two Test Layers to Separate

**Metadata test:** uses Reflection or class-file tools to prove where the annotation is stored and how APIs read it.

**AOP integration test:** proves the engine actually selects join points and runs advice at the expected boundaries.

A passing Reflection test does not replace an integration test; advice failing to run is not enough by itself to claim retention is wrong.

## 39. Diagnostic Workflow for "Annotation Not Recognized"

1. Record the exact annotation type and retention declaration.
2. If `@Retention` is absent, remember the default is `CLASS`.
3. Verify `@Target` is compatible with the usage site.
4. Identify whether the annotation is on `TYPE`, `METHOD`, `PARAMETER`, or `TYPE_USE`.
5. Verify the compilation/source used in the current build.
6. If binary issues are suspected, inspect the class file with an appropriate tool.
7. If runtime Reflection, try querying the right `AnnotatedElement`.
8. Check how `getAnnotation` and `getDeclaredAnnotation` differ.
9. If repeatable, use `getAnnotationsByType`.
10. If overridden, check the superclass/interface lookup policy.
11. If generic, inspect bridge/synthetic `Method`s.
12. If proxied, identify whether `Method` is from the interface or implementation.
13. Check class loaders and module boundaries.
14. Verify whether the engine supports the target join point.
15. Check whether weaving was applied at the right class/time phase.
16. If using a metadata index, verify version and freshness.
17. Write regression tests for both matched and unmatched paths.
18. Check cache keys/cached negative lookups when build/runtime changes.

Do not rush to change `RetentionPolicy` to `RUNTIME` on every annotation without knowing whether the consumer is a compile-time tool or binary weaver. Choose according to the **actual reading need and reading stage**.

## 40. Designing Annotations for a Reusable AOP Module

An annotation design for runtime advice should answer:

- What *kind of element* does this annotation mark?
- Does it need to be read by runtime Reflection?
- Can it be repeated?
- What is the default value of each element?
- Do overriding methods inherit logic?
- By what rule are interface annotations handled?
- Can it be placed as a meta-annotation on another annotation?
- If multiple conflicting rules exist, what precedence applies?
- Is the interception point call, execution, constructor, or another kind?
- Are there package/class-loading constraints?
- Can resolution be cached once per class/version?
- Is any sensitive data barred from annotation values?

A good annotation does not just compile; **the metadata interpretation contract must also be clear** so advice behavior stays consistent across modules and interception forms.

## 41. When to Use Metadata vs Runtime Conditions?

Static metadata fits information that changes rarely across invocations, such as "this method is an auditable operation" or "operation has category X."

Runtime conditions fit per-invocation data, such as **current parameter values**, authenticated actor, or computed results.

An aspect can combine both:

~~~text
Static selection:
    method is marked for observation

Runtime decision:
    current invocation has approved context
    and event policy allows emission
~~~

If actor/tenant data varies per request, do not embed it as static annotation values on the method. That is both semantically wrong and prone to leaking information through metadata.

## 42. Self-Check Questions

### Question 1 — Default Retention

An annotation type has no `@Retention`. Is runtime Reflection guaranteed to read it?

**Answer:** No. Default retention is `CLASS`, not `RUNTIME`.

### Question 2 — Present in Class File but Not Reflection

An annotation has `CLASS` retention. Can a binary weaver read it, and does `Method.getAnnotation` see it?

**Answer:** A tool reading class-file annotation attributes can see it; standard runtime Reflection does not return that annotation.

### Question 3 — Annotation on Return Type

`@NonEmpty` is only for `TYPE_USE` and placed on the return type. Should you query `Method.getAnnotation` or `getAnnotatedReturnType`?

**Answer:** `getAnnotatedReturnType` and the corresponding annotation API on `AnnotatedType`.

### Question 4 — Method Override

`Base.action` has `@Audit`, `Child.action` overrides without declaring an annotation. Does `@Inherited` automatically copy the annotation down to `Child.action`?

**Answer:** No. `@Inherited` applies to class annotations within its specification scope, not automatically to method overrides.

### Question 5 — Repeatables

Two `@Rule` annotations are attached to the same method. Which API is appropriate to retrieve both?

**Answer:** `getAnnotationsByType(Rule.class)`, per repeatable semantics.

### Question 6 — Proxy

The interface method has an annotation, while the implementation method does not. Does Reflection on the implementation automatically see the interface's annotation?

**Answer:** Not under any universal automatic rule. A lookup policy or tool-defined capability is required.

### Question 7 — SOURCE Retention

Can a `SOURCE` annotation be useful for compile-time analysis?

**Answer:** Yes, if the compiler/processor genuinely receives the annotation at the appropriate processing stage.

### Question 8 — Parameter Names

Compiled without `-parameters`, is `Parameter.getName` guaranteed to return the real source name?

**Answer:** No. It may return a synthesized name; check `isNamePresent`.

### Question 9 — Annotation Type Class Loader

Are two annotation types with the same name but loaded by different class loaders guaranteed to be the same runtime type?

**Answer:** No. Type identity includes the class loader.

### Question 10 — Structure and Advice

A method has `@Observed` and Reflection finds it. Is the AOP engine guaranteed to advise the method?

**Answer:** No. Pointcut matching, weaving/interception coverage, and the right runtime call path are required.

### Question 11 — Caching by Method Name

If a class has `work(int)` and `work(String)`, is caching annotations solely by the name `work` safe?

**Answer:** No. Signatures/descriptors must be distinguished.

### Question 12 — Build-Time Index

An annotation index was generated from old binaries, while runtime loads new binaries. What is the risk?

**Answer:** Stale metadata can cause wrong selections; versioning/rebuild/invalidation is needed.

## 43. Checklist Before Using Annotation-Based Pointcuts

- [ ] Is `@Retention` declared properly?
- [ ] Does the consumer need `SOURCE`, `CLASS`, or `RUNTIME`?
- [ ] Does `@Target` match actual usage sites?
- [ ] Are you reading the right `Class`, `Method`, `Field`, `Parameter`, or `AnnotatedType`?
- [ ] Is `@Inherited` considered within its exact class-level limits?
- [ ] Are repeatable annotations handled with the appropriate API?
- [ ] Are there clear rules for interfaces and overriding?
- [ ] Are bridge/synthetic methods considered when using generics?
- [ ] Are method call and method execution distinguished?
- [ ] Are class-file/weaving/runtime phases verified?
- [ ] Are proxy and target method identities handled properly?
- [ ] Is metadata lookup/caching class-loader-aware?
- [ ] Are parameter names handled according to compiler flags?
- [ ] Are sensitive metadata values restricted?
- [ ] Are there separate tests for Reflection and AOP integration?
- [ ] Are there negative tests for missing annotations or lower retention?
- [ ] Is behavior tested when multiple annotations or values conflict?
- [ ] Are conditions and limitations of metadata matching documented?

## 44. Summary

**Retention scope** determines how long an annotation persists; **target placement** determines which elements it attaches to; **reading mechanism** determines whether a tool can access the metadata.

Most important principles:

- **SOURCE:** useful at compile time, no longer present as a runtime annotation in the class file.
- **CLASS:** retained in the class file, yet invisible to standard Java Reflection.
- **RUNTIME:** allows Reflection queries at runtime when selecting the right element.
- **No `@Retention` means `CLASS` by default.**
- **`@Target` differs from `@Retention`**, and `METHOD` differs from `TYPE_USE`/`PARAMETER`.
- **`@Inherited` only supports specific class-level semantics**, not copying annotations onto method overrides.
- **Repeatable annotations have containers**, so use the proper query API.
- **Interfaces, implementations, bridges, proxies, and class loaders** can produce different metadata lookup outcomes.
- **Annotation presence does not trigger advice automatically**; join point selection/interception capability is still required.
- **Static metadata differs from dynamic context**, especially for request arguments and actors.
- **Reflection tests and AOP integration tests** complement each other and do not replace one another.

**The final question when designing an annotation-based aspect:** *How far is the annotation retained, which exact element and metadata kind am I querying, and can the actual AOP mechanism use that result at the right interception boundary?*
