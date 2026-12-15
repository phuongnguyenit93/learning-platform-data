# Propagating Context with ScopedValue on JDK 25 and Later

In request-handling applications, many call layers need information about the current request such as request ID, tenant, user, or correlation ID. Passing these values through every parameter list bloats method signatures across intermediate methods that do not use them directly. Some applications use ThreadLocal to implicitly pass per-thread context, but that approach requires manually managing when values are set, restored, and cleared.

ScopedValue provides one-way data propagation across a dynamic call scope. A caller binds a value for the execution of a Runnable or CallableOp; methods called directly or indirectly can read that value. When the operation finishes normally or throws an exception, the binding automatically reverts to its prior state.

**Minimum version:** ScopedValue became a final API in **Java 25** under JEP 506. The examples in this lesson run on JDK 25 and later, including JDK 27. Neither --enable-preview nor --add-modules is needed. In the JDK 27 API specification, both ScopedValue and ScopedValue.Carrier specify Since: 25.

## 1. Exercise Objectives

Build a request-handling simulation program with the following requirements:

1. Create a ScopedValue holding an immutable RequestContext.
2. Bind the request context at the request entry point.
3. Read the context from controller, service, and repository without passing it via parameters.
4. Rebind the same ScopedValue inside a nested scope and confirm the outer value is restored.
5. Throw an exception inside a nested scope and confirm the outer binding is still restored.
6. Throw an exception in the outer scope and confirm the binding is unbound when the operation ends.
7. Compare with ThreadLocal, where code must manually save and restore previous values or call remove() in a finally block.

After the exercise, you should be able to explain when ScopedValue is a better fit than ThreadLocal and when ThreadLocal remains the right choice.

## 2. Preparing the JDK and Project

Verify compiler and runtime:

    java -version
    javac -version

JDK 25 or later is required. If JDK 27 is installed, you can compile with JDK 27 while setting the release target to 25 to verify the program relies only on APIs available since Java 25:

    javac --release 25 -d out src/ScopedValueRequestDemo.java
    java -cp out ScopedValueRequestDemo

If using JDK 25 directly, both commands also work. Do not add --enable-preview because ScopedValue is final. Do not add --add-modules because java.lang.ScopedValue belongs to module java.base.

Create the directory structure:

    scoped-value-exercise/
    ├── src/
    │   └── ScopedValueRequestDemo.java
    └── out/

## 3. Creating Keys and Immutable Context Types

A ScopedValue is a typed key. Keys are typically declared in static final fields so authorized methods share the same key. For example, using a record to store request ID and user ID:

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    private record RequestContext(String requestId, String userId) {
        RequestContext {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(userId);
        }
    }

A record is a good fit because its components are final and this record provides no operations to mutate components after creation. ScopedValue does not automatically make a bound object immutable: if you bind a mutable object, code can still mutate that object's internal state. When context is shared across multiple methods or threads, prefer immutable values or explicitly synchronize all mutable access.

Keep the key private if only one class or group of classes should be allowed to read the context. The API documentation treats ScopedValue as a capability/key: code can only read the value if it has access to the ScopedValue object itself and a binding is currently active.

## 4. Binding Context at the Request Entry Point

ScopedValue.where(key, value) creates a Carrier holding the key-value mapping. Call run() when the operation does not need a return value; call call() when the operation returns a result.

    RequestContext context = new RequestContext("req-100", "alice");

    ScopedValue.where(REQUEST, context).run(() -> {
        handleRequest();
    });

While the lambda runs, REQUEST.get() returns the bound context. When the lambda completes, the binding returns to its state prior to calling run(). If the key was previously unbound, it returns to the unbound state.

A Carrier can also accumulate multiple bindings:

    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    ScopedValue.where(REQUEST, context)
            .where(TENANT, "tenant-a")
            .run(() -> handleRequest());

Carrier is immutable and thread-safe; each call to where() returns a new Carrier without modifying the previous one. In this exercise, a single RequestContext record suffices to bundle related fields into one binding.

## 5. Accessing Context Across Multiple Call Layers

Intermediate methods do not need to declare a RequestContext parameter. They read the context from the key only where actually needed:

    private static String controller() {
        RequestContext context = REQUEST.get();
        System.out.println("controller sees request="
                + context.requestId() + ", user=" + context.userId());
        return service();
    }

    private static String service() {
        return repository();
    }

    private static String repository() {
        return "ok:" + REQUEST.get().userId();
    }

Method service() does not need to know where REQUEST was bound. It can invoke repository(), and repository() reads the same binding in the current dynamic scope. This is useful when multiple call layers need the same context without threading parameters through the entire call chain.

get() throws NoSuchElementException if the key is not bound in the current thread. If absence is a valid case, check isBound() or use orElse(defaultValue) before reading. Do not call get() along a code path where a binding is not guaranteed.

## 6. Complete Program

Create src/ScopedValueRequestDemo.java with the following content:

    import java.lang.ScopedValue;
    import java.util.Objects;

    public class ScopedValueRequestDemo {

        private static final ScopedValue<RequestContext> REQUEST =
                ScopedValue.newInstance();

        private static final ThreadLocal<RequestContext> LEGACY_REQUEST =
                new ThreadLocal<>();

        private record RequestContext(String requestId, String userId) {
            RequestContext {
                Objects.requireNonNull(requestId);
                Objects.requireNonNull(userId);
            }
        }

        public static void main(String[] args) throws Throwable {
            System.out.println("bound before = " + REQUEST.isBound());

            RequestContext request =
                    new RequestContext("req-100", "alice");

            String response = ScopedValue.where(REQUEST, request)
                    .call(ScopedValueRequestDemo::controller);

            System.out.println("response = " + response);
            System.out.println("bound after = " + REQUEST.isBound());

            nestedBindingDemo();
            exceptionExitDemo();
            threadLocalComparison();

            System.out.println("ALL CHECKS PASSED");
        }

        private static String controller() {
            RequestContext context = REQUEST.get();
            System.out.println("controller sees request="
                    + context.requestId() + ", user=" + context.userId());
            return service();
        }

        private static String service() {
            return repository();
        }

        private static String repository() {
            return "ok:" + REQUEST.get().userId();
        }

        private static void nestedBindingDemo() {
            RequestContext outer =
                    new RequestContext("req-outer", "alice");

            ScopedValue.where(REQUEST, outer).run(() -> {
                String outerId = REQUEST.get().requestId();
                System.out.println("outer before = " + outerId);

                try {
                    RequestContext inner =
                            new RequestContext("req-inner", "service-user");

                    ScopedValue.where(REQUEST, inner).run(() -> {
                        System.out.println("inner = "
                                + REQUEST.get().requestId());
                        throw new IllegalStateException(
                                "simulated inner failure");
                    });

                    throw new AssertionError(
                            "Expected the nested operation to fail");
                } catch (IllegalStateException expected) {
                    System.out.println("caught nested = "
                            + expected.getMessage());
                }

                String restoredId = REQUEST.get().requestId();
                System.out.println("outer after = " + restoredId);
                check(outerId.equals(restoredId),
                        "Nested binding did not restore outer value");
            });

            check(!REQUEST.isBound(),
                    "Outer binding was not removed after run()");
            System.out.println("bound after nested = " + REQUEST.isBound());
        }

        private static void exceptionExitDemo() {
            try {
                ScopedValue.where(
                        REQUEST,
                        new RequestContext("req-failure", "bob"))
                        .run(() -> {
                            System.out.println("failure scope = "
                                    + REQUEST.get().requestId());
                            throw new IllegalStateException(
                                    "simulated request failure");
                        });

                throw new AssertionError(
                        "Expected the request operation to fail");
            } catch (IllegalStateException expected) {
                System.out.println("caught outer = " + expected.getMessage());
            }

            check(!REQUEST.isBound(),
                    "Binding remained after exceptional exit");
            System.out.println("bound after exception = " + REQUEST.isBound());
        }

        private static void threadLocalComparison() {
            RequestContext outer =
                    new RequestContext("req-legacy", "alice");
            RequestContext inner =
                    new RequestContext("req-inner-legacy", "service-user");

            withThreadLocal(outer, () -> {
                System.out.println("ThreadLocal outer = "
                        + LEGACY_REQUEST.get().requestId());

                withThreadLocal(inner, () ->
                        System.out.println("ThreadLocal inner = "
                                + LEGACY_REQUEST.get().requestId()));

                System.out.println("ThreadLocal outer after nested = "
                        + LEGACY_REQUEST.get().requestId());
            });

            check(LEGACY_REQUEST.get() == null,
                    "ThreadLocal value was not removed");
            System.out.println("ThreadLocal cleared = "
                    + (LEGACY_REQUEST.get() == null));
        }

        private static void withThreadLocal(
                RequestContext context, Runnable operation) {
            RequestContext previous = LEGACY_REQUEST.get();
            LEGACY_REQUEST.set(context);
            try {
                operation.run();
            } finally {
                if (previous == null) {
                    LEGACY_REQUEST.remove();
                } else {
                    LEGACY_REQUEST.set(previous);
                }
            }
        }

        private static void check(boolean condition, String message) {
            if (!condition) {
                throw new AssertionError(message);
            }
        }
    }

The program uses call() to obtain a response from controller. nestedBindingDemo() rebinds the same key with a different request ID; after the inner operation throws an exception, the outer binding must be restored. exceptionExitDemo() tests the case where the outermost scope exits via an exception. threadLocalComparison() illustrates having to manually save the old value and restore or remove() it inside finally.

## 7. Compiling and Running

From the scoped-value-exercise directory, run:

    javac --release 25 -d out src/ScopedValueRequestDemo.java
    java -cp out ScopedValueRequestDemo

If using JDK 25 as the compiler, javac --release 25 is still valid. If using JDK 27, this flag ensures the compiler only allows APIs from Java 25 and earlier. The runtime must be JDK 25 or later.

Do not add the following flags:

- Do not use --enable-preview because ScopedValue is final in Java 25.
- Do not use --add-modules because ScopedValue belongs to java.base.
- No external dependencies or module-info.java are needed for this classpath example.

## 8. Expected Output

Running the program prints output similar to:

    bound before = false
    controller sees request=req-100, user=alice
    response = ok:alice
    bound after = false
    outer before = req-outer
    inner = req-inner
    caught nested = simulated inner failure
    outer after = req-outer
    bound after nested = false
    failure scope = req-failure
    caught outer = simulated request failure
    bound after exception = false
    ThreadLocal outer = req-legacy
    ThreadLocal inner = req-inner-legacy
    ThreadLocal outer after nested = req-legacy
    ThreadLocal cleared = true
    ALL CHECKS PASSED

The bound before/after lines prove the binding exists only for the duration of the operation. The outer before and outer after lines prove rebinding in a nested scope does not overwrite the parent scope's value. The bound after exception line proves the binding is removed even when the operation throws an exception.

## 9. Understanding Nested Binding and Exception Exits

ScopedValue.where(REQUEST, inner).run(...) creates a new dynamic scope. Within this scope, REQUEST.get() returns inner. When run() finishes, the previous value is restored:

    outer binding
        └── inner binding
            └── operation ends
        outer binding is restored
    outer operation ends
    key becomes unbound

Restoration occurs both when the operation completes normally and when it throws an exception. The caller still receives the exception according to standard Java rules; ScopedValue does not swallow exceptions or turn failures into successful results. Binding restoration is managed by the API, so callers do not need to write a finally block solely to clear a ScopedValue.

run() fits operations that do not return a value. call() fits operations that return a value and can propagate exceptions from the operation to the caller. A Carrier can accumulate multiple bindings via chained where() calls, then invoke run() or call() once.

## 10. How ScopedValue and ThreadLocal Differ

| Criterion | ScopedValue | ThreadLocal |
| --- | --- | --- |
| Best-fit purpose | One-way data propagation within a dynamic scope | Storing state attached to a thread |
| Mutating the binding | Bound by caller; callee cannot overwrite the current binding directly, though it can create a nested scope | Any code with access can call set() at any time |
| Lifetime | Bounded by run()/call(); automatically restored on exit | May persist until the thread terminates or code calls remove() |
| Nested context | New binding automatically shadows the old one and restores it | Must manually save old value, set new value, and restore in finally |
| Cleanup | API automatically restores bindings | Application manually manages set/remove |
| Values | Prefer immutable objects or explicit synchronization if shared | Can hold mutable per-thread state |
| Thread scope | Binding belongs to the current thread; sharing across threads occurs only via API-supported structured inheritance | Each thread has its own value; InheritableThreadLocal has its own inheritance rules |

The API documentation recommends ScopedValue for one-way data propagation without adding method parameters. ThreadLocal lets deep call layers mutate values and has a lifetime unbounded by call scope; if used with a thread pool and remove() is forgotten, a later request may observe data from an earlier request.

### When to Use ScopedValue

- Passing request ID, user context, tenant ID, or tracing metadata across multiple call layers.
- Values are established at the entry point and only read during processing.
- You want bindings automatically restored across nested calls or exceptional exits.
- You want to express clearly that context has a finite lifetime tied to an operation.

### When ThreadLocal Still Fits

- Existing APIs or libraries require ThreadLocal and have no alternative integration hook.
- State genuinely belongs to each thread and must be updated repeatedly throughout the thread's lifetime.
- An algorithm needs mutable per-thread scratch state with explicitly managed lifecycle and cleanup.
- The application must remain compatible with JDKs prior to Java 25 where final ScopedValue is unavailable.

If using ThreadLocal on a thread pool, always identify cleanup points and place remove() in a finally block when the value should not outlive a task. With virtual threads, avoid using ThreadLocal to cache expensive objects for reuse across tasks: each task typically gets its own virtual thread, so such caching can create excessive objects. For one-way context, ScopedValue is the option to consider.

## 11. Thread Boundaries and Structured Concurrency

ScopedValue bindings are per-thread. Do not assume an arbitrary thread created with new Thread(), or a task submitted to an arbitrary executor, will automatically inherit the calling thread's bindings. The JDK 27 API documents binding inheritance within bounded structures, specifically threads created by StructuredTaskScope.

StructuredTaskScope is still a preview API in JDK 27. Because this exercise requires APIs that are final in Java 25 and later, the sample program uses only a synchronous call stack and does not rely on StructuredTaskScope. If an application needs to propagate context across concurrent tasks, choose a context propagation mechanism supported by the concurrency API in use and verify the preview/final status of that API on your target JDK. Do not copy context manually onto arbitrary threads and treat it as automatic inheritance.

Values shared across multiple threads should be immutable; if mutable, all accesses must be properly synchronized. ScopedValue protects the lifetime of the binding, not the bound object itself against data races.

## 12. Extension Exercises

1. Add a second ScopedValue for tenant ID. Bind both REQUEST and TENANT using one Carrier chain, then read both in repository.
2. Use call() to return a Response record instead of String. Confirm the context is still restored after call() returns.
3. Create a nested scope that changes only user ID while keeping the request ID. Use a new RequestContext and verify the outer value is restored after the nested scope.
4. Try calling REQUEST.get() after all scopes have ended; observe NoSuchElementException. Then replace it with isBound() or orElse() to handle the unbound state.
5. Have controller throw an exception and confirm the caller catches the original exception while REQUEST.isBound() returns false.
6. Rewrite the example using ThreadLocal, omit saving/restoring the previous value in finally, and observe nested binding failing to restore properly. Restore cleanup and re-run to compare.
7. If a project still supports Java 21 or 23, determine how to maintain a legacy-compatible implementation alongside a ScopedValue implementation for Java 25+; do not expose the ScopedValue type in public APIs where older runtimes lack that class.

## 13. Common Errors

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling get() when key is unbound | NoSuchElementException | Use isBound(), orElse(), or ensure the entry point binds it |
| Assuming ScopedValue makes objects immutable | Mutable objects can still be modified | Bind records/immutable objects or synchronize access |
| Treating bindings as global to all threads | Other threads do not automatically see bindings | Rely only on API-supported inheritance mechanisms |
| Forgetting to clean up ThreadLocal | Stale request data leaks into later tasks on a thread pool | Call remove() in finally or restore old values when nested |
| Using ScopedValue for continuously updated state | Poor fit for one-way propagation | Use parameters, synchronized state objects, or ThreadLocal when truly per-thread |
| Enabling --enable-preview on JDK 25+ for ScopedValue | Unnecessary flag that masks other preview usages | Use the final API; only enable preview for actual preview features |
| Assuming StructuredTaskScope is already final | Code still depends on a preview API on JDK 27 | Check the preview list; keep concurrency experiments separate from final ScopedValue |

## 14. Completion Criteria

- [ ] Program compiles on JDK 25+ with --release 25.
- [ ] Neither --enable-preview nor --add-modules is needed.
- [ ] Controller/service/repository read the same request context without passing context as parameters.
- [ ] Nested scope reads the inner value inside and restores the outer value upon exit.
- [ ] Exception in nested scope does not lose the parent scope's binding.
- [ ] Exception in outer scope leaves the key unbound.
- [ ] ThreadLocal comparison uses finally and properly restores/removes values.
- [ ] Can explain why ThreadLocal still fits mutable per-thread state and legacy API integration.
- [ ] Does not assume bindings automatically propagate to arbitrary threads or executors.

## References

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506): Scoped Values becomes a final API in Java 25.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): per-thread binding, nested rebinding, exception exit, get/isBound/orElse, and comparison with ThreadLocal.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html): immutable Carrier, where(), run(), and call().
- [Scoped Values — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/scoped-values.html): guide to propagating data through dynamic call scopes.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): preview status and rules for inheriting scoped-value bindings in structured task scopes.
- [ThreadLocal — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html): thread-local value semantics, set(), get(), and remove().
