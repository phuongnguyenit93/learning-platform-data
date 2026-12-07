# Distinguishing Automatic and Manual Instrumentation

A trace may show that an API called a database in 200 ms, yet fail to explain whether the remaining time was spent validating an order, calculating discounts, or waiting on an internal step. Automatic instrumentation typically provides familiar technical boundaries. Manual instrumentation adds application-meaningful operations that tools cannot infer on their own.

The two approaches complement each other. Choosing the right scope keeps traces clear enough to investigate errors and latency while avoiding creating too many spans, duplicating the same operation, or recording sensitive data.

This lesson uses Datadog APM and a backend application for illustration. Initialization methods, API names, and support coverage depend on language, tracer, framework, and version. Code snippets labeled pseudocode illustrate operation lifecycle, not runnable APIs to copy verbatim.

## 1. Learning Objectives

After this lesson, you can:

- Explain what data instrumentation produces and how it differs from the Agent receiving traces.
- Distinguish automatically deploying a tracer from automatically observing operations.
- Choose which operations to keep automatic and which require manual additions.
- Design span boundaries, names, attributes, and lifecycles.
- Maintain proper context across synchronous and asynchronous flows.
- Avoid duplicate spans when combining multiple instrumentation mechanisms.
- Verify real traces along with overhead, data content, and collection policies.

You should know that a trace consists of multiple related spans and a request may cross multiple services. You do not need to modify production applications to do the exercises.

## 2. What Is Instrumentation?

Instrumentation is attaching an observation mechanism to application execution to generate telemetry data. Within tracing scope, it records operations as spans containing information such as:

- Start and end timestamps.
- Service identity along with environment and version context.
- Operation type and resource per the instrumentation model.
- Relationships to other spans.
- Attributes, error status, or related details as supported.

You can view the data path:

```mermaid
flowchart LR
    A[Application work] --> B[Instrumentation creates and finishes spans]
    B --> C[Tracer / SDK processes and exports data]
    C --> D[Agent or receiver per deployment]
    D --> E[Datadog APM]
```

An Agent with a running APM intake does not automatically know what every internal application function did. If an operation is not instrumented at the source or through a suitable observation mechanism, the Agent cannot reconstruct the entire structure from a completed request.

### Traces do not record everything by default

Only what is instrumented, exported, and retained according to policy can be queried. Sampling, data processing, and retention periods also affect the visible trace set.

Not seeing a span is not enough to conclude an operation did not occur. You need to verify whether it falls within instrumentation coverage and whether the data pipeline has been checked.

## 3. Automatic Instrumentation Operates at Supported Boundaries

Automatic instrumentation uses tracer mechanisms or integrations to observe supported libraries, frameworks, and operations. Depending on the language, it may hook in at runtime startup, code loading, or through a specific integration mechanism.

Boundaries commonly checked for support include:

| Technical Boundary | Information Potentially Available via Integration |
| --- | --- |
| HTTP server | Operations receiving and handling requests |
| HTTP client | Calls to dependent services |
| Database client | Query operations per instrumentation capabilities |
| Messaging client | Sending or receiving work per supported model |
| Cache client | Operations against cache |

This table does not guarantee every library in these categories is supported. You must verify the library name, version, and actual usage pattern.

### Value of automatic instrumentation

- Creates an observability baseline with less business code modification.
- Applies relatively consistent conventions across supported libraries.
- Can handle context propagation at compatible boundaries.
- Helps start from HTTP, dependencies, and common operations.

### Limitations

Tools may not know whether a piece of code is "calculate order discount" or "check quota." An unsupported library, an unconventional call pattern, or an asynchronous boundary may lack spans or fail to propagate context properly.

Automatic means based on built-in instrumentation rules, not covering every line of code.

## 4. Automatic Deployment Does Not Mean Automatic Instrumentation of All Work

There may be a mechanism to automatically inject a tracer or configuration into workloads. That is how instrumentation is distributed, which is different from which libraries and operations are observed.

Example of layers to separate:

```text
Tracer deployment:
How is the tracer loaded into the process?

Supported instrumentation:
Which frameworks, libraries, and operations produce spans?

Final data:
Which spans are exported, ingested, and retained?
```

A process with a loaded tracer does not prove every dependency produces spans. A pod with standard metadata also does not prove the tracer entered the right application container.

### JVM example

In a supported Java model, the tracer can be loaded via a JVM option:

```text
-javaagent:/path/to/dd-java-agent.jar
```

The path is illustrative. The JVM must receive the option at the right time and the JAR must be compatible with the environment. Subsequent automatic integrations still need to be verified against actual frameworks and libraries.

An attach mechanism or runtime configuration, if available, has its own conditions. Do not assume every runtime version behaves identically to startup initialization.

## 5. Manual Instrumentation Adds Application Semantics

Manual instrumentation uses supported APIs, annotations, or configuration mechanisms to mark a specific operation. It can include:

- Creating a span for a business step with clear boundaries.
- Adding attributes needed for investigation onto an existing span.
- Recording exceptions or error status appropriately.
- Propagating or linking context across boundaries not automatically supported.
- Adjusting names using tracer-supported mechanisms and contracts.

Not every manual addition needs a new span. If you only need an outcome attribute on an existing HTTP operation, adding it to the appropriate span can be clearer than creating a tiny span solely to hold that attribute.

### When it is worth adding a span

An operation is usually valuable to instrument if it:

- Consumes significant time that needs to be separated from the overall handler.
- Has distinct errors or states that need inspection.
- Represents a stable business phase.
- Helps distinguish competing hypotheses.
- Has definable start and end boundaries.

For example, `validate-order`, `calculate-discount`, and `reserve-stock` can be useful. It is not necessary to instrument every addition, getter, or loop just because it is possible.

## 6. Two Views of the Same Checkout Request

Illustrative automatic baseline:

```text
checkout-api: HTTP request
├─ database client: read cart
├─ HTTP client: call payment
└─ database client: save order
```

After adding purposeful manual steps:

```text
checkout-api: HTTP request
├─ validate-order
│  └─ database client: read cart
├─ calculate-discount
├─ charge-payment
│  └─ HTTP client: call payment
└─ persist-order
   └─ database client: save order
```

This is a semantic model, not the default operation names of a specific tracer.

Automatic spans for database or HTTP clients remain valuable. Manual spans represent broader phases when that perspective is genuinely needed.

### Nested spans are not independent durations to sum

If `charge-payment` encloses the HTTP call, summing the durations of both the parent and child spans counts that time multiple times.

A parent span longer than its child spans may contain processing, waiting, or uninstrumented gaps. The difference does not by itself prove a specific cause; boundaries and supplemental data must be understood.

## 7. Comparing Responsibilities and Trade-offs

| Aspect | Automatic | Manual |
| --- | --- | --- |
| Rule source | Tracer and supported integrations | Application design built on supported APIs/mechanisms |
| Code changes | Potentially minimal at baseline, depending on integration | Usually requires code changes or operation configuration |
| Semantics | Common technical boundaries | Business steps or missing gaps |
| Context | May be handled automatically at supported boundaries | Implementer must maintain it properly in added sections |
| Span lifecycle | Managed by integration per supported behavior | Must ensure proper start, end, and scope |
| Maintenance | Check compatibility and tracer changes | Check when code and workflows change |
| Data risk | Automatic attributes must be evaluated | Can accidentally add inappropriate IDs or payloads |
| Overhead | Depends on workload and configuration | Can grow rapidly if scope is overly granular |

There is no single overhead percentage true for every application or one approach that is always better. Choosing an automatic baseline and then adding targeted manual instrumentation is an easily verifiable workflow, though specific applications still need individual evaluation.

## 8. Designing a Synchronous Span Lifecycle

A manual span typically needs to be created within the active request context, operate in the proper scope, and finish whether execution succeeds or fails.

The following pseudocode illustrates intent, not a runnable Datadog or OpenTelemetry API:

```text
function calculateDiscount(order):
    span = tracer.startSpan(
        name = "order.step",
        resource = "calculate-discount",
        parent = currentContext()
    )
    scope = tracer.activate(span)

    try:
        result = calculateUsingBusinessRules(order)
        span.setAttribute("discount.rule_group", result.ruleGroup)
        return result
    catch error:
        span.recordException(error)
        span.setErrorAccordingToContract(error)
        throw error
    finally:
        scope.close()
        span.end()
```

### Responsibilities illustrated

- The span relates to the current context rather than creating a separate trace when intended as a child step.
- Only bounded rule-group attributes are kept rather than placing the entire order on the span.
- Exceptions continue to be handled per application behavior rather than being swallowed by instrumentation.
- The scope is closed so context does not leak into other work.
- The span is finished via the API mechanism even when an error occurs.

Operation order and resource-closing constructs must follow the actual tracer API. Use the library's scope or resource mechanisms instead of storing the active span in a global variable.

## 9. Annotations and Method Tracing Are Also Scoped Choices

A tracer may support annotations or configuration to trace a method. This marks boundaries without writing full span-management boilerplate.

However, you must confirm:

- Which methods are actually instrumented?
- Was the tracer loaded and are annotations processed?
- Does it create a span on every call, even inside a large loop?
- Does the span carry HTTP/messaging semantics or only a method span?
- If the method returns an asynchronous result, when does the span end?

Annotations are not a mode that automatically understands all business logic. They remain an instrumentation choice defined by the author and require verifying the actual lifecycle.

### Code-free configuration still requires maintenance

Method tracing by class or method name can break during refactoring. Overloads, proxies, or invocation patterns can also affect it depending on the mechanism.

Document the contract along with representative tests. Do not treat a list of method names as permanently accurate just because it lives outside application source code.

## 10. Asynchronous Work: Function Return Does Not Mean Work Is Done

A handler may submit work to an executor and return a future. If a span ends as soon as the function returns the future, it only measures scheduling time, not completion time.

Pseudocode illustrating intent for observing background work:

```text
parentContext = captureContextAtSubmission()

submitAsync(function():
    span = tracer.startSpan("order.background-step", parentContext)
    scope = tracer.activate(span)
    try:
        executeWork()
    catch error:
        recordErrorAccordingToContract(span, error)
        throw error
    finally:
        scope.close()
        span.end()
)
```

This snippet does not fully describe cancellation, timeouts, submission failures, or a specific language's future model. Those paths must be designed according to the actual API.

### Context is not an arbitrarily shared span

Capturing and activating context must use supported mechanisms. Do not save an active scope and share it concurrently across multiple threads unless the API specifies doing so.

If automatic instrumentation already handles the executor or asynchronous framework, improper manual context additions can create redundant or wrong relationships. Check the baseline before editing.

### Define work relationships

Decoupled work, multi-input tasks, or long-running queue processing may require a relationship model different from a simple child span. Linking and propagation mechanisms must align with the tracer, protocol, and observability goals.

Do not force every multi-hour job into a single long-running HTTP request span if the workflow semantics do not fit.

## 11. Inter-Service Propagation Is a Separate Requirement

Having spans in two services is not enough for them to belong to the same trace. Context must be transmitted across the boundary and interpreted by the receiver in configured compatible formats.

Automatic instrumentation for HTTP or messaging clients/servers can handle this within supported integrations. A custom client may require manual additions.

Check:

- Does the sender inject context in the right place?
- Does the receiver extract and use the right context?
- Does any proxy or middleware strip or alter metadata?
- Are propagation formats compatible?
- Is a new root span unintentionally initialized?

### Avoid editing IDs directly

Do not invent or alter trace IDs to force two datasets to look related. Use supported context APIs and verify relationships on an identifiable lab request.

Incoming propagation info from external callers must also be handled according to the system's trust model. Do not stuff secrets or full user state into context-propagation metadata.

## 12. Avoiding Duplicate Spans When Combining Mechanisms

An HTTP handler may already be automatically instrumented by the tracer. Adding a manual span that also represents the entire HTTP request can produce two nearly identical layers in the trace.

Cases to watch for:

- Automatic HTTP client and a manual wrapper representing the same call.
- Annotations combined with manual span creation APIs on the same method.
- Method tracing configuration overlapping existing annotations.
- Multiple agents or SDKs hooking the same library.
- Two bridges or exporters sending the same type of spans due to overlapping configuration.

Do not assume adding another SDK will only fill gaps without duplicating data. Interoperability between Datadog, OpenTelemetry, or bridges must be designed per supported models.

### A business parent span is not necessarily a duplicate span

`charge-payment` may include request preparation, multiple attempts, and result processing. The HTTP client span inside measures one specific call. If the two boundaries are distinct and purposeful, both can be useful.

The distinction lies in the timing contract and investigation question, not simply whether their durations look similar.

### How to verify

Inspect the baseline trace, note existing spans, then add one manual piece in the lab. Compare counts, parent-child relationships, names, durations, and error data. Only disable automatic instrumentation within supported scopes when there is clear justification and evidence.

## 13. Names and Attributes Must Be Stable

A manual operation should have a name describing the type of work, while attributes describe usable context.

```text
Meaningful names or resources:
calculate-discount
reserve-stock
process-order-batch

Names that fragment data:
calculate-discount-for-user-123
reserve-order-987654
```

Service should stay consistent across instances and versions. `env`, `service`, and `version` should align with deployment conventions to correlate metrics and logs.

### Attributes with investigative value

Examples of bounded sets that may be useful depending on need:

```text
order.channel: web / mobile / partner
result.category: success / rejected / dependency_error
discount.rule_group: standard / promotion
```

Do not automatically add all of the above attributes to every span. For detailed IDs, require purpose, authorization, and data policy compliance; also do not default to turning them into tags on custom metrics or trace-generated metrics.

Avoid tokens, passwords, payment details, or unnecessary personal payloads. Exception messages and URLs can also contain sensitive data.

## 14. Technical Errors, Responses, and Business Outcomes

An operation may return "out of stock" without throwing an exception. That can be an expected business outcome. Conversely, an exception may be handled via a fallback and the end user still receives an appropriate response.

Define:

- Which span is responsible for recording technical errors?
- How is a failed dependency call followed by a successful retry reflected?
- Which business outcomes are classification attributes rather than automatically system errors?
- How do HTTP codes, span error status, and log severity relate in the integration?

Do not mark every unsuccessful business branch as an exception just to make APM show red. Likewise, do not erase a dependency error solely because a parent step fell back successfully.

### Instrumentation must not alter application behavior unintentionally

Error-recording code should not swallow exceptions, return different results, or hold resources longer than designed.

If collection fails, instrumentation API and client behavior must be understood so telemetry does not break business paths. Do not assume every client shares the same error-handling or queuing policy.

## 15. Verifying Completeness Within the Chosen Scope

A test suite may include:

| Scenario | Evidence to Confirm |
| --- | --- |
| Normal request | Automatic baseline and manual steps have proper relationships |
| Exception in manual step | Span ends and contains error info per contract |
| Business rejection outcome | Classified correctly, not flagged as an unintended error |
| Slow request | Selected operation has duration matching scope |
| Late async completion | Span ends at the expected point, context does not leak |
| Cancelled or failed async submit | Lifecycle handled without leaving hanging spans |
| Multiple concurrent requests | No mixed context or attributes across requests |
| Across a dependency | Propagation works per supported model |
| After tracer upgrade | No lost coverage or unintended duplicate spans |

You do not need to instrument every branch to complete a test. Choose the decided boundaries and document areas lacking evidence.

### Visible data is a policy-filtered subset

When spans are missing, check both sampling and the export path. A test suite requiring visibility of every trace needs an appropriate lab collection setup, bounded by permissions and budget.

Do not turn on 100% production trace capture just to check one small method. Use separate test sources and load, then restore temporary configuration to its designed state when finished.

## 16. End-to-End Verification from Process to Datadog

A helpful sequence:

1. Confirm the right tracer version is loaded into the right process.
2. Confirm effective `service`, `env`, `version`, and receiver endpoint.
3. Generate a lab request with a clear timestamp.
4. Check relevant instrumentation or export errors without printing secrets.
5. Confirm the Agent or receiver receives and forwards along the pipeline.
6. Find the trace in the right organization, site, and time window.
7. Read span structure, attributes, errors, and duration.
8. Cross-check against code and the known execution scenario.

An HTTP 200 only confirms the request response, not that the trace completed the full path. An Agent receiving traces from another service also does not prove the service under test is instrumented.

When using logs for cross-checking, matching `service`/`env` helps narrow the scope. Correlating a single request also requires compatible context or IDs along with retained data.

## 17. Overhead and Cost Must Be Measured Alongside Coverage

Both automatic and manual instrumentation consume resources to create, process, and export spans. Overly granular scope can increase:

- Spans per request.
- CPU and memory in the tracer.
- Queued export data and Agent pressure.
- Transmitted data volume.
- Product usage and retention costs.

There is no single overhead figure valid for all runtimes, workloads, or configurations. Measure latency, throughput, errors, CPU, and memory under representative conditions.

Compare before/after under the same load and work boundaries. If the after-run emits less data because instrumentation stopped running, low resource usage does not prove good optimization.

### Reduce granularity purposefully

Prioritize steps that distinguish hypotheses. Do not create a span per element in a large loop if a single batch span with a bounded count attribute answers the needed question.

Optimizing span sources and tags is distinct from sampling decisions. Sampling changes which traces or data are kept per the applied mechanism; it does not automatically fix all span-creation costs at the source.

## 18. Maintaining Instrumentation as Part of the Application Contract

When changing frameworks, libraries, tracers, or workflows, check:

- Does automatic integration still provide support?
- Have span names or resources changed?
- Do manual steps still wrap the intended work?
- Does a new operation bypass old boundaries?
- Has async behavior or propagation changed?
- Which names or attributes do dashboards and monitors depend on?

A renamed method can invalidate method-based tracing configuration. A refactor moving work to async can leave an old span measuring only enqueueing.

Record change timestamps and verify new data. History does not retroactively gain spans for previously uninstrumented segments.

## 19. Instrumentation Addition Decision Template

```text
Service / runtime / framework:
Tracer and version:
Service / env / version:
Tracing delivery path:

Existing automatic baseline:
Missing investigation question:
Operation to add:
Start and end boundaries:
Operation / resource names per supported mechanism:
Expected context relationship:

Sync / async / propagation:
Success, error, cancellation, and timeout:
Attributes to keep and value domain:
Data prohibited from recording:
Risk of duplication with existing instrumentation:

Test scenario:
End-to-end trace evidence:
Resource and usage impact:
Downstream dependencies:
Owner and re-verification conditions:
```

This template is not a tracer configuration. Do not put credentials or real user data into test records.

## 20. Thought Exercise

An API already has automatic HTTP server and HTTP client spans. A team adds an annotation to the entire handler, creates an extra manual span for the same HTTP call, puts the request ID in the resource name, and finishes the background processing span immediately upon returning a future.

Propose answers to:

1. Which spans risk boundary duplication?
2. Which business logic part might be worth adding separately, if an investigation question demands it?
3. Why should the request ID not be used as the resource name for every execution?
4. What is the background processing span actually measuring, and which boundary needs to be redefined?
5. How should context be verified across execution flows?
6. When a dependency fails and a retry succeeds, what outcomes must be distinguished?
7. Which test confirms there is no context leakage between two concurrent requests?
8. Which factors should be measured before rolling the new configuration out broadly?

A strong answer purposefully preserves distinct span boundaries, removes unintended duplication, and verifies async behavior along with end-to-end data.

## 21. Self-Check

1. How do instrumentation creating spans and the Agent receiving traces differ in responsibility?
2. How does automatically deploying a tracer differ from automatically instrumenting libraries?
3. Which questions help select a business step for manual instrumentation?
4. When should you add an attribute to an existing span rather than creating a new span?
5. What bugs do managing scope, context, and span completion prevent?
6. How does async cause function boundaries and work boundaries to diverge?
7. Why does having spans in two services not prove propagation works properly?
8. How do nested spans differ from unintended duplicate spans?
9. What evidence confirms coverage, semantics, and overhead after a change?

Answer using a concrete request, an automatic baseline, and one missing operation. Good instrumentation clarifies the behavior under investigation, preserves accurate work relationships, and produces data volume proportional to operational questions.
