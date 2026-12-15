# Standardizing Verification Reports with Environment, Configuration, Inputs, Expectations, Results, and Byte or Exception Evidence

## 1. Why Does Verification Need a Reproducible Report?

A single log line saying `PASS` or a screenshot saying "ran successfully" is not enough for someone else to confirm **what was tested**, on which JDK, with what input bytes, and whether the outcome satisfies the **API contract** or merely happened by coincidence.

In Java 18 and modern JDKs, a single application can span multiple boundaries:

- **Text encoding:** JEP 400 makes UTF-8 the standard default charset for Java SE APIs that depend on the default charset, yet it does not automatically convert existing saved files.
- **Simple Web Server:** JEP 408 provides a static file server tool for development and testing; HTTP status, headers, and response bytes must still be verified independently.
- **Javadoc:** JEP 413 enables code snippets inside documentation; extracted code and doc generation steps must both be verified.
- **Reflection and MethodHandle:** JEP 416 changed core reflection's implementation; access-control contracts, lookup modes, and exceptions still require verification on the active JDK.
- **Name resolution:** `InetAddress` and resolvers are affected by network, caching, and environment; an observed IP address should not be recorded as a universal answer.

Though these topics differ, every verification report needs the same structure:

> **Environment → Configuration → Input → Expected → Operation → Actual Result → Evidence → Verdict.**

This lesson belongs to the **Integrated Practice** chapter of module `JAVA_VERSION_JAVA18`. The focus is building a **reliable, re-runnable reporting workflow with sufficient diagnostic detail**, using only practices that remain valid on modern JDKs.

## 2. Distinguishing Testing, Observation, and Evidence

Three concepts are often conflated:

| Element | Meaning | Example |
| --- | --- | --- |
| **Expected** | Outcome required by the API/specification or requirements defined before execution | UTF-8 encoding of `Cà` must be `43 C3 A0` |
| **Actual** | Data the program actually produced in a given run | `HexFormat` prints `43C3A0` |
| **Evidence** | Independent data or logs verifiable afterward to substantiate the observation | Hex bytes, size, SHA-256, HTTP status/headers, exception class, and input |
| **Verdict** | Comparison of actual against expected under explicit criteria | `PASS`, `FAIL`, `SKIP`, `BLOCKED` |

Key principles:

1. **Never write `expected` by copying `actual`** from a run you just executed; that turns the check into self-confirmation.
2. When exact bytes matter, derive reference bytes from an **independent specification** before calling the API.
3. When expecting an exception, record **the failing API, error-triggering configuration, and exception class**; never just write "error occurred".
4. If a test cannot run due to missing environment prerequisites, record `BLOCKED`, never `PASS`.
5. If output differs from expectations even though the code finished without crashing, that is `FAIL`—not "succeeded because no exception was thrown".

### 2.1. Minimum Six-Field Set

A complete test case record contains at least:

| Field | Question Answered |
| --- | --- |
| `environment` | Which JDK/JVM/OS/architecture is running? |
| `configuration` | Which JVM flags, module path, charset, HTTP/locale/clock settings apply? |
| `input` | Which source data, bytes/strings/URLs/class structure were supplied? |
| `expected` | What does the contract require, and per which reference? |
| `actual` | What value, status, bytes, or exception were actually returned? |
| `evidence` | Which artifact lets someone else verify actual results and root cause? |

Also include `verdict`, `caseId`, `timestamp`, `steps`, `artifactVersion`, and `limitations` to support re-runs, cross-JDK comparisons, and CI.

## 3. Environment: Record What Affects Behavior, Not Every Property

A report must contain enough detail to compare two runs, especially when differences arise across JDK 17, JDK 18, and modern JDKs.

### 3.1. Recording Exact JDK and Runtime Details

Useful information:

- JDK feature release and patch version; Java 18 is the **introduction milestone** for these features, not necessarily the JDK currently running.
- Vendor, JVM implementation, and `Runtime.version()`.
- Whether `java` and `javac` come from the same toolchain.
- OS name/version and architecture; whether running inside a container or directly on a host.
- Classpath/module path and dependency versions affecting the test.
- Source revision or hash of the program and fixtures themselves.

Pre-run verification commands:

```shell
java -version
javac -version
```

`java -version` and `javac -version` catch mismatches where one JDK compiles the code while another executes it.

You can emit some of this directly from Java:

```java
import java.nio.charset.Charset;

System.out.println("java.version = "
        + System.getProperty("java.version"));
System.out.println("java.vendor = "
        + System.getProperty("java.vendor"));
System.out.println("java.vm.name = "
        + System.getProperty("java.vm.name"));
System.out.println("runtime.version = "
        + Runtime.version());
System.out.println("os.name = "
        + System.getProperty("os.name"));
System.out.println("os.arch = "
        + System.getProperty("os.arch"));
System.out.println("defaultCharset = "
        + Charset.defaultCharset().name());
```

Use values printed during the **actual run**, never values copied from another machine or reference doc.

### 3.2. Environment Outside the JVM Also Matters

An HTTP test can be affected by proxies, DNS, which port a server binds, or content encoding. An encoding test can be affected by source file and terminal charsets. A Reflection/MethodHandle test can be affected by the module graph.

Record the details that genuinely apply:

| Test Category | Environment Details to Preserve |
| --- | --- |
| UTF-8 / file I/O | Source bytes, contract charset, `Charset.defaultCharset()`, newline/BOM if relevant |
| Console / stdout | Terminal, redirection, stream charset if tested; do not infer from default charset |
| HTTP | URL or loopback port, server build, request method, response headers |
| Javadoc | `javadoc` version, source encoding, doc build command, snippet resources |
| Reflection / JPMS | Module names, module path, `exports`/`opens`, caller module, class loader when relevant |
| MethodHandle | `MethodType`, `Lookup.lookupClass()`, lookup modes, module read/open permissions |
| DNS | Host/query, network/resolver context, cache policy, timestamp; avoid hard-coding non-contract IPs |

Do not dump all environment variables indiscriminately; they often contain tokens, passwords, or personal identifiers.

## 4. Configuration: Record Exactly What Changes Test Behavior

### 4.1. JVM Flags and Charset

For encoding from JDK 18 onward, record JVM startup flags if present, especially:

```shell
java -Dfile.encoding=UTF-8 EvidenceProbe.java
```

Or when investigating legacy data compatibility:

```shell
java -Dfile.encoding=COMPAT EvidenceProbe.java
```

`UTF-8` and `COMPAT` are supported values for `file.encoding` per JEP 400. They govern default charset selection at **startup**; they do not convert saved file bytes. Calling `System.setProperty("file.encoding", "...")` after JVM startup is not a reliable way to change the default charset.

Record all three:

- `Charset.defaultCharset().name()` — actual charset returned by the API.
- `System.getProperty("file.encoding")` — system property for cross-reference.
- `System.getProperty("native.encoding")` — environment encoding info if present; not a switch that changes default charset by itself.

**Do not assume `System.out` and `System.err` always use `Charset.defaultCharset()`.** Standard streams and terminals follow their own contracts, so when checking output bytes, capture **actual bytes** or document explicit stream configuration.

### 4.2. HTTP and Module Configuration

Example configuration report:

```yaml
configuration:
  runtime:
    charsetContract: UTF-8
    fileEncodingStartup: UTF-8
  http:
    method: GET
    url: http://127.0.0.1:8000/hello.txt
    accept: text/plain
    expectedContentType: text/plain
    contentEncoding: none
  modules:
    caller: demo.probe
    target: demo.vault
    targetPackageOpenToCaller: false
```

This is an **example report structure**, not the observed state of the learner's workspace. In real tests, fill it from the recorded command line, module descriptors, and response headers.

`Content-Type`, `Content-Encoding`, and charset are three distinct concepts. If a body is compressed, separate wire bytes from the decompressed representation before comparing content.

## 5. Input: Describe Both Human-Readable Text and Machine-Readable Bytes

### 5.1. Why Saying "Input Is `Cà`" Is Insufficient

The characters `Cà` on screen do not reveal which bytes a file or request actually contained. In UTF-8:

```text
Text:      Cà
UTF-8 hex: 43 C3 A0
Byte count: 3
```

If an older file used another charset, identical visual text can have different bytes. If software misreads it, replacing broken bytes with `U+FFFD` can make the original bytes unrecoverable.

A thorough input record includes:

- Expected text value and specified source charset.
- Hex bytes **when the test involves bytes**.
- Byte length and BOM/line endings if significant.
- Fixture SHA-256 hash for larger or binary files.
- Fixture provenance: which tool created it and how it was verified.
- Data constraints: whether truncated, synthetic, or redacted for sensitive info.

### 5.2. Use an Oracle Independent of the API Under Test

Good example:

```java
byte[] expected = {
        0x43, (byte) 0xC3, (byte) 0xA0
};

byte[] actual = "Cà".getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

boolean passed = java.util.Arrays.equals(expected, actual);
```

`expected` holds bytes derived from UTF-8 rules rather than generated by calling the very `getBytes` method under test.

**Weak** example:

```java
byte[] expected = text.getBytes(StandardCharsets.UTF_8);
byte[] actual = text.getBytes(StandardCharsets.UTF_8);

// Both arrays always match, failing to verify the implementation
// against an independent byte oracle from the UTF-8 specification.
```

Comparing two identical encoding calls checks self-consistency, not correctness against an independent standard.

## 6. Expectations: Base Them on Contracts, Not Guesses

When writing `expected`, distinguish:

| Expectation Type | Example | Proper Basis |
| --- | --- | --- |
| Exact bytes | `Cà` → `43 C3 A0` | Unicode / UTF-8 |
| Valid string | Strict UTF-8 decode `43 C3 A0` → `Cà` | `CharsetDecoder` / UTF-8 |
| Exception | Strict decode `C3 28` → `MalformedInputException` | `CharsetDecoder` + `CodingErrorAction.REPORT` |
| HTTP status | GET existing fixture → `200` | Server / endpoint contract |
| HTTP body | GET body matches source fixture bytes | File server contract |
| Reflection | Private access denied by closed module | `AccessibleObject` / JPMS for specific module graph |
| MethodHandle | `invokeExact` with wrong descriptor → `WrongMethodTypeException` | `MethodHandle` method type contract |
| Javadoc | Snippet output renders right code and markup | `javadoc` / snippet docs and build output |

**Never assume one fixed status across all conditions.** For example, a server may return a different status for an unsupported HTTP method; define expectations for the exact implementation and version under test.

### 6.1. Exception Expectations Must Be Specific

Instead of:

```text
Expected: Java error
```

Write:

```text
Expected: java.nio.charset.MalformedInputException
Operation: UTF-8 CharsetDecoder.decode(ByteBuffer)
Config: onMalformedInput(REPORT)
Input hex: C3 28
```

If an API can throw different exception classes under different conditions, specify which case expects which class. In production tests, avoid `catch (Exception)` treating every exception as PASS.

## 7. Actual Results and Evidence: Save What Is Needed to Re-Verify

### 7.1. Record `observed` Separately from `verdict`

Example:

```text
Case ID: UTF8-ENCODE-001
Expected bytes: 43 C3 A0
Actual bytes:   43 C3 A0
Expected size:  3
Actual size:    3
Verdict: PASS
```

For an invalid-input case:

```text
Case ID: UTF8-STRICT-002
Input bytes:    C3 28
Expected:       java.nio.charset.MalformedInputException
Actual:         java.nio.charset.MalformedInputException
Verdict:        PASS (because this failure is expected)
```

These two blocks are **illustrative report formats**; run the code to obtain actual observations on your machine.

### 7.2. When to Store Hex vs. SHA-256

| Situation | Appropriate Evidence |
| --- | --- |
| Short, non-sensitive bytes | Full hex, length, and charset |
| Small/medium fixture files | Length + relevant hex slice + SHA-256 + fixture version |
| Large or binary files | Length + SHA-256 + diff offset; keep canonical fixture file |
| Payloads with sensitive data | Hash and approved summary metrics; avoid storing raw payload |
| HTTP | Status + key headers + body bytes/hash + redacted URL/route |
| Exceptions | Fully qualified class name, operation, input/config, redacted stack trace |

SHA-256 confirms with very high confidence whether two artifacts share identical bytes. **A hash alone without a canonical reference fixture** is not enough to prove a body meets the contract; you need at least an independently expected hash, length, and fixture-generation rule.

Never include passwords, query-string tokens, cookies, `Authorization` headers, or real customer data in unprotected reports. Hashes of low-entropy data can also leak values via guessing, so never treat hashing as absolute anonymization.

### 7.3. Exception Messages Are Not a Stable Contract

Prefer checking:

1. Fully qualified class name.
2. API throwing the exception.
3. Input data and configuration triggering the error.
4. Cause chain and stack trace **when needed** for diagnosis.

Do not make tests brittle by asserting verbatim `getMessage()` strings across JDK releases. Message wording, stack frames, and embedded paths can vary across JDKs, providers, and environments.

For `MalformedInputException`, you can also record `getInputLength()`. That number is **the malformed input length**, **not the error byte offset**. When an offset is required, use the incremental API `CharsetDecoder.decode(ByteBuffer, CharBuffer, boolean)` and read the buffer position when `CoderResult.isError()` is true.

## 8. Complete Java Program: Generating Verifiable UTF-8 Evidence

The program below creates two independent test cases. It uses APIs available from JDK 18 onward without depending on terminal charset for byte verification: ASCII hex is printed to stdout, and the byte oracle is declared independently.

Create `EvidenceProbe.java`:

```java
import java.nio.ByteBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Arrays;
import java.util.HexFormat;

public final class EvidenceProbe {
    private static final HexFormat HEX =
            HexFormat.of().withUpperCase();

    private static final byte[] EXPECTED_UTF8 = {
            0x43, (byte) 0xC3, (byte) 0xA0
    };

    private static String decodeStrict(byte[] bytes)
            throws java.nio.charset.CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("timestampUtc=" + Instant.now());
        System.out.println("runtimeVersion=" + Runtime.version());
        System.out.println("javaVendor="
                + System.getProperty("java.vendor"));
        System.out.println("osName="
                + System.getProperty("os.name"));
        System.out.println("osArch="
                + System.getProperty("os.arch"));
        System.out.println("defaultCharset="
                + Charset.defaultCharset().name());
        System.out.println("file.encoding="
                + System.getProperty("file.encoding"));
        System.out.println("native.encoding="
                + System.getProperty("native.encoding"));

        // Case 1: byte oracle independent of getBytes().
        byte[] actual = "Cà".getBytes(StandardCharsets.UTF_8);
        String expectedHex = HEX.formatHex(EXPECTED_UTF8);
        String actualHex = HEX.formatHex(actual);

        System.out.println("CASE UTF8-ENCODE-001");
        System.out.println("expectedHex=" + expectedHex);
        System.out.println("actualHex=" + actualHex);
        System.out.println("expectedSize=" + EXPECTED_UTF8.length);
        System.out.println("actualSize=" + actual.length);

        boolean bytesMatch =
                Arrays.equals(EXPECTED_UTF8, actual);
        System.out.println("verdict="
                + (bytesMatch ? "PASS" : "FAIL"));
        require(bytesMatch, "UTF-8 byte mismatch");

        // Case 2: malformed bytes must be rejected.
        byte[] malformed = {
                (byte) 0xC3, (byte) 0x28
        };

        System.out.println("CASE UTF8-STRICT-002");
        System.out.println("inputHex=" + HEX.formatHex(malformed));
        System.out.println("expectedException="
                + MalformedInputException.class.getName());

        try {
            decodeStrict(malformed);
            System.out.println("actualException=NONE");
            System.out.println("verdict=FAIL");
            throw new AssertionError(
                    "Malformed UTF-8 was accepted");
        } catch (MalformedInputException expected) {
            System.out.println("actualException="
                    + expected.getClass().getName());
            System.out.println("malformedInputLength="
                    + expected.getInputLength());
            System.out.println("verdict=PASS");
        }

        System.out.println("OVERALL=PASS");
    }
}
```

Run from the directory containing the file:

```shell
java EvidenceProbe.java
```

Or compile first if your CI pipeline separates compile and run:

```shell
javac -encoding UTF-8 EvidenceProbe.java
java EvidenceProbe
```

Notes:

- Java source-file mode predates JDK 18 and remains supported.
- The source file is saved as **UTF-8**; `javac -encoding UTF-8` keeps compilation of accented characters independent of environment settings.
- `HexFormat` arrived in Java 17 and works in Java 18 and newer JDKs.
- `C3 28` is invalid UTF-8; a strict decoder with `REPORT` throws `MalformedInputException`.
- `malformedInputLength` must not be interpreted as an error offset.
- The run prints several environment fields; share only non-sensitive fields.
- The program requires no Internet access, database, or Simple Web Server to reproduce.

If an error occurs before `OVERALL=PASS` is printed, that is a failed verification and the log must be preserved. Never change `expected` to match `actual` just to turn a build green.

### 8.1. Expected Log Format

Lines independent of JDK version or OS:

```text
CASE UTF8-ENCODE-001
expectedHex=43C3A0
actualHex=43C3A0
expectedSize=3
actualSize=3
verdict=PASS
CASE UTF8-STRICT-002
inputHex=C328
expectedException=java.nio.charset.MalformedInputException
actualException=java.nio.charset.MalformedInputException
verdict=PASS
OVERALL=PASS
```

Lines `runtimeVersion`, `javaVendor`, `osName`, `file.encoding`, and `native.encoding` must be populated with real values. The snippet above is an **expected pattern to compare after running**, not a log captured on a specific machine.

### 8.2. Why Is the Second Test `PASS` When an Exception Occurs?

For malformed input, the application is required to **reject invalid bytes**. `MalformedInputException` is the correct behavior under strict decoding. Therefore:

- Expected exception thrown → PASS.
- No exception thrown → FAIL.
- Unrelated exception thrown → FAIL or BLOCKED depending on cause, **never automatically PASS**.

This evaluation pattern also applies to Reflection and MethodHandle: an exception can be the expected outcome when access is denied.

## 9. When You Need Error Byte-Offset Evidence

`CharsetDecoder.decode(ByteBuffer)` conveniently detects errors, yet `MalformedInputException.getInputLength()` does not give the byte offset. When you need the exact position in input, use incremental decoding.

Example with bytes `41 42 C3 28`:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CoderResult;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

byte[] inputBytes = {
        0x41, 0x42, (byte) 0xC3, 0x28
};

ByteBuffer input = ByteBuffer.wrap(inputBytes);
CharBuffer output = CharBuffer.allocate(inputBytes.length);

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

CoderResult result = decoder.decode(input, output, true);

if (result.isError()) {
    System.out.println("errorByteOffset=" + input.position());
    System.out.println("malformedByteCount=" + result.length());
}
```

With the bytes above, the 0-based offset starts at `2`. This is useful for cross-referencing a file hexdump.

For streams split across multiple buffers, preserve unconsumed bytes across decode calls and compute the **absolute offset** from the total bytes previously consumed. Never take `input.position()` of a single chunk as the offset from the start of the file.

## 10. Unified Markdown Report Template for Teams and CI

The template below can be copied for each verification run. Bracketed placeholders **must be replaced with real data**; never leave them unfilled in a submitted report.

```markdown
# Verification Report: [topic / case ID]

## A. Run Metadata
- Run ID: [unique identifier]
- Timestamp UTC: [ISO-8601]
- Executor / CI job: [appropriate ID, no secrets]
- Source revision: [commit or artifact version]
- Objective: [API contract to verify]

## B. Environment
- JDK/JVM: [actual java -version]
- Java vendor: [...]
- OS/architecture: [...]
- Build tools/dependencies: [...]
- Runtime location: [local/container/CI; no sensitive paths]

## C. Configuration
- JVM startup flags: [...]
- Default charset: [...]
- File/protocol charset: [...]
- Module path / opens / reads: [...]
- HTTP/terminal settings if any: [...]

## D. Input and Steps
- Input source: [...]
- Input string/shape: [...]
- Input byte count: [...]
- Input hex or fixture hash: [...]
- Steps/commands: [...]

## E. Expected
- Expected result: [...]
- Expected byte hex or exception class: [...]
- Basis: [URL/spec/API version]
- Acceptance criterion: [...]

## F. Actual Result
- Actual value/status: [...]
- Actual byte count / hex / hash: [...]
- Actual exception and cause chain if any: [...]
- Exit code: [...]

## G. Evidence
- Referenced log/artifact: [...]
- Byte offset or HTTP headers if relevant: [...]
- Applied redaction: [...]
- Limitations / unverified aspects: [...]

## H. Verdict
- Verdict: [PASS / FAIL / SKIP / BLOCKED]
- Expected vs actual: [...]
- Reproduction steps: [...]
- Follow-up if FAIL: [...]
```

The final report should attach test artifacts or real logs in an internal repository per project policy. You do not need to paste huge stack traces into the summary if an attached log file contains full evidence.

### 10.1. Tabular Record for Multiple Test Cases

| Case ID | Input | Expected | Observed | Evidence | Verdict |
| --- | --- | --- | --- | --- | --- |
| `UTF8-ENCODE-001` | `Cà` | `43C3A0` | From real run | Hex/size | Not run |
| `UTF8-STRICT-002` | `C328` | `MalformedInputException` | From real run | Exception class/input | Not run |
| `HTTP-FILE-003` | GET fixture | Status/body match fixture | From real run | Status/header/body hash | Not run |
| `REFLECT-ACCESS-004` | Private member across closed module | Access denied | From real run | Module graph/exception | Not run |
| `MH-LOOKUP-005` | Unprivileged lookup | `IllegalAccessException` | From real run | Lookup modes/opens/reads | Not run |

In the table above, `Not run` is the template's initial state, **not a completed verification result**. Once executed, replace it with `PASS`/`FAIL`, or `SKIP`/`BLOCKED` with a reason.

## 11. Extending Reports for HTTP: Status, Headers, and Bytes Together

When an exercise uses `jwebserver` or `SimpleFileServer`, opening a page in a browser is not enough. Use Java `HttpClient` to capture response bytes:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.HexFormat;

HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("http://127.0.0.1:8000/hello.txt"))
        .GET()
        .build();

HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

byte[] bytes = response.body();

System.out.println("status=" + response.statusCode());
System.out.println("contentType=" + response.headers()
        .firstValue("Content-Type").orElse("<absent>"));
System.out.println("contentEncoding=" + response.headers()
        .firstValue("Content-Encoding").orElse("<absent>"));
System.out.println("bodyBytes=" + bytes.length);
System.out.println("bodyHex=" + HexFormat.of()
        .withUpperCase()
        .formatHex(bytes, 0, Math.min(bytes.length, 32)));
```

This snippet is **code meant for a Java program with proper imports and entrypoint**, and does not start a server itself. Learners must prepare the fixture file, start the server, and record the actual configuration.

### 11.1. Sample Expectations for HTTP

When a server serves static files on loopback, you can define:

- GET to an existing fixture file → expect `200` per server contract.
- `Content-Type` → expected media type; do not assume `charset=UTF-8` is present by default.
- Body bytes → compare directly with `Files.readAllBytes(fixture)` or an independent hash.
- `Content-Length` → if present, verify against byte length per HTTP semantics.
- HTTP HEAD → no response body; useful for inspecting metadata.
- Missing file → expected status per server/route contract; state explicitly.

If a response carries `Content-Encoding: gzip`, do not compare compressed bytes directly against UTF-8 text. First clarify whether the test checks **wire bytes** or the **decoded representation**, then apply proper content-decoding before comparing.

`BodyHandlers.ofByteArray()` preserves the body as raw bytes for comparison. `BodyHandlers.ofString()` in Java's HTTP Client interprets charset from `Content-Type` with a fallback; therefore, never substitute decoded strings for raw-byte evidence in byte-level tests.

## 12. Extending for Reflection and `MethodHandle`: Reporting the Right Exception Type

For access-control verification, describe **the complete module graph and member**. A contextless exception is hard to reproduce.

### 12.1. Reflection `setAccessible(true)`

The report should record:

```text
Case ID: REFLECT-ACCESS-004
JDK: [actual version]
Caller module: demo.inspector
Target module: demo.domain
Target package: demo.domain.internal
Target member: private field id
Caller reads target: true / false (observed)
Target package opens to caller: true / false (observed)
Operation: Field.setAccessible(true)
Expected: java.lang.reflect.InaccessibleObjectException
Actual: [exception class from run]
Verdict: [PASS/FAIL/BLOCKED]
```

Never cite a successful `getDeclaredField` as proof that reading a `private` field is permitted. If the target module does not open the package to the caller, `setAccessible(true)` can throw `InaccessibleObjectException`.

`trySetAccessible()` is a distinct test: when access cannot be enabled, it returns `false`; do not substitute `setAccessible(true)`'s exception class as the expected outcome for `trySetAccessible`.

### 12.2. `MethodHandle` `privateLookupIn`

The report should also capture the caller lookup's privileges:

```text
Case ID: MH-LOOKUP-005
Caller Lookup.lookupClass: [...]
Caller Lookup.hasFullPrivilegeAccess: [...]
Caller Lookup.lookupModes: [...]
Caller module reads target: [...]
Target module opens package to caller: [...]
Operation: MethodHandles.privateLookupIn(target, caller)
Expected: java.lang.IllegalAccessException
Actual: [exception class from run]
Verdict: [PASS/FAIL/BLOCKED]
```

For cross-module `privateLookupIn`, the caller lookup must hold `PRIVATE` and `MODULE` modes; the caller module must read the target module; and the target module must open the package to the caller. When access is missing, `IllegalAccessException` is the documented exception.

**Do not collapse both access checks into one shared expected exception.** `setAccessible(true)` and `privateLookupIn` have different failure contracts.

### 12.3. Exceptions During `MethodHandle` Invocation

When a test involves `invokeExact`, record the handle's `MethodType` and **the method type demanded by the call site**. `WrongMethodTypeException` occurs when those two types mismatch.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.WrongMethodTypeException;

MethodHandle identity = MethodHandles.identity(int.class);

try {
    // Handle type: (int)int; call site demands (int)long.
    long value = (long) identity.invokeExact(7);
    throw new AssertionError("Expected WrongMethodTypeException");
} catch (WrongMethodTypeException expected) {
    System.out.println(expected.getClass().getName());
}
```

The snippet shows an **expected exception** as a passing outcome. You do not need to assert verbatim message text of `WrongMethodTypeException`; record the class, method type, and invocation line.

## 13. Extending for Javadoc and Resolvers: When Bytes Are Not Primary Evidence

Not every test centers on bytes or exceptions. The report structure stays the same, while evidence matches the contract.

### 13.1. Javadoc `@snippet`

When verifying JEP 413 on modern JDKs:

- **Environment:** `javadoc -version`, active JDK, and build settings.
- **Configuration:** source encoding, source path, snippet-files root, doclint flags if used.
- **Input:** Javadoc comments and designated snippet code.
- **Expected:** documentation builds cleanly; code and regions/highlights follow markup.
- **Actual:** `javadoc` exit code and HTML output.
- **Evidence:** build logs, resulting HTML excerpt, and rendered screenshots when visual checks are needed.

Never rely solely on a nice-looking screenshot: if the build failed or a code block dropped lines, command logs and outputs are needed to find the root cause.

### 13.2. `InetAddress` and Resolvers

When verifying name resolution:

- Never hard-code a public Internet domain's IP as a permanent expected value.
- Record hostname/query, API called, cache/resolver context, IPv4/IPv6, and timestamp.
- For deterministic tests, use a mock resolver or internal fixture with a defined contract.
- If the environment lacks required DNS/network access, mark `BLOCKED` or `SKIP` with a reason—never treat an accidental network failure as PASS.
- When testing `UnknownHostException`, control the unresolvable hostname via a test fixture or contract rather than relying on a fluctuating public DNS entry.

In integrated reports, never force every case into `byteHex`. Use **the strongest reproducible evidence available**: bytes, exceptions, status/headers, API output, build logs, or assertion-backed test outcomes.

## 14. PASS/FAIL Criteria and Handling Non-Deterministic Data

### 14.1. Recommended Status Table

| Status | When to Use | Required Details |
| --- | --- | --- |
| `PASS` | Actual satisfies predefined acceptance criteria | Evidence and environment |
| `FAIL` | Ran, yet actual violated expectations | Expected, actual, logs, reproduction steps |
| `SKIP` | Intentionally skipped under a defined rule | Skip condition and reason |
| `BLOCKED` | Cannot run due to missing dependency or environment | Blocker, impact, how to unblock |

Never count `SKIP` or `BLOCKED` as PASS in summaries. If a CI system follows a different policy, disclose that policy explicitly in the report.

### 14.2. Never Hide Non-Determinism

When tests involve schedulers, DNS caches, HTTP servers, wall-clock time, or machine load, outcomes may vary. A thorough report records:

- Run count and result distribution.
- Environmental context across runs.
- Uncontrolled parameters.
- Which checks need re-running.
- Whether timeouts/retries exist and whether retries alter the pass criteria.

Never cherry-pick one passing run and delete failing runs. If instability exists, label it **flaky** and preserve the evidence.

### 14.3. Clean Results Do Not Prove Full Coverage

A report showing 100% PASS on one OS, one JDK, and one source charset does not prove compatibility across all environments. Scope conclusions strictly to **the tested matrix of conditions**.

## 15. Report Quality Control Checklist

Before sending a report for review or storing it as CI evidence:

- [ ] Are `caseId` and a concrete timestamp present?
- [ ] Do JDK/JVM vendor, version, and OS/architecture come from this exact run?
- [ ] Are launcher flags, module settings, charsets, and protocols affecting the test recorded?
- [ ] Does the input have clear provenance and bytes/hashes where needed?
- [ ] Was `expected` defined **before execution** from an authoritative source?
- [ ] Is `actual` captured independently rather than copied from `expected`?
- [ ] Is the byte oracle independent of the API under test?
- [ ] For malformed input, is the exact exception class verified instead of catching `Exception`?
- [ ] When offset is needed, is byte offset distinguished from malformed input length?
- [ ] For HTTP, are status, headers, and body bytes included as required?
- [ ] For Reflection/MethodHandle, are caller/target modules, `opens`/`reads`, and member/method types recorded?
- [ ] For Javadoc, are build logs and output artifacts included?
- [ ] Have secrets in commands, URLs, logs, and stack traces been redacted?
- [ ] Do `SKIP`/`BLOCKED` cases state reasons and remain excluded from PASS counts?
- [ ] Does the report include reproduction commands, artifact revision, and conclusion limits?
- [ ] Can environment errors be distinguished from API contract failures?

## 16. Self-Check Exercises

**Exercise 1.** Why is a single `PASS` log line insufficient to verify default UTF-8 behavior on a JVM?

*Answer:* It lacks JDK/version, startup flags, input bytes, and acceptance criteria. `PASS` does not show which conditions were tested or how to reproduce the run.

**Exercise 2.** Testing UTF-8 encoding of `Cà`: where should `expected` come from?

*Answer:* From an independent UTF-8 byte oracle (`43 C3 A0`). Only afterward call `getBytes(StandardCharsets.UTF_8)` to obtain `actual` and compare.

**Exercise 3.** Decoding `C3 28` with a `REPORT` decoder throws `MalformedInputException`. What is the verdict?

*Answer:* PASS if the acceptance criteria required rejecting malformed UTF-8, the exception class matches, and inputs/config are properly logged.

**Exercise 4.** Does `MalformedInputException.getInputLength() == 1` mean the bad byte is at offset 1?

*Answer:* No. That is the length of the malformed byte sequence, not the offset from the start of input. Use `CoderResult`/`ByteBuffer.position()` when an offset is needed.

**Exercise 5.** An HTTP GET returns `200`, yet the body bytes differ from the source fixture. Can this be marked PASS?

*Answer:* No. When the contract requires bytes matching the fixture, record FAIL along with hex/hash and relevant headers; `200` only confirms the status.

**Exercise 6.** `setAccessible(true)` fails with `InaccessibleObjectException`, while `privateLookupIn` fails with `IllegalAccessException`. Can both cases share the same expected exception?

*Answer:* No. Verify the exact exception class defined by each API and its module/lookup preconditions.

**Exercise 7.** Why should `Authorization` headers and raw user data be excluded from HTTP error reports?

*Answer:* They can contain tokens, cookies, or personal data; retain only necessary evidence, apply redaction, and enforce secure storage.

**Exercise 8.** A DNS resolver test expects a fixed IP for a public domain and starts failing months later. What is the problem?

*Answer:* Expectations were coupled to an unstable external system. Use a controlled fixture/resolver or criteria that do not depend on a mutable public IP.

**Exercise 9.** Why must reports distinguish `SKIP` from `BLOCKED`?

*Answer:* `SKIP` is an intentional omission under defined rules, whereas `BLOCKED` means execution could not proceed due to missing dependencies or environment issues. Neither equals `PASS`, and each requires its own reason.

**Exercise 10.** A test has result logs, yet nobody knows which version of the source code ran. Which field is missing?

*Answer:* Source revision / build artifact ID is missing. Without knowing which code and fixtures ran, others cannot reproduce or compare results.

## 17. Takeaways

A trustworthy verification report needs not only a pass/fail outcome, but **environment, configuration, inputs, expectations, actual results, and evidence**. Including `caseId`, timestamp, source revision, reproduction steps, verdict, and scope limitations makes reviews and CI runs clear and re-runnable.

- For **encoding**, use byte hex/hashes and a `REPORT` decoder, verifying the exception class on invalid bytes.
- For **HTTP**, record status/headers and compare real bytes rather than relying on a browser.
- For **Reflection/MethodHandle**, record the module graph, lookup privileges, and exact exception types.
- For **Javadoc** or **resolvers**, use build logs or controlled fixtures rather than forcing mismatched evidence types.

Integrated practice with lasting value on modern JDKs means **deriving expectations from contracts, gathering evidence from real runs, and reporting enough detail for anyone to refute or reproduce the conclusion**.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [OpenJDK — JEP 408: Simple Web Server](https://openjdk.org/jeps/408).
- [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Oracle Java SE 26 — CharsetDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [Oracle Java SE 26 — MalformedInputException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/MalformedInputException.html).
- [Oracle Java SE 26 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Oracle Java SE 26 — AccessibleObject](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Oracle Java SE 26 — MethodHandles](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html).
- [Oracle Java SE 26 — HexFormat](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/HexFormat.html).
