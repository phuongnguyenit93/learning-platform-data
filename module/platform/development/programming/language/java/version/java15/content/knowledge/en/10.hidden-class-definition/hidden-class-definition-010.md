# ClassFormatError, VerifyError, and Class Version Errors When Defining Hidden Classes (Java 15+)

## 1. Why Can Hidden Classes Also Encounter Class File Errors?

Since **Java 15**, Java supports creating *hidden classes* via `MethodHandles.Lookup.defineHiddenClass(byte[] bytes, boolean initialize, ClassOption... options)`. Instead of finding an existing class by name, the API accepts **bytecode in `.class` file format** and asks the JVM to define a new class. A successful outcome returns a `MethodHandles.Lookup` bound to the newly created hidden class.

Even though it is called "hidden", the JVM **still must read the class file structure, check its version, verify bytecode, and link the class** according to safety rules. Thus invalid `byte[]` data can trigger `ClassFormatError`, `VerifyError`, or `UnsupportedClassVersionError`.

This lesson clearly distinguishes these three errors, how to reproduce them on Java 17+, their significance in the `defineHiddenClass` flow, and how to fix their root causes. These APIs remain supported in modern JDKs; do not use legacy mechanisms or flags that disable bytecode verification.

## 2. Three Error Types: Same Class File Domain, Different Causes

| Error | When does it happen? | Nature | Example causes |
| --- | --- | --- | --- |
| `ClassFormatError` | The JVM cannot interpret the input bytes as a valid `ClassFile` structure | **Invalid class file format** | Wrong 4 magic bytes, malformed constant pool, broken attribute structure |
| `VerifyError` | The file structure can be parsed, yet bytecode fails verification | **Violation of code verification rules** | Instruction returning a value mismatched with declared type, invalid operand stack state |
| `UnsupportedClassVersionError` | `major_version` or `minor_version` is unsupported by the current JVM | **Incompatible/wrong class file version** | Class compiled with a JDK too new for the runtime, or file using incompatible preview bytecode |

**Crucial point:** `UnsupportedClassVersionError` is **a subclass of `ClassFormatError`**. Therefore, when classifying errors with `catch`, you must catch `UnsupportedClassVersionError` before `ClassFormatError`. Conversely, `VerifyError` is a separate branch directly under `LinkageError`, **not** a subclass of `ClassFormatError`.

## 3. Exact Exception Hierarchy

```text
java.lang.Throwable
  └── java.lang.Error
       └── java.lang.LinkageError
            ├── java.lang.ClassFormatError
            │    └── java.lang.UnsupportedClassVersionError
            └── java.lang.VerifyError
```

All of them are unchecked `Error`s not enforced at compile time. They differ from ordinary `Exception`s:

- You do not need to add them to `throws` when writing a method that calls `defineHiddenClass`.
- In production applications, you normally **should not catch `Error` and continue running as if nothing happened**. Focus on fixing the bad bytecode or configuration.
- In dynamic code-loading tools or tests, you can catch specific types at the class-definition boundary to log the failure and abort that operation.
- An overly early `catch (ClassFormatError e)` will also catch `UnsupportedClassVersionError`, losing version error classification.

A properly ordered classification pattern:

```java
try {
    lookup.defineHiddenClass(classBytes, false);
} catch (UnsupportedClassVersionError e) {
    // Class version is not supported by this JVM.
} catch (ClassFormatError e) {
    // Class file structure is invalid.
} catch (VerifyError e) {
    // Bytecode failed verification.
}
```

The snippet above only illustrates `catch` ordering: it needs to be placed inside a method, with `lookup`/`classBytes` defined and `IllegalAccessException` handled in context. The full runnable program is in section 7.

## 4. What Steps Does the JVM Perform When Creating a Hidden Class?

Conceptual flow for `MethodHandles.Lookup.defineHiddenClass`:

```text
byte[] classBytes
       |
       v
Read header + ClassFile structure
       |-- Malformed structure --------> ClassFormatError
       |-- Unsupported version --------> UnsupportedClassVersionError
       v
Verify bytecode (verification)
       |-- Invalid --------------------> VerifyError
       v
Link and define hidden class
       |-- Other linking issues -------> LinkageError / specialized error
       v
MethodHandles.Lookup of hidden class
       |
       v
lookup.lookupClass().isHidden() == true
```

This is a **diagnostic model**, not a guarantee that every JVM must proceed or report errors in this strict order for every file corrupted in multiple places simultaneously. The JVM may detect different anomalies at whichever processing phase conforms to the specification.

A typical invocation:

```java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup hiddenLookup = MethodHandles.lookup()
        .defineHiddenClass(classBytes, false);

Class<?> hiddenClass = hiddenLookup.lookupClass();
```

Two important parameters:

- `classBytes` must be a complete valid class file, not `.java` source code or random text.
- `false` means **do not request class initialization immediately on this call**. It does **not** mean "skip bytecode verification". The class must still be properly defined and linked by the JVM.

`defineHiddenClass` also requires full privilege access on `Lookup` and requires the class to belong to the same runtime package per the API contract. Violating those conditions can produce `IllegalAccessException` or `IllegalArgumentException`; do not misattribute every error from this method to the three errors studied here.

## 5. ClassFormatError: Input Bytes Do Not Represent a Valid Class File

The JVM expects a class file structure per the Java Virtual Machine Specification (JVMS). The beginning of the file has the layout:

```text
offset (byte)    field
0..3             magic = 0xCAFEBABE
4..5             minor_version
6..7             major_version
8..9             constant_pool_count
...              constant_pool, flags, fields, methods, attributes ...
```

These are **big-endian** bytes for multi-byte values. If the first 4 bytes are not `CA FE BA BE`, or other structural parts cannot be interpreted per the JVMS, the JVM can throw `ClassFormatError`.

Example breaking the magic number:

```java
byte[] badMagic = originalClassBytes.clone();
badMagic[0] = 0;
lookup.defineHiddenClass(badMagic, false); // ClassFormatError
```

The call is illustrative only; `originalClassBytes` and `lookup` must exist in runnable code. `clone()` makes a copy so the original valid data is not destroyed.

Practical situations that commonly lead to format errors:

- Accidentally reading a `.java`, JSON, or HTTP response file instead of a `.class` file.
- A `.class` file that was truncated, corrupted during writing, or improperly byte-manipulated.
- A class-file generator/modifier writing an invalid constant pool, entry count, attribute length, or reference index.
- Input data not matching a `ClassFile` structure that the JVM can decode.

**How to fix:** verify the `byte[]` source, magic bytes, and file length; recompile from trusted source; upgrade the bytecode generation tool for the active Java version; avoid manually patching offsets without a spec-compliant class file parser.

## 6. VerifyError: Class File Is Parseable, Yet Bytecode Is Invalid

`VerifyError` typically appears when the **class file structure is valid at the format level**, yet the instructions and data types inside fail to uphold JVM verification rules.

Consider a compiled method with the signature:

```java
static int answer() {
    return 42;
}
```

With bytecode generated by `javac --release 17` in this example, the instruction sequence for `answer()` is:

```text
bipush 42   // opcode 0x10, operand 0x2A
ireturn     // opcode 0xAC: return int
```

If you change **only** the `ireturn` opcode to `areturn` (opcode `0xB0`), the method still declares return type `int`, yet the final instruction attempts to return an object reference. The verifier detects the data-type mismatch and can throw `VerifyError`.

Comparison:

| Valid | Incorrectly modified |
| --- | --- |
| `bipush 42; ireturn` | `bipush 42; areturn` |
| Stack holds `int`, instruction returns `int` | Stack holds `int`, instruction attempts to return reference |
| Verification succeeds | `VerifyError` |

In practice, `VerifyError` is usually a sign of **improperly generated or transformed bytecode**, not an ordinary Java syntax error. With normal Java code compiled by `javac`, the compiler will not let you directly write a method returning a `String` when declared `int`: that error is already blocked at compile time. The problem arises with *bytecode engineering*, instrumentation tools, or non-compliant class file data.

**How to fix:** verify the actual class file, recompile; check the instrumenter/bytecode generator, stack data types, `StackMapTable`, control-flow branches, and method signatures; use a tool compatible with the class-file version. Do not work around it by disabling the bytecode verifier.

## 7. Java 17+ Program Triggering All Three Errors, with Verified Stdout

The following example is a **standalone learning application**. The program compiles a nested class `Template`, reads its bytecode, and then builds **in-memory modified copies** to trigger each error. No libraries outside the JDK are needed, and no valid `.class` file is overwritten.

Create file **`HiddenClassFailureDemo.java`**:

```java
import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandles;

public class HiddenClassFailureDemo {
    static class Template {
        static int answer() {
            return 42;
        }
    }

    static byte[] readTemplateBytes() throws IOException {
        Class<?> type = Template.class;
        String resource = "/" + type.getName().replace('.', '/') + ".class";

        try (InputStream stream = type.getResourceAsStream(resource)) {
            if (stream == null) {
                throw new IOException("Missing " + resource);
            }
            return stream.readAllBytes();
        }
    }

    static void attempt(String label, byte[] bytes)
            throws IllegalAccessException {
        try {
            MethodHandles.lookup().defineHiddenClass(bytes, false);
            System.out.println(label + "=OK");
        } catch (UnsupportedClassVersionError e) {
            System.out.println(label + "=UnsupportedClassVersionError");
        } catch (ClassFormatError e) {
            System.out.println(label + "=ClassFormatError");
        } catch (VerifyError e) {
            System.out.println(label + "=VerifyError");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] original = readTemplateBytes();
        attempt("valid", original);

        // 1) Intentionally corrupt magic (CA FE BA BE) into an invalid magic.
        byte[] badMagic = original.clone();
        badMagic[0] = 0;
        attempt("badMagic", badMagic);

        // 2) Intentionally set major_version = 0x7F7F, too new to support.
        byte[] futureVersion = original.clone();
        futureVersion[6] = (byte) 0x7F;
        futureVersion[7] = (byte) 0x7F;
        attempt("futureVersion", futureVersion);

        // 3) Change bipush 42; ireturn -> bipush 42; areturn.
        // Used only to illustrate specific bytecode emitted by javac.
        byte[] invalidCode = original.clone();
        int matches = 0;

        for (int i = 0; i < invalidCode.length - 2; i++) {
            if ((invalidCode[i] & 0xff) == 0x10
                    && (invalidCode[i + 1] & 0xff) == 0x2A
                    && (invalidCode[i + 2] & 0xff) == 0xAC) {
                invalidCode[i + 2] = (byte) 0xB0;
                matches++;
                i += 2;
            }
        }

        System.out.println("patchMatches=" + matches);
        if (matches != 1) {
            throw new IllegalStateException("Unexpected template bytecode");
        }

        attempt("invalidCode", invalidCode);
    }
}
```

Compile and run with **JDK 17 or newer**; `--release 17` is recommended for the demo so the template bytecode is deterministic:

```bash
javac --release 17 HiddenClassFailureDemo.java
java HiddenClassFailureDemo
```

**Exact stdout**, verified on JDK 24 with the class file compiled using `javac --release 17`:

```text
valid=OK
badMagic=ClassFormatError
futureVersion=UnsupportedClassVersionError
patchMatches=1
invalidCode=VerifyError
```

Meaning of results:

1. **`valid=OK`**: `Template`'s bytecode is valid and was successfully defined as a hidden class.
2. **`badMagic=ClassFormatError`**: the first byte of the header was altered, so the data is no longer a well-formed class file.
3. **`futureVersion=UnsupportedClassVersionError`**: `major_version` was changed to `0x7F7F`, higher than what the JVM supports.
4. **`patchMatches=1`**: the example found exactly one three-byte sequence `10 2A AC` and patched opcode `AC` to `B0`.
5. **`invalidCode=VerifyError`**: the class file still has a parseable structure, yet its bytecode is invalid regarding return value type.

### Note on the Byte-Patching Technique in the Demo

Searching for a three-byte sequence across the entire class file **is solely to keep the runnable example concise**; it relies on the specific bytecode generated by `javac --release 17` for `answer()`. On a different compiler or after changing code, the byte sequence may shift or match in an unintended place. Therefore the program asserts `matches == 1` and aborts if the pattern does not match.

**Do not use this raw byte-scanning approach to manipulate class files in production.** Real tools must properly parse the constant pool, `Code` attribute, method boundaries, and related JVM structures. The demo's goal is only to distinguish the three error types, not to build a bytecode editor.

## 8. Class Version Errors: Major/Minor and Java Runtime

Every `.class` file contains a `major_version.minor_version` number. In the header:

```text
CA FE BA BE  00 00  00 3D ...
| magic   |  minor  major
                       0x003D = 61 (Java 17)
```

`major_version` is two bytes at offset 6–7, `minor_version` is at offset 4–5. Several official class file version milestones:

| Java SE | Class file major |
| --- | ---: |
| Java 15 | 59 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 (released 9/2026) | 71 |

The table follows Java Virtual Machine Specification **Java SE 27**, the latest release at the time of this lesson. A Java 17 runtime supports up to major 61; a Java 24 runtime supports up to major 68; a Java 27 runtime supports up to major 71. The fact that a **JVM can run older class files** does not mean an older JVM can run bytecode just compiled with a newer JDK.

For example, if a hidden-class generation tool outputs a major 65 (Java 21) class file while the application runs on JDK 17 (max 61), `defineHiddenClass` may throw `UnsupportedClassVersionError`. This is a **version incompatibility** error, not proof that the file data has a corrupted magic number or that a method has wrong types.

### 8.1. How Does `--release` Help?

If the source code and APIs used are all Java 17 compatible, compiling with:

```bash
javac --release 17 MyClass.java
```

produces class files targeting Java 17 (major 61), while constraining platform APIs to that version. Manually lowering `major_version` in a byte array **does not** make newer instructions or constant pool entries valid on an older runtime; nor does it solve dependent libraries requiring a newer JDK.

If the runtime genuinely needs new APIs or features, you must **upgrade the JVM running the program** instead of forcing an incompatible `--release`.

### 8.2. Preview Class File Cases

The JVMS also specifies `minor_version = 65535` for class files depending on **preview features of a specific Java release** (for major versions supporting this mechanism). A preview class file is tied to the exact Java version that produced it; you cannot assume enabling `--enable-preview` on a different JDK will run it.

This lesson uses the **official** `defineHiddenClass` API, without needing `--enable-preview`. In production, avoid using preview class files as artifacts meant to run across versions.

## 9. Other Errors That Can Come From `defineHiddenClass`

Not every failure when defining a hidden class is one of the three errors above. Under the current API contract:

| Error/exception | Suggested situation | What to check |
| --- | --- | --- |
| `IllegalAccessException` | `Lookup` lacks *full privilege access* | `Lookup` origin, call scope, access privileges |
| `IllegalArgumentException` | Bytecode represents a class in a different package from lookup's package, or is not a valid class/interface | Class name in class file and active package |
| `IncompatibleClassChangeError` | Invalid superclass/interface relationship during linking | Superclass, superinterfaces, dependencies |
| `ClassCircularityError` | Cyclic dependency while resolving inheritance hierarchy | Inheritance graph |
| Other `LinkageError` | Linking issue outside the specific errors listed | Dependencies and runtime configuration |
| `NullPointerException` | Passing invalid `null` arguments | Validate data and options |

If `initialize=true`, the program may also encounter errors originating from the **class initializer** when the JVM initializes the class. That is not necessarily a bytecode syntax or class-file version error; distinguish the initialization phase from the definition/verification phase.

Additionally, `ClassNotFoundException` from `Class.forName(...)` or `ClassLoader.loadClass(...)` is a **name-based class lookup** issue. Hidden classes inherently cannot be found again by these APIs using a binary name, yet that **does not mean** `ClassFormatError`, `VerifyError`, or `UnsupportedClassVersionError` occurred when defining them.

## 10. Quick Ways to Inspect Class Files and Runtime

When encountering `UnsupportedClassVersionError` or bytecode errors, gather the running JVM version and actual class file data:

```bash
java -version
javac -version
javap -verbose HiddenClassFailureDemo
```

`javap -verbose` displays information such as:

```text
minor version: 0
major version: 61
```

If the demo was compiled with `--release 17`, this is the expected class file version. `javap` can be used on class files written to disk; **a hidden class created in memory does not automatically emit a `.class` file for `javap` to find by name**. With hidden-class generation tools, keep the original `byte[]` or save an analysis artifact in test environments if diagnostics are needed, rather than assuming the hidden class can be looked up by name.

A debugging workflow can follow these steps in order:

1. **Check leading bytes and data source:** is it truly bytes of a real `.class` file, not text or a truncated file?
2. **Check version:** are bytecode `major/minor` within the range supported by the current JVM; are preview features involved?
3. **Check bytecode:** if `VerifyError`, inspect stack types, method descriptors, control flow, and `StackMapTable` in the generator/transformer.
4. **Check lookup conditions:** same runtime package, full privilege access, and required permissions.
5. **Separate definition/initialization stages:** if needed, run with `initialize=false` to isolate initializer errors; do not mistake it for disabling verification.
6. **Test on target runtime:** `java` run in CI and production must use the intended version, not only the developer workstation's JDK.

Do not "fix" issues by disabling the verifier, ignoring `Error`s, or randomly altering version bytes. Those workarounds mask defects and can render the program unsafe or unstable.

## 11. Real-World Scenarios: Distinguishing Causes and Resolutions

### Scenario A: Receiving a Byte Array from a Class Generation Tool

The bytecode generation tool returns empty data or a broken header. `defineHiddenClass` reports `ClassFormatError`. Verify that the generator produced a valid `ClassFile` structure and flushed/completed its write stream. **Do not** try incrementing/decrementing versions to fix a bad magic number.

### Scenario B: Runtime Older Than Build Compiler

The build produces Java 21 (major 65) class files, yet the server runs Java 17 (max 61). The JVM reports `UnsupportedClassVersionError`. Resolution: upgrade the runtime to an appropriate release or rebuild with `--release 17` **if the source and APIs are actually compatible**. Do not manually patch the two major bytes of the class file.

### Scenario C: Bytecode Incorrectly Instrumented

An agent or library transforms instructions such that the operand stack and return type disagree. The file has valid magic and supported version, yet the JVM reports `VerifyError`. Resolution: inspect stack map frames, instruction order, return types, control-flow branches; update the class-file generation/transformation library for JDK compatibility.

### Scenario D: Code Changes Package in Bytecode

A valid class file describes a package different from `Lookup`'s package. `defineHiddenClass` may report `IllegalArgumentException`. Do not treat this as `ClassFormatError` because the fault lies in an **API precondition**, not necessarily the file structure or bytecode verifier.

## 12. Key Misconceptions to Avoid

1. **"All three are `ClassFormatError`."** False: `UnsupportedClassVersionError extends ClassFormatError`, whereas `VerifyError` is a separate branch directly under `LinkageError`.
2. **"If `VerifyError` occurs, the `.class` file must have a wrong magic number."** False: the verifier catches rule violations inside bytecode even when the file structure is valid.
3. **"`UnsupportedClassVersionError` always means the class file is corrupted."** False: the file can be completely valid yet built for a newer JVM.
4. **"`initialize=false` skips verification."** False: this flag only relates to class initialization; it does not make invalid bytecode valid.
5. **"Just changing the major bytes lets new bytecode run on an old JDK."** False: instructions, constant pool, dependencies, and platform APIs may be incompatible.
6. **"`Class.forName` not finding the hidden class means the class has a format error."** False: inability to look up by name is a normal characteristic of hidden classes.
7. **"`catch (ClassFormatError)` followed by `catch (UnsupportedClassVersionError)` is valid."** False: the more specific `catch` must come first; the reverse order causes an unreachable catch error at compile time.
8. **"Disabling the bytecode verifier is how you fix `VerifyError`."** False and bad practice: fix the bytecode generator/transformer to satisfy JVM rules.

## 13. Checklist and Summary

When `Lookup.defineHiddenClass` reports an error, ask yourself:

- Is `byte[]` genuinely a complete `.class` file starting with `CA FE BA BE`?
- Is `major_version.minor_version` supported by the current JVM; are preview features involved?
- If format and version are valid, are JVM instructions, return types, stack, and `StackMapTable` consistent?
- Does `Lookup` have the right privileges and same runtime package as the class file?
- If definition succeeded yet initialization failed, does the problem lie in the static initializer?
- Do error handlers clearly distinguish `UnsupportedClassVersionError`, `ClassFormatError`, `VerifyError`, and other linkage errors?

**Remember:** `ClassFormatError` = malformed `.class` format; `VerifyError` = bytecode violates verification rules; `UnsupportedClassVersionError` = `major/minor` unsupported by the JVM. All three can occur when the JVM reads and defines a hidden class; the fix lies in the **bytecode source, bytecode correctness, or runtime compatibility**, not in hiding the class name.

## Authoritative Documentation Still in Force

- [Oracle JDK 26 — MethodHandles.Lookup.defineHiddenClass](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)): specifies `ClassFormatError`, `UnsupportedClassVersionError`, `VerifyError`, and other conditions. API introduced in Java 15.
- [Oracle JDK 26 — ClassFormatError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassFormatError.html): invalid class file format.
- [Oracle JDK 26 — VerifyError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/VerifyError.html): verifier detected inconsistent bytecode.
- [Oracle JDK 26 — UnsupportedClassVersionError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/UnsupportedClassVersionError.html): major/minor version error; subclass of `ClassFormatError`.
- [Java Virtual Machine Specification, Java SE 27 — §1.2/§1.5](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html): major version ranges and class files using preview features.
- [Java Virtual Machine Specification, Java SE 27 — §4.1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1): `ClassFile` structure and major/minor format.
- [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): official design of hidden classes in Java 15.

This lesson uses APIs still supported in modern Java; Java version tables are based on the Java SE 27 specification (9/2026). The Java 17+ example was compiled and tested on JDK 24.