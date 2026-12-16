# Managing Secrets in Connectors, Logs, and Observability Tools

A dataflow pipeline typically connects to many systems: brokers, databases, object storage, APIs, secret managers, and observability tools. Each connection may require passwords, API keys, OAuth tokens, certificates, or private keys. These values must be provisioned strictly to the components that need them, given appropriate lifetimes, and protected across the entire processing lifecycle.

Risk does not reside solely in credential storage. A secret can accidentally leak into pipeline configuration, serialized closures, debug logs, exception messages, metric labels, trace attributes, baggage, dead-letter records, or checkpoints. Once inside an observability platform, secrets may be replicated across systems with far longer retention than intended.

This lesson belongs to the **Security and Resources** chapter of the DATAFLOW_PROGRAMMING module. It focuses on managing secrets in connectors, logs, and observability tools: classifying secrets, workload identities, runtime retrieval, credential lifecycles and rotation, protecting graphs/closures/checkpoints, redacting logs/metrics/traces, auditing, testing, and incident response.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish secrets, configuration, and sensitive business data.
2. Identify potential credential leakage points in a dataflow pipeline.
3. Design secret delivery flows from a secret manager to connector runtimes.
4. Use workload identities and least privilege instead of static credentials.
5. Avoid serializing secrets into pipeline options, closures, task graphs, and checkpoints.
6. Manage tokens, passwords, API keys, certificates, and private keys across their lifecycle.
7. Rotate credentials without unplanned pipeline downtime.
8. Design structured logs using allowlists.
9. Keep secrets out of metric labels, trace attributes, baggage, and MDC.
10. Control access and retention for observability data.
11. Test redaction, rotation, authorization, and failure paths.
12. Respond when credentials are exposed or misused.

## 2. Secrets, Configuration, and Sensitive Data

Not all configuration is a secret. Accurate classification selects the right storage and access controls.

| Category | Examples | Handling |
| --- | --- | --- |
| Public configuration | Stage names, batch sizes, public endpoints | Can reside in regular config |
| Operational configuration | Timeouts, retry counts, worker counts | Versioned and change-controlled |
| Secret | Passwords, API keys, bearer tokens, private keys | Secret manager, narrow permissions, rotation |
| Sensitive business data | Emails, account numbers, addresses, transactions | Data classification, masking, access control |
| Cryptographic material | Encryption keys, signing keys, certificate private keys | KMS/HSM or dedicated secret stores |

Secrets typically grant authentication, decryption, signing, or resource access. Anyone holding a secret can act with the privileges of the identity owning that secret.

Personal or sensitive business data also needs protection, though it is not always a credential. An event carrying a customer email is not an API key; yet logs or traces exposing emails can still violate data policies.

### 2.1. Common Secrets in Dataflows

- Database usernames/passwords.
- Broker SASL passwords or tokens.
- API keys and OAuth client secrets.
- Access tokens and refresh tokens.
- TLS client certificates and private keys.
- Keystore/truststore passwords.
- Cloud service account credentials.
- Encryption/signing keys.
- Webhook signing secrets.

Never place secret values inside metric variable names, stage names, URL query parameters, or business messages.

## 3. Threat Model and Protection Boundaries

A pipeline may span multiple trust boundaries:

~~~mermaid
flowchart LR
    A["Deployment identity"] --> B["Secret manager"]
    B --> C["Worker runtime identity"]
    C --> D["Connector"]
    D --> E["External service"]
    C --> F["Logs / metrics / traces"]
    D --> F
    E --> G["Audit records"]
~~~

Assets to protect:
- Secrets stored in the secret manager.
- Secrets transmitted over the network.
- Temporary credentials in memory.
- Token caches and connection pools.
- Connector configuration.
- Logs, traces, metrics, dumps, and checkpoints.
- Audit records of secret accesses.

Common threats:
- Credentials committed to source or container images.
- Secrets printed by exceptions, debug logs, or HTTP wire logs.
- Pipeline options or closures serialized with embedded credentials.
- Workers over-privileged to read unrelated secrets.
- Expired tokens failing to refresh.
- Secret rotation leaving connection pools stuck on old credentials.
- Trace baggage or metric labels leaking tokens.
- Unauthorized access to heap dumps or diagnostic artifacts.

Protection must span the control plane, worker runtime, and observability plane. Merely encrypting secrets at rest does not stop an application from printing a secret to logs after decryption.

## 4. Principles of Secret Management

Sound designs follow these principles:

1. Never store secrets in source code, Git, Dockerfiles, image layers, or build artifacts.
2. Never pass secrets via command-line arguments visible in process lists and diagnostic tools.
3. Use workload identities or managed identities so workers authenticate to secret managers.
4. Grant each workload read access only to the exact secrets it needs.
5. Fetch secrets only when initializing or refreshing connectors.
6. Retain secrets in memory for the shortest time feasible.
7. Never write secrets into logs, metrics, traces, baggage, MDC, or event payloads.
8. Use TLS in transit and encryption at rest.
9. Version and rotate credentials on schedule or during incidents.
10. Audit secret reads, modifications, and usage.
11. Restrict access to observability data and diagnostic artifacts.
12. Maintain revocation, rotation, and recovery procedures for exposed secrets.
13. Enable secret scanning in CI across both new diffs and repository history per organizational policy.

Never treat encrypting a string before logging as redaction. If logs can be decrypted or decryption keys live nearby, the secret remains exposed.

## 5. The Secret Lifecycle

A secret moves through several stages:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Stored: Store securely
    Stored --> Granted: Grant workload access
    Granted --> Retrieved: Runtime fetch
    Retrieved --> Used: Authenticate connector
    Used --> Rotated: New version issued
    Rotated --> Retired: Old credential disabled
    Used --> Revoked: Incident or access removal
    Retired --> [*]
    Revoked --> [*]
~~~

### 5.1. Creation and Storage

Generate credentials via an identity system or secret manager. Avoid building passwords/tokens from fixed string concatenation or non-cryptographic random generators.

Never write secrets to:
- Repositories.
- Sample config files.
- CI output.
- Build logs.
- Container images.
- Shared artifacts.
- Unprivileged tickets or chat channels.

Environment config files can be convenient in local development, yet are not secret vaults. If used locally, protect file permissions, exclude from Git, and do not share copies.

Environment variables serve as temporary injection mechanisms in some runtimes, though they can still surface in process inspection, crash dumps, or child processes. When unavoidable, restrict read permissions, scope, and lifetimes; prefer workload identity with a secret manager when supported.

### 5.2. Granting Access

Grant permissions to workload identities rather than shared developer identities. Workers should only read secrets needed by that pipeline's connectors.

If a pipeline runs multiple connectors, separate identities or permissions per connector to shrink blast radius on compromise.

### 5.3. Retrieval and Usage

Fetch secrets at runtime near connector initialization or token refresh. Avoid fetching per record unless required, which adds latency, cost, and load on the secret manager.

Avoid keeping copies across many objects or unbounded caches without TTLs. If a connector uses long-lived credentials, prefer APIs accepting a token supplier/refresh callback rather than storing secret strings across layers.

### 5.4. Revocation and Expiration

Credentials can expire, be revoked, or be replaced. Applications must distinguish:
- Authentication failures due to expired credentials.
- Authorization failures due to missing permissions.
- Network failures.
- Service unavailability.
- Secret manager unavailability.

Do not retry 401/403 indefinitely. Continuously retrying bad credentials generates load and masks misconfiguration.

## 6. Workload Identity and Least Privilege

Workload identity lets workers prove identity to clouds/services without carrying static service account keys.

Typical flow:

1. Worker starts with a runtime identity.
2. Identity provider issues a short-lived token.
3. Worker presents the token to the secret manager.
4. Secret manager evaluates IAM/policy.
5. Worker receives the authorized secret version.
6. Worker uses the credential to initialize the connector.

Benefits:
- No distributing long-lived keys to every worker.
- Permissions revocable per workload.
- Clear audit trail of who read each secret.
- Short-lived tokens expire and refresh cleanly.

### 6.1. Least Privilege

Never grant every worker read access to the entire secret store. Scope by:
- Project/account or namespace.
- Specific secret.
- Permitted version.
- Allowed actions (access, update, rotate).
- Environment (`dev`/`test`/`prod`).

Separate permissions for creating secrets, reading secrets, and administering policies whenever possible. Pipeline runtimes typically only need read access to specific versions—never create or delete.

### 6.2. Separating Submitter Identity and Worker Identity

The pipeline submitter and the executing worker may be distinct identities. The submitter needs permission to deploy jobs; the worker needs runtime access to sources, sinks, and secrets.

Never implicitly grant the submitter's privileges to all workers. Explicitly specify the runtime service account used by runners and connectors.

## 7. Fetching Secrets at Runtime

Pipeline graphs should carry references to secrets, never secret values.

~~~mermaid
sequenceDiagram
    participant P as Pipeline submitter
    participant G as Dataflow graph
    participant W as Worker runtime
    participant I as Workload identity
    participant S as Secret manager
    participant C as Connector
    P->>G: Submit config with secret reference
    G->>W: Schedule transform
    W->>I: Obtain short-lived identity token
    I-->>W: Runtime identity
    W->>S: Access allowed secret version
    S-->>W: Secret payload
    W->>C: Initialize authenticated connection
    C-->>W: Ready
~~~

A reference can be a secret name and version, such as a secret manager resource identifier. References are not credentials, though they can still expose system names, environments, or internal structure; log them only if policy allows.

Never embed secrets directly inside:
- `PipelineOptions`.
- Transform constructors.
- `DoFn` fields.
- Lambda captures.
- Static constants.
- Environment variables copied into the graph.
- Serialized task descriptors.

### 7.1. Pipeline Options Hold Only References

Configuration example:

~~~java
import java.net.URI;

record ConnectorConfig(
    URI endpoint,
    String secretVersionName,
    String databaseName
) {}
~~~

`secretVersionName` is the resource reference workers use to fetch the secret. Avoid `password` or `apiKey` fields in `PipelineOptions`. Avoid passing credentials via job command-line flags.

### 7.2. Creating Connectors in Worker Lifecycle

In frameworks with setup/teardown lifecycles, fetch secrets and initialize clients inside worker runtime hooks, then close clients cleanly during teardown. Never fetch secrets on the submission host and serialize clients or credentials into the graph.

If workers can restart, setup logic must re-initialize connectors cleanly. If the secret manager is temporarily unavailable, use bounded retries with backoff and emit initialization failure metrics.

## 8. Java 17: Bootstrapping Connectors with Secret References

The following example uses interfaces to decouple the secret provider from the connector. Secrets return as a `char[]` and are zeroed out from the application buffer once the factory opens the connector.

~~~java
import java.net.URI;
import java.util.Arrays;
import java.util.Objects;

record ConnectorConfig(
    URI endpoint,
    String secretVersionName
) {}

interface SecretProvider {
    char[] readChars(String secretVersionName);
}

interface AuthenticatedConnector extends AutoCloseable {
    void send(Event event);

    @Override
    void close();
}

interface ConnectorFactory {
    AuthenticatedConnector open(URI endpoint, char[] credential);
}

record Event(String id, String payload) {}

final class ConnectorBootstrap {
    static AuthenticatedConnector open(
            ConnectorConfig config,
            SecretProvider secretProvider,
            ConnectorFactory connectorFactory) {

        Objects.requireNonNull(config);
        Objects.requireNonNull(secretProvider);
        Objects.requireNonNull(connectorFactory);

        char[] credential =
            Objects.requireNonNull(
                secretProvider.readChars(config.secretVersionName()),
                "secret provider returned null"
            );

        try {
            return connectorFactory.open(config.endpoint(), credential);
        } finally {
            Arrays.fill(credential, '\0');
        }
    }
}
~~~

The `ConnectorFactory` contract here requires the adapter to use `credential` only during initialization without retaining references to the input array. Real libraries may copy credentials internally; review library documentation and bound the lifetime of any internal copies.

If a library accepts only `String`, its contents cannot be cleared from the heap afterward. In that case:
- Convert at a narrow boundary.
- Keep the `String` out of configs, logs, and contexts.
- Minimize copies and reference lifetimes.
- Use the library's credential refresh hooks if provided.
- Protect heap dumps and diagnostic artifacts.

Zeroing a `char[]` only reduces the lifetime of application-managed copies; it does not guarantee every copy inside the JVM or native libraries is erased.

## 9. Credentials in Connectors and Connection Pools

Connectors often outlive individual requests. Identify when credentials are used:
- When creating the client.
- When opening each connection.
- When refreshing tokens.
- When reconnecting.
- When retrying requests.

In database connection pools, rotating a secret in the secret manager does not automatically update passwords on already-open connections. You need a mechanism to open new connections with new credentials and phase out old connections per policy.

### 9.1. Do Not Log Connection Strings Containing Passwords

URLs can carry userinfo or sensitive query parameters. Never log connection strings containing usernames/passwords verbatim.

Logs should record:
- Connector type.
- Normalized host if permitted.
- Classified database/schema identifier.
- Operation.
- Outcome.
- Duration.
- Error category.

Never log userinfo, tokens, passwords, signed query strings, or full request URLs when URLs can carry credentials.

### 9.2. HTTP Clients and Headers

Treat these headers as sensitive:
- `Authorization`.
- `Proxy-Authorization`.
- `Cookie`.
- `Set-Cookie`.
- `X-Api-Key`.
- Internal headers carrying bearer tokens or signed credentials.

Never enable full header/body wire logging in production without an allowlist filter. An HTTP interceptor dumping full requests leaks tokens even if application loggers never print secrets.

### 9.3. TLS and Certificates

Public certificates are not necessarily secrets, whereas private keys and keystore passwords are. Truststores containing CA certificates may be sensitive config depending on the environment.

Protect private keys, restrict file permissions, rotate certificates, and validate chains/hostnames properly. Never disable certificate validation to resolve connection errors.

## 10. Do Not Serialize Secrets into Graphs, Closures, and State

Dataflow runtimes may serialize transforms, closures, options, or state to distribute work to workers. If a secret sits inside the object graph, it can be copied into:
- Job submission payloads.
- Worker task descriptors.
- Retry/recovery metadata.
- Checkpoints/savepoints.
- Heap dumps.
- Debug snapshots.
- Serialized closures.

~~~mermaid
flowchart TD
    A["Application config"] --> B["Pipeline graph"]
    B --> C["Serialize transform / closure"]
    C --> D["Worker task"]
    D --> E["Checkpoint / retry metadata"]
    S["Secret reference only"] --> B
    M["Runtime secret fetch"] --> D
    M --> X["Connector memory"]
~~~

Principles:
- Graphs hold only secret references.
- Workers authenticate via runtime identity.
- Secrets are fetched after worker initialization.
- Never capture credentials in lambdas or serialized objects.
- Never write secrets into keyed state, event payloads, or side outputs.

### 10.1. Lambda Captures

Lambdas can capture variables from enclosing scopes. When frameworks serialize closures, captured fields become part of the serialized payload.

Never write pipeline construction logic where a closure captures a password or token. Capture non-secret identifiers instead and retrieve credentials inside runtime lifecycle methods.

### 10.2. Checkpoints and State

Checkpoints may be retained long-term and replicated. Never store tokens, passwords, or private keys in state. If authentication state must be tracked, prefer non-secret references or metadata and acquire fresh credentials on restore.

If state must hold sensitive business data, apply dedicated encryption, access controls, and retention. Do not confuse that with storing credentials.

## 11. Secrets in CompletableFuture and Reactive Streams

Asynchrony complicates credential lifecycle tracking because callbacks run on different threads or long after the initial call.

### 11.1. CompletableFuture

Avoid capturing secrets in long-lived lambdas:

The snippet below intentionally illustrates an anti-pattern where `secret` is captured and retained with the asynchronous closure:

~~~java
// Avoid capturing a raw credential in an asynchronous closure.
CompletableFuture.supplyAsync(
    () -> client.callWithCredential(secret),
    ioExecutor
);
~~~

If the closure lingers, the secret lingers on the heap. Instead, let the client manage token refreshes or invoke a credential provider at dispatch time.

Never put secrets into `ThreadLocal` or MDC to pass across callbacks. Context propagation copies contexts across workers; placing credentials there spreads secrets across threads and logs.

### 11.2. Reactive Streams

Subscribers receive events and process them asynchronously. Never attach credentials to events or Reactor/stream contexts to pass downstream through operators. Contexts should hold only correlation IDs, controlled tenant metadata, or appropriate trace contexts.

Perform authentication at the connector boundary via a scoped credential provider. On subscription cancellation, close resources and cancel refresh tasks per lifecycle.

### 11.3. Securing Context Propagation

MDC, `ThreadLocal`, and tracing contexts may copy across executors. Define an allowlist of propagatable fields. Never propagate:
- Passwords.
- API keys.
- Bearer/refresh tokens.
- Private keys.
- Cookies.
- Full `Authorization` headers.

## 12. Safe Logging: Allowlists Over Dumping Whole Objects

Safe logging explicitly selects which fields may be emitted. Never serialize full requests, responses, connector configs, or raw exception objects without sanitization.

~~~java
final class SafeConnectorLogging {
    record SafeConnectorLog(
        String connector,
        String operation,
        String outcome,
        String errorType,
        long durationMillis
    ) {}

    static SafeConnectorLog success(
            String connector,
            String operation,
            long durationMillis) {
        return new SafeConnectorLog(
            connector,
            operation,
            "success",
            null,
            durationMillis
        );
    }
}
~~~

This models safe structured logging. Real loggers emit only approved fields, omitting request headers/bodies, sensitive secret references, and raw exception messages.

### 12.1. Avoid Logging Raw Exceptions

Exception messages may include:
- URLs with passwords or tokens.
- SQL statements with sensitive literals.
- HTTP headers.
- Request bodies.
- Internal paths.
- Connection strings.
- Business payloads.

Operational logs can record exception class, standardized error code, operation, and correlation ID. Detailed stack traces should only go to restricted systems after verifying exceptions contain no secrets. Many SDKs log full requests when debug logging is enabled; configure dependency loggers explicitly.

### 12.2. Masking Does Not Replace Allowlists

Regex-based masking can miss new formats or encodings—such as tokens inside URL-encoded bodies or custom headers. Prefer field allowlists first; treat masking as defense in depth.

When masking business fields, use tested rules and avoid logging partial prefixes/suffixes of secrets merely for convenience.

## 13. Redacting URLs, Headers, and Payloads

When logging endpoints, parse the URL and keep only approved scheme, host, and path. Strip:
- Userinfo.
- Query parameters.
- Fragments.
- Signed URL tokens.
- Credentials embedded in paths if path tokens are used.

For headers, apply an allowlist such as `content-type` or classified request IDs. Avoid pure denylists, since new credential headers can appear before being added to the blocklist.

For payloads:
- Never log full events.
- Pick approved technical fields.
- Mask or omit personal data.
- Bound field lengths.
- Do not log failing payloads if they may hold credentials.

## 14. Protecting Metrics and Labels

Metric backends often retain data for a long time and grant access to many teams. Never put secrets in metric names, labels, or exemplars.

Never use:
- Authorization tokens as labels.
- API keys as labels.
- Passwords or confidential certificate serials.
- Full URLs with signed queries.
- Raw tenant/customer identifiers when cardinality or privacy forbids it.

Use bounded-cardinality labels:
- Connector type.
- Operation.
- Environment.
- Region.
- Outcome category.
- Standardized error class.

For example, a safe metric counts failures by connector and error category without exposing credentials or raw endpoints.

## 15. Protecting Traces, Baggage, and Span Attributes

Traces traverse multiple services and export to collectors/backends. Attributes or baggage can be copied onto many spans.

Never place secrets in:
- Span names.
- Span attributes.
- Baggage.
- Custom trace state.
- Event annotations.
- Exception messages.
- HTTP header capture.

Strip `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, and `X-Api-Key` from auto-instrumentation capture.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;

final class ConnectorTracing {
    static void recordConnectorFailure(
            Span span,
            String connectorName,
            Throwable error) {

        span.setAttribute("connector.name", connectorName);
        span.setAttribute(
            "error.type",
            error.getClass().getSimpleName()
        );
        span.setStatus(StatusCode.ERROR);
    }
}
~~~

This records only connector name and exception type. Avoid calling `recordException` with raw exceptions when messages or stacks might hold credentials. If exception events are needed, build sanitized payloads containing only permitted fields.

### 15.1. Correlation IDs Are Not Credentials

Correlation IDs or trace IDs link logs and spans; they must never serve as authentication tokens. Never put tokens into baggage just to pass them between services.

### 15.2. Sampling and Retention

Sampling lowers stored trace volume but is not redaction. Sampled traces can still contain secrets. Redaction must run before data is exported or persisted.

## 16. MDC, Thread Dumps, Heap Dumps, and Diagnostic Artifacts

Secrets can leak outside normal business logs:
- MDC or `ThreadLocal`.
- Thread dumps containing thread names or stack arguments.
- Heap dumps containing credential `String`s or byte arrays.
- JFR events or profiler snapshots.
- Crash reports.
- Core dumps.
- Checkpoints and savepoints.
- Dead-letter queues.
- Connector debug snapshots.

Controls:
- Never embed credentials in thread names or MDC.
- Restrict access to dumps and artifacts.
- Encrypt storage holding diagnostic artifacts.
- Enforce appropriately short retention.
- Audit artifact downloads and views.
- Never upload dumps to external services without approval.
- Purge investigation copies per retention once resolved.

Heap dumps can contain credentials even when applications never log them. Access controls for heap dumps should approach those of the secrets themselves.

## 17. Credential Rotation and Refresh

Rotation replaces an old credential with a new one. A safe workflow avoids both downtime and leaving old credentials active too long.

~~~mermaid
sequenceDiagram
    participant M as Secret manager
    participant W as Worker
    participant C as Connector
    participant S as External service
    M->>M: Create version N+1
    W->>M: Fetch new version
    W->>C: Initialize new client/connection
    C->>S: Authenticate with new credential
    S-->>C: Authentication accepted
    W->>W: Switch traffic to new client
    W->>C: Drain and close old client
    M->>M: Revoke old credential
~~~

Typical strategy:
1. Provision the new credential.
2. Allow the service to accept both old and new credentials during overlap if supported.
3. Update the secret manager version/alias.
4. Workers refresh or instantiate new connectors.
5. Verify authentication succeeds.
6. Shift traffic to the new client.
7. Drain old connections.
8. Revoke the old credential.
9. Inspect logs, audits, and auth error metrics post-rotation.

### 17.1. Version Pinning vs. Latest Alias

Pinning a specific version makes deployments reproducible, though rotation requires a rollout. A `latest` alias lets workers pick up new versions automatically, requiring explicit refresh schedules and cache TTLs.

Choose based on workload:
- Short batch jobs can pin versions at launch.
- Long-running streaming jobs need controlled refreshes or rolling restarts.
- Short-lived tokens should use auto-refreshing token providers before expiry.

Never cache secrets indefinitely if rotation must take effect promptly.

### 17.2. Connection Pools

Open connections can continue operating with old credentials after rotation. This is acceptable during transition, provided drain duration is bounded and revocation timing is defined.

If a pool does not support live refresh, spin up a new pool, verify health, shift traffic, and close the old pool.

### 17.3. Avoiding Refresh Storms

If many workers detect an expired token together, they can hammer the secret manager or identity provider at once. Refresh ahead of expiry with jitter, single-flight coalescing, or worker-scoped TTL caches. Never retry an expired token endlessly.

## 18. Auditing and Observability Access Control

Audits must answer:
- Which identity read the secret?
- Which secret/version was accessed?
- When and from where?
- Which policy granted access?
- Who modified or revoked the secret?
- Who accessed logs, traces, heap dumps, and checkpoints?

Separate permissions for:
- Reading operational logs.
- Viewing detailed traces.
- Downloading heap dumps.
- Reading secrets.
- Administering secrets.
- Changing retention or export sinks.

Permission to read logs does not imply permission to read secrets. Permission to debug pipelines must not grant broad authority to download arbitrary production dumps.

## 19. Testing Secret Handling

Verify these contracts:

| Test | Expected result |
| --- | --- |
| Secret reference in config | No secret values in serialized config |
| Worker runtime fetch | Only authorized identities can read |
| Unauthorized access | Denied and audited |
| Connector initialization | Secret does not appear in logs |
| Exception containing dummy token | Redaction/allowlist omits token |
| HTTP wire logging | Authorization/cookie/API key stripped |
| Metric labels | No secrets or raw credentials |
| Trace attributes/baggage | No credentials |
| Rotation | Workers transition to new credential |
| Revocation | Old credential rejected after policy cutoff |
| Retries | No refresh storms or logged tokens |
| Checkpoint/restore | No credentials serialized into state |
| Heap dump access | Restricted to authorized group |
| DLQ | No secrets beyond permitted schema |
| CI secret scanning | Catches credentials added in diffs/repos |

### 19.1. Using Canary Secrets in Tests

Create a recognizable dummy string, such as `TEST_SECRET_DO_NOT_LOG_9f3a`. Push it through failure paths:
- Authentication failures.
- Timeouts.
- Retries.
- Exceptions.
- Debug logging.
- Trace exports.
- Dead-letter routes.

Scan all test outputs to verify the canary never appears. Never use real production credentials as test fixtures.

### 19.2. Testing Rotation

Simulate:
1. Worker reads version A.
2. Secret manager switches alias to version B.
3. Worker refreshes per policy.
4. New connector authenticates with B.
5. Old connector drains.
6. Version A is revoked.
7. Pipeline continues processing without error spikes.

## 20. Responding to Exposed Secrets

When a secret is discovered in logs, traces, repositories, or artifacts:

1. Identify credential type, permission scope, and affected resources.
2. Revoke or rotate the credential per emergency procedure.
3. Block or restrict suspicious identities if needed.
4. Inspect audit logs for unauthorized usage.
5. Locate all copies: log backends, trace stores, CI artifacts, dumps, DLQs, caches, and repo history.
6. Restrict access to copies and handle per retention/incident policy.
7. Preserve audit evidence needed for investigation; never delete trails outside procedure.
8. Fix the leak source and add a regression test.
9. Verify the new credential works and the old one is disabled.
10. Document root cause, scope, and remediation.

Simply deleting log lines from a dashboard does not revoke the credential. Once exposed, revoke/rotate even after hiding visible logs.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting passwords in `PipelineOptions` | Secrets leak into graph/job metadata | Pass secret references only |
| Fetching secrets on submitter machine | Credentials serialized into worker tasks | Fetch at worker runtime |
| Capturing tokens in closures | Credentials retained or serialized | Use runtime providers |
| Logging full requests/responses | Exposes headers/bodies | Allowlist and redact |
| Logging raw exception messages | URLs/SQL/headers may leak secrets | Log standardized error types/codes |
| Placing tokens in trace baggage | Tokens spread across services | Propagate only essential trace context |
| Using secrets as metric labels | Leakage and high cardinality | Use bounded, non-sensitive labels |
| Caching secrets indefinitely | Rotation has no effect | Controlled TTL/refresh |
| Rotating only in secret manager | Connection pools keep old credentials | Recreate/drain clients |
| Granting read access to entire secret store | Large blast radius | Least privilege |
| Using env/CLI as a vault | Exposed via process inspection or dumps | Workload identity and secret manager |
| Assuming regex masking suffices | Misses new formats | Allowlist first, masking as backup |
| Opening heap dumps to all developers | Credentials in memory exposed | Access control, encryption, auditing |
| Retrying 401 infinitely | Adds load and hides broken credentials | Bounded refresh, error classification |

## 22. Practice Exercise

A streaming pipeline reads `OrderEvent` from a broker, writes to a database, and calls a partner API. It runs continuously across multiple workers, each using a database password and API token. Logs and traces export to a centralized observability backend.

Current state:
- The database password sits in a config file packaged with the job.
- The API token is passed to a transform constructor.
- An HTTP debug logger logs all headers.
- An exception handler logs full request URLs.
- Tokens are placed into MDC for async callbacks.
- Secret rotation requires restarting the entire job.

Requirements:

1. Classify each config item as public config, secret, or sensitive data.
2. Design workload identity so workers read only their required secrets from a secret manager.
3. Refactor `PipelineOptions`/transform constructors to carry only secret references.
4. Identify where connectors initialize and where credentials refresh.
5. Propose how to handle short-lived API tokens and database connection pools during rotation.
6. Design an allowlist log format for connector operations.
7. Identify which headers and URL components must be redacted.
8. Remove secrets from MDC, `CompletableFuture` closures, and Reactive Streams contexts.
9. Propose safe metric labels and trace attributes.
10. Design an audit policy for secret access and heap dumps.
11. Write a canary-secret test covering timeouts, retries, exceptions, and DLQ.
12. Outline a rotation/revocation procedure if a token leaks into the trace backend.
13. Explain how to verify checkpoints/serialized graphs contain no credentials.
14. Propose a zero-downtime credential rollout.

### Reference Hints

- Worker runtime identity reads secrets by resource reference with least privilege.
- Keep secrets out of graphs, closures, state, and checkpoints.
- Connectors fetch credentials at runtime; use auto-refreshing clients where available.
- Database pools open fresh connections and drain old ones.
- HTTP loggers record only allowlisted headers; drop `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, and `X-Api-Key`.
- Log standardized exception types/error codes; never log raw URLs or messages.
- MDC/trace baggage carry only non-secret correlation metadata.
- Metric labels use `connector`, `operation`, `outcome`, and `error_category`.
- Canary tests scan logs, traces, metrics, DLQs, and artifacts.
- On token exposure, revoke/rotate, inspect audits, restrict access to copies, and preserve forensic evidence.
- Rotation uses dual-credential overlap, worker refresh, traffic switch, and old version revocation.

## 23. Key Takeaways

- Secrets include passwords, API keys, bearer/refresh tokens, private keys, and authentication credentials; sensitive business data requires separate policies.
- Workload identities and least privilege eliminate distributing long-lived keys.
- Pipeline graphs, options, closures, and checkpoints must hold only secret references.
- Workers fetch secrets at runtime and minimize in-memory retention.
- Connectors and connection pools need refresh/rotation plans, not just updating the secret manager.
- Never log uncontrolled full URLs, headers, payloads, or exception messages.
- Metric labels, trace attributes, baggage, and MDC must never contain credentials.
- Sampling is not redaction; filter before export.
- Heap dumps, thread dumps, JFR files, checkpoints, and DLQs can also contain sensitive data.
- Rotation needs versioning, overlap, refresh, connection draining, and revocation.
- Audits must track secret reads/changes and access to observability artifacts.
- When a secret leaks, revoke/rotate credentials, track down copies, and preserve evidence per incident policy.

Managing secrets in dataflows requires controlling **where secrets are created, which identities may read them, when connectors use them, and everywhere data might be copied**. Keeping credentials out of graphs and observability payloads, combined with runtime identities, rotation, and allowlist logging, dramatically lowers secret exposure risk in distributed pipelines.
