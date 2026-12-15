# Keeping the Public Contract Small and Evolvable

An interface is the boundary between what a component commits to providing and how it carries that out. The more unnecessary details a public contract contains, the more things API users can depend on, and the harder it becomes to change in later versions.

In Java, a method with a body can still be part of the API. `default` and `static` methods do not automatically become internal details. Since Java 9, interfaces can use `private` and `private static` methods to share implementation code internally without expanding the public contract.

## 1. What Does the Public Contract Include?

The public contract is the set of things external code is allowed to call, implement, and rely upon. It is not just method names. The contract also includes:

- Names, parameter types, return types, generic bounds, and access levels.
- Declared exceptions and the conditions under which exceptions may be thrown.
- Meaning of results, `null`-handling rules, processing order, and edge cases.
- Data ownership, mutability, thread safety, and lifecycle if those are promised.
- Behaviors that implementers must provide and behaviors that callers can invoke.

A method having a body is not synonymous with an internal method. Callers can still depend on a public `default` or `static` method. Renaming, removing, or changing the meaning of such a method can affect API users.

The goal of a small contract is to retain stable and necessary capabilities. "Small" does not mean minimizing the number of methods at all costs; the interface must still be clear enough for callers to understand and for implementers to fulfill their responsibilities properly.

## 2. Method Kinds in an Interface

| Declaration | Who can call it? | Role |
|---|---|---|
| `String read();` | Callers can invoke it; implementing classes must provide it if a suitable implementation is not already inherited | Required capability of the contract |
| `default String readNormalized()` | Callers can invoke it; implementing classes inherit or override it | Shared public behavior |
| `static TextSource of(...)` | Callers invoke it via the interface name | Public factory or operation tied to the interface |
| `private String normalize(...)` | Only code inside the interface itself | Internal instance helper |
| `private static String requireText(...)` | Only code inside the interface itself | Internal static helper |

Rules to remember:

- An interface method without an explicit access modifier defaults to `public`. Regular methods without a body are `public abstract`; `default` and `static` methods are also public unless declared `private`.
- `default` methods are inherited by implementing classes and can be overridden. Because callers can invoke them, they are part of the public API.
- Interface `static` methods are called via the interface name, such as `TextSource.of(...)`. Interface static methods are not inherited as instance methods by implementing classes or subinterfaces.
- `private` and `private static` methods are not inherited, cannot be overridden, and cannot be called from implementing classes or callers outside the interface.
- Fields declared in an interface are always `public static final`. Therefore, an interface is not a place to store per-instance state; constants placed here also become part of the API.

### Private instance methods

A private method without `static` runs in the instance context of the implementing object. It can use `this` and call other instance methods of the interface, including abstract methods provided by the implementing class. It is typically called from a `default` method or from another private instance method in the same interface.

It must have a method body. Implementing classes do not have to write an implementation for this helper and cannot call the helper for direct reuse.

### Private static methods

A private method with `static` suits logic that does not need instance state. It can be called from static or instance methods within the same interface.

A static method cannot call a private instance helper because there is no instance to call it on. When a validation or conversion step is shared by a static factory and a default method, a private static helper is usually the right choice.

Both private forms have existed since Java 9. They help consolidate repeated logic right where the contract is defined, without turning that logic into a public extension point.

## 3. Runnable Example

The following example keeps one abstract method as the required capability. Two default methods provide convenience behavior derivable from that capability. Two private helpers share data validation and normalization without appearing in the API.

```java
import java.util.Objects;

@FunctionalInterface
interface TextSource {
    String read();

    default String readNormalized() {
        return normalize(read());
    }

    default boolean isEmpty() {
        return readNormalized().isEmpty();
    }

    private String normalize(String value) {
        return requireText(value, "read()").strip();
    }

    static TextSource of(String value) {
        String checked = requireText(value, "value");
        return () -> checked;
    }

    private static String requireText(String value, String parameterName) {
        return Objects.requireNonNull(value, parameterName);
    }
}

public class Main {
    public static void main(String[] args) {
        TextSource source = TextSource.of("  Java interfaces  ");
        System.out.println(source.readNormalized());
        System.out.println(source.isEmpty());

        TextSource blank = TextSource.of("   ");
        System.out.println(blank.isEmpty());
    }
}
```

Save the code to `Main.java`, then run it with JDK 17 or later:

```bash
javac Main.java
java Main
```

Stdout output:

```text
Java interfaces
false
true
```

Explanation:

1. `read()` is the single abstract method. `@FunctionalInterface` confirms that the interface remains a functional interface despite adding default, static, and private methods.
2. `readNormalized()` and `isEmpty()` are public methods that callers are allowed to use. They form part of the contract.
3. `normalize()` is a private instance helper. It only serves logic inside the interface and adds no requirements for implementing classes.
4. `of()` is a public static factory. Callers invoke it via `TextSource.of(...)`; implementing classes do not inherit this factory.
5. `requireText()` is a private static helper. Both the static factory and the instance helper can use it without exposing the `null`-checking details.
6. `strip()` removes Unicode whitespace from both ends of the string. This API has existed since Java 11; the example is compiled and run with JDK 24. Declaring private methods in an interface specifically requires Java 9 or later.

In the single-file example, `TextSource` is left package-private to coexist with `public class Main`. In a real library, if the interface is a public API, place it in `TextSource.java` and declare `public interface TextSource`.

## 4. Deciding What Should Be Public

Use a public abstract method when implementers genuinely must supply a capability. The method's name and contract should describe what the caller needs, not individual steps of an internal algorithm.

Use a default method when the behavior:

- Makes sense for every implementation of the interface.
- Can be computed from existing stable public methods.
- Has consistent rules regarding data, exceptions, and results.
- Is worthwhile for callers to use as an official part of the API.

Use a private helper when the code is purely an implementation detail shared by multiple methods in the same interface. If you only want to share a validation or conversion step, there is no need to create an additional public default method.

Use a public static method when callers genuinely need a factory or operation tied to the interface. Because it is public, its name, parameters, and behavior must also be maintained as API. If it is only a helper for a factory, consider private static.

If a capability only applies to a subset of implementations, consider a separate extended interface for that capability. You should not add a required method to the core interface merely to serve a few implementations.

If logic needs mutable state, constructors, injected dependencies, or many controlled extension hooks, consider placing the logic in implementing classes, composition, or an abstract class. Interfaces are suited for describing capabilities; private helpers do not turn an interface into a place to manage the full object lifecycle.

## 5. Evolving an Interface Without Bloating the Contract

A practical design workflow:

1. Identify what callers need to be able to do and what implementers need to commit to.
2. Keep abstract methods at the level of core capabilities. Do not turn individual internal processing steps into public methods.
3. Place shared behavior derivable from the contract into default methods when that behavior holds true for every implementation.
4. Extract duplication across default methods into private instance or private static helpers.
5. Place optional capabilities into separate interfaces if not every implementation needs to support them.
6. Specify rules for `null`, exceptions, mutability, ordering, and thread safety. Do not leave callers to guess from the current implementation.
7. Write tests against public behavior. You can change private helpers in the future, but the results promised to callers must continue to hold.

Do not make a helper public just to reuse it. Once a helper becomes public, callers can start calling it and implementers can override it if it is a default method. At that point, a detail that could previously change freely has become a long-term maintenance obligation.

Likewise, do not use private to hide a capability that callers genuinely need or implementers genuinely must provide. If an operation is a core part of the abstraction, it must be declared publicly with a clear contract.

## 6. Compatibility Impact When Changing an Interface

| Change | Impact to consider |
|---|---|
| Adding an abstract method | Existing concrete implementations typically must add the method upon recompilation. Old binaries may encounter `AbstractMethodError` if a new call reaches an implementation lacking that method. |
| Adding a default method | Many existing implementations can inherit the new behavior without writing extra code. However, the method may conflict with a default method from another interface or with the existing inheritance hierarchy. |
| Adding or refactoring a private helper | Creates no caller-invocable method and no new implementation obligation. Nevertheless, if the helper is used by a default method, changing the helper's logic can still alter observable behavior. |
| Changing a public signature or semantics | Changing parameters, return types, generic bounds, checked exceptions, or result meaning can break source compatibility, binary compatibility, or behavioral compatibility. |

When multiple sources provide a default method with the same signature, the selection rules must be clearly understood:

- A matching instance method from a superclass takes precedence over an interface default method.
- If a more specific interface extends another interface and both provide the default method, the implementation from the more specific interface takes precedence.
- If two interfaces without an inheritance relationship provide conflicting default methods, the implementing class must override and choose the behavior itself.

Therefore, adding a default method generally creates less pressure than adding an abstract method, though it is not always safe. Before adding one, check the interfaces that implementing classes might combine, methods already existing in superclasses, and the meaning of the new behavior to callers.

## 7. Common Design Mistakes

- **Using a default method solely as a helper:** the helper becomes public API. Use a private method if callers do not need to invoke it.
- **Treating every default method as an internal detail:** callers can invoke it and may depend on its behavior. Maintain it as part of the contract.
- **Adding an abstract method for an isolated need:** every concrete implementation may have to change. Consider an extended interface.
- **Letting private helpers hold business logic that requires dependencies or state:** move that part into an implementation class or composition so responsibilities stay clear.
- **Calling an instance helper from a static method:** invalid because a static context has no instance. Use a private static helper if the logic does not need instance state.
- **Putting mutable state in an interface:** interface fields are always public static final and are not per-object state.
- **Assuming adding a default method is always compatible:** you must still check for conflicts, existing methods, and behavioral changes.
- **Hiding a required capability with private:** implementers and callers cannot use it as a contract. Core capabilities must be declared public.

## 8. Pre-Publication API Checklist

- Is this method a capability that callers need to call or implementers must provide?
- If not, can it be a private helper inside the interface?
- Can the default method be derived properly from the existing contract for every implementation?
- Does the new method introduce conflicts with other interfaces or superclasses?
- Are the rules for `null`, exceptions, mutability, and thread safety clear?
- Is the interface exposing implementation types, data structures, or algorithms that callers do not need to know about?
- Do tests cover the public behavior and representative implementations?

A good public contract commits only to genuinely necessary capabilities, describes behavior clearly, and leaves room for the implementation to evolve. Private methods in interfaces since Java 9 are a useful tool for maintaining that boundary: sharing code internally without turning helpers into new obligations or dependency points for API users.
