# Tracking Token Exchange Activity Without Exposing Token Contents

CI/CD pipelines often use identity federation to exchange an authentication token issued by the CI platform for short-lived credentials on a cloud or target service. This mechanism avoids storing long-lived access keys in repositories and runners. However, the token exchange process still requires monitoring: security teams need to know which workload requested access, which system issued the token, which policy was applied, which audience the token was exchanged for, and which resources the post-exchange credentials accessed.

A common mistake is enabling HTTP logging or SDK debug logging and recording raw Authorization headers, JWT assertions, request bodies, or token exchange endpoint responses. Such data can contain bearer tokens, refresh tokens, client assertions, or access tokens usable directly to access systems. A log store inadvertently becomes a second credential store, often readable by far more people and systems than the original secret manager.

The goal of monitoring is recording **authentication events and context**, not storing authentication secrets. Logs must contain enough information to trace principals, workloads, policies, authorization decisions, and subsequent actions, without containing raw tokens, signatures, secrets, or full claim payloads. Achieving that requires allowlist-based log field design, redaction at the source, protecting the entire log pipeline, and testing both success and error paths.

This lesson focuses on tracking token exchange activity in CI/CD pipelines, especially with OIDC and workload identity federation. The principles also apply to STS, OAuth token exchange, service accounts, and other short-lived credential issuance systems.

## Learning Objectives

After this lesson, learners can:

- Describe the token exchange flow from the CI platform through the identity provider or STS to the target service.
- Distinguish loggable event data from tokens, secrets, and claims requiring protection.
- Design allowlist-based log schemas to trace issuer, subject, audience, workload, policy, and outcome.
- Configure redaction in applications, proxies, SDKs, collectors, APMs, and storage systems.
- Correlate token issuance events with resource access activity without using raw tokens as correlation keys.
- Detect anomalous token exchange activity and respond to incidents when tokens or logs are exposed.
- Test to prove tokens do not appear in logs, traces, metrics, reports, or error messages.

## 1. Understanding the Token Exchange Flow and Observation Points

### Common OIDC/workload identity flow

A pipeline may execute the following steps:

1. A CI job is triggered by an event or release request.
2. The CI platform authenticates the workflow and issues a short-lived OIDC assertion or ID token.
3. The job sends the assertion to an identity provider, Security Token Service (STS), or token exchange endpoint of the target service.
4. The target system verifies signature, issuer, audience, lifetime, and claims used in the trust policy.
5. If conditions are valid, the target system issues short-lived credentials with permitted role and scope.
6. The job uses those credentials to read artifacts, write to registries, or deploy services.
7. The target system records audit events for resource operations.

```mermaid
sequenceDiagram
    participant CI as CI platform
    participant Job as Job/Runner
    participant STS as Identity Provider / STS
    participant Cloud as Target service
    participant Log as Audit system

    CI->>Job: Issue OIDC assertion
    Job->>STS: Request token exchange
    STS->>STS: Verify issuer, audience, subject, and policy
    STS-->>Job: Short-lived credential or denial
    STS->>Log: Write filtered token exchange event
    Job->>Cloud: Call API with short-lived credential
    Cloud->>Log: Record principal, resource, and action
    Log->>Log: Correlate events via request/run ID
```

Not every platform has the same number of steps or the same field names. Some CI systems issue ID tokens, some use client assertions or intermediary brokers; some services return session credentials rather than OAuth access tokens. Identify the exact endpoints and actual flow before configuring logging.

### Three event groups to correlate

- **Assertion issuance events:** the CI platform creates a token for a workflow. This event identifies which workload was permitted to request tokens.
- **Token exchange events:** STS or the identity provider accepts or rejects the request, applies which trust policy, and grants which principal/role.
- **Credential usage events:** the target service records which APIs the short-lived principal called, on which resources, and with what outcomes.

A successful token exchange event does not prove all subsequent operations are valid. Similarly, a denied token exchange does not mean there is no suspicious activity; there may be repeated attempts, multiple issuers, or an old credential being used elsewhere. Correlate logs across all three groups for complete investigations.

## 2. Classifying Data Before Logging

### Never log tokens or authentication secrets

Never write the following values to logs, traces, metric labels, artifacts, caches, reports, or notifications:

- JWT assertions, ID tokens, access tokens, refresh tokens, or post-exchange tokens.
- Authorization headers, authentication cookies, or session cookies.
- Client secrets, private keys, shared secrets, signing keys, or static credential values.
- Request bodies containing fields like assertion, subject_token, client_assertion, access_token, refresh_token, or client_secret.
- Token exchange endpoint response bodies if they contain tokens, secrets, or authentication material.
- JWT signatures, secret keys, or sensitive contents encrypted/packaged alongside tokens.

Never log tokens and rely on the logging system to partially mask strings. Never use real tokens as examples in documentation, tickets, screenshots, or test data. If a token has appeared in logs, treat it as a credential incident and follow the incident response procedure.

### Do not log full decoded JWTs

JWTs typically have a header, payload, and signature. Base64URL-decoding the header or payload does not prove a token is valid; nor does decoding make the data safe to log. Payloads can contain subjects, emails, groups, repositories, refs, environments, user details, or internal claims.

Do not log the raw JWT string, and do not log the entire decoded payload. Instead, extract only fields approved and necessary for auditing. Use claims only after the token has been verified through proper procedures; never take data from unverified tokens as a trust basis or surface it on dashboards as a valid identity.

### Fields that can be logged if approved

A token exchange record may include:

| Group | Example fields | Notes |
|---|---|---|
| Event | event_type, timestamp, outcome, reason_code | Use standardized error codes; do not put tokens in error messages |
| Correlation | event_id, request_id, trace_id, workflow_run_id | IDs must be reference identifiers, not credentials |
| Issuer | issuer_id or normalized issuer URL | Record only verified issuers or request source under a separate status |
| Workload | repository_id, workflow_ref, job_name, runner_group | Record only necessary fields; classify sensitivity levels |
| Subject | normalized subject_ref or internal workload ID | Avoid logging claims containing emails, personal names, or unneeded data |
| Audience | audience_id or target service | Do not log the entire token to infer audience |
| Decision | policy_id, role_id, granted_scope, decision | Scopes should be normalized; do not log unfiltered arbitrary requests |
| Lifetime | token_ttl_seconds, issued_at, expires_at | Record only timing metadata, not tokens |
| Source | source_network, client_id, environment | Apply access controls and data policies for internal IPs/identifiers |
| Target system | downstream_session_id, target_service, resource_id | Use reference IDs to link audit events |

Not every field suits every organization. Repositories, branches, IPs, workflow names, and subjects can reveal internal structure or personal data. Define purpose, data classification, retention periods, and authorized readers before adding fields to the schema.

## 3. Designing Logs on the Allowlist Principle

### Log only explicitly defined fields

Allowlist-based design means the logging application outputs only approved fields. Never serialize entire requests, responses, token objects, SDK contexts, or claim maps hoping a filter will catch every secret.

Sample event schema:

```json
{
  "event_type": "workload_token_exchange",
  "event_id": "evt-01JABC123",
  "timestamp": "2026-12-14T10:15:30Z",
  "outcome": "success",
  "issuer_id": "ci-oidc-primary",
  "subject_ref": "repo:payments:environment:production",
  "audience": "cloud-sts",
  "repository_id": "repo-4821",
  "workflow_ref": "payments/.github/workflows/release.yml@refs/heads/main",
  "workflow_run_id": "run-87421",
  "environment": "production",
  "client_id": "ci-workload-broker",
  "policy_id": "trust-prod-release-v4",
  "granted_role": "payments-prod-deployer",
  "granted_scope": ["deploy:payments-api"],
  "token_ttl_seconds": 600,
  "exchange_request_id": "sts-req-9137",
  "downstream_session_id": "session-2278"
}
```

Values in the example are illustrative metadata. The record has no token fields, Authorization headers, signatures, or full JWT payloads. In real environments, keep subject, workflow_ref, and repository_id only when truly required and properly classified.

### Separating request metadata from credentials

When calling a token exchange endpoint, applications often hold a request object containing both metadata and secret fields. Do not pass that entire object to the logger. Construct a new log object containing only allowlisted fields:

```javascript
const auditEvent = {
  event_type: "workload_token_exchange",
  event_id: createEventId(),
  issuer_id: verifiedIssuerId,
  subject_ref: approvedSubjectReference,
  audience: requestedAudience,
  workflow_run_id: workflowRunId,
  policy_id: matchedPolicyId,
  outcome: exchangeSucceeded ? "success" : "denied",
  reason_code: normalizedReasonCode
};

logger.info(auditEvent);
```

This is illustrative pseudocode. Subject, issuer, and policy variables must enter the record only after validation or retrieval from a trusted control plane source. Do not attach request objects, response objects, or token clients to auditEvent merely for debugging convenience.

### Normalizing errors into reason codes

Error messages from libraries, proxies, or endpoints can include full URLs, headers, request bodies, claims, or token fragments. Instead of logging raw exceptions, map them to controlled error codes, for example:

| Reason code | Meaning | Monitoring action |
|---|---|---|
| issuer_not_trusted | Issuer is not in trust policy | Check issuance source and configuration changes |
| audience_mismatch | Audience does not match target service | Check workflow config and token exchange request |
| subject_not_allowed | Subject/ref/workflow does not satisfy policy | Verify repository, branch, and trigger |
| expired_assertion | Assertion expired | Check clocks, execution duration, and retries |
| signature_invalid | Invalid signature | Check issuer, signing keys, and potential tampering |
| policy_denied | Policy denied granting role/scope | Inspect policy_id and filtered request context |
| provider_unavailable | STS or identity provider unresponsive | Monitor service incident; do not lower controls |
| malformed_request | Request failed schema validation | Inspect client and integration configuration |

Preserve error codes and technical info needed for investigation, while stripping tokens, secrets, headers, and sensitive bodies. If raw exceptions must be saved for deep analysis, use a restricted-access incident store with tested filters; by default, never put raw exceptions into shared logs.

## 4. Redaction Across the Entire Log Pipeline

### Redacting data at the source before logs are generated

Redaction at dashboards or log viewers is too late if raw data has already been written to files, sent to collectors, or stored in APMs. Prioritize never creating records containing tokens in the application itself. Then apply additional filtering layers at intermediate points to mitigate misconfigurations or third-party libraries.

Layers to inspect:

1. Applications calling token exchange and SDKs.
2. HTTP client instrumentation and debug logging.
3. Reverse proxies, API gateways, ingress, or service meshes.
4. Runner logs, shell traces, and process diagnostics.
5. OpenTelemetry collectors, log forwarders, and APM agents.
6. SIEMs, data lakes, object storage, and backups.
7. Tickets, alerts, chat notifications, and automated reports.

### Fields to strip or mask

Create a list of sensitive fields covering both standard names and provider-specific variants:

- Headers: Authorization, Proxy-Authorization, Cookie, and Set-Cookie.
- Bodies: assertion, subject_token, client_assertion, client_secret, access_token, refresh_token, id_token, and equivalent credential fields.
- JWTs: full token strings, signatures, and unfiltered payloads.
- URLs: query parameters containing code, token, state, or credential.
- Debug context: request/response objects, environment dumps, SDK request contexts, and exceptions holding sensitive data.

Field names vary across protocols and libraries. Do not rely solely on one regex list. Inspect actual request/response schemas and identify every place a token can appear.

### Avoiding debug logging of bodies and headers

Never enable full HTTP request/response logging in production for token exchange endpoints. If connection debugging is needed, log only method, normalized hostname, path without sensitive queries, status code, latency, and request ID. Never log Authorization headers or bodies.

If an SDK allows wire-level logging, set the lowest necessary log level and verify options to redact headers/bodies. Configurations must be managed as code with automated tests; never rely on manual dashboard toggles.

### Caution with shells and runners

Tokens can leak into logs via:

- Shell tracing or echoing environment variables.
- Command-line arguments captured by process listings or diagnostics.
- Full environment dumps when a job fails.
- Core dumps, crash reports, or debug bundles.
- Temporary files and artifacts uploaded after the job.

Do not pass tokens via command-line arguments when safer input channels exist. Disable shell tracing around credential-handling sections. Never print configuration objects containing tokens. Restrict workspace read permissions and remove temporary files on completion; never upload them as debug artifacts.

## 5. Tracking Without Using Tokens as Correlation Keys

### Using system-issued IDs

The safest way to correlate events is using non-secret IDs issued by each system:

- CI workflow run ID and job ID.
- Identity provider or STS request ID.
- Cloud session ID or principal session name.
- Trace ID and span ID.
- Artifact digest, release ID, and deployment ID.
- Dedicated correlation ID generated per run.

Pass correlation IDs through supported metadata; never embed tokens into session names or tags. Ensure IDs cannot be used as credentials and contain no secret data.

### Linking token exchange with resource activity

A token exchange record can log the granted role and downstream session ID. Cloud audit logs subsequently record which session/principal executed an action. Use session ID, request ID, or principal reference to join the two events.

Investigation chain example:

1. CI run run-87421 starts from a specific commit SHA.
2. The deploy job requests a token exchange with configured issuer and audience.
3. STS creates exchange request sts-req-9137, applies policy trust-prod-release-v4, and grants role payments-prod-deployer.
4. STS attaches session reference session-2278 to the short-lived credentials.
5. Cloud audit logs record that session updating the payments-api service.
6. Deployment records link the change to the verified artifact digest.

These identifiers are examples only. There is no need to store tokens to link events; configure the token-issuing system and target system to log the same session or correlation reference.

### Token fingerprints only as an exceptional choice

In some systems, operations teams may need to detect the same token appearing multiple times. If the provider already supplies a request ID, token ID, or session reference, prefer those identifiers. Never generate a fingerprint from a token using plain SHA-256 and place it in general logs.

If a fingerprint is genuinely required to detect reuse, use HMAC with a dedicated key solely for this purpose, never sharing signing keys or application keys. Store only truncated fingerprints, restrict read access, define retention and correlation scope; never allow fingerprints to be accepted as tokens or credentials. Fingerprinting must undergo separate security review and does not replace avoiding raw token logging.

## 6. Safe Log Schemas and Examples

### Success record

```json
{
  "event_type": "workload_token_exchange",
  "timestamp": "2026-12-14T10:15:30Z",
  "outcome": "success",
  "issuer_id": "ci-oidc-primary",
  "audience": "cloud-sts",
  "subject_ref": "repo:payments:environment:production",
  "workflow_run_id": "run-87421",
  "exchange_request_id": "sts-req-9137",
  "policy_id": "trust-prod-release-v4",
  "granted_role": "payments-prod-deployer",
  "token_ttl_seconds": 600
}
```

The record shows only which workload the system granted permissions to, under which policy, and for how long. It contains neither the token sent to STS nor the token returned by STS.

### Denied record

```json
{
  "event_type": "workload_token_exchange",
  "timestamp": "2026-12-14T10:17:02Z",
  "outcome": "denied",
  "issuer_id": "ci-oidc-primary",
  "audience": "cloud-sts",
  "subject_ref": "repo:payments:ref:refs/heads/feature",
  "workflow_run_id": "run-87433",
  "exchange_request_id": "sts-req-9142",
  "policy_id": "trust-prod-release-v4",
  "reason_code": "subject_not_allowed"
}
```

Denied records help detect workflows or refs failing to satisfy trust policies. If subject contains personal names, emails, or unneeded internal data, replace it with a normalized subject reference or workload ID.

### Credential usage record

```json
{
  "event_type": "cloud_api_call",
  "timestamp": "2026-12-14T10:16:04Z",
  "principal_session_id": "session-2278",
  "workflow_run_id": "run-87421",
  "service": "deployment-api",
  "action": "UpdateService",
  "resource_id": "payments-api-production",
  "outcome": "success",
  "request_id": "cloud-req-5519"
}
```

This record belongs to the target service's audit log. When both workflow_run_id and principal_session_id are present, investigators can connect credential usage to the token exchange without ever reading a token.

## 7. Monitoring Anomalies in Token Exchange Activity

Monitoring should focus on authorization decisions and workload behavior, not on storing credential contents.

### Signals to monitor

- Sudden spikes in successful or denied token exchanges.
- New issuers, issuers outside trusted lists, or issuers changing outside maintenance windows.
- Audiences mismatched with expected services or a workload requesting unusual multiple audiences.
- Subjects, repositories, refs, workflows, or environments failing to match trust policies.
- A build/test job requesting a production deploy role.
- Tokens issued with lifetimes longer than policy or scopes broader than needed.
- The same workload creating abnormally many parallel sessions.
- Token exchanges originating from runner groups, network zones, or times inconsistent with history.
- Short-lived credentials used after a run finishes or from principals/sessions unlinked to a valid run.
- A production role used by a repository or workflow not belonging to an approved owner.

A single signal may reflect a valid operational change. Combine issuer, subject, audience, policy, role, source context, and downstream actions to reduce false positives. For valid changes, update trust policies and baselines through controlled review processes.

### Example alerting logic

| Condition | Severity to review | Action |
|---|---|---|
| Job from feature branch receives production role | High | Deny role issuance and alert owner |
| Audience differs from approved audience | High | Deny exchange, inspect client configuration |
| Repeated denials from same subject in short window | Medium/High | Check misconfiguration or unauthorized access attempts |
| Granted role has scope exceeding policy | High | Block issuance, review trust policy |
| Token session used after run or beyond expected lifetime | High | Check lifetimes, revoke session if supported |
| Exchange volume spikes in a runner group | Medium/High | Check retry loops, compromised runners, or anomalous workflows |
| Exchange succeeds with no downstream activity | Low/Medium | Check halted jobs, over-issued tokens, or missing downstream logs |

Do not create alerts by embedding tokens into queries or sending tokens through ticketing systems. Alerts should contain event ID, request ID, principal reference, reason code, and a link to access-controlled audit records.

## 8. Protecting Logs as a Security Asset

### Access permissions and storage

Token exchange logs contain metadata about repositories, workflows, environments, roles, and deployment activity. Even without tokens, this remains sensitive information. Apply:

- Role-based access control; only teams needing investigation or operations view details.
- Separate log write permissions from pipeline and deployment administration permissions.
- Store in centralized, append-only systems or tamper-evident storage.
- Encrypt in transit and at rest.
- Limit retention periods per audit, legal, and operational requirements.
- Monitor access, exports, and retention policy changes.
- Protect backups and data exports with the same control levels.

Never grant the monitored workload permission to modify or delete its own audit logs. Logs must be shipped outside the runner and target system using separate write credentials.

### Data classification and minimization

Do not put every claim into logs merely because it is available. Evaluate whether full emails, usernames, groups, IPs, branch names, or full repository names are needed. If only workload identification is needed, use repository ID or a normalized subject reference. If detailed investigation is required, restrict full fields to appropriately authorized teams and set retention limits.

Never use tokens, sensitive claims, or secret contents as metric labels. High-cardinality labels also increase costs and can accidentally leak data through dashboards or analytics systems.

### Protecting log transport

- Use TLS and authentication between applications, collectors, and backends.
- Restrict write permissions by workload or runner group.
- Verify collectors do not retain raw request bodies or Authorization headers.
- Verify retry queues, disk buffers, and dead-letter queues do not hold sensitive data.
- Protect exports, snapshots, and log copies.
- Record audit events whenever someone accesses or downloads logs containing privileged metadata.

## 9. Testing Non-Exposure of Tokens

Reading redaction configs is not enough to conclude safety. You must prove it through testing.

### Testing log paths

Create synthetic dummy tokens in a test environment and confirm they do not appear in:

- Application logs.
- HTTP client debug logs.
- Reverse proxy and API gateway access/error logs.
- Runner stdout/stderr and shell traces.
- OpenTelemetry spans, events, and baggage.
- APM error reports and exception tracking.
- SIEM, log archives, object storage, and backups.
- Alerts, tickets, chat notifications, and build reports.

Use dummy tokens with unique search markers; never use production tokens. Test success, denied, timeout, retry, exception, and runner-cancellation cases.

### Testing redaction and allowlists

- Send requests with synthetic Authorization headers and confirm headers do not appear in logs.
- Put synthetic assertion, subject_token, client_secret, and access_token fields into test bodies; confirm they are stripped.
- Trigger exceptions containing sensitive dummy data to test whether the logger serializes exceptions or request contexts.
- Verify shell tracing, environment dumps, and debug mode are disabled in credential-handling jobs.
- Confirm log schemas accept only allowlisted fields; new fields are not logged automatically.
- Inspect collectors, retry buffers, and exports to ensure raw versions are not kept prior to redaction.

### Acceptance criteria

A test passes when:

1. Dummy tokens appear nowhere in any log/trace/metric/artifact.
2. Token exchange events still carry required event ID, request ID, principal reference, audience, policy, outcome, and reason code.
3. Exchanges can be correlated with cloud audit events and workflow runs.
4. Sensitive fields are classified, access-controlled, and have retention applied.
5. Tests are repeatable in CI whenever loggers, SDKs, proxies, or collectors change.

## 10. Incident Response Procedure When Tokens Appear in Logs

If a token or secret is found in logs, do not merely delete the log line from the UI. Records may persist in indexes, archives, backups, APMs, caches, tickets, or exports.

1. **Identify credential type:** assertion, access token, refresh token, client secret, or session token; determine issuer, audience, scope, and lifetime if possible from secure authoritative sources.
2. **Prevent further use:** revoke tokens/sessions if supported by the platform; disable or rotate related long-lived credentials; narrow trust policies if needed.
3. **Restrict log access:** tighten read and export permissions, isolate affected records, and preserve evidence for investigation per procedure.
4. **Determine scope:** locate all copies in collectors, SIEMs, APMs, archives, backups, tickets, and notifications.
5. **Investigate activity:** cross-check request ID, principal, session, and cloud audit logs to determine whether the token was used.
6. **Handle stored data:** purge or mask copies per retention and legal procedures; verify backups and exports as well.
7. **Fix the leak source:** disable raw logging, add allowlists/redaction, and remove sensitive data from exception handlers.
8. **Re-test:** use dummy tokens to prove all log paths are fixed before restoring release flows.
9. **Document the incident:** record timeline, affected credentials, access scope, revocation actions, and preventive measures.

Never paste tokens into tickets or send them via chat for someone else to inspect. Use event IDs, request IDs, and filtered metadata to coordinate remediation.

## 11. Token Exchange Monitoring Review Checklist

- [ ] Documented the flow: assertion -> STS/token exchange -> short-lived credential -> target API.
- [ ] Raw JWTs, assertions, access tokens, refresh tokens, client secrets, signatures, and Authorization headers are never logged.
- [ ] Full requests/responses, JWT payloads, SDK contexts, and raw exceptions are never serialized.
- [ ] Logs are generated via allowlist with event ID, request ID, issuer, subject reference, audience, policy, outcome, and appropriate reason code.
- [ ] Sensitive claims and personal data are minimized, classified, and access-restricted.
- [ ] Redaction occurs at the source and is additionally verified at proxies, collectors, APMs, and backends.
- [ ] Shell tracing, environment dumps, and HTTP body debugging are disabled in credential-handling jobs.
- [ ] Exchange events are correlated with workflow runs, principals/sessions, and cloud audit events via non-secret IDs.
- [ ] Raw tokens or unkeyed token hashes are never used as correlation keys.
- [ ] Logs are encrypted, append-only or tamper-evident, with retention and access auditing.
- [ ] Alerts exist for unusual issuer/audience/subject, overly broad roles/scopes, and anomalous exchange volume.
- [ ] Tested dummy tokens across success, denied, timeout, retry, exception, and cancellation cases.
- [ ] Procedures exist to revoke, contain, investigate, and remediate copies if tokens leak into logs.

Secure token exchange monitoring must answer which workload requested access, which system decided, which policy applied, which principal was granted, and which resources were accessed. Those answers come from verified metadata and linkable audit events. A token is an authentication secret; you do not need to store it to understand or audit pipeline operations.
