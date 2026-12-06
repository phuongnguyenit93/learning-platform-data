# Workflow for Running a Short-Lived Task and Collecting Results

In the **Running Containers and Process Lifecycle Management** chapter, this lesson explains how to use a container to execute a task with a clear start and end—such as generating a report, converting files, running migrations, processing data, or executing tests. A short-lived task typically runs once or on a schedule, completes its work, and exits. Operators need to design how logs, exit codes, and output artifacts are collected before the container is cleaned up.

This is a practical capability in the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module: learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. For short-lived tasks, understanding the main process, writable layer, volumes, and container lifecycle ensures results are captured completely even after the container exits.

## Learning Objectives

After completing this lesson, learners can:

- Distinguish containers running long-lived services from containers executing finite tasks.
- Choose foreground or detached execution based on monitoring and collection needs.
- Collect `stdout`, `stderr`, exit codes, and output artifact files from a task.
- Use `--rm` at the right time to auto-clean containers without losing needed results.
- Use volumes, bind mounts, or `docker cp` to retrieve files generated inside a container.
- Track background tasks using `docker logs`, `docker wait`, and `docker inspect`.
- Design repeatable run commands that handle errors and avoid duplicate side effects.
- Clean up containers and temporary resources after verifying results.

## 1. How Does a Short-Lived Task Differ from a Service?

A service typically runs continuously waiting for requests, such as a web server, API, or message broker. Service containers remain in the `running` state for long durations. Conversely, a job or batch task performs a finite amount of work and exits.

Examples of short-lived tasks:

- Generating a CSV report from input data.
- Batch-converting images or documents.
- Running database migrations prior to releasing a version.
- Validating configuration files.
- Syncing data from one source to another storage target.
- Running integration or smoke test suites.
- Cleaning up expired data on a schedule.

For a job, the container's main process normally represents the entire unit of work. Once that process exits, the container transitions to `exited`. The exit code reports the execution result per program convention: typically `0` for success and non-zero for errors.

A finished job does not automatically mean all outputs were saved safely. Logs may sit in `stdout`/`stderr`, while artifacts like reports or converted files must be written to a volume or bind mount accessible after the container exits.

## 2. End-to-End Workflow for Running and Collecting Results

A reliable operational workflow can be divided into these steps:

1. Identify the image, version, or digest to run.
2. Prepare inputs, configuration, secrets, and output storage directories.
3. Choose foreground to wait directly for output, or detached to monitor the job independently of the terminal.
4. Launch the container with explicit naming, mounts, and resource limits.
5. Collect `stdout`/`stderr` and exit code.
6. Retrieve artifacts from volumes, bind mounts, or the container filesystem.
7. Verify results and record success or failure status.
8. Remove containers and temporary resources once all data is collected.

```mermaid
flowchart TD
    A[Select image and job parameters] --> B[Prepare input and output mounts]
    B --> C[Run container]
    C --> D[Collect stdout and stderr]
    C --> E[Wait for process exit]
    E --> F[Retrieve exit code]
    D --> G[Collect artifacts]
    F --> H{Exit code = 0?}
    G --> H
    H -->|Yes| I[Verify and record success]
    H -->|No| J[Gather logs and classify error]
    I --> K[Clean up container]
    J --> K
```

The order of collection and cleanup matters greatly. Deleting the container before reading logs or copying output files can permanently destroy data residing solely in the writable layer.

## 3. Preparing the Image and Inputs for the Job

Jobs should run from a pre-built, tested image. The image must contain the executable, libraries, and default settings needed for the task. Reference images with versioned tags or digests when exact reproducibility is needed.

For example, a report-processing image can run as:

```bash
docker run --rm report-worker:2.1 --date 2026-12-01 --format csv
```

Here, the image may define `ENTRYPOINT` as the report generator; arguments after the image name pass straight to that program. If the image has no `ENTRYPOINT`, specify the command explicitly.

Inputs can be supplied in several ways:

- Environment variables for small, non-sensitive parameters like runtime environment, output format, or job ID.
- Bind mounts to read input files from a host directory.
- Named volumes to share persisted data across runs or containers.
- Appropriate secret mechanisms for credentials; never bake passwords into images.
- Networks so the job can reach required APIs or services.

Separate inputs, outputs, and logs into clear directories or filenames. This clarifies which files are inputs, which are newly generated, and which must be retained after completion.

## 4. Running in Foreground to Capture Direct Output

For brief jobs, foreground execution is usually simplest. The Docker CLI waits for the main process and streams the container's `stdout`/`stderr` to the terminal.

```bash
docker run --name report-once --env REPORT_DATE=2026-12-01 report-worker:2.1 --date 2026-12-01 --format csv
```

When the process exits, `docker run` exits with it. Without `--rm`, the container stays in the `exited` state for later inspection of logs, exit code, or filesystem.

To auto-remove the container once the job exits:

```bash
docker run --rm report-worker:2.1 --date 2026-12-01
```

`--rm` fits when:

- The task is short and needed output goes to the terminal or external storage.
- No post-run container inspection is required.
- No files need copying from the writable layer after completion.
- You want to avoid accumulating many `exited` containers from repeated runs.

Do not use `--rm` blindly. If you need `inspect`, post-run logs, or copying files from the container filesystem, keep the container until collection finishes.

### Saving stdout and stderr to Host Files

You can redirect Docker command output into host files. Example in Bash:

```bash
mkdir -p out
if docker run --rm report-worker:2.1 --date 2026-12-01 >out/job.stdout.log 2>out/job.stderr.log; then
  task_exit_code=0
else
  task_exit_code=$?
fi
printf 'exit_code=%s\n' "$task_exit_code"
cat out/job.stdout.log
cat out/job.stderr.log
exit "$task_exit_code"
```

This keeps `stdout` and `stderr` separate. The shell captures the exit code immediately after `docker run` so subsequent log-reading commands do not overwrite it. The script can then exit with that same code so CI/CD detects job failure.

To merge both streams into one file in Bash:

```bash
docker run --rm report-worker:2.1 --date 2026-12-01 >out/job.log 2>&1
task_exit_code=$?
printf 'exit_code=%s\n' "$task_exit_code"
```

When using pipelines such as `docker run ... | tee job.log`, remember that a pipeline's default exit code is typically the last command's exit code. In Bash, enable `pipefail` or inspect `PIPESTATUS` to preserve the Docker command's status.

In PowerShell, save both streams separately and capture the native command exit code right afterward:

```powershell
New-Item -ItemType Directory -Force .\out | Out-Null
docker run --rm report-worker:2.1 --date 2026-12-01 1> .\out\job.stdout.log 2> .\out\job.stderr.log
$taskExitCode = $LASTEXITCODE
Get-Content .\out\job.stdout.log
Get-Content .\out\job.stderr.log
"exit_code=$taskExitCode"
```

Exact redirection syntax depends on the shell. The key point is capturing the exit code before running another command.

## 5. Collecting File Artifacts via Bind Mount

`stdout`/`stderr` work well for logs and messages, yet poorly for passing large reports or binary outputs. For artifacts, mount a host output directory into the container.

Create the output directory first:

```bash
mkdir -p ./out
```

Run the job with a bind mount:

```bash
docker run --rm --name report-job --mount type=bind,source="$PWD/out",target=/out report-worker:2.1 --date 2026-12-01 --output /out/report.csv
```

The application writes `/out/report.csv` inside the container. Because `/out` is bind-mounted from `./out` on the host, the file appears on the host once the job finishes. The container can be removed via `--rm` while the artifact remains intact.

Keep in mind:

- The source directory on the host must exist with appropriate permissions.
- The container process's UID/GID must have write permission on the mounted directory.
- Bind mounts happen on the host running the Docker daemon. For a remote daemon, the source path resolves on that remote host, not automatically on your local terminal machine.
- Mount only required directories; avoid mounting the entire host filesystem.
- If an output file already exists, define whether the job overwrites, appends, or generates unique filenames.

One naming convention is embedding the job ID or timestamp into the filename so concurrent or repeated runs do not overwrite one another.

## 6. Using Named Volumes When Outputs Must Persist Independently

Named volumes suit scenarios where multiple containers or runs access data across independent lifecycles. Create a volume:

```bash
docker volume create job-results
```

Run the job and write output to the volume:

```bash
docker run --rm --name report-job --mount type=volume,source=job-results,target=/out report-worker:2.1 --date 2026-12-01 --output /out/report.csv
```

The volume persists after container removal unless explicitly deleted. Use a helper container to copy data from the volume to the host:

```bash
mkdir -p ./out
docker run --rm --mount type=volume,source=job-results,target=/data,readonly --mount type=bind,source="$PWD/out",target=/export alpine:3.20 sh -c 'cp -a /data/. /export/'
```

After verifying the copied file, delete the volume if its data is no longer needed:

```bash
docker volume rm job-results
```

Never delete a volume if it holds long-term data or is used by other containers. Volume cleanup must align with system retention and backup policies.

## 7. Retaining Containers to Inspect Results After Completion

When needing to inspect state, exit code, logs, or files inside the writable layer, omit `--rm`. Example:

```bash
docker run --name report-debug report-worker:2.1 --date 2026-12-01 --output /tmp/report.csv
```

Once the command completes, check status:

```bash
docker ps -a --filter name=report-debug
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' report-debug
```

View logs:

```bash
docker logs report-debug
docker logs --timestamps --tail 200 report-debug
```

Copy files from the stopped container:

```bash
mkdir -p ./out
docker cp report-debug:/tmp/report.csv ./out/report.csv
```

`docker cp` works on both running and stopped containers. After collecting logs and artifacts, remove the container:

```bash
docker rm report-debug
```

If output went into a volume or bind mount, `docker cp` is unnecessary for that data. Still verify that the file exists, has reasonable size, and is readable.

## 8. Running Detached to Monitor Jobs Independently of the Terminal

Detached execution suits jobs lasting longer than a terminal session, or when launching a job and monitoring it with separate commands.

```bash
docker run -d --name nightly-report --label job.type=report --label job.date=2026-12-01 --mount type=bind,source="$PWD/out",target=/out report-worker:2.1 --date 2026-12-01 --output /out/report.csv
```

The command returns the container ID. Follow logs live:

```bash
docker logs -f nightly-report
```

Wait for process completion with:

```bash
docker wait nightly-report
```

`docker wait` blocks until the container stops and prints the main process's exit code. Afterward, inspect details:

```bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.FinishedAt}}' nightly-report
```

Read `docker logs` before removing the container if post-run logs are needed. Use `docker cp` before removal if any files remain in the writable layer. Once everything is collected:

```bash
docker rm nightly-report
```

### Why Avoid `--rm` When Post-Inspection Is Needed on Detached Jobs?

With `docker run -d --rm`, Docker auto-deletes the container upon process exit. While convenient for fire-and-forget tasks, the container may disappear before an operator runs `docker logs`, `docker inspect`, `docker wait`, or `docker cp`. If post-run collection is needed, retain the container, wait for completion, collect exit code/logs/artifacts, and then remove it.

If auto-removal is desired, ensure output writes to a bind mount or volume and capture `stdout`/`stderr` during execution. For detached jobs, omitting `--rm` until collection finishes is usually easier to control.

## 9. Using `docker create` to Stage a Job Before Running

`docker create` creates a container in the `created` state without starting its process. This helps inspect configuration or stage a batch job prior to execution time.

```bash
docker create --name import-job --env IMPORT_MODE=incremental --mount type=bind,source="$PWD/input",target=/input,readonly --mount type=bind,source="$PWD/out",target=/out --memory=1g --cpus=1.5 importer:1.4 --source /input/data.csv --output /out/result.json
```

Inspect saved configuration:

```bash
docker inspect import-job
```

Start and attach the CLI to output streams:

```bash
docker start -a import-job
```

After the process ends, inspect exit code, logs, and artifacts. To observe independently, run `docker start` without `-a` and use `docker logs` and `docker wait`.

`docker create` fits workflows requiring strict separation between staging and execution. Without that requirement, `docker run` is usually simpler.

## 10. Capturing Exit Codes Properly

The exit code is a critical part of job output. It tells you whether the main process reported success or failure per program convention.

Ways to capture exit codes:

| Run Pattern | How to Retrieve Result |
|---|---|
| `docker run` foreground | Exit code of `docker run` reflects the container process status if Docker successfully started it |
| `docker run -d` | Initial command returns container ID; wait with `docker wait` or inspect after completion |
| `docker create` then `docker start -a` | CLI attaches to process; check status once `start` returns |
| `docker create` then `docker start` | Use `docker wait` to wait and retrieve exit code |
| Container retained after stop | Read `.State.ExitCode` via `docker inspect` |

Foreground example:

```bash
docker run --rm report-worker:2.1 --date 2026-12-01
task_exit_code=$?
if [ "$task_exit_code" -eq 0 ]; then
  echo "Job completed"
else
  echo "Job failed with exit code $task_exit_code"
fi
```

Detached example:

```bash
docker run -d --name batch-001 report-worker:2.1 --date 2026-12-01
task_exit_code=$(docker wait batch-001)
echo "Job exit code: $task_exit_code"
docker inspect --format '{{.State.ExitCode}}' batch-001
```

`docker wait` prints the exit code to `stdout`; scripts should save that value for reporting or downstream branching. If the daemon fails to create or access the container, the Docker command itself may fail before any container process launches. When classifying failures, distinguish Docker CLI/daemon errors from application exit codes.

## 11. Distinguishing Logs from Artifacts

Logs describe execution progress; artifacts are the output data generated by the task. These two categories require different collection mechanisms.

| Output Type | Examples | Collection Method |
|---|---|---|
| `stdout` | Progress messages, processed record counts | Terminal, redirection, `docker logs` |
| `stderr` | Warnings, error messages | Separate redirection, `docker logs` |
| Exit code | `0` or program error code | `docker run` exit status, `docker wait`, `docker inspect` |
| Artifact files | CSV, JSON, images, build packages | Bind mount, named volume, or `docker cp` |
| Execution metadata | Image, command, finish timestamp, state | `docker inspect` |
| Resource metrics | CPU, memory, I/O during execution | `docker stats` or monitoring system |

Avoid dumping large datasets into `stdout` just to extract results. Write CSV, JSON, or binary outputs to a dedicated output mount. Logs should contain actionable diagnostics like job ID, timestamps, record counts, and errors while omitting secrets or unnecessary personal data.

## 12. Verifying Output Completeness

Exit code `0` is a positive signal yet does not guarantee valid artifacts. After a job finishes, verify:

- Does the output file exist at the expected path?
- Is the file size greater than zero when data is expected?
- Is the file format readable and parseable?
- Do record counts or checksums match criteria?
- Do logs show warnings or business errors despite exit code `0`?
- Was output written to the target environment's volume or host folder?
- Should temporary files or sensitive data be purged per policy?

Quick check example on Linux:

```bash
test -s ./out/report.csv || { echo "Missing or empty report"; exit 1; }
wc -l ./out/report.csv
sha256sum ./out/report.csv
```

For JSON outputs, validate with an appropriate JSON checker in the pipeline. For large files, validate schemas, checksums, or record counts rather than printing entire file contents to logs.

## 13. Designing Jobs for Safe Re-Execution

A job may run more than once due to operator retries, pipeline timeouts, host restarts, or orchestrator redeliveries. Consider **idempotency**: running the same task multiple times should not produce unintended side effects.

Principles:

1. Attach a unique identifier to each run, such as `JOB_ID` or an execution ID.
2. Follow structured container names and output paths to prevent overwriting other jobs' results.
3. Define explicit behavior when output already exists: overwrite, version, or fail with an error.
4. For data-mutating tasks, use transactions, checkpoints, or appropriate locks.
5. Distinguish retries for transient errors from retries on invalid input data.
6. Cap retry counts with suitable delays; avoid infinite retries on failing jobs.
7. Record image digest, arguments, input versions, and exit codes for traceability.

Docker restart policies mainly serve long-running service containers. For one-off jobs, avoid enabling restart policies by default unless duplicate processing is explicitly prevented. Retry logic normally belongs in the scheduler, pipeline, or job manager so every attempt can be tracked.

## 14. Resource and Runtime Limits

Short-lived jobs can still consume substantial CPU, memory, processes, or I/O. Set appropriate limits to protect the host and co-located workloads.

Example:

```bash
docker run --rm --name compress-job --memory=1g --cpus=2 --pids-limit=128 --network=none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m compressor:1.0 --input /data/input.tar --output /out/output.tar
```

This is an illustrative configuration; if the job needs data access, mount inputs and outputs properly. `--network=none` fits jobs needing no network; omit it if the program downloads data or calls APIs.

Overall runtime timeouts are typically enforced by the shell, CI runner, scheduler, or orchestration platform. `--stop-timeout` sets how long Docker waits for graceful shutdown after sending a stop signal—it is not an automatic execution deadline for the entire job. If a job deadline is needed, use the orchestrator's timeout mechanism and ensure the application catches signals, writes checkpoints, or exits safely.

## 15. Securing Inputs, Secrets, and Outputs

Jobs frequently process real data or system credentials. Protect them during input passing, runtime, and output storage:

- Never bake passwords, tokens, or private keys into images.
- Avoid passing secrets directly on the command line where shell history or logs might expose them.
- Grant minimal secret read permissions only for the job's duration.
- Mount inputs read-only when the job does not modify source files.
- Mount only necessary output folders; never mount the entire host filesystem.
- Run under a non-privileged user when supported by the application.
- Restrict network access and target service permissions.
- Configure retention for logs and artifacts; scrub sensitive temporary data upon completion.
- Use trusted images pinned by version/digest so jobs run vetted code.

Example mounting input read-only and output writable:

```bash
docker run --rm --mount type=bind,source="$PWD/input",target=/input,readonly --mount type=bind,source="$PWD/out",target=/out --user 10001:10001 report-worker:2.1 --input /input/source.csv --output /out/report.csv
```

Host file permissions must align with the container's UID/GID. If the container cannot write output, fix ownership and permissions on the mounted folder rather than switching the container to root immediately.

## 16. Cleaning Up After Collecting Results

Cleanup is the final phase of the job lifecycle, executed only after saving needed exit codes, logs, and artifacts.

For a retained stopped container:

```bash
docker rm batch-001
```

For a running container needing shutdown first:

```bash
docker stop --time 30 batch-001
docker rm batch-001
```

If the container used a dedicated volume, delete it only after confirming data is no longer needed:

```bash
docker volume inspect job-results
docker volume rm job-results
```

Avoid running `docker system prune` or bulk-deleting resources as a routine post-job step. Broad cleanup commands can delete image caches, networks, or resources belonging to other workloads. Clean up only the specific containers, volumes, and temporary directories created by that job.

## 17. Complete End-to-End Example

Suppose we need to run a CSV report task. The image already has a suitable entrypoint and writes to the file path passed via flags. The host output directory must exist before starting.

```bash
mkdir -p ./out
job_name="report-20261201"
if docker run --name "$job_name" --mount type=bind,source="$PWD/out",target=/out --memory=512m --cpus=1 report-worker:2.1 --date 2026-12-01 --output /out/report.csv >"./out/$job_name.stdout.log" 2>"./out/$job_name.stderr.log"; then
  task_exit_code=0
else
  task_exit_code=$?
fi
printf 'job=%s exit_code=%s\n' "$job_name" "$task_exit_code"
if [ -s ./out/report.csv ]; then
  sha256sum ./out/report.csv
else
  echo "Report file is missing or empty"
  task_exit_code=1
fi
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$job_name"
docker rm "$job_name"
exit "$task_exit_code"
```

In this workflow:

- The container is retained (no `--rm`) so the script can inspect it after the process exits.
- `stdout` and `stderr` are saved separately on the host.
- The CSV file writes to a bind mount, persisting independently of the writable layer.
- The exit code is captured immediately after `docker run` and determines job status.
- File existence and non-empty content are verified before reporting success.
- The container is deleted only after results have been collected.

In production systems, add schema or record-count validation, unique job IDs, secret management, retry policies, and execution metadata persistence in a job-tracking store.

## 18. Common Mistakes When Running Short-Lived Tasks

### Container Removed Before Retrieving Logs or Files

Often caused by using `--rm` when post-run inspection is still needed, or deleting the container right after startup. Collect logs and artifacts before removal; if using `--rm`, direct outputs to mounts and capture logs during execution.

### Job Exits with Code 0 Yet No Output File Exists

The app may have written to the wrong path, received empty input, or treated a business failure as success. Inspect arguments, mounts, logs, and artifact contents rather than trusting the exit code alone.

### Output File Exists Yet Is Empty or Corrupt

Check whether the process was interrupted mid-write, whether it uses atomic temp-file-then-rename writes, and whether disk space and permissions were sufficient. Publish artifacts only after verifying format and contents.

### Unable to Capture Exit Code of a Detached Job

`docker run -d` only returns the container ID. Use `docker wait` or `docker inspect` after exit, and capture outputs prior to deleting the container.

### Job Runs Repeatedly and Creates Duplicate Data

Implement idempotency keys, job IDs, transactions, or deduplication. Never assume Docker guarantees exactly-once execution.

### Container Exits Immediately Even Though Task Should Run Longer

A container lives only as long as its main process. Check command, `ENTRYPOINT`, `CMD`, and whether the app self-daemonizes. Jobs must run their main process in the foreground so the runtime tracks their lifecycle accurately.

### Container Cannot Write Output

Verify mount paths, UID/GID permissions, read-only flags, and host filesystem state. Grant appropriate permissions on the target output folder instead of elevating the entire container to root.

## 19. Choosing How to Run and Collect Results

| Need | Suitable Approach |
|---|---|
| Short job needing only terminal logs and exit code | `docker run` foreground |
| Short job needing no post-completion inspection | `docker run --rm` foreground |
| Need container retained for status or log inspection | Run without `--rm`, collect, then `docker rm` |
| Background job needing completion synchronization | `docker run -d`, `docker wait`, `inspect` |
| Need output files to outlive container deletion | Bind mount or named volume |
| Need temporary file from writable layer | Retain container, `docker cp`, then remove |
| Need to review config prior to run time | `docker create` then `docker start` |
| Job needing safe re-runs | Unique job ID, isolated output paths, idempotent handling |

No single command suits every task. Choose the pattern based on execution duration, output format, post-run audit needs, and data lifecycle.

## Self-Check

1. Why do short-lived jobs typically run in the foreground with a main process staying alive until completion?
2. What are the benefits of `docker run --rm`, and when can it eliminate post-run auditability?
3. How do `stdout`/`stderr`, exit codes, and file artifacts differ?
4. Why should bind mounts or named volumes store output files that must survive container deletion?
5. For detached jobs, what information do `docker wait` and `docker logs` provide?
6. Why should `--rm` be avoided when `inspect` or `docker cp` is needed after a job finishes?
7. What risk does idempotency mitigate when a scheduler or pipeline retries a job?
8. How does `--stop-timeout` differ from a task execution deadline?
9. Design a workflow to run a file-conversion job: read-only input, host output, separated logs, exit code verification, and container cleanup.

Once you can independently collect logs, exit codes, and artifacts—and verify results before cleanup—you have built an observable, repeatable, and safe container workflow for short-lived tasks.
