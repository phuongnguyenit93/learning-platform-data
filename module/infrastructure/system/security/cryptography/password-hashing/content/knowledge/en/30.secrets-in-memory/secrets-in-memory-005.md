# Core Dumps: Protecting Passwords and Secrets When a Process Crashes

An authentication service can get every password-storage step right: generate a **unique random salt**, use **Argon2id** or an appropriate password hashing algorithm, store a verifier string instead of a plaintext password, and apply computational cost to resist offline guessing. However, for a brief moment when a user logs in, the server still has to **receive and process the candidate password in memory** to check whether it matches the stored verifier.

If the process abruptly terminates and the infrastructure generates a **core dump**, a substantial portion of the process's memory state can be written to a file. Depending on configuration and the timing of the failure, that record **may contain the newly entered password, pepper, API keys, reset tokens, session tokens, or other authentication data**. It is no longer just a fault-diagnosis file: it can become **a copy of secret data** outside the database and intended access-control mechanisms.

**Core dump** in this lesson refers to a snapshot of process state, typically produced by the operating system or crash handler when a process suffers a critical error. Do not confuse it with a copy of password hashes in a database, regular log files, or an adversary trying offline password guessing. This topic sits in the **Secrets and Memory** chapter of the password hashing module: how to keep passwords and other secrets from leaking through diagnostic tooling and memory lifecycles.

The goal is to understand the risk, design defensive layers across **application, process, operating system, containers, and observability platforms**, verify active configuration, and maintain procedures for when a dump is generated or exfiltrated. No single command guarantees that secrets will never leave memory.

## 1. What is a core dump?

A **core dump** (on Unix/Linux) is typically a data recording used to debug a process at crash time: selected memory regions, thread info, CPU registers, and other metadata. Debuggers can use it to investigate memory-access faults, deadlocks, or native library bugs.

Several key characteristics:

| Characteristic | Security implication |
| --- | --- |
| Generated when a process hits certain faults or by diagnostic tools | Neither user nor app necessarily saved secrets intentionally, yet data can still hit disk |
| Can contain **heap, stack, and memory mappings** per dump policy | Not limited to the crashing line of code; previously handled passwords may linger in memory |
| Can contain **bytes the application no longer considers in use** | Freeing an object does not mean all bytes were erased |
| File size can be large | Increases copying risk via backups, CI artifacts, log systems, or storage volumes |
| Format and granularity depend on OS, handler, and configuration | The name “crash dump” neither guarantees the file holds all memory nor guarantees it is harmless |
| Can be collected automatically | Checking only the application directory is insufficient to conclude no dump exists |

**Not every crash generates a core dump.** The OS might disallow creation, cap size, alter the format, route data to a handler, or capture different subsets. Conversely, an environment may automatically generate a dump under diagnostic policies even if the application never explicitly opens a file.

### Why can a debugging file become sensitive data?

At a given instant during login handling, a process may simultaneously hold:

- The candidate password just received over TLS and decrypted inside the application.
- String copies after JSON decoding, Unicode normalization, or UTF-8 conversion.
- The password verifier from the DB, including algorithm, salt, and cost parameters.
- **Pepper** or HMAC key if the service has an extra protection mechanism and is actively using it.
- Reset tokens, MFA challenges/secrets, session tokens, or refresh tokens being minted or verified.
- Connection credentials for databases, secret managers, and internal services.
- Request data, emails, account IDs, access permissions, configuration info, and lookup results.

How much of each appears depends on architecture. **You cannot assert a specific dump definitely contains plaintext passwords** without investigating; however, in your threat model, you must treat a dump from an authentication process as **potentially containing secrets**.

## 2. How does a core dump differ from logs, stack traces, and heap dumps?

Distinguish artifact types so you select the right protection policy:

| Artifact | Usually contains? | Risk |
| --- | --- | --- |
| **Core dump** | Process memory/CPU state per OS policy | May contain bytes of passwords, peppers, tokens in heap/stack |
| **Minidump / crash dump** | Subset or full process data depending on tool | Depending on dump type, may contain sensitive memory regions, variables, or strings |
| **Heap dump** | Objects and heap contents in a managed-memory runtime | Password/token strings may remain in objects or buffers |
| **Stack trace** | Call chain, file/line, and sometimes parameter values | Diagnostic records may leak request bodies or local variables if configured to capture them |
| **Application log** | Data written by code or middleware | Logging sensitive request bodies/exceptions can leak secrets even without a dump |
| **Memory snapshot / debugger capture** | Memory captured by monitoring or debugging tools | Can match or exceed a core dump in captured data |
| **Swap / hibernation image** | Memory pages written by the OS to storage | Temporary secret storage channel distinct from core dumps; needs complementary controls |

**Disabling core dumps does not automatically disable heap dumps, APM local-variable capture, runtime crash reporting, admin-run debuggers, or swap.** You must inventory every artifact-generation path in your real architecture.

A stack trace without full RAM can still be dangerous if the logger injects `password`, `Authorization`, or request contents. Conversely, a core dump can contain far more data than logs reveal. None of these artifacts should be treated as public files merely because they exist for debugging.

## 3. Threat model: who can read dumps?

External attackers are not the only concern. A person or service granted access to debug artifacts may inadvertently gain **visibility beyond their job scope**.

| Actor/channel | Risk scenario | Appropriate defensive layer |
| --- | --- | --- |
| Unauthorized host/volume user | Reading core files in shared directories or long-lived volumes | Filesystem permissions, account separation, host hardening |
| SaaS crash reporting system | Auto-uploading dumps containing passwords or keys | Collection configuration, filtering, data processing agreements, and retention limits |
| CI/CD and artifact pipelines | Uploading dumps as long-lived artifacts or attaching to tickets | Exclude from default artifacts; control uploads and access |
| Backups and disk snapshots | Copying unhandled dump files | Appropriate backup/retention policies and encryption |
| Support staff or contractors | Receiving dump files to investigate bugs | Least privilege, approvals, inventory, and secure sharing channels |
| Container/orchestrator | Dumps landing on the host or unexpected volumes | Understand host, pod, runtime, and write-path configuration |
| Adversary with high host privileges | Collecting dumps or directly capturing RAM | Harden host, restrict privileges, monitor; accept limits once OS is compromised |

If the **host or high-privilege kernel is already compromised**, disabling core dumps cannot guarantee an adversary cannot read RAM via other paths. Core dump hardening is **defense in depth**, not a substitute for host security, privilege management, or isolating secrets by design.

## 4. Why does password hashing not solve this risk?

Password hashing protects **long-term stored records**. When a user logs in, the application still must process the candidate password:

```mermaid
flowchart TD
    A[User sends password over TLS] --> B[Request parser holds password in RAM]
    B --> C[Encoding policy and input limits]
    C --> D[Argon2id / bcrypt / scrypt / PBKDF2 library]
    E[(DB stores verifier: salt + cost + hash)] --> D
    F[Secret manager if pepper used] --> D
    D --> G[Match or mismatch]
    H[Process crashes or memory captured] -. Can occur .-> B
    H -. Can occur .-> D
    H --> I[(Core/crash dump outside credential store)]
    I --> J[Must protect permissions, retention, and distribution]
```

**Note:** Argon2id has a memory cost parameter, e.g. `m=65536` KiB ≈ **64 MiB** of configured workspace, which does not mean those 64 MiB are plaintext password. The real risk comes from **all memory regions the application or library uses or used**. Do not infer that raising memory cost always makes the password appear more clearly in core dumps; nor rely on password hashing to scrub all candidate password copies from RAM.

### Distinguishing each secret

| Data in RAM | Must be kept secret? | What if the dump leaks? |
| --- | --- | --- |
| User-entered password | **Yes** | Can be used to access the account, especially if reused elsewhere |
| Password hash salt | **Does not need secrecy** | Exposed salt does not break password-hashing security assumptions |
| Argon2id/bcrypt/scrypt/PBKDF2 password verifier | Sensitive, even though not plaintext | Can be subjected to offline guessing by an adversary |
| Secret pepper/HMAC key | **Highly sensitive**, often shared across many accounts | Can negate the extra protection layer; hard to rotate if unplanned |
| Valid reset token | **Yes**, typically single-use | Can enable account takeover if unconsumed/unrevoked |
| Session/refresh token | **Yes** | Can allow continued access without knowing the password |
| OTP code/MFA seed | **Yes** or lifecycle-sensitive | Can undermine the second authentication factor |
| `m/t/p` parameters, cost, algorithm version | Usually not secret | Required for verification; do not treat hiding parameters as a security layer |

From an incident-response perspective, **a dump containing only verifiers** and **a dump potentially containing plaintext passwords or peppers** carry different severity and remediation actions. Never conclude “we used Argon2id so the dump is safe.”

## 5. When is a core dump created and where does it go?

On Linux, dump generation mechanisms can involve:

- Process resource limits, such as `RLIMIT_CORE`.
- Kernel/handler settings chosen for core dumps, e.g., `kernel.core_pattern`.
- OS dump-handling services, such as **systemd-coredump** on systems running systemd with that feature enabled.
- The process *dumpable* attribute and related security policies.
- Filesystem permissions, storage location, disk capacity, and cleanup mechanisms.
- Tools that emit dumps outside the normal crash path.

**A single shell command does not define the entire host policy.** Dump files may be written to the application working directory, an OS storage location, or an ingestion service depending on configuration. With containers, the **host's** kernel and handler can govern handling rather than just directories inside the container.

### Operational questions to answer

1. When the authentication process crashes in a core-triggering way, does the OS create an artifact?
2. If so, **where does the file/stream go**, who can read it, and is it auto-uploaded?
3. Is the artifact encrypted at rest/in transit, access-restricted, and given a retention limit?
4. Does the file enter backup snapshots, support tickets, CI pipelines, or analytics systems?
5. Across different hosts/pods, is the policy identical?
6. When investigating a critical incident, who approves full dump creation and how is the artifact destroyed?

Merely answering “we didn't see a `core` file in the project folder” **is not enough** to prove dumps are disabled.

## 6. Linux: multi-layer core dump controls

In a production authentication service, a sensible default policy is **not creating or storing core dumps containing full memory**, unless an explicit, controlled diagnostic need arises. Always verify against your actual OS and version.

### Layer 1 — Process `RLIMIT_CORE` limit

A shell can set a core limit for child processes:

```bash
# Unix shell example: applies to current shell and child processes.
ulimit -c 0
exec ./authentication-service
```

For services managed by **systemd**, you can configure the resource limit in the unit file:

```ini
[Service]
LimitCORE=0
```

**Important note:** `RLIMIT_CORE=0` and `ulimit -c 0` **are not absolute guarantees**. On Linux, when `core_pattern` routes dumps via a **pipe to a handler program**, `RLIMIT_CORE` may not prevent that dump handler path from running. Therefore, verify both handler policies and host-level storage paths.

Additionally, an engineer's interactive `ulimit` setting in a terminal **does not necessarily apply to running services**, workers spawned by another supervisor, or pods launched by an orchestrator.

### Layer 2 — Handler configuration and storage policy

On some Linux machines using `systemd-coredump`, admins can configure policy in `coredump.conf`:

```ini
# System-wide config example; verify for your actual OS/systemd version.
[Coredump]
Storage=none
ProcessSizeMax=0
```

In systemd versions supporting these options, setting only `Storage=none` **does not necessarily prevent all temporary processing**. Combining it with `ProcessSizeMax=0` is commonly used to disable coredump payload handling, though metadata/event logs may still appear. Verify active effective config, software versions, reload/restart procedures, and host differences.

**This is a policy example, not a command to apply blindly to live machines.** Disabling dump handling host-wide can affect other services and outage debugging. Changes must be approved by operations, tested, and rolled out within an appropriate scope.

### Layer 3 — Process dumpable attribute

On Linux, native applications can call `prctl(PR_SET_DUMPABLE, 0)` to mark the process non-dumpable under kernel policy. This acts as an additional control layer while also affecting certain debug/`ptrace` access paths.

Do not apply it indiscriminately as a “silver bullet”: it has **kernel/privilege-dependent limits**, can affect profilers/debuggers, and cannot stop every mechanism by which a highly privileged component collects memory. Test on the exact kernel, runtime, and operational policy.

### Layer 4 — Access control and retention limits

Even when dumps are permitted in a restricted environment:

- Only approved investigative identities may read them.
- Never use public folders, multi-tenant volumes, or default CI artifacts.
- Encrypt at rest/in transit per policy, protect access keys, and log audits.
- Label **sensitive artifacts**, enforce expiration, cleanup, and check backups.
- Never auto-sync dumps containing secrets to third-party services just “for easy debugging.”

## 7. Python: setting limits early in the process lifecycle

In Python on Unix systems supporting the `resource` module, `RLIMIT_CORE` can be set at service startup, **before accepting requests or loading secrets**:

```python
def restrict_core_dumps_for_process() -> None:
    """Additional control layer on Unix systems with resource module."""
    try:
        import resource
    except ImportError as exc:
        raise RuntimeError("No Unix resource module on this platform") from exc

    if not hasattr(resource, "RLIMIT_CORE"):
        raise RuntimeError("RLIMIT_CORE is unavailable")

    # Lower both soft and hard limits for the current process.
    # Does not replace handler/host policy, especially with pipes.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    soft, hard = resource.getrlimit(resource.RLIMIT_CORE)
    if soft != 0 or hard != 0:
        raise RuntimeError("Core-dump limit was not applied")


if __name__ == "__main__":
    # Call during startup, before the service receives passwords,
    # loads pepper, or spawns workers if architecture fits.
    restrict_core_dumps_for_process()
    # start_authentication_service()  # Integrated by actual product
```

This is **Unix-specific illustrative code** and will not run as-is on Windows. Nor does it mean the entire platform disabled dumps: piped handlers, monitoring agents, debug tools, runtime heap dumps, and custom crash reporting may have separate collection paths.

In production, the right approach is **proper configuration in the launcher/service manager and verifying it takes effect**, rather than relying solely on a function in code. If multiple workers spawn along different paths, check limits and policies in every process type.

**Never try crashing a production process to see if a dump appears.** Fault injection can drop sessions, disrupt availability, and create the very sensitive artifact you want to avoid. Test crash behavior only on staging or dummy processes loading no real secrets, with proper authorization.

## 8. Windows, macOS, and non-Linux environments

Do not treat `ulimit` as a universal policy across platforms.

| Platform | Mechanisms to inventory | Management actions |
| --- | --- | --- |
| **Windows** | Windows Error Reporting (WER), LocalDumps, debuggers, and minidump/full dump types | Audit WER/crash collection policies, storage paths, ACLs, retention, and support tool settings |
| **macOS** | Crash/diagnostic reports, debug tools, and core dumps if enabled by configuration | Distinguish crash reports holding metadata/stacks from full memory dumps; verify permissions and collection paths |
| **Traditional Linux** | `RLIMIT_CORE`, `core_pattern`, dumpable attribute, dump filters, and filesystem | Inspect both process and host |
| **Linux with systemd-coredump** | Handler, `Storage`, `ProcessSizeMax`, journal/metadata, and retention | Evaluate payloads and metadata, not just files in the app directory |
| **Managed-memory runtimes** | Heap dumps, profilers, diagnostic endpoints, APM snapshots | Restrict capture and export of sensitive data at runtime layer |

A **Windows minidump** can be configured to hold less data than a full dump, yet the label “mini” **does not prove it contains no secrets**. On macOS, many standard crash reports focus on stacks/metadata rather than full RAM snapshots; do not label every `.crash`/`.ips` file a full core dump. Inspect the actual artifact-generation mechanism.

In all cases, the default should be **collecting minimal diagnostics sufficient to fix bugs**. When a full dump is necessary, use an approved exception workflow with narrow scope and early expiration.

## 9. Containers, Kubernetes, and serverless: the host still matters

An application may run in a container, yet dump behavior is often governed by the **host kernel/handler** and runtime configuration.

### Easy-to-make false assumptions

- “The container lacks write permission to its working directory, so no core dump can exist.” Dumps can still be handled on the **host** or by a suitably privileged agent.
- “Each pod has `ulimit -c 0`, so all crash collectors are off.” You must verify piped handlers and other diagnostic tools.
- “Deleting the file inside the container removes the dump.” Copies may remain on volumes, nodes, backups, or monitoring systems.
- “Kubernetes has one standard `securityContext` field to toggle `ulimit` for every runtime.” Do not assume such a universal field exists; understand your runtime/container launcher, OS, and how pods are created.
- “Serverless automatically protects all secrets in RAM.” Providers manage many infrastructure layers, yet applications remain responsible for request logging, SDK behavior, and secret lifecycles.

### Multi-node deployment checklist

1. Identify deployment type: standalone container, Docker/Kubernetes, VM, serverless, or hybrid.
2. Check process limits, execution privileges, kernel policy, and the **host core handler**.
3. Inventory read/write permissions of containers, host paths, volumes, and scratch storage.
4. Inspect crash/APM collection agents, upload permissions, and artifact destinations.
5. Check behavior across pod restarts, node reboots, autoscaling, and rollouts.
6. Audit policies across distinct node pools; never extrapolate one pod to the whole cluster.
7. Keep logs and metrics free of passwords/peppers/tokens, even without dumps.

When debugging a native bug reproducible only in production, consider a **reproduction environment with synthetic data**, minimal diagnostic sampling, and approved debugging rather than enabling broad full dumps across all requests.

## 10. Password lifecycle in RAM: where do copies arise?

A password may pass through several layers before Argon2id starts computing:

```mermaid
flowchart TD
    A[HTTP/TLS stack] --> B[Request body / buffer]
    B --> C[JSON/form parser]
    C --> D[Password string in runtime]
    D --> E[Unicode/UTF-8 conversion if any]
    E --> F[FFI/native KDF library]
    F --> G[Verify and return result]
    B -. Old bytes may remain .-> H[Crash/heap dump]
    C -. Copies may remain .-> H
    D -. Copies may remain .-> H
    E -. Buffers may remain .-> H
    F -. Memory regions may remain .-> H
    G --> I[Do not log password or buffers]
```

Not every copy is guaranteed to exist in every framework. The diagram shows **paths that can unintentionally create or retain copies**, even if business code only declares one variable named `password`.

### Commonly missed duplication sources

| Behavior | Issue |
| --- | --- |
| Parsing JSON body into a new object | Raw data and parsed string can coexist |
| Unicode normalization or UTF-8 encoding | May allocate a new string/byte buffer |
| Crossing from managed language to native library | FFI may copy or pin buffers depending on bindings |
| Logging request body on HTTP 401/500 | Secret moves from RAM to logs, which persist far longer |
| Attaching request context to exceptions | Error reporters may collect local variables and headers |
| Putting verify jobs onto durable queues | Password can end up persisted in broker/disk |
| Caching whole responses or trace spans | Sensitive info can be replicated to external systems |

**Setting `password = None` is not enough to claim all bytes were erased.** In languages with immutable strings and garbage collectors like Python/Java/JavaScript, copies can persist in objects, buffers, native stacks, or unreclaimed memory.

## 11. Reducing secret lifetime in the application

Application-level measures are usually most effective when **preventing extra copies** and **shortening secret-holding scope**.

1. Read the password only at the endpoint and step that strictly need it. Avoid placing it in request-wide shared contexts unnecessarily.
2. Validate byte size/encoding before running the KDF; never store a normalized copy of the password for later reuse.
3. Call `verify` from a reputable password hashing library; never implement Argon2id/bcrypt/scrypt/PBKDF2 yourself.
4. Never pass raw passwords through durable queues, event buses, or persisted worker jobs. If offloading KDF to an executor, run inside the same trust boundary with minimal lifetime.
5. Never retain passwords for “asynchronous rehashing” after the request completes. Rehash only when a candidate password is present during a valid verification or password-reset request.
6. Peppers should be managed by a secret manager/HSM with **access-control and rotation workflows**; avoid logging or environment variables where better secret management exists.
7. For reset tokens, use high entropy, store only digests per design, enforce TTL and single-use; never print full tokens into traces.
8. When exceptions occur, return appropriate service errors without attaching secrets or request payloads.

**Coding style rules alone cannot completely scrub all sensitive data.** Real services still require OS configuration, crash reporter settings, access controls, and retention policies.

### Candidate passwords and peppers have different lifespans

User-entered passwords generally need to exist very briefly; peppers may remain in memory longer to avoid calling the secret manager on every verification. However, extended pepper caching expands the blast radius of a dump. Choose **cache duration, process scope, permissions, and key-rotation plans** according to your threat model, SLOs, and recovery capability.

**Never drop the pepper when the secret manager is unavailable** just to keep logins working. A secret manager failure means verification cannot complete, not proof of a wrong password.

## 12. Memory clearing and excluding regions from dumps: helpful, yet limited

In native code, an application has finer control over its memory than with immutable strings in managed runtimes. Commonly cited mechanisms include:

| Mechanism | Useful for | Does not guarantee |
| --- | --- | --- |
| **Secure overwrite**, e.g., `explicit_bzero` where supported | Reducing secret residue in buffers truly owned by the app | Erasing copies elsewhere or already-copied memory |
| **`mlock` / memory page locking** | Reducing chance pages swap to disk per OS policy | **Does not prevent core dumps** or privileged debuggers reading RAM |
| **`madvise(MADV_DONTDUMP)` on Linux** | Advises kernel to omit marked mapping from normal core dumps | Does not stop other memory inspection or copies outside the mapping |
| **`prctl(PR_SET_DUMPABLE, 0)` on Linux** | Reduces certain dump/`ptrace` paths per kernel policy | Does not replace host hardening or high-privilege protections |
| **Core handler/retention config** | Preventing or restricting automatic dump artifact storage | Does not resolve logs, separate heap dumps, or RAM extraction via other tools |
| **Isolated HSM/secret manager** | Reducing where long-term secrets appear; enforcing key permissions | Does not guarantee all intermediates stay out of process if the app fetches raw secrets |

### Why not write a “function to erase every Python string”?

Python `str` is immutable, the runtime can create multiple copies, and a garbage collector manages reclamation. Reassigning variables, calling `del`, or converting a string to `bytearray` after the secret has already passed through multiple objects **does not prove** earlier copies disappeared.

For mutable buffers **truly owned end-to-end by the application**, overwriting can reduce residue in that buffer. Yet distinguish “overwrote one buffer” from “protected the secret's entire path.” Avoid presenting `bytearray` wiping examples as an absolute runtime-wide security guarantee.

**`mlock` is mainly about swap, not disabling core dumps.** Combining `mlock` with `MADV_DONTDUMP` can help in carefully evaluated native applications, but never apply it blindly to the whole heap or assume every library uses the mappings you allocate.

## 13. Python: verifying passwords without writing secrets to logs

The example below illustrates **a verification path and error classification** using `argon2-cffi` and internal request IDs. Ensuring **local-variable or request-body capture is disabled** in crash reporters/APMs remains an infrastructure responsibility.

```python
import logging
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


logger = logging.getLogger("auth")
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB example; must benchmark
    time_cost=3,
    parallelism=1,
)


class PasswordStep(Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"


MAX_PASSWORD_BYTES = 1024


def verify_password_step(
    candidate: str, stored_hash: str, request_id: str
) -> PasswordStep:
    # System-generated request_id; never embed password/email/token.
    # Never print/repr candidate or full stored_hash.
    if not isinstance(candidate, str):
        return PasswordStep.MISMATCH
    if len(candidate.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return PasswordStep.MISMATCH

    try:
        if hasher.verify(stored_hash, candidate):
            return PasswordStep.MATCH
    except VerifyMismatchError:
        return PasswordStep.MISMATCH
    except (InvalidHashError, VerificationError):
        # Never forward exception text potentially holding metadata
        # or local variables to uncontrolled logs/traces.
        logger.error(
            "password_verify_unavailable request_id=%s", request_id
        )
        return PasswordStep.UNAVAILABLE

    return PasswordStep.UNAVAILABLE


# Test account uses synthetic data.
test_hash = hasher.hash("Synthetic test passphrase with accents")
assert verify_password_step(
    "Synthetic test passphrase with accents", test_hash, "req_demo_1"
) is PasswordStep.MATCH
assert verify_password_step(
    "Wrong password", test_hash, "req_demo_2"
) is PasswordStep.MISMATCH
```

### Security limitations of the example

- Python still holds `candidate` in memory; this code **does not defeat memory dumps** if the OS/collector allows dump creation.
- `PasswordHasher` verifies and parses salt/parameters from the verifier. The 64 MiB / 3 iterations values here **are not universal optimal parameters**.
- `MISMATCH` is only the password-step outcome. Real APIs must distinguish **invalid input** from wrong passwords per public contract while preventing account enumeration.
- `MATCH` must not issue a full session if MFA, account status, or risk checks remain incomplete.
- Avoid automatic logging containing `candidate`/`stored_hash`, even on 401 or 500 responses. An APM may automatically capture local variables if that feature is enabled.
- If the KDF library fails or the pepper cannot be fetched, **never skip verify, never fail open**, and do not treat it as a valid password mismatch.

## 14. Crash reporting, APM, and fault investigation: choose minimal data

Crash reporting helps software quality, yet authentication services must limit what gets collected.

### Collection configuration checklist

- **Do not send full memory dumps by default** from production password-handling processes.
- Strip request bodies, `Authorization` headers, cookies, tokens, full hash strings, peppers, and secret environment variables from events.
- Never enable “capture all locals,” “attach heap snapshot,” or “send request data” without evaluation and controls.
- Check whether SDKs/agents write temporary artifacts to disk before uploading.
- Block dumps from being attached to tickets, internal chats, or build artifacts without an approval process.
- Limit viewers, retention periods, audits, and vendor deletion capabilities if data must be processed.
- Test on staging with **recognizable fake values** to check whether collection pipelines accidentally capture those fake values.

**Do not rely solely on regex redaction after secrets have already been shipped.** Data may already have been written to disk or traversed multiple systems before filters run. Prioritize **never collecting at the source** with layered controls.

### Debugging issues without full dumps

Many issues can be investigated using:

- Categorized error codes (`KDF_ERROR`, `DB_TIMEOUT`, `SECRET_MANAGER_UNAVAILABLE`) containing no secrets.
- Build versions, library versions, OS, and non-sensitive compute settings.
- Aggregate traces of latency, queue wait, memory pressure, CPU throttling, and KDF concurrency.
- Stack traces with file/line only, free of local variables, request bodies, or secrets.
- Reproducing bugs in staging with **synthetic** accounts and passwords, never real user data.

If enabling dumps becomes unavoidable for a complex issue, use a **break-glass** workflow: explicit goal approval, short duration, narrow process/infra scope, temporary viewing rights, secure transfer channel, and artifact inventory/deletion post-investigation.

## 15. When a core dump has been created: treat it as a sensitive data event

A dump from an authentication service must be **evaluated assuming it may contain secrets**. Do not downgrade severity merely because an engineer triggered it or the file sits on internal disk.

### Initial response workflow

1. **Contain spread:** block automatic uploads/copying, restrict read permissions, and preserve needed forensic evidence per policy.
2. **Determine scope:** which process, when, which OS/handler, what dump type, what data it may contain, and how many copies exist.
3. **Inventory destinations:** host filesystems, volumes, log/journal metadata, crash reporting systems, backups, tickets, CI artifacts, and manual exports.
4. **Classify exposure:** is there evidence the dump was read or transferred outside the trust boundary? Which secrets might still be valid?
5. **Act on affected credentials:** revoke active session/reset tokens, rotate API keys or peppers when warranted with a safe plan; evaluate forcing password resets for affected accounts.
6. **Remediate service:** fix the crash root cause, update core/crash reporting policy, and verify configuration across every replica.
7. **Handle retention and notification:** follow organizational security, legal, and incident procedures, maintaining evidence of scope and actions.

### Do not inspect dumps casually on personal machines

Never send core dumps over chat, email, tickets, or external AI tools just to ask “are there passwords in here?”. Analysis must happen in an **isolated investigative environment with least privilege and auditing**, avoiding creating extra copies or screenshots containing secrets.

**Never run bulk plaintext searches with ad-hoc tools on production artifacts** without an investigation process and output controls. Even a list of “matched” strings becomes a new copy of secrets.

### Differentiate actions by secret type

| Potentially exposed secret | Actions to consider |
| --- | --- |
| Valid session/refresh tokens | Revoke, bump session version, or blocklist tokens per architecture |
| Unexpired reset tokens | Revoke/invalidate, monitor suspicious activity |
| API keys or infrastructure credentials | Rotate keys, update permissions, investigate usage scope |
| Pepper | Assess impact across verifiers, plan versioning/rotation and resets as needed |
| User plaintext passwords | Identify potentially affected account set, rotate passwords per incident workflow, monitor reuse |
| Verifiers/salts only | Assess offline guessing risk, work factor, password strength, and respond per policy |

**Rotating a pepper has special considerations:** if the old pepper was part of generating/verifying active verifiers, you cannot simply drop the old pepper and still verify existing hashes. You need a version-transition strategy, rehashing upon valid verification, or policy-driven password resets; never simply “re-encrypt” old hash strings as an assumed safe substitute.

Deleting one dump file **does not guarantee all copies vanished** from SSDs, snapshots, object storage, or backups. Follow platform lifecycle/retention controls, restrict access, and rotate secrets; apply approved sanitization mechanisms when required.

## 16. Testing plan without exposing real secrets

Tests should use **synthetic data** and a minimal application loading no production credentials.

| Test case | Desired outcome |
| --- | --- |
| Test process crashes on staging | Know precisely whether dumps occur, storage paths, and read permissions |
| `RLIMIT_CORE=0` set before running service | Limit verified across the process tree under real startup method |
| Host uses piped `core_pattern` | Do not assume `ulimit -c 0` stops all handling |
| `systemd-coredump` present | `Storage`/`ProcessSizeMax` policy verified per version |
| Container/pod restart | No dumps auto-uploaded or written to volumes outside policy |
| Debug agent/APM enabled | Does not auto-capture local variables, request bodies, or secrets |
| Crash reporter supports file attachments | Does not ship full memory artifacts outside approved boundaries |
| Fake token/candidate in staging RAM | Verify collection mechanisms do not exfiltrate them unintentionally |
| Argon2id verify match and mismatch | Returns right outcome, never logs full candidate/verifier |
| Pepper/secret manager failure | Does not skip pepper, never returns success, logs safe technical error |
| Registration/password reset | Never persists plaintext or tokens long-term in queues/logs |
| Multi-worker/replica system | Equivalent policy across every process/node |
| Debug config toggled in canary | Rollbackable, audited, and time-bounded |
| Test dump created under authorized workflow | Access control, retention, cleanup, and backups verified |

**Never use real passwords, real tokens, or production peppers to “test whether they show up in a dump.”** Testing with real secrets can itself cause a new incident.

## 17. Common design mistakes

| Mistake | Why is it dangerous? | How to fix |
| --- | --- | --- |
| “We use Argon2id so core dumps have no secrets.” | Hashing protects the DB; candidate plaintext and pepper can still be in RAM | Treat dumps as sensitive artifacts and defend the whole memory lifecycle |
| Setting `ulimit -c 0` only in a personal terminal | May not apply to services, piped handlers, or other workers | Verify policy across host, launcher, processes, and collectors |
| Deleting only `core` files in the project folder | Dumps may be on the host, volumes, handlers, or backups | Inventory actual storage/collection paths |
| Enabling full dumps across all of prod to catch rare bugs | Collects secrets from many users | Staging reproduction, minimal sampling, controlled break-glass |
| Attaching dumps to public support tickets | Expands who and where sensitive data can be accessed | Use restricted investigative environments and secure sharing |
| Assuming minidumps definitely hold no secrets | Depending on config, still capture memory regions and locals | Inspect dump type and collected contents |
| Logging full login request on HTTP 500 | Puts passwords/tokens in logs even with core dumps off | Redact at source; never log request bodies |
| Running `del password` and claiming RAM is cleared | Strings may be immutable with multiple copies | Reduce copies, keep short-lived, enforce OS and runtime controls |
| Using `mlock` and claiming core dumps are blocked | `mlock` addresses swap, not coredumps | Distinguish mechanisms; evaluate `MADV_DONTDUMP` and OS policy where appropriate |
| Failing to protect pepper caches | One dump can expose a key shared across many accounts | Narrow lifetime and permissions; keep a rotation plan |
| Rehashing exposed passwords and assuming safety | Adversary may already know the original secret | Require new passwords and handle sessions/accounts properly |
| Locking dump permissions yet retaining indefinitely | Long-lived copies raise exposure probability | Retention, backup inventory, audits, and cleanup |
| Assuming no dump inside container filesystem means disabled | Host handler may still process dumps | Check host runtime, volumes, and agents |
| Lowering Argon2id memory cost just to shrink dumps | Weakens offline guessing resistance without preventing leaks | Control dumps separately; benchmark KDF per threat model |
| Dropping pepper or allowing login when secret manager fails | Turns an infra outage into an auth bypass | Fail closed, log error, and recover safely |

## 18. Case study exercises

### Scenario A — Core dump contains passwords after a native crash

A login service uses Argon2id, yet crashes right after a user submits a request. Operations discovers a core file was auto-synced to a debugging storage system.

**Question:** Can we conclude only stored hashes appear in the dump?

**Suggested answer:** No. While processing, the app may hold candidate plaintext, JSON/UTF-8 buffers, peppers, or tokens. Restrict permissions, trace copy destinations, and handle as a sensitive-data event until properly investigated.

### Scenario B — `ulimit -c 0` was set, yet artifacts still appear

An engineer sets `ulimit -c 0` in the shell, yet the system still reports coredumps collected after crashes.

**Question:** What needs checking?

**Suggested answer:** Whether the limit applied to the actual process, whether the service is launched by a different manager, whether `core_pattern` pipes to a handler, and what `systemd-coredump`/crash agents are doing. Never treat `ulimit` alone as an absolute guarantee.

### Scenario C — Runtime heap dumps are not core dumps

A team disabled OS core dumps, yet APM periodically snapshots the authentication service's heap and ships it to an external SaaS.

**Question:** Does policy fully protect secrets?

**Suggested answer:** Not yet. Heap dumps/APM are an independent collection channel that can retain password/token strings. Inventory them, restrict capture, filter data, and control recipients/retention.

### Scenario D — Clearing a password variable in Python

After verification, code runs `password = None`, and developers claim every password byte was erased from RAM.

**Question:** Why is that insufficient?

**Suggested answer:** Python `str` is immutable; parsers, conversions, and native libraries can retain copies. Reassigning a variable only alters one reference; reduce copies, avoid logging, and harden dump infrastructure.

### Scenario E — Using `mlock` instead of blocking core dumps

A native application locks memory pages with `mlock` and then permits full core dumps in production.

**Question:** Did `mlock` solve the right problem?

**Suggested answer:** No. `mlock` mainly restricts paging to swap; it does not prevent normal core dumps. `MADV_DONTDUMP` regions where suitable, dumpability controls, and handler/retention policies may be needed.

### Scenario F — Pepper in a dump

A dump likely contains a pepper shared across many accounts. The team wants to delete the pepper immediately from the secret manager without preparing migration.

**Question:** Is that operationally safe?

**Suggested answer:** Emergency response is required, but you must account for active verifiers depending on the old pepper. Design key versioning, controlled dual verification, or resets as needed; never delete blindly and lock out all users.

### Scenario G — Full dump shared for support

Developers email a production core dump to multiple teams asking how to read a stack trace.

**Question:** Key issues and alternative action?

**Suggested answer:** The dump can contain passwords, peppers, tokens, and personal data, so it is spreading outside trust boundaries. Share only filtered stack/metadata or use an approved, audited isolated investigation environment.

### Scenario H — Only password hashes in a dump

After proper investigation, exposed data is confirmed to be Argon2id verifiers with salts and costs, with no evidence of plaintext.

**Question:** Can the incident be ignored completely?

**Suggested answer:** No. Password verifiers are sensitive authentication data; if stolen, adversaries can attempt offline guessing. Assess work factors, password strength, response procedures, MFA, and data scope; avoid automatically asserting all accounts are compromised.

## 19. Checklist for code review, infrastructure, and operations

1. **Identify artifact types:** core dump, minidump, heap dump, stack trace, APM snapshot, or log; do not treat them as equivalent.
2. **Define the threat model:** assume processes handle plaintext passwords, peppers/tokens, and credentials in RAM at relevant moments.
3. **Verify OS policy:** active `RLIMIT_CORE`, handlers, dumpable flags, filesystem permissions, and storage paths.
4. **Evaluate systemd/Windows/macOS:** never use one Unix switch as cross-platform assurance.
5. **Understand containers and hosts:** inventory kernel handlers, runtimes, volumes, node pools, and collectors.
6. **Minimize production full dumps:** prefer minimal diagnostics, using break-glass when RAM-bearing dumps are needed.
7. **Keep secrets out of APM/logs:** filter bodies, headers, locals, tokens, verifiers, peppers, and sensitive env vars.
8. **Shorten password lifecycles:** no durable queues, no retaining for post-request rehashing, no redundant copies.
9. **Choose secure libraries properly:** Argon2id/scrypt/bcrypt/PBKDF2 with benchmarked salts and costs; never lower security to mask dump issues.
10. **Understand RAM-clearing limits:** immutable strings/GC can keep copies; `mlock` is not disabling core dumps.
11. **Manage peppers separately:** secret manager/HSM, access permissions, controlled caching, versioning, and rotation.
12. **Protect reset/session tokens:** TTL, narrow scope, single-use where appropriate, revocation capability.
13. **Control debug artifacts:** proper encryption, ACLs, auditing, retention, cleanup, and backups.
14. **Test on staging:** use synthetic data only; verify dump creation/storage/upload paths and every worker type.
15. **Classify incidents:** dumps may hold plaintext, peppers, and tokens; decide revocation/rotation/resets by investigation scope.
16. **Re-audit after changes:** OS/runtime upgrades, new APM, orchestrator changes, or memory-cost increases all require re-verification.

**Core dumps are a potential leak path for secrets in RAM, even when the database stores only secure password hashes.** Protecting an authentication system requires combining default dump restrictions, crash-collector and access controls, minimizing copies and lifetimes of passwords/peppers/tokens, and maintaining an investigation plan if artifacts leak. **Argon2id and dedicated password KDFs remain essential against offline guessing**, yet they do not replace memory and diagnostic controls for the service.
