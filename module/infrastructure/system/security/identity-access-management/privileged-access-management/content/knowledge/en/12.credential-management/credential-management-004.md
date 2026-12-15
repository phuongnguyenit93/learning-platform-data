# Credential Masking

## 1. What Problem Does Credential Masking Solve?

Credential masking is the practice of hiding or replacing the representation of authentication information in a display or data-processing context. For example, a UI indicates an account has a password configured without showing the value; logs record `[REDACTED]` in place of an access token; a session recording omits recognized secret input fields.

In Privileged Access Management (PAM), credentials may include administrative passwords, SSH private keys, passphrases, API keys, tokens, or secrets used to grant service privileges. These values may traverse vaults, brokers, connectors, client applications, and observability systems. Masking helps reduce unnecessary exposure along those paths.

The core point is that **not displaying a value is different from not granting permission to read that value**. A password input showing dots while still holding the secret in the web page only hides it from someone looking at the screen. If an API already sent the secret to the browser, anyone controlling the browser can obtain the value via response data, application state, or inspection tools.

For example, an operations engineer needs to open a production diagnostic session via PAM without needing to know the target account's password. An appropriate design lets the broker use the credential in the vault to open the session, while the browser receives only session info and permitted metadata. Fetching the password to the client and masking it with asterisks creates a larger exposure surface than the business need requires.

This lesson belongs to the Credential management chapter, focusing on administrative accounts, service identities, and sensitive infrastructure. The goal is to combine masking with least privilege, time-bound usage rights, task limits, vaults, rotation, session monitoring, and audit evidence.

## 2. Distinguishing Masking from Other Protection Mechanisms

| Mechanism | Purpose | Limits to understand |
|---|---|---|
| Display masking | Reduce who sees the value on screen | The value may still reside in the client, DOM, or memory |
| Redaction | Remove or replace sensitive parts from exported/emitted data | Does not protect original sources or copies sent along other paths |
| Access control | Decide who may read, use, or change credentials | Must be enforced server-side and across alternative paths |
| Encryption | Protect confidentiality under a key model at rest or in transit | Components authorized to decrypt can still see plaintext |
| Tokenization or object reference | Replace value with an identifier used within authorized flows | The identifier does not grant access itself; the resolving service must still verify |
| Hashing | Produce a one-way representation for suitable purposes | Does not replace a vault for credentials that must be reused to authenticate to targets |
| Rotation and revocation | Change or invalidate credentials | Does not automatically remove values from logs, clipboards, or old recordings |

Base64 or another encoding format is neither masking nor secure encryption. Recipients can convert it back to its original representation. Likewise, showing only the last few characters should not be assumed always safe: short credentials, predictable structures, or multiple fragments shown in different places can leak too much information.

For user passwords authenticating to a service itself, systems typically use appropriate password verification mechanisms rather than storing readable values. For PAM credentials that must be presented to other systems, architectures may need to retrieve or use the secret. These are two different problems; masking does not solve storage-model selection.

## 3. Identifying Potential Credential Exposure Surfaces

Before choosing how to mask, you must know where secrets can appear and who can reach each location.

| Surface | Leak example | Control direction |
|---|---|---|
| UI | Password fields, tooltips, HTML attributes, CSS-hidden content | Do not send the value without read permission and business need |
| API | JSON, headers, query strings, error payloads | Data-classified response contracts, permission checks, and content limits |
| Logs and traces | Request bodies, SDK errors, debug variables, connection strings | Redact before emission; prefer allowlisted field schemas |
| Clipboard | Silent copying, clipboard history, device sync | Intentional copying; understand limits of subsequent clearing |
| Automation | Echo, shell tracing, process arguments, artifacts | Avoid passing secrets via easily recorded paths; control output |
| Administrative sessions | Terminals, target apps, file transfers, screen recordings | Credential injection and protocol-level controls where appropriate |
| Memory and temp data | Client state, caches, crash dumps, temporary files | Reduce retention time; protect access permissions and diagnostic paths |
| Observability systems | Web session replay, analytics, error reports | Exclude sensitive regions or strip at the source |

Distinguish between someone looking at the screen, a user controlling the client, a broker administrator, a target system administrator, and a log-store reader. Masking may mitigate one type of disclosure without defending against all of those actors.

If a component must decrypt and present the credential to a target, that component lies inside the trust boundary. The fact that users cannot see the password does not prove administrators of that component cannot access it. Designs must state clearly who can read or use secrets and how corresponding permissions are controlled.

## 4. Separating Metadata Viewing, Usage, and Secret Reading Permissions

Do not bundle all operations into a single generic `"access credential"` permission. Different needs require differently scoped privileges.

| Capability | Example | Data that must be received |
|---|---|---|
| View metadata | Know an account has a configured credential and last check time | Permitted metadata; does not necessarily include secret value |
| Use via broker | Open an approved session | Session reference; broker receives capability to use credential |
| Read or reveal | Fetch value when genuinely required by business | Secret in a protected response with separate permission check |
| Replace | Enter or rotate credential | Operation outcome and version reference; no need to echo value back |
| Read history | Investigate or restore an older version | Only authorized historical content |
| Export | Handover or recovery in a special workflow | Approved data and scope |

Someone allowed to open a session is not automatically allowed to read the private key. Someone allowed to replace a credential does not necessarily need to view the old credential. Permissions to edit policies or grant reveal rights must also be governed to avoid uncontrolled self-escalation.

```mermaid
flowchart LR
    U[User or workload] --> A[Authentication and tenant check]
    A --> P[Per-object and per-action policy]
    P --> M[Metadata response]
    P --> B[Broker uses credential]
    P --> R[Separate reveal when permitted]
    B --> V[Vault]
    R --> V
    B --> T[Target system]
    P --> E[Secret-free audit]
    B --> E
    R --> E
```

Each branch must check the right tenant, object, version if applicable, action, and context. A `can_reveal` flag in the UI only helps present functionality; the server must still enforce checks when receiving a reveal request.

## 5. Designing APIs and Forms Without Leaking Secrets

### 5.1. Return Metadata Instead of Client-Masked Secrets

An API for an overview screen might return data as follows. This is an illustrative contract, not the API of a specific product:

```json
{
  "credential_ref": "cred-reporting-prod",
  "version_ref": "version-008",
  "credential_present": true,
  "actions": {
    "use": true,
    "reveal": false,
    "replace": false
  }
}
```

The response contains no credential value. The client can display "Configured" or a fixed mask per design. There is no need to send the secret down and use JavaScript to replace the displayed content with asterisks.

The `credential_present` field and metadata may only be returned to users authorized to know that information. Do not let this endpoint become an enumeration vector for whether other accounts or tenants hold secrets. Action flags are UI hints, not substitutes for permission checks when calling APIs to execute actions.

If using mask characters, do not let the mask length reveal actual secret length unnecessarily. For particularly short credentials, do not blindly apply prefix/suffix reveal rules. If API keys must be distinguished, use display-permitted key IDs or version references instead of taking a portion of the secret value as a label.

### 5.2. Do Not Store Hidden Secrets in the Page

`input type="password"`, CSS blurring, or a hidden HTML field does not stop a user controlling the client from reading already received data. Do not place secrets in attributes, serialized state, source maps, global variables, or page initialization data for later convenience.

Metadata flows should read from an appropriate metadata source directly, rather than fetching the secret and stripping it at the final serialization step. The latter opens extra exposure avenues via debuggers, exceptions, or middleware. If architecture forces traversal through a decryption-capable service, still restrict usage paths and avoid fetching values unnecessarily.

### 5.3. Distinguishing Keep, Replace, and Delete

A common bug is a form receiving `********` from the API, then submitting that string back when the user only edits an account name. If the server treats it as a new password, the real credential may be overwritten by mask characters.

Update contracts must clearly distinguish three intents:

| Intent | Data to send | Desired effect |
|---|---|---|
| Keep | Explicit keep action or omitted field per defined rules | Do not modify credential |
| Replace | Replace action and secret data over protected input channel | Create change per appropriate workflow and permissions |
| Delete or retire | Explicit action with permissions and impact checks | Handle per lifecycle; do not confuse with empty input field |

An example keep request might be:

```json
{
  "credential_action": "keep",
  "expected_revision": 42
}
```

This is one design option, not universal semantics for every PATCH API. The server must define clearly what an omitted field, empty value, and `null` mean. Do not guess intent based on whether a string looks like asterisks; a mask is presentation data, not a secret sentinel inside credential content.

Replacing credentials also requires reconciliation with target systems, consumers, and versioning. A well-masked UI screen does not automatically make changing the password on the target an atomic or safe transaction.

## 6. Reveal Flows When Reading the Value Is Truly Needed

### 6.1. The Read Decision Must Occur Separately

A reveal flow may require valid authentication, correct tenant and object, active read permission, purpose, and additional assurance per policy. For sensitive credentials, step-up authentication or prior approval may be required before reading.

Reveal grants or decisions should bind to the principal, tenant, object, version if applicable, action, and duration. Do not use a single broad approval to let a user read every secret or every historical version. When the request actually arrives at the server, re-verify required conditions; do not merely trust that the reveal button was enabled minutes earlier.

Do not let a notification link, preview action, or client prefetch feature accidentally retrieve a secret. Reading flows must require an intentional action and request protections suited to the authentication method, including CSRF protections where applicable. Secrets must not reside in URLs because URLs can enter history, logs, referrers, or observability tools.

### 6.2. Reducing Client and Transit Retention

Once reading is authorized, the response must travel over a protected channel with appropriate caching policies, such as preventing HTTP caches from storing sensitive responses via `Cache-Control: no-store`. Also verify that proxies, gateways, CDNs, loggers, and middleware do not log payloads.

Cache directives do not erase data everywhere. Once a secret reaches an authorized client, it may reside in memory, inspection tools, or have been copied by the user. Avoid storing in local storage, persistent state, analytics, web session replay, and crash reports. Shrink its lifetime in application state, but do not promise absolute erasure from memory in an environment controlled by someone else.

Page script vulnerabilities or client component privileges can leak revealed secrets. Application security controls and data-collection limits must be applied alongside reducing the frequency and number of places receiving plaintext.

### 6.3. Display Duration, Read Rights, and Credential Validity

| Interval | What does it control? | What does it not do by itself? |
|---|---|---|
| Reveal box open duration | UI presentation | Delete copies the user already took |
| Reveal permission lifetime | Permitting new read requests | Expire an already-read credential on the target |
| Credential or lease lifetime | Authentication capability per target mechanism | Guarantee all active sessions have terminated |

When the display timer expires, the UI can close the secret pane and clear related state. This is exposure reduction, not revocation of a disclosed value. If the business requires that the credential cannot continue being used after expiration, short-lived issuance, rotation, or target revocation and session handling per design are required.

### 6.4. Clipboard and Evidence

Do not auto-copy a secret merely because the user opened a page or triggered reveal. If copying is allowed, make it an explicit permission or intentional action by design. Do not log clipboard contents to audit or analytics.

Auto-clearing the clipboard after a set time has limits: clipboard history or sync tools may have already saved the value, and blind clearing may overwrite new content the user just copied. If implemented, ensure behavior suits platform capabilities; do not treat it as proof that all copies were deleted.

Audits may record that reading was requested, the allow/deny decision, that the response was issued, and client-reported copy actions. These events do not prove the secret was not copied another way or used only for intended purposes. Usage evidence requires broker or target-system sources where available.

## 7. Redaction in Logs, Traces, and Errors

### 7.1. Do Not Collect First and Redact Later as the Only Path

Prefer log schemas that allowlist known-safe fields rather than logging entire requests and hoping filters catch every secret. Authentication headers, cookies, secret input payloads, connection strings, signed queries, and private keys can appear in many formats.

Redaction must happen before data leaves the log-emitting component, is queued, buffered, sent to exporters, or persisted. Masking only in the log viewer leaves originals and indexes containing plaintext.

Example of an event constructed from validated metadata:

```text
event = {
    tenant_ref: trusted_context.tenant,
    actor_ref: trusted_context.subject,
    credential_ref: validated_object.reference,
    version_ref: metadata.version_reference,
    action: controlled_action_code,
    result: controlled_result_code,
    reason_code: controlled_reason_code,
    correlation_id: validated_correlation_id
}
emit_audit(event)
```

Do not attach whole objects, request bodies, or raw exception messages to that event for debugging convenience. Structured reason codes are usually safer and easier to aggregate than free-form error strings that might contain credentials.

### 7.2. Supplementary Filters Must Handle Diverse Data Shapes

Filters should understand sensitive field structures, case-insensitive header names, nested data, and system-accepted formats. Regexes can assist secondary detection, but do not guarantee recognizing every arbitrary password or token.

A secret may be split into segments, re-encoded, or interpolated into error sentences. Registering a value for exact-match redaction does not mean every variant is masked. Likewise, do not try to arbitrarily decode all log data as a primary solution; minimizing collection and classifying at the source are more fundamental.

If the sensitive-field handler fails, do not fall back to logging raw contents to avoid losing logs. Drop the sensitive portion or the entire payload while keeping safe metadata and error codes per design. Loss of redaction capability must be observable without creating an event that leaks data.

## 8. Masking in Workloads and Automation

### 8.1. Programs Need the Real Value or an Equivalent Usage Capability

If an application must authenticate with a password, replacing the password with `[REDACTED]` in the application's response will break authentication. Masking cannot substitute for credentials in protocols requiring real values.

Designs must distinguish metadata channels, usage channels, and secret-read channels. A workload can receive credentials over a protected mechanism, or call a component that executes operations on its behalf when protocol and platform support it. For example, a signer can sign without exporting the private key; a broker can open a session without sending the password to the browser.

Workload identities must be authenticated and authorized only for the exact tenant, credential, version, or issuance type needed. Do not use a shared vault admin token to fetch every secret and rely on log masking to consider the risk controlled.

### 8.2. Reducing Plaintext Exposure Paths

Secrets in command-line arguments can be written to history, task logs, or process listings depending on platform capabilities and observation rights. Environment variables can also appear in dumps, diagnostics, or process info; they are not inherently a secure secret store.

Use credential-intake methods supported by the application and platform, protect access permissions, and limit temporary data. If temporary files must be written, apply corresponding permissions, lifetime, and cleanup policies; do not assume a file with an obscure name is protected. Never print a secret to confirm that a tool fetched the right value.

In pipelines, echo modes, shell tracing, HTTP debug logging, and full-config dumps can expose credentials. Beyond primary logs, examine artifacts, failure reports, generated config files, and messages sent to other systems. A filter applied only to console output does not protect those outputs.

Some log-masking mechanisms rely on registered values. When a secret is split, appended with characters, wrapped across lines, or re-encoded, exact matching may fail to recognize it. Thus, consumers should avoid producing those representations in outputs rather than trying to prove a filter catches every transformation.

### 8.3. Library Errors and Retention Duration

Database drivers, SDKs, or system tools can return errors containing connection strings or sensitive response bodies. Before passing errors to logs and support systems, map them to safe info, preserving useful error codes while stripping secret data.

Limit how long plaintext remains in memory per implementation capabilities, without claiming absolute erasure of copies in garbage-collected runtimes or across all crash dumps. Protecting debugging, dump, and crash-reporting permissions is part of the trust boundary.

If credential caching is used, define expiration, read permissions, and behavior when secrets change or are revoked. Masking an admin screen does not invalidate cached credentials. Post-rotation testing must include fresh authentication against the target, not merely relying on existing connections continuing to work.

## 9. Masking in PAM Sessions and Session Recordings

### 9.1. Prefer Reducing Unnecessary User Receipt of Secrets

A broker can fetch a credential from the vault, present it to the target system via integration, and open the session for the authorized user. The browser does not need to receive the private key or password just to display an opened session.

Even so, the broker, connector, and target system may still handle plaintext or credential-usage capabilities. Operational permissions for those components, temporary data, and debugging capabilities must be controlled. "Not displayed to the user" does not mean the secret exists nowhere.

Credential injection must follow protocol capabilities. Do not put a password into a command string and assume that because the session window hid it, it will not appear in process lists, history, or target logs.

### 9.2. Screen Masking Differs from Recorded Data Masking

In terminals, no-echo mode can stop typed characters from appearing on screen, yet an input-recording system may capture those characters before display. Similarly, blurring a screen region in a recording viewer does not prove the underlying stream or stored video had sensitive data removed.

Identify collection points and redaction points: keystroke data, terminal output, video frames, protocol events, or files transferred over sessions. If the platform supports secret-field detection, verify redaction in the exact pipeline before relevant storage and export destinations. Do not assume all protocols, applications, and custom-drawn UIs are detected identically.

Retain necessary evidence of authentication, authorization decisions, and privileged actions, without storing secret values solely for audit purposes. Redacting sensitive fields should include appropriate metadata explaining processed intervals rather than disabling monitoring altogether in an uncontrolled way.

### 9.3. Masking Does Not Restrict Execution Privileges

An account with a broad administrative shell can read configuration files, extract other secrets, or create new credentials. Masking the password used to enter the session does not stop those actions.

Least privilege and JEA must be enforced on accounts, allowed commands, escalation rights, and appropriate control points. A read-only diagnostic session must be restricted by real mechanisms, not merely labeled `"readonly"` in the PAM UI.

Monitoring and secret detection in outputs can help reduce risk, but do not guarantee catching every arbitrary value that a highly privileged user intentionally outputs. Permission boundaries and usage paths remain the foundation of control.

## 10. When a Credential Leak Is Discovered

A secret leaked in responses to unauthorized users, logs, artifacts, or session recordings must be handled according to actual exposure scope. Changing the UI to asterisks fixes only one symptom; it does not invalidate an already distributed value.

An incident response procedure may include:

1. Identify the affected credential, version, resource, consumers, and timeframe using appropriate references and evidence.
2. Curb ongoing dissemination paths: logs, exports, notifications, support tools, or over-sharing endpoints.
3. Assess where copies landed, who could access them, and what sessions or tokens may have been created from that credential.
4. Rotate or revoke on the target system per credential type and operational plan; update consumers and verify with new connections.
5. Handle sessions, trusted public keys, API keys, derived tokens, or other privileges via relevant enforcement mechanisms.
6. Protect evidence and handle recorded data in indexes, exports, artifacts, and backups per permissions and retention policies.
7. Fix the leak source, check alternative paths, and document the limits of cleaning up already distributed data.

Do not unilaterally delete all evidence or backups to erase traces. Evidence preservation and exposure reduction must be coordinated per procedure; access rights may need narrowing while preserving investigative data.

Vault history must also be controlled. If a new version was created yet users can still read the exposed old version, that access path remains open. Conversely, locking read access to the old version does not revoke existing copies; target validity and related sessions must be handled.

## 11. Example: Production Diagnostic Session Without Reveal

Suppose an on-call engineer needs a 20-minute diagnostic session on a production resource. The target account is scoped strictly to the task and its credential is vault-managed. The business flow does not require the engineer to view or copy the value.

| Step | Design behavior | Data that may appear at client or audit |
|---|---|---|
| View resource | API returns authorized metadata | Permitted display name, credential state, allowed actions |
| Request access | Check principal, tenant, resource, task, and duration | Request reference and decision status |
| Open session | Broker verifies grant and uses exact vault credential | Session reference; no credential sent to browser |
| Execute task | Target or control point enforces privilege limits | Session evidence collected per policy and protocol capabilities |
| Termination | End privileges or session per design; handle lease or rotation as needed | Termination outcome, revocation operations, and errors requiring handling |

If the user manually calls the reveal API or swaps the version reference, the server must evaluate separate permissions and deny when unauthorized. Hiding or disabling the reveal button is insufficient to satisfy this requirement.

If the session fails, the broker returns an error code and appropriate correlation ID; do not put a password-bearing connection string into messages to the engineer. Internal logs, connector traces, and support reports must apply the same minimal-data principle.

For a job that genuinely needs a credential to authenticate directly, there can be a dedicated secret-delivery channel issued to the workload. Do not replace the value with a mask on that channel; instead control the job's identity, scope, duration, usage, and outputs.

## 12. Masking Verification Matrix

Perform tests in an authorized environment using fake, easily recognizable credentials not used in real systems. The goal is to inspect actual data traversing each path, not just view the screen.

| Scenario | Required outcome | Evidence to inspect |
|---|---|---|
| User with metadata-only permission opens page | No secret value in response, DOM, or init data | Relevant API responses and client state |
| User without reveal permission calls API directly | Denied server-side | Permission decision and secret-free response |
| User A changes tenant, object, or version to B | Cannot read B's secrets or history | Scope check and non-leaking responses |
| Reveal permission expires or is revoked | New read requests obey current policy | Decision timestamp and grant state |
| User edits only form metadata | Credential is not overwritten with mask characters | Revision, version reference, and change history |
| Sending empty field, missing field, or `null` | Matches published contract behavior | Clear keep, replace, or delete decision |
| Valid reveal | Issues only permitted value via protected flow | Tenant, object, version, permissions, and cache headers |
| Close reveal pane or leave page | Not retained in persistent state outside design | Client-side state, storage, and telemetry collectors |
| Copy credential | Only with explicit action and appropriate permission; content not logged | Metadata event, no clipboard value |
| Errors with sensitive headers or bodies | Logs and traces contain no credentials | Data at source, collectors, indexes, and exports |
| Nested sensitive fields or mixed-case headers | Classification and filters handle structure properly | Events processed through real pipeline |
| Redaction filter fails | Does not log raw payload as a fallback | Safe error metadata and no raw secret |
| Pipeline enables allowed diagnostic modes for testing | Does not leak secrets via logs or artifacts | Console, output files, reports, and notifications |
| Target app does not echo passwords | Do not infer input recording is safe solely from screen | Captured stream or input data per protocol capabilities |
| Masking in recording viewer | Underlying stored data and exports checked per protection requirements | Storage, indexes, and download paths, not just viewer UI |
| Valid workload needing direct authentication | Receives and uses credential via granted channel; outputs do not leak | New authentication result and version metadata |
| Fake credential injected into logs to test incident workflow | Detected and handled per scope, not just UI change | Evidence of source block, rotation/revocation, and reconciliation |

For test values split into chunks or re-encoded, evaluate filter limits and fix data collection paths rather than adding a regex per sample. For protocols or apps not yet supporting reliable redaction, document limits clearly and consider changing usage paths or recording methods.

Do not demand that every response contain only masks: a valid reveal response or workload credential-delivery channel may need to carry the real value. What must be proven is the right principal, right permissions, right scope, and no unintended copies. Conversely, any metadata-only endpoint must not needlessly receive or return secrets.

## 13. Acceptance Criteria

The following checklist can evaluate a credential masking flow:

- [ ] Secret values, sensitive metadata, and displayable data are classified; do not assume all account names are public.
- [ ] Permissions to view metadata, use via broker, reveal, replace, view history, and export are clearly scoped by tenant and object.
- [ ] Metadata APIs do not send secrets to the client to be masked with CSS or password fields.
- [ ] UI uses masks or status indicators without unnecessarily revealing length or value fragments.
- [ ] Update contracts distinguish keep, replace, and delete; mask characters are not used as credential values.
- [ ] Reveal requires intentional action, active permission verification, request protection, and appropriate auditing.
- [ ] Sensitive response paths restrict caching, logs, traces, analytics, session replay, and client-side storage.
- [ ] Copy, display duration, and state clearing have defined behavior; do not promise all copies are revoked or erased.
- [ ] Redaction occurs before protected data export points; failures do not log raw payloads as fallback.
- [ ] Automation and connectors do not place secrets into command lines, debug output, errors, or artifacts outside controlled models.
- [ ] Session recordings are evaluated at collection and storage points, not just in the viewer; protocol limits are documented.
- [ ] Credential injection, least privilege, and JEA are enforced by proper mechanisms, not policy names or masked statuses.
- [ ] Leak-response workflows cover credential validity on targets, consumers, sessions, and already disseminated data.
- [ ] Evidence links requests, decisions, and usage without containing secret values.

Each item needs an accountable component and corresponding evidence. For example, the API is responsible for not over-returning data, the client for not writing to unintended persistent state, the logger for stripping sensitive content, and the target system for enforcing credential revocation.

If a control is not yet supported, document the remaining exposure scope and approved risk mitigations. Do not record `"masked"` as a blanket outcome covering UI, logs, memory, and session recordings when only a single screen was tested.

## 14. Design Exercise

Design a PAM flow for two needs: an engineer opening a diagnostic session without reading the password, and a workload needing a credential for direct authentication. Use fake data; do not put production credentials into documentation or test tools.

1. Diagram the data path for each need and indicate which components receive plaintext, references, or credential-usage capability.
2. Build a permission table for metadata, use, reveal, replace, and history. Define objects, tenants, durations, and required evidence.
3. Write a secret-free metadata response and describe the keep, replace, and delete contract when editing forms.
4. Design a reveal flow with separate permission verification. Distinguish display duration, read-permission duration, and credential validity at the target.
5. List collection points for logs, traces, replay, and artifacts; select allowed data to log and behavior when filters fail.
6. Select tests proving the client receives no secret when holding only metadata permission, and tests proving valid workloads can still authenticate.
7. Describe response steps when a private key or password appears in a recording. Show what must be done beyond fixing UI masks.

The outcome should demonstrate that masking reduces disclosure at specific surfaces while reading, using, and revoking credentials are enforced at the right layers. That is the basis for managing credentials in PAM with understandable, verifiable exposure boundaries.
