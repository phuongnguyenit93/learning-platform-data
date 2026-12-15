# Keeping the API Contract Consistent Across Implementations

A multi-release JAR (MR-JAR) allows a library to package **a base implementation** together with alternative implementations for newer Java versions. At runtime, the JVM selects the class matching the runtime version. Consequently, the same library can execute with different bytecode on different JDKs.

Even when the implementation changes, **the API contract seen by consumers must remain consistent across versions**. An application compiled against the base API must continue to link and observe the promised behavior when running on a JDK that selects an implementation in `META-INF/versions/N`.

This does not mean implementations must use the same algorithm. A newer implementation can leverage newer JDK APIs, optimize performance, or alter internal processing, provided it preserves the published signatures and behavior of the library.

## 1. How Does a Multi-Release JAR Select an Implementation?

An MR-JAR can contain classes in the root directory along with alternatives per Java version:

~~~text
codec.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       ├── 9/
│       │   └── com/example/codec/MessageCodec.class
│       └── 21/
│           └── com/example/codec/MessageCodec.class
└── com/
    └── example/
        └── codec/
            └── MessageCodec.class
~~~

The manifest must declare:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

Class selection rules:

- The JAR must have the manifest attribute `Multi-Release: true`.
- Version directories reside under `META-INF/versions/N`, where `N` is a Java version number of 9 or higher.
- When the runtime needs a class, Java selects the versioned entry with the highest version number not exceeding the runtime version.
- If no matching entry exists, Java uses the class in the root directory.
- Runtimes that do not support multi-release use the class in the root directory and do not treat entries in `META-INF/versions` as replacement classes.

For example, if the JAR has base, `versions/9`, and `versions/21`:

| Runtime | Selected implementation |
|---|---|
| Java 9 to 20 | `META-INF/versions/9` |
| Java 21 and later | `META-INF/versions/21` |

If `versions/25` is added, Java 25 and later runtimes prefer version 25. Versioned entries must correspond to the logical path of the base entry they replace.

If `Multi-Release: true` is missing, the `META-INF/versions` directory is not interpreted as versioned alternative implementations.

## 2. What Does Keeping an API Contract Consistent Include?

An API contract is more than method names. Consumers may depend on type structure, invocation rules, and observable results.

### Binary compatibility

Compiled bytecode links against class names, method names, and member descriptors. Between base and versioned implementations, keep the following stable:

- Fully qualified and binary name of the class/interface.
- Supertype and implemented interfaces.
- Public/protected constructors, methods, and fields that consumers are allowed to use.
- Method names, parameter types, return types, and JVM descriptors.
- Access levels and required inheritance relationships.

Changing a method from `public String encode(byte[] input)` to `public byte[] encode(String input)` breaks the contract. Existing consumers may encounter `NoSuchMethodError` or similar linkage errors when the runtime selects a versioned class that no longer has the method the bytecode calls.

Keeping the same method name while changing the return type can also change the descriptor. Do not assume matching method names alone are enough to guarantee binary compatibility.

### Source compatibility

Recompiling consumers also depends on:

- Generic types, type bounds, and return types.
- Declared checked exceptions.
- Visibility, overloads, and how the compiler resolves method calls.
- Annotations significant to the compiler, frameworks, or code generators.
- Public types appearing in API signatures.

An API might still link with existing bytecode while breaking consumer source compilation after an upgrade. Therefore, binary compatibility checks do not completely replace source compatibility checks.

### Behavioral compatibility

Implementations must adhere to the same published behavior:

- Preconditions on inputs and postconditions on outputs.
- Handling of `null`, empty inputs, and boundary values.
- Exception types and conditions under which exceptions are thrown.
- Result ordering, comparison rules, encoding, and data normalization.
- Mutability, thread-safety, and side effects.
- Resource ownership, closing, and release semantics.
- Locale, timezone, or charset rules when relevant to the API.

For example, if an API promises to throw `NullPointerException` when given `null`, a Java 21 implementation must not silently return `false` simply because a newer JDK API behaves differently.

### Module and service contracts

For modular JARs, the contract may also include:

- Module name.
- Exported packages (`exports`).
- Required dependencies (`requires`).
- Services declared with `uses` and `provides`.
- Packages opened for reflection when frameworks require deep access.

A versioned `module-info.class` can be placed in `META-INF/versions/9`. If the descriptor changes across runtimes, consumers may observe different packages or services. Change descriptors per version only when intentional and tested as part of the distribution contract.

## 3. What Is Allowed to Differ Between Implementations?

Implementations may vary internally without forcing consumers to change code:

- Algorithms, data structures, or caching strategies.
- Use of newer JDK APIs inside versioned classes.
- Loop optimizations, string handling, or I/O strategies.
- Organization of private or package-private helpers.
- Internal synchronization strategies, provided thread-safety guarantees are preserved.
- Memory or performance optimizations without changing promised results.

Avoid letting newer implementations:

- Remove or change public/protected signatures used by existing consumers.
- Change types appearing in the public API to types that exist only on newer JDKs.
- Alter `null` handling, exceptions, encoding, or return values.
- Break published ordering, mutability, or side effects.
- Require new dependencies while letting those dependencies leak into the base execution path.
- Expose public APIs that exist only on newer runtimes without clearly documenting the version dependency.

If an API genuinely exists only on Java 21 and later, treat it as an intentional runtime-dependent API and clearly document the version requirement. For libraries needing a single shared contract across all supported runtimes, keep the public API identical in every implementation.

## 4. Example: Keeping the Same API Between Java 17 Base and Java 21

This example uses a `MessageCodec` class with one public method:

~~~java
public static boolean isBlank(String input)
~~~

Published contract:

- `input` must not be `null`; if `null`, the method throws `NullPointerException`.
- Returns `true` when the string is empty or all code points satisfy `Character.isWhitespace` on the running JDK.
- Returns `false` when at least one code point is not whitespace.
- Does not mutate the input string.

The base implementation is compiled for Java 17 and iterates over code points:

~~~java
// src/base/com/example/codec/MessageCodec.java
package com.example.codec;

import java.util.Objects;

public final class MessageCodec {
    private MessageCodec() {
    }

    public static boolean isBlank(String input) {
        Objects.requireNonNull(input, "input");

        for (int offset = 0; offset < input.length();) {
            int codePoint = input.codePointAt(offset);

            if (!Character.isWhitespace(codePoint)) {
                return false;
            }

            offset += Character.charCount(codePoint);
        }

        return true;
    }

    // For example purposes only to identify which implementation is selected.
    // Not part of the public API.
    static String implementationId() {
        return "base-java17";
    }
}
~~~

The Java 21 implementation uses `String.isBlank()`, an API available since Java 11:

~~~java
// src/java21/com/example/codec/MessageCodec.java
package com.example.codec;

import java.util.Objects;

public final class MessageCodec {
    private MessageCodec() {
    }

    public static boolean isBlank(String input) {
        Objects.requireNonNull(input, "input");
        return input.isBlank();
    }

    // Package-private signature kept identical; body only for demo verification.
    static String implementationId() {
        return "java21";
    }
}
~~~

Both implementations are written differently yet preserve the same public method, null rule, and whitespace definition per the runtime's `Character.isWhitespace`. Both return identical results for the same input on the same JDK.

Because this contract relies on the JDK's Unicode character tables, if a library needs strictly invariant results across Unicode generations, define the exact set of code points in the contract and use the same predicate in every implementation.

The `implementationId()` method only illustrates which class the runtime selected. It is package-private and not part of the public API used by external consumers.

## 5. Packaging into a Multi-Release JAR

Source and output layout:

~~~text
project/
├── src/
│   ├── base/
│   │   └── com/example/codec/MessageCodec.java
│   ├── java21/
│   │   └── com/example/codec/MessageCodec.java
│   └── main/
│       └── com/example/codec/Main.java
└── build/
    ├── classes/
    │   ├── base/
    │   └── java21/
    └── MANIFEST.MF
~~~

The `Main` class is compiled alongside the base implementation. It calls the public API and the package-private diagnostic method to print the active implementation:

~~~java
// src/main/com/example/codec/Main.java
package com.example.codec;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("implementation=" + MessageCodec.implementationId());
        System.out.println("empty=" + MessageCodec.isBlank(""));
        System.out.println("space-and-tab=" + MessageCodec.isBlank(" \t"));
        System.out.println("non-breaking-space=" + MessageCodec.isBlank("\u00A0"));
        System.out.println("text=" + MessageCodec.isBlank("java"));

        try {
            MessageCodec.isBlank(null);
            throw new AssertionError("null should be rejected");
        } catch (NullPointerException expected) {
            System.out.println("null-contract=NullPointerException");
        }
    }
}
~~~

Compile the base class and main class with release 17:

~~~powershell
New-Item -ItemType Directory -Force build/classes/base, build/classes/java21 | Out-Null
javac --release 17 -d build/classes/base src/base/com/example/codec/MessageCodec.java src/main/com/example/codec/Main.java
~~~

Compile the Java 21 implementation separately:

~~~powershell
javac --release 21 -d build/classes/java21 src/java21/com/example/codec/MessageCodec.java
~~~

Create `build/MANIFEST.MF` with content:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

Package the base classes at the JAR root and add the Java 21 implementation to the versioned directory:

~~~powershell
jar --create --file build/codec.jar --manifest build/MANIFEST.MF -C build/classes/base . --release 21 -C build/classes/java21 .
~~~

Inspect the structure:

~~~powershell
jar --list --file build/codec.jar
~~~

Key entries:

~~~text
META-INF/MANIFEST.MF
com/example/codec/MessageCodec.class
com/example/codec/Main.class
META-INF/versions/21/com/example/codec/MessageCodec.class
~~~

On JDKs supporting the MR-JAR validation command, you can run:

~~~powershell
jar --validate --file build/codec.jar
~~~

This command helps catch certain structural errors in a multi-release JAR. It does not replace API and behavioral testing across implementations.

## 6. Running and Verifying the Selected Implementation

Run on Java 21 or later:

~~~powershell
java -cp build/codec.jar com.example.codec.Main
~~~

The runtime selects the class at `META-INF/versions/21`. Stdout:

~~~text
implementation=java21
empty=true
space-and-tab=true
non-breaking-space=false
text=false
null-contract=NullPointerException
~~~

On Java 17 through 20, the JAR has no matching versioned entry, so the runtime uses the base implementation.

To test the base implementation independently, create a JAR containing only the base classes and a regular manifest without `Multi-Release: true`:

~~~powershell
jar --create --file build/codec-base.jar -C build/classes/base .
java -cp build/codec-base.jar com.example.codec.Main
~~~

Stdout of the base-only JAR:

~~~text
implementation=base-java17
empty=true
space-and-tab=true
non-breaking-space=false
text=false
null-contract=NullPointerException
~~~

The two `implementation` lines differ because the runtime selects different implementations. All remaining public API results are identical. This is the target outcome: consumers observe the same contract even though different bytecode executes.

## 7. Comparing Public APIs of Versioned Classes

You can use `javap -public` to inspect the public surface of the base and newer implementations:

~~~powershell
javap -public -classpath build/classes/base com.example.codec.MessageCodec
javap -public -classpath build/classes/java21 com.example.codec.MessageCodec
~~~

Both must produce the same public signature:

~~~text
public final class com.example.codec.MessageCodec {
  public static boolean isBlank(java.lang.String);
}
~~~

`javap -public` is a quick check. For libraries published to many consumers, add a binary API compatibility tool such as japicmp or Revapi and store its results in CI.

Do not compare method names alone. Check descriptors, return types, visibility, generic signatures, class hierarchies, checked exceptions, and all published public/protected members.

## 8. Running the Same Contract Suite Against Every Implementation

A single contract test suite should be reused for the base and all versioned implementations. Do not write separate tests that exercise only one version's code path while skipping the others.

For the `isBlank` example, tests should at minimum verify:

| Case | Contracted result |
|---|---|
| Empty string | `true` |
| Spaces/tabs/newlines only | `true` |
| Contains letters or digits | `false` |
| Contains non-breaking space U+00A0 | `false` per `Character.isWhitespace` |
| `null` input | `NullPointerException` |

In CI, run the same test suite against:

- The base-only JAR to verify the base implementation.
- The MR-JAR on the lowest supported Java version.
- The MR-JAR on each runtime that has a versioned implementation, especially at `META-INF/versions/N` boundaries.
- The newest JDK that the project claims to support.

When adding a new implementation in `versions/25`, re-run the contract suite on Java 25 and later to verify that version 25 does not alter promised results.

Beyond return values, also test exceptions, nulls, edge cases, ordering, thread-safety, mutability, resource lifecycles, service loading, and reflection if they belong to the library contract.

## 9. Common Mistakes When Maintaining APIs Across Versions

| Mistake | Consequence | Resolution |
|---|---|---|
| Base has a public method that the versioned class removes | Compiled consumers may fail with linkage errors | Keep identical public/protected signatures in all replacement classes |
| Versioned class changes a parameter or return type | Binary descriptors no longer match | Check descriptors and API diffs before packaging |
| New implementation handles `null` differently from base | Same API behaves differently across JDKs | Define the null contract clearly and run the same test suite |
| Base and versioned classes throw different exception types | Consumers must handle different exceptions per runtime | Keep exception types and throw conditions per contract |
| Versioned class exposes a newer JDK type in a public signature | Consumers or older runtimes cannot use that API | Keep newer types inside internal implementation or document runtime requirements clearly |
| Testing only on the newest JDK | Bugs in the base or at version boundaries go unnoticed | Test base-only and each supported runtime |
| Forgetting `Multi-Release: true` | Runtime does not select versioned classes | Inspect the manifest and JAR entries |
| Placing classes in the wrong version directory | Runtime cannot find the alternative implementation | Use `META-INF/versions/N` with N >= 9 and exact package paths |
| Versioned module descriptor unexpectedly changes exports/services | Readability or service discovery changes across runtimes | Inspect the module descriptor for each version |
| Comparing only public method names | Misses descriptor, generic, exception, or hierarchy changes | Use API diff tools and contract tests |

## 10. Process for Maintaining an API Contract

When adding or modifying a versioned implementation, follow this sequence:

1. Document the public contract clearly before optimizing implementations: signatures, inputs, outputs, exceptions, nulls, thread-safety, and side effects.
2. Keep the base implementation compatible with the lowest supported runtime.
3. Add a versioned class only when there is a reason to use a newer JDK API or optimization.
4. Keep the same binary name and public API between the base and replacement versioned classes.
5. Do not let public signatures of a newer variant depend on types that exist only on higher runtimes, unless intentionally publishing a version-specific API.
6. Run the same contract suite against the base-only JAR and MR-JAR on target runtimes.
7. Compare APIs using `javap` or binary compatibility tools.
8. Inspect the manifest, versioned paths, and JAR structure.
9. Inspect module descriptors and service contracts if the JAR is modular.
10. Release the artifact once all supported runtimes satisfy the same published contract.

Multi-release JARs allow a library to vary its implementation by JDK without forcing consumers to change how they use it. Keeping signatures, module contracts, and public behavior consistent ensures different implementations remain executions of the exact same API.
