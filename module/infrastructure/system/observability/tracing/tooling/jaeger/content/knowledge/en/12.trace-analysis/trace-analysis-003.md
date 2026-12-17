# Collapsing, Expanding, Finding, and Filtering Spans in Large Traces

## Objectives

A single trace can contain hundreds or thousands of spans when a request traverses multiple services, fans out to many dependencies, processes batches, or runs asynchronous workflows. When opening a large trace in the Jaeger UI, the full span tree and timeline can become hard to read. Analysts need to collapse unrelated branches, expand the exact branch under investigation, find notable operations or metadata, and filter results to focus on what matters.

Jaeger v2 stores and queries traces sent via OpenTelemetry/OTLP. In the trace detail view, collapse/expand actions help navigate the parent-child structure; in-trace span search helps locate an operation or content to inspect. Filters on the Search page narrow down the trace set before opening details. It is important to distinguish three scopes: filtering traces in Query, finding spans inside a single trace, and collapsing branches purely to change display.

After this lesson, you will be able to:

- Read the span tree and timeline of a trace with many branches.
- Collapse or expand a single span, a branch, and the entire tree for navigation.
- Find spans by operation name or information displayed in span details.
- Use service, operation, duration, tags, and time range to filter traces before opening them.
- Distinguish hiding/showing in the UI from removing data from storage.
- Analyze large traces while preserving parent-child relationships and the critical path.
- Identify when instrumentation needs improvement, noise reduction, or sampling.

## Why Are Large Traces Hard to Analyze?

A request can generate many spans as services call one another, access databases, send messages, execute retries, or run parallel tasks. A parent span often encompasses many child spans; each branch may continue into multiple nested layers of operations. When all branches are expanded, it is difficult to tell which part lies on the critical path and which is merely auxiliary work.

For example, a payment request might have the following structure:

```text
checkout HTTP server
├── validate order
├── customer HTTP client
│   └── customer HTTP server
│       └── customer database query
├── inventory fan-out
│   ├── inventory item A
│   │   └── inventory database query
│   ├── inventory item B
│   │   └── inventory database query
│   └── inventory item C
│       └── inventory database query
├── payment HTTP client
│   └── payment HTTP server
│       ├── fraud check
│       └── payment database write
└── publish order event
```

If every branch is expanded, even a single trace can span multiple screens. If you only look at total duration, you do not yet know which branch caused the delay. If you collapse too aggressively, you might miss an error span or an abnormal dependency. Therefore, navigation actions should be driven by specific investigation questions.

## What Do the Span Tree and Timeline Show?

Jaeger's trace detail view presents span relationships structurally and temporally. The span tree shows which span is the parent and which is the child. The timeline shows each span's start time and duration, revealing whether operations run sequentially or in parallel.

```mermaid
flowchart TD
    A[checkout server] --> B[customer client]
    A --> C[inventory fan-out]
    A --> D[payment client]
    C --> E[item A]
    C --> F[item B]
    C --> G[item C]
```

```text
Time (ms)           0        200       400       600       800
checkout server     [========================================]
customer client       [==========]
inventory fan-out        [====================]
  item A                  [======]
  item B                  [==========]
  item C                    [=======]
payment client                         [=============]
```

The diagram is illustrative. Real traces may have multiple root spans if data is stitched in special ways, span links across traces, or asynchronous operations that do not fit a simple parent-child tree.

### Span Tree

The span tree helps answer:

- Which operation is the entry point of the request?
- Which service created the child span?
- Which branch contains database or RPC calls?
- Did an error occur in the parent span or deep inside a dependency?
- Are there multiple parallel branches or multiple nested call layers?

A child span can be collapsed together with its descendants in the UI. Collapsing does not alter parent IDs, Trace IDs, or stored data; it only reduces the amount of detail currently shown.

### Timeline

The timeline helps answer:

- When did a span start and end?
- Which branches run in parallel?
- In which operation does a large wait gap appear?
- Does a child span fall within the parent span's time interval?
- Are there retries or repeated sequential calls to a dependency?

A long span bar does not automatically mean that operation caused all the latency. A parent span normally covers its child spans; adding parent and child durations double-counts time. Compare intervals and locate the critical path.

## Collapsing and Expanding in the Jaeger UI

On the trace detail page, the Jaeger UI displays spans by service, operation, and parent-child relationship. Depending on the UI version, controls may appear as arrow/caret icons next to a span, expand/collapse actions on the span row, or tree-wide controls.

### Collapsing a Branch

1. Open the trace to analyze from the Search page.
2. Locate a parent span representing a less relevant branch, such as `customer HTTP client`.
3. Use the collapse control next to that span.
4. Observe the child spans disappear from view while the parent span remains for context.
5. Continue analyzing the remaining open branches.

Collapsing branch by branch works well when you have identified a non-critical dependency but still want to keep the parent operation visible to understand its place in the request. For instance, when investigating payment latency, you can collapse the customer branch and expand payment.

### Expanding a Branch

1. Locate a span with signs worth investigating, such as long duration or error status.
2. Expand the parent span to reveal its child spans.
3. Continue expanding layer by layer until you find the specific operation.
4. Select the suspect span to inspect attributes, events, status, and resource.

Expanding layer by layer preserves structural orientation. Expanding the whole tree from the start can push relevant sections far down the page and make comparison harder.

### Collapsing or Expanding All

Some Jaeger UI versions provide controls to collapse or expand many spans at once. Use tree-wide actions when you need to:

- Collapse all to restart from the root spans.
- Expand all when the trace is small or you need to view the entire structure.
- Restore an overview before switching to another branch.

For very large traces, expanding everything can slow down the interface and increase scrolling. Prefer expanding gradually by branch rather than always displaying every span.

Button labels and control positions vary across Jaeger UI versions. If no tree-wide button is available, use the caret on individual spans to control branches. Collapsing/expanding is not a delete, filter, or modification of the trace in storage.

## Finding Spans Within a Trace

When a trace is open, you need to find a specific operation without reading hundreds of spans sequentially. Some Jaeger UI versions include an in-trace find tool, typically shown as a span search box or magnifying glass icon inside trace detail. This tool helps locate spans by content supported by the UI, such as operation names or displayed values.

General workflow:

1. Open trace detail.
2. Open the span search tool if your UI version provides one.
3. Enter the operation name or string to search, such as `payment`, `SELECT`, or `inventory`.
4. Step through matching results and select a span to view details.
5. Confirm service, operation, duration, and parent span before drawing conclusions.
6. Clear the search string to return to the full view.

Search scope and how matches are displayed depend on the Jaeger UI version. Some interfaces only highlight or jump to matching spans without necessarily removing non-matching spans from the trace. Never treat a Find action as evidence that unmatched spans were deleted from the data.

### Finding by Operation Name

Operation names are usually a good starting point because they describe the kind of work, for example:

- `HTTP GET /orders/{id}`
- `POST /payments`
- `SELECT orders`
- `inventory.reserve`
- `kafka process order.created`

Operation names should be stable and meaningful. If every request embeds dynamic IDs into the operation name, traces become hard to search and the system may generate high cardinality in other analysis components.

### Finding by Attributes, Tags, and Status

If your UI version supports searching within span attributes or tags, you can search for values such as:

- `http.response.status_code=500`
- `db.system.name=postgresql`
- `messaging.destination.name=orders`
- `error.type=TimeoutException`
- `deployment.environment.name=production`

Actual names and values depend on instrumentation and semantic conventions. A span without a given attribute cannot be matched by that attribute. When confirmation is needed, open span details and inspect attributes/events/status rather than relying solely on search strings.

### Browser Find Has Limitations

If the UI lacks a suitable span finder, the browser's Find feature can jump to strings currently rendered on the page. However, it only searches content already rendered in the current DOM; collapsed branches or unloaded data may not be found. Browser Find does not understand Trace IDs, parent-child relationships, tags, or status and is not a substitute for Jaeger's search tools.

## Filtering Traces Before Opening Details

When large traces come from an overly broad result set, filter on the Search page first. This reduces the number of traces to open and differs from finding spans inside a single trace.

Commonly used criteria include:

| Filter | Effect |
|---|---|
| Service | Returns only traces containing the selected service |
| Operation | Narrows by the service's operation |
| Time range | Bounds the window in which traces occurred |
| Min/Max Duration | Selects traces by overall duration |
| Tags | Selects traces with matching metadata, if storage supports searching |

Example when investigating a payment error:

1. Select service `payment-service`.
2. Set the time range around when the incident occurred.
3. Select the payment-processing operation.
4. Add an error status condition if spans are instrumented with the corresponding tag.
5. Limit duration if you only care about requests exceeding an SLO threshold.
6. Open a representative trace and use the span finder to locate the specific operation.

The Trace Search filter selects matching traces. When opening a trace, its span tree still contains the trace's data as stored; filtering in Search does not automatically strip non-matching spans from trace detail.

## Distinguishing Find, Filter, and Collapse

These three actions serve different purposes:

| Action | Scope | Result | Modifies stored data? |
|---|---|---|---|
| Find span | One currently open trace | Locates or highlights matching spans | No |
| Filter trace | Search query | Returns only traces matching criteria | No |
| Collapse/Expand | Span tree in trace detail | Hides/shows a branch in the UI | No |
| Filter processor | Ingest pipeline before storage | Drops spans from further export | May prevent spans from being stored |

Distinguishing UI filtering from a Collector filter processor is especially important. An operator collapsing a branch does not lose spans. An operator filtering traces in Search does not alter storage. However, if a Collector filter processor drops spans before the storage exporter, those spans may never appear in Jaeger.

## Workflow for Analyzing a Large Trace

Move from overview to detail in order:

1. **Verify the trace:** check service, operation, Trace ID, and time range.
2. **Read the overview:** check trace duration, span count, status, and participating services.
3. **Identify suspect branches:** find spans with error status, large duration, or dependencies needing inspection.
4. **Collapse secondary branches:** keep parent spans for context while collapsing unrelated dependencies.
5. **Find the target span:** use in-trace Find if available, or navigate by operation tree.
6. **Expand layer by layer:** step down from parent span to child spans until reaching the specific operation.
7. **Read span details:** check service, operation, start time, duration, status, attributes, events, and links.
8. **Compare timeline:** determine which branches are sequential, parallel, or waiting on dependencies.
9. **Restore the view:** clear search criteria and reopen needed branches to check the full path.
10. **Record findings:** document Trace ID, relevant spans, evidence, and root-cause hypothesis.

### Example: Finding a Slow Database Call in a Checkout Trace

A `checkout-service` trace has 450 spans. Total duration is 2.8 seconds. The customer branch finishes quickly, the inventory fan-out branch has many items, and the payment branch contains a database write.

- Collapse the customer branch since it is unrelated to the symptom.
- Expand the payment branch.
- Search for `payment database write` or the corresponding operation name.
- Inspect duration, DB attributes, status, and events.
- Compare the client span calling payment against the server span and database child span.
- Reopen the inventory branch to confirm whether it ran in parallel and whether it lies on the critical path.

If the database write occupies nearly all of the payment server span's time, that is an investigation lead. Still, verify connection pool, locks, query plan, and database logs before concluding the cause. Traces show observed time at instrumentation boundaries; they do not automatically explain everything happening inside the database.

## Preserving Parent-Child Context While Navigating

When collapsing and expanding, always retain the parent span as an anchor. The parent span helps identify which request an operation belongs to and which service created it. When you find a suspect span, check its Parent Span ID to know where the operation was invoked from.

Some traces contain span links instead of direct parent-child relationships. For example, a consumer processing messages might start a new trace and link to the producer's context. The displayed tree may not place the producer span as the parent of the consumer span. When investigating messaging or fan-in workflows, check links in span details rather than looking only at the tree.

If a trace is stitched from multiple sources or has multiple root spans, do not force every operation into a simple single tree. Use Trace ID, Span ID, Parent Span ID, and links to understand the actual structure.

## Large Traces and UI Performance

Traces containing thousands of spans can force the browser to render many rows, compute timeline positions, and hold extensive span details in memory. The following habits reduce cognitive load and improve navigation:

- Open traces via Search using specific service/time range filters.
- Collapse unrelated branches before expanding another branch deeply.
- Use Find to jump to known operations instead of scrolling manually.
- Open only needed span details and close panels when done.
- Record the Trace ID and note target spans so another team can reproduce the investigation.
- If traces are routinely huge, review whether instrumentation is creating overly granular or repetitive spans.

Do not remove spans solely to make the UI easier to read if those spans are needed for investigation. Separate presentation issues from data collection issues. You can retain full traces in storage while choosing appropriate display and query workflows.

## When to Reduce the Number of Generated Spans

If traces are huge because instrumentation emits spans for every small loop or cache lookup, consider improving instrumentation:

- Use stable, meaningful operation names.
- Avoid creating spans for trivial operations that bring no investigative value.
- Use events for internal milestones rather than creating excessive child spans, when semantics fit.
- Standardize routes and attributes to simplify searching.
- Use intentional sampling to manage trace volume while ensuring error/slow traces are retained as required.
- Use tail sampling when decisions must rely on final outcomes, with properly designed buffering and Trace ID-based routing.

Do not use a filter processor to drop spans just because the UI feels cluttered without evaluating the impact on trace completeness, dependency graphs, and debuggability. A seemingly small span may hold vital evidence about an error or latency spike.

## Diagnosing When a Span Cannot Be Found

| Symptom | Possible cause | How to check |
|---|---|---|
| Find returns no results | String mismatch, span is hidden, or UI only searches loaded content | Clear search, expand relevant branches, and inspect span details |
| Span does not exist in trace | Span was not created, dropped by sampling, exporter error, or Collector filter | Check SDK, OTLP receiver, processors, and storage exporter |
| Collapsed branch makes it unclear if span still exists | Branch is hidden in the UI | Expand parent or use Expand all if supported by UI version |
| Searching by tag finds nothing | Attribute not instrumented or semantic convention name differs | Open span details and confirm actual key/value |
| Trace detail has fewer spans than expected | Head sampling, tail sampling, filter, or export failure | Check span counts at SDK, Collector, and storage |
| UI loads slowly | Trace has too many spans or browser must render too many rows | Collapse branches, narrow traces from Search, and review instrumentation volume |
| Expected child span missing under operation | Propagation broken or relationship represented via link | Check Trace ID, Parent Span ID, and span links |

Isolation steps:

1. Verify the Trace ID and open the correct trace.
2. Expand the relevant parent span and search for the operation again.
3. Check span details, attributes, events, and links.
4. If the span is genuinely absent, check instrumentation and context propagation in the service that creates the span.
5. Check SDK sampling, OTLP export, Collector filter/sampling, and storage exporter.
6. Compare accepted span counts with stored span counts if corresponding metrics exist.

## Guided Practice

### Exercise 1: Navigating the Span Tree

1. Pick a trace with multiple services and many child spans.
2. Record the Trace ID, total duration, and visible span count.
3. Collapse an unrelated branch.
4. Expand a branch with long duration or error status.
5. Use tree-wide Expand/Collapse if your UI version supports it.
6. Confirm that collapsing/expanding does not alter span data inside the trace.

### Exercise 2: Finding an Operation Inside a Trace

1. Open a trace with database and HTTP spans.
2. Use the in-trace Find tool if available to search for `SELECT` or a database operation name.
3. Select a matching span and inspect attributes, events, and status.
4. If Find does not support the attribute you want, navigate to the span and inspect its details directly.
5. Record the service, operation, Span ID, and Parent Span ID.

### Exercise 3: Combining Search Filters and Trace Detail

1. On Search, filter by service and time range.
2. Add Min Duration or an error tag to narrow traces.
3. Open one resulting trace.
4. In trace detail, collapse secondary branches and locate the failing span.
5. Compare the result with a successful trace of the same operation.

### Exercise 4: Analyzing a Trace with Span Links

1. Choose a trace with messaging operations or an asynchronous workflow.
2. Locate the consumer span and open its details.
3. Inspect the links section if present.
4. Match the linked Trace ID/Span ID with the corresponding producer trace.
5. Explain why this relationship does not necessarily appear as a parent-child branch.

## Large Trace Analysis Checklist

- [ ] Confirmed the exact Trace ID, service, and time range.
- [ ] Checked total duration and span count before navigating.
- [ ] Used Collapse to hide unrelated branches while keeping parent context.
- [ ] Used Expand layer by layer to locate the target span.
- [ ] Used in-trace Find if supported by the UI version.
- [ ] Distinguished Find/highlight from trace filtering and filter processors.
- [ ] Checked operation, status, attributes, events, and links on suspect spans.
- [ ] Inspected the timeline and critical path without summing parent/child durations.
- [ ] Checked Parent Span ID and Span links when the tree does not show the full relationship.
- [ ] If spans are missing, checked sampling, propagation, processors, exporter, and storage.
- [ ] Recorded Trace ID, Span ID, and evidence so others can reproduce the investigation.

## Key Takeaways

Collapse/Expand changes how the span tree is displayed; Find locates spans within a trace; Search filters select traces before opening details. None of these three actions modify stored data. When analyzing a large trace, preserve parent context, expand branch by branch, inspect span details and the timeline, and use Trace ID, Span ID, Parent Span ID, and links to preserve relationships. If a span does not exist in the trace, investigate instrumentation, sampling, and the pipeline rather than confusing it with UI collapsing.

## References

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — Jaeger architecture, Query, and UI.
- [Jaeger User Guide](https://www.jaegertracing.io/docs/2.23/user-guide/) — Search, trace detail, and trace analysis operations.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — Querying traces and retrieving trace detail data.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — Span, parent context, events, links, and attributes.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — Propagating trace context across services.
