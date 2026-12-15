# Choosing a Dedicated Private Lock for State Requiring Synchronization

When multiple threads concurrently access and modify state, the program needs a coordination mechanism to avoid race conditions. In Java, **synchronized** uses an object's intrinsic monitor as a lock. For this mechanism to work properly, threads protecting the same state must consistently use the same monitor.

A common and easily controllable design approach is creating a dedicated lock object with **new Object()**, stored in a **private final** field. The lock is kept inside the class and cannot be obtained or replaced by external code. The scope of the lock must match the scope of the protected state: each instance has its own lock for instance-specific state, whereas shared static state requires a shared static lock.

This lesson covers how to choose and encapsulate locks, protect data consistently, organize multiple locks to avoid deadlocks, and select appropriate synchronization APIs in modern Java.

## 1. Why Is a Dedicated Lock Object Needed?

A **synchronized** block has the form:

~~~java
synchronized (lock) {
    // Code region to protect
}
~~~

When a thread enters the block, it must acquire the monitor of the object referenced by **lock**. Another thread attempting to enter a synchronized block on the same object must wait until the monitor is released.

You can create a dedicated lock object:

~~~java
private final Object lock = new Object();
~~~

This field has three key characteristics:

- **private:** code outside the class cannot directly obtain the lock to synchronize arbitrarily.
- **final:** the lock reference cannot be reassigned to another object after initialization.
- **New Object:** each time an instance of the class is created, it receives its own lock object with a stable identity throughout that instance's lifetime.

A private lock helps the class control which code blocks participate in protecting state. When all data read and write operations follow the same locking protocol, the program can maintain consistency across threads.

Do not use values with unsuitable identities as locks, such as **Integer**, **Long**, **Boolean**, **String literals**, **Optional**, or other value-based classes. A dedicated lock object should be created specifically for synchronization purposes.

## 2. Choosing Lock Scope According to State Scope

An important decision is determining whether data belongs to each object or is shared across all instances.

### Per-Instance State: private final Object

Suppose each account has its own balance. Reads and updates to the same account's balance must be synchronized, while two different accounts can operate independently.

~~~java
public class Account {
    private final Object lock = new Object();
    private long balance;

    public Account(long initialBalance) {
        if (initialBalance < 0) {
            throw new IllegalArgumentException("Invalid initial balance");
        }
        this.balance = initialBalance;
    }

    public void deposit(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }

        synchronized (lock) {
            balance += amount;
        }
    }

    public boolean withdraw(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }

        synchronized (lock) {
            if (balance < amount) {
                return false;
            }

            balance -= amount;
            return true;
        }
    }

    public long getBalance() {
        synchronized (lock) {
            return balance;
        }
    }
}
~~~

Each **Account** instance has its own lock object. Threads operating on the same account contend on the same monitor, while operations on two different accounts do not need to share a lock.

For example:

~~~java
Account accountA = new Account(1_000);
Account accountB = new Account(2_000);
~~~

**accountA** and **accountB** have independent state, and each object has its own lock. This allows greater concurrency when operations are unrelated.

One rule to uphold is that every access path to **balance** must follow the same synchronization mechanism. If a method reads or writes this field outside a **synchronized (lock)** block, synchronization guarantees may be broken.

### Shared Static State: private static final Object

If multiple instances access a static variable, a per-instance lock is not enough to protect that data. Each instance has its own monitor, so two threads on two different instances could still concurrently update the same static variable.

Use a shared static lock instead:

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

All instances and static calls within the same class loader use the same **LOCK** object. Therefore, reads and writes to **count** are coordinated on the same monitor.

If you used a non-**static** **private final Object** in this case, each instance would have a different lock and fail to protect the static variable from concurrent accesses across multiple instances.

### Comparing the Two Lock Choices

| Characteristic | Instance Lock | Static Lock |
| --- | --- | --- |
| Declaration | **private final Object lock** | **private static final Object LOCK** |
| Number of locks | One lock per instance | One lock shared at the class level |
| Suitable state | Fields belonging to each object | Static fields or class-level shared resources |
| Concurrency level | Independent instances can operate concurrently | Operations sharing the monitor must acquire the lock one by one |
| Example | Balance of each account | Class-wide shared counter |

Do not choose a lock based solely on method names. Precisely identify which state needs protection and which threads can access that state concurrently.

## 3. Encapsulating the Lock to Control Access

The synchronization lock is part of the class's internal design. If the lock is made public or returned via a getter, external code could use the same monitor for other purposes.

Example to avoid:

~~~java
public class SharedState {
    public final Object lock = new Object();
    private int value;
}
~~~

External code could write:

~~~java
synchronized (sharedState.lock) {
    // Locking outside the class
}
~~~

When that happens, the class no longer retains full control over monitor usage. External code might hold the lock for too long or acquire multiple locks in an inconsistent order, causing contention and deadlocks.

Better design:

~~~java
public class SharedState {
    private final Object lock = new Object();
    private int value;

    public void update(int newValue) {
        synchronized (lock) {
            value = newValue;
        }
    }

    public int getValue() {
        synchronized (lock) {
            return value;
        }
    }
}
~~~

The lock is only used inside the class. Public methods provide the required behavior, while thread coordination details remain encapsulated.

### Why Is final Needed?

If the lock reference can change, threads can accidentally synchronize on different objects.

For example:

~~~java
private Object lock = new Object();

public void update() {
    synchronized (lock) {
        // Update state
    }
}
~~~

If one thread reassigns **lock** while another thread is using the old value, subsequent calls may lock a different monitor. At that point, they are no longer coordinating on the same lock.

The declaration:

~~~java
private final Object lock = new Object();
~~~

keeps the lock reference unchanged throughout the instance's lifetime. This is the right choice for a dedicated monitor lock.

**final** protects the reference from reassignment; it does not replace data synchronization rules by itself. Protected fields still must be accessed using the same locking protocol.

## 4. Consistently Synchronizing All Reads and Writes

A lock only works when every operation involving the protected state follows the synchronization protocol.

Consider the example:

~~~java
public class Stock {
    private final Object lock = new Object();
    private int quantity;

    public void add(int amount) {
        synchronized (lock) {
            quantity += amount;
        }
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

The **add()** method uses the lock, but **getQuantity()** reads the data outside the synchronized region. This does not establish a consistent protection protocol for the **quantity** field. The reading thread does not acquire the same monitor, so there is no corresponding happens-before relationship with the protected write.

Fix this by using the same lock:

~~~java
public int getQuantity() {
    synchronized (lock) {
        return quantity;
    }
}
~~~

When all read and write operations acquire the same monitor, the previous thread's unlock happens-before the next successful lock on that same monitor. This is the **happens-before** relationship in the Java Memory Model, ensuring visibility of changes made inside the synchronized region.

If a field is only accessed under the same monitor, it is normally unnecessary to add **volatile** to that field itself. If some access paths lie outside the monitor, redesign the synchronization protocol rather than assuming **synchronized** on one method protects the entire state.

### Protecting an Invariant Rather Than Individual Fields

An invariant is a condition that must always hold across multiple fields. For example, an inventory system has available quantity and reserved quantity:

~~~java
public class Inventory {
    private final Object lock = new Object();
    private int available;
    private int reserved;

    public void reserve(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException();
        }

        synchronized (lock) {
            if (available < amount) {
                throw new IllegalStateException("Insufficient stock");
            }

            available -= amount;
            reserved += amount;
        }
    }

    public int getAvailable() {
        synchronized (lock) {
            return available;
        }
    }

    public int getReserved() {
        synchronized (lock) {
            return reserved;
        }
    }
}
~~~

The two fields **available** and **reserved** together describe an inventory's state. Moving units from available to reserved must occur within the same synchronized region. If each field were locked separately, another thread could observe an intermediate state that violates the invariant.

Choose a lock scope wide enough to protect the entire change that needs to be treated as an atomic operation.

## 5. Reducing Contention by Choosing the Right Lock Granularity

A single lock for an entire application may be simple, but easily forces unrelated threads to wait for each other. Conversely, splitting into too many locks increases complexity and deadlock risk.

You can choose according to these principles:

- Use one lock for a group of states that must maintain a shared invariant.
- Use independent locks when groups of states do not depend on one another.
- Keep synchronized regions short, including only the operations that require protection.
- Avoid performing I/O, network calls, waiting for tasks, or invoking external callbacks while holding a lock.
- Evaluate performance via profiling and realistic load before splitting locks.

For example, an object with two independent groups of data:

~~~java
public class UserSession {
    private final Object profileLock = new Object();
    private final Object preferenceLock = new Object();

    private String displayName;
    private boolean notificationsEnabled;

    public void updateDisplayName(String name) {
        synchronized (profileLock) {
            displayName = name;
        }
    }

    public void setNotificationsEnabled(boolean enabled) {
        synchronized (preferenceLock) {
            notificationsEnabled = enabled;
        }
    }
}
~~~

The two independent update operations can proceed concurrently. However, if an operation needs to read or update both groups of data under a single invariant, the design must define a clear combined locking protocol.

Do not split locks solely to reduce wait time without first identifying the relationships between fields. One lock protecting an invariant is usually easier to understand and safer than many small locks without coordination rules.

## 6. Avoiding Deadlocks When Multiple Locks Must Be Acquired

Deadlocks can occur when threads wait for each other's locks in a cycle.

For example:

~~~java
synchronized (lockA) {
    synchronized (lockB) {
        // Work
    }
}
~~~

If the first thread acquires **lockA** and then waits for **lockB**, while the second thread acquires **lockB** and then waits for **lockA**, both may wait indefinitely.

An important way to reduce this risk is to establish a consistent lock acquisition order across the entire application. For example, if two accounts must be locked simultaneously during a funds transfer, sort them by a unique identifier before acquiring locks.

~~~java
// Idea: always acquire the lock for the account with the smaller ID first,
// then acquire the lock for the account with the larger ID.
~~~

If two resources have no natural ordering, you can design a shared coordinating lock or use another locking mechanism that supports ordering and timeouts. Do not construct an ordering based on **hashCode()** values because hash codes can collide and are not unique identifiers.

Some practical guidelines:

1. Define a lock acquisition order for resources that may be locked simultaneously.
2. Apply the same order in every code path.
3. Do not call external code while holding multiple locks.
4. Keep synchronized regions short and avoid waiting for another task that needs the currently held lock.
5. When timeouts or cancellation of waiting is needed, consider **ReentrantLock**.

## 7. When to Use synchronized and When to Use Other APIs?

A **private final Object** lock is well suited for simple critical sections where operations need to coordinate on one monitor. Modern Java also provides specialized synchronization tools.

| Need | Suitable Solution |
| --- | --- |
| Protecting a group of fields with a shared invariant | **synchronized** with a private lock |
| Needing timeout, tryLock, or interruptibility while waiting for a lock | **ReentrantLock** |
| Updating an independent numeric value atomically | **AtomicInteger**, **AtomicLong** |
| Many threads writing and reading statistical counters | **LongAdder** |
| Exchanging data between threads | **BlockingQueue** |
| Waiting for a group of tasks to finish | **CountDownLatch**, **Phaser** |

Example with **ReentrantLock**:

~~~java
import java.util.concurrent.locks.ReentrantLock;

public class TaskCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int completed;

    public void increment() {
        lock.lock();
        try {
            completed++;
        } finally {
            lock.unlock();
        }
    }

    public int getCompleted() {
        lock.lock();
        try {
            return completed;
        } finally {
            lock.unlock();
        }
    }
}
~~~

The lock must be released in **finally**, even if code in the critical section throws an exception.

If you only protect an independent numeric variable with atomic increment or decrement operations, **AtomicInteger** can be simpler:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class RequestCounter {
    private final AtomicInteger count = new AtomicInteger();

    public void recordRequest() {
        count.incrementAndGet();
    }

    public int getCount() {
        return count.get();
    }
}
~~~

There is no need to create an extra private monitor if an atomic API already meets the requirement. Conversely, when multiple fields must be updated as a consistent unit, a shared lock is usually better suited than using several separate atomic variables.

## 8. Reviewing Lock Design in a Project

When designing a class with state shared across threads, check the following points:

1. Identify mutable fields needing protection and the invariants among them.
2. Determine whether the state belongs to each instance or is shared at the class level.
3. Choose **private final Object** or **private static final Object** according to the proper scope.
4. Ensure all related read and write operations use the same synchronization protocol.
5. Do not expose or return lock references to external code.
6. Keep synchronized regions short and avoid calling I/O, network, or callbacks while holding locks.
7. If multiple locks must be acquired, establish a consistent lock acquisition order.
8. Choose **ReentrantLock** or APIs in **java.util.concurrent** when specialized features are needed.
9. Test concurrent multi-threaded scenarios and measure performance under representative load.

A good lock design lets readers immediately see which state is protected, who owns the lock, and which operations must coordinate with each other.

## 9. Conclusion

**private final Object lock = new Object()** is a simple and reliable way to create a dedicated monitor for an instance's state. For static data shared among instances, use **private static final Object** so all operations requiring coordination acquire the same monitor.

Keep locks private and final, consistently synchronize all reads and writes, protect invariants within the same critical section, and define a lock ordering when multiple monitors are needed. When requirements exceed what **synchronized** offers, choose **ReentrantLock**, atomic classes, or appropriate concurrency utilities. These principles help keep Java code controllable, maintainable, and safe in multi-threaded environments.

## References

- [JLS 27 — Synchronized Statements (Section 14.19)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.19)
- [JLS 27 — Happens-before Order (Section 17.4.5)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4.5)
- [Object — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html)
- [ReentrantLock — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [AtomicInteger — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [LongAdder — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [BlockingQueue — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [CountDownLatch — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Phaser — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Phaser.html)
