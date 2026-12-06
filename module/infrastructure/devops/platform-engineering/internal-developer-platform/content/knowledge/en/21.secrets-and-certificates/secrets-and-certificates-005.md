# Redacting Sensitive Data in Logs, Execution Step Outputs, and Error Messages

## 1. Why Does Sensitive Data Commonly Leak Through Observability?

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product enabling developers to self-create services, provision resources, and deploy along standardized paths (*golden paths*). The service catalog, software templates, self-service APIs, secret managers, pipelines, and observability systems must coordinate so developers understand what is happening and fix errors without waiting on the platform team for every action.

A golden path creating **orders-api** and staging PostgreSQL may run through many steps: receiving the request, checking policy, creating a repository, provisioning resources, registering a secret binding, building, deploying, and verifying connectivity. When a step fails, users and on-call teams need to know:

- Which step failed and when?
- Which service and environment does the request belong to?
- Did it fail due to permissions, quota, network, provider, or application config?
- Who is the owner and what needs to happen next?
- Which request ID or correlation ID can be used to investigate further?

Answering those questions requires **logs, step outputs, exceptions, traces, metrics, and notifications**. Yet those exact channels easily record:

- Passwords, API tokens, OAuth access/refresh tokens, session cookies.
- TLS/mTLS private keys, signing keys, and keystore passwords.
- Authorization headers, signed URLs, database connection strings.
- Raw requests/responses from secret managers or cloud providers.
- Environment variables, command lines, stack traces, and workflow payloads.
- Personal data or sensitive internal information unnecessary for diagnostics.

If a system logs entire requests/responses to "debug more easily," it creates a **second secret store** inside log aggregators, APMs, event buses, task histories, or notification emails. Those places usually have far broader audiences and different retention than a secret manager.

**The goal is not masking everything with asterisks after storage. The goal is recording only necessary data, stripping or transforming sensitive values before dissemination, and verifying every output.**

### Learning Objectives

After this lesson, learners can:

1. Distinguish **redaction, masking, tokenization, hashing, and encryption** in logging.
2. Design structured logs using allowlists and data classification.
3. Redact sensitive data across step execution outputs, workflow history, CI/CD, and API errors.
4. Control exceptions, stack traces, tracing attributes, metric labels, and notifications.
5. Recognize the limits of regex/masking patterns and avoid a false sense of security.
6. Design logs/audits useful for investigation without holding secret values.
7. Write tests with synthetic markers proving sensitive data never leaks across channels.
8. Respond per incident procedures when logs or outputs are discovered holding credentials.

## 2. Classifying Data Before Writing It

You cannot decide whether to log a field based solely on its variable name. Determine whether the data could **help someone authenticate, gain access, impersonate, infer sensitive topology, or identify individuals**.

### 2.1. Data Categories and Handling

| Category | Examples | Default Logging Treatment |
| --- | --- | --- |
| **Secret value** | Password, API key, access/refresh token, webhook secret | Never log; strip at source |
| **Private key / key material** | TLS private key, SSH key, signing key, encryption key | Never log; never dump memory/config |
| **Credential-bearing string** | URL with user/password, signed URL, Authorization header | Remove or replace with safe metadata |
| **Session data** | Cookie, privileged session ID, CSRF/session token | Never log values; log only necessary events/decisions |
| **Provider response** | JSON from secret manager holding credentials | Never log raw responses; map to allowlist |
| **Personal/sensitive data** | Email, phone number, customer identifiers, sensitive business payloads | Minimize, pseudonymize, or restrict access |
| **Operational metadata** | Service ID, environment, stage, result, duration | Log per scope and classification |
| **Correlation identifiers** | Request ID, trace ID, operation ID | Log when needed; never use as bearer credentials |
| **Public certificate metadata** | Issuer, expiry, fingerprint, SAN | May be topology-sensitive; restrict by permission |
| **Non-sensitive configuration** | Retry count, profile, port, non-sensitive feature flag | Log if useful for diagnostics |

### 2.2. Not Only "Password" Is a Secret

These fields can be sensitive even without "password" in their names:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- `access_token`, `refresh_token`, `client_secret`, `api_key`, `private_key`.
- `connection_uri`, `jdbc_url`, `database_dsn`, `signed_url`.
- `X-Api-Key`, `X-Amz-Security-Token`, or similar provider headers.
- Query strings with tokens, reset codes, or signed parameters.
- PEM/PFX/PKCS#12 bundles containing private keys, keystore files, and keystore passwords.
- Raw JWTs: claims can reveal identity, tenants, and roles; tokens also work as bearer credentials.

Do not rely on a static keyword blocklist. A **connection string** can hold a password; an endpoint field can hold userinfo or query tokens. Classify by **data structure and semantics**, not just field names.

### 2.3. Metadata May Also Need Restriction

Even after stripping secret values, logs can expose:

- Sensitive service, account, tenant, namespace, and internal host names.
- Physical paths to secrets or secret manager hierarchy.
- Internal SANs/hostnames inside certificates.
- System relationships and access patterns.
- User counts, resource counts, or business activity.

Therefore, **not all metadata is internally public**. Logs need classification, access controls, and proportional retention; developer dashboards may show fewer fields than security audits.

### 2.4. A Simple Pre-Logging Check

Before adding a field to logs, ask:

1. Which troubleshooting decision does this field inform?
2. Can it be replaced by a status/reason code or safe ID?
3. Who needs to view it and for how long?
4. If copied into a ticket or export, what is the consequence?
5. Has the source filtered the data before serializers/loggers receive it?

If you cannot state its diagnostic purpose, **do not log that field**.

## 3. Distinguishing Redaction, Masking, Tokenization, Hashing, and Encryption

These terms are often conflated, yet they solve distinct problems.

| Technique | What Happens to Data | Recover Original Value? | When to Use |
| --- | --- | --- | --- |
| **Redaction** | Removes sensitive fields or content from output | No, not from redacted output | Logs, errors, notifications, audits |
| **Masking** | Replaces part or all of a value with masking characters | Usually no without stored mapping; unmasked part may still leak | Controlled display when recognition is truly needed |
| **Tokenization** | Substitutes a surrogate token; mapping stored separately | Yes, via protected mapping system | Integrations needing stable refs without transmitting originals |
| **Hashing** | Generates a one-way digest | Not directly, though low-entropy inputs can be guessed | Comparisons/deduplication after risk assessment |
| **Encryption** | Transforms plaintext to ciphertext using a key | Yes, with key and decrypt permission | Protecting data at rest/in transit when readability must be preserved |

### 3.1. Redaction: The Default Choice for Secret Values

For passwords, tokens, and private keys, the right choice is usually **omitting the field entirely**:

~~~json
{
  "service_id": "orders-api",
  "stage": "verify_database_access",
  "result": "failed",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED"
}
~~~

Instead of logging:

~~~json
{
  "service_id": "orders-api",
  "database_password": "FAKE_SECRET_DO_NOT_LOG",
  "error": "authentication failed"
}
~~~

This example uses a dummy placeholder, not a credential. When log consumers need to know whether a secret is configured, record **binding status** or `credential_present: true`, never the value.

### 3.2. Masking Is Not Always Safe

Partial masking may suit a permissible identifier:

~~~text
account_ref=acct_******42
~~~

Yet never apply it by default to tokens or passwords:

~~~text
access_token=eyJhbGci...********
~~~

The remaining prefix can reveal JWT structure, claims, or still enable abuse if mis-masked. For credentials, **full redaction** is far safer.

### 3.3. Tokenization: Surrogate Tokens Also Need Management

When a system must correlate events about an entity without logging raw values, tokenization can help. However:

- Surrogate tokens must never carry bearer authentication authority.
- Token ↔ original mappings must sit in a separately secured system.
- Never generate predictable or easily reversible tokens.
- Evaluate whether linking multiple logs leaks behavior or identities.
- Do not use tokenization instead of redaction if the original value never needs recovery.

### 3.4. Hashing: Beware Low-Entropy Inputs

Hashing emails, usernames, phone numbers, or short strings does not mean anonymization. If the input space is guessable, log viewers can run dictionary/brute-force attacks. Fixed salts or unkeyed hashes also allow cross-system correlation.

If fingerprinting is needed for deduplication, assess inputs, entropy, linkability, and access rights. For secret values, **never log hashes of secrets**; use non-authenticating binding/version IDs instead.

### 3.5. Encryption Protects Storage, Not Data Minimization

Encrypting logs at rest or in transit matters, yet authorized log readers receive decrypted views. Once plaintext secrets enter logs, encryption at rest does not protect against authorized read roles, exports, or downstream integrations.

**Priority order:** do not collect unneeded data → redact at source → restrict permissions and retention → protect transport/storage. Never cite encryption as justification to log raw credentials.

## 4. Structured Logging: Allowlists First, Never Log Arbitrary Objects

Structured logs aid filtering, querying, and alerting. Yet if code dumps entire request/response objects, structured logging merely **indexes secrets more cleanly**.

### 4.1. Allowlist-Driven Schema Design

An appropriate log event for binding setup:

~~~json
{
  "timestamp": "2026-11-20T10:12:00Z",
  "level": "INFO",
  "event_name": "secret_binding_configured",
  "service_id": "orders-api",
  "environment": "staging",
  "workflow_id": "wf-orders-192",
  "operation_id": "op-bind-83",
  "stage": "configure_secret_binding",
  "result": "success",
  "duration_ms": 842,
  "policy_version": "staging-standard-v2",
  "correlation_id": "trace-8d10"
}
~~~

This schema captures diagnostic metadata with zero credentials. Identifiers and policy metadata still require organization-appropriate access controls.

### 4.2. Never Serialize Raw Request/Response Objects

**Anti-pattern:**

~~~javascript
logger.info("Provision request", { request });
logger.debug("Provider response", { response });
logger.error("Provision failed", { error, config, env: process.env });
~~~

Those objects may carry passwords, tokens, connection URLs, headers, private keys, raw provider responses, or environment variables. A generic logger cannot reliably know the semantics of every nested field.

**Better approach:** build an explicit log projection:

~~~javascript
logger.info("Provision request accepted", {
  serviceId: request.serviceId,
  environment: request.environment,
  profile: request.profile,
  operationId: operation.id,
  result: "accepted"
});
~~~

This is illustrative code. In production, ensure selected fields are validated so callers cannot inject plaintext into `serviceId`, `profile`, or metadata fields.

### 4.3. Allowlist Schemas Need Versions and Owners

Every event type should define:

- Stable `event_name` clearly stating purpose.
- `schema_version` for contract evolution.
- Permitted fields and data classification.
- Accountable owner when adding fields.
- Redaction rules and automated tests.
- Intended retention and audience.

Do not allow developers to add freeform `debug_payload` or `extra` fields to production events without review. Freeform fields undermine allowlists and expose secrets whenever a service's payload changes.

### 4.4. Separating Application Logs from Security Audits

| Log Type | Question Answered | Appropriate Contents |
| --- | --- | --- |
| **Application log** | Which step failed and why? | Stage, result, reason code, duration |
| **Workflow log** | What state is the operation in? | Case ID, operation ID, transitions |
| **Security audit** | Who performed which action on which resource? | Principal, action, resource ref, policy decision, timestamp |
| **Access log** | Which endpoints were called and how did they respond? | Method, route template, status, duration; no raw tokens/query secrets |
| **Debug log** | What extra info is truly needed to investigate? | Selected fields, enabled only within tight scope/time limits |

Audit events need richer context than application logs yet still **never record secret values**. Never collapse everything into one "log everything" blob.

## 5. Redacting Execution Step Outputs

An IDP workflow comprises multiple steps, each with inputs and outputs. If a credential-issuing step returns a raw provider response, the workflow engine may serialize that entire object into **workflow state, retry queues, task details, or event history**. Control **step contracts**, not just final logs.

### 5.1. Outputs Must Describe Outcomes, Never Carry Credentials

**Anti-pattern** — provider returns login credentials and workflow saves raw response:

~~~json
{
  "step": "create_database_user",
  "provider_response": {
    "username": "orders_app",
    "password": "FAKE_VALUE_MUST_NOT_BE_PERSISTED",
    "connection_url": "postgresql://orders_app:FAKE_VALUE@db.invalid/orders"
  },
  "next_step": "write_catalog_entry"
}
~~~

This is an illustrative dummy payload, not a credential. If the workflow engine persists step outputs, these values survive in history, backups, event replays, and support pages.

**Better output:**

~~~json
{
  "step": "create_database_user",
  "operation_id": "op-db-user-91",
  "resource_ref": "database-orders-staging",
  "binding_id": "sb-orders-db-staging",
  "state": "credential_configured",
  "next_step": "verify_workload_access"
}
~~~

The workflow holds **operation ID, binding ID, status, and next step**. The credential transfers inside a controlled boundary to the secret manager or runtime integration without ever becoming a persisted step return value.

### 5.2. Projection Must Happen Before Persistence

A common architectural flaw:

1. Worker receives raw provider response.
2. Workflow engine serializes raw object to state.
3. API reads state and masks the password before returning to UI.

The UI hides the password, yet **backend history already persisted plaintext**. The right approach projects responses onto an allowlist **right at the adapter or boundary before returning output to the workflow engine**. Also inspect adapter logs, parsing-error exceptions, and retry payloads.

### 5.3. Step Contracts Should Declare Sensitive Boundaries

~~~yaml
# Illustrative step contract description.
step_name: provision_database_credential
input:
  allowed:
    - service_id
    - environment
    - database_resource_ref
    - credential_purpose
    - consumer_identity_ref
  forbidden:
    - raw_password
    - access_token
    - private_key
output:
  allowed:
    - operation_id
    - binding_id
    - state
    - reason_code
    - correlation_id
  forbidden:
    - provider_raw_response
    - secret_value
    - credentialed_connection_url
persistence:
  workflow_state: metadata_only
  logs: allowlisted_fields
~~~

This schema is a conceptual contract. Real systems must enforce it via type/schema validation, serializers, and tests—not just documentation.

### 5.4. Retries and Dead-Letter Queues

When a step fails:

- Never store raw inputs/outputs containing secrets in retry payloads.
- Use operation IDs and idempotency keys to check what the backend did.
- Reconcile state before re-invoking create/rotate operations.
- To resume, retrieve credentials via an authorized path under current policy; never replay old secrets from history.
- Dead-letter queues must hold only metadata needed for investigation.
- Restrict who can read or replay task history.

**You cannot mask the UI and assume retry queues are safe.** Queues, event stores, and backups are independent data stores that must be verified.

## 6. Exceptions and Stack Traces: Keep Root Causes, Strip Sensitive Data

Exceptions originate in HTTP clients, database drivers, cloud SDKs, auth libraries, and parsers. Error details can contain URLs, headers, SQL, request bodies, or config objects. Logging raw exceptions to production logs routinely leaks credentials.

### 6.1. Common Leakage Sources

| Exception Source | Data That Can Appear |
| --- | --- |
| HTTP client | Request URL, query string, Authorization header, response body |
| Database driver | JDBC/DSN, username, connection properties, SQL parameters |
| OAuth/auth SDK | Token endpoint response, client assertion, raw token |
| Secret manager SDK | Provider response holding secret values or lease material |
| TLS/PKI library | Keystore path, alias, certificate details, private-key metadata |
| Shell/process runner | Full command, arguments, environment, and stdout/stderr |
| Template renderer | Input parameters, rendered file, or raw context |
| Serialization/parser | Entire payload when parsing fails |

### 6.2. Never Log Raw Exception Objects Blindly

**Anti-pattern:**

~~~javascript
try {
  await provisionDatabase(request);
} catch (error) {
  logger.error("Provision failed", { error });
  throw error;
}
~~~

Depending on the library, `error` may carry config/request/response objects or cause chains holding raw data. Stack traces can also include arguments, file paths, and sensitive details.

**Better approach:** map errors to a classified model:

~~~javascript
try {
  await provisionDatabase(request);
} catch (error) {
  const safeError = classifyProvisionError(error);
  logger.error("Provision failed", {
    event_name: "database_provision_failed",
    operation_id: request.operationId,
    reason_code: safeError.reasonCode,
    retryable: safeError.retryable,
    correlation_id: request.correlationId
  });
  throw new PublicWorkflowError(safeError.publicMessage, {
    code: safeError.reasonCode,
    correlationId: request.correlationId
  });
}
~~~

This is illustrative; `classifyProvisionError` must be tailored per provider and never copy raw messages into `reasonCode`. Never assume a single generic regex can safely redact every exception.

### 6.3. Classifying Errors into Stable Reason Codes

| Reason Code | Meaning | Remediation Guidance |
| --- | --- | --- |
| `AUTHENTICATION_FAILED` | Caller identity or credential invalid | Check identity, token issuer, audience, and expiry |
| `AUTHORIZATION_DENIED` | Principal lacks matching action/resource access | Check ownership, scope, and policy |
| `QUOTA_EXCEEDED` | Permitted quota exceeded | Adjust profile or request increase per process |
| `RESOURCE_NOT_FOUND` | Resource missing or caller unauthorized to see it | Check scope; avoid exposing sensitive existence |
| `PROVIDER_UNAVAILABLE` | Backend unavailable | Retry/backoff/reconcile per contract |
| `PROVIDER_RATE_LIMITED` | Provider throttled request | Backoff and watch queue |
| `INVALID_CONFIGURATION` | Invalid input/config | Fix specific field without dumping raw config |
| `SECRET_BINDING_MISSING` | Workload lacks valid binding | Create binding via self-service API |
| `WORKLOAD_IDENTITY_NOT_AUTHORIZED` | Runtime identity lacks read permission | Check ServiceAccount/identity binding/policy |
| `CERTIFICATE_VALIDATION_FAILED` | Certificate/chain/hostname failed validation | Check issuer, SAN, trust, and validity |
| `ROTATION_INCOMPLETE` | Not all consumers verified | Continue verification or recover |
| `INTERNAL_ERROR` | Unclassified error | Use correlation ID to investigate in authorized system |

Reason codes should be stable and exclude dynamic values like passwords, raw URLs, or provider messages. Developer-facing messages can explain **next actions** without exposing internal details.

### 6.4. Confining Stack Traces to Necessary Boundaries

Platform/SRE teams may need stack traces to investigate, yet:

- Send them only to systems with appropriate permissions and retention.
- Filter exception fields, cause chains, and request contexts before recording.
- Never return full stack traces to browsers or notification emails.
- When deep debugging is necessary, use temporary scoped controls rather than enabling raw logging system-wide.
- Test with synthetic marker errors to prove serializers drop markers.

Do not strip every stack trace mechanically if technical frames are essential evidence; **retain useful technical detail after stripping unneeded data**.

## 7. Designing Developer-Facing Error Messages

Error messages are product UI. Good errors state **what happened, impact, what the user can do, and who supports it**. They never need passwords, tokens, provider responses, or raw stack traces in the interface.

### 7.1. Structure of an Actionable Message

A message should provide:

1. **Summary:** concise description in user language.
2. **Stage:** which journey step failed.
3. **Impact:** what remains unfinished or affected.
4. **Reason code:** stable, searchable error code.
5. **Next action:** valid fix or condition to wait for.
6. **Owner/support:** accountable team.
7. **Correlation ID:** ID for support to inspect authorized details.

### 7.2. Poor vs. Better Error Messages

**Poor:**

> Failed to connect. Full config: jdbc:postgresql://db.internal/orders?user=orders&password=FAKE_VALUE. Provider response: authentication failed...

**Better:**

> **Staging PostgreSQL connection could not be verified.** The workload identity for `orders-api` is not yet authorized for binding `database-write`. Check the service account and binding policy, or share request ID **req-4812** with `platform-runtime`. Error: `WORKLOAD_IDENTITY_NOT_AUTHORIZED`.

Dummy values are used here. The second message explains an actionable cause without displaying passwords, connection strings, or raw provider responses.

### 7.3. Authorizing Error Detail Levels

| Viewer | Appropriate Detail |
| --- | --- |
| Requesting developer | Stage, state, reason code, next step, and correlation ID |
| Service owner | Binding/service scope, consumer impact, and support owner |
| Platform operator | Provider status, policy decision, event timeline, and filtered traces |
| Security/IAM | Scoped principal/action/resource, policy version, and audit |
| User unauthorized to know resource exists | Minimal message without confirming sensitive resource existence |

Never send the same raw error to every role. **Hiding UI fields never replaces API authorization**; the backend must return only the projection permitted for the caller.

### 7.4. Never Pass Through Internal Provider Errors Verbatim

Provider messages can contain:

- Full secret paths or tenant/account identifiers.
- Internal endpoints and resource names.
- Headers/tokens or query parameters.
- Serialized request bodies.
- Internal hostnames, stack traces, and configuration.

Adapters should map provider errors to **reason codes and safe details**. When operators need raw diagnostics, provide them via dedicated, access-controlled, redacted logs/audits—never via public IDP APIs.

## 8. HTTP Access Logs and API Responses

API gateways, reverse proxies, web servers, and frameworks automatically emit access logs. An app with clean structured logging still leaks secrets if its gateway logs URL query strings containing tokens.

### 8.1. HTTP Request/Response Parts to Inspect

| Element | Risk | Handling |
| --- | --- | --- |
| `Authorization` header | Bearer tokens, Basic credentials | Never log values |
| `Cookie`/`Set-Cookie` | Session cookies | Strip or log only presence boolean |
| Query string | Signed URLs, tokens, reset codes | Log route template instead of raw query |
| Request body | Passwords, client secrets, private keys | Never log raw body; schema projection |
| Response body | Provider returns credential | Never log raw response |
| URL userinfo | Username/password in URL | Never log full URL; strip userinfo |
| Custom headers | `X-Api-Key` or internal tokens | Allowlist permitted headers |
| Exception details | Request/response dumps | Map to reason codes and safe messages |

### 8.2. Route Templates Instead of Raw URLs

Instead of:

~~~text
GET /v1/secrets/orders?access_token=FAKE_TOKEN_VALUE
~~~

Log:

~~~json
{
  "method": "GET",
  "route": "/v1/secrets/{binding_id}",
  "status_code": 403,
  "duration_ms": 14,
  "reason_code": "AUTHORIZATION_DENIED",
  "correlation_id": "trace-98c1"
}
~~~

Never log raw query strings if endpoints may receive tokens or signed parameters. Check route templates as well so sensitive IDs are not embedded verbatim in paths.

### 8.3. API Responses Must Be Safe by Design

Status response:

~~~json
{
  "request_id": "req-4812",
  "state": "blocked",
  "stage": "verify_workload_identity",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED",
  "message": "Workload identity is not yet authorized for this binding in this environment.",
  "next_action": "review_binding_policy",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-98c1"
}
~~~

This is a hypothetical response. It contains no raw tokens, passwords, private keys, provider paths, or stack traces. APIs must authorize callers before returning even metadata such as binding IDs, service owners, or production status.

### 8.4. Keep Secrets Out of URLs

URLs are recorded by browser history, proxies, CDNs, web servers, analytics, and `Referer` headers. Never use query parameters to pass access tokens, passwords, or signed credentials when safer options exist. If a provider issues a signed download URL, treat it as a **time-bounded credential** and restrict logging, referrers, sharing, and retention.

### 8.5. Error Responses Must Not Over-Disclose Internals

User responses should explain what users can act on without disclosing:

- Resource existence in other tenants.
- Secret paths/physical locators.
- Privileged role names or other teams' policy details.
- Internal hostnames/backends and topology.
- Raw SQL, request bodies, or stack traces.

Unauthorized callers get minimal responses, while authorized owners/operators inspect **filtered details** through dedicated channels.

## 9. Distributed Tracing and OpenTelemetry

Distributed tracing follows requests across portal, IDP API, workflow engine, secret manager, provisioning providers, and runtime. Yet traces hold spans, attributes, events, and baggage; attaching entire request contexts sends secrets straight into APM backends.

### 9.1. Span Attributes Should Be Purposeful

Useful attributes:

- Operation name and service name.
- Stage, status, duration, and retry count.
- Resource type or coarse profile.
- Standardized reason code.
- Correlation/trace ID.
- Environment at the necessary level.

Exclude from spans:

- Authorization headers, cookies, raw JWTs.
- Secret-bearing request/response bodies.
- Full database URLs or signed URLs.
- Private keys/key-containing certificate bundles.
- Provider raw errors containing credentials.
- Raw command/environment dumps.

### 9.2. Safe Span Event Example

~~~json
{
  "name": "secret_binding.verify",
  "trace_id": "trace-98c1",
  "span_id": "span-verify-14",
  "attributes": {
    "idp.service": "orders-api",
    "deployment.environment": "staging",
    "secret.purpose": "database-write",
    "workflow.stage": "verify_workload_access",
    "operation.result": "denied",
    "error.reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED"
  }
}
~~~

This is a metadata-only example. Service, purpose, and environment attributes still require classification and access review. Avoid attaching granular binding IDs to every span if that drives high cardinality or exposes sensitive relationships.

### 9.3. Baggage Is Not a Secret Transport

OpenTelemetry baggage propagates across multiple services. Never put bearer tokens, passwords, private keys, session cookies, or unneeded personal data into baggage. A value added at request ingress can land in every downstream span/log if instrumentation auto-copies it.

Propagate only **correlation IDs and approved metadata** using allowlists, and verify exporters. Never assume baggage is safe just because it is hidden in the app UI.

### 9.4. Auto-Instrumentation Requires Configuration

HTTP/database instrumentation can automatically capture:

- URLs, query parameters, and request headers.
- SQL statements and bind parameters.
- Exception messages.
- Peer/service attributes and network metadata.

Configure **header/query sanitization, attribute allowlists, SQL parameter policies, and exception filtering** matching your SDK/exporter version. Verify at both collectors and backends; never trust one masking flag without testing final output.

## 10. Metrics and Labels: Keeping Secrets Out of Broadly Exposed Data

Metrics are retained long-term, aggregated, and broadly visible. High-cardinality label values also inflate **cardinality**, cost, and operational load.

### 10.1. Safer Labels

Metric example:

~~~text
idp_secret_binding_operations_total{
  stage="verify_workload_access",
  environment="staging",
  result="denied",
  reason_code="WORKLOAD_IDENTITY_NOT_AUTHORIZED"
} 1
~~~

Avoid labels such as:

- Passwords/tokens/API keys.
- Full secret paths, connection URLs, certificate PEMs.
- User emails or customer IDs unless necessary.
- Raw request IDs or trace IDs on every metric sample.
- Dynamic exception messages or provider responses.

### 10.2. Cardinality and Sensitive Data

Every new label value creates another time series. Using secret IDs, binding IDs, user IDs, or URLs as labels both **leaks metadata** and triggers cardinality explosions. Use standardized stages, results, reason codes, and coarse workload groups for trends; look up individual cases in authorized logs/audits.

### 10.3. Do Not Use Hashes to Bypass Label Controls

Hashing a token into a label is not automatically safe:

- Still permits linking events across systems.
- Vulnerable to guessing on low-entropy inputs.
- Causes high cardinality just like raw IDs.
- Offers no diagnostic help without clear purpose.

For correlation, use **operation IDs/correlation IDs** generated for the job, never derived from secret values.

## 11. Notifications, Chat, and Email: Errors Must Never Attach Secrets

An IDP may notify users when provisioning fails, secrets near expiry, or rotation is blocked. Email/chat often have broad recipients, long retention, bots, exports, and third-party integrations.

### 11.1. Keep Notification Contents Minimal

~~~text
Subject: orders-api staging - secret binding needs attention

Status: BLOCKED
Step: verify_workload_access
Reason: WORKLOAD_IDENTITY_NOT_AUTHORIZED
Request ID: req-4812
Support owner: platform-runtime
Action: Check workload identity and binding policy in the IDP.
Details: Open the authorized status page.
~~~

Never send:

- Passwords/tokens/private keys.
- Raw provider responses or stack traces.
- Access-granting signed URLs.
- Full connection strings.
- Debug bundles containing environments/configs.

### 11.2. Detail Links Must Require Authentication

A notification can link to a status page. That link **must not carry read authority**. When a recipient opens it:

1. The system requires authentication.
2. Backend checks authorization for the service/request.
3. UI returns the role-appropriate projection.
4. Sensitive views are audited if policy requires.

Never put tokens in query strings for "one-click access." If a special one-time link is used by design, treat it as a credential with tight scope/TTL and keep it out of logs and referrers.

### 11.3. Controlling Recipients and Dynamic Content

- Send only to authorized owners/teams or support channels.
- Never insert raw user input into subjects or bodies without encoding/validation.
- Never attach raw logs by default.
- Never send entire lists of secrets/services to unrelated groups.
- Provide correlation IDs for lookup in an authorized system.
- For incident notices, include only finding IDs and handling steps.

### 11.4. Rotation Alert Example

~~~json
{
  "notification_type": "credential_rotation_blocked",
  "service_id": "orders-api",
  "environment": "staging",
  "binding_alias": "orders-db-writer",
  "state": "consumer_verification_pending",
  "reason_code": "WORKLOAD_RELOAD_NOT_CONFIRMED",
  "owner": "orders-team",
  "correlation_id": "trace-98c1"
}
~~~

The alert explains that rotation is unfinished and why, without sending old or new credentials.

## 12. CI/CD Step Outputs, Shell Tracing, and Command Execution

CI/CD systems often include **secret masking**, yet pipelines still leak values via command lines, step outputs, environment dumps, or artifacts.

### 12.1. Output Paths to Control

| Path | Risk |
| --- | --- |
| Shell command echo/xtrace | Prints commands with sensitive arguments |
| stdout/stderr | Apps or SDKs print requests/responses |
| Step/job outputs | Credentials passed to other jobs and stored in history |
| Environment dumps | Entire runner environment printed to logs |
| Process arguments | Tokens/passwords exposed in command lines |
| Test reports | Assertions/exceptions record raw values |
| Artifacts/caches | Config files, workspaces, or debug outputs uploaded |
| Runner workspaces | Temp files and credentials persist across jobs |
| Deployment summaries | Raw manifests/provider responses attached |

### 12.2. Shell Tracing Prints Expanded Variables

Dangerous example:

~~~bash
set -x
deploy-tool --token "$DEPLOY_TOKEN" --environment staging
~~~

With shell tracing on, expanded commands—including token values—can hit logs. Avoid passing secrets on command lines when tools support file descriptors, protected stdin, credential helpers, or workload identity. Disabling tracing around sensitive blocks is only an **extra mitigation**, not a substitute for better input design.

### 12.3. Never Dump Entire Environments

**Anti-pattern:**

~~~bash
env
printenv
set
~~~

These print credentials, cloud tokens, CI variables, and session details. When debugging, print **allowlisted variable names** or check existence only:

~~~bash
if test -n "$DB_BINDING_REF"; then
  echo "DB_BINDING_REF is configured"
else
  echo "DB_BINDING_REF is missing"
fi
~~~

This checks presence of a reference without printing values. Still, if a variable could hold a signed URL or bearer token, do not echo it either; enforce schemas/types.

### 12.4. Pass References Between Jobs

~~~yaml
# Illustrative workflow outputs; passes no credential values.
outputs:
  database_resource_ref: database-orders-staging
  secret_binding_ref: sb-orders-db-staging
  provision_state: configured
  next_action: verify_runtime_access
~~~

The deploy job uses workload identity to access the secret store at runtime. Never pass passwords via output variables or artifacts for downstream jobs.

### 12.5. CI Masking Does Not Replace Least Privilege

CI secret masking can miss:

- Encoded, split, or prefixed/suffixed values.
- Secrets embedded in URLs or JSON.
- Multiline private keys.
- New provider response schemas.
- Artifacts/caches written before console masking.

Never **deliberately print real credentials to test masking**. Use synthetic canaries, inspect outputs, and constrain job/runner permissions.

## 13. Designing Centralized and Source-Level Redaction

A shared redaction library standardizes logging across an IDP, yet you should never rely solely on one end-of-pipeline filter. **Each component must know what data it handles**, while centralized layers serve as defense-in-depth.

### 13.1. Control Layers

| Layer | Responsibility | Example |
| --- | --- | --- |
| **Input/schema validation** | Reject unneeded secret fields | Template API rejects raw passwords |
| **Domain adapter** | Transform provider objects into metadata allowlist | Returns only operation ID and state |
| **Application logging API** | Permit only defined events | Event schemas and field classification |
| **Redaction processor** | Filter known fields/headers/patterns | Strip `Authorization` and `Cookie` |
| **Collector/exporter** | Limit data before shipping to APM/log backends | Attribute filtering, route/query sanitization |
| **Storage/query access** | Permissions, retention, exports, and audit | Role-based access, tenant isolation |
| **Detection/scanning** | Catch leaked markers/patterns | Secret scanning on test logs/artifacts |

**Redacting at source** lowers the risk of serializing or transmitting secrets across networks. Centralized processors catch stragglers, yet cannot undo damage once a component persists plaintext in workflow history or sends it to a third party.

### 13.2. Allowlists Beat Broad Denylists

Denylists trying to name every sensitive field miss new fields and new encodings. Allowlists permit **only explicitly defined fields for an event**:

~~~yaml
# Metadata-only log schema example.
event_name: resource_provision_failed
schema_version: 1
allowed_fields:
  - timestamp
  - service_id
  - environment
  - operation_id
  - stage
  - reason_code
  - retryable
  - duration_ms
  - correlation_id
forbidden_categories:
  - credential_value
  - private_key_material
  - authorization_header
  - raw_provider_response
  - credential_bearing_url
~~~

Some items like customer payloads or SANs may require dedicated policies. **An allowlisted schema does not make every listed field public**; each field still needs classification and audience rules.

### 13.3. Redaction Must Handle Nested Structures

Objects can hide secrets in:

- Nested header maps inside requests.
- URL query parameters.
- Connection properties inside config objects.
- Nested provider responses.
- Exception causes/contexts.
- Arrays of environment variables or file entries.

When running redaction processors, test nested JSON, varied casing on map keys, lists, binary/encoded values, and exception chains—never just top-level `password` keys.

### 13.4. Normalize Field Names Without Relying Exclusively on Names

Normalize header and key names to catch variants like `Authorization`, `authorization`, `X-API-Key`, `apiKey`, `clientSecret`. Yet credentials can still appear inside fields named `message`, `endpoint`, or `description`. Combine:

- Schema allowlists.
- Context-aware URL/header/body parsers.
- Provider adapters that never return raw objects.
- Pattern scanners as a backup layer.
- Test fixtures per data type.

### 13.5. Never Mangle Original Payloads in Ways That Destroy Required Evidence

For security audits or incident response, certain metadata must stay intact for investigation. Redaction designs must specify **which records stay, which are filtered, who can view them, and why**. Never blindly wipe everything and destroy attribution, yet never cite "preserving evidence" to store plaintext secrets in ordinary log stores.

## 14. Regex and Secret Scanning: Useful, Not the Only Barrier

Regexes recognize known token formats, private key headers, or URL patterns. Real data, however, is diverse—encoded, fragmented, compressed, or nested in structures regexes miss.

### 14.1. Common Limitations

- **False negatives:** custom tokens not matching patterns; credentials in nested payloads or binary data.
- **False positives:** token-like strings in test data, checksums, or documentation.
- **Encoding:** Base64, URL encoding, escaping, compression, serialization.
- **Fragmentation:** secrets split across pieces before writing.
- **New formats:** providers changing structures or prefixes.
- **Context loss:** identical strings being harmless IDs in one place and privileged credentials in another.
- **Multiline:** PEM/private keys and stack traces spanning multiple lines.

### 14.2. Targeted Scanning by Location

| Location | Scanner Goal |
| --- | --- |
| Template input/output | Catch forbidden raw secret fields and credential literals |
| Git/PR | Catch token/private key/credential patterns before spread |
| Build context/image | Inspect files, layers, metadata, and artifacts |
| CI logs | Detect outputs containing markers or credential patterns |
| Workflow history | Verify schemas and serialized contents |
| Traces/metrics | Inspect attributes, baggage, and labels |
| Notifications/tickets | Inspect messages, links, attachments, and raw errors |

Do not turn on one generic scanner everywhere and declare victory. Match techniques to data formats, permissions, and storage.

### 14.3. Controlled False-Positive Management

When a scanner fires falsely:

1. Authorized reviewer inspects finding type and location without pasting the suspected string into chat.
2. Record finding ID, reason, owner, and exception scope.
3. For test fixtures, use clearly synthetic data and dedicated test rules.
4. If an exception must remain, attach a version/expiry or review date.
5. Never disable the scanner for an entire repo/pipeline over one case.
6. If unconfirmed, keep under investigation; never auto-mark false positive.

**Zero scanner findings do not prove clean data.** Document coverage and limits alongside data-flow reviews and contract tests.

### 14.4. Alerts Must Not Re-Leak Secrets

Never let bots comment "Detected token: [full value]." Notices should share only:

- Finding ID.
- Safe risk/pattern category.
- File, line, or stage within the viewer's permission scope.
- Remediation steps.
- Rotate/revoke requirement if real exposure is possible.

If matched material must be retained for deduplication, store fingerprints/mappings in a tightly governed store with bounded retention—never in PR comments or emails.

## 15. Log Access, Retention, and Exports

Even redacted logs can reveal **internal metadata**. Manage the logging platform as a classified data system, not a free-for-all search engine for every employee.

### 15.1. Need-Based Access Control

| Role | Legitimate Need | Restrictions |
| --- | --- | --- |
| Developer | View logs for own services in permitted environments | Cannot read other services/tenants |
| Service owner | Investigate service journeys and errors | Not default viewer of sensitive audits or secret store logs |
| Platform operator | Debug control plane and integrations | Filtered logs scoped to owned systems |
| SRE/on-call | Investigate reliability/incidents | Deeper access with justification, audit, and time limits when needed |
| Security/IAM | Investigate access, policies, and incidents | Scoped/retained per duty; needs no plaintext |
| Auditor | View action and policy decision evidence | Read-only, controlled exports |
| External vendor/support | Only data needed for authorized case | Redacted, approved, time-bounded, governed by data terms |

### 15.2. Data-Type-Specific Retention

Avoid one retention period for all logs. Factor in:

- Diagnostic, operational, security, and audit purposes.
- Sensitivity and identifiability.
- Contractual/legal/organizational rules.
- Storage cost and export rights.
- Feasibility of handling mistakenly logged data.

**Longer retention is not automatically better.** The longer logs persist, the more chances exist for copying, misuse, or downstream leaks.

### 15.3. Exports and Downstream Integrations

Audit where logs flow downstream:

- SIEM/security lakes.
- Vendor APMs/observability tools.
- Data warehouses and analytics dashboards.
- Email/chat alerts.
- Ticketing/support cases.
- Object storage/archives/backups.
- Webhooks and automation.

Apply redaction **before data leaves the authorized boundary**, never assuming downstream backends will scrub it. Vendor contracts and support access must reflect classification and retention.

### 15.4. Audits Are Not Credential Vaults

Audits must record **principal, action, resource, policy decision, timestamp, and outcome**. They never need raw passwords or private keys to prove a read happened. If an audit backend auto-captures raw requests/responses, fix the contract and check history prior to rollout.

### 15.5. Controlling Search Access

A developer must never query by binding ID and retrieve logs for an out-of-scope production service. Enforce:

- Authorization at the query API, not merely UI filtering.
- Scoping by team/service/environment.
- Controls on exports, saved searches, and alert subscriptions.
- Restrictions on sharing dashboards containing sensitive queries.
- Audits on sensitive dataset queries and exports.

## 16. Testing Redaction with Synthetic Markers and Contract Tests

Never use production secrets to test redaction. Use **synthetic, non-authenticating markers**, checking every output of each component in test environments.

### 16.1. Simple Fixture

~~~json
{
  "test_name": "redaction_across_execution_outputs",
  "fake_secret_marker": "FAKE_NONFUNCTIONAL_SECRET_9037",
  "request_id": "req-redact-01",
  "expected": {
    "application_log_contains_marker": false,
    "step_output_contains_marker": false,
    "workflow_history_contains_marker": false,
    "exception_contains_marker": false,
    "trace_contains_marker": false,
    "notification_contains_marker": false,
    "api_error_contains_marker": false
  }
}
~~~

Markers are dummy data. A single marker test cannot prove safety against every encoding, binary format, or nested object; combine with schema, serializer, and data-flow tests.

### 16.2. Per-Sink Tests

| Sink | How to Verify |
| --- | --- |
| Application logger | Capture test logger output and check for markers/forbidden fields |
| Step output | Inspect JSON/state returned by workers |
| Workflow history | Read test records from store or authorized test API |
| Retry/dead-letter | Inspect persisted payloads on step failure |
| Exceptions | Inject test error with marker in request/response; verify safe error |
| HTTP access logs | Call test endpoint with marker in headers/query/body; check log output |
| Traces | Inspect span attributes/events/baggage before and after exporter |
| Metrics | Check label names/values and cardinality |
| Notifications | Inspect email/chat payloads and attachments |
| Exports | Inspect exported files or downstream events in test env |

### 16.3. Required Negative Tests

1. `Authorization` headers never appear in access logs.
2. Cookie/session values never appear in traces or errors.
3. Mocked provider responses holding passwords never enter workflow state.
4. Database driver exceptions never leak connection URLs.
5. Shell xtrace/environment dumps are banned or blocked in standard pipelines.
6. Notifications never attach raw stack traces or config files.
7. Unauthorized users cannot view logs of other services.
8. Sensitive query strings never appear in gateway logs.
9. Scanner findings never print full matched secrets in PR comments.
10. Debug modes do not turn on raw payload logging in production.

### 16.4. Positive Tests So Logs Remain Useful

Over-broad redaction destroys diagnostic utility. Prove logs still retain:

- Event name, timestamp, stage, and result.
- Stable reason codes.
- Operation/request/correlation IDs.
- Authorized service/environment.
- Duration, retry count, and workflow status.
- Owner or proper support path.

**The goal is minimizing sensitive data while preserving actionability**, not wiping logs blind until operations halt.

### 16.5. Illustrative Gherkin

~~~gherkin
Feature: Redact sensitive values from IDP execution outputs

Scenario: A provider error contains a fake credential
  Given a test provider response includes a nonfunctional secret marker
  When the IDP handles a failed provisioning operation
  Then the workflow stores only safe identifiers and status
    And application logs do not contain the marker
    And the public error response contains a safe reason code
    And the notification contains no raw provider response

Scenario: A developer requests a job status
  Given the developer is authorized to view the service workflow
  When the status endpoint returns a failed step
  Then the response includes stage, reason code and correlation ID
    And the response does not include headers, request body or stack trace

Scenario: An unauthorized user searches another service log
  Given the user has no access to the target service
  When the user queries logs by its operation identifier
  Then the log query is denied or returns a safe non-disclosing response
    And the access attempt is audited
~~~

These are sample specs, not executed tests. Translate them into assertions for your actual logger, workflow engine, gateway, APM, and authorization provider.

## 17. When Secrets Are Discovered in Logs or Notifications

Once plaintext credentials have landed in logs, traces, notifications, or workflow history, **hiding the UI field does not resolve the incident**. Address both credential misuse potential and existing copies.

### 17.1. Response Workflow

1. **Stop further spread:** disable or fix the leaking log/output path; restrict sensitive exports and notifications.
2. **Classify the data:** identify credential type, service/environment, permissions, and impact.
3. **Contain storage locations:** app logs, collector buffers, APMs, trace stores, task history, retry/DLQ, email/chat, tickets, archives, backups.
4. **Assess access reach:** which principals had read access, which vendors/downstream sinks received it, whether exports or subscriptions ran.
5. **Rotate/revoke credentials** per incident policy if exposure occurred; verify consumers and old permissions.
6. **Handle copies:** redact/purge/restrict per system capability and retention/legal policies.
7. **Verify:** test the fixed output path with synthetic markers, verify consumers use valid credentials, confirm old access fails per semantics.
8. **Post-incident review:** fix contracts, loggers, adapters, workflow state, tests, and support docs.

Never copy plaintext into incident tickets or reports to prove it appeared. Reference finding IDs, request IDs, authorized credential/binding references, and minimized summaries.

### 17.2. Credential and Log Data Are Two Parallel Workstreams

| Workstream | Goal | Example Actions |
| --- | --- | --- |
| **Credential containment** | Stop exposed values from being usable | Revoke API tokens, rotate passwords, replace keypairs/certs |
| **Data containment** | Shrink who can access recorded values | Restrict log store access, pause exports, purge/redact per process |
| **Consumer recovery** | Ensure apps use valid credentials | Update bindings, restart/reconnect, verify health |
| **Root-cause remediation** | Prevent recurrence | Fix schemas/serializers/loggers; add regression tests |

Purging logs without rotating credentials leaves active credentials exposed. Rotating without handling historical logs leaves readable plaintext sitting around. Address both.

### 17.3. Handling by Secret Type

| Exposed Data | Actions to Consider |
| --- | --- |
| API/bearer token | Revoke token/session, reissue within scope, check usage audits |
| Database password | Rotate account/credential, update all consumers, check connection pools |
| Cloud access key | Disable/revoke, review IAM actions and suspicious activity |
| TLS/mTLS private key | Replace keypair/cert, verify endpoints/replicas and trust/revocation |
| Signing key | Assess issued tokens/artifacts/signatures, rollover and trust |
| OAuth refresh token | Revoke grant/session per provider semantics, check derived tokens |
| KMS/HSM operation auth | Revoke principal/permission and review executed operations |

Never assume all tokens or certificates share identical revocation semantics. Verify issuer semantics, TTLs, caches, and consumers.

### 17.4. Handling Logs and History with Immutable Retention

Some audit/log systems forbid editing or deleting single events for integrity reasons. In those cases:

- Restrict read access on the affected dataset.
- Stop downstream exports and handle controllable copies.
- Follow approved provider/retention/legal procedures.
- Document purge limitations and compensating mitigations.
- Rotate/revoke exposed credentials.
- Never break audit integrity by manually tampering with records.

Never claim every copy was erased unless backups, archives, vendor retention, and email recipients can all be verified.

## 18. Scenario A: Provider Returns Password in Step Output

### 18.1. Context

A staging database provisioning workflow calls a provider. The provider returns an object with username, password, and endpoint. The worker puts the raw object into step output; the workflow engine saves output for retries. The task detail UI masks the password with asterisks.

### 18.2. Leakage Flow

~~~mermaid
flowchart TD
    A[Secret provider returns credential] --> B[Worker receives raw response]
    B --> C[Workflow output serializes object]
    C --> D[Task history / retry store]
    D --> E[Status API]
    E --> F[UI masks field on render]
    D --> G[Backup / export / support access]
    F -.-> H[UI hides it yet backend history still has plaintext]
    G --> H
~~~

UI masking affects only rendering; it never removes plaintext from worker memory, serialized outputs, history, retry stores, or backups.

### 18.3. Fixing the Design

1. Worker adapter receives raw response inside an authorized boundary.
2. Credential is saved/transferred to the secret manager securely.
3. Worker returns operation ID, binding ID, resource reference, and state.
4. Workflow engine persists only allowlisted metadata.
5. Status API returns only role-scoped projections.
6. Runtime workload fetches credential under its own identity and checks connectivity.
7. Retries reconcile by operation ID rather than replaying passwords.

### 18.4. If It Has Already Happened

Assess who can read task history, retry/DLQ, backups, and exports; rotate potentially exposed credentials; restrict/purge copies per policy; add tests on output schemas and provider adapters. Do not arbitrarily delete immutable history if it constitutes audit evidence.

**Acceptance criteria:** credentials never appear in step outputs/history/API/logs; workflows retain statuses and correlation IDs; workloads use bindings; errors return safe reason codes.

## 19. Scenario B: HTTP Client Logs `Authorization` Header on API Error

### 19.1. Context

A self-service API calls the secret manager using a workload token. Debug logging was enabled on the HTTP client to chase a timeout. When the provider returns 403, logs record full request headers and URLs.

### 19.2. Why Masking Can Fail

- Loggers emit headers before redaction middleware runs.
- Headers use unexpected casing or get serialized nested inside exceptions.
- Client wrappers append tokens into query strings.
- Provider responses/error bodies contain account/secret paths.
- Logs ship simultaneously to console, collector, and APM, with masking configured in only one place.

### 19.3. Fix

- Disable raw HTTP wire logging in production.
- Log only method, route template, status code, duration, reason code, and correlation ID.
- Configure header/query/body sanitization across clients, gateways, and collectors.
- Never log raw exceptions containing request configs.
- Use provider adapters mapping errors to reason codes.
- Test synthetic markers across headers/queries/bodies and check every sink.

### 19.4. Safe Output Example

~~~json
{
  "event_name": "secret_provider_request_failed",
  "provider": "managed-secret-store",
  "operation": "read_binding",
  "route": "/v1/bindings/{binding_id}",
  "status_code": 403,
  "reason_code": "AUTHORIZATION_DENIED",
  "duration_ms": 27,
  "correlation_id": "trace-551a"
}
~~~

No `Authorization` header, token, query string, or raw provider body appears. Provider and binding metadata still require appropriate access controls.

## 20. Scenario C: Rotation Alert Email Attaches Raw Stack Trace

### 20.1. Context

A rotation controller fails to reload one replica. The workflow emails the service owner with the full exception attached so "the app team can debug." The exception holds keystore paths, request context, and sensitive configuration fragments.

### 20.2. Risks

- Emails get forwarded or stored in personal mailboxes.
- Notification recipients exceed the audience permitted to view secret metadata.
- Attachments get downloaded onto laptops or uploaded to tickets.
- Stack traces expose paths, hosts, user info, or raw provider responses.
- Stale details persist long after the error is fixed.

### 20.3. Replacement Notification

~~~text
Rotation incomplete for service orders-api staging.

State: consumer_verification_pending
Error: WORKLOAD_RELOAD_NOT_CONFIRMED
Impact: one replica has not confirmed using the new version.
Action: check rollout/reload and re-run verification.
Owner: orders-team
Lookup ID: op-rotate-8531
Technical details: open the authorized workflow page.
~~~

The notice states status, impact, and next steps without attaching stack traces. Operators inspect filtered logs inside an authorized system.

### 20.4. Completion Criteria

No notifications or attachments contain secret markers; status moves to `completed` only after consumer verification passes; owners and operators check details through authorized channels; logs respect retention rules.

## 21. Scenario D: SQL Exception and Connection String Logged

### 21.1. Context

An app cannot connect to staging PostgreSQL. The driver throws an exception carrying the JDBC URL and connection properties. Middleware logs the exception message and config to help developers debug.

### 21.2. Risks and Remediation

- Never log full JDBC URLs when they may carry user/password or sensitive parameters.
- Never log SQL bind parameters by default.
- Never enable driver debug mode in production without reviewing its output.
- Never return raw SQL/stack traces to browsers.
- Replace with permitted database host alias, database profile, SQLSTATE/reason code, stage, and correlation ID.
- Audit log access; if a password leaked, treat it as a credential incident.

### 21.3. Metadata-Only Log Example

~~~json
{
  "event_name": "database_connection_failed",
  "service_id": "orders-api",
  "environment": "staging",
  "database_profile": "standard-small",
  "database_alias": "orders-db-staging",
  "reason_code": "DATABASE_AUTHENTICATION_FAILED",
  "driver_error_class": "AuthenticationException",
  "correlation_id": "trace-777a"
}
~~~

Exception class names and database aliases can still be internal metadata; show them only to authorized roles.

## 22. Safe Logging Design Pattern for an IDP Service

A practical pattern is supplying a shared **logging facade**, while requiring every domain component to select events and fields per contract. The facade standardizes timestamps, levels, correlation IDs, and error handling; **it does not replace each component's responsibility to classify data**.

### 22.1. Recommended Processing Flow

~~~mermaid
flowchart TD
    A[Application / provider adapter / worker] --> B[Allowlist-schema event builder]
    B --> C[Validation and classification]
    C --> D[Defense-in-depth redaction]
    D --> E[Safe structured event]
    E --> F[Logger / OpenTelemetry SDK]
    F --> G[Collector filtering]
    G --> H[Log store / APM / SIEM]
    H --> I[RBAC, retention, export audit]
    C -.-> J[Schema violation]
    J --> K[Reject event / safe diagnostic]
~~~

Crucially, **event builders never accept raw provider responses or secret objects**. When an event violates schema, reject it or emit a safe diagnostic like `LOG_SCHEMA_VALIDATION_FAILED`; never log the offending payload to explain why it failed.

### 22.2. Strongly Typed Internal Logging API

TypeScript example:

~~~typescript
type ProvisionFailedEvent = {
  eventName: "resource_provision_failed";
  schemaVersion: 1;
  serviceId: string;
  environment: "dev" | "staging" | "production";
  operationId: string;
  stage: string;
  reasonCode: string;
  retryable: boolean;
  durationMs: number;
  correlationId: string;
};

function logProvisionFailure(event: ProvisionFailedEvent) {
  validateProvisionFailedEvent(event);
  logger.error(event.eventName, event);
}
~~~

This is a TypeScript illustration. In real implementations, ensure:

- No index signatures or arbitrary fields allowing raw payload injection.
- String fields validate format/length so `serviceId` or `reasonCode` cannot tunnel secrets.
- Serializers never auto-attach request headers, cookies, or environment variables.
- Schema validation runs before the logger emits events.
- Unit/contract tests cover every event producer.

### 22.3. Handling Log Schema Violations

When code attempts to log a forbidden field:

1. Never serialize that field into logs.
2. Emit a minimal diagnostic: component, event name, schema version, forbidden field category.
3. Attach correlation ID if available.
4. Alert the owner and block release on serious contract violations.
5. Never reprint the raw payload into a secondary log.

### 22.4. Disallow Production Raw Debug Mode by Default

Some libraries support toggling wire logging or request dumps. When needed for production investigation:

- Enable strictly per incident, with tight scope, short duration, and proper approval.
- Prefer metadata/filtered fields.
- Verify output format and storage destination beforehand.
- Alert operators clearly while sensitive mode is active.
- Auto-disable via TTL where supported.
- Audit who toggled it and its scope.

Never expose a global flag letting any developer turn on raw request logging across all services.

## 23. Practical Rules by Information Type

### 23.1. Passwords and API Tokens

- Never log values; never log token hashes without clear purpose and risk review.
- Keep out of URLs, shell arguments, job outputs, and notifications.
- Log binding aliases, token states, issuer operation IDs, and outcomes.
- On exposure, assess revoke/rotate and check consumers.

### 23.2. Private Keys and Certificates

- Never log PEM/PFX/PKCS#12 bundles or keystore passwords.
- Avoid dumping full certificate objects if SANs/subjects are sensitive.
- Log certificate record IDs, expiry windows, issuer classes, and renewal states per permissions.
- For KMS/HSM, log operation IDs and results; never log key material or sensitive raw inputs/outputs.

### 23.3. Connection Strings and Database Diagnostics

- Never log full DSN/JDBC URLs; parse into alias/profile/status if needed.
- Never log bind parameters by default.
- Use filtered error classes/SQLSTATE/reason codes.
- Limit driver and ORM debug logging.
- Keep queries containing customer data out of metric labels.

### 23.4. HTTP Headers and URLs

- Strip `Authorization`, `Cookie`, API keys, and sensitive custom headers.
- Log route templates instead of full URLs/queries.
- Strip userinfo and signed parameters.
- Check proxies, gateways, CDNs, client SDKs, and exporters.

### 23.5. Personal Data and Business Payloads

Credentials are not the only data needing protection. Request bodies carry customer data, emails, addresses, payment details, and internal content. Ensure you:

- Log only fields necessary for troubleshooting.
- Use synthetic IDs or pseudonymous references where appropriate.
- Exclude full business payloads from exceptions.
- Limit retention and read permissions.
- Separate debug data from long-term analytics.

### 23.6. User-Controlled Data

Fields such as service descriptions, branch names, commit messages, error strings, or annotations are user-supplied. Attackers or careless users may place sensitive data or injection content inside them.

Validate, normalize, bound length, and encode appropriately before logging or sending in notifications. **Never assume a field is safe merely because it is called metadata**; users can paste tokens into description fields if contracts permit arbitrary text.

## 24. Workshop: Designing Safe Logging for a Golden Path

### 24.1. Hypothetical Context

The IDP offers a golden path creating a staging HTTP API and PostgreSQL. The workflow runs:

1. Receive portal form.
2. Check ownership and quota.
3. Create repository and CI pipeline.
4. Provision database credential.
5. Register binding in catalog.
6. Build and deploy container.
7. Verify workload database connectivity.
8. Send outcome notification.

Recently, developers complained errors were hard to diagnose, so the platform team turned on debug logging and persisted full requests/responses in task history. An audit found tokens appearing in logs and provider responses retained in retry payloads.

### 24.2. Exercise A — Build a Data Inventory

For each step, list:

- Inputs and outputs.
- Executing principal.
- Fields that may contain secrets or personal data.
- Where data is serialized, logged, cached, exported, or persisted in history.
- Who can read each place.
- Which fields are genuinely required for debugging.
- Which fields can be replaced by status/reason code/correlation ID.

### 24.3. Exercise B — Design Event Contracts

Fill in the table:

| Event | Allowed Fields | Excluded Fields | Audience / Retention |
| --- | --- | --- | --- |
| `request_received` | ... | ... | ... |
| `policy_evaluated` | ... | ... | ... |
| `repository_created` | ... | ... | ... |
| `credential_issued` | ... | ... | ... |
| `binding_configured` | ... | ... | ... |
| `build_failed` | ... | ... | ... |
| `workload_verification_failed` | ... | ... | ... |
| `notification_sent` | ... | ... | ... |

For `credential_issued`, record only operation ID, binding ID, credential type/status, and issuer outcome—no values. For `build_failed`, exclude full environments or raw command lines.

### 24.4. Exercise C — Design Actionable Errors

Write three messages for:

1. Workload identity unauthorized to read binding.
2. Secret manager provider timed out with uncertain operation state.
3. Rotation issued a new version yet one replica has not reloaded.

Each needs summary, stage, reason code, impact, next action, owner, and correlation ID—with zero raw exceptions or provider responses.

### 24.5. Exercise D — Testing

Design tests with non-authenticating synthetic markers:

- Marker in test HTTP client's `Authorization` header.
- Marker in mocked workflow worker's provider response.
- Marker in mocked database driver exception.
- Marker in test request's query string.
- Marker in notification payload.

Verify the marker never appears in application logs, access logs, workflow history, traces, metrics, notifications, or exports, while useful diagnostic fields remain intact.

### 24.6. Decision Template

~~~yaml
# Workshop template, not a production logger configuration.
decision_id: idp-safe-observability
scope:
  journey: create-api-with-database
  environments: [staging, production]
data_policy:
  secret_values: never_log
  private_keys: never_log
  authorization_headers: redact_at_source
  raw_provider_responses: forbidden
  request_bodies: allowlist_only
event_contract:
  schema_version: 1
  required:
    - event_name
    - timestamp
    - operation_id
    - stage
    - result
    - reason_code
    - correlation_id
storage:
  access: role_scoped
  retention: per_data_classification
verification:
  - "No fake marker in any configured sink"
  - "Safe error messages remain actionable"
  - "Unauthorized log queries are denied"
  - "Workflow history stores metadata only"
owner:
  platform: platform-observability
  security: security-platform
status: proposed_for_pilot
~~~

### 24.7. Self-Check Questions

1. Why is redacting after workflow history already persisted a raw response too late?
2. What distinguishes redaction from masking?
3. Why is hashing tokens not the default way to log them?
4. When can a structured logger be riskier than freeform text logs?
5. Which HTTP request elements should not be logged?
6. Why are route templates safer than raw URLs with query strings?
7. What sensitive data can database driver exceptions expose?
8. Why might stack traces be kept in internal logs yet excluded from UI responses?
9. How can OpenTelemetry baggage propagate sensitive data?
10. Why should secrets never be metric labels?
11. Which data forms can CI masking miss?
12. What must workflow retry/dead-letter queues avoid storing?
13. Why should notifications never attach raw debug bundles?
14. When credentials are found in logs, why must both revoke/rotate and copy purging be addressed?
15. How do you test redaction without using production secrets?

## 25. Acceptance Checklist for Logging and Error Messages in an IDP

### 25.1. Data Classification and Schemas

- [ ] Secret values, private keys, credential-bearing URLs, session data, personal data, and metadata are classified.
- [ ] Every event defines schema, owner, audience, and retention.
- [ ] Structured logging uses **allowlists**, never serializing arbitrary objects.
- [ ] No raw requests/responses, environment dumps, or provider payloads in default events.
- [ ] Freeform metadata fields are validated/bounded and access-controlled.
- [ ] Schemas are versioned and tested whenever fields are added/modified.

### 25.2. Redaction Across All Dissemination Points

- [ ] Provider adapters project responses onto metadata before workflow persistence.
- [ ] Step outputs, workflow state, retries, DLQs, and task history contain no credentials.
- [ ] HTTP clients/gateways do not log `Authorization`, `Cookie`, signed queries, or raw bodies.
- [ ] Exceptions/stack traces are classified and scrubbed before logging.
- [ ] CI shell traces, command arguments, env dumps, and job outputs are controlled.
- [ ] OpenTelemetry spans/events/baggage contain no secrets.
- [ ] Metric labels hold no credentials, raw IDs, or unneeded high-cardinality values.
- [ ] Notifications/emails/chats never send raw provider errors, stack traces, or debug attachments.
- [ ] Exports/downstream integrations receive scrubbed data before leaving trust boundaries.

### 25.3. Access and Data Lifecycle

- [ ] Log viewing rights are scoped by service/team/environment and duty.
- [ ] Backend query APIs enforce authorization; UI is never the sole guard.
- [ ] Sensitive dataset reads/exports are audited per policy.
- [ ] Retention matches classification rather than keeping everything arbitrarily.
- [ ] Vendor/support access and data sharing are controlled.
- [ ] Procedures exist for handling immutable logs, backups, caches, and archives on leak detection.

### 25.4. Testing and Operations

- [ ] Synthetic markers test every critical sink.
- [ ] Negative tests cover headers, URLs, bodies, provider responses, exceptions, traces, and notifications.
- [ ] Positive tests confirm logs retain reason codes, stages, operation IDs, and correlation IDs.
- [ ] Scanner findings never emit full matched secrets into comments/emails.
- [ ] Raw debug modes are not broadly or permanently enabled in production.
- [ ] Runbooks exist for credential leaks via logs/history.
- [ ] Owners are assigned for logging facades, schemas, collectors, exporters, and alerting.
- [ ] Metrics track coverage, findings, redaction failures, and incident resolution times.
- [ ] Zero scanner findings alone are never claimed as complete proof of safety.

## 26. Applied Conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, logs, step outputs, and error notifications are vital parts of developer experience: they tell users where workflows stand, why something failed, and what to do next. Yet if they persist raw provider responses, passwords, tokens, private keys, or connection strings, the IDP inadvertently creates extra secret stores with broad audiences and long retention.

Reliable design starts with **data classification and event allowlists**, redacting at adapters/producers before persistence, stable reason codes instead of raw exceptions, route templates instead of query-laden URLs, and metadata-only workflow outputs. OpenTelemetry, metrics, CI/CD, notifications, and support systems all require verification as independent dissemination points. **Masking, regexes, and encryption are supplementary layers**, never substitutes for keeping unnecessary secrets uncollected.

Once data has been recorded, address both **usable credential authority** and **copies across logs/history/exports**, coordinating rotate/revoke, access restrictions, policy-compliant purging, and root-cause fixes. A strong IDP gives developers enough information to troubleshoot independently while **never turning logs, execution history, or error messages into secret storage**.
