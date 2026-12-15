# Receiver Parameters and Receiver Metadata in Java

## 1. What Is a Receiver Parameter?

Since Java 8, the Java language allows writing a **receiver parameter** in an **instance method** or in the constructor of a non-static **inner member class**. This is a syntactic mechanism to **explicitly specify the type of the object receiving the call (the receiver)**, primarily to allow **type annotations** to attach to that type.

Example in an instance method:

```java
class MessageService {
    String format(MessageService this, String text) {
        return text.trim();
    }
}
```

`MessageService this` inside the parentheses is the receiver parameter. It represents **the `MessageService` instance itself** receiving the `format` call. When invoked:

```java
MessageService service = new MessageService();
String output = service.format(" Java "); // "Java"
```

The caller **passes only one argument** `" Java "`; no extra `MessageService` is passed in the argument list. A receiver parameter is not an ordinary parameter variable. It **does not change the method signature**, does not create a new overload, does not replace the `this` keyword, and does not add a source argument at the call site. Nor does it create an injection or dependency-passing mechanism.

In the example above, because the receiver parameter has no annotation, writing it normally offers no practical benefit. Its main value appears when we attach an **annotation with `@Target(ElementType.TYPE_USE)`** to the receiver type:

```java
void process(@ReceiverLabel("service") MessageService this, String text) {
    // The method body still uses 'this' normally.
}
```

`@ReceiverLabel` in this example is an application-defined annotation, **not a built-in JDK annotation**. A later section declares it in full and shows how to inspect it with the Reflection API.

**Key takeaway:** source code can describe metadata for the receiver, while Java's instance method invocation behavior continues to follow normal rules.

## 2. How Does a Receiver Differ from a Regular Formal Parameter?

Consider the syntax:

```java
void execute(@ReceiverLabel("current") Worker this, String task, int retries) {
    // ...
}
```

Here `Worker this` is the receiver parameter; `String task` and `int retries` are the **formal parameters** of the method. To call `execute`, the caller writes `worker.execute("build", 2)`, not `worker.execute(worker, "build", 2)`.

| Property | Receiver parameter | Formal parameter |
| --- | --- | --- |
| Role | Represents the `this` object receiving the call or the enclosing instance in an inner constructor | Receives argument values from the caller |
| Typical syntax | `Worker this`, `Outer Outer.this` | `String task`, `int retries` |
| Position | Stands **first** in the declaration list if present | Follows the receiver parameter, or starts the list if no receiver is present |
| Can act as a reassignable local variable? | **No**; not a variable declaration | Is a parameter variable; has its own assignment rules |
| Increases arity at call site? | **No** | **Yes** |
| Counted in `Method.getParameterCount()`? | **No** | **Yes** |
| Supports type annotations? | Yes, with annotations usable at `TYPE_USE` | Can carry annotations matching their `@Target` |
| Typical purpose | Metadata for the receiver type and analysis tools | Passing data into computation |

Several additional details still matter:

- A receiver parameter can only appear in positions permitted by the Java Language Specification.
- If a receiver parameter is present, it must appear **before** all remaining formal parameters.
- A receiver parameter cannot have `final` like a formal parameter, does not declare a new variable named `this`, and does not allow arbitrary names such as `receiver`.
- `this` inside the instance method body remains the expression referencing the current object; writing `Worker this` in the header does not create another `this` object.

### 2.1. A receiver parameter is not an explicit `this` passed at every call

At the JVM abstraction level, an instance method has a receiving object. However, writing a receiver parameter in source code **does not turn the receiver into a separate formal parameter** in the Java signature and does not force callers to pass an extra argument.

An ordinary call:

```java
service.format("  hi  ");
```

has the same form as a call when the method is written without a receiver parameter:

```java
String format(String text) {
    return text.trim();
}
```

The meaningful difference here is the **position for a type annotation** and its corresponding metadata, not how data is passed.

## 3. Valid Syntax in Instance Methods

In an instance method of class `Document`, the receiver type must be the class/interface where the method is declared, and the receiver name must be `this`:

```java
class Document {
    void save(Document this, String path) {
        System.out.println(path);
    }
}
```

This is a valid illustrative snippet. You can attach an annotation to the type:

```java
class Document {
    void save(@ReceiverLabel("doc") Document this, String path) {
        System.out.println(path);
    }
}
```

`@ReceiverLabel` must be declared as in Section 5. For interface instance methods, the receiver must also have the type of the interface declaring the method. Illustrative example:

```java
interface Identifiable {
    String id();

    default String describe(Identifiable this) {
        return "id=" + id();
    }
}
```

`describe` is a default instance method, so the receiver parameter position is valid. Even with `Identifiable this`, callers still invoke `obj.describe()` **with no arguments**.

### 3.1. The receiver parameter must come first

Intentionally invalid example:

```java
class Worker {
    // DOES NOT COMPILE: receiver parameter is not first.
    // void run(String task, Worker this) {}
}
```

Valid syntax:

```java
class Worker {
    void run(Worker this, String task) {}
}
```

### 3.2. Receiver name and type cannot be arbitrary

In class `Worker`, the following declarations are wrong:

```java
class Worker {
    // DOES NOT COMPILE: name must be this.
    // void a(Worker receiver) {} // This is actually a normal formal parameter.

    // DOES NOT COMPILE if written as a receiver:
    // void b(Object this) {}

    // DOES NOT COMPILE:
    // void c(Worker worker.this) {}
}
```

Clarifying the first line: `void a(Worker receiver) {}` **is actually a valid method** accepting a normal parameter named `receiver`. It is **not a receiver parameter**, and must be called with a `Worker` argument. Therefore, if a programmer wants a receiver parameter, they must write `Worker this`, and cannot rename it to `Worker receiver`. The forms `Object this` and `Worker worker.this` are invalid receiver parameter forms in this context.

### 3.3. Instance methods in generic classes

If a class has type parameters, the receiver must accurately describe the class type in the appropriate context. Example:

```java
class Holder<T> {
    T get(Holder<T> this, T value) {
        return value;
    }
}
```

This snippet illustrates that a receiver can use the parameterized type of its own class. It does not permit assigning an arbitrary receiver type, such as changing `Holder<T> this` to an unrelated class. For complex generic code, prefer minimal syntax and rely on the compiler/JLS to verify correctness.

## 4. Inner-Class Constructors: The Receiver Is the Enclosing Instance

A receiver parameter in a constructor **differs from the receiver of an instance method**. For the constructor of a **non-static inner member class**, the receiver parameter represents the **immediately enclosing instance** of the inner class object being constructed.

Example:

```java
class Outer {
    class Inner {
        Inner(Outer Outer.this, String name) {
            System.out.println(name);
        }
    }
}
```

This is valid syntax. `Outer Outer.this` does **not** mean an `Inner` object is being passed into the constructor. It describes the enclosing `Outer` attached to the `Inner` instance.

Callers instantiate the object using normal syntax:

```java
Outer outer = new Outer();
Outer.Inner inner = outer.new Inner("A");
```

In source code, the caller still provides only the argument `"A"` for the formal parameter `String name`. Do not write `outer.new Inner(outer, "A")` to "pass an extra receiver".

### 4.1. Why does the name `Outer.this` matter?

In a non-static inner class, Java has the concept of an enclosing instance and qualified `Outer.this`. A constructor's receiver parameter uses:

```text
Outer Outer.this
^^^^^ ^^^^^^^^^^
type  receiver name: simple name of the enclosing class + .this
```

The JLS rules for inner-class constructors require:

- The receiver type is the immediately enclosing type containing the inner class declaration.
- The receiver name uses the **simple name of the enclosing type** followed by `.this`.
- It appears first in the list if the constructor also has formal parameters.
- It is valid only on inner-class constructors in permitted contexts (not on every Java constructor).

In multi-level nested structures, writing the type may require an appropriate qualified type name; do not assume the receiver is always the outermost class.

### 4.2. Invalid on constructors of top-level or static nested classes

An ordinary top-level class has no enclosing instance, so you cannot add `ClassName this` to its constructor as a receiver:

```java
class TopLevel {
    // DOES NOT COMPILE if uncommented:
    // TopLevel(TopLevel this) {}
}
```

Similarly, a constructor of a `static nested class` has no immediately enclosing instance in that sense; do not write `Outer Outer.this`. According to the Reflection API documentation, constructors of top-level, static member, local, or anonymous classes have no receiver type available for `getAnnotatedReceiverType()`.

**Do not confuse** the possibility of an inner-class constructor having a synthetic/mandated parameter in bytecode with a receiver parameter in source syntax. They are two different concepts: a receiver parameter is a syntactic position for type annotations, whereas compiling the enclosing instance into an execution parameter reflects how the compiler represents inner classes.

## 5. Declaring a Type Annotation to Attach to the Receiver

To attach an annotation to the *type use* of a receiver, declare the annotation with `ElementType.TYPE_USE`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface ReceiverLabel {
    String value();
}
```

Explanation of each annotation:

- `@Target(ElementType.TYPE_USE)` allows `@ReceiverLabel` to appear in type-use positions, including receiver types.
- `@Retention(RetentionPolicy.RUNTIME)` requests that metadata remain available to the Reflection API at runtime.
- `String value()` is an application-defined label value; when writing `@ReceiverLabel("service")`, the string `"service"` is the `value` annotation element.
- The annotation itself **does not automatically enforce business logic**. If you want semantics like "non-null receiver", "thread-safe receiver", or "lock held", you need an analysis tool, annotation processor, or appropriate verification policy.

In the standalone program in Section 10, the annotation is declared as a nested annotation to avoid creating multiple files.

### 5.1. `TYPE_USE` is not the same as `PARAMETER`

`@Target(ElementType.PARAMETER)` is for **declaration annotations on formal parameters**. A receiver parameter **is not a formal parameter**, so you cannot assume an annotation with only `PARAMETER` can attach to a receiver type.

Illustrative example (declarations must be placed in a valid context):

```java
@Target(ElementType.PARAMETER)
@interface ArgumentNote {
}

@Target(ElementType.TYPE_USE)
@interface ReceiverNote {
}

class Sample {
    void run(@ReceiverNote Sample this,
             @ArgumentNote String text) {}
}
```

Here `@ReceiverNote` applies to the **receiver's type**, whereas `@ArgumentNote` applies to the **declaration of parameter `text`**. Do not confuse them simply because both appear inside the method's parentheses.

An annotation can declare multiple `ElementType` values if it genuinely needs to appear in multiple kinds of positions, but design targets according to intent and read with the matching Reflection API.

### 5.2. Retention determines where metadata persists

| Retention | Metadata status | Readable via core reflection at runtime? |
| --- | --- | --- |
| `SOURCE` | Needed only in source; compiler does not store it as runtime metadata | No |
| `CLASS` | Stored in the class file under Java rules, but not required to be exposed via core reflection | No, for annotations read directly via ordinary Reflection APIs |
| `RUNTIME` | Readable via the Reflection API if the annotation is at a supported target and API | Yes |

If retention is not explicitly declared, the default is `CLASS`. Therefore, for a program using `getAnnotatedReceiverType().getAnnotation(...)` to work as expected, `@Retention(RetentionPolicy.RUNTIME)` is required.

An annotation attached to a receiver type is **metadata describing a type-use position**; it does not automatically trigger null checks or block method calls. A static analysis library may choose to interpret that metadata, but enforcement behavior does not come from core Java merely because the annotation appears in source.

## 6. Class-File Metadata for Receivers

The Java Virtual Machine Specification defines metadata structures for **type annotations**. With appropriate retention, the compiler can emit attributes:

- `RuntimeVisibleTypeAnnotations` for annotations available at runtime.
- `RuntimeInvisibleTypeAnnotations` for annotations stored in the class file but not exposed by ordinary reflection mechanisms.

In the `target_type` table of the JVM specification:

| `target_type` | Type annotation position |
| --- | --- |
| `0x14` | Return type of a method or type of a newly constructed object |
| **`0x15`** | **Receiver type of a method or constructor** |
| `0x16` | Type of a formal parameter of a method, constructor, or lambda |

Thus, a type annotation on a receiver is distinguished from an annotation on the type of a regular formal parameter. `0x15` indicates **metadata location**, not an opcode that changes how the method executes.

For receiver types, `target_info` uses the `empty_target` form per the JVMS. Specific bytecode details are advanced; usually you only need the Reflection API or a class-file reading library when developing analysis tools.

### 6.1. Inspecting metadata with `javap`

After compiling a file containing a type annotation on a receiver, you can run:

```bash
javap -v ReceiverMetadataDemo$Service
```

In shells that interpret the `$` character, wrap the nested class name in appropriate quotes, such as `'ReceiverMetadataDemo$Service'` in Unix shells, so the shell does not expand it as an environment variable. In Windows PowerShell, you can similarly use single quotes.

`javap -v` output is verbose and depends on the compiler/JDK version; do not write tests that depend strictly on the exact text formatting of this command. The goal is to inspect `RuntimeVisibleTypeAnnotations` or `RuntimeInvisibleTypeAnnotations` attributes and the corresponding receiver target.

## 7. Reflection: `Executable.getAnnotatedReceiverType()`

Since Java 8, `java.lang.reflect.Executable` provides the method:

```java
AnnotatedType getAnnotatedReceiverType()
```

`Method` and `Constructor` inherit this capability. It returns an `AnnotatedType` describing the **type use of the receiver**, or `null` when the executable is of a kind that **cannot have a receiver parameter** under the API rules.

How to query it:

```java
Method m = Service.class.getDeclaredMethod(
        "process", String.class);

AnnotatedType receiverType = m.getAnnotatedReceiverType();
ReceiverLabel label =
        receiverType.getAnnotation(ReceiverLabel.class);
```

This is an illustrative snippet requiring `Service` and `ReceiverLabel` to be defined, along with imports for `java.lang.reflect.Method` and `java.lang.reflect.AnnotatedType`. It is not a standalone file.

### 7.1. Three important states of receiver metadata

**Case A — instance method with an annotation on the receiver type:** `getAnnotatedReceiverType()` is typically a non-null `AnnotatedType`, and `getAnnotation(ReceiverLabel.class)` returns the annotation retained at `RUNTIME`.

**Case B — instance method with no receiver parameter or no annotation on the receiver type:** per the `Executable` documentation, the API still returns a **non-null `AnnotatedType`**, representing a receiver type with **no annotations**. Consequently, **you cannot use `getAnnotatedReceiverType() != null` as proof that source code explicitly wrote a receiver parameter**.

**Case C — static method or constructor of a top-level/static nested/local/anonymous class:** the API returns **`null`** because that executable kind cannot have a receiver parameter.

| Executable | `getAnnotatedReceiverType()` |
| --- | --- |
| Instance method with runtime receiver annotation | `AnnotatedType` containing the annotation when queried with the right target |
| Instance method without a declared receiver parameter | `AnnotatedType` with no annotations |
| Instance method with a receiver but no runtime annotation | `AnnotatedType` with no runtime annotations |
| Static method | `null` |
| Constructor of a non-static inner member class | `AnnotatedType` describing the enclosing receiver type; may have annotations |
| Constructor of a top-level or static nested class | `null` |

**Important warning:** `getAnnotatedReceiverType() == null` does **not** check whether the receiver object at call time is null. It is a metadata state of the **method/constructor declaration**.

### 7.2. Reading the annotation from the right place

`getAnnotations()` on `Method` reads **declaration annotations** of the method itself. Annotations on the *receiver type* have a separate location. Therefore:

```java
Method m = Service.class.getDeclaredMethod(
        "process", String.class);

ReceiverLabel receiverAnnotation =
        m.getAnnotatedReceiverType()
                .getAnnotation(ReceiverLabel.class);

// Not equivalent to:
ReceiverLabel methodAnnotation =
        m.getAnnotation(ReceiverLabel.class);
```

In this example `@ReceiverLabel` is declared `TYPE_USE` and attached to `Service this`, so querying `getAnnotatedReceiverType()` reflects the position to read. Do not call `m.getAnnotation(...)` and conclude the receiver annotation was lost.

Nor should you look for the receiver in `m.getParameterAnnotations()`: that method returns declaration annotations for **formal parameters**, not the receiver type-use.

### 7.3. `Method.getParameterCount()` does not add the receiver

Suppose the method is:

```java
String process(@ReceiverLabel("service") Service this,
               String input) {
    return input.trim();
}
```

When reflecting:

```java
Method m = Service.class.getDeclaredMethod(
        "process", String.class);

int count = m.getParameterCount(); // 1
```

There is only one formal parameter, `String input`, so `count == 1`. The receiver parameter is syntax metadata and **does not add a Java argument to the method**.

For constructors of inner member classes, reflection may expose an **enclosing-instance parameter** represented by the compiler. Do not use that difference to conclude that a source receiver parameter is a formal parameter; that is a separate compilation detail of inner classes.

## 8. Receiver Parameters and Common Syntax Mistakes

### 8.1. Receivers are not allowed in static methods

A `static` method does not receive a `this` instance like an instance method, so the following declaration is invalid:

```java
class Utility {
    // DOES NOT COMPILE:
    // static void process(Utility this, String input) {}
}
```

You also cannot write `this` inside a static method body. When a static method needs an object for computation, declare an ordinary formal parameter named something like `service`; do not pretend it is a receiver parameter.

### 8.2. Receivers are not allowed in top-level constructors

```java
class RecordHolder {
    // DOES NOT COMPILE:
    // RecordHolder(RecordHolder this) {}
}
```

A receiver parameter in a constructor is only for inner-class constructor cases permitted by the JLS, not "an alternative way to declare `this` for every constructor".

### 8.3. A receiver cannot be renamed

`this` in a receiver parameter is a mandatory keyword. `Service current` is merely an ordinary formal parameter and cannot represent the receiver if declared with the wrong intent.

### 8.4. The receiver type cannot be arbitrarily changed

In an instance method of `Service`, writing `Object this` is invalid because `Object` is not the method's declaring type under receiver parameter rules. For methods in an interface, the receiver type must be the interface where the method is declared.

### 8.5. A receiver cannot be placed after ordinary parameters

A receiver parameter must appear first in the list. If method `process` takes `String input`, place `Service this` before `String input`, never at the end.

### 8.6. A `PARAMETER` annotation does not replace `TYPE_USE`

If an annotation is only allowed at `ElementType.PARAMETER`, it is for **formal parameter declarations**, not receiver type-use positions. Verify the `@Target` properly.

### 8.7. Using `CLASS` retention while expecting reflection to see it

Metadata may have been written into the class file per retention, yet core reflection is not obligated to expose `CLASS`-retained annotations. If runtime querying is needed, choose `RetentionPolicy.RUNTIME`.

### 8.8. Confusing the concept with method references `TypeName::method`

When seeing `String::length`, a `String` object is supplied as the receiver per the functional interface contract when the callback is invoked. That is a **method reference**.

By contrast, `void work(Service this)` is a **receiver parameter declaration** in an instance method header. The two mechanisms are different even though both use the term "receiver". Do not infer that declaring a receiver parameter changes SAM signatures, lambda argument order, or overload resolution.

## 9. Practical Applications and Metadata Limits

Receiver annotations are useful when you want to describe **constraints on the receiving object** at the type-use level for an analysis tool or custom framework to understand:

- A static checking system wants to record expectations about the receiver's state or ownership.
- A nullness or thread-confinement analysis tool has its own type annotation conventions.
- A build/documentation tool needs to read type annotations to generate technical reports on method receivers.
- A bytecode or reflection tool needs to distinguish annotations on the receiver from annotations on formal parameters and return types.

For instance, an annotation named `@HoldingLock` might indicate that callers must hold a lock before calling a method. However, **the annotation name does not automatically create lock checking**. You need a specific tool or runtime interceptor that understands it to verify; do not conclude that the annotation makes the JVM synchronize automatically.

Proper design approach:

1. Determine what the metadata represents and who will read it.
2. Choose the appropriate `@Target(TYPE_USE)` and matching retention.
3. Attach the annotation to the proper receiver type in an instance method or inner-class constructor.
4. Write tests for the metadata using reflection (when `RUNTIME`) or a class-file reading tool.
5. Separate rules that are **described** from rules that are **enforced** by code or tooling.
6. Do not rely on the ordering or formatting of `javap` output to draw business conclusions.

### 9.1. Receiver parameters do not supply a "new object" to frameworks

A framework wanting to inject a service into a method usually uses constructor parameters, fields, or ordinary formal parameters, with an explicit dependency injection strategy. A receiver parameter does **not** represent an extra argument passed in by a framework. It only describes the existing `this` or immediately enclosing instance.

### 9.2. Receiver annotations do not automatically "propagate" across overrides

When a class overrides an instance method, each method declaration has its own metadata. Do not assume an annotation on the superclass/interface receiver type automatically appears in `getAnnotatedReceiverType()` on the overriding method in a subclass. To infer metadata relationships across overridden methods, tooling must inspect the hierarchy and specific inheritance/annotation policies.

`@Inherited` in `java.lang.annotation` applies to certain cases of annotations on **class declarations**, not as a general mechanism for receiver type-use annotations to propagate automatically.

## 10. Complete Java Program: Method and Inner-Class Receivers

The program below uses entirely valid APIs/syntax from **Java 8**, compiles on JDK 17+, and needs no libraries outside the JDK. It verifies:

1. An instance method with a receiver annotation retained at `RUNTIME`.
2. An ordinary instance method **without** a receiver annotation.
3. A static method having no available receiver type.
4. `Method.getParameterCount()` not counting the receiver parameter.
5. A constructor of a non-static inner member class having an annotation on the enclosing receiver.
6. A top-level constructor having no available receiver parameter.
7. `Method.getAnnotation(...)` not substituting for `getAnnotatedReceiverType().getAnnotation(...)`.

Create the file **`ReceiverMetadataDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

public class ReceiverMetadataDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface ReceiverLabel {
        String value();
    }

    static final class Service {

        String process(@ReceiverLabel("service-instance")
                       Service this, String input) {
            return "run:" + input.trim();
        }

        String plain() {
            return "plain";
        }

        static String helper() {
            return "static";
        }
    }

    final class Inner {
        private final String id;

        Inner(@ReceiverLabel("enclosing-instance")
              ReceiverMetadataDemo ReceiverMetadataDemo.this,
              String id) {
            this.id = id;
        }

        String id() {
            return id;
        }
    }

    public static void main(String[] args) throws Exception {
        Service service = new Service();
        System.out.println(service.process(" clean "));

        Method process = Service.class.getDeclaredMethod(
                "process", String.class);
        AnnotatedType processReceiver =
                process.getAnnotatedReceiverType();
        ReceiverLabel methodLabel =
                processReceiver.getAnnotation(ReceiverLabel.class);

        System.out.println("Method receiver annotation: "
                + methodLabel.value());
        System.out.println("Formal parameter count: "
                + process.getParameterCount());
        System.out.println("Method declaration annotation: "
                + (process.getAnnotation(ReceiverLabel.class) != null));

        Method plain = Service.class.getDeclaredMethod("plain");
        AnnotatedType plainReceiver =
                plain.getAnnotatedReceiverType();
        System.out.println("Plain receiver available: "
                + (plainReceiver != null));
        System.out.println("Plain receiver annotations: "
                + plainReceiver.getAnnotations().length);

        Method helper = Service.class.getDeclaredMethod("helper");
        System.out.println("Static receiver null: "
                + (helper.getAnnotatedReceiverType() == null));

        Constructor<?> innerConstructor =
                Inner.class.getDeclaredConstructors()[0];
        AnnotatedType enclosingReceiver =
                innerConstructor.getAnnotatedReceiverType();
        ReceiverLabel enclosingLabel =
                enclosingReceiver.getAnnotation(ReceiverLabel.class);
        System.out.println("Constructor receiver annotation: "
                + enclosingLabel.value());

        ReceiverMetadataDemo owner = new ReceiverMetadataDemo();
        Inner inner = owner.new Inner("M1");
        System.out.println("Inner id: " + inner.id());

        Constructor<ReceiverMetadataDemo> topLevelConstructor =
                ReceiverMetadataDemo.class.getDeclaredConstructor();
        System.out.println("Top-level receiver null: "
                + (topLevelConstructor.getAnnotatedReceiverType() == null));
    }
}
```

Compile and run:

```bash
javac ReceiverMetadataDemo.java
java ReceiverMetadataDemo
```

**Expected exact stdout:**

```text
run:clean
Method receiver annotation: service-instance
Formal parameter count: 1
Method declaration annotation: false
Plain receiver available: true
Plain receiver annotations: 0
Static receiver null: true
Constructor receiver annotation: enclosing-instance
Inner id: M1
Top-level receiver null: true
```

**Line-by-line explanation:**

1. `service.process(" clean ")` prints `run:clean`, because only the string is passed and the method trims the input string.
2. `process.getAnnotatedReceiverType()` retrieves the type-use annotation `@ReceiverLabel("service-instance")` from receiver `Service this`.
3. `getParameterCount()` equals 1: the method only has formal parameter `String input`, not counting the receiver.
4. `process.getAnnotation(ReceiverLabel.class)` returns null because the annotation is placed on the receiver type-use, not the method declaration.
5. Instance method `plain()` still has an `AnnotatedType` representing the receiver type, even without declaring a receiver parameter in source. The annotation array on that type has length 0.
6. Static method `helper()` has `getAnnotatedReceiverType() == null` because there is no receiver instance to represent.
7. Constructor `Inner` declares `ReceiverMetadataDemo ReceiverMetadataDemo.this` with the type annotation `"enclosing-instance"`. Reflection reads that metadata from the constructor's receiver type.
8. `owner.new Inner("M1")` still supplies only formal argument `String id` in source; `id()` returns `M1`.
9. The constructor of top-level class `ReceiverMetadataDemo` has no available receiver type, so reflection returns null.

The example intentionally avoids printing `getDeclaredConstructors()` or synthetic bytecode parameter ordering, as those details are unnecessary to demonstrate receiver parameters and could cause confusion. In class `Inner` only one constructor is declared, so indexing element `[0]` here is unambiguous.

### 10.1. Can the Reflection API be used on interfaces and superclasses?

Yes. For example, a `Method` retrieved from an interface or superclass still has `getAnnotatedReceiverType()` if it is an instance method. However, always confirm **which method declaration** is retrieved, since per-declaration metadata is not always "inherited" the way instance method dispatch is.

## 11. Practical Testing for Receiver Annotations

### 11.1. Testing retention and target

When creating an annotation used across multiple modules, write tests ensuring:

- The annotation type has `@Target(ElementType.TYPE_USE)`.
- If used via runtime reflection, the annotation has `@Retention(RUNTIME)`.
- Reflection queries the exact method/constructor to inspect.
- `AnnotatedType.getAnnotation(ReceiverLabel.class)` returns the expected value.
- The annotation is not mistakenly read at the method level or parameter level.

Do not test solely with `Method.getAnnotations().length` and draw conclusions about receiver metadata. That query belongs to a different kind of annotation.

### 11.2. Testing the unannotated case

`getAnnotatedReceiverType() != null` on an unannotated instance method is completely valid. To ask whether a receiver has `@ReceiverLabel`, use:

```java
AnnotatedType receiver = method.getAnnotatedReceiverType();
boolean hasLabel = receiver != null
        && receiver.isAnnotationPresent(ReceiverLabel.class);
```

This illustrative snippet assumes `method` and `ReceiverLabel` exist. For a static method, `receiver == null`; for an unannotated instance method, `receiver != null` yet `hasLabel == false`.

### 11.3. Testing inner-class constructors

When reflecting an inner-class constructor, do not conflate three things:

- **Enclosing-instance receiver type** (read via `getAnnotatedReceiverType()`).
- **Formal parameters** declared in source, such as `String id`.
- **Synthetic/mandated parameters** that the compiler may represent in bytecode to pass the enclosing instance.

Rely on the Reflection API and JLS for the kind of information you need, rather than trying to infer everything from the bytecode parameter count.

## 12. Common Mistakes and Fixes

| Mistake | What is wrong | Correct approach |
| --- | --- | --- |
| Thinking `Service this` is a mandatory argument to `service.run(...)` | A receiver parameter is not a formal parameter | Pass only formal arguments as usual |
| Declaring `void f(Service receiver)` and calling it a receiver parameter | That is a formal parameter named `receiver` | For a receiver parameter, you must write `Service this` |
| Writing a receiver parameter on a static method | Static methods have no receiver instance | Make it an instance method or use a formal parameter |
| Writing a receiver parameter on a top-level constructor | Outside the constructors permitted by the JLS | Use only on suitable non-static inner member class constructors |
| Writing `Inner this` in an inner constructor when intending the outer instance | Constructor receivers must represent the immediately enclosing type | Use `Outer Outer.this` |
| Placing the receiver after `String value` | Receiver parameters must come first | Move the receiver to the front |
| Using `@Target(PARAMETER)` instead of `TYPE_USE` | A receiver is not a formal parameter declaration | Allow the annotation on `TYPE_USE` |
| Using `@Retention(CLASS)` and expecting `getAnnotation` to find it | Core reflection does not return `CLASS`-retained annotations | Use `RUNTIME` if reading at runtime is needed |
| `Method.getAnnotation(Tag.class)` returns null and thinking metadata was lost | Receiver annotations live on the receiver type | Use `getAnnotatedReceiverType().getAnnotation(Tag.class)` |
| Seeing `getAnnotatedReceiverType() != null` and thinking source declared a receiver | Unannotated instance methods still have an empty `AnnotatedType` | Check the annotation on the `AnnotatedType` |
| Seeing `getAnnotatedReceiverType() == null` and thinking the runtime receiver is null | That is an executable classification, not the runtime object value at call time | Distinguish reflection metadata from runtime receivers |
| Thinking receiver annotations check null/locks automatically | Annotations do not enforce policies on their own | Use a checker/framework that understands the annotation |
| Confusing receiver parameters with method references `Type::method` | Two syntaxes serving two purposes | Distinguish declaration metadata from callback expressions |
| Expecting `@Inherited` to propagate receiver annotations to overrides | Not a general type-use annotation inheritance mechanism | Inspect each declaration per specific tooling and policies |

## 13. Project Application Checklist

1. **Do you actually need receiver metadata?** If no tool or code reads it, omit the receiver parameter to keep code clean.
2. **Is the method an instance method?** If static, do not use a receiver parameter.
3. **Does the constructor belong to an eligible non-static inner member class?** If top-level/static nested, do not use it.
4. **Are the receiver type and name compliant with the JLS?** In methods use the declaring type with `this`; in inner constructors use the enclosing type with `Outer.this`.
5. **Is the receiver first in the parameter list?** Do not place it after formal parameters.
6. **Is the annotation placed on a type use?** Verify `@Target(TYPE_USE)`.
7. **Does runtime tooling need the metadata?** If yes, use `@Retention(RUNTIME)`.
8. **Where are you reading the annotation from?** Receiver: `getAnnotatedReceiverType()`; formal parameter: `getAnnotatedParameterTypes()`/`getParameterAnnotations()` as intended; method declaration: `Method.getAnnotations()`.
9. **Did you distinguish unannotated from absent receiver type?** Unannotated instance methods can still have a non-null `AnnotatedType`.
10. **Tested on the project's target JDK/source level?** Receiver parameters/type annotations date from Java 8 and remain valid; no preview features or discontinued libraries are required.
11. **Does class-file tooling distinguish targets?** Receiver types use `target_type=0x15`, unlike formal parameters `0x16`.
12. **Have you clearly documented what the annotation does?** Metadata only carries information; enforcement requires a separate mechanism.

**Conclusion:** A receiver parameter (`TypeName this` in instance methods, `Outer Outer.this` in non-static inner member class constructors) is a **syntactic position for metadata about the receiver type**. It creates no new variable, does not increase the formal parameter count, and does not change how methods are called. When an annotation is `TYPE_USE` with `RUNTIME` retention, you can query it via `Executable.getAnnotatedReceiverType()`. This is part of the type annotation system introduced in Java 8 and continues to be valuable for building modern Java analysis tools.

## Standard References

- Java Language Specification, **`8.4 Method Declarations / receiver parameter**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4
- Java Language Specification, **`8.4.1 Formal Parameters**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1
- Java Language Specification, **`8.8 Constructor Declarations**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8
- Java SE API, **`Executable.getAnnotatedReceiverType()`**: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Executable.html
- Java SE API, **`java.lang.annotation.ElementType.TYPE_USE`**: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/annotation/ElementType.html
- Java Virtual Machine Specification, **`4.7.20 Type Annotations`**: https://docs.oracle.com/javase/specs/jvms/se22/html/jvms-4.html#jvms-4.7.20