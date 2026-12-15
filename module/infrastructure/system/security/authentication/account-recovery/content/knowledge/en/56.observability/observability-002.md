# Recovery trace correlation — Trace correlation in the account recovery flow

## 1. The problem: one recovery spans multiple executions

An account recovery request typically does not complete within a single HTTP request. A user may submit a request, wait for an email, open a link on another device, provide additional evidence, wait for review, and only then reset a password or enroll a new authentication factor. Afterward, session revocation and security notification tasks may run in separate services.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, observability must support lost passwords, MFA, passkeys, and authentication devices alike. Operators need to trace the path of a workflow and pinpoint slow or failing steps without leaking tokens or identity evidence into telemetry systems.

**Recovery trace correlation** is the practice of connecting those executions via trace context, business identifiers, and appropriate causal relationships. The goal is to answer: "Which operations belong to the same recovery request, which components processed them, and why has the flow not reached the expected outcome?"

A key design principle is that **a recovery workflow may involve multiple traces**. Do not force steps separated by hours into a single open trace, and do not use `trace_id` as an access credential or account identifier.

The `app.recovery.*` attributes in this article are application-specific conventions for illustration; they are not presented as standard OpenTelemetry semantic conventions.

## 2. Distinguish identifier types

| Identifier | Scope | Usage rules |
| --- | --- | --- |
| trace_id | One trace of a distributed execution | Managed by the tracing system; not a recovery identifier |
| span_id | One operation within a trace | Changes per span |
| request_id | One request passing through a defined entry point | Can aid HTTP lookup; does not replace trace_id |
| attempt_id | One attempt by a user or worker to perform an action | A new attempt gets its own identifier |
| recovery_id | One recovery workflow | Server-generated and server-bound; links multiple traces |
| operation_id | One business operation needing tracking or reconciliation | Kept stable across retries of the same operation if required by contract |
| event_id | One business or audit event | Preserved when replaying the same event |
| token_ref | Internal reference to a token | Has no usability as a bearer token |

For example, a user opening the same link twice generates two requests and possibly two traces. If both validly map to the same recovery record, they share the same `recovery_id`. The second call is still a separate attempt; it may be rejected because the grant has already been used.

Do not construct a `trace_id` by truncating a token, hashing an email, or reusing an account ID. Do not use `recovery_id` as an access token. Even when they do not directly grant authority, correlation identifiers can reveal operational relationships and therefore require access controls.

Before a workflow exists or before a trustworthy recovery record is resolved, a request may only have `trace_id` and `attempt_id`. Do not fabricate a `recovery_id` just so every record has all fields populated.

When a caller supplies a `recovery_id`, that value does not prove a business link. The service must resolve and verify the relationship from authoritative data before recording it as a confirmed identifier.

## 3. Traces, spans, and span links have different roles

A span describes a unit of work with a start and an end. Parent-child represents sub-operations within a defined execution relationship. A span link can connect causally related spans, even when they belong to different traces. [Source: OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/).

Applied to recovery:

- An HTTP request making a synchronous call to the policy service can continue the same trace.
- A job processing immediately after message emission can use a producer-consumer relationship according to the chosen instrumentation and messaging conventions.
- A job running after a long wait can start a new trace and attach a link to the context of the scheduling operation.
- A user returning from an email is typically a new request with its own trace; `recovery_id` links it to the prior workflow.
- A manual review step is a separate execution, not a span held open while waiting for staff.

~~~mermaid
flowchart TD
    A[Trace A: receive request] --> A1[Persist recovery R and outbox]
    A1 -. span link .-> B[Trace B: email worker]
    C[Trace C: user opens link] --> C1[Verify and complete recovery grant]
    C1 -. span link .-> D[Trace D: session handling]
    A1 -. recovery_id R .-> C1
    B -. recovery_id R .-> C1
~~~

Dashed arrows represent relationships; not every relationship is parent-child. In real systems, a backend may not provide convenient span-link navigation; a `recovery_id` field in protected logs or indexes still enables looking up related traces.

A link is an observational relationship and does not itself prove an action was authorized. Two traces sharing the same `recovery_id` also do not mean both succeeded or belong to the same authenticated user.

## 4. Propagate trace context across service boundaries

### Use a propagator instead of manually concatenating headers

W3C Trace Context defines `traceparent` and `tracestate`. In format version 00, `traceparent` contains a 32-lowercase-hex-character trace ID, a 16-lowercase-hex-character parent ID, and trace flags; all-zero trace IDs or parent IDs are invalid. The `sampled` flag is a tracing hint, not a guarantee that every span was definitely persisted. [Source: W3C Trace Context](https://www.w3.org/TR/trace-context/).

Format example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

This value illustrates trace context, not a recovery token. Use the SDK's propagator to inject and extract rather than slicing strings manually, generating parent IDs ad hoc, or blindly copying raw headers everywhere.

`tracestate` is for vendor-specific tracing context; do not use it to store emails, account IDs, verification states, or credentials. Recovery authorization must rely on business data and policy, not observability headers.

### Context trust boundaries

Clients can send arbitrary `traceparent` or `baggage` headers. A syntactically valid header may still be attacker-crafted. It does not authenticate the sender, tenant, or relationship to a recovery request.

At public entry points, enforce a clear policy: accept appropriate context only from trusted sources, or start a new internal root trace. If retaining a reference to external context, distinguish its origin and apply limits; never treat that context as a trustworthy business identifier.

Do not allow external callers to force the system to retain every trace simply by setting the `sampled` flag. Collection decisions must stay within the service's own telemetry policy and budget.

OpenTelemetry warns about spoofed external context, propagating context to untrusted services, and sensitive data inside baggage. Outbound propagation must therefore be controlled by destination. [Source: OpenTelemetry — Context propagation, Security best practices](https://opentelemetry.io/docs/concepts/context-propagation/#security-best-practices).

For example, a system may allow propagation across internal services while withholding baggage or internal identifiers from an email provider. Internal client spans still measure the provider call without sharing full context with the third party.

## 5. Correlation within a recovery handling request

An illustrative span tree for completing a password reset:

~~~text
HTTP server span: POST /recovery/complete
  recovery.token.validate
    database lookup
  recovery.policy.evaluate
  recovery.credential.replace
    database transaction
      lock account and recovery grant
      consume grant
      update credential and security epoch
      persist audit/outbox records
  recovery.response.prepare
~~~

Span names should be stable and must not contain tokens, emails, or `recovery_id`. Permitted correlation identifiers belong in dedicated attributes under access control.

An application-specific attribute set might include:

~~~text
app.recovery.id       = recovery-ref-42
app.recovery.purpose  = PASSWORD_RESET
app.recovery.step     = token_validation
app.recovery.outcome  = DENIED
app.recovery.reason   = TOKEN_EXPIRED
~~~

Add `app.recovery.id` only after the server establishes a trustworthy relationship. An invalid token or one that maps to no record should not carry this field.

Business `outcome` and technical span status are two distinct dimensions. A verifier functioning normally while rejecting an expired token is not the same as a database connection failure. Maintain bounded reason codes and consistent status conventions for operations so expected denials do not turn into system errors.

OpenTelemetry defines span statuses `Unset`, `Error`, and `Ok`. Those statuses describe the outcome of the tracked operation; they do not replace a recovery authorization decision or an audit event confirming a credential change. [Source: OpenTelemetry — Span Status](https://opentelemetry.io/docs/concepts/signals/traces/#span-status).

If an agent or framework already creates a server span, do not manually create a duplicate server span with the same meaning just to have a trace. Manual instrumentation should add the business steps that existing instrumentation does not capture.

End spans at the right work boundary. Do not leave a request span open until an email is read or sessions in an external system are revoked.

## 6. Outbox, queues, and delayed jobs

Recovery frequently uses an outbox to emit emails, notifications, or session-handling commands after a business change commits. Minimal observability context can be stored alongside the job record to connect prior and subsequent steps.

Illustrative metadata:

~~~json
{
  "event_id": "evt-delivery-42",
  "operation_id": "op-delivery-42",
  "recovery_id": "recovery-ref-42",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
}
~~~

This is strictly correlation metadata, not the entire job payload. If a job needs to deliver a secret, that secret must be handled in a separate protected business channel; never place it in tracing metadata or log messages.

Design principles:

1. Write job metadata in the same business transaction when preserving the link to the committed event is required.
2. Store only permitted context fields; do not dump all HTTP headers or baggage into the outbox.
3. Workers validate the envelope and load job data under their own authorization; tracing metadata does not replace tenant or resource checks.
4. Pick a clear rule on whether to continue a trace or start a new root with a span link.
5. Each worker execution has its own span and its own `delivery_attempt` if retries need tracking.
6. `event_id` or `operation_id` remains stable for the same event or operation per contract; do not use `span_id` for deduplication.

For jobs running hours later or after a cooldown window, starting a new trace with a link typically accurately represents a new execution. This is a design choice for long-running workflows; there is no mandatory rule that every message must always start a new trace.

When a relay re-dispatches the same event, the trace of the re-send or reprocessing execution may differ. Single-use token enforcement and idempotency remain guaranteed in business logic; correlation only helps observe those attempts.

If a consumer processes a batch from multiple sources, a single span can only have one parent. Bounded multiple links can represent the sources, or per-message processing spans can be split according to instrumentation conventions. Never arbitrarily attach the entire batch to the `recovery_id` of the first message.

Policy wait time, queue dwell time, and worker processing time are three distinct quantities. Do not combine them into one continuous processing span and conclude the worker is slow.

## 7. Java example: new worker trace with a link to the scheduling step

The snippet below illustrates wrapping a delivery step with the OpenTelemetry API. `tracer` is configured externally; `origin` has been extracted via a propagator and processed under the trust policy; `recoveryRef` has been resolved from a valid job.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

final class RecoveryDeliveryTracing {
    static void run(
            Tracer tracer,
            SpanContext origin,
            String recoveryRef,
            Runnable deliveryWork) {

        SpanBuilder builder = tracer
                .spanBuilder("recovery.delivery.process")
                .setSpanKind(SpanKind.CONSUMER)
                .setNoParent()
                .setAttribute("app.recovery.id", recoveryRef)
                .setAttribute("app.recovery.step", "delivery");

        if (origin != null && origin.isValid()) {
            builder.addLink(origin);
        }

        Span span = builder.startSpan();
        try (Scope ignored = Context.root().with(span).makeCurrent()) {
            deliveryWork.run();
            span.setAttribute(
                    "app.recovery.outcome", "PROCESSING_COMPLETED");
        } catch (RuntimeException failure) {
            span.setAttribute(
                    "app.recovery.outcome", "PROCESSING_FAILED");
            span.setStatus(StatusCode.ERROR, "delivery processing failed");
            throw failure;
        } finally {
            span.end();
        }
    }
}
~~~

`setNoParent` creates a root for this execution; `addLink` preserves the relationship to the origin. `Scope` closes when exiting the block and the span is always ended. `Context.root().with(span)` avoids carrying over baggage from another context lingering on the thread. This context and span management uses the API documented in OpenTelemetry's Java documentation. [Source: OpenTelemetry Java — Record Telemetry with API](https://opentelemetry.io/docs/languages/java/api/).

`PROCESSING_COMPLETED` here only states that the `Runnable` finished per its contract. If that step merely enqueued a notification with a provider, it must not be interpreted as the user having received the email. Nor does this code replace transactions, deduplication, or authorization checks inside `deliveryWork`.

Do not call `recordException` with arbitrary messages when an exception may contain a reset URL, response body, or personal data. The example records only a safe error code; outer exception handlers must also follow the same data rules.

With thread pools or `CompletableFuture`, do not assume context propagates automatically across every thread hop. Use propagation mechanisms appropriate for the executor or framework in use. Never use a global variable to hold the "current recovery."

If enriching logger MDC, set and restore or clear fields within the corresponding scope. Closing an OpenTelemetry `Scope` does not automatically guarantee that all custom MDC fields are cleared. A reused thread must not leak the previous user's `recovery_id` into a subsequent job.

## 8. Link logs and audit records to traces

Traces help locate operations and timing; structured logs help explain per-step outcomes. Audit preserves security events under its own contract, such as token grant consumption or credential modification.

The OpenTelemetry log data model includes `TraceId` and `SpanId` fields to associate logs with execution context; they are optional fields. If `SpanId` is present, the corresponding `TraceId` should also be present. [Source: OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/#trace-context-fields).

Example JSON representation of an application log, not a raw OTLP payload:

~~~json
{
  "timestamp": "2026-11-24T04:22:10.315Z",
  "service": "account-recovery",
  "event": "recovery.token.rejected",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "b9c7c989f97918e1",
  "attempt_id": "attempt-ref-7",
  "recovery_id": "recovery-ref-42",
  "purpose": "PASSWORD_RESET",
  "outcome": "DENIED",
  "reason_code": "TOKEN_EXPIRED"
}
~~~

`trace_id` and `span_id` are taken from the actually active context, not copied directly from an incoming header into logs assuming it represents the current span. `recovery_id` comes from the resolved business link.

When writing an audit outbox record inside a transaction, the trace context of the causing operation can be attached. When a relay replays or forwards the audit event, preserve the recorded causal context; if measuring the relay delivery itself, add a separate context with a clear role. Do not overwrite the event's original trace with the trace of the final relay attempt.

An audit event without a `trace_id` can still be a valid event—for example, a legacy task or a state recovery process with no active span. Do not fabricate a fake trace ID just to satisfy a schema. `event_id`, `recovery_id`, and business trail fields must still retain their true meaning.

If a trace was not sampled or has expired past its retention window, logs and audit records may still retain that trace's identifier. Investigation UIs should indicate "no trace data available" rather than concluding the operation never happened.

Do not use technical logs or span events in place of durable audit records for credential changes. A span can be dropped by sampling, an exporter can fail, and trace retention usually differs from audit retention.

## 9. Do not turn correlation into a secret-leakage channel

### Data that must stay out of telemetry

| Data | Handling in illustrative design |
| --- | --- |
| Raw token, OTP, recovery code | Do not log; use an independent `token_ref` when needed |
| Reset URL with secret query or fragment | Do not log full URLs; use normalized routes or operations |
| Password, password hash, MFA seed, private key | Do not place in spans, logs, links, or baggage |
| Session cookie, access token, refresh token | Do not use as correlation IDs |
| Identity proofing dossier | Keep in dedicated evidence store; telemetry holds only authorized `evidence_ref` |
| Email, phone number, real name | Exclude from tracing context; use only approved minimal data |
| Provider request/response bodies | Do not dump automatically; record normalized result codes |
| Client-supplied headers | Parse, bound, and enforce propagation policy |

Scrubbing tokens solely in application logs is insufficient if HTTP instrumentation still captures full URLs, proxies log query strings, or exceptions contain provider requests. Bounds must be enforced at ingestion points, not only in the final dashboard.

Similarly, logging SQL statements with bound parameters or capturing request bodies in diagnostic tools can introduce tokens and evidence into telemetry. Tracing should reflect the operation type, timing, and normalized outcome; it does not need copies of secrets to correlate requests.

Baggage is not the default place for `recovery_id`, and certainly not for a "verified" flag. In this article's design, business identifiers are passed only over selected internal channels and attached to the spans that need them. Putting them into baggage can cause data to propagate to unintended services.

### Links returning from email or browsers

Do not embed `traceparent`, `baggage`, or internal `trace_id` values into a reset URL to connect traces before and after the user opens an email. URLs can pass through link scanners, browser history, analytics, and intermediary logs.

Upon receiving the token through the recovery protocol, the server validates it securely and uses authoritative records to look up `recovery_id`. The new request starts a new trace; the business relationship suffices to find prior executions without exposing tracing context in the URL.

Do not treat an email link scanner opening the URL as proof that the user read the email or authorized a credential change. A trace recording an access only proves the endpoint was invoked within the observed scope.

### Lookup permissions must also be controlled

Knowing a `trace_id` or `recovery_id` must not be sufficient to view account data. The lookup backend must verify the investigator's permissions and tenant scope. Security filters must never come from baggage or an unverified `tenant_ref`.

Correlation increases behavioral linkability. Even random IDs require appropriate retention limits, access controls, and export rules. Do not assume that omitting email addresses renders telemetry completely anonymous.

## 10. Sampling, metrics, and cardinality limits

### Traces can be incomplete

Head sampling decides early; tail sampling uses data already received from a trace to decide retention based on criteria like errors or latency. Pure head sampling cannot guarantee retaining every trace that later encounters an error. [Source: OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/).

In recovery, sampling policies may prioritize retaining traces involving dependency errors, anomalous latency, manual approvals, or session-handling discrepancies. However, such policies need load bounds because an attacker could intentionally send high volumes of failing inputs.

A tail sampler cannot recover spans dropped before reaching it. When a workflow spans multiple traces via span links, keeping one trace does not automatically retain all linked traces. Investigations must still work via business correlation even when partial trace data is missing.

Critical audit events must not depend on trace sampling decisions. Persisting complete records of grant consumption, credential changes, or approvals is a separate data contract.

### Do not put per-workflow identifiers in metric labels

`recovery_id` can be useful in protected logs or spans, but is unsuitable as a label creating one time series per workflow. Likewise, `trace_id`, `token_ref`, and email generate massive cardinality if used as metric labels.

An illustrative aggregate metric may dimension by:

~~~text
recovery_step_duration_seconds{
    step="token_validation",
    purpose="PASSWORD_RESET",
    outcome="DENIED"
}
~~~

This metric name and these labels are application-specific examples, not required standard metric names. `step`, `purpose`, and `outcome` use bounded catalogs. Do not add `recovery_id` or raw reason messages as labels.

If the backend supports exemplars, references from a metric data point to a trace can be used via the appropriate mechanism instead of adding a `trace_id` label to every time series. Viewing the linked trace still requires access authorization.

On the tracing side, also bound the number of attributes, links, value lengths, and indexing scope. Just because an ID is absent from metrics does not mean it can be indexed without limit across every observability system.

## 11. Read timelines without misinterpreting time

A timeline might look like:

~~~text
09:00:00  Trace A receives request and creates recovery-ref-42.
09:00:01  Outbox contains email delivery job.
09:00:04  Trace B processes job; carries link to origin context.
09:08:00  Trace C receives a link open from a different browser.
09:08:01  Trace C denies because the token was already revoked.
~~~

The eight minutes between Trace A and Trace C is not CPU time of the recovery service. It can include email delivery time, user wait time, and link-scanner activity.

To understand latency, separate:

- Processing duration of a single request or job.
- Time a job sits waiting in a queue.
- Scheduled delays or mandatory cooldowns.
- User or approver wait time.
- Time from credential change until session policy takes effect.

Measure local durations using SDK timing mechanisms or an appropriate monotonic clock. Do not assume the difference between two timestamps from two different hosts equals exact latency when clock synchronization or drift is unknown.

Timestamps remain useful for time-window searches. Parent/link relationships, `operation_id`, and business versions determine causality; they cannot be replaced by merely sorting logs by collector ingestion time.

A span saying "token validation completed" does not prove the token was consumed. Concluding a credential change committed requires checking authoritative events and state. Concluding sessions are invalidated requires understanding the verified scope and enforcement mechanism.

## 12. Common correlation mistakes

| Symptom | Possible cause | Design remedy |
| --- | --- | --- |
| Every service becomes a disconnected trace | Missing inject/extract or proxies stripping headers | Define propagation contracts across every boundary |
| Job gets tied to an unrelated request | Stale context left on thread or MDC | Manage scopes and clear context per job |
| One workflow has a trace lasting hours | Keeping a span open across user wait time | Split executions and correlate via recovery_id or links |
| Jobs in a batch share the same recovery_id | Attaching first message's ID to entire batch | Attach context per message or unit of work |
| Token reuse counted as multiple password resets | Confusing technical retries with new business operations | Distinguish event_id, operation_id, and attempt_id |
| Trace missing for an audit event | Not sampled, past retention, or dropped data | Look up via recovery_id and check pipeline health |
| Two tenants' traces visible together | Trusting client metadata or flawed lookup filters | Resolve tenant server-side and enforce backend authz |
| Telemetry contains reset URLs | Overly broad instrumentation, proxies, or exceptions | Strip sensitive data at ingestion points |
| Session revocation "succeeded" yet access remains | Confusing dispatch request with actual enforcement | Reconcile operation and authoritative invalidation mechanism |

During an investigation, a useful sequence is to obtain `recovery_id` from an authorized record, locate related attempts and traces, follow parent/link chains, and cross-check audit records and current state. If traces are missing, check collection and sampling status before concluding no action occurred.

Do not search by pasting a raw token into the observability query box. Use non-authoritative internal references and access-controlled lookup tools.

Correlation design achieves its goal when operators can connect executions, understand accurately which steps are confirmed, and account for missing data—while recovery authorization remains governed by business logic and secrets never propagate through telemetry.
