# Immutable Tags and Image Replacement Control

> **Chapter:** Protecting the Registry  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security does not stop at writing a Dockerfile, scanning vulnerabilities, generating an SBOM, or signing an image. After an artifact passes security gates, the registry must prevent **replacing the release's content with a different image** without deployers realizing it. This lesson establishes controls for tags, digests, push permissions, promotion workflows, and runtime image verification in Kubernetes.

## Learning Objectives

Upon completion, learners will be able to:

1. Distinguish **tags (mutable reference names)**, **manifest digests**, and **OCI image index digests**; describe precisely what happens when a tag is reassigned to another image.
2. Explain which replacement vectors **tag immutability** stops and which it does not; distinguish overwrite-prevention policies from deletion protection, retention, signatures, and registry access permissions.
3. Design image publish/promote workflows that never reuse release tags, using digests for SBOM/CVE scanning, signing, approval, and deployment—eliminating *time-of-check/time-of-use* (TOCTOU) flaws.
4. Practice on a **temporary local registry** to observe mutable tags, manifest digests before/after pushes, and the effect of pulling by digest without real credentials.
5. Inspect tag immutability on Harbor/Amazon ECR, verify evidence of rejected replacements, monitor audits, and handle scenarios where a registry is overwritten or a release tag is deleted.
6. Reconcile approved digests against running Deployments/Pods, especially with multi-architecture images and Kubernetes caching/pull policies.

**Scope and Safety:** Examples use dummy repositories `registry.example.invalid` or `localhost:5000`. Never overwrite tags, repositories, or production services. Cloud/Harbor policy operations apply only within authorized sandboxes; the self-run `registry:2` lab runs unauthenticated, so bind strictly to loopback and never expose it to a network.

## 1. The Problem: One Tag, Two Different Contents

Suppose a pipeline builds an image tagged `orders-api:1.7.0`:

1. 09:00: CI builds image **A**, runs CVE/SBOM scans, verifies signatures, and pushes `orders-api:1.7.0` to the registry.
2. 09:15: Security approves image A.
3. 09:30: A buggy job or an account with push access writes image **B** onto the exact same tag `orders-api:1.7.0`.
4. 10:00: Kubernetes schedules new Pods from `orders-api:1.7.0`; one node pulls image B while another node may still run cached image A.

Throughout this sequence, the deployment file still reads **the exact same tag**. If controls compare only `:1.7.0`, they fail to notice that the running code changed.

~~~mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant R as Mutable registry
    participant S as Security gate
    participant K as Kubernetes
    CI->>R: Push image A with tag v1.7.0
    R-->>CI: v1.7.0 -> digest A
    S->>R: Inspect A, PASS
    CI->>R: Push image B with same tag v1.7.0
    R-->>CI: v1.7.0 -> digest B
    K->>R: Pull v1.7.0
    R-->>K: Returns B (different from approved artifact)
~~~

This is more than an accidental version mix-up. When an attacker gains push rights to a registry or steals a CI token, mutable tags allow swapping a scanned/signed artifact for a non-compliant one while retaining the trusted release name.

**Protection goal:** Approved artifacts must hold an **immutable identity**, release tag states must be protected against unauthorized substitution, and deployment platforms must enforce that exact identity.

## 2. Tag, Digest, and Image Index — Three Concepts Not to Conflate

### 2.1. A Tag Is a Reference Name

Example:

~~~text
registry.example.invalid/team/orders-api:1.7.0
    repository: registry.example.invalid/team/orders-api
    tag:        1.7.0
~~~

Tags are human-friendly labels. In many registries, tags **can** be recreated, updated, or repointed from artifact A to artifact B depending on user permissions and repository policies. Even `:latest` is just an ordinary tag name, not a guarantee that the artifact is "the latest and safest".

**There is no universal rule that registries automatically forbid overwriting semver-shaped tags.** You must enable or verify the product's immutability policy.

### 2.2. A Digest Is a Content-Based Identifier

A digest reference:

~~~text
registry.example.invalid/team/orders-api@sha256:<64_HEX_CHARS>
~~~

`sha256:...` identifies the manifest or image index bytes matching that digest. If the object's bytes change, the digest changes. An attacker cannot silently craft different content with the **same valid digest** to pass cryptographic integrity checks; however, a digest **does not itself state** who built the image, whether it has CVEs, or whether it will stay downloadable forever.

**Note:** A manifest/index digest **differs** from the image config digest (often displayed by tools under `.Id`), layer hashes, and SBOM file hashes. Always ensure you compare objects of the same type.

### 2.3. For Multi-Architecture Images, a Tag Can Point to an Index

~~~mermaid
flowchart TB
    T["team/orders-api:1.7.0<br/>tag"] --> I["Index digest I<br/>linux/amd64 + linux/arm64"]
    I --> M1["Manifest digest A<br/>linux/amd64"]
    I --> M2["Manifest digest B<br/>linux/arm64"]
    M1 --> L1["Config and layers amd64"]
    M2 --> L2["Config and layers arm64"]
    I -. "may include" .-> AT["Attestation descriptor<br/>unknown/unknown"]
~~~

Release tags for multi-platform images should usually pin to the **root index digest**. Runtimes on AMD64 and ARM64 select the matching manifest from that index. Scanning, signing, or pinning only the AMD64 leaf manifest while claiming "the entire release is protected" leaves ARM64 unchecked. Do not mistake `unknown/unknown` attestation descriptors for runnable architectures.

Some tags point directly to a **single manifest** without an index. Inspect the actual media type or registry response before assuming `.manifests[]` exists in scripts.

### 2.4. Complementary Mechanisms

| Mechanism | Primary Guarantee | Does **Not** Guarantee |
| --- | --- | --- |
| **Registry tag immutability** | Registry rejects rebinding a protected tag to a different artifact per policy | No CVEs, that admins cannot change policies, or that artifacts cannot be deleted on every system |
| **Pinning images by digest** | Kubelet/engine requests the exact artifact specified by digest, immune to tag drift | That the object always remains in the registry, trustworthy origin, or that tags weren't changed |
| **Signatures/attestations with digest subject** | Verifies signed claims bound to a specific digest and accepted signer identity | Complete scanner coverage/no false negatives, or registry data durability |
| **Least-privilege push/delete/policy rights** | Reduces risk of compromised accounts altering repositories | Does not eliminate code bugs, misconfigurations, or compromised admin accounts |
| **Audits, retention, backups** | Detects and investigates changes; helps preserve or restore artifacts | Does not replace proactive pre-push/pre-deploy controls |

**Sound model:** Combine **both** immutable release tags, digests for identification/approval/deployment, signature/attestation verification, tight IAM, auditing, and retention. Never pick one control and discard the rest.

## 3. What Does Tag Immutability Actually Prevent?

Tag immutability is a registry-side policy prohibiting a previously written, protected tag from being rebound/overwritten by a push or equivalent operation.

### Governed Tag Lifecycle States

~~~mermaid
stateDiagram-v2
    [*] --> Unused: Tag does not exist yet
    Unused --> BoundA: Push artifact A -> release-1.7.0
    BoundA --> BoundB: MUTABLE registry: push B to same tag
    BoundA --> Rejected: IMMUTABLE registry: push B to same tag
    Rejected --> BoundA: Artifact A retains old tag
    BoundA --> Removed: Deleted if permissions/policy permit
    Removed --> Reused: Name reused if policy and registry permit
~~~

When immutability is enabled, **replacement** operations must fail. However, **tag deletion**, **manifest deletion**, **rule edits**, **disabling policies**, **replication**, **garbage collection**, and **reusing a tag name after deletion** depend on the specific registry and permissions. Never infer from "immutable" that artifacts are stored indefinitely.

Examples:

- **Harbor:** Supports *project-level tag immutability rules* by repository/tag. Per Harbor documentation, artifacts bearing protected tags cannot be overwritten or deleted by policy-blocked actions; other tags on the same artifact may behave differently.
- **Amazon ECR:** `IMMUTABLE` mode rejects pushes to an existing tag in the repository, typically returning `ImageTagAlreadyExistsException`. ECR also offers wildcard exclusion filters on supported versions/interfaces; check matching tag scopes and image delete rights separately.
- **Simple Distribution registry** (such as running `registry:2` locally): by default **does not** protect tags from overwrites; it works well for reproducing the problem, not as an example of a secure production deployment.

### Three Lifecycle Facts

1. **Immutable tag does not mean permanently stored artifact:** the digest remains bound to its bytes, yet manifests can still become unretrievable after deletion/GC workflows or access changes.
2. **Immutable tag does not prove the artifact is right:** the **initial** push could already be a buggy/malicious image; verification gates are needed before creating the release tag.
3. **Immutable tags are scoped:** certain repositories/tag patterns are protected while others are not; exclusion rules and accounts able to alter policies are part of the attack surface.

## 4. Threat Model When Tags Are Mutable

| Scenario | What Happens? | Potential Consequence | Primary Controls |
| --- | --- | --- | --- |
| CI job reruns and reuses `v1.7.0` | Existing tag now points to a new digest | Approved build is no longer what deploys | Immutable release tags, unique tags per build, digest pinning |
| Release bot token leaks | Attacker pushes a different image to a trusted tag | Supply-chain compromise | Short-lived credentials, repo-scoped push, MFA for humans, CI identity, immutability |
| Image scanned by tag, later deployed by tag | Tag moves between scan and deploy (*TOCTOU*) | Running code differs from scanned code | Resolve digest post-push; scan/sign/deploy using that same digest |
| Tags immutable, yet policy can be edited | Authorized principal disables immutability and overwrites | Policy bypass | Separate admin permissions, approvals, policy-as-code, audit/alerts |
| Approved tag or manifest deleted | New deploys cannot pull pinned image | Availability/rollback failure | Retention, deletion protections, DR replicas, tested restores |
| Cross-registry promotion alters manifest bytes | Target digest differs from source digest | Signatures/scans bind to wrong digest | Inspect target digest post-promote; re-sign/attest if subject changed |
| Only one leaf signed, new index released | ARM64/AMD64 differences left uncovered | Unchecked platform risk | Pin root index, map per-platform manifests, verify per-platform SBOMs |
| Nodes run cached images from old tag | Replicas in the same Deployment run mismatched images | Inconsistency bugs, harder triage | Deploy by digest, inspect Pod `imageID`s and `imagePullPolicy` |
| Registry logs tampered with or missing | Cannot tell who changed tags/policies | Hard to investigate and attribute | Ship audits externally, SIEM, retention/alerts |

**Prioritize prevention before push** rather than hoping to detect post-overwrite; still maintain auditing since privileged admins or replication systems remain risk vectors.

## 5. Secure Release and Promotion Workflow

Never pass a single tag like `stable` or `v1.7.0` through "unscanned" → "scanned" → "production" by repeatedly overwriting it with different images. Instead:

~~~mermaid
flowchart LR
    C["Reviewed commit"] --> B["Build image<br/>candidate digest C"]
    B --> Q["Quarantine registry<br/>restricted read access"]
    Q --> S["CVE/secrets scan<br/>SBOM & provenance"]
    S --> P{"Gates pass?<br/>Signer, policy, platform"}
    P -->|No| STOP["Keep in quarantine<br/>do not create release tag"]
    P -->|Yes| PRO["Promote artifact<br/>to release registry"]
    PRO --> D["Capture target digest R<br/>and verify"]
    D --> I["Create IMMUTABLE<br/>release tag"]
    I --> SIG["Sign/attest subject R<br/>if not already present"]
    SIG --> K["Deploy repo@sha256:R<br/>reconcile runtime"]
~~~

### 5.1. Non-Negotiable Rules

1. **Build each candidate artifact once:** every build gets a unique identifier (commit, build number). Reruns create new artifacts/digests; never overwrite published release tags.
2. **Record the digest before scanning:** resolve the tag to `repository@sha256:...` after pushing to quarantine. Use that exact digest for vulnerability scans, SBOMs, secret scans, policy checks, and approval records.
3. **Never trust "scan by tag" then "deploy by tag":** the tag can change between steps. Verify the target digest right before release creation, and publish/deploy by digest.
4. **Promote, never silently rebuild:** rebuilding "the same commit" does not guarantee identical bytes. Promote the verified artifact to the release registry. If copying alters the manifest/index digest, treat the target artifact as a new object and re-verify/re-issue attestations.
5. **Create release tags once:** immutability policies must be active **before** letting release bots write tags. If a tag already exists pointing to another digest, **FAIL**—never auto-delete and re-push.
6. **Sign and verify against the exact subject:** signatures/attestations must bind to the policy-specified root/leaf digest and trusted CI identity. Re-verify signatures post-promotion whenever target digests change.
7. **Deploy by digest:** e.g., `image: registry.example.invalid/team/api@sha256:<digest>`. Version tags remain useful for humans, never as the authoritative byte specifier for workloads.
8. **Preserve rollback paths:** retention/backups must protect prior image digests for the required window regardless of whether mutable release tags move.

### 5.2. Relationship Between Tags, Versions, and Promotion

| Name / Identifier | Proper Usage | Avoid |
| --- | --- | --- |
| `build-8721-a1b2c3d` | Unique candidate in build/quarantine repo only | Re-pushing same tag for new builds |
| `v1.7.0` | Immutable release tag bound to one approved digest | Overwriting for minor fixes; cut `v1.7.1` instead |
| `stable` | Optional mutable alias in a separate namespace for discovery/metadata only | Using as deployment identity; assuming alias always points to approved build |
| `repo@sha256:DIGEST` | Identifier for audits, scans, signing, deploys, and rollbacks | Confusing index digest with config ID/leaf digest |

If an organization requires mutable aliases like `stable` or `prod`, govern them under a separate policy and **never treat them as immutable release tags**. Control alias mutation rights, audit all changes, and keep deployments pinned to approved digests.

## 6. Lab A — Observing Mutable Tags on a Local Registry

**Objective:** Prove firsthand that a tag can change digests without changing names, while an old digest still resolves to previously pushed content **as long as the artifact remains stored**.

**Prerequisites:** Docker Engine/Desktop, Bash (Linux/macOS/WSL/Git Bash), `curl`, `awk`, `tr`, and ability to pull public images. No cloud account needed. Never run these commands against shared or production registries.

> **Lab warning:** A local `registry:2` runs **unauthenticated HTTP**. Bind strictly to `127.0.0.1:5000` and **never** use private images or real credentials. If port 5000 or the container name is already in use, do not overwrite/delete existing services; pick an isolated host/port you control.

### Step 1. Start a Loopback-Only Test Registry

~~~bash
set -euo pipefail

# Ensure no other service occupies port 5000 before running.
# No mounted volume: lab data disappears when the container stops.
docker run -d --rm \
  --name immut-tag-lab-registry \
  -p 127.0.0.1:5000:5000 \
  registry:2

# Retry after container startup if the initial request is too early.
curl --fail --silent --show-error http://127.0.0.1:5000/v2/

REPO="localhost:5000/immutability-lab/app"
TAG_REF="$REPO:release"
~~~

`/v2/` returning success (typically `{}`) confirms the API endpoint. If Docker blocks HTTP loopback pushes in your setup, consult Docker daemon docs; never disable TLS or configure insecure registries on organizational networks just for a lab.

### Step 2. Define a Helper to Read Tag Digests from the Registry

Distribution API v2 returns the `Docker-Content-Digest` header when querying manifests. Specify `Accept` headers for OCI/Docker media types; otherwise you may receive a different representation or an error.

~~~bash
tag_digest() {
  curl --fail --silent --show-error --head \
    -H 'Accept: application/vnd.oci.image.index.v1+json,application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,application/vnd.docker.distribution.manifest.v2+json' \
    'http://127.0.0.1:5000/v2/immutability-lab/app/manifests/release' |
    tr -d '\r' |
    awk 'tolower($1) == "docker-content-digest:" {print $2; exit}'
}
~~~

**Note:** This queries a **local HTTP** test registry, not a template for calling authenticated/TLS production registries directly. Most enterprise registries require separate authentication. Some registries enforce specific header/media-type rules; if output is empty, inspect HTTP status and product docs rather than assuming the digest is absent.

### Step 3. Push Image A to the `release` Tag

~~~bash
# Public image, purely exercise data.
docker pull alpine:3.21
docker tag alpine:3.21 "$TAG_REF"
docker push "$TAG_REF"

FIRST_DIGEST="$(tag_digest)"
[[ "$FIRST_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  { echo "FAIL: could not retrieve FIRST_DIGEST" >&2; exit 1; }

printf 'TAG=%s\nFIRST_DIGEST=%s\n' "$TAG_REF" "$FIRST_DIGEST"
~~~

**Expected:** The `release` tag initially resolves to manifest digest A. The digest queried from the registry post-push is authoritative evidence; never guess hashes from Dockerfiles, Git commits, or tar archives.

### Step 4. Push Image B to the **Same Tag** Without Renaming

~~~bash
docker pull busybox:1.36
docker tag busybox:1.36 "$TAG_REF"
docker push "$TAG_REF"

SECOND_DIGEST="$(tag_digest)"
[[ "$SECOND_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  { echo "FAIL: could not retrieve SECOND_DIGEST" >&2; exit 1; }

test "$FIRST_DIGEST" != "$SECOND_DIGEST" || {
  echo "FAIL: digest did not change, review lab steps" >&2
  exit 1
}

printf 'SAME_TAG=%s\nOLD=%s\nNEW=%s\n' \
  "$TAG_REF" "$FIRST_DIGEST" "$SECOND_DIGEST"
echo "PASS: mutable registry allowed replacing image under the same tag"
~~~

**Expected result:** The second push succeeds, `localhost:5000/immutability-lab/app:release` keeps the exact same name, yet `SECOND_DIGEST` differs from `FIRST_DIGEST`. This proves mutable tags allow **changing the tag→digest mapping**.

If the second push is rejected, check whether it failed due to real **immutability** or simply auth, networking, Docker config, or an existing policy; never count an unrelated error as an immutability PASS.

### Step 5. Observe Digest-Based References

~~~bash
# Two distinct references, independent of where the release tag currently points.
docker pull "$REPO@$FIRST_DIGEST"
docker pull "$REPO@$SECOND_DIGEST"

# Alpine has /etc/alpine-release; official BusyBox usually lacks it.
docker run --rm --entrypoint /bin/sh "$REPO@$FIRST_DIGEST" \
  -c 'test -f /etc/alpine-release && echo OLD_IS_ALPINE'
docker run --rm --entrypoint /bin/sh "$REPO@$SECOND_DIGEST" \
  -c 'test ! -f /etc/alpine-release && echo NEW_IS_BUSYBOX'
~~~

**Expected:** `OLD_IS_ALPINE` and `NEW_IS_BUSYBOX`. In a freshly started local registry, the older manifest remains fetchable by digest until deleted/garbage collected. **Never treat pulling an old digest as a permanent storage guarantee:** registries with lifecycle/GC rules can purge artifacts, so retention must be managed for reliable rollbacks.

**Why it matters:** A scanner might have inspected digest A, while a later deployment referencing `:release` pulls B; deploying `$REPO@$FIRST_DIGEST` explicitly requests artifact A (while it still exists).

### Step 6. Clean Up Lab Resources

~~~bash
# Stop only the lab container you created.
# The container uses --rm so the temporary registry vanishes on stop.
docker stop immut-tag-lab-registry
~~~

Never run `docker system prune`, remove unowned images/volumes, or delete real repositories to "clean up a lab". Pulled images in your local Docker store may remain; verify exact names/digests and local policy before removing them.

## 7. Lab B — Verifying and Applying Tag Immutability Policies on Managed Registries

**Objective:** Distinguish actual overwrite behavior from overwrite-prevention policies. Lab A showed a default mutable registry; Lab B requires a **sandbox registry supporting immutable tags** and authorized permissions to configure/observe it.

### 7.1. Amazon ECR: Repository in `IMMUTABLE` Mode

**Read-only check** for existing policy (replace `REGION` and authorized repository name):

~~~bash
REGION="ap-southeast-1"
REPOSITORY="sandbox/team-app"

aws ecr describe-repositories \
  --repository-names "$REPOSITORY" \
  --region "$REGION" \
  --query 'repositories[0].{name:repositoryName,tagPolicy:imageTagMutability}' \
  --output json
~~~

**Expected:** `tagPolicy` may be `MUTABLE`, `IMMUTABLE`, or a variant with exclusion filters. If exclusion mode is set, inspect **all filter rules** to verify release tags aren't excluded; seeing `IMMUTABLE_WITH_EXCLUSION` does not automatically prove *all* tags are immutable.

**Example admin configuration** (a **policy-modifying** action—never run on existing repositories without approval):

~~~bash
# Run only on your authorized sandbox repository.
aws ecr put-image-tag-mutability \
  --repository-name "$REPOSITORY" \
  --image-tag-mutability IMMUTABLE \
  --region "$REGION"
~~~

When active, pushing **different content** to an existing tag must fail, typically with `ImageTagAlreadyExistsException`. Afterward, verify using the **actual release bot's** permissions and credentials on the sandbox repo, not solely an admin account; record audit events and before/after digests. Enabling immutability does not replace IAM protections on image deletion or policy-editing APIs.

### 7.2. Harbor: Project- and Pattern-Based Tag Immutability

In a dedicated Harbor sandbox project:

1. Navigate to **Projects → [sandbox project] → Policy → Tag Immutability** and create a rule covering the target repositories and release tag patterns (e.g., `v*`, checking wildcard syntax/semantics for your Harbor version).
2. Push artifact A tagged `v1.0.0` using an authorized user/bot.
3. Attempt to push artifact B with a **different digest** onto `v1.0.0`. Expect a policy error; artifact A retains the tag.
4. Push artifact B to a **new tag** `v1.0.1` if permitted, confirming new versions can still be published.
5. Confirm the rule matches intended repositories/tags and **permission to edit/delete the rule** is restricted to designated administrators.

Per Harbor documentation, rules can be scoped by repository and tag pattern; matched tags are immutable with Harbor deletion constraints. Do not assume Amazon ECR or other registries handle deletion identically to Harbor.

### 7.3. Lab B PASS/FAIL Verification Suite

| Check | PASS When | FAIL / Investigate When |
| --- | --- | --- |
| Policy | Rule genuinely matches target repository + release tags | Protects `v*` while releases use `release-2026` |
| First publish | New tag succeeds for authorized actor | Misconfigured policy blocks all pushes |
| Duplicate push | Pushing image B (different digest) to existing tag **is rejected due to immutability** | Push B succeeds or fails only from auth/network |
| Post-attempt digest | Tag still points to digest A | Tag moved to B or returns unexpected digest |
| Authorization | Release bot cannot disable rules, delete releases, or assume admin | Bot token holds permission to alter policies |
| Auditing | Record shows actor, action, resource, result, and timestamp | Missing event or secrets leaked in logs |

**Important:** Seeing "push B failed" **is not enough**. Verify the registry still maps `tag→digest A` and confirm the exact failure reason. If the same credential used for pushing can also alter the policy, the control can be bypassed.

## 8. Lab C — Inspecting Digests and Tags in Kubernetes (Read-Only)

**Objective:** Verify workloads run the exact approved digest rather than drifting tags. Requires `kubectl` and read permissions. This lab runs zero Deployment modifications.

### 8.1. Comparing Two Declarations

**Risky declaration with mutable tag:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
      containers:
        - name: api
          image: registry.example.invalid/team/orders-api:1.7.0
          imagePullPolicy: Always
~~~

`imagePullPolicy: Always` instructs the runtime to check/resolve the tag on container start, **not lock the tag to a fixed digest**. If the tag moves between Pod creations, replicas can receive different images.

**Digest-pinned declaration:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
      containers:
        - name: api
          image: registry.example.invalid/team/orders-api@sha256:<INDEX_DIGEST_64_HEX>
          imagePullPolicy: IfNotPresent
~~~

`<INDEX_DIGEST_64_HEX>` is a placeholder; replace it with the real root digest from the registry post-release. Digest pinning tells Kubernetes to request the exact object; `IfNotPresent` controls whether to skip re-downloading if already cached locally. Where policy demands verifying registry/pull permissions on every start, consider `Always`; it does not alter the pinned artifact identity.

**Defaulting nuance:** Kubernetes typically defaults `imagePullPolicy` to `IfNotPresent` when a non-`latest` tag is set and the field is omitted at creation, whereas `latest` defaults to `Always`. Defaults are applied when the object is created and do not update automatically if tags change later. Thus `IfNotPresent` can expose **image cache** discrepancies, yet neither `Always` nor `IfNotPresent` replaces digest pinning.

### 8.2. Reconciling Deployments and Running Pods

~~~bash
NS="sandbox"
DEPLOYMENT="orders-api"

# Read image references from the Pod template.
kubectl get deployment -n "$NS" "$DEPLOYMENT" \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

# Observe Pods, nodes, references, and runtime-reported imageIDs.
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] as $p
    | ($p.status.containerStatuses // [])[]
    | [
        $p.metadata.name,
        ($p.spec.nodeName // "-"),
        .name,
        .image,
        (.imageID // "-")
      ] | @tsv
  '

# Read-only rollout status check:
kubectl rollout status -n "$NS" "deployment/$DEPLOYMENT"
~~~

**Expected:** The Deployment template contains the approved `repo@sha256:...` and rollout completed. `.imageID` is only a clue: container runtimes may report the root index digest, leaf manifest digest, or another format. For multi-platform images, correlate runtime images, registry root indexes, node architectures, and matching leaf manifests—**never** blindly equate `imageID` with the index digest.

### 8.3. Additional Checks

- Do Deployments in other namespaces, CronJobs/Jobs, DaemonSets, StatefulSets, or `initContainers`/sidecars still reference stale tags/digests?
- Does an admission policy enforce digest-pinned images and verify signatures/trusted signers?
- Does the registry retain the pinned digest so new Pods/rollbacks can still pull it? Are pull credentials least-privileged and rotated?
- For multi-architecture images, are the root index and per-platform leaf SBOMs scanned and signed across all active platforms?
- Running Pods **do not automatically swap code** when a tag changes. Restarts or horizontal scaling can launch new Pods from another tag, so measure both **current state and future exposure**.

## 9. Registry Permission and Operations Policies

Tag immutability works best inside an explicit model of permissions and accountability.

### 9.1. Separating Actors

| Actor | Should Be Allowed | Should Not Be Allowed |
| --- | --- | --- |
| CI builder | Push candidates to assigned quarantine repo; read needed bases | Disable immutability, delete releases, overwrite release tags |
| Security scanner | Pull by digest; write reports/attestations in dedicated scope | Modify release images or registry permissions |
| Release/promote bot | Promote passed artifacts; create **new release tags once**; write valid attestations | Delete/rewrite existing tags, disable audits or policies |
| Kubernetes pull identity | Pull images by digest for authorized namespaces/clusters | Push, delete, or edit immutability rules |
| Registry admin | Govern lifecycles/policies under separate change approvals | Use admin account routinely to build/deploy apps |
| Incident responder | Read audits, lock accounts, quarantine artifacts per playbook | Silently overwrite published tags as a "quick fix" |

Use short-lived credentials or workload identities where feasible; keep registry tokens out of images, Dockerfile `ARG`/`ENV`, logs, and SBOM files. Protect `docker login` credential stores and robot accounts; apply least privilege across repo/tag/namespace push, delete, and policy-admin rights.

### 9.2. Enforce Registry Policies Before Creating Release Tags

**Rule design:** Even with structured release tag names like `vMAJOR.MINOR.PATCH`, never rely solely on CI regex checks. The registry itself must actively enforce immutability across release tag scopes. Exceptions like `latest`, `dev-`, or `nightly` belong outside the release namespace or must be explicitly enumerated and governed separately.

If release A exists and needs a hotfix, publish a **new tag** (`v1.7.1`), a new digest, and a rollout/rollback plan. Never delete and recreate `v1.7.0`, which destroys traceability used in incidents and compliance reports.

### 9.3. Protect Both Deletion and Availability

Many platforms support tag/artifact cleanup, retention, and garbage collection. When configuring:

- Define retention windows for releases, backups, provenance/SBOMs, and signatures aligned with rollback, investigation, and regulatory requirements.
- Restrict rights to delete/force-delete, edit retention, alter policies, or trigger GC.
- Watch **OCI referrers** compatibility: keeping an image while GC deletes its signature/SBOM breaks the verification chain.
- Maintain replicas or disaster recovery plans, and test restores **by digest**, not solely by tag name.
- Enable auditing for pushes, retags, deletes, config edits, policy exemptions, and replication events, shipping logs to a system tamper-resistant against actors holding registry privileges.

## 10. Release Verification in CI/CD: Fail Closed When Tags Already Exist

A pipeline can query the registry API to check tag status pre-publish. However, **checking a tag doesn't exist before pushing does not prevent race conditions**: another actor can push in the gap between check and push. Therefore **only registry-enforced immutability** serves as the authoritative block; CI preflight checks simply improve error diagnostics.

### 10.1. What Makes Up the Release Gate?

~~~mermaid
flowchart TD
    B["Build candidate & push to quarantine"] --> D["Pin candidate digest C"]
    D --> SC["Vuln + secrets scan<br/>SBOM/provenance, platform coverage"]
    SC --> P{"All gates pass?"}
    P -->|No| X["FAIL — do not publish"]
    P -->|Yes| PR["Promote to release registry"]
    PR --> TARGET["Capture target digest R"]
    TARGET --> VERIFY["Verify R, scan/signature subjects"]
    VERIFY --> POL["Registry tag immutability<br/>actively enforced"]
    POL --> TAG["Create new release tag once"]
    TAG --> CHECK["Read-back tag -> R<br/>and audit"]
    CHECK --> DEP["Deploy repo@sha256:R"]
~~~

**At the checkpoint:** If the release tag already exists, halt the release even if someone claims it is "just a small patch". If the system updates a mutable alias, never use the alias as the verification subject, and keep deployed workloads pinned to the signed digest.

### 10.2. Read-Only ECR Check Before Publishing

~~~bash
# Read-only lookup; writes nothing to AWS.
REGION="ap-southeast-1"
REPOSITORY="sandbox/team-app"
TAG="v1.7.0"

# Read repository policy (check exclusions if present).
aws ecr describe-repositories \
  --region "$REGION" \
  --repository-names "$REPOSITORY" \
  --output json

# Check whether the tag is already taken.
# ImageNotFoundException -> not present yet, though doesn't guarantee push succeeds.
aws ecr describe-images \
  --region "$REGION" \
  --repository-name "$REPOSITORY" \
  --image-ids imageTag="$TAG" \
  --query 'imageDetails[0].{digest:imageDigest,tags:imageTags}' \
  --output json
~~~

**Operational usage:** If the tag exists, emit `RELEASE_TAG_EXISTS` and require a new tag. Otherwise, proceed to create the new tag using the **release bot role** inside an immutability-enabled repository. Post-publish, read back `tag→digest` and confirm it matches the approved artifact's digest. If a tag can be swapped without rejection, halt the pipeline and flag a registry misconfiguration.

### 10.3. Evidence Tooling Should Record

| Evidence | Requirement |
| --- | --- |
| Commit/build ID | Reviewed source revision and build pipeline run |
| Candidate digest | Image index/manifest scanned in quarantine |
| Target digest | Actual post-promotion digest in the release registry |
| Release tag | Unique name, immutability status, and matching rule scope |
| Scans | CVE/secrets results for exact digest/platform, SBOM, and tool/version |
| Identity | Signer subject, issuer, signature/attestation verification policy |
| Publish action | Actor, timestamp, repository, before/after digest, overwrite-rejection outcome |
| Deployment | `repository@digest` in manifests and actual runtime image on nodes |
| Rollback/retention | Ability to re-pull approved digests across required retention window |

Never record secrets, registry tokens, PATs, or signing private keys in evidence logs. Checksums on evidence files help integrity, yet still require access/tamper protections so an actor cannot replace both reports and checksums.

## 11. Real-World Scenarios to Solve

### Case A — Release Job Re-Runs After Already Publishing

The first job created `v2.0.0` pointing to digest A. A second run from the same commit picks up an updated base image, producing digest B differing from A. Under an immutable registry, pushing B to `v2.0.0` must fail. **Never** relax the rule "so the rerun succeeds". Decision: if rerun was accidental, publish nothing; if B is a needed fix, publish a new version/tag and require full scanning/approval of B.

### Case B — Emergency Patch Blocked by Locked Tag

Production runs `v1.7.0` (digest A); a critical CVE needs urgent patching within the hour. The right emergency workflow remains: clean rebuild → required scans/checks per incident policy → promote digest B → tag immutable **v1.7.1** → deploy B → monitor and roll back to A **only if A no longer poses the unacceptable risk**. Never overwrite `v1.7.0`, which destroys incident evidence and corrupts audits.

### Case C — Digest Pinned, Yet Registry Purged the Manifest

Old Pods keep running image A, while new nodes fail pulling `repo@sha256:A` because registry GC or storage loss removed it. **Digest pinning guarantees identity, not availability.** Audit retention, registry replicas/mirrors, disaster recovery, and protections for rollback-critical manifests/referrers.

### Case D — Multi-Architecture Image Root Index Changed

A pipeline updates only the ARM64 leaf manifest and pushes to `v3.0.0` again. Root index bytes and digest change even though amd64 didn't. If immutable, the registry must reject replacing the index under an existing tag. When signing/scanning per platform, a new release needs SBOMs, scans, and attestations matching the **new root and every runnable leaf**—never rely solely on the old AMD64 signature.

### Case E — Registry Has Immutability, Attacker Holds Admin Access

An admin token leaks, letting an attacker alter rules/policies and then overwrite tags. **Tag immutability cannot defend against privileges higher than itself.** Actions: revoke the token, isolate config-change events, check independent registry logs, audit `tag→digest` across related releases, verify signatures/attestations, and reconcile running cluster digests.

## 12. Incident Response When Release Tag Replacement Is Suspected

An incident might start from an alert: "`team/api:v1.8.0` shifted from digest A to B" with no valid release.

1. **Trigger incident response:** pause related promotions/deployments; preserve logs and evidence; never immediately delete digest B if that erases forensic artifacts.
2. **Confirm the object:** query the current tag and audit events, comparing against prior release records (repo, digest, timestamp, actor, signer). Verify registry digests match the right media type—don't mix config IDs with manifest/index digests.
3. **Measure blast radius:** list Pods/Jobs/clusters/regions referencing mutable tags or digests; inspect `imageID`/node/platform to tell whether A or B actually ran.
4. **Cut off the replacement vector:** revoke suspect push credentials, lock down bots/actors per playbook, protect policies from edits, and block further overwrites while balancing availability.
5. **Treat artifact B as untrusted:** scan for secrets/CVEs and check SBOMs/signatures/provenance; never execute suspect code on privileged builders.
6. **Controlled recovery:** redeploy verified trusted digests or newly approved builds; never just "reset the tag" and hope nodes pull cleanly. Protect digest/registry retention for rollbacks.
7. **Post-incident review:** inspect access logs, secrets, data changes, lateral movement, persistence, and supply-chain impact. Rotate/revoke potentially exposed credentials per playbook.
8. **Lessons learned:** add immutable tag rules, tighter IAM, release approvals, digest pinning, admission verification, audits/alerts, and a regression test verifying "second push must fail".

> **Distinction:** A tag changing digests can be normal operations for a mutable alias; investigations must know **which tags belong to immutable releases** and which policies apply. Unauthorized digest changes on immutable release tags are a critical signal.

## 13. Registry Audit Checklist Before Enabling Release Access

| Topic | Verification Question | PASS Evidence |
| --- | --- | --- |
| Scope | Which repositories and tag patterns are protected? Any exclusions? | Policy export, tests on matching/non-matching tags |
| Enforcement | Is pushing image B to an existing release tag rejected for the right reason? | Immutability error + unchanged before/after digest |
| Deletion | Can release tags/manifests be deleted, and by whom? | IAM/Harbor rules, retention policies, role verification |
| Policy admins | Who can disable immutability or add exclusions? | Separated RBAC and approvals/audits |
| CI identities | Do build bots push only to quarantine? Are release bots least-privileged? | IAM/robot scopes, short-lived auth |
| Artifact identity | Do build/scan/promote/deploy share the exact digest? | Root/leaf digests, scan reports, deployments |
| Trust | Are signers and subjects verified for signatures/SBOMs/provenance? | Policies and controlled verification logs |
| Multi-platform | Are all permitted platforms scanned and signed per policy? | OCI index mapping, per-leaf SBOMs |
| Kubernetes | Do prod workloads pin `repo@digest` instead of tags alone? | Admission/Deployment/Pod image references |
| Lifecycle | Does the registry retain artifacts/referrers for rollback windows? | Retention, backups, tested digest restores |
| Monitoring | Do alerts catch duplicate tag pushes, config edits, deletes, weird logins? | Audit/SIEM, retention windows, alert owners |
| Incident plan | Are playbooks ready for tag drift or leaked tokens? | Playbook, drills, rollback evidence |

**Lab completion criteria:** (1) demonstrate mutable tags changing digests between two pushes; (2) prove digest pinning retrieves the exact older artifact while retained; (3) explain how ECR/Harbor block overwrites and verify rule scope; (4) distinguish `imagePullPolicy: Always` from digest pinning; (5) propose a fail-closed pipeline and post-incident checklist.

## 14. Self-Assessment Questions

**Q1.** Why isn't tag `release-1.0` an immutable image identity if the registry lacks a tag immutability policy?

**Q2.** An image was scanned under tag `v1.2.3`, then another job pushed digest B onto that tag. If deployment checks compare only tag names, what guarantee is lost?

**Q3.** Does `imagePullPolicy: Always` ensure Deployments using mutable tags run the exact scanned bytes?

**Q4.** If the registry locks release tags, can you skip pinning images by digest and verifying signatures?

**Q5.** An ECR registry uses `IMMUTABLE_WITH_EXCLUSION`. What extra checks are needed to protect `v1.0.0` before declaring PASS?

**Q6.** Why is a failed `docker push` of a new image to the same tag insufficient proof that tag immutability is enforced?

**Q7.** A multi-architecture image has two leaf manifests. Is checking only the AMD64 digest without inspecting the root index enough?

**Q8.** An image is pinned by digest, yet fails to pull after registry cleanup. What piece is missing from the protection model?

**Q9.** A release bot can edit immutability policies and delete manifests. What controls reduce this risk?

**Q10.** When an immutable release needs an urgent fix, should you overwrite the old tag or publish a new tag/digest?

### Suggested Answers

1. Tags are mutable `name→artifact` mappings that can be rebound to different artifacts when the registry permits.
2. Equivalence between the scanned/approved artifact and the image pulled at deploy time is lost (TOCTOU).
3. **No.** `Always` resolves the tag on container creation and can pull a new digest after tag mutation.
4. **No.** Immutability protects registry tag mappings; digest pinning and signatures verify exact byte identity and provenance under policy.
5. Inspect exclusion filters, tag patterns, and test with actual roles; `IMMUTABLE_WITH_EXCLUSION` does not protect all tags unconditionally.
6. A push can fail due to auth, networking, quotas, or registry outages; verify the error reason and confirm the tag still points to the old digest.
7. **No.** The root index changes if ARM64 or manifest structures change; pin the root and verify every runnable platform.
8. Missing retention, replication/backups, deletion policies, and tested digest restores.
9. Separate admin and release bot roles, least privilege, approval for policy edits, external audit shipping, and alerts.
10. Create a **new tag and digest**, scan and approve the new artifact; keep the old tag for traceability unless incident/revocation playbooks dictate otherwise.

## 15. References

- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): relationship between indexes, manifests, and platforms.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): manifests and querying by digest/tag.
- [Docker Docs — Push images](https://docs.docker.com/reference/cli/docker/image/push/): pushing images to registries and platform notes.
- [Docker Docs — Image tag](https://docs.docker.com/reference/cli/docker/image/tag/): image names/tags.
- [Docker Docs — Image save](https://docs.docker.com/reference/cli/docker/image/save/): exporting images for offline evidence.
- [Harbor — Tag Immutability Rules](https://goharbor.io/docs/main/working-with-projects/working-with-images/create-tag-immutability-rules/): tag protection rules and differences regarding deletion.
- [AWS ECR — Preventing image tags from being overwritten](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html): configuring tag immutability and exclusions.
- [AWS CLI — put-image-tag-mutability](https://docs.aws.amazon.com/cli/latest/reference/ecr/put-image-tag-mutability.html): setting/inspecting ECR policies.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digests, `imagePullPolicy`, cache and pull behavior.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/): image signing, attestations, and identity verification.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance and relationship to image artifacts.

**Takeaway:** Immutable tags help the registry reject **replacing images under published release names**; digest pinning ensures deployments request the **exact approved manifest/index**. Both still require signatures/attestations, IAM, SBOM/CVE checks, auditing, retention, and incident response plans. A secure release workflow can always prove: **who built which artifact, its exact digest, which policies scanned and signed it, which tag was locked, and which exact digest workloads are running**.
