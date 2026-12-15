# Annotation Processor for Invariant Checking, Code Generation, and Resource Emission

## 1. Practice Overview

In a large Java project, certain rules should be verified **at compile time** rather than waiting until runtime. For example: a model marked as an immutable-style contract must have the proper declaration; each contract needs a well-formed `id` and a valid `version`; valid models must emit consistent metadata source code and resource files. As class counts grow, manual checks become error-prone, while runtime reflection catches some errors too late.

**Annotation processing** solves part of this problem: `javac` runs a `Processor` over declarations represented by `Element`/`TypeMirror`, emits compile-time diagnostics, and uses `Filer` to generate additional Java sources or resources. The `javax.annotation.processing` and `javax.lang.model` APIs have existed since **Java 6** and remain maintained in Java SE 26. They reside in the `java.compiler` module and are not obsolete legacy APIs.

This lesson builds a complete processor named `CheckedModelProcessor` to handle `@CheckedModel`:

- **Structural invariant checks:** top-level `public final class`; lowercase kebab-case `id` of 3–32 characters; `version > 0`; at least one instance field; all instance fields `private final`; array fields disallowed under this demo policy.
- **Contract checks:** prevent two models from sharing the same `id` within **one invocation** of the processor.
- **Java source generation:** for `PurchaseOrder`, generate `PurchaseOrderContract.java` containing `MODEL`, `ID`, `VERSION`, and `FIELDS`.
- **Resource generation:** generate `META-INF/contracts/com.example.model.PurchaseOrder.properties` under class output.
- **Positive tests:** compile two valid models, let the compiler compile the generated sources automatically, and have a runtime program load both the generated class and resource and compare their metadata.
- **Negative tests:** compiler rejects invalid models with codes `CM002`–`CM006`, catches duplicate IDs with `CM008`, and verifies `-proc:none` emits no output.
- **Processing rounds check:** observe three rounds on `javac`: initial input sources → generated Java sources → final round.

**Note on "immutability":** these rules verify *static declarations*, which **does not prove deep immutability**. A `private final List<String>` can still point to a mutable list. Business invariants such as `amountCents >= 0` must still be enforced by constructors/factories and runtime tests. The processor does not execute constructors at compile time.

### Learning Objectives

After this lesson, you can:

1. Define an annotation with `@Target(TYPE)`, `@Retention(SOURCE)`, and valid members.
2. Implement `AbstractProcessor.process`, `@SupportedAnnotationTypes`, and `@SupportedSourceVersion`.
3. Use `RoundEnvironment.getElementsAnnotatedWith` to process the right elements across rounds.
4. Use `TypeElement`, `ElementKind`, `NestingKind`, `Modifier`, and `TypeKind` to inspect declarations.
5. Call `processingEnv.getMessager().printMessage(Diagnostic.Kind.ERROR, ..., element)` to fail `javac` with source-linked diagnostics.
6. Call `Filer.createSourceFile` to emit Java source and `Filer.createResource` to emit metadata resources.
7. Understand the roles of `StandardLocation.CLASS_OUTPUT`, `SOURCE_OUTPUT`, `-d`, `-s`, and `originatingElements`.
8. Prevent duplicate file creation across rounds using processor state.
9. Know that newly generated Java sources are fed into the next compiler round, while resources do not become annotated sources.
10. Configure `-processor` and `-processorpath` explicitly, especially since **JDK 23+** no longer runs classpath processors automatically without explicit configuration.
11. Distinguish `-proc:none`, `-proc:only`, and `-proc:full`.
12. Design positive, negative, duplicate-ID, no-processing, and clean-build tests.
13. Understand the limits of compile-time validation, incremental builds, module builds, and processor dependency security.

~~~text
                 Annotated Java sources
                       |
                 javac / JavaCompiler
                       |
                [processing round 1]
                       |
               CheckedModelProcessor
                   /          \
                  v            v
         Compile-time rule    Valid model
         checks via Elements       |
                 |            +----+----+
            ERROR -> fail     |         |
                         createSource createResource
                              |         |
                    generated-sources/   classes/
                    *Contract.java       META-INF/contracts/
                              |          *.properties
                              v
                       [processing round 2]
                              |
                      generated .java compiles
                              |
                         [final round]
                              |
                         runtime DemoMain
                    imports source + reads resource
~~~

## 2. Current APIs and Responsibilities

| API | Responsibility |
| --- | --- |
| `@interface CheckedModel` | Attaches compile-time contract metadata to a model |
| `AbstractProcessor` | Base class for processor implementations |
| `RoundEnvironment` | Elements and state for a single processing round |
| `ProcessingEnvironment` | Provides `Messager`, `Filer`, `Elements`, `Types`, and options |
| `TypeElement` | Represents a class/interface/record declaration |
| `Modifier` / `ElementKind` / `TypeKind` | Inspect declarations and types without `Class.forName` |
| `Messager` | Reports diagnostics to the compiler/IDE |
| `Filer.createSourceFile` | Generates a Java file compiled by `javac` in the next round |
| `Filer.createResource` | Generates an auxiliary resource, not Java source |
| `StandardLocation.CLASS_OUTPUT` | Resource destination in the generated class output directory |
| `javax.annotation.processing.Generated` | Marks generated source (API since Java 9) |
| `javac -processor` | Explicitly names permitted processors |
| `javac -processorpath` | Specifies where processor classes/dependencies reside |

### 2.1. Unlike Runtime Reflection

Annotation processing inspects **declarations currently being compiled**. A source class may not yet be compiled into a `Class<?>` inside the processor's JVM; never call `Class.forName("com.example.model.PurchaseOrder")` to inspect fields at compile time. Use `TypeElement.getEnclosedElements()`, `VariableElement.asType()`, and `Types`/`Elements`.

### 2.2. Not Runtime Code Generation

`createSourceFile` writes Java source so **`javac` compiles it in the same build**; it does not define a class via `ClassLoader#defineClass` at runtime. Generated classes are packaged into application outputs; runtime classes do not need to know how the processor ran. Resources are read by the application's class loader.

### 2.3. `SOURCE` Retention Is Sufficient

`@Retention(RetentionPolicy.SOURCE)` keeps the annotation visible for compile-time processing without retaining it in runtime classfiles like `RUNTIME` retention. Do not switch to runtime retention just so a processor can read annotation values. If runtime reflection is also required, that is a separate design requirement.

### 2.4. Static Immutability Is Not System-Wide Immutability

A processor can verify `private final`, yet **cannot** prove constructors do not leak references, mutable fields remain unmodified, database uniqueness holds, access policies are enforced, or code is concurrency-safe. Keep these boundaries in mind when naming annotations and documenting guarantees.

## 3. Lesson Contract: Rules and Error Codes

| Rule | Description | Diagnostic Code |
| --- | --- | --- |
| Valid type | Top-level class, not record/interface/nested | `CM001` |
| Class modifiers | `public final` | `CM002` |
| Contract ID | Regex `[a-z][a-z0-9-]{2,31}` | `CM003` |
| Contract version | Greater than 0 | `CM004` |
| Instance fields | `private final` | `CM005` |
| Array fields | Disallowed by sample policy | `CM006` |
| Non-empty data | At least one instance field | `CM007` |
| Unique ID in compile | No duplicates within one processor invocation | `CM008` |
| File generation failure | `IOException`/`FilerException` | `CM009` |

Disallowing arrays is a **sample policy decision**, not a Java rule claiming array fields are inherently wrong. A `final` class is also not automatically thread-safe. If extending the processor to `record`s or immutable collections, update both the contract and tests rather than silently dropping checks.

## 4. Lab File Layout

~~~text
lab/
  src/
    api/com/example/contract/CheckedModel.java
    processor/com/example/processor/CheckedModelProcessor.java
    model/com/example/model/PurchaseOrder.java
    model/com/example/model/CustomerRef.java
    app/com/example/app/DemoMain.java
    invalid/com/example/invalid/InvalidModel.java
    invalid/com/example/invalid/DuplicateContract.java

  processor-classes/
  generated-sources/
  classes/
  invalid-classes/
  invalid-generated/
~~~

`processor-classes` holds the compiled annotation API and processor first. `generated-sources` receives Java files emitted via `javac -s`. `classes` holds compiled models, generated Java classes, and generated resources. Negative-test directories are isolated so artifacts from one run never leak into another.

## 5. File `CheckedModel.java`

Placed at `src/api/com/example/contract/CheckedModel.java`:

~~~java
package com.example.contract;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface CheckedModel {
    String id();
    int version() default 1;
}
~~~

**Explanation:** annotation member `id` is required; `version` defaults to 1. `@Target(TYPE)` only restricts the annotation to type declarations; the processor still checks `CLASS` and `TOP_LEVEL`. The annotation itself does not generate code, validate fields, or run constructors — those responsibilities belong to the processor and the application.

## 6. File `CheckedModelProcessor.java`

Placed at `src/processor/com/example/processor/CheckedModelProcessor.java`:

~~~java
package com.example.processor;

import com.example.contract.CheckedModel;
import java.io.IOException;
import java.io.Writer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.FilerException;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.Modifier;
import javax.lang.model.element.NestingKind;
import javax.lang.model.element.TypeElement;
import javax.lang.model.type.TypeKind;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;
import javax.tools.StandardLocation;

@SupportedAnnotationTypes("com.example.contract.CheckedModel")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class CheckedModelProcessor extends AbstractProcessor {
    private final Set<String> generated = new HashSet<>();
    private final Map<String, String> idOwners = new HashMap<>();

    private void error(Element element, String code, String message) {
        processingEnv.getMessager().printMessage(
                Diagnostic.Kind.ERROR, code + ": " + message, element);
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) return true;
        for (Element element : round.getElementsAnnotatedWith(CheckedModel.class)) {
            if (!(element instanceof TypeElement type)
                    || type.getKind() != ElementKind.CLASS
                    || type.getNestingKind() != NestingKind.TOP_LEVEL) {
                error(element, "CM001", "@CheckedModel requires a top-level class");
                continue;
            }

            boolean valid = true;
            if (!type.getModifiers().contains(Modifier.PUBLIC)
                    || !type.getModifiers().contains(Modifier.FINAL)) {
                error(type, "CM002", "model class must be public final");
                valid = false;
            }

            CheckedModel spec = type.getAnnotation(CheckedModel.class);
            String id = spec.id();
            if (!id.matches("[a-z][a-z0-9-]{2,31}")) {
                error(type, "CM003", "id must be lowercase kebab-case, 3..32 chars");
                valid = false;
            }
            if (spec.version() <= 0) {
                error(type, "CM004", "version must be positive");
                valid = false;
            }

            List<String> fieldNames = new ArrayList<>();
            for (Element field : type.getEnclosedElements()) {
                if (field.getKind() != ElementKind.FIELD
                        || field.getModifiers().contains(Modifier.STATIC)) {
                    continue;
                }
                fieldNames.add(field.getSimpleName().toString());
                if (!field.getModifiers().contains(Modifier.PRIVATE)
                        || !field.getModifiers().contains(Modifier.FINAL)) {
                    error(field, "CM005", "instance fields must be private final");
                    valid = false;
                }
                if (field.asType().getKind() == TypeKind.ARRAY) {
                    error(field, "CM006", "array fields are not allowed in this contract");
                    valid = false;
                }
            }
            if (fieldNames.isEmpty()) {
                error(type, "CM007", "model needs at least one instance field");
                valid = false;
            }
            if (!valid) continue;

            String name = type.getQualifiedName().toString();
            String earlier = idOwners.putIfAbsent(id, name);
            if (earlier != null && !earlier.equals(name)) {
                error(type, "CM008", "duplicate contract id " + id
                        + " already used by " + earlier);
                continue;
            }
            if (!generated.add(name)) continue;
            Collections.sort(fieldNames);
            try {
                writeFiles(type, id, spec.version(), fieldNames);
            } catch (IOException ex) {
                error(type, "CM009", "cannot create generated files: " + ex.getMessage());
            }
        }
        return true;
    }

    private void writeFiles(TypeElement type, String id, int version,
                            List<String> fields) throws IOException {
        String originalName = type.getQualifiedName().toString();
        String pkg = processingEnv.getElementUtils().getPackageOf(type)
                .getQualifiedName().toString();
        String simpleName = type.getSimpleName() + "Contract";
        String generatedName = pkg.isEmpty() ? simpleName : pkg + "." + simpleName;
        String fieldList = String.join(",", fields);

        JavaFileObject javaFile = processingEnv.getFiler()
                .createSourceFile(generatedName, type);
        try (Writer w = javaFile.openWriter()) {
            if (!pkg.isEmpty()) w.write("package " + pkg + ";\n\n");
            w.write("@javax.annotation.processing.Generated("
                    + "\"com.example.processor.CheckedModelProcessor\")\n");
            w.write("public final class " + simpleName + " {\n");
            w.write("    public static final String MODEL = \"" + originalName + "\";\n");
            w.write("    public static final String ID = \"" + id + "\";\n");
            w.write("    public static final int VERSION = " + version + ";\n");
            w.write("    public static final String FIELDS = \"" + fieldList + "\";\n");
            w.write("    private " + simpleName + "() {}\n");
            w.write("}\n");
        }

        var resource = processingEnv.getFiler().createResource(
                StandardLocation.CLASS_OUTPUT, "",
                "META-INF/contracts/" + originalName + ".properties", type);
        try (Writer w = resource.openWriter()) {
            w.write("contract.id=" + id + "\n");
            w.write("contract.version=" + version + "\n");
            w.write("model.class=" + originalName + "\n");
            w.write("fields=" + fieldList + "\n");
        }
    }
}
~~~

### 6.1. `@SupportedAnnotationTypes`

`@SupportedAnnotationTypes("com.example.contract.CheckedModel")` must use the fully qualified annotation name. Avoid declaring `"*"` and claiming every annotation unintentionally: a universal processor can prevent other processors from receiving annotations. Here the processor handles only `@CheckedModel`.

### 6.2. `@SupportedSourceVersion`

`@SupportedSourceVersion(SourceVersion.RELEASE_17)` declares support for Java 17 source models. This lesson always compiles the app with `--release 17`, even though tests run on OpenJDK 24. To process newer Java source grammars at JDK 26, verify the processor against new `ElementKind`/grammar constructs and update the supported source version accordingly.

### 6.3. `Diagnostic.Kind.ERROR`

`processingEnv.getMessager().printMessage(Diagnostic.Kind.ERROR, ..., element)` reports errors to `javac`/IDEs and causes the compiler to exit non-zero. On invalid source, it can report **multiple error codes** so developers can fix everything in one pass. Never use `System.out.println` instead of compiler diagnostics; standard output does not fail compilation.

### 6.4. Why Not Use `Class.forName`?

An annotated type being compiled may not yet exist as a classfile. `TypeElement`, `Element.getModifiers`, and `TypeMirror.getKind` describe the declaration without loading or initializing the model. Reflection inside a processor also risks accidentally loading a stale class of the same name from the build classpath.

### 6.5. `processed` Set and `idOwners` Map

`generated` tracks already-processed fully qualified types so `Filer.createSourceFile` is not called again in subsequent rounds. `idOwners` detects duplicate IDs within **a single compiler/processor invocation**. That map has **no** visibility into modules compiled in separate invocations, so it must not be treated as a system-wide uniqueness registry. In incremental builds compiling only one file, duplicate IDs may go unchecked across the project; build a dedicated aggregator/registry if needed.

### 6.6. Deterministic Sorting

`Collections.sort(fieldNames)` ensures `FIELDS` and the resource have stable ordering, e.g., `amountCents,orderId`, regardless of declaration order. Generated code omits timestamps and random tokens, making builds reproducible and diffs clean. The ID regex limits characters to ASCII so Java-string and `.properties` escaping issues cannot arise in the fixture. If an annotation permits arbitrary text, escape properly for Java/properties syntax or use a standard generator.

### 6.7. `createSourceFile` and `createResource`

`Filer.createSourceFile(generatedName,type)` creates source in `SOURCE_OUTPUT` (typically `-s`), and closing the `Writer` registers the new source for the next compiler round. `createResource(StandardLocation.CLASS_OUTPUT, "", relativePath, type)` creates a resource in class output `-d`. Resources **do not become Java source** and do not trigger extra annotation-processing rounds on their own.

Passing `type` to both methods supplies the **originating element**, an important hint letting build tools track which source an output depends on. However, this hint alone **does not guarantee** every incremental build tool classifies the processor as isolating: Gradle/Maven/plugin conventions still apply.

### 6.8. Never Generate Java Source in the Final Round

`round.processingOver()==true` indicates the final round. Sources created then will not pass through another annotation-processing round; therefore the processor returns `true` without generating files. Aggregate outputs require an explicit strategy; this lesson emits **per-model source and resource files** as soon as each annotated element is visited, avoiding dependence on final-round source generation.

### 6.9. Avoiding `FilerException`

Within a single processor run, a given pathname may only be created once per `Filer` constraints. Calling `createSourceFile` twice for the same FQN or overwriting initial inputs throws `FilerException`. Never fall back to `Files.write` to write directly into the source tree or output directory: that breaks compiler/incremental tracking. Report `CM009`, fail the build, clean intermediate outputs, and fix the naming rule.

### 6.10. Failure Does Not Automatically Roll Back All Files

If source creation succeeds and `createResource` fails later, intermediate generated sources may remain on disk. Because `Messager` emitted `ERROR`, compilation must be treated as failed; pipelines must never publish artifacts from a failed run. Use clean output directories or build isolation so stale files never bleed into subsequent builds.

### 6.11. `@Generated` Is a Modern Annotation

`@javax.annotation.processing.Generated` (Java 9+) marks tool-generated sources with `SOURCE` retention; it neither registers services nor alters runtime behavior. In this lesson, generated Java carries the marker so developers and IDEs recognize the file is processor-owned. Never let developers edit generated files as a source of truth, because the next build overwrites them.

## 7. File `PurchaseOrder.java` (Valid Model)

~~~java
package com.example.model;

import com.example.contract.CheckedModel;

@CheckedModel(id = "purchase-order", version = 2)
public final class PurchaseOrder {
    private final String orderId;
    private final long amountCents;

    public PurchaseOrder(String orderId, long amountCents) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId required");
        }
        if (amountCents < 0) {
            throw new IllegalArgumentException("amountCents must be >= 0");
        }
        this.orderId = orderId;
        this.amountCents = amountCents;
    }

    public String orderId() { return orderId; }
    public long amountCents() { return amountCents; }
}
~~~

This model satisfies all compile-time rules: `public final`, valid ID, positive version, two `private final` instance fields, and no arrays. The constructor performs **runtime validation**, underscoring that correctness cannot be delegated entirely to the annotation processor.

## 8. File `CustomerRef.java` (Second Model)

~~~java
package com.example.model;

import com.example.contract.CheckedModel;

@CheckedModel(id = "customer-ref", version = 1)
public final class CustomerRef {
    private final String customerId;

    public CustomerRef(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId required");
        }
        this.customerId = customerId;
    }

    public String customerId() { return customerId; }
}
~~~

This model tests generating **two independent output pairs** in the same compilation. `customer-ref` differs from `purchase-order`, avoiding `CM008`. It has one field, a positive version, and its own constructor validation.

## 9. Generated Java and Generated Resource

### 9.1. Generated `PurchaseOrderContract.java`

`generated-sources/com/example/model/PurchaseOrderContract.java` is emitted by the processor; **do not write this file by hand**:

~~~java
package com.example.model;

@javax.annotation.processing.Generated("com.example.processor.CheckedModelProcessor")
public final class PurchaseOrderContract {
    public static final String MODEL = "com.example.model.PurchaseOrder";
    public static final String ID = "purchase-order";
    public static final int VERSION = 2;
    public static final String FIELDS = "amountCents,orderId";
    private PurchaseOrderContract() {}
}
~~~

The compiler compiles this source into `classes/com/example/model/PurchaseOrderContract.class`. `static final` constants can be inlined at compile time; if metadata must change dynamically at runtime, use a suitable interface/protocol instead of build-time constants.

### 9.2. Generated Resource

`classes/META-INF/contracts/com.example.model.PurchaseOrder.properties`:

~~~properties
contract.id=purchase-order
contract.version=2
model.class=com.example.model.PurchaseOrder
fields=amountCents,orderId
~~~

This file sits in `CLASS_OUTPUT`, so it can be packaged into the application JAR alongside compiled `.class` files. `Properties.load(InputStream)` reads ASCII properties cleanly in the lab. When resources contain Unicode or `=`, `:`, `\`, or newlines, apply proper properties encoding/escaping rather than concatenating arbitrary annotation text and assuming valid parsing.

### 9.3. Do Not Confuse Resources with Processor Service Files

`META-INF/contracts/...` is an application-specific convention. `META-INF/services/javax.annotation.processing.Processor` (if used) is a **service provider configuration file** allowing `javac` to discover processors. Their purposes are completely distinct: a custom resource never runs a processor, and processor registration never builds a runtime business registry.

## 10. File `DemoMain.java` Reading Real Outputs

~~~java
package com.example.app;

import com.example.model.CustomerRefContract;
import com.example.model.PurchaseOrder;
import com.example.model.PurchaseOrderContract;
import java.io.InputStream;
import java.util.Properties;

public final class DemoMain {
    static void check(boolean okay, String message) {
        if (!okay) throw new AssertionError(message);
    }

    static Properties readResource(String name) throws Exception {
        Properties props = new Properties();
        try (InputStream stream = DemoMain.class.getClassLoader()
                .getResourceAsStream("META-INF/contracts/" + name + ".properties")) {
            check(stream != null, "generated resource missing: " + name);
            props.load(stream);
        }
        return props;
    }

    public static void main(String[] args) throws Exception {
        Class<?> generated = Class.forName("com.example.model.PurchaseOrderContract");
        check(generated != null, "generated class not compiled");
        check("purchase-order".equals(PurchaseOrderContract.ID), "id");
        check(PurchaseOrderContract.VERSION == 2, "version");
        check("com.example.model.PurchaseOrder".equals(PurchaseOrderContract.MODEL), "model");
        check("amountCents,orderId".equals(PurchaseOrderContract.FIELDS), "fields");

        Properties props = readResource("com.example.model.PurchaseOrder");
        check(PurchaseOrderContract.ID.equals(props.getProperty("contract.id")),
                "id mismatch");
        check("2".equals(props.getProperty("contract.version")), "version mismatch");
        check(PurchaseOrderContract.MODEL.equals(props.getProperty("model.class")),
                "model mismatch");
        check(PurchaseOrderContract.FIELDS.equals(props.getProperty("fields")),
                "fields mismatch");

        check("customer-ref".equals(CustomerRefContract.ID), "second id");
        Properties second = readResource("com.example.model.CustomerRef");
        check("customer-ref".equals(second.getProperty("contract.id")),
                "second resource");

        PurchaseOrder order = new PurchaseOrder("PO-1", 1500);
        check("PO-1".equals(order.orderId()) && order.amountCents() == 1500,
                "business behavior");
        boolean invalidRejected = false;
        try {
            new PurchaseOrder("PO-2", -1);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "runtime business invariant");

        System.out.println("generated-class-loadable=true");
        System.out.println("metadata-id=" + PurchaseOrderContract.ID);
        System.out.println("metadata-version=" + PurchaseOrderContract.VERSION);
        System.out.println("metadata-model=" + PurchaseOrderContract.MODEL);
        System.out.println("metadata-fields=" + PurchaseOrderContract.FIELDS);
        System.out.println("resource-id=" + props.getProperty("contract.id"));
        System.out.println("resource-version=" + props.getProperty("contract.version"));
        System.out.println("resource-model=" + props.getProperty("model.class"));
        System.out.println("resource-fields=" + props.getProperty("fields"));
        System.out.println("second-generated-model=" + CustomerRefContract.ID);
        System.out.println("second-resource=" + second.getProperty("contract.id"));
        System.out.println("negative-amount-rejected=" + invalidRejected);
        System.out.println("tests=PASS");
    }
}
~~~

**Explanation:** `Class.forName` confirms the generated class was compiled and is loadable; checking only `static final` constants can pass even if inlined, making this check worthwhile. `readResource` confirms the `CLASS_OUTPUT` resource is packaged on the runtime classpath. Assertions cross-check generated class metadata against the resource and test the runtime constructor invariant. They verify **two distinct generated artifacts**, not merely that the processor callback ran.

## 11. Complete Java 17+ Build and Run Commands

### 11.1. Compile the Annotation API and Processor First

With Bash/Linux/macOS inside `lab`:

~~~bash
mkdir -p processor-classes classes generated-sources

javac -encoding UTF-8 --release 17 -proc:none \
  -d processor-classes \
  src/api/com/example/contract/CheckedModel.java \
  src/processor/com/example/processor/CheckedModelProcessor.java
~~~

PowerShell/Windows:

~~~powershell
New-Item -ItemType Directory -Force -Path processor-classes,classes,generated-sources | Out-Null
javac -encoding UTF-8 --release 17 -proc:none -d processor-classes src/api/com/example/contract/CheckedModel.java src/processor/com/example/processor/CheckedModelProcessor.java
~~~

`-proc:none` during bootstrap prevents the compiler from running processors while compiling the processor itself. `processor-classes` holds the annotation API and compiled processor.

### 11.2. Compile Models with Generated Sources

Bash:

~~~bash
javac -encoding UTF-8 --release 17 \
  -cp processor-classes \
  -processorpath processor-classes \
  -processor com.example.processor.CheckedModelProcessor \
  -d classes -s generated-sources -XprintRounds \
  src/model/com/example/model/PurchaseOrder.java \
  src/model/com/example/model/CustomerRef.java \
  src/app/com/example/app/DemoMain.java

java -cp classes:processor-classes com.example.app.DemoMain
~~~

PowerShell:

~~~powershell
javac -encoding UTF-8 --release 17 -cp processor-classes -processorpath processor-classes -processor com.example.processor.CheckedModelProcessor -d classes -s generated-sources -XprintRounds src/model/com/example/model/PurchaseOrder.java src/model/com/example/model/CustomerRef.java src/app/com/example/app/DemoMain.java
java -cp "classes;processor-classes" com.example.app.DemoMain
~~~

On Windows, the classpath separator is `;`; Linux/macOS uses `:`. `-cp` lets the compiler resolve annotation types, `-processorpath` loads the processor, `-processor` selects the processor explicitly, `-s` receives generated Java sources, and `-d` receives compiled classes and resources.

### 11.3. Round Output on OpenJDK 24

The test suite ran `-XprintRounds` and observed **three rounds**:

~~~text
Round 1: original PurchaseOrder, CustomerRef, DemoMain; @CheckedModel
Round 2: generated PurchaseOrderContract, CustomerRefContract; @Generated
Round 3: no new input; processingOver=true (final round)
~~~

This is a **summary** of the compiler output fields, not a character-for-character transcript of `-XprintRounds`. Actual compiler output prints fully qualified names and may vary in ordering or round count when additional processors are present.

The test harness also counted outputs:

~~~text
generated-java-files=2
generated-resources=2
~~~

These two lines come from the test harness, **not** stdout emitted by `javac`. Two annotated classes exist, and each produces one source and one resource.

### 11.4. Verified Exact `DemoMain` Stdout

Executed successfully on OpenJDK 24 with `javac --release 17`:

~~~text
generated-class-loadable=true
metadata-id=purchase-order
metadata-version=2
metadata-model=com.example.model.PurchaseOrder
metadata-fields=amountCents,orderId
resource-id=purchase-order
resource-version=2
resource-model=com.example.model.PurchaseOrder
resource-fields=amountCents,orderId
second-generated-model=customer-ref
second-resource=customer-ref
negative-amount-rejected=true
tests=PASS
~~~

**Reading the output:** the generated Java class is loadable, ID/version/model/field metadata are accurate, the `CLASS_OUTPUT` resource is readable and matches identically, the second model also produced artifacts, and the constructor blocks negative amounts. Zero external dependencies, databases, or network calls.

## 12. Negative Test: `InvalidModel.java`

A processor that generates code for valid sources but fails to reject invalid ones **does not enforce invariants**. We must test that the compiler fails with the exact diagnostic codes.

Place `src/invalid/com/example/invalid/InvalidModel.java`:

~~~java
package com.example.invalid;

import com.example.contract.CheckedModel;

@CheckedModel(id = "Bad ID", version = 0)
public class InvalidModel {
    public String mutableName;
    private final String[] tags = {"x"};
}
~~~

Specific violations:

- Class is not `final` → `CM002`.
- ID contains uppercase/space → `CM003`.
- Version is 0 → `CM004`.
- Field `mutableName` is not `private final` → `CM005`.
- Field `tags` is an array → `CM006`.

### 12.1. Negative-Compile Command

Bash:

~~~bash
mkdir -p invalid-classes invalid-generated
javac -encoding UTF-8 --release 17 \
  -cp processor-classes \
  -processorpath processor-classes \
  -processor com.example.processor.CheckedModelProcessor \
  -d invalid-classes -s invalid-generated \
  src/invalid/com/example/invalid/InvalidModel.java
~~~

This command **is expected to return a non-zero exit code**. Do not treat `javac`'s stderr as an abnormal failure of the test runner; tests must assert both the exit code and diagnostic codes. In PowerShell 5.1 with `$ErrorActionPreference='Stop'`, a native tool writing to stderr during negative compilation can throw `NativeCommandError` before diagnostics are read. Temporarily switch to `Continue` for that test and restore afterward.

### 12.2. Verified Negative Harness Output

~~~text
negative-compile-failed=true
negative-diagnostics=CM002,CM003,CM004,CM005,CM006
invalid-generated-output-absent=true
tests=PASS
~~~

This is **normalized stdout from the test harness**, not verbatim `javac` diagnostics with file paths and line numbers. The test inspects compiler diagnostics, asserts `CM002`–`CM006` and a non-zero exit code, and verifies no generated source or resource exists for the invalid model in the isolated test directory.

### 12.3. Why Report Multiple Errors in One Pass?

The processor sets `valid=false` yet keeps checking remaining instance fields and annotation members so the developer can fix all rule violations after **a single compile**. After flagging invalidity, the processor executes `continue` before calling `Filer`. Never generate metadata from a model that failed validation.

### 12.4. Build Failure Does Not Roll Back All Outputs Automatically

If one valid model and one invalid model are compiled in the same invocation, the valid model's source/resource **may already have been written before** `javac` reports a compilation error. Presence of intermediate files does not mean the build succeeded. Pipelines must **publish only when `javac` exits 0** and build into clean/isolated output directories to prevent stale artifacts.

## 13. Negative Test: Duplicate ID

Place `DuplicateContract.java`:

~~~java
package com.example.invalid;

import com.example.contract.CheckedModel;

@CheckedModel(id = "purchase-order", version = 1)
public final class DuplicateContract {
    private final String ref = "duplicate";
}
~~~

Compile this alongside `PurchaseOrder.java` in **one** `javac` invocation; both specify `id="purchase-order"`. `Map<String,String> idOwners` catches the duplicate, reports `CM008`, and fails compilation.

~~~bash
mkdir -p duplicate-classes duplicate-generated
javac -encoding UTF-8 --release 17 \
  -cp processor-classes \
  -processorpath processor-classes \
  -processor com.example.processor.CheckedModelProcessor \
  -d duplicate-classes -s duplicate-generated \
  src/model/com/example/model/PurchaseOrder.java \
  src/invalid/com/example/invalid/DuplicateContract.java
~~~

Verified test output:

~~~text
duplicate-id-compile-failed=true
duplicate-id-diagnostic=CM008
tests=PASS
~~~

**Limitation:** the order in which the processor visits the two classes is not guaranteed, so do not assert "ID originally belonged to PurchaseOrder" in the diagnostic; assert only `CM008` and a non-zero exit code. If a model is compiled in a separate module or incremental run, the processor's `Map` will not see its ID. Project-wide uniqueness requires a higher-level aggregator or registry.

## 14. Testing `-proc:none`: No Generated Artifacts

With `-proc:none`, the compiler compiles annotation-bearing models **without running processors**:

~~~bash
mkdir -p no-proc-classes no-proc-generated
javac -encoding UTF-8 --release 17 -proc:none \
  -cp processor-classes \
  -d no-proc-classes -s no-proc-generated \
  src/model/com/example/model/PurchaseOrder.java \
  src/model/com/example/model/CustomerRef.java
~~~

The test verifies:

~~~text
proc-none-generated-output-absent=true
tests=PASS
~~~

If `DemoMain.java` is also compiled into a **clean output directory** with `-proc:none`, `javac` will fail to find `PurchaseOrderContract`/`CustomerRefContract`. If stale generated classes remain from a previous run, compilation could accidentally succeed; always clean output directories when testing annotation-processing configuration.

### 14.1. Distinguishing `-proc` Modes

| Option | Runs processors? | Compiles Java classes? |
| --- | --- | --- |
| `-proc:none` | No | Yes |
| `-proc:only` | Yes | Does not compile source classes |
| `-proc:full` | Yes | Yes |
| `-processor FQN` in compilation | Yes, processor explicitly configured | Yes unless `-proc:only` is set |

Starting in **JDK 23**, `javac` requires explicit annotation-processing configuration instead of implicitly scanning processors on the classpath. Specify `-processor`/`--processor-path` as in the lab or configure your build tool explicitly. Never rely on `-proc:full` with an uncontrolled classpath full of processors: which processor version executes should always remain deterministic.

## 15. Multiple Processing Rounds and Safe Authoring

### 15.1. Round Lifecycle

`process` can be called multiple times on the **same processor instance**. `RoundEnvironment.getElementsAnnotatedWith` returns elements for the current round. When `Filer` closes a newly created Java source, the compiler feeds it into the next round; the final round has `processingOver()==true`. Never generate new Java sources in the final round because no subsequent annotation-processing round will process them.

### 15.2. Avoiding Duplicate Output

Within one compilation run, `Filer` forbids creating the same pathname twice via a create method. `Set generated` prevents recreating `PurchaseOrderContract` on later rounds. If `FilerException` ever occurs, never overwrite with `FileWriter` outside `Filer`; report `CM009` and fix your naming or round-tracking state.

### 15.3. Coordinating Multiple Processors

Another processor might generate a source carrying `@CheckedModel` in round 1; `CheckedModelProcessor` will see it in a later round. Generating **one metadata class and resource per model** allows per-model processing across rounds without emitting an aggregate Java registry prematurely. If **one** unified registry across all generated models is needed, design aggregation carefully and test multi-round and multi-module builds.

### 15.4. `errorRaised` and `processingOver`

`round.errorRaised()` reports that an error was raised in a **previous round**; it does not substitute for validating current-round elements. `round.processingOver()` marks the final round; it does not mean the overall compiler run published artifacts successfully.

### 15.5. Source Files and Resource Files Have Different Semantics

`Filer.createSourceFile` creates Java source tracked by compiler rounds; `Filer.createResource` creates an auxiliary file that does not become Java source and is not compiled. Resources can be packaged into the final JAR and read by the app's class loader; test packaging and output paths rather than relying on IDE-specific path coincidences.

## 16. Build Tool Integration and Security

### 16.1. Service Registration as an Alternative

Instead of `-processor FQN`, a processor can register under:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

with contents:

~~~text
com.example.processor.CheckedModelProcessor
~~~

This is the **processor JAR's service provider configuration**, not the custom model resource `META-INF/contracts`. On JDK 23+, still configure the annotation processor path/module path or explicit opt-in per compiler/build tool instead of assuming implicit discovery from the runtime classpath.

### 16.2. Maven/Gradle

In production, publish the annotation API and processor as versioned artifacts. Gradle uses the `annotationProcessor` configuration; Maven Compiler Plugin has corresponding processor/dependency settings. Verify that both IDE and CI run the pinned processor version, that generated sources go under the build directory, and that resources are packaged. Never leave processor classes/modules unintentionally on the application runtime classpath when not required.

### 16.3. Processors Are Executable Build-Time Code

A processor runs inside `javac`'s JVM with build-time permissions to read files, environment variables, or the network depending on the environment. Allow only reviewed/pinned dependencies, run inside an appropriate CI sandbox, and never construct file paths or arbitrary Java code from untrusted annotation strings. A primary reason JDK 23 changed its default was to **prevent implicit execution of classpath processors**.

### 16.4. Incremental Compilation

Passing `originatingElements` is good practice so build tools know which source produced an output. By itself, however, it is not enough to claim isolating/aggregating incremental support across all Gradle/Maven plugins. Tests must cover adding, deleting, and renaming models, purging stale outputs, and detecting duplicate IDs across separate compilation tasks.

### 16.5. Module Path

`javax.annotation.processing` resides in `java.compiler`. A named module implementing a processor may need:

~~~java
module com.example.processor {
    requires java.compiler;
    // provides Processor with implementation if using processor module path.
}
~~~

This is a **snippet**, not a complete runnable `module-info.java`; use `--processor-module-path` and declare `provides javax.annotation.processing.Processor with com.example.processor.CheckedModelProcessor;` when using modular service discovery. The classpath lab omits modules to keep focus on processor logic.

## 17. QA Checklist and Common Pitfalls

| Condition | What Must Be Observed |
| --- | --- |
| Annotation processor compiled first | `CheckedModelProcessor.class` on processor path |
| Annotation type on compile classpath | `javac` resolves `@CheckedModel` |
| Processor selected explicitly | `-processor com.example.processor.CheckedModelProcessor` |
| App compiled targeting Java 17 | `--release 17` |
| `public final` model | `PASS` |
| Invalid non-final model | `CM002` |
| Malformed ID | `CM003` |
| Version ≤ 0 | `CM004` |
| Mutable/public instance field | `CM005` |
| Array field | `CM006` |
| Zero instance fields | `CM007` |
| Duplicate ID in same invocation | `CM008` |
| Duplicate source file creation | `FilerException`/`CM009` |
| Round 1 | Annotated models |
| Round 2 | Generated metadata classes |
| Final round | `processingOver=true` |
| Generated Java source | Two `*Contract.java` files |
| Generated resource | Two `*.properties` files |
| Generated classes compiled | `Class.forName` succeeds |
| Generated resource packaged | `getResourceAsStream` non-null |
| ID/version/model/fields | Source and resource metadata match |
| Field ordering | Alphabetically sorted |
| Constructor runtime invariant | Negative amount rejected |
| Invalid model compiler exit | Non-zero |
| Invalid generated output | Absent in isolated test dir |
| `-proc:none` | No metadata generated |
| Clean build | Independent of stale artifacts |
| JDK 23+ | Explicit processor configuration |
| IDE build | Generated source directory recognized |
| Module builds | Proper processor path / module path |
| Security | Trusted/pinned processor dependencies |
| Reproducibility | No timestamps, randomness, or unordered output |
| Error messages | `Diagnostic.Kind.ERROR` with stable error codes |
| Published artifacts | Only after entire build passes |

### 17.1. Common Design Mistakes

**Testing only that the processor callback ran:** fails to verify actual outputs. Test that generated classes are loadable, resources are packaged, and metadata matches.

**Writing generated Java into `src/main/java`:** mixes generated code with handwritten source and risks overwriting work. Use `Filer` and build output directories.

**Generating artifacts for invalid models:** fails compilation while leaving stale outputs that could be published by mistake. Skip generation on invalid elements and publish only after the entire build passes.

**Equating `public final` with deep immutability:** false, especially with mutable reference fields. Separate structural contract checks from runtime/business invariants.

**Assuming the ID-owners map is global:** false for incremental and multi-module builds.

**Allowing repeated creation of the same output file:** causes `FilerException` or stale artifacts. Track rounds and enforce stable output names.

**Using `Class.forName` reflection inside the processor:** compiler models and runtime classes exist at different phases and class loaders. Use the `Elements`/`Types` API.

**Forgetting explicit processor config on JDK 23+:** annotated sources compile silently without generating metadata, only breaking when app code references generated types. Configure processors explicitly and keep `-proc:none`/clean-build tests.

**Depending on compiler-specific stderr line formatting:** test harnesses should check `CM002`–`CM008` codes and exit codes rather than brittle absolute temp paths.

**Writing resources by concatenating arbitrary text:** breaks escaping/encoding; the lab restricts IDs to ASCII and valid field names, while production needs standard escaping.

**Assuming all generated files roll back on compiler failure:** `Filer`/compilers are not transactional filesystems. Isolate directories, clean before building, and never publish on non-zero exits.

## 18. Self-Assessment Questions

**1.** When does an annotation processor run? — During compilation, not when the business application instantiates objects.

**2.** Why is `SOURCE` retention sufficient? — The compiler sees the annotation in source; runtime reflection does not need it.

**3.** Does `@Target(TYPE)` exclude nested classes or records? — No; the processor explicitly checks `ElementKind` and `NestingKind`.

**4.** Does returning `true` from `AbstractProcessor.process` mean validation passed? — No, it merely claims the supported annotation types.

**5.** What does `Messager` `ERROR` do? — Emits a compiler diagnostic and causes the build to fail.

**6.** How does `createSourceFile` differ from `createResource`? — Generated source enters subsequent compiler rounds; resources are auxiliary outputs.

**7.** Why pass the originating `TypeElement`? — Links generated output to its source element so build tools can track dependencies.

**8.** Why does Round 2 see generated metadata? — Because the Java `Writer` was created and closed during Round 1.

**9.** Can the final round generate new Java source to be processed in another round? — No; `processingOver=true` is the final round.

**10.** What error is `CM005`? — An instance field is not `private final`.

**11.** What does version zero trigger? — `CM004`, failing compilation.

**12.** Does `CM008` guarantee ID uniqueness across the entire repository? — No, only within one processor invocation.

**13.** Why sort field names? — For deterministic, reproducible output.

**14.** Why does the model still check `amountCents` at runtime? — The processor cannot know runtime constructor arguments.

**15.** Why is `Class.forName` on the generated class a useful test? — `static final` constants can be inlined, so confirming the class actually exists is valuable.

**16.** What happens if the resource is missing from the JAR? — Runtime `getResourceAsStream` returns `null`; check `CLASS_OUTPUT` and packaging.

**17.** Does `-proc:none` make `@CheckedModel` sources invalid syntax? — Annotated sources still compile; the processor simply does not run.

**18.** How does `-proc:only` differ from `-proc:full`? — `only` runs annotation processing without compiling classes; `full` does both.

**19.** Which JDK changed implicit classpath processor discovery defaults? — JDK 23.

**20.** Should an unverified processor JAR be used in CI? — No, processors execute arbitrary code with build-time permissions.

**21.** What typically causes `FilerException`? — Creating duplicate paths/FQNs or colliding with initial inputs within one compilation.

**22.** Can a late compilation failure leave partial generated files behind? — Yes; clean outputs and block publishing on non-zero exit.

**23.** Can Java records work with an annotation processor? — The API supports them, though this lab's policy accepts only `CLASS`; extending it requires updated rules and tests.

**24.** Are third-party libraries required for this example? — No, it uses standard Java SE 17+ APIs only.

## 19. Advanced Exercises

1. Run the entire lab on JDK 17, 21, and 24/26 with `--release 17` and compare generated artifacts.
2. Change `id` to `"Bad ID"` and observe `CM003`.
3. Test a negative version and inspect the compiler exit code.
4. Remove `final` from a model to trigger `CM002`.
5. Add a `public` mutable field and assert `CM005`.
6. Create a class with only `static` fields and assert `CM007`.
7. Add an array instance field to trigger `CM006`.
8. Apply the annotation to a `record`, `enum`, and nested class; update the policy if you choose to support them.
9. Compile two classes with duplicate IDs in one invocation and verify `CM008`.
10. Compile each model in separate invocations to observe the limits of the in-memory uniqueness `Map`.
11. Add a second processor generating an annotated source and verify the model is processed in the next round.
12. Attempt to create the same generated FQN twice in an isolated compile and observe `FilerException`.
13. Run with `-proc:only` and confirm sources/resources are emitted without compiling app classfiles.
14. Run `-proc:none` into a clean output directory and verify generated classes are absent.
15. Run two clean builds and compare byte-level hashes of generated sources and resources.
16. Replace the `.properties` resource with JSON, add proper escaping and a reader, and test Unicode roundtrips.
17. Build an immutable-style model using `List.copyOf`, distinguishing compile-time checks from runtime deep-copy guarantees.
18. Emit generated metadata using methods instead of `static final` constants and evaluate API compatibility tradeoffs.
19. Add a `META-INF/services/javax.annotation.processing.Processor` file to the processor JAR and configure an explicit processor path.
20. Integrate with Gradle `annotationProcessor` and test IDE/CI behavior.
21. Test module-based processor discovery via `--processor-module-path`.
22. Write an in-process test harness using `javax.tools.JavaCompiler` to assert diagnostics without shell scripts.
23. Verify stale generated files are cleaned when a model is renamed or deleted.
24. Design a repo-wide registry if contract IDs must be unique across modules.
25. Audit security of processor dependencies, CI secrets, and network access.
26. Add `@SupportedOptions` and an `-Acheckedmodel.strict=true` flag, and test its behavior.
27. Write producer/consumer contract tests validating resource schema versions at runtime.
28. Inspect generated classes via reflection to ensure no unintended public mutable API exists.
29. Benchmark processor performance when thousands of models are annotated.
30. Update policies for Java 21/26 sources when needed, keeping processor compatibility tested rather than bumping versions blindly.

## 20. Current Official Documentation

- [Oracle Java SE 26 — javax.annotation.processing](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/package-summary.html): maintained compile-time processing APIs.
- [Oracle Java SE 26 — AbstractProcessor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): base processor/`process` contract.
- [Oracle Java SE 26 — Processor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Processor.html): rounds, lifecycle, claim semantics.
- [Oracle Java SE 26 — ProcessingEnvironment](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): `Messager`/`Filer`/`Elements`/`Types`/options.
- [Oracle Java SE 26 — RoundEnvironment](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): `processingOver`/`errorRaised`/`getElementsAnnotatedWith`.
- [Oracle Java SE 26 — Filer](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Filer.html): `createSourceFile`/`createResource`, originating elements, and output constraints.
- [Oracle Java SE 26 — FilerException](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/FilerException.html): same-path conflicts.
- [Oracle Java SE 26 — Messager](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Messager.html): compiler diagnostics.
- [Oracle Java SE 26 — Generated](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Generated.html): generated source marker.
- [Oracle Java SE 26 — SupportedAnnotationTypes](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/SupportedAnnotationTypes.html): FQN matching.
- [Oracle Java SE 26 — SupportedSourceVersion](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/SupportedSourceVersion.html): compiler source version.
- [Oracle Java SE 26 — TypeElement](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/TypeElement.html): source type representation.
- [Oracle Java SE 26 — ElementKind](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/ElementKind.html): `CLASS`/`FIELD`/`RECORD` kinds.
- [Oracle Java SE 26 — Modifier](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Modifier.html): declaration modifiers.
- [Oracle Java SE 26 — TypeKind](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/TypeKind.html): `ARRAY` and others.
- [Oracle Java SE 26 — StandardLocation](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardLocation.html): `SOURCE_OUTPUT`/`CLASS_OUTPUT`.
- [Oracle Java SE 26 — Diagnostic.Kind](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/Diagnostic.Kind.html): `ERROR`, `WARNING`, `NOTE`.
- [Oracle Java SE 26 — javac](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): processor options, `-s`/`-d`, rounds, Java target.
- [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): explicit annotation-processing policy change.
- [OpenJDK Inside Java — JDK 23 annotation processing](https://inside.java/2024/06/18/quality-heads-up/): recommended explicit configuration.
- [Oracle Java SE 17 — Filer](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/Filer.html): Java 17 lab API availability.
- [Oracle Java SE 17 — AbstractProcessor](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): Java 17 processor contract.

**Key Takeaway:** Annotation processing turns **structural invariants** into compiler errors and generates verifiable **Java code + resources** within the same build. `Filer.createSourceFile` produces sources processed in subsequent rounds, while `Filer.createResource` produces auxiliary files in `CLASS_OUTPUT`. `Messager.ERROR` must fail the build on invalid sources without emitting metadata for invalid models. Since **JDK 23**, configure annotation processing explicitly. A solid processor emits deterministic outputs, tracks rounds and duplicate paths, records originating elements, includes positive/negative/disabled tests, and never confuses `private final` with deep immutability. Runtime business invariants still belong in constructors and tests, and builds must publish artifacts only when the full compilation succeeds.
