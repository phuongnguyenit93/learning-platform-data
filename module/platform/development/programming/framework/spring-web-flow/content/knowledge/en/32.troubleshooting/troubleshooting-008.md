# Invalid Execution Keys and Missing Snapshots

A user reaches the confirmation step, clicks Back, resubmits the form, and hits an error. Another user opens the same URL after logging back in and cannot continue either. Even though both failures are loosely called "invalid execution key", the root cause may lie in key formatting, session state, execution lifecycle, or an evicted snapshot.

Belonging to the **Troubleshooting** chapter of the **SPRING_WEB_FLOW** module, this lesson traces requests from Spring MVC down to the repository, distinguishes each failure category, and shows how to design controlled recovery for multi-step web journeys instead of guessing key strings or assuming every failure means session timeout.

## 1. Diagnostic Objectives

After this lesson, you will be able to:

- Explain why a well-formed key still might not resolve an execution.
- Distinguish a missing execution, a missing snapshot, and an unreadable snapshot.
- Determine whether a request is launching a new flow or resuming an existing one.
- Inspect URL/form generation, session behavior, repository limits, and history policies.
- Choose the appropriate error-handling layer when a flow cannot be restored.
- Write reproduction and regression scenarios for requests carrying stale keys.

First principle: **never manually edit an execution key to make a request "keep going"**. The key is a runtime-issued identifier pointing to stored state, not a screen index that an application can arbitrarily increment or decrement.

## 2. What Does an Execution Key Reference?

The [FlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html) defines the repository responsible for saving, restoring, and removing executions. When persisting an execution, the runtime uses a key to identify restorable state.

With [CompositeFlowExecutionKey](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/support/CompositeFlowExecutionKey.html), the key consists of an execution identifier and a snapshot identifier. Its exact string format is an implementation detail; applications with custom repositories or URL handlers do not necessarily share the same representation.

Conceptually:

```text
execution key
    ├── execution: the stored logical journey
    └── snapshot: a restorable state point in that journey
```

A URL such as `/checkout?execution=e7s3` only illustrates one common form. Never rely on `e7` or `s3` to construct the next key, guess execution counts, or infer which user owns the data.

Keep these identifiers distinct:

| Identifier | Role | Cannot Substitute For |
| --- | --- | --- |
| Flow ID | Selects the definition, e.g., `checkout` | A specific running instance |
| Execution key | References runtime state to restore | Order authorization or order ID |
| HTTP session ID | Associates client with server session per config | A single unique execution |
| State ID | Step name inside the definition | Key to restore execution |
| Business ID | Identifier of an order, draft, or business request | Full flow navigation state |

One session can hold multiple executions. One execution can hold multiple snapshots and traverse a root flow plus subflows. Blurring these boundaries often leads to restoring the wrong data.

## 3. Path of a Flow Continuation Request

```mermaid
flowchart TD
    A[Request with key and optional event] --> B[Parse key via URL handler]
    B --> C{Key parses?}
    C -->|No| X[Malformed key]
    C -->|Yes| D[Look up execution in storage context]
    D --> E{Execution exists?}
    E -->|No| Y[Execution not found]
    E -->|Yes| F[Locate and restore snapshot]
    F --> G{Restorable?}
    G -->|Snapshot gone| Z[Snapshot not found]
    G -->|Unreadable| W[Restoration or deserialization failure]
    G -->|Yes| H[Process event, binding, validation, and transition]
```

This diagram highlights diagnostic decision points; it does not assert that every implementation invokes each method in this exact call sequence. Locking behavior and exception wrapping depend on the repository, version, and integration layer.

Crucially, many failures occur **before the current state is restored to process any event**. Adding an error-handling transition inside the flow cannot fix cases where the runtime has not found the execution yet.

If the request entered a state and then lacked a matching transition for the event, that belongs to navigation troubleshooting. Do not lump every form submission error into key failures.

## 4. Reading Exceptions by Root-Cause Category

| Symptom | Direct Meaning | Next Inspection Target |
| --- | --- | --- |
| `BadlyFormattedFlowExecutionKeyException` | Key string cannot be parsed by repository | Received string, encoding, template, JavaScript, proxy |
| `NoSuchFlowExecutionException` | Referenced execution cannot be found | Session, completed execution, eviction, serving node |
| `SnapshotNotFoundException` | Referenced snapshot cannot be found | Old history, snapshot limits, discard/invalidate |
| `FlowExecutionRestorationFailureException` | Unable to restore execution | Read nested cause; not enough to conclude session timeout |
| `SnapshotUnmarshalException` | Snapshot state failed to deserialize | Serialized payload, class/version compatibility |

These semantics correspond to the official API: [BadlyFormattedFlowExecutionKeyException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/BadlyFormattedFlowExecutionKeyException.html), [NoSuchFlowExecutionException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/NoSuchFlowExecutionException.html), [SnapshotNotFoundException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SnapshotNotFoundException.html), [FlowExecutionRestorationFailureException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRestorationFailureException.html), and [SnapshotUnmarshalException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SnapshotUnmarshalException.html).

Never stop at the first line of the stack trace. Illustrative cause chain:

```text
FlowExecutionRestorationFailureException
    caused by SnapshotNotFoundException
```

This structure points to a missing snapshot, which differs from a restoration failure caused by deserialization. Sharing the same outer exception class does not mean two incidents share the same fix.

This is not a guarantee that every repository wraps exceptions in this exact structure. Record the actual exception classes in your running version and inspect the full cause chain.

## 5. Case A: Unparseable Key

Typical sources of failure:

- Templates emit the literal expression text such as `${flowExecutionKey}` instead of the rendered value.
- JavaScript writes string `"undefined"`, `"null"`, or a stale variable value into the URL/form.
- String concatenation leaves quotes, spaces, or the next parameter's characters attached to the key.
- Query strings get encoded/decoded incorrectly or processed twice.
- Proxies, URL rewriters, or frontend code truncate part of the value.
- Requests include multiple parameters with the same name and parameter parsing picks an unexpected one.

### How to Isolate

Compare three checkpoints, ensuring sensitive values are sanitized if logged:

```text
Runtime value issued in response/redirect
        ↓
URL/form value actually used by the browser
        ↓
Server-side value read from the request before parsing
```

If the key is already malformed in HTML, inspect template rendering or URL generation. If HTML is clean yet the outgoing request is wrong, check JavaScript and submission logic. If what reaches the application differs from what the client sent, inspect intermediaries and parameter reading.

Use browser Network tools to inspect the actual request, including method, query, body, and redirect chain. Do not check only the address bar, since forms can submit different values in the body.

### Use the Runtime-Provided URL

In MVC-integrated views exposing `flowExecutionUrl`, forms should use that URL instead of assembling keys manually:

```html
<form method="post" action="${flowExecutionUrl}">
    <input name="recipientName" />
    <button type="submit" name="_eventId_next" value="next">
        Continue
    </button>
</form>
```

This snippet illustrates a view supporting `${...}` expressions and matching event conventions. Your real view engine must render and escape the URL properly; if using Spring Security, forms must also satisfy CSRF requirements.

Never copy a form action from an older page across every screen. After each response/redirect, the frontend must use the current URL for the displayed execution—not pull a key from a shared "current execution" variable across multiple tabs.

## 6. Case B: Key Parses, Yet Execution Is Gone

A syntactically valid key only proves the string decodes; it does not prove the target state still exists in the current storage context.

Common causes:

| Scenario | Evidence to Look For |
| --- | --- |
| Session expired or invalidated | Session expiration events, lost prior session, storage context reset |
| Client omitted matching session cookie | Cookie path/domain, cookie policy, URL rewriting if enabled |
| User opened URL in another session | Different context from the one that launched the execution |
| Root flow already finished | Completion traces and corresponding execution removal |
| Exceeded execution limit | Recent launches prior to the error and repository limits |
| Request routed to a node without state | Node ID changed and session/repository replication fell short |
| Restart or deploy wiped stored state | Deployment timestamp matching failure, actual store backing |

[DefaultFlowExecutionRepository](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html) removes the execution along with its snapshots once the execution ends. Therefore, resubmitting a URL from an already-completed flow fails to locate the execution even while the session remains active.

### Avoid Over-Inferring from Session IDs

A changed session ID is a clue, not absolute proof that data was erased: some authentication setups rotate session IDs while preserving or migrating session attributes. Conversely, seeing the same cookie value does not guarantee the server still retains that session.

Cross-check actual session store behavior and runtime events. Likewise, sticky sessions keep requests on one node without protecting against node restarts or incompatible snapshots.

If only one flow breaks after a deployment, check data compatibility for that flow rather than assuming the whole cluster lost sessions.

## 7. Case C: Execution Exists, Yet Old Snapshot Is Gone

An execution can continue running under a newer key while an older historical key stops working.

Example:

```text
K1: address
K2: review
K3: payment
K4: review after editing data

User navigates back to the URL carrying K1.
The execution may still exist, yet the snapshot referenced by K1 was evicted.
```

Never manually change `K1` to `K4` and resubmit the `address` screen's form. Data and events from the old page may no longer fit the state restored by `K4`.

### Snapshot and Execution Retention Limits

Illustrative configuration snippet:

```xml
<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-executions="5"
            max-execution-snapshots="20" />
</webflow:flow-executor>
```

The `webflow` prefix requires namespace `http://www.springframework.org/schema/webflow-config`. This is a configuration fragment, not a full Spring context.

According to the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html), `max-executions` caps executions per session; once exceeded, the oldest execution is evicted. `max-execution-snapshots` caps history snapshots per execution. Setting `0` disables snapshot copying for history backtracking; `-1` allows unlimited snapshots under this setting.

Do not raise both limits indefinitely to mask bugs. Measure concurrent user journeys, state footprint, and the history depth the product intentionally supports. Increasing snapshot limits neither restores deleted executions nor fixes malformed keys.

### History Policies Can Intentionally Discard Snapshots

The [History API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/History.html) provides policies to preserve history, discard the leaving view's history, or invalidate all prior history. Example transition:

```xml
<transition on="confirm" to="submitOrder" history="invalidate" />
```

When configuration intentionally blocks backtracking past a step, old URLs failing to resume is expected behavior. What needs improvement in that case is the user recovery experience, not snapshot retention.

Browsers may still display cached pages after clicking Back. Only when the user submits a new request from that cached page does the stale-state error appear. Reproductions must therefore include an actual form post or reload.

## 8. Case D: Snapshot Exists, Yet Cannot Be Restored

If the root cause involves deserialization, separate it from "snapshot evicted". An existing but unreadable snapshot demands a different investigation:

- Classes stored in scope changed structure after deployment.
- A required class is missing from the classpath or incompatible with stored data.
- Snapshot payload is corrupted or not written/read as expected.
- A custom repository or snapshot factory contains a bug.

These are diagnostic hypotheses; confirm them against the exact cause, deployment timing, and active snapshot storage mechanism.

If creating a snapshot fails because an object does not support serialization, the failure may occur **when saving**, not when restoring. Check logs prior to sending the response to confirm the key handed to the client actually points to successfully saved state.

When deploying serialized snapshots, store only serializable domain data in scope. Never store open requests, threads, connections, or live I/O handles inside journey forms. Separate persistent draft state from single-request infrastructure resources.

## 9. Investigation Workflow from Request to Repository

### Step 1: Determine Whether Failure Occurs on Launch or Resume

Launch requests select a flow and pass inputs; continuation requests carry an execution reference. Exact behavior depends on the URL handler.

If a link meant to start a fresh flow accidentally carries an old key, fix the link source. Do not tweak the repository to retain every issued key forever.

### Step 2: Preserve Evidence of the Failing Request

Record timestamp, method, route, event if present, correlation ID, and error category. When distinguishing keys, log a stable redacted reference in controlled observability tools rather than dumping full URLs/cookies into shared logs.

### Step 3: Classify Exceptions and Read Root Causes

Separate parsing failures, missing executions, missing snapshots, and unreadable state. If only a generic wrapper exception appears, trace the nested cause before deciding on a fix.

### Step 4: Cross-Check Against Execution Lifecycle

Look for observable start, pause, snapshot update, completion, or eviction events. Missing logs do not prove an event never occurred; instrumentation may simply not record it.

### Step 5: Inspect Session and Node Context

Cross-check the client's session, serving node, authentication/deployment events, and state store. Failures appearing only when switching nodes point toward cross-node state access issues, though still verify with concrete evidence.

### Step 6: Inspect Policies and Limits

Review `history`, execution/snapshot limits, and flow termination points. Adjust limits only with proof that policy mismatches product requirements.

### Step 7: Check Business State Before Allowing Retries

Never assume a payment did not happen just because the flow failed to restore. An earlier request may have persisted the transaction and then lost the response or failed to save the next navigation step.

Before retrying, use business identifiers and idempotency rules to avoid duplicate operations. An execution key is not a universal deduplication lock for backend side effects.

## 10. Logging Useful Signals for Isolation

Illustrative diagnostic record:

```json
{
  "event": "flow_resume_failed",
  "requestId": "req-42",
  "flowId": "checkout",
  "method": "POST",
  "node": "node-b",
  "keyRef": "key-ref-83",
  "sessionRef": "session-ref-12",
  "failureKind": "SNAPSHOT_MISSING",
  "outerException": "FlowExecutionRestorationFailureException",
  "matchedCause": "SnapshotNotFoundException"
}
```

These fields and values are an application-designed observability convention, not default framework output. Only log flow ID or state ID when reliably known from route/configuration or runtime observation; when an execution fails to restore, never log a guessed state as fact.

Useful metrics include resume failure rates broken down by failure category, flow ID, deployment version, and node. Never use raw execution keys or session IDs as metric labels due to unbounded cardinality.

You may temporarily raise log levels on relevant repository/executor loggers in an investigation environment. Never enable application-wide TRACE logging capturing all form payloads and cookies instead of selecting targeted signals.

## 11. Example Cause-Chain Classifier

The following utility helps categorize operational failures. It prioritizes recognizing specific snapshot errors nested inside general restoration failures and avoids infinite loops if a cause chain cycles.

```java
package example.checkout;

import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

import org.springframework.webflow.execution.repository.BadlyFormattedFlowExecutionKeyException;
import org.springframework.webflow.execution.repository.FlowExecutionRestorationFailureException;
import org.springframework.webflow.execution.repository.NoSuchFlowExecutionException;
import org.springframework.webflow.execution.repository.snapshot.SnapshotNotFoundException;
import org.springframework.webflow.execution.repository.snapshot.SnapshotUnmarshalException;

public final class FlowResumeFailures {

    public enum Kind {
        MALFORMED_KEY,
        EXECUTION_MISSING,
        SNAPSHOT_MISSING,
        RESTORE_FAILED,
        OTHER
    }

    private FlowResumeFailures() {
    }

    public static Kind classify(Throwable failure) {
        Set<Throwable> visited = Collections.newSetFromMap(
                new IdentityHashMap<Throwable, Boolean>());
        boolean restoreFailure = false;

        for (Throwable current = failure;
             current != null && visited.add(current);
             current = current.getCause()) {

            if (current instanceof BadlyFormattedFlowExecutionKeyException) {
                return Kind.MALFORMED_KEY;
            }
            if (current instanceof SnapshotNotFoundException) {
                return Kind.SNAPSHOT_MISSING;
            }
            if (current instanceof NoSuchFlowExecutionException) {
                return Kind.EXECUTION_MISSING;
            }
            if (current instanceof FlowExecutionRestorationFailureException
                    || current instanceof SnapshotUnmarshalException) {
                restoreFailure = true;
            }
        }

        return restoreFailure ? Kind.RESTORE_FAILED : Kind.OTHER;
    }
}
```

This utility cannot determine why an execution was removed, nor prove the session timed out. `EXECUTION_MISSING` still requires operational telemetry to tell normal completion, eviction, timeout, and lost state apart.

Nor does this replace logging the underlying cause of `RESTORE_FAILED`. If your application needs finer classification, add deserialization or store-error categories per real needs and test them against exceptions thrown by your exact SWF version.

## 12. Placing Recovery Handling at the Integration Boundary

When a failure happens before restoring the flow, internal flow actions, validators, and flow exception handlers have not executed. In a Servlet MVC application, an appropriate extension point is a flow handler paired with MVC/security error policies.

Example handler using the utility above:

```java
package example.checkout;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.webflow.core.FlowException;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public final class CheckoutFlowHandler extends AbstractFlowHandler {

    @Override
    public String getFlowId() {
        return "checkout";
    }

    @Override
    public String handleException(FlowException exception,
                                  HttpServletRequest request,
                                  HttpServletResponse response) {
        FlowResumeFailures.Kind kind = FlowResumeFailures.classify(exception);

        switch (kind) {
            case MALFORMED_KEY:
                return "contextRelative:/journey-invalid";
            case EXECUTION_MISSING:
            case SNAPSHOT_MISSING:
                return "contextRelative:/journey-unavailable";
            default:
                return null;
        }
    }
}
```

This example targets Jakarta Servlet; match your project's Servlet namespace to your Spring version. The handler must also be registered in flow handler mapping configuration, and the application must provide the target pages.

This example chooses redirects for user experience. It does not automatically set HTTP `400` on malformed keys. If your application requires specific status codes or Ajax/JSON payloads, implement and test that contract in the corresponding integration layer.

`RESTORE_FAILED` is left to the technical error path instead of disguising data-read errors as "session expired". Returning `null` delegates to the adapter's default handling; inspect your resolver setup to confirm the final response.

The [FlowHandlerAdapter API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html) notes that by default it attempts to start a new execution when encountering an unhandled `NoSuchFlowExecutionException`. Seeing the first screen again therefore does not prove the app recovered properly; it may simply have launched a brand-new execution.

The recovery page should clearly explain that the previous journey cannot continue and offer safe paths forward, such as restarting or viewing saved status. Never replay the old POST directly onto a fresh flow where it might re-trigger business side effects.

## 13. Fixes That Easily Create New Bugs

| Quick Fix | Problem | Proper Approach |
| --- | --- | --- |
| Incrementing the snapshot number in the key | May target nonexistent state or mismatch the form | Use the key issued by the active response |
| Swapping an old key for the session's newest key | One session can hold multiple executions | Track the page's own journey or prompt a restart |
| Catching every `FlowException` as "session expired" | Masks configuration, deserialization, or business bugs | Classify causes and preserve technical error paths |
| Raising repository limits indefinitely | Increases memory footprint without fixing stale request sources | Measure real needs and verify root cause first |
| Allowing stale forms to post into a newly launched flow | Events and fields may be invalid in the start state | Restart cleanly via an explicit input contract |
| Unconditionally retrying confirmation POSTs | Can duplicate orders or payments | Check business outcomes and enforce idempotency |
| Only disabling browser Back in UI | Old URLs/forms can still be submitted | Enforce runtime guards and provide clean recovery |
| Treating re-login as full flow restoration | Prior flow state may already be gone | Restore from persistent drafts if designed to support it |

A database-backed draft lets users continue their work inside **a new execution**. That is an intentional domain capability, not randomly reconstructing a lost snapshot from an execution key alone.

## 14. Reproducing Each Failure Category Under Control

### 14.1. Malformed Key

Launch the flow normally, capture a valid response, then replace the key value with a string guaranteed to be rejected by the active repository's parser.

Verify the request never invokes business actions and lands on the chosen malformed-key response. Then trace where bad keys originate if the issue occurs in normal navigation.

Do not merely instantiate an exception in a unit test and assume real HTTP parsing was verified. Classifier tests and HTTP integration tests verify different boundaries.

### 14.2. Missing Execution

Launch the flow, record the URL/key, finish the root flow, and resubmit the old key. With a repository that deletes executions upon completion, verify the recovery response and confirm no second business command executes.

Create separate cases for an invalidated session and an exceeded execution limit. All three may display the same user message, yet their root-cause evidence differs.

### 14.3. Missing Snapshot

Lower the snapshot limit in a test profile, generate enough real history points, and request an evicted older snapshot. While the execution remains alive, the latest URL must continue working as configured.

Create another case passing through a `history="invalidate"` transition and hitting a prior URL. Do not infer snapshot counts from click counts; inspect actual keys and repository behavior in your test fixture.

### 14.4. Unreadable Snapshot

Use a test fixture or fault injection in a test environment to trigger a controlled read/deserialization failure. Verify the application preserves technical failure signals and does not replay the last command.

Never corrupt live session data just to reproduce an exercise. The goal is isolating one hypothesis and proving system behavior.

## 15. Testing the Classifier and Recovery Path

JUnit Jupiter example for the classification utility, independent of `junit.framework.TestCase` flow test subclasses:

```java
package example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.webflow.execution.FlowExecutionKey;
import org.springframework.webflow.execution.repository.BadlyFormattedFlowExecutionKeyException;
import org.springframework.webflow.execution.repository.FlowExecutionRestorationFailureException;
import org.springframework.webflow.execution.repository.snapshot.SnapshotNotFoundException;
import org.springframework.webflow.execution.repository.support.CompositeFlowExecutionKey;

class FlowResumeFailuresTest {

    @Test
    void malformedKeyHasItsOwnCategory() {
        Throwable failure = new BadlyFormattedFlowExecutionKeyException(
                "invalid-fixture", "repository-specific-format");

        assertEquals(FlowResumeFailures.Kind.MALFORMED_KEY,
                FlowResumeFailures.classify(failure));
    }

    @Test
    void missingSnapshotInsideRestoreFailureIsRecognized() {
        FlowExecutionKey key = new CompositeFlowExecutionKey(
                Long.valueOf(7L), Integer.valueOf(3));
        Throwable failure = new FlowExecutionRestorationFailureException(
                key, new SnapshotNotFoundException(Integer.valueOf(3)));

        assertEquals(FlowResumeFailures.Kind.SNAPSHOT_MISSING,
                FlowResumeFailures.classify(failure));
    }

    @Test
    void unrelatedFailureIsNotReportedAsExpiredFlow() {
        Throwable failure = new IllegalStateException("fixture failure");

        assertEquals(FlowResumeFailures.Kind.OTHER,
                FlowResumeFailures.classify(failure));
    }
}
```

These tests prove only the classification logic against provided exception instances. They do not prove the real repository wraps exceptions identically or that the handler is registered properly.

An integration regression suite should additionally verify:

| Scenario | Core Assertion |
| --- | --- |
| Malformed key over HTTP | Policy-compliant response without invoking business actions |
| Key of finished execution | Clean recovery without producing a duplicate result |
| Same key from another session | Cannot access state created by the originating session |
| Evicted old snapshot | Missing history handled; active key still works while execution lives |
| Simulated deserialization error | Technical error signal preserved and not misclassified as timeout |
| User chooses to restart | Fresh launch with valid input, never replaying stale POST |
| Ajax receives flow access error | Frontend renders or navigates to the recovery experience cleanly |

Code in this article is for learning illustration and has not been run against your repository. When implementing, adapt dependencies, URL mappings, session mechanisms, and test runners to your application.

## 16. Synthesis Scenario

An application fails when a user opens several checkout journeys and then switches back to the first tab. The user remains logged in, and starting a new flow still works.

A sound diagnostic path:

1. Confirm the first tab's key parses cleanly; avoid blaming templates prematurely.
2. Compare session and serving node to rule out switching storage contexts.
3. Inspect the actual exception to see whether the execution itself is missing or only a snapshot.
4. If the execution is missing, check how many journeys were started against the session's execution limit.
5. If only the snapshot is missing, inspect history limits and traversed transitions.
6. Check whether the first tab already persisted side effects before letting the user restart.

If evidence shows the execution limit was exceeded, fixes may include tuning limits based on measured demand, preventing accidental duplicate launches, or improving messaging when old journeys are evicted. Increasing snapshot limits would not address that root cause.

If evidence after a deploy shifts to deserialization errors, pivot the investigation toward state compatibility and deployment strategy; do not cling to the initial hypothesis merely because the UI symptoms look similar.

## 17. Self-Check Questions

**Does a parseable key prove the execution exists?**

No. It only passes format validation; the execution and snapshot still must be found and restored in the current context.

**Does `NoSuchFlowExecutionException` always mean the session expired?**

No. The execution may have finished, been evicted by limits, or live in a different storage context than the one handling the request.

**Why can the current key work while Back fails?**

The old snapshot may have been evicted or history invalidated while the execution and current state remain valid.

**Why doesn't adding a global transition in XML handle every repository failure?**

Because the error can occur before the runtime restores the flow to run any transition or handler inside it.

**Can an execution key resume a saved order after the session is lost?**

A key cannot reconstruct lost runtime state. If the product needs continuation from a persistent draft, build a workflow that loads authorized domain data and launches a new execution.

## 18. References

- [FlowExecutionRepository](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html): contract for saving and restoring executions.
- [CompositeFlowExecutionKey](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/support/CompositeFlowExecutionKey.html): execution and snapshot components of composite keys.
- [DefaultFlowExecutionRepository](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html): default snapshot and execution lifecycle.
- [FlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): MVC integration boundary and default handling.
- [History](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/History.html): history policies on `view-state`.
- [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html): repository configuration and state retention limits.

`current` links reflect the latest published documentation. When applying them, verify APIs, exception hierarchies, and repository behavior against the exact Spring Web Flow version your application uses.
