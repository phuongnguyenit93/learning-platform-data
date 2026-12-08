# Secret Injection Without Logging

In the **Deployment and Runtime** chapter of the `SECURITY_API_SECURITY` module, secrets must be delivered to the application at runtime without appearing in logs, traces, metrics, pipeline outputs, or diagnostic tools. Secrets can include database passwords, API keys, signing keys, private keys, access tokens, webhook secrets, or service-to-service credentials. A single accidental write to centralized logs, CI/CD consoles, or support bundles can cause a secret to be copied and retained far longer than the lifetime of the process.

**Secret injection** is the method of supplying secret values to a workload at deployment or runtime, typically via workload identity, secret managers, environment variables, file mounts, CSI drivers, or sidecars. Injection solves secret distribution; it does not by itself guarantee that secrets remain confidential once received by the application. Applications, libraries, shell scripts, agents, runtime diagnostics, and observability systems can all accidentally leak values.

The guiding principle throughout is: **read secrets only in the component that needs them, retain them only for the required scope and duration, and never emit secret values into any log or telemetry channel.** Do not rely on a string-masking filter at the end of a pipeline as a substitute for controlling leaks at the source.

## Where Can Secrets Leak?

Secrets rarely appear in intentional business logs, yet they frequently slip into side channels:

| Origin point | Risk example |
|---|---|
| Build and CI/CD | `echo $DB_PASSWORD`, shell tracing `set -x`, command lines containing secrets, task debug output |
| Container image | Secrets placed in `Dockerfile ARG/ENV`, layers, build cache, or configuration files copied into the image |
| Deployment manifest | Literal secrets in Helm values, manifests, ConfigMaps, annotations, or template rendering output |
| Startup | Application printing the entire environment, config objects, datasource URLs, or security properties |
| Application logging | Logging request headers, exceptions, `toString()` objects, configurations, or payloads containing credentials |
| HTTP/database client | Wire logging, debug mode, or connection errors containing `Authorization` headers or connection strings |
| Shell and entrypoint | `set -x`, `env`, `printenv`, `curl -v`, command-line arguments, or scripts echoing variables |
| Health/diagnostics | Environment/configuration endpoints, heap dumps, thread dumps, support bundles, or crash reports |
| Observability | Trace attributes, baggage, span events, metric labels, or log enrichment containing secrets |
| Sidecar/agent | Secrets printed in logs when fetching, refreshing, mounting, templating, or reporting errors |
| Broker and events | Secrets copied into messages, dead-letter queues, retry payloads, or audit events |

A secret masked in a CI UI may still exist in artifacts, raw job logs, command arguments, caches, or subprocess logs. Masking is a useful mitigation layer, not a reliable standalone security boundary.

## Designing the Secret Path

Before choosing an injection method, identify which workload uses which secret, its purpose, required permissions, lifetime, and revocation mechanism. Do not distribute a single shared credential across an entire environment if individual services need only a subset of permissions.

### 1. Prefer workload identity and short-lived credentials

When supported by the platform, prefer workload identity, managed identity, or workload authentication mechanisms so the application fetches short-lived credentials from a secret manager. This reduces storing long-lived secrets in manifests and allows scoping access by service/environment.

Example flow:

```mermaid
flowchart TD
    A[Workload starts] --> B[Platform workload identity]
    B --> C[Authenticate to secret manager]
    C --> D[Authorize exact secret and operation]
    D --> E[Fetch short-lived credential]
    E --> F[Use in memory or protected file]
    F --> G[Renew / rotate before expiry]
    G --> C
```

Workload identities must still be scoped by namespace, service account, audience, environment, and resource. Do not grant permission to read every secret in a project simply because a workload needs one database password.

### 2. Prefer read-only file mounts when supported by the application

File mounts generally avoid placing secrets on command lines and reduce several risks associated with environment variables. Files can be mounted into a directory readable only by the application, with minimal filesystem permissions and read-only mode.

Kubernetes example using a Secret volume:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: billing-api
spec:
  serviceAccountName: billing-api
  containers:
    - name: app
      image: registry.example.com/billing-api:1.0.0
      volumeMounts:
        - name: db-credential
          mountPath: /run/secrets/database
          readOnly: true
  volumes:
    - name: db-credential
      secret:
        secretName: billing-api-database
        defaultMode: 0400
        items:
          - key: username
            path: username
          - key: password
            path: password
```

The manifest above only references the Secret object; it contains no credential values. In Kubernetes, Secret volumes are provisioned by kubelet via in-memory storage; verify the behavior of the platform and node runtime in use. Kubernetes Secrets are base64-encoded by default in API representations, which is not equivalent to secure encryption. Configure encryption at rest for the control plane datastore, least-privilege RBAC, node protection, and restricted Secret read access.

Check the actual UID/GID of the container and parent directory permissions. `0400` works only if the process runs as the matching owner; if group access is used, configure minimal required permissions and verify no other container can read the mount. Avoid mounting secrets into all containers or shared volumes accessible to multiple workloads.

### 3. Environment variables are a conditional option only

Some platforms and libraries only support configuration via environment variables. When required, inject only the exact needed keys from secret references, never dump the environment, and avoid passing variables unnecessarily across subprocesses.

Kubernetes example referencing a specific key:

```yaml
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: billing-api-database
        key: password
```

Environment variables can leak through process inspection, `/proc`, crash dumps, diagnostic bundles, child processes, or logs when scripts enable tracing. Accessibility depends on the OS, user, container runtime, and node permissions; do not assume only the main process can read them. If using environment variables, restrict process access, disable core dumps when unnecessary, limit `exec`/debug access into containers, and avoid running the application under the same user as untrusted processes.

Never place secrets in command-line arguments such as `--password=...`; command lines are easily observable via process lists and diagnostic tooling. Do not put secrets in annotations, labels, pod names, URLs, JVM system properties exposed in diagnostics, or shell history.

### 4. Considering CSI drivers, agents, and sidecars

A Secrets Store CSI Driver or agent can fetch secrets directly from a secret manager and mount them into the workload. This reduces writing values into manifests, but introduces another component with access to secrets.

- Grant the provider/agent read access only to the exact required secrets.
- Restrict service account and node/plugin permissions.
- Do not enable debug logs containing secret manager responses or file contents.
- Inspect logs during mounting, refreshing, rotation, and provider errors.
- Define where secrets are cached, for how long, and how they are removed when the pod terminates.
- If a sidecar writes files to a shared volume, share it only with the container that strictly needs to read them.

Init containers copying secrets into image layers or persistent volumes can multiply copies and extend data lifetime. If format conversion is necessary, perform it in memory or a protected temporary volume; never copy secrets into writable image layers or overly broad shared directories.

## Keep Secrets Out of Build Artifacts and Deployment Outputs

Runtime secrets must never be baked into images or artifacts. Avoid patterns like:

```dockerfile
# Unsafe: the value may persist in image metadata/layers.
ARG DB_PASSWORD
ENV DB_PASSWORD=$DB_PASSWORD
```

Do not pass secrets via standard build arguments, because build history, metadata, caches, or builder logs may retain values. For secrets needed during a build step, use BuildKit secret mounts or an equivalent secret store, scoped solely to the relevant build step without copying values into the final artifact.

Sources to inspect:

- Dockerfiles, build args, image configs, image histories, and layers.
- Helm values, Kustomize overlays, rendered manifests, and GitOps diffs.
- CI variables, command outputs, artifacts, caches, and test reports.
- Terraform state, plan outputs, and state backups.
- Container registries, SBOM/build provenance, and support bundles.

Never use ConfigMaps, labels, or annotations for secrets. Never commit literal secrets to a repository and rely on deleting them in a later commit; Git history, forks, caches, and clones may still hold the values. If a secret is exposed, revoke/rotate it first before cleaning up historical copies per procedure.

## Reading Secrets in the Application Without Logging

Applications should read secrets only in the component that needs them, after the runtime grants appropriate permissions. Never serialize configuration objects or print values to confirm injection succeeded.

Java example reading a credential from a file mount:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

final class RuntimeSecrets {
    private RuntimeSecrets() {}

    static String readRequired(Path path) {
        try {
            String value = Files.readString(path, StandardCharsets.UTF_8).strip();
            if (value.isEmpty()) {
                throw new IllegalStateException("Required credential is empty");
            }
            return value;
        } catch (IOException ex) {
            // Do not log paths containing secrets or exception messages from providers.
            throw new IllegalStateException("Required runtime credential is unavailable");
        }
    }
}
```

Applications may emit non-sensitive events such as `credential_load=success`, `secret_ref=billing-db-password`, `version=v42`, or `credential_load=failed` if that metadata is approved. Never log file contents, values, lengths, prefixes/suffixes, or unnecessary hashes. Secret names and versions can also reveal topology; log them only when there is a clear operational purpose.

With Spring Boot, config-tree configuration pointing to a mount directory can be used, such as `spring.config.import=optional:configtree:/run/secrets/`. Property binding lets the application consume values from files, but check actuators, startup diagnostics, and logging carefully to avoid printing all configuration properties. Never expose `/actuator/env`, `/actuator/configprops`, or similar endpoints to untrusted networks; disable or protect them per operational requirements.

### Avoiding secret leaks via objects and exceptions

Patterns prone to leaking secrets:

```java
// Unsafe: prints the whole configuration that may contain passwords.
log.info("Database config: {}", dataSourceProperties);

// Unsafe: URL may contain username/password.
log.debug("Connecting to {}", jdbcUrl);

// Unsafe: request headers may include Authorization/Cookie.
log.debug("Outbound request: {}", request);
```

Replace with allowlisted metadata:

```java
log.info("Database connection initialized: component={}, status={}",
        "billing-db", "ready");
```

If a connection fails, log a standardized error code, dependency name, and correlation ID. Never log the full exception chain if the driver/provider might embed connection strings or credentials in messages. Stack traces may be kept in restricted diagnostics channels if verified to contain no secrets; never assume stack traces are always safe.

## Control Points in Logging and Telemetry

### 1. Application logs and startup logs

- Never call `System.getenv()`, `printenv`, `env`, or dump the entire `Environment` for debugging.
- Never log configuration objects, datasource URLs, client builders, or security contexts containing credentials.
- Never log secret values during refresh, rotation, or connection failures.
- Never include secrets in exception messages, validation errors, or startup banners.
- Use a log field allowlist; never serialize full requests/responses by default.

### 2. Shells, entrypoints, and CI/CD

Avoid shell tracing when secrets are in scope:

```bash
# Unsafe in scripts handling secrets:
set -x
echo "$DB_PASSWORD"
curl -v -H "Authorization: Bearer $ACCESS_TOKEN" https://api.example.com
```

`set -x` prints commands after shell variable expansion. `curl -v`, `--trace`, or CLI debug modes can print sensitive headers and bodies. Disable tracing around secret handling; pass credentials via files, standard input, or tool-supported secret options; avoid placing values directly on the command line.

In pipelines, provide secrets only to the jobs/steps that need them, use masked/protected variables as an additional layer, restrict read access to raw logs and artifacts, disable debug output, and avoid uploading temporary files containing secrets. Delete temporary files upon completion; for highly sensitive data, use a protected temporary workspace/volume instead of shared directories.

### 3. HTTP clients, database drivers, and SDKs

Wire logging in HTTP clients, JDBC drivers, or cloud SDKs can record headers, queries, connection strings, and request metadata. Disable body/header logging in production; when debugging is needed, use field allowlists and synthetic data in test environments. Never enable global debug logging while processing real secrets.

Never place credentials in URL query parameters. Query strings can appear in access logs, proxy logs, browser histories, traces, and analytics. Use headers or protocol-appropriate credential providers while ensuring middleware does not log those headers.

### 4. Traces, metrics, and baggage

OpenTelemetry and observability systems can automatically collect headers, URLs, exceptions, or attributes. Never put secrets in span attributes, baggage, metric labels, event names, or resource attributes. Baggage can propagate across multiple services and cross trust boundaries; only include approved non-sensitive metadata.

Metric labels must have low cardinality and contain no tokens, keys, passwords, emails, or raw user IDs. For traces, use route templates and standardized error codes; disable capturing request/response bodies or sensitive headers. Inspect auto-instrumentation and collector processors because data can be captured even when the application never calls a logger directly.

### 5. Health, diagnostics, and support bundles

Health endpoints should return only minimal status such as `UP`, `DOWN`, or dependency codes. Never return secrets, connection strings, environment variables, or configuration details. Heap dumps, core dumps, thread dumps, JFR files, debug archives, and support bundles can hold in-memory secrets; restrict creation/download permissions, encrypt storage, and set short retention periods.

If a dump must be collected for investigation, treat the file as sensitive data: store it in a dedicated repository, restrict access, audit downloads, and delete on schedule. Never automatically attach dumps to tickets or send them via unapproved email/chat.

## Rotation and Refresh Without Leaking Values

Secrets should have a lifecycle and rotation process. Injection must support updates without forcing values to be logged for comparison.

- Prefer short-lived or dynamic credentials where supported.
- Log secret references, version IDs, refresh timestamps, and outcomes; never log old or new values.
- During rotation, support a time-bounded overlap period if dependencies require both old and new credentials.
- Ensure safe application reloads; never log configuration snapshots during reload.
- Revoke old credentials on schedule and verify no workloads still use them.
- If a refresh fails, log the error code, provider, and correlation ID; never fall back to hardcoded secrets or print values for debugging.

Do not compare secrets by logging hashes to check if they changed. Use version metadata from the secret manager or rotation state. If the application needs to confirm a value was loaded, use authentication results from the dependency or health checks that do not disclose credentials.

## Runtime Permissions and Secret Isolation

Secure secret injection also depends on who can read the workload or volume:

- Each service has its own service account/identity; do not share broad-permission identities across applications.
- Grant read access only to the exact secrets, operations, and environments needed.
- Separate production and non-production; never use production secrets for testing/debugging.
- Restrict `exec`, debugging, ephemeral containers, node access, and process memory reading.
- Mount secrets only into containers that need them, using read-only mounts and minimal filesystem permissions.
- Do not share secrets via shared volumes or sidecar logs unless clearly required.
- Protect secret manager audit logs; log who reads a secret without logging the value read.
- Clear caches/temporary files and revoke credentials when a workload terminates or shows signs of compromise.

In Kubernetes, RBAC `get/list/watch` permissions on Secrets must be tightly scoped. Pods can access Secrets readable by their service account or deployment; node/control plane access must also be protected. Do not consider namespace isolation sufficient if users can create pods in the namespace and mount any Secret located there.

## Responding When a Secret Accidentally Appears in Logs

If a secret is discovered in logs, treat it as a potentially compromised credential:

1. Identify the secret type, permission scope, exposure window, and all systems/log sinks that received the record.
2. Revoke or rotate the credential according to risk severity; do not wait for log deletion to finish before invalidating the secret.
3. Restrict access to affected logs/artifacts and stop further export or replication if possible.
4. Identify the source: app logger, shell tracing, SDK wire log, CI output, trace collector, or support bundle.
5. Purge records where deletion is supported per procedure, and handle retention/backups and exported copies per policy.
6. Fix the logging/injection source, add regression tests, and verify the new secret does not appear in outputs.
7. Record necessary incident metadata without copying the secret value into the report.

Deleting a log line does not make an exposed credential safe. If anyone could have read the secret, rotating/revoking it is the most critical remediation step.

## Testing Secret Injection and Log Redaction

Use fake secrets containing a unique sentinel value in test environments, such as `TEST_SECRET_SENTINEL_7f3a...`, never production credentials. After deploying the test workload, scan output channels to ensure the sentinel never appears.

| Check channel | Trigger method | Expected outcome |
|---|---|---|
| Container stdout/stderr | Start app, trigger both successful and failed connections | No literal secret present |
| Startup/config logs | Run at normal operational log levels | Only allowlisted status and metadata |
| Shell/entrypoint | Run injection/refresh scripts | No expanded commands or variable values |
| CI/CD job logs | Run test build/deploy | Sentinel does not appear in output |
| Image/config/history | Inspect artifacts and image layers | No secrets in images or build metadata |
| Orchestrator events | Check event/describe outputs | No secret values leaked; only necessary metadata |
| Sidecar/CSI/agent logs | Mount, refresh, and simulate provider errors | No payloads/secret manager responses containing secrets |
| HTTP/database clients | Trigger requests and failing connections | Headers, URLs, and connection strings masked or omitted |
| Traces/spans/baggage | Send requests carrying credentials | No secrets in attributes or events |
| Metric labels | Generate requests with fake identities | No secrets/PII or abnormal cardinality |
| Health/actuator/diagnostics | Access with authorized and unauthorized principals | No exposed secrets/configuration; access control enforced |
| Dumps/support bundles | Generate dumps in test environment | Files protected; not uploaded to untrusted stores |

Additional tests:

- Secret manager unavailable: application fails per policy, logs non-sensitive error code, and uses no hardcoded credentials.
- Secret expired/rotated: application loads the new version without logging old or new values.
- Incorrect file permissions: application reports a generic error without printing file contents.
- Another container in the pod not needing the secret: cannot read the mount or process environment beyond granted permissions.
- Logging provider set to debug: tests catch sensitive headers/bodies before such a configuration is allowed in production.
- JDBC/HTTP SDK exceptions containing connection details: log pipelines still do not store credentials.

Inspect raw logs before masking, post-collector logs, trace backends, artifacts, and test backups. Searching for the sentinel only in a dashboard UI can miss raw logs or collector buffers.

## Operational Monitoring

Monitor non-secret indicators and events:

- Secret fetch/refresh success and failure rates by provider/service.
- Active secret versions and latest rotation timestamps.
- Which workload identities read which secret references, from secret manager audit logs.
- Unusual secret access counts or access from out-of-scope workloads/environments.
- Secret pattern detections in log/trace/artifact scans.
- Counts of redacted log events and stripped fields without storing original values.
- Collector, pipeline, secret mount health, and propagation time during rotation.

Never include secrets in metric labels or alert descriptions. Alerts should reference only the service, approved secret reference/version, provider, timestamp, and error code. Restrict who can view alerts, as metadata can reveal architecture or resource names.

## Common Mistakes

- Assuming a safely mounted secret cannot be logged by the application.
- Using `set -x`, `echo`, `printenv`, `env`, or debug CLI flags in secret-handling steps.
- Putting secrets into Docker `ARG`/`ENV`, image layers, command lines, or URL queries.
- Logging entire configurations, environments, datasource properties, or request headers.
- Enabling HTTP/JDBC wire logging in production without credential filtering.
- Using public actuator/diagnostic endpoints to inspect runtime configuration.
- Sharing one service account with read access to all secrets across multiple services.
- Using ConfigMaps or repositories to store literal secrets.
- Relying solely on CI masking or regex redaction at log sinks.
- Recording secrets in trace baggage, metric labels, or support bundles.
- Copying secrets into shared volumes or temporary files without lifecycle cleanup.
- Deleting logs without rotating the exposed credential.

## Deployment Checklist

- [ ] Every secret has an owner, purpose, service, environment, scope, and rotation policy.
- [ ] Workload identities and short-lived credentials are preferred; secret read access follows least privilege.
- [ ] Secrets are injected via file mounts/secret providers or controlled env references; no literals in manifests.
- [ ] File mounts are read-only with UID/GID and permissions restricted to the required process.
- [ ] Environment variables are never dumped; command lines and process diagnostics contain no secrets.
- [ ] Secrets are absent from images, build args, artifacts, ConfigMaps, Helm outputs, and unprotected Terraform outputs.
- [ ] Startup, application, HTTP client, JDBC, shell, and sidecar logs use allowlists and never log secrets.
- [ ] Traces, baggage, metrics, health, actuators, dumps, and support bundles are controlled.
- [ ] Secret rotation/refresh logs no values and includes a process to revoke old credentials.
- [ ] Secret manager audit logs capture access metadata without recording values.
- [ ] Sentinel tests cover stdout/stderr, CI logs, orchestrator events, traces, metrics, and artifacts.
- [ ] An incident procedure exists to rotate/revoke first, then clean up exposed logs and copies.

Secret injection is secure only when both the delivery path and every point of consumption are controlled. Issue credentials to the right workload, bound permissions and lifetimes, avoid command lines and artifacts, keep values out of logs and telemetry, and verify with sentinels across the entire pipeline. When a secret leaks accidentally, revoke or rotate the credential first before handling remaining log copies.
