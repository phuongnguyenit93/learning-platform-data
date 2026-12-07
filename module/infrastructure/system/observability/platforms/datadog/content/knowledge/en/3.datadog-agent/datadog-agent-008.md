# Verifying Configuration with status, configcheck, and check

When an integration fails to produce expected data, opening a YAML file and seeing valid content is not enough to conclude the Agent is using that configuration. You need to know what the Agent is actually running, which configurations were loaded, and whether executing a check produces results.

Three commands serve three questions:

- **status:** what state is the Agent reporting?
- **configcheck:** which configurations were loaded and resolved?
- **check:** does the specified check execute in a test context?

Combining them in the right order distinguishes configuration-loading errors, execution errors, and data-sending errors instead of randomly modifying multiple components.

## 1. Three Commands Do Not Substitute for One Another

Per CLI documentation, `status` displays Agent and integration information; `configcheck` prints loaded and resolved configurations of the running Agent; `check` executes the specified check. Installation options can be inspected via `--help`. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

| Command | Primary Question | Evidence to Gather |
|---|---|---|
| status | How is the collection process behaving? | Does the expected check appear, what is its state, and are there errors? |
| configcheck | Which configuration does the Agent recognize? | Are config source, instance, target, and context right? |
| check | What does a single check run produce? | Execution errors or data generated during the test |
| Query in Datadog | Did data reach where it should be viewed? | Fresh data points in the right scope |

The last row is an additional verification step. Three local commands do not replace confirming in Datadog.

### Example

You want to collect metrics from a database:

1. Configuration file exists yet is not loaded: prioritize investigating the configuration source.
2. Configuration is loaded yet check reports an authentication error: prioritize the database-side account.
3. Check generates data yet nothing appears in Datadog: continue checking sending path, context, and queries.
4. Historical data exists yet no fresh data appears: verify current status instead of just checking the metric catalog.

## 2. Prepare Context Before Running Commands

Record:

| Information | Why Needed |
|---|---|
| Agent host or container | Avoid running on an application machine or container without the Agent |
| Agent version | Options and output formats may vary |
| Check name | Product display name may differ from CLI name |
| Service account | Permissions during the test must be evaluated accurately |
| Inspection timestamp | Correlate with status and fresh data |
| Expected instance | One integration may have multiple sources |
| Site and organization | Confirm final intake destination |
| What changed | Avoid losing track of before/after configuration |

Run only a check appropriate for the assigned source. An integration may query a service or database during the test; the `check` command should not be treated as a pure YAML file reader.

Examples in this lesson use `disk` to illustrate a system check. For other integrations, use the name specified in the integration documentation.

## 3. Invoking Commands by Platform

### 3.1. Linux on Host

Illustrative commands:

```bash
sudo datadog-agent status

# For installations where the Agent account is confirmed as dd-agent:
sudo -u dd-agent -- datadog-agent configcheck
sudo -u dd-agent -- datadog-agent check disk
```

Linux platform documentation uses running checks under the `dd-agent` account. Substitute the actual identity if your environment is configured differently. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

Do not switch a permission-failing check to run as `root` and conclude the service configuration is right. Higher-privilege tests can mask the error the real process hits.

### 3.2. Windows

Open PowerShell with appropriate administrative privileges:

```powershell
$agentBinary = Join-Path $env:ProgramFiles 'Datadog\Datadog Agent\bin\agent.exe'

& $agentBinary status
& $agentBinary configcheck
& $agentBinary check disk
```

Adjust the path if installed outside the default location. Windows uses `agent.exe` to invoke Agent commands. [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/)

A manual run may operate under a different identity and policy than the service process. If results differ, inspect that context rather than just comparing command lines.

### 3.3. macOS and Container Environments

On a macOS host, use the installed Agent binary to invoke the corresponding subcommands; check `--help` when needed. In containers or Kubernetes, invoke the binary inside the exact Agent container per your environment's management practice.

Do not run commands on an application container and infer the state of an Agent in another container. If there are multiple Agents or nodes, identify the instance handling the source under inspection.

## 4. Reading `status` by the Question to Answer

Status is a snapshot at the moment the command is invoked. It may include version info, configuration path, hostname, collector, config or check-loading errors, forwarder, and status of some data streams. Contents can vary across versions. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

You do not need to read every line with equal priority. Select sections relevant to your hypothesis.

### 4.1. Where Is the Agent Reading Configuration From?

If the path is not where you just edited, that is a clear clue. You might be:

- Editing the wrong installation.
- Reading an unused example file.
- Working on a different host.
- Editing a host file while the container sees a different path.
- Modifying configuration overwritten by a management tool.

A file existing on disk does not prove it is the active source being used.

### 4.2. Does the Expected Check Appear?

An illustrative summary:

```text
Check of interest: disk
Instance: disk:demo
Status: OK
Total runs: 8
Metric samples in last run: yes
```

This is a simulated interpretation for learning how to read it, not verbatim output from an Agent version.

If the check does not appear, switch to `configcheck` and inspect loading errors. If the check appears yet fails, read the message along with the exact instance.

### 4.3. Reading Counters in the Right Lifecycle

A large total may reflect many earlier runs. It does not automatically prove the latest run succeeded.

Ask:

- What timestamp does this status belong to?
- Has the check run again since the previous inspection?
- Is the info referring to the latest run or the total?
- Did the Agent recently restart and reset counters?

This is why you should record timestamps and intentionally compare two observations.

### 4.4. Separating Collector Errors from Sending Errors

A check reading the source vs. the data export path failing are two separate issues.

If the collector has results, move on to inspecting signals for the sending hop and verifying on Datadog's side. Do not keep modifying database access configuration when evidence points to networking or destination authentication.

## 5. Using `configcheck` to Confirm Config Recognition

### 5.1. What to Compare

For the check of interest, verify:

1. Does the configuration appear?
2. Which source does it come from?
3. How many instances exist?
4. Which source does each instance point to?
5. Do tags or service names match the design?
6. Is a second configuration source creating duplicate instances?

Do not merely search for one keyword and assume the entire configuration is right. Two instances can share a check name while pointing to two different resources.

### 5.2. Valid YAML File Does Not Mean Loaded Configuration

Situations to distinguish:

| Symptom | Hypothesis |
|---|---|
| File has content yet does not appear | Wrong path, filename, or management source; change not applied |
| Configuration exists yet target differs from expectation | Using a different source or value substituted unexpectedly |
| Two unintended instances exist | Duplicate config or multiple sources discovering the same resource |
| Wrong tags appear | Values attached or overwritten at some stage |
| Unresolved reference appears | Inspect variable, template, or secret mechanism involved |

Gather evidence from the actual configuration source rather than only fixing a local copy.

### 5.3. `configcheck` and Secrets

`configcheck` can help view configuration after secret references are resolved; official examples illustrate resolved connection details with passwords redacted. [Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/)

Even with redaction on certain fields, review output before sharing. Internal addresses, account names, or other attributes can still be sensitive.

Do not paste raw output into public docs or support channels without filtering per policy. Reports usually only need check name, configuration source, instance, and error category with sensitive info removed.

### 5.4. `configcheck` Is Not a Validator for Every Configuration

Do not use this command to conclude the entire system is right:

- It does not replace verifying instrumentation in application code.
- It does not automatically verify source read permissions.
- It does not validate SaaS dashboards or monitors.
- It does not prove data has been stored and found.
- It does not equal printing every setting of every component.

Notably, `configcheck` differs from the `config` command group for runtime configuration. Some settings can be changed at runtime and do not persist across restarts, so distinguish running state from saved configuration. [Agent Runtime Configuration Management](https://docs.datadoghq.com/agent/troubleshooting/config/)

## 6. Using `check` to Verify Execution

A loaded configuration must also execute against the data source.

```bash
sudo -u dd-agent -- datadog-agent check disk
```

For another check:

```text
<AGENT_BINARY> check <CHECK_NAME>
```

Replace placeholders with real names and review your installation's help before adding flags.

### 6.1. Questions to Answer from Output

- Was the check found and loaded?
- Which instances did it pick up?
- Are there connection, authentication, or query errors?
- Did it generate expected metrics, service checks, or result types?
- Are there warnings about configuration or data fields?
- Which resource do the results correspond to?

A check with multiple instances can yield different outcomes per instance. Do not take one source's success as proof that all remaining sources are fine.

### 6.2. Distinguishing Error Categories

| Error Category | Investigation Direction |
|---|---|
| Check not found | Check name, installed components, and support status |
| No valid instances | Configuration structure and configuration source |
| Connection failed | Address, port, network, source state |
| Authentication failed | Account, secret, and source-side privileges |
| Read denied | Execution identity, file permissions, or system policies |
| Unexpected results | Selected source, available data, and check options |

Exact error messages depend on the check. This table is a classification for reasoning, not an official message list.

### 6.3. What Are the Limits of a Successful Check?

A single successful run is evidence for that test run. It does not prove:

- That the service's periodic schedule is running reliably.
- That all subsequent runs will succeed.
- That the test run and the service share the same permission context.
- That data has arrived at the right organization.
- That all log or trace sources are working.

Treat `check` as one link in verification. After testing, return to service `status` and fresh data in Datadog.

### 6.4. Agent Check and Service Check Differ

An Agent check is the collection or testing logic executed by the Agent. A service check is a status signal type that can be emitted by a compatible integration or source.

Therefore, “the check ran successfully” does not automatically mean “the business service is healthy.” Read the signal content and integration purpose.

A check executing normally can still emit a status reporting that the target service is having issues. Collector execution failure and source health test results carry two different meanings.

## 7. Coordinated Workflow for the Three Commands

```mermaid
flowchart TB
    A[Choose source and instance to investigate] --> B[status]
    B --> C{Config or instance clear?}
    C -->|No| D[configcheck]
    C -->|Yes| E[targeted check]
    D --> F[Confirm source, target, and context]
    F --> E
    E --> G[Classify error or result]
    G --> H[Apply necessary change]
    H --> I[Check status after change]
    I --> J[Confirm fresh data in Datadog]
```

Not every case requires running all three repeatedly. If `status` already pinpoints an authentication error on the right instance, you can address that layer and then verify. This workflow helps pick tools based on evidence rather than turning command execution into a mechanical ritual.

## 8. Realistic Scenario: Configuring a Database Integration

### Current State

The team just deployed configuration for a database. The dashboard has no new data.

### Step 1: Status

Find the exact instance. There are two possibilities:

- Does not appear: inspect configuration loading.
- Appears and errors: read the specific error category.

### Step 2: Configcheck

Suppose the configuration loaded yet the source host is still a test address. This explains why data does not belong to the expected production resource.

Fix it at the configuration management source, not just in a file copy that deployment tools overwrite.

### Step 3: Check

After applying through proper procedures, run a targeted check. If hitting a query permission error, inspect database-side account privileges. Do not grant full database admin privileges just to skip identifying required permissions.

### Step 4: Service Status

Confirm the service process picked up the expected configuration and scheduled checks no longer have blocking errors.

### Step 5: Datadog

Select the right site, organization, time range, host, and tags. Verify fresh data points, not just that the metric name appears in the catalog.

Only this constitutes evidence of completing the collection path per objective.

## 9. When the Issue Involves Logs or Traces

The three commands have different scopes depending on signal type.

### For Logs

Status and resolved configuration help confirm whether a log source is recognized. However, running a metrics check successfully does not prove the collector has read and sent log lines.

Generate a new log in an authorized test source, check log pipeline status, and locate the event at the destination.

### For Traces

Agent trace reception also depends on instrumentation and export from the application. A successful system check does not verify whether the SDK initialized or propagated context properly.

You need an instrumented test request and evidence from the corresponding stages.

### For Autodiscovery

In container environments, `configcheck` can display resolved configurations alongside container reference sources. This is useful for tying configurations to the right workloads. [Container Log Collection Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/log-collection/)

Do not merely confirm a configuration bearing the service name exists. Verify it is applied to the exact target container or object.

## 10. Conclusions to Avoid

| Current Evidence | Overreach Conclusion | More Appropriate Conclusion |
|---|---|---|
| YAML file exists | Agent is using that file | File exists; need to confirm configuration is picked up |
| Configcheck shows instance | Source is definitely reachable | Agent recognizes config; need to check execution |
| Manual check runs well | Service definitely runs fine on schedule | Test run succeeded; need to verify context and status |
| Status shows check OK | Data definitely reached the right dashboard | Collector is healthy; need to check sending path and query |
| One metric appears | All telemetry is working | That data type appears; other streams need separate verification |
| Nothing visible on dashboard | Agent is not collecting data | Need to inspect collection, sending, and viewing scope |

## 11. Targeted Practice Exercise

### Preparation

Use a practice host with an Agent and a check authorized for inspection. Record version, execution account, and start time. Do not alter production configuration to create errors for the exercise.

### Task 1: Read `status`

Record the check and instance of interest, status, run evidence, and errors if any. Do not copy full unfiltered output.

### Task 2: Compare with `configcheck`

Identify the configuration source, target source, and instance tags. Compare against the assigned design.

If they differ, document the differences before editing.

### Task 3: Run `check`

Execute one authorized run. Record results per instance and classify errors. Assess whether the manual account differs from the service account.

### Task 4: Verify After Changes

If changes are made within exercise scope, apply via management mechanisms and re-read status. Confirm fresh data in Datadog within the noted time range.

### Task 5: Write a Report

A short report should include:

```text
Source and instance:
Timestamp:
Expected configuration:
Configuration recognized by Agent:
Status result:
Check result:
Applied changes:
Fresh data evidence:
Remaining limitations:
```

Keep secrets out of reports. A configuration reference or error category usually suffices to explain without exposing credentials.

## 12. Knowledge Self-Check

1. Which three questions do `status`, `configcheck`, and `check` answer?
2. Why is `configcheck` more than just a YAML syntax checker?
3. How does an integration with multiple instances change how you read results?
4. If the edited file differs from the recognized configuration, which sources should you inspect?
5. Why can running as `root` mask errors experienced by the service account?
6. How does a successful check differ from data appearing in Datadog?
7. How do an Agent check and a service check differ in meaning?
8. When should an investigation shift from the collector to the sending path?
9. Why review `configcheck` output before sharing?
10. For logs or traces, what additional evidence is needed beyond a successful system check?

The value of these three commands lies in connecting configuration, execution, and status. When every conclusion is tied to the right kind of evidence, you can isolate collection errors and verify changes clearly.