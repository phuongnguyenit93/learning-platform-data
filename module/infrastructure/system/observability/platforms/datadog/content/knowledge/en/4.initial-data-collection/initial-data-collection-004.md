# Collecting JSON Logs from an Application File

JSON logs break event content down into searchable attributes: service, error level, event type, reference code, or processing time. However, a file containing JSON does not automatically become data in Datadog. The application must write the right format, the Agent must recognize and read the source, and the data must pass through the appropriate delivery and processing path.

This lesson implements a concrete pipeline: an application writes each JSON event to a file on the host, the Datadog Agent reads the file, and you verify the attributes in Logs Explorer. The main configuration uses Linux for illustration; the end of the lesson covers adapting paths for other platforms.

## 1. Data Model and Collection Path

```mermaid
flowchart LR
    APP[Application generates event] --> FILE[JSON log file]
    FILE --> AG[Agent reads source]
    AG --> DD[Datadog ingests and processes]
    DD --> EXP[Logs Explorer]
```

Each stage has a distinct responsibility:

| Stage | What Must Be Right |
|---|---|
| Application | Valid JSON, consistent encoding, clear event boundaries |
| File | Correct path and access permissions |
| Agent | Log collection enabled, source configured and recognized |
| Delivery path | Correct site, organization, and credentials |
| Processing | Attributes parsed and mapped accurately |
| Search | Correct timeframe, service, environment, and attributes |

If an event does not appear yet, identify the stage lacking evidence instead of changing every configuration at once.

## 2. Practice Prerequisites

Preparation:

- A practice host with a running Agent.
- Permission to edit log collection configuration within the assigned scope.
- A log file dedicated to the test application.
- Write permission for the application account and read permission for the Agent account.
- Permission to view logs in the right organization.
- Python 3 if using the sample data generator in this lesson.

Example source path:

```text
/var/log/learning-platform/application.json.log
```

The directory must be prepared according to the machine's procedures before running the sample application. Do not assume a regular user always has permission to create directories under /var/log.

Use dummy data in the practice environment. There is no need to log real request content or user data to prove the collection path works.

## 3. Designing a JSON Event

Readable presentation example:

```json
{
  "timestamp": "2026-11-29T02:10:00+00:00",
  "status": "info",
  "message": "Starting test course registration",
  "event_type": "course_registration_started",
  "request_id": "demo-request-001",
  "synthetic": true
}
```

The timestamp above only illustrates structure. When generating events for verification, use the current time rather than copying a fixed date into new logs.

### 3.1. One Physical Line per Event

In this lesson, the file uses JSON Lines format: each line is a complete JSON object terminated by a newline character.

Example in file:

```text
{"status":"info","message":"Starting processing","event_type":"request_started"}
{"status":"error","message":"Dependent source did not respond","event_type":"request_failed"}
```

Do not write one large JSON array wrapping the entire file. Do not use pretty-printing to spread a single event across multiple lines in this practice pipeline.

The Agent needs a line terminator to send log lines. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/)

### 3.2. Using a Serialization Library

To ensure strings containing quotes or newlines remain valid JSON, use a JSON library instead of manual string concatenation.

If a message contains an embedded newline, the library represents it with proper escaping inside the JSON string. That differs from accidentally splitting one event across multiple physical lines.

### 3.3. Preserving Proper Data Types

A processing duration should be written as a number if you want to analyze it numerically:

```json
{"duration_ms": 125.5, "retry_count": 2, "synthetic": true}
```

Numbers, strings, and booleans carry different meanings. Consistency at the source helps avoid having to fix many processing rules later.

## 4. Enabling Log Collection in the Agent

In the Agent's main configuration, set:

```yaml
logs_enabled: true
```

Then declare the file source in a source directory under conf.d, for example on Linux:

```text
/etc/datadog-agent/conf.d/learning_api.d/conf.yaml
```

Content:

```yaml
logs:
  - type: file
    path: /var/log/learning-platform/application.json.log
    service: learning-api
    source: learning-platform
    tags:
      - env:staging
      - team:learning-platform
```

Apply the configuration and restart the Agent according to the platform. This is the file collection model described in the Agent documentation. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/)

Do not replace the entire datadog.yaml with a single logs_enabled line. Update only the necessary option in the managed configuration source, preserving existing connection settings.

### 4.1. Understanding service and source

- service describes the application generating the event.
- source describes the log's origin or technology.
- tags add context such as environment and owner.

Datadog uses source matching integrations to apply related processing rules. In the example, learning-platform is a custom source name; do not assume it activates a built-in technology pipeline.

Service should stay consistent with the application identity across other signals if you want to correlate data. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/)

### 4.2. Restricting the Initial Path

Start with a single exact file. Only after the pipeline works should you evaluate wildcard and rotation needs.

An overly broad pattern can collect logs from other applications, copies, or rotated files outside your target. Before understanding the scope, do not use a wildcard covering an entire directory tree just to try to make data appear.

## 5. Confirming Agent Account Permissions

The application and Agent have different requirements:

| Actor | Requirement |
|---|---|
| Sample application | Append events to the file |
| Agent | Read the file and traverse parent directories |
| Config manager | Edit collection configuration per assigned permissions |

For a file on Linux, check read permission along with execute/traverse permissions on parent directories. On Windows, check ACLs and the service identity.

Do not use the currently logged-in user's access to infer that the Agent can read the source. When using log rotation, preserve appropriate permissions on newly created files. [Log Collection Troubleshooting Guide](https://docs.datadoghq.com/logs/guide/log-collection-troubleshooting-guide/)

Do not grant the Agent write permission to all application files just to read logs. Choose groups or ACLs based on actual scope rather than opening permissions system-wide.

## 6. Applying Configuration and Generating New Data

On Linux using systemd:

```bash
sudo systemctl restart datadog-agent
sudo datadog-agent status
```

Verify that the log source is recognized and has no blocking errors. Use the appropriate command if the platform does not use systemd. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

Once the collector is ready, generate new events. This avoids relying on the assumption that the Agent will re-read the entire historical contents of a file.

### 6.1. Sample Program Generating Three Events

The following Python snippet is illustrative application code, run under an account with write permission to the prepared source:

```python
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

log_path = Path("/var/log/learning-platform/application.json.log")
lab_run = uuid.uuid4().hex
request_id = f"demo-{lab_run}"

samples = [
    ("info", "course_registration_started", "Starting test request"),
    ("error", "course_registration_failed", "Simulated dependency failure"),
    ("info", "log_collection_probe_completed", "Finished test write batch"),
]

with log_path.open("a", encoding="utf-8") as stream:
    for sequence, (status, event_type, message) in enumerate(samples, start=1):
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "message": message,
            "event_type": event_type,
            "request_id": request_id,
            "lab_run": lab_run,
            "sequence": sequence,
            "synthetic": True,
        }
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")

print(f"lab_run={lab_run}")
```

This snippet:

- Appends to the file without erasing old content.
- Generates a new lab_run for each run.
- Uses the current time with timezone.
- Writes exactly one JSON object per line.
- Closes the file on completion so data is flushed to the file stream.
- Prints the run's reference code without printing credentials.

The three events are synthetic data for the lesson. The error message does not represent a real business system failure.

### 6.2. Checking at the Source

Confirm the file contains three new lines carrying the printed lab_run. Do not merely check that the file exists or has a non-zero size.

If the program reports a write permission error, that is an error on the emitting source side; you cannot yet expect the Agent to collect an event that was never written.

## 7. Where Is JSON Parsed?

Datadog automatically parses JSON-formatted logs. With properly structured data, you do not need to write Grok rules just to re-extract basic JSON fields. [Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/)

At the same time, JSON parsing and mapping attributes with standard meanings are two steps to distinguish.

For example:

- message should appear as the main body.
- status should be understood as the event severity level.
- timestamp should be interpreted according to time configuration.
- event_type and lab_run are business or practice attributes.

Datadog provides preprocessing for JSON logs to map fields such as time, message, status, and service. timestamp in a supported time format is a default recognized name; organization configuration can adjust mappings. [Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/)

If a field appears as an attribute but does not yet hold the expected standard role, check mappings before adding a new parser.

### 7.1. Do Not Set Conflicting Values

The example configures service in the Agent path, so the sample program does not emit a different service.

If an application writes host or service itself in JSON, understand precedence rules and pipeline mapping. An incorrect value in the payload can cause logs to be attributed to a different context.

Maintain one clear convention source for identifying fields, then verify on the events actually received.

### 7.2. Distinguishing JSON from a String Containing JSON

These two lines have different meanings:

```text
{"event_type":"request_started","message":"Starting"}
"{\"event_type\":\"request_started\",\"message\":\"Starting\"}"
```

The first line is an object. The second line is a JSON string containing content that looks like an object. Double serialization can prevent attributes from appearing as expected.

Similarly, adding a text prefix before the opening brace makes the entire line no longer a pure JSON object per the exercise design.

## 8. Finding Events in Logs Explorer

### 8.1. Starting with the Primary Scope

Select a timeframe surrounding when the program ran, then search:

```text
service:learning-api env:staging
```

Next, filter by the printed run code:

```text
service:learning-api env:staging @lab_run:<RUN_ID>
```

Replace the placeholder with the real value. To find the error event in that run:

```text
service:learning-api env:staging @lab_run:<RUN_ID> status:error
```

Reserved attributes like service and status do not need the @ prefix; custom attributes like lab_run use @. Creating facets is not required before searching by an attribute. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

### 8.2. Opening an Event to Inspect

Verify:

1. Correct lab_run and sequence.
2. Correct service, source, and environment.
3. message matches the expected content.
4. status reflects info or error accordingly.
5. timestamp and displayed time make sense.
6. event_type is a searchable attribute.
7. Host matches the configured source.

If a field is wrong, note the specific discrepancy. Do not simply conclude "JSON is not parsed" when attributes are actually present but time or status is not mapped properly.

### 8.3. Counting Against Expectations

One sample run emits three events with the same lab_run. Check that the scope contains all expected sequences.

If missing or duplicated, investigate by stage:

- Did the program actually write all of them?
- Was it run multiple times with the wrong code used?
- Are filters or data policies excluding events from results?
- Is there a duplicate collection path or resend mechanism involved?
- Does the timeframe cover everything adequately?

Do not use a broader query to mask the fact that the exact test events have not been found.

## 9. Diagnosing by Symptom

| Symptom | What to Check |
|---|---|
| File has no new lines | Write permissions and application log emission |
| New lines exist but source absent in Agent | Configuration loaded, path, and managed source |
| Agent reports read error | Collector account, path permissions, and system policies |
| Agent recognizes source but no events visible | Delivery path, site, organization, timeframe, and filters |
| Log appears without attributes | Valid JSON, text prefixes, double serialization |
| Attributes exist but status is wrong | Level field and mapping |
| Timestamp exists but events appear at strange times | Timezone, format, and timestamp mapping |
| Logs assigned to wrong service | Values in config, payload, and pipeline |
| Collection stops after rotation | New file path, file creation permissions, and rotation config |
| Multiple identical copies appear | Duplicate collection sources, multiple configs, or delivery path behavior |

An event not appearing in search results does not prove the Agent failed to read it. Check processing policies and the data scope the account is permitted to view.

## 10. Adapting for Windows and macOS

### Windows

Use the main configuration location and conf.d directory of the Windows installation. In YAML, quoting paths with single quotes helps avoid escape misinterpretation:

```yaml
logs:
  - type: file
    path: 'C:\Apps\Learning\Logs\application.json.log'
    service: learning-api
    source: learning-platform
    tags:
      - env:staging
```

Update log_path in the sample program to the actual file. Verify ACLs for the service account and use the appropriate Agent management commands.

### macOS

Use a source path that the application account can write and the Agent can read. Integration configuration resides under the macOS Agent configuration tree; do not copy Linux /etc paths verbatim.

Default configuration locations by platform are described in the documentation. [Agent Configuration Files](https://docs.datadoghq.com/agent/configuration/agent-configuration-files/)

This lesson only collects a single file on the host. Container logs require separate source design and access configuration per environment, not just changing an arbitrary path.

## 11. Maintaining Format, Data, and Cost

Once the first pipeline works, maintain a log contract:

- Stable field names.
- Consistent data types.
- Severity levels accurately reflecting events.
- No unnecessary secrets.
- Clear time formats and timezones.
- Non-conflicting service and environment rules.
- Rotation that does not break read permissions.

A request ID or lab_run is useful for finding a single event. They do not need to become tags on an aggregated metric with a very high number of values.

Continuously logging at debug level or repeating the same event across multiple layers can generate large data volumes. Define operational questions and required detail levels before expanding.

Having valid JSON does not mean the content is appropriate to collect. Decisions about what data to log must start with the application and its intended use.

## 12. Complete Exercise

Execute on the assigned source and host:

1. Prepare the file with appropriate write and read permissions.
2. Enable log collection and declare an exact file source.
3. Apply configuration and confirm the source in the Agent.
4. Run the sample program to emit three new events.
5. Search by lab_run in Logs Explorer.
6. Verify count, sequence, timestamp, and attributes.
7. Search specifically for the error event.
8. Record evidence and remaining limitations.

Suggested report:

```text
Host and environment:
File source:
Configured source name:
Data emission timestamp:
lab_run:
Expected / found event count:
Verified attributes:
Reproducible query:
Remaining errors or limitations:
```

Do not include authentication keys or sensitive data in the report.

## 13. Knowledge Self-Check

1. Why should you use one JSON object per line for this exercise?
2. What problem does a line without a terminating newline cause for file collection?
3. What two responsibilities do enabling logs_enabled and declaring a file source serve?
4. How does service differ from source in meaning?
5. Why should new events be emitted after the collector is ready?
6. How does JSON parsing differ from mapping status or timestamp?
7. Where does a JSON object differ from a string containing JSON?
8. When do you use @ in log queries?
9. Why is it necessary to check permissions after log rotation?
10. What evidence is sufficient to confirm the three test events went through the right collection path?

A satisfactory JSON log pipeline preserves event boundaries, structure, and context from file to search destination. Once you can retrieve an exact test run using a reference code and inspect each attribute, expanding to real application logs rests on a clear foundation.
