# Charset.forName(), Canonical Names, Aliases, and UnsupportedCharsetException

> **Chapter:** UTF-8 by Default  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Look up charsets dynamically by name, understand canonical names and aliases, check whether a charset is supported by the runtime, and handle `IllegalCharsetNameException`, `UnsupportedCharsetException`, and `NullPointerException` properly. Know when to use `StandardCharsets` and when to use `Charset.forName()` on modern JDKs.

## 1. Why Look Up a Charset by Name?

In Java, many APIs accept a `Charset` object to convert between bytes and characters. There are two common situations:

- The application knows the data format's encoding in advance, such as UTF-8 in a protocol or file format.
- The application receives a charset name from configuration, command-line arguments, or external metadata and must look it up at runtime.

The first situation should use standard constants like `StandardCharsets.UTF_8`. The second situation can use `Charset.forName(name)` because the name is only known when the program runs.

Do not treat `Charset.forName()` as a longer way to write `StandardCharsets.UTF_8`. The two approaches solve different needs:

- Constants in `StandardCharsets` represent charsets that Java is required to support.
- `Charset.forName()` looks up by name or alias and can fail if the name is invalid or the runtime lacks that charset.

JEP 400 makes UTF-8 Java's default charset starting in JDK 18 under default configuration. This does not change charset-name lookup rules: `Charset.forName("UTF-8")` remains a lookup requesting a charset by name; `Charset.defaultCharset()` is the API for querying the JVM's default charset.

## 2. Charset, Canonical Names, and Aliases

### 2.1. What Is a Charset?

A `Charset` represents a mapping between sequences of Unicode characters and sequences of bytes. It defines how to:

- Encode characters into bytes.
- Decode bytes into characters.
- Handle unrepresentable data or malformed byte sequences via encoders/decoders and their corresponding error policies.

A charset has one canonical name and may have multiple aliases. For instance, a runtime can accept multiple spellings for the same encoding. Those spellings are not different encodings just because the name strings differ.

`Charset` objects are immutable and thread-safe. Encoders/decoders created from a charset maintain their own state; do not assume a `CharsetEncoder` or `CharsetDecoder` used concurrently is also thread-safe.

### 2.2. Canonical Name

`Charset.name()` returns the charset's canonical name. The canonical name is the identifier used in the Java API and standardized per the corresponding charset's conventions.

Example:

~~~java
import java.nio.charset.Charset;

public class CanonicalNameExample {
    public static void main(String[] args) {
        Charset charset = Charset.forName("utf-8");
        System.out.println(charset.name());
    }
}
~~~

Output:

~~~text
UTF-8
~~~

The input name can be lowercase, yet `name()` returns the canonical name published by the charset object.

Use `name()` when recording the charset actually selected in logs or metadata. Do not use the raw user-supplied string as proof that the runtime chose the right charset.

### 2.3. Aliases

`Charset.aliases()` returns the set of aliases for a charset. Aliases are alternative names accepted by the runtime to look up the same charset.

Example:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class CharsetAliases {
    public static void main(String[] args) {
        Charset charset = StandardCharsets.UTF_8;

        System.out.println("canonical=" + charset.name());
        for (String alias : charset.aliases()) {
            System.out.println("alias=" + alias);
        }
    }
}
~~~

Output has the form:

~~~text
canonical=UTF-8
alias=...
alias=...
~~~

The exact alias set depends on the charset provider and JDK. Do not copy an alias list observed on one machine as a mandatory list across all vendors.

`aliases()` returns an unmodifiable set. You can iterate, inspect, or log it; you cannot add aliases to this set to alter how the JVM resolves names.

### 2.4. Names Are Case-Insensitive

Charset names are case-insensitive during lookup. For example, all of the following spellings resolve to UTF-8 on a standard JDK:

~~~java
import java.nio.charset.Charset;

public class CharsetNameCase {
    public static void main(String[] args) {
        System.out.println(Charset.forName("UTF-8").name());
        System.out.println(Charset.forName("utf-8").name());
        System.out.println(Charset.forName("UtF-8").name());
    }
}
~~~

Output:

~~~text
UTF-8
UTF-8
UTF-8
~~~

There is no need to uppercase the name yourself before calling the API. If you want to normalize a configuration string for display, still take the resolved name from `Charset.name()`.

### 2.5. The Canonical Name Does Not Always Match the User-Provided String

When receiving `utf-8` or another alias published by the runtime in configuration, log both if diagnostics are needed:

- The original configured value.
- The canonical name from `charset.name()`.

Example log:

~~~text
configuredCharset=utf-8
resolvedCharset=UTF-8
~~~

This distinguishes the configured string from the charset the runtime actually resolved.

## 3. Using Charset.forName()

### 3.1. Syntax and Behavior

Syntax:

~~~java
Charset charset = Charset.forName("UTF-8");
~~~

`Charset.forName(String charsetName)` looks up a charset by name or alias. If the runtime supports that name, the method returns a `Charset` object.

Name lookup is case-insensitive. If no supported charset is found, the method throws `UnsupportedCharsetException`. If the name violates charset naming syntax rules, it throws `IllegalCharsetNameException`. Passing `null` throws `NullPointerException`.

Cases to distinguish:

| Input | Result |
|---|---|
| Supported canonical name, e.g., `UTF-8` | Returns the charset |
| Runtime-supported alias | Returns the charset under its canonical name |
| Syntactically valid name unsupported by the runtime | `UnsupportedCharsetException` |
| String that is not a valid charset name | `IllegalCharsetNameException` |
| `null` | `NullPointerException` |

There is no automatic fallback to UTF-8 when `forName()` fails. If an application wants a fallback, it must define that policy explicitly.

### 3.2. Example Looking Up a Canonical Name

~~~java
import java.nio.charset.Charset;

public class CharsetForName {
    public static void main(String[] args) {
        Charset charset = Charset.forName("UTF-8");

        System.out.println(charset.name());
        System.out.println(charset.displayName());
    }
}
~~~

`name()` is the canonical name used for identification. `displayName()` is a human-readable display name that can depend on locale and should not be used as a configuration key or protocol identifier.

### 3.3. Example Looking Up Aliases

~~~java
import java.nio.charset.Charset;

public class ResolveAlias {
    public static void main(String[] args) {
        Charset charset = Charset.forName("utf-8");

        for (String alias : charset.aliases()) {
            Charset resolved = Charset.forName(alias);
            if (!resolved.name().equals(charset.name())) {
                throw new AssertionError("Alias resolved to another charset");
            }
        }

        System.out.println("All reported aliases resolve to "
                + charset.name());
    }
}
~~~

This example uses the exact aliases published by the charset object itself. It does not assume a specific alias must exist across all runtimes.

### 3.4. Do Not Compare Object Identity

When comparing two charsets, use `equals()` or canonical names:

~~~java
Charset first = Charset.forName("UTF-8");
Charset second = Charset.forName("utf-8");

System.out.println(first.equals(second));
System.out.println(first.name().equals(second.name()));
~~~

Output:

~~~text
true
true
~~~

Do not rely on `first == second` as a contract. Applications should compare charsets by identity semantics (`equals` or name), not by assuming whether the runtime returns the exact same object instance.

## 4. Valid Charset Names and IllegalCharsetNameException

### 4.1. Distinguishing Syntactically Invalid Names from Unsupported Charsets

These two exceptions mean different things:

- `IllegalCharsetNameException`: the string is not a valid charset name.
- `UnsupportedCharsetException`: the name is valid, but no matching charset is supported in the runtime.

Valid charset names use ASCII letters, digits, and certain API-permitted punctuation characters such as `-`, `+`, `:`, `_`, and `.`; the first character must be a letter or digit. For example, `UTF 8` is invalid because it contains a space, whereas `X-EXAMPLE-CHARSET` is syntactically valid even though the runtime may not support it.

Example with a string containing a space:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.IllegalCharsetNameException;

public class InvalidCharsetName {
    public static void main(String[] args) {
        try {
            Charset.forName("UTF 8");
        } catch (IllegalCharsetNameException exception) {
            System.out.println(exception.getClass().getSimpleName());
            System.out.println(exception.getCharsetName());
        }
    }
}
~~~

Output:

~~~text
IllegalCharsetNameException
UTF 8
~~~

Charset names follow syntax rules defined by the API. Do not automatically strip arbitrary characters or spaces and proceed without explicit configuration rules.

### 4.2. UnsupportedCharsetException Is a Different Error

A syntactically valid name with no supporting provider results in `UnsupportedCharsetException`.

The following example produces this output only when the runtime has no provider registered for that name:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.UnsupportedCharsetException;

public class UnsupportedCharsetName {
    public static void main(String[] args) {
        try {
            Charset.forName("X-EXAMPLE-CHARSET-NOT-INSTALLED");
        } catch (UnsupportedCharsetException exception) {
            System.out.println(exception.getClass().getSimpleName());
            System.out.println(exception.getCharsetName());
        }
    }
}
~~~

Expected output in a runtime without a provider for the test name:

~~~text
UnsupportedCharsetException
X-EXAMPLE-CHARSET-NOT-INSTALLED
~~~

This is a syntactically valid name but not a required standard charset. An environment with a custom provider could certainly support it; therefore, do not rely on it as a portable test unless you control the providers.

### 4.3. NullPointerException

`Charset.forName(null)` has no lookup meaning and throws `NullPointerException`.

If the name comes from configuration or an external API, check for null beforehand to raise a configuration error with clear application semantics:

~~~java
static Charset resolveCharset(String configuredName) {
    if (configuredName == null) {
        throw new IllegalArgumentException("Charset name is required");
    }
    return Charset.forName(configuredName);
}
~~~

This is an application policy. It turns a null failure into an `IllegalArgumentException` with an application-defined message without changing `Charset.forName()`'s original contract.

## 5. Using Charset.isSupported() When Only Checking Support

`Charset.isSupported(String charsetName)` checks whether a name is supported by the runtime.

Example:

~~~java
import java.nio.charset.Charset;

public class CharsetSupportCheck {
    public static void main(String[] args) {
        System.out.println(Charset.isSupported("UTF-8"));
        System.out.println(Charset.isSupported("X-UNKNOWN-CHARSET"));
    }
}
~~~

In a runtime without a provider for the test name, the output is:

~~~text
true
false
~~~

Distinction:

- Use `isSupported()` when you only need to ask whether the runtime supports that name.
- Use `forName()` when you need the `Charset` object to encode/decode.

`isSupported()` returns `false` for valid but unsupported names. Syntactically invalid names can still throw `IllegalCharsetNameException`; passing `null` throws `NullPointerException`. Do not assume `false` handles every kind of invalid input.

There is no need to always call `isSupported()` before `forName()`. If you ultimately need the charset object anyway, calling `forName()` once and handling exceptions is usually cleaner.

## 6. Standard Charsets Guaranteed by Java

Java requires every implementation to support the standard charsets declared in `StandardCharsets`:

| Constant | Canonical name | Description |
|---|---|---|
| `StandardCharsets.US_ASCII` | `US-ASCII` | 7-bit ASCII |
| `StandardCharsets.ISO_8859_1` | `ISO-8859-1` | Latin-1 |
| `StandardCharsets.UTF_8` | `UTF-8` | 8-bit Unicode Transformation Format |
| `StandardCharsets.UTF_16` | `UTF-16` | 16-bit Unicode Transformation Format |
| `StandardCharsets.UTF_16BE` | `UTF-16BE` | Big-endian UTF-16 |
| `StandardCharsets.UTF_16LE` | `UTF-16LE` | Little-endian UTF-16 |

Example:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class StandardCharsetsExample {
    public static void main(String[] args) {
        Charset utf8 = StandardCharsets.UTF_8;
        Charset byName = Charset.forName("UTF-8");

        System.out.println(utf8.name());
        System.out.println(utf8.equals(byName));
    }
}
~~~

Output:

~~~text
UTF-8
true
~~~

When the encoding is known and belongs to the standard set, prefer `StandardCharsets` constants. This approach:

- Avoids string configuration lookups.
- Cannot fail with `UnsupportedCharsetException` for required standard charsets.
- Clearly expresses the data format expected by the code.
- Eliminates typos in charset names.

Do not equate Java's mandatory support for UTF-8 with the default charset always being UTF-8 in every mode. JEP 400 governs the default charset on JDK 18+ in default configuration; `StandardCharsets.UTF_8` is an explicit charset constant.

## 7. Charset.forName() and Charset.defaultCharset() Solve Different Problems

| API | Question answered | When to use |
|---|---|---|
| `Charset.forName(name)` | Does the runtime have the charset designated by this name? | Name comes from config or metadata |
| `Charset.isSupported(name)` | Does the runtime support this name? | Capability check |
| `Charset.defaultCharset()` | What is the JVM's current default charset? | Diagnostics or default-charset-dependent APIs |
| `StandardCharsets.UTF_8` | What is the standard UTF-8 object? | Data/protocol mandates UTF-8 |

Example:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class CharsetChoice {
    public static void main(String[] args) {
        Charset configured = Charset.forName("UTF-8");
        Charset defaultCharset = Charset.defaultCharset();

        System.out.println("configured=" + configured.name());
        System.out.println("default=" + defaultCharset.name());
        System.out.println("same=" + configured.equals(defaultCharset));
        System.out.println("constant=" + StandardCharsets.UTF_8.name());
    }
}
~~~

On JDK 18+ with default configuration, the output is typically:

~~~text
configured=UTF-8
default=UTF-8
same=true
constant=UTF-8
~~~

If the runtime uses compatibility mode or another startup configuration, the default charset may differ. `forName("UTF-8")` still looks up UTF-8; it does not query the default charset.

## 8. Listing Charsets Supported by the Runtime

`Charset.availableCharsets()` returns a map of canonical names to charset objects supported by the current runtime.

Example:

~~~java
import java.nio.charset.Charset;

public class AvailableCharsets {
    public static void main(String[] args) {
        Charset.availableCharsets().forEach((name, charset) ->
                System.out.println(name + " -> " + charset.displayName()));
    }
}
~~~

The returned map is unmodifiable, and its keys are sorted in case-insensitive order. It is useful for diagnostic tools or configuration pages that need to display available charsets.

Do not:

- Hard-code the entire output of `availableCharsets()` as expected output across all vendors.
- Assume every runtime has the exact same charsets beyond the mandatory group.
- Use `displayName()` as an identifier key since display names can depend on locale.
- Assume every charset in the list is appropriate for a specific protocol.

The list can reflect charsets supplied via providers in the runtime. When relying on additional charsets, document the module/JAR/provider and how the runtime discovers that provider.

## 9. Charset Providers and Charsets Outside the Standard Group

Java provides the `java.nio.charset.spi.CharsetProvider` SPI so runtimes can discover additional charset providers.

A provider can supply charsets outside the standard group. This means:

- A name unsupported in runtime A may be supported in runtime B if B installs the provider.
- `Charset.availableCharsets()` may include additional canonical names.
- `Charset.forName(name)` may succeed in one environment yet throw `UnsupportedCharsetException` in another.
- An application depending on a charset provider must declare and package the provider as a dependency.

For modular applications, the provider must be packaged and registered via the JPMS service mechanism. For example, a module descriptor might declare:

~~~java
module com.example.charset.provider {
    provides java.nio.charset.spi.CharsetProvider
        with com.example.charset.CustomCharsetProvider;
}
~~~

The class name above is illustrative; an actual provider must implement the SPI and supply valid charsets. During deployment, verify the module/provider is present in the runtime image and discovered by the service mechanism.

Do not confuse a charset provider with adding aliases to `Charset.aliases()`. Aliases are alternative names published by a provider for a charset; application users cannot mutate the alias set of an existing charset themselves.

## 10. Handling Charset Names Obtained from Configuration

Charset names often come from:

- Configuration files.
- Environment variables.
- HTTP metadata or content types.
- Command-line arguments.
- Database/message broker configurations.
- Metadata of an externally imported file.

These are inputs requiring validation. Do not pass unvalidated values straight to APIs and let low-level exceptions leak to user interfaces.

### 10.1. Resolution Helper with Clear Messages

~~~java
import java.nio.charset.Charset;
import java.nio.charset.IllegalCharsetNameException;
import java.nio.charset.UnsupportedCharsetException;

public final class CharsetConfig {
    public static Charset resolve(String configuredName) {
        if (configuredName == null || configuredName.isBlank()) {
            throw new IllegalArgumentException(
                    "Configuration 'charset' must not be blank");
        }

        try {
            return Charset.forName(configuredName);
        } catch (IllegalCharsetNameException exception) {
            throw new IllegalArgumentException(
                    "Invalid charset name: " + configuredName, exception);
        } catch (UnsupportedCharsetException exception) {
            throw new IllegalArgumentException(
                    "Charset is not supported: " + configuredName, exception);
        }
    }

    public static void main(String[] args) {
        Charset charset = resolve(args.length == 0 ? "UTF-8" : args[0]);
        System.out.println(charset.name());
    }
}
~~~

Compile:

~~~shell
javac --release 18 -d out CharsetConfig.java
~~~

Run:

~~~shell
java -cp out CharsetConfig utf-8
~~~

Output:

~~~text
UTF-8
~~~

The example passes the configured value as-is to `forName()`. If the configuration format permits leading/trailing whitespace, you may trim first, but define that rule in the config parsing layer; do not silently rewrite charset names everywhere.

### 10.2. Choosing an Intentional Fallback

Some applications may want to fall back to UTF-8 if configuration is missing. Such a policy should distinguish:

- Configuration absent: use an application-defined default, typically `StandardCharsets.UTF_8`.
- Configuration present with an invalid name: report a configuration error.
- Configuration valid but unsupported by the runtime: report missing dependency/provider or prompt for proper installation.

Example:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

static Charset configuredCharset(String name) {
    if (name == null || name.isBlank()) {
        return StandardCharsets.UTF_8;
    }
    return Charset.forName(name);
}
~~~

Here the fallback applies only when the value is absent. If a name was supplied and is wrong, `forName()` still fails. This prevents a typo like `UTF_8` from silently turning into UTF-8 and masking a misconfiguration.

Do not use `Charset.defaultCharset()` as a fallback for a file/protocol format that specifies UTF-8. The default charset is a JVM setting; data formats need an explicit encoding.

## 11. Related Exceptions and How to Handle Them

| Exception | When it occurs | How to handle |
|---|---|---|
| `IllegalCharsetNameException` | Name violates charset syntax | Validate input/config; do not silently rewrite |
| `UnsupportedCharsetException` | Name is valid, but runtime lacks support | Install/package the right provider or report unsupported configuration |
| `NullPointerException` | Passed name is `null` | Validate null at the application boundary |
| Application `IllegalArgumentException` | Config layer wraps lookup errors as config errors | Preserve the cause for diagnostics |
| `UnsupportedOperationException` | Not a name-lookup error; may occur in other APIs when an operation is unsupported | Check the contract of the API actually called |

`IllegalCharsetNameException` and `UnsupportedCharsetException` are both subclasses of `IllegalArgumentException`, yet their meanings differ. To provide accurate user messages, catch each type individually before wrapping into a configuration-layer exception.

Do not catch broad `Exception` around every charset operation and fall back to UTF-8. That can hide programming bugs, I/O errors, or data corruption.

## 12. Testing Canonical Names, Aliases, and Errors Portably

### 12.1. Standard Charset Test

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class StandardCharsetTest {
    public static void main(String[] args) {
        Charset resolved = Charset.forName("UTF-8");

        if (!resolved.equals(StandardCharsets.UTF_8)) {
            throw new AssertionError("UTF-8 lookup did not resolve to UTF-8");
        }

        if (!"UTF-8".equals(resolved.name())) {
            throw new AssertionError("Unexpected canonical name");
        }
    }
}
~~~

This test is portable because UTF-8 is a mandatory standard charset.

### 12.2. Testing Aliases Published by the Runtime

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class CharsetAliasTest {
    public static void main(String[] args) {
        Charset charset = StandardCharsets.UTF_8;

        for (String alias : charset.aliases()) {
            Charset resolved = Charset.forName(alias);
            if (!resolved.name().equals(charset.name())) {
                throw new AssertionError("Alias resolved incorrectly: " + alias);
            }
        }
    }
}
~~~

This test does not assume identical alias lists across all JDKs. It verifies an invariant: every alias published by the current object must resolve back to the same canonical name.

### 12.3. Testing Syntactically Invalid Names

~~~java
import java.nio.charset.Charset;
import java.nio.charset.IllegalCharsetNameException;

public class IllegalCharsetTest {
    public static void main(String[] args) {
        try {
            Charset.forName("UTF 8");
            throw new AssertionError("Expected IllegalCharsetNameException");
        } catch (IllegalCharsetNameException expected) {
            System.out.println("invalid-name");
        }
    }
}
~~~

Expected output:

~~~text
invalid-name
~~~

### 12.4. Testing Unsupported Charsets

Testing `UnsupportedCharsetException` is portable only when the test controls the provider list. On a standard runtime without a provider installed for the test name:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.UnsupportedCharsetException;

public class UnsupportedCharsetTest {
    public static void main(String[] args) {
        String name = "X-EXAMPLE-CHARSET-NOT-INSTALLED";

        try {
            Charset.forName(name);
            throw new AssertionError("Test charset unexpectedly supported");
        } catch (UnsupportedCharsetException expected) {
            System.out.println("unsupported-name");
        }
    }
}
~~~

Expected output under controlled provider conditions:

~~~text
unsupported-name
~~~

If a test runs in a runtime with extra providers, it must use a fixture name controlled by the test/provider or verify capabilities upfront. Do not pick an arbitrary name and assume every machine lacks support for it.

## 13. Diagnostic Workflow When Charset Lookup Differs Between Environments

When `Charset.forName(name)` succeeds on a developer machine yet throws `UnsupportedCharsetException` in production:

1. Record the exact configured string prior to normalization.
2. Record the canonical name when lookup succeeds.
3. Record `java --version`, `java.vendor`, and `java.runtime.version`.
4. Compare `Charset.availableCharsets()` across both runtimes.
5. Verify whether provider JARs/modules are packaged in both environments.
6. For modular apps, check provider modules and service registration.
7. Check whether a custom runtime image retains the required modules/dependencies.
8. Create a minimal reproducer calling only `Charset.forName(name)`.
9. Do not swap the configured name to a random alias to make the error disappear; verify whether the name is documented/supported by the provider.
10. Document the conclusion: invalid input syntax, unsupported charset, or missing deployed provider.

Environment information should be collected without exposing sensitive config values. If the charset name comes from an external content type, log a sanitized value and limit input length.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `Charset.forName("UTF-8")` queries the default charset | It looks up the charset named UTF-8; `defaultCharset()` queries the default |
| `UTF8` and `UTF-8` are definitely two distinct charsets | One name can be an alias of a canonical name; verify with `name()` |
| Alias lists are identical across all JDKs | Providers/vendors may publish different aliases |
| `isSupported()` handles all bad inputs by returning `false` | Syntactically invalid names can throw `IllegalCharsetNameException`; null throws NPE |
| `UnsupportedCharsetException` means invalid syntax | The name is valid, but the runtime does not support it |
| `forName()` automatically falls back to UTF-8 | There is no automatic fallback |
| Every charset besides UTF-8 is obsolete | Java still supports many standard charsets; choose according to format/protocol |
| `displayName()` is the canonical name | Use `name()` to retrieve the canonical name |
| Comparing charsets with `==` is part of the contract | Use `equals()` or compare canonical names |
| `StandardCharsets.UTF_8` depends on the default charset | It is an explicit constant, independent of the default |
| JEP 400 makes all I/O automatically UTF-8 | It only changes the default charset; many APIs have their own encoding rules or take explicit charsets |

## 15. Practice Exercises

### Exercise 1 — Normalizing Charset Names

Call `Charset.forName()` with `UTF-8`, `utf-8`, and `UtF-8`. Print `name()` for each result.

**Passing criteria:** Explain why the inputs differ in letter case while the canonical name is uniform.

### Exercise 2 — Exploring Aliases

Retrieve `StandardCharsets.UTF_8.aliases()`, iterate over each alias, and resolve it again with `Charset.forName()`.

**Passing criteria:** Verify that every alias published by the runtime points to the same canonical name without hard-coding the alias list.

### Exercise 3 — Distinguishing the Two Error Types

Test an invalid name like `UTF 8` and a valid name unsupported by providers.

**Passing criteria:** Distinguish `IllegalCharsetNameException` from `UnsupportedCharsetException`, and state the condition required for the unsupported test to be reproducible.

### Exercise 4 — Checking Charset Providers

List `Charset.availableCharsets()` on a full JDK and on your project's custom runtime image. If extra providers exist, inspect the module/service configuration.

**Passing criteria:** Explain why two runtimes can have different charset lists.

### Exercise 5 — Designing a Fallback

Write a function reading a charset name from config. When the config is absent, use explicit UTF-8; when the name is invalid or unsupported, throw a configuration error preserving the cause.

**Passing criteria:** Do not silently fall back when the config supplies an invalid name.

## 16. Official Documentation

1. [Charset — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): `forName`, `isSupported`, `name`, `aliases`, `availableCharsets`, and exceptions.
2. [StandardCharsets — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html): required supported charsets.
3. [IllegalCharsetNameException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/IllegalCharsetNameException.html): invalid charset name error.
4. [UnsupportedCharsetException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/UnsupportedCharsetException.html): runtime-unsupported charset error.
5. [CharsetProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/spi/CharsetProvider.html): SPI for additional charset providers.
6. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change in JDK 18 and compatibility notes.
7. [JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): API baseline context when compiling for older releases.

**Expected outcome:** Be able to accept charset names from configuration, resolve the proper canonical name, check aliases, distinguish syntax errors from unsupported charsets, and choose fallbacks per application policy. When using a fixed encoding like UTF-8, prefer `StandardCharsets.UTF_8`; when dynamic name lookup is needed, use `Charset.forName()` and handle errors according to their root cause.
