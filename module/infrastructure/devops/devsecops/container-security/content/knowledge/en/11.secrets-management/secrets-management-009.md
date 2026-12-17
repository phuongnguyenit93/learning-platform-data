# Responding When Images or Containers Expose Secrets

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Secrets Management  
> **Scope:** Incident response when passwords, tokens, private keys, or cryptographic material leak across image builds, registries, CI/CD, or running containers/Kubernetes.

## 1. Objectives and Opening Scenario

A DevSecOps team discovers that image `registry.example.internal/payment-api:1.7` once included a configuration file holding the production database password. An older Dockerfile ran:

```dockerfile
FROM alpine:3.24
COPY db-credentials.txt /opt/app/db-credentials.txt
RUN rm /opt/app/db-credentials.txt
```

The team assumed the image was safe because the file disappeared when running a container. However, **`COPY` creates a layer containing the file, while `RUN rm` creates a subsequent layer recording deletion**. The bytes can still survive in the earlier layer and be extracted from the image. Worse, the image was pushed to a registry and may have been pulled to developer laptops, Kubernetes nodes, builder caches, or mirrors.

This incident cannot be closed merely by editing the Dockerfile or deleting a tag. The organization must **invalidate the exposed secret, identify copies and exploitable permissions, rebuild a clean image, replace running workloads, and monitor for anomalous activity**.

After this lesson, learners can:

1. Distinguish **secrets baked into images** from **runtime-delivered secrets leaked via containers**.
2. Scope impact by credential, image digest, registry, deployed environments, and potential exposure window.
3. Execute an incident response workflow from detection, containment, revocation, and replacement through recovery and postmortem.
4. Prove in a lab that "deleting a file in a later layer" does not remove a secret from an earlier image layer.
5. Design preventive controls, operational checklists, and incident closure evidence.

**Lab safety notice:** All credentials in this lesson are **synthetic**. Never copy real passwords, tokens, or private keys into shared terminals, logs, issues, reports, unauthorized scanning tools, or lab environments.

## 2. Threat Model: Where Can Secrets Reside?

### 2.1. Images Are Copyable Artifacts

An OCI/Docker image comprises manifests, configuration, and filesystem layers. Depending on the build pipeline, sensitive data can reside in:

| Location | Leak Example | Why It Matters |
|---|---|---|
| **Image layer** | `COPY .env /app/.env`; later step runs `rm .env` | Earlier layer may still hold file bytes |
| **Image config/environment** | `ENV DATABASE_PASSWORD=...` | Value travels with the image and is visible via `inspect` |
| **Build history / metadata** | `RUN` commands or `ARG` holding tokens or build info | Commands, arguments, or metadata may persist depending on builder/mode |
| **Build cache and remote cache** | Layer cache using secrets or cache exports | A new "clean" image does not automatically clear old caches |
| **Build context** | Sending a folder containing `id_rsa`, `.npmrc`, `.env` | Builders or build steps can read unintended files |
| **Other artifacts** | Exported `.tar` archives, SBOMs with sensitive metadata, CI logs | Deleting from the registry does not erase external copies |
| **Registries, mirrors, CDNs** | Pulled or replicated tags/digests | Copies and layers survive on downstream systems |

Not every builder records secret traces identically. Base investigations on **actual build mechanics, image digests, and evidence**. Never conclude safety simply because `docker run` does not show the file.

### 2.2. Runtime Has Distinct Exposure Boundaries

An image may contain zero secrets at build time, while the running container receives:

- `DB_PASSWORD` or `API_TOKEN` environment variables from an orchestrator.
- Mounted Kubernetes Secrets or ServiceAccount tokens projected into Pods.
- TLS private keys, SSH keys, or service certificates delivered via volumes.
- Short-lived credentials from IAM/OIDC/Vault or cloud workload identity.
- Secrets appearing in logs, crash dumps, process memory, temp directories, or debug tools.

If an attacker compromises a running container, readable secrets depend on process privileges, mounts, namespaces, kernel settings, and runtime controls. **Building a new image does not revoke credentials already read from an older container.**

### 2.3. Three Distinct Incident Classes

| Incident Type | Indicators | Primary Response Focus |
|---|---|---|
| **A. Secret embedded in image** | Scanner detects strings in layers, env, or history | Revoke secret, trace digests and all image copies, rebuild cleanly |
| **B. Runtime secret exposed from container** | Compromised container, leaked env/volume/service token, abnormal Vault reads | Isolate workload, revoke sessions/tokens, investigate attacker and leak path |
| **C. Secret leaked in CI/registry around builds** | Tokens in job logs, caches, artifacts, runner Docker configs | Revoke CI/registry rights, restrict artifacts, verify image/tag integrity |

A real incident can combine A, B, and C—for instance, a stolen CI registry push token lets an attacker overwrite a tag, causing workloads to pull a malicious image that exfiltrates runtime secrets.

## 3. Decision Principles Before Acting

1. **Assume any exposed, still-valid credential is compromised.** Never wait for proof of active abuse before planning revocation/rotation.
2. **Revoking authority matters more than hiding traces.** Deleting a tag or commit neither invalidates tokens nor recalls downloaded copies.
3. **Preserve evidence under access control.** Logs, digests, timestamps, manifests, and metadata support forensics; avoid spreading real secrets across insecure channels.
4. **Recover from trusted inputs.** Replace the credential, fix the leaking pipeline, and replace affected images/workloads; avoid reusing suspect caches.
5. **Verify against live state.** A "deployment succeeded" status is insufficient: inspect running workload digests, confirm old credential rejection, review access logs, and check registry artifacts.
6. **Balance emergency response with availability.** For critical services, coordinate issuing the replacement credential, migrating apps, and revoking the old credential as quickly as risk allows; during active exploitation, immediate cut-off may be required.

### 3.1. General Response Flowchart

```mermaid
flowchart TD
    A["Secret detected in image / container"] --> B["Open incident, record time and minimal evidence"]
    B --> C{"Credential active and privileged?"}
    C -- "Yes / unclear" --> D["Contain access paths, revoke / rotate credential"]
    C -- "No" --> E["Confirm expiration, assess historical impact"]
    D --> F["Map digests, registries, CI, workloads, copies"]
    E --> F
    F --> G["Fix root cause, rebuild from trusted inputs"]
    G --> H["Push new digest, verify / sign / test"]
    H --> I["Replace workloads, block old digest"]
    I --> J["Handle copies and caches per policy, investigate access"]
    J --> K{"Recovery evidence complete?"}
    K -- "No" --> F
    K -- "Yes" --> L["Close incident, postmortem, preventive drills"]
```

## 4. Detection and Severity Classification

### 4.1. Signal Sources

- Secret scanners in repositories, images, layers, build artifacts, or registries flag token/key patterns.
- Dockerfile reviews spot `COPY .env`, `ARG API_KEY`, `ENV REGISTRY_TOKEN`, or `RUN echo token`.
- Registry audits show unusual pulls, overwritten tags, or off-hours CI logins.
- CI logs, caches, or SBOM/provenance metadata expose sensitive details.
- Container runtime monitoring flags anomalous outbound connections, unexpected shells/`exec`, out-of-pattern secret file reads, or API request spikes.
- Credential providers alert on token usage from unusual locations/IPs.

**Not every flagged string is a real secret.** Distinguish active credentials, dummy markers, expired values, public certificates, and private keys. While unverified, maintain sufficient suspicion to protect reachable resources.

### 4.2. Impact-Based Risk Assessment

| Criterion | Questions to Answer |
|---|---|
| **Nature** | DB password, access token, refresh token, registry push token, TLS key, signing key, cloud key, or sample data? |
| **Validity** | Can the credential still authenticate or exchange for further tokens? |
| **Privileges** | Read-only, push, tag overwrite, cluster admin, production data query, artifact signing? |
| **Potential readers** | Public image, multi-user private registry, multi-tenant runner, runtime nodes? |
| **Timeline** | When was it first committed/built/pushed, how long pullable, when revoked? |
| **Blast radius** | One Pod, one namespace, one repo, entire registry, cloud account, or internal CA? |
| **Signs of misuse** | Unusual pulls, strange logins, altered images, or suspicious API calls? |
| **Revocability** | Immediately revocable token or key protecting historical encrypted data? |

**Illustrative** severity tiers (adapt to your organization's policy): active production registry push token -> **critical**; exposed release signing key or CA private key -> **highest/emergency severity**; powerless synthetic marker -> **not a real credential leak**, though still a useful pipeline hygiene finding.

## 5. Runbook From Detection to Recovery

### 5.1. Phase 0 — Assign Roles and Open the Incident Record

Designate an incident commander, credential owner, registry/CI owner, workload owner, and evidence custodian. Initial records should capture:

```text
Incident ID: IR-CONTAINER-2026-EXAMPLE
Detected at: [timestamp and timezone]
Detection source: [scanner / audit / runtime / human]
Credential type: [password/token/private key/...]
Issuer and principal: [issuing system and identity]
Granted permissions: [read/push/admin/sign/decrypt...]
Status: [active / expired / unknown]
Image: [registry/repository:tag]
Digest: [sha256:<verified digest>]
CI run / commit / build: [reference]
Namespace / workload: [if deployed]
Owner: [owner]
Anomalous access observed: [inconclusive / confirmed evidence]
Revoke status and time: [planned/completed]
```

**Never enter real secret values** into the incident record. Store IDs, non-sensitive fingerprints, Vault references, and evidence pointers. Protect investigative logs with strict access controls, TTLs, and integrity; never paste raw logs into public channels.

### 5.2. Phase 1 — Scope Distribution Paths

Inventory artifacts by **digest**, not just by tag. Tags can be repointed to newer digests; digests identify exact image contents. Check:

- Primary registries, mirrors, related repositories/tags, and multi-architecture manifest lists.
- Jobs/commits that produced or used the suspect layer, plus local/remote build caches.
- CI artifacts, logs, release bundles, image tars, and backup systems.
- Which clusters/namespaces/workloads run which tags/digests, and which nodes pulled them.
- Developer machines, staging environments, vendors, or customers that received the image.
- External places where the credential is accepted: DBs, cloud IAM, registries, APIs, CAs.

**Read-only investigation commands** (assuming authorization and verified cluster context):

```bash
# List images referenced by running / defined containers.
kubectl get pods -A \
  -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,IMAGES:.spec.containers[*].image'

# For a chosen namespace, fetch runtime imageIDs (often containing digests).
namespace="sample-app"
kubectl -n "$namespace" get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Neither command prints Kubernetes Secret values directly, yet Pod and image names can still be internal metadata—control permissions and where output is saved. `imageID` formatting varies by container runtime; reconcile against registry manifests when confirming exact digests.

Other inspection commands like `docker image history --no-trunc IMAGE` or `docker image inspect IMAGE` **can print real secrets** from exposed images. Run only in restricted investigative environments with redaction and retention controls; never paste raw output into CI logs or tickets.

### 5.3. Phase 2 — Contain and Halt Further Spread

Depending on impact and service continuity needs:

1. Pause pipelines that might keep building/publishing flawed images or using the exposed credential.
2. Block deployment/pulling of **affected digests** via admission policies, deploy rules, or registry controls where supported.
3. Restrict registry permissions, CI identities, and endpoints reachable by the credential; revoke active release sessions if needed.
4. For compromised running containers, isolate networking/identity, restrict egress, and stop secret usage; preserve forensic evidence before deleting Pods if needed.
5. Document emergency exceptions if revoking access halts a critical service, naming the approver and cutover plan.

Never treat "deleted the tag" as complete containment. Old digests remain in mirrors, caches, or pulled nodes, and extracted tokens work regardless of registry state.

### 5.4. Phase 3 — Revoke or Replace Credentials Immediately at the Issuer

**Paramount objective:** render the exposed credential incapable of authenticating, signing, or decrypting beyond accepted risk.

| Exposed Type | Response Action | Verification |
|---|---|---|
| **DB / service password** | Rotate password or disable account; update app secret; address open sessions | Old credential fails new logins; app connects with new credential; audit DB |
| **API token / PAT / registry token** | Revoke, narrow scope, or disable principal; issue scoped replacement | Old token rejected; high-privilege actions audited |
| **Refresh token / cloud access key** | Revoke token/key, revoke sessions or trust policies, check child tokens | No path to mint valid sessions; audit access events |
| **TLS private key** | Generate new keypair, issue new cert, update endpoint; handle PKI revocation | Endpoint serves new key/cert with valid chain/SAN; old key unused |
| **Data encryption key** | Rotate key, evaluate re-encrypting old data, narrow KMS access | Protected data no longer relies on exposed key within risk appetite |
| **Image signing key / CA private key** | Distrust exposed key, issue new key/trust, audit and re-sign/re-issue per policy | Verifiers reject untrusted signatures; trusted artifacts carry new provenance |
| **K8s ServiceAccount token** | Isolate Pod, revoke token usability per mechanism; replace identity/rights and recreate Pod | Old token rejected or expired; RBAC narrowed |

If a container-held credential was copied externally, deleting the container **does not revoke** it. If a data encryption key leaked, simply "creating a new key" **does not re-secure previously encrypted data**. Tailor response to what the material unlocks.

**On sequencing:** normally issue the replacement, migrate workloads, then disable the old credential to limit downtime. When active abuse is detected or privileges are severe, cut off access immediately and execute emergency continuity plans.

### 5.5. Phase 4 — Remove the Root Cause From Builds and Configs

Locate and fix what introduced the credential into the image:

```dockerfile
# INSECURE: secrets can linger in layers/config/history.
FROM alpine:3.24
COPY .env /app/.env
RUN rm /app/.env
ENV DEPLOYMENT_TOKEN=dummy-example-value
```

Remediation steps:

- Remove all `COPY`/`ADD` of secrets and `ENV`/`ARG` credential assignments from Dockerfiles.
- Narrow build contexts; use `.dockerignore` to exclude `.env`, `*.key`, token files, and backups. Watch for edge cases and non-standard filenames.
- For secrets **strictly required** by trusted build steps, use BuildKit `RUN --mount=type=secret` (or equivalent) scoped solely to that step.
- Deliver runtime application secrets via Kubernetes Secrets, CSI, Vault, or workload identity **at runtime**, never baked into images.
- Audit CI logs, Docker login configs, history, artifacts, remote caches, and builder permissions. Files deleted from HEAD may persist in Git history or prior builds.
- Never rely on "scanner passed" as sole proof; secret scanners have false negatives and may miss storage layers.

### 5.6. Phase 5 — Rebuild Cleanly, Publish, and Replace Workloads

A secure recovery workflow includes:

1. Build from reviewed commits and locked dependencies inside a trusted, least-privilege environment.
2. **Never rely on potentially tainted caches** unless verified; use fresh/isolated caches or `--no-cache` when warranted.
3. Scan the new image, inspect config/history/layers in a controlled environment, and review SBOM and provenance.
4. Publish a new image digest, sign and attest per supply-chain policy—never merely re-tag an old digest.
5. Update deployments, jobs, Helm charts, and GitOps manifests to the new digest; use rolling/canary rollouts where appropriate.
6. Confirm runtime picks up **new** secrets, connectivity, readiness, clean logs, and that zero containers still run the tainted digest.

Example rollout verification after operations **has deployed** the new image:

```bash
namespace="sample-app"
deployment="payment-api"

kubectl -n "$namespace" rollout status "deployment/$deployment"

# Verify configured image reference.
kubectl -n "$namespace" get deployment "$deployment" \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

# Verify actual running Pod imageIDs against the new digest.
kubectl -n "$namespace" get pods \
  -o custom-columns='POD:.metadata.name,IMAGE_ID:.status.containerStatuses[*].imageID'
```

These commands are illustrative, assuming exact namespace and deployment names; listing all Pods in a namespace can include unrelated workloads, so filter by deployment labels in practice. A successful rollout still does not prove CronJobs, DaemonSets, ephemeral workloads, and node caches all dropped the old image.

### 5.7. Phase 6 — Clean Up Lingering Copies, Storage, and Caches

Once secrets are revoked and workloads migrated, inspect:

| Location | Action |
|---|---|
| **Primary registry** | Identify affected tags/digests, apply deletion/quarantine policies, evaluate registry garbage collection |
| **Mirrors, secondary repos** | Coordinate with owners to block/remove replicated copies |
| **Node image caches** | Confirm no workload runs the old digest; purge node caches per tooling and policy |
| **CI local/remote caches** | Restrict cache permissions and clear tainted caches via builder tools if authorized |
| **Artifacts, tars, backups** | Document retention, read controls, and scheduled purge; avoid spreading copies during investigation |
| **Developer/partner endpoints** | Notify scoped recipients to replace images without assuming forced erasure everywhere |
| **Git history, CI logs, issues** | Restrict permissions and scrub sensitive records per procedure; credential revocation remains mandatory |

**Technical limit:** no registry delete guarantees removal of copies already pulled, exported, backed up, or snapshotted. That is why **revoking/rotating the credential is essential**.

Never run `docker system prune -a`, wipe namespaces, or trigger blind registry GC on shared infrastructure—you risk deleting unrelated caches, images, and data. Confirm exact targets, retention rules, and blast radius first.

### 5.8. Phase 7 — Investigate Misuse and Close the Incident

Focus on whether an attacker **exercised the exposed permissions**:

- Was a registry token used to push unexpected tags/manifests? Do old and new digests match signed releases?
- Did a DB credential open anomalous sessions, query sensitive tables, or create backdoor users?
- Did a cloud credential invoke IAM, create secondary keys, or modify policies?
- Did a TLS/signing key compromise trust chains, certificates, or published artifacts?
- Did a ServiceAccount use RBAC to read other Secrets or modify cluster workloads?
- Did runtime monitoring detect unexpected secret file reads, strange shells, anomalous egress, or invalid source IPs?

Distinguish three findings: **"secret detected in artifact"**, **"artifact was potentially accessible"**, and **"confirmed evidence of unauthorized use"**. Never leap between states without supporting evidence.

## 6. Special Response When Container Runtime Is Compromised

Suppose the image itself was clean, yet an attacker achieved code execution inside a Pod and read `/var/run/secrets/...` or `/app/secrets/db-password`. That requires actions beyond rebuilding:

| Action | Why Needed |
|---|---|
| Isolate Pod/node or restrict network egress | Contain lateral movement and exfiltration |
| Revoke mounted secrets and app sessions | Prevent credential reuse after container deletion |
| Audit ServiceAccount, RBAC, admission policies | Attackers may pivot using tokens against the K8s API |
| Audit mounts, capabilities, non-root/rootless, seccomp | Assess container escape or privilege escalation risk |
| Preserve controlled process/network/filesystem evidence | Support root-cause and scope forensics |
| Recreate Pods on trusted nodes from verified images | Avoid reusing compromised processes or altered state |
| Check downstream side effects outside the Pod | Attackers may have minted secondary tokens or altered external data |

For Pods that do not call the Kubernetes API, configure:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-no-api-token
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: alpine:3.24
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
```

This is a **privilege-restriction illustration**, not a complete production Pod. `NetworkPolicy`, RBAC, Pod Security, resource limits, image admission, and secret delivery must be tailored per workload.

**Remember:** Kubernetes Secret `data` uses Base64 encoding, providing no inherent confidentiality. Encryption at rest requires cluster configuration; RBAC and read limits remain vital. Never run `kubectl get secret -o yaml` to "collect evidence" into an unprotected ticket.

## 7. Practice A — Proving Deleting a File in a Container Does Not Erase It From the Image

**Objective:** build an image holding a **harmless synthetic string**, delete the file in a later layer, confirm the running container hides the file while the image archive still holds the string, then build a clean image and confirm the string is gone.

**Requirements:** Docker Engine/CLI, Bash on Linux/macOS/WSL, permission to run Docker, and network access to pull the base image. Run only on authorized lab hosts, never production runners. `alpine:3.24` is illustrative; production must select maintained base images pinned by verified digests.

### 7.1. Create Lab Directory and Synthetic Credential

```bash
lab_dir="$(mktemp -d)"
chmod 700 "$lab_dir"

printf '%s\n' 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' > "$lab_dir/dummy.txt"

cat > "$lab_dir/Dockerfile.leaky" <<'EOF'
FROM alpine:3.24
COPY dummy.txt /tmp/dummy.txt
RUN rm -f /tmp/dummy.txt
CMD ["sh", "-c", "test ! -e /tmp/dummy.txt && echo 'file absent in running container'"]
EOF
```

`LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE` is not a real token and grants zero access. Never replace it with production passwords or tokens.

### 7.2. Build and Inspect the Final Filesystem

```bash
docker build \
  --pull \
  --tag local/secret-incident-lab:leaky \
  --file "$lab_dir/Dockerfile.leaky" \
  "$lab_dir"

docker run --rm local/secret-incident-lab:leaky
```

**Expected:** the container prints `file absent in running container`. That proves only that the file is absent in the final filesystem—**not that the secret vanished from the image**.

### 7.3. Inspect the Image Archive in the Lab

```bash
docker image save \
  -o "$lab_dir/leaky-image.tar" \
  local/secret-incident-lab:leaky

# Search ONLY for the SYNTHETIC lab string; never search real tokens this way.
if grep -a -q 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' \
    "$lab_dir/leaky-image.tar"; then
  echo "PASS: synthetic marker still exists in image archive"
else
  echo "CHECK: marker not found; inspect archive and layer format"
fi
```

**Expected:** outputs `PASS`. `docker image save` writes a tar containing metadata and layers; bytes in the `COPY` layer can persist even after deletion in a later step. Direct archive grep behavior depends on storage/builder format; if absent, inspect layers and analytical tooling rather than assuming safety.

**Real-world warning:** Running `docker save` on a production image suspected of holding a secret creates **a new sensitive copy**. Never run it on personal laptops, shared disks, or auto-logged hosts. Perform forensic inspection in controlled, access-restricted environments.

### 7.4. Build a New Image Excluding the Secret From Build Context

Create the fixed Dockerfile and use `.dockerignore` to exclude the synthetic token file:

```bash
cat > "$lab_dir/Dockerfile.fixed" <<'EOF'
FROM alpine:3.24
RUN printf '%s\n' 'safe demo image' > /about.txt
CMD ["cat", "/about.txt"]
EOF

cat > "$lab_dir/.dockerignore" <<'EOF'
dummy.txt
*.tar
Dockerfile.leaky
EOF

docker build \
  --pull \
  --no-cache \
  --tag local/secret-incident-lab:fixed \
  --file "$lab_dir/Dockerfile.fixed" \
  "$lab_dir"

docker image save \
  -o "$lab_dir/fixed-image.tar" \
  local/secret-incident-lab:fixed

if grep -a -q 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' \
    "$lab_dir/fixed-image.tar"; then
  echo "FAIL: synthetic marker still appeared in new image"
else
  echo "PASS: new image contains no synthetic marker"
fi
```

**Expected:** the new image prints `safe demo image` on execution, and the synthetic marker is absent from the new archive. `--no-cache` avoids reusing lab layers, **yet does not delete** the `:leaky` image, old archive, remote caches, or any distributed copies. `.dockerignore` trims build context inputs, and must still pair with Dockerfile fixes and real credential revocation in live incidents.

### 7.5. Clean Up Lab Resources

```bash
docker image rm \
  local/secret-incident-lab:leaky \
  local/secret-incident-lab:fixed

# Delete ONLY the dedicated temporary lab directory.
test -n "$lab_dir" && test -d "$lab_dir" && rm -r -- "$lab_dir"
```

Never use `docker system prune` to clean labs on shared hosts, as it disrupts other users' assets. If `docker image rm` reports an image is in use, stop and check containers rather than force-removing unrelated resources.

### 7.6. Deliverable Results Table

| Check | Expected Evidence | Significance |
|---|---|---|
| Container after `RUN rm` hides file | `docker run` confirms file absent | Final filesystem does not represent all layers |
| Old image archive retains marker | Archive search prints `PASS` | Image-baked secrets can be extracted |
| New Dockerfile does not `COPY` secret | Review `Dockerfile.fixed` | Fixes root cause at build input |
| New image lacks marker | New archive check prints `PASS` | Partial verification of clean image |
| Old image/archive did not auto-vanish | Observed during lab cleanup | Rebuilding does not recall old copies |
| Real credentials still require revocation | Written explanation | Clean scans do not strip rights from leaked credentials |

## 8. Practice B — Analyzing a CI/CD and Kubernetes Scenario

### 8.1. Scenario

Application `payment-api` runs in namespace `payments`, pulling images from an internal registry. During a release, a build job accidentally passed `ARG PROD_DB_PASSWORD` and wrote it to a file in `RUN`; the image was pushed under tags `v2.3` and `stable`. Dozens of principals have pull access to the private registry. Two days later, an image scanner flags a password-like string.

Initial facts:

- The production DB password is still active.
- Several Pods currently run tag `stable`.
- The CI runner uses a remote cache and retains build artifacts.
- The team does not know who pulled the image or whether the credential was misused.

### 8.2. Role-Assignment Exercise

Complete the table using the runbook, assuming all sensitive tasks are executed by authorized personnel:

| Role | First Task | Evidence Needed to Confirm |
|---|---|---|
| Incident commander | ... | ... |
| DB/credential owner | ... | ... |
| CI/build team | ... | ... |
| Registry owner | ... | ... |
| Platform/Kubernetes team | ... | ... |
| Security/monitoring team | ... | ... |

**Reference Solution:**

| Role | First Task | Verification Evidence |
|---|---|---|
| Commander | Open incident, set severity, track timeline and owners | Incident ID, decision log, timestamps |
| DB owner | Prepare/rotate credential, disable old credential, audit sessions | DB audit, old credential disabled, new app connections |
| CI/build | Halt broken pipeline, fix Dockerfile, inspect caches/logs | Reviewed commit, build run, new image scan |
| Registry | Resolve digests and tags pointing to exposed image, restrict pulls/publishes | Pull audits, tag history, digest quarantine list |
| Platform | Identify Pods/workloads running old `imageID`, swap image | Rollout status, new image digest, Pod inventory |
| Security | Investigate permissions, misuse signs, external copies | Access logs, alerts, confirmed/unconfirmed findings |

### 8.3. Recommended Execution Order

1. Confirm real credential, privilege level, and affected digests; open incident.
2. Prioritize revoking/rotating the DB password and halting distribution of tainted images immediately.
3. Cross-check registry audits, CI caches, manifests, commits, and cluster workloads—never rely solely on tag `stable`.
4. Fix the Dockerfile, remove `ARG` secrets, rebuild cleanly, scan, and publish a new digest.
5. Migrate workloads to the new image and new DB credential; verify health and actual `imageID`s.
6. Narrow or purge organization-controlled copies, notify relevant owners, and continue investigating misuse.
7. Close the case with evidence of revocation, rollout, scans, and preventive controls.

**Open question:** If the DB password was rotated yet the build job's registry push token also leaked in CI logs, is the incident closed? **No.** Classify and revoke every affected credential individually, and verify image/manifest integrity because a push token could allow image tampering.

## 9. Preventing Secrets From Re-Entering Images

### 9.1. Scope BuildKit Secret Mounts Properly

Example **for trusted builds only** needing an ephemeral token to fetch packages:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.24
RUN --mount=type=secret,id=package_token,required=true \
    test -s /run/secrets/package_token && \
    echo "secret mount present (contents not printed)"
```

Build example (`lab-token.txt` holds only a harmless synthetic marker, never a production token):

```bash
printf '%s\n' 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' > lab-token.txt

docker buildx build \
  --secret id=package_token,src=./lab-token.txt \
  -t local/build-secret-lab:demo .
```

**Conditions:** keep this example Dockerfile in an isolated lab context away from real repos; never commit lab files or bypass team policies. BuildKit secret mounts keep secrets out of layers automatically, yet **any `RUN` command permitted to read the mount can still deliberately log, output, or exfiltrate it over the network**. Never mount secrets for PRs or untrusted dependencies.

Never substitute `ARG SECRET`, `ENV SECRET`, or `RUN echo "$SECRET"`. Harden CI/runner privileges, secret injection, and network egress together.

### 9.2. Controls Across Every Stage

| Stage | Priority Controls | Verification Points |
|---|---|---|
| **Repository** | Pre-commit/PR secret scanners, `.gitignore`, Dockerfile and workflow reviews | No new real secrets committed; false positives triaged |
| **CI** | PR jobs hold zero prod secrets; ephemeral runners, log redaction, least privilege | CI tokens scoped strictly; zero leaks in outputs/artifacts |
| **Build** | BuildKit secret mounts where needed; minimal context, multi-stage, no `ARG`/`ENV` secrets | Image config/history/layers free of credentials |
| **Registry** | Separate pull/push rights, tag/digest policies, audits, image signing and verification | Blocked digests cannot re-release; pushes use valid identities |
| **Kubernetes** | Runtime secrets, minimal RBAC, encryption at rest, no auto SA token if unused | Pods run new digests; secrets delivered under least privilege |
| **Runtime** | Seccomp, minimal capabilities, network policies, egress monitoring | Anomalous secret reads or connections detected and handled |
| **Monitoring/IR** | Alerting, owners, revocation playbooks, scheduled drills | Can prove end to end that old credentials lost access |

### 9.3. Why Secret Scanners Alone Are Insufficient

- Regex/entropy scanners can miss encrypted secrets, split strings, format variants, or private keys lacking familiar markers.
- Token-like public data can trigger false positives; verify safely without copying secrets to external channels.
- Scanning only the final image misses remote caches, older images, CI artifacts, and runtime-exposed secrets.
- Revoked secrets lingering in images should still be removed to reduce metadata exposure and avoid confusion.
- A passing image scan does not guarantee registries, mirrors, and clusters have all moved onto the clean digest.

## 10. Incident Closure Checklist

Mark items complete only with supporting evidence:

- [ ] **Credential type**, issuer, owner, permissions, environment, and suspected exposure time identified.
- [ ] Image digest, tags, registry, builder, CI run/commit, and leak vector documented.
- [ ] Pullers, mirrors, nodes, and affected workloads scoped.
- [ ] Old credential revoked or rotated **at the authorizing system**, with evidence it can no longer authenticate.
- [ ] If a signing key, CA, or TLS private key, keypair rotation, trust updates, and certificate/signature remediation planned.
- [ ] Distribution of tainted images halted, CI/registry access restricted, and compromised runtimes isolated where needed.
- [ ] Root cause fixed across Dockerfiles, build contexts, secret injection, CI logs, and caches.
- [ ] Clean image rebuilt from trusted inputs, layers/config/history checked, and rescanned.
- [ ] New digest published; signed and provenance-verified per organizational policy.
- [ ] All affected workloads migrated to the new image/credential; live `imageID`s and health verified.
- [ ] Registry mirrors, image exports, remote caches, logs, and backups reviewed; uncontrollable residual copies documented.
- [ ] Access logs audited across DBs, registries, cloud, K8s API, and token recipients for abuse.
- [ ] Evidence retained in protected storage with closure date, approver, and residual risk recorded.
- [ ] Playbook updated, recurrence blocked via policies/CI gates, and drills scheduled with synthetic credentials.

**Never claim "no exposed secret exists anywhere" when external copies cannot be verified.** Instead conclude: "old credential invalidated; org-managed systems run the clean image; residual distributed copies assessed and governed."

## 11. Self-Check Questions

1. Why does `COPY secret.txt` followed by `RUN rm secret.txt` not erase the secret from all layers?
2. Why does deleting an image tag in a registry not substitute for revoking a token?
3. What is the main difference between an image-baked secret and a runtime-exposed container secret?
4. When a registry push token leaks, what must you check beyond rotating the token?
5. Why are image digests more reliable than tags when scoping a distributed release?
6. Which risk does a BuildKit secret mount solve, and which risk does it leave open?
7. Does a merely expired TLS certificate automatically imply private key compromise?
8. If a data encryption key used for years leaks, does simply rotating to a new key immediately protect historical data?
9. When a rollout reports success, what else must be checked before closing the incident?
10. Why should real secrets never be used to test scanners or credential detection?

### Suggested Answers

1. Deletions modify a later layer; bytes in the earlier layer can still be extracted.
2. Pulled copies and active credentials operate independently of registry tags.
3. Image secrets spread wherever the artifact is pulled; runtime exposure leaks temporary credentials or workload privileges on compromise—both require revocation and root-cause investigation.
4. Audit pushes/tags/manifests and verify artifact integrity and signatures for potential tampering.
5. Tags are mutable pointers; digests uniquely identify exact bytes.
6. Avoids baking secrets into build layers during normal builds; cannot stop malicious `RUN` commands from reading and exfiltrating mounted secrets.
7. No; certificate renewal and private key compromise are distinct incidents.
8. No; re-encryption, restricting decryption access to historical data, and assessing ciphertext copies may be required.
9. Pod `imageID`s, CronJobs/DaemonSets, registries/mirrors, old credentials, access logs, health, and policies blocking old digests.
10. Testing on shared tooling creates extra copies and needless leak risk; synthetic markers validate the technical checks safely.

## 12. References and Key Takeaways

- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): using build secret mounts and distinguishing them from `ARG`/`ENV`.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating build artifacts from runtime images.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): behavior of `COPY`, `RUN`, `ENV`, `ARG`.
- [OCI — Image Specification](https://github.com/opencontainers/image-spec): manifest, configuration, and image layer structures.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): delivering secrets to Pods, Base64, and limitations.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, access control, and reducing credential risks.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, tags, digests, and pulling.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, rotation, revocation, auditing.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): coordinated incident response and management practices.

**Remember:** **A clean new image addresses only artifacts distributed from now onward.** Once a real secret enters an image or leaks from a running container, recovery is sound only when **the old credential's authority is revoked**, the root cause is eliminated, workloads are replaced, copies are tracked, and unauthorized usage has been investigated.
