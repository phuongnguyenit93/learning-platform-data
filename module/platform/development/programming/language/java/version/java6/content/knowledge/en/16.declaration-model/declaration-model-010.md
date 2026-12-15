# Annotation Processor Compatibility When the Compiler Adds New Element Kinds

## Learning Objectives

In Java's **Declaration Model**, annotation processors work with `Element` objects representing classes, interfaces, methods, fields, packages, modules, record components, and other declaration kinds. As Java evolves, this model may also gain **new `ElementKind` values or new visitor methods**.

After this lesson, you will be able to:

- Explain why an annotation processor that runs cleanly on one JDK can **throw errors or miss elements** after upgrading the compiler or source level.
- Distinguish `Element`, `ElementKind`, `TypeElement`, `RecordComponentElement`, `ElementVisitor`, and the two tree-handling families: `SimpleElementVisitor14` and `ElementScanner14`.
- Write visitors with clear policies for known elements (`visitType`, `visitRecordComponent`), elements not handled individually (`defaultAction`), and elements beyond recognized kinds (`visitUnknown`).
- Understand historical additions **that remain relevant today**: module (`MODULE`), record (`RECORD`), record component (`RECORD_COMPONENT`), and binding variable (`BINDING_VARIABLE`).
- Build integration tests with `javac` covering both ordinary classes and records; verify the actual count of visited record components rather than merely checking whether the compiler exits with success.
- Define a **forward-compatibility** policy: emit diagnostics, handle unknowns intentionally, test across supported JDKs, and advertise only verified source versions.

**Prerequisites:** JDK 17+ with `javac`, requiring no external libraries. Examples use standard APIs in module `java.compiler`, actively maintained in modern Java. Past version changes are cited solely to clarify compatibility causes; relying on the legacy default annotation-processing activation that changed in JDK 23 is discouraged.

## 1. Why Does Adding a New Element Kind Affect Older Processors?

An annotation processor may inspect source via:

```java
Element element = ...;
ElementKind kind = element.getKind();
```

or apply a visitor:

```java
String result = element.accept(visitor, null);
```

Both snippets are **illustrations inside a processor**; `element` and `visitor` must come from the compile-time environment. They are not standalone `main` programs.

Suppose a processor previously cared only about `CLASS` and `FIELD`. After Java added `record`, an input:

```java
record Ticket(String id, int count) {}
```

can appear in the compiler model with:

- `Ticket`'s `TypeElement` having `ElementKind.RECORD` (not `CLASS`).
- Each declaration `id` and `count` in the record header represented by a `RecordComponentElement` with `ElementKind.RECORD_COMPONENT`.
- Records also have implicitly generated constructs such as accessors, fields, and constructors; **they do not completely replace record components as distinct declared elements**.

If a processor writes:

```java
if (element.getKind() == ElementKind.CLASS) {
    // validate every class of interest
}
```

then `Ticket` skips this branch. The build may still **succeed**, yet validation rules silently miss the record — more dangerous than throwing an exception because it easily goes unnoticed in CI.

If a visitor lacks handling for `RecordComponentElement`, calling `accept(...)` may route to `visitUnknown(...)`. The default implementation in the `AbstractElementVisitor6` family can throw `UnknownElementException`. That is an **explicit failure** when a new language construct enters the processor.

A well-behaved compatible processor must address **both scenarios**:

1. **Do not crash unexpectedly** upon receiving a new element kind.
2. **Do not silently treat elements outside its verified scope as valid**.

## 2. Core Concepts in the Declaration Model

| API | Role |
| --- | --- |
| `Element` | Interface describing a program element at **compile time**: module, package, type, field, method, record component... |
| `Element.getKind()` | Returns an `ElementKind` describing the element kind. |
| `TypeElement` | Models a class, interface, enum, record, or annotation interface at the declaration level. |
| `RecordComponentElement` | Models a component declared in a record header. |
| `ElementVisitor<R,P>` | Visitor contract; `R` is return type, `P` is extra parameter type. |
| `SimpleElementVisitor14<R,P>` | Visitor with `defaultAction`, useful when handling only a few element kinds. |
| `ElementScanner14<R,P>` | Visitor that actively **traverses child elements**, used when walking the declaration tree. |
| `ElementKindVisitor14<R,P>` | Visitor dispatching specifically by `ElementKind`, e.g., record/enum/class, when distinguishing kinds. |
| `RoundEnvironment` | Provides the processor with annotated elements in a round. |
| `ProcessingEnvironment` | Supplies `Elements`, `Types`, `Messager`, `Filer`, and the current source version. |

A `TypeElement` can have kind `CLASS`, `ENUM`, `INTERFACE`, `ANNOTATION_TYPE`, or `RECORD`. Therefore, **the Java type of the object (`TypeElement`) and its `ElementKind` value are not one-to-one**.

Do not rely solely on `element instanceof SomeElementInterface` to infer the *semantic* kind of an element: `Element`'s Javadoc notes that an implementation may reuse the same object across multiple subinterfaces. Prefer a visitor or `getKind()` for classification.

## 3. Examples of Past Expansions in Java

All of these are **existing concepts** in modern Java, not speculative proposals:

| ElementKind | Current role | Version context |
| --- | --- | --- |
| `MODULE` | Describes a Java Platform Module System module. | Since Java 9 |
| `RECORD` | Record class; a distinct type kind, not `CLASS`. | Since Java 16 when records became standard |
| `RECORD_COMPONENT` | A component in a record header. | Since Java 16 |
| `BINDING_VARIABLE` | Pattern binding variable. | Since Java 16 |
| `CLASS`, `INTERFACE`, `ENUM` | Core type declaration kinds. | Still in use |
| `FIELD`, `METHOD`, `PARAMETER` | Field, method, and parameter elements. | Still in use |

**Distinction:** `RECORD_COMPONENT` is not `FIELD`; a record component may give rise to corresponding generated elements while keeping its distinct identity in the model. When writing validation rules, do not inspect everything with `ElementFilter.fieldsIn(...)` and assume record components were covered.

For `ElementKind`, the Javadoc also warns that **additional enum constants may be added in future Java releases** to represent as-yet-unknown language constructs. Hence a processor must not assume the kind list is permanently fixed.

### `ElementKind` Has Modern Helpers, Yet Watch the Baseline

On newer JDKs, `ElementKind` provides helpers such as `isClass()`, `isInterface()`, `isField()`, `isVariable()`. For example:

```java
boolean classLike = kind.isClass();
```

`isClass()` covers `CLASS`, `ENUM`, and `RECORD`. However, several of these generalized classification helpers were added **in Java 19**; if a project must **compile the processor on JDK 17**, do not put them in core code targeting 17. Use kinds already present on Java 17 or adjust the baseline toolchain deliberately.

A more convenient API in a newer JDK does not mean every JDK supported by the project provides it.

## 4. Two Compatibility Axes That Must Be Controlled

**Axis 1 — The compiler/runtime executing the processor.** For example, `javac` from JDK 24 loads a processor JAR compiled for Java 17. The JVM running the compiler must be able to read the processor's class files and the APIs it uses.

**Axis 2 — The source language level of application code.** Passing `--release 17` instructs the compiler to parse Java 17, even if the host JDK is newer. Inside the processor:

```java
@SupportedSourceVersion(SourceVersion.RELEASE_17)
```

declares the highest source version the processor **claims to support**. It does not guarantee the processor automatically handles every new element kind in Java 21, 24, or future releases.

| Question | Verification |
| --- | --- |
| Can the current JDK load and run the processor? | Build and run the processor on the target JDKs. |
| Does the processor support the target source level? | `getSupportedSourceVersion()` plus integration tests. |
| At what level is source being compiled? | `processingEnv.getSourceVersion()` and compiler `--release`/`-source` flags. |
| Does the processor recognize new kinds? | Source fixtures with new constructs and assertions on processing paths. |
| Are diagnostics missing or work skipped? | Verify semantic outputs, not just exit code. |

For multi-JDK processors, run tests across **all toolchains the organization claims to support**, rather than treating a green build on JDK 17 as proof for all future versions.

## 5. `ElementVisitor`, `defaultAction`, and `visitUnknown`

### 5.1. `accept` Dispatches by Element Type

`Element.accept(ElementVisitor<R,P> visitor, P parameter)` invokes the matching visitor method for the element. For a recognized `RecordComponentElement`, a modern visitor calls `visitRecordComponent(...)`; for a record `TypeElement`, the visitor receives `visitType(...)` and can inspect `e.getKind() == RECORD`.

```java
// In code with Element e and a visitor taking String, Void:
String description = e.accept(visitor, null);
```

**Easily confused detail:** `Element.accept` takes **two parameters** (the visitor and the extra parameter). There is no `accept(visitor)` overload on this interface. Some visitor base classes offer a single-argument `visitor.visit(e)` helper; the two forms can be equivalent, yet calling `accept` directly requires passing `null` when the `Void` parameter is unused.

### 5.2. `defaultAction` Is for *Known* Element Kinds Without Custom Handling

With `SimpleElementVisitor14`, you can override:

```java
@Override
protected String defaultAction(Element e, Void unused) {
    return "other:" + e.getKind();
}
```

This is the fallback behavior for known visitor methods whose default implementation delegates to `defaultAction` (e.g., `visitVariable` when un-overridden). If a processor only needs to label known fields without specialized handling, this is concise.

**Do not conclude that `defaultAction` will always catch every future element kind.** When `ElementVisitor` adds a new method, default implementations may route to `visitUnknown`, not automatically to a subclass's `defaultAction`.

### 5.3. `visitUnknown` Is for Elements Without a Matching Visitor Branch

The Javadoc specifies `visitUnknown(Element e, P p)` for cases where Java evolves and the hierarchy gains element kinds unknown to the visitor in use.

Example "log and continue" policy:

```java
@Override
public String visitUnknown(Element e, Void unused) {
    return "unknown:" + e.getKind();
}
```

This is an **implementation snippet inside a visitor**, not a standalone program.

If the processor is merely a statistics or documentation tool, logging a warning and continuing in a controlled way may be reasonable. If the processor is a **validator enforcing safety invariants or a code generator requiring completeness**, swallowing an unknown element and reporting everything valid is wrong.

Stricter policy:

```java
@Override
public String visitUnknown(Element e, Void unused) {
    throw new IllegalStateException(
            "Unsupported element kind: " + e.getKind());
}
```

In production, `processingEnv.getMessager().printMessage(Diagnostic.Kind.ERROR, ..., e)` can report an error anchored to the element rather than aborting with a raw exception.

**Key principle:** a fallback branch must reflect **intentional business policy**, not merely prevent crashes.

### 5.4. Why Does `UnknownElementException` Exist?

The `AbstractElementVisitor6` family defines the default implementation of `visitUnknown(...)` to throw `UnknownElementException`. This mechanism detects that the visitor has not committed to supporting that element kind. If a processor uses an older visitor generation lacking record component support, a record component can hit this path and fail the build.

From a compatibility standpoint, do not wrap the entire processor in `catch (Exception ignored)` to "fix" it. That merely hides errors and produces incomplete results. Upgrade the visitor to match the baseline, override `visitUnknown` with an explicit policy, and test new element kinds.

## 6. Which Visitor Family Should You Choose?

| Visitor family | When to use | Notable behavior |
| --- | --- | --- |
| `SimpleElementVisitor14` | Handling selected kinds with `defaultAction` for known elements. | Includes `visitRecordComponent`; can override `visitUnknown` for unknowns. |
| `ElementScanner14` | Traversing **element trees**, including type parameters, members, and record components. | `scan(e)` recurses per API contract; override and call `super` to continue traversal. |
| `ElementKindVisitor14` | Distinguishing `CLASS`, `ENUM`, `RECORD`, specific variable kinds, and writing per-kind logic. | Provides `visitXyzAsKind`; new kinds may need additional handling. |
| `AbstractElementVisitor14` | Forcing subclasses to implement required methods explicitly without a simple-visitor `defaultAction`. | Suits explicit per-method enforcement; understand `visitUnknown`. |

The numbers in visitor class names represent the **language construct generation** the visitor class was designed to support, not a command requiring the source target to equal that number. For example, `SimpleElementVisitor14` remains a valid API in Java SE 26 and works on JDK 17+.

The hands-on example uses **`SimpleElementVisitor14` and `ElementScanner14`** to demonstrate both behaviors: visiting a single element on demand and scanning child elements.

Do not default to `Preview` classes in production libraries unless preview features are actively managed. Prefer standard non-preview APIs when the problem does not require experimental features.

### Naming Methods Starting with `visit`

The Javadoc of visitor classes warns that future versions may **add new `visit...` methods**. Therefore, subclasses **should not invent custom instance methods starting with `visit`** outside the current contract, as they might accidentally collide with a method added in a later API release.

When overriding an existing method, apply `@Override` so the compiler verifies the signature. For private helpers, pick names like `describeRecord(...)`, `handleField(...)`, or `validateElement(...)` instead of `visitFutureThing(...)`.

## 7. Runnable Java 17+ Example: Processor Handling Classes and Records

The example defines an annotation `@Audit`, an ordinary class, a record, and a processor using **two visitor styles**:

- `SimpleElementVisitor14` classifies `CLASS`, `RECORD`, `FIELD`, and describes the two `RECORD_COMPONENT`s.
- `ElementScanner14` counts the record components actually visited among enclosed elements.
- `visitUnknown` is implemented upfront as a safeguard for unsupported elements. On **JDK 24 with this source fixture**, no future element exists, so `visitUnknown` **is not triggered**; this is normal and stated explicitly so it is not mistaken for having tested an unimplemented future Java construct.

### 7.1. File Structure

```text
compat-demo/
├── processor/
│   └── compat/
│       └── processor/
│           └── CompatibilityProcessor.java
├── src/
│   └── compat/
│       ├── Audit.java
│       ├── Box.java
│       └── Ticket.java
└── out/
    ├── processor/  (created during build)
    └── classes/    (created during build)
```

### 7.2. Annotation `src/compat/Audit.java`

```java
package compat;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface Audit {}
```

`@Target(TYPE)` allows attaching `@Audit` to classes/records. `RetentionPolicy.SOURCE` suffices for compile-time compiler processing; this annotation does not need to be retained in bytecode.

### 7.3. Traditional Class: `src/compat/Box.java`

```java
package compat;

@Audit
class Box {
    String label;
}
```

`Box` is represented by a `TypeElement` of kind `CLASS`. Field `label` has kind `FIELD`. They will pass through `visitType` and `defaultAction` respectively.

### 7.4. Record: `src/compat/Ticket.java`

```java
package compat;

@Audit
record Ticket(String id, int count) {}
```

`Ticket` is a `TypeElement` with `getKind() == RECORD`; `id` and `count` are `RecordComponentElement`s in the record header. Because records have been standard since Java 16, this fixture is valid in Java 17 without `--enable-preview`.

### 7.5. Complete Processor: `processor/compat/processor/CompatibilityProcessor.java`

```java
package compat.processor;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.RecordComponentElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.element.VariableElement;
import javax.lang.model.util.ElementFilter;
import javax.lang.model.util.ElementScanner14;
import javax.lang.model.util.SimpleElementVisitor14;

@SupportedAnnotationTypes("compat.Audit")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class CompatibilityProcessor extends AbstractProcessor {
    private boolean checked;

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (checked || round.processingOver()) return true;

        TypeElement marker = processingEnv.getElementUtils()
                .getTypeElement("compat.Audit");
        List<Element> items = new ArrayList<>(round.getElementsAnnotatedWith(marker));
        items.sort(Comparator.comparing(e -> e.getSimpleName().toString()));

        var visitor = new SimpleElementVisitor14<String, Void>() {
            @Override
            public String visitType(TypeElement e, Void unused) {
                return "type:" + e.getKind();
            }

            @Override
            public String visitRecordComponent(RecordComponentElement e, Void unused) {
                return "record-component:" + e.getSimpleName() + ":" + e.asType();
            }

            @Override
            protected String defaultAction(Element e, Void unused) {
                return "other:" + e.getKind();
            }

            @Override
            public String visitUnknown(Element e, Void unused) {
                return "unknown:" + e.getKind();
            }
        };

        for (Element item : items) {
            System.out.println("item=" + item.getSimpleName()
                    + ",kind=" + item.getKind()
                    + ",visitor=" + item.accept(visitor, null));

            if (item.getKind() == ElementKind.RECORD) {
                TypeElement record = (TypeElement) item;
                System.out.println("components=" + record.getRecordComponents().size());
                for (RecordComponentElement component : record.getRecordComponents()) {
                    System.out.println("visit=" + component.accept(visitor, null));
                }
            } else if (item.getKind() == ElementKind.CLASS) {
                for (VariableElement field : ElementFilter.fieldsIn(item.getEnclosedElements())) {
                    System.out.println("visit=" + field.accept(visitor, null));
                }
            }

            final int[] count = {0};
            new ElementScanner14<Void, Void>() {
                @Override
                public Void visitRecordComponent(RecordComponentElement e, Void unused) {
                    count[0]++;
                    return super.visitRecordComponent(e, unused);
                }
            }.scan(item);

            System.out.println("scanned-components=" + count[0]);
        }
        checked = true;
        return true;
    }
}
```

### 7.6. Build with PowerShell on Windows

From the `compat-demo` directory:

```powershell
New-Item -ItemType Directory -Force out\processor, out\classes | Out-Null

javac --release 17 -d out\processor processor\compat\processor\CompatibilityProcessor.java

javac --release 17 -processorpath out\processor -processor compat.processor.CompatibilityProcessor -proc:only -d out\classes src\compat\Audit.java src\compat\Box.java src\compat\Ticket.java
```

### 7.7. Build with Bash on Linux/macOS

```bash
mkdir -p out/processor out/classes

javac --release 17 -d out/processor \
  processor/compat/processor/CompatibilityProcessor.java

javac --release 17 \
  -processorpath out/processor \
  -processor compat.processor.CompatibilityProcessor \
  -proc:only \
  -d out/classes \
  src/compat/Audit.java src/compat/Box.java src/compat/Ticket.java
```

`-processorpath` and `-processor` select the processor **explicitly**; this works consistently on newer JDKs, especially since JDK 23 changed the default for discovering and running annotation processors. `-proc:only` runs annotation processing without generating `Box.class` or `Ticket.class` from the source fixtures; the goal of this lesson is checking the model and visitors, not running application bytecode.

### 7.8. Exact Verified Output on JDK 24

```text
item=Box,kind=CLASS,visitor=type:CLASS
visit=other:FIELD
scanned-components=0
item=Ticket,kind=RECORD,visitor=type:RECORD
components=2
visit=record-component:id:java.lang.String
visit=record-component:count:int
scanned-components=2
```

Why is the output deterministic?

- `items.sort(...)` sorts by the simple names of `Box` and `Ticket`, rather than assuming an order on the `Set` from `RoundEnvironment`.
- `Box` has one field `label`; `visitVariable` routes to `defaultAction` and returns `other:FIELD`.
- `Ticket` has exactly two record components `id` and `count`; `getRecordComponents()` returns them in declaration order from the record header.
- `ElementScanner14` automatically scans enclosed elements and invokes `visitRecordComponent` twice for `Ticket`, and zero times for `Box`.
- The `javac` command succeeding proves the processor and fixtures are valid; **the output lines prove the important element kinds were actually processed**, rather than just showing a generic green build.

**Note:** the example inspects output manually to demonstrate how it works. In professional CI, include real assertions or expected-result checks rather than only printing logs.

## 8. Analyzing Each Design Choice in the Processor

### 8.1. Why Check `ElementKind.RECORD` Before Calling `getRecordComponents()`?

`getRecordComponents()` is an API on `TypeElement`, yet the list is meaningful only for types declared as records. The branch `if (item.getKind() == ElementKind.RECORD)` confirms that this is a record class, then casts to `TypeElement` and reads the header components.

Do not confuse `RECORD_COMPONENT` with `FIELD`; a record component can relate to synthesized fields/accessors, yet those entities are distinct elements in the model. Be clear on whether the task inspects the record header or actual fields.

### 8.2. Why Use `SimpleElementVisitor14` Instead of a Chain of `if (kind == ...)`?

A visitor separates handling logic by **model kind** and dispatches automatically from `Element.accept(...)`. It distinguishes:

- `visitType` for class/record/enum/interface as `TypeElement`;
- `visitRecordComponent` for record components;
- `defaultAction` for known kinds without a dedicated handler, such as `FIELD` in the demo;
- `visitUnknown` for the compatibility branch covering unrecognized element kinds.

An `if` or `switch` chain is not wrong, yet you must maintain every branch manually. For processors evolving alongside JDK releases, visitors usually express the contract more clearly and encourage designing an explicit policy for unknown elements.

### 8.3. Why Is `ElementScanner14` Still Needed?

A visitor usually visits only the **single element** passed to it. To walk child elements, you must traverse explicitly or use a scanner. `ElementScanner14` scans type parameters, enclosed elements, and parameters per each method's contract.

In the demo, the scanner does not rely on knowing how many synthesized fields or accessors a record contains; it solely counts **visits to `RecordComponentElement`**.

When overriding a scanner method while still wanting to descend into children, call `super.visitXyz(e, p)`. Accidentally omitting the `super` call can stop scanning at a node without any error, silently losing data.

### 8.4. Do Not Assume `visitUnknown` Ran Just Because It Is Overridden

The fixture contains only kinds known to Java 17+ (`CLASS`, `FIELD`, `RECORD`, `RECORD_COMPONENT`). Output **has no `unknown:...` line**. This does not make the override useless: it defines the policy when a new kind appears in the future.

An integration test for a **truly new kind** can only be run once a compiler/JDK provides that kind. You cannot claim compatibility with a nonexistent construct merely by invoking `visitUnknown` manually.

## 9. How to Avoid "False Compatibility" from Default Branches?

A processor that runs without crashing yet silently skips business rules can still introduce bugs.

Hypothetical example: a checker requires every DTO declaration to carry `@Validated`. If it only looks for `ElementKind.CLASS`, then after the project adds:

```java
record RequestDto(String name) {}
```

`RequestDto` may go unchecked even though the build passes. **No exception is thrown**, yet validation is skipped.

A clean design splits the requirement into two parts:

1. **Valid target type scope:** ordinary class, record, enum...? Decide by business rules. Some validations apply to all declaration types, others only to classes.
2. **Currently supported code scope:** has the processor implemented handling for all those kinds? If not, emit a diagnostic or reject unsupported constructs rather than letting them pass.

Illustrative helper for Java 17+:

```java
static boolean supportsDtoKind(ElementKind kind) {
    return kind == ElementKind.CLASS
            || kind == ElementKind.RECORD;
}
```

This is a **helper snippet**, not a complete processor. If the rule genuinely allows records, the code should actively support them rather than letting `defaultAction` ignore them.

On JDK 19+, convenience helpers like `ElementKind.isClass()` exist, yet that API is not in the example's Java 17 baseline; choose according to the version the processor must compile against.

### Do Not Use `defaultAction` to Declare Everything Valid

A visitor doing:

```java
@Override
protected Boolean defaultAction(Element e, Void unused) {
    return true;
}
```

can be very dangerous in a validator if `true` means "checked and passed". It conflates "not in target scope" with "verified valid" into a single state.

A better design uses a distinct classification result such as `HANDLED`, `NOT_APPLICABLE`, `UNSUPPORTED`, or an object carrying diagnostics. When validating new kinds is required, turn `UNSUPPORTED` into a warning or error instead of treating it as passing.

## 10. Strategy for `switch (ElementKind)` When the Enum Expands

The Javadoc explicitly states that enum constants may be added to `ElementKind`. Therefore, code like:

```java
switch (element.getKind()) {
    case CLASS:
        validateClass(element);
        break;
    case RECORD:
        validateRecord(element);
        break;
    default:
        reportUnsupported(element);
}
```

is an **illustrative pattern**, where helpers `validateClass`, `validateRecord`, and `reportUnsupported` belong to the application; this snippet **does not run standalone**. The `default` branch avoids assuming every current and future kind has an explicit `case`.

With Java 17+ switch expressions, states can be expressed clearly:

```java
static String classify(ElementKind kind) {
    return switch (kind) {
        case CLASS -> "ordinary-class";
        case RECORD -> "record";
        case ENUM -> "enum";
        default -> "unsupported:" + kind;
    };
}
```

When `ElementKind` gains a constant in the future, the `default` branch produces an intentional result. Still, if the application treats `unsupported` as success, business checks remain skipped; decide explicitly how to react to that state.

**Note:** even when enum-switch code compiles and runs on a new JDK, handling the **exact semantics** of a new kind still requires implementation and testing. Binary compatibility or avoiding crashes does not equate to functional compatibility.

## 11. What Should Be Tested When Upgrading the Compiler?

Do not merely run `javac -version` and recompile the processor. Run a test matrix covering the relevant source levels and Java features:

| Case | Fixture | What to verify |
| --- | --- | --- |
| Ordinary class | `class Box { String label; }` | Processor recognizes `CLASS` and traverses fields properly. |
| Enum | `enum State { READY, DONE }` | If enums are in scope, do not check only `CLASS`. |
| Annotation interface | `@interface Marker {}` | If processing annotation declarations, identify `ANNOTATION_TYPE`. |
| Module | `module example.module { ... }` | If module-aware compilation is supported, do not skip `MODULE`. |
| Record | `record Ticket(String id, int count) {}` | Processor recognizes `RECORD` and inspects the record header properly. |
| Record component | `id`, `count` | Visitor/scanner properly visits `RecordComponentElement`. |
| Binding variable | Pattern binding in supported source | If analyzing variables through the compiler model, handle `BINDING_VARIABLE` when encountered. |
| New kind in future JDK | Fixture using new source syntax, once available | `visitUnknown`/unsupported policy works; neither crashes nor silently passes. |
| Multiple processing rounds | Processor generates new source and runs next round | Does not double-count, skip elements, or retain stale state. |
| New source level | Supported `--release <supported>` | Supported source version tested; compatibility warnings not ignored. |

Tests need **both positive and negative assertions**. For example, for a record with two components, assert **exactly two record component visits**, not merely that `javac` threw no exceptions.

You can test at two levels:

- **Unit tests** for `ElementKind` classification helpers, `HANDLED/UNSUPPORTED` policies, and diagnostic formatting.
- **Integration tests** actually launching `javac` with processor path, source fixtures, and assertions on results/diagnostics/outputs; this catches real dispatcher/visitor and compiler-model issues.

Test on the JDKs your application supports and the source levels your processor **declares** it supports. A new element kind may appear on a newer compiler while not appearing under an older `--release`; keep both the host JDK and source target dimensions explicit.

## 12. `@SupportedSourceVersion` and Warnings When Upgrading the JDK

In the example:

```java
@SupportedSourceVersion(SourceVersion.RELEASE_17)
```

the processor declares support for Java 17 source. If a newer `javac` compiles a newer source version, it may emit a warning that the processor's supported source version is lower than the current source version.

Do not fix this merely by bumping the annotation to a newer version without testing. Updates should rest on verified **source fixtures and handling logic for new elements**.

Another API option is:

```java
@Override
public SourceVersion getSupportedSourceVersion() {
    return SourceVersion.latestSupported();
}
```

This is a **customization snippet**, not a complete program. It reports the latest version fully supported by the current execution environment; it **does not** mean your processor automatically understands every new `ElementKind` or Java syntax. Use it only when your compatibility policy truly permits it and tests confirm it.

For compiler tooling libraries intended for long-term release, a safer workflow is:

1. Document the minimum JDK to run the processor and supported source versions.
2. Add test fixtures for constructs introduced by new source levels.
3. Run the test suite on the new JDK before advertising support for that version.
4. If the analyzer does not yet support an important new kind, emit an actionable warning/error instead of marking it as passing.
5. Update support metadata after fixing and testing.

**Additional note:** On JDK 23+, annotation processing requires explicit activation configuration, such as specifying `-processor` as in the example. Without enabling the processor, CI can produce a **false green** because the compiler simply compiles the sources without ever running your validator. Always verify that the processor actually executed.

## 13. Declaration Model vs. Full AST

`javax.lang.model.element` represents **declarations** in the compilation model; it is not a standard API covering every statement/expression construct such as `if`, `switch`, lambda bodies, or pattern expressions.

Therefore:

- `ElementKind.BINDING_VARIABLE` represents a variable kind that may be provided by the model, yet this does not imply every expression/pattern in a program appears as a child of `TypeElement.getEnclosedElements()`.
- When the task requires detailed *syntax/AST* analysis, you may need the Compiler Tree API `com.sun.source.tree` and `com.sun.source.util` in `jdk.compiler`, with its own contract and packaging requirements.
- Do not try to "fix" the absence of an `Element` by forcing a scanner through statements that the element model does not promise to represent.

This lesson focuses on **compatibility of processors using the standard declaration model**; switching to AST analysis is a separate design concern.

## 14. Handling Unknown Elements for Two Product Categories

### Statistics/Documentation Tools: Continue with a Warning

A tool that only reports declaration counts might write:

```java
@Override
public String visitUnknown(Element e, Void p) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.WARNING,
            "Skipped unsupported element kind: " + e.getKind(), e);
    return "unsupported:" + e.getKind();
}
```

This is a **snippet added to a processor**, requiring `import javax.tools.Diagnostic`. It does not make the compiler understand the new element; it records it and avoids silently skipping it.

### Strict Code Generators/Validators: Reject Missing Support

If a processor must guarantee every DTO was validated, it can use:

```java
@Override
public String visitUnknown(Element e, Void p) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR,
            "Cannot validate unsupported element kind: " + e.getKind(), e);
    return "unsupported:" + e.getKind();
}
```

In Java annotation processing, emitting `Diagnostic.Kind.ERROR` causes compilation to fail under the compiler workflow. It alerts developers that the processor must be updated when an unsupported language construct is introduced.

Do not use a single policy for every library; the choice depends on the impact of missing an element. **What is mandatory is documenting the policy and testing it.**

## 15. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Processor throws `UnknownElementException` | Visitor does not handle a new kind; default `visitUnknown` throws. | Use a visitor matching your baseline and implement an explicit unknown strategy. |
| Records are not validated despite green build | Code checks only `ElementKind.CLASS`. | Add `RECORD` when business rules apply to records. |
| Counting record headers via `fieldsIn(...)` gives unexpected results | Fields and record components are distinct model elements. | Use `TypeElement.getRecordComponents()`, `RecordComponentElement`, or an appropriate scanner. |
| Scanner misses record components | Using an older visitor/scanner generation or overriding without calling `super`. | Use `ElementScanner14` with proper traversal; assert visited node count. |
| An element-classifying `switch` misses a new kind | Assuming enum constants never change. | Provide a `default` reporting unsupported, then add real branches when needed. |
| `defaultAction` makes a validator pass everything | Conflating "not checked" with "verified". | Return explicit `HANDLED` / `UNSUPPORTED` statuses or emit diagnostics. |
| `accept(visitor)` fails to compile | `Element.accept` requires the extra parameter `P`. | Use `element.accept(visitor, null)` when `P=Void`, or `visitor.visit(element)`. |
| Fails on JDK 17 calling new `ElementKind` helpers | Selected an API introduced in Java 19+. | Keep the right baseline; use `ElementKind.RECORD`/`CLASS` for Java 17 code. |
| Newer compiler warns about old supported source version | `@SupportedSourceVersion` is lower than source being compiled. | Test with the new source level, then update policy/metadata when verified. |
| Processor does not run on JDK 23+ | Build does not activate annotation processing explicitly. | Configure processor path and processor name; assert output/diagnostics confirming execution. |
| Thinking future kinds are tested because `visitUnknown` exists | Current fixtures do not contain nonexistent kinds. | Test existing kinds, retest on new JDKs when released, and state clearly that future kinds are unverified. |
| Checking `Element` object classes with `instanceof` for every kind | Implementations may implement multiple element subinterfaces. | Prefer `getKind()`/model visitors. |

## 16. Processor Review Checklist Before Upgrading Java

1. **Support documentation:** define the processor's minimum JDK baseline and advertised source levels.
2. **Current APIs:** use `javax.lang.model`, `SimpleElementVisitor14`, `ElementScanner14`, and `ElementKind` per current Javadoc.
3. **Validation scope:** decide whether `CLASS`, `ENUM`, `RECORD`, `ANNOTATION_TYPE`, `MODULE`, and `RECORD_COMPONENT` apply to your rules.
4. **Meaningful fallbacks:** `defaultAction` for known-but-unhandled; `visitUnknown` for unknowns; never default unsupported constructs to valid.
5. **Avoid method name collisions:** do not define custom instance helpers starting with `visit` in visitor subclasses; use `@Override` when overriding API methods.
6. **Traversal:** verify `ElementScanner14` reaches all nodes of interest and keep `super.visitXyz` when descending further.
7. **Test at least one record:** verify type kind `RECORD` and the exact count of `RECORD_COMPONENT`s, not only ordinary classes.
8. **Diagnostics:** when unsupported elements affect correctness, emit `WARNING` or `ERROR` appropriately, attached to the `Element` when possible.
9. **Do not confuse versions:** `--release` sets the source target; `@SupportedSourceVersion` declares processor capability; `latestSupported()` does not guarantee compatibility by itself.
10. **Processor actually runs:** verify explicit `-processor`/processor path to avoid false-green builds caused by disabled processing.
11. **Multi-JDK testing:** run across the supported compiler/toolchain matrix, adding fixtures whenever Java introduces new constructs.
12. **Do not overuse preview:** enable preview only when required and when compiler versions, feature flags, and release lifecycles are controlled.

## 17. Self-Check Questions

**1.** A processor previously used only `if (e.getKind() == ElementKind.CLASS)`. What happens with `record Ticket(...)`?

**Answer:** `Ticket` has kind `RECORD`, so it is skipped by the `CLASS` branch. The build may still succeed while validation misses data.

**2.** Are `defaultAction` and `visitUnknown` synonymous?

**Answer:** No. `defaultAction` serves known visit methods without custom overrides in simple visitors; `visitUnknown` handles elements unrecognized by the visitor's contract, typically when the language model expands.

**3.** When a `SimpleElementVisitor14` does not override `visitRecordComponent`, does it necessarily throw an error on today's record components?

**Answer:** No. `SimpleElementVisitor14` already has `visitRecordComponent`, whose default implementation calls `defaultAction`. On older visitors lacking support for this construct, dispatch may route to `visitUnknown`. Do not conflate all visitor classes or versions.

**4.** Does `ElementScanner14` print all record components simply by calling `scan(record)`?

**Answer:** The scanner contains traversal logic for child elements and knows `RecordComponentElement`. However, if a subclass overrides a method breaking traversal, or lacks printing/counting logic, expected output will not appear. Verify with assertions on counts and actual visited nodes.

**5.** Why is `@SupportedSourceVersion(RELEASE_17)` not a promise of Java 26 support?

**Answer:** It declares the source version the processor claims to support. Supporting Java 26 requires verifying handling of relevant structures and updating metadata/logic once tested.

**6.** What is appropriate for a safety-checking processor when it encounters an unsupported new kind?

**Answer:** It must not automatically pass it. Emit an `ERROR` diagnostic or reject explicitly, and update the processor and tests before claiming support.

**7.** When Java adds an enum constant to `ElementKind`, can you assume a `switch` needs no fallback branch?

**Answer:** No. Have an explicit fallback/unsupported policy, and add explicit handling when business logic needs to support the new kind.

**8.** Does `record` code require `--enable-preview` in Java 17?

**Answer:** No. Records have been a standard feature since Java 16 and work with `--release 17` in the example.

**9.** Can you claim to have tested all future element kinds by calling `visitor.visitUnknown(currentElement, null)`?

**Answer:** No. Calling the method manually only proves the fallback branch executes; it does not verify compiler dispatch or behavior when a real new construct is introduced. Integration tests with a JDK providing the new construct are required.

## Official Documentation Still Actively Maintained

- [Oracle Java SE 26 — `Element`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Element.html): `getKind()`, `accept(...)`, declaration kinds, and warnings about `instanceof`.
- [Oracle Java SE 26 — `ElementKind`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/ElementKind.html): enum kinds and potential future constants.
- [Oracle Java SE 26 — `ElementVisitor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/ElementVisitor.html): dispatch and `visitUnknown`.
- [Oracle Java SE 26 — `SimpleElementVisitor14`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/SimpleElementVisitor14.html): `defaultAction` and `visitRecordComponent`.
- [Oracle Java SE 26 — `ElementScanner14`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/ElementScanner14.html): scanning child elements, supporting record components.
- [Oracle Java SE 26 — `ElementKindVisitor14`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/ElementKindVisitor14.html): visitor branching by kind.
- [Oracle Java SE 26 — `TypeElement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/TypeElement.html): `getRecordComponents()` and the record model.
- [Oracle Java SE 26 — `AbstractElementVisitor6`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/AbstractElementVisitor6.html): how default `visitUnknown` detects unknown elements.
- [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): default change for enabling annotation processing.

**Key takeaway:** When the compiler adds a new declaration kind, processors can **crash** or **silently drop data without errors**. Compatible design requires the right visitor/scanner generation, `defaultAction` and `visitUnknown` fallbacks with clear business policies, `ElementKind` checks that do not assume immutability, and real tests with new constructs on every supported JDK.