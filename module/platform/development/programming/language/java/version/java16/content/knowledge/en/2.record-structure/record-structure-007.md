# Component Naming Rules and Names Conflicting with `Object` Methods

## 1. Component Names Become Accessor Names

Each record component is declared with a type and an identifier in the record header. If no explicit accessor is declared, Java provides a public, parameterless method with the same name as the component.

```java
record Customer(String id, String displayName) {}

Customer customer = new Customer("C-100", "An");
System.out.println(customer.id());
System.out.println(customer.displayName());
```

Because component names become part of the public API, naming must obey Java identifier rules, ensure uniqueness within the header, and avoid conflicts with parameterless methods of `java.lang.Object`.

This lesson focuses on the rules stabilized in Java 16, which continue to apply in modern Java.

## 2. Basic Rules

A component must have a valid type and name under Java identifier syntax.

- Names cannot be reserved keywords such as `class`, `int`, `return`, or `public`.
- Java is case-sensitive; `id` and `ID` are two distinct identifiers.
- Components in the same header must have distinct names.
- Names cannot belong to the list that conflicts with parameterless methods of `Object`.
- Use `lowerCamelCase` by Java convention; this is a convention, not a syntax constraint.

Invalid example due to duplicate name:

```java
// Compile error: two components with the same name.
// record Pair(String value, int value) {}
```

Good example:

```java
record InvoiceLine(String sku, int quantity, long unitPriceInCents) {}
```

## 3. Why Are Certain Names Forbidden?

Each component generates a parameterless accessor—for instance, component `name` generates `name()`. If the accessor name matches the signature of a parameterless method inherited from `Object`, a conflict can occur: a method the record itself needs to provide, or a `final` method that cannot be overridden.

Therefore, the Java Language Specification defines a list of forbidden names at the language level. Violations cause a compile error, not merely a style warning.

## 4. Eight Forbidden Component Names

The Java Language Specification mandates that a record cannot declare a component with any of the following eight names:

**`clone`, `finalize`, `getClass`, `hashCode`, `notify`, `notifyAll`, `toString`, `wait`.**

| Name | Parameterless Method in `Object` | Main Reason |
| --- | --- | --- |
| `clone` | `protected Object clone()` | A record may declare `clone()`; a component with the same name could not always have its own accessor. |
| `finalize` | `protected void finalize()` | A record may declare `finalize()`; a component with the same name could not always have its own accessor. This method is deprecated for removal. |
| `getClass` | `public final Class<?> getClass()` | `final` method, cannot be overridden by an accessor. |
| `hashCode` | `public int hashCode()` | Records have a `hashCode()` method based on all components. |
| `notify` | `public final void notify()` | `final` method, cannot be overridden by an accessor. |
| `notifyAll` | `public final void notifyAll()` | `final` method, cannot be overridden by an accessor. |
| `toString` | `public String toString()` | Records have a `toString()` method describing the entire record. |
| `wait` | `public final void wait()` | `final` method, cannot be overridden by an accessor. |

All of the following declarations cause compile errors:

```java
// record A(String clone) {}
// record B(String finalize) {}
// record C(String getClass) {}
// record D(int hashCode) {}
// record E(boolean notify) {}
// record F(boolean notifyAll) {}
// record G(String toString) {}
// record H(long wait) {}
```

The forbidden list checks exact names, not every name containing those substrings. `waitDuration`, `hashCodeText`, and `toStringValue` are not forbidden.

## 5. Why Is `equals` Allowed While `hashCode` Is Forbidden?

`Object` has `equals(Object)` taking one parameter, whereas the accessor for a component named `equals` has the form `equals()` with no parameters. The two signatures differ, so both can coexist.

```java
record ComparisonLabel(String equals, String hashCodeText) {}

ComparisonLabel label = new ComparisonLabel("same", "computed");
System.out.println(label.equals()); // component accessor
System.out.println(label.hashCode()); // record's hashCode()
System.out.println(label.equals(new ComparisonLabel("same", "computed")));
```

In this example:

- `label.equals()` returns the `String` component value.
- `label.hashCode()` is still the record's hash code method.
- `label.equals(other)` is still the object comparison method taking one argument.

Conversely, an accessor for a `hashCode` component would have the exact signature `hashCode()` provided by the record. Similarly, `toString` is forbidden because its accessor would conflict with `toString()`.

Do not overgeneralize the list: `equals`, `getName`, `hashCodeText`, and `toStringValue` are not among the eight forbidden names.

## 6. Similar Names Remain Valid

| Component | Accessor |
| --- | --- |
| `getClassName` | `getClassName()` |
| `hashCodeText` | `hashCodeText()` |
| `toStringValue` | `toStringValue()` |
| `waitDuration` | `waitDuration()` |
| `notifyAdmin` | `notifyAdmin()` |
| `finalizeAt` | `finalizeAt()` |
| `cloneCount` | `cloneCount()` |
| `equals` | `equals()` |

Java is case-sensitive, so `HashCode` is not the same identifier as `hashCode`. Nevertheless, follow `lowerCamelCase` and choose names matching the data's meaning. For example, `checksum`, `digest`, or `hashValue` is usually clearer than `HashCode`.

## 7. Modern Note on `finalize`

`finalize` remains in the JLS list of forbidden component names. However, `Object.finalize()` has been deprecated for removal; do not use finalization to release resources in new code.

For files, sockets, or connections, use `AutoCloseable` and `try-with-resources`. If you need to store the completion timestamp of a task, choose names like `finalizedAt`, `completedAt`, or `closedAt`, not the exact component name `finalize`.

## 8. Component Names Are an API Contract

Given the declaration:

```java
public record Customer(String name) {}
```

renaming component `name` to `fullName` changes the accessor from `name()` to `fullName()` and changes the canonical constructor parameter name. Code calling `customer.name()` will no longer compile.

When a record is used in a public API or as a DTO across layers:

- Choose names that express business meaning.
- Use `lowerCamelCase` consistently.
- Avoid overly generic names when a more specific name exists.
- Do not assume default accessors have a `get` prefix.
- Treat renaming a component as an API change; check the impact on callers, reflection, serializers, and frameworks.

Record `Person(String name)` provides `name()`, not `getName()` automatically. If a library requires JavaBean conventions, check that library's record support.

## 9. Inspecting Components via Reflection

Reflection lets you read a record's component names after compilation. This API is useful when building documentation tools or inspecting type structure at runtime.

```java
import java.lang.reflect.RecordComponent;

record Customer(String id, String displayName, int points) {}

public class InspectRecord {
    public static void main(String[] args) {
        Class<?> type = Customer.class;
        if (type.isRecord()) {
            for (RecordComponent component : type.getRecordComponents()) {
                System.out.println(component.getName());
                System.out.println(component.getType().getTypeName());
                System.out.println(component.getAccessor().getName());
            }
        }
    }
}
```

`Class.isRecord()` identifies record classes. `Class.getRecordComponents()` returns component metadata in header order; each `RecordComponent` lets you read its name, type, and accessor. Reflection observes the compiled structure and does not bypass compiler naming rules.

## 10. Comprehensive Example

```java
import java.lang.reflect.RecordComponent;

public class Demo {
    record ApiOperation(
        String operationId,
        String displayName,
        String checksum,
        long waitDurationMillis,
        String completionTime
    ) {}

    public static void main(String[] args) {
        ApiOperation operation = new ApiOperation(
            "OP-100", "Create customer", "sha256:abc123", 500,
            "2026-11-27T10:30:00Z"
        );

        System.out.println(operation.operationId());
        System.out.println(operation.displayName());
        System.out.println(operation.checksum());
        System.out.println(operation.waitDurationMillis());
        System.out.println(operation.completionTime());

        for (RecordComponent component : ApiOperation.class.getRecordComponents()) {
            System.out.println(
                component.getName() + " -> " + component.getAccessor().getName()
            );
        }
    }
}
```

Compile with JDK 16 or later:

```bash
javac --release 16 Demo.java
java Demo
```

All component names are valid and express business data, avoiding all eight forbidden names.

## 11. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Component named `toString` | Conflicts with record's `toString()` method. | Use `description` or `displayText`. |
| Component named `hashCode` | Conflicts with `hashCode()`. | Use `checksum` or `digest`. |
| Component named `getClass` | Conflicts with `Object`'s `final` method. | Use `className` or `runtimeTypeName`. |
| Two components with the same name | Header requires unique identifiers. | Give them distinct names according to meaning. |
| Thinking `equals` is forbidden | Confusing `equals()` with `equals(Object)`. | Distinguish parameter counts and signatures. |
| Relying on `finalize()` to release resources | Finalization is deprecated for removal. | Use `AutoCloseable` and `try-with-resources`. |
| Renaming components arbitrarily | Accessor and constructor APIs change. | Manage renames as API changes. |

## 12. Practice Exercises

1. Declare `record Product(String sku, String description, int quantity)` and list the generated accessors.
2. Explain why `record Result(String equals)` is valid whereas `record Result(String hashCode)` is invalid.
3. Categorize the eight forbidden names by conflict cause: methods provided by records, `final` methods of `Object`, and inherited methods that can conflict.
4. Rename `value1`, `value2`, `data` into meaningful component names for an order model.
5. Use `Class.getRecordComponents()` to print component names and types.
6. Explain why renaming `name` to `fullName` causes code calling the old accessor to stop compiling.

## Key Takeaways

Component names are part of a record's API because Java generates a parameterless accessor with the same name for each component. Names must be valid identifiers, unique within the same header, and cannot be one of the eight names `clone`, `finalize`, `getClass`, `hashCode`, `notify`, `notifyAll`, `toString`, `wait`. `equals` is allowed because the `equals()` accessor has a different signature from `Object.equals(Object)`. Similar names like `hashCodeText` and `waitDuration` remain valid, though meaningful business names in `lowerCamelCase` should be preferred. These are stable language rules for Java records, not mere style warnings.

**Official references:**

- [Java Language Specification – Record Classes, Section 8.10.1](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10.1)
- [Java Language Specification Java SE 16 – Record Classes](https://docs.oracle.com/javase/specs/jls/se16/jls16.pdf)
- [Java API – java.lang.Object](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [Java API – java.lang.reflect.RecordComponent](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/RecordComponent.html)
