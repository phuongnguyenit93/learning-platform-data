# Controlling InheritableThreadLocal Inheritance via Thread Builder

When creating a child thread, Java by default propagates existing **InheritableThreadLocal** values from the creating thread to the new thread. In Java 21, you can control this behavior using **Thread.Builder.inheritInheritableThreadLocals(boolean)**. Set the value to **false** so the new thread does not receive those inherited values; the default value is **true**.

This setting is available on both builders that create platform threads and builders that create virtual threads. It is useful when creating independent tasks that should not automatically carry the current thread's context, or when you want to explicitly define what data crosses thread-creation boundaries.

## 1. How InheritableThreadLocal Works When a Thread Is Created

**ThreadLocal<T>** holds a separate value per thread. Ordinary ThreadLocal values are not propagated from a parent thread to a child thread.

**InheritableThreadLocal<T>** extends ThreadLocal and adds an inheritance mechanism. When a new thread is created, it receives initial values from the InheritableThreadLocals that currently hold values in its creating thread. By default, the child thread's value is the same as the parent thread's value.

~~~java
class InheritableContext {
    static final InheritableThreadLocal<String> REQUEST_ID =
            new InheritableThreadLocal<>();

    static void run() throws InterruptedException {
        REQUEST_ID.set("request-42");

        Thread child = new Thread(() ->
                System.out.println(REQUEST_ID.get()));

        child.start();
        child.join();
    }
}
~~~

The child thread in the example receives the value **request-42**. Inheritance occurs when the child Thread object is created, not when **start()** is called. Consequently, if the value in the parent thread changes after the child thread has been created, the child thread's inherited value does not update automatically.

An ordinary **ThreadLocal** does not have this inheritance behavior. If the child thread calls **get()** on a ThreadLocal that has not been set, it receives the initial value from **initialValue()** or the supplier provided to **ThreadLocal.withInitial(...)**.

## 2. Builders Allow Inheritance by Default

Java 21 provides two builders:

- **Thread.ofPlatform()** creates platform threads.
- **Thread.ofVirtual()** creates virtual threads.

Both share the **inheritInheritableThreadLocals(boolean)** method declared on Thread.Builder. The default is **true**, so unless configured otherwise, new threads continue to receive InheritableThreadLocal values from their creating thread.

~~~java
class DefaultInheritance {
    static final InheritableThreadLocal<String> CONTEXT =
            new InheritableThreadLocal<>();

    static void startChildren() throws InterruptedException {
        CONTEXT.set("tenant-A");

        Thread platform = Thread.ofPlatform()
                .start(() -> System.out.println(CONTEXT.get()));

        Thread virtual = Thread.ofVirtual()
                .start(() -> System.out.println(CONTEXT.get()));

        platform.join();
        virtual.join();
    }
}
~~~

Both threads created in the example inherit the value **tenant-A**. If you do not want context propagated, configure the builder before creating the thread.

## 3. Disabling Inheritance with inheritInheritableThreadLocals(false)

Call **inheritInheritableThreadLocals(false)** on the builder so the created thread does not receive initial values from its creating thread's InheritableThreadLocals:

~~~java
class IsolatedThread {
    static final InheritableThreadLocal<String> REQUEST_ID =
            new InheritableThreadLocal<>();

    static void startTask() throws InterruptedException {
        REQUEST_ID.set("request-42");

        Thread child = Thread.ofPlatform()
                .inheritInheritableThreadLocals(false)
                .start(() -> System.out.println(REQUEST_ID.get()));

        child.join();
    }
}
~~~

With a default InheritableThreadLocal, **get()** in the child thread returns null because the child thread did not receive the value **request-42**. If the InheritableThreadLocal subclass overrides **initialValue()**, the child thread receives the initial value provided by that method when calling get().

This setting only controls inheritance of initial InheritableThreadLocal values. It does not clear static data, does not prevent the task from accessing objects passed directly via parameters or lambdas, and does not replace application context management.

## 4. Applying to Virtual Threads

Virtual threads also support InheritableThreadLocal. When created with the default builder, they inherit values from their creating thread. You can disable inheritance just like with platform threads:

~~~java
class IsolatedVirtualThread {
    static final InheritableThreadLocal<String> SECURITY_CONTEXT =
            new InheritableThreadLocal<>();

    static void runTask() throws InterruptedException {
        SECURITY_CONTEXT.set("user-17");

        Thread task = Thread.ofVirtual()
                .name("independent-task")
                .inheritInheritableThreadLocals(false)
                .start(() -> {
                    System.out.println(SECURITY_CONTEXT.get());
                });

        task.join();
    }
}
~~~

The virtual thread in the example does not receive the value **user-17**. Disabling inheritance can be useful for background tasks that should not carry the context of the request that spawned them. If a task genuinely needs a user ID, tenant, or trace information, pass the required data explicitly.

Do not disable inheritance for all threads by default without checking your application. Some libraries may rely on context propagated via InheritableThreadLocal, including the context class loader. When inheritance is disabled, the new thread does not receive those initial values from the creating thread.

## 5. Configuring When Creating a ThreadFactory

If an API accepts a **ThreadFactory** instead of a Thread directly, you can create a factory from a configured builder. Every thread created by this factory uses the chosen inheritance policy:

~~~java
import java.util.concurrent.ThreadFactory;

class IsolatedThreadFactory {
    static ThreadFactory create() {
        return Thread.ofVirtual()
                .name("worker-", 0)
                .inheritInheritableThreadLocals(false)
                .factory();
    }
}
~~~

The factory can be used wherever a ThreadFactory is expected, such as an executor that creates a new thread for each task:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

class IsolatedExecutor {
    static void runTasks() {
        ThreadFactory factory = Thread.ofVirtual()
                .name("task-", 0)
                .inheritInheritableThreadLocals(false)
                .factory();

        try (ExecutorService executor =
                     Executors.newThreadPerTaskExecutor(factory)) {
            executor.submit(() -> performWork());
        }
    }

    private static void performWork() {
        System.out.println(Thread.currentThread().isVirtual());
    }
}
~~~

**newThreadPerTaskExecutor(factory)** creates a new thread for each task; the factory in the example creates virtual threads that do not inherit InheritableThreadLocals. This method was introduced in Java 21. If you use an executor that reuses workers, thread-local values attached to a worker have a different lifecycle from per-task context; do not treat configuration at worker creation time as a per-submission context propagation mechanism.

When using a factory, inheritance is determined at the moment the factory actually creates each Thread. Creating a builder or factory does not snapshot a request's InheritableThreadLocal values for all future threads.

## 6. Inheritance Timing and childValue()

**InheritableThreadLocal.childValue(parentValue)** lets you determine the child thread's initial value based on the parent thread's value. The method is called on the creating thread before the child thread begins running. The default implementation simply returns the input object itself.

~~~java
import java.util.ArrayList;
import java.util.List;

class CopyInheritedContext {
    static final InheritableThreadLocal<List<String>> TAGS =
            new InheritableThreadLocal<>() {
                @Override
                protected List<String> childValue(List<String> parentValue) {
                    return parentValue == null
                            ? null
                            : new ArrayList<>(parentValue);
                }
            };

    static void startChild() throws InterruptedException {
        TAGS.set(new ArrayList<>(List.of("billing")));

        Thread child = Thread.ofPlatform().start(() -> {
            TAGS.get().add("child");
            System.out.println(TAGS.get());
        });

        child.join();
        System.out.println(TAGS.get()); // [billing]
    }
}
~~~

Because **childValue()** creates a new ArrayList, the child thread can modify its own list without mutating the parent thread's list. Under default behavior, both threads would hold references to the exact same list object; InheritableThreadLocal itself does not automatically copy objects or make them thread-safe.

When the builder sets **inheritInheritableThreadLocals(false)**, the new thread receives no inherited values and **childValue()** does not need to be called to produce them. Choose between the two approaches based on your needs:

- Use **childValue()** when you want inheritance but need to transform or copy the value for the child thread.
- Use **inheritInheritableThreadLocals(false)** when the new thread should not receive inherited values at all.

## 7. Distinguishing Inheritance from Explicit Context Passing

Automatic inheritance is convenient when every child thread needs the same subset of the creating thread's context. However, it also creates implicit dependencies: a task can receive data that is not visible in its method signature.

For independent tasks, you can disable inheritance and pass only the required data via parameters:

~~~java
class ExplicitContext {
    static Thread startAuditTask(String auditId) {
        return Thread.ofVirtual()
                .inheritInheritableThreadLocals(false)
                .start(() -> writeAuditRecord(auditId));
    }

    private static void writeAuditRecord(String auditId) {
        System.out.println("Audit: " + auditId);
    }
}
~~~

Explicit passing makes a task's input data visible to readers and avoids carrying unnecessary context along. If a task needs several context fields, create a small, immutable data object and pass that object instead of relying on multiple implicit thread-local variables.

## 8. Key Points When Disabling Inheritance

| Component | Effect of inheritInheritableThreadLocals(false) |
|---|---|
| **InheritableThreadLocal** | Does not receive initial values from the creating thread |
| Ordinary **ThreadLocal** | Already not inherited; behavior unchanged |
| **initialValue()** or supplier | Still used when the child thread calls get() without a set value |
| **childValue()** | Not invoked to create inherited values for this thread |
| **Context class loader** | Does not receive inherited value via the InheritableThreadLocal mechanism |
| Parameters, lambda captures, static state | Not blocked from access by this setting |

Do not confuse disabling inheritance with clearing the parent thread's current context. Values in the parent thread remain intact. The setting only affects new threads created from the configured builder or factory.

If a library requires the context class loader or a specific InheritableThreadLocal, pass the appropriate configuration or supply that data explicitly. Verify library behavior after changing the inheritance policy.

## 9. Thread.Builder Usage Checklist

- [ ] Determine whether the new thread genuinely needs to inherit InheritableThreadLocals.
- [ ] Remember that Thread.Builder enables inheritance by default (**true**).
- [ ] Call **inheritInheritableThreadLocals(false)** before **start()**, **unstarted()**, or **factory()** if inheritance should be disabled.
- [ ] Apply the same setting to both **Thread.ofPlatform()** and **Thread.ofVirtual()**.
- [ ] Understand that inheritance occurs when the Thread is created, before the thread starts running.
- [ ] Use **childValue()** if you want to transform or copy inherited values.
- [ ] Do not assume mutable objects are automatically copied or thread-safe.
- [ ] Check the impact on context class loaders and libraries that depend on context.
- [ ] Pass critical data explicitly when a task only needs a subset of context.
- [ ] Verify that ThreadFactory and executors use a builder configured with the intended policy.

## References

- [Java SE 21 API: Thread.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html)
- [Java SE 21 API: Thread.Builder.OfPlatform](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.OfPlatform.html)
- [Java SE 21 API: Thread.Builder.OfVirtual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.OfVirtual.html)
- [Java SE 21 API: InheritableThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/InheritableThreadLocal.html)
- [Java SE 21 API: Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
