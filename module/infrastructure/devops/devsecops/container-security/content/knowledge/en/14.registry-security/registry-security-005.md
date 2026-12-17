# Separating Development, Testing, and Production Images

A container registry is not just a place to store image files. It is the **intersection between code authors, build systems, testing, and application runtime environments**. If every team pushes images to one repository, shares the `latest` tag, and reuses a single token with `push`/`delete` permissions, an image built from an experimental branch can accidentally or intentionally replace the artifact pulled by production systems. Once that happens, vulnerability scanning, SBOMs, signatures, and Pod/Kubernetes policies provide little help because **it is no longer clear which exact artifact was inspected and approved**.

This lesson belongs to the **Protecting the Registry** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module covers container security from image building, vulnerability scanning, SBOMs, and registry distribution to Linux privilege restriction, secrets, Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on **clearly separating images and image management permissions across development, test/staging, and production**, while ensuring the exact artifact tested is the artifact deployed.

> **Design principle:** Separate **permissions and trust levels** across environments; never treat tag names as security boundaries. For standard release flows, **build one release candidate identified by digest, test that exact artifact, and promote the verified artifact**. Never grant production image write access to actors permitted only to build or test development images.

All `registry.example.test` addresses, `sha256:<...>` digests, environment names, and outputs in this lesson are **illustrative**, not real registries. Run Docker/Kubernetes/registry commands only in authorized labs or systems; never use production tokens or overwrite tags/delete repositories belonging to others. These guidelines are reference designs—verify capabilities and policies for your specific registry, CI provider, and cluster.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish developer images, **tested release candidates**, and deployment-approved images; explain why **repository permission separation** matters more than tag naming.
2. Design trust boundaries across forks/PRs, development branches, CI tests, staging, and production across registries, builders, service accounts, signing, and Kubernetes.
3. Understand differences between image tags, immutable manifest digests, OCI multi-platform indexes, registry namespaces, replication, and artifact promotion.
4. Apply the **build once → test → verify → promote by digest** model when appropriate, and recognize when distinct runtime variants must be built and re-tested.
5. Establish `pull`/`push`/`delete`/`promote` permission matrices, short-lived CI credentials, protected release refs, auditing, and retention.
6. Bind SBOMs, vulnerability scans, signatures, and provenance to the exact **subject artifact digest**, avoiding confusion between test-registry and production images.
7. Use runtime configuration (ConfigMaps, Secrets, environment variables, workload identities) instead of baking environment secrets/endpoints into images.
8. Verify deployment flows using final digests, image pull policies, admission, and runtime `imageID`s in Kubernetes; detect rollbacks and mismatched artifact promotions.
9. Perform labs auditing image refs/permissions, designing release policies, analyzing tag-confusion scenarios, and drafting registry incident runbooks.

## 1. Three Environments Do Not Mean Three Arbitrary Builds

### 1.1. Roles and Trust Levels

| Environment / Stage | Goal | Who Creates the Artifact? | Appropriate Artifact Form | What to Prevent |
| --- | --- | --- | --- | --- |
| **Local development** | Experiment with code, debug, fast tests | Developer or dev job | Temporary image, may include dev tooling | Keeping debug images/credentials out of production |
| **PR validation** | Test unapproved changes | CI running PR source, possibly from forks | PR-isolated ephemeral image/cache | PRs gaining push rights to release registries |
| **Integration/CI test** | Integration, dependency, and policy testing | CI with restricted identity | Clearly identified candidate image | Reusing mutable tags without control |
| **Staging/pre-production** | Verify near-prod config, UAT/canary | Release pipeline or controller | **The exact release candidate digest** slated for deploy | "Testing one image, deploying another" |
| **Production** | Run live workloads | Protected release/admission workflow | Approved digest with attestations | Dev/PR overwriting production artifacts |

These boundaries represent **trust levels**, not merely three names (`dev`/`test`/`prod`). An organization may use three distinct registry servers or one registry server with separated repositories/projects and strict IAM; true isolation must be verified, never inferred from URLs.

### 1.2. Two Easily Confused Image Types

**Developer-facing images** may contain shells/debuggers/hot reload/test helpers or mounted source code and change rapidly. This type **should never be automatically promoted to production runtime**.

**Release-candidate images** are built from qualifying source/commits, vetted base images, locked dependencies, and minimal runtimes per policy; **the exact same artifact** should flow through integration tests, staging, and production even though environment configs differ. We separate **management permissions** and **approval states** of the artifact, without forcing production to be a completely separate build from staging.

### 1.3. Separate by Repository, Project, or Registry?

Example logical layout:

~~~text
registry.example.test/
  dev-team/orders-api/          # Developer/feature images, short retention
  pr-builds/orders-api/         # Untrusted PRs, if image storage is allowed
  candidates/orders-api/        # Candidates from trusted CI, private
  approved/orders-api/          # Gate-passed artifacts, pulled by prod

registry.example.test/
  cache/orders-api/             # Build cache is a separate asset, not a prod image
~~~

In practice, registries use distinct namespace/project/repository hierarchies; some do not support deeply nested names, regex tag protections, or cross-project copying identically. Thus the tree above illustrates **trust zones**, not guaranteed syntax across every vendor.

**At minimum, separate:**

- PR/dev repositories or namespaces from release/production zones.
- Policies governing who can publish/promote vs. who can only pull in each zone.
- Cache channels from production artifacts, never mistaking `cache:main` for a final image.
- Storage/CI/cluster credentials by environment and role.
- Auditing, retention, and revocation per dev/test/prod tier.

### 1.4. Physical vs. Logical Separation

| Separation Approach | Benefits | Risks / Prerequisites |
| --- | --- | --- |
| Single registry, separate repositories + IAM | Easy management, shared backend promotion, less copying | Registry admins or broad credentials still share a common blast radius |
| Projects/namespaces with distinct policies/retention | Permissions, quotas, allowlists, and audits per project | Must verify real boundaries; avoid inherited broad push grants |
| Separate registries for dev and production | Shrinks credential/network/trust blast radius and eases network policies | Cross-registry copy can alter manifest digests; adds ops and replication overhead |
| Private registry with regional mirrors/replication | Close to clusters, supports availability/air-gapping | Replication lag, referrer/attestation propagation, drift, and mirror permissions |

**No single solution fits all cases:** evaluate organizational risk, access governance, cluster topology, compliance rules, cost, and ability to preserve the trust chain.

## 2. Image Names, Tags, and Digests: Three Levels of Identification

### 2.1. Anatomy of an Image Reference

~~~text
registry.example.test/approved/orders-api:1.8.3
└──────── registry ───────┘└ repository ┘└─ tag ┘

registry.example.test/approved/orders-api@sha256:<MANIFEST_DIGEST>
└──────── registry ───────┘└ repository ┘└─ immutable content digest ┘
~~~

Tags like `dev`, `staging`, `prod`, `latest`, or `1.8.3` are **reference names** that registries can be configured to move; they are not inherently immutable. A content digest identifies manifest/index content bytes by hash; if any byte changes, the digest changes.

**Caution:** A digest tells you what bytes an object holds, **not whether the publisher is trustworthy**, whether dependencies have CVEs, or whether the artifact was approved. Independently verify signatures/provenance, scans, and release policies.

### 2.2. Wrong Pattern: "Test `staging` Tag, Release `prod` Tag"

~~~mermaid
flowchart LR
    C1["CI build A"]
    TAG["Mutable staging tag"]
    TEST["Staging test PASS"]
    C2["CI build B or wrong retag"]
    PROD["Production pulls prod tag"]
    C1 --> TAG --> TEST
    C2 --> PROD
~~~

If `staging` points to image A during testing while `prod` points to image B, test results **do not directly prove B's quality**. Even when A and B share a source commit, building at different times can pull different base images/dependencies/toolchains or metadata.

### 2.3. Good Pattern: Preserve Identity End to End

~~~mermaid
flowchart LR
    SRC["Protected commit"]
    BUILD["Trusted build"]
    D["Candidate digest D"]
    SCAN["SBOM, scan, test, sign/attest"]
    STG["Staging runs D"]
    PROM["Approval/promotion D"]
    PROD["Production runs D"]
    SRC --> BUILD --> D --> SCAN --> STG --> PROM --> PROD
~~~

This model **binds test evidence to a specific artifact**. If promotion copies a byte-identical manifest in the same representation, the digest remains unchanged; if cross-registry copying **rewrites the manifest**, alters media types, annotations, index structure, or platform descriptors, the target digest can differ. In that case, **verify source → target mapping**, preserve or re-issue signed attestations for the exact subject, and re-apply policies; never claim digests always stay identical across all tools.

### 2.4. OCI Multi-Platform: Index and Child Manifests

A tag can point to an **OCI image index** (or Docker manifest list) containing child manifests for `linux/amd64`, `linux/arm64`, etc. Explicitly track:

- The index digest of the multi-platform artifact.
- Which child manifest digest runs on each node architecture.
- Whether SBOMs/scans/provenance/signatures cover the **index**, **child manifests**, or both.
- That release policies and admission verify the right subject/platform.
- That replication/promotion preserves all child manifests and referrers/attestations.

Never scan only `amd64` and conclude the entire `arm64` index passes policy. With registry mirrors, an index referencing a child manifest absent at the destination causes Pod pull errors even though the tag resolves.

### 2.5. Immutable Tags vs. Release Channel Tags

An organization can use both:

- **Immutable release tags** such as `1.8.3`, blocked by registry policy from overwriting after publication.
- **Channel tags** such as `staging` or `stable` for human recognition of distribution streams, moved via governed procedures.

**Production Kubernetes should deploy by approved digest**, or an equivalent verified admission digest-pinning mechanism, rather than relying solely on mutable channel tags. Enabling tag immutability on protected tags is a useful supplementary control, not a replacement for signatures, digests, and publish permissions.

## 3. Why "Build Once, Promote the Same Artifact" Matters

### 3.1. Trust Path and Evidence

~~~mermaid
flowchart TD
    S["Source commit + dependency lockfiles"]
    B["Isolated trusted builder"]
    I["Immutable candidate image digest"]
    V["SBOM/CVE/secret scan + provenance"]
    T["Integration/staging tests on candidate"]
    A{"Release gates + approval PASS?"}
    Q["Quarantine/block, remediate"]
    P["Promote verified artifact"]
    D["Production deploy approved digest"]
    R["Runtime inventory/monitoring"]
    S --> B --> I --> V --> T --> A
    A -->|No| Q
    A -->|Yes| P --> D --> R
~~~

**Build once** here means building a release-candidate artifact with a fixed identity, testing that exact artifact, and promoting it; it does not mean forcing local dev tooling and production runtimes into one image. Release candidates from different commits are naturally rebuilt. When fixing a CVE, produce a **new digest** and re-run gates.

### 3.2. Why Rebuilding per Environment Causes Drift

If each environment runs `docker build` separately from the same source commit:

- `FROM some-base:latest` can resolve to a different digest.
- Package managers can fetch newer versions without locked dependencies/snapshots.
- Builders/frontends/compilers may differ in version or platform.
- Build args/env vars alter output, especially when passing `ENVIRONMENT=prod` into builds.
- Caches/proxies/mirrors or timestamps can affect the artifact.
- Release scripts can use wrong contexts or pick up PR changes.

Even **after locking dependencies**, byte-for-byte reproducible builds remain a separate engineering goal and do not happen automatically. Promoting the tested artifact eliminates a class of indeterminism between testing and deployment.

### 3.3. What Should Differ Between Environments?

**Usually should NOT differ inside the application runtime image:** business code, libraries, binaries, base OS, dependency versions, and executable entrypoint for the same release.

**Should be configured outside the image per environment:** database/API endpoints, logging/metrics levels, controlled feature flags, replica counts/resources, NetworkPolicies, Secrets, ServiceAccounts/RBAC, platform-managed certificates/trust stores, storage classes, domains, and ingresses.

| Item | If Baked into Per-Environment Images | Usually Better Option |
| --- | --- | --- |
| Database URL | Produces different digests and leaks info | ConfigMap/Env/Secret reference by sensitivity |
| API tokens/SSH keys/passwords | Can persist in layers/image history/registry | Runtime Secret/workload identity, or build secret if needed only at build time |
| Feature flags | Triggers rebuilds and staging/prod drift | Protected runtime config with change control |
| Log verbosity | Easy to leave debug enabled in production | Controlled and audited config |
| Replicas/CPU/memory | Does not belong in the image artifact | Kubernetes Deployment/Helm values |
| Debuggers/shells | Expands production runtime attack surface | Controlled separate debug images/tools |
| TLS CAs/certificates | Some may live in images, while runtime certs rotate | Managed trust bundles/versions; prove policy and test |

Not all apps support external configuration cleanly: if distinct compile-time features are required per environment, treat each as a **distinct artifact variant** that must be scanned/tested/signed/approved independently with explicit scope.

### 3.4. Promotion Is a Separately Privileged Action

A pipeline can build, scan, and sign images in a candidate repository while holding **zero permission to publish to production**. Promotion is executed only by a release controller/service account with narrow privileges after confirming:

1. The candidate digest was created by a trusted builder.
2. Source commits/tags meet branch/release protections.
3. SBOMs, CVE scans, license/secret checks, and test results pass policy for **that exact subject digest**.
4. Staging ran that exact candidate with matching test outcomes.
5. Approval/change tickets satisfy organizational policy.
6. Signatures/provenance and target registry representations are preserved or re-verified.
7. Audit records capture **who promoted, from where to where, when, and which digest**.

Never treat "creating the `prod` tag" as proof of approval; tagging is a technical operation, whereas approval must be verified independently.

## 4. Security Boundaries from Pull Request to Production Registry

### 4.1. Actors and Trust Tiers

| Actor | Typical Trust Level | Appropriate Permissions |
| --- | --- | --- |
| Personal developer | Dev images or assigned repos only | `pull` bases and `push` dev namespace per policy; no prod push |
| Fork/PR job | Untrusted, unreviewed source | No signing/prod secrets; constrained ephemeral cache/images |
| Protected CI builder | Trusted build workflow for approved commits | `pull` bases; `push` **candidates**; no self-promotion to prod when separated |
| Security scanning service | Artifact evaluation service | `pull` candidates/final images; write reports per policy, cannot alter images |
| Release controller | Controlled promotion authority | `read` candidates, `write` approved repo or promotion API; audited |
| Staging deploy service | Deploys candidates to pre-prod | `pull` candidates/approved per workflow; cannot publish |
| Production node/kubelet | Pulls approved images | `pull` approved repo, **no push/delete** |
| Registry administrator | Registry governance | Broad privileges requiring special controls and audits |
| Incident responder | Compromise handling | Time-bound emergency access, break-glass audits, and approvals |

Verify permissions by **effective permissions**—including group/role inheritance and token scopes—not merely org chart descriptions.

### 4.2. Trust Boundaries Extend Beyond the Registry

~~~mermaid
flowchart LR
    PR["PR/fork untrusted"]
    PRCI["PR runner, no prod creds"]
    PRR["Ephemeral PR repo/cache"]
    SRC["Protected source"]
    TCI["Trusted CI builder"]
    CAND["Candidate repo"]
    GATE["Verifier + approval"]
    APP["Approved prod repo"]
    KUBE["Prod cluster pull-only"]
    PR --> PRCI --> PRR
    SRC --> TCI --> CAND --> GATE --> APP --> KUBE
    PRR -. "Never promoted directly" .-> APP
~~~

Even with separate dev and prod repositories, isolation breaks down if:

- PR jobs hold a registry token able to push `approved/*`.
- PR code can edit trusted release workflows and read signing keys.
- Self-hosted runners/BuildKit daemons are shared with production releases while untrusted actors reach the Docker socket.
- A production service account holds wildcard permissions across all repositories.
- A registry admin account is used as a cluster `imagePullSecret`.
- Admission policies check only for the `prod` tag name rather than verifying signers/digests.

### 4.3. "Who Can Change Source" Differs from "Who Can Publish Artifacts"

Branch protections, code reviews, and CI checks govern source code, yet **registry publish rights** still require separate restrictions. Conversely, someone with registry push access might lack source commit rights yet still swap tags/manifests if registry policy permits.

A sound trust path binds three authorities:

1. **Source authority:** Which commits may become release candidates?
2. **Builder identity:** Which CI/builders may produce artifacts and provenance?
3. **Release authority:** Which principals may promote artifacts to production?

Never collapse all three into a single long-lived PAT/token shared among developers, PRs, and CI.

## 5. Registry IAM/RBAC Matrix: Who Can Pull, Push, Delete, and Promote?

### 5.1. Actions That Must Be Separated

Registries name permissions differently, yet conceptually separate:

- **Pull/read:** Download manifests, configs, layers, and metadata; can leak code or intermediate artifacts if repositories hold internal data.
- **Push/write:** Publish new manifests/layers/tags, changing what tag consumers resolve.
- **Delete/retention changes:** Delete tags/objects or modify lifecycles; impacts availability, forensics, and rollbacks.
- **Tag mutation:** Reassign which digest a tag points to; highly sensitive for `stable`/`prod`.
- **Promotion/replication:** Move or copy artifacts across trust zones; requires separate approval decisions.
- **Manage IAM/policies/webhooks:** Alter access, registry endpoints, and protections; often as critical as `push`.
- **Signature/attestation publication:** Create/publish evidence attached to artifacts; not every `push` user should produce trusted evidence.

These actions may not be atomic permissions in every registry. For example, API push/tag/delete might sit under one composite role; use **repository/project policies, trusted service identities, and approval workflows** to achieve equivalent separation.

### 5.2. Sample Permission Matrix

| Principal | `dev/*` | `pr/*` | `candidates/*` | `approved/*` | Delete/Policy |
| --- | --- | --- | --- | --- | --- |
| Developer | Pull, scoped push | Optional | Limited pull when needed | Pull if authorized | None |
| Untrusted PR CI | Pull sanitized/base; no push to others' dev | Ephemeral per-PR push if policy permits | **No write** | **No write**, potentially no read | None |
| Trusted build CI | Pull | No write needed | Push build candidate version | **No push** | None |
| Scanner/SBOM service | Pull as needed | Pull if scanning PRs | Pull | Pull | None |
| Release promotion service | Pull as needed | Not needed | Pull approved candidates | Push/promote approved subjects | No IAM admin |
| Staging runtime | Permitted pull | No | Pull candidates or approved | Pull if testing approved builds | None |
| Production kubelet | No | No | Usually no | **Pull only** | None |
| Registry admin/break-glass | Per managed permissions | Per managed permissions | Per managed permissions | Controlled emergency rights | Separate and audited |

This is a **recommended policy**, not the default state of any specific system. In registries using project-level ACLs, assigning wildcard `*` to one robot account across PR and production destroys the entire matrix.

### 5.3. Service Identities and Short-Lived Tokens

Prefer **OIDC/workload identity federation** or suitable federation mechanisms so CI obtains **short-lived, job/repository-scoped** registry credentials instead of putting long-lived admin passwords in shared secrets.

One design:

1. CI emits an identity assertion with matching audience/issuer.
2. Identity provider/registry exchanges it for credentials scoped to the **exact trusted job**, checking repo, protected ref, environment, and workflow identity.
3. Untrusted PR jobs fail conditions for obtaining release tokens.
4. Candidate builders hold push rights only to the candidate repo.
5. The promotion controller is a separate principal with write rights only to the approved repo post-gates.
6. Tokens expire and are audited; if leaked or workflows change, revoke/reset trust.

Not all registries support federation natively. When robot tokens are required, limit scope and expiry, store them in a secret manager, rotate regularly, restrict egress, and verify logs never print tokens.

### 5.4. Production Pull Credentials Must Be Read-Only

Production clusters need to download images, never create or delete images in the registry. Therefore:

- `imagePullSecrets` should hold **pull-only** credentials scoped to the relevant approved repo.
- Never put registry admin passwords in namespace Secrets.
- Never reuse signing/push tokens as pull secrets.
- Each namespace/team should pull only its permitted repositories per platform design.
- Where node/workload identities integrate natively with registries, avoid static pull secrets while still reviewing IAM scopes.
- Test rotation and expiration behavior to prevent pull outages during rollouts.

Pull rights are not "harmless": private repositories holding source code or sensitive layers still require read access controls and auditing.

### 5.5. Registry Robot Accounts Must Not Substitute for App Permissions

A Pod's `imagePullSecret` only supplies tokens for kubelet/CRI to **fetch images**. Application code inside the container needs its own separate identity (ServiceAccount/cloud workload identity) when calling business APIs. Never inject registry push credentials into application `ENV`/Secret mounts.

If an attacker achieves code execution inside a Pod, the cloud tokens or Secrets readable by that Pod determine much of the blast radius. Minimizing registry rights in **build/deploy** and minimizing runtime privileges in **Pod/Kubernetes** are complementary defenses.

## 6. Repository, Tag, Digest, and Metadata Conventions by Environment

### 6.1. Name for Traceability, Not for Access Control

Illustrative convention:

~~~text
registry.example.test/dev/orders-api:branch-feature-a-<SHORT_SHA>
registry.example.test/pr/orders-api:pr-1842-<SHORT_SHA>
registry.example.test/candidates/orders-api:commit-<FULL_SHA>
registry.example.test/approved/orders-api:1.8.3
registry.example.test/approved/orders-api@sha256:<APPROVED_INDEX_DIGEST>
~~~

These examples do not represent syntax or tag limits of every provider; some registries forbid certain characters in tags. Key points:

- **Commit SHA** traces source code, **not image digests**.
- **Tags** are aliases that can change if backend/policy permits.
- **Digests** identify content; still require verifying publisher and approval before deployment.
- **Release version** conveys semantic info, not proof the artifact was tested.
- **Environment names** align with workflows and permissions, not security proof.

### 6.2. Never Use One `latest` Tag Across the Whole Lifecycle

Anti-pattern:

~~~text
All jobs push registry.example.test/orders:latest
Dev pulls latest
Staging pulls latest
Prod pulls latest
=> Unclear which digest any of the three environments receives at a given time.
~~~

Consequences can include:

- Staging passes, then a dev job overwrites `latest`.
- New prod nodes pull the new digest while older nodes run cached/old digests.
- Rollbacks lack records of which digest was approved.
- Scanner results attach to the wrong point-in-time tag.
- Incident response cannot tell which artifact users interacted with.

**Fix:** Separate repositories/IAM, deploy by approved digests, keep immutable release metadata, and audit ref histories. `latest` may stay convenient for local development, never as a release identity.

### 6.3. Immutability and Protected Refs

When the registry supports tag immutability:

1. Block overwriting release tag `1.8.3` and tags under the release namespace.
2. Allow only the release controller to publish new manifests to protected projects.
3. Disable delete permissions by default; isolate cleanup with approvals.
4. Audit overwrite attempts and policy edits.
5. For fixes, publish a **new version/digest**, never silently swap contents under `1.8.3`.

Tag immutability still has limits: admins can alter policies or delete repositories; signatures/trust and registry governance remain essential. A digest can become unpullable if deleted or purged by retention, making **availability and retention** part of release design.

### 6.4. Labels and Annotations Are Not Cryptographic Evidence

Images can carry labels like:

~~~dockerfile
# Illustrative metadata only; contains no secrets.
LABEL org.opencontainers.image.source="https://git.example.test/team/orders-api"
LABEL org.opencontainers.image.revision="<FULL_COMMIT_SHA>"
LABEL org.opencontainers.image.version="1.8.3"
~~~

Labels help lookup, yet **anyone building an image can set arbitrary values**. Never treat a label like "`approved=true`" as sufficient to deploy. Require verified trusted provenance/attestations, signer policies, and binding to the exact subject digest.

### 6.5. Minimal Release Manifest Record

| Field | Illustrative Example |
| --- | --- |
| Product/team | `orders-api` / Orders team |
| Source commit | `<FULL_SHA>` from protected source |
| Builder identity | Trusted workflow + run ID |
| Source artifact | `candidates/orders-api@sha256:<SOURCE_DIGEST>` |
| Target artifact | `approved/orders-api@sha256:<TARGET_DIGEST>` |
| Platform scope | Index + child manifests `amd64`/`arm64` |
| SBOM/scan | Subject digests, scanner DB timestamp, policies |
| Signature/provenance | Issuer/signer identity, policy result |
| Tests | Test run, staging `imageID`/digest, approval |
| Promotion | Promotion actor, timestamp, source→target digest mapping |
| Deployment | Environment/cluster, controller, running digests |
| Rollback target | Previous approved digest and conditions for use |

Never copy secrets or raw sensitive logs into release records. Store links to evidence in access-controlled systems.

## 7. Secure Pipeline from Developer Image to Production Artifact

### 7.1. CI/CD Flow by Trust Tier

~~~mermaid
flowchart TD
    DEV["Developer branch, local images"]
    PR["PR/fork checks: untrusted"]
    REVIEW["Protected merge + source review"]
    BUILD["Trusted builder + approved bases"]
    C["Candidate digest D"]
    V["SBOM, CVE/secret scan, provenance"]
    TEST["Integration/UAT/staging runs D"]
    AP{"Approval gates PASS?"}
    NO["Block/quarantine/remediate"]
    PROM["Release controller promotes D"]
    PROD["Prod pulls approved digest"]
    OBS["Monitor runtime imageID + drift"]
    DEV --> PR --> REVIEW --> BUILD --> C --> V --> TEST --> AP
    AP -->|No| NO
    AP -->|Yes| PROM --> PROD --> OBS
~~~

Security requirements:

- PR jobs hold no production secrets or signing/approved-registry push rights.
- Trusted builders execute only reviewed source commits and pin bases/dependencies per policy.
- Candidates have unambiguous digests with dedicated SBOM/scan/attestations.
- Staging deploys the **actual candidate digest** and records kubelet/runtime evidence.
- The release controller validates all policies prior to promotion.
- Production pulls only approved artifacts; admission rejects unverified images.
- Post-deployment continues re-scanning against new advisories and detecting drift.

### 7.2. Building an Explicitly Identified Candidate

In trusted CI, a `buildx` command might look like:

~~~sh
# SAMPLE ONLY: registry, tag, base refs, and commit must come from trusted CI.
# Never run against real production credentials or registries in labs.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg BASE_IMAGE="$APPROVED_BASE_DIGEST_REF" \
  --tag "registry.example.test/candidates/orders-api:commit-$GIT_SHA" \
  --provenance=true \
  --sbom=true \
  --push .
~~~

Flags depend on Buildx/BuildKit versions, multi-platform builders, and attestation features. `--provenance`/`--sbom` generate attestations to the extent tooling supports, **without replacing trusted publisher verification, vulnerability scanning, or release policies**. Verify attestations are actually stored/discoverable against the right subject digest rather than trusting CLI flags blindly.

When builds are non-deterministic, copying/promoting the **exact candidate** is even more critical. Never rebuild for production with a different base tag and reuse the old candidate's test evidence.

### 7.3. Testing the Candidate: Don't Test Only the Tag

A test job can receive `CANDIDATE_DIGEST_REF` emitted by the trusted pipeline, e.g.:

~~~text
release manifest:
  source_commit: <FULL_SHA>
  candidate_ref: registry.example.test/candidates/orders-api@sha256:<DIGEST>
  target_platforms: [linux/amd64, linux/arm64]
  scan_subject: sha256:<DIGEST_OR_CHILD_SUBJECTS>
  test_subject: sha256:<DIGEST>
  policy_status: pending
~~~

This is **pseudo-YAML metadata**, not an official schema. Records must originate from trusted registries/builders, not PR-controlled inputs. Post-test, record the artifact identity from actual runtime and compare against the proposed digest.

### 7.4. Promotion Within the Same Registry or Cross-Registry

**Same registry:** Use registry API/copy/promote to move manifests/layers from the candidate project to the approved project. If tooling preserves OCI manifest and index bytes, the digest stays identical; never assume copying is always byte-identical.

**Cross-registry:** Copy using OCI-compliant tooling while checking media types, index/platforms, layer availability, referrers/signatures/attestations, and target digest. A tool converting manifest formats can change the digest even when layer files remain identical.

Illustrative registry copy flow expressing intent:

~~~text
source = registry.example.test/candidates/orders-api@sha256:<SOURCE_DIGEST>
target = registry.example.test/approved/orders-api:<IMMUTABLE_RELEASE_TAG>

promotion step:
  verify source digest + policy
  copy by digest through approved tool
  inspect target manifest/index and layers
  verify target digest, signatures/attestations, SBOM scope
  publish signed release decision
~~~

Never allow manual `tag`/`push` from developer laptops to bypass approvals. When copying produces a new target digest, **record source/target mappings and sign/attest the new subject**; never claim a signature on the source digest covers a different target manifest automatically.

### 7.5. Approvals and Separation of Duties

At higher risk tiers, whoever builds an artifact should not unilaterally modify policies, skip scans, sign, and promote. Separate:

- **Developer:** Creates PRs and reviews test results.
- **Trusted CI:** Produces candidates and evidence.
- **Security policy:** Evaluates vulnerabilities, provenance, licenses, and exceptions.
- **Release approver/controller:** Authorizes promotion.
- **Production deploy controller:** Deploys only approved digests.

Not every step requires a human clicking a button; **automation can enforce separation of duties** when identities, permissions, policies, and audits are separated.

### 7.6. Rollback Is a Release Action, Not Quietly Flipping a Tag

When a new release breaks:

1. Identify the previous **approved digest** (never guess from an old tag).
2. Verify the artifact remains in the registry and still meets current security policy; an old digest may carry newly disclosed critical CVEs.
3. Obtain rollback approval proportional to impact and risk.
4. Deploy that exact recorded rollback digest and monitor health/canary.
5. Update release records with reason and timestamp.

Never overwrite tag `1.8.3` to "roll back" to different bytes and erase history. If human-friendly channel tags exist, moving them must be audited and must not alter deployment digests.

## 8. Separating Environment Configuration from Image Content

### 8.1. Runtime Configuration Is an Independent Axis

A single artifact `orders-api@sha256:D` can run in:

- **Staging:** test database, staging domain, test secrets, synthetic data, limited API rights.
- **Production:** production database, real domain, production workload identity, distinct NetworkPolicies.

The image **remains D**, while Kubernetes manifests/Secrets/ConfigMaps and cloud IAM vary by environment. Staging tests should mirror production feature flags and topology closely, while **never using production credentials or real customer data** merely for parity.

### 8.2. Deployment Template: Same Artifact, Different Env Config

~~~yaml
# TEMPLATE: apply per namespace with separate ConfigMaps/Secrets;
# do not deploy verbatim while digest remains a placeholder.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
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
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/approved/orders-api@sha256:<APPROVED_DIGEST>
          imagePullPolicy: IfNotPresent
          env:
            - name: APP_ENV
              value: staging
            - name: DB_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: orders-config
                  key: dbEndpoint
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-secret
                  key: password
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          ports:
            - containerPort: 8080
~~~

To deploy to production, change **namespace, ConfigMap/Secret references, ServiceAccount, and runtime settings** per workflow while keeping the **exact approved candidate image digest**. `IfNotPresent` with a digest allows reusing local content if cached; once created by exact digest, it remains content-bound. `Always` instructs kubelet to resolve/pull per runtime semantics on container start, yet does not replace origin/signature policies or trigger rolling restarts when tags change. **Never use `imagePullPolicy: Always` as a substitute for digest pinning.**

Note: this example omits resource requests/limits, `tmpfs`, or writable volumes needed if a real app writes under a read-only rootfs. Production apps also need testing for TLS/CA, identities, network rules, and credential rotation.

### 8.3. Never Use Build `ARG`/`ENV` to Put Production Secrets into Images

~~~dockerfile
# DO NOT USE with real secrets.
ARG DB_PASSWORD
ENV DB_PASSWORD=some-production-password
~~~

Build args and image env/config appear in history, metadata, outputs, and logs. Data copied during build layers can persist even if deleted in a later step. **Production secrets must be supplied at runtime** via controlled mechanisms (Secret stores, workload identities, mounted credentials), never baked into an image as a "prod build".

If a build requires private dependencies, use appropriate BuildKit secret/SSH mounts with narrowly scoped read-only credentials, verifying build scripts never print or copy secrets into layers/caches. Build secrets **differ from runtime secrets**—never share a production key across both.

### 8.4. Guard Against Config Drift Even When Images Match

Using the same artifact does not guarantee staging matches production:

| Difference | Potential Consequence | Mitigation |
| --- | --- | --- |
| Staging feature flags differ from prod | Untested code paths activate in prod | Protected flags, test matrix, drift detection |
| Different DB engine/version/schema | Runtime errors or permission bugs | Compatibility tests, migration plans |
| Broader prod Secrets/RBAC | Larger blast radius post-exploit | Least privilege and per-environment security reviews |
| Different prod NetworkPolicy | Different endpoint/egress exposure | Policy-as-Code, admission, enforcement checks |
| Different volumes/file ownership | Non-root app fails or sensitive data leaks | Storage ACL/`fsGroup` validation |
| Different certificate trust bundles | TLS handshake failures or insecure fallbacks | CA lifecycle, never disable cert validation |
| Different node CPU architectures | Missing child manifest or ABI mismatch | Test/scan all target platforms |

Separating images and configs means **governing two independent axes**: artifact consistency and environment correctness. Both require evidence.

## 9. Kubernetes: Deploying the Right Artifact and Blocking Unapproved Images

### 9.1. Layers to Verify

| Layer | Evidence | Risk if Skipped |
| --- | --- | --- |
| GitOps/manifest desired state | Image ref (prefer digest), chart/overlay revision | Git records mutable tag while artifacts drift |
| Admission policy | Allowed registries, trusted signers, digest rules, exceptions | A namespace deploys dev images |
| Effective Pod spec | Image ref after Helm/Kustomize/mutating webhooks | Git manifest differs from created Pod |
| Kubelet/container runtime | Actual container `imageID`/digest | Nodes run unexpected artifacts |
| Registry authentication | Properly scoped `imagePullSecrets`/node identities | Pull errors or leaked push credentials |
| Runtime security | UID, capabilities, seccomp, LSM, mounts, RBAC | Approved image runs overly privileged |
| Monitoring/inventory | Digest → namespace/Pod/node/workload owner | Cannot trace blast radius on new CVEs |

A validly signed image can still be abused if the Pod mounts `hostPath`/runtime sockets or holds overly broad secrets. Image registry security and runtime Pod security **complement** rather than replace each other.

### 9.2. Namespaces and `imagePullSecrets`

A production namespace can be granted pull-only access to the approved zone:

~~~yaml
# SAMPLE: ServiceAccount for production workloads, pull Secret provisioned
# by platform via governed workflow, containing no credentials in Git.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
automountServiceAccountToken: false
imagePullSecrets:
  - name: approved-registry-pull
~~~

**Limits:** Secret `approved-registry-pull` must be platform-provisioned with read-only scope and rotation; the ServiceAccount itself does not enforce which registry permissions the token holds. `automountServiceAccountToken: false` governs Kubernetes API tokens and **does not alter** kubelet's use of `imagePullSecrets`. If a workload legitimately needs a ServiceAccount token, provision a dedicated one with minimal RBAC.

When using node identities/credential providers instead of pull Secrets, review repo/registry trust mappings and ensure production nodes have zero push permissions.

### 9.3. Image Policies in Admission

A production policy can require:

1. Source repository/image belongs solely to approved registries/projects.
2. Image ref uses a digest and matches target platforms.
3. Signatures/provenance verify against **trusted builder/release identities**, issuers, and subjects.
4. SBOM/scan/approval attestations match the final digest and remain unexpired per policy.
5. No dev/PR tags, unverified public images, or unexpired exceptions are allowed.
6. Pod runtime satisfies non-root, seccomp, capabilities, and `hostPath` baselines.

Depending on tooling, admission can verify registries, cosign signatures, attestations, and policies via controllers like Kyverno or Gatekeeper with integrations; however, **not every controller supports all OCI subject/referrer types or identical policy semantics**. Check versions, failure modes (`fail-open`/`fail-closed`), registry connectivity, and test enforcement in-cluster.

**Never assume** a tag containing "`approved`" means PASS: verify the actual artifact digest and attestation subject.

### 9.4. Inspecting Running Pods (Read-Only)

In an authorized namespace:

~~~sh
# Observe metadata only; never print Secrets or mutate Deployments.
kubectl -n production get deployment orders-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

# Inspect references and imageIDs reported by kubelet/container runtime.
kubectl -n production get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,IMAGEID:.status.containerStatuses[*].imageID'
~~~

Meaning:

- `spec.containers[*].image` is the **desired reference** requested by the Pod.
- `status.containerStatuses[*].imageID` comes from kubelet/runtime and formats URIs/digests per implementation.
- With multi-platform OCI indexes, `imageID` may report the child manifest; match against the right platform under the approved index.
- If a Pod isn't ready or a container hasn't launched, `status`/`imageID` may be empty; that does not indicate a new artifact.

Never paste raw outputs or Secret values into public tickets if sensitive info is exposed. With multiple replicas/canaries, check **all relevant Pods**.

### 9.5. `imagePullPolicy` Does Not Replace Immutability

- `IfNotPresent` can reuse local node images when matched; with digests, the runtime still binds content identity.
- `Always` triggers registry resolution/pull checks per kubelet semantics on container start; it **does not auto-restart Pods** when a registry tag changes.
- `Never` skips pulling and relies on local images; uncontrolled usage causes drift across heterogeneous nodes.

If manifests use mutable tags, `Always` can cause Pods created at different times to run different digests. Still pin approved digests and verify running `imageID`s.

### 9.6. GitOps and Admission Do Not Automatically Reconcile All Drift

A GitOps controller reconciles manifests continuously, yet:

- If Git holds mutable tags, reconciliation does not guarantee constant artifact bytes.
- If a registry image is deleted, new Pods fail pulls even while Git is unchanged.
- If admission applies only to newly created Pods, older Pods from before the policy can persist.
- If webhooks fail open, Pods slip past when verifiers lose connectivity.
- If production Helm/Kustomize overlays override image refs, reviews must inspect rendered manifests.

Store **rendered intended state + actual runtime evidence**, not source YAML alone.

## 10. Binding SBOMs, Vulnerability Scans, Signatures, and Provenance to Environment-Specific Artifacts

### 10.1. Four Questions Requiring Distinct Answers

| Verification | Question | What It Does Not Prove Alone |
| --- | --- | --- |
| **SBOM** | Which components does the artifact hold within tool/scope? | That components are safe or vulnerability-free |
| **Vulnerability scan** | At time T, which CVEs did the DB/advisory find in digest D? | That D is release-approved or free of exploit paths |
| **Signature** | Which signer confirmed which bytes/subject digest? | That the signer is trusted without verifying identity/policy |
| **Provenance/attestation** | Which source, builder, and build materials were declared per format? | That all inputs/caches were recorded completely or all tests passed |

For a production artifact to be trusted, verify **evidence against the exact subject digest**, ensure signers/issuers match trust policies, align scan/test scopes with platforms, and confirm approvals came from trusted workflows.

### 10.2. Use Signatures for Their True Purpose

Example signing command in a workflow using cosign (run only on authorized registries/artifacts):

~~~sh
# SAMPLE: signer must be a trusted release identity, not a developer PR job.
# Do not run without real identities, policies, and subject digests.
cosign sign \
  "registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>"
~~~

A tool accepting a sign command **does not mean the artifact passed scans/tests**. If your policy signs candidates pre-promotion, verify whether signatures remain valid for the target digest; if the target manifest digest changes, **verify/re-sign/attest the new subject** per workflow. Never bring production private keys into PR runners or build layers.

### 10.3. Verifying Signatures and Issuers

When using keyless signing/Sigstore or key-based signing, verification must check the **approved trust root, issuer/identity, or public key**, not merely that "a signature exists":

~~~sh
# ILLUSTRATIVE SYNTAX for keyless identity; substitute real policy values.
cosign verify \
  --certificate-identity "<APPROVED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<APPROVED_OIDC_ISSUER>" \
  "registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>"
~~~

Options and behavior vary across cosign versions and signing modes; align policies with your organization's tool docs/version. For static keys, verify against approved public keys/trust stores and manage rotation/revocation. **Never use** `--insecure-ignore-tlog`, `--allow-insecure-registry`, or disable verification to force pipelines green.

### 10.4. Evidence Must Come from Trusted Workflows

A contributor could commit `scan-passed.json` into a repository. That does not prove a scan ran on the current artifact. Release pipelines should:

1. Scan candidate digests using protected jobs/services.
2. Record tool/version, DB timestamp, policy version, scope, and pass/fail.
3. Bind reports/attestations to the **exact digest/platform**.
4. Block policy bypasses from PR scripts or untrusted actor-controlled tags.
5. Verify evidence **at promotion/admission**, not solely at build time.
6. Re-scan running images when new advisories publish, even without rebuilding.

### 10.5. Sign the Index or Each Platform?

A multi-platform release can include:

- Signatures on the **OCI index digest** covering the manifest set.
- Signatures/attestations on **one or more child manifest digests**.
- SBOMs per platform or at the index level with explicit coverage metadata.

Either way, state clearly which **subject** consumers/admission verify and ensure coverage of actual runtime platforms. Never assume an index signature is automatically verified as a child signature by every tool, or that scanning one child covers the whole index.

### 10.6. SBOMs and Signatures When Copying Across Registries

Registries store OCI referrers/attestations via dedicated formats, signature artifacts, or tool-specific tags. When copying images across registries/projects:

- Confirm whether the target manifest/index digest changed.
- Verify all child manifests/layers are complete.
- Verify signatures, attestations, and SBOMs copied alongside.
- If the target digest differs, create/verify attestations for the exact target subject and retain source→target mappings.
- Enforce release/admission policies at the destination, not only at the source.

Seeing an image run successfully does not prove provenance and SBOMs traveled with it.

## 11. Replication, Mirrors, and Multi-Region Deployments

### 11.1. Why Might Production Use a Different Registry?

Organizations may need registries close to clusters/regions, replicas for air-gapped networks, performance optimization, or regulatory environment separation. **Replicating an artifact never equates to automatically approving it.**

A secure flow:

~~~mermaid
flowchart LR
    C["Candidate D + evidence"]
    G["Release verification/approval"]
    P["Primary approved registry"]
    M["Mirror/replica target"]
    V["Verify target digest/platform/referrers"]
    K["Production cluster"]
    C --> G --> P --> M --> V --> K
~~~

Each target mirror/registry maintains its own IAM, TLS, retention, and availability. **Replication errors** can leave a target missing layers, signatures, or index manifests; until verified, that region's release is not PASS.

### 11.2. Copy by Digest, Never Use Mutable Tags as Truth

Automated operations like `skopeo`/`crane`/registry APIs should be managed by release automation:

~~~text
Input:
  approved_source_ref = repo@sha256:<SOURCE_DIGEST>
  target_repo = registry-target.example.test/approved/orders-api
  release_tag = 1.8.3

Steps:
  verify source signer/provenance/scan/test
  transfer exact approved manifest/index and child descriptors
  verify target content and target manifest/index digest
  ensure required signatures/SBOM/attestations available at target
  record source digest -> target digest mapping
  approve target for deployment with applicable policy
~~~

Do not assume a generic `docker tag` + `docker push` copies all child manifests of an index and referrer artifacts. Tooling capabilities vary; check preservation behavior by version and flags.

### 11.3. Registry Mirror Caching Is Not a Release Channel

A pull-through cache/mirror speeds up base/image downloads. However:

- Mirrors must validate upstream TLS/identities and policies.
- If upstream tags are mutable, mirrors can serve stale or divergent content on cache expiration.
- Mirrors do not necessarily replicate signatures/attestations like release registries.
- Production must pin digests and verify trust rather than relying solely on connection integrity to the mirror.
- Build cache registries and OCI image mirrors have different semantics; never mistake a cache record for an approved artifact.

### 11.4. Replication Lag and Consistency

A common failure mode:

1. Release controller approves D.
2. Replication creates tag `1.8.3` in region B before the `arm64` child manifest or signature arrives.
3. Production cluster B deploys and hits `ImagePullBackOff` or policy verification failures.

Mitigate with a **target-side readiness gate**: verify manifests/indexes, expected platforms, blobs, and evidence before triggering deployments; never treat "tag exists" as proof the mirror is complete.

### 11.5. Availability and Trust Can Conflict

When the primary trusted registry is unreachable:

- Use pre-approved mirrors after verifying digests and trust.
- Never fall back to public registries with matching tags just to avoid downtime.
- Plan pre-pulling, valid node caching, registry HA, and offline verification by design.
- If policy requires fail-closed, establish operational resilience to avoid prolonged outages from verifier downtime.

Define availability SLOs, emergency access, and recovery procedures **before** incidents occur; never delete signature requirements during a crisis if safe recovery paths exist.

## 12. Build Caches, Experimental Artifacts, and External Image Sources

### 12.1. Dev Images Must Not Accidentally Become Release Inputs

A flawed workflow might do:

~~~text
PR builds repo/dev/orders:latest
trusted release pipeline:
    FROM repo/dev/orders:latest
    COPY new binary...
    push repo/approved/orders:1.8.3
~~~

Here, a PR can poison the release base if it can overwrite `dev:latest`. Audit **every `FROM`/`COPY --from` external source** and remote dependency; protected pipelines must use only **base digests and artifacts from trusted sources**.

### 12.2. Separate Cache Repos from Image Repos

A registry may contain:

~~~text
cache/orders-api:main-amd64
cache/orders-api:pr-1842
candidates/orders-api@sha256:<CANDIDATE_DIGEST>
approved/orders-api@sha256:<APPROVED_DIGEST>
~~~

Caches store intermediate build results, differ from final images, and may hold intermediate artifacts. Never let untrusted PRs write to the same cache ref imported by protected releases. Never let `mode=max` export internal sources/secrets into broadly readable repositories.

### 12.3. Cache Integrity Is Not Release Authorization

Content-addressing identifies bytes, not who created the cache. An attacker with publish permissions can export objects with valid hashes. Therefore:

- Protected builders need dedicated cache namespaces and IAM.
- Registry/cache secrets must never be handed to PR jobs.
- Releases verify source/materials/final digests independently of cache hits.
- Maintain a build-from-scratch fallback whenever cache integrity is suspect.
- Scan/sign final artifacts even when nearly every build step reports `CACHED`.

### 12.4. Base Images Also Need Separation and Governance

Dev teams may experiment with new base images for performance; releases must use only base images/digests passing allowlists, publisher verification, and vulnerability policies. When a new CVE emerges:

1. Select a trusted patched base digest.
2. Rebuild the candidate from approved sources/lockfiles.
3. Scan/SBOM/test the new digest.
4. Promote a new version; never mutate bytes of an old immutable release tag.
5. Track running Pods still using older base-derived final images.

**Separating dev/prod images does not mean freezing production updates**; the goal is controlled updates with evidence and clear rollbacks.

### 12.5. Test Artifacts Can Be Malicious or Stale Even When Source Is Unchanged

Images in `candidates/*` could reflect a compromised CI runner, unpinned dependencies, output-altering build args, or tainted builder caches. Thus **candidate repositories are not implicitly fully trusted**; only digests clearing policy gates get promoted.

Production repositories can also accumulate older approved releases whose vulnerability status has degraded. Rely on **current approval metadata and re-scanning**, never assuming "once in the approved repo, safe forever".

### 12.6. Example of Isolating BuildKit Cache Sources When Building Candidates

When trusted builders use a registry cache, isolate cache writers from PRs and production image repos:

~~~sh
# TEMPLATE FOR trusted CI ONLY; do not run verbatim.
# CI must verify protected ref/source, base digest, builder identity, and IAM.
docker buildx build \
  --cache-from type=registry,ref="$PROTECTED_MAIN_CACHE_REF" \
  --cache-to type=registry,ref="$PROTECTED_MAIN_CACHE_REF",mode=min \
  --tag "$CANDIDATE_IMAGE_REF" \
  --push .
~~~

`--cache-from` imports cache; `--cache-to` exports cache. If `$PROTECTED_MAIN_CACHE_REF` is shared for import/export, only trusted jobs may write and concurrent cache ref mutations must be controlled. In some systems, using **per-CI-run/branch cache refs** and conditionally promoting caches avoids concurrent-writer interference.

For untrusted PRs, run **without importing/exporting protected caches**, or use sanitized read-only/per-PR cache namespaces per policy. `mode=min` narrows some exported intermediates yet does not prevent secret leaks if a Dockerfile bakes secrets into layers. Cache hits never replace final SBOMs, vulnerability scans, tests, signatures/provenance, or promotion gates.

## 13. Vulnerability Scanning and Image Handling by Environment

### 13.1. Do Not Turn Dev into Production Just Because "Zero Criticals"

A dev image can include debuggers, shells, build tools, source code, test fixtures, or dependency snapshots. Even if a vulnerability scanner reports zero Criticals at scan time, that image may still:

- Hold credentials/test data baked into layers.
- Run services as root with unnecessary writable filesystems.
- Expose debug endpoints, framework dev servers, or remote inspectors.
- Originate from unreviewed source commits.
- Lack signatures/provenance from trusted release builders.
- Be untested against production configs, architectures, or security policies.

**Vulnerability scanning is one gate, not the entire promotion policy.** Production images require multi-layer evidence.

### 13.2. Triaging Findings by Artifact and Deployment

| Scenario | Handling |
| --- | --- |
| CVE only in dev/debug image | Fix/restrict within dev trust tier per policy; never deploy debug images to prod |
| CVE in candidate runtime image | Triage via vendor advisories, fix availability, exploitability, and policy pre-approval |
| New CVE in approved, undeployed image | Evaluate whether release eligibility remains; revoke approval if needed |
| New CVE in running production digest | Map workload inventory, assess exposure/impact, patch/mitigate, roll out new digest |
| CVE in builder/compiler image | Address build supply-chain/CI, not solely final runtime scans |
| CVE in host kernel/runtime | Patch node/container runtime per plan; rebuilding app images won't patch the kernel |
| False positive from distro backport | Record vendor advisory/build revision and time-bound narrow exception; never disable scanner |

In all cases, **match exact digests and platforms**. An OCI index can ship different package versions per architecture; scanning `amd64` does not clear `arm64`.

### 13.3. Why Staging Passed While Production Scan Fails

Possible reasons:

- Vulnerability databases/advisories updated after staging tests.
- Registry copying altered manifests, causing the scanner to inspect a different artifact/platform.
- Production deployed a different digest due to tag drift or different rollout.
- Staging and production differ in environment/features, altering risk assessment despite identical bytes.
- Admission policies tightened or exceptions expired.

**Handling:** Never mutate tags to bypass gates. Compare image digests and scanner DB timestamps; triage findings, build a new candidate if patched, or obtain scoped owner/expiry exceptions per policy. Re-test and re-approve whenever the artifact changes.

### 13.4. Conditional Blocking Policies Must Be Transparent

A policy can block release when:

- An actively exploited vulnerability affects the artifact and exceeds organizational risk thresholds.
- A severe finding is reachable in production without patch/mitigation.
- SBOMs or scans/attestations are missing for the exact subject digest.
- Only one platform was scanned for a multi-platform workload.
- The image risks leaking secrets or holds unwanted build artifacts.
- Exceptions are expired or unapproved.

Not every high-CVSS CVE carries equal risk in every setup; weigh CVSS, EPSS, vendor advisories, threat intelligence, and workload exposure. However, **never let PRs self-author `not_affected` claims** to bypass release gates.

## 14. Registry Governance: Retention, Quotas, Immutability, Auditing, and Cleanup

### 14.1. Why Image Separation Also Helps Lifecycle Management

Dev/PR images churn rapidly; production images must stay available long enough for rollouts, forensics, and rollbacks. Applying one uniform retention rule across all repositories risks:

- Dev images exhausting storage and causing quota/availability outages.
- Production digests getting purged before rollout or audit windows close.
- Running workloads surviving on old node caches while new Pods fail pulls because manifests/layers were garbage collected.
- Signatures/SBOMs getting purged or orphaned during artifact cleanup.

**Retention should vary by trust tier and operational need**, backed by dependency inventories across objects.

### 14.2. Illustrative Retention Policy

| Zone | Purpose | Directional Retention / Lifecycle |
| --- | --- | --- |
| PR images | Short-term validation | Short TTL, per-PR cleanup after closed/merged per policy |
| Dev images | Developer iteration | TTL/quotas and branch tags allowing bounded self-service cleanup |
| Candidate images | Testing and approval | Retain until release decision and audit window completion |
| Approved images | Production releases and rollbacks | Protect active/current/previous approved digests; longer retention |
| Build cache | CI acceleration | Separate TTL/GC; never treated as a release source |
| SBOMs/signatures/attestations | Auditing and verification | Retain aligned with artifact lifecycle and regulatory needs |

No single retention day-count fits every organization. Choose windows based on release cadence, RTO/RPO, rollback policies, data classification, compliance, and storage cost.

### 14.3. Tag Cleanup Differs from Object Deletion

In registries, deleting a tag may only remove a reference name, or carry vendor-specific semantics for manifests and garbage collection. A digest can be referenced by multiple tags or OCI indexes; deleting shared objects/layers recklessly breaks valid images.

Before cleaning up:

1. Check whether the digest remains referenced in production/staging/rollback inventories.
2. Map related OCI indexes/child manifests, signatures, and SBOM/referrers.
3. Verify exact API/vendor behavior for tag deletion, manifest deletion, repository deletion, and GC.
4. Preserve forensic evidence during incidents or legal holds.
5. Run dry-runs/reports before deleting; separate approver and executor for high-risk deletions.
6. Post-cleanup, test pulling retained digests using an authorized verification job.

Never run a blind `delete all untagged` script without liveness checks. Some artifacts are accessed exclusively by digest, without tags.

### 14.4. Audit Trails Matter More Than Tag Naming

A production-grade registry should log:

- Which principal logged in/pushed/tagged/deleted/promoted, when, and in which repository.
- Source and target digests before and after changes.
- IAM/policy/retention configuration edits.
- Artifact/signature/attestation publications and verification failures where supported.
- Download/access events at privacy- and performance-appropriate granularity.
- Replica/mirror sync events, checksum mismatches, and unavailability errors.

Logs are trustworthy only when retention and modification permissions are restricted. Never log raw registry passwords, tokens, or secret values. Correlate logs across CI, registries, and Kubernetes to prove which artifact actually ran.

### 14.5. Quotas and Availability

A runaway PR or broken build can push thousands of layers/tags, filling storage and blocking production pulls even though production images were untouched. Mitigate by:

- Setting quotas/rate limits on dev/PR namespaces.
- Bounding token scopes and CI job concurrency.
- Separating storage/replication capacity by criticality.
- Monitoring push failures, storage utilization, manifest counts, and 5xx/timeouts.
- Designing registry HA, approved mirrors/pre-pulls, and emergency fallbacks **without lowering trust policies**.

Registry DoS/availability is a genuine security concern alongside tag overwrites and malicious image payloads.

## 15. Eight Incident Scenarios Caused by Poor Image Separation

The following scenarios are **hypothetical conditionals**, not descriptions of live incidents in a real registry.

### 15.1. Scenario A — Dev Overwrites `prod` Tag

**Context:** Developers hold push rights across all repositories, and the registry uses a mutable `orders-api:prod` tag. A dev pipeline command accidentally publishes an unreviewed binary onto that tag.

**Potential impact:** New Pods or deployments using that tag pull the wrong image, creating replica drift and putting unreviewed code into production.

**Investigation:** Registry audits, tag→digest timeline, actor, CI job, Pod `imageID`s, admission state.

**Prevention:** Remove dev write access on approved repos, enforce immutable release refs, digest-pin deployments, and enforce signature/provenance admission.

### 15.2. Scenario B — PR Released via Shared Robot Token

**Context:** Fork PRs run workflows able to reach release/signing registry tokens, or trigger privileged workflows controllable by PR inputs.

**Risk:** Unreviewed PR code publishes candidate/approved images or corrupts release decisions if policies trust PR-writable data.

**Controls:** Isolate workflows and credentials, enforce OIDC conditions on protected refs/identities, never sign untrusted PR outputs, and separate runner/cache state.

**Note:** Never assume all PR providers withhold secrets automatically; audit **effective workflow permissions**, including triggers and reusable workflows.

### 15.3. Scenario C — Tested Image A, Production Runs Image B

**Context:** Staging builds early in the day; production rebuilds from `runtime:latest` later that day. Same source commit, different base image.

**Risk:** Test evidence bound to A does not cover B; libraries/CVEs/configs can differ, causing functional or security bugs.

**Controls:** Build candidates once, test by digest, promote approved artifacts; if B must be rebuilt, require dedicated testing/scanning/signing/approval for B.

### 15.4. Scenario D — Cross-Registry Copy Alters Digest, Invalidating Signatures

**Context:** An image is signed in registry A; copying to B alters manifest media types/annotations, producing a different target digest. The release pipeline checks only the source signature.

**Risk:** Production admission fails to find a signature for the target subject, or the pipeline mistakenly assumes source evidence covers the target.

**Controls:** Verify target manifests/indexes/platforms, copy/re-issue attestations and sign the target digest per policy, and record mappings/audits.

### 15.5. Scenario E — Debug Image with Secrets and Shell Reaches Production

**Context:** A dev image includes a debugger, test endpoints, `.env`, or local configs in layers. A release job promotes it by mistake because selection relied only on a `release-ready` tag.

**Risk:** Credential exposure, expanded attack surface, debug code/features active unexpectedly.

**Controls:** Separate dev runtimes from production candidates, run secret/image scanners, use `.dockerignore`, isolated builders, signature provenance, test final artifacts, and review sources.

### 15.6. Scenario F — Prod Pull Secret Has Push/Delete Rights

**Context:** A Secret in a production namespace holds a registry admin password. Workloads only need to pull, yet the account can edit and delete repositories.

**Risk:** Secret exposure or account abuse threatens the production registry and many workloads simultaneously.

**Controls:** Pull-only identities, repo-level scoping, rotation, RBAC limits on Secret reads, registry auditing, and separating admin/promotion identities.

### 15.7. Scenario G — Retention Deletes Digest Needed for Rollback

**Context:** Cleanup removes "untagged manifests" from the approved repo. A prior release referenced solely by digest by controllers lost its tag after channel updates.

**Risk:** Rollbacks or scale-outs/new Pods fail to pull, prolonging outages.

**Controls:** Inventory active/rollback digests, protect referenced manifests/referrers in retention, run dry-run cleanups, verify pulls post-cleanup, and maintain backups/replication.

### 15.8. Scenario H — Signed Image Without Issuer Verification

**Context:** Admission checks only that any signature exists, ignoring signer identity, trusted workflow, issuer, or subject provenance.

**Risk:** Anyone able to sign arbitrary artifacts can make unapproved images pass admission.

**Controls:** Enforce identity/issuer policies, signed attestations, image digest allowlists, or release approval decisions bound to trusted subjects; run negative tests.

### 15.9. Prioritizing Severity by Impact

| Scenario | Assessment Focus | First Action |
| --- | --- | --- |
| Untrusted PR holds production publish access | Path from untrusted code → trusted artifact | Isolate credentials and halt promotion |
| Production tag overwritten | Are Pods running unapproved digests? | Preserve audits, list running digests, lock refs |
| Prod registry push token leaked | Can images/refs/artifacts be modified? | Revoke/rotate, contain, and investigate |
| Pull-only token leaked | Can private images/source/layers be read? | Revoke and assess data access; never assume zero risk |
| Registry mirror missing signatures/index | Pull failures or policy bypasses? | Halt target rollout, verify manifests/evidence |
| Cleanup deleted rollback artifact | Recovery/availability impact? | Stop cleanup, restore verified exact-digest artifact |
| Test/prod digest mismatch | Evidence no longer covers running artifact | Pause promotion, test/scan/sign the exact artifact |

Prioritization depends on **running artifacts, credentials, data, and attacker reach**. Even accidental operational tag drift still requires control and traceability.

## 16. Approval and Exception Policies by Environment

### 16.1. Dev Exceptions Must Not Auto-Apply to Production

Examples:

- Dev may test a newer base image for compatibility, while production restricts to vetted sources.
- Dev may enable debug endpoints, while production forbids them or requires explicit exceptions.
- Dev scanners may warn only, while production release gates block per policy.
- Staging uses test secrets rather than production secrets, yet differences affecting exploitability must still be evaluated.

Every exception must be scoped by **artifact digest/platform, environment, finding/policy ID, and expiration**.

### 16.2. Defining "Approved"

An "approved image" means:

1. Source is approved per workflow.
2. Builder identity/provenance matches policy.
3. Bases/dependencies are resolved and controlled.
4. Artifact digest/platforms are recorded and tested against that exact object.
5. SBOM, vulnerability/secret/license checks, and exceptions satisfy policy at review time.
6. Signatures and trusted release decisions verify cleanly.
7. Target registry has proper permissions/retention/auditing.
8. Target deployment/admission verifies the exact digest and runtime baseline.

Approval is a **point-in-time, evidence-backed status**, not a permanent trait of a tag or repository. If an actively exploited CVE emerges later, deployment approval for an older digest may need revocation even though it previously passed.

### 16.3. Risk Acceptance and Break-Glass

Under emergencies, organizations may temporarily deploy an image not meeting every gate. Policy must specify:

- Activation criteria and authorized approvers.
- Exact digest/source/scan findings exempted and strict expiration.
- Compensating controls (network isolation, RBAC, restricted capabilities, heightened monitoring).
- Tamper-resistant auditing that deployers cannot erase.
- Plan to complete verification and replace the artifact once the emergency passes.
- Safeguards preventing exceptions from auto-carrying over to future versions.

Never create an "emergency shortcut" using an everyday prod admin token. Break-glass requires dedicated bounded rights, expiration, and monitoring.

## 17. Runbook When an Unapproved Image Is Suspected in Production

### 17.1. Scoping the Incident

When registry alerts report anomalous tag shifts, admission detects signature failures, or runtime inventory spots unfamiliar digests:

1. Record alert, timestamp, registry/repository, tag/ref, and **before/after digests**.
2. Identify which principal pushed/mutated/deleted and associated CI runs.
3. Gather source commits, build provenance, SBOM/scans, and signatures for suspect digests.
4. Identify all namespaces/clusters/nodes/Pods/Jobs using each digest.
5. Inspect deployment revisions, GitOps history, canaries, and rollback refs.
6. Determine whether secrets/registry tokens leaked or policies/builders were altered.

Never declare "the entire cluster is compromised" from a tag shift alone; separate **observed drift** from **hypothesized exploit/compromise**.

### 17.2. Preserve Evidence and Isolate the Release Path

- Preserve registry audit logs, manifest digests, evidence references, CI workflow runs, and deployment states.
- Disable suspect leaked tokens; re-issue narrowly scoped credentials to trusted jobs.
- Block exports/pushes/promotions from untrusted principals into approved repositories.
- Place holds on cleanup/garbage collection that could erase evidence.
- Pause rollouts/automation relying on suspect mutable tags.
- Coordinate with SRE/security to preserve availability while isolating.

Never delete tags prematurely: that can orphan forensic references or break Pod pulls. Controlled isolation requires knowing running artifacts and recovery plans first.

### 17.3. Restoring a Trusted Artifact

1. Select a last-known-good **approved digest** and verify it against current trust and vulnerability policies.
2. Confirm the artifact, child manifests, and signatures/SBOMs are pullable from the target registry/mirror.
3. If needed, rebuild from protected source on a trusted clean builder; scan/test/sign and promote to a new digest.
4. Deploy explicitly by digest via canary/rolling update or node isolation depending on severity.
5. Confirm all relevant running Pods, Jobs, and namespaces converge on the intended artifact.
6. Investigate potential exposure of Secrets, registry credentials, cloud tokens, and application data.
7. Monitor runtime behavior and alerts; close the incident once evidence is complete.

**Rollback is not automatically safe:** a prior digest may carry newer CVEs. Balance threat exposure against availability and pair with mitigations.

### 17.4. Root Cause Remediation

| Root Cause | Control to Improve |
| --- | --- |
| PR token holds push on approved repo | Separate identities, OIDC trust conditions, scoped IAM |
| Mutable production tags | Immutable release tags + digest deployments |
| Admission skips issuer/subject checks | Enforce trusted signer/provenance policies; run negative tests |
| Test/prod rebuild divergence | Build once/promote same artifact; track digest mappings |
| Untrusted cache taints release | Isolate builders/caches; verify dependencies/materials |
| Registry replication drops evidence | Target-side verification and referrer copying |
| Cleanup deletes production artifacts | Inventory-driven retention and delete protections |
| Unknown which digest Pods run | Runtime inventory and GitOps/admission reporting |

### 17.5. Incident Closure Criteria

Close only with evidence that:

- Untrusted publish paths are blocked or controlled under approved interim measures.
- Relevant credentials were evaluated and rotated/revoked as needed.
- Affected artifacts, final digests, and runtime workloads are fully reconciled.
- Production is running verified trusted/restored digests.
- Data/secret/host impact was investigated within scope.
- Registry policies, retention, CI, and admission fixes have assigned owners and re-tests.
- Evidence is retained for audits and lessons learned.

## 18. Diagnosing Failures When Separating and Promoting Images

### 18.1. Pull Failures Are Not Always Permission Errors

`ImagePullBackOff` can stem from credentials, missing manifests/layers, registry networking, DNS/TLS, wrong tags/digests, rate limits, or architecture mismatches. Never fix it by making the entire registry public or putting an admin token in an `imagePullSecret`.

| Symptom | Hypothesis to Test | Safe Resolution |
| --- | --- | --- |
| `401 Unauthorized` on prod pull | Invalid/expired pull identity, wrong audience or token scope | Rotate/provision repo-scoped pull-only identity per workload |
| `403 Forbidden` | IAM deny, project policy, repository allowlist | Check effective policies and roles; never grant wildcard push |
| `manifest unknown`/`not found` | Missing digest/tag, deleted, or incomplete copy | Check target manifests, retention/replication, and release records |
| `no matching manifest for linux/arm64` | Target index missing architecture or replication missed child manifest | Build/replicate/verify all platforms; never deploy wrong arch |
| `x509: certificate signed by unknown authority` | Missing registry TLS trust chain/CA or proxy misconfiguration | Provision proper CA trust via admin channels; never disable TLS checks |
| `429 Too Many Requests` | Rate limits/quotas or auth throttling | Limit pull bursts, use approved mirrors, capacity plan |
| Signature verification failure | Wrong artifact subject, signer/issuer mismatch, missing referrer | Verify target digest, signer policy, and referrer/attestation copying |
| Staging PASS, prod binary differs | Rebuild/tag drift or wrong platform | Compare digests and CI builds/sources/materials; promote exact artifact |
| `latest` points to strange image | Mutable tag overwritten or stale mirror cache | Audit tag history, IAM, runtime `imageID`s, and pin digests |
| Old prod Pods haven't updated | Deployment didn't roll out, pinned digest unchanged, or rollout stuck | Inspect desired template, controller, and Pod statuses; don't trust tag updates |
| Registry push denied | Robot account is pull-only or candidate namespace protected | Confirm pipeline matches trust tier; don't grant prod push recklessly |
| Rollback pull fails | Garbage collection purged previous approved digest | Restore artifact from trusted source; fix retention references |
| Dev image deployed despite valid signature | Policy checks "signature exists" without checking trusted issuer/release identity | Tighten verifier identity and release approval attestations |
| Dev repo/quota full | PR/branch tags and caches never garbage collected | Enforce separate quotas/retention; never delete prod digests |

### 18.2. Controlled Diagnostic Workflow

1. Record environment and **exact error message** rather than flipping registry policies wholesale.
2. Inspect desired image ref, Pod status, and `imageID` (if present) via read-only APIs.
3. Inspect manifest/index and expected platforms in the target registry.
4. Verify pull identity/IAM/TLS within existing permissions without printing passwords/tokens.
5. Cross-check registry audits and replication history.
6. If admission failed, check policy version, signer/issuer, subject digest, and evidence freshness.
7. If the wrong artifact exists, roll back/promote through trusted workflows; never fudge tags manually to mask errors.
8. Record evidence, fixes, and regression tests—especially across both `amd64` and `arm64` if used.

### 18.3. Risk-Increasing Anti-Patterns

~~~text
Not recommended:
  - Opening anonymous pull on private repositories to fix 401.
  - Using registry admin passwords as imagePullSecrets.
  - Disabling signatures/admission when mirrors drop referrers.
  - Using --insecure-registry or disabling TLS validation as a long-term fix.
  - Retagging dev images as prod without comparing digests/sources.
  - Rebuilding separately for prod while reusing staging scan/test reports.
  - Purging all untagged digests without a runtime/rollback inventory.
  - Letting PR workflows publish to approved repositories to speed up releases.
~~~

An operational failure signals a need to understand the **right trust boundary**. Safe fixes open only the exact least-privilege path or supply missing evidence/artifacts.

## 19. Operational Policies and Monitoring Metrics

### 19.1. Meaningful Metrics

| Metric | Why It Matters | Misinterpretation to Avoid |
| --- | --- | --- |
| % production workloads digest-pinned | Measures image identity stability | Digest pinning does not prove the artifact is trusted |
| % approved digests with policy-valid signatures | Measures publisher/identity verification | Any arbitrary signature is insufficient |
| % approved digests with in-scope SBOM/scan/provenance | Measures release evidence coverage | Old scans may miss newer advisories |
| % promotions with source→target digest mapping | Detects unverified copy/rewrites | Mapping alone doesn't guarantee target verification passed |
| Count of prod repo write principals | Measures publish privilege surface | Even one leaked token remains high risk |
| Count of untrusted push attempts to approved repos | Signals IAM drift/abuse | Does not automatically mean compromise succeeded |
| Time to revoke exposed registry credentials | Measures incident response speed | Must also assess blast radius |
| Signature/admission failures during rollouts | Flags artifact/policy mismatches | May indicate verifier availability rather than attack |
| % mirror targets with complete index/platform/evidence | Measures multi-region rollout readiness | Tag existence alone is insufficient |
| Count of active/rollback digests mistakenly purged | Highlights availability & audit gaps | Never discourage proper cleanup just to lower counts |
| % incident tickets able to map running digests | Measures runtime traceability | Inventory must include batch/ephemeral workloads |

### 19.2. Responsibility Assignment Matrix

| Role | Primary Responsibilities |
| --- | --- |
| Application team | Source code, dependency locks, functionality, candidate tests |
| CI/build platform | Trusted builders, isolation, cache scopes, release provenance |
| Registry/platform owner | IAM, project/repo boundaries, retention, replication, audits, and TLS |
| Security team | Signer trust policies, SBOM/CVE triage, exceptions, threat monitoring |
| Release owner/controller | Approvals and promotion, source-target mapping, rollouts |
| SRE/Kubernetes owner | Admission, imagePull identities, runtime inventories, availability/rollbacks |
| Incident response | Evidence preservation, token revocation, impact analysis, root cause |

In smaller organizations, one person may wear multiple hats, yet **technical identities/permissions** should remain separated at high-risk boundaries. One "super-admin" automation account spanning all stages negates governance regardless of org charts.

### 19.3. Defining SLOs and Exception Boundaries

Depending on your system, set operational targets for:

- Patch SLAs for fixable CVEs weighted by exploitability/business severity.
- Percentage of release images carrying digest-bound provenance and SBOMs.
- Time to restore registries or approved mirrors.
- Time to detect an unapproved digest in production.
- Time to rotate tokens and restore pulls after credential expiration.
- Drift rate between approved release inventories and running Pods.

Never chase "zero CVE" targets by broadly suppressing findings. Distinguish **fixed**, **not affected with evidence**, **mitigated**, and **time-bound risk accepted**.

### 19.4. Changing Ownership or Migrating Registries

When transferring teams, relocating repositories, or switching vendors:

1. Inventory image/artifact digests, signatures, SBOMs/attestations, and child manifests.
2. Document current users/roles, robot accounts, token scopes, and consumer clusters.
3. Design new trust policy mappings with least privilege from day one.
4. Copy and verify artifacts + evidence rather than counting tags.
5. Prepare rollbacks/mirrors and test TLS and identity federation.
6. Migrate workloads gradually by approved digest, monitoring runtime/availability.
7. Revoke old credentials once consumers migrate, retaining audits per policy.

Registry migration is also a **trust boundary change event**, not merely a data transfer task.

## 20. Exercise A — Classifying Image References and Registry Permissions

### 20.1. Objective

Learners classify image refs across dev, test/candidate, and production, spot mutable tags, and verify artifact identities. This requires no `push` or `delete` permissions: use mock datasets or `read` APIs on an authorized lab registry.

### 20.2. Mock Dataset

| ID | Image Ref | Status |
| --- | --- | --- |
| A | `registry.example.test/dev/orders-api:feature-x` | Dev branch, mutable tag |
| B | `registry.example.test/pr/orders-api:pr-215` | Unreviewed PR |
| C | `registry.example.test/candidates/orders-api@sha256:<D1>` | Candidate from protected CI |
| D | `registry.example.test/approved/orders-api:1.8.3` | Immutable release tag per registry policy |
| E | `registry.example.test/approved/orders-api@sha256:<D2>` | Approved image digest |
| F | `public.example.test/orders-api:latest` | Public reference lacking trust evidence |
| G | `registry.example.test/cache/orders-api:main` | Build cache, not a release image |

### 20.3. Tasks

For each ref A–G:

1. Assign a trust tier and explain why **never to rely solely on folder/tag names**.
2. Which principals should have pull/push/delete permissions?
3. Which refs can reach production after verification and approval?
4. When given only a tag, what extra details prove which digest was tested?
5. If E carries a signature, which issuer/identity/subject/trust root checks apply?
6. If D is an immutable tag, can you deploy with it, and why still pin digests?
7. If C and E have different digests, is that automatically wrong? Which source-target mappings/manifest checks are needed?
8. If F is a public image, what verifications are required before trusting it?

### 20.4. Read-Only Lab Inspection

If granted access and an authorized lab registry has real refs, inspect with:

~~~sh
# READ-ONLY EXAMPLE; substitute authorized real refs.
docker buildx imagetools inspect \
  registry.example.test/candidates/orders-api:commit-<SHA>

docker buildx imagetools inspect \
  registry.example.test/approved/orders-api:1.8.3
~~~

Compare:

| Item | Candidate | Approved |
| --- | --- | --- |
| Tag/reference | ... | ... |
| Index/manifest digest | ... | ... |
| Available platforms | ... | ... |
| Subject in SBOM/scan | ... | ... |
| Signer/trust policy | ... | ... |
| Promotion source/target mapping | ... | ... |

This is inspection only; **`imagetools inspect` cannot display registry IAM**, so obtain role policies/audit records from the owner or authorized read-only admin metadata. If the registry is unreachable, use the mock table and mark items unverified rather than fabricating output.

### 20.5. Guided Solution

- A/B/G: must never be deployed to production by default—they belong to dev/PR/cache trust tiers and risk mutability or missing evidence.
- C: candidate eligible for release **only after** verification, testing, and approval.
- D: tag names/immutability aid release hygiene, yet still require resolving the digest and checking signer/scan/provenance.
- E: suitable only when `D2` actually passes trust evidence/policy in an authorized target registry.
- F: lacks evidence; public hosting or the word "`latest`" creates zero trust.

**Key takeaway:** `:prod` does not mean production-approved, `@sha256` does not inherently mean secure, and even an `approved` repository still requires governance.

## 21. Exercise B — Designing a Three-Tier Permission Matrix

### 21.1. Context

A company has four principals:

- `dev-bot`: builds developer branches.
- `pr-ci`: runs code from PRs, including forks.
- `release-ci`: builds candidates after protected merges.
- `promotion-controller`: receives release approvals and publishes artifacts to the approved repository.

Currently, `dev-bot` and `pr-ci` share one robot token with `push` access across all repositories, and production nodes also use it to `pull`. This is a **flawed hypothetical design**.

### 21.2. Tasks

Complete the table:

| Principal | Read dev | Write dev/PR | Write candidate | Promote approved | Read approved | Delete/Policy |
| --- | --- | --- | --- | --- | --- | --- |
| `dev-bot` | ... | ... | ... | ... | ... | ... |
| `pr-ci` | ... | ... | ... | ... | ... | ... |
| `release-ci` | ... | ... | ... | ... | ... | ... |
| `promotion-controller` | ... | ... | ... | ... | ... | ... |
| Production kubelet identity | ... | ... | ... | ... | ... | ... |

Conditions to satisfy:

1. No PR/dev principal holds write access to candidate/prod repos used by protected CI/releases.
2. Production nodes hold strictly pull-only access to the approved repo.
3. Promotion controller acts only post-gates and auditing, without altering source code.
4. Delete/retention/IAM rights belong to a separate maintenance role with approvals.
5. CI uses short-lived credentials or narrowly scoped robot tokens with rotation.
6. A compromised token can be revoked without instantly breaking all pulls thanks to separated identities.

### 21.3. Suggested Answer

| Principal | Primary Permissions | Prohibited |
| --- | --- | --- |
| Developer bot | Pull bases, push assigned dev namespace | Push protected approved/candidate repos |
| PR CI | Pull sanitized bases, push ephemeral PR if needed | Signing/prod tokens, push releases, alter policies |
| Trusted release CI | Pull verified bases, push candidates, publish evidence | Self-modifying approved repo outside promotion policy |
| Promotion controller | Read approved candidates, publish approved artifacts with audit | Running unreviewed PR code, IAM admin |
| Production kubelet | Pull approved artifacts | Push, retag, delete, manage IAM |
| Registry admin | Govern via break-glass/change control | Using admin tokens as everyday credentials for workloads |

"Renaming tokens" is never enough: audit **effective registry IAM**, workflow triggers, and runner privileges.

### 21.4. Advanced Questions

- If a registry has no distinct `promote` action, how can protected jobs/controllers enforce equivalent separation?
- With a single registry instance, can project-level IAM reliably stop dev from writing to prod?
- If a scanner must pull all candidates without write rights, which role fits best?
- When cluster node identities access the registry, how should pull rights be constrained by namespace or node pool?
- If a signer private key sits inside the candidate build job, who can trick that job into signing arbitrary artifacts?
- If a PR job can edit CI configs, which OIDC conditions keep it from obtaining release tokens?

**Rubric:** Passes when the permission matrix fits, enforcement/rotation/auditing controls are specified, and the PR→release trust boundary is clearly addressed.

## 22. Exercise C — Verifying Release Candidates and Multi-Registry Promotion

### 22.1. Context

A team built a multi-platform candidate from commit `C42`:

~~~text
Source candidate:
  registry.example.test/candidates/orders-api@sha256:<IDX_C>
  linux/amd64 child digest = sha256:<AMD_C>
  linux/arm64 child digest = sha256:<ARM_C>

Staging:
  test report T1: candidate index digest <IDX_C>
  security report S1: linux/amd64 checked
  security report S2: linux/arm64 pending

Target approved registry:
  prod-registry.example.test/approved/orders-api:1.8.3
  target index digest = sha256:<IDX_P>

Observation:
  <IDX_P> differs from <IDX_C>
  copy tool notes it converted manifest representation
  target signatures/referrers not yet checked
~~~

All values above are **simulated data**. No real registry is accessed in this exercise.

### 22.2. Tasks

You are the pre-promotion reviewer. Answer:

1. Can you approve immediately because staging T1 passed?
2. Does an `amd64`-only scan suffice for an index containing `arm64`?
3. Why can `IDX_P` differ from `IDX_C` even when application binary logic is identical?
4. Which target objects must exist for an `arm64` Pod to pull successfully?
5. Does the signature on source subject `IDX_C` automatically validate `IDX_P`?
6. If referrers/SBOMs were lost during copying, what must happen for target policy to pass?
7. Which steps confirm production deployed the right artifact `imageID`?
8. If evidence is missing and the business demands an urgent release, how should exceptions work?

### 22.3. Gate Matrix to Complete

| Gate | Currently Available | Still Needed | PASS/FAIL |
| --- | --- | --- | --- |
| Protected source + trusted builder | Commit `C42` metadata exists | Verify signer/provenance | ... |
| Candidate index identity | `IDX_C` available | Inspect descriptors/architectures | ... |
| Target index identity | `IDX_P` differs from `IDX_C` | Verify rewrite and source-target mapping | ... |
| Platform `amd64` | Scan S1 | Verify scope/digest/version | ... |
| Platform `arm64` | S2 pending | Complete required scan/tests | ... |
| Staging test | T1 PASS on `IDX_C` | Verify representation differences and target behavior | ... |
| Signature/attestation | Source evidence may exist | Verify subject `IDX_P`/target referrers | ... |
| Registry IAM/immutability | Unclear | Verify protected writers, retention | ... |
| Production pull/admission | Not deployed yet | Target-side verification and canary | ... |

### 22.4. Solution Guide

**Do not approve yet:** `arm64` scan and target-side signature/referrer verification are missing. Digest differences can stem from changed manifest bytes/media types/annotations/index representation; inspect manifests/child descriptors, record the mapping, verify the target subject, and re-issue target attestations/signatures if needed. Source tests do not replace target-side verification when target artifact representation changes. **Do not assume "different digest" always means malware**; treat it as an investigation trigger.

### 22.5. Read-Only Checks Using OCI-Capable Tools

When an organization has two **authorized registries** and proper tooling, inspect-only commands look like:

~~~sh
# Read-only; substitute valid authorized registry refs.
docker buildx imagetools inspect \
  registry.example.test/candidates/orders-api:1.8.3-rc1

docker buildx imagetools inspect \
  prod-registry.example.test/approved/orders-api:1.8.3
~~~

These commands surface manifest/index/platform metadata within tool capabilities; they **do not fully verify registry IAM, attestations, or scanner policies**. Use approved tools/systems to validate the remaining gates. Never test `push`/`delete` against production registries in exercises.

### 22.6. Completion Criteria for Exercise C

- Clearly explains why evidence is incomplete.
- Binds tests/scans/signatures to exact index/child/platform subjects.
- Understands digests can change if copying rewrites manifests.
- Proposes target-side verification and mappings.
- Keeps PR/dev tokens out of promotion.
- Describes post-deployment running digest verification.

## 23. Exercise D — Tag Drift Incident Drill and Access Revocation

### 23.1. Simulated Timeline

~~~text
09:00  Staging test PASS on image digest D1 from candidates registry.
09:25  Release ticket approves D1.
09:40  Audit log: tag orders-api:prod changed from D1 to D2.
09:41  Writer: shared-ci-robot (token shared by both PR and release).
09:50  Production cluster has 4 Pods: 2 report imageID D1, 2 report D2.
10:02  Scan service finds no signed provenance for D2.
10:15  Platform discovers D2 was built from an unreviewed PR.
~~~

All data is mock tabletop input; do not attack registries or run containers.

### 23.2. Role-Based Tasks

Assign roles:

- **Incident lead:** determines severity, scope, and evidence preservation.
- **Registry owner:** audits IAM, ref history, token rotation, and cleanup holds.
- **Release owner:** identifies approved D1, signer/scan/provenance, and rollback/rollout plans.
- **Kubernetes owner:** maps Pod `imageID`s, controllers, canaries, and active policies.
- **Application owner:** assesses data/secret/API impact and functional testing.

Draft a prioritized first-30-minutes plan **without causing extra data loss or availability outages**. Include:

1. Block new publish paths from `shared-ci-robot` to the approved repository.
2. Capture logs/audits and preserve manifest/digest references before any cleanup.
3. Identify which Pods are running D2 vs. D1.
4. Verify whether D1 remains trusted and compliant under current CVE policies.
5. Isolate/roll D2 out of production via approved actions and monitor health.
6. Revoke/rotate the shared token and provision separate pull-only and scoped release identities.
7. Update policies: prod digest pinning, immutable tags, trusted signer verification.
8. Check for potential credential/data compromise before closing the incident.

### 23.3. Evaluation Questions

- Why can `2 Pods on D1` and `2 Pods on D2` coexist when using a mutable tag?
- Does reverting tag `prod` back to D1 automatically restart D2 Pods?
- Should D2 be deleted immediately from the registry before collecting forensic evidence?
- If D1 has a newly disclosed CVE, what recovery approach balances availability and security?
- How do you determine whether D2 held sensitive credentials or source code?
- Which layers must change so the PR→production trust boundary breach cannot recur?
- Post-incident, which artifact digests and principals must be reported?

### 23.4. Guided Solution

A mutable tag can resolve at different times, leaving newer and older Pods on different digests. Flipping a tag **never restarts** running Pods. Stop the publish path, preserve evidence, verify the approved artifact, then roll out explicitly by tested digest. If D1 fails current vulnerability policies, choose another valid digest/mitigation rather than blindly rolling back. Separating registry tokens and release identities fixes the root cause rather than just renaming tags.

## 24. Pseudocode for Promotion Control and Production Verification

This pseudocode **is not an executable CI config or policy engine**. It expresses the responsibilities and checks required in a protected workflow:

~~~text
INPUT:
    candidate_ref, source_commit, build_run_id
    target_repo, target_platforms
    approved_base_digests, policy_version, environment=production

require source_commit is on a protected release source/ref
require builder_identity belongs to trusted build pool
require candidate_ref resolves to an immutable digest
require candidate artifact matches declared source/materials

for platform in target_platforms:
    require corresponding child manifest present
    require SBOM/scan scope includes this platform
    require vulnerability/secret/license policy PASS

require trusted signature/provenance verification for candidate subject
require staging test subject digest matches candidate
require approval / exception evidence valid and not expired
require PR/developer identities cannot publish target_repo

promotion_result = approved_release_controller.copy_by_digest(
    candidate_ref,
    target_repo
)

verify target manifest/index/child descriptors exist and are pullable
verify source-to-target digest mapping and artifact integrity
verify signatures, SBOM and required attestations at target
if target_digest != source_digest:
    require acceptable explanation for representation difference
    ensure target subject receives/has valid evidence and trusted signature

record release version, source/target digests, signer, audit identity, time
deploy target approved digest through protected deploy controller
require admission policy verifies trusted subject and runtime baseline

observe all relevant Pods and Jobs:
    compare desired image ref to runtime imageID/manifest
    verify platform and health/readiness
    detect any unapproved digest or lingering old version

enable continuous advisory re-scan, policy drift and registry audit monitoring
~~~

### 24.1. Fail Closed While Maintaining Recovery Paths

If signer verification, SBOM stores, or registries become unreachable, policies may block new releases/rollouts per risk appetite. Prepare ahead of time:

- Trusted registry mirrors with fully replicated evidence.
- Permitted node caches with pinned digests where supported.
- Last-known-good approved digests retained and pullable.
- Trusted emergency release workflows with approvals/expiry, never handing out global admin credentials.
- Monitoring distinguishing `artifact untrusted` from `verification service unavailable`.

**Recovery paths** must never become "pull arbitrary images from the Internet when our registry fails".

### 24.2. Post-Deploy Drift Checking

A controller or scheduled audit should reconcile:

~~~text
Approved release record:
  image D, platform set P, release version V, policy decision E

Desired Kubernetes state:
  deployment template image D, securityContext baseline B

Observed runtime:
  Pods/Jobs imageID per platform, node/cluster, status

Outcome:
  MATCH / MISMATCH / UNKNOWN
  with evidence, reason, owner, review time
~~~

Mark `MATCH` only when subject/artifact mappings hold. If `imageID` shows a child manifest digest differing from the index digest, resolve the OCI relationship properly before flagging drift.

## 25. Common Misconceptions When Separating Dev, Test, and Production Images

| Misconception | Correct Understanding |
| --- | --- |
| "Just naming tags `dev`, `test`, and `prod` isolates environments." | Tags are references; separate write/pull permissions, identities, and approval boundaries |
| "Every environment must build its own image." | For normal releases, use the **same tested artifact digest** across staging and prod with external config |
| "Testing the same source commit guarantees the same image." | Base/dependencies/toolchains/build args/timestamps can differ across builds |
| "Having `:prod` in the name means the image is approved." | Tag names are not signed approvals, provenance, or policy results |
| "A digest is a hash so having a digest makes it safe." | Digests bind bytes, not publisher identity, CVEs, or build path |
| "Version tag `1.8.3` is always immutable." | Only immutable when registry policies/permissions actually enforce it |
| "Tag immutability replaces signatures." | Immutability prevents some overwrites, not verifying who built or approved the artifact |
| "Staging runs `latest` and prod runs `latest`, so they match." | Mutable tags can resolve differently over time/nodes/mirrors |
| "`imagePullPolicy: Always` auto-updates running Pods." | Pull policy applies on container start per kubelet semantics, never triggers rollouts |
| "`imagePullPolicy: IfNotPresent` breaks digest pinning." | Digests still bind content; policy controls pull/cache behavior, not digest identity |
| "Production images must embed production database passwords." | Runtime Secrets/workload identities should supply credentials outside images |
| "Passing a token via `ARG` won't leak because it's build-only." | `ARG`/`ENV`/history/logs/layers can expose it; use scoped secret mounts |
| "A dev image with shell/debugger is fine if vulnerability scan passes." | Debug tools/features/sources/credentials widen attack surface and evade CVE scanners |
| "Push rights to candidate repo imply push rights to production." | Release promotion needs a separate permission/identity and approval gate |
| "Giving PR CI release secrets is fine if it only builds." | PR code can run scripts and steal credentials; isolate untrusted jobs |
| "OIDC is automatically safe regardless of trust conditions." | Must constrain repo/ref/environment/workflow identity, audience, and scope |
| "Sharing one robot account across environments is easier and safe." | Broad shared tokens create huge blast radii and hinder tier-based revocation |
| "Production pull secrets need admin rights to avoid 403." | Kubelet only needs pull on approved repos; admin tokens amplify leak damage |
| "A signed image cannot contain malicious code." | Signing verifies signer/subject, not benign code or clean builds |
| "Any signature suffices for admission." | Must verify trusted signer/issuer/subject and release decisions per policy |
| "Base image SBOM covers the final image." | Final builds add dependencies and artifacts; scan final digests/platforms |
| "An index signature applies uniformly to every child manifest in all tools." | Subject verification depends on signature scope and consumer policy |
| "Copying an image across registries always preserves its digest." | Rewriting manifests/indexes/metadata can change digests; verify targets and evidence |
| "Copying a tag copies all signatures/SBOMs automatically." | Referrers/attestations may be skipped by tools; verify on the target side |
| "Mirror showing tag `1.8.3` means replication is complete." | Verify child manifests/layers and evidence across target architectures |
| "An internal registry doesn't need per-repo IAM." | Internal registries still face push/delete risks and lateral movement |
| "Build caches are also approved images." | Caches store intermediates/data, not gate-passed release artifacts |
| "PRs can share caches with releases because hashes stop tampering." | Content hashes do not replace publisher authorization or builder isolation |
| "The prod repo holds only approved images, so any digest inside works forever." | Advisories, risk policies, and approval states change over time |
| "Changing a tag immediately swaps running Pods' images." | Existing containers keep their bytes; inspect create/restart/rollout and `imageID` |
| "Rollback means moving the `prod` tag back to an old value." | Rollbacks must pick a prior approved digest, check CVEs, and deploy with audit |
| "Deleting untagged images has no consequences." | Digest-pinned deployments, indexes/layers, rollbacks, and referrers may depend on them |
| "Prod retention should be short like dev to save space." | Prod must keep active/rollback/forensic artifacts for availability and compliance |
| "Admission signature PASS means the Pod runs least-privileged." | Supply-chain trust and Pod securityContext/capabilities/RBAC are distinct controls |
| "Reading a Deployment in Git tells you what Pods really run." | Helm overlays, mutations, rollouts, and runtime `imageID`s can differ |
| "Fix registry downtime by disabling TLS/signatures and pulling public images." | Use trusted mirrors and approved emergency paths without breaking trust chains |
| "Deleting a strange image ends the incident." | Must preserve audits, check running digests, credential/data impact, and root cause |

## 26. Review Questions and Suggested Answers

**Q1. Why shouldn't developers and release pipelines share production push rights?**  
Unreviewed source or dev mistakes could overwrite production artifacts when the registry allows writes. Separating permissions blocks PR/dev → release paths and supports tier-based auditing and revocation.

**Q2. Must staging and production always build separate images?**  
No. For identical functionality/versions, build one release candidate and test/promote its exact digest while separating runtime configs and credentials per environment. If binary build variants differ, scan/test/approve each separately.

**Q3. How does a `prod` tag differ from a digest?**  
A tag is a mutable alias if policy allows. A digest identifies manifest/index bytes by hash; you still must verify origin, signatures, policies, and release evidence.

**Q4. If two images share a tag across two registries, are they guaranteed identical artifacts?**  
No. Resolve manifests/digests, platforms, and source-target mappings. Cross-registry copying can rewrite representations, requiring evidence and target verification.

**Q5. Why is testing image A and deploying rebuilt image B from the same commit risky?**  
Dependencies/bases/toolchains/build args or timestamps can alter outputs; testing A does not prove B. Either re-test B or promote the tested artifact A.

**Q6. Why are separate registry namespaces insufficient if an admin token is shared?**  
Any principal holding rights across namespaces can cross logical boundaries. Effective IAM, scoped credentials, and builder/CI isolation are required.

**Q7. Should PR jobs sign images with the production signer?**  
Not by default. PRs run untrusted code and must never hold signing identities or trusted release approvals; only protected workflows/identities should sign per policy.

**Q8. What problem does OIDC federation solve?**  
It mints short-lived credentials bound to workflow identities under strict trust conditions, reducing static tokens. OIDC still fails to separate permissions if repo/ref/job conditions are misconfigured.

**Q9. What permissions does a production `imagePullSecret` need?**  
Only scoped pull/read access to approved repositories with managed rotation; never push/delete/registry admin.

**Q10. Can immutable tags replace digests in Deployments?**  
Registry-enforced immutable tags curb overwrites, yet still require resolving/verifying artifacts, signers, and subjects. Pinning approved digests keeps identity explicit and eases runtime reconciliation.

**Q11. Does `imagePullPolicy: Always` prevent tag drift?**  
No. It neither makes mutable tags immutable nor restarts running Pods when tags move. Use digests and GitOps/admission verification.

**Q12. Why must SBOMs bind to final digests?**  
Final images can include dependencies/build artifacts absent from base images or other candidates; SBOMs must state the exact subject/platform analyzed so release policies check the right target.

**Q13. Does a valid signature guarantee an image has no CVEs?**  
No. Signatures verify signer and subject identity; CVE scanning, SBOMs, policies, and runtime risk triage are separate controls.

**Q14. Why verify issuer/identity with keyless signatures?**  
A signature from an arbitrary identity is not release authorization. Policy must trust signers specifically authorized to create that artifact or approval.

**Q15. Why must an OCI index be checked across multiple platforms?**  
Child manifests hold different bytes/packages. Scanning `amd64` does not automatically cover `arm64`.

**Q16. Can digests change after copying to another registry?**  
Yes, if manifest/index representations get rewritten; inspect source→target mappings, target platforms, and referrers, and sign/verify the exact target digest when needed.

**Q17. What happens if a mirror serves a tag missing the `arm64` child manifest?**  
`arm64` nodes fail to pull. Promotion needs a gate verifying complete manifests/layers/platforms at the destination.

**Q18. Why separate `ConfigMap` and `Secret` from images?**  
To keep artifacts uniform across staging/prod, prevent baking secrets into layers, and support controlled per-environment rotation/configuration.

**Q19. What is the risk of `ENV DB_PASSWORD=...` in a Dockerfile?**  
Values appear in image config/history and distribute to everyone with pull access. Supply runtime Secrets/workload identities instead of baking credentials.

**Q20. How does a release controller differ from trusted build CI?**  
Builders produce candidates and evidence; controllers verify approvals/gates and promote to approved repos under a separate identity. Separating rights prevents self-approval/publishing from untrusted paths.

**Q21. Can build caches serve as production source images?**  
Not as approved artifacts. Caches hold intermediate build results with separate trust boundaries/visibility; releases require verifying final digests and source materials.

**Q22. If registry tag `1.8.3` is immutable, do we still keep earlier digests for rollbacks?**  
Yes. Retention and inventories must ensure prior artifacts, layers, and evidence remain pullable—not only the current tag.

**Q23. Why shouldn't all untagged manifests be deleted?**  
Artifacts may be deployed by digest, referenced by OCI indexes, needed for rollbacks, or represent referrers/attestations; check dependency inventories and retention policies first.

**Q24. What is the first step upon finding a prod Pod running an unfamiliar digest?**  
Preserve audits/evidence, inspect desired vs. actual image refs, registry tag timelines, actors, and affected workloads; block untrusted publish paths before restoring an approved digest.

**Q25. Does pointing the `prod` tag back to an earlier digest revert Pods running D2 back to D1?**  
No. Running Pods/containers keep their current image bytes; controlled deployment updates/rollouts and `imageID` verification are needed.

**Q26. Why compare `spec.containers.image` with `status.containerStatuses.imageID`?**  
Spec records the desired reference; status reports the actual runtime artifact per implementation formatting. They can diverge with tags or OCI index/child manifests; map them accurately.

**Q27. Is checking only the registry prefix in admission enough?**  
No. Approved repos can hold many digests plus drifted/excepted images; enforce trusted signatures/provenance, approval subjects, and runtime baselines per policy.

**Q28. Should TLS verification be disabled if a registry certificate fails?**  
No. Fix the trust chain/CA, endpoint, and TLS config properly; disabling verification invites MITM or impersonation.

**Q29. Do private registries need pull access controls?**  
Yes. Pulls can expose code, dependency metadata, intermediate layers, or internal data; govern read access per data policy.

**Q30. What if an approved image develops an actively exploited CVE?**  
Re-evaluate running digests by affected package/exploitability, revoke deploy approvals if needed, limit exposure, rebuild a patch, and roll out the new digest while tracking audited/time-bound exceptions.

**Q31. Staging differs from prod in networks and tokens; is testing the same image sufficient?**  
Not entirely. Same artifacts prevent code/dependency drift, while config/RBAC/network/Secret differences must be tested and reviewed separately.

**Q32. Should a scanner get production publish rights to attach SBOMs?**  
Usually unnecessary. Scanners should pull and write reports/attestations within approved scopes without permission to alter final image manifests.

**Q33. Why record source-target digest mappings during promotion?**  
Target manifests may be rewritten; evidence and admission must tie the actual destination artifact back to the source candidate and sign/approve the exact target subject.

**Q34. When is a dev image temporarily allowed in production?**  
Never by default. Only under formal break-glass workflows assessing the artifact, signer, secrets, runtime privileges, business impact, approval, and strict expiry; creating a trusted candidate/release artifact is strongly preferred.

**Q35. Why never use a registry admin token to fix `ImagePullBackOff`?**  
It escalates read exposure into push/delete/IAM risk, turning a pull bug into registry takeover exposure. Diagnose root cause and issue repo-scoped pull-only identities.

**Q36. What is the ultimate goal of image separation?**  
Ensure untrusted sources cannot cross CI/release boundaries, production artifacts remain traceable and verifiable, and each environment holds only appropriate permissions—while preserving build/release/rollback availability.

## 27. Production Readiness Checklist: Image Separation and Registry Protection

### 27.1. Repositories, Identities, and Permissions

- [ ] **Trust zones:** Clear logical/physical separation exists across dev, PR, candidate, approved, and build cache.
- [ ] **Repository ownership:** Every repo has an owner, business purpose, and data classification.
- [ ] **Effective IAM:** Verified who actually can pull/push/delete/tag/promote/manage policies, not merely role names.
- [ ] **PR isolation:** Fork/PR jobs have zero write access to candidate/prod or signing credentials.
- [ ] **Trusted builders:** Only reviewed sources and protected workflows produce release candidates.
- [ ] **Promotion identity:** Separate from build/PR identities, acting solely under signed policy/approval with auditing.
- [ ] **Production pulls:** Kubelet/node identities or `imagePullSecrets` hold pull-only rights on approved repos.
- [ ] **Credentials:** Short-lived/OIDC scoped tokens preferred; static robot tokens have rotation/expiry/revocation.
- [ ] **Registry administration:** Dedicated break-glass accounts, MFA/SSO where supported, audits, and change approvals.
- [ ] **Policy changes:** Strict controls govern who can disable tag immutability, purge logs, or alter retention.
- [ ] **TLS/private endpoints:** Registries, mirrors, and proxies enforce valid trust chains without skipping verification.

### 27.2. Artifact Identity and Build/Promote Workflows

- [ ] **Base images:** Digest-pinned, publisher/provenance-verified, and scanned per policy.
- [ ] **Dependencies:** Properly locked/snapshotted/hashed to reduce build drift.
- [ ] **Builders:** Untrusted PRs and protected releases isolated without unnecessary Docker/CRI socket exposure.
- [ ] **Build once:** Candidates built once per release with explicit final digests recorded.
- [ ] **Tag policy:** Release tags immutable or protected; never deploy solely by mutable `latest`/`stable`.
- [ ] **Multi-platform:** Index + child manifests inventoried and target architectures scanned/tested.
- [ ] **Test binding:** Integration/UAT/staging results bound to exact candidate digests, not just commits.
- [ ] **Promotion gates:** Scan/SBOM/secret/license checks, provenance, tests, and approvals satisfy policy.
- [ ] **Source-target mapping:** If cross-registry copy alters manifest digests, mappings and new subject verification exist.
- [ ] **Evidence copying:** Signatures, SBOMs/referrers/attestations verified present at the target matching its digest.
- [ ] **Approved repo:** Only release principals can publish; producer and consumer rights separated.
- [ ] **Release records:** Commit, CI run, platforms, source/target digests, signer, approver, and timestamps captured.
- [ ] **Rollbacks:** Prior approved pullable digests identified and risk-reviewed prior to use.

### 27.3. Config/Runtime Separation and Kubernetes

- [ ] **Same artifact:** Staging and production run exact candidate/approved runtime digests within target scope.
- [ ] **Runtime config:** Database endpoints, feature flags, domains, storage, and telemetry managed outside images.
- [ ] **Secrets:** Absent from image layers, `ARG`/`ENV`/logs, and scoped per environment.
- [ ] **ServiceAccount/RBAC:** Least-privilege workload identities separated from registry pull/push identities.
- [ ] **Image references:** Deployments/Pod templates pin approved digests or use equivalent pinning/verification.
- [ ] **Admission:** Enforces trusted registries, issuers/signers/subjects, policy exceptions, and runtime baselines.
- [ ] **Image pulls:** Credentials/CAs/replication verified functional during scale-out/rollouts.
- [ ] **Security context:** Non-root, dropped capabilities, seccomp/LSM, read-only rootfs, and volume permissions configured.
- [ ] **Network:** NetworkPolicy/Ingress/egress and cloud IAM reviewed against actual prod state.
- [ ] **Runtime evidence:** All relevant Pods/Jobs report expected `imageID`s/digests with no lingering unapproved images.
- [ ] **Drift:** GitOps desired state, admission results, and runtime inventories continuously reconciled.
- [ ] **Canary/rollback:** Health, performance, logs, business behavior, and decision records tested.

### 27.4. Registry Operations, Security, and Recovery

- [ ] **Auditing:** Push/pull/tag/delete/IAM/policy change logs have controlled retention and access.
- [ ] **Immutability:** Production release tags/objects protected per registry capabilities.
- [ ] **Retention:** Active/rollback/forensic digests and signatures/SBOMs/referrers retained sufficiently long.
- [ ] **Cleanup:** Dry-runs, digest consumer inventories, and approvals required prior to deletion.
- [ ] **Quotas:** PR/dev/caches cannot exhaust storage needed by production.
- [ ] **Replication:** Targets hold complete indexes/children/layers and evidence, not tags alone.
- [ ] **Availability:** Trusted mirrors, backups/DR, and procedures exist for verification/registry outages.
- [ ] **CVE re-scanning:** Deployed digests re-scanned against fresh advisories.
- [ ] **Alerts:** Unexpected prod repo writes, unsigned images, tag drift, and permission edits trigger alerts.
- [ ] **Incident response:** Token revocation, evidence preservation, running digest mapping, and trusted recovery ready.
- [ ] **Exceptions:** Owners, digest/environment scopes, expirations, and compensating controls enforced.
- [ ] **Review cadence:** Periodic reviews of IAM, signer identities, builder configs, and runtime drift.

### 27.5. Pre-Promotion Approval Form Template

| Item | Verification Question | PASS / FAIL / UNKNOWN |
| --- | --- | --- |
| Source authority | Commit on protected source? Valid review/approval? | ... |
| Builder identity | Workflow/builder in trusted pool and source materials match? | ... |
| Candidate | Explicit image/index digest, not a mutable tag? | ... |
| Platforms | Child manifests, SBOMs/scans/tests cover all target architectures? | ... |
| Vulnerabilities | Findings/CVEs/VEX/exceptions triaged per policy with timestamps? | ... |
| Secrets | Images/intermediate layers free of sensitive credentials per checks? | ... |
| Signature | Subject + trusted signer/issuer/provenance verified? | ... |
| Testing | Staging/CI ran **the exact candidate digest** with recorded evidence? | ... |
| Promotion IAM | Only release controller can write target, auditing active? | ... |
| Target representation | Source-target digest mapping and manifest integrity verified? | ... |
| Referrers | Signatures, SBOMs, attestations available at destination registry? | ... |
| Cluster admission | Policy verifies target subject/digest and runtime constraints? | ... |
| Pull availability | Prod nodes have pull-only credentials and verified TLS/registry/mirrors? | ... |
| Rollback | Prior approved artifact and plan validated? | ... |
| Approval | Owner, approver, change ID, timestamp, and residual risk clear? | ... |

**Never treat `UNKNOWN` as `PASS`**, especially for signer identity, digest mappings, or production environments. When real exceptions exist, record owners and expirations; an unaudited "approve anyway" button breaks the trust boundary.

### 27.6. Complete Release Record Template

~~~text
RELEASE ID:
Application / owner:
Environment: staging / production
Source repository + protected commit:
Trusted builder identity / CI run:
Base image digests + dependency locks:
Candidate reference + index digest:
Target platform child manifest digests:
SBOM IDs / subjects:
Vulnerability scan IDs / DB dates:
Secret/license/QA gates:
Signature/provenance issuer + policy:
Staging test result + running imageID:

Promotion:
  Source repo/digest:
  Target registry/repo/digest:
  Manifest/index equivalence evidence:
  Signature/attestation/referrer verification:
  Promotion actor, approval ID, time:

Production:
  Deployment manifests/revision:
  Admission policy result:
  Pull identity scope / registry availability:
  Actual runtime Pod/Job imageIDs:
  Health/performance/observability result:
  Previous approved rollback digest:

Risk:
  Remaining findings/exceptions:
  Owner/expiry/re-review conditions:
  Incident and credential rotation contacts:
~~~

Records should hold only **references and necessary metadata**; never put registry passwords, private signing keys, cloud tokens, or Secret values into artifacts.

## 28. Conclusion: Separate Environments by Permissions, Hold Releases by Identity

**Separating development, testing, and production images** is not creating three different-looking tags in one repository. It means establishing **verifiable trust boundaries**: developers and PRs build/publish strictly within their scope; trusted CI creates release candidates; scanners/testers evaluate exact digests; release controllers promote gate-passed artifacts; and production clusters pull and run only approved artifacts.

The most reliable flow is **protected source → trusted build → candidate digest → SBOM/CVE/secret scan + provenance/signature → test/staging on the same artifact → approval/promotion → production deploy by approved digest → monitoring actual runtime `imageID`s**. When copying across registries alters manifests, verify the destination and re-bind evidence to the exact target subject. Meanwhile, keep environment configs/Secrets/RBAC/NetworkPolicies external at runtime rather than baking production credentials into images.

In DevSecOps container security, these boundaries reduce the risk of unreviewed dev images slipping into releases, improve CVE triage and rollback readiness, and support forensic investigations across source, registries, and Kubernetes. **True protection comes from IAM, immutable identities, trusted evidence, runtime checks, and operational discipline—never from the words `dev`, `test`, or `prod` in a tag.**
