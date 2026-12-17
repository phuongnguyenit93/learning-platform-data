# Detecting Secrets Accidentally Packaged Inside Images

> **Chapter:** Secrets Management  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Across the container security chain from build and distribution to runtime, vulnerability scanning, SBOM generation, and registry protection achieve full effectiveness only when images carry no authentication material. This lesson focuses on detecting secrets accidentally baked into images, tracing leak paths, and verifying fixes before release.

## Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **secrets present in the running filesystem**, **secrets lingering in hidden/deleted layers**, **secrets in image config/history/metadata**, and sensitive data residing in **build caches, logs, and provenance**.
2. Recognize common root causes: `COPY . .`, copying `.env`/private keys, `ARG` and `ENV`, build scripts, private dependency caches, and multi-stage build mistakes.
3. Apply independent checks: inspecting Dockerfiles, `docker image inspect`, `docker history`, scanning images for secrets with Trivy, and inspecting archives/layers during deep investigations.
4. Reproduce using a **synthetic secret** one case where a file remains in the image, one case where it disappears from the final filesystem yet survives in a layer, and a safer build approach.
5. Design CI/CD gating checks, handle false positives and false negatives, and plan incident response if an image holding a real secret has already been published.

> **Rule for the entire lab:** Use only the synthetic string `TRAINING_NOT_REAL_73154962`. Never test with real tokens, SSH keys, private certificates, `.env` files, or real accounts; never publish logs, scan reports, or archives suspected of holding secrets.

## 1. What Does "A Secret Inside an Image" Mean?

A **secret** is data used to prove identity, access resources, or protect data that must remain restricted: passwords, API tokens, private keys, cloud credentials, SSH keys, signing keys, certificates bundled with private keys, connection strings with passwords, credentialed kubeconfigs, npm/PyPI tokens, `.dockerconfigjson` files, etc.

Not every string labeled `password` is a real secret. Conversely, secrets can hide inside unsuspiciously named files, encoded/transformed strings, or command output captured during build. **Detection** means gathering verifiable evidence, scoping exposure, and mitigating impact; a single `grep` or a scanner returning "0 findings" is insufficient to declare safety.

### Surfaces to Inspect

| Surface | How Secrets Enter | Where Others Can See It | Appropriate Check |
| --- | --- | --- | --- |
| **Final filesystem** | `COPY . .`, `ADD`, token-bearing packages, app config files | Running containers, anyone pulling the image, image scanners | Image secret scanner and filesystem tree inspection |
| **Earlier layers** | `COPY token` followed by `RUN rm token` in a later step | Image archives, registry layer blobs, layer caches | Build history review and per-layer/archive inspection |
| **Image config** | `ENV API_KEY=...` or `ENV` populated from `ARG` | OCI/Docker image config, `docker image inspect` | Inspect `Config.Env`, labels, and sensitive config fields |
| **Image history / provenance** | Tokens in build args, `RUN` commands, or generated templates | `docker history --no-trunc`, attestations per export mode | Review history, build provenance, and CI definitions |
| **Build cache / intermediate stages** | Private repo downloads, credentials copied into stages, broad cache exports | Builders, cache backends, registry caches; may be absent from final image | Review Dockerfile, builder permissions, cache exports, and storage |
| **CI logs/artifacts** | `set -x`, `echo token`, exposed CLI args, scan reports | CI consoles, artifact stores, logging systems | Controlled log review, redaction configs, and access controls |

**Key distinction:** An image can appear clean under `find /` while still holding secrets in earlier layers. Conversely, an image may contain no secrets while **the build process itself** leaked them into logs or caches. This lesson examines both directions, focusing image-level detection on artifact filesystems, layers, and metadata.

## 2. Why Deleting a File After `COPY` Does Not Eliminate the Risk

Container images typically consist of multiple layers. Each instruction records filesystem diffs; when a later layer deletes a file, the image records a mask/deletion entry (commonly a *whiteout*) rather than rewriting the earlier layer's bytes.

~~~mermaid
flowchart TB
  A["Layer 1: FROM alpine<br/>base filesystem"] --> B["Layer 2: COPY .env /app/.env<br/>contains credentials"]
  B --> C["Layer 3: RUN rm /app/.env<br/>marks file as deleted"]
  C --> D["Merged final filesystem<br/>/app/.env not visible"]
  B -. "earlier layer bytes remain pullable" .-> E["Image archive / Registry layers"]
~~~

Misleading Dockerfile:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY .env .env
RUN rm .env
CMD ["sh"]
~~~

The deletion in the third instruction hides the file only in the resulting merged filesystem. Whenever the `COPY` layer is exported with the image, its bytes remain extractable from that layer. **Running `docker run` and confirming the file is missing does not prove the image archive is clean.**

Multi-stage Dockerfiles require careful evaluation:

~~~dockerfile
FROM alpine:3.21 AS builder
COPY private-config.txt /tmp/private-config.txt
RUN echo "do build" && rm -f /tmp/private-config.txt

FROM alpine:3.21
COPY --from=builder /bin/sh /bin/sh
CMD ["/bin/sh"]
~~~

The final image **normally omits `builder` layers** if only the final stage is exported and only required artifacts are copied via `COPY --from`. Still, builder caches, separately exported intermediate stages, or copied build outputs can leak data. Multi-stage builds shrink the published image's surface; they are not a build-time secret protection mechanism on their own.

## 3. Common Root Causes and Warning Signs

### 3.1. Copying the Entire Build Context

~~~dockerfile
FROM node:22-alpine
WORKDIR /srv/app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "server.js"]
~~~

If the context holds `.env.production`, `id_rsa`, token-bearing `.npmrc`, or `kubeconfig`, `COPY . .` pulls them into an image layer. `.gitignore` is not `.dockerignore`; untracked files **still enter** local Docker build contexts.

Preventive measure:

~~~dockerignore
# Illustrative denylist; pair with restricted context and explicit COPY.
.git
**/.env
**/.env.*
**/*.pem
**/id_rsa
**/id_ed25519
**/.npmrc
**/kubeconfig
**/*.key
~~~

Denylists can miss newly named files or extensions. For release builds, use a **minimal context**, an allowlist approach, `COPY package*.json ./`, and `COPY src/ ./src/` rather than copying the whole repo. If Dockerfile-specific ignore files exist (e.g., `Release.Dockerfile.dockerignore`), check them too since they take precedence over `.dockerignore`.

### 3.2. Assigning Secrets to `ENV` or `ARG`

~~~dockerfile
# Wrong: illustrative only; never place real secrets here.
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
~~~

`ENV` is written into image config and readable via `docker image inspect`. `ARG` does not automatically become a final container environment variable, **yet is unsuitable for passing secrets** because it can appear in history, provenance, build commands, or build-system data depending on usage and builder. Never infer that `ARG` is safe just because it is absent from `Config.Env`.

`RUN echo "$TOKEN"`, shell tracing (`set -x`), or writing credentials to `LABEL` also creates leak paths. Build checks may warn on suspicious variable names (`SecretsUsedInArgOrEnv`), though these are heuristic checks and cannot substitute for real secret scanning.

### 3.3. Copying Package Manager Auth Files

Example:

~~~dockerfile
# Wrong: token can remain in the layer even though removed in the next step.
COPY .npmrc /root/.npmrc
RUN npm ci
RUN rm /root/.npmrc
~~~

`.npmrc`, `pip.conf`, `settings.xml`, `.netrc`, `.pypirc`, and cloud credentials often slip into images to pull private dependencies during builds. Prefer BuildKit secret mounts or SSH mounts scoped to exact authenticated steps, using least-privilege tokens and never running untrusted scripts while secrets are mounted.

### 3.4. Inputs Outside the Build Context

Secrets can arrive from base images, intermediate stages, download scripts, Git URLs, package artifacts, or CI configs. `.dockerignore` filters only its applicable context—it does not strip secrets already inside base images, scan registries/caches, or control what `RUN` fetches over the network.

## 4. Detection Strategy: Combining Multiple Perspectives

~~~mermaid
flowchart TD
  A["Identify image by digest<br/>and build path"] --> B["Read Dockerfile / CI config<br/>COPY, ARG, ENV, secrets"]
  A --> C["Scan image filesystem<br/>Trivy secret scanner"]
  A --> D["Inspect image config/history<br/>Env, labels, commands"]
  A --> E["Investigate layers/archives<br/>especially if files were deleted"]
  B --> F["Correlate & classify findings"]
  C --> F
  D --> F
  E --> F
  F --> G{"Real secret or suspected exposure?"}
  G -->|Yes| H["Halt release<br/>revoke/rotate, investigate"]
  G -->|No, with evidence| I["Fix leak path + rescan<br/>store redacted evidence"]
~~~

### 4.1. Pin the Exact Artifact Under Inspection

The scanned image and the released image must be **the exact same artifact**. Mutable tags like `latest` can move between scan and push; for registries, record the `sha256:...` digest along with repository and platform. Multi-platform images can differ between `linux/amd64` and `linux/arm64`; scan every platform you distribute.

~~~bash
# List local images, IDs, and sizes.
docker image ls

# Inspect full metadata of a locally built image.
docker image inspect IMAGE_NAME:TAG

# If pushed, check repository digests (may be empty for images
# built only with --load and no RepoDigests yet).
docker image inspect IMAGE_NAME:TAG --format '{{json .RepoDigests}}'
~~~

Never post raw `inspect` output of suspect images into public tickets: metadata fields may contain credentials.

### 4.2. Inspecting Configuration and History

~~~bash
# Run verbatim only on lab images or images verified free of real secrets.
docker image inspect IMAGE_NAME:TAG \
  --format '{{json .Config.Env}}'

docker image inspect IMAGE_NAME:TAG \
  --format '{{json .Config.Labels}}'

docker history --no-trunc IMAGE_NAME:TAG
~~~

Look for indicators: `TOKEN=`, `PASSWORD=`, `PRIVATE_KEY`, URLs with credentials, `--build-arg`, and commands fetching private artifacts. `docker history` usually records step commands and can expose build args, **yet does not** enumerate every byte inside layers. `inspect` likewise does not inspect source contexts or builder caches.

During live investigations, restrict who can view outputs and filter values before sharing. Record only *location, secret type, masked fingerprint, image digest, and timestamp* in ordinary reports.

### 4.3. Scanning Secrets in the Image Filesystem

A common hands-on tool is **Trivy**, supporting images, filesystems, and Git repositories. In current versions, `--scanners secret` enables secret scanning. Install Trivy from official sources and ensure authorized image access:

~~~bash
# Scan a built or pulled image.
trivy image --scanners secret IMAGE_NAME:TAG

# Export JSON results for CI processing.
# This file can contain sensitive snippets: restrict readers and retention.
trivy image --scanners secret --format json \
  --output secret-findings.json IMAGE_NAME:TAG

# Fail the job when findings violate policy.
trivy image --scanners secret --exit-code 1 IMAGE_NAME:TAG
~~~

Notes:

- By default, some scanners **may exit 0 even when findings exist**. Configure `--exit-code` gates and test failure paths; never equate "scan ran without crashing" with "clean image."
- Trivy applies default rules and exclusions; findings vary by version, config, file type, and secret format. Custom or transformed secrets can miss regex/entropy rules.
- Per secret-scanner documentation, Trivy's image scan traverses the **resulting filesystem tree**; never use that alone as proof that **hidden/deleted layers** are clean.
- Opening reports, scanning archives, and running external tools must occur inside trusted environments without printing tokens to stdout.

### 4.4. Investigating Layers When "COPY Then Delete" Is Suspected

`docker image save` exports an image and its parent layers into an archive. Archives can be huge and contain sensitive bytes; store them only in isolated, access-restricted directories and clean them up per incident response procedures.

~~~bash
docker image save --output suspect-image.tar IMAGE_NAME:TAG
tar -tf suspect-image.tar
~~~

Depending on the image store and export format, archives contain `layer.tar` files or OCI blobs. In Docker archives containing `layer.tar`, extract **inside a lab/quarantine directory** and list each layer for suspect filenames:

~~~bash
mkdir -p image-unpacked
tar -xf suspect-image.tar -C image-unpacked

find image-unpacked -type f -name layer.tar -print

# List only matching filenames; never print secret values.
find image-unpacked -type f -name layer.tar -print0 |
  while IFS= read -r -d '' layer; do
    if tar -tf "$layer" | grep -Eq '(^|/)(\.env|lab-token\.txt)$'; then
      printf 'SUSPICIOUS_FILENAME_IN_LAYER: %s\n' "$layer"
    fi
  done
~~~

This uses `find`, `grep`, and Bash. If the archive lacks `layer.tar`, do not conclude "negative"; use tools suited to OCI blob/layer layouts or appropriate forensic procedures. Searching *filenames* is only a lead: secrets may sit under different names, inside archives, or in metadata. To confirm real secrets, authorized responders must inspect contents inside an isolated environment without leaking samples to logs.

## 5. Lab A — Detecting a Synthetic Secret Remaining in the Final Filesystem

**Objective:** build an image intentionally containing a synthetic string, inspect it with Docker and a custom Trivy config. Work in an empty directory away from repositories holding real credentials.

**Prerequisites:** Docker Engine/Desktop, Docker Buildx, Bash, `tar`, `find`, `grep`; Trivy for the scanner step. Commands work on Linux/macOS/WSL/Git Bash.

### Step 1. Create Synthetic Data

~~~bash
mkdir -p image-secret-lab
cd image-secret-lab

# Completely synthetic value; unlocks no real services.
printf 'LAB_FAKE_TOKEN=TRAINING_NOT_REAL_73154962\n' > lab-token.txt

cat > Dockerfile.visible <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY lab-token.txt ./lab-token.txt
CMD ["sh", "-c", "echo running demo"]
EOF

docker buildx build --load --no-cache --progress=plain \
  -f Dockerfile.visible -t image-secret-lab:visible .
~~~

### Step 2. Verify the File Was Packaged

~~~bash
docker run --rm --entrypoint sh image-secret-lab:visible \
  -c 'test -f /opt/demo/lab-token.txt && echo FOUND_IN_FINAL_FS'

docker history --no-trunc image-secret-lab:visible
~~~

**Expected result:** Prints `FOUND_IN_FINAL_FS`. `history` shows `COPY lab-token.txt`; the `COPY` line alone does not verify file contents, yet combined with the file check pinpoints the cause.

### Step 3. Add a Custom Scanner Rule for Deterministic Lab Results

Synthetic strings may not resemble real tokens and could **miss default scanner rules**. Defining a custom rule matching our training string separates learning the workflow from heuristic tool tuning:

~~~bash
cat > trivy-secret.yaml <<'EOF'
rules:
  - id: training-lab-fake-token
    category: general
    title: "Synthetic secret only for training"
    severity: HIGH
    regex: 'LAB_FAKE_TOKEN=(?P<secret>TRAINING_NOT_REAL_[0-9]{8})'
EOF

trivy image --scanners secret --secret-config ./trivy-secret.yaml \
  image-secret-lab:visible
~~~

**Expected result:** Trivy reports a finding for `training-lab-fake-token` at `opt/demo/lab-token.txt` (exact displayed path may vary slightly by version). If the scanner fails to run, check image access permissions, Trivy version, YAML syntax, rule ID, and default exclusions. **Never** skip a broken scanner and mark PASS.

**Explanation:** This confirms the scanner inspected the surviving file in the final filesystem and matched the rule. It does not prove all other layers or metadata of other images are clean.

## 6. Lab B — File Absent From Container Yet Present in Layer

### Step 1. Build a Deliberately Flawed Image

~~~bash
cat > Dockerfile.deleted <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY lab-token.txt ./lab-token.txt
RUN rm ./lab-token.txt
CMD ["sh", "-c", "echo running demo"]
EOF

docker buildx build --load --no-cache --progress=plain \
  -f Dockerfile.deleted -t image-secret-lab:deleted .

docker run --rm --entrypoint sh image-secret-lab:deleted \
  -c 'test ! -e /opt/demo/lab-token.txt && echo ABSENT_IN_FINAL_FS'
~~~

**Expected result:** Prints `ABSENT_IN_FINAL_FS`. This represents a **false negative if you inspect only the merged filesystem**. `RUN rm` does not undo the `COPY` layer.

### Step 2. Inspect Layers in the Archive (Traditional Docker Archive)

~~~bash
docker image save --output lab-deleted.tar image-secret-lab:deleted
mkdir -p lab-deleted-unpacked
tar -xf lab-deleted.tar -C lab-deleted-unpacked

find lab-deleted-unpacked -type f -name layer.tar -print0 |
  while IFS= read -r -d '' layer; do
    if tar -tf "$layer" | grep -Eq '(^|/)lab-token\.txt$'; then
      printf 'FOUND_IN_HISTORICAL_LAYER: %s\n' "$layer"
    fi
  done
~~~

**Expected result:** When `docker image save` produces a Docker archive with `layer.tar` files, one layer contains `lab-token.txt`, while a subsequent layer may hold the matching whiteout. `image-secret-lab:deleted` hides the file in the merged filesystem, yet the `COPY` layer still stores the data. If no `layer.tar` is found, run `tar -tf lab-deleted.tar` first: it may be an OCI/blob layout—**never** interpret "no output" as proof of safety.

**Cross-check:** Scan `image-secret-lab:deleted` with Trivy using the same lab config. The finding from the masked file may not appear because the tool focuses on the final filesystem. This illustrates why layer/history checks are essential whenever Dockerfiles or investigations indicate a file was previously copied.

## 7. Lab C — Fixing the Workflow With Minimal Context and BuildKit Secret Mounts

**Objective:** Keep secret files out of the build context and image. When builds genuinely need a token to fetch private dependencies, supply it ephemerally to that exact step via `--secret`. This lab makes no network calls; it verifies only mount presence.

~~~bash
# Continue inside image-secret-lab.
mkdir -p app
printf 'This is a demo application artifact\n' > app/README.txt

# Context allowlist: includes only app/, excludes lab-token.txt.
cat > .dockerignore <<'EOF'
*
!app/
!app/**
EOF

cat > Dockerfile.safe <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY app/ ./app/
RUN --mount=type=secret,id=training_token,required=true \
    sh -eu -c 'test -s /run/secrets/training_token; echo "mount available for this step"'
CMD ["sh", "-c", "cat /opt/demo/app/README.txt"]
EOF

docker buildx build --load --no-cache --progress=plain \
  --secret id=training_token,src=lab-token.txt \
  -f Dockerfile.safe -t image-secret-lab:safe .

docker run --rm --entrypoint sh image-secret-lab:safe \
  -c 'test -f /opt/demo/app/README.txt &&
      test ! -e /opt/demo/lab-token.txt &&
      test ! -e /run/secrets/training_token &&
      echo SAFE_FS_CHECK_PASSED'

trivy image --scanners secret --secret-config ./trivy-secret.yaml \
  image-secret-lab:safe
docker history --no-trunc image-secret-lab:safe
docker image inspect image-secret-lab:safe \
  --format '{{json .Config.Env}}'
~~~

**Expected result:** Build succeeds; `SAFE_FS_CHECK_PASSED` prints; rule `training-lab-fake-token` finds no synthetic file in the final filesystem; history and config hold no synthetic token value. Any other finding from default rules should be investigated independently rather than ignored.

**Why this improves security:** Secrets supplied via `--secret id=...,src=...` mount temporarily only inside `RUN` steps declaring `--mount=type=secret`; the Dockerfile uses neither `COPY` nor `ENV` for the token. `.dockerignore` keeps the lab file out of the standard context. Because BuildKit still allows the process inside that step to **read** the secret, grant it only to trusted build code using short-lived, least-privilege tokens. If a build script deliberately copies or logs the token, a secret mount will not stop it.

**Proper negative verification:** Scan the filesystem, cross-check Dockerfile/`.dockerignore`, inspect config/history, and audit cache exports and secret mounts. To confirm no layer leak occurred, inspect the safe image archive as in Lab B. A tool printing "0 findings" does not replace these checks.

> **Important:** `image-secret-lab:visible` and `image-secret-lab:deleted` remain in your local image store until removed. Building a clean image does not revoke old images or erase remote registries, caches, or exported tars. This lab uses synthetic data; in real incidents, always revoke tokens suspected of exposure.

## 8. Integrating Detection Into CI/CD

Practical policies operate across three stages:

1. **Pre-build:** scan source code and workspaces, lint Dockerfiles and ignore files, block real secrets from entering repos/contexts, and never pass release secrets to untrusted pull requests.
2. **Post-build, pre-distribution:** scan **the exact image being released**, audit metadata/history, and inspect high-risk layers. Bind results to commit, digest, platform, builder, and scanner config.
3. **Post-push or in-registry:** re-scan by digest, rerun periodic checks when scanner rules update, restrict pull rights, enforce retention, and verify provenance/SBOMs while protecting registries. For multi-platform images, collect evidence per platform or use tooling verified to inspect the full index.

### Pre-Push Gate Example

~~~bash
#!/usr/bin/env bash
set -euo pipefail

IMAGE_REF="registry.example.invalid/team/app:ci-example"

# Build on a managed runner using verified source only.
docker buildx build --load --no-cache -t "$IMAGE_REF" .

# Minimal scan (secrets only). --exit-code 1 fails CI if findings appear.
trivy image --scanners secret --exit-code 1 "$IMAGE_REF"

# Add org-mandated config/history checks;
# halt before push if any check fails.
# Push only after all gates PASS.
docker push "$IMAGE_REF"
~~~

This is a **logic skeleton**, omitting registry login, permissions, layer inspection, and org release policies. With multi-platform builds, `--load` cannot load all platforms together on some drivers; teams typically push to a restricted internal staging registry, scan each platform digest, and **promote** verified digests to distribution. Never rely on `latest` as the sole identifier connecting scan and release steps.

### Gate Decision Definitions

| Condition | Pipeline Behavior | Audit Trail |
| --- | --- | --- |
| Scanner fails, times out, or lacks image read access | **FAIL CLOSED**, block release | Exit code and redacted tool error |
| Unclassified finding suspected to be a real secret | Halt release; escalate to authorized responders | Rule ID, path, digest, timestamp; never raw value |
| Verified false positive | Narrow exception by rule/file/digest or policy, with approver and expiry | Justification, evidence, review date |
| Zero findings and mandatory metadata/layer checks PASS | Proceed to SBOM, vulnerability, provenance, and signing gates | Scanner version, config, digest, commit |
| Secret discovered in an already-published image | Trigger incident response, revoke/rotate credential, halt promotion | Incident ID, registry/cache scope, action taken |

Control where JSON reports are stored: scanners may record file paths, snippets, or sensitive context. Never commit scan outputs to Git, attach raw reports to public issues, or print tokens in CI logs to "debug."

## 9. Handling False Positives and False Negatives

| Indicator | How to Verify | Right Decision |
| --- | --- | --- |
| Test file holds API-key-like string | Verify permissions/validity via approved inventory process; check test docs | If truly synthetic, add a narrow exception; never ignore the whole app folder |
| Scanner missed a file removed via `RUN rm` | Read Dockerfile/history; inspect layers/archives | Never mark clean without layer inspection |
| Connection string password is encoded | Inspect config generation commands, variable sources, and encoding | Never treat base64 or URL encoding as secret protection |
| Secret inside binary, compressed archive, or encrypted output | Scanner may skip or fail to decode; inspect build steps and artifacts | Add specialized checks or safe manual investigation |
| Token in `Config.Env` while filesystem scan shows 0 | Inspect image metadata/config separately | Treat as an active secret in image config |
| `.npmrc` exists without a token | Check whether it holds real credentials or public registry config | Classify by content and source, not filename alone |
| Overly broad scanner exclusions or broken ruleset | Check scanner config/rule version, allowlists, skipped files | Fix policy, rescan, invalidate prior PASS results |

**Why combine multiple checks?** Secret scanners rely on patterns/heuristics, Dockerfile reviews examine intended build logic, `inspect` reads metadata, and layer inspection checks raw bytes inside the image archive. Each covers one piece of truth and can miss the rest.

## 10. Responding When a Real Secret Is Found in a Published Image

Suppose operations discovers a private key inside an image pushed to a registry and pulled by clusters. Treat it as **suspected credential compromise**—do not wait for proof of exploitation before acting.

1. **Contain:** halt pipeline promotion, restrict image pull rights per IR policy, and record image digest, tags, repository, clusters/workloads, push/pull timestamps, cache exports, and related attestations/logs.
2. **Revoke and rotate:** invalidate the exposed token/key/password, issue new credentials, and update consumers. Prioritize high-privilege or long-lived credentials urgently.
3. **Preserve minimal evidence:** store metadata, redacted fingerprints, audit logs, and investigative records in restricted storage; never copy raw secrets into tickets, chat, or CI artifacts.
4. **Fix root cause:** narrow context and `COPY`, remove sensitive `ARG`/`ENV`, adopt secret mounts, and isolate untrusted builds. Rescan rebuilt images, history, layers, and caches.
5. **Rebuild and ship a new digest:** rebuild from clean sources/credentials, scan and approve the artifact, roll out deployments, and sign/verify provenance per policy.
6. **Handle old copies:** delete/quarantine affected digests per registry policy, and address caches, runner/node local images, and replicas. **Deleting a tag or removing the file in a later commit does not recall already-pulled copies**; credentials must still be rotated.
7. **Post-incident monitoring:** review credential usage logs, registry access events, and target systems; document root cause, update policies, and add regression tests using synthetic secrets.

### Redacted Detection Report Template

~~~text
Incident ID: SEC-IMAGE-EXAMPLE
Image: registry.example.invalid/team/service@sha256:<digest-redacted>
Platform: linux/amd64
Detected surface: historical layer, file /root/.npmrc
Secret type: package-registry credential
Value: [REDACTED]
Fingerprint: [approved non-reversible identifier]
Evidence: Dockerfile COPY step + restricted layer scan
Exposure: pushed to internal registry; pull audit pending
Immediate action: revoke/rotate credential; block promotion
Owner: platform-security + service-owner
Rebuild requirement: new digest; scanner and layer checks PASS
~~~

Never share a weak hash of a short password that could be brute-forced as a fingerprint; use a non-reversible identifier or approved internal lookup reference.

## 11. Pre-Release Image Audit Checklist

| Check | Verification Question | Evidence |
| --- | --- | --- |
| Build context | Does `docker build` receive only needed directories? Are `.dockerignore` and Dockerfile-specific ignores properly placed? | Build command, ignore files, `COPY`/`ADD` list |
| Secret sources | Any `ARG`/`ENV`, `.npmrc`/`.env`/SSH keys/cloud creds in source or context? | Dockerfile review, source scan, secret store policy |
| Builder privileges | Are real secrets passed to PRs or shared builders? | Runner/IAM permissions, job secret scopes |
| Final image | Did the secret scanner inspect the **exact digest/platform** with full rules? | Restricted report, scanner version/config |
| Metadata | Do `Config.Env`, labels, or history expose values or sensitive paths? | Redacted `inspect`/`history` outputs |
| Earlier layers | Any `COPY`/`ADD` of credentials before `rm`? Were layers inspected if suspected? | Dockerfile diff, archive investigation |
| Multi-stage/cache | Are credentials in intermediate stages exported separately or caches shared? | Build outputs, cache export rules, builder config |
| CI gates | Do scanner errors or unresolved findings halt release? | Job exit status, policy-as-code, redacted logs |
| Leak response | Are revoke/rotate, quarantine, and digest deployment updates ready? | Incident playbook and verification records |

**Lab completion criteria:** (a) prove the synthetic file exists in `visible`; (b) prove the file disappears from `deleted`'s running container yet its path appears in the layer archive; (c) build `safe` using `--secret` with zero synthetic string in filesystem/config/history; (d) accurately state each check's limits; (e) explain why real secrets must be rotated whenever exposure is plausible.

## 12. Self-Assessment Questions

**Question 1.** An image runs `COPY .env /app/.env` then `RUN rm /app/.env`. Final filesystem scanning finds 0 issues. Can you approve release immediately?

**Question 2.** `docker image inspect` reveals `DB_PASSWORD` in `Config.Env`. Why is having `.dockerignore` exclude `.env` in the repository still insufficient?

**Question 3.** If a Dockerfile declares only `ARG NPM_TOKEN` (no `ENV`), is passing a real token via `--build-arg` permitted?

**Question 4.** A multi-stage build's final stage contains no credentials, yet CI exports build cache to a shared registry. What else needs checking?

**Question 5.** Why should raw scanner reports and suspect image archives never be uploaded to public issues?

### Suggested Answers

1. Not yet. The file may survive in an earlier layer; check the Dockerfile, layers, and related outputs/caches.
2. `.dockerignore` filters only the build context; it neither prevents variables passed into `ENV`, fixes base images, nor removes already-published metadata.
3. No. Build arguments are not for secrets; use BuildKit secret mounts, least-privilege tokens, and trusted build code.
4. Cache read/write permissions, potential secrets in cached stages, cache export settings, builder isolation, and any distributed artifacts.
5. Reports and archives can contain the credentials themselves, internal paths, or exploitable patterns; retain and share strictly under security procedures.

## 13. References

- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mounts and risks of build arguments for credentials.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `RUN`, `ARG`, `ENV`, and multi-stage behavior.
- [Docker Docs — SecretsUsedInArgOrEnv build check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): detecting suspicious build argument or environment variable names.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): context scope and `.dockerignore` rules.
- [Docker Docs — docker image save](https://docs.docker.com/reference/cli/docker/image/save/): exporting images and parent layers.
- [Trivy Docs — Secret scanning](https://trivy.dev/docs/latest/guide/scanner/secret/): secret scanning, default/custom rules, and scan path scope.
- [Trivy Docs — CLI image](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/): `--scanners`, `--secret-config`, `--exit-code`, and output formats.

**Key takeaway:** "Seeing no secret in a running container" is only one check. Concluding an image is ready for release requires tracing source/context, scanning the filesystem, inspecting config/history, checking layers when deletions appear, evaluating caches, and tying evidence to **the exact artifact digest**. Whenever real secrets leave a trust boundary, prioritize **revocation/rotation**, investigate exposure scope, and rebuild under a fresh digest.
