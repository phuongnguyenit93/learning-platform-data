# Checking Library and Tool Support for `record` and `text block` in Modern Java

## 1. Why is “the JDK compiles it” not enough to prove the whole project is compatible?

A Java project can successfully compile source code using **record** and **text block**, yet still fail when running tests, handling JSON, using annotation processors, generating proxies, generating documentation, checking code quality, or running in CI. The reason is that **each layer of tooling understands a different aspect of Java code**:

- **Compiler (`javac`):** must recognize `record`, `"""` syntax, APIs, and language options.
- **Runtime (JVM):** must load the bytecode, recognize the `java.lang.Record` superclass, and execute constructors, accessors, and string literals.
- **Build tool (Maven/Gradle):** must use the right JDK and set `--release` appropriately for source/test.
- **IDE, formatter, linter, source analyzer:** must have a parser/inspection supporting the corresponding grammar.
- **Annotation processor/code generator:** must understand `ElementKind.RECORD`, record components, and how accessors/constructors are declared.
- **Runtime libraries (JSON/XML/ORM/DI/validation):** must know how to instantiate record objects, bind component names, and invoke the canonical constructor.
- **Testing, mocking, coverage, bytecode instrumentation:** must understand class-file format and the record model when running tests/measuring coverage.
- **CI/CD and artifact deployment:** must use the right toolchain/runtime, not just work on a laptop.

**Main answer:** test compatibility at **multiple layers**, with at least one practical **compile → test → serialize/deserialize → run → inspect output** test for record and text block on the exact **JDK, build tools, plugin versions, dependencies, and runtime** that the project will ship.

### 1.1. Relation to Java 14 and current knowledge boundaries

Java 14 is a historical milestone:

| Feature | Status at Java 14 | Stable status still in use |
| --- | --- | --- |
| **Record classes** | Preview per JEP 359 | Official from **Java 16** per JEP 395 |
| **Text blocks** | Second preview per JEP 368 | Official from **Java 15** per JEP 378 |
| **Using both record and text block in one program** | Not a finalized feature pair in Java 14 | **Java 16+**, e.g., preferring **Java 17+** |

**Do not use** `--enable-preview` to turn on record/text block in normal Java 17+ projects. Both features are already official syntax. Reusing Java 14-era instructions to “run `--enable-preview` for record/text block” is an outdated recommendation if set as a current workflow.

This lesson shows how to check **APIs/tools that are still supported**, using **Java 17** as the compatibility target for the examples and verified on JDK 24.0.2. Examples tied to Jackson, Maven, or Gradle explicitly state when separate libraries, plugins, or configurations are needed; it does not pretend they were executed if the test environment lacked those dependencies.

### 1.2. Key terms

- **Build JDK/toolchain:** the JDK actually used by Maven, Gradle, or the IDE to compile.
- **`--release 17`:** instructs the compiler to apply Java 17 language/API/bytecode target; **does not automatically choose an installed JDK on the machine**.
- **Runtime JDK:** the JDK/JRE actually used to run tests or artifacts; may differ from the build JDK.
- **Class-file major version:** information inside `.class` indicating bytecode level; Java 17 uses **major version 61**.
- **Library compatibility:** not just loading a JAR; must complete a real use case (for example reading JSON into a record).
- **Source parser compatibility:** IDE/formatter/processor must understand the source structure, including text blocks with line breaks/escapes.

Do not treat “running `java -version` in the shell” as verifying everything. A system might use one JDK for the IDE, one JDK for the Maven daemon, one JDK for the Gradle toolchain, and a different JVM inside the production container.

## 2. Language level matrix — verifiable with a real compiler

To verify whether features can compile **without preview**, test two minimal source files.

**File `RecordGate.java`:**

```java
record RecordGate(int value) {}
```

**File `TextBlockGate.java`:**

```java
class TextBlockGate {
    static final String TEXT = """
            hello
            """;
}
```

On a modern JDK capable of targeting releases 14 through 17, run sequentially:

```bash
javac --release 14 RecordGate.java
javac --release 14 TextBlockGate.java

javac --release 15 RecordGate.java
javac --release 15 TextBlockGate.java

javac --release 16 RecordGate.java
javac --release 16 TextBlockGate.java

javac --release 17 RecordGate.java
javac --release 17 TextBlockGate.java
```

**Matrix verified with JDK 24.0.2 `javac`:**

| `--release` | `record` | `text block` | Explanation |
| --- | --- | --- | --- |
| **14** | FAIL | FAIL | In Java 14, both were still preview; modern `--release` does not turn them into final syntax of 14 |
| **15** | FAIL | PASS | Text block is final, record is still preview |
| **16** | PASS | PASS | Record is final, text block is final |
| **17** | PASS | PASS | Both are stable, no preview flags used |

**How to read the result properly:** this is a test of **final syntax when compiling with current `--release`**, not instructions for resurrecting old JDK 14. A newer JDK may no longer support compiling to every older release; if `--release 14` is rejected because the compiler does not support target 14, record that as a toolchain/target availability error, not a language error.

**For applications needing both, choose `--release >=16`; for this lesson's practice, choose `17`.** However, the version of **every runtime executing the code** must also be new enough; compiling to Java 17 bytecode does not mean it can run on Java 11.

### 2.1. Verifying class-file and metadata after compilation

For example, after compiling the sample program in Section 4:

```bash
javac --release 17 -encoding UTF-8 RecordTextBlockSmoke.java
javap -v 'RecordTextBlockSmoke$Task.class'
```

Single quotes around a filename containing `$` prevent **POSIX-style shells** from expanding environment variables. Single quotes can also be used in PowerShell. This is an inspection command; adjust the class file path if you used `-d`.

In the tested compile, `javap -v` showed:

```text
major version: 61
```

A record class has superclass `java.lang.Record` and corresponding record-component metadata. For tools that read bytecode such as coverage agents or serializers, **merely encountering a class-file newer than supported** can fail before application code runs. Therefore, check **class-file-reading tools** separately against the runtime JDK.

### 2.2. When changing the compatibility baseline

If your library is distributed to products running on Java 11, you **cannot** put final record/text block in source targeting 11 and expect `--release 11` to compile. Make a clear decision:

1. **Raise the minimum runtime** of the library/product to a version that has the features.
2. Keep older source API/bytecode if older Java consumers must be supported.
3. If there are multiple artifacts/variants, plan separately with class loader, module path, publishing metadata, and CI matrix tests.
4. Do not use “a newer compiler can still read the code” to mask differences between compile target and customer runtime.

`--release` checks the Java SE API of a supported version; **it does not automatically verify** that all third-party dependencies are compatible with that runtime.

## 3. Record characteristics that libraries must understand

A record:

```java
public record User(String name, int age) {}
```

is a **special kind of class** with record components `name` and `age`. Java automatically provides:

- `private final` component fields, and accessors `name()`, `age()`.
- A canonical constructor taking all components in declaration order.
- `equals`, `hashCode`, and `toString` based on the components.
- Superclass `java.lang.Record`; a record class is implicitly **final** and cannot be extended by subclassing.
- Metadata for reflection to recognize `Class.isRecord()` and `Class.getRecordComponents()`.

**Major compatibility note:** the accessor generated by a record is **`name()`**, not automatically JavaBeans-style **`getName()`**. A library that only looks for `getX()/setX()` may fail to read `name` or be unable to assign to final fields.

### 3.1. Canonical constructor and data constraints

Records allow a **compact constructor** to validate or normalize parameters before Java assigns them to fields:

```java
public record Task(String label, int retries) {
    public Task {
        label = java.util.Objects.requireNonNull(label).strip();
        if (label.isEmpty() || retries < 0) {
            throw new IllegalArgumentException("invalid task");
        }
    }
}
```

When a library deserializes JSON or binds data into `Task`, it must invoke the **canonical constructor** properly. If data bypasses the constructor or passes wrong names/types/values, behavior will differ from the record contract.

What to test:

- Do JSON/XML field names match the components?
- Is a single-component object treated as **properties-based** or delegating?
- Do missing values become `null`/zero? Does the constructor accept them?
- Is validation in the compact constructor executed and the error surfaced meaningfully?
- Does the library bind annotations placed on a record component to constructor parameters, fields, or accessors as expected?
- How do naming strategies (snake_case/camelCase), generics, nested records, and collections behave?

### 3.2. Records are **shallowly immutable**, not automatically deep immutable

`private final` prevents reassigning a field reference after constructing the record, but **does not automatically copy** lists/arrays or nested objects. For example, `record Box(List<String> items) {}` still holds a reference to a `List` that can be modified outside the record.

If the contract requires an unmodifiable collection, use `List.copyOf(...)` in the canonical/compact constructor and test after mutating the original list. Even `List.copyOf` only copies the **structure** of the list and retains references to elements; if an element is mutable, it does not automatically become deep immutable.

For arrays, `record Bytes(byte[] value) {}` does not have content-based value equality for the array in the way you might expect: the record `equals` method uses array reference semantics. If you want deep immutability/value equality for bytes, design an appropriate wrapper with `equals/hashCode` or change the API rather than assuming a record solves it.

### 3.3. Frameworks that generate proxies/subclasses

Some ORM/DI/proxy tooling expects a **non-final class**, a no-argument constructor, and setters to instantiate/hydrate entities. Records are not suitable as a **drop-in replacement for every mutable/proxied JPA entity**.

However, records are often well suited as **DTOs, API responses, projections, events, or immutable configuration values**, **if the specific framework/version supports them**. Some libraries can use constructor-based mapping or dedicated final-class proxy mechanisms; do not conclude that every framework lacks record support. Write integration tests **on the exact framework version** and code path in use.

### 3.4. Reflection and annotation processors

In Java 17+, key APIs include:

- `Class.isRecord()`.
- `Class.getRecordComponents()`.
- `java.lang.reflect.RecordComponent`: `getName()`, `getType()`, `getAccessor()`, annotations.
- `javax.lang.model.element.ElementKind.RECORD` for compile-time processors.
- `TypeElement.getRecordComponents()` to retrieve components in the annotation processing model.
- `javax.lang.model.element.RecordComponentElement`.
- `java.lang.annotation.ElementType.RECORD_COMPONENT` when declaring an annotation targeting components.

An annotation on a record component can be **propagated** to the field, accessor, or canonical constructor parameter depending on the annotation's `@Target`. Do not assume a scanner checking only fields or only getters is sufficient.

**A tool that supports Java 17 class files does not necessarily have a record/text-block parser for source files.** Runtime reflection and compile-time annotation processing are two separate testing tracks.

## 4. Standalone Java 17+ program: record + text block + reflection

To test syntax/compiler/runtime without downloading external libraries, you can use a pure JDK program. It includes:

- A record with a **compact constructor** normalizing input.
- A record with `List.copyOf` demonstrating immunity to mutating the original list.
- A text block using `String.formatted`.
- Escape `\s` preserving a trailing space and `\` for **line continuation**.
- Reflection reading record-component names.
- Assertions using **exact** string comparison, not just checking that the code compiles.

**File `RecordTextBlockSmoke.java`:**

```java
import java.lang.reflect.RecordComponent;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RecordTextBlockSmoke {
    public record Task(String label, int retries) {
        public Task {
            label = Objects.requireNonNull(label, "label").strip();
            if (label.isEmpty() || retries < 0) {
                throw new IllegalArgumentException("invalid task");
            }
        }
    }

    public record Tags(List<String> values) {
        public Tags {
            values = List.copyOf(values);
        }
    }

    public static void main(String[] args) {
        Task task = new Task("  compile  ", 2);

        String report = """
                task=%s
                retries=%d
                """.formatted(task.label(), task.retries());

        String preserved = """
                first\s
                second\
                joined
                """;

        String[] components = Arrays.stream(Task.class.getRecordComponents())
                .map(RecordComponent::getName)
                .toArray(String[]::new);

        ArrayList<String> input = new ArrayList<>(List.of("core"));
        Tags snapshot = new Tags(input);
        input.add("later");

        System.out.print(report);
        System.out.println("record=" + Task.class.isRecord());
        System.out.println("components=" + String.join(",", components));
        System.out.println("valueEquals=" +
                task.equals(new Task("compile", 2)));
        System.out.println("snapshotSize=" + snapshot.values().size());
        System.out.println("exactWhitespace=" +
                preserved.equals("first \nsecondjoined\n"));
        System.out.println("reportLines=" + report.lines().count());
        System.out.println("reportHasFinalLf=" + report.endsWith("\n"));

        if (!Task.class.isRecord() ||
                !Arrays.equals(components, new String[]{"label", "retries"}) ||
                !preserved.equals("first \nsecondjoined\n") ||
                snapshot.values().size() != 1) {
            throw new AssertionError("record/text block contract failed");
        }
    }
}
```

**Compile and run:**

```bash
javac --release 17 -encoding UTF-8 RecordTextBlockSmoke.java
java RecordTextBlockSmoke
```

**Exact stdout verified on JDK 24.0.2:**

```text
task=compile
retries=2
record=true
components=label,retries
valueEquals=true
snapshotSize=1
exactWhitespace=true
reportLines=2
reportHasFinalLf=true
```

This test does not depend on wall clock or machine load. If record or text block semantics fail, the program actively throws `AssertionError`.

### 4.1. Explanation of each check

1. `new Task("  compile  ", 2)` goes through the compact constructor, normalizes `label` with `strip()`, and validates `retries`.
2. Text block `report` includes a **trailing LF** due to the position of the closing delimiter; `System.out.print` prints exactly two lines and subsequent `println` calls follow right after.
3. `.formatted(...)` is a modern Java API (Java 15+) for formatting a `String`; the formatter does not need to understand `"""` in source because the string has already been processed by the compiler.
4. `Task.class.isRecord()` confirms runtime reflection recognizes the record.
5. `getRecordComponents()` confirms the names `label,retries` match the header; libraries handling record metadata rely on this information.
6. `task.equals(new Task("compile", 2))` returns true because the data was normalized and the record has value-like equality of its components here.
7. `Tags` uses `List.copyOf`; modifying `input` externally after constructing `Tags` does not change `snapshot.values().size()`.
8. `\s` inside a text block creates **a single unstripped space** at the end of the `first` line.
9. The `\` at the end of the `second` source line is a **line-continuation escape**, suppressing the newline between `second` and `joined`; the exact string is `"first \nsecondjoined\n"`.
10. The program compares accurately using `String.equals`; this is a test of **exact string characters/bytes**, not merely “eyeballing” console output.

### 4.2. If running the same source on lower Java versions

When targeting below Java 16, `record` is not yet final syntax. When targeting Java 14, `text block` is also not yet final syntax. Therefore, the goal of this demo is to **validate a modern toolchain without preview**, not to show how to enable Java 14-era preview flags.

### 4.3. Compile **all sources and test sources** at the right target

Do not compile only `src/main/java` with `--release 17` while letting test sources unintentionally use syntax/APIs from a newer JDK. A project may still choose newer test sources for CI, but it must **explicitly state** that the test runtime differs from the product library's minimum runtime. For this compatibility testing lesson, align at least one real **compile+test+run** pipeline on Java 17.

## 5. Text blocks: checks that formatters and tests must pass

A text block is a **`String`** written with opening/closing triple double quotes and a newline starting the body. The compiler normalizes line terminators to LF, strips **incidental indentation**, and then interprets escapes such as `\s` and **line continuation**. This easily affects outputs for JSON, SQL, CSV, templates, and golden-file tests.

### 5.1. Syntax and end-of-line content

Example:

```java
String sql = """
        SELECT id, title
        FROM jobs
        WHERE status = ?
        """;
```

Resulting string:

```text
SELECT id, title
FROM jobs
WHERE status = ?
```

**There is a trailing LF character** after `?` when the closing delimiter sits on its own line as above. `System.out.println(sql)` adds another newline beyond the string; when comparing expected output, distinguish the **string** from how the console prints it.

If a library requires no trailing newline, you can place the closing delimiter on the same line as the data per valid syntax or use `stripTrailing()` when **semantically appropriate**. However, `stripTrailing()` removes all trailing whitespace, not only LF—test precisely rather than applying it blindly to all JSON/SQL.

### 5.2. Incidental indentation and tabs/spaces

Example:

```java
String body = """
        alpha
          beta
        """;
```

This is a **snippet** with two data lines; the compiler strips incidental indentation according to the algorithm in the Java Language Specification. The result depends on the closing delimiter position and line indentation. An IDE formatter can change indentation in the source; sometimes that **alters the string content** if it changes the common indent level.

To protect against this:

- Test `body.equals(expected)` or check UTF-8 bytes/golden files when whitespace matters.
- Keep a formatter that supports text-block grammar and indentation rules.
- Never “prettify” text blocks with fixed-width/indent/Markdown structure without running tests.
- If a trailing space is needed, use explicit `\s` rather than raw trailing spaces that editors easily strip.
- If specific line breaks or continuations are required, use proper escapes and test `\n` explicitly.

### 5.3. A text block is not a JSON parser/SQL binder

A `String` created from a text block is still just a **character string**. It **does not automatically guarantee** valid JSON content, protection against SQL injection, or protection against template injection.

Insecure example:

```java
String query = """
        SELECT * FROM users WHERE name = '%s'
        """.formatted(untrustedName);
```

This is an **intentionally unsafe snippet** if `untrustedName` is user-supplied. Instead, use `PreparedStatement` with `?` placeholders and driver value binding; similarly, for dynamic JSON use a serializer/JSON generator to escape values rather than assembling `"name":"%s"` by hand and assuming text blocks escape JSON automatically.

### 5.4. Unicode, charset, and newlines across operating systems

At runtime, a Java `String` holds characters; when writing to a file or sending over the network, you must specify **encoding** (usually UTF-8), newline protocol (LF or CRLF), and the writing API.

Do not assume that because a source file was compiled on Windows, its text blocks automatically contain CRLF. Java text-block processing normalizes line terminators per the specification. If an output protocol requires CRLF, **convert intentionally when serializing**, test exact bytes, and avoid converting twice.

For multi-line SQL, many JDBC drivers accept LF; for other systems like CSV/golden files, exact newlines may be part of the contract.

### 5.5. Which tools need to understand source and which only see String?

| Component | Sees `"""` in source? | Check needed |
| --- | --- | --- |
| `javac` | Yes | Parse/compile grammar and version properly |
| IDE language parser | Yes | No false syntax errors; accurate highlighting/refactoring |
| Formatter | Yes | Does not corrupt whitespace/escapes or trailing content |
| Static analysis/source scanner | Yes | Recognizes text blocks, does not misread content as code |
| Annotation processor | Mainly sees compiler model; may see constant values | Generates code/metadata accurately with annotations and element kinds |
| Java runtime `String` | No, only sees the compiled string | Exact LF/indent/escape content |
| JSON/SQL/XML library | No, receives string | Parses/binds content, escaping/encoding properly |
| Golden-file/snapshot tests | Receives output | Preserves whitespace across OS/charset |

Many failures occur **not because Java lacks text block support**, but because the formatter, parser, or test snapshot is outdated; verify **tool versions and real execution results**.

## 6. Checking record support in JavaBeans tools and reflection

A JavaBeans-style introspection library may only look for methods named `getName()` or `isActive()`. Records generate accessors `name()`, `active()`, so you must check whether the library **recognizes record components**.

**File `RecordBeanProbe.java` — Java 17+:**

```java
import java.beans.Introspector;
import java.beans.PropertyDescriptor;
import java.util.Arrays;

public class RecordBeanProbe {
    public record User(String name, int age) {}

    public static void main(String[] args) throws Exception {
        String[] beanProperties = Arrays.stream(
                Introspector.getBeanInfo(User.class).getPropertyDescriptors())
                .map(PropertyDescriptor::getName)
                .sorted()
                .toArray(String[]::new);

        System.out.println("recordAccessors=" +
                User.class.getRecordComponents().length);
        System.out.println("javaBeansNames=" + String.join(",", beanProperties));
        System.out.println("hasNameBeanProperty=" +
                Arrays.asList(beanProperties).contains("name"));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 RecordBeanProbe.java
java RecordBeanProbe
```

**Observed result on JDK 24.0.2:**

```text
recordAccessors=2
javaBeansNames=class
hasNameBeanProperty=false
```

Thus, **on the tested implementation**, JavaBeans-rule `Introspector` does not return `name` as a JavaBean property, while record metadata reflection reports both components.

**Do not overgeneralize:** this tests **`java.beans.Introspector` behavior on a specific JDK**, not a conclusion that **Jackson, Spring, or all libraries** will fail on records. Modern frameworks can have their own record introspectors. Test the **target library** with an actual round-trip or binding test.

### 6.1. Distinguish “no setter” from “cannot deserialize”

A record has no regular setters, yet a record-aware JSON library can read component names and invoke the **canonical constructor**. Therefore:

- **Do not** require a library to have setters if it already supports constructor binding.
- **Do not** assume a library “supports immutable objects” means it has tested **record components**.
- **Do not** declare “library compatible” just because it can **serialize**; verify both **deserialization** and validation.
- When components carry annotations, verify the library detects them at the right target.
- Test nested records, collections, generic components, nullability, and single-component records.

## 7. Annotation processors and code generators

Annotation processors operate at **compile time** via `javax.lang.model`; they do not use runtime reflection `Class.getRecordComponents()`. If a processor restricts itself to `ElementKind.CLASS`, it may skip records; if it only reads enclosed fields/getters, it may miss component metadata or handle annotations incorrectly.

Java 17 provides:

```java
ElementKind.RECORD
((TypeElement) element).getRecordComponents()
```

This is a **snippet** for use inside a processor, valid only with proper imports and a correctly typed `element`, not a standalone runnable program.

### 7.1. Testing a minimal processor on Java 17

**File `RecordAwareProcessor.java`:**

```java
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;

@SupportedAnnotationTypes("*")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public class RecordAwareProcessor extends AbstractProcessor {
    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) return false;
        for (Element element : round.getRootElements()) {
            if (element.getKind() == ElementKind.RECORD) {
                TypeElement record = (TypeElement) element;
                System.out.println("recordSeen=" + record.getSimpleName() +
                                   ",components=" + record.getRecordComponents().size());
            }
        }
        return false;
    }
}
```

Create `RecordGate.java` from Section 2 in the same directory and run:

```bash
javac --release 17 -encoding UTF-8 RecordAwareProcessor.java
javac --release 17 -encoding UTF-8 -cp . -processor RecordAwareProcessor RecordGate.java
```

**A line printed on JDK 24.0.2 after the processor ran successfully:**

```text
recordSeen=RecordGate,components=1
```

This is a **compiler-model demonstration**. Production processors should use `Messager` rather than `System.out` for diagnostics, clearly define supported annotation types/source version, and emit build outputs properly. If the toolchain moves beyond Java 17 and the processor pins `SupportedSourceVersion.RELEASE_17`, the compiler may emit a warning; update and test the processor for the newer release when supported.

### 7.2. Risks with Lombok, MapStruct, validators, and code generation

- **Lombok:** records already have a canonical constructor, accessors, and equals/hashCode/toString; many annotations meant to generate boilerplate getters/setters on traditional classes are **unsuitable or unnecessary**. Test annotations actually supported by the library rather than applying legacy class annotations out of habit.
- **MapStruct/mapper generators:** must recognize source/target record properties, canonical constructor mapping, and null/default strategies. Test that generated code **compiles and runs**, not merely that the processor exits with code 0.
- **Validation annotations:** placing `@NotNull`, `@Size`, etc. on a component requires checking which location the library inspects; a compact constructor can enforce invariants independently of any framework.
- **ORM entity tools:** if a framework needs proxy subclasses/no-arg constructors, final immutable records cannot serve as traditional entities.
- **OpenAPI/schema generators:** field/component names and required/nullability metadata can differ from JavaBeans mapping; test schema snapshots and consumer compatibility.

If a library merely states “Java 17 compatible”, it may not yet have correct semantics for **record components**. Dedicated **integration tests** are needed rather than just dependency resolution checks.

## 8. JSON, Jackson, and binding libraries: testing real use cases

### 8.1. Library version matters more than JDK version number

Jackson began supporting Java records in the **2.12** line (a historical feature milestone). However, **pinning an old Jackson 2.12 for new products is not recommended**: choose a **currently maintained/patched version** compatible with your framework/BOM and target JDK.

Also distinguish the two API branches:

| Library | Mapper package | Compatibility check |
| --- | --- | --- |
| **Jackson 2.x** | `com.fasterxml.jackson.databind.ObjectMapper` | Record introspection, canonical constructor, supported Jackson modules/BOM |
| **Jackson 3.x** | `tools.jackson.databind.ObjectMapper` and `tools.jackson.databind.json.JsonMapper` | Java 17 baseline, package migration, changed defaults/removed deprecated APIs |
| Jackson annotations | Many annotations remain in `com.fasterxml.jackson.annotation` in Jackson 3.x | Do not change annotation imports arbitrarily |
| Other JSON libraries | Own packages | Do not infer record support from Jackson |

**Migration warning:** Jackson 3 moved core groupIds and Java packages to `tools.jackson`, while keeping certain annotation APIs in `com.fasterxml.jackson`. If using Spring/framework/BOM-managed Jackson, do not mix 2.x and 3.x dependencies haphazardly. Identify the actual active branch, modules, and transitive dependencies.

### 8.2. Suggested integration test on Jackson 3.x

The following example is a **snippet requiring the Jackson 3.x databind dependency**, not standalone Java SE:

```java
import tools.jackson.databind.json.JsonMapper;

record JobDto(String label, int retries) {}

var mapper = JsonMapper.builder().build();
var input = new JobDto("compile", 2);
String json = mapper.writeValueAsString(input);
JobDto restored = mapper.readValue(json, JobDto.class);

if (!input.equals(restored)) {
    throw new AssertionError("record JSON round-trip mismatch");
}
```

**Syntax scope note:** the `var mapper` lines must sit inside a method, `JobDto` must reside in a properly scoped file/class, and the Jackson 3.x dependency must be on the classpath/module path. This is **not** a standalone source file nor verified stdout in a JDK-only environment. When placing into JUnit tests, write full code and exception handling matching the managed dependency API.

For Jackson 2.x, use the `com.fasterxml.jackson.databind` namespace and corresponding API; **do not** copy Jackson 3 imports into a project still on branch 2.

**Minimum cases to test:** serialize → deserialize → equality, single-component record, renamed field annotation, compact constructor validation, missing/extra fields, `null`, nested records, `List<T>`, date/time with required modules, and Unicode/multiline data.

### 8.3. Text block + JSON library

Separate two concerns:

1. Text block constructs a **JSON input string** or expected snapshot.
2. Jackson/JSON parser verifies **valid JSON and accurate mapping**.

Example JSON test fixture:

```java
String json = """
        {
          "label": "compile",
          "retries": 2
        }
        """;
```

This is a **string literal snippet** inside a method. It does not test any parser unless you actually invoke a parser. You can pass `json` as input to a Jackson integration test and compare against `new JobDto("compile", 2)`.

When producing JSON with user data, use `mapper.writeValueAsString(...)` or a JSON generator; **never** use `formatted` to interpolate untrusted values directly into JSON, because text blocks do not automatically escape `"`, newlines, or backslashes per JSON rules.

### 8.4. Record serialization differs from JavaBean serialization

Even though a record is a Java class, **Java Object Serialization**, JSON serialization, and ORM mapping are **distinct mechanisms**. Under Java Object Serialization, records have special rules around canonical constructors and serializable components; do not extrapolate behavior from `readObject` customization on traditional classes.

In new systems with multiple service/client versions, prefer **data formats with explicit schemas and versioning**; do not rely on default Java serialization as an automatically safe cross-version data-sharing contract.

## 9. Maven: checking build JDK, compiler release, and plugins

### 9.1. Declaring Java 17 target with Maven Compiler Plugin

Minimal **`pom.xml`** example **for Maven 3 with a pinned compiler plugin**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>record-textblock-check</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.16.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

`3.16.0` is a **Maven Compiler Plugin 3.x version published in 2026** in official documentation; production builds must verify compatibility across the whole Maven lifecycle/plugins and the Maven version used. The illustrative POM only configures Java compilation; **it does not yet include JUnit dependencies/tests or runtime deployment**.

Place the project Java file:

```text
record-textblock-check/
  pom.xml
  src/
    main/
      java/
        RecordTextBlockSmoke.java
```

Verify:

```bash
mvn --version
mvn clean compile
mvn test
```

`mvn test` only actually executes tests that are defined with configured test dependencies and plugins; do not treat exit 0 **with 0 tests run** as evidence that JUnit/JSON/formatters are compatible. Record the number of executed tests and the Surefire/Failsafe plugin version running.

### 9.2. `--release` does not replace selecting the real JDK

`<maven.compiler.release>17</maven.compiler.release>` controls the compiler target. It **does not install or automatically select a JDK 17**; Maven may be running on a different JDK.

If the build needs a specific JDK (for instance, different processors/native tools), use **Maven Toolchains** to select the project JDK. The toolchain JDK can differ from the JDK running Maven. Inspect `mvn --version`, toolchain config, compiler plugin logs, and the actual Java executable used for tests.

**Do not** keep a newest developer JDK and implicitly assume CI/test-runtime match it. Aim for at least one lane running on the **minimum supported runtime**.

### 9.3. Test, formatter, linter, and coverage plugins

In Maven, plugins such as Surefire/Failsafe, Checkstyle/Spotless/formatters, SpotBugs, annotation processors, and JaCoCo carry their own **parser/ASM/test-engine versions**. When enabling record/text block:

- Verify plugin compatibility with **class-file target 61** for Java 17.
- Verify formatters do not corrupt text block indentation, `\s`, and line continuation.
- Verify annotation processors recognize record elements.
- Verify JaCoCo/coverage can instrument record-generated methods without `Unsupported class file major version`.
- If a plugin only has an old parser, upgrade to a **currently supported** version per official release notes instead of disabling quality gates.
- Run `mvn clean verify` with real tests, record assertions, and golden-file checks, not just `mvn compile`.

**Current verification milestone:** JaCoCo **0.8.16** (released 2026-10-24) officially supports Java 27. For a project targeting 17, you still must check runtime instrumentation and the exact plugin/version used by CI; “supports Java 27” does not replace testing every project configuration.

## 10. Gradle: right toolchain + right release

With Gradle Kotlin DSL, a simple `build.gradle.kts` snippet:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

This is a **build configuration snippet**, not a Java program. It assumes the Gradle Java plugin and a Gradle version supporting Java toolchains. Check the project's Gradle Wrapper and the **compatibility matrix between Gradle version, Gradle JVM, and JDK compiler target**.

The two settings address two separate responsibilities:

- `toolchain.languageVersion=17` selects Java 17 tools for compile/test/javadoc per plugin configuration.
- `options.release=17` tells the compiler to use Java 17 language/API/classfile target, reducing the risk of accidentally calling Java APIs newer than the target.

Gradle docs recommend combining **toolchain and `--release`** when strict compatibility control is desired. Do not merely declare `sourceCompatibility=17` and assume all tests, annotation processors, and runtimes are pinned.

Verify inside a project with Gradle wrapper:

```bash
./gradlew --version
./gradlew clean test
./gradlew check
```

On Windows PowerShell/cmd, run the project's appropriate wrapper script (typically `gradlew.bat`). `clean test` is only meaningful if real tests are declared. Formatter/coverage plugins, test JVM, codegen processors, and dependencies still must be updated appropriately.

### 10.1. Avoiding IDE ↔ Gradle daemon mismatch

The IDE may open sources with language level 17 while the Gradle daemon uses another JDK or the toolchain has not been downloaded/provisioned. When errors occur:

1. Check IDE project SDK/source level.
2. Check the JDK running Gradle/Maven and the build tool version.
3. Check the configured Java toolchain and `--release`.
4. Check CI compiler output.
5. Run a build command from a **terminal outside the IDE** to distinguish editor issues from real build issues.

Do not arbitrarily disable `record` inspections or formatters just to stop IDE red squiggles; fix project settings/plugin parsers.

## 11. IDEs, formatters, test runners, and source analyzers

Minimum tool categories to verify:

| Tool category | Incompatibility symptom | Test to run |
| --- | --- | --- |
| IDE (IntelliJ/Eclipse/VS Code Java language server) | `record`/`"""` flagged with false syntax errors | Create sample file, compare IDE compile vs CLI compile |
| Formatter/Spotless | Alters indent, trailing spaces, `\s`, or line continuation | Compare `String` after formatting against golden test |
| Linter/Checkstyle/source parser | Parser unexpected token on `record`/`"""` | Run lint on real sources and record classes |
| Annotation processor (MapStruct, Lombok...) | Ignores `ElementKind.RECORD`, generated code uses wrong getters | Enable processor, compile generated sources, assert mapping |
| Runtime serializer (Jackson...) | `InvalidDefinitionException`, missing properties, canonical constructor failure | JSON round-trip + invalid inputs |
| Test runner (JUnit) | 0 tests executed, unsupported JVM class file | Run real tests on minimum runtime |
| Coverage (JaCoCo) | Unsupported class-file version or instrumentation failure | Run coverage verify, inspect report |
| JVM runtime | `UnsupportedClassVersionError` or `NoClassDefFoundError` on `Record` | Launch app with actual runtime |
| API/ORM integration | Record final/proxy/no-arg constructor mismatch | Real transaction/mapping integration test |
| CI pipeline | Local PASS but CI FAIL due to different JDK/formatter | Log build environment and run same wrapper/toolchain |

**Do not judge IDE capability merely by syntax highlighting.** The editor may recognize the grammar while the integrated test runner/annotation processor/formatter still uses a different version.

### 11.1. Value of format/compile repeatability

A useful test to confirm a formatter does not corrupt text blocks:

1. Compile and run `RecordTextBlockSmoke`; record stdout and `exactWhitespace=true`.
2. Run the project's configured formatter on that source.
3. Recompile and rerun with compiler target 17.
4. Assert `"first \nsecondjoined\n"`, report content, and trailing LF remain identical.
5. If different, inspect formatter settings/parser/version and diff **specifically inside text blocks**, not just eyeballing code diffs.

For code containing JSON/SQL/HTML, also compare **parser results** or golden bytes so trailing newlines, indentation, or escapes are not missed.

### 11.2. Test runners and coverage must have real tests

Use JUnit Jupiter or a current test framework with dependency versions managed by build tool/BOM. Key assertions:

- Record constructor rejects invalid fields.
- Accessors and equality behave correctly.
- Defensive copying works against mutable inputs.
- JSON/XML round-trip.
- Text block string equals expected literal.
- Unicode, quotes, trailing spaces, and newline data.
- Code generated by annotation processors compiles.
- Coverage tool does not error when instrumenting records.

**Do not rely solely on coverage percentage:** records have synthetic/compiler-generated members and branching; coverage tools may filter or display them differently across versions. Read the report and confirm **behaviors** are being tested.

## 12. Compatibility testing matrix to use in CI

A CI plan can be split into lanes:

| Lane | Build/runtime JDK | Must pass |
| --- | --- | --- |
| **Minimum supported JDK** | Java 17 | Compile/run tests, record+textblock smoke, serializers |
| **Release JDK** | Approved production vendor/version | Build, integration tests, generated code, package smoke |
| **Newer supported JDK** | Tested JDK | Catch regressions in dependencies/frameworks |
| **Formatter/linter/annotation processors** | Same pinned versions | Source parsers, generated code, format golden tests |
| **Jackson 2.x or 3.x branch** | Actual active branch | Serial + deserial + annotations + constructor validation |
| **Coverage/static analysis** | Bytecode-compatible tool versions | No crashes, reliable test reports |
| **Deployment** | Real container/VM runtime | Startup, feature behavior, serializer+API integration |

You do not need to run every combination of every JDK/dependency if the combinatorial space is too large, but you must define a **minimum-runtime lane**, a **production lane**, and high-risk version-change points. For libraries published to third parties, also test consumer projects and real dependency graphs.

### 12.1. Explicit PASS criteria

**Compile PASS** is not enough. A release should have:

- **Language PASS:** `javac --release 17` compiles both records and text blocks without preview.
- **Runtime PASS:** application runs for real on minimum runtime, `Class.isRecord()==true`, outputs match.
- **Framework PASS:** Jackson/mapper/JPA DTO conversions succeed, covering error cases.
- **Processor PASS:** compiler model `RECORD` is handled and generated code compiles.
- **Source-tool PASS:** formatter/linter does not alter string semantics.
- **Bytecode-tool PASS:** test agents/coverage/static analysis work with the class-file version.
- **Deployment PASS:** final artifact runs on the real JVM, not accidentally relying on local IDE.

Log **JDK vendor/build, Java target, Maven/Gradle wrapper, plugin versions, Jackson branch, OS, and dependencies lock/BOM**. Recording only `Java=17` is not enough to distinguish build/runtime and plugin parser mismatches.

### 12.2. Intentional negative tests

Do not test only the happy path. Expected-failure cases are valuable:

- `new Task(" ", 2)` → `IllegalArgumentException` after `strip`.
- `new Task("compile", -1)` → `IllegalArgumentException`.
- Deserializing record JSON missing a required field → validation failure per contract.
- Deserializing a record with mismatched property name → fail or map explicitly per policy.
- IDE/formatter version upgrade altering `\s` or newline → **golden test FAIL**.
- Running Java 17 bytecode on an older runtime → expected incompatibility, never lower compile target to hide bugs.
- Outdated annotation processing plugin ignoring `RECORD` → pipeline FAIL rather than “skipping generated code”.

**Tests must check the right error type**, without treating exact compiler/framework exception message strings as contracts, since wording often changes across versions.

## 13. Common mistakes and fixes

### Mistake 1 — Using `--enable-preview` for records and text blocks on Java 17

Both became final in Java 16 and 15. **Fix:** use `--release 17` and drop unnecessary preview flags. Do not apply historical Java 14 instructions to modern stable code.

### Mistake 2 — Using `--release 14` and expecting records/text blocks to compile as final syntax

In Java 14 both were preview; modern `--release` does not allow re-enabling old previews. **Fix:** choose a newer target supporting both, such as 17, or keep syntax compatible with the older target.

### Mistake 3 — IDE code is green so trusting CI will compile

IDE source level can differ from the JDK compiler, Maven daemon, and Gradle toolchain. **Fix:** compare `javac`/wrapper settings and run builds from the CLI.

### Mistake 4 — Updating only the compiler plugin while leaving old test/formatter/coverage plugins

Code quality plugins often bundle their own parsers/ASM. **Fix:** run the full pipeline and update actively maintained plugins, not just compilation.

### Mistake 5 — Library searches for `getName()` on record component `name`

Records generate `name()`, not `getName()`. **Fix:** use record-aware introspection/constructor mapping and test in practice.

### Mistake 6 — Assuming a record has setters or a no-arg constructor

Records normally use a canonical constructor and final fields. **Fix:** choose constructor-based DTO mapping, or keep mutable entity classes when frameworks require setters/no-arg/proxies.

### Mistake 7 — Testing only serialization, not deserialization of records

Writing JSON does not guarantee reconstructing the record properly. **Fix:** test **round-trip** plus missing/null fields and constructor validation.

### Mistake 8 — Using Jackson 2 imports in a Jackson 3 project or vice versa

Jackson 3 changed core packages to `tools.jackson`. **Fix:** choose one major branch supported by your framework/BOM, migrate code/dependencies properly, and test everything.

### Mistake 9 — Thinking adding historical Jackson 2.12 is a production recommendation

2.12 is the milestone that introduced record support, not advice to use an old end-of-life release. **Fix:** use a maintained version per your BOM and security policy.

### Mistake 10 — Annotation processor ignores `ElementKind.RECORD`

A processor might only handle `CLASS`. **Fix:** test the compile-time model, generated code, and annotation target propagation.

### Mistake 11 — Using Lombok getters/setters as if a record were a mutable bean

Many boilerplate-generation features are unneeded/unsuitable for records. **Fix:** remove redundant annotations, verify support, and use canonical validation.

### Mistake 12 — Assuming records are automatically deep immutable

References are final, yet mutable list/array elements can still change. **Fix:** defensive copies and test mutable inputs, or model deeper immutability.

### Mistake 13 — Using a record as a drop-in JPA entity

Final/no-arg/proxy/mutability assumptions can conflict. **Fix:** use records for DTOs/projections when the framework supports them; test persistence proxies before choosing record entities.

### Mistake 14 — Formatting text blocks distorts payloads

Changing indent/closing delimiter can alter LF/space content. **Fix:** text-block-aware formatter and golden tests for strings.

### Mistake 15 — Leaving raw trailing spaces and expecting the formatter to keep them

End-of-line whitespace can be stripped. **Fix:** use `\s` when trailing spaces matter and assert exact values.

### Mistake 16 — Confusing text blocks with JSON/SQL parsers

Text blocks only produce a `String`; they do not validate/escape JSON or SQL data. **Fix:** serializers/`PreparedStatement` with binding, avoiding untrusted string interpolation.

### Mistake 17 — Forgetting the trailing LF in text blocks

A closing delimiter on a separate line normally produces a trailing LF; this can fail snapshots. **Fix:** check `endsWith("\n")`, exact string equality, and protocol bytes.

### Mistake 18 — Thinking `java.lang.Record` cannot collide with a project class name

A class named `Record` in another package can create import ambiguity with `java.lang.Record`. **Fix:** rename or use explicit imports/qualified names when needed.

### Mistake 19 — Testing on JDK 24 and declaring Java 17 runtime is guaranteed to work

`--release 17` only keeps compiler language/API targets; third-party dependencies and runtime launchers must still be tested on **real Java 17**. **Fix:** minimum-runtime CI lane.

### Mistake 20 — Treating `mvn test` SUCCESS with 0 tests as proof

With no tests executed, serializers, formatters, and records are unverified. **Fix:** verify executed test counts, reports, and exercised code paths.

### Mistake 21 — Blindly editing code for low coverage percentages on record-generated methods

Coverage instrumentation and compiler-generated code have quirks. **Fix:** upgrade compatible tools and test important behaviors rather than chasing meaningless metrics.

### Mistake 22 — Library works on ordinary classes so assuming it supports records

Records have different constructors/accessors/finality/metadata. **Fix:** build a real record fixture and test both valid and invalid inputs.

## 14. Practical checklist before upgrading library/tool versions

- [ ] Minimum supported runtime and build JDK are identified.
- [ ] `--release 17` or a target covering both records and text blocks is set, without outdated preview flags.
- [ ] `javac` compiles records/text blocks in both sources and tests.
- [ ] Bytecode class-file version is accepted by the toolchain and target runtime.
- [ ] Maven/Gradle **wrapper/compiler plugin/toolchain** are pinned and printed in CI logs.
- [ ] `RecordTextBlockSmoke` smoke test runs on the minimum runtime.
- [ ] Integration test covers record serialize+deserialize with the right JSON library major branch.
- [ ] Validation tests cover compact constructor, missing/null fields, and component naming.
- [ ] Tests cover record `equals/hashCode/toString` when part of the product contract.
- [ ] Defensive copy tests exist when records hold mutable references.
- [ ] Annotation processors/MapStruct/schema generators recognize record components.
- [ ] Code generation outputs compile cleanly at the target.
- [ ] Test runner actually executes tests; unexpected 0-test runs are rejected.
- [ ] Formatter/linter/source analyzer handles `"""`, `\s`, and line continuation.
- [ ] Golden tests protect exact LF, incidental indentation, and trailing spaces in text blocks.
- [ ] Coverage agent/bytecode scanner supports the class-file target.
- [ ] Framework/ORM proxy constraints are verified if using records with persistence.
- [ ] On Jackson 3.x, core packages use `tools.jackson`; Jackson majors are not mixed blindly.
- [ ] Tested on real runtimes (VM/container) rather than only workstation Java.
- [ ] Compatibility table tracks library/plugin versions and JDK baseline.
- [ ] `formatted` text blocks are never used directly to build SQL/JSON from untrusted input.
- [ ] CI logs record JDK vendor/build, Maven/Gradle version, dependency graph/BOM, and test results.
- [ ] Consumer compatibility is verified if this is a published external library.
- [ ] A single “build success” line is never treated as proof of all use cases.

## 15. Practice exercises

1. **Version milestones:** in which Java versions did `record` and `text block` become final features?
2. **Compiler:** predict the results of `--release 14`/`15`/`16`/`17` on `RecordGate` and `TextBlockGate`, then verify.
3. **Preview:** why should `--enable-preview` not be used for these two features in Java 17+?
4. **Reflection:** use `Class.isRecord()` and `getRecordComponents()` to list `Task`'s components.
5. **Constructor:** test `new Task(" ", 2)` and `new Task("compile", -1)`; how should both end?
6. **Value equality:** construct two records with equal component values; check `equals`/`hashCode`.
7. **Shallow immutability:** put a mutable `List` inside a record, mutate the list after creation, then add defensive copying; compare.
8. **Arrays:** why might records containing `byte[]` not have expected content equality?
9. **Text block LF:** compare `System.out.print` vs `println` output; confirm the trailing newline.
10. **Escapes:** explain `\s` and trailing `\` in `RecordTextBlockSmoke`.
11. **Formatter:** run your formatter on `RecordTextBlockSmoke`, testing `exactWhitespace` before/after.
12. **SQL/JSON:** why does `"""...""".formatted(untrustedName)` not prevent injection?
13. **JavaBeans:** compare `RecordBeanProbe` reflection components with `Introspector` property names.
14. **Annotation processing:** compile `RecordAwareProcessor`, verify detection of `ElementKind.RECORD` and component count.
15. **Maven:** create a POM with `maven.compiler.release=17`, verify compiler plugin version and build JDK.
16. **Gradle:** configure Java toolchain 17 and `options.release.set(17)`, run `./gradlew check`.
17. **Jackson:** write an integration test for both serializing and deserializing a `record JobDto(...)`; test missing/null fields.
18. **Jackson major migration:** identify the difference between `com.fasterxml.jackson.databind` (2.x) and `tools.jackson.databind` (3.x) imports.
19. **Coverage:** after upgrading the CI JDK, `jacocoTestReport`/Maven JaCoCo or quality gate fails with a classfile error; at which layer should you investigate?
20. **CI:** design a matrix including minimum JDK, production JDK, lint/formatter, annotation processors, serializer, and runtime container.
21. **Negative tests:** compile `RecordGate.java` and `TextBlockGate.java` with lower release levels to verify test gates intentionally fail.
22. **Review:** when “IDE is green but CI is red”, list at least five places to compare versions/settings.

**Answer hints:** (1) text block Java 15, record Java 16; (2) Section 2 table; (3) final features; (4) Java 17 reflection; (5) `IllegalArgumentException`; (6) component-based equality; (7) defensive `List.copyOf`, not automatically deep; (8) arrays compare by reference; (9) closing delimiter and print/println; (10) space and line continuation; (11) golden string equality; (12) needs serializer/binder; (13) accessor names differ; (14) compiler model; (15–16) build toolchain + target; (17) round-trip with actual library; (18) Jackson major packages; (19) plugin/parser/bytecode compat; (20–22) scoped CI and reproducible versions.

## 16. Official/currently applicable documentation sources

- **Oracle Java SE 17 — Record Classes:** components, accessors, canonical/compact constructors, reflection, `java.lang.Record`, and `Class.getRecordComponents`: https://docs.oracle.com/en/java/javase/17/language/records.html
- **Oracle Java SE 17 — Text Blocks:** text block guide and string semantics: https://docs.oracle.com/en/java/javase/17/language/text-blocks.html
- **OpenJDK JEP 395 — Records:** final in Java 16: https://openjdk.org/jeps/395
- **OpenJDK JEP 378 — Text Blocks:** final in Java 15: https://openjdk.org/jeps/378
- **Oracle Java Language Changes Java 16:** table of final/preview status Java 14–16: https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html
- **Oracle Java SE 17 — `RecordComponent` API:** reflection: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/RecordComponent.html
- **Oracle Java SE 17 — `ElementKind.RECORD`/`RecordComponentElement`:** Java compiler annotation model: https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/ElementKind.html
- **Apache Maven — Targeting a Java Version:** `maven.compiler.release`: https://maven.apache.org/guides/mini/guide-java-target.html
- **Apache Maven — Toolchains:** selecting JDK toolchain for Maven plugins: https://maven.apache.org/guides/mini/guide-using-toolchains
- **Apache Maven — Compiler Plugin:** current versions and configuration: https://maven.apache.org/plugins/maven-compiler-plugin/
- **Gradle — Toolchains for JVM Projects:** `languageVersion`, `options.release`, daemon/runtime compatibility: https://docs.gradle.org/current/userguide/toolchains.html
- **FasterXML Jackson — Jackson Release 2.12:** record support milestone and one-property record changes: https://github.com/FasterXML/jackson/wiki/Jackson-Release-2.12
- **FasterXML Jackson — Release 3.0 / Migration:** Java 17 baseline, `tools.jackson` namespace, core API changes: https://github.com/FasterXML/jackson/wiki/Jackson-Release-3.0
- **FasterXML Jackson — Migrating to Jackson 3:** dependency/package and defaults migration: https://github.com/FasterXML/jackson/blob/main/jackson3/MIGRATING_TO_JACKSON_3.md
- **JaCoCo — Change History:** current Java class-file support levels: https://www.jacoco.org/jacoco/trunk/doc/changes.html
- **Oracle JDK 17 — `javac` man page:** `--release` and compiler options: https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html

**Remember:** checking records and text blocks **is not merely picking a new enough JDK**. `record` became final in Java 16; `text block` became final in Java 15; Java 17+ uses both normally **without preview flags**. Keep **build JDK, compiler `--release`, test runtime, Maven/Gradle plugins, IDE/formatter, annotation processors, serializers, and bytecode tools** consistent. Use a **runnable smoke test + integration tests** to confirm both record-component mapping and text block contents **character by character** before releasing.
