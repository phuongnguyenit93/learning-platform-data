# Images, Videos, Network Traces, and Output Files for Reproduction

A failed test result can only be investigated effectively when others understand **what happened, where it happened, with what inputs, and how to reproduce it**. Screenshots, videos, network traces, and output files supplement logs and test reports as evidence. They help the team see UI state, interaction sequences, client-server exchanges, and the data produced by the runner during the run.

In test operations, these files must be collected intentionally, tied to the exact test run, and stored under security rules. An image without context can be misleading; a HAR containing cookies can expose a login session; a video lacking a timestamp or test ID is hard to link to a failure in the report. Good evidence must be sufficient to explain and reproduce the incident, while maintaining provenance traceability and controlling sensitive data.

## 1. Choosing the Right Evidence Type for the Question

Each evidence type reveals a different aspect. There is no need to collect everything for every test; choose data that helps answer the investigation question.

| Evidence Type | What It Shows Well | Limitations to Understand |
| --- | --- | --- |
| Screenshot | UI state at a single point in time, error messages, layout, or displayed data | Does not show full preceding steps or the request that produced the state |
| Video | Sequence of actions, state transitions, wait times, transient glitches, or animations | Can be hard to locate the exact failure moment; often contains more information than necessary |
| Network trace/HAR | Requests and responses, status codes, timing, redirects, headers, and partial payloads depending on tool | May contain tokens, cookies, personal data, or sensitive business content |
| Application/runner log | Events, exceptions, stack traces, test ID, correlation ID, and timestamps | May lack UI state or be lost due to buffering or log configuration |
| Output file | JUnit reports, coverage, generated files, exports, snapshots, or processing results | Requires knowing which step and inputs produced the file and whether it is complete |
| Trace/telemetry | Relationships between services, spans, timings, and errors across requests | Requires instrumentation configuration and identifier synchronization across components |

For example, when a UI test reports that the “Save” button is unresponsive, the screenshot shows the button and message on the page; the video shows the actions and timing; the network trace helps determine whether the request was sent and how the server responded; backend logs and the correlation ID help locate the corresponding events. Combining these sources creates a more complete picture than a single image alone.

## 2. Establishing Context for Every Piece of Evidence

Every file must be linkable to the run that produced it. At a minimum, evidence metadata should include:

- Test run ID, pipeline/job ID, shard ID, and test case ID.
- Repository, commit SHA, or artifact digest under test.
- Environment, runner image, operating system, browser/runtime, and relevant tool versions.
- Start/end times with timezone; if event ordering needs analysis, also record a monotonic timestamp or elapsed time.
- Dataset/snapshot, configuration, locale, viewport, and random seed if impactful.
- Evidence type, path, format, size, and data sanitization status.
- Correlation ID, request ID, or trace ID to connect evidence across client, API, and backend.

Clocks on the runner, browser, and services can drift. Therefore, when comparing timestamps across sources, store the timezone/UTC offset and prefer correlation IDs or trace IDs to link events. For videos, you can record relative timestamps from test start; for network traces, preserve request timings and map them to the corresponding test step.

Example sidecar metadata for a screenshot:

```json
{
  "evidence_id": "ev-8421-017",
  "type": "screenshot",
  "test_run_id": "run-8421",
  "test_case_id": "checkout.test_save_address",
  "commit": "a1b2c3d4e5f6",
  "environment": "staging",
  "captured_at": "2026-12-11T10:42:18+07:00",
  "elapsed_ms": 18432,
  "correlation_id": "req-7f31a2",
  "file": "screenshots/checkout-save-address.png",
  "sanitization": "reviewed"
}
```

The IDs and values in the example are illustrative data. Do not place tokens, cookies, or credentials into sidecar files. If a correlation ID can be used to access internal systems, treat it as internal metadata and apply appropriate access controls.

## 3. Capturing Screenshots at the Right Time

Screenshots are useful when you need to preserve the exact UI state at the moment an assertion fails or right after a critical step. For an image to have investigative value:

1. Capture after the UI has reached the required synchronization condition, such as an element appearing or loading finishing.
2. When a test fails, capture the failure state immediately before teardown navigates away or clears content.
3. Name files using the test ID and run step; do not use a generic name like `error.png` for all tests.
4. Store viewport, browser, and capture timestamp in metadata if they affect layout.
5. Check whether the image contains personal data, account details, addresses, phone numbers, or displayed secrets.

A screenshot should show enough context for readers to recognize the screen, without needing to capture the entire desktop if the application viewport suffices. If a bug depends on screen size, record viewport and device scale factor. If visual regression comparison is needed, keep rendering conditions consistent such as browser version, fonts, locale, theme, and input data.

For automated tests, establish a consistent capture rule: capture when an important assertion fails, or at high-value checkpoints. Capturing every step can bloat artifacts quickly and make it hard for investigators to find the key image. If capturing only on failure, ensure exception-handling hooks do not allow teardown to wipe state before capture.

## 4. Recording Video to Preserve Sequences

Video is helpful when a failure involves timing: actions occurring too fast/slow, prolonged loading states, transient popups, misdirected focus, or bugs appearing only after a sequence of interactions. Video lets investigators replay the sequence instead of inferring it from the final state.

When configuring video recording:

- Start recording before the actions to observe and stop after the failure or checkpoint completes.
- Tie the video to the test case ID, shard, and corresponding timestamp in the report.
- Choose a resolution and frame rate sufficient to see interactions; avoid recording the entire desktop if unnecessary.
- Keep a brief window of context before and after the failure so viewers understand the conditions leading to it.
- Do not record audio or other windows if sound/desktop content is unrelated to testing.
- Inspect video content before sharing, especially areas displaying credentials, emails, personal info, or customer data.

Video can expose more data than a screenshot because it records across multiple screens and moments. Strict retention periods and access controls are required. When sharing with a broader group, produce a masked version or trim to the relevant segment; retain the original in a restricted-access store if policy requires evidence preservation.

Do not edit the original in a way that removes context or alters content. If cropping, blurring, or annotating is needed, save a separate derivative and clearly document its relationship to the original, the processing tool, and the person who performed it.

## 5. Collecting Network Traces and HAR

Network traces help analyze requests/responses and timings. For web applications, HAR (HTTP Archive) typically contains URLs, methods, status codes, headers, timings, and potentially request/response bodies. Some tools may store full sensitive content, so HAR files must be handled as access-controlled data.

When collecting, you must:

- Start recording before the failing action and stop after the relevant responses complete.
- Save request ID, correlation ID, or trace ID if provided by the application.
- Record browser/proxy version and capture configuration to know which headers/bodies were stored.
- Retain timing, status code, method, and redirect relationships needed for investigation.
- Store payloads only when truly necessary; prefer mock test data and minimize bodies.
- Inspect and strip `Authorization`, `Cookie`, `Set-Cookie`, API keys, session IDs, and sensitive data before placing into shared artifacts.

Do not assume a tool's “sanitize” feature has removed every secret. Inspect the actual output, including headers nested in redirects, query parameters, bodies, URLs containing tokens, and response contents. Some HAR files store data in `postData` or `content.text` fields; removing headers alone is insufficient.

Example safe handling workflow:

1. Save the raw file into a temporary area with restricted access.
2. Generate a sanitized copy using an approved tool or repeatable review process.
3. Scan the sanitized copy for sensitive header/field names and known credential strings.
4. Verify that requests/responses needed for reproduction remain technically intact.
5. Upload only the sanitized copy to the standard artifact store; retain or delete the raw copy according to data policy.

If a secret is found to have been written into a HAR or log, treat it as a credential exposure incident: restrict access, revoke/rotate the secret per procedure, and document the handling. Deleting the file from the CI UI does not guarantee that copies in caches, artifact mirrors, or logs have disappeared.

## 6. Test Output Files and Reports

Output files may include machine-readable reports, exported files, comparison images, generated data, traces, core dumps, or reproduction packages. They need consistent formats and naming rules so aggregators and investigators can use them easily.

| Output File | Investigative Value | Required Controls |
| --- | --- | --- |
| JUnit XML or equivalent report | Per-test status, duration, failure message | Keep test IDs stable and link to run ID |
| Coverage report | Code executed | Attach commit and instrumenter version |
| Application/runner log | Exceptions, stack traces, and event sequence | Mask secrets, limit data, and keep timestamps |
| Export file or snapshot | Content generated or received by the test | Use mock data, record schema/version and checksum |
| Visual diff | Differences between actual image and baseline | Store baseline revision, viewport, and comparison tool |
| Crash/core dump | Process state at failure time | Restrict access; may contain memory, tokens, and sensitive data |

Do not upload every file in the working directory to artifacts by default. Select only valuable file types, enforce size limits, and exclude caches, dependencies, temporary files, or unrelated data. For core dumps or heap dumps, require approval and a dedicated store because they can contain in-memory application data.

## 7. Organizing a Reproduction Bundle

A reproduction bundle is the minimal set of files and metadata needed for others to understand conditions and attempt to reproduce the bug. A structure might look like:

```text
test-evidence/
  run-metadata.json
  junit.xml
  logs/
    runner.log
    application.log
  screenshots/
    checkout-save-address.png
  videos/
    checkout-save-address.mp4
  network/
    checkout-save-address.sanitized.har
  outputs/
    response-summary.json
  checksums.sha256
```

Not every test needs all of the directories above. Create files only when data exists; do not create empty files just to make the structure look complete. The bundle should have a metadata index listing path, file type, size, checksum, test ID, and sanitization status.

Naming rules can follow this pattern:

```text
<run-id>/<shard-id>/<test-id>/<evidence-type>-<sequence>.<ext>
```

Example: `run-8421/shard-02/checkout.test_save_address/screenshot-01.png`. Normalize characters in the test ID to avoid invalid filesystem characters. Do not include emails, usernames, customer IDs, or secret data in filenames.

A bundle must maintain the following links:

- Test case in the report points to the evidence ID or artifact path.
- Evidence index points to the specific file and checksum.
- Metadata points to commit, artifact, environment, and test run.
- Network trace/telemetry uses correlation ID to join with service logs.
- Reproduction note records the steps, mock data, and required conditions.

## 8. Preserving Integrity and Reproducibility

After collection, prove that files have not been altered unexpectedly. Compute checksums for each file and store a checksum manifest. Example on a system supporting SHA-256:

```bash
find test-evidence -type f ! -name checksums.sha256 -print0 \
  | sort -z \
  | xargs -0 sha256sum > test-evidence/checksums.sha256
```

The command above is an example for GNU/Linux environments with `find`, `sort`, `xargs`, and `sha256sum`; on Windows or other platforms, use equivalent checksum tools. Compute checksums after creating the sanitized copy and note whether the checksum belongs to the original or derivative. If files are archived, record checksums of the inner files or the manifest prior to archiving for easier verification.

Integrity also depends on:

- Restricted write/delete permissions on artifacts; investigators can read but cannot arbitrarily modify originals.
- Recording collection time, creating user or job, and tool version.
- Recording configuration, commit, artifact digest, and dataset revision to identify inputs.
- Keeping originals and derivatives separate when redaction, video trimming, or format conversion occurs.
- Using an artifact store with history or appropriate retention/audit mechanisms.
- Logging all downloads, shares, or deletions as required by internal policy.

Checksums prove content matches the recorded value; they do not by themselves prove the file's source is trustworthy. Therefore, tie the manifest to pipeline identity, access controls, and CI system history.

## 9. Automating Collection in CI/CD

Automate evidence collection at meaningful points: when a test fails, when a critical checkpoint is missed, or when evidence must be retained for a release. Collection must run before teardown if teardown closes the browser, deletes data, or stops services needed for investigation.

Example of a GitHub Actions job uploading generated reports and images as artifacts even when tests fail:

```yaml
- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: evidence-${{ github.run_id }}-${{ github.job }}
    path: |
      reports/junit.xml
      evidence/index.json
      evidence/screenshots/
      evidence/videos/
      evidence/network/*.sanitized.har
    if-no-files-found: warn
    retention-days: 30
```

Paths and retention in the example should be adjusted to the project. Put only sanitized network traces into standard artifacts. If a file does not exist, the pipeline should record that clearly instead of misleading reports into showing that evidence was fully collected.

The automated workflow should include:

1. Create a dedicated evidence directory per run/shard/test.
2. When the test starts, record baseline metadata and correlation ID.
3. When an assertion fails, capture screenshots and save logs/traces before teardown.
4. End video and network capture, then generate sanitized copies.
5. Generate index and checksums; verify paths, sizes, and sanitization status.
6. Upload artifacts even if the job fails; log cases where collection/upload fails.
7. Aggregate the report with links to the corresponding evidence.

If artifact upload fails, do not report that the reproduction bundle is complete. Keep the check status as failed with incomplete evidence, and record the upload error in pipeline logs.

## 10. Security, Access Control, and Retention

Images, videos, network traces, and outputs can contain sensitive data even when tests run on staging. Apply least-collection and need-to-know access principles:

- Use mock data and test accounts; do not intentionally put real customer data on screens or in payloads.
- Mask tokens, cookies, passwords, emails, phone numbers, addresses, and personal identifiers before sharing.
- Restrict access to raw traces, crash dumps, and artifacts containing sensitive data.
- Set retention based on investigation purpose and organizational policy; delete temporary copies when no longer needed.
- Do not send sensitive evidence via public chat or public tickets; use approved repositories and controlled links.
- If a secret exposure is detected, revoke credentials and follow the incident process rather than merely deleting the visible copy.

For evidence requiring long-term retention for auditing, store the sanitized version along with provenance metadata. Do not extend retention of videos or HAR files simply because storage space is available; retention periods should be based on investigative value, retention obligations, and sensitivity level.

## 11. Completion Criteria

A reproduction evidence set is high quality when:

- Every file is linked to the corresponding test run, test ID, commit/artifact, and environment.
- Images/videos capture relevant states or sequences, along with timestamps and render settings where needed.
- Network traces retain enough information to investigate requests/responses while having been inspected and scrubbed of secrets before sharing.
- Reports, logs, and outputs have consistent formats, filenames, metadata, and structure.
- The reproduction bundle has an index and checksums, distinguishing originals from derivatives.
- Evidence is collected before teardown destroys the state needed for investigation.
- Access controls, retention, redaction, and cleanup comply with data policy.
- The pipeline honestly reflects missing evidence or failed uploads.

Pick a representative failed test and try reproducing it from its bundle on an equivalent environment. Investigators should be able to determine which test failed, which action led to the failure, which request was involved, what outputs were produced, and which configuration was used. If any of those factors must be guessed, add appropriate metadata or evidence types. When evidence has sufficient context, is verifiable, and is properly protected, the team shortens failure analysis time and improves result reproducibility.
