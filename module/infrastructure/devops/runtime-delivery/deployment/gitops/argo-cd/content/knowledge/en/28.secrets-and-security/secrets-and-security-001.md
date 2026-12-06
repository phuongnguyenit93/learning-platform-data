# Distinguishing GitOps Manifests from Where Secret Values Are Stored

GitOps needs to describe a desired state that can be reviewed and reconciled. That does not require every password, token, or private key to appear in readable form inside the repository. A manifest can describe the Secret name, the keys the application needs, the source provider, the identities allowed to read it, and how data is delivered to the workload, while the real values are managed on a separate lifecycle.

In the **DEVOPS_ARGO_CD** module, Argo CD takes the managed configuration as the desired state and reconciles it with Kubernetes. This lesson distinguishes the declarative parts that belong in Git from where secret values and runtime copies are kept. From there, you can design permissions, recovery, and rotation without accidentally putting credentials into chart values, rendered manifests, or logs.

The URLs, resource names, endpoints, and paths below are illustrative. The lab uses only a new synthetic value, not production credentials. All Kubernetes commands in the lesson are intended for a prepared lab environment; they are not executed simply because documentation is being authored.

## 1. Git stores the deployment contract; the secret store holds data under separate permissions

There are three separate questions to answer:

1. Which secrets does the application need, in which namespace, and under which Secret name/key does it receive them?
2. Which system creates, stores, grants access to, and rotates the real values?
3. Which components does the value pass through before the application uses it?

| Information | Example | Appropriate management location in a reference design |
|---|---|---|
| Runtime Secret name | payment-credentials | Workload manifest or Secret provisioning config in Git |
| Key the workload needs to read | password | Manifest/application contract |
| Source store/path | Team SecretStore, path dev/payments | Controlled reference declaration |
| Real password/token | Currently active credential value | Secret manager or chosen value-delivery mechanism |
| Source read permissions | Identity and policy per app/environment | Identity system, provider policy, and RBAC |
| Value delivered to Pod | Mounted file or environment variable | Runtime, protected according to the operational model |
| Decryption key | Private key, KMS decrypt permission | Separate privilege domain with backup/rotation plan |

Git can record the decision "the application uses Secret payment-credentials, key password" without recording the password itself. Reviewers can still verify wiring, target scope, images, resources, and related permissions.

An external secret store is an architectural choice; not every system requires the exact same product. You need to state clearly what is the source of truth for the original value, what is a distributed copy, and who is responsible for each location. Simply renaming a file to `secrets.yaml` does not create this separation.

## 2. Base64, Secret, and ConfigMap do not provide the same security guarantee

A Kubernetes Secret can represent data using base64-encoded `data` or accept `stringData`. Base64 is a reversible encoding representation, not security encryption. Someone who can read a manifest containing base64 data can usually recover the value without any key. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

The two examples below only illustrate data formats that should not be committed with real values:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-credentials
stringData:
  password: "<READABLE_SECRET_VALUE>"
```

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-credentials
data:
  password: "<BASE64_OF_SECRET_VALUE>"
```

Placeholders are not valid credentials; do not apply these snippets as lab resources. Replacing plaintext with base64 does not turn a manifest into ciphertext with a separately managed key.

ConfigMap is suitable for non-secret configuration. Putting a token into a ConfigMap, annotation, label, Helm parameter, or command argument still stores the value in a configuration plane that is easy to read and record; the field name does not make the data less sensitive.

Secrets in Kubernetes also need protection in storage and at the API. Do not assume data is encrypted in etcd just because the resource has kind `Secret`; verify the cluster's encryption-at-rest/KMS configuration, RBAC permissions, and backups. See [Encrypting confidential data at rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/).

Encryption at rest helps protect stored data as configured, but principals with permission to read Secrets via the API can still receive the decrypted value. Permissions to create/modify workloads must also be evaluated because a workload can be configured to use Secrets within its scope.

## 3. Identify where the real value is fetched and where it appears

```mermaid
flowchart LR
    G[Git: manifests and references] --> A[Argo CD syncs declarations]
    A --> C[Controller or CSI in target cluster]
    S[Secret store: values and versions] --> C
    I[Identity and policy allowing read] --> C
    C --> K[Kubernetes Secret or runtime volume]
    K --> W[Workload uses value]
```

The diagram illustrates a design that delivers data at the target cluster. If an operator creates a Secret, the real value has a copy in the Kubernetes Secret. If CSI mounts directly, check whether the driver/provider also syncs an additional Kubernetes Secret; do not assume "using CSI" means no API copy exists.

Another flow fetches secrets right at Argo CD's render step—for example, a plugin reads a vault and generates a Secret manifest. In that case, the value passes through the render environment and the components that store or exchange generated manifests. Those components must be included in the trust boundary.

Current Argo CD documentation recommends delivering secrets at the destination cluster. The documentation also highlights the risk of secret injection during manifest generation because generated manifests can contain values in the Redis cache and be served through `repo-server`. See [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

The distinguishing point is not just whether a Git file contains plaintext. A repo containing only placeholders can still cause real values to appear in CI artifacts, plugin logs, rendered manifests, or caches after placeholder substitution.

Mark where decryption/fetching happens on your actual system diagram. For each arrow, identify the identity, permissions, transport channel, retention, and how to observe without logging secret contents. Clarify which copies remain after a job or Pod terminates.

## 4. Compare secret-delivery approaches without conflating their functions

| Model | What does Git contain? | Where is the value fetched/decrypted? | Runtime copies to manage |
|---|---|---|---|
| Secret provisioned separately outside Git | Workload manifest references name/key | Designated Secret provisioning process | Kubernetes Secret and where the Pod receives data |
| External Secrets Operator | ExternalSecret, store/reference, key mapping | Controller using provider identity | Created/updated Kubernetes Secret |
| Secrets Store CSI Driver | SecretProviderClass and volume reference | CSI/provider per target configuration | Volume; possibly an additional Kubernetes Secret if sync is enabled |
| Sealed Secrets | Resource containing ciphertext | Controller holding the appropriate private key | Secret decrypted in the cluster |
| SOPS with chosen decryption flow | File with encrypted values and required metadata | Where identity/key is held and decryption runs | Depends on where decryption happens and where output is stored |
| Render-time injection plugin | Placeholder/reference or ciphertext | Manifest generation environment | Generated manifests, cache, and applied Secret |

External Secrets Operator fetches data according to the declaration and stores it in the target Secret; it does not turn a Kubernetes Secret into a data-free reference. See [ExternalSecret API](https://external-secrets.io/latest/api/externalsecret/).

CSI allows mounting data from a secret store into the container filesystem. Syncing an additional Secret is a separate configuration to verify. See [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) and [Sync as Kubernetes Secret](https://secrets-store-csi-driver.sigs.k8s.io/topics/sync-as-kubernetes-secret).

Do not choose based on the slogan "we use a vault so there are no secrets in the cluster." Ask clearly how the workload receives data, what caches/copies exist, whether an API Secret is needed, and when the application reloads updated values.

Each model requires different permissions and recovery procedures. Choose a solution that can be operated in the target environment, with a specific delivery scope and rotation policy, rather than installing multiple mechanisms and letting them write to the same Secret/key.

## 5. Reference manifests are still a privileged input

Separating values from Git prevents read-only repo users from automatically reading credentials if they lack other permissions. However, write access to manifests accepted for deployment can allow changing how a workload uses data, so do not treat a Git writer as harmless with respect to secrets.

For example, a change can alter the mounted Secret name, add a container that reads the volume, or change the application command. With an operator, changing `remoteRef` to another path can expand the data fetched if the provider identity is overly broad. Both source permissions and deployable configurations must be restricted.

| Role | Scope to define |
|---|---|
| Git reader | Which manifests/metadata can be viewed; whether ciphertext and decrypt permissions are accessible |
| Manifest editor/merger | How far images, Secret references, commands, or runtime permissions can be changed |
| Argo CD | Which repos/destinations/resources are reconciled, and effective Kubernetes permissions granted |
| Secret controller/CSI | Which provider identity, and which paths/keys/namespaces it can read |
| Workload | Receives only the data it needs; does not inherently hold full secret store permissions |
| Operator / administrator | Permissions to read Secrets, exec/debug Pods, access backups, and access nodes/control plane |

`AppProject` helps bound Argo CD's scope, but it is not by itself a policy engine that validates every Secret reference field or remote path. Kubernetes/provider RBAC, namespace isolation, admission policies, and Git source controls must work together according to the threat model.

Kubernetes recommends restricting access to Secrets and notes that permission to create Pods can lead to the ability to use Secret data. See [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

With ESO, evaluate permissions to create/modify `SecretStore`, `ClusterSecretStore`, `ExternalSecret`, and the tokens/identities the controller can use. Namespace scope and provider policies must match team/environment boundaries; see [ESO Security Best Practices](https://external-secrets.io/latest/guides/security-best-practices/).

## 6. Basic lab: provisioning a synthetic value outside Git

The lab uses the `management` cluster/context, workload namespace `secret-boundary-lab`, and Argo CD in namespace `argocd`. The client runs Bash on Linux/WSL with `kubectl` connected to the right cluster. Context names and registries must be adjusted for real environments.

The goal is simply to prove that manifests can run with a separately provisioned Secret without committing the value. The lab does not replace a production secret manager or an automated credential issuance process.

Prepare the namespace with lab bootstrap privileges, outside the Application:

```bash
kubectl --context management create namespace secret-boundary-lab
```

If the namespace already exists, verify its scope and skip creation. Use a new synthetic value; do not reuse passwords/tokens from real systems. Enter it via prompt rather than writing the value into the command line, a values file, or shell history:

```bash
set -euo pipefail
set +x
read -r -s -p 'Nhap gia tri gia lap moi cho lab: ' LAB_PASSWORD
printf '\n'
test -n "$LAB_PASSWORD"
printf '%s' "$LAB_PASSWORD" | \
  kubectl --context management -n secret-boundary-lab create secret generic \
    payment-credentials --from-file=password=/dev/stdin
unset LAB_PASSWORD
```

`/dev/stdin` here is the stdin stream of the Linux/WSL client. `--from-file=password=<path>` creates the `password` key from the input data; see [kubectl create secret generic](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_generic/). Do not add `-o yaml` or a `tee` step to save or display Secret contents into an artifact.

This snippet reduces placing the value in lab history/arguments/output; it does not turn the terminal/client or Kubernetes into an untrusted environment. The value still passes through client memory and the Kubernetes API and is stored according to cluster configuration. Unsetting the variable is not proof that every memory copy has been securely erased.

The create command will not update an existing Secret. If a resource with the same name exists, check its owner and purpose first; do not delete/overwrite a Secret just to make the lab pass. Rotation/re-issuance requires a separate process that preserves the proper permissions and active application usage.

## 7. Placing reference manifests into the GitOps repo

The lab repo contains only configuration with no password value:

```text
secret-boundary-config/
└── apps/probe/
    ├── configmap.yaml
    └── deployment.yaml
```

`apps/probe/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-probe-config
data:
  PAYMENT_API_ENDPOINT: https://api.example.test
```

The endpoint is only illustrative non-secret configuration; the probe below does not make transactions to the endpoint. `apps/probe/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-boundary-probe
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-boundary-probe
  template:
    metadata:
      labels:
        app: secret-boundary-probe
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: probe
          image: busybox:1.37.0
          command:
            - sh
            - -c
          args:
            - |
              set -eu
              test -s /run/credentials/password
              printf '%s\n' 'credential-file-present'
              exec sleep 3600
          env:
            - name: PAYMENT_API_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: payment-probe-config
                  key: PAYMENT_API_ENDPOINT
          readinessProbe:
            exec:
              command:
                - sh
                - -c
                - test -s /run/credentials/password
            initialDelaySeconds: 2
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
              memory: 32Mi
          volumeMounts:
            - name: credentials
              mountPath: /run/credentials
              readOnly: true
      volumes:
        - name: credentials
          secret:
            secretName: payment-credentials
            optional: false
            defaultMode: 0440
            items:
              - key: password
                path: password
```

Select/pin the image according to your environment's policy when practicing. The probe only confirms that the `password` file has data; it does not print the value, authenticate the password against any service, or prove the credential has the right permissions.

Git contains the Secret name, key, and mount path. The real value lives in the Secret provisioned outside the repo. Do not copy that Secret into the repo just so Argo CD "sees every resource." If a resource is owned by another process/operator, document ownership and readiness conditions rather than letting two sources write data to it.

## 8. Syncing declarations with Argo CD and verifying without printing values

Commit the two manifest files from section 7 to the lab branch of the real repo. The `secret-boundary-lab` project can restrict which Git resources are applied as follows; store it outside `apps/probe` so the workload Application does not manage its own project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: secret-boundary-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/secret-boundary-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: secret-boundary-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: ConfigMap
```

This sample prevents this Application from applying a Secret from Git. This is a project control scope, not a rule blocking all other Kubernetes principals from creating Secrets or every container from reading mounted Secrets.

Application `application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: secret-boundary-probe
  namespace: argocd
spec:
  project: secret-boundary-lab
  source:
    repoURL: https://git.example.com/platform/secret-boundary-config.git
    targetRevision: main
    path: apps/probe
  destination:
    server: https://kubernetes.default.svc
    namespace: secret-boundary-lab
```

Replace `repoURL`/branch with lab values. The Project and Application are applied using prepared bootstrap permissions; repo read credentials are provisioned separately. Keep baseline sync manual so learners read desired manifests first:

```bash
kubectl --context management apply -f project.yaml
kubectl --context management apply -f application.yaml
argocd app get secret-boundary-probe --refresh
argocd app manifests secret-boundary-probe --source git
argocd app diff secret-boundary-probe
argocd app sync secret-boundary-probe
argocd app wait secret-boundary-probe --sync --health --timeout 180
```

Rendered manifests in the lab contain only the ConfigMap/Deployment and Secret reference, with no password value. If secret data appears in output, stop sharing the output and identify which pipeline injected it, rather than treating it as normal GitOps behavior.

Verify metadata and probe results without reading contents:

```bash
kubectl --context management -n secret-boundary-lab get secret payment-credentials
kubectl --context management -n secret-boundary-lab rollout status \
  deployment/secret-boundary-probe --timeout=180s
kubectl --context management -n secret-boundary-lab exec \
  deployment/secret-boundary-probe -c probe -- test -s /run/credentials/password
```

The default `get secret` command displays only summary information such as name/type/key count; do not add data output, decode, or `cat` the file. A successful `test` command only tells you the file is non-empty; it does not prove the password is correct or that the application can connect to a real service.

Argo CD manages resources within the Application's desired state. A Secret created separately in the lab does not automatically become a resource Argo CD will recreate just because the Deployment references it. When a Secret/key is missing, the workload may fail to start properly even if Git has not changed; observe runtime conditions alongside sync status.

This is also how to evaluate recoverability: reapplying the two manifests from Git will not restore the synthetic value if the source Secret has been lost. There must be a re-issuance procedure or managed value source, rather than treating a successful Git clone as proof of complete recovery.

## 9. Extending to ExternalSecret: Git holds the fetch request

A more automated variant is an operator in the target cluster fetching data from a secret manager and creating the runtime Secret. The example below assumes the corresponding ESO/CRDs are installed, `SecretStore` `payments-dev-store` in the lab namespace is Ready, and the provider identity can read only the assigned lab data.

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: payment-runtime
  namespace: secret-boundary-lab
spec:
  refreshPolicy: Periodic
  refreshInterval: 1h
  secretStoreRef:
    name: payments-dev-store
    kind: SecretStore
  target:
    name: payment-credentials-external
    creationPolicy: Owner
    deletionPolicy: Retain
  data:
    - secretKey: password
      remoteRef:
        key: dev/payments/application-auth
        property: password
```

This is a separate variant; do not apply it in parallel to take over `payment-credentials` provisioned manually in the previous lab. If deploying this variant, the corresponding workload must reference target `payment-credentials-external` and have defined ownership/permissions. The Project/RBAC must allow `ExternalSecret` resources within the proper scope.

The details in Git are store name, remote key/property, runtime key, and refresh policy. Real password values must not be placed in `remoteRef.key` or a plaintext template field. `SecretStore` describes the connection/provider and authentication mechanism; the referenced identity or credential still needs to be provisioned and protected separately. See [SecretStore API](https://external-secrets.io/latest/api/secretstore/).

Verify CRDs/versions before submitting resources; do not arbitrarily change `apiVersion` just to bypass schema errors. For providers needing a different structure, map fields/keys according to the installed version's documentation and actual source data.

`Periodic` with `refreshInterval` creates a policy-driven fetch schedule, not a guarantee that every Pod will receive new credentials in exactly one hour. You must observe the provider, operator status, target Secret, and the application's reload mechanism.

Ownership/deletion requires a separate decision. `creationPolicy: Owner` ties `ownerReference` of the target Secret; deleting the `ExternalSecret` can trigger garbage collection of the Secret. `deletionPolicy: Retain` controls the case where data is deleted at the provider; it does not mean every kind of deletion retains the Secret. See [ESO ownership and deletion policy](https://external-secrets.io/latest/guides/ownership-deletion-policy/).

Do not test permissions by changing `remoteRef` to an out-of-scope sensitive path. Prove policy with lab data and a scoped identity; a valid test should show the granted path succeeds, out-of-scope paths are denied, and no value is printed to logs.

## 10. When ciphertext is in Git, keys and decryption points remain in a separate domain

"Do not commit plaintext secrets" does not mean encrypted data can never exist in Git. A design can store ciphertext produced by a real encryption mechanism while decrypt permissions/private keys are managed separately.

SOPS supports encrypting data in configuration formats and uses mechanisms like KMS/age/PGP depending on choice. When used with Argo CD, you must know which component performs decryption; do not assume placing a SOPS file in the repo means Argo CD automatically understands every decryption configuration. See [SOPS documentation](https://getsops.io/docs/).

Sealed Secrets uses an encryption tool and a controller that decrypts into a Kubernetes Secret according to the configured key/scope. Git can hold the sealed resource, but the controller/private key and runtime Secret still require operation. See [Sealed Secrets project](https://github.com/bitnami/sealed-secrets).

Questions to answer:

- Which values are actually encrypted, and which fields/metadata remain readable?
- Which identity has permission to decrypt or use the KMS key?
- Is a usable decryption key stored alongside the ciphertext in the same access domain?
- Does decryption occur at the target cluster or during CI/Argo CD render, and where is output kept?
- How do key backup, recovery procedures, and permission revocation work?

Key renewal/re-encryption and credential rotation are two different tasks. Re-encrypting the same password with a new key does not automatically invalidate the old password in the database/API. If an old key is exposed and old ciphertext remains in history/copies, evaluate which values may have been decrypted and perform appropriate remediation.

Private repos, gitignored files, or hidden filenames do not replace encryption and access control. Gitignore also does not remove data already committed previously. Conversely, proper encryption does not eliminate the need to protect plaintext after decryption and the workloads permitted to use it.

## 11. Rotation has a separate lifecycle from commit and sync

Values in the secret manager can be rotated while Git manifests keep the exact same reference. This is normal for the reference model; there must be auditing/versioning in the value system to explain changes outside Git.

```mermaid
sequenceDiagram
    participant S as Secret store
    participant C as Controller or CSI
    participant R as Runtime Secret or volume
    participant W as Application
    S->>S: Create or activate new version
    C->>S: Read per identity and policy
    S-->>C: Permitted value
    C->>R: Update distributed copy
    R-->>W: Data can be re-read
    W->>W: Reload or roll out per design
```

Do not conflate "source value changed," "target Secret updated," and "application is using the new value" into a single state.

| How workload receives data | What to check when the value changes |
|---|---|
| Environment variables from Secret | Running containers do not automatically update environment; need suitable restart/rollout mechanism |
| Regular Secret volume mount | Projected data updates with latency; application needs to re-read/reload |
| Secret mounted via subPath | Does not automatically receive Secret updates like a regular volume mount |
| CSI volume | Driver/provider, rotation support, and application re-reading data |
| Application calls provider directly | Identity, lease/TTL, cache, retry, and client permission revocation |

See [Distribute credentials securely](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) on Secret usage and [Secret volume update behavior](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod). Do not treat a readiness probe that only checks file existence as a business validation of rotation.

Rotation must be coordinated with the authenticating service: whether old/new credential overlap is permitted, when the application reconnects, and on what evidence the old credential is revoked. A newly mounted file does not automatically change the password on the database if the source system has not changed correspondingly.

Reverting an application commit does not automatically revert values in the secret manager. Pinning a secret version can help control reproducibility as required, provided that version is still retained and unrevoked; choosing `latest` requires accepting that values change without a Git SHA change.

In the previous lab, the probe only tested data presence. To rehearse real rotation, use a lab service with authentication and non-leaking observation criteria; record version/audit events rather than copying values into reports.

## 12. Bootstrap and copies outside the workload also need ownership

Argo CD may need Git repository credentials, cluster access, OIDC/client secrets, or keys related to the control plane. These differ from application payment passwords. They may exist as Secrets in the management cluster and require a separate bootstrap/rotation flow.

Do not solve the bootstrap problem by committing the token needed to read the secret manager itself into the repo alongside the manifests. Design a clear initial trust anchor: identity federation/workload identity where appropriate, or a controlled, narrowly scoped, revocable credential issuance process.

| Copy/processing point | Operational questions |
|---|---|
| Secret manager | Who can create/rotate/read versions, and how long is audit retained? |
| Kubernetes Secret | Who has API permissions, and how are storage/backups protected? |
| Pod volume/environment | Which containers receive data, and how are exec/debug/core dumps controlled? |
| CI runner | Does it render, log, or store artifacts containing data? |
| Argo CD render/cache | Does any plugin inject values, and which principals can access output? |
| Backup/export | Are any Secrets/keys in backups, and who can restore/read them? |

Masking in the UI or CI is only a display-reduction layer; it does not remove values from all other APIs, artifacts, or caches. Do not rely on asterisks on a screen to conclude the system has not stored plaintext.

With target-cluster delivery, Argo CD may not need provider permissions to read values to render workload references. That alone does not prove the entire control plane can never read runtime Secrets; you must still evaluate Kubernetes permissions, networking, backups, and real operators.

Record data paths and owners using value-free metadata: application, environment, store/reference, version or audit ID if policy permits, observation timestamp, and delivery method. Metadata itself can be architecturally sensitive, so repo read permissions must remain appropriate.

## 13. Verification, leak response, and source-appropriate recovery

### 13.1. Verifying without outputting secret values

Reviews must cover source files, chart values/parameters, generated manifests, CI scripts, and artifact storage. Secret scanners help detect certain token patterns, but a passing scanner does not prove there is no sensitive data or overly broad permission path.

Prefer checking declared presence/keys, controller status, version/audit events, and controlled application tests. Do not print Secret data, decoded values, or full environments to "confirm correctness." Even a hash of a weak credential can leak information; do not create arbitrary fingerprints without an appropriate purpose and design.

| Check | Appropriate evidence |
|---|---|
| Manifests carry no real values | Diff/render shows only references and permitted config |
| Identity reads only right scope | Policy review and lab test allowing/denying the right sources |
| Data has been delivered | Status/Secret metadata and runtime check without printing values |
| Rotation reached application | Version audit together with lab service auth/reload verification |
| Environment can be rebuilt | Manifests, identity, store/keys, and required data recover coherently |

### 13.2. If a credential has been committed or logged

Prioritize revoking/rotating the exposed credential at its issuing system, investigating scope, and restoring service. Deleting a file from `HEAD` does not make old commits, clones, forks, caches, or artifacts disappear. See [Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

Then coordinate handling of where the exposed data was stored per procedure, review permissions/audits, and prevent recurrence. Cleaning Git history affects commits/refs and collaborators, so do not perform an arbitrary force push and treat it as credential revocation.

If both a decryption key and ciphertext are exposed, evaluate which values could have been decrypted, restore a trusted key/identity domain, and issue new credentials per design. Do not reuse a suspected key simply because newly encrypted files look different from before.

### 13.3. Recovery requires more than a Git clone

A repo can restore references and configuration, but it cannot automatically recreate lost secret values, provider versions, KMS permissions, or private keys. Recovery plans must verify the store, identity, controllers/CRDs, key backups, and required target data.

Maintain retrievability of required recovery versions per policy; do not assume old ciphertext can still be decrypted after losing keys or permissions. With ExternalSecret/SealedSecret, deleting or pruning the provisioning resource can affect runtime Secrets via ownership; check before any lifecycle action.

Rehearse on lab data: restore manifests, re-establish identity/store, provision synthetic values, and confirm the workload receives data and passes the test. Do not put plaintext into Git as a temporary shortcut during a drill.

## 14. Design criteria and lab completion

A model clearly separates manifests and values when it can answer:

- Which references/policies does Git contain, and where are the original values kept?
- Who can modify deployable manifests, who can read the provider/Secret, and who can read at runtime?
- Where are values fetched/decrypted, and what copies/caches/artifacts exist?
- If the target Secret is lost, the source value rotates, or keys are lost, who re-provisions and how does the application react?
- How does application rollback relate to secret versions and active credentials?
- Can these steps be proven without printing or storing sensitive values in reports?

The basic lab is complete when the repo contains only the non-secret ConfigMap and reference Deployment, the synthetic Secret is provisioned separately, Argo CD renders/syncs the declarations, and the probe confirms the file has data without outputting contents. Learners must also explain why cloning/re-syncing Git alone is insufficient to recover the separately provisioned value.

For operator/CSI variants or encrypted data in Git, add evidence of identity/keys, source scope, ownership, and runtime copy lifecycles. Choose one owner per Secret/key and verify provisioning/rotation results against a real application.

GitOps manages the reviewable, reconcilable deployment contract. Secret values have their own lifecycle of permissioning, distribution, rotation, and revocation. A sound design connects the two lifecycles with explicit references, maintains necessary access boundaries, and proves operability without turning Git or rendered output into an unintended storage location for plaintext credentials.