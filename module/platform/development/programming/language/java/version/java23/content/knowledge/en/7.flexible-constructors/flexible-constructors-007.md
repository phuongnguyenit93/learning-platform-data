# Local Variables, Parameters, and Input Validation in Flexible Constructors

> Scope: Java 25 and later. Flexible Constructor Bodies became a stable feature in JDK 25 under JEP 513; in JDK 27 there is no need to enable preview to use it.

Flexible Constructor Bodies allow placing certain statements before an explicit `super(...)` or `this(...)` invocation. This section is especially useful when a constructor needs to validate parameters, normalize data, or compute arguments before handing initialization over to a superclass constructor or another constructor in the same class.

For this topic, we need to distinguish three kinds of data that commonly appear in a constructor:

- **Constructor parameters** are values passed in when creating an object. They can be read and used at the beginning of the constructor.
- **Local variables** are intermediate values declared at the beginning of the constructor. They can hold validated or normalized data to pass into `super(...)` or `this(...)`.
- **Object fields** are state attached to `this`. Rules for accessing them before another constructor invocation are stricter; they cannot be read like local variables.

## 1. Prologue and Epilogue Sections

When a constructor has an explicit call to `super(...)` or `this(...)`, statements are divided into two sections:

```java
class BaseAccount {
    BaseAccount(String accountCode) {
        // Initialize superclass state
    }
}

class Account extends BaseAccount {
    private final String displayName;

    Account(String rawCode, String rawName) {
        // Prologue: before the constructor invocation
        String code = normalizeCode(rawCode);
        String name = normalizeName(rawName);

        super(code);

        // Epilogue: after the constructor invocation
        this.displayName = name;
    }

    private static String normalizeCode(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Account code must not be blank");
        }
        return value.strip();
    }

    private static String normalizeName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Display name must not be blank");
        }
        return value.strip();
    }
}
```

In this example:

- `rawCode` and `rawName` are constructor parameters. They can be used directly in validation expressions.
- `code` and `name` are local variables. They hold normalized results so that `super(code)` receives the right value.
- `this.displayName` is assigned only after `super(code)`, once superclass initialization is complete.

The prologue runs before calling the superclass constructor or delegated constructor. If a check throws an exception, the `super(...)` or `this(...)` call has not yet happened and the object is not successfully created. This is an appropriate fail-fast implementation for invalid input data.

## 2. Using Constructor Parameters

Constructor parameters act as local variables of that constructor invocation. Therefore, the prologue can read parameters, validate values, pass parameters to static helper methods, or combine multiple parameters to create new data.

```java
class Amount {
    Amount(long value) {
        // Store or process the amount value
    }
}

class PositiveAmount extends Amount {
    PositiveAmount(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be greater than 0");
        }

        super(value);
    }
}
```

The `PositiveAmount` class validates the `value` parameter before calling `Amount`'s constructor. If the value is invalid, an exception is thrown right in the prologue. The superclass constructor does not have to perform initialization work with data already known to be wrong.

A parameter not declared `final` can be reassigned because a parameter is also a local variable. However, you should preserve the input value and create a new local variable for normalized data:

```java
class CustomerBase {
    CustomerBase(String name) {
        // Store normalized name
    }
}

class Customer extends CustomerBase {
    Customer(String rawName) {
        String normalizedName = normalizeName(rawName);
        super(normalizedName);
    }

    private static String normalizeName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return value.strip();
    }
}
```

This style clarifies the distinction between caller-supplied data (`rawName`) and validated data (`normalizedName`). If the parameter is declared `final`, that parameter cannot be reassigned; creating a new local variable is still allowed.

## 3. Declaring and Using Local Variables in the Prologue

Local variables can be declared in the prologue to store results of computations or checks. A variable must be definitely assigned before it is read, following the same definite assignment rules as in other Java blocks.

```java
class Endpoint {
    Endpoint(String host, int port, String authority) {
        // Store endpoint information
    }
}

class NetworkEndpoint extends Endpoint {
    NetworkEndpoint(String hostInput, int portInput) {
        String host = requireHost(hostInput);
        int port = requirePort(portInput);
        String authority = host + ":" + port;

        super(host, port, authority);
    }

    private static String requireHost(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("host must not be blank");
        }
        return value.strip();
    }

    private static int requirePort(int value) {
        if (value < 1 || value > 65_535) {
            throw new IllegalArgumentException("port must be in range 1..65535");
        }
        return value;
    }
}
```

`host`, `port`, and `authority` are local variables independent of object state. They can be used as arguments to `super(...)`. Each variable can only be used after it has a value on every execution path reaching the use site.

Since Java 10, `var` can be used for local variable type inference when the initializer expression provides sufficient information:

```java
NetworkEndpoint(String hostInput, int portInput) {
    var host = requireHost(hostInput);
    var port = requirePort(portInput);
    var authority = host + ":" + port;
    super(host, port, authority);
}
```

`var` only changes how the local variable's type is declared; it does not alter prologue rules, does not permit reading `this`, and does not apply to declaring constructor parameter types.

## 4. Validating Input with Helper Methods

When validation rules are used across multiple constructors, consolidate them into `static` methods. The prologue can call static methods because they do not need access to the object being initialized.

```java
import java.util.Objects;

class PersonBase {
    PersonBase(String name, int age) {
        // Superclass stores or processes common info
    }
}

final class Employee extends PersonBase {
    private final String department;

    Employee(String rawName, int age, String rawDepartment) {
        String name = requireText(rawName, "name");
        int validAge = requireAge(age);
        String department = requireText(rawDepartment, "department");

        super(name, validAge);

        this.department = department;
    }

    private static String requireText(String value, String parameterName) {
        Objects.requireNonNull(value, parameterName);
        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(parameterName + " must not be blank");
        }
        return normalized;
    }

    private static int requireAge(int age) {
        if (age < 18 || age > 67) {
            throw new IllegalArgumentException("age must be in range 18..67");
        }
        return age;
    }
}
```

The example clearly separates three phases:

1. **Reading and checking parameters:** `rawName`, `age`, `rawDepartment` are initial inputs.
2. **Preparing local variables:** `name`, `validAge`, `department` hold normalized valid data.
3. **Initializing the object:** `super(name, validAge)` passes needed data to the superclass; the epilogue assigns `department` into the subclass state.

`Objects.requireNonNull` is suitable when `null` is unacceptable input. `String.isBlank()` and `String.strip()` are suitable when whitespace-only strings must also be rejected. Choose exception types consistently with the API contract: `NullPointerException` usually indicates a required parameter was `null`, while `IllegalArgumentException` indicates a value of the right type that lies outside the valid domain.

## 5. Using Local Variables Before a `this(...)` Call

The prologue does not only precede `super(...)`. A constructor can also declare local variables and validate input before calling another constructor in the same class using `this(...)`.

```java
class RetryPolicyBase {
    RetryPolicyBase(int attempts) {
        // Initialize retry policy
    }
}

final class RetryPolicy extends RetryPolicyBase {
    RetryPolicy(String rawAttempts) {
        int parsedAttempts = Integer.parseInt(rawAttempts);
        this(parsedAttempts);
    }

    RetryPolicy(int attempts) {
        if (attempts < 1 || attempts > 10) {
            throw new IllegalArgumentException("attempts must be in range 1..10");
        }
        super(attempts);
    }
}
```

The constructor taking a string parses the string into a number in the prologue, then passes the value to the `int` constructor. The `int` constructor is responsible for range checking before calling the superclass. If the string does not represent an integer, `Integer.parseInt` throws `NumberFormatException` and initialization stops before `this(...)` is invoked.

When designing constructor overloads, establish one initialization path responsible for enforcing each invariant. Avoid letting one public overload bypass checks performed by another overload. Checking data in the final constructor before `super(...)` usually ensures all initialization paths share a single contract.

## 6. Access Scope in the Early Construction Context

Statements in the prologue and argument expressions of `super(...)` or `this(...)` belong to the *early construction context*. The object being created is not ready to be accessed like a normal object.

| Permitted | Prohibited |
| --- | --- |
| Reading constructor parameters | Reading instance fields of the object being created |
| Declaring, assigning, and reading initialized local variables | Calling instance methods of the object being created |
| Using constants, `static` fields, and appropriate `static` methods | Using ordinary `this` expressions or accessing members via `super` |
| Calling methods on independent objects, such as `rawValue.strip()` | Using method references or other expressions to access the instance being created |
| Checking conditions and throwing exceptions with `throw` | Using `return` to exit the prologue |

The following example is invalid because `this.code` is a field of the object being created and is read before `super(...)`:

```java
class InvalidAccount extends BaseAccount {
    private String code;

    InvalidAccount(String input) {
        if (this.code == null) {       // Error: reading instance field too early
            throw new IllegalArgumentException("code has no value yet");
        }
        super(input);
    }
}
```

Validate data from parameters or local variables instead of reading object fields:

```java
InvalidAccount(String input) {
    String code = normalizeCode(input);
    super(code);
    this.code = code;
}
```

The `super(...)` or `this(...)` call must reside in the constructor body, and there is at most one such call. Every normally completing execution path of the prologue must reach the constructor invocation. It can terminate early via `throw`, but cannot use `return` in the prologue.

If a constructor does not write an explicit invocation, Java inserts a no-arg `super()` call. Then the prologue is empty and statements written in the constructor run in the epilogue, after the implicit `super()` call. Therefore, to validate input before the superclass constructor, explicitly write `super(...)` or `this(...)` after the validation statements.

## 7. Exception: Assigning Uninitialized Fields in the Prologue

The early construction context rules do not mean instance fields can never be touched. Java allows assigning a field of the class currently being initialized before `super(...)` using an assignment, though it does not allow reading that field's value in the prologue. The assigned field must have no initializer; for a `final` field, the assignment must satisfy definite assignment rules and be performed only once.

```java
import java.util.Objects;

class Parent {
    Parent() {
        printState();
    }

    void printState() {
        System.out.println("Parent");
    }
}

class Child extends Parent {
    private final String state;

    Child(String input) {
        this.state = Objects.requireNonNull(input);
        super();
    }

    @Override
    void printState() {
        System.out.println(state);
    }
}
```

Here `state` is a `final` field without an initializer and is assigned before `super()`. If the superclass constructor calls an overridden method, the subclass implementation can observe the assigned value instead of the default `null`.

This is a specialized capability for controlling initialization order. Calling overridable methods from a superclass constructor remains a design to avoid when possible, because the subclass may not have established other invariants. For ordinary input validation, prefer parameters and local variables in the prologue; only assign fields early when there is a clear design reason.

## 8. Recommended Input Validation Workflow

A constructor with a prologue is easy to read when steps are arranged in the following order:

1. Identify required parameters and the valid domain of each parameter.
2. Check `null`, empty strings, whitespace, numeric bounds, and cross-parameter conditions.
3. Normalize data into local variables with clear descriptive names, such as `normalizedName` or `validatedPort`.
4. Call `super(...)` or `this(...)` with the validated values.
5. In the epilogue, assign remaining fields and finalize the current class's state.

Do not place operations with hard-to-reverse side effects into the prologue, such as opening connections, registering global listeners, or writing data to external systems. A failed check will stop before the constructor invocation, but side effects already executed in the prologue are not automatically rolled back by Java. The prologue is best suited for validation, normalization, and computations that can be safely executed before the object is initialized.

## 9. Status by Java Version

| Version | Status of Flexible Constructor Bodies |
| --- | --- |
| Java 22 | Preview 1, JEP 447 — initially named *Statements before super(...)* |
| Java 23 | Preview 2, JEP 482 |
| Java 24 | Preview 3, JEP 492 |
| Java 25 | Stable, JEP 513 |
| Java 26 and Java 27 | Continues as a stable feature; no `--enable-preview` needed |

For modern projects using JDK 25 or later, apply the stable syntax of JEP 513 and compile for the project's target release. Java 22–24 documents are only of historical reference value regarding the preview process; there is no need to enable preview to use this feature on JDK 25–27.

## References

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Oracle Java 27 Language Updates — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Specification, Java SE 27 — Constructor Body and Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html)
- [Oracle Java Language Changes Summary — permanent/preview status by release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
