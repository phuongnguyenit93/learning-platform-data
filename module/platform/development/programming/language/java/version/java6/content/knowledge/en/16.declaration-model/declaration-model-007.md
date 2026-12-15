# Java Declaration Model: AnnotationMirror and AnnotationValue

## Lesson Objectives

In **annotation processing**, a processor needs to read annotations present on a class, interface, method, or other declaration **while the compiler has not yet finished generating bytecode**. Two foundational APIs solve this: **javax.lang.model.element.AnnotationMirror** (representing a present annotation) and **javax.lang.model.element.AnnotationValue** (representing the value of an element inside an annotation).

After this lesson, you will be able to:

1. Understand how to find annotations via **Element.getAnnotationMirrors()**, read the annotation's type, and map from an annotation's declaration method to its value.
2. Distinguish **explicitly written values** from **default values** using **AnnotationMirror.getElementValues()** and **Elements.getElementValuesWithDefaults(...)**.
3. Explain why the map key is **ExecutableElement** and the value is **AnnotationValue**, rather than simply Map<String, Object>.
4. Properly handle all six groups of annotation values: primitive wrappers, String, **TypeMirror** for class literals, **VariableElement** for enum constants, **AnnotationMirror** for nested annotations, and **List<? extends AnnotationValue>** for arrays.
5. Use **AnnotationValueVisitor** / **SimpleAnnotationValueVisitor9** to read data without unsafe casts; understand the limitations of converting an annotation directly into a runtime proxy.
6. Write, compile, and run a Java 17+ annotation processor that writes an annotation value table to a resource, with clear output and `javac` commands.

**Scope:** The standard APIs in module **java.compiler** remain applicable on modern JDKs. The examples target **JDK 17+** and were verified on **OpenJDK 24.0.2 with --release 17**. No external libraries or legacy annotation processing mechanisms are required.

## 1. Annotations Are Declarations, Not Necessarily Runtime Objects

Example of a class using a configuration annotation:

~~~java
@Policy(
    label = "billing",
    handler = java.util.ArrayList.class,
    level = Policy.Level.HIGH)
public final class Job {}
~~~

At compile time, a processor can inspect:

- An annotation named **demo.model.Policy** is present on **demo.app.Job**.
- Elements written directly: **label**, **handler**, **level**.
- Elements using defaults: **meta** and **retries**.
- **handler** is a class literal, yet the referenced class does not necessarily need to be loaded into the processor's JVM.
- **level** is an enum constant, yet the processor's goal is the declaration model, not executing application logic.

Relationships between objects:

~~~text
Element (demo.app.Job)
    │
    └── getAnnotationMirrors()
            │
            ▼
      AnnotationMirror (@demo.model.Policy)
            │
            ├── getAnnotationType(): DeclaredType
            │
            ├── getElementValues():
            │      Map<ExecutableElement, AnnotationValue>
            │      only elements with explicit values
            │
            └── Elements.getElementValuesWithDefaults(...)
                   also returns elements using defaults
                           │
                           ▼
                    AnnotationValue
                           │
                           └── accept(AnnotationValueVisitor)
~~~

Do not equate **AnnotationMirror** with **java.lang.annotation.Annotation**. The former belongs to the compile-time model; the latter is typically used through reflection or annotation proxies at runtime.

## 2. AnnotationMirror: Representation of an Annotation

**javax.lang.model.element.AnnotationMirror** represents an annotation attached to a language model construct. Direct methods:

| API | Return value | Purpose |
| --- | --- | --- |
| **getAnnotationType()** | **DeclaredType** | Type of the annotation, e.g., demo.model.Policy |
| **getElementValues()** | **Map<? extends ExecutableElement, ? extends AnnotationValue>** | Only the elements for which the annotation author supplied explicit values |

Typically, you start from **Element.getAnnotationMirrors()**, then identify the desired annotation via **getAnnotationType().asElement()**:

~~~java
// Illustrative snippet used inside an annotation processor; does not run standalone.
for (AnnotationMirror mirror : element.getAnnotationMirrors()) {
    TypeElement annotationType =
            (TypeElement) mirror.getAnnotationType().asElement();

    if (annotationType.getQualifiedName()
            .contentEquals("demo.model.Policy")) {
        // This is @demo.model.Policy.
    }
}
~~~

**getAnnotationType()** returns a **DeclaredType**, not a **Class<?>**. Use **TypeElement.getQualifiedName()** or **Elements/Types** utilities to determine the exact name instead of loading classes with **Class.forName**.

### 2.1. Direct Annotations vs. Inherited Annotations

**Element.getAnnotationMirrors()** gives you annotations present **directly** on the construct in the Element model. When processing annotations of a subclass, distinguish this from how Java handles **@Inherited**.

The **Elements.getAllAnnotationMirrors(element)** API can also return annotations considered present through inheritance under supported language model semantics. Do not substitute the two APIs arbitrarily: a processor must decide whether it wants **direct declarations** or **effective annotations from the hierarchy**. Additionally, declaration annotations and **type-use annotations** have different positions/scopes; when type annotations are needed, inspect the appropriate **AnnotatedConstruct/TypeMirror**.

### 2.2. Repeatable Annotations

For annotations marked **@Repeatable**, source code may contain multiple annotations of the same type, and the compiler may represent them via a **container annotation** depending on context. Do not assume finding a single `AnnotationMirror` by simple name is always sufficient. If repeatable annotation support is required, review the annotation's contract and applicable APIs, and handle the container case as well.

The complete example in this lesson uses only **a single `@Policy` annotation** on one class, without `@Repeatable`, to keep the focus on `AnnotationValue` data.

### 2.3. Do Not Rely on Object Identity

Two mirror objects may represent the same annotation without being guaranteed to be the exact same object reference. To compare mirrors, follow the **equals(...)** contract; to identify the annotation type, compare the type identity or qualified name in the language model. Do not use **==** between two `AnnotationMirror`s as business logic.

## 3. The Key Is ExecutableElement: Why Not String?

In Java, an annotation interface is defined using parameterless methods; each method is an **annotation element**:

~~~java
public @interface Policy {
    String label();
    Class<?> handler() default String.class;
    int[] retries() default {1, 3};
}
~~~

Thus, **label()**, **handler()**, and **retries()** are modeled by the language model as **ExecutableElement**s. The map from `AnnotationMirror` keeps keys as declaration elements rather than mere string names, allowing a processor to inspect the type, return type, default, and declaration site of each annotation element.

Access example:

~~~java
// Illustrative code snippet.
Map<? extends ExecutableElement, ? extends AnnotationValue> values =
        mirror.getElementValues();

for (var entry : values.entrySet()) {
    ExecutableElement method = entry.getKey();
    AnnotationValue value = entry.getValue();

    String name = method.getSimpleName().toString();
    TypeMirror declaredReturnType = method.getReturnType();

    // Use name, declaredReturnType, and value for the processor's logic.
}
~~~

In this snippet:

- **method.getSimpleName()** returns the element name, e.g., **label**.
- **method.getReturnType()** returns the declared type of the element (such as `String` or `int[]`).
- **method.getDefaultValue()** returns the default value as an **AnnotationValue** if the element declares a default, or **null** otherwise.
- **entry.getValue()** is the effective value of that map entry; with **getElementValues()**, only explicitly written elements are present.

Do not use **method.getReturnType()** as a substitute for reading **AnnotationValue**: the return type describes the allowed data type, not the value supplied by the user.

## 4. Explicit Values vs. Default Values

This is the most important point of the lesson.

Suppose an annotation defines:

~~~java
public @interface Policy {
    String label();
    Class<?> handler() default String.class;
    Level level() default Level.NORMAL;
    int[] retries() default {1, 3};
}
~~~

And the source writes:

~~~java
@Policy(label = "billing", handler = java.util.ArrayList.class)
public final class Job {}
~~~

Then:

| Method | Present in `getElementValues()`? | Effective value with defaults |
| --- | --- | --- |
| **label()** | Yes | "billing" |
| **handler()** | Yes | java.util.ArrayList.class |
| **level()** | No | Level.NORMAL |
| **retries()** | No | {1, 3} |

**AnnotationMirror.getElementValues()** returns **only the elements explicitly written in the annotation**. Having a default does not make an element automatically appear in this map. If the source writes **level = Level.NORMAL**, the `level` element will be present even though its value matches the default.

To also retrieve elements that use defaults, call:

~~~java
// Illustrative code snippet; elements obtained from processingEnv.getElementUtils().
Map<? extends ExecutableElement, ? extends AnnotationValue> explicit =
        mirror.getElementValues();

Map<? extends ExecutableElement, ? extends AnnotationValue> effective =
        processingEnv.getElementUtils()
                .getElementValuesWithDefaults(mirror);
~~~

**getElementValuesWithDefaults(...)** is an API on **javax.lang.model.util.Elements**, **not** a method on `AnnotationMirror` itself.

### 4.1. When to Choose Which?

- **Policy checker:** If you need to know whether the user **explicitly wrote** an option, use **getElementValues()**.
- **Code generator:** If you need the effective values after applying defaults, use **getElementValuesWithDefaults()**.
- **Linter:** Sometimes both are needed to flag redundant configuration, such as explicitly writing a value equal to the default.
- **Metadata serializer:** Decide whether the output represents source intent or effective configuration; do not switch between them without making it explicit.

Do not assume map iteration order is suitable for stable serialization. The API provides information about source order, yet when producing output with a consistent contract, sort by **element name** as shown in the full example.

### 4.2. Annotations Without Elements

A **marker annotation**, such as **@Enabled** declared as **public @interface Enabled {}**, has no elements to map. Thus **getElementValues()** returns an empty map. An empty map **does not mean the annotation is absent**: presence is determined by the element's **AnnotationMirror**.

## 5. What Is AnnotationValue?

**javax.lang.model.element.AnnotationValue** represents the value of an annotation element. Primary methods:

| API | Meaning |
| --- | --- |
| **getValue()** | Retrieves the Java object representation belonging to one of the model's value categories |
| **accept(AnnotationValueVisitor<R,P>, P)** | Invokes the visitor method matching the value kind |
| **toString()** | Represents the value in a form suitable for describing the annotation as Java source |

### 5.1. Actual Value Kinds

According to the `AnnotationValue` contract, **getValue()** can return:

| Declared annotation element | Type returned by `getValue()` | Example |
| --- | --- | --- |
| Primitive such as `int`, `boolean` | Corresponding wrapper, e.g., `Integer`, `Boolean` | `retries` array contains `Integer` elements |
| **String** | `java.lang.String` | `label="billing"` |
| **Class<?> / Class<?>[]** | **TypeMirror** for each class literal | `java.util.ArrayList.class` |
| **Enum** | **VariableElement** of the enum constant | `Policy.Level.HIGH` |
| Nested annotation | **AnnotationMirror** | `@Policy.Meta(code="fallback")` |
| Array of supported types | **List<? extends AnnotationValue>** | `{1, 3}` becomes a list of two `AnnotationValue`s |

Specifically:

- **A class literal in an annotation is not returned as a runtime `Class<?>`.** It is modeled as a **TypeMirror**. During compilation, the type may not yet be loadable by the processor's `ClassLoader`.
- An enum constant is represented by a **VariableElement**; you can query **getSimpleName()**, **getEnclosingElement()**, or inspect the enum declaration as needed.
- A nested annotation returns another **AnnotationMirror**, so you can read its elements using the same API.
- An array of annotation values returns a **List<? extends AnnotationValue>** even if the array contains a single element. For arrays, inspect each member `AnnotationValue`.

Do not cast every value to **String**, do not call **Class.forName(...)** on class literals, and do not assume **getValue()** for an enum returns the live enum object running in the JVM.

### 5.2. Using a Visitor to Handle Each Kind Properly

The **AnnotationValueVisitor<R,P>** API provides overloads such as:

- **visitString(...)** for `String`.
- **visitType(...)** for `TypeMirror`.
- **visitEnumConstant(...)** for `VariableElement`.
- **visitAnnotation(...)** for nested annotations.
- **visitArray(...)** for a `List` of `AnnotationValue`.
- **visitInt(...)**, **visitBoolean(...)**, and corresponding methods for primitives.

A visitor is applied via:

~~~java
// Illustrative snippet.
String rendered = annotationValue.accept(printer, null);
~~~

Where **printer** is an implementation of **AnnotationValueVisitor<String, Void>**. **SimpleAnnotationValueVisitor9** is a built-in base class, compatible with JDK 17+, allowing you to define a **defaultAction(...)** for value kinds needing no special handling.

This avoids long `instanceof` cast chains and gives you exact control over rendering class literals, enums, nested annotations, and arrays.

## 6. AnnotationValue.toString() vs. Visitor: Which Tool to Choose?

**AnnotationValue.toString()** provides a representation resembling Java annotation syntax; it is convenient for diagnostics or quick debugging inspection. However, metadata exporters usually need exact formatting, key ordering, escaping, nested annotation rendering, and a well-defined output schema.

Therefore:

- Use **toString()** when you want a value suitable for diagnostics.
- Use **getValue()** when code verifies a known value kind per the contract and processes the corresponding type.
- Use a **visitor** when the processor must support multiple value kinds, especially nested annotations/arrays, and wants full control over output formatting.
- Use **Elements.getElementValuesWithDefaults(...)** before rendering if effective values are needed.

**Formatting note:** The sample visitor in this lesson only escapes **\\** and quotes in `String`s for readable output. If serializing arbitrary annotation strings containing newlines, tabs, control characters, or specific Unicode escaping requirements, expand the escaping logic and define a complete schema. The sample uses fixed strings and has been tested accurately.

## 7. Runnable JDK 17+ Example: Reading Mirrors, Defaults, and All Value Kinds

We will create:

- **@Policy**: an annotation with a required `String`, class literal, enum, nested annotation, and defaulted `int` array.
- **PolicyProcessor**: uses `AnnotationMirror` and `AnnotationValueVisitor` to generate a text resource per annotated class.
- **Job**: supplies three values, leaving two to defaults.
- **Main**: reads and prints the resource generated during compilation.

Everything works with the standard Java compiler, with no frameworks required.

### 7.1. Project Structure

~~~text
annotation-mirror-demo/
└── src/
    └── demo/
        ├── model/Policy.java
        ├── processor/PolicyProcessor.java
        └── app/
            ├── Job.java
            └── Main.java
~~~

### 7.2. Annotation Definition: src/demo/model/Policy.java

~~~java
package demo.model;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface Policy {
    String label();
    Class<?> handler() default String.class;
    Level level() default Level.NORMAL;
    Meta meta() default @Meta(code = "fallback");
    int[] retries() default {1, 3};

    enum Level { NORMAL, HIGH }

    @interface Meta {
        String code();
    }
}
~~~

**Points to note:**

- **label()** has no default, so classes using the annotation must supply a value.
- **handler()** declares `Class`, yet the processor will read a **TypeMirror**.
- **level()** uses nested enum **Policy.Level**; the processor will read a **VariableElement**.
- **meta()** uses nested annotation **Policy.Meta**; the processor will read an **AnnotationMirror** and recursively read **code()**.
- **retries()** is an `int` array; the processor will read a **List<? extends AnnotationValue>**, each item holding an `Integer` value.
- **@Retention(SOURCE)** is appropriate when the annotation is only needed during compilation, without requiring runtime reflection.

### 7.3. Processor: src/demo/processor/PolicyProcessor.java

Create the file with the complete code below:

~~~java
package demo.processor;

import demo.model.Policy;
import java.io.IOException;
import java.io.Writer;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.StringJoiner;
import java.util.TreeMap;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.AnnotationMirror;
import javax.lang.model.element.AnnotationValue;
import javax.lang.model.element.Element;
import javax.lang.model.element.ExecutableElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.element.VariableElement;
import javax.lang.model.type.TypeMirror;
import javax.lang.model.util.Elements;
import javax.lang.model.util.SimpleAnnotationValueVisitor9;
import javax.tools.Diagnostic;
import javax.tools.FileObject;
import javax.tools.StandardLocation;

@SupportedAnnotationTypes("demo.model.Policy")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class PolicyProcessor extends AbstractProcessor {
    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) {
            return true;
        }
        Elements elements = processingEnv.getElementUtils();
        Printer printer = new Printer(elements);

        for (Element element : round.getElementsAnnotatedWith(Policy.class)) {
            AnnotationMirror mirror = null;
            for (AnnotationMirror candidate : element.getAnnotationMirrors()) {
                TypeElement annotationType =
                        (TypeElement) candidate.getAnnotationType().asElement();
                if (annotationType.getQualifiedName()
                        .contentEquals("demo.model.Policy")) {
                    mirror = candidate;
                    break;
                }
            }
            if (mirror == null) {
                continue;
            }

            SortedMap<String, String> explicit = render(
                    mirror.getElementValues(), printer);
            SortedMap<String, String> effective = render(
                    elements.getElementValuesWithDefaults(mirror), printer);
            String name = ((TypeElement) element).getQualifiedName().toString();

            try {
                FileObject output = processingEnv.getFiler().createResource(
                        StandardLocation.CLASS_OUTPUT, "",
                        "META-INF/demo/policies/" + name + ".txt", element);
                try (Writer writer = output.openWriter()) {
                    writer.write("type=" + name + "\n");
                    writer.write("explicitKeys="
                            + String.join(",", explicit.keySet()) + "\n");
                    for (Map.Entry<String, String> entry : effective.entrySet()) {
                        writer.write(entry.getKey() + "=" + entry.getValue() + "\n");
                    }
                }
            } catch (IOException exception) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Cannot write policy for " + name + ": "
                                + exception.getMessage(), element);
            }
        }
        return true;
    }

    private static SortedMap<String, String> render(
            Map<? extends ExecutableElement, ? extends AnnotationValue> values,
            Printer printer) {
        SortedMap<String, String> result = new TreeMap<>();
        values.forEach((method, value) -> result.put(
                method.getSimpleName().toString(), value.accept(printer, null)));
        return result;
    }

    private static final class Printer
            extends SimpleAnnotationValueVisitor9<String, Void> {
        private final Elements elements;

        Printer(Elements elements) {
            this.elements = elements;
        }

        @Override
        protected String defaultAction(Object value, Void unused) {
            return String.valueOf(value);
        }

        @Override
        public String visitString(String value, Void unused) {
            return "\"" + value.replace("\\", "\\\\")
                    .replace("\"", "\\\"") + "\"";
        }

        @Override
        public String visitType(TypeMirror value, Void unused) {
            return value.toString();
        }

        @Override
        public String visitEnumConstant(VariableElement value, Void unused) {
            return value.getSimpleName().toString();
        }

        @Override
        public String visitArray(List<? extends AnnotationValue> values,
                                 Void unused) {
            StringJoiner joiner = new StringJoiner(", ", "[", "]");
            for (AnnotationValue value : values) {
                joiner.add(value.accept(this, null));
            }
            return joiner.toString();
        }

        @Override
        public String visitAnnotation(AnnotationMirror value, Void unused) {
            StringJoiner joiner = new StringJoiner(", ", "(", ")");
            render(elements.getElementValuesWithDefaults(value), this)
                    .forEach((name, rendered) ->
                            joiner.add(name + "=" + rendered));
            return "@" + value.getAnnotationType() + joiner;
        }
    }
}
~~~

**How the code works:**

1. **round.getElementsAnnotatedWith(Policy.class)** retrieves annotated declarations, in this example **demo.app.Job**.
2. **element.getAnnotationMirrors()** and **candidate.getAnnotationType().asElement()** locate the exact annotation with qualified name **demo.model.Policy**.
3. **mirror.getElementValues()** supplies the map containing only explicitly written values; **elements.getElementValuesWithDefaults(mirror)** returns all element values, including defaults.
4. **render(...)** converts each **ExecutableElement.getSimpleName()** into a key and uses **value.accept(printer, null)** to format each value according to its kind.
5. **TreeMap** sorts element names so the output has a stable order independent of the underlying map's iteration order.
6. **Printer.visitType(...)** receives the class literal as a **TypeMirror**, without class loading. **visitEnumConstant(...)** receives a **VariableElement**.
7. **visitAnnotation(...)** reads nested annotations using **getElementValuesWithDefaults(...)**, while **visitArray(...)** handles each member `AnnotationValue`.
8. **Filer.createResource(CLASS_OUTPUT, ...)** writes a stably named resource for each annotated class; **name** is the qualified name, so two classes in different packages do not collide on the same path.
9. **round.processingOver()** prevents the processor from attempting to generate output again in the final round.
10. When writing the resource fails, **Messager** reports `Diagnostic.ERROR` on the element so the build fails clearly.

**Example limitation:** The processor uses **Policy.class** when calling **getElementsAnnotatedWith(...)**, while value reading itself uses mirrors and a visitor. This is convenient when the application's annotation API is a dependency already known to the processor. For a general-purpose processor accepting annotation types not loaded in the processor classloader, you can look up the **TypeElement** by qualified name via **Elements.getTypeElement(...)** and work entirely on the model.

### 7.4. Application Code: src/demo/app/Job.java

~~~java
package demo.app;

import demo.model.Policy;

@Policy(
        label = "billing",
        handler = java.util.ArrayList.class,
        level = Policy.Level.HIGH)
public final class Job {}
~~~

The source **passes only three values**: `label`, `handler`, and `level`. The two elements **meta** and **retries** are omitted from the annotation declaration and will use defaults.

### 7.5. Reading the Resource: src/demo/app/Main.java

~~~java
package demo.app;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {
    public static void main(String[] args) throws Exception {
        String path = "META-INF/demo/policies/demo.app.Job.txt";
        try (InputStream input =
                     Main.class.getClassLoader().getResourceAsStream(path)) {
            if (input == null) {
                throw new IllegalStateException("Missing resource " + path);
            }
            System.out.print(
                    new String(input.readAllBytes(), StandardCharsets.UTF_8));
        }
    }
}
~~~

`Main` **does not use annotation reflection**. It merely reads the metadata written by the processor at compile time, so **RetentionPolicy.SOURCE** remains sufficient for this use case.

### 7.6. Compile and Run Commands on Bash/Linux/macOS

Run inside the **annotation-mirror-demo** directory:

~~~bash
mkdir -p build/processor build/app

javac -encoding UTF-8 --release 17 \
    -d build/processor \
    src/demo/model/Policy.java \
    src/demo/processor/PolicyProcessor.java

javac -encoding UTF-8 --release 17 \
    -cp build/processor \
    -processorpath build/processor \
    -processor demo.processor.PolicyProcessor \
    -d build/app \
    src/demo/app/Job.java \
    src/demo/app/Main.java

java -cp "build/app:build/processor" demo.app.Main
~~~

**Exact stdout:**

~~~text
type=demo.app.Job
explicitKeys=handler,label,level
handler=java.util.ArrayList
label="billing"
level=HIGH
meta=@demo.model.Policy.Meta(code="fallback")
retries=[1, 3]
~~~

**Highlights:**

- **explicitKeys=handler,label,level** does not contain **meta,retries**, because the source did not write those elements.
- The effective values table includes all of **handler,label,level,meta,retries** thanks to **Elements.getElementValuesWithDefaults(...)**.
- **handler=java.util.ArrayList** was produced from a **TypeMirror**, not **java.lang.Class**.
- **level=HIGH** was produced from the enum constant's **VariableElement**.
- **meta=@demo.model.Policy.Meta(code="fallback")** was produced by the recursive visitor.
- **retries=[1, 3]** was produced by the array visitor and each `int` value.
- Key names are sorted alphabetically via `TreeMap` so stdout has a deterministic order.

### 7.7. Equivalent Commands on Windows PowerShell

On Windows, the classpath entry separator for **java** is **;**:

~~~powershell
New-Item -ItemType Directory -Force build/processor,build/app | Out-Null

javac -encoding UTF-8 --release 17 -d build/processor src/demo/model/Policy.java src/demo/processor/PolicyProcessor.java

javac -encoding UTF-8 --release 17 -cp build/processor -processorpath build/processor -processor demo.processor.PolicyProcessor -d build/app src/demo/app/Job.java src/demo/app/Main.java

java -cp "build/app;build/processor" demo.app.Main
~~~

Stdout is the exact same seven lines as above. Normal **javac** invocations do not print a success message when there are no warnings or errors.

### 7.8. Output After Running

~~~text
build/
├── processor/
│   └── demo/
│       ├── model/
│       │   ├── Policy.class
│       │   ├── Policy$Level.class
│       │   └── Policy$Meta.class
│       └── processor/
│           ├── PolicyProcessor.class
│           └── PolicyProcessor$Printer.class
└── app/
    ├── demo/app/
    │   ├── Job.class
    │   └── Main.class
    └── META-INF/demo/policies/
        └── demo.app.Job.txt
~~~

**-processorpath** is where the compiler tool loads the processor, while **-cp** is where application sources resolve the annotation. **-d build/app** is both the class output root and the **CLASS_OUTPUT** location where `Filer` writes resources.

The program was verified on **OpenJDK 24.0.2**, compiling both the processor and application sources with **--release 17**; the resource exists and stdout matches the seven lines above exactly.

## 8. Observing Annotation Processing Rounds

You can add **-XprintRounds** to the `javac` command compiling the application:

~~~bash
javac -encoding UTF-8 --release 17 \
    -XprintRounds \
    -cp build/processor \
    -processorpath build/processor \
    -processor demo.processor.PolicyProcessor \
    -d build/app \
    src/demo/app/Job.java \
    src/demo/app/Main.java
~~~

On the tested JDK, the round information is:

~~~text
Round 1:
    input files: {demo.app.Job, demo.app.Main}
    annotations: [demo.model.Policy]
    last round: false
Round 2:
    input files: {}
    annotations: []
    last round: true
~~~

The processor does not create **new Java source files**, only a resource. Therefore, in this example there is one round processing the initial sources followed by the final round. **The number of rounds is not fixed:** when another processor generates Java sources, additional rounds occur depending on the situation. **-XprintRounds** is a `javac` diagnostic, not program stdout.

## 9. Using AnnotationValue.getValue() Properly

If you do not want to use a visitor, you can inspect the object kind returned by **getValue()**. When code knows the expected shape of an annotation element, proceed as follows:

~~~java
// Illustrative snippet with an AnnotationValue received from the model.
Object raw = value.getValue();

if (raw instanceof TypeMirror type) {
    // Class<?> value is modeled as a TypeMirror.
} else if (raw instanceof VariableElement enumConstant) {
    // Enum value is modeled as a VariableElement.
} else if (raw instanceof AnnotationMirror nested) {
    // Nested annotation value.
} else if (raw instanceof List<?> items) {
    // Array: each item must be processed as an AnnotationValue.
}
~~~

This illustrative snippet cannot run standalone and omits wrapper/string cases. For arrays, treat it as **List<? extends AnnotationValue>** after checking the known model type. For code handling all value kinds, **AnnotationValueVisitor** is usually cleaner and avoids accidental bad casts.

### 9.1. Why Not Use Class<?> for Class Literals?

Suppose an annotation has **Class<?> handler()** and source uses:

~~~java
@Policy(label = "billing", handler = java.util.ArrayList.class)
public final class Job {}
~~~

In the compiler model, **handler** is represented by a **TypeMirror**. A newly compiling class may not yet be loadable as a `Class` object, so the Java model API intentionally avoids requiring class loading.

If you use an annotation proxy via **element.getAnnotation(Policy.class)**, invoking a **Class**-typed method may throw **MirroredTypeException**, and a **Class[]**-returning method may throw **MirroredTypesException**. That approach has its own contract, yet when analyzing sources with unloaded types, **AnnotationMirror + TypeMirror** is usually clearer and more general.

Do not solve this by always calling **Class.forName**: doing so can load classes in the wrong environment, fail because the class does not exist yet, or cause unintended side effects.

### 9.2. Enums and Nested Annotations Are Not Their Runtime Objects

- An enum annotation value is modeled by the **VariableElement** of the constant, without needing to instantiate the enum to look up its name.
- A nested annotation value is modeled by a new **AnnotationMirror**; read its elements using the same mechanism.
- Arrays may contain nested annotations or enum constants, so descend into each **AnnotationValue** recursively.
- If the declared type is **String**, the returned value is a `String`; if primitive, the value is the corresponding boxed primitive.

## 10. Choosing Between getAnnotationMirrors, getAllAnnotationMirrors, and getAnnotation

| API | Purpose | When appropriate |
| --- | --- | --- |
| **Element.getAnnotationMirrors()** | Reads annotations directly on the declaration element | Processor cares about source annotations declared in place |
| **Elements.getAllAnnotationMirrors(element)** | May also consider annotations present via inheritance | Compiler rules require effective annotations across the class hierarchy |
| **Element.getAnnotation(Policy.class)** | Typed annotation proxy matching the annotation Class | Processor has the annotation API on classpath, knows the contract, and accepts rules for class-typed elements |
| **AnnotationMirror.getElementValues()** | Isolates explicitly written values | Checking author/source intent |
| **Elements.getElementValuesWithDefaults(...)** | Retrieves all effective annotation values | Code generation and configuration validation after defaults are applied |

An example illustrating the boundary: if a processor checks **@Inherited** on a superclass, **getAnnotationMirrors()** on the subclass is not equivalent to querying effective inherited annotations. Choose the API according to the Java rules defined by your application.

## 11. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| **getElementValues()** misses a key | That element uses a default and was not written explicitly | Use **getElementValuesWithDefaults** when effective values are needed |
| **ClassCastException** casting a `Class<?>` value to `Class` | The model returns a **TypeMirror** | Use **visitType(...)** or **TypeMirror** |
| **ClassCastException** casting an enum to an enum instance | The model returns a **VariableElement** | Use **visitEnumConstant(...)** |
| **ClassCastException** casting a nested annotation | The model returns an **AnnotationMirror** | Use **visitAnnotation(...)** and handle recursively |
| An array is treated as a single value | The model returns a `List` of `AnnotationValue` | Use **visitArray(...)** and iterate elements |
| Annotation not found | Wrong qualified name, annotation on another position, inherited annotation, or repeatable annotation container | Check **getAnnotationMirrors**, **getAllAnnotationMirrors**, target, and model |
| Output lacks defaults | Used only **getElementValues()** | Use **Elements.getElementValuesWithDefaults(...)** |
| Unstable output across builds | Writing an unsorted Map, environment-dependent formatting | Sort keys and standardize encoding/serialization |
| **MirroredTypeException** from `getAnnotation(...)` | Calling a `Class`-valued method on an annotation proxy | Use **AnnotationMirror/TypeMirror** instead of requiring runtime `Class` |
| Processor does not run | Missing annotation processing configuration or processor path | Specify **-processor** and exact processor path |
| Resource missing at runtime | Wrong `CLASS_OUTPUT`, unclosed `Writer`, packaging drops resources, or runtime classpath lacks the file | Check **-d**, final artifact, and **getResourceAsStream** |
| Duplicate output when multiple classes are annotated | Processor uses the same resource name | Use qualified name in resource path and manage ownership |
| New code compiles locally but fails in CI | Different processor version, JDK, source release, or classpath | Inspect actual compiler options and processor dependencies |

### 11.1. Good Diagnostics Need Context

In a processor, if an annotation element has an invalid value, report it via **Messager.printMessage(Diagnostic.Kind.ERROR, ..., element, annotationMirror, annotationValue)** using the appropriate overload to anchor the error to the annotation/value, instead of printing a line with no source location.

Here is an **illustrative snippet**:

~~~java
// Variables messenger, element, mirror, and value provided by the processor.
processingEnv.getMessager().printMessage(
        Diagnostic.Kind.ERROR,
        "Annotation value is not accepted",
        element, mirror, value);
~~~

Some environments may report diagnostics at different location granularities, yet Element/AnnotationMirror/AnnotationValue provide the proper context under the API contract.

In the example program, an `IOException` from `Filer` is reported on the element so the build fails clearly. **FilerException** is a subclass of `IOException` thrown when an output path/type is duplicated in a single processing run; do not "fix" it by randomly overwriting files.

### 11.2. Why Stale Files Can Mislead You

If you disable the processor yet still see resources or generated classes from a previous build, you may be running against an uncleaned output directory. Test in a **clean build root** or with a build system that properly manages outputs and incremental compilation. Do not conclude annotation processing ran simply because a file already existed.

On every build, verify the `javac` exit code (or **JavaCompiler.CompilationTask.call()**) and compiler diagnostics; do not look only for file existence.

## 12. Extending the Example and Testing

### 12.1. Trying an Overridden Default Value

Add an explicit `retries` value:

~~~java
@Policy(
        label = "billing",
        handler = java.util.ArrayList.class,
        level = Policy.Level.HIGH,
        retries = {2, 5})
public final class Job {}
~~~

When recompiled against a clean output directory, the **explicitKeys** line will include **retries** and the effective line becomes **retries=[2, 5]**. Without writing **retries**, it appears only in effective values with the default **{1, 3}**.

### 12.2. Trying a Nested Annotation

Modify `Job`:

~~~java
@Policy(
        label = "billing",
        handler = java.util.ArrayList.class,
        level = Policy.Level.HIGH,
        meta = @Policy.Meta(code = "signed"))
public final class Job {}
~~~

Then **meta** becomes an explicit key. The visitor will process the nested `AnnotationMirror` and write **meta=@demo.model.Policy.Meta(code="signed")**; **retries** still uses its default.

### 12.3. Trying a Class-Valued Element

Change `handler` to another valid type present on the compilation path, for example:

~~~java
@Policy(label = "billing", handler = java.util.HashMap.class)
public final class Job {}
~~~

The `handler` value in the resource becomes **java.util.HashMap**; the visitor still receives a `TypeMirror` without loading the class via reflection.

### 12.4. Writing Compilation Tests Yourself

A test suite should verify:

- **Job.java** has three explicit keys, even though the effective map has five elements.
- Default arrays and nested annotations render accurately.
- Key sorting produces deterministic output across two clean builds with the same toolchain.
- Each annotated type produces a unique resource path.
- When a required element **label()** is omitted, the compiler reports an error for missing an annotation element without a default.
- When the annotation is placed on a disallowed target, the compiler reports a declaration error.
- When the processor path is missing, `javac` reports an error or fails to produce the resource per the specific configuration.
- The generated resource is present in the output directory and in the final packaged artifact.
- If the processor reports `ERROR`, the build fails; partial outputs are not published.

## 13. Practical Design Considerations

1. **Keep processor dependencies explicit.** On modern JDKs, do not assume a processor JAR incidentally on the classpath will automatically trigger processing. Use **-processor**, processor paths, and explicit build tool configuration.
2. **A processor is code running in the build environment.** Do not run untrusted processors with broad access to secrets or networks; the annotation model does not provide a sandbox.
3. **Identify by qualified name.** Do not compare annotations by simple name where packages can collide; do not use mirror object identity.
4. **Use the model API instead of reflection** when types being compiled cannot yet be loaded. For class literals, handle `TypeMirror` and use `Types`/`Elements` for comparisons when needed.
5. **Manage defaults deliberately.** Separate source intent (explicit) from effective configuration; the serializer must match the exact requirement.
6. **Results must be reproducible.** For metadata written to files, sort keys and lists, avoid timestamps/randomness, and apply proper encoding/escaping.
7. **Do not retain model objects past the processing lifecycle** expecting to use them at runtime or in an unrelated compilation. Convert them to independent data structures if caching is required.
8. **Avoid duplicate resource names.** `Filer` tracks outputs by path within a processing run; multiple classes/processors writing to one resource need a clear aggregation or ownership strategy.
9. **Test the API and final artifacts.** Test default values, arrays, enums, nested annotations, `Class`-valued elements, and repeatable/inherited annotations if required by the project's contract.

## Key Takeaways

- **AnnotationMirror** tells which annotation is present and which elements were explicitly written.
- **AnnotationValue** holds the value representation according to the **language model**, not always a runtime object of the annotated type.
- **Elements.getElementValuesWithDefaults** is the standard way to retrieve effective values.
- **Class<?> → TypeMirror**, **enum → VariableElement**, **nested annotation → AnnotationMirror**, **array → List<AnnotationValue>**.
- **AnnotationValueVisitor** enables controlled handling of each value kind.
- Do not confuse direct declarations with inheritance, compile-time models with runtime reflection, or build success with leftover stale files.

**Official JDK Documentation (APIs still supported):**

- [AnnotationMirror — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/AnnotationMirror.html)
- [AnnotationValue — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/AnnotationValue.html)
- [AnnotationValueVisitor — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/AnnotationValueVisitor.html)
- [SimpleAnnotationValueVisitor9 — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/SimpleAnnotationValueVisitor9.html)
- [Elements.getElementValuesWithDefaults — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Elements.html)
- [Element.getAnnotationMirrors — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Element.html)
- [javac — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)