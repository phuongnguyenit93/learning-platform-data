# Collecting Screenshots, Videos, Logs, and Failure Timestamps

During manual testing, a description like "screen errored" or "payment failed" is usually insufficient for the development team to reproduce and identify the root cause. Evidence must show **what happened, where it happened, when it happened, under what conditions, and how the actual result differed from the expected result**. Screenshots, videos, logs, and timestamps complement each other: screenshots capture state at a point in time, videos show the sequence of actions, logs record technical events, and timestamps stitch evidence sources into a unified timeline.

Evidence collection is part of test execution and defect management. Testers must prepare capture methods before running, take screenshots or record at the right moments, save relevant logs, record timestamps with timezones, and link all artifacts to the test case, run, and defect. Evidence must be clear enough for others to understand and re-verify, while being handled according to data protection and environment security policies.

## 1. Objectives and Principles of Evidence Collection

Test evidence is recorded information supporting conclusions about execution results. Evidence can come from the UI, browser, device, application, service, database, CI runner, or observability systems.

A useful evidence package must satisfy these principles:

- **Relevant:** directly supports the bug description or verification of the expected result.
- **Contextualized:** reflects the version, environment, data, and conditions of the failing run.
- **Timestamped:** captures when actions occurred and when the bug appeared, with a clear timezone or time convention.
- **Correlatable:** links screenshots, videos, logs, and test cases via run ID, test ID, correlation ID, or timestamp.
- **Intact:** preserves original artifacts, avoiding edits that alter the meaning of evidence; any redacted copies must be clearly identified as processed versions.
- **Accessible:** stored where the team has view permissions, with easy-to-find filenames and paths.
- **Secure:** does not expose passwords, tokens, personal data, or unnecessary sensitive information.

You do not need to collect everything on every run. Choose evidence types according to the nature of the bug. A UI alignment bug may need a screenshot; a bug appearing only after multiple steps needs a video; an API or background-processing bug needs logs and a correlation ID; a timing-dependent bug needs accurate timestamps alongside relevant logs.

## 2. Preparing Before Test Execution

If you wait until a bug appears to figure out how to start recording or fetch logs, you may miss the critical moment. Before running, determine how evidence will be collected and verify the tools work.

Information to prepare includes:

1. **Run identifiers:** run ID, test case ID, test run or session ID, defect ID if already created.
2. **Product version:** build number, commit, release, or app version on the device.
3. **Environment:** local, integration, staging, or production; applicable URL/endpoint, region, tenant, and relevant configuration.
4. **Device and client:** operating system, device model if needed, browser and version, resolution, app and version.
5. **Test data:** account or test data ID, initial state, order ID, transaction ID, or correlation ID.
6. **Collection tools:** screenshot/screen recording features, console logs, network logs, device logs, application logs, and artifact storage location.
7. **System clock:** timezone, time synchronization status, and timestamp format used in reports.

Before starting, take a sample screenshot or generate a sample log to confirm files can be saved and opened. If recording video, check available disk space, whether audio is necessary, and whether the recording captures the entire intended window or device.

### Sample Run Information

| Field | Illustrative Example |
| --- | --- |
| Test ID | `PAY-UI-014` |
| Run ID | `STG-2026-12-11-042` |
| Build | `web-2.18.0+8421` |
| Environment | `staging` |
| Browser/device | `Chrome 131 / Windows 11` |
| Test data | `order-test-7f3a` |
| Expected result | Order displays `PAID` status after successful callback |
| Actual result | UI still displays `PENDING` after reload |
| Occurrence time | `2026-12-11T03:14:22.450Z` |

The values above are examples only. Real reports must use data and identifiers generated during the actual run.

## 3. Taking Screenshots with Diagnostic Value

Screenshots preserve UI state at a single point in time. They are especially useful for display glitches, wrong text, button states, validation messages, layouts, on-screen data, or bugs occurring only at a specific window size.

### Capturing at the Right Moment

When spotting a bug, hold the state long enough to capture it before refreshing, navigating away, or attempting a workaround. If the bug appears after a sequence of steps, capture the final state and, when needed, capture the state immediately prior to the triggering action.

A good screenshot should show:

- The faulty UI area and surrounding context needed to identify the screen.
- The incorrect actual content or state.
- Error messages, error codes, or loading states if present.
- Page URL or screen name when needed to locate the bug.
- Window or device dimensions if the bug involves responsive layout.
- Timestamp or link to run ID in the accompanying filename/metadata.

Do not crop so tightly that context is lost. If zooming into the faulty area for clarity, keep a full-screen screenshot as well or mark the cropped image as a derivative copy.

### Preserving Original Evidence

Original screenshots should be saved unaltered. If sensitive data must be masked, create a redacted copy for sharing and keep the original in a policy-controlled location. Clearly mark the redacted version; never delete or draw extra details that change the substance of the bug.

### Naming Example

```text
STG-2026-12-11-042_PAY-UI-014_20261211T031422Z_screenshot-01.png
```

Filenames should be readable, containing run/test IDs and timestamps in a consistent format. Avoid generic names like `error.png`, `final2.png`, or `screenshot-new.png` because they are easily overwritten and hard to trace.

## 4. Recording Video to Capture Action Sequences

Video is appropriate when bugs depend on action order, state transitions, timing, animations, multi-screen interactions, or appear only transiently. Video shows viewers how the bug was triggered and the state immediately before and after.

### What Video Should Include

- Start from an identifiable state or screen.
- Show key steps in execution order.
- Do not fast-forward or cut segments necessary to understand the cause.
- Retain the moment the bug appears and the post-bug state.
- If sensitive data must be masked, use a processed copy for sharing and note that the video was redacted.

Before recording, close unrelated windows or tabs to avoid capturing out-of-scope information. Do not display passwords, tokens, one-time codes, real personal data, or unnecessary internal content. If the bug occurs in a logged-in session, use a test account with synthetic data.

### When Is Video Needed vs. When Is a Screenshot Enough?

| Situation | Preferred Evidence | Reason |
| --- | --- | --- |
| Wrong color, wrong alignment, or missing content | Screenshot | State at failure time is sufficient to evaluate |
| Button unresponsive after a sequence of actions | Video and final screenshot | Need to know which actions happened before the failure |
| Prolonged loading or spinner never finishes | Video, timestamps, and logs | Need to measure duration and cross-check background events |
| State changes then reverts on its own | Video and state logs | Need to record the state transition sequence |
| Intermittent bug | Video if reproducible, logs and timestamps per attempt | Need to compare runs |
| API returns wrong data but UI lacks details | Network log, response, and correlation ID | Screenshots do not reveal full technical responses |

### Managing Video Size and Quality

Choose resolution and frame rate high enough to read text and recognize interactions. There is no need to record at maximum quality if capturing a simple form. Ensure audio is recorded only when needed and permitted. For long videos, create short reference clips while keeping the original per retention policy.

## 5. Collecting Logs from the Right System Layers

Logs provide technical details that screenshots or videos cannot show. When a UI action triggers multiple components, collect logs from relevant layers and correlate them using timestamps, request IDs, or correlation IDs.

### Common Log Types

| Log Source | Content Provided | When Useful |
| --- | --- | --- |
| Browser console | JavaScript exceptions, warnings, asset loading errors | UI, script, or browser runtime errors |
| Browser network/HAR | Requests, responses, status codes, timing, headers, and payloads | API errors, timeouts, wrong returned data |
| Mobile/device log | Crashes, exceptions, permissions, lifecycle, and device info | Mobile app or OS integration errors |
| Application log | Business processing, validation, exceptions, and service state | Logic errors or request handling failures |
| API gateway/load balancer log | Routing, status, upstream latency, and request ID | Connection or routing errors |
| Database log/audit | Failed queries, constraints, transactions, and permitted data changes | Data discrepancies or transaction issues |
| Worker/queue log | Message consumption, retries, dead-letter queues, and processing time | Asynchronous or background job errors |
| CI/test runner log | Commands run, test steps, assertions, timeouts, and worker state | Execution or test environment errors |

Testers do not always have access to all logs. Collect what is permitted from the client side, then note missing log sources and ask the system owner to retrieve the necessary parts per process.

### Capturing Logs Around the Failure Time

Logs must cover a time window wide enough to show events leading up to the error and immediate consequences afterward. The window depends on the system; you can start with a few minutes before and after the error, then narrow down by timestamp or correlation ID. Do not grab only a single exception line if you need to know which request triggered it.

When available, save:

- Timestamp with appropriate precision.
- Log level and logger/service name.
- Request ID, trace ID, correlation ID, or event ID.
- Endpoint or operation executed.
- Status code, error code, and latency.
- Component version and instance/worker ID.
- Full stack trace within permitted scope.
- Related events before and after the failure.

### HAR and Network Traces

HAR files can contain URLs, headers, cookies, request/response bodies, and authentication details. Before sharing, inspect and remove credentials, session cookies, tokens, or personal data per policy. Keep the original in an access-controlled location if needed for investigation; use the redacted copy for broader sharing.

Do not enable overly verbose logging in production if it risks logging secrets or sensitive data. If log levels must be increased to reproduce a bug, follow operational procedures and restrict duration and scope.

## 6. Recording Accurate Failure Timestamps

Timestamps help align screenshots, videos, client logs, server logs, and background events. If systems use different timezones or clocks drift, event order can be misinterpreted.

### Using Clear Time Formats

Prefer ISO 8601 timestamps with timezone or UTC, for example:

```text
2026-12-11T03:14:22.450Z
```

The `Z` suffix denotes UTC. If recording local time, include the offset, e.g., `2026-12-11T10:14:22.450+07:00`. Avoid writing `10:14` without date, timezone, or run context.

Record all of the following when relevant:

- **Occurrence time:** when the tester observed the failure.
- **Action time:** when the action likely triggering the failure was performed.
- **Capture time:** when the screenshot, video, or log was saved.
- **Server event time:** timestamp from the relevant service or processing system.

These timestamps may differ. For instance, the tester clicks "Pay" at 10:14:20, the server receives the request at 03:14:20Z, the callback arrives at 03:14:22Z, and the tester notices the stale UI at 10:14:23 local time. Recording each milestone separately helps determine latency and processing order.

### Clock Synchronization

Test machines, devices, runners, servers, and databases should synchronize time via the organization's standard time mechanism, typically NTP or an equivalent synchronization service. Record timezone and sync status when bugs involve timing.

Within a single process, a monotonic clock is useful for measuring elapsed intervals because it does not jump when the system wall clock is adjusted. However, monotonic timestamps cannot be compared directly across machines; use wall-clock timestamps with timezones to correlate across systems, and duration/monotonic time to measure elapsed time within one source.

### Precision and Time Skew

Do not assume all log sources have millisecond accuracy or perfectly synchronized clocks. If clock skew exists, note the estimated offset or use trace IDs to link events. When sorting logs, do not rely solely on output line order because distributed systems can flush logs asynchronously.

## 7. Building an Incident Timeline

A short timeline helps recipients understand events in sequence. It is especially helpful when bugs span multiple steps or services.

Example:

| Time (UTC) | Event | Evidence Source |
| --- | --- | --- |
| 03:14:20.120 | Tester clicks pay button | Video `..._recording.mp4` |
| 03:14:20.180 | Browser sends create payment request | HAR, request ID `req-81a2` |
| 03:14:20.420 | Payment service returns HTTP 202 | Application log, trace `tr-51c9` |
| 03:14:22.010 | Success callback processed | Worker log, event `evt-771` |
| 03:14:23.450 | UI still displays `PENDING` | Screenshot `..._screenshot-01.png` |

IDs and timestamps in the table are illustrative only. Real timelines must come from artifacts of the same run. If an exact milestone is unknown, clearly mark it as an estimated time or observation time rather than inventing a technical timestamp.

## 8. Linking Screenshots, Videos, and Logs to Test Cases and Defects

Evidence needs clear relationships to test cases and defects. A folder full of files without a manifest or description wastes recipients' time searching and risks mixing artifacts across runs.

A directory structure you can use:

```text
evidence/
  STG-2026-12-11-042/
    manifest.yml
    screenshots/
      PAY-UI-014_20261211T031423Z_01.png
    videos/
      PAY-UI-014_20261211T031420Z_repro.mp4
    logs/
      browser-console.log
      network-redacted.har
      payment-service.log
    timeline.md
```

The manifest should record:

```yaml
run_id: STG-2026-12-11-042
test_id: PAY-UI-014
defect_id: BUG-4821
build: web-2.18.0+8421
environment: staging
timezone: UTC
artifacts:
  - path: screenshots/PAY-UI-014_20261211T031423Z_01.png
    type: screenshot
    captured_at: 2026-12-11T03:14:23.450Z
    description: Order page remains PENDING after successful callback
  - path: videos/PAY-UI-014_20261211T031420Z_repro.mp4
    type: video
    captured_at: 2026-12-11T03:14:20.000Z
    description: Manual steps from payment submission to stale status
```

This is an illustrative schema. Projects may use a test management tool, defect tracker, or artifact store instead of a manifest file. What matters is that each artifact has an ID, type, timestamp, description, and link to the run/test/defect.

## 9. Preserving Artifact Integrity and Traceability

Once collected, keep original files intact and avoid overwriting them. If format conversion, compression, video trimming, or redaction is needed, create a new artifact and record a link to the source file.

For strictly controlled workflows, compute checksums like SHA-256 for each artifact and store them in the manifest. Checksums help detect whether a file was altered after collection; they do not by themselves prove content accuracy or who created it. When source authenticity is required, apply signing mechanisms or storage audit trails per organizational policy.

Practical measures:

- Store files in an access-controlled artifact store or defect tracker.
- Include run ID and test ID in filenames or metadata.
- Do not modify originals directly after uploading.
- Record collector, collection timestamp, and source device/tool when needed.
- Store checksums or version IDs if the process requires integrity verification.
- Apply appropriate retention; delete per policy rather than keeping indefinitely.
- Verify files open cleanly and are not truncated after upload.

## 10. Protecting Sensitive Data When Recording Evidence

Screenshots, videos, and logs can inadvertently capture personal data, customer info, session cookies, access tokens, passwords, API keys, or business data. Testers must review content before sharing.

Apply these principles:

- Use dedicated synthetic test accounts and test data.
- Close unrelated tabs, windows, or notifications before recording/capturing.
- Do not enter or display passwords, OTP codes, or secrets in videos.
- Redact tokens, cookies, authorization headers, and personal data from shared copies.
- Grant artifact access only to teams needing to investigate.
- Comply with storage, retention, and cross-environment data transfer policies.
- If a secret is found in an artifact, follow the organization's incident/leakage process; do not merely delete a log line and consider the issue closed.

Redaction should be performed on a copy. Retain the original only when permitted and in a properly access-controlled location. If policy forbids storing sensitive data from the outset, configure tools to mask or strip it prior to writing.

## 11. Workflow for Collecting Evidence During Manual Execution

A practical workflow can follow these steps:

1. **Read the test case:** identify preconditions, actions, expected results, and data needed.
2. **Create run context:** record run ID, test ID, build, environment, device/browser, and test data.
3. **Check tools:** verify screenshots, recording, and logs can be saved; check disk space and access permissions.
4. **Align timestamps:** identify timezone and timestamp format; note any known clock offset.
5. **Execute test:** follow defined steps, record timestamps of key actions, and avoid unplanned state changes.
6. **When a failure occurs:** preserve state, record occurrence time, take screenshots, and start/stop video appropriately.
7. **Collect logs:** grab console, network, device, or application logs around the failure window; record correlation/request IDs.
8. **Build timeline:** combine action time, server event time, occurrence time, and capture time.
9. **Verify artifacts:** open files, verify content, naming, size, and links to run/test.
10. **Create or update defect:** describe expected/actual, reproduction steps, environment conditions, and evidence list.
11. **Share safely:** redact shared copies, set access permissions, and retain originals per policy.

If a bug cannot be reproduced, still save collected evidence and record the number of attempts, which attempt failed, which succeeded, and conditions of each attempt. Do not delete non-failing runs, as they help diagnose flakiness.

## 12. Complete Example: UI Fails to Update Payment Status

Suppose a test case requires that after the payment gateway confirms success, the order detail page must show `PAID`. The tester executes on staging and sees the page still showing `PENDING`.

### Evidence to Collect

| Type | Content |
| --- | --- |
| Screenshot | Order detail page showing `PENDING`, with order reference and needed context |
| Video | From clicking pay, waiting for callback, reloading page, to observing status still `PENDING` |
| Browser network | Request fetching order status, response body, and timing; cookies/tokens stripped from shared copy |
| Browser console | Exceptions or render errors if any |
| Payment service log | Callback receipt, event ID, processing status, and correlation ID |
| Order service log | Receipt of order update event and status write outcome |
| Timeline | Timestamps of submit, callback, event processing, refresh, and error observation |

### How to Write the Defect Description

```text
Title:
Order detail remains PENDING after successful payment callback

Environment:
Staging / build web-2.18.0+8421

Precondition:
An order is in PENDING state and the payment sandbox is available.

Steps:
1. Open the order detail page.
2. Complete the payment flow using the test payment profile.
3. Wait for the successful callback to be processed.
4. Refresh the order detail page.

Expected:
The order detail page shows PAID.

Actual:
The page continues to show PENDING.

Occurrence time:
2026-12-11T03:14:23.450Z

Evidence:
- screenshot: ..._screenshot-01.png
- video: ..._repro.mp4
- browser network: network-redacted.har
- service logs: payment-service.log, order-service.log
- correlation ID: tr-51c9
```

The content above illustrates presentation format; when filing an actual defect, substitute values and artifacts from the executed run. If logs show the callback was processed successfully but the Order service did not update the status, the team can investigate the event flow further. If the callback never arrived, inspect the gateway simulator, network, or callback configuration. Evidence helps narrow the scope, though root cause conclusions still require further inspection.

## 13. Common Pitfalls

| Pitfall | Consequence | Improvement |
| --- | --- | --- |
| Taking screenshot after refreshing or fixing state | Loses initial failure state | Keep screen as-is and capture immediately upon detection |
| Video misses steps triggering the bug | Others cannot reproduce | Start recording before key action sequences |
| Logs lack timezone or request ID | Hard to correlate client and server events | Record UTC/offset and correlation ID |
| Sending only a single exception line | Lacks context before/after error | Grab logs across a time window and related IDs |
| Using generic filenames or overwriting | Confuses evidence across runs | Name files with run ID, test ID, and timestamp |
| Editing original artifacts directly | Reduces ability to verify integrity | Keep original, create separate redacted/derived copies |
| Attaching HAR or video containing tokens | Exposes authentication credentials | Inspect and redact before sharing |
| Recording local time without timezone | Timeline misalignment | Use ISO 8601 UTC or explicit offset |
| Discarding non-reproducing runs | Loses data for analyzing flaky behavior | Save both failing and non-failing attempts |
| Artifacts not linked to test/defect | Recipients struggle to locate and understand | Use manifests or attachment fields with identifiers |

## 14. Evidence Collection and Handover Checklist

Before finishing a failing execution, confirm:

- [ ] Recorded test ID, run ID, build, and environment.
- [ ] Screenshot clearly shows failure state with sufficient context.
- [ ] Video captures necessary action sequence if the bug depends on order or timing.
- [ ] Relevant console, network, device, or application logs saved.
- [ ] Timestamps include date, timezone/offset, and appropriate precision.
- [ ] Action time, occurrence time, and capture time distinguished when needed.
- [ ] Correlation/request/event IDs recorded to cross-reference logs.
- [ ] Artifacts open cleanly, are untruncated, and have traceable names.
- [ ] Originals preserved per policy; shared copies redacted when needed.
- [ ] Evidence linked to corresponding test case and defect.
- [ ] Expected result, actual result, steps, and preconditions clearly recorded.
- [ ] Non-reproducing attempts also preserved if needed to analyze flaky behavior.

Screenshots, videos, logs, and timestamps only deliver value when collected purposefully and linked to the same run. When testers preserve failure states, capture action sequences, pull logs from the right layers, and build timezone-aware timelines, developers can reproduce, isolate, and verify defects faster. Complete, intact, and safely shared evidence also keeps test results traceable throughout the defect lifecycle.
