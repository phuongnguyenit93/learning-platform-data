# Managing Certificates, Keys, Passwords, and the Secret Lifecycle

Jaeger v2 receives traces over OpenTelemetry/OTLP, writes data to backends, and provides an API/UI for querying. These components communicate over the network and require authentication credentials to connect to storage, so Jaeger configurations also involve sensitive data such as TLS certificates, private keys, passwords, tokens, and user authentication files.

When deploying Jaeger v2 on Kubernetes with the OpenTelemetry Operator, manage these assets through a full lifecycle: creation and provisioning, storage, Pod injection, usage, rotation, revocation, and auditing. This article explains how to use Kubernetes Secrets, reference Secrets in `OpenTelemetryCollector`, enable TLS/mTLS for critical connections, and rotate secrets without unexpected tracing pipeline disruption.

## Objectives

After completing this lesson, you can:

- Identify which certificates, keys, and credentials Jaeger v2 requires.
- Choose how to inject secrets into Pods managed by the OpenTelemetry Operator.
- Configure TLS/mTLS for the OTLP receiver, Jaeger Query, and storage connections.
- Protect the Jaeger UI, Query API, and access permissions on Kubernetes Secrets.
- Establish procedures to rotate, verify, and revoke passwords, tokens, certificates, and keys.
- Diagnose expired certificates, wrong CAs, invalid credentials, and un-reloaded Secrets.

## 1. Identifying Security Boundaries and Secret Assets

A Jaeger v2 deployment has multiple independent connections. Securing one connection does not automatically secure the remaining ones.

| Boundary | Data to Protect | Recommended Mechanism |
|---|---|---|
| Application → OTLP receiver | Server certificate, trusted CA; client certificate if mTLS is used | TLS or mTLS on OTLP/gRPC and OTLP/HTTP |
| Collector/Jaeger → storage | Username, password, token, API key, CA, and client key | Backend authentication combined with TLS/mTLS |
| Browser → Jaeger UI | Server certificate and user identity | HTTPS, authentication at Query or OIDC-enabled reverse proxy |
| Consumer → Query API | Client certificate, CA, authentication credentials | TLS/mTLS and appropriate authentication mechanism |
| Jaeger Collector ↔ Kafka (if used) | Certificates, Kerberos, or broker login credentials | TLS, broker authentication, and per-topic ACLs |
| Kubernetes → Jaeger Pod | Secrets, private keys, and Secret read permissions | Secret volumes/env, least-privilege RBAC, and encryption at rest |

Common secret types:

| Asset | System Example | Purpose |
|---|---|---|
| Server certificate | `tls.crt`, `server.crt` | Proves identity of Jaeger Query or OTLP receiver |
| Private key | `tls.key`, `server.key` | Completes TLS handshake; must be strictly protected |
| CA certificate | `ca.crt` | Verifies certificates of clients or storage servers |
| Client certificate/key | `client.crt`, `client.key` | Authenticates workloads when using mTLS |
| Storage password | Elasticsearch/OpenSearch/Cassandra | Allows Jaeger to write and read traces |
| Token/API key | Service or exporter token | Authenticates requests to remote backends |
| `htpasswd` file | Hashed usernames and passwords | Protects Jaeger Query using Basic Authentication |

Jaeger v2 does not manage the lifecycle of these certificates and passwords itself. The OpenTelemetry Operator manages Collector workloads on Kubernetes; PKI systems, secret managers, Kubernetes, and operations teams remain responsible for issuing, protecting, and revoking credentials.

## 2. Designing the Secret Lifecycle

Every secret should have a clear owner, purpose, scope, and expiration. Avoid sharing a single password or key across environments, namespaces, or components.

A practical lifecycle has six stages:

1. **Provisioning:** issue certificates from a trusted CA, create dedicated storage accounts, or issue tokens with least privilege. Set expiration and record the owner.
2. **Storage:** hold data in a secret manager or Kubernetes Secrets with encryption at rest enabled. Never place secret values into Git, ConfigMaps, logs, or shared manifests.
3. **Distribution:** inject only required Secrets into the Jaeger Pod via Secret volumes or environment variables referencing Secrets. Restrict namespaces and RBAC.
4. **Usage:** configure TLS and authentication on the right receiver, exporter, storage, or Query server. Never write secret values to logs or span attributes.
5. **Rotation:** issue new values, update references, redeploy or reload configuration, and verify connections before invalidating old values.
6. **Revocation and auditing:** revoke old certificates/tokens, delete unused Secrets, review access permissions, and retain change history.

Maintain a minimal registry for each secret: Secret name, namespace, consuming component, data type, issuing source, creation date, expiration date, rotation interval, owner, and revocation procedure. Alerts before expiration help prevent sudden outages of receivers or storage.

## 3. Storing Secrets in Kubernetes

Kubernetes Secrets are the standard mechanism for supplying passwords, tokens, and certificates to Pods. Secrets can be mounted as files or injected into environment variables. For file-based data such as certificates and private keys, Secret volumes are convenient because applications read them by path. For usernames, passwords, or tokens where components expect strings, environment variables with `secretKeyRef` can be used.

Three key points to understand:

- Values in a Secret's `data` field are Base64-encoded for representation. Base64 is not cryptographic encryption.
- By default, Kubernetes does not guarantee Secrets are encrypted when stored in `etcd`. Cluster administrators must configure encryption at rest and protect `etcd` backups as well.
- `list` or `watch` permissions on Secrets can allow reading data across many Secrets in a namespace. Grant RBAC under least privilege and restrict who can create Pods in namespaces holding secrets.

Never use ConfigMaps for passwords, tokens, certificates, or private keys. For GitOps deployments, use a secret manager, External Secrets, Secrets Store CSI Driver, or pre-Git encryption solutions. Never commit plaintext secrets or Base64-only Secret YAMLs.

### 3.1. Creating Required Secrets

The examples below assume the `observability` namespace exists and input files are generated by a secure provisioning system outside the Git repository.

Create a Secret containing Elasticsearch credentials:

    kubectl create secret generic jaeger-storage-auth \
      --from-file=username=./private/es-username.txt \
      --from-file=password=./private/es-password.txt \
      -n observability

Create a TLS Secret for the Query server. A `kubernetes.io/tls` Secret uses two default data keys: `tls.crt` and `tls.key`:

    kubectl create secret tls jaeger-query-tls \
      --cert=./private/query-server.crt \
      --key=./private/query-server.key \
      -n observability

Create a Secret for the OTLP receiver using mTLS. The CA in `ca.crt` will be used by the receiver to verify client certificates:

    kubectl create secret generic jaeger-otlp-tls \
      --from-file=tls.crt=./private/otlp-server.crt \
      --from-file=tls.key=./private/otlp-server.key \
      --from-file=ca.crt=./private/clients-ca.crt \
      -n observability

Create a Secret containing the CA used to verify Elasticsearch:

    kubectl create secret generic jaeger-storage-ca \
      --from-file=ca.crt=./private/elasticsearch-ca.crt \
      -n observability

Create an `htpasswd` file to authenticate Query users. The `-B` option hashes passwords using bcrypt; the command prompts interactively for the password:

    htpasswd -cB ./private/query.htpasswd jaeger-reader

Place that file into a Kubernetes Secret:

    kubectl create secret generic jaeger-query-auth \
      --from-file=htpasswd=./private/query.htpasswd \
      -n observability

Do not embed private file contents into commands, terminal transcripts, or documentation. In automated workflows, fetch values directly from a secret manager and restrict read permissions on temporary files.

## 4. Injecting Secrets into Jaeger v2 with the OpenTelemetry Operator

The `OpenTelemetryCollector` custom resource supports `env`, `volumes`, and `volumeMounts` fields. The Operator propagates these declarations into the Collector Pods it manages. Secrets must exist in the same namespace as the `OpenTelemetryCollector` before Pods consume them.

The following spec snippet injects storage username/password into the process environment and mounts certificates, CAs, and the `htpasswd` file as read-only files:

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2
      namespace: observability
    spec:
      mode: deployment
      image: jaegertracing/jaeger:<jaeger-v2-version>
      replicas: 1
      env:
        - name: ES_USERNAME
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: username
        - name: ES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: password
      volumes:
        - name: query-tls
          secret:
            secretName: jaeger-query-tls
        - name: otlp-tls
          secret:
            secretName: jaeger-otlp-tls
        - name: storage-ca
          secret:
            secretName: jaeger-storage-ca
        - name: query-auth
          secret:
            secretName: jaeger-query-auth
      volumeMounts:
        - name: query-tls
          mountPath: /etc/jaeger/query-tls
          readOnly: true
        - name: otlp-tls
          mountPath: /etc/jaeger/otlp-tls
          readOnly: true
        - name: storage-ca
          mountPath: /etc/jaeger/storage-ca
          readOnly: true
        - name: query-auth
          mountPath: /etc/jaeger/query-auth
          readOnly: true

In Jaeger v2 configuration, reference environment values with `${env:ES_USERNAME}` syntax. Storage username and password example:

    extensions:
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
              auth:
                basic:
                  username: ${env:ES_USERNAME}
                  password: ${env:ES_PASSWORD}
              tls:
                ca_file: /etc/jaeger/storage-ca/ca.crt

Authentication field names depend on the backend. For Elasticsearch, username/password reside under `auth.basic`; do not place them directly under `elasticsearch`. Verify the backend schema and Jaeger version in use before deploying.

Jaeger v2 reads configuration files in OpenTelemetry Collector format. `${env:...}` syntax in the configuration file reads from the process environment. Do not confuse this mechanism with Jaeger v1's automatic reading of legacy configuration environment variables.

Environment variables keep secret values out of configuration files, yet values still exist in the process environment. To reduce exposure via process inspection or crash dumps, consider `*_file` fields supported by the backend or mounting Secrets as files. Either way, Pod and container read permissions must still be controlled.

## 5. Enabling TLS/mTLS for the OTLP Receiver

The OTLP receiver is the entry point receiving spans from applications. If connections cross nodes, namespaces, or networks that are not fully trusted, enable TLS to encrypt data in transit. mTLS adds client certificate verification so only workloads with identities issued by a trusted CA can connect.

The configuration below uses the server certificate and client CA mounted at `/etc/jaeger/otlp-tls`:

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt

When `client_ca_file` is present, the Collector requires clients to present certificates and verifies them against the specified CA. If only one-way TLS is needed, keep `cert_file` and `key_file` and omit `client_ca_file`.

On the application side, clients must trust the CA that issued the server certificate. If using mTLS, each client workload requires its own certificate and private key issued with the proper identity. Do not share one client private key across all applications because compromising a single workload widens the blast radius.

Ensure the SAN in the server certificate matches the hostname applications use to call the Service. Hostname mismatch errors often surface as certificate verification failures even when the CA is properly installed. Avoid setting `insecure` or `insecure_skip_verify` as a temporary workaround for certificate errors in production.

## 6. Protecting Jaeger UI and the Query API

Jaeger Query serves the UI over HTTP and provides the trace query API. Trace read permissions are sensitive because spans can contain usernames, identifiers, request details, and internal errors.

Jaeger v2 can use the `basicauth` extension to authenticate visitors. An `htpasswd` file containing hashed credentials is mounted from a Secret. Combine authentication with TLS to protect credentials in transit.

Example Query HTTP and gRPC configuration:

    extensions:
      basicauth/query:
        htpasswd:
          file: /etc/jaeger/query-auth/htpasswd
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"
        grpc:
          endpoint: 0.0.0.0:16685
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"

    service:
      extensions: [basicauth/query, jaeger_storage, jaeger_query]

In this example, `jaeger_query` reads the backend named `primary` registered in `jaeger_storage`. A complete configuration must retain the receivers, processors, and exporters of the existing trace pipeline.

Basic Authentication is suitable for small environments or simple access control. If you need SSO, user groups, MFA, or organizational authorization policies, place a reverse proxy or ingress supporting OIDC in front of Jaeger. When using a proxy, restrict direct access to Query ports so users cannot bypass authentication. Protect HTTP UI, REST API, and gRPC Query alike; protecting the UI while leaving APIs open still exposes traces.

TLS and authentication methods for storage depend on the backend. Jaeger v2 differs in support across Cassandra, Elasticsearch, OpenSearch, Kafka, and Prometheus; check the support matrix in the security documentation for the exact version. For Kafka, restrict produce permissions for the Collector and consume permissions for the Ingester to the necessary topics and consumer groups. A client with write permissions to the span topic can inject arbitrary trace data into the system.

## 7. Completing the Pipeline and Authenticated Storage Configuration

To assemble the examples into a Jaeger v2 configuration, declare the storage extension, query extension, OTLP receiver, trace-writing exporter, and `traces` pipeline. The snippet below illustrates the key connections:

    extensions:
      basicauth/query:
        htpasswd:
          file: /etc/jaeger/query-auth/htpasswd
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
              auth:
                basic:
                  username: ${env:ES_USERNAME}
                  password: ${env:ES_PASSWORD}
              tls:
                ca_file: /etc/jaeger/storage-ca/ca.crt
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"
        grpc:
          endpoint: 0.0.0.0:16685
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt

    processors:
      batch: {}

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

    service:
      extensions: [basicauth/query, jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [jaeger_storage_exporter]

This is an illustrative configuration for Elasticsearch. Substitute server URLs, Secret names, environment variable names, certificate paths, and images according to your actual cluster. If choosing another backend, adjust the `jaeger_storage` schema per that backend's documentation. Never copy Elasticsearch fields to another backend because auth and TLS declarations are not guaranteed to match.

When deploying, verify three points: the receiver accepts only connections matching TLS policy, the exporter connects to storage with current credentials, and `jaeger_query` reads the same backend to which the exporter writes. A storage authentication error can prevent traces from being saved even while applications send OTLP successfully.

## 8. Rotating Passwords, Tokens, and Certificates

Rotation requires a schedule, owner, test plan, and rollback plan. Do not replace all credentials simultaneously in one shot without verifying dependencies between components.

### 8.1. Rotating Storage Passwords

1. Create a new storage account or password with minimal required permissions.
2. Create a new Secret version or update the Secret per your chosen management process.
3. Update `env` references in `OpenTelemetryCollector` if Secret or key names changed.
4. Roll out the Jaeger Pods so processes pick up the new environment values.
5. Check storage connection logs, send a test trace, and query that trace back.
6. Revoke the old credential after confirming both writes and reads work.

If storage allows only one credential at a time, coordinate the change timing and rollout to avoid an outage window. Never delete the old account before Jaeger Pods have successfully used the new credential.

### 8.2. Rotating TLS Certificates

1. Check expiration date, SANs, key usage, and CA of the currently running certificate.
2. Request a new certificate from a trusted CA; generate a new private key pair rather than reusing the old private key without explicit justification.
3. If changing CAs, deploy an overlapping trust phase: add the new CA to the trust bundle while still accepting the old CA.
4. Update the Secret and let Jaeger load the new certificate via the configured reload mechanism or controlled Pod rollout.
5. Verify TLS handshake, mTLS client authentication, OTLP export, and Query API.
6. Once all clients use the new certificate, remove the old CA from the trust bundle and revoke the old certificate per PKI procedure.

For TLS clients, update the trusted CA and client certificate/key on the connecting side. Replacing only the server certificate before applications trust the new CA causes applications to reject connections.

### 8.3. Rotating Query Tokens and Credentials

Issue new tokens with short lifetimes and appropriate permission scopes, update Secrets, verify Query or exporter requests, and then revoke old tokens. For `htpasswd` files, generate new hashes and update the Secret. If the process does not reload the auth file immediately, perform a controlled rollout after the Secret is updated.

### 8.4. Difference Between Secret Volumes and Environment Variables

| Secret Injection Method | When the Secret Changes | Required Action |
|---|---|---|
| `env` with `secretKeyRef` | Values in a running Pod's environment do not change automatically | Roll out Pod so the process receives new values |
| Secret volume | Files are updated by kubelet with eventual consistency | Application must re-read files; if reload unsupported, roll out Pod |
| Secret volume mounted via `subPath` | Does not receive automatic Secret updates | Avoid `subPath` for certificates requiring rotation; roll out Pod on change |

OpenTelemetry Collector provides a `reload_interval` setting for certain TLS configurations. When using this feature, verify that the specific Jaeger component and version support that field. Never assume an updated file on the filesystem means the process is already using the new certificate.

## 9. Protecting Trace Contents and Sensitive Information

Managing passwords in Kubernetes is insufficient if applications put secrets into spans. Traces can contain HTTP headers, query parameters, usernames, customer IDs, identifiers, or error contents. Jaeger stores and returns span attributes; storage or the query UI should not be treated as automatic scrubbers for sensitive data.

Implement the following measures:

- Never write `Authorization`, `Cookie`, access tokens, refresh tokens, passwords, private keys, or secret contents into span attributes, events, or exception messages.
- Review instrumentation and middleware to strip or mask sensitive values before creating spans.
- Use appropriate processors in the Collector pipeline to delete or transform remaining sensitive attributes; verify actual attribute names from received data.
- Restrict Query UI/API access, and enforce retention and trace deletion policies in storage.
- Treat sampling as a data-volume control, not a security measure. A sampled trace can still contain complete sensitive information.

If tokens or passwords are discovered in traces, handle it as a secret exposure incident: revoke or rotate credentials, assess access scope, delete data per retention policy, and document the incident. Deleting spans from the UI without revoking exposed credentials is insufficient.

## 10. Verification and Diagnostics

You can inspect Secret metadata without printing contents:

    kubectl get secrets -n observability
    kubectl describe secret jaeger-storage-auth -n observability

Inspect the custom resource, Pods, and events:

    kubectl get opentelemetrycollector jaeger-v2 -n observability
    kubectl get pods -n observability
    kubectl get events -n observability --sort-by=.lastTimestamp

Use Pod logs to inspect component initialization or connection errors. Avoid enabling unredacted config dump logging or running commands that print secret values in shared environments.

| Symptom | Common Cause | How to Check |
|---|---|---|
| Pod fails to start, reporting Secret not found | Secret not yet created or wrong namespace/name/key | Verify Secret name, namespace, and key list; do not print values |
| Jaeger starts but storage returns 401/403 | Wrong username/password, expired token, or missing backend permission | Verify Secret references, account permissions, and storage auth logs |
| `x509 unknown authority` error | Jaeger lacks the right CA to verify the server certificate | Check CA bundle, mount path, and certificate chain |
| Hostname mismatch error | Certificate SAN does not match Service DNS/endpoint | Compare hostname used by app with certificate SAN |
| OTLP returns handshake error | Mismatched cert/key pair, client lacks CA, or untrusted mTLS client | Check both TLS ends, client CA, and certificate validity |
| UI/API returns 401 | Missing or invalid Basic Auth/token | Check authenticator configuration and `htpasswd`/credential file |
| UI is accessible but gRPC Query is unprotected | Authentication configured only for HTTP listener | Inspect both Query HTTP and gRPC, NetworkPolicy, and Service |
| Secret updated yet Pod still uses old password | Pod env unchanged or process has not re-read file | Roll out Pod or use a supported reload mechanism |
| New certificate mounted yet TLS still serves old cert | Process has not reloaded or Secret volume not yet updated | Check file inside Pod, `reload_interval`, and rollout |
| Traces not saved despite successful OTLP ingest | Exporter fails writing to storage due to auth/TLS error | Check exporter logs, storage health, and write permissions |

When debugging, display only Secret names, keys, expiration dates, certificate fingerprints, or error codes. Never paste private key contents, passwords, or tokens into tickets, logs, or screenshots.

## 11. Lifecycle Management Checklist

- [ ] Every Secret has a clear owner, purpose, namespace, and expiration.
- [ ] Secrets are stored in a secret manager or Kubernetes Secrets with encryption at rest enabled.
- [ ] No plaintext passwords, tokens, private keys, or `htpasswd` files exist in Git/ConfigMaps.
- [ ] RBAC restricts `get`/`list`/`watch` on Secrets; Pod creation permissions in the namespace are also controlled.
- [ ] `OpenTelemetryCollector` mounts only required Secrets, in read-only mode.
- [ ] OTLP receiver, Query server, and storage client use TLS aligned with trust boundaries.
- [ ] mTLS is configured where client workload identity authentication is needed.
- [ ] Jaeger UI, Query HTTP, and gRPC are protected with authentication and network policies.
- [ ] Secret rotation includes rollout/reload, trace write/read verification, and old credential revocation.
- [ ] Alerts exist for certificate expiration and schedules exist for token/password rotation.
- [ ] Instrumentation and pipelines prevent credentials or sensitive data from entering spans.
- [ ] Access auditing, incident response procedures, and revocation plans are in place.

## References

- [Jaeger v2.23 - Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — TLS/mTLS matrix, storage authentication, Query UI/API, and `basicauth` configuration.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — YAML configuration, environment variables, `jaeger_storage`, and `jaeger_query`.
- [OpenTelemetry Operator - Creating an OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator/blob/main/docs/getting-started/collector.md) — `OpenTelemetryCollector` configuration and how the Operator propagates configuration into Pods.
- [OpenTelemetry Collector - Configuration](https://opentelemetry.io/docs/collector/configuration/) — referencing environment variables in Collector configuration.
- [OpenTelemetry Collector - Security Best Practices](https://opentelemetry.io/docs/security/config-best-practices/) — securing configuration, certificates, authentication, and pipelines.
- [OpenTelemetry Collector - TLS Configuration](https://github.com/open-telemetry/opentelemetry-collector/blob/main/config/configtls/README.md) — TLS/mTLS, CA, cert, key, and reload configuration.
- [Kubernetes - Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volumes, env, data updates, and access restrictions.
- [Kubernetes - Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — encryption at rest, least-privilege RBAC, and protecting secret data.
- [Kubernetes - Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — configuring encryption of API data such as Secrets in `etcd`.
