# Inspecting Failed Tasks Without Manually Modifying Stored Data

This lesson belongs to the **Troubleshooting** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` module. The module teaches how to operate Sonatype Nexus Repository to manage, distribute, and govern artifacts in build and release pipelines, including hosted, proxy, and group repositories, Maven/npm/Docker formats, retention policies, access control, CI/CD integration, backups, and incident response.

When a Nexus task fails, the primary objective is identifying which task ran, where it stopped, and which component raised the error. Nexus manages component metadata and blob store contents through internal mechanisms. Manually deleting, renaming, or editing files in storage directories or the database can desynchronize those two layers, making artifacts undownloadable or leaving orphaned data. Therefore, investigation must rely on status, logs, configuration, and infrastructure metrics; any repairs must go through Nexus-supported procedures.

## Learning Outcomes

After this lesson, operators can:

- Identify the exact task, task type, execution run, and affected repository or blob store scope.
- Gather enough status and log evidence to pinpoint root causes without mutating artifact data.
- Distinguish configuration errors, permission errors, disk space issues, backend connectivity failures, and internal Nexus bugs.
- Recognize when to pause investigation and escalate to Nexus administrators or storage operations teams.
- Prepare evidence to choose remediation via UI, API, or official support procedures.

## Understanding Tasks and Storage Data

Nexus Repository runs background tasks for scheduled or on-demand jobs such as enforcing cleanup policies, purging unreferenced data, compacting blob stores, updating search indexes, or running maintenance routines. Exact names and parameters depend on Nexus version, repository type, and deployment architecture.

A task may read metadata, write metadata, alter blob store contents, or update indexes. Even tasks whose names suggest inspection or repair can modify data. Consequently, you cannot judge whether a task is read-only solely from its name.

In storage management, distinguish two layers:

- **Component metadata:** data Nexus uses to track components, assets, versions, relationships, and searchability.
- **Blob store:** where actual artifact payloads and associated blobs reside.

Nexus maintains links between metadata and blobs via application logic. If you manually delete blobs, edit database files, rename folders, or copy files straight into storage directories, metadata may point to missing content or blobs may lack corresponding metadata. Direct modifications also bypass Nexus integrity checks, access controls, and lifecycle rules.

## Safe Inspection Workflow

### 1. Capture the Exact Failed Run

Open **Administration → System → Tasks** in the Nexus Repository UI. Select the task under investigation and record all displayed details. Field labels may vary across versions.

| Detail | What to Record | Why |
|---|---|---|
| Task name and type | Display name, task type | Identifies behavior and relevant documentation |
| Status | Current status and latest run result | Distinguishes never-run, running, completed, or failed |
| Timestamps | Start time, end time, timezone, and duration | Correlates Nexus logs and infrastructure events |
| Schedule | Enabled/disabled, recurring schedule, next run | Spots misconfigured schedules or unscheduled tasks |
| Scope | Repository, blob store, cleanup policy, or parameters | Isolates affected resources |
| Execution node | Instance or node executing the task, in multi-node setups | Locates logs from the exact process that ran the task |

Capture screenshots or notes of the detail view before leaving the screen. Do not click **Run**, **Run now**, delete, or edit settings during evidence collection. Rerunning a task can repeat deletions, compaction, or metadata writes.

### 2. Read the Run Logs

If the UI exposes task logs or run details, open them and locate the first error directly tied to that execution. Record:

- Full error message and the first root-cause exception in the chain.
- Repository, blob store, component, or endpoint names appearing in logs.
- Error timestamp and the steps immediately preceding task termination.
- Filesystem, database, storage service, or network error codes if present.

Do not read only the final `ERROR` line. Preceding lines typically reveal which operation was underway and where the root cause originated. When logs contain nested exceptions, focus on the earliest meaningful exception rather than generic wrapper messages like task failed.

When checking server-side logs, the standard log location for Nexus Repository 3 is the `log` directory inside the data directory, with the primary file typically named `nexus.log`. Exact paths depend on deployment configuration. In container deployments, the data directory is commonly mounted at `/nexus-data`, though you must verify your environment's actual mount. In Kubernetes, logs can be collected from the container runtime or cluster log aggregation platform.

Inspect logs spanning the run window, including several minutes before the error occurred. If logs rotated, inspect the corresponding archived log files. In multi-node setups, identify the node that executed the task and pull logs from that specific node. You can cross-check request logs or audit logs when determining whether a request or admin change triggered an event; those logs provide context and do not replace application logs.

### 3. Check Relevant Configuration

Compare task settings against the intended operational scope:

- Do the selected repository or blob store match operational intent?
- Are cleanup policies, filter criteria, package formats, or parameters appropriate for the repository?
- Does the task reference a resource that was renamed, deleted, or reconfigured?
- Does the schedule collide with backups, maintenance windows, sync jobs, or other heavy tasks?
- Is the task disabled or queued behind an earlier unfinished execution?

Only view configurations in the UI or authorized configuration sources. Record suspicious settings and change timestamps if known; do not tweak settings to experiment before identifying the root cause.

### 4. Inspect Infrastructure Health in Read-Only Mode

A task can fail even with valid Nexus configuration if the process cannot write to the data directory or reach its backend. Check available metrics from monitoring tools and the deployment platform:

- Free filesystem space and remaining inodes.
- Mount status, ownership, and permissions of the data directory path.
- Latency and I/O errors on volumes, filesystems, or remote storage services.
- Connectivity to the database, object storage, proxy upstreams, or dependent services.
- JVM memory, garbage collection, CPU, and container or process restarts.
- Alerts for quota limits, throttling, timeouts, or backend authentication errors.

On Linux, if authorized for host checks and once the exact data directory path is confirmed, these commands read system state safely:

```bash
# Replace /nexus-data with the actual data directory path.
df -h /nexus-data
df -i /nexus-data
findmnt -T /nexus-data
stat -c '%A %U:%G %n' /nexus-data
```

`df -h` reports space by bytes; `df -i` reports inode usage. `findmnt` displays the filesystem backing the path, and `stat` displays permissions and ownership of that directory itself. `stat` on the root directory does not guarantee every subdirectory has matching permissions; if deeper checks are needed, have OS administrators run them per access policy.

For containers, inspect container status and runtime logs via the platform management tool. For Kubernetes, inspect logs for the exact pod and container during the failure window. Keep all checks strictly read-only; never run delete, permission-change, remount, or volume-modification commands during diagnosis.

### 5. Classify Symptoms and Narrow the Root Cause

| Symptom | Possibilities to Check | Next Evidence to Gather |
|---|---|---|
| Task does not start or stays pending | Schedule, enabled state, previous run still active, scheduler, or node | Task details, expected run time, and node logs |
| Fails immediately at start | Invalid parameters, repository/blob store unavailable, permissions, or broken reference | First exception and task configuration |
| `Permission denied` or write error | Nexus process permissions, read-only mount, container security policy, or backend permissions | Application logs, `findmnt`, and permission info from OS admins |
| Out of space or cannot create files | Filesystem full, out of inodes, quota, or volume limit | `df -h`, `df -i`, storage metrics, and storage logs |
| Timeout, connection, or auth error | Network, DNS, certificates, credentials, endpoint, or backend service | Timestamped logs and backend health from owning team |
| Task runs long then fails | Slow I/O, backend interruption, JVM resources, large dataset, or schedule contention | Duration, resource metrics, and log sequence preceding timeout |
| Log reports database error or metadata/blob inconsistency | Issue in metadata or blob store layer | Nexus logs, datastore status, and backup/monitoring evidence |
| Task reports completion yet expected results are missing | Wrong scope, policy criteria, cache/index lag, or misunderstanding of task behavior | Parameters, target repository, completion logs, and task rules |

A single error message is rarely enough to prove root cause. For example, `Permission denied` could stem from filesystem permissions, mount flags, or container security policies; avoid blindly widening permissions. Similarly, timeout errors do not prove data corruption: inspect outage windows and backend health first.

### 6. Document the Incident and Escalate Next Steps

Compile evidence in a standard format so the receiving engineer can reconstruct events:

```text
Nexus version / deployment:
Instance or node:
Task name and type:
Repository / blob store in scope:
Task status:
Start time / end time / timezone:
First relevant error:
Related log excerpt:
Storage and backend observations:
Recent configuration or infrastructure changes:
Actions already performed (read-only):
```

Attach logs covering the necessary time window and redact credentials, tokens, passwords, sensitive headers, or URLs containing secrets before sharing. Keep timestamps, component names, and error codes intact so responders can still correlate events.

If evidence points to filesystem, volume, object storage, or database issues, escalate to the owning infrastructure team alongside the Nexus administrator. If errors relate to internal task behavior or data consistency, provide logs and Nexus version to authorized personnel to evaluate Sonatype-supported remediation procedures.

Only consider rerunning the task after the root cause is resolved and operators confirm the task type's side effects. Verify whether rerunning repeats deletions, compaction, cleanup, or metadata writes; confirm backups, maintenance windows, and monitoring plans as well. Never use task reruns as a diagnostic probe.

## Actions to Avoid

During investigation, never perform any of the following on Nexus's data directory, blob stores, or database:

- Deleting, renaming, moving, or overwriting blob files to free space or get a task to run again.
- Editing database files, running direct SQL updates, or altering internal metadata to remove error records.
- Copying artifacts straight into blob store directories or creating directory structures by guesswork.
- Deleting indexes, caches, or lock files to try restarting a task.
- Changing owners, permissions, mount options, or object storage ACLs without an approved plan.
- Repeatedly running cleanup, compact, repair, or reconcile tasks just to see if the error disappears.

These actions can break Nexus's linkage between metadata and artifact payloads, cause download failures, destroy audit trails, or make recovery much harder. If data repair is needed, use supported features or procedures for your running version with impact assessment and verified backups.

## Practical Example

A scheduled cleanup task for a Maven repository enters failed status at 02:15. The operator records the task type, target repository, latest run, and error timestamp. Task logs show the process could not write a temporary file inside the data directory; `nexus.log` at the same timestamp reports no space left on the filesystem.

The operator checks volume metrics and `df -h`, `df -i` on the exact mount. Disk usage hit threshold while inodes remained available. This evidence isolates the issue to filesystem capacity, showing no need to touch metadata or blobs. The incident record is handed off to storage operations to evaluate capacity and execute an approved expansion or space reclamation plan. Once infrastructure is fixed, the Nexus administrator reviews the cleanup task's impact, confirms backups, and schedules the rerun.

Throughout the process, the investigator never deleted blobs, edited the database, or reran cleanup to test. Consequently, artifact data remained intact while the infrastructure root cause was verified.

## Self-Check

1. **Why should you never directly delete a blob when a task fails?** Because metadata may still reference that blob; direct deletion can desynchronize Nexus and make artifacts unretrievable.
2. **When a task fails, what should you inspect first?** Identify task type, scope, run instance, and timestamp; then read logs around the failure window to find the first exception.
3. **What do `df -h` and `df -i` distinguish?** `df -h` checks filesystem byte capacity, while `df -i` checks remaining inodes.
4. **Should you click Run now to confirm the error is gone?** Not during diagnosis. Tasks can modify or delete data; rerun only after understanding side effects, resolving the root cause, and making an operational decision.
5. **What should you do when logs mention database or blob store inconsistency?** Preserve evidence, note version and blast radius, and escalate to Nexus administrators or storage teams to select a supported recovery procedure.

## Operational Takeaways

A failed task run is a signal to investigate task state and dependent components. Start from task details, logs, and infrastructure metrics; keep data untouched while gathering evidence; execute remediation only after identifying the root cause, evaluating blast radius, and choosing the right supported procedure for your Nexus version.
