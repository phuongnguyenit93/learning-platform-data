# Reading Agent Status and the Running Checks List

The Datadog Agent service is running yet dashboards show no new numbers. An integration appears in configuration yet is missing from the check list. A check has thousands of prior successful runs yet is failing on the latest run. To handle these situations, read status layer by layer instead of merely looking for the word “running.”

This lesson guides you through using Agent status output, identifying relevant checks and instances, distinguishing collection errors from forwarding errors, and verifying results in Datadog. This is a foundational step before relying on metrics, logs, APM traces, dashboards, and alerts to investigate systems.

Output snippets in this lesson are abbreviated for learning purposes and do not guarantee exact formatting across all versions. Section names and fields may vary by OS, Agent version, and enabled features.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish process status, check status, and end-to-end data status.
- Retrieve status information from the right host, container, or pod.
- Read the check list instance by instance.
- Interpret execution time, last successful run, run counts, and emitted data volume.
- Distinguish check execution errors from service checks emitted by an integration.
- Select the next inspection step based on evidence.
- Share diagnostic results without exposing secrets.

You should understand that the Agent collects data from sources and forwards it to Datadog. You do not need access to a production system to complete the exercises.

## 2. Three Different Questions Behind “Is the Agent Working?”

| Inspection Layer | Question | Appropriate Evidence | What It Does Not Prove |
| --- | --- | --- | --- |
| Process | Is the service or container running? | Process state, uptime | Whether required checks succeed |
| Collection | Is the check or pipeline receiving data? | Instance status, latest run, errors, and collected data | Whether data reached the target organization |
| End-to-end | Can users find data for the right source and time? | Fresh data in Datadog with right context | Whether all other streams are healthy |

An Agent can keep running while an integration fails to authenticate to a database. A check can collect successfully while the sending pipeline hits a network error. A pipeline can send successfully while the viewer is in the wrong organization or filtering the wrong environment.

Explicitly note which layer you are inspecting to avoid concluding beyond your evidence.

## 3. What Are a Check and an Instance?

### Check

A check is a task that collects from or tests a source according to the corresponding integration and configuration. It may read OS data, connect to a service, or query an endpoint.

Many checks are scheduled to run periodically. Thus, the “Running Checks” heading in status output should generally be understood as checks operated by the Collector, not that every check is executing simultaneously at the exact moment you read the output.

### Check Instance

An integration can be configured for multiple sources. Each corresponding source configuration can create a separate instance.

```text
Integration: database
├─ Instance A: read-only source
└─ Instance B: transaction-processing source
```

Instance A succeeding does not prove instance B succeeds. When investigating, identify the exact instance and associated tags or source information.

Do not stop at the top-level integration name. Expand each needed instance and inspect timestamps alongside recent errors.

### Three Easily Confused Types of “Check”

| Concept | Meaning |
| --- | --- |
| Integration check executed by the Agent | Task collecting from or testing a source |
| Service check emitted by an integration | A status signal type, e.g., whether a source is reachable |
| Monitor in Datadog | Condition evaluation mechanism detecting states requiring attention |

An integration can execute normally and emit an unhealthy service check because the target source has a problem. This differs from a check failing execution, such as being unable to read configuration or hitting an exception during collection.

## 4. Retrieving Status from the Right Agent

Before running commands, identify which Agent is responsible for the data source under investigation:

```text
Host / node:
Container / pod (if any):
Agent role:
Source or service to collect:
Target organization and site:
Time range to inspect:
```

When multiple nodes exist, checking any random Agent is insufficient. The source under review may sit on another node or be assigned to another runner in a check-distribution model.

### Example on Linux

On suitable deployments, you can run:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

`status` provides status information. `configcheck` helps inspect integration configurations recognized by the Agent. The two commands answer different questions: which configurations the Agent knows about, and how actual execution is going.

If the Agent is managed by systemd, service status can be viewed via:

```bash
sudo systemctl status datadog-agent
```

The service command does not replace check status information.

### Example on Windows

A common installation path can be invoked in PowerShell as follows:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

Use the exact path and privileges for the machine under inspection. Do not conclude the Agent is stopped solely because a command used the wrong path or lacked privileges to communicate with the Agent.

### Examples in Containers

```bash
docker exec <agent-container-name> agent status
```

Example with a Kubernetes pod:

```bash
kubectl exec -n <namespace> <agent-pod-name> -c agent -- agent status
```

Values inside `<...>` must be replaced with actual objects. Container names, executable invocations, and execution permissions depend on the deployment.

When a pod has multiple containers, select the right Agent container to inspect. The status of an auxiliary component does not automatically represent all components in the pod.

## 5. Read the Overview Before Opening Individual Checks

Overview details help confirm you are reading the right process and the right timestamp:

- Agent version and platform.
- Host or identity context.
- Agent start time and status capture time.
- Site or destination info as displayed by that version.
- Status of relevant components and pipelines.

### Why Does Start Time Matter?

Many counters accumulate from when the component started. An Agent that just restarted may show few runs and few data samples even if it had been operating for days before.

Do not directly compare two cumulative totals if the processes have different uptimes. When evaluating changes, use an appropriate time window and context.

### Why Is the Right Host Not Enough?

A host can run multiple workloads or multiple Agent components across different scopes. In container environments, displayed hostnames and actual collection locations must be understood per deployment config.

If data is missing for a source, match that source against the responsible instance and Agent rather than relying solely on a host name that looks right.

## 6. Reading an Instance in the Check List

Here is a simulated excerpt illustrating how to read it:

```text
Collector
=========
  Running Checks
  ==============
    example_database
      Instance ID: example_database:reader
      Total Runs: 120
      Last Execution Date: 2026-02-10 10:16:00 UTC
      Last Successful Execution Date: 2026-02-10 10:16:00 UTC
      Metric Samples: Last Run: 24
      Service Checks: Last Run: 1
```

You do not need to memorize exact field names character-for-character. Answer the following questions.

### Which Instance Is Being Described?

Check the instance ID and source context. An abbreviated name or ID may be hard to read; cross-check using relevant configuration without exposing credentials.

### Has the Check Run Yet?

Total runs helps distinguish an instance that has executed from a newly recognized configuration. However, a large total only reflects history within the counter's scope; it does not prove the latest run succeeded.

### Is the Last Execution Recent?

Compare the execution timestamp against the status capture time and expected interval. A check running on a long interval should not be judged like a check with a short interval.

If the Agent just started or a source was dynamically discovered, scheduling the check may take time. Do not impose a single universal “max wait” threshold across all integrations.

### Did the Last Successful Execution Keep Up with Execution?

If the two timestamps are close and there are no related errors, that is a good sign for execution. If the last execution is recent yet the last success is old, the check may still be running and failing.

### What Kind of Data Did the Latest Run Produce?

Metric samples, service checks, and other outputs must be understood per integration design. A check can legitimately emit status without emitting metrics in a valid scenario.

Do not treat `Last Run: 0` on a counter as an error in every case. Know the expected data types, source state, and configuration conditions.

## 7. Spotting a Current Error Amid a History of Successes

Second simulated excerpt:

```text
example_database
  Instance ID: example_database:writer
  Total Runs: 2400
  Last Execution Date: 2026-02-10 10:16:00 UTC
  Last Successful Execution Date: 2026-02-10 10:05:00 UTC
  Error: authentication failed
```

We can deduce:

- The check is still executing up to the latest interval.
- The last successful run is older than the current execution.
- There is an authentication error to investigate at the source this instance connects to.

We cannot yet conclude:

- The Datadog API key is definitely wrong.
- The entire integration across all instances is failing.
- The database service is down.
- Prior data was lost.

An authentication message may relate to the account used to connect to the source, not the credentials used to submit data to Datadog. Identify the failing stage before rotating secrets.

### Reading Warnings by Impact

A warning can indicate suboptimal config, a skipped condition, or a limit that might affect results. Do not ignore warnings just because no error appears; nor treat every warning as a critical outage.

Ask: does the warning drop needed data, alter collection scope, or affect interpretation? Base your next decision on that impact.

## 8. Using `configcheck` to Distinguish Unloaded Config from Execution Errors

An integration missing from status may not yet be recognized by the Agent or may not have executed yet. `configcheck` helps inspect which configurations the Agent knows about.

Inspection sequence:

1. Confirm the right Agent and right source.
2. Check whether the integration configuration is recognized.
3. If yes, identify the corresponding instance and execution status.
4. If no, inspect configuration source, syntax, location, or discovery mechanism.
5. Check configuration loading error messages if any.

### Configuration Can Come from Multiple Places

Depending on deployment, configuration can come from files, annotations, labels, templates, or other management mechanisms. A file existing on the host does not prove the Agent inside a container has been provided that file.

Similarly, a declared template does not mean discovery conditions matched the source. If integrations are dispatched to another runner, check the actual execution location.

### Recognized Config Does Not Prove the Source Is Reachable

An instance may load configuration cleanly yet fail DNS, connectivity, permissions, or authentication at runtime. This is the point to shift from configuration checks to checking access paths from the Agent process itself.

Do not test solely from an operator's personal workstation and conclude the Agent must be able to connect. The two environments may differ in network, proxy, account, and DNS.

## 9. Running a Check Manually When Needed to Isolate

Some deployments allow invoking a check to observe direct collection results:

```bash
sudo datadog-agent check <integration-name>
```

This is a syntax example; select an actual check name supported by your version and integration.

Unlike merely reading status, this command executes the check's collection activity. It can connect to the source, run queries, or generate extra load per integration design. Use only within an appropriate testing scope and avoid pointless repeated runs.

### What Can a Manual Check Help With?

- Surfacing errors when accessing the source.
- Viewing the types of data the check can produce.
- Testing a hypothesis after configuration changes.

### What Does It Not Prove?

- That the managed Agent process is reading the same configuration source or environment.
- That periodic scheduling is working.
- That the forwarder is sending data successfully.
- That data has appeared in the right organization.

After manual testing, return to the running Agent's status and confirm end-to-end results.

## 10. Reading Forwarding Separately from Collection

After a check succeeds, inspect the data sending pipeline. Depending on version and component, information may include submission transactions, errors, retries, queues, or related states.

There is no need to hunt for one fixed counter across every deployment. Identify:

- Are there ongoing forwarding errors?
- Are errors connectivity, authentication, endpoint, or data-processing related?
- Are retries or queued data increasing over time?
- Is fresh data actually arriving in Datadog?

A few past retries do not automatically prove the system is currently failing. A large historical count of successful sends does not prove the present is error-free either. Read counters alongside timestamps, latest errors, and fresh data.

### Check Succeeds Yet Metric Is Missing

Check step by step:

```text
Did the check create the expected metric?
        ↓
What are the metric's name and tags?
        ↓
Is the sending pipeline working?
        ↓
Are site and organization right?
        ↓
Does the viewer have the right permissions, time range, and filters?
```

Some integrations emit specific metrics conditionally. Not finding one metric name is insufficient to conclude the entire check is not running.

## 11. Logs and Traces Have Their Own Status

The integration check list is not an exhaustive list of every Agent data pipeline.

- Logs require checking source, read permissions or ingestion mechanism, processing, and forwarding.
- Traces require instrumentation, application-to-receiver path, and the APM forwarding stream.
- Process data or features using `system-probe` require checking their corresponding components.

A successful CPU check does not confirm the Trace Agent is receiving spans. Not seeing an integration check named “my-app” also does not prove application APM is broken; the two streams follow different models.

When reading status, locate the section or diagnostic tool matching the missing data type rather than drawing one conclusion for the entire Agent.

## 12. Scenario: One Integration with Two Instances

Suppose a database integration has two instances:

| Instance | Last Execution | Last Success | Illustrative Condition |
| --- | --- | --- | --- |
| `reader` | 10:16 UTC | 10:16 UTC | Fresh data arriving |
| `writer` | 10:16 UTC | 10:05 UTC | Source authentication error |

An aggregate dashboard still shows metrics from `reader`. Looking only at whether the integration name exists or whether a chart still has data can cause operators to miss the failure on `writer`.

### How to Isolate

1. Confirm which instance corresponds to the source needing observation.
2. Read the status of each instance and separate current failure from past success.
3. Check the secret or permissions used to access the `writer` source; do not arbitrarily change the Datadog API key.
4. After fixing, confirm a new successful timestamp appears on the expected interval.
5. Verify new metrics for the exact instance or tag in Datadog.
6. Check whether dashboards and alerts can surface missing data for an individual source.

If a dashboard continues displaying old values, understand how the chart queries and aggregates data. A value still visible on screen does not prove the source just sent new samples.

## 13. Collecting Reproducible Diagnostic Evidence

A concise record may include:

```text
Status capture timestamp and timezone:
Agent / host / pod:
Version:
Check and instance:
Recognized configuration source:
Expected interval (if known):

Last execution:
Last success:
Expected vs. actual data:
Redacted errors / warnings:
Sending pipeline status:

Organization / site checked:
Filters and time range searched:
Next hypothesis:
```

Do not include API keys, source connection passwords, tokens, or full sensitive payloads in reports. Review output before sharing because diagnostic data can expose hostnames, paths, or configurations unnecessary for the recipient.

When comparing before and after, keep the scope identical and note change timestamps. Do not compare one instance before a change against a different instance after a change and treat that as proof of recovery.

## 14. Interpretations to Avoid

- **“Service running means the Agent is completely healthy”:** only confirms the process layer.
- **“Check name is in the list so all instances are fine”:** inspect each instance individually.
- **“Total Runs is high so it is currently succeeding”:** check last execution, last success, and recent errors.
- **“No metrics means the check failed”:** know the data type and metric emission conditions.
- **“Authentication failed so change the Datadog API key”:** it may be authentication to the integration source.
- **“Manual check succeeded so the pipeline is complete”:** scheduled runs, forwarding, and end-to-end querying remain.
- **“Retries occurred so data is currently being lost”:** cross-check timestamps and current state.
- **“Another Agent works so this source is fine too”:** verify the exact Agent, network, and instance.

## 15. Conceptual Practice Exercise

You receive three pieces of information:

```text
The Agent has been running for 3 days.
Check X has a very large total run count.
The last execution just happened, yet the last successful run was 30 minutes ago.
```

A dashboard shows data for the same integration, though it is unclear from which instance.

Write an inspection plan:

1. What information is missing to pinpoint the failing source?
2. What should you read inside the instance status?
3. Which question does `configcheck` help answer?
4. When is a manual check run useful, and what are its limits?
5. How do you distinguish a source error from a Datadog submission error?
6. What data should you look at to confirm recovery?
7. What information would you redact before sharing results?

The exercise is complete when you do not use Agent uptime or total run count as proof of current success, identify the exact instance, and check fresh data in the target organization.

## 16. Self-Check

1. What are the three status layers to distinguish in this lesson?
2. Why should “Running Checks” not be read as all checks executing simultaneously?
3. How do check, instance, service check, and monitor differ?
4. Why inspect both last execution and last successful execution?
5. When metric samples equal 0, what else must you know before concluding an error?
6. What does appearing in `configcheck` prove, and what does it not prove?
7. Why inspect status on the exact node or runner?
8. If a check succeeds yet metrics do not appear, which stages may need checking?

Answer with evidence at each stage: process, configuration, execution, forwarding, and fresh data. Reading output this way turns a long status dump into an evidence-based next inspection step.