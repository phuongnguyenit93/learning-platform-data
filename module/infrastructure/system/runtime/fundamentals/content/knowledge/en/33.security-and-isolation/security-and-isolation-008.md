# Sensitive Data in Environment, Memory, Logs, and Dumps

A program may protect data well in its database while still leaking secrets through environment variables, process memory, logs, or diagnostic files during an incident. These locations are often treated as implementation details, yet they can hold passwords, access tokens, private keys, personal data, request contents, or business state. Protecting sensitive data must therefore follow the entire data lifecycle: from when it is provisioned to the process, used in memory, passed through observability components, until it is written into dumps or erased.

This lesson belongs to the **Security and Isolation** chapter of the **RUNTIME_FUNDAMENTALS — Understanding runtime independently of programming languages** module. In this module, runtime refers to the runtime of programs and software in general, not belonging to a single programming language. The lesson focuses on four areas where leaks commonly arise: the process environment, runtime memory, logs/telemetry, and diagnostic dumps. We will examine which data needs protection, who can read it, how to minimize its exposure window and scope, how to control recording/collection, and how to verify that secrets are not unintentionally disseminated.

After this lesson, you can:

- Identify sensitive data and classify it by impact level.
- Describe the path of a secret from its provisioning source to usage sites and potential leak locations.
- Understand risks of passing secrets via environment variables and process arguments.
- Reduce the scope, lifetime, and copy count of sensitive data in memory.
- Distinguish logs, traces, metrics, core dumps, heap dumps, and crash reports.
- Design logging with allowlists, redaction, and data minimization.
- Control access, retention, encryption, and sharing of dumps.
- Apply least privilege and process/container isolation.
- Build a response process when secrets are recorded into logs or dumps.
- Test to detect data leaks across diagnostic channels.

## 1. Sensitive Data in the Runtime

**Sensitive data** is data whose unauthorized reading, modification, disclosure, or misuse can harm individuals, organizations, or systems. Sensitivity depends on context, access privileges, and impact if exposed.

Common examples:

- **Credentials:** passwords, API keys, access tokens, refresh tokens, session cookies.
- **Cryptographic material:** private keys, signing keys, encryption keys, seeds, and recovery codes.
- **Personal data:** names, addresses, emails, phone numbers, personal identifiers, locations.
- **Financial data:** payment details, account numbers, transactions, or billing records.
- **Business data:** contract contents, customer data, strategies, internal configs.
- **Operational data:** internal endpoints, topology, resource names, system info that could aid attacks.
- **Authentication context:** authorization headers, session identifiers, identity claims, and authorization details.

Not all internal data carries the same protection level. A public endpoint and a private key should not be handled identically. Classification helps determine what may be logged, who may view dumps, and appropriate retention periods.

### 1.1. Secrets Differ from Personal Data

Secrets typically authorize actions when used, such as logging in or signing requests. Personal data may not directly grant access rights, yet still requires protection for privacy, legal obligations, or misuse risk. A single payload can contain both kinds.

### 1.2. Sensitive Data Does Not Reside Only in Databases

When a request is processed, data can appear in:

- Environment variables and process configuration.
- Stack, heap, registers, thread-local storage, and buffers.
- Caches, queues, and object pools.
- Logs, traces, metric labels, and error reports.
- Core dumps, heap dumps, crash dumps, and VM snapshots.
- Temporary files, swap, or diagnostic storage devices.

A copy created for debugging can outlive the original data. Hence, examine the entire data flow rather than controlling only the primary store.

## 2. Lifecycle and Data Exposure Surface

A secret typically passes through these stages:

1. Created or fetched from a secret manager.
2. Provisioned to the process via a deployment mechanism.
3. Parsed or converted into objects/byte buffers.
4. Used to authenticate, sign, decrypt, or access services.
5. Potentially copied into requests, caches, exceptions, or telemetry.
6. Freed, expired, or replaced during rotation.

~~~mermaid
flowchart TD
    A["Secret manager / secure source"] --> B["Deployment / process startup"]
    B --> C["Environment / file / handle"]
    C --> D["Process memory"]
    D --> E["Operation / request"]
    E --> F["Log / trace / error"]
    D --> G["Core / heap dump"]
    F --> H["Log storage / observability platform"]
    G --> I["Diagnostic storage / support bundle"]
    H --> J["Retention / access / deletion"]
    I --> J
~~~

The diagram shows possible paths, not that every application uses all channels. Each arrow is a boundary requiring defined permissions, purpose, retention, and protection mechanisms.

### 2.1. Data-Flow Inventory

For each category of sensitive data, document:

- Creation/provisioning source.
- Processes, services, or users permitted to read it.
- Where the data is forwarded.
- Whether it is serialized, cached, or copied.
- Whether it can appear in logs/dumps.
- Expected lifetime.
- How rotation, revocation, and deletion work.

This inventory helps uncover indirect leaks—for instance, a token not logged directly yet embedded in a URL recorded in access logs.

## 3. Classification and Data Minimization

Not all data needs to be preserved verbatim at every layer. A useful principle is to collect, transmit, and store only the data needed for a specific purpose.

### 3.1. Classification by Consequence

An illustrative classification:

| Level | Example | Handling |
|---|---|---|
| Public | Published product name | May be logged as needed |
| Internal | Service name, operational status | Restricted per internal policy |
| Sensitive | Email, customer identifier, private business content | Minimize, mask/encrypt, restrict access |
| Privilege-granting secret | Password, token, private key | Do not log; provision over protected channel; rotate/revoke |

Level names and exact rules vary by organization. What matters is tying each level to concrete actions.

### 3.2. Data Minimization

- Transmit only fields required by the operation.
- Use reference identifiers instead of copying full records.
- Do not embed secrets in messages if a service can obtain credentials via its own identity.
- Do not store raw requests when status, size, or a correlation ID suffices.
- Avoid putting personal data in metric labels.
- Limit copy counts and buffer retention times.

### 3.3. Tokenization and Pseudonymization

Replacing real data with tokens or identifiers can shrink exposure scope. However:

- Tokens can still be sensitive if usable to access data.
- Mapping tables between tokens and real data need separate protection.
- Hashing does not automatically anonymize data; low-entropy values can be guessed.
- Pseudonymized data may still qualify as personal data depending on context and applicable regulations.

## 4. Environment Variables and the Process Environment

Environment variables are a common way to pass configuration at process startup. They are convenient for containers and deployment automation, yet should not be assumed a secure secret vault by default.

### 4.1. Risks of Secrets in the Environment

Depending on OS, permissions, and diagnostic tools, a process's environment may be read by:

- The process itself and libraries loaded inside it.
- Child processes if the environment is inherited.
- Users with sufficient privileges or the same identity in certain configurations.
- Debuggers, process inspection tools, crash collectors, or monitoring agents.
- Startup scripts, shell wrappers, or deployment systems that log configuration.

On Linux, process environment contents may be exposed via interfaces such as `/proc/<pid>/environ`, with readability governed by permissions and system policies. Not every OS or process-listing tool displays environments identically; the risk lies in accessibility through process/diagnostic interfaces.

### 4.2. Environments Can Be Inherited

Child processes typically receive part or all of the parent process's environment unless filtered at process creation. A secret needed only by the main process may inadvertently be passed to:

- Helper processes.
- Shell commands.
- Plugins or scripts.
- Image/document processing tools.
- Crash reporters or subprocesses spawned by libraries.

When spawning a child process, pass a minimal allowlisted environment instead of copying the entire environment by default.

### 4.3. Process Arguments Also Carry Risks

Do not pass passwords or tokens via command-line arguments if the platform exposes command lines to process inspection, monitoring, or auditing. Use a secret manager, file descriptor, protected file, or appropriate API depending on the environment.

### 4.4. When Are Environment Variables Still Suitable?

Environment variables can suit low-sensitivity configs, feature flags, or references to secrets. If secrets must be passed via environment:

- Restrict read permissions on the process.
- Disable debug/config dumps containing the environment.
- Do not pass the entire environment to child processes.
- Do not log the environment or include it in support bundles.
- Limit lifetimes and rotate credentials.
- Check platform crash reporting mechanisms.

## 5. Ways to Provision Secrets to a Process

No single mechanism fits all systems. Choose based on threat model, OS, deployment model, and credential lifecycle.

| Provisioning method | Pros | Risks/control points |
|---|---|---|
| Environment variable | Simple, integrates well with many deployments | Can be inherited or read by process inspection or diagnostic tooling |
| Protected file/volume | Can be restricted by filesystem permissions and mounts | Must protect files, backups, snapshots, symlinks, and mount permissions |
| File descriptor/pipe | Passed directly without placing values in argv | Must control receiving process, inheritance, and descriptor lifecycle |
| Secret manager API | Provides auditing, policy, rotation, and identity-based access | Adds dependency, authentication, and availability requirements |
| Hardware-backed key store | Keeps private keys from being exported as plaintext | Depends on device, provider, and API; operations can still be abused |

### 5.1. Prefer Identity Over Shared Secrets

If the platform supports workload identity, service accounts, or machine identities, a process can request short-lived credentials under its own identity. This reduces the need to distribute a static password across many instances.

### 5.2. Short-Lived Secrets and Rotation

Short-lived credentials reduce useful exposure time if leaked. Define:

- Token lifetime.
- Refresh strategy.
- Overlap window between old and new credentials.
- Revocation procedure upon suspected compromise.
- Behavior when the secret manager is temporarily unavailable.

### 5.3. Secret Managers Also Need Protection

A secret manager does not eliminate risk. Its access controls, audit logs, master keys, backups, and control plane are all sensitive assets. A workload should read only the exact secrets it needs, within the right namespace and timeframe.

## 6. Sensitive Data in Process Memory

During execution, data can reside in many places:

- Thread stacks.
- Heap and runtime-managed objects.
- CPU registers and spill areas.
- Thread-local storage.
- Read/write buffers, network buffers, and serialization buffers.
- Caches, object pools, and memory-mapped regions.
- Native libraries or internal runtime structures.

Not all data sits on the heap. Inspecting a single memory region is insufficient to conclude a secret no longer exists.

### 6.1. Unintended Copies

A secret can be copied when:

- Converting from byte buffers to strings.
- Concatenating strings or formatting messages.
- Serializing requests.
- Creating exceptions containing input.
- Logging or setting trace attributes.
- Passing data across FFI or IPC.
- The runtime moving objects during garbage collection.

Design should minimize representation conversions and avoid creating unnecessary copies.

### 6.2. Lifetime

Secrets should remain in memory only long enough to complete the operation. For instance, after signing a request, there is no need to retain private key bytes in a long-lived object if a key handle or provider can be used.

However, the moment an object becomes unreferenced does not mean its bytes are erased from memory. The runtime may reuse that memory later.

### 6.3. Managed Runtimes and Garbage Collection

In garbage-collected runtimes:

- Objects may be moved or copied during GC.
- Strings may be immutable and unsupported for in-place erasure.
- Multiple copies can exist due to concatenation, slicing, or encoding conversion.
- Exact object reclamation timing is not guaranteed.

Therefore, setting a variable to null or letting an object leave scope does not prove the secret has been wiped from every memory copy.

### 6.4. Native Memory and FFI

When data crosses FFI, determine:

- Which side allocates and frees buffers.
- Whether buffers are copied into another runtime.
- Pointer lifetimes.
- Whether logging or crash dumps occur in both processes/modules.
- Whether secure erasure applies to that memory region.

A safe API-layer wrapper can still create sensitive copies inside native buffers.

## 7. Reducing Lifetime and Clearing Data in Memory

The goal is to minimize copy counts, restrict access scope, and clear data when no longer needed.

### 7.1. Design Measures

- Use secret handles or cryptographic providers instead of reading raw private key bytes where possible.
- Use short-lived, narrowly scoped buffers.
- Avoid putting secrets in global objects, singletons, or shared caches.
- Avoid logging/formatting secrets for debugging.
- Separate secret access from code that does not need it.
- Free buffers immediately after operations where semantics allow.

### 7.2. Secure Zeroization

Some libraries/OSes provide memory-clearing APIs designed to prevent compilers from optimizing away the wipe. Overwriting with a normal assignment or standard memory-clear call may be optimized out or miss other copies.

When zeroization is needed:

- Use APIs recommended by the platform/cryptographic library.
- Check API semantics and limits.
- Limit copying prior to clearing.
- Do not assume wiping one buffer clears all representations.

Zeroization is a risk-reduction measure, not an absolute proof that no traces remain in caches, registers, swap, or dumps.

### 7.3. Page Locking Is Not a Complete Solution

Some OSes allow locking pages in RAM to reduce swapping. This mechanism requires privileges and resource limits; it does not by itself prevent core dumps, process inspection, memory disclosure, or copies into other buffers. Use only when required by threat model and platform, while assessing system impact.

## 8. Swap, Page Files, Snapshots, and Off-RAM Copies

Process memory can be written to storage due to paging, hibernation, VM snapshots, or diagnostic mechanisms. This creates additional places where sensitive data can persist.

### 8.1. Swap/Page Files

The OS can page memory out to swap/page files. If a secret resided in those pages, data may persist on storage even after the process exits, depending on mechanisms and platform.

Measures may include:

- Encrypting devices or swap regions per policy.
- Restricting access permissions and protecting encryption keys.
- Disabling or limiting swap when the threat model demands and capacity permits.
- Controlling hibernation and snapshots.

Disabling swap can affect operability and does not replace memory hygiene measures.

### 8.2. VM/Container Snapshots

Snapshots can capture memory state, disk state, and runtime config. If a snapshot is taken while a process holds credentials, the snapshot must be protected like a copy of those secrets.

### 8.3. Disk Encryption Does Not Replace Access Control

Disk encryption protects data when the device or volume is locked. While the system is running and the volume is mounted, authorized processes can still read data. Combine encryption with permissions, identity, auditing, and retention.

## 9. Logs as a Data Leak Channel

Logs are created for operations and investigation. Yet logs are commonly centralized, replicated, searchable, and retained longer than request lifetimes. Hence, logs can become concentrated repositories of sensitive data.

Fields prone to leaking data:

- Request/response bodies.
- Authorization headers, cookies, and query strings.
- Passwords or tokens in exceptions.
- SQL queries containing sensitive literals.
- File paths containing usernames or tenant identifiers.
- Emails, phone numbers, addresses, and personal data.
- Environment/config dumps.
- Debug logs of HTTP clients, database drivers, or SDKs.

### 9.1. Do Not Log Raw Requests by Default

A request can contain many fields unnecessary for diagnostics. Instead of logging entire payloads, log necessary metadata such as operation, status, payload size, correlation ID, and error category.

### 9.2. Error Logs Can Also Contain Secrets

Exception messages can contain URLs, headers, SQL, inputs, or configs. Logging stack traces can be helpful, yet is unsafe if messages or attached contexts hold sensitive data.

### 9.3. Debug Mode Must Be Controlled

Debug logging typically records far more detail. Never leave it enabled long-term in production without evaluating generated data, access permissions, and retention. When enabled temporarily, restrict service, duration, scope, and logged fields.

## 10. Allowlist Logging and Redaction

Secure logging design should prioritize **allowlisting**: record only fields explicitly identified as necessary and permitted. Redaction is an additional layer to mask or strip sensitive data if it appears.

### 10.1. Allowlisting Is Better Than Relying Solely on Blacklists

Blacklists typically look for a few keys such as `password` or `token`. They can miss:

- Custom field names.
- Tokens inside URLs.
- Secrets in nested objects.
- Encoded or differently named credentials.
- Sensitive data inside exception text.

Allowlisting constrains data from the start. Blacklists/redaction remain useful as a supplemental defense layer.

### 10.2. Example of Safer Logging

~~~json
{
  "timestamp": "2026-12-03T10:15:00Z",
  "service": "billing-api",
  "operation": "authorize_payment",
  "request_id": "req-7f31",
  "tenant_ref": "tenant-42",
  "outcome": "rejected",
  "error_code": "UPSTREAM_TIMEOUT",
  "duration_ms": 1200
}
~~~

This example contains only illustrative metadata, with no payment payload, token, or card information. Identifiers can still be sensitive in certain contexts; apply appropriate policies.

### 10.3. Redaction Must Happen Before Data Leaves the Process

If a log agent receives raw payloads and redacts only at the central system, data has already passed through intermediate buffers, queues, or files. Filter directly at log creation and continue enforcing controls at collectors/storage.

### 10.4. Redaction Needs Testing

Redaction can break when schemas change or secrets appear in nested fields. Use synthetic secret canaries in tests to verify they never appear in output logs, traces, error reports, or support bundles.

## 11. Traces, Metrics, and Error Reports

Logs are not the only channel capable of leaking data.

### 11.1. Distributed Traces

Span attributes can inadvertently capture:

- Full URLs with query secrets.
- HTTP headers.
- User inputs.
- Database statements.
- Exception messages.
- Usernames or email addresses.

Add only needed attributes, avoid raw payloads, and control exporters as well as trace storage backends.

### 11.2. Metric Labels

Metric labels are typically retained long-term and replicated broadly. Do not put tokens, emails, user IDs, or high-cardinality data into labels. This both creates privacy risks and drives up time-series cardinality costs.

### 11.3. Error Reporting and Crash Telemetry

Error-reporting SDKs can collect stack traces, request metadata, breadcrumbs, environment, and portions of memory/context. Inspect exactly what data is sent, who receives it, where it is stored, and whether pre-upload filtering exists.

### 11.4. URLs and Headers

Tokens in query strings can appear in proxy logs, browser history, access logs, and traces. When possible, use headers or appropriate credential mechanisms, and configure logs to strip authorization/cookies and sensitive query parameters.

## 12. Core Dumps and Process Dumps

A **core dump** is a recording of a process's state at a point in time, typically generated when the process hits a fatal error or on diagnostic request. Contents depend on OS, configuration, and dump type, and can include:

- Memory mappings or portions of process memory.
- Thread stacks.
- Registers and thread state.
- Signal/exception details.
- Process and loaded-module metadata.

If the process held tokens, passwords, private keys, or personal data, those values can appear in the dump.

### 12.1. Core Dumps Are Useful Yet Sensitive

Dumps aid analyzing crashes, deadlocks, or memory corruption. However, anyone possessing a dump can read far more data than ordinary logs show. Treat dumps as sensitive artifacts, potentially equivalent to a copy of process memory.

### 12.2. Controlling Dump Creation

Determine:

- Which processes are permitted to produce dumps?
- Where are dumps written?
- What are file permissions and ownership?
- Are dumps uploaded automatically?
- Can sensitive memory regions be excluded?
- Who is authorized to download and analyze them?
- How long are dumps kept and how are they deleted?

### 12.3. Dump Filtering

Some OSes or runtimes support excluding mappings/memory regions or producing selective dumps. This shrinks exposure, yet requires testing because excluding too broadly loses diagnostic utility while excluding too narrowly still leaks secrets.

### 12.4. Dumps Are Not Logs

Logs are normally curated event records. Core dumps are process state snapshots with vastly greater detail. Do not grant the same access permissions or retention periods to both artifact types.

## 13. Heap Dumps, Runtime Dumps, and Snapshots

Some runtimes provide tools to capture heap dumps, object snapshots, thread dumps, or diagnostic snapshots.

- **Heap dump:** representation of objects and reference graphs in the heap as supported by the runtime.
- **Thread dump:** stacks/states of threads or tasks at collection time.
- **Runtime snapshot:** internal state recorded by the runtime/tooling.
- **VM snapshot:** virtual machine state that may include disk and memory.

### 13.1. Heap Dumps Can Contain Object Contents

If objects hold tokens, passwords, or personal data still reachable, heap dumps can contain those values. Some tools can filter or mask fields, yet never assume that is enabled by default.

### 13.2. Thread Dumps Can Still Be Sensitive

Thread dumps focus on stacks and thread states, yet stack frames or diagnostic contexts may hold arguments, local values, or related strings depending on the runtime/tool.

### 13.3. Snapshots and Support Bundles

Support bundles can gather logs, configs, environments, process metadata, heap dumps, and temporary files. Before sending to a vendor or third party, inspect contents, strip secrets, verify recipients, and use a protected transfer channel.

## 14. Symbols, Debug Information, and Diagnostic Data

Debug symbols map machine addresses to functions/source lines. They do not necessarily contain runtime secrets, yet can reveal internal structure, module names, build paths, or source information.

### 14.1. Distinguishing Symbols from Memory Dumps

- Debug symbols decode stacks and code locations.
- Core/heap dumps contain process or object state.
- Crash reports may combine stacks, metadata, and partial runtime data.

Do not conflate these three artifacts; each has different risks and access requirements.

### 14.2. Protecting Build Artifacts

Keep symbol/debug artifacts in access-controlled storage and match them precisely to release binaries. Avoid shipping internal source paths or unnecessary symbols publicly if product security requires hiding them.

### 14.3. Debug Data Should Not Carry Credentials

Never embed secrets in build metadata, compiler defines, source maps, crash annotations, or custom debug strings. If a tool needs a config to reproduce a bug, use synthetic data or low-scope, short-lived credentials.

## 15. Process Isolation and Access Permissions

Reduce the ability to read sensitive data by restricting which processes can observe other processes.

### 15.1. Least Privilege

- Run services under dedicated identities.
- Grant only necessary filesystem/network permissions.
- Avoid running every process as administrator/root when unnecessary.
- Restrict permission to read process metadata and dumps.
- Separate operational rights, deployment rights, and diagnostic data read rights.

### 15.2. Isolation Between Workloads

OSes/containers/VMs offer different isolation boundaries. Understand:

- What can processes running under the same user read?
- Which kernel and namespaces do containers share?
- Can the host administrator collect memory/dumps?
- Do monitoring agents have permission to read environments or process memory?
- Do plugins or subprocesses inherit secrets?

Containers do not automatically guarantee secrecy from host administrators or highly privileged agents.

### 15.3. Debuggers and Ptrace-Like Access

Permission to attach a debugger or read process memory enables reading sensitive data. In production, restrict who can attach, log actions, and use audited break-glass procedures.

### 15.4. Dedicated Dump Directories

Dumps should be written to dedicated areas with:

- Narrow access permissions.
- Clear owner/group.
- Never served directly by a web server.
- Never synced to broadly shared folders.
- Encryption at rest if policy requires.
- Controlled retention and deletion.

## 16. Retention, Encryption, and Sharing of Logs/Dumps

A sensitive artifact must be managed from creation through deletion.

### 16.1. Access Control

Apply role-based least privilege:

- Developers can view filtered logs.
- SREs can view operational metrics/traces.
- Diagnostic teams receive temporary access to approved dumps.
- Security/privacy teams investigate during incidents.

Do not grant dump read access to everyone who can view dashboards.

### 16.2. Encryption

Encryption in transit and at rest reduces risk if channels or storage are accessed without authorization. Protect encryption keys and restrict decryption permissions. Encryption does not stop an authorized reader from viewing contents after decryption.

### 16.3. Retention

Set retention by purpose:

- Operational logs have retention matched to investigation needs.
- Traces may require shorter retention or sampling.
- Core/heap dumps generally need very short retention and narrow access.
- Support bundles should be deleted after support concludes unless there is a reason to keep them.

### 16.4. Secure Deletion and Copies

Deleting the original file does not mean all copies are gone. Check backups, replicas, object versioning, caches, snapshots, and storage platform retention. With encrypted storage, proper key destruction can form part of a data-deletion strategy.

### 16.5. Sharing with Third Parties

Before sending dumps/logs:

1. Define purpose and recipient.
2. Inspect what data types may be included.
3. Redact or generate a filtered version if sufficient for diagnostics.
4. Use an approved upload channel.
5. Set access expiration and retention.
6. Log who sent, who downloaded, and when deleted.

## 17. Secret Rotation and Handling Suspected Leaks

If a secret appears in logs or dumps, assume it could have been read by anyone with access to that artifact.

### 17.1. Response Steps

1. Identify secret type, privilege scope, and possible exposure window.
2. Revoke or rotate credentials according to urgency.
3. Block or revoke access to the artifact.
4. Stop further uploads/replication if ongoing.
5. Locate copies: log stores, trace backends, dump directories, backups, support bundles.
6. Delete or restrict copies per policy and retention obligations.
7. Check audit/access logs to determine who may have accessed them.
8. Fix the leak source and re-test.
9. Document the incident, decisions, and scope of impact.

### 17.2. Rotate First or Delete First?

If a credential is still valid and potentially exposed, revoking/rotating usually takes priority to cut off abuse. Deleting artifacts remains important yet cannot guarantee no one already copied them.

### 17.3. Do Not Arbitrarily Destroy Evidence

During an incident, coordinate evidence preservation with exposure reduction. Artifacts can be moved into a restricted, encrypted, audited forensic vault before purging unnecessary operational copies.

## 18. Secure-by-Default Logging and Dump Design

A sound system does not rely on every developer remembering to avoid logging secrets. Build protections into default mechanisms.

### 18.1. Logging Policy

- Log only allowlisted fields.
- Maintain event schemas and field classifications.
- Automatically strip authorization, cookies, passwords, and key material.
- Do not log raw bodies unless explicitly justified and approved.
- Redact URL queries and exception contexts.
- Keep PII/secrets out of metric labels.
- Test loggers, SDKs, and collectors.

### 18.2. Dump Policy

- Define which processes are allowed to create dumps.
- Restrict or disable dumps containing sensitive memory by default where appropriate.
- When dumps are needed, write to protected areas with short retention.
- Enforce download/sharing approval workflows.
- Verify filtering and encryption.
- Do not auto-upload full dumps to external services without data assessment.

### 18.3. Time-Bounded Diagnostic Mode

If detailed diagnostics must be enabled:

- Scope to specific services/instances.
- Bound the time window.
- Select only needed data types.
- Assign an owner responsible for turning it off.
- Monitor volume and access permissions.
- Auto-expire when the window ends if supported by the platform.

## 19. Testing and Verifying No Leaks

Security testing must confirm sensitive data does not appear in unauthorized channels.

### 19.1. Synthetic Secret Canaries

Generate an easily recognizable dummy string without using real credentials. Pass it through target code paths, then search for it in:

- Application logs.
- Access logs and proxy logs.
- Trace/span attributes.
- Error reports.
- Process environment snapshots.
- Core/heap dumps in test environments.
- Support bundles.

If the canary appears where prohibited, inspect the component creating, forwarding, or collecting that data.

### 19.2. Testing Process Environments

Check:

- Child processes receive only necessary environment variables.
- Diagnostic outputs do not dump the full environment.
- Startup scripts do not echo secrets.
- Crash collectors do not automatically harvest environments outside policy.

### 19.3. Testing Memory and Dumps

In a controlled test environment, verify:

- Secrets are not retained in global objects longer than needed.
- Buffers are freed/cleared via the chosen mechanism.
- Dump filtering is effective.
- Dump read permissions are restricted.
- Artifacts are deleted per retention.

Do not generate or analyze dumps containing production credentials for testing.

### 19.4. Testing Redaction Across Multiple Layers

Test loggers, HTTP clients, database drivers, tracing SDKs, reverse proxies, and collectors alike. Redaction at one layer does not guarantee data is filtered across all other paths.

## 20. Comprehensive Example: API Using a Token to Call a Payment Service

A service receives a payment request, fetches an access token from a secret provider, calls a partner API, and logs the outcome.

### 20.1. Data Path

~~~mermaid
flowchart TD
    A["Workload identity"] --> B["Secret provider"]
    B --> C["Short-lived access token"]
    C --> D["Request authorization header"]
    D --> E["Payment provider"]
    E --> F["Response status"]
    F --> G["Allowlisted structured log"]
    C --> H["Process memory"]
    H --> I["Potential diagnostic dump"]
~~~

### 20.2. Protection Design

- Process authenticates via workload identity and requests only needed scope.
- Token is short-lived and never passed via command-line arguments.
- Token is never logged to application logs, proxy logs, or traces.
- HTTP client logs only method, endpoint alias, status, and duration.
- Authorization header is stripped from access logs.
- Child processes do not receive the token if unnecessary.
- Core/heap dumps are restricted and saved in a narrow-permission diagnostic area.
- Secret provider has auditing and revocation/rotation procedures.

### 20.3. When a Request Fails

Logs can record:

~~~json
{
  "service": "payment-api",
  "operation": "authorize",
  "request_id": "req-demo-81",
  "provider": "payment-provider-a",
  "outcome": "failed",
  "error_code": "UPSTREAM_TIMEOUT",
  "duration_ms": 1800
}
~~~

Logs do not need tokens, authorization headers, card numbers, or raw request bodies to explain a timeout. For deeper investigation, use the request ID to correlate with filtered traces.

### 20.4. When a Token Leaks into a Dump

If a dump is captured while the token is in memory:

1. Revoke/rotate the token or underlying credentials.
2. Restrict access permissions on the dump.
3. Determine where the dump was copied/uploaded.
4. Delete or relocate copies per incident policy.
5. Audit who accessed the artifact.
6. Fix dump/logging controls and rerun canary tests.

## 21. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Secrets only need protection in the database." | Secrets can appear in environment, memory, logs, traces, and dumps. |
| "Environment variables are always safer than files." | Safety depends on process permissions, inheritance, diagnostics, and deployment setup. |
| "Process arguments and environments are the same." | Both carry distinct risks; command lines may show in process inspection, environments may be read through suitable process interfaces. |
| "Child processes don't receive parent secrets." | Environments are typically inherited unless filtered at process creation. |
| "Setting a variable to null wipes the secret from memory." | It only updates a reference; byte copies may persist elsewhere. |
| "The garbage collector wipes objects right when unused." | Reclamation timing is non-deterministic and does not guarantee zeroization. |
| "Zeroizing one buffer wipes every copy." | Copies, registers, caches, swap, and dumps may retain traces. |
| "Page locking stops all ways to read memory." | It does not prevent debuggers, dumps, or copies into other regions. |
| "Logs only contain operational info." | Exceptions, URLs, headers, and payloads can contain secrets/PII. |
| "Redacting at the backend is enough." | Data may already pass through files, queues, or collectors before reaching the backend. |
| "Metric labels are not sensitive." | Labels can contain PII/identifiers and are stored and replicated widely. |
| "Core dumps only contain stack traces." | Dumps can hold much broader process memory and state. |
| "Heap dumps are safe because they are only for developers." | Objects on the heap can contain credentials and personal data. |
| "Disk encryption protects all running data." | Once a volume is unlocked, authorized processes can still read data. |
| "Deleting a dump file deletes all copies." | Backups, replicas, snapshots, and support bundles may still exist. |
| "If a token leaks, just delete the log." | Revoke/rotate credentials and investigate every copy that may have been accessed. |

## 22. Key Takeaways and Application

When designing or operating a program handling sensitive data, check:

1. **Classification:** Which data is public, internal, sensitive, or secret? What is the consequence if leaked?
2. **Source:** Where do secrets come from? Can workload identity or short-lived credentials be used?
3. **Environment:** Are secrets placed in environment/argv? What do child processes and diagnostic tools receive?
4. **Memory:** Which buffers/objects hold secrets, how many copies exist, and what is their lifetime?
5. **Zeroization:** Are suitable secure erasure APIs available? How are copies outside the main buffer handled?
6. **Logging:** Which events are allowlisted? Are headers, URLs, exceptions, and payloads filtered before leaving the process?
7. **Telemetry:** Do traces, metric labels, crash reports, and SDKs collect sensitive data?
8. **Dumps:** Which processes can create dumps, where are dumps stored, who reads them, and how long are they kept?
9. **Isolation:** Are identities, permissions, debugger access, container boundaries, and process inheritance restricted?
10. **Retention:** Are logs/dumps/backups encrypted, audited, and deleted on schedule?
11. **Incident:** When a secret leaks, who revokes it, traces copies, and handles evidence?
12. **Verification:** Have synthetic canaries been tested across logs, traces, environments, and dumps?

**Environments** can leak secrets through process configs and inheritance. **Memory** must be protected by reducing copies, bounding lifetimes, and controlling access permissions. **Logs/telemetry** require allowlisting and redaction before data leaves the process. **Core/heap dumps** must be treated as sensitive artifacts because they can hold far broader runtime state than logs.

In **RUNTIME_FUNDAMENTALS**, security and isolation do not stop at validating inputs or protecting primary data stores. Runtimes also produce transient copies and diagnostic channels to support operations. Properly managing environments, memory, logs, and dumps reduces the chance of accidental secret dissemination, limits fallout during incidents, and keeps debugging viable within controlled bounds — independently of programming languages.
