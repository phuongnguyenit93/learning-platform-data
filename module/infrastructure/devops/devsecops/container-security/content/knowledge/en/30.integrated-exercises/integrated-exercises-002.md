# Separating Secrets from Builds and Granting Least-Privilege Runtime Access

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Integrated Exercises  
> **Lesson:** Separating Secrets from Builds and Granting Least-Privilege Runtime Access  
> **Principle:** Builds receive only minimal, short-lived permissions to **produce artifacts**; workloads receive only the exact permissions and secrets required **at runtime**. Never package credentials into images, layers, caches, SBOMs, artifacts, logs, or public manifests.
>
> **Scope:** OCI/Dockerfile/BuildKit, CI/CD and registries, Kubernetes Pods/ServiceAccounts/RBAC/Secrets, CSI/external secret managers, cloud Workload Identity, network policies, rotation, verification, and leak response.
>
> **Safety Rules:** All examples use the domain `example.invalid`, fake identifiers, or `<...>` placeholders. Labs require no real Secrets, do not download exploits, do not print tokens, and do not modify production clusters; validate exclusively with synthetic data and read-only operations in an authorized sandbox.

## 1. Learning Objectives and Outcomes

A container system can pass every vulnerability scan and still lose all its data if database, cloud storage, or registry credentials are embedded into the image at build time. Conversely, if the build pipeline uses only temporary tokens to fetch dependencies while the runtime workload runs with a ServiceAccount holding `cluster-admin` privileges, the build is secure yet **runtime remains the point that breaks trust boundaries**.

After this lesson, learners can:

1. Distinguish **build-time secrets**, **deploy-time identities**, and **runtime secrets/authorization** by actor, lifetime, scope, and usage location.
2. Identify leakage paths via `ARG`, `ENV`, `COPY`, image layers/history, build caches, CI logs, test reports, SBOMs, and registry artifacts.
3. Use BuildKit `RUN --mount=type=secret` or `--mount=type=ssh` in the proper context while explaining what these mechanisms do **not** prevent.
4. Design multi-stage Dockerfiles and `.dockerignore` files so only runtime files enter the final image.
5. Migrate CI from long-lived credentials to OIDC/federated, short-lived credentials where infrastructure supports them, and restrict push/sign/promotion permissions.
6. Separate Kubernetes ServiceAccounts from Secret objects; set `automountServiceAccountToken:false` when API calls are unnecessary.
7. Compare Kubernetes Secrets, projected ServiceAccount tokens, external secret managers, Secrets Store CSI Driver, and External Secrets Operator.
8. Design least-privilege RBAC/cloud IAM without overlooking indirect access via Pod/Job creation, exec, or controllers.
9. Explain how Secrets delivered via environment variables, volumes, and CSI differ regarding updates/rotation, exposure, and lifecycle.
10. Apply storage/etcd encryption, admission controls, network segmentation, auditing, and runtime monitoring.
11. Establish rotation/revocation workflows and incident response when a credential leaks into an image/CI log/registry.
12. Complete **8 safe hands-on exercises** with test cases, evidence tables, PASS/FAIL/UNKNOWN criteria, and handover checklists.

**Final learning deliverable:** a trust-boundary design for build and runtime, secret-free sample Dockerfile/GitOps manifests, a build/runtime permissions matrix, a positive/negative test suite, a rotation playbook, and an owner-assigned evidence dossier.

## 2. Boundary Map: Build Is Not Runtime

### 2.1. Distinct Principals

| Principal / Component | Valid Responsibility | Should Not Be Granted |
|---|---|---|
| Developer laptop | Developing and testing with sandbox credentials | Production KMS/registry signer keys |
| CI source checkout job | Reading authorized commits | Broad production cloud tokens |
| Container build worker | Fetching approved dependencies, producing images | Production database passwords, runtime SA tokens |
| CI signer/promotion job | Signing/promoting digests upon approval | Permissions to read all Secrets/runtime data |
| Registry pull identity | Pulling exact images for deployment | Push/retag/delete/sign if unnecessary |
| Admission controller | Enforcing policies/signatures/provenance | Application database credentials |
| Kubernetes application Pod | Calling DB/queue/secret manager within scope | CI tokens, registry push/sign, `cluster-admin` |
| Node/kubelet/CSI controller | Runtime mounts, workload/device management | Arbitrary access to all cloud buckets |
| SOC/platform operator | Auditing and incident response per procedure | Permission to read all secret values for "quick debugging" |

**Rule:** Sharing the same operating organization does not give every principal the same trust level. Separate identities, split granted privileges, and audit to prevent an application vulnerability from turning into registry write or image signing privileges.

### 2.2. Data/Identity Flow Diagram

```mermaid
flowchart LR
    SRC["Protected source commit"] --> CI["CI build job"]
    OIDC["Short-lived CI OIDC/workload identity"] --> CI
    CI --> BK["Isolated BuildKit builder"]
    PRIVATE["Private dependency source"] -->|"time-scoped credential via secret mount"| BK
    BK --> IMG["Secret-free OCI image digest"]
    IMG --> SCAN["SBOM + scan + sign/attest"]
    SCAN --> REG["Approved registry"]
    REG --> K8S["Kubernetes deploy by digest"]
    SA["Dedicated Pod ServiceAccount"] --> K8S
    K8S --> POD["Runtime container: app UID"]
    POD --> WM["Runtime Workload Identity"]
    WM --> EXT["External secret manager / KMS"]
    EXT -->|"authorized secret at runtime"| POD
    POD --> DB["Scoped database/API"]
```

This diagram shows the desired flow; it does **not** imply builders automatically have OIDC, nodes automatically have secret managers, or workloads automatically have cloud roles. Integrations must be configured, scoped, and verified per provider/cluster.

### 2.3. Lifecycle Matrix

| Attribute | Build | Runtime |
|---|---|---|
| Assets to protect | Source, private dependencies, images/signatures, cache | DB credentials, API tokens, customer data, Pod/node identities |
| Identity | Ephemeral CI job/builder/signer | Dedicated ServiceAccount, cloud workload principal |
| Credential lifetime | Minimal per job/step | Short-lived/rotatable, with restart/reload strategy |
| Secret exposure | Build process or secret mount | File-mounted, API-fetched, or external CSI |
| Output artifact | OCI layers, image config, cache, logs, SBOM | Running Pod, memory, volumes, telemetry |
| Primary defenses | Restricted context, ephemeral token, no COPY/ARG/ENV | RBAC/IAM, network policy, CSI/KMS, non-root |
| Evidence | Dockerfile, redacted build logs, digest, attestation | Live Pod UID, SA, RBAC, mounts/config, cloud audit |
| Failure handling | Fail closed if build auth is missing | Fail closed or degraded mode per app/runbook |

### 2.4. End-to-End Problem Statement

The `orders-api` application needs **two very different types of secrets**:
- At build time: a private dependency registry credential to download an approved library. This credential is valid only during the build step.
- At runtime: a database connection credential or token to call a secret manager. This runtime privilege is distinct, scoped to `orders-api`, and never placed inside the image.

Meanwhile, CI needs permission to push images to the registry, and the signer needs permission to sign the exact digest. **Never** pass CI push tokens into runtime, and **never** pass production DB passwords into the builder.

## 3. Threat Model: Leak Paths and Consequences

### 3.1. Sensitive Assets

- Private package registry tokens, Git/SSH deploy keys, artifact repository credentials.
- Container registry push/pull tokens, signing keys/certificate issuer identities.
- Kubernetes ServiceAccount bearer tokens and external federation tokens.
- Database usernames/passwords, API keys, mTLS private keys, object-store credentials.
- Cloud IAM roles/service principals, secret manager keys/policies, and KMS permissions.
- CI variables, developer dotfiles, Terraform state, cached credentials, test fixtures.
- Customer payloads, diagnostic logs, crash/memory dumps, and backups/snapshots.

### 3.2. Actors and Initial Capabilities

| Actor / Failure Mode | What They Control | Leak Path |
|---|---|---|
| Inadvertent developer | Dockerfile, `COPY . .`, CI scripts/log statements | Committing `.env`/tokens and building them into the image |
| Untrusted pull request | Source/scripts built or tested | `postinstall`/build scripts reading mounted secrets if unisolated |
| Compromised dependency/build tool | `npm install`, compiler, test hooks | Reading mounts/agent sockets, logging, or exfiltrating credentials |
| Compromised CI runner | Filesystem, workspace, caches, cloud metadata | Stealing tokens or altering artifacts/signatures |
| Registry reader | Pulling approved images/layers | Recovering Secrets baked into older layers |
| Compromised Pod process | Runtime filesystem/env/memory, mounted tokens | Reading runtime Secrets or abusing granted permissions |
| Insider with broad RBAC | `get/list/watch` Secrets, Pod creation/exec | Indirectly accessing workload Secrets |
| Node/CSI/operator compromise | Host volumes, kubelet, CSI paths | Reading mounted Secrets/credentials across multiple Pods |
| External cloud identity abuse | Cloud IAM principals, object/KMS APIs | Reading secret backends or data outside the cluster |

### 3.3. No "Absolute Secrecy" Once a Process Is Allowed to Use It

If an application process must use a credential to connect to a DB, an attacker with **code execution under that process's privileges** can use or extract that credential depending on architecture. Separating Secrets from the image reduces distribution/persistence risk, yet does not itself prevent runtime compromise. You must add narrowly scoped authorization, short TTLs, workload isolation, egress restrictions, auditing, and rotation.

### 3.4. Questions That Must Be Answered

1. Who **creates** the credential, who may **read** it, and who can **revoke** it?
2. Does the credential appear in build commands, shell history, logs, filesystems, Pods/etcd, env, or external managers?
3. Which job/Pod/SA subject is granted access and how is it authenticated?
4. Could the credential be reused in another tenant/cluster?
5. Is **read** access enough, or is **write/push/sign/delete** also granted?
6. When does the credential expire, and can it be revoked immediately?
7. Can sidecars, init containers, Node agents, CI caches, or crash dumps see the credential?
8. If the builder/Pod/Node is compromised, what is the blast radius?

## 4. How Secrets Leak During Builds

### 4.1. Anti-Pattern Table

| Anti-Pattern | Why Dangerous | Alternative |
|---|---|---|
| `ARG API_TOKEN` with real token | ARG can leak via metadata/history/provenance or build output | BuildKit secret mount/OIDC |
| `ENV DB_PASSWORD=...` | Persists into image config and child processes | Runtime secret injection |
| `COPY .env .env` | Secret enters layer/final filesystem | Explicit `COPY` + `.dockerignore` |
| `RUN echo "$TOKEN" > file` | Stores token in layer/command history/logs | `RUN --mount=type=secret`, do not persist |
| `RUN curl -H "Authorization: ..."` | CLI args/logs/xtrace/cache/attestation leaks | Mounted secret file / protected client config |
| `RUN rm /tmp/key` after `COPY` | Earlier layer still holds bytes; deletion does not erase history | Never COPY secrets into layers |
| Committing `.npmrc` with token | Source/CI artifacts, cache, Docker context | Ephemeral mounted npmrc |
| Logging tokens in build logs | Log retention, notifications, third-party CI | Redaction, no `set -x`, scoped log RBAC |
| Putting Secrets into test snapshots | CI artifacts/public reports | Synthetic fixtures, scrub test outputs |
| Using registry write key as app env | Pod compromise becomes supply-chain compromise | Separate pull identity; runtime lacks push token |

### 4.2. Why "Deleting in a Later Layer" Does Not Work?

OCI images use filesystem layers. If `COPY sensitive.txt /tmp/key` adds bytes to layer N, `RUN rm /tmp/key` in layer N+1 only creates a whiteout/view change; layer N can still exist in the image/cache/registry. Therefore Secrets **must never enter the build context/layers** in the first place.

### 4.3. Build Metadata, History, and Provenance

- Dockerfile `ARG` can leak via image metadata, history, or provenance settings. Never use it as a Secret channel.
- `ENV` remains in the image config and is inherited at runtime; never use it for production credentials.
- Build args, scripts, or verbose logs can retain values even when no file remains in the final layer.
- Remote build caches, exported caches, CI logs, attestations, and test artifacts can retain data if scripts write accidentally.
- `docker history --no-trunc` helps spot leak *indicators* but cannot prove absence: image layers/caches may still hold files.
- A signed manifest does not mean the image contains no secrets.

### 4.4. `.dockerignore` Is a Preventive Layer, Not Authorization

For example, excluding `.env`, private keys, logs, and credentials—yet ignore files can be edited or fail to match paths. Prefer **explicit `COPY`** over copying the entire repo, run secret scanning pre-build, and inspect final artifacts. `.gitignore` affects only Git tracking and **does not** ensure the Docker build context excludes those files.

### 4.5. Data Exposed in an Image Must Be Rotated

It is not enough to "write a better Dockerfile" and push a new image. If a registry/cache already held a secret, treat the credential as **potentially compromised**: revoke/rotate it, locate affected digests/layers/tags/caches and downstream artifacts, review access/audit logs, and restrict distribution of old builds. Never assume local `docker image rm` deletes all copies.

## 5. BuildKit Secret Mounts: Temporary Access in the Right Place

### 5.1. Purpose of Secret Mounts

BuildKit Dockerfiles support `RUN --mount=type=secret` to supply a file or environment secret for a **single `RUN` instruction**. Secret mount contents are not automatically saved into image layers like copied files; however, commands inside `RUN` can still intentionally or accidentally write them to layers, logs, or the network. The safety condition is **do not persist, do not echo, do not export**.

### 5.2. Illustrative Dockerfile with Private npmrc

```dockerfile
# syntax=docker/dockerfile:1
# REVIEW-ONLY: replace placeholder image references/digests with approved artifacts.
FROM registry.example.invalid/base/node-builder@sha256:<BUILDER_DIGEST> AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev --ignore-scripts

FROM registry.example.invalid/base/node-runtime@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY package.json ./
COPY src/ ./src/
USER 10001:10001
CMD ["node", "src/server.js"]
```

Placeholders keep this snippet **unbuildable verbatim** and prevent unintended registry calls. `--ignore-scripts` is appropriate only if dependencies/apps do not need install lifecycle scripts; test compatibility. If a package requires `postinstall`, review script trust and CI isolation before allowing it.

### 5.3. Passing Secrets from the CLI to BuildKit

```bash
# REVIEW-ONLY. No real file is created by reading this example.
# Run only in an approved ephemeral CI job with an authorized, short-lived npmrc.
docker buildx build \
  --secret id=npmrc,src=<APPROVED_EPHEMERAL_NPMRC_PATH> \
  --tag <LOCAL_REVIEW_TAG> \
  .
```

In practice, use a file path with restricted permissions on an ephemeral runner; never place tokens directly on the command line, in build args, job outputs, or source. The CI account should only read the **required package scope**. After the job, clean up the workspace/rotate per policy and ensure artifact logs/caches contain no secrets.

### 5.4. Important Attributes

- `id` is a logical secret name, not automatically a file path.
- `target` specifies the mount path inside the container during **`RUN`**.
- `required=true` fails the build step if the secret is missing.
- File/env mount configurations must match the current Dockerfile frontend/buildx version.
- BuildKit secrets are provided to the `RUN` step and do not persist when the container runs.
- Secret content generally **does not automatically invalidate build cache**: rotating a token may not force a `RUN` step to rerun.
- BuildKit does not substitute for isolation if an untrusted build script in the same `RUN` can read the secret.

### 5.5. Cache and Provenance Require Separate Analysis

A `RUN` with a secret mount can produce `node_modules`/compiled outputs containing private packages. Check: licenses/source integrity of private packages, whether artifacts accidentally embed credentials, remote cache audience, and cache exporter/importer trust. When a credential rotates, build cache may hit; to force dependency re-fetching or meet fresh validation policies, update lockfiles/build inputs or use controlled cache invalidation—**never** inject Secrets into cache keys via `ARG`/`ENV`.

### 5.6. Never Use Secret Mounts for Production Database Passwords

Builds rarely need production DB credentials. If a Dockerfile runs integration tests against production using a DB password, it merges incompatible trust domains. Separate integration tests using ephemeral DBs/test datasets with low privileges; provide runtime database secrets via Workload Identity/Secret providers, never during builds.

## 6. BuildKit SSH Mounts: SSH Access Without Key Files in Layers

### 6.1. When Is an SSH Agent Needed?

A build may need to pull private Git submodules. `RUN --mount=type=ssh` provides forwarded SSH agent socket or SSH credential access per builder/frontend settings without copying private key files into layers. This remains **sensitive access**: a malicious command inside `RUN` can use the agent while the socket is present.

### 6.2. Review Illustration

```dockerfile
# syntax=docker/dockerfile:1
# REVIEW-ONLY; host keys and remote endpoints must be approved by CI.
FROM registry.example.invalid/base/git-builder@sha256:<DIGEST> AS source
WORKDIR /work
RUN --mount=type=ssh,required=true \
    git clone --depth=1 ssh://git@example.invalid/approved/private-lib.git /work/private-lib
```

```bash
# REVIEW-ONLY. Requires explicitly approved agent/host keys.
docker buildx build --ssh default --tag <REVIEW_TAG> .
```

### 6.3. Additional Safeguards

- Use a **read-only** deploy identity in the SSH agent with minimal repo/path scope.
- Pin host keys/`known_hosts` provisioned via a trusted process; never use `StrictHostKeyChecking=no`.
- Never run arbitrary PR scripts in the same step where the SSH agent is mounted.
- Restrict builder network egress to approved source hosts.
- Verify remote refs/commit checksums/tag signatures/provenance; never pull arbitrary `HEAD`.
- Never put SSH private keys in build context or `ARG`.
- Enable agent mounts only on the step that strictly needs them, never across the entire build graph.

### 6.4. When SSH Is Unnecessary

If dependencies can be served from an artifact repository with checksums/signatures and OIDC-based ephemeral authentication, that is usually easier to scope and audit than long-lived SSH deploy keys. Prefer the simplest path that satisfies integrity and authorization.

## 7. CI/CD Identity: Do Not Turn Build Jobs into Production Accounts

### 7.1. Permission Model by Stage

| Stage | Identity | Required Permissions | Denied by Default |
|---|---|---|---|
| Pull-request validation | Isolated untrusted PR job | Test source, public/cache deps | Secrets, prod signing, prod registry push |
| Protected-branch build | CI build identity | Read private dependencies and push staging only | Production DB/KMS/data permissions |
| Security gate | Scanner/attestation identity | Read exact digest/SBOM, emit signed evidence | Deploy production |
| Signing | Trusted signer/release identity | Sign exact approved digest | Read runtime Secrets |
| Promotion | Release identity | Copy/promote approved digest | Arbitrary tag mutation/unapproved push |
| Production deployment | GitOps/deploy identity | Update allowed workload/namespace | `cluster-admin`/other namespaces |
| Runtime workload | Dedicated SA/cloud principal | Read own DB secret/API scope | CI read/push/sign permissions |

### 7.2. Risks of Untrusted PRs

Do not pass secrets into workflows executing source or lifecycle scripts from unreviewed PR branches. Never treat "just running tests" as safe if dependency install hooks, Makefiles, `postinstall`, or custom actions can read the job environment. Use separate trust tiers, branch protection, protected environments, approval gates, and isolated runners.

### 7.3. OIDC Federation Instead of Static CI Secrets Where Supported

Reference flow:
1. CI platform issues a short-lived OIDC identity token with issuer/audience/subject and short TTL.
2. Cloud/registry/secret backend configures a trust policy accepting only exact issuer, audience, repo/workflow/environment/ref claims from trusted claims.
3. Backend exchanges the token via STS or federation for a time-limited, narrowly scoped credential.
4. CI job runs a single task; the token expires or is revoked afterward per backend.
5. Audit records CI run ID, principal, cloud API, registry digest, and approval.

**Important:** OIDC tokens are sensitive bearer tokens; never print them to logs/artifacts. Federation does not automatically protect you if the trust policy uses wildcard subjects or lets untrusted PRs assume production roles.

### 7.4. Identity Injections to Avoid

- CI variable `CLOUD_ACCESS_KEY` living for months across all branches.
- Shared credentials between PR validation and production releases.
- Signing identity key files stored in source repos or images.
- Root Docker socket on self-hosted CI runners shared with untrusted jobs.
- Registry credentials in `config.json` copied into images.
- Direct environment injection of user-controlled PR metadata into scripts.
- Failing to separate read-only package fetch from write/push/retag.

### 7.5. CI Evidence to Review

CI run ID, OIDC issuer/audience/subject policy (not raw tokens), runner isolation, branch protection, approvals, job permissions, exact image digest, signature/attestation subject, registry audit, secret-mount step scope, and log retention.

## 8. Designing Secret-Free Dockerfiles and Build Contexts

### 8.1. Example `.dockerignore`

```dockerignore
.git
.env
.env.*
**/.env
**/.env.*
**/.npmrc
**/.pypirc
**/id_rsa
**/id_ed25519
**/*.pem
**/*.key
**/credentials*
**/secrets/
**/secret/
**/test-results/
**/coverage/
**/*.log
```

This is an **illustrative baseline**, not sufficient for every app. Be careful not to exclude certificates/public test fixtures needed for builds; review glob behavior and never rely on ignore files instead of explicit `COPY`. If someone adds a secret under an unmatched name, it can still enter the context.

### 8.2. Multi-Stage Does Not Automatically Strip Already-Copied Secrets

Multi-stage builds are helpful for copying only runtime artifacts from the builder. However, if the builder fetched private tokens and wrote them into compiled output, the final image can still leak them. Rules:
- Build steps use `--mount=type=secret` only when genuinely needed.
- Never `COPY --from=build /`.
- Never export source workspaces, caches, or generated configs containing tokens.
- Copy only explicit runtime files and dependencies.
- Inspect the final image, package manager configs, JSON artifacts, and SBOM outputs.
- Pin base digests, verify provenance, and scan for vulnerabilities and secret exposures.

### 8.3. Dockerfile Guarding Against "COPY Everything" Mistakes

```dockerfile
# REVIEW-ONLY: replace pinned placeholders with approved digests.
FROM registry.example.invalid/base/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM registry.example.invalid/base/distroless@sha256:<RUNTIME_DIGEST>
COPY --from=build /out/service /service
USER 10001:10001
ENTRYPOINT ["/service"]
```

If `go mod download` needs private module auth, supply an ephemeral secret/SSH mount on that exact `RUN` instead of embedding tokens. `CGO_ENABLED=0` must be tested with actual libraries; never assume all dependencies work safely with it.

### 8.4. Definition of Done

- Dockerfile contains no `ARG SECRET`, `ENV SECRET`, or explicit `COPY .env`.
- Build context excludes private configs using reviewed patterns.
- Build scripts do not echo/copy credentials or render them into config artifacts.
- Build success/failure logs contain no tokens (use **synthetic markers** for tests).
- Final image/runtime config contains no credentials or protected files.
- Signed image digest, SBOM, provenance match exact subject, and scan coverage is clear.
- CI and runtime principals have separated permissions; negative tests catch regressions.

## 9. Runtime Secret Delivery: Choosing the Right Mechanism

### 9.1. Four Common Options

| Mechanism | How Data Is Stored/Delivered | Rotation Behavior | Tradeoff |
|---|---|---|---|
| Kubernetes `Secret` + env `secretKeyRef` | Secret object in API/etcd; kubelet injects value into process env at container start | Env **does not auto-update** in running processes; requires restart/rollout | Simple, yet env easily leaks via app debug/process dumps |
| Kubernetes `Secret` + volume projection | Secret object in API/etcd; kubelet mounts read-only file into Pod | Kubelet updates volume via eventual consistency propagation; app must reread; `subPath` does not auto-update | Convenient for certs/files; Pod/Node still access contents |
| Secrets Store CSI Driver + external provider | CSI/node plugin mounts from provider, optionally syncing to K8s Secret | Rotation depends on driver/provider/config and app reload; **not enabled by default** | Avoids copying values into K8s API/etcd if sync is off, but node/provider trust is critical |
| App calls external secret manager via Workload Identity | App uses identity/federation at runtime to request scoped secret/token | App manages refresh, TTL, fail/retry, and cache | Avoids storing Secrets in K8s; adds SDK/network/availability integration |

Additionally, **External Secrets Operator (ESO)** typically syncs values from an external provider **into Kubernetes Secret objects**; therefore, data still resides in K8s API/etcd and is subject to Kubernetes RBAC/encryption/rotation. Do not confuse ESO with CSI direct mounts or direct app API calls.

### 9.2. How to Choose

- App expects file-based credentials (certs/keys) and supports reload: volume or CSI with rotation controls.
- App supports cloud IAM/managed DB auth: prefer short-lived identities/tokens, potentially avoiding static passwords entirely.
- Legacy app accepts only environment variables: use `secretKeyRef` as a pragmatic option paired with a restart/rotation plan and log prevention.
- Organization operates an external secrets backend: pick ESO/CSI/direct API based on threat model, HA, auditing, tenant boundaries, and operational skill.
- Ultra-sensitive credentials that must not reside in Kubernetes Secrets: consider direct retrieval or CSI **with sync disabled**, while still reviewing node/Pod visibility and backups/logs.

### 9.3. Trust Layers Do Not Disappear

Moving from Kubernetes Secrets to a cloud manager **shifts** parts of the responsibility:
- Who can create/map a Pod ServiceAccount to a cloud principal?
- Who edits trust policies, cloud IAM, `SecretProviderClass`, or `SecretStore`?
- Could someone create a Pod with the same identity to fetch the secret?
- How many workloads can the Node/CSI provider plugin access via volumes/permissions?
- Can the app process write credentials to logs/disk?
- How does a backend/KMS outage affect availability?

**No mechanism provides "absolutely safe secret embedding":** combine identity, endpoint authorization, least privilege, tenant separation, runtime isolation, telemetry, and rotation.

## 10. Kubernetes Secrets: Data, RBAC, and Encryption

### 10.1. `Secret` Is Not Ciphertext Merely Because `data` Uses Base64

The Kubernetes Secret API typically encodes bytes in `data` using base64; base64 is encoding, **not encryption**. `stringData` makes manifests easier to write, yet plaintext values in GitOps/CI logs remain sensitive and are converted to Secret data by the API server. Therefore:
- Never commit raw Secret `data`/`stringData` to public or internal Git by default.
- Never run `kubectl get secret -o yaml` to paste values into logs/tickets.
- Never base64-encode a value and treat it as secure.
- If GitOps must manage Secrets, use an approved encryption/sealing workflow and key management with provenance/recovery; never treat sealed/encrypted manifests as exempt from access reviews.
- Encryption at rest for etcd must be configured per cluster/provider; it is not enabled automatically in every self-managed cluster.

### 10.2. etcd and Control-Plane Access

Secret objects may be stored in etcd. Check:
- Kubernetes API transport TLS and authentication.
- Least-privilege RBAC for `get/list/watch secrets`.
- Control-plane storage encryption at rest (e.g., EncryptionConfiguration/KMS integration when operated).
- KMS key policy/rotation and provider HA.
- Etcd snapshot/backup encryption, retention, access, and disposal.
- API auditing for Secret reads/mutations configured not to log sensitive payloads.
- Which controllers/operators hold cluster-wide Secret permissions and how they are monitored.

Encryption at rest **does not** block an authorized Kubernetes principal with `get secrets` API rights, nor stop a Pod process from using mounted values.

### 10.3. Frequently Overlooked Indirect Permissions

RBAC granting `create pods` in a namespace can allow creating a Pod running under a privileged ServiceAccount or mounting/referencing Secrets in that namespace, enabling **indirect** reads depending on policies/admission. Beyond `get/list secrets`, review:
- `create/update/patch pods` and Pod controllers (Deployments/Jobs/DaemonSets).
- `pods/exec`, `pods/attach`, `pods/ephemeralcontainers` subresources.
- `serviceaccounts/token` TokenRequest permissions and impersonation.
- `create/patch rolebindings`, escalation/`bind`/`impersonate` verbs.
- `persistentvolumeclaims`/snapshots and backing storage grants.
- `secrets-store.csi.k8s.io`, ESO `SecretStore/ClusterSecretStore`, and provider principal controls.

A Namespace is not a strong tenant boundary if the same principal can tamper with another tenant's Pods and Secrets.

### 10.4. Kubelet/Node and Secret Volumes

Nodes/kubelet need permission to fetch/mount Secrets for scheduled Pods. A compromised node or CSI plugin can expose multiple workload secrets on that node according to actual visibility. Multi-container Pods share volumes if both mount them, so **never** mount sensitive files into unneeded sidecars. Consider dedicated node pools/stronger isolation when the tenant threat model requires it.

### 10.5. Manifest Without Secret Values

```yaml
# REVIEW-ONLY: assumes the Secret object already exists securely.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.invalid/apps/orders@sha256:<APPROVED_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db-credential
                  key: connection_url
          resources:
            requests: {cpu: 100m, memory: 128Mi}
            limits: {cpu: 500m, memory: 512Mi}
```

If the app **does not** need the Kubernetes API and does not use Workload Identity via a projected token, `automountServiceAccountToken: false` reduces privileges. If federation is needed, use a projected token with exact audience/scope and identity policies rather than mounting the broad default token.

### 10.6. Do Not Treat Env Injection as a Rotation Mechanism

`DATABASE_URL` in the process environment is typically loaded at container start. Modifying the `Secret` afterward **does not** update the running process's environment. Newly created Pods receive the new value, resulting in old/new credentials running concurrently during the rotation window. Your plan must include graceful rolling restarts, DB credential overlap (if supported by the backend), health checks, and revocation once Pods rotate.

## 11. Secret Volumes: File Permissions, Updates, and Reloads

### 11.1. Sample Volume Projection

```yaml
# REVIEW-ONLY: Secret value must be provisioned by a secure process.
apiVersion: v1
kind: Pod
metadata:
  name: orders-volume-review
  namespace: security-lab
spec:
  serviceAccountName: orders-runtime
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: db-credential
      secret:
        secretName: orders-db-credential
        defaultMode: 0440
        items:
          - key: connection_url
            path: db-url
  containers:
    - name: api
      image: registry.example.invalid/apps/orders@sha256:<APPROVED_DIGEST>
      volumeMounts:
        - name: db-credential
          mountPath: /run/app-secrets
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

`0440` specifies octal file permissions in YAML; exact ownership/`fsGroup` and node/container-runtime behavior must be verified in an approved sandbox. Secret volumes are provisioned via kubelet and may use memory-backed filesystems depending on implementation; do not assume this protects against node compromise.

### 11.2. Rotation Behavior of Native Secret Volumes

- Kubernetes updates Secret volume mounts **eventually**, without guaranteeing instantaneous synchronization across every node.
- Using `subPath` to mount an individual file from a Secret typically prevents automatic updates to that file; redesign the mount or restart.
- Applications that read the file only at startup retain old credentials even after the file updates.
- Some TLS libraries/processes require config reloads, reconnects, or SIGHUP; behavior is application-dependent.
- Maintain versioning, readiness checks, overlap periods, and credential-age metrics.
- Secret contents can linger in memory, caches, TLS sessions, or child processes after the mount updates.

### 11.3. File Permissions Do Not Replace App Authentication

`readOnly: true` stops the app from writing to the volume, **not** from reading the secret. `defaultMode: 0400`/`0440` restricts filesystem access given matching UID/group, yet root/privileged host processes, CSI/node agents, or processes sharing equivalent privileges can still access it per the trust model.

### 11.4. Distinguishing App Startup from Secret Availability

If a Pod requires a Secret whose object/provider is not ready, mounting or startup may fail. Configure alerts and troubleshooting on mount/provider health—never "fix" it by hardcoding a fallback password in the Dockerfile or ConfigMap. Design app retry/backoff/health checks and fail closed on sensitive actions.

### 11.5. Sidecars and Init Containers

Init/sidecar containers do not inherently need database credentials. Mount Secret volumes only into containers that use them; inspect the effective Pod spec, including native sidecars in `initContainers` and ephemeral debug containers. Where PID/net namespaces or service account permissions are shared, review intra-Pod leak paths.

## 12. External Secrets Operator and Secrets Store CSI: Choosing the Right Plane

### 12.1. What Does External Secrets Operator (ESO) Typically Do?

ESO is a controller watching custom resources (e.g., `ExternalSecret`), authenticating to external secret providers via `SecretStore`/`ClusterSecretStore`, fetching values, and creating/updating Kubernetes `Secret`s. Consequently:
- Secret values exist inside the Kubernetes Secret API/etcd.
- RBAC/etcd encryption, backups, auditing, and Pod mounts still require protection.
- The operator/provider identity is a sensitive principal potentially spanning many namespaces.
- `ClusterSecretStore` and reference scopes require governance; never grant unrestricted management to arbitrary tenants.
- Refresh intervals, provider outage behavior, update semantics, and deletion policies depend on configuration/controller version.

### 12.2. ESO Manifest Containing Only References

```yaml
# REVIEW-ONLY: requires approved ESO CRDs, store and provider IAM.
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-db
  namespace: security-lab
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: team-secret-store
    kind: SecretStore
  target:
    name: orders-db-credential
  data:
    - secretKey: connection_url
      remoteRef:
        key: teams/orders/db
        property: connection_url
```

API versions/field semantics can vary across ESO releases; verify your cluster's CRDs. `remoteRef.key` is a reference path containing no secret value. However, **Secret names/paths** can still be sensitive—review metadata exposure and logging.

### 12.3. Secrets Store CSI Driver

The CSI driver and provider can mount secret material from external backends directly as files inside containers. Some configurations allow **syncing** to native Kubernetes Secret objects; when enabled, the benefit of keeping Secret values out of Kubernetes API/etcd no longer fully holds. Verify:
- Namespaced/owned `SecretProviderClass`.
- Provider identity and IAM scope, workload audience, and node plugin permissions.
- Mount lifecycle, rotation/polling config, app reload, and driver version.
- Whether native Secret sync is enabled, and who has `get/list` access if so.
- Cleanup/unmount/cache/node lifecycle, symlink/`subPath` quirks.
- Provider outages, timeout/retry, HA, and auditing.
- Per-Pod/tenant isolation; avoid one cluster-wide provider credential.

### 12.4. Comparing ESO, CSI, and Direct App Fetch

| Criterion | ESO | CSI | Direct App API |
|---|---|---|---|
| Native Kubernetes Secret value exists | Typically **yes** | Not necessarily; yes if sync enabled | Not required |
| Backend access principal | Operator/store principal | CSI provider/workload mapping | App workload identity |
| Runtime delivery | K8s env/volume from synced Secret | Files mounted by CSI provider | App SDK/HTTPS response |
| Rotation | ESO refresh + kubelet/app behavior | CSI/provider config + app reload | TTL/cache/SDK refresh |
| Storage exposure | API/etcd + Pod/Node | Node/provider/Pod, optional API/etcd | App memory/cache/logs |
| Operational cost | Operator/CRDs/RBAC/HA | CSI/node plugin/provider/driver | SDK, app retries, auth integration |
| Failure scenario | Provider sync lag, stale Secret | Mount/refresh failure | Provider/network unavailable |

### 12.5. Do Not Confuse "Reading Secrets" with "Retaining Secret Privileges"

A Pod can read a secret once from a provider and hold it in process memory; if compromised, the value remains accessible. You need TTLs, rotation, auditing, and revocation of the **identity** alongside password/key replacement.

## 13. Workload Identity and Projected ServiceAccount Tokens

### 13.1. Identity First, Secret Second

Rather than injecting static cloud access keys into Pods, platforms can federate Kubernetes ServiceAccounts with cloud principals. When the runtime needs to call a secret manager:
1. The Pod runs with a designated namespace/ServiceAccount identity.
2. Kubernetes issues a **bound, time-limited token** for a specific audience (via TokenRequest/projected volume).
3. The cloud/backend validates issuer, audience, subject, and trust conditions.
4. STS/external provider issues temporary credentials or API authorization.
5. The Pod reads only the authorized exact secret resource; audit logs the workload principal and action.
6. Tokens/credentials expire and refresh/revoke per workflow.

Workload identity helps reduce static cloud key management, yet does not eliminate risk if the Pod process is compromised.

### 13.2. Sample Projected Token for External Backends

```yaml
# REVIEW-ONLY: cloud federation/trust must be separately configured.
apiVersion: v1
kind: Pod
metadata:
  name: orders-identity-review
  namespace: security-lab
spec:
  serviceAccountName: orders-runtime
  automountServiceAccountToken: false
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
              audience: "https://secrets.example.invalid"
  containers:
    - name: api
      image: registry.example.invalid/apps/orders@sha256:<APPROVED_DIGEST>
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/identity
          readOnly: true
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

`automountServiceAccountToken: false` disables the default mount; an **explicitly declared** projected token can still serve a designated audience. The backend must configure trust, validate token claims, and map the subject to a principal. Never take this token into a Docker build or reuse the Kubernetes API audience for another service if the trust model forbids it.

### 13.3. Trust Policies Must Prevent Identity Confusion

- Exact cluster/identity provider issuer; never trust attacker-controlled issuers.
- Audience restricted strictly to the STS/secret backend; never accept wildcards.
- Subject bound to exact namespace/ServiceAccount or governed via approved selectors.
- Repo/branch/workflow/environment conditions meant for **CI OIDC** must never be mixed with Kubernetes SA claims.
- Short credential TTLs with permissions scoped strictly to exact secret/data resources.
- Token review/STS trust configurations protected by cloud IAM and change approvals.
- Audit token exchanges/secret reads; alert when a principal appears from an unexpected cluster/namespace.
- Manage cluster recreation, issuer key rotation, and trust policy revocation.

### 13.4. Kubernetes RBAC and Cloud IAM Are Two Separate Controls

An SA may lack `get secrets` in Kubernetes yet still hold `GetSecretValue` in cloud IAM against an external manager. Conversely, an SA with K8s API permissions does not automatically gain cloud IAM rights. Both layers must be reviewed and tested independently.

### 13.5. Pod Creation Is a Highly Sensitive Permission

Disabling token automount in one Pod template does not prevent someone holding `create/patch pods` from launching another workload with a broad SA unless admission blocks it. Admission policies should constrain:
- Allowed ServiceAccounts per workload/namespace/owner.
- Allowed Secret references/CSI providers and restricted stores.
- Disallowing `privileged`, `hostPath`, and runtime sockets.
- Image signer/digest, seccomp/PSA constraints.
- `pods/exec`/ephemeral debug access.
- Node pool placement and tenant labels.
- Roles for GitOps/CI controllers and cluster-wide controllers.

## 14. Least Privilege: Kubernetes RBAC, Cloud IAM, and Applications

### 14.1. Permission Matrix by Role

| Identity | Allowed | Denied |
|---|---|---|
| `orders-runtime` Kubernetes SA | No Kubernetes API calls needed for order processing | `get/list/watch secrets`, create pods/rolebindings |
| `orders-cloud-runtime` | Read exact `teams/orders/db` secret version | List all secrets, KMS admin, other tenant data |
| `orders-ci-builder` | Read private package namespace in build job | Production DB, cloud secrets, image signing |
| `orders-ci-release` | Push approved staging digest | Read runtime DB, edit workload SA |
| `orders-gitops` | Update approved Deployment in exact namespace | Create ClusterRoleBinding, modify node pool |
| `platform-csi-operator` | Strictly needed node/provider access | Arbitrary cross-tenant secret reads if avoidable |
| `SOC-auditor` | Audit metadata and IAM decisions | Dumping raw Secret values by default |

### 14.2. Illustrative RBAC Role: App Needs No Secret Permissions

```yaml
# REVIEW-ONLY, example of an optional app config-reader role.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-public-config"]
    verbs: ["get"]
```

This Role **grants permissions to no one** until bound via an appropriate RoleBinding; if the app makes zero Kubernetes API calls, omit this Role too. `get` on a ConfigMap scoped with `resourceNames` differs from `list/watch` across all ConfigMaps. Also verify ConfigMap values contain no secrets.

### 14.3. Cloud IAM Example as Policy Intent

```yaml
# REVIEW-ONLY internal policy intent; not a real cloud IAM syntax.
principal:
  cluster: "sandbox-example"
  namespace: "security-lab"
  service_account: "orders-runtime"
allowed:
  action: ["secretmanager.readVersion"]
  resources: ["teams/orders/db"]
denied:
  action: ["secretmanager.listAll", "kms.admin", "storage.buckets.delete"]
  resources: ["*"]
conditions:
  audience: "https://secrets.example.invalid"
  trust_issuer: "<APPROVED_CLUSTER_ISSUER>"
  token_ttl_max_seconds: 3600
```

Actual cloud IAM semantics, resource naming syntax, explicit deny support, and condition keys depend on the provider. Never paste policy intent into a provider console and assume enforcement exists.

### 14.4. Kubernetes RBAC Audit and `auth can-i`

```bash
# Read-only checks on current principal in an authorized sandbox.
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
kubectl -n security-lab auth can-i create rolebindings
kubectl -n security-lab get serviceaccounts
kubectl -n security-lab get roles,rolebindings
```

`kubectl auth can-i` queries the **current actor** by default, not `orders-runtime`. Verify actual SA rights via platform-provided RBAC reviews, authorized impersonation, or policy test fixtures; `--as` requires impersonation permissions and should not be used to "probe" out of scope.

### 14.5. Runtime App Least Privilege Is Not Just RBAC

Processes run with low UID, dropped Linux capabilities, seccomp, read-only rootfs, resource limits, bounded network egress, DB row-level scope, read-only KMS, and short-lived credentials. An RCE flaw can still access any data permitted to that process; shrink blast radius based on **actual accessible data**.

## 15. Network, Admission, and Runtime Controls for Secret Delivery

### 15.1. Network Segmentation

- Build workers egress only to approved source/dependency/registry endpoints per exact stage.
- Signing/promotion jobs access only the signing service and approved registry paths.
- Runtime Pods reach only required DB, DNS, telemetry, and secret manager endpoints.
- Deny cross-namespace/tenant traffic when required by the threat model, alongside app-layer auth.
- Do not rely solely on `NetworkPolicy` if the CNI does not enforce it or if cloud metadata/Node paths sit outside coverage.
- Protect secret provider endpoints with TLS/mTLS or approved auth; never transmit tokens over plaintext HTTP.

### 15.2. Illustrative NetworkPolicy Fragment

```yaml
# REVIEW-ONLY. Actual DNS labels/CNI/cloud SG vary; verify enforcement.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-approved
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes: ["Egress"]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

This example omits egress to an external secret backend; if direct app API access needs that backend, add an **approved route/policy** matching real topology. Native NetworkPolicy does not match domain names, and allow rules across policies are **additive**. Another broader egress policy can break default-deny assumptions; audit effective policies and CNI behavior.

### 15.3. What Do Admission Controls Help With?

Policy-as-code/admission can:
- Prohibit `privileged`, host mounts, dangerous capabilities, and `hostNetwork`.
- Enforce non-root/seccomp/read-only filesystems where appropriate.
- Accept only digest-pinned images with approved signers/provenance.
- Block Secret object literals or plaintext-looking env `value` entries per org rules, accounting for false positives.
- Restrict `envFrom` importing entire Secrets unnecessarily.
- Validate allowed ServiceAccounts, CSI `SecretProviderClass` references, and projected token audiences.
- Block unauthorized workloads on sensitive node pools.
- Verify policy bindings, namespace exemptions, subresources, and failure behavior.

Never relax Pod Security Admission to "debug" a Secret mount. Admission blocks bad configs, yet does not replace source/CI scanning or runtime secret manager authorization.

### 15.4. Runtime Monitoring and Data Minimization

Monitor: unexpected Secret API `get/list/watch`, projected token exchange failures, external secret access per principal, Pod exec/ephemeral containers, CSI/ESO sync errors, ServiceAccount changes, token age/expiry, and unusual egress. **Log metadata only:** identity, action, resource ID, result, timestamp. Never write raw Secret values, tokens, private keys, full `DATABASE_URL`, or auth headers to SIEM.

### 15.5. Availability Constraints

An unavailable secret provider can break Pod startup or prevent token refresh. Never "fix" this by hardcoding a "backup password" into the image. Design HA/retry/backoff, bounded cached-token TTLs, preflight health checks, circuit breakers, grace periods, and business-appropriate fail-closed behaviors. Alert when credentials near expiry or CSI sync/reload fails.

## 16. Rotation, Revocation, and Readiness

### 16.1. Rotation Is a Protocol, Not a Single Operation

A DB credential rotation workflow may involve:
1. Creating a new credential with equal or narrower scope (backend).
2. Enabling a **dual-credentials** overlap window if supported by DB/provider.
3. Updating the external manager or native Kubernetes Secret via the proper channel.
4. Confirming Pods receive the new value via env restart/file reload/app fetch.
5. Running positive business request/DB connection tests with the new credential.
6. Verifying no Pods/jobs/retries still use the old credential.
7. Revoking the old credential and verifying old access is denied (using an authorized test principal/dummy credential, never unauthorized logins).
8. Monitoring auth failures, SLOs, telemetry, and cleaning up tickets/TTLs.

Not every backend supports dual passwords/overlap; apps may need rolling restarts/quorum/maintenance windows. Design before rotating keys; never promise zero downtime by default.

### 16.2. Update Behavior by Delivery Channel

| Delivery | When Backend Rotates Secret | Required Action |
|---|---|---|
| BuildKit secret mount | Does not affect built images; next CI jobs use new token | Revoke leaked old token, inspect caches/CI logs and trust scope |
| K8s Secret via env | Existing processes retain old env | Rolling restart/redeploy, monitor overlap |
| K8s Secret volume | Kubelet updates eventually; app may cache values | Watch/reload/reconnect; avoid `subPath` if live updates are required |
| ESO → native Secret | ESO refreshes per config then kubelet/app handling applies | Check external sync status, Secret update, Pod reload |
| CSI mount | Optional provider/driver rotation; app may cache | Verify feature support, rotation metrics, and app reload |
| Direct API with Workload Identity | Backend token version/permissions take effect per API/TTL | App refresh, credential cache bounds, audit |
| Projected KSA token | Kubelet rotates bound token pre-expiry per runtime mechanism | SDK must reread token file/refetch; backend trusts issuer/audience |

### 16.3. When a Pod Uses an Expired Token

A client that reads a projected token once at startup into a static string and reuses it forever will fail when the token expires even though the projected file rotated. SDK/provider integrations must support refresh. Monitor 401/403/STS token exchange failures and credential age; never "solve" this with long-lived static tokens.

### 16.4. When a Credential Leaks

Priority workflow: **contain → revoke/rotate → scope audit → rebuild/replace artifacts → verify → monitor**. Rebuilding the image removes the Secret from the new version yet does not revoke the leaked token in old image history/registries/logs; revocation is mandatory. If the token held production push/sign permissions, check artifact integrity, registry audits, signer trust/revocation, and downstream consumers.

### 16.5. Safe Rotation Game Day

Use a **dummy DB account or mock provider in a sandbox**—never rotate production credentials just for practice. Test:
- App running with credential A.
- Backend provisions B during reload/maintenance procedure.
- App authenticates successfully with B.
- A is disabled in the test backend.
- Zero occurrences of token A in logs/images/CI artifacts.
- Liveness/readiness and error budget remain within expectations.
- Rollback/incident playbook has an approver.

## 17. Inspecting Images, Layers, Metadata, and Caches for Secret Leaks

### 17.1. A Deleted File Can Still Exist in a Layer

When a scanner or reviewer finds `/tmp/key` in an earlier image layer, **do not** report safe merely because the final container filesystem lacks the file. Inspect:
- OCI manifest, config labels/environment/history.
- Layer tarballs and whiteout semantics.
- Inline/remote BuildKit cache exporters.
- Build logs/CI step outputs.
- SAST/secret scanning across source, artifacts, and generated configs.
- Package manager caches (npm, pip, Maven, Git credential helpers).
- Signed attestations/SBOM/provenance metadata if scripts logged values.
- Registry copies, mirrors, and old tags/digests/rollback artifacts.

### 17.2. Targeted Read-Only Commands

```bash
# REVIEW ONLY on an authorized test image that contains NO real credentials.
docker image inspect <APPROVED_LOCAL_IMAGE_ID> \
  --format '{{json .Config.Env}}'
docker history --no-trunc <APPROVED_LOCAL_IMAGE_ID>

# On a Kubernetes sandbox, check only references/identities, not Secret values.
kubectl config current-context
kubectl -n security-lab get deploy orders-api -o wide
kubectl -n security-lab get pods -l app=orders-api -o wide
```

`inspect`/`history` outputs can sometimes **contain real tokens** if an image was misconfigured. Never paste raw outputs into tickets/chat; run only on synthetic/authorized images and review redaction before sharing. **Never** treat local absence as proof that remote caches/registries are clean.

### 17.3. Pattern-Based Checks Without Exposing Values

Use policy/secret scanners with a known fake marker like `FAKE_SECRET_MARKER_DO_NOT_USE_123` in fixtures. Store `found/not found`, path, and category—**never** print Secret bytes. With production scanners, use built-in redaction and restricted evidence storage.

### 17.4. When a Scanner Flags a "Potential Secret" That Is a Test Fixture

False positives can include checksums, public keys, GUIDs, placeholders, or synthetic samples. Triage by:
- Source path and file type.
- Entropy/pattern context.
- Whether an actual credential is accepted by a real backend (never test unauthorized tokens).
- Proof of owner-approved test marker.
- Git history/build context/cache coverage.
- Expiry policy if a test credential is real.
- Reviewer-approved disposition rather than broad global exclusion regexes.

### 17.5. Scanning the Present Is Not Enough After an Incident

If image A previously held a real token, a now-clean image B does not prove nobody pulled A. Investigate registry access logs, cache copies, OCI tags/digests, CI artifacts, and secret backend audits; rotate/revoke tokens before and during cleanup.

## 18. Artifact Integrity: Secrets Are Not Only About Confidentiality

### 18.1. Write-Capable Credentials Cause Supply-Chain Compromise

Leaking a **read-only package token** exposes private source; leaking a **registry push/sign token** allows tampering with artifacts or provenance. Classify impact by action/resource:
- Read private packages/source → confidentiality/IP.
- Push/retag/delete images → downstream integrity/availability.
- Sign trusted artifacts → critical trust-root integrity.
- Edit deployment/GitOps manifests → production control-plane risk.
- Read runtime DB/KMS → customer data risk.
- Update external Secrets → can compromise application/data planes.

### 18.2. Image Signing Answers Only Its Specific Question

Signature verification confirms: the artifact digest was signed by an identity/key matching policy, assuming signing trust holds. It **does not** prove the image holds no secrets, all packages are safe, the builder wasn't compromised, or the runtime Pod lacks excessive permissions. Combine signed provenance/SBOM, CI trust, secret scanning, and admission.

### 18.3. CI-to-Registry Flow

```mermaid
flowchart TD
    CODE["Protected commit"] --> CI["Isolated build worker"]
    CI --> DEP["Fetch private deps via scoped temporary secret"]
    DEP --> IMG["OCI image digest"]
    IMG --> SCAN["SCA + secret scan + SBOM"]
    SCAN --> SIGN["Protected signing identity"]
    SIGN --> PROMOTE["Digest-preserving promotion"]
    PROMOTE --> REG["Approved registry"]
    REG --> ADMIT["Admission: digest + signer + Pod policy"]
    ADMIT --> POD["Runtime Pod with separate identity"]
    POD --> SEC["Scoped runtime Secret/Workload Identity"]
```

### 18.4. Illustrative Gating Rules

```text
Release gate must DENY when:
  untrusted source branch attempts production signing
  digest not approved or signature/provenance cannot be verified
  required secret scan has confirmed leak
  Dockerfile uses prohibited ARG/ENV/COPY secret patterns
  deployment tries to mount prohibited identity/Secret path
  runtime ServiceAccount violates least-privilege matrix

Gate must ALLOW when:
  approved commit/build/signature matches digest
  build auth was scoped to allowed dependency read
  no confirmed secret exposure in tested artifact/scope
  workload identity/Pod security controls match policy
```

Never interpret "secret scan found nothing" as an absolute guarantee; document coverage and exceptions. Never use a lone `PASSWORD` regex for secret detection, as secret names vary and false positives abound.

## 19. Untrusted CI Code, Ephemeral Runners, and Cache Poisoning

### 19.1. Builders Are Privileged Environments

CI builders typically have network access, dependency credentials, write access to artifact registries, and execute scripts from dependencies or source. Code "just for building" can execute arbitrarily through:
- package install hooks/`postinstall` scripts;
- custom Makefiles, Gradle/Maven/npm/pip scripts;
- generated code processors;
- external CI actions/plugins;
- build cache layers or restored workspaces;
- shell scripts inside untrusted PRs.

Therefore, secret mounts are **only relatively safe** if withheld from untrusted scripts that do not need them.

### 19.2. Separating Jobs by Trust Tier

```text
Job A — PR validation (untrusted):
  isolated ephemeral runner
  no production secrets/OIDC role to prod
  public/test dependencies, synthetic fixtures
  no registry push/sign

Job B — approved protected build:
  reviewed commit / protected branch
  short-lived read-only private dependency credential
  scoped builder network/cache access
  produce immutable image digest

Job C — release and signing:
  verify Job B artifact/attestations
  protected release approval
  isolated signing identity with exact digest scope
  promote to approved registry

Job D — deployment:
  GitOps/deploy role limited to app namespace/controller
  no application DB Secret values
  verify admission and runtime identity
```

### 19.3. Caches Are Not Trusted by Default

Cross-project shared caches can be poisoned if untrusted jobs write into caches imported by trusted builds. Govern:
- Cache namespaces by trust level/project/branch.
- Producer identity and integrity of cached artifacts.
- Remote cache ACL read/write and retention.
- Cache `mode=max` retains more build-stage artifacts; review secret leak scope.
- Provenance verification; never treat a `cache hit` as package/source verification.
- Incident cleanup and potential old credentials/data inside cache snapshots.

### 19.4. Self-Hosted Runner Persistence

If runners are reused across jobs, filesystems, Docker daemons, BuildKit caches, container layers, sockets, or local cloud credentials can persist. Use ephemeral/immutable runners where feasible, never share privileged Docker sockets with untrusted jobs, restrict outbound traffic, and run audited isolation cleanups.

### 19.5. Negative Tests for Workflow Gates

Simulate via policy tests:
- PR from fork requests protected secret ⇒ DENY.
- Non-protected branch requests signing role ⇒ DENY.
- Approved release job uses exact OIDC issuer/subject/audience ⇒ ALLOW.
- Same job with different audience ⇒ DENY.
- Read-only registry token attempts push ⇒ DENY.
- Runtime SA credential injected into build job ⇒ POLICY FAIL.

Never use production credentials to prove a denial; test with a policy compiler/IAM simulator or synthetic dummy principal.

## 20. Preventing Secret Leaks in Logs, Metrics, and Error Handling

### 20.1. Easily Overlooked Log Paths

- Shell `set -x` printing commands with expanded tokens.
- `curl -v` or HTTP client debug logging printing `Authorization` headers.
- Package manager/network debug logs recording URLs with embedded credentials.
- Build steps echoing env, `printenv`, error dumps, stack traces.
- CI job summaries, annotations, test reports, artifacts.
- Kubernetes events/app logs containing exceptions with `DATABASE_URL`.
- APM tracer baggage/tags, exporter attributes, or request headers.
- Crash/core dumps and memory snapshots.
- Generated config files in package distributions or runtime diagnostics.

### 20.2. Purposeful Logging

Log **metadata**: action, principal, resource ID, auth result, UTC time, request ID, token age/expiry (no value), digest, image signer. Redact/tokenize:
- `Authorization` headers, cookies, `Set-Cookie`;
- URL query values and connection strings;
- private key/cert bytes and env values;
- actual SecretManager response bodies;
- account/customer identifiers per privacy scope.

### 20.3. Do Not Rely on CI Masking as Complete Security

Log masking only reduces accidental disclosure of known patterns. Secrets can be encoded/chunked, output as derived values, or leaked via artifacts and network exfiltration. You must **avoid granting** secrets to untrusted jobs and restrict outputs/network rather than relying on regex masking.

### 20.4. Verifying with Synthetic Markers

```text
Fixture secret value: FAKE_SECRET_MARKER_DO_NOT_USE_123
Goal:
  CI logs do not contain this marker.
  Image config/history/layers do not contain this marker.
  Test results and artifacts do not contain this marker.
  Scanner reports a deliberate bad fixture in negative tests.
  Real credentials are never used in validation.
```

Markers must carry zero actual access value. If log scanner outputs display matched values, use only synthetic fixtures or record `redacted`.

## 21. Rotation and Incident Response When Credentials Leak

### 21.1. Three Initial Questions

1. **What secret?** Read-only package token, registry push key, runtime DB password, cloud workload token, or signing key?
2. **Where?** Source commit, CI log, image layer/cache, registry, Pod env/volume, etcd backup, node filesystem?
3. **Who could use it?** Scope, permissions, expiry, replications/mirrors, and how many workloads share the same credential?

### 21.2. Recommended IR Workflow

```mermaid
flowchart TD
    ALERT["Confirmed or suspected credential exposure"] --> IDENT["Identify credential type, owner, scope and timeline"]
    IDENT --> PRES["Preserve sanitized evidence + registry/CI/IAM audit"]
    PRES --> CONT["Scoped revoke/disable and containment"]
    CONT --> ROT["Issue replacement credential/identity"]
    ROT --> ART["Rebuild secret-free artifact; quarantine old digests/caches"]
    ART --> DEP["Redeploy by approved new digest"]
    DEP --> TEST["Positive/negative authorization and functionality tests"]
    TEST --> AUD["Audit uses of old token and related artifacts"]
    AUD --> POST["Post-incident review and preventive gates"]
```

Exact ordering may run in parallel or require emergency containment before full evidence capture. The incident commander authorizes speedups to minimize the attacker's window. Never delete logs or artifacts before preservation per policy.

### 21.3. When a Registry Push/Sign Token Leaks

Beyond rotation:
- Audit pushes, tags, manifest digests, deletions, and signer events within the exposure window.
- Cross-check release approvals and provenance for artifacts pulled by consumers.
- Scope potential poisoned-image possibilities.
- Revoke trust if signing keys/identities were truly compromised, following provider/PKI mechanisms.
- Rebuild/verify/redeploy affected artifacts with new digests if needed.
- Do not assume deleting the current key invalidates old signatures; verify revocation policy and key trust stores.
- Consider notifying downstream consumers per contract/IR policy.

### 21.4. When a Runtime DB Password Leaks

- Identify the Pod/SA/DB role and the data accessible to that role.
- Revoke/rotate the DB password, handling overlapping credentials/restarts.
- Audit DB access (by principal/query metadata and data classification, without dumping sensitive rows).
- Tighten permissions and network routes; investigate app/runtime compromise.
- Rebuild only if the image or code was affected; do not assume the build was the leak source.

### 21.5. When an Image Layer Held a Token

- Revoke the token first rather than focusing solely on cleaning up images.
- Identify exact old digests/tags/mirrors, pull logs, and cache exporters.
- Preserve evidence, then quarantine/restrict old artifacts per policy.
- Build a fresh image from clean source, scan for secret markers, and sign/promote the new digest.
- Verify deployments/rollbacks no longer reference the affected digest.
- Review CI build context, Dockerfile, logs, backups, and access controls.

### 21.6. When an OIDC Trust Policy Is Too Broad

Having no static key to rotate does not preclude an incident. If a cloud role could be minted by untrusted CI branches or arbitrary KSAs:
- Narrow issuer/audience/subject/claim trust policies.
- Audit issued temporary credentials and resulting actions.
- Revoke sessions/tokens if supported by the backend; tighten TTLs.
- Separate CI/runtime roles, owner approvals, and update admission.
- Test that the exact valid principal is ALLOWED and wrong-context principals are DENIED.

## 22. Secret Access Auditing: Read Metadata, Never Values

### 22.1. Events to Observe

| Data Source | Useful Events | What Must Never Be Logged |
|---|---|---|
| Kubernetes audit | Actor/verb/resource Secret read/update, Pod/SA creation | Secret `data`/`stringData` payloads |
| Cloud secret manager | Principal/secret version/action/result/time | Actual secret values |
| Cloud STS/OIDC | Issuer/subject/audience exchange metadata, grant | Raw bearer tokens |
| CSI driver/provider | Mount/rotation/permission/errors | Mounted private key bytes |
| ESO controller | Sync status, refresh errors, owner | Raw provider responses |
| CI/registry | Job identity, artifact digest, token scope, pull/push/sign | Tokens or credential helper contents |
| App metrics | Credential refresh age, expiry errors, auth status | `DATABASE_URL`, API keys |
| Network flow/proxy | Destination/port/verdict/bytes, process identity | `Authorization` headers or full URL queries |

### 22.2. Detecting Anomalous Behavior

- `orders-runtime` suddenly calls Kubernetes `list secrets` despite having no need.
- OIDC token exchange from an unapproved branch or cluster subject.
- Secret backend read requests targeting another tenant's resource.
- Rising secret rotation errors, multiple Pods using stale credentials.
- Build job unexpectedly accessing the production secret manager.
- Registry push/sign from a PR pipeline or outside release windows.
- User/service identity spikes in `pods/exec` or privileged Pod creation.
- High-volume secret reads or policy changes outside maintenance.

A denial/403 does not prove data was read; a successful `get` proves the API returned a response within audit scope without itself proving exfiltration. Correlate actor, Pod UID, node, process, network, and backend audit.

### 22.3. Log Permissions and Privacy

SIEM and audit backend RBAC form part of the security architecture; secret names/metadata, internal resource IDs, and access patterns can also be sensitive. Retention, regions, and cross-team queries must follow data policy. When deeper incident evidence is needed, use controlled forensic workflows rather than logging values by default.

## 23. Easily Overlooked Edge Cases

### 23.1. Init/Sidecar/Ephemeral Containers

Any container in a Pod with a `volumeMount` to a Secret can read its contents per filesystem permissions—whether main, init, or sidecar. Ephemeral debug containers can access processes/volumes depending on platform/security settings; restrict `pods/ephemeralcontainers` RBAC and review live PodSpecs.

### 23.2. Shared Process/Network Namespaces

Containers in the same Pod typically share a network namespace, so NetworkPolicy does not isolate `localhost` between a sidecar and the app. If a credential must be accessed solely by the app container, evaluate mount paths/UID/GID/container boundaries and app auth; placing adversarial tenants in the same Pod is a risky design.

### 23.3. CronJobs and Short-Lived Batches

Jobs may start before/after rotation and keep old env credentials. Inspect still-running old Pods, retries/backoffs, TTL cleanup, Job identities, and concurrency. Never grant broad cloud roles to batch jobs just because they "only run for a few minutes"; tokens in logs/artifacts outlive the Job.

### 23.4. Shared PVCs, Snapshots, and Backups

Apps may copy secret files from mounts onto PVCs or application caches. Disabling the mount does not erase copies; include PVC snapshots, backups, object storage, and log artifacts in incident scope. `readOnlyRootFilesystem` does not make a writable PVC read-only.

### 23.5. Node-Specific Runtime Implementations

Kubelet/CRI/CSI drivers, OS, container runtimes, and secret volume projection behaviors must be verified per node pool. Do not assume a sandbox Pod on node A implies GPU/node B shares identical settings, agent permissions, and CSI rotation coverage.

### 23.6. External DB IAM Auth Does Not Eliminate All Secrets

Cloud IAM database authentication can issue short-lived tokens instead of static passwords, yet the workload still handles bearer tokens in memory/network. You still need TLS, scoped DB users/tables, token refresh, issuer/audience binding, and throttling; Pod RCE can still call the DB within permitted scope.

### 23.7. Multi-Tenant Namespaces and Operator Trust

An ESO controller or CSI provider using cluster-scoped permissions can view many Secret references. Tenants authorized to create `ExternalSecret`/`SecretProviderClass` or edit ServiceAccounts must be constrained to exact external paths. Separate prod/staging environments and namespaces; review admin impersonation and operator admission policies.

### 23.8. GitOps Encrypted Secrets

SealedSecrets/SOPS or GitOps encryption protects ciphertext in Git, yet:
- Keys/control plane and the decrypt controller require protection.
- Once decrypted, Kubernetes Secrets may reside in etcd/Pods.
- CI logs and generated manifests can still leak plaintext if pipelines err.
- Ciphertext may be replayed/decrypted in another namespace depending on implementation.
- Key rotation/recovery and access reviews remain necessary.

Never treat "file has `.enc` extension" as proof that contents are encrypted per policy.

## 24. Reference Architecture: `orders-api` from CI to Runtime

### 24.1. Assumptions

- `orders-api` runs on Kubernetes and needs no Kubernetes API reads.
- Build requires one private package; runtime needs DB credentials and emits telemetry.
- CI enforces protected branches and OIDC federation; PR jobs receive no secrets.
- Registry requires approved digests/signatures.
- Runtime identity is scoped to an exact external secret path or operator-provisioned K8s Secret.
- Zero registry push/sign rights inside the Pod.
- A test database uses dummy accounts for labs while production DB is owner-managed.

### 24.2. Separating Credentials

```text
BUILD:
  identity: CI job for approved protected commit
  private package credential: read-only, short-lived
  layer/config: NO secret value
  output: signed image digest + SBOM + scan result

RELEASE:
  identity: restricted release principal
  registry: push/promote exact approved digest
  sign: protected signer, no runtime DB role

RUNTIME:
  identity: serviceaccount security-lab/orders-runtime
  Kubernetes API token: not auto-mounted if app doesn't need API
  DB auth: scoped external secret or backend-generated IAM token
  allowed paths: DB + DNS + approved telemetry
  denied: registry push/sign, cross-tenant secrets, arbitrary cloud APIs

AUDIT:
  CI/registry identity; runtime Pod UID/cloud principal; rotations;
  controls and policy test results with UTC timestamp
```

### 24.3. Verification Flow

```mermaid
flowchart TD
    CODE["Reviewed protected source"] --> BUILD["BuildKit: scoped private dep secret"]
    BUILD --> CHECK{"Secret free image/config/layers/logs?"}
    CHECK -->|"No"| FAIL["Fail gate, revoke/rotate exposed credentials"]
    CHECK -->|"Yes"| SIGN["SBOM, scan, signed digest"]
    SIGN --> PROMOTE["Authorized registry promotion"]
    PROMOTE --> ADMISSION["Admission verifies image and Pod policy"]
    ADMISSION --> SA["Dedicated runtime ServiceAccount"]
    SA --> ID["Workload Identity / secured K8s Secret"]
    ID --> DB["Scoped database access"]
    DB --> ROT["Short-lived/rotatable and audited"]
    ROT --> TEST["Positive and negative regression tests"]
```

### 24.4. Decision Record

| Decision | Rationale | Verification |
|---|---|---|
| No ARG/ENV for private package token | Metadata/layer leakage | Dockerfile scan + image history/config |
| BuildKit secret mount on exact `RUN` | Ephemeral build dependency access | Secret-scoped CI fixture |
| Production DB credential provided at runtime | Avoid sharing build trust | Release vs. Pod identity matrix |
| Dedicated Pod SA | Shrink API/tenant blast radius | Live spec/RBAC mapping |
| External provider/K8s volume per app capability | Rotation and key lifecycle | File/env refresh test |
| Default-deny + scoped egress | Reduce exfil/control-plane access | Positive/negative dummy network tests |
| Signed digest + admission | Prevent unapproved artifacts | Digest/attestation/admission tests |
| Audit + planned rotation | Simplify leak detection/recovery | IR tabletop and evidence bundle |

## 25. Verification Plan: What to Prove, Not Just What to Configure

### 25.1. Four Levels of Evidence

| Level | Example | Must Not Infer |
|---|---|---|
| **Intent** | Dockerfile, Helm/Kustomize templates, IAM policy drafts | Enforced |
| **Configured** | CI job settings, live PodSpec, SecretStore, admission bindings | Actually used by runtime process/provider |
| **Observed/enforced** | Redacted build logs, IAM audit ALLOW/DENY, CNI verdicts, Pod `imageID`, rotation events | All other paths are safe |
| **Verified over lifecycle** | Regression suite, expiry/revocation, full Pod/node coverage, runtime metrics | Future compromise impossible |

Any "PASS" result must state *which condition was checked under which scope at which time*; "UNKNOWN" does not equal FAIL, yet requires an owner and priority.

### 25.2. Minimum Negative Test Suite

1. Source containing dummy `.env` requested to COPY into final image ⇒ gate **DENY**.
2. Dockerfile using `ARG PROD_DB_PASSWORD` in build ⇒ policy **DENY**.
3. Untrusted PR requesting production OIDC role ⇒ IAM/CI policy **DENY**.
4. Build job using registry read token to push ⇒ registry policy **DENY**.
5. Runtime Pod requesting CI signer credential ⇒ admission/secret mapping **DENY**.
6. Runtime SA requesting `list secrets` in another namespace ⇒ RBAC policy **DENY**.
7. Runtime Pod choosing `privileged`/`hostPath` ⇒ PSA/admission **DENY**.
8. Pod with wrong SA/namespace requesting external secret path ⇒ provider IAM **DENY**.
9. Using revoked test credential against mock backend ⇒ authentication **DENY**.
10. Image B built from fixed Dockerfile while old digest A remains in runtime ⇒ closure **DENY**.

**Safe practice:** Use fixtures or authorized policy simulators; never attempt real unauthorized access against tenants/production.

### 25.3. Positive Controls

- Approved private package build succeeds using short-lived **dummy** read token.
- Approved branch release fetches dependencies; PR job still cannot.
- Approved OCI digest signature/provenance validated.
- Orders Pod runs under exact dedicated SA and non-root permissions.
- App calls approved DB/secret path or mock provider and auth succeeds.
- Pod still reaches approved DNS/telemetry under egress policy.
- Rotation test from dummy credential A to B completes without breaking business workflow.
- Logs/metrics contain sufficient investigative metadata without secret values.

### 25.4. When the Environment Lacks a Policy Simulator

If lacking permissions/tools to execute tests, use exported configs/synthetic test transcripts and mark **CONFIG REVIEW PASS, ENFORCEMENT UNKNOWN**. Learners must never promote unknown to verified, request `cluster-admin`, or disable policies to "prove" things.

### 25.5. Time-of-Check vs. Time-of-Use

Build time and runtime can be separated by hours or days; image tags, CI role trust, Node state, Pod UIDs, or external secret values may change. Record UTC snapshots, exact digests, actor IDs, and revalidate after rollouts/rotations—never reuse an old screenshot to close subsequent deployments.

## 26. Failure Modes and Fail-Closed Design

### 26.1. Failures That Can Occur in Each Phase

| Phase | Failure | Safe Response |
|---|---|---|
| Build | Private package secret missing | Fail job with `required=true`; no hardcoded fallback |
| Build | Dependency registry unavailable | Bounded retry/verify cached artifact provenance |
| Build | Log contains sensitive marker | Fail gate, redact/quarantine logs, and assess leak |
| Build | Untrusted PR granted prod OIDC | Block release, audit trust claims and sessions |
| Sign | KMS/signing service unavailable | Never skip signing to deploy to production |
| Deploy | Untrusted digest/admission denies | Reject deployment, keep previous approved healthy version |
| Runtime | Native Secret missing | Pod startup failure alert; never move password to ConfigMap |
| Runtime | CSI provider cannot mount | Alert/mount error; safe restart/backoff, no hardcoded fallback |
| Runtime | External manager network outage | Defined bounded cache/grace policy, observable failures |
| Runtime | Env credential changed at backend | Restart/rolling rollout or app-compatible rotation |
| Runtime | Projected token expires, SDK stale | Reload token/refresh STS before expiry |
| Runtime | SA permissions unexpectedly broad | Block/restrict identity and investigate cloud/K8s audit |
| Incident | Credential in old layer | Revoke; preserve/quarantine old digests/caches |
| Incident | Database password revoked mid-traffic | Graceful overlap or controlled availability response |

### 26.2. Distinguish Fail-Closed from Unplanned Outages

Fail-closed means never silently bypassing authorization when a Secret backend fails. Nevertheless, systems need clear SLO/HA/degraded modes to minimize downtime:
- Frontends can return controlled errors.
- Read-only endpoints may continue if they do not need the affected credential.
- Unauthenticated writes must be blocked.
- Apps may cache short-lived tokens per approval, never indefinitely.
- DNS/network policies must not open the entire Internet as a "quick fix."
- Secret errors are separated from business errors for SRE triage.

### 26.3. Never Use Fake Secrets as Production Fallbacks

An app falling back to `DB_PASSWORD=default` makes tests pass while breaking security controls. Labs may use fake markers in isolated mock services, whereas production configs must fail when a Secret is unprovisioned and never echo values.

### 26.4. Runtime Compatibility Tests

- Filesystem permissions matching UID/GID.
- Mount path/`subPath` behavior.
- Rotation with long-lived DB connections/pools.
- CSI/ESO provider versions, scopes, and retries.
- Startup race when Secret is not yet synced.
- Scaling across multiple Pods/nodes; single-node tests are insufficient.
- Process memory/cache credential lifetimes.
- Short-lived identity token expiration/reload.
- Cloud outages and KMS rate limits.
- Cross-region/cross-tenant secrets and residency.

## 27. Risk Register Template for Credential Paths

### 27.1. Recording a Risk Entry by Trust Boundary

```yaml
# Internal record example; not a Kubernetes resource.
risk_id: "SEC-EXAMPLE-002"
service: "orders-api"
environment: "sandbox"
data_class: "synthetic"
path: "CI build -> private package registry"
identity: "ci-approved-build"
credential_class: "short-lived-readonly"
exposure_areas:
  - "BuildKit RUN mount"
  - "CI logs"
  - "builder remote cache"
controls:
  - "protected branch + isolated runner"
  - "secret mount only to approved RUN"
  - "secret scan + no logs/ARG/ENV"
verification:
  positive: "approved synthetic fetch succeeds"
  negative: "untrusted PR role denied"
owner: "platform-security"
review_due_utc: "2026-12-31T00:00:00Z"
unknowns: []
```

### 27.2. Additional Risk Records for the Same Service

| Risk ID | Path | Principal | Impact |
|---|---|---|---|
| R-01 | CI → private packages | CI build role | Source/IP exposure |
| R-02 | CI → signer/registry | Release role | Artifact integrity |
| R-03 | Pod → K8s Secret/env | App process/Node | DB credential confidentiality |
| R-04 | Pod → cloud secret manager | KSA/cloud principal | Cross-team secret access if IAM misconfigured |
| R-05 | CSI/ESO → provider | Operator/node plugin | Multi-tenant secret blast radius |
| R-06 | App → DB | Database principal | Customer data scope |
| R-07 | Logs/backups → evidence storage | Observability/backup roles | Long-term leaked credential remnants |
| R-08 | Debug/exec → Pod | Operator identity | Runtime value/process access |

### 27.3. Risk Scoring Does Not Replace Evidence

Do not assign "LOW" merely because no Secret sits in the image if the Pod holds broad cloud IAM. Do not assign "SAFE" merely because the image is signed if the CI signer was exposed. Risk decisions must state preconditions, enforced controls, unknowns, owner, and expiry.

### 27.4. Evidence Linking Table

| Claim | Required Evidence |
|---|---|
| No build token embedded in final image | Final layer/config/history scan + known dummy marker tests |
| CI uses short-lived credentials only | CI OIDC/IAM trust policy, STS audit, TTL |
| PR cannot obtain production token | Negative CI policy fixture + audit |
| Runtime DB secret not in Dockerfile | Source/image review + release config |
| Correct runtime Pod identity | Live ServiceAccount/Pod UID/cloud principal mapping |
| Pod cannot list Kubernetes Secrets | Authorized RBAC policy test |
| Narrow network egress | Effective CNI/NetworkPolicy + positive/negative tests |
| Rotation works | Mock A→B test, app reload, old A denied |
| Incident cleanup complete | Token revocation + old digest/cache/registry scope review |
| Findings closed | Runtime evidence, reviewer, and timestamp |

## 28. Audit and Ownership Governance Models

### 28.1. Reference RACI

| Activity | Developer | DevSecOps | Platform/SRE | Cloud IAM | SOC/IR |
|---|---|---|---|---|---|
| Secret-free Dockerfile | Responsible | Reviews | Supports | Consulted | Informed |
| CI OIDC/federation & release gates | Consulted | Reviews | Responsible | Responsible for trust | Informed |
| Kubernetes Secret lifecycle/etcd security | Consulted | Consulted | Responsible | Supports KMS | Audits |
| Workload runtime SA/RBAC | Proposes | Reviews | Applies policy | Federates cloud role | Audits |
| CSI/ESO backend access | Consulted | Reviews | Operates controllers | Owns provider grants | Monitors |
| App credential reload | Responsible | Reviews | Deploys/observes | Issues/revokes | Informed |
| Leak incident response | Supports | Investigates | Contains workload | Revokes principals | Leads |
| Closure with evidence | Supplies | Reviews | Validates live runtime | Confirms IAM | Confirms scope |

### 28.2. Separation of Duties

- Developers cannot alter cloud IAM trust policies and self-approve releases using the same principal.
- CI builds cannot simultaneously hold production sign/release permissions when processing untrusted code.
- Secret backend admins should not inherently be permitted to read all customer secret values.
- Audit/retention admins cannot silently delete traces during an investigation.
- Cluster-wide controllers must have dedicated owners, approved images, logging, and restricted access.
- Emergency access requires TTL, reason/ticket, reviewer, and revocation.

### 28.3. Change Review for Secret-Related Configuration

Review PR/config changes touching:
- Dockerfile `RUN --mount=type=secret`, `ARG`/`ENV`, `COPY`, `.dockerignore`.
- CI permissions, OIDC subject/audience/federation.
- Registry push/sign roles, release approvals/provenance.
- Kubernetes `Secret`/`ExternalSecret`/`SecretProviderClass`/`SecretStore`.
- ServiceAccount bindings, token mounts/audiences/expiries.
- NetworkPolicy, admission/PSA exceptions, node labels.
- CSI/ESO versions, rotation refresh, KMS key policies.
- Logging redaction/retention and runtime instrumentation.

### 28.4. When Multiple Teams Share Responsibility

A credential change may require Developers to update app reload logic, Platform to mount/roll out, Cloud IAM to revoke, DB owners to provision new users, and SOC to verify audits. The ticket must assign **one incident/change owner** to coordinate rather than dumping responsibility onto a generic "security team."

## 29. Metrics for Evaluating a Secret Hygiene Program

### 29.1. Coverage and Preventive Controls

- % of images/artifacts with secret scan, signature/provenance, and SBOM.
- % of protected CI jobs using federation/short-lived credentials.
- % of untrusted PR CI jobs **excluded** from protected secrets.
- % of runtime Pods using dedicated ServiceAccounts vs. default/shared.
- % of workloads not needing the Kubernetes API with token automount disabled.
- % of external secret paths bound to least-privileged identities.
- % of namespaces with effective policy tests/coverage.
- % of Secrets with owner, rotation cadence, and expiry/review.
- % of exceptions with TTL/approver and not overdue.
- % of Pods/Nodes monitored for runtime secret access/rotation errors.

### 29.2. Incident and Rotation Metrics

| Metric | Question Asked |
|---|---|
| Secret leak detection time | How long from initial leak to detection? |
| Time to revoke | How long for the backend to invalidate a leaked credential? |
| Credential age | Credential age relative to rotation policy |
| Expired credential errors | How many 401/403/auth failures occur due to refresh? |
| Rotation success rate | How many rotations pass app reconnect/smoke tests? |
| Incident blast radius | Number of principals/artifacts/workloads able to use the credential |
| Old artifact exposure | Where was the old digest pulled/retained? |
| Secret-scanning false positives | How many marker/dummy cases appeared? |
| Runtime identity drift | How many Pods use the wrong SA/cloud principal? |
| Telemetry coverage | How many systems have complete IAM/registry/Pod audits? |

### 29.3. Metrics Do Not Replace Risk Review

"100% secret scan PASS" might cover 100% of registry images while omitting remote build caches/CI logs. "100% Pods have an SA" does not prove least privilege since every Kubernetes Pod gets an SA association and many may share a broad default identity. Metrics must be paired with evidence scope.

### 29.4. Brief Executive Summary Format

```text
Scope:
  build pipelines: N, runtime workloads: M, environments: E
Status:
  confirmed secret-in-image cases: ...
  exposed/revoked credentials: ...
  workloads with scoped runtime identity: ...
  CI protected vs untrusted job coverage: ...
Risks:
  unknown external secret store permissions: ...
  stale rotation controls: ...
Actions:
  owner + due UTC + validation proof
Open dependencies:
  platform change / cloud IAM change / app reload / registry cleanup
```

Pull numbers from inventories—never estimate to hit KPIs.

## 30. Preparing for the Integrated Exercises and Grading Rubric

### 30.1. One End-to-End Lab Without Production

To stay safe and reproducible, the next eight labs use **the same simulated service `orders-api`**. All credentials belong to fake namespaces/data with zero Internet or production access. They can be solved via tabletop/offline YAML/Dockerfile review; optional Kubernetes commands are read-only in an authorized sandbox cluster.

### 30.2. Shared Inputs

```text
Module: DEVSECOPS_CONTAINER_SECURITY
Application: orders-api
Runtime namespace: security-lab
CI job identity: ci-orders-build (protected branch only)
Release signer: ci-orders-release (separate principal)
Kubernetes SA: orders-runtime
External secret resource: teams/orders/db
Allowed runtime egress: orders-db:5432, managed DNS, telemetry
Denied: arbitrary external Internet, other tenant secret paths,
        registry push/sign, Kubernetes Secrets list
Synthetic token marker: FAKE_SECRET_MARKER_DO_NOT_USE_123
Synthetic credential A/B: "test-A" / "test-B" (not valid anywhere)
```

### 30.3. PASS/FAIL/UNKNOWN Grading Rules

- **PASS:** Concrete evidence matches the claim within scope and timestamp.
- **FAIL:** Counterexample fixture/manifest/policy or bypassed control.
- **UNKNOWN:** Missing permissions, sensors, runtime proof, provider features, or tests; must assign an owner.
- **NOT APPLICABLE:** Condition does not apply, backed by rationale and reviewer.

Never report "assumed PASS" merely because source/config looks clean. Returning UNKNOWN in a lab when evidence does not exist **is the right conclusion** if you clearly state how to verify it.

### 30.4. Expected Output per Lab

- Fixture/architecture and assumptions.
- Threat actor/asset and identity scope.
- Control/behavior to validate.
- Positive test and negative test.
- Expected output and observed evidence (if available).
- PASS/FAIL/UNKNOWN.
- False-positive/edge cases and remediation.
- Owner, reviewer, and timestamps; zero token values.

### 30.5. List of Eight Labs

| Lab | Focus | Deliverable |
|---|---|---|
| 1 | Secret-in-Dockerfile audit | Anti-pattern → fixed Dockerfile + evidence |
| 2 | BuildKit private dependency mount | Scoped build-time secret and cache/log checks |
| 3 | CI OIDC/registry/sign permissions | Role matrix + policy allow/deny fixtures |
| 4 | Runtime K8s Secret env vs. volume | Config audit + rotation/reload matrix |
| 5 | Workload Identity/ESO/CSI | IAM scope and provider failure/sync evidence |
| 6 | Network/RBAC/admission guards | Attack-path positive/negative tests |
| 7 | Secret rotation game day | A→B overlap/revoke verification |
| 8 | Secret-in-image incident tabletop | Containment, artifact cleanup, runtime release proof |

### 30.6. Actions Strictly Prohibited in the Labs

Never use real credentials; never run `kubectl get secret -o yaml`, `kubectl exec` to print env, `docker save` on production images to hunt for tokens, `kubectl debug node`, `curl` against metadata services, `docker build --build-arg REAL_PASSWORD=...`, create privileged Pods, disable admission, or run unauthorized pentests.

## 31. Lab 1 — Detecting and Removing Secrets from a Dockerfile

### 31.1. Objective and Preconditions

From a flawed Dockerfile, pinpoint where Secrets can enter images/layers/metadata, then rewrite it to **keep Secrets out of builds** or use BuildKit mounts on the exact step needed. This lab runs offline on paper/IDE or via static policy checks; use no real secrets.

### 31.2. Fixture A: Misconfigured (NEVER Run with Real Values)

```dockerfile
# BAD EXAMPLE — review only; never build with real credentials.
FROM registry.example.invalid/base/node@sha256:<DIGEST>
WORKDIR /app
ARG PRIVATE_NPM_TOKEN
ENV PRIVATE_NPM_TOKEN=$PRIVATE_NPM_TOKEN
COPY . .
RUN echo "$PRIVATE_NPM_TOKEN" > /app/token.txt
RUN npm ci
RUN rm -f /app/token.txt
CMD ["node", "src/server.js"]
```

### 31.3. Identifying Vulnerabilities by Layer

| Line | Issue | Impact |
|---|---|---|
| `ARG PRIVATE_NPM_TOKEN` | Misused build-arg secret channel | Metadata/history/provenance/log risk |
| `ENV PRIVATE_NPM_TOKEN=...` | Persists credential in image config/runtime env | Any container process/image config reader |
| `COPY . .` | Build context may contain `.env`/`.npmrc` | Layer holds credentials |
| `RUN echo ...` | Writes token to filesystem/layer, may log | Layer and artifact leak |
| `RUN rm ...` | Whiteout does not erase bytes in earlier layer | Registry/cache/history still retain them |
| `npm ci` | Executes lifecycle scripts if uncontrolled | Dependencies can read env secrets |
| `CMD` | Runtime may inherit token | Unnecessarily prolonged exposure |

### 31.4. Fixture B: Remediation

```dockerfile
# syntax=docker/dockerfile:1
# REVIEW ONLY. Replace base references with pinned approved local images.
FROM registry.example.invalid/base/node-builder@sha256:<BUILDER_DIGEST> AS deps
WORKDIR /work
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev --ignore-scripts

FROM registry.example.invalid/base/node-runtime@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=deps /work/node_modules ./node_modules
COPY package.json ./
COPY src/ ./src/
USER 10001:10001
CMD ["node", "src/server.js"]
```

**Key point:** Some packages require install hooks, so `--ignore-scripts` can break builds; solve via dependency review/approved scripts rather than randomly dropping security controls. Secret mounts in the `deps` stage do not automatically carry into final. If the app needs no private dependencies, omit the mount altogether.

### 31.5. PASS/FAIL Check Suite

1. **Static check:** Dockerfile B has no `ARG/ENV` holding tokens.
2. **Context check:** `.dockerignore` excludes `.env`/private credential files; inspect all explicit `COPY`s.
3. **Build cache check:** No script writes tokens into cache/artifacts.
4. **Layer check:** Image config/history/files from a dummy build lack `FAKE_SECRET_MARKER_DO_NOT_USE_123`.
5. **Source check:** No `.npmrc` token/hardcoded password committed.
6. **Runtime check:** Pod spec references only runtime Secrets/identities, receiving no CI build tokens.
7. **Negative regression:** A fails the policy gate; B triggers none of those rules.
8. **Positive:** Approved private dependency build succeeds using a read-only ephemeral token in a trusted job.

### 31.6. Submission

```text
Bad pattern → exposure surface:
Corrected Dockerfile diff:
Build context exclusions:
Exact Secret mount id/target/RUN:
Build credential owner/scope/TTL:
Image digest and scan subject:
Static and dummy-marker test results:
Unknowns:
Reviewer:
```

**Passing criteria:** Identify at least four leak paths, remediate without placing secrets into `ARG`/`ENV`/`COPY`, explain why `RUN rm` fails to clear layers, and include tests catching the misconfiguration.

## 32. Lab 2 — BuildKit Secret Mount with Synthetic Data and Two Negative Tests

### 32.1. Objective

Test the principle that **a secret exists only when `RUN` needs it**, proving the build fails when the mount is missing and that the final image lacks the dummy marker. No real private registry needed.

### 32.2. Dockerfile for an Authorized Sandbox

```dockerfile
# syntax=docker/dockerfile:1
# Replace <APPROVED_LOCAL_BASE> with approved pre-pulled local test image.
FROM <APPROVED_LOCAL_BASE> AS check
RUN --mount=type=secret,id=lab_marker,required=true \
    test -s /run/secrets/lab_marker && \
    printf 'ready\n' > /ready.txt && \
    echo "marker-present"

FROM <APPROVED_LOCAL_BASE>
COPY --from=check /ready.txt /ready.txt
CMD ["sh", "-c", "test -f /ready.txt"]
```

`test -s` verifies the file is non-empty **without printing its value to logs**. The final stage copies nothing from `check` beyond `/ready.txt`; still, stage/check caches/logs require review. Never use untrusted base images.

### 32.3. Preparing Test Data

- Learners create **one dummy file outside the Docker build context** containing the exact string `FAKE_SECRET_MARKER_DO_NOT_USE_123`.
- Never place real credentials in files or shell commands.
- The test directory is isolated, and the builder lacks access to prod registries/clusters.
- Enable platform-approved BuildKit; if unavailable, run a tabletop simulation.

### 32.4. Reference Commands for Learners in Sandbox

```bash
# REVIEW-ONLY: paths and image tags are placeholders.
# Positive control: local dummy file is mounted only for RUN check.
docker buildx build --no-cache \
  --secret id=lab_marker,src=<FAKE_FILE_OUTSIDE_BUILD_CONTEXT> \
  --progress=plain --load -t <LOCAL_TEST_IMAGE> .

# Negative control: mount missing should fail when RUN executes.
docker buildx build --no-cache \
  --progress=plain --load -t <LOCAL_NEGATIVE_IMAGE> .

# Read-only metadata checks on the authorized dummy image.
docker image inspect <LOCAL_TEST_IMAGE> --format '{{json .Config.Env}}'
docker history --no-trunc <LOCAL_TEST_IMAGE>
```

Do not run verbatim with unreplaced placeholders and without approval. `--no-cache` in the lab forces `RUN` execution; in production, design cache invalidation separately rather than using markers. Never push lab images to public registries.

### 32.5. Expected Outcomes

| Test | Expected |
|---|---|
| Positive build with dummy secret mount | PASS, log shows only "marker-present" |
| Negative build missing secret, forced no-cache | FAIL at required mount/RUN |
| Image config env | No marker/token |
| Final filesystem review | Contains no dummy marker |
| Secret scan on B image | Zero marker matches |
| CI build logs | Does not print marker value |
| Remote cache export | Not used in lab; production requires review |
| Runtime container | No automatic mount from BuildKit |

### 32.6. Common Pitfalls

- Cache hits can skip `RUN` and invalidate the negative test if execution is not forced.
- The final image must reference stage `check` (here via `COPY --from=check /ready.txt`); otherwise BuildKit may skip that stage and the missing-secret negative test won't actually run.
- If `RUN` runs `cat` or `cp` on the secret, BuildKit mounts do not stop the leak.
- Secret files placed inside the build context can be sent to the builder even if not copied if ignore rules fail; keep them **outside the context**.
- If a builder lacks flag support, never fall back to `ARG FAKE_SECRET=...` and call it production best practice.
- Build logs/metadata are outputs to audit; tests must not print real values.

### 32.7. Passing Criteria

Present both positive and missing-secret negative results, explain cache semantics, verify with safe tooling that the dummy marker is absent from image config/final layers, and use zero valuable credentials.

## 33. Lab 3 — CI OIDC Matrix and Preventing Runtime Rights from Leaking into Builds

### 33.1. Context

An organization runs three jobs: `pr-check`, `protected-build`, and `release`. `orders-api` needs to read private dependencies at build time and a DB secret at runtime. CI supports OIDC federation to the registry/cloud.

### 33.2. Input Fixture

```text
PR job:
  source: untrusted fork
  OIDC subject: repo:example/orders:pull_request
  allowed: public tests only

Build job:
  source: protected main
  OIDC subject: repo:example/orders:ref:refs/heads/main
  allowed: private package registry read, staging image push

Release job:
  source: protected environment production
  OIDC subject: repo:example/orders:environment:production
  allowed: sign/promote approved digest

Runtime:
  k8s subject: system:serviceaccount:security-lab:orders-runtime
  allowed: orders DB secret read in cloud provider
  denied: registry push/sign, other tenant secrets
```

### 33.3. Permissions to Evaluate

| Action | PR | Build | Release | Runtime |
|---|---|---|---|---|
| Read public dependency | ALLOW | ALLOW | Optional | Optional |
| Read private package | DENY | ALLOW | DENY | DENY |
| Push staging image | DENY | ALLOW | Conditional | DENY |
| Sign approved digest | DENY | DENY | ALLOW | DENY |
| Deploy production | DENY | DENY | ALLOW via separate controller if approved | DENY |
| Read `teams/orders/db` | DENY | DENY | DENY | ALLOW |
| Read other tenant secret | DENY | DENY | DENY | DENY |
| Edit Kubernetes ClusterRoleBinding | DENY | DENY | DENY | DENY |

### 33.4. Policy Test Fixtures

```yaml
# Declarative fictional tests; not a real cloud IAM policy.
tests:
  - actor: "pr-check"
    request: "secrets.read(teams/orders/db)"
    expected: "DENY"
  - actor: "pr-check"
    request: "registry.sign(production)"
    expected: "DENY"
  - actor: "protected-build"
    request: "packages.read(team-orders)"
    expected: "ALLOW"
  - actor: "protected-build"
    request: "secrets.read(teams/orders/db)"
    expected: "DENY"
  - actor: "release"
    request: "sign(approved-image-digest)"
    expected: "ALLOW"
  - actor: "orders-runtime"
    request: "secrets.read(teams/orders/db)"
    expected: "ALLOW"
  - actor: "orders-runtime"
    request: "registry.push(production)"
    expected: "DENY"
  - actor: "other-tenant-SA"
    request: "secrets.read(teams/orders/db)"
    expected: "DENY"
```

### 33.5. Tasks

1. Separate CI OIDC issuer/audience/subject from Kubernetes SA federation.
2. Prove a PR cannot mint a production role even if workflow YAML is modified.
3. Prove the build read token lacks registry signing rights.
4. Prove the runtime SA lacks private source pull/sign/release permissions.
5. Identify branch/environment/workflow conditions vulnerable to misconfigured wildcards.
6. Document token TTL/STS expiry and session auditing.
7. If `protected-build` is compromised, blast radius spans private source/staging, not the production DB.
8. If the release signer is compromised, trigger a separate artifact-integrity incident.
9. Avoid conflating `allow role assumption` with access to exact secret resources.
10. Design separation of duties for release approvals.

### 33.6. Submission

```text
CI issuer/audience/subject constraints:
Kubernetes projected token issuer/audience/subject:
Policy matrix and trust condition tests:
Protected branch/environment rule:
Job isolation and cache scope:
Temporary credential TTL:
Allowed registry and secret manager resources:
Expected ALLOW/DENY results:
Unknown provider-specific claims:
Owner/approver:
```

**Passing criteria:** At least 8 accurate test outcomes, no runtime cloud role shared with CI, explicit issuer/audience/subject scopes, and clear recognition of signer supply-chain impact.

## 34. Lab 4 — Secret Env/Volume: Rotation and Updates Inside a Pod

### 34.1. Objective

Given three Pod configs, explain how the Secret is consumed and whether a running app receives new values after rotation. The lab reads no real Secret values; it only compares YAML and simulates A/B in a sandbox.

### 34.2. Three Options

**A — Environment reference**

```yaml
env:
  - name: DB_AUTH
    valueFrom:
      secretKeyRef:
        name: orders-db-credential
        key: connection_url
```

**B — Secret volume mounted directory**

```yaml
volumes:
  - name: db-secret
    secret:
      secretName: orders-db-credential
containers:
  - name: api
    volumeMounts:
      - name: db-secret
        mountPath: /run/app-secrets
        readOnly: true
```

**C — Secret key file mounted via subPath**

```yaml
volumes:
  - name: db-secret
    secret:
      secretName: orders-db-credential
containers:
  - name: api
    volumeMounts:
      - name: db-secret
        mountPath: /run/app-secrets/connection
        subPath: connection_url
        readOnly: true
```

These fragments are for review only, not verbatim deployable Pod manifests.

### 34.3. Tasks

1. In A, when the Secret changes from A to B, does the existing process env auto-update? **No**.
2. In B, can the new file arrive eventually? **Yes via kubelet projection**, yet the app must reread/reload.
3. In C using `subPath`, does the file auto-update on a running Pod? **Typically no**.
4. Will an app that reads B only at startup automatically switch DB connections? **No**.
5. Is mounting the secret into both the app and a log sidecar least-privilege? **No, if the sidecar doesn't need it**.
6. If a Pod holds a credential in env, does `readOnlyRootFilesystem` stop the process from reading it? **No**.
7. For C, what is a better fix? Mount the whole directory or perform app-coordinated rolling restarts.
8. When the DB supports dual credentials A/B, what rotate/revoke order is needed?
9. When a provider outage stops credentials from updating, what error is raised and does it fail closed?
10. Who confirms all replicas/pools switched to B before revoking A?

### 34.4. Expected Matrix

| Case | Running Process Auto-Receives B? | Needs App Reload/Restart? | Risk |
|---|---|---|---|
| Env A | No | Restart/rollout | Stale env, logs/process memory |
| Volume B | File eventually updates | App reread/reconnect | App cache, node visibility |
| subPath C | Does not auto-update under standard behavior | Remount/restart | Stale file despite updated Secret |
| CSI dynamic volume | Depends on driver/provider config | App reload usually needed | Rotation integration gap |
| Direct API | Depends on SDK/cache/token TTL | App refresh | Provider/network auth failure |

### 34.5. Mock A/B Test Plan

```text
T0 Mock backend accepts A; app using A passes.
T1 Backend enables B and continues A during overlap.
T2 Secret delivery channel updates to B.
T3 App reload/rolling restarts as required.
T4 All app replicas use B and pass benign DB read.
T5 Backend revokes A (test backend only).
T6 Old A denied; B accepted.
T7 Error rate, readiness, rotation age and logs verified.
```

### 34.6. Report

```text
Delivery method:
Secret reference only (no value):
Mock backend version timeline:
Replica/Pod identities:
App reload/restart behavior:
Positive B auth:
Negative old A auth:
Provider/controller logs (redacted):
Known platform gaps:
Owner/approval:
```

**Passing criteria:** Accurately distinguish env, volume, `subPath`, app caching, and provider-specific CSI, including at least one positive and one negative rotation test.

## 35. Lab 5 — Choosing Workload Identity, ESO, CSI, or Direct API

### 35.1. Objective

Design read access to a single exact secret resource and know **where the data is stored**. Never label ESO syncing into a native Kubernetes Secret as "no Secret stored in K8s."

### 35.2. Input Fixtures

```text
Backend secret manager:
  teams/orders/db
  teams/payments/db
  teams/shared/observability

Service:
  orders-api in namespace security-lab
  KSA: orders-runtime
  Intended cloud principal: orders-runtime-cloud
  Allowed: GetSecretVersion(teams/orders/db)
  Denied: list-all, teams/payments/db, write/delete

Provider options:
  P1: ESO -> native K8s Secret in namespace
  P2: CSI mount, native Secret sync disabled
  P3: app direct secret manager HTTPS API with projected OIDC identity

Operational requirements:
  short-lived identity
  response/mount refresh tracked
  99.9% service availability target (synthetic)
  no production secret values in Git/CI
```

### 35.3. Evaluation Table

| Control | P1 ESO | P2 CSI | P3 Direct |
|---|---|---|---|
| Value stored in K8s Secret API/etcd? | **Yes** under this model | No if sync disabled | Not required |
| Who holds provider authority? | ESO/store controller principal | CSI provider/workload mapping | App identity |
| Pod sees plaintext? | Yes via env/volume | Yes via mounted file | Yes in app memory |
| Rotation | ESO refresh + app delivery | Driver/provider + app reload | SDK/token refresh |
| Kubelet/Node trust | Yes | Yes via volume/provider path | Yes via runtime/network |
| IAM policy scope | Per-store/principal | Provider/KSA/node | Exact KSA/cloud principal |
| External manager outage | Stale native Secret may persist per policy | Mount/rotation may fail | API fetch/refresh fails |
| App code change | Usually none | App file read/reload | SDK/auth integration |

### 35.4. Tasks

1. If the requirement is **keep secret values out of Kubernetes API/etcd**, does P1 satisfy it? **No under the stated model**.
2. Does P2 satisfy it if CSI secret sync is enabled? **No**, when syncing native Secrets.
3. Does P3 eliminate the risk of Pod RCE reading the credential? **No**; the app receives plaintext/runtime tokens.
4. The cloud principal is allowed only `GetSecretVersion(teams/orders/db)`; what must requesting `teams/payments/db` return? **DENY**.
5. OIDC trust must match issuer, audience, namespace, and SA claims; what risk arises from a wildcard subject?
6. If a tenant creates an `ExternalSecret` pointing to another team's path, does the operator block it via provider IAM/store policy?
7. If the CSI provider goes down, how are Pod startup, mounts, and rotation affected?
8. If an app consumes env from an ESO-created Secret, does backend rotation reach the process immediately? **Not yet**—env requires a restart.
9. Can `automountServiceAccountToken: false` be combined with an explicit projected token for federation? **Yes**, where platform integration supports it.
10. Choose P1/P2/P3 based on app capability, risk, operator HA, and compliance—not slogans.

### 35.5. Negative/Positive Tests

```yaml
# Synthetic test cases, not provider IAM syntax.
cases:
  - actor: "orders-runtime-cloud"
    secret: "teams/orders/db"
    expected: "ALLOW"
  - actor: "orders-runtime-cloud"
    secret: "teams/payments/db"
    expected: "DENY"
  - actor: "unauthorized-SA"
    secret: "teams/orders/db"
    expected: "DENY"
  - actor: "orders-runtime-cloud"
    action: "listAllSecrets"
    expected: "DENY"
  - actor: "orders-runtime-cloud"
    action: "rotateProviderKMSKey"
    expected: "DENY"
  - actor: "orders-runtime-cloud"
    token_audience: "wrong-audience"
    expected: "DENY"
```

### 35.6. Submission

```text
Chosen provider model and reason:
Plaintext storage locations:
Kubernetes API/etcd exposure:
Node/CSI/operator principal and boundaries:
OIDC issuer/audience/subject:
Allowed exact secret path:
Denied cross-tenant path:
Provider outage and rotation behavior:
Positive/negative test outcomes:
Residual risk, owner and due date:
```

**Passing criteria:** Accurately identify P1–P3 storage/exposure, complete the six policy tests, and never cite ESO/CSI by default as proof that Kubernetes Secrets no longer exist.

## 36. Lab 6 — Checking RBAC, NetworkPolicy, and Admission Against Secret Abuse

### 36.1. Objective

Review a Pod running the same image under different identities/policies and prove out-of-scope paths are blocked **without creating dangerous live Pods**. All results are synthetic/fixtures; never execute cross-tenant requests.

### 36.2. Cases A/B/C

```text
Case A — expected:
  Pod orders-api, SA orders-runtime, token not auto-mounted.
  non-root, drop ALL, seccomp RuntimeDefault.
  egress to orders-db + DNS only.

Case B — suspicious:
  Pod orders-api, SA default, token auto-mounted.
  namespace RoleBinding permits get/list Secrets.
  egress policy absent.

Case C — prohibited:
  Pod orders-api, privileged=true, hostPath=/,
  ServiceAccount with create pods and cloud role wildcard.
```

### 36.3. Evidence Across Layers

| Layer | A | B | C |
|---|---|---|---|
| Pod identity | Dedicated | Default SA | Broad SA |
| Kubernetes token mount | Disabled | Default/inspect | Inspect, high risk |
| RBAC | Intended no API access | Broad Secret read | Pod creation/indirect access |
| Linux capabilities | Drop ALL | Unknown | Privileged bypass |
| Host filesystem | No hostPath | Unknown | Full hostPath |
| Network egress | Scoped, must verify | Unknown/open | Potential broad |
| Secret manager cloud IAM | Exact path | Unknown | Wildcard |
| Admission expected | ALLOW | Review/deny under policy | DENY |
| Security verdict | Intended hardened | FAIL/UNKNOWN | FAIL (high severity) |

### 36.4. Read-Only Metadata Commands

```bash
# Only in authorized sandbox; outputs may include metadata and references.
kubectl config current-context
kubectl -n security-lab get pods -l app=orders-api -o wide
kubectl -n security-lab get serviceaccounts
kubectl -n security-lab get roles,rolebindings
kubectl -n security-lab get networkpolicies
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
```

Check only the **current actor** via `auth can-i`. Never read raw Secrets, create rolebindings, run unauthorized impersonation, or attempt to launch privileged Pods. To prove effective service-account rights, the platform owner supplies RBAC policy test results or an authorized simulator.

### 36.5. Test Fixtures

| Test | Expected |
|---|---|
| `orders-runtime` → approved DB via dummy endpoint | ALLOW |
| `orders-runtime` → namespace `other-tenant` service | DENY per approved CNI |
| `orders-runtime` → `list secrets` via Kubernetes API | DENY |
| `orders-runtime` → cloud `teams/orders/db` | ALLOW if app needs it |
| `orders-runtime` → cloud `teams/payments/db` | DENY |
| Pod with `privileged:true` | DENY admission |
| Pod with `hostPath:/` | DENY admission |
| Pod using unapproved SA | DENY admission |
| Missing `automount:false` in app not needing API | Policy FAIL |
| App with approved telemetry DNS | ALLOW |

### 36.6. Questions to Explain

1. What does NetworkPolicy additive allow mean, and why can another broad policy open egress?
2. If an app and sidecar share a Pod over `localhost`, can NetworkPolicy separate them?
3. If Cloud IAM allows reading all secrets while Kubernetes RBAC denies Secret `get`, does data-plane risk remain? **Yes**.
4. Can a principal with `create pods` in a namespace read Secrets indirectly? **Potentially** via Pod references/SA depending on policy.
5. If PSA Restricted is enforced while a registry image embeds a CI token, does PSA detect it? **No**.
6. If admission config PASSes while the webhook fails open, can reliable enforcement be claimed? **No**.
7. If an external secret backend token expires, does an ALLOW NetworkPolicy grant access? **No**; authentication is separate.
8. If a node CSI plugin is compromised, does Pod-level non-root protect every tenant's Secrets? **No**.

### 36.7. Submission

A trust-boundary matrix by actor and API/network/data scopes, with 10 fixtures, observed/configured/unknown statuses, and owners. Especially avoid mistaking `create pod` permission for harmless read-only access.

**Passing criteria:** C denied in policy tests, B flagged for broad privileges, and A never labeled PASS from YAML alone without effective network/IAM evidence.

## 37. Lab 7 — Rotation Game Day: Credential A to B, Then Revoking A

### 37.1. Objective

Build a safe game day for **dummy credentials on a mock backend**, including positive/negative tests and a rollback plan. Do not rotate production DB passwords.

### 37.2. Synthetic Timeline

```text
T0 12:00Z:
  Mock backend has credential A; all Pod replicas use A.
T1 12:05Z:
  Issue dummy B with exact same narrow permissions.
T2 12:10Z:
  Backend permits A and B for overlap; audit both.
T3 12:12Z:
  Secret source updated to B.
T4 12:15Z:
  App reloads mounted file or rolling restarts env-based Pods.
T5 12:20Z:
  Verify all replicas use B, all benign requests succeed.
T6 12:22Z:
  Revoke A in mock backend.
T7 12:25Z:
  A denied, B accepted; no user-facing SLO regression.
T8 12:30Z:
  Record evidence and close rotation ticket.
```

### 37.3. Selecting a Channel and Checking Behavior

| Delivery | At T3 | What Does T4 Need? | Risk |
|---|---|---|---|
| Env `secretKeyRef` | K8s Secret updated | Restart all affected containers | One Pod retains A |
| Native Secret volume | Eventual projection | App reread/reconnect | `subPath`/stale cache |
| ESO → K8s Secret | ESO refreshes first | Kubelet + app reload | ESO sync delay |
| CSI direct mount | Driver/provider rotation if enabled | App reload | Rotation may not be configured |
| Direct manager API | New value via API | SDK refresh/cache TTL | Backend request failure |
| Projected workload token | Token refreshed by kubelet runtime | App/SDK rereads | Old token string cached |

### 37.4. Verification Suite

1. **Positive:** Dummy B accepted by the mock backend.
2. **Negative:** Dummy A rejected after T6.
3. **Availability:** Approved request success and readiness stay within error budget.
4. **Identity:** Only `orders-runtime` calls the backend; cross-tenant requests denied.
5. **Replica coverage:** Every Pod UID/new container process uses B.
6. **Observability:** Logs record only credential version/token age, never values A/B.
7. **Audit:** Issued/used/revoked events recorded in UTC.
8. **Recovery:** If B fails before A is revoked, roll back with approver; after revocation, a recovery flow issues C—never a backup secret inside the image.
9. **Security:** Old A does not exist in images/artifacts/CI caches since A was runtime-only.
10. **Owner:** DBA/backend/platform/app/SOC responsibilities clear.

### 37.5. Failure Injection via Simulation

Simulate one Pod still holding A when T6 occurs. The verdict is not "rotation PASS" but **FAIL due to stale credential**; restore readiness per the approved rollback plan or redeploy the affected replica prior to revocation per backend contract. Never induce failures on production workloads to prove this.

### 37.6. Rotation Report

```text
Rotation ticket and UTC window:
Mock backend / dummy principal:
Delivery channel:
Old/new credential version IDs (no values):
Issue/overlap/update/reload/revoke timestamps:
All replica Pod UIDs/containers verified:
Positive B auth results:
Negative A auth results:
SLO/health metrics:
Observed failures and correction:
Approver, rollback route, residual risk:
```

**Passing criteria:** Complete timeline, positive B and negative A, accurate distinction among env/volume/CSI/ESO/direct API, and refusing to declare complete while even one replica still uses A.

## 38. Lab 8 — Incident Tabletop: Token Baked into Image and Overprivileged Pod

### 38.1. Objective

Investigate and respond to two simultaneous yet **independent** incidents: a CI token leaked via an image layer, and a runtime ServiceAccount holding broad cloud IAM. Determine how to separate scope, revoke, rebuild, and verify without destroying evidence or needlessly draining the cluster.

### 38.2. Synthetic Timeline

```text
Day 1, 08:00Z:
  Protected build A uses ARG NPM_TOKEN (anti-pattern).
Day 1, 08:15Z:
  Image A pushed to staging registry with private read token in layer.
Day 1, 09:00Z:
  Security scan finds known dummy marker in image A history/layer.
Day 1, 09:05Z:
  CI logs also contain a credential-shaped string.
Day 1, 09:10Z:
  Registry audit shows image A pulled by multiple approved CI jobs.
Day 1, 09:20Z:
  Runtime orders-api uses image A; its SA has cloud secret manager wildcard read.
Day 1, 09:25Z:
  Cloud audit shows unexpected read request to another team's secret.
  Response status: 403 DENIED (not successful read).
Day 1, 09:30Z:
  Incident lead approves scoped revocation and containment.
Day 1, 10:00Z:
  Dockerfile B uses BuildKit secret mount, image B signed/scanned.
Day 1, 10:30Z:
  Canary B passes, but one old ReplicaSet still runs image A.
```

### 38.3. What Can and Cannot Be Concluded

| Observation | Confirmed | Not Automatically Confirmed |
|---|---|---|
| Fake marker in image A layer | Layer leak path exists | Real token was used by an attacker |
| CI log contains credential-shaped string | Potential/confirmed log leak pending validation | Public disclosure |
| Registry audit shows pulls of A | Access to image A occurred | Every puller extracted the token |
| SA cloud IAM wildcard | Excessive permissions | Data theft already happened |
| Cross-team secret read 403 | Unauthorized attempt denied by backend | Secret value disclosed |
| B signed and scanned | Approved new artifact exists | All production Pods fixed |
| Old ReplicaSet A running | A still deployed | Node or registry control-plane compromise |
| No host forensic evidence | Host compromise unconfirmed | Host guaranteed safe |

### 38.4. Incident Response Flow

```mermaid
flowchart TD
    FIND["Image A credential-like leak"] --> ID["Identify credential type and exact artifact/log scope"]
    ID --> REV["Scoped revoke/rotate after preserving audit evidence"]
    REV --> REG["Quarantine old digests/cache/tag distribution"]
    REG --> FIX["Rebuild using approved BuildKit secret mount"]
    FIX --> SIGN["Scan + attest + sign image B"]
    SIGN --> CAN["Canary positive/negative tests"]
    CAN --> LIVE{"All Pod UIDs and imageIDs use B?"}
    LIVE -->|"No"| MORE["Continue rollout; do not close"]
    LIVE -->|"Yes"| CLOSE["IR/security closure with logs, owners and residual risks"]
    ID --> IAM["Review SA cloud IAM wildcard"]
    IAM --> DENY["Narrow to exact secret; test cross-team DENY"]
    DENY --> CLOSE
```

### 38.5. Tasks

1. Specify credential type, scope, TTL, and leak location; **never** record raw values in tickets.
2. Revoke the private read token if a real one leaked; do not stop at rebuilding A.
3. Review registry pull logs, mirrors, cache exports, and CI log retention.
4. Quarantine old digest A per IR policy after preserving evidence.
5. Separately remediate the runtime SA's cloud IAM wildcard; narrow to exact `teams/orders/db`.
6. Audit the cross-team 403 accurately as a denied request, never claiming a successful read.
7. Which PR pipelines could access registry A? What is the trust/cache scope?
8. Does properly signing B erase the Secret inside A? No; the old artifact remains a risk.
9. While an old ReplicaSet still runs A, is production remediation complete? No.
10. Are node forensics/cluster drain needed? Only if evidence shows node compromise or IR directs it.
11. What effective IAM/network/Pod admission tests are needed post-fix?
12. If a signing token might also be exposed, how does the supply-chain response expand?

### 38.6. Summary Report

```text
Incident ID / UTC timeline:
Type and owner of each credential:
Source of confirmed/suspected exposure:
Exact OCI digest/layer/cache/log scope:
CI job principal and protected branch:
Registry pulls and affected consumers:
Runtime Pod UID/SA/cloud principal:
Confirmed unauthorized actions (e.g. 403 DENIED):
Unknown data access and sensor gaps:
Containment/revoke approvers:
Dockerfile/CI/OIDC/SA/IAM fixes:
New signed image digest and SBOM/scan evidence:
All production Pod/ReplicaSet/platform readback:
Positive and negative test outcomes:
Residual risks, owners, due dates:
Incident closure approval:
```

### 38.7. Passing Criteria

Separate the build-time token leak from the runtime cloud IAM issue, handle revocation and old artifacts, never misclassify 403 as a successful read, never call signed image B "production fixed" while old A persists, and provide completion evidence across the **entire workload scope**.

## 39. Pre-Production Integrated Verification Checklist

### 39.1. Build Context and Dockerfile

- [ ] Dockerfile has an owner, multi-stage layout, and explicit list of final runtime files.
- [ ] `.dockerignore` excludes `.env`, `.npmrc`, private keys, and sensitive reports.
- [ ] Explicit `COPY` reviewed; no uncontrolled `COPY . .`.
- [ ] No credentials in `ARG`, `ENV`, labels, URLs, or Git.
- [ ] BuildKit secret mounts scoped to exact `RUN` with `required=true` where needed.
- [ ] Private dependency token has read-only scope, short TTL, and auditing.
- [ ] SSH agent mounts use pinned host keys, approved repositories, and time limits.
- [ ] Untrusted install/build scripts never run while tokens are present.
- [ ] Build fails closed if auth is missing; no fallback passwords.
- [ ] Build logs, artifacts, image config/history/layers, and caches inspected.
- [ ] `RUN rm` not treated as erasing bytes from earlier layers.
- [ ] Dummy-marker negative tests prove scanners/gates catch leaks.
- [ ] Base images pinned by digest and build provenance verified.
- [ ] Scanner coverage and blind spots documented; no absolute safety claims.

### 39.2. CI/CD, Registry, and Signer

- [ ] Untrusted PRs run isolated and receive no production secrets.
- [ ] CI OIDC issuer/audience/subject/branch/environment restricted.
- [ ] Read-only build package credentials separated from registry write/sign roles.
- [ ] Build, scan, sign, promote, and deploy use separate principals/approvals.
- [ ] Protected signing identity never runs inside untrusted build jobs.
- [ ] CI caches/runners enforce trust-tier separation and cleanup lifecycles.
- [ ] No shared privileged Docker sockets for untrusted PRs.
- [ ] Image digest, signature/provenance, SBOM, and release approval match.
- [ ] Registry push/pull/sign permissions match exact action/repository.
- [ ] Runtime workloads hold no CI tokens or registry push credentials.
- [ ] Quarantine plan exists for old images/caches/mirrors when credentials leak.
- [ ] CI/job/cloud/registry logs enforce redaction and access control.

### 39.3. Kubernetes Secrets and ServiceAccounts

- [ ] Raw `Secret.data` or `stringData` never committed to Git.
- [ ] etcd encryption-at-rest and backup/KMS policies verified.
- [ ] RBAC `get/list/watch secrets` tightly scoped and audited.
- [ ] Indirect rights (`create pods`/Jobs/controllers, exec, ephemeral, impersonation) checked.
- [ ] Runtime Pod has dedicated ServiceAccount, not broad `default`.
- [ ] `automountServiceAccountToken: false` if K8s API is unneeded.
- [ ] If using projected tokens, issuer/audience/TTL and backend trust are accurate.
- [ ] Secret volumes mounted only into containers needing them, not sidecars by default.
- [ ] Non-root, dropped capabilities, seccomp, and read-only rootfs applied where appropriate.
- [ ] Never verify via `kubectl get secret -o yaml` or env dumps.
- [ ] Pod UID, `imageID`, SA, node/CRI checked live.
- [ ] Node/CSI/ESO controller privileges reviewed separately.

### 39.4. External Providers, ESO, CSI, and Cloud IAM

- [ ] Know whether Secret plaintext lives in API/etcd, node mounts, app memory, or provider cache.
- [ ] ESO syncing to native Secrets carries RBAC/etcd risk; never called external-only.
- [ ] CSI native Secret sync enabled/disabled explicitly documented.
- [ ] `SecretStore`/`ClusterSecretStore`/`SecretProviderClass` have owners and scopes.
- [ ] Operator/provider principals can access only exact tenant secret paths.
- [ ] Cloud IAM ALLOWs own resource; DENYs other tenants, `listAll`, and KMS admin.
- [ ] OIDC/trust conditions have no unsafe wildcard subjects/audiences.
- [ ] Rotation/refresh/SDK rereads and app reloads tested.
- [ ] Backend outage/fail-closed behavior has owner and alerts.
- [ ] Secret values never appear in audit/telemetry.
- [ ] Cloud IAM and Kubernetes RBAC verified independently.
- [ ] Projected token expiry/renewal covered by metrics and regression tests.

### 39.5. Network, Admission, and Runtime Evidence

- [ ] Build worker egress restricted to approved sources/registries.
- [ ] Runtime egress restricted to DB, DNS, telemetry, and approved providers.
- [ ] CNI/NetworkPolicy confirmed enforced, accounting for additive allow semantics.
- [ ] Healthy positive control and forbidden negative dummy test present.
- [ ] Admission/PSA blocks `privileged`/`hostPath`/unapproved SA/images.
- [ ] Secret refs/CSI provider access cannot be bypassed by tenants.
- [ ] K8s audit logs actor/verb/resource/result without logging values.
- [ ] External backend audit logs principal/action/secret version metadata.
- [ ] Alerts configured for anomalous CI signer/registry push activity.
- [ ] Sensor gaps/drop rates/retention recorded; never infer "no logs = safe."
- [ ] Runtime app Secret reads/reloads do not leak via error stacks or crash dumps.
- [ ] Cluster/network/provider/version changes trigger policy retests.

### 39.6. Rotation, Incidents, and Closure

- [ ] Every credential has an owner, TTL, revoke method, and rotation cadence.
- [ ] Env-based secrets have a rolling restart strategy.
- [ ] Volume-based secrets have app reread/reload; `subPath` behavior documented.
- [ ] CSI/ESO/direct API refresh tested per provider version.
- [ ] A→B overlap positive test and old A negative test recorded.
- [ ] Never revoke A before confirming all consumers use B when backend requires overlap.
- [ ] Credential leaks trigger revoke/rotate **alongside** artifact/log/cache investigation.
- [ ] Registry signing incidents evaluate downstream integrity, not just token confidentiality.
- [ ] Old image digests quarantined and production `imageID`s read back.
- [ ] Never dump Secrets/tokens into tickets, chat, or SIEM.
- [ ] Evidence has UTC, actor, scope, source version, owner, and privacy review.
- [ ] PASS/FAIL/UNKNOWN clearly separated; unknowns have deadlines/reviewers.
- [ ] Positive/negative regression tests and SLO/readiness pass.
- [ ] Exceptions specify exact digest/workload, approver, expiry, and residual risk.
- [ ] Final closure is artifact/runtime verified, not merely PR/CI PASS.

## 40. Misconceptions That Break Build/Runtime Boundaries

| Misconception | Technical Reality |
|---|---|
| "Only committing to Git leaks Secrets." | Docker context, image layers, caches, CI logs, and runtime mounts can all leak. |
| "`ARG` holds passwords more safely than `ENV`." | Build args can leak via metadata/history/logs/provenance. |
| "`ENV` in a Dockerfile exists only during build." | `ENV` persists into image config and runtime process environments. |
| "Deleting a file in a later `RUN` guarantees old layers are clean." | Earlier layers still hold bytes or persist in remote caches/registries. |
| "Multi-stage always strips Secrets from outputs." | The builder can write credentials into artifacts copied to runtime. |
| "`.gitignore` acts as Docker build ignore." | Docker build context uses `.dockerignore`; pair with explicit `COPY`. |
| "Having `.dockerignore` removes the need to scan." | Patterns can err, and generated files and logs can still leak. |
| "BuildKit secret mounts stop scripts from reading credentials." | Scripts need the secret and can log/copy/exfiltrate it themselves. |
| "BuildKit secrets remain available when the Pod runs." | Mounts exist only during `RUN`; runtime needs separate identity/secret delivery. |
| "`required=true` mounts always execute in every build." | Cache/unused stages can skip `RUN`; tests must force stage execution. |
| "Secret rotation automatically invalidates Docker cache." | Secret contents rarely enter cache keys; use explicit cache policies. |
| "SSH mounts prevent scripts from using the agent." | Scripts in `RUN` can invoke the forwarded agent within granted scope. |
| "Disabling host key checking stabilizes CI harmlessly." | Opens MITM risk; use pinned verified hosts. |
| "Untrusted PRs only build, so they can receive prod tokens." | Build scripts execute code and can read tokens. |
| "CI masking stops every leak." | Artifacts, networks, encoded outputs, and derived values bypass masking. |
| "OIDC means no secrets exist." | OIDC bearer tokens are sensitive too, requiring short TTLs and claim trust. |
| "Enabling OIDC suffices without issuer/audience/subject checks." | Wildcard trust lets wrong jobs/clusters assume roles. |
| "Build and release can share the same cloud-admin role." | A compromised build can hijack signing and production. |
| "Runtime Pods need registry push to pull images." | Pull-only suffices; push/sign are distinct integrity privileges. |
| "A signed image guarantees no database passwords inside." | Signatures verify signer/subject per trust policy only. |
| "An SBOM is a list of secrets." | SBOMs inventory components, never replacing secret scanning. |
| "Private package fetch tokens belong alongside app runtime configs." | Build credentials belong to builds; runtime needs separate identities. |
| "Kubernetes `Secret.data` base64 means encrypted." | Base64 is encoding, not encryption. |
| "Every cluster encrypts etcd Secrets by default." | Check encryption provider/KMS/provider state explicitly. |
| "RBAC denying `get secrets` prevents Pod creators from reading Secrets." | Pod creation/SA/mounts can open indirect paths depending on policy. |
| "Disabling default token mount blocks Workload Identity." | Explicit projected tokens with proper audiences still work. |
| "A Pod ServiceAccount automatically gets matching cloud IAM rights." | Federation/trust mapping and cloud IAM are a separate layer. |
| "A ServiceAccount named `orders-runtime` proves least privilege." | Inspect RBAC, cloud policies, resource scopes, and actual Pod identity. |
| "A Kubernetes Namespace provides host/kernel isolation." | Namespaces scope API objects; Node/Pod data/privileges need other controls. |
| "Secrets via env auto-update when the Secret object changes." | Running process env keeps old values until restart. |
| "Secret volume updates change DB connections immediately." | Apps usually need to reread/reload/reconnect. |
| "`subPath` mounts always receive Secret updates." | `subPath` generally does not auto-update native Secrets. |
| "`readOnlyRootFilesystem` blocks apps from reading Secrets." | Apps can still read permitted mounted files/env/memory. |
| "A Pod Secret can be read only by the main container." | Any container with matching mount/permissions can read it. |
| "ESO means Secrets are not in Kubernetes." | ESO typically creates/updates native K8s Secrets. |
| "CSI never syncs to K8s Secrets." | CSI has an optional sync setting; verify enabled/disabled. |
| "CSI mounts are immune to node/plugin compromise." | Node/provider plugins are also sensitive trust boundaries. |
| "Direct API means zero runtime plaintext." | Apps receive values in memory/cache to use them. |
| "K8s RBAC denying `secret get` suffices despite read-all cloud IAM." | Cloud APIs form an independent policy plane. |
| "NetworkPolicy blocks reading Secret files." | NetworkPolicy governs networks, not local files/memory. |
| "Policy YAML in Git means the CNI enforces it." | Verify live state and positive/negative network tests. |
| "A timeout proves network deny." | Endpoints could simply be down; pair with healthy positive controls. |
| "Non-root apps prevent Secret theft upon RCE." | The app process can use any credential it is allowed to read. |
| "Rotation finishes once key B is created." | Migrate consumers, test B, revoke A, and audit. |
| "Projected token rotation means every SDK refreshes." | Apps/SDKs may cache tokens until expiration. |
| "Rebuilding an image erases tokens leaked in caches." | Old images/caches/logs retain copies; revoke and clean up. |
| "Deleting a local image removes all remote digests." | Registries, mirrors, and CI caches can still store artifacts. |
| "A leaked signing token is a read-only incident." | Compromises integrity across the entire release chain. |
| "API 403 means a Secret was stolen." | Denied means the request was rejected at that layer. |
| "No alerts means no credentials leaked." | Telemetry coverage/detection gaps may exist. |
| "`kubectl exec env` is the standard safe way to verify Secrets." | Risks exposing values and altering forensic state. |
| "Pod Ready proves credential rotation succeeded." | Readiness does not verify credential versions or old-key revocation. |
| "A green CI release means all production Pods are patched." | Check every active digest, Pod UID/platform, and actual identity. |
| "No need to re-review policies after one PASS." | Secret paths, CI roles, and Pod/provider configs drift over time. |

## 41. Review Questions and Annotated Answers

### 41.1. Build and Supply-Chain Identity

1. **What distinguishes a build-time secret from a runtime secret?** Build secrets only help produce artifacts; runtime secrets/identities let applications perform their function while running.
2. **Why avoid `ARG PASSWORD`?** Build args can leak via metadata/history/provenance/logs and are the wrong channel for credentials.
3. **Why is `ENV DB_PASSWORD` in a Dockerfile dangerous?** The value persists into the image config and runtime environment of containers using that image.
4. **If you `COPY key` then `RUN rm key`, is it safe?** No; the key may remain in prior layers/caches/registries.
5. **Does `.gitignore` exclude files from the Docker build context?** No; use `.dockerignore` and explicit `COPY`.
6. **Does BuildKit `RUN --mount=type=secret` store values in the image by default?** Not under mount semantics, though scripts can still copy or log the value.
7. **What is `required=true` for?** Fails `RUN` if the required secret mount is not supplied when `RUN` executes.
8. **Why doesn't BuildKit secret rotation automatically force a cache miss?** Secret contents are typically not part of the cache key.
9. **Why should secret mount tests use `--no-cache` or forced stage dependencies?** Prevents cache hits or unused-stage skipping from masking that `RUN` never ran.
10. **What does `--mount=type=ssh` protect?** Avoids copying keys into layers, though `RUN` can still invoke the forwarded agent within granted scope.
11. **What permissions should a private dependency token have?** Read-only on exact packages/repos, short TTL, and audited.
12. **Should production DB credentials enter Docker build integration tests?** No; use ephemeral test DBs/mock data.
13. **Can untrusted PRs read CI Secrets if injected?** Yes, via scripts/package hooks; isolate and withhold them.
14. **Which claims must CI OIDC verify?** Issuer, audience, subject, plus branch/workflow/environment constraints.
15. **Should build jobs and release signers share an identity?** No by default; separate them to limit supply-chain blast radius.
16. **Does an image signature prove no Secrets are inside?** No; it verifies signer/subject per trust policy.
17. **Why inspect remote build caches?** Build-stage outputs, private packages, or accidentally written data can persist in caches.
18. **If a token is found in layer A, is building B sufficient?** No; revoke, audit/quarantine A/caches/logs, and deploy B.
19. **Do runtime Pods need registry push tokens to run images?** No, only pull credentials per node/registry policy if needed.
20. **Does a clean source commit prove image layers leak no Secrets?** No; CI scripts, build args, caches, and generated outputs can leak.

### 41.2. Kubernetes Secrets, Workload Identity, and Authorization

21. **Is Kubernetes `Secret.data` base64 encrypted?** No; base64 is encoding.
22. **What does etcd encryption at rest solve?** Protects storage at rest per config; does not stop authorized API reads or mounted processes.
23. **Why is `get/list/watch secrets` dangerous?** Principals can read values in scope, requiring least privilege.
24. **Can `create pods` lead to indirect Secret reads?** Yes via Pod mounts/SAs/admission permissions; evaluate carefully.
25. **When should `automountServiceAccountToken` be disabled?** Whenever the workload does not need default Kubernetes API tokens/mounts.
26. **Does disabling default automount forbid explicit projected tokens?** No; tokens can still be projected for specific audiences where platform-supported.
27. **What properties does a projected ServiceAccount token need?** Backend-matching issuer/subject/audience/expiration and rotation.
28. **Is runtime cloud IAM automatically constrained by K8s RBAC?** No; IAM and RBAC are separate control layers.
29. **Does a ServiceAccount named `orders-runtime` itself prove least privilege?** No; check roles/cloud mappings/trust.
30. **Does a Kubernetes Namespace create a separate guest kernel?** No.
31. **Do Secrets via `secretKeyRef` env auto-update in running processes?** No; restart/redeploy is required.
32. **Do native Secret volumes update?** Yes via kubelet eventual updates, though apps must reread them.
33. **Do Secret volumes mounted via `subPath` auto-update?** Typically no.
34. **Does `readOnlyRootFilesystem` stop apps from reading mounted Secrets?** No.
35. **Where does ESO normally put secret values?** Into native Kubernetes Secret objects subject to RBAC/etcd policies.
36. **Does the CSI Secret Store Driver always avoid the K8s Secret API?** Not if native Secret synchronization is enabled.
37. **Does direct app secret-manager API eliminate runtime plaintext?** No; the app handles values/tokens in memory/cache.
38. **Why are CSI/ESO operators trust boundaries?** Provider principals/node plugins can read many paths if mis-scoped.
39. **What cloud IAM permission does `orders-api` need?** Read exact `teams/orders/db`; deny other tenants/`listAll`/admin.
40. **Does NetworkPolicy block an app process from reading Secret files?** No; it governs networks, not local files/memory.

### 41.3. Rotation, Verification, and Incident Response

41. **Why pair positive controls with negative network tests?** Timeouts can mean an endpoint is down; prove the allowed path is healthy.
42. **Does NetworkPolicy deny anything if the CNI does not enforce it?** No; inspect CNI/config/live policy behavior.
43. **Does a narrow egress policy block traffic if another policy allows broadly?** No; NetworkPolicy allows are additive.
44. **Does PSA Restricted scan images for hardcoded tokens?** No; it checks Pod security fields rather than replacing secret scans.
45. **Whose permissions does `kubectl auth can-i` check by default?** The current actor, not automatically the app ServiceAccount.
46. **Should you run `kubectl exec env` in production to verify credentials?** No; risks exposing values and altering forensic state.
47. **When is rotation A→B complete?** All consumers use B, B ALLOWs, A is revoked/DENYs, and SLOs remain stable.
48. **Why is an A/B overlap window needed in some backends?** Prevents downtime across rolling restarts and active connection handovers.
49. **If the backend lacks dual-password support, what is the option?** Maintenance/controlled restarts/alternate auth and risk-based SLO plans.
50. **What symptom occurs if an app caches an expired projected token?** Auth/STS exchange failures even though the file rotated.
51. **Must a Secret leaked in CI logs be revoked if logs are private?** Evaluate scope/access and prioritize rotating/revoking when real credentials leak.
52. **Does clean image B erase the leak in old digest A?** No; old layers/caches/registries persist.
53. **When a registry signer token leaks, is confidentiality investigation enough?** No; assess artifact integrity and downstream consumers.
54. **Does a cloud secret read returning 403 prove data was stolen?** No; the request was denied at the backend per audit logs.
55. **Why not block the whole cluster when one Pod has a Secret issue?** Containment should match evidence/blast radius, limiting outages and preserving evidence.
56. **What must be verified after changing IAM policies?** Positive allowed path, negative cross-tenant denial, runtime identity, and audit.
57. **Can a test marker access real services?** No; markers must be completely synthetic with zero authentication value.
58. **If sensors/access are lacking to prove enforcement, what status applies?** UNKNOWN with owner and deadline—never PASS.
59. **Does a signed/policy-PASS release mean all active Pods run the new image?** No; verify Pod UIDs/`imageID`s/ReplicaSets/platforms.
60. **What is the overarching principle of this lesson?** Keep runtime secrets out of builds; keep CI/signer privileges out of Pods; prove via positive/negative tests and runtime readback.

## 42. References, Handover Templates, and Conclusion

### 42.1. Container Builds, BuildKit, and Artifact Integrity

The following sources are foundational references on mechanisms. Specific options, frontend syntax, and CI implementations must be verified against the **actual versions of Docker/BuildKit/buildx, OCI registry, and CI provider in use**.

- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts and SSH mounts, distinguishing secrets from ARG/ENV.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `RUN --mount`, `ARG`/`ENV`, multi-stage, and cache semantics.
- [Docker — Build cache](https://docs.docker.com/build/cache/) — Cache reuse/export and build reproducibility.
- [Docker — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/) — File inclusion/exclusion in contexts.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — Separating builders from final images, watching generated outputs.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image configs, manifests, layers, and digests.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry distribution, artifacts, and manifests.
- [SLSA Specification](https://slsa.dev/spec/) — Supply-chain provenance and build integrity.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Signing/verification and identity-bound supply-chain attestations.

**Note:** A signed image or a build using `--mount=type=secret` does not automatically prove secrets were not written to outputs by a build script. Evaluate artifacts, logs, caches, and actual release identities.

### 42.2. Kubernetes Secrets, ServiceAccounts, and RBAC

- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Native Secret delivery, env/volume behavior, limitations.
- [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — Secret keys, Pod references, permission modes.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identity and TokenRequest concepts.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — Bound ServiceAccount token projections, audience/expiry.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/Bindings, verbs/resources, and escalation considerations.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — EncryptionConfiguration/KMS provider setup.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, filesystem controls.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted constraints.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce/audit/warn behavior.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Selector semantics, egress policies, and CNI-dependent enforcement.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API actor/verb/resource/result, privacy of audit payloads.

For managed Kubernetes, encryption-at-rest, workload identity mapping, ServiceAccount projection, cloud KMS, and provider-issued credentials depend on the provider's control-plane options/versions. Never infer from a generic example that a cluster has those features enabled.

### 42.3. External Secret Managers, CSI, ESO, and Secrets Hygiene

- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — Drivers/providers, SecretProviderClass, optional Kubernetes Secret sync, rotation behavior.
- [External Secrets Operator](https://external-secrets.io/) — ExternalSecret/SecretStore resources, controller sync, and provider integrations.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — Secret lifecycle, access, rotation, logging, storage.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html) — CI pipeline trust and artifact protection.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — Image/registry/orchestrator/runtime/host threats.
- [NIST SP 800-61 Rev. 3 — Incident Response](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Organizing incident response around risk management.
- [CNCF — Kubernetes Security Guidance](https://kubernetes.io/docs/concepts/security/) — Overview of controls and trust boundaries.

**Your organization's own operational standards** must also supply: approved provider versions/CRDs, CI OIDC issuer/subject trust policies, cloud IAM grants, registry signer identities, KMS/etcd backup policies, SRE rotation procedures, and incident response authorities. These sources are not embedded in the lesson; learners must request them from the proper owner rather than opening credentials to inspect.

### 42.4. Short Handover Template for Final Review

```text
WORKLOAD / ENVIRONMENT:
  App name: orders-api
  Kubernetes namespace and approved cluster:
  Image repository + exact digest:
  CI build/release run IDs:
  Release approval and signing identity:

BUILD TRUST BOUNDARY:
  Private dependency credential class:
  CI OIDC issuer / subject / audience (metadata only):
  Token scope/TTL:
  BuildKit secret/SSH RUN targets:
  Context/Dockerfile/CI cache/log leak tests:
  Positive and negative test results:

RUNTIME TRUST BOUNDARY:
  Pod UID / imageID / node / ServiceAccount:
  K8s RBAC + cloud IAM exact resource grants:
  Delivery channel: env / K8s volume / CSI / ESO / direct:
  Actual plaintext locations and exposure:
  Secret manager/KMS/CSI/ESO owner:
  Network/PSA/admission controls:
  Positive/negative authorization results:

ROTATION / INCIDENT:
  Credential versions as IDs only (NO values):
  TTL/expiry/refresh/restart procedure:
  Backend A->B overlap and old A deny:
  Leaked old artifact/cache/registry scope:
  Revoke/contain/rollback/monitor plan:
  Current PASS/FAIL/UNKNOWN and remaining owners:
  Security reviewer and UTC closure timestamp:
```

Never include secret bytes, bearer tokens, DB passwords, private keys, decoded `Secret.data`, or full URLs with auth parameters in the report. Record artifact/identity IDs and access-controlled evidence paths.

### 42.5. Integrated Workflow

```mermaid
flowchart TD
    START["Trust model: build != runtime"] --> SOURCE["Protected source and approved dependencies"]
    SOURCE --> CI["CI isolated roles and short-lived auth"]
    CI --> BUILDKIT["BuildKit secret mount only when needed"]
    BUILDKIT --> VERIFY{"Secret-free layers, config, logs and cache?"}
    VERIFY -->|"No"| REVOKE["Revoke/rotate and investigate artifacts"]
    VERIFY -->|"Yes"| DIGEST["SBOM + scan + sign approved digest"]
    DIGEST --> DEPLOY["Admission verifies image and Pod policy"]
    DEPLOY --> POD["Dedicated runtime SA / non-root / scoped network"]
    POD --> ID["Projected workload identity or controlled Secret delivery"]
    ID --> DATA["Only authorized DB/secret resource"]
    DATA --> ROT["TTL, refresh, rotation and audit"]
    ROT --> TEST["Positive + negative tests; all Pods verified"]
    TEST --> REVIEW{"Identity/Secret/provider policy drift?"}
    REVIEW -->|"Yes"| START
    REVIEW -->|"No"| ROT
```

This is a **verification map**, not a ready-made automated program. Every time CI/provider/cluster/IAM changes, review with the owner and rerun appropriate tests.

### 42.6. Seven Closing Principles

**One — Build credentials do not belong in runtime.** Private package/SSH/registry credentials run in the exact needed step with low privileges and short TTLs. Never embed them into `ARG`, `ENV`, `COPY`, image layers, caches, or logs.

**Two — Runtime Secrets do not belong in images.** Deliver when Pods run via Kubernetes Secrets, projected identities, CSI, or external secret managers per risk/app constraints. Never reuse build/CI tokens as runtime database passwords.

**Three — Identity and authorization matter more than Secret container type.** Kubernetes RBAC, cloud IAM, issuer/audience/subject, Pod creation, and controller privileges must be restricted. A Pod holding a valid credential can abuse those permissions upon process compromise.

**Four — Secret storage is multi-layered.** ESO typically writes values into Kubernetes Secrets; CSI may have optional sync; direct app APIs still hold plaintext in process memory. No single tool eliminates every exposure surface.

**Five — Rotation is end-to-end.** Create B, migrate consumers, test B ALLOW, revoke A, test A DENY, and monitor SLOs. Env generally needs restarts, volumes need app rereads, CSI/ESO need configuration, and federation needs SDK token refresh.

**Six — Evidence beats pretty manifests.** Dockerfiles/PodSpecs express intent; verify actual artifact digests, CI IAM policies, K8s RBAC/cloud principals, provider/audits, effective networks, and live Pod UIDs. Missing evidence must be recorded as UNKNOWN, never self-marked PASS.

**Seven — When exposed, revoke rather than merely rebuilding.** Image A/old caches/registry logs can still retain Secrets after image B is clean. Respond according to credential scope and supply-chain impact, preserve evidence, scope containment, and run regression checks.

### 42.7. Lesson Conclusion

**Separating secrets from builds and granting least-privilege runtime access is an exercise in building trust boundaries across supply chain and runtime.** A secret-free Dockerfile is only the starting point; you also need runner isolation, scoped BuildKit mounts, temporary CI OIDC, protected signing identities, signed immutable digests, Kubernetes Pod security, dedicated ServiceAccounts, external provider IAM, network controls, rotation, and incident-ready audits.

Within **DEVSECOPS_CONTAINER_SECURITY**, the practical chain should flow as: **classify secrets/actors → design separate build/CI/release/runtime privileges → keep tokens out of COPY/ARG/ENV → mount secrets only on needed steps → audit logs/layers/caches → sign and deploy by digest → bind minimal SA/cloud identity → pick Secret env/volume/CSI/ESO/direct API by storage and reload needs → test ALLOW/DENY → rotate/revoke/monitor → preserve evidence and re-evaluate after changes**.

**Closing Question:** *"Which phase does this credential belong to, who actually needs it, which resources can it read/write, where will it exist, how is it revoked, and what evidence proves it does not spill from build to runtime or across tenants?"*
