# Password in Memory: Protecting Original Passwords in Application Memory

## 1. Why does securely storing passwords still require caring about RAM?

An application that already stores password hashes using **Argon2id, bcrypt, scrypt, or PBKDF2** with a unique salt and an appropriate work factor **still needs to receive the original password** at certain times: login, registration, password change, or password reset. At those moments, the secret string typically passes through the keyboard, client memory, a decrypted HTTPS connection, application memory, and the password hashing library.

**Password in memory** refers to the problem of protecting **unhashed passwords** and copies of them in RAM or temporary storage areas created during processing. This is a different part from **password hashing at rest**:

- **At rest:** the database stores a password verifier instead of the original password; the KDF increases the cost of offline guessing if the hash is leaked.
- **In transit:** TLS protects the password from being read in transit between appropriate security termination points.
- **In use / in memory:** when a process needs to handle the original password, the secret may exist in objects, buffers, request bodies, temporary copies, library memory, crash dumps, or observability tools.

For example, a service might use Argon2id properly yet accidentally log the entire JSON body of a login request to an APM system. In that case, the original password can appear in monitoring data even though the credential database only contains a secure hash.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to store and verify passwords securely against offline guessing threats, distinguish password hashing from general-purpose encryption; use salt, cost, hash upgrades, and protect the login flow. Controlling passwords in RAM completes that picture: **never let the secret appear in copies beyond what is necessary for verification**.

> **Principle:** Only pass the original password through components that genuinely need it, **keep it in memory as briefly as reasonably possible**, do not log/queue/cache/persist plaintext, wipe controllable buffers according to practical guarantees, and clearly understand runtime limitations. **You cannot promise absolute zeroization with a single line of code in a garbage-collected language.**

## 2. Threat model: how can RAM be exposed?

An attacker on the Internet cannot freely read a server's RAM just because they know an email address. **Memory read access depends on the threat model**, the operating system, configuration, vulnerabilities, and the adversary's level of access.

| Scenario | What can the adversary see? | Defensive implication |
| --- | --- | --- |
| **Logging/request body bug** | Plaintext in logs, traces, APM, or support tools | A common leak path even without direct RAM read access |
| **Crash dump / core dump** | Part or all of memory at the time of a process failure | You should not assume dumps only contain harmless information |
| **Heap snapshot / profiler** | Surviving objects, strings, and buffers | Debug permissions and snapshot download permissions must be controlled |
| **In-process memory read vulnerability** | Exploited RAM regions may include plaintext | Reducing copies and lifetime narrows the surface, without eliminating every risk |
| **Malware or admin/root privileges** | Can observe RAM, input, swap files, and many other channels | Zeroization alone does not defend against an adversary who controls the host |
| **Swap, hibernation, VM/container snapshot** | Memory pages or images may be written to storage | Requires OS policies, encryption, retention, and access control |
| **Compromised client via XSS/malware** | Input values and requests before encryption | Server-side TLS and hashing do not prevent reading plaintext on a compromised client |
| **Asynchronous copies** | Message queues, retry payloads, or jobs containing passwords | Design flows so plaintext is not passed to unnecessary components |

### Which controls belong to this scope?

- **Reduce application-induced exposure surface**: avoid logging, avoid keeping passwords in sessions/caches, limit long-lived objects.
- **System hardening**: restrict debugging/`ptrace`, core dumps, snapshots, swap, and operational access by environment.
- **Client protection**: mitigate XSS and third-party code, do not store passwords in `localStorage` or analytics.
- **Correct cryptographic architecture**: a KDF/password verifier remains mandatory, even with good RAM handling.

If an attacker already has arbitrary code execution in the same process **right when the user enters a password**, clearing a buffer after processing **cannot guarantee** the attacker did not observe the secret beforehand. Access control, process isolation, and vulnerability remediation must be combined.

## 3. Password lifecycle in memory

A password typically passes through multiple points, and each point can create copies:

~~~mermaid
flowchart TD
    A["Keyboard / password manager"] --> B["Password input on client"]
    B --> C["Request serialization / TLS"]
    C --> D["TLS termination / gateway"]
    D --> E["HTTP request body in application"]
    E --> F["Unicode policy + validation + denylist"]
    F --> G["Password KDF verify or hash"]
    G --> H["Result: match/mismatch or verifier with salt/cost"]
    H --> I["Database stores verifier, not password"]
    D -. "Risk: access log/body capture" .-> X["Log / trace / crash dump"]
    E -. "Risk: object copies" .-> X
    F -. "Risk: analytics / job payload" .-> X
~~~

### At which stages does the secret exist?

| Stage | Data in memory | Design target |
| --- | --- | --- |
| **Client input** | Plaintext in DOM/native widgets, password manager, and runtime-created copies | Do not write to storage/console; avoid XSS and data-harvesting scripts |
| **HTTP/TLS** | Encrypted request bytes on the wire, plaintext at TLS termination | Properly configured TLS; gateway does not log sensitive request bodies |
| **Parse/validation** | Unicode strings and UTF-8 bytes, possibly extra normalized copies | Limit copies and lifetime; enforce size limits |
| **Denylist / policy** | Plaintext or post-Unicode-rule value | Check within request scope; do not send plaintext to external services |
| **KDF** | Password bytes, salt, algorithm workspace | Trusted library, appropriate cost/resource limits |
| **After verify** | Verification result, record, temporary buffers that may still hold references | Do not put password into sessions, events, queues, or responses |
| **Change/reset** | Old password (if required) and new password | Handle independently; store new verifier, revoke sessions/tokens per policy |

**Do not set an impossible goal:** “Plaintext is never in RAM.” Password-based login **must** process user-submitted data in certain components. The realistic goal is to limit **the number of places, number of copies, lifetime, and who can read** it.

## 4. Strings and buffers differ in data control capability

In many languages, `String` is an **immutable** object. Once created, the application usually cannot overwrite its internal data directly under a public runtime contract.

| Environment | Common types | What to understand |
| --- | --- | --- |
| **Python** | Immutable `str` and `bytes`; mutable `bytearray` | Cannot guarantee erasure of `str`/`bytes` copies or copies inside C extensions |
| **Java** | Immutable `String`; mutable `char[]`/`byte[]` | `Arrays.fill()` clears the array owned by code, not copies or other VM regions |
| **Browser JavaScript** | Immutable `string`; mutable `Uint8Array` | Value remains in DOM, JS strings, request serializer, and browser internals |
| **Node.js** | Immutable `string`; mutable `Buffer` | `buffer.fill(0)` affects only that specific buffer; libraries and I/O may copy |
| **Go** | Immutable `string`; mutable `[]byte` | Converting between `string` and `[]byte` can create copies; GC and runtime still affect memory |
| **Rust** | `String`/`Vec<u8>` with application-managed memory | Tools like zeroization reduce risk but do not erase prior copies or device regions |
| **C/C++** | Application-managed buffers, explicitly erasable | Optimizing compilers may elide ordinary `memset` calls when data is deemed unused |

### Why is `password = None` not enough?

Python example:

~~~python
password = get_password_from_request()  # Suppose it returns str.
# ... verify ...
password = None
~~~

Assigning `None` only stops the `password` variable from directly referencing the old object. It **does not write zeros over the RAM holding the object**, does not remove copies in the request parser, and does not guarantee the OS has not already written the memory page to a snapshot/swap.

In garbage-collected languages, when and how memory is reclaimed also depends on the runtime. Even after an object is freed, its previous contents can remain in memory pages until overwritten. **Dropping references is useful for object lifecycle management, but it is not synonymous with zeroization.**

### When do copies appear?

- String concatenation or formatting the password into error messages.
- Calling `encode("utf-8")` on `str` creates new `bytes`.
- Calling `decode()` on `bytes` creates a new `str`.
- `normalize("NFC")` or Unicode operations can produce a new string.
- The KDF library receives data via FFI or processes it inside C/Rust/native code.
- JSON serialization, HTTP request retries, body-copying middleware, or storing debug context.
- Converting back to `String` to call an API that only accepts immutable strings.

Optimizing just one buffer **does not mean** other steps no longer contain plaintext.

## 5. A defense model by leak surface

| Surface | Common mistake | Priority control |
| --- | --- | --- |
| **Access log** | Logging full `POST /login` JSON | Disable body logging on sensitive routes; do not whitelist password fields |
| **Exception** | Exception message contains `password=...` | Return reason codes; filter/redact secrets before writing |
| **APM/tracing** | Automatically capturing request attributes/body | Agent-side filtering before sending; test config on version upgrades |
| **Heap profiler** | Snapshot contains password `str`/`byte[]` | Protect debug permissions, retention period, and snapshot destination |
| **Crash/core dump** | Dump saves plaintext currently being processed | Restrict or disable dumps as appropriate for the environment; protect storage/retention |
| **Swap/VM snapshot** | RAM pages written to disk or VM image | Encrypt storage, restrict snapshot permissions, consider `mlock` where justified |
| **Session/cache** | Storing plaintext to re-auth without prompting user | Store only session ID/token and state, never the password |
| **Job/queue** | Putting password into a worker to hash later | Hash in a controlled flow; queue only metadata without plaintext |
| **Client crash reporter** | Sending form state or screenshots containing passwords | Redact secret fields; do not capture sensitive raw events/screenshots |
| **Clipboard** | Copying passwords and leaving them there unintentionally | Support password managers; avoid unnecessary clipboard operations |

### Practical prioritization

In many web systems, **preventing logging, tracing, and job payloads** reduces risk far more visibly than trying to turn every JavaScript/Python string into an erasable buffer. Both layers are useful, but must be ordered by **threat model and resources**:

1. Eliminate **plaintext where it is not needed**.
2. Limit **processing scope** and the number of components receiving the password.
3. Reduce lifetime and controllable copies.
4. Add OS/runtime hardening and measure effectiveness with tests.

Do not use zeroization capability as an excuse to allow logging passwords for a few seconds and deleting the logs afterward.

## 6. Principles for handling transient passwords

A well-governed pipeline can establish these rules:

1. **Accept passwords only on endpoints that need them**, over HTTPS and in the appropriate body; never put them in URLs/query strings.
2. **Validate input size and type early**, to avoid huge requests and decode errors.
3. **Never store plaintext in databases**, temporary files, cookies, caches, message queues, or telemetry.
4. **Never return the password in responses**, even when verification fails.
5. **Do not forward it to another service** if the current service can properly perform the KDF within a defined trust boundary.
6. Use a **trusted password hashing library**; never roll your own password KDF or a loop of SHA-256.
7. Apply a **consistent Unicode policy** before hashing and verifying; do not automatically trim/casefold/lowercase passwords.
8. Limit the **number of copies**, especially avoiding unnecessary back-and-forth conversions between `str` and `bytes`.
9. **Release references and wipe owned buffers** after processing; do not promise every copy is erased.
10. Monitor that **passwords do not appear in logs/traces/dumps** through security tests rather than relying on design claims.

**Short lifetime** does not mean merely optimizing KDF CPU time. A request that runs a password KDF for a few hundred milliseconds may keep plaintext in RAM during that span. What matters is not retaining it **after completion**, or passing it somewhere unnecessary.

## 7. Best-effort zeroization: what can it do and what can it not do?

**Zeroization** is overwriting secret data in a writable memory region, usually with zeros, when it is no longer needed.

An erase operation can be useful if:

- The code **owns the exact buffer** holding the secret.
- The buffer is **mutable** and the memory write is not elided by the optimizer.
- Erasing happens after operations using the secret have finished.
- You do not rely on that erase result to claim every copy in the runtime/library/OS has also vanished.

### Commonly overlooked limitations

- **Garbage collector:** does not guarantee immutable objects are overwritten immediately once unreferenced.
- **Compiler/JIT optimization:** a plain `memset()` in C can be optimized away if the compiler proves the buffer is no longer read. Use a secure erase primitive appropriate for the evaluated platform/library.
- **FFI/native library:** data may be copied to native memory, stack, or KDF workspace; wiping the original buffer does not wipe all copies.
- **CPU registers/caches:** high-level code provides no guarantee of clearing all microarchitectural traces.
- **Swap/core dump before wiping:** copies already written to storage do not disappear when current RAM is wiped.
- **Runtime strings:** `str`, `String`, and JS `string` have no portable zeroization contract.
- **Async operations:** wiping a buffer before the KDF or network finishes using it corrupts data; completion lifecycle must be defined.

**Do not treat `gc.collect()`, `del password`, `password = ""`, or `buffer.fill(0)` as proof that the password has been erased from the entire system.**

A system might lack strong zeroization at the web application layer. In that case, prioritize **not creating unnecessary copies**, not retaining secrets long, and blocking practical leak channels, while clearly documenting the assurance boundaries.

## 8. Python example: managing a mutable password buffer

In Python, `str` and `bytes` are immutable; `bytearray` can be overwritten. This example illustrates how to **narrow the lifetime of a specific buffer**, while the password KDF still runs via the `argon2-cffi` library.

**This is a pedagogical example, not a guarantee of scrubbing the password completely from RAM.** The input `password_buffer` is assumed to be a UTF-8 buffer created in the request-receiving layer; the parser that created that buffer **may already have produced other copies**. In the snippet, `bytes(password_buffer)` also creates a temporary immutable copy that Python cannot reliably erase.

~~~python
# Install: python -m pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; must be benchmarked on real infrastructure.
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_transient_password(
    stored_phc: str, password_buffer: bytearray
) -> bool:
    """Consume and overwrite the buffer owned by this function."""
    if not isinstance(password_buffer, bytearray):
        raise TypeError("Expected a mutable bytearray")

    try:
        # Byte limit for DoS defense; in production must match policy.
        if not (1 <= len(password_buffer) <= 4096):
            return False

        # Create a bytes copy for the library API. This copy is NOT
        # guaranteed to be erased by Python, even after the function returns.
        supplied_copy = bytes(password_buffer)
        try:
            return bool(hasher.verify(stored_phc, supplied_copy))
        except (VerificationError, InvalidHashError):
            return False
    finally:
        # Best effort: overwrites ONLY the PASSED-IN bytearray.
        password_buffer[:] = b"\x00" * len(password_buffer)


# Real integration code must read input from the request body and not log the value.
# Do not create production passwords as literals in source code.
~~~

**When using this snippet:**

- The function **mutates the caller's buffer** — this must be an explicit ownership contract. After calling it, do not use `password_buffer` for any other task.
- Wipe in `finally` to cover cases where verify returns false or raises an expected error.
- `PasswordHasher.verify()` is used to handle the verifier/salt/cost; do not manually compare `password == hash`.
- If the framework previously created a `str` from JSON, **that string can still exist** even after its copied `bytearray` is wiped.
- Wiping by assigning `bytearray[:]` is **best effort** in Python, not a primitive guaranteed against compiler/runtime/OS snapshots.
- A UTF-8/Unicode policy must be defined during hash creation and verification; the sample code assumes the password bytes were encoded under the same policy.

In real products, prefer **high-level cryptographic library APIs** and a verifiable secure design. Do not drop down to custom native APIs just to claim “zeroized.”

## 9. Java example: why is `char[]` often used instead of `String`?

In Java, `char[]` is a mutable array; a `String` object provides no method to overwrite its contents. For a Swing UI, `JPasswordField.getPassword()` provides a character array for the application to process and clear.

~~~java
import java.util.Arrays;
import javax.swing.JPasswordField;

public final class PasswordBufferExample {
    public static boolean checkPassword(
            JPasswordField field,
            PasswordVerifier verifier) {
        char[] supplied = field.getPassword();
        try {
            // PasswordVerifier here is an application interface,
            // which must use a trusted KDF library and proper encoding.
            return verifier.verify(supplied);
        } finally {
            Arrays.fill(supplied, '\0');
            field.setText("");
        }
    }

    public interface PasswordVerifier {
        boolean verify(char[] password);
    }
}
~~~

This snippet demonstrates **a code contract using a clearable array**, not a password KDF implementation. `verifier.verify()` must be implemented with a library matching the stored hash data and Unicode/byte policy.

**Limitations:**

- `Arrays.fill()` clears only **the array returned** from `getPassword()`; it does not prove all copies in the widget, library, or JVM have been erased.
- `field.setText("")` clears the displayed/form value; it does not mean all UI and heap traces are gone.
- If `verifier` converts `char[]` into a `String`, using the array initially does not eliminate the secret existing in a `String`.
- Java `char` is a **UTF-16 code unit**, not one Unicode code point for every character. KDFs typically need bytes with consistent encoding.

The practical goal is to **reduce avoidable copies and clear buffers owned by the application** — not treat a UI technique as proof of host-wide immunity to memory disclosure.

## 10. JavaScript and the browser: there is no “erase all strings in RAM” button

Browsers typically store a password value from `<input type="password">` as a **JavaScript string** if the application reads `input.value`. That string is immutable, and the browser may hold other copies in form state, renderer, autofill, or request serialization.

Example with a temporary UTF-8 buffer:

~~~javascript
const encoder = new TextEncoder();

async function consumePasswordForOperation(passwordString, operation) {
  const buffer = encoder.encode(passwordString);
  try {
    // operation is an audited API.
    // It may copy the buffer or receive data from other steps.
    return await operation(buffer);
  } finally {
    buffer.fill(0); // Wipes only this Uint8Array, after operation completes.
  }
}
~~~

This function **does not zeroize** `passwordString` or the DOM input value. Nor does it erase copies created by `operation` or Web APIs. Distinguish **clearing an application-owned buffer** from **guaranteeing the password no longer exists on the user's machine**.

### What else does client-side protection require?

1. Do not store passwords in `localStorage`, `sessionStorage`, IndexedDB, service worker caches, or state persistence.
2. Do not send passwords in URLs/query strings, analytics, error reporting, console logs, or third-party script events.
3. Mitigate **XSS** and untrusted scripts with form access; apply CSP and appropriate hardening measures.
4. Support password managers/autofill; avoid forcing passwords into global state when the form can process directly on submit.
5. Clear input values from the UI when leaving the flow or completing it if appropriate for UX, but **do not claim** that action wipes all RAM copies.
6. Use HTTPS and CSRF protection for sensitive cookie-based actions; ad-hoc client-side encryption does not replace TLS or a server-side KDF.

**Hashing a password in the browser and sending the digest to the server to log in can turn the digest into a “password equivalent” (pass-the-hash)** if the server directly accepts the digest as a credential. Do not invent this mechanism just to avoid sending plaintext to the backend; it requires a separately vetted authentication protocol.

## 11. Memory-hard KDF does not mean plaintext is protected in RAM

**Argon2id** and **scrypt** are designed so password guessing requires substantial memory/CPU resources. This is an advantage against an attacker who has a **copy of the hash** and wants to try huge numbers of candidates offline.

However, a **memory-hard** mechanism does not by itself solve:

- A password copy in a JSON body log.
- A password string sitting in an API heap snapshot.
- Malware reading input values in the browser.
- A worker queue holding plaintext for hours.
- A crash dump uploaded to a third-party support system.

| Concept | Objective | Example |
| --- | --- | --- |
| **Memory-hard KDF** | Increase the cost of testing one password candidate offline | Argon2id with `m`, `t`, `p` |
| **Memory safety** | Reduce unauthorized memory access bugs or buffer overflows | Bounds checking, memory-safe runtimes |
| **Secret lifetime minimization** | Reduce the lifetime of plaintext and copies | Do not queue passwords, scrub buffers, avoid logging |
| **Memory isolation/hardening** | Restrict which components or privileges can read RAM | Debug/`ptrace` permissions, process isolation, dump policies |
| **Zeroization** | Overwrite a specific memory region when no longer used | Clear mutable buffers with an appropriate primitive |

Do not use these terms interchangeably. **A password hashed with Argon2id was still present in RAM** when the server received the request.

## 12. KDF parameters and RAM budgets in the login flow

Handling transient passwords must be paired with capacity planning. A bot can send many login requests, causing the server to run multiple memory-intensive Argon2id/scrypt computations simultaneously.

Hypothetical example:

| Illustrative configuration | Concurrent KDFs | Nominal KDF RAM |
| --- | ---: | ---: |
| Argon2id using 64 MiB | 5 | 320 MiB |
| Argon2id using 64 MiB | 16 | 1,024 MiB |
| Argon2id using 128 MiB | 16 | 2,048 MiB |

This is only `memory_per_KDF × concurrency`, excluding overhead, allocator, web workers, DB, runtime, or other processing steps. **It does not mean the system will use those exact RAM figures**; benchmarking on real infrastructure and libraries is required.

### Controls to combine

- Apply **multi-dimensional rate limiting before the KDF**: trusted IP, identifier, pair, tenant/global.
- Cap running KDF operations with a **semaphore or bounded worker pool**.
- Do not create an unbounded queue containing plaintext passwords: when overloaded, reject in a controlled manner or design queues holding only non-sensitive data.
- Enforce appropriate request/password size limits to prevent unnecessary memory consumption.
- Reject abnormal hash formats or costs via an allowlist; never allocate unbounded RAM just because a verifier string declares a huge `m`.
- Monitor p95/p99, peak RAM, queue wait, timeouts, and throttle rates.

**Never downgrade password hashing to direct SHA-256 to save RAM.** That is a dangerous tradeoff for offline hash protection; solve it with load controls and benchmarked KDF parameters.

## 13. Salt, pepper, and other secrets in memory

Not all data passing through a KDF has the same secrecy level:

| Data | Is it secret? | Handling policy |
| --- | --- | --- |
| **Password plaintext** | Yes | Keep short-lived in request, do not log/persist |
| **Random salt** | Normally **no** | Store with verifier, generate fresh per hash |
| **Password verifier** | Not plaintext, but still sensitive guessable data | Protect DB/backups, restrict access, do not log arbitrarily |
| **Pepper** | Yes, if used by the system | Store outside DB, secret manager/HSM, limit lifetime of plaintext key in process |
| **Reset token** | Yes, while valid | One-time CSPRNG token, TTL, store only digest/appropriate metadata |
| **Session/refresh token** | Yes, as it carries access rights | Do not log, protect cookie/storage, rotate/revoke |
| **HMAC/signing key** | Yes | Key management, access control, rotation, never embed in source code |

### Is pepper in RAM special?

If an application loads a pepper into a global variable and keeps it in memory forever, an attacker able to read process RAM can extract the pepper, even though the pepper resides outside the database. Therefore:

- Define the **threat model**: a pepper protects better against **DB-only compromise** when the host and secret manager are uncompromised; it does not protect by itself if an attacker already reads RAM where the pepper is used.
- Restrict permission to retrieve the pepper and manage key versioning in the application.
- If using an HSM/secret manager to perform an operation instead of exporting the raw key, evaluate cost, protocol, and availability of that service.
- Avoid storing the pepper in environment dumps, debug endpoints, or crash reports whenever possible.
- Do not treat a pepper as a replacement for a salt or a dedicated password KDF.

**Salt is not a secret requiring zeroization**, whereas passwords, reset tokens, and peppers must be protected according to their appropriate lifecycles.

## 14. Architecture: where should the password stop?

A microservice application may include a gateway, auth service, profile service, analytics, notification, and queues. Sending the raw password to every component “for convenience” sharply increases the number of potential exposure points.

~~~mermaid
flowchart LR
    U["User"] --> G["HTTPS Gateway"]
    G --> A["Identity / Auth Service"]
    A --> K["Password KDF library"]
    K --> A
    A --> D["Credential DB: verifier"]
    A --> S["Session/token service"]
    A --> N["Notification: secret-redacted event"]
    G -. "Do not capture password body" .-> L["Log / APM"]
    A -. "Do not put plaintext in event" .-> Q["Queue / Event bus"]
~~~

The design should establish **clear trust boundaries**:

1. The gateway receives and forwards the right request without logging sensitive bodies.
2. The identity service is the **only place or minimal set of places** that need to process plaintext passwords.
3. The KDF runs in an authorized component, receives exact bytes under the Unicode policy, and returns a verifier or verification result.
4. The DB stores the salted/costed hash and required verification metadata, never the password or a temporary copy.
5. The notification service only needs a “password changed” / “reset completed” event—never plaintext, hashes, or reset tokens.
6. The session service issues tokens after auth policy succeeds, **without needing to know the user's password**.

### TLS termination note

Passwords are protected **in transit by TLS** up to the termination point. Beyond that point, a reverse proxy/gateway can see the plaintext request body. Therefore you must protect:

- Service-to-service TLS if the architecture requires it.
- Memory/debug read permissions on the gateway.
- Proxy and WAF logging, including temporary “debug capture” modes.
- Request replay tools and tracing middleware.

Do not audit only the auth service code and ignore where TLS terminates or request-capture tools sitting in front of it.

## 15. Why should passwords not be put into background jobs?

Suppose a development team wants to reduce registration latency by pushing a job onto a queue:

~~~text
POST /register
  -> write { email, raw_password } to queue
  -> worker reads queue a few minutes later
  -> compute Argon2id hash and save to DB
~~~

This creates a plaintext copy that may be persisted to disk, replicated across brokers, retained in retry/dead-letter queues, backups, and operational logs. It also extends the password's lifetime beyond the original request.

**A better approach:**

~~~text
POST /register
  -> validate + denylist + password KDF inside controlled processing boundary
  -> store password verifier in DB
  -> queue { user_id, registration_event_id } to send notification
~~~

The KDF still consumes resources; **limit concurrency and apply backpressure** rather than pushing plaintext passwords through a queue. If a system requires a specially secured task pipeline, it must have an explicit threat model, payload encryption, retention, and access controls; **do not treat encrypting queued passwords as a default substitute for avoiding plaintext retention**.

### Rehashing after successful login

To upgrade from legacy bcrypt/PBKDF2/scrypt to Argon2id, applications commonly **rehash immediately during the login request** after verifying the password is correct, because that is when valid plaintext is legitimately available. Deferring the work to a background job by passing plaintext extends the secret's lifecycle.

If rehashing immediately would violate an SLO, it can be deferred to the next valid verification or handled via a policy-driven reset. Never store plaintext “to rehash later.”

## 16. Unicode and copies generated during normalization

Passwords can contain Vietnamese Unicode characters, emoji, combining marks, or whitespace. When processing them:

- JavaScript `string.length` typically counts UTF-16 code units, Python `len(str)` counts Unicode code points; KDF libraries process input bytes.
- Two visually identical strings (for example precomposed `é` and `e + combining acute accent`) can have different UTF-8 bytes.
- If the system uses NFC, normalization can allocate **a new string in RAM**, creating another plaintext copy.
- If the system does **not** use normalization, it must verify the exact string/bytes used when creating the verifier.
- Do not automatically lowercase/trim/strip diacritics to “reduce typos”; this alters the secret and can reduce the number of distinct strings.
- When migrating a Unicode policy, store a version and verify under the old rule before conditionally updating.

### Practical pipeline design

~~~text
Raw UTF-8 request bytes
  -> strict decode + size limit
  -> versioned Unicode policy (if any)
  -> denylist check for new passwords
  -> encode UTF-8
  -> password KDF
  -> store verifier only, drop unneeded input references
~~~

You cannot avoid **every** copy in a high-level pipeline, but you can avoid retaining passwords in multiple formats long-term or logging each stage. Check size both before and after normalization to reduce overload risk.

## 17. Creating verifiers and verifying properly

RAM controls must accompany proper password KDF usage:

| Task | Do | Do not |
| --- | --- | --- |
| **Creating a new password** | Check policy/denylist; Argon2id/scrypt/bcrypt/PBKDF2 with fresh salt; store metadata | Store plaintext to hash later; direct SHA-256(password) |
| **Login** | Rate limit before KDF; library `verify()` using record's salt/cost | Compare password string to hash manually; log input to debug |
| **Password change** | Re-auth/step-up, create new verifier, CAS, and revoke sessions | Store old/new password in audit payload |
| **Reset** | Random token, TTL, single-use; KDF new password; revoke old sessions | Send password via email; keep raw password in queue |
| **Cost upgrade** | After successful verify, rehash from entered password and update conditionally | Re-hash the old encoded hash string pretending it is the password |
| **Comparing secret tokens/digests** | Appropriate comparison function, e.g. `hmac.compare_digest()` in Python for tags/digests | Write early-exit byte loop or use this instead of KDF verify |

**Memory-hard Argon2id** and **zeroization** solve two different problems. Use both where appropriate, without letting one create a false sense that the other can be skipped.

### Is timing-safe comparison related?

Yes, though `hmac.compare_digest()` is generally meant for **tags, MACs, digests, or token verifiers** with a controlled format. Login passwords need the password hashing library's **verify API**, because the verifier may store salt, version, cost, and other parameters.

A timing-safe comparison also does not prevent a password from being written to logs or read in a heap snapshot. Do not conflate three topics: **secret comparison**, **RAM lifecycle**, and **offline guessing resistance**.

## 18. Operations: core dumps, swap, memory locks, and containers

An application can do its logic cleanly while the runtime environment still produces unexpected RAM copies.

| Component | Control to evaluate | Limitations to understand |
| --- | --- | --- |
| **Core/crash dump** | Disable or control per policy; encrypt, restrict access, and enforce retention | Dumps may be needed for incident debugging; requires secure collection workflow |
| **Swap/hibernation** | Evaluate swap encryption, necessity, and snapshot modes | Disabling swap alone does not eliminate all storage/VM copies |
| **mlock/VirtualLock** | Can keep certain memory pages from swapping in supported environments | Requires OS privileges/limits, can hurt availability, does not block dumps/process reads |
| **ptrace/debugger/profiler** | Restrict attach permissions and operator accounts | Admin/root or compromised processes may have multiple read paths |
| **Container/VM snapshots** | Restrict who can create/read snapshots, encrypt storage | Containers do not automatically prevent RAM reads by a privileged host |
| **Secret manager/HSM** | Restrict key retrieval permissions; use operation APIs where appropriate | User passwords still must be processed somewhere; KDFs do not automatically move entirely into HSMs |
| **Memory limits** | Sensible quotas and concurrency for Argon2id/scrypt | Limits set too low can trigger OOM and crash dumps/poor availability |
| **Telemetry agent** | Redact and test agent behavior, including during upgrades | Auto-instrumentation may capture bodies/headers unexpectedly |

### Is it necessary to `mlock()` every RAM region containing a password?

It is neither always feasible nor always worth the tradeoff. For short-lived web requests, GC/runtime can move or copy objects, so locking one specific buffer **does not guarantee** all copies reside in locked memory. Managing memory locks also carries OS limits and resource impact.

When an organization's threat model requires high-assurance secret protection, specialized secure-memory libraries and appropriate OS mechanisms can be used. But you must prove **which region is protected**, who retains read access, where data enters/exits, and how failure modes behave. Do not treat `mlock` as magic.

## 19. Logging, audit, and telemetry: verifying what must not be recorded

One of the highest-value controls is **designing telemetry so it never needs to know the user's password**.

An audit event can look like this:

~~~json
{
  "event": "password_verify_failed",
  "request_id": "test-req-482",
  "password_scheme": "argon2id",
  "policy_revision": "demo-r2",
  "failure_group": "invalid_credentials"
}
~~~

There is no `password`, `password_bytes`, `normalized_password`, `request_body`, or `secret_dump` field. In high-privacy systems, even logging per-account algorithm/cost should be weighed against access permissions and necessity.

### Where should redaction rules be placed?

- **Application:** avoid constructing logs containing passwords from the start.
- **Framework:** configure middleware and exception handlers not to serialize credentials.
- **Gateway/WAF:** do not capture raw bodies of auth endpoints, or capture only controlled metadata.
- **APM/tracing:** redact before shipping data to collectors; inspect headers/cookies/URLs as well.
- **Crash reporting:** do not attach raw request bodies or heap snapshots to support tickets.
- **Third-party vendors:** restrict transmitted data, retention, and viewing permissions.

**Redacting after data has already reached the log sink is too late** if multiple copies or log backups already exist. Prioritize blocking secrets **at the source**.

### Do not record plaintext to support users

If a user cannot log in, support staff **do not need to know the password**. Workflows should provide secure password reset, status/policy inspection, and password manager guidance rather than asking users to share passwords via chat/email.

## 20. Security testing for secrets in memory

Do not test by trying to collect real passwords or blindly scanning production RAM. Use **synthetic data with recognizable markers** in a controlled test environment, then confirm the marker does not appear in unauthorized places.

| Test | Action | Expected result |
| --- | --- | --- |
| **Request logging** | Send fake password through login/register | Logs/traces/APM contain no plaintext or request body |
| **Exception path** | Force KDF/DB error in test | Error does not echo password, token, or normalized input |
| **Validation failure** | Send oversized password, invalid Unicode, denylist match | Response returns safe error code, does not echo password |
| **Async queue** | Register/change/reset in test environment | Message contains IDs/metadata only, no raw password |
| **Session state** | Log in successfully and inspect session record | Contains only session token digest/metadata, no password |
| **Buffer ownership** | Call verify function with test `bytearray` | Specific buffer is overwritten upon completion, including error branches |
| **Runtime copy** | Inspect `str`/`bytes`/FFI code paths in review | Zeroization assurance limits are documented |
| **Browser state** | Autofill, submit, client-side error | Password is not saved to storage/analytics/console |
| **Gateway/WAF** | Check request body capture config | Sensitive body does not land in operational tooling |
| **Crash dump policy** | Verify dump configuration and permissions without real data | Dumps are restricted/protected per policy |
| **KDF load** | Many synthetic requests, chosen cost | RAM/CPU/concurrency within budget; backpressure works |
| **Unicode** | NFC/NFD, emoji, trailing spaces | Same policy across register/login/change/reset, no truncation |
| **Incident rehearsal** | Simulate log/dump leak with test data | Playbook exists for deletion/revocation/impact assessment and notification |

### Zeroization tests must draw proportional conclusions

You can verify that a **specific mutable buffer** was filled with zeros after a function finishes. However, from that result you cannot conclude:

- No other copies remain in runtime memory.
- The password was never written to swap/core dump.
- The native library does not hold a temporary region.
- An attacker with memory read access during processing could not observe the value.

**A PASSing test proves a specific control worked under test conditions**, not that the entire system is free of every trace of the secret.

## 21. Incident response when passwords are found exposed via RAM/logs/dumps

If there is evidence that original passwords were captured in logs, traces, snapshots, or queues, treat this as a **credential leak incident**, not merely an observability bug.

1. **Stop ongoing leakage**: turn off body capture or faulty log paths, restrict access to collection tools; avoid indiscriminately destroying needed evidence.
2. **Determine scope**: timeframe, endpoints, potentially affected user set, where data was replicated, backups/replicas, and who had access.
3. **Assess risk** based on whether the data is plaintext passwords, valid tokens, password verifiers, or other secrets; each type carries a different impact scope.
4. **Protect accounts**: force password changes/resets if needed, revoke sessions/refresh tokens, review MFA and dependent credentials.
5. **Handle exposed data** per legal/policy procedures: isolate, restrict permissions, securely delete when authorized, and preserve forensic evidence.
6. **Notify and coordinate** with security, operations, support, and relevant stakeholders according to incident severity.
7. **Re-evaluate controls**: test redaction, fix APM config, enforce crash dump controls, code review practices, and post-release regression checks.

**Important:** Increasing Argon2id work factor or rehashing passwords **does not invalidate already-leaked plaintext passwords**. If an attacker knows the secret, rotate the secret and handle associated sessions.

## 22. Common misconceptions

**“We used Argon2id so passwords never appear in RAM.”** False. The application still has to receive plaintext to compute or verify the verifier.

**“Password hashes stored in DB mean we can log raw request bodies for debugging.”** False. Logs can inadvertently become a plaintext password store.

**“`password = None` or `del password` erases everything in RAM.”** False. Those change references, with no guarantee of overwriting every copy.

**“Using `buffer[:] = b"\x00" * len(buffer)` means Python has completely zeroized it.”** False. A Python `bytearray` can be overwritten via slice or loop, but that does not erase `str`/`bytes` objects or external copies.

**“Using `char[]` in Java means passwords are never on the heap.”** No. Clearable arrays are a helpful step, but libraries/UI/JVM may still create copies.

**“Memory-hard in scrypt/Argon2id means memory encryption.”** False. It is a property of **guessing cost**, not RAM encryption.

**“Just disabling swap makes it impossible to read secrets from memory.”** False. Crash dumps, process memory, VM snapshots, malware, and other channels still exist.

**“Putting plaintext passwords into a queue for a few seconds is fine.”** Risky. Queues are often durable, have retries, backups, and broad multi-component access.

**“If TLS is enabled, the gateway cannot read the password.”** False. At TLS termination, the gateway can see plaintext.

**“Hashing passwords in the browser and sending the digest is always safer.”** Not automatically. The digest can become a replayable bearer secret if the protocol is poorly designed.

**“We can delete the password after logging it and treat it as unexposed.”** No. Data may already have passed through collectors, replicas, backups, and support systems.

**“Constant-time comparison protects the entire password lifecycle.”** False. Constant-time comparison mitigates one class of timing leak; it does not stop plaintext in logs, RAM, or queues.

**“Protecting passwords in RAM means disabling every debugging tool.”** Not necessarily. Controlled tooling, test data, permissions, retention, and proper redaction can be used; operational balance is required.

**“Wiping one buffer is proof there is no password left in the process.”** False. Copy-creation points, FFI, GC, OS, and testing limits must be understood.

## 23. Checklist for protecting passwords in memory

- [ ] Clearly map points where **plaintext passwords** pass through client, gateway, API, KDF library, and other services.
- [ ] Do not store plaintext passwords in databases, caches, `localStorage`, sessions, jobs/queues, or logs.
- [ ] Use TLS in transit and protect TLS termination components; never record sensitive request bodies at gateways/WAFs.
- [ ] Block password capture from logging, APM, exceptions, support tooling, and crash reporting at the source.
- [ ] Restrict debug/heap dump/core dump permissions, encrypt storage, and enforce appropriate retention.
- [ ] Avoid creating unnecessary password copies when serializing/formatting/normalizing; keep object lifetimes short.
- [ ] Use mutable buffers and best-effort zeroization where ownership contracts are clear, without promising total runtime/OS erasure.
- [ ] Handle cleanup in `finally` or equivalent mechanisms where needed, including failure branches.
- [ ] Understand limitations of Java `String`, Python `str`/`bytes`, JS `string`, Go `string`, and native libraries.
- [ ] Maintain consistent Unicode policy and byte encoding during password creation and verification.
- [ ] Use a dedicated password KDF with unique random salts and benchmarked work factors; never store direct `SHA256(password)`.
- [ ] Do not pass plaintext to workers to rehash later; rehash when the password has just been validly verified if appropriate.
- [ ] Enforce input size limits, pre-KDF rate limits, and concurrent Argon2id/scrypt and queue bounds.
- [ ] Protect pepper (if any), session/refresh tokens, and reset tokens according to their separate secret lifecycles.
- [ ] Ensure conditional credential updates and session revocation on change/reset per policy.
- [ ] Test logs/APM/queues/browsers with fake passwords; never use real passwords for debugging.
- [ ] Test dump/snapshot configuration and access permissions in a controlled environment.
- [ ] Maintain a playbook for cases where plaintext passwords are found in logs/dumps/queues or memory disclosure incidents.

## 24. Self-check questions

1. **What does password hashing protect that zeroization cannot replace?** A KDF with salt and work factor increases the cost of offline hash cracking when database verifiers are leaked.
2. **Why is plaintext still in memory even when the database only stores Argon2id?** The server must receive the user-entered password to create or verify the verifier.
3. **Why is `password = None` not proof that RAM has been wiped?** It only drops one reference; it does not overwrite all copies or runtime memory.
4. **What portion does `bytearray[:] = b"\x00" * n` solve?** Overwriting one specific mutable buffer; it does not erase `bytes` copies or immutable strings.
5. **Does a memory-hard KDF prevent logging a request body containing a password?** No. Those are two separate risks.
6. **Why should raw passwords not be placed in background jobs for hashing?** Queues may persist to disk, retry, back up, and extend plaintext lifetime.
7. **Why is handling `getPassword()` with `char[]` in Java helpful yet insufficient?** The array can be overwritten; copies in UI/JVM/libraries may still persist.
8. **Can the browser erase all password strings from RAM using `Uint8Array.fill(0)`?** No; it only overwrites that specific array, not DOM/JS strings or copies inside the browser.
9. **Why must TLS termination also be considered?** A gateway at the decryption point can see plaintext requests and inadvertently log them.
10. **If a pepper lives in a secret manager, can it leak when the application uses it?** Possibly, depending on how the key is exported and process memory read access; a secret manager does not automatically protect application RAM.
11. **Why is limiting KDF concurrency related to protecting secrets in memory?** It limits the number of requests and memory regions holding data concurrently, while reducing DoS/OOM risk.
12. **What does a test showing a `bytearray` was zeroed prove?** Only that that buffer was overwritten under test conditions; it does not prove all copies of the password disappeared.
13. **If a plaintext password leaked in logs, is simply rehashing the same password sufficient?** No. You must evaluate forcing a secret change, revoking sessions, and appropriate incident response.

**Key takeaway:** Protecting **passwords in memory** means minimizing **lifetime, number of copies, and number of components that can access plaintext**, while blocking leak paths such as **logs, APM, queues, heap snapshots, core dumps, and client-side XSS**. Wiping buffers is a **best-effort** measure, not an absolute guarantee across every runtime. After using the secret, store only the **password verifier** created with **Argon2id, bcrypt, scrypt, or PBKDF2 using an appropriate salt and work factor**, paired with rate limiting, session management, access control, and incident response procedures.
