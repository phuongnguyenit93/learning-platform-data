# Designing Extensible Yet Readable Metadata with Repeatable Annotations in Java

**Repeatable annotations** are a Java mechanism that lets you place multiple annotations of **the same type** on the same declaration or type-use location, provided the annotation type is defined with `@Repeatable`. Introduced in Java 8, this feature remains useful in modern Java when a component needs to declare multiple similarly structured configurations: multiple rules, labels, aliases, permissions, or data export variants.

The goal is not to "attach lots of annotations everywhere". Good metadata design must satisfy all of the following simultaneously:

- **Readable at the declaration site:** readers understand that each annotation carries one small, clear meaning.
- **Extensible:** adding another configuration does not require changing the Java method/class signature or creating a new annotation for each variant.
- **Easy to process:** compile-time or runtime tools retrieve one or multiple annotations consistently.
- **Stable contract:** field names, data types, default values, ordering, duplicate handling, and versioning are explicitly defined.
- **Does not hide behavior:** annotations are metadata. A parser, checker, framework, or application code decides and executes business semantics.

This lesson centers on `@Repeatable`, combined with `@Target`, `@Retention`, container annotations, reflection, metadata evolution strategies, validation, and testing with **JDK 17+**. Only APIs and rules still applicable in modern Java are used.

## 1. From real-world requirements to a metadata model

Suppose a report-exporting method can support multiple variants: compact JSON export, CSV export for spreadsheets, and text export for the console.

**Do not create a Boolean attribute for each option**:

```java
// HARD-TO-EXTEND DESIGN — illustrative snippet:
@interface ExportModes {
    boolean jsonCompact() default false;
    boolean csvTable() default false;
    boolean textAudit() default false;
    // Adding a new format requires extending the schema with another field.
}
```

This approach raises many questions: can flags be enabled together? How many combinations exist? Where do new formats go? A Boolean attribute alone does not describe configuration names, access rights, or usage rules.

A better direction is to create **one annotation describing a single variant**, then allow repetition:

```java
@Export(name = "compact", format = ExportFormat.JSON)
@Export(name = "spreadsheet", format = ExportFormat.CSV)
public void publish() {
    // Executes application logic.
}
```

This is an **illustrative usage snippet**, depending on the `@Export` and `ExportFormat` types defined in later sections. Two metadata lines describe **two independent configurations sharing the same schema**. Adding a third variant takes just one new `@Export(...)` line; there is no need to add a differently named method annotation or change the `publish()` method's interface.

This design only fits when **each annotation line genuinely represents an item of the same kind**. If all attributes always form **a single configuration**, use a single annotation; if data changes frequently by environment, database, or user, a configuration file or separate data source may fit better.

## 2. Java mechanism: repeatable annotation and container annotation

For a repeatable annotation to be valid, it must be marked `@Repeatable` and point to a **container annotation type**.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

enum ExportFormat {
    JSON, CSV, TEXT
}

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Exports.class)
@interface Export {
    String name();
    ExportFormat format();
    boolean enabled() default true;
}

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface Exports {
    Export[] value();
}
```

This is an **illustrative group of declarations**, without `main`. Points to remember:

1. `@Repeatable(Exports.class)` on `Export` declares the **container type**.
2. `Exports` must have an element named exact `value()` with return type **`Export[]`**.
3. Other container elements, if any, must have default values per JLS requirements; in real APIs, avoid adding unnecessary fields to the container.
4. The container's `@Target` and `@Retention` must be compatible with the repeatable annotation per language rules.
5. `@Repeatable` does not make annotations self-executing; a consumer must read the metadata to apply rules.

When writing two consecutive `@Export` annotations, the compiler uses the **container annotation** model to represent multiple elements of the same type at that location. Application developers still see two clear `@Export` lines instead of writing a long array manually in source.

### Repeated syntax vs. container syntax

Readable form, preferred at call sites:

```java
@Export(name = "compact", format = ExportFormat.JSON)
@Export(name = "spreadsheet", format = ExportFormat.CSV)
void publish() {}
```

The container can be declared directly when permitted by the API:

```java
@Exports({
    @Export(name = "compact", format = ExportFormat.JSON),
    @Export(name = "spreadsheet", format = ExportFormat.CSV)
})
void publish() {}
```

Both are **illustrative declaration snippets** placed inside a class. The repeated form is usually closer to business language: each configuration is a small unit, convenient to add/remove/review line by line. The container form fits better when users need to show "grouping" in a legacy API or interact with tools that have specific conventions.

**Do not declare both the container and its corresponding repeated annotations at the same location simultaneously.** Java checks conflicting combinations of direct and container annotations under repeatable annotation rules. Pick **one** style per declaration.

## 3. Small, readable, self-describing metadata schema

A good annotation resembles an **immutable data record declared in source**, not a class containing complex business logic. The `@Export` design above uses:

| Member | Type | Meaning | Design decision |
| --- | --- | --- | --- |
| `name()` | `String` | Identifies an export configuration | Mandatory, because each entry needs its own name |
| `format()` | `ExportFormat` | Data export format | Enum reduces typos and helps IDE completion |
| `enabled()` | `boolean` | Allows keeping an entry temporarily while disabling processing | Has default `true`, not an arbitrary value |
| `Exports.value()` | `Export[]` | Container holding the entries | Repeatable infrastructure; not a second business schema |

For more complex metadata, you can add attributes with clear names and semantics, such as `description() default ""` or `priority() default 0`. However, ask: will this field actually be used by consumers? If not, do not add it just "in case".

### Choosing attribute names with the right clarity

```java
// HARD TO UNDERSTAND:
@Export(name = "main", format = ExportFormat.JSON, enabled = true)

// CLEARER when the name expresses the exact role:
@Export(name = "customer-summary", format = ExportFormat.JSON)
```

These lines are illustrative. If `enabled=true` is already a well-documented default, there is no need to repeat it everywhere. However, when readers need to notice that a configuration was disabled for rollout reasons, `enabled = false` is important information and should remain explicit.

Avoid names like `a()`, `b()`, `data()` when meaning is not obvious. If a single annotation grows to dozens of conflicting optional fields, the metadata may be mixing multiple business concepts; split them into annotation types with clear responsibilities.

### When to use `value()` instead of a named field?

Java allows shorthand syntax for an element named `value`:

```java
@interface Alias {
    String value();
}

// When the annotation type is declared with matching target/retention:
@Alias("customer-id")
```

This is an **illustrative syntax example**. If a repeatable annotation carries only one obvious value such as an alias, `@Alias("customer-id")` is very concise. However, for annotations with multiple attributes, `@Export("main", ...)` cannot replace all attributes with shorthand; use explicit names like `name = ...`, `format = ...`.

**Practical rule:** use `value()` when the annotation genuinely describes a single obvious primary value. For metadata with multiple independent fields, explicit naming aids review and extension.

## 4. Valid annotation values are not arbitrary objects

An element of an annotation type in Java can only have valid types, such as primitive types, `String`, `Class`, enums, annotation types, or one-dimensional arrays of those types. You cannot declare `List<String>`, `Map<String,Object>`, generic type parameters, or arbitrarily computed data as annotation element types.

```java
@interface Labels {
    String[] value() default {};
}

@interface ConverterType {
    Class<?> value();
}
```

These are **illustrative declarations**. `String[]` and `Class<?>` are supported choices; values at annotation usage sites must satisfy the corresponding *compile-time constants*/class literals/enum constants/annotation values requirements.

**Invalid** examples:

```java
// WRONG: List is not a valid annotation element type.
// @interface Invalid {
//     java.util.List<String> names();
// }

// WRONG: annotation expressions do not accept a runtime method invocation.
// @SomeTag(value = System.getenv("PROFILE"))
```

When metadata varies by deploy environment, account, or real-time data, move the varying part into **configuration/runtime data** instead of forcing it into annotations.

### Enum or String?

- Use an **enum** when the value set is small, stable, and belongs to the code-managed type system; e.g., `JSON`, `CSV`, `TEXT`.
- Use **`String`** when names are user-defined identifiers, namespaced, extensible by external plugins, or need to match string standards.
- If using `String`, **validate**: non-empty, whether duplicates are allowed, case sensitivity, allowed characters, and namespace rules.

`@Export(name = "compact", format = ExportFormat.JSON)` uses both: enum expresses the **format**, string expresses the **entry name**. Do not turn everything into strings merely to avoid defining an enum when metadata is important and has a finite value domain.

## 5. Choosing retention and target for actual consumers

With repeatable annotations, identify **who will read the metadata** and **at which stage**.

| Consumer | Typically appropriate retention | Example |
| --- | --- | --- |
| Static analyzer / compiler plugin processing source | `SOURCE` | Checking duplicate aliases at compile time |
| Tool reading or transforming compiled class files | `CLASS` | Analyzing metadata in bytecode |
| Reflection / framework at runtime | `RUNTIME` | Discovering export configs at startup |
| No tool reading it | Annotation not yet needed | Metadata has no effect without a consumer |

If `@Retention` is omitted, the default is `RetentionPolicy.CLASS`; therefore **do not** define `@Repeatable` and then expect `getAnnotationsByType` to read it at runtime without setting `RUNTIME`.

### Container target must match

If `Export` allows annotating methods, container `Exports` must also permit that location. For an API where repeatable annotations are permitted on methods and types, verify whether the shared target matches intent:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Aliases.class)
@interface Alias {
    String value();
}

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@interface Aliases {
    Alias[] value();
}
```

This is an **illustrative declaration example** for an alias annotation, separate from `@Export` above. It permits only `TYPE` and `METHOD` locations; it does not apply to `PARAMETER`, `FIELD`, or `TYPE_USE`. Avoid expanding targets unnecessarily, because metadata placed where no consumer looks often causes confusion.

**Language rule note:** the container's retention must **preserve metadata at least as long as the repeatable annotation requires**. If the repeatable annotation is `RUNTIME` while the container is `CLASS`, the definition is invalid. Rules for `@Target`, `@Documented`, and `@Inherited` must also align between the repeatable type and container.

### Are `@Documented` and `@Inherited` default choices?

`@Documented` causes an annotation to be included in documentation generated by Javadoc; use it when metadata is a visible part of the public contract. If `@Documented` is placed on the repeatable annotation, the container must satisfy Java's corresponding condition.

`@Inherited` **only applies to class-level annotation inheritance**, and does not automatically pass annotations on methods, fields, packages, or interfaces down in every way. If a repeatable annotation type carries `@Inherited`, its container must also satisfy the corresponding constraints.

Do not add `@Inherited` merely to "keep things flexible". In particular, multi-entry metadata inheritance has clear rules about **replacement** on subclasses, with no default "merge all configs from every ancestor" behavior.

## 6. Reflection: reading each repeated annotation with the right API

For repeatable annotations with `RUNTIME` retention, the common way to read metadata is:

```java
Method method = ReportService.class.getDeclaredMethod("publish");
Export[] entries = method.getAnnotationsByType(Export.class);

for (Export entry : entries) {
    System.out.println(entry.name() + ":" + entry.format());
}
```

This is an **illustrative snippet**, requiring `java.lang.reflect.Method`, class `ReportService`, and the `Export` definitions from earlier. The key point is using **`getAnnotationsByType(Export.class)`**, not `getAnnotation(Export.class)` while assuming there is always one entry.

When a repeatable annotation appears multiple times, the compiler represents them via the container annotation. **`getAnnotationsByType` recognizes the container and returns the repeated entries** as an array, keeping metadata-consuming code uniform across 1-entry and multi-entry cases.

### Comparing four reflection API groups

| API | Meaning | When to use |
| --- | --- | --- |
| `getAnnotation(Export.class)` | Queries a single `Export` annotation directly present / returned per `getAnnotation` rules | Mainly for non-repeatable annotations; can be `null` when only a container is present |
| `getAnnotationsByType(Export.class)` | Returns *associated* `Export` annotations per reflection rules, including expanded containers and possible class inheritance | **Preferred default** when reading repeatable annotations |
| `getDeclaredAnnotationsByType(Export.class)` | Returns repeated annotations declared directly on the element, without inheriting from superclasses | When local-only metadata is needed |
| `getDeclaredAnnotation(Exports.class)` | Queries the direct container if present | Use when genuinely needing to inspect the container / raw representation |

Do not infer from `getAnnotations().length` that it equals the number of configuration entries. Because the compiler can represent multiple annotations of the same type inside **one container**, the number of declaration annotation objects reflected at the element level does not equal the number of logical entries.

In the example with **two `@Export` annotations**, `getAnnotation(Export.class)` can return `null` because the element carries a container rather than a direct `Export`. `getAnnotationsByType(Export.class)` returns **two** entries, matching what business code needs.

### Difference between `getAnnotationsByType` and `getDeclaredAnnotationsByType`

For annotations on a **method** like `@Export`, `@Inherited` does not apply, so both APIs normally yield the same set of annotations on the reflected method itself. For annotations on a **class** where the annotation type is marked `@Inherited`, `getAnnotationsByType` can retrieve from a superclass if the current class lacks a matching declaration; the `getDeclared...` version retrieves only local ones.

Therefore, when building framework tooling, explicitly specify **whether metadata inheritance is allowed**. Do not switch casually between the two APIs and alter runtime rules unintentionally.

## 7. Metadata is declarative data, not execution logic

`@Export(name="compact", format=JSON)` does not create JSON files, invoke `publish`, or build configuration records by itself. **Consumer code** must define the rules:

1. Which methods or classes to scan?
2. Retrieve annotations via reflection or a compile-time model?
3. Drop `enabled=false` configurations or still display them in documentation?
4. How to validate blank/duplicate names and invalid field combinations?
5. On duplicate `name`, fail, skip, or override?
6. Does execution order matter; if so, where is it defined?
7. Once valid, into what runtime configuration or registry is metadata transformed?

Example of what a consumer might do:

```java
for (Export export : method.getAnnotationsByType(Export.class)) {
    if (!export.enabled()) {
        continue;
    }
    register(export.name(), export.format());
}
```

This is only an **algorithm illustration**: `register` is an application-defined method, not a JDK API. Without a consumer, annotations remain pure metadata and produce no business effect.

**Design rule:** an annotation's documentation must state **which consumer** reads it and **the semantics of each element**. `@Repeatable` only enables representing multiple entries; it does not supply a processing policy for them.

## 8. Defining uniqueness, ordering, and conflicts

Extensible metadata easily becomes a burden if teams interpret duplicates and precedence differently.

### Choose a clear identity key

For example, `@Export` specifies `name` as a unique key within **one method**. When scanning annotations, validate:

```java
Set<String> seen = new HashSet<>();

for (Export entry : method.getAnnotationsByType(Export.class)) {
    String key = entry.name().trim();
    if (key.isEmpty()) {
        throw new IllegalArgumentException("Export name is blank");
    }
    if (!seen.add(key)) {
        throw new IllegalArgumentException("Duplicate export: " + key);
    }
}
```

This is an **illustrative code snippet**, requiring `java.util.Set`/`HashSet`, `Method`, and the annotations above. Normalizing with `trim()` is an application-specific policy: if `trim` is used during validation, be consistent about whether the trimmed value is also used as the key. Never let the system accept whitespace in names in one place while stripping whitespace during comparison without a rule.

### Does order carry meaning?

The written order of repeated annotations is preserved in how entries are contained per Java rules for repeated annotations; however, business APIs **should not abuse source order** as priority if users need explicit rules.

If order is a business requirement, consider declaring:

```java
@interface OrderedStep {
    String name();
    int order();
}
```

This is an **illustrative annotation**. With metadata across multiple modules or plugins, define an explicit comparator—for instance sorting by `order` then `name`—and specify how duplicate `order` values are handled. If order does **not** matter, state that entries form a logical configuration set and avoid relying on reflection order in the program.

### Do not default to "last one wins" without a contract

The two lines below may be an invalid configuration:

```java
@Export(name = "compact", format = ExportFormat.JSON)
@Export(name = "compact", format = ExportFormat.CSV)
void publish() {}
```

This is an **illustrative declaration** that Java accepts because `@Repeatable` permits multiple entries of the same type. Yet **business rules** may forbid two configurations sharing the same `name`. Do not silently pick the last entry and hide a configuration mistake. Usually it is best to **fail fast** with a message identifying the method and duplicate key.

### Aggregation rules that must be published

When metadata is inherited or scanned across multiple classes or modules, distinguish:

- **Duplicate entry on the same declaration:** normally an error.
- **Duplicate key across two different declarations:** depends on application namespace; may be valid or invalid.
- **Overriding metadata on subclasses:** Java reflection inheritance rules differ from framework merge policies.
- **Duplicate keys after normalization:** must be validated the same as direct duplicates.

Write tests for these cases before relying on metadata to drive real behavior.

## 9. Extending schemas without breaking users

An annotation type is an API. Once many classes use `@Export`, schema edits must be treated as contract changes.

### New fields should have sensible defaults

First version:

```java
@interface Export {
    String name();
    ExportFormat format();
}
```

When wanting to add a description:

```java
@interface Export {
    String name();
    ExportFormat format();
    String description() default "";
}
```

These are **two independent illustrative versions**, not defined simultaneously in one file. Adding a new field with default `""` lets existing source usages avoid adding `description` immediately. Remember, however: defaults must have stable meaning; if `""` creates ambiguity between "no description" and "intentionally empty description", document it in the contract.

**Note:** even though adding defaulted elements improves compatibility, every public API change must still check old consumers and binaries. Adding a **mandatory** element without a default can break compilation of existing source code on rebuild or cause errors reading annotation values from older compiled artifacts.

### Do not abuse "spare" flags

Repeatedly adding fields like `mode2`, `legacyFormat`, `enabledForPartner`, `specialCase` turns an annotation into a tangled configuration dump. Instead:

1. Define a clear domain model (`Export` is an export variant).
2. Use nested enums/annotations when there is a genuinely stable substructure.
3. For frequently changing data, point to an external **profile name** rather than hardcoding everything in annotations.
4. Keep required field counts low without sacrificing essential information.
5. Write a migration guide if renaming or changing field meanings.

### Changing defaults is also a behavior change

If users relied on `enabled() default true`, switching it to `false` changes how consumers process **every entry that omits `enabled`** when running against the new annotation library version. "Unchanged code" does not equate to "unchanged behavior".

Therefore, defaults must **be treated as part of the public contract**: documented in Javadoc, covered by tests, and governed by versioning policy.

## 10. Reflection, compile-time processors, and bytecode tools: pick one source of truth

When choosing how to read metadata, determine retention and timing.

### Runtime reflection

If the application needs to scan annotations at startup, use `@Retention(RUNTIME)` and APIs like `getAnnotationsByType`. Reflection is convenient for classpath/modulepath-based registries, though you must control scan scope, access permissions, and error handling rules.

**Do not** scan the entire classpath assuming the JDK provides an API that automatically lists every existing class. Java core reflection requires already having a `Class<?>` or `AnnotatedElement` to query annotations; *class discovery* is a separate problem for the application/framework.

### Compile-time annotation processing

An annotation processor can analyze declarations before runtime, report duplicate keys, and generate registries/metadata at build time. The standard packages `javax.annotation.processing` and `javax.lang.model` remain present in modern Java SE. For repeatable annotations, understand how annotations/containers are modeled and inspect the right target sites.

```java
// PSEUDOCODE illustrating processor strategy:
// 1) Find methods with Export or Exports metadata.
// 2) Retrieve and normalize repeated entries.
// 3) Validate name, format, duplicates, access visibility.
// 4) Emit diagnostics at the appropriate source location.
// 5) Generate registry if truly needed.
```

The snippet above is **not compilable API code**. Depending on the compiler model and processor, you may need to inspect container annotations or annotation mirrors rather than assuming query APIs flatten all repeatable annotations automatically like reflection.

### Bytecode analysis

If metadata must survive in compiled dependencies without requiring runtime reflection, `RetentionPolicy.CLASS` can suffice for class-file-reading tools. With `SOURCE`, information is not retained in the binary. Bytecode-reading tools must understand class-file annotation attributes; do not treat Java reflection as a reader for `CLASS`-retention metadata.

### Avoid maintaining three conflicting parser implementations

If the same annotation is read by a processor, a runtime library, and a class-file analysis tool, maintain a **single unified contract** for duplicates, defaults, enum values, normalization, and versioning. Share specifications or test fixtures; avoid letting each tool interpret `@Export` differently.

## 11. Repeated metadata with `@Inherited`: the rule is not accumulation

Metadata inheritance is an easy topic to get wrong when designing annotations that can repeat on classes.

Class-level annotation example:

```java
import java.lang.annotation.*;

@Inherited
@Repeatable(Labels.class)
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@interface Label {
    String value();
}

@Inherited
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@interface Labels {
    Label[] value();
}
```

This is an **illustrative declaration**. Both repeatable `Label` and container `Labels` have `@Inherited`, satisfying constraints when inheritance is desired.

```java
@Label("base-a")
@Label("base-b")
class Base {}

class Child extends Base {}

@Label("child")
class SpecializedChild extends Base {}
```

This is an **illustration** using the annotations above. At the class level:

- `Child.class.getAnnotationsByType(Label.class)` can retrieve the two labels from `Base` because `Child` declares no matching `Label`/container, and `Label` is `@Inherited`.
- `SpecializedChild.class.getAnnotationsByType(Label.class)` yields **the metadata declared on child** instead of automatically merging `Base`'s labels. For repeatable annotations, the *associated annotations* lookup rule does not define arbitrary accumulation across a class hierarchy.
- `getDeclaredAnnotationsByType(Label.class)` reflects only metadata declared directly on the class under inspection.

**Do not confuse** `@Inherited` with interface inheritance: annotations on an interface are not automatically propagated to classes that `implements` it merely because `@Inherited` is present. `@Inherited` also does not make parent method annotations "stick to overriding methods" in subclasses.

If a business requirement is to **merge all labels from every superclass**, the framework must walk the superclass chain itself and decide ordering, precedence, and deduplication. Java reflection does not define a generic merge operation for your domain metadata.

## 12. Interaction between repeatable annotations and type-use annotations

`@Repeatable` is a property of an annotation type, whereas `@Target(TYPE_USE)` allows it to appear at **type-use locations**. Both concepts can be combined when multiple labels are genuinely needed on a type argument or type component.

```java
import java.lang.annotation.*;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Qualifiers.class)
@interface Qualifier {
    String value();
}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface Qualifiers {
    Qualifier[] value();
}

class Sample {
    java.util.List<
            @Qualifier("public")
            @Qualifier("normalized")
            String> names;
}
```

This is an **illustrative declaration**, not a runnable program. Because the annotations sit on **`String` inside the type argument**, reading them via reflection requires `AnnotatedParameterizedType` and `AnnotatedType`:

```java
java.lang.reflect.Field field =
        Sample.class.getDeclaredField("names");

java.lang.reflect.AnnotatedParameterizedType type =
        (java.lang.reflect.AnnotatedParameterizedType)
                field.getAnnotatedType();

Qualifier[] qualifiers = type.getAnnotatedActualTypeArguments()[0]
        .getAnnotationsByType(Qualifier.class);
```

This illustrative snippet must handle `NoSuchFieldException`. Do not call `field.getAnnotationsByType(Qualifier.class)` and conclude there is no metadata: that API queries the **field declaration**, whereas the annotations sit on the **type argument**.

**Design choice:** permit `TYPE_USE` only when the metadata genuinely describes the *type at its point of use* (e.g., qualifiers for static analysis). If an annotation describes the method or endpoint itself, `METHOD` is usually clearer; do not open targets to every location just because it "seems extensible".

## 13. Organizing code for fast reviewer reading

A guideline for repeated metadata in source:

```java
@Export(name = "summary", format = ExportFormat.JSON)
@Export(name = "table", format = ExportFormat.CSV)
public void publishReport() {
    // ...
}
```

This is illustrative. Reviewers immediately see **two entries** and **two names**. If annotations have multiple parameters:

```java
@Export(
        name = "summary",
        format = ExportFormat.JSON,
        enabled = true
)
@Export(
        name = "archive",
        format = ExportFormat.CSV,
        enabled = false
)
public void publishReport() {
    // ...
}
```

Line wrapping helps readability when entries grow long, yet **do not write `enabled=true` everywhere** if it is already an obvious default and writing it obscures what matters. Keep repeated annotations grouped together, use a stable source sort order, and avoid mixing unrelated annotation types between entries.

When an annotation has one primary String and is repeated multiple times:

```java
@Alias("customer-id")
@Alias("client-id")
@Alias("account-id")
String id;
```

This is illustrative, requiring an `Alias` type defined as `@Repeatable`, with target `FIELD` and a suitable container. Reading it is easier than a single string `"customer-id, client-id, account-id"` because the data is structured, needing no manual comma splitting or escaping.

### Avoiding an "annotation jungle"

When a method accumulates dozens of repeated annotations holding constantly changing policies, metadata may **be in the wrong architectural layer**. Consider:

- A named policy profile: `@PolicyProfile("customer-export-v2")`, keeping large data in external configuration.
- A configuration object or builder, if runtime validation or conditional logic is needed.
- A data table or versioned schema if users should not recompile the app whenever policies change.

Do not keep entire lists of access permissions, routes, or financial rules as source annotations merely to look declarative.

## 14. Complete JDK 17+ Java program: repeatable annotations with validation and reflection

This standalone example illustrates how to define **extensible yet readable metadata**. A method has two `@Export` configurations. At runtime, entries are read with `getAnnotationsByType`, validated for unique names, checked for enum formats, disabled configs are skipped when counting active entries, and containers are distinguished from single annotations.

File **RepeatableMetadataDemo.java**:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.HashSet;
import java.util.Set;

public class RepeatableMetadataDemo {

    enum ExportFormat {
        JSON, CSV, TEXT
    }

    @Documented
    @Target(ElementType.METHOD)
    @Retention(RetentionPolicy.RUNTIME)
    @Repeatable(Exports.class)
    @interface Export {
        String name();
        ExportFormat format();
        boolean enabled() default true;
    }

    @Documented
    @Target(ElementType.METHOD)
    @Retention(RetentionPolicy.RUNTIME)
    @interface Exports {
        Export[] value();
    }

    static class ReportService {
        @Export(name = "compact", format = ExportFormat.JSON)
        @Export(name = "table", format = ExportFormat.CSV,
                enabled = false)
        public void publish() {
            // Application code decides how to publish.
        }

        @Export(name = "audit", format = ExportFormat.TEXT)
        public void audit() {
            // A method with just one export entry.
        }
    }

    static void inspect(Method method) {
        Export[] entries = method.getAnnotationsByType(Export.class);
        Set<String> usedNames = new HashSet<>();
        int enabledCount = 0;

        for (Export entry : entries) {
            String key = entry.name();
            if (key.isBlank() || !key.equals(key.strip())) {
                throw new IllegalArgumentException(
                        "Invalid export name: " + key);
            }
            if (!usedNames.add(key)) {
                throw new IllegalArgumentException(
                        "Duplicate export name: " + key);
            }

            System.out.println(entry.name() + "|"
                    + entry.format() + "|" + entry.enabled());

            if (entry.enabled()) {
                enabledCount++;
            }
        }

        System.out.println("entries=" + entries.length
                + ", enabled=" + enabledCount);
    }

    public static void main(String[] args) throws Exception {
        Method publish =
                ReportService.class.getDeclaredMethod("publish");

        Export[] repeated = publish.getAnnotationsByType(Export.class);
        Exports container =
                publish.getDeclaredAnnotation(Exports.class);

        System.out.println("repeated=" + repeated.length);
        System.out.println("container=" +
                (container == null ? 0 : container.value().length));
        System.out.println("singleDirect=" +
                (publish.getDeclaredAnnotation(Export.class) != null));

        inspect(publish);

        Method audit =
                ReportService.class.getDeclaredMethod("audit");

        System.out.println("auditDirect=" +
                (audit.getDeclaredAnnotation(Export.class) != null));
        inspect(audit);
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac RepeatableMetadataDemo.java
java RepeatableMetadataDemo
```

**Exact stdout:**

```text
repeated=2
container=2
singleDirect=false
compact|JSON|true
table|CSV|false
entries=2, enabled=1
auditDirect=true
audit|TEXT|true
entries=1, enabled=1
```

**Explanation of results:**

1. `getAnnotationsByType(Export.class)` returns **2** entries when `publish` declares two `@Export` annotations.
2. `getDeclaredAnnotation(Exports.class)` shows the corresponding container also has two elements.
3. `getDeclaredAnnotation(Export.class)` returns `null` for `publish`, because the repeated case is indirectly contained; `singleDirect=false`.
4. Each entry prints the right name, `ExportFormat` enum, and `enabled` flag. The default `true` is used for `compact`.
5. `enabledCount` is **1** because `table` is declared `enabled=false`. The example **still prints the disabled entry's metadata** before counting active entries: this is a more transparent policy than "hiding" the entry.
6. Method `audit` has only one direct `@Export`, so `auditDirect=true` and `getAnnotationsByType` still returns one element. Consumers use **the same API** for both single and multiple annotations.

The example uses supported meta-annotations without needing frameworks, databases, or external I/O. It also does not invoke `publish()` itself: the metadata scanner merely observes configurations; actual export behavior must be written separately in application logic.

## 15. Testing metadata as part of the public API

Do not stop at "it compiles". A mature annotation library needs tests for at least the following aspects:

| Test group | Example | What to verify |
| --- | --- | --- |
| Zero entries | Method without `@Export` | `getAnnotationsByType` returns an empty array |
| Single entry | Only `@Export("...")` or named fields | One element, valid target |
| Multiple entries | Two or three `@Export` annotations | Right API returns all entries |
| Direct container | `@Exports({...})` | Consumer still retrieves logical entries |
| Defaults | Omitting `enabled` | Correct default value |
| Duplicate key | Two entries with same `name` | Consumer reports clear error |
| Blank key | `name=""` or all whitespace | Validation catches error |
| Enum values | Each supported `ExportFormat` | Consumer handles properly |
| Retention | Runtime reflection on compiled class | Metadata still exists |
| Target | Applied to disallowed location | Compiler reports error |
| Inheritance | Class annotations with/without `@Inherited` | Correct precedence/merge policy |
| Compatibility | Consumers built against old/new versions | No accidental default changes or lost data |

### Test both source and compiled artifacts

For `RUNTIME` repeatable annotations, test reflection on actually compiled classes. If using `CLASS` for a bytecode processor, test the class-file-reading tool. If using `SOURCE` for an annotation processor, test code generation or diagnostics at compile time.

**A single test type does not prove every stage.** Runtime tests do not indicate whether an annotation processor receives full type-use metadata; processor tests do not guarantee runtime reflection can read it if retention is wrong.

### Early validation and good error messages

When detecting duplicates, report:

- The annotation name and the field acting as key;
- The class/method containing the metadata;
- The conflicting values;
- The policy rule: "cannot declare two exports with the same name";
- Suggested fix: rename or remove the duplicate entry.

If validation can happen during the build, errors are caught earlier than at runtime. Still, building an annotation processor just to handle one trivial case may not be worth the effort; weigh API scale and stability.

## 16. Anti-patterns that make metadata hard to maintain

### Anti-pattern 1 — One annotation holding every format

```java
@interface OutputOptions {
    boolean csv() default false;
    boolean json() default false;
    boolean xml() default false;
    boolean includeHeader() default false;
    boolean encrypt() default false;
    boolean email() default false;
}
```

This is an **illustrative design not to imitate**. It mixes format, header policy, security, and delivery channel into a set of flags with unclear relationships, causing combinations to explode. Separate concepts by responsibility; use repeatable annotations for one consistent entry kind.

### Anti-pattern 2 — Packing data into strings requiring custom parsing

```java
// HARD TO READ, error-prone escaping:
@Options("compact:JSON;table:CSV;archive:TEXT")
```

This is an **illustration** with an undefined `@Options` annotation. A string DSL prevents compiler enum checking, makes refactoring hard, and breaks easily when values contain delimiters. Prefer structured annotation elements when data is small and static.

### Anti-pattern 3 — Mixing execution code into metadata expectations

```java
@Export(name = "audit", format = ExportFormat.TEXT)
// Java does not automatically call this method just because it is annotated.
void doSomething() {}
```

This is illustrative. Annotations have no executable body; applications require an explicit consumer or framework. Never write guidance like "add the annotation and it runs automatically" without describing the framework and lifecycle.

### Anti-pattern 4 — Not synchronizing container `@Retention`

A repeatable annotation needing runtime reflection whose container is only `CLASS` is an invalid design and may be rejected by the compiler under `@Repeatable` conditions. Specify exact policy for both; unit-test with two or more direct annotations to ensure the container works.

### Anti-pattern 5 — Using only `getAnnotation`

This snippet easily misses metadata when there are multiple entries:

```java
Export export = method.getAnnotation(Export.class);
// Can be null when two Export instances are contained inside Exports.
```

This is illustrative. Replace it with `Export[] exports = method.getAnnotationsByType(Export.class);` to read repeatable cases as intended.

### Anti-pattern 6 — Leaving metadata inheritance ambiguous

Do not assume `@Inherited` merges all information across superclasses/interfaces. For layered configurations, describe an explicit algorithm. If you only want metadata on the current declaration, use `getDeclaredAnnotationsByType`.

### Anti-pattern 7 — Making everything optional

Annotations with too many `default ""`, `default 0`, `default false` easily accept meaningless entries and force consumers to guess. **Domain-mandatory** attributes should be elements without defaults; only genuinely optional attributes should have clearly specified defaults.

### Anti-pattern 8 — Ignoring conflicts

`@Repeatable` allows multiple annotations of the same type, yet does **not** define business duplicates. If two entries share a key but differ in format, silent overrides can produce wrong results. Validate early, fail fast, and write contextual messages.

### Anti-pattern 9 — Changing attribute names or meanings without migration

Renaming `format` to `type` can force hundreds of source usages to change. With compiled binaries, changing annotation elements is even trickier. Design the schema carefully upfront, add defaulted fields when needed, provide migration paths, and test real consumers.

### Anti-pattern 10 — Abusing annotations to store dynamic runtime data

Export lists varying per user permissions, time of day, or environment config normally should not be compiled hard into source. Use annotations to describe **static capabilities**, then use runtime configuration to decide **what is enabled for whom**.

## 17. Workflow for designing an extensible repeatable annotation

Before defining a new annotation type, proceed step by step:

1. **Describe a single entry in one clear sentence.** E.g., "an Export declares one report export variant".
2. **Confirm repetition is needed.** If 0, 1, or many entries sharing the same schema can exist on one declaration, `@Repeatable` is worth considering.
3. **Define applicability scope.** Class, method, field, parameter, or type use only? Pick the smallest sufficient `@Target`.
4. **Identify the reader.** Build tool, annotation processor, bytecode processor, runtime reflection, or framework?
5. **Choose retention for the reader.** Keep repeatable annotation and container in sync.
6. **Pick an identity key.** Must entry names be unique? Case-sensitive?
7. **Design elements.** Clear names, valid types, enums for stable value sets; avoid impossible states.
8. **Choose contract-backed defaults.** Default only genuinely optional items; do not use meaningless defaults to dodge validation.
9. **Pick an evocative container name.** `Export`/`Exports` or `Alias`/`Aliases`, with `value(): T[]` and compatible meta-annotations.
10. **Define ordering and duplicates.** If order has meaning, model ordering explicitly; if duplicates occur, report an error or establish clear rules.
11. **Build consumers with by-type APIs.** Never assume an annotation appears only once.
12. **Test single/multiple/zero annotations.** Add tests for retention, target, defaults, duplicates, and inheritance if applicable.
13. **Prepare a versioning strategy.** Metadata is a public contract; do not change semantics silently in new releases.
14. **Evaluate complexity.** If metadata grows too long or too dynamic, switch to an appropriate model/config instead of piling on annotations.

## 18. Practice exercises

**Exercise 1 — define Repeatable.** Create `@Alias(value)` repeatable on a field. Define container `@Aliases` with `Alias[] value()` and set compatible `@Target(FIELD)` and `@Retention(RUNTIME)` on both. Attach three aliases to a field and read them with `Field.getAnnotationsByType(Alias.class)`.

**Exercise 2 — one annotation vs. multiple annotations.** Have two methods: the first has one `@Alias`, the second has two `@Alias` annotations. Compare `getAnnotation(Alias.class)` and `getAnnotationsByType(Alias.class)` results. **Hint:** by-type is the stable API for both cases; the container affects how metadata is directly present.

**Exercise 3 — validation.** Add checks that aliases are non-empty, not whitespace-only, and non-duplicate after a normalization rule you publish clearly. If duplicated, throw `IllegalArgumentException` including field name and alias.

**Exercise 4 — retention.** Change `RUNTIME` to `CLASS` on both the repeatable annotation and container, compile, then try reflection. **Guided answer:** metadata can still reside in the class file, yet Java core reflection does not return those annotations. Do not confuse "not visible in reflection" with "not stored in binary".

**Exercise 5 — schema evolution.** Given `@Export(name,format)` already used in many places, add a `description` field without forcing edits at every call site. **Hint:** `String description() default "";`, while documenting the default's meaning in Javadoc.

**Exercise 6 — source readability.** Compare `@Options("a:X;b:Y")` with two `@Option(name="a",type=X)`/`@Option(name="b",type=Y)`. Analyze compiler checking, escaping, IDE support, and schema extension cost.

**Exercise 7 — inherited annotations.** Design a repeatable and `@Inherited` class annotation `@Label`, implementing a compatible container. Predict `getAnnotationsByType(Label.class)` on a subclass declaring no annotation and on a subclass with its own label. **Guided answer:** there is no default merging of all parent/child labels; check associated-annotation rules and implement a framework merge policy if needed.

**Exercise 8 — data domain or metadata?** Should a list of 500 permissions changing daily per customer be written as 500 repeated `@Permission` annotations on one method? **Hint:** usually no; repeatable annotations suit static metadata with moderate entry counts, whereas dynamic runtime permissions require configuration/data stores and dedicated security policies.

## 19. Quick takeaways

- `@Repeatable(Container.class)` allows **an annotation type to appear multiple times** at the same valid location.
- The container needs a `value()` element of type **array of the repeatable annotation** and must have compatible meta-annotations.
- **Read using `getAnnotationsByType(T.class)`** when you need the logical list of entries; do not use a single `getAnnotation` for the entire set.
- **`@Retention` and `@Target` are part of API design**, not arbitrary details. If reflection is needed, use `RUNTIME` and accurate targets.
- **Annotations have no behavior of their own**; there must be a concrete consumer/validator/framework to apply metadata.
- Each entry should be **small, clearly keyed, clearly named, strongly typed, and meaningfully defaulted**.
- Duplicates and ordering are **domain** decisions, not solved automatically by `@Repeatable`.
- `@Inherited` does not mean automatically merging metadata across all classes/interfaces/methods.
- **Safe schema evolution:** add sensibly defaulted fields when needed, test source/binary consumers, and document versioning.
- When data is too dynamic or too large, **do not force annotations to act as a configuration database**.

### Official documentation

- [JLS `9.6.3 — Repeatable Annotation Types`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.3)
- [JLS `9.7.5 — Multiple Annotations of the Same Type`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.5)
- [Java SE 25 — Repeatable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Repeatable.html)
- [Java SE 25 — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html)
- [Java SE 25 — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html)
- [Java SE 25 — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html)
- [Java SE 25 — Inherited](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Inherited.html)
