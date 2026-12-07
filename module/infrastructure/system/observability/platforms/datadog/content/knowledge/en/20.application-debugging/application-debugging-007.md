# Controlling Local Variables, Sensitive Data, and Debugging Permissions

When investigating a hard-to-reproduce bug, knowing variable values at runtime helps pinpoint the failure condition. Yet local variables and function parameters can also hold data the application never intended to put into logs: credentials, customer profiles, request bodies, or huge objects.

This lesson belongs to the **Application Debugging** chapter of the Datadog module. The goal is to capture enough data to answer investigative questions, control data before shipping, restrict operational permissions, and verify debugging sessions end cleanly.

Examples use synthetic lab data. Role-splitting and budgeting schemes in this lesson are operational design patterns; product permissions and behavior must be verified against your actual SDK version, Datadog site, and configuration.

## 1. Distinguishing Three Capabilities Related to Application State

Current Datadog documentation distinguishes:

| Capability | Data / Purpose | Lifecycle to Note |
| --- | --- | --- |
| Live Debugger | Logpoints, logs, and variable snapshots for investigation | Debug Sessions/logpoints have expiration mechanisms |
| Dynamic Instrumentation | Added spans, span tags, and metrics | Instrumentation persists until disabled |
| Exception Replay | Context and local variables on eligible APM exceptions | Enablement and snapshots follow dedicated mechanics |

Live Debugger and Dynamic Instrumentation share underlying instrumentation technology but serve different purposes and lifecycles. [Source: Live Debugger vs. Dynamic Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/#live-debugger-vs-dynamic-instrumentation).

Exception Replay applies only to APM-based exceptions within supported scope; it does not automatically pull local variables from every error log or RUM error. [Source: Exception Replay](https://docs.datadoghq.com/error_tracking/backend/exception_replay/).

When inventorying state collection capabilities, check features already enabled by version/configuration. Do not assume that because no manual logpoint exists, the application has no path collecting variable snapshots.

## 2. Start With a Question, Not Full Capture

A concrete investigative question:

> Why did the inventory check return insufficient stock even though displayed inventory appeared positive?

Data potentially needed:

| Value | Does It Answer Directly? |
| --- | --- |
| `requestedCount` | Yes |
| `inventoryCount` | Yes |
| `allowed`/`reservationResult` | Yes |
| Relevant feature flag | Yes, if checking code branch |
| Entire `CustomerProfile` | Usually unnecessary |
| Request access token | Does not serve this question |
| Entire request body | No reason to capture in full |

Live Debugger lets you capture log messages, full execution context, or specific variables, along with capture conditions. Choosing specific fields makes the investigation cleaner. [Source: Live Debugger logpoints](https://docs.datadoghq.com/tracing/live_debugger/#creating-logpoints).

A sound design may need only two counts and a Boolean. There is no need to capture all function arguments and hope scrubbing catches sensitive parts.

If initial evidence falls short, add fields selectively with justification. Each capture expansion should update which question the added field answers.

## 3. Defining Sensitive Data Boundaries

"Sensitive data" goes beyond passwords.

| Category | Examples to Evaluate |
| --- | --- |
| Secrets | Access tokens, API keys, session cookies, private keys |
| Personal data | Email, phone number, address, customer identifiers |
| Business data | Private pricing, limits, contract terms |
| Transaction data | Order contents, payment details |
| Free-form content | Request bodies, messages, documents, or user-submitted text |
| Linkable context | User IDs or references traceable back to an individual |

Key principles:

- Numeric data can still be sensitive.
- Hashes or surrogate IDs do not automatically make data anonymous.
- Objects with few fields can still contain secrets.
- Short or truncated strings can still expose critical parts of sensitive values.
- Even a single sample still needs governance.

Thus, depth/size limits, rate limits, and redaction solve different problems. Never cite a small snapshot as proof its contents are safe to collect.

## 4. Map the Data Path and Place Controls at the Right Point

```text
Variables/arguments in application process
       |
       v
Select capture point + fields + condition
       |
       v
Identifier/type redaction inside infrastructure
       |
       v
Transmit via collection pipeline
       |
       v
Additional processing in Datadog, if configured
       |
       v
Snapshots/logs, indexes, and reading UIs
       |
       v
Exports / sharing / downstream integrations
```

Datadog distinguishes pre-upload identifier/type redaction from Sensitive Data Scanner processing after data reaches Datadog. Server-side scanners do not replace requirements to keep a value from leaving your infrastructure in the first place. [Source: Live Debugger Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/).

A policy like "never ship credentials out of the process/infrastructure" requires controls at capture and pre-upload. Masking only in the UI or post-upload scanner does not prove that requirement is satisfied.

Conversely, pre-upload controls do not replace read permissions, retention, and management of exported copies of remaining data.

## 5. Understanding Strict Mode and Targeted Mode

Live Debugger documentation currently describes two redaction modes:

| Mode | Documented Behavior |
| --- | --- |
| Strict Mode | Redacts values other than numbers and Booleans |
| Targeted Mode | Redacts known sensitive patterns and applies high-entropy secrets scanning |

Modes cannot be turned off completely; they can be switched with appropriate permissions. Actual status per `service`/`environment` must be read from live configuration. [Source: Mode-based redaction](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/#mode-based-redaction).

Do not treat Strict Mode as proof every remaining value is harmless: personal identifiers or sensitive business numbers can be numeric.

Equally, do not treat Targeted Mode as infallible for every custom application schema. Internal codes or free-form strings might not match known patterns.

Before selecting a mode for an investigation, note:

```text
Service / environment:
Current mode:
Question to answer:
Values genuinely needed:
Data classes that must stay masked:
Test evidence against application schema:
```

Do not weaken redaction just to "see more fully" when two numbers suffice to explain the bug.

## 6. Redaction by Identifier and Type

Datadog provides default redaction for sensitive identifiers and lets you add application-specific identifiers/types. These settings live in the **application** environment, not solely on `datadog-agent`. [Source: custom redaction configuration](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/#custom-identifier-redaction).

Illustrative expected settings for a lab service:

```yaml
DD_DYNAMIC_INSTRUMENTATION_REDACTED_IDENTIFIERS: "customerEmail,merchantReference,labSensitiveNote"
DD_DYNAMIC_INSTRUMENTATION_REDACTED_TYPES: "com.example.auth.Credentials,com.example.customer.CustomerProfile"
```

These are example config values, not a complete deployment manifest. Merge with existing custom rules instead of overwriting organizational policies.

Identifier rules must be tested wherever the application actually holds data: method arguments, local variables, object fields, and map/dictionary keys. Type rules work well when a class represents a protected data group.

Never rename a field to bypass an existing rule. If redaction makes debugging harder, first pick less sensitive derived metrics or design a test using synthetic data.

Options to exclude identifiers from default redaction expand what can be collected. Do not use them in this lab.

## 7. Selecting Variables at the Right Execution Point

Consider illustrative logic, where `Credentials` and `CustomerProfile` are application types:

```java
boolean canReserve(
        int requestedCount,
        int inventoryCount,
        Credentials credentials,
        CustomerProfile customerProfile) {

    boolean allowed =
            requestedCount > 0
            && requestedCount <= inventoryCount;

    if (!allowed) {
        throw new IllegalStateException("Insufficient inventory");
    }

    return allowed;
}
```

Recommended capture:

```text
requestedCount
inventoryCount
allowed
```

You do not need to capture `credentials` or `customerProfile` to inspect the inventory comparison.

Capture placement matters: `allowed` has no value before its declaration line. If a variable does not appear, distinguish among out of scope, not retained by compiler/runtime, redacted, capped by capture limits, or missing sample.

These states are not equivalent:

| State | Meaning to Verify |
| --- | --- |
| `null` | Actually observed value is `null` |
| `redacted` | Masked by protection rules |
| `not captured`/`unavailable` | No data recorded for the variable in that sample |
| `truncated` | Partial value due to capture/display limits |

Never guess values into missing gaps and use them to conclude a root cause.

## 8. Bounding Scope, Volume, and Capture Lifecycle

A lab session design might read:

```yaml
purpose: "Check inventory condition using lab data"
target:
  service: orders-api
  env: lab
  version: lab-debug-007
location: "after computing allowed in canReserve"
capture:
  variables:
    - requestedCount
    - inventoryCount
    - allowed
condition: "predefined lab cases only"
owner: "person running the test"
end_condition: "evidence gathered or session expired"
```

This is a decision template, not a Datadog API schema.

Capture conditions should rely on test-appropriate data. Never embed tokens or full user data inside message templates as a filter workaround.

Live Debugger has Debug Sessions/logpoints that auto-expire; Dynamic Instrumentation for spans/tags/metrics follows a different lifecycle. [Source: Debug Session lifecycle](https://docs.datadoghq.com/tracing/live_debugger/#creating-and-using-a-debug-session).

Beyond product mechanics, the team must know who owns the session, what is being investigated, and when to stop. Naming something `"temporary-debug"` does not create a timer or stop capture.

Rate limiting reduces volume and overhead, yet never makes a sensitive field appropriate to collect. Similarly, non-breaking logpoints still consume CPU or memory; measure impact when picking high-frequency locations.

## 9. Permissions Mapped to Actual Actions

Live Debugger permissions currently documented include:

| Permission | Role |
| --- | --- |
| `live_debugger_read` | View logpoints, sessions, and settings |
| `live_debugger_write` | Create/edit Debug Sessions and logpoints |
| `live_debugger_redaction_write` | Modify redaction settings/mode |

Dynamic Instrumentation has its own permission set, such as reading/writing configurations and variable capture permissions in the RBAC catalog. Do not assume permissions in one product cover all actions in another. [Source: Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/), [Live Debugger permissions](https://docs.datadoghq.com/tracing/live_debugger/#permissions).

A team-designed role model might look like:

| Business Role | Required Access | Not Granted by Default |
| --- | --- | --- |
| Result viewer | Read data within permitted scope | Creating sessions or altering redaction |
| Investigator | Create sessions within work scope | Administering all logs/indexes |
| Policy manager | Change redaction and manage permissions | Reading all data unrelated to duty |
| Log data manager | Index/retention/access per duty | Creating arbitrary logpoints |

This is an organizational model, not mandatory built-in Datadog role names.

Never grant full Admin just to un-grey a button in the UI. Identify the needed action and matching permission, then test with an account holding that exact role.

## 10. Configuration Permissions Differ From Data Read Permissions

Variable snapshots can appear in Debug Sessions and as indexed logs. Exception Replay snapshots are also shipped as logs linked to APM spans with source `dd_debugger`. [Source: Exception Replay snapshot logs](https://docs.datadoghq.com/error_tracking/backend/exception_replay/#create-a-logs-index-for-exception-replay-snapshots).

Therefore examine at least two scopes:

1. Who can decide to collect additional data from the application?
2. Who can read, query, or export already collected data?

Log RBAC can use Restriction Queries to restrict readable data by matching conditions. Roles and log asset permissions are managed separately. [Source: How to Set Up RBAC for Logs](https://docs.datadoghq.com/logs/guide/logs-rbac/).

A UI filter showing `service:orders-api env:lab` is a search query, not an access control boundary. Users can change the query if their permissions allow broader reads.

Check all data surfaces actually in use: Debug Sessions, Logs Explorer, issue details, APIs, IDE integrations, or exports. Never assume a Logs restriction applies identically across every other product view.

When a user holds multiple roles, evaluate that account's effective permissions. Testing with an Admin account does not prove standard investigator accounts are properly restricted.

## 11. Sensitive Data Scanner Is a Complementary Layer

Sensitive Data Scanner supports detecting, classifying, and taking action on sensitive data across supported sources. [Source: Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

For debugger logs, rules must match the exact data source. Yet placement still matters: Datadog-side scanners run post-upload, so they cannot substitute for pre-egress controls when policy requires them.

An evaluation checklist:

| Requirement | Layer to Verify |
| --- | --- |
| Do not capture credential objects | Capture design and type rules |
| Do not upload values of a sensitive identifier | SDK-side identifier/type redaction |
| Catch sensitive patterns outside known schemas | Redaction modes/scanners per support |
| Unauthorized people cannot read snapshots | RBAC and data access |
| Do not retain data longer than needed | Retention and copy governance |
| Know who altered policies | Audit and change evidence |

Never treat "looks redacted in the UI" as sole proof the raw value never left infrastructure. Verify enforcement mechanisms and test with lab data.

## 12. Testing Redaction With Synthetic Data

Prepare easily recognizable synthetic values:

| Lab Field | Illustrative Value | Test Objective |
| --- | --- | --- |
| `requestedCount` | `4` | Value needed for investigation |
| `inventoryCount` | `3` | Value needed for investigation |
| `allowed` | `false` | Known expected result |
| `labSensitiveNote` | `LAB_MARKER_007_NOT_FOR_UPLOAD` | Custom identifier rule |
| `customerEmail` | `LAB_EMAIL_MARKER_007` | Custom schema field that must stay masked |
| `Credentials` object | Synthetic data in lab type | Type-based redaction |

Markers are synthetic strings, never real credentials or customer data.

Test across every data container used by the application:

- Direct arguments.
- Local variables in scope.
- Object fields.
- Map/dictionary keys if the application uses them.
- Exception context or another logpoint in the test.

Values you want to keep must remain readable to explain `4 > 3`. Values to mask must never appear in raw form anywhere in observed output.

However, finding no marker in an event does not prove redaction passed if the event was never captured. Always include a positive control: the same run must capture expected counts/Booleans and the matching run identifier.

Never test by putting real secrets into a request just to see if the system scrubs them.

## 13. Retention, Session Expiration, and Copies

An expired Debug Session stops capturing per session lifecycle; already captured data remains governed by log index retention. These are two separate lifecycles. [Source: Live Debugger sessions and logs retention](https://docs.datadoghq.com/tracing/live_debugger/#creating-and-using-a-debug-session).

When wrapping up an investigation, verify:

- Sessions/logpoints meant to stop are inactive.
- No unintended long-lived instrumentations remain.
- Exception Replay enablement still matches chosen policy.
- Collected data sits in the expected index/retention tier.
- Exports, screenshots, or tickets holding data are handled within appropriate scope.

Stopping capture does not delete old data. Revoking logpoint creation permissions does not delete data that person previously exported.

If late events arrive, compare capture time against ingest time before concluding the session is still actively capturing. Distinguish buffering/lag from active configuration.

For investigative evidence, record only details needed to reproduce decisions and relevant IDs. Avoid pasting full snapshots across multiple places just to prove you looked at them.

## 14. Auditing Changes and Handling Unexpected Data

Datadog Audit Trail emits events for Live Debugger redaction setting changes. Example documented query:

```text
@evt.name:"Live Debugger" @action:(created OR modified OR deleted) @asset.type:redaction_settings
```

Use queries with appropriate time ranges and audit attributes to verify who changed what; coverage depends on Audit Trail and supported events. [Source: Audit Trail Events](https://docs.datadoghq.com/account_management/audit_trail/events/#live-debugger).

A useful operational log includes actor, `service`/`env`, session or instrumentation ID, purpose, start/stop times, altered rules, and test results.

If an unexpected marker or sensitive data is captured:

1. Stop the relevant collection path within your responsibility scope.
2. Identify source, index, timeframe, and existing share paths.
3. Restrict any further exporting or copying of that data.
4. Coordinate with data/access owners to handle stored records per organizational procedures.
5. Fix variable selection/rules and retest using synthetic data.

Do not just add a new rule and treat old data as resolved. Controlling future collection and handling already stored data are two distinct tasks.

## 15. Hands-On Exercise: Permissions and Data Must Be Verified Together

Run against a lab service you are authorized to modify, using synthetic data as in section 12.

### Step 1 — Record Baseline State

Note SDK/Agent versions, enabled features, redaction mode, custom rules, and data path. Record test roles: viewer, session creator, and redaction manager.

Never use real data to make up for an unprepared test environment.

### Step 2 — Design Minimal Capture

State the inventory question, pick the point after `allowed` is computed, and capture only the three needed variables. Document conditions, owner, and stop time.

When testing type/identifier rules, run a test with known lab data and a clear positive control.

### Step 3 — Verify Needed vs. Unwanted Values

Confirm new samples show the two counts and Boolean. For markers that must be masked, document results and expected mechanisms.

Distinguish "not collected," "redacted," and "no sample"; do not label everything "redaction pass."

### Step 4 — Test With Each Role

| Action | Viewer | Session Creator | Redaction Manager |
| --- | --- | --- | --- |
| Read lab results within scope | Per designed permissions | Per designed permissions | Per designed permissions |
| Create/edit logpoint | Not by default | Per duty | Do not assume |
| Change redaction mode | Not by default | Not by default | Per duty |
| Read out-of-scope data | No | No | Not granted solely by managing policy |

These are the lab model's expectations. Verify actual behavior and effective permissions, not just role names.

If your organization needs other combinations, update the expectation table before marking pass/fail.

### Step 5 — Confirm Wrap-Up

Stop the session, trigger one more lab case after config takes effect, and confirm no unintended new captures occur. Query older data to confirm retention behavior rather than expecting data to vanish because the session stopped.

### Step 6 — Record Concise Results

```text
Purpose:
Service/env/version:
Session or instrumentation:
Selected variables:
Data required to stay masked:
Redaction mode and rules:
Roles tested:
Positive control evidence:
Per-control test results:
Stop timestamp:
Verified retention/copies:
Remaining unverified items:
```

## 16. Common Pitfalls and Self-Assessment

| Mistake | Correction |
| --- | --- |
| Capturing whole objects so nothing is missed | Start from the question and a small variable set |
| Strict Mode means all remaining values are safe | Evaluate numbers, Booleans, and metadata in context |
| Server-side scanner removes need for pre-upload redaction | Distinguish where controls execute in the data path |
| Using UI filters as permission boundaries | Verify actual RBAC/data access |
| An Admin account seeing right data means permissions are tested | Test using accounts with target roles |
| Session expired means data was deleted | Check retention and copies |
| Missing marker means rule passed | Confirm event capture with a positive control |
| Missing variable means null | Check scope, capture limits, and redaction |
| Disabling Live Debugger stops all snapshots | Inventory Exception Replay and other mechanisms |
| Updating a rule fixes old stored data | Separate future collection controls from stored data handling |

Answer for yourself: for a specific bug, which values do you need, at which code location, which data must never leave, who may capture/read it, and what evidence confirms collection stopped?

You have met the objective when you can design a debugging session with enough data to conclude while verifying redaction, access control, and data lifecycle. These controls let you debug with live execution state without turning debugging into an unintended broad data-collection pipeline.