# Test memory dump

A security team wants to confirm that the login service does not leave passwords, password verifiers, or authentication secrets lingering in memory after a request finishes. The team creates a test account with a synthetic password, runs a login in an isolated environment, captures process dumps at specific checkpoints, and inspects readable memory regions. The results detect residual passwords in request buffers, string objects, stacks, heaps, exceptions, log contexts, or native KDF memory.

A **memory dump** is a snapshot of a process's or system's memory contents at a point in time. Depending on the tool, it can capture stacks, heaps, memory mappings, registers, thread states, runtime objects, native allocations, and decrypted in-RAM data. Core dumps, full process dumps, minidumps, JVM heap dumps, and Node.js heap snapshots do not share the same scope; you must know the exact artifact type under inspection.

In the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, memory dump testing focuses on plaintext passwords during login, copies produced by normalization/encoding, PHC password verifiers, salts, peppers, TOTP seeds, reset tokens, session tokens, and secrets loaded into the process. The objective is to **minimize the lifetime and footprint of secrets in memory, prevent unnecessary dumps, and strictly protect any dump that is created**.

The **"Test memory dump"** lesson belongs to the **Security Testing** chapter. It covers building a threat model, crafting lab-only canaries, capturing dumps safely, inspecting them with debuggers, interpreting findings across request phases, evaluating zeroization, and hardening against core dump leaks.

> Test only against applications, processes, and test data that your team is authorized to control. Never generate or analyze dumps from third-party machines, accounts, or production data. All passwords and secrets in these examples are synthetic.

## 1. Objectives of memory dump testing

A thorough memory dump test answers:

1. Which memory regions contain the candidate password during login?
2. Do request parsers, normalization, UTF-8 encoding, and KDF libraries create extra password copies?
3. Once verification completes, which buffers are cleared, which linger, and for how long?
4. Do PHC password verifiers, salts, peppers, MFA seeds, and tokens appear in dumps?
5. Do dumps contain secrets in environment variables, stacks, heaps, TLS plaintexts, exceptions, or debug contexts?
6. Does the process allow unauthorized users to trigger dumps, attach debuggers, or read artifacts?
7. Are core dumps written to shared directories, crash collectors, CI artifacts, or cloud storage?
8. If a dump is stolen, can the organization identify which credential types were exposed and respond properly?

Results go beyond "was the password string found or not." You must establish **timing, location, copy count, memory owner, lifetime, read permissions, and reusability** of the data.

## 2. Threat model: who can obtain a memory dump?

A memory dump is often as sensitive as—or more sensitive than—a database dump. Threat actors and access paths to consider:

| Actor / access path | Capability | Risk |
| --- | --- | --- |
| Local user with core read access | Reads dumps of other processes if ACLs/configs are lax | Extracts passwords or tokens from heap/stack |
| Operator / SRE | Collects dumps to debug crashes | Dumps downloaded to unmanaged laptops or tickets |
| Crash collector | Automatically ingests core/minidumps | Artifacts retained long-term with broad read access |
| CI runner | Saves dumps when tests fail | Dumps preserved in artifacts/backups |
| Container / node administrator | Accesses process namespaces, host dumps, or volumes | Bypasses application container boundaries |
| Debugger / ptrace user | Attaches to processes or captures full dumps | Reads memory mid-request |
| Backup / storage operator | Reads snapshots containing dumps | Secrets persist past process lifecycle |
| Attacker with RCE / local privilege | Reads memory or forces a process crash | Extracts active credentials |

Capabilities by tier:

- **Application-level attacker:** can submit requests but cannot read process memory.
- **Local unprivileged user:** may access certain files/processes if OS settings are misconfigured.
- **Privileged operator / root:** typically holds stronger memory-reading access; requires strict permissions and auditing.
- **Crash pipeline operator:** can access collected dumps without needing a shell on the host.
- **Artifact reader:** can retrieve dumps from CI, object storage, tickets, or shared drives.

**Do not assume containers automatically protect memory dumps.** Host privileges, runtimes, orchestrators, `core_pattern`, crash agents, and persistent volumes can all cross container boundaries.

## 3. Which secrets should be inspected?

| Data type | Example | Sensitivity and objective |
| --- | --- | --- |
| **Plaintext password** | Candidate in login/reset | Highest sensitivity; never log or retain past processing |
| **Normalized/encoded password** | NFC string, UTF-8 bytes, byte buffer | Still a password; normalization does not reduce sensitivity |
| **Password verifier** | Argon2id PHC, bcrypt string | Not plaintext, yet enables offline guessing if stolen |
| **Salt** | Salt inside PHC or separate column | Not secret; still classified alongside the verifier |
| **Pepper / key** | HMAC key, pepper from KMS/secret manager | High secret; dump exposure undermines pepper protection |
| **MFA secret** | TOTP seed, recovery secret | Can generate valid second factors |
| **Session / refresh token** | Opaque token or JWT | Can be replayed while valid and accepted by verifiers |
| **Reset / invitation token** | One-time token or digest | Can allow password changes or account activation |
| **Private signing key** | JWT signing, webhook key | Can forge trusted tokens or signatures |
| **Account / PII** | Email, phone, account ID | Aids phishing, enumeration, and identity correlation |

### Do not confuse memory-hard scratch space with plaintext passwords

Argon2id and scrypt allocate large work buffers holding intermediate KDF state. A dump may show buffers, blocks, or implementation-dependent values. **Never conclude that all Argon2id memory contains the plaintext password**; equally, never assume it is non-sensitive. Classify findings by API, implementation, timing, and actually observed bytes.

Plaintext passwords can appear in:

- HTTP bodies after TLS decryption.
- Web framework/parser buffers.
- String objects or byte arrays created by the application.
- Copies from normalization, encoding, concatenation, or logging contexts.
- Stack frames and registers of functions invoking the KDF.
- Input buffers of native KDF libraries.
- Exceptions, debug snapshots, or request traces if code attaches passwords to context.

PHC verifiers, peppers, and tokens may live in separate heaps or caches. Scan for multiple secret classes rather than searching only for a password canary.

## 4. Distinguishing dump types

| Artifact type | Typical scope | What to check |
| --- | --- | --- |
| **Linux core dump** | Process memory/registers/threads per kernel and core policy | Heap, stack, mappings, `core_pattern`, collectors |
| **Full process dump** | Most process memory per capture tool | Password buffers, native heaps, thread stacks |
| **Minidump** | Selected streams/regions only | May omit heaps or private memory |
| **JVM heap dump** | Java VM object heap | `String`, byte arrays, request objects; excludes full native memory |
| **Node.js heap snapshot** | JavaScript heap/object graph | Strings/objects retaining passwords; may omit native allocations |
| **Crash report** | Metadata, stack traces, and memory excerpts | Secrets accidentally attached in context |
| **Container / VM snapshot** | May capture multiple processes or full RAM | Wide scope, exposing more secrets and tenants |

A heap dump is not equivalent to a full process dump. If an application invokes a native Argon2id library, a Java heap snapshot may not show native KDF allocations. Always record **artifact type, tool version, capture mode, and included regions** in reports.

## 5. Safe testing principles

Before generating a dump:

1. Use an isolated security-test environment with zero production connectivity.
2. Use exclusively synthetic passwords, accounts, verifiers, peppers, and tokens.
3. Assign a unique canary per secret type to pinpoint where each appears.
4. Keep canaries out of command-line arguments, shell history, source control, tickets, and logs.
5. Restrict who can run tests and read dumps.
6. Write dumps only to temporary encrypted storage with dedicated ACLs and short retention.
7. Disable automatic uploads to external crash services unless explicitly approved.
8. Never enable system-wide full dumps just to test a single endpoint.
9. Prepare a cleanup plan for artifacts and all copies upon completion.

**A dump is itself sensitive data produced during testing.** Never attach raw dumps to bug trackers, chats, emails, or general CI artifacts; share only sanitized results and controlled references.

## 6. Designing canaries for memory tests

A canary is a unique synthetic test string, never a real user password:

```text
PASSWORD_CANARY = "MEMDUMP-TEST-PASSWORD-7F31C9"
PHC_CANARY      = "$argon2id$v=19$m=65536,t=3,p=1$TEST_SALT$TEST_HASH"
PEPPER_CANARY   = "MEMDUMP-TEST-PEPPER-2A8E"
TOTP_CANARY     = "JBSWY3DPEHPK3PXP"
TOKEN_CANARY    = "MEMDUMP-TEST-RESET-4B20"
```

These strings are **synthetic markers for detection testing**. The sample PHC is not a valid login verifier, and the TOTP marker is not a real secret. In real tests, generate random values per run and store expected markers inside a protected test harness.

### Canary requirements

- Easy to locate via byte/string scans without containing real PII.
- Absent from source code, `argv`, environment variables, logs, and telemetry.
- Distinct markers per secret class so scanners identify what leaked.
- Not reused across runs when distinguishing old vs. new dumps.
- Never sent through durable message brokers.
- Purged from shared storage once the report is complete.

Ideally, an external test driver holds expected markers in a separate process and submits candidates over the normal request path like any password. If test builds need hooks to pause/capture or populate native buffers, use a controlled IPC/test fixture channel rather than embedding markers in the target's binary, `argv`, or environment. Explicitly distinguish harness memory from target process memory.

## 7. Defining dump capture phases

A single dump after a successful login is insufficient to trace lifecycle behavior. Use test hooks enabled strictly in build/test environments to capture across phases:

```mermaid
sequenceDiagram
    participant T as Test harness
    participant A as Auth service
    participant K as KDF library
    T->>A: Login with synthetic canary
    A->>A: Parse + normalize password
    T->>A: Capture D1 (post-parse)
    A->>K: Verify password
    T->>K: Capture D2 (in-KDF)
    K-->>A: MATCH / MISMATCH
    A->>A: Cleanup input buffers
    T->>A: Capture D3 (post-cleanup)
    A-->>T: Response
    T->>A: Capture D4 (post-request)
```

| Phase | Checkpoint | Purpose |
| --- | --- | --- |
| **D0 — idle baseline** | Process started, before any login | Identify secrets/configs present from startup |
| **D1 — post-parse** | Request body parsed/normalized | Detect copies created by framework and app |
| **D2 — in-KDF** | KDF actively executing | Confirm test observes input and native worker |
| **D3 — post-cleanup** | Verification done, cleanup ran | Evaluate whether buffers/objects retain password |
| **D4 — post-request** | Response sent, request context freed | Check post-request retention lifetime |
| **D5 — idle/GC** | After GC/allocator cleanup if applicable | Assess stale data lingering in freed memory |
| **D6 — crash path** | Intentional lab process crash | Verify crash collector and core policies |

Test hooks must be stripped from production builds or gated by compile-time/test flags and internal privileges. Never expose debug endpoints allowing arbitrary clients to pause processes, trigger dumps, or read memory.

## 8. Preparing a Linux lab

A minimal Linux lab requires:

- A dedicated test process running as an unprivileged user.
- Matching executable and debug symbols so debuggers resolve stacks accurately.
- An isolated core dump path outside web roots and shared directories.
- Encrypted disk, tight ACLs, and quotas so dumps cannot fill filesystems.
- Core collector and retention configured for the test run.
- Egress blocked except for necessary mock dependencies.
- Zero production secrets, service accounts, or database credentials.

### Inspecting core dump policies

Common Linux controls:

| Mechanism | Effect | Scope |
| --- | --- | --- |
| `ulimit -c` | Caps core size for shell/child processes | Process resource limit |
| `RLIMIT_CORE` | Caps core size | Per-process limit |
| `kernel.core_pattern` | Sets file path or pipe handler receiving cores | Kernel/system policy |
| `systemd-coredump` | Collects and manages cores per systemd config | Host service |
| `PR_SET_DUMPABLE` | Controls process dumpability and ptrace access | Linux process attribute |
| `MADV_DONTDUMP` | Marks a mapping to exclude from core dumps | Specific memory mapping |

Never assume `ulimit -c 0` suffices if cores are routed through a pipe handler or crash collector with independent policies. Check process limits, kernel `core_pattern`, `systemd-coredump`, and container/node agents.

**Never enable core dumps broadly in production for testing.** Enable dumps intentionally for test processes in the lab; production should enforce strict policies, tight permissions, and minimal sensitive content.

## 9. Creating controlled core dumps in the lab

Run only against verified non-production test processes. Two common methods:

**Method A — collecting cores via systemd-coredump** (when configured on the host):

```bash
# View metadata for the exact test-run PID.
coredumpctl info <TEST_PID>

# Write the dump to a temporary directory created with restricted permissions.
coredumpctl dump <TEST_PID> --output=/secure/memdump-run/auth-test.core

# Verify file permissions immediately after creation.
chmod 0600 /secure/memdump-run/auth-test.core
```

**Method B — using GDB gcore** on a test process the current user is permitted to attach to:

```bash
# This directory must reside on an encrypted volume accessible only to the test operator.
install -d -m 0700 /secure/memdump-run

# <TEST_PID> is the lab process PID, never a production PID.
gcore -o /secure/memdump-run/auth-test <TEST_PID>

# GDB appends a PID suffix; verify the exact file created.
chmod 0600 /secure/memdump-run/auth-test.<TEST_PID>
```

Commands apply to Linux labs only. `gcore` can pause the process during capture, requires `ptrace` permissions, and may be blocked by `PR_SET_DUMPABLE`, Yama, or container security policies. Never relax production security policies to run these commands.

### Notes on core_pattern and size limits

On Linux, when `kernel.core_pattern` pipes cores to a handler program, `RLIMIT_CORE` may behave differently than when writing files directly. Therefore:

- Inspect `core_pattern` and the receiving pipe binary.
- Inspect `systemd-coredump`/collector settings, size caps, and retention.
- Verify where the collector writes files and who has read access.
- Block collectors from auto-uploading dumps externally during testing unless approved.
- Confirm dumps are not copied to broader host paths, volumes, or artifact stores.

Do not check only the final file. **Crash handlers, pipe receivers, and collectors can all read the entire dump before retention rules apply.**

## 10. Inspecting dumps with GDB

For accurate analysis, match the exact executable and debug symbols to the binary that generated the dump. Never analyze stacks or addresses using a mismatched binary version.

Open the dump in the lab:

```bash
gdb -q /path/to/test-auth-service /secure/memdump-run/auth-test.core
```

Useful inspection commands:

```text
(gdb) set pagination off
(gdb) info files
(gdb) info threads
(gdb) thread apply all bt
(gdb) info proc mappings
```

`info proc mappings` reveals the address ranges and permissions GDB knows from the core file. To search for an ASCII canary inside a selected region:

```text
(gdb) find /b 0xSTART, 0xEND, "MEMDUMP-TEST-PASSWORD-7F31C9"
```

Replace `0xSTART` and `0xEND` with addresses from a suitable mapping in that dump's output. If an address matches, inspect a short snippet in the lab:

```text
(gdb) x/s 0xFOUND_ADDRESS
```

Never copy output containing real secrets into terminal logs or tickets. For synthetic canaries, record only the mapping/phase and match count; omit raw memory dumps from reports.

### Searching with strings

`strings` offers a quick scan for printable ASCII strings, though it cannot prove memory is clean:

```bash
strings -a -n 8 /secure/memdump-run/auth-test.core |
  grep -F 'MEMDUMP-TEST-PASSWORD-7F31C9'
```

Limitations:

- Misses UTF-16LE, binary encodings, or unprintable buffers.
- Misses memory mappings excluded from the core.
- Does not identify which process object owned the string or in which phase it persisted.
- Can yield false positives if markers appear in test harnesses, debug symbols, or environments.
- Cannot detect encrypted or transformed data unless the scanner decodes it.

For Unicode passwords, check both UTF-8 bytes and the runtime's internal representation. Never pass real passwords on command lines; shell history and process listings expose arguments.

## 11. Inspecting on Windows and managed runtimes

On Windows, full user-mode dumps can be captured with organization-approved debug tools such as Sysinternals ProcDump in a lab:

```powershell
# Use only the test application PID and a restricted ACL directory.
procdump.exe -ma <TEST_PID> C:\SecureLab\memdump\auth-test.dmp
```

Depending on mode, `-ma` captures a full dump containing sensitive regions. Never target production PIDs, save to shared user folders, or upload dumps to tickets.

For managed runtimes:

- **JVM heap dump:** inspects `String`, `char[]`, `byte[]`, request contexts, and caches; excludes full native memory.
- **Node.js heap snapshot:** inspects V8 heap objects/strings; may exclude native allocations or other process regions.
- **.NET dump:** scope depends on dump type and tool; inspect managed heaps, native memory, and thread stacks as needed.
- **Crash/minidump:** may hold only stacks/registers or selected regions; document flags and dump type.

Never infer from "password absent in heap dump" that it is absent from native heaps, stacks, TLS buffers, or process memory. Match artifact type to the KDF implementation.

## 12. Interpreting results by phase

Findings must be tied to phase, mapping, artifact type, and data source:

| Finding | Interpretation | Action |
| --- | --- | --- |
| Canary absent in D2 | Test hook, capture, or scanner may miss the input | Validate harness before concluding |
| Canary present in D1/D2 | Expected during active processing | Record copy count and memory regions |
| Canary remains in D3/D4 | Lingering objects/buffers/references post-cleanup | Identify owner and lifetime; minimize copies and zeroize where feasible |
| Canary remains in D5 | May linger in freed allocator/runtime memory | Analyze runtime, allocator, and zeroization limits |
| Canary present in D0 | May leak via startup config, environment, fixtures, or harness | Trace source before evaluating login flow |
| PHC present | Verifier loaded in memory | Restrict dump access and keep PHC out of logs |
| Pepper present | Key/pepper held in process memory | Minimize exposure window; control dump and secret access |
| Token/MFA seed present | Credential could be replayed or used as factor | Classify exposure; check lifetimes and revocation |
| Secret in log/trace context | Leakage outside the KDF | Fix logging/redaction and retest |

**Do not set an absolute rule that "passwords must never appear in D2 dumps"** when the design must pass passwords to the KDF. Acceptance criteria should verify that passwords exist only as long as required, copies are bounded, owned buffers are cleared when feasible, and dumps are protected.

A scanner finding zero canaries proves absence only for the scanned bytes and encodings. It does not prove all memory is clean.

## 13. Zeroization: what does clearing buffers actually mean?

Zeroization overwrites sensitive buffer contents when no longer needed. Effectiveness depends on language, runtime, compiler, allocator, KDF library, and buffer copying.

| Runtime / storage | Common limitation |
| --- | --- |
| Immutable strings | Cannot be overwritten in-place via standard APIs |
| Mutable byte buffers | Specific buffer can be wiped, but earlier copies remain |
| Native input buffers | Can be zeroized post-KDF if code owns lifetime |
| Runtime heap / allocator | Freed memory may retain old bytes until reused |
| Stack / registers | Applications cannot always scrub every copy |
| KDF scratch memory | Depends on whether the implementation wipes working state |

### Caution with Python

Illustrative example:

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

hasher = PasswordHasher()
# The test harness supplies canary bytes and a valid PHC from synthetic fixtures.
# Never hard-code canaries or read passwords from argv/environment.
candidate = bytearray(test_harness.take_password_canary())
test_phc = test_harness.take_valid_test_phc()

try:
    # bytes(candidate) creates an extra immutable copy.
    password_bytes = bytes(candidate)
    try:
        hasher.verify(test_phc, password_bytes)
    except VerifyMismatchError:
        pass
    finally:
        # Clear the app-controlled mutable buffer.
        candidate[:] = b"\x00" * len(candidate)
        del password_bytes
        del test_phc
finally:
    # Does not guarantee erasure of copies created by Python or C extensions.
    candidate[:] = b"\x00" * len(candidate)
```

This demonstrates **limitations**, not complete zeroization. `bytes(candidate)` creates an immutable copy; Python `str`/`bytes` offer no guaranteed in-place wiping; C extensions can allocate native copies. `del` merely decrements reference counts and does not prove memory was overwritten. Never claim this Python snippet scrubs all password traces from the process.

### C with libsodium

When an application controls a native mutable buffer, use a zeroization API designed to resist dead-store elimination by compilers:

`test_fixture_password_buffer(&password_len)` below is a hypothetical test harness interface returning a test-only buffer and writing its length via pointer; substitute your project's buffer allocation mechanism.

```c
#include <sodium.h>
#include <stddef.h>

int hash_test_password(void) {
    /* Buffer allocated in memory by test harness; this function owns and wipes it. */
    size_t password_len = 0;
    unsigned char *password_buf = test_fixture_password_buffer(&password_len);
    char verifier[crypto_pwhash_STRBYTES];
    int result;

    if (password_buf == NULL || password_len == 0) {
        return -1;
    }

    if (sodium_init() < 0) {
        sodium_memzero(password_buf, password_len);
        return -1;
    }

    result = crypto_pwhash_str(
        verifier,
        (const char *)password_buf,
        (unsigned long long)password_len,
        crypto_pwhash_OPSLIMIT_INTERACTIVE,
        crypto_pwhash_MEMLIMIT_INTERACTIVE
    );

    sodium_memzero(password_buf, password_len);

    if (result != 0) {
        sodium_memzero(verifier, sizeof verifier);
        return -1;
    }

    /* Use verifier strictly inside the test harness; never log it. */
    sodium_memzero(verifier, sizeof verifier);
    return 0;
}
```

This C snippet demonstrates wiping application-owned buffers; the KDF library, compiler, runtime, stack/registers, or framework may still create copies. Consult your libsodium version's documentation and verify actual API behavior. Never treat a single `sodium_memzero` call as proof that no secret remains anywhere in the process.

## 14. Controlling dumps on Linux

Each control layer serves a distinct goal:

| Control | Effect | What it does not solve |
| --- | --- | --- |
| `RLIMIT_CORE=0` / `ulimit -c 0` | Prevents or caps resource-limited core files | Pipe handlers/collectors and other dump mechanisms require separate checks |
| `PR_SET_DUMPABLE=0` | Disables dumpability and restricts ptrace per Linux policy | Does not block root/kernel access or host-level crash snapshots |
| `MADV_DONTDUMP` | Excludes a selected mapping from core dumps | Does not block ptrace, debuggers, or processes reading the mapping |
| File ACL/mode | Restricts who reads dump files | Does not protect dumps already uploaded/copied elsewhere |
| Encrypted volume | Protects data at rest when unmounted/locked | Does not block processes/operators authorized to read the volume |
| Short retention | Reduces artifact lifetime | Does not recall already downloaded copies |

### PR_SET_DUMPABLE

A Linux process can call `prctl(PR_SET_DUMPABLE, 0)` to mark itself non-dumpable under kernel policy. This also restricts `ptrace` attachment; tools like GDB/`gcore` may be denied. Therefore, run two distinct passes:

1. **Observation pass:** test process allows controlled dumps to inspect canaries and lifecycles.
2. **Hardening pass:** process enables dumpability restrictions; verify unauthorized users cannot generate cores or attach per the threat model.

Never turn on the restriction, observe GDB failing, and claim it proves passwords were zeroized. That tests dump access control, not memory erasure.

### MADV_DONTDUMP

`madvise(address, length, MADV_DONTDUMP)` marks a memory mapping so Linux omits it from core dumps. It works best when the application allocates a dedicated mapping for secret buffers; address and length must satisfy page alignment and kernel support.

**Never apply it blindly to a slice of a shared heap allocator.** A mapping may hold unrelated objects, page alignment can widen the range unexpectedly, and behavior varies by kernel. Verify in the lab by capturing a dump and confirming the mapping is actually excluded.

`MADV_DONTDUMP` does not encrypt memory, stop root/ptrace reads when permitted, or wipe bytes after use. It is a core-dump minimization layer, not a substitute for zeroization or access control.

### mlock does not exclude pages from core dumps

`mlock()`/`mlockall()` asks the kernel to pin pages in RAM and avoid swapping per OS policy. **`mlock` does not exclude pages from core dumps.** Never cite it as proof that "secrets cannot appear in dumps"; combine dump policies, mapping exclusions where appropriate, and empirical testing.

## 15. Production core dump configuration

A production policy should answer:

- Does the auth process truly need core dumps, or are minimized crash metadata/stacks sufficient?
- If dumps are needed, can a restricted collector enforce encryption, ACLs, auditing, and short retention?
- Who is authorized to trigger or read dumps?
- Can the collector exclude sensitive memory regions?
- Are dumps ever sent to SaaS/vendor support, cloud object storage, or CI artifacts?
- What data residency, legal hold, and incident retention rules apply?
- How are all copies purged upon expiration, including replicas and snapshots?

### Example systemd service hardening

Settings usable in unit tests or deployment policies after impact assessment:

```ini
[Service]
LimitCORE=0
```

`LimitCORE=0` illustrates resource-limit core restrictions for a service. If the host uses a pipe core handler, `systemd-coredump`, or a crash agent, verify those configurations too; never assume one unit-file line disables all dump paths.

### Example Linux process policy

```c
#include <sys/prctl.h>
#include <sys/resource.h>

int restrict_process_dumps(void) {
    struct rlimit limit = {0, 0};

    if (setrlimit(RLIMIT_CORE, &limit) != 0) {
        return -1;
    }

    if (prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0) {
        return -1;
    }

    return 0;
}
```

This is Linux-specific. Test compatibility with crash reporting, debuggers, process supervisors, container runtimes, and operational tooling. If crash diagnostics are needed, build a scoped collector with strict retention and approval rather than leaving broad dumps enabled for debugging convenience.

## 16. Protecting dump artifacts

Because dumps can hold passwords and tokens, handle artifacts like credentials:

1. Write to a dedicated encrypted volume outside web roots and shared home directories.
2. Create directories owner-only; enforce strict ACLs on dump files.
3. Deny read access to web app users and unrelated developers.
4. Disable auto-uploads, sync clients, desktop indexing, and out-of-scope backups.
5. Audit who creates, reads, copies, and deletes dumps.
6. Name artifacts without accounts, emails, or passwords; use only test run IDs.
7. Export only sanitized reports, never raw memory bytes.
8. Set short retention and verify deletion of files and volumes.
9. Account for replicas, snapshots, crash collector caches, and debugger copies.
10. Under legal/incident holds, preserve within exact scope and approval rather than auto-deleting.

**Deleting a file does not guarantee all copies are gone.** SSD wear leveling, filesystem snapshots, object versioning, backups, and crash collectors can retain bytes. For temporary artifacts encrypted with per-run keys, cryptographic erasure via key/volume destruction reduces risk; still verify platform snapshots and copies.

## 17. Secrets in processes: minimizing exposure time

Some secrets must exist in memory to authenticate requests. Practical goals are minimizing copies, limiting readers, and shortening lifetimes:

- Read candidate passwords only after passing body/rate limits and when ready to process.
- Keep passwords out of generic request contexts, loggers, tracing baggage, and error objects.
- Minimize unnecessary normalization/encoding/copies; manage lifetimes when copies are unavoidable.
- Use mutable buffers and appropriate zeroization APIs where runtimes support them.
- Never cache plaintext passwords or store them in session/job objects.
- Keep passwords out of queues, retry payloads, dead-letter queues, and crash annotations.
- Minimize retention of PHCs/tokens/secrets in variables and caches; load peppers on demand if architecture permits.
- Lock down process/debugger/ptrace and crash collector permissions.
- Isolate auth processes from workloads that do not require credential access.
- Ensure no test hooks or memory inspection endpoints exist in production.

### Peppers and secret managers

If a pepper is loaded into the process from a secret manager/KMS, it may remain in memory for the process lifetime. Do not expect process dumps to exclude the pepper if the implementation caches the key in RAM. Instead:

- Restrict processes and operators permitted to read dumps.
- Use KMS/HSM APIs to reduce key material residency in application RAM if supported.
- Never log secrets, key bytes, or secret manager request/response payloads.
- Monitor access to secret managers and dump collectors.
- Maintain a pepper rotation plan in case a dump is exposed.

Never update peppers in legacy verifiers merely by editing metadata. Pepper rotation typically requires the correct password at login to rehash, or a dedicated reset flow.

## 18. Logging, tracing, and exceptions are also memory leak surfaces

Memory dumps are not the only exposure path. Passwords can persist or be copied into:

| Component | Failure example |
| --- | --- |
| Request logger | Logs entire login JSON body |
| APM / tracing | Attaches password to span attributes or baggage |
| Exceptions | Exception message embeds request object or candidate |
| Debugger watches | Watch expressions retain objects/strings longer |
| Metric labels | Puts email, account, or token into labels |
| Audit events | Logs PHC, TOTP seed, or reset token |
| Crash annotations | Adds request body to crash metadata |
| Support bundles | Automatically collects environment/config/process snapshots |

Tests must scan both memory dumps and logs/traces/metrics/support bundles. A test may detect a canary in dumps while missing a logger leak—check collectors, error reports, and artifact pipelines alike.

**Redaction should occur before data is serialized or sent externally.** Never rely on masking passwords in a log viewer UI while raw payloads sit in backend storage.

## 19. End-to-end testing workflow

A repeatable workflow should follow:

1. **Scope:** confirm authorized service/build, runtime, KDF library, endpoints, and environment.
2. **Inventory:** list passwords, verifiers, peppers, MFA secrets, and tokens that may enter the process.
3. **Canary:** generate random markers exclusively for the test run.
4. **Baseline:** capture D0 before any login request.
5. **In-flight:** run login and capture D1/D2 via controlled test hooks.
6. **Cleanup:** let the request complete, execute designed cleanup/zeroization, and capture D3/D4.
7. **Post-request:** capture D5 if evaluating allocator/runtime retention.
8. **Crash path:** in an isolated lab process, trigger a controlled crash and inspect collector/core policies.
9. **Scan:** search for canaries across relevant mappings/encodings, plus logs/traces/metrics/artifacts.
10. **Classify:** label each finding as expected-in-flight, residual-after-cleanup, unexpected secret, test harness artifact, or false positive.
11. **Remediate:** fix lifecycles, copies, logging, or dump policies as needed.
12. **Retest:** rerun identical test cases with fresh canaries and verify acceptance criteria.
13. **Cleanup:** delete dumps, canaries, and copies per retention; store sanitized reports.

### Minimum capture matrix

| Run | KDF | Captures | What to verify |
| --- | --- | --- | --- |
| A | Argon2id | D0, D1, D2, D3, D4 | Input copies and cleanup |
| B | bcrypt | D1, D2, D3, D4 | Input handling and cost path |
| C | scrypt | D1, D2, D3, D4 | Input handling and memory-hard worker |
| D | PBKDF2 | D1, D2, D3, D4 | Input buffers and iterated PRF work |
| E | Argon2id + pepper | D0, D1, D2, D3, D4 | Pepper load and lifetime |
| F | Login + MFA | D1, D2, D3, D4 | TOTP/recovery/token lifecycle |
| G | Failed login | D1, D2, D3, D4 | Candidate cleanup on mismatch |
| H | Crash test | D2, D6 | Collector, core permissions, and retention |

You do not need to test every algorithm across every phase if implementations share the same wrapper; however, cover legacy adapters and any custom code paths.

## 20. Acceptance criteria

Define acceptance criteria before testing. Example:

| Category | Pass criterion |
| --- | --- |
| Canary validity | Canary detected at expected D1/D2 phases; no false negatives from broken capture |
| Request handling | Passwords absent from logs, traces, metrics, exceptions, and crash annotations |
| Post-cleanup | Application-owned buffers zeroized; no unnecessary live references |
| Runtime copies | Uncontrollable copies documented as limitations with mitigations |
| PHC verifier | Never logged/exported; dumps remain classified as sensitive data |
| Pepper / key | Present only as needed; dump access restricted with rotation plan |
| MFA / session / reset | Tokens/seeds absent outside required lifecycle; session/reset tokens unlogged |
| Dump policy | Unauthorized users cannot trigger or read dumps under threat model |
| Collector | ACLs, encryption, auditing, retention, and upload paths verified |
| Artifact cleanup | Files, snapshots, replicas, and copies handled per retention |
| Reproducibility | Build/runtime/library/tool versions, test run ID, and report recorded |

### Never require "canary absent in every dump"

During D1/D2, the candidate password must enter the KDF and will naturally appear in RAM. A well-timed core dump can contain input buffers. The goal is:

- No secrets in unnecessary storage or telemetry paths.
- Fewer copies and shorter lifetimes.
- Zeroizing application-owned buffers after use.
- Restricting dumpability and collector access.
- Avoiding long-lived dumps or artifact sprawl.

For D3/D4, stricter criteria apply to application-owned buffers. Since runtime allocators can retain freed pages, tests must distinguish live objects from stale bytes in unallocated pages.

## 21. False positives, false negatives, and scanner limitations

### False positives

- Canaries appearing in the test harness, debug symbols, or embedded fixtures.
- Test markers lingering in environment variables/`argv` after app cleanup.
- Strings matching unrelated metadata or data by coincidence.
- Dumps capturing more processes or shared mappings than expected.

### False negatives

- Scanner searches ASCII only while runtime stores UTF-16LE or another encoding.
- Sensitive mappings excluded from core, or dump omits native memory.
- Secrets compressed, encrypted, split, or transformed.
- Dumps truncated or captured at the wrong phase.
- Memory pages omitted due to dump flags/policy.
- Canaries copied by compiler/runtime in a form the scanner misses.

**Never conclude "memory is clean" from a single grep/strings command.** Combine test hooks, GDB mapping inspection, runtime-aware heap tools, source review, and log/trace scanning for independent evidence.

## 22. Testing MADV_DONTDUMP in the lab

If an application uses a dedicated mapping for secret buffers, you can test Linux core exclusion. The snippet below creates a test-only region:

`test_harness_copy_marker` and `test_harness_pause_until_capture_complete` are hypothetical hooks present only in test builds.

```c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <unistd.h>
#include <stddef.h>
#include <sodium.h>

int secret_mapping_test(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        return -1;
    }

    void *region = mmap(
        NULL, (size_t)page_size,
        PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS,
        -1, 0
    );
    if (region == MAP_FAILED) {
        return -1;
    }

    /* Harness writes synthetic marker into mapping; never hard-code secrets. */
    test_harness_copy_marker(region, (size_t)page_size);

    /* Dedicated page-aligned mapping; effective only if kernel supports it. */
    if (madvise(region, (size_t)page_size, MADV_DONTDUMP) != 0) {
        sodium_memzero(region, (size_t)page_size);
        munmap(region, (size_t)page_size);
        return -1;
    }

    /* Test-only hook pauses here so the harness can capture a core. */
    test_harness_pause_until_capture_complete();
    sodium_memzero(region, (size_t)page_size);
    munmap(region, (size_t)page_size);
    return 0;
}
```

This is a Linux-specific example requiring proper build flags and headers. Check return codes, kernel support, and core mappings; never assume a successful `madvise` means every tool or host snapshot omits the region. Never call `MADV_DONTDUMP` on shared heap memory without understanding page ownership.

## 23. Combining memory dump tests with password hashing tests

Integrate memory dump testing with other password hashing checks:

- **Verifier format:** valid PHC, proper algorithm/version/cost; never log verifiers.
- **Salt lifecycle:** unique salt per verifier; salt is not secret yet full verifiers remain sensitive.
- **Pepper:** keys absent from logs/traces; dumps may contain keys if cached in-process.
- **Unicode normalization:** test Unicode passwords and byte encodings; every normalized form remains a password.
- **Input limits:** bound bytes/length pre-KDF to prevent abnormal allocations.
- **KDF resource bounds:** preflight PHC costs before invoking KDF; dumps must not be the only way to catch memory exhaustion.
- **Password verification:** both match and mismatch paths execute cleanup.
- **Lazy rehash:** candidate passwords are not queued past the request; rehash occurs only after MATCH with CAS.
- **Session/recovery:** tokens and MFA seeds stay out of logs and crash contexts.
- **Concurrency:** concurrent requests do not multiply password copies unexpectedly or trigger uncontrolled core dumps.

If a dump exposes PHC verifiers, attackers can guess passwords offline. If it exposes peppers alongside verifiers, the impact worsens. If it exposes plaintext passwords, treat it as credential compromise for the test account and check whether the same code path handles real secrets.

## 24. When a secret is detected in a dump

Respond based on data type and scope:

1. Halt sharing/downloading of the dump and lock down access permissions.
2. Identify which dump, process, phase, build/runtime, and who accessed it.
3. Determine whether it is a canary or real secret; never paste values into incident tickets.
4. If synthetic canary only: log the finding, fix the test or implementation, and retest.
5. If real plaintext passwords may be exposed: execute the credential compromise policy; reset passwords, revoke sessions, and assess password reuse per exposure scope.
6. If real PHC verifiers are exposed: evaluate algorithm/cost, password strength, pepper exposure, dump scope, and offline guessing risk; plan notifications/resets per risk policy.
7. If peppers, private keys, or TOTP seeds are exposed: rotate/revoke by secret type and evaluate dependent credentials.
8. If session/reset/refresh tokens are exposed: revoke tokens/families and investigate replay.
9. Preserve audit/control-plane evidence; never destroy evidence under legal/incident hold.
10. Track down all copies: core collectors, host caches, CI, object storage, snapshots, laptops, and support bundles.
11. After containment, fix dump policies/lifecycles/logging and retest with fresh canaries.

**Rehashing the same password does not remediate an exposed plaintext password.** Anyone holding the plaintext can still log in; force a genuine password change and address related sessions/factors. If only verifiers leaked, evaluate offline guessing risk rather than assuming every case equals plaintext compromise.

## 25. Reporting test results

A useful report provides enough detail for reproduction without leaking secrets:

| Field | Content |
| --- | --- |
| Test run ID | Random identifier for the test run |
| Scope | Approved service, build, and environment |
| Runtime | OS/kernel, language/runtime, container settings |
| KDF | Algorithm family, library version, policy ID; no passwords |
| Dump artifact | Core/full/minidump/heap snapshot, capture flags |
| Capture phase | D0–D6 and relative timestamps |
| Scanner | GDB/strings/runtime tool, version, and scanned encodings |
| Finding | Canary type, mapping/phase, count, and classification |
| Cleanup | Buffer/secret cleanup executed and verification result |
| Dump controls | RLIMIT, PR_SET_DUMPABLE, MADV_DONTDUMP, collector policy |
| Artifact handling | Storage class, ACLs, retention, deletion result |
| Limitations | Omitted mappings, unscanned encodings, unobserved native memory |
| Remediation | Required changes, owner, and retest reference |

Exclude from reports: passwords, raw PHCs, salt+hashes, pepper bytes, TOTP seeds, tokens, raw dumps, or full memory excerpts. Use marker classes/IDs and aggregate metrics.

## 26. Real-world scenarios

### Scenario A — Password remains on the Python heap post-request

Dump D4 still contains the canary after the login response is sent.

**Analysis:** references may linger in request objects, exception contexts, closures, caches, or immutable strings. Inspect object ownership and copies; tighten scopes, avoid retaining request bodies, and document runtime zeroization limits.

### Scenario B — Canary appears only in D2

The scanner finds the marker while the KDF runs and finds nothing in D3/D4 application-owned regions.

**Analysis:** consistent with inputs needed during verification. Record mappings, implementation, and scanner limits; avoid claiming all native/runtime copies were erased without proof.

### Scenario C — Password found in crash annotations

The core dump lacks the canary, yet the crash service receives the request body in metadata.

**Analysis:** the leak is in crash reporting, not memory mappings. Redact before constructing annotations and audit the crash pipeline and artifact retention.

### Scenario D — GDB attach fails

A tester enables `PR_SET_DUMPABLE=0` and can no longer run `gcore`.

**Analysis:** dumpability restrictions are working per policy, which does not prove memory is clean. Use a separate observation pass with lab dumps enabled, then verify hardening with negative access tests.

### Scenario E — MADV_DONTDUMP fails to exclude expected heap region

The app calls `madvise` on a shared-heap object address, yet the canary still appears in the core.

**Analysis:** mapping/page ownership or alignment did not match expectations. Allocate a dedicated page-aligned mapping for sensitive regions with clear lifecycles, verify in core dumps, and do not rely on `madvise` against `ptrace`.

### Scenario F — Both PHC and pepper appear in dump

An auth process dump contains PHC verifiers and a pepper loaded from a secret manager.

**Analysis:** verifiers enable offline guessing, and the pepper weakens layered defense if paired with a DB leak. Restrict dump access, shorten key lifetime if architecture permits, and assess rotation/credential risks.

### Scenario G — JVM heap dump misses native KDF memory

The heap snapshot shows no canary during KDF execution.

**Analysis:** the KDF may execute in native libraries outside the managed heap, or capture missed the right phase. Use a dump type covering native process memory and proper test hooks.

### Scenario H — Core dumps auto-uploaded

The test process writes cores to a pipe handler, and the collector uploads artifacts to a shared bucket.

**Analysis:** local file ACLs do not protect bucket copies. Disable uploads in the lab, audit collector paths, bucket ACLs, logs, versioning, and retention.

### Scenario I — All buffers freed yet canary remains in dump

After freeing/GC, the scanner still detects old bytes in memory pages.

**Analysis:** the allocator has not overwritten freed memory yet. Distinguish live objects from stale bytes in freed pages; explicitly zeroize app-controlled buffers and minimize dump exposure.

### Scenario J — Dump attached to support ticket

An engineer downloads a full dump to a laptop and attaches it to a vendor ticket.

**Analysis:** the dump crossed the trust boundary. Revoke links/access, identify recipients and retention, handle the artifact under incident procedures, and share only sanitized stack traces and reports next time.

## 27. Memory dump test suite

Tests using synthetic canaries and lab processes:

```text
01. Scope/approval confirms exact service, build, and test environment.
02. Zero production DBs, accounts, secrets, or service credentials in lab.
03. Canaries generated uniquely per run and excluded from argv.
04. Canaries kept out of shell history, source control, and logs.
05. D0 baseline captured before request.
06. D1 post-parse captured at exact phase.
07. D2 in-KDF captured at exact phase.
08. D3 post-cleanup captured after cleanup.
09. D4 post-request captured after response.
10. D5 post-GC/idle captured if runtime supports it.
11. D6 crash path run strictly on lab processes.
12. Canary detected at expected phases to prove scanner works.
13. ASCII canary scanned in relevant mappings.
14. UTF-8/UTF-16 representations checked per runtime.
15. Scanner logs mappings/counts without printing raw secrets.
16. Test harness/environment false positives excluded.
17. Password absent from request loggers.
18. Password absent from traces/spans/baggage.
19. Password absent from exceptions/crash annotations.
20. Candidate password not stored in caches/sessions/queues.
21. App-owned mutable input buffers zeroized after verification.
22. Mismatch path executes cleanup.
23. Match path executes cleanup.
24. Python immutable string limitations documented if applicable.
25. Native KDF buffer/copy behavior reviewed by library version.
26. PHC verifiers never logged or exported.
27. Peppers/keys absent outside required scope.
28. TOTP seeds, recovery, session, and reset tokens never logged.
29. GDB/core artifacts match binary/symbols.
30. Core files live on encrypted paths with owner-only ACLs.
31. Core collectors do not upload outside test scope.
32. RLIMIT_CORE/ulimit/core_pattern checked.
33. PR_SET_DUMPABLE hardening negative-tested separately.
34. MADV_DONTDUMP verified via real dump if used.
35. mlock not mistaken for core dump exclusion.
36. Windows full dumps vs. managed heap dumps scoped distinctly.
37. Crash collectors, CI artifacts, and support bundles inspected.
38. Dump access audited by actor, time, and artifact ID.
39. Retention and cleanup include snapshots, replicas, and copies.
40. Rehash/credential responses do not extend candidate password lifetime past policy.
41. PHC/pepper/token findings have classifications and incident responses.
42. Negative tests verify unauthorized users cannot read, attach, or dump.
43. Test reports contain zero raw dumps, passwords, PHCs, or key bytes.
44. Remediations retested with fresh canaries.
45. Artifact cleanup/deletion verified and recorded.
```

## 28. Production checklist

| Question | Passing sign |
| --- | --- |
| Is the dump policy approved? | Defined owner, threat model, and retention |
| Does the auth process truly need full cores? | Explicit justification and scope |
| Is the core collector secured? | ACLs, encryption, auditing, restricted access |
| Are dumps auto-uploaded? | Destinations and retention controlled |
| Is ptrace/debugger access controlled? | Least privilege, auditing, and hardening |
| Is core size capped? | RLIMIT/core_pattern/collector verified |
| Do secret mappings need MADV_DONTDUMP? | Dedicated mapping and verified dump test |
| Are app-owned password buffers cleaned up? | Zeroization and lifecycle tests |
| Do immutable runtimes have limitations? | Documented risks and minimized copies/lifetimes |
| Are passwords logged or traced? | Canary tests detect zero leakage in outputs |
| Are peppers/MFA/tokens in-process? | Exposure classified and protected |
| Do dump artifacts have retention? | TTL, deletion, and snapshot cleanup |
| Were both mismatch and match tested? | Both branches perform cleanup |
| Was the crash path tested? | Strictly in lab with controlled collector |
| Is there an incident runbook? | Password/token/key compromises handled distinctly |

## 29. Key takeaways

- **Memory dumps are sensitive data.** They can contain plaintext passwords, PHC verifiers, peppers, MFA seeds, tokens, PII, and decrypted TLS payloads.
- **Distinguish core dumps, full process dumps, minidumps, and managed heap snapshots.** Failing to find a secret in one artifact type does not prove the entire process is clean.
- **Use synthetic canaries and phase-based captures.** Compare idle, post-parse, in-KDF, post-cleanup, post-request, and crash paths.
- **Passwords can be copied multiple times.** Request parsers, normalization, encoding, immutable strings, and native KDF wrappers can each create separate copies.
- **Zeroization has runtime limits.** Wiping one buffer does not erase other copies; freeing or GC does not guarantee bytes were overwritten.
- **Argon2id scratch memory does not equal plaintext passwords.** Analyze per implementation and observed bytes rather than inferring from memory-hardness.
- **PR_SET_DUMPABLE, RLIMIT_CORE, and MADV_DONTDUMP serve different purposes.** Check core handlers/collectors; `mlock` does not exclude pages from dumps.
- **Protect artifacts end to end.** Encryption, ACLs, auditing, retention, upload paths, and copies must all be controlled.
- **Keep passwords out of logs, traces, queues, and crash annotations.** Redact prior to serialization or external dispatch.
- **If a real dump leaks, respond by credential type.** Plaintext passwords, PHC verifiers, peppers, MFA seeds, and session tokens require distinct containment steps.

### References

- [Linux man-pages — core(5)](https://man7.org/linux/man-pages/man5/core.5.html): core files, `core_pattern`, resource limits, and dump conditions.
- [Linux man-pages — prctl(2)](https://man7.org/linux/man-pages/man2/prctl.2.html): `PR_SET_DUMPABLE` and process attributes.
- [Linux man-pages — madvise(2)](https://man7.org/linux/man-pages/man2/madvise.2.html): `MADV_DONTDUMP` and memory advice.
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): `RLIMIT_CORE` and resource limits.
- [systemd — systemd-coredump](https://www.freedesktop.org/software/systemd/man/latest/systemd-coredump.html): collecting, storing, and retrieving core dumps.
- [GDB Manual — Examining the Stack](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Stack.html): stack/thread inspection.
- [GDB Manual — Searching Memory](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Searching-Memory.html): `find` command for locating data in memory.
- [Microsoft Sysinternals — ProcDump](https://learn.microsoft.com/sysinternals/downloads/procdump): generating process dumps on Windows.
- [Python — Data model](https://docs.python.org/3/reference/datamodel.html): object lifetimes and Python memory management limits.
- [Python — bytearray](https://docs.python.org/3/library/stdtypes.html#bytearray-objects): mutable byte sequences.
- [libsodium — Memory management](https://doc.libsodium.org/memory_management): `sodium_memzero`, memory locking, and secret memory.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password verifiers, salts, peppers, and KDFs.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): keeping passwords, tokens, and secrets out of logs.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id and memory/time/parallelism parameters.
