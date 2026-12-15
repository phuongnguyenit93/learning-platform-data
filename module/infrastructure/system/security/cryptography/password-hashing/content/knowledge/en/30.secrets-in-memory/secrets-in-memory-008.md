# Secrets in Crash Reports: Protecting Passwords, Tokens, and Keys in Diagnostic Data

## 1. Why can crash reports expose secrets?

In the **Secrets and Memory** chapter, the **“Secrets in crash reports”** lesson focuses on a non-obvious leak vector: **fault-diagnostic data can contain plaintext passwords, bearer tokens, or secret keys sitting in process memory**, even when the application stores only secure password hashes in the database.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, learners study storing and verifying passwords against offline guessing; distinguishing password hashing from general encryption; comparing **Argon2id, bcrypt, scrypt, and PBKDF2**; using salts, tuning costs, upgrading hashes, and protecting logins. These techniques protect **stored credentials**, yet do not make a newly entered plaintext password vanish automatically from RAM.

For example, a user logs in over TLS; the Auth service receives the candidate password, retrieves the stored salt/cost, runs Argon2id, and gets a match or mismatch. During processing, the password may reside in HTTP strings, UTF-8 buffers, native copies, or request objects. If a worker crashes, the OS or error SDK may generate a **stack trace with local variables, a heap snapshot, or a core dump** and ship it to a monitoring platform. Someone authorized to read reports may lack access to the credential database yet still access secrets inadvertently captured inside them.

**Lesson objectives:**

1. Distinguish error events, stack traces, heap snapshots, minidumps, and full core dumps.
2. Identify when passwords, tokens, peppers, and infrastructure keys exist in memory.
3. Build a threat model for creating, storing, transferring, and sharing crash reports.
4. Design **allowlist** events that never embed request bodies, tokens, or exception text.
5. Evaluate dump policies across runtimes, operating systems, containers, and collectors.
6. Understand limits of GC, immutable strings, zeroization, and memory locking.
7. Secure report stores with RBAC, encryption, retention, auditing, and exception workflows.
8. Test using **synthetic secrets** without exposing real credentials.
9. Build an incident response procedure if a report exposed passwords or tokens.
10. Connect RAM management with password KDFs, KDF worker pools, and authentication flows.

**Key message:** “Do not write passwords to the logger” is necessary yet **insufficient** if the process still automatically exports password-bearing memory to a crash collector.

## 2. Not all crash reports are alike

You must know the exact artifact type your environment collects. The name “crash report” does not itself state how much data recipients can read.

| Artifact type | Typical contents | Secret exposure risk |
|---|---|---|
| **Structured error event** | Error code, phase, release, trace ID, latency | Leaks if event builder attaches request objects or input values |
| **Plain-text stack trace** | Functions, files, lines, exception message | May contain passwords if message, breadcrumbs, or formatters print inputs |
| **Trace with local variables** | Call stack and variable values per frame | Can record candidate passwords, tokens, buffers, or password hashes |
| **Heap snapshot** | Object graph, strings, buffers, references | Can preserve intact secret copies remaining on the heap |
| **Core dump / full process dump** | Memory regions, stack/heap/native memory, and machine state per config | Likely to hold plaintext passwords, keys, JWTs, tokens, credentials |
| **Minidump** | Selected subset of registers, stack, or memory | Smaller does not mean free of secrets |
| **OOM diagnostic** | Heap dump or profiler on memory exhaustion | Can trigger right when credential-bearing memory is still live |
| **Breadcrumbs and request capture** | URL, headers, HTTP body, pre-error events | Can record tokens, OTPs, reset links, or passwords |
| **Browser/mobile crash analytics** | Component state, DOM/props, network trail, session replay | Can capture form inputs if unmasked at the source |

A **plain-text stack trace** is usually not equivalent to a full heap dump, yet a `ValueError` built by concatenating `request_body` into the message can still carry a password. Conversely, a heap dump can hold secrets even when no log line mentions a secret.

### 2.1. Data travels beyond the dashboard page

An event can be copied from the process into agents, queues, object storage, SaaS platforms, backups, alert emails, ChatOps, support tickets, and engineers' laptops. Every step is an **authorization and storage boundary**. Deleting an event in a dashboard does not guarantee those downstream copies vanished.

### 2.2. Failure scope depends on tooling

Minidumps, JVM heap dumps, V8 heap snapshots, and Linux core dumps have different formats, capture depths, and risks. Verify the **actual collection configuration**, including auto-upload toggles, capturing local variables, headers, request bodies, and memory-capture levels. Never treat words like “mini,” “sanitized,” or “internal only” as cryptographic proof.

## 3. How do secrets traverse login memory?

```mermaid
flowchart TD
    A["Client sends password over TLS"]
    B["Auth service decrypts / parses request"]
    C["Candidate password in string/buffer"]
    D["DB returns stored hash, salt, cost"]
    E["KDF verify: Argon2id/bcrypt/scrypt/PBKDF2"]
    F["Compare result, account/MFA policy"]
    G["Issue session/refresh/access token"]
    H["Crash handler / APM / OS collector"]
    I["Heap snapshot or raw process dump"]
    J["Report storage / ticket / vendor"]
    A --> B --> C --> E
    D --> E
    E --> F --> G
    C -. "Secret may remain in RAM" .-> I
    E -. "Native buffers" .-> I
    G -. "Bearer token in RAM" .-> I
    H --> J
    I --> H
```

Secret copy sources can include:

- HTTP parser/validation allocating `password` strings or JSON objects.
- Middleware receiving `new_password`, `current_password`, `otp`, `reset_token`, or `Authorization` headers.
- Unicode/UTF-8 conversion creating additional `bytes` or `Buffer`s.
- KDF wrappers passing passwords to native libraries.
- Closures, promises, callbacks, or queues retaining request objects longer than needed.
- Error formatters printing local variables or entire object representations.
- Uncollected GC memory, or freed memory not yet overwritten.

A system may not retain secrets at **every** spot above, yet just **one copy** still present at crash time creates risk. You cannot infer from a function `return`ing that all password strings were scrubbed from memory.

### 3.1. Stored hashes and plaintext are two different data types

A stored Argon2id/scrypt/bcrypt/PBKDF2 hash holds verification data such as salt, cost, digest, and scheme. It is not plaintext and cannot be “decrypted” normally to recover the password. Still, whoever obtains the hash can perform **offline guessing**; therefore, never include full password hashes in crash reports or debug objects.

Candidate passwords present during verification are dangerous differently: if exposed in cleartext, the adversary **no longer needs to guess offline**. They can attempt logins directly or reuse the password elsewhere. Strong KDFs cannot remediate an already-leaked plaintext copy.

### 3.2. Secrets other than passwords

| Secret | Form in RAM | Potential impact if exposed |
|---|---|---|
| Current/new password | HTTP body, string, or native buffer | Unauthorized login, credential stuffing, account takeover |
| Session ID and access JWT | Headers, cookies, token issuer, auth middleware | API access until token is revoked/expired |
| Refresh token | Session store client, token endpoint, response buffer | Can mint new access tokens if unrevoked |
| Reset token, magic link, recovery code | Recovery endpoint and handling flow | Can change passwords or restore access |
| Pepper, HMAC key, JWT signing key | Config, key cache, or native library | Broad impact depending on design and attached privileges |
| DB/KMS/API credentials | Client config, environment, connection pool | Risk of infrastructure and credential-store compromise |
| Personal data | Email, device, address, recovery contact | Enables phishing, correlation, or privacy leaks |

Do not look solely for fields named `password`: a refresh token or signing key can carry far broader authority than one user's password.

## 4. Threat model for the crash-report pipeline

A system must identify who can **generate, collect, store, view, download, share, and delete** reports.

### 4.1. Adversaries and access-control weak points

1. **Engineers/support allowed to view error dashboards** without permission to read the credential DB.
2. **APM/crash SaaS vendors** receiving error data without needing raw passwords/tokens.
3. **Adversaries compromising report storage** or obtaining public/presigned links.
4. **Privileged container host users** able to access raw dumps, snapshots, or memory.
5. **Secondary tooling providers** reading attachments from tickets, emails, chats, or automated analyzers.
6. **Browser extensions/scripts/session replay** capturing client inputs before TLS transmission.

Each group has distinct capabilities and risk levels. A dump locked inside an isolated environment may be lower risk than one auto-shipped across many systems, yet both must still be classified as potentially credential-bearing data.

### 4.2. Three mandatory questions

- **Where is the report generated?** Auth API, KDF worker, DB connector, gateway, mobile/web client, OS, or host?
- **What does it contain?** Event schema, error message, locals, body/headers, heap, stack, or full process memory?
- **Who can access it and what is the retention?** RBAC, vendors, backups, attachments, download rights, deletion deadlines?

Only by answering all three can you assess risk fully. Adding TLS to a collector is necessary, yet does not stop the receiving endpoint or dashboard viewers from seeing secrets.

## 5. Coding mistakes that leak passwords through exceptions

### 5.1. Interpolating inputs into messages

```python
# BAD PSEUDOCODE — DO NOT DEPLOY
raise ValueError("Bad login payload: " + str(request_body))
```

If `request_body` contains `password`, `otp`, or `reset_token`, the exception message can enter stack traces shipped to third parties.

```javascript
// BAD PSEUDOCODE
throw new Error("Password rejected: " + newPassword);
```

An error tracker can index this string as **searchable text** in its dashboard. Keep credential data out of exception messages right at the source.

### 5.2. Capturing whole requests or ORM entities

```text
# BAD PSEUDOCODE
captureException(error, { requestBody: request.body })
log.error({ headers: request.headers, user: userEntity })
trace.setAttribute("password", candidatePassword)
```

`Authorization`, `Cookie`, `password_hash`, and `reset_token` can all appear inside objects. Even if the application makes no direct call, HTTP middleware, APM, and error SDKs can **auto-attach requests/bodies/local variables**. Audit default settings and library versions.

### 5.3. Traces, baggage, and query strings

OpenTelemetry span attributes, baggage, correlation IDs, or exception breadcrumbs can cross multiple services. Never build tags from passwords/emails/tokens; never record full raw URLs when URLs carry reset tokens. Baggage in particular can propagate onward to services beyond Auth.

**Alternative:** use route templates like `POST /auth/login`, stable error codes, and **independent** trace IDs not derived from account info or secrets.

### 5.4. Expected mismatches are not crashes

A wrong password is a normal state. Never send every `VerifyMismatchError` to crash reporting as a critical exception. Separate:

- **MISMATCH:** candidate password did not match; handle login failure, resist user enumeration.
- **MALFORMED HASH:** corrupted credential data or unsupported scheme; needs technical telemetry.
- **KDF INTERNAL ERROR:** library fault, resource policy failure, or memory exhaustion.
- **DB ERROR:** credential lookup failure.
- **ACCOUNT POLICY FAILURE:** locked account, incomplete MFA, revoked session.

These states may return a **generic response** to clients while remaining distinguishable in internal metrics via **stable codes**, without sensitive values.

## 6. Allowlist telemetry: minimal data still enables diagnostics

Never serialize entire requests and try deleting `password` with a blocklist. Blocklists miss `newPassword`, `pwd`, `secret`, `refreshCredential`, `authContext`, nested copies, or framework-generated field names.

**Allowlist** means events contain only explicitly designed and vetted fields:

```json
{
  "event_code": "AUTH_SERVICE_ERROR",
  "subsystem": "auth",
  "phase": "password_verification",
  "error_category": "KDF_INTERNAL_ERROR",
  "release": "build-2026-11",
  "correlation_id": "independent-random-id",
  "duration_bucket_ms": "100-500"
}
```

This is a **synthetic sample event**, not from real users. It lets operations identify failure classes and timing without capturing raw passwords/hashes.

| Data type | Default decision |
|---|---|
| Event code, phase, release, latency bucket | Allow after normalization |
| Random trace ID unlinked to PII | Permissible with appropriate permissions and retention |
| Allowlisted exception class | Permissible; avoid raw `str(exc)` |
| Route template | Permissible; never use URLs with tokens/queries |
| Account ID/email | Only with explicit purpose, separate permissions, and retention |
| Request body and form fields | **No** |
| Authorization/Cookie headers | **No** |
| Full password hash/salt/pepper | **No** |
| OTP/reset token/session/access/refresh token | **No** |
| Stack local variables | **No** by default |
| Heap snapshot/core dump | **No** by default |

**Note:** an allowlist event does not guarantee separate crash collectors are off. Those are two independent data flows that must be governed separately.
## 7. Python practice: error events containing only allowed fields

The code below illustrates **not passing request or exception objects to the reporter**. The reporter sees only stable enum values and creates a random correlation ID itself. This illustrates an **application-emitted event path**, not a solution for scrubbing heap dumps.

```python
import secrets
from dataclasses import dataclass

PHASES = frozenset({
    "credential_lookup",
    "password_verification",
    "session_issuance",
})
CATEGORIES = frozenset({
    "DB_UNAVAILABLE",
    "KDF_INTERNAL_ERROR",
    "TOKEN_STORE_ERROR",
    "UNKNOWN_INTERNAL_ERROR",
})

@dataclass(frozen=True)
class SafeAuthEvent:
    code: str
    phase: str
    category: str
    correlation_id: str

def make_safe_event(phase: str, category: str) -> SafeAuthEvent:
    # Never attach request body, exception message, password, or hash.
    if phase not in PHASES:
        phase = "password_verification"
    if category not in CATEGORIES:
        category = "UNKNOWN_INTERNAL_ERROR"
    return SafeAuthEvent(
        code="AUTH_SERVICE_ERROR",
        phase=phase,
        category=category,
        correlation_id=secrets.token_hex(12),
    )

class DemoReporter:
    def __init__(self):
        self.events: list[SafeAuthEvent] = []

    def emit(self, event: SafeAuthEvent) -> None:
        self.events.append(event)

def verify_password_step(candidate: str, encoded_hash: str,
                         verifier, reporter: DemoReporter) -> bool:
    # Production must check hash profile/cost, rate limits, KDF pool.
    try:
        return bool(verifier.verify(encoded_hash, candidate))
    except Exception:
        # Simplified illustration of library error branch. Password mismatch
        # must be handled separately in real verifier implementations.
        reporter.emit(make_safe_event(
            "password_verification", "KDF_INTERNAL_ERROR"
        ))
        # Do not serialize original exception or request.
        raise RuntimeError("Authentication service unavailable") from None

class FailingTestVerifier:
    def verify(self, stored_hash: str, supplied: str) -> bool:
        raise RuntimeError("Synthetic failure")

reporter = DemoReporter()
try:
    verify_password_step(
        "FAKE-PASSWORD-TEST-ONLY",
        "$not-a-real-stored-hash",
        FailingTestVerifier(),
        reporter,
    )
except RuntimeError:
    pass

assert len(reporter.events) == 1
assert reporter.events[0].code == "AUTH_SERVICE_ERROR"
assert "FAKE-PASSWORD" not in repr(reporter.events)
```

**What is right within the example's scope:** `SafeAuthEvent` has no slot for passwords, hashes, tokens, or raw exceptions. Operators still see `KDF_INTERNAL_ERROR`, phase, and correlation ID for debugging.

**Limitations to understand clearly:**

- `raise ... from None` **does not zeroize** exceptions or passwords; it only alters chained-exception display.
- A global error SDK can still automatically capture `locals`, requests, or heaps **outside** events built by `DemoReporter`.
- A unit test on `repr(reporter.events)` does not prove all diagnostic systems are clean.
- The sample code omits DB, Argon2id/bcrypt, MFA, sessions, and anti-brute-force controls.
- In production, **normal password mismatches** must be handled separately; never turn every wrong password into a KDF crash.
- A broad `except Exception` only illustrates the error-reporting path; real systems need specific exception taxonomies and handling.

### 7.1. Never place secrets into `error.context`

Even if an exception `message` is safe, `context`, `extra`, `tags`, breadcrumbs, request URLs, and HTTP headers can still hold secrets. The reporter's data contract must cover **every field the SDK can attach automatically**, not just arguments passed explicitly in code.

## 8. Node.js practice: preventing request objects from leaking to telemetry

JavaScript/Node can hold passwords in strings, `Buffer`s, closures, or request bodies. An exception can drag along objects holding those fields when a framework invokes `captureException` automatically.

The pattern below permits only five diagnostic fields, accepting no `req`, `res`, `error`, or arbitrary objects:

```javascript
const { randomBytes } = require("node:crypto");

const VALID_PHASES = new Set([
  "credential_lookup",
  "password_verification",
  "session_issuance",
]);

const VALID_ERRORS = new Set([
  "DB_UNAVAILABLE",
  "KDF_INTERNAL_ERROR",
  "TOKEN_STORE_ERROR",
  "UNKNOWN_INTERNAL_ERROR",
]);

function makeSafeAuthDiagnostic(phase, category) {
  return Object.freeze({
    code: "AUTH_SERVICE_ERROR",
    subsystem: "auth",
    phase: VALID_PHASES.has(phase)
      ? phase : "password_verification",
    category: VALID_ERRORS.has(category)
      ? category : "UNKNOWN_INTERNAL_ERROR",
    traceId: randomBytes(12).toString("hex"),
  });
}

function exportSafeDiagnostic(event) {
  // Illustrative stub: accepts only application-defined fields.
  return {
    code: event.code,
    subsystem: event.subsystem,
    phase: event.phase,
    category: event.category,
    traceId: event.traceId,
  };
}

const event = exportSafeDiagnostic(
  makeSafeAuthDiagnostic(
    "password_verification", "KDF_INTERNAL_ERROR"
  )
);
if ("password" in event || "authorization" in event) {
  throw new Error("Telemetry schema violation");
}
```

Never call `console.error(error, request)` inside an Auth handler: runtimes or loggers can dump entire objects, including passwords, JWTs, or cookies. Never let default error middleware log bodies for routes like `/login`, `/password/change`, `/reset`, and `/mfa/recovery`.

**The Node.js pattern governs only explicit events.** A V8 heap snapshot, inspector, or crash reporter permitted to read the process can still observe request strings/buffers. Raw dump capture must therefore still be controlled at other layers.

## 9. Reducing core dumps at the OS and container layers

There is no single switch covering every OS, runtime, or cloud platform. Trace the data-collection path **from process to host collector**.

### 9.1. Linux: process-level limits

One way to reduce core-file creation in a service launch shell is:

```sh
# Example for this process and its child processes;
# Does NOT mean all host dump/heap-snapshot mechanisms are off.
ulimit -c 0
exec ./auth-service
```

In **systemd** config, consider:

```ini
# Example service unit snippet.
[Service]
LimitCORE=0
```

Verify results in the **real deployment environment** rather than assuming documentation settings took effect. Core collectors, `core_pattern`, `systemd-coredump`, `ptrace`-privileged tools, container hosts, and standalone heap profilers still require review.

**Never run host-wide changes to “disable all coredumps” without coordinating with operations**: other services may need crash diagnostics. Prefer workload/service-group policies and approved exception procedures.

### 9.2. Containers and Kubernetes

A container may lack broad host privileges, yet a **host collector** can still capture data when the process crashes. Dumps may be written to host directories or uploaded by an agent before the pod terminates.

Points to confirm:

- Process limits actually take effect in the entrypoint/worker, even when a service manager launches outside a shell.
- Are debug/observability sidecars and crash collection enabled?
- Do pod logs, node-level agents, volume mounts, or diagnostic attachments receive secrets?
- Are service accounts, cluster RBAC, and artifact download rights restricted?
- When a pod is OOM-killed, what creates reports and how long is data retained?

**A pod lacking a `core` file does not prove the host or vendor holds no copy.**

### 9.3. Windows and macOS

Windows Error Reporting, LocalDumps, or diagnostic tools can generate **minidumps or full dumps** per policy. macOS has crash diagnostics and varied dump types. Know which report types are enabled, storage paths, access permissions, and sync/upload paths.

Never send Auth service process dumps via email, tickets, or generic file-sharing tools. When retention is needed, classify them as **high-privilege potentially secret-bearing data** with approval, encryption, auditing, and retention limits.

### 9.4. Dump-reduction switches do not replace logger protection

`ulimit -c 0` may curb one class of core dump for that process, yet **does not stop** the app from shipping request bodies, APM from logging local variables, profilers from grabbing heap snapshots, or a SaaS crash SDK. Defensive configurations must combine **app + runtime + OS + host + data pipeline**.

## 10. Runtimes and frameworks: where secrets are captured unintentionally

| Environment | What to inspect | Risk-reduction approach |
|---|---|---|
| **Python** | Exception middleware, traceback formatters, include-locals, interactive debuggers | Exclude bodies/locals, disable public debug mode, enforce event schemas |
| **Node.js/V8** | `process.report`, heap snapshots, inspector, uncaught-exception SDKs | Control auto-reports, inspector permissions, and uploads |
| **JVM/Java** | Error loggers, `-XX:+HeapDumpOnOutOfMemoryError`, `jcmd`, profilers | Audit heap dump flags, paths, permissions, and retention |
| **Go** | Panic traces, runtime debug, OS core dumps | Avoid `fmt`-printing secret objects; manage tracebacks/dumps |
| **.NET** | Exception tracking, managed dumps, profilers, request enrichment | Restrict context, disable broad dumps by default, permission tools |
| **Browser** | Session replay, DOM capture, analytics, component state | Mask inputs at source, reduce third-party scripts, apply CSP |
| **Mobile** | Crash SDKs, breadcrumbs, network request capture, native dumps | Exclude passwords/OTPs/tokens; limit attachments |
| **Native KDF worker** | Native allocators, IPC buffers, exceptions, or OOM | Bound work queues/RAM; apply same dump controls as Auth API |

### 10.1. Python locals and debug exception pages

Standard text tracebacks list only files, lines, and functions; they **do not display all local variables by default**. However, frameworks or IDEs/debuggers can enable displaying locals. On password-bearing routes, that can surface `password_candidate` or `new_password` on debug pages.

Never expose interactive debuggers to public networks. Audit framework exception-handler behavior specifically in production mode.

### 10.2. JVM heap dumps on OOM

Heap dumps help diagnose memory leaks, yet can contain request strings and byte arrays. An auto-dump setting on `OutOfMemoryError` must never default to uploading dumps into an organization-wide shared bucket.

Before grabbing raw heaps, try metrics, bounded allocation profiles, sampling, and reproducing issues with **synthetic credentials** in an isolated environment.

### 10.3. Node diagnostic reports and environment variables

JSON diagnostic reports normally differ from V8 heap snapshots, yet can still capture command lines, process configurations, or other context depending on runtime/settings. Never pass passwords or signing keys in **command-line arguments**.

Environment variables can also leak via diagnostic tooling or process access rights. They are not “impenetrable” memory. If secrets must come from environment variables, govern reporters, process permissions, and issuance/rotation.

## 11. Zeroization: helpful, yet cannot guarantee every copy vanishes

### 11.1. Immutable strings and garbage collection

In Python, JavaScript, and many automatically managed languages, passwords often travel through immutable strings:

```python
password = request_payload["password"]
password_bytes = password.encode("utf-8")
password = None
```

Assigning `None` swaps only one reference. It does not guarantee `password_bytes`, request objects, exception frames, native copies, or freed memory were overwritten.

GC manages object lifetimes and memory reclamation, **not an immediate secure secret-erasure protocol**. Crashes can happen before any cleanup step executes.

### 11.2. Mutable buffers and memory-clearing limits

Some APIs/native libraries allow mutable buffers and zeroization with purpose-built primitives. That can reduce the lifetime of **the exact buffer being controlled**, yet:

- Earlier copies may remain.
- Runtime/JIT may copy or optimize certain operations.
- The HTTP parser may still retain immutable strings.
- Native KDFs may maintain separate buffers.
- Heap/core dumps may be taken while the buffer is actively in use.

Never substitute “we zeroized” for policies restricting crash dumps and report access permissions.

### 11.3. Memory locking does not automatically stop dumps

Memory locking mechanisms help reduce swap-to-disk risks under specific conditions, yet do not block debuggers/core dumps from reading live memory. When deploying them, understand OS limits, resource quotas, fallbacks, and copies in other regions.

### 11.4. Reduce lifetime, copy count, and scope

Practical measures:

1. Never hold passwords in request-scoped objects longer than needed.
2. Never place passwords in caches, durable queues, trace contexts, or retry jobs.
3. Minimize unnecessary encoding/copy conversions.
4. Isolate KDF workers by resource budget while protecting both IPC and dump policies.
5. Never attach secrets to exceptions/messages or long-lived closures.
6. Use mainstream cryptographic libraries; avoid custom zeroization or KDFs without explicit requirements and review.

## 12. Peppers, signing keys, and long-lived secrets

Candidate passwords are typically needed only for a single verify operation. **Peppers, signing keys, or DB credentials** can linger much longer in memory because they serve the entire process lifetime.

### 12.1. Reduce raw key material in the process

Where appropriate, keep keys inside a **KMS/HSM or cryptographic operation service** so the Auth service never receives raw keys. This depends on pepper design, HMAC/signature schemes, latency, permissions, and availability.

**Never claim using KMS means keys cannot leak** if the app calls an API to fetch the raw key and caches it in-process. Distinguish “remote cryptographic operation” from “fetching secret bytes.”

### 12.2. Separate long-lived keys and passwords by policy

- Password hashes must be protected with Argon2id/bcrypt/scrypt/PBKDF2 using proper salts and costs.
- Salts are usually not secret; hash records can still be guessed offline if leaked.
- Peppers, if used, are secrets **outside the password hash DB** and require compatible rotation workflows.
- Signing or token-minting keys affect session forgery risk and require dedicated privilege controls.
- Never place secrets into exceptions, env dumps, process arguments, telemetry, or attachments.

When a crash report contains a signing key, incident scope can exceed asking one user to change a password.

## 13. Operating without full dumps on every incident

Not collecting raw heap/process dumps by default **does not leave operations blind**.

| Debug objective | Safer alternative data | What not to collect |
|---|---|---|
| Slow KDF | p50/p95/p99 verify latency, queue wait, active workers | Candidate passwords or digests |
| OOM | RSS/memory usage, KDF concurrency, aggregate allocation classes | Auto heap dumps sent to wide dashboards |
| DB timeout | Pool saturation, timeout counts, latency | SQL statements with credentials or bind args |
| Login mismatch | Aggregate counters, rate limiting, anti-abuse | Full requests, passwords, emails in public tags |
| Token issuance error | Token-store error codes, TTL buckets | Raw access/refresh tokens |
| Recovery failure | Event codes, phase, technical errors | Reset links, OTPs, recovery codes |
| Crash by release | Build ID, controlled stack summaries | Request locals/body/`Authorization` headers |
| Session security | Revocation counts, stale epoch rejections | Raw session IDs or JWTs |

### 13.1. Escalating granularity as needed

1. Start with metrics and structured events.
2. Compare releases and resource graphs; reproduce bugs with **synthetic** accounts.
3. If profiling is needed, prefer aggregated profiles without object values when possible.
4. If a raw dump is unavoidable, initiate an **exception approval workflow**, isolated storage, designated owner, and retention deadline.
5. After investigation, verify deletion of artifacts and downstream copies per policy.

**Never turn on collect-everything and rely on regex to scrub afterward.** The strongest defense is not creating or distributing secret-bearing artifacts unnecessarily.
## 14. Permissions, storage, and deletion for sensitive crash reports

In some complex incidents, capturing a raw dump may be necessary to diagnose native faults or memory corruption. When that happens, it must be a **controlled exception**, never a default privilege for all engineers or monitoring services.

### 14.1. Approved collection workflow

Before taking a dump from a production Auth service, specify:

- **Purpose:** what diagnostic question cannot be answered with less sensitive telemetry?
- **Scope:** process/instance, dump type, memory regions, duration, and trigger conditions.
- **Risk:** passwords, refresh tokens, signing keys, peppers, or user data that may appear.
- **Approvers:** system owner, security/privacy, and handling owner.
- **Storage:** isolated repository, encrypted, no public sharing, least-privilege accounts.
- **Expiration:** when the report and copies will be deleted, investigation closure criteria.
- **Alternatives:** reproducing with synthetic credentials in an isolated environment.

If these conditions cannot be met, default to **not collecting raw dumps** in production.

### 14.2. Access controls

| Control | Why is it needed? |
|---|---|
| Role-based IAM/RBAC | Someone allowed to view aggregate errors should not necessarily read dumps |
| Separate download rights | Curbs copying artifacts to laptops/tickets |
| Encryption in transit and at rest | Protects transport paths, storage media, and backups as appropriate |
| Access auditing | Tracks who viewed/downloaded/exported data |
| Short TTL and retention | Shrinks how long sensitive artifacts persist |
| No public links | Prevents an exposed URL from becoming dump-read capability |
| Vendor/processor governance | Clarifies who stores, backs up, exports, deletes, and assists investigations |
| Isolated analysis machines | Prohibits syncing dumps to personal folders or unapproved tools |

**Note:** a temporarily signed download link is still a **bearer capability**. If it lives too long or lands in logs/chats, others can use it to pull the dump.

### 14.3. Deletion is more than clicking a “Delete” button

Track copies across collectors, queues, object storage, backups, ticket/chat attachments, personal machines, and search indexes. A vendor may maintain independent retention or backups. Never claim “deleted everywhere” merely by confirming the dashboard no longer displays the report.

Every copy must be governed per policy and allowed contracts. For an active incident investigation, coordinate authorized evidence preservation before deleting; never destroy data arbitrarily and impair forensics or retention obligations.

## 15. Testing with synthetic secrets, never real credentials

### 15.1. Using safe sentinels

A test can construct **completely fake** strings to watch whether telemetry pipelines accidentally copy secrets:

```text
FAKE-AUTH-PASSWORD-TEST-ONLY-001
FAKE-REFRESH-TOKEN-TEST-ONLY-002
FAKE-RESET-TOKEN-TEST-ONLY-003
FAKE-PEPPER-TEST-ONLY-004
```

These are **test markers**, never default passwords/tokens or real seeds. Never put production credentials into tests, screenshots, or tickets.

### 15.2. Test matrix

| Scenario | Expected outcome |
|---|---|
| User enters wrong password | No crash report containing password generated |
| Argon2id verifier throws synthetic error | Event carries error code, no candidate/stored hash |
| DB timeout during login | Request, SQL bind args, and password hashes not serialized |
| Expired reset token | Link/OTP or recovery data not recorded |
| Session issuance failure | JWT, refresh token, or session cookie not logged |
| Browser SDK has session replay on | Password/OTP inputs masked at source, never sent over wire |
| Crash handler captures locals | Production config does not ship Auth handler local variables |
| Synthetic Node/JVM OOM | Dump policy respected; no auto-upload of raw heap to broad dashboards |
| Container/pod failure | Host collector and sidecars create no out-of-policy copies |
| Support engineer accesses dump store | Denied without dedicated role |
| Storage retention job | Managed artifacts and copies deleted per policy |
| Native error in KDF worker | Does not attach raw password buffer or full process image |

### 15.3. Unit testing event schemas

```python
import json

TEST_SECRET = "FAKE-AUTH-PASSWORD-TEST-ONLY-001"

event = {
    "event_code": "AUTH_SERVICE_ERROR",
    "phase": "password_verification",
    "error_category": "KDF_INTERNAL_ERROR",
}
payload = json.dumps(event, ensure_ascii=False)

assert TEST_SECRET not in payload
assert "password_candidate" not in payload
assert "request_body" not in payload
```

This is only a local check on a **sample event**, not proof that all reporters or memory dumps are safe. Also run integration tests with **fake requests** and mock APM/exporters to verify every outbound payload, headers, URLs, breadcrumbs, exception contexts, and attachments.

### 15.4. Do not use real dumps for routine testing

A production core dump can hold live secrets. Never download it to a personal laptop or send it to a third-party analyzer just to grep for `password`. Raw dump testing belongs in an **isolated environment with synthetic secrets** and approved tools.

Even if a sentinel is not found in a dump, never conclude with certainty **no secrets exist**: data may appear in another encoding, split memory regions, native copies, or different timing.

## 16. Incident response when crash reports leak credentials

If a report is found holding plaintext passwords, bearer tokens, peppers, or signing keys, treat it as a **potential secret-leak incident**, not merely a log-formatting bug.

### 16.1. Ordered response steps

1. **Stop further capture:** halt raw report uploads or leaking config; keep safe metrics/events running if possible.
2. **Contain:** identify service, release, timestamp, report type, secret types, and distribution paths.
3. **Restrict access:** lock public links, trim vendor/dashboard permissions, audit download rights.
4. **Preserve evidence:** retain needed samples in an approved isolated store; never paste secret values into tickets.
5. **Assess adversary capability:** exposed secret type, validity window, account scope, and likelihood credentials were used.
6. **Revoke or rotate:** access/refresh tokens, reset tokens, service credentials, peppers, or signing keys under separate plans.
7. **Protect users:** consider forcing password changes, revoking sessions, step-up MFA, and notifications per policy/legal requirements.
8. **Remediate root cause:** turn off auto-dumps, enforce event allowlists, harden SDKs, shorten secret lifetimes/copies, restrict report permissions.
9. **Verify with synthetic secrets:** confirm the fixed error path leaks no data.
10. **Post-incident monitoring:** audit report reads, login anomalies, stale token use, and recurrences.

### 16.2. Do not treat all secrets identically

| Exposed secret | Distinct risk | Response direction |
|---|---|---|
| **Plaintext password** | Immediate login or reuse elsewhere | Assess scope, force change as needed, check unauthorized logins |
| **Password hash + salt/cost** | Offline guessing on adversary hardware | Assess KDF/profile and weak passwords; handle per risk level |
| **Refresh token** | Minting new access tokens, sustaining sessions | Revoke token family/grant; check for reuse |
| **Access JWT** | Calling APIs until expiry or state check denies | Revoke via epoch/denylist/introspection if available; bound remaining window |
| **Reset/recovery token** | Changing password/MFA before expiry | Invalidate unused tokens; audit usage history |
| **Pepper** | Affects credential defenses more broadly | Plan key rotation; assess hash dumps from the same window |
| **Signing key** | Can forge tokens/signatures within key scope | Rotate signing key, govern trust, revoke matching tokens |
| **DB credential** | Direct access to credential store | Rotate secret, review permissions, and audit DB |

**Deleting a report does not invalidate already-copied tokens.** Revocation/rotation must actually take effect in credential-consuming services. For self-verifying JWTs, changing a password hash does not automatically revoke old JWTs if resource servers check only signatures and `exp`.

### 16.3. Notifications must match verified confidence

Coordinate with security/privacy/legal teams to determine notification scope and wording. Never claim “nobody viewed the report” just because download logs are incomplete; nor assume every report was exfiltrated without evidence.

Document clearly which data was **confirmed exposed**, which data **could have been in the dump**, who had access, and investigation limits.

## 17. Case study: Auth service uses Argon2id, yet OOM reports leak passwords

A hypothetical platform has this setup:

- New password hashes use **Argon2id**, unique random salts, and benchmarked cost.
- Auth service receives passwords over TLS and verifies in a worker pool.
- Access tokens have short TTLs; refresh tokens live longer.
- Each pod runs multiple concurrent KDF workers without a pod-wide **memory budget**.
- When a pod OOMs, a diagnostic tool generates a **full process dump** and auto-uploads it to a SaaS dashboard.
- The dashboard is shared with both support staff and operations.
- The dump may contain newly entered passwords, refresh tokens, and some configuration details.

### 17.1. Failure analysis

**First flaw: equating stored hashes with all secrets.** Argon2id protects password verifiers in the database against offline guessing; it does not encrypt raw passwords the Auth service just received to verify.

**Second flaw: automatically dumping memory of a sensitive workload.** Full dumps can snapshot RAM holding secrets before they are freed.

**Third flaw: dashboard access broader than credential-store access.** People barred from reading password hashes in the DB could read sensitive data through the crash pipeline.

**Fourth flaw: KDF config lacks a resource budget.** If one Argon2id run uses memory cost `m`, concurrency times `m` can push the pod past its RAM limit before accounting for overhead and process memory.

**Fifth flaw: unbounded copies and retention.** Reports can replicate to backups, tickets, or personal laptops with no deletion workflow.

### 17.2. Layered remediation

- Cap **KDF concurrency** to the host/pod RAM/CPU budget with bounded queues and backpressure.
- Stop auto-generating/uploading full dumps from the Auth service on OOM; verify configs from runtime down to host collectors.
- Substitute metrics: KDF duration, queue wait, active workers, RSS, OOM counters, and request rate.
- If a raw dump is required to debug, use a synthetic workload or exception workflow with isolated storage.
- Tighten RBAC, encryption/retention, and report access auditing.
- Investigate exposed credentials; revoke/rotate affected tokens/keys.
- Test reporters/middleware with fake passwords and fake tokens.

### 17.3. Why not just lower Argon2id cost?

Lowering the work factor must never be treated as the sole fix for OOM. Examine concurrency, pool size, request flooding, memory limits, retry behavior, native buffers, and capacity. Good KDF tuning balances **offline guessing cost for adversaries** against **availability and server budgets**.

At the same time, never let resource errors cause the app to fall back to a fast hash or allow login when verification fails.

**Lesson:** protecting password hashes at rest and protecting secrets in memory/reports are two independent defensive layers, both essential.

## 18. Common misconceptions

| Misconception | Accurate explanation |
|---|---|
| “Not logging passwords means no leaks” | Heap/core dumps or exception locals can still contain secrets |
| “Every stack trace holds all of RAM” | Text stack traces and memory dumps differ; contents depend on SDK |
| “Stack traces never hold passwords” | Messages, locals, or request enrichment can include them |
| “Minidumps are small so they are harmless” | Can still capture stacks/registers/buffers containing tokens |
| “Regex-masking passwords after dumping is enough” | Binary dumps hold copies/different encodings; cleanliness cannot be proven |
| “Setting `password = None` erases it from RAM” | Immutable strings, GC, and native buffers do not guarantee zeroization |
| “Argon2id protects passwords sitting in RAM” | KDF protects stored verifiers, not candidate plaintext against dumps |
| “Hashes aren't secrets so they can be logged” | Hashes can be guessed offline |
| “With TLS, the report vendor cannot see data” | TLS protects transit; the recipient still processes plaintext reports |
| “Disabling core limits in shell turns off all heap dumps” | Runtime profilers, APM, and host collectors operate independently |
| “Container has no core file so it is safe” | Host/sidecars/vendors may hold copies |
| “Dashboard doesn't display locals so SDK didn't collect them” | May be hidden in UI while still collected/uploaded at source |
| “Support needs full dumps to handle tickets” | Only approved investigators should access them |
| “Deleting the report on dashboard deletes all copies” | Backups, attachments, downloads, and indexes have separate retention |
| “Turning off all telemetry is the only secure way” | Event allowlists and metrics still enable diagnostics |
| “Using passkeys leaves no secrets in RAM” | Session tokens, signing keys, recovery secrets still exist |
| “Zeroization replaces IAM” | Crashes happen before cleanup, and dumps still require least privilege |
| “Can test using production dumps” | Must prioritize synthetic secrets and isolated environments |

## 19. Implementation checklist and self-check questions

### 19.1. Checklist

- [ ] Inventoried every place generating error events, stack traces, locals, heap snapshots, minidumps, and full core dumps.
- [ ] Identified where passwords, OTPs, reset tokens, JWTs, refresh tokens, peppers, and signing keys appear in memory.
- [ ] Disabled default auto-collection/upload of full Auth service process dumps to broad report stores.
- [ ] Error reporters use an **allowlist**; never serialize requests/bodies/user entities into events.
- [ ] Exception messages, breadcrumbs, trace tags/baggage, and URLs contain no credentials.
- [ ] Disabled or bounded capturing locals, request bodies, headers, and interactive debuggers in production.
- [ ] Verified core dump policies across processes, service managers, containers, host collectors, and crash SDKs.
- [ ] Disabled default storage of OOM heap dumps in shared buckets/dashboards.
- [ ] Code minimizes password lifetime, copies, and scope; GC/zeroization limits understood.
- [ ] Native KDF workers/libraries and IPC never put passwords onto durable queues.
- [ ] KDF concurrency, RAM budgets, CPU, and backpressure tuned to mitigate OOM/DoS.
- [ ] Signing keys/peppers have proper secret management, considering KMS/HSM per design.
- [ ] Raw reports created only under an exception workflow with approval, owner, and deadline.
- [ ] Storage has encryption, RBAC/IAM, download auditing, TTL, and vendor governance.
- [ ] Never share dumps via email, tickets, chat, or unmanaged personal devices.
- [ ] Delete and verify downstream copies per retention without promising beyond verified data.
- [ ] Tested with synthetic passwords/tokens and mock exporters; never used production credentials.
- [ ] Runbook ready for leaks of passwords, password hashes, bearer tokens, or signing keys.
- [ ] After password change/recovery/incidents, session/token revocation enforced at consuming APIs.
- [ ] Structured metrics suffice for debugging faults without default raw dumps.

### 19.2. Self-check questions

1. Why can storing Argon2id hashes in the DB still leak plaintext passwords through crash reports?
2. How do stack traces, heap snapshots, minidumps, and core dumps differ?
3. How can an exception message leak a password without any explicit password-logging statement?
4. Why is sending raw `request.body` to APM risky even when using HTTPS?
5. What credentials besides passwords can appear in Auth service memory?
6. Why are full password hashes still sensitive data?
7. What is the difference between an **allowlist event schema** and **blocklist redaction**?
8. Why does `raise ... from None` in Python not guarantee secrets are erased from memory?
9. How do GC and immutable strings affect zeroizing passwords?
10. Does memory locking automatically prevent core dumps from reading secrets?
11. Does `ulimit -c 0` in a Linux shell automatically disable all dumps on the host?
12. Why must both host core collectors and APM SDKs be inspected when apps run in containers?
13. What information can JVM OOM heap dumps or V8 heap snapshots contain?
14. Why should tokens/keys not be placed in service command-line arguments?
15. Which metrics help debug Argon2id/scrypt OOM without full dumps?
16. If a report contains refresh tokens, is deleting the report file enough to stop attackers from requesting new access tokens?
17. Why can a pepper/signing key leaked in a dump affect multiple accounts?
18. Which copies must be audited when deleting a report from a SaaS dashboard?
19. How do you test redaction using fake secrets without introducing new risks?
20. When should a raw production dump be approved and what protective layers must surround it?

**Key takeaway:** **Crash reports are a secret-leak surface independent of the password database.** Stored hashes protected by Argon2id, bcrypt, scrypt, or PBKDF2 with proper salts/work factors do not prevent raw passwords or bearer tokens from being captured out of RAM. Prioritize event allowlists and metrics, avoid collecting full dumps by default, minimize secret lifetimes/copies, govern runtime–OS–host collectors, protect report storage with least privilege and retention, test synthetically, and keep credential revocation/rotation procedures ready should an incident occur.
