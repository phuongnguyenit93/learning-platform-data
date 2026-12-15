# Static Members in Inner Classes and the Ability to Declare Nested Records

## 1. An Important Change Since Java 16

An inner class is a class nested inside another class and not declared `static`. Starting in Java 16, inner classes are allowed to declare `static` members, including static fields, static methods, static initializers, and member types.

This change was introduced alongside finalizing records in JEP 395. It is especially useful because a member record is **implicitly static**. Since Java 16, you can declare a record inside an inner class:

~~~java
class Outer {
    class Inner {
        record Snapshot(String value) {}
    }
}
~~~

`Snapshot` is a member record of `Inner`, not tied to a specific `Inner` or `Outer` instance. You can create it via the nested type name:

~~~java
Outer.Inner.Snapshot snapshot =
    new Outer.Inner.Snapshot("Java 16");
~~~

You do not need to create `Outer` or `Inner` before creating `Snapshot`.

Key distinction: this change allows inner classes to have static members; it **does not turn the inner class itself into a static class**. An `Inner` object still requires an enclosing instance of `Outer`, whereas the nested record `Snapshot` does not.

Lesson objectives:

- Understand inner classes and static member types.
- Recognize the static members allowed in inner classes since Java 16.
- Declare nested records inside inner classes.
- Instantiate nested records without an enclosing instance.
- Distinguish static context from instance context.
- Understand restrictions on accessing outer instance members and type parameters.
- Apply nested records to organize related data types.

## 2. Inner Classes Are Still Non-Static Classes

Consider a regular nested class:

~~~java
class Outer {
    private final String outerId;

    Outer(String outerId) {
        this.outerId = outerId;
    }

    class Inner {
        String describe() {
            return "Outer id: " + Outer.this.outerId;
        }
    }
}
~~~

`Inner` is not declared `static`, so each `Inner` object is tied to an `Outer` object. To create `Inner`, an enclosing instance is required:

~~~java
Outer outer = new Outer("OUT-01");
Outer.Inner inner = outer.new Inner();

System.out.println(inner.describe());
~~~

`Inner` can directly access `Outer`'s instance state through the enclosing instance, such as `Outer.this.outerId`.

Java 16 did not change this relationship. `Inner` remains an inner class and still requires an `Outer` object when instantiating it.

## 3. Since Java 16, Inner Classes Can Declare Static Members

Since Java 16, inner classes can declare valid static members. Example:

~~~java
class Outer {
    class Inner {
        static final String KIND = "inner";
        static int createdCount;

        static String describeKind() {
            return KIND;
        }

        static {
            createdCount = 0;
        }
    }
}
~~~

The members above belong to the `Inner` type, not to a specific `Inner` instance:

- `KIND` is a static field.
- `createdCount` is a mutable static field.
- `describeKind()` is a static method.
- `static { ... }` is a static initializer.

Static members can be accessed through the type name:

~~~java
String kind = Outer.Inner.describeKind();
int count = Outer.Inner.createdCount;
~~~

You do not need to create `Outer` or `Inner` to access these static members.

### Do Not Confuse Static Members with Making `Inner` Static

The following still requires an `Outer` instance:

~~~java
Outer outer = new Outer("OUT-01");
Outer.Inner inner = outer.new Inner();
~~~

Meanwhile, accessing static members requires no object:

~~~java
String kind = Outer.Inner.KIND;
~~~

Both rules coexist: `Inner` remains an inner class, yet it can own static members itself.

### Static Fields Are Not Limited to Compile-Time Constants

An inner class can declare static fields that are not constant variables:

~~~java
class Outer {
    class Inner {
        static int instanceCount = 0;
    }
}
~~~

`instanceCount` is class-level shared state. If multiple threads update this field concurrently, appropriate synchronization is needed. Just because Java permits the declaration does not mean all mutable static state is good design.

## 4. Nested Records Inside Inner Classes

A record declaration is a member type, and member records are implicitly `static`. Because Java 16 allows inner classes to declare static member types, nested records can appear inside inner classes:

~~~java
class Outer {
    class Inner {
        record Snapshot(String id, int version) {}
    }
}
~~~

`Snapshot` has the following characteristics:

- Is a member record of `Inner`.
- Is implicitly static, without needing the `static` modifier.
- Holds no hidden reference to an `Inner` object.
- Holds no hidden reference to an `Outer` object.
- Can be created independently via the name `Outer.Inner.Snapshot`.

Example:

~~~java
Outer.Inner.Snapshot snapshot =
    new Outer.Inner.Snapshot("DOC-01", 3);

System.out.println(snapshot.id());
System.out.println(snapshot.version());
~~~

Do not use the inner-class instantiation syntax `outer.new Inner()` for the record:

~~~java
Outer outer = new Outer("OUT-01");

// Invalid: Snapshot is a static member type.
// Outer.Inner.Snapshot snapshot = outer.new Inner().new Snapshot("DOC-01", 3);
~~~

The syntax for creating `Snapshot` is `new Outer.Inner.Snapshot(...)`, requiring no `Inner` object.

## 5. Nested Records Cannot Directly Access Outer Instances

Because `Snapshot` is a static member type, it has no enclosing instance. Therefore, it cannot use `Inner.this` or `Outer.this` to read instance fields:

~~~java
class Outer {
    private final String outerId = "OUT-01";

    class Inner {
        private int revision = 3;

        record Snapshot(String id) {
            String label() {
                // Invalid: record has no Inner.this or Outer.this.
                // return Outer.this.outerId + ":" + Inner.this.revision + ":" + id;
                return id;
            }
        }
    }
}
~~~

Even when a nested record is declared inside an inner class, it does not automatically inherit `Inner`'s enclosing instance.

### Pass Needed Data as Components

If the record needs to store values taken from outer objects, pass those values explicitly:

~~~java
class Outer {
    private final String outerId;

    Outer(String outerId) {
        this.outerId = outerId;
    }

    class Inner {
        private final int revision;

        Inner(int revision) {
            this.revision = revision;
        }

        record Snapshot(String outerId, int revision, String id) {}

        Snapshot createSnapshot(String id) {
            return new Snapshot(Outer.this.outerId, revision, id);
        }
    }
}
~~~

The `createSnapshot()` method belongs to the `Inner` instance, so it can read `Outer.this.outerId` and `revision`. It then passes those values to `Snapshot`'s constructor.

`Snapshot` itself holds only its three declared components. There is no implicit enclosing instance relationship.

### Passing the Outer Object Directly When Truly Needed

You can declare the outer object as a component:

~~~java
class Outer {
    private final String outerId;

    Outer(String outerId) {
        this.outerId = outerId;
    }

    class Inner {
        record Snapshot(Outer owner, String id) {
            String ownerId() {
                return owner.outerId;
            }
        }
    }
}
~~~

This is an explicit data reference. However, the record will hold the `Outer` object as a component; if `Outer` has mutable state or a long lifecycle, holding the reference can make the snapshot depend on that object. When only a few values are needed, passing those needed values as components is usually easier to understand and less coupled.

## 6. Nested Records Can Access Static Members of the Inner Class

A nested record cannot access instance fields of `Inner`, yet it can use static members of its declaring type:

~~~java
class Outer {
    class Inner {
        private static final String PREFIX = "SNAP-";

        record Snapshot(String id, int version) {
            String displayId() {
                return PREFIX + id + "-v" + version;
            }
        }
    }
}
~~~

Usage:

~~~java
Outer.Inner.Snapshot snapshot =
    new Outer.Inner.Snapshot("100", 2);

System.out.println(snapshot.displayId()); // SNAP-100-v2
~~~

`PREFIX` belongs to the `Inner` type, so the nested record can access it without an `Inner` instance.

This also applies to static members of the outer class:

~~~java
class Outer {
    private static final String GLOBAL_PREFIX = "APP-";

    class Inner {
        record Snapshot(String id) {
            String key() {
                return GLOBAL_PREFIX + id;
            }
        }
    }
}
~~~

A nested record can use static members that are accessible under Java visibility rules. It cannot use instance fields of `Outer` or `Inner` unless it receives that object via a component or parameter.

## 7. Static Context and Type Parameter Restrictions

Static members are not tied to a specific parameterization of an outer generic class. Because a nested record is a static member type, it cannot directly use type parameters of an outer class.

Invalid example:

~~~java
class Container<T> {
    class Inner {
        // Invalid: T belongs to Container<T>, while Snapshot is a static member type.
        // record Snapshot(T value) {}
    }
}
~~~

If the nested record needs a generic data type, declare its own type parameter:

~~~java
class Container<T> {
    class Inner {
        record Snapshot<U>(U value) {}
    }
}
~~~

`U` belongs to `Snapshot`, not a type parameter captured from `Container<T>`.

If it needs to carry a value whose type corresponds to `T`, declare an explicit type parameter on the record:

~~~java
class Container<T> {
    class Inner {
        record Snapshot<V, U>(V outerValue, U detail) {}
    }
}
~~~

When creating the record from a context where `T` is known, pass a value of type `T` to parameter `V`. The type relationship becomes explicit in the header instead of depending on an outer generic instance.

## 8. Combining Nested Records with Inner Instance Methods

An inner class still has instance methods accessing both its own state and the outer object. That method can create a nested record and pass the needed data into it:

~~~java
class OrderService {
    private final String serviceId;

    OrderService(String serviceId) {
        this.serviceId = serviceId;
    }

    class Processor {
        private final int attempt;

        Processor(int attempt) {
            this.attempt = attempt;
        }

        record ProcessingResult(
            String serviceId,
            int attempt,
            String status
        ) {}

        ProcessingResult complete() {
            return new ProcessingResult(
                OrderService.this.serviceId,
                attempt,
                "COMPLETED"
            );
        }
    }
}
~~~

Usage:

~~~java
OrderService service = new OrderService("ORDER-SVC");
OrderService.Processor processor = service.new Processor(2);

OrderService.Processor.ProcessingResult result =
    processor.complete();

System.out.println(result);
~~~

Here:

- `Processor` is an inner class, so it must be created via `service.new Processor(2)`.
- `ProcessingResult` is a nested record, so it can be created independently once its components are known.
- `complete()` has access to `OrderService.this.serviceId` and `attempt`, then passes the values into the record.
- `ProcessingResult` does not itself retain `OrderService` or `Processor`.

This is a way to combine stateful inner objects with result records having value semantics.

## 9. Complete Example: An Inner Class Managing Snapshots

The following example demonstrates static fields, static methods, and a nested record inside an inner class:

~~~java
public class Document {
    private final String documentId;

    public Document(String documentId) {
        this.documentId = documentId;
    }

    public class Editor {
        private final int revision;

        private static final String SNAPSHOT_PREFIX = "DOC-SNAPSHOT";
        private static int snapshotsCreated;

        public Editor(int revision) {
            this.revision = revision;
        }

        public static String snapshotPrefix() {
            return SNAPSHOT_PREFIX;
        }

        public static int snapshotsCreated() {
            return snapshotsCreated;
        }

        record Snapshot(String documentId, int revision, String prefix) {
            String label() {
                return prefix + ":" + documentId + ":v" + revision;
            }
        }

        public Snapshot snapshot() {
            snapshotsCreated++;
            return new Snapshot(
                Document.this.documentId,
                revision,
                SNAPSHOT_PREFIX
            );
        }
    }

    public static void main(String[] args) {
        Document document = new Document("D-100");
        Document.Editor editor = document.new Editor(4);

        Document.Editor.Snapshot fromEditor = editor.snapshot();

        // Snapshot can be created without creating a Document or Editor instance.
        Document.Editor.Snapshot independent =
            new Document.Editor.Snapshot("D-200", 1, "MANUAL");

        System.out.println(fromEditor.label());
        System.out.println(independent.label());
        System.out.println(Document.Editor.snapshotPrefix());
        System.out.println(Document.Editor.snapshotsCreated());
    }
}
~~~

Compile with JDK 16 or later:

~~~bash
javac --release 16 Document.java
java Document
~~~

Points to observe:

1. `Editor` remains an inner class and needs `document.new Editor(4)` to create an instance.
2. `Editor` has static fields and static methods starting in Java 16.
3. `Snapshot` is an implicitly static member record inside `Editor`.
4. `Snapshot` does not access `Document.this` or `Editor.this`.
5. `Editor`'s `snapshot()` method reads the outer instance and passes values into components.
6. `Snapshot` can be created independently via `new Document.Editor.Snapshot(...)`.
7. `snapshotsCreated` is shared static state, not per-editor state.

## 10. Distinguishing Member Kinds and Instances

| Member | Has Enclosing Instance? | How to Create / Access |
| --- | --- | --- |
| Inner class `Outer.Inner` | Yes | `outer.new Inner()` |
| Static member of inner class | Not tied to a specific instance | `Outer.Inner.member` |
| Nested record in inner class | No; member record is implicitly static | `new Outer.Inner.Snapshot(...)` |
| Instance method of inner class | Runs on an `Inner` object | `inner.method()` |
| Static method of inner class | Belongs to the `Inner` type | `Outer.Inner.method()` |
| Static field of inner class | Belongs to the `Inner` type | `Outer.Inner.FIELD` |

Remember that a nested record is a static member type. It does not turn all of `Inner` into a static class and does not change how `Inner` objects are instantiated.

## 11. Common Mistakes and Fixes

1. **Thinking inner classes are still forbidden from declaring static members:** since Java 16, inner classes are allowed to declare static members under JEP 395.
2. **Thinking nested records require an outer instance:** member records are implicitly static; create via `Outer.Inner.Snapshot`.
3. **Using `outer.new Snapshot(...)`:** wrong because a nested record is not an inner class; use `new Outer.Inner.Snapshot(...)`.
4. **Thinking the inner class itself becomes static:** only members declared static are static; `Inner` still needs an `Outer` instance.
5. **Accessing `Outer.this` inside a nested record:** records have no enclosing instance; pass data as components or parameters.
6. **Using an outer generic class's type parameter in a nested record:** a nested record is a static member type; declare its own type parameter.
7. **Assuming static fields in inner classes are always compile-time constants:** since Java 16, other static fields are also allowed; distinguish constant variables from mutable static state.
8. **Using uncontrolled mutable static state:** static fields are shared across instances and may need synchronization when accessed by multiple threads.
9. **Confusing a nested record with a component of the outer record:** declaring a nested type does not store an object; only components in the header create instance state.

## 12. Practice Exercises

1. Declare `class Library` with inner class `Catalog`. Place nested record `Book(String isbn, String title)` inside `Catalog` and create `Library.Catalog.Book` without creating `Library` or `Catalog`.
2. Declare a static field and static method inside an inner class as of Java 16. Call them through the type name and explain why no instance is required.
3. Create a nested record inside an inner class with an instance method. Try accessing `Outer.this` and explain the error.
4. Write an inner class instance method that reads data from the outer object and passes those values into a nested record.
5. Declare a generic outer class with an inner class containing a nested record. Explain why the nested record must declare its own type parameter.
6. Create a nested record inside an inner class and an `Inner` instance. Compare how the two objects are created.
7. Use a nested record as a snapshot of an inner object's state. Identify which components should be copied into the snapshot.
8. Explain why Java 16 allows static members in inner classes yet inner classes still do not become static nested classes.

## Key Takeaways

Since Java 16, inner classes are permitted to declare static fields, static methods, static initializers, and member types. This allows declaring nested records inside inner classes, because member records are implicitly static. Nested records hold no enclosing instance, cannot use `Outer.this` or `Inner.this`, and cannot directly access instance fields of outer objects. To create a snapshot from outer object data, read the data in an instance method of the inner class and pass it into components. Nested records can use static members of enclosing types and must declare their own type parameters instead of using an outer generic class's type parameters. Most importantly, the Java 16 change does not turn inner classes into static classes: instantiating `Inner` still requires an outer instance, whereas instantiating a nested record does not. This is a stable language capability finalized in Java 16 and continuing to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Inner Classes and Static Members, Section 8.1.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.1.3)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification – Static Contexts, Sections 8.1.3 and 8.4.3.2](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html)
