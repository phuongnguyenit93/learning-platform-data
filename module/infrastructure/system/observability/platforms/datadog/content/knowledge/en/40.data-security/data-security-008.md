# Protecting Secrets, Debug Snapshots, and Session Replay Data

## 1. Goal: Debug Errors Without Over-Collecting Data

A failing request can leave behind logs, spans, in-memory variable snapshots, and browser interaction recordings. Those signals help pinpoint errors and latency, yet they can also contain tokens, passwords, customer details, or business content unnecessary for investigation.

This lesson belongs to the Datadog module's **Data Security** chapter and focuses on three areas:

- **Secrets**: authentication information or values usable to access systems.
- **Debug snapshots**: variable state and execution context captured at runtime.
- **Session Replay**: data used to reconstruct UI interactions.

The goal is selecting the right observability data, placing protections in the right spots, verifying with mock data, and knowing how to respond when sensitive data has already entered telemetry.

After this lesson, you should be able to distinguish:

| Question | Significance |
| --- | --- |
| Is collecting the raw value necessary? | Decision made during instrumentation design |
| Where is the value processed? | Before upload vs. after reaching Datadog |
| Who can view or recover it? | Read permissions and unmask capabilities of each mechanism |
| Where is collected data stored? | Products, copies, and sharing paths |
| What to do when exposure is discovered? | Stop generation, revoke secrets, handle existing data |

System names, users, markers, and figures below are **simulated examples**. Features were checked against Datadog documentation as of 2026-11-29; verify actual SDKs, runtimes, sites, and configurations before applying.

## 2. Map Sensitive Data Before Enabling More Collection

A single value can appear in multiple places:

```mermaid
flowchart LR
    A["Request or user interaction"] --> B["Logs"]
    A --> C["APM traces"]
    A --> D["Debug snapshots"]
    A --> E["RUM events"]
    A --> F["Session Replay"]
    B --> G["Queries, dashboards, notifications, copies"]
    C --> G
    D --> G
    E --> G
    F --> G
```

This diagram illustrates paths to review. Not every application sends every signal type.

Data classification in the simulated application:

| Group | Examples | Handling Options to Consider |
| --- | --- | --- |
| Credentials | Access tokens, refresh tokens, private keys, passwords | Avoid collecting raw values; have revocation plan if exposed |
| Personal data | Email, phone number, address, user identifiers | Collect only necessary parts; protect by purpose |
| Business content | Customer notes, documents, balances | Determine observation need and permitted viewers |
| Technical context | Service, env, version, error code | Keep for debugging, yet check whether values are misused |
| Derived data | Hashes, truncated codes, classification groups | Assess linkability and remaining exposed information |

Not every string named "token" serves the same function. A RUM client token is designed to appear client-side and send data to a RUM application; it differs from server-side API read or management credentials. Usage still must be governed to avoid credential mix-ups. [RUM client token](https://docs.datadoghq.com/data_security/real_user_monitoring/#client-token)

In your data ledger, record **origin**, **telemetry source**, **processing location**, **permitted viewers**, and **accountable owner**. A policy protecting only logs does not prove snapshots or replays holding the same value are protected.

## 3. Reduce Data Right at Logging and Instrumentation Design

Before adding filters, check whether sensitive values can be omitted from diagnostic data altogether. When investigating an authentication error, you usually need which step failed, credential kind, error code, and timing; you rarely need the whole credential.

Poorly designed log example:

```text
Login failed: request=<entire request>, credentials=<entire object>
```

Self-authored structure example for mock app:

```json
{
  "event": "auth.validation_failed",
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "reason_code": "TOKEN_EXPIRED",
  "credential_kind": "access_token",
  "trace_reference": "TRACE-LAB-001",
  "duration_ms": 12
}
```

This sample contains no raw credentials. `trace_reference` is an illustrative name, not an instruction to replace standard Datadog correlation fields.

A practical design principle is constructing diagnostic objects from explicitly selected fields:

```text
diagnostic = {
  operation,
  reason_code,
  attempt_number,
  dependency_name,
  elapsed_ms
}

Do not put entire requests, sessions, accounts, or secret containers
into diagnostics just for convenience during errors.
```

Field selection clarifies data before transmission. Pattern filters may still be needed for unexpected paths, yet should not justify continuing to emit whole objects containing secrets.

Also inspect exception messages, URLs, query strings, headers, action names, and custom attributes. A value omitted from a body can still appear in an error message or URL path.

## 4. Distinguish Protection Points Along the Data Path

| Protection Point | Purpose | Limitations to Remember |
| --- | --- | --- |
| Application or SDK | Avoid creating telemetry with excess data; scrub pre-send where supported | Must inspect every instrumentation path |
| Pipeline in your environment | Process before forwarding to external destinations | Filters and processor ordering must be right |
| Datadog ingestion | Detect or process rule matches | Data already reached backend |
| Read permissions | Limit who views collected data | Does not erase already-ingested values |
| Retention and deletion | Manage existing data by lifecycle | Does not substitute for revoking exposed credentials |

Cloud Sensitive Data Scanner processes data after it leaves your environment. Scanner mechanisms in Observability Pipelines can process logs inside your environment before forwarding. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/)

In pipelines, only events matching a processor's filter are scanned; non-matching events continue to subsequent steps. Therefore, verify filter scope rather than merely checking whether a rule exists. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/)

In Session Replay, masked data is not collected in raw form for upload, and masking cannot be reversed. That differs from Sensitive Data Scanner's Mask action, which supports unmasking via corresponding permissions. [Replay privacy](https://docs.datadoghq.com/session_replay/privacy_options/)

Do not use the word "masked" alone in records. State exact mechanism name, processing location, and whether values are recoverable. Two screens displaying mask characters can represent two very different levels of protection.

## 5. What Debug Snapshots Contain That Matters

Live Debugger captures execution context, variable values, and arguments at logpoints without stopping the application. Logpoints expire when a Debug Session ends; Dynamic Instrumentation also produces spans, tags, and metrics that persist until disabled. Both products share instrumentation technology yet have different lifecycles. [Live Debugger](https://docs.datadoghq.com/tracing/live_debugger/)

Available permissions include `live_debugger_read`, `live_debugger_write`, and `live_debugger_redaction_write`; the last modifies redaction mode. Runtimes, SDKs, Agents, and sites must meet support requirements. [Live Debugger permissions](https://docs.datadoghq.com/tracing/live_debugger/#permissions)

A captured object can hold far more than the value you care about:

```text
CheckoutContext
  ├─ operation
  ├─ retryCount
  ├─ customerProfile
  ├─ authorization
  ├─ paymentSession
  └─ privateMemo
```

If the question is only "did retryCount increment wrongly?", capturing the entire CheckoutContext expands the data surface needing protection. Start with smaller fields or conditions depending on current SDK and logpoint capabilities.

Expiring a logpoint means stopping that collection mechanism per its lifecycle. It does not prove previously uploaded snapshots or logs were deleted. Practice records should separate stopping collection from managing existing data.

Before creating a Debug Session, record:

| Item | Simulated Example |
| --- | --- |
| Question | Why did retries increment from 1 to 4? |
| Scope | Checkout in env lab, version lab-v1 |
| Needed data | Retry count, branch, reason code |
| Data to avoid | Credentials, full profiles, memos |
| Duration | Sufficient for defined test case |
| Monitorer | Application owner during practice session |
| Stop criteria | Question answered or direction needs changing |

## 6. Redaction by Identifier and Type

Live Debugger has identifier-based and type-based rules processed in infrastructure prior to upload; cloud Sensitive Data Scanner processes post-upload. The SDK includes a default sensitive identifier list and accepts extra configuration in the **application environment**, not solely at the Agent. [Live Debugger Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/)

Illustrative configuration examples per documentation; check support for the SDK in use:

```text
DD_DYNAMIC_INSTRUMENTATION_REDACTED_IDENTIFIERS=customerEmail,resetCode,privateMemo
DD_DYNAMIC_INSTRUMENTATION_REDACTED_TYPES=com.example.auth.SecretBundle
```

Type redaction can block uploading contents of chosen types and prevent placing probes inside redacted classes. Options excluding identifiers from default lists must be evaluated carefully because they can re-expose previously protected values. [Identifier and type rules](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/)

Names in examples are arbitrary. Configurations take effect only when matching actual structures and runtimes.

Self-authored test suite:

| Mock Value Location | What to Confirm |
| --- | --- |
| Parameter named `resetCode` | Is it scrubbed by identifier? |
| Local variable with same name | Does mechanism apply here? |
| Field `privateMemo` inside object | Is it exposed through other object displays? |
| Object of type `SecretBundle` | Does type match name and get processed? |
| Secret string under neutral name `payload` | Is identifier rule enough, or reduce capture / add another layer? |

Do not rename variables to evade redaction just to make debugging easier. If redaction removes needed context, look for substitute signals such as reason codes, value types, processing statuses, or attempt counts.

A neutrally named variable can still hold a secret; a numeric value can still be a sensitive code. Failing to match common names does not make data safe to collect.

## 7. Strict Mode and Targeted Mode Do Not Replace Data Classification

Live Debugger currently provides Strict Mode, which displays only numbers and Booleans, and Targeted Mode, which handles sensitive patterns along with high-entropy secret detection. Modes cannot be turned off completely; switching modes requires dedicated permissions. [Mode-based redaction](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/#mode-based-redaction)

Choose modes based on investigation questions and environment data requirements, then verify with samples. Do not lower protection levels just because one value in a snapshot got masked.

| Simulated Investigation Question | Potentially Sufficient Data |
| --- | --- |
| Did execution enter the retry branch? | Boolean or non-sensitive branch label |
| Did retries exceed the limit? | Attempt count and threshold |
| Did the credential expire? | Validation outcome and reason code |
| Was the object created? | Existence status or object type |
| Which dependency failed? | Permitted dependency name |

Strict Mode retaining numbers and Booleans does not mean every numeric value is harmless. Account identifiers, balances, or recovery codes can be numeric. For such data, still reduce capture and verify appropriate rules.

Targeted Mode does not guarantee every secret in every format is detected. Test suites should include mock values with unfamiliar field names, nested inside objects, and inside messages. Unhandled cases must be documented as explicit gaps.

## 8. Design a Scoped Debug Session with a Stopping Point

A debug session needs a question, a scope, and a completion condition. Leaving broad variable capture enabled long term makes it hard to know which data is genuinely needed for debugging.

Self-authored plan example:

```text
Question: Why does checkout retry a fourth time?
Environment: lab
Service: checkout-api
Version: lab-v1
Observation point: Retry decision branch
Needed values: attempt, maxAttempts, reasonCode
Values to avoid: full request, auth context, customer profile
Condition: Only test cases carrying marker LAB-RETRY-CASE
Monitorer: Practice session owner
Stopping point: Enough examples to determine branch condition
```

Do not use a condition containing real secrets inside logpoint configuration. Conditions are also content requiring governance and can appear in config history.

Suggested practice sequence:

1. Check runtime, SDK, mode, and active rules.
2. Create mock data for the error case.
3. Start with minimal data sufficient to answer the question.
4. Watch both needed details and signs of over-collection.
5. Stop if out-of-scope data or unwanted side effects appear.
6. End collection once the question is answered.
7. Record generated data, storage locations, and follow-up items.

Session closure ledger:

| Item | What to Record |
| --- | --- |
| What was learned | Which branch caused unexpected retries |
| Evidence | Permitted links and minimal description |
| Data scope | Types of snapshots or logs created |
| Redaction | Mechanism and mock-marker check results |
| Logpoint status | Confirmed stopped or expired |
| Existing data | Retention, permissions, and further handling needed |
| Accountable party | Session closer and data owner |

Do not paste full snapshots into public channels to prove a bug was found. You can write "attempt exceeded maxAttempts in branch X" and link to the appropriately permissioned source.

## 9. Exception Replay Must Also Sit in the Collection Map

Exception Replay captures stack traces, context, and variable values around exceptions and attaches them to Error Tracking. Current documentation describes support by runtime and SDK, with some cases enabled by default when eligible. The product applies to APM exceptions, not all log or RUM errors. [Exception Replay in Error Tracking](https://docs.datadoghq.com/error_tracking/backend/exception_replay/)

This means data maps must account for automatic collection around exceptions, not only user-created logpoints.

Simulated scenario:

```text
Method validatePayment receives:
- request metadata
- retry state
- secret container
- customer note

Exception occurs in validatePayment.
Protection questions:
- Which variables may be snapshotted?
- Do identifier/type rules match secret container?
- Does the exception message itself contain raw values?
- Who has permission to open issue diagnostic data?
```

Exception Replay documentation ties scrubbing mechanisms to the corresponding instrumentation technology. Cross-check settings against your exact SDK rather than copying configs from another language. [Sensitive data in Exception Replay](https://docs.datadoghq.com/error_tracking/backend/exception_replay/)

In practice sessions, trigger exceptions using mock objects. Do not use production credentials to test redaction. If no snapshot appears, check enablement, eligibility conditions, timing, and retained data before assuming redaction worked.

Not seeing a marker in a snapshot does not prove the marker was scrubbed if no snapshot was ever generated. Include a non-sensitive diagnostic field to confirm the exact test case was observed.

## 10. Browser Session Replay: Defaults and Small Exceptions

With the Browser SDK, `defaultPrivacyLevel` supports levels such as `mask`, `mask-user-input`, and `allow`; current documentation notes `mask` as default. Masking inputs alone does not mask rendered text elsewhere. Privacy can be set per HTML element via attributes or classes. [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/)

Example config snippet to merge into an existing RUM Browser setup:

```javascript
const replayPrivacyOptions = {
  defaultPrivacyLevel: 'mask',
  enablePrivacyForActionName: true
};
```

This sample focuses on privacy, not a complete SDK setup. Cross-check application versions and integration methods.

Mock HTML example:

```html
<section data-dd-privacy="hidden">
  <p>Mock customer profile</p>
  <p>LAB-PRIVATE-NOTE-001</p>
</section>

<button data-dd-privacy="allow"
        data-dd-action-name="Submit checkout">
  Confirm
</button>
```

In this example, the profile section should be hidden; the allowed piece is chosen static content. Do not attach `allow` onto a large container holding dynamic content without testing.

`hidden` replaces the element with a masked placeholder region; `enablePrivacyForActionName` applies `mask` by default to protect action names, interacting with overrides. [Element and action privacy](https://docs.datadoghq.com/session_replay/privacy_options/)

Sensitive values often live outside inputs:

| UI Location | Required Test Case |
| --- | --- |
| Input field | Enter marker and submit form |
| Post-submit text | Marker appears in result or error message |
| Modal | Open profile details after page is active |
| Tooltip or menu | Content appearing only after interaction |
| Lazy-loaded content | Data added to DOM after session starts |
| Image or canvas | Inspect actual content types app uses |
| Button with dynamic text | Check if action name accidentally includes user data |

Do not apply Browser configs verbatim to Mobile or Electron. Each SDK has distinct APIs and limits; read documentation for the exact platform in use.

## 11. RUM Metadata Must Be Checked Separately from Replay

A masked region in replay can still accompany RUM events containing URLs, action names, errors, or custom context needing separate review. Place tests on each source rather than letting one replay screenshot stand in for all telemetry.

Browser RUM provides `beforeSend` to inspect, modify supported attributes, or drop certain events before transmission. Cross-check editable field lists and SDK rules. [Enrich and control Browser RUM data](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/)

Self-authored control plan:

```text
URL:
- Avoid placing credentials in URLs by design.
- Inspect view URLs, resource URLs, and referrers against real data.

Action:
- Use stable names describing the interaction.
- Avoid using emails or user-entered values as action names.

Error:
- Avoid concatenating secrets or full responses into error messages.

Context:
- Pick fields needed for investigation.
- Do not attach whole user profiles or session objects to context.
```

Suitable action names for the exercise: `Submit checkout`, `Open payment form`, `Retry request`. A name like `Submit order for <email>` creates another place holding user info rarely needed for counting actions.

`beforeSend` in the documentation above processes RUM events. Do not treat modifying that callback as standalone proof DOM content recorded in Session Replay is protected; replay must be verified via its own privacy mechanism.

Verification suites should inspect all of these:

- The test case's replay.
- Related RUM views, actions, errors, and resources when present.
- Linked logs or spans if emitted by the app.
- Custom attributes added by the team.

RUM includes collection options and separate viewing permissions; adding names or emails to user context is an application choice, not a requirement for observing sessions. [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/)

## 12. Sensitive Data Scanner: Choose the Right Scope and Action

Sensitive Data Scanner can detect and process data per rules; cloud scanner supports different data parts by product. Logs cover messages and attributes, whereas APM/RUM cover span or event attribute values. Do not assume a Logs rule scans all payloads across every product. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/)

Actions to distinguish:

| Action | Design Meaning to Understand |
| --- | --- |
| Redact | Replace whole match with chosen string |
| Partially redact | Mask only part of the value |
| Hash | Replace with non-reversible derived identifier per documented mechanism |
| Mask | Viewable via corresponding unmask permission |

Users with `data_scanner_unmask` can view Masked values. Datadog does not recommend Mask for credentials without a plan to handle and rotate exposed credentials. Sampling for scanning disables obfuscation actions; to process matches, configure appropriate scan scope. [Set Up Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/)

A setup must answer:

```text
Which data sources are scanned?
Does the group filter match events needing protection?
Which pattern does the rule recognize?
Which fields does the rule apply to?
What action occurs on match?
Where does non-matching or unscanned data go?
Who can edit rules or unmask?
Which mock markers prove each case?
```

Do not use "detected" interchangeably with "processed." A detection-only or sampled rule can alert without altering raw values.

Hashing must also be evaluated by goal. Even without reversing raw values through the mechanism, a stable code may allow correlating multiple events. Record it as derived data requiring governance rather than assuming all hashes are anonymous.

Regexes for mock markers test pipelines, yet do not prove rules cover every real secret. Real rules need suites covering representative cases, malformed cases, nested fields, and similar-looking non-sensitive strings.

## 13. Read Permissions, Config Permissions, and Data Lifecycle

Separate people needing diagnostic read access from people able to enable collection or relax redaction. RUM has separate replay viewing permissions; Live Debugger has write permissions and redaction-mode change permissions; Sensitive Data Scanner has rule management and unmask permissions. Cross-check the current permissions catalog when assigning roles. [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/)

Simulated need matrix:

| Job Role | Need | What Needs Separate Consideration |
| --- | --- | --- |
| Checkout on-call | View assigned error data | Are raw snapshots, replay, or unmask truly needed? |
| Application owner | Manage app instrumentation | Do config changes increase collected data? |
| Platform owner | Manage pipelines and permissions | Blast radius across multiple services |
| Data incident team | Assess scope and remediate | Access needs time limits and evidence |
| General dashboard viewer | High-level ops info | Are detailed logs/snapshots needed? |

Inspect dashboards, notebooks, notifications, exports, and screenshots too. Copying a snapshot into a broadly readable document creates an access path outside initial settings.

Retention determines how long data persists; permissions determine who sees it during that period. When lowering retention or permissions, do not assume all copies were handled.

For practice sessions, record where mock data was generated, how long to keep it, and who closes the session. For real systems, check product-level retention alongside organizational requirements; do not apply one default period to all data types.

## 14. Mock-Marker Test Suite

Use markers strictly for testing, carrying zero access to any system. The goal is tracing data paths, not testing with production secrets.

Self-authored dataset:

```text
Mock secret:      LAB_SECRET_Q7W8E9R0
Mock email:       replay-lab@example.invalid
Mock note:        LAB_PRIVATE_NOTE_001
Mock identifier:  70000042
Technical fields: attempt=4, maxAttempts=3
```

A regex strictly for testing the marker processing path might be:

```text
LAB_SECRET_[A-Z0-9]{8}
```

This rule is not a general secret detector. Matching markers only proves the data path and chosen action in the test case.

Verification matrix:

| Case | Where Marker Is Placed | What to Observe |
| --- | --- | --- |
| D1 | Variable named `resetCode` | Does identifier redaction handle it? |
| D2 | Field inside `SecretBundle` | Does type redaction match? |
| D3 | Variable named `payload` | Detect gaps in name-based rules |
| D4 | Mock exception message | Does message create another data leak path? |
| R1 | Form input | Does replay protect properly? |
| R2 | Post-submit error text | Is re-rendered content still exposed? |
| R3 | Lazy-loaded modal | Does privacy still apply after DOM mutation? |
| R4 | Mock URL or action name | Is RUM metadata handled separately? |
| L1 | Log message | Does scanner scan exact source and field? |
| L2 | Nested attribute | Do rules cover nested fields? |
| N1 | Mock numeric value | Are we assuming all numbers are safe? |
| A1 | Restricted account | Can non-tasked users see data? |

Include a non-sensitive technical field to confirm the event was collected. If neither marker nor technical field appears, the test case may not have been recorded, missed the query, or failed ingestion.

Record expected before actual:

```text
Case: R2
Marker: LAB_PRIVATE_NOTE_001
Location: Error text after submit
Expected replay: Original content does not appear.
Expected RUM metadata: Contains no marker in action/error/context.
Actual: Not tested in example.
Evidence: Fill only after actual observation.
```

Also test legitimate lookalike data to catch overly broad masking. For instance, reason codes or dependency names needed for debugging must remain usable after adding rules.

## 15. Simulated Scenario: Replay Masked Yet Data Leaks via Another Source

Suppose the checkout team tests a session recovery screen. Simulated observations built for this lesson:

| Evidence | Simulated Observation |
| --- | --- |
| E01 | Replay masked the region containing `LAB_PRIVATE_NOTE_001` |
| E02 | RUM error context still contained `LAB_PRIVATE_NOTE_001` |
| E03 | Debug snapshot had a `payload` field containing the mock secret |
| E04 | Variable `resetCode` was scrubbed |
| E05 | A log showed Mask markers; an account with unmask permission viewed it back |
| E06 | Fields `attempt` and `reasonCode` remained sufficient to reproduce retry error |

Assessment:

**E01 only confirms part of replay.** It does not prove RUM error context was handled. E02 requires fixing the context-generating source or using an appropriate event control mechanism.

**E04 does not represent all variable names.** E03 shows the mock secret survived in a neutrally named field. Reduce capture, review data-holding types, and check value-detection layers rather than just adding one familiar name.

**E05 shows the difference between masking and removing raw values.** For real collected credentials, a normal reader not seeing them does not resolve credential lifecycle.

**E06 is the criterion for preserving debugging value.** You can eliminate sensitive content while keeping `attempt`, `maxAttempts`, and `reasonCode` to explain errors.

Self-authored remediation plan:

```text
1. Remove private note from error context.
2. Do not capture entire payload when only retry state is needed.
3. Verify identifier and type rules via D1–D3.
4. Re-evaluate scanner action for credential category.
5. Keep replay privacy and also test modals and post-submit text.
6. Re-run error case with mock data.
7. Document data collected prior to changes and separate handling needs.
```

Do not conclude "fixed" just because E01 looks right. Each source has its own actual outcome and verification evidence.

## 16. When Secrets or Sensitive Data Enter Telemetry

Separate three tasks: stop new generation, address secret usability, and handle existing data.

| Goal | Tasks to Define |
| --- | --- |
| Stop generation | Halt improper capture paths, fix logs or privacy, confirm with samples |
| End secret usability | Revoke or rotate credentials at issuing system |
| Limit exposure | Inspect read, unmask, and sharing permissions |
| Determine scope | Sources, fields, time windows, copies |
| Handle existing data | Per product deletion mechanisms and requirements |
| Confirm completion | Check old credentials, new data, and remaining scope |

For exposed Datadog API/application keys, documentation guides revoking, creating new keys, updating consumers, and reviewing related activity; sequence must consider impact if consumers are unclear. Deleting a public file does not prove the secret was not copied. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/#what-to-do-if-an-api-or-application-key-was-exposed)

For secrets issued by other systems, revoke at those systems per owner procedures. Masking logs or restricting viewers does not invalidate the raw credential.

Datadog provides log deletion mechanisms with appropriate permissions; other product data requires checking procedures and contacting Support per documentation. Deleting a record does not automatically delete derived data, such as log-generated metrics; late-arriving data also needs consideration. [Delete Data](https://docs.datadoghq.com/account_management/delete_data/)

Before requesting deletion, assemble a precise scope:

```text
Product:
Organization/site:
Service/env:
From–to and timezone:
Query or data identifiers:
Sensitive value type:
Is source still emitting?:
Known copies or derived data:
Accountable party:
Post-handling verification method:
```

Do not send raw intact secrets inside remediation tickets just to search for them. Use credential IDs, non-sensitive traces, field types, and time ranges per organizational standards.

For replay data, verify product procedures before promising an app or session can be deleted on demand. Deletion capability and blast radius must be confirmed, not inferred from Logs mechanisms.

In real incidents, preserve minimal evidence needed for investigation per organizational procedure. Avoid creating additional broadly accessible copies of the very data needing cleanup.

## 17. Govern Privacy and Collection Changes

Changing from `mask` to `allow`, enabling Capture Variables, or adding context to RUM can increase collected data. Treat such changes as instrumentation changes carrying data and cost impact.

Self-authored request template:

| Field | Content to Record |
| --- | --- |
| Question to answer | What is missing in investigation |
| Scope | Service/application, env, version, route, or screen |
| Additional data | Specific fields rather than "entire context" |
| Sensitivity level | Secret, personal info, business, or technical |
| Protection layer | Scrubbing location, mode, privacy, and permissions |
| Expiration | When to stop or re-evaluate |
| Accountable party | Application owner and relevant data owner |
| Verification | Mock markers and criteria that debugging value remains usable |
| Rollback | How to stop collection or revert prior configuration |

An exception allowing static content viewing must stay tightly scoped. When a component is reused to render dynamic content, re-check its privacy.

When upgrading SDKs or switching runtimes, re-run relevant protection test suites. Verification value lies in observed behavior on deployed versions, not unchanged config in source code.

Cost factors to weigh alongside collection purpose:

- How many requests or sessions fall in scope.
- Whether snapshots or logs generate more data than expected.
- Whether scanner scans the right sources and chosen coverage.
- Whether retention matches required investigation windows.
- Whether error codes, counts, or spans can replace large payloads.

Lowering sampling is not a protection mechanism for raw values. If collected portions still carry secrets, secrets can still be exposed in selected samples.

## 18. Practice Exercises

### Exercise A: Pick Sufficient Data to Debug

A snapshot holds a request object, profile, token, `attempt`, and `maxAttempts`. The question is why requests retry beyond the allowed limit.

Propose a smaller field set, capture condition, and completion criteria. Explain what evidence suffices to check the branch condition without using real tokens.

### Exercise B: Distinguish Masking Mechanisms

Fill in processing location, raw-value viewability, and limitations for:

| Mechanism | What Must Be Explained |
| --- | --- |
| Identifier redaction | Processed pre-upload? Depends on field names? |
| Type redaction | Which types match and impact on instrumentation |
| Cloud scanner Mask | Who can unmask and is credential still valid? |
| Scanner Redact | Which parts match rules and which sources are scanned |
| Session Replay mask | Is raw data of masked regions sent? |
| Data read RBAC | Does restricting viewers replace scrubbing? |

### Exercise C: Test Replay and RUM on the Same Case

Create a mock page with inputs, error messages, a modal, and dynamic button text. Use markers with no authentication capability. Write expected outcomes for replay, action name, and error context. Keep actual as "not tested" until actually executed in an authorized environment.

### Exercise D: Spot Flawed Reasoning

| Claim | What Needs Correction |
| --- | --- |
| "Replay is masked so all RUM events are clean" | Check metadata and context separately |
| "Password variable is masked so payload has no secrets" | Check structures and values in other fields |
| "Strict Mode leaves only numbers so no sensitive data remains" | Classify numeric identifiers and business data too |
| "Logpoint expired so old snapshots were deleted" | Separate stopping collection from uploaded data lifecycle |
| "Scanner detected it so it is redacted" | Check action and processing scope |
| "Secret is masked so no rotation needed" | Raw credential usability must be handled separately |
| "No marker visible means redaction worked" | Confirm test case was actually collected |
| "Scanning less protects values" | Sampling does not replace processing chosen data |

Acceptable output includes a data source map, a scoped debug session, sample privacy config, a marker matrix, and an existing-data handling plan.

## 19. Handover Record Upon Completion

A short record should let the next responder know what was protected and what remains unconfirmed.

```text
GOAL
Error/latency question to investigate

SCOPE
Service/application, env, version, time range

COLLECTION SOURCES
Logs, APM, snapshots, RUM metadata, Session Replay

SELECTED DATA
Technical fields needed for investigation

MEASURES
Identifier/type rules, mode, replay privacy, scanner, permissions

VERIFICATION
Mock markers, expected, actual, evidence
Technical fields confirming exact test case was observed

LIFECYCLE
Has logpoint stopped?
Where does old data remain?
What retention/deletion is needed?
Do real credentials need revocation?

REMAINING
Gaps, handlers, and update milestones
```

Keep "configuration saved," "expected behavior observed," and "old data handled" separate. Those three statuses may finish at different times.

A handover need not include secrets or intact snapshots. Explaining which data was checked, which sources retain limits, and who owns next steps suffices.

## 20. Reference Documentation

Official sources to verify features by SDK, runtime, and product:

- [Live Debugger](https://docs.datadoghq.com/tracing/live_debugger/): logpoints, permissions, and Debug Session lifecycle.
- [Live Debugger Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/): modes, identifier, and type redaction.
- [Exception Replay](https://docs.datadoghq.com/error_tracking/backend/exception_replay/): snapshots around exceptions.
- [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/): privacy by platform and per element.
- [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/): RUM data and collection choices.
- [beforeSend in Browser RUM](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/): controlling RUM events.
- [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/): scanned sources and processing actions.
- [Set Up Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/): scopes, permissions, and limits.
- [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/): processing logs in pipelines.
- [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/): handling exposed Datadog credentials.
- [Delete Data](https://docs.datadoghq.com/account_management/delete_data/): scope and procedure for handling ingested data.

Save collection purpose, data sources, protection points, verification results, and handling lifecycle. Collect only what is needed to answer operational questions, then confirm every data path via observed behavior.
