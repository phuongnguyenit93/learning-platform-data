# Tracking Read Position, Log Rotation, and Truncated Files

Log collection does not end once the Agent reads a file for the first time. When an application rotates a file, shrinks a file, or the Agent restarts, you must determine where it will resume and which bytes remain available to read. Simply checking whether "new logs appear in Datadog" can miss a window of lost data or a re-read batch.

This lesson focuses on log files tailed by the Datadog Agent. Examples of inodes and file descriptors use the Linux model; on Windows or network filesystems, file identification and lifecycle mechanisms have platform-specific differences to verify.

## 1. A path is not the entire file identity

A path such as `/var/log/checkout/app.log` is a name used to locate a file. After rotation, that same path may point to a brand-new file.

| Concept | Meaning |
|---|---|
| Path | Configured path name used to locate the file |
| File identity | How the OS or collector distinguishes the underlying file |
| Inode on Linux | An identifier of the file object within a filesystem |
| File descriptor | Handle opened by a process to read or write |
| Offset | Byte position inside the file's contents |
| Checkpoint or registry | Saved state tracking where reading should resume |

Do not treat the inode number alone as a global identity: filesystem boundaries, inode reuse, and collector internals also matter. Depending on version, the Agent may also use content-based fingerprinting. When investigating, record the path, filesystem, observed identity, and Agent version.

A common scenario:

```text
Before rotation:
app.log       → file A

After rename and create:
app.log.1     → file A
app.log       → file B
```

On Linux, a process that already opened file A continues accessing file A even after its name changes. Thus, an application or Agent configured for `app.log` may not yet hold a handle to the new file currently sitting under the name `app.log`.

## 2. Current read position differs from the saved checkpoint

A log traverses several steps:

```mermaid
flowchart LR
    A["Application writes and flushes"] --> B["Bytes in file"]
    B --> C["Tailer reads from offset"]
    C --> D["Line framing, decode, processing"]
    D --> E["Ship payload"]
    E --> F["Update resume state"]
    F --> G["Persist registry"]
```

This is a conceptual model for troubleshooting, not a list of every internal thread. Data may already be read into memory without yet completing transmission and state persistence.

For example:

```text
File size:                  200,000 bytes
Read into process:          180,000 bytes
Saved checkpoint:           160,000 bytes
```

These three numbers do not mean the same thing. Never manually edit a checkpoint to 180,000 just because the tailer read that far; the slice between 160,000 and 180,000 may not have finished processing and shipping.

The Agent stores offset information in a registry to resume positions. The auditor source code shows the registry stores offsets and related state in the logs runtime path. This is operational Agent data, not a config file intended for routine manual editing. [Datadog Agent Logs Auditor](https://github.com/DataDog/datadog-agent/blob/main/comp/logs/auditor/impl/auditor.go).

Do not treat a checkpoint as proof that every log is indexed and searchable under your current filters. Transport, processing, routing, and indexing must be cross-checked separately if logs do not appear.

## 3. `start_position` does not always override an existing offset

For a `type: file` source, a simple lab configuration:

```yaml
logs:
  - type: file
    path: /var/log/dd-position-lab/app.log
    service: log-position-lab
    source: log-position-lab
    start_position: beginning
    tags:
      - env:lab
```

This assumes log collection is enabled in Agent config, the path exists, and the service account has read access.

Documented modes:

| `start_position` | Intent | When a saved offset exists |
|---|---|---|
| `beginning` | Read from start when no suitable resume state exists | Saved offset takes precedence |
| `end` | Start at the end when no suitable resume state exists | Saved offset takes precedence |
| `forceBeginning` | Force starting from the beginning of the file | Overrides resuming from saved offset |
| `forceEnd` | Force jumping to the end of the file | Overrides resuming from saved offset |

File tailing defaults to `end`; `beginning` does not support wildcard paths per current documentation. Do not apply these exact file rules blindly to every input type: container and journald inputs have separate behaviors and support conditions. [Host Agent Log Collection: Start Position](https://docs.datadoghq.com/agent/logs/#start-position).

Because saved offsets take precedence for `beginning`/`end`, switching from `end` to `beginning` and restarting will not reliably re-read an already-tracked file.

Conversely, leaving `forceBeginning` in long-term configuration can cause data to be re-read whenever the tailer reinitializes. `forceEnd` can skip unshipped data. Use them only when a replay or skip goal is explicitly defined and tested with a pilot batch.

## 4. Rename-and-create rotation

A common cycle:

1. Rename `app.log` to `app.log.1`.
2. Create a new `app.log`.
3. Signal the application to close its old handle and open the new file.
4. Keep the old file long enough for readers to finish draining it.
5. Compress or delete the old file per retention policy.

The Agent includes mechanisms to keep draining the rotated file while starting to tail the new file under normal rotation. However, the window for finishing the old file is bounded; it does not wait indefinitely. [Mechanisms to Ensure Logs Are Not Lost](https://docs.datadoghq.com/logs/guide/mechanisms-ensure-logs-not-lost/).

A critical application bug is failing to reopen after rename:

```text
app.log.1  ← application is still writing to the old handle
app.log    ← new file exists but does not grow
```

At that point, checking `app.log` size or restarting the Agent is not enough. You must inspect which file the application actually writes to and verify the logger or service reopen mechanism.

In the lab, check both ends: verify the new file receives logs and the old file stopped receiving new writes. If the old file keeps growing after rotation, determine whether that is brief transition behavior or a reopen failure.

## 5. `copy-truncate` carries different risks

Another mechanism keeps the original file in place:

```text
Step 1: copy app.log to app.log.1
Step 2: truncate app.log to 0 bytes
Step 3: application keeps writing to the same original file
```

Because the original file stays in place, the application does not necessarily have to reopen handles. However, copying and truncating do not form an atomic transaction with active application writes.

Suppose:

- The collector has read up to byte 80,000.
- The file currently holds 100,000 bytes.
- The file is truncated to 0 before the collector reads the remaining bytes.

Unread bytes may no longer exist in the original file. Even if a copy exists outside the collection scope or gets deleted, a checkpoint cannot reconstruct missing content.

Another case occurs when a file is truncated and then rapidly grows larger again. Looking only at the final file size can hide the brief window when the file was smaller than the offset. Collector truncation detection and fingerprinting must be verified on the exact Agent and filesystem in use.

When truncation is detected, the collector must reconcile that the old offset no longer matches current contents. Do not promise that every `copy-truncate` strategy guarantees zero loss and zero duplicates. Rotation designs must be tested under representative frequency and load.

In practice exercises, test rename-create and `copy-truncate` separately. Both may produce `app.log.1`, yet they alter file identity and content differently.

## 6. File truncation vs. log message truncation

The word "truncated" appears in multiple contexts:

| Case | What was cut | How to investigate |
|---|---|---|
| File truncation | File contents on the filesystem shrank | File size, offset, rotation, and write history |
| Message truncation | An oversized record was capped during processing | Line size, multiline rules, and message limits |
| Display truncation | The UI only renders part of the text | Open full log details and inspect the payload |
| Old file deletion | File object holding logs is no longer accessible | Retention, deletion timing, and read progress |

A `truncated` tag on a log message does not prove the underlying file was truncated. Conversely, a truncated file does not mean new logs will carry a `truncated` tag.

Datadog provides options to tag messages truncated because single-line or multiline records exceeded size limits. That belongs to record processing, separate from file offsets. [Automatic Multi-line Detection](https://docs.datadoghq.com/agent/logs/auto_multiline_detection/).

Distinguishing these early prevents raising message size limits when the actual fault comes from logrotate or file replacement.

## 7. Draining rotated files has a time limit

In standard file rotation models, `logs_config.close_timeout` controls how long the Agent keeps reading a rotated file; documentation notes a default of 60 seconds. If unread bytes remain when that timeout expires, remaining data may be dropped from collection.

An example configuration to test after confirming the root cause:

```yaml
logs_config:
  close_timeout: 180
```

This is a main Agent setting, not a field inside individual `logs:` items. Do not treat 180 seconds as a universal recommendation. Special platforms or filesystem profiles may follow specific rules; verify your version and effective configuration.

The Agent may log warnings containing `After rotation close timeout` along with remaining byte counts. That provides stronger evidence than merely noticing a gap in Log Explorer. [Troubleshoot Missing Log Bytes](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/).

Increasing the timeout helps when the Agent just needs slightly more time to finish draining an old file, though it also holds file descriptors and resources longer. If log generation continuously outpaces reading or shipping capacity, a longer timeout will not cure an ever-growing backlog.

Locate bottlenecks across every stage: file reads, multiline processing, CPU, encoding, compression, network, proxy, or intake delivery. Save warning timestamps and affected filenames to correlate with rotation cycles.

## 8. Permissions must stay valid after creating new files

Having read access to the current file does not guarantee the file created after rotation inherits the same owner, group, or ACLs.

For example:

```text
Before rotation:
app.log    owner=checkout group=logs-readers mode=0640

After rotation:
app.log    owner=checkout group=checkout mode=0600
```

If the Agent account only had access via `logs-readers`, the new file becomes unreadable. Symptoms can look like "the Agent failed to detect rotation", when the actual cause is access denied.

On Linux systems with appropriate tools, inspect access before and after rotation:

```bash
stat -c '%d:%i %s %a %U:%G %n' /var/log/checkout/app.log
namei -l /var/log/checkout/app.log
getfacl /var/log/checkout
getfacl /var/log/checkout/app.log
```

These are read-only inspection commands. Permissions must be verified using the actual service account, not just an administrator account.

Fixes may involve logrotate's `create` directive, managed groups, or default directory ACLs. Default ACLs apply to newly created files per filesystem rules; they do not retroactively change permissions on existing files. [Setting File Permissions for Rotating Logs](https://docs.datadoghq.com/logs/guide/setting-file-permissions-for-rotating-logs/).

Never add a duplicate logrotate rule for the same path just to set ACLs. Fix permissions at whichever mechanism owns rotation or coordinate with application config so two tools do not fight over one file.

## 9. Wildcards, archive files, and active tailed file limits

A broad wildcard can pull active files, backup files, and copies into the same collection scope:

```yaml
logs:
  - type: file
    path: /var/log/checkout/*
    service: checkout-api
    source: checkout
```

This configuration requires far closer scrutiny than an explicit active path. It can match non-log files or backups created during rotation.

A narrower pattern:

```yaml
logs:
  - type: file
    path: /var/log/checkout/*.log
    exclude_paths:
      - /var/log/checkout/debug.log
    service: checkout-api
    source: checkout
    tags:
      - env:prod
```

Choose patterns based on real filenames. `*.log` will not match `app.log.1`; the Agent continuing to drain an old file through an already-open tailer differs from rediscovering archive files after a restart.

The Agent enforces limits on concurrently tailed files. When a wildcard matches more files than that limit, file selection and priority behavior can leave some files unread. Review `open_files_limit` and file selection settings if telemetry points to this issue. [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#tail-directories-using-wildcards).

Do not assume the Agent decompresses `.gz` archives to backfill unread data. If archive replay is required, design a separate scoped workflow with time bounds and clear replay identifiers.

## 10. Containers must persist both logs and read state

Two pieces need to survive long enough:

1. The log content remains accessible.
2. The collector's resume state is persisted and recognized properly.

If the Agent container is replaced and its runtime directory resides only in ephemeral container storage, read positions will not carry over to the new container. Conversely, if source log files vanish with an application container, an intact checkpoint still cannot recover deleted data.

Datadog's Docker documentation mounts a volume for the runtime directory, such as `/opt/datadog-agent/run`, to preserve collection offsets across Agent container lifecycles. Verify the exact path against your deployment. [Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

When mounting log files into the Agent, mounting the parent directory lets the Agent see new files created by rename-create. Bind-mounting a single file can keep pointing to the old file object even after the host application replaces that name with a new file. Verify identity and content from inside the Agent container.

For runtime stdout/stderr, never edit internal runtime log files directly to simulate rotation. Use runtime-supported rotation mechanisms and check both runtime retention and collection lag.

## 11. Restarting the Agent does not mean re-reading from the start

When valid resume state exists and the source remains available, the Agent uses the saved offset to continue. Test at least two scenarios:

| Test | What to verify |
|---|---|
| Clean restart, no rotation | Resumes reading with no post-restart gap or unexpected replay |
| Rotation close to restart time | Agent accurately distinguishes old/new files and retains readable data |

Deleting the registry to "refresh the Agent" alters the baseline. It makes tracked files appear stateless, causing re-reads or skipped data depending on `start_position`.

If replay is required, run a deliberate procedure: identify exact files, byte ranges, timestamp ranges, service/source/tags, and expected volume. Avoid mixing replay events silently into production metrics without accounting for duplicates.

Never promise exactly-once delivery simply because a registry exists. Crashes, unsaved state, retries, file identity changes, and replay configs must all be verified with event IDs.

## 12. Use sequence IDs to detect loss and duplicates

Prepare lab logs with one JSON event per line ending in a newline, for example:

```json
{"message":"rotation test","lab_run":"rotation-01","seq":1,"phase":"before"}
{"message":"rotation test","lab_run":"rotation-01","seq":2,"phase":"before"}
{"message":"rotation test","lab_run":"rotation-01","seq":3,"phase":"after"}
```

`lab_run` identifies the test run, and `seq` increments monotonically across the entire run. Do not reset `seq` when files rotate; use `phase` to mark before/after operations.

If you emit `seq` 1 through 1,000:

- Missing `seq` values indicate gaps to investigate.
- Repeated `seq` values indicate duplicates or duplicate emission by the app.
- Receiving 1,000 total records does not prove all 1,000 distinct `seq` values arrived.
- Having min 1 and max 1,000 does not prove nothing is missing in between.

Query the test batch:

```text
service:log-position-lab env:lab @lab_run:rotation-01
```

Compare counts, group by `seq`, or export an appropriately scoped result set to check. Account for UI display/export limits and indexing delay; do not just count rows visible on one screen. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Embedding a run ID in the content separates newly generated records from replayed records. That gives far stronger proof than comparing identical generic messages before and after a restart.

## 13. Practice exercises with a dedicated lab file

Use only a directory and log source dedicated to the lab. Truncation destroys file contents, so never run these tests on production logs.

### Test A: initial read and resume

1. Prepare a file containing several sequence lines before the Agent starts tracking it.
2. Configure the explicit path with `beginning`.
3. Wait for the Agent to ship and verify the test batch.
4. Append new sequences.
5. Cleanly restart the Agent, append more lines, and cross-check IDs.
6. Explain why `beginning` does not force re-reading a file that already has a saved offset.

### Test B: rename-create

1. Emit a range of sequences before rotation.
2. Trigger rotation using the chosen lab tool or logger.
3. Confirm old and new files differ by observed identity.
4. Have the application open the new file and continue emitting sequences.
5. Check the old file, new file, Agent logs, and Datadog.
6. Repeat under representative load to test whether the tail of the old file drains in time.

### Test C: `copy-truncate`

1. Use a fresh `lab_run`.
2. Emit sequences and perform `copy-truncate` on the lab file.
3. Record sizes and identities before and after.
4. Continue emitting sequences without changing the search scope mid-test.
5. Check for missing or duplicate IDs, especially around the truncation boundary.
6. Compare outcomes with rename-create and explain the test's limitations.

### Test D: new file permissions and runtime state

Test creating a new file with different permissions in the lab to recognize the symptom. Then restore permissions through proper owning config. If the Agent runs in a container, verify the state volume persists across an authorized recreate.

Do not delete the registry just to make a test "work". When problems occur, preserve state and evidence to diagnose root cause.

## 14. Symptom-based troubleshooting

| Symptom | First thing to check |
|---|---|
| File exists, older logs missing | `start_position`, saved offset, and when tailing began |
| Changed to `beginning`, still no replay | Existing saved offset takes precedence |
| After rotation `app.log` stops growing | App did not reopen; still writing to old file |
| `app.log` has new data, Agent does not read | New file permissions, path, mounts, and discovery |
| Tail end of old file lost | Rotation timeout, read/send speed, early compression or deletion |
| `copy-truncate` shows gaps | Bytes erased before reading and how collector detects changes |
| Many duplicate logs after restart | State not persisted, `forceBeginning`, overlapping collection configs |
| Agent misses some wildcard files | File count vs. `open_files_limit` and selection ordering |
| Final line missing | Missing trailing newline or waiting on multiline processing |
| Log carries `truncated` tag | Distinguish oversized message from truncated file |

When the root cause is backpressure, longer file retention buys time but does not replace restoring delivery throughput. When the root cause is permissions, raising timeouts will not allow reading an access-denied file.

## 15. Document the operational contract

Every critical log source should have a concise specification:

```text
Path and pattern:
Application owning the file:
Rotation mechanism:
How the application reopens:
Retention before compression or deletion:
Permissions and ACLs on new files:
Peak frequency and throughput:
Start position:
Agent state storage location:
How restarts and rotations are verified:
Lab evidence of zero gaps/duplicates across sequences:
Known limitations:
```

Self-check questions:

- Why can the same path point to a different file after rotation?
- How does the live read offset differ from the persisted checkpoint?
- When a saved offset exists, does `beginning` force reading from the start?
- Why can `copy-truncate` lose data that checkpoints cannot recover?
- Why verify that an application reopened after rename?
- What cases does raising `close_timeout` solve, and which does it not solve?
- Why must containerized Agents persist runtime state across recreates?
- Is matching the expected total log count enough to prove zero loss and zero duplicates?
- How does a message `truncated` tag differ from file truncation?
- Why should modifying the registry be treated as altering collection behavior?

A reliably operated file-log pipeline keeps contents long enough, tracks file identity across changes, and persists resume state appropriately. Verification evidence must cover steady state, rotation, truncation, and restarts.