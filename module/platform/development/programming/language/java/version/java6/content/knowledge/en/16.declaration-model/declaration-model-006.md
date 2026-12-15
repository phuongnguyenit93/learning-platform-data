# Types and Checking Assignability, Subtyping, and Type Erasure

## Goals

In Java's declaration model and annotation processing, class names displayed as strings are insufficient to determine whether two types are compatible. After this lesson, you will be able to:

- Obtain `javax.lang.model.util.Types` from `ProcessingEnvironment.getTypeUtils()` and retrieve the `TypeMirror` of a field, class, or source construct via the `Element` model.
- Distinguish `Types.isAssignable(from, to)` (assignability), `Types.isSubtype(sub, super)` (subtyping relationship), and `Types.isSameType(a, b)` (same type in the compiler model).
- Use `Types.erasure(type)` to understand generic **type erasure**; do not equate two generic types with different arguments merely because their erasures match.
- Recognize **type parameter invariance** (generic invariance), wildcards, primitive widening, and boxing; verify valid/invalid cases with a working annotation processor.
- Apply these APIs to validate fields, methods, or contracts in a processor without using `Class.forName` or `TypeMirror.toString()` as semantic comparisons.
- Avoid pitfalls involving `ErrorType`, wildcards, incompletely resolved sources, types unsupported by an operation, and the annotation processing lifecycle.

These APIs belong to the standard `java.compiler` module, **and remain current and supported in modern Java**. The practice code is Java 17+ compatible and was compiled and run on JDK 24. Do not rely on legacy approaches.

## 1. What Is Types? Why Use the Compiler's Type Model?

In an annotation processor, you might write:

```java
TypeElement classElement = processingEnv.getElementUtils()
        .getTypeElement("java.util.List");
TypeMirror type = classElement.asType();
Types types = processingEnv.getTypeUtils();
```

This is a **snippet used inside an initialized processor**, not a standalone `main` method: `processingEnv` is received by `AbstractProcessor` from the compilation environment.

There are three conceptual layers:

| Object | Purpose | Example |
| --- | --- | --- |
| `Element` / `TypeElement` / `VariableElement` | Represents **declarations** in Java code: classes, interfaces, fields, methods... | Field declaration `List<String> names` |
| `TypeMirror` | Represents the **type** of an expression/declaration in the compile-time model | The field's type is `java.util.List<java.lang.String>` |
| `Types` | Semantic operations on `TypeMirror`: same type, subtype, assignable, erasure, boxing, etc. | Checking whether `List<String>` is assignable to `List<?>` |

The key distinction is that a **declaration** and the **type of a declaration** are not the same thing. A `TypeElement` for `java.util.List` represents the generic declaration `List<E>`. Meanwhile, the field `List<String>` has a `DeclaredType` representing one concrete usage of that generic declaration.

```text
Java source:
  List<String> names;
  List<Integer> ids;
         |
         v
VariableElement --asType()--> TypeMirror
                                |
                                +--> Types.isSameType(...)
                                +--> Types.isSubtype(...)
                                +--> Types.isAssignable(...)
                                +--> Types.erasure(...)
```

These APIs belong to `javax.lang.model`. Use them in **annotation processing / compile-time tooling**, not runtime reflection.

### Compared to Runtime Reflection

- `java.lang.reflect.Type` and `Class<?>` reflect information accessible once the program has loaded classes.
- `TypeMirror` represents types **inside the compiler**, including sources currently being compiled that do not yet have class files.
- `Types` understands Java language model rules, parameterized types, capture, and subtyping. It is not `java.lang.reflect.Type` or a helper querying `Class.forName(...)`.
- `Class.isAssignableFrom(...)` has the **reversed parameter order in how it reads** compared to `types.isAssignable(from, to)`, and runtime `Class` does not preserve `List<String>` vs. `List<Integer>` information the way the compile-time model does.

Therefore, a processor wanting to verify whether a field can be used for a given parameterized type should use `Types`, rather than converting `TypeMirror` to a name and comparing strings.

## 2. Obtaining Types and TypeMirror Properly

In a processor extending `AbstractProcessor`:

```java
Types types = processingEnv.getTypeUtils();
```

`processingEnv` is only ready after the tool calls `init(ProcessingEnvironment)`. Do not access it from the processor's constructor or before compiler initialization.

To obtain the type from a field:

```java
// Snippet inside process(...), where Element owner points to a class.
for (VariableElement field :
        ElementFilter.fieldsIn(owner.getEnclosedElements())) {
    TypeMirror fieldType = field.asType();
    System.out.println(field.getSimpleName() + ": " + fieldType);
}
```

This snippet requires importing `javax.lang.model.element.VariableElement`, `javax.lang.model.type.TypeMirror`, and `javax.lang.model.util.ElementFilter`; it is an illustrative excerpt, not a `main` program.

For primitives, you can obtain types directly:

```java
TypeMirror intType = types.getPrimitiveType(TypeKind.INT);
TypeMirror longType = types.getPrimitiveType(TypeKind.LONG);
```

For a declared type of a class whose name is known:

```java
TypeMirror integerType = processingEnv.getElementUtils()
        .getTypeElement("java.lang.Integer").asType();
```

`getTypeElement(...)` may return `null` if the class cannot be found in the environment; production code should check for `null` before calling `asType()`. For parameterized types, retrieve the `TypeMirror` directly from a field/parameter in source code or build it via `Types.getDeclaredType(...)` with the right number of type arguments; do not manually concatenate generic names and hope the compiler parses the string.

**Do not compare `TypeMirror` with `==` or `equals(...)` to assert type equality.** The API does not guarantee that the same type is always represented by the same object, and `equals` is not Java semantic type comparison. Use `Types.isSameType(...)`.

## 3. `isAssignable(from, to)` — Checking Assignability

Signature:

```java
boolean isAssignable(TypeMirror from, TypeMirror to)
```

Read as the question: **Can a value of type `from` be assigned to a variable/target of type `to` in an assignment context?**

Java source example:

```java
List<String> a = new ArrayList<String>();  // allowed
List<?> any = a;                           // allowed
// List<Integer> bad = a;                   // invalid
// List<Object> alsoBad = a;                // invalid
Integer boxed = 42;                        // boxing, allowed
```

This is an **illustrative snippet of type rules**, not a standalone file: it requires importing `java.util.List` and `java.util.ArrayList`; the two invalid lines are intentionally commented out so the source compiles.

Corresponding checks in a processor:

```java
types.isAssignable(arrayListString, listString); // true
types.isAssignable(listString, listWildcard);     // true
types.isAssignable(listString, listInteger);      // false
types.isAssignable(listString, listObject);       // false
types.isAssignable(intType, integerType);         // true (boxing)
```

These `TypeMirror` variables are declared in the complete runnable demo below. Specifically:

- `ArrayList<String>` implements `List<String>`, so it can be used where `List<String>` is expected.
- `List<String>` is assignable to `List<?>` because the wildcard represents elements of an unknown type.
- `List<String>` **cannot** be assigned to `List<Integer>` or `List<Object>` merely because `String` relates to `Object`. Generic `List<T>` here is **invariant** in `T`.
- `int` can be assigned to `Integer` via **boxing conversion** (`int` → `Integer`) in an assignment context.

The result of `isAssignable` follows Java assignment rules (JLS §5.2), not merely direct inheritance. Distinguish this operation from **explicit casting**: some expressions can be cast even when direct assignment is illegal, and `isAssignable` is not an API asking "can this be cast?".

**Argument order:** `isAssignable(sourceType, targetType)`. Reversing the arguments asks a different question; it is especially easy to get backward when checking collections or interface subtypes.

## 4. `isSubtype(sub, super)` — Subtyping Relationship

Signature:

```java
boolean isSubtype(TypeMirror sub, TypeMirror sup)
```

Read as: **Is `sub` a subtype of `sup` under the Java type system?**

```java
types.isSubtype(arrayListString, listString); // true
types.isSubtype(listString, listWildcard);     // true
types.isSubtype(intType, longType);            // true
types.isSubtype(intType, integerType);         // false
```

Two important points:

1. For reference types, subtyping arises from superclasses/interfaces and relationships among parameterized types. `ArrayList<String>` is a subtype of `List<String>`. Relationships with wildcards such as `List<String>` → `List<?>` are also supported by the Java type system.
2. **Primitive types also have subtyping relationships in the JLS.** For example, `int` is a subtype of `long`, so `isSubtype(int, long)` is `true`. Do not mistakenly remember that `isSubtype` "only applies to classes/interfaces".

### Key Difference Between `isSubtype` and `isAssignable`

With `int` and `Integer`:

```java
types.isSubtype(intType, integerType);     // false
types.isAssignable(intType, integerType);  // true
```

`int` **is not a subtype of `Integer`**, yet in an assignment context, boxing allows assigning an `int` value to an `Integer`. This clearly shows that **assignability is broader than pure subtyping**.

For `int` to `long`, both return `true` (under primitive subtyping/widening semantics). Therefore, **do not use the `int`/`long` pair to illustrate that they always differ**.

Comparison table:

| From/sub | To/super | `isSubtype` | `isAssignable` | Reason |
| --- | --- | --- | --- | --- |
| `ArrayList<String>` | `List<String>` | `true` | `true` | Interface implementation |
| `List<String>` | `List<Integer>` | `false` | `false` | Incompatible generic types |
| `List<String>` | `List<Object>` | `false` | `false` | Generic invariance |
| `List<String>` | `List<?>` | `true` | `true` | Wildcard supertype |
| `int` | `long` | `true` | `true` | Primitive widening/subtyping |
| `int` | `Integer` | `false` | `true` | Boxing is an assignment conversion |

The values above are actual results from the processor program tested on JDK 24 with `--release 17`.

## 5. `isSameType(a, b)` — Semantic Type Comparison

Signature:

```java
boolean isSameType(TypeMirror a, TypeMirror b)
```

Example:

```java
types.isSameType(listString, listInteger); // false
types.isSameType(listString, listString);  // true
```

Sharing the generic declaration `java.util.List` **does not mean having the same generic type**:

- `List<String>` and `List<Integer>` are not the same type.
- `List<String>` on two different fields can still be semantically the same type, even if the retrieved `TypeMirror`s are two distinct objects.
- `isSameType(...)` is the API-specified way to check equality, rather than `TypeMirror.equals(...)` or `toString()`.

### Special Pitfall: Wildcards

By the contract of `Types.isSameType`, **if either argument is itself a wildcard type**, the method returns `false`, even if you pass **the exact same wildcard object** twice.

```java
TypeMirror wildcard =
        ((DeclaredType) listWildcard).getTypeArguments().get(0);

boolean sameWildcard = types.isSameType(wildcard, wildcard); // false
```

Here `listWildcard` is the `TypeMirror` of `List<?>` in the complete demo, which has `TypeKind.DECLARED` so it can be cast to `DeclaredType` to extract its type argument. This is a **special rule for wildcards themselves**, and does not contradict `List<?>` serving as an assignment target for `List<String>`.

Do not infer from the wildcard caveat that no "type containing wildcards" can be compared. Distinguish a direct `WildcardType` from a `DeclaredType` containing wildcard arguments; verify against the API's exact contract.

**One more detail:** annotations attached to a *type use* do not determine `isSameType`, since they are type metadata. When analyzing type annotations, inspect `getAnnotationMirrors()` separately instead of treating `isSameType` as comparing annotations as well.

## 6. `erasure(type)` — Removing Generic Arguments, Not Source Types

Signature:

```java
TypeMirror erasure(TypeMirror type)
```

For two parameterized types:

```text
List<String>   --erasure-->  java.util.List   (raw type)
List<Integer>  --erasure-->  java.util.List   (raw type)
```

In a processor:

```java
TypeMirror e1 = types.erasure(listString);
TypeMirror e2 = types.erasure(listInteger);

types.isSameType(listString, listInteger); // false
types.isSameType(e1, e2);                  // true
System.out.println(e1);                  // java.util.List
```

**Core point:** `erasure` returns another **`TypeMirror` representing the type after generic erasure per JLS §4.6**; it does not edit the user's source code, does not alter the field declaration, and does not make `List<String>` safely assignable to `List<Integer>`.

### Why Matching Erasures Are Not Enough to Allow Assignment

`List<String>` and `List<Integer>` both have erasure `List`, yet:

```java
List<String> text = new ArrayList<>();
// List<Integer> numbers = text; // invalid and rejected by the compiler
```

If a processor only checks:

```java
types.isSameType(
        types.erasure(listString),
        types.erasure(listInteger)); // true
```

and concludes the two types are mutually assignable, it has **thrown away generic type safety information**. Erasure is useful when analyzing binary signatures, certain override/bridge rules, or comparing generic declarations in erased form; it is not a replacement for `isAssignable`.

### Raw Types and Unchecked Conversions

Java also has **raw types** and **unchecked conversions**. An assignment involving a raw generic type may be permitted with a warning; the erased type helps explain why runtime sees only the raw declaration, but any conclusion about whether a specific assignment is permitted by the compiler must query `Types.isAssignable` on the **actual pair of types being checked**, not be inferred directly from `isSameType(erasure(a), erasure(b))`.

When analyzing generic methods, a type variable may erase to its **bound** (if there is no explicit bound, typically `Object`); for arrays, erasure applies to the component type per JLS rules. Do not describe erasure as a string operation that "strips everything after `<`", because that is inaccurate for all `TypeMirror`s.

## 7. Runnable Java 17+ Example: Annotation Processor Checking 14 Cases

We use `javax.annotation.processing.AbstractProcessor` to inspect field types in a class annotated with `@CheckTypes`. The processor prints and **asserts expectations**: if a check returns an unexpected value, it throws `AssertionError`, causing the `javac` command to fail. Thus the output is verified by actual execution behavior, not just descriptive logging.

### 7.1. Directory Structure

```text
types-demo/
├── processor/
│   └── demo/
│       └── processor/
│           └── TypesInspector.java
├── src/
│   └── demo/
│       ├── CheckTypes.java
│       └── ModelCases.java
└── out/
    ├── processor/  (created during build commands)
    └── classes/    (created during build commands)
```

We **explicitly specify the processor** when invoking `javac`. Do not rely on default processor discovery on the classpath (especially with JDK 23+).

### 7.2. Marker Annotation: `src/demo/CheckTypes.java`

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface CheckTypes {}
```

`@CheckTypes` is a marker telling the processor which class to inspect. Since this is a compile-time tooling example, `RetentionPolicy.SOURCE` suffices without runtime reflection.

### 7.3. Source Fixture: `src/demo/ModelCases.java`

```java
package demo;

import java.util.ArrayList;
import java.util.List;

@CheckTypes
class ModelCases {
    List<String> text;
    List<Integer> numbers;
    List<Object> objects;
    List<?> unknown;
    ArrayList<String> array;
}
```

The fields are intentionally declared with different types so the processor obtains their `TypeMirror`s and runs real checks. Note that `List<String>`, `List<Integer>`, and `List<Object>` all reference the same generic interface `List` with different *type arguments*.

### 7.4. Complete Processor: `processor/demo/processor/TypesInspector.java`

```java
package demo.processor;

import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.lang.model.element.VariableElement;
import javax.lang.model.type.DeclaredType;
import javax.lang.model.type.TypeKind;
import javax.lang.model.type.TypeMirror;
import javax.lang.model.util.ElementFilter;
import javax.lang.model.util.Types;

@SupportedAnnotationTypes("demo.CheckTypes")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class TypesInspector extends AbstractProcessor {
    private boolean done;

    private static TypeMirror fieldType(Element parent, String name) {
        for (VariableElement f : ElementFilter.fieldsIn(parent.getEnclosedElements())) {
            if (f.getSimpleName().contentEquals(name)) return f.asType();
        }
        throw new IllegalArgumentException("Missing field: " + name);
    }

    private static void check(String name, boolean actual, boolean expected) {
        if (actual != expected) throw new AssertionError(name + " was " + actual);
        System.out.println(name + "=" + actual);
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (done || round.processingOver()) return true;
        TypeElement marker = processingEnv.getElementUtils()
                .getTypeElement("demo.CheckTypes");
        for (Element type : round.getElementsAnnotatedWith(marker)) {
            Types types = processingEnv.getTypeUtils();
            TypeMirror ls = fieldType(type,"text");
            TypeMirror li = fieldType(type,"numbers");
            TypeMirror lo = fieldType(type,"objects");
            TypeMirror lw = fieldType(type,"unknown");
            TypeMirror als = fieldType(type,"array");
            TypeMirror primInt = types.getPrimitiveType(TypeKind.INT);
            TypeMirror primLong = types.getPrimitiveType(TypeKind.LONG);
            TypeMirror integer = processingEnv.getElementUtils()
                    .getTypeElement("java.lang.Integer").asType();
            check("subtype:ArrayList<String>->List<String>",
                    types.isSubtype(als,ls),true);
            check("assignable:ArrayList<String>->List<String>",
                    types.isAssignable(als,ls),true);
            check("assignable:List<String>->List<Integer>",
                    types.isAssignable(ls,li),false);
            check("assignable:List<String>->List<Object>",
                    types.isAssignable(ls,lo),false);
            check("assignable:List<String>->List<?>",
                    types.isAssignable(ls,lw),true);
            check("subtype:List<String>->List<?>",
                    types.isSubtype(ls,lw),true);
            check("same:List<String>,List<Integer>",
                    types.isSameType(ls,li),false);
            check("same:erasure(List<String>),erasure(List<Integer>)",
                    types.isSameType(types.erasure(ls),types.erasure(li)),true);
            System.out.println("erasure(List<String>)="+types.erasure(ls));
            check("subtype:int->long",types.isSubtype(primInt,primLong),true);
            check("assignable:int->long",types.isAssignable(primInt,primLong),true);
            check("subtype:int->Integer",types.isSubtype(primInt,integer),false);
            check("assignable:int->Integer",types.isAssignable(primInt,integer),true);
            TypeMirror wildcard = ((DeclaredType) lw).getTypeArguments().get(0);
            check("isSameType(wildcard,wildcard)",
                    types.isSameType(wildcard,wildcard),false);
            done=true;
        }
        return true;
    }
}
```

### Notable Details in the Processor

- `@SupportedAnnotationTypes("demo.CheckTypes")` tells `javac` which marker the processor handles.
- `@SupportedSourceVersion(RELEASE_17)` declares the supported source version, matching the demo's `--release 17`. This is processor metadata, **not** the JDK version launching the compiler.
- `round.processingOver()` skips the final round. `done` prevents duplicate printing and checking if the compiler invokes additional rounds.
- `ElementFilter.fieldsIn(parent.getEnclosedElements())` extracts only **field declarations**, and `asType()` retrieves their types.
- `getTypeUtils()` provides comparisons under the Java type model; `getElementUtils()` allows looking up `TypeElement` by fully qualified name.
- `types.getPrimitiveType(TypeKind.INT)` and `LONG` construct primitive types without needing extra sample fields.
- `check(...)` compares the actual result against the expectation and throws `AssertionError` on mismatch; this serves as minimal automated verification.
- `TypeMirror wildcard` is taken **from the type argument inside `List<?>`**, not `List<?>` itself; thus the example accurately tests the `isSameType` wildcard caveat.

**Scope note:** This processor uses `System.out.println` to keep the hands-on lesson easy to observe. In a production library processor, prefer `processingEnv.getMessager()` for warnings/errors and manage verification results according to the application contract; do not rely on compiler stdout as a long-term protocol.

### 7.5. Commands on Windows PowerShell

From the `types-demo` directory:

```powershell
New-Item -ItemType Directory -Force out\processor, out\classes | Out-Null

javac --release 17 -d out\processor processor\demo\processor\TypesInspector.java

javac --release 17 -processorpath out\processor -processor demo.processor.TypesInspector -proc:only -d out\classes src\demo\CheckTypes.java src\demo\ModelCases.java
```

These are two **distinct** steps: first compile the processor into `.class`, then `javac` uses that processor to analyze the source fixtures.

`-processorpath out\processor` tells the tool where to find the processor; `-processor demo.processor.TypesInspector` selects the processor **explicitly**, working consistently on JDK 23+; `-proc:only` requests annotation processing only without **emitting class files for `ModelCases`**. The test goal is type relationships, not running `ModelCases.main()` (in fact, this class has no `main`).

### 7.6. Commands on Linux/macOS

```bash
mkdir -p out/processor out/classes

javac --release 17 -d out/processor \
  processor/demo/processor/TypesInspector.java

javac --release 17 \
  -processorpath out/processor \
  -processor demo.processor.TypesInspector \
  -proc:only \
  -d out/classes \
  src/demo/CheckTypes.java src/demo/ModelCases.java
```

These commands require no Maven, Gradle, or libraries outside the JDK. Production build tools can configure a dedicated annotation processor path instead of running manual commands.

### 7.7. Compiled and Verified Output on JDK 24

```text
subtype:ArrayList<String>->List<String>=true
assignable:ArrayList<String>->List<String>=true
assignable:List<String>->List<Integer>=false
assignable:List<String>->List<Object>=false
assignable:List<String>->List<?>=true
subtype:List<String>->List<?>=true
same:List<String>,List<Integer>=false
same:erasure(List<String>),erasure(List<Integer>)=true
erasure(List<String>)=java.util.List
subtype:int->long=true
assignable:int->long=true
subtype:int->Integer=false
assignable:int->Integer=true
isSameType(wildcard,wildcard)=false
```

These are real outputs from the program compiled and run on JDK 24 with `--release 17`. If any check returned a value different from expected, the processor threw `AssertionError` and `javac` would not complete successfully; thus the log lines are not merely manual descriptions.

**Do not mistake missing output files for an error:** because `-proc:only` is used, the absence of `out/classes/demo/ModelCases.class` **is not an error**. If you want both annotation processing and class compilation, use a compiler configuration that runs all phases instead of `-proc:only`.

## 8. Reading and Analyzing the 14 Results

### 8.1. Inheritance and Generic Interfaces

The first two lines are `true` because `ArrayList<String>` implements `List<String>`. This is a case where `isSubtype` and `isAssignable` agree.

### 8.2. Generic Invariance

`List<String>` → `List<Integer>` and `List<Object>` are both `false` for assignability. There is no "default generic covariance" for `List<E>`: even though `String` is a subtype of `Object`, that does not make `List<String>` a subtype of `List<Object>`.

Why? If that assignment were permitted and you called `listOfObjects.add(new Object())`, a collection declared to hold only `String`s would have its type safety broken. Java uses invariance for generic declarations of this kind and provides wildcards to express appropriate relationships.

### 8.3. Wildcards as General Targets

`List<String>` is assignable to `List<?>`; both `isAssignable` and `isSubtype` return `true` in the demo. However, having a `List<?>` does not mean a consumer can arbitrarily insert a new `String` or `Object` into it: the actual element type is unknown, so many write operations are rejected by the type checker.

### 8.4. Erasures Can Match Even When Original Types Differ

`isSameType(List<String>, List<Integer>)` is `false`. After erasure, both are `java.util.List`, so `isSameType(erasure(...), erasure(...))` is `true`. These are answers to **two different questions**, not a contradiction.

### 8.5. Primitive Widening vs. Boxing

`int` → `long` is recognized for both subtyping and assignment. `int` → `Integer` is different: assignment is allowed due to boxing, but no subtype relationship exists between primitive `int` and wrapper class `Integer`.

### 8.6. Self-Comparison of a Wildcard

`isSameType(wildcard, wildcard) == false` is an exception explicitly documented in `Types`' contract. Do not write a helper assuming reflexivity for every `TypeMirror` of kind `WILDCARD` and use it to prove two wildcards are the same type.

## 9. Which Method to Choose for Real Scenarios?

| Problem | API to use | Notes |
| --- | --- | --- |
| Can a field be passed to a method parameter of type `target`? | `isAssignable(fieldType, targetType)` | Matches assignment conversion; direction matters. |
| Does a field belong to a type family/subtype? | `isSubtype(fieldType, requiredSuperType)` | Accepts subclasses/interfaces. |
| Are two generic usages the same type? | `isSameType(a, b)` | Do not use `equals`; watch out for direct wildcards. |
| Do two types have the same shape after type erasure? | `isSameType(erasure(a), erasure(b))` | Do not use to claim generic assignment is safe. |
| Want to check from `int` to `Integer`? | `isAssignable(int, integerType)` | Boxing yields `true`; `isSubtype` remains `false`. |
| Want direct superclasses/interfaces? | `directSupertypes(type)` | Does not replace full subtype checking. |
| Want to analyze a member's type inside `List<String>`? | `asMemberOf(declaredType, memberElement)` | Applies type substitutions in the owner's context. |
| Want to model a parameterized type from a `TypeElement`? | `getDeclaredType(typeElem, typeArgs...)` | Ensure argument count and types match. |

A processor checking type contracts should **name check helpers after the real question**, such as `canAssignValueTo(fieldType, parameterType)`, rather than a generic helper named `isCompatible` that obscures direction and rules. This simplifies code reviews and reduces argument-reversal bugs.

## 10. When Are Other Types Operations Needed?

Beyond the four primary operations, `Types` includes these current utilities:

- `getPrimitiveType(TypeKind)`: creates primitive type mirrors for checks.
- `boxedClass(PrimitiveType)` and `unboxedType(TypeMirror)`: looks up corresponding wrapper and primitive types; does not execute runtime boxing.
- `getArrayType(componentType)`: constructs an array type.
- `getDeclaredType(TypeElement, TypeMirror...)`: constructs a declared type with type arguments, useful when not read directly from a source field.
- `getWildcardType(extendsBound, superBound)`: creates a bounded wildcard type.
- `capture(type)`: performs capture conversion on the type model, useful when analyzing complex wildcards/generics.
- `directSupertypes(type)`: returns direct supertypes per JLS semantics.
- `asMemberOf(containing, member)`: resolves a member's type in the context of a parameterized enclosing type.

Example of `asMemberOf`: member `List<E>.get(int)` has a return type involving `E`; when viewed under `List<String>`, you need return type `String` via the appropriate generic substitution rather than reading the initial declaration alone. This asks about the **member's type in context**, which differs from `erasure`.

There is no need to force every processor to use the entire API. For typical type validations, `getTypeUtils`, `isAssignable`, `isSubtype`, `isSameType`, and `erasure` solve most core problems of this lesson.

## 11. ErrorType, TypeMirror Kinds, and Processing Rounds

During compilation, a type may be **unresolved** due to missing dependencies or sources generated in a later round. `TypeMirror.getKind()` may be `TypeKind.ERROR`; the model interface `ErrorType` represents an erroneous type. This is not guaranteed evidence that every comparison will return `false` like ordinary incompatible types.

**Recommended practices:**

1. Check for `TypeKind.ERROR` or unresolved types before making critical decisions.
2. If you know a generated type only appears in a later round, design the processor to handle the lifecycle properly and avoid holding excessive assumptions about old type mirrors.
3. Use `Messager` to emit helpful diagnostics instead of silently ignoring missing dependencies.
4. Only compare type kinds permitted by the method being called.

According to the Javadoc of `Types`, many methods such as `isSubtype` and `isAssignable` can throw `IllegalArgumentException` on out-of-scope types like `ExecutableType`, package, or module pseudo-types. `erasure` must likewise not be called arbitrarily on package/module types. The API is not a universal operator defined for **every** `TypeMirror`.

`TypeMirror.toString()` is useful for display, though the Javadoc only promises a suitable description where possible and does not make that string a standard identifier/type-checking system. Use `getKind()`, `DeclaredType`, `TypeVariable`, `TypeVisitor`, and `Types` operations when semantic analysis is needed.

## 12. Common Mistakes

### Mistake 1 — Reversing `from` and `to`

`types.isAssignable(a, b)` asks "can `a` be assigned to `b`?". Reversing it to `isAssignable(b, a)` can flip the result; with superclass/subclass hierarchies, this is particularly easy to get wrong.

### Mistake 2 — Treating `isAssignable` and `isSubtype` as Absolute Synonyms

Boxing `int` → `Integer` makes `isAssignable` return `true` while `isSubtype` returns `false`. Assignment context rules are broader than pure subtyping.

### Mistake 3 — Thinking Parameterized Generic Types Are Automatically Covariant

`List<String>` is not assignable to `List<Object>`. Use wildcards properly when a contract needs to read multiple element types, or design an appropriate generic API; do not sacrifice type safety with raw casts.

### Mistake 4 — Comparing `TypeMirror` with `==`, `equals`, or Strings

Two type mirrors may not be the same object yet represent the same type; `toString()` is not a type-compatibility checker. Use `Types.isSameType`.

### Mistake 5 — Using Erasure to "Legitimize" Generic Assignment

`List<String>` and `List<Integer>` share the same erasure, yet cannot be arbitrarily assigned to each other. Erasure answers a different question.

### Mistake 6 — Thinking Primitives Cannot Have Subtypes

In the Java type model, `int` is a subtype of `long`. The boxing difference should be illustrated with `int` and `Integer`.

### Mistake 7 — Assuming a Direct Wildcard Is the Same Type as Itself

`Types.isSameType(wildcard, wildcard)` returns `false` by contract. When writing general-purpose algorithms, handle this behavior explicitly.

### Mistake 8 — Comparing Unresolved Types as Valid Types

`ErrorType` can appear due to missing classes or ongoing code generation. Check resolution status and rounds instead of assuming every `Types` call behaves as it does for fully resolved declared types.

### Mistake 9 — Using Reflection to Inspect Uncompiled Source

`Class.forName(...)` only suits classes loadable at runtime. Annotation processors work on the compiler model, including classes without bytecode yet. Use `Elements` and `Types`.

### Mistake 10 — Expecting `javac` to Run Processors by Old Defaults

The example passes `-processor` and `-processorpath` explicitly. With JDK 23+, annotation processing should not be expected to run automatically merely because a processor is on the classpath. Configure builds explicitly and trust only authorized processors.

## 13. QA Checklist for Type-Checking Processors

1. The processor is activated with the proper source version, dependencies, and annotation types.
2. Each `TypeMirror` is obtained from fields, parameters, methods, or `Elements`/`Types` in the proper context.
3. Use `isAssignable(from, to)` when checking **assignability**.
4. Use `isSubtype(sub, super)` when checking **subtyping**.
5. Use `isSameType` when comparing **two types** rather than object identity.
6. Use `erasure` when you genuinely need the type **after generic parameter erasure**, not as a substitute for assignment.
7. Include tests for `List<String>`, `List<Integer>`, `List<?>`, primitive widening, and boxing.
8. Include a test for the wildcard caveat of `isSameType` when writing general code.
9. Check for `TypeKind.ERROR` and unsupported types if source or dependencies may be broken.
10. Use `Messager` to report errors on the exact `Element` when validation fails in real tooling.
11. Execute via commands/build tools with clean environments and explicit processor paths; test both positive and negative scenarios.
12. Never execute user source code just to check a type relationship: this is compile-time work, requiring no runtime class loading.

## 14. Self-Check

**1.** To see if `List<String>` is assignable to a `List<?>` variable, what do you use?

**Answer:** Retrieve the `TypeMirror` of both and call `types.isAssignable(listString, listWildcard)`. In the example, the result is `true`.

**2.** Is `ArrayList<String>` a subtype of `List<String>`?

**Answer:** Yes. `types.isSubtype(arrayListString, listString)` returns `true`.

**3.** Is `List<String>` assignable to `List<Object>`?

**Answer:** No. Type argument invariance makes that assignment invalid; `isAssignable` returns `false`.

**4.** Is `int` a subtype of `long`?

**Answer:** Yes, under Java's primitive subtyping relation; both `isSubtype(int, long)` and `isAssignable(int, long)` return `true` in the demo.

**5.** Is `int` a subtype of `Integer`? Is it assignable?

**Answer:** It is not a subtype (`false`), yet it is assignable (`true`) because of boxing conversion.

**6.** If `isSameType(erasure(List<String>), erasure(List<Integer>)) == true`, can these two generic types be directly assigned to each other?

**Answer:** That cannot be inferred. Both erasures are raw `List`, yet the original generic usages remain distinct and `isAssignable(List<String>, List<Integer>)` is `false`.

**7.** Why should you not use `typeMirror.equals(...)` to check Java type equality?

**Answer:** `equals` only follows the object equality contract and does not guarantee equivalence with type equality. `Types.isSameType` is the dedicated API.

**8.** Is `isSameType(wildcard, wildcard)` always `true` if given the same object?

**Answer:** No. The API specifies direct wildcard types as an exception: the method returns `false`.

**9.** Why does the example use `-proc:only` and not generate `ModelCases.class`?

**Answer:** The lesson only needs the annotation processor to analyze the source. `-proc:only` intentionally stops after annotation processing without requiring ordinary class outputs.

**10.** When a field type cannot be resolved due to a missing library, what should you do?

**Answer:** Check `ErrorType`/`TypeKind.ERROR` status and compiler diagnostics, ensure the classpath is correct, or handle generation rounds appropriately. Do not treat it as a valid type and draw unfounded semantic conclusions.

## Applicable Official Documentation

- [Oracle Java SE 26 — `javax.lang.model.util.Types`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Types.html): `isAssignable`, `isSubtype`, `isSameType`, `erasure`, `asMemberOf`, and type model operations.
- [Oracle Java SE 26 — `TypeMirror`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html): type representation, `getKind()`, meaning of `equals`.
- [Oracle Java SE 26 — `ProcessingEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): `getTypeUtils()` and `getElementUtils()`.
- [Oracle Java SE 26 — `ElementFilter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/ElementFilter.html): filtering field declarations with `fieldsIn(...)`.
- [Java Language Specification, Java SE 26 — Type Erasure §4.6](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.6) and [Subtyping §4.10](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.10): semantic foundation for erasure/subtyping.
- [Java Language Specification, Java SE 26 — Assignment Contexts §5.2](https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html#jls-5.2): conversions permitted during assignment, including boxing.
- [Oracle Java SE 26 — `RoundEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): processing rounds and annotated elements.

**Key takeaway:** `Types` is the tool of the **compiler type model**. `isSubtype` checks subtyping relations, `isAssignable` checks assignability including certain conversions such as boxing, `isSameType` checks type equality with an exception for direct wildcards, and `erasure` returns the type after removing generics. Asking the right question and passing type mirrors in the right direction enables annotation processors to validate Java contracts accurately rather than comparing class names or raw generic types.