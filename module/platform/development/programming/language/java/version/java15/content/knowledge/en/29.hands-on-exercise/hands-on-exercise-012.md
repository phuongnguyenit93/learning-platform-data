# Capstone Exercise on a Supported JDK Using Still-Applicable Java 15 Capabilities

## 1. Exercise Prompt and Version Scope

You are tasked with building a Java utility that receives deployment-event text, normalizes it, generates a multi-line report, passes the report through a dynamically loaded formatter, and then **signs it digitally with Ed25519**. The test suite must prove that the report has exact content, the hidden class is defined properly, the signature validates, and any post-signing tampering is detected.

The exercise uses features **finalized in Java 15 that remain supported**:

| Capability | Foundation | Role in Exercise |
| --- | --- | --- |
| **Text blocks** — JEP 378 | Java language, standard since JDK 15 | Write readable multi-line report templates without concatenating literals |
| `String.formatted()` | `java.lang.String`, since Java 15 | Substitute `%s` arguments into a text block |
| `String.stripIndent()` | `java.lang.String`, since Java 15 | Normalize margins of runtime text |
| `String.translateEscapes()` | `java.lang.String`, since Java 15 | Interpret valid escape sequences in runtime strings |
| **Hidden classes** — JEP 371 | `MethodHandles.Lookup.defineHiddenClass`, since Java 15 | Define a helper class from bytecode in the lookup's package and invoke via `MethodHandle` |
| **EdDSA / Ed25519** — JEP 339 | Java Cryptography Architecture, since Java 15 | Sign and verify **exact bytes** of the report |
| `record` | Standard since Java 16 | Compact immutable return type for hidden-class output; standard syntax on JDK 17+ |

**JDK requirement:** Use **JDK 17 or later** to compile and run the code; the program compiles with `javac --release 17` and needs no `--enable-preview`. Java 15 is the historical release milestone of the core APIs practiced here, not a runtime version to pin in modern production. `record` is used because it is stable on the exercise's target JDK.

Several directions previewed in Java 15 later became permanent features in newer JDKs, such as records (Java 16), pattern matching for `instanceof` (Java 16), and sealed classes (Java 17). When writing new applications on JDK 17+, use standard syntax for your target JDK; this exercise depends on no preview features, incubator APIs, or removed behavior.

### Completion Criteria

- Use a text block with `formatted()` to build a report whose content and line order are verified exactly.
- Accept input containing `\n` as **two literal characters** in a `String`, decode it into an actual LF when needed, and handle invalid-escape errors.
- Use `stripIndent()` to remove common margins while preserving relative indentation.
- Load helper bytecode from a `.class` resource, create a **hidden class** via a full-privilege lookup in the matching package, and invoke its method via `MethodHandle`.
- Sign the report with a freshly generated Ed25519 key pair; verify with the public key; mutating the payload or switching public keys must yield `false`.
- Run both from the compiled classes directory **and** from a real JAR. Both must print `PASS 11 checks`.

## 2. Processing Flow Design

```text
Controlled input text in the example
       |
       +-- "    alpha\n      beta"  -- stripIndent() --> "alpha\n  beta"
       |
       +-- "ready\\nnext"          -- translateEscapes() --> "ready\nnext"
       |
       v
Fixed text block + formatted(...)  --> String report
       |
       v
CapstoneDemo reads HiddenRenderer.class
       |
       v
Lookup.defineHiddenClass(...) --> MethodHandle invokes render(String)
       |
       v
Report wrapped in BEGIN/END, UTF-8 encoded
       |
       +--> Ed25519 sign with PrivateKey
       |
       +--> Ed25519 verify with PublicKey: true
       |
       +--> Append "!" after signing then verify: false
       |
       +--> Verify with another public key: false
```

In the example, input strings are embedded in code so tests stay reproducible. When applying to HTTP/files/databases, **validate data at input boundaries**: type, length, allowed values, encoding, line-count limits, and access permissions. `stripIndent()` does not validate schemas; `translateEscapes()` is not a JSON parser.

**What gets signed:** sign the bytes of **the final report after all formatting steps**, not raw initial inputs before further transformation. If signer and verifier hash/sign bytes differing by even an LF/CRLF or a single space, verification fails. Here we fix `StandardCharsets.UTF_8` and a deterministic report-construction pipeline.

## 3. Setting Up a JDK-Only Java Project

No Maven, Gradle, JSON library, or database is required—only `java`, `javac`, and `jar` from JDK 17+.

Directory layout:

```text
java15-capstone/
├── src/
│   └── lab/
│       ├── CapstoneDemo.java
│       └── HiddenRenderer.java
└── out/                   # created by javac upon compilation
```

Both Java files share **package `lab`**. This is critical: bytecode passed to `Lookup.defineHiddenClass` must define a class in the same package as the lookup class, and the helper method can then be accessed through the returned lookup. When packaging a JAR, include both `CapstoneDemo.class` and `HiddenRenderer.class`.

### 3.1. Input Formatter: `src/lab/HiddenRenderer.java`

```java
package lab;

final class HiddenRenderer {
    static String render(String text) {
        return "BEGIN\n" + text + "END\n";
    }
}
```

This is a normal class compiled by `javac` to produce template bytecode `HiddenRenderer.class`. Reading those bytes and calling `defineHiddenClass` causes the JVM to define **a separate class** with hidden identity. Having the regular `HiddenRenderer.class` file in the JAR **does not turn the normally loaded class itself into a hidden class**. In production frameworks, bytecode can be generated dynamically instead of loaded from a pre-compiled class; this example focuses on the API and access boundaries.

The helper class is intentionally non-`public`, and `render` is package-private. The main program never calls `new HiddenRenderer()` directly; it invokes the hidden class's method via a `MethodHandle`.

### 3.2. Main Program and Test Suite: `src/lab/CapstoneDemo.java`

```java
package lab;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class CapstoneDemo {
    private static int passed = 0;

    private static void check(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
        passed++;
    }

    private record HiddenResult(Class<?> type, String text) {}

    private static HiddenResult renderByHiddenClass(String content) throws Throwable {
        byte[] classBytes;
        try (InputStream in = CapstoneDemo.class.getResourceAsStream(
                "HiddenRenderer.class")) {
            if (in == null) {
                throw new IOException("HiddenRenderer.class was not packaged");
            }
            classBytes = in.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(classBytes, true);
        Class<?> hiddenType = hiddenLookup.lookupClass();

        MethodHandle render = hiddenLookup.findStatic(
                hiddenType, "render", MethodType.methodType(String.class, String.class));
        return new HiddenResult(hiddenType, (String) render.invokeExact(content));
    }

    private static byte[] sign(PrivateKey key, byte[] payload) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(key);
        signer.update(payload);
        return signer.sign();
    }

    private static boolean verify(PublicKey key, byte[] payload, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(payload);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Throwable {
        String clean = "    alpha\n      beta".stripIndent();
        check(clean.equals("alpha\n  beta"), "stripIndent");

        String decoded = "ready\\nnext".translateEscapes();
        check(decoded.equals("ready\nnext"), "translateEscapes");

        String payload = """
                event=%s
                detail=%s
                status=%s
                """.formatted(
                "release",
                clean.replace("\n", " / "),
                decoded.replace("\n", " / "));

        String expectedPayload =
                "event=release\ndetail=alpha /   beta\nstatus=ready / next\n";
        check(payload.equals(expectedPayload), "text block + formatted");

        HiddenResult hidden = renderByHiddenClass(payload);
        check(hidden.type().isHidden(), "hidden class was created");
        check(hidden.text().equals("BEGIN\n" + expectedPayload + "END\n"),
                "hidden class rendered correct content");

        boolean loadByNameFailed = false;
        try {
            Class.forName(hidden.type().getName());
        } catch (ClassNotFoundException expected) {
            loadByNameFailed = true;
        }
        check(loadByNameFailed, "hidden class cannot be loaded by binary name");

        KeyPair pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        byte[] bytes = hidden.text().getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(pair.getPrivate(), bytes);

        check(signature.length == 64, "Ed25519 signature length");
        check(verify(pair.getPublic(), bytes, signature), "valid Ed25519 signature");
        check(!verify(pair.getPublic(),
                (hidden.text() + "!").getBytes(StandardCharsets.UTF_8), signature),
                "tampered message rejected");

        KeyPair unrelated = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        check(!verify(unrelated.getPublic(), bytes, signature),
                "unrelated public key rejected");

        boolean invalidEscapeRejected = false;
        try {
            "\\q".translateEscapes();
        } catch (IllegalArgumentException expected) {
            invalidEscapeRejected = true;
        }
        check(invalidEscapeRejected, "malformed escape rejected");

        System.out.println("PASS " + passed + " checks");
    }
}
```

**Why does `main` declare `throws Throwable`?** `MethodHandle.invokeExact` is specified to throw `Throwable`. That is convenient for a standalone exercise; in production, handle or map exceptions at an appropriate component boundary.

**Why use `record HiddenResult`?** To bundle the `Class<?>` and rendered string into a single immutable value without mutable holders. Since `record` is standard syntax as of Java 16, the entire sample compiles under `--release 17` with no Java 15 preview flags.

## 4. Compiling and Running from a Class Directory and a JAR

From the `java15-capstone` root directory, run:

```bash
javac --release 17 -d out src/lab/CapstoneDemo.java src/lab/HiddenRenderer.java
java -cp out lab.CapstoneDemo
```

**Exact stdout:**

```text
PASS 11 checks
```

Next, package both classes into a JAR and run from the JAR:

```bash
jar --create --file capstone.jar -C out .
java -cp capstone.jar lab.CapstoneDemo
```

Stdout is likewise:

```text
PASS 11 checks
```

The `jar` command creates a standard classpath JAR without requiring `module-info.java`. That is intentional so you can focus on the APIs independently of module configuration. In a **named module**, `Lookup.defineHiddenClass` still requires a full-privilege lookup in the matching runtime package/module, plus appropriate `requires`/`exports`/`opens` across module boundaries.

The sample above was verified on **JDK 24**, compiled with `--release 17`, and executed from both the class directory and the JAR. `--release 17` restricts compile-time APIs and bytecode to Java 17; nevertheless, testing directly on the lowest JDK version supported by your project remains mandatory in CI when committing to multi-runtime compatibility.

### Inspecting JAR Contents Yourself

```bash
jar --list --file capstone.jar
```

The listing must include at least `lab/CapstoneDemo.class`, `lab/CapstoneDemo$HiddenResult.class`, and `lab/HiddenRenderer.class`, alongside JAR metadata. If packaging, shading, or minimization strips `HiddenRenderer.class`, the program throws `IOException` with `HiddenRenderer.class was not packaged`. Never work around this by reading bytecode from a source directory at runtime.

## 5. Analyzing the 11 Checks

| Check | Expectation | Concept Verified |
| --- | --- | --- |
| 1. `stripIndent()` | `"alpha\n  beta"` | Strips common four leading spaces while keeping two relative spaces |
| 2. `translateEscapes()` | `"ready\nnext"` | Literal `\\n` (backslash + `n`) becomes an actual LF |
| 3. Text block and `formatted()` | 3-line string ending in LF | Compiler strips incidental margin; `%s` substitutes arguments |
| 4. Hidden class | `hidden.type().isHidden() == true` | Bytecode was defined as a new hidden class |
| 5. Content rendered by hidden class | `"BEGIN\n" + payload + "END\n"` | `MethodHandle` invokes target method and passes argument |
| 6. Cannot load hidden class by binary name | `ClassNotFoundException` on `Class.forName(hiddenName)` | Hidden class is not an ordinary class discoverable by name |
| 7. Signature length | 64 bytes | Ed25519 emits a deterministic-length signature |
| 8. Original signature check | `true` | Matching key pair's public key verifies exact bytes |
| 9. Post-signing payload modification | `false` | Message integrity protection |
| 10. Different public key | `false` | Signature fails against unrelated key |
| 11. Invalid escape `\\q` | `IllegalArgumentException` | `translateEscapes()` catches invalid escape grammar |

The program uses a custom `check` helper so checks always execute even when Java assertions (`-ea`) are disabled. On failure, it throws `AssertionError` and exits non-zero; only when all eleven checks pass does it print `PASS 11 checks`. Although keys are generated randomly per run, stdout remains deterministic because only **boolean results** are printed, not raw key or signature bytes.

### 5.1. Text Blocks, Whitespace, and Different Inputs

A text block is a **compiler-processed literal**:

```java
String fixed = """
        event=%s
        detail=%s
        status=%s
        """;
```

`fixed` contains three lines and a trailing LF. Formatting indentation from source layout is stripped by the compiler. `formatted` delegates to `String.format(this, args)`, so any `%` inside an **argument** passed to `%s` is not re-interpreted as a new format specifier.

`stripIndent` operates on a **runtime String**. In `"    alpha\n      beta"` there is no trailing LF, so common indentation is stripped and the two extra spaces before `beta` remain. Changing the input to `"    alpha\n      beta\n"` introduces an **empty trailing line** that affects minimum indentation; do not assume the output matches the non-trailing-LF case.

`translateEscapes` interprets only escapes supported by Java's String API; `"ready\\nnext"` in source denotes an actual `String` with `\` followed by `n`, not an initial LF. `"\\q"` is an invalid escape *in runtime data* and gets rejected. This API is not a JSON decoder and does not translate `\uXXXX` at runtime like a JSON parser; for JSON sources, use a JSON library.

### 5.2. Hidden Classes and `Lookup` Boundaries

This area is easy to misuse when moving from exercises into libraries or frameworks:

- `MethodHandles.lookup()` carries the context of the **calling** class. In `CapstoneDemo`, the lookup belongs to `lab.CapstoneDemo`, in the same package as `lab.HiddenRenderer`.
- `defineHiddenClass(classBytes, true)` requires a **full-privilege lookup**, valid bytecode, and a matching package name. `true` initializes the hidden class upon definition.
- The API returns a new `Lookup` whose `lookupClass()` refers to the hidden class. Use that lookup to find `render(String)` and invoke via `MethodHandle.invokeExact`.
- A hidden class has its own `Class<?>` identity and reports `isHidden() == true`, yet **cannot be retrieved via `Class.forName` using `getName()`**.
- Hidden classes serve code-generation and framework scenarios. They are **not a security sandbox** and do not replace input bytecode verification. The sample uses bytecode **built with the application**; avoid feeding untrusted bytes into a privileged lookup.
- With named modules, `opens` on a package can permit private lookups under matching conditions, yet a lookup returned by **cross-module `privateLookupIn`** drops `MODULE` access and cannot call `defineHiddenClass`. Place the hidden-class factory inside the module/package that owns the bytecode.

If you only need fixed string formatting in business code, a regular method or lambda is simpler. Hidden classes exist to demonstrate runtime capabilities and boundaries; use them in production only when justified by dynamic implementation generation, runtime frameworks, or code-generation systems.

### 5.3. Signing Processed Data with Ed25519

`KeyPairGenerator.getInstance("Ed25519")` generates key pairs. `Signature.getInstance("Ed25519")` performs two distinct roles depending on initialization with a private or public key.

**Signing:**

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(payloadUtf8);
byte[] signature = signer.sign();
```

**Verification:**

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(payloadUtf8);
boolean valid = verifier.verify(signature);
```

These are **two illustrative snippets** referencing variables already declared in context; the complete program is in Section 3. Digital signatures verify that a message was not altered and was created using the private key paired with a trusted public key. They **do not encrypt content** or conceal the report.

In real applications:

- Never generate ephemeral key pairs **for long-lived verification** as in the demo. Manage key lifecycles, distribute public keys over trusted channels, safeguard private keys (keystore/KMS/HSM per environment), and plan rotation and revocation.
- Define a **canonical representation** before signing: UTF-8, line endings, field ordering, time zones, and JSON canonicalization if applicable. Logically identical data with different bytes will fail verification.
- Never write private keys into logs, fixtures, CI artifacts, or repositories, and never transmit them alongside signed reports.
- In multi-message protocols, bind domain/version/payload type into the signed structure to prevent cross-context signature reuse.
- Use only providers and algorithms supported by your deployment environment and approved by security policy; never implement custom cryptography.

## 6. Boundary and Failure-Path Testing

The 11 checks cover the baseline happy and negative paths. When using this exercise as a foundation for production code, add tests for these groups:

| Group | Input or Operation | Expected / Tests to Add |
| --- | --- | --- |
| Empty text | `""`, all spaces, leading/trailing LF | Margin and trailing-line rules must be clear; validator rejects if business requires content |
| CR/LF | Mixed `\r`, `\n`, `\r\n` | Verify LF after `stripIndent` and final UTF-8 bytes before signing |
| Tabs | Lines starting with `\t` | Each tab counts as one whitespace character, not expanded to 4/8 spaces |
| Unicode | Vietnamese diacritics, emoji, NBSP | Exact value comparison; define length counting and Unicode normalization |
| Valid escapes | `\\t`, `\\s`, `\\\\`, octal | Verify output matches `translateEscapes` grammar |
| Invalid escapes | `\\q`, trailing `\`, `\\8` | `IllegalArgumentException`; mapped to controlled error responses |
| Missing resource | Strip `HiddenRenderer.class` from JAR | Clear `IOException`; verify packaging pipeline |
| Cross-package bytecode | Class bytes from a different package than lookup | Definition rejected; never use lookup to cross package boundaries |
| Unprivileged lookup | Use `MethodHandles.publicLookup()` to define hidden class | `IllegalAccessException` or appropriate access failure |
| Post-signing mutation | Alter character, append LF or space | Verify returns `false` |
| Wrong public key | Key from unrelated party | Verify returns `false` |
| Unsupported bytecode/algorithm | Runtime or provider lacks support | Clear configuration error; never fall back to unapproved algorithms |

**Signature note:** changing one Unicode character can alter multiple UTF-8 bytes; verification checks exact bytes, not "visually similar text". When signing cross-system payloads, enforce canonicalization and verify byte-for-byte.

**Negative-test note:** assert the **exception type** and contract rather than coupling to exact JVM internal message strings, which vary across JDK releases. An expected error counts as "test PASS" only when the failure was **intentional and verified**.

### 6.1. Applying JUnit Jupiter in Real Projects

`CapstoneDemo` uses `check` to run framework-free. In a JUnit Jupiter project, split scenarios into independent `@Test` methods using `assertEquals`/`assertTrue`/`assertFalse`/`assertThrows`. The following is a **test fragment requiring JUnit Jupiter and corresponding application code**, not a standalone `javac` file:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class StringContractsTest {
    @Test
    void stripsCommonIndent() {
        assertEquals("alpha\n  beta",
                "    alpha\n      beta".stripIndent());
    }

    @Test
    void rejectsMalformedEscape() {
        assertThrows(IllegalArgumentException.class,
                () -> "\\q".translateEscapes());
    }

    @Test
    void translatesRuntimeNewlineEscape() {
        assertEquals("ready\nnext",
                "ready\\nnext".translateEscapes());
    }
}
```

For signatures, add tests verifying against another public key, an appended character, and a single-byte flip. For hidden classes, verify `isHidden()` and `MethodHandle` output in an integration test against the actual bytecode resource. Separate unit tests for strings from packaging integration tests, because JAR resource stripping may not surface when running directly from a class directory.

## 7. Checks for JDK Upgrades and Production Releases

The goal goes beyond "works on the JDK in my IDE". Verify build, runtime, and packaged artifacts.

### 7.1. Distinguishing Compile JDK vs. Runtime JDK

- `java -version` shows the runtime JVM; `javac -version` shows the compiler. Check both before blaming source code.
- `javac --release 17` enforces Java 17 API and bytecode compatibility, but **does not prove** the program has been tested on every JDK 17+.
- If your project targets JDK 21 or 25 at runtime, pick `--release` matching your compatibility target and compile/test on target JDKs. Never use APIs newer than your chosen `--release`.
- Run the test suite on at least the **minimum supported JDK** and the deployment JDK. Especially with dynamic code, reflection, crypto providers, module paths, and packaging, bugs often appear only at runtime.

### 7.2. Packaging Classes and Resources

`CapstoneDemo.class.getResourceAsStream("HiddenRenderer.class")` looks up the resource in package `lab`. Inside the built JAR, the helper class must exist under `lab/`. Minimization or shading plugins may strip it when they detect no direct calls to `HiddenRenderer`. Configure packaging to retain this resource and test the **final JAR** as in Section 4.

Practical verification commands:

```bash
jar --list --file capstone.jar
java -cp capstone.jar lab.CapstoneDemo
```

In named-module applications, also check `module-info.class`, module path, readability, and package access. Avoid opening all packages with `--add-opens` as a permanent workaround for design issues; place the factory inside the module that owns the package.

### 7.3. Role of Java 15 Garbage Collectors in Modern Systems

Beyond the APIs in this exercise, Java 15 also promoted **ZGC** (JEP 377) and **Shenandoah** (JEP 379) to production status. Both remain relevant when optimizing latency, though **no GC change is needed** to run this capstone program. On modern JDKs, support for a given collector depends on distribution/vendor, OS, configuration, and JDK release changes; consult runtime documentation and measure workloads, metrics, and GC logs before selecting one. Never assume a collector is universally faster simply because it targets low latency.

In this exercise, the test suite does not depend on collector choice, thread scheduling, locale, wall clock, or specific random key bytes. Hence `PASS 11 checks` is deterministic even though a fresh Ed25519 key pair is generated on every run.

## 8. Common Mistakes in the Capstone Exercise

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Copying a text block and calling `stripIndent` without checking trailing LF | Shifts margins unexpectedly or alters message before signing | Assert exact string and bytes prior to signing |
| Confusing `"ready\\nnext"` with `"ready\nnext"` | Test silently exercises a different input than intended | Write separate tests for real LF vs. raw escape input |
| Treating `translateEscapes` as a JSON parser | `\\uXXXX` or JSON grammar fails expectations | Use a JSON parser for JSON; match API to data contract |
| Using `publicLookup()` or moving factory to another module | Insufficient privileges to define hidden class | Create a full-privilege lookup in the module/package owning the bytecode |
| Packaging only `CapstoneDemo.class` into the JAR | `HiddenRenderer.class` missing at runtime | Test the actual JAR artifact and preserve helper resources |
| Treating a hidden class as loadable via `Class.forName` | Cannot locate hidden class name | Retain the `Class<?>`/`MethodHandle` returned by the API |
| Passing untrusted input bytecode to a privileged lookup | Allows unverified logic to run inside package/module | Accept only verified bytecode and keep factory within trusted boundary |
| Signing text first then changing newlines, spaces, or encoding | Signature fails against final bytes | Normalize first, sign final bytes, keep canonical representation |
| Assuming Ed25519 encrypts content | Anyone receiving bytes can still read the report | Add separate encryption if confidentiality is needed; signatures prove integrity/origin |
| Testing only valid signatures | Fails to prove tampering detection | Add negative tests mutating payload and public key |
| Storing private keys in source or logs | Exposes signing capability | Use keystore/KMS and enforce key lifecycle policies |
| Passing unnecessary `--enable-preview` on JDK 17+ | Adds pointless dependency and undermines stability | Compile with `--release` and finalized APIs |
| Testing only `.class` directories during development | Misses missing-resource errors in JAR packaging | Run tests against the actual JAR on the target runtime |

## 9. Extension Exercises for Self-Assessment

These extensions build directly on the working program:

1. **Accept real parameters:** parameterize report generation with `event` and `detail`, validating against `null`, empty strings, and max lengths before formatting. Keep the text-block template fixed and never let user input act as a format string.
2. **Add a whitespace matrix:** test CRLF, tabs, trailing blank lines, trailing spaces, Vietnamese diacritics, and NBSP. Write `expected` using explicit Java string literals so LF and spaces are clearly visible.
3. **Flip one byte:** after signing, clone `byte[]` and flip one byte, confirming verification fails; re-verify the original bytes to confirm it passes. Do not log signatures or private keys.
4. **Test missing helper in JAR:** build a test JAR omitting `lab/HiddenRenderer.class`, run it, and verify the missing-resource exception. Then restore the proper JAR and verify all 11 checks pass.
5. **Apply named modules:** move the code into a module owning both classes, run on `--module-path`, and obtain the lookup inside that module. Distinguish `public` API exports for clients from internal privileges needed to define hidden classes.
6. **Test across target JDKs:** run the same source on both the project's minimum supported JDK and deployment JDK. Record versions, build commands, stdout, environmental issues, and JAR execution results.
7. **Design key management:** replace ephemeral keys with keys stored/managed under organizational policy, distributing public keys reliably. Add key ID/version resolution and cross-context signature protection.

Suggested self-grading criteria: preserves exact text and UTF-8 bytes; defines hidden class cleanly with a valid lookup; verifies intact signatures; rejects tampered data and wrong public keys; packaged JAR runs standalone; uses zero preview features or external libraries; reports clear errors on failure branches.

## 10. Official References

- [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks finalized in Java 15 and whitespace rules.
- [Javadoc `String`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `formatted()`, `stripIndent()`, `translateEscapes()`, and exception contracts.
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): purpose and properties of hidden classes.
- [Javadoc `MethodHandles.Lookup`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, lookup privileges, and module boundaries.
- [JEP 339 — Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): EdDSA/Ed25519 introduced in JDK 15.
- [Javadoc `Signature`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): `initSign`/`update`/`sign` and `initVerify`/`verify` workflows.
- [JEP 377 — ZGC (Production)](https://openjdk.org/jeps/377), [JEP 379 — Shenandoah (Production)](https://openjdk.org/jeps/379): Java 15 GC milestones still relevant when choosing modern runtimes.
- [Java Compiler — `javac`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` option and compilation compatibility.
