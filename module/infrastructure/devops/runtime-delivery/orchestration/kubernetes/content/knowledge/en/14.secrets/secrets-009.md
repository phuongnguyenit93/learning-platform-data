# Integrating External Secret Stores via CSI or Suitable Controllers

> **Chapter: Secret.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, while practicing deploying, updating, monitoring, and troubleshooting workloads under **desired state** and safe operations principles. It focuses on delivering sensitive data from **external secret stores** to Kubernetes workloads without hardcoding credentials into images or Git manifests, via **Secrets Store CSI Driver**, **External Secrets Operator (ESO)**, or other suitable integrations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an **external secret store**, a **Kubernetes Secret**, a **mounted file inside a Pod**, and the **value an application actually uses**.
2. Trace the Secrets Store CSI Driver path from `SecretProviderClass`, provider, and workload identity to volumes mounted in a Pod.
3. Describe the controller synchronization mechanism via `SecretStore`/`ClusterSecretStore` and `ExternalSecret` into Kubernetes `Secret` objects for standard application consumption.
4. Choose between **direct CSI mounts**, **syncing to Kubernetes Secrets**, or other integrations based on API needs, rotation capabilities, and threat models.
5. Analyze the **rotation → refresh → volume/env update → application reload** lifecycle, including cases where data does not update automatically.
6. Read illustrative manifests and inspect status using `kubectl` **without printing secret values**, diagnosing permission, provider config, mount, sync, and rollout errors.
7. Design secure production workflows: least privilege, short-lived identities, auditing, encryption, high availability, rollbacks, and incident response when credentials leak.

## 1. Why Not Just Write Secrets in YAML?

Kubernetes provides the `Secret` object so workloads can consume sensitive data like API tokens, database passwords, or TLS certificates. However, production systems typically have multiple secret sources and operational demands:

- **Centralized source of truth:** credentials may live in a cloud secret manager, HashiCorp Vault, or an approved internal vault.
- **Per-workload authorization:** Pod A reads only Application A's paths/keys rather than accessing every secret in the namespace or cloud account.
- **Rotation, revocation, and auditing:** knowing who read a secret, when it rotates, and how to respond if exposed.
- **Reducing Git and pipeline leaks:** keeping real tokens out of repositories, CI logs, artifacts, and deployment commands.
- **Separation of duties:** platform teams manage integrations/providers, while application teams declare references and reload behavior without sharing vault admin accounts.

**Base64 is not encryption.** Data inside Kubernetes `Secret.data` is typically base64-encoded in manifests and API responses; anyone who reads that data can decode it effortlessly. Even when using `stringData` to avoid writing base64 manually, Kubernetes still stores the secret via its API storage path. RBAC, encryption at rest in etcd, and backup/control-plane protections are still required.

More importantly, delivering a secret into a **container** means processes or authorized users on the node/Pod can access it within allowed scopes. **No CSI driver or operator makes a secret completely un-leakable** once an application receives the value. The goal is minimizing the attack surface and clarifying lifecycles and access controls.

### 1.1 Four Distinct Layers of a Secret

| Layer | Examples | Questions to Verify |
|---|---|---|
| **External store** | AWS Secrets Manager, Azure Key Vault, Google Secret Manager, Vault. | Who can read which keys? Which version is active? |
| **Kubernetes integration layer** | CSI driver + provider, or External Secrets Operator. | Which identity calls the external API? Is caching/refresh active? |
| **Kubernetes consumption layer** | Volume files, Kubernetes Secrets, env `secretKeyRef`. | Is the value stored in Kubernetes API/etcd? When do Pods see new versions? |
| **Application/process** | DB client, TLS server, webhook caller. | Does it support hot reload? Has it actually switched to the new credential? |

These four layers have **independent update cadences**. A secret rotated in Vault does not mean every Pod already has a new file; a new file appearing does not mean the application's connection pool uses the new password yet.

## 2. Three Common Integration Models

There are two primary models alongside alternative patterns:

| Criterion | **Secrets Store CSI Driver** | **External Secrets Operator (ESO)** | **Agent/Injector or App Calling API Directly** |
|---|---|---|---|
| Common declarative resources | `SecretProviderClass`, CSI volume, provider-specific config. | `SecretStore` or `ClusterSecretStore`, `ExternalSecret`, target `Secret`. | Pod annotations/injector, sidecar, product-specific SDK. |
| How data reaches the Pod | Secrets are mounted as **files** inside a CSI volume. | Controller creates/updates a **Kubernetes Secret**, then consumed via `secretKeyRef`, `secret` volume, or API. | Files written by agent, sidecar endpoint, or SDK/in-memory. |
| Stored inside Kubernetes Secret/etcd? | **No**, when using direct CSI mounts alone. | **Yes**: target is a Kubernetes Secret. | Depends on design. |
| Tied to a Pod mounting it? | Mounts follow Pod/volume lifecycle; optional Kubernetes Secret syncing may depend on mounted consumers. | Controller refreshes Secrets **independently of running Pods**, per configuration. | Depends on agent/controller/app. |
| What must the app integrate? | Reading files/certificates from mount paths. | Standard Kubernetes Secret consumption. | May require SDKs, endpoints, or reload hooks. |
| Rotation | Depends on provider, version, and **auto-rotation/polling** settings; app must re-read files. | ESO refreshes target Secret; Pods pick up updates via Kubernetes mechanics and app reload. | Depends on agent/SDK and auth/token lifecycle. |
| Operational dependencies/overhead | Node CSI driver, provider plugin, identity, egress. | Controller/operator, CRDs, identity, API access, RBAC to write Secrets. | Injector/webhook, sidecar, or dedicated SDK/lifecycle. |
| Typical best fit | Needs **direct files** without creating Kubernetes Secrets; TLS/certs, file-capable apps. | Apps/Helm charts requiring `secretKeyRef` or standard Secrets; controller syncing many secrets. | Apps with native secret-manager clients, dynamic/leased credentials, or specialized requirements. |

Both primary models are **add-on extensions installed** into a cluster; they are not automatically present simply because Kubernetes has `Secret` objects. The CSI driver and ESO are distinct projects and mechanisms, not two names for the same feature.

```mermaid
flowchart TD
    V["External secret store<br/>Key / version / IAM"] --> C["CSI driver + provider<br/>Pod identity"]
    C --> F["CSI volume holding secret files"]
    F --> A["Container reads files"]
    V --> E["External Secrets Operator<br/>controller/store identity"]
    E --> KS["Kubernetes Secret (API/etcd)"]
    KS --> ENV["Env secretKeyRef<br/>or Secret volume"]
    ENV --> B["Container reads env/files"]
    C -. "Optional syncSecret" .-> KS
```

The dashed line is **not enabled by default**: CSI offers optional syncing into Kubernetes Secrets, subject to dedicated configuration and constraints. When enabled, the "no values in etcd" benefit **no longer applies** to synced secrets.

## 3. Architectural Preparation and Access Controls

Before writing manifests, verify four categories of prerequisites:

1. **Integration components installed in cluster:** Secrets Store CSI Driver and matching provider, or ESO, are installed and platform-managed. Check served CRDs/APIs rather than guessing from namespace names.
2. **External store contains needed keys/versions:** use **dummy lab data** in a test vault. Real data must be provisioned through security/platform workflows.
3. **Reader identity granted least privilege:** workload identity / federated identity / OIDC / IAM role or Vault auth; avoid static access keys in YAML, images, and logs.
4. **Networking, TLS, and policies work:** Pods/nodes/controllers can reach provider endpoints with valid DNS, trusted certificates, and permitted network egress.

### 3.1 Workload Identity vs. Static Passwords Stored in Cluster

Preferred pattern when supported by the platform:

- Pod or controller has a dedicated **ServiceAccount** in its namespace.
- The platform binds that ServiceAccount to an identity/role in the vault or cloud provider.
- The provider validates the identity token and issues **short-lived** credentials scoped solely to authorized key/secret versions.
- Secret bytes reach the Pod or target Secret within approved scope; logs/audits track activity **by identity**, never printing values.

Never drop a `Secret` containing broad cloud access keys into a namespace just to "get the integration working" when workload identity/OIDC is available. If bootstrap credentials are ever required in special cases, govern them with strict issuance, revocation, rotation, vault governance, and narrow scoping.

### 3.2 Which Permissions Must Stay Separate?

| Subject | Typical Required Rights | Should Not Receive by Default |
|---|---|---|
| Application Pod using CSI | Read external keys via matching identity; read mounted files in Pod. | Read access to all Kubernetes Secrets or secret manager admin rights. |
| CSI provider / node plugin | System/node rights and cloud APIs needed to mount; platform-managed. | Root credentials or roles reading all secrets everywhere. |
| ESO controller | Kubernetes API rights to read CRDs and create/update target Secrets; auth to external store. | Account-wide cloud admin rights unconstrained by resource. |
| Application operations team | Manage approved `SecretProviderClass`/`ExternalSecret` objects and inspect status. | Read all secret bytes in namespace/cluster or edit arbitrary RBAC. |
| CI/CD | Apply reference/target manifests and images; need not know secret values. | Print secrets to pipeline outputs or bake into chart values. |

**Note on trust boundaries:** someone permitted to create/edit Pods in a namespace may be able to mount Kubernetes Secrets accessible to that ServiceAccount/workload or abuse identity configs to read external secrets. RBAC only governs API resource operations; it does not make a namespace a hard security wall. Control Pod creation, ServiceAccounts, config CRDs, admission, and cluster-wide policies.

## 4. Secrets Store CSI Driver: Delivering Files Directly to Pods

### 4.1 Objects and Data Path

**Secrets Store CSI Driver** implements the CSI interface so Pods can mount secret data fetched from external providers. It typically comprises:

- A node-level CSI driver integrating with kubelet's volume lifecycle.
- A specific **provider plugin** (AWS, Azure, GCP, Vault, etc.) handling authentication and backend fetches.
- `SecretProviderClass` — a **namespaced** resource describing the provider and objects to fetch.
- `Pod.spec.volumes[].csi` — volume declaration invoking the driver and referencing the `SecretProviderClass`.
- Workload/ServiceAccount identity and required cloud/vault permissions.

A Pod in `secrets-lab` must reference a `SecretProviderClass` in the **same namespace**. `SecretProviderClass` is a **source/retrieval specification**, not secret bytes embedded directly inside YAML.

### 4.2 Illustrative Example with AWS Secrets Manager Provider

Assume the platform installed **Secrets Store CSI Driver** and the **AWS provider**, and nodes/workloads authenticate to AWS Secrets Manager via configured identity. A lab account holds a dummy secret named `lab/demo/api-token`.

Save `secret-provider.yaml`:

```yaml
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: demo-external
  namespace: secrets-lab
spec:
  provider: aws
  parameters:
    objects: |
      - objectName: "lab/demo/api-token"
        objectType: "secretsmanager"
        objectAlias: "api-token"
```

In the AWS provider, `objects` is a **provider-defined YAML string**, not a universal schema across all CSI providers. `objectName`, `objectAlias`, and `objectType` must match your installed provider's documentation. With Azure Key Vault, Google Secret Manager, or Vault providers, **parameters differ** from the AWS example; never swap `provider: aws` for another name expecting `parameters` to remain compatible.

Save `pod-csi-demo.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: csi-demo
  namespace: secrets-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: csi-demo
  namespace: secrets-lab
  labels:
    app: csi-demo
spec:
  serviceAccountName: csi-demo
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          # Verify only file presence/non-empty; NEVER print secrets.
          test -s /mnt/external/api-token || exit 1
          echo "External credential file mounted"
          sleep 120
      volumeMounts:
        - name: external-secrets
          mountPath: /mnt/external
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
  volumes:
    - name: external-secrets
      csi:
        driver: secrets-store.csi.k8s.io
        readOnly: true
        volumeAttributes:
          secretProviderClass: demo-external
```

**This is an integration example, not a manifest that runs on a bare cluster.** Without the driver/provider, identity bindings, lab secret, and network egress, the Pod stays stuck in `ContainerCreating`/`FailedMount`. Declaring `ServiceAccount: csi-demo` **does not automatically grant AWS secret read access**: IAM Roles for Service Accounts (IRSA), EKS Pod Identity, federated identity, or the chosen provider auth must be configured **per supported docs** with a role scoped strictly to the lab secret. Different identity mechanisms impose different node/provider requirements; never assume IRSA configuration works identically to EKS Pod Identity.

When an app uses the token, it reads `/mnt/external/api-token` with appropriate file/UID permissions and handles the value in memory. **Never** run `cat /mnt/external/api-token` or `kubectl exec ... -- printenv` and send values into chat or logs; those commands leak credentials.

### 4.3 Why Does CSI Not Necessarily Create a Kubernetes Secret?

Pods using CSI directly receive files at the mount path without requiring `kind: Secret` in the API. This is a key distinction from ESO:

- Values do not have to be stored in `Secret.data`/etcd **merely because** a CSI volume exists.
- Still, nodes, drivers/providers, and Pod processes access the secret bytes. A compromised node or file-reading process can expose the value.
- `SecretProviderClass`, provider logs, and status objects may record **names, paths, versions**, or metadata; never embed secret values in config or logs.
- Kubernetes RBAC on `Secret` does not replace external vault IAM/ACLs on the CSI path.

CSI mounts track the Pod's volume lifecycle; they are **not an API endpoint applications can query arbitrarily** without the mount and permissions.

### 4.4 Optional `syncSecret`: Creating a Kubernetes Secret Copy from CSI

Secrets Store CSI Driver can **sync** mounted data into a Kubernetes Secret via `secretObjects` and supporting driver components/permissions. Extended `SecretProviderClass.spec` example:

```yaml
spec:
  provider: aws
  parameters:
    objects: |
      - objectName: "lab/demo/api-token"
        objectType: "secretsmanager"
        objectAlias: "api-token"
  secretObjects:
    - secretName: demo-api-token
      type: Opaque
      data:
        - objectName: api-token
          key: API_TOKEN
```

This is an **illustrative variant**; do not mix it into other manifests without checking driver sync support and version behavior. Note:

1. Kubernetes Secret syncing is normally triggered only when a **Pod actively mounts** that `SecretProviderClass`; creating `SecretProviderClass` alone does not guarantee the Secret appears immediately.
2. Cleanup/lifecycle behavior when no consumer Pods remain and rotation mechanics depend on the driver implementation/version; read your installed driver's docs before treating synced Secrets as stable sources for unrelated workloads.
3. Once synced, **the value now exists in a Kubernetes Secret**, carrying API/etcd/backup/RBAC risks. The "not stored in etcd" advantage disappears for that key.
4. If apps need `env.secretKeyRef`, consider ESO so the controller manages target Secrets independently of whether a CSI Pod has mounted yet. Avoid circular dependencies where a Pod needs a Secret to start yet the Secret only appears after that same Pod mounts CSI.
5. Syncing may require enabling specific chart/driver flags and granting RBAC rights to create/update Secrets; never assume it is enabled by default.

## 5. External Secrets Operator: Syncing into Kubernetes Secrets

### 5.1 Three Common Objects

**External Secrets Operator (ESO)** is a controller reading `ExternalSecret` specs, querying providers via a `SecretStore` or `ClusterSecretStore`, and **creating/updating target Kubernetes Secrets**.

| Component | Scope / Purpose |
|---|---|
| `SecretStore` | **Namespaced** resource specifying a backend and auth method. Fits teams restricted to one store within their namespace. |
| `ClusterSecretStore` | **Cluster-scoped** resource shareable across multiple namespaces per ESO policies. Must constrain consumer namespaces, providers, and rights. |
| `ExternalSecret` | Namespaced resource mapping **which external keys** map to **which Kubernetes Secret keys**, refresh frequency, and target policy. |
| Target `Secret` | Native Kubernetes Secret created/updated by the controller, then consumed by Pods via `secretKeyRef` or normal volumes. |

```mermaid
flowchart LR
    X["External store: lab/demo/api-token"] --> ST["SecretStore: demo-store"]
    ST --> ES["ExternalSecret: demo-token"]
    ES -->|"Reconcile / refresh"| K["Secret: demo-api-token"]
    K --> EN["Pod env secretKeyRef"]
    K --> V["Pod Secret volume"]
```

Do not confuse ESO's `SecretStore` with CSI's `SecretProviderClass`: they belong to **two different API groups/controllers**, with distinct auth, provider options, and lifecycles.

### 5.2 ESO Example with AWS Secrets Manager and Workload Identity

Assume ESO is installed, the cluster serves `external-secrets.io/v1`, an AWS `SecretStore` backend is permitted by the platform, and ServiceAccount `external-secrets-reader` is bound to an IAM role permitted to read only the lab secret. Save `external-secret-demo.yaml`:

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: demo-store
  namespace: secrets-lab
spec:
  provider:
    aws:
      service: SecretsManager
      region: ap-southeast-1
      auth:
        jwt:
          serviceAccountRef:
            name: external-secrets-reader
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: demo-token
  namespace: secrets-lab
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: demo-store
    kind: SecretStore
  target:
    name: demo-api-token
    creationPolicy: Owner
  data:
    - secretKey: API_TOKEN
      remoteRef:
        key: lab/demo/api-token
```

**Compatibility warning:** ESO is an add-on component; `external-secrets.io/v1` requires the **installed CRDs to support that version**. Older clusters may serve only `v1beta1` or use different auth schemas; verify `kubectl api-resources` and `kubectl explain` on your actual cluster before applying. The `region`, `key`, and ServiceAccount names above are **lab placeholders**; IAM/OIDC/Pod Identity and access permissions must be configured to match your cloud provider and ESO installation, not merely via this YAML.

When reconciliation succeeds, ESO creates a Kubernetes Secret named `demo-api-token` in `secrets-lab` containing key `API_TOKEN`. You do not need to print the value to verify: inspect `ExternalSecret` status, Ready condition, and safe target Secret metadata.

### 5.3 Pods Consuming Synced Secrets

An application can read the Kubernetes Secret via `secretKeyRef`:

```yaml
# PodSpec excerpt; use only once the target Kubernetes Secret exists.
containers:
  - name: app
    image: registry.example.com/demo/app:1.0
    env:
      - name: API_TOKEN
        valueFrom:
          secretKeyRef:
            name: demo-api-token
            key: API_TOKEN
```

The image above is **not a verified existing artifact**; the YAML simply illustrates referencing. The app reads `API_TOKEN` at container startup. When ESO refreshes the Kubernetes Secret, **environment variables of running processes do not change automatically**; containers typically need a rollout/restart to pick up new values.

With a **full-directory Secret volume mount**, kubelet updates files in running Pods asynchronously, yet the app must re-read files. If mounting a key via `subPath`, the mounted file **does not receive live updates**. Never adopt ESO thinking the controller automatically restarts all workloads whenever a target Secret updates; **that is not built-in ESO behavior**.

### 5.4 Syncing, Ownership, and Refresh Policies

ESO offers refresh/lifecycle settings on `ExternalSecret`, varying by version:

- `refreshInterval` sets how often the controller polls/fetches updates (e.g., `1h`); it **does not guarantee** all Pods adopt new secrets within an hour.
- Some versions support `refreshPolicy` values such as `Periodic`, `OnChange`, or `CreatedOnce`. Set these only if supported by your CRD version and aligned with requirements.
- `target.creationPolicy` controls ownership of the generated Kubernetes Secret; `Owner` suits ESO-managed targets, while lifecycle/deletion semantics should be verified against your version and workflows.
- `deletionPolicy`, key/property mapping, templates/decoding, and version selection are **CRD/provider-dependent**; never copy them blindly across backends.

If `ExternalSecret` reports Not Ready, **never hand-edit the target Secret value to mask the error** under a reconciling controller: ESO will overwrite manual edits on the next cycle. Fix the external source, auth, mapping, or controller config, then verify the target after reconciliation.

## 6. Choosing the Right Model: Decision Matrix

| Requirement | Preferred Option to Evaluate | Rationale / Trade-Offs |
|---|---|---|
| App reads certs/keys from **files** and wants to avoid Kubernetes Secret copies | **Direct CSI mount**. | Avoids storing target Secrets in etcd, yet requires node driver/provider and file-capable apps. |
| Helm chart requires `env.secretKeyRef` or a standard named Kubernetes Secret | **ESO** or intentional CSI sync. | ESO manages target Secrets independently of consumer Pods; secrets are stored in Kubernetes API. |
| Software supports native Vault API, dynamic/leased credentials | **Vault SDK/agent** or approved equivalent. | Supports dedicated lease renewal/revocation, at the cost of SDK/agent coupling. |
| Need CSI files plus a Kubernetes Secret for a legacy app | **CSI + `syncSecret`** if platform supports it. | Introduces a second copy, ties sync to Pod lifecycle, and requires tracking two update paths. |
| Multiple namespaces need a shared backend | Scoped **`ClusterSecretStore`** with policies, or separate `SecretStore`s. | Convenience trades off against wider trust boundaries; audit per-tenant access carefully. |
| Secrets must remain usable if external store briefly disconnects | Inspect **mounted runtime caches**, ESO target Secrets, and HA policies. | No model guarantees infinite resilience if the external manager is down; rehearse failure drills. |
| Want zero secret copies anywhere in node or app memory | **No CSI/ESO choice achieves this absolutely.** | An app using a secret must access its bytes or delegate the capability (e.g., remote signing). |
| Want rotation without restarting workloads | CSI volume with rotation enabled, or ESO Secret volume + **app hot reload**. | Verify sync, app reload logic, and credential overlap; env never hot-reloads. |

A practical rule: **pick how the application must consume the secret first**, then select the management/rotation mechanism—never force every workload onto one driver/operator merely because it is installed in the cluster.

## 7. Rotation Is Never a Single Step

### 7.1 Update Chain with Direct CSI Mounts

An API token rotation typically follows:

1. Admin creates/updates a **new version** in the external store.
2. Provider returns the new version when queried per IAM and alias/version stage policies.
3. If **CSI auto-rotation** is installed/enabled and supported by the provider, the driver refreshes volume contents inside Pods on its polling/version behavior.
4. Application must **re-read the file**, reopen file descriptors, or reload properly; apps loading tokens once at startup keep using old tokens.
5. External system must **accept the new credential**; verify live requests/health before revoking the old credential.
6. When safe, revoke the old version and verify audit logs, failure rates, and rollback readiness.

**Version note:** Secrets Store CSI Driver auto-rotation depends on installation flags and versions (such as Helm values and rotation poll interval); never assume it is enabled by default. Check your platform team's chart/driver/provider config. With `subPath` mounts of a CSI key or copied files, **do not assume** files/apps update automatically; mount the directory per driver guidance and test live.

### 7.2 Update Chain with ESO

1. New secret version lands in the external store.
2. ESO fetches the new version on its reconcile/refresh loop and writes the target Kubernetes Secret.
3. Kubelet propagates new data into **standard Secret volume mounts** after a delay, while **leaving env unchanged** on running containers.
4. Application **reloads files**, **handles a reload signal**, or rolls out new Pods to pick up the secret.
5. Verify real requests authenticate cleanly and the external target accepts them.
6. Revoke the old credential per plan with an **overlap window** when needed; monitor errors and audits.

```mermaid
flowchart LR
    O["Secret manager: new version"] --> C["ESO refresh"]
    C --> K["Kubernetes Secret updated"]
    K --> M["Secret volume updates after delay"]
    K --> E["Running container env stays unchanged"]
    M --> R["App needs hot reload"]
    E --> P["Replace Pods / roll out for new env"]
    R --> OK["Verify credential works"]
    P --> OK
```

With either CSI or ESO, **controller-level rotation success** does not prove the app is using the new credential. Database passwords also involve **open connection lifecycles** and server-side auth rules; sometimes pools must be recreated or dual credentials kept valid during cutover.

### 7.3 Milestones Worth Monitoring

| Milestone | Safe Evidence to Record |
|---|---|
| External secret rotated | Version ID/timestamp/metadata from vault; never store values. |
| Provider/controller refreshed | Condition, reconcile timestamp, status, or metrics (zero secret bytes). |
| Kubernetes Secret (if used) updated | Metadata, ESO status; never print `.data`. |
| CSI file / Secret volume updated | Non-disclosing version/hash signal from app or approved inspection tool. |
| Application adopted change | Config version metric, reload success, readiness, and real requests. |
| Old credential revoked | Provider audit logs, verified auth with new credential, overlap closure time. |

**Never send secret values to logs to "prove the new version."** Use vault-issued version IDs, policy-approved safe fingerprints, or boolean metrics like `credential_loaded=true`. Avoid logging full paths/metadata if doing so reveals unnecessary internal structure.

## 8. Pod Lifecycles, Out-of-Cluster Failures, and Availability

### 8.1 If the External Store Briefly Loses Connectivity

- **New CSI mounts** may fail because nodes/providers cannot fetch secrets; Pods stay in `ContainerCreating` with `FailedMount`.
- **Running CSI Pods** may keep using already-mounted files depending on node/volume lifecycles and refresh logic; never treat that as guaranteed HA or proof the credential stays valid after revocation.
- **ESO** fails to refresh target Secrets; existing Kubernetes Secrets keep serving workloads yet become **stale**, delaying rotations.
- **Applications** may still fail immediately if tokens expire even while Pods report Ready unless probes cover needed dependencies.

SLO designs must weigh startup secret fetches, data freshness, token lifetimes, provider availability, and outage behavior together.

### 8.2 If a Credential Is Revoked

Revoking a token in an external vault **does not erase already-distributed copies** in files, env, process heaps, logs, snapshots, or caches. However, the target service starts rejecting requests. Incident response for secret exposure must include: revoking/rotating **at the auth system**, inventorying Pods/controllers holding the key, hunting leaked logs/artifacts, auditing anomalous access, checking Kubernetes Secret copies, and testing workloads with the new credential.

### 8.3 Deletion Pitfalls

- Deleting a `SecretProviderClass` while dependent Pods exist can break new Pods or remounts.
- Deleting an `ExternalSecret` may change target Secret lifecycles depending on `creationPolicy`/controller settings—do not assume it only removes controller config.
- Deleting a `SecretStore`/`ClusterSecretStore` can impact many `ExternalSecret`s at once.
- Deleting a synced Kubernetes Secret can block restarting Pods from starting, even while running Pods hold old env values.
- Deleting IAM roles/permissions or external secret versions can trigger mass read/mount/refresh failures.

**Never use deleting resources or force-editing finalizers as a first debugging step.** Inspect ownership, references, impacted workloads/namespaces, and restore paths before acting.

## 9. Hands-On Verification Without Exposing Secrets

> Integration labs depend on platform-installed components rather than an empty Kubernetes cluster. Use only **dummy keys** and the authorized **`secrets-lab` namespace**. `apply`, `create`, and `delete` commands mutate the cluster. The commands below **do not print secret values** when used as shown.

### Step 1 — Check Context, Namespace, and CRDs (Read-Only)

```bash
kubectl config current-context
kubectl get namespace secrets-lab
kubectl api-resources --api-group=secrets-store.csi.x-k8s.io
kubectl api-resources --api-group=external-secrets.io
kubectl get csidrivers
```

Expected results based on platform-supported model:

- CSI: `secretproviderclasses` CRD exists, CSI driver `secrets-store.csi.k8s.io` is registered, and the matching **provider** runs on nodes.
- ESO: `externalsecrets`, `secretstores`, and possibly `clustersecretstores` CRDs exist, with the ESO controller healthy.
- If CRDs exist yet controllers/providers are not running, the API accepts manifests while **nothing reconciles them**. Ask the platform team to inspect installed Deployments/DaemonSets and health.

Inspect installed schemas before copying examples:

```bash
kubectl explain secretproviderclass.spec --api-version=secrets-store.csi.x-k8s.io/v1
kubectl explain externalsecret.spec --api-version=external-secrets.io/v1
kubectl explain secretstore.spec --api-version=external-secrets.io/v1
```

If CRD/API versions differ, `kubectl explain` may report resource/version not found; **never apply incompatible YAML**. Check served versions via `kubectl api-resources`/CRDs and docs for your installed ESO/CSI release.

### Step 2 — Verify Permissions Without Reading Contents

```bash
kubectl auth can-i create secretproviderclasses.secrets-store.csi.x-k8s.io -n secrets-lab
kubectl auth can-i create externalsecrets.external-secrets.io -n secrets-lab
kubectl auth can-i create pods -n secrets-lab
kubectl auth can-i get secrets -n secrets-lab
```

`get secrets` can reveal **secret bytes**, so grant it only to those who truly need it. Learners **do not need** it to explore direct CSI mounts. `kubectl auth can-i ... --as=...` can simulate other identities in some contexts, though impersonation requires dedicated permission; never assume it is granted.

### Step 3 — Dry-Run Manifests Before Writing

For **CSI** once a valid provider/identity exists, prepare `secret-provider.yaml` and `pod-csi-demo.yaml` from Section 4. For **ESO**, prepare `external-secret-demo.yaml` from Section 5. You do not need to deploy both models simultaneously.

```bash
# Does not persist objects to the cluster:
kubectl apply --dry-run=server -f secret-provider.yaml
kubectl apply --dry-run=server -f pod-csi-demo.yaml

# Or validate the ESO model:
kubectl apply --dry-run=server -f external-secret-demo.yaml
```

Server-side dry-run requires the namespace to exist, RBAC permissions, and compatible admission webhooks; it can reject manifests even when YAML syntax is valid. A passing dry-run **does not verify** that IAM tokens, networking, or the external provider will actually return values.

### Step 4 — Apply Only in an Authorized Lab

Once the platform team confirms the lab secret, provider, IAM/OIDC, and namespace:

```bash
# CSI model: create the class first, then create the Pod using the volume.
kubectl apply -f secret-provider.yaml
kubectl apply -f pod-csi-demo.yaml

# Read status only, never print secret values:
kubectl get secretproviderclass -n secrets-lab
kubectl describe pod csi-demo -n secrets-lab
kubectl get pod csi-demo -n secrets-lab -o wide
kubectl logs pod/csi-demo -n secrets-lab
```

The sample Pod prints only `External credential file mounted` when the file exists and is non-empty; it **never prints the contents**. Never use this example to probe real production providers.

If choosing **ESO** instead of CSI:

```bash
# ESO model: only once the store's ServiceAccount/auth is configured.
kubectl apply -f external-secret-demo.yaml

# Inspect controller state and target metadata:
kubectl get secretstore -n secrets-lab
kubectl get externalsecret -n secrets-lab
kubectl describe externalsecret demo-token -n secrets-lab
kubectl get secret demo-api-token -n secrets-lab
```

`kubectl get secret demo-api-token` by default prints only name, type, key count, and age, **without printing bytes**. **Never add `-o yaml` or `-o json`** for Secrets without explicit need and authorization, because both include base64 `data`. `kubectl describe externalsecret` or Events can occasionally expose external key names/paths or sensitive metadata; treat outputs as internal data.

### Step 5 — Verify Rotation Flow in a Simulated Environment

1. Record the lab secret's **version ID** in the external store without copying values into Git.
2. Ask the platform team to issue a new lab version or run an authorized test update.
3. For CSI, verify rotation is enabled and supported by the provider, and inspect Pod mounts/status/metrics per platform guidance.
4. For ESO, monitor `ExternalSecret.status.conditions` and refresh timestamps; the target Kubernetes Secret updates even before Pods restart.
5. Verify **whether the app actually loaded the new credential** using non-disclosing version/health signals, never printing values.
6. Revoke the old credential only after verifying traffic uses the new version, with a rollback plan ready.

**Never rotate production credentials just as a learning exercise.** Without a full integration lab, stop after inspecting CRDs/YAML, analyzing workflows, and reviewing checklists—never spin up manual temporary cloud access keys just to bypass platform controls.

## 10. Diagnostic Runbooks by Model

### 10.1 CSI: Pod Fails to Mount or File Missing

```bash
kubectl config current-context
kubectl get pod csi-demo -n secrets-lab -o wide
kubectl describe pod csi-demo -n secrets-lab
kubectl get secretproviderclass demo-external -n secrets-lab -o yaml
kubectl get events -n secrets-lab --sort-by=.metadata.creationTimestamp
```

Checklist:

1. **Driver/provider healthy?** Existing CRDs aren't enough; node CSI plugins and providers must be running cleanly.
2. **Right `SecretProviderClass`?** Does `volumeAttributes.secretProviderClass` match the name and namespace?
3. **Valid provider parameters?** Do `provider: aws` and the `objects` string match your installed provider version?
4. **Valid identity?** Is the ServiceAccount properly federated/associated with the role? Check OIDC trust/audience, IAM key read policies, and KMS decrypt rights if encrypted.
5. **Networking/TLS?** Can the node/plugin reach the vault endpoint and DNS? Never open overly broad outbound access casually.
6. **Object exists?** Are name/ARN/version/alias/key exact? Does the secret manager allow reading that version?
7. **File/app permissions?** Can a non-root container read the file given UID/GID/mode? Is the app reading the exact path?
8. **Rotation?** Enabled in driver/Helm flags and supported by provider? Does the app reload after the file updates?

Never dump CSI driver/provider logs to public channels without scrubbing, as they may expose configs, key paths, or sensitive diagnostics; **never enable logging of secret bytes**.

### 10.2 ESO: `ExternalSecret` Not Ready or Target Secret Stale

```bash
kubectl get secretstore,externalsecret -n secrets-lab
kubectl describe secretstore demo-store -n secrets-lab
kubectl describe externalsecret demo-token -n secrets-lab
kubectl get externalsecret demo-token -n secrets-lab -o yaml
kubectl get secret demo-api-token -n secrets-lab
```

Check:

1. ESO CRDs/versions and controller running? Does `external-secrets.io/v1` match installed schemas?
2. Do `spec.secretStoreRef` and `kind` point to the right store in the same namespace (or an allowed `ClusterSecretStore`)?
3. Can the store authenticate? Check ServiceAccount/IAM role/trust, read permissions for keys/versions, and KMS decrypt.
4. Are `remoteRef.key`, `property`, and decoding/version stage formatted per provider? Does the remote object exist?
5. Was the target Secret blocked by policies, RBAC, or admission when ESO tried creating/updating it?
6. Are `refreshInterval`/`refreshPolicy` delaying the next refresh cycle?
7. Is another actor, GitOps tool, or operator editing the target Secret concurrently, causing drift or ownership conflicts?
8. Does the app consume the Secret via **env** or **volume**? With env or `subPath`, new API data **does not update running process values**.

Warning: `kubectl get externalsecret -o yaml` typically includes **references** and metadata rather than secret bytes, yet can reveal external secret naming structures, policies, and internal statuses; query/log only within authorized scopes.

### 10.3 Consolidated Symptom Table

| Symptom | Possible Cause | Appropriate Action |
|---|---|---|
| `no matches for kind SecretProviderClass` | Missing CSI CRD or wrong API version. | Have platform check CSI/CRD installation; never hack app Secrets to bypass. |
| `driver name secrets-store.csi.k8s.io not found` | CSI driver not registered on nodes. | Check `CSIDriver`, CSI node plugin, and platform DaemonSet rollout. |
| Pod `ContainerCreating`, Event `FailedMount` | Provider error, IAM failure, nonexistent key, DNS/TLS, wrong class. | Read filtered Events, verify identity/provider and backend object. |
| Pod running, app reports `permission denied` reading file | Incompatible file mode/UID/GID or `securityContext`. | Check ownership/mode and access groups; avoid defaulting to `privileged`/root. |
| CSI mount has file, yet Kubernetes Secret missing | Using **direct mount** without sync; or sync disabled/unmounted/lacks RBAC. | Decide if target Secret is needed; check `secretObjects` and sync lifecycle. |
| CSI file retains old secret after provider rotation | Rotation disabled/unsupported, poll hasn't run, app caches or uses `subPath`. | Check driver/provider flags, mount paths, and app reload logic. |
| `no matches for kind ExternalSecret` | Missing ESO CRD or unsupported `apiVersion`. | Verify controller/CRD/version. |
| `ExternalSecret Ready=False` | Store auth, remote key, Secret write RBAC, or schema mapping error. | Inspect `describe externalsecret/secretstore`, conditions, and Events. |
| ESO updated target, yet app keeps old password | Env injected at startup, `subPath`, or app didn't reload. | Run controlled Pod rollout or hot reload; check credential overlap. |
| ESO target Secret vanished after deleting `ExternalSecret` | Controller ownership/cleanup policy triggered. | Check `creationPolicy`/lifecycle; restore from source per runbook. |
| Mass Pod restarts on rotation | A reloader controller or CI pipeline auto-rolled out without capacity/readiness guards. | Identify automation, throttle rollout pace, enforce safe rollout rules. |
| Image rolled back yet new token stays active | Secret objects/volumes/external stores hold independent state. | Reconcile config/secret versions; never treat `rollout undo` as vault restore. |
| External secret expired despite healthy ESO/CSI | Refresh didn't reach app, or token was revoked server-side. | Verify end-to-end credential lifecycle, auth logs, and metrics. |

## 11. Designing Secure Production Operations

### 11.1 Identity and Least Privilege

- Each workload, namespace, and environment uses its own identity or tightly scoped role.
- Secret manager permissions must restrict access to **exact resource paths and versions/stages**, avoiding wildcards unless strictly necessary.
- Roles trusting ServiceAccounts must validate exact cluster, namespace, service account name, and OIDC issuer/audience or federation bindings.
- Because the ESO controller holds permissions to create/update Secrets, anyone permitted to edit `ExternalSecret`/`SecretStore` must be audited—they could pull unauthorized vault secrets into a target Secret they can read.
- Block teams from arbitrarily selecting higher-privilege roles using admission, policies, IAM constraints, and platform reviews.

### 11.2 Protecting Data Copies

Whenever secrets land in Kubernetes Secrets:

- Enable and verify **encryption at rest** for Secrets/etcd per cluster capabilities; protect KMS keys and backups.
- Restrict `get/list/watch secrets` with RBAC; broad Pod permissions also expose data via volumes/env.
- Govern backups/restores, purge copies per retention, and enforce incident response procedures.
- Never embed raw Secrets in Git manifests, Helm values, pipeline env logs, or `kubectl get -o yaml` outputs.
- Govern `SecretStore`/`ExternalSecret`/`SecretProviderClass` objects via policies and reviews, because they define **which data gets retrieved**.

Direct CSI mounting avoids one copy in the Kubernetes API, yet still requires protecting **node agents, volume files, service accounts, plugin privileges**, and applications. Never claim CSI is "100% un-leakable" or ESO is "insecure"; the two models establish different trust boundaries.

### 11.3 Observing Without Exposing Data

Track: refresh success/failure counts, secret version age, mount duration, auth failure rates, unready Pods, upstream latency, and expiry horizons. Logs should include error codes, components, namespaces, safe resource names, and version IDs where permitted—**never** secret bytes, `Authorization` headers, passwords in URLs, or command lines.

To test credentials, use test apps/commands outputting **boolean results** (e.g., auth succeeded/failed against a lab endpoint) instead of printing tokens. Restrict `exec` and log-read access on sensitive Pods.

### 11.4 Availability and Recoverable Changes

- Never cut off or revoke old versions **before** apps adopt the new version and healthy traffic is observed.
- For DB passwords, design dual credentials or version-overlap windows when the backend supports them; never flip a single password and assume every connection refreshes automatically.
- Ensure registries/providers and egress have SLOs, circuit breakers, or safe caching aligned with data security.
- Evaluate rollout strategies, `maxSurge`/`maxUnavailable`, readiness, graceful shutdown, and autoscaling when rotations recreate many Pods.
- Maintain runbooks for external vault/ESO/CSI outages; define RTO/RPO and token lifetime budgets.

### 11.5 Cross-Team Coordination Responsibilities

| Team | Example Responsibilities |
|---|---|
| Security / IAM | Key/role governance, trust policies, rotation rules, auditing, revoking leaked credentials. |
| Platform / Kubernetes | Install/upgrade CSI/ESO/CRDs, node/plugin security, RBAC/admission, networking/TLS, metrics/alerts. |
| Application | Read secrets from right paths/Secrets, reload/rollout support, idempotent reconnects, health checks, zero token logging. |
| SRE / On-Call | Monitor expiry/reconcile/mounts, handle incidents, execute rollback/rotation runbooks, verify dependencies. |
| CI/CD / GitOps | Manage declarative **references and policies** without storing raw secrets in source control. |

## 12. Hands-On Exercise and Self-Check Questions

**Scenario:** The Commerce team runs APIs on Kubernetes. Payment tokens reside in an external secret store. Different apps consume the token in two ways: one modern service reads files and supports reload; one legacy service supports only `secretKeyRef`. Token rotations must avoid downtime, and dev environments must never read prod tokens.

### 12.1 Design Exercise

1. Choose the integration model for the file-reading service and the legacy app. Compare **direct CSI mounting** with **ESO creating Kubernetes Secrets**, and note when CSI `syncSecret` might serve as an alternative.
2. Trace the path from `workload ServiceAccount` to the external store and into the app. Identify which identities need key-read access and which controllers/nodes need API rights.
3. Propose separation of IAM roles, namespaces, `SecretStore`/`SecretProviderClass`, and RBAC between `commerce-dev` and `commerce-prod`.
4. For CSI, explain the roles of `SecretProviderClass.spec.provider`, `parameters.objects`, `volumeAttributes.secretProviderClass`, and `volumeMounts`.
5. For ESO, explain the roles of `SecretStore`, `ExternalSecret.spec.data[].remoteRef.key`, `target.name`, and Kubernetes Secret `data`.
6. The token rotated in the external store yet the `secretKeyRef` app still uses the old value: identify the layer to act on, safe inspection commands, and rollout steps.
7. If a running CSI Pod's file does not change after rotation, which components must be checked before modifying app code?
8. If ESO stops reconciling for 30 minutes, can existing apps keep running? When would credentials stop working?
9. Design a rotation sequence with **overlap**, verification of live requests, old token revocation, and rollback handling.
10. Explain why running `kubectl get secret -o yaml` and pasting it into a ticket is forbidden as proof of sync success.

### 12.2 Review Questions

1. Why is base64 in Kubernetes Secrets not cryptographic encryption?
2. Does direct CSI mounting always create a Kubernetes Secret?
3. What conditions are required for a Pod to mount a `SecretProviderClass` using the AWS provider?
4. Why does permission to read a Kubernetes Secret not automatically grant external secret access via CSI?
5. Can an ESO `ExternalSecret` create a Kubernetes Secret when zero consumer Pods exist?
6. Why does a running container's env still hold the old token after ESO refreshes successfully?
7. How does `refreshInterval` differ from `rollout restart`?
8. When enabling CSI `secretObjects`, what changes in the data security model?
9. Why does `subPath` require careful scrutiny for rotated credentials?
10. If a `SecretProviderClass` sits in the wrong namespace, what failure does the Pod hit?
11. Why must Kubernetes CRD `external-secrets.io/v1` be checked against the cluster's installed version?
12. Besides recreating Pods, what must happen when an external token leaks?
13. Why does a `ClusterSecretStore` need tighter namespace/identity guardrails than a dedicated `SecretStore`?
14. Which signals distinguish whether an **application** has actually started using a new credential?
15. Why shouldn't CSI Secret sync and ESO both manage the same target Secret without an explicit ownership design?

**Answer hints:** (1) Base64 is decodable encoding, not encryption. (2) No, CSI can mount files only. (3) Driver/provider installed, class in same namespace, valid identity/IAM, key, and networking. (4) External backend permissions are separate IAM/ACLs. (5) Yes, ESO reconciles target Secrets independently of Pods. (6) Env is injected at container startup. (7) Refresh updates target/volume per layer; rollout replaces Pods so apps read new env/config. (8) Adds a copy in API/etcd and expands RBAC/backup threat surface. (9) `subPath` bind mounts do not live-update. (10) Pod mount failure / `FailedMount`. (11) CRD versions/schemas depend on installed release; mismatched manifests get rejected. (12) Revoke/rotate at the auth source; inspect logs/caches/copies and audits. (13) Cross-namespace reach enlarges blast radius. (14) Vault version, reconcile status, volume/Secret update, app reload, live requests. (15) Competing updates, deletion lifecycle conflicts, and overwrite risks.

## References

- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret objects, RBAC, lifecycles, and security limits.
- [Kubernetes: Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — reducing exposure, encryption, permissions.
- [Kubernetes: Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — consuming Secrets in Pods.
- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — `SecretProviderClass`, mounts, providers, and version-specific sync/rotation features.
- [External Secrets Operator](https://external-secrets.io/latest/) — `SecretStore`, `ExternalSecret`, provider auth, refresh policies.
- [Kubernetes: Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — CSI volumes, projected volumes, and `subPath`.

## Conclusion

Integrating external secret stores is not just "reading a string from Vault/cloud." Choose the right **consumption path** and **security boundary**: **Secrets Store CSI Driver** fits apps taking direct files that want to avoid Kubernetes Secret copies; **External Secrets Operator** fits workloads needing standard Kubernetes Secrets, while CSI `syncSecret` serves as a conditional extension. For both approaches, enforce least-privilege identities, external key read scopes, healthy controllers/providers, refresh latency awareness, app reload behavior, fallback availability, and rotation checks **without printing secret bytes**. Only once the new credential is **successfully used by the application**, accepted by the external system, and the old version properly revoked is a secret rotation safely complete.
