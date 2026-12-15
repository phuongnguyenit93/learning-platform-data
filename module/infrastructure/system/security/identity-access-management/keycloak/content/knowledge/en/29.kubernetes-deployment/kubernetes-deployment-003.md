# Secrets, ConfigMaps, and Credential Sources

## Objectives and Scope

Deploying Keycloak on Kubernetes requires multiple categories of data: hostnames, pool limits, trusted CAs, database passwords, TLS private keys, and integration credentials. Putting everything into a single manifest or ConfigMap increases exposure risk and makes secret rotation hard to govern.

This lesson in the **Kubernetes Deployment** chapter helps you:

- Classify data that belongs in a ConfigMap, Secret, or external secret store.
- Reference exact keys and namespaces without embedding real values in shared configurations.
- Distinguish environment variables, file mounts, and Keycloak Operator fields.
- Understand who issues a credential, who distributes it, and who actually revokes it.
- Verify updates across every Pod, process, and new connection.
- Control Secret read access, Pod creation privileges, logging, and recovery.

Examples use namespace `identity-prod`, Keycloak, PostgreSQL, and LDAP/SMTP/IdP integrations. Content focuses on general security infrastructure independent of application language or framework. Manifests are illustrative structural references; check exact Kubernetes, Keycloak, Operator, and CRD versions before use.

## 1. Classifying by Confidentiality and Integrity

### 1.1. ConfigMaps and Secrets Serve Two Purposes

| Data | Typical Appropriate Location | Reason |
|---|---|---|
| Hostname, database host, pool size | ConfigMap or managed CR configuration | Not credentials; need review and versioning |
| Public CA certificates | ConfigMap or protected trust material source | Integrity must be protected; not secret like private keys |
| Database password | Secret or external secret store | Used to authenticate and access data |
| TLS private key | Appropriately typed Secret or secure file provisioning | Sensitive material for TLS termination endpoints |
| LDAP bind password, SMTP credentials, IdP client secret | Secret source and Keycloak-supported consumption path | Must not reside in public realm/deployment configs |
| Registry credentials | Appropriate image pull secret mechanism | Authenticates to registry, distinct from Keycloak credentials |
| Workload identity tokens | Appropriate service account / workload identity mechanism | Have distinct audience, permissions, and lifetime |

ConfigMaps do not provide confidentiality. Secrets are meant for sensitive data, but base64 in `data` does not mean secure encryption. See [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) and [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### 1.2. Non-Secret Data Can Still Impact Security

A hostname or public CA is not a password, yet modifying them can redirect where Keycloak sends credentials or change which servers are trusted. Permissions to edit ConfigMaps/CRs must be protected like security configuration privileges.

Do not treat ConfigMaps as data anyone may edit. Distinguish **does not need secrecy** from **does not need access control**.

### 1.3. Do Not Turn Every Keycloak Datum into a Kubernetes Secret

Certain realm data and key material are managed by Keycloak in the database or providers per configuration. Kubernetes Secrets do not automatically become the storage for all client secrets or realm signing keys simply because Keycloak runs in a Pod.

Load values from Secrets only when there is a supported consumption path and clear purpose. Do not export private keys from a managed system into manifests to "standardize on Kubernetes."

## 2. Authoritative Source Differs from Distribution Object

```mermaid
flowchart LR
    O[Database / IdP / SMTP / Directory] -->|Issues or accepts credential| V[Secret Manager / Vault]
    V -->|Syncs or provisions files| S[Kubernetes Secret / Volume]
    S -->|Referenced or mounted| K[Keycloak Pod]
    C[ConfigMap / Secret-free CR] --> K
    K -->|Authenticates over protected connection| O
```

This diagram may change if the workload fetches secrets directly from an external store. What matters is identifying who has authority to create and revoke credentials.

| Role | Responsibility |
|---|---|
| Credential-issuing system | Generates, validates, and revokes at database/IdP/SMTP/LDAP |
| Secret store | Stores versions, enforces access control, audits, and supplies values |
| Syncer/agent/CSI/controller | Delivers values to where the workload consumes them |
| Kubernetes | Manages objects, references, and distribution per mechanism |
| Keycloak/Operator | Applies configuration and maps credentials to proper fields |
| Operations team | Verifies, tracks expiration, and coordinates changes |

Creating a new Secret does not automatically change the database password. Deleting a Secret does not make the database reject a copied value. Revocation must occur at the system that holds authentication authority.

## 3. Object and Namespace Design

### 3.1. Separating by Environment and Purpose

Example reference names:

```text
identity-prod/keycloak-db-credentials
identity-prod/keycloak-server-tls
identity-prod/keycloak-mail-credentials
identity-prod/keycloak-runtime
identity-prod/keycloak-corporate-ca
```

Namespaced names help humans and systems distinguish objects, yet permissions must actually enforce boundaries. Staging workloads must not read production Secrets just because the same deployment team manages both.

Do not cram unrelated credentials into one large Secret shared across many Pods. Splitting objects by purpose limits read scope, rotation blast radius, and audit scope without creating unmanageable complexity.

### 3.2. Keys Must Be an Explicit Contract

A Secret with the right name but missing key `password` will fail a reference expecting that key. Document clearly:

```text
Object name and namespace
Key name
Expected data type / encoding
Source and version
Consuming workload / field
Update application method
```

Pod Secret/ConfigMap references and Operator references generally require same-namespace objects per their mechanisms. Do not assume prefixing a namespace onto a name grants cross-namespace read access.

### 3.3. Never Commit Secret Values to Git as Base64

Base64 `data` and convenient `stringData` do not make manifests safe to commit. Anyone reading the repository can decode the values or read plaintext directly.

If a GitOps workflow uses encrypted artifacts or external-store references, govern decryption keys, controllers, and corresponding access rights. Encrypting manifests addresses only part of the lifecycle; values still need protection during distribution and use.

## 4. Self-Managed Pod Example: ConfigMap and `secretKeyRef`

### 4.1. ConfigMap Holding Non-Sensitive Values

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: keycloak-runtime
  namespace: identity-prod
data:
  KC_HOSTNAME: "https://sso.example.org"
  KC_DB_URL_HOST: "db.internal.example.org"
  KC_DB_URL_DATABASE: "keycloak"
  KC_DB_POOL_MAX_SIZE: "25"
```

This serves as a value source for the workload; Keycloak does not automatically read Kubernetes objects simply because a ConfigMap uses those keys. The Pod must receive them through configured environment variables or files.

Numeric and boolean values in environment fields are represented as strings. Do not mix Kubernetes schemas with `keycloak.conf` formatting or arbitrary server flags.

### 4.2. Specific References Instead of Copying Passwords

The snippet below is part of a self-managed Pod template, not a complete Deployment and not Keycloak CR syntax:

```yaml
spec:
  containers:
    - name: keycloak
      env:
        - name: KC_HOSTNAME
          valueFrom:
            configMapKeyRef:
              name: keycloak-runtime
              key: KC_HOSTNAME
        - name: KC_DB_URL_HOST
          valueFrom:
            configMapKeyRef:
              name: keycloak-runtime
              key: KC_DB_URL_HOST
        - name: KC_DB_USERNAME
          valueFrom:
            secretKeyRef:
              name: keycloak-db-credentials
              key: username
        - name: KC_DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: keycloak-db-credentials
              key: password
```

Real Secrets are provisioned via the secret management process; this lesson contains no live values to apply. Other fields such as image, command, database engine, TLS, and resources must still be configured appropriately.

`envFrom` can be convenient, but loading an entire object into the environment obscures consumption scope and risks key collisions. Explicit references make it clear during review which fields are allowed.

### 4.3. Runtime Read Permissions Still Matter

Environment variables reside in the process and can be read by anyone with sufficient workload, runtime, or debugging permissions. Never print `env` or full configuration dumps during troubleshooting.

Secret references keep plaintext out of manifests, but do not protect against someone authorized to run arbitrary code inside a container receiving the secret. Guard `exec`, ephemeral/debug containers, workload edits, and log/dump access as well.

## 5. File Mounts: TLS, CA, and File-Based Secrets

### 5.1. Example Read-Only TLS Secret Mount

Illustrative Pod template snippet:

```yaml
spec:
  containers:
    - name: keycloak
      env:
        - name: KC_HTTPS_CERTIFICATE_FILE
          value: /run/keycloak-tls/tls.crt
        - name: KC_HTTPS_CERTIFICATE_KEY_FILE
          value: /run/keycloak-tls/tls.key
      volumeMounts:
        - name: server-tls
          mountPath: /run/keycloak-tls
          readOnly: true
  volumes:
    - name: server-tls
      secret:
        secretName: keycloak-server-tls
        items:
          - key: tls.crt
            path: tls.crt
          - key: tls.key
            path: tls.key
```

TLS Secrets typically use `tls.crt` and `tls.key`. The certificate/chain, hostname, and matching private key must align; the mere existence of the Kubernetes object does not prove a TLS handshake succeeds.

`readOnly` restricts writes through the mount as configured, without hiding contents from authorized reading processes. File permissions, UID/GID, and security context must be verified in the actual image/platform; do not copy a mode and then widen permissions if the container cannot read it.

### 5.2. Public CAs Can Reside in a ConfigMap

Trust material without private keys can be distributed via a ConfigMap or equivalent managed source. Integrity remains critical: modifying a CA can alter which servers or clients are trusted.

Do not place private keys into a ConfigMap alongside CA files for convenience. Do not mount over the image's entire configuration directory if doing so masks required default files. Use a dedicated path and explicitly configure which files are read.

### 5.3. Having a Secret File Does Not Mean Keycloak Knows How to Read It

A password mounted at `/run/secrets/db-password` is not automatically used by the server unless a supported configuration source is configured. Do not put a file path into `KC_DB_PASSWORD` expecting it to read file contents; do not assume every variable has a `_FILE` variant.

Keycloak's vault supports specific realm fields. If using a file-based vault for LDAP/SMTP/IdP, configure the provider, resolver, and secret names properly. This differs from supplying the server's database password. See [Keycloak: Using a vault](https://www.keycloak.org/server/vault).

## 6. When Using the Keycloak Operator

### 6.1. Use Official CR Fields

The Operator defines its own schema to reference credentials and TLS. Example per current documented CRDs:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: learning-sso
  namespace: identity-prod
spec:
  instances: 2
  db:
    vendor: postgres
    host: db.internal.example.org
    database: keycloak
    usernameSecret:
      name: keycloak-db-credentials
      key: username
    passwordSecret:
      name: keycloak-db-credentials
      key: password
  http:
    tlsSecret: keycloak-server-tls
  hostname:
    hostname: https://sso.example.org
```

This is a structural reference example and excludes database TLS, networking, ingress, resources, and full production requirements. `apiVersion` must match the installed CRD rather than being copied from memory of another release. See [Keycloak Operator: Basic deployment](https://www.keycloak.org/operator/basic-deployment).

Do not mix Pod `env` into `spec.db` of a Keycloak CR. Likewise, `KC_DB_PASSWORD` is a server environment option name, not an arbitrary key replacing `passwordSecret` in the CR.

### 6.2. `additionalOptions` and Configuration Sources

For options lacking top-level fields, the Operator may support `additionalOptions` with literal values or Secret references. Prefer official top-level fields when present and use exact documented option names.

Do not use custom environment variables to override options managed by Operator logic via official fields/options. The Operator may fail to infer configuration state from those variables. See [Keycloak Operator: Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

Do not edit Operator-generated Deployments/Pods as a persistent configuration source; reconciliation can overwrite changes. Update the CR or managed source and inspect the resulting resources.

### 6.3. References Can Trigger Rollouts

Current Operator documentation describes watching referenced Secrets/ConfigMaps and triggering rolling restarts when meaningful changes are detected. That differs from the default behavior of a self-managed Deployment.

Check the exact version, which objects the Operator tracks, and the detection mechanism. Do not assume every file written by an external agent or every Secret in the same namespace is automatically watched by the Operator.

Monitor reconciliation, rollouts, readiness, and new flows after an update. "The Secret changed" does not prove every Pod is using the new value.

## 7. Update Behavior: Three Distinct Milestones

```text
New value at source
    -> cluster object/file updated
    -> running processes and new connections actually use new value
```

### 7.1. Environment Variables Do Not Change in Running Processes

Values injected via `secretKeyRef` or `configMapKeyRef` are resolved at container startup. Editing the object does not update the environment of running processes; an appropriate recreation/rollout mechanism is required.

### 7.2. Volumes Follow Separate Update Rules

Secret/ConfigMap volume mounts can be updated by kubelet via Kubernetes mechanisms, though not necessarily instantaneously. `subPath` mounts do not receive the same automatic updates. See detailed behavior in [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) and [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Even once a file is updated, the application must have a reload mechanism. Do not assume all Keycloak options hot-reload. Certificates, server settings, and realm providers can have different reload lifecycles.

### 7.3. Immutable Objects and Versioned Names

When using immutable objects or revisioned names, rotate by creating a new object and updating the reference. Retain prior versions still needed for active rollouts/rollbacks, then clean them up on schedule.

Do not put plaintext secrets or easily guessable hashes of passwords into checksum/annotations as public indicators. Use safe revision/version IDs and your chosen controller's mechanism.

## 8. External Credential Sources and Workload Identity

### 8.1. Common Patterns

| Pattern | Value Path | What to Control |
|---|---|---|
| Automation creating Kubernetes Secrets | Source store → Secret API → Pod | Controller privileges, encryption at rest, backups, and rollouts |
| CSI/agent provisioning files | Source store → volume/file → workload | Store permissions, sync timing, file permissions, and reloads |
| Direct workload API fetch | Workload identity → store → process | Supported library/provider, timeouts, token lifetime, and permissions |
| GitOps with encrypted/referenced data | Repo → controller → Secret/runtime source | Decryption keys, pipeline privileges, and post-decryption plaintext |

No pattern keeps secrets out of memory at the point of use. Choose based on audit requirements, operability, and support scope, then verify the entire path.

### 8.2. Kubernetes Service Accounts Differ from Keycloak Service Accounts

A Kubernetes ServiceAccount is the workload's identity to Kubernetes and compatible integrations. A Keycloak client's service account is an application identity inside a realm. They have separate lifecycles, audiences, and privileges.

Do not substitute a Kubernetes token for a database password or OIDC client secret unless explicitly supported by the target system and deployment integration.

When integrating workload identity, prefer tokens with scoped lifetimes and audiences rather than copying unmanaged long-lived tokens. If the workload does not need Kubernetes API access, evaluate disabling automatic token mounting as supported by the deployment. See [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

### 8.3. Dynamic Credentials Need a Refresh Mechanism

A short-lived token issued at startup may expire while the Pod is still running. Know what renews it, how Keycloak reloads it, and which credentials the connection pool uses when opening new connections.

Do not merely swap a static secret for a short-TTL token and consider the lifecycle complete. Test expiration, temporary store unavailability, new nodes, and failover.

## 9. RBAC and Indirect Secret Access

### 9.1. Do Not Inspect Only `get Secret`

`get`, `list`, and `watch` on Secrets are sensitive permissions. At the same time, anyone able to create or edit Pods in a namespace may attempt to mount or run a workload that reads Secrets, depending on active policies.

Therefore, review together:

- Direct Secret read permissions.
- Permissions to create/modify workloads and select ServiceAccounts.
- `exec`/debug or ephemeral container permissions.
- ConfigMap/CR/endpoint modification permissions.
- Controller/Operator privileges and watched namespace scope.
- Node, control plane, and backup access.

Good practices are detailed in [Kubernetes: Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

### 9.2. Separate Identities and Scope

The Operator needs permissions to orchestrate managed resources; Keycloak Pods do not inherently need those same permissions. A secret sync controller does not need permission to edit every CR or read every environment.

Grant least privilege by role and namespace. If a controller can read all production secrets, assess the blast radius of the controller itself, its image, and its update path.

### 9.3. Encryption at Rest, Auditing, and Backups

Configure Secret encryption at rest per cluster capabilities and policy. Protect encryption keys, etcd/control-plane backups, and backup download access. Base64 in API representations does not replace this step.

Auditing should identify who read, modified, or referenced data without writing a plaintext copy into logs. Check audit policy request/response logging levels and who can read audit logs.

## 10. Secret Rotation Across Source and Pods

### 10.1. General Runbook

1. Identify the credential, authoritative source, all consumers, and update method per type.
2. Verify whether the source supports two concurrent credentials/accounts during transition.
3. Generate the new value and store it under a managed version.
4. Sync the object/file or update the reference with exact namespace/key.
5. Let the Operator roll out or execute the chosen rollout mechanism for self-managed workloads.
6. Exercise new connections and flows across representative Pods, including newly created Pods.
7. Revoke the old credential at the target system once safe, then re-verify.
8. Clean up old versions/temporary artifacts on schedule and record result metadata.

Do not assume changing a Kubernetes Secret terminates existing database connections using the old password. Old pools can continue operating, masking a Pod that has not updated.

### 10.2. Rotation Can Trigger Rollouts and Impact Capacity

Account for concurrent Pods, connection budgets, and drain times. A Secret shared across multiple deployments may trigger multiple rollouts depending on controller behavior.

When changing both username and password, keep the pair consistent. Updating two keys or objects independently can create a mismatch window unless ordering and application are guaranteed.

### 10.3. Rollbacks Must Match the Authoritative Source

Reverting to an old reference works only if the old credential is still accepted by the source and remains uncompromised. Never roll back to an exposed or revoked value.

After restoring a cluster or Secret from backup, reconcile against the versions currently accepted by the database/IdP/SMTP/LDAP. Never resurrect an old credential simply because a backup object still holds it.

## 11. Safe Troubleshooting

### 11.1. Inspect Metadata First

Names, types, and keys can be inspected without intentionally decoding values, for example:

```bash
kubectl -n identity-prod get secret keycloak-db-credentials \
  -o go-template='{{.metadata.name}}{{"\n"}}{{range $k, $v := .data}}{{$k}}{{"\n"}}{{end}}'
```

This command formats only names and keys in output, yet it remains an API read of the Secret object requiring proper RBAC. Clients/tools receive the object data; do not treat masked CLI output as a new authorization boundary.

Never run `kubectl get secret ... -o yaml` and paste the output into a ticket. Never print environment variables or volume contents to "prove the Pod received the right value."

### 11.2. Common Failure Matrix

| Symptom | Questions to Check |
|---|---|
| Pod fails to start on reference | Does the object have the exact namespace/name/key? |
| Pod runs but authentication fails | Are source value, characters, version, and endpoint accurate? |
| Secret changed but behavior unchanged | How do env/volume/Operator/reload apply updates? |
| Only new Pods fail | Did mount, permissions, image, source, or reference diverge? |
| File updated but old connections work | Are processes/pools still holding the old value? |
| Operator reverts configuration | Are generated resources being edited instead of the CR? |
| Source secret is right, server sees different value | Did shell/templating/interpolation alter characters? |
| Permission denied on file | Do UID/GID/security context and mount permissions align? |

For `$` characters or expressions in credentials, check your Keycloak release's literal-preservation mechanism, such as the `KCRAW_` prefix where supported. Do not arbitrarily rename variables inside an Operator-managed CR when an official field exists; use the Operator-supported path.

## 12. Verification Matrix

Use test secrets and resources within authorized scope. Never place production credentials into test environments just to check connectivity.

| Case | Expected Evidence |
|---|---|
| ConfigMap contains no secrets | Schema/content review and pipeline do not embed secret values |
| Required key missing | Clear failure; no fallback to weak passwords or default endpoints |
| Wrong-namespace reference | Cannot silently read another environment's Secret |
| Unauthorized user | RBAC/admission enforces direct and Pod-mediated boundaries |
| Env-based update | Pods recreated per defined mechanism; new version used |
| Volume/`subPath` update | Behavior understood with appropriate application step |
| Operator reference change | Reconciliation/rollout and new flows succeed |
| Secret with special characters | Value reaches consumer intact |
| External store temporary outage | Designed behavior; no log leaks or fallback to default credentials |
| Database/IdP/LDAP/SMTP rotation | New consumers work; old credential revoked at source |
| Restore | Revoked versions are not reused and permissions do not widen |
| Logging/debugging | No plaintext, tokens, or private keys in collected data |

Close changes with metadata such as object/reference, secret version, Pod revision, rollout timestamp, and new connection results. Live values never belong in change records.

## 13. Applied Exercise

A team places both the hostname and database password into the same ConfigMap. The TLS Secret is mounted via `subPath`. When the database password changes, they update only the ConfigMap and see that Pods stay healthy. They use the Operator but edit environment variables directly on the generated Deployment. Support staff lack `get Secret` permission but can create arbitrary Pods in the namespace.

**Task:** Identify the risk paths and propose a proper management structure.

**Analysis Outline:**

1. Move the password to a managed secret source, assess prior exposure through ConfigMaps/repositories/logs, and revoke if needed. Keep the hostname in integrity-protected configuration.
2. Recognize that TLS updates via `subPath` do not follow automatic volume updates. Use an appropriate mount/rollout/reload mechanism and test new handshakes.
3. Pod health may not force opening new database connections. Verify credential version, processes, and new pools.
4. Update fields/references in the Keycloak CR per schema rather than editing generated resources that reconciliation will overwrite.
5. Review Pod creation, ServiceAccount, `exec`/debug, and admission controls—not only `get Secret`.
6. Test new nodes/Pods and restores to prove the workflow does not rely on cached plaintext or stale in-process state.

Credential distribution contract template:

```text
Purpose, environment, and owning system:
Source store and version:
Kubernetes namespace/object/key or volume path:
Workload identity and read permissions:
Consuming Keycloak field/configuration source:
Operator/self-managed and update application method:
Distribution timing, reload/rollout, and new connection check:
Source revocation and rollback:
Audit/retention/backup:
Verification evidence and owner:
```

Secrets and ConfigMaps are mechanisms in the distribution chain, not the entire credential management system. Sound design keeps sensitive values out of shared artifacts, bounds access at each hop, and verifies which version Keycloak is actively using across every required Pod.