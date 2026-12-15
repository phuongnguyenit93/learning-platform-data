# Validating Parameters and Normalizing Data Before Calling the Superclass Constructor

## Why Do We Need Flexible Constructor Bodies?

In Java, a subclass constructor must invoke a superclass constructor via `super(...)`, or another constructor in the same class via `this(...)`. Before Java 22, this invocation had to appear at the very beginning of the constructor. That forced parameter validation or data normalization prior to calling the superclass constructor to be crammed into argument expressions or moved into a static helper.

For example, a subclass needs to normalize a name before passing it to its superclass:

~~~java
class Resource {
    Resource(String name) {
        System.out.println("Resource: " + name);
    }
}

class ImageResource extends Resource {
    ImageResource(String rawName) {
        super(normalize(rawName));
    }

    private static String normalize(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        return name.strip().toLowerCase();
    }
}
~~~

This approach is valid, but when multiple conditions must be checked, multiple values computed, or subclass state prepared, expressions inside `super(...)` easily become hard to read.

Flexible Constructor Bodies allow statements to be placed at the start of a constructor before the `super(...)` or `this(...)` call. Consequently, a constructor can validate parameters, normalize data, and prepare arguments using local variables before delegating initialization to another constructor.

## Status from Java 22 to Current JDKs

| Version | JEP | Status | Changes |
|---|---|---|---|
| JDK 22 | JEP 447 – Statements before super(...) | First preview | Allowed certain statements to appear before the constructor invocation, with restrictions against accessing the instance being created. |
| JDK 23 | JEP 482 – Flexible Constructor Bodies | Second preview | Renamed the feature and added the ability to assign values to fields of the class being initialized before `super(...)`. |
| JDK 24 | JEP 492 – Flexible Constructor Bodies | Third preview | Continued refining the specification prior to standardization. |
| JDK 25 | JEP 513 – Flexible Constructor Bodies | Official | The feature became a stable part of Java. |
| JDK 26–27 | Java Language Specification | Official | Continues to be supported as standard Java syntax. |

The feature was introduced in Java 22 but only became stable in JDK 25. JDK 27 reached GA on 15/09/2026 and is the latest feature release as of 25/11/2026; JDK 25 is the latest LTS. Therefore, new code should use the official syntax from JDK 25 onward. `--enable-preview` is not needed.

## Prologue, Epilogue, and Early Construction Context

A constructor can be divided into two parts:

~~~java
import java.util.Objects;

class Parent {
    Parent(String value) { }
}

class Child extends Parent {
    Child(String value) {
        // Prologue: statements before constructor invocation
        String normalized = normalize(value);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("empty value");
        }

        super(normalized);

        // Epilogue: statements after constructor invocation
        System.out.println("Child initialized");
    }

    private static String normalize(String value) {
        return Objects.requireNonNull(value).strip();
    }
}
~~~

- **Prologue:** statements located before the explicit `super(...)` or `this(...)` constructor invocation.
- **Epilogue:** statements located after that constructor invocation.
- **Early construction context:** includes the prologue as well as the argument expressions of the constructor invocation. In this context, the program is not yet allowed to access the instance being initialized in the usual way.
- **Late construction context:** the part after the `super(...)` or `this(...)` invocation. Here, the constructor can access `this`, read fields, and call instance methods normally.

Each constructor body has at most one explicit constructor invocation (`super(...)` or `this(...)`). Flexible Constructor Bodies do not allow calling `super(...)` in multiple conditional branches or calling both `this(...)` and `super(...)` in the same constructor. If there is no explicit invocation, Java inserts `super()` according to the default rule.

## Validating Parameters Before Calling the Superclass Constructor

Suppose a superclass accepts a resource name and a capacity. The subclass wants to normalize the name, validate the capacity, and only invoke the superclass constructor when all data is valid.

~~~java
import java.util.Locale;
import java.util.Objects;

class ResourceBase {
    ResourceBase(String name, int capacity) {
        System.out.printf(
            "ResourceBase: name=%s, capacity=%d%n",
            name,
            capacity
        );
    }
}

final class FileResource extends ResourceBase {
    private final String name;
    private final int capacity;

    FileResource(String rawName, int capacity) {
        String normalizedName = normalizeName(rawName);

        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "capacity must be greater than 0"
            );
        }

        this.name = normalizedName;
        this.capacity = capacity;

        super(normalizedName, capacity);
    }

    private static String normalizeName(String rawName) {
        Objects.requireNonNull(rawName, "rawName");

        String normalized = rawName.strip().toLowerCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "Resource name must not be blank"
            );
        }

        return normalized;
    }

    String name() {
        return name;
    }

    int capacity() {
        return capacity;
    }
}

public class FlexibleConstructorDemo {
    public static void main(String[] args) {
        FileResource resource =
            new FileResource("  IMAGES/LOGO.PNG  ", 64);

        System.out.println("name = " + resource.name());
        System.out.println("capacity = " + resource.capacity());
    }
}
~~~

Output:

~~~text
ResourceBase: name=images/logo.png, capacity=64
name = images/logo.png
capacity = 64
~~~

Execution order:

1. The constructor receives `rawName` and `capacity`.
2. `normalizeName` checks for null, strips leading/trailing whitespace, and converts the name to lowercase.
3. The constructor verifies that capacity is greater than 0.
4. The two subclass fields `name` and `capacity` are assigned values.
5. `super(normalizedName, capacity)` invokes the superclass constructor with the normalized data.
6. After the superclass constructor finishes, the epilogue (if present) executes.

If the name or capacity is invalid, an exception is thrown right in the prologue and the superclass constructor is not invoked. This is useful when the superclass constructor incurs initialization cost, opens resources, or produces side effects that the application does not want to perform with invalid data.

In the example, `normalizeName` is a static method. The prologue can call static methods or methods on parameters, but cannot call instance methods on the object being created.

## Normalizing Data into Local Variables Before super(...)

A constructor may require multiple normalization steps. Compute each value into a local variable so that the `super(...)` call only needs to pass the ready values.

~~~java
import java.util.Locale;
import java.util.Objects;

class EndpointBase {
    EndpointBase(String host, String scheme, int port) {
        System.out.printf("EndpointBase: %s://%s:%d%n", scheme, host, port);
    }
}

class NetworkEndpoint extends EndpointBase {
    NetworkEndpoint(String rawHost, String rawScheme, int port) {
        String host = normalizeHost(rawHost);
        String scheme = normalizeScheme(rawScheme);
        int normalizedPort = normalizePort(scheme, port);

        super(host, scheme, normalizedPort);
    }

    private static String normalizeHost(String rawHost) {
        Objects.requireNonNull(rawHost, "rawHost");

        String host = rawHost.strip().toLowerCase(Locale.ROOT);
        if (host.isEmpty()) {
            throw new IllegalArgumentException("Empty host");
        }
        return host;
    }

    private static String normalizeScheme(String rawScheme) {
        Objects.requireNonNull(rawScheme, "rawScheme");

        String scheme = rawScheme.strip().toLowerCase(Locale.ROOT);
        if (!scheme.equals("http") && !scheme.equals("https")) {
            throw new IllegalArgumentException("Unsupported scheme");
        }
        return scheme;
    }

    private static int normalizePort(String scheme, int port) {
        if (port == 0) {
            return scheme.equals("https") ? 443 : 80;
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        return port;
    }
}
~~~

In this example, `EndpointBase` is a superclass with a constructor taking three parameters `host`, `scheme`, and `port`. The prologue performs all normalization rules before invoking it.

This structure offers several benefits:

- Each normalization rule can be read and tested independently.
- Local variables have names that clearly describe the normalized data.
- The `super(...)` call is concise and clearly shows the data passed up to the superclass.
- If validation fails, the superclass constructor does not run.

Helpers used in the prologue should be static methods or independent functions that do not depend on the state of the instance being initialized.

## Assigning Subclass Fields Before super(...)

Since the second preview in JDK 23 and in the stable release from JDK 25, the prologue also allows direct assignment to certain fields of the class being initialized before the `super(...)` call.

This is useful when the superclass constructor calls a method that can be overridden. If the overridden method reads a subclass field, that field could still hold its default value if it were only assigned after the superclass constructor runs.

Example:

~~~java
class Base {
    Base() {
        report();
    }

    void report() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final String label;

    Child(String label) {
        this.label = Objects.requireNonNull(label);
        super();
    }

    @Override
    void report() {
        System.out.println("Child label = " + label);
    }
}
~~~

When creating `new Child("ready")`, the `label` field is assigned in the prologue before the `Base` constructor runs. When `Base()` calls the `report()` method, the overridden version in `Child` sees the value `"ready"`.

If the constructor were written in the old style and only assigned the field after the superclass constructor finished, an overridden method call from the superclass constructor could see the subclass field's default value, such as `null`, `0`, or `false`.

### Restrictions When Assigning Fields Before super(...)

This is a controlled exception for the prologue preceding a `super(...)` invocation, not general instance access:

- You can only assign instance fields declared in the class currently being initialized, before the `super(...)` invocation.
- The field must have no initializer at its declaration (a blank field). Using a `final` blank field is the common case.
- Use simple assignment `=`; do not read the field value before assigning it.
- You cannot read subclass fields or inherited fields in the prologue.
- You cannot call instance methods to compute the field value.
- You cannot assign superclass fields by using `super.field`.

Valid example:

~~~java
class Base {
    Base() { }
}

class Child extends Base {
    private final int id;

    Child(int id) {
        this.id = id;
        super();
    }
}
~~~

The following are invalid in an early construction context:

~~~java
class Base {
    Base() { }
}

class Child extends Base {
    private int count;
    private int id = 10;

    Child(int value) {
        int current = this.count; // Cannot read field
        this.count += 1;          // Reads then updates field
        this.id = value;          // Field already has an initializer
        validate();               // Instance method of Child
        super();
    }

    private void validate() { }
}
~~~

If a field has an initializer in its declaration, that initializer runs during instance initialization after the superclass constructor executes. Therefore, use a blank field when you genuinely need to assign a field in the prologue; do not rely on early assignment to override an initializer.

Early field assignment also does not mean the entire object is ready. Other fields, initializers, and remaining invariants may not yet be established.

## Distinguishing super(...) and this(...)

Flexible Constructor Bodies apply to both superclass constructor calls and calls to another constructor in the same class.

| Call | Purpose | What Happens Next |
|---|---|---|
| `super(...)` | Selects a constructor of the direct superclass | Runs the superclass constructor, then the subclass initializers and epilogue |
| `this(...)` | Delegates initialization to another constructor of the same class | Runs the invoked constructor; that constructor continues the initialization chain |

For example, a public constructor validates and normalizes data before delegating to an internal constructor:

~~~java
import java.util.Locale;
import java.util.Objects;

final class User {
    private final String name;
    private final String source;

    User(String rawName) {
        String normalized = normalize(rawName);

        if (normalized.length() > 40) {
            throw new IllegalArgumentException("Name is too long");
        }

        this(normalized, "api");
    }

    private User(String normalizedName, String source) {
        this.name = normalizedName;
        this.source = source;
    }

    private static String normalize(String value) {
        Objects.requireNonNull(value, "value");
        return value.strip().toLowerCase(Locale.ROOT);
    }
}
~~~

The first constructor does not call `super(...)` directly, instead calling `this(...)`. The delegated constructor is responsible for continuing object initialization and calling the superclass constructor along the normal chain.

You must not create a recursive `this(...)` chain leading back to the original constructor. The compiler checks for this constructor invocation cycle.

## Why Must super() Be Explicitly Written When You Want a Prologue?

If a constructor contains no explicit constructor invocation, Java automatically inserts a `super()` call. In that case, statements in the constructor body are treated as the epilogue; the superclass constructor has already run before those statements execute.

Therefore, if you want validation or field assignment to run before a no-argument superclass constructor, explicitly write `super();` after the prologue:

~~~java
class Parent {
    Parent() { }
}

class Child extends Parent {
    Child(String value) {
        String normalized = normalize(value);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("empty value");
        }

        super();
    }
}
~~~

If you omit `super();`, the default superclass constructor call happens before the statements in the constructor body, and you lose the place to put a prologue.

## What Cannot Be Done Before super(...) or this(...)

The early construction context is restricted to prevent using an object whose initialization is incomplete.

| Operation in Prologue | Allowed? | Explanation |
|---|---|---|
| Checking constructor parameters | Yes | Parameters have already been passed to the constructor. |
| Declaring local variables | Yes | Local variables do not access the instance being created. |
| Calling static methods | Yes | Does not need the current instance. |
| Calling methods on parameters or independent objects | Yes | As long as it does not access the instance being created. |
| Throwing exceptions | Yes | Can abort initialization before calling the superclass constructor. |
| Reading `this.field` or an unqualified instance field | No | The instance is not yet permitted to be accessed. |
| Calling an instance method of the class being created | No | The method could read uninitialized state. |
| Using `super.field` or calling a method via `super` | No | Cannot yet access the superclass part of the instance. |
| Directly assigning a blank field of the class being created with `=` before `super(...)` | Yes, with restrictions | This is the specified exception for Flexible Constructor Bodies. |
| Instantiating an inner class that needs the instance being created as its enclosing instance | No | This operation would use the instance too early. |

Invalid example:

~~~java
import java.util.Objects;

class Parent {
    Parent() { }
}

class Child extends Parent {
    private String name;

    Child(String rawName) {
        if (this.name == null) {  // Cannot read this.name
            validate();           // Cannot call an instance method
        }
        super();
    }

    private void validate() { }
}
~~~

Move the necessary logic to local variables and static helpers:

~~~java
import java.util.Objects;

class Parent {
    Parent() { }
}

class Child extends Parent {
    private final String name;

    Child(String rawName) {
        String normalized = normalize(rawName);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Empty name");
        }

        this.name = normalized;
        super();
    }

    private static String normalize(String rawName) {
        return Objects.requireNonNull(rawName).strip();
    }
}
~~~

## Design Notes When Using Flexible Constructor Bodies

- **Validate as early as possible:** If parameters are invalid, throw an exception before the superclass constructor opens resources or causes side effects.
- **Normalize using independent helpers:** Static methods keep normalization rules separate from object state.
- **Keep the prologue readable:** Compute into named local variables, then call `super(...)` or `this(...)` with the prepared values.
- **Only assign fields early when there is a reason:** For example, to ensure a field is set before the superclass constructor calls an overridden method.
- **Avoid calling overridden methods from superclass constructors:** Early field assignment can avoid certain default values, but it does not make calling overridable methods from constructors safe in all cases.
- **Do not expose the object being initialized:** Avoid registering listeners, callbacks, or passing references to the incomplete object to external code.
- **Check initializer order:** Field initializers and instance initializers have their own execution order during initialization. If you need to assign a field before super, use a blank field and be explicit about where the field is assigned.

## Required Java Versions

| Target | Version |
|---|---|
| Use the feature as stable syntax | JDK 25 or later |
| Use the latest LTS as of 25/11/2026 | JDK 25 LTS |
| Use the latest feature release as of 25/11/2026 | JDK 27 |
| JDK 22 | First preview, JEP 447 |
| JDK 23 | Second preview, JEP 482 |
| JDK 24 | Third preview, JEP 492 |

Since JDK 25, `--enable-preview` is not required to compile or run Flexible Constructor Bodies. If a project still must run on JDK 24 or earlier, this feature cannot be treated as stable syntax on those runtimes. Do not enable preview in production just to keep experimental-stage syntax.

Stable code can be compiled with JDK 25 or later without enabling preview:

~~~bash
javac --release 25 FlexibleConstructorDemo.java
java FlexibleConstructorDemo
~~~

If using JDK 27, you can compile with `--release 25` to generate bytecode targeting the Java 25 baseline, as long as the code does not use APIs newer than Java 25.

## References

- [JEP 447 – Statements before super(...) (JDK 22 Preview)](https://openjdk.org/jeps/447)
- [JEP 482 – Flexible Constructor Bodies (JDK 23 Second Preview)](https://openjdk.org/jeps/482)
- [JEP 492 – Flexible Constructor Bodies (JDK 24 Third Preview)](https://openjdk.org/jeps/492)
- [JEP 513 – Flexible Constructor Bodies (JDK 25 Final)](https://openjdk.org/jeps/513)
- [Flexible Constructor Bodies – Java SE 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Changes Summary – Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [Java SE 27 – Java Downloads, Current Release and LTS](https://www.oracle.com/java/technologies/downloads/)
- [Java Language Specification – Java SE 27](https://download.java.net/java/early_access/jdk27/docs/specs/jls27.pdf)
