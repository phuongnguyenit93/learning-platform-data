# Log Rotation, Reopening Files, and Disk Space Management

## 1. Why Must Logs Be Rotated?

In the **Logs** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The module scope also extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

Nginx writes access logs and error logs continuously while processing requests. Without a management policy, log files grow until they exhaust the filesystem. Once a disk fills up, Nginx can fail to write new logs, and other components on the same filesystem may fail to write temporary files, caches, PID files, or data needed to run.

**Log rotation** is the periodic process of moving current logs to archive files, creating new files for Nginx to continue writing, and applying policies to compress, retain, or delete older copies. A sound policy ensures:

- Nginx keeps writing to the active file after every rotation.
- Old logs remain readable for investigation and auditing.
- Old files are compressed or moved to appropriate storage.
- Copy counts and retention durations follow operational requirements.
- Disk space and inodes are not exhausted.
- Log access permissions remain correct after creating new files.
- Rotation does not drop logs outside an evaluated risk window.

Nginx can reopen log files via the `USR1` signal. On Linux, the `logrotate` tool typically renames files, creates new ones, and sends this signal afterward. For Nginx, this workflow is preferable to `copytruncate`.

After this lesson, you will be able to:

1. Explain why simply renaming an open log file is not enough.
2. Describe the rename, create, and reopen workflow using `USR1`.
3. Configure `logrotate` by time or file size.
4. Choose `rotate`, `compress`, `delaycompress`, `dateext`, `missingok`, and `notifempty`.
5. Distinguish rename/create from `copytruncate`.
6. Verify `postrotate`, `sharedscripts`, and filesystem permissions.
7. Estimate log storage based on request rate and retention.
8. Detect disk-full conditions, inode exhaustion, and deleted-but-open files.
9. Manage logs in containers and centralized logging architectures.
10. Test rotation on an isolated lab Nginx instance.

## 2. Lifecycle of a Log File

### 2.1. Nginx Keeps an Open File Descriptor

When Nginx opens an access log or error log, the process holds an open file descriptor pointing to the file's inode. A filename on the filesystem is merely a link to that inode.

If a tool renames `access.log` to `access.log.1`, the file descriptor Nginx holds still points to the old inode. Nginx continues writing to the renamed file. Creating a new file named `access.log` does not automatically redirect existing file descriptors to the new file.

This is why rotation must notify Nginx to reopen its files.

### 2.2. The Rename + Create + Reopen Workflow

```mermaid
sequenceDiagram
    participant R as logrotate
    participant FS as Filesystem
    participant M as Nginx master
    participant W as Nginx workers
    R->>FS: Rename access.log to access.log.1
    R->>FS: Create new access.log
    R->>M: Send USR1
    M->>FS: Reopen log files and set owner to worker user
    M->>FS: Close master's old descriptor
    M->>W: Instruct workers to reopen log files
    W->>FS: Open new access.log
    W->>FS: Close descriptor to old inode
    Note over R,FS: access.log.1 ready for compression/archival
```

Steps:

1. Rename the active log file to an archive name.
2. Create a new file with the right owner, group, and mode.
3. Send `USR1` to the Nginx master process.
4. Master reopens log files, sets ownership to the unprivileged worker user, and closes its old descriptors.
5. Master instructs workers to reopen log files; workers open the current paths and close old descriptors.
6. The archive file can now be compressed or moved to storage.

Nginx officially documents that upon receiving `USR1`, master and workers reopen log files; the old file is closed so further operations such as compression or archival can run.

### 2.3. Why Is Renaming Alone Not Enough?

Suppose:

- Nginx is writing to inode A via `access.log`.
- `logrotate` renames the path to `access.log.1`.
- `logrotate` creates a new `access.log`, inode B.
- Nginx still holds a descriptor to inode A.

As new requests arrive, Nginx keeps writing to inode A—that is, `access.log.1`. The new `access.log` stays empty. New logs are not going into the file the operator expects.

After sending `USR1`, Nginx reopens `access.log` and writes to inode B. The old descriptor to inode A is closed.

### 2.4. Do Not Delete Open Files to Free Space

If you delete `access.log.1` while Nginx still holds a descriptor to the old inode, the filename disappears from the directory yet the disk blocks are not freed. Space is only reclaimed when the last open descriptor closes.

On Linux, you can encounter cases where `df` reports the filesystem is nearly full yet `du` shows no matching large files. The cause is often an unlinked file still held open by a process.

Check with:

```bash
sudo lsof +L1
```

If deleted-but-open logs are found, identify the holding process and perform a proper reopen/close. Never kill processes indiscriminately without assessing service impact.

## 3. Sending the Reopen Signal to Nginx

### 3.1. USR1 Is the Signal to Reopen Logs

Nginx supports the `USR1` signal on its master process to reopen log files. On Linux/POSIX, you can send it directly to the master PID:

```bash
sudo kill -USR1 "$(cat /run/nginx.pid)"
```

The PID path is an example. Check the `pid` directive in Nginx config or service unit to confirm the right PID file. Never send the signal to a worker PID when the goal is having the master coordinate reopening across all workers.

You can use Nginx's command wrapper:

```bash
sudo nginx -s reopen
```

If running multiple Nginx instances or custom config files, specify the matching configuration:

```bash
sudo nginx -c /etc/nginx/nginx.conf -s reopen
```

The wrapper must read the config/PID file of the target instance. With multiple instances, never run a default command assuming it signals the right master.

### 3.2. Distinguishing reopen from reload

| Action | Purpose | Impact |
| --- | --- | --- |
| `USR1` / `nginx -s reopen` | Reopen log files | Workers keep running and switch to new files |
| `HUP` / `nginx -s reload` | Reload configuration | Master validates config, spawns new workers, gracefully shuts down old workers |
| `QUIT` / `nginx -s quit` | Graceful shutdown | Stops accepting new connections and finishes active ones |
| `TERM` / `nginx -s stop` | Fast shutdown | Stops quickly, potentially dropping active connections |

Routine rotation requires only `reopen`. Do not reload configuration on every log rotation if nothing in configuration changed.

### 3.3. Verifying After Reopen

After rotation:

1. Check that the new log file exists.
2. Send a test request.
3. Confirm the request appears in the new file.
4. Confirm the old archive stops growing.
5. Check the error log in case reopening failed.
6. Verify owner, group, and mode of the new file.

Example:

```bash
ls -l /var/log/nginx/
stat /var/log/nginx/access.log
tail -n 5 /var/log/nginx/access.log
tail -n 20 /var/log/nginx/error.log
```

Merely seeing the new file is not enough; verify Nginx actually writes to it.

## 4. How Does logrotate Manage Rotation?

### 4.1. logrotate Is an OS Utility

`logrotate` is a standard Linux tool to:

- Rotate files daily, weekly, monthly, or when exceeding a size threshold.
- Keep a specified number of archive copies.
- Compress older copies.
- Create new files with a defined mode, owner, and group.
- Execute pre/post-rotation scripts.
- Track state to avoid rotating files more frequently than policy intends.

Nginx does not run `logrotate` itself. On Linux, `logrotate` is usually triggered by `cron` or systemd's `logrotate.timer`. Check your distribution's actual schedule instead of adding a duplicate schedule.

### 4.2. logrotate Configuration Files

Configurations are typically placed in:

- `/etc/logrotate.conf`: global policy.
- `/etc/logrotate.d/`: per-service configuration files.

For example, an Nginx-specific file might be `/etc/logrotate.d/nginx`. The filename is only a convention; what matters is that the file is included by the main `logrotate` configuration.

### 4.3. Basic Rotation Configuration

Example:

```text
/var/log/nginx/*.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    dateext
    create 0640 nginx adm
    sharedscripts
    postrotate
        if [ -s /run/nginx.pid ]; then
            kill -USR1 "$(cat /run/nginx.pid)"
        fi
    endscript
}
```

Meaning:

- `daily`: evaluates rotation on a daily cycle.
- `rotate 14`: keeps 14 archive copies; does not automatically guarantee 14 calendar days if schedule or rotation conditions vary.
- `missingok`: does not error if the file is missing.
- `notifempty`: does not rotate empty files.
- `compress`: compresses archives, typically using gzip by default.
- `delaycompress`: delays compressing the newest archive until the next cycle.
- `dateext`: uses a date suffix instead of numeric sequence numbers.
- `create 0640 nginx adm`: creates the new file with the specified mode, owner, and group.
- `sharedscripts`: runs `postrotate` once for the entire group of files in the stanza.
- `postrotate`: sends `USR1` after renaming and creating the new file.

Replace `nginx`, `adm`, PID path, and log directory to match your distribution and real user/group. Never copy a config verbatim if Nginx runs under a different service account.

### 4.4. Why Use delaycompress?

After rotation, Nginx must reopen files and close old descriptors. `delaycompress` postpones compressing the most recent archive until the next rotation cycle. This provides a safety margin if a process or pipeline has not yet finished closing the old file.

Nginx normally closes old files quickly after a successful reopen, so immediate compression can work once the workflow is verified. However, `delaycompress` is a prudent default when multiple processes or collectors read archive files concurrently.

### 4.5. Paying Attention to New File Permissions

`create` sets the mode, owner, and group of the newly created log file. Workers need write access via their file descriptors after Nginx reopens. Operations teams or agents may need read access.

Per Nginx's documented reopen behavior, the master reopens log files and changes ownership to the unprivileged user workers run as. Therefore, the owner in `create` should match the worker user, while group and mode must allow workers to write and collectors to read per policy. Verify actual owner/group/mode after rotation on your exact distribution and runtime setup.

If `logrotate` runs under a user/group lacking sufficient permissions, rotation can fail. `su user group` in a stanza specifies the identity `logrotate` uses for file operations; pick an identity with only required privileges and keep parent directories secure. Note that `postrotate`/`prerotate` scripts still run as the user/group that invoked `logrotate`, not switching automatically to the `su` identity; the invoking user must have permission to signal the Nginx master.

### 4.6. postrotate and sharedscripts

`postrotate` runs after `logrotate` rotates files and before compressing archives. This is the right place to send `USR1` to Nginx.

`sharedscripts` runs the script once for all files matching the pattern if at least one file rotated. Without `sharedscripts`, the script may run multiple times—once for the access log and once for the error log. One reopen suffices for all log files of the same Nginx instance.

If `postrotate` fails, `logrotate` may report an error and affect subsequent actions in the stanza. Check `logrotate` exit status and logs; never ignore signal failures.

### 4.7. Avoiding Overly Broad Patterns

Do not use patterns like `/var/log/nginx/*` if the directory holds archives, compressed files, or non-active logs. Overly broad wildcards can make `logrotate` re-process already rotated files.

Prefer explicit patterns:

```text
/var/log/nginx/*.log {
    ...
}
```

If archives reside in the same directory with suffixes like `.log.1`, `.log-20261206`, or `.gz`, verify the actual pattern and use `olddir` or explicit filenames to prevent accidental matches.

## 5. Choosing Interval, Size, and Retention

### 5.1. Time-Based Rotation

Common intervals:

- `daily`: every day.
- `weekly`: every week.
- `monthly`: every month.
- `yearly`: every year.

`logrotate` tracks the last rotation timestamp in a state file to decide when the next cycle is due. Setting `daily` does not guarantee rotation happens at midnight; it depends on when the timer/cron runs and file conditions.

### 5.2. Size-Based Rotation

Common directives:

| Directive | Meaning |
| --- | --- |
| `size 100M` | Rotate when file exceeds threshold; size replaces time criteria |
| `minsize 100M` | Rotate only when both time interval has elapsed and size threshold is met |
| `maxsize 100M` | Can rotate when size threshold is exceeded even before time interval elapses |

Evaluation order and precedence affect results. `size` overrides time-based criteria; `minsize` and `maxsize` combine with intervals. Check the man page for your installed `logrotate` version.

Example rotating daily only once the file reaches at least 100 MB:

```text
/var/log/nginx/*.log {
    daily
    minsize 100M
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    create 0640 nginx adm
    sharedscripts
    postrotate
        if [ -s /run/nginx.pid ]; then
            kill -USR1 "$(cat /run/nginx.pid)"
        fi
    endscript
}
```

If a log grows by 2 GB in a few hours, `daily + minsize` may not rotate soon enough. For spiky traffic, consider `maxsize` and a sufficiently frequent `logrotate` schedule.

### 5.3. Count-Based Retention

`rotate 14` retains 14 archives per rotation cycle. If rotating once daily every day, that equals roughly 14 days.

With `size`, a single day could trigger multiple rotations when `logrotate` runs frequently. Then 14 copies might cover only a few hours. Count-based retention does not equal fixed time-based retention.

### 5.4. Time-Based Retention

`maxage` limits the age of old archives, though `logrotate` checks/removes old files while processing a log currently being rotated; it is not an independent daemon sweeping all archives daily regardless of whether active files rotated.

For strict day-based retention, combine rotation schedule, `dateext`, storage lifecycle, or collector retention policies. Ensure policies align with legal and investigative requirements.

### 5.5. dateext and Archive Naming

`dateext` appends a date suffix instead of sequence numbers. Example:

```text
access.log
access.log-20261206
access.log-20261205.gz
access.log-20261204.gz
```

Archive names become easy to read and date-locate. If a file needs multiple rotations in the same day, the default date format may collide; check `dateformat` or choose an appropriate naming scheme.

## 6. Rename/Create vs. copytruncate

### 6.1. Rename/Create + Reopen Is the Right Choice for Nginx

Workflow:

1. Rename active file.
2. Create new file with proper permissions.
3. Send `USR1` to Nginx master.
4. Confirm Nginx opened the new file.
5. Compress or archive the old one.

Advantages:

- Nginx knows to reopen its files.
- No need to copy a huge file before continuing writes.
- Old archive is cleanly separated from the new file.
- Avoids the copy/truncate race window that can drop logs.
- Archive can be processed as soon as the process closes the old descriptor.

### 6.2. How Does copytruncate Work?

`copytruncate` copies the current file's contents to an archive, then truncates the original file to 0 bytes. The process keeps writing to the same inode and needs no reopen.

Example:

```text
/var/log/legacy-app/app.log {
    daily
    rotate 7
    missingok
    notifempty
    compress
    copytruncate
}
```

This helps applications that cannot reopen log files or accept signals. However, a small window exists between copying and truncating. Data written in that window can be lost from both the copy and the truncated file.

### 6.3. Avoid copytruncate for Nginx

Nginx supports reopening via `USR1`, so there is no reason to accept `copytruncate`'s log-loss window. Use rename/create/reopen for Nginx unless a verified deployment constraint dictates otherwise.

### 6.4. Do Not Assume copytruncate Uses create

With `copytruncate`, the original file stays in place and is truncated after copying. The `create` option has no effect in this mode because the active file is never replaced by a new file.

## 7. Compressing Logs and Handling Archives

### 7.1. compress

`compress` enables compression of rotated archives. By default `logrotate` uses gzip:

```text
compress
```

Archives typically get a `.gz` suffix. Use `zcat`, `zgrep`, or `zless` to read them without manual decompression.

### 7.2. delaycompress

`delaycompress` defers compressing the newest archive until the next cycle. Use alongside `compress`:

```text
compress
delaycompress
```

Nginx normally closes the old file after a successful reopen. Still, delaying compression adds safety if another process or pipeline has not closed the old file immediately.

### 7.3. Inspecting Archives

Examples:

```bash
ls -lh /var/log/nginx/
zcat /var/log/nginx/access.log-20261205.gz | tail -n 20
zgrep -n ' 502 ' /var/log/nginx/*.gz
```

Only run commands with accurate archive patterns. Never decompress massive logs onto a filesystem already low on space.

### 7.4. Long-Term Storage

If logs must be kept longer than local host retention, ship archives to centralized storage or object storage per policy. Verify:

- Authenticated and encrypted file transfer.
- Read and delete permissions on archives.
- Integrity/checksums if required.
- Retention/lifecycle rules on target storage.
- Queryability during investigations.
- Backups and recovery capability.

Do not delete local archives before confirming the centralized copy arrived and is readable per procedure.

## 8. Estimating Log Storage

### 8.1. Estimation Formula

An initial estimate:

```text
daily raw log bytes
≈ requests_per_second
  × average_log_bytes_per_request
  × 86,400
```

Example:

- 100 requests/second.
- Average 500 bytes of access log per request.
- 86,400 seconds per day.

```text
100 × 500 × 86,400
= 4,320,000,000 bytes
≈ 4.32 GB/day
```

This estimates access logs only. Error logs, application logs, traffic bursts, long requests, and verbose formats increase disk usage further.

### 8.2. Estimating Retention After Compression

Assuming gzip retains 30% of raw size (ratio must be measured on real data) over 14 days:

```text
4.32 GB/day × 0.30 × 14 days
≈ 18.14 GB
```

Add the active file, error logs, other logs, filesystem overhead, and headroom. Never size disks solely on averages; traffic bursts and format changes can inflate sizes significantly.

### 8.3. Measuring Real Growth Rate

Measure file sizes over time:

```bash
stat /var/log/nginx/access.log
du -sh /var/log/nginx
df -h /var/log/nginx
```

Given two measurements separated by an interval:

```text
growth rate
≈ (size_after - size_before) / elapsed_seconds
```

Use actual peak-hour growth rates to forecast when files or filesystems hit thresholds.

### 8.4. Monitoring Inodes

A filesystem can have free byte capacity yet run out of inodes if too many small files are created:

```bash
df -i /var/log/nginx
```

Rotation creates new archives, so overly long retention or overly frequent rotation can increase file counts. Monitor both space and inodes.

### 8.5. df and du Can Disagree

- `df` reports allocated filesystem space.
- `du` sums sizes of files still linked in the directory tree.

If `df` is significantly higher than `du`, check for deleted files still held open by processes:

```bash
sudo lsof +L1
```

Nginx keeps writing to the old inode if an archive is deleted before workers reopen/close descriptors. Fix rotation and reopen workflows rather than deleting more files as a temporary workaround.

## 9. Access Permissions and Safety During Rotation

### 9.1. Directory and File Permissions

`logrotate` needs permission to rename and create files inside the log directory. Nginx master/workers need permission to open and write logs per the system's process model. Operations teams or log collectors need appropriate read permissions.

Check:

```bash
namei -l /var/log/nginx/access.log
stat /var/log/nginx/access.log
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
```

Never use `chmod 777`. Choose owner/group/mode matching the master, worker, and collector users.

### 9.2. Protect the Log Directory

Never place logs in a web root. Access logs can contain IPs, URIs, usernames, and request details. Error logs can contain internal paths, upstream addresses, and diagnostic details.

Grant read permissions only to required operations groups. Protect archives, backups, and log collectors as sensitive data.

### 9.3. Verify After Every New File Creation

After rotation, confirm:

- The new file exists.
- Owner/group/mode are correct.
- Nginx writes to the new file.
- Collectors can read the file if required.
- Old archive stops growing.
- Compression finished and archives are readable.

### 9.4. Do Not Manually Edit or Delete Active Files

Avoid:

- Removing an open `access.log` with `rm`.
- Truncating production logs without a procedure.
- Moving files manually outside `logrotate` and forgetting `USR1`.
- Running multiple rotation schedulers on the same file.
- Using wildcards that match rotated archives.

If emergency manual intervention is necessary, identify exact PID, inode, file descriptor, and reopen steps before acting.

## 10. Managing Logs in Containers

### 10.1. Distinguishing Log Files from stdout/stderr

Nginx in containers is usually configured to send access logs to `stdout` and error logs to `stderr`:

```nginx
access_log /dev/stdout;
error_log  /dev/stderr warn;
```

Container runtimes or orchestrators capture these streams and manage logs via drivers/agents. In this model, rotation belongs to Docker/container runtime, Kubernetes node logging, or centralized collectors.

Do not run `logrotate` inside a container to rotate `stdout`/`stderr` like ordinary files. Configure rotation at the runtime/host layer per platform support.

### 10.2. Avoiding Double Rotation

If Nginx writes to a dedicated file managed by host `logrotate`, do not simultaneously configure runtime rotation on the same file. Two mechanisms can rename, truncate, or compress the file unpredictably.

Assign a single owner for rotating each log stream. Document who owns retention and disk limits.

### 10.3. Container Filesystem and Ephemeral Storage

If logs write into the container's writable layer, data can be lost when the container is replaced and can fill node disks. Prefer `stdout`/`stderr` or dedicated volumes/log agents. Monitor ephemeral storage limits and node disk space.

## 11. Testing logrotate

### 11.1. Testing Configuration Without Modifying Files

Use debug mode:

```bash
sudo logrotate -d /etc/logrotate.d/nginx
```

`-d` shows how `logrotate` evaluates configuration without actually rotating files. Inspect patterns, conditions, permissions, and scripts before running live.

Verbose mode prints details:

```bash
sudo logrotate -v /etc/logrotate.d/nginx
```

Standard verbose mode still performs rotation if conditions are met. Do not treat it as a dry run; use `-d` to preview.

### 11.2. Force Rotation in a Test Environment

In an isolated lab, you can run:

```bash
logrotate -vf -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
```

- `-f`: force rotation even if not due.
- `-v`: print verbose steps.
- `-s`: use a dedicated state file for the lab.

Never run `-f` against production configs just to "see what happens." It will immediately rotate active production logs.

### 11.3. Checking the State File

`logrotate` records last rotation dates in a state file. Depending on distribution, the default path may be `/var/lib/logrotate.status` or `/var/lib/logrotate/status`, or a path specified with `-s`. Do not delete the state file to force rotation without understanding the consequences; doing so can make `logrotate` treat all logs as never rotated.

### 11.4. Checking postrotate

If archives are created yet Nginx keeps writing to the old archive, check:

1. Whether `postrotate` executed.
2. Whether the PID file points to the right master process.
3. Whether the script has permission to send signals.
4. Whether the master received `USR1`.
5. Whether the new log file has proper permissions.
6. Whether Nginx's error log recorded errors opening the new file.

## 12. Lab: Rotating Logs for a Standalone Nginx Instance

This lab runs Nginx on loopback with PID and log files in a dedicated directory. `logrotate` uses a dedicated state file to test rename/create/reopen without touching production logs.

### 12.1. Create Lab Directory

```bash
mkdir -p /tmp/nginx-logrotate-lab/logs
```

Run the lab as the current user so files in `/tmp` have matching permissions. No privileged ports need to be bound.

### 12.2. Create Nginx Configuration

Create `/tmp/nginx-logrotate-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-logrotate-lab/nginx.pid;
error_log /tmp/nginx-logrotate-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    access_log /tmp/nginx-logrotate-lab/logs/access.log combined;

    server {
        listen 127.0.0.1:18091;
        server_name localhost;

        location / {
            return 200 "log rotation lab\n";
        }

        location = /not-found {
            return 404;
        }
    }
}
```

This is a standalone `main`-level instance. If the `nginx` binary is not on `PATH`, use the full path to the installed binary. If the lab directory belongs to another user, fix permissions before starting.

### 12.3. Validate and Start Nginx

```bash
nginx -t -c /tmp/nginx-logrotate-lab/nginx.conf
nginx -c /tmp/nginx-logrotate-lab/nginx.conf
```

Expect Nginx to confirm the config is valid. If another Nginx instance is running, the lab PID file must remain independent as shown.

### 12.4. Generate Traffic to Produce Logs

Send some requests:

```bash
curl -i http://127.0.0.1:18091/
curl -i http://127.0.0.1:18091/not-found
```

Inspect log files:

```bash
ls -lh /tmp/nginx-logrotate-lab/logs
tail -n 10 /tmp/nginx-logrotate-lab/logs/access.log
tail -n 10 /tmp/nginx-logrotate-lab/logs/error.log
```

Requests to `/` return 200; `/not-found` returns 404. The lab goal is generating logs to observe inodes and rotation.

### 12.5. Create logrotate Configuration

Create `/tmp/nginx-logrotate-lab/logrotate.conf`:

```text
/tmp/nginx-logrotate-lab/logs/*.log {
    daily
    rotate 3
    missingok
    notifempty
    compress
    delaycompress
    create 0640
    sharedscripts
    postrotate
        if [ -s /tmp/nginx-logrotate-lab/nginx.pid ]; then
            kill -USR1 "$(cat /tmp/nginx-logrotate-lab/nginx.pid)"
        fi
    endscript
}
```

New files inherit the original file's owner/group if `create` does not explicitly specify owner/group. Run `logrotate` under the same user that owns the lab logs. If different permissions are used, supply appropriate owner/group. The lab omits `dateext` so forced rotations can run multiple times on the same day without date-suffix collisions.

### 12.6. Run a Dry Run

```bash
logrotate -d -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
```

Read output to verify file patterns, rotation criteria, and `postrotate`. Dry run does not alter log files.

### 12.7. Force Rotation in the Lab

```bash
logrotate -vf -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
```

Only force inside the lab directory. Afterward, inspect the new file and archive:

```bash
ls -lh /tmp/nginx-logrotate-lab/logs
stat /tmp/nginx-logrotate-lab/logs/access.log
```

### 12.8. Send Requests After Rotation

Send a new request:

```bash
curl -i http://127.0.0.1:18091/after-rotation
tail -n 10 /tmp/nginx-logrotate-lab/logs/access.log
```

The new request must appear in the active `access.log`. The old archive must stop growing. If new requests still land in the archive, check `postrotate`, PID file, and signal delivery.

To observe `delaycompress`, force a second rotation in the lab:

```bash
logrotate -vf -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
ls -lh /tmp/nginx-logrotate-lab/logs
```

The archive from the previous cycle will be compressed; the newest archive remains uncompressed until the next cycle.

### 12.9. Observe Disk Usage and Archives

```bash
du -sh /tmp/nginx-logrotate-lab/logs
df -h /tmp/nginx-logrotate-lab
df -i /tmp/nginx-logrotate-lab
```

Once archives are compressed, try reading:

```bash
zcat /tmp/nginx-logrotate-lab/logs/access.log.*.gz
```

After the first rotation with `delaycompress`, the latest archive may not yet be compressed. This is expected behavior.

### 12.10. Stop the Lab Nginx

```bash
nginx -s quit -c /tmp/nginx-logrotate-lab/nginx.conf
```

Wait for Nginx to shut down gracefully. Delete the lab directory only after confirming the PID/process has exited and confirming it contains test data.

## 13. Practice Exercises

### Exercise A — Why Must USR1 Be Sent?

`logrotate` renamed `access.log` to `access.log.1` and created a new file. Yet subsequent requests keep appearing in `access.log.1`.

**Answer:** Nginx still holds a file descriptor to the old inode. Send `USR1` to the master process so Nginx reopens log files and switches to the new `access.log` inode.

### Exercise B — Choosing Rotation Method

Nginx supports reopening via signal. Should rename/create or `copytruncate` be used?

**Answer:** Rename/create followed by `USR1`. `copytruncate` has a copy-truncate window that can lose logs and is intended for processes that cannot reopen.

### Exercise C — Explaining rotate 14

Configuration specifies `daily` and `rotate 14`.

**Answer:** Retains 14 archives per rotation cycle. If rotated once daily, that equals roughly 14 days; if rotated by size multiple times per day, coverage is shorter.

### Exercise D — Why Is df Higher Than du?

`df -h` reports the filesystem is nearly full, yet `du -sh /var/log/nginx` is much smaller.

**Answer:** There may be unlinked files still held open by processes. Use `lsof +L1` to locate open deleted files/processes and trigger a proper reopen/close.

### Exercise E — Why Use delaycompress?

**Answer:** Delays compressing the newest archive until the next cycle, giving extra time for processes to close old descriptors. Helpful when multiple processes or pipelines read/write logs and do not close files instantaneously.

### Exercise F — New File Has Wrong Mode

After rotation, the new `access.log` has an unsuitable mode.

**Answer:** Check `create mode owner group`, `su`, directory permissions, Nginx master/worker user/group, and reopen behavior on your running Nginx version. Fix to the minimal proper owner/group/mode; never use 777.

### Exercise G — Container Logs to stdout

An Nginx container writes access logs to `/dev/stdout`, while the host runtime already manages rotation.

**Answer:** Let the runtime/host manage rotation of the log stream. Do not run `logrotate` inside the container on the same stream; avoid two mechanisms manipulating one log.

## 14. Operations Checklist for Rotation and Disk Space

- [ ] Identified access/error log paths and processes holding file descriptors.
- [ ] Rotation uses rename/create then sends `USR1` to the right Nginx master.
- [ ] PID file or instance config in `postrotate` is accurate.
- [ ] `postrotate` exit status is checked.
- [ ] `sharedscripts` matches the number of log files in the stanza.
- [ ] New files have proper owner/group/mode for Nginx and collectors.
- [ ] Old archives stop growing after reopen.
- [ ] `copytruncate` is not used for Nginx when reopen is possible.
- [ ] `daily`/`weekly`/`size`/`minsize`/`maxsize` fit log growth rate.
- [ ] `rotate` is understood as archive count, not automatically calendar days.
- [ ] `compress` and `delaycompress` align with when processes close files.
- [ ] Patterns do not match already rotated archives or out-of-scope files.
- [ ] `logrotate` state file and scheduler are verified.
- [ ] Dry-run tested with `logrotate -d` before deploying.
- [ ] Force rotation used only in labs or after impact assessment.
- [ ] Storage forecast is based on real growth rate and retention.
- [ ] Both `df -h` and `df -i` are monitored.
- [ ] Unlinked-but-open files checked with `lsof +L1` when `df`/`du` diverge.
- [ ] No manual deleting/truncating of open logs without a proper procedure.
- [ ] Log archives, backups, and collectors have matching retention and access control.
- [ ] Container stdout/stderr has only a single layer owning rotation.
- [ ] Alerts configured for near-full disk/inodes, failed rotations, or stopped log writes.
- [ ] Verified new files receive requests after each rotation.

## 15. References

- [NGINX Controlling nginx](https://nginx.org/en/docs/control.html) — `USR1` signal, how master/workers reopen log files, and rotating log files workflow.
- [logrotate(8) — Linux manual page](https://man7.org/linux/man-pages/man8/logrotate.8.html) — time/size-based rotation, state files, force/debug modes, and archive options.
- [logrotate.conf(5) — Linux manual page](https://man7.org/linux/man-pages/man5/logrotate.conf.5.html) — `create`, `copytruncate`, `compress`, `delaycompress`, `postrotate`, `sharedscripts`, and permissions.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — access logs, buffering, and logging options.

---

### Key Takeaways

Nginx keeps writing to the old inode after `logrotate` renames a file because the process still holds its file descriptor. The proper workflow is renaming the old log, creating a new file with the right permissions, and sending `USR1` to the master so Nginx reopens. Only compress or process the archive after confirming old descriptors are closed.

Use `logrotate` to manage intervals, archive counts, compression, and retention. `copytruncate` can lose logs during the copy/truncate window and is not preferred for Nginx. Monitor both byte capacity and inodes, check for deleted-but-open files, and let the runtime manage rotation when Nginx logs to `stdout`/`stderr` in containers.
