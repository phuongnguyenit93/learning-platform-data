# Memory Clearing: Reducing the Lifetime of Secrets in Memory

## 1. What is memory clearing and what problem does it solve?

**Memory clearing** is the process of actively invalidating or overwriting **memory contents that hold secrets** once the application no longer needs them. In security, intentional overwriting is commonly called **zeroization**, **secure wipe**, or **explicit memory clearing**. For example, writing `0x00` bytes over the RAM region holding a newly received password before returning that buffer to the memory allocator.

The goal is to **reduce the duration and number of locations where a secret remains readable**, thereby lowering part of the risk if an adversary obtains a heap dump, crash dump, reused memory region, or exploits a memory-read vulnerability. This is a **mitigation control**, not a guarantee that all copies of the secret vanish.

The **“Memory clearing”** lesson belongs to the **Secrets and Memory** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, cost tuning, hash upgrades, and login protection. In that context, memory clearing helps limit the lifetime of **cleartext passwords, peppers, HMAC keys, TOTP seeds, and recovery tokens** as they pass through program memory.

After this lesson, you can:

- Distinguish **memory deallocation, dropping references, garbage collection**, and **intentional secret overwriting**.
- Explain the threat model, what zeroization accomplishes, and which copies it does **not** control.
- Avoid having the compiler optimize away clearing instructions; choose appropriate primitives such as `sodium_memzero`, `explicit_bzero`, or equivalent APIs.
- Understand limitations when working with Python, Java, JavaScript, Rust, and cryptographic libraries.
- Design the flow receive password → KDF verify → clear temporary buffers → session decision with short lifespans.
- Test clearing behavior on success, failure, exception, and concurrent multi-request paths.

## 2. What kinds of secrets appear in RAM?

An authentication application holds more than just a password being typed. There are multiple secret types with different lifespans:

| Data | Example locations | Purpose | Handling characteristics |
| --- | --- | --- | --- |
| **Cleartext password** | Request body, form handler, pre-KDF buffer. | Checking password hash or creating a new hash. | Minimize lifetime; avoid storing/logging/copying; wipe controllable buffers after use. |
| **Intermediate password KDF input** | UTF-8 bytes, native buffer, FFI wrapper. | Input to Argon2id/bcrypt/scrypt/PBKDF2. | Determine whether the library copies and clears memory. |
| **Pepper / HMAC key** | Worker memory after retrieval from KMS/secret manager. | Extra verifier protection or computing token digests. | Manage key lifecycle, restrict access, rotate; cannot wipe while still needed to serve requests. |
| **TOTP seed / authenticator secret** | MFA service and database values decrypted into RAM. | Verifying OTP codes. | Decrypt only when needed, restrict privileges, and wipe controllable buffers. |
| **Recovery/reset token** | Reset link, request body, recovery transaction. | Authorizing bounded recovery actions. | Scope/TTL/single-use, never log, reduce copies. |
| **Session/access/refresh token** | Cookie parser, token signer, cache. | Maintaining authenticated sessions. | Never treat memory clearing as a replacement for TTL, rotation, and token revocation. |
| **Salt and password hash record** | Record stored in database, verifier. | Verifying passwords using stored parameters. | Salt **need not be secret**; hash record remains sensitive data to protect. |

**A classification rule:** not every byte near a password needs identical treatment. Salt is a public value in a password hash record, whereas **cleartext passwords and peppers** are secrets. Trying to “wipe everything” can complicate the application without much benefit if logging pipelines still capture full requests.

## 3. Threat model and protection scope

Suppose a service just received a user's password, performed Argon2id verification, and returned the result. An adversary might:

1. Exploit a **memory-read bug** in a running process.
2. Access a **core dump or heap snapshot** created by an incident or debug session.
3. Extract data from **swap, hibernation, crash-report infrastructure**, or misconfigured virtualization environments.
4. Abuse **logging, tracing, serialization, or exception messages** to read the secret even before memory clearing happens.
5. Hold privileges equivalent to the service account and read **live memory**, even if the application retains the secret briefly.

For some scenarios, shortening how long a secret stays in memory is useful. However, if an adversary already controls the process **right while the password is in use**, later zeroization **cannot make the attacker unsee bytes already read**.

```mermaid
flowchart TD
    A["TLS / request containing password"] --> B["Framework parses body, creates variables and buffers"]
    B --> C["Application validates input"]
    C --> D["KDF verifier uses password"]
    D --> E["Wipe buffers controlled by application"]
    E --> F["Free buffers / end request"]
    B --> G["Possible copies in strings, parser, proxy"]
    D --> H["Possible copies in native library, FFI, registers"]
    G --> I["Not guaranteed erased by wipe at E"]
    H --> I
    B --> J["Logs, traces, dumps, swap if misconfigured"]
    J --> I
```

**Critical boundary:** wiping a buffer **only** erases the specific bytes in that buffer, at the time of wiping, under the environment's memory semantics. It cannot hunt down every copy in other processes, proxy RAM, CPU registers, runtime caches, or snapshots already written to disk.

### What does memory clearing help with?

- Reduces the likelihood a password lingers in memory that is no longer used but not yet overwritten.
- Mitigates certain information disclosures via reused heap/stack memory or core dumps captured **after** wiping.
- Establishes an explicit lifecycle contract: the secret exists only within a controlled scope.
- Complements process protections, dump management, least privilege, and library security.

### What does memory clearing not solve?

- Does not remove a secret already **printed to logs, shipped to telemetry, or sent to an adversary**.
- Does not erase **immutable copies** elsewhere just by wiping the current buffer.
- Does not make leaked database password hashes harder to guess; that is the role of the KDF, salt, and work factor.
- Does not defend against an attacker able to read memory **while the secret is actively being processed**.
- Does not inherently remove data already written to swap, backups, core dumps, snapshots, or other devices.

## 4. Four operations very easily confused

| Operation | What normally happens | Proves the secret was overwritten? |
| --- | --- | --- |
| `reference = null`, `del variable` | Drops reference; object may be freed later. | **No**. Old contents may remain in memory. |
| `free(pointer)` / `delete object` | Returns memory ownership to allocator or runtime. | **No** by default; buffer may simply be reallocated. |
| Garbage collection (GC) | Reclaims unreachable objects when the runtime decides. | **No**; timing is nondeterministic, sometimes creates extra copies while moving objects. |
| Plain `memset(ptr, 0, n)` | Intends to write zeros to buffer. | **Uncertain** if compiler sees the write has no observable effect and optimizes it away. |
| **Explicit secure wipe** | Uses a primitive designed so the compiler does not eliminate the write. | Offers stronger assurance for the **specified region**, not copies outside it. |

A common C example:

```c
/* INCORRECT EXAMPLE FOR GUARANTEEING ZEROIZATION */
void handle_secret(void) {
    char secret[64];
    /* ... fill and use secret ... */
    memset(secret, 0, sizeof secret);
    /* secret is never read again */
}
```

If the compiler determines `secret` is never read after `memset`, it can treat the clearing write as a **dead store** and eliminate it. That is why seeing `memset` in source code does not justify concluding the data was definitely overwritten.

**Do not slap `volatile` around arbitrarily and assume the problem is solved.** Compilers/ABIs/platforms have varying rules; choose a vetted dedicated wipe API rather than homemade bitwise tricks, inline assembly, or hashing the buffer.

## 5. Erasing secrets in native languages: C/C++

### Choose a primitive designed not to be optimized away

| API / library | Meaning | Notes |
| --- | --- | --- |
| `sodium_memzero(ptr, len)` from libsodium | Security-oriented buffer clearing, preventing compiler elimination. | Use only with valid pointers and accurate byte counts; verify allocation/ownership. |
| `explicit_bzero(ptr, len)` | Intentional zero-writing API on certain POSIX/BSD/Linux systems. | **Not** universal C standard; check platform/libc. |
| `SecureZeroMemory(ptr, len)` (Windows) | Memory-clearing primitive designed to prevent certain dead-store optimizations. | Applies only to specified memory; does not address copies outside the buffer. |
| `memset_s` (if platform supports) | Optional Annex K function with semantics tied to memory clearing. | **Not** available by default on all compilers/libc; check bounds and return value. |
| Crypto library secret-management APIs | May combine guarded allocation and wiping on free. | Read documentation for your exact library version; do not assume every KDF wipes inputs itself. |

**Note:** even wipe APIs protected against compiler elimination do not guarantee clearing **registers**, copies on other stack frames, previously swapped data, or copies created by other libraries. This is a key limitation explicitly noted in `explicit_bzero` documentation.

### C example with libsodium

This snippet shows a sensitive buffer owned by the **caller**. It neither reads passwords from real sources nor implements login:

```c
#include <sodium.h>
#include <stddef.h>
#include <stdbool.h>

/* Hypothetical application functions; unimplemented in this example. */
extern bool load_secret_into(unsigned char *dst, size_t capacity);
extern bool use_secret_safely(const unsigned char *src, size_t length);

bool run_one_sensitive_operation(void) {
    if (sodium_init() < 0) {
        return false;
    }

    unsigned char secret[64] = {0};
    bool ok = false;

    /* Even if loading fails, still go through the wipe path. */
    if (load_secret_into(secret, sizeof secret)) {
        ok = use_secret_safely(secret, sizeof secret);
    }

    sodium_memzero(secret, sizeof secret);
    return ok;
}
```

Key takeaways:

1. The buffer must be **writable**, and `length` must reflect the exact allocated byte count.
2. Whether the secret operation succeeds or fails, the exit path calls `sodium_memzero`.
3. No early `return` bypasses wiping; C++ can use RAII to clean up on exceptions.
4. `load_secret_into` and `use_secret_safely` are **hypothetical interfaces**, not libsodium functions. Production code must trace where secrets come from, where copies occur, and actual secret lengths.
5. This example uses a stack buffer and **does not** guarantee that copies in the input source, callee, KDF library, or registers have vanished.

### Guarded allocators and protected memory

Some libraries provide **guarded/secure memory allocation**, such as `sodium_malloc`/`sodium_free`. Guarded regions can use guard pages/canaries and attempt to reduce swap exposure. However:

- `mlock`/`VirtualLock` can fail due to permissions, locked-memory limits, and OS settings.
- Not every environment succeeds at locking pages; check **return values** and explicitly decide policy when locking fails.
- Page locking does not stop reads by sufficiently privileged processes or same-process memory-read bugs.
- A secure allocator protects only **the buffers it manages**; if the application calls `strdup`, `std::string`, or copies into another library, unprotected copies may arise.
- Some guarded allocation APIs wipe on free per library contract, yet you **must not generalize** that standard `free` behaves similarly.

The goal is limiting **the set of copies and lifetime**, rather than slapping on a “secure memory” label and neglecting other controls.

## 6. Rust: ownership and `zeroize`

Rust manages memory ownership better than several C/C++ patterns, yet **ownership is not synonymous with secure erase**. When a `Vec<u8>` leaves scope, its memory is freed; without explicit zeroization, the old bytes are not necessarily overwritten.

The `zeroize` crate provides a trait to clear sensitive values. The `Zeroizing<T>` type applies zeroization on scope exit via `Drop`.

```rust
use zeroize::Zeroizing;

// The two functions below are hypothetical application interfaces.
fn acquire_secret_bytes() -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    todo!("read through a controlled sensitive-input path")
}

fn consume_secret(_secret: &[u8]) -> Result<(), Box<dyn std::error::Error>> {
    todo!("call the audited cryptographic operation")
}

fn handle_secret() -> Result<(), Box<dyn std::error::Error>> {
    let secret = Zeroizing::new(acquire_secret_bytes()?);
    consume_secret(secret.as_slice())?;
    Ok(()) // Zeroizing<T> performs zeroization on Drop.
}
```

**This illustrates the scope/Drop mechanism**, without implementing input handling or cryptographic operations. In real applications:

- Evaluate precisely which types implement `Zeroize`, how `Drop` behaves on panic, and limits during abrupt process termination.
- Avoid accidentally creating unwrapped `String` or `Vec` copies; those copies will not be cleared by an outer `Zeroizing<T>`.
- If a library takes `&str`/FFI or creates native-side copies, the wrapper lacks authority to clear internal memory.
- Since the compiler may hold data in registers, `zeroize` still does not mean clearing every trace in the CPU/OS.
- Keep sensitive data out of `Debug`/`Display`, panic messages, traces, and logs.

Verify specific crates/libraries for the **exact version in use**, instead of claiming absolute erasure guarantees in all cases.

## 7. Python: `bytearray` is only best-effort mitigation

In Python, `str` and `bytes` are **immutable**. A password string produced by an HTTP parser, `input()`, or web framework resides in runtime memory that the application **cannot overwrite directly by mutating a variable**.

Incorrect example:

```python
password = "sensitive-demo-only"
password = None   # Drops reference only; does not guarantee RAM is erased.

raw = b"sensitive-demo-only"
del raw           # Does not guarantee old bytes vanish from the heap.
```

If the secret is genuinely held **in a mutable buffer** managed by code, that buffer can be overwritten in `finally`:

```python
import secrets


def best_effort_clear(buffer: bytearray) -> None:
    if type(buffer) is not bytearray:
        raise TypeError("expected_bytearray")
    buffer[:] = b"\x00" * len(buffer)


def demonstrate_limited_wipe() -> None:
    # 32 simulated secret bytes generated for demo, not a user password.
    # secrets.token_bytes() creates temporary immutable bytes: an example
    # showing a Python wrapper does NOT control every copy.
    secret = bytearray(secrets.token_bytes(32))
    try:
        view = memoryview(secret)
        # In a real app, pass view to an evaluated API guaranteed not to
        # retain or copy data beyond scope.
        assert len(view) == 32
        view.release()
    finally:
        best_effort_clear(secret)
        assert all(value == 0 for value in secret)  # Checks only this buffer.
```

**Key points:**

- `bytearray` lets you overwrite the **byte region it owns**, yet Python and native libraries may have created temporary copies, object headers, conversion copies, or register values.
- `bytes(secret)`, `secret.decode()`, `str(secret)`, and `repr(secret)` can produce immutable copies or informative strings; avoid them when unnecessary.
- `memoryview` can grant access to the same buffer without copying at view creation, though the receiving library may still copy; read the API contract.
- The `assert` in the example checks only **the application-controlled buffer**. It does not prove no copies remain elsewhere.
- If strong memory-erasure assurances are required, consider native libraries with secure buffer APIs and real FFI audits; Python itself offers no end-to-end zeroization guarantee for arbitrary `str`/KDF inputs.

### For password KDFs written in Python

Most KDF APIs (such as `argon2-cffi`, `hashlib.scrypt`, or PBKDF2 wrappers) take `str` or `bytes` and may need to cross the Python/native boundary. Therefore, never claim:

> “Calling `del password` after `verify()` means the password was erased from RAM.”

What you can reasonably commit to is **narrowing scope**, no logging/password caching, limiting copies before calling the verifier, wiping owned mutable buffers, and relying on library documentation/audits for internal memory.

## 8. Java, JavaScript, and Node.js: understanding erasure scope

### Java: `char[]` versus `String`

A password in Java held as `char[]` can be cleared with `Arrays.fill`. Example:

```java
import java.util.Arrays;

class SecretScopeDemo {
    static void usePassword(char[] password) {
        // Pseudocode: call an evaluated verifier/encoder.
        // Never create String(password) just for convenient logging.
    }

    static void handle(char[] password) {
        try {
            usePassword(password);
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

`String` is immutable and may be retained/copied by the runtime's memory management. If a secret has already been converted to `String`, **clearing the original `char[]` does not clear the `String`**. Likewise, encoders, `ByteBuffer`, JNI, or hashing libraries may allocate temporary byte arrays. `char[]` is only **one risk-reduction measure** when APIs permit buffer control, not a system-wide guarantee.

### Browser: `Uint8Array.fill(0)`

```javascript
const secretBytes = crypto.getRandomValues(new Uint8Array(32));
try {
  // Use with Web Crypto or an API with a clear secret-handling contract.
  // Never convert secretBytes to a string, log, or telemetry.
} finally {
  secretBytes.fill(0);
}
```

`fill(0)` writes to that `Uint8Array` itself; **it does not erase** password strings in input fields, framework state, the clipboard, Web Crypto internal buffers, extensions, or already-created `ArrayBuffer` copies. In web apps, preventing XSS, restricting third-party scripts, and excluding forms from session replay can be **more important** than clearing one array after use.

### Node.js: `Buffer.fill(0)`

```javascript
import { randomBytes } from "node:crypto";

const secret = randomBytes(32); // Demo token, not a real password.
try {
  // Process with an API whose ownership and copy semantics have been verified.
} finally {
  secret.fill(0); // Zeros this Buffer.
}
```

Never use `Buffer.allocUnsafe` to hold secrets unless you thoroughly understand and control **initializing the entire region** before use; uninitialized regions may contain leftover data. `Buffer.from(...)`, `toString()`, JSON conversion, or some slicing/copying operations can allocate copies. Memory-sharing behavior of `slice`/`subarray` depends on the type/API and version, so **verify empirically** rather than assuming every view is a copy or vice versa.

**GC is not a secret-erasure tool.** For Java/JS/Python, treat wiping mutable buffers as best-effort, while primary defenses remain **keeping data short-lived, avoiding copies, and preventing adversaries from reading the process**.

## 9. Locked memory, swap, dumps, and snapshots

Many incidents do not occur directly in a live heap during a request:

| Surface | How can a secret enter it? | Risk-reduction measures |
| --- | --- | --- |
| **Swap/pagefile** | Memory pages moved from RAM to disk. | Evaluate memory locking, encrypted swap, OS config; do not assume `mlock` always succeeds. |
| **Hibernation** | OS saves RAM state to storage. | Evaluate disk/hibernation encryption policies, deployment environment, and threat model. |
| **Core dump/crash dump** | Runtime/OS creates snapshot on failure. | Restrict permissions, disable or constrain dumps on sensitive processes where appropriate, protect retention. |
| **Heap profiler/APM** | Observability tools capture objects/stacks/local variables. | Restrict payload/locals capture, enforce permissions, and filter sensitive data. |
| **VM/container snapshot** | Infrastructure copies machine state. | Protect snapshots and keys, restrict admin privileges, delete per procedure. |
| **Clipboard/autofill** | Password copied from UI into another app's memory. | Guide password manager usage and appropriate clipboard handling; never promise the clipboard is always cleared. |
| **Proxy/WAF/TLS termination** | Intermediary handles plaintext after TLS decryption. | Restrict logging/body capture and process permissions at every TLS termination point. |

### What is memory locking?

`mlock` (POSIX) or `VirtualLock` (Windows) can ask the OS to **keep a region of memory pages resident in RAM** instead of swapping under specific conditions. This is useful when a long-term key must stay in memory.

However:

- Not every service has sufficient privileges or memory-lock quota.
- Locking **too much memory** can hurt operations and create RAM-exhaustion risks.
- Does not stop root/debuggers with sufficient privileges from reading the process, nor replace core dump protections.
- Page locking does not mean copies on the stack, in libraries, or in shared buffers are also locked.
- On unlock/free, verify the library's wipe contract rather than assuming the OS clears contents for you.

**A layered policy fits best:** for short-lived per-request passwords, prioritize narrow scope and zero logging; for longer-lived peppers/private keys, use secure allocation, process isolation, memory locking, and a secret manager per risk assessment.

## 10. Designing password lifecycles in the login flow

Password workflows are where memory clearing often goes wrong because frameworks ingest the **request body** before application code controls variables:

```text
Browser/Client (password)
      |
      v
TLS endpoint, request parser, middleware
      |
      v
Validate type + bytes + rate limit
      |
      v
Find account + read password hash record
      |
      v
Password KDF verify (Argon2id / scrypt / bcrypt / PBKDF2)
      |
      +--> Wipe temporary input buffers under application ownership
      |
      v
Password matched? -> MFA / account policy -> session decision
```

### Critical decisions

1. **Never store or log request bodies** at the API gateway, reverse proxy, framework exception handler, APM, or error tracker.
2. **Validate length/format before the KDF** to prevent huge payloads from spiking resources; never arbitrarily `trim` or modify passwords, as that changes the secret.
3. **Cap concurrent KDF runs** to curb CPU/RAM load. Argon2id and scrypt carry high memory costs; demanding wipes does not make the KDF cheaper.
4. **Verify** with the password hash record's salt/algorithm/cost; **never** generate a new hash with a new salt to compare directly.
5. If **rehashing** is needed, use the freshly verified original password **before wiping it** to create a record with a new salt; update conditionally/CAS to avoid overwriting concurrent changes.
6. Across all branches—**mismatch, match, record error, or exception**—release/wipe application-owned buffers as early as appropriate.
7. **A correct password is not yet a full session** when MFA is required. Never stash plaintext passwords in pending MFA or session state for later reuse.

### A lifecycle management approach

```mermaid
flowchart TD
    A["Receive password into application-controlled region"] --> B["Validate + block capture/logging"]
    B --> C["KDF verify against stored record"]
    C --> D{"Password matches?"}
    D -- "No" --> E["Record failure metadata, secret-free"]
    D -- "Yes" --> F{"Immediate rehash needed per policy?"}
    F -- "Yes" --> G["Compute new hash from available plaintext, fresh salt"]
    F -- "No" --> H["Plaintext no longer needed"]
    G --> H
    E --> I["Wipe app-owned buffers"]
    H --> I
    I --> J["End password stage; MFA and session decision"]
```

This diagram illustrates **lifecycle intent**. In practice, immutable `str` variables, framework parsers, or KDF libraries may already have made copies, so you cannot claim the diagram guarantees erasing all plaintext from the machine.

### KDFs, salts, and sensitive memory

- **Argon2id** uses working memory per `m`, iterations `t`, and parallelism `p`. Data in the scratch area can depend on the password; whether the library handles and wipes internal memory must be evaluated by implementation/version rather than inferred from “memory-hard.”
- **scrypt** likewise uses working memory and `N,r,p` parameters; resource and memory management are separate from clearing password inputs.
- **bcrypt** and **PBKDF2** have their own buffers/encodings and library behaviors. Never manually mutate binary/string inputs improperly while trying to erase a password.
- **Salt** is an independent value usually stored with the hash; it need not be hidden like a plaintext password. **Pepper** is a secret requiring its own lifecycle, usually managed via KMS/secret manager.
- Higher work factors do not make holding secrets in RAM longer safe; perform **load benchmarking and memory budgeting** alongside your threat model.

## 11. Memory clearing in password change, recovery, and MFA flows

### During password change

A single request may contain the **current password, new password, and confirmation field**. The system risks allocating **multiple copies** during validation:

1. Accept only genuinely needed fields and bound the request body; never log the DTO.
2. Verify authorization to change the password (reauthentication/MFA) per policy.
3. Check the new password against blocklists/history via appropriate verifiers; avoid retaining candidates and avoid auxiliary fast SHA-256 tied to the user.
4. Generate the new password hash with current KDF/cost and a fresh salt.
5. Commit conditionally with versioning, apply session policy, and notify securely.
6. Clear **controllable mutable buffers** for old password, new password, and confirmation in `finally`; do not promise clearing framework-created immutable strings.

Specifically: if the new password is used for both a **history check** and a **new hash**, do not wipe it **before** both operations finish; avoid having to re-fetch, duplicate, or temporarily cache it in the session.

### During account recovery

Recovery codes, reset tokens, and OTPs are **authentication secrets** whose copies also need limiting. Yet preventing account takeover still depends on **sufficient entropy, scope, TTL, single-use consumption, and rate limiting**. Wiping a code in memory cannot invalidate a token already leaked in logs or a snapshot sent to a third party.

### During MFA handling

A TOTP seed or HMAC key may need to enter RAM for verification. In applications supporting FIDO2/WebAuthn, the authenticator's private key **should never appear on the server**; the server primarily holds the public key and verifies assertions per the protocol. Clearly distinguish these two architectures so you do not misapply storage/wiping designs to a shared secret that does not exist.

## 12. What happens on exceptions, timeouts, or process death?

Common situation:

```text
receive secret -> call crypto library -> exception -> return 500
```

If wiping appears only after the library call, exceptions can skip cleanup. Designs must clean up via `finally`/defer/RAII/Drop:

| Mechanism | Example | Things to remember |
| --- | --- | --- |
| **C/C++** | Cleanup labels, RAII/destructors using secure wipe primitives. | Avoid early returns; account for exceptions/`longjmp` and ownership. |
| **Rust** | `Zeroizing<T>`/Drop per crate contract. | Not guaranteed if process aborts/terminates or secret was copied. |
| **Python** | `try ... finally` on `bytearray`. | Cannot zeroize arbitrary `str`/immutable bytes held by runtime. |
| **Java** | `try ... finally` + `Arrays.fill(char[], '\0')`. | Libraries may allocate `String`/`byte[]` copies; GC does not guarantee erasure. |
| **JS/Node** | `try ... finally` + `Uint8Array.fill(0)`/`Buffer.fill(0)`. | Copies, strings, engine heap, and browser extensions lie outside that buffer. |

**No cleanup handler is guaranteed to run** if the process is killed abruptly, power fails, the kernel panics, or termination skips stack unwinding. That is why OS dump/swap protections, permissions, and short secret retention remain necessary.

### Async and worker pools

In asynchronous processing, a secret can inadvertently be retained through:

- Closures/callbacks capturing the password variable.
- Job queues containing cleartext password payloads.
- Futures/promises outliving the request.
- Retry middleware storing full request bodies.
- Trace spans, profilers, or support tooling capturing function arguments.

**Prefer using secrets in narrow scopes** and avoid passing them through distributed queues; if unavoidable, build a dedicated secret transport/storage design with encryption, TTL, access control, and revocation rather than assuming worker-side memory clearing suffices.

## 13. Testing and verification evidence

Memory clearing is harder to test than ordinary transformations because the objective is **reducing the presence of sensitive data**, while tests observe only part of memory.

### Unit tests: verify the exact buffer was cleared

For Python `bytearray` in the examples:

```python
import pytest


def test_best_effort_clear_overwrites_owned_buffer():
    owned = bytearray(b"DEMO-NOT-A-REAL-SECRET")
    best_effort_clear(owned)
    assert len(owned) == len(b"DEMO-NOT-A-REAL-SECRET")
    assert all(byte == 0 for byte in owned)


def test_best_effort_clear_rejects_immutable():
    with pytest.raises(TypeError):
        best_effort_clear(b"DEMO-IMMUTABLE-INPUT")
```

These tests **do not prove** Python erased every copy. The `b"DEMO-NOT-A-REAL-SECRET"` literal in source is just a fake canary for verification and that literal still sits in the program; **never use real user data** to construct test vectors.

### Integration tests along failure paths

| Scenario | What to verify |
| --- | --- |
| Successful password verify | Application-owned buffer is cleared after last use. |
| Wrong password | Wipe executes even when returning generic error and updating rate limits. |
| KDF raises exception | `finally`/RAII/Drop still cleans controllable buffers. |
| Rehash triggered | Password lives long enough for valid rehash, then is wiped; never cached in pending MFA. |
| Request cancelled/timed out | Coroutines/jobs do not hold secrets indefinitely; cleanup runs where supported by environment. |
| Two concurrent requests | Never share writable buffers so one request wipes another's secret. |
| Debug logging/APM enabled in test env | No canary secret in logs, traces, event payloads, or authorized crash reports. |
| Service creates core/heap dump in controlled test | Document what data may remain; verify access control/dump policy. |
| Token/pepper rotation | Old process-owned buffers/keys are revoked/cleared as feasible; system stops using invalidated keys. |

**Never search for real user passwords in production heap dumps** just to prove zeroization. If dump testing is mandatory, run it in an isolated environment with fake secrets, restrict access, and treat artifacts as sensitive data.

### Claims to avoid in test reports

- “Called `free()`, so the secret is no longer in RAM.”
- “`del password` proves Python erased the password.”
- “`sodium_memzero` guarantees every copy on the machine disappeared.”
- “No canary found in one heap dump means no other copies exist.”
- “Using Argon2id means we don't need to worry about plaintext in memory.”

A more accurate statement: **“Successfully overwrote application-controlled buffer X via API Y; restricted logs/dumps; copies in the runtime, OS, and other libraries remain within residual risk.”**

## 14. Common mistakes

| Mistake | Harm | Appropriate practice |
| --- | --- | --- |
| Only calling `del`/`free` on objects holding passwords. | Contents may still sit on the heap/stack. | Use secure wipe on controllable mutable buffers before freeing. |
| Only using `memset` and trusting the compiler keeps it. | Instruction may be removed by dead-store elimination. | Use an intentional erase API tested for your compiler/platform. |
| Rolling homemade `volatile` as an “absolute guarantee.” | May fail to address registers/copies and differs across ABIs. | Prefer vetted library/platform primitives. |
| Wiping one `bytearray` after creating multiple `str` and `bytes`. | Immutable copies persist. | Cut copies right at input parsers/APIs; understand runtime limits. |
| Wiping buffers **before** the KDF library finishes. | KDF reads mutated data; false mismatches or races. | Tie lifetime strictly, clean up after last use in `finally`, never share mutable buffers casually. |
| Skipping wipe on exceptions or timeouts. | Secrets linger longer than expected. | `finally`, RAII, or `Drop`, tested on error branches. |
| Thinking GC is secure erase. | GC offers no overwrite guarantee and can copy objects. | Use short scopes, mutable buffers, and proper primitives where possible. |
| Enabling uncontrolled heap dumps/APM locals capture in prod. | Secrets can enter long-term storage systems. | Limit dump/payload capture, access control, and retention. |
| Treating `mlock` as blocking root or in-process attackers. | Memory locking mainly targets swap, not direct memory reads. | Harden OS/process, enforce permissions, separate roles, shorten lifetimes. |
| Forgetting to check `mlock`/`VirtualLock` errors. | System assumes pages are locked when they are not. | Handle return codes and explicit fail/degrade policies. |
| Sharing one buffer across two requests to save copies. | Races, data corruption, and cross-account exposure. | Explicit ownership; never share mutable secrets across requests. |
| Caching pepper forever in a global and thinking password wipes suffice. | Long-lived keys have huge blast radius on process compromise. | Secret manager, least privilege, secure memory per risk, and rotation. |
| Writing new password to session to rehash after MFA. | Prolongs plaintext, easy leak via store/dump. | Rehash in appropriate scope or design flow without long-lived plaintext. |
| Thinking salts need wiping like passwords. | Wastes effort on non-secret data while missing password logs. | Classify secrets properly; prioritize cleartext passwords, peppers, tokens, seeds. |
| Checking only “buffer is all zeros” and concluding no leaks. | Test misses parsers, libraries, dumps, swap. | Combine API tests, threat modeling, and operational controls. |

## 15. Practical scenarios

**Scenario A — C service uses `memset` after Argon2id verify.** The dev team believes RAM is definitely cleared because the code calls `memset(password, 0, len)`.

*Analysis:* The compiler may eliminate writes that are never read afterward. Use a supported primitive like `sodium_memzero`, `explicit_bzero`, or equivalent, and still audit framework/KDF copies.

**Scenario B — Python stores password in `str`, then assigns `None`.** Code finishes the request and logs “password erased.”

*Analysis:* Reassigning only drops a reference; `str` is immutable and GC makes no secure-wipe promise. Shorten lifetimes, avoid copies, do not log, wipe any mutable buffers truly controlled by the app, and document residual risk.

**Scenario C — Node.js uses `Buffer.fill(0)` after already calling `toString()`.** The password was converted to a string to pass into a hashing library, then the original buffer was wiped.

*Analysis:* The string can remain in JS engine memory. `Buffer.fill(0)` does not clear strings. Check what input types the hashing API accepts, avoid unnecessary conversions, and never claim absolute erasure.

**Scenario D — Rehash runs asynchronously after MFA.** The application stores cleartext password in `pending_mfa` in cache for 10 minutes waiting for MFA before rehashing.

*Analysis:* This prolongs and duplicates the secret, risking leaks via cache or dumps. Redesign where rehashing happens or store only non-sensitive state; memory clearing on the first request is no cure if plaintext sits in cache.

**Scenario E — Trying to `mlock` all Argon2id regions.** The service page-locks several GiB of RAM across concurrent requests and begins running out of memory.

*Analysis:* Argon2id memory-hardness and protecting secrets in RAM are two separate problems. Do not lock entire working memory regions without justification and budget. Prioritize KDF concurrency limits, process/dump protections, and secure-memory policies for secrets that truly need them.

**Scenario F — Production heap profiler captures local variables.** An APM snapshot contains a `password` field from a request handler despite a `finally` buffer wipe.

*Analysis:* The snapshot ran **before** the wipe or captured another copy. Restrict payload/locals capture, access rights, and retention; treat the exposed snapshot as a secret incident rather than only patching RAM-wiping code.

**Scenario G — Pepper decrypted into a global string.** Every worker holds the pepper in a string variable for the entire process lifetime; the system focuses solely on wiping candidate passwords.

*Analysis:* Pepper is a long-lived secret needing restricted access, secret manager/KMS, rotation planning, and consideration of secure allocation/process isolation. You cannot simply wipe the pepper between every request if it is still needed, but you can version keys, reduce how many processes hold the secret, and clear expired keys.

**Scenario H — Recovery token generated securely, yet full URL logged.** Engineers wipe the token variable right after sending email, while the reverse proxy logged the reset URL.

*Analysis:* Wiping the buffer has no effect on copies already in logs. Strip tokens from query/access logs, reduce referrer leakage, enforce token TTL/single-use, and respond by revoking exposed tokens.

### Memory-clearing implementation checklist

- [ ] Identify which secrets are **truly sensitive**: cleartext passwords, peppers, private keys, OTP seeds, reset tokens, and session tokens.
- [ ] Map secret flows across frontend, gateway, framework, application, KDF/FFI, and telemetry.
- [ ] Keep secret lifetimes as short as possible; never cache passwords in sessions, queues, or pending MFA.
- [ ] Use writable buffers with clear ownership where feasible; avoid unnecessary string/byte copies.
- [ ] In C/C++, use supported explicit wipe primitives, not just ordinary `memset`.
- [ ] In Rust, use types that zeroize on `Drop` and check copies/FFI.
- [ ] In Python/Java/JS, understand that wiping mutable buffers is only **mitigation**, not a guarantee against all immutable/GC copies.
- [ ] Ensure cleanup runs on success, failure, timeout, and exception paths whenever the runtime can run cleanup.
- [ ] Never wipe before last use; never share mutable secret buffers across requests.
- [ ] Evaluate `mlock`/`VirtualLock`, memory allocators, pagefiles/swap, hibernation, and their limits.
- [ ] Control core/heap dumps, debuggers, APM, error trackers, logs, and infrastructure snapshots.
- [ ] For password KDFs, verify against old hash/salt/cost; rehash from newly verified plaintext before wiping using a fresh salt.
- [ ] Never treat zeroization as a replacement for Argon2id/scrypt/bcrypt/PBKDF2, MFA, rate limits, and database protection.
- [ ] Test buffer wipes, exception branches, FFI/copy semantics, and canary secrets in logs in an isolated environment.
- [ ] Report assurance scope honestly: **which buffers were cleared, which copies remain uncontrolled, and what residual risks exist**.

## 16. Summary

**Memory clearing is neither “setting a variable to null” nor a guarantee that every trace of a secret vanishes.** More reliable zeroization requires **writable memory, primitives not eliminated by compiler optimizations, explicit ownership, and cleanup across all controllable branches**. Even when those conditions are met, copies in immutable strings, native libraries, registers, dumps, swap, or other processes still require separate evaluation.

In password systems, effective defense **combines multiple layers**: use an appropriate password KDF (Argon2id, scrypt, bcrypt, PBKDF2) with benchmarked salt and cost; hold plaintext passwords only within the necessary verification scope; limit copies, logs, and dumps; wipe application-owned buffers; protect peppers/tokens/MFA secrets under separate lifecycles; and maintain rate limits, MFA, session security, and secure recovery workflows.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDFs, salts, peppers, and hash upgrades.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycles, access restrictions, logging, and rotation.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — sensitive data that should never enter logs.
- MITRE, [CWE-14: Compiler Removal of Code to Clear Buffers](https://cwe.mitre.org/data/definitions/14.html) — compiler optimization removing clearing instructions.
- MITRE, [CWE-244: Improper Clearing of Heap Memory Before Release](https://cwe.mitre.org/data/definitions/244.html) — risks when freeing heaps holding secrets.
- Libsodium, [Secure memory](https://doc.libsodium.org/memory_management) — `sodium_memzero`, guarded allocation, and memory locking.
- Linux man-pages, [explicit_bzero(3)](https://man7.org/linux/man-pages/man3/bzero.3.html) — buffer clearing and limits regarding registers/copies.
- Rust, [zeroize crate](https://docs.rs/zeroize/latest/zeroize/) — scoped zeroization and `Zeroizing<T>`.
- Microsoft, [SecureZeroMemory](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/legacy/aa366877(v=vs.85)) — overwriting memory regions on Windows.
- Python, [Memory management / Data model](https://docs.python.org/3/reference/datamodel.html) — object semantics and lifecycle control limits.
