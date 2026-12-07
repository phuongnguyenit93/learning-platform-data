# When to Process Telemetry in Your Own Infrastructure

Some requirements cannot wait until data has already entered the observability platform: sensitive information must be removed before crossing a boundary, high-volume logs need early filtering, or the same source must be normalized before being sent to multiple destinations.

Processing telemetry in your own infrastructure moves part of that responsibility to where the organization controls the data path. With Datadog Observability Pipelines, a Worker component can be deployed in the organization's environment to receive, process, and route data according to supported sources, processors, and destinations.

In return, you have to operate an additional hop with its own resources, queues, secrets, failure modes, and data responsibilities. This lesson helps determine when the benefit is clear enough to take on that responsibility, rather than deploying it simply because another product is in the catalog.

## 1. Learning objectives

After this lesson, you will be able to:

- Identify requirements that must be processed before the data egress boundary.
- Distinguish between processing at the application, the Agent, the Worker, and Datadog-side pipelines.
- Describe the data role and operational responsibilities of the Worker.
- Evaluate filtering, normalization, and multi-destination use cases.
- Account for buffers, backpressure, destination failures, and sensitive data during processing.
- Design a pilot with criteria covering data, resources, and usage.
- Specify which capabilities must be verified by product and version.

Telemetry is a broad concept covering metrics, logs, and traces. This lesson uses logs for illustration. Do not assume a single logs pipeline or a single Worker version automatically handles every telemetry type under the same schema.

## 2. A data path model

```mermaid
flowchart LR
    A[Source or collector] --> B[Worker in organization infrastructure]
    B --> C[Supported filtering / normalization / processing]
    C --> D[Datadog destination]
    C --> E[Other destinations if supported and configured]
```

Configuring, managing, and observing the Worker are separate responsibilities from where the payload passes through. Examine business data, management metadata, and the Worker's own telemetry when evaluating boundaries.

Do not look only at the Worker's placement and conclude that every kind of data stays internal. You need to map out all actual connections and destinations.

### The Worker itself does not create observability from missing data

If an application has not instrumented the operation to be tracked or does not emit an event, a downstream processing hop cannot reconstruct the original evidence on its own.

The Worker can process the data it receives within its supported capabilities. Defining telemetry at the source remains the foundation.

## 3. Four processing locations with different responsibilities

| Location | Strength by purpose | Considerations |
| --- | --- | --- |
| Application | Knows semantics and can avoid logging unnecessary data from the start | Requires code changes or logging/instrumentation configuration changes |
| Agent or collector near the source | Source selection, multiline handling, and supported processing at collection time | Configuration may be distributed across many hosts |
| Worker in organization infrastructure | Enforces policy on centralized streams or across multiple sources before destinations | Adds operational overhead and potential bottlenecks to design for |
| Datadog-side pipeline | Normalizes data for platform use after ingestion | Data has already crossed the egress boundary to reach that hop |

Not every rule needs a Worker. If a small change at the application or Agent already meets the requirement, that may be a clearer option with fewer components.

If the requirement calls for a single policy enforcement point across multiple sources, a dedicated processing layer can add value. Choose based on requirements and operational evidence.

## 4. Case 1: data must be processed before leaving

Suppose an organization requires that a type of token must not reach observability destinations outside a defined boundary. Processing only after ingestion at the destination does not satisfy the "before leaving the boundary" condition.

You need to determine:

```text
What is the boundary?
What data must not cross it?
Can the source omit it before writing?
Which paths can bypass the Worker?
When a processing rule fails, how is data kept, blocked, or dropped?
```

Prefer not writing secrets at the source. If centralized processing is still needed, the Worker must sit before the exact data transfer point by design, and every relevant path must be checked.

### Do not mask only a single display field

A token may appear in parsed attributes, the raw message, URLs, or nested payload strings. Masking one field does not prove other copies have been handled.

Buffers, temporary files, debug outputs, or diagnostic samples at hops prior to processing must also be reviewed. A "masked before destination" rule does not automatically mean raw data never existed inside the infrastructure.

### Failure behavior must match policy

If masking fails, falling back to sending raw data may violate the original requirement. If you choose to block or drop, you must understand the impact on coverage and how to detect it.

Do not let a critical decision depend on untested default behavior.

## 5. Case 2: volume needs to be reduced before destination ingestion

A very large access logs source may contain many repetitive records or records with little value for operational questions. Early filtering can reduce outbound traffic and data volume at the destination, depending on the product model.

Options to evaluate based on supported capabilities:

- Drop an unnecessary class of records.
- Reduce debug logs only within a defined scope.
- Sample a subset of data aligned with the objective.
- Drop fields that do not need to be sent.
- Generate statistics or other transformations if the version has suitable capabilities.

Every choice changes the evidence retained. Do not use log sampling as a way to maintain a complete ledger of every transaction if that requirement has not been met.

### Reducing record count does not mean reducing bytes at the same ratio

If you drop many small records while keeping a few very large records, the byte reduction may differ from the count reduction. Adding normalized fields or changing formats also affects size.

Measure record count, bytes, and actual output data. Do not multiply a filter ratio directly across an entire bill and treat it as verified savings.

### Index exclusion at the destination is a different decision

Excluding from an index can reduce the data retained for search, but the data may have already passed through ingestion and earlier steps. If the goal is before sending or before ingestion, processing must be placed at the right hop.

## 6. Case 3: normalizing multiple sources before multiple destinations

Multiple teams may use different field names, severities, or units. If the same data must go to multiple destinations, centralized processing can help avoid maintaining multiple inconsistent rule sets.

Example common contract:

```text
Standard service.
Standard environment.
Timestamp with explicit timezone.
HTTP status separate from log severity.
Numeric duration in a consistent unit.
IDs preserving exact representation.
```

The value lies in a governed data contract, not simply in renaming every field to the same name.

### Limits when the source has already lost information

A truncated ID or a local P95 that replaced all observations cannot be fully recovered by the Worker on its own.

Normalization must respect source semantics. Renaming duration to `_ms` does not convert seconds into milliseconds, and merging all statuses into a single field can mix severity with HTTP codes.

## 7. Case 4: routing to multiple destinations

An organization may need to send different datasets to an observability platform, archival storage, or another supported analytics system. The Worker can serve as an appropriate conditional routing point.

Before using it, verify:

- Are the specific sources and destinations supported by the version?
- Which protocols and authentication mechanisms are used?
- Which records go to one destination, and which go to multiple destinations?
- Which processing steps must run before every branch?
- If one destination is slow or fails, how are the remaining branches affected?

Do not infer from a diagram with two arrows that two destinations receive data at the same time or have simultaneous write guarantees.

### Fan-out can increase total traffic

If the same full record is sent to two destinations, total outbound data can increase compared to a single destination. Filters or field removals before branching affect both volume and content.

You must know the purpose of each copy and the data lifecycle. Do not call multi-destination a cost-reduction measure without measuring the whole system.

## 8. When needs are still simple

An application emitting schema-compliant JSON that only needs one logs source and one destination may already meet its goal with existing source configuration and built-in pipelines.

Signs that a separate operational layer is not yet needed:

- The rule is best fixed at the source because it involves business semantics.
- Existing Agent configuration already covers the required processing scope.
- Data volume is small and there is no pre-boundary requirement that the current system fails to meet.
- No one owns the Worker, upgrades, and incident response.
- No questions or metrics have been defined to evaluate the benefit.

This does not prevent a scoped pilot. It helps avoid turning an unmeasured assumption into a new dependency on the telemetry path.

## 9. Operational responsibilities the Worker adds

| Responsibility group | Questions that need answers |
| --- | --- |
| Capacity | How much CPU, memory, disk, and network are needed for representative data? |
| Availability | If the Worker fails or is under maintenance, what do sources do? |
| Buffer | Where does queued data live, what are its limits, and what happens when full? |
| Backpressure | Can sources wait or retry according to the protocol? |
| Secrets | Who manages source and destination credentials and rotation? |
| Configuration | How are rules tested, deployed, and rolled back? |
| Observability | How do you know if the pipeline is dropping or corrupting data? |
| Data | What is the lifecycle of raw data, processed outputs, and copies? |

Do not size resources only for steady-state operation. A destination stopping intake or a large burst can significantly change queue depth and usage.

## 10. Buffers, backpressure, and data guarantees

A source using a protocol with acknowledgements and retries behaves differently from a source sending UDP. The Worker cannot recover datagrams it never received.

When a buffer exists, you need to know:

```text
Unit and capacity limit.
Whether it is stored in memory or on disk per configuration.
What data remains raw while buffered.
What happens when full.
Behavior after a restart or disk loss.
Retry policy and duplication risk.
```

Do not infer exactly-once delivery or infinite retention from a product name. Delivery behavior depends on the source, destination, configuration, and failure conditions.

### One failing destination can affect the source

Depending on the topology and buffering mechanism, a slow branch can build up backlog or affect other branches. Those scenarios must be tested with lab data.

If the design is to drop by policy, document which data is lost and which signal reports it. If it is to block, evaluate the impact on upstream collectors or applications.

## 11. Deployment placement determines the real boundary

The Worker can live in a network zone or environment managed by the organization. Proper placement depends on sources, destinations, and data requirements.

You need to map:

- Which sources connect to the Worker.
- Whether any direct paths bypass processing.
- What data or metadata goes to the configuration management system.
- The Worker's monitoring and debug connections.
- Where buffers or copies reside.
- Data branches after processors.

A rule applied to branch A does not protect branch B if branch B splits off earlier. Place mandatory processing at the right position in the topology.

Do not evaluate only the primary path on a dashboard; also check error and diagnostic paths that may carry payloads.

## 12. Example of a pre-egress boundary flow

Suppose a lab source produces a record with:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "level": "INFO",
  "route": "/orders/123",
  "authorization": "fake-test-token-001",
  "message": "Lab order processed"
}
```

Problem requirements:

- The fake token must be removed in every output branch of the test flow.
- Route needs to be normalized per the working contract if used for grouping.
- Service and env must remain accurate.
- The record retains the content needed for investigation.
- Only verified destinations receive the processed record.

A logical order could be:

```text
Receive record
→ parse per source schema
→ apply mandatory data processing
→ normalize fields per contract
→ select or route per policy
→ send to configured destinations.
```

This is a design model, not a Worker configuration that can be loaded directly. Do not assume the schema of another version or another pipeline tool applies to the current product.

### Critical checks

What happens if the processor fails on an invalid payload? If the raw message still contains the fake token in another copy, has the requirement been met? If real routes do not match the pattern, do they silently create high-cardinality dynamic values?

These questions need fixtures and expected outputs before testing with real data.

## 13. Evaluating total cost and value

Benefits may include reducing outbound data, reducing part of destination usage, or reducing the number of rule sets to maintain. Added costs may include:

- Worker compute resources.
- Buffer disk and network.
- High-availability deployment as required.
- Management, upgrade, and on-call operational work.
- Related product usage.
- Volume at additional destinations.

Compare across the same workload, coverage, and operational questions. Cutting cost by accidentally dropping important logs is not a good outcome.

Pricing and metering mechanics depend on version, product, and terms. Use representative data and current product information when making real decisions; this lesson does not cite a generic savings percentage.

## 14. Pilot with criteria before expanding

Choose a lab source or an approved dataset containing both normal records and malformed cases.

Set criteria:

| Group | Example criteria to verify |
| --- | --- |
| Data | Key fields accurate, units correct, IDs preserved |
| Policy | Synthetic values requiring masking no longer appear on in-scope branches |
| Routing | Right records reach right destinations, no unintended duplicate delivery |
| Performance | Resources and latency stay within the chosen budget |
| Failure | Destination stop, full queue, or Worker restart behaves as understood |
| Observability | Drops, errors, and backlog are visible per deployment capabilities |
| Usage | Input, output, and overall impact are measurable |

You do not need to start at high load. First verify logic with a small set of marked records, then measure representative load within the pilot scope.

## 15. Distinguish verifiable capabilities from self-defined requirements

Names like source, processor, destination, or pipeline may appear across many products. They do not guarantee the same syntax or behavior.

Before deploying Datadog Observability Pipelines, verify:

- Worker version and configuration mechanism.
- Telemetry types actually supported.
- Specific sources, destinations, and protocols.
- Required processors and their limits.
- Secrets management, buffering, and availability.
- Site, permissions, and product usage.

Do not take a configuration file from another tool or an older deployment generation and just rename the service. This lesson designs the architectural decision; implementation must follow the exact version contract.

## 16. A decision-making approach

You can walk through these questions:

1. Is there a pre-boundary processing requirement that the current system does not meet?
2. Can it be solved cleanly and durably at the application or existing Agent?
3. Is a shared policy needed across multiple sources or multiple destinations?
4. Have volume and benefits been measured well enough to evaluate?
5. Can the organization operate this additional data path?
6. Do the product and version support the required operations?
7. Do tests prove data and failure behavior match the design?

Answering "yes, we need to reduce logs" is not enough. You need to know which types to reduce, before which point, and which data must remain for investigation.

Answering "we need to control data" is also not enough if a direct send path still bypasses the Worker.

## 17. Synthesis scenario

A system has multiple teams emitting logs with different schemas. The organization wants to remove a disallowed field before destinations outside a defined network, reduce low-value health-check logs, and send a processed subset to two supported systems.

A Worker may be worth considering because there is a pre-boundary requirement and a shared multi-source policy. However, the design must prove:

- Every in-scope source passes through the right path.
- The field is removed across both branches and related copies.
- Critical health-check errors are not dropped by an overly broad rule.
- Remaining data is sufficient to derive indicators or investigate as intended.
- A slow destination behaves in an understood way toward sources and the remaining destination.
- Resources, usage, and owners are clearly defined.

If those conditions are not yet verified, a diagram with multiple arrows is not an operationally ready solution.

## 18. Decision record template

```text
Operational and data problem:
Sources / telemetry types:
Boundary requiring prior processing:
Capabilities the current system already has:

Reason a Worker is or is not needed:
Version and source / processor / destination to verify:
Field contract and data to retain:
Data to remove and copy scope:

Topology and bypass paths:
Buffer / retry / drop / backpressure:
Availability and owners:
Secrets and permissions:
Observability of the pipeline itself:

Test workload:
Data and failure-behavior criteria:
Input / output and usage:
Remaining limitations:
Criteria to expand or re-evaluate:
```

This template is not a product configuration. Do not put credentials or sensitive payloads in notes.

## 19. Thinking exercise

A team already excludes debug logs from a Datadog index, but wants to reduce data before it leaves their infrastructure. They propose adding a Worker while keeping a direct Agent send path as a fallback. When masking fails, the fallback sends raw data to avoid losing logs. No test has been run for when the second destination stops receiving.

Answer the following:

1. Does index exclusion satisfy the pre-boundary requirement?
2. How does the direct send path affect mandatory policy?
3. Is the raw fallback behavior consistent with the masking requirement?
4. Which fields and copies need to be tested?
5. What must be understood about buffers, backpressure, and multi-destination behavior?
6. What costs beyond indexed log volume must be measured?
7. When can part of the need be solved directly at the application or Agent?
8. Which capabilities must be verified by version before deployment?

A complete answer preserves the right boundary, does not assume the Worker guarantees every data path, and states verifiable test criteria.

## 20. Self-check

1. When does post-ingestion processing fail to meet the required policy enforcement point?
2. How does a Worker differ in responsibility from processing at the application, Agent, or Datadog-side pipeline?
3. Why is telemetry broader than a specific logs pipeline?
4. How does reducing record count differ from reducing bytes and total cost?
5. Which failure behaviors must be tested for multi-destination setups?
6. What limits and duplication risks can buffers and retries introduce?
7. Why is Worker placement alone not enough to conclude all data stays internal?
8. When does a dedicated processing layer not yet create clear value?
9. What evidence helps decide whether to expand a pilot into a production path?

Answer in terms of requirements, placement, topology, and measured data. Processing telemetry in your own infrastructure is valuable when it meets a clear requirement and is paired with the ability to operate that data path verifiably.