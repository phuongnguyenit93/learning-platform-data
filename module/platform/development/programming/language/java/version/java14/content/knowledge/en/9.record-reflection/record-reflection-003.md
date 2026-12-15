# Name, Type, and Accessor in `RecordComponent` (Java 16+)

## 1. What Is `RecordComponent` Used For?

A **record** declares its data components (*record components*) directly in the type header:

```java
public record OrderLine(String sku, int count, java.util.List<String> tags) {}
```

The three components are `sku`, `count`, and `tags` in order. From this information, Java provides the corresponding member fields, the canonical constructor, the accessors `sku()`, `count()`, `tags()`, and value-based methods such as `equals`/`hashCode`.

When you need to **read record structure at runtime**, the reflection API provides the **`java.lang.reflect.RecordComponent`** class. Each `RecordComponent` is *metadata for one component declared in the record header*: name, type, generic type, accessor, annotations, and the owning record class.

Make a clear distinction:

- `RecordComponent` **is not the value of a component** in a specific `OrderLine` object.
- `RecordComponent` **is not** a `Field` or a `Method`, even though it relates to the backing field and the record's accessor.
- To **read the value** from an instance, get the `Method` via `getAccessor()`, then invoke the method on a **valid instance**; or, if the type is already known at compile time, call `orderLine.sku()` directly.
- Reflection helps tools such as mappers, serializers, schema generators, or metadata validators recognize a record's components without hardcoding component names.

**Version scope:** Records were introduced in preview in Java 14 and finalized in **Java 16** ([JEP 395](https://openjdk.org/jeps/395)). The `Class.isRecord()`, `Class.getRecordComponents()`, and `RecordComponent` APIs are the **current** approach, usable in Java 16+ without a preview flag. Practical examples use `--release 17` to target JDK 17 and later.

## 2. Starting from `Class`: Checking for Record and Retrieving the Component List

```java
Class<OrderLine> type = OrderLine.class;

if (type.isRecord()) {
    RecordComponent[] components = type.getRecordComponents();
    for (RecordComponent component : components) {
        System.out.println(component.getName());
    }
}
```

This is an **illustrative code snippet**, requiring `import java.lang.reflect.RecordComponent` and `OrderLine` defined as above. Two important methods of `java.lang.Class` are:

1. **`isRecord()`**: returns `true` if the class is declared as a record. A regular class, even with `final` fields and manually written record-like accessors, does not become a record merely by having a similar structure.
2. **`getRecordComponents()`**: if the class is a record, returns a `RecordComponent[]` array, **preserving declaration order in the record header**. A record with no components returns an **empty array**. For a non-record class, the method returns **`null`**, not an empty array.

Example:

```java
record Empty() {}

System.out.println(Empty.class.isRecord());                 // true
System.out.println(Empty.class.getRecordComponents().length); // 0
System.out.println(String.class.isRecord());                // false
System.out.println(String.class.getRecordComponents() == null); // true
```

The snippet above illustrates code inside a method body; `Empty` must be declared in a valid scope. Because the returned array can be `null` for non-records, always check `isRecord()` or `null` before iterating.

**Order matters:** `getRecordComponents()` preserves the order from the record header, which also determines the parameter order of the canonical constructor. Do not use the order from `getDeclaredFields()` or `getDeclaredMethods()` to infer component order; those APIs have different semantics and contracts.

## 3. Essential Methods of `RecordComponent`

| API | Return type | Question it answers |
| --- | --- | --- |
| `getName()` | `String` | What is the component's name in the record header? |
| `getType()` | `Class<?>` | What is the component's type at the runtime/erasure level? |
| `getGenericType()` | `Type` | What is the declared type, including generic info like `List<String>` or type variable `T`? |
| `getAccessor()` | `Method` | Which method is the accessor corresponding to the component? |
| `getDeclaringRecord()` | `Class<?>` | Which record declared this component? |
| `getGenericSignature()` | `String` | What is the generic signature in JVM representation? |
| `getAnnotatedType()` | `AnnotatedType` | What are the type-use annotations on the component's type? |
| `getAnnotation(...)` and `getAnnotations()` | Annotation / annotation array | What declaration annotations with appropriate retention are attached to the component? |

This lesson focuses on the three core groups **name – type – accessor**; the auxiliary methods at the bottom of the table help cover real-world reflection scenarios.

### `getName()`: Name from the Declaration, Not JavaBeans Getter Names

With:

```java
record Person(String fullName, boolean active) {}
```

the component names are `fullName` and `active`. The accessors provided by the record are `fullName()` and `active()`. It **does not automatically generate** `getFullName()` or `isActive()`.

`getName()` returns the exact name in the header, making it very useful for building JSON field names, data column names, or display labels, though a tool needs its own mapping rules if renaming is desired.

### `getType()`: Type at the `Class<?>` Level

- For `String sku`: `getType()` is `String.class`.
- For `int count`: `getType()` is `int.class`, not `Integer.class`.
- For `List<String> tags`: `getType()` is `List.class`, **not** "`List<String>.class`", because generic type arguments are erased when represented as a `Class`.

You can use `getType().getTypeName()` to print a readable name, such as `java.lang.String`, `int`, or `java.util.List`.

### `getGenericType()`: Preserving Generic Information at the Declaration Level

`getGenericType()` returns a `java.lang.reflect.Type`. When a component is declared as `List<String>`, the result can be a `ParameterizedType` describing the type argument `String`, and `getTypeName()` will render `java.util.List<java.lang.String>`.

For a generic record `record Holder<T>(T value) {}`, the `value` component has `getType() == Object.class` if `T` is unbounded, whereas `getGenericType().getTypeName()` returns `T`.

**Do not confuse the generic declaration with the actual type of an instance.** If you invoke reflection on `Holder.class`, the metadata for `T` remains **type variable `T`**, even at a code site that holds a `Holder<String>` object; Java does not store each substituted generic parameter per instance in a way that turns `getGenericType()` into `String.class`.

### `getAccessor()`: Finding the Component's Exact Accessor Method

`getAccessor()` returns the `java.lang.reflect.Method` corresponding to the component's accessor:

- For component `sku`, the accessor is `sku()`, not `getSku()`.
- For `count`, the accessor is `count()`, returning `int`.
- An accessor takes no parameters (`getParameterCount() == 0`); its return type reflects the appropriate component type.
- The method may be compiler-generated or explicitly defined by the record author. When explicitly defined by the author, invoking the accessor still executes that method's logic.

You can retrieve the value via `accessor.invoke(recordInstance)`. `Method.invoke` returns `Object`; primitive results such as `int` are **boxed** into wrappers such as `Integer`. If called with the wrong instance or lacking access rights, reflection can throw exceptions.

## 4. Complete Example: Reading Name, Type, and Invoking the Accessor

Create the following **`RecordComponentDemo.java`** file. The example uses a three-component record, a generic record, and a custom annotation on a component. Everything is in one file and can be compiled/run with JDK 17+:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;
import java.util.List;

public class RecordComponentDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    public @interface Label {
        String value();
    }

    public record OrderLine(
            @Label("Item code") String sku,
            int count,
            List<String> tags) {
        public OrderLine {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("invalid sku");
            }
            tags = List.copyOf(tags);
        }
    }

    public record Holder<T>(T value) {}

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Class<OrderLine> type = OrderLine.class;
        System.out.println("record=" + type.isRecord());

        for (RecordComponent c : type.getRecordComponents()) {
            Method accessor = c.getAccessor();
            System.out.println(
                    c.getName()
                    + " | raw=" + c.getType().getTypeName()
                    + " | generic=" + c.getGenericType().getTypeName()
                    + " | accessor=" + accessor.getName() + "()"
                    + " | arity=" + accessor.getParameterCount());
        }

        OrderLine value = new OrderLine(
                "SKU-7", 2, List.of("gift", "new"));
        RecordComponent[] components = type.getRecordComponents();
        System.out.println(
                "tags=" + components[2].getAccessor().invoke(value));
        System.out.println(
                "label=" + components[0]
                        .getAnnotation(Label.class).value());
        System.out.println(
                "declares=" + (components[0].getDeclaringRecord() == type));

        RecordComponent generic =
                Holder.class.getRecordComponents()[0];
        System.out.println("holderRaw="
                + generic.getType().getTypeName());
        System.out.println("holderGeneric="
                + generic.getGenericType().getTypeName());
        System.out.println("nonRecord="
                + (String.class.getRecordComponents() == null));
    }
}
```

**Compile and run:**

```bash
javac --release 17 -encoding UTF-8 RecordComponentDemo.java
java RecordComponentDemo
```

The `--release 17` flag is appropriate when using a recent enough `javac` to compile targeting Java 17. Both records and the reflection API used here are official features; `--enable-preview` is not needed.

**Exact output:**

```text
record=true
sku | raw=java.lang.String | generic=java.lang.String | accessor=sku() | arity=0
count | raw=int | generic=int | accessor=count() | arity=0
tags | raw=java.util.List | generic=java.util.List<java.lang.String> | accessor=tags() | arity=0
tags=[gift, new]
label=Item code
declares=true
holderRaw=java.lang.Object
holderGeneric=T
nonRecord=true
```

### Line-by-Line Explanation of the Output

1. `record=true` because `OrderLine` is declared with the `record` keyword.
2. The first three lines appear in exact header order: `sku`, `count`, `tags`. `getName()` gives the name, `getType()` the erased type, `getGenericType()` the declared type, and `getAccessor()` the zero-parameter method.
3. On `tags`, the `Class<?>` type is `java.util.List`, whereas the generic type is `java.util.List<java.lang.String>`. This is a direct example of why `getType()` and `getGenericType()` are not completely interchangeable.
4. `tags=[gift, new]` is the **component value from a specific `OrderLine` instance**, obtained via `Method.invoke(value)`. Metadata does not hold value lists on its own.
5. `label=Item code` because `@Label` has `RetentionPolicy.RUNTIME` and is permitted on `ElementType.RECORD_COMPONENT`. `getAnnotation(Label.class)` reads the annotation on the `sku` component.
6. `declares=true` because `getDeclaringRecord()` of `sku` returns `OrderLine.class`.
7. `holderRaw=java.lang.Object` while `holderGeneric=T` demonstrates erasure for an unbounded type variable in `Holder<T>`.
8. `nonRecord=true`: for `String.class`, `getRecordComponents()` is `null` because `String` is not a record.

This section demonstrates both **metadata reflection** and **reading real values** in the same example, via two distinct operations: `getRecordComponents()` and `getAccessor().invoke(instance)`.

## 5. Detailed Comparison of `getType()` and `getGenericType()`

These two APIs both describe the **declared type of a record component**, yet return two different models.

| Component declaration | `getType().getTypeName()` | `getGenericType().getTypeName()` |
| --- | --- | --- |
| `int count` | `int` | `int` |
| `String sku` | `java.lang.String` | `java.lang.String` |
| `List<String> tags` | `java.util.List` | `java.util.List<java.lang.String>` |
| `T value` in `record Holder<T>(T value)` | `java.lang.Object` | `T` |
| `T value` in `record Numeric<T extends Number>(T value)` | `java.lang.Number` | `T` |

For components with wildcards such as `List<? extends Number>`, `getGenericType()` lets you work with `ParameterizedType` and `WildcardType` type arguments at the reflection level, rather than seeing only raw `List.class`.

You can inspect the metadata kind if needed to build a schema:

```java
// Snippet inside a method that has variable c of type RecordComponent.
java.lang.reflect.Type declared = c.getGenericType();
if (declared instanceof java.lang.reflect.ParameterizedType p) {
    System.out.println(p.getRawType());
    for (java.lang.reflect.Type argument
            : p.getActualTypeArguments()) {
        System.out.println(argument.getTypeName());
    }
}
```

The snippet above **does not run standalone**; it uses variable `c` from iterating over components. Only access `getActualTypeArguments()` when it is actually a `ParameterizedType`; if the type is a `Class`, `TypeVariable`, or another reflection type, handle those cases separately.

**`getGenericSignature()` differs from `getGenericType()`:** the signature represents the generic type according to JVM class-file conventions and is suited for specialized bytecode-analysis tools. When handling types with standard Java reflection, prefer `getGenericType()`, `ParameterizedType`, and subtypes of `Type` rather than manually parsing signature strings.

**Do not use `getType()` to confirm list elements are `String`**: both `List<String>` and `List<Integer>` have raw type `List.class`. Moreover, actual data must still be validated; knowing only the declared type does not guarantee an input list at runtime contains no invalid data if raw types or unchecked operations occurred.

## 6. Accessors in Reflection: Which Method and How to Invoke It

### 6.1. Direct Access vs. Dynamic Access

When the record is already known at compile time:

```java
OrderLine line = new OrderLine("SKU-7", 2, List.of("gift"));
System.out.println(line.sku());  // SKU-7
System.out.println(line.count()); // 2
```

This is an illustrative snippet in a scope that can reference `RecordComponentDemo.OrderLine` (or import the nested `OrderLine` type). Calling the accessor directly is usually clearer, type-safe, and simpler.

When code must handle a record type **only known at runtime**, use:

```java
// Assumes: RecordComponent component and Object recordInstance already exist.
// recordInstance must be an instance of the matching record, with permitted access.
java.lang.reflect.Method accessor = component.getAccessor();
Object result = accessor.invoke(recordInstance);
```

The `invoke` call executes the accessor method. The return value is `Object`:

- `String` stays a `String`.
- `List<String>` is a list instance; generic type arguments are not reflected as a separate "`List<String>`" runtime object.
- `int` is boxed into `Integer` when returned through `Method.invoke`.
- If the accessor is explicitly written to execute extra logic, the reflection call **also executes that logic**, including any exceptions or side effects.

**Important:** `getAccessor()` is a method on `RecordComponent` for finding the corresponding accessor; do not confuse it with `Class.getDeclaredField(component.getName())`. Reflection on `Field` involves separate access-control rules, and `RecordComponent` has no API that directly returns a `Field`. Prefer public accessors when working with records as values.

### 6.2. Checking Conditions Before Invoking an Accessor

When receiving an `Object` of unknown type:

```java
static void printComponentValues(Object object)
        throws ReflectiveOperationException {
    if (object == null) {
        throw new IllegalArgumentException("object is null");
    }

    Class<?> type = object.getClass();
    if (!type.isRecord()) {
        throw new IllegalArgumentException("A record is required");
    }

    for (java.lang.reflect.RecordComponent component
            : type.getRecordComponents()) {
        java.lang.reflect.Method method = component.getAccessor();
        System.out.println(
                component.getName() + "=" + method.invoke(object));
    }
}
```

This is an **illustrative method snippet** to place inside a class; it is not a standalone file. It is useful when inspecting records **with public accessibility in the calling context**. If the record/class or accessor is inaccessible due to Java access control or module boundaries, `invoke` may throw `IllegalAccessException` or related access errors. Do not call `setAccessible(true)` by default to bypass access checks in applications.

When invoking via `Method.invoke`, account for:

- **`IllegalAccessException`** if the caller lacks permission to access the method.
- **`IllegalArgumentException`** if the passed instance does not match the method's declaring type or the arguments are inappropriate.
- **`InvocationTargetException`** if the accessor executes and throws an exception; the actual cause is in this exception's `getCause()`.
- **`NullPointerException`** if invoking an instance method with a `null` receiver.

In the complete example, both the nested record and the accessor are `public`; `main` calls them within the same class, so the call path is valid. When implementing a general-purpose library, verify accessibility, security requirements, and appropriate exception-handling policies.

### 6.3. Author-Defined Accessors Are Still Accessors

A record can define its own accessor with a matching signature:

```java
public record DisplayName(String value) {
    @Override
    public String value() {
        return value.strip();
    }
}
```

When calling `getAccessor()` for the `value` component, Java returns the `Method` describing the existing `value()`, not necessarily a compiler-generated accessor. Calling `invoke` receives the result of the `strip()` logic.

**Design note:** With records, transforming a value in an accessor can violate the **copy invariant** (reconstructing a record from its accessors should preserve equality) if the accessor returns data different from the actual component field. If normalization is needed, do it in the canonical/compact constructor so every instance holds normalized data from creation. Metadata reflection cannot fix an improperly designed accessor on its own.

## 7. Component Annotations and Annotated Types

Besides name/type/accessor, `RecordComponent` implements `AnnotatedElement`. Example from the main program:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
public @interface Label {
    String value();
}

public record OrderLine(
        @Label("Item code") String sku,
        int count,
        List<String> tags) { /* ... */ }
```

The snippet above is **excerpted for explanation** from the complete file, not a standalone program. `@Target(ElementType.RECORD_COMPONENT)` specifies that the annotation applies to a record component declaration, while `RetentionPolicy.RUNTIME` allows reflection to read it at runtime.

`component.getAnnotation(Label.class)` returns the component's annotation if present, or `null` if absent. Do not call `.value()` without checking for `null` in tools handling arbitrary records.

**Distinguishing declaration annotations from type-use annotations:**

- `getAnnotation(...)` on `RecordComponent` looks for declaration annotations on the component.
- `getAnnotatedType()` is for `TYPE_USE` information on the **declared type**, for instance if an API needs annotations placed on a type or type argument.
- `getAnnotations()` returns declaration annotations visible to reflection according to retention; it does not substitute for `getAnnotatedType()` when you need annotations on nested types within generics.
- With the same annotation name, an unsuitable `@Target`/`@Retention` prevents observing it through the expected API.

Schema-generation and validation frameworks typically must handle the right annotation kind along with runtime retention, rather than scanning only `Field` or reading only `Method`.

## 8. Common Mistakes and How to Fix Them

| Common mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Calling `getRecordComponents()` and iterating over the array on a regular class | The result is `null`, causing `NullPointerException` | Check `isRecord()` or `null` |
| Assuming an empty record returns `null` | It is still a record, just without components | Expect an empty array and `length == 0` |
| Looking up the accessor by name `getSku` | Records do not auto-generate JavaBeans getters | Use `component.getAccessor()`; the accessor is `sku()` |
| Using `getType()` to see `List<String>` | `getType()` returns raw `List.class` | Use `getGenericType()` and handle `ParameterizedType` |
| Assuming `getGenericType()` on `Holder<T>` knows `T=String` of an instance | It reflects the declared type, not automatically inferring per-instance type arguments | Pass separate type metadata if the application needs it |
| Treating `RecordComponent` like a `Field` whose value can be read directly | A component is metadata, not an instance value holder | Use accessor `Method.invoke(instance)` when values are actually needed |
| Calling the accessor with the wrong object or without access rights | Reflection enforces type and access control rules | Check the instance, public API/module boundaries, and handle exceptions |
| Thinking `Method.invoke` skips hand-written accessor logic | It executes the actual method | Treat the accessor as a method call that can throw errors |
| Assuming runtime annotations exist without `@Retention(RUNTIME)` | The annotation may not exist at runtime | Choose appropriate retention/target and check for `null` |
| Obtaining component order by iterating `getDeclaredFields()` | Field reflection is not a record-header order contract | Use `getRecordComponents()` |
| Treating `getGenericSignature()` as a human-friendly Java type string | It is a JVM-level signature representation | Use `getGenericType().getTypeName()` for basic display |
| Treating accessor invocation like direct private field access | An accessor is a method subject to method invocation rules and customization | Use the public contract and handle method results/exceptions |

## 9. Implementation Checklist for Reflection-Based Record Tools

1. **Input:** `Class<?>` or instance? If an instance, verify non-`null`.
2. **Identification:** process only when `isRecord()` is `true`; do not infer from class name or having a `componentName()` method.
3. **Listing:** call `getRecordComponents()`, preserve exact record-header order, and handle empty arrays.
4. **Name:** use `getName()` for component identifiers; if exporting JSON/schema, maintain an explicit renaming policy.
5. **Type:** use `getType()` for the raw runtime type; use `getGenericType()` if generic type arguments are needed; check `getAnnotatedType()` if type-use annotations are needed.
6. **Accessor:** use `getAccessor()` to obtain the right `Method`; verify instance/invocation permissions; if compile-time access suffices, prefer direct calls.
7. **Exceptions:** handle `ReflectiveOperationException` and appropriate access/argument errors; for `InvocationTargetException`, distinguish causes inside the accessor from reflection failures.
8. **Data model:** do not assume accessors are compiler-generated or side-effect free; do not assume collection data is deeply immutable.
9. **Verification:** test with records having primitives, generics, annotations, empty records, and non-record classes; confirm exact names, order, types, and actual values from accessors.

## 10. Self-Check Questions

**1. What do `RecordComponent.getName()` and the accessor name return for `record Task(String title)`?** Returns `title`, and the accessor is `title()`; Java does not auto-generate `getTitle()`.

**2. Why does `getType()` of `List<String>` only give `List.class`?** Because it returns `Class<?>` at the runtime/erasure level. You need `getGenericType()` to read the `String` type argument in the declaration.

**3. How does `getRecordComponents()` differ between `String.class` and `record Empty()`?** `String.class` is not a record, so it returns `null`. `Empty.class` is a record with no components, so it returns a 0-length array.

**4. Can you obtain a component's value from `RecordComponent` without an instance?** `RecordComponent` holds metadata only; invoking an instance accessor requires a suitable object. If you only need name/type, no instance is needed.

**5. For `record Holder<T>(T value)`, why does `getGenericType()` yield `T` while `getType()` yields `Object`?** Because `T` is an unbounded type variable; its erasure is `Object`, whereas generic metadata still records the declaration `T`.

**6. Does `component.getAccessor().invoke(obj)` always return the exact raw field?** It returns the result of the *accessor method*; an explicitly written accessor can transform data, so you must not arbitrarily equate its result with reading a field directly.

### Still-Applicable Official Sources

- [Oracle Java 25 API — `java.lang.reflect.RecordComponent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html): `getName`, `getType`, `getGenericType`, `getAccessor`, and supporting APIs.
- [Oracle Java 25 API — `java.lang.Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `isRecord`, `getRecordComponents`, and array/`null` return rules.
- [Dev.java — Working with Records through Reflection](https://dev.java/learn/reflection/records/): practical guide to reflection on records.
- [Oracle Java 25 API — `java.lang.reflect.Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `invoke`, access permissions, and exception handling.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): the record language feature standardized in Java 16.

**Takeaway:** `RecordComponent` describes a **component**, `getName()` returns its **name**, `getType()`/`getGenericType()` describe its **type**, and `getAccessor()` returns the **`Method` to read the value from an instance**. Always distinguish metadata, actual values, generic types, and reflection invocation permissions.
