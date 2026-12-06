# Collecting a Minimal Diagnostic Bundle Without Exposing Sensitive Configuration

Within the **Observing Operational State, Logs, and Traces** chapter, diagnosing a container often requires combining multiple sources: lifecycle state, health checks, logs, Docker events, current resource usage, images, and runtime versions. However, inspection commands can expose environment variables, command arguments, mount paths, headers, tokens, or customer data. A useful diagnostic bundle must provide enough context to reproduce the timeline and narrow down the root cause while strictly limiting what is collected and shared.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on assembling a minimal diagnostic bundle, choosing the right Docker commands, bounding log windows and line counts, allowlist-filtering `inspect` fields, redacting sensitive data, and transferring evidence securely.

After completing this lesson, you will be able to:

- Define incident scope and the required collection time window.
- Select useful state, health, image, resource, and event details.
- Collect logs with appropriate time and line limits.
- Avoid exporting full container configurations or environment variables.
- Use `docker inspect` with Go templates to extract only required fields.
- Identify sensitive data across logs, metadata, commands, and paths.
- Redact data before sharing while preserving correlation capability.
- Create diagnostic bundles with restricted permissions, retention limits, and a contents manifest.

## 1. Purpose of a Minimal Diagnostic Bundle

When a container fails, support engineers generally need to answer several core questions:

1. Which service/container had the issue and when?
2. Is the container running, exited, restarting, or unhealthy?
3. Which image and runtime versions are running?
4. Did any lifecycle events occur immediately before the failure?
5. Did CPU, memory, or process counts hit their limits?
6. Do logs show error messages tied to the failing operation?
7. Were any configuration changes or deployments made near the incident time?

Not every question requires dumping the entire host. A diagnostic bundle should start with the smallest viable scope: one service, one or a few relevant containers, a bounded time window, and a clear symptom.

A minimal bundle typically includes:

| Category | Data to Collect | Purpose |
|---|---|---|
| Context | UTC timestamp, service, environment, symptom | Anchors evidence to the exact incident |
| Versions | OS/kernel, Docker Engine, Compose, image digest | Identifies environment differences |
| Lifecycle | State, exit code, start/finish times, restart count | Shows what the container did |
| Health | `healthy`/`unhealthy`, failing streak | Flags failed health checks |
| Logs | Time/line-bounded log excerpt, reviewed | Surfaces application errors |
| Resources | CPU, memory, PIDs, and configured limits | Reveals resource exhaustion clues |
| Events | Relevant `create`/`start`/`kill`/`die`/`OOM`/`restart` events | Reconstructs operational sequence |
| Recent changes | Release, config change, image update, operator actions | Identifies triggers |

Add additional data categories only when testing a specific hypothesis. For example, check DNS, networks, or endpoints for connectivity failures; check mount permissions and UID/GID for file read errors.

## 2. Scoping Before Running Commands

Before collecting data, record:

- Affected service or workload name.
- Environment: local, test, staging, or production.
- Incident start time and latest observed error time, with time zones.
- Observed symptom, e.g., HTTP 503, restart loop, OOM, or timeout.
- Blast radius: one replica, one node, or multiple services.
- Recent changes: deployments, image updates, secret rotations, or resource/network/storage edits.

Standardize on UTC to align timestamps across logs, events, CI, and monitoring:

~~~bash
date -u
~~~

If an incident reporter provides local time, record the time zone explicitly and convert to UTC during correlation. Never guess timestamps solely from application logs if the application's time zone is unknown.

### Choosing a Deliberate Time Window

Examples:

- Last 15 minutes for an active or just-occurred error.
- 1 hour if the issue happens intermittently.
- A window spanning just before and after a deployment for comparison.

Never pull days of logs by default. Broad windows inflate bundle size, obscure the signal, and increase the risk of capturing unrelated personal data or secrets.

## 3. Checking Container Status with the Docker CLI

List running containers:

~~~bash
docker ps
~~~

Include stopped containers:

~~~bash
docker ps -a
~~~

With Compose, list services in the project:

~~~bash
docker compose ps --all
~~~

These commands quickly identify containers and overall status. However, output may reveal container names, image references, port mappings, and truncated commands. Before sharing, check whether internal registry names, service names, ports, or commands are considered sensitive.

For the bundle, record only needed fields: service alias, short container ID, status, start/finish times, and restart count. Do not include the host's entire container inventory when only one service is affected.

## 4. Collecting Detailed State via Allowlisted `docker inspect`

`docker inspect` returns extensive configuration, including:

- Environment variables.
- Commands and arguments.
- Labels.
- Mount sources and host paths.
- Network settings and IP addresses.
- Health check commands and output.
- Other runtime details.

Several of these fields can hold secrets or internal infrastructure details. Never include full `docker inspect` JSON in a default diagnostic bundle.

Instead, use Go templates to pick specific fields:

~~~bash
docker inspect --format 'id={{.Id}} name={{.Name}} image={{.Config.Image}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}}' CONTAINER
~~~

This extracts only the specified identity and lifecycle fields. The image reference may expose internal registry or repository names; replace it with an alias before sharing externally if needed.

Check health status without printing health check output:

~~~bash
docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' CONTAINER
~~~

If failing streak is needed:

~~~bash
docker inspect --format 'failing_streak={{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' CONTAINER
~~~

Do not include `State.Health.Log[].Output` by default. Health check output can inadvertently capture URLs, usernames, passwords, or response payloads.

### The Allowlist Principle

Before adding any field to an inspect query, ask:

- Which diagnostic question does this field answer?
- Could it contain tokens, passwords, customer data, or host paths?
- Can it be replaced by a generic value or alias?
- Does the recipient truly need the raw value?

If there is no clear justification, omit the field from shared bundles.

## 5. Identifying Image and Version Details

Image metadata is critical context. Capture:

- Running image reference.
- Image ID.
- Digest if available.
- Related tag/release or commit.
- Image OS and architecture when investigating compatibility issues.

Retrieve image fields attached to a container:

~~~bash
docker inspect --format 'image_id={{.Image}} image_ref={{.Config.Image}}' CONTAINER
~~~

Inspect image metadata:

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' IMAGE
~~~

To verify published contents, check the digest from a release manifest or registry:

~~~bash
docker buildx imagetools inspect IMAGE_REFERENCE
~~~

Digests and image IDs verify artifacts across environments. Never rely solely on mutable tags, since tags can be overwritten.

Do not dump all image labels or build history unnecessarily. Pipeline labels may include internal URLs, commit metadata, or sensitive details; build history can expose build arguments or shell commands executed during image creation.

## 6. Collecting Docker and Host Environment Versions

Version details help catch bugs specific to a kernel, Docker Engine, Compose version, or CPU architecture.

~~~bash
uname -srmo
docker version --format 'client={{.Client.Version}} server={{.Server.Version}}'
docker compose version --short
~~~

You can include OS type and architecture from Docker:

~~~bash
docker info --format 'server={{.ServerVersion}} os={{.OSType}} arch={{.Architecture}} cgroup={{.CgroupVersion}} driver={{.Driver}}'
~~~

Do not attach full `docker info` output by default. Unfiltered output reveals registries, proxies, networks, runtimes, plugins, and host configuration irrelevant to the incident.

Collect additional kernel, cgroup, or runtime details only when a diagnostic hypothesis calls for them—for example, cgroup v1/v2 for memory limit issues, or network driver details for connectivity failures.

## 7. Collecting Logs with Time and Line Limits

Logs are often the strongest evidence of application errors, yet also the most common source of data leaks. Logs may contain:

- Authorization headers, cookies, and session tokens.
- Passwords or connection strings.
- Email addresses, phone numbers, addresses, and customer data.
- Request/response bodies.
- SQL queries and bind parameters.
- URLs with query strings holding credentials.
- Stack traces revealing internal paths, usernames, or tenant identifiers.

Collect a bounded log snippet:

~~~bash
docker logs --since 15m --tail 200 --timestamps CONTAINER
~~~

With Compose:

~~~bash
docker compose logs --since 15m --tail 200 --timestamps SERVICE
~~~

Select enough lines to show the error plus brief surrounding context. Never use `--tail all` by default.

### Logs from Stopped Containers

`docker logs` can still retrieve logs from stopped containers if supported by the logging driver and retention settings. If no output is returned, record that limitation rather than assuming the application emitted no logs.

### Do Not Share Raw Logs Immediately

Save raw logs into a restricted temporary location, review them, and produce a redacted copy before sharing. Logs can capture secrets even when the application tries to avoid logging credentials.

If logs ship to a centralized logging platform, verify that platform's retention, ACLs, access permissions, and data-handling policies.

## 8. Collecting Docker Events to Reconstruct the Sequence

Docker events record actions such as `create`, `start`, `die`, `kill`, `destroy`, `health_status`, and related container/image/network/volume changes.

Fetch events from the past 15 minutes for one container:

~~~bash
docker events \
  --since 15m \
  --filter type=container \
  --filter container=CONTAINER \
  --format '{{.Time}} {{.Type}} {{.Action}}'
~~~

This outputs only timestamp, object type, and action. If actor attributes are needed, extract only specific attributes after assessing data exposure risk.

Events help answer:

- When was the container started or stopped?
- Did `kill` or `die` occur before a restart?
- When did health status change?
- Was the container recreated around deployment time?

Docker events are not a durable long-term audit log. Event history can vanish after a daemon restart or fall out of the daemon's retention window. For long-term investigations, rely on a centralized event/audit system.

## 9. Capturing a Resource Snapshot

`docker stats` provides a snapshot of container CPU, memory, network I/O, block I/O, and process count:

~~~bash
docker stats --no-stream \
  --format 'name={{.Name}} cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' \
  CONTAINER
~~~

Include only fields relevant to the hypothesis. Add network or block I/O columns only if investigating network or disk issues.

A single snapshot does not prove resource usage at the moment of a past failure. For brief spikes, consult time-series metrics from your monitoring system to inspect trends before and after the event.

### Distinguishing Usage from Limits

Memory usage must be evaluated against the container or cgroup limit. CPU percentage must also be interpreted relative to allocated CPU and calculation rules.

On cgroup v2, selected files may help:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Exact paths depend on cgroup namespaces and how the runtime mounts cgroupfs. On cgroup v1 or different mounts, filenames and paths differ.

Never attach the entirety of `/sys/fs/cgroup` when only a few counters are needed. Collect only controllers relevant to the hypothesis.

## 10. Checking OOM Indicators

When a container is killed due to memory exhaustion, distinguish between:

- Kernel OOM killer terminating a process.
- Container hitting its cgroup memory limit.
- Application exiting after an allocation failure.
- Container stopped by an operator or external system.

Signals to cross-check:

- Container exit code and finish timestamp.
- `OOMKilled` flag in container state.
- `oom` event if recorded by the daemon.
- Memory usage vs. memory limit.
- Kernel logs or host metrics if accessible.

Retrieve the `OOMKilled` flag:

~~~bash
docker inspect --format 'oom_killed={{.State.OOMKilled}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' CONTAINER
~~~

Never diagnose OOM solely from exit code `137`. `SIGKILL` can also stem from a forced stop or another actor. Cross-check `OOMKilled`, events, kernel logs, and timestamps.

## 11. Checking Network or Storage Only When Hypothesized

Do not collect networking and mount configs indiscriminately for every incident. Include them only when symptoms point there.

### If Networking Is Suspected

Record:

- Affected services/containers.
- Relevant network aliases or network names.
- Target port and protocol.
- Error timestamp and failure type: DNS failure, timeout, or connection refused.
- Sanitized connectivity test results.

Avoid dumping all of `NetworkSettings`, which exposes IPs, gateways, endpoints, and internal metadata. If exact IPs are unnecessary, replace them with consistent placeholders.

### If Storage Is Suspected

Record:

- Mount type: named volume, bind mount, or `tmpfs`.
- Container destination path.
- Read-only / read-write mode.
- Relevant UID/GID and permissions.
- Available capacity or filesystem errors.

Never share full host source paths if they reveal usernames, internal directory layouts, or sensitive data locations. Replace them with aliases such as `[HOST_DATA_PATH_1]`.

## 12. Commands Never to Paste Raw into Shared Bundles

The following commands are useful for local investigation, yet their raw output typically exposes too much data:

| Command / Output | Risk |
|---|---|
| `docker inspect CONTAINER` | Environment, commands, labels, mounts, network, and health outputs |
| `docker compose config` | Resolved variable values, secrets, or passwords in config |
| `docker exec CONTAINER env` | All environment variables |
| `cat /proc/PID/environ` | Process environment variables |
| `docker logs --tail all` | Request payloads, tokens, PII, and unrelated logs |
| Unfiltered `docker info` | Host config, registries, proxies, and runtime details |
| `docker history --no-trunc IMAGE` | Build commands/args or secrets accidentally baked into layers |
| Full `docker inspect` network/mounts | IPs, host paths, volume names, and topology |
| Core dumps or memory dumps | Credentials, keys, and user data in memory |

This does not mean you can never run them locally. Keep raw outputs inside an access-controlled environment, extract only relevant fields, and review thoroughly before sharing.

## 13. Identifying Sensitive Data to Redact

Before sharing a diagnostic bundle, scan for and handle:

| Data Category | Examples to Mask or Replace |
|---|---|
| Secrets | Passwords, API keys, tokens, private keys |
| Authentication | Authorization headers, cookies, session IDs |
| Connection strings | DSNs with credentials, secret query parameters |
| PII | Emails, phone numbers, names, addresses, customer IDs |
| Business data | Request/response bodies, SQL parameters |
| Internal infrastructure | Hostnames, private IPs, registry paths, buckets, project names |
| Filesystem | Home directories, mount sources, paths containing usernames |
| Commands | Arguments carrying passwords, tokens, or signed URLs |

Prefer omitting unnecessary data altogether. When correlation is needed, substitute consistent placeholders:

~~~text
Authorization: Bearer [REDACTED_TOKEN_1]
DB_HOST=[INTERNAL_DB_HOST_1]
customer_id=[CUSTOMER_ID_1]
request_id=req-91ab
~~~

Do not replace every distinct value with the exact same placeholder if doing so breaks correlation across log lines for the same request. Use consistent aliases within a single bundle, without creating reversible pseudonyms back to raw data.

## 14. Redaction Must Preserve Diagnostic Signal

Effective redaction removes sensitive values while keeping the structure needed to diagnose the error.

Original log excerpt:

~~~text
2026-12-01T09:12:31Z request failed tenant=acme-corp
url=https://internal.example/api?token=secret-value
authorization=Bearer eyJhbGciOi...
error=connect ETIMEDOUT 10.20.3.15:5432
request_id=req-91ab
~~~

Sanitized version for sharing:

~~~text
2026-12-01T09:12:31Z request failed tenant=[TENANT_1]
url=https://[INTERNAL_SERVICE_1]/api?token=[REDACTED_TOKEN_1]
authorization=Bearer [REDACTED_TOKEN_2]
error=connect ETIMEDOUT [INTERNAL_IP_1]:5432
request_id=req-91ab
~~~

The sanitized version preserves:

- Failure timestamp.
- Error type and failing operation.
- Service port.
- Request ID for correlation within the incident.
- Relationships across log lines.

If request IDs themselves link to personal data or customer records, apply internal policies before sharing externally.

### Why a Single Simple Regex Replacement Is Not Enough

Secrets appear in many encodings: URL encoding, base64, JSON escapes, mixed-case headers, or embedded inside connection strings. A single regex easily misses variations.

Combine multiple layers of redaction:

1. Application convention never to log secrets.
2. Field-name filters for sensitive keys.
3. Manual review of extracted log excerpts.
4. Reviewing metadata files and filenames before packaging.
5. Reviewing the final bundle from the recipient's perspective.

If you suspect a real secret was exposed, do not merely scrub it from the diagnostic bundle—rotate or revoke that credential per incident response policy.

## 15. Creating a Restricted-Access Diagnostic Directory

On Linux, create an owner-only directory:

~~~bash
umask 077
OUT="diagnostics-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$OUT"
chmod 700 "$OUT"
~~~

Create metadata files with restricted permissions:

~~~bash
touch "$OUT/metadata.txt"
chmod 600 "$OUT/metadata.txt"
~~~

On Windows, configure ACLs granting read access only to authorized operators and support personnel. Never stage temporary bundles in public shares or cloud-synced folders with broad permissions unless approved.

Keep raw logs separate from sanitized copies. Do not overwrite raw logs with redacted copies if internal evidence must be preserved; enforce strict permissions and retention on both.

## 16. Bash Example for Collecting Minimal Metadata

The script below illustrates collecting allowlisted fields for a Compose service. It avoids exporting environment variables, labels, command arguments, mount paths, or full inspect JSON. Raw logs are saved separately in a restricted directory and must be reviewed and redacted before sharing.

~~~bash
#!/usr/bin/env bash
set -eu

if [ "$#" -lt 1 ]; then
  printf 'Usage: collect.sh SERVICE [OUTPUT_DIR]\n' >&2
  exit 2
fi

SERVICE="$1"
if [ "$#" -ge 2 ]; then
  OUT="$2"
else
  OUT="diagnostics-$(date -u +%Y%m%dT%H%M%SZ)"
fi

umask 077
mkdir -p "$OUT"
chmod 700 "$OUT"

CID="$(docker compose ps -q "$SERVICE" | head -n 1)"
if [ -z "$CID" ]; then
  printf 'No container found for service: %s\n' "$SERVICE" >&2
  exit 1
fi

{
  printf 'collected_at_utc='
  date -u +%Y-%m-%dT%H:%M:%SZ
  printf 'service=%s\n' "$SERVICE"
  uname -srmo
  docker version --format 'client={{.Client.Version}} server={{.Server.Version}}'
  docker compose version --short
  docker inspect --format 'id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}}' "$CID"
  docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' "$CID"
  docker stats --no-stream --format 'cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' "$CID" || true
  docker events --since 15m --filter "container=$CID" --format '{{.Time}} {{.Type}} {{.Action}}' || true
} > "$OUT/metadata.txt" 2>&1

chmod 600 "$OUT/metadata.txt"

docker compose logs --since 15m --tail 200 --timestamps "$SERVICE" \
  > "$OUT/logs.raw.txt" 2>&1 || true
chmod 600 "$OUT/logs.raw.txt"

printf 'Created restricted diagnostic directory: %s\n' "$OUT"
printf 'Review and redact logs.raw.txt before sharing.\n'
~~~

This script assumes Bash, Docker CLI, the Compose plugin, and daemon permissions. If a service has multiple replicas, `ps -q` returns multiple IDs and this script picks the first one. When an incident spans multiple replicas, iterate intentionally over each affected container and record its ID.

Metadata still requires review: image references, service names, or timestamps may be internal details. Never share the directory immediately after running the script.

## 17. Collecting with PowerShell on Windows

On Windows, follow the same workflow in PowerShell. The example below collects only selected metadata and stores raw logs separately:

~~~powershell
$Service = "api"
$Out = "diagnostics-" + (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
New-Item -ItemType Directory -Path $Out | Out-Null

$Ids = docker compose ps -q $Service
$Id = $Ids | Select-Object -First 1
if ($null -eq $Id -or [string]::IsNullOrWhiteSpace($Id)) {
    throw "No container found for service: $Service"
}
$Id = $Id.Trim()

$Metadata = @()
$Metadata += "collected_at_utc=" + (Get-Date).ToUniversalTime().ToString("o")
$Metadata += "service=$Service"
$Metadata += (docker version --format 'client={{.Client.Version}} server={{.Server.Version}}')
$Metadata += (docker compose version --short)
$Metadata += (docker inspect --format 'id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}}' $Id)
$Metadata += (docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' $Id)
$Metadata += (docker stats --no-stream --format 'cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' $Id)
$Metadata | Set-Content -LiteralPath (Join-Path $Out "metadata.txt") -Encoding UTF8

docker compose logs --since 15m --tail 200 --timestamps $Service |
    Set-Content -LiteralPath (Join-Path $Out "logs.raw.txt") -Encoding UTF8

Write-Output "Review and redact logs.raw.txt before sharing."
~~~

This example does not set directory ACLs. Before using in production, create the directory inside a protected location and apply ACLs allowing read access only for authorized operators. If `docker stats` or `docker compose logs` errors out, capture the error rather than interpreting empty output as an idle container.

## 18. Creating a Manifest for the Diagnostic Bundle

A manifest tells recipients what the bundle contains and its collection scope:

~~~yaml
incident_id: INC-2026-1201-01
collected_at_utc: 2026-12-01T09:30:00Z
environment: staging
service: api
container_ref: [CONTAINER_1]
time_window: 2026-12-01T09:15:00Z to 2026-12-01T09:30:00Z
symptom: HTTP 503 after deployment
files:
  - metadata.txt
  - logs.redacted.txt
  - events.txt
redaction: completed
owner: platform-operations
~~~

Manifests should never contain secrets or customer data. Use an internal incident ID when permitted; if sharing externally, replace with an approved external reference code.

Generate checksums for sanitized files so recipients can verify integrity:

~~~bash
sha256sum metadata.txt logs.redacted.txt events.txt > SHA256SUMS
~~~

Checksums detect tampering or corruption after manifest creation. They do not authenticate who created the bundle; if authenticity is required, sign the artifact using your organization's signing workflow.

## 19. Pre-Sharing Review Checklist

Before sending a diagnostic bundle:

1. Review the file list and drop unnecessary items.
2. Inspect raw logs and create a separate redacted copy.
3. Scan for tokens, passwords, private keys, cookies, and Authorization headers.
4. Scan for URL query strings, DSNs, and connection strings.
5. Check IPs, hostnames, registry paths, mount paths, and customer identifiers.
6. Verify metadata does not accidentally expose commands, labels, or environment variables.
7. Verify timestamps, time zones, service aliases, and incident IDs.
8. Ensure every file serves a clear diagnostic purpose.
9. Set access controls and retention deadlines.
10. Transmit through an organization-approved secure channel.

Never include private keys, active tokens, or passwords in a bundle. If support needs to verify a credential, use a separate secret-management check rather than attaching secrets to logs.

## 20. Protecting Data During Storage and Transfer

Diagnostic bundles can still hold sensitive context even after redaction. Enforce:

- **Least privilege:** only incident responders can read the bundle.
- **Encryption:** encrypt at rest and in transit using approved platforms.
- **Retention:** set explicit deletion deadlines per policy.
- **Audit:** log who created, accessed, and downloaded bundles.
- **Separation:** separate raw evidence from sanitized shares.
- **Integrity:** generate checksums or signatures where required.

Never post raw logs in public chat channels, paste sites, or broadly visible tickets. When escalating to a vendor, share only approved redacted bundles via their secure support portal.

## 21. Common Mistakes

**Sharing full `docker inspect` output.** Output can expose environment variables, labels, commands, mount paths, and network metadata. Select fields via an allowlist.

**Running `docker compose config` and attaching it verbatim.** Compose resolves variables into actual values, including credentials passed via environment or env files.

**Pulling unbounded logs.** Giant logs inflate storage, slow analysis, and capture unrelated sensitive data. Bound with time windows and `--tail`.

**Assuming application logs automatically mask secrets.** Audit loggers, middleware, and third-party libraries; verify redaction explicitly.

**Taking one `docker stats` snapshot and ruling out resource pressure.** The snapshot may have been captured after the spike ended. Cross-check historical metrics and events.

**Diagnosing OOM solely from exit code 137.** `SIGKILL` has several possible causes. Verify `OOMKilled`, events, and kernel evidence.

**Sharing internal hostnames, IPs, and host paths unnecessarily.** These expose topology and infrastructure layouts. Use aliases when sufficient.

**Leaving diagnostic directories world-readable.** Bundles may hold unredacted data. Create directories with restricted permissions from the start.

**Deleting raw logs before creating a verified redacted bundle.** Keep raw evidence in a restricted location if required for incident records; share only the reviewed copy.

## 22. Practice: Building a Diagnostic Bundle for a Container Restart Loop

Suppose service `api` enters a restart loop after a release. The goal is to determine whether the container exited due to an application bug, health check, OOM, or an external stop.

### Step 1: Record Incident Scope

Note the service, environment, UTC timestamp, latest release, and observed symptom.

### Step 2: Identify Affected Containers

~~~bash
docker compose ps --all api
docker compose ps -q api
~~~

If the service has multiple replicas, record each relevant container ID.

### Step 3: Collect Lifecycle State

~~~bash
docker inspect --format 'id={{.Id}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}} oom={{.State.OOMKilled}}' CONTAINER
docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' CONTAINER
~~~

### Step 4: Collect Bounded Logs

~~~bash
docker logs --since 30m --tail 300 --timestamps CONTAINER
~~~

Save raw logs into a restricted directory, then redact before sharing.

### Step 5: Collect Events

~~~bash
docker events --since 30m --filter type=container --filter container=CONTAINER --format '{{.Time}} {{.Action}}'
~~~

### Step 6: Collect a Resource Snapshot

~~~bash
docker stats --no-stream --format 'cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' CONTAINER
~~~

If the container has stopped, `stats` may return no data. Consult historical metrics if available.

### Step 7: Correlate Changes

Record image digest, release version, and deployment timestamp. Add network, mount, or resource config details only if logs/events suggest a related hypothesis.

### Step 8: Review and Share

Produce `logs.redacted.txt`, the manifest, and checksums. Confirm no tokens, passwords, customer data, or sensitive host paths remain before sending.

The expected outcome is a concise bundle allowing recipients to reconstruct the sequence: when the container was created/started, how it exited, whether OOM or health failures occurred, which errors appeared near the failure timestamp, and whether resource snapshots showed anomalies.

## 23. Comprehension Check

Explain or walk through the following scenarios:

1. Why should `docker inspect CONTAINER` never be attached raw to a ticket?
2. Which fields tell you a container restarted without pulling the full environment?
3. Why should UTC timestamps and explicit time windows be recorded?
4. A healthcheck turns `unhealthy`. Why shouldn't you share the entire health log output immediately?
5. Logs contain an Authorization header and a URL query token. How do you preserve error context while masking credentials?
6. Why can `docker compose config` leak secrets?
7. When do you need Docker events instead of looking solely at application logs?
8. Why is a single `docker stats` run insufficient to rule out memory pressure?
9. Is exit code `137` enough to prove OOM? Which fields and evidence must you cross-check?
10. When an incident involves a single service, why avoid collecting full host details?
11. A metadata file contains an image reference pointing to an internal registry. How should you handle it before sending externally?
12. Does a redacted diagnostic bundle still require ACLs, encryption, and retention limits? Explain.

## 24. Key Takeaways

- Start with explicit incident scope, service, symptom, and time window.
- A minimal diagnostic bundle covers context, versions, container state, health, image info, a resource snapshot, events, and reviewed logs.
- Use `docker inspect --format` to select fields; avoid full JSON dumps by default.
- Bound logs with `--since` and `--tail`; keep raw logs separate and redact before sharing.
- Never export environment variables, command arguments, resolved Compose configs, health outputs, or core dumps without clear justification and controls.
- Distinguish OOM, restarts, and health failures using multiple evidence sources rather than a single exit code.
- Redact tokens, passwords, PII, URL query strings, internal hostnames, IPs, and host paths; use consistent placeholders for correlation.
- Create directories and files with restricted permissions, secure transfer channels, and enforce retention.
- Include a manifest and checksums so recipients know scope, timing, and integrity.
- Collect additional data only when justified by a specific diagnostic hypothesis.
