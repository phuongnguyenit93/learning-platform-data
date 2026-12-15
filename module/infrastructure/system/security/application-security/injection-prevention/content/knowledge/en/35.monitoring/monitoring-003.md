# Command execution alert: monitoring and alerting abnormal command execution to detect injection

> **Chapter:** Monitoring  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Focus:** Command execution alert — designing signals, detection rules, alerts, and response procedures when an application or workload executes unintended processes/commands. The content focuses on **OS command injection**, while connecting to SQL/NoSQL, LDAP, XPath, template, XSS, and prompt injection in that untrusted data can cross multiple layers and lead to an execution operation.  
> **Boundary:** Alerting supports **detection and response**; it does not replace prevention via safe APIs, context-aware input validation, authorization, least privilege, and network controls.

## Learning objectives

After this lesson, you will be able to:

1. Explain how a command execution alert differs from a **preventive control**, **process audit**, **application log**, **EDR detection**, and **incident**.
2. Identify command/process monitoring sources on Linux, Windows, containers/Kubernetes, and at application process-invocation APIs.
3. Propose an event schema centered on **executable, parent process, selective argv, service identity, host/container, policy decision, and request/trace correlation** without leaking secrets.
4. Design high-confidence signals: web services prohibited from spawning shells; out-of-allowlist executables/command templates; anomalies in parent-child relationships, users, working directories, frequency, and follow-up network activity.
5. Distinguish **detection intent** from easily bypassed string signatures; understand false positives, false negatives, sampling, telemetry gaps, and attacker control.
6. Write an example policy wrapper and event logger in `Node.js`, illustrate detection rules in Sigma-style and PromQL, and understand assumptions requiring tuning for production.
7. Establish severity, correlation, deduplication, routing, escalation, containment, and forensics without harmful unintended automation.
8. Build a test matrix with safe process simulators/fixtures, negative tests, Linux/Windows/container validation, and operational checklists.

## 1. What is a command execution alert?

A **command execution alert** is a contextual notification generated when a system observes command or process execution that is **suspicious relative to permitted functions and policies**. A useful alert answers:

- **What happened?** Was a process spawned, a shell API invoked, or an execution attempt blocked by policy?
- **Where?** Service, host, container, pod, deployment version, environment, and workload identity.
- **Who/what triggered it?** Parent process, service account, request/trace, or job ID if reliably linkable.
- **Why is it anomalous?** Non-policy executable, shell spawned by an HTTP worker, spike in frequency, unusual working directory, or abnormally high privileges.
- **What consequences occurred?** Attempt denied before spawn, process actually ran, suspicious child/network connection, exit status, or modified resources.
- **What needs to be done?** Verify source, scope, urgency, assigned responder, and risk-containment actions.

Do not treat **every new process** as an incident: web servers, image processors, build workers, backups, cron jobs, job queues, and operational tooling legitimately run processes. Conversely, a successfully launched process **may not** generate an alert if sensors or correlation are missing.

### 1.1. Scenario example

A thumbnail-generation API is only allowed to invoke a single image-processing executable at a fixed path. The system observes the HTTP worker attempting to launch a **shell interpreter** outside the allowlist, or invoking an executable from an unexpected location.

What needs verification is not merely whether the command line contains `;`, `|`, or `&&`. An `&` character can appear in a valid filename, and an attacker can use techniques without familiar metacharacters. **A stronger signal** is: a service with an explicit contract of “never spawns a shell” produced a **process creation event** violating that contract.

### 1.2. Monitoring is not prevention

| Layer | Question | Mechanism |
|---|---|---|
| Prevention | Is data allowed to choose executable/arguments/capabilities? | Fixed executable, separated argv, `shell=false`, option allowlists, least privilege |
| Validation | Does input match business grammar? | ID/enum/path/size constraints, authz |
| Runtime enforcement | Is the workload allowed to spawn this process? | OS/container isolation, seccomp/AppArmor/SELinux/Windows application control where appropriate |
| Telemetry | Which processes/attempts occurred? | API wrapper events, OS process creation logs, EDR/eBPF/audit |
| Detection | Which events violate baseline/policy? | Context-aware rules, thresholds, correlation |
| Alerting | Who needs to respond and when? | Severity, routing, dedupe, SLA, runbook |
| Response | How to stop spread and verify impact? | Triage, isolate, rotate scoped secrets, incident handling |
| QA | Do policies/detections work? | Safe tests, replay fixtures, coverage/latency metrics |

**Invariant:** a good alert never legitimizes designs that let clients control shells. If a command API is unsafe, fix the **root cause** rather than merely turning up monitoring sensitivity.

## 2. Threat model: path from untrusted data to commands

An execution path typically involves:

```mermaid
flowchart TD
    A["Untrusted request / file / webhook / queue"] --> B["Controller / worker"]
    B --> C{"How does code use the data?"}
    C -->|"Data enters safe API"| D["Fixed executable + argv"]
    C -->|"Concatenated into command source"| E["Shell or string-evaluating interpreter"]
    C -->|"Selects executable/options against policy"| F["Unexpected capability"]
    E --> G["Process creation / side effects"]
    F --> G
    D --> H["Legitimate process"]
    G --> I["Process telemetry + app trace"]
    H --> I
    I --> J["Policy + correlation + detection"]
    J --> K["Actionable alert"]
```

### 2.1. Legitimate command execution

For example, a batch job runs a fixed PDF converter program with arguments in a controlled format:

```text
Service: document-worker
Executable: /opt/approved/bin/converter
Arguments: ["--input", "<internal-file-id>", "--output", "<server-output-path>"]
Caller: asynchronous job authorized by application
```

This is an **illustrative pattern**, not an actual command to run. It still requires checks on tool options, path handling, and resource quotas, yet it fits within the *expected process profile* of `document-worker`.

### 2.2. Anomalous command execution

A REST service `profile-api` is designed **never** to invoke processes. If the process monitor detects `profile-api → shell`, that is a high-priority signal even if the command line is redacted or the attacker payload is unknown.

### 2.3. Not only direct requests

Input sources can include:

- HTTP query/body/path and cookies/headers.
- User-submitted data persisted in the database (second-order injection).
- Queue messages/events, webhooks, CSV/JSON/XML imports.
- Filenames/paths and metadata from external APIs.
- Template expressions, dynamic code runners, or plugin hooks.
- Unintended content passed into agent/tool execution.

**Request IDs may be absent** if a process starts from a background task minutes after ingestion. In that case, use system-generated job IDs, original event IDs, and data lineage—never fabricate a link claiming “this process definitely belongs to request X” without evidence.

### 2.4. Command execution alerts do not cover all injections

SQL injection can remain entirely inside the DB process **without spawning an OS child process**. XSS runs in the browser; prompt injection can affect an LLM tool workflow; template injection can execute inside the application process itself. Therefore:

- **Command execution alerts** complement—never replace—query audits, DOM/XSS telemetry, safe parser checks, and prompt/tool authorization.
- Never claim “no process alerts = no injection”.
- Focus on **OS-level capabilities** genuinely observable via these sources.

## 3. Clearly distinguish “execution attempt”, “spawn”, and “observed process”

Three event classes are often conflated:

| Event type | Common source | Meaning |
|---|---|---|
| `execution_requested` | Wrapper API prior to process spawn | Code requested command execution; may still be blocked |
| `execution_denied` | Policy gate or OS enforcement | Request rejected by policy |
| `process_created` / `exec_success` | OS/EDR/audit runtime | OS recorded process creation or program exec |
| `process_exited` | OS/child process callback | Process ended; exit code/signal |
| `process_network_connection` | Network/EDR correlation | Process made outbound/inbound connection, if telemetry supports it |
| `suspicious_execution_alert` | Detection pipeline | Rule decided to alert based on one or more events |

### 3.1. Why distinguish them?

A wrapper may **log an attempt and deny it before spawning**. Alert severity may be high because input tried to violate policy, but you must never state “a shell executed successfully”.

Conversely, an OS event may record a created process without knowing which request triggered it. Never assign `tenantId` or `userId` purely from close timestamps; require **correlation with reliable confidence and provenance**.

### 3.2. What monitoring can miss

- In-process `eval` or dynamic language execution that spawns no OS child.
- Process sensors installed after an incident occurred.
- Dropped kernel/EDR logs, sampling, buffer overflows, or disabled sensors.
- Short-lived processes starting/exiting rapidly, PID reuse, or parent processes exiting before collection.
- Container metadata attached after the process event, missing pod/deployment context.
- Command interpreters launched under a renamed binary or tools allowing internal execution without spawning a shell.
- Processes started before tracing context attached to a job.

**Telemetry coverage** must be measured and monitored like a security feature, never assumed complete.

## 4. Telemetry sources for command execution alerts

### 4.1. In-application instrumentation

A shared wrapper around `spawn`/`execFile`/`subprocess.run`/`ProcessBuilder` can record:

- Service, operation name, approved executable ID/template.
- System-generated Request ID/job ID/trace ID.
- `allowed`/`denied` outcome and reason.
- Start/end/exit code, timeout, limit exceeded.
- Invocation counts and execution duration.

**Pros:** rich business context, early blocking capability, visibility into policy decisions.

**Cons:** bypassed if a developer calls another process API, a dependency spawns directly, code is compromised, or processes run outside the app. Independent **OS-level observation** is therefore necessary.

### 4.2. Linux: audit, eBPF, and process monitoring

Common sources:

- **Linux audit framework** when configured to record relevant syscalls/process events, e.g., exec transitions.
- **eBPF-based process sensors** or runtime security agents tracking `execve`/process lifecycles.
- EDR/host telemetry agents.
- Application/systemd/service journal logs, adding context without replacing syscall/process auditing.

Technical note: no single `auditd` configuration, eBPF hook, or agent is complete by default across every kernel, container, or permission setup. Syscalls, namespaces, PIDs, capture limits, and event schemas vary by product. **Test on the exact target kernel/runtime**.

### 4.3. Windows: process creation and PowerShell telemetry

On Windows, you can use:

- Windows Security **Event ID 4688** (*A new process has been created*) when **Audit Process Creation** is enabled; logging the command line depends on a separate audit setting.
- **Sysmon Event ID 1** (*Process Create*) when Sysmon is properly installed/configured, typically with richer process metadata.
- PowerShell logging such as **Script Block Logging Event ID 4104** when enabled and collected, providing partial script-level visibility.
- EDR sensor metadata, application-control events, and process history depending on deployment.

**Verify logging enablement, collection policies, retention, and privacy.** Never assume seeing `4688` guarantees full command lines, or that `4104` lists every shell execution; they depend on policy and do not replace process observation.

### 4.4. Containers and Kubernetes

For containerized workloads, link:

```text
host/pod process event
  → container ID
  → pod UID / namespace
  → workload/deployment
  → image digest / service identity
  → node / environment / release
```

Sources like Kubernetes API audit logs record **Kubernetes API requests** (such as operations involving `pods/exec`) but **do not replace host/container process creation telemetry**. Processes can spawn inside containers without any Kubernetes `pods/exec` API call.

Conversely, an operator running legitimate `kubectl exec` may spawn unusual processes in a pod; correlating with cluster API audit/authorization and change records reduces false positives, though you must never blindly allowlist every “admin” session.

### 4.5. Cloud/serverless runtimes

Some serverless platforms restrict visibility into OS process events or block spawning at the runtime. In those environments, prioritize:

- Instrumentation at application/process APIs.
- Runtime policy/configuration events.
- Provider security logs where available and appropriate.
- Network egress/side-effect monitoring.
- Testing which events sensors can actually observe.

**Never assume an EDR/eBPF feature is available on every managed platform.** Where process-level visibility is absent, document the blind spot and emphasize stronger preventive controls.

## 5. Minimal event model: investigable with minimal secret exposure

A high-quality event should be normalized with clear provenance.

| Field | Role | Privacy/integrity caveat |
|---|---|---|
| `event.timestamp` | Time observed by sensor | Clock skew, timezone, precision |
| `event.kind` | `requested`, `denied`, `started`, `exited` | Do not mix attempts with successes |
| `service.name` | Responsible service | Infrastructure-determined record |
| `deployment.environment` | Prod/staging/dev | Never taken from client |
| `host.id` / `container.id` / `pod.uid` | Runtime location | Platform-supplied IDs |
| `process.executable` | Observed binary path/name | Do not treat basename as immutable identity |
| `process.entity_id` | Stable process identity if supported | Better than standalone PID |
| `process.pid`, `process.parent_pid` | Process relationship | PID reuse, namespaces |
| `process.parent.executable` | What launched the process | May be lost if parent exits early |
| `process.argv_redacted` | Partial args for investigation | Can contain passwords, tokens, PII |
| `process.command_template_id` | Approved operation/template | App-assigned, never client-chosen |
| `user/actor.id` | Verified service/user context | Never inferred from user-controlled headers |
| `trace.id`, `request.id`, `job.id` | Correlation | Scoped appropriately; no fabricated links |
| `policy.id/version/decision` | Rule and decision at boundary | Enables drift review |
| `exit.status` | Process termination | Does not prove command had no side effects |
| `rule.id`, `rule.version` | Detection provenance | Used for tuning/rollback |
| `event.ingest_time` | When pipeline received event | Measures latency/drops; do not confuse with occurrence |

### 5.1. Illustrative redacted event

```json
{
  "event": {
    "kind": "execution_denied",
    "timestamp": "2026-11-30T08:00:00Z"
  },
  "service": {
    "name": "image-api",
    "environment": "production"
  },
  "workload": {
    "identity": "svc:image-api",
    "container_id": "container-example"
  },
  "process": {
    "requested_executable_id": "shell",
    "command_template_id": "unapproved",
    "args_logged": false
  },
  "trace": {
    "id": "trace-example"
  },
  "policy": {
    "id": "image-api-process-v3",
    "decision": "denied",
    "reason_code": "UNEXPECTED_EXECUTABLE"
  }
}
```

These timestamps/IDs are **illustrative data**. This event states a request was **denied**, not that a shell ran. If an OS sensor records a process actually created, it requires a **separate** `process_created` event and a correlation rule.

### 5.2. Restrict logging raw command lines

`argv` or command lines can contain:

- Passwords, API keys, session tokens.
- Access URLs with signed query parameters.
- Customer names, emails, file paths containing PII.
- SQL snippets, internal secrets.
- Direct request inputs.

Prefer **template IDs, executable allowlist IDs, option names/argc, exit codes, redaction, and bounded hashing** where suitable. If the organization decides to collect raw args for incident forensics, enforce strict authorization, short retention, encryption, and sensitive-data handling; never put raw argv into Prometheus labels or public alert messages.

### 5.3. Never trust client-declared metadata

A client-sent HTTP `X-Request-Id` header can collide or be spoofed. Gateways should generate/validate request IDs per organizational rules; W3C span/trace headers have separate trust boundaries. Actor identity must be server-authenticated; never copy a `userId` from request JSON into a security event as truth.

### 5.4. Retention rules and threat model

Telemetry retention rules must follow data classification:

- Aggregated metrics kept longer if free of PII.
- Process event metadata retained for triage per retention and access controls.
- Raw command lines (if collected) treated as sensitive data with restricted viewers.
- Forensic exports governed by chain-of-custody, integrity/hashes, retention limits, and policy-compliant deletion.

**Do not “log everything” hoping for better alerts**: excessive data causes secret leaks, higher costs, and alert fatigue.


## 6. Define baselines and command policies before writing rules

A detection only makes sense if you know **what the service is allowed to do**. If operations does not know which binaries an image worker needs, a rule saying “any child process is anomalous” will generate heavy false positives.

### 6.1. Process execution inventory

For each service/workload, document:

| Attribute | Questions to answer |
|---|---|
| Purpose | Why does the workload need to execute processes? |
| Executable | Which exact binaries are required? Path, package/image digest, publisher? |
| Execution API | `spawn`/`execFile`, `subprocess.run`, `ProcessBuilder`, or framework runner? |
| Shell | Is there any valid case needing a shell? If not, forbid by policy. |
| Arguments | Which options are fixed, and which selections are allowlisted? |
| Input | Which values come from requests, queues, or file metadata? |
| Identity | Under which user/service account does the process run? |
| Runtime | Which host/container image/namespace? |
| Cardinality | Normal frequency, batch peaks, concurrency? |
| Side effects | File system, network, DB, object store, child processes? |
| Owner | Which team owns alert triage? |
| Rollout | Do executable/profile changes go through change review? |

**A good baseline is an intentional specification**, not just auto-learned history. If a workload is already compromised during baseline learning, the system will “learn” unauthorized behavior as normal.

### 6.2. Tiering by workload type

| Workload | Assumed policy | Priority signal |
|---|---|---|
| `profile-api` (pure CRUD) | No process spawning | **Any process execution** from this service warrants investigation |
| `image-worker` | Only approved image encoder/decoder | Shell/utility outside template or executable |
| `document-worker` | Approved converter, bounded arguments | Interpreter, compiler, new tool, unexpected path |
| `build-runner` | Many legitimate processes | Identity, build job attestation, project/workspace scope, egress |
| `admin-maintenance` | Intentional legitimate process execution | Change ticket, access approval, host/pod, time window |
| `batch-etl` | Periodic scripts/CLIs | Deviation in executable, user, schedule, arguments/cost |
| `serverless-fn` | Spawning typically restricted | Unusual attempts, runtime policy events, egress |

These names are illustrative. There is no universal rule that “every shell is an attack”: a CI builder invokes shells constantly, while for a request-serving worker that never needs a shell, even one invocation can be critical.

### 6.3. Baselines must be versioned

A legitimate release may add an approved executable or alter a path. Exceptions should bind to:

- Specific service/workload identity.
- Binary identity/path/hash or template ID.
- Environment and host/container scope.
- Approver, rationale, and expiry/TTL.
- Rule version and change record.

**Never create an organization-wide allowlist** just because one service needs a tool. Overbroad rule exceptions create permanent blind spots.

## 7. Detection signals: from strong to weak

### 7.1. High confidence: process prohibited by contract

Examples:

- A service with policy `process_spawn: none` shows a child process in OS telemetry.
- API process wrapper records `execution_denied: UNEXPECTED_EXECUTABLE` with actor/request context.
- A process executes under a service identity with an executable absent from the explicit allowlist.
- An application worker spawns a shell interpreter despite a no-shell contract.

**Why strong?** Rules rely on **approved policy violations**, not brittle command-line string matching prone to false positives.

However, deployment mistakes or un-updated baselines can also trigger them. Alerts still require triage before declaring an incident; never assume every alert is a compromise.

### 7.2. Medium confidence: unusual parent-child relationship

Signal:

```text
request-serving process
  → unexpected shell/interpreter
  → optional additional child process
```

Evaluate parent process identity, host, workload, deployment, change windows, and expected behavior. A shell spawned by a CI runner means something very different from a shell spawned by `profile-api`.

### 7.3. Medium/low confidence: command-line patterns

Can detect:

- Options passing a command string to an interpreter instead of an approved file/script.
- Execution of encoded/obfuscated content outside expected workflows.
- Utilities invoked to spawn processes, read sensitive configs, or open unexpected connections.
- Unusual invocations of tools absent from the approved process tree.

However, patterns typically:

- Are easily evaded via syntax variants, aliases, or alternative interpreters.
- Suffer false positives during maintenance/debugging/builds.
- Risk exposing secrets if raw arguments must be retained.
- Depend on OS, shell, locale, and collector normalization.

**Use patterns as a secondary layer**, not a replacement for policy-based detection, and never publish full payloads in alerts.

### 7.4. Behavioral signals and chain correlation

Signals grow more urgent when combined:

1. An endpoint sees unusual request inputs or validation error spikes.
2. A worker runs an out-of-baseline process in the same trace/job context.
3. The child process spawns further descendants, reads sensitive files, or opens out-of-policy network connections.
4. The alert occurs under a service account with access to secrets or production data.

Not all evidence always shares a trace ID. Use a correlation model with explicit **confidence levels**:

- **Direct:** wrapper event and process event share stable process entity IDs/trace propagation.
- **Strong:** same container/service, parent-child chain, tight time proximity, and trusted event provenance.
- **Weak:** timestamp/host proximity only; never attribute a specific actor.

### 7.5. Exit codes do not determine safety

A process exiting with code 1 may already have caused side effects before failing. A command rejected by a wrapper before spawning carries an entirely different risk profile from one that actually launched.

Never use the rule:

```text
exit_code != 0  => incident
exit_code == 0  => safe
```

Exit code is simply **one attribute** of an observation.

## 8. Auditable alert rules

For a rule to be maintainable long-term, document:

- Stable versioned ID, e.g., `DET-CMD-001`.
- Detection intent/use case.
- Conditions in explicit schema fields.
- Data sources and assumptions.
- Service scope, environment, and exclusions.
- Severity, routing, and dedupe window.
- Expected false positives and suppression policy.
- Positive/negative testing procedures.
- Playbook link, owner, and rollback steps.
- Telemetry coverage/health dependencies.

### 8.1. Rule A — Service prohibited from spawning processes

**Intent:** a pure HTTP/DB API must not spawn OS processes.

```text
IF event.kind == "process_created"
AND service.name IN ["profile-api", "catalog-api"]
AND environment == "production"
THEN create HIGH alert
     group by service.name + container.id + rule.id
```

This is **pseudocode**. Running it in practice requires mapping process telemetry accurately to workload identity; never treat a self-reported process name on the command line as a trusted `service.name`.

### 8.2. Rule B — Process wrapper denies executable

```text
IF event.kind == "execution_denied"
AND policy.reason_code == "UNEXPECTED_EXECUTABLE"
AND environment == "production"
THEN alert HIGH
     unless approved temporary exception matches exact workload
```

This alert describes a **blocked attempt** and must never be reworded as “process was executed”. If malicious input was denied at runtime, investigate the source and verify the wrapper/boundary remains intact.

### 8.3. Rule C — Executable outside profile

```text
IF process_created == true
AND approved_exec_profile(service, image_digest, executable_id) == false
THEN alert MEDIUM/HIGH depending on workload
```

Define `executable_id` reliably (path + binary identity/package/image metadata where available), not basename alone. A binary at an approved path whose contents were replaced is dangerous; image signing/file integrity and runtime enforcement add defense.

### 8.4. Rule D — Anomalous burst

```text
IF app_process_spawn_denied_count(service, 5 minutes)
   > threshold_for_service
THEN alert anomaly / possible probing
```

Even one denied attempt warrants immediate alerting if a service rarely runs processes. A build service may need higher thresholds and extra dimensions like actor/workload. **Thresholds must reflect baseline and risk**, not a single default across all services.

### 8.5. Rule E — Process + out-of-policy egress

```text
unexpected_child_process
AND outbound_connection_to_unapproved_destination
WITHIN short correlation window
AND stable process/container identity matches
=> critical triage candidate
```

Not every network connection is exfiltration. Check DNS/IP/port, service purpose, expected dependencies, proxy policies, and provenance. Without sufficient telemetry, do not inflate severity merely by guessing destination addresses.

### 8.6. Rule F — Process created via interactive container access

```text
container_process_created
AND optional Kubernetes API audit:
    pods/exec request by actor X
AND change approval NOT observed
=> investigate interactive access
```

A process inside a container **does not necessarily** originate from `kubectl exec`, and a Kubernetes API event **does not prove** the specific process launched successfully. Both sources complement each other; distinguish authz, audit, and actual creation.

### 8.7. Rule G — Sensor health degraded

```text
IF expected process telemetry rate stops
OR collector backlog/dropped_events exceeds threshold
OR last_successful_event_age exceeds SLO
THEN alert "DETECTION_COVERAGE_GAP"
```

This is a **blind-spot alert**, not confirmation of command injection. Still, for production security monitoring, sensor loss is a top-priority fix: “zero process alerts” is meaningless if the source is offline.

## 9. Sigma-style detection: illustrating abnormal parent-child relationships

Sigma expresses event-search rules against a schema mapped to a SIEM backend. The example below is **educational**, assuming the pipeline maps executable and parent process names properly; **it is not guaranteed to run unchanged on every SIEM**.

```yaml
title: Unexpected Shell Child Of Request Serving Workload
id: 47bfb88c-62c2-4e87-8c6c-30ec9c3f0b18
status: experimental
description: >
  Detect a shell created by an application worker whose
  approved execution profile forbids spawning shells.
logsource:
  category: process_creation
detection:
  selection_parent:
    ParentImage|endswith:
      - '/profile-api'
      - '\profile-api.exe'
  selection_child_unix:
    Image|endswith:
      - '/sh'
      - '/bash'
  selection_child_windows:
    Image|endswith:
      - '\cmd.exe'
      - '\powershell.exe'
      - '\pwsh.exe'
  condition: selection_parent and
    (selection_child_unix or selection_child_windows)
fields:
  - Image
  - ParentImage
  - ProcessId
  - ParentProcessId
  - User
falsepositives:
  - Diagnostic or deployment operations not yet in the baseline
level: high
tags:
  - attack.execution
```

### 9.1. Rule limitations and tuning requirements

- `ParentImage|endswith` is a **heuristic**, not an image digest or workload identity check; it can misidentify similarly named binaries.
- In containers, `ParentImage` is often the interpreter/runtime process (e.g., `node`) rather than the custom service name. Rules must map to the **actual process tree** and container service metadata.
- The shell list is incomplete; attackers and legitimate programs can use other tools.
- `Image` and `ParentImage` may not exist in every collector or mapping.
- On Windows, path separators/Unicode normalization and process identity require testing on real sources.
- The Sigma rule omits tenant, route, signed deploy, policy exceptions, and correlation; SIEM correlation must supplement it.
- Before production, convert into **service/workload-specific policy rules** and test fixtures per OS.

**Never treat “deploying a Sigma YAML” as finishing detection engineering.** Data onboarding, tuning, alert routing, coverage tests, and runbooks are all required.

## 10. Prometheus/PromQL: alerting from policy wrapper metrics

An application wrapper can export a **counter** by reason/result, for example:

```text
app_process_spawn_attempts_total{
  service="image-api",
  environment="production",
  decision="denied",
  reason="UNEXPECTED_EXECUTABLE"
}
```

These are **illustrative metric and label names**, not built-in system metrics.

### 10.1. Alert on any policy-denied attempt in a short window

```yaml
groups:
  - name: process-execution-security
    rules:
      - alert: UnexpectedProcessExecutionDenied
        expr: |
          sum by (service, environment) (
            increase(app_process_spawn_attempts_total{
              environment="production",
              decision="denied",
              reason="UNEXPECTED_EXECUTABLE"
            }[5m])
          ) > 0
        for: 0m
        labels:
          severity: high
          team: security
        annotations:
          summary: "Unexpected executable was denied by process policy"
          description: >
            Investigate service-level process attempts, trace/job
            linkage and relevant host telemetry. This is a DENIED
            attempt, not evidence the process ran.
```

**Explanation:**

- The counter increments per attempt; `increase(metric[5m])` estimates the increase over 5 minutes using Prometheus sample extrapolation.
- Group by `service` and `environment`; never put `argv`, `query`, `userId`, or `traceId` in labels.
- `> 0` fits when even a single executable policy violation is abnormal. If bootstrap noise exists, use scoped conditional suppression and runbooks rather than abandoning alerts indefinitely.
- `for: 0m` means no extra pending duration once evaluated; alerts still depend on scrape/evaluation intervals and the rules engine.
- If the agent/exporter drops metrics, this expression may return nothing. Add a **separate up/telemetry-health alert**.

### 10.2. Sensor coverage alert

Suppose monitoring teams define a metric `process_sensor_healthy`:

```yaml
- alert: ProcessSensorUnhealthy
  expr: |
    process_sensor_healthy{environment="production"} == 0
  for: 5m
  labels:
    severity: medium
  annotations:
    summary: "Process telemetry sensor is unhealthy"
```

A failure where the **sensor goes down and the series disappears** will not be caught by `== 0` alone. Add `absent`/inventory-based checks or synthetic heartbeats depending on architecture. Never treat missing metrics as passing coverage.

### 10.3. Never use raw commands as Prometheus labels

Labels like `command_line`, `request_id`, or `input_value` explode cardinality, inflate costs, and leak secrets. Use enums/approved IDs; keep richer details in restricted event stores with TTLs and access control.

### 10.4. Counting attempts does not tell you how many processes actually ran

`app_process_spawn_attempts_total{decision="denied"}` measures the wrapper's **policy decision**. Actual OS-created processes must come from an **OS sensor**, or a `process_started` metric with explicit semantics. Never merge the two numbers to report “x successful command injections”.


## 11. Instrumentation at process-spawning code: enforcing while observing

Applications should minimize spawning OS processes. When strictly required by business logic, use process APIs that **separate executable and arguments**, pin the executable, and constrain arguments. Instrumentation here serves two goals:

1. **Prevention:** reject out-of-allowlist operations before invoking the OS.
2. **Observability:** record attempt/decision/start/failure with trusted provenance, without logging raw user inputs.

### 11.1. Anti-pattern: concatenating shell commands

```js
import { exec } from "node:child_process";

// UNSAFE: user-selected parameter becomes part of shell source.
exec("convert-tool --input " + userProvidedPath);
```

The risk is not any single character, but that **the entire string is interpreted by a shell**. Passing a shell command string while trying to blacklist `;`/`|`/`&` cannot replace structural isolation.

### 11.2. TypeScript example: fixed operation and audit events

The sample below illustrates structure for an **internal document conversion job**. It is not a production-complete library. Paths, binary names, and service names are illustrative; production requires proper file paths, permissions, container isolation, and output limits.

```ts
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";

type ApprovedOperation = "convert-preview";

type ProcessAudit = {
  event: "execution_denied" | "execution_requested" |
         "process_started" | "process_failed" | "process_exited";
  attemptId: string;
  operation: string;
  service: string;
  reason?: string;
  childPid?: number;
  exitCode?: number | null;
};

function audit(event: ProcessAudit) {
  // In production, send to a structured logger/event pipeline;
  // never log raw argv, PII, or secrets by default.
  console.info(JSON.stringify(event));
}

const APPROVED = new Map<ApprovedOperation, {
  executable: string;
  argsForId: (id: string) => string[];
}>([
  ["convert-preview", {
    executable: "/opt/approved/bin/converter",
    argsForId: (id: string) => [
      "--input-id", id,
      "--output-mode", "preview",
    ],
  }],
]);

function validateInternalId(raw: string): string {
  // Illustrative grammar for an internal opaque ID.
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(raw)) {
    throw new Error("INVALID_INTERNAL_ID");
  }
  return raw;
}

export function runApprovedOperation(
  operation: ApprovedOperation,
  inputId: string
): Promise<void> {
  const attemptId = randomUUID();
  const definition = APPROVED.get(operation);

  if (!definition) {
    audit({
      event: "execution_denied",
      attemptId, operation,
      service: "document-worker",
      reason: "UNAPPROVED_OPERATION",
    });
    return Promise.reject(new Error("UNAPPROVED_OPERATION"));
  }

  let validatedId: string;
  try {
    validatedId = validateInternalId(inputId);
  } catch {
    audit({
      event: "execution_denied",
      attemptId, operation,
      service: "document-worker",
      reason: "INVALID_INTERNAL_ID",
    });
    return Promise.reject(new Error("INVALID_INTERNAL_ID"));
  }

  audit({
    event: "execution_requested",
    attemptId, operation,
    service: "document-worker",
  });

  return new Promise((resolve, reject) => {
    const child = spawn(
      definition.executable,
      definition.argsForId(validatedId),
      {
        shell: false,
        cwd: "/var/empty",
        stdio: "ignore",
        timeout: 30_000,
        windowsHide: true,
      }
    );

    child.once("spawn", () => audit({
      event: "process_started",
      attemptId, operation,
      service: "document-worker",
      childPid: child.pid,
    }));

    child.once("error", () => {
      audit({
        event: "process_failed",
        attemptId, operation,
        service: "document-worker",
        reason: "PROCESS_START_OR_RUNTIME_ERROR",
      });
      reject(new Error("PROCESS_FAILED"));
    });

    child.once("close", (code, signal) => {
      audit({
        event: "process_exited",
        attemptId, operation,
        service: "document-worker",
        exitCode: code,
        reason: signal ? "PROCESS_TERMINATED_BY_SIGNAL" : undefined,
      });

      if (code === 0) resolve();
      else reject(new Error("PROCESS_FAILED"));
    });
  });
}
```

### 11.3. Guarantees and limitations of the pattern

- `ApprovedOperation` restricts operations at compile time, yet runtime `APPROVED.get` checks remain necessary when JavaScript receives values from any source.
- The binary path is **fixed**, `shell:false`, and arguments are separated; there is no raw command string.
- `validateInternalId` constrains IDs to the defined grammar instead of trying to use URL/HTML escaping as a shell sanitizer.
- `stdio:"ignore"` lowers the risk of logging sensitive output, though it may not suit jobs needing output; if capturing output, enforce size/redaction limits.
- `timeout` is a Node child-process limit; verify behavior if the process spawns grandchildren or ignores termination. Use OS/container cgroup/resource limits and proper cancellation.
- `cwd:"/var/empty"` is merely an illustrative fixed path, **not proof of sandboxing** or filesystem isolation.
- The `spawn` event provides PID when created; `error`/`close` must resolve/reject **exactly once** in a real implementation. This short sample illustrates the pattern without handling all race/cleanup/cancellation cases.
- `console.info` in the demo does not replace an event transport with backpressure, integrity, retention, and monitoring health.
- **The wrapper cannot stop another dependency from calling process APIs directly.** OS/container enforcement and external process telemetry are required to catch paths bypassing the wrapper.
- Arguments with special characters **do not go through a shell**, yet **option injection** remains possible if the app lets input control executable options. Arguments therefore also need domain/option allowlists.
- If `converter` processes untrusted files, enforce separate sandboxing, decoder hardening, and file/CPU/memory/time limits; `shell:false` does not fix bugs inside `converter`.

### 11.4. Do not put raw input into `reason`

A bad error event:

```json
{
  "event": "execution_denied",
  "reason": "user requested: <entire command string>"
}
```

If input contains secrets, newlines, terminal control sequences, or long payloads, logs can suffer leaks/injection or inflated costs.

A better event:

```json
{
  "event": "execution_denied",
  "reason": "UNAPPROVED_OPERATION",
  "operation": "unknown",
  "args_logged": false
}
```

If raw forensic evidence is needed, collect it through a **restricted channel** with field-level access, redaction, retention, and explicit activation criteria.

### 11.5. Do not attach arbitrary user identities

In an asynchronous worker, `inputId` does not prove the actor. If a job carries an `actorId`, verify it was attached by a trusted producer with ownership/resource authorization and workflow identity. Never let clients write `traceId`/`actorId` into process audits as authenticated facts.

## 12. Python and Java: safe APIs still need telemetry

### 12.1. Python: argument vectors, not shell concatenation

```python
import subprocess

def run_approved_converter(input_id: str) -> None:
    if not input_id or len(input_id) > 64:
        raise ValueError("INVALID_INPUT_ID")

    if not all(c.isascii() and
               (c.isalnum() or c in "_-") for c in input_id):
        raise ValueError("INVALID_INPUT_ID")

    # Production: structured audit of attempt, decision, outcome.
    subprocess.run(
        [
            "/opt/approved/bin/converter",
            "--input-id", input_id,
            "--output-mode", "preview",
        ],
        shell=False,
        check=True,
        timeout=30,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
```

`shell=False` avoids invoking a shell when passing an argument list as above, yet:

- If the executable parses arguments as options, option/parameter validation is still required.
- If the executable path can be altered via untrusted file writes or PATH lookup, that is another boundary.
- `timeout` does not cover all descendants/resource consumption.
- `DEVNULL` omits debugging output; if capturing output, protect size/secrets.
- Logging at the call site only observes **calls passing through this function**.

### 12.2. Java: `ProcessBuilder` and policy boundaries

```java
import java.io.IOException;
import java.util.List;

public final class ApprovedProcess {
    public static Process start(String inputId) throws IOException {
        if (!inputId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("INVALID_INPUT_ID");
        }

        ProcessBuilder builder = new ProcessBuilder(
            List.of(
                "/opt/approved/bin/converter",
                "--input-id", inputId,
                "--output-mode", "preview"
            )
        );

        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        // Production: audit request + actual start outcome.
        return builder.start();
    }
}
```

`ProcessBuilder` uses an argument vector, which does not make all inputs automatically safe: the executable may still suffer argument/option injection, arbitrary file access, or other flaws. Monitoring actual process creation and enforcing runtime policies remain essential.

### 12.3. Test behavior, not just code style

A code review checking every call to `exec`/`spawn` does not guarantee:

- Third-party dependencies do not spawn processes.
- Child processes do not spawn descendants.
- The runtime has no in-process dynamic execution.
- OS sensors are not disabled.
- Detection rules accurately receive service identity.

**Runtime evidence** and process-boundary tests are needed, not static grep alone.

## 13. Correlation: from request to process without overreaching

### 13.1. Strong correlation: trusted context propagation

A request can generate a gateway/tracing-managed `requestId`/`traceId`. The process wrapper creates `attemptId` linked to the trace; the OS sensor records `process entity ID`/PID. When joined:

```text
HTTP request trace
  → application execution_requested (attemptId)
  → application process_started (childPid)
  → OS process_created (processEntityId)
  → optional descendant process/network events
```

Confidence is higher when **timestamp + host/container + parent/process entity ID + thread/trace context** align, rather than matching a command string alone.

### 13.2. Weak correlation must be labeled

If the process sensor only has container ID and timestamp while app logs hold request ID, thousands of concurrent requests may be running inside that container. A process spawning within the same 100 ms does not prove which request caused it.

Alerts should distinguish:

```text
Observed: unexpected process in container C at time T
Correlated: service S and deployment R
Possible contributing requests: not established
```

Never state “user U executed the command” without evidence.

### 13.3. PID reuse and process identity

A PID can be reused, especially on long-running hosts. Where supported by sensors, use a stable **process entity ID** or combine PID with start time, host/namespace, parent process identity, and event provenance.

In containers, PIDs inside the container and on the host differ. Join process chains only after confirming namespace mapping; never treat container `pid=1` as a cluster-wide unique identifier.

### 13.4. Trace IDs and tenant privacy

Trace IDs aid correlation but can also be exposed externally in headers. Verify scope, retention, and correlation provenance; never put raw user IDs or tenant secrets into metric labels or public notifications.

### 13.5. Explicit timelines

Example:

| Relative time | Event | What can be asserted |
|---|---|---|
| T0 | HTTP request received | Request reached API |
| T0+20 ms | Policy wrapper `execution_denied` | Attempt was blocked by policy |
| T0+24 ms | HTTP 4xx | Request rejected by app |
| T0+50 ms | No OS process seen | No process evidence; contingent on sensor health |
| T0+70 ms | Audit event shipped successfully | Telemetry ingested |

If an OS `process_created` appears at T0+22 ms instead, investigate another code path or policy bypass; never assume it is the same attempt if process identities do not match.

## 14. Severity, confidence, and blast radius

An alert should carry separate **severity** and **evidence confidence** values.

### 14.1. Suggested severity tiers

| Level | Illustrative scenario | Initial action |
|---|---|---|
| Critical | Out-of-baseline process ran in production under privileged service identity, with data/egress impact or other severe behavior | Immediate incident response per on-call runbook |
| High | Web-facing service barred from spawning processes has OS-confirmed shell/interpreter creation | Urgent triage, verify workload and restrict capabilities |
| High | Application policy blocked attempt using prohibited executable with request context | Investigate input/path; verify no actual process ran |
| Medium | Worker permitted processes deviates on arguments/template/profile with no impact evidence yet | Owner review, verify deploy/job |
| Low/Info | Weak pattern-level event, staging environment, or untuned baseline anomaly | Observe, tune, or file case per context |
| Coverage alert | Sensor/collector down, not process evidence | Restore visibility and assess blind-spot window |

These are **policy suggestions**, not universal severity standards. A blocked attempt might be medium or high depending on the attacker's ability to keep probing and the targeted asset.

### 14.2. Confidence is not severity

- **High confidence, medium impact:** policy-violating executable in a low-privilege container, already blocked.
- **Medium confidence, high impact:** behavior suggesting process compromise on a system holding secrets, correlation unverified.
- **Low confidence, unknown impact:** a command-line substring appearing in a CI pipeline.

Separate the two axes so responders know both **urgency** and **certainty**.

### 14.3. Context that changes severity

- Production or development?
- Can the service read secrets/PII/payment systems?
- Under what UID/root/capabilities did the process run?
- Was there out-of-policy network egress?
- Was there an approved change window/diagnostic session?
- Was the event blocked before spawn or actually created?
- Are sensor health and source integrity intact?
- Did it repeat multiple times across the same actor/job or multiple workloads?

**Never lower severity merely because the process exited nonzero or the request returned 500**; side effects may already have occurred.

## 15. Alert routing, deduplication, and reducing alert fatigue

### 15.1. Alerts must have owners

Every rule must define:

- Primary response owner: Security/SOC/on-call.
- Application/service owner.
- Escalation path if the owner does not respond.
- Priority and SLA per organizational policy.
- Runbook matching the rule ID.
- Links to access-controlled dashboards/traces/process events.

Alerts sent to generic channels without owners rarely receive timely handling.

### 15.2. Deduplicate by trusted source, not raw payload

Example grouping key:

```text
rule.id + service.name + environment + container.id + short_window
```

Do not open a new incident ticket for every repeated attempt from the same source. Still preserve **event counts and representative evidence** so a rising burst is never hidden.

Never put raw command lines, user inputs, or full URL tokens into dedupe keys. They may hold PII/secrets and can be varied by attackers to break grouping.

### 15.3. Conditional, time-bounded suppression

A valid policy exception requires:

```text
workload = document-worker
binary = approved-converter
environment = production
release = image-digest-approved
expires_at = documented time
reason = documented maintenance change
approved_by = named owner
```

Avoid blanket suppressions like “ignore all shell events from production” or “ignore every command when user is admin”. If an exception covers a diagnostic session, bind identity, scope, change ticket, and an explicit TTL.

### 15.4. Preventing noisy alerts in deployment

- Canary/simulate before alerting across all of production.
- Measure false-positive rates and exception frequency.
- Prioritize high-confidence policy violations.
- Correlate repeated events into a single incident.
- Ensure every rule has a runbook/action owner.
- Distinguish approved maintenance windows from out-of-policy events.
- Never auto-disable rules when noise spikes without assessing attack/telemetry drift.

### 15.5. Alert notifications must not leak secrets

An appropriate message:

```text
HIGH DET-CMD-001
Production image-api attempted an unapproved executable.
Decision: DENIED before spawn by application policy.
Workload: image-api / container C
First seen: 2026-11-30 08:00 UTC
Count in 5 minutes: 3
Evidence: restricted event reference E-123
Runbook: Command Execution Triage
```

An inappropriate message copies full command lines, tokens, query parameters, stdout/stderr, or sensitive file contents into chat or on-call pagers.


## 16. Runbook: handling a Command Execution Alert

**The runbook's goal** is to verify actual state, preserve evidence, and reduce risk. Not every alert calls for automatically shutting down the entire production service.

### 16.1. Step 1 — Confirm event type and source

Responders must determine:

1. Was the alert raised by the **application wrapper** or an **OS/EDR process sensor**?
2. Is it `execution_denied`, `process_started`, or merely a **substring pattern**?
3. Is the sensor healthy? Are there drops or backlogs?
4. What are the rule ID/version, timestamp, container/host identity, and evidence reference?
5. Does an approved maintenance/deploy match the scope and timing?

Avoid declaring “successful remote code execution” based solely on a wrapper-denied event.

### 16.2. Step 2 — Determine scope

```text
Alert
  → workload/service
  → environment/deployment/version
  → host/container/pod
  → process entity / parent tree
  → trace/job correlation (if available)
  → executable/template/policy deviation
  → observed side effects/network events
```

In a cluster, the same container name can appear across many pods. Use stable IDs (pod UID/container ID/process identity) to avoid conflating separate incidents.

### 16.3. Step 3 — Verify legitimate activity

Check with solid evidence:

- Approved release/change request.
- Image digest and executable identity matching the expected baseline.
- Operator diagnostic session authenticated and authorized.
- Job ID and business operation valid and existing.
- Policy exception active for the exact workload, host, and TTL.
- Frequency, chain, and outbound connections consistent with normal behavior.

**Never downgrade an alert just because someone says “that was debugging”**; require change evidence and scope alignment.

### 16.4. Step 4 — Evaluate evidence of injection

Look for signs:

- Did a controller/worker concatenate user-controlled values into a command string or executable/option structure?
- Is there an input path from request, queue, stored metadata, or external API to process invocation?
- Was the attempt blocked or actually spawned?
- Does the child process involve a shell/interpreter outside its intended function?
- Were multiple consecutive processes launched, or unexpected resources read/written?
- Do stack traces/error events align with the command runner without exposing raw secrets?
- Was there out-of-policy network egress?

This step is **inspecting code/config and evidence**, not re-running untrusted payloads in production.

### 16.5. Step 5 — Scope- and authority-appropriate containment

Actions may include:

- Pausing/throttling the specific endpoint or job queue per change/incident authority.
- Scaling/restarting/replacing the workload via proper operational procedures, after evaluating evidence preservation.
- Isolating network egress for the affected container/host.
- Narrowing service identity permissions/credentials at risk of exposure.
- Blocking a newly introduced out-of-policy command template or executable.
- Rotating scoped secrets if exposure is evidenced/plausible per playbook.
- Engaging SOC, platform, application, and database teams.

**Never automatically wipe process logs, delete containers/files, or terminate entire clusters** without policy and blast-radius assessment. Automated containment is appropriate only when pre-approved, tested, and backed by a rollback path.

### 16.6. Step 6 — Preserve evidence

Collect per authority and policy:

- Alert/raw event IDs and timestamps.
- Relevant process trees, image digests, host/pod IDs.
- Application request/job traces and trusted authn context.
- Change/release records.
- Bounded network/DNS observations.
- Relevant files/hashes if approved by the incident lead.
- Collector health, dropped events, and clock skew.
- Policy/rule version at the time of the event.

Store evidence immutably in a forensic store with access auditing where required; avoid putting full argv, access tokens, or PII into public tickets.

### 16.7. Step 7 — Remediate root cause

If injection is present:

1. Remove shell command construction from untrusted values.
2. Use fixed executables/argv, validating operations/options against an allowlist.
3. Restrict file/network/OS capabilities and sandbox converters where needed.
4. Check authorization at resource/action boundaries.
5. Test all process-invocation paths that might bypass the wrapper.
6. Update detection rules and coverage tests.
7. Add regression tests preventing recurrence.
8. Evaluate other injection sinks if the same input feeds SQL/templates/URLs.

**Closing an alert after a code fix does not mean the full incident is resolved.** Incident response still requires assessing impact scope, potential data exposure, policy-mandated notifications, and verifying no persistence remains.

### 16.8. Step 8 — Evidence-backed incident closure

A closure record should state:

```text
Alert rule/version:
Event type: DENIED ATTEMPT / OBSERVED SPAWN / PATTERN ONLY
Affected workload and deployment:
Source of input (confirmed / probable / unknown):
Evidence and sensor coverage:
Legitimate change? (yes/no/unknown):
Side effects (observed / not observed / not assessable):
Containment action:
Code/config fix:
Detection regression test:
Owner and follow-up:
```

Never state “no side effects observed” as proof of zero consequences if telemetry was missing.

## 17. Reliability: the alerting system itself must be monitored

### 17.1. Data pipeline

```mermaid
flowchart LR
    A["App process wrapper"] --> D["Security event transport"]
    B["Host/EDR/eBPF process sensor"] --> D
    C["Platform / cloud audit"] --> D
    D --> E["Normalize + redact"]
    E --> F["Enrich workload identity"]
    F --> G["Detect + correlate"]
    G --> H["Alert routing + on-call"]
    G --> I["Restricted evidence store"]
    H --> J["Triage + incident response"]
```

This pipeline has its own failure modes:

- Agents crashing or lacking host permissions.
- Kernel buffers/event queues overflowing.
- Slow log transport/backpressure.
- Field mappings breaking after agent upgrades.
- Container metadata failing to enrich before rule evaluation.
- Deduplicators erroneously merging events from distinct workloads.
- SIEM queries failing to run or rules disabled.
- Alert routing losing credentials/permissions.
- Incident tickets created but never claimed.

### 17.2. Health metrics to track

| Signal | Question |
|---|---|
| `sensor_healthy` | Is the sensor running on the expected hosts/nodes? |
| `last_event_age` | How long since the last valid event arrived? |
| `events_dropped_total` | Are process events lost to backlogs/buffers? |
| `event_ingest_lag_seconds` | How late do events reach the detection pipeline? |
| `events_by_source_total` | Are Linux/Windows/app sources still producing data? |
| `parser_mapping_errors_total` | Did schema mapping break after an agent upgrade? |
| `alert_delivery_failures_total` | Are alerts reaching on-call? |
| `rule_eval_duration_seconds` | Are rules lagging past correlation windows? |
| `detection_test_last_pass` | Did the latest synthetic/safe detection test PASS? |
| `telemetry_coverage_fraction` | What fraction of monitored workloads actually have active sensors? |

Never use **low incident counts** to prove detection is working well. You may simply be blind.

### 17.3. Heartbeats do not prove process event coverage

An agent can report a green heartbeat while its kernel hook is broken or process events are misfiltered. Run **safe synthetic process activity**, verify events reach dashboards/rules, and monitor dropped-event metrics.

Synthetic tests must run under an **authorized test workload** without executing arbitrary shells/payloads in production. If permitted only in staging, explicitly document the confidence gap for production sensor mapping.

### 17.4. Event delay and correlation windows

If sensor A ships events near real-time while source B lags several minutes, a rule requiring events within 30 seconds will miss the chain. Distinguish **event time** and **ingestion time**, measure lag, and size windows for adequate coverage.

Do not widen windows excessively so unrelated requests/processes get joined; combine stable entity IDs and confidence levels.

### 17.5. Tamper resistance and trust boundaries

When a workload is compromised, it can halt application-level logging, forge fields, or bypass the wrapper. OS/host sensors and restricted event stores should maintain independent identity/integrity commensurate with the threat model.

**Never place blind trust in log lines written by a process suspected of compromise**; cross-check against OS telemetry, platform audits, and network evidence.

## 18. Detection tuning: false positives and false negatives

### 18.1. False positive examples

- A new deploy adds a valid converter to the image before the allowlist is updated.
- An SRE enters a pod to debug under an approved change ticket.
- A legitimate supporting library spawns a temporary utility.
- End-of-month batch jobs spike traffic, tripping burst thresholds.
- An AV/monitoring agent runs under an unexpected parent process due to OS telemetry quirks.
- A worker spawns a shell for an approved legacy script while the security baseline aims to retire it.

Remediation: verify **business reason, scope, identity, timing, and version**, add a narrow TTL-bound exception if warranted, and file an issue to eliminate unwanted dependencies. Never create wide allowlists just to quiet noise.

### 18.2. False negative examples

- An attacker uses an allowlisted executable with dangerous options.
- `shell:false`, yet user input reaches a tool option causing unintended side effects.
- In-process dynamic execution creates no child process.
- A process is launched by a library bypassing the wrapper; app metrics see nothing.
- OS sensors are missing on a new node or ephemeral pod.
- SIEM matches only command-line substrings, and the attacker uses another technique.
- Events drop due to buffer overflow or misconfigured correlation windows.
- Detection checks only process name while the binary at a familiar path was replaced.

Mitigations:

- Enforce input/operation/option allowlists and least privilege.
- OS-level process allowlisting/hardening where feasible.
- Monitor file integrity/image digests and network policies.
- Maintain multiple independent telemetry sources.
- Keep regression tests per boundary.
- Track coverage, drop rates, and detection latency.

**100% detection cannot be achieved with command execution alerts alone.** The goal is observing concrete risks, shortening time to detect, and supporting accurate response.

### 18.3. Rule tuning should be measured

Track metrics such as:

- Post-triage precision: alerts representing true policy violations / total triaged alerts.
- False-positive/benign rate by service and rule.
- True-positive test coverage across authorized scenarios.
- Time-to-detect from event occurrence to alert.
- Time-to-acknowledge/triage and time-to-contain.
- Event coverage across required workloads.
- Telemetry drop rates and enrichment completeness.

**Note:** true production precision is hard to measure because missed attacks are unknown. Never treat confirmed alert counts as the denominator for all activity; measure quality using test scenarios and coverage analysis.

### 18.4. Exception drift

An exception granted with a 1-day TTL that gets extended indefinitely can conceal attack paths. Enforce a review lifecycle:

```text
owner → documented reason → exact scope
      → approval → TTL → metrics
      → expiration/review → removal
```

Review exceptions like code changes, not unaudited GUI clicks.

## 19. Real-world scenario: thumbnail API unexpectedly executes a shell

### 19.1. Normal architecture

```text
Client uploads image
  → image-api checks authn/size/type
  → image-worker processes trusted internal image ID
  → fixed image converter executable
  → object storage write
```

A flawed variant passes a **raw filename** or user-provided option string into a shell command string. Even though a filename looks like “data”, the shell can interpret parts of it as syntax when strings are concatenated.

### 19.2. Observations

Suppose monitoring records:

| Source | Event | Meaning |
|---|---|---|
| API wrapper | `execution_denied`, out-of-profile executable ID | Attempt blocked before spawn |
| OS sensor | No corresponding shell process seen | No execution evidence if sensor healthy |
| HTTP logs | Some requests on same API route returned 4xx | Correlation needs trace/provenance |
| Deployment metadata | Image digest unchanged | Does not prove code is completely safe |
| Queue telemetry | Job ID links to an authenticated request | Context can be verified |

**Valid conclusion:** an **out-of-policy attempt** occurred and the wrapper reported blocking it. There is insufficient evidence to conclude a shell ran.

If instead the OS sensor logs:

```text
image-worker → shell process
```

on the same container/time, open an incident for **observed process execution** and hunt for the wrapper bypass path; assign higher severity based on impact.

### 19.3. Detection proposal

```text
Rule DET-CMD-IMG-001:
  Image workload must not execute shell interpreter
Signal A: wrapper execution_denied UNEXPECTED_EXECUTABLE
Signal B: OS process_created with shell child in image workload
Action:
  A -> high-priority triage; mark "blocked attempt"
  B -> high/critical depending on observed side effects;
       mark "actual process observed"
```

Avoid conflating A and B in a single alert title that misleads responders about execution status.

### 19.4. Required fixes

- Select an **internal image ID** instead of raw user filenames/paths.
- Fixed executable, separated arguments; validate options and file paths server-side.
- Enforce resource limits, sandbox the image converter, apply least privilege, and restrict egress.
- Never allow clients to override executables or output paths.
- Regression-test that anomalous inputs are **rejected before process spawn**.
- OS sensors catch direct spawn paths bypassing the wrapper.
- Also control file upload metadata, MIME/content validation, and storage permissions.

### 19.5. Post-incident report

Document **verified** input sources rather than guesses, process evidence, side-effect/network reviews, impact scope, alert coverage, rule tuning, and corrective actions. A test failure caused by invalid user input does not prove an attacker; it could be a client bug.

## 20. Second scenario: legitimate batch worker causing noisy alerts

A report-worker legitimately invokes an approved formatter thousands of times at month start. A rule “>100 process starts/5m” fires hundreds of alerts.

### 20.1. Do not simply raise the threshold indefinitely

Analyze:

- Does the formatter truly need to spawn that often, or can an in-process library/API be used?
- Does the rate match workload peaks and quotas?
- Were any new executables, shells, or different user identities present in the burst?
- Were image digests/release changes valid?
- Did alerts repeat under the same job ID?
- Can an unauthorized actor trigger unlimited batch runs?

### 20.2. Sensible tuning

- Keep **unexpected executable** rules alerting immediately.
- Tune **expected formatter high rate** rules using job-class/peak baselines or resource budgets.
- Group repeated events by job/workload/window with counts and histograms.
- Never allowlist every process under report-worker.
- Enforce quotas on job submissions and database/output processing.
- Verify process sensors still capture complete events after tuning.

### 20.3. Desired outcome

A legitimate batch run does not distract the SOC, yet if a report job suddenly spawns a shell or unfamiliar tool, high-confidence rules still trigger. **Sensitivity varies by function**, not merely by process name.


## 21. Command Execution Alert testing matrix

**Principle:** use synthetic events, fake process spawners, or authorized test workloads/staging. Never send exploit payloads into production just “to see if the detector catches them”.

| Group | Scenario | Expectation |
|---|---|---|
| Wrapper denied | Operation not in allowlist | `execution_denied`, **no OS spawn** |
| Wrapper allowed | Fixed executable + validated ID | `execution_requested` then process outcome |
| OS process | No-spawn API produces new process | HIGH finding marked **OBSERVED_PROCESS** |
| Blocked vs spawned | Denied attempt, no OS evidence | Never report “RCE succeeded” |
| Approved job | Document converter within policy | No false alert |
| Unfamiliar binary | Worker spawns out-of-profile executable | Alert per policy |
| Service-to-shell | Web request worker → shell | High-confidence policy violation |
| Valid binary/bad option | Allowed tool with out-of-policy option | Argument-policy alert or reject |
| Replaced binary | Same path, wrong image/digest | Caught by file integrity/image policy |
| PID reuse | Two processes share PID at different times | Not merged into one process |
| Container PID | Host and pod see different PIDs | Use stable process/container identity |
| Parent exits early | Parent metadata missing | Lower confidence; never guess request |
| Request missing trace | Background job lacks HTTP trace | Use trusted job ID |
| Spoofed trace header | Client supplies request ID/actor | Never infer trusted actor |
| Concurrent traffic | Many requests in one container | Never assign user from timestamp alone |
| Short-lived child | Process exits rapidly | Sensor event/drop coverage measured |
| Child descendants | Process spawns grandchild | Monitor chain if sensor supports |
| Alternative interpreter | Lacks string “bash” | Executable policy still catches violation |
| In-process eval | No child process | Document blind spot; handled by other controls |
| CI legitimate shells | CI runner invokes shell for approved job | Baseline avoids false alerts |
| Approved exception | Exact workload+TTL+change | Scoped suppression |
| Expired exception | TTL elapsed | Rule reactivates |
| Wrong service exception | Exception for A, event on B | Does not suppress B |
| Legitimate batch burst | Formatter runs many times per job | Rate-tuned; still catches unfamiliar executables |
| Repeated blocked attempts | Many attempts in 5 minutes | Single grouped alert with count and routing |
| Sensor off | Node lacks sensor | Coverage alert |
| Agent dropped events | Buffer/queue overflow | Loss/backpressure alert |
| Mapping drift | Agent upgrade alters schema | Synthetic detection regression fails |
| Slow ingestion | Events arrive delayed | Latency SLO and correlation window |
| Duplicate OS events | Two log sources report same process | Deduplicate by entity/provenance |
| Secrets in argv | Credentials in process arguments | Never exposed in pagers/log labels |
| Unicode/control chars | Input has CR/LF/Bidi in logs | Structured events are not forged |
| High-cardinality metrics | User input used as label | Unbounded labels rejected/stripped |
| Wrapper/OS conflict | Wrapper denies yet OS reports spawn | Open code-path/sensor investigation |
| Nonzero exit code | Process fails | Do not claim harmless |
| Post-spawn egress | Child connects outside policy | Correlate and raise priority |
| Kubernetes exec audit | Approved admin interactive session | Assess access and change evidence |
| Autoscaled node | New node lacks sensor | Coverage gate/check catches it |
| Library bypass | Third-party spawns directly | Caught by OS sensor |
| Pager down | SIEM creates finding, delivery fails | Alert delivery health fires |
| Retention lapse | Evidence expired | Triage notes unavailable evidence |
| No side effects | API 4xx and DB/queue counters remain 0 | Verified at business boundaries |

### 21.1. Three key invariants

1. **Prevention:** out-of-policy processes are rejected by the application gate prior to spawn.
2. **Observation:** if a process is actually created on a monitored workload with a healthy sensor, the event reaches detection within the published window.
3. **Alert semantics:** denied attempts, observed processes, and pattern-only suspicious evidence carry **distinct status names**; never reuse one misleading message.

### 21.2. Never treat unit tests as end-to-end proof

Unit tests with a fake spawner prove policy logic, **not** that eBPF/EDR, SIEM mappings, or live pagers work. End-to-end testing must prove:

```text
Approved synthetic process in test workload
  → OS/app sensor
  → ingestion & normalization
  → policy detector
  → dedup & severity
  → on-call delivery
  → responder acknowledges
```

If sensors are verified only in staging, explicitly report the gap in production coverage rather than assuming both environments match.

## 22. Unit test example: distinguishing blocked attempts from observed execution

A pure detector does not spawn OS processes itself. It takes **normalized events** and returns findings with accurate evidence semantics.

```ts
import assert from "node:assert/strict";

type Evt = {
  source: "wrapper" | "os";
  kind: "execution_denied" | "process_created";
  service: string;
  environment: "production" | "staging";
  reason?: string;
};

type Finding = {
  id: string;
  severity: "high";
  observation: "BLOCKED_ATTEMPT" | "OBSERVED_PROCESS";
};

const NO_SPAWN_SERVICES = new Set([
  "profile-api",
  "catalog-api",
]);

function detect(e: Evt): Finding | null {
  if (e.environment !== "production") return null;

  if (e.source === "wrapper" &&
      e.kind === "execution_denied" &&
      e.reason === "UNEXPECTED_EXECUTABLE") {
    return {
      id: "DET-CMD-DENIED-001",
      severity: "high",
      observation: "BLOCKED_ATTEMPT",
    };
  }

  if (e.source === "os" &&
      e.kind === "process_created" &&
      NO_SPAWN_SERVICES.has(e.service)) {
    return {
      id: "DET-CMD-PROC-001",
      severity: "high",
      observation: "OBSERVED_PROCESS",
    };
  }

  return null;
}

const denied = detect({
  source: "wrapper",
  kind: "execution_denied",
  service: "profile-api",
  environment: "production",
  reason: "UNEXPECTED_EXECUTABLE",
});
assert.equal(denied?.observation, "BLOCKED_ATTEMPT");

const spawned = detect({
  source: "os",
  kind: "process_created",
  service: "profile-api",
  environment: "production",
});
assert.equal(spawned?.observation, "OBSERVED_PROCESS");

const legitimate = detect({
  source: "os",
  kind: "process_created",
  service: "document-worker",
  environment: "production",
});
assert.equal(legitimate, null);
```

**Limitations of the example:** `service` must come from trusted workload inventory, never client selection. The sample omits process entity IDs, exception TTLs, approved binary profiles, observer confidence, sensor health, actual side effects, and incident routing. This is a **unit demonstration**, not production SIEM detection.

### 22.1. Testing the policy wrapper without spawning

A fake process adapter can count requested OS spawns:

```text
input operation = forbidden
audit event = execution_denied
mock_spawn_calls = 0
expected detector = BLOCKED_ATTEMPT
```

If `mock_spawn_calls > 0`, the application boundary failed to block properly even if the HTTP response is 4xx. For approved operations, mocks verify the executable path is fixed and arguments are separated, never letting user input supply arbitrary executables/options.

### 22.2. Testing against secret leakage

Create a fake argument holding marker `TEST_SECRET_DO_NOT_EXPOSE`. Assert the marker never appears in:

- Prometheus metric labels.
- Alert summaries/descriptions/tickets.
- Normalized event stores readable by unprivileged viewers.
- Routine application error logs.

If a restricted raw evidence store exists, test access controls, redaction, encryption, and retention per policy. **Never use real production secrets in tests**.

### 22.3. Testing OS/container coverage

Add tests per real platform:

- Linux process lifecycles on the active kernel version.
- Windows 4688/Sysmon event mapping when sources are enabled.
- Kubernetes host/container/pod metadata vs exec API audit differences.
- PID namespaces, early parent exits, and short-lived processes.
- Agent restarts, version upgrades, and collector backpressure.
- Egress correlation and clock skew.
- Alert routing, suppression TTLs, and on-call acknowledgment.

All tests involving real processes must use **authorized** environments and harmless executables.

## 23. Notable counterexamples

### 23.1. “Matching the keyword `bash` is enough”

No. Processes can use other interpreters or legitimate tools with dangerous options. Keywords are supporting hints; policy-based executable/operation allowlists and runtime observation matter far more.

### 23.2. “Any shell process is RCE”

No. CI/CD, backups, diagnostics, and maintenance legitimately use shells. Baselines and evidence per workload/identity/change are needed. Conversely, for a web API designed **never to spawn**, a child process is a strong signal.

### 23.3. “A denied event proves the attacker ran a command”

False. A denied attempt needs investigation, yet it is **not an observed process**. Separate labels and severity to reflect actual evidence.

### 23.4. “Process exit 1 means no consequences”

False. Side effects can occur before exiting. Check process trees, file/network/DB observations, and policy context.

### 23.5. “Logging full argv saves triage time”

It can expose tokens, PII, signed URLs, and secrets. Use template IDs, argv redaction, and restricted evidence stores.

### 23.6. “A wrapper is enough”

No. Third-party dependencies or other code paths can spawn outside the wrapper. OS telemetry and runtime enforcement provide essential backup.

### 23.7. “OS auditing alone is enough”

No. OS events may lack business context or request lineage, and sensors can miss in-process execution. Combine app instrumentation with source health.

### 23.8. “Zero process events means no injection”

No. Sensors could be down, or attacks could target SQL, browsers, in-process templates, or LLM tool workflows. Conclude only within proven visibility scope.

### 23.9. “Just disable noisy alerts”

No. Tune baselines, grouping, and scoped/TTL exceptions while keeping high-confidence violations active.

### 23.10. “Auto-kill the entire cluster on shell detection”

Overbroad automation breaks availability and destroys evidence. Containment requires authorization, blast-radius analysis, rollback, and pre-approved runbooks.


## 24. Self-assessment exercises with answers

### Exercise A — Blocked attempt vs successful execution

`image-api` logs event:

```json
{
  "event": "execution_denied",
  "reason": "UNEXPECTED_EXECUTABLE",
  "service": "image-api"
}
```

**Question:** Can you announce “image-api executed a shell”?

**Answer:** No. This event only proves application policy **recorded a denied attempt**. OS process evidence is required to conclude a process was created. The alert can still be high priority for being out-of-policy, with observation labeled **BLOCKED_ATTEMPT**.

### Exercise B — Pure web API spawns a new child process

`profile-api` must never spawn any process, yet the OS sensor records `process_created` under this workload.

**Answer:** High-confidence policy violation; investigate parent/process identity, deployment, service account, diagnostic sessions, and side effects. Do not wait to see metacharacters in requests before alerting.

### Exercise C — CI runner frequently spawns shells

A CI runner executes shells repeatedly during normal workflows.

**Answer:** Do not apply the same “any shell is high” rule as for a request-serving API. CI baselines depend on job identity, approvals, repository permissions, secret scopes, expected process trees, and network policies.

### Exercise D — Process exits nonzero

A suspicious process exits with code 1.

**Answer:** Never treat it as harmless just because it failed. It may have created files, read secrets, or opened connections before exiting. Check side-effect evidence and service privileges.

### Exercise E — No OS process event

The wrapper records `execution_denied`, and the OS sensor shows no process event.

**Answer:** If the sensor is healthy, this is **consistent** with a blocked attempt, though it does not prove zero other processes exist. If the sensor is down/dropping, it is a coverage gap; document confidence accordingly.

### Exercise F — API key exposed in command line

Process telemetry includes arguments with signed URLs/tokens.

**Answer:** Never put raw argv into pagers, chat, or Prometheus labels. Use redacted event metadata, restricted evidence access, retention, auditing, and rotate secrets if real exposure occurred.

### Exercise G — Process name does not establish identity

A rule checks `Image.endsWith("/converter")` to allowlist an approved converter.

**Answer:** Basenames/paths can collide or binaries can be replaced. Combine signed images/digests/file integrity, workload identity, package provenance, and trusted process metadata; substring rules are heuristics, not guarantees.

### Exercise H — Two containers both show PID 1

Two containers each have a process with `pid=1`.

**Answer:** PID alone is not a cluster-unique process identity. Use container ID/pod UID/host PID namespace, start time, and process entity IDs where available.

### Exercise I — Timestamp-based alert correlation

A container handles 3,000 requests/s; a process event appears 20 ms after one request.

**Answer:** Actors cannot be attributed by timestamp alone. Require trusted trace/job linkage, parent-child/process identity, or state “actor unverified”.

### Exercise J — Batch job creates noisy alerts

An approved formatter is invoked 2,000 times at month start.

**Answer:** Separate **approved high-rate** metrics from **unexpected executable** high-confidence alerts; tune thresholds by job class, quotas, and baselines. Never silence all process alerts on the worker.

### Exercise K — Kubernetes audit records `pods/exec`

An API audit event shows interactive exec into a pod.

**Answer:** It describes a Kubernetes API action, not complete OS process activity or whether a specific process succeeded. Correlate with host process events, actor authorization, and maintenance evidence.

### Exercise L — Process alerts miss SQL injection

A SQL injection queries unauthorized data without spawning any OS process.

**Answer:** Command execution alerts do not cover injections that do not spawn processes. Separate database/query audits, parameterization, authz, and sink-specific monitoring are required.

### Exercise M — Utility without a shell reads unauthorized files

An app uses `spawn` with `shell:false`, yet lets users pick arbitrary file paths and options.

**Answer:** Shell injection may be mitigated, but file access/option injection and authorization bugs remain. Enforce allowlisted operations/options, opaque resource IDs, path confinement, and runtime sandboxing.

### Exercise N — Synthetic test passes in staging

A synthetic event flows from staging to SIEM and pager accurately.

**Answer:** Proves the staging test path, not production sensor coverage. Maintain production inventories, health/dropped-event metrics, and policy-appropriate tests/assurance.

### Exercise O — Agent reports healthy while process rules stay silent

Agent heartbeat passes, yet mapping `Image` to `process.executable` broke after an upgrade.

**Answer:** Heartbeats alone do not prove detection works. Run synthetic known-event/mapping tests, schema health checks, and coverage-gap alerts.

### Exercise P — Alert auto-isolates workload

A high-confidence rule attempts to auto-isolate a production node.

**Answer:** Requires pre-approved containment automation, blast-radius assessment, evidence preservation, rollback, circuit-breakers, and incident lead policy. Never let pattern-level heuristics auto-kill systems.

### Exercise Q — Many alerts share a rule but differ by user input

An attacker varies input to spawn thousands of distinct command lines.

**Answer:** Deduplicate by rule/service/workload/window while preserving event counts; never build grouping keys from raw commands/inputs. Keep actor/correlation details in restricted case evidence where confidence allows.

### Exercise R — Forensic evidence expired

An alert reaches on-call after raw process events passed retention.

**Answer:** This is an operational gap: adjust retention and ingest-to-alert SLOs, preserve secure evidence references, and explicitly mark verification limits. Never fabricate conclusions solely from alert summaries.

## 25. Code review and operations checklist: Command Execution Alert

### Prevention and business boundaries

- [ ] Every process-spawning code path is inventoried with a service owner and business justification.
- [ ] Where spawning is unnecessary, workload policy forbids it or monitors any spawn as a violation.
- [ ] Where spawning is required, executables are fixed, arguments separated, and `shell:false` enforced where applicable.
- [ ] Input cannot arbitrarily select executables, command templates, file paths, or privileged options.
- [ ] Option injection, path traversal, file reads, and external network side effects are evaluated separately.
- [ ] Runtime permissions/containers/seccomp/AppArmor/SELinux or platform controls align with the threat model.
- [ ] Authentication and tenant/object/action authorization precede capability invocation.
- [ ] Timeouts, CPU/memory, file size, stdout/stderr capture, and process tree quotas are addressed.
- [ ] Monitoring is never used as an excuse to retain shell concatenation or omit authorization.

### Data sources and coverage

- [ ] OS/host/container process telemetry fits the deployment, not just app wrappers.
- [ ] Linux audit/eBPF/EDR sources are verified on the actual kernel version.
- [ ] Windows audit 4688/Sysmon Event ID 1/PowerShell 4104 (if used) are enabled, mapped properly, and have retention.
- [ ] Container process mapping attaches host/container/pod/workload identity, image digest, and node.
- [ ] Kubernetes API audit is distinguished from in-container process creation.
- [ ] Short-lived processes, PID reuse, namespaces, and parent-child identities have correlation policies.
- [ ] App wrappers log requests/decisions/outcomes without raw secrets.
- [ ] Monitoring documents unobservable execution paths such as in-process eval.
- [ ] Workloads requiring sensors are inventoried with a coverage dashboard.
- [ ] Sensor heartbeats, dropped events, mapping errors, ingest lag, and rule evaluation health are monitored.

### Detection engineering

- [ ] Rules specify ID, version, detection intent, data sources, owner, and false-positive assumptions.
- [ ] Baselines are scoped by service/job/identity, avoiding org-wide thresholds or process allowlists.
- [ ] Out-of-allowlist processes and abnormal app-to-shell transitions trigger high-confidence detections.
- [ ] Rules distinguish `execution_denied` from `process_created`.
- [ ] Command-line substrings are treated only as secondary hints, never guarantees.
- [ ] Process identity considers image/path/provenance/digest where possible, not basename alone.
- [ ] Alert correlation uses stable process/container/trace/job provenance, never attributing actors from timestamps alone.
- [ ] Exceptions have scope/TTL/approval/audit rather than indefinite suppression.
- [ ] Deduplication preserves counts and source evidence without masking bursts.
- [ ] Sensor-health/coverage-gap alerts are independent of suspicious process alerts.

### Privacy, severity, and response

- [ ] Raw argv, signed URLs, credentials, PII, and stdout/stderr stay out of metric labels and public notifications.
- [ ] Structured event schemas are versioned with trusted identity/provenance.
- [ ] Restricted forensic event stores enforce RBAC, retention, auditing, and redaction.
- [ ] Severity reflects observed vs blocked, production status, privileges, possible side effects, egress, and business scope.
- [ ] Confidence/evidence quality is represented separately from severity.
- [ ] Pagers/tickets route to the right on-call team, owner, and runbook.
- [ ] Runbooks cover triage, evidence preservation, containment, code fixes, and regression tests.
- [ ] Automated containment enforces scoping, approvals, rollback, and blast-radius guardrails.
- [ ] Closure records never claim “no impact” when telemetry is incomplete.

### Testing and maintenance

- [ ] Unit tests include approved vs denied vs actually observed fixtures.
- [ ] Mock spawners prove blocked operations **never invoke OS spawn**.
- [ ] Integration tests verify app events, process telemetry, and field mappings on test workloads.
- [ ] End-to-end tests verify rule → dedupe → pager/ticket → acknowledgment.
- [ ] Sensor disabled/drop/backpressure and coverage alerts are tested.
- [ ] Duplicates, PID reuse, container mappings, missing traces, and correlation ambiguity are tested.
- [ ] Raw args containing test secrets are tested not to appear in notifications/metrics.
- [ ] Maintenance exceptions, TTL expiration, image updates, and baseline versioning are tested.
- [ ] Regression tests rerun after OS/kernel, runtime, agent, SIEM pipeline, or service image upgrades.
- [ ] Authoring this document **does not constitute running tests or academic QA**; formal verification belongs to subsequent workflow steps.

## 26. Phased rollout plan

### Phase 1 — Survey and eliminate unnecessary paths

1. Inventory services/worker jobs capable of spawning OS processes.
2. Identify process-free services and approved executables for workloads requiring them.
3. Eliminate shell command string concatenation from untrusted data; use fixed executables/argv/safe APIs.
4. Check option/path validation, authz, least privilege, and resource limits.
5. Assign an application owner for every process execution profile.

### Phase 2 — Telemetry sources and event schema

1. Select instrumentation wrappers and OS sensors suited to the platform.
2. Map event kind, process identity, parent, workload, environment, and policy decision.
3. Design redaction/privacy/retention before enabling raw argument collection.
4. Measure sensor coverage, ingest lag, and dropped events.
5. Create synthetic events/test workloads free of side effects.

### Phase 3 — Detection and alert routing

1. Deploy high-confidence policy violation rules first.
2. Add baseline-aware heuristics and rate/network correlation afterward.
3. Define severity, evidence confidence, owners, dedupe, and runbooks.
4. Implement scoped/TTL exceptions, change controls, and approvals.
5. Test end-to-end synthetic events → on-call acknowledgment.

### Phase 4 — Continuous improvement

1. Review alerts and false positives with application/platform owners.
2. Assess new telemetry blind spots from runtime upgrades and new services.
3. Track precision, sensor coverage, detection latency, and response times.
4. Adjust baselines to reflect business needs **without endlessly widening permissions**.
5. Add regression tests whenever modifying command-execution code or deployment policies.
6. Run authorized incident/containment drills.

## Remember

**Command execution alerts are a detection and response capability**, grounded in application/OS events showing whether a workload requested, denied, or actually spawned a process. Their greatest value comes from explicitly defining **what a workload is allowed to execute**, then catching processes, executables, operations, or parent-child chains **that violate that contract**.

Always **distinguish `execution_denied` from `process_created`**: a blocked attempt warrants investigation, not declaring that a command ran. Process telemetry requires trusted sources and provenance, handling PID/container namespaces, missing traces, ingestion latency, and sensor failures. Rules matching only command-line substrings suffer severe blind spots; rely on allowlists/policy context, correlation, sensor health, and testing in real environments.

Alerts are useful only with **clear ownership, severity, deduplication, evidence privacy, and runbooks**. Never log raw commands/credentials broadly, attribute actors from weak timestamps, or auto-kill entire workloads on unverified patterns. Always fix the **root cause**: eliminate shell concatenation, use fixed executables/argv, constrain options/capabilities, and enforce authz and resource limits.

**Final invariant:** untrusted data must never dictate command syntax or capabilities outside policy; when an out-of-policy attempt or process occurs, telemetry must describe **precisely what was observed**, alerts must reach responsible owners with safe investigative evidence, and independent preventive layers must remain intact even if sensors or detectors fail.
