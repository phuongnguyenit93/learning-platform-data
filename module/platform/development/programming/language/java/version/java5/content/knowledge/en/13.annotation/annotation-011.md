# @Override and Verifying Method Overriding

## 1. Why declare overriding intent explicitly?

When a subclass wants to change the behavior of an inherited method, or when a class implements a method required by an interface, **having the same method name is not enough to guarantee the new method actually overrides (*override*)**. Just getting one parameter type wrong, mistyping the name, or changing the contract in the parent class can cause a programmer to accidentally create a different method (*overload*) while the program still compiles in some situations.

The `@Override` annotation instructs the Java compiler to verify: **the marked method must actually override or implement a method of a supertype according to language rules**. If not satisfied, an error appears at compile time rather than surfacing only when running the application.

This is an important part of module `JAVA_VERSION_JAVA5`: annotations and `@Override` were introduced in Java 5; using `@Override` remains standard practice in modern Java, from object-oriented design to Collections interfaces, `Executor`, callbacks, and applications using class hierarchies.

After this lesson, you can:

- Write `@Override` for methods from superclasses, abstract classes, and interfaces.
- Distinguish **override**, **overload**, and **hiding** to understand when the compiler accepts the annotation.
- Analyze errors caused by differing parameter types, parameter counts, return types, access modifiers, or `static`/`private`/`final` declarations.
- Use `@Override` to prevent bugs during API changes and when implementing critical contracts like `equals(Object)` and `hashCode()`.
- Understand the limit of compile-time checking: the annotation verifies the overriding relationship, not the full business semantics of the method.

## 2. An example: wrong signature while thinking you overrode

Consider a contract for handling a message:

~~~java
class MessageHandler {
    public void handle(Object message) {
        System.out.println("Base handler: " + message);
    }
}

class TextHandler extends MessageHandler {
    // Lập trình viên muốn override, nhưng thực tế đây là overload:
    public void handle(String message) {
        System.out.println("Text handler: " + message);
    }
}
~~~

Both methods are named `handle`, yet the parameter types differ: `handle(Object)` and `handle(String)`. This creates an **overload** in the subclass rather than replacing the inherited `handle(Object)` method.

~~~java
public final class DispatchDemo {
    public static void main(String[] args) {
        MessageHandler handler = new TextHandler();
        handler.handle("hello"); // Base handler: hello
    }
}
~~~

Because the variable `handler` has declared type `MessageHandler`, the compiler selects the `handle(Object)` signature from the methods available on this type. At runtime, Java looks up the overriding version matching signature `handle(Object)` in the actual object, yet `TextHandler` does not override that signature. Consequently the superclass version runs; `handle(String)` is not automatically re-selected based on the runtime object type.

Add `@Override` to the method intended as a replacement:

~~~java
class TextHandler extends MessageHandler {
    @Override
    public void handle(String message) {
        System.out.println("Text handler: " + message);
    }
}
~~~

At this point **the compiler reports an error**, because `handle(String)` does not override `handle(Object)`. The fix is to use the exact signature from the superclass:

~~~java
class TextHandler extends MessageHandler {
    @Override
    public void handle(Object message) {
        System.out.println("Text handler: " + message);
    }
}
~~~

Now `new TextHandler()` genuinely has an override of `handle(Object)`, and calls through a `MessageHandler`-typed variable will dispatch to the subclass's method.

**Key point:** `@Override` does not create an overriding relationship. That relationship is determined by Java's rules; the annotation merely tells the compiler to **verify the declared intent**.

## 3. What is the `@Override` annotation?

`@Override` is a standard annotation in package `java.lang`, so no explicit `import` is needed:

~~~java
class Parent {
    public String display() {
        return "parent";
    }
}

class Child extends Parent {
    @Override
    public String display() {
        return "child";
    }
}
~~~

In modern Java, `@Override` has these characteristics:

| Property | Meaning |
| --- | --- |
| Application location | On a **method** declaration, not on fields, constructors, or classes |
| Verification time | The compiler verifies the override/implement relationship |
| Annotation lifetime | Has `RetentionPolicy.SOURCE`: not runtime metadata to query via reflection |
| Impact on logic | Does not alter dynamic dispatch, visibility, overload selection, or performance |
| Value provided | Turns "I intend to override this method" into an enforced compile-time condition |

Typical syntax places the annotation immediately before the method:

~~~java
@Override
public String toString() {
    return "some-value";
}
~~~

In maintainable Java source code, use `@Override` consistently on every method that actually overrides/implements, rather than adding it only when bugs happen. It is a clear indicator for both the compiler and code readers.

## 4. Overriding methods from a superclass

True overriding occurs when a subclass defines an **instance method** satisfying signature relationships and language constraints relative to a method in a superclass. Points to remember:

- The name and parameter type list must form a matching signature relationship; changing only **parameter names** does not affect the signature.
- The return type must be compatible with override rules; for reference types, Java supports **covariant return types**.
- Access privileges cannot be narrowed. For instance, a `public` method in a superclass cannot become `protected` in a subclass.
- An overriding method cannot add a new/broader checked exception beyond what the superclass method allows.
- `static` methods follow hiding rules; `private` methods are not inherited for overriding, and `final` forbids overriding.

### 4.1. Covariant return type

~~~java
class Document {
    public Document copy() {
        return new Document();
    }
}

class PdfDocument extends Document {
    @Override
    public PdfDocument copy() {
        return new PdfDocument();
    }
}
~~~

`PdfDocument` is a subtype of `Document`, so the subclass method can return `PdfDocument` even though the superclass declares `Document`. This is **covariant return**, completely valid. However, changing the return type to an incompatible type does not turn the method into an overload: Java does not use return types to distinguish two overloads with the same name and parameters.

### 4.2. Access privilege rules

~~~java
class BaseService {
    protected void process() {
        // ...
    }
}

class PublicService extends BaseService {
    @Override
    public void process() {
        // Được phép mở rộng visibility từ protected lên public.
    }
}
~~~

If `public void process()` is replaced with `private void process()`, the compiler reports an error because the access level was narrowed. `@Override` expresses intent, while the override rules themselves make that declaration invalid.

### 4.3. Checked exceptions

~~~java
import java.io.IOException;

class ReaderBase {
    public String read() throws IOException {
        return "data";
    }
}

class SafeReader extends ReaderBase {
    @Override
    public String read() {
        return "safe"; // Không khai báo checked exception cũng hợp lệ.
    }
}
~~~

An override can narrow or omit declared checked exceptions. Yet if `SafeReader.read()` declares `throws Exception` in this example, Java reports an error because `Exception` is broader than `IOException`. For unchecked exceptions (`RuntimeException` and subclasses), `throws` restrictions differ; annotations do not replace error-handling design.

## 5. Overriding and implementing interface methods

A frequent use of `@Override` is marking methods that implement an interface contract. In modern Java, this is standard practice, including interfaces in the Collection Framework or callback APIs.

~~~java
interface PriceCalculator {
    long totalInCents(int units);
}

final class FixedPriceCalculator implements PriceCalculator {
    private final long unitPriceInCents;

    FixedPriceCalculator(long unitPriceInCents) {
        this.unitPriceInCents = unitPriceInCents;
    }

    @Override
    public long totalInCents(int units) {
        if (units < 0) {
            throw new IllegalArgumentException("units must be non-negative");
        }
        return Math.multiplyExact(unitPriceInCents, units);
    }
}
~~~

Here `totalInCents(int)` implements `PriceCalculator`'s method. The compiler checks return type, name, and parameters; if you accidentally write `totalInCents(long)`, the annotation reports that the method does not actually implement the contract. Because `FixedPriceCalculator` is not `abstract`, the compiler also reports that the class has not implemented the required method.

### 5.1. Interfaces with default methods

Modern interfaces can have `default methods`. Implementing classes can change the default behavior and mark `@Override`:

~~~java
interface Greeter {
    default String greet(String user) {
        return "Hello, " + user;
    }
}

final class FormalGreeter implements Greeter {
    @Override
    public String greet(String user) {
        return "Good morning, " + user;
    }
}
~~~

`@Override` also helps detect wrong signatures in this situation. However, **static methods in interfaces are not implemented/overridden by instance methods** of implementing classes; an interface's static method must be called through the appropriate interface name.

### 5.2. An interface extending another interface

~~~java
interface Encoder {
    String encode(String text);
}

interface SafeEncoder extends Encoder {
    @Override
    String encode(String text);
}
~~~

Even in an interface declaration, `encode(String)` can override a declaration from a superinterface. Marking `@Override` clarifies the intent to refine/redeclare the contract in the subinterface.

## 6. Distinguishing override, overload, and method hiding

These are three distinct concepts:

| Phenomenon | When does it occur? | Use `@Override`? | Key takeaway |
| --- | --- | --- | --- |
| **Override** | Subclass has an instance method with a valid overriding signature relationship | Yes; recommended | Instance calls can dispatch to the subclass method at runtime |
| **Implement** | Class implements an instance method required by an interface | Yes; recommended | Compiler verifies the interface method contract |
| **Overload** | Methods share the same name yet differ in parameter lists | No, unless the method also overrides a method from a supertype | Compiler selects overload by argument types at the call site |
| **Method hiding** | Subclass declares a static method matching a static method in the superclass | No | Static methods do not participate in dynamic dispatch like instance methods |

### 6.1. Overload is not equivalent to override

~~~java
class AuditLogger {
    public void log(Object event) {}
}

class JsonAuditLogger extends AuditLogger {
    public void log(String json) {} // Overload, không override log(Object).
}
~~~

Adding `@Override` on `log(String)` will produce a compile error. If the goal is just adding a new way to call with `String`, overloading is valid and needs no annotation. If the goal is changing the behavior of calling `log(Object)`, override that exact method.

In Java, autoboxing also does not turn `log(Integer)` into an override of `log(int)`: the parameter type lists differ. Similarly, `log(Object)` does not become an override of `log(String)` just because `String` is a subtype of `Object`.

### 6.2. Static hiding is not overriding

~~~java
class BaseFormatter {
    static String label() {
        return "base";
    }
}

class SpecializedFormatter extends BaseFormatter {
    static String label() {
        return "specialized"; // Đây là hiding, không phải override.
    }
}
~~~

`@Override` on `SpecializedFormatter.label()` will be rejected because both methods are `static`. Calling `BaseFormatter.label()` or `SpecializedFormatter.label()` determines explicitly which static method is invoked; this mechanism differs from dynamic dispatch of instance methods.

### 6.3. Private and final

- A `private` method of a superclass is not inherited by subclasses for overriding. A same-named method in a subclass can be an independent declaration; placing `@Override` on it will fail unless there is another valid method to override.
- A `final` instance method forbids subclasses from overriding. Adding `@Override` cannot bypass this restriction.
- Constructors are not inherited and cannot be overridden; `@Override` is not used on constructors.

When encountering a compiler error, check the **member kind** and **accessibility/inheritance**, not just the name.

## 7. Common scenario: writing `equals(Object)` incorrectly

A common mistake is intending to customize value equality yet accidentally overloading `equals` with a concrete parameter type:

~~~java
class ProductId {
    private final String value;

    ProductId(String value) {
        this.value = value;
    }

    // Đây chỉ là overload, không override equals(Object):
    public boolean equals(ProductId other) {
        return other != null && value.equals(other.value);
    }
}
~~~

The `equals(ProductId)` method above does not replace `Object.equals(Object)`. If called through an `Object` reference or inside collections relying on `equals(Object)`, behavior may remain default reference equality. Putting `@Override` on `equals(ProductId)` makes the compiler report a signature mismatch, helping catch the bug early.

The right way must take an `Object` parameter and coordinate with `hashCode()`:

~~~java
import java.util.Objects;

public final class ProductId {
    private final String value;

    public ProductId(String value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ProductId)) {
            return false;
        }
        ProductId that = (ProductId) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return "ProductId[" + value + "]";
    }
}
~~~

The examples above present each snippet as an independent option (do not put two classes with the same name in one file). `@Override` confirms that all three methods `equals(Object)`, `hashCode()`, and `toString()` actually override `Object`'s methods. However, **the annotation does not guarantee that the `equals` contract is semantically correct**, such as symmetry, transitivity, consistency, or the relationship between `equals` and `hashCode`. Those properties still require proper design and testing.

For pure data carrier types in modern Java, a `record` can automatically generate `equals`, `hashCode`, and `toString` based on record components. That is an alternative data type design choice; when manually declaring overridden methods, `@Override` remains useful.

## 8. Generics and signature checking after specialization

Generic interfaces/classes express the same contract across multiple data types. `@Override` verifies method relationships under Java's generic rules; you do not need to manually write methods taking `Object` to handle type erasure.

~~~java
interface Converter<I, O> {
    O convert(I input);
}

final class TrimConverter implements Converter<String, String> {
    @Override
    public String convert(String input) {
        return input.trim();
    }
}
~~~

When `Converter<String, String>` is implemented, the method to implement has effective signature `String convert(String)`. Thus the annotation on `convert(String)` is valid. The compiler may generate a **bridge method** in bytecode to preserve polymorphism after generic type erasure; this is handled by the compiler, not the developer.

Do not "fix" an `@Override` error by stripping generic types or removing the annotation. Match the supertype declaration, type argument bindings, and method signature precisely. If a method accidentally uses the wrong parameter type, it can fail to implement the contract or cause name clashes after erasure.

### Signatures with varargs

Varargs `String... args` is represented as `String[]` in method parameters. Therefore, overriding signatures must be evaluated under Java's varargs/array rules, without assuming three dots create a completely different method.

~~~java
class Source {
    public void accept(String[] values) {}
}

class Target extends Source {
    @Override
    public void accept(String... values) {} // Cùng tham số mảng String[].
}
~~~

What matters is the parameter type per signature rules, not merely the syntactic form `...` or `[]`. The compiler may emit warnings about mixing varargs/arrays, yet `@Override` still protects the overriding relationship when signatures are compatible.

## 9. Errors commonly caught thanks to `@Override`

| Change/mistake | Problematic example | Consequence |
| --- | --- | --- |
| Wrong method name | `toStirng()` instead of `toString()` | Does not override `Object.toString` |
| Wrong parameter type | `equals(ProductId)` instead of `equals(Object)` | Creates an overload instead of an override |
| Wrong parameter order or count | `process(int, String)` instead of `process(String, int)` | Differs in signature from supertype |
| Using `static` when intending to override instance method | `static void run()` instead of instance `run()` | Cannot override, reports error |
| Overriding a `final` method | Trying to re-implement `final void close()` | Invalid in Java |
| Narrowing visibility | Overriding `public` with `protected` | Invalid |
| Incompatible return type | Supertype returns `String`, override returns `Integer` | Violates return type rules |
| Declaring broader checked exception | Superclass `throws IOException`, subclass `throws Exception` | Violates override `throws` limits |
| Supertype API renames/changes signature | Subclass still declares old signature | Recompilation detects it no longer overrides |
| Choosing wrong generic type from supertype | `Converter<String, String>` yet declaring `convert(Integer)` | Fails to implement the contract properly |

Not every case above is caught **solely because of the annotation**: several changes are already Java errors even without `@Override`. The annotation's standout value is catching **intent errors** in cases where a wrongly signatured method could otherwise exist legally as a new method.

## 10. Limitation: `@Override` does not verify all business requirements

Suppose an interface specifies that a processing operation must return a valid order count:

~~~java
interface QuantityPolicy {
    int normalize(int input);
}

final class WrongQuantityPolicy implements QuantityPolicy {
    @Override
    public int normalize(int input) {
        return -1; // Chữ ký đúng, nhưng có thể vi phạm hợp đồng nghiệp vụ.
    }
}
~~~

The annotation confirms `normalize(int)` implements the interface method. It **cannot determine** whether returning `-1` is valid; verification requires input/output conditions, test cases, and business rules.

Notable limitations:

- `@Override` does not ensure the method will be called in every case: compile-time overload resolution, reference types, initialization, and control flow still matter.
- It does not add `null` handling, guarantee thread-safety, make the method faster, or check algorithmic correctness.
- Because it is a source/compiler-only annotation, do not rely on runtime reflection to look for `@Override`.
- When modifying a dependent library, the benefit of catching signature changes occurs when **recompiling the corresponding source**. The annotation does not replace binary compatibility checks, system testing, or integration testing.

Therefore, treat `@Override` as a **compile-time intent verification guardrail**, complementing design and testing rather than replacing them.

## 11. Practice: distinguishing valid and invalid methods

Given an API:

~~~java
abstract class TaskProcessor {
    public abstract String process(String task);
    protected void afterProcess() {}
    public final String type() {
        return "task";
    }
    public static String category() {
        return "general";
    }
}
~~~

A developer writes:

~~~java
class EmailTaskProcessor extends TaskProcessor {
    @Override
    public String process(String task) {
        return "email:" + task;
    }

    @Override
    public void afterProcess() {
        System.out.println("done");
    }

    // Đừng bật cùng lúc các đoạn sai bên dưới:
    // @Override public String process(Object task) { return "x"; }
    // @Override public String type() { return "email"; }
    // @Override public static String category() { return "email"; }
}
~~~

**Question:** For each method, decide whether the annotation is valid, why, and how to fix it according to the intended design.

| Method | Result | Explanation |
| --- | --- | --- |
| `process(String)` | Valid | Implements abstract method with exact signature |
| `afterProcess()` | Valid | Overrides instance method; widens access from `protected` to `public` |
| `process(Object)` | Invalid with `@Override` | It is an overload with a different parameter; if adding an overload is intended, remove the annotation |
| `type()` | Invalid | Superclass method is `final` |
| `static category()` | Invalid with `@Override` | Static methods cannot be overridden, only hidden |

**Extension:** Suppose `TaskProcessor.process(String)` is changed to `process(Object)` and the subclass has not been updated yet. Because the old method is abstract, the subclass will fail to fulfill the contract; `@Override` on `process(String)` also immediately points out that this method no longer overrides the new declaration. Fix it to match the new signature and review the logic for handling any `Object`, rather than merely deleting the annotation to force compilation.

## 12. Checklist for Java projects

When reviewing a class with `extends` or `implements`:

1. **Mark all intentional overrides:** Use `@Override` on methods that truly override or implement.
2. **Verify the supertype contract:** Check name, parameter types/count, return type, access level, generics, and checked exceptions.
3. **Separate overriding from overloading:** If adding an overload, do not put `@Override`; if replacing inherited method behavior, match the signature exactly.
4. **Check static/private/final:** Do not use the annotation on methods that have no overriding mechanism.
5. **Watch `Object` methods:** Write `equals(Object)`, `hashCode()`, and `toString()` properly; especially test the `equals` and `hashCode` contract.
6. **Recompile when changing APIs:** When a supertype changes, `@Override` errors can help detect subclasses that no longer match intent.
7. **Test behavior:** Verify business results and actual polymorphic calls; the compiler only checks signature structure and language rules.

`@Override` is a small yet effective tool for keeping Java code readable and maintainable: it states overriding intent publicly, catches signature mismatches at compile time, and encourages developers to verify contracts between types. It remains good practice in modern Java, especially when working with interfaces, generics, collections, and APIs evolving across versions.
