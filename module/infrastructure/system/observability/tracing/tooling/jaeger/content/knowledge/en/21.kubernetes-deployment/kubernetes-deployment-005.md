# Storing Configuration in ConfigMaps and Secrets in Secrets

When deploying Jaeger v2 on Kubernetes, operational configuration should be managed via ConfigMaps while credentials or private keys are separated into Secrets. This separation lets you update endpoints, pipelines, sampling, and storage options without rebuilding container images, while restricting access to passwords, tokens, and certificates.

Jaeger v2 uses YAML configuration following the OpenTelemetry Collector model. Pods must receive the right configuration file, environment variables, and TLS files before the Jaeger process starts. ConfigMaps and Secrets are two mechanisms for supplying data to Pods; they do not validate the Jaeger schema, establish storage connections automatically, or guarantee the application hot-reloads configuration on updates. Therefore, mounts, references, and rollouts must be designed explicitly.

## 1. Distinguishing ConfigMaps and Secrets

ConfigMaps store non-sensitive configuration. Secrets store data requiring access control, such as storage passwords, tokens, private keys, or client certificates. Both are namespaced Kubernetes resources and can be referenced by Pods via environment variables or volumes.

| Criterion | ConfigMap | Secret |
| --- | --- | --- |
| Purpose | Non-secret configuration | Credentials and sensitive data |
| Examples | OTLP receivers, pipelines, service endpoints, batch processors | Elasticsearch/OpenSearch passwords, tokens, TLS private keys |
| Delivery to Pod | Environment variables, volumes, files | Environment variables, volumes, files |
| Default encoding | Data is not automatically encrypted in etcd | Values in manifests are typically base64; base64 is not encryption |
| Access control | RBAC by namespace/resource | Requires stricter RBAC limiting users and workloads with read access |
| Updates | Volumes may be synced periodically by kubelet; env requires new Pods | Volumes update via projected volume mechanism; env requires new Pods |
| Recommended data | Operational parameters safe for internal visibility | Passwords, tokens, certificates/private keys, and credentials |

Do not place passwords, tokens, private keys, or connection strings containing credentials in a ConfigMap. Do not treat Secrets as automatically secure storage: configure encryption at rest for etcd, restrict RBAC, protect backups, and control read access on nodes.

## 2. Identifying Required Jaeger v2 Configuration

Before creating Kubernetes resources, identify which roles the Jaeger process will run and what values it requires. Jaeger v2 can run separated ingest/query configurations or a combined configuration depending on the deployment model. Each Deployment should only receive the values needed for its role.

For example, a Jaeger v2 instance receiving OTLP and writing traces to an Elasticsearch backend might need:

**Non-secret configuration in ConfigMap**

- OTLP receiver listen addresses and enabled protocols.
- Logical backend name and storage endpoints.
- Traces pipeline, processor, and exporter settings.
- Query extension configuration reading the corresponding logical backend.
- Paths to CA certificates or client certificates if TLS is required.
- Batch, memory limiter, and operational limit options.

**Sensitive data in Secret**

- Password for the storage writer account.
- Tokens or credentials required by the backend.
- TLS client private key and certificate if mutual TLS is used.
- Other credentials per organizational policy.

Service names, namespaces, internal endpoints, and backend names can usually live in ConfigMaps, subject to organizational data classification policies. Any URL embedding a username/password or token must be treated as sensitive data.

## 3. Creating a ConfigMap for the Jaeger Configuration File

A ConfigMap can store the entire Jaeger v2 YAML file under a single key, such as `config.yaml`. Kubernetes mounts that key as a file inside the container.

Example manifest:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-config
  namespace: observability
data:
  config.yaml: |
    extensions:
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
              username: jaeger_writer
              password: "${env:ES_PASSWORD}"
              tls:
                ca_file: /etc/jaeger/tls/ca.crt

      jaeger_query:
        storage:
          traces: primary

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318

    processors:
      memory_limiter:
        check_interval: 1s
        limit_percentage: 75
      batch:
        timeout: 1s

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [jaeger_storage_exporter]
~~~

This is an illustrative configuration for a Jaeger v2 distribution containing those components and fields. Cross-check the storage backend, TLS, and component schemas against the exact Jaeger release being deployed. If your release's storage plugin uses different field names or structures, adjust the file per the matching version's documentation.

The environment reference in the example is resolved by the Collector configuration resolver when loading YAML. The ConfigMap only stores the reference variable name, not the password. The Pod receives that variable from a Secret in the next step. Never replace this reference with a real password in the ConfigMap.

Create the ConfigMap:

~~~bash
kubectl apply -f jaeger-configmap.yaml
kubectl get configmap jaeger-config -n observability
~~~

If you want to generate a ConfigMap directly from a prepared configuration file:

~~~bash
kubectl create configmap jaeger-config \
  --namespace observability \
  --from-file=config.yaml=./config.yaml \
  --dry-run=client -o yaml
~~~

You can feed the inspected output into your organization's manifest management workflow. Never include credentials in the input file. ConfigMaps have a size limit; typical Jaeger configurations are well below this limit, though ConfigMaps should not be used to store large artifacts or binary data.

## 4. Creating Secrets for Credentials

### 4.1. Creating a Secret from a Protected Source

Do not commit real passwords directly into Git or standard Kubernetes manifests. One way to create a Secret from a file provided through a secure channel:

~~~bash
kubectl create secret generic jaeger-storage-auth \
  --namespace observability \
  --from-file=password=./secure-input/storage-password.txt
~~~

The input file must be supplied by a secret manager or your organization's secure workflow, have restricted read permissions, and reside outside the repository. The command above creates a key named `password` in the `jaeger-storage-auth` Secret.

If your organization uses External Secrets Operator, Secrets Store CSI Driver, or a secret manager, prefer integrating that secret source to sync Secrets or mount data directly per platform policy. When using manifests with `stringData`, only render real values during a secure deploy step; never commit rendered files to a repository.

### 4.2. Base64 Is Not Encryption

Kubernetes Secrets represent the `data` field using base64 in YAML/JSON. Base64 is merely an encoding, and anyone with the content can decode it. Seeing a value as a base64 string does not mean it is protected.

Apply the following controls:

- Enable encryption at rest for Secrets in etcd per cluster policy.
- Restrict `get`, `list`, and `watch` Secret permissions via RBAC; avoid granting read access to all Secrets in a namespace.
- Do not grant Secret read permissions to unnecessary ServiceAccounts.
- Protect etcd backups and Secret exports.
- Never print Secret contents in logs, CI output, terminal recordings, or tickets.
- Rotate credentials and revoke old ones according to policy.

### 4.3. Inspecting Metadata Without Exposing Secret Values

You can verify a Secret exists with:

~~~bash
kubectl describe secret jaeger-storage-auth -n observability
~~~

This command shows metadata, key names, and byte sizes without printing the password contents. Avoid running `kubectl get secret -o yaml` or `kubectl get secret -o json` in recorded terminal sessions, as the output contains base64-encoded values.

## 5. Injecting Secrets into Pods via Environment Variables

When Jaeger needs a password as a configuration string, use `secretKeyRef` to inject the specific key into an environment variable:

~~~yaml
env:
  - name: ES_PASSWORD
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-auth
        key: password
        optional: false
~~~

When the container starts, the `ES_PASSWORD` environment variable receives the value from the Secret. The YAML file in the ConfigMap references that variable using environment interpolation syntax supported by Jaeger v2/Collector.

The advantage of this approach is that the configuration file stays free of passwords. However, environment variables reside in the process environment and can be exposed through debugging tools, process dumps, or Pod exec access. Use this only when the application supports environment variables and security policy permits this delivery mechanism.

Key notes:

- The key `password` must exist in the Secret.
- The Secret and Pod must be in the same namespace.
- If the key does not exist and `optional` is `false`, the Pod/container cannot start as intended.
- Never place passwords directly in the Deployment's `value` field.
- Avoid `envFrom` when only a few keys are needed; explicit references prevent accidental imports or variable name collisions.
- Updating a Secret does not update environment variables in running containers. New Pods must be created to pick up the new value.

## 6. Mounting Secrets as Files for TLS

Some backends require a CA certificate, client certificate, or private key as files. In that case, mount the Secret as a read-only volume and reference the paths in the Jaeger configuration.

Example creating a TLS Secret from securely provided files:

~~~bash
kubectl create secret generic jaeger-storage-tls \
  --namespace observability \
  --from-file=ca.crt=./secure-input/ca.crt \
  --from-file=tls.crt=./secure-input/client.crt \
  --from-file=tls.key=./secure-input/client.key
~~~

In the Pod:

~~~yaml
volumes:
  - name: storage-tls
    secret:
      secretName: jaeger-storage-tls
      defaultMode: 0440

containers:
  - name: jaeger
    volumeMounts:
      - name: storage-tls
        mountPath: /etc/jaeger/tls
        readOnly: true
~~~

The files appear under `/etc/jaeger/tls`. Receiver/exporter or storage TLS configuration can reference the CA, certificate, and key according to the actual component schema. For example, `ca_file`, `cert_file`, and `key_file` are common field names in Collector component TLS configs; verify the exact fields supported by the storage plugin or component in use.

If only a public CA certificate is needed, a ConfigMap may be used for the CA certificate per organizational policy. Private keys and client credentials must remain in Secrets. Never put a private key into a ConfigMap merely to mount them in the same directory.

File permissions must be compatible with the UID/GID running Jaeger. If the container runs as non-root, verify volume read permissions; `fsGroup` or appropriate permission settings may be needed. Do not broaden file permissions further than necessary just to fix permission errors.

## 7. Mounting ConfigMap and Secret in a Deployment

The following Deployment example combines a configuration file from a ConfigMap, a password from a Secret via an environment variable, and TLS certificates from a Secret volume:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:<pinned-version-or-digest>
          args:
            - --config=/etc/jaeger-config/config.yaml
          env:
            - name: ES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: jaeger-storage-auth
                  key: password
                  optional: false
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger-config
              readOnly: true
            - name: storage-tls
              mountPath: /etc/jaeger/tls
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
            items:
              - key: config.yaml
                path: config.yaml
        - name: storage-tls
          secret:
            secretName: jaeger-storage-tls
            defaultMode: 0440
~~~

Replace the image placeholder with a release pinned by tag or digest. The `--config` flag and path must match how the Jaeger v2 image is launched in the release being used. If the image already defines default `command/args` or a custom entrypoint wrapper, check the image documentation to avoid unintentionally overriding the command.

The manifest assumes the ConfigMap and both Secrets already exist in the `observability` namespace. If the environment does not use TLS client certificates, omit the TLS volume and corresponding file references. If the Jaeger config does not use a storage password, omit the Secret environment variable. Mount only what the process needs.

If Jaeger is split into separate Deployments for ingest and query roles, each Deployment can use its own ConfigMap and mount only the Secrets it needs. For example, query only needs read access to storage; ingest needs write access. Separating credentials by role limits impact if one workload is compromised.

## 8. Configuration Resolution Flow from ConfigMap and Secret

The configuration loading flow can be summarized as follows:

~~~mermaid
flowchart TB
    CM[ConfigMap: config.yaml] -->|Volume mount| POD[Jaeger Pod]
    SEC[Secret: storage password] -->|secretKeyRef| ENV[Environment ES_PASSWORD]
    TLS[Secret: TLS files] -->|Read-only volume| FILES[Certificate and private key]
    POD --> CFG[Jaeger v2 reads YAML]
    ENV --> CFG
    FILES --> CFG
    CFG --> R[OTLP receiver]
    CFG --> P[Processors]
    CFG --> E[Storage exporter]
    E --> S[(Storage backend)]
    S --> Q[Jaeger Query]
~~~

There are three distinct mechanisms:

1. **ConfigMap volume mount** supplies the YAML file. File contents do not automatically become environment variables.
2. **secretKeyRef** supplies a Secret value to an environment variable. The YAML file must reference that variable if supported by the configuration resolver.
3. **Secret volume** supplies certificate/key files at container paths. TLS configuration must reference the exact paths, and the component must have read permissions.

Do not confuse key names inside ConfigMaps/Secrets with environment variable names. For example, key `password` inside the Secret maps to `ES_PASSWORD` inside the Pod; Jaeger YAML references `ES_PASSWORD`, not the Kubernetes key name.

## 9. Updating ConfigMaps and Secrets Safely

### 9.1. When a ConfigMap Changes

When ConfigMap contents are updated, Kubernetes updates projected volume data on its sync cycle. However, the Jaeger process does not necessarily reload the file automatically. If a file is mounted using `subPath`, ConfigMap updates are not reflected in that mount. The simplest and most controlled approach is triggering a new rollout after configuration changes.

~~~bash
kubectl apply -f jaeger-configmap.yaml
kubectl rollout restart deployment/jaeger -n observability
kubectl rollout status deployment/jaeger -n observability
~~~

With Helm, you can include a checksum of the ConfigMap contents in the Pod template annotations. When the config file changes, the checksum changes and the Deployment creates a new ReplicaSet. If using versioned ConfigMap names such as `jaeger-config-v4`, the Deployment references the new name and rolls out; this makes it immediately clear which configuration version each Pod is running.

### 9.2. When a Secret Changes

If a Secret is injected via an environment variable, running Pods retain the old value until recreated. After rotating a Secret, roll out the Pods so the process picks up the new credentials.

If a Secret is mounted as a volume, kubelet may update the projected volume contents after a delay. However, Jaeger or its TLS libraries might not automatically reload certificates. Verify the component's reload capabilities and perform a controlled rollout when needed.

### 9.3. Credential Rotation Sequence

A safe rotation procedure:

1. Create the new credential on the backend while keeping the old credential active during the transition period if supported by the backend.
2. Update the Secret through the secret manager or secure administrative channel.
3. Restart a single replica/canary to pick up the new credential.
4. Check storage connection logs, export success, and trace querying.
5. Expand the rollout to remaining replicas.
6. Revoke the old credential once all workloads are confirmed migrated.
7. Record the timestamp, Secret version, and test results without recording secret values.

Do not rotate multiple dependent credentials simultaneously without a way to determine which component is using which value.

## 10. RBAC and Protecting Configuration Data

ConfigMaps and Secrets are namespaced, yet anyone with namespace admin privileges can read or modify them. Apply least privilege:

- Deployments reference only the Secrets required for their role.
- Application ServiceAccounts do not need Kubernetes API permissions to read Secrets if data is already injected via volumes or environment variables.
- Operators only get Secret read access within the necessary namespaces and job scope.
- CI/CD may only update required resources; avoid cluster-wide Secret `list/get` permissions.
- Disable or restrict `exec` into production Pods unless necessary.
- Do not enable debug endpoints or broad shell access merely to inspect environment variables.
- Protect audit logs and backups, as they may record operations or data related to Secrets.

To verify a Pod received the expected configuration, inspect rollout status, startup logs checked not to leak secrets, and health endpoints. Avoid commands that dump the entire environment or print interpolated credential configs to a terminal.

## 11. Diagnosing ConfigMap and Secret Errors

| Symptom | Common Cause | How to Check and Resolve |
| --- | --- | --- |
| Pod reports ConfigMap not found | Wrong name or different namespace | Check ConfigMap metadata and namespace |
| Jaeger cannot read config file | Wrong `mountPath`, key, or `args` | Check volume, `items`, path, and image config flags |
| YAML parse error after mount | Bad indentation or invalid schema in ConfigMap | Read non-secret config in a test environment and validate with the exact Jaeger release |
| Password variable is empty | Wrong Secret/key, missing reference, or mismatched env name | Inspect Secret metadata, key name, and Pod spec; do not print values |
| Storage returns auth error | Expired credential or Secret not loaded into new Pod | Check rotation status, rollout, and backend errors |
| TLS handshake fails | Wrong CA/cert/key path, permissions, or certificate chain | Check mounted files, permissions, hostname/SAN, and CA chain |
| ConfigMap updated but Jaeger uses old config | Process does not reload or uses `subPath` | Trigger a new rollout; check checksum and Pod template |
| Secret updated but connection uses old password | Secret was injected via environment variable on old Pod | Restart/roll out Pods in a controlled sequence |
| Pod fails to start due to missing Secret key | Secret lacks the referenced key | Check key metadata and recreate Secret via secure source |
| Pod cannot read TLS files | Incompatible UID/GID or file mode | Adjust `fsGroup`/permissions following least privilege |

To inspect status without exposing Secrets:

~~~bash
kubectl get configmap jaeger-config -n observability
kubectl describe secret jaeger-storage-auth -n observability
kubectl describe pod -l app=jaeger -n observability
kubectl logs deployment/jaeger -n observability --tail=100
kubectl rollout status deployment/jaeger -n observability
~~~

Do not pass `-o yaml` or `-o json` when reading Secrets in a recorded terminal. If value verification is required, run a matching check inside a secure workflow that does not print values to output.

## 12. Pre-Deployment Checklist

| Check | Pass Criterion |
| --- | --- |
| Namespace | ConfigMap, Secret, and Pod are in the same namespace |
| ConfigMap | Contains only non-sensitive configuration; file key matches volume `items` |
| Secret | Passwords/tokens/private keys reside in Secrets or a secret manager |
| Environment | Env names in Pod match references in Jaeger YAML |
| TLS volume | Secret volume is read-only; paths and file permissions are correct |
| Jaeger config | Components and schema match the exact Jaeger v2 release |
| Storage/query | Exporter writes to and query reads from the same logical backend |
| Image | Image tag/digest is pinned and tested |
| Rollout | Restart mechanism exists when ConfigMaps or Secrets change |
| RBAC | Only necessary workloads and operators can read Secrets |
| Encryption | Secrets at rest and backups are protected |
| Observability | Logs, metrics, health, and trace queries are verified |
| Rotation | Procedure exists for rotating credentials and revoking old values |
| Rollback | Previous ConfigMap/Secret references and recovery plan exist |

## 13. End-to-End Practice

In a test namespace, execute the following steps in order:

1. Create a ConfigMap containing Jaeger v2 configuration with storage endpoints, OTLP receiver, pipeline, and environment variable references for credentials.
2. Create a Secret holding the password from a file provided through a secure channel.
3. If the backend requires TLS client authentication, create a separate Secret containing the certificate and private key.
4. Update the Deployment to mount the ConfigMap, inject the password via `secretKeyRef`, and mount TLS files read-only.
5. Start the Pod and inspect startup logs, readiness state, and storage connectivity.
6. Send a test trace over OTLP.
7. Search for the trace in Jaeger Query/UI to confirm the storage exporter and query extension use the same backend.
8. Modify a non-sensitive parameter in the ConfigMap, roll out again, and verify the new configuration takes effect.
9. Rotate the password in the Secret using a transition window, roll out the Pod, and confirm exports continue succeeding.
10. Audit RBAC permissions and ensure no passwords/private keys appear in logs, Git, or CI output.

The expected outcome is that Jaeger v2 reads non-sensitive configuration from the ConfigMap, receives credentials from Secrets, accesses storage over a secured connection, and continues receiving and serving traces after a controlled update.

Properly separating ConfigMaps and Secrets makes Jaeger v2 configuration easier to manage and update while reducing credential exposure risks. Effectiveness depends on pairing this separation with least-privilege RBAC, encryption at rest, version pinning, rollout testing, and a clear credential rotation workflow.
