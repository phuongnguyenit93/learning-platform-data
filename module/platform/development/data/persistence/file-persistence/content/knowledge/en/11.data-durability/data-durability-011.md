# Storing Evidence of Configuration and Verified Durability Guarantees

An application may call `FileChannel.force(true)`, use `ATOMIC_MOVE`, lock files, and run scheduled backups, yet simply listing those APIs in documentation does not prove data is genuinely protected in the deployment environment. Outcomes also depend on the JDK, file system provider, file system type, mount options, storage devices, controllers, virtualization configuration, and how the application coordinates operations.

Operating a file-based data store safely requires retaining **evidence of actual configurations and verified guarantees**. This record shows which environment the application ran in, which configuration was declared, which properties were observed, which tests were executed, what the outcomes were, and within what scope conclusions hold.

Evidence is not a blanket promise that "data is always safe." A successful test supports only a specifically scoped conclusion. For example, a process-crash test on one virtual machine does not prove the system survives sudden power loss across all hardware. This lesson presents how to design an evidence record that is traceable, auditable, and updated whenever the environment changes.

## 1. Why Store Durability Evidence?

Data durability is the ability to retain acknowledged changes after failures within the system's guarantee scope. With file persistence, many layers contribute to the outcome:

- The application determines write ordering, `force`, renames, journal updates, and when to reply to callers.
- The JDK and file system provider translate Java calls into OS operations.
- The OS and file system manage caches, metadata, journals, and write ordering.
- Drivers, controllers, devices, and hardware caches determine how bytes are retained when power cuts.
- Deployment platforms such as containers, volumes, network file systems, or VMs may add additional storage layers.

Storing only application configuration leaves operators unaware of which file system was actually used or whether the hardware honors sync policies. Storing only test results leaves readers unaware of which environment ran the tests. Thus, an evidence record must link configuration, environment, verification actions, and conclusions.

For instance, a report stating "atomic replace verified" must answer:

1. Were source and target files on the same file system?
2. Were the exact provider and mount identical to production?
3. Did the target already exist during the test?
4. Were concurrent readers observed during replacement?
5. Did the test verify namespace atomicity or power-loss survival?
6. Do results include logs, test IDs, timestamps, and environment identifiers for traceability?

Without this context, conclusions are easily overgeneralized beyond actual evidence.

## 2. Distinguishing Declared Configuration, Observed State, and Verified Guarantees

Records should separate at least four categories of information:

| Category | Meaning | Example |
|---|---|---|
| Declared configuration | Settings declared by the application or infrastructure | Policy calling `force(true)`, intended volume, backup schedule |
| Observed environment | Values read directly from the environment at collection time | JDK version, provider scheme, `FileStore` type |
| Tested behavior | Behavior observed via a specific test execution | Atomic move test PASS on test directory |
| Verified claim | Bounded conclusion supported by configuration and tests | Process-crash recovery PASS on recorded build and file system |

Never collapse these categories into a single boolean like `durable=true`. A configuration may be declared yet undeployed; a test may pass in staging without running in production; an API may return normally without having been verified across power loss.

Use explicit statuses:

- `DECLARED`: present in configuration or design.
- `OBSERVED`: collected from the live environment.
- `TESTED_PASS`: test executed and met criteria.
- `TESTED_FAIL`: test executed and failed.
- `NOT_TESTED`: no evidence exists.
- `INCONCLUSIVE`: test produced insufficient data for a conclusion.
- `EXPIRED`: evidence exceeded policy age or environment changed.

These statuses are internal conventions for an evidence catalog, not external compliance certifications. Every claim must cite its source and scope.

## 3. Configurations That Should Be Recorded

Not every system needs the same attribute set. For a Java file-based store, a baseline profile typically records:

| Group | Information to Record |
|---|---|
| Application | Service name, build ID, commit/version, active storage configuration |
| Runtime | JDK vendor, Java version, runtime version, relevant JVM flags |
| Operating system | Name, version, kernel/build, and architecture |
| Java file system | Provider scheme, `FileSystem` class, logical root path |
| FileStore | Name, type, read-only flag, and supported attribute views |
| Volume | Logical ID, volume type, encryption policy, storage location |
| Mount | File system type, mount options, and cache policies if known |
| Device | Media/controller type and write-cache details if managed |
| Write protocol | Open options, buffers, `force` policy, atomic replace protocol |
| Concurrency | `FileLock` or lock manager, lock scope, and writer rules |
| Backup | Schedule, retention, replica location, and latest restore result |
| Verification | Test ID, timestamp, result, logs/artifacts, and executing person or pipeline |

Some details such as mount options, hardware models, and cache policies have no portable Java API to inspect completely. Collect them from OS settings, deployment platforms, or infrastructure management systems. Never guess mount options from `FileStore.type()` alone.

Store only information required for verification. Avoid placing passwords, tokens, private keys, credentials, customer file contents, or sensitive absolute paths in evidence records. Normalized root IDs or volume IDs can stand in for raw filesystem paths.

## 4. Collecting Runtime and `FileStore` Information in Java

Java can gather part of the observed environment configuration. Example:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.FileSystem;
import java.nio.file.Files;
import java.nio.file.Path;

static void printStorageEnvironment(Path storageRoot)
        throws IOException {
    Path root = storageRoot.toAbsolutePath().normalize();
    FileSystem fileSystem = root.getFileSystem();
    FileStore store = Files.getFileStore(root);

    System.out.println("java.version="
            + System.getProperty("java.version"));
    System.out.println("java.vendor="
            + System.getProperty("java.vendor"));
    System.out.println("os.name="
            + System.getProperty("os.name"));
    System.out.println("os.version="
            + System.getProperty("os.version"));
    System.out.println("os.arch="
            + System.getProperty("os.arch"));

    System.out.println("filesystem.provider="
            + fileSystem.provider().getScheme());
    System.out.println("filesystem.class="
            + fileSystem.getClass().getName());
    System.out.println("filestore.name=" + store.name());
    System.out.println("filestore.type=" + store.type());
    System.out.println("filestore.readOnly=" + store.isReadOnly());
    System.out.println("posix.attributes="
            + store.supportsFileAttributeView("posix"));
    System.out.println("dos.attributes="
            + store.supportsFileAttributeView("dos"));
}
~~~

This example collects values reported by the JVM and provider. `FileStore.name()` and `type()` are provider descriptions, not immutable drive identifiers. They can change across mounts or system upgrades. `supportsFileAttributeView` indicates only attribute view support; it does not prove atomic move, `force`, or durability capabilities.

The root path must exist and be accessible when calling `Files.getFileStore`. If the root has not been created yet, inspect the existing parent directory's volume or run provisioning before collecting.

`Runtime.version()` exists since Java 9. When recording runtime details on Java 9 or later, you can include:

~~~java
System.out.println("runtime.version=" + Runtime.version());
~~~

Do not treat the attributes above as complete infrastructure proof. They form one piece of the evidence record and must be linked with deployment manifests or administrator-supplied specs.

## 5. Recording Write and Synchronization Policies

The evidence record should describe the actual write protocol deployed, not merely API names:

- Whether files open with `READ`, `WRITE`, `CREATE`, `CREATE_NEW`, `APPEND`, or `TRUNCATE_EXISTING`.
- Whether buffers are flushed and streams/channels closed along every code path.
- Exact timing of `FileChannel.force(false)` or `force(true)`.
- Whether temporary files are written in the same directory as the target.
- Whether `StandardCopyOption.ATOMIC_MOVE` is used.
- How `AtomicMoveNotSupportedException` is handled.
- How metadata or manifests update after replacement.
- Which writer and reader locking protocols apply.
- When errors occur, how operations are marked for retry, conflict, or needs-reconciliation.

Never simply write `force=true` and conclude data is durable. Document which channel `force` is called on, after which operation, before or after rename, and whether required metadata is covered.

`FileChannel.force(true)` requests writing file content and metadata updates to the storage device per the API contract. For files on local storage, the API describes guarantees for updates made through the channel; for non-local storage, Java offers no equivalent guarantee. Final behavior still depends on the operating system, file system, and hardware.

## 6. Designing an Evidence Record

A record should contain enough metadata for traceability, test outcomes, and limitations:

~~~json
{
  "schemaVersion": 1,
  "evidenceId": "durability-2026-0042",
  "collectedAt": "2026-12-09T03:00:00Z",
  "service": "DATA_PERSISTENCE_FILE_PERSISTENCE",
  "applicationBuild": "build-8f31c2",
  "environmentId": "storage-prod-a",
  "scope": {
    "rootId": "primary-data",
    "fileStoreType": "example-fs",
    "providerScheme": "file"
  },
  "runtime": {
    "javaVersion": "21",
    "os": "Linux",
    "architecture": "x86_64"
  },
  "declared": {
    "forcePolicy": "force(true) after data write",
    "replacePolicy": "same-directory temp and atomic move",
    "backupPolicy": "daily with restore verification"
  },
  "tests": [
    {
      "testId": "atomic-replace-01",
      "result": "TESTED_PASS",
      "testedAt": "2026-12-08T22:00:00Z",
      "artifact": "test-run-991/atomic-replace.log"
    }
  ],
  "limitations": [
    "Power-loss test not performed",
    "Directory metadata durability not independently verified"
  ],
  "revalidateOn": [
    "JDK upgrade",
    "filesystem or mount change",
    "storage controller change"
  ]
}
~~~

Values in the example illustrate structure only. Never copy them as real test results unless actually collected. Evidence records should identify the source of each field—such as runtime APIs, deployment manifests, OS telemetry, or test pipelines.

Distinguish clearly:

- `collectedAt`: when the record was assembled.
- `testedAt`: when the specific test ran.
- `validFor`: environment or build to which the evidence applies.
- `expiresAt` or `revalidateOn`: timestamp or changes requiring re-verification.

Never put a single `verified=true` flag for an entire record if some tests never ran or have expired. Attach status per claim or per test.

## 7. Mapping Claims to Tests and Artifacts

Every durability claim must trace back to one or more tests:

| Claim | Required Evidence | Invalid Extrapolation |
|---|---|---|
| Temp file written completely before publication | Byte/length/digest checks and `force` ordering | Does not prove power loss cannot drop the rename |
| Atomic replace is supported | Move test on same `FileStore` with concurrent readers | Does not prove `force` or power-loss durability |
| Locks prevent cooperating writers from overwriting | Multi-process test following same lock protocol | Does not protect against programs ignoring locks |
| Journal recovers from process crashes | Fault injection and restart tests | Not equivalent to power loss or device failure |
| Backups can be restored | Restore test and digest/metadata verification | Does not prove all future backups will be valid |
| `force` invoked in correct order | Trace/logs or protocol-verifying tests | Does not prove real hardware retained bytes across power loss |

Artifacts should include test IDs, test source or version, logs, test configs, assertion outputs, and artifact checksums. If artifacts are stored externally, the record must hold a stable identifier and access rules so auditors can reopen them.

A `PASS` result lacking logs or build identifiers is hard to trust in an audit. Conversely, a massive log lacking test IDs, pass/fail criteria, and environment context proves very little.

## 8. Verifying Atomic Move on the Target File System

Atomic move capability depends on provider and file system. A proper test must create source and target inside the same test directory, on the exact `FileStore` the application will use:

1. Create target file with old-version content.
2. Create temporary file with verified new content.
3. Run one or more readers continuously opening the target and verifying every observed read yields a complete old or new version.
4. Perform the move with `ATOMIC_MOVE`.
5. Record exceptions, source/target states, and final digests.
6. Repeat for both existing and non-existing targets as supported by the provider.
7. Log `FileStore`, provider, OS, JDK, test ID, and artifacts.

Never create the source in a directory on a different file system and move to target when testing same-filesystem atomic moves. Nor should you assume a local-disk test proves identical behavior on NFS, SMB, container volumes, or virtual file systems.

An atomic move test verifies namespace behavior under test conditions. It does not test rename survival across power loss and does not prove directory metadata is durable.

## 9. Verifying `force` and Write Ordering

A write protocol test should verify the sequence:

```text
Write data to temp
        |
        v
Force temp data
        |
        v
Move temp -> target
        |
        v
Record commit
        |
        v
Verify target
```

Use fault injection to halt the process after each step:

- After writing partial data.
- After writing complete data, before `force`.
- After `force`, before `move`.
- After `move`, before writing `COMMITTED`.
- After commit, before cleanup.

After each restart, inspect target, temp, journal, and digests. The goal is confirming recovery never falsely reports commits, never deletes valid versions, and is idempotent across reruns.

Killing a process tests only one failure class. Data in the OS page cache can survive process termination. Thus, process-crash tests do not prove resilience to OS crashes or power loss.

Evaluating power-loss durability requires a test environment capable of cutting power or simulating power loss at the right infrastructure tier, representative hardware, recovery criteria, and post-boot verification. Conclusions apply strictly to the tested configuration; never extrapolate to different hardware or firmware.

## 10. Verifying Inter-Process Locking

`FileLock` does not protect data if other writers ignore the protocol. Evidence records should document:

- Whether locking targets a separate lock file or byte ranges of the data file.
- Shared vs. exclusive locks.
- Lock scope: file, record, or operation.
- Behavior when a process dies.
- Handling `OverlappingFileLockException` within the same JVM.
- Local vs. network file system.
- Whether external programs are permitted to write directly.

Multi-process tests should execute concurrently against the same storage directory:

1. Start writer A and acquire the lock.
2. Start writer B; verify it blocks or receives conflict status per design.
3. Have A write, `force`, and release the lock.
4. Let B proceed and write another operation.
5. Verify sequences, checksums, and final contents have zero interleaving.
6. Force-kill A while holding the lock; verify B can recover locking once the OS reclaims resources.

Repeat on the exact deployment file system type. Locking on network file systems can behave differently than on local file systems. `FileLock` is advisory on many platforms; an uncooperative program without locks can still corrupt the file.

## 11. Verifying Backup and Restore

Having backups is not synonymous with being recoverable. Backup evidence should include:

- Data source and generation or snapshot timestamp.
- Copy method and how snapshot consistency is ensured.
- Backup storage location and independence from primary storage.
- Checksums or manifests for every file or segment.
- Retention, encryption, and access controls.
- Timestamp of the most recent restore test.
- Post-restore readback, checksums, record counts, and business verification results.

Restore tests must actually restore into an isolated test location without overwriting production data. After restoring, verify:

1. File counts and total byte size.
2. Checksums of critical files.
3. Headers, versions, journals, and indexes.
4. Ability to open data with the matching application version.
5. Representative business queries or operations.
6. Recovery duration and potential data loss relative to RPO/RTO targets.

A backup with valid checksums can still be unusable if missing manifests, decryption keys, schemas, or required metadata. Thus, restore tests must cover the entire dependency set needed to boot the service.

## 12. Distinguishing Verification Levels

To prevent misunderstanding, an evidence catalog can define internal verification levels:

| Internal Level | Scope | Example |
|---|---|---|
| E0 - Configured | Declared configuration recorded | Application configured to call `force(true)` |
| E1 - API observed | API calls and outcomes verified | Move with `ATOMIC_MOVE` succeeds in test |
| E2 - Process recovery | Process kill and restart tested | Journal and target recover cleanly |
| E3 - Host/storage fault | OS reboot or representative storage-layer fault tested | Data verified after reboot or controlled power cut |
| E4 - Restore validated | Backup restored and business-verified | Isolated restore, checksums, and queries all pass |

This classification is an application-defined scale for organizing evidence, not an external standard certification or universal guarantee. Not every system requires E3, yet if business requirements include power loss or device failures, E0–E2 are insufficient to claim those scenarios were verified.

E4 verifies restore capability—an independent assessment axis rather than a higher step above E3 on a linear ladder. A system may achieve different levels per claim: for instance, atomic move at E1, process recovery at E2, backup restore at E4, and power-loss durability not tested. Never lump everything into one aggregate grade.

Always specify the exact fault model simulated:

| Failure Type | Example | What the Test Can Prove |
|---|---|---|
| Process failure | Kill process or inject error at write point | Recovery after a process terminates |
| OS/host failure | Hard reboot or kernel crash | State after OS restarts |
| Power loss | Controlled power cut on representative hardware | Storage behavior under the tested power-loss scenario |
| Device/media failure | Device error or loss of a volume | Error detection and recovery from another copy |
| Site/zone failure | Loss of infrastructure zone or storage domain | Recovery from an independent-domain copy |

A process failure test does not simulate OS failure. Nor does a clean reboot equate to a power cut, because the OS can flush data prior to shutting down. Accurately recording the fault model tells readers what the test covered and what it did not.

## 13. Storing Evidence Durably

Evidence records are themselves data needing protection. Storing evidence solely in the same directory as the data it describes means one file system error can destroy both data and evidence. Consider:

- Writing records append-only or as versioned snapshots.
- Including `schemaVersion`, `sequence`, timestamp, and checksum in every record.
- Using manifests to identify the active generation.
- Backing up evidence to an independent storage domain.
- Restricting modify/delete permissions and logging the user or pipeline creating evidence.
- Retaining test artifacts, logs, and configs bound to the evidence ID.
- Using digital signatures or MACs if tamper detection is required.

A plain checksum detects only accidental corruption when not modified alongside the data. If audit requirements demand authenticity, protect signing keys separately from the evidence store.

Never edit an old record to overwrite test results. Create a new evidence record linked to the previous one, stating the reason for re-running and the superseding outcome. History shows operators which environment backed a claim and when it expired.

## 14. When Must Evidence Be Revalidated?

Evidence is bound to a specific configuration. Mark it expired or trigger revalidation whenever changes affect the data path:

- Upgrading the JDK, switching JVMs, or changing file system providers.
- Changing OS, kernel, file system type, or mount options.
- Migrating from local disk to NFS, SMB, cloud volumes, or container volumes.
- Changing storage controllers, firmware, write caches, or power-loss protection settings.
- Modifying write code, `force` order, renames, journals, or locks.
- Changing backup formats, encryption keys, or restore tooling.
- Changing platform replication or snapshot topologies.
- Detecting data corruption, failed restores, or storage incidents.

Not every change requires re-running every test. Build a dependency matrix showing which changes impact which claims, and select the matching test suite. For instance, UI tweaks do not affect atomic move; altering file systems or mount options impacts it directly.

## 15. Designing Versioned Evidence Manifests

A composite manifest can reference multiple evidence records:

~~~json
{
  "manifestVersion": 1,
  "environmentId": "storage-prod-a",
  "activeEvidenceGeneration": 17,
  "claims": {
    "atomicReplace": {
      "status": "TESTED_PASS",
      "evidenceId": "atomic-move-2026-17"
    },
    "processCrashRecovery": {
      "status": "TESTED_PASS",
      "evidenceId": "crash-recovery-2026-09"
    },
    "powerLossDurability": {
      "status": "NOT_TESTED",
      "evidenceId": null
    },
    "backupRestore": {
      "status": "TESTED_PASS",
      "evidenceId": "restore-drill-2026-04"
    }
  }
}
~~~

A manifest lets dashboards or ops tools display active claims without parsing all artifacts. Every evidence ID must point to an immutable record containing checksums and environment metadata.

When generating a new manifest:

1. Write new evidence records into a separate generation.
2. Validate schema and checksums.
3. Verify every referenced evidence ID exists.
4. Write the new manifest to a temporary file.
5. Force content per policy.
6. Publish the manifest using a verified replacement protocol.
7. Retain the old manifest until the new manifest is read back and verified.

Manifest publication itself requires evidence of atomic move and durability. Never leave the manifest as a single point of failure without a prior version or ability to rebuild.

## 16. Java Data Model Example for a Test Result

A simple model can represent verification outcomes:

~~~java
import java.time.Instant;
import java.util.List;

enum EvidenceStatus {
    DECLARED,
    OBSERVED,
    TESTED_PASS,
    TESTED_FAIL,
    NOT_TESTED,
    INCONCLUSIVE,
    EXPIRED
}

record TestEvidence(
        String testId,
        EvidenceStatus status,
        Instant testedAt,
        String applicationBuild,
        String environmentId,
        String artifactId,
        List<String> limitations) {
    TestEvidence {
        limitations = List.copyOf(limitations);
    }
}
~~~

`record` requires Java 16 or later; `List.copyOf` was introduced in Java 10. On Java 8 or Java 9, use an immutable class and copy the list in the constructor. On Java 10 or Java 11, replace `record` with a class while keeping `List.copyOf`. Before serializing, validate that `testId`, build, environment, and `artifactId` are non-empty; `status` is a supported value; and `limitations` are recorded completely.

Never let `status=TESTED_PASS` be emitted merely because a test process exited with code 0. The pipeline must verify the test ran in the target environment, artifacts were created, required assertions executed, and results were not skipped.

## 17. Workflow for Generating Evidence Records

A workflow can follow this order:

1. Identify the claim to substantiate, such as atomic replace, process recovery, or backup restore.
2. Fix the scope: build, root/volume, file system, provider, OS, and JDK.
3. Collect declared configurations and observed metadata.
4. Choose tests matching the claim and failure level to verify.
5. Execute tests in an explicitly identified environment.
6. Collect logs, assertion outputs, artifacts, and checksums.
7. Document limitations, untested conditions, and assumptions.
8. Assign statuses per claim rather than one blanket result for the entire system.
9. Persist immutable evidence records and update the manifest.
10. Attach revalidation triggers when configurations or infrastructure change.

If a test cannot run because the environment lacks support, record `NOT_TESTED` or `INCONCLUSIVE`. Never convert it to `PASS` simply because an API threw no exception.

## 18. Common Mistakes

- **Storing configuration without test results:** shows what the application intends, not what behavior was verified.
- **Storing `PASS` without environment context:** results cannot be reliably applied to production.
- **Treating `FileStore.type` as mount configuration:** `FileStore` omits full mount options and physical hardware specs.
- **Treating `force(true)` as proof of power-loss safety:** an API call does not substitute for power-loss tests on representative hardware.
- **Treating atomic move as durability:** atomic namespace updates and crash persistence are two distinct properties.
- **Using process kills to claim power-loss recovery:** OS page cache can survive process termination.
- **Equating a successful backup job with verified restore:** you must actually restore and validate real data.
- **Omitting artifacts or build IDs:** makes tracing the exact test execution impossible.
- **Overwriting old evidence with new results:** erases history and hides when claims changed.
- **Omitting revalidation expiration:** stale evidence remains trusted after JDK, file system, or hardware upgrades.
- **Storing credentials inside evidence:** creates an unnecessary secret copy hard to govern.

## 19. Auditing and Reviewing Evidence Records

Periodically audit:

- Every claim showing `PASS` links to a valid evidence ID.
- Artifacts are readable and checksums match.
- Build ID, JDK, OS, file system, and volume match the running environment.
- Tests were not skipped or executed on a different scratch file system.
- Process crash, host crash, and power-loss results are cleanly separated.
- Restore tests verified both content and business operations.
- Untested claims still display `NOT_TESTED`.
- Outdated evidence is marked `EXPIRED`.
- The active manifest never references an incomplete generation.
- No credentials or sensitive data appear in records or logs.

Also test the recovery path of the evidence catalog itself: simulate corrupt manifests, missing artifacts, bad checksums, and interrupted evidence writes. When records cannot be read, operational tooling must report `UNKNOWN` or `INCONCLUSIVE`—never default to `PASS`.

## 20. Example Scoped Durability Report

A good report states both what is known and what remains unverified:

~~~text
Environment: storage-prod-a
Application build: build-8f31c2
JDK: 21.x
OS/filesystem: collected from deployment inventory
Java provider: file

Claim: Atomic replace
Result: TESTED_PASS
Scope: same-directory move on the recorded FileStore
Evidence: atomic-move-2026-17
Limit: does not establish power-loss durability

Claim: Process crash recovery
Result: TESTED_PASS
Scope: injected process termination at recorded write stages
Evidence: crash-recovery-2026-09
Limit: does not simulate host power loss

Claim: Power-loss durability
Result: NOT_TESTED
Reason: no controlled power-cut test on representative hardware

Claim: Backup restore
Result: TESTED_PASS
Scope: restore drill on isolated target, checksums and application read test
Evidence: restore-drill-2026-04
~~~

This is a presentation template, not executed results. Reports stating explicit scopes and limits let operators decide whether additional tests are needed, instead of creating a false sense of security from a generic `PASS` label.

## Conclusion

To substantiate durability guarantees, store evidence linking declared configuration, observed environment, tests, artifacts, and conclusion limits. Record the JDK, provider, `FileStore`, file system/mount, hardware, and write protocol; distinguish atomicity, `force`, process recovery, power-loss recovery, and restore. Each claim must carry its own status, scope of applicability, and revalidation triggers. Evidence records themselves also need versioning, checksums, access controls, and independent backups so they can be trusted and recovered.
