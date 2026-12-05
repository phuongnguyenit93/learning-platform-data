# Setting Log Levels and Retention Periods Appropriate for Purpose

A Spring AI application can emit several kinds of observability data: request and error logs, traces for each model or tool call, latency and token metrics, evaluation results, and payloads such as prompts, questions, answers, and RAG document snippets. If everything is logged at `DEBUG` and retained indefinitely, storage costs escalate rapidly and sensitive data persists longer than needed. If only `ERROR` is kept for a few hours, operations teams lose the evidence required to diagnose a quality degradation.

Choosing log levels and retention must begin with the question: **who will use this data, to make what decisions, and for how long is it needed?** Incident troubleshooting logs, security audits, trend-monitoring metrics, and reproduction payloads serve different purposes. Therefore, they need separate verbosity, access control, and retention policies.

After this lesson, you will be able to:

- Choose `ERROR`, `WARN`, `INFO`, `DEBUG`, or `TRACE` based on event necessity.
- Distinguish operational logs, audit logs, traces, metrics, and AI payloads to set separate retention policies.
- Design a data lifecycle from creation, hot storage, and cold storage through deletion.
- Estimate log storage volume and tune sampling, detail level, or retention periods.
- Configure log levels and rolling policies for Spring Boot applications.
- Design a time-bounded debug-enablement workflow for investigations while protecting data.

## 1. Choosing Log Levels by Action Required

Log levels indicate the severity or verbosity of an event. They help operators filter information by situation. Log levels do not replace data classification: an `INFO` event can still contain sensitive data and must be filtered before logging.

| Level | When to Use | Example in a Spring AI Application |
|---|---|---|
| `ERROR` | An operation did not complete and requires action or investigation | Request failed after exhausting retries; unable to reach vector store; required tool failed to execute |
| `WARN` | An anomaly or degradation occurred, yet the flow continued | Provider timed out once then succeeded on retry; retrieval returned no results; fell back to another model |
| `INFO` | Important operational milestones, usually monitored routinely | Request completed, model call completed, token counts, aggregate evaluation status |
| `DEBUG` | Diagnostic details scoped to a specific component or time window | Chunk counts after each filter, routing decisions, permitted configuration details |
| `TRACE` | Very granular event stream, typically needed only for narrow investigations | Internal steps or fine-grained algorithm events; enabled short-term only with clear justification |

Choose levels based on impact and actionability:

- If a request failed and requires operator intervention, log `ERROR` with error code, component, and correlation ID.
- If the system self-recovered via retry or fallback, log `WARN` to track reliability without turning every retry into a final failure.
- If a request completed normally, log `INFO` with the status and summary numbers needed for dashboards.
- If you need to understand why a retriever picked particular results, enable targeted `DEBUG` on the retriever for a bounded timeframe.
- Use `TRACE` only when other levels lack sufficient detail and collection, protection, and shutoff procedures are already defined.

Do not log the same exception with the same stack trace at every layer. The layer with enough context to decide the request failed should log the final error; lower layers can log result codes or let exceptions propagate. For errors recovered after retry, retry events typically fit `WARN`, while the final request can still complete at `INFO`.

## 2. Mapping Log Levels to AI Event Types

A consistent policy prevents services from interpreting log levels differently. The table below is a starting suggestion; development teams should adapt it to the system's operational contract.

| Event | Common Level | What to Record |
|---|---|---|
| Request started/ended | `INFO` | request ID, operation, status, duration |
| Model call succeeded | `INFO` or span event | model/deployment, token usage, finish reason, duration |
| Model call retry | `WARN` | provider, error code, retry count, wait duration |
| Model call final failure | `ERROR` | provider, error code, duration, trace ID |
| Retrieval returned no results | `WARN` if anomalous per business logic | retriever, index version, result count |
| Retrieval completed normally | `INFO` or span | index version, top-k, result count, duration |
| Optional tool failed with fallback | `WARN` | tool, status, error code, fallback used |
| Required tool failed breaking request | `ERROR` at request boundary | tool, call ID, error code, trace ID |
| Evaluation below threshold | `WARN` or metric event | evaluator version, score, threshold, dataset/version |
| Logging configuration change | Audit event | actor, logger name, old/new level, timestamp, expiry |

An evaluator returning a low score is not necessarily a technical error. If it is an offline test result, store it as an evaluation result and alert against pipeline thresholds. If low scores occur on production traffic requiring operational action, emit `WARN` or trigger alerts per policy. Avoid using `ERROR` for every low-quality result, as that conflates operational errors with quality signals.

Security decisions such as access denials, permission changes, or payload access require dedicated auditing. Never rely on the incidental presence of an `INFO` or `WARN` line to satisfy audit requirements. Audit events need dedicated schemas, write/delete permissions, time synchronization, and managed retention.

## 3. Separating Observability Data by Purpose

Not everything colloquially called a “log” should share the same retention period. In AI systems, recognize at least five categories:

| Category | What Is It For? | Retention Characteristics |
|---|---|---|
| Operational logs | Find errors, check status, and track requests | Needs fast queries during typical investigation windows |
| Audit/security logs | Verify who accessed or changed what | Follows security policy, contracts, and legal obligations; must resist tampering/unauthorized deletion |
| Traces/spans | Analyze call paths and latency across components | Can be sampled; retain detailed traces long enough for incident investigation |
| Metrics | Track trends, SLOs, cost, and quality over time | Aggregated data usually stays useful longer than detailed logs |
| Payloads/evidence | Reproduce prompts, RAG context, tool inputs/outputs, or model responses | Most sensitive; store only for approved purposes and specific windows |

For example, to know whether p95 latency increased over the past three months, aggregated metrics are appropriate. You do not need to keep individual requests and full prompts for three months just to draw a chart. To investigate a failed request from yesterday, detailed logs and traces may be necessary. To verify a specific payload, investigators may need an `evidence_ref` and dedicated access rights.

## 4. Determining Retention from Purpose and Risk

Retention is how long data is kept before deletion or transition to another storage tier. There is no single number right for every application. Define retention per data type and document the rationale.

For each data category, answer these questions:

1. **Purpose:** does the data support incident handling, auditing, reporting, quality evaluation, or reproduction?
2. **Investigation window:** how long after occurrence do responsible teams typically detect and resolve issues?
3. **Obligations:** what do contracts, internal policies, legal regulations, or customer requirements mandate?
4. **Sensitivity:** can the data contain personal information, trade secrets, internal prompts, credentials, or tenant data?
5. **Cost:** what are the storage, query, replica, and cold storage costs?
6. **Deletion:** how is data deleted across primary logs, replicas, exports, caches, and backups?

Retention should be long enough to fulfill the stated purpose, yet never extended “just in case it might be needed.” Once data outlives its purpose, the system must delete or anonymize it per procedure. If a legal hold or active security investigation exists, suspending deletion must be recorded, narrowly scoped, and assigned an accountable owner.

### 4.1. Sample Retention Matrix

The table below is only a **starting example for policy design**, not a mandatory standard or legal advice. Replace durations with the results of your risk assessment, organizational requirements, and deployment region rules.

| Data Category | Sample Starting Duration | Conditions and Notes |
|---|---|---|
| Filtered operational logs | 14–30 days | Sufficient for most recent incident investigations; adjust to defect-detection cycles |
| Detailed traces | 7–14 days | Controlled sampling; retain key error traces per incident process |
| Aggregated metrics | 13 months | Useful for seasonal or year-over-year comparisons; contains no request IDs |
| Audit/security logs | Per dedicated security policy, e.g., 90–365 days | Must align with legal, contractual, and immutability requirements |
| Conversation payloads/evidence | Not stored by default; 1–7 days if approved | Store only necessary parts, encrypted, access-restricted, and access-audited |
| Temporary debug/trace capture | A few hours up to a few days max | Attach expiry timestamp and automatically turn off capture |

Sample durations should not be copied verbatim into production. For instance, a system processing health or financial data may face stricter obligations than a low-sensitivity internal tool. Conversely, a team may need to retain aggregated metrics longer than detailed logs for trend analysis without keeping user-identifying data.

### 4.2. Data in Backups and Replicas

Deleting data from the primary log index does not necessarily remove it from the system. Include in your policy:

- Replicas or redundant storage zones.
- Snapshots, periodic backups, and analytical exports.
- Caches, queues, or dead-letter queues that may hold payloads.
- Copies downloaded by users or attached to tickets.

If backups do not support per-record deletion, specify the maximum lifetime of backups and how expired data is prevented from re-entering active systems during restores. Upon restore, retention policies and deletion requests that accrued since backup creation must still be enforced.

## 5. Designing the Storage Lifecycle

A storage pipeline typically includes these stages:

```mermaid
flowchart LR
    A[Event emitted] --> B[Filter and classify]
    B --> C[Hot storage]
    C -->|Fast-query window expires| D[Archive if purpose remains]
    C -->|Retention expires| E[Delete]
    D -->|Final retention expires| E
    F[Legal hold / incident] -.->|Controlled exception| D
```

**Hot storage** is where data is queried rapidly, typically for dashboards and daily investigations. **Archive** costs less yet queries slower; move only data with an active retention purpose to archive. When final retention expires, data must be deleted per procedure, and proof that deletion jobs ran successfully may be required.

Do not archive sensitive payloads merely because archive storage is cheap. If no retention purpose remains, secure deletion is usually more appropriate. If an evidence record must be preserved for an incident, separate it from general logs and attach case ID, approver, expiry, and an audit trail.

## 6. Estimating Cost and Tuning Detail Levels

Log volume depends on event count, average size, request rate, retention duration, and replica factor. A rough estimate:

\[
\text{Volume/day} = \text{bytes/event} \times \text{events/second} \times 86\,400
\]

Then multiply by retention days and replica/overhead factors; if compression applies, use a compression ratio measured on real data.

For example, a system emitting an average of 15 events/second at 1.5 KB each:

\[
1.5\text{ KB} \times 15 \times 86\,400 \approx 1.94\text{ GB/day}
\]

Keeping 30 days equals roughly 58 GB of raw data before replicas, indexes, metadata, compression, and query costs. If a change raises event emission from 15 to 60 events/second, volume quadruples even with unchanged business traffic. Therefore, measure actual event rates and sizes after deployment.

Cost-reduction measures should preserve investigative utility:

- Emit one summary event per stage instead of logging every streaming token or chunk.
- Use `INFO` for tracked milestones; scope `DEBUG` and `TRACE` to specific packages, tenants, or time windows.
- Sample successful traces at a steady rate; keep error traces and high-latency traces per policy.
- Keep aggregated metrics instead of creating metric labels from `request_id`, `conversation_ref`, or `document_id`.
- Keep prompts, answers, and RAG documents out of standing logs; use a separate evidence store when justified.
- Enforce event size limits and strip unneeded fields before sending to collectors.

Sampling must be designed carefully. Randomly sampling only successful requests works well, yet rare errors can vanish from traces if sampled blindly. You can retain all metadata-filtered error events while sampling successful traces. With tail-based sampling, collectors can decide to keep traces after observing status and latency; account for buffer capacity and collector reliability.

## 7. Configuring Log Levels in Spring Boot

You can set log levels per package in `application.yml`. Example:

```yaml
logging:
  level:
    root: INFO
    com.example.ai: INFO
    com.example.ai.retrieval: WARN
    org.springframework.ai: INFO
    org.springframework.web: WARN
```

In this example, the application keeps summary info at `INFO`, while the retrieval package logs warnings and above during normal operation. When retrieval investigation is needed, operations can elevate just that package to `DEBUG` through a secured administrative mechanism, then restore the prior level when the window expires.

Do not set all of `org.springframework` or the entire application to `DEBUG` just to find one bug in the retriever. A broad package can include HTTP clients, frameworks, SDKs, and components logging detailed requests/responses. Inspect actual log output in staging before enabling in production.

### 7.1. Rotating Log Files with Logback

If the application writes logs to files with Logback, use time- and size-based rolling policies. Example `logback-spring.xml`:

```xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <appender name="ROLLING_FILE"
              class="ch.qos.logback.core.rolling.RollingFileAppender">
        <file>logs/application.log</file>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
        <rollingPolicy class="ch.qos.logback.core.rolling.SizeAndTimeBasedRollingPolicy">
            <fileNamePattern>logs/archive/application.%d{yyyy-MM-dd}.%i.log.gz</fileNamePattern>
            <maxFileSize>100MB</maxFileSize>
            <maxHistory>14</maxHistory>
            <totalSizeCap>5GB</totalSizeCap>
        </rollingPolicy>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE" />
        <appender-ref ref="ROLLING_FILE" />
    </root>
</configuration>
```

`maxFileSize` caps each file's size before creating the next index file in the same period; `maxHistory` caps the number of time periods kept; `totalSizeCap` caps total archive size under the rolling policy. Values in this example are illustrative only. `maxHistory` does not replace retention policies in object storage, log collectors, or backups. When deploying to containers or cloud platforms, sending logs to stdout/stderr and letting agents or the platform manage storage, rotation, and retention is typically preferred.

The pattern above only illustrates plain-text formatting. For production, prefer structured logging and ensure fields are filtered before emission. Never place prompt content or payloads inside `%msg`.

## 8. Time-Bounded, Controlled Debug Enablement

Debugging can help explain hard-to-reproduce behavior, yet requires clear turn-on and turn-off procedures. A safe operational workflow includes:

1. Create an incident or ticket stating the reason for raising log levels, target component, and request scope.
2. Select the narrowest possible logger, such as the retriever package rather than the root logger.
3. Verify allowlists and redaction remain active; never allow debug to accidentally write prompts or secrets.
4. Set an expiry timestamp immediately upon enabling. If the platform lacks TTL support, schedule a reminder and assign an owner to restore the prior level.
5. Monitor event rate, volume, and emitted data during debug mode.
6. Restore the original log level, verify the configuration reverted, and close the ticket.
7. Delete debug captures when retention expires; if evidence must be kept for an incident, transfer it via an approved workflow.

Spring Boot Actuator provides a `loggers` endpoint to view and adjust log levels when enabled and properly secured. Expose the endpoint only on required management interfaces, require authentication/authorization, restrict network access, and audit changes. Never expose logger management endpoints publicly to the Internet. Logger name, previous level, new level, actor, and expiry timestamp should be recorded in an audit event.

When enabling debug via runtime configuration, remember that changing a log level may affect an entire instance or a group of instances. In multi-replica environments, identify the target scope and ensure all instances revert. If configurations diverge, some requests may produce verbose logs while others do not, making investigations inconsistent.

## 9. Common Mistakes When Setting Log Levels and Retention

| Mistake | Impact | Fix |
|---|---|---|
| Leaving root logger at `DEBUG` long-term | Bloats volume and risks leaking library payloads | Keep root at appropriate level; enable specific loggers per incident |
| Using `ERROR` for all low evaluation scores | Mixes technical errors with model quality | Store scores/verdicts separately and alert on thresholds |
| Using the same retention for every data type | Payloads kept too long or logs expire before investigation window | Set separate policies for logs, traces, metrics, audits, and payloads |
| Rotating files without setting final retention | Archives or backups accumulate indefinitely | Define retention in collectors and final storage |
| Sampling all events identically | Can miss rare errors and anomalous traces | Design sampling by status, latency, and purpose |
| Enabling debug and forgetting to turn it off | Drives up cost and expands data exposure | Enforce TTL, owner, auditing, and restoration checks |
| Deleting primary logs while forgetting exports/backups | Expired data survives in copies | Cover the entire lifecycle and test deletion workflows |
| Using operational logs as the sole audit store | May lack integrity and access controls | Use a separate audit pipeline with strict write/delete controls |

## 10. Hands-On Exercise

A Spring AI service handles 40 requests/second. Each request emits an average of 5 events, averaging 1.2 KB per event. The service uses RAG, calls a model, and runs an evaluator on a fraction of traffic. Currently the team keeps all logs at `DEBUG` for 90 days and logs prompts alongside answers.

Redesign the policy:

1. Classify data into operational logs, audit/security, traces, metrics, and payloads.
2. Choose log levels for successful requests, retries, empty retrievals, model failures, and below-threshold evaluations.
3. Propose retention per category and explain the purpose of each duration.
4. Calculate daily raw log volume from the given figures, then estimate total volume for a 30-day retention window.
5. Determine which events need sampling and how to ensure error traces remain investigable.
6. Design a workflow to enable `DEBUG` on the retriever during an incident and auto-revert afterward.
7. Define how payloads and copies are deleted once retention expires.

**Self-check criteria:** the new policy explains why each event uses its log level, who needs access, how long data persists, how copies are deleted, and how temporary debug is enabled. Operators can still monitor latency, tokens, errors, and quality without storing full conversation content in general logs.

## 11. Pre-Release Checklist

- [ ] Every event category has rules for selecting `ERROR`, `WARN`, `INFO`, `DEBUG`, or `TRACE`.
- [ ] Low evaluation scores are distinguished from technical errors.
- [ ] Operational logs, audits, traces, metrics, and payloads have separate retention policies.
- [ ] Retention durations have documented purpose, owner, and policy basis.
- [ ] Sensitive payloads are filtered, encrypted, access-controlled, and time-bounded.
- [ ] Backups, exports, caches, and archives are included in data deletion plans.
- [ ] Rolling policies and final storage retention are configured independently and tested.
- [ ] Sampling preserves error metadata and traces needed for investigation.
- [ ] Debug/trace captures have narrow scope, TTL, and an accountable owner for shutoff.
- [ ] Log level changes and evidence access are audited.
- [ ] Log volume and event rates are monitored to detect abnormal log spikes.

A sound logging policy equips operations teams with the right level of detail for each decision and retains data only as long as needed. When log levels, retention, access controls, and deletion workflows are designed together, a Spring AI system can investigate incidents, track quality, and control costs without accumulating unnecessary sensitive data.
