# Distinguishing Dynamic Linking APIs from a Specific Language Runtime

## Objectives

Java provides low-level APIs in `java.lang.invoke` to support dynamic linking and method invocation on the JVM. The main components include `MethodHandle`, `MethodType`, `MethodHandles.Lookup`, `CallSite`, and the `invokedynamic` bytecode mechanism.

These APIs are **foundational mechanisms**, not a complete dynamic language runtime. A language runtime such as Groovy, JRuby, or a custom language running on the JVM must define the language's semantics itself: how methods are looked up, how properties are accessed, how types are converted, how overloads are selected, how operators are handled, how errors are reported, and how resolution results are cached.

Three layers must be distinguished:

1. **JVM:** provides the instruction, linking rules, call site type checking, and target execution.
2. **Dynamic-linking API:** provides the objects and tools to build typed targets, compose method handles, and manage call sites.
3. **Language implementation/runtime:** decides what a language expression means and which target must be invoked.

The dynamic linking API enables building a runtime; the API itself does not replace that runtime.

## 1. What Is Dynamic Linking in the JVM?

Dynamic linking is the process of determining the behavior of a call point at runtime. With the `invokedynamic` bytecode instruction, each instruction site has its own dynamic call site.

When the JVM encounters an unlinked `invokedynamic`, it invokes the bootstrap method declared for that instruction. The bootstrap method receives information about the caller, the operation name, and the call signature, and returns a `CallSite` containing a target `MethodHandle`.

General sequence:

~~~text
Bytecode with invokedynamic
          |
          v
Unlinked call site
          |
          v
JVM invokes bootstrap method
          |
          +--> Caller's MethodHandles.Lookup
          +--> Operation name
          +--> Call's MethodType
          +--> Static bootstrap arguments (if any)
          |
          v
Bootstrap builds target MethodHandle
          |
          v
Bootstrap returns CallSite
          |
          v
JVM verifies target type and links call site
          |
          v
Subsequent calls use CallSite's target
~~~

A call site has a type determined by the descriptor in bytecode. The `CallSite` target type must match that call signature exactly. If the bootstrap fails to return a valid `CallSite` or the target has the wrong type, linking fails and the JVM throws `BootstrapMethodError`.

The JVM provides the mechanism to link and execute the target. The JVM does not infer on its own that a call means duck-typed method invocation, dynamic property lookup, or applying a language's custom overload rules.

## 2. Components of the java.lang.invoke API

| Component | Role |
|---|---|
| `MethodType` | Describes the return type and list of parameter types of an invocation |
| `MethodHandle` | Typed reference to a method, constructor, getter, setter, or similar operation; directly invocable |
| `MethodHandles.Lookup` | Creates `MethodHandle` instances after checking access rights in the lookup context |
| `MethodHandles` | Provides factories and combinators to look up, adapt, or compose `MethodHandle`s |
| `CallSite` | Holds the target `MethodHandle` attached to a dynamic call point |
| `invokedynamic` | Bytecode instruction that uses a bootstrap method to link a call site |
| `SwitchPoint` | Supports invalidating a guarded target branch when cache conditions change |

### MethodType

`MethodType` describes an invocation signature, consisting of a return type and each parameter type.

~~~java
MethodType type = MethodType.methodType(
        String.class,
        Object.class
);
~~~

The type above represents an invocation taking `Object` and returning `String`, i.e., `(Object)String`.

This descriptor is the call site's type contract. The runtime may choose different targets depending on the actual object, but every target attached to the same call site must conform to the descriptor's type.

### MethodHandle

`MethodHandle` is a typed, directly executable reference. It differs from a method name string that must be looked up on every invocation.

A static method can be looked up via `Lookup`:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle handle = lookup.findStatic(
        TextOperations.class,
        "normalize",
        MethodType.methodType(String.class, String.class)
);
~~~

`Lookup` performs access checks when creating the handle. `MethodHandle` is not a mechanism for bypassing visibility, module boundaries, or Java's access rules.

`invokeExact` requires the invocation type at the call point to match the `MethodHandle` exactly. `invoke` allows type conversions supported by the API. When building a runtime, clearly define descriptors and only use `asType` or combinators when conversion is genuinely needed.

### MethodHandles.Lookup

`Lookup` represents access privileges bound to a specific class/context. A bootstrap method receives the caller's `Lookup` so the runtime can perform resolution under the granted access privileges.

`Lookup` is not global access privilege. If the runtime attempts to look up an inaccessible member, handle lookup can fail. Module encapsulation and access control remain in effect.

### CallSite

`CallSite` is the object holding the target `MethodHandle`. Three common standard implementations:

| Type | Target behavior | When suitable |
|---|---|---|
| `ConstantCallSite` | Target is fixed after creation | Stable linkage, no need to swap targets |
| `MutableCallSite` | Target can change like an ordinary field | Relinking or updating dispatch strategy is needed |
| `VolatileCallSite` | Target has volatile field semantics | Target changes and cross-thread visibility with volatile semantics is required |

With `MutableCallSite`, changing the target with `setTarget` does not guarantee all other threads see the new target immediately. `MutableCallSite.syncAll(...)` can be called when changes need to be published to other threads. If volatile visibility is needed for target reads, consider `VolatileCallSite`.

## 3. What Does a Bootstrap Method Do?

A bootstrap method is the bridge between an `invokedynamic` instruction and the runtime's linking logic.

A typical bootstrap method has the signature:

~~~java
public static CallSite bootstrap(
        MethodHandles.Lookup caller,
        String operationName,
        MethodType callSiteType
) throws ReflectiveOperationException {
    MethodHandle target = caller.findStatic(
            LanguageRuntime.class,
            operationName,
            callSiteType
    );

    return new ConstantCallSite(target);
}
~~~

This is an illustrative example when the located method is accessible via the caller's `Lookup` and has the exact type `callSiteType`.

When an `invokedynamic` instruction links, the JVM passes in:

- A `Lookup` representing the caller class.
- The operation name recorded in the call-site specifier.
- The `MethodType` of the call.
- Any static bootstrap arguments if declared by the instruction.

The bootstrap must return a `CallSite` whose target conforms to `MethodType`. The operation name and static arguments are data for the runtime to decide how to resolve; the JVM does not inherently understand the semantics of names like `getProperty`, `invokeMethod`, or `plus`.

Calling a method named `bootstrap` directly from Java is just a normal method call. A bootstrap is only used by the JVM in the manner above when bytecode contains an `invokedynamic` instruction pointing to that bootstrap method.

## 4. Dynamic Linking APIs Are Not a Language Runtime

A language runtime must define and implement the language's own rules. For example, given the expression:

~~~text
receiver.value(argument)
~~~

A dynamic language may need to decide:

1. Whether `receiver` can be null and what the corresponding error is.
2. Which class, prototype, meta-object, or extension is searched for property or method `value`.
3. Which overloaded method matches the runtime type of `argument`.
4. Whether type conversion, boxing, unboxing, or coercion is needed.
5. If no method is found, whether to invoke a hook like `methodMissing` or raise a language error.
6. Whether the resolution result can be cached for subsequent calls.
7. How the cache should be invalidated when a class, object shape, or meta-class changes.

`java.lang.invoke` does not define the rules above. The language runtime decides the semantics, and then uses `MethodHandle`, `MethodType`, `CallSite`, and combinators to realize those decisions.

| Task | JVM / dynamic-linking API | Language runtime |
|---|---|---|
| Represent call site signature | `MethodType` | Choose appropriate descriptors for language operations |
| Create typed reference to invoke | `MethodHandle` | Select method/operation according to language rules |
| Check access rights | `Lookup` and JVM access rules | Enforce additional visibility or custom object model rules if the language has them |
| Link call point | `invokedynamic` and bootstrap protocol | Write bootstrap method and determine target |
| Replace target | `CallSite`, `MutableCallSite`, `VolatileCallSite` | Decide when to relink or invalidate caches |
| Type conversion and overloads | Conversions supported by `MethodHandle` | Define language coercion, overload selection, and dispatch |
| Language errors | JVM propagates exceptions from target | Translate errors into exceptions/diagnostics per language semantics |

A runtime can use `invokedynamic`, or it can use `MethodHandle` directly, reflection, an interpreter, or a combination of techniques. There is no requirement that every language running on the JVM use the same architecture.

## 5. Roles of Compiler/Front-end and Runtime

A language implementation typically has several parts:

- **Parser/front-end:** reads source, parses syntax, and constructs program representations.
- **Compiler or bytecode generator:** translates expressions/semantics into bytecode, potentially emitting `invokedynamic` instructions.
- **Language runtime:** provides the object model, dispatch, conversions, method/property lookup, exception semantics, and caches.
- **JVM:** verifies and executes bytecode, links dynamic call sites via the bootstrap protocol, and manages memory and threads per the platform contract.

These parts can reside in the same project or be split across different libraries and modules. The key point is that the Java dynamic-linking API is only a toolkit for linking and invocation; it does not supply a language's parser, compiler, type system, or object model.

## 6. Caching and Relinking Are the Runtime's Responsibility

Looking up a method/property by name and runtime type on every invocation can be costly. Runtimes commonly cache resolution results at the call site.

A common pattern is creating a guarded target:

~~~text
If receiver belongs to known class/shape:
    invoke cached MethodHandle
Otherwise:
    run fallback to re-resolve
~~~

Available tools:

- `MethodHandles.guardWithTest` to build chains of condition checks and target selection.
- `MutableCallSite` to swap the target once the runtime learns how to dispatch.
- `VolatileCallSite` when volatile visibility semantics are needed for changing targets.
- `SwitchPoint` to guard a cache and switch to fallback after relevant metadata or class state is invalidated.

For example: a runtime can cache that a receiver of class C invokes method `render` using handle H. When class C or a meta-class is extended and dispatch rules change, the runtime invalidates the cache and re-resolves. Deciding when to cache, what the guard checks, and when invalidation happens belongs to the runtime, not the JVM guessing automatically.

Do not use `MutableCallSite` as though every update automatically has cross-thread visibility. Design synchronization for caches and targets according to the Java Memory Model.

## 7. Complete Example: Building a Small Runtime with the Dynamic Linking API

The following example simulates a small language with runtime-type dispatch rules:

- `String` is handled using string rules.
- `Integer` is handled using numeric rules.
- Other types go to the fallback.
- The runtime can switch to strict mode, accepting only `String`.

The example uses `MethodType`, `MethodHandle`, `Lookup`, `guardWithTest`, `MutableCallSite`, and `dynamicInvoker()`. This shows how to use the `CallSite` API directly from Java; the code does not emit `invokedynamic` bytecode instructions itself.

File `DynamicLinkingApiDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.MutableCallSite;
import java.util.Locale;

public class DynamicLinkingApiDemo {
    private static final MethodHandles.Lookup LOOKUP = MethodHandles.lookup();
    private static final MethodType CALL_TYPE =
            MethodType.methodType(String.class, Object.class);

    private static final MethodHandle IS_STRING =
            find("isString", MethodType.methodType(boolean.class, Object.class));
    private static final MethodHandle IS_INTEGER =
            find("isInteger", MethodType.methodType(boolean.class, Object.class));
    private static final MethodHandle STRING_RULE = find("stringRule", CALL_TYPE);
    private static final MethodHandle INTEGER_RULE = find("integerRule", CALL_TYPE);
    private static final MethodHandle FALLBACK_RULE = find("fallbackRule", CALL_TYPE);
    private static final MethodHandle STRICT_RULE = find("strictRule", CALL_TYPE);

    private static MethodHandle find(String name, MethodType type) {
        try {
            return LOOKUP.findStatic(DynamicLinkingApiDemo.class, name, type);
        } catch (ReflectiveOperationException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    private static boolean isString(Object value) {
        return value instanceof String;
    }

    private static boolean isInteger(Object value) {
        return value instanceof Integer;
    }

    private static String stringRule(Object value) {
        return "string:" + ((String) value).toUpperCase(Locale.ROOT);
    }

    private static String integerRule(Object value) {
        return "integer:" + (((Integer) value) + 1);
    }

    private static String fallbackRule(Object value) {
        return "fallback:" + String.valueOf(value);
    }

    private static String strictRule(Object value) {
        if (!(value instanceof String)) {
            throw new IllegalArgumentException("Only strings are accepted");
        }
        return "strict:" + ((String) value).toUpperCase(Locale.ROOT);
    }

    private static final class MiniLanguageRuntime {
        private final MutableCallSite callSite;
        private final MethodHandle invoker;

        MiniLanguageRuntime() {
            MethodHandle integerOrFallback =
                    MethodHandles.guardWithTest(IS_INTEGER,
                            INTEGER_RULE, FALLBACK_RULE);
            MethodHandle dispatcher =
                    MethodHandles.guardWithTest(IS_STRING,
                            STRING_RULE, integerOrFallback);

            callSite = new MutableCallSite(CALL_TYPE);
            callSite.setTarget(dispatcher);
            invoker = callSite.dynamicInvoker();
        }

        String evaluate(Object value) throws Throwable {
            return (String) invoker.invokeExact(value);
        }

        void switchToStrictMode() {
            callSite.setTarget(STRICT_RULE);
            MutableCallSite.syncAll(new MutableCallSite[] { callSite });
        }
    }

    public static void main(String[] args) throws Throwable {
        MiniLanguageRuntime runtime = new MiniLanguageRuntime();

        System.out.println(runtime.evaluate("hello"));
        System.out.println(runtime.evaluate(Integer.valueOf(41)));
        System.out.println(runtime.evaluate(Boolean.TRUE));

        runtime.switchToStrictMode();
        System.out.println(runtime.evaluate("hello"));

        try {
            runtime.evaluate(Integer.valueOf(41));
        } catch (IllegalArgumentException error) {
            System.out.println("strict rejects Integer");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all DynamicLinkingApiDemo.java
java DynamicLinkingApiDemo
~~~

Standard output:

~~~text
string:HELLO
integer:42
fallback:true
strict:HELLO
strict rejects Integer
~~~

Explanation:

1. `CALL_TYPE` sets the contract for the call site to take `Object` and return `String`.
2. `Lookup` locates the static methods and creates `MethodHandle`s with matching types.
3. `guardWithTest` combines type-checking predicates with the string, integer, and fallback targets.
4. `MutableCallSite` holds the dispatcher, and `dynamicInvoker()` provides a handle that invokes the current target.
5. `switchToStrictMode()` swaps the target to the strict rule; `syncAll` publishes the target change to other threads.
6. This small runtime defines its own dispatch semantics. The JVM/API only provides the means to compose and invoke typed targets.

In a real language runtime, guards might check classes, object shapes, meta-classes, or cache versions. The fallback performs lookups according to the language's rules and then updates the call site if appropriate.

## 8. Bootstrap Method Example for an invokedynamic Call Site

This section illustrates the bootstrap contract that bytecode can reference:

~~~java
public static CallSite bootstrap(
        MethodHandles.Lookup caller,
        String operationName,
        MethodType callSiteType
) throws ReflectiveOperationException {
    MethodHandle target = caller.findStatic(
            LanguageRuntime.class,
            operationName,
            callSiteType
    );

    return new ConstantCallSite(target);
}
~~~

This snippet assumes the method named `operationName` is static, accessible through the caller's `Lookup`, and has a signature strictly equal to `callSiteType`.

If bytecode emits an instruction with descriptor `(Object)String`, the bootstrap must return a `CallSite` whose target has type `(Object)String`. A `(String)String` target cannot be installed directly into that call site without an appropriate adaptation step, and the final result must still match the call site's descriptor.

For the bootstrap to be invoked by the JVM, the compiler or bytecode generator must emit constant-pool/bootstrap metadata and an `invokedynamic` instruction pointing to the bootstrap method. Merely declaring a Java method named `bootstrap` does not automatically turn ordinary Java calls into dynamic call sites.

## 9. What Does the Java Platform Use Dynamic Linking For?

The dynamic-linking API is not only for dynamic languages. The Java platform itself uses this mechanism for several features:

- Lambda expressions and method references are implemented via a bootstrap mechanism involving `LambdaMetafactory`.
- Since Java 9, `javac`'s string concatenation strategy uses `invokedynamic` with `StringConcatFactory` for eligible string concatenation expressions.
- Frameworks or language runtimes can use `MethodHandle` and `CallSite` to build flexible dispatch.

These examples show that `invokedynamic` is a general-purpose foundational mechanism. A JDK bootstrap method can implement a Java language feature; a language runtime's bootstrap method can implement another language's semantics. Both use the same JVM mechanism while having different language-level purposes and rules.

## 10. Common Mistakes and How to Avoid Them

| Misconception | Reality | How to handle |
|---|---|---|
| Assuming `invokedynamic` finds methods by runtime name on its own | The JVM invokes the bootstrap and uses the `CallSite` it returns | The runtime implements lookup and dispatch itself |
| Assuming `MethodHandle` is a complete dynamic language | `MethodHandle` is only a typed reference to invoke an operation | Build semantics in the compiler/runtime |
| Assuming every language runtime must use `invokedynamic` | A runtime can use an interpreter, reflection, or other approaches | Choose an architecture based on requirements and measure performance |
| Assuming a call site's descriptor changes per object | The instruction's descriptor is a fixed type contract | Choose appropriate targets or use a general descriptor like `Object` |
| Returning a `CallSite` whose target has the wrong `MethodType` | A target mismatching the descriptor causes linking to fail | Verify `MethodType` before returning the `CallSite` |
| Assuming `Lookup` bypasses module access | `Lookup` enforces access privileges based on context and access rules | Handle visibility/modules properly by design |
| Using `MutableCallSite` and assuming all threads see the new target immediately | Mutable targets have ordinary field semantics | Use `syncAll` or `VolatileCallSite` when appropriate |
| Caching methods without invalidation | Metadata or class behavior can change | Use guards, versions, or `SwitchPoint` |
| Calling `bootstrap` directly and thinking `invokedynamic` was created | Ordinary Java calls do not emit bytecode instructions | Use a compiler/bytecode generator to emit `invokedynamic` |
| Putting coercion rules into JVM APIs | Coercion belongs to language semantics | Place rules in the language runtime |

## 11. Checklist for Designing a Language Runtime on the JVM

- Define the semantics of each language operation before designing bootstraps.
- Choose stable and sufficiently general `MethodType` descriptors for each kind of call site.
- Use `Lookup` in the proper context, respecting access control and module boundaries.
- Create `MethodHandle`s with exact types; adapt only when necessary.
- Use `ConstantCallSite` if the target never needs to change.
- Use `MutableCallSite` or `VolatileCallSite` based on update and visibility requirements.
- Use guards/fallbacks to cache dispatch when beneficial.
- Have an invalidation strategy when classes, object shapes, or metadata change.
- Clearly separate linking errors, dispatch errors, and language errors.
- Do not confuse the JVM's linking mechanism with the language's parser, compiler, or object model.
- Measure performance with realistic workloads; do not assume `invokedynamic` is always faster than every alternative.

## 12. API Documentation and Specifications

- [java.lang.invoke package — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/package-summary.html)
- [MethodHandle — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html)
- [CallSite — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/CallSite.html)
- [MutableCallSite — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MutableCallSite.html)
- [Java Virtual Machine Specification — invokedynamic](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-6.html#jvms-6.5.invokedynamic)

The dynamic linking API provides the invocation contract and linking tools at the JVM level. A language runtime uses those tools to implement language rules such as lookup, dispatch, type conversion, caching, and error handling. Clearly separating these two layers keeps runtime design testable, maintainable, and avoids misattributing responsibilities to the JVM.
