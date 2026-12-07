# Inspecting Sensitive Data in Headers, Tags, and Payloads

A trace needs enough context to explain errors or latency, yet does not need to carry the user's entire request. Authorization headers, cookies, query strings, request bodies, or exception messages can contain data outside observability goals. When custom instrumentation turns them into tags or events, information can travel across multiple layers before operators notice.

Inspecting tracing data must start where spans are created, continue through the tracer/Agent/collector, and end at the data actually usable in Datadog. A setting named "obfuscation" or a field absent from the initial screen is not enough to prove the entire pipeline handled it properly.

This lesson builds a verification workflow using synthetic fixtures, requiring no real secrets or customer data. Capture, obfuscation, scrubbing, filtering, and display behaviors depend on language, tracer version, Agent, and actual ingestion path; verify each mechanism in use.

## 1. Distinguishing Application Payloads From Telemetry Payloads

| Concept | Example | Question to Verify |
| --- | --- | --- |
| Application payload | HTTP body, queue message, business parameters | Does instrumentation read/copy any part into traces? |
| Communication context | Headers, cookies, URL, baggage | Which values are forwarded or recorded? |
| Telemetry payload | Spans, attributes/tags, events, and error details sent | What final data leaves each hop? |

An application processing a body with sensitive fields does not necessarily mean the tracer captures the full body. Conversely, disabling body capture does not mean body contents cannot appear inside exceptions or custom tags.

Verify actual configuration and runtime behavior, avoiding both assumptions: "the tracer captures everything" or "the tracer cannot contain sensitive info by default."

## 2. Paths That Put Information Into Spans

```mermaid
flowchart TD
    R[Request, message, and processing data] --> A[Automatic instrumentation]
    R --> C[Custom spans, tags, and events]
    R --> E[Exceptions and stack traces]
    R --> L[Correlated logs]
    A --> T[Tracer/SDK and export path]
    C --> T
    E --> T
    T --> G[Agent/collector along route]
    G --> D[Datadog]
    L --> D
```

Each arrow can create another data location. A rule handling HTTP tags does not automatically cover custom events, exception messages, or logs on the same request.

### 2.1. Header capture

A configuration may capture selected headers as span attributes/tags. Values such as authorization, cookies, or service keys are unnecessary for most performance analysis.

Selecting a short list of header names is not enough: an allowlisted custom header can still carry arbitrary free-form values sent by clients. Check both keys and value domains.

### 2.2. URLs and query strings

Full URLs can contain private codes, emails, or tokens. Normalized routes like `POST /orders/{order_id}` are generally better suited for grouping endpoints.

A stable resource/operation does not guarantee other URL attributes stripped parameters. Inspect resource, HTTP attributes, and related error details.

### 2.3. Application-added tags and events

A call attaching an entire request object onto a span can push numerous fields into telemetry. A `request.received` event might carry a copy of the body even when primary span tags are clean.

Select attributes with clear purpose, type, and value sets rather than serializing arbitrary objects.

### 2.4. Exceptions and data from dependencies

Error messages can include URLs, queries, parameters, or response bodies. Stack traces can also reveal source details or paths needing management.

Do not assume automatic exception details are non-sensitive merely because a library generated them.

## 3. Writing a Collection Policy by Field and Purpose

A conceptual table:

| Data | Observability Need | Illustrative Decision |
| --- | --- | --- |
| HTTP method and normalized route | Group operation types | Keep per schema |
| Service/env/version | Correlation and deployment analysis | Keep accurate source identity |
| Outcome category | Separate success/declined/technical error | Keep bounded categories |
| Authorization/cookie | Usually unneeded for measuring errors or latency | Do not capture values |
| Full body | Broader than most tracing questions | Do not copy by default; pick specific fields when purposeful |
| Payment method group | May explain behavior | Keep only authorized category values |
| Payment tokens or access keys | Unneeded for routine analysis | Never place in spans |
| Request/order ID | May help locate a single incident | Evaluate purpose, scope, and appropriate storage |

This is an example policy for this lesson. Organizations must decide based on data classes and actual needs rather than an unowned generic list.

### Identifiers and secrets play different roles

Trace IDs support telemetry correlation; authentication tokens grant access. Do not treat one as interchangeable with the other.

A business ID is not an operational secret, yet can still allow linking information. Do not automatically label all IDs anonymous or non-sensitive.

## 4. Prioritize Controls at the Source

Processing layers serve different roles:

| Layer | Benefit | Limitation |
| --- | --- | --- |
| Application logging/tracing logic | Avoids creating unnecessary copies | Must control every relevant instrumentation point |
| Tracer capture/scrub options | Tunes collection per library capabilities | Not every field type shares the same mechanism |
| Agent/collector before destination | Processes data from that hop onward | Original data before that hop already existed |
| Platform-side processing | Normalizes/masks per supported capabilities | Data already crossed intake beforehand |
| Permissions and display | Restricts who accesses data per supported controls | Does not prevent initial collection or sending |

Do not treat display filters as proof that data never left the application. Do not assume a log indexing rule affects APM spans.

### Rule compatibility matters

Agent log rules, Observability Pipelines processors, and APM obfuscation mechanisms do not share identical schemas or default scopes. A regex working on log files does not prove it inspects or modifies tracing payloads.

Choose mechanisms supported by your ingestion pipeline and verify which data types they actually inspect.

## 5. Preparing Identifiable Synthetic Fixtures

A conceptual test request:

```json
{
  "route": "/demo/checkout",
  "headers": {
    "authorization": "Bearer DEMO_ONLY_AUTH_TOKEN_NOT_VALID",
    "cookie": "session=DEMO_ONLY_SESSION_NOT_VALID",
    "x-lab-flow": "standard"
  },
  "query": {
    "contact": "demo-user@example.invalid"
  },
  "body": {
    "customer_ref": "demo_customer_001",
    "payment_token": "DEMO_ONLY_PAYMENT_TOKEN_NOT_VALID",
    "checkout_flow": "standard"
  }
}
```

This describes fixture data, not a payload to send directly to a Datadog endpoint. The lab application must be authorized to receive test requests and expose the branches under test.

The `DEMO_ONLY_...` strings are crafted so they are not real secrets. Emails use an invalid example domain. Real card numbers, usable tokens, or customer data are never needed to test mechanisms.

### 5.1. Use a distinct marker per location

Distinct markers show whether leaked data entered from headers, cookies, body, or query. Using the same string everywhere makes tracing the copying source harder.

### 5.2. Keep one permitted correlation marker

A lab attribute like `test_case=header_capture` or a test log marker helps locate the trace. Keep values bounded and avoid turning test markers into tags on every downstream metric.

You can also record timestamp/service/env and keep the tracer-assigned trace ID when verification paths support it.

## 6. Checking Headers by Both Name and Value

### 6.1. Inspect actual capture configuration

Check which header list the tracer receives, from which configuration source, and under which version. Variables in a repository do not prove the live process uses them.

Settings may live at application, startup, auto-injection, or another management layer. Identify the canonical source and effective values.

### 6.2. Pick meaningful allowlists

Capturing a few stable classification headers can be useful, yet allowing a header name does not make its value safe.

Illustrative normalization intent inside the application:

```text
If x-lab-flow is standard or expedited:
    set checkout.flow to that value
Else:
    set checkout.flow = unknown per policy
Do not attach raw x-lab-flow to another field
```

This is pseudocode. Implement via supported APIs/processors and check that no automatic capture setting still retains the raw header.

### 6.3. Distinguish request and response headers

One side may carry cookies/tokens the other lacks. Check required capture rules in both directions per tracer capabilities and headers actually emitted by the app.

### 6.4. Header propagation is not arbitrary business data

Tracing context and baggage serve distinct purposes. Baggage or custom metadata can cross multiple services, so do not use them to hold payloads or secrets.

Just because a header is propagated to link traces does not mean it needs to be copied verbatim into every span tag or log.

## 7. Checking Tags, Resources, and Operations

Inspect spans across multiple positions in the trace, not only the entry request span:

- HTTP server span.
- HTTP client/dependency span.
- Custom business span.
- Database or messaging spans when present.

A dependency span can contain URLs or errors different from its parent span. Check operation/resource identities as well as captured attributes.

### 7.1. Do not use free-form messages as names

An operation like `checkout.submit` stays stable. Operations or resources containing tokens/full queries both leak unwanted content and create high cardinality.

### 7.2. Do not copy all inputs into tags

Use a small question-driven schema: flow type, outcome group, item count, or error class when appropriate. Types and value domains must be defined.

### 7.3. Check actual field names

Tracers may normalize names, add prefixes, or map attributes per schema. Searching only for an `authorization` field and concluding the trace is clean is insufficient if the value was copied under another key.

Use synthetic markers and inspect all accessible metadata of representative spans, accounting for display/export limits.

## 8. Checking Bodies, Messages, and Errors

### 8.1. Body capture is not the only source

Even without a body field, values can appear in:

```text
error.message
exception event attributes
custom events containing request objects
downstream call URLs
SQL/messages interpolated from inputs
raw payloads retained by custom instrumentation
```

Exact field names depend on implementation. This list maps where to look by meaning, not an exhaustive key list for every runtime.

### 8.2. Test both success and failure branches

An application may omit body logging on success yet embed the body inside validation error exceptions. Therefore, a clean success trace does not verify the error path.

Trigger controlled synthetic errors where markers are expected to interpolate, then inspect the output.

### 8.3. Values may change representation

URL encoding, JSON escaping, or exception formatting can transform a marker from its input form. Regexes matching only one form can miss other copies.

Use variant fixtures and actual schemas. Do not turn testing into capturing full real payloads at multiple hops just to hunt for a field to mask.

### 8.4. Mask only what needs masking

An overly broad rule can erase error types or operation kinds needed for investigation. Keep useful classification info while removing/replacing unneeded granular values per contract.

Do not "mask" by altering durations or forcing outcomes to success; that corrupts data meaning rather than protecting content.

## 9. What Should the Verification Matrix Include?

| Test Case | Marker/Variant | Expectation |
| --- | --- | --- |
| Auth request header | Dedicated synthetic token | Absent from telemetry per policy |
| Cookie | Dedicated synthetic session | Not unintentionally copied to spans/events/logs |
| Query string | Synthetic email | URL/resource handled per contract |
| Success body | Synthetic payment token | Not retained by custom tags/events |
| Body validation error | Marker inside invalid input | Exception branch also checked |
| Response header | Lab-safe synthetic value | No unintended capture in reverse direction |
| Allowed header with unexpected value | Free-form string instead of valid flow | Normalized or dropped per policy |
| Nested/escaped payload | Marker in another encoding layer | Reveals parser/rule limits |
| Custom span/event | Code-added fields | Follows the same data contract |
| Dependency call | Marker passed to test target | Inspect client span and caller errors |

Not every application needs all cases above, though omitting any case should be justified against actual sources and capture mechanisms.

## 10. Verifying Across Boundaries

```text
Application input fixture
  → span/tag/event/error creation points
  → tracer/export via supported path
  → Agent/collector if present
  → span data available in Datadog
  → related logs or exports within test scope
```

### Step 1: inventory paths and versions

Record runtime, tracer, Agent/collector, capture config, and where configuration is managed. A version change can rename attributes or alter handling.

### Step 2: state expectations before sending

For each marker, note where it is allowed and where it is prohibited. If policy forbids capture, output must not retain raw values under a different field.

### Step 3: run a small test batch

Note `service`/`env`/`version` and timestamps. Send a finite set of requests, including purposeful error branches.

### Step 4: confirm the test trace is actually observed

If the trace was not retained or the query missed it, absence of a marker cannot prove masking worked. Prove the test run's span exists using permitted attributes.

Sampling, permissions, and retention can hide results. Do not flood traffic infinitely hoping to catch a trace; check pipeline paths and lab test policies.

### Step 5: inspect full context of representative traces

Examine parent/child spans, tags, resources, events, errors, and tool-supported detail views. If a summary view omits fields, check permitted detail views.

Do not export real data outside authorized scope just to verify. Synthetic fixtures suffice for this step.

### Step 6: check related signals

A correlated log may still hold a raw header even when the trace was scrubbed. Distinguish log policies from tracing policies; correlation does not imply shared rules.

### Step 7: record scoped results

State tested cases, versions, data paths, inspected locations, and areas lacking evidence. Avoid claiming "cannot leak" from a single happy-path run.

## 11. Not Seeing a Marker Is Not Automatically a PASS

Reasons a search may return empty:

- Trace was never ingested or not retained.
- Viewing the wrong organization/env/version/time window.
- Viewer lacks required data permissions.
- Attribute exists yet is not searchable under the query used.
- Value was renamed, encoded, or truncated in the UI.
- Opened a different trace than the test run.

Stronger evidence is locating the exact test trace and seeing expected context while raw markers are absent from inspected locations or properly replaced.

If the goal is proving data never crossed a boundary prior to intake, checking post-intake results alone cannot prove which hop processed it. Use authorized checks at the specific hop with synthetic fixtures.

## 12. Responding When Unintended Data Is Found

### Classify the source

Determine whether the raw value came from automatic capture, custom code, exceptions, propagation, or a copying processor. Find the earliest step that created the unnecessary copy.

### Fix at the right boundary

Prefer not generating/capturing the unneeded part. If processing at the tracer/Agent/collector is needed, choose a compatible mechanism and apply it across all related locations/branches.

Do not merely tweak display filters to hide the marker from one query. That does not fix collected data.

### Re-test with the same fixture

Run both the failing case and other key cases. Confirm message/error classifications remain useful and numeric fields keep valid meaning.

### Manage existing data

Configuration changes affect new data per supported scope. They do not automatically rewrite or delete previously sent records, archives, correlated logs, or prior exports.

If a real secret is discovered, follow your organization's incident process, including access scoping and secret rotation/management. Do not copy the secret value into reports to describe the bug; record its type/location and controlled evidence.

## 13. Permissions, Retention, and Derived Data

Access restrictions and retention limits are supplemental controls. They do not replace the goal of collecting only necessary data.

An attribute used as a tag for span-generated metrics can appear in another data store. Do not add detailed or sensitive data into metric dimensions just to make searching easier.

Retention for traces, logs, and archives may differ. State exact scope when managing collected data; do not assume one trace expiring means all related copies vanished.

Hashing or encoding does not automatically make every identifier non-sensitive. If linking back to real data is unnecessary for learning or observation, omitting the field entirely is usually easier to govern.

## 14. Preserving Investigative Utility After Data Reduction

Valuable context can be kept without keeping raw requests:

| Question | Potentially Suitable Replacement |
| --- | --- |
| What kind of error occurred? | Bounded error type/reason class |
| Which flow was slow? | Normalized flow group |
| Which release was affected? | Accurate deployment `service`/`env`/`version` |
| Which endpoint? | Normalized method and route |
| Was a large payload involved? | Size or size bucket per policy |
| Correlate within same request? | Tracing context and permitted identifiers |

Do not assume every replacement is safe in every system. Select based on purpose and real data, verifying actual values rather than field names alone.

A scrubbed trace stripped of all error context can also fail its purpose. Design from the questions to answer and keep the minimal sufficient evidence set.

## 15. Change Management and Repeat Checks

Re-run fixtures when:

- Upgrading tracers/Agents or switching SDKs/exporters.
- Changing HTTP frameworks, logging libraries, or error handlers.
- Adding custom spans/events.
- Updating header/body capture settings.
- Changing proxies/gateways or metadata propagation.
- Adding new collectors/processors or destinations.

Maintain a record:

```text
Owner and configuration source
Runtime/tracer/Agent or collector versions
Permitted fields and purpose
Fields excluded from capture or requiring processing
Boundaries and applied rules
Synthetic fixtures and expectations
Fresh trace evidence and inspected locations
Unverified limits and next steps
```

Never record real keys in the record. Maintain a way to roll back verified configs while preserving data policies, avoiding disabling required scrubbing just to make an error go away temporarily.

## 16. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Checking only the authorization header | Bodies, URLs, events, or errors still hold copies | Matrix covering all data-creation points |
| Treating header allowlists as sufficient | Free-form values can still hold unwanted data | Check value domains and normalize |
| Assuming disabled body capture means no inputs in traces | Exceptions/custom code can copy inputs | Test error branches too |
| Assuming a log rule processes APM | Tracing data remains unaffected | Match mechanism, signal, and version |
| Treating UI omission as uncollected | Field may sit elsewhere or have restricted display | Verify exact trace and permitted details |
| Marking missing trace / unseen marker as PASS | No output evidence | Prove test request went through |
| Masking primary field while keeping raw copy | Content still sent in payload | Inspect full record, events, and branches |
| Testing scrubbing with real data | Creates extra unnecessary copies | Invalidated synthetic fixtures with markers |
| Expecting rule changes to rewrite history | Old data persists per its own lifecycle | Separate future source fixes from existing data management |

## 17. Practice Exercise: Auditing Tracing Data

In an authorized lab environment:

1. Diagram application → tracer → Agent/collector → Datadog.
2. Inventory where headers, URLs, bodies, tags, events, and errors can be captured.
3. Write a field policy by purpose rather than a keyword list alone.
4. Prepare distinct synthetic markers for each input location.
5. Trigger one success run and one error run with known scenarios.
6. Prove the exact trace from your test run is observed.
7. Inspect related spans and correlated logs within required scope.
8. Record locations where raw values still appear and fix at the right boundary if any.
9. Re-run the fixture and verify useful investigative data remains.
10. Record versions, evidence, limits, and changes requiring re-verification.

This lesson is complete when you can demonstrate what data enters traces, where it is processed, and in what form it remains usable. Auditing headers, tags, and payloads along the real path helps Datadog preserve solid investigative evidence without turning tracing into unintended request duplication.
