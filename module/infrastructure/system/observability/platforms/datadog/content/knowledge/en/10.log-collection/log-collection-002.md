# Enabling Log Collection and Configuring File Sources

The Datadog Agent may already be sending CPU metrics while not yet reading application logs. To collect logs from files, you must enable the logs pipeline, declare the source accurately, and ensure the account running the Agent can read the files in its environment.

This lesson explains those two configuration layers and sets up a small file-log lab. You will generate a marker record, confirm the Agent reads it, and find the data in the target organization. The goal is to verify the collection path before expanding into parsing, APM trace correlation, dashboards, or monitors.

All paths, services, and records here are lab data. Do not use production logs or real user data for initial configuration testing.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish enabling log collection from declaring a file source.
- Write `type`, `path`, `service`, `source`, and `tags` configuration with the proper scope.
- Explain why the Agent must see and have read permissions for the target path.
- Set up a file source in a read-only mounted volume for the Agent.
- Verify delivery using a new record instead of assuming all history will be shipped.
- Identify issues with wildcards, rotation, multiline logs, and overlapping sources.
- Verify data end-to-end and control collection volume.

Prepare an isolated lab environment, an Agent configured with the right site and API key, permissions to view logs, and an appropriate product scope. Log collection can incur usage in your organization.

## 2. Two required configuration layers

### Layer 1: enable the logs pipeline

In host-based Agent configuration, you may see:

```yaml
logs_enabled: true
```

For deployments using supported environment variables:

```text
DD_LOGS_ENABLED=true
```

This value must be supplied to the actual Agent process. Setting a variable in a terminal does not automatically update the environment of an already-running service or container.

If configuration is managed across multiple locations, verify the active source and effective values. Do not just look at a newly edited file and assume the Agent has picked up the change.

### Layer 2: declare the source

Example file source:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: python
    tags:
      - env:staging
      - team:commerce
```

Enabling the pipeline does not automatically determine which files to read. Declaring a source without enabling the pipeline is likewise insufficient for logs to flow end-to-end.

## 3. Meaning of file source fields

| Field | Role | What to verify |
| --- | --- | --- |
| `type: file` | Selects the file-reading mechanism | The source is actually a file accessible to the Agent |
| `path` | Supported file path or pattern | Valid within the Agent's filesystem view |
| `service` | Identity of the log-emitting service | Consistent with service naming conventions and related signals |
| `source` | Log technology or source type by design | Matches the processing pipeline, if any |
| `tags` | Additional context | Stable value set, free of secrets or per-request IDs |

`source` is not a file path and is not synonymous with `service`. A service might write logs from Python, Java, or a custom format source.

Setting `source` can engage matching integration processing, though it does not guarantee every custom field is automatically parsed accurately. Successful collection and content parsing are two separate steps to verify.

### Windows path example

```yaml
logs:
  - type: file
    path: 'C:\logs\checkout\app.log'
    service: checkout-api
    source: custom-checkout
    tags:
      - env:staging
```

Single quotes in the example preserve backslashes in YAML paths. Confirm the real path and verify that the service account has read permissions on that host.

Never take a Windows host path and use it verbatim inside a Linux container.

## 4. Read permissions cover both the file and the path to it

The Agent needs appropriate permissions to traverse directories and read files. The fact that an operator can open a file with an admin account does not prove the Agent service account can read it.

Verify:

- Which identity is the Agent actually running as?
- Do parent directories allow traversal per OS rules?
- Does the file itself have appropriate read permissions?
- Are security policies or mount options restricting access?
- Do new files created after rotation retain proper permissions?

On a Linux deployment with a corresponding Agent account, a check might look like:

```bash
sudo -u dd-agent test -r /var/log/checkout/app.log
```

The account name and execution privileges must match the actual deployment. Passing a read check does not replace verifying that the Agent has loaded the configuration and is tailing the source.

Do not grant world-readable permissions or run the entire Agent with elevated privileges just to bypass an uninvestigated error. Grant only the scope required for the chosen source.

## 5. Paths inside a container must reflect the Agent's view

Suppose the application writes on the host at:

```text
./lab-logs/app.log
```

The Agent container receives the directory via a mount:

```text
./lab-logs → /var/log/file-log-lab
```

In that case, the Agent source configuration must use:

```text
/var/log/file-log-lab/app.log
```

The host path `./lab-logs/app.log` and the container-internal path are two views of the same data, not interchangeable paths.

### Mounting a directory helps track file lifecycle

Applications can create new files during rotation. Mounting an appropriate directory allows the Agent to observe files within that scope according to platform mechanisms.

Mounting only a single specific file can behave differently when the file is replaced with a new inode or object. Test rotation using your real deployment model, especially across host-container boundaries.

Read-only mounts prevent the Agent from writing to lab sources. The application or host still needs create and write permissions as designed.

## 6. Build a small file-source lab

Create a dedicated directory:

```text
file-log-learning/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ lab-logs/
│  └─ app.log
└─ agent-conf/
   └─ file-lab.d/
      └─ conf.yaml
```

`.gitignore`:

```gitignore
.env
.env.*
lab-logs/
```

Sample `.env`:

```dotenv
DD_API_KEY=<api-key-of-lab-organization>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=file-log-learning-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
```

The EU site is an example. Use the value matching your confirmed organization. Provision secrets through approved mechanisms and never share files containing keys.

The image tag is an example for building the lab. Pin a tested version or digest when reproducibility is needed.

Create the directory and an empty file if it does not yet exist, for example with PowerShell inside the lab directory:

```powershell
New-Item -ItemType Directory -Path './lab-logs' -Force | Out-Null
$labFolder = (Get-Location).Path
$labLogPath = Join-Path $labFolder 'lab-logs/app.log'

if (-not (Test-Path -LiteralPath $labLogPath)) {
    [System.IO.File]::WriteAllText(
        $labLogPath,
        '',
        [System.Text.UTF8Encoding]::new($false)
    )
}
```

The guard prevents overwriting an existing file with empty content. Run this only inside the chosen lab directory.

## 7. Declare the lab source

Create `agent-conf/file-lab.d/conf.yaml`:

```yaml
logs:
  - type: file
    path: /var/log/file-log-lab/app.log
    service: file-log-lab
    source: file-lab
    tags:
      - env:lab
      - project:file-log-learning
```

`source: file-lab` is a custom source name for this lesson. It does not automatically create a custom parser pipeline for arbitrary file contents.

Create `compose.yaml`:

```yaml
services:
  agent:
    image: '${DATADOG_AGENT_IMAGE:?Must_choose_Agent_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Must_provide_API_key}'
      DD_SITE: '${DD_SITE:?Must_confirm_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Must_set_lab_hostname}'
      DD_ENV: lab
      DD_TAGS: "project:file-log-learning purpose:training"
      DD_LOGS_ENABLED: "true"
      DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "false"
      DD_APM_ENABLED: "false"
    volumes:
      - ./agent-conf/file-lab.d:/etc/datadog-agent/conf.d/file-lab.d:ro
      - ./lab-logs:/var/log/file-log-lab:ro
```

The Agent is given only the configuration and the lab log directory. Neither the Docker socket nor full container log collection is needed for this lesson.

In host deployments, similar source configs are typically placed in a configuration directory under `conf.d` according to the Agent installation method. Always use the exact location the Agent process actually reads.

## 8. Start up and confirm the source is recognized

From the lab directory:

```powershell
docker compose -p file-log-learning config --quiet
docker compose -p file-log-learning up -d
docker compose -p file-log-learning ps
docker compose -p file-log-learning exec agent agent status
```

Use the validation mode that does not print the interpolated configuration to avoid exposing the API key.

In the status output, look for the logs section and the file source according to your Agent version. Confirm the logs pipeline is enabled, the path is correct, and there are no related read or forwarding errors.

Log sources do not necessarily appear as a metrics integration in the Collector checks list. Read the logs pipeline status section rather than looking for a metrics check named after the directory.

If the Agent has not picked up the configuration, check the mounts and file location. If it sees the source but reports a permission error, check from inside the Agent container's filesystem view and running identity.

## 9. Write a new log record with a marker

Once the Agent is up and recognizes the source, append a UTF-8 JSON line from the host:

```powershell
$labFolder = (Get-Location).Path
$labLogPath = Join-Path $labFolder 'lab-logs/app.log'
$probeRecord = [ordered]@{
    timestamp = (Get-Date).ToUniversalTime().ToString('o')
    level = 'info'
    message = 'file log lab probe'
    lab_event_id = 'file-probe-001'
}
$probeLine = $probeRecord | ConvertTo-Json -Compress

[System.IO.File]::AppendAllText(
    $labLogPath,
    $probeLine + [Environment]::NewLine,
    [System.Text.UTF8Encoding]::new($false)
)
```

One JSON record sits on a single line ending with a newline character. The marker helps locate this specific record rather than acting as a dynamic metric tag or trace ID.

Never put API keys, tokens, passwords, or personal data in log records. A few records suffice for verification; there is no need to copy large historical files.

### Why use a new record?

The Agent tracks read positions and source state. Do not assume that declaring an existing file automatically ships its entire history.

Appending a record after the source is ready tests the active tailing path more clearly. If reading from the beginning is needed for a specific purpose, verify the start-position option, stored state for your version, and volume impact before applying it.

Never delete read-position state just to "retry" without understanding duplicate or skipped-log consequences.

## 10. Verify across three hops

### Hop 1: source file contains the record

Inspect the lab file with an appropriate tool and confirm `file-probe-001`, timestamp, and newline are present. This is proof that the data was generated.

If the source lacks the record, fix the write step or path. There is no basis yet to conclude Datadog failed to receive data.

### Hop 2: Agent reads and forwards

```powershell
docker compose -p file-log-learning exec agent agent status
docker compose -p file-log-learning logs --tail=100 agent
```

Confirm the source is active and check read and send errors during the test window. Field names and counters vary by version; do not rely solely on a pre-existing cumulative total to confirm a single new record.

Output may contain internal metadata. Review and redact unnecessary details before sharing, and never print container environments containing the API key.

### Hop 3: data appears in Datadog

Open the right site and organization, select a time window covering when the log was written, and search:

```text
service:file-log-lab env:lab
```

Search for the marker string `file-probe-001` in the content. If the JSON was parsed into corresponding attributes, you can also query by those attributes as supported.

Seeing the record confirms an end-to-end trip. Continue checking whether service, source, tags, timestamp, and raw message are accurate; successful collection alone does not prove every field was parsed as intended.

## 11. Ingestion and searchability are two separate scopes

Logs can pass through different processing, filtering, retention, or indexing policies. Not finding a log in a search does not by itself prove the Agent failed to read it.

Distinguish the following questions:

```text
Did the Agent read the record?
Was it forwarded successfully?
Was the data ingested by the intake pipeline?
Is it within the queryable or retained set?
Does the viewer have the right permissions, time range, and filters?
```

If your organization provides live tailing or ingestion status views, use them within your permissions to narrow down the failing hop. Do not treat every logs view as showing the exact same dataset.

Reducing indexed data does not necessarily reduce ingestion volume or cost across all components. Check policies and actual usage models before scaling out.

## 12. Wildcards and excluding unnecessary sources

A path can use supported wildcards. For example:

```yaml
logs:
  - type: file
    path: /var/log/checkout/*.log
    exclude_paths:
      - /var/log/checkout/debug.log
      - /var/log/checkout/archived-*.log
    service: checkout-api
    source: custom-checkout
    tags:
      - env:staging
```

This is a source-selection example, not a recommendation to read every file in an application directory.

Before using wildcards, check:

- Which files actually match?
- Are any sensitive or very large files included?
- Does it match archived files or temporary files created by the application?
- Do multiple sources overlap on the same files?
- During rotation, are new filenames handled as designed?

Overlapping sources or multiple Agents reading the same file can cause duplicate collection or confusing context depending on the mechanism. Each source should have clear collection ownership rather than relying on automatic deduplication in every case.

## 13. Rotation and read state

Applications may rotate logs by renaming the file and creating a new one, or by copying contents and truncating the active file. The two approaches have different lifecycles.

The Agent must track sources and read positions using OS and pipeline mechanisms. A path alone does not guarantee every line is read exactly once across all rotation styles.

### Scenarios to test

- Is the new file created with appropriate read permissions?
- Does the Agent see the replacement file inside a container mount?
- Do lines written right around rotation arrive?
- Does a wildcard pattern cause old files to be picked up again?
- Does the application finish incomplete lines before switching files?

In the lab, test with a few marker lines before and after rotation instead of a huge file. Record any missing or duplicate lines if observed.

Do not modify or delete read-position registries arbitrarily in production. Doing so affects re-read volume and data continuity.

## 14. Lines, multiline, and encoding

File sources generally need clear record boundaries. One JSON record per line makes initial verification easier.

Stack traces or multiline messages may require appropriate multiline rules. Otherwise, a single logical event may split into multiple records or merge incorrectly depending on configuration.

Things to preserve:

- Consistent, supported source encoding.
- Each record terminates with a newline as designed by the application.
- Record length stays within pipeline-supported limits.
- No secrets or unnecessary sensitive payloads.
- Multiline rules do not accidentally merge independent events.

This lesson validates a simple file source. Parsing, multiline handling, and sensitive data scrubbing must be tested separately before applying to complex production logs.

## 15. Troubleshooting table

| Symptom | What to check next |
| --- | --- |
| File exists on host, invisible to Agent container | Mounts and container-internal path |
| Agent sees file but cannot read it | Identity, file permissions, parent directories, and platform policies |
| Logs enabled, no source listed | Is the source config file where the Agent reads it and valid per schema? |
| Source listed, no new records | Did the application append a record after the source became ready? |
| Older history missing | Start position and saved read state; do not assume backfill |
| Agent reads logs, not found in Datadog | Forwarding, site, organization, time range, permissions, and data policies |
| Logs arrive with wrong service or source | Did source config or processing pipelines alter fields? |
| Duplicate similar records appear | Overlapping sources, multiple collectors, re-reading, or rotation |
| Stack traces split apart | Line boundaries and multiline configuration |
| Usage spikes sharply | Broad wildcards, debug logs, historical reads, or duplicate collection |

Rotating an API key will not fix file permissions. Changing `source` will not fix a missing mount. Identify the failing hop before modifying configuration.

## 16. Volume, cost, and sensitive data

Log volume depends on application log level, number of sources, record count, record size, and retention or processing policies. Collecting everything "just in case" drives up cost while still lacking useful context.

Prioritize operational questions, structured records, and fields sufficient for investigation. Minimize sensitive data at the source whenever possible; do not assume downstream masking protects every copy already emitted.

Tags like `env`, service, and owning team should have stable values. Per-request IDs, if truly needed and permitted, belong in structured event attributes rather than as a shared tag multiplied across all telemetry.

When enabling debug logging temporarily, document the stop condition and monitor volume. Never let diagnostic settings turn into unintended long-term collection volume.

## 17. Completion and lab cleanup

Complete when you have evidence that:

- The logs pipeline is enabled on the right Agent process.
- The Agent recognizes the file source and reads new records.
- Records appear in the target organization with the expected service, source, and tags.
- You can distinguish collection, parsing, and searchability.
- No secrets or real data entered the lab source.

Record the time range, image version, paths on both sides, and probe markers. Never save the API key in reports.

Stop the project from the lab directory:

```powershell
docker compose -p file-log-learning down
```

Host log files and secrets remain on disk and must be managed per lab requirements. Data already sent to Datadog remains subject to the organization's retention policy.

Do not run broad Docker cleanup commands or delete wide directories just to wrap up the exercise.

## 18. Self-check

1. Why is `logs_enabled: true` alone insufficient to read application logs?
2. What distinct problems do `path`, `service`, and `source` solve?
3. Does an admin account being able to read a file prove the Agent can read it?
4. Why does a host path differ from a path inside a container?
5. What does a new record test more clearly than assuming historical re-reads?
6. How can read positions and rotation cause missing or duplicate records?
7. How does successful collection differ from proper parsing and searchability?
8. What scopes must be checked before using wildcards?
9. What evidence confirms a file source reached Datadog end-to-end?

Answer using exact paths, reader identity, configuration source, and a timestamped record. This verification approach helps scale log collection from the lab to many sources while keeping access, volume, and context within design limits.