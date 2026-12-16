# Preventing Secret Leaks in Configurations, Plans, Error Messages, and Logs

Declarative systems typically represent configurations, expressions, query plans, workflows, and desired state as data. Such data can be printed, serialized, sent over the network, cached, attached to exceptions, or written to logs for debugging. If secrets are embedded directly into those structures, an ordinary inspection operation can expose credentials to unauthorized people.

Secrets typically include passwords, API tokens, private keys, certificate keys, database credentials, signing keys, session tokens, and temporary credentials. Broader sensitive data also includes personal information, customer data, payment data, and internal business information. This lesson focuses on keeping secrets out of configurations and observable artifacts, resolving them only at runtime within controlled boundaries, and sanitizing content before placing it into plans, exceptions, logs, traces, or snapshots.

The key principle is to **pass references to secrets through declarative stages; retrieve secret values only at the exact boundary where they are needed**. Inspection tools should display the reference source, credential type, and access-status metadata, not plaintext. Redaction must be designed around schemas and allowlists rather than merely scanning for a few field names containing `password`.

## 1. Secrets Can Leak in Many Places

A credential is not only at risk inside configuration files. It can surface in:

- YAML/JSON/TOML files, DSL source, or rendered templates.
- Environment variables, command-line arguments, or process listings.
- ASTs, query plans, workflow definitions, and serialized execution artifacts.
- SQL text, bind-parameter dumps, or database errors.
- Exception messages, stack traces, nested causes, and suppressed exceptions.
- Application logs, access logs, audit events, and debug outputs.
- Distributed traces, span attributes, baggage, and metric labels.
- Intermediate value snapshots, heap dumps, crash dumps, and thread dumps.
- Caches, checkpoints, message headers, dead-letter queues, and retry payloads.
- CI logs, build artifacts, test reports, and deployment outputs.

Secrets can leak indirectly. For example, an exception may omit the password yet print a JDBC URL containing username and token; a plan may omit an API key yet store full headers; a metric label may hold query parameters containing credentials. Inspect the entire data flow, not just where the secret is declared.

## 2. Distinguishing Secrets, Sensitive Data, and Public Configuration

Not all configuration needs to be handled as a secret. Classification helps apply appropriate permissions and retention.

| Data Category | Examples | Typical Handling |
|---|---|---|
| Public configuration | Service name, public feature flags | May be displayed per policy |
| Operational metadata | Timeouts, replica counts, internal endpoints | Restrict access by environment |
| Sensitive business data | Emails, customer IDs, payment metadata | Minimize, mask, or pseudonymize |
| Secret | Passwords, tokens, private keys | Keep out of artifacts/logs; fetch from secret store when needed |
| Ephemeral credential | Short-lived access tokens, leases | Bound TTL, scope, and replayability |

A value not named `secret` can still be a secret. Examples include URLs with an `access_token` query parameter, PEM certificates, cookie headers, or connection strings. Classification must rely on semantics and origin, not property names alone.

## 3. Referencing Secrets in Specifications Rather Than Plaintext

In a DSL or desired-state configuration, describe where to fetch the secret:

```yaml
database:
  endpoint: db.internal.example
  username: reporting-service
  password:
    secretRef:
      provider: vault
      path: applications/reporting/database
      key: password
```

This is an illustrative reference, not a real credential. The specification holds only the provider, path, and key needed. A secret resolver retrieves the value at runtime when an authorized component needs to use it.

Unsafe example:

```yaml
database:
  username: reporting-service
  password: "<PLAINTEXT_SECRET>"
```

When plaintext sits inside configuration files, it can be copied into source control, build artifacts, plans, error dumps, or logs. Never treat base64-encoded values in files as secret protection; base64 is only encoding.

### 3.1. References Also Need Protection

Secret references are generally less sensitive than secret values, yet they can still reveal environment names, services, vault paths, or system topology. Display only necessary reference details and restrict metadata access if it exposes sensitive topology or workloads.

### 3.2. Do Not Resolve Secrets During Parsing or Plan Inspection

Parsers and logical planners typically do not need plaintext credentials. They only need to know a node references a secret of an appropriate type or capability. Resolving too early leaves values sitting in ASTs, plan caches, debug representations, or compiler diagnostics longer than necessary.

## 4. Runtime Secret Resolution and Trust Boundaries

A secure pipeline can separate stages as follows:

```mermaid
flowchart TD
    A[Declarative config with secret reference] --> B[Parse and validate reference]
    B --> C[Plan stores reference and type metadata]
    C --> D[Authorize workload identity]
    D --> E[Resolve secret at runtime]
    E --> F[Use credential in protected client boundary]
    F --> G[Discard or rotate in-memory material]
    B --> H[Inspect/log sanitized metadata]
    C --> H
```

The resolver should run under the workload identity of the executing service or job. Callers should retrieve only secrets that identity is authorized to read. Never use a shared administrative credential across every workload.

### 4.1. Resolve Late and Hold Briefly

Fetching secrets close to the time of use minimizes how long plaintext resides in memory. Avoid resolving every secret in a module at application startup if only one workflow branch needs a credential.

### 4.2. Do Not Pass Secrets Through Every Layer

Instead of adding passwords into a shared context, pass a handle or credential provider to the exact component that needs it. A connection-creating client can receive the secret inside a narrow boundary and retain the authenticated connection; other operators need only the results, never the credential.

### 4.3. Keep Secrets Out of Plan Fields

Physical plans may be serialized or cached. Plans should hold parameter slots or secret references, never plaintext. When execution begins, the executor obtains credentials from the provider and attaches them to clients/connections with explicit lifecycles.

## 5. Secret Stores, Workload Identities, and Least Privilege

Centralized secret stores help manage permissions, versioning, rotation, and auditing. Options include cloud secret managers, vault services, orchestrator secret facilities, or hardware-backed key services.

A strong design includes:

- Dedicated workload identities per service/job.
- Read grants restricted to exact required secret paths/keys.
- Separate credentials across development, staging, and production.
- Separating secret read rights from policy-editing or secret-store administration rights.
- Auditing which identity read which secret and when.
- Bounding TTLs and supporting revocation/rotation.
- Never granting production secrets to CI jobs that do not need production access.

### 5.1. Least Privilege by Workload

A query worker needing only warehouse read credentials must not have permission to read deployment signing keys. A controller managing replica counts must not be able to fetch database root passwords. Partitioning permissions by function reduces blast radius if a component is compromised.

### 5.2. Secret Scope and Tenant Isolation

In multi-tenant systems, the resolver must verify tenant/workload context before fetching a secret. Never fetch secrets using keys supplied solely by the caller without authorization checks. Secret caches must be partitioned by identity, tenant, and version.

### 5.3. Authorization and Name Resolution Are Separate Tasks

That a secret reference resolves to an existing key does not mean the caller is allowed to read that key. The resolver must verify authorization at a trusted boundary, even if the plan passed validation earlier.

## 6. Keeping Secrets Out of ASTs, Plans, and Plan Caches

An AST can contain literals, parameters, and references. If a user writes:

```text
connect(database, password = "<PLAINTEXT_SECRET>")
```

then the secret can persist in parser tokens, AST literals, error locations, serialized plans, or debug printers. DSL designs should include a dedicated `SecretRef` type and reject literal secrets where credentials are required.

Safer example:

```text
connect(
  database = resource("reporting-db"),
  credential = secretRef("vault://apps/reporting/db#password")
)
```

### 6.1. Parameter Metadata Instead of Parameter Values

When explaining a plan, display:

```text
BindParameter:
  name: customerToken
  type: String
  sensitive: true
  value: <redacted>
```

The plan remains helpful for debugging parameter types and positions without showing values. Mark sensitivity in the schema/AST so every renderer and serializer applies the same policy.

### 6.2. Plan Caches Must Not Store Plaintext Credentials

Plan caches can outlive requests and be shared across executions. Cache only sanitized plans; bind credentials in the execution context. When credential versions change, connection/client pools may need refreshing per policy without serializing secrets into plans.

### 6.3. Plan Fingerprints Must Not Contain Secrets

If a fingerprint is computed by hashing full query text with literals interpolated, low-entropy secrets can still be inferred via dictionary attacks. Instead, fingerprint normalized ASTs with sensitive literals replaced by placeholder/type markers; never feed plaintext into hash inputs that might appear in logs or metrics.

## 7. Parameter Binding and Avoiding Secrets in SQL Text

Never concatenate credentials or sensitive data into SQL statements using string concatenation.

Unsafe:

```java
String sql = "SELECT * FROM accounts WHERE api_token = '"
    + token + "'";
```

Safer:

```java
String sql = "SELECT * FROM accounts WHERE api_token = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, token);
    try (ResultSet rows = statement.executeQuery()) {
        // Process rows inside the authorized boundary.
    }
}
```

Parameter binding keeps values out of SQL text and reduces SQL injection risk. However, drivers, proxies, or diagnostic modes can still log bind values if configured to do so. Disable or redact parameter logging across every layer.

### 7.1. Identifiers Cannot Be Replaced by Bind Parameters

Table names, column names, and sort directions generally cannot be bound as literal parameters. If a DSL allows dynamic identifiers, resolve them from an allowlist/schema registry and quote according to dialect; never concatenate arbitrary user-supplied identifiers.

### 7.2. Connection Strings and URLs

Avoid embedding `user:password@host` or query-string tokens in connection URIs. If an API requires a URL, use a separate credential provider or a configuration structure separating endpoints from secret references. When logging URIs, parsers must strip userinfo and sensitive query parameters.

## 8. Redaction in Configuration and Config Dumps

A `printConfig()` helper or `/debug/config` endpoint can leak secrets if it serializes objects directly.

Use a dedicated renderer for observability:

```text
database:
  endpoint: db.internal.example
  username: reporting-service
  password: <redacted>
  credentialSource: vault
```

The renderer should rely on schema metadata such as `sensitive: true`, `secretRef`, or `classification: SECRET`, rather than merely scanning for keys named `password` or `token`.

### 8.1. Prefer an Allowlist of Displayable Fields

An allowlist of endpoint, timeout, pool size, and credential source is generally safer than a denylist scanning for sensitive field names. Denylists easily miss new fields like `clientAssertion`, `privateKeyPem`, `signedCookie`, or `connectionUri`.

### 8.2. Nested Objects and Collections

Redaction must recurse through maps, lists, arrays, records, and nested objects. Handle aliases/references properly so an object cannot be serialized via another path and expose unredacted fields.

### 8.3. Redact Before Serialization

Do not serialize an entire object and then apply regexes to replace secret strings. Plaintext may already have entered buffers, temporary files, or exceptions. Convert the object into a safe projection first, then serialize that projection.

## 9. Error Messages Must Not Echo Secrets

Exceptions from drivers or remote APIs sometimes contain:

- Full URLs/connection strings.
- `Authorization` or `Cookie` headers.
- SQL with interpolated literals.
- Request/response bodies.
- File paths or environment variables.
- Tokens in query parameters.

Never return verbatim dependency errors to clients. Map them to error codes and generic messages, keeping sanitized details in internal channels with appropriate access controls.

Example:

```text
Client response:
  code: DEPENDENCY_AUTH_FAILED
  message: The data source rejected the configured credential.
  requestId: 8f2...

Internal diagnostic:
  dependency: reporting-db
  operation: open-connection
  credentialSource: vault
  credentialVersion: v12
  causeClass: AuthenticationException
  secret: <redacted>
```

### 9.1. Do Not Concatenate Secrets into Exception Messages

Avoid:

```java
throw new IllegalStateException("Authentication failed for token " + token);
```

Instead:

```java
throw new AuthenticationException(
    "Authentication failed for configured credential"
);
```

For diagnostics, record the sanitized credential reference/version or request ID, never the credential value.

### 9.2. Nested Causes and Suppressed Exceptions

Sanitizing only the outermost exception message is insufficient if loggers print full cause chains or suppressed exceptions. Apply redaction policies across the entire exception graph, including errors from close/cleanup hooks and remote clients.

### 9.3. Stack Traces Can Also Carry Data

Stack traces are helpful, yet exception messages and custom frame metadata can hold sensitive inputs. Use policy-driven error serializers; never assume every stack trace is safe to send to clients or public logs.

## 10. Logging: Record Needed Metadata, Not Credentials

Logs should help identify events and investigate failures without duplicating secrets.

Useful information typically includes:

- Request/execution ID.
- Service, operation, and dependency name.
- Permitted secret reference or logical alias.
- Secret version or rotation generation.
- Error code and exception class.
- Duration, retry count, and result category.
- Non-sensitive identity/workload ID.

Avoid logging:

- Passwords, access tokens, private keys, or certificate private material.
- `Authorization`/`Cookie` headers.
- Unredacted raw request/response bodies.
- Full connection strings.
- Sensitive bind parameters.
- Environment dumps or full process arguments.

### 10.1. Structured Logging

Structured logging allows attaching classification to fields. Example:

```json
{
  "event": "credential_resolution_failed",
  "executionId": "run-42",
  "dependency": "reporting-db",
  "credentialSource": "vault",
  "credentialVersion": "v12",
  "errorCode": "ACCESS_DENIED"
}
```

No secret value appears in the event. Log schemas should tag sensitive fields so collectors, exporters, and SIEMs continue enforcing policies.

### 10.2. Log Levels Are Not a Security Boundary

Logging a secret at `DEBUG` still leaks it if debug logging is turned on in production, shipped to a vendor, or retained long term. Never log plaintext at any level unless policy explicitly permits it.

### 10.3. Sampling Is Not Redaction

Logging only 1% of requests still exposes credentials for the sampled requests. Redact prior to sampling and exporting; sampling reduces event volume, not content-exposure risk.

## 11. Distributed Tracing, Baggage, and Metrics

Trace attributes and baggage can propagate across multiple services, sometimes crossing internal trust boundaries. Never place secrets in span names, attributes, baggage, or events.

Safer metadata example:

```text
credential.provider = "vault"
credential.version = "v12"
credential.kind = "database-password"
credential.resolution = "success"
```

Never attach `credential.value`, `Authorization` headers, or tokens to spans.

### 11.1. Metric Labels Must Not Contain Secrets or Sensitive Identifiers

High-cardinality metric labels increase cost, but the greater security risk is broadcasting tokens, emails, or customer IDs into broadly accessible metrics systems. Use only allowlisted labels with controlled cardinality.

### 11.2. Trace Exporters Are Data Sinks

Collectors, sampling services, and observability vendors all store or read telemetry data. Apply the same classification, encryption, access control, and retention policies as for log stores.

## 12. Debug Snapshots, Heap Dumps, and Crash Artifacts

Snapshots of ASTs, plans, or intermediate values can contain credentials if secrets were resolved too early or objects hold references to credentials.

Measures:

- Snapshot ASTs/plans before resolving secrets.
- If observation after resolution is required, record only metadata and redacted projections.
- Never dump raw request contexts or entire environments.
- Restrict permissions to download heap dumps, thread dumps, and crash artifacts.
- Encrypt artifacts at rest and in transit.
- Enforce TTLs and deletion per policy.
- Inspect artifacts before attaching them to tickets or sharing with vendors.

Heap dumps can contain plaintext in memory even when the application never logs secrets. Restrict who can trigger/download dumps and treat them as highly sensitive data.

## 13. Secrets in Environment Variables, Command Lines, and Process Diagnostics

Environment variables are convenient for runtime config, yet they can leak via process inspection, crash reports, diagnostic endpoints, or child processes depending on OS/container setup. Command-line arguments frequently show up in process listings and shell history.

Prefer:

- Workload identity and secret manager integration.
- File descriptors or mounted secret volumes with restricted permissions where appropriate.
- In-memory providers/APIs delivering credentials within narrow boundaries.
- Short-lived tokens over long-lived credentials.

If environment variables must be used, restrict process/container permissions, never print environments, avoid passing them to unnecessary subprocesses, and never embed values into shell commands or build logs.

### 13.1. Never Put Secrets in Command-Line Arguments

Avoid commands like `tool --password <secret>`. Shell history, process listings, and CI output can capture the value. Use stdin, protected file descriptors, credential helpers, or secret store integrations supported by the tool.

### 13.2. Never Commit `.env` Files Containing Secrets

Local files are handy for development but easy to commit or upload in artifacts. Use sample files with placeholders only, ignore secret files, and scan repositories/commit history per policy.

## 14. Templates, Interpolation, and Multi-Source Configuration

Declarative configurations are often rendered from templates, environments, overlays, and secret references. Template interpolation can substitute secrets into plaintext output; secrets can also leak when renderers print full contexts or store interpolated manifests.

Unsafe example:

```text
rendered = template("database.password=${DB_PASSWORD}")
logger.debug(rendered)
```

A safer approach keeps secret nodes/references separate and binds them into clients only at runtime; debug renderers substitute `<redacted>`.

### 14.1. Merges and Overrides Must Preserve Classification

When a configuration overlay changes a field from public to secret, `sensitive` metadata must follow the final value. Never let merges drop classification or convert `SecretRef` into a plaintext string.

### 14.2. Template Functions Can Accidentally Stringify Secrets

Do not expose `toString(secret)` or automatic interpolation on secret types. Secret objects should have explicit consumption APIs inside authorized boundaries, while general renderers emit only a redacted marker.

### 14.3. Rendered Output Is Not Automatically a Safe Artifact

A rendered manifest can hold plaintext even when the source template had only references. Audit build/deploy pipelines to avoid saving rendered manifests with secrets into workspaces, artifacts, or logs. If secrets must be delivered, use a dedicated protected channel.

## 15. Encryption at Rest and in Transit

Encryption protects secrets during storage or transit, but it does not replace access control and redaction. Applications must usually decrypt secrets to use them, meaning plaintext can still exist in memory.

Typical design elements:

- TLS for connections to secret managers and dependencies.
- Encryption at rest for secret stores, snapshots, and backups.
- KMS/HSM or key management services to protect encryption keys.
- Separating key-usage permissions from data-administration permissions.
- Rotating encryption keys and data encryption keys per policy.
- Auditing decrypt/access operations.

### 15.1. Envelope Encryption

Data encryption keys encrypt data; key-encryption keys in KMS protect data keys. This enables rotating protection keys without redesigning the entire data format. Manage versions and decrypt permissions carefully.

### 15.2. Plaintext in Memory

Java `String` values cannot be reliably overwritten because they are immutable and may be copied or retained. For secrets requiring tight lifecycle control, consider APIs accepting `char[]` or byte buffers that can be cleared after use, while recognizing libraries/drivers may still create internal copies.

### 15.3. Never Invent Custom Cryptography

Use vetted libraries and key management services. Never roll your own ciphers, modes, or key derivations. Choose algorithms, key sizes, and protocols following current platform standards.

## 16. Rotation, Expiration, and Revocation

Secrets need a lifecycle. Rotation replaces credentials with new versions; expiration bounds validity duration; revocation invalidates compromised or unneeded credentials.

A zero-downtime rotation workflow can:

1. Create a new credential version.
2. Grant workloads access to the new version.
3. Refresh clients/connection pools per policy.
4. Verify connections succeed with the new version.
5. Stop using the old version.
6. Revoke the old version after a grace period.
7. Audit and confirm no consumers still depend on the old version.

### 16.1. Secret Caches Must Be Version- and TTL-Aware

Caching reduces calls to the secret manager, yet overly long caching can keep rotated or revoked credentials in use. Caches need TTLs, invalidation, or refresh events. On auth failures, do not retry endlessly with the same stale credential.

### 16.2. Short-Lived Credentials

Short-lived credentials reduce impact upon exposure. Workload identities can exchange for tokens with limited scopes and TTLs. Handle token refresh, clock skew, and in-flight requests using older tokens.

### 16.3. Rotation Must Never Log Secrets

Log version, provider, result, and duration; never log old or new values. When rotation fails, diagnostics should identify the phase and reference without printing the secret manager's response body.

## 17. Redaction Must Be Consistent Across Representations

A secret can appear in many forms:

- Plaintext.
- URL-encoded or Base64.
- JSON-escaped.
- Header/value pairs.
- PEM blocks or multiline keys.
- Token hashes or prefixes.
- Connection URIs.

Regexes can miss encodings or newly introduced field names. Better practice is carrying sensitivity metadata from the source through ASTs, plans, serializers, loggers, and trace exporters.

### 17.1. Type/Classification-Based Redaction

Example data types:

```text
Secret<String>
Sensitive<Email>
Public<String>
```

Serializers can define rules so `Secret<T>` never renders its value; `Sensitive<T>` is masked/pseudonymized per policy; and `Public<T>` is displayed if the caller is authorized.

### 17.2. Fail Closed When Metadata Is Missing

If a serializer does not know whether a field is sensitive, artifacts that may leave internal boundaries should hide or refuse to serialize it by default. Never default unmarked fields to public in a secret-handling system.

### 17.3. Avoid Partial Masking That Enables Recovery

Showing the last few characters can aid key identification, yet it creates risk if the secret has low entropy or serves as an identifier. Display only purposefully designed fingerprints/aliases, never arbitrary substrings of secrets.

## 18. Error and Log Pipelines: Sanitize Across Layers

Redaction in the application logger alone is insufficient if a dependency logs requests beforehand or a collector stores raw payloads. Defense in depth can include:

1. Never put secrets into messages/exceptions in the first place.
2. Use typed secrets and safe formatters.
3. Sanitize exception chains and structured events.
4. Redact in logging/tracing exporters.
5. Configure reverse proxies, drivers, and client libraries not to log headers/bind values.
6. Restrict log store permissions and retention.
7. Scan logs/artifacts with sentinel tests.

These layers complement one another. If one layer is misconfigured, the others still reduce leakage risk.

## 19. Auditing Access Without Recording Secrets

Audits must answer who accessed which secret, when, from which workload, and with what outcome. Audit events should record:

- Principal/workload identity.
- Permitted secret reference or resource ID.
- Accessed version.
- Operation: read, rotate, revoke, deny.
- Timestamp, request ID, and source context.
- Outcome/error code.

Never write plaintext secrets, response bodies, or key material into audit events. Audit logs must resist modification/deletion per environment requirements and enforce proper retention.

## 20. Testing to Detect Secret Leakage

Test suites should create fake sentinel secrets, such as `TEST_SECRET_SENTINEL_7f31`, and pass them through paths under test. Sentinels are not real credentials; they help uncover anywhere values could surface.

Key tests:

| Area | Check |
|---|---|
| Config renderer | Config dump does not contain sentinel |
| AST/plan printer | Secret nodes show only references or `<redacted>` |
| Plan cache/serialization | Stores no plaintext secrets |
| SQL logging | Sensitive bind parameters do not appear |
| Exceptions | Messages, causes, and suppressed exceptions are sanitized |
| Application logs | Sentinel absent at every log level |
| Traces/spans/baggage | No secret attributes or headers |
| Metrics | Labels contain no secrets or payloads |
| Debug snapshots | Snapshots hold only safe projections |
| CI/build/deploy | Secrets never appear in outputs/artifacts |
| Crash/debug dumps | Access and retention are controlled |
| Rotation | Old/new values are never logged |

### 20.1. Testing the Entire Exception Graph

Create synthetic exceptions with the sentinel in cause messages and suppressed exceptions. Pass them through formatters/loggers/HTTP error mappers and scan the output. Tests inspecting only the outer exception message miss leaks inside cause chains.

### 20.2. Testing Negative Paths and Malformed References

Invalid secret references, missing permissions, or provider timeouts must not expose raw provider responses. Errors need stable codes and request IDs for investigation.

### 20.3. Testing Logs with Debug Enabled

Run tests with `DEBUG`/`TRACE` enabled because many leaks appear only in verbose logs. Check logging suppliers, `toString()`, config dumps, and SQL driver logging alike.

### 20.4. Secret Scanning in CI

Use secret scanners on source, commits, artifacts, and configurations. Scanners catch common credential patterns but do not prove the absence of secrets; combine them with schema policies, sentinel tests, and reviews.

## 21. When a Secret Leak Is Detected

Do not merely delete a log line or make a new commit. If a secret entered logs, artifacts, caches, or repository history, assume the credential may have been accessed.

Response procedure:

1. Identify the secret type, owner, scope, and systems that received the data.
2. Revoke or rotate the credential according to risk severity.
3. Inspect access audits for anomalous usage.
4. Restrict access to affected logs/artifacts.
5. Delete or shorten retention per policy and legal/audit constraints.
6. Purge caches, snapshots, build artifacts, and backups per procedure.
7. Search for copies in repository history, CI output, traces, and tickets.
8. Update redaction/tests to prevent recurrence.
9. Document and report the incident per organizational procedures.

Removing plaintext from a file does not make the old credential safe again. Rotation/revocation is what invalidates further use of an exposed credential.

## 22. Common Anti-Patterns

- Writing plaintext secrets into YAML/JSON or DSL literals.
- Resolving secrets inside parsers, compilers, or plan builders.
- Serializing secret values into ASTs, plan caches, or checkpoints.
- Treating base64 as encryption.
- Putting credentials in URLs or command-line arguments.
- Logging entire environments, request headers, or bind parameters.
- Returning raw exceptions from drivers/secret managers to clients.
- Redacting only fields named `password` while missing aliases/connection strings.
- Serializing objects first and regex-replacing secrets afterward.
- Using one admin secret across multiple workloads.
- Caching credentials without TTLs or rotation invalidation.
- Putting tokens/customer IDs into metric labels or trace baggage.
- Enabling `DEBUG` and assuming internal logs need no protection.
- Attaching uninspected heap dumps/snapshots to vendor portals or tickets.
- Scanning only source code while ignoring artifacts/logs.

## 23. Secret Leak Prevention Checklist

1. Are secrets clearly classified with `sensitive`/`secretRef` schema metadata?
2. Do specifications hold only references, never plaintext literals?
3. Are secrets resolved late at runtime within narrow boundaries?
4. Do workload identities have least-privilege access per secret path/key?
5. Are tenant, environment, and version verified during resolution/caching?
6. Are ASTs, logical/physical plans, and plan caches free of plaintext?
7. Does SQL use parameter binding with sensitive bind-value logging disabled?
8. Do config dumps and serializers use allowlists/safe projections?
9. Does redaction recurse across nested objects, arrays, exception causes, and suppressed exceptions?
10. Do client error responses return error codes/request IDs rather than raw dependency messages?
11. Do logs, traces, baggage, metrics, and audit events exclude secret values?
12. Are environments, process arguments, heap dumps, and crash artifacts controlled?
13. Do templates/interpolation/overlays preserve classification after rendering/merging?
14. Does the secret store support encryption, auditing, TTLs, rotation, and revocation?
15. Do caches use versioning/TTLs/invalidation and separate by identity/tenant?
16. Do snapshots/debug artifacts enforce redaction, access control, encryption, and retention?
17. Does CI run secret scanning and sentinel tests across all output paths?
18. Is there an incident response procedure to rotate/revoke and locate copies?

Preventing secret leaks in declarative systems requires controlling the entire data lifecycle, from configuration and DSL source to ASTs, plans, execution contexts, exceptions, logs, traces, and artifacts. Specifications should hold secret references; runtime resolvers verify workload identity and retrieve credentials inside minimal boundaries; renderers and telemetry emit only safe projections. Redaction must follow types/classifications and fail closed when metadata is missing. Combining least privilege, short-lived credentials, rotation, auditing, sentinel testing, and incident response reduces the risk of secrets being copied into places that are hard to purge.
