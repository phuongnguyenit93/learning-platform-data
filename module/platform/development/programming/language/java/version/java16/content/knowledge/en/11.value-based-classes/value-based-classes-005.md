# Why Synchronizing on Wrappers or Value-Based Objects Is Unsafe

In Java, the **synchronized** statement locks an object through the intrinsic monitor associated with that object's identity. This mechanism works well when the program owns a dedicated lock object that has stable identity and is used consistently by the threads needing coordination.

Wrapper classes such as **Integer**, **Long**, **Boolean** and many library classes such as **Optional** and **LocalDate** are value-based classes. Their contract focuses on value and does not guarantee a distinct identity for each instance. Therefore, using an instance from this group as a monitor can cause unrelated code to accidentally lock the same object, or cause threads that need coordination to lock different objects.

JEP 390 was introduced in JDK 16 to warn against this usage. The same principle still applies in modern Java: use a dedicated lock object controlled by the program, or an appropriate synchronization API in **java.util.concurrent**.

## 1. How Does synchronized Lock an Object's Monitor?

Every object in Java is associated with an intrinsic monitor. When a thread enters a **synchronized** block, it must acquire the monitor of the specified object. If another thread currently holds that monitor, the current thread must wait.

~~~java
private final Object lock = new Object();
private int balance;

public void deposit(int amount) {
    synchronized (lock) {
        balance += amount;
    }
}
~~~

In the example, synchronized calls on the same instance use the same **lock** object. The monitor ensures that only one thread at a time executes the code inside that block.

Monitors also establish visibility relationships in the Java Memory Model: an unlock action on a monitor happens-before every subsequent successful lock on that same monitor. Thus, changes made inside the synchronized region can be observed by a later thread according to the happens-before rule.

Two points must be distinguished:

- **Monitors are identity-based:** two variables coordinate via the same monitor only when they reference the same object.
- **equals() does not determine the monitor:** two objects may be equal according to **equals()** while still being two different objects with two separate monitors.

Consequently, a class having a value-based **equals()** does not automatically make the monitors of equal instances become a shared monitor. The **synchronized** statement does not call **equals()** or **hashCode()** to find a lock.

## 2. Why Are Wrappers Not Suitable Lock Objects?

Wrappers represent primitive values as objects. For example, **Integer** represents an **int** value. Java provides factories such as **Integer.valueOf()** and autoboxing to create wrappers conveniently.

~~~java
Integer first = Integer.valueOf(10);
Integer second = Integer.valueOf(10);

System.out.println(first.equals(second)); // true
~~~

The two wrappers represent the same integer. However, the value-based contract does not grant the program the right to assume that each value always has its own object or that creations of equal values must always share an object.

Some factories have caching per the API contract. For example, **Integer.valueOf(int)** guarantees instance reuse in the range from **-128** to **127**, and implementations may cache additional values. Thus, two independent pieces of code may receive the same wrapper from the cache even though they had no intention of sharing a lock.

Unsafe example:

~~~java
public class Inventory {
    private static final Integer LOCK = Integer.valueOf(1);
    private int quantity;

    public void add(int amount) {
        synchronized (LOCK) {
            quantity += amount;
        }
    }
}
~~~

The **LOCK** field looks like a private lock because it is declared **private static final**. Yet the referenced object is still a value-based **Integer** and may be an instance shared from the cache. Another piece of code in the same JVM can also obtain that exact same instance:

~~~java
synchronized (Integer.valueOf(1)) {
    // An operation unrelated to Inventory
}
~~~

Two pieces of code can unintentionally contend for the same monitor. This reduces independence between components and can cause unexpected waiting.

The following usage is also unsafe:

~~~java
public void updateUser(int userId) {
    synchronized (Integer.valueOf(userId)) {
        // Update user data
    }
}
~~~

If two calls receive the same wrapper instance, they share a monitor. If the runtime does not reuse instances for a given value, the calls may use different monitors even though the program thinks it is locking by the same user ID. Wrapper identity is not a business-level lock management mechanism.

## 3. Risks Stemming from Both Caching and the Value-Based Contract

There are two situations to understand clearly.

### Different Places May Share a Monitor Unexpectedly

For values within the cached range, matching factory or boxing calls may receive the same object. If multiple components use that wrapper as a lock, they inadvertently depend on the same monitor.

Consequences may include:

- One piece of code must wait for another completely unrelated piece of code.
- Performance degrades due to monitor contention.
- Lock ordering becomes hard to predict when components nest multiple synchronized blocks.
- A new library or piece of code can introduce lock conflicts that the original author did not anticipate.

### Equal Instances Are Not Necessarily the Same Monitor

For values outside the guaranteed cache range, the factory may return different instances. Two instances are still equal according to **equals()**, but each instance has its own monitor.

If two threads need to protect the same state and each thread locks a different instance, they do not exclude each other. Both can enter the code region that the program assumed was protected.

~~~java
Integer lockA = Integer.valueOf(1000);
Integer lockB = Integer.valueOf(1000);

// No guarantee that lockA and lockB are the same object
// Two synchronized blocks may lock two different monitors.
~~~

You cannot fix the problem by picking a value within the cache range. Doing so causes the lock to potentially be shared with other code. What is needed is an object created specifically for synchronization with clear ownership.

## 4. Value-Based Classes Do Not Promise Stable Identity

Value-based classes are designed so that the program focuses on the instance's value. Instances equal according to **equals()** are considered interchangeable in the operations defined by the class.

This contract gives libraries and the JVM greater flexibility in creating, reusing, or representing values. Programs should not rely on:

- Two creations of equal values definitely receiving two different objects.
- Two creations of equal values definitely receiving the same object.
- An instance's identity hash code being a unique identifier for the value.
- An instance's monitor being a synchronization resource exclusively owned by the current code.

Even if a current JDK version still allows locking on that instance, this does not create a long-term identity guarantee for the application. The JDK may change how value-based instances are represented or optimized in future versions.

This explains why **synchronized** on a wrapper is a design flaw even when the program has not yet observed errors or contention in the current environment.

## 5. How Does JEP 390 Help Detect Misuse?

JEP 390 was introduced in JDK 16 under the title **Warnings for Value-Based Classes**. This JEP marks value-based classes in the platform library so JDK tools can identify them and adds warnings when a program uses a value-based instance where identity is required, especially in synchronization.

Warnings help detect issues at compile time and at runtime. They are a signal to fix the lock design, not a mechanism that automatically substitutes monitors.

### Warnings from javac

On modern JDKs, you can enable the **identity** lint category:

~~~bash
javac -Xlint:identity -d out src/example/Main.java
~~~

This warning category covers using value-based classes where identity is required. It is enabled by default in current javac configurations; explicitly specifying the option shows checking intent in build scripts or CI configurations.

Example that can trigger a warning:

~~~java
Integer lock = Integer.valueOf(1);

synchronized (lock) {
    System.out.println("Updating state");
}
~~~

The compiler can detect this case because the static type of the lock expression is **Integer**. However, not every case of identity dependence can be detected statically. The absence of warnings does not mean the code is guaranteed safe.

### Runtime Diagnostics on HotSpot

JEP 390 also added the ability to diagnose synchronization on value-based instances in HotSpot. When testing an application, you can run with the option:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:DiagnoseSyncOnValueBasedClasses=2 -jar app.jar
~~~

Mode **2** instructs HotSpot to log a warning when synchronization on a value-based instance is detected. This is a diagnostic option intended for application auditing and migration; verify the option on the exact HotSpot distribution and version being used.

Compiler warnings and runtime diagnostics complement each other: the compiler checks cases recognizable from source code, while runtime diagnostics help find actual execution paths. When a warning is found, fix the lock object in the code rather than merely disabling the warning.

## 6. Safe Replacement with a Dedicated Lock Object

The common solution is to create an **Object** dedicated to serving as a lock. Do not use a wrapper or another value-based class.

### Dedicated Lock per Instance

If each object manages its own state, create a private lock inside the instance:

~~~java
public class Account {
    private final Object lock = new Object();
    private long balance;

    public void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }

        synchronized (lock) {
            balance += amount;
        }
    }

    public long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
~~~

Each **Account** has its own lock object. Operations on the same account coordinate via the same monitor; operations on two different accounts can proceed concurrently.

Keep the lock field **private final** so external code cannot obtain or replace the lock. Do not return the lock via a getter and do not use this lock for other purposes.

### Shared Lock for Static State

If multiple instances protect a shared static state, the lock must be shared at the class level:

~~~java
public class GlobalCounter {
    private static final Object LOCK = new Object();
    private static long count;

    public static void increment() {
        synchronized (LOCK) {
            count++;
        }
    }

    public static long value() {
        synchronized (LOCK) {
            return count;
        }
    }
}
~~~

Here, all calls protecting the same **count** variable use a single monitor. Match the lock scope to the scope of the state being protected: instance state uses an instance lock, static state uses a static lock.

### Do Not Use this or the Class Object Arbitrarily

Instance methods declared **synchronized** lock the monitor of **this**. Static methods declared **synchronized** lock the monitor of the corresponding **Class** object.

~~~java
public synchronized void update() {
    // Locks this
}

public static synchronized void updateAll() {
    // Locks the Class monitor
}
~~~

These remain valid Java mechanisms, but should only be used when monitor ownership is clear and the object will not be used unexpectedly as a lock by external code. For libraries or widely shared classes, a private **private final Object** lock usually provides better control.

## 7. When Should ReentrantLock or Other Synchronization APIs Be Used?

Intrinsic monitors with **synchronized** are suitable for short critical sections and simple lock structures. If finer control is needed, Java provides modern APIs in **java.util.concurrent**.

Example using **ReentrantLock**:

~~~java
import java.util.concurrent.locks.ReentrantLock;

public class JobQueue {
    private final ReentrantLock lock = new ReentrantLock();
    private int completedJobs;

    public void markCompleted() {
        lock.lock();
        try {
            completedJobs++;
        } finally {
            lock.unlock();
        }
    }

    public int completedJobs() {
        lock.lock();
        try {
            return completedJobs;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Always place **unlock()** in a **finally** block so the lock is released even if code inside the critical section throws an exception.

Consider the following options:

| Need | Appropriate API |
| --- | --- |
| Protecting a short, simple block of code | **synchronized** with a private lock |
| Needing try-lock, timeout, or interruptibility while waiting | **ReentrantLock** |
| Counting concurrent events across many writer threads | **LongAdder** |
| Updating a single value atomically | **AtomicInteger**, **AtomicLong** |
| Exchanging data between threads | **BlockingQueue** |
| Waiting for a group of tasks to complete | **CountDownLatch** or **Phaser** |

Choose the API based on thread coordination requirements. Do not create wrappers or value-based instances as locks to simulate features already provided by the concurrency library.

## 8. Process for Auditing synchronized on Wrappers in a Project

When upgrading a project to a newer JDK or addressing JEP 390 warnings, you can audit using these steps:

1. Search for **synchronized** blocks whose lock expression is a wrapper such as **Integer**, **Long**, **Boolean**, or another value-based class.
2. Check **synchronized** methods and calls to **wait()**, **notify()**, **notifyAll()** on value-based instances.
3. Determine whether the protected state belongs to a single instance, the entire class, or a shared resource.
4. Create a private **Object** lock at the right scope, or switch to a synchronization API in **java.util.concurrent**.
5. Run the compiler with **-Xlint:identity** and inspect critical paths with HotSpot diagnostics if needed.
6. Re-verify lock scope, lock acquisition order, and visibility relationships after making changes.

Do not simply change **Integer** to **Long**, **Boolean**, **Optional**, or another immutable class. If that class is value-based, the identity issue remains. Also do not simply bump the lock value outside the cache range: that makes behavior depend on implementation details instead of resolving monitor ownership.

## 9. Conclusion

**synchronized** relies on object identity to acquire a monitor. Wrappers and value-based classes represent values and do not provide stable or exclusive identity guarantees for synchronization logic. Wrapper caching can cause unrelated code to share a monitor; instances that are equal yet have different identities can also cause threads needing coordination to lock different monitors by mistake.

JEP 390 helps detect certain misuses via compiler warnings and HotSpot diagnostics. The lasting fix is to create a private **Object** lock, keep lock ownership clear, and choose **ReentrantLock**, **AtomicInteger**, **BlockingQueue**, or other concurrency APIs when appropriate.

## References

- [JEP 390: Warnings for Value-Based Classes](https://openjdk.org/jeps/390)
- [Value-based Classes — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
- [JLS 27 — Synchronization (Section 17.1)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.1)
- [Integer — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Integer.html)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [ReentrantLock — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [AtomicInteger — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [BlockingQueue — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
