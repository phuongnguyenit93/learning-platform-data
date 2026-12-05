# Interaction Between Generic Overriding and Bridge Methods

## 1. Why do covariant return types relate to generics?

When building Java systems, we often start with a general interface such as `Repository<T>`, then create an implementing class for concrete data like `User`. Callers want to receive the exact `User` type without manual casting. Java allows an overriding (*override*) method to return a **more specific reference type** than the method it overrides. This mechanism is called a **covariant return type**.

Generics also support passing type information from a general contract to an implementing class. However, generic type arguments are largely removed by **type erasure** in the bytecode representation of methods. So that calls compiled against the erased signature still execute properly, the Java compiler may generate an additional **bridge method**.

This is a topic in the **Covariant Return Types** chapter of module `JAVA_VERSION_JAVA5`: generics and covariant returns are both Java 5 foundations still used in modern Java. This lesson connects three ideas:

- **Override:** a subclass or implementing class provides behavior for a supertype's contract.
- **Covariant return:** the returned result can be more specialized, provided it satisfies Java's type rules.
- **Bridge method:** a compiler-generated method aimed at preserving the overriding relationship and invocation capability via the JVM signature after erasure.

After this lesson, you will be able to read Java code with generic overrides accurately, explain why Reflection may see multiple methods seemingly sharing a name, and avoid confusing bridge methods with developer-declared overloads.

## 2. Overriding with covariant return types

Before Java 5, restrictions on return types when overriding were stricter. Covariant return allows a subclass to return a reference subtype in place of the superclass method's return type.

~~~java
class Document {
    public Document duplicate() {
        return new Document();
    }
}

class PdfDocument extends Document {
    @Override
    public PdfDocument duplicate() {
        return new PdfDocument();
    }
}
~~~

Here, `Document.duplicate()` returns `Document`, while `PdfDocument.duplicate()` returns `PdfDocument`. Because `PdfDocument extends Document`, the subclass method is a valid override.

~~~java
Document document = new PdfDocument();
Document copy = document.duplicate(); // Runtime dispatch sang PdfDocument

PdfDocument pdf = new PdfDocument();
PdfDocument pdfCopy = pdf.duplicate(); // Kiểu kết quả cụ thể hơn
~~~

In overriding methods, **the return type does not participate in overload selection in source syntax**: you cannot declare two Java methods differing only in return type with the same name and parameters. Covariance is valid only in an overriding relationship, based on the supertype's return type.

| Situation | Valid? | Reason |
| --- | --- | --- |
| Superclass returns `Document`, subclass returns `PdfDocument` | Yes | `PdfDocument` is a subtype of `Document` |
| Superclass returns `Object`, subclass returns `String` | Yes | `String` is a subtype of `Object` |
| Superclass returns `Number`, subclass returns `Integer` | Yes | `Integer` is a subtype of `Number` |
| Superclass returns `String`, subclass returns `Integer` | No | Two return types are incompatible for overriding |
| Superclass returns `int`, subclass returns `long` | No | Primitives do not use the covariant return mechanism |
| Superclass returns `void`, subclass returns a value type | No | Cannot change `void` to another return type |

Other overriding constraints remain in effect: do not narrow access privileges, do not override `final` or `static` methods, and satisfy checked-exception rules. `@Override` asks the compiler to check intent, but is not what creates covariant return types.

## 3. Generic specialization produces a concrete return type

Consider a generic contract using type `T`:

~~~java
interface Repository<T> {
    T findById(long id);
}

final class User {
    private final long id;
    private final String name;

    User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long id() {
        return id;
    }

    public String name() {
        return name;
    }
}

final class UserRepository implements Repository<User> {
    @Override
    public User findById(long id) {
        return new User(id, "alice");
    }
}
~~~

`UserRepository` implements `Repository<User>`; at the source-code type-checking level, the method to implement has result type `User`. API users can call:

~~~java
Repository<User> repository = new UserRepository();
User user = repository.findById(42L);

System.out.println(user.name()); // alice
~~~

No `(User)` cast is needed in caller source code. The compiler has checked the `Repository<User>` contract. However, **the bytecode of the `Repository<T>` interface does not carry a separate method for each value of `T`**. That is where type erasure and bridge methods become relevant.

**Distinguish two dimensions of information:**

- At the **source/generic signature** level, `Repository<User>` supplies return type `User` for calls and for override checking.
- At the **erased descriptor** level of `Repository.findById(long)`, the unbounded type variable `T` becomes `Object`.

These two representations must be compatible with each other so that calls through a `Repository<User>` variable still execute the right `UserRepository` method.

## 4. Type erasure: how do source and runtime signatures differ?

For a type parameter with no explicit upper bound, Java uses `Object` as its erasure:

~~~java
interface Repository<T> {
    T findById(long id);
}
~~~

We can visualize the erased form of the method as:

~~~java
// Minh họa chữ ký sau erasure, KHÔNG phải mã nguồn cần viết:
interface RepositoryErased {
    Object findById(long id);
}
~~~

Meanwhile, the implementing class has the method:

~~~java
// Phương thức khai báo bằng source:
public User findById(long id) {
    return new User(id, "alice");
}
~~~

At the JVM level, **a method descriptor includes the return type**. Therefore, the following two descriptors are different:

~~~text
Repository.findById   (J)Ljava/lang/Object;
UserRepository.findById (J)LUser;
~~~

`J` is the JVM notation for `long`; `LUser;` illustrates a reference to the `User` class in the same package (the actual binary name may include the package). Bytecode may contain additional generic signature metadata, but the JVM needs a method matching the descriptor of the compiled call to ensure dispatch works under the old contract.

If the implementing class only had `User findById(long)`, that descriptor would not match the interface's erased descriptor returning `Object`. The compiler can generate an appropriate **bridge** to connect the two forms.

Distinguish signatures in the **Java language** from **JVM descriptors**: Java does not allow overloading based solely on return type, yet bytecode can contain a bridge method and an implementation method with the same name, same parameters, and different return types. Application authors do not need to create these methods by hand.

## 5. The bridge mechanism: how the compiler preserves polymorphism after erasure

For `UserRepository` above, a typical Java compiler creates two methods with the same name in the bytecode of the implementing class:

~~~java
// 1) Phương thức thật do lập trình viên viết:
public User findById(long id) {
    return new User(id, "alice");
}

// 2) Hình dung bridge do compiler sinh (KHÔNG viết vào source):
public Object findById(long id) {
    return findById(id);
}
~~~

The second snippet is merely **pseudocode explaining bytecode**; these two methods cannot be declared together directly in Java source. The bridge has descriptor `(long)Object`, matching the erased form of the method in the interface. It forwards the call to the actual method returning `User`, and a `User` result is already an `Object`.

Call flow:

~~~text
Repository<User> reference
            |
            | reference.findById(42)
            v
Repository.findById(long): Object   [descriptor sau erasure]
            |
            | dispatch tới instance UserRepository
            v
UserRepository.findById(long): Object   [bridge]
            |
            | gọi phương thức triển khai
            v
UserRepository.findById(long): User     [phương thức do developer viết]
            |
            v
User instance
~~~

Consequences:

1. Polymorphic calls through the `Repository` interface still reach the right implementing class.
2. User source code `Repository<User>` still has result type `User` when the compiler checks it.
3. The implementing class can use the concrete return type `User` without forcing the developer to write an extra method returning `Object`.
4. In Reflection, both the real method and the bridge may be visible, depending on the chosen API and how the compiler generates bytecode.

**Bridges are generated when needed**; not every method with `@Override` has a bridge. The `@Override` annotation does not trigger a bridge; it only instructs the compiler to verify the override relationship.

## 6. Runnable example: observing bridges with Reflection

The example below is self-contained in `BridgeMethodDemo.java`. It uses only JDK APIs, requiring no external libraries:

~~~java
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Comparator;

public final class BridgeMethodDemo {
    interface Provider<T> {
        T provide();
    }

    static final class TextProvider implements Provider<String> {
        @Override
        public String provide() {
            return "ready";
        }
    }

    public static void main(String[] args) {
        Provider<String> provider = new TextProvider();
        System.out.println(provider.provide()); // ready

        Method[] methods = TextProvider.class.getDeclaredMethods();
        Arrays.sort(methods, Comparator.comparing(Method::toString));

        for (Method method : methods) {
            if (!method.getName().equals("provide")) {
                continue;
            }
            System.out.printf(
                    "name=%s, return=%s, bridge=%s, synthetic=%s%n",
                    method.getName(),
                    method.getReturnType().getSimpleName(),
                    method.isBridge(),
                    method.isSynthetic()
            );
        }
    }
}
~~~

A compilation with `javac` produces lines corresponding to:

~~~text
ready
name=provide, return=Object, bridge=true, synthetic=true
name=provide, return=String, bridge=false, synthetic=false
~~~

The natural listing order of `getDeclaredMethods()` is **not guaranteed**; therefore the code explicitly sorts for easier observation, and when analyzing you should rely only on the actual flags/types rather than array indices. The sorted order is also solely for display, not a behavioral contract.

Important APIs:

| Reflection API | Meaning |
| --- | --- |
| `Class.getDeclaredMethods()` | Returns methods declared in the class, including synthetic/bridge methods if present |
| `Method.isBridge()` | Identifies a method marked as bridge in bytecode |
| `Method.isSynthetic()` | Identifies a method generated by the compiler/tools outside source |
| `Method.getReturnType()` | Gets the return type represented at runtime |
| `Method.getGenericReturnType()` | Reads the return type from generic metadata if present |
| `Method.getParameterTypes()` | Reads parameter types after erasure |
| `Method.getGenericParameterTypes()` | Reads generic parameter forms if metadata is present |

A typical bridge method is also synthetic, yet **not every synthetic method is a bridge**. When you need to check specifically for a bridge, use `isBridge()` rather than inferring solely from `isSynthetic()`.

## 7. Bridges do not handle only return types: generic parameters are also erased

If a type variable `T` appears in **parameters**, the compiler may need an extra bridge to accept arguments under the erased descriptor and forward to the specialized method.

~~~java
interface Converter<T> {
    T convert(T value);
}

final class TrimConverter implements Converter<String> {
    @Override
    public String convert(String value) {
        return value.trim();
    }
}
~~~

After type erasure, the `Converter<T>` contract has the form `Object convert(Object)`. Meanwhile, the source method of `TrimConverter` is `String convert(String)`.

Imagine the bridge generated by the compiler:

~~~java
// Mã giả mô tả bridge; KHÔNG viết vào source:
public Object convert(Object value) {
    return convert((String) value);
}
~~~

The bridge performs a cast because the implementation expects a `String`. With properly generic Java code, the compiler prevents most mistyped calls:

~~~java
Converter<String> converter = new TrimConverter();
String value = converter.convert("  java  "); // "java"
~~~

If some component uses raw types, Reflection improperly, or bytecode violates the contract by passing a non-`String` argument into that bridge, the cast inside may throw `ClassCastException`. A bridge **does not turn generics into a full runtime type-checking mechanism**; it merely ensures calls under the erased descriptor are forwarded properly.

At the source level, `convert(String)` implements `Converter<String>.convert(String)` and `@Override` is valid. Do not confuse the difference between an erased descriptor and a specialized source signature with an arbitrary overload.

## 8. Type variable bounds determine the erased signature

Erasure is not always `Object`. If a type parameter has a bound, its erasure is the **erasure of its first bound**.

~~~java
abstract class NumberReader<T extends Number> {
    public abstract T read();
}

final class IntegerReader extends NumberReader<Integer> {
    @Override
    public Integer read() {
        return 42;
    }
}
~~~

In `NumberReader<T extends Number>`, `T` erases to `Number`, so the superclass method has erased return `Number`. `IntegerReader` returns `Integer`. The compiler may generate a bridge with a matching signature:

~~~java
// Mã giả mô tả bytecode của IntegerReader:
public Number read() {
    return read(); // Chuyển tiếp đến Integer read()
}
~~~

| Type variable declaration | First bound | Erased type |
| --- | --- | --- |
| `<T>` | Implicit `Object` | `Object` |
| `<T extends Number>` | `Number` | `Number` |
| `<T extends CharSequence & Comparable<T>>` | `CharSequence` | `CharSequence` |
| `<T extends Runnable & AutoCloseable>` | `Runnable` | `Runnable` |

A bound can include multiple interfaces; `getBounds()` returns the full list, whereas the erased descriptor uses the first bound. Thus, when analyzing Reflection/bridges, do not assume every generic method returns `Object`.

## 9. Covariant return may need a bridge even without generics

The `Document`/`PdfDocument` example at the start of the lesson uses no type parameters. Yet an override returning a `PdfDocument` more specific than `Document` can also cause the compiler to need a bridge to ensure a method carrying the superclass descriptor still dispatches properly at runtime.

~~~java
class BaseEvent {
    public BaseEvent copy() {
        return new BaseEvent();
    }
}

class SpecialEvent extends BaseEvent {
    @Override
    public SpecialEvent copy() {
        return new SpecialEvent();
    }
}
~~~

The superclass method has a descriptor returning `BaseEvent`, while the subclass returns `SpecialEvent`. The compiler typically generates a bridge with a descriptor returning `BaseEvent`, forwarding to `SpecialEvent copy()`.

This emphasizes: **bridges serve compatibility of compiled signatures in overriding relationships**, not merely handling generic type parameters. Do not define a bridge as "a method generated only when `<T>` is used".

Nor should you reason backward that every return-type change needs a bridge. The compiler may not need a bridge when the erased descriptor of the overriding method already matches, or in situations where the method does not actually override. Rely on `Method.isBridge()` output or actual bytecode to verify for each specific class.

## 10. Distinguishing a generic method from a method using a class's type variable

A generic method **declares its own** type parameter right before its return type:

~~~java
class GenericUtility {
    public <T> T identity(T input) {
        return input;
    }
}
~~~

The method above is independent of a generic class. After erasure, `identity` has the form `Object identity(Object)`. If a subclass writes:

~~~java
class StringUtility extends GenericUtility {
    // Đây là overload, không ghi đè phương thức generic identity(T):
    public String identity(String input) {
        return input;
    }
}
~~~

The two methods have different source parameter lists. `@Override` on `StringUtility.identity(String)` will be rejected by the compiler. A bridge cannot "patch up" a declaration that does not form a valid overriding relationship.

Conversely, a class implementing `Repository<User>` has **specialized the type variable of the interface** `Repository<T>`. The compiler can treat `User findById(long)` as a method properly implementing the contract and then generate a bridge itself if needed.

A generic method can be overridden by a compatible generic method while retaining the type parameter on the method:

~~~java
class EchoBase {
    public <T> T echo(T value) {
        return value;
    }
}

class EchoChild extends EchoBase {
    @Override
    public <T> T echo(T value) {
        return value;
    }
}
~~~

This example has the same erased types in the superclass and subclass, so it **does not automatically require a bridge just because the method has `<T>`**. To know whether a bridge is needed, examine the overriding relationship together with the descriptors after erasure.

## 11. Reflection and frameworks: why does a method name appear multiple times?

Java frameworks may scan methods to read annotations, locate handlers, build schemas, invoke plugins, or find getters. For a class implementing a generic interface, `getDeclaredMethods()` may show both:

- The real business method such as `String convert(String)`.
- The bridge method such as `Object convert(Object)` generated by the compiler.

If a scanner checks only **method names** without distinguishing bridge methods, it might:

- Register the same behavior twice, even though both methods forward to one implementation.
- Mistakenly select the method returning `Object` instead of `String` when inferring metadata.
- Read annotations in the wrong place or rely on an assumption that annotations are copied onto the bridge.
- Mistakenly invoke a bridge via Reflection with an incompatible argument and hit `ClassCastException`.

A tool analyzing an implementing class's methods can start by skipping bridges in cases where only source methods are needed:

~~~java
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

public final class MethodScanner {
    public static List<Method> userDeclaredMethods(Class<?> type) {
        List<Method> result = new ArrayList<>();
        for (Method method : type.getDeclaredMethods()) {
            if (method.isBridge() || method.isSynthetic()) {
                continue;
            }
            result.add(method);
        }
        return List.copyOf(result);
    }
}
~~~

This is a **sample scanning policy**, suitable when you only want methods declared by developers; it is not a mandatory rule for every framework. Some libraries need to correlate the bridge with the original method, especially to determine overrides, inherit annotations, or handle generic types. Simply discarding bridges without inspecting the type hierarchy may cause a scanner to lose information needed for its specific integration approach.

In particular, **do not assume source method annotations appear identically on the bridge**. Annotation copying behavior can depend on the compiler and annotation kind. Serious frameworks should identify target methods and metadata sources according to their documented rules.

### Selecting methods with Reflection

`Class.getDeclaredMethods()` guarantees no ordering. Do not pick the first element with a matching name or rely solely on `getName()` to choose the right method. When identifying a method, check parameter types, return type, `isBridge()`, `isSynthetic()`, and supertype relationships as needed. In multi-level inheritance hierarchies, there can be **multiple bridges** generated by the compiler to serve different descriptors; analysis logic should not assume each name has at most one bridge.

## 12. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`@Override` creates a bridge." | The annotation checks intent; the compiler generates bridges when needed to preserve overrides across descriptors. |
| "Once `Repository<User>` is used, the JVM stores a separate method returning `User` on the interface." | A generic interface has an erased descriptor; generic metadata serves the compiler/Reflection and does not create a separate class/method per type argument. |
| "Every generic method has a bridge." | Bridges appear only when the overriding relationship and erased descriptors require them. |
| "A bridge is an overload written by the developer." | Bridges are generated by the compiler, have the bridge flag, and are usually synthetic; you cannot declare them similarly in source. |
| "Bridges only appear when the return type is generic." | Non-generic covariant returns can also need bridges; generic parameters can create bridges requiring casts. |
| "`getDeclaredMethods()` returns only methods in source." | The API can also return synthetic/bridge methods present in the class file. |
| "Bridges completely eliminate runtime cast errors." | Bridges for methods taking parameters can perform casts; mistyped data can still lead to `ClassCastException`. |
| "Type erasure removes all generic information in the class file." | Erased descriptors lose type arguments, but generic signature metadata may exist and be read by Reflection. |
| "Looking only at the method name tells you it is an override." | You must check signatures, compatible return types, supertypes, and language rules. |
| "Having bridges means any API change is compatible." | Bridges serve specific overriding relationships; public API changes, parameter changes, and binary compatibility still require separate evaluation. |

## 13. Designing modern Java APIs based on bridge understanding

When designing or maintaining an API with generics and implementing classes:

1. **Define type-safe contracts in source:** For example `interface Loader<T> { T load(String key); }`; do not design APIs around bridge names or erased descriptors.
2. **Specialize types through supertypes:** `Loader<User>` and `User load(String)` let users receive concrete types and allow the compiler to generate bridges when needed.
3. **Mark overrides with `@Override`:** Catch signature typos early; do not drop the annotation just because you hit generics-related issues.
4. **Respect return rules:** Use compatible reference subtypes; do not expect primitive types to be handled covariantly.
5. **Understand type erasure boundaries:** When analyzing generic types via Reflection, consider `getGenericReturnType()`, `ParameterizedType`, `TypeVariable`, and supertype metadata.
6. **If writing a Reflection framework, distinguish bridge methods:** Check `isBridge()` and decide how to link back to the source method.
7. **Do not rely on non-contract bytecode details:** Bridge counts and Reflection ordering can vary by class structure and compiler; verify when needed.
8. **Assess API compatibility with real tests:** Bridges support dispatch for overriding relationships, but do not replace integration tests or binary compatibility checks when releasing libraries.

### Is performance a major issue?

A bridge is essentially just a short forwarding method, sometimes with a parameter cast. The Java runtime and JIT can optimize the call just like other methods; **you should not design away generics or covariant return types solely to avoid bridges**. If actual profiling reveals a significant cost, measure on the specific hot path before changing the API. Type safety and maintainability usually outweigh speculation about a tiny forwarding layer.

## 14. Comprehension exercises

Consider the following declarations:

~~~java
interface Source<T extends CharSequence> {
    T fetch();
}

final class TextSource implements Source<String> {
    @Override
    public String fetch() {
        return "data";
    }
}

interface Mapper<T> {
    T map(T input);
}

final class NumberMapper implements Mapper<Integer> {
    @Override
    public Integer map(Integer input) {
        return input + 1;
    }
}
~~~

**Questions:**

1. Is the erased return type of `Source<T>.fetch()` `Object` or `CharSequence`? Why?
2. What is the return type of developer-written `TextSource.fetch()`? What return type does a bridge (if compiler-generated) have?
3. What types does the erased descriptor of `Mapper<T>.map(T)` use in its parameter and return type?
4. Does the bridge of `NumberMapper.map(Integer)` need to cast the parameter at runtime? What happens if a call violating generics passes a `String` into that bridge?
5. If `TextSource` declares an additional `String fetch(int version)`, is this an override or an overload? Would `@Override` be valid on the new declaration?
6. If a Reflection scanner sees two methods named `fetch` in `TextSource`, how should it identify the user-written method?

### Suggested answers

1. `CharSequence`: `T` has an upper bound of `CharSequence`, so that is the erasure of `T`.
2. The source method is `String fetch()`; the bridge may be `CharSequence fetch()` to match `Source`'s descriptor.
3. `Mapper<T>.map(T)` has parameter type `Object` and return type `Object` after erasure.
4. Yes. The bridge needs to cast the `Object` argument to `Integer` before calling `map(Integer)`; invalid `String` data can cause a `ClassCastException`.
5. `fetch(int)` is an overload because its parameter count differs from `fetch()`. It does not override `Source`'s method, so `@Override` on this declaration will report an error.
6. Use `isBridge()`/`isSynthetic()` metadata combined with signature and return type; do not arbitrarily pick the first element. If the framework needs to recover generic contracts, it also needs to look up interfaces/supertypes.

## 15. Key Takeaways

**Covariant return** lets an overriding method return a more specific reference subtype; **generic specialization** lets a contract such as `Repository<User>` retain type information in source; and **bridge methods** connect calls using erased JVM descriptors to specialized methods written by developers. Understanding the relationship among these three mechanisms explains why programs still dispatch properly, why Reflection can list synthetic methods, and why override-signature mistakes should not be confused with bridge behavior. This knowledge continues to be useful in modern Java when using generics, collections, interfaces, Reflection frameworks, and multi-version APIs.
