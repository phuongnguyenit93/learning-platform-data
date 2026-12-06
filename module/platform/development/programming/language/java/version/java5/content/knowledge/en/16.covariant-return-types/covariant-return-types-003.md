# Distinguishing Method Overriding from Overloading

## 1. Context: same method name, different meanings

**Overriding** (*method overriding*) and **overloading** (*method overloading*) both allow multiple methods to share the same name, but they operate under different rules:

- **Overriding:** a subclass provides a new implementation for an overridable instance method of its superclass. The signature must match the inherited method; Java selects the implementation based on the **actual runtime type of the object**.
- **Overloading:** multiple methods with the same name have **different parameter lists**. Java selects the matching call based on expression types and available methods at **compile time**.
- **Covariant return type:** since Java 5, an overriding method is allowed to return a **more specific reference type** than the superclass method. This rule relates to **overriding**, and does not turn a difference in return types into a way of overloading.

This lesson belongs to the **Covariant Return Types** chapter of module **JAVA_VERSION_JAVA5**. This is a foundation that remains practical in modern Java when building object-oriented APIs, factory classes, repositories, processing result hierarchies, and programs using generics. The goal is to read signatures accurately, predict which method gets invoked, and design convenient return types while still adhering to the superclass contract.

## 2. Method signature: the first thing to check

In common distinction, a **method signature** is determined by the method name and parameter types according to language rules (taking type parameters into account when relevant). **The return type is not a component that distinguishes two overloads.**

Consider the declarations:

~~~java
void send(String message) { /* ... */ }
void send(String message, int retryCount) { /* ... */ }
void send(int code) { /* ... */ }
~~~

These are three **overloaded** methods because their parameter lists differ:

| Method | Parameter type list | Distinguishable? |
|---|---|---|
| `send(String)` | `String` | Yes |
| `send(String, int)` | `String, int` | Yes |
| `send(int)` | `int` | Yes |

Conversely, two methods cannot be distinguished by return type alone:

~~~java
// SAI: không thể cùng khai báo trong một lớp.
//
// class Reader {
//     String read() { return "data"; }
//     Object read() { return new Object(); }
// }
~~~

Both methods above have the name `read` and an empty parameter list. They cause a compile error even though one returns `String` and the other returns `Object`.

**Practical rule:** when you see two methods with the same name, look at the **parameters first**. If the parameters differ, it is likely overloading. If the signatures match across two classes in an inheritance relationship, check the overriding rules next.

## 3. Overriding: same call contract, changed implementation

Overriding occurs when a subclass defines an instance method corresponding to an overridable method of the superclass:

~~~java
class Message {
    String text() {
        return "Thông điệp thông thường";
    }
}

class AlertMessage extends Message {
    @Override
    String text() {
        return "Thông điệp cảnh báo";
    }
}
~~~

A superclass-type variable can point to a subclass object:

~~~java
Message message = new AlertMessage();

System.out.println(message.text());
// Thông điệp cảnh báo
~~~

At compile time, the call `text()` is checked against the declared type `Message`. However, at runtime, the actual object is `AlertMessage`, so Java invokes the `AlertMessage.text()` implementation.

Points to remember:

1. **Matching name and parameters:** in both superclass and subclass, the method is `text()` with no parameters.
2. **Inheritance relationship exists:** `AlertMessage extends Message`.
3. **Is an overridable instance method:** the superclass method is not `final`, `private`, or `static`.
4. **Valid return type:** in the example, both return `String`.
5. **Dynamic dispatch:** the actual object determines which implementation runs after the compiler determines the method being called.

The `@Override` annotation helps the compiler catch mistakes when you intend to override but write the wrong signature. Therefore, `@Override` should be used on overriding methods in modern Java code.

## 4. Covariant return types when overriding

First, look at a document-creating factory:

~~~java
class Document {
    String format() {
        return "generic";
    }
}

class PdfDocument extends Document {
    @Override
    String format() {
        return "pdf";
    }
}

class DocumentFactory {
    public Document create() {
        return new Document();
    }
}
~~~

A factory specialized for creating PDFs can **override** `create()` with a more specific return type:

~~~java
class PdfFactory extends DocumentFactory {
    @Override
    public PdfDocument create() {
        return new PdfDocument();
    }
}
~~~

`PdfDocument` is a subclass of `Document`, so the return type `PdfDocument` can substitute for `Document` under the **covariant return type** rule.

Usage through the two reference types:

~~~java
DocumentFactory genericFactory = new PdfFactory();
Document first = genericFactory.create();

PdfFactory pdfFactory = new PdfFactory();
PdfDocument second = pdfFactory.create();

System.out.println(first.format());  // pdf
System.out.println(second.format()); // pdf
~~~

In the first statement, the **expression type** of `genericFactory.create()` is determined from `DocumentFactory` as `Document`, even though the implementation that actually runs creates a `PdfDocument`. In the second statement, the variable's static type is `PdfFactory`, so the compiler knows `create()` returns `PdfDocument` and allows direct assignment.

This brings two benefits:

- **Compatibility with the superclass API:** code expecting `Document` can still use `PdfFactory`.
- **Convenience for specialized code:** code using `PdfFactory` directly receives `PdfDocument` without manual casting.

### Conditions for a valid covariant return type

In regular examples with reference types, the return type of the overriding method must be a **subtype or the same type** as the superclass method's return type, after applying Java's type rules.

| Superclass returns | Subclass returns | Result |
|---|---|---|
| `Document` | `Document` | Valid, same type |
| `Document` | `PdfDocument` | Valid, covariant return type |
| `Number` | `Integer` | Valid |
| `CharSequence` | `String` | Valid |
| `String` | `Object` | Invalid: widening the type |
| `int` | `long` | Invalid: covariance does not apply to primitives |
| `int` | `Integer` | Invalid: boxing does not make the return type covariant |
| `void` | `void` | Valid; must keep `void` |

**Note:** in the case of generics, Java also has more detailed *return-type-substitutability* rules. When first learning, firmly grasp subclass/subinterface examples first, then inspect generic and *erasure* rules when needed.

## 5. Overloading: same name, different parameter list

Overloading allows a class to provide multiple ways to call an action:

~~~java
class Formatter {
    String format(int value) {
        return "Số nguyên: " + value;
    }

    String format(double value) {
        return "Số thực: " + value;
    }

    String format(String value) {
        return "Chuỗi: " + value;
    }
}
~~~

Usage:

~~~java
Formatter formatter = new Formatter();

System.out.println(formatter.format(10));      // Số nguyên: 10
System.out.println(formatter.format(2.5));     // Số thực: 2.5
System.out.println(formatter.format("hello")); // Chuỗi: hello
~~~

All three calls are named `format`, yet Java selects the appropriate overload based on **argument types at compile time**.

Overloading can occur within the same class or between a superclass and a subclass:

~~~java
class BasePrinter {
    void print(Object value) {
        System.out.println("Object");
    }
}

class TextPrinter extends BasePrinter {
    void print(String value) {
        System.out.println("String");
    }
}
~~~

`TextPrinter.print(String)` **does not override** `BasePrinter.print(Object)`, because the parameters differ. `TextPrinter` has two available overloads: an inherited `print(Object)` method and a self-declared `print(String)` method.

~~~java
TextPrinter printer = new TextPrinter();

printer.print("hello");            // String
printer.print(new Object());       // Object
~~~

No subtyping relationship is needed between the **return types** of overloads; each method declaration only needs to be valid, have distinguishable parameter lists, and allow Java to select an overload at the call site.

## 6. Comparison table: overriding and overloading

| Criterion | Overriding | Overloading |
|---|---|---|
| Purpose | Change the implementation of an inherited contract | Provide multiple ways to call the same name |
| Class relationship | Depends on inheritance or implementing an inherited contract | Can be within the same class or across classes |
| Method name | Matches the overridden method | Same |
| Parameter list | Signature must match for overriding | Must differ |
| Return type | Must be compatible; may be covariant for reference types | Does not determine overload |
| How it is chosen | Instance implementation chosen by actual runtime object | Call signature chosen at compile time |
| `@Override` | Recommended; helps verify intent | Not used merely for sharing a name |
| Example | `PdfFactory.create(): PdfDocument` overrides `create(): Document` | `format(int)` and `format(String)` |

A quick self-check:

- If you change **only the return type** within the same class, you **do not** create a new overload.
- If you keep **the same signature** as the superclass method and return a more specific reference type, it may be a valid override.
- If you change the **parameters** when writing a subclass method, you may have created an overload instead of the intended override.

## 7. When overriding and overloading appear together: two-step method selection

This is the scenario most prone to confusion. Consider the following standalone program, using rules from Java 5:

~~~java
public class MethodDispatchDemo {

    static class Animal {
    }

    static class Dog extends Animal {
    }

    static class Result {
        final String description;

        Result(String description) {
            this.description = description;
        }
    }

    static class DetailedResult extends Result {
        DetailedResult(String description) {
            super(description);
        }
    }

    static class Processor {
        Result process(Animal animal) {
            return new Result("Processor: Animal");
        }

        Result process(Dog dog) {
            return new Result("Processor: Dog");
        }
    }

    static class SpecialProcessor extends Processor {
        @Override
        DetailedResult process(Animal animal) {
            return new DetailedResult("SpecialProcessor: Animal");
        }

        // Không ghi đè process(Dog), nên kế thừa triển khai lớp cha.
    }

    public static void main(String[] args) {
        Processor processor = new SpecialProcessor();
        Animal animal = new Dog();

        Result first = processor.process(animal);
        Result second = processor.process((Dog) animal);

        System.out.println(first.description);
        System.out.println(second.description);

        DetailedResult third =
            new SpecialProcessor().process(animal);

        System.out.println(third.description);
    }
}
~~~

Output:

~~~text
SpecialProcessor: Animal
Processor: Dog
SpecialProcessor: Animal
~~~

Analysis of each call:

**Call 1 — `processor.process(animal)`**

- The variable `processor` has declared type `Processor`, and `animal` has declared type `Animal`.
- **Compile step:** the overload `process(Animal)` is chosen based on argument type `Animal`.
- **Runtime step:** the actual receiver object is `SpecialProcessor`, so the overridden version `process(Animal)` runs.
- The output is `"SpecialProcessor: Animal"` even though `animal` actually holds a `Dog`.

**Call 2 — `processor.process((Dog) animal)`**

- The cast gives the argument expression type `Dog` at the call site.
- **Compile step:** the overload `process(Dog)` is chosen.
- **Runtime step:** `SpecialProcessor` does not override this overload, so the implementation inherited from `Processor` is used.
- The output is `"Processor: Dog"`.

**Call 3 — `new SpecialProcessor().process(animal)`**

- The receiver expression has type `SpecialProcessor`, so the compiler knows the overriding `process(Animal)` has return type `DetailedResult`.
- The result can be assigned directly to `DetailedResult`.
- The call still executes `SpecialProcessor.process(Animal)`.

The path can be illustrated with a diagram:

~~~mermaid
flowchart TD
    A["processor.process(animal)"] --> B["Biên dịch: chọn overload theo kiểu tĩnh Animal"]
    B --> C["Chọn chữ ký process(Animal)"]
    C --> D["Lúc chạy: đối tượng là SpecialProcessor"]
    D --> E["Gọi SpecialProcessor.process(Animal)"]
    E --> F["Nhận DetailedResult dưới kiểu tĩnh Result"]
~~~

**Technical conclusion:** overloading selects the **method signature** at compile time; overriding selects the **instance method implementation** at runtime. Only after identifying these two steps accurately can you deduce the output correctly.

## 8. Cases that look like overriding but are actually overloading

### 8.1. Changing the parameter type of a superclass method

~~~java
class Parser {
    Object parse(Object input) {
        return input;
    }
}

class StringParser extends Parser {
    String parse(String input) {
        return input.trim();
    }
}
~~~

`StringParser.parse(String)` has a narrower return type than `Parser.parse(Object)`, but this **is not overriding** because the parameter changed from `Object` to `String`.

If `@Override` is added:

~~~java
// Sai: không ghi đè phương thức parse(Object).
// @Override
// String parse(String input) { return input.trim(); }
~~~

The compiler reports an error; this very error helps catch an unintended definition.

To truly override and have a covariant return type, keep the `Object` parameter:

~~~java
class CorrectStringParser extends Parser {
    @Override
    String parse(Object input) {
        return String.valueOf(input).trim();
    }
}
~~~

`String` is a subtype of `Object`, so it can be used as an overriding return type. When you also want to support a specialized call `parse(String)`, you can declare that overload **in addition to** the overriding method and deliberately define its behavior.

### 8.2. Changing only the return type

~~~java
class Parent {
    Number value() {
        return Integer.valueOf(10);
    }
}

class Child extends Parent {
    @Override
    Integer value() {
        return Integer.valueOf(20);
    }
}
~~~

This is a **valid override** with a covariant return type, because `Integer extends Number`. It is not overloading even though the return type differs.

Changing it to `String value()` would be invalid because `String` is not a subtype of `Number`:

~~~java
// Không biên dịch:
// class InvalidChild extends Parent {
//     @Override String value() { return "20"; }
// }
~~~

### 8.3. Different primitive type in the return position

~~~java
class Metric {
    int count() {
        return 1;
    }
}

// Không hợp lệ: long không thể thay thế int khi ghi đè.
// class WrongMetric extends Metric {
//     @Override
//     long count() { return 1L; }
// }
~~~

Primitive widening conversions like `int -> long` may be valid when **assigning values** in certain contexts, but changing the return type like this is not allowed when overriding. Primitive return types must keep the exact type of the overridden method.

## 9. Other overriding restrictions that are easily overlooked

Even when the signature and return type are right, the subclass method must still obey other rules.

### Access level must not be narrowed

~~~java
class Service {
    protected Number load() {
        return Integer.valueOf(1);
    }
}

class PublicService extends Service {
    @Override
    public Integer load() {
        return Integer.valueOf(2);
    }
}
~~~

The subclass **widens** access from `protected` to `public` and narrows the return type from `Number` to `Integer`, so this is a valid override.

Replacing `public` with `private` would be invalid because it would narrow the access scope relative to the overridden method.

### Must not broaden checked exceptions

~~~java
import java.io.FileNotFoundException;
import java.io.IOException;

class FileService {
    public Number read() throws IOException {
        return Integer.valueOf(1);
    }
}

class SpecializedFileService extends FileService {
    @Override
    public Integer read() throws FileNotFoundException {
        return Integer.valueOf(2);
    }
}
~~~

The subclass method is allowed to declare a **narrower** checked exception, here `FileNotFoundException` which belongs to `IOException`. It must not add a broader checked exception or one incompatible with the overridden method's contract. This rule has nothing to do with overloading.

### `final`, `private`, and `static` do not behave like instance overriding

| Superclass method kind | What happens in the subclass |
|---|---|
| Overridable instance method | Can override if all rules are satisfied |
| `final` instance method | Cannot override |
| `private` method | Not inherited as an overridable method; same name in subclass is not overriding that method |
| `static` method | Can **hide** (*method hiding*) with a matching static method, not dynamically override |
| Constructor | Not inherited as a method, so cannot be overridden |

Example of hiding a static method:

~~~java
class BaseVersion {
    static String name() {
        return "base";
    }
}

class NewVersion extends BaseVersion {
    static String name() {
        return "new";
    }
}

BaseVersion version = new NewVersion();

System.out.println(version.name());      // base
System.out.println(NewVersion.name());   // new
~~~

To make code intent clear, static methods should be called via the class name such as `BaseVersion.name()` or `NewVersion.name()`. Calling through the `version` variable still compiles, but is easily confused with dynamic dispatch of instance methods.

## 10. `@Override` is a check of intent

Given the declaration:

~~~java
class Storage {
    Object load(String id) {
        return id;
    }
}
~~~

A subclass might accidentally mistype the parameter:

~~~java
class TypedStorage extends Storage {
    // Chỉ là overload, không override.
    String load(Object id) {
        return String.valueOf(id);
    }
}
~~~

If you intend to override, add `@Override` so the compiler checks it:

~~~java
class CorrectTypedStorage extends Storage {
    @Override
    String load(String id) {
        return id.trim();
    }
}
~~~

This is a good practice still used in modern Java: when defining a method intended to replace an inherited behavior, place `@Override` so signature mistakes surface early during compilation.

Version note: the `@Override` annotation syntax has existed since Java 5. Modern Java versions also allow using `@Override` when implementing interface methods; if compiling source with Java 5 compatibility level, the rule applying `@Override` to interface-implementing methods has a historical difference. The examples in this lesson only use `@Override` on methods truly overriding from a superclass.

## 11. Connection to generics and bridge methods

Covariant return types interact with generics and *type erasure* during compilation.

~~~java
class Repository<T> {
    public T find() {
        return null;
    }
}

class NameRepository extends Repository<String> {
    @Override
    public String find() {
        return "Lan";
    }
}
~~~

After substituting `T` with `String` in the inheritance context, `NameRepository.find(): String` validly overrides `Repository<String>.find()`. You can call:

~~~java
Repository<String> repository = new NameRepository();
String name = repository.find();

System.out.println(name); // Lan
~~~

To preserve polymorphism after *erasure* in bytecode implementation, the Java compiler may generate a **bridge method** corresponding to the erased signature. This is a mechanism that remains important in modern Java, especially when reading bytecode or reflection results. Normal application code does not need to write bridge methods manually.

### Generics can also make overloads invalid

~~~java
// Không hợp lệ: hai phương thức có cùng erasure.
//
// void consume(java.util.List<String> values) { }
// void consume(java.util.List<Integer> values) { }
~~~

Although `List<String>` and `List<Integer>` are two distinct generic types in source code, after erasure both are based on `List`; they cannot be used as two overloads differing only in generic type arguments like in this example.

This shows that when studying overriding and overloading in projects using generics, you also need to inspect **erasure**, alongside names and parameter lists at the source-code level.

## 12. Overloading can be ambiguous at the call site

Declaring valid overloads does not guarantee that **every** call has a single matching method.

~~~java
class Reporter {
    void report(String message) {
        System.out.println("String");
    }

    void report(Integer code) {
        System.out.println("Integer");
    }
}
~~~

The two overloads above are valid. However:

~~~java
Reporter reporter = new Reporter();

// reporter.report(null); // Lỗi biên dịch: lời gọi mơ hồ.
~~~

The value `null` is compatible with both `String` and `Integer`, while the two types have no subtype relationship with each other; the compiler cannot choose a more specific overload.

If the intent is clear, you can cast at the call site:

~~~java
reporter.report((String) null);  // String
reporter.report((Integer) null); // Integer
~~~

When designing APIs, avoid having many overloads with unrelated reference types if users often need to pass `null`. This is a **compile-time overload resolution** issue, not an overriding or covariant return issue.

### Varargs also do not create a different signature from the corresponding array

~~~java
// Không thể khai báo đồng thời:
//
// void log(String[] values) { }
// void log(String... values) { }
~~~

`String...` corresponds to the array parameter `String[]`. Changing syntax from an array to varargs does not create a different overload. This is an important example because varargs is also a feature introduced in Java 5 and remains widely used.

## 13. API design example: same search name, different intent

Suppose a system retrieves data by order ID or by customer ID.

If a method performs **the same action with different input types**, overloading can make sense:

~~~java
class OrderService {
    String findById(long orderId) {
        return "Order #" + orderId;
    }

    String findById(String externalId) {
        return "External order " + externalId;
    }
}
~~~

The two overloads are distinguished by `long` and `String`. There is no overriding relationship; both return types being `String` is simply an API choice, not what creates a signature difference.

Conversely, if a specialized class needs to return a **more specific result kind** from a common contract, use covariant return when overriding:

~~~java
class SearchResult {
    String summary() {
        return "Kết quả chung";
    }
}

class OrderResult extends SearchResult {
    @Override
    String summary() {
        return "Kết quả đơn hàng";
    }
}

class SearchEngine {
    SearchResult search(String keyword) {
        return new SearchResult();
    }
}

class OrderSearchEngine extends SearchEngine {
    @Override
    OrderResult search(String keyword) {
        return new OrderResult();
    }
}
~~~

`OrderSearchEngine.search(String)` has the **same parameter** as `SearchEngine.search(String)`, so this is an override. The return type `OrderResult` is more specific than `SearchResult`, giving specialized code a more strongly typed result while still fulfilling the general search contract.

In real systems, name methods according to their meaning. If two overloads represent two completely different actions that merely share a name for "convenience", they easily make the API confusing. Do not use overloading to hide business-logic differences.

## 14. Typical mistakes and how to fix them

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Changing only the return type and thinking it is an overload | Return type does not distinguish two methods with the same signature | Change parameters if you truly want an overload |
| Changing parameters in a subclass and thinking it is an override | Different signature turns it into an overload | Keep signature, add `@Override` |
| Returning `Object` when superclass method returns `String` | This is a wider type, not covariant | Keep `String` or an appropriate subtype |
| Changing `int` to `long` when overriding | Primitives do not apply covariant return rules | Keep the exact `int` type |
| Predicting overload by the actual type of the argument | Overload selection relies on static types at the call site | Check declared types and casts |
| Using `==` or object identity to guess dispatch | Reference identity does not determine overload selection | Distinguish compile-time and runtime steps |
| Treating a `static` method as an override | Static methods hide, they are not dynamically dispatched | Call via class name; use instance methods when polymorphism is needed |
| Omitting `@Override` on a method meant to override | Wrong parameters can silently create an overload | Use `@Override` to catch mistakes early |
| Creating `List<String>` and `List<Integer>` overloads | Two parameter lists collide after erasure | Rename API or genuinely differentiate parameters |
| Overusing overloads taking unrelated types | Easily causes ambiguous calls, especially with `null` | Design clearer overloads or method names |

A self-check procedure when reading inherited code:

1. **Identify the signature:** name and parameter types at the declaration.
2. **Identify the inheritance relationship:** which class defines the method, which class inherits it?
3. **Check the return type:** same type, valid subtype, or incompatible?
4. **Determine overloading at the call site:** static type of the receiver object and each argument.
5. **Determine overriding at runtime:** does the actual object reimplement the selected signature?

Walking through these steps in order usually resolves "same name but different output" examples.

## 15. Practice exercises

### Exercise 1 — Classify methods

Given:

~~~java
class Base {
    Number get() {
        return Integer.valueOf(1);
    }

    void save(Object value) {
    }
}

class Derived extends Base {
    @Override
    Integer get() {
        return Integer.valueOf(2);
    }

    void save(String value) {
    }
}
~~~

Classify `Derived.get()` and `Derived.save(String)`.

**Answer:** `get()` is an **override** with covariant return type `Integer` instead of `Number`; `save(String)` is an **overload**, because `Base.save(Object)` has a different parameter list.

### Exercise 2 — Predict output from static types

Given:

~~~java
class Parent {
    String run(Object value) {
        return "Parent Object";
    }

    String run(String value) {
        return "Parent String";
    }
}

class Child extends Parent {
    @Override
    String run(Object value) {
        return "Child Object";
    }
}
~~~

With:

~~~java
Parent worker = new Child();
Object text = "Java";

System.out.println(worker.run(text));
System.out.println(worker.run((String) text));
~~~

**Answer:** `Child Object` and `Parent String`, respectively.

- On the first call, `text` has static type `Object`, so overload `run(Object)` is selected; at runtime, `Child`'s overridden version runs.
- On the second call, the cast gives the argument static type `String`, so overload `run(String)` is selected; `Child` does not override that method.

### Exercise 3 — Fix return type error

Given:

~~~java
class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

// Không hợp lệ:
// class BadFactory extends AnimalFactory {
//     @Override
//     Object create() {
//         return new Object();
//     }
// }
~~~

Fix the subclass method if the goal is to create `Dog extends Animal`.

**Suggested solution:**

~~~java
class DogFactory extends AnimalFactory {
    @Override
    Dog create() {
        return new Dog();
    }
}
~~~

The type `Dog` is more specific than `Animal` and has the same signature `create()`.

### Exercise 4 — Can you overload by return type?

~~~java
class Calculator {
    int convert(String value) {
        return Integer.parseInt(value);
    }

    // String convert(String value) {
    //     return value;
    // }
}
~~~

Can the two methods above coexist in `Calculator`?

**Answer:** No. Although one method returns `int` and the other returns `String`, both have signature `convert(String)` and thus cannot serve as two overloads. Rename them according to intent or change the parameter list if there is a genuine difference in how they are called.

### Exercise 5 — Use @Override to catch errors

~~~java
class ParentFormatter {
    String format(Object value) {
        return String.valueOf(value);
    }
}

class ChildFormatter extends ParentFormatter {
    @Override
    String format(String value) {
        return value.trim();
    }
}
~~~

Does this compile? If you want to override `format(Object)`, how should it be fixed?

**Answer:** It does not compile because `format(String)` has a different parameter from `format(Object)`. One fix:

~~~java
class CorrectChildFormatter extends ParentFormatter {
    @Override
    String format(Object value) {
        return String.valueOf(value).trim();
    }
}
~~~

Here the signature matches, and the return type remains `String` like the superclass method.

### Exercise 6 — API design combining overloading and covariant return

Define `Result`, `DetailedResult extends Result`, and `BaseService` with `Result execute(String id)` and `Result execute(int id)`. Create `DetailedService extends BaseService` overriding **only** `execute(String)` to return `DetailedResult`.

**Suggested solution:**

~~~java
class Result {
}

class DetailedResult extends Result {
}

class BaseService {
    Result execute(String id) {
        return new Result();
    }

    Result execute(int id) {
        return new Result();
    }
}

class DetailedService extends BaseService {
    @Override
    DetailedResult execute(String id) {
        return new DetailedResult();
    }
}
~~~

`execute(String)` in the subclass is an override with a covariant return type; `execute(int)` is still inherited. The two methods `execute(String)` and `execute(int)` form an overload group. When called through a `BaseService` variable, the compiler still views the return type of each overload as `Result`.

## 16. Takeaways when applying in modern Java

**Overriding changes the implementation of the same signature, whereas overloading adds another signature by changing the parameter list.** For instance methods, Java selects the overload at compile time and then dispatches to the overriding implementation based on the actual object at runtime. A difference in **return type** cannot create an overload on its own.

**Covariant return types** allow an overriding method to return a more specific reference type, such as `Document -> PdfDocument` or `Number -> Integer`. The feature appeared in Java 5 and remains a sound technique for designing extensible APIs that are convenient for specialized classes. Use `@Override`, check signatures, and check inheritance rules before assuming a method is overriding.
