# Cutover Planning, Rollback, and Post-Deployment Verification

Upgrading a JDK, changing libraries, enabling new TLS configurations, or moving a service to another runtime environment can introduce discrepancies that surface only in production. A passing build and green unit tests are necessary conditions, not sufficient proof that a system is compatible, secure, and recoverable.

A sound cutover plan answers four questions: what does the system currently depend on; which contracts could the change affect; how can we roll out incrementally with a small blast radius; and if failures occur, how do we roll back or move forward safely to a fix? Post-deployment verification must measure both technical and business health, because a process that starts cleanly can still fail TLS, corrupt encoding, fail to read legacy data, degrade in speed, or produce incorrect outputs.

In particular, rollback is rarely as simple as redeploying the old binary. The old binary must remain compatible with schemas, messages, caches, sessions, files, and configs written by the new version. If a data migration breaks backward compatibility, rolling back the application can worsen the incident. Therefore, design compatibility between old and new versions prior to deployment, apply expand-contract for data changes, and retire old contracts only after no consumers depend on them.

This lesson belongs to the **Compatibility and Security** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory models, and GC through threading mechanisms and resource management, alongside reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to diagnose failures and optimize the runtime.

After this lesson, you will be able to:

- Inventory components and contracts potentially affected during a cutover.
- Distinguish source compatibility, binary compatibility, behavioral compatibility, and operational compatibility.
- Evaluate changes across JDKs, class-file versions, APIs, the module system, dependencies, and native libraries.
- Verify TLS, certificates, providers, cryptographic algorithms, and secret configurations.
- Design a test matrix across JDK, OS, architecture, container, and dependencies.
- Plan expand-contract migrations for databases, message schemas, and APIs.
- Select rolling, canary, or blue-green rollouts based on system characteristics.
- Define rollback triggers and limits of rollback after data migrations.
- Verify startup, readiness, business correctness, security, and performance post-deploy.
- Use metrics, logs, JFR, GC logs, and traces to decide whether to proceed, pause, or roll back.
- Record runbooks and evidence so deployment decisions remain reproducible.

## 1. Cutover Changes a System, Not Just a Binary

A JVM service operates within a multi-layered environment:

~~~text
Traffic / Clients
       |
       v
API, protocol and data contracts
       |
       v
Application code
       |
       v
Frameworks and dependencies
       |
       v
JDK / JVM / GC / Security providers
       |
       v
OS / Container / CPU architecture
       |
       v
Database, queues, certificates and external services
~~~

A change in one layer can ripple into others. For example:

- Upgrading the JDK can change APIs, the verifier, default charsets, TLS behavior, or the garbage collector.
- Upgrading a framework can pull in transitive dependencies and alter logging, serialization, or connection pooling.
- Swapping a container base image can alter CA certificates, libc, the timezone database, or native libraries.
- Rotating certificates or changing security policies can break TLS handshakes for older clients.
- Changing message schemas can prevent older consumers from reading messages emitted by newer producers.

### Define Scope Before Choosing a Rollout Strategy

Write down explicitly:

- Which components are changing.
- Which components stay fixed.
- Which consumers and producers interact with the new version.
- Which data is read, written, or migrated.
- Whether network, TLS, identity, or secrets are changing.
- Whether resource limits, CPU architecture, or container runtimes are changing.
- Which components can roll back independently.

Do not start by picking rolling versus blue-green before knowing whether versions are mutually compatible.

## 2. Distinguishing Compatibility Types

The word "compatible" is often used loosely, yet spans multiple distinct aspects.

| Compatibility Type | Question |
|---|---|
| Source compatibility | Does source code compile with the new compiler/JDK? |
| Binary compatibility | Can already compiled classes/JARs link and run on the new runtime? |
| Behavioral compatibility | Does the program preserve behavior callers rely on? |
| Data compatibility | Can old and new versions read/write the same schemas or data? |
| Protocol/API compatibility | Do clients and servers continue exchanging messages per contract? |
| Operational compatibility | Do logging, monitoring, startup, shutdown, probes, and deployment still work? |
| Security compatibility | Are TLS, certificates, ciphers, providers, and policies compatible while remaining secure? |
| Performance compatibility | Do latency, throughput, and resource usage stay within budget? |

An application can be binary-compatible yet behaviorally incompatible—for instance, a method still exists while its default behavior changed. It can also run cleanly on a new JDK yet fail when connecting to a server supporting only an older TLS policy.

### Compatibility Is Two-Sided

A new API server cannot just work in isolation. It must interact with currently deployed clients, potentially spanning multiple coexisting versions for a time. Likewise, a new producer must emit messages that older consumers can handle if deployments are not simultaneous.

## 3. Building an Inventory Before Cutover

Before changing the JDK or runtime, capture a verifiable baseline.

### Application and Build

- Source code, artifact version, and commit.
- Java source level and target/release.
- Build tools and plugins.
- Annotation processors, compiler plugins, and code generation.
- Test frameworks and test agents.
- Shading, relocation, and packaging.
- Startup commands, JVM flags, and environment variables.

### Runtime and Dependencies

- JDK vendor, version, build, and architecture.
- Collector, heap settings, and diagnostic flags.
- Frameworks, direct libraries, and transitive dependencies.
- Java agents, APMs, profilers, and security agents.
- JNI/JNA, native libraries, and auxiliary executables.
- Class loaders, plugins, `ServiceLoader`, and reflection.
- Java modules and internal API usage.

### Data and Integrations

- Database engine/version, drivers, and schemas.
- Message brokers, topics, schema registries, and consumer groups.
- REST/gRPC protocols and client versions.
- Cache formats, session stores, and serialized objects.
- File formats, object storage, and scheduled jobs.
- TLS certificates, truststores, keystores, and secret sources.

### Operations and Security

- Container images, OS packages, and CA bundles.
- CPU/memory/PID limits.
- DNS, proxies, firewalls, and network policies.
- Logging, metrics, tracing, and alerts.
- IAM/service accounts, secret rotation, and key management.
- Backup, restore, migration, and rollback runbooks.

### Create a Dependency Table

| Component | Current Version | Target Version | Owner | Verification |
|---|---|---|---|---|
| JDK/JVM | Record actual | Record target | Runtime team | Startup, flags, GC |
| Framework | Record actual | Record target | Application team | Integration tests |
| JDBC driver | Record actual | Record target | Data team | Queries/transactions |
| TLS certificate | Record expiry & chain | Record target | Security/Platform | Handshakes & trust |
| Native library | Record ABI/arch | Record target | Component owner | Load & runtime tests |
| Container image | Current digest | Target digest | Platform team | Startup/load/security |

Never populate fields by guessing. If a dependency or owner is unknown, turn it into an explicit verification item before rollout.

## 4. Checking JDK, Compiler, and Class-File Compatibility

Upgrading the JDK runtime does not make all Java artifacts automatically compatible.

### Source and Target/Release

The Java compiler offers options controlling source language level and target bytecode. On modern JDKs, `--release` is typically the clearest way to compile for a specific release because it constrains language, bytecode, and permitted platform APIs together.

Example:

~~~bash
javac --release 17 -d out src/main/java/example/App.java
~~~

This compiles source to release 17 APIs/bytecode using a compiler supporting `--release`. It does not automatically make native libraries or external dependencies compatible across runtimes.

### Class-File Version

A JVM loads only class files whose version the runtime supports. If a dependency was compiled with a JDK newer than the target runtime, errors like `UnsupportedClassVersionError` can occur.

Inspect bytecode:

~~~bash
javap -verbose -classpath app.jar example.App
~~~

In the output, check the class file `major version` and compare it against the target JDK runtime.

### Checking Deprecated or Removed APIs

Upgrading the JDK can cause source compilation failures, binary linkage errors, or reflective access failures. Deprecated APIs are not necessarily removed immediately, though replacements should be scheduled.

Tools aiding inventory:

~~~bash
jdeprscan --release 17 app.jar
jdeps --jdk-internals app.jar
jdeps --multi-release 17 --recursive app.jar
~~~

Options and output formats can vary by JDK. Read documentation for the exact tool version; these tools assist discovery and do not replace runtime testing.

### Multi-Release JARs

A dependency can ship multiple class implementations for different Java releases. The runtime selects the entry matching its version. Inspect the manifest and JAR contents if the application relies on multi-release behavior.

## 5. Checking Module System, Reflection, and Internal APIs

Since the introduction of the Java Platform Module System, internal package access and reflective access face stricter boundaries than in older JDKs.

Common issues:

- Libraries accessing `sun.*` or internal JDK APIs.
- Frameworks performing deep reflection on private fields of the JDK or dependencies.
- Stale `--add-opens`/`--add-exports` flags left over from previous migrations.
- Incorrect `ServiceLoader` or module descriptor provider declarations.
- Unexpected mixing of classpath and module path.

### Finding Internal API Usage

~~~bash
jdeps --jdk-internals app.jar
~~~

The output surfaces static dependencies on internal APIs. Inspect transitive dependencies and shaded JARs as well.

### Testing Reflective Access

Run integration tests on the exact target JDK and inspect warnings/errors during framework initialization. An application can compile cleanly yet fail at runtime when a framework reflects on fields or constructors.

### Handling `--add-opens` with Control

`--add-opens` can serve as a temporary compatibility bridge for a specific module/package access, but should not expand unchecked. Document:

- Source module and opened package.
- Target module receiving access.
- Which dependency requires that access.
- Which version is expected to drop the workaround.
- Which tests prove the flag can be removed.

Prefer upgrading dependencies or switching to public APIs over leaving internal packages open long-term.

## 6. Dependencies, Frameworks, and Native Libraries

Applications depend not only on the JDK, but on an entire library graph.

### Transitive Dependencies

A direct library can pull in different versions of logging, Netty, Jackson, XML parsers, or crypto providers. Upgrading one dependency can ripple across many components.

Use your build tool to inspect the dependency graph:

~~~bash
mvn dependency:tree
~~~

Or with Gradle:

~~~bash
gradle dependencies
~~~

These are common example commands; pick the configuration/variant matching your project build.

### Checking Framework Support Matrices

Confirm that your framework version supports the target JDK and underlying dependencies. Never infer compatibility merely because a framework compiles under a newer JDK.

Review release notes, minimum runtimes, removed APIs, proxy/reflection behavior, and module system support.

### Native Libraries and Architecture

JNI/JNA or native libraries can depend on:

- CPU architecture (`x86_64`, `AArch64`).
- ABI and `libc`.
- OS version.
- Dynamic linker and shared library dependencies.
- JDK vendor/build.
- Container base image.

A JAR may be portable while accompanying `.so`, `.dll`, or `.dylib` files are not. Verify architectures across artifacts and actual images.

### Java Agents

APMs, profilers, bytecode instrumentation, and security agents can rely on internal JVM APIs or bytecode behaviors. Verify agent versions, startup flags, and compatibility with the target JDK. An incompatible agent can prevent JVM startup or introduce runtime overhead and risk.

## 7. Runtime Flags, GC, and Container Compatibility

JVM flags can become deprecated, change defaults, alter semantics, or be removed across releases.

### Inventory All Flags

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

On a running process, if supported:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
jcmd <pid> VM.info
~~~

Compare current flags against the target JDK. Never copy an entire tuning flag set blindly from an older JDK to a newer JDK.

### Verify the Collector

Default collectors and heap behavior can change by JDK, platform, and configuration. Verify the active collector, GC logging, pause distribution, throughput, and memory headroom on the target JDK.

### Container Awareness

Modern JVMs detect certain container limits for ergonomics, though exact version and cgroup support must be verified. CPU quotas, memory limits, and PID limits affect:

- GC thread and compiler thread counts.
- Heap sizing.
- Native memory headroom.
- Maximum platform threads.
- CPU throttling and tail latency.

Never set `-Xmx` close to the entire container memory limit while ignoring metaspace, code cache, direct buffers, thread stacks, and native allocations.

### Startup and Shutdown

Check launchers, environments, signal handling, shutdown hooks, termination grace periods, and readiness. A new JDK can alter startup duration, JIT warm-up, or GC behavior even when the application compiles cleanly.

## 8. Security Compatibility: TLS, Certificates, and Ciphers

Upgrading a JDK or security provider can affect TLS handshakes due to protocol versions, cipher suites, signature algorithms, certificate validation, or disabled-algorithm policies.

### Check Both Ends of Every Connection

- Does the client JVM support the protocols/ciphers required by the server?
- Does the server still support secure protocols/ciphers used by the client?
- Does the certificate chain include all intermediate certificates?
- Does the truststore contain the required, non-expired CAs?
- Is hostname verification accurate?
- Does the certificate carry matching SANs for the hostname?
- Is the system clock accurate for validity period checks?

### Never Weaken Security for a Quick Fix

If a handshake fails because a server uses a weak algorithm or bad certificate, do not disable hostname verification or re-enable weak ciphers to make it work. Diagnose the exact handshake failure and fix the endpoint, certificate, or protocol to match an acceptable security baseline.

### Real-World TLS Testing

Run integration tests from the application's actual image/JDK against real endpoints or equivalent staging environments. Test both outbound clients and inbound servers if the application terminates TLS.

You can use the JDK's TLS diagnostic option:

~~~bash
-Djavax.net.debug=ssl,handshake
~~~

This debug mode produces verbose logs that can contain sensitive connection details. Enable it briefly, restrict log access, and turn it off after investigation.

## 9. Certificates, Keystores, Truststores, and Secret Rotation

A deployment can succeed initially yet fail when certificates expire or secrets fail to mount properly.

### Verify Certificates

- Subject/SAN matches the hostname.
- `NotBefore`/`NotAfter` are valid.
- Chain is complete.
- CA resides in the truststore.
- Key algorithm and key size comply with policy.
- Keystore password / key password are injected properly.
- File permissions and mount paths are correct.

### Rotation Should Never Be an Abrupt Key Swap

When rotating certificates or keys:

1. Load new trust anchors/certificates into consumers first if needed.
2. Allow an overlap window where both old and new credentials are valid.
3. Switch producers/servers to the new credential.
4. Verify handshakes and traffic.
5. Remove the old credential once all consumers have migrated.
6. Check logs to confirm no clients still use the old credential.

Exact ordering depends on the PKI model and trust direction. The goal is avoiding a gap where producers switched keys before consumers trusted the new certificate.

### Secret Management

Never hardcode secrets in source, Docker images, command lines, or logs. Use a secret manager or managed injection mechanism. When changing JDKs or containers, verify permissions, environment variables, mounted secrets, and reload behavior.

## 10. Security Providers, Crypto Algorithms, and Serialization

JDKs can change provider lists, supported algorithms, or disabled-algorithm policies.

### Security Providers

Applications may use default providers or install additional providers for crypto, keystores, TLS, or signatures. Verify:

- Providers load in the intended order.
- Provider versions support the target JDK.
- Provider native libraries match the architecture.
- FIPS or compliance modes did not shift.
- Key formats and certificate algorithms are compatible.

### Disabled Algorithms

Security policies can reject weak algorithms or key strengths. Legacy applications relying on removed algorithms can fail during signing, verification, or TLS handshakes.

Do not resolve this by re-enabling weak algorithms in production without a risk assessment and security approval. Prefer upgrading data, certificates, and peer systems.

### Java Serialization

Java native serialization depends on class names, `serialVersionUID`, fields, and class evolution. When rolling out multiple versions concurrently, determine:

- Whether objects serialized by the new version can be read by the old version.
- Whether sessions, caches, or messages persist across deployments.
- Whether `serialVersionUID` is explicitly managed.
- Whether deserialization accepts data from untrusted sources.

Never deserialize untrusted data via Java native serialization without strict protections. For long-lived data exchange, explicitly versioned schema formats are far easier to govern.

## 11. API, Message, and Data Contracts

A major cause of rollback failure is the new version writing data the old version cannot parse.

### Backward and Forward Compatibility

- **Backward compatibility:** new consumers can read old data/contracts.
- **Forward compatibility:** old consumers can safely ignore or handle extensions produced by new producers.
- **Full compatibility:** both directions are supported within defined schema/version bounds.

Exact definitions depend on format and schema registry, but compatibility direction must be stated explicitly in the plan.

### API Versioning

Request/response changes require considering:

- Adding optional fields with safe defaults.
- Not changing the meaning of existing fields.
- Not silently changing field types or units.
- Can clients ignore new fields?
- Does the server accept requests from older clients?
- Is there a versioning or deprecation window?

### Message Schemas

For queues and event streams, producers and consumers may deploy at different times. Verify schema evolution, required fields, defaults, enum expansion, and serialization formats. Never delete fields still read by older consumers until every consumer has upgraded.

### Sessions and Caches

If sessions or caches hold serialized objects, rolling deployments can let the new version write entries the old version cannot read. Decide whether caches can be flushed or must be preserved, and whether sessions require versioned formats.

## 12. Database Migrations Using Expand-Contract

Database schemas outlive individual application releases. Schema changes must support an overlap phase where old and new application versions run concurrently.

### Expand

Add new structures compatibly:

- Add nullable columns or columns with safe defaults.
- Add new tables.
- Add indexes in ways that minimize locks/impact where supported by the database.
- Retain legacy columns and contracts.
- Deploy code capable of reading/writing compatibly.

### Migrate

Backfill data in batches with checkpoints and resumability. Monitor locks, replication lag, query latency, and data errors.

### Switch

Cut the application over to reading/writing the new schema. During transition, dual-read or dual-write may be needed, though dual-write requires clear consistency and partial-failure handling.

### Contract

Only after no older version or older consumer remains, drop legacy columns, tables, indexes, or compatibility code.

~~~text
Release A: old code + old schema
          |
          v
Expand schema (old code still works)
          |
          v
Release B: code supports old and new schema
          |
          v
Backfill / verify / switch reads
          |
          v
All instances and consumers use new contract
          |
          v
Contract: remove old schema and compatibility code
~~~

### Why Should Contract Not Happen in the First Deploy?

If a deployment both applies an incompatible schema change and swaps the binary, rolling back the binary leaves no safe return path. Separating expand and contract creates a safety window for verification and recovery.

## 13. Testing Data Migrations and Integrity

Do not stop at verifying a migration script exits with code `0`. Verify data integrity afterward.

### Required Checks

- Row counts before/after by table or partition.
- Nullability and defaults.
- Uniqueness and foreign keys.
- Domain checksums, monetary totals, or quantities.
- Duplicate or missing records.
- Encoding, timezones, and numeric precision.
- Index/query plans and latency.
- Replication lag and lock durations.
- Backfill progress and resumability.
- Compatibility with both old and new application versions.

### Dry Runs and Rehearsals

Test migrations on a data copy matching production scale and distribution. Measure duration, disk growth, locking, and query impact. Rehearsals define deployment windows and stop conditions.

### Idempotency

Migrations should be safely re-runnable after partial failures without corrupting data. Use migration versioning, checkpoints, and appropriate transactions. Do not assume a massive batch can roll back atomically if the database lacks support or transaction durations become excessive.

## 14. Choosing a Rollout Strategy

The right strategy depends on compatibility, deploy speed, capacity, and traffic management.

| Strategy | Approach | Advantages | Risks / Controls Needed |
|---|---|---|---|
| Rolling | Replace instances incrementally | Minimal extra capacity required | Multiple versions coexist |
| Canary | Route a small slice of traffic first | Surfaces bugs with small blast radius | Requires representative traffic distribution |
| Blue-green | Run two environments, flip traffic | Fast traffic cutover/rollback | Capacity cost; state/data still shared |
| Big-bang | Replace all at once in a window | Simple for small/offline systems | Large blast radius, hard rollback |
| Shadow | Mirror traffic to candidate without side effects | Validates behavior and performance | Must block side effects and protect sensitive data |

### Rolling Deployment

During rollout, old and new versions run concurrently. This requires APIs, messages, sessions, caches, and schemas to remain compatible throughout the overlap window.

### Canary Deployment

Select a small subset of instances or traffic. Set stop criteria before starting. A canary needs enough traffic and duration to expose rare failures; an overly tiny or brief canary creates false confidence.

### Blue-Green Deployment

Blue and green usually share databases or external services. Fast traffic switching does not fix incompatible schema migrations. Verify data contracts and background workers before flipping.

### Shadow Traffic

The candidate processes mirrored requests without causing real side effects unless isolation is explicitly engineered. Audit PII, credentials, and sensitive data before duplicating traffic.

## 15. Planning Rollback Before Deployment

Rollback is an engineered and rehearsed capability, not a command invented during an incident.

### Identify Rollback Units

Rollback might involve:

- Application artifact.
- JDK/runtime image.
- Container image.
- JVM flags/configs.
- Feature flags.
- Database schema/data migrations.
- Certificate/secret/provider configs.
- Traffic routing.

Not every unit rolls back independently. For instance, old code may not run on the new JDK or understand the new schema.

### Rollback Triggers

Pre-define thresholds:

- Error rate exceeding threshold.
- p95/p99 breaching SLA over a defined window.
- Startup/readiness failures.
- OOME, crash loops, or abnormal GC pressure.
- Rising TLS handshake or authentication failures.
- Business invariant or data reconciliation failures.
- Continuously growing queue backlogs or consumer lag.
- Weakened security controls or anomalous audit events.

### Rollback Is Not Always Safe

If a migration dropped columns or wrote a new format unreadable by old code, rolling back the binary can break the service. If messages with a new schema were already sent to older consumers, already-processed messages cannot be "unsent."

When data cannot be safely rolled back, a **forward-fix** may be needed: deploying a compatible fix, restoring from backup, or running compensating migrations. Plans must clearly separate code rollback from data rollback.

## 16. Designing Forward/Backward Compatibility to Preserve Escape Routes

To let old and new versions coexist:

- Add fields first; delete fields later.
- Maintain legacy APIs during deprecation windows.
- Emit new fields from producers only after consumers can read them.
- Have consumers ignore unknown fields where schemas permit.
- Supply meaningful defaults when new fields are absent.
- Never alter units or semantics of existing fields.
- Version cache, session, and message formats when needed.
- Use feature flags to enable new behavior after binary deployment.
- Decouple code deployment from feature activation.
- Never rotate keys/algorithms/credentials without trust overlap.

### Risks of Dual-Write

Dual-write helps migrate data incrementally, but risks one write succeeding while the other fails. Engineer explicit transactions, outbox patterns, reconciliation, or a clear source of truth.

If consistency cannot be guaranteed, consider single-direction checkpointed migrations instead of uncontrolled dual-writes.

### Feature Flags and Rollback

Feature flags disable new logic without swapping binaries, but do not automatically undo already-persisted side effects. Document flag scope, owner, default, expiry, and verification steps.

## 17. Phased Deployment Plan

A structured plan can use these phases:

### Phase A — Discovery

- Inventory JDK, dependencies, flags, agents, and native libraries.
- Map contracts and data flows.
- Record baseline metrics and existing errors.
- Assess security posture.
- Identify compatibility gaps and owners.

### Phase B — Build and Test

- Compile with the target JDK.
- Run static checks and dependency checks.
- Run unit, integration, contract, security, and performance tests.
- Test startup/shutdown and container limits.
- Rehearse database/message migrations.

### Phase C — Prepare

- Produce immutable artifacts/images.
- Verify digests, signatures, and provenance where applicable.
- Prepare configs, secrets, certificates, and truststores.
- Execute expand migrations.
- Verify backup/restore and rollback paths.
- Prepare dashboards, alerts, and runbooks.

### Phase D — Canary

- Deploy to a small group.
- Wait for readiness.
- Shift limited traffic.
- Observe technical, business, and security metrics.
- Compare against control.
- Pause or roll back if guardrails fail.

### Phase E — Rollout

- Ramp instance/traffic share in steps.
- Monitor mixed-version compatibility.
- Verify consumers, workers, and background jobs.
- Never execute contract migrations prematurely.

### Phase F — Verify and Contract

- Run smoke and business verifications.
- Reconcile data.
- Confirm no old consumers remain.
- Only then contract schemas or drop compatibility code.
- Archive results and close the change record.

## 18. Immediate Post-Deployment Verification

Verification must inspect processes, protocols, business behavior, and security.

### Runtime Checks

- Processes run the exact target JDK vendor/version/build.
- Command lines and JVM flags match intent.
- Collector and heap settings are accurate.
- Class loading shows no errors.
- Agents and native libraries load cleanly.
- Startup duration and warm-up are within bounds.

### Health Checks

- Startup probes succeed.
- Readiness reflects actual ability to serve traffic.
- Liveness checks only process states needing restart.
- Essential dependencies are reachable.
- Thread pools, queues, and schedulers are active.

### Functional Checks

- Smoke tests on primary endpoints.
- Login/authentication and authorization.
- Database reads and writes.
- Message publishing and consumption.
- File/object storage.
- Scheduled jobs and background processing.
- Data reconciliation and business invariants.

### Security Checks

- TLS handshakes and hostname verification.
- Certificate chains and expiration dates.
- Authentication and authorization.
- Secret mounts and rotation.
- Security providers and algorithms.
- Audit logs and access control.
- No debug flags or insecure fallbacks left enabled accidentally.

### Performance Checks

- p50/p95/p99 latency.
- Throughput and error rate.
- CPU, throttling, and memory.
- Allocations, GC pauses, and GC CPU.
- Thread counts, queue depths, and lock contention.
- Direct memory and native memory.
- Startup/warm-up and cache hit rates.

## 19. Post-Deploy Observation and Regression Detection

A passing smoke test proves only that a few paths worked at the moment of testing. Maintain an observation window long enough to cover workloads and business cycles.

### Technical Metrics

- Request rate, error rate, and latency percentiles.
- CPU/memory and container throttling.
- Heap used/committed, allocation rate, and GC pauses.
- Thread counts, deadlocks, and executor queues.
- Connection pool usage and timeouts.
- JFR events, GC logs, and code cache where relevant.

### Business Metrics

- Transaction success rate.
- Payment/order completion.
- Message processing lag.
- Data reconciliation counts.
- User logins/conversions.
- Scheduled job completion.
- Duplicate or missing events.

### Security Signals

- Authentication failures.
- TLS handshake failures.
- Unusual authorization denials.
- Certificate/key expirations.
- Audit events and anomalous secret accesses.
- Dependency vulnerability / SBOM alerts.

### Compare Apples to Apples

Compare the candidate against a baseline/control with matching traffic mix, tenant, region, host class, and time window. A regression in one tenant or payload type can be masked by aggregate averages.

## 20. Collecting Evidence When Cutover Hits Issues

When a regression occurs, preserve evidence before making further changes.

| Artifact | Helps Answer |
|---|---|
| Application logs | Per-request errors, versions, correlation IDs |
| GC logs | Pauses, collection causes, heap behavior |
| JFR | CPU, allocations, locks, compilation, runtime events |
| Thread dumps | Thread states, deadlocks, lock waits |
| Heap dumps | Retained objects and paths to GC roots |
| `hs_err_pid` logs | Fatal JVM/native crashes |
| NMT output | Native memory tracked by HotSpot |
| Container/OS events | OOM kills, restarts, CPU/PID limits |
| TLS debug logs | Handshake/protocol/certificate diagnosis |
| Deployment records | Artifacts, configs, secret versions, rollout times |

Never collect heap dumps or TLS debug logs casually. They can contain sensitive data, request payloads, credential metadata, or internal details. Restrict access, encrypt, and bound retention.

## 21. Sample Rollback Runbook

A rollback runbook must be concrete enough for an on-call responder to follow without guessing.

### Before Rollback

1. Confirm the alert/regression and start timestamp.
2. Identify candidate version, instances, and traffic scope.
3. Check whether data, messages, or schemas have changed.
4. Determine which rollback units remain safe.
5. Preserve necessary logs, metrics, traces, and JFR recordings.
6. Notify owners per organizational incident procedures.

### Executing Rollback

1. Halt traffic ramp to the candidate.
2. Toggle off feature flags if new behavior can be disabled safely.
3. Drain and remove the candidate from traffic.
4. Route traffic back to the stable version if data contracts permit.
5. Roll back artifacts/JDK/configs in the tested order.
6. Never execute destructive schema rollbacks without a data recovery plan.
7. Restore consumer/producer compatibility and monitor queue backlogs.

### After Rollback

1. Confirm old instances pass readiness.
2. Run smoke and business verification tests.
3. Check data consistency and duplicate processing.
4. Monitor error rates, latency, GC, CPU, and dependencies.
5. Record rollback duration and impact.
6. Preserve evidence and open a follow-up for root cause remediation.

### When Rollback Is Unsafe

Halt destructive actions. Isolate the component and execute a forward-fix, restore, or reconciliation per approved plans. Never force an old binary to read a new schema without verified compatibility.

## 22. Security and Supply-Chain Checks in the Pipeline

Compatibility must never be traded for skipping security checks.

Before deploying, verify:

- Dependency trees and vulnerability scans.
- SBOMs for artifacts/containers.
- Artifact signatures/provenance where required by policy.
- Base images and OS package patch levels.
- No secrets baked into images or repositories.
- TLS/certificate configurations.
- Permissions and least privilege.
- Java agent and native binary provenance.
- Build reproducibility and artifact digests.
- Organizational license/policy checks.

### Pin Versions and Digests

Use explicit versions for dependencies and images where reproducibility is required. For containers, record image digests to know the exact deployed image. Avoid mutable tags like `latest` that hamper traceability.

### Security Exceptions Must Expire

If an old dependency or protocol must remain temporarily for compatibility, document the scope, owner, risk, mitigations, and removal deadline. Never let temporary exceptions become permanent config.

## 23. Common Cutover Mistakes

| Mistake | Consequence | Appropriate Practice |
|---|---|---|
| Verifying only that the build passes | Errors surface at runtime load, reflection, or TLS | Test on target JDK and image |
| Rolling back only the binary | Old binary fails on new schemas or messages | Design expand-contract and version compatibility |
| Upgrading JDK alongside major dependencies | Hard to isolate regression causes | Split changes into measurable steps |
| Copying all legacy JVM flags | Flags removed or tuned for wrong collector | Inventory and verify each flag |
| Disabling TLS verification to fix handshakes | Breaks server authentication and creates vulnerabilities | Fix certificates, trust chains, or secure protocols |
| Swapping certificates without overlap | Old clients stop trusting the server | Rotate with an overlap period |
| Contracting the database in the first rollout | Eliminates app rollback path | Expand first, contract later |
| Dual-writing without a consistency plan | Data stores diverge | Use transactions, outbox, or reconciliation |
| Running overly tiny or brief canaries | Misses rare failures | Ensure representative traffic, time, and samples |
| Checking only technical health | Business workflows can break silently | Run business smoke tests and reconciliation |
| Relying on one aggregate metric | Local regressions are masked | Segment by endpoint, tenant, region, and version |
| Not recording artifact/config digests | Cannot reproduce running versions | Archive deployment records |
| Restarting/rolling back repeatedly without backoff | Amplifies load and destroys evidence | Apply incident control and follow runbooks |
| Never rehearsing rollback | Missing permissions or artifacts discovered mid-incident | Test rollback before production |

## 24. Cutover and Post-Deployment Verification Checklist

### Before Cutover

- [ ] Inventory JDK, flags, dependencies, agents, native libraries, and container images.
- [ ] Verify source/binary/behavioral/data/protocol/security compatibility.
- [ ] Read JDK/framework release notes and migration guides.
- [ ] Check class-file versions, deprecated APIs, and internal APIs.
- [ ] Verify TLS, certificates, providers, keystores, and truststores.
- [ ] Verify schema, message, session, and cache compatibility.
- [ ] Capture baseline latency, throughput, errors, CPU, memory, and GC.
- [ ] Rehearse builds, migrations, backup/restore, and rollback.
- [ ] Define canary, guardrails, owners, and stop criteria.

### During Rollout

- [ ] Deploy artifacts/images with verified digests.
- [ ] Run expand migrations before code depends on the new schema.
- [ ] Keep old and new versions compatible during overlap.
- [ ] Wait for startup/readiness before shifting traffic.
- [ ] Monitor technical, business, and security metrics.
- [ ] Ramp traffic in stages.
- [ ] Halt rollout when guardrails fail.
- [ ] Do not run contract migrations prematurely.

### After Deployment

- [ ] Confirm JDK, flags, collector, and dependency versions.
- [ ] Run smoke tests and business workflows.
- [ ] Verify TLS, certificates, authentication, and authorization.
- [ ] Reconcile data, messages, and background jobs.
- [ ] Check latency percentiles, throughput, and error rates.
- [ ] Check CPU, heap, native memory, GC, and threads.
- [ ] Monitor across the defined observation window.
- [ ] Contract schemas only after no old consumers remain.
- [ ] Archive evidence, deployment records, and decision outcomes.

## 25. Self-Check Exercises

### Exercise 1: JDK Upgrade Compiles Cleanly

An application compiles on the new JDK, but throws reflective access errors at runtime during framework startup.

**Question:** Which compatibility types were not verified? Which tools and integration tests would you use?

**Hint:** Binary/source compatibility does not guarantee runtime behavior; check module access, dependencies, and reflection.

### Exercise 2: Rollback After Database Migration

The new version adds a column and begins writing new data. Afterward, the application must roll back.

**Question:** Which conditions allow the old binary to keep running? When is a forward-fix required instead of schema rollback?

**Hint:** Expand-contract, dual-version compatibility, and not dropping old contracts prematurely.

### Exercise 3: TLS Handshake Fails After JDK Upgrade

The new client rejects the old server's certificate or cipher.

**Question:** Which components should be inspected? Why is disabling hostname verification an inappropriate fix?

**Hint:** Protocols, ciphers, certificate chains, SANs, truststores, and disabled algorithms.

### Exercise 4: Rolling Deployment with a New Message Schema

A new producer adds a required field in messages while old consumers are still running.

**Question:** Why can the rollout break old consumers? Design the deploy order and schema evolution.

**Hint:** Consumer-first or expand schema with optional/default fields before producers emit new data.

### Exercise 5: Canary Shows Good Latency but Rising Business Errors

The candidate exhibits better p99 than control, yet completed transaction rates drop.

**Question:** Why can this rollout not be declared successful? Define guardrails and actions.

**Hint:** Correctness and business metrics are mandatory conditions alongside performance.

### Exercise 6: Certificate Rotation

The server swaps its certificate before all clients update their truststores.

**Question:** What is the risk? Design the overlap and rotation order.

**Hint:** Update trust first, switch certificates, verify, and only then remove old trust anchors per the PKI model.

### Exercise 7: Rollback Cannot Reverse Data Changes

A migration dropped an old column and new code wrote an incompatible schema.

**Question:** Why can rolling back the binary break the service? What criteria guide choosing forward-fix, restore, or reconciliation?

**Hint:** Separate code rollback from data rollback; evaluate source of truth, backups, and consistency.

## 26. Key Takeaways for Cutover Planning

A reliable cutover plan answers five questions:

1. **What is changing and what depends on it?** Inventory JDK, APIs, dependencies, native libraries, data contracts, TLS, and deployment environments.
2. **Can old and new versions coexist?** Verify binary, behavioral, protocol, message, session, and schema compatibility.
3. **In what order do we deploy?** Expand schemas, deploy compatible code, canary, roll out, and contract only after no old consumers remain.
4. **When do we stop or roll back?** Set technical/business/security guardrails and identify rollback units alongside data constraints.
5. **What evidence proves success?** Verify readiness, business workflows, TLS, data reconciliation, latency, throughput, GC, memory, and security signals.

Never treat a passing build or process startup as sufficient proof for a migration. Validate cross-version contracts, engineer escape routes before writing incompatible data, roll out with small blast radius, and confirm with metrics and business outcomes. When data rollback is no longer safe, choose a forward-fix or controlled recovery rather than forcing an old version to run against state it does not understand.
