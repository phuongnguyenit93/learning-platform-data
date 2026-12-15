# Heap Dumps: When Memory Used to Verify Passwords Becomes Sensitive Data

A **heap dump** is a snapshot or export of the **heap** memory region that a runtime uses to manage objects—such as strings, byte arrays, data structures, request state, and parts of cryptographic library objects. It is typically generated to investigate out-of-memory errors, memory leaks, or performance incidents. However, if a process is handling registration, login, password change, or account recovery, a heap dump can inadvertently capture **newly entered plaintext passwords, reset tokens, session tokens, TOTP secrets, peppers, or other sensitive copies**.

This problem differs from how the database stores password hashes. Applications still must accept the original password **temporarily in memory** to verify or compute a hash. Even if the database stores Argon2id, bcrypt, scrypt, or PBKDF2 with a **unique salt and strong work factor**, that **does not retroactively encrypt plaintext bytes sitting in RAM** and does not guarantee a dump taken at the right instant excludes them.

This lesson belongs to the **Secrets and Memory** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The overall module goals are understanding one-way password hashing and secure verification against offline guessing; distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning costs, upgrading hashes, and protecting logins. The **Heap dump** topic adds another defensive layer: **reducing the likelihood secrets enter memory snapshots, restricting who can trigger/read dumps, managing dumps as confidential data, and responding if a dump leaks**.

**Core principle:** a heap dump is not a harmless debug file. It is a **potential copy of active process data**, and can be far more sensitive than redacted logs.

## 1. What is the heap and what does a heap dump actually record?

A program typically involves multiple storage regions and memory-management structures:

- **Heap:** dynamically allocated region holding objects, arrays, strings, buffers, or similar structures depending on language/runtime.
- **Stack:** region serving function calls and local variables per runtime rules; sometimes locals are just references to heap objects.
- **Native or off-heap memory:** native libraries, mapped regions, direct buffers, memory self-allocated by cryptographic libraries.
- **Registers and OS state:** may appear in low-level process snapshots, though not necessarily in runtime-level heap dumps.

A **heap dump** does not always capture every byte of RAM in a process. Format and scope depend on the environment: a Java HPROF heap dump generally records objects and reference graphs; a V8 heap snapshot describes the object graph and can hold string values; an OS-level **core dump** has a different scope and may include memory outside the managed heap.

| Diagnostic data type | Typical purpose | Can contain plaintext secrets? | Key point to remember |
|---|---|---|---|
| **Heap dump / heap snapshot** | Inspect objects, references, retained size, memory leaks | **Possibly** | Must be treated as sensitive data because objects hold secrets |
| **Core dump / crash dump** | Investigate process state on failure | **Possibly**, including memory outside managed heap | Scope depends on OS/config and format |
| **Thread dump / stack trace** | Inspect threads, stack frames, deadlocks | May expose metadata or values if tooling logs parameters; usually differs from heap dump | Do not treat every thread dump as a full heap copy |
| **Allocation profile** | Aggregate allocation sites/counts | **Tool-dependent**, usually omits object contents | Do not equate aggregated profiles with full dumps |
| **Standard Go pprof heap profile** | Aggregate allocation/in-use object statistics by stack | Normally **does not** hold raw object bytes | Still protect diagnostic endpoints and metadata |
| **Python `tracemalloc` snapshot** | Track allocation locations and sizes | Normally **is not** a plaintext dump of every object | Other tools can capture memory contents more deeply |
| **Application log/tracing** | Observe behavior and errors | Possibly, if code writes secrets | Redacting logs does not mean dumps are clean |

Therefore, never conclude “we only export profiles” or “this tool just calls it a snapshot” without inspecting **which fields it actually collects**. Conversely, do not claim every memory profile contains plaintext passwords like a full heap dump.

## 2. Which secrets can appear in the heap?

In an authentication service, sensitive values can exist on the heap at many moments:

| Data type | Origin | Consequence if exposed |
|---|---|---|
| **Plaintext password** | Request body, input DTO, string, pre/post UTF-8 encoding buffer | Can be used to try logging in, or on other services if reused |
| **Password hash, salt, cost** | Credential record loaded from DB, verifier object | Can aid offline guessing if hashes are stolen |
| **Pepper or password-hashing HMAC key** | Config, secret manager, cache, crypto library | If leaked alongside hashes, weakens the separate defense layer |
| **Reset/recovery token** | Link, request body, challenge structure | Can be used to reset passwords while valid |
| **Session cookie, access/refresh token** | Headers, middleware, auth context, cache | Can grant access without re-entering password/MFA |
| **TOTP shared secret or recovery code** | Enrollment, verification, secret cache | Can help bypass the second factor |
| **API keys/DB credentials** | Environment/config objects, client SDKs | Can widen compromise to other infrastructure |
| **User request data** | Forms, JSON, object models, queues | Risk of personal and business data leakage |

A single dump can hold **multiple copies of the same secret**. For example, a form password passes through the raw request body, JSON parser, DTO, validator, encoding helper, KDF library adapter, and an exception object. Freeing one variable does not prove every copy disappeared.

### Path of a password inside a process

~~~mermaid
flowchart TD
    A["HTTPS request with password"] --> B["TLS termination / framework receives data"]
    B --> C["Body buffer and parser"]
    C --> D["Request object / DTO / validator"]
    D --> E["Encoding and Unicode policy"]
    E --> F["Password KDF verify/hash"]
    F --> G["Store only salted/costed hash in DB"]
    C -. "Copies may remain" .-> H["Heap dump / memory snapshot"]
    D -. "References may remain" .-> H
    E -. "Byte arrays may remain" .-> H
    F -. "Depends on library/native buffers" .-> H
    H --> I["Debug file must be protected like sensitive data"]
~~~

The diagram depicts **risk**, not a claim that every dump definitely contains every secret. Presence depends on **timing**, whether objects remain live or were collected by GC, how the runtime lays out data, and tool granularity.

## 3. Two attack models to distinguish

### 3.1. Database password-hash compromise

Suppose an adversary obtains this table:

~~~text
account_id | algorithm | params | salt | password_hash
u-101      | Argon2id  | m,t,p  | S1   | H1
u-102      | bcrypt    | cost   | S2   | H2
~~~

To recover passwords, they generally must test candidates through the respective password KDF. **Unique random salts** curb cross-account precomputation; **work factors and memory hardness** raise offline trial cost.

### 3.2. Heap dump compromise during password processing

Suppose a dump inadvertently captures:

~~~text
request.password: "<illustrative password example>"
user.passwordHash: "$argon2id$..."
session.refreshToken: "<redacted value>"
runtimeConfig.pepper: "<redacted value>"
~~~

If plaintext is actually present in the dump, the adversary **does not need to crack the password hash to get that plaintext**. If the refresh token is still active, they can attempt to exercise session privileges per system design. If the pepper sits in the same leak scope, the defense layer isolated from the database is degraded.

**Never conflate these two scenarios:** the KDF remains highly valuable when only hashes leak. Yet it does not replace controls over **process memory and diagnostic artifacts**.

### 3.3. Heap dumps are not the only way RAM secrets leak

The same data model applies to core dumps, swap, hibernation, runtime memory introspection, debugging consoles, crash reports, overly verbose trace capture, and dumps sent to support systems. This lesson focuses on heap dumps, yet protection policies must address **every memory-extraction path that can contain secrets**, not just `.hprof` files.

## 4. By what paths are heap dumps created?

Heap dumps can arise from manual actions or automatic behaviors:

1. **Memory leak investigation:** engineers take snapshots to find objects retaining memory too long.
2. **Out-of-memory events:** the runtime is configured to auto-dump when heap is exhausted.
3. **Profilers/inspectors:** diagnostic tools grab heap snapshots, sometimes remotely.
4. **Crash collection:** monitoring systems or agents automatically capture artifacts per config.
5. **Container/VM troubleshooting:** operators pull diagnostics from workloads to hand off to other teams.
6. **CI/staging debugging:** dumps from test environments may contain **copied production data**.
7. **Admin endpoints:** an internal API allows exporting snapshots without strong protection and auditing.

**Do not assume only OS administrators can create dumps.** Depending on the runtime, attach/debug permissions, container privileges, inspector ports, diagnostic endpoints, or service accounts can unlock this capability. Verify **who can trigger dumps**, not just who can read files afterward.

### Categorizing dump-creation paths by risk

| Creation path | Primary risk | Governance control |
|---|---|---|
| Automatic on OutOfMemory | Creates dumps right when many requests/secrets sit in memory | Disable by default in production unless needed; if enabled, enforce approved paths and protections |
| Manual production diagnostics | Operators can access secrets outside their job scope | Approval, least privilege, audit logging, bounded scope and duration |
| Network-exposed profiler/inspector ports | Unauthorized parties can inspect runtime state | Never expose ports publicly; network segmentation, auth/authz, and strict production disablement policy |
| Automatic crash-artifact upload | Dumps can leave the trust boundary to vendors | Control artifact types, encryption, retention, contracts, and read permissions |
| Copying dumps into tickets/chat | Sensitive data spreads to unmanaged places | Block/train, secure transfer channels, DLP, and safer diagnostic alternatives |
| Dumps written to shared volumes | Other users/workloads can read files | Isolate volumes, file permissions, encryption, and TTL-based deletion |

**Important:** simply renaming a file to `debug.bin` or compressing it does not make its contents less sensitive.

## 5. Different runtimes, different exposure profiles

### 5.1. Java/JVM

In many JVM implementations, HPROF heap dumps include live/retained objects, arrays, and strings. A password `String` in a request object, an uncleared `char[]`, or a config object holding secrets can appear if captured in the snapshot. Field names and metadata can make locating where secrets sit easier.

HotSpot JVMs offer an option to **generate a heap dump on `OutOfMemoryError`** if enabled. Production policies must audit dump flags, attach permissions, and output paths. Never enable an option that automatically writes massive secret-bearing files into shared directories merely for debugging convenience.

**Note:** clearing an application-owned `char[]` can shrink how long plaintext stays in that array, yet does not prove parsers, `String`s, JNI, or libraries made no other copies.

### 5.2. Node.js/V8

V8 heap snapshots describe object graphs, strings, and JavaScript data still referenced. A request body holding `password`, middleware objects, module variables holding API keys, or strings captured by closures can turn into sensitive data inside the snapshot.

In Node.js, `Buffer` can hold sensitive bytes; whether those bytes appear completely in a **V8 heap snapshot** depends on allocation mechanism and snapshot scope, given **external/native memory** regions. A V8 snapshot **does not necessarily include every byte of off-heap `Buffer`s**, yet **never conclude secret `Buffer`s are always safe**: referencing objects, source strings, core dumps, or other memory tools can still expose the data.

Using `JSON.stringify(request)` to log can expose passwords without any dump; merely redacting logs likewise does not remove objects from the heap.

### 5.3. Python

Python commonly stores passwords in immutable `str` and `bytes`. The runtime/garbage collector provides no guarantee that all copies are overwritten immediately once objects become unreferenced. **`tracemalloc` snapshots** track allocations and are not full memory dumps of all object values; distinguish them from debuggers or deeper memory-reading tools.

### 5.4. Go and native libraries

In Go, immutable strings and byte slices can reside on the heap depending on escape analysis and runtime behavior. **Standard Go `pprof` heap profiles** focus on allocation statistics and stacks, not full exports of object values. Still, a core dump, debugger, or other snapshot can capture process data.

Password KDF libraries may use native memory, large allocations, and varied cleanup behaviors. Do not infer from “the Java/Go object was GC'd” that native memory was erased, or vice versa.

### 5.5. Browsers/mobile

Password inputs, DOM/JS strings, autofill, and app state can reside in client memory. DevTools heap snapshots should be taken on **test data** whenever possible. If users or malicious extensions can read page contents, keeping passwords in long-lived state, analytics, or browser storage expands the leak surface.

In web apps, JavaScript injected via **XSS** can read data accessible to the page, including password inputs if code/DOM are unprotected; server-side password hashing **does not** solve client-side XSS.

## 6. Why deleting variables or waiting for the Garbage Collector is insufficient

Hypothetical snippet:

~~~text
password = receivePassword()
hash = passwordHasher.hash(password)
password = null
~~~

Setting a variable to `null` normally only **drops a single reference**. It is not a command forcing the runtime to write zeros across every byte holding the secret. What may remain includes:

- Copies from HTTP parsers or string decoders.
- DTOs, validation results, closures, or exception objects holding references.
- Immutable strings lacking in-place erasure support.
- Temporary byte buffers produced by encoding APIs.
- Native allocations inside libraries.
- Memory logically freed but not physically overwritten.
- Caches or async queues holding requests longer than needed.

Even after **GC**, old bytes being erased across all memory regions **is not a general guarantee**. Depending on the GC algorithm, collection timing, and object copying/compaction, memory regions may remain unoverwritten. Moreover, dumps reflect a **point in time**: the secret can sit in a buffer at snapshot time even if code clears it afterward.

### “Memory-hard” does not mean “self-erasing memory”

Argon2id and scrypt use memory resources to raise offline attack costs. **Memory-hardness is not a security mechanism against heap dumps.** Even if a library clears its working areas after computation, the application still must account for plaintext inputs, pre-KDF copies, tokens, peppers, and metadata in the runtime.

Conversely, **never reduce Argon2id memory cost just to make dumps smaller**. Protect dump workflows and bound KDF resources rather than weakening password hashing.

## 7. Principles for reducing secret lifetime and exposure scope

You cannot process a password **without any representation of it in memory**. The practical goal is **minimizing copy count, lifetime, components permitted to see the secret, and extractable artifacts**.

### 7.1. Deliver secrets only where needed

- Isolate authentication APIs from business services that do not need to see plaintext.
- Never pass passwords into event buses, queues, distributed caches, or analytics systems.
- Never put passwords into URLs/query strings; use appropriate transport channels over HTTPS.
- Never store full request objects in middleware caches or telemetry.
- When a request contains both password and metadata, pass only the **required value** into the password KDF function; never pass the whole `request` where debug output might be logged.

### 7.2. Minimize lifetime

- Accept the password, run cheap checks, and compute hash/verify within a tight processing scope.
- Avoid holding secrets across async boundaries unnecessarily; never stash them in long-lived closures or scheduled jobs.
- Never save plaintext passwords to “hash later” when queues back up; use admission control and safe rejection.
- After hashing/verifying, drop references and clear **application-owned mutable buffers** when APIs allow.
- Enforce concurrency limits on KDFs to avoid accumulating many request objects holding secrets in queues.

### 7.3. Be cautious with immutable strings

In many environments, strings are immutable. You cannot guarantee erasing in place a string already created by a framework. Choose APIs accepting **mutable byte/char buffers** when feasible and appropriate, while tracking copies made by frameworks or libraries.

Clearing one buffer **must not be advertised as “the password definitely disappeared from RAM.”** It reduces the lifetime of **one known copy**, without replacing heap-dump permissions and controls.

## 8. Illustrative code: clearing mutable buffers with explicit limits

### 8.1. Node.js: `Buffer.fill(0)` shortens the lifetime of one copy

Pedagogical example using fake passwords:

~~~javascript
import argon2 from 'argon2';

// Illustrates only handling an application-owned Buffer.
// In HTTP handlers, the framework may already have created other JS strings/Buffers.
export async function createPasswordHashFromString(inputPassword) {
  const passwordBytes = Buffer.from(inputPassword, 'utf8');
  try {
    return await argon2.hash(passwordBytes, {
      type: argon2.argon2id,
      memoryCost: 65536,
      timeCost: 3,
      parallelism: 1,
    });
  } finally {
    // Clears this exact Buffer whether hashing succeeds or fails.
    passwordBytes.fill(0);
  }
}
~~~

**Limits to understand before using:**

1. `Buffer.from(inputPassword, 'utf8')` allocates **a new byte copy**. The immutable JS string `inputPassword` can still remain in memory; `fill(0)` **does not erase that string**.
2. HTTP parsers, validation frameworks, and libraries may still hold other copies.
3. Never hand `passwordBytes` to an async task that still reads it after `finally` executes; zeroing memory prematurely breaks correctness.
4. Confirm the password hashing library **genuinely supports `Buffer` in your exact version**, alongside byte/Unicode limits and KDF concurrency policies.
5. The Argon2id parameters here are illustrative only, not automatically approved defaults for every system.

**Never log `inputPassword` or `passwordBytes` to verify clearing worked.** Test using synthetic data and avoid printing secrets to the console.

### 8.2. Java: handling `char[]` and clearing application-owned arrays

~~~java
import java.util.Arrays;

public final class PasswordInputExample {
    public static byte[] examplePasswordProcessing(char[] supplied) {
        try {
            // Pseudocode: real implementations need consistent Unicode encoding,
            // a vetted password KDF, and no plaintext retention.
            return approvedPasswordKdfHash(supplied);
        } finally {
            Arrays.fill(supplied, '\0');
        }
    }

    private static byte[] approvedPasswordKdfHash(char[] supplied) {
        throw new UnsupportedOperationException(
            "Contract illustration; use a real KDF library"
        );
    }
}
~~~

In this example, `supplied` is treated as an array the method **is allowed to clear**. Real code requires explicit ownership agreements: if the caller still needs `char[]`, clearing in the callee breaks functionality. Additionally, `Arrays.fill` does not clear other copies in `String`, parsers, or native byte buffers. Do not treat the example above as a complete KDF implementation.

### 8.3. When must you NOT zero a buffer?

- When the library still needs the buffer to finish an asynchronous operation.
- When the buffer is owned by another component and legitimately shared.
- When the processing function has returned while a job still uses the same data.
- When mistimed clearing causes verification failures or data corruption.

The right policy is **explicit ownership and lifecycle**, not reflexively calling `fill(0)` everywhere.

## 9. Peppers, KMS/HSM, and memory boundaries

**Salt** is public, per-hash data typically stored alongside the hash. **Pepper** is a server-side secret that can help mitigate risk when **only the hash database is compromised**. However, if code loads the pepper from a secret manager and stores it as a string on the heap for the entire process lifetime, a heap dump can contain that secret.

A system using a pepper must weigh:

| Design | Strength | Risk with heap dumps |
|---|---|---|
| Pepper hardcoded in source/config | Virtually no operational security benefit | Exposed in source code, binaries, dumps, and artifacts |
| Pepper read from env and kept in JS/Java string | Easy to implement, but creates a process copy | Dumps can capture string/config objects; core dumps capture even more |
| Pepper fetched from secret manager and cached in memory | Separated from DB, supports access control | Cache can still appear in dumps; needs TTL/permissions/rotation |
| HMAC key held in HSM/KMS, app sends data for signing/MAC operation | Reduces risk of key appearing in app heap if protocol fits | Inputs/responses can still sit in RAM; API must restrict scope and permissions |

Do not assume using KMS/HSM guarantees secrets **never** appear in application memory. If an API returns **key material** to the process, that value can still be dumped. Only when cryptographic operations actually run inside the key-protection boundary and **raw keys are never exported** does the exposure boundary meaningfully shift.

**Peppers do not replace KDFs with salts and work factors**, and KMS does not replace heap-dump management. If a pepper may have been extracted from a dump, assess key rotation, strategies for regenerating hashes from valid plaintext or resets, and impact on already-exposed hash data.

## 10. Managing heap dumps as confidential artifacts

Measures reducing secrets in memory only shrink exposure probability/scope. **Permissions to trigger and read dumps** form the critical barrier if a dump must ever exist.

### 10.1. Dump creation policy

- **Do not automatically generate full heap dumps in production** without an evaluated and approved need.
- When investigation requires one, create a ticket stating purpose, owner, scope, duration, approver, and authorized viewers.
- Prefer metrics, redacted stack traces, aggregated allocation profiles, or reproducing with **synthetic data** before deciding a full dump is necessary.
- For production dumps, confirm risk-mitigation steps, storage and deletion paths, size quotas, and transport mechanisms beforehand.
- Never enable profilers or inspectors on public network interfaces, and never leave dump endpoints open to all staff.

### 10.2. Storage policy

| Control | Objective |
|---|---|
| **Data classification** | Treat dumps as potentially holding credentials, PII, and secrets—not “ordinary technical logs” |
| **Encryption at rest** | Reduce risk if storage media or objects are copied without key access |
| **TLS and dedicated transfer channels** | Prevent leaks when transferring dumps to approved analysts |
| **Least privilege/RBAC** | Only required personnel may trigger, download, analyze, and delete |
| **Key management and access logging** | Enable auditing decryption/downloads and revoking access |
| **Controlled short retention** | Prevent dumps from lingering for months in buckets/tickets/backups |
| **Ban public URLs and uncontrolled sharing links** | Prevent artifact leaks via cloud misconfiguration or forwarding |
| **Policy-based DLP/metadata scanning** | Detect dumps sent to improper channels |
| **Deletion and copy verification** | Clean up caches, downloads, artifact mirrors, snapshots/backups per feasibility and policy |

**Never use plain email, unrestricted tickets, wide team chats, or public object storage** to transfer a production dump. If vendor analysis is necessary, obtain approval and appropriate data-processing terms.

### 10.3. Where else can a deleted file still exist?

Deleting the original file does not necessarily remove:

- Copies downloaded to engineers' laptops.
- Temporary files created by analysis tools.
- CI/CD artifacts or profiler logs.
- Auto-synced copies in cloud drives.
- Object versions, snapshots, backups, or policy archives.
- Copies handed to third-party support.

In properly encrypted storage environments, **cryptographic erasure** (destroying data encryption keys) can help render residual copies unreadable, provided keys are managed separately and cannot be decrypted via key backups. Never claim all copies are deleted merely because a `delete` command succeeded.

## 11. Dump permissions and container/cloud environments

Running a service in a container does not inherently secure it against heap dumps. Actual conditions depend on process privileges, host, Kubernetes, runtime, cloud IAM, and diagnostic tooling.

### Boundaries to verify

1. **Attach/debug permissions:** who can attach a profiler or debugger to the process?
2. **Filesystem read permissions:** which volume holds dumps, and what are file modes and groups?
3. **Workload privileges:** does the container run with least privilege or excessive capabilities?
4. **Artifact export paths:** do sidecars, agents, log collectors, or support bundles auto-upload dumps?
5. **Network exposure:** are debugging/profiling ports public, is port-forwarding uncontrolled, or are diagnostic APIs unauthenticated?
6. **Cloud IAM permissions:** who can read dump objects, generate presigned URLs, inspect backups, or alter retention policies?
7. **Staging environments:** are production data copies or real accounts used to reproduce bugs?

**Do not grant broad production debugging permissions just for “operational convenience.”** Use time-bounded, just-in-time approvals, auditing, and role separation where possible. An organization can let engineers view **memory usage metrics** without letting them download full heaps.

## 12. Optimizing observability without full heap dumps

Not every memory bug requires dumping every object. Start with less sensitive signals:

- Heap size, RSS, memory limits, garbage collection pauses, and allocation rates.
- KDF latency, concurrent task counts, and KDF queue wait times.
- Pending request counts, HTTP body size histograms, timeouts, and retry rates.
- Aggregated stack-based allocation profiles without capturing object values.
- Cache sizes, object counts, TTLs, and retained reference counts by non-sensitive type.
- Reproducing load in staging with **fake accounts and passwords**.
- Heap dumps from environments running **synthetic data** when bugs reproduce without production data.

### Why can Argon2id/scrypt cause memory pressure?

Memory-hard KDFs intentionally use memory to raise offline guessing costs. If each Argon2id call is configured for `M=64 MiB` and the system allows `C=8` concurrent runs, configured working memory is roughly:

\[
M_{\mathrm{KDF}}\approx C\times M=8\times64=512\ \mathrm{MiB}.
\]

This is an **illustrative capacity calculation**, not a default configuration. Total RSS also includes application heap, overhead, memory allocators, native buffers, stacks, and caches. For Argon2id and scrypt, KDF memory may reside **outside the heap managed by JVM/V8**; a heap dump will not necessarily show the entire memory footprint causing OOM.

Therefore, before taking a dump to explain OOM, distinguish:

~~~text
Managed heap pressure:
  objects, requests, cached strings, retained closures

Native/external memory pressure:
  KDF work areas, native allocations, direct buffers

Container/OS pressure:
  combined RSS, memory limits, page cache and other processes
~~~

If OOM stems from excessive concurrent memory-hard KDFs, a full heap dump can both **fail to reflect native allocations** and create a huge sensitive file. Investigations should combine process memory metrics and KDF concurrency bounds.

## 13. Practical scenario: dumping on out-of-memory

Suppose a login service has these characteristics:

~~~text
Argon2id memory cost         = 64 MiB / verification (example)
Max concurrent verifications = unbounded
Incoming login requests      = sudden spike
Production heap dump on OOM  = enabled
Dump storage                 = shared container directory
~~~

A wave of bot requests can spike verification counts and RAM consumption. When the process OOMs, diagnostic settings automatically write a dump. If the dump retains request objects or secrets on the heap, a **resource-exhaustion** attack can yield **sensitive artifacts**, even though the adversary could not read RAM directly while sending requests.

**Multi-layered fix:**

1. Enforce rate limits and input size limits before expensive KDF calls.
2. Cap concurrent KDF executions with bounded queues.
3. Never automatically drop work factors under load; tune capacity and admission controls.
4. Re-evaluate automatic production dump generation.
5. Where dumps are permitted, store in permissioned, encrypted locations with retention.
6. Monitor whether agents/volumes create or upload dumps unexpectedly.

**You cannot fix everything merely by “disabling heap dumps”**; that only closes one leak vector. The service still needs DoS protection, secret-in-memory hygiene, and protection for other artifacts.

## 14. Approval workflow for creating and using production dumps

A practical workflow may include these steps:

~~~mermaid
flowchart TD
    A["Issue requiring investigation"] --> B{"Solvable via metrics/aggregated profiles?"}
    B -->|Yes| C["Investigate without dumping object contents"]
    B -->|No| D["Assess sensitive-data exposure risk"]
    D --> E["Approve scope, permissions, storage path, and TTL"]
    E --> F["Generate dump via approved tool"]
    F --> G["Encrypt, restrict access, audit reads"]
    G --> H["Analyze inside controlled environment"]
    H --> I["Record secret-free findings"]
    I --> J["Revoke access, delete artifact and copies per policy"]
    J --> K["Verify retention compliance and close ticket"]
~~~

A short checklist before clicking “take heap dump”:

- Who requested it? What is the concrete diagnostic question?
- Can it be reproduced with fake data or solved using an allocation profile?
- Are plaintext passwords, refresh tokens, or peppers actively being processed?
- Who has read access, who will receive the file, and over what channel?
- Is the file encrypted at write time or at least in protected storage?
- Will it auto-sync to cloud drives/tickets/backups?
- Who owns deletion, and how is deletion verified?
- Is security/privacy review needed before any external sharing?

**End-user consent must not be treated as a default substitute for internal security governance**: dump data can belong to many users simultaneously and also contains organization-managed infrastructure secrets.

## 15. When a heap dump is discovered exposed

A heap dump left in a public bucket, mistakenly shared in a ticket, or uploaded to an unapproved system must be treated as a **potential secret-leak incident**, not merely a documentation mistake.

### Response steps

1. **Contain further exposure:** revoke share links, block public access, stop automatic uploads, and preserve evidence per incident procedures.
2. **Record scope:** which service emitted the dump, timestamp, file/copy count, who had access, whether backups or downloads occurred.
3. **Classify potential contents:** plaintext passwords, password hashes/salts, peppers, session tokens, recovery tokens, TOTP secrets, personal data.
4. **Investigate inside a controlled environment:** do not distribute the dump further asking multiple people to hunt for secrets. Investigation output should be **summary statistics/data categories and minimal evidence**, never copying plaintext into reports.
5. **Prioritize revoking live secrets:** refresh tokens, API keys, infrastructure credentials, reset/recovery tokens, or peppers if exposure risk is assessed.
6. **Evaluate affected accounts:** whether plaintext passwords appeared, hashes/salts leaked, MFA secrets leaked, or sessions remain active; decide appropriate resets/reauth/session revocation.
7. **Notify and comply:** coordinate security, privacy, legal, and operations based on evidence and applicable obligations; avoid overstated claims.
8. **Fix root cause:** correct dump generation settings, file/bucket permissions, sharing workflows, secret copies, and observability data.
9. **Post-incident verification:** confirm no other paths auto-create or upload dumps insecurely; update runbooks and tests.

### Responses by potentially exposed secret type

| Data present in dump | Risk | Actions to evaluate |
|---|---|---|
| Plaintext passwords of some requests | Immediate login or reuse elsewhere | Password reset/rotation for affected accounts; check MFA and sessions |
| Password hashes + salts | Offline cracking risk | Evaluate KDF/cost and scope; force password changes where warranted |
| Pepper or HMAC keys | Degrades extra layer for related hashes/tokens | Rotate per design; evaluate alongside leaked hash data |
| Session/refresh tokens | Access privileges may be replayed | Effective revocation/epoch/rotation across token-consuming services |
| Active reset tokens | Can change passwords if accepted | Invalidate challenges, check replay, reissue securely if needed |
| TOTP secrets/recovery codes | Can bypass second factor | Re-enroll/revoke affected factors and notify appropriately |
| API keys/DB credentials | Can widen system compromise | Rotate, reduce privileges, audit usage, assess lateral movement |

**Do not claim every password of every account leaked solely because one dump was found.** Assess exact timing, process scope, and evidence. Equally, never claim “no impact” just because the database uses Argon2id if the dump could contain plaintext.

## 16. Protecting the password lifecycle even when heap dumps exist

Heap dump controls **do not replace** password hashing design:

| Task | Password hash requirement | Relation to heap dumps |
|---|---|---|
| **Registration** | Hash passwords with Argon2id/bcrypt/scrypt/PBKDF2 and unique CSPRNG salt | Plaintext exists briefly in request/KDF; never log or dump casually |
| **Login** | Verify with stored hash's salt/cost | Never generate a new salt during verify; limit request body and copies |
| **Password change** | Verify old credential, hash new password with fresh salt and current cost | **Two plaintexts** may coexist in the same request; manage lifetimes carefully |
| **Password reset** | Verify token TTL/single-use, compute new KDF hash with fresh salt | Both reset token and new password can appear together on the heap |
| **Rehash after login** | Compute replacement hash from freshly verified plaintext, CAS update | Never queue passwords for long-delayed async hashing |
| **MFA** | Protect and verify second factor | TOTP secrets/recovery codes/session state are other secrets that can reside in memory |
| **Response after DB leak** | Evaluate offline cracking and upgrades/rotation | Never assume rotating current hashes erases old dumps/backups |

### Salt is not pepper

Salts typically appear in the database and can also appear on the heap; **that by itself is not a secret-key leak**. Peppers are secrets requiring stricter control. When evaluating a dump, distinguish **public salts** from **peppers whose exposure can degrade extra protections**, rather than labeling both as the same class of secret.

### Strong password hashes do not justify putting plaintext into queues

To cope with high load, a common flawed design is:

~~~text
HTTP request with plaintext password
       -> push request/password onto message queue
       -> minutes later worker runs Argon2id
~~~

This keeps plaintext alive longer in memory, queues, backups, and monitoring systems. A better approach handles hashing in a controlled path with a **KDF semaphore, bounded waits, and controlled overload rejection**, or redesigns the business workflow so **passwords are not collected** until ready for processing.

## 17. Common conceptual and implementation mistakes

| Misconception/mistake | Why is it wrong? | Remediation |
|---|---|---|
| “Database hashes with Argon2id so dumps have no plaintext” | Request passwords may still sit in RAM pre-KDF | Protect memory artifacts and minimize secret lifetimes |
| “Calling GC wipes passwords clean” | GC does not promise overwriting all byte copies | Wipe mutable buffers when suitable; do not depend on GC |
| “`password = null` makes the password disappear” | Drops only one reference | Map all copies and ownership |
| “Heap snapshots always contain all of RAM” | Full heap dumps differ from core dumps/native memory | Identify tool format and scope |
| “Go pprof heap profile dumps every plaintext object” | Normal profiles are allocation stats, not raw heap | Classify artifacts accurately while still protecting endpoints |
| “Node Buffers live outside V8 heap so they can never leak” | JS strings and other memory artifacts may remain | Never treat invisibility in one tool as a guarantee |
| “Just calling `fill(0)` solves heap dumps” | Strings/parsers/native buffers can hold other copies | Reduce copies, manage lifecycles, restrict dumps/access |
| “Pepper in environment variables can't enter the heap” | Code can copy it into config objects | Manage secrets properly and avoid caching/dumping |
| “KMS always keeps keys outside the process” | Some APIs return raw secrets/keys to the process | Check actual API and key boundaries |
| “Heap dumps are just debug files; fine to attach to tickets” | May contain passwords, tokens, personal data | Encryption, RBAC, retention, secure channels |
| “Deleting the dump on the server is enough” | Downloads, backups, object versions may exist | Trace all copies and verify handling |
| “Lower KDF cost to reduce dumps/OOM” | Weakens offline guessing defense | Limit concurrency, adjust capacity |
| “Disabling dumps removes all memory risk” | Core dumps, profilers, logs, and debug access can still leak | Control multiple diagnostic paths |
| “Every dump definitely contains passwords” | Depends on timing, heap contents, and tool | Investigate based on evidence; avoid overclaiming |
| “A leaked heap dump means every password must be reset” | Actual secret scope may be narrower | Classify and respond by potentially exposed data types |

## 18. Practical scenarios

### Scenario A — Dump uploaded to a support ticket

An engineer debugging a memory leak attaches `heap.hprof` from production to a ticket accessible across many departments.

**Analysis:** The dump can contain plaintext passwords, secrets, and personal data. Revoke access, identify who downloaded it, preserve evidence in a controlled channel, classify contents/scope per security workflow, and delete unneeded copies. Never copy passwords from the dump into the ticket as proof.

### Scenario B — OutOfMemory with concurrent Argon2id

An application has no limit on concurrent Argon2id verifications. Bot traffic exhausts container memory; the runtime auto-writes a heap dump into a public artifacts directory.

**Analysis:** This combines **DoS and artifact-exposure risks**. Add a KDF semaphore, bounded queues, request rate limits, production dump policies, and secure storage paths; do not lower Argon2id cost.

### Scenario C — Dev team zeroed the byte buffer

A hashing function uses `Buffer.fill(0)` in `finally`. The team claims all passwords have disappeared from RAM.

**Analysis:** Only one buffer was zeroed. The input string, parser buffers, validation objects, and other copies may remain. Zeroization helps, yet **is not absolute proof** against heap dumps.

### Scenario D — Pepper loaded from secret manager

The server fetches a pepper at startup and keeps it in a global string variable for fast calls. A heap snapshot is taken while debugging.

**Analysis:** The pepper can appear in the process heap. Evaluate dump permissions, caching, rotation, and where appropriate use non-exportable keys via HSM/KMS. Never assume “pepper stored in secret manager” means no copy exists on the application host.

### Scenario E — Go heap profile mislabeled as a heap dump

The system collects a pprof heap profile to measure allocations. Someone concludes the file definitely contains every token currently in RAM.

**Analysis:** Standard Go heap profiles report allocation/stack metrics, not full raw memory dumps. Identify the artifact type accurately before describing risk. Still, profiling endpoints and metadata need proper permissions, and core dumps can capture other sensitive data.

### Scenario F — Passwords sitting in an async queue

The registration endpoint lets each request wait several minutes in an in-memory queue with plaintext while waiting for a KDF slot. A snapshot is taken when latency spikes.

**Analysis:** Long queues mean many secrets coexist and extend retention time. Cap queue depth, apply admission control, fail fast safely on overload, or adjust when passwords are collected. Never push plaintext onto durable queues.

### Scenario G — Responding when a dump holds refresh tokens

A dump accidentally becomes public and is found to contain some active refresh tokens. The team only forces users to change passwords.

**Analysis:** Changing passwords does not automatically revoke tokens. Revoke refresh tokens, bump security/session epochs, and ensure downstream APIs enforce them; also assess plaintext passwords/hashes/peppers and other secrets.

### Scenario H — Debugging staging with real data

Staging receives a copy of the production database, and some operator accounts use real passwords. The team takes a dump and puts it into an internal training dataset.

**Analysis:** Staging is not automatically less sensitive if it uses real secrets. Use synthetic data, environment separation policies, dump protection permissions, and avoid reusing production credentials.

### Scenario I — Conflating core dumps and heap dumps

Someone reviews a JVM heap snapshot, sees no native KDF memory, and declares there is zero process-level secret leak risk.

**Analysis:** JVM snapshots do not necessarily cover native allocations. Distinguish heap, off-heap, and core dumps; not seeing a secret in **one artifact type** does not prove it is absent from all memory artifacts.

### Scenario J — Dump exposure discovered two weeks later

An organization discovers an old dump file was briefly public, with no clear log of who downloaded it. The team deletes the file and concludes there is no impact because current config was fixed.

**Analysis:** Already-downloaded copies may still exist. Check access logs, the scope of secrets that could have been in the dump at that time, perform risk-based rotation/revocation, notify per obligations, and inspect copies/backups. Fixing current config does not erase past exposure.

## 19. Acceptance test suite

| Test case | Expected result |
|---|---|
| Inspect production config | No automatic full heap dump enabled outside approved policies |
| Trigger synthetic OOM in test env | Artifact creation/storage matches config; no uncontrolled uploads |
| Normal user tries dump endpoint | Denied; no sensitive snapshot/profile exposed |
| Operator without prod debug permission | Cannot manually trigger or download heap dumps |
| Time-bounded approved operator | Access works only within scope and is audited |
| Dump created in permissioned storage | File never lands in public directories or shared artifacts |
| Transferring dumps between environments | Protected channel and recipient authentication enforced |
| Dump retention TTL | Files/copies processed on schedule per policy |
| Copies in versioned buckets/backups | Inventoried with an appropriate handling plan |
| Crash report auto-upload | Does not carry full heap dumps outside trust boundary unapproved |
| Using memory profile instead of dump | Can inspect allocation metrics without storing raw object values where supported |
| Java `String` and `char[]` with fake secrets | Assess snapshot presence; never use real data |
| Node.js strings and `Buffer` with fake data | Understand snapshot type, external memory, and limits of `fill(0)` |
| Go pprof heap profile | Not misclassified as a full raw heap dump |
| Python `tracemalloc` snapshot | Not mistaken for a file holding all object values |
| Valid password verify | Uses stored salt/cost, never generates fresh salt on verify |
| New hash creation | Approved KDF, fresh CSPRNG salt, policy-compliant cost |
| Very long input test | Bounded before KDF; never retained unboundedly in queues |
| High concurrent KDF requests | Semaphore, bounded queue, and RAM/CPU caps enforced |
| Off-heap KDF memory usage | Monitors both RSS/native allocations and managed heap |
| After hashing, app-owned mutable buffers | Zeroed at the right point where supported without breaking async work |
| After buffer zeroing, JS/Java strings may remain | Docs and tests make no promise of total RAM erasure |
| Secrets excluded from queues/logs/analytics | No plaintext passwords or raw tokens in secondary artifacts |
| Pepper from secret manager | Verify key boundaries, cache lifetime, and memory permissions |
| Simulate dump with active fake tokens | Revoke/rotate playbook executed and verified downstream |
| Simulated public dump detection | Incident response / sharing-revocation workflow executes |
| Incident scope classification | Neither assumes every account is hit nor denies risk without evidence |
| Users required to reset after incident | Proper TTL/single-use tokens, fresh hashes, and session revocation |
| Support or ticket containing sensitive artifact | Controls prevent sharing, restrict access, and delete per procedure |
| Inspect logs/traces/test reports | No plaintext passwords, peppers, reset tokens, or TOTP secrets |

**Never take real production dumps just to test whether plaintext appears.** Create **synthetic** accounts and secrets in an isolated environment to test tools/types; production testing should prioritize **verifying policies, permissions, and configurations**. When a real dump is needed for an investigation, follow approval and secure-handling workflows.

## 20. Operational checklist

- [ ] Distinguished full heap dumps, core dumps, heap profiles, `tracemalloc`, and thread dumps; never conflate data granularity.
- [ ] Classified dumps as artifacts potentially containing credentials, tokens, and personal data.
- [ ] Inventoried automatic runtime dump settings and production attach/debug permissions.
- [ ] Zero uncontrolled public inspector/profiler ports or dump APIs.
- [ ] Approval/justification process exists before taking full production dumps.
- [ ] Prefer metrics, aggregated allocation profiles, or reproducing on synthetic data.
- [ ] Store dumps with least privilege, encryption, auditing, and time-bounded retention.
- [ ] Never share dumps via public buckets, broad tickets/chats, or unprotected email.
- [ ] Process exists to manage downloaded copies, artifact mirrors, cloud backups, and post-investigation deletion.
- [ ] Plaintext passwords never enter logs, queues, long-lived caches, or telemetry.
- [ ] App-owned mutable buffers handled/cleared where appropriate; never assume GC erases all copies.
- [ ] Never hold plaintext in closures/async queues longer than strictly needed.
- [ ] Peppers/API keys/TOTP secrets have appropriate caching, read permissions, and rotation policies.
- [ ] Verified whether KMS/HSM keeps keys outside the process or returns raw keys to memory.
- [ ] New password hashes still use approved Argon2id/bcrypt/scrypt/PBKDF2 with unique CSPRNG salts and benchmarked work factors.
- [ ] Verification uses stored salt/cost; never generates a fresh salt in the login path.
- [ ] Rate limits and KDF concurrency bounds enforced; never lower cost merely to dodge OOM.
- [ ] Monitor both managed heap and native/RSS when using memory-hard KDFs.
- [ ] Playbook ready for dump exposure: containment, scope, revocation/rotation, notification, and remediation.
- [ ] Tested permissions, retention, artifact uploads, OOM behavior, and responses using fake data.

**Conclusion:** **A heap dump is a snapshot capable of capturing live secrets inside the application**, so it must never be treated as a harmless debug file. Password KDFs with salts and work factors remain vital for protecting hashes in the database against offline guessing, yet **do not protect plaintext passwords, session tokens, or peppers if they enter an unauthorized dump**. Good design combines **minimizing secret copies and lifetimes**, understanding the limits of buffer zeroing/GC, distinguishing heap dumps from core dumps and allocation profiles, **strictly governing dump creation, storage, sharing, and deletion**, and staying ready to revoke secrets and respond to incidents if artifacts leak. The goal is not promising RAM never holds passwords, but **reducing risk and controlling every path that turns transient memory data into long-lived stealable data**.
