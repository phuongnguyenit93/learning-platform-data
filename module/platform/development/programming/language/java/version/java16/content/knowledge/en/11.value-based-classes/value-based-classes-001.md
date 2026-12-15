# JEP 390 and the Meaning of Identity Warnings on Value-Based Classes

JEP 390 was introduced in JDK 16 to help developers recognize an easily overlooked design mistake: relying on object identity for classes designed to represent values. Classes such as **Integer**, **Optional**, and **LocalDate** can be substituted with another instance having the same value without changing the meaning of a computation. Therefore, a program must not depend on whether two variables point to the same instance.

This principle still applies in modern Java. The Java SE 27 documentation continues to advise against distinguishing value-based class instances with **==**, using them as monitors for synchronization, or using them in places that require stable identity. JEP 390 provides compiler and JVM warnings to detect certain cases of misuse.

## 1. What Is a Value-Based Class?

A value-based class is a class whose usage contract is based on the value of an instance rather than the identity of the instance. Some examples in the Java library include:

- Primitive wrapper classes such as **Integer**, **Long**, **Boolean**, and **Double**.
- **Optional**, **OptionalInt**, **OptionalLong**, and **OptionalDouble**.
- Many classes in **java.time**, such as **LocalDate**, **LocalTime**, **LocalDateTime**, **Instant**, and **Duration**.

According to the Java SE documentation, value-based classes have the following key characteristics:

1. All instance fields declared by the class are **final**. Fields may still reference mutable objects, so it should not be inferred that every value-based class is deeply immutable.
2. **equals()**, **hashCode()**, and **toString()** are computed from the state of the instance, not based on identity.
3. Two instances that are equal according to **equals()** are interchangeable in the class's operations without changing observable behavior.
4. The class does not use the instance's monitor for synchronization.
5. The class makes no guarantee that each instance creation yields a new identity. Factory methods may return the same reference for two creations that produce equal values.
6. The class is **final** and has an inheritance hierarchy constrained by the value-based contract.

The most important point is that **instance identity is not part of the contract that a program is allowed to rely on**. The JVM currently still represents many of these classes with ordinary object references, but that does not create a guarantee that each value always has its own object or that an object will always retain its identity.

A value-based class is also not synonymous with just any class that has **equals()** or **final** fields. Check the class's API documentation to know whether it is declared as value-based.

## 2. Distinguishing Value Equality and Object Identity

In Java, the following two comparisons answer two different questions:

- **==** with two references checks whether they point to the same object.
- **equals()** checks whether two objects are considered equal according to the class's contract.

For value-based classes, the program should care about value. For example:

~~~java
Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // No guarantee about the result
~~~

The two variables have the same numeric value, so **equals()** returns **true**. The result of **==** depends on how the runtime creates or reuses instances. The API does not guarantee that two factory calls will create two different objects, nor does it guarantee that they must share the same object. Therefore, do not use the result of **==** to decide whether these two values are equal.

When you need a comparison that also handles **null**, you can use **Objects.equals()**:

~~~java
import java.util.Objects;

Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

if (Objects.equals(first, second)) {
    System.out.println("Both values are equal");
}
~~~

Comparing against **null** remains valid:

~~~java
if (first == null) {
    System.out.println("No value yet");
}
~~~

Here **==** only checks whether the reference is **null**; it does not use identity to distinguish two value-based instances.

### Distinguishing hashCode and Identity Hash Code

The ordinary **hashCode()** of a value-based class is computed from its value. This behavior is necessary for collections based on **equals()** and **hashCode()** to work properly.

Conversely, **System.identityHashCode(object)** obtains the object's identity hash code, bypassing the class's **hashCode()** override. Do not use this result to identify or distinguish value-based instances.

~~~java
Integer amount = Integer.valueOf(500);

int valueHash = amount.hashCode();
int identityHash = System.identityHashCode(amount);
~~~

These two values serve different purposes. For value-based classes, use the ordinary **hashCode()** when working with values; avoid building logic based on the identity hash code.

## 3. Why Should You Not Synchronize on Value-Based Classes?

Every Java object has an intrinsic monitor that can be used with the **synchronized** statement, **wait()**, and **notify()**. This synchronization approach is only correct when the program controls the lock object and ensures that the threads needing coordination use the same lock.

Value-based classes do not guarantee this. Factory methods can reuse instances, so independent pieces of code may accidentally synchronize on the same monitor. The runtime is also permitted to change how instances are allocated or reused in future versions.

The following example is unsafe usage:

~~~java
public class Counter {
    private static final Integer LOCK = Integer.valueOf(1);
    private int value;

    public void increment() {
        synchronized (LOCK) {
            value++;
        }
    }
}
~~~

**Integer** is a value-based class. A value created via a factory may share an instance with other code. When that happens, unrelated components may contend for the same monitor. Conversely, if a program assumes that each creation of an equal value will have a separate monitor, that assumption is not guaranteed by the API either.

Use a dedicated lock object with stable identity controlled by the class:

~~~java
public class Counter {
    private final Object lock = new Object();
    private int value;

    public void increment() {
        synchronized (lock) {
            value++;
        }
    }

    public int getValue() {
        synchronized (lock) {
            return value;
        }
    }
}
~~~

For a lock shared across instances, you can declare a private lock object of the form **private static final Object**. Do not replace the lock with **Integer**, **Long**, **Boolean**, **Optional**, or another value-based class.

The same rule applies to **wait()**, **notify()**, and **notifyAll()**, because these methods are tied to the object's monitor. If thread coordination is needed, use a dedicated lock or high-level synchronization utilities such as **ReentrantLock**, **BlockingQueue**, **CountDownLatch**, or appropriate APIs in **java.util.concurrent**.

## 4. What Warnings Does JEP 390 Provide?

JEP 390 was released with Java 16 and has three notable parts regarding identity:

- The JDK marks value-based classes in the platform library with the internal annotation **jdk.internal.ValueBased**. This annotation helps JDK tools recognize classes that must follow the value-based contract; it is not a public API for applications to import and use.
- **javac** adds warnings when it detects certain uses of value-based instances in places that require identity, especially synchronizing on an instance.
- HotSpot adds runtime diagnostic capabilities when a program synchronizes on a value-based instance.

A warning does not mean every running piece of code will immediately throw an exception. The issue is that the program is relying on behavior the API does not guarantee. Current Java SE documentation clearly states that identity-related behavior may change in future versions; for example, synchronization operations may fail.

### Enabling Warnings from javac

With JDK 27, the current lint category is **identity**:

~~~bash
javac -Xlint:identity -d out src/example/Main.java
~~~

The JDK 27 **javac** documentation states that **identity** warns about using a value-based class where an identity class is required, and this category is enabled by default. The older name **synchronization** is retained as an alias with the same effect, but it has been deprecated; when configuring newly, use **-Xlint:identity**.

You can instruct the compiler to treat warnings in this category as errors to prevent new code from introducing unsafe identity usage into the project:

~~~bash
javac -Xlint:identity -Werror:identity -d out src/example/Main.java
~~~

The compiler can only detect cases it can recognize from source code and type information. Therefore, the absence of warnings does not prove that the program has no identity-dependent logic.

### Runtime Synchronization Diagnostics on HotSpot

When you need to find actual execution paths that synchronize on value-based classes, HotSpot provides a diagnostic option:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:DiagnoseSyncOnValueBasedClasses=2 -jar app.jar
~~~

In mode **2**, the JVM logs a message when it detects synchronization on a value-based instance. Mode **1** causes the JVM to terminate with a fatal error upon detecting this case; the default mode **0** disables diagnostics. This is a HotSpot diagnostic option, useful when auditing or migrating applications; it should not be treated as a synchronization mechanism or a substitute for fixing the code.

## 5. Other Places to Avoid Identity Dependence

Besides **==** and **synchronized**, check the following cases:

| Usage | Issue | How to Handle |
| --- | --- | --- |
| Comparing two instances with **==** | Relies on whether two variables point to the same object | Use **equals()** or **Objects.equals()** |
| Calling **System.identityHashCode()** | Relies on the identity hash code | Use value-based **hashCode()** |
| Using a value-based instance as a key in **IdentityHashMap** | **IdentityHashMap** compares keys using **==** | Use **HashMap** if you want comparison by **equals()** |
| Using an instance as a monitor or calling **wait()**/**notify()** on it | No guarantee of exclusive ownership of the monitor | Use a dedicated lock object or an appropriate synchronization API |
| Using an instance as the referent of **WeakReference**, **SoftReference**, or **PhantomReference** | The referent's identity is unreliable under the value-based contract | Choose an object with stable identity as the referent |

**HashMap** and **HashSet** are suitable for value-based classes because they rely on **equals()** and **hashCode()**. **IdentityHashMap** serves a different purpose: it intentionally compares by identity. Only use this collection when the algorithm truly needs to distinguish objects by identity and the keys have an appropriate identity contract.

The Java SE 27 documentation also advises against using value-based instances as referents of reference objects in **java.lang.ref**, because these instances do not have reliable identity. This is an easily overlooked case when designing caches or object-tracking mechanisms.

## 6. How to Read and Handle Warnings in a Project

When encountering warnings related to value-based classes, determine whether the code needs value or identity:

1. If you need to check whether two values are equal, switch to **equals()** or **Objects.equals()**.
2. If you need a lock to protect shared state, create a private lock object and keep lock ownership inside the class.
3. If you need a value-based collection, use a collection based on **equals()** and **hashCode()**.
4. If the code truly needs identity, design an object with stable identity and use that object for this purpose.
5. Also inspect library calls, callbacks, and indirect synchronization code; a warning may originate from another class in the application.

Do not disable warnings or add **@SuppressWarnings** just to clean up build output. Only consider suppressing when you have verified the code's contract and have a clear technical reason; with value-based classes, the standard fix is to change the object used for the identity operation.

## 7. Conclusion

JEP 390 reminds developers that a value and the object holding that value are two different concepts. For value-based classes, the API contract guarantees the meaning of the value, not the identity of each instance. Therefore, compare with **equals()**, use **hashCode()** by value, avoid identity hash codes, and do not use instances as monitors or referents of reference objects.

In JDK 27, pay attention to the **identity** lint warning; this is the current name replacing the deprecated **synchronization** alias. When you need to inspect actual execution paths further, you can use HotSpot's diagnostic option in a test environment.

## References

- [JEP 390: Warnings for Value-Based Classes](https://openjdk.org/jeps/390)
- [Value-based Classes — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [JDK 16 Release Notes — JEP 390](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html)
- [HotSpot runtime flags — OpenJDK source](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/globals.hpp)
