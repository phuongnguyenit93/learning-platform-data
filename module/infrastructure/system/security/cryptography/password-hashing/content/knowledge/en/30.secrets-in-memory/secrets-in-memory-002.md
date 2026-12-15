# Immutable Strings: Why Can Secrets Remain in RAM After Use?

**Chapter:** Secrets and Memory  
**Topic:** Immutable Strings  
**Module scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from two-way encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, work factors, hash upgrades, and protecting the login flow.

## Learning objectives

After this lesson, learners can:

1. Explain what an **immutable string** is in Java, C#, Python, JavaScript, and Go, without overgeneralizing to every type named `String` in every language.
2. Distinguish **clearing a variable reference**, **letting the garbage collector reclaim memory**, and **actually overwriting memory**; understand why these three operations are not equivalent.
3. Identify secret copies that may appear during HTTP decoding, Unicode normalization, string concatenation, logging, serialization, UTF-8 encoding, or calling a password KDF.
4. Evaluate the benefits and limits of **char[]**, **byte[]**, **bytearray**, **Buffer**, **Span<byte>**, and zeroization APIs.
5. Design a processing path for passwords/peppers/tokens in RAM with the **shortest practical lifetime**, without logging or persisting cleartext.
6. Understand layers for mitigating risks from crash dumps, swap, heap inspection, APM, tracing, queues, and sensitive data in exceptions.
7. Practice through Java, Python, and Node.js examples; build checklists and security test matrices for login, password change, and recovery flows.

## 1. Scenario: passwords are already hashed, so why worry about RAM?

An application receives a login request:

~~~text
POST /login
  username = alice@example.test
  password = [user-entered secret]

Server:
  read request
  → identify account
  → fetch Argon2id verifier + salt + parameters
  → verify password
  → return success or failure
~~~

If passwords are stored in the DB using **Argon2id** with a unique salt and an appropriate work factor, the server already has an important layer against **offline password guessing from leaked DB data**.

However, during request processing, the server still has to **receive the password in a form usable for verification**. Depending on the language and libraries, the secret can exist in forms such as:

- A string holding the password created by the HTTP framework.
- A UTF-8 byte array used when calling the KDF.
- Another string after Unicode normalization.
- Temporary copies from serialization or middleware.
- Internal buffers of a native cryptography library.
- Data accidentally sent into logs, traces, error reports, or heap dumps.

**Secure hashing at rest does not automatically erase all password copies from memory.** A system must simultaneously protect password verifiers on disk and secrets transiting through RAM.

### Important distinctions

| Scenario | Data at risk | Primary defense |
| --- | --- | --- |
| Adversary has a copy of database hashes | Salt, encoded verifier, metadata | Password KDF, unique salt, proper cost, DB protection |
| Adversary reads RAM during verification | Password candidate, pepper, token, intermediate buffers | Reduce lifetime, limit copies, process/host permissions |
| Crash dump or heap dump exposed | RAM contents at snapshot time | Dump policies, ACLs, encryption/short retention, scrub where controllable |
| APM/request logging captures bodies | Plaintext password in long-lived logs | Telemetry redaction/allowlisting, do not capture request bodies |
| Secret manager or KMS compromised | Pepper/HMAC key, service tokens | Least privilege, isolation, rotation, and auditing |

Reducing lifetime in RAM is **attack surface reduction**, not an absolute guarantee that every trace of the secret has vanished.

## 2. What does immutable string mean?

An **immutable** object does not allow modifying the contents of that object itself after creation through normal APIs. When a developer performs a “modification” such as appending text or replacing characters, the runtime typically creates a **new string value** or maintains an equivalent internal representation.

Conceptual example:

~~~python
password = "example-secret"
password = "masked"   # Reassign variable to a different string.
~~~

After the second line, the variable name **password** points to a different value. But this **does not say the bytes of the old string were overwritten**. The old string may:

- Still be referenced elsewhere.
- Remain in memory until the garbage collector processes it.
- Be interned, cached, or shared by the runtime.
- Have been copied to another memory region during encoding/concatenation.
- Appear in a RAM snapshot taken earlier.

Therefore:

> **Reassigning a variable, setting a variable to null, or invoking the garbage collector is not a guaranteed secret-erasure operation.**

### Different languages behave differently

| Language/type | Immutable via normal API? | Key nuance |
| --- | --- | --- |
| **Java String** | Yes | String contents are not mutated in place; Strings can persist/be copied on the heap |
| **C# string** | Yes | Cannot proactively zero contents with a regular assignment |
| **Python str** | Yes | `str` is immutable; encoding to bytes usually allocates separate data |
| **JavaScript string** | Yes | JS engines may manage strings with multiple internal representations; no API wipes string contents |
| **Go string** | Yes | String byte sequences are immutable; converting to `[]byte` may create a copy |
| **Rust String** | **Not** in the same sense | Rust `String` is an owned, mutable UTF-8 buffer, though reallocations/copies and compiler optimizations still need attention |

**You should not claim “every `String` in every language is immutable.”** This lesson's title refers to the group of immutable types commonly seen in web/backend application runtimes; Rust `String` specifically must be evaluated by its ownership semantics and zeroization libraries.

## 3. How do reassignment, garbage collection, and zeroization differ?

Suppose a password has just been used for verification:

~~~text
RAM (illustrative):
  Region A: string "correct horse ..." (immutable String)
  Region B: UTF-8 bytes used for Argon2id
  Region C: temporary buffer of native library

password = null
  -> drops only one application reference
  -> does not necessarily change Region A, B, or C

GC runs
  -> runtime may reclaim Region A once unreferenced
  -> does not guarantee every byte in memory is overwritten immediately
  -> still does not handle Region B/C if they have different lifecycles

wipe bytearray B
  -> attempts to overwrite exactly Region B owned by the application
  -> does not guarantee A/C or other copies were erased
~~~

### Three concepts

**Reassignment / dropping references:** the variable no longer holds the old address/value. This is a logical management action, not data sanitization.

**Garbage collection (GC):** the runtime decides when unreferenced memory is reclaimed for reuse. GC timing and residual byte contents may not be guaranteed; GC can also move/copy objects.

**Zeroization / scrubbing:** actively writing a neutral value (typically 0) over a controlled memory region. This is a risk-reduction technique, effective only within the **scope of the specific buffer** and still dependent on whether the compiler/runtime preserves the overwrite.

Thus, saying “the `password` variable was deleted from memory” is too strong a claim if the code only reassigned it or invoked GC.

## 4. Why are immutable strings especially disadvantageous for holding secrets?

Immutable strings bring many programming benefits: ease of use, fewer state-mutation bugs, safe use in collections or caching. For sensitive data, however, immutable strings have limitations:

1. No general, supported, guaranteed API to **overwrite contents in place** with zeros.
2. String addition/concatenation can create **new strings**, while the old string lingers for a while.
3. Unicode normalization, encoding/decoding, formatting, and slicing can create **additional representations** of the same secret.
4. Some runtimes feature **interning** or string sharing; secrets written as string literals can even enter the binary/constant pool.
5. Frameworks may keep request DTOs, contexts, closures, or exceptions containing strings past the end of the handler.
6. The garbage collector is not a real-time secure erasure tool.
7. You cannot infer from a single heap dump “not showing the password” that it is absent at all times.

### Java example

~~~java
String password = new String(suppliedChars);
String extra = password + "!";

// password and extra are logically distinct Strings.
// password = null does not erase the contents of either.
password = null;
extra = null;
~~~

This is only an **example to understand the problem**, not a recommendation to build a `String` from a real password. In production, avoid putting passwords into `String` unnecessarily whenever APIs accepting clearable buffers can be used.

### Python example

~~~python
secret = "not-a-real-password"
other = secret + "-suffix"

secret = None
other = None

# There is no basis to claim all prior bytes were zeroed.
~~~

If zeroing is intended, choose **appropriate data types and APIs from intake onward**, while still auditing copies in the HTTP parser and libraries.

## 5. Where do copies arise in a login flow?

Follow the data rather than looking only at the final variable:

~~~mermaid
flowchart TD
    A["Browser/mobile: password input"] --> B["TLS termination/proxy"]
    B --> C["HTTP body buffer"]
    C --> D["Framework parser / request DTO"]
    D --> E["String password"]
    E --> F["Unicode normalization if profile specifies"]
    F --> G["UTF-8 bytes"]
    G --> H["Password KDF verify"]
    H --> I["Match/mismatch result"]
    D -. "Risk" .-> J["Debug log / tracing / APM"]
    E -. "Risk" .-> K["Exception / string interpolation"]
    F -. "Copy" .-> L["Temporary text object"]
    G -. "Copy" .-> M["Native KDF buffer"]
~~~

A wipe command at step G cannot erase everywhere else. Copies can originate from:

| Origin | Example | Defensive direction |
| --- | --- | --- |
| Proxy/load balancer | Debug raw request dump | Do not enable body capture on auth routes |
| HTTP framework | JSON field deserialized into `String` | Minimize lifecycle; do not store DTO long-term |
| Middleware | Logging request body or exceptions | Redact/allowlist; do not rely on auto-masking every field |
| Unicode normalization | NFC allocates a new string | Perform consistently once, cut redundant transforms |
| Encoding | `String.encode` / `getBytes` | Control returned buffer and release timing |
| Application logic | Concatenating password into messages | Never interpolate passwords into log/SQL/error strings |
| Password KDF | Copy to native stack/heap | Use trusted libraries, review memory-clearing claims |
| Telemetry/APM | Trace attributes containing headers/body | Block at collection source, filter secrets |
| Queue/cache | Retry job storing raw password | Never put passwords into queues or caches |
| Crash dump/heap dump | Snapshot of process memory | Protect/minimize dump retention and access permissions |

What matters is **data flow**. You cannot protect a password merely by switching one variable from `String` to `byte[]` if three upstream middlewares still retain plaintext across multiple request objects.

## 6. Should you use `char[]`, `byte[]`, or `Buffer` instead of `String`?

In some languages, you can choose **mutable** memory where buffer contents can be altered after use.

| Type | Advantages | Limitations |
| --- | --- | --- |
| Java `char[]` | Can be zero-filled; supported by many password input APIs | KDF libraries may allocate `String`/`byte[]`; `char` is a UTF-16 code unit |
| Java `byte[]` | Holds KDF input bytes, overwritable | JVM/GC/JNI may copy; no guarantee across all copies |
| Python `bytearray` | Bytes mutable in place; fits some bytes-like APIs | If sourced from immutable `str`, the `str` still exists |
| Node.js `Buffer` | Can be zero-filled after use | Original JS string and native copies still remain |
| C# `byte[]` / `Span<byte>` | Clearable via appropriate APIs | Does not erase other strings/copies; subject to managed/native boundaries |
| Go `[]byte` | Elements can be overwritten | Converting from `string` usually does not erase the original `string` |
| Rust `Vec<u8>` + zeroization library | Explicit buffer management with zeroization support | No guarantee against prior copies, snapshots, or out-of-scope optimizer/runtime effects |

**A mutable buffer is a risk-reduction tool, not a promise that “secrets are guaranteed to vanish from RAM.”** You must examine the entire data path from request ingestion and how libraries handle inputs.

### Design principles

1. Avoid passing passwords through unnecessary intermediate objects.
2. Prefer reputable KDF APIs that accept suitable types without string concatenation or serialization.
3. When using mutable buffers, clear them **in `finally`/`defer`/`dispose`** or equivalent lifecycle constructs.
4. Do not use zeroization as a substitute for rate limiting, MFA, memory isolation, or preventing leaks in logs/dumps.
5. Do not expect clearing a buffer to suffice if the original `String` persists in a request DTO or native copy.

## 7. Java example: receiving `char[]` and clearing the copy you control

Java `String` is immutable. Java `Console` provides `readPassword` to read a password into a **`char[]`**, avoiding forcing the application to create a new `String` right at terminal input.

~~~java
import java.io.Console;
import java.util.Arrays;

public class PasswordInputExample {
    public static void main(String[] args) {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException("Requires a real console");
        }

        char[] passwordChars = console.readPassword("Password: ");
        if (passwordChars == null) {
            return;
        }

        try {
            // Example: pass passwordChars to a verify API supporting char[].
            // Do not convert to new String(passwordChars) just for convenient logging.
            // passwordKdf.verify(passwordChars, storedVerifier);
            System.out.println("Password received for a protected operation");
        } finally {
            Arrays.fill(passwordChars, '\0');
        }
    }
}
~~~

### What must be understood accurately?

- **`readPassword`** does not echo the password like standard terminal input.
- **`Arrays.fill`** acts on the exact `char[]` array managed by the example.
- It **does not prove** there are no copies in the JVM/console/native layer.
- This snippet **does not verify a password itself**; the `passwordKdf.verify` line is only a placeholder illustrating how data is passed.
- In a web server, the framework has often already decoded form/JSON into a `String` **before** application code receives the variable. You cannot blindly copy the terminal pattern and conclude a web server has avoided `String`.

### A note on `char` and Unicode

A Java `char` is a **UTF-16 code unit**, not an arbitrary Unicode code point. Characters outside the BMP such as emoji may use a **surrogate pair** of two `char`s.

If an application normalizes Unicode before the KDF, converting `char[]` to `String` may allocate a new immutable `String`. In that case, weigh the tradeoffs of profile selection, how the encoder processes input, and minimizing program-created copies.

**Do not change Unicode normalization just to avoid a temporary `String`** if doing so alters accepted passwords. Verifier compatibility remains a critical security requirement.

## 8. Python example: `str`, `bytes`, and `bytearray`

Python has immutable **`str`** and immutable **`bytes`**. **`bytearray`** allows mutating individual bytes.

~~~python
import hashlib
import hmac
from secrets import token_bytes

# Synthetic fixture only; never taken from real users.
password_text = "demo-passphrase-do-not-use"
password_bytes = password_text.encode("utf-8")

# bytes does not support in-place byte modification.
mutable_copy = bytearray(password_bytes)

try:
    salt = token_bytes(16)
    derived_key = hashlib.scrypt(
        mutable_copy,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    # Illustrative only; in real verify, expected must come from
    # the stored password verifier, with its scheme/salt/parameters.
    expected = derived_key
    matched = hmac.compare_digest(derived_key, expected)
    assert matched
finally:
    # Clear the mutable_copy buffer owned by the application.
    for i in range(len(mutable_copy)):
        mutable_copy[i] = 0

# password_text and password_bytes are immutable and may still
# persist in RAM; clearing mutable_copy does NOT erase them.
~~~

**Do not use the code above as a production authentication function.** The demo sets `expected` equal to `derived_key` to show the technical mechanics without verifying any real secret; in a real application, `expected` must come from a record with validated format/metadata, and password input must follow a consistent profile.

### How to reduce copies in Python?

You can avoid creating an unnecessary intermediate `bytes` object by constructing a `bytearray` directly from text:

~~~python
password_text = "demo-passphrase-only"
buf = bytearray(password_text, "utf-8")
try:
    # Pass buf to an API accepting bytes-like objects, per library.
    pass
finally:
    for i in range(len(buf)):
        buf[i] = 0
~~~

However, **`password_text` is still an immutable `str`**. If the source is `getpass.getpass` or a JSON request parser, the source string has already been created before the `bytearray` exists.

In high-level Python, there is no universal API guaranteed to zero every copy of a `str`; do not make that claim. If strict memory control is required, evaluate specialized architectures/languages/libraries and execution environments.

### Why not rely on calling `del` and `gc.collect`?

~~~python
password_text = "secret-example"
password_text = None

# gc.collect() is not a secure memory wipe.
~~~

`del` or assigning `None` mainly removes references. Memory may remain or be reused whenever the runtime chooses, with no guarantee that bytes are immediately overwritten.

## 9. Node.js example: `Buffer` can be filled, original strings cannot

In Node.js, JavaScript strings are immutable, whereas `Buffer` allows mutating bytes.

~~~javascript
// Illustrative example, not a complete login handler.
async function verifyWithMutableBuffer(passwordText, storedVerifier, verifyKdf) {
  // passwordText is a JavaScript string created by the calling layer.
  const inputBuffer = Buffer.from(passwordText, "utf8");

  try {
    // verifyKdf is a real KDF library API, securely configured.
    // Never use direct plaintext comparison.
    return await verifyKdf(inputBuffer, storedVerifier);
  } finally {
    // Overwrites only the byte region of the current inputBuffer.
    inputBuffer.fill(0);
  }
}
~~~

**Limitations:**

- `Buffer.fill(0)` does not erase the JavaScript string `passwordText`.
- `verifyKdf` may already have copied the data into a native layer or another buffer.
- If `passwordText` contents were written to logs/traces, `Buffer.fill` does not affect that data.
- Never write `Buffer.from("real-password")` in source code: string literals can reside in code/bundles and live a long time.
- Check whether the library API genuinely accepts `Buffer`; do not add a `Buffer` → `String` conversion unnecessarily.

**Never roll your own password hashing with a plain SHA-256** just to avoid `String`. Use a reputable Argon2id/scrypt/bcrypt/PBKDF2 library with an approved salt and cost.

## 10. Some differences in .NET, Go, and Rust

### .NET

C# `string` is immutable and unsuitable when individual password bytes need active clearing. `byte[]` or `Span<byte>` can be cleared within application ownership. For suitable byte memory regions, .NET provides `CryptographicOperations.ZeroMemory` to assist in clearing buffer contents.

However, if the password was previously held in an ASP.NET request DTO `string` or encoded into multiple byte arrays, clearing one `Span<byte>` does not clear the other regions.

**Do not treat `SecureString` as the default answer for all modern .NET applications.** Read platform guidance and evaluate practically, as marshaling/interop can still create copies, and `SecureString` does not guarantee safety against all threat models.

### Go

Go `string` has immutable contents, while `[]byte` is mutable. Converting from `string` to `[]byte` for processing does not erase the original `string`; the runtime, compiler, and GC can also create additional copies. If using `[]byte`, wipe the specific buffer when no longer needed, without claiming the entire process memory has been zeroed.

### Rust

Rust `String` is an owned UTF-8 buffer that can be mutated; it differs from Java `String`. Still, resizing, reallocation, buffer growth, `clone`, and `format!` can produce copies. Dedicated zeroization crates such as `zeroize` help address compiler optimization removing memory clears in supported cases.

**Even in Rust, zeroization does not prove the secret was never copied or swapped elsewhere.** You must evaluate the full boundary with the KDF library and operating system.

## 11. UTF-8, Unicode normalization, and secret copies

In the password hashing module, consistent Unicode support can require these steps:

~~~text
HTTP text password
  ↓ strict Unicode handling
NFC text or other input profile
  ↓ UTF-8 encode
password byte buffer
  ↓ password KDF
verify result
~~~

Each step can allocate a new object, especially in runtimes using immutable strings.

### Do not choose memory-wiping shortcuts that break the input profile

Never silently drop normalization or change encoding to reduce copies if doing so breaks logins for existing users. A password verifier created from NFC UTF-8 must be verified using the **same profile**.

Risks when attempting to “reduce allocations”:

- Mis-encoding between Java UTF-16 and UTF-8 bytes.
- Slicing a Unicode string by code unit and breaking a surrogate pair.
- Using `trim`/`casefold` and altering the secret.
- Switching NFC to NFKC without versioning.
- Truncating bytes to dodge bcrypt's 72-byte limit.
- Choosing a custom native solution that introduces worse security bugs than a tested library.

**Prioritize correctness of the password KDF and input profile, then optimize data flow to verifiably reduce copies.**

### Bcrypt and the 72-byte limit

Many historical bcrypt implementations consider only the **first 72 bytes** of a password, not 72 characters. Strings containing Vietnamese diacritics or emoji can cross that threshold even if the character count looks short.

In new applications, do not silently truncate buffers at 72 bytes. If the library rejects long inputs, handle them per a clear policy. If legacy hashes silently truncated, verifying a long password only proves the prefix that was used, **not the suffix**. When migrating to Argon2id, use a controlled step-up/password-reset workflow.

## 12. One-way password hashing does not mean “passwords are never in RAM”

Distinguish clearly:

**At rest (in DB):** store one-way password verifiers using Argon2id/scrypt/bcrypt/PBKDF2, unique salts, and work factors. Never store plaintext passwords and never two-way encrypt passwords just so “forgotten passwords can be retrieved.”

**In transit:** protect connections with TLS; account for TLS termination at proxies, and prevent middleware from dumping request bodies.

**In use (in RAM):** the password candidate exists for as long as needed to hash/verify; it may be copied across multiple runtime boundaries; its lifetime and touchpoints must be minimized.

~~~text
Argon2id(password, salt, params) = verifier

Do not infer:
  "the password has been erased from every RAM buffer"

Only infer:
  the verifier was computed by the proper password KDF,
  with the input supplied at processing time.
~~~

Argon2id uses substantial RAM to raise the cost of offline password guessing. Do not confuse memory-hardness with a mechanism that “scrubs passwords clean from RAM”; those are two distinct security properties.

## 13. Pepper and HMAC keys: secrets with longer lifetimes than password candidates

A candidate password is typically needed for only a single request. A system **pepper** or HMAC key may be reused across many requests and stay in memory longer.

Example:

~~~text
DB:
  account_id
  argon2id_verifier
  salt/parameters
  pepper_id (if the system uses one)

Secret manager / KMS / HSM:
  actual pepper secret
~~~

Protection rules:

1. **Never store the pepper alongside the password hash in the DB** and never put the pepper into logs/errors.
2. Enforce least-privilege access; define which accounts/services are allowed to use the key.
3. When the application needs the pepper in RAM, minimize where it is stored/copied and prevent unintended caching.
4. If using a KMS/HSM with an API that **executes cryptographic operations inside a protected boundary** without returning raw keys, evaluate that architecture where appropriate and benchmark it.
5. Plan for rotation, key versioning, compromised pepper response, and secret manager access failures.
6. If the pepper is missing or the KMS fails, **fail closed**; never bypass the pepper and verify passwords via a weaker path.
7. Do not turn unthrottled requests into endless expensive KMS calls; apply capacity and admission controls.

### When is keeping a pepper in a RAM cache acceptable?

Sometimes secret manager latency or quotas require caching the key inside a trusted component. This is a **security–availability tradeoff**. If cached, enforce:

- Explicit process/container scope and access permissions.
- Controlled TTL/rotation/invalidation.
- Policies covering memory dumps, hibernation, and debugging.
- Secret protection during crash/deploy errors.
- Access auditing and monitoring.

You cannot say “just fetching the pepper from a secret manager keeps it out of RAM.” If the application computes HMAC itself or passes the pepper into the KDF, a form of the secret exists on the machine at use time, unless the design executes those operations inside a dedicated boundary.

## 14. RAM leak sources beyond what developers imagine

### 14.1. Heap dumps and crash dumps

When an application fails, the runtime or operations tooling may produce a heap dump/core dump. The snapshot can contain objects with passwords, tokens, or peppers present at capture time.

Defenses:

- Allow dumps only in approved environments/workflows.
- Restrict who can trigger, read, and download dumps.
- Encrypt dumps at rest/in transit and apply short retention.
- Never automatically attach heap dumps to public tickets.
- Consider disabling dumps in sensitive environments if operational needs permit.
- If a dump leak incident occurs, assess exposure of plaintext passwords, session tokens, or keys.

### 14.2. Swap, hibernation, and pagefiles

The operating system may page memory out to secondary storage or write a hibernation image. Secrets once in RAM can then appear on storage devices, depending on the OS and configuration.

Options like encrypted swap, restricting paging for highly sensitive memory, disabling hibernation, or memory locking **carry resource/operational tradeoffs**. Do not enable `mlock` for every Argon2id buffer without accounting for RAM limits and OOM failures.

### 14.3. Tracing, monitoring, and profiling

APM, tracing, and framework debugging may capture request bodies or environment variables. This is a far more common leak path than an attacker reading leftover bytes in the heap.

**For password endpoints, the best approach is not to capture plaintext in the first place**, rather than capturing it and hoping a regex redaction rule catches every field variant.

### 14.4. A mindset trap: putting passwords into retry queues

An asynchronous processing queue can hold plaintext passwords for hours. Serializing passwords into a queue or cache expands both the duration and scope of exposure.

Normally, you **should not queue raw passwords** for “login retry.” Password verification must occur within a bounded, protected request/session. If processing KDFs under high load, use a bounded, short-lived in-memory queue without durable plaintext persistence.

### 14.5. Containers and multi-tenancy

Containerization provides isolation, yet **does not by default eliminate the ability of a process/host administrator or kernel-level attacker to read data**. Host hardening, least privilege, debugger/`proc` access restrictions, patching, and monitoring remain necessary.

## 15. Threat model: what does clearing a buffer solve and what does it not solve?

A good zeroization technique must match a realistic threat model.

| What can the adversary do? | Can clearing mutable buffers help? | Complementary controls |
| --- | --- | --- |
| Read a snapshot after the request finishes | May reduce the chance of seeing the cleared buffer | Restrict dumps and copies |
| Read memory right while verify is running | **Cannot fully prevent**, because the secret is needed | Isolate processes/hosts, restrict read permissions |
| Read logs or traces | No, if logs already recorded plaintext | Do not capture secrets; redact at source |
| Possess a copy of DB hashes | Not directly | Argon2id/scrypt/bcrypt/PBKDF2, salt, cost |
| Read old swap/hibernation | Does not guarantee erasing records already written to disk | OS/storage encryption policies |
| Have RCE in the same process | Can read live data or hook before wipe | Prevent RCE, least privilege, isolation |
| Have admin privileges on the host | Can bypass many process-level protections | Host/hardware isolation, privileged access workflows |
| Have access to APM dashboards | Wiping buffers does not delete telemetry already sent | Block capture and protect retention |

**Zeroization is defense-in-depth.** Never present it as a substitute for preventing RCE, securing the host, MFA, or password hashing.

## 16. Practical lifecycle for handling password candidates

A verification flow should be designed so secrets do not live longer than necessary:

~~~mermaid
flowchart TD
    A["Receive request with password"] --> B["Check body size and source/account rate limit"]
    B --> C["Lookup account/verifier"]
    C --> D["Validate scheme, version, cost bounds"]
    D --> E["Produce input bytes per Unicode profile"]
    E --> F["Limit KDF concurrency"]
    F --> G["Call Argon2id/bcrypt/scrypt/PBKDF2 verify library"]
    G --> H["Record match/mismatch outcome without password"]
    H --> I["Release references; wipe owned mutable buffers"]
    I --> J["MFA / risk policy / session issuance"]
~~~

### Minimize data movement

- Do not forward passwords from service to service just to get a verify result when the verifier can be placed at a sensible boundary.
- Do not push passwords into event buses or audit pipelines.
- Do not use passwords as cache keys or tracing attributes.
- Never interpolate passwords into SQL strings, HTTP URLs, error messages, exception causes, or log strings.
- Avoid retaining request bodies in middleware after the auth handler finishes.
- Bound how long a KDF task waits in queue so password candidates are not held longer than necessary.
- Ensure cleanup runs across match, mismatch, exception, and timeout paths.

### Do not harm authentication for the sake of wiping

Code that calls GC continuously after every login can slow the service down, fail to guarantee wiping, and worsen DoS exposure. Scoped mutable-buffer wiping should be paired with input limits, KDF admission control, and trusted libraries—not with replacing the password KDF with fast single-round SHA-256.

## 17. KDF length and cost in relation to RAM lifetime

Password KDFs are intentionally resource-intensive to slow **offline guessing**:

| KDF | Key aspect | Memory relation |
| --- | --- | --- |
| **Argon2id** | Memory-hard with `m`/`t`/`p` | Large workspace; concurrency must be bounded |
| **scrypt** | Memory-hard with `N`/`r`/`p` | Consumes RAM and CPU per parameters |
| **bcrypt** | CPU work factor roughly exponential in cost | Mind legacy 72-byte input limit |
| **PBKDF2-HMAC** | Iterations primarily consume CPU | Not memory-hard like Argon2id/scrypt |

For example, an Argon2id verify using a 64 MiB workspace with 40 concurrent runs can require around **2.5 GiB of RAM for KDFs** before overhead. This is why rate limiting and concurrent KDF caps are essential. Do not confuse **making the KDF expensive** with **keeping plaintext passwords in RAM as long as possible**.

An Argon2id library may allocate large memory regions holding cryptographic state, but whether it clears its workspace depends on the implementation and configuration; verify the specific library's guarantees rather than guessing from the algorithm name.

## 18. Common anti-patterns

| Anti-pattern | Why it is problematic | Alternative |
| --- | --- | --- |
| Reassigning `String` to null and claiming wiped | Drops reference only | Evaluate mutable buffers and copies; shorten lifetime |
| Calling GC immediately after verify | GC does not guarantee zeroed bytes | Do not use GC as secure erase |
| Logging passwords in request logs then redacting later | Plaintext may already be persisted or shipped | Do not capture at source |
| Concatenating passwords into exception messages | Crash reports can retain secrets | Generic errors, correlation IDs |
| Storing passwords in retry queues | Extends exposure duration and blast radius | Never persist raw passwords |
| Hardcoding passwords/peppers as `String` literals | Can reside in binaries/constant pools | Secret manager and secure secret delivery |
| Wiping one `bytearray` and claiming the whole process is clean | Strings and native copies may remain | Data-flow-wide threat model |
| Using `char[]` but calling `new String(char[])` to hash | Creates an immutable copy | Pick a KDF API accepting appropriate types |
| Stripping all Unicode to ASCII to avoid copies | Alters secret, breaks international passphrases | Proper, consistent Unicode profile |
| Silently truncating bcrypt input at 72 bytes | Suffix goes unchecked | Controlled rejection/migration path |
| Running multiple KDFs in every fallback | Wastes CPU/RAM and extends secret retention | Dispatch by trusted metadata |
| Using direct SHA-256 for passwords to save memory | Offline guessing becomes very fast | Secure password KDF |
| Dropping pepper when KMS fails | Creates an auth downgrade path | Fail closed |
| Printing secrets to console to debug then deleting variable | Logs live independently of memory | Fake test fixtures, secret-free telemetry |
| Enabling auto heap dumps emailed/attached to tickets | Snapshots may contain secrets | ACLs, retention, encryption, export restrictions |
| Using string interning on secrets | Can prolong lifetime | Avoid intentionally interning secret values |
| Trusting containers to protect RAM completely | Host/admin/RCE can still read memory | Isolation and least privilege |

## 19. Testing correctness and leak reduction

A simple unit test cannot prove that **every byte that ever held a secret has disappeared**. However, concrete commitments can be tested.

### Test matrix

| Test case | Expected result |
| --- | --- |
| Successful login with Argon2id | Verifies properly, no password in logs |
| Failed login | Password not logged, request body not retained in cache |
| KDF throws exception | Mutable buffer cleanup still executes |
| Client timeout mid-verify | Appropriate cancellation/timeout and cleanup design |
| Python `bytearray` wiped | Owned buffer overwritten after `finally` |
| Java `char[]` wiped | Application-managed array zero-filled |
| Node `Buffer` wiped | Owned buffer zero-filled |
| Python `str`/Java `String`/JS `string` remain | Do not claim contents are erased via assignment |
| UTF-8 / NFC creates new objects | Data flow inventoried and intermediates not logged |
| Legacy bcrypt >72 bytes | No silent truncation on new paths |
| Missing pepper or KMS failure | Fail closed, do not log/serialize pepper |
| Crash dump in staging | Dump path controlled, not auto-sent to public systems |
| APM tracing auth endpoint | Password/form fields not captured |
| GraphQL/JSON errors | Does not echo input password or full request body |
| Debug middleware enabled inadvertently | Config tests detect/block secret capture |
| Multi-instance login | Passwords never passed through durable queues |
| Password reset/change | Same memory and logging policy as login |
| High-cost Argon2id | Pre-KDF resource limits and concurrency bounds |
| Session/token issuance | Never reuse password buffer as session key |
| Code review | No hardcoded secret `String` literals |
| KDF library update | Review docs on input types, native copies, and memory wiping |
| Production observability | Logs/metrics/audit free of passwords, hashes/candidates, peppers, reset tokens |
| RCE/heap dump incident | Runbook to assess exposure and revoke potentially leaked secrets |

### Testing cleanup at buffer scope

Python example using fake data:

~~~python
def process_fixture(password_text: str) -> bytearray:
    buffer = bytearray(password_text, "utf-8")
    try:
        # Demo logic; does not perform real hashing or log secrets.
        assert len(buffer) > 0
    finally:
        for idx in range(len(buffer)):
            buffer[idx] = 0
    return buffer

result = process_fixture("fixture-password-only")
assert all(byte == 0 for byte in result)
~~~

**Valid conclusion of the test:** the returned `bytearray` region is filled with zeros after cleanup.  
**Invalid conclusion:** the entire process RAM contains no password.

This test does not measure native copies, inspect the original `String`, or replace a threat model or library review.

## 20. Testing telemetry controls

The goal is to ensure **no secrets reach centralized storage**:

1. Create test accounts, fake passwords, and fake tokens with distinct marker strings.
2. Invoke valid/invalid logins, password changes, resets, and recovery in an authorized test environment.
3. Collect logs, traces, error reports, and audit records from the test environment.
4. Search for the **fake fixture** marker strings to see which channels store plaintext.
5. Fix middleware/config not to capture sensitive fields at the source.
6. Re-verify after changes, including exception, timeout, and validation error paths.
7. Define retention/ACLs for any telemetry data that was ever recorded.

**Never test with real user passwords.** A test finding no marker string in logs does not prove every serializer version or code path is safe, yet it provides valuable regression prevention.

### Allowlist logging is better than full-request logging

Instead of logging:

~~~text
auth_failed:
  request_body = {"username":"alice","password":"..."}
~~~

log minimally:

~~~text
auth_failed:
  correlation_id = "example-id"
  outcome        = "bad_credentials"
  source_class   = "web"
  kdf_scheme     = "argon2id"
  duration_band  = "configured-bucket"
~~~

Even usernames, IPs, or account IDs can be personal data; store them according to privacy policies and avoid using them as high-cardinality metric labels.

## 21. Secret lifecycles in registration, change, and recovery

### Registration

- Receive password over a secure connection.
- Validate input/Unicode policy and breached-password policy if applicable.
- Generate a fresh salt and hash with appropriate Argon2id/scrypt/bcrypt/PBKDF2.
- Store verifier + metadata; never store raw passwords.
- Never send passwords in welcome emails.
- Release references and wipe controllable mutable buffers.

### Login

- Enforce source/account rate limits before the KDF.
- Look up record, validate scheme/version/cost and input profile.
- Verify via a reputable API.
- Never use the password to derive tokens or log debug output.
- Distinguish password-verified from MFA-completed; issue a full session only when policy is satisfied.
- Avoid retaining passwords in session state or caches for reuse.

### Password change

- Verify the requester, with fresh step-up auth when needed.
- Hash the new password with a fresh salt and current work factor.
- Conditionally update credentials by credential version; manage revocation.
- Send notifications from the committed event, **never attaching the password**.
- Ensure neither old nor new passwords are logged, with appropriate cleanup.

### Reset and account recovery

- Reset/recovery tokens/codes need appropriate entropy, expiration, purpose binding, and single-use semantics.
- Never recover an old password from a hash.
- Never email a new plaintext password.
- When the user sets a new password, apply the current input profile/KDF.
- Delete/revoke tokens and limit sessions per policy; never serialize secrets into queues.

## 22. Case study exercise

A platform uses Java for its authentication service, Node.js for its API gateway, and Python for an internal service. Passwords are stored in the DB with Argon2id. After a production debugging session, operations discovers that APM can capture full request bodies.

Several proposals are raised:

- **A:** After login, set the Java `String password` variable to `null` and call `System.gc()` to “erase the password.”
- **B:** In Node.js, convert the password `String` to a `Buffer`, run verify, and call `fill(0)` on the `Buffer`.
- **C:** Stop capturing request bodies on auth endpoints, log only error codes; review crash dumps and APM access permissions.
- **D:** Use `char[]` or `byte[]` where APIs fit, clean up in `finally`; acknowledge the framework may have created a `String` earlier.
- **E:** Downgrade Argon2id to single-round SHA-256 so passwords do not stay in memory long.
- **F:** Put raw passwords into a message queue so workers can re-verify after an instance crash.

### Question 1. Why does A not guarantee erasing the secret?

**Hint:** Java `String` is immutable; assigning `null` drops a reference, GC does not guarantee zeroed bytes, and the runtime may keep copies.

### Question 2. Does B help? Is it sufficient?

**Hint:** `Buffer.fill(0)` can overwrite the owned buffer, reducing risk in that region. However, the original JS string, gateway body buffer, and native copies may still exist; it cannot be treated as total cleanup.

### Question 3. Why is C often more important than debating how many milliseconds a `String` lingers in the heap?

**Hint:** If APM persists plaintext into another system, the secret can live much longer and be readable by many staff. Not capturing secrets at the source directly cuts risk.

### Question 4. What risk does D carry when used with Unicode?

**Hint:** Java `char[]` holds UTF-16 code units; converting to UTF-8 or NFC may produce copies. A consistent input profile is needed without arbitrarily truncating or altering Unicode behavior.

### Question 5. Why is E dangerous?

**Hint:** Single-round SHA-256 makes offline guessing cheap if DB hashes leak. Memory control is a separate problem from KDF cost; never trade storage security for speed.

### Question 6. Why should F not be used?

**Hint:** Queues are often long-lived with multiple consumers/storage/backups, turning plaintext passwords into durable data. Verification must occur inside a bounded auth flow.

### Question 7. If a test confirms a `bytearray` is filled with zeros, can we write “no passwords remain in RAM”?

**Hint:** No. Only that specific `bytearray` region was overwritten. The source `str`, temporary `bytes`, native libraries, and earlier snapshots lie outside that evidence.

### Question 8. If the pepper comes from KMS and KMS fails, should we verify without the pepper to keep logins working?

**Hint:** No. Fail closed, handle the incident, do not open a downgrade branch. A pepper outside the DB can still appear in RAM if returned to the process.

## 23. Self-check questions

**1. Why is Java `String` unsuitable for secure wiping?**  
Because it is immutable via normal APIs, so old contents cannot be actively overwritten in place via assignment.

**2. Does setting `password = null` erase the password from RAM?**  
No guarantee. It only removes a reference in one place.

**3. Does GC guarantee old memory is immediately zero-filled?**  
No. GC manages object lifetimes, not a guaranteed-latency secret-erasure function.

**4. Do mutable `char[]`/`byte[]` guarantee erasing every copy?**  
No. You can only actively overwrite regions owned by the program, and behavior still depends on libraries/runtime.

**5. How does Python `bytearray` differ from `str`?**  
`bytearray` allows modifying bytes in place; `str` is immutable. However, creating a `bytearray` from a `str` does not erase the source `str`.

**6. Does Node.js `Buffer.fill(0)` erase the source JS string?**  
No. It alters only the contents of that specific `Buffer`.

**7. Why not hardcode a pepper as a `String` literal?**  
The secret can reside in the binary, constant pool, or logs/code, is hard to rotate, and widens exposure scope.

**8. If passwords are already stored using Argon2id, do we still need to protect RAM?**  
Yes. Password candidates, peppers, and copies still appear at use time.

**9. Can SHA-256 replace Argon2id to shorten how long passwords stay in RAM?**  
No. That severely weakens offline guessing defenses; optimize memory lifecycles without downgrading the KDF.

**10. What does a test finding no password in a heap dump prove?**  
Only that it was not observed within that snapshot/test method's scope, not that it is absent at all times/in all buffers.

## Core takeaways

**Immutable `String`s are convenient for programming but cannot be treated as memory where secrets can be reliably erased.** Reassignment, `null`, or GC are not equivalent to secure erase. Mutable `char[]`/`byte[]`/`bytearray`/`Buffer` help overwrite **data regions owned by the application**, yet copies still exist in HTTP parsers, Unicode conversions, KDF libraries, and native runtimes. Minimize secret lifetimes, restrict conversions, do not record passwords/peppers/tokens into logs/queues, and control dumps/swap and process access. At the same time, maintain **Argon2id/scrypt/bcrypt/PBKDF2 with proper salts and work factors, MFA, rate limits, and session controls**: RAM protection complements rather than replaces password hashing at rest.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDFs, salts, peppers, and offline attack limits.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycles, access control, rotation, and memory handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — protecting sensitive data and keeping secrets out of logs.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password verification, MFA, rate limiting, user enumeration, and login flows.
- [MITRE CWE-316 — Cleartext Storage of Sensitive Information in Memory](https://cwe.mitre.org/data/definitions/316.html) — risks of storing sensitive cleartext data in memory.
- [MITRE CWE-532 — Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — risks of storing secrets in logs.
- [Java String documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html) — immutable `String`.
- [Java Console.readPassword documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Console.html#readPassword()) — reading passwords into `char[]`.
- [Python getpass documentation](https://docs.python.org/3/library/getpass.html) — reading passwords in the terminal; note `str` return type.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — PBKDF2-HMAC and scrypt.
- [Node.js Buffer documentation](https://nodejs.org/api/buffer.html) — mutable buffers and `fill`.
- [Microsoft CryptographicOperations.ZeroMemory](https://learn.microsoft.com/en/dotnet/api/system.security.cryptography.cryptographicoperations.zeromemory) — API to zero memory for `Span<byte>` in .NET.
- [Rust zeroize crate](https://docs.rs/zeroize/latest/zeroize/) — controlled zeroization in Rust.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — memory-hard hashing, distinct from clearing plaintext in RAM.
