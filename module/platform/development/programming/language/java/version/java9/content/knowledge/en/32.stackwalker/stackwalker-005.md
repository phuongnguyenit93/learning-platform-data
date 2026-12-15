# Retaining `Class<?>` References in StackWalker with `RETAIN_CLASS_REFERENCE`

`StackWalker` is an API introduced in Java 9 to traverse the stack frames of the current thread in a controlled manner. By default, a `StackWalker` provides information such as the class name, method name, and source location, without retaining a `Class<?>` reference in each frame. When you need the actual `Class` object from a stack frame or need to use `getCallerClass()`, create the walker with the `StackWalker.Option.RETAIN_CLASS_REFERENCE` option.

This option is useful for frameworks, libraries, diagnostic tools, or logic that needs to identify the calling class accurately. It provides true class identity rather than just a class name string. Retaining class references should be used intentionally because a `Class<?>` reference is also tied to the class loader that defines that class.

## 1. StackWalker and StackFrame

A stack trace describes a thread's chain of method calls at a given moment. `StackWalker` lets you walk these frames using an API that can stop early or extract only the needed subset of information, rather than always building a full stack trace.

Each `StackFrame` describes a method invocation and provides information such as:

- `getClassName()`: fully qualified name of the class declaring the method.
- `getMethodName()`: method name.
- `getFileName()`: source file name, if available.
- `getLineNumber()`: line number, if available.
- `isNativeMethod()`: indicates whether the frame belongs to a native method.
- `getDeclaringClass()`: `Class<?>` object of the class declaring the frame; requires enabling `RETAIN_CLASS_REFERENCE`.

StackWalker only walks the stack of the thread making the call. It does not read the stack of an arbitrary other thread, nor does it expose local variables, parameter values, or method heap state.

## 2. Why Are Class References Not Retained by Default?

The default walker created via `StackWalker.getInstance()` does not enable `RETAIN_CLASS_REFERENCE`. You can still read the class name via `StackFrame.getClassName()`, but you cannot obtain the `Class<?>` object from a frame.

```java
StackWalker walker = StackWalker.getInstance();

walker.walk(frames -> frames
        .findFirst()
        .map(StackWalker.StackFrame::getClassName)
        .orElse("unknown"));
```

With the default walker, calling `StackFrame.getDeclaringClass()` throws `UnsupportedOperationException`. Calling `StackWalker.getCallerClass()` also throws `UnsupportedOperationException`, since both operations require retained class references.

Providing only class names by default avoids holding unnecessary class references during stack traversal. If the application only needs to log or display class/method names, there is no need to enable this option.

## 3. Enabling `RETAIN_CLASS_REFERENCE`

Create a walker with the option:

```java
StackWalker walker = StackWalker.getInstance(
        StackWalker.Option.RETAIN_CLASS_REFERENCE
);
```

Or when multiple options are needed, pass a `Set<StackWalker.Option>`:

```java
Set<StackWalker.Option> options = EnumSet.of(
        StackWalker.Option.RETAIN_CLASS_REFERENCE
);
StackWalker walker = StackWalker.getInstance(options);
```

Once the option is enabled, `StackFrame.getDeclaringClass()` returns the `Class<?>` corresponding to the frame:

```java
Class<?> declaringClass = walker.walk(frames ->
        frames.findFirst()
                .map(StackWalker.StackFrame::getDeclaringClass)
                .orElseThrow(() -> new IllegalStateException("No stack frame"))
);
```

This `Class<?>` object can be used for operations requiring class identity, such as comparing classes with `==`, obtaining the class loader, or accessing permitted metadata via Reflection. `RETAIN_CLASS_REFERENCE` does not grant access to private members, does not bypass Java access checks, and does not turn stack inspection into an authorization mechanism.

## 4. Using `getCallerClass()`

`StackWalker.getCallerClass()` returns the class of the direct caller of the current method. It is often useful when an API needs to know which class called into a library method.

```java
private static final StackWalker WALKER =
        StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);

static Class<?> callerClass() {
    return WALKER.getCallerClass();
}
```

If `callerClass()` is called from `Service.execute()`, the result is the class declaring `Service.execute()` that invoked `callerClass()`. In other words, `getCallerClass()` looks past the method calling it to return that method's caller. When wrapping the call in a helper, remember that the caller is determined by the actual call site; a helper may change the class returned by the API compared to what you expect.

`getCallerClass()` requires a walker with `RETAIN_CLASS_REFERENCE`. Using the default walker throws `UnsupportedOperationException`. If the caller cannot be determined under the API contract, the method may throw `IllegalCallerException`; therefore, do not call it from a context where a caller frame is not guaranteed.

## 5. Walking the Stack with `walk()`

`walk(Function<Stream<StackFrame>, T>)` supplies a stream of frames to the handler function and returns the result produced by that function. The first frame is the frame of the method calling `walk()`, followed by its caller.

Example retrieving the class declaring the current frame:

```java
Class<?> currentFrameClass = WALKER.walk(frames ->
        frames.findFirst()
                .map(StackWalker.StackFrame::getDeclaringClass)
                .orElseThrow(() -> new IllegalStateException("Empty stack"))
);
```

Example retrieving up to three frames and formatting them as log-friendly strings:

```java
List<String> frames = WALKER.walk(stream -> stream
        .limit(3)
        .map(frame -> frame.getDeclaringClass().getName()
                + "#" + frame.getMethodName())
        .collect(Collectors.toList()));
```

The stream provided by `walk()` is valid only inside the callback function. The stream is closed when the callback returns; do not store the stream for later traversal or return the stream directly. If you need to keep results, materialize them into independent data such as `List<String>`, class names, or a deliberate handful of `Class<?>` objects.

Prefer `limit()`, `findFirst()`, or other short-circuiting operations when only part of the stack is needed. Walking the entire stack unnecessarily can incur extra work and retain references longer.

## 6. Difference Between Class Name and Class Identity

`getClassName()` returns a string. Two classes defined by two different class loaders can share the same fully qualified name yet still be two distinct types in the JVM. When logic needs to distinguish true class identity, comparing `Class<?>` is more accurate:

```java
if (frame.getDeclaringClass() == ExpectedService.class) {
    // The frame belongs to the exact ExpectedService Class object.
}
```

Do not replace class identity comparison with `getClassName().equals(...)` if your application involves plugins, application servers, module loaders, or multiple class loaders. Matching names do not guarantee that two classes are the same runtime type.

Conversely, if you only display logs or emit diagnostic output, the class name is usually sufficient and imposes fewer constraints on class loader lifetimes. Enable `RETAIN_CLASS_REFERENCE` only when you actually need the `Class<?>` object.

## 7. Class and Class Loader Lifecycle

A `Class<?>` object is tied to the class defined by a class loader. When an application holds a strong reference to a `Class<?>`, it can also indirectly keep the class loader and the classes managed by that loader alive longer than intended.

Therefore:

- Do not indefinitely store `Class<?>` objects obtained from the stack if you only need class names for logging.
- Avoid placing class references into global caches without an appropriate eviction policy.
- In plugin or hot-reload systems, watch out for references from singletons, listeners, thread-locals, or caches that might keep old class loaders alive.
- Keep class references only within the necessary scope; if caching is required, align cache lifetime with module/class loader lifetime.

`RETAIN_CLASS_REFERENCE` does not cause memory leaks by itself. The risk arises when applications store and retain those references past their intended lifetime. Use this option deliberately and materialize only the results genuinely needed.

## 8. Do Not Use StackWalker as a Security Boundary

Stack inspection can help frameworks identify callers, enrich diagnostics, or adjust contextual behavior. However, a class name or caller class should not be treated as proof of user identity or permissions.

The stack can change when wrappers, proxies, reflection, callbacks, or code refactorings are introduced. Hidden classes and internal frames can also affect what is observed depending on walker configuration. If a security decision depends on the caller, design explicit APIs and access controls; do not rely solely on frame positions on the stack.

Do not use `StackWalker` to replace authentication, authorization, OS permission checks, or data access control. It only provides information about the current thread's call stack.

## 9. Complete Example: Retaining Class References and Retrieving the Caller

The program below compares the default walker with a walker that enables `RETAIN_CLASS_REFERENCE`. A nested `Service` class calls the API; the program prints the caller class, the current frame's class, and the top two frames. It then confirms that the default walker does not support `getDeclaringClass()` or `getCallerClass()`.

Create the file `RetainClassReferenceDemo.java`:

```java
public class RetainClassReferenceDemo {
    private static final StackWalker RETAINING =
            StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);
    private static final StackWalker NAME_ONLY = StackWalker.getInstance();

    private static final class Service {
        void execute() {
            Class<?> caller = RETAINING.getCallerClass();
            Class<?> currentFrameClass = RETAINING.walk(frames ->
                    frames.findFirst().get().getDeclaringClass());
            String frameName = RETAINING.walk(frames ->
                    frames.limit(2)
                            .map(frame -> frame.getDeclaringClass().getSimpleName()
                                    + "#" + frame.getMethodName())
                            .reduce((first, second) -> first + " -> " + second)
                            .get());

            System.out.println("Caller class: " + caller.getSimpleName());
            System.out.println("Current frame class: " + currentFrameClass.getSimpleName());
            System.out.println("Top frames: " + frameName);

            try {
                NAME_ONLY.walk(frames ->
                        frames.findFirst().get().getDeclaringClass());
            } catch (UnsupportedOperationException ex) {
                System.out.println("Default walker retains Class: false");
            }

            try {
                NAME_ONLY.getCallerClass();
            } catch (UnsupportedOperationException ex) {
                System.out.println("Default walker supports getCallerClass: false");
            }
        }
    }

    public static void main(String[] args) {
        new Service().execute();
    }
}
```

Compile and run with JDK 9 or later:

```bash
javac --release 9 -Xlint:all RetainClassReferenceDemo.java
java RetainClassReferenceDemo
```

Stdout output:

```text
Caller class: RetainClassReferenceDemo
Current frame class: Service
Top frames: Service#execute -> RetainClassReferenceDemo#main
Default walker retains Class: false
Default walker supports getCallerClass: false
```

The output shows that `getCallerClass()` inside `Service.execute()` returns the class that called `execute()`, which is `RetainClassReferenceDemo`. In contrast, the first frame of the `walk()` call is inside `Service.execute()`, so `getDeclaringClass()` for that frame is `Service`.

## 10. When Should `RETAIN_CLASS_REFERENCE` Be Enabled?

**Enable it when:**

- A framework needs to identify the exact class calling an API.
- A stack analysis tool needs to match a frame against a known `Class<?>`.
- You need to distinguish two classes with the same name defined by different class loaders.
- Logic needs the metadata or class loader of a frame's declaring class.

**No need to enable it when:**

- Only logging class and method names.
- Only source line numbers or file names are needed.
- The stack is only displayed to users or monitoring systems.
- No operation requires class identity.

## 11. Common Pitfalls

- **Using the default walker and calling `getDeclaringClass()`:** throws `UnsupportedOperationException`; create the walker with `RETAIN_CLASS_REFERENCE`.
- **Calling `getCallerClass()` on a walker that does not retain class references:** this operation also throws `UnsupportedOperationException`.
- **Confusing the first frame with the caller class:** the first frame in `walk()` is the method calling `walk()`; `getCallerClass()` returns the caller of the method invoking it.
- **Wrapping `getCallerClass()` in a helper without considering the call site:** the caller is determined by where the helper is called, so the result may differ from what you intended.
- **Retaining the stream from `walk()` for later use:** the stream is valid only inside the callback; extract the result before the callback returns.
- **Comparing class names instead of class identity:** two class loaders can define two classes with the same name but different `Class<?>` instances.
- **Keeping Class references in a global cache:** can prolong class loader lifetimes; retain only when needed and manage reference lifecycles.
- **Using stack frames as an authorization mechanism:** the call stack is diagnostic/runtime data and does not replace explicit access control design.

`StackWalker.Option.RETAIN_CLASS_REFERENCE` extends stack inspection to obtain `Class<?>` from frames and use `getCallerClass()`. Enable this option only when class identity is genuinely required; if you only need textual information for diagnostics, the default walker is lighter and more appropriate.
