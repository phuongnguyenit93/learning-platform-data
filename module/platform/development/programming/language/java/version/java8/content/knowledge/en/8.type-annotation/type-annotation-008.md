# Limits of Type Annotations: Annotations Do Not Automatically Create Runtime Checks in Java

## Learning Objectives

**Type annotations** allow attaching metadata to **positions where a data type is used (type use)**, such as a variable type, generic element type, return type, method parameter type, or an array type component. This syntax was expanded in Java 8 and remains in use on modern JDKs.

However, a particularly important limit is: **placing an annotation on a type does not make the JVM or `javac` automatically check the business rule expressed by the annotation**. For example, you can write an annotation meaning "must not be null", yet that annotation alone does not automatically generate a statement throwing an error when you pass null.

After this lesson, you will:

- Understand what a **type annotation** is and how it differs from a declaration annotation.
- Distinguish **annotations present in source**, **stored in class files**, **readable via reflection**, and **actually enforced**.
- Grasp the roles of **@Target**, **ElementType.TYPE_USE**, **ElementType.TYPE_PARAMETER**, and **@Retention**.
- Know why **@Retention(RUNTIME)** does not mean "automatically run a validator".
- Distinguish **`javac` checking annotation syntax/placement** from checking the **rule the annotation aims to express**.
- Use **AnnotatedType** and related reflection APIs to read annotations on types.
- Choose the right way to implement checks: **Objects.requireNonNull**, manual validation code, a configured static checker, or a validation framework with an explicit activation mechanism.
- Recognize metadata limits at generic, array, nested type positions, and with data arriving from outside.

The complete examples use Java 8-compatible syntax and can run on JDK 8+, including JDK 17 and newer releases. The presented rules remain applicable; they do not rely on deprecated annotation mechanisms.

## 1. What Is a Type Annotation?

Before Java 8, many common annotation positions were understood as **annotations on a declaration**: classes, methods, variables, fields. Java 8 expanded the annotation system so annotations can describe **types being used** in expressions, declarations, and type components.

Illustrative example (requires defining annotation **NonNullLike** and placing it inside a suitable class):

~~~java
@NonNullLike String name;

java.util.List<@NonNullLike String> names;

@NonNullLike String findName(@NonNullLike String key);

String @NonNullLike [] values;
~~~

Point to note: type annotations can appear in granular positions such as **`String` inside `List<String>`** or an **array component**. They do not merely label a field or method as a whole block.

An annotation for type uses can be declared as:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNullLike {
}
~~~

This is an illustrative declaration snippet. **ElementType.TYPE_USE** permits using the annotation at type-use positions. **RetentionPolicy.RUNTIME** requests that the corresponding metadata be kept so it can be accessed through supported reflection APIs at runtime.

**What does not happen:** declaring an annotation named NonNullLike does not turn String into a special runtime type, does not make null-assignment statements fail automatically, and does not insert null checks into every method.

The annotation name you choose (NonNullLike, Checked, Safe, Required...) **is not a keyword whose meaning `javac` understands**. Without an analysis tool or checking code using the annotation, most business rules you attach to it are simply **metadata**.

## 2. Four Layers to Distinguish

An annotation can participate in different layers of a program. Do not lump all of them into "Java already checked the annotation".

| Layer | What actually happens | What is not guaranteed |
| --- | --- | --- |
| **Source/compilation** | Javac checks syntax, annotation type, placement, element values, and related Java rules | Does not understand arbitrary business meanings like "non-null" by default |
| **Class file** | Metadata may be written into bytecode/class file depending on retention and annotation type | Having metadata alone does not make the program perform checks |
| **Runtime reflection** | Annotations with RUNTIME retention can be read via matching reflection APIs | Reflection does not auto-call validators and does not sanitize data |
| **Enforcement** | A checker, framework, agent, or application code **configured and running** uses metadata to check | Does not happen merely because an annotation exists |

Distinguish the following statements:

1. **"The annotation is allowed to be placed there."** Relates to @Target and syntactic context.
2. **"The annotation is retained."** Relates to @Retention and metadata format.
3. **"The annotation can be found."** Relates to retention, reflection APIs, and annotation placement.
4. **"A rule is enforced."** Requires a **mechanism that consumes the annotation**, not merely metadata.

Hence the statement **"@Retention(RUNTIME) will check at runtime"** is **false**. RUNTIME specifies storing and retrieving the annotation, not a default validation hook.

## 3. @Target: Where Is an Annotation Allowed to Be Used?

Values of **ElementType** define positions where an annotation may apply. For this topic, the two most important values are:

- **ElementType.TYPE_USE**: use on a type position, such as String in List<String>, return types, parameter types, array components, casts, or types in object creation expressions where valid.
- **ElementType.TYPE_PARAMETER**: declaration of a type parameter, such as **class Box<@Marker T>** or **<@Marker T> T identity(T value)**.

When an annotation is declared **@Target(ElementType.TYPE_USE)**, it also has broad applicability covering type-use positions per Java's rules. To keep API documentation clear, still understand the difference between **a value's type** and **a type parameter declaration**.

Other targets can be used when an annotation is needed on declarations:

- **ElementType.FIELD** for field declarations.
- **ElementType.PARAMETER** for method parameter declarations.
- **ElementType.METHOD** for method declarations.
- **ElementType.TYPE** for class/interface/enum/annotation type declarations.

An annotation can support multiple targets:

~~~java
@Target({
    ElementType.TYPE_USE,
    ElementType.TYPE_PARAMETER,
    ElementType.PARAMETER
})
@Retention(RetentionPolicy.RUNTIME)
@interface DocumentedConstraint {
}
~~~

This is an illustrative snippet. Adding PARAMETER does not make the annotation check parameter values automatically. It only allows the annotation to serve as parameter declaration metadata in appropriate contexts.

**Pitfall:** annotations attached to a **parameter declaration** and annotations attached to a **parameter's type** are not necessarily retrieved through the same reflection API. Choose the placement and metadata-reading API carefully. If an annotation only has TYPE_USE, do not assume it always appears in the declaration annotation list returned by Parameter.getAnnotations().

## 4. @Retention: SOURCE, CLASS, and RUNTIME Differ

Three common retention levels:

| Retention | Present in source | Present in class file | Readable via standard runtime reflection? |
| --- | --- | --- | --- |
| **SOURCE** | Yes | Not retained as an annotation | No |
| **CLASS** | Yes | Yes | Usually not via standard runtime reflection |
| **RUNTIME** | Yes | Yes | Yes, via corresponding APIs when the annotation is at a supported position |

If @Retention is omitted, the default policy is **CLASS**.

Example:

~~~java
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE_USE)
@interface SourceHint {
}

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE_USE)
@interface ClassHint {
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface RuntimeHint {
}
~~~

These are three illustrative declarations; import the annotation types. They can supply additional information to tools, yet **all three do not automatically become an if-condition or a throw statement** in the program.

SOURCE suits information needed only during source processing. CLASS keeps metadata in the class file for class-file analysis tools to use. RUNTIME lets reflection code read metadata. Choose retention according to **who needs to consume the metadata**, not on the assumption that higher retention means stronger enforcement.

### "Retained until runtime" does not mean "invokes a validator"

A runtime annotation can merely carry a display label or document a type. Without code executing:

~~~java
if (value == null) {
    throw new IllegalArgumentException("value must not be null");
}
~~~

or an equivalent mechanism, Java does not infer checking rules from an annotation name. The snippet above is illustrative manual checking code, to be placed inside a method with a matching `value` variable.

## 5. Complete Example: Annotation Visible via Reflection Yet Does Not Forbid Null

Create the file **TypeAnnotationMetadataDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;

public class TypeAnnotationMetadataDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Label {
        String value();
    }

    private final List<@Label("element") String> names =
        Arrays.asList("An", null);

    private @Label("return-type") String first() {
        return names.get(0);
    }

    public static void main(String[] args) throws Exception {
        Field field =
            TypeAnnotationMetadataDemo.class.getDeclaredField("names");

        AnnotatedParameterizedType listType =
            (AnnotatedParameterizedType) field.getAnnotatedType();

        AnnotatedType elementType =
            listType.getAnnotatedActualTypeArguments()[0];

        System.out.println(
            "Element annotation: " +
            elementType.getAnnotation(Label.class).value());

        Method method =
            TypeAnnotationMetadataDemo.class.getDeclaredMethod("first");

        System.out.println(
            "Return annotation: " +
            method.getAnnotatedReturnType()
                .getAnnotation(Label.class).value());

        TypeAnnotationMetadataDemo demo =
            new TypeAnnotationMetadataDemo();

        System.out.println(
            "Null element allowed at runtime: " +
            (demo.names.get(1) == null));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 TypeAnnotationMetadataDemo.java
java TypeAnnotationMetadataDemo
~~~

Output:

~~~text
Element annotation: element
Return annotation: return-type
Null element allowed at runtime: true
~~~

Analysis:

1. Annotation Label is declared **TYPE_USE** and **RUNTIME**. At compile time, Java permits placing Label on the String type inside **List<String>** and on the String return type of method first().
2. **Field.getAnnotatedType()** returns an object describing the annotated type of the field. For List<...>, you can cast to **AnnotatedParameterizedType** to inspect annotated type parameters.
3. **getAnnotatedActualTypeArguments()[0]** accesses the metadata of String inside List. **getAnnotation(Label.class)** finds Label at that position.
4. **Method.getAnnotatedReturnType()** accesses the annotation on the method's return type; this is not always the same place where method declaration annotations are stored.
5. The list **still contains null**. The JVM does not read the name "element" or Label's attachment to String and forbid null elements automatically.

**Takeaway:** reflection shows the annotation was **stored and found**, yet there is no automatic checking step. If elements in the list must be non-null, code/framework must inspect elements via a separate mechanism.

An expression can use List<@Label String> to document intent, yet generic metadata does not turn String elements into a new runtime type. Parameterized Java types still obey current generics and type erasure rules.

## 6. Type Annotations Do Not Change Permitted Null Values in Java

Suppose we define:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface RequiredValue {
}
~~~

And write:

~~~java
static @RequiredValue String echo(@RequiredValue String value) {
    return value;
}
~~~

These two snippets are illustrations needing annotation type imports and class placement.

If calling **echo(null)**, Java does not raise an error by default simply because the parameter is marked **@RequiredValue**. The body of echo just returns value; the result can be null.

Distinguish the mechanisms:

- **Java language**: reference types like String can normally hold null; a custom type annotation does not turn it into another kind of type enforced by the JVM.
- **Static analyzer**: a configured tool can interpret nullness annotations and emit compile-time errors/warnings.
- **Runtime validator**: activated code can check null using if, Objects.requireNonNull, or a specialized framework.
- **Reflection**: only reads metadata if present; on its own it enforces no action.

Annotations are not an **intrinsic non-null type system** of Java. The claim "since @NonNull is written, the method definitely cannot receive null" is only true if the project architecture has **enforced additional conditions**; syntax alone is insufficient.

## 7. Complete Example: Null Checking Comes from Code, Not from Annotations

Create the file **ExplicitRuntimeValidationDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Objects;

public class ExplicitRuntimeValidationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface RequiredValue {
    }

    static @RequiredValue String unchecked(
            @RequiredValue String value) {
        return value;
    }

    static @RequiredValue String checked(
            @RequiredValue String value) {
        return Objects.requireNonNull(
            value, "value must not be null");
    }

    public static void main(String[] args) {
        System.out.println(
            "Unchecked accepts null: " +
            (unchecked(null) == null));

        try {
            checked(null);
        } catch (NullPointerException ex) {
            System.out.println(
                "Checked error: " + ex.getMessage());
        }

        System.out.println(
            "Checked value: " + checked("Java"));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ExplicitRuntimeValidationDemo.java
java ExplicitRuntimeValidationDemo
~~~

Output:

~~~text
Unchecked accepts null: true
Checked error: value must not be null
Checked value: Java
~~~

**Why do the two methods differ?**

- Both unchecked and checked carry the same annotations on their parameter type and return type.
- **unchecked** has no statement forbidding null, so it returns null normally.
- **checked** calls **Objects.requireNonNull(...)**, thus throwing NullPointerException with a clear message when the value is null.
- If you remove the annotations from checked while keeping requireNonNull, the check still runs. If you remove requireNonNull while keeping the annotations, the check disappears.

That is the simplest way to prove that **an annotation is not the validation statement itself**.

### Should you always use Objects.requireNonNull?

No. Choose exceptions and policies per the API contract:

- **Objects.requireNonNull(value, "name")** makes sense when null violates a required parameter precondition.
- **IllegalArgumentException** can be suitable when data is an empty string, negative number, or invalid structure.
- **Optional** is suitable when **absence of a value** is a normal case to represent in the return type, rather than an error to throw.
- At system boundaries, data from JSON/HTTP/databases needs dedicated validation policies; annotations do not make external input trustworthy on their own.

## 8. Reflection Only Supplies Raw Material for an Explicitly Written Validator

If you want an annotation to take real effect at runtime, you can **write a checking mechanism**. The code needs to:

1. Identify where the annotation is placed and how to read its metadata.
2. Inspect the actual runtime value.
3. Decide valid/invalid cases.
4. Throw an exception or return an error result per the contract.
5. Ensure the API routes calls through that mechanism on every data path that needs protection.

This is why a validation framework normally requires **integration and activation**: having an annotation on the classpath does not mean every constructor or method call in Java automatically runs the framework.

### Complete example: actively using an annotation to perform checks

Create the file **OptInReflectionValidatorDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;
import java.util.Locale;

public class OptInReflectionValidatorDemo {

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.RUNTIME)
    @interface Required {
    }

    static String normalize(@Required String value) {
        return String.valueOf(value).toUpperCase(Locale.ROOT);
    }

    static String callChecked(Method method, String value)
            throws Exception {

        AnnotatedType parameterType =
            method.getAnnotatedParameterTypes()[0];

        if (parameterType.isAnnotationPresent(Required.class)
                && value == null) {
            throw new IllegalArgumentException(
                "value is required");
        }

        return (String) method.invoke(null, value);
    }

    public static void main(String[] args) throws Exception {
        Method method =
            OptInReflectionValidatorDemo.class.getDeclaredMethod(
                "normalize", String.class);

        System.out.println(
            "Direct call: " + normalize(null));

        try {
            callChecked(method, null);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                "Validated call: " + ex.getMessage());
        }

        System.out.println(
            "Valid call: " + callChecked(method, "java"));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 OptInReflectionValidatorDemo.java
java OptInReflectionValidatorDemo
~~~

Output:

~~~text
Direct call: NULL
Validated call: value is required
Valid call: JAVA
~~~

**What the example proves:**

- **normalize(null)** runs directly and is not blocked merely because the parameter has @Required. String.valueOf(null) returns "null", and toUpperCase yields "NULL".
- **callChecked** explicitly accesses **method.getAnnotatedParameterTypes()[0]** and checks the annotation on the **parameter's type**.
- When encountering null and @Required, handwritten code throws **IllegalArgumentException**.
- When passing "java", checking permits invoking the method via reflection and returns "JAVA".

This is a **very narrow illustrative checker**, not a general validation suite. It only handles one String parameter of a static method, and does not fully support nested generic types, instance receivers, overloaded methods, primitives, collections, recursion, exception propagation, or standardized error policies.

**Important:** calling normalize directly still bypasses callChecked. You must explicitly route calls through the validator, or use a framework mechanism so every execution path is checked per the contract.

## 9. Static Checkers, IDEs, and Annotation Processors Differ from Runtime Validators

An annotation can be **useful at compile time** even if it does not automatically create runtime checks.

For instance, a project may use the **Checker Framework** or a configured nullness analyzer that understands nullability qualifiers. That tool can detect a code path passing null into a non-null annotated parameter, or warn about risky operations.

However, remember:

- Not every annotation named **@NonNull** is understood identically by every checker.
- A checker must be **installed/configured** for the build or IDE and use the exact annotation system it supports.
- **Standard `javac`** still checks Java's annotation rules, yet does not automatically understand the full semantics of custom business annotations.
- A static checking system can detect bugs **before running**, yet it does not automatically guarantee external runtime data obeys the contract if data paths are uncontrolled.
- An annotation processor or compiler plugin does not necessarily inject bytecode checks into methods either. Functionality depends on the tool, not on the annotation name alone.

**Hypothetical example:** if a project is configured with a nullness checker supporting the annotation you use, an expression passing null may produce a compile-time error or warning. Yet if you only write a custom annotation and run standard **javac**, there is no promise that passing null will be rejected.

**Do not equate "IDE red underline" with "the JVM will throw an error".** The IDE inspects source per its settings, whereas the JVM executes bytecode and actual runtime checks supported by the program or environment.

### Type annotations do not necessarily appear at runtime

An annotation with **RetentionPolicy.CLASS** can be useful for class-file tools or static analysis, yet **getAnnotation(...)** via ordinary reflection does not return it like a RUNTIME annotation. Therefore:

- To get **static analysis**, choose an annotation system and build workflow genuinely supported by the tool.
- To **read via runtime reflection**, you need RUNTIME retention and the right API.
- To **enforce at runtime**, add an explicit **checking mechanism**.

Those three goals may relate, yet they are not the same action.

## 10. Bean Validation and Frameworks: Annotations Only Work When Activated

In the modern Java ecosystem, you may encounter validation annotations like **@NotNull**, **@Size**, **@Min** from a matching validation API. However:

- Those annotations **are not self-executing Java language syntax**.
- They belong to the corresponding **validation library/system**, not automatically to every plain Java program merely because `javac` supports `@interface`.
- There must be a **validation provider** and a validation call or framework integration that actually triggers the validator, e.g., at request boundaries, beans, or method validation when configured.
- Verify the **version and namespace** matching the framework currently used; modern projects may use the **jakarta.validation** namespace. Do not blindly copy imports from another version.
- If calling a method directly outside an interception/validation mechanism, do not assume parameter constraints are checked.

Conceptual example (not a standalone Java program):

~~~java
// A pattern using Jakarta Validation when the framework and provider
// are configured; imports, dependencies, and activation calls are required.
class RegistrationInput {
    @jakarta.validation.constraints.NotNull
    String email;
}
~~~

Declaring **@NotNull** on the field is constraint metadata. **When a validator is invoked or a framework triggers it**, the provider evaluates constraints per the contract. If you instantiate the object yourself and assign `email = null` while **never triggering validation**, Java does not automatically block the assignment just because the field has @NotNull.

**Do not confuse:** annotations used by a **validation framework** and a custom **TYPE_USE** annotation can have different targets, retentions, and semantics. Use the exact annotation supported by your target tool; do not assume all share the same interpretation.

## 11. Validating Input at System Boundaries Remains a Separate Responsibility

Even when a project has a static nullness checker, runtime data can still arrive from:

- HTTP/JSON request bodies from clients.
- Databases or external APIs.
- Reflection, serialization, deserialization.
- Third-party code not following the same annotation system.
- Legacy data of poor quality or corrupted state.
- Any entry path not fully covered by the static checker.

For example, a method declares parameter `@NonNullLike String`, yet an HTTP request sends a null field. A static checker analyzing source cannot prove the value of an external payload. Adding an annotation to a DTO does not launch a validator by itself either.

**Practical recommendation:** build validation at **boundaries** where untrusted values enter the application. Once validated, pass data through domain APIs with clear invariants, using constructors/factories to guard object validity.

For instance:

~~~java
static String normalizeEmail(String email) {
    java.util.Objects.requireNonNull(
        email, "email must not be null");

    String value = email.trim();
    if (value.isEmpty()) {
        throw new IllegalArgumentException(
            "email must not be blank");
    }
    return value;
}
~~~

This snippet is an illustrative method, not intended to validate full email addresses per mail standards. It demonstrates that **checking null and empty strings** is written in real code, independent of annotations.

Do not build security/validation policies solely on an annotation without verifying whether the runtime environment actually enforces it.

## 12. Type Annotations on Generics Do Not Automatically Validate Every Element

Example:

~~~java
java.util.List<@NonNullLike String> names;
~~~

This syntax annotates the **generic element type**. It does not cause every call to **names.add(null)** to trigger a JVM-generated check. Java generics use **type erasure**, and annotations on generic type arguments do not give each element a runtime non-null tag.

Even with RUNTIME retention, reflection only lets you **inspect annotations on the declared type component**. To validate list contents, a validator must iterate over elements per the rules it supports.

Manual code example:

~~~java
static void rejectNullElements(
        java.util.List<?> values) {
    for (int i = 0; i < values.size(); i++) {
        if (values.get(i) == null) {
            throw new IllegalArgumentException(
                "Null element at index " + i);
        }
    }
}
~~~

This snippet illustrates real validation. It reads no annotation at all: the effect comes from the loop and `if` check. If you want validation driven by **List<@NonNullLike T>**, a validator must both read nested type metadata and know the corresponding runtime data and handling policy.

### Nested generics and complex types

Cases like:

~~~java
java.util.Map<String,
    java.util.List<@NonNullLike String>> registry;
~~~

place annotations deep inside a generic type. Reflection can represent parameterized type structures via **AnnotatedParameterizedType**, yet a proper validator must handle multiple levels, wildcards, arrays, generic type variables, cycles, and null containers. You cannot assume a single **field.getAnnotation(...)** call suffices to understand every annotation inside a type.

**Type annotations are information describing type positions**, not an object-graph traversal engine.

## 13. Annotations on Arrays: Distinguishing Array and Element

Array annotation syntax has positions that are easy to confuse:

~~~java
@NonNullLike String[] values;
String @NonNullLike [] values2;
~~~

Both snippets are illustrative and require a valid TYPE_USE annotation declaration. They can attach annotations to the **component type** or a different **array level**, depending on syntactic placement. With type annotations, where the annotation appears on an array is meaningful; do not assume "non-null" attaches to the same target in every syntax form.

This is one reason the reflection API has **AnnotatedArrayType** objects to inspect the component type and annotations across array type levels.

Regardless of which level is annotated, plain Java **does not automatically generate null checks** for arrays or array elements when you declare a custom annotation. If you want both a **non-null array** and **non-null elements**, define a clear contract and use an appropriate static checker/runtime validator.

## 14. Distinguishing Declaration vs. Type-Use Annotations in Reflection

Suppose a field has an annotation on the **field declaration** and an annotation on the **field's type**. Those two places differ in meaning:

- **Field.getAnnotations()**: retrieves annotations on the declaration element (field declaration), per reflection rules and corresponding retention.
- **Field.getAnnotatedType()**: retrieves the AnnotatedType of the **field type**.
- **Method.getAnnotatedReturnType()**: retrieves annotations on the **return type**.
- **Method.getAnnotatedParameterTypes()**: retrieves AnnotatedTypes of **parameter types**.
- **Executable.getAnnotatedExceptionTypes()**: accesses annotated exception types in throws clauses, where applicable.
- **AnnotatedParameterizedType.getAnnotatedActualTypeArguments()**: accesses annotated type arguments in generic types.
- **AnnotatedArrayType.getAnnotatedGenericComponentType()**: accesses the annotated array component type.

To avoid confusion, ask:

1. Annotation of **what**? Method, field, declared parameter, or used type?
2. What **retention** does the annotation have?
3. Does the reflection API you call read the right **metadata location**?
4. After reading the annotation, does the program actually invoke a **validator**?

The answer to (4) remains **no**, unless you wrote or configured that mechanism.

### Annotations are not runtime subtypes

If **@Safe String** is a type use, the `@Safe String` type expression does not become a separate class distinguishable via **instanceof @Safe String** for non-null data semantics. No "runtime class SafeString" is generated by a custom annotation. Nor does a type annotation turn **String.class** into a different `Class`.

## 15. What javac Can Still Flag Even When Annotations Do Not Self-Validate

Do not say Java **completely ignores annotations**. The compiler still checks **language rules** for annotations:

- Is the annotation allowed at that position per **@Target**?
- Do annotation element values match permitted types?
- Is a required element supplied or given a default value?
- Are repeated annotations used properly per **@Repeatable** if applicable?
- Are rules for annotation declarations and target kinds obeyed?

For example, if an annotation declares only **@Target(ElementType.METHOD)**, placing it on a type argument in `List<...>` is an error regarding **annotation target/placement**.

However, standard `javac` does not automatically know that the name **@PositiveValue** means a number must be greater than 0. An annotation can be defined:

~~~java
@Target(ElementType.TYPE_USE)
@interface PositiveValue {
}
~~~

This is an illustrative declaration snippet. Without tooling or processing code, Java does not insert a **number > 0** condition. There is a difference between **checking annotation validity** and **checking business conditions expressed by the annotation**.

## 16. Runtime Annotations Do Not Mean Runtime Contracts

Imagine a public API:

~~~java
static @NonNullLike String findUser(
        @NonNullLike String id) {
    return null;
}
~~~

This is an **illustrative method**. Even though an annotation named NonNullLike appears on both input and output, plain Java still allows the body to return null unless a checker or another constraint forces detection.

If software assumes **findUser(...) definitely returns a non-null String**, it can cause a NullPointerException far from the original source. Sustainable solutions are:

- At implementation sites, guarantee invariants via code or a configured static checker.
- At boundaries, validate untrusted data.
- If missing user is a normal outcome, use **Optional<String>** or a result type representing absence cleanly.
- Do not use annotations to mask a return value that can actually be null.

**An API is only as safe as the guarantees actually in force.** Annotations help communicate contracts and integrate tooling, yet do not replace contract-enforcement mechanisms.

## 17. Designing a System Around Type Annotations with Proper Responsibilities

A good design can split work into layers:

| Layer | Role | Tooling / approach |
| --- | --- | --- |
| **Contract declaration** | Describe type/method expectations | Consistent type annotations, JavaDoc, appropriate return types |
| **Source analysis** | Catch certain violations before running | Configured IDE/static analyzer/compiler plugin |
| **Boundary checking** | Verify actual external incoming data | Validation framework or explicit code |
| **Invariant checking** | Prevent objects from entering invalid state | Constructors/factories and method guards |
| **Failure observability** | Error reporting, logs, metrics, tests | Contextual exceptions and reports |

Do not let the same rule be checked sporadically on some code paths while bypassed on others. For instance, if **@Required** on a parameter is only checked when invoked through a proxy/framework, direct calls or manual object instantiation might skip that mechanism.

Write tests for the application's **real call paths**, not just a test proving reflection can read the annotation.

### Checking non-null in constructors

For an object that must always have a name:

~~~java
final class User {
    private final String name;

    User(String name) {
        this.name = java.util.Objects.requireNonNull(
            name, "name must not be null");
    }

    String getName() {
        return name;
    }
}
~~~

This is an illustrative class snippet. The invariant is protected in the constructor; it does not rely on calls passing through a framework or whether the caller remembered to trigger a validator.

Adding a TYPE_USE annotation to support a static checker can make the contract clearer, while **requireNonNull** remains the code directly enforcing null rejection at runtime.

## 18. Common Mistakes and Fixes

| Wrong claim or action | Why it is wrong | Correct approach |
| --- | --- | --- |
| "Since @NonNull is written, null is blocked automatically" | Plain Java does not auto-interpret custom annotations | Use a configured checker/validator or checking code |
| "@Retention(RUNTIME) means runtime-validated" | Retention only governs keeping metadata | Write/activate a separate validator |
| "Reflection will enforce the constraint automatically" | Reflection only retrieves metadata | Process annotations and data in code |
| "@Target(TYPE_USE) checks every List element" | TYPE_USE is an annotation placement, not a checking loop | Validator must iterate elements if needed |
| "@Target(PARAMETER) and TYPE_USE always read identically" | Parameter declaration and parameter type are different positions | Choose the right reflection API |
| "CLASS retention is always readable via runtime getAnnotation" | Reflection normally requires RUNTIME retention | Choose RUNTIME when reflection access is needed |
| "Annotations on generics create new runtime classes" | Generics/type annotations do not generate separate subtypes like that | Understand type erasure and metadata |
| "Having a validation dependency makes every method call validate" | Frameworks require an actual activation path | Verify provider, interception, and configuration |
| "All @NotNull annotations are identical" | They differ in package, target, retention, checker, and semantics | Follow the documentation of the tool in use |
| "Compile-time checkers replace input validation" | External data may not be statically provable by the checker | Continue checking at boundaries |
| "No need for null tests because the field is annotated" | Annotations do not prevent invalid values on their own | Test constructors, methods, and data entry paths |
| "Placing an annotation anywhere on an array is identical" | Placement may annotate array level or element | Read syntax carefully and use AnnotatedArrayType |
| "Having an annotation makes the JVM throw nice exceptions" | There is no default exception for custom constraints | Choose a concrete, consistent error policy |
| "Just naming an annotation Positive/Valid is enough" | Names do not create automatic logic | Use tooling that understands the annotation or manual checks |

## 19. Inspection Workflow When Encountering an Unfamiliar Type Annotation

When reading a project containing annotations such as **@NonNull**, **@Nullable**, **@ReadOnly**, or an internal name, investigate in order:

1. **Check imports and annotation definition.** Which library and package does it come from, and what @Target does it have?
2. **Check retention.** SOURCE, CLASS, or RUNTIME? Who can read it?
3. **Locate the annotation consumer.** Which static checker, processor, IDE plugin, reflection validator, or framework uses it?
4. **Check build/runtime configuration.** Are dependencies complete, does the plugin actually run, is the validator activated?
5. **Distinguish call paths.** How does a direct call differ from a call through a proxy/framework/validation endpoint?
6. **Check violation behavior.** Warning, compilation failure, exception, validation result, or nothing at all?
7. **Write a small test for critical constraints.** Pass null, a list containing null, missing fields, or invalid values and observe the real entry path.
8. **Never draw conclusions from the annotation name alone.** Trust only documented contracts, configuration, and execution evidence.

These questions help avoid both extremes: **believing annotations have magic powers**, or **thinking annotations are useless**. Annotations deliver real value when the right tooling knows how to consume them.

## 20. Practice Exercises

### Exercise 1: Does the annotation forbid null yet?

Given:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface Required {
}

static String echo(@Required String text) {
    return text;
}
~~~

These are two illustrative declarations. If calling **echo(null)** without a checker/validator, does it throw an error automatically?

**Answer:** no. The annotation is only metadata. echo returns null. To block null at runtime, call **Objects.requireNonNull(text, "...")** or use an activated validation mechanism.

### Exercise 2: What does RUNTIME retention mean?

If an annotation declares **@Retention(RetentionPolicy.RUNTIME)**, what is guaranteed?

**Answer:** annotation metadata can be kept for retrieval via reflection under supported rules and positions. It does not guarantee the annotation carries data-checking logic or is automatically enforced by a framework.

### Exercise 3: Reading annotations on generic element types

If a field is declared **List<@Label String>**, why might calling **field.getAnnotations()** alone miss that annotation?

**Answer:** the annotation attaches to the **argument type String**, not the field declaration itself. You may need **field.getAnnotatedType()**, cast to **AnnotatedParameterizedType**, and inspect type arguments.

### Exercise 4: Disappearing at runtime

An annotation has **CLASS** retention. A developer tries to use **Field.getAnnotatedType()...getAnnotation(...)** to read it in standard runtime code. What is the issue?

**Answer:** CLASS retention does not guarantee readability via standard runtime reflection. If runtime reflection is the goal, RUNTIME retention is needed. Even when readable, you still must write/activate a validator.

### Exercise 5: List containing null

A `List<@Required String>` contains elements `["A", null]`. Does writing `@Required` on the type argument turn **list.add(null)** into an IllegalArgumentException?

**Answer:** no. There must be a configured checker/validator or a code path checking elements.

### Exercise 6: Distinguishing static and runtime

An IDE shows a red underline when you pass null to an annotated parameter. Can you conclude the JVM will also block null when receiving JSON data from a client?

**Answer:** no. An IDE or static checker may rely on source analysis, whereas JSON is runtime data. Validation is needed at boundaries or through an activated validation path.

### Exercise 7: Checking invariants

A User class must never have a null name. Is merely writing **@Required String name;** or using a constructor with **Objects.requireNonNull(name)** more reliable for runtime enforcement?

**Answer:** the constructor checking null directly. Annotations can assist documentation/static analysis, yet do not replace constructor guards when non-nullness is an invariant to protect at runtime.

### Exercise 8: Framework validation

You add a dependency containing @NotNull and mark a field; then you instantiate the object yourself and assign null without calling a validator. Does Java always throw an error?

**Answer:** no. You need a provider and a validation step or configured framework integration checking that data path. An annotation name and dependency alone do not create an execution path.

### Exercise 9: Annotation on return type

A method returns **@Required String**, yet inside its body writes **return null;**. Without a checker or validation, does standard `javac` forbid this by default?

**Answer:** not under a custom Required meaning. Javac still checks valid annotation target/syntax; interpreting "Required = non-null" requires separate tooling or code.

### Exercise 10: Identifying enforcement mechanisms

A team wants to use annotations to ensure their entire API never accepts null. What steps should they take?

**Answer:** pick consistent annotations and semantics; decide between static checker or runtime validator; configure it genuinely in build/runtime; protect boundaries; add tests on real call paths; and document error behavior. Merely adding annotations to signatures is not enough.

## Summary

**Type annotations are metadata attached to positions where data types are used.** Java 8 expanded the ability to write annotations on generic type arguments, array components, return types, and many other positions. **@Target** specifies where they may be placed; **@Retention** specifies how long annotations are kept; **reflection** allows reading matching metadata at runtime.

However, **annotations do not automatically create runtime checks**. No enforcement step is generated by the JVM simply because a custom annotation is named Required, NonNull, or Positive. Enforcement comes from **explicitly written checking code**, **an activated framework**, or **a configured static checker**, each with its own scope and limits.

Whenever encountering an annotation, always ask: **"Where is it attached, until when is it stored, who reads it, and who exactly enforces the rule?"** Answering all four questions helps use type annotations safely, avoid false expectations, and build modern Java applications with genuinely protected data contracts.