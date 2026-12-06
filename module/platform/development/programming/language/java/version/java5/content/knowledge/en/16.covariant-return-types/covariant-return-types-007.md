# Restrictions Regarding Primitive Types and Checked Exceptions

## 1. Context: overriding a method does not mean arbitrarily changing its return type

Since Java 5, an overriding (*overriding*) method can return a **more specific reference type** than the return type of the method in the superclass or interface. This is a **covariant return type**, a rule still used in modern Java API design.

Example:

```java
class Document {
}

class PdfDocument extends Document {
}

class DocumentFactory {
    Document create() {
        return new Document();
    }
}

class PdfFactory extends DocumentFactory {
    @Override
    PdfDocument create() {
        return new PdfDocument();
    }
}
```

`PdfDocument` is a subtype of `Document`. Therefore, `PdfFactory.create()` can narrow the return type from `Document` to `PdfDocument`, allowing code using `PdfFactory` to know the more specific result without casting.

However, this rule **does not mean** that every Java conversion is permitted when overriding. Two restrictions that commonly cause compile errors are:

1. **Primitive** return types (`int`, `long`, `double`, ...) cannot be changed to another primitive type or wrapper class merely via widening/boxing.
2. An overriding method cannot broaden the set of **checked exceptions** in the `throws` clause of the overridden method.

This lesson belongs to the **Covariant Return Types** chapter in module `JAVA_VERSION_JAVA5`. The goal is to grasp the rules still applicable in modern Java, understand common compile errors, and design overriding methods with clear contracts.

## 2. Basic conditions for a valid overriding method

To evaluate changes to return types or exceptions, you must first accurately identify the **overriding** relationship.

```java
class Base {
    Number value() {
        return 1;
    }
}

class Derived extends Base {
    @Override
    Integer value() {
        return 2;
    }
}
```

Here:

- `Derived` extends `Base`.
- The method name and parameter list form a matching signature for overriding.
- `Integer` is a subtype of `Number`, satisfying the return type requirement.
- `@Override` asks the compiler to verify that this is truly an overriding method, avoiding typos in the name or wrong parameter lists.

**Cannot create two overloads differing only in return type:**

```java
// Không thể cùng khai báo trong một lớp:
//
// Number value() { return 1; }
// Integer value() { return 2; }
//
// Lỗi: trùng chữ ký phương thức.
```

In Java, the return type and `throws` list are not used like parameters to distinguish two overloaded methods. Before considering covariance, clearly identify which method is overriding which.

In addition to return types and `throws`, overriding must still obey other rules: not reducing access scope, not overriding a `final` instance method, and distinguishing overriding from hiding `static` methods. Those rules do not replace the two core conditions of this lesson.

## 3. Why can reference types be covariant?

Java has a **subtype** relationship among reference types. If a call site only asks to receive a `Document`, having the subclass method return a `PdfDocument` still satisfies that contract:

```java
DocumentFactory generalFactory = new PdfFactory();
Document result = generalFactory.create();

PdfFactory specificFactory = new PdfFactory();
PdfDocument pdf = specificFactory.create();
```

Both calls can execute `PdfFactory`'s implementation thanks to runtime method dispatch. Yet the **return type seen at compile time** is based on the static type of the receiver expression:

| Call expression | Static type of receiver | Static type of result |
| --- | --- | --- |
| `generalFactory.create()` | `DocumentFactory` | `Document` |
| `specificFactory.create()` | `PdfFactory` | `PdfDocument` |

The same implementation is called at runtime, but the compiler determines the result type from the method declaration accessible on the static type. Thus, the following line is invalid without a cast or a variable of an appropriate static type:

```java
// Không biên dịch: kết quả có kiểu tĩnh Document.
// PdfDocument pdf = generalFactory.create();
```

If you need to access `PdfDocument`'s API, use a receiver with an appropriate static type, or redesign the contract so callers receive the desired type. Only cast when you have a solid guarantee about the runtime value.

### 3.1. Returning a subtype must still be a compatible type

Valid:

```java
class Animal {}
class Dog extends Animal {}

class AnimalProvider {
    Animal get() { return new Animal(); }
}

class DogProvider extends AnimalProvider {
    @Override
    Dog get() { return new Dog(); }
}
```

Invalid when the superclass method returns `Dog` but the override returns `Cat`, even though both extend `Animal`:

```java
class Cat extends Animal {}

class OriginalDogProvider {
    Dog get() { return new Dog(); }
}

// Đoạn minh họa lỗi, không đưa vào chương trình biên dịch:
// class CatProvider extends OriginalDogProvider {
//     @Override
//     Cat get() { return new Cat(); } // Lỗi kiểu trả về không tương thích.
// }
```

The subtype must be compatible with the **specific return type of the overridden method**, not merely with a common ancestor.

### 3.2. Generics and raw types

In generic APIs, the Java Language Specification uses the concept of **return-type-substitutability**. The normal covariant reference case is that the subclass method's return type is an appropriate subtype of the superclass method's return type after applying any necessary type substitutions.

The full rule also includes compatibility cases supporting generic/raw-type code with `unchecked` warnings. Do not interpret "covariant return type" as a license to force any `List<A>` into `List<B>`: Java generics are normally **invariant** in their type arguments.

Example:

```java
import java.util.List;

class Names {
    List<CharSequence> getNames() {
        return java.util.Collections.emptyList();
    }
}

// Không hợp lệ nếu thay bằng một override trả List<String>:
// List<String> không phải kiểu con của List<CharSequence>.
```

Whereas the following example is valid because `ArrayList<String>` is a subtype of `List<String>`:

```java
class StringNames {
    List<String> getNames() {
        return java.util.Collections.emptyList();
    }
}

class MutableStringNames extends StringNames {
    @Override
    java.util.ArrayList<String> getNames() {
        return new java.util.ArrayList<>();
    }
}
```

When analyzing generic overrides, inspect the **full return type including generic arguments**, not just the raw class name.

## 4. Restriction number one: primitive types do not support covariant returns

Suppose a superclass declares:

```java
class Counter {
    int count() {
        return 10;
    }
}
```

An overriding method must continue declaring the **same primitive type `int`**:

```java
class FixedCounter extends Counter {
    @Override
    int count() {
        return 20;
    }
}
```

You cannot replace `int` with `long` even though Java allows converting `int` to `long` when assigning values or passing arguments:

```java
// Lỗi biên dịch: kiểu trả về long không tương thích với int.
//
// class LongCounter extends Counter {
//     @Override
//     long count() { return 20L; }
// }
```

Similarly, you cannot use boxing to replace `int` with `Integer`:

```java
// Lỗi biên dịch: kiểu trả về Integer không tương thích với int.
//
// class BoxedCounter extends Counter {
//     @Override
//     Integer count() { return Integer.valueOf(20); }
// }
```

### 4.1. Comparison table of easily confused conversions

Suppose the superclass method has the return type in the first column and the subclass method changes only the **return type**, keeping the signature required for overriding.

| Superclass return type | Subclass return type | Valid? | Reason |
| --- | --- | --- | --- |
| `int` | `int` | Yes | Same primitive type |
| `int` | `long` | No | Primitive widening is not covariant return |
| `long` | `int` | No | Primitive narrowing does not apply either |
| `int` | `Integer` | No | Boxing does not establish return-type-substitutability |
| `Integer` | `int` | No | Unboxing does not apply to override return types |
| `Number` | `Integer` | Yes | `Integer` is a subtype of `Number` |
| `Object` | `String` | Yes | `String` is a subtype of `Object` |
| `void` | `void` | Yes | Same non-value-returning declaration |
| `void` | `String` | No | Cannot replace a `void` method with a value-returning method |
| `Object` | `void` | No | Cannot drop the result when the contract requires a reference type |

**Distinguish invocation/body from overriding:** a method declared to return `long` can `return` an expression of type `int` via primitive widening:

```java
static long widenedResult() {
    int value = 10;
    return value; // Hợp lệ trong câu lệnh return của chính phương thức này.
}
```

That **does not** permit overriding a method declared `int` with a method declared `long`. Converting an expression in `return` and the validity of the **return type in an overriding signature** are two different questions.

Similarly, a method declared to return `int` can still unbox an `Integer` value in a `return` statement, provided the return type on the override signature remains `int`:

```java
class BoxedValueCounter extends Counter {
    @Override
    int count() {
        Integer boxed = Integer.valueOf(20);
        return boxed; // Unboxing trong biểu thức return, không đổi chữ ký.
    }
}
```

### 4.2. Arrays are still reference types

Java arrays are **reference objects**, not primitive types. Therefore, some array return types can be covariant:

```java
class BaseStore {
    Number[] values() {
        return new Number[] {1, 2};
    }
}

class IntegerStore extends BaseStore {
    @Override
    Integer[] values() {
        return new Integer[] {1, 2};
    }
}
```

`Integer[]` is a subtype of `Number[]` under the covariance rule for **reference arrays**. However, if a `Number[]` reference is used to assign an incompatible element into an actual `Integer[]` array, the program can throw `ArrayStoreException`:

```java
Number[] values = new Integer[] {1, 2};
// values[0] = 3.14; // ArrayStoreException khi chạy.
```

Conversely, `int[]` is **not** a subtype of `long[]`; primitive elements do not participate in array covariance. Although `int[]` is an object and can be returned when a superclass method declares `Object`, that does not make `int` a subtype of `long`.

## 5. Restriction number two: controlling checked exceptions in throws

An overriding method can **narrow or omit** checked exceptions declared by the superclass method, but cannot add broader or unrelated checked exceptions.

Example:

```java
import java.io.FileNotFoundException;
import java.io.IOException;

class DocumentReader {
    Document read(String id) throws IOException {
        return new Document();
    }
}

class PdfReader extends DocumentReader {
    @Override
    PdfDocument read(String id) throws FileNotFoundException {
        if (id == null) {
            throw new FileNotFoundException("Thiếu id");
        }
        return new PdfDocument();
    }
}
```

This is a valid override in **both contract dimensions**:

- `PdfDocument` is a subtype of `Document` ⇒ covariant return type.
- `FileNotFoundException` is a subtype of `IOException` ⇒ narrower declared checked exception.

This protects code working through a superclass-typed variable: that code expects `Document` and is already prepared to handle `IOException`. The subclass method does not expose callers to a checked exception broader than the original contract.

### 5.1. Valid and invalid throws variations

Suppose:

```java
class BaseReader {
    Object load() throws IOException {
        return new Object();
    }
}
```

| Declaration in override | Valid? | Explanation |
| --- | --- | --- |
| `String load() throws IOException` | Yes | Returns `String`, keeps same checked exception |
| `String load() throws FileNotFoundException` | Yes | Narrower checked exception |
| `String load()` | Yes | Declares no checked exceptions |
| `String load() throws RuntimeException` | Yes | Unchecked exceptions are not restricted like checked ones |
| `String load() throws Exception` | No | `Exception` is broader than `IOException` |
| `String load() throws java.sql.SQLException` | No | Checked exception is not a subtype of `IOException` |

The core rule here inspects **checked exceptions** in the `throws` declaration, not the message text or whether the exception actually occurs on every call.

If a superclass method **declares no checked exceptions**, the subclass method cannot add a checked exception in `throws` either:

```java
class FastReader {
    String read() {
        return "ok";
    }
}

// Không hợp lệ:
// class RemoteReader extends FastReader {
//     @Override
//     String read() throws IOException { return "remote"; }
// }
```

If the implementation needs to call an operation that can throw `IOException`, it must handle it inside the method, wrap/translate it into an unchecked exception fitting the contract (when justified), or redesign the base interface if you have permission to change the API. Do not add a checked exception solely on the override.

### 5.2. Unchecked exceptions do not face the same restriction

`RuntimeException` and its subclasses are unchecked exceptions; similarly for `Error` and its subclasses. They may appear in an override's `throws` declaration even if the superclass does not declare them:

```java
class StrictReader extends FastReader {
    @Override
    String read() throws IllegalStateException {
        throw new IllegalStateException("Nguồn chưa sẵn sàng");
    }
}
```

Being permitted **does not mean you should throw unchecked exceptions arbitrarily**. Distinguish programming bugs, invalid states, and recoverable errors; document exception contracts clearly in API docs and test important cases.

### 5.3. Multiple checked exceptions

A superclass method may declare multiple checked exceptions:

```java
import java.io.IOException;
import java.text.ParseException;

class Importer {
    Object importData() throws IOException, ParseException {
        return new Object();
    }
}
```

An override may continue declaring a group of checked exceptions compatible with the permitted types, for example:

```java
class CsvImporter extends Importer {
    @Override
    String importData() throws java.io.FileNotFoundException {
        return "ok";
    }
}
```

`FileNotFoundException` is a subtype of `IOException`, so omitting `ParseException` is still valid. However, declaring `SQLException` as a new, unrelated checked exception will be rejected.

When type variables, generic declarations, and complex inheritance are involved, the JLS applies rules regarding *erasure*, type variables, and exception substitutability. For ordinary APIs, the practical rule remains: **every new checked exception on an override must be compatible with a checked exception allowed by the overridden contract**.

## 6. Two rules checked independently

Return type and `throws` are **two separately checked conditions**. Satisfying one does not automatically satisfy the other.

Suppose:

```java
class BaseService {
    Number execute() throws IOException {
        return 1;
    }
}
```

The following declarations show the difference:

```java
class GoodService extends BaseService {
    @Override
    Integer execute() throws java.io.FileNotFoundException {
        return 2;
    }
}

// Sai throws:
// class BadThrowsService extends BaseService {
//     @Override
//     Integer execute() throws Exception { return 2; }
// }

// Sai return:
// class BadReturnService extends BaseService {
//     @Override
//     String execute() throws java.io.FileNotFoundException { return "x"; }
// }
```

`BadThrowsService` has a valid return type but an invalid checked exception. `BadReturnService` has a narrower checked exception, yet `String` is not a subtype of `Number`.

In particular, the `throws` clause **does not affect overload resolution**; two methods with the same name and parameter list cannot coexist in a class merely because they declare different exceptions:

```java
// Không thể đồng thời định nghĩa:
// Object execute() throws IOException;
// Object execute() throws ParseException;
// Cùng chữ ký execute().
```

## 7. Complete Java example: return type and exceptions by static type

Create the file `CovariantReturnThrowsDemo.java`. The following program uses Java 5 features still appropriate in modern Java, with no external library dependencies:

```java
import java.io.FileNotFoundException;
import java.io.IOException;

public class CovariantReturnThrowsDemo {

    static class Document {
        private final String id;

        Document(String id) {
            this.id = id;
        }

        String getId() {
            return id;
        }
    }

    static final class PdfDocument extends Document {
        PdfDocument(String id) {
            super(id);
        }

        String render() {
            return "PDF:" + getId();
        }
    }

    static class Repository {
        Document find(String id) throws IOException {
            if (id == null) {
                throw new IOException("Thiếu id");
            }
            return new Document(id);
        }
    }

    static final class PdfRepository extends Repository {
        @Override
        PdfDocument find(String id) throws FileNotFoundException {
            if (id == null || id.length() == 0) {
                throw new FileNotFoundException("Không tìm thấy id");
            }
            return new PdfDocument(id);
        }
    }

    public static void main(String[] args) {
        PdfRepository specific = new PdfRepository();
        Repository general = specific;

        try {
            // Dựa trên Repository: kiểu biên dịch là Document,
            // checked exception được công bố là IOException.
            Document result = general.find("doc-1");
            System.out.println("general=" + result.getClass().getSimpleName());
        } catch (IOException ex) {
            System.out.println("generalError=" + ex.getClass().getSimpleName());
        }

        try {
            // Dựa trên PdfRepository: kiểu biên dịch là PdfDocument,
            // checked exception được công bố là FileNotFoundException.
            PdfDocument result = specific.find("doc-2");
            System.out.println("specific=" + result.render());
        } catch (FileNotFoundException ex) {
            System.out.println("specificError=" + ex.getClass().getSimpleName());
        }

        try {
            specific.find("");
        } catch (FileNotFoundException ex) {
            System.out.println("missing=" + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac CovariantReturnThrowsDemo.java
java CovariantReturnThrowsDemo
```

Expected output:

```text
general=PdfDocument
specific=PDF:doc-2
missing=FileNotFoundException
```

**Exact explanation:**

1. `general` has static type `Repository`, so `general.find(...)` has a compiler-known result type of `Document`, and the call site must account for `IOException`.
2. The actual receiver object is `PdfRepository`, so `PdfRepository.find(...)`'s implementation runs at runtime and creates a `PdfDocument`.
3. `specific` has static type `PdfRepository`, so callers can use `PdfDocument.render()` directly, and the visible `throws` contract is narrowed to `FileNotFoundException`.
4. When `id` is empty, the subclass method throws a checked exception narrower than the exception declared by the superclass.
5. If `general` is used to call the method without catching or declaring `IOException`, the compiler will report an error even though at runtime it is guaranteed to be a `PdfRepository` in this example.

Therefore, the **signature visible at compile time** and the **actual implementation invoked at runtime** must be analyzed separately.

## 8. Interfaces and multiple contracts with the same name

The same rules apply when a class implements (`implements`) interfaces. In Java, methods implementing an interface must usually be `public` because interface methods are normally publicly declared.

```java
import java.io.FileNotFoundException;
import java.io.IOException;

interface GeneralLookup {
    Number lookup() throws IOException;
}

interface SpecificLookup {
    Integer lookup() throws FileNotFoundException;
}

final class CombinedLookup implements GeneralLookup, SpecificLookup {
    @Override
    public Integer lookup() throws FileNotFoundException {
        return 100;
    }
}
```

`CombinedLookup.lookup()` satisfies both contracts:

- `Integer` can be used in place of `Number`, and matches `Integer` exactly.
- `FileNotFoundException` is a checked exception compatible with `IOException` in `GeneralLookup` and matches `SpecificLookup`'s declaration.

Conversely, declaring `throws IOException` for `CombinedLookup.lookup()` would fail to satisfy `SpecificLookup`'s narrower contract. When implementing multiple interfaces with corresponding methods, the override must simultaneously satisfy **every inherited contract**, not just one interface you happen to look at first.

Nor can you combine two **mutually non-substitutable** reference return types into a valid override merely by adding exceptions or casting inside the method body. The interface design must be adjusted if they require conflicting contracts.

## 9. Connection to generics, bridge methods, and API compatibility

### 9.1. Generics can help keep return types specific

Example:

```java
import java.io.IOException;

interface Factory<T> {
    T create() throws IOException;
}

final class User {
    final String name;

    User(String name) {
        this.name = name;
    }
}

final class UserFactory implements Factory<User> {
    @Override
    public User create() {
        return new User("Lan");
    }
}
```

With `Factory<User>`, the contract return type after substituting `T` is `User`. The `create()` implementation returns `User` and does not need to declare any checked exceptions. In real-world code, generics often help factory or repository APIs preserve the data type callers desire.

Do not confuse this with generic type arguments always existing on each instance at runtime: Java still has type erasure and the compiler may generate helper code to keep calls compatible.

### 9.2. Why does Reflection sometimes see a bridge method?

When an overriding method changes a reference return type, the binary signature in the JVM may need compatibility with calls compiled against the superclass type. The Java compiler may generate a **bridge method** (*synthetic method*) to preserve overriding behavior after erasure or with covariant return types.

For example, `Base.value(): Number` and `Derived.value(): Integer` above can lead to a bridge in `Derived`'s `.class` file. When scanning `Class.getDeclaredMethods()` in reflection tools, pay attention to `Method.isBridge()` and `Method.isSynthetic()` so you do not treat compiler-generated methods as independent business APIs.

Bridge methods do not allow developers to manually write two Java overloads differing only in return type. This is a compiler compatibility detail, not a new form of overloading.

### 9.3. Changing a superclass contract is an impactful change

Changing a superclass method from returning `Document` to returning `PdfDocument`, or from `throws IOException` to another declaration, may require subclass source code and call sites to recompile, update exception handling, or adjust how results are used.

When developing libraries, consider both **source compatibility** and **binary compatibility**, especially if plugins or components are compiled at different times. Do not treat a signature change as safe just because types look close in the inheritance tree.

## 10. Common errors and how to fix them

| Error | Symptom | How to resolve |
| --- | --- | --- |
| Overriding `int` with `long` | Incompatible return type error | Keep `int`, or change parent contract when truly needed |
| Overriding `int` with `Integer` | Error even though boxing is common in expressions | Keep the same primitive type in the signature |
| Overriding `void` with `String` | Return type error | Use `void` or design a different API |
| Overriding `List<Number>` with `List<Integer>` | Error due to generic invariance | Use a return type compatible with the contract or appropriate generic design |
| Parent `throws IOException`, child `throws Exception` | Broadened checked exception error | Keep `IOException` or narrow with a subtype |
| Parent declares no checked exception, child adds `IOException` | Disallowed checked exception error | Catch/handle internally or change the base contract |
| Catching only `FileNotFoundException` when calling through `Repository` | Static `IOException` not fully handled | Catch/declare `IOException` for calls through the superclass type |
| Treating `throws` as part of distinguishing overloads | Duplicate signature declaration error | Choose a different method name or change the parameter list |
| Forgetting `@Override` | May accidentally create an overload instead of an override | Add `@Override` on methods intended to override |

### 10.1. Step-by-step error-checking technique

When an override reports an error, check:

1. **Does the method to override exist?** Inspect name, parameters, inheritance relationship, and access scope.
2. **Is the return type primitive, `void`, or reference?** Primitives/`void` must match exactly; reference types must satisfy return-type-substitutability.
3. **If generic, are the type arguments compatible?** Do not infer from the raw class that all type arguments are compatible.
4. **Were any checked exceptions added?** Compare each checked exception against the overridden method's contract.
5. **Are multiple interfaces/superclasses involved?** All inherited contracts must be satisfied.
6. **What variable type does the call site use?** The return type and checked exceptions visible from a call are determined by the declaration accessible on the static type.

## 11. Self-check exercises

Given the declarations:

```java
import java.io.IOException;
import java.io.FileNotFoundException;

class Result {}
class DetailedResult extends Result {}

class BaseProcessor {
    Result run() throws IOException {
        return new Result();
    }

    int count() {
        return 0;
    }

    void reset() {
    }
}
```

Determine whether each of the following overrides is valid. Each example assumes a **separate** subclass of `BaseProcessor`:

```java
// (1)
@Override
DetailedResult run() throws FileNotFoundException {
    return new DetailedResult();
}

// (2)
@Override
DetailedResult run() throws Exception {
    return new DetailedResult();
}

// (3)
@Override
String run() throws IOException {
    return "ok";
}

// (4)
@Override
long count() {
    return 1L;
}

// (5)
@Override
Integer count() {
    return Integer.valueOf(1);
}

// (6)
@Override
void reset() {
}

// (7)
@Override
String reset() {
    return "done";
}

// (8)
@Override
DetailedResult run() {
    return new DetailedResult();
}
```

**Follow-up question:** with a variable `BaseProcessor processor` referencing a subclass object that has override (1), if you call `processor.run()`, what is the result type at compile time and which checked exception must be handled?

**Answers:**

1. **Valid.** `DetailedResult` is a subtype of `Result`, and `FileNotFoundException` is a subtype of `IOException`.
2. **Invalid.** The return type is right, but `Exception` is broader than `IOException`.
3. **Invalid.** `String` is not a subtype of `Result`; exceptions cannot rescue a wrong return type.
4. **Invalid.** `int` cannot be replaced with `long` in an override return type.
5. **Invalid.** Boxing cannot be used to change `int` to `Integer` in an override signature.
6. **Valid.** `void` is kept unchanged, with no checked exceptions added.
7. **Invalid.** Cannot change `void` to `String` in an override.
8. **Valid.** More specific return type and no checked exceptions declared.

For the call `processor.run()`, the compiler still sees the result type as `Result` and the checked exception that may need handling as `IOException`, because the receiver has static type `BaseProcessor`.

## 12. References

- [JLS 8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): return types and the return-type-substitutability concept.
- [JLS 8.4.6 — Method Throws](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.6): exception declarations in methods.
- [JLS 8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): return type and checked exception conditions when overriding.
- [JLS 9.4.1 — Inheritance and Overriding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1): interface method contracts and inheritance conditions.
- [Java SE API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `isBridge()` and `isSynthetic()` when inspecting reflection methods.

**Remember:** covariant return applies to **compatible reference types**, not primitive widening or boxing/unboxing. `void` must be kept unchanged when overriding. For checked exceptions, a subclass method may only keep, narrow, or omit declarations compared to the parent contract; unchecked exceptions are not restricted in the same way. Check both return type and `throws`, because two independent conditions determine whether an override is valid.
