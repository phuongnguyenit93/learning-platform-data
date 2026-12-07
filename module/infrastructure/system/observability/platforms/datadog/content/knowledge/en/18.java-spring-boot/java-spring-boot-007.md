# Correlating Logback or Log4j2 with Traces

An error log typically shows what happened inside the application; a trace shows which execution contained the error and which services were involved. In a Java application, linking these two signals properly lets an on-call engineer jump from a slow request directly to the logs of that exact request, rather than scanning nearby timestamps.

This lesson belongs to the **Java and Spring Boot** chapter of the Datadog module, focusing on two logging options: **Logback** or **Log4j2**. You will trace the path from the active span, MDC/ThreadContext, and log output to the Trace ID field in Datadog, then verify bidirectional correlation using lab data.

The goal is valid correlation evidence. Flipping a configuration flag or seeing a string of digits in the console completes only part of this path.

## 1. Conditions Needed for a Log to Link with a Trace

The data path can be pictured as follows:

```text
Instrumented request
       |
       v
Active span when application writes log
       |
       v
Tracer supplies trace/span correlation context
       |
       v
Log event + layout/encoder emits identifiers
       |
       v
Agent/collector ships log
       |
       v
Datadog parses and recognizes Trace ID
       |
       v
Find trace logs / open trace from log
```

The Datadog Java tracer supports automatic correlation injection for Logback/SLF4J and Log4j2. Log collection still needs separate configuration. If using a custom parser, trace ID and span ID must be preserved as strings. [Source: Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Linking requires distinguishing three concepts:

| Concept | Role |
| --- | --- |
| Trace ID | Identifies the distributed trace of the execution |
| Span ID | Identifies the active processing step when the log was written |
| Service, env, version | Scopes the application, environment, and release |

Multiple logs in the same request can share the same Trace ID. Span ID can change when the application logs inside different child spans. Therefore, do not require every log in a trace to have the same Span ID.

A valid trace ID in a log also does not guarantee the trace is still available to view. Ingestion, sampling, and retention of the target dataset must be verified separately.

## 2. Choose One Logging Backend Actually Running

SLF4J is a logging API; Logback or Log4j2 can be the backend processing events. A configuration file only takes effect if its corresponding backend and config are actually loaded by the application.

Spring Boot typically brings in Logback via the logging starter. When using Log4j2, pick the matching starter and handle the default logging starter dependency per Boot documentation, rather than adding both backends and hoping the app picks the right one. [Source: Spring Boot Logging](https://docs.spring.io/spring-boot/how-to/logging.html).

This lesson has two branches:

| Branch | Illustrative application config | JSON component |
| --- | --- | --- |
| Logback | `logback-spring.xml` | LogstashEncoder |
| Log4j2 | `log4j2-spring.xml` and JSON event template | JsonTemplateLayout |

Pick one branch per test run. You do not need to switch a project's logger just to get correlation if the current logger is already supported.

Before changing layouts, record the Spring Boot, logger, tracer, and encoder/layout versions. Libraries must be compatible with each other; do not copy old version numbers from an example and assume they fit your project.

## 3. Prepare Tracing and Explicit Log Injection

The lab examples use service `orders-api`, environment `lab`, and version `lesson-18-007`. Assume the Agent receives APM and you have a suitable `dd-java-agent.jar`.

An illustrative JVM command for PowerShell:

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=orders-api" "-Ddd.env=lab" "-Ddd.version=lesson-18-007" "-Ddd.logs.injection=true" "-Ddd.trace.agent.url=http://127.0.0.1:8126" -jar C:/lab/orders-api.jar
```

Replace paths and the Agent URL with actual values. JVM options precede `-jar`. In a container, loopback must be evaluated within the running container's network namespace.

`DD_LOGS_INJECTION` or system property `dd.logs.injection` controls injection of correlation identifiers. The example sets it explicitly so the lab's state is easy to verify. [Source: Java SDK logging configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

This flag does not change appenders, turn every console line into JSON automatically, or replace Agent collection configuration. First verify a request generates a trace, then inspect the log output inside that same request.

There is no need to add a custom span for every log statement. An event occurring inside an active request span already has access to the appropriate context.

## 4. Use a Pattern for Quick Verification in Logback

If you want to inspect correlation fields directly in a lab environment, a Logback pattern can be used:

```xml
<configuration>
    <appender name="LAB_CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%date{ISO8601} %-5level [%thread] trace_id=%X{dd.trace_id} span_id=%X{dd.span_id} %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="LAB_CONSOLE"/>
    </root>
</configuration>
```

`%X{...}` reads values from MDC when the layout formats a log event. [Source: Logback layouts](https://logback.qos.ch/manual/layouts.html).

This pattern checks at the source: does the log contain identifiers? It does not define how Datadog parses logs into correlation fields. If the current format is raw text, you need an integration/parser recognizing the exact format and remapping IDs if needed.

Nor should you build JSON using a pattern like `{"message":"%msg"}` and assume it yields valid JSON. Quotes, newlines, and stack traces can break output unless handled by a proper encoder.

Once verified at the source, the lab moves to structured JSON to test collection and parsing more cleanly.

## 5. Logback Branch: Emit JSON with Required MDC Fields

In an application using Logback, add `net.logstash.logback:logstash-logback-encoder` at a version compatible with your project's Logback/JDK. The sample configuration below writes to a file for the Agent to tail; the directory must exist and the application account must have write permissions.

Place the configuration in the application's `logback-spring.xml`:

```xml
<configuration>
    <appender name="CORRELATED_FILE"
              class="ch.qos.logback.core.FileAppender">
        <file>C:/lab/logs/orders.json</file>
        <append>true</append>

        <encoder class="net.logstash.logback.encoder.LogstashEncoder">
            <includeMdcKeyName>dd.trace_id</includeMdcKeyName>
            <includeMdcKeyName>dd.span_id</includeMdcKeyName>
            <includeMdcKeyName>lab_case</includeMdcKeyName>
            <includeMdcKeyName>lab_run_id</includeMdcKeyName>
            <customFields>{"service":"orders-api","env":"lab","version":"lesson-18-007"}</customFields>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CORRELATED_FILE"/>
    </root>
</configuration>
```

LogstashEncoder supports emitting MDC fields and selecting which keys to keep. When an include list is present, other MDC fields are not automatically added to it. By default, MDC values are written as text. [Source: Logstash Logback Encoder — MDC fields](https://github.com/logfellow/logstash-logback-encoder#mdc-fields).

Here, `service`/`env`/`version` are fixed lab values for easier cross-checking. In real deployments, tie them to application release configuration so logs do not emit an old version while the tracer uses a new one.

Do not use an MDC value writer that turns trace IDs into numbers. Identifiers are not quantities to add, round, or sort numerically.

If the project already uses another structured encoder, inspect its actual JSON first. You may only need to retain the right MDC fields rather than replacing the entire logging setup.

## 6. Log4j2 Branch: Use JSON Template Layout

In an application using Log4j2, ensure the right logging backend is active and include `org.apache.logging.log4j:log4j-layout-template-json` compatible with your Log4j2 version.

Example `log4j2-spring.xml`:

```xml
<Configuration>
    <Appenders>
        <File name="CORRELATED_FILE"
              fileName="C:/lab/logs/orders.json"
              append="true">
            <JsonTemplateLayout
                eventTemplateUri="classpath:correlated-event.json"/>
        </File>
    </Appenders>

    <Loggers>
        <Root level="INFO">
            <AppenderRef ref="CORRELATED_FILE"/>
        </Root>
    </Loggers>
</Configuration>
```

In application resources, the event template `correlated-event.json` can describe each field explicitly:

```json
{
  "timestamp": {
    "$resolver": "timestamp",
    "pattern": {
      "format": "yyyy-MM-dd'T'HH:mm:ss.SSSXXX",
      "timeZone": "UTC"
    }
  },
  "status": {
    "$resolver": "level",
    "field": "name"
  },
  "message": {
    "$resolver": "message",
    "stringified": true
  },
  "service": "orders-api",
  "env": "lab",
  "version": "lesson-18-007",
  "dd.trace_id": {
    "$resolver": "mdc",
    "key": "dd.trace_id",
    "stringified": true
  },
  "dd.span_id": {
    "$resolver": "mdc",
    "key": "dd.span_id",
    "stringified": true
  },
  "lab_case": {
    "$resolver": "mdc",
    "key": "lab_case"
  },
  "lab_run_id": {
    "$resolver": "mdc",
    "key": "lab_run_id"
  },
  "stack_trace": {
    "$resolver": "exception",
    "field": "stackTrace",
    "stackTrace": {
      "stringified": true
    }
  }
}
```

JsonTemplateLayout provides resolvers for message, level, exception, and MDC; `mdc` reads from the Thread Context Map. Templates let you decide field placement and formatting in JSON. [Source: Apache Log4j JSON Template Layout](https://logging.apache.org/log4j/2.x/manual/json-template-layout.html).

After running the application, inspect the actual JSON. Without an active span, the resolver will not produce a valid trace identifier merely because the key exists in the template.

This example keeps identifiers at a clear location. If you wrap the entire context inside an object such as `contextMap`, the parsed attribute path will differ; Trace ID recognition configuration must account for that exact path.

## 7. Ship Logs via a Defined Collection Path

Both JSON branches above write to the lab file `C:/lab/logs/orders.json`. On the Agent, enable log collection and configure tailing that exact file.

The Agent's main configuration needs:

```yaml
logs_enabled: true
```

Example collection section for the separate integration:

```yaml
logs:
  - type: file
    path: "C:/lab/logs/orders.json"
    service: orders-api
    source: java
    tags:
      - env:lab
      - version:lesson-18-007
```

These snippets belong at two different configuration levels; do not put `logs_enabled` inside the `logs` list.

Datadog recommends collecting Java logs by having the Agent tail a file and using JSON to keep stack traces within the same log event while extracting attributes. [Source: Java Log Collection](https://docs.datadoghq.com/logs/log_collection/java/).

In container environments already collecting stdout, you can choose console JSON and container-based collection instead of a file. Define one shipping path per log event and avoid unintentionally collecting the same log via both stdout and file.

When logs appear in the file yet do not show up in Datadog, check the path from the Agent's perspective, read permissions, log collection status, and destination. There is no need to tweak trace injection if logs have not even reached intake.

## 8. Generate Logs Inside an Instrumented Request

The controller snippet below uses SLF4J, so it works with either chosen logging backend. Add it to the Spring Boot web app that already has tracing:

```java
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CorrelationLabController {

    private static final Logger LOG =
            LoggerFactory.getLogger(CorrelationLabController.class);

    @GetMapping("/lab/log-correlation/{id}")
    public ResponseEntity<Map<String, String>> lookup(
            @PathVariable("id") String id,
            @RequestParam(name = "run", defaultValue = "run-a") String run,
            @RequestParam(name = "fail", defaultValue = "false") boolean fail) {

        String previousCase = MDC.get("lab_case");
        String previousRun = MDC.get("lab_run_id");

        MDC.put("lab_case", "java-spring-boot-007");
        MDC.put("lab_run_id", run);

        try {
            LOG.info("Lookup started id={}", id);

            if (fail) {
                IllegalStateException simulated =
                        new IllegalStateException("Simulated lookup failure");
                LOG.error("Lookup failed id={}", id, simulated);
                return ResponseEntity.status(503)
                        .body(Map.of("state", "failed"));
            }

            LOG.info("Lookup completed id={}", id);
            return ResponseEntity.ok(Map.of("state", "ready"));

        } finally {
            restore("lab_case", previousCase);
            restore("lab_run_id", previousRun);
        }
    }

    private static void restore(String key, String previous) {
        if (previous == null) {
            MDC.remove(key);
        } else {
            MDC.put(key, previous);
        }
    }
}
```

The code manages only the lab's two MDC keys. It does not overwrite `dd.trace_id`, clear all of MDC, or generate its own trace IDs.

Restoring previous values prevents this scope from leaking tags onto the next request on a reused thread. Management of other MDC keys from the application or tracer belongs to the components that created them. [Source: Logback MDC](https://logback.qos.ch/manual/mdc.html).

Send one successful request and one failing request:

```powershell
curl.exe -i "http://127.0.0.1:8080/lab/log-correlation/42?run=run-a&fail=false"
```

```powershell
curl.exe -i "http://127.0.0.1:8080/lab/log-correlation/43?run=run-b&fail=true"
```

The IDs and run tags in this lesson are test data. When using real business labels, log only information needed for investigation.

## 9. Inspect Output Before Checking the UI

Open an actual log event from `run-a`. Expectations to verify:

| Component | Check |
| --- | --- |
| JSON event | Each event is valid JSON with intact message content |
| Trace ID | Contains the tracer-generated identifier, preserved as a string |
| Span ID | Reflects the active span when logged |
| Lab fields | Correct `lab_case` and `lab_run_id` |
| Service/env/version | Matches the application generating the trace |
| Timestamp | Reflects log time with an explicit timezone |
| Stack trace | Included inside the error event with needed content intact |

An illustrative output structure:

```json
{
  "message": "Lookup completed id=42",
  "service": "orders-api",
  "env": "lab",
  "version": "lesson-18-007",
  "dd.trace_id": "<TRACER_GENERATED_TRACE_ID>",
  "dd.span_id": "<ACTIVE_SPAN_ID>",
  "lab_case": "java-spring-boot-007",
  "lab_run_id": "run-a"
}
```

Placeholders are not identifiers that can open traces. Use actual data generated by the application to verify.

Do not cast IDs to `long`, `double`, or JavaScript numbers for normalization. Nor should you truncate a trace ID just to match the length of another example. Format and length can depend on the tracer and propagation; let supported components handle them and keep strings intact from the source.

If the output already lost the ID, adding a remapper in Datadog cannot infer the request's true ID.

## 10. Parse the Right Field Before Evaluating Correlation

A JSON log containing `dd.trace_id` must be recognized by Datadog as the Trace ID for correlation. With standard JSON paths, reserved attribute mapping may handle it automatically; if format or placement differs, verify the actual recognition configuration. [Source: Correlated Logs Not Showing Up in the Trace ID Panel](https://docs.datadoghq.com/tracing/troubleshooting/correlated-logs-not-showing-up-in-the-trace-id-panel/).

Compare three hypothetical structures:

| Parsed output | What to check |
| --- | --- |
| `dd.trace_id` | Is it recognized by reserved mapping? |
| `contextMap.dd.trace_id` | Does mapping account for this nested path? |
| `application.trace` | Is there a parser/remapper for the custom field? |

If a custom parser extracts the ID into `application.trace`, a Trace Remapper can use that field as its source. Expected processor representation:

```json
{
  "type": "trace-id-remapper",
  "name": "Correlation from application trace",
  "is_enabled": true,
  "sources": ["application.trace"]
}
```

This is a configuration example, not an API call. The Trace Remapper designates the attribute containing the trace ID linked to the log; it does not create a new trace. [Source: Trace Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/trace_remapper/).

Add processors only when determined necessary. If the pipeline already recognizes `dd.trace_id` properly, adding extra remappers or changing schemas can make verification harder.

With raw text, parse the ID out as a string first, then remap. Test parsers on real logs, including error events with exceptions, rather than only a simple success line.

## 11. Verify from Log to Trace and from Trace to Log

In Log Explorer, start with the lab scope:

```text
service:orders-api env:lab @lab_case:java-spring-boot-007 @lab_run_id:run-a
```

Open an event and inspect the Trace ID recognized by Datadog. Use the link to open the trace, then confirm:

- Resource matches the endpoint just called.
- Service and environment match the application.
- Timestamp matches the sent request.
- The selected log belongs to that exact trace.

Next, go in the reverse direction: open Logs inside the trace panel and select correlation mode by **Trace ID**.

The panel can also show logs by host, container, or pod within the trace's timeframe. Those logs give infrastructure context, yet do not prove they come from the same execution. [Source: Trace panel Logs modes](https://docs.datadoghq.com/tracing/troubleshooting/correlated-logs-not-showing-up-in-the-trace-id-panel/#overview).

Repeat for `run-b`. Confirm the error log and exception sit inside the failing request's trace, and `run-a` logs are not mistakenly linked to `run-b`.

Complete evidence should record the log event, Trace ID, route, run ID, time, and collection path. A console screenshot showing an ID does not verify the entire chain worked.

## 12. Thread Context and Asynchronous Work

Log4j2 Thread Context supports a map and stack tied to a thread. Self-added values must be cleaned up within proper scope; Log4j2 provides `CloseableThreadContext` to help with this. [Source: Apache Log4j Thread Context](https://logging.apache.org/log4j/2.x/manual/thread-context.html).

However, copying MDC or ThreadContext to a new task does not mean active tracing context was propagated. Those are two distinct responsibilities:

| Responsibility | Outcome |
| --- | --- |
| Propagate tracing context | Spans inside the task link properly in the trace |
| Propagate custom logging context | Logs carry desired application labels |
| Emit logging context | Layout actually writes the fields to output |

With executors, schedulers, or reactive pipelines, verify integrations and active context where logs are written. A log at task submission and a log during task execution can happen at different times and scopes.

Do not paper over a context gap by storing the previous request's Trace ID in a static variable or overly long-lived MDC. That creates false links, which is worse than having no link.

If manual injection is needed because a custom logging path is unsupported, read IDs from the active tracing API context, manage scope, and restore values after use. If no span is active, do not fabricate a dummy ID to fill the gap. This lab favors automatic injection to minimize manual management points.

## 13. ID Present yet Trace Missing, or Trace Present yet Logs Missing

Datadog documents the case where a log carries a Trace ID yet the trace is unavailable because it was not ingested or retained. This can happen even with valid injection. Logs also have their own exclusion and quota mechanisms. [Source: Log has a trace ID but the associated trace is missing](https://docs.datadoghq.com/logs/troubleshooting/#log-has-a-trace-id-but-the-associated-trace-is-missing).

Distinguish the situations:

| Observation | Next check |
| --- | --- |
| Source log lacks ID | Active span, injection, actual logger, layout |
| Source has ID, Datadog log lacks ID | Collector, parsing, schema transform, or field processing |
| Datadog recognizes ID, trace fails to open | APM ingestion/retention, timeframe, and view permissions |
| Trace exists, log does not appear | Collection, log level, index, exclusions, quota, and time range |
| Logs from another request appear | Context leakage or viewing by host/time |

If logs are missing only for a specific window, check both timestamps and access permissions. Logs with skewed timezones may fall outside the query window; quotas or restriction queries can also hide data from the investigator. [Source: Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

Do not turn up all logging levels or sampling before knowing which layer drops the data. A small change backed by a clear hypothesis identifies causes faster and avoids flooding output with unreadable logs.

## 14. Lab Exercise with Control Checks

Perform this in a modifiable lab environment. Choose Logback or Log4j2, keeping the tracing config and endpoint from earlier sections.

### Step 1 — Record Baseline State

Document the active logger/backend, tracer version, injection config, output format, collection path, and Trace ID mapping.

Verify a request creates a trace. If APM does not receive data, fix the tracing path before using correlation as success criteria.

### Step 2 — Generate Two Requests with Distinct Run IDs

Send `run-a` (success) and `run-b` (failure). Record timestamps, HTTP responses, and both log groups at the source.

Expectation: each request's logs carry appropriate identifiers; `run-a` MDC keys do not leak into `run-b`. Do not use thread names to infer whether two requests share or differ in traces.

### Step 3 — Verify at Source and After Parsing

Compare source JSON against the event in Datadog:

- Are both IDs preserved as strings?
- Did field names or paths change?
- Do message and exception remain in the same event?
- Do service/env/version match APM data?

If they mismatch, isolate from collector through pipeline instead of editing controller code.

### Step 4 — Induce a Layout Failure in the Lab

In a separate run, intentionally use an output that omits trace/span fields, or drop them from the encoder's include list. Trigger a new request.

Observe that the trace can still exist while the new log lacks sufficient identifiers to link. Restore the layout and retest with a fresh run ID.

The goal is proving injection and serialization are separate steps. Do not use old data to conclude a new configuration took effect.

### Step 5 — Check Logs Outside Request Context

Generate or inspect a startup log outside an instrumented request. Do not require it to carry an HTTP request's Trace ID.

If an out-of-context log carries the previous request's ID, prioritize investigating scope and cleanup. An empty or absent identifier when no span is active is not automatically an error.

### Step 6 — Verify Both Directions in the UI

Open the right trace from the log; from the trace, filter logs by Trace ID and locate the exact log used. Record a results table:

| Run | Logger | ID at source | ID after parse | Opened right trace | Logs by Trace ID | Conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| `run-a` | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual | Baseline |
| `run-b` | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual | Error event |
| Layout error | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual | Control |
| After restore | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual | Final check |

Restore lab configuration and stop test traffic when done. Do not treat enabling injection successfully as proof every logging path in the application has been verified.

## 15. Self-Assessment via a Short Diagnostic Workflow

When receiving a report that "Logback or Log4j2 is not linking to traces," proceed in order:

1. Identify the logger/backend and configuration actually loaded.
2. Find the log for a known request in file/stdout.
3. Check active context and emitted identifiers.
4. Inspect the event after collection/parsing.
5. Confirm Datadog recognizes the right Trace ID field.
6. Open the trace and verify the target data is available.
7. Walk backward from trace to logs using Trace ID mode.

A good conclusion states clearly which steps passed and which lack evidence. For instance, "Source JSON has string IDs; pipeline nests them under a path not covered by mapping" is more useful than "MDC is broken."

You have achieved the lesson's objective when you can explain all three cases: logs not emitting IDs, logs having IDs yet unrecognized, and logs with recognized IDs yet missing traces. When steps are separated clearly, correlation becomes a verifiable investigative path in Java and Spring Boot operations.