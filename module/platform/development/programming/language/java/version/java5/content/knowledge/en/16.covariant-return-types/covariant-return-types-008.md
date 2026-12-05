# Designing Ergonomic Inheritance APIs with Narrowed Return Types

## 1. Goals and context

**Covariant return types** allow a subclass method, when **overriding** a superclass method, to return a **more specific reference type**, provided the new return type is compatible with the type promised by the parent contract. Java has supported this feature since Java 5, and it remains a valuable API design tool in modern Java.

Example:

```java
class Animal {
}

class Dog extends Animal {
}

class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() {
        return new Dog();
    }
}
```

`AnimalFactory.create()` promises to return an `Animal`. `DogFactory.create()` offers a **stronger guarantee**: the result always has type `Dog`, which is a subtype of `Animal`. Callers through `DogFactory` receive `Dog` immediately without casting.

This feature is useful for:

- **Inherited factories and services**: specialized implementations return specialized objects.
- **Copy/transform APIs**: copies or processing results are returned with the object's concrete type.
- **Fluent builder APIs**: methods on a subclass builder return the subclass builder to chain subtype-specific methods.
- **Interfaces and implementations**: the general contract stays clear, while each implementation returns a more specific type.

This lesson explains overriding rules, compile-time and runtime usage, pitfalls when combining with generics, and criteria for choosing among inheritance, interfaces, generic self-types, and composition. It uses only knowledge that remains applicable in modern Java versions.

**After this lesson**, you will be able to design an API hierarchy that preserves polymorphism without manual casting, understand when narrowing a return type is valid, and avoid confusing covariant return types with overloading or generic type-argument covariance.

## 2. Core rule: overrides are allowed to return a subtype

Consider:

```java
class Report {
}

class PdfReport extends Report {
}

class ReportLoader {
    public Report load() {
        return new Report();
    }
}

class PdfReportLoader extends ReportLoader {
    @Override
    public PdfReport load() {
        return new PdfReport();
    }
}
```

This is a valid override because:

1. The method name and parameter list match the superclass method.
2. `PdfReport` is a subtype of `Report`.
3. The subclass method does not reduce the accessibility of the superclass method.
4. Other overriding rules such as checked exceptions are still respected.

Return-type compatibility is called **return-type-substitutable** by the JLS. In common cases with reference types, you can think simply: "the subclass returns a type equal to or more specific than the superclass type". For generic types, the JLS has more detailed rules; not any two types with similar-looking names are substitutable.

### 2.1. Comparison with Java before covariant returns

If an API forced the subclass to redeclare `Report load()`, users wanting to call `PdfReport` methods often had to cast:

```java
Report result = new PdfReportLoader().load();
// PdfReport pdf = (PdfReport) result;
```

With covariant returns, modern code can write:

```java
PdfReportLoader loader = new PdfReportLoader();
PdfReport result = loader.load(); // Không cần cast.
```

The important benefit is not merely shorter code: **the compiler verifies the specific type by the signature**. A manual cast can fail at runtime if the implementation changes; a signature returning `PdfReport` makes the API's promised result explicit.

### 2.2. The return-type relationship is one-way

| Parent return type | Child return type | Conclusion |
| --- | --- | --- |
| `Animal` | `Dog` | Valid because `Dog extends Animal` |
| `Object` | `String` | Valid because `String` is a subtype of `Object` |
| `Number` | `Integer` | Valid because `Integer extends Number` |
| `CharSequence` | `String` | Valid because `String implements CharSequence` |
| `Dog` | `Animal` | Invalid: widening the return type |
| `String` | `Integer` | Invalid: no matching subtype relationship |
| `int` | `long` | Invalid: primitives do not have covariant returns |
| `int` | `int` | Valid, though the same type rather than narrowing |
| `void` | `void` | Valid; no value to be covariant |

**Note:** the fact that Java can automatically convert `int` to `long` in an expression does not mean a `long calculate()` method can be overridden with `int calculate()`, or vice versa. Primitive widening rules **do not apply as covariance for override return types**.

## 3. Standalone runnable example: increasing return-type precision

The following example illustrates an API that allows renaming a report while preserving the concrete type when working with PDF reports.

Save as `CovariantApiDemo.java`:

```java
public final class CovariantApiDemo {

    static class Report {
        private final String title;

        Report(String title) {
            this.title = title;
        }

        public String title() {
            return title;
        }

        public Report renamed(String newTitle) {
            return new Report(newTitle);
        }
    }

    static final class PdfReport extends Report {
        private final int pages;

        PdfReport(String title, int pages) {
            super(title);
            this.pages = pages;
        }

        public int pages() {
            return pages;
        }

        @Override
        public PdfReport renamed(String newTitle) {
            return new PdfReport(newTitle, pages);
        }
    }

    static class ReportSource {
        public Report read() {
            return new Report("General report");
        }
    }

    static final class PdfReportSource extends ReportSource {
        @Override
        public PdfReport read() {
            return new PdfReport("Quarterly report", 12);
        }
    }

    public static void main(String[] args) {
        PdfReportSource source = new PdfReportSource();

        PdfReport pdf = source.read();
        System.out.println(pdf.pages()); // 12

        PdfReport renamed = pdf.renamed("Annual report");
        System.out.println(renamed.title()); // Annual report
        System.out.println(renamed.pages()); // 12

        ReportSource baseRef = source;
        Report general = baseRef.read();

        System.out.println(general.getClass().getSimpleName());
        // PdfReport: phương thức override của runtime object được gọi.
    }
}
```

Compile and run:

```text
javac CovariantApiDemo.java
java CovariantApiDemo
```

Output:

```text
12
Annual report
12
PdfReport
```

Covariant return is applied in two places:

- `PdfReportSource.read()` returns `PdfReport` instead of `Report`.
- `PdfReport.renamed(...)` returns `PdfReport` instead of `Report`.

Thanks to that, users with a variable of type `PdfReportSource` or `PdfReport` do not need to cast to call `pages()`. At the same time, the program can still use them through the `ReportSource` or `Report` abstractions.

### 3.1. Changing the return type does not automatically make behavior right

Both `Report.renamed` and `PdfReport.renamed` return a new object according to the example's convention. Yet the language only checks **return type compatibility**, not whether the new object copied all metadata, preserved immutability, or implemented the right "rename" semantics.

A subclass must still uphold the behavioral contract of its superclass (*Liskov Substitution Principle*): do not unexpectedly alter meaning, drop data, add stricter preconditions, or break caller expectations. **Covariant return increases type precision; it does not replace sound behavioral design.**

## 4. Static type of receiving variables and dynamic dispatch

A common trap: "Since the real object is `PdfReportSource`, every call to `read()` has return type `PdfReport`." This is **not true at compile time**.

```java
PdfReportSource concrete = new PdfReportSource();
PdfReport a = concrete.read(); // Hợp lệ.

ReportSource abstractRef = concrete;
Report b = abstractRef.read(); // Hợp lệ.

// PdfReport c = abstractRef.read();
// Lỗi biên dịch: qua ReportSource, chữ ký trả về là Report.
```

Two distinct things are happening:

1. **Compile time:** the compiler relies on the **static type of the reference expression** and method signature to determine the type of the call expression.
2. **Runtime:** dynamic dispatch selects the overriding implementation matching the **actual object**.

Thus in:

```java
ReportSource source = new PdfReportSource();
Report report = source.read();
```

the executed method is `PdfReportSource.read()`; the actual returned object is `PdfReport`, yet the variable `report` has static type `Report`. You cannot call `report.pages()` merely because the real object is a PdfReport:

```java
// report.pages(); // Lỗi biên dịch: Report không khai báo pages().
```

If PDF-specific features are truly needed, you can design the API so callers use a sufficiently specialized abstraction from the start, or at a valid boundary check the runtime type:

```java
if (report instanceof PdfReport pdf) {
    System.out.println(pdf.pages());
}
```

However, if the same operation always requires casting `Report` to `PdfReport`, that is usually a sign the API is using **too wide a return type** or the caller chose the wrong abstraction.

### 4.1. Why is keeping a superclass-typed reference still useful?

Not every caller needs `PdfReport`. A module handling multiple report formats that only cares about `Report.title()` can use:

```java
static String loadTitle(ReportSource source) {
    return source.read().title();
}
```

This function works with many subtypes of `ReportSource` without needing to know how many pages a PDF report has. **Covariant return does not force every caller to depend on subtypes**; it only makes the subclass API more convenient for callers with specific needs.

## 5. Interface API design: common contract, specialized results

Covariant return also applies when a class implements an interface.

```java
interface Snapshot {
    String content();

    Snapshot copy();
}

final class MemorySnapshot implements Snapshot {
    private final String content;

    MemorySnapshot(String content) {
        this.content = content;
    }

    @Override
    public String content() {
        return content;
    }

    @Override
    public MemorySnapshot copy() {
        return new MemorySnapshot(content);
    }

    public int size() {
        return content.length();
    }
}
```

Usage:

```java
MemorySnapshot memory = new MemorySnapshot("hello");

MemorySnapshot copied = memory.copy();
System.out.println(copied.size()); // 5

Snapshot generic = memory;
Snapshot other = generic.copy();
System.out.println(other.content()); // hello
```

`Snapshot.copy()` defines the minimal contract usable through the interface. `MemorySnapshot.copy()` returns the concrete type so users avoid casting while still fulfilling the general contract.

### 5.1. When should you use an interface instead of a superclass?

If implementations do not share state/logic and only share an **operation contract**, an interface keeps code depending on an abstraction rather than a specific inheritance hierarchy. Covariant return fits both approaches:

- **Abstract class/base class:** shares implementation and provides extension points.
- **Interface:** describes a contract that many types without a common domain ancestor can satisfy.

Choose an interface or inheritance based on system design, **not** merely because covariant return works.

## 6. Factory pattern and specialized services

A factory is the clearest case for narrowing return types:

```java
interface Document {
    String format();
}

final class HtmlDocument implements Document {
    @Override
    public String format() {
        return "html";
    }

    public String renderHtml() {
        return "<html></html>";
    }
}

interface DocumentFactory {
    Document create();
}

final class HtmlDocumentFactory implements DocumentFactory {
    @Override
    public HtmlDocument create() {
        return new HtmlDocument();
    }
}
```

Generic user:

```java
DocumentFactory factory = new HtmlDocumentFactory();
Document doc = factory.create();
System.out.println(doc.format()); // html
```

Specialized user:

```java
HtmlDocumentFactory factory = new HtmlDocumentFactory();
HtmlDocument doc = factory.create();
System.out.println(doc.renderHtml()); // <html></html>
```

There is no need to add an extra `createHtmlDocument()` method just to get an accurate return type, when `create()` already carries the same business meaning. That is a strength of covariant return in factory APIs.

**Note:** if users are only allowed to see the `DocumentFactory` interface, the signature on the interface still returns `Document`. A generic factory/interface, or a specialized interface with covariant return, may be needed when preserving the concrete type across the abstraction is a core requirement.

## 7. Fluent APIs and builders: returning the right subtype to chain calls

Builders are an API style prone to trouble when a base class has methods returning `this` declared with the base class's return type.

Consider:

```java
class RequestBuilder {
    protected int timeoutMs = 1_000;

    public RequestBuilder timeoutMs(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("timeout must be positive");
        }
        timeoutMs = value;
        return this;
    }
}

class HttpRequestBuilder extends RequestBuilder {
    private String header = "";

    public HttpRequestBuilder header(String value) {
        header = value;
        return this;
    }
}
```

Calling:

```java
HttpRequestBuilder builder = new HttpRequestBuilder();

// builder.timeoutMs(2_000).header("application/json");
// Lỗi biên dịch: timeoutMs() được khai báo trả RequestBuilder,
// RequestBuilder không khai báo header().
```

Even though `timeoutMs` actually returns the same `HttpRequestBuilder` object at runtime, the **static type of the expression after the call** is only `RequestBuilder`.

### 7.1. Overriding with a covariant return type

```java
class HttpRequestBuilder extends RequestBuilder {
    private String header = "";

    @Override
    public HttpRequestBuilder timeoutMs(int value) {
        super.timeoutMs(value);
        return this;
    }

    public HttpRequestBuilder header(String value) {
        header = value;
        return this;
    }

    public String summary() {
        return "timeout=" + timeoutMs + ", header=" + header;
    }
}
```

Now you can use:

```java
String config = new HttpRequestBuilder()
        .timeoutMs(2_000)
        .header("application/json")
        .summary();

System.out.println(config);
// timeout=2000, header=application/json
```

In this example, the subclass's `timeoutMs` implementation **delegates back to the parent implementation** to retain validation and state updates, then returns `this` typed as `HttpRequestBuilder`. This preserves the common contract and improves ergonomics for fluent APIs.

Do not duplicate the same validation logic across multiple subclasses when it can be reused via `super`. Covariant return narrows the **type**; it does not mean rewriting all the **behavior**.

### 7.2. When to consider a generic self-type?

If there are **very many builder subclasses** that all need to override dozens of fluent methods merely to change return types, an alternative is the *self-referential generic* pattern (F-bounded polymorphism):

```java
abstract class Builder<B extends Builder<B>> {
    private boolean enabled;

    protected abstract B self();

    public B enabled(boolean value) {
        enabled = value;
        return self();
    }

    public boolean isEnabled() {
        return enabled;
    }
}

final class SqlBuilder extends Builder<SqlBuilder> {
    @Override
    protected SqlBuilder self() {
        return this;
    }

    public SqlBuilder table(String name) {
        // Thiết lập tên bảng theo hợp đồng riêng.
        return this;
    }
}
```

```java
SqlBuilder sql = new SqlBuilder()
        .enabled(true)
        .table("orders");

System.out.println(sql.isEnabled()); // true
```

This pattern avoids having every subclass override `enabled`. However, generic self-types make the abstraction more complex and require proper type-parameter conventions; it does not automatically ensure every subclass passes its own type without additional design constraints.

**Recommendation:** with one or a few subtypes, covariant overrides are usually easier to read. When a builder hierarchy is deep and has many shared fluent methods, consider a generic self-type or **composition** rather than continually duplicating overloads/overrides.

## 8. Unchanged override rules: parameters, access privileges, exceptions

Covariant return relaxes the rule only for **reference return types**. It does not allow violating other aspects of overriding.

### 8.1. Changing parameters usually creates an overload, not an override

```java
class BaseConverter {
    public Number convert(Number value) {
        return value;
    }
}

class IntegerConverter extends BaseConverter {
    // Đây KHÔNG phải override của convert(Number).
    public Integer convert(Integer value) {
        return value;
    }
}
```

The two methods differ in **parameter type**. This is an overload. If you add `@Override` before `convert(Integer)`, the compiler will reject it because it does not override any method of `BaseConverter`.

Valid override:

```java
class IntegerConverter extends BaseConverter {
    @Override
    public Integer convert(Number value) {
        return Integer.valueOf(value.intValue());
    }
}
```

`Integer` is a subtype of `Number`, while the parameter remains `Number`. Callers of `BaseConverter` can pass `Number` objects according to the contract; the subclass implementation must handle them appropriately.

In particular, **you cannot use different return types to overload two methods with the same name and parameters**:

```java
// Không thể cùng khai báo trong một class:
// Number result();
// Integer result();
```

A return type does not create an independent overload in Java source.

### 8.2. Must not reduce access level

```java
class PublicProvider {
    public Number value() {
        return 1;
    }
}

class BadProvider extends PublicProvider {
    // @Override
    // protected Integer value() { return 1; }
    // Sai: giảm public xuống protected.
}
```

When overriding a `public` method, the subclass method must remain `public`. Covariant return does not supersede accessibility rules.

### 8.3. Checked exceptions have their own rules

```java
import java.io.IOException;

class Reader {
    public Number read() throws IOException {
        return 1;
    }
}

class FastReader extends Reader {
    @Override
    public Integer read() {
        return 2;
    }
}
```

Valid: the return type is narrowed, and the subclass method **declares no checked exceptions**. However, you cannot broaden the checked-exception set in an override in a way that violates the parent contract.

### 8.4. `final`, `private`, `static`, and constructors

- `final` instance methods **cannot** be overridden.
- `private` methods are not inherited for overriding.
- A `static` method in a subclass can *hide* a parent static method under separate rules, **not instance overriding**.
- Constructors are **not** overridden and have no "covariant constructor return type".

Therefore, when speaking of covariant return types in this lesson, we are referring to **instance method overriding** and interface implementations, not merely creating a new method with the same name.

### 8.5. Use `@Override` to protect intent

Always use `@Override` on methods intended to override:

```java
class CacheStore {
    public Object find(String key) {
        return null;
    }
}

class StringStore extends CacheStore {
    @Override
    public String find(String key) {
        return "value for " + key;
    }
}
```

The compiler will catch if parameters, name, or override contract drift. This helps avoid the "thought it was overriding but actually overloaded" bug, especially when refactoring APIs.

## 9. Generics: subtype of type argument differs from subtype of the whole generic type

This is an important boundary when using covariant returns with collections.

Suppose:

```java
class Animal {
}

class Dog extends Animal {
}
```

`Dog` is a subtype of `Animal`, **but** `List<Dog>` is **not** a subtype of `List<Animal>`. Generic types in type-argument position like `List<T>` are normally **invariant**.

Invalid override example:

```java
import java.util.List;

class AnimalRepository {
    public List<Animal> findAll() {
        return List.of(new Animal());
    }
}

class DogRepository extends AnimalRepository {
    // @Override
    // public List<Dog> findAll() {
    //     return List.of(new Dog());
    // }
    // Sai: List<Dog> không thay thế được List<Animal>.
}
```

Why? If `List<Dog>` were treated as `List<Animal>`, code could attempt to add a non-`Dog` `Animal` to a list that only accepts Dogs, breaking type safety. Java forbids that subtype relationship.

### 9.1. Designing a read API with appropriate wildcards

If the parent abstraction only needs to return a list of **elements that are subtypes of Animal** and mainly serves reading, you can choose:

```java
import java.util.List;

class AnimalRepository {
    public List<? extends Animal> findAll() {
        return List.of(new Animal());
    }
}

class DogRepository extends AnimalRepository {
    @Override
    public List<Dog> findAll() {
        return List.of(new Dog());
    }
}
```

`List<Dog>` is a subtype of `List<? extends Animal>`, so the override is valid.

```java
DogRepository dogs = new DogRepository();
List<Dog> dogList = dogs.findAll();

AnimalRepository animals = dogs;
List<? extends Animal> animalList = animals.findAll();

Animal first = animalList.get(0); // Hợp lệ.
// animalList.add(new Animal());  // Không hợp lệ với wildcard extends.
```

**Trade-off:** `List<? extends Animal>` allows **reading** elements as `Animal`, but callers cannot freely add an `Animal` to the list because the compiler does not know the exact subtype. An `extends` wildcard does not make the list **immutable** by itself; it only constrains operations through that reference type.

### 9.2. When to use a generic interface instead of a wildcard?

If each repository has a **stable entity type** needed across many methods, another approach is parameterizing the abstraction with generics:

```java
import java.util.List;

interface Repository<T extends Animal> {
    List<T> findAll();

    T findFirst();
}

final class DogRepository implements Repository<Dog> {
    @Override
    public List<Dog> findAll() {
        return List.of(new Dog());
    }

    @Override
    public Dog findFirst() {
        return new Dog();
    }
}
```

`Repository<Dog>` can keep the exact `Dog` type across the entire API without casting. This is **generic type parameter design**, combinable with returning subtypes, rather than "turning `List<Dog>` into `List<Animal>`".

**Design decision:** when there is a specialized type throughout the contract, consider `Repository<T>`. When only read-only access to subtype data from a common interface is needed, `List<? extends Animal>` may be simpler. When the goal is simply a specific result on a single method, direct covariant overriding may suffice.

### 9.3. `Optional` is not automatically covariant

Similar to `List`:

```java
// Nếu cha khai báo Optional<Animal> find(),
// con KHÔNG thể override thành Optional<Dog> find().
```

A contract like `Optional<? extends Animal>` can allow returning `Optional<Dog>`, though caller ergonomics must be weighed. Do not look only at `Dog extends Animal` and conclude that every generic container holding Dog is a subtype of the container holding Animal.

## 10. Arrays also have covariance, but risks must be understood

Java allows **reference array types** to have a covariant relationship. For example, `Dog[]` is a subtype of `Animal[]`, so array return types can also be narrowed:

```java
class Animal {
}

class Dog extends Animal {
}

class AnimalSource {
    public Animal[] loadAll() {
        return new Animal[0];
    }
}

class DogSource extends AnimalSource {
    @Override
    public Dog[] loadAll() {
        return new Dog[] {new Dog()};
    }
}
```

However, array covariance carries a **runtime store check**:

```java
AnimalSource source = new DogSource();
Animal[] animals = source.loadAll(); // Object thật là Dog[].

// animals[0] = new Animal();
// Biên dịch được, nhưng ném ArrayStoreException ở runtime.
```

This is why you should not pick mutable arrays just to make covariant returns easy. If an API hands data to users without wanting them to mutate it, consider returning an appropriate collection and providing safe reading; then resolve generic invariance properly according to the rules.

Covariant return with `Dog[]` is **type-valid** but not necessarily the **best API design** if the array is shared and mutable.

## 11. Bridge methods: the compiler maintains the override contract in the JVM

In class files, JVM method descriptors contain return-type information. When Java allows overriding with a different return type, the compiler must ensure calls compiled against the base signature continue working properly.

Example:

```java
class BaseId {
    public Number id() {
        return 1;
    }
}

class IntegerId extends BaseId {
    @Override
    public Integer id() {
        return 2;
    }
}
```

A Java compiler typically generates an additional **bridge method** in `IntegerId` (alongside the actual method returning `Integer`) so calls via the signature `BaseId.id(): Number` still dispatch properly to the specialized implementation.

Bridge methods also commonly appear when handling erasure of generic overrides:

```java
interface Supplier<T> {
    T get();
}

final class StringSupplier implements Supplier<String> {
    @Override
    public String get() {
        return "ok";
    }
}
```

From Java source's perspective, users only work with `get()` returning `String`. Bridge methods are a **compiler/JVM** detail serving binary compatibility and polymorphism; there is no need to write or call them directly.

If a library uses reflection to iterate over all declared methods, it may see compiler-generated methods. APIs such as `Method.isBridge()` and `Method.isSynthetic()` help distinguish them when needed:

```java
for (java.lang.reflect.Method method
        : IntegerId.class.getDeclaredMethods()) {
    System.out.println(
        method.getName() + " return=" + method.getReturnType().getSimpleName()
        + " bridge=" + method.isBridge()
        + " synthetic=" + method.isSynthetic()
    );
}
```

The actual method count and bytecode layout may depend on the compiler, but the principle is **never assume every method returned by reflection is a method declared by the developer**.

### 11.1. Do not infer public APIs solely from bridge methods

When designing a reflection or annotation-scanning framework, have explicit criteria for picking business methods; bridges may exist to maintain dispatch between general and specific signatures. Do not register both a bridge and the real method as two distinct endpoints merely because both appear in `getDeclaredMethods()`.

Nor should you rely on the bridge model as a "trick" to overload by return type in Java code. The language still forbids declaring two methods with the same name/parameters differing only in return type.

## 12. API design benefits and cases to avoid

### 12.1. Concrete benefits

**1. Fewer casts and fewer runtime errors.**

```java
HtmlDocumentFactory factory = new HtmlDocumentFactory();
String html = factory.create().renderHtml();
```

`create()` has type `HtmlDocument` in the concrete abstraction, so the compiler validates `renderHtml()`.

**2. Expresses stronger contracts.** A `PdfReportSource` service commits to returning `PdfReport`, not merely "some kind of Report".

**3. Preserves polymorphic usage.** Consumers knowing only `ReportSource` still receive `Report` per the contract, and subclass implementations can substitute for superclass implementations when semantics are compatible.

**4. Simplifies designing builders, factories, copy methods, or transformations** when the resulting object reasonably retains a specialized type.

### 12.2. Do not force covariant return into every design

Avoid trying to narrow return types when:

- **Specialization is not guaranteed.** If `ReportSource` sometimes returns HTML and sometimes PDF, it cannot always promise `PdfReport`.
- **The subclass breaks the parent's semantics.** A matching return type cannot compensate for changing business meaning.
- **Public APIs need decoupling from implementation classes.** Returning a concrete type on a shared interface can create unnecessary coupling; keep interfaces/abstractions when callers only need common behavior.
- **The inheritance hierarchy is overly deep** and exists solely to refine return types. Consider composition or simple generic interfaces.
- **The result is a type-invariant generic container**, e.g. `List<Dog>` cannot replace `List<Animal>`; change the contract or design explicit generics.
- **The result has mutable state that should not be shared**, e.g. arrays. Covariance does not solve ownership or thread safety.

### 12.3. Refactoring public APIs requires compatibility consideration

If an API is already used by many modules, changing a return type—even if it seems like "narrowing"—can affect client code, reflection, tooling, and binary compatibility. The Java compiler often generates bridges for covariant overrides, but **that is not a license to arbitrarily change published method signatures**.

When modifying a public library:

1. Ensure return-type-substitutability between base and override.
2. Compile representative callers using both base types and subtypes.
3. Assess source/binary compatibility for the modified API version itself.
4. Test reflection/annotation frameworks against the methods.
5. Maintain contract documentation when results are narrowed.

## 13. Real-world case: format-specific receipt generation service

Suppose a system generates receipts from multiple sources:

```java
interface Receipt {
    String id();
}

final class PdfReceipt implements Receipt {
    private final String id;

    PdfReceipt(String id) {
        this.id = id;
    }

    @Override
    public String id() {
        return id;
    }

    public byte[] pdfBytes() {
        return new byte[] {37, 80, 68, 70};
    }
}

interface ReceiptService {
    Receipt create(String requestId);
}

final class PdfReceiptService implements ReceiptService {
    @Override
    public PdfReceipt create(String requestId) {
        return new PdfReceipt(requestId);
    }
}
```

With a general processing module:

```java
static String audit(ReceiptService service, String requestId) {
    return service.create(requestId).id();
}
```

With a module needing PDF data:

```java
PdfReceiptService service = new PdfReceiptService();
PdfReceipt receipt = service.create("REQ-100");
byte[] data = receipt.pdfBytes();
System.out.println(data.length); // 4
```

Here:

- `ReceiptService` does not need to know about `PdfReceipt`.
- `PdfReceiptService` offers a more specific type commitment.
- Users needing PDF-specific features use the concrete service and receive the right type.
- If `HtmlReceiptService` is added later, the `ReceiptService` contract still fits general code.

This is an example of **metadata/type contracts**, not a guarantee that the four illustrative bytes constitute a complete PDF file. In a real implementation, producing valid data remains the business layer's responsibility.

## 14. Common mistakes and how to recognize them

| Symptom | Problem | How to resolve |
| --- | --- | --- |
| Overriding `Number` with `Object` | Returning a wider type | Use the same type or a subtype |
| Overriding `int` with `long` | Primitives have no return covariance | Keep `int` or design a different method |
| Changing parameter from `Animal` to `Dog` | Usually creates an overload, not an override | Keep matching parameter; use `@Override` |
| Assuming a `Base`-typed variable calling a method gets `Derived`'s return type | Confusing static type with dynamic dispatch | Use a subtype reference or adjust abstraction design |
| Returning `List<Dog>` when base returns `List<Animal>` | Generic invariance | Use an appropriate wildcard or generic API |
| Returning `Dog[]` and letting callers mutate via `Animal[]` | Array covariance can throw `ArrayStoreException` | Control mutation/ownership; consider a collection |
| Overriding a builder without calling parent logic | Validation is skipped | Call `super` or centralize logic in one place |
| Seeing multiple methods in reflection and treating all as endpoints | Compiler-generated bridge/synthetic methods | Check `isBridge()`/`isSynthetic()` per framework goals |
| Assuming covariance guarantees the same business meaning | Types do not verify semantics | Document contracts and test subclass behavior |
| Changing return types in a public library without checking compatibility | Can break clients/API tools | Test source/binary/reflection compatibility |

## 15. Exercises and answers

### Exercise 1. Overriding rules

Which are valid overrides?

```java
class Parent {
    public Number read() {
        return 1;
    }
}

class CaseA extends Parent {
    @Override
    public Integer read() {
        return 2;
    }
}

// class CaseB extends Parent {
//     @Override
//     public Object read() { return new Object(); }
// }

// class CaseC extends Parent {
//     @Override
//     public Number read(int mode) { return mode; }
// }
```

**Answer:** `CaseA` is valid. `CaseB` is invalid because `Object` is not a subtype of `Number`. `CaseC` does not override because it adds an `int` parameter; keeping `@Override` will fail to compile.

### Exercise 2. Static type of expressions

Given:

```java
AnimalFactory factory = new DogFactory();
Animal animal = factory.create();
```

Question: Which method executes, what type is the created object, and what static type does `factory.create()` have?

**Answer:** At runtime `DogFactory.create()` is called, the actual result is a `Dog`, yet the static type of the expression through `factory` is `Animal`. To receive `Dog` directly without casting, callers use `DogFactory` (if appropriate for the API contract) or design a matching generic/specialized abstraction.

### Exercise 3. Fluent builder

Given:

```java
class BaseBuilder {
    BaseBuilder mode(String value) {
        return this;
    }
}

class CsvBuilder extends BaseBuilder {
    CsvBuilder delimiter(char value) {
        return this;
    }
}
```

Question: why does `new CsvBuilder().mode("safe").delimiter(',')` not compile? Fix it so it compiles.

**Answer:** `mode()` has return type `BaseBuilder`, which does not declare `delimiter()`. Fix:

```java
class CsvBuilder extends BaseBuilder {
    @Override
    CsvBuilder mode(String value) {
        super.mode(value);
        return this;
    }

    CsvBuilder delimiter(char value) {
        return this;
    }
}
```

In real code, place meaningful validation and state in the base or a shared component so overrides do not accidentally break the contract.

### Exercise 4. Generics and arrays

A superclass has `List<Animal> getAll()`. The subclass wants to return `List<Dog>`. Can it override directly? What if the parent changes to `List<? extends Animal> getAll()`? What if replaced with `Animal[] getAll()` and `Dog[] getAll()`?

**Answer:** `List<Dog>` does not substitute for `List<Animal>`. You can use `List<? extends Animal>` in the parent to return `List<Dog>` in the child, or design a generic `Repository<T>`. `Dog[]` is a subtype of `Animal[]`, so the array-typed override is valid, yet if callers mutate the array via `Animal[]`, an `ArrayStoreException` can occur.

### Exercise 5. Bridge methods

Why can reflection on a covariant subclass find a method with `isBridge() == true` even though only one method was declared in source code?

**Answer:** The compiler may generate a bridge to preserve polymorphic dispatch and JVM compatibility when an override's return type differs from the base signature or when generics undergo erasure. A bridge is not a distinct business operation and should generally not be registered as an independent endpoint.

### Exercise 6. Choosing a design solution

A system has three kinds of builders, each needing to retain its own fluent methods, while common configuration methods in the base return `BaseBuilder`. State two solutions and their trade-offs.

**Answer:** (1) Covariantly override the common configuration methods in each subclass: simple for a few classes, but repeats code when the hierarchy grows. (2) Use a generic self-type `Builder<B extends Builder<B>>` so common methods return `B`: avoids many overrides, but increases generic complexity. Composition can also be considered if inheritance is not truly needed.

## 16. Inheritance API design checklist

Before choosing the return type for an overriding method:

1. **Parent contract:** What general type do callers through the base/interface need to receive?
2. **Subclass guarantee:** Can the subclass implementation truly always return the declared subtype?
3. **Substitutability:** Do the result and semantics meet every expectation that base callers rely on?
4. **Caller static type:** Do concrete callers know the subtype at compile time, or do they still call through a base reference?
5. **Generics:** If returning a container, do the full types have a real subtype relationship? Are wildcards or generic parameters needed?
6. **Mutation:** If returning an array or mutable object, who owns the data and who is allowed to modify it?
7. **Proper overriding:** Are name, parameters, access privileges, exceptions, and `@Override` accurate?
8. **Fluent API:** Does returning `this` in the subtype preserve chaining and preserve base validation?
9. **Bridge/reflection:** Does the framework distinguish business methods from bridge/synthetic methods when needed?
10. **Compatibility:** Have public return-type changes been tested with existing callers?
11. **Complexity:** Is inheritance needed, or would an interface/generic/composition be simpler?
12. **Testing:** Are both subtype callers and base/interface callers tested, along with core semantics?

**Pragmatic rule:** If a subclass can offer a **stronger type guarantee without changing the method's meaning**, declare the more specific return type. That improves API ergonomics while preserving polymorphism. However, do not narrow types merely to eliminate a few casts if the price is a complex class hierarchy or an incorrect contract.

## 17. References

- [Java Language Specification 8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): definition of return-type-substitutability and method result compatibility.
- [Java Language Specification 8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): overriding requirements, including return types, access, and checked exceptions.
- [Java Language Specification 9.4.1.2 — Overriding by Instance Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1.2): rules for overridden interface methods.
- [Java Language Specification 4.10 — Subtyping](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10): subtype relationships of reference types, generics/wildcards, and arrays.
- [Java SE 25 API — `java.lang.reflect.Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `isBridge()` and `isSynthetic()` when handling methods via reflection.

**Remember:** Covariant return in Java allows **overriding a method to return a more specific reference type**, provided it is compatible with the parent contract. The compiler relies on the **static type of the receiver** to determine the call expression's type, while the JVM uses the **runtime object** to select the implementation. Leverage it for factories, copies, specialized services, and fluent APIs, while always respecting generic invariance, substitutability, and public API compatibility boundaries.
