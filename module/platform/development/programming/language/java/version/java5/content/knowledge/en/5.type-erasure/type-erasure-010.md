# Restrictions on Generic Classes Extending Throwable

## 1. Why does Java forbid declaring generic exception classes?

**Type erasure** is the foundational mechanism of generics since **Java 5**: the compiler uses type parameters to check source code, and then most generic type information no longer remains independently distinguishable types at runtime. This helps Java maintain compatibility with class hierarchies and bytecode existing prior to Java 5, yet brings along certain restrictions.

An important restriction: **a generic class cannot be a direct or indirect subclass of `java.lang.Throwable`**. The rule applies to both checked exceptions and unchecked exceptions.

```java
// Không biên dịch: generic class không được extends Throwable.
class DataException<T> extends Exception {
    private final T data;

    DataException(T data) {
        this.data = data;
    }
}

// Cũng không biên dịch:
class ServiceFailure<T> extends RuntimeException {
}
```

Java handles `catch` based on the **actual runtime class of the exception object**. A parameterized exception class like `DataException<String>` and `DataException<Integer>` would not become two distinct runtime classes after type erasure. Therefore, the exception-catching mechanism could not distinguish them by type argument `String` or `Integer`.

What needs to be firmly grasped is the **scope of the prohibition**:

- You cannot declare **a class itself as generic** and have it extend `Throwable`/`Exception`/`RuntimeException`/`Error`.
- You can still declare a **non-generic exception class**, with regular constructors and methods or **generic methods** when genuinely useful.
- You can still use a subtype of `Throwable` as a **type argument** in collections, data holder classes, or generic methods.
- You can still write `throws E` and `throw error` when `E` is a suitable type parameter with an upper bound of `Throwable`; `catch (E error)` alone is forbidden.

This lesson focuses on the rules still applicable in modern Java and how to design type-safe APIs. There is no need to work around the rules using raw types or unchecked casts.

## 2. Review of the `Throwable` hierarchy and checked exceptions

`Throwable` is the root class of objects that Java can throw with `throw` and handle in `catch`. The two familiar branches are `Exception` and `Error`:

```text
java.lang.Throwable
  ├── java.lang.Error
  │     └── ... (unchecked)
  └── java.lang.Exception
        ├── java.lang.RuntimeException
        │     └── ... (unchecked)
        └── ... (checked, ví dụ IOException, SQLException)
```

| Category | Examples | Compile-time checking |
| --- | --- | --- |
| **Checked exception** | `IOException`, `SQLException`, appropriate subclasses of `Exception` | Must be caught or declared in `throws` when possibly thrown. |
| **Unchecked exception** | `RuntimeException` and its subclasses, `Error` and its subclasses | Not required to be declared or caught under checked-exception rules. |
| **Related generic types** | `List<IOException>`, `Class<? extends Throwable>` | Valid if the generic type is used properly, because `List` and `Class` themselves are not exception classes. |

More precisely, subtypes of `Throwable` that do **not** belong to `RuntimeException` or `Error` are considered checked exceptions; a class directly extending `Throwable` is also subject to checked-exception rules. In ordinary application design, create checked exceptions by extending `Exception` and create unchecked exceptions via `RuntimeException` when fitting the error contract.

The checked/unchecked distinction **does not change the ban on generic Throwables**:

```java
// Sai: generic checked exception.
class CheckedFailure<T> extends Exception { }

// Sai: generic unchecked exception.
class UncheckedFailure<T> extends RuntimeException { }

// Sai: generic class kế thừa gián tiếp Throwable.
class BaseFailure extends Exception { }
class DetailedFailure<T> extends BaseFailure { }
```

The last case is still forbidden because `DetailedFailure<T>` is an **indirect subclass of `Throwable`**.

## 3. Relationship with type erasure and the `catch` mechanism

### 3.1. How does type erasure work?

Consider a valid generic class:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T getValue() {
        return value;
    }
}

Box<String> text = new Box<String>("hello");
Box<Integer> count = new Box<Integer>(42);
```

At runtime, `Box<String>` and `Box<Integer>` **are both based on one class `Box`**; there are no two separate JVM classes corresponding to the two specializations. With type parameter `T` having no explicit bound, the erasure of `T` is `Object`. The compiler inserts necessary type conversions at usage sites when applying generics.

```java
// Hai biểu thức class sau có cùng kết quả:
System.out.println(text.getClass() == count.getClass()); // true
```

**Note:** Part of a generic declaration may still appear in metadata readable by reflection; that **does not create separate runtime classes** for `Box<String>` and `Box<Integer>`. Type erasure does not mean the JVM never stores generic signature metadata.

### 3.2. Why is this especially important for exceptions?

Java uses the concrete exception class type to determine the `catch` branch:

```java
try {
    throw new java.io.IOException("Không đọc được tệp");
} catch (java.io.IOException ex) {
    System.out.println("Lỗi I/O: " + ex.getMessage());
} catch (Exception ex) {
    System.out.println("Lỗi khác: " + ex.getMessage());
}
```

`catch (IOException ex)` checks the **actual class type** of the thrown exception. If Java allowed generic exceptions, the following idea would not have enough runtime information to operate as two distinct exception types:

```java
// Ví dụ GIẢ ĐỊNH, toàn bộ kiểu DataException<T> đã bị Java cấm:
// try {
//     ...
// } catch (DataException<String> ex) {
//     ...
// } catch (DataException<Integer> ex) {
//     ...
// }
```

The two type arguments in the hypothetical example do not create two distinct runtime classes for `catch` to choose between. The rule in the Java Language Specification **forbids generic classes from extending `Throwable` right at declaration**, instead of letting applications create cases of exception discrimination by type without safety guarantees.

## 4. Syntax rules: what is forbidden, what is valid?

| Code or construct | Valid? | Reason |
| --- | --- | --- |
| `class MyException<T> extends Exception` | **No** | A generic class cannot be a subclass of `Throwable`. |
| `class MyError<T> extends Error` | **No** | The ban also applies to the `Error` branch. |
| `class MyException extends Exception` | **Yes** | Non-generic exception class. |
| `class Container<E extends Exception>` | **Yes** | `Container` is a normal generic class; parameter `E` is merely type-bounded. |
| `List<IOException> errors` | **Yes** | Generic list holding exceptions as data. |
| `Class<? extends Throwable> kind` | **Yes** | Token describing a subclass of `Throwable`. |
| `catch (E ex)` with `<E extends Exception>` | **No** | A type parameter cannot be used as the type of a `catch` parameter. |
| `catch (IOException ex)` | **Yes** | `IOException` is a concrete exception class. |
| `<E extends Exception> void fail(E ex) throws E` | **Yes** | Type variables are allowed in `throws` if appropriately bounded. |
| `throw ex;` when variable `ex` has type `E extends Throwable` | **Yes** | Throws the actual exception object; still subject to checked-exception rules. |
| `new E()` with `E extends Exception` | **No** | Cannot instantiate an object directly from a type variable after type erasure. |

What must be distinguished is a **generic exception class** versus an **exception passed as a generically typed value**. The former is invalid; the latter is a valid, useful technique supported since Java 5.

## 5. `catch (E ex)` is forbidden, even when `E extends Exception`

A type variable like `E` does not represent a concrete runtime exception class for the `catch` mechanism to use. Therefore, the following snippet cannot compile:

```java
// Đoạn CỐ Ý SAI: không dùng nguyên văn trong ứng dụng.
public static <E extends Exception> void handle(E failure) throws E {
    try {
        throw failure;
    } catch (E ex) { // Lỗi: không được catch bằng type variable.
        System.out.println(ex.getMessage());
    }
}
```

Instead, catch a **concrete exception class** or an appropriate superclass:

```java
public static <E extends Exception> void logAsException(E failure) {
    try {
        throw failure;
    } catch (Exception ex) {
        System.out.println("Lỗi: " + ex.getMessage());
    }
}
```

Here `catch (Exception ex)` is valid because `Exception` is a concrete class recognized by the JVM. Inside the `catch` body, the static type of `ex` is `Exception`; if concrete subclasses need to be distinguished, you can use explicit `catch` branches, `instanceof` with a concrete class, or `Class<E>` when passing the type into a general method.

**Do not interpret `catch (Exception ex)` as a way to preserve type `E`**: it has shifted to general handling for `Exception`. If the goal is **preserving the checked exception type** for the caller, consider the `throws E` technique below.

## 6. Important exception: `throws E` bounded by `Throwable` is valid

Java **allows type parameters in a `throws` clause**, provided the type is declared appropriately. This technique lets a general method express that **it can rethrow the exact exception type supplied by the caller**.

### 6.1. Generic method throwing a passed-in exception

```java
import java.io.IOException;

public final class CheckedFailureDemo {
    private CheckedFailureDemo() {
    }

    public static <E extends Exception> void require(
            boolean valid, E failure) throws E {
        if (!valid) {
            throw failure;
        }
    }

    public static void main(String[] args) {
        try {
            require(false, new IOException("Dữ liệu đầu vào không hợp lệ"));
        } catch (IOException ex) {
            System.out.println("Đã bắt IOException: " + ex.getMessage());
        }
    }
}
```

The snippet uses capabilities available since Java 5: generics, checked exceptions, `throws`, type `IOException`, and type inference in generic method calls. The compiler infers `E` from the passed-in `IOException` object. **No generic exception class is declared**; the actual object thrown is still `IOException`.

Compare two signatures:

```java
// Thông tin exception ở API rộng: phía gọi phải xét Exception.
public static void failGeneral(Exception e) throws Exception {
    throw e;
}

// Thông tin kiểu được liên kết qua tham số kiểu E.
public static <E extends Exception> void failExact(E e) throws E {
    throw e;
}
```

A call `failExact(new IOException(...))` can be checked and handled on the caller side as `IOException`, whereas `failGeneral` declares the broader `throws Exception`. This capability suits utilities that **rethrow or forward** an already-created exception; avoid adding type parameters when there is no benefit to the type contract.

### 6.2. A generic class with an exception type parameter is also valid, provided it does not extend `Throwable`

```java
public final class FailureForwarder<E extends Exception> {
    private final E failure;

    public FailureForwarder(E failure) {
        this.failure = failure;
    }

    public void forward() throws E {
        throw failure;
    }
}
```

This is **an ordinary generic class** with parameter `E` bounded as a subtype of `Exception`; `FailureForwarder<E>` itself is not a `Throwable`. Usage example:

```java
FailureForwarder<java.io.IOException> forwarder =
        new FailureForwarder<java.io.IOException>(
                new java.io.IOException("Không đọc được dữ liệu"));
try {
    forwarder.forward();
} catch (java.io.IOException ex) {
    System.out.println(ex.getMessage());
}
```

If the declaration is changed to `class FailureForwarder<E extends Exception> extends Exception`, then it **does not compile**, because then a generic class is directly a subclass of `Throwable`.

### 6.3. Is `E extends Throwable` allowed?

Yes. The more general form is also valid:

```java
public static <E extends Throwable> void rethrow(E failure) throws E {
    throw failure;
}
```

`E extends Throwable` includes many kinds of throwables, even `Error`; `E extends Exception` usually expresses the intent of **application-level exception handling** more clearly. When writing APIs, choose the narrowest bound serving the use case.

Do not confuse valid `throws E` with invalid `catch (E e)`: `throws` describes a **compile-time exception contract**, whereas `catch` needs a concrete class type to match exceptions at runtime.

## 7. Valid design alternatives to generic exception classes

### 7.1. Use a non-generic exception class, keeping data in appropriate fields

If the application needs specific error information, create a non-generic subclass of `Exception` or `RuntimeException`:

```java
public final class ValidationFailure extends Exception {
    private static final long serialVersionUID = 1L;
    private final String fieldName;

    public ValidationFailure(String fieldName, String message, Throwable cause) {
        super(message, cause);
        this.fieldName = fieldName;
    }

    public String getFieldName() {
        return fieldName;
    }
}
```

Example:

```java
try {
    throw new ValidationFailure(
            "email",
            "Địa chỉ email không hợp lệ",
            new IllegalArgumentException("Thiếu ký tự @"));
} catch (ValidationFailure ex) {
    System.out.println("Trường: " + ex.getFieldName());
    System.out.println("Nguyên nhân: " + ex.getCause().getMessage());
}
```

All syntax in this example works with Java 5. Passing `cause` via the `super(message, cause)` constructor maintains the **cause chain** for logging or diagnosing errors. Avoid replacing the cause with a string if the stack trace and original information need to be preserved.

**Principle:** The exception class determines the `catch` branch; contextual data can be stored in concretely typed fields. Do not use a generic type parameter on an exception class to substitute for designing the necessary contextual fields.

### 7.2. Put generics on the result data type, not on the exception

Another problem is wanting to describe "a result of type `T`, or an error". In that case generics should reside on the **result container type**, because the container class does not need to extend `Throwable`:

```java
public final class Result<T> {
    private final T value;
    private final Throwable failure;

    private Result(T value, Throwable failure) {
        this.value = value;
        this.failure = failure;
    }

    public static <T> Result<T> success(T value) {
        return new Result<T>(value, null);
    }

    public static <T> Result<T> failed(Throwable failure) {
        if (failure == null) {
            throw new IllegalArgumentException("failure không được null");
        }
        return new Result<T>(null, failure);
    }

    public boolean isSuccess() {
        return failure == null;
    }

    public T getValue() {
        if (!isSuccess()) {
            throw new IllegalStateException("Không có giá trị thành công", failure);
        }
        return value;
    }

    public Throwable getFailure() {
        return failure;
    }
}
```

Call example in Java 5 syntax:

```java
Result<String> ok = Result.<String>success("Đã xử lý");
Result<String> error = Result.<String>failed(
        new java.io.IOException("Không kết nối được"));

System.out.println(ok.getValue());               // Đã xử lý
System.out.println(error.isSuccess());            // false
System.out.println(error.getFailure().getClass()); // class java.io.IOException
```

`Result<T>` **is a valid generic class** because it does not extend `Throwable`. `Throwable` is just the type of a **data field**, preserving the actual error object and cause. This example is a minimal model to understand the language restriction, not automatically the optimal Result design for every project: in real applications, clearly specify the meaning of `null`, checked errors, retry capability, and how software layers handle results.

### 7.3. Use `Class<E>` when needing to identify exception kind at runtime

Due to type erasure, you cannot check `instanceof E` with a type variable `E`. Instead, pass a **class token** and use `Class.isInstance`/`Class.cast`:

```java
import java.io.IOException;

public final class ExceptionMatcher {
    private ExceptionMatcher() {
    }

    public static <E extends Throwable> E asType(
            Throwable error, Class<E> expectedType) {
        if (expectedType.isInstance(error)) {
            return expectedType.cast(error);
        }
        return null;
    }

    public static void main(String[] args) {
        Throwable actual = new IOException("Tệp không tồn tại");
        IOException io = asType(actual, IOException.class);

        if (io != null) {
            System.out.println(io.getMessage());
        }
    }
}
```

`Class<E>` retains information about the **passed-in runtime class** (e.g., `IOException.class`), enabling controlled checking and casting. It **does not** make `E` in generic code a type that can be written in `catch (E e)`. The contract of `asType` here is returning `null` when types do not match, so the caller must check.

## 8. Table distinguishing commonly confused restrictions

| Statement | Accurate evaluation |
| --- | --- |
| "Generics cannot be used with `Throwable`." | **False.** `List<Exception>`, `Class<? extends Throwable>`, `<E extends Exception>` are all valid. |
| "You cannot create `class Failure<T> extends Exception`." | **True.** Direct or indirect generic subclasses of `Throwable` are forbidden. |
| "Changing from `Exception` to `RuntimeException` makes a generic exception valid." | **False.** `RuntimeException` is still a subclass of `Throwable`. |
| "`catch (E e)` is valid if `E extends Exception`." | **False.** A `catch` parameter type cannot be a type variable. |
| "`throws E` is also always forbidden." | **False.** `<E extends Throwable> void f(E error) throws E` is valid syntax. |
| "`throw error` where `error` has type `E extends Throwable` is valid." | **True**, if the method satisfies checked-exception rules, e.g., declaring `throws E`. |
| "`new E()` is valid if `E extends Exception`." | **False.** A type variable cannot be instantiated directly with `new`. |
| "`catch (Exception e)` can catch an `IOException` object." | **True.** Runtime matches by class hierarchy, yet variable `e` has static type `Exception`. |
| "A generic class can contain a field `E extends Exception` and then `throws E`." | **True**, if the generic class itself does not extend `Throwable`. |
| "All generic info is completely erased from all metadata." | **Inaccurate.** Reflection can see generic signatures in declarations; this does not create separate runtime classes per type argument. |

## 9. What to pay attention to when compiling and checking errors?

### 9.1. The error is in the exception type declaration

```java
// Sai ngay tại khai báo class:
class ApiException<T> extends Exception {
    ApiException(String message) {
        super(message);
    }
}
```

No cast, `@SuppressWarnings("unchecked")`, or replacing the type parameter with a wildcard can turn a generic subclass of `Throwable` into valid code. **Fix at the type model**: remove `<T>` from the exception class itself, or move generic data into a separate container/object.

### 9.2. Error catching by type variable

```java
// Sai:
// static <E extends Exception> void demo(E e) {
//     try { throw e; }
//     catch (E caught) { /* ... */ }
// }
```

The solution depends on the goal:

- If wanting to **catch and handle** known errors, use a concrete exception type (e.g., `IOException`) or appropriate superclass (e.g., `Exception`).
- If wanting to **propagate the exact error type**, use `throws E` with `throw failure` instead of trying to catch with `E`.
- If wanting to **classify at runtime by a passed parameter**, use `Class<E>` with `isInstance`/`cast`.

### 9.3. Pitfall of treating type erasure as "no checks left at all"

Type erasure **does not** mean generics are useless. The compiler still checks the following:

```java
java.util.List<java.io.IOException> errors =
        new java.util.ArrayList<java.io.IOException>();
errors.add(new java.io.IOException("Đã xảy ra lỗi"));

// Không biên dịch: IllegalArgumentException không phải IOException.
// errors.add(new IllegalArgumentException("Sai dữ liệu"));
```

Generic type checking happens at **compile time**; whereas `catch` operates with **runtime** exception classes. Clearly understanding this division of responsibility helps avoid designing APIs that demand behavior Java cannot guarantee.

### 9.4. When to use checked exceptions, when to use unchecked exceptions?

This decision depends on the API contract and how callers recover from errors, **not on generics**:

- Checked exception (e.g., `IOException`): the caller must explicitly handle via `catch` or `throws`; useful when the error is an anticipated condition the caller should address.
- Unchecked exception (e.g., `IllegalArgumentException`): fits reporting precondition violations or programming bugs against the API contract.
- Do not misuse `Error` for business errors; this group is typically for serious runtime issues.

In all three cases, **concrete exception classes must still be non-generic classes**.

## 10. Practical application

### Exercise 1 — Spot invalid declarations

Given the declarations:

```java
// A
class StorageException extends Exception { }

// B
class StorageException2<T> extends Exception { }

// C
class ErrorBag<T extends Throwable> {
    private T failure;
}

// D
class RuntimeFailure<T> extends RuntimeException { }
```

**Answer:** A and C are valid. B and D are invalid because they are generic subclasses of `Throwable`. In C, parameter `T` only constrains the type of field `failure`; `ErrorBag` is not an exception class.

### Exercise 2 — Fix `catch (E ex)`

Where is the following snippet wrong?

```java
// Sai:
// public static <E extends Exception> void forward(E failure) {
//     try {
//         throw failure;
//     } catch (E ex) {
//         System.out.println(ex.getMessage());
//     }
// }
```

If the goal is to rethrow and let the caller catch the concrete type, a clean and safe fix is:

```java
public static <E extends Exception> void forward(E failure) throws E {
    throw failure;
}
```

If the goal is logging locally, you can catch `Exception` and handle appropriately, like the `logAsException` example above.

### Exercise 3 — Preserve exact checked exception type

Create a function checking a condition and throwing a provided exception object. Result:

```java
public static <E extends Exception> void check(boolean condition, E failure)
        throws E {
    if (!condition) {
        throw failure;
    }
}

try {
    check(false, new java.io.IOException("Không tìm thấy bản ghi"));
} catch (java.io.IOException ex) {
    System.out.println("Xử lý lỗi I/O: " + ex.getMessage());
}
```

The key point is that `E` links the **type of parameter `failure`** with the **declared type `throws E`**. The actual exception thrown is still the non-generic class `IOException`.

### Exercise 4 — Choose how to store data associated with an error

Requirement: a result can hold a `String` on success or an `IOException` on failure. Between the two directions below, which is valid?

```java
// Sai: generic subclass của Throwable.
// class ResultException<T> extends Exception { ... }

// Đúng: kiểu kết quả là generic class thông thường.
Result<String> failed = Result.<String>failed(
        new java.io.IOException("Đọc dữ liệu thất bại"));
```

**Answer:** Use `Result<T>` as an ordinary data container class. If business logic needs to throw an exception, use `IOException` or a **non-generic** exception class and manage the cause chain via `getCause()`.

### Self-check questions

1. Why is `class MyException<T> extends Exception` invalid? — Because Java forbids generic classes from being subclasses of `Throwable`, tied to type erasure and `catch` handling.
2. Is `class Cache<E extends Throwable>` forbidden? — No, if `Cache` does not extend `Throwable`.
3. Can you write `catch (E ex)` when `E extends IOException`? — No; a type parameter is not a concrete exception class usable in `catch`.
4. Can you write `throws E` and `throw failure` when `E extends Exception`? — Yes, with valid declarations and calls.
5. Can `Class<E>` directly replace `catch (E ex)`? — No; it only helps perform controlled checks/casts via `isInstance` and `cast`.
6. Can a non-generic exception subclass hold `Throwable cause`? — Yes; use an appropriate constructor to maintain cause information.

## 11. Applying in modern Java

The restrictions regarding `Throwable` are **language rules still in effect**, not obsolete APIs to discard. Learning generics from Java 5 helps you:

1. **Design proper exception hierarchies:** Non-generic error/exception classes, clear names and error details, with cause when needed.
2. **Preserve checked exception contracts:** Use `<E extends Exception> ... throws E` in APIs that genuinely need to forward caller-provided error types.
3. **Use generics for data:** Use `Result<T>`, `List<? extends Throwable>`, or `Class<E>` for their proper roles, instead of trying to put type parameters onto exception classes.
4. **Rely on the compiler:** Do not make unchecked casts to bypass generic restrictions; understand the difference between compile-time type info and runtime class identity.

Java 7 has multi-catch; Java 8 added lambdas and `java.util.function.Supplier`; newer versions add many tools for API building. They **do not** allow `class E<T> extends Throwable` or `catch (T e)`. When deferred exception creation is needed on Java 8+, you can pass `Supplier<? extends E>` into a generic method instead of pre-creating the exception object:

```java
// Java 8+ (vì sử dụng Supplier và lambda).
public static <E extends Exception> void require(
        boolean valid, java.util.function.Supplier<? extends E> failureFactory)
        throws E {
    if (!valid) {
        throw failureFactory.get();
    }
}

// Ví dụ gọi:
// require(false, () -> new java.io.IOException("Sai cấu hình"));
```

This is a **generic method throwing a subtype of `Exception`**, completely different from a forbidden generic exception class. In the examples in this lesson, APIs from later Java versions are only used when illustrating capabilities added later; the language rules on `Throwable`, generics, `throws E`, and type erasure still apply in modern Java.

## Standard reference documentation

1. [Oracle Java Tutorials — Restrictions on Generics](https://docs.oracle.com/javase/tutorial/java/generics/restrictions.html): section "Cannot Create, Catch, or Throw Objects of Parameterized Types"; states limits on generic subclasses of `Throwable`, `catch`, and the capability of `throws T`.
2. [Java Language Specification — Section 8.1.2: Generic Classes and Type Parameters](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.1.2): rules for declaring generic classes, including the restriction regarding `Throwable`.
3. [Java Language Specification — Section 8.4.6: Method Throws](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.6): validity conditions for types appearing in a `throws` clause.
4. [Java Language Specification — Section 4.6: Type Erasure](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.6): how generic type parameters are erased.
5. [Java Language Specification — Section 14.20: The try Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20) and [Chapter 11: Exceptions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-11.html): `catch` mechanism, exception classification, and checking.
