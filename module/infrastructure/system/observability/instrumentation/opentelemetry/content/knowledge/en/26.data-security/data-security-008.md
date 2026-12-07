# Configuration Access Control and Restricting Management Endpoints

The OpenTelemetry Collector typically runs with permissions to read configuration, receive telemetry from applications, and send data to backends. Beyond the OTLP receiver, the Collector can expose endpoints for health checks and diagnostics such as `health_check`, `pprof`, or `zpages`. If configuration permissions are too broad or management endpoints are exposed to untrusted networks, unauthorized actors can alter telemetry flows, read operational details, or retrieve sensitive diagnostic data.

Secure administration requires separating three planes: **configuration management**, **telemetry transport**, and **management/diagnostics**. Each plane has different consumers and permissions. Java/Spring Boot applications need permission to send OTLP to the receiver; operators need permission to inspect status or diagnose issues per procedure; only the deployment pipeline should be allowed to update Collector configuration. Never grant broad permissions to all parties merely because they reside in the same cluster.

## Three Access Planes

| Plane | Components | Who Needs Access | Protection Principles |
| --- | --- | --- | --- |
| Configuration management | Config files, ConfigMaps, Secrets, GitOps/CI/CD, filesystem permissions | Authorized operations teams and deployment pipelines | Separate read/write access, review changes, never embed credentials in public files. |
| Telemetry transport | OTLP receiver, exporters, network across apps, agents, gateways, and backends | Authorized workloads/Collectors sending data | TLS/mTLS, authentication where needed, NetworkPolicies, and source access restrictions. |
| Management/diagnostics | `health_check`, `pprof`, `zpages`, internal telemetry | Probes and operators with matching duties | Bind to loopback or private networks, never public, open only temporarily when diagnosing. |

The OTLP receiver on ports 4317/4318 is the data plane, not a management endpoint. `health_check`, `pprof`, and `zpages` are operational support endpoints; they must not be placed on the same public Service/Ingress as the application just for status checks.

## Separating Read and Write Permissions for Configuration

The Collector needs to read configuration to start, but the running process generally does not need permission to modify its own configuration file. Separate permissions by role:

- **Collector runtime:** reads only required config files and certificates; writes only to designated state/queue/log directories.
- **Deployment pipeline:** permitted to update ConfigMaps, Secrets, or config artifacts through controlled deployment mechanisms.
- **Developers:** propose changes via pull requests or review workflows; do not have direct write access to production by default.
- **Operators/On-call:** have permission to read status and perform diagnostics within granted scope; modifying production configs requires separate controls.
- **Telemetry-sending workloads:** may connect only to the corresponding receiver; have no access to config files or diagnostic endpoints.

On Linux/containers, set appropriate owner/group on config files and credentials. Example:

```bash
chown root:otelcol /etc/otelcol/config.yaml
chmod 0640 /etc/otelcol/config.yaml

chown root:otelcol /etc/otelcol/secrets/receiver-ca.crt
chmod 0640 /etc/otelcol/secrets/receiver-ca.crt

chown root:otelcol /etc/otelcol/secrets/receiver.key
chmod 0640 /etc/otelcol/secrets/receiver.key
```

This example assumes the process runs with group `otelcol` and needs to read those files. Adjust owner/group to match the image's actual UID. Private keys must not be readable by unrelated users; stricter permissions like `0600` can be used if the process owns the file. Never use `chmod 777` to fix permission errors.

In containers, run the Collector as a non-root user if the image/distribution supports it. Mount configurations and secrets read-only; grant write access only to required queue or state directories. Combine `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false`, dropped Linux capabilities, and seccomp profiles per cluster policy.

## Configuration Management in Kubernetes

ConfigMaps suit non-secret configurations such as pipelines, internal endpoints, and processor options. Secrets suit private keys, tokens, passwords, and credentials. Base64 in Kubernetes Secrets is only encoding; protect Secret read access with RBAC and enable encryption at rest on the cluster datastore per platform policy.

Principles:

- Use a dedicated ServiceAccount for each Collector deployment or workload group sharing identical permissions.
- Grant only `get`, `list`, and `watch` on resources the Collector actually needs.
- Never grant `cluster-admin` just to read pod metadata.
- Never grant telemetry-sending applications permission to read Collector ConfigMaps or Secrets.
- Separate Secrets containing exporter credentials from ConfigMaps containing pipelines.
- Mount Secrets read-only and restrict permitted namespaces/subjects.
- Manage changes via GitOps/CI/CD with reviews and audit trails.

If using the `k8sattributes` processor or a receiver requiring metadata discovery, the ServiceAccount may need read permissions on resources like pods, namespaces, or nodes. The exact list depends on the processor, needed enrichment metadata, and version. Start with the minimum permissions required by component documentation; inspect audit logs on authorization errors and add only missing verbs/resources.

Illustrative minimal RBAC example for reading pod and namespace metadata within a single namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: otel-collector
  namespace: observability
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: otel-collector-metadata-reader
  namespace: observability
rules:
  - apiGroups: [""]
    resources: ["pods", "namespaces"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: otel-collector-metadata-reader
  namespace: observability
subjects:
  - kind: ServiceAccount
    name: otel-collector
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: otel-collector-metadata-reader
```

This manifest is only an example for a single-namespace scope. If the Collector needs metadata across multiple namespaces or cluster-scoped resources like nodes, evaluate a separate ClusterRole/ClusterRoleBinding and add only required resources/verbs. Do not copy these permissions if the Collector does not use Kubernetes discovery.

## Never Put Secrets Directly in Configuration

Values such as exporter passwords, API tokens, private keys, and backend credentials should not be written directly into config files in Git or images. Instead:

- Use Kubernetes Secrets, secret managers, or platform secret mounting mechanisms.
- Restrict secret read access by ServiceAccount and namespace.
- Do not pass secrets in command-line arguments if there is risk of exposure via process listings.
- Avoid printing the entire resolved configuration into logs or support bundles.
- Rotate tokens/certificates on a schedule and maintain a revocation procedure upon exposure.
- Use separate credentials per environment and per backend whenever possible.

Example exporter configuration referencing mounted certificate/key paths:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.observability.svc.cluster.local:4317
    tls:
      ca_file: /etc/otelcol/secrets/backend-ca.crt
      cert_file: /etc/otelcol/secrets/client.crt
      key_file: /etc/otelcol/secrets/client.key
```

Do not embed private key contents into YAML. Paths specify mounted file locations inside the container; file permissions must match the UID running the Collector.

## Protecting the OTLP Receiver

The receiver is the entry point for telemetry. If a receiver listens on all interfaces without TLS, authentication, or network restrictions, any workload reaching that network can inject forged data, cause overload, incur storage costs, or inject noisy data.

Example OTLP/gRPC receiver using TLS and verifying client certificates:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/secrets/server.crt
          key_file: /etc/otelcol/secrets/server.key
          client_ca_file: /etc/otelcol/secrets/client-ca.crt
```

Server certificate/key serve TLS server authentication; the CA file verifies client certificates per the Collector version's TLS capabilities. Client exporters must be configured to send matching certificates. Verify documentation for the exact version and test mTLS end-to-end before enforcing in production.

TLS encrypts and can authenticate peers; it does not replace NetworkPolicies or application-layer authorization. Allow only necessary workloads to reach the receiver. If using the HTTP receiver, protect the OTLP/HTTP endpoint similarly.

### Adding Authentication When Needed

Some environments require application-layer authentication such as tokens or basic authentication. The Collector can use an authentication extension compatible with the receiver and running distribution. The example below illustrates the `basicauth` extension in a distribution containing this component:

```yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/otelcol/secrets/receivers.htpasswd

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: basicauth/server

service:
  extensions: [basicauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

The extension must exist in the Collector distribution and be enabled in `service.extensions`. Do not assume every core binary bundles every authentication extension. Use strong credentials, rotate periodically, and transmit credentials over TLS; basic authentication does not encrypt data on the wire.

## Restricting Management and Diagnostic Endpoints

The Collector can expose extension endpoints for health checks or debugging. They are helpful operationally, but can disclose internal state, resource profiles, pipeline topology, or details aiding attackers in mapping the system.

| Endpoint/Extension | Purpose | Risk If Broadly Exposed |
| --- | --- | --- |
| `health_check` | Checks Collector liveness and serves probes. | Can reveal service status and be used for infrastructure probing. |
| `pprof` | Collects CPU/heap profiles and runtime data for diagnostics. | Profiles can expose function names, application structure, in-heap data, or internal info. |
| `zpages` | Internal diagnostic pages on traces, pipelines, and telemetry state. | Can display operational info or metadata not intended for external users. |

Extensions and default ports can vary by distribution/version or config. Declare endpoints explicitly, verify the running binary, and enable only truly needed extensions. Never create public Services/Ingresses for debug ports.

Example management endpoint configuration:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777
  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [health_check, pprof, zpages]
```

In this example, `pprof` and `zpages` listen only on loopback. `health_check` binds to the pod interface so kubelet probes can reach it in a Kubernetes topology; do not expose port 13133 via a public Ingress or client-shared Service. Restrict probe access paths per cluster mechanisms and check NetworkPolicy/kubelet behavior on your platform. When running the Collector directly on a host with local probes, `health_check` can bind to `127.0.0.1`.

If profiling or zpages are not needed in production, do not enable those extensions. When investigation is required, prefer temporary access via port-forward, bastion, or a controlled management channel; close access when the debug session ends. Never leave `pprof`/`zpages` listening on `0.0.0.0` on broadly reachable networks.

## Do Not Confuse Health Check with the OTLP Receiver

`health_check` reflects only health status per extension configuration; it does not verify that all exporters are successfully sending data or that backends can query telemetry. The OTLP receiver ingests data on different ports. Monitor separately:

- Health/readiness of the Collector process.
- Whether the receiver is receiving telemetry from applications.
- Whether processors are rejecting or dropping data.
- Whether exporters are successfully sending to backends.
- Whether backends are ingesting and allowing queries on data.

Do not treat an HTTP 200 from the health endpoint as proof that the entire observability pipeline is working normally. Health checks and internal telemetry/dashboards complement each other.

## NetworkPolicy for Required Ports

In Kubernetes, NetworkPolicies can restrict which pods can connect to the OTLP receiver. The following example merely illustrates allowing workloads in namespace `apps` to reach the Collector's gRPC port 4317:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-otlp-from-apps
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
      ports:
        - protocol: TCP
          port: 4317
```

This policy does not open management ports 13133, 1777, or 55679 to the application namespace. Adjust labels, namespaces, and ports for actual deployments. If using OTLP/HTTP, add port 4318 as needed. NetworkPolicies take effect only when the cluster CNI supports enforcement; verify with live connectivity tests.

Kubelet probe paths may be handled differently depending on platform/CNI. Do not add a cluster-wide rule just to make probes work; check cluster network policies and select appropriate endpoints/bindings.

## RBAC and Diagnostic Permissions

Management endpoints must not be treated as public tools for every developer or application. Define who has access:

- Kubelet/probes: need only permission to call the configured health endpoint.
- On-call: may be allowed to port-forward to pprof/zpages per incident procedure.
- Platform operators: manage rollouts, ConfigMaps/Secrets, and ServiceAccounts within cluster scope.
- Application workloads: only send telemetry to the OTLP receiver; no access to diagnostic endpoints.

When debugging is needed, record who accessed it, why, when access opened, and when it closed. Do not leave port-forwards or temporary firewall rules open indefinitely. Downloaded profiles and diagnostic pages must be stored as sensitive operational data with expiration and restricted read access.

## Protecting Configuration Against Unintended Changes

Collector configuration changes can drop telemetry, redirect data to another backend, remove sensitive-data filters, or expose receivers externally. Therefore, manage configuration as code:

1. Store configuration in an access-controlled repository.
2. Review changes to receivers, exporters, endpoints, authentication, processors, and extensions.
3. Validate configuration with the exact Collector binary/version in CI.
4. Inspect diffs to catch new management endpoints or unintended `0.0.0.0` bindings.
5. Deploy per environment with rollback and audit trails.
6. Restrict who can update ConfigMaps/Secrets or alter deployments.

Do not allow a telemetry workload to modify Collector configuration or call management APIs to alter pipelines. If a platform has a dynamic configuration mechanism, authenticate callers, enforce role-based permissions, write audit logs, and isolate it on a separate network; never enable control endpoints just for debugging convenience.

## Pre-Production Endpoint Checklist

- List all listening receiver, exporter, health, and debug ports.
- Verify the bind address of every endpoint.
- Confirm `pprof` and `zpages` are reachable only from loopback/management channels.
- Open the health endpoint only to necessary probes; never put it on a public Ingress.
- Protect the OTLP receiver with appropriate TLS/mTLS or authentication.
- Use NetworkPolicies/firewalls to restrict sources sending to the receiver.
- Grant workloads no access to management endpoints.
- Verify only truly needed extensions are enabled in `service.extensions`.
- Verify default ports for the running Collector distribution/version.
- Test connections from both authorized and unauthorized workloads.

## Configuration Access Control Checklist

- Collector runtime reads only required configuration and secrets.
- Config/credential files have minimal owner, group, and mode.
- Containers run non-root if feasible; root filesystem read-only where appropriate.
- ConfigMaps hold only non-secret configuration; Secrets hold credentials and private keys.
- Dedicated ServiceAccount; never use `cluster-admin` without proven requirement.
- RBAC grants only resources and verbs needed by actual processors/receivers.
- Deployment pipeline has review, validation, audit, and rollback.
- Never write secrets into Git, images, command lines, or logs.
- Credential rotation and revocation procedures exist.

## Testing Access Controls

In staging, test both permitted and denied cases:

1. Collector starts with config files and secrets readable only by the designated UID/group.
2. Valid workloads send OTLP over TLS/mTLS and receive successful responses.
3. Workloads lacking certificates/tokens or outside NetworkPolicy cannot connect to the receiver.
4. Application pods cannot reach `pprof`/`zpages`.
5. Valid probes can call the health endpoint per cluster topology.
6. Users without RBAC cannot read Secrets or modify ConfigMaps/deployments.
7. Authorized operators can port-forward for diagnostics per procedure and close the session afterward.
8. CI rejects configurations opening debug endpoints on unapproved interfaces/networks.

Inspect Kubernetes API/audit logs, NetworkPolicies, Collector startup logs, and live connections. Do not rely solely on YAML review because actual behavior depends on CNI, Services, bind addresses, images, and file mounts.

## Common Configuration Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Collector cannot read config | Wrong file owner/mode or mount path for UID. | Check UID/GID, read-only mounts, and specific permissions. |
| Receiver accessed by unknown workload | Broad binding and missing NetworkPolicy/authentication. | Restrict sources, enable TLS/mTLS or auth extension. |
| `pprof`/`zpages` reachable from external network | Endpoint bound to `0.0.0.0` or Service exposes debug port. | Bind loopback, remove Service/Ingress, use controlled debug channel. |
| Kubelet cannot call health endpoint | Endpoint bound only to loopback in pod or NetworkPolicy blocks probe. | Choose binding suited for pod probes and restrict access per platform. |
| Secrets appear in logs or Git | Credentials embedded directly in config or resolved config dumped. | Use Secrets/secret manager, redaction, and repository audits. |
| Collector requires `cluster-admin` | Broad RBAC granted to work around discovery errors. | Identify exact resources/verbs and grant least privilege. |
| Health check green but no data in backend | Health extension does not check the entire export pipeline. | Monitor receiver, processor, exporter, and backend separately. |

## Secure Deployment Principles

- Separate permissions for configuration management, telemetry ingestion, and management/diagnostics.
- Collector runtime reads only required configurations and secrets; only the deployment pipeline has write access.
- Use least-privilege RBAC and dedicated ServiceAccounts; never grant `cluster-admin` by default.
- Protect OTLP receivers with appropriate TLS/mTLS, authentication, and network restrictions.
- Restrict `health_check`, `pprof`, and `zpages`; never make diagnostic endpoints public.
- Bind debug endpoints to loopback and open temporary access over controlled management channels when needed.
- Use ConfigMaps for non-secret data and Secrets/secret managers for credentials.
- Validate, review, audit, and test access permissions before production.

Configuration access control and restricting management endpoints ensure the Collector accepts changes only from authorized people or pipelines, while limiting probing and access to internal information. For Java/Spring Boot applications, protect the OTLP receiver as a network data-ingestion boundary; keep health/debug endpoints within administrative scope; and separate Collector runtime permissions from configuration deployment permissions. When RBAC, file permissions, TLS/mTLS, NetworkPolicies, and review workflows work together, the telemetry pipeline operates safely without expanding access beyond real operational needs.