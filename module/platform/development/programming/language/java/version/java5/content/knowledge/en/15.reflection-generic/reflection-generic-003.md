# Inspecting Generic Superclass and Interface Signatures

## 1. Why Inspect Generic Signatures Using Reflection?

Since Java 5, **generics** have allowed source code to express type constraints such as `Repository<Customer>` or `Handler<Long>`. When writing a framework, data mapping library, or type checker, we sometimes need to find out: **which superclass does a class declare it extends, which interfaces does it implement, and what generic type arguments does it pass?**

For example:

~~~java
interface Repository<T> {
}

class Customer {
}

class BaseRepository<T> implements Repository<T> {
}

class CustomerRepository extends BaseRepository<Customer> {
}
~~~

If you only call `CustomerRepository.class.getSuperclass()`, the result is the `Class` object representing `BaseRepository`; the `Customer` information is not included in that return value. To see the inheritance expression **`BaseRepository<Customer>`**, use:

~~~java
java.lang.reflect.Type parent =
    CustomerRepository.class.getGenericSuperclass();
~~~

This is the topic of the lesson **"Inspecting Generic Superclass and Interface Signatures"**, in the **Reflection generic** chapter of the **JAVA_VERSION_JAVA5** module. The main APIs (`Type`, `ParameterizedType`, `TypeVariable`, `Class.getGenericSuperclass`, and `Class.getGenericInterfaces`) were introduced in Java 5 and remain valuable in modern Java.

Objectives after this lesson:

- Distinguish `getSuperclass()` from `getGenericSuperclass()`, and `getInterfaces()` from `getGenericInterfaces()`.
- Analyze the `Type` return value instead of assuming a cast to `Class<?>`.
- Read `raw type` and `actual type arguments` in `ParameterizedType`.
- Identify `TypeVariable` when a signature still contains type parameters such as `T`, `E`.
- Understand limitations when traversing multiple inheritance levels and the impact of **type erasure**.
- Write safe, maintainable reflection code relying only on API specifications still applicable today.

## 2. Two Important API Pairs of Class

The `java.lang.Class` class provides commonly used APIs for inspecting inheritance relationships:

| API | Return Type | Data Obtained |
|---|---|---|
| `getSuperclass()` | `Class<?>` or `null` | Direct superclass, without generic arguments |
| `getGenericSuperclass()` | `Type` or `null` | Generic signature of the direct superclass |
| `getInterfaces()` | `Class<?>[]` | Direct interfaces, omitting generic argument information |
| `getGenericInterfaces()` | `Type[]` | Generic signatures of the direct interfaces |

Example:

~~~java
interface Identified<K> {
}

class CustomerRepository
        extends BaseRepository<Customer>
        implements Identified<Long> {
}
~~~

When reflecting on `CustomerRepository.class`:

~~~java
Class<?> type = CustomerRepository.class;

Class<?> rawParent = type.getSuperclass();
java.lang.reflect.Type genericParent = type.getGenericSuperclass();

Class<?>[] rawInterfaces = type.getInterfaces();
java.lang.reflect.Type[] genericInterfaces = type.getGenericInterfaces();
~~~

We can interpret the results semantically as follows:

| Call | Declaration Information |
|---|---|
| `getSuperclass()` | `BaseRepository.class` |
| `getGenericSuperclass()` | `BaseRepository<Customer>` |
| `getInterfaces()[0]` | `Identified.class` |
| `getGenericInterfaces()[0]` | `Identified<Long>` |

**"Generic" does not mean "an instantiable class."** `Type` is an interface describing a declared type. Its value can be `Class`, `ParameterizedType`, and other type representations. Therefore, you must check the actual type of `Type` before accessing specific properties.

### Each API Only Reads Direct Relationships

`CustomerRepository.class.getGenericInterfaces()` only returns the directly declared `Identified<Long>`. It **does not automatically list** `Repository<Customer>` that `CustomerRepository` inherits indirectly through `BaseRepository`.

Similarly, `getGenericSuperclass()` only reads the **single direct superclass**, and does not automatically return the entire inheritance tree. To traverse up multiple levels, we must explicitly follow the classes and interfaces.

## 3. Type Representations You May Encounter

`java.lang.reflect.Type` is the common root of several runtime type representations:

| `Type` Form | Meaning | Example |
|---|---|---|
| `Class<?>` | A regular type that does not need to carry generic arguments at the inspected position | `String`, `Object`, `Runnable` |
| `ParameterizedType` | A type with declared generic arguments | `BaseRepository<Customer>`, `Repository<T>` |
| `TypeVariable<?>` | A type variable declared by a class, interface, or method | `T`, `E` |
| `WildcardType` | A wildcard type argument | `? extends Number`, `? super Integer` |
| `GenericArrayType` | An array type with a non-reifiable generic component | `List<String>[]`, `T[]` |

When reading the **direct superclass or interface** of a valid Java declaration, the most common results are `Class<?>` or `ParameterizedType`. However, the arguments **inside** a `ParameterizedType` can further be `TypeVariable`, `WildcardType`, `GenericArrayType`, or a nested `ParameterizedType`.

Example:

~~~java
class Holder<T> {
}

class PlainHolder extends Holder<String> {
}

class NestedHolder extends Holder<java.util.List<String>> {
}
~~~

Both calls:

~~~java
java.lang.reflect.Type a =
    PlainHolder.class.getGenericSuperclass();

java.lang.reflect.Type b =
    NestedHolder.class.getGenericSuperclass();
~~~

return objects implementing `ParameterizedType`. However, the type argument of `a` is `String.class`, whereas the type argument of `b` is another `ParameterizedType` representing `List<String>`.

Therefore, **do not cast every generic argument to `Class<?>`**. Checking `instanceof` before casting is the most important requirement when working with generic reflection.

## 4. Reading a Generic Superclass with getGenericSuperclass()

Suppose we have a data storage system:

~~~java
interface Repository<T> {
}

class BaseRepository<T> implements Repository<T> {
}

class Customer {
}

class CustomerRepository extends BaseRepository<Customer> {
}
~~~

To obtain the superclass signature:

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Type parent = CustomerRepository.class.getGenericSuperclass();

if (parent instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) parent;

    Type raw = parameterized.getRawType();
    Type[] arguments = parameterized.getActualTypeArguments();

    System.out.println(raw == BaseRepository.class); // true
    System.out.println(arguments.length);             // 1
    System.out.println(arguments[0] == Customer.class); // true
}
~~~

In this snippet:

- `getRawType()` retrieves the underlying type `BaseRepository` of the expression `BaseRepository<Customer>`.
- `getActualTypeArguments()` retrieves the list of type arguments at the inheritance site. Here there is only `Customer`.
- `Customer.class` is a `Class<?>`, i.e., the concrete `Type` at this position.

Diagram:

~~~mermaid
flowchart TD
    A["CustomerRepository"] -->|getGenericSuperclass| B["BaseRepository<Customer>"]
    B -->|getRawType| C["BaseRepository.class"]
    B -->|getActualTypeArguments| D["Customer.class"]
~~~

### When the Result Is Not a ParameterizedType

If the superclass is declared without generic arguments:

~~~java
class Parent {
}

class Child extends Parent {
}
~~~

then:

~~~java
Type parent = Child.class.getGenericSuperclass();

System.out.println(parent instanceof Class<?>); // true
System.out.println(parent == Parent.class);      // true
~~~

Do not write:

~~~java
// Không an toàn với mọi lớp:
// ParameterizedType p =
//     (ParameterizedType) Child.class.getGenericSuperclass();
~~~

The cast above throws `ClassCastException` because `Parent` is a `Class<?>` in this case.

### When There Is No Superclass

~~~java
Type objectParent = Object.class.getGenericSuperclass();
System.out.println(objectParent == null); // true
~~~

`getGenericSuperclass()` also returns `null` for `Class` objects representing interfaces, primitive types, and `void`. Before processing the result, always consider the possibility of `null`.

## 5. Reading Generic Interfaces with getGenericInterfaces()

A class can implement multiple interfaces, each carrying its own generic arguments:

~~~java
interface Repository<T> {
}

interface Identified<K> {
}

class Customer {
}

class CustomerRepository
        implements Repository<Customer>, Identified<Long> {
}
~~~

Reading direct interfaces:

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Type[] interfaces =
    CustomerRepository.class.getGenericInterfaces();

for (Type item : interfaces) {
    if (item instanceof ParameterizedType) {
        ParameterizedType parameterized = (ParameterizedType) item;
        System.out.println(parameterized.getRawType());

        for (Type argument : parameterized.getActualTypeArguments()) {
            System.out.println("  Kiểu tham số: " + argument);
        }
    }
}
~~~

We obtain descriptions corresponding to `Repository<Customer>` and `Identified<Long>`. The method `getGenericInterfaces()` returns a **`Type[]` array**; each element describes a direct interface according to the source/class file declaration.

If the class does not declare `implements`, or an interface does not declare `extends` for another interface, the array may be **empty**:

~~~java
System.out.println(
    Object.class.getGenericInterfaces().length
); // 0
~~~

### An Interface Extending Another Interface

Not only classes, an `interface` itself can also have generic signatures for its **superinterfaces**:

~~~java
interface Repository<T> {
}

interface ReadOnlyRepository<E> extends Repository<E> {
}

class Customer {
}

class CustomerReadOnly implements ReadOnlyRepository<Customer> {
}
~~~

Analysis:

~~~java
Type[] direct = CustomerReadOnly.class.getGenericInterfaces();
// direct[0] biểu diễn ReadOnlyRepository<Customer>

Type[] parentOfInterface =
    ReadOnlyRepository.class.getGenericInterfaces();
// parentOfInterface[0] biểu diễn Repository<E>
~~~

`Repository<E>` in the second read still has the type variable `E`, and **has not automatically turned into `Repository<Customer>`**. This is the key point when inspecting generics across multiple levels.

### Do Not Apply getGenericSuperclass to an Interface to Find Superinterfaces

~~~java
Type superclass =
    ReadOnlyRepository.class.getGenericSuperclass();

System.out.println(superclass == null); // true
~~~

For an interface, the `extends` relationship to other interfaces is reflected by `getGenericInterfaces()`. It is not a "superclass" for `getGenericSuperclass()`.

## 6. ParameterizedType: Unpacking a Generic Expression

`java.lang.reflect.ParameterizedType` provides three main operations:

| Method | Purpose | Example in `Outer.Inner<String>` |
|---|---|---|
| `getRawType()` | Base type without type arguments | Type `Inner` |
| `getActualTypeArguments()` | The type arguments used | `String` |
| `getOwnerType()` | Enclosing type of a member type, if any | `Outer` |

An easy-to-observe example:

~~~java
class Pair<A, B> {
}

class StringIntegerPair extends Pair<String, Integer> {
}
~~~

~~~java
ParameterizedType type = (ParameterizedType)
    StringIntegerPair.class.getGenericSuperclass();

Type raw = type.getRawType();
Type[] actual = type.getActualTypeArguments();

System.out.println(raw == Pair.class);     // true
System.out.println(actual.length);          // 2
System.out.println(actual[0] == String.class);  // true
System.out.println(actual[1] == Integer.class); // true
~~~

The `actual` array preserves the **declaration order of the type parameters** of `Pair<A, B>`: `A` receives `String`, and `B` receives `Integer`.

When reading member types (nested/inner classes), `getOwnerType()` may be necessary to understand the relationship with the enclosing type. For ordinary inherited classes, the primary targets are usually `getRawType()` and `getActualTypeArguments()`. You should not assume `getOwnerType()` is always `null` or always a `Class<?>`.

### Do Not Confuse Type with the Type of a Running Object

`ParameterizedType` describes the **declared signature**. It does not mean Java directly stores the type parameter on every instance.

~~~java
java.util.List<String> a =
    new java.util.ArrayList<String>();

java.util.List<Integer> b =
    new java.util.ArrayList<Integer>();

System.out.println(a.getClass() == b.getClass()); // true
~~~

Both objects share the same runtime class `ArrayList`. From `a.getClass()` alone, we cannot deduce that the reference variable at the call site was declared as `List<String>`. This is a consequence of **type erasure**.

## 7. TypeVariable: When the Signature Still Contains T, E, K

Consider:

~~~java
interface Store<V> {
}

class GenericStore<T> implements Store<T> {
}
~~~

Call:

~~~java
Type[] interfaces = GenericStore.class.getGenericInterfaces();
ParameterizedType storeInterface =
    (ParameterizedType) interfaces[0];

Type argument = storeInterface.getActualTypeArguments()[0];
~~~

The value `argument` is neither `Class<String>` nor `Class<Object>`; it is a `TypeVariable` representing `T` declared on `GenericStore`.

~~~java
import java.lang.reflect.TypeVariable;

if (argument instanceof TypeVariable<?>) {
    TypeVariable<?> variable = (TypeVariable<?>) argument;

    System.out.println(variable.getName()); // T
    System.out.println(
        variable.getGenericDeclaration() == GenericStore.class
    ); // true
}
~~~

`getGenericDeclaration()` indicates **where the type variable was declared**: it can be a class, interface, constructor, or generic method, depending on context. This information is essential if multiple levels share the same name `T` but are **two different type variables**.

### Reading Bounds of a TypeVariable

~~~java
class BoundedStore<T extends Number & Comparable<T>> {
}
~~~

~~~java
TypeVariable<?> variable =
    BoundedStore.class.getTypeParameters()[0];

System.out.println(variable.getName()); // T

for (Type bound : variable.getBounds()) {
    System.out.println(bound);
}
~~~

The two upper bounds correspond to `Number` and `Comparable<T>`. The bound `Comparable<T>` is a `ParameterizedType`, while `Number` is a `Class<?>`.

**Distinguishing two APIs:** `Class.getTypeParameters()` reads **the type variables declared by this type itself**; `ParameterizedType.getActualTypeArguments()` reads **the type arguments in a specific generic usage expression**. These two sets of information are related but not identical.

## 8. Multiple Inheritance Levels: Reflection Does Not Substitute All Type Variables Automatically

This is the most important scenario for frameworks using generic reflection.

~~~java
import java.util.List;

interface Store<T> {
}

class BaseStore<E> implements Store<List<E>> {
}

class StringStore extends BaseStore<String> {
}
~~~

From declaration logic, `StringStore` is indirectly related to `Store<List<String>>`. However, individual reflection calls return:

~~~java
Type parent = StringStore.class.getGenericSuperclass();
// BaseStore<String>

Type[] directInterfaces = BaseStore.class.getGenericInterfaces();
// Store<List<E>>
~~~

The signature `Store<List<E>>` on `BaseStore.class` **still retains the variable `E`**. Reflection does not automatically interpret two calls into a complete `Store<List<String>>`.

To deduce the final parameter, you need to:

1. Read `StringStore extends BaseStore<String>` and build the mapping `E -> String`.
2. Read `BaseStore implements Store<List<E>>`.
3. Substitute `E` inside `List<E>` with `String`.
4. Obtain the inferred expression `Store<List<String>>`.

Example checking single-level mapping:

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.util.List;

class GenericBase<E> implements Store<List<E>> {
}

class TextStore extends GenericBase<String> {
}

// Đặt các dòng sau trong một phương thức:
ParameterizedType directParent = (ParameterizedType)
    TextStore.class.getGenericSuperclass();

Type[] concreteArguments = directParent.getActualTypeArguments();
// concreteArguments[0] là String.class

Class<?> parentClass = (Class<?>) directParent.getRawType();
TypeVariable<?>[] parameters = parentClass.getTypeParameters();
// parameters[0] là E của GenericBase

System.out.println(parameters[0].getName());    // E
System.out.println(concreteArguments[0] == String.class); // true

ParameterizedType declaredInterface = (ParameterizedType)
    GenericBase.class.getGenericInterfaces()[0];
// Store<List<E>>

ParameterizedType listArgument = (ParameterizedType)
    declaredInterface.getActualTypeArguments()[0];
// List<E>

Type variableInList = listArgument.getActualTypeArguments()[0];
// Là TypeVariable E, chưa phải String.class

System.out.println(
    variableInList.equals(parameters[0])
); // true
~~~

The code shows that **the signature preserves the type variable and its declaration source**, but obtaining the final result requires performing the substitution yourself. In this example only the mapping `E -> String` is needed. With multiple levels and multiple type variables, mappings must be maintained for each level.

~~~mermaid
flowchart TD
    A["TextStore"] -->|"extends"| B["GenericBase<String>"]
    B -->|"khai báo implements"| C["Store<List<E>>"]
    B -->|"ánh xạ E → String"| D["E = String"]
    C --> E["Thế kiểu trong List<E>"]
    D --> E
    E --> F["Store<List<String>> (kết quả suy luận)"]
~~~

**Limitation:** most standard reflection APIs describe signatures one level at a time; Java SE does not provide a single `resolveAllGenericSupertypes()` method to return every generic relationship with type variables substituted. A framework can implement its own algorithm or use a type-resolution utility suited to its ecosystem.

## 9. Type Erasure: What Can and Cannot Be Read

Java generics are typically implemented via **type erasure**. Two things must be distinguished:

**Declared signatures** can remain stored in class file metadata, so reflection returns types like `BaseStore<String>`, `Store<List<E>>`.

**Runtime objects** do not carry a separate `Class` for each generic argument, so calling `obj.getClass()` usually cannot tell whether the source variable was `List<String>` or `List<Integer>`.

| Question | Answer |
|---|---|
| Can `Child extends Parent<String>` read `String`? | Yes, via `Child.class.getGenericSuperclass()` if the generic signature is valid |
| Can `Impl implements Interface<Long>` read `Long`? | Yes, via `Impl.class.getGenericInterfaces()` |
| Does `Base<T> implements Interface<T>` return `T`? | Yes, as a `TypeVariable` |
| Can you infer the actual type of any `new ArrayList<T>()` from `getClass()`? | No |
| Does `getGenericInterfaces()` automatically list all indirect interfaces? | No |
| Does reflecting a multi-level inherited class automatically substitute all type variables? | No |

Generic signature information depends on metadata recorded by the compiler in the class file (specifically the `Signature` attribute). If a class file is transformed or loses this metadata, reflection visibility may be limited. Do not treat reflection as a way to recover arbitrary generic parameters from an object that does not retain the required declaration traces.

### Why Not Use a Class Cast to "Recover" Generics?

The following snippet loses type argument information from the API's perspective:

~~~java
Class<?> raw = TextStore.class.getSuperclass();
// GenericBase.class
~~~

Casting `Class<?>` to a generic type in source code **does not make the `String` parameter appear** inside the `Class` object. To see `GenericBase<String>`, you must read the signature via `getGenericSuperclass()` on `TextStore.class`.

## 10. WildcardType and GenericArrayType in Nested Arguments

Generic arguments are not limited to `Class<?>` or `TypeVariable`. When a superclass signature contains wildcards or generic array types, deeper handling is required.

~~~java
import java.util.List;

class TypeBox<T> {
}

class NumberListBox extends TypeBox<List<? extends Number>> {
}

class StringListArrayBox extends TypeBox<List<String>[]> {
}
~~~

### WildcardType

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;

ParameterizedType box = (ParameterizedType)
    NumberListBox.class.getGenericSuperclass();

// Đối số thứ nhất của TypeBox là List<? extends Number>.
Type nested = box.getActualTypeArguments()[0];
ParameterizedType list = (ParameterizedType) nested;

// Đối số thứ nhất của List là ? extends Number.
Type argument = list.getActualTypeArguments()[0];

if (argument instanceof WildcardType) {
    WildcardType wildcard = (WildcardType) argument;

    Type[] uppers = wildcard.getUpperBounds();
    Type[] lowers = wildcard.getLowerBounds();

    System.out.println(uppers[0] == Number.class); // true
    System.out.println(lowers.length);              // 0
}
~~~

`WildcardType.getUpperBounds()` and `getLowerBounds()` allow inspecting constraints. If the expression is `? super Integer`, there will be a corresponding lower bound. Do not treat the `?` symbol as a class name.

### GenericArrayType

~~~java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

ParameterizedType box = (ParameterizedType)
    StringListArrayBox.class.getGenericSuperclass();

Type arrayArgument = box.getActualTypeArguments()[0];

if (arrayArgument instanceof GenericArrayType) {
    GenericArrayType genericArray = (GenericArrayType) arrayArgument;

    Type component = genericArray.getGenericComponentType();
    System.out.println(component instanceof ParameterizedType); // true
}
~~~

`List<String>[]` is an array type whose component `List<String>` is non-reifiable, so reflection describes it using `GenericArrayType`. Conversely, a regular `String[]` can be represented by a `Class<?>` representing the array type.

**Technical conclusion:** reading `getActualTypeArguments()` is only the first step. When you need to fully decode a generic signature, you must recursively handle each form of `Type`.

## 11. Complete Example: Reading Superclass and Interfaces in Java 5

The following example can be saved as **`GenericSignatureDemo.java`**. It shows a parameterized superclass, a parameterized interface, and a type variable from an inherited interface.

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

public class GenericSignatureDemo {

    interface Repository<T> {
    }

    interface Identified<K> {
    }

    static class Customer {
    }

    static class BaseRepository<E> implements Repository<E> {
    }

    static class CustomerRepository
            extends BaseRepository<Customer>
            implements Identified<Long> {
    }

    private static void printDirectType(String label, Type type) {
        System.out.println(label + ": " + type);

        if (type instanceof ParameterizedType) {
            ParameterizedType parameterized =
                (ParameterizedType) type;

            System.out.println("  Kiểu gốc: " +
                parameterized.getRawType());

            Type[] arguments =
                parameterized.getActualTypeArguments();

            for (int i = 0; i < arguments.length; i++) {
                Type argument = arguments[i];

                if (argument instanceof Class<?>) {
                    System.out.println(
                        "  Đối số " + i + " là Class: " +
                        ((Class<?>) argument).getSimpleName()
                    );
                } else if (argument instanceof TypeVariable<?>) {
                    System.out.println(
                        "  Đối số " + i + " là TypeVariable: " +
                        ((TypeVariable<?>) argument).getName()
                    );
                } else {
                    System.out.println(
                        "  Đối số " + i + " là Type: " + argument
                    );
                }
            }
        } else if (type instanceof Class<?>) {
            System.out.println(
                "  Kiểu thông thường: " +
                ((Class<?>) type).getSimpleName()
            );
        }
    }

    public static void main(String[] args) {
        Class<?> target = CustomerRepository.class;

        // 1. Đọc lớp cha trực tiếp.
        Type superclass = target.getGenericSuperclass();
        if (superclass != null) {
            printDirectType("Superclass", superclass);
        }

        // 2. Đọc những giao diện được khai báo trực tiếp.
        Type[] interfaces = target.getGenericInterfaces();
        for (int i = 0; i < interfaces.length; i++) {
            printDirectType("Interface " + i, interfaces[i]);
        }

        // 3. Đọc giao diện mà BaseRepository khai báo.
        Type[] baseInterfaces =
            BaseRepository.class.getGenericInterfaces();

        for (Type type : baseInterfaces) {
            printDirectType("Base interface", type);
        }

        // 4. Kiểm tra TypeVariable E đến từ đâu.
        ParameterizedType repo = (ParameterizedType)
            baseInterfaces[0];

        Type argument = repo.getActualTypeArguments()[0];
        if (argument instanceof TypeVariable<?>) {
            TypeVariable<?> variable = (TypeVariable<?>) argument;

            System.out.println(
                variable.getGenericDeclaration() ==
                BaseRepository.class
            ); // true
        }
    }
}
~~~

Key lines in the output have corresponding content:

~~~text
Superclass: ...BaseRepository<...Customer>
  Kiểu gốc: class ...BaseRepository
  Đối số 0 là Class: Customer
Interface 0: ...Identified<java.lang.Long>
  Kiểu gốc: interface ...Identified
  Đối số 0 là Class: Long
Base interface: ...Repository<E>
  Kiểu gốc: interface ...Repository
  Đối số 0 là TypeVariable: E
true
~~~

The `...` represents the full class name prefix, which can vary depending on package name and enclosing class name at compile time. The problem does not depend on how `Type.toString()` displays names; what needs to be verified is **the `Type` kind, raw type, type arguments, and where the `TypeVariable` is declared**.

**Key takeaway:** the argument `E` in `Repository<E>` does not automatically turn into `Customer` when reading the signature on `BaseRepository.class`. The relationship `E -> Customer` is seen in `CustomerRepository extends BaseRepository<Customer>` and must be handled in multi-level resolution logic if the application actually needs it.

## 12. Common Mistakes When Reading Generic Signatures

### 12.1. Casting Directly to ParameterizedType

~~~java
class PlainParent {
}

class PlainChild extends PlainParent {
}

// Sai: getGenericSuperclass() trả về Class<PlainParent>.
// ParameterizedType type = (ParameterizedType)
//     PlainChild.class.getGenericSuperclass();
~~~

**How to handle:** check `instanceof ParameterizedType` before casting, and provide branches for `Class<?>` or `null`.

### 12.2. Assuming Every Type Argument Is a Class

~~~java
class GenericBase<T> implements Repository<T> {
}

// Đối số trong Repository<T> là TypeVariable, không phải Class.
// Class<?> argument = (Class<?>)
//     ((ParameterizedType) GenericBase.class
//         .getGenericInterfaces()[0])
//             .getActualTypeArguments()[0];
~~~

**How to handle:** keep the argument as `Type` and branch according to its actual form. In particular, arguments can be nested across multiple levels of `ParameterizedType`.

### 12.3. Using getInterfaces() and Expecting Generic Arguments

~~~java
Class<?>[] interfaces =
    CustomerRepository.class.getInterfaces();
~~~

This array contains `Class<?>` of the direct interfaces, not `Identified<Long>` in a form where arguments can be read.

**How to handle:** use `getGenericInterfaces()` when generic structure is needed.

### 12.4. Expecting getGenericInterfaces() to Return All Inherited Interfaces

~~~java
// CustomerRepository:
// extends BaseRepository<Customer>
// implements Identified<Long>

// Chỉ trả về giao diện trực tiếp Identified<Long>:
Type[] direct = CustomerRepository.class.getGenericInterfaces();
~~~

**How to handle:** traverse superclass and interface relationships, building type-variable mappings if you need the generic representation after parameter substitution.

### 12.5. Confusing Declared Signatures with the Actual Element Type of an Object

~~~java
java.util.List<String> names =
    new java.util.ArrayList<String>();

Class<?> type = names.getClass();
// type mô tả ArrayList, không mô tả riêng List<String>.
~~~

**How to handle:** distinguish *declaration* metadata from generic arguments appearing at a *use site*. If an API genuinely needs `String.class` at runtime, pass a `Class<String>` or an appropriate `Type` descriptor according to the contract, rather than guessing from the list's `getClass()`.

### 12.6. Relying on Type.toString() Strings to Resolve Types

~~~java
Type parent = CustomerRepository.class.getGenericSuperclass();
String description = parent.toString();
~~~

`description` is useful for logging but should not be parsed to make type decisions. Access the data through `ParameterizedType`, `Class<?>`, and `TypeVariable` APIs. Nested type names or string representations can vary across environments and compilation setups.

## 13. Designing a Safe Generic-Reading Helper

A pragmatic helper can focus on a common case: "reading type argument index 0 of the **direct superclass**, when it is a concrete class."

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

class GenericIntrospection {

    public static Class<?> firstConcreteSuperclassArgument(
            Class<?> child) {

        if (child == null) {
            throw new IllegalArgumentException("child không được null");
        }

        Type parent = child.getGenericSuperclass();
        if (!(parent instanceof ParameterizedType)) {
            return null;
        }

        Type[] args =
            ((ParameterizedType) parent).getActualTypeArguments();

        if (args.length == 0 || !(args[0] instanceof Class<?>)) {
            return null;
        }

        return (Class<?>) args[0];
    }
}
~~~

Usage:

~~~java
Class<?> type =
    GenericIntrospection.firstConcreteSuperclassArgument(
        CustomerRepository.class
    );

System.out.println(type == Customer.class); // true
~~~

The helper's limitations are clearly documented:

- Only reads the **direct superclass**; does not trace indirect superclasses.
- Only accepts arguments of form `Class<?>`; returns `null` when encountering a `TypeVariable`, nested `ParameterizedType`, or `GenericArrayType`.
- `null` means "unable to return a `Class<?>` from this case", **not necessarily** that the class lacks generic information.
- Does not attempt to infer arguments from `getClass()` of a generic instance.

With explicit limits, the helper does not return an incorrect result in situations the API does not yet support. If a full result such as `List<String>` is needed, keep the return type as `Type` or build a resolver with a type-variable substitution algorithm.

## 14. Practical Issues When Writing Frameworks

Systems like mappers or registries can read generic signatures to reduce manual configuration. However, the implementation must make its scope clear:

**First, there may be multiple inheritance paths.** A class has only one direct superclass, but can implement multiple interfaces and inherit additional interfaces through parent classes/interfaces. A general-purpose resolver must traverse both kinds of edges in the type graph and avoid redundant processing.

**Second, type parameters may still be unresolved.** `Class<? extends Repository<T>>` or a generic subclass can leave a `TypeVariable` behind after traversing several levels. Do not automatically default to `Object.class` as if it were always the original argument.

**Third, distinguish the raw type from the argument types.** `List<Customer>` has raw type `List.class` while carrying argument `Customer.class`. Dropping the argument can cause the system to pick the wrong serializer, mapper, or validator.

**Fourth, metadata may be incomplete or invalid.** Generic reflection can report errors such as `TypeNotPresentException`, `MalformedParameterizedTypeException`, or `GenericSignatureFormatError` if a class signature references a missing type or has an invalid signature structure. Systems reading externally compiled code should have a clear error-reporting policy.

**Fifth, reflection results describe type structure, not application logic validation.** Finding `Repository<Customer>` does not mean every object put into the repository has been validated for proper business data. Validation and type safety at system boundaries still need to be designed separately.

For learning code and small utilities, usually `getGenericSuperclass()` or `getGenericInterfaces()` along with a few `instanceof` checks is enough. Only write a multi-level resolver when there is a real requirement to handle type variables across complex inheritance.

## 15. Self-Check Exercises

### Exercise 1 — Superclass with Two Generic Arguments

Given:

~~~java
class Pair<K, V> {
}

class CodePair extends Pair<String, Integer> {
}
~~~

Question: What reflection type does `CodePair.class.getGenericSuperclass()` belong to? What are the values of `getRawType()` and `getActualTypeArguments()`?

**Answer:** the result is a `ParameterizedType`; the raw type is `Pair.class`; there are two arguments in order: `String.class`, `Integer.class`.

### Exercise 2 — Direct Interface and Indirect Interface

Given:

~~~java
interface Service<T> {
}

interface AsyncService<T> extends Service<T> {
}

class MailService implements AsyncService<String> {
}
~~~

Predict:

1. Which expression does `MailService.class.getGenericInterfaces()[0]` describe?
2. Which expression does `AsyncService.class.getGenericInterfaces()[0]` describe?
3. Does either single call above automatically return `Service<String>`?

**Answer:** respectively `AsyncService<String>`, `Service<T>`, and **no**. To deduce `Service<String>`, you must use the type variable mapping `T -> String` from the inheritance signatures.

### Exercise 3 — When Can You Not Cast to ParameterizedType?

~~~java
class PlainParent {
}

class PlainChild extends PlainParent {
}
~~~

Is `PlainChild.class.getGenericSuperclass()` a `ParameterizedType`?

**Answer:** no. It is a `Class<?>` representing `PlainParent`. Always check `instanceof` before casting.

### Exercise 4 — TypeVariable Through an Interface

~~~java
interface Store<T> {
}

class GenericStore<E> implements Store<E> {
}
~~~

Is the first element of `((ParameterizedType) GenericStore.class.getGenericInterfaces()[0]).getActualTypeArguments()` a `Class<?>` or a `TypeVariable<?>`? Where is it declared?

**Answer:** it is a `TypeVariable<?>` named `E`, declared by `GenericStore`. This can be verified with `getName()` and `getGenericDeclaration()`.

### Exercise 5 — Distinguishing Generic Signatures from Runtime Instances

~~~java
java.util.List<String> s =
    new java.util.ArrayList<String>();

java.util.List<Integer> n =
    new java.util.ArrayList<Integer>();
~~~

What is the result of `s.getClass() == n.getClass()`? Can `String.class` be recovered from `s.getClass()` solely from the generic type of variable `s`?

**Answer:** the comparison expression is `true`; `String` cannot be deduced from `getClass()` itself because generics are erased at runtime for this instance.

### Exercise 6 — Identifying Nested Generic Types

~~~java
class Box<T> {
}

class TextListBox extends Box<java.util.List<String>> {
}
~~~

Question: Is the first argument of `Box<...>` directly `Class<java.util.List>`?

**Answer:** no. That argument is a `ParameterizedType` representing `List<String>`; to get the raw type `List`, you must call `getRawType()` on that argument. Inside `List`'s arguments is `String.class`.

### Exercise 7 — Designing a Type-Reading Function

Write a method to check whether a class **directly implements the interface** `Repository<Customer>`, returning `true` only when `getRawType() == Repository.class` and the first argument equals `Customer.class`. Assume `Repository<T>` is the interface declared in the earlier examples.

**Suggested solution:**

~~~java
static boolean directlyImplementsCustomerRepository(Class<?> type) {
    for (java.lang.reflect.Type direct : type.getGenericInterfaces()) {
        if (!(direct instanceof java.lang.reflect.ParameterizedType)) {
            continue;
        }

        java.lang.reflect.ParameterizedType p =
            (java.lang.reflect.ParameterizedType) direct;

        if (p.getRawType() == Repository.class) {
            java.lang.reflect.Type[] args = p.getActualTypeArguments();
            if (args.length == 1 && args[0] == Customer.class) {
                return true;
            }
        }
    }
    return false;
}
~~~

The method only checks **directly declared interfaces**; it does not detect `Repository<Customer>` through a superclass or an intermediate superinterface. To handle indirect relationships as well, you need to traverse the type graph and substitute type variables at each level. This is an example of choosing `getGenericInterfaces()` for the `implements` relationship.

## 16. Key Takeaways

To read the **generic superclass**, use `Class.getGenericSuperclass()`. To read the **direct generic interfaces**, use `Class.getGenericInterfaces()`. The results have type `Type` or `Type[]`; `ParameterizedType` allows analyzing the **raw type** via `getRawType()` and the **type arguments** via `getActualTypeArguments()`. When an argument is still `T` or `E`, handle it as a `TypeVariable` and find its declaration site with `getGenericDeclaration()`.

Generic reflection describes signatures stored in class metadata; it does not eliminate type erasure and does not automatically substitute type parameters across all inheritance levels. In modern Java, read **a single declaration level** using standard APIs when that meets your needs; when you must track multiple levels, design a clear class/interface traversal and type-variable mapping algorithm while preserving unresolved cases.
