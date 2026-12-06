# Choosing External Secrets, Sealed Secrets, or Controlled Decryption

In GitOps, Git stores the desired state of the application, but it does not necessarily have to contain secret values. A reference to a secret manager, a `SealedSecret` encrypted for the target cluster, and a SOPS file decrypted during rendering can all produce a Kubernetes Secret, yet they place decryption permissions in different locations.

This lesson helps you choose a secret management approach for applications delivered by Argo CD. We evaluate where plaintext resides, which identity fetches/decrypts it, how updates reach workloads, and recoverability. Examples use harmless lab data; production values must go through the system's issuance/rotation and access-control mechanisms.

## 1. Start from the security boundary

Kubernetes Secrets use the `data` field with base64 encoding to represent bytes; base64 is not a security encryption mechanism. Putting a Secret YAML with a base64 password into Git still places a directly recoverable form of the password into repository history. `stringData` is plaintext right in the YAML. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

For each secret, answer five questions:

1. Where is the authoritative source of the value: secret manager, ciphertext in Git, or a credential-issuing system?
2. Who is allowed to change the value, and who is allowed to change the reference/policy that fetches it?
3. Which processes, clusters, caches, logs, and backups does plaintext appear in?
4. When the source changes, which controller updates the Kubernetes Secret, and how does the application receive the new value?
5. When a cluster/key/identity/provider is lost or a credential is exposed, who can recover and revoke it?

"No plaintext in Git" is a necessary property of many designs, not sufficient to conclude the secret is protected. Someone permitted to create workloads in a namespace can make a Pod use a secret they cannot read directly via the API if other permissions/policies allow it. Exec, debug, image modification, and Pod editing permissions must also be included in the assessment.

## 2. Three ways to place where secrets are decrypted/fetched

```mermaid
flowchart TB
    G[Git: reviewed configuration] --> E[ExternalSecret referencing external source]
    G --> S[SealedSecret containing ciphertext]
    G --> C[Encrypted file for decryption pipeline]
    E --> O[ESO in target cluster]
    M[Secret manager and scoped identity] --> O
    S --> B[Sealed Secrets controller in target cluster]
    C --> P[CMP or pipeline granted decryption permission]
    P --> A[Secret manifest passes through Argo CD]
    O --> K[Kubernetes Secret]
    B --> K
    A --> K
    K --> W[Workload consumes per reload contract]
```

Argo CD currently recommends managing secrets at the target cluster. If plaintext is injected during manifest generation, plaintext also enters Argo CD's manifest flow/cache; documentation highlights Redis and `repo-server` as points to protect. See [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

This guides architectural selection: if you need Argo CD not to hold decryption keys and not to render secret values, evaluate External Secrets or Sealed Secrets first. An organization that already operates a well-run decryption pipeline can still choose that path after clearly defining trust boundaries and controls.

## 3. Selection matrix

| Criterion | External Secrets Operator | Sealed Secrets | Controlled decryption, e.g., SOPS via CMP |
| --- | --- | --- | --- |
| What does Git contain? | References, key mappings, and policies | Ciphertext and `SealedSecret` metadata | Encrypted files plus metadata/recipient policy |
| Primary value source | Secret manager/provider | Ciphertext sealed by user/process | Ciphertext; decryptability depends on key/KMS/identity |
| Component fetching/decrypting | ESO in target cluster | Sealed Secrets controller | Decryption process in pipeline/CMP |
| Does Argo CD need keys/credentials to read values? | Not needed solely to sync references | Does not need private sealing key | Integrated render process must be able to decrypt |
| Rotation from external source | Well suited when provider/policy supports it | Usually requires creating new ciphertext and updating Git | Requires updating encrypted data and passing through pipeline; depends on integration |
| Cluster binding | Via identity, store, and policy at destination | Via corresponding private key and encryption scope | Via recipient/KMS/identity granted to decryption site |
| New dependencies | Provider, identity, ESO, and connectivity | Controller, private keys, and sealing workflow | Tool/plugin, key/KMS, render runtime, and plaintext flow |
| Primary recovery challenge | Provider data/versions and identity/policy | Key matching ciphertext or credential re-issuance | Key/KMS permissions, ciphertext, and plugin/runtime |

Situational choices:

- Already have a secret manager, need centralized auditing, and want rotation independent of app commits: start with External Secrets.
- Want declarative ciphertext in Git, have a moderate number of secrets, and have a sealing key management/recovery process: consider Sealed Secrets.
- Standardized on SOPS/KMS or encrypted secret formats needing render-time integration: evaluate a decryption pipeline after accepting and bounding where plaintext flows.
- Do not want to create Kubernetes Secrets: evaluate other mechanisms such as direct workload identity access or an appropriate CSI driver; the three examples in this lesson do not satisfy that requirement by themselves.

You do not need one tool for every credential type. You can use ESO for application credentials and Sealed Secrets for some bootstrap secrets, but each target Secret/field must have a clear owner. Do not let two controllers reconcile the same target just because both "manage secrets."

## 4. External Secrets: Git declares references, provider holds values

### 4.1. Resource and permission model

ESO uses `ExternalSecret` to describe the data to fetch and how to create the Secret. `SecretStore` describes connection/authentication within a namespace; `ClusterSecretStore` is cluster-scoped and needs appropriate usage policies. Overview at [ESO resource model](https://external-secrets.io/latest/introduction/overview/).

A reference without a password is still a permission decision: if a Git editor changes `remoteRef.key` from a lab credential to another sensitive credential that the store's identity can read, they can cause that value to appear at the target. Therefore, both provider identity and permissions to edit `ExternalSecret`/Store/workload must be restricted.

Layers that must align:

| Layer | Example requirement |
| --- | --- |
| Git review | Only authorized teams can change remote key/property/version or target |
| Kubernetes RBAC/admission | Who creates/modifies `ExternalSecret`, selects stores, and creates consuming workloads |
| Store | Correct provider/endpoint and trust; tenants cannot arbitrarily change identity |
| Provider policy | Identity reads only secrets/versions in the required scope |
| Controller | Namespace scope and Kubernetes permissions are controlled |
| Runtime | Pod/application receives only needed keys and does not log values |

Using a namespaced `SecretStore` does not automatically restrict a cloud identity to reading only secrets with the same namespace name. Those are two different permission domains. With `ClusterSecretStore`, namespace conditions and permissions to modify namespace labels must also be governed. See [ESO Security Best Practices](https://external-secrets.io/latest/guides/security-best-practices/).

### 4.2. Current ExternalSecret example

The example below uses the `external-secrets.io/v1` API per current documentation. Check the installed controller/CRD; do not just edit `apiVersion` on an old manifest to bypass schema differences.

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: app-runtime
  namespace: secret-choice-lab
spec:
  refreshPolicy: Periodic
  refreshInterval: 5m
  secretStoreRef:
    name: lab-secret-store
    kind: SecretStore
  target:
    name: app-runtime
    creationPolicy: Owner
    deletionPolicy: Retain
    template:
      type: Opaque
  data:
    - secretKey: token
      remoteRef:
        key: learning/argo-cd/secret-choice-lab
        property: token
```

Prerequisites for the example: the platform has created `lab-secret-store` in the right namespace, the provider has an object at that key with property `token`, and the store's identity can read that exact scope. Key/property names illustrate the contract, not a provider config usable on every system. Auth/endpoint/identity types must match the specific provider; see [SecretStore API](https://external-secrets.io/latest/api/secretstore/).

`data` maps one exact key, making what is fetched explicit. If using `dataFrom`, wildcards, or templates, review the entire dataset that will land in the target to avoid importing unnecessary credentials.

`Periodic` lets the controller check on an interval; `OnChange` and `CreatedOnce` behave differently. Cross-check [ExternalSecret refresh policies](https://external-secrets.io/latest/api/externalsecret/#update-behavior-with-3-different-refresh-policies) against your actual version. Do not treat `refreshInterval` as an end-to-end SLA from provider to application process.

### 4.3. Lifecycle is more than a single Retain button

In the example, `creationPolicy: Owner` attaches ownership from the `ExternalSecret` to the target Secret. `deletionPolicy: Retain` addresses the case where data is deleted at the provider; it is not an order to keep the Secret regardless of who deletes the `ExternalSecret` or namespace.

If Argo CD prunes an `ExternalSecret` that has an `ownerReference` to the Secret, Kubernetes garbage collection can delete the dependent Secret. To keep the target when removing an `ExternalSecret`, design a different creation/ownership policy and a cleanup plan for remaining data. Do not change policies just to "clear an error" while ignoring who will manage the target afterward.

Avoid two other misconceptions:

- `Orphan` does not mean stopping data updates: the controller can still write according to the refresh policy.
- `CreatedOnce` does not guarantee a generated value will survive every deletion/recreation of the `ExternalSecret`. A new object has a new reconcile state; be especially cautious with generators creating bootstrap passwords.

Interactions vary by API/version; see [ESO ownership and deletion policy](https://external-secrets.io/latest/guides/ownership-deletion-policy/). Before adopting an existing Secret, inspect `ownerReferences` and current writers; do not let a controller take over blindly.

### 4.4. Argo CD sync and ESO sync are two different loops

Argo CD can report `Synced` because the `ExternalSecret` in the cluster matches Git, while ESO fails to fetch the credential or the target Secret does not exist yet. Conversely, the provider can change a value and ESO updates the target even though the Git SHA has not changed.

An Application's sync window or manual sync does not automatically stop ESO's `Periodic` refresh. If the release process requires each credential version to be approved, design version pinning/provider policies or an appropriate promotion mechanism rather than relying solely on Argo CD sync policies. Version syntax and the meaning of "current" vary by provider.

## 5. Sealed Secrets: encrypting for the target controller

### 5.1. Public certificate is not the private key

The ciphertext creator uses the public certificate; the controller holds the private key to create the Kubernetes Secret. The public certificate can be distributed to sealers, but it must be verified as belonging to the intended controller/cluster. Encrypting with the wrong certificate can prevent the app from starting or send data to a party holding an unintended private key.

Ciphertext in Git does not need Argo CD to decrypt it in this model. Argo CD applies the `SealedSecret`; the controller at the destination creates the Secret. Official documentation at [Sealed Secrets](https://github.com/bitnami/sealed-secrets).

Scope must be chosen together with the final name/namespace:

| Scope | Constraint when unsealing | When to be cautious |
| --- | --- | --- |
| `strict` (default) | Bound to name and namespace | Renaming/changing namespace via Helm/Kustomize after sealing can make decryption fail |
| `namespace-wide` | Allows renaming within that namespace | Expands ciphertext reusability within the same namespace |
| `cluster-wide` | Not bound to name/namespace like strict | Expands replay scope; still depends on matching private key |

`cluster-wide` does not mean every cluster can automatically decrypt it. It describes the scope of the ciphertext relative to the active controller/key. Use `strict` when there is no clear need to broaden; create separate ciphertext per destination when needed.

### 5.2. Manifest shape for review

```yaml
apiVersion: bitnami.com/v1alpha1
kind: SealedSecret
metadata:
  name: app-runtime
  namespace: secret-choice-lab
spec:
  encryptedData:
    token: CIPHERTEXT_GENERATED_BY_KUBESEAL
  template:
    metadata:
      name: app-runtime
      namespace: secret-choice-lab
    type: Opaque
```

This is only a shape; the placeholder is not valid ciphertext. Generate manifests with a compatible `kubeseal` rather than hand-writing a base64 string. Review `metadata`/`template` and all extra fields; the kind name `SealedSecret` alone does not prove the entire file has no plaintext outside `encryptedData`.

Even without being able to decrypt existing ciphertext, someone holding the public certificate can seal values of their choosing. Encryption protects confidentiality at rest; it does not replace authorization for who may change application credentials. Git review/admission/RBAC must decide who may apply proposals.

### 5.3. Key rotation and password rotation are two tasks

A new sealing key does not automatically change the password/token the service uses. Re-encrypting a `SealedSecret` can also just change the ciphertext/wrapping key while the plaintext stays the same.

Old keys may still be needed to read ciphertext in Git and backups. If a private key is compromised, treat all ciphertext ever encrypted with that key as potentially readable; rotating the key while keeping the old credential does not revoke the exposed login capability. You need a process to issue new credentials, seal with a trusted key, and revoke old values.

Recovery requires the matching private key or the ability to re-issue credentials from the authoritative source. The public certificate plus the ciphertext repository is not enough to recover plaintext. Key backups must reside in a separately controlled store, be updated per the key lifecycle, and undergo recovery drills; do not commit private key backups into the same Git repo.

## 6. Controlled decryption: SOPS and where plaintext appears

### 6.1. SOPS is a tool, not a default Argo CD decryption feature

SOPS supports encrypted files with recipient/key backends such as `age` or KMS. Argo CD does not automatically decrypt every file ending in `.enc.yaml`; a specific integration such as a platform-configured CMP/renderer is required. Do not apply a SOPS file containing `ENC` directly to Kubernetes and expect the cluster to turn it into the original secret.

A file-creation policy can define recipients and encrypt only `data`/`stringData`:

```yaml
creation_rules:
  - path_regex: '^apps/secret-choice/sops/secret[.]enc[.]yaml$'
    encrypted_regex: '^(data|stringData)$'
    age: age1_VERIFIED_PUBLIC_RECIPIENT
```

Replace the recipient with the real value for the designed environment. `.sops.yaml` is an encryption policy and does not contain private identities. `metadata`/`name`/`namespace` and key names may still be visible depending on the encrypted-region config. Protect metadata too if data classification requires it.

Authorized users can use `sops edit` to modify encrypted files via a controlled editor; editor/temporary files remain plaintext points. See [SOPS First steps](https://getsops.io/docs/usage/first-steps/) and [Common operations](https://getsops.io/docs/usage/common-operations/). Do not decrypt in-place inside a tracked Git checkout and leave plaintext files sitting around awaiting `git add`.

### 6.2. Minimal generate contract

If CMP-based decryption is chosen, an example plugin contract for an Application that only generates a Secret from `secret.enc.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: controlled-sops-secret
spec:
  generate:
    command:
      - sops
      - decrypt
      - --input-type
      - yaml
      - --output-type
      - yaml
      - secret.enc.yaml
  preserveFileMode: false
  provideGitCreds: false
```

This is plugin config placed by the platform in a CMP sidecar, not a CRD to `kubectl apply` into a workload namespace. It only illustrates the generate entrypoint; it is not a complete manifest for sidecar installation, KMS identity grants, trust/network policies, or Application config. See [Argo CD Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Generate must return valid manifests on stdout and return an error when decryption fails. Do not add `echo`/debug statements for plaintext; do not turn decryption failures into empty "success" output. If a generator returns empty output and the system interprets it as an empty desired inventory, the risk also involves pruning, not just missing Secrets.

Use entrypoints/tools packaged and pinned in a platform-controlled plugin image. Do not let repositories arbitrarily choose shell commands, download binaries at render time, or inject unchecked arguments into commands with decrypt privileges. Plugin discovery only selects a renderer; it does not create a sandbox between tenants.

### 6.3. Controls do not stop at keeping keys out of Git

Where decryption runs can read ciphertext and use keys/KMS. When the result is a Secret manifest, Argo CD receives the plaintext needed to apply it. Therefore, access to `repo-server`/Redis, dumps/backups, CI artifacts, relevant APIs/UIs, and plugin logs must all be treated as part of the secret data flow.

Design controls can include: separating Argo CD/renderers by trust domain, per-environment/per-key decryption identities, restricting egress and `exec` permissions, not sharing `/tmp` between `repo-server` and sidecars, protecting caches/backups, and outputting only scrubbed diagnostics. They reduce risk exposure; they do not make it as if plaintext never appeared.

Do not cache decrypted files in a shared directory and reuse them across apps. Do not give one org-wide private `age` key to a sidecar receiving Git sources from multiple teams outside the same trust domain. An `AppProject` or plugin name does not automatically restrict the KMS permissions of the running process.

## 7. Choose based on operational requirements, not just YAML convenience

A decision can be recorded concisely as follows:

```text
App/environment: payments / production
Value source: secret manager managed by identity team
Distribution method: ExternalSecret via scoped store
Secret in Git: remote reference and policy only
Provider/store permission owner: platform team
Mapping and workload owner: service team via PR
Rollout on rotation: tested reload mechanism, overlapping credential window
Recovery: restore identity/policy/provider then verify ESO and service
```

This is an example decision, not a requirement to use ESO everywhere. With Sealed Secrets, substitute the value/ciphertext source and describe private key backup/restore. With CMP, add decryption site, key/KMS permissions, and generated plaintext copies.

Situations where an option should be rejected even if a demo works:

| Situation | Missing piece |
| --- | --- |
| `SealedSecret` works, but nobody holds a key backup or credential re-issuance path | No recovery path if cluster/key is lost |
| ESO reads all production secrets through an identity used by a lab tenant | Provider boundary does not match who can edit references |
| CMP decrypts, but repositories can supply arbitrary execution scripts | Source editors can abuse the renderer's decrypt privileges |
| Git has no secrets, yet CI saves decrypted manifests as public artifacts | Plaintext crossed into another trust zone |
| Secret rotates, yet processes still hold the old credential | Missing reload/credential-transition contract |
| Git revert is treated as sufficient to revoke an exposed credential | State at the credential-issuing service was not addressed |

## 8. Lab: pick one backend and confirm the Secret is provisioned at the destination

### 8.1. Scope and prerequisites

The lab runs one of two profiles—ESO or Sealed Secrets—in a new namespace you control. Do not run both profiles writing `app-runtime` simultaneously, and do not switch backends on an active target without an ownership handoff plan.

| Component | Illustrative value |
| --- | --- |
| Config repository | `https://git.example.com/lab/secret-choice.git` |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `lab-control` |
| Workload namespace | `secret-choice-lab` |
| Application/project | `secret-choice-lab` |
| Application namespace | `argocd` |
| Target Secret/key | `app-runtime` / `token` |
| Test data | `LAB_ONLY_NOT_A_REAL_CREDENTIAL_V1` |

The platform has installed the controller/CRD for your chosen profile, has permission to create Secrets in the lab namespace, and provides version info. For ESO, a namespaced `SecretStore`/lab provider per section 4 is required. For Sealed Secrets, a verified public certificate of the lab controller is required. Do not install/upgrade/delete shared components just to test the exercise.

Check that no namespace/resource of the same name belongs to another app. If resources exist, verify ownership first; do not delete them to clean up for the lab. Administrators create the dedicated namespace and prepare the provider/store or certificate:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace secret-choice-lab
```

Expected source tree:

```text
secret-choice/
├── apps/secret-choice/
│   ├── eso/
│   │   └── external-secret.yaml
│   └── sealed/
│       └── sealedsecret.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

The Application reads only one chosen profile. `consumer.yaml` will be added to the right profile after confirming the target Secret is ready. Do not place plaintext input files or backup keys under these source paths.

### 8.2. Preparing the ESO profile

Check the served API and matching schema:

```powershell
kubectl --context gitops-lab get crd externalsecrets.external-secrets.io
kubectl --context gitops-lab explain externalsecrets.spec --api-version=external-secrets.io/v1
kubectl --context gitops-lab -n secret-choice-lab get secretstore lab-secret-store
```

The platform creates synthetic lab data in the provider at key `learning/argo-cd/secret-choice-lab`, property `token`, and verifies the identity reads only the lab scope. Do not use a production secret as permission-testing data.

Save the complete `ExternalSecret` from section 4 into `apps/secret-choice/eso/external-secret.yaml`. Do not create an additional Kubernetes `Secret` manifest with the same target. If the schema lacks `v1`, use the confirmed API version or handle upgrades via the platform process; the exercise does not require modifying shared CRDs.

### 8.3. Preparing the Sealed Secrets profile

Perform this section only if Sealed Secrets was chosen. Use the platform-provided public certificate verified for the right cluster/controller; example path outside the checkout:

```powershell
$certPath = 'C:/lab-public/sealed-secrets-lab.pem'
kubeseal --help
kubectl --context gitops-lab get crd sealedsecrets.bitnami.com
```

Generate a temporary Secret JSON in memory with dummy data. The `kubectl` command below uses client dry-run and creates no Secret in the cluster:

```powershell
$rawSecret = kubectl --context gitops-lab -n secret-choice-lab create secret generic app-runtime --dry-run=client --from-literal=token=LAB_ONLY_NOT_A_REAL_CREDENTIAL_V1 -o json
if ($LASTEXITCODE -ne 0) { throw 'Cannot create the dummy input object' }

$rawSecret | kubeseal --cert $certPath --scope strict --format yaml --sealed-secret-file apps/secret-choice/sealed/sealedsecret.yaml
if ($LASTEXITCODE -ne 0) { throw 'Sealing failed; do not commit or apply incomplete output' }
$rawSecret = $null
```

`--from-literal` here uses only a public dummy string. For real values, do not pass secrets via command line/history; use a platform-provided protected input flow. Setting the variable to `$null` does not guarantee all memory copies are wiped.

Review the generated ciphertext file, final name/namespace/template, and `strict` scope. If Helm/Kustomize will change name/namespace, align the destination before sealing; do not alter metadata afterward to "reuse" `strict` ciphertext.

The CLI has a validate flag to verify the controller can decrypt without printing values; if used, specify the lab kubeconfig/context and controller per your installation. Example with a dedicated kubeconfig containing only the lab target, replacing paths/controller names with real info:

```powershell
Get-Content -LiteralPath apps/secret-choice/sealed/sealedsecret.yaml -Raw | kubeseal --validate --kubeconfig C:/lab-access/gitops-lab-only.kubeconfig --controller-name sealed-secrets-controller --controller-namespace kube-system
if ($LASTEXITCODE -ne 0) { throw 'SealedSecret validation failed' }
```

Do not use an unchecked default kubeconfig and validate against the wrong cluster. Input/output and validate flags are defined in [kubeseal CLI](https://github.com/bitnami/sealed-secrets/blob/main/cmd/kubeseal/main.go). Validation success does not yet prove the Secret was created, the workload can read it, or the credential is valid at the target service.

## 9. Argo CD applies only the chosen profile's resources

### 9.1. Project restricts source, destination, and kinds

Example `control/project.yaml` for the ESO profile:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: secret-choice-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/secret-choice.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: secret-choice-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: external-secrets.io
      kind: ExternalSecret
    - group: apps
      kind: Deployment
```

If Sealed Secrets is chosen, replace the `ExternalSecret` entry with:

```yaml
- group: bitnami.com
  kind: SealedSecret
```

Do not add both just to avoid profile-selection errors. `SecretStore`, controllers, keys, and provider identities belong to separate platform config. This Project does not allow workload sources to create them. The controller creates the target Secret using controller permissions; `AppProject` is not a mechanism restricting every API call of ESO/Sealed Secrets.

### 9.2. Manual sync Application

`control/application.yaml` for the ESO profile:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: secret-choice-lab
  namespace: argocd
spec:
  project: secret-choice-lab
  source:
    repoURL: https://git.example.com/lab/secret-choice.git
    targetRevision: main
    path: apps/secret-choice/eso
  destination:
    server: https://kubernetes.default.svc
    namespace: secret-choice-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Replace Git URLs in both Project and Application. If Sealed Secrets is chosen, set path to `apps/secret-choice/sealed` from the start. The target cluster is the cluster hosting the lab Argo CD. Manual sync helps observe each step; it does not stop backend reconciliation once the CR is created.

Review/commit/push the profile and control sources per lab workflow, then seed the Project/Application:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get secret-choice-lab --refresh --argocd-context lab-control
```

At this step, the profile has only the `ExternalSecret` or `SealedSecret`, with no consumer yet. Verify repo/path/revision/destination and that inventory contains only the expected CR. Do not run commands that dump full manifests when another integration might already have decrypted a Secret into the output.

When the source is right, sync:

```powershell
argocd app sync secret-choice-lab --argocd-context lab-control
argocd app wait secret-choice-lab --sync --timeout 180 --argocd-context lab-control
```

`App Synced` proves the declarative layer was applied; it does not replace checking backend status or verifying the target. If health assessment does not yet understand the CRD, do not force every CR to `Healthy` with a generic rule just to pass a gate.

## 10. Verify the supply chain without printing values

### 10.1. Checking backend and target

For ESO:

```powershell
kubectl --context gitops-lab -n secret-choice-lab wait externalsecret/app-runtime --for=condition=Ready --timeout=180s
kubectl --context gitops-lab -n secret-choice-lab get externalsecret app-runtime -o jsonpath='{.status.conditions}'
kubectl --context gitops-lab -n secret-choice-lab get externalsecret app-runtime -o jsonpath='{.status.refreshTime}'
```

Read conditions/timestamps tied to the config/refresh under test; a stale `Ready` does not prove a new reference was processed. If the API includes `observedGeneration`/version fields, match against the actual schema; do not invent a universal field for all controllers.

For Sealed Secrets:

```powershell
kubectl --context gitops-lab -n secret-choice-lab get sealedsecret app-runtime -o jsonpath='{.status.conditions}'
kubectl --context gitops-lab -n secret-choice-lab get sealedsecret app-runtime -o jsonpath='{.status.observedGeneration}'
```

Cross-check status against generation/name/namespace and look for unseal events/errors in the lab scope if needed. Do not paste unreviewed full controller logs into reports.

With an account already permitted to `get` Secrets, output only needed metadata:

```powershell
kubectl --context gitops-lab -n secret-choice-lab get secret app-runtime -o 'custom-columns=NAME:.metadata.name,TYPE:.type,RESOURCE_VERSION:.metadata.resourceVersion,OWNER_KIND:.metadata.ownerReferences[0].kind'
```

Selecting columns only limits CLI output; it does not turn Kubernetes RBAC `get secret` into "metadata-only read." Do not grant broad Secret read permissions to everyone just to run this observation command; the platform can provide scoped status evidence through another channel.

Do not use `-o yaml`, `-o json`, base64 decode, `printenv`, `cat` on mounted files, or hashes of short passwords as routine evidence. Even a hash can aid guessing low-entropy credentials. Prefer conditions, non-sensitive version IDs, controlled events, and functional results.

### 10.2. Consumer confirms only that the file is provisioned

Prepare an approved lab image, e.g. `registry.example.com/lab/secret-reader:1.0.0`, containing `/bin/sh`, `test`, and `sleep`, runnable as UID/GID 10001 and matching node architecture. Substitute a real image meeting that contract; the lesson does not ask you to pull arbitrary images from the Internet.

Add `consumer.yaml` to the chosen profile:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-consumer
  namespace: secret-choice-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-consumer
  template:
    metadata:
      labels:
        app: secret-consumer
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: consumer
          image: registry.example.com/lab/secret-reader:1.0.0
          command:
            - /bin/sh
            - -c
            - while true; do sleep 30; done
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -r /run/app-secret/token && test -s /run/app-secret/token
            periodSeconds: 5
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: runtime-secret
              mountPath: /run/app-secret
              readOnly: true
      volumes:
        - name: runtime-secret
          secret:
            secretName: app-runtime
            defaultMode: 0440
            items:
              - key: token
                path: token
```

The probe checks only that the file is readable and non-empty, without printing/comparing values. It proves the file delivery path works; it does not prove the token authenticates successfully to an external service. For real apps, you need functional tests reporting only pass/fail and designed not to leak credentials.

Review/commit/push the consumer, then inspect source/diff without exposing secret data. Sync and monitor:

```powershell
argocd app get secret-choice-lab --refresh --argocd-context lab-control
argocd app sync secret-choice-lab --argocd-context lab-control
argocd app wait secret-choice-lab --sync --health --timeout 180 --argocd-context lab-control
kubectl --context gitops-lab -n secret-choice-lab rollout status deployment/secret-consumer --timeout=180s
kubectl --context gitops-lab -n secret-choice-lab get pods -l app=secret-consumer
```

If CR health is not yet assessed properly, check the backend and Deployment separately using the stated evidence; do not take a generic timeout as proof that the secret value is wrong. Do not add a plaintext Secret to Git to "quickly fix" a Pod waiting on a volume.

## 11. Rotation must reach the process and the authentication target

A complete rotation may require: issuing a new credential in the source system, propagating it to the Kubernetes Secret, getting the process to use the new value, verifying functionality, and revoking the old value. For credentials supporting overlap, plan the transition before revocation to avoid downtime.

| Distribution method | When can the target change? | Remaining work in the application |
| --- | --- | --- |
| ESO Periodic | When the controller refreshes new data per policy | Reload/restart/switch connections per contract |
| Sealed Secrets | When new ciphertext is synced and unsealed successfully | Pick up new Secret, verify authentication |
| Render-time decryption | When render fetches right data and Secret sync succeeds | Pick up new Secret; avoid bundling unintended rotation into another release |

Secret volumes usually update with eventual consistency; `subPath` mounts do not automatically receive updates that way. Env vars from `secretKeyRef` do not automatically change inside a running process when the Secret changes. Applications that read a file once and cache it can also keep using the old value. See [Distribute credentials securely](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

Do not treat a changed Secret `resourceVersion` as proof the process is using the new credential. Controller status, file projection, reload, and authentication are separate steps. In the lab, you can change the dummy data to a `V2` suffix to observe the delivery loop; in production, do not print both V1/V2 to compare in logs.

If a rollout is needed on rotation, choose an explicit mechanism: tested application self-reload, a managed reload controller, or a Pod template change via the owning source. Adding a ciphertext hash to an annotation can trigger a rollout, yet does not itself prove plaintext needed changing; resealing the same value still changes ciphertext. With ESO, the provider can change without Git/ciphertext changing, so Git checksums will not automatically detect all rotations.

Do not restart the entire cluster en masse to refresh credentials. Identify exact workloads, readiness/capacity, and connection rules before making runtime-impacting changes.

## 12. Bootstrap, recovery, and secret exposure incidents

### 12.1. Avoiding bootstrap circular dependencies

A new cluster may need Git read credentials for Argo CD to fetch the repo containing the very config that creates those credentials. Likewise, ESO may need a provider identity, Sealed Secrets needs its key before reading old ciphertext, and CMP needs keys/KMS before rendering.

Separate minimal platform seeding through a separate administrative channel: required identities/trust/controllers/keys, then let Git manage permitted resources. Do not put a root credential capable of decrypting the entire system into the same repository and ask the system to decrypt itself to start up.

### 12.2. Recovery must verify both permissions and data

| Chosen approach | Resources/capabilities to restore | What to prove in drills |
| --- | --- | --- |
| ESO | Provider data/versions, auth identity/policy, store/controller/trust/network | Store authenticates, `ExternalSecret` Ready for right source, target created, app works |
| Sealed Secrets | Private key matching ciphertext or credential re-issuance flow | Controller decrypts right namespace/name and target has proper ownership |
| SOPS/CMP | Ciphertext, recipient/key/KMS access, plugin image/config, and trust | Renders using expected identity, no plaintext leaked to out-of-scope logs/artifacts |

Keep key backups encrypted with separate access controls. Rehearse in isolated clusters/namespaces; do not test restoring production keys into a lab cluster where many admins can read Secrets or exec into controllers.

Do not delete old keys simply because a new key was created. Evaluate historical ciphertext and backups that must remain readable. With SOPS, changing recipients/`updatekeys`, rotating data keys, and rotating application credentials are separate operations; see [SOPS Key management](https://getsops.io/docs/usage/key-management/). Removing a recipient in a new commit does not revoke ability to decrypt older ciphertext copies they already retained.

### 12.3. When values or keys are exposed

Prioritize revoking usability of the credential at the issuing system and containing compromised identities/keys. Then issue new values via a trusted flow, confirm workload cutover, and handle copies in caches/logs/artifacts/backups per incident scope.

Deleting a line in a new commit does not erase Git history. Re-encrypting with another key does not stop an old password from working. If a decryption key is exposed, review all related ciphertext/key scope and ensure new credentials are not wrapped for the compromised identity.

Preserve investigation evidence per organizational process and avoid pasting real secrets into tickets/chat to describe the incident. Reports should cite secret ID/version, timestamps, permission scope, and revocation outcomes using appropriate metadata.

## 13. Prune, migration, and runtime read permissions

### 13.1. Before pruning

Argo CD manages CRs, and the backend manages dependent Secrets; deleting one layer can affect the other via `ownerReference`/garbage collection. Deleting a namespace affects every object inside it. A retain/prune annotation in Argo CD does not replace understanding the Secret's `ownerReference`.

Before changing paths/profiles or removing a CR from Git, confirm who still uses the target, desired retention, backend policies, finalizers/`ownerReferences`, and what source will write next. Do not routinely enable cascade/force options just to work around an unready controller.

### 13.2. Switching backends needs a single owner

For instance, migrating from Sealed Secrets to ESO on the same Secret name requires an ownership/cutover plan. Do not apply an `ExternalSecret` and wait for two controllers to negotiate.

A plan typically includes: inventorying Secret consumers, preparing the new source and permission policy, testing with a different target name in lab scope, verifying function, stopping/removing the old write path via a supported mechanism, handing over ownership, and cutting over consumers cleanly. Only then clean up unneeded CRs/ciphertext/keys per retention. Adoption details depend on controller/version; do not delete `ownerReference` just to get past an error without ensuring who owns the data.

### 13.3. Protecting the Secret after creation

Both ESO and Sealed Secrets in the examples create Kubernetes Secrets. Therefore, RBAC, workload/exec/debug controls, etcd/backup protection, and encryption at rest per cluster config remain necessary. Not passing through render does not mean the Argo CD service account or cluster admins can never read live Secrets if they already have those permissions.

Mount only needed keys into the containers that need them, avoid sharing with unrelated sidecars, and do not pass credentials via args/logs. Kubernetes recommendations at [Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) apply after distribution, regardless of which tool created the ciphertext.

## 14. Layer-by-layer troubleshooting

| Symptom | Layer to inspect first | Remediation by root cause |
| --- | --- | --- |
| Argo CD Synced but no Secret yet | Backend CR status/controller/provider | Check target reconciliation; do not equate Synced with value fetched |
| ESO Forbidden or cannot read key | Provider identity/policy/store reference | Fix exact lab permission/key; do not open access to all secrets |
| Store Ready yet ExternalSecret errors | Specific key/property/version/mapping and data permissions | Store connectivity does not prove every reference is valid |
| SealedSecret fails to unseal after namespace change | Strict scope/metadata or wrong certificate | Re-seal for final destination with the right certificate |
| Old ciphertext unusable after cluster loss | Recovery private key mismatch | Restore right key via runbook or re-issue credential |
| CMP generate error | Tool/version/key/trust/format and exit code | Keep error explicit; do not swallow into empty inventory |
| Secret updated yet app fails auth | Process cache, env, connections, service-side credential | Verify reload and credential cutover loop without printing values |
| Value changed though Git SHA unchanged | ESO refresh/mutable provider version or external source | Inspect reconcile cycles and version policy |
| Target flaps back and forth | Two controllers/writers or unaligned ownership | Pick one owner and execute a verified cutover |
| Deleting CR unexpectedly deletes Secret | OwnerReference/GC and deletion semantics | Use designed retention/cutover; do not infer solely from the word Retain |
| Secret exposed in artifact/diff/log | Post-decryption/observation plaintext flow | Revoke credential and handle copies, not just Git edits |

Start from the last step with proven success: apply CR, fetch/decrypt, create target, project file/env, reload, then authentication. Do not use a failure at a later layer to automatically widen permissions at an earlier layer.

## 15. Completion criteria and lab cleanup

You achieve the objective when you can select an approach for concrete requirements, point out where plaintext/keys/identities exist, and explain the privileges of anyone editing references/ciphertext/workloads. You must have answers for process-level rotation, provider/key outages, recovery, and prune impact.

For the lab, minimum evidence is the Application using the intended profile/revision/namespace, the backend processing the current configuration, the target having the expected type/name/owner, and the consumer reading a non-empty file without outputting contents. For real services, add authentication and rotation checks; the lab's file probe does not prove those steps.

When cleaning up, stop the consumer via its owning source and confirm nothing still uses the target. Decide explicitly whether to keep or delete the Secret per real ownership/policy, then handle the CR/Application/lab namespace. Do not change profiles by blindly pruning on a target serving live apps.

Clean up only synthetic data, lab credential/identity/certificate files, and resources definitely dedicated to the lab. Public certificates are not secrets, but private keys, provider credentials, and kubeconfigs must follow separate retention/revocation procedures. Do not delete shared controllers, CRDs, private keys, or secret stores to wrap up an exercise.