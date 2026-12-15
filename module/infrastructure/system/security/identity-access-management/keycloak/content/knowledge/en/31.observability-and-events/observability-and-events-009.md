# Never Log Tokens, Passwords, or Client Secrets

Keycloak processes data whose mere possession by another party creates access risk: passwords, access tokens, refresh tokens, session cookies, and client credentials. Once these values enter logs, they are typically copied onward to collectors, search engines, archives, tickets, and backups. Secret exposure blast radius can therefore far exceed the original authentication system.

The operational principle is **log the action, outcome, and necessary context; never log material that can prove identity or hijack sessions**. Redacting a value on a dashboard is insufficient if the raw data still sits in logs or was already shipped elsewhere.

This lesson applies to Keycloak, proxies, OIDC/SAML applications, automation tools, and related observability systems, independent of application language or framework.

## 1. Why Logs Become an Unintended Credential Store

A secret may be tightly guarded inside a secret vault yet copied by a single debug line into a system many people can read. Logging systems also have traits that amplify risk:

- Centralized collection across many environments and tenants.
- Retention periods longer than the original credential lifetime.
- Convenient search, file export, and link sharing.
- Replicas, caches, snapshots, and secondary forwarding targets.
- Broad use across multiple teams for support and diagnostics.

Not every log reader holds equivalent access rights in the identity system. Putting a refresh token into logs can inadvertently extend that token's usability to the entire chain of people and systems reading logs.

Encrypting logs and restricting read permissions are necessary per operational models, yet never substitute for removing secrets before logging.

## 2. Data That Must Be Protected

### 2.1. Credentials and Session Material

| Data | Risk if logged | Alternative observation approach |
|---|---|---|
| Passwords | Can be reused to log in or tried on other systems | Log auth outcome and safe error category |
| Access tokens | Usable per token permissions and lifetime | Log issuer/client per policy, verification outcome, and separate event ID |
| Refresh tokens, offline tokens | Can keep minting tokens per system policy | Log operation type, client, and success/failure status |
| Client secrets | Can impersonate the client in permitted flows | Log client identifier and secret version/reference |
| Client assertions or similar credentials | May be replayable under certain conditions | Log auth method, appropriate public key ID, and outcome |
| Session cookies | May allow session hijacking depending on mechanism | Log a correlation ID independent of the cookie |
| OTPs, MFA recovery codes | Can bypass an authentication factor | Log factor type and outcome; never log the value |
| Authorization codes, PKCE verifiers | Sensitive material of the code exchange flow | Log test transaction reference or independent request ID |
| Password reset/verification/action links | May carry authorization to perform actions | Log action type, outcome, and reference containing no link |
| Private keys, keystore passwords | Can break broad trust boundaries | Log keystore reference and public fingerprint per policy |

An authorization code with PKCE still requires protection. Do not conclude it is safe to log simply because another binding exists in the protocol.

### 2.2. Protocol Data Can Also Carry Sensitive Information

- `Authorization` headers may carry bearer tokens or Basic credentials.
- `Cookie` and `Set-Cookie` may carry session state.
- Forms posted to the token endpoint may contain secrets, refresh tokens, codes, or verifiers.
- Introspection or revocation requests may carry tokens and client credentials.
- SAML responses/assertions may contain identity data, permissions, and material abusable under certain conditions.
- Callback URLs or action links may contain sensitive data in query strings or other URL parts.

Base64 is not security encryption. A Basic header or an encoded protocol message still must not be logged merely because it looks unreadable to the human eye.

### 2.3. Signed JWTs Do Not Mean Payloads Are Private

Many JWT tokens are signed to protect authenticity and integrity; token payloads can be read without a decryption key. Logging the raw token exposes both token bearer authority and claims about users and the organization.

Stripping only the signature or logging only the payload does not solve the full problem: claims may still contain personal data or authorization details. When diagnostics are needed, extract a minimal approved field set instead of logging full tokens or arbitrary payloads.

## 3. Classifying Observability Data into Three Tiers

A simple policy can distinguish:

1. **Secrets and authentication material**: never log values; use events and substitute references.
2. **Personal data or sensitive context**: log only with defined purpose, access controls, and appropriate retention.
3. **Necessary operational metadata**: log per approved schema, with length bounds and explicit sources.

For instance, a client ID is usually not a client secret, yet can still reveal internal system names. A user ID is not a password yet can still link back to a person. Do not use the “not a secret” label to skip all data-protection requirements.

Fields such as `state`, `nonce`, session IDs, or transaction identifiers also require contextual evaluation. If logging the value is unnecessary for diagnostics, use an independent correlation ID rather than copying protocol data.

## 4. Inventorying Places That Can Record Data

A plan checking only Keycloak logs will miss many leak paths.

| Layer | Points commonly needing inspection |
|---|---|
| Proxy/load balancer | Full URLs, query strings, headers, bodies, error logs, and debug mode |
| Keycloak | Technical logs, user/admin events, details/representation data, and listeners |
| OIDC/SAML applications | Callbacks, code exchanges, token verification errors, exceptions containing requests/responses |
| Tracing/APM | Span attributes, URLs, bodies, headers, exceptions, context/baggage |
| Metrics | Labels populated with tokens, users, or unconstrained input |
| Deployment tooling | Environment variables, CLI commands, config files, and error outputs |
| Browser testing | Screenshots, videos, network traces, HARs, console logs, and report artifacts |
| Support/investigation | Tickets, chat, email, attachments, and log exports |
| Log pipeline | Buffers, collector logs, dead-letter queues, secondary destinations, and backups |

A system might suppress headers in normal logs yet dump the entire request on an exception. Inspect both success and failure paths.

## 5. Logging via an Explicit Field Allowlist

### 5.1. Prefer Constructing a Fresh Record from Safe Data

The lower-risk approach is building a dedicated log object containing only permitted fields, rather than dumping an entire request and trying to scrub a few familiar field names.

Example operational record:

```json
{
  "event": "token_exchange_failed",
  "timestampUtc": "2026-05-14T03:10:00Z",
  "environment": "production",
  "realmReference": "customer",
  "clientReference": "customer-web",
  "requestCorrelationId": "generated-noncredential-reference",
  "authenticationMethod": "configured-client-method",
  "result": "rejected",
  "errorCategory": "invalid_request",
  "durationMs": 84
}
```

This is an illustrative observability schema, not Keycloak's default event structure. Which fields actually exist and are permitted for storage must be defined for the specific deployment.

The record does not need access tokens, request bodies, or secrets to tell you which client failed and at which step.

### 5.2. Pseudocode for the Logging Boundary

```text
function recordAuthenticationOutcome(context, result):
    entry = new empty object
    entry.event = allowedEventName(result)
    entry.time = currentUtcTime()
    entry.realm = approvedRealmReference(context)
    entry.client = approvedClientReference(context)
    entry.correlationId = trustedIndependentCorrelationId(context)
    entry.result = normalizedOutcome(result)
    entry.errorCategory = safeErrorCategory(result)
    entry.durationMs = measuredDuration(context)

    validateEntryAgainstApprovedSchema(entry)
    emitStructuredLog(entry)
```

Raw request objects, token responses, or original exceptions must never be inserted verbatim into `entry`. External error strings are also not automatically safe just because they live in a field named `message`.

### 5.3. Correlation IDs Must Be Independent of Credentials

Never use tokens, session cookies, authorization codes, or passwords as correlation IDs. Generate separate observability identifiers with bounded length and proper format.

If accepting external request IDs, validate and normalize them before logging. Never let user-supplied data inject field names, log structures, or forged log lines; use structured logging and proper encoding.

Hashing a token does not automatically make a design necessary or safe. Hash digests can still serve as sensitive linkable identifiers. Where special correlation is required, define its purpose, scope, and mechanism; default to credential-independent identifiers.

## 6. Redaction: An Additional Defense Layer

### 6.1. Denylists Have Limitations

A filter stripping only `password` fields can miss:

- Alternate names like secret, credential, or deeply nested fields.
- Case variations and field names used by another protocol.
- Tokens inside URL strings, exceptions, or concatenated text.
- Values that are URL-encoded, Base64-encoded, or stringified inside JSON.
- New fields introduced after upgrades or library changes.

Therefore, denylists and token-matching regexes should be an added defense, not the sole boundary.

### 6.2. Redact Entire Sensitive Values

Replacing a value with a fixed marker such as `[REDACTED]` is generally better than keeping a few leading/trailing characters. Keeping partial characters is rarely needed for diagnostics, reveals structure, and encourages credential-sharing habits.

For tokens, do not merely redact familiar claim names and keep the rest. An appropriate alternative is an approved summary: signature verification result, issuer or audience per policy, and normalized error category.

### 6.3. Redact Before Writing and Before Forwarding

Preferred order:

```text
Sensitive request data
→ business processing within needed scope
→ construct safe observability record
→ schema validation/additional filtering
→ write or forward to collector
```

Redacting only at the collector leaves originals in local files, buffers, or agent diagnostic logs. Redacting only in the dashboard leaves originals queryable or exportable through other interfaces.

Post-source filtering remains useful to limit blast radius when a source misbehaves, but document explicitly that it does not erase copies already written upstream.

## 7. Specific Points to Inspect in Keycloak

### 7.1. User Events and Details Data

User events usefully show activity type, realm, client, outcome/error, and identity when determined. When collecting details, inspect exact fields emitted by the flow and version in use.

Do not assume every `details` field is safe to ship to every analytics tool. Even without credentials, they may contain usernames, addresses, or personal input data.

### 7.2. Admin Events and Representation

The include-representation option stores more detailed administrative data. It should not be enabled broadly just to “capture everything” without inspecting actual contents.

Perform administrative operations with synthetic data, then inspect the internal event store, listeners, and export destinations. Identify which fields are masked or omitted in the current version, while never turning one operation's behavior into a guarantee for all other operations.

Client secret or key rotation logs should record who acted, which object, timestamp, and version reference—never raw secret values as proof.

### 7.3. Debug Logs and Temporary Diagnostics

Raising log levels can expand output across many components. Before enabling in production:

- Pick the narrowest scope possible for the investigation.
- Test output in an appropriate environment with synthetic data.
- Assign a responsible owner and end time.
- Control readers and forwarding destinations.
- Confirm log levels are reverted after investigation.

Do not assume a log level stays safe just because a previous version logged no credentials. Extensions or updated libraries can change what gets logged.

### 7.4. Custom Extensions and Listeners

If using custom components, enforce the same contract: emit only allowed fields, enforce length bounds, never dump arbitrary request or representation objects, and write tests for error branches.

This is a data and behavioral requirement, independent of how the component is implemented.

## 8. Proxies, Applications, and Tracing Must Follow the Same Policy

### 8.1. Proxies and Access Logs

Verify whether active access log formats record full URLs/queries, headers, or bodies. Callback, token, introspection, revocation, and account-action paths require close inspection.

Logging only paths instead of full URLs reduces some risks, yet paths can also contain identifiers or sensitive data. Inventory actual URL shapes rather than assuming all paths are safe.

Proxy debug modes and packet capture tools observe broader data than access logs. Manage them as separate sensitive collection sources.

### 8.2. OIDC/SAML Applications

Common failure patterns include:

- Logging token responses when code exchange fails or succeeds.
- Logging raw `Authorization` headers to diagnose API errors.
- Logging callback URLs carrying codes and state.
- Logging intact SAML responses to inspect attributes.
- Logging exceptions with attached requests/responses or client configs.

Replace them with normalized outcomes and required field sets. If deep message inspection is needed, use test data or a separate restricted diagnostic process—never leave it as routine logging.

### 8.3. Tracing and Metrics

Never place tokens, secrets, or cookies into span attributes, baggage, or metric labels. Beyond leak risks, per-request dynamic values create huge label cardinality and destabilize observability systems.

Check whether auto-instrumentation captures headers, bodies, full URLs, or exceptions. Configure filtering prior to export wherever possible; downstream filters are backup layers only.

Do not pass credentials inside trace context for “easy correlation.” Use independent correlation mechanisms.

## 9. Test Artifacts and User Support

Screenshots, browser videos, and HAR files can hold data absent from text logs. Test tools may also automatically attach responses or browser state when cases fail.

Review artifact retention policies and download permissions. For credentialed test cases, redact fields, restrict network capture, or pick minimal suitable evidence. A failed test run must never upload full token responses to broadly shared storage.

During user support, never ask for passwords, OTPs, refresh tokens, or client secrets in tickets. Ask for timestamp, client/application, safe error code, correlation ID, and reproduction steps. If screenshots are needed, guide users to avoid URLs, cookies, or credential contents, and handle received attachments per policy.

## 10. Testing with Synthetic Canaries

### 10.1. Do Not Use Real Secrets as Test Samples

Here, a canary is a synthetic, easily recognizable, non-functional value—for instance, a string prefixed with `TEST_ONLY_SECRET_MARKER_` followed by a case-specific random suffix.

Inject synthetic values into respective fields within a controlled environment, then search for them across every log destination and artifact. Never take production tokens or active secrets to test whether filters catch them.

### 10.2. Cover Multiple Representations

Cases to consider:

| Group | Example verification targets |
|---|---|
| Headers | Authorization, Cookie, Set-Cookie, and custom headers carrying sensitive data |
| Form/JSON | Flat fields, nested objects, lists, variant field names, and malformed inputs |
| URLs | Queries, callbacks, and action paths per test design |
| Encodings | Plaintext, URL-encoded, or Base64 when processed by the path |
| Errors | Exceptions, timeouts, retries, and error responses |
| Artifacts | Console output, screenshots, videos, HARs, traces, and test reports |
| Pipeline | Source logs, collectors, dead-letter queues, search engines, and secondary sinks |

Not every synthetic string will be accepted by the system as a valid credential. Some cases need testing right at the component's logging boundary or using dedicated fixtures to reach target code branches.

### 10.3. Pass Criteria

A test passes when safe records still deliver needed events/outcomes while sensitive canaries do not appear in any in-scope destinations. Reports must specify searched scope and uninspected destinations.

Not finding a marker does not prove absolutely that a system will never log secrets. It is evidence for the executed paths and tested representations. Rerun after changes to loggers, proxies, libraries, extensions, or debug settings.

## 11. Sample Logging Policy

The following template is an organization-defined policy document, not a configuration file importable directly into Keycloak:

```yaml
identity_logging_policy:
  credential_values:
    record: never
    applies_to:
      - passwords-and-mfa-codes
      - access-refresh-and-offline-tokens
      - client-secrets-and-private-keys
      - session-cookies
      - authorization-codes-and-pkce-verifiers
      - active-account-action-links
  event_schema:
    mode: explicit-allowlist
    correlation: independent-noncredential-reference
    external_error_text: normalize-before-recording
  defenses:
    - sanitize-at-source
    - validate-structured-record
    - apply-additional-export-filters
    - restrict-artifact-collection
  verification:
    data: nonfunctional-synthetic-canaries
    paths: [success, failure, timeout, retry]
    rerun_after: [upgrade, instrumentation-change, debug-change]
  incident_response:
    owner: security-and-identity-operations
    preserve_evidence: restricted-and-minimized
    credential_action: assess-revoke-or-rotate-by-credential-type
```

An actual operational policy must name owners per log source, approved schemas, filter configs, and where test evidence is stored. A rule saying “don't log secrets” has no operational value if nobody is responsible for checking concrete sources.

## 12. Responding When Secrets Have Already Been Logged

### 12.1. Stop Further Recording

Identify the emitting component, halt or fix the sensitive logging mechanism, and verify the fix. If you only block at the collector during emergency triage, still fix the source and locate local copies that may persist.

### 12.2. Scope the Exposure

Determine timeframe, credential types, environment, affected clients/users, and receiving destinations. Check indexes, buffers, exports, tickets, artifacts, snapshots, and backups.

Never copy raw secrets into an investigation spreadsheet to describe scope. Use event IDs, restricted references, and redacted data. Preserve needed evidence procedurally with tight access controls and minimal appropriate data.

### 12.3. Invalidate or Replace by Credential Type

Actions depend on what was exposed:

- Passwords: evaluate resets and associated sessions per procedure.
- Client secrets/keys: rotate, update consumers, and revoke old material where appropriate.
- Refresh/offline tokens: revoke or terminate associated state per system capabilities.
- Access tokens: account for lifetimes, revocation mechanisms, and how resource servers verify tokens; do not assume deleting a session immediately makes every API reject unexpired tokens.
- Session cookies or action links: invalidate corresponding state via supported mechanisms.
- Issuer private keys: treat as a broad trust-anchor event, coordinating with verifiers and response plans.

Do not trigger system-wide signing key replacement for every single exposed token. Choose actions by credential nature, scope, and risk evidence.

### 12.4. Restrict Access and Handle Copies

Immediately restrict access to exposed data, then delete, mask, or quarantine per each system's capabilities and procedures while preserving needed evidence. Check who may have accessed or exported the data if appropriate audit logs exist.

Deleting one line from a UI does not prove every copy vanished. Document copies that cannot be purged immediately and compensating controls—especially confirming related credentials were revoked or replaced.

### 12.5. Prove Remediation

Rerun canaries across the offending path and related paths. Confirm sensitive data is no longer emitted, old credentials were handled per decision, and log system access controls are appropriate.

Update schemas, tests, and runbooks so the defect is not merely patched manually without lasting safeguards.

## 13. Pre-Production Verification Checklist

- Full requests/responses containing auth data are not logged by default or on errors.
- Headers, bodies, URLs, event details, and representations were checked against real flows.
- Tokens are not used as correlation IDs, metric labels, or trace attributes.
- Log schemas use allowlists and handle external strings safely.
- Filter layers at sources, exporters, and central sinks have clear scopes.
- Test artifacts and support workflows do not capture credentials unintentionally.
- Canary checks with synthetic data exist for success and failure branches.
- Designated owners handle incidents when sensitive data is found in logs.

Good observability explains system behavior without granting extra access to log readers. Recording action type, outcome, independent observability identifiers, and minimal context usually suffices for investigation; credentials belong inside designed authentication flows rather than stored in observability systems.