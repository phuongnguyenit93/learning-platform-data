# Usage Metrics

## 1. Usage metrics in DSL lifecycle governance

A Domain-Specific Language (DSL) is typically developed and operated across multiple phases: design, experimentation, release, adoption, extension, maintenance, and sometimes retirement. Throughout that lifecycle, the team needs to know how the language is being used, which features deliver value, which versions remain active, where errors occur, and what friction users experience.

**Usage metrics** are quantities collected and aggregated to describe adoption levels, usage patterns, and DSL outcomes over time. They can reflect counts of workspaces, projects, files, compile jobs, workflow executions, feature adoption, deprecated syntax usage, error rates, or completion rates for a process.

For example, a DSL team might want to answer:

- How many projects are using the DSL this month?
- How many projects have upgraded to the new language version?
- Which features are used frequently?
- How many sources still use deprecated syntax?
- After which release did parser errors or type errors spike?
- Is runtime execution stable and meeting target latency?
- At which step do users typically drop off while authoring or deploying DSL code?
- Was a newly released feature actually adopted?

Metrics enable evidence-based decisions. However, numbers are only meaningful when the measured subject, unit, timeframe, data source, and interpretation limits are clearly defined.

## 2. Measurement objectives

Do not collect every event merely because it is measurable. Every metric must tie to a concrete governance question or decision.

### 2.1. Measuring adoption

Determine how widely the DSL has been adopted across teams, projects, tenants, or environments.

### 2.2. Measuring feature usage

Identify heavily used, rarely used, or undiscovered features to prioritize documentation, UX, and roadmap improvements.

### 2.3. Measuring version adoption

Know which language versions, compiler versions, or runtime versions projects are running in order to plan deprecations and migrations.

### 2.4. Measuring quality

Track compile failures, diagnostics, runtime errors, migration failures, and obstacles preventing users from completing work.

### 2.5. Measuring reliability and performance

Evaluate the compiler service, language server, and runtime for latency, throughput, availability, resource utilization, and error rates.

### 2.6. Measuring lifecycle health

Detect legacy features no longer used, dependencies approaching end-of-support, or deprecated syntax that remains widespread.

### 2.7. Supporting investment decisions

Combine usage data with maintenance costs to decide whether to retain, improve, replace, or remove a feature.

### 2.8. Measurement is not individual surveillance

The goal is understanding product adoption and health. Never turn usage metrics into tools for tracking individual developer productivity or ranking users.

## 3. Distinguishing metrics, events, logs, and traces

Different types of observability data serve different roles.

### 3.1. Events

An event records an occurrence at a specific point in time, such as `project_created`, `compile_completed`, `feature_used`, or `migration_started`. Events typically carry a timestamp and several attributes.

### 3.2. Metrics

A metric is a numeric value aggregated over time or across dimensions, such as compiles per hour, compile success rate, or p95 latency.

### 3.3. Logs

Logs capture detailed records of events or errors for investigation. Logs may contain messages and context, though sensitive data must be avoided.

### 3.4. Traces

Traces connect multiple operations across a single flow—for example, a request moving from editor through the language server, compiler service, and artifact store.

### 3.5. Relationships

Events can serve as the source for computing metrics; logs and traces help explain root causes when metrics shift. Never use high-cardinality metrics as a substitute for logs or traces.

## 4. Categories of usage metrics

A DSL governance system can organize metrics into clear groups.

| Group | Core Question | Examples |
|---|---|---|
| Adoption | Who is using it? | Active projects, active workspaces |
| Activity | How frequently is it used? | Compile count, execution count |
| Feature | Which capabilities are used? | Feature adoption, syntax frequency |
| Version | Which versions are in use? | Version distribution |
| Quality | Are users hitting friction? | Compile success rate, diagnostics |
| Performance | Is the system fast and stable? | Latency, throughput, memory |
| Lifecycle | What needs maintenance or removal? | Deprecated usage, migration progress |
| Outcome | Are tasks succeeding? | Workflow completion, task success |

Groups can correlate with one another. For example, rising adoption alongside falling compile success may indicate onboarding or documentation is lagging behind new user growth.

## 5. Adoption metrics

Adoption measures how extensively the DSL is put into use across an organization or product.

### 5.1. Registered projects

The number of projects registered with the DSL. This indicates potential scale, though a created project is not necessarily active.

### 5.2. Active projects

The number of projects exhibiting defined activity within a time window, such as at least one successful compile or workflow execution.

### 5.3. Active workspaces

The number of workspaces where users open or edit DSL files. Define activity precisely so workspaces simply left open in the background are not counted as active.

### 5.4. Active users

Daily, weekly, or monthly active users can be measured if compliant with privacy policy. Prefer aggregating by team or tenant when individual identification is unnecessary.

### 5.5. Adoption rate

The proportion of eligible projects using the DSL:

\[
Adoption\ Rate =
\frac{Active\ DSL\ Projects}{Eligible\ Projects}
\times 100\%
\]

The denominator must be defined. Counting only projects granted DSL access yields a very different ratio than measuring across the entire organization.

### 5.6. New adoption

The number of projects beginning to use the DSL for the first time during a period. Distinguish newly created projects from existing projects adopting the DSL.

### 5.7. Retention

Retention measures the percentage of projects continuing usage after a given interval following initial adoption. Cohorts grouped by starting month work well here.

### 5.8. Churn

Churn measures projects becoming inactive or leaving the DSL. Distinguish temporary pauses, intentional archiving, migration to alternatives, and completed project lifecycles.

## 6. Activity metrics

Activity metrics describe usage intensity over time.

### 6.1. Compile count

>Number of times the compiler is invoked. Separate interactive compiles, CI compiles, batch compiles, and automated compiles.

### 6.2. Execution count

>Number of times the DSL runtime executes workflows, rule sets, or configurations.

### 6.3. Source changes

>Number of saves or edits can indicate editing volume, though it is not a direct measure of productivity.

### 6.4. Build frequency

>How often projects using the DSL are built. This reflects development or CI cadence.

### 6.5. Session duration

>Active duration of an editor or language server session. Avoid assuming longer sessions always equate to user success.

### 6.6. Successful workflow count

>Number of workflows reaching defined business completion states, not merely runtime invocation counts.

### 6.7. Activity distribution

>Breakdowns by hour, day, team, environment, or operation aid capacity planning. Never collect dimensions more granular than needed.

## 7. Feature usage metrics

Feature usage reveals which specific DSL capabilities users rely on.

### 7.1. Feature adoption

>Percentage of projects using a given feature out of projects eligible to use it.

### 7.2. Feature invocation

>Number of times an operation or construct is executed. Distinguish source declarations from runtime invocations.

### 7.3. Syntax frequency

>Counts occurrences of a syntax construct in source code, such as `retry` blocks, pattern matching, or typed durations. Aggregate by project and version rather than storing raw source.

### 7.4. Feature depth

>A feature may be used at basic or advanced levels. Specific capabilities can be tracked, provided definitions are clear and do not cause metric explosion.

### 7.5. Feature discovery

>Measuring views of documentation, autocomplete suggestions, or related samples helps gauge discoverability. Documentation views do not prove the feature was adopted.

### 7.6. Feature outcome

>Measures results after using a feature, such as workflow success rate when using a retry policy. Avoid claiming causality when groups using the feature have different workloads than non-users.

### 7.7. Low-usage features

>Infrequently used features might be unnecessary, hard to find, confusing, meant for rare cases, or newly released. Combine quantitative data with qualitative feedback before removing anything.

## 8. Version adoption and migration metrics

In lifecycle governance, knowing which versions source files target is essential for safe upgrades.

### 8.1. Version distribution

>Share of projects across language versions, compiler versions, and runtime versions. Never collapse these three version dimensions into a single metric.

### 8.2. Upgrade rate

>Percentage of projects migrating from an older version to a newer version over a given period.

### 8.3. Time to upgrade

>Elapsed time from a new version's release until projects complete upgrading.

### 8.4. Deprecated syntax usage

>Number of projects or source units still using deprecated constructs. Track by construct ID and language version.

### 8.5. Migration completion

>Percentage of completed migrations out of total projects requiring migration.

### 8.6. Migration failure rate

>Percentage of migration jobs failing or requiring manual intervention. Categorize by rule, source construct, and version to pinpoint causes.

### 8.7. Compatibility mode usage

>Number of projects keeping compatibility flags enabled. This metric indicates whether a flag can be safely retired or if the support window must be extended.

### 8.8. Unsupported versions

>Number of compile or runtime requests targeting end-of-support versions. Distinguish source issues from outdated tool invocations.

## 9. Quality metrics

Quality metrics reflect the experience and reliability of DSL source code.

### 9.1. Compile success rate

\[
Compile\ Success\ Rate =
\frac{Successful\ Compiles}{All\ Eligible\ Compile\ Attempts}
\times 100\%
\]

Specify whether canceled compiles, timeouts, or syntax errors are included in the denominator.

### 9.2. Diagnostic rate

>Number of diagnostics per compile or per source unit. Separate warnings, errors, and informational messages.

### 9.3. First-pass success

>Rate at which source compiles cleanly on the first attempt during authoring or onboarding workflows. Define clear time windows and session boundaries.

### 9.4. Runtime success rate

>Percentage of executions finishing successfully out of all eligible executions.

### 9.5. Error category distribution

>Classify syntax, type, semantic, dependency, permission, timeout, and runtime errors to spot friction points.

### 9.6. Recovery rate

>Percentage of errors resolved within the same session or a defined timeframe. This serves as an experience signal, not sole proof of compiler quality.

### 9.7. Regression rate

>Count of newly surfaced defects after a release, or the rate of previously passing sources failing post-upgrade.

### 9.8. Support burden

>Count of tickets, incidents, or support requests tied to the DSL. Normalize by active projects or users to avoid skewed comparisons as adoption grows.

## 10. Performance and reliability metrics

Usage metrics should pair with operational metrics because higher activity changes system load.

### 10.1. Compile latency

>Track compile durations via percentiles such as p50, p90, and p95. Averages can mask severe tail latency.

### 10.2. Runtime latency

>Measure DSL execution duration by workflow type or operation class. Never use customer IDs as metric labels.

### 10.3. Throughput

>Number of compiles or executions completed per unit of time.

### 10.4. Queue time

>Duration jobs wait prior to processing. Rising queue times point to capacity or scheduling bottlenecks.

### 10.5. Memory usage

>Monitor heap, RSS, allocation rates, peak memory, and concurrent jobs. Categorize by workload size where helpful.

### 10.6. CPU utilization

>CPU by compiler phase or runtime worker spots heavy workloads, though it must be paired with throughput for proper interpretation.

### 10.7. Availability

>Percentage of time the compiler or runtime service successfully handles requests under defined SLIs.

### 10.8. Saturation

>Watch thread pools, queues, connection pools, memory headroom, and rate limits to spot approaching overload.

## 11. Outcome metrics

High activity does not automatically prove the DSL creates value. Measure actual work outcomes.

### 11.1. Workflow completion

>Percentage of workflows reaching desired terminal states.

### 11.2. Time to completion

>Elapsed time from start to finish of a business task. Separate external dependency wait times from DSL processing time.

### 11.3. Automation coverage

>Percentage of eligible processes modeled or automated with the DSL.

### 11.4. Manual intervention

>Count of workflows needing human intervention or percentage of executions routed to manual review.

### 11.5. Rework rate

>Percentage of processes requiring re-execution due to bad configurations or rules. Define causes clearly and exclude legitimate automated retries.

### 11.6. Business outcomes

>Depending on the domain, measure reduced processing times, fewer business errors, or higher consistency. Only use metrics with reliable definitions and data sources.

### 11.7. Attribution

>When multiple changes contribute to an outcome, avoid crediting all gains solely to the DSL. Use cohorts, baselines, or controlled rollouts for careful analysis.

## 12. Metric definitions and data contracts

Metrics must be defined consistently before instrumenting.

### 12.1. Name

>Metric names should be concise, meaningful, and follow shared conventions. Avoid multiple differently named metrics measuring the exact same concept.

### 12.2. Unit

>Explicitly state count, bytes, milliseconds, ratio, or percentage. Never mix units within the same time series.

### 12.3. Event boundaries

>Specify exact start and stop points. For instance, does compile duration include queue time?

### 12.4. Denominators

>For rates, define the set of eligible requests. Exclusions for canceled or invalid events must be documented in the definition.

### 12.5. Dimensions

>Common dimensions include service, operation, environment, language version, compiler version, outcome, and error category.

### 12.6. Cardinality

>Bound dimension values. User IDs, project IDs, file paths, or request IDs produce high cardinality and belong in controlled logs/traces instead.

### 12.7. Ownership

>Every key metric needs an owner, purpose, source, retention policy, and dashboards or alerts that consume it.

### 12.8. Schema version

>Event schemas require versioning. Consumers must handle new fields or compatible changes per contract.

## 13. Instrumentation and telemetry

Instrumentation is adding capabilities to emit events or metrics inside the compiler, runtime, and tooling.

### 13.1. Instrumentation points

>Commonly useful hooks:

- Project or workspace opened.
- Source parsed or compiled.
- Compilation succeeded or failed.
- Feature or operation invoked.
- Workflow started, completed, or failed.
- Migration started, completed, or requiring intervention.
- Runtime or compiler service timed out.

### 13.2. Event schema

>An event may contain event name, timestamp, schema version, environment, language version, operation, and outcome. There is no need to transmit full source code.

### 13.3. Local vs. remote telemetry

>Telemetry can aggregate locally before sending summaries, or emit stripped-down events. Choices depend on privacy, precision, and operational needs.

### 13.4. Sampling

>Sampling lowers volume by keeping only a fraction of events. Errors or rare events can use separate sampling rules so critical signals are not dropped.

### 13.5. Buffering

>Clients can buffer events while offline and flush later. Buffers need size limits, retry policies, and duplicate handling.

### 13.6. Delivery semantics

>Telemetry often uses at-least-once delivery, meaning duplicates can occur. Use event IDs or aggregation windows to deduplicate where needed.

### 13.7. Instrumentation overhead

>Measure CPU, memory, and latency added by telemetry. Instrumentation must never alter semantics or significantly slow the compile path.

## 14. Privacy, security, and data minimization

Usage metrics can reveal work habits or contain sensitive metadata. Clarify exactly what is collected and why.

### 14.1. Data minimization

>Collect only fields needed for the measurement question. Raw DSL source, literal values, or request payloads are rarely needed.

### 14.2. Pseudonymous identifiers

>If cohort tracking is needed, use pseudonymous identifiers or aggregate by tenant/team rather than direct personal identities.

### 14.3. Sensitive content

>Never put secrets, tokens, personal data, source literals, or business payloads into metric labels.

### 14.4. Access control

>Dashboards and raw event stores need role-based access control. Even aggregated data can be sensitive when tenants or groups are very small.

### 14.5. Retention

>Set retention periods for raw events, aggregates, and traces. Raw data usually requires shorter retention than aggregated series.

### 14.6. Opt-in and policy

>Telemetry in developer tools must comply with organizational policies, consent, or opt-in requirements. Users must know what is collected and for what purpose.

### 14.7. Regional processing

>When forwarding events to analytics systems, define storage and processing regions per organizational requirements.

## 15. Aggregation and cohort analysis

Aggregation transforms raw events into actionable governance metrics.

### 15.1. Time windows

>Pick minute, hour, day, week, or month windows based on the question. Operational alerts need short windows; adoption trends usually need longer windows.

### 15.2. Cohorts

>Group projects by adoption start date, initial version, or migration date. Cohorts enable comparing retention and upgrade behavior cleanly.

### 15.3. Rolling windows

>Rolling 7-day or 30-day active counts smooth out workweek and holiday variations.

### 15.4. Distinct counts

>Counting unique projects or workspaces requires clear identity rules and handling renames, forks, or archival.

### 15.5. Percentiles

>Aggregate latencies via percentiles rather than relying only on means. Ensure sufficient sample sizes for meaningful percentiles.

### 15.6. Normalization

>Comparing raw error counts across vastly different project sizes misleads. Use error rates per compile or execution instead.

### 15.7. Small cohorts

>Groups with very few projects risk re-identification or heavy noise. Merge groups or suppress values below a safe threshold.

## 16. Dashboards for DSL governance

Dashboards should answer focused sets of questions rather than cramming every metric onto one screen.

### 16.1. Adoption dashboard

>Displays active projects, adoption rate, new projects, retention, and churn over time.

### 16.2. Feature dashboard

>Displays feature adoption, frequency, versions, and deprecated syntax usage.

### 16.3. Version dashboard

>Displays distribution, upgrade progress, migration failures, and projects remaining on unsupported versions.

### 16.4. Quality dashboard

>Displays compile success, diagnostic rates, runtime success, and top error categories.

### 16.5. Reliability dashboard

>Displays latency percentiles, throughput, availability, memory, queue depth, and saturation.

### 16.6. Outcome dashboard

>Displays workflow completion, time to completion, manual interventions, and rework.

### 16.7. Context

>Every chart needs a timeframe, unit, denominator, filters, and a link to its metric definition. Never display percentages without stating the denominator.

## 17. SLIs, SLOs, and alerting

Usage metrics support operations through Service Level Indicators (SLIs) and Service Level Objectives (SLOs).

### 17.1. SLI

>An SLI measures a specific service aspect, such as the proportion of successful compile requests or p95 compile latency.

### 17.2. SLO

>An SLO sets an internal target for an SLI over a period—for example, 99.5% of eligible compile requests completing within the target latency.

### 17.3. Error budgets

>An error budget is the permissible margin of failure under the SLO. When the budget burns rapidly, teams can prioritize reliability before shipping new features.

### 17.4. Alert thresholds

>Alerts should trigger on sustained impact and trends rather than brief spikes. Combine absolute thresholds, rates, and durations.

### 17.5. Adoption alerts

>Fire alerts if deprecated usage fails to drop ahead of sunset dates or migration progress falls behind schedule.

### 17.6. Alert fatigue

>Too many unactionable alerts degrade effectiveness. Every alert needs an owner, runbook, and clear resolution conditions.

## 18. Instrumentation example in Java

The following example illustrates recording compile duration and outcome using a small metrics interface. It is a conceptual pattern independent of any specific telemetry library.

### 18.1. Metric interface

~~~java
import java.time.Duration;

public interface DslMetrics {
    void compileCompleted(
            String languageVersion,
            String outcome,
            Duration duration
    );
}
~~~

### 18.2. Instrumenting the compiler boundary

~~~java
import java.time.Duration;

public final class InstrumentedCompiler {
    private final Compiler compiler;
    private final DslMetrics metrics;

    public InstrumentedCompiler(Compiler compiler, DslMetrics metrics) {
        this.compiler = compiler;
        this.metrics = metrics;
    }

    public CompilationResult compile(SourceFile source) {
        long started = System.nanoTime();
        String outcome = "success";
        try {
            return compiler.compile(source);
        } catch (RuntimeException error) {
            outcome = "failure";
            throw error;
        } finally {
            Duration elapsed =
                Duration.ofNanos(System.nanoTime() - started);
            metrics.compileCompleted(
                source.languageVersion(),
                outcome,
                elapsed
            );
        }
    }
}
~~~

In production implementations, distinguish syntax errors, cancellations, timeouts, and internal failures. Never place source text or exception messages that might contain sensitive data into metric labels.

### 18.3. Counters and histograms

A metrics backend can use counters for compile counts and histograms for durations. Counters increment per event; histograms enable latency distribution analysis.

### 18.4. Low-cardinality labels

Suitable labels include language version, compiler version, operation class, and outcome. Project IDs, file paths, or user IDs should not be default metric labels.

### 18.5. Event aggregation

When clients are offline, events can be buffered and flushed in batches. Enforce size caps, retries, and deduplication.

## 19. Example event definition for DSL usage

A compile event can be represented as:

~~~json
{
  "event": "dsl.compile.completed",
  "schemaVersion": 1,
  "timestamp": "2026-01-15T10:20:30Z",
  "languageVersion": "2",
  "compilerVersion": "4.1",
  "environment": "ci",
  "outcome": "success",
  "durationMs": 184
}
~~~

This is an illustrative payload. Production events must follow the analytics system's schema registry or data contract.

### 19.1. Do not send source code

>Events do not need the full DSL file. To track feature usage, send allowlisted feature IDs and aggregates.

### 19.2. Schema evolution

>Adding optional fields is generally more compatible than changing types or dropping fields. Consumers must handle event versions per contract.

### 19.3. Deduplication

>Include an event ID or idempotency key if the transport can redeliver events.

### 19.4. Timestamp semantics

>Distinguish event time, processing time, and ingestion time to prevent misanalysis when offline clients flush delayed events.

## 20. Data quality and metric governance

Inaccurate or inconsistent metrics lead to bad decisions.

### 20.1. Missing events

>Clients might disable telemetry, go offline, or crash before sending. Never interpret low event counts as low usage when collection coverage is unclear.

### 20.2. Duplicate events

>Retries or replays can produce duplicate events. Deduplicate by event ID or aggregation rules.

### 20.3. Clock skew

>Unsynchronized client clocks can scramble event ordering. Record both event timestamps and ingestion timestamps.

### 20.4. Version drift

>Producers and consumers may use mismatched schema versions. Monitor unknown fields, parse failures, and compatibility.

### 20.5. Metric ownership

>Every metric needs an owner, definition, data source, unit, retention, and clear purpose.

### 20.6. Change review

>Changing formulas or denominators breaks historical trends. Version metric definitions and annotate dashboards.

### 20.7. Data lineage

>Knowing which events, pipelines, and transformations compute a metric simplifies auditing and troubleshooting.

## 21. Common pitfalls

### 21.1. Counting every request as active usage

>Health checks, retries, and automation can artificially inflate activity. Define active events purposefully.

### 21.2. Relying solely on user counts

>One user may own many projects; one project may have many contributors. Pick units matching the question.

### 21.3. Failing to define denominators

>Two dashboards can report conflicting adoption rates if they use different sets of eligible projects.

### 21.4. Collecting raw source to measure features

>Raw source may contain secrets or business data. Prefer feature IDs and aggregates.

### 21.5. High-cardinality metric labels

>File paths or identifiers explode time-series counts, raise costs, and slow dashboards.

### 21.6. Confusing correlation with causation

>Feature adoption and positive outcomes may rise together due to differing user groups or workloads. Analyze cautiously.

### 21.7. Measuring adoption without quality

>Rising usage paired with rising compile failures or runtime errors can signal a troubled rollout.

### 21.8. Conflating source versions and compiler versions

>Accurate migration planning is impossible if those two version types are merged.

### 21.9. Ignoring telemetry overhead

>Instrumentation can slow compiles or raise memory consumption. Measure overhead and apply sensible sampling/buffering.

### 21.10. Dashboards without owners

>Metrics disconnected from decisions or accountable owners become ignored numbers.

## 22. Process for building a usage metrics system

1. **Identify supported decisions.** E.g., prioritizing features, planning migrations, or spotting reliability regressions.
2. **Select measurement units.** Project, workspace, compile, execution, feature, or workflow.
3. **Define metrics.** Specify formulas, units, denominators, timeframes, and dimensions.
4. **Design event contracts.** Choose event names, schema versions, timestamps, and minimal fields.
5. **Select instrumentation points.** Compiler, language server, runtime, migration tools, or platform.
6. **Apply privacy controls.** Data minimization, pseudonymization, access control, and retention.
7. **Build pipelines.** Buffering, transport, deduplication, aggregation, and schema validation.
8. **Create dashboards.** Separate by adoption, features, versions, quality, reliability, and outcomes.
9. **Set SLIs/SLOs where fitting.** Define service targets and actionable alerts.
10. **Monitor data quality.** Watch for missing events, duplicates, clock skew, and schema drift.
11. **Evaluate overhead.** Measure CPU, memory, latency, and network cost of telemetry.
12. **Assign ownership.** Every metric and alert has an owner, runbook, and review schedule.
13. **Interpret cautiously.** Document limits, biases, and what metrics cannot prove.
14. **Adapt across lifecycle.** Update metrics as the DSL adds features, changes versions, or enters maintenance.

## 23. Self-check questions

1. What role do usage metrics play in DSL lifecycle governance?
2. Distinguish events, metrics, logs, and traces.
3. How should an adoption rate define its numerator and denominator?
4. How can active projects, retention, and churn be measured?
5. How does feature adoption differ from feature invocation and feature outcome?
6. How do version distribution and migration completion guide deprecation decisions?
7. How should compile success rate define eligible attempts?
8. Which performance metrics should be monitored for the compiler and runtime?
9. Why is it important to measure outcomes alongside activity?
10. What name, unit, event boundary, and dimensions should a metric definition specify?
11. Which instrumentation points fit editors, compilers, and runtimes?
12. What problems do sampling, buffering, and deduplication solve?
13. How do you minimize privacy risk when collecting feature usage?
14. How does cohort analysis clarify adoption and retention?
15. Which metric groups should dashboards separate?
16. How do SLIs, SLOs, and error budgets relate to DSL services?
17. Why do high-cardinality metric labels cause problems?
18. How can schema drift or missing telemetry be detected?
19. Design an event schema for a migration job covering started, completed, and manual intervention required states.
20. Propose a metric set to decide when a deprecated syntax construct can safely be removed.
