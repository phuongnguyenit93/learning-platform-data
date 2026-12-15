# Visitors and Traversing the Model by Element Kind

## 1. The Problem: Reading a Java Structure with Many Declaration Kinds

In annotation processing, the compiler provides the **`javax.lang.model`** model consisting of many kinds of `Element`: modules, packages, classes/interfaces/records, fields, methods, constructors, record components, type parameters... A processor that wants to validate or generate code from these declarations must answer two questions:

1. **When encountering an element, how should it be handled according to its element kind?** For example, `TypeElement` is handled differently from `ExecutableElement`.
2. **How do we descend from a root element into its enclosed elements?** For example, from a record down to its record components, fields, constructors, and methods; from a method down to its parameters.

Java provides two built-in kinds of tools that must be distinguished:

- **Visitor** implements `ElementVisitor<R, P>` and is invoked by an `Element` via `accept(visitor, parameter)`. A visitor **branches by element kind**; by itself it **does not recursively traverse all child elements by default**.
- **Scanner** such as `ElementScanner14<R,P>` is both a visitor and has `scan(...)` and `visitXyz(...)` methods that automatically traverse related child elements per the scanner's contract. A scanner is suitable when **traversal** across the declaration tree is needed.

Key point: **A Visitor decides what to do at a node; a Scanner decides what to do at the node and can continue descending to inner nodes.**

~~~text
RoundEnvironment.getElementsAnnotatedWith(@Inspect)
                 |
                 v
            Root Element
                 |
        +--------+--------+
        |                 |
        v                 v
 element.accept(...)   scanner.scan(...)
        |                 |
  dispatches to      dispatches to visitXyz
    visitType             |
      ...                 v
                    scan enclosed elements
                          |
                    +-----+-----+
                    |           |
              visitExecutable  visitRecordComponent
                    |           |
                 scan params    scan enclosed
~~~

This is the **declaration model**, not an AST of Java expressions or statements. A scanner does not automatically descend into every `if`, `return`, method call, or branch inside a method body. When AST traversal is needed, use the Compiler Tree API (`com.sun.source.tree`/`Trees`, in `jdk.compiler`) with its own rules.

## 2. Understanding `ElementVisitor<R,P>` and `Element.accept(...)` Properly

The central interface is `javax.lang.model.element.ElementVisitor<R,P>`. Its two generic parameters mean:

- **`R`:** the return type of the `visitXyz` methods. For example, `String` for node descriptions, `Boolean` for checks, or `Void` if only recording side effects.
- **`P`:** the additional parameter type passed into each visit call. For example, configuration, warning lists, indentation level, or a context object; use `Void` if unused.

Representative methods:

~~~java
R visitType(TypeElement e, P p);
R visitExecutable(ExecutableElement e, P p);
R visitVariable(VariableElement e, P p);
R visitRecordComponent(RecordComponentElement e, P p);
R visitPackage(PackageElement e, P p);
R visitModule(ModuleElement e, P p);
R visitTypeParameter(TypeParameterElement e, P p);
R visitUnknown(Element e, P p);
~~~

These signatures are an **API summary**, not a complete Java interface to copy and compile. `ElementVisitor` also has `visit(...)` overloads and other required methods.

Given an `Element e`:

~~~java
String label = e.accept(myVisitor, null);
~~~

The compiler model dispatches the call to the appropriate visitor method, such as `visitType(TypeElement, P)` when `e` is a type declaration. You can also call `myVisitor.visit(e)`, since base visitor classes provide that convenience method.

**Do not use `instanceof` against model implementation classes to classify all nodes.** The `Element` Javadoc notes that an implementation may have a single object implement multiple interfaces. Using a visitor and/or `getKind()` is the approach specifically designed for this model.

### 2.1. Dispatch by Interface Is Not Identical to `ElementKind`

`visitType(TypeElement, P)` is invoked for several kinds of type declarations such as `CLASS`, `INTERFACE`, `ENUM`, `ANNOTATION_TYPE`, and **`RECORD`**. There is no `visitRecord(TypeElement, ...)` method in `ElementVisitor`.

To check specifically whether a type is a record:

~~~java
@Override
public String visitType(TypeElement e, Void p) {
    return e.getKind() == ElementKind.RECORD ? "RECORD" : "OTHER_TYPE";
}
~~~

This is a **snippet inside a subclass of `SimpleElementVisitor14<String,Void>`**, requiring imports `ElementKind` and `TypeElement`. In the complete program below, a similar visitor returns `e.getKind().name()`.

If you want dispatch per **`ElementKind` value** instead of per `Element` interface, `ElementKindVisitor14<R,P>` provides branches such as `visitTypeAsRecord(...)`, `visitTypeAsClass(...)`, and `visitVariableAsField(...)`. That is another option; do not confuse it with `ElementScanner14`, which traverses recursively.

## 3. How to Choose Among Visitor and Scanner Families?

| Class / API | Default behavior | When to use |
| --- | --- | --- |
| `ElementVisitor<R,P>` | Visit contract, no traversal implementation | When defining an entire visitor from scratch |
| `SimpleElementVisitor14<R,P>` | Most `visitXyz` methods call `defaultAction(...)` | When **handling a single node** with a few overrides |
| `ElementKindVisitor14<R,P>` | Branches by specific `ElementKind` | When distinguishing record/class/interface or field/parameter |
| `ElementScanner14<R,P>` | Automatically scans child elements in `visitXyz` | When **walking from a root through the declaration tree** |
| `ElementFilter` | Filters element collections by kind (methods, fields, types, record components...) | When extracting one member kind without needing a custom visitor |
| `TypeVisitor<R,P>` / `SimpleTypeVisitor14`, `TypeKindVisitor14` | Traverses **`TypeMirror`**, not `Element` | When distinguishing declared types, arrays, wildcards, type variables... |

`SimpleElementVisitor14` and `ElementScanner14` are **current** APIs with record support, usable on Java 17+. The number `14` is the visitor generation name; it **does not mean** you must enable Java 14 preview features. Records have been an official Java feature since Java 16.

When building a processor running on Java 17+ that needs record components, `*Visitor14` / `*Scanner14` are the compatible choice. For newer Java features appearing in later versions, consult the Javadoc of the chosen visitor and test when upgrading the JDK; do not assume older visitors handle element kinds that did not exist when they were designed. `*Preview` classes are not appropriate by default for documentation or production code that does not use preview features.

### 3.1. `SimpleElementVisitor14`: Targeted Handling and Fallback

A small subclass:

~~~java
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.SimpleElementVisitor14;

final class TypeNameVisitor extends SimpleElementVisitor14<String, Void> {
    TypeNameVisitor() {
        super("NOT_A_TYPE");
    }

    @Override
    public String visitType(TypeElement type, Void ignored) {
        return type.getQualifiedName().toString();
    }
}
~~~

Class `TypeNameVisitor` is a **template you can place in a Java project** (invoked from a program/compiler processing context), not an application with `main`. `super("NOT_A_TYPE")` sets the `defaultAction` return value for un-overridden element kinds. There is no traversal: calling `e.accept(new TypeNameVisitor(), null)` on a `TypeElement` only returns that type's description, **without automatically visiting each method or field inside the type**.

`SimpleElementVisitor14` has `visitRecordComponent(...)` supporting record components. Unless overridden, it calls `defaultAction(...)` like other known kinds. For future declaration kinds unknown to the current visitor, review `visitUnknown(...)` behavior (it may throw `UnknownElementException` if the default behavior is kept).

### 3.2. `ElementScanner14`: A Visitor with Default Traversal

`ElementScanner14` extends the `ElementScanner6/7/8/9` lineage, adding behavior for records and related elements. It provides:

~~~java
R scan(Element element, P p);
R scan(Iterable<? extends Element> elements, P p);
R scan(Element element);  // equivalent to scan(element, null)
~~~

These are **abbreviated API signatures**. `scan(element, p)` calls `element.accept(this, p)`; overridden `visitXyz(...)` methods can call `super.visitXyz(e, p)` to continue traversal.

Key scanner behaviors:

- `visitType`: traverses type parameters (if any), then elements enclosed inside the type.
- `visitExecutable`: traverses type parameters of the method/constructor (if any), then parameters.
- `visitRecordComponent`: traverses elements enclosed in the record component per the model.
- `visitPackage` / `visitModule`: traverses appropriate elements per scanner contract and model environment.
- `scan(Iterable, ...)`: visits each element in the passed iterable in turn.

**Scope warning:** `scan(packageElement)` or `scan(moduleElement)` can traverse a huge number of elements and is unsuitable when a processor only needs annotated classes. Start from the narrow root set provided by `RoundEnvironment.getElementsAnnotatedWith(...)`.

**Result warning:** `scan(Iterable, ...)` does not automatically combine `R` by summing or collecting into a list. For aggregation tasks, `Void` with a collector/list on the visitor instance (or a context object `P`) is typically used. When aggregating `R` values is required, implement the combination explicitly instead of relying on the default return value.

## 4. Calling `super.visitXyz(...)` Decides Whether You Continue Descending

A scanner override can perform work **before traversing children**:

~~~java
@Override
public Void visitType(TypeElement type, Void p) {
    lines.add("TYPE " + type.getQualifiedName());
    return super.visitType(type, p);
}
~~~

This is a **snippet inside a subclass of `ElementScanner14<Void,Void>`** with a `List<String> lines` field. Calling `super.visitType(type, p)` is vital because it continues scanning type parameters and elements inside the type.

Conversely, if overridden as:

~~~java
@Override
public Void visitType(TypeElement type, Void p) {
    lines.add("TYPE " + type.getQualifiedName());
    return null;
}
~~~

The scanner records that type yet **does not automatically traverse child elements from this call**. This may be intentional when stopping at a type boundary; if unintentional, it is a bug that drops data during traversal.

To perform **postorder** traversal, place processing work **after** `super.visitType(type, p)`:

~~~java
@Override
public Void visitType(TypeElement type, Void p) {
    super.visitType(type, p);
    lines.add("DONE " + type.getQualifiedName());
    return null;
}
~~~

All three snippets **illustrate traversal control**, not three complete versions of the same class. Choosing preorder vs. postorder matters when code generation depends on enclosed members.

An example using `P` to pass **depth**:

~~~java
final class DepthScanner extends ElementScanner14<Void, Integer> {
    @Override
    public Void visitType(TypeElement type, Integer depth) {
        System.out.println(" ".repeat(depth) + type.getSimpleName());
        return super.visitType(type, depth + 1);
    }
}
// In processor: new DepthScanner().scan(rootType, 0);
~~~

This snippet can be embedded in a processor (importing `ElementScanner14`, `TypeElement`). `P` carries context down `scan` calls; however, it does not automatically indent every node by another level unless the relevant overrides increment `depth` appropriately. `System.out` is used here for illustration; **real processors should use `Messager`** to emit diagnostics.

## 5. Which Roots Should Be Scanned and How?

There are three common starting points:

1. **Annotated roots:** `round.getElementsAnnotatedWith(SomeAnnotation.class)`. Useful when only annotated declarations are needed; bounds scope and easily avoids scanning an entire module.
2. **Round root elements:** `round.getRootElements()`. Useful when inspecting compilation units appearing in the current round; do not assume it means "every class/JAR in the project".
3. **Type looked up from `Elements`:** `processingEnv.getElementUtils().getTypeElement("a.b.C")`. Useful when needing a specific declaration from source/classpath/module path; check for `null` before scanning.

In multi-round annotation processing, **the same processor can receive multiple `process(...)` calls**. If aggregating across the entire batch, manage the fact that elements may need attention across rounds and prevent duplicate resource generation. In the Section 7 example, the processor only emits diagnostics for annotated roots of the current round without generating code, keeping the logic simpler.

**Do not assume `ElementScanner14` follows every edge of the type graph.** Traversing **nested declarations** differs from traversing **supertypes** or type arguments. To trace inheritance/generic structure, obtain a `TypeMirror` and use `Types.directSupertypes(...)`, `getDeclaredType(...)`, or `TypeVisitor` with dedicated logic. Do not treat a declaration-tree scanner as a full type-graph traversal algorithm.

## 6. Complete Java 17+ Example: Visitor Identifying Roots and Scanner Inspecting Record Structure

We build an annotation processor `ModelVisitorProcessor` performing two tasks:

- **`RootLabel extends SimpleElementVisitor14<String,Void>`**: handles **one root**, returning `RECORD` when the declaration is a record or `CLASS` when it is a class. For other roots, it returns `OTHER`.
- **`DetailScanner extends ElementScanner14<Void,Void>`**: descends into the record, collecting the type name, record components, and a `summary()` method. Items are sorted so diagnostics have a deterministic order.
- The processor rejects `@ShowModel` on an ordinary class with `ERROR` and accepts records with `NOTE`.

This lesson simultaneously demonstrates **visitor = dispatch** and **scanner = traversal** on the real declaration model, **without** entering method bodies.

### 6.1. Directory Structure

~~~text
visitor-demo/
└── src/
    └── demo/
        ├── ShowModel.java
        ├── ModelVisitorProcessor.java
        ├── Invoice.java
        └── InvalidType.java
~~~

Directories `build/processor` and `build/classes` are created when running the commands.

### 6.2. Annotation: `src/demo/ShowModel.java`

~~~java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface ShowModel {}
~~~

The annotation has `@Target(TYPE)` so it can be placed on type declarations; the processor **further restricts** it so only records are allowed. `RetentionPolicy.SOURCE` suits metadata needed only at compile time.

### 6.3. Complete Processor: `src/demo/ModelVisitorProcessor.java`

~~~java
package demo;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.ExecutableElement;
import javax.lang.model.element.RecordComponentElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.ElementScanner14;
import javax.lang.model.util.SimpleElementVisitor14;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.ShowModel")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class ModelVisitorProcessor extends AbstractProcessor {
    private static final class RootLabel
            extends SimpleElementVisitor14<String, Void> {
        RootLabel() {
            super("OTHER");
        }

        @Override
        public String visitType(TypeElement e, Void unused) {
            return e.getKind().name();
        }
    }

    private static final class DetailScanner
            extends ElementScanner14<Void, Void> {
        private final List<String> lines = new ArrayList<>();

        @Override
        public Void visitType(TypeElement e, Void unused) {
            lines.add("TYPE " + e.getQualifiedName() + ":" + e.getKind());
            return super.visitType(e, unused);
        }

        @Override
        public Void visitRecordComponent(
                RecordComponentElement e, Void unused) {
            lines.add("COMPONENT " + e.getSimpleName() + ":" + e.asType());
            return super.visitRecordComponent(e, unused);
        }

        @Override
        public Void visitExecutable(ExecutableElement e, Void unused) {
            if (e.getKind() == ElementKind.METHOD
                    && e.getSimpleName().contentEquals("summary")) {
                lines.add("METHOD summary:" + e.getReturnType());
            }
            return super.visitExecutable(e, unused);
        }

        List<String> results() {
            Collections.sort(lines);
            return lines;
        }
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) {
            return true;
        }

        for (Element element :
                round.getElementsAnnotatedWith(ShowModel.class)) {
            String rootKind = element.accept(new RootLabel(), null);
            if (!"RECORD".equals(rootKind)) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@ShowModel needs a record", element);
                continue;
            }

            DetailScanner scanner = new DetailScanner();
            scanner.scan(element);
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.NOTE, "ROOT " + rootKind, element);
            for (String line : scanner.results()) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.NOTE, "VISIT " + line, element);
            }
        }
        return true;
    }
}
~~~

**Detailed explanation:**

- `RootLabel` does not traverse children. `element.accept(new RootLabel(), null)` dispatches the root element to `visitType` if it is a `TypeElement`; the method returns `e.getKind().name()`. A record returns `RECORD`, while a normal class returns `CLASS`.
- `new RootLabel()` creates a visitor **for a single dispatch**. It passes `super("OTHER")` so other element kinds receive the fallback `OTHER`.
- `DetailScanner.scan(element)` performs the **traversal** step. Upon encountering the root record, the scanner's `visitType` records a `TYPE` line and calls `super.visitType(...)` to enter its members.
- `visitRecordComponent` captures components such as `code` and `quantity`, recording their exact `String` / `int` types. `super.visitRecordComponent(...)` preserves scanning of enclosed elements if provided by the model.
- `visitExecutable` is invoked for methods/constructors reached by the scanner. Because only the `summary()` method is needed, the example explicitly filters for `ElementKind.METHOD` and name `summary`, without relying on how many generated/implicit methods, accessors, or constructors the compiler exposes.
- `Collections.sort(lines)` only changes the **reporting order**, not the actual order in which the scanner traversed nodes. This keeps descriptive output deterministic and easy to test.
- `Messager.printMessage(..., element)` attaches diagnostics to the root declaration in the source file. `Diagnostic.Kind.NOTE` allows compilation to continue; `ERROR` fails the build for invalid cases.
- `@SupportedSourceVersion(RELEASE_17)` matches `javac --release 17` in the hands-on steps. `return true` means the processor claims the received annotation, **not** that every case is valid.

### 6.4. Valid Record: `src/demo/Invoice.java`

~~~java
package demo;

@ShowModel
public record Invoice(String code, int quantity) {
    public String summary() {
        return code + "=" + quantity;
    }

    public static void main(String[] args) {
        System.out.println(new Invoice("A1", 3).summary());
    }
}
~~~

The record has two components and a `summary()` method declared by the author. `main(...)` merely proves that the target program compiles and runs. The processor does not open or inspect the body of `summary()`.

### 6.5. Invalid Type for Testing: `src/demo/InvalidType.java`

~~~java
package demo;

@ShowModel
public class InvalidType {
}
~~~

`@ShowModel` is allowed on types by `@Target(TYPE)`, yet the processor requires **it must be a record**. Hence this source will be rejected by `ModelVisitorProcessor`.

### 6.6. Compile the Processor and Run the Passing Test

From the `visitor-demo` root directory, create the directories on Linux/macOS:

~~~sh
mkdir -p build/processor build/classes
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/processor,build/classes | Out-Null
~~~

Then use the same command sequence across operating systems (each option uses a single directory path):

~~~sh
javac --release 17 -d build/processor src/demo/ShowModel.java src/demo/ModelVisitorProcessor.java
javac --release 17 -cp build/processor -processorpath build/processor -processor demo.ModelVisitorProcessor -d build/classes src/demo/Invoice.java
java -cp build/classes demo.Invoice
~~~

**Why split into two compilations?** The compiler must load the processor class `demo.ModelVisitorProcessor` **before** processing `@ShowModel` on `Invoice`. First compile the annotation/processor into `build/processor`; next place them on the classpath and processor path, and enable the processor via `-processor demo.ModelVisitorProcessor`.

The second `javac` step emits the following **NOTE diagnostic messages** in order (verified on JDK 24):

~~~text
ROOT RECORD
VISIT COMPONENT code:java.lang.String
VISIT COMPONENT quantity:int
VISIT METHOD summary:java.lang.String
VISIT TYPE demo.Invoice:RECORD
~~~

These are the **message texts of each diagnostic**, not byte-for-byte full stdout of the `javac` command. Build tools/JDKs/IDEs may also print file paths, line numbers, `Note:` prefixes, or carets. Lines are sorted via `Collections.sort`, so diagnostic message ordering from the processor is deterministic.

**Exact stdout** of `java -cp build/classes demo.Invoice`:

~~~text
A1=3
~~~

This confirms that the processor ran during the build while the `Invoice` program itself runs afterward without needing the processor to execute record logic.

### 6.7. Failure Test: A Type Recognized by the Visitor but Rejected

Run separately (do not combine with the passing test):

~~~sh
javac --release 17 -cp build/processor -processorpath build/processor -processor demo.ModelVisitorProcessor -d build/classes src/demo/InvalidType.java
~~~

The command **is expected to fail** with a non-`0` exit code. Diagnostics include:

~~~text
error: @ShowModel needs a record
~~~

In a terminal, the compiler may also print the file path and caret around the message above. This is not output from a `java` program, but a compiler diagnostic from the negative test. It has been empirically verified that this case is blocked by the processor and `javac` exits with an error status.

## 7. Traversing by Element Kind While Avoiding Over-Reliance on Implicit Structure

In Java source, the compiler may synthesize **implicit** elements or represent members according to model rules. For example, a record has accessors, fields, and constructors associated with its components. If a processor writes:

~~~java
for (Element member : record.getEnclosedElements()) {
    System.out.println(member.getKind() + " " + member.getSimpleName());
}
~~~

the number and breakdown of observed elements may not match **counting the declarations explicitly typed by the programmer**. Therefore, the demo **filters specifically for the method named `summary`** and handles record components with a dedicated visitor.

**`getEnclosedElements()` is not synonymous with `getAllMembers()`.** The default scanner follows containment, whereas `Elements.getAllMembers(TypeElement)` is used when **inherited members** are needed, not only direct enclosed declarations. If the requirement is to check every public method of an implemented interface, scanning enclosed members alone may miss inherited methods.

If you truly only need record components and do not need complex visitor traversal, iterate directly:

~~~java
for (RecordComponentElement c : record.getRecordComponents()) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.NOTE,
            c.getSimpleName() + ":" + c.asType(), c);
}
~~~

This is a **snippet inside a processor**, where `record` is a `TypeElement` already confirmed to have `ElementKind.RECORD`. Choose the simplest path that satisfies the goal: visitors/scanners shine when there are multiple element kinds and a uniform traversal policy is needed, not simply because a project uses annotation processing.

## 8. Difference Between `ElementVisitor` and `TypeVisitor`

The compiler model has **two model families**:

- `Element` / `ElementVisitor`: **declarations** such as classes, records, methods, fields, packages, and modules.
- `TypeMirror` / `TypeVisitor`: **types** such as primitive `int`, array `String[]`, declared type `List<String>`, type variable `T`, and wildcard `? extends Number`.

For instance, inside a processor:

~~~java
TypeMirror type = element.asType();
TypeKind kind = type.getKind();
~~~

This is a **snippet** with imports `javax.lang.model.type.TypeMirror` and `TypeKind`; use it only when `element` has a meaningful corresponding type. Do not use `ElementVisitor.visitType(...)` to process each generic type argument — that is the job of `TypeMirror`/`TypeVisitor`, `DeclaredType.getTypeArguments()`, and `Types` operations.

If you want a visitor for the type model, the following classes exist:

- `SimpleTypeVisitor14<R,P>`: default action for the type model.
- `TypeKindVisitor14<R,P>`: detailed dispatch by `TypeKind`.
- `Types`: compares/infers semantic relationships such as `isSameType`, `isAssignable`, `isSubtype`, `erasure`, `asMemberOf`.

**Never compare `TypeMirror`s by parsing `toString()` strings to check type relationships.** Use `Types`. Visitors/scanners only describe **how to dispatch handling and traversal**; they do not replace type-safe checks under Java's language rules.

## 9. When to Use `ElementFilter` Instead of a Visitor/Scanner?

`ElementFilter` is a utility set for extracting a subset of an `Iterable<? extends Element>`. If the goal is merely "get the methods in a class", you can write:

~~~java
List<ExecutableElement> methods =
        ElementFilter.methodsIn(type.getEnclosedElements());
~~~

The snippet above is a **snippet inside a processor** where `type` is a `TypeElement`; it requires importing `java.util.List`, `ExecutableElement`, `ElementFilter`. It filters only **the passed input**. If `type.getEnclosedElements()` contains only directly declared members, `methodsIn(...)` does not automatically walk inherited members or nested types.

| Goal | Usually appropriate approach |
| --- | --- |
| Only extract methods/fields in one type | `ElementFilter.methodsIn/fieldsIn(...)` |
| Only extract record components of a record | `TypeElement.getRecordComponents()` |
| Handle **one element** by interface kind | `SimpleElementVisitor14` |
| Handle **one element** by specific `ElementKind` | `ElementKindVisitor14` |
| Traverse an entire declaration tree, with pre/postorder | `ElementScanner14` |
| Traverse/check generic structure, type arguments | `TypeVisitor` + `Types` |
| Analyze Java expressions/statements | Compiler Tree API, not `ElementScanner14` |

A processor can combine these approaches. For example, use a scanner to locate nested `TypeElement`s and then call `ElementFilter.methodsIn(...)` on each type, while `Types.isAssignable(...)` validates contract types.

## 10. Attaching Context and Collecting Results in Larger Traversals

### 10.1. `P` for Context, `R` for Result

Suppose you want to produce a JSON report across many nested types; you can use:

- `P = TraversalContext` holding root info, stack, depth state, or processing options.
- `R = Void` when the scanner pushes items into a collector with clear ownership.
- `R = Result` when writing a visitor that combines results returned from child nodes.

When using default `ElementScanner14<R,P>`, **do not assume `scan` over a collection sums or merges multiple `R` results**. Aggregation must be defined by application code. For statistics across nodes, an accumulator list/map is usually clearer.

### 10.2. Do Not Forget Exit Paths and Scopes

For deep scans, define clear rules for entering and exiting a type. For example:

~~~java
@Override
public Void visitType(TypeElement type, VisitContext context) {
    context.enter(type);
    try {
        return super.visitType(type, context);
    } finally {
        context.exit(type);
    }
}
~~~

This is a **design snippet**: `VisitContext` is an **application-defined type** with `enter/exit`, not a built-in Java API class. The `try/finally` pattern illustrates balancing context if scanning throws an exception. If you do not need to track stack/scope, do not add this structure.

### 10.3. Selective Traversal

If you want to skip nested classes when counting only members **of the root**, check `e.getEnclosingElement()` and decide **not to call `super.visitType(...)` on out-of-scope types**. Conversely, when scanning all nested types, call `super.visitType(...)` so the scanner descends further.

Filtering prematurely by `toString()` names can miss nested/anonymous cases. Use `ElementKind`, `NestingKind`, `getEnclosingElement()`, and `Elements.getBinaryName(...)` when identifying elements and relationships.

## 11. Managing Multiple Rounds and Processor Lifecycle

An annotation processor runs over one or more rounds. `RoundEnvironment.getElementsAnnotatedWith(...)` returns only elements matching **the current round**; it does not automatically include every class in the entire project across compilation phases.

Points to remember:

1. `AbstractProcessor.init(ProcessingEnvironment)` is called before `process(...)`; use it to store `Elements`, `Types`, `Filer`, or options for the session.
2. `process(...)` may run multiple times; create a **fresh scanner per root or round** if the collector needs isolated data. The demo creates `new DetailScanner()` per root.
3. `round.processingOver()` indicates the final round; do not attempt to generate additional code to trigger another round.
4. When generating sources with `Filer.createSourceFile(...)`, the compiler may schedule a new round; never create the same output FQN more than once in a processing run.
5. `return true` means the processor **claims the provided annotation types**; it does not guarantee the task succeeded or had no errors.
6. Do not cache `Element` or `TypeMirror` from an old compiler session in static fields across compilations; the model's lifetime is bound to the compilation environment.
7. Do not scan entire root packages/modules on every round if you only need a specific annotation: this risks duplicate results and high overhead.

**Current processor activation:** starting in JDK 23, annotation processing should not be assumed to turn on automatically merely because a processor is on the classpath. Explicitly specify `-processor` and processor path/module path or the corresponding build tool configuration. The example passes `-processor demo.ModelVisitorProcessor` so it works reliably under the new activation rules.

## 12. JDK Compatibility and `*Visitor14`

Number-suffixed classes in `javax.lang.model.util` have existed across Java releases, corresponding to the language level they know how to handle by default.

- **`SimpleElementVisitor14`, `ElementScanner14`, `ElementKindVisitor14`** are suitable APIs for `RECORD`/`RECORD_COMPONENT` elements and work on Java 17+.
- **`SimpleElementVisitor9`, `ElementScanner9`** are not good choices when a processor must handle record components cleanly by default.
- A future element kind may lack a matching branch in an older visitor; the default `visitUnknown(...)` behavior may throw `UnknownElementException`. When raising the Java level, test against the kinds/features your project uses and consider adopting newer visitors when supported by the API.
- **`*VisitorPreview` / `*ScannerPreview`** are preview APIs and should not be used in normal Java 17+ examples or as long-term dependencies when only stable features are required.
- Choose `@SupportedSourceVersion(SourceVersion.RELEASE_17)` when an example processor only commits to Java 17 source. For projects targeting newer source releases, update test targets and support declarations accordingly; do not change the annotation mechanically without testing.

Do not confuse "visitor suffix 14" with "only runs on JDK 14". The suffix reflects the **visitor lineage supporting those language constructs**, not a requirement to run on JDK 14. On JDK 17, records are a standard feature, not preview.

## 13. Common Errors

1. **Using `SimpleElementVisitor14` and expecting it to scan the whole tree:** this class calls `defaultAction` and handles only the visited node. For traversal, use `ElementScanner14` or invoke scans explicitly.
2. **Overriding scanner's `visitType` and forgetting `super.visitType(...)`:** cuts off traversal into members and nested types. Omit `super` only when intentionally stopping the scan.
3. **Using `visitType` to distinguish records from classes without checking `getKind()`:** both are `TypeElement`. Use `ElementKind.RECORD` or `ElementKindVisitor14.visitTypeAsRecord`.
4. **Confusing `RecordComponentElement` with a `VariableElement` field:** record components have their own model. `visitRecordComponent` is not `visitVariable`.
5. **Unbounded scanning of entire packages/modules:** large scope, wasted resources, and easy duplication across rounds. Choose annotated roots or a specific type.
6. **Treating `scan(Iterable)`'s return value as aggregating all nodes:** scanners do not auto-aggregate. Use a collector or write explicit aggregation.
7. **Using `ElementScanner14` to walk subtypes or generic type graphs:** scanners follow declaration containment, not `Types.directSupertypes` or type arguments.
8. **Not distinguishing declared members from inherited members:** `getEnclosedElements` is not a substitute for `Elements.getAllMembers`.
9. **Assuming a record has a fixed hardcoded number of methods:** the compiler model includes record-related members, including synthesized/implicit ones; filter by the contract being checked.
10. **Failing to guard against unknown elements on newer JDKs:** test and update visitors for new features, or handle `visitUnknown` intentionally.
11. **Comparing types via `toString()`:** for type safety use `Types`, not string parsing.
12. **Using reflection on classes currently being compiled:** model objects may not yet have loadable classes in the processor's JVM.
13. **Using `System.out` as the compiler error channel:** use `Messager.printMessage(ERROR, ..., element)` so IDEs/CI point to the source location.
14. **Processor not running due to missing explicit activation:** configure `-processor`/`-processorpath` or build tool annotation processing explicitly.

## 14. Self-Check Questions and Exercises

**Question 1.** You need a function taking an `Element` and returning its type name without traversing children. What should you choose?

**Answer:** `SimpleElementVisitor14<String,Void>` overriding `visitType(...)`, paired with `element.accept(visitor, null)`. Only a visitor is needed, not a scanner.

**Question 2.** Why does overriding `ElementScanner14.visitType(...)` without calling `super.visitType(...)` lose inner record components and methods?

**Answer:** Because `ElementScanner14`'s child traversal logic lives inside `super.visitType(...)`. Without calling it, the override processes the root and stops there.

**Question 3.** `@ShowModel` is placed on an ordinary class; is `visitType` called?

**Answer:** Yes. Ordinary classes and records are both `TypeElement`, so both dispatch to `visitType`. Distinguish them via `e.getKind()`; the demo emits an error if the result is not `RECORD`.

**Question 4.** To verify whether a method accepting a `List<String>` parameter is assignable to another type, should you rely on a scanner or `Types`?

**Answer:** A scanner helps locate the method/parameter; **`Types`** (with the appropriate `TypeMirror`/`DeclaredType`) checks type semantics. The two tools solve different tasks.

**Question 5.** To obtain inherited methods of a class, can you just call `scanner.scan(type)` and assume all of them are visited?

**Answer:** No. A scanner walks enclosed declarations per its contract and does not automatically add inherited members. Use `Elements.getAllMembers(type)` when inherited members are required.

**Question 6.** `ElementScanner14<Void,Void>` visited 10 nodes; does its return value automatically equal 10?

**Answer:** No. `Void` carries no counter, and `scan` does not auto-aggregate. Keep a collector inside the scanner or pass a dedicated context to count.

**Question 7.** If you need to handle a `String[]` or `List<? extends Number>` by type kind, should you use `visitRecordComponent`?

**Answer:** No. Those are types (`TypeMirror`); choose `TypeVisitor`/`TypeKindVisitor14` or `Types`. `RecordComponentElement` is a specific declaration inside a record.

**Question 8.** Why does the demo run on JDK 17+ even though it uses a class named `ElementScanner14`?

**Answer:** `14` denotes the visitor generation supporting those language constructs, including records; the API remains present in current JDKs, and the demo compiles with `--release 17`.

**Summary:** To handle the Java declaration model properly, use **`ElementVisitor`/`SimpleElementVisitor14` to classify a single element** and **`ElementScanner14` to recursively traverse enclosed elements**. Control `super.visitXyz(...)`, `ElementKind`, root scope, and multiple rounds; use `Types` when the problem concerns type relationships, and `Messager` when reporting errors. These are stable Java SE APIs used in modern annotation processing.

### Official Documentation

- [Java SE 26 — Element and `accept(...)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Element.html)
- [Java SE 26 — ElementVisitor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/ElementVisitor.html)
- [Java SE 26 — SimpleElementVisitor14](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/SimpleElementVisitor14.html)
- [Java SE 26 — ElementScanner14](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/ElementScanner14.html)
- [Java SE 26 — ElementKindVisitor14](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/ElementKindVisitor14.html)
- [Java SE 26 — ElementFilter](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/ElementFilter.html)
- [Java SE 26 — TypeVisitor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/TypeVisitor.html)
- [Java SE 26 — RoundEnvironment](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html)
