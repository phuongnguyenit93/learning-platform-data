# Reading javac -Xlint:synchronization Warnings and Fixing Lock Design Properly

JEP 390 was introduced in JDK 16 to help detect using instances of value-based classes where identity is required, especially when synchronizing with **synchronized**. During compilation, **javac** may warn if the lock expression has a value-based type such as **Integer**, **Optional**, or **LocalDate**.

Initially, the warning used the **synchronization** lint category. In modern javac, this category has become a deprecated alias for **identity**; the JDK 27 documentation recommends using **-Xlint:identity** for new configurations. Therefore, it is necessary to understand both how to read warnings from JDK 16 and the current category name, and then fix the lock object according to proper state ownership.

## 1. What Problem Does JEP 390 Warn About?

Value-based classes are designed to represent values. Two instances equal according to **equals()** are treated as interchangeable in the operations defined by the class. The API does not guarantee that each value must have a distinct object identity or that creations of equal values must always return the same reference.

Common examples:

- Primitive wrappers such as **Integer**, **Long**, **Boolean**, and **Double**.
- **Optional**, **OptionalInt**, **OptionalLong**, and **OptionalDouble**.
- Many date/time types in **java.time** such as **LocalDate**, **LocalDateTime**, **Instant**, and **Duration**.

Meanwhile, **synchronized** locks the intrinsic monitor associated with an object's identity. Two instances equal according to **equals()** yet having different references still have two separate monitors. Conversely, two unrelated pieces of code may accidentally share a monitor if a factory or caching mechanism returns the same instance.

Unsafe example:

~~~java
Integer lock = Integer.valueOf(1);

synchronized (lock) {
    updateSharedState();
}
~~~

**Integer** is a value-based class. Using this instance as a monitor makes the program rely on identity that the API contract does not guarantee. The wrapper's caching mechanism can also cause other code to obtain that exact instance and contend for the same monitor.

JEP 390 adds compiler warnings and HotSpot diagnostic capabilities to help detect some such cases. A warning indicates a flaw in the synchronization design; fixing it requires changing the lock object owned by the program.

## 2. Reading javac Warnings on JDK 16

JDK 16 introduced the **synchronization** lint category to warn when a **synchronized** statement uses an instance of a value-based class as a monitor.

It can be explicitly enabled during compilation:

~~~bash
javac -Xlint:synchronization -d out src/example/Main.java
~~~

Example with source code:

~~~java
public class BadLock {
    public static void main(String[] args) {
        Integer lock = Integer.valueOf(1);

        synchronized (lock) {
            System.out.println("Updating state");
        }
    }
}
~~~

The message from JDK 16 javac looks like:

~~~text
BadLock.java:5: warning: [synchronization] attempt to synchronize on an instance of a value-based class
        synchronized (lock) {
        ^
1 warning
~~~

How to read the message:

| Component | Meaning |
| --- | --- |
| **BadLock.java:5** | File and line with the issue |
| **warning** | This is a warning; the compiler usually continues compiling |
| **[synchronization]** | The lint category that detected the issue |
| **attempt to synchronize...** | The lock expression has a type recognized as value-based |
| **^** marker | Location of the statement to review |

The message does not mean the program will definitely deadlock or has already suffered a race condition. It indicates that the program is using an object without a suitable identity contract as a monitor. This is a design flaw that needs fixing even if current tests have not reproduced a failure yet.

## 3. Warning Name in Modern javac

The name **synchronization** reflected the original focus of JEP 390. In JDK 27 javac documentation, **synchronization** is noted as a deprecated alias for the **identity** category, with identical effect. The documentation recommends using **identity** for current and future configurations.

| Compiler Version | Recommended Lint Category |
| --- | --- |
| JDK 16, when the warning category was introduced | **-Xlint:synchronization** |
| Modern JDK, e.g., JDK 27 | **-Xlint:identity** |
| Modern JDK, legacy configuration | **-Xlint:synchronization** still works as a deprecated alias |

With modern JDKs, the recommended command is:

~~~bash
javac -Xlint:identity -d out src/example/Main.java
~~~

According to JDK 27 javac documentation, **identity** is one of the lint categories enabled by default. Specifying it explicitly in build configurations remains useful because it states the check requirement clearly and avoids depending on the project's general lint settings.

You can list the lint categories supported by the compiler with:

~~~bash
javac --help-lint
~~~

If using JDK 27, the output will list **identity** and **synchronization**; the **synchronization** line states that it is a deprecated alias. When updating build configurations, switch to **identity**.

Note: **--release 16** only selects language rules, platform APIs, and class file format corresponding to Java 16. It does not turn a newer JDK compiler into JDK 16 javac. Lint categories and how the compiler emits warnings still depend on the executing javac version.

## 4. Warnings Can Be Enabled or Turned into Build Errors

Lint warnings do not necessarily fail compilation. For projects that need to prevent unsafe identity usage from being added, the compiler can be configured to treat this warning as an error.

On modern javac:

~~~bash
javac -Xlint:identity -Werror:identity -d out src/example/Main.java
~~~

When the compiler detects a warning in the **identity** category, compilation will fail. The **-Werror:identity** option instructs treating warnings of that category as errors; the lint category must also be enabled.

If the project uses an older javac that does not yet support the **-Werror:key** form, you can use **-Werror** to turn all warnings into errors after considering the impact on other warning categories:

~~~bash
javac -Xlint:synchronization -Werror -d out src/example/Main.java
~~~

Do not blindly enable **-Werror** on a large project whose existing warnings have not been reviewed. You can start with the lint category you want to enforce, fix violations, and then add the rule to CI.

In Maven, Gradle, or an IDE, it is important to configure the exact compiler actually used in the build. Check the version with:

~~~bash
javac -version
~~~

A project might run on a newer JDK while the build still invokes a different compiler via a toolchain or build system configuration. When no warning appears, verify the compiler and compilation arguments before concluding the code has no issues.

## 5. Identifying the Cause from the Lock Type

Warnings commonly appear when the static type of the lock expression is a value-based class:

~~~java
Integer lock = Integer.valueOf(10);

synchronized (lock) {
    performUpdate();
}
~~~

Similar forms also need fixing:

~~~java
Long lock = Long.valueOf(10L);
Boolean lock = Boolean.TRUE;
Optional<String> lock = Optional.of("task");
~~~

Do not use these instances as monitors. Changing **Integer** to **Long**, **Boolean**, **Optional**, or another value-based class does not solve the problem.

The compiler analyzes source code and the types it sees. If a reference is declared as **Object**, yet at runtime points to a value-based instance, the compiler may not detect that case at the synchronization site:

~~~java
Object lock = Integer.valueOf(10);

synchronized (lock) {
    performUpdate();
}
~~~

The absence of a warning on such a snippet does not prove the monitor is safe. Inspect where the object is created, what actual types may be assigned, and lock ownership. Also check calls to **wait()**, **notify()**, and **notifyAll()** because they operate on the object's monitor.

Warnings are a detection aid, not a proof that the entire program has no synchronization bugs.

## 6. Fixing with a Dedicated Object Lock for Instance State

If the state belongs to a single object, create a dedicated lock per instance:

~~~java
public class Account {
    private final Object lock = new Object();
    private long balance;

    public void deposit(long amount) {
        synchronized (lock) {
            balance += amount;
        }
    }

    public long getBalance() {
        synchronized (lock) {
            return balance;
        }
    }
}
~~~

Each **Account** has its own lock object. Threads operating on the same account coordinate through the same monitor; independent accounts do not need to contend for a global lock.

Characteristics of the fix:

- **private** keeps the lock inside the class.
- **final** keeps the lock reference unchanged after initialization.
- **new Object()** creates a dedicated identity for synchronization purposes.
- Reads and writes of the protected field must use the same monitor.

Do not return the lock via a getter or make the lock field **public**. If external code can obtain the lock and hold the monitor arbitrarily, the class loses control over the synchronization protocol.

## 7. Fixing with a Static Lock for Shared State

If multiple instances protect a shared static state, use a static lock:

~~~java
public class GlobalCounter {
    private static final Object LOCK = new Object();
    private static long count;

    public static void increment() {
        synchronized (LOCK) {
            count++;
        }
    }

    public static long getCount() {
        synchronized (LOCK) {
            return count;
        }
    }
}
~~~

All calls accessing **count** within the same class loader share the **LOCK** monitor. If replaced with an instance lock, each instance would have a different monitor and fail to protect the static variable against concurrent access from multiple instances.

Match the lock scope to the data scope:

| Data to Protect | Lock Declaration |
| --- | --- |
| Mutable field belonging to one instance | **private final Object lock = new Object()** |
| Shared static field in a class | **private static final Object LOCK = new Object()** |
| An independent numeric value needing only atomic updates | **AtomicInteger** or **AtomicLong** can be used |
| Queue exchanging data between threads | **BlockingQueue** can be used |

## 8. Consistent Synchronization and Avoiding Post-Fix Bugs

Replacing the lock expression is only part of the fix. You must ensure all related read and write paths follow the same protocol.

For example, if **balance** is updated under **lock**, the read method must also acquire the same lock:

~~~java
public long getBalance() {
    synchronized (lock) {
        return balance;
    }
}
~~~

Unlocking a monitor happens-before a subsequent successful lock on the same monitor according to the Java Memory Model. This **happens-before** relationship ensures that reading threads observe changes made inside the synchronized region.

When fixing a warning, also review:

1. Are any read or write paths accessing the field outside the lock?
2. Do multiple fields form an invariant that must be updated within the same synchronized region?
3. Does any code acquire multiple locks in opposite orders?
4. Is I/O, network, or an external callback invoked while holding the monitor?
5. Are **wait()** or **notify()** called on an object different from the lock protecting the state?

If timeouts, try-lock, or interruptibility while waiting are needed, consider **ReentrantLock**. If only a single atomic value update is needed, **AtomicInteger** or **AtomicLong** may be more appropriate. Choose the tool based on the state and operations that need protection.

## 9. Process for Resolving Warnings in a Project

When the compiler reports **[synchronization]** or **[identity]**, you can follow this process:

1. Read the file name, line number, lint category, and expression pointed to by the **^** marker.
2. Identify the static type and actual runtime type of the object used as the monitor.
3. Identify the state the synchronized block protects and the threads that can access that state.
4. Choose a **private final Object** lock for instance state or **private static final Object** for shared static state.
5. Move all read, write, and **wait/notify** coordination operations to the same locking protocol.
6. Recompile with **-Xlint:identity** on a modern JDK or **-Xlint:synchronization** when working with JDK 16.
7. Run concurrency tests and re-verify invariants, lock acquisition order, and deadlock potential.

Do not handle warnings by turning off lint, switching to another wrapper, or adding **@SuppressWarnings** without clear analysis. The goal is to remove unguaranteed identity dependence from the synchronization design.

## 10. Conclusion

**-Xlint:synchronization** was the warning category name introduced alongside JEP 390 in JDK 16 to detect synchronization on value-based instances. In modern javac, **synchronization** is a deprecated alias for **identity**; new configurations should use **-Xlint:identity**.

When reading a warning, identify the type of the lock expression, the protected state, and the threads needing coordination. Fix it using a dedicated lock object with appropriate scope, keep the lock private and final, consistently synchronize reads and writes, and then recompile and test. This approach addresses the root cause of the warning and maintains a stable synchronization design in modern Java.

## References

- [JEP 390: Warnings for Value-Based Classes](https://openjdk.org/jeps/390)
- [JDK 16 Release Notes — JEP 390](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html)
- [The javac Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/javac.html)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Value-based Classes — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
- [JLS 27 — Synchronized Statements (Section 14.19)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.19)
- [JLS 27 — Happens-before Order (Section 17.4.5)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4.5)
- [ReentrantLock — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [AtomicInteger — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
