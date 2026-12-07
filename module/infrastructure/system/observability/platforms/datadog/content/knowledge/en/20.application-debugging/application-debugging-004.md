# Dynamic Instrumentation and Enablement Prerequisites

## 1. Learning Objectives

Some bugs appear only on a rare branch with a specific combination of states that existing logs do not record. Adding log statements to code, building, and deploying can take considerable time. Dynamic Instrumentation lets you place observation points into a running application, according to runtime and tool capabilities, to capture additional data for a specific investigative question.

A critical prerequisite is that the application already has the required components and configuration in place. Setting an enablement flag does not prove a probe is active; creating a probe in the UI does not prove execution reached that location or that data reached the viewer.

After this lesson, you will be able to:

- Explain what Dynamic Instrumentation adds alongside logs, APM, and profiling.
- Distinguish enabling the capability, receiving configuration, installing a probe, triggering a probe, and receiving data.
- Verify runtime, tracer, Remote Configuration, identity, and transport prerequisites.
- Choose target locations, conditions, and capture scopes suited to an investigation hypothesis.
- Manage captured data alongside probe overhead and lifecycle.
- Identify why a probe produces no data without blindly changing configurations.

Dynamic Instrumentation capabilities vary by language, runtime, tracer/Agent version, and probe type. Check compatibility requirements and permissions in your actual environment rather than assuming one fixed minimum version across all cases.

## 2. What Questions Does Dynamic Instrumentation Solve?

Suppose an API occasionally returns a fallback even though the dependency shows no obvious error in traces. At a specific method, you want to know:

```text
Which execution branch was selected?
What is the current retry attempt count?
What is the remaining time budget?
What exception or state exists at the observation point?
```

A dynamic observation point can add data at the target location using collection types supported by the runtime. Depending on product capabilities, probes can log info, measure values, or add other observations. Do not assume every probe type shares the same data shape and lifecycle.

Unlike modifying code, you can adjust observations on an already prepared process without re-releasing the application just to add that point. However, installing or upgrading the tracer, enabling startup flags, and meeting baseline requirements may still require a restart or deployment.

Dynamic Instrumentation is not a mechanism for arbitrarily altering business logic. Nor should it be treated like a traditional debugger that pauses the entire application at a breakpoint. Even without intentionally pausing threads for interactive stepping, observation still carries cost and limits.

## 3. Placing Dynamic Instrumentation Alongside Other Signals

| Tool or Signal | Primary Question | When Do You Need Dynamic Observation? |
|---|---|---|
| Metrics | How do load, errors, latency, and resources change? | When you need the code state behind a shift |
| APM traces | Which execution flow and dependencies are involved? | When a span lacks context from a specific branch |
| Existing logs | What events did the application already emit? | When needed details were not logged at the right point |
| Continuous Profiler | Which stacks correlate with resource usage per profile type? | When you need concrete values or states not measured by profiles |
| Dynamic Instrumentation | What is observed at the selected code location? | When you have a clear hypothesis and can collect narrowly |

Do not use probes to replace all long-term logging. If certain data is needed for ongoing operations, consider moving it into formal instrumentation or code after understanding the issue.

Likewise, do not scatter probes everywhere to hunt randomly for causes. Use metrics and traces first to narrow down the `service`, `version`, timeframe, and processing stage.

## 4. Layers of Prerequisites to Check

Enablement and usage prerequisites can be divided into four layers:

1. **Organization and permissions:** feature availability, appropriate user permissions, and managed data scope.
2. **Collection platform:** tracer/Agent, network paths, Remote Configuration, and data ingestion meeting requirements.
3. **Application process:** compatible runtime, required components loaded, enablement configuration active, and accurate metadata.
4. **Probe and workload:** target exists in the artifact, probe is installed, code executes past it, and capture conditions are met.

One layer working does not automatically make the others work. For example, functioning APM proves part of the telemetry path, but does not guarantee Remote Configuration or Dynamic Instrumentation is ready on that process.

Before making changes, identify which layer you are inspecting. This avoids tweaking `version` or metadata when the real reason is that execution never reached the probe location.

## 5. Runtime and Tracer Prerequisites

Record at minimum:

| Component | Questions to Answer |
|---|---|
| Language and runtime | Is it supported for the feature and probe type you need? |
| Runtime version | Does it fall within the deployment's compatibility range? |
| Tracer or related library | Which version is actually loaded in the process? |
| Startup mechanism | Is instrumentation loaded at the right time and in the right process? |
| Agent or connection path | Does it meet requirements for the configuration in use? |
| Framework and packaging | Does it affect locating classes, methods, or source locations? |
| Artifact | Does it match the exact code/version you are looking at? |

For Java, pay attention to which artifact the JVM runs and how the Java tracer is actually attached. Having a tracer JAR inside a container does not prove the JVM used it. A different startup command or wrapper script can prevent the intended configuration from reaching the process.

Do not assume tracing support for a framework means every location in that framework supports every probe type. Class loading, runtime-generated code, optimizations, or probe-type limits can make a target unsuitable.

When a workload runs multiple processes, verify the exact process serving the target requests. A healthy sidecar or admin process does not prove the application process has the capability enabled.

## 6. Remote Configuration Is the Control Plane

Dynamic Instrumentation requires a mechanism to deliver probe configurations to the running application per deployment design. For setups using Remote Configuration, check the entire config delivery and application path, not just APM span shipping.

```mermaid
flowchart LR
    U[Operator creates probe config] --> C[Configuration system]
    C --> R[Supported Remote Configuration path]
    R --> A[Instrumentation component in application]
    A --> P[Probe applied at target]
    P --> T[Observation data]
    T --> V[Viewer and investigation UI]
```

This diagram is conceptual; exact Agents, endpoints, and transport mechanisms depend on the environment. Do not infer that all telemetry shares one endpoint or the same shipping path as spans.

Practical questions include:

- Is Remote Configuration enabled on all required components?
- Are organization, Datadog site, and environment correct?
- Do proxies, TLS, firewalls, and routing allow the required connections?
- Are intermediate components at sufficient versions and properly configured?
- Does the process receive and report probe application status?

Do not place API keys or tokens into logs to test connectivity. Use permitted status and diagnostic information, sharing only fields needed for troubleshooting.

## 7. The Observation Data Path Is a Separate Prerequisite

Successful probe delivery does not prove captured data reached the backend. Once code runs, data still passes through buffers, limits, processing steps, or a dedicated transport path.

Therefore separate:

```text
Control path: probe configuration to the application.
Data path: observation output from the application to the query UI.
```

If the control path fails, the probe may never be applied. If the data path fails, the probe may hit without visible data. Both scenarios require different evidence and remediation.

Also check collection/shipping latency, search time range, and data read permissions. Widening the time range can reveal delayed data, but should not substitute for investigating transport errors.

## 8. Identity Tags Must Point to the Right Workload

Use `service`, `env`, and `version` consistently to select the application and correlate with traces/logs. Example identity settings for a Java deployment supporting these variables:

```text
DD_SERVICE=checkout-api
DD_ENV=staging
DD_VERSION=checkout-42
DD_DYNAMIC_INSTRUMENTATION_ENABLED=true
```

This is a partial configuration example, not a complete enablement command for all environments. Verify that the runtime/tracer supports the variables, configuration precedence, and remaining prerequisites. Some startup changes may require a restart depending on deployment method.

There is no API key in the application example. Credential management and Agent configuration must follow your architecture—never copy secrets into code or probe messages.

During a rollout, the same service may run multiple versions. If a code location exists only in `checkout-42` while a probe targets `checkout-41` as well, status and output across instances will differ. Scope narrowly before expanding.

`version` must match the actual artifact. Putting a new `version` tag on a process running old code can cause you to target nonexistent source locations.

## 9. Usage Permissions and Data Read Permissions

Creating observation points and reading the captured data are two capabilities that may require separate governance. Users need permissions matching both their actions and the services they own.

Confirm within your organization:

- Who is allowed to create, edit, enable, and disable probes?
- Who is allowed to read captured observation data?
- Which environments or services are permitted for use?
- Under what policies is captured data stored and accessed?
- Are configuration changes audited with clear ownership?

Exact role names, permissions, and product tiers depend on your active Datadog setup. Do not rely on a role name from another organization to conclude the current user has access.

A probe can expose runtime state not written by normal logs. Hence, current log-read permissions do not automatically cover the full scope of newly captured data. Define required data before choosing broad captures.

## 10. Source, Symbols, and Code Locations

A method or source-location probe must map accurately to actually executing code. Checks depend on runtime and probe type:

```text
Are the class/module names exact?
Does the method have overloads or a signature to disambiguate?
Does the line number belong to the exact artifact/version?
Has the class loaded or is the target available via supported mechanisms?
Is required debug/symbol information preserved?
Was the code generated, renamed, optimized, or packaged differently?
```

Source on the repository's current branch may differ from production code. Lines in a newer version may not exist in an older version. Use the artifact and build metadata to pick the exact location.

Having symbol or line mappings does not guarantee every local variable is readable at every point. Optimizations, variable scoping, and capture limits affect available data. If a variable is missing, do not immediately assume the probe did not run.

If using a method probe, verify the method is invoked on the expected execution path. Wrappers or proxies can mislead you into targeting an outer layer while the real logic sits elsewhere.

## 11. Selecting a Probe From a Hypothesis

Example of a well-formed question:

> In version `checkout-42`, was the fallback branch chosen because remaining time budget ran out before calling inventory?

This question suggests minimal data:

- `version` and operation.
- Stable branch code.
- Remaining time budget or decision state if available.
- Retry attempt count if needed.

You do not need to capture the entire request body, user object, or every order field to answer that question.

A probe plan should specify:

```text
Location:
Service/env/version scope:
Observation condition:
Data to capture:
Rate or volume limit:
Expected active duration:
Signal sufficient to answer the question:
Disable method and responsible owner:
```

If you cannot yet state what would confirm or refute the hypothesis, narrow down further with traces and metrics before creating a probe.

## 12. Conditions, Capture Limits, and Cost Are Distinct

A probe may have a condition to capture only when state matches and a rate or data limit per product capabilities. Understand at which step each mechanism applies.

Distinguish:

- How many times code passes the probe point.
- How many times the condition is evaluated.
- How many times capture is permitted.
- How many records are queued and shipped.
- How many records are ultimately queryable.

Limiting record count does not mean zero overhead on skipped evaluations. The probe may still evaluate conditions or perform checks before deciding not to capture, depending on implementation.

Do not place complex expressions on a hot path merely because output is emitted infrequently. Use the supported expression language and operations, avoiding assumptions that arbitrary methods or business logic can run inside a probe.

If your environment has TTLs or auto-expiration, verify it actually applies to that probe type. Do not assume every probe disappears automatically after a fixed interval.

## 13. Minimal Capture and Object Limits

Runtime data can be huge or sensitive. An object graph can traverse into requests, sessions, tokens, payloads, or large collections. Pick capture limits matching your question and tool capabilities.

Dimensions to control when supported:

| Dimension | Why Limit It |
|---|---|
| Object depth | Avoid traversing too far beyond relevant state |
| Collection item count | Avoid capturing huge lists in full |
| String length | Reduce payload size and risk of capturing unwanted data |
| Fields/variables captured | Capture only values needed to test the hypothesis |
| Frequency | Prevent high data volume on hot paths |
| Active duration | Keep probe aligned with investigation lifecycle |

Exact setting names and ranges depend on the runtime. Do not treat limits as universally available or as an absolute guarantee that no sensitive data can escape.

First test with synthetic data in staging to inspect what an actual record contains. Check the message, metadata, stack, and captured objects—not just the variable names selected in the UI.

## 14. From Probe Creation to Visible Data

A helpful diagnostic state model is:

```text
Declared
    → valid configuration
    → distributed
    → received by process
    → target instrumented
    → code executed through target
    → condition and limits allow capture
    → data transmitted
    → data visible in query scope
```

This is a mental model, not an exact list of status labels across every Datadog UI.

If a probe is waiting for a target or class to load via supported mechanisms, it is not necessarily a permanent failure. If test traffic does not pass through that location, having zero records can be expected.

Conversely, a "created" status proves only that configuration exists on the control plane. You need process status and actual output to verify the investigation has evidence.

Do not change multiple layers at once. Find the last step with solid evidence and inspect the next step; this is usually clearer than repeatedly toggling the entire feature off and on.

## 15. Correlating With Traces and Asynchronous Context

Dynamic observation data can correlate with APM or logs depending on runtime and configuration. When an observation point executes inside an active tracing context, integration can link directly to the associated execution.

However, do not assume every capture carries a Trace ID:

- Code may run in background jobs without an entry span.
- Context might not propagate across `Executor` or reactive boundaries.
- The probe type or integration may not provide expected linking.
- The trace might not be retained under collection or retention policies.

Lacking a linked trace does not prove the probe is broken. First inspect the code path and capture status. Conversely, matching `service` and timestamp is not enough to assign a snapshot to a specific request.

Never manually copy a previous request's Trace ID into a global variable to "fix" correlation. Context must belong to the actual execution and be cleaned up when workers are reused.

## 16. Evaluating Overhead by Workload

Even without redeploying code, instrumentation affects the process. Impact depends on probe placement, hit frequency, conditions, captured data, serialization, buffering, and environment.

Monitor before and after:

- Latency and tail latency of the relevant execution path.
- Errors, timeouts, and business outcomes.
- CPU, memory, allocations, and GC.
- Throughput plus queues/pools if the workload uses them.
- Observation data volume, shipping delay, and collection errors.

Compare against the same workload cohort. Rising CPU during rising traffic cannot be blamed solely on the probe; yet regressions should never be ignored simply because the tool is built for production use.

Start with a narrow target and small data volume. When expanding, follow new questions and measure impact. Never cite an overhead percentage observed on another application as a guarantee for the current one.

## 17. Disabling and Cleaning Up Probes

A probe should have a responsible owner and termination criteria. Once the question is answered, disable or delete it via supported mechanisms and verify application status across relevant processes.

Distinguish:

```text
Disable requested.
Process received and applied the change.
No new captures occur under verification checks.
Previously shipped data remains subject to retention policy.
```

Configuration propagation latency or buffered records may remain. Therefore, inspect the timestamp and source of a record appearing after disabling rather than immediately concluding the probe is still capturing now.

Deleting a probe does not delete already stored historical data. Managing historical data is separate under product features and organizational policies.

If the information is needed long-term, convert findings into controlled code changes or formal instrumentation. Temporary probes must not become silent dependencies in operational workflows.

## 18. Troubleshooting Matrix When Data Is Missing

| Symptom | Layer to Check First |
|---|---|
| Feature missing or unable to create probe | Product availability, permissions, and org scope |
| APM works but process does not receive probe | Runtime/tracer capability, Remote Configuration, and control path |
| Probe targets wrong application | `service`/`env`/`version` and actual process |
| Class/method/line not found | Artifact, source mapping, target name, and runtime limits |
| Probe installed but zero captures | Whether workload executes path, conditions, and capture limits |
| Captures occur but variables missing | Variable scope, optimizations, symbols, and capture settings |
| Hit signs present but no visible data | Transport path, buffers, limits, query timeframe, and read permissions |
| Only some instances work | Rollout, tracer versions, config, or inconsistent artifacts |
| Data does not link to traces | Active context at execution point and association capability |
| Latency or GC spikes after probe | Hit frequency, expressions, capture size, and actual load |

Do not let a generic status like "Agent healthy" replace targeted checks. A healthy Agent is useful evidence, yet says nothing about code locations, capture conditions, or user query permissions.

## 19. Scenario: Flag Enabled Correctly Yet Probe Stays Inactive

A Java service in staging has Dynamic Instrumentation enabled. APM spans arrive normally. An operator creates a probe on a new method, yet sees no data.

Ordered checks show:

1. `service`/`env` metadata matches, but some instances still run `checkout-41`.
2. The method exists only in `checkout-42`.
3. Test requests mostly hit the older instances.
4. One new instance has the right target, yet did not receive Remote Configuration due to differing connection settings.

Two prerequisites failed: workload never reached the right code, and the control plane was inconsistent. Toggling the enablement variable again will not fix this.

Only after targeting the right version, verifying config distribution, and sending controlled requests along the path does meaningful data appear. Conclusions must state the verified instances and scope rather than claiming the whole fleet is ready from one record.

## 20. Scenario: Probe Produces Data Yet Fails to Answer the Question

A probe captures the entire order object at the entry of the confirmation method. Output is massive and hard to read, yet still does not show why the fallback branch was taken because that decision happens later.

Improvements:

- Move the observation point to the appropriate decision boundary.
- Capture only branch code, attempt count, and remaining time budget if available.
- Narrow `version` and conditions to focus on target cases.
- Correlate with dependency traces and request outcomes.
- Check overhead and disable the probe once evidence suffices.

Capturing more data does not automatically improve diagnostics. A small capture in the right place is usually far easier to verify than a huge object graph unrelated to the hypothesis.

## 21. Hands-On Exercise: Enabling Capability and Verifying Probes

Use a lab environment, synthetic data, and a simple method with a known call path. Keep load low so the exercise tests mechanics rather than load capacity.

Steps:

1. Record runtime, tracer, Agent or connection path, artifact, and metadata.
2. Confirm the feature and probe type are supported in that combination.
3. Apply enablement config per deployment workflow and verify at the process level.
4. Verify both the Remote Configuration path and the data path.
5. Create a narrow probe at a valid method or location, capturing only necessary synthetic values.
6. Send normal calls alongside one case matching the capture condition.
7. Inspect applied status, received records, and actual fields.
8. Compare key application metrics before/after under the same small workload.
9. Disable the probe, confirm the change reached the process, and verify no new captures occur under appropriate checks.

Record each result separately:

```text
Capability active:
Probe config received by process:
Target instrumented:
Code executed past point:
Conditions/limits allowed capture:
Data reached viewer:
Data sufficient to answer question:
Probe cleaned up:
```

If stopped at any step, document the evidence and missing prerequisite. Never mark all steps passed simply because the UI allowed creating the probe.

## 22. Dynamic Observation Plan Template

```text
Question and hypothesis:
Service / env / version:
Matching artifact and source:
Runtime / tracer / Agent or connection path:
Verified compatibility:

Baseline prerequisites:
Capability active:
Remote Configuration working:
Data path working:
Action / read permissions:

Probe:
Type and location:
Instance/version scope:
Condition:
Values to capture:
Limits and active duration:
Data to avoid:

Verification:
Workload generation method:
Apply/hit/capture/delivery evidence:
Overhead evaluation metrics:
Association with traces/logs:

Wrap-up:
Conclusions reached:
Unproven aspects:
Disablement method:
Responsible owner:
Is a formal code change required?:
```

This template binds every probe to a purpose and lifecycle. It also helps teammates continue investigations without guessing why an observation point exists.

## 23. Self-Check Questions

1. Why is setting an enablement configuration variable insufficient to prove Dynamic Instrumentation is active?
2. Does successful APM span shipping prove Remote Configuration works?
3. How do the control plane and data plane differ?
4. Before placing a line probe, how should you verify source and artifact alignment?
5. Why is a missing variable in a capture insufficient to conclude the probe was not hit?
6. Does capping captured record count reduce overhead on every probe hit to zero?
7. What data would you pick to check a fallback branch without capturing the whole request?
8. During a multi-version rollout, what conditions can cause instances to report different statuses?
9. Besides a broken probe, what explains missing trace links?
10. What should you measure to evaluate a probe's impact on the application?
11. Does disabling a probe automatically delete already captured data?
12. When should a finding from a temporary probe be converted into formal instrumentation?

Treat enabling Dynamic Instrumentation as a verifiable chain of prerequisites: runtime ready, config delivered to the right process, target instrumented, code genuinely executed, and useful data received. A good probe answers one clear question, collects just enough detail, and terminates once its purpose is complete.