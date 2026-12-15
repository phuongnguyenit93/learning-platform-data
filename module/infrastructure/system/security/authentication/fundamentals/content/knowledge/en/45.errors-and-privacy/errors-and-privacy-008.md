# Debug mode: safe diagnostics in authentication systems

> **Chapter:** Error and privacy  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module covers identity verification principles spanning credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity linking, and account recovery. This lesson explains how to supply sufficient diagnostic information to detect and fix authentication failures without exposing credentials, personal data, internal configurations, or details that help attackers bypass controls.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish debug mode, diagnostic logging, audit logging, and production observability.
2. Model the risks of enabling debug mode in authentication services.
3. Identify sensitive data that can surface in errors, logs, traces, dumps, and diagnostic bundles.
4. Design safe error responses for passwords, MFA, passkeys, tokens, sessions, and recovery.
5. Govern debug features using environments, feature flags, authorization, approvals, and expirations.
6. Collect correlation IDs and structured telemetry without recording secrets.
7. Restrict debug endpoints, actuators, heap dumps, thread dumps, and support tooling.
8. Handle production incidents using audited break-glass procedures with automated cleanup.
9. Implement safe Java/Spring configurations and build a debug-mode test matrix.

## 2. What is debug mode?

**Debug mode** is an operating mode or configuration set that increases diagnostic detail to help developers and operators understand system state and root causes of failures. It may enable stack traces, request details, diagnostic endpoints, protocol traces, verbose logging, profiling, or internal inspection tools.

In authentication systems, debugging can help pinpoint why:

- A password verifier failed to match.
- A WebAuthn challenge expired or mismatched origin/RP ID.
- A TOTP code fell outside the allowed time window.
- A JWT failed issuer, audience, signature, or expiry checks.
- A certificate chain was untrusted.
- A session was invalidated or a cookie was omitted.
- An OAuth callback had a mismatched state/nonce.
- A recovery grant expired or was already consumed.

However, the same details that help developers troubleshoot can also help attackers map system internals, enumerate valid accounts, harvest credentials, or bypass trust boundaries.

Therefore, debug mode must have explicit scope, authorized activators, allowlisted data, controlled storage, bounded lifetimes, and clear shutdown procedures. Debugging is never a license to log full requests/responses or expose internal exceptions to users.

## 3. Debug mode, logging, auditing, and observability

| Concept | Purpose | Example |
|---|---|---|
| Debug mode | Temporarily increase controlled diagnostics | Tracing OIDC callback verification steps |
| Application logging | Record application processing state | Authentication handler emits reason code |
| Security auditing | Record evidence of actions and decisions | User registers a new passkey |
| Metrics | Measure counts and trends | MFA failure rate by method |
| Distributed tracing | Follow requests across services | Gateway → IdP → token service |
| Profiling/diagnostic dumps | Troubleshoot performance or process hangs | Thread dump during hung authentication |

Different telemetry types complement each other. Never enable global debug mode merely to capture one audit event or metric. Choose the tool exposing the least sensitive data capable of answering the investigative question.

## 4. Threat model when enabling debug mode

Debug mode expands both the data surface and control surface:

- Error responses can expose stack traces, class names, SQL, file paths, or dependency versions.
- Logs can capture passwords, OTPs, `Authorization` headers, cookies, or tokens.
- Protocol traces can record assertions, authorization codes, SAML responses, or client secrets.
- Diagnostic endpoints can reveal environment variables, configurations, and heap state.
- Heap/thread dumps can hold plaintext secrets resident in memory.
- Debug consoles can permit state modification or command execution.
- Debug flags might be toggled via query parameters, headers, or client-controlled inputs.
- Support bundles might be uploaded to tickets or shared outside trust boundaries.

~~~mermaid
flowchart TD
    A["Authentication failure"] --> B["Operator requests diagnostics"]
    B --> C["Debug scope and approval"]
    C --> D["Collect allowlisted telemetry"]
    D --> E["Redact secrets and minimize PII"]
    E --> F["Restricted diagnostic store"]
    F --> G["Investigate with correlation IDs"]
    G --> H["Expire data and disable debug"]
    X["Attacker / unauthorized insider"] -.-> C
    X -.-> F
    X -.-> D
~~~

Threat models must account for external attackers as well as insiders, vendor support, CI/CD pipelines, log processors, and anyone with read access to observability platforms.

## 5. Principle: debug must fail safe

A secure design should enforce:

1. Debug is disabled by default in production.
2. Clients cannot trigger debug via headers, query parameters, or body fields.
3. Debug flags are controlled solely by a trusted control plane or deployment configuration.
4. Only principals with diagnostic permissions can enable or read diagnostic data.
5. Debug scope is constrained by service, environment, account, or request.
6. Debug settings expire automatically and carry an accountable owner.
7. Collection uses allowlists; never dump whole objects or requests.
8. Secrets are redacted before writing or exporting.
9. Diagnostic stores are access-isolated from application runtimes.
10. Every enable, read, export, and disable action is audited.

If the debug control plane becomes unreachable, production must never fall back into verbose mode. Preserve the current safe state and raise an alert.

## 6. Do not expose authentication error details to users

Public messages should give users helpful next steps without disclosing account existence, credential state, or system internals.

Examples:

| Internal condition | Safer public response |
|---|---|
| Username does not exist | Invalid sign-in credentials |
| Wrong password | Invalid sign-in credentials |
| Account locked | Unable to complete sign-in; use official support channels if needed |
| Recovery email does not exist | If the account is eligible, instructions will be sent |
| MFA code wrong/expired | Unable to verify code; try again or use a supported method |
| Token invalid signature | Invalid or unauthorized request |
| Untrusted certificate chain | Connection not accepted |

Never return distinguishable errors between existing and non-existent usernames on login/recovery endpoints. In certain authenticated workflows, more detailed guidance may be shown once the principal is verified.

### Public errors vs. internal reasons

Separate two layers:

- **Public code/message:** stable, low-detail, free of sensitive information.
- **Internal reason code:** lets operators distinguish causes such as `INVALID_CREDENTIAL`, `CHALLENGE_EXPIRED`, `ISSUER_MISMATCH`, or `SESSION_REVOKED`.

Internal reasons belong strictly in controlled logs and traces. Never include raw exceptions or stack traces in public responses.

## 7. Data that must never enter debug logs

Never log directly:

- Passwords, password reset tokens, or bootstrap passwords.
- OTPs, TOTP seeds, recovery codes, or provisioning URIs.
- Passkey private keys, authenticator private material, or raw attestation data when unnecessary.
- Access tokens, refresh tokens, ID tokens, authorization codes, or SAML assertions.
- Session cookies, CSRF tokens, or `Authorization` headers.
- API keys, client secrets, database passwords, and cloud credentials.
- Private keys, key export material, or decrypted secrets.
- Full request/response bodies whenever schemas can carry authentication data.

Such data frequently leaks through:

- Application logs and exception messages.
- HTTP access logs and reverse proxies.
- Distributed trace/span attributes.
- APM agents and profilers.
- Heap dumps, core dumps, and crash reports.
- Browser consoles and client telemetry.
- CI test output, screenshots, and support bundles.

Never assume logs are safe merely because they reside on a private network. Far more people and systems typically read logs than access secret managers.

## 8. Redaction and data minimization

**Redaction** strips or masks sensitive data before recording. **Data minimization** collects only fields required for diagnostic objectives.

Example:

~~~text
Unsafe:
  Authorization: Bearer eyJ...
  cookie: SESSION=abc123
  username: user@example.test
  otp: 381204

Safer:
  auth_scheme = bearer
  session_ref = sess-ref-7f2a
  subject_ref = user-ref-104
  factor_type = TOTP
  result = DENIED
  reason_code = OTP_WINDOW_INVALID
  request_id = req-91ac
~~~

Principles:

- Use field allowlists instead of logging whole objects and trying to scrub fields afterward.
- Replace raw credentials with opaque references.
- Mask PII per policy, keeping only minimal needed fragments.
- Never place token hashes in metric labels or high-cardinality labels.
- Keep emails, usernames, session IDs, and IPs out of metric labels unless required.
- Inspect nested objects, exception causes, and serialized outputs.
- Redact at the source before data leaves the process.
- Verify redaction using synthetic secret canaries.

Partial masking is not always safe. Even a partially masked email can identify someone in small datasets; use pseudonymous IDs when correlation is the goal.

## 9. Correlation IDs instead of raw credentials

As requests cross gateways, authentication services, token services, and application APIs, operators need to link events across hops.

Use:

- Gateway- or server-generated request IDs.
- Trace IDs/span IDs from tracing systems.
- Authentication transaction IDs.
- Internal non-authenticating session references.
- Non-secret credential IDs or key IDs.
- Policy decision IDs.
- Provider request IDs.

Never use raw session cookies, bearer tokens, OTPs, or authorization codes as correlation keys. Never trust client-supplied correlation IDs blindly; gateways should generate or normalize IDs and enforce uniqueness where needed.

Correlation IDs should contain no PII or guessable patterns. Public responses may return a request ID for users to share with support.

## 10. Debugging password authentication

When password login fails, operators typically need to know which stage rejected the request:

- Request validation.
- Account lookup.
- Rate limiting or abuse control.
- Password hash verification.
- Account status.
- MFA requirement.
- Session creation.

Safe information to record:

- Authentication transaction ID.
- Per-stage outcome as success/denied.
- Password verifier algorithm/profile when investigating migrations.
- Internal reason code.
- Rate-limit bucket reference.
- Pseudonymous account reference.

Never record:

- Entered passwords.
- Full password hashes unless required and controlled, as they enable offline cracking.
- Password reset tokens.
- Secret peppers or KMS keys.

Password hashes are sensitive security data. Even without plaintext, logging hashes widens the attack surface and is unnecessary for routine troubleshooting.

## 11. Debugging MFA, passkeys, and recovery

### TOTP and push

Record factor type, transaction ID, outcome, time window identifier, and reason code. Never log OTPs or TOTP seeds. For push, never log secret challenge payloads or number-matching codes if those codes can authorize approvals.

### Passkeys/WebAuthn

Safe to log:

- Configured RP ID.
- Normalized origin if permitted by policy.
- Challenge reference rather than raw challenges when unnecessary.
- Pseudonymous/reference credential IDs.
- Outcomes of origin, RP ID hash, signature, and user verification checks.
- Attestation format/policy outcomes at required granularity.

Never log private keys, raw assertions, or full `clientDataJSON`/`authenticatorData`/attestation objects without an approved legal or engineering requirement. Those payloads carry device identifiers and metadata.

### Recovery

Record recovery purpose, grant reference, `pending`/`consumed`/`expired` state, and policy decision. Never log recovery links, tokens, or codes, and never enable debug flags to print email/SMS bodies.

## 12. Debugging tokens, OAuth/OIDC, and SAML

Federation flows handle high-value artifacts:

- OAuth authorization codes.
- PKCE verifiers.
- OIDC ID tokens and access/refresh tokens.
- `state` and `nonce` values.
- SAML Responses/Assertions.
- Client secrets and private signing keys.

Never log raw artifacts or turn on production wire logging to troubleshoot callbacks.

Instead, record validation outcomes:

- Configured issuer matched/mismatched.
- Audience matched/mismatched.
- Signature verification outcome and key ID.
- Token expired / not-yet-valid.
- `state`/`nonce` transaction reference matched/mismatched.
- Redirect URI profile matched/mismatched.
- Scope/consent decision.
- Correlation ID provided by the IdP/provider.

To inspect payloads in test environments, use synthetic tokens and identities. Never paste production tokens into issue trackers or chat channels.

## 13. Debugging certificates and mTLS

When TLS handshakes fail, safe logs can include:

- Peer identity reference.
- Normalized certificate issuer/subject/SAN per policy.
- Serial number or certificate fingerprint when needed for correlation.
- Validity outcome.
- Chain validation outcome.
- EKU/key usage outcome.
- Trust anchor/profile ID.
- TLS alert category and handshake phase.

Never export private keys for debugging, and never log keystore contents or keystore passwords. Certificate metadata can also expose workload topology and identities, so restrict read access and retention.

## 14. Debug endpoints and management interfaces

Endpoints such as `health`, `metrics`, `info`, `env`, `config`, `heapdump`, `threaddump`, and `mappings` can leak sensitive internals.

Rules:

- Expose only strictly necessary endpoints.
- Isolate management ports/networks from public application traffic.
- Enforce strong authentication and authorization.
- Never expose `env`, `config`, or `heapdump` publicly.
- Never return environment variables or exploitable secret references.
- Restrict source networks and workload identities.
- Audit every access.
- Prohibit runtime configuration changes via debug endpoints without explicit approval.

Health endpoints should return minimal status such as `UP`/`DOWN` or readiness, omitting connection strings, dependency hosts, detailed versions, and stack traces.

### Spring Boot Actuator

Spring Boot Actuator provides numerous management endpoints. Expose only required endpoints via explicit configuration; never enable all endpoints for convenience.

Restricted configuration example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  endpoint:
    health:
      show-details: never
  server:
    port: 9091
~~~

This is an illustrative example. A dedicated management port alone does not secure endpoints; enforce network policies, authentication/authorization, and TLS, and verify the port is never exposed to the internet. Never expose `env`, `configprops`, `heapdump`, or `threaddump` publicly.

## 15. Debug feature flags and environment-specific configuration

Never use a single global boolean editable by any developer or toggled by client requests.

Feature flag design:

- Default to `false` in production.
- Managed through an authenticated, authorized control plane.
- Scoped by service, instance, environment, or transaction.
- Tagged with owner, reason, ticket/incident ID, and expiry.
- Audited for every enable/disable action and approver.
- Avoid changing global log levels when tracing a single request suffices.
- Include a kill switch to disable immediately if sensitive data appears.

Configuration separation:

| Environment | Debug policy |
|---|---|
| Local development | Verbose logging allowed using synthetic data |
| Automated testing | Controlled tracing with synthetic fixtures |
| Staging | Role-restricted with masked data |
| Production | Disabled by default; enabled briefly per incident with narrow scope |

Never allow local/dev profiles to activate accidentally in production. Validate active profiles, environment variables, and deployment manifests in CI/CD pipelines.

## 16. Debugging a specific request

Rather than enabling service-wide debug logging, enable scoped diagnostic sampling for a single transaction:

1. Operator creates an incident/change reference.
2. Selects target service, environment, and time window.
3. Selects a known request ID or transaction ID.
4. System verifies operator authorization and approval.
5. Collects only allowlisted fields for that request.
6. Diagnostic context expires automatically.
7. Flag changes and bundle reads are audited.
8. Bundles reside in an access-restricted store.

Never let clients send headers like `X-Debug: true` to trigger request body logging. If propagation is needed, gateways must verify an authorized debug grant and attach a signed or protected internal context.

## 17. Stack traces and exception handling

Stack traces aid developers yet do not belong in public responses.

Public responses should contain:

- Stable error code.
- Short guiding message.
- Request/correlation ID.
- Appropriate HTTP status.

Internal logs may contain:

- Exception class.
- Stack trace if permitted by policy.
- Component/stage.
- Sanitized input metadata.
- Correlation ID.
- Reason code.

Before logging exceptions, verify that messages and cause chains contain no URLs with tokens, SQL bind values, credentials, or request bodies. Libraries can embed secrets inside exception messages unexpectedly.

Never return stack traces, SQL statements, file paths, internal hostnames, or dependency versions to clients.

## 18. Diagnostic dumps and support bundles

Heap dumps, core dumps, thread dumps, and support bundles can hold:

- Plaintext secrets in memory.
- Request bodies and response caches.
- Tokens, cookies, or `Authorization` headers.
- PII and business records.
- Environment variables and connection strings.
- Internal hostnames, topologies, and file paths.

Before collecting:

1. Define the diagnostic question and smallest necessary artifact.
2. Check whether thread dumps or metrics can replace heap dumps.
3. Verify approval and operator permissions.
4. Document storage location, encryption, owner, and expiry.
5. Restrict downloads and sharing.
6. Scan/redact using vetted tools.
7. Delete artifacts once purpose/retention ends.

Never email production heap dumps or attach them to public issue trackers. Never upload bundles to unapproved external services.

## 19. Debug mode and privacy

Excessive diagnostic collection can build detailed user behavioral profiles:

- Login timestamps and locations.
- IP/device fingerprints.
- Emails, phone numbers, and usernames.
- Factor enrollment and recovery history.
- Session activity.
- Failed authentication patterns.
- Organization memberships.

Privacy principles:

- Define a specific purpose before collecting.
- Collect the minimum required data.
- Pseudonymize subjects when real identities are unneeded.
- Restrict access by role.
- Enforce retention limits and scheduled deletion.
- Audit exports and reads of diagnostic data.
- Never repurpose debug telemetry without valid basis and notice.
- Avoid personally identifying values in metric labels.

Diagnostic data remains sensitive data. The absence of passwords does not make it harmless.

## 20. Auditing debug activation and usage

Events to record:

- Debug flag enabled/disabled.
- Actor and approver.
- Service/environment/scope.
- Reason/incident reference.
- Start time and expiration.
- Enabled log level or diagnostic category.
- Bundle created/downloaded/exported/deleted.
- Access denials or approval failures.
- Emergency overrides and post-use reviews.

Never log secrets or raw diagnostic bundle contents in audits. Keep audit trails outside the direct control of the operator enabling debug whenever possible.

## 21. Incident response when debug is misconfigured

If debug mode is discovered active outside policy:

1. Identify affected services, instances, start time, and who enabled it.
2. Disable debug or narrow its scope immediately.
3. Determine which data categories were logged or exposed.
4. Inspect logs, traces, dumps, endpoints, and support bundles.
5. If credentials may have leaked, revoke/rotate affected credentials.
6. Revoke diagnostic links or bundle access.
7. Review access logs to identify who read or exported data.
8. Preserve required evidence in a secure investigative store.
9. Purge unneeded copies per incident/retention policy.
10. Fix configuration, add guardrail tests, and document a post-incident review.

Do not simply flip the flag off and close the ticket. If debug captured tokens or secrets, handle it as a credential exposure incident.

## 22. Java/Spring: configuring logging without leaking credentials

Example using profiles to control log levels:

~~~yaml
logging:
  level:
    root: INFO
    org.springframework.security: INFO

---
spring:
  config:
    activate:
      on-profile: local
logging:
  level:
    root: DEBUG
    org.springframework.security: DEBUG
~~~

This illustrates local development configuration. Production deployments must guarantee the `local` profile is never activated. With Spring Security, `DEBUG` logs can expose filter chain internals and request context; verify actual output across your framework and application versions.

Never enable `DEBUG` globally for HTTP client/server wire logging in production because headers and bodies can contain tokens and cookies.

### Sanitized diagnostic event

~~~java
record AuthenticationDiagnostic(
    String requestId,
    String subjectRef,
    String authenticationMethod,
    String stage,
    String result,
    String reasonCode
) {}

AuthenticationDiagnostic diagnostic(
        String requestId,
        String subjectRef,
        String method,
        String stage,
        boolean success,
        String reasonCode) {
    return new AuthenticationDiagnostic(
        requestId,
        subjectRef,
        method,
        stage,
        success ? "SUCCESS" : "DENIED",
        reasonCode
    );
}
~~~

This DTO holds only allowlisted metadata. Never add passwords, OTPs, tokens, cookies, or raw requests to events. Subject references should be pseudonymous or opaque when logs do not require direct user identification.

### Public error response

~~~java
record ApiError(
    String code,
    String message,
    String requestId
) {}

ApiError authenticationFailure(String requestId) {
    return new ApiError(
        "AUTHENTICATION_FAILED",
        "Unable to verify sign-in credentials.",
        requestId
    );
}
~~~

Internal logs retain specific reason codes under access controls; public responses avoid distinguishing existing accounts, wrong passwords, or locked accounts whenever doing so introduces an account enumeration risk.

## 23. Debug-mode test matrix

| Test | Expected result |
|---|---|
| Default production startup | Debug disabled |
| Client sends debug request header | Debug configuration unchanged |
| Client adds debug query parameter | Log level and response detail unchanged |
| Unauthorized operator attempts to enable debug | Denied and audited |
| Debug grant expires | Automatically disabled |
| Per-request debug enabled | Does not bleed into other requests |
| Failed password login | Password and password hash not logged |
| Failed TOTP | OTP and seed not logged |
| Failed WebAuthn | Private material and unneeded raw assertions not logged |
| OAuth callback error | Code, state, nonce, token, and PKCE verifier not logged |
| Failed JWT validation | Only allowlisted reason codes/metadata logged |
| TLS/mTLS handshake failure | Private keys and keystore passwords not exported |
| HTTP wire logging enabled | Secret scanner flags tokens/cookies; production guard blocks |
| Exception message contains token | Redaction keeps token out of logs/responses |
| Actuator `env`/`config`/`heapdump` called publicly | Not exposed or blocked by auth/network policy |
| Health endpoint | Returns minimal status only |
| Heap dump requested | Requires approval, restricted storage, expiry, and audit |
| Diagnostic bundle export | Downloader authenticated; permission and purpose audited |
| Debug flag toggled outside change window | Alert/incident triggered |
| Log sink unavailable | Never falls back to verbose mode or silently drops audits |
| Diagnostic data past retention | Deleted/archived per retention policy |
| Debug mode disabled | No active diagnostic scopes remain past expiry |
| Secret canary in request fixture | Absent from logs, traces, metrics, and bundles |
| Subject ID placed in metric label | Test flags high-cardinality/PII label |
| Local profile in production | Deployment guard rejects |

Test startup configurations, runtime feature flags, management endpoints, and actual telemetry outputs. Do not merely check HTTP 200/401 status codes; scan logs, traces, and bundles using synthetic secret canaries.

## 24. Scenario analysis

### Scenario A: enabling Spring Security DEBUG in production

An operator raises the log level to troubleshoot login failures. Logs begin capturing broader request details and filter chain internals than intended.

**Analysis:** `DEBUG` exposes sensitive context. Narrow scope to specific components/requests, inspect outputs, redact prior to sinks, set an expiry, and audit the operator. Never enable global HTTP wire logging.

### Scenario B: stack trace discloses account existence

A recovery endpoint returns different errors when an email does not exist versus when the account is locked.

**Analysis:** Public responses create an account enumeration oracle. Use uniform generic responses and keep internal reason codes inside controlled logs.

### Scenario C: support bundle contains a refresh token

Support staff collect a diagnostic bundle and attach it to a ticket for another team. The bundle contains an `Authorization` header.

**Analysis:** Treat as a credential exposure incident. Revoke affected tokens/sessions, restrict ticket access, delete unnecessary copies, and fix allowlists/redaction at the source.

### Scenario D: public Actuator env endpoint

An application exposes the `env` endpoint to ease deployment verification, leaking configuration variables and secret references.

**Analysis:** The management endpoint crossed a trust boundary. Disable exposure, restrict management networks, enforce authorization, audit accesses, and verify what was read.

### Scenario E: client-controlled debug flag

An application reads an `X-Debug` header and enables verbose logging for that request.

**Analysis:** Clients have no authority over diagnostic policy. Only a trusted control plane issues scoped, approved, time-bounded debug grants; gateways must strip client-supplied debug headers.

## 25. Design and operations checklist

Before deploying debug capabilities, verify:

1. What specific diagnostic question is being answered and what minimal telemetry answers it?
2. Is debug disabled by default in production?
3. Who is authorized to enable, read, and export diagnostic data?
4. Do feature flags enforce scope, owner, reason, approval, and expiration?
5. Can clients influence debug behavior via headers, queries, or request bodies?
6. Do error responses prevent account enumeration and omit stack traces?
7. Do logs and traces enforce allowlists and source-level redaction?
8. Are passwords, OTPs, tokens, cookies, private keys, and recovery codes blocked from telemetry?
9. Are Actuator/management endpoints protected by network isolation and authorization?
10. How are heap/thread dumps and support bundles protected, encrypted, audited, and deleted?
11. Do correlation IDs support investigation without relying on raw credentials?
12. Are debug enable/disable/export audit logs isolated from operator tampering?
13. Do audit/log sink failures have clear semantics and alerting?
14. Is there a credential revocation/rotation playbook if debug exposes secrets?
15. Are secret canaries tested across logs, traces, metrics, dumps, and bundles?

## 26. Key takeaways

- **Debug mode is a sensitive privilege.** Keep it disabled by default in production and enable it only with explicit scope, approval, owner, and expiration.
- **Debugging is not permission to log everything.** Collect strictly via allowlists and data minimization.
- **Never log credentials.** Passwords, OTPs, tokens, cookies, recovery codes, and private keys must be excluded from telemetry.
- **Separate public errors from internal reasons.** Never turn error responses into account or configuration enumeration tools.
- **Replace raw tokens with correlation IDs.** Investigate using safe request, trace, and transaction references.
- **Actuators, heap dumps, and support bundles are sensitive surfaces.** Restrict network access, authorization, exports, and retention.
- **Clients must never control debug flags.** Use a trusted control plane and audit every change.
- **Protect debug audit integrity.** Operators enabling debug should not be able to erase evidence.
- **If secrets may have leaked, treat it as a credential incident.** Revoke/rotate credentials and track down copied data.
- **Test actual telemetry outputs.** Secret canaries catch unexpected sensitive data leakage.

Safe debug mode lets operations teams diagnose authentication failures without turning logs, traces, management endpoints, or support bundles into credential leak paths. Restricted activation privileges, minimal collection, source redaction, independent auditing, and automatic expiration balance diagnosability with identity and privacy protection.
