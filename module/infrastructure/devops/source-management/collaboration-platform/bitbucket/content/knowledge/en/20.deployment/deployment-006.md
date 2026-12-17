# Deploying Tested Artifacts and Tracing Them Back to Source Commits

In a software release pipeline, teams build source code, run tests, and promote builds through Test, Staging, and Production. A common mistake is **rebuilding the code in every environment** while assuming "same `main` branch" means "same software". Between two builds, the branch may receive new commits, downloaded dependencies may change, image tags may be overwritten, or build settings may differ. As a result, the version that passed tests might **not be the exact bytes actually deployed**.

The solution is to **build once, test that exact artifact, and promote the same immutable artifact across environments** (*build once, test, promote the same artifact*). Every deployment must answer four questions: **Which source code produced the artifact? Which artifact passed verification? Who authorized the deployment? Which exact version is the environment currently running?**

This lesson belongs to the **Deployment** chapter of the **COLLABORATION_BITBUCKET** module. It brings together Bitbucket workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Pipelines, webhooks, runners, and security controls to manage code changes, build releases, and ship as a team.

> **Core principle (December 2026):** Atlassian recommends **artifact-based deployments** instead of building separately per branch or environment. In Bitbucket Cloud, a build step can output **shared artifacts** to downstream deployment steps; each step sets `deployment: test`, `deployment: staging`, or `deployment: production` to appear on the **Deployments** board. Internal Pipelines artifacts are retained for only **14 days** and capped at **1 GB**; long-term releases or late rollbacks require a **dedicated artifact/container registry**, identified by digest/checksum with proper retention policies. A dashboard showing "Deployment successful" proves the pipeline step succeeded, **not that the service is running the right artifact**, so runtime state verification is still required.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **Git commit**, **artifact**, **container image**, **artifact digest**, **pipeline build**, **release**, and **deployment**.
2. Explain why **build once, test once, promote the same bytes** is safer than rebuilding in each environment.
3. Design the chain **PR/code review → merge checks → build/test → artifact packaging → Test → Staging → Production**.
4. Use `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER`, and checksums to generate a **release manifest** tracing an artifact back to its source commit.
5. Use **shared artifacts**, `deployment`, and `trigger: manual` in `bitbucket-pipelines.yml` in the proper environment order.
6. Verify **artifact hash, source SHA, repository, and test status** before invoking a real deployment system.
7. Distinguish **short-lived Pipelines artifacts** from long-term storage and deploy images by **digest**, not just tag.
8. Configure **deployment variables, permissions, OIDC**, restrict runner privileges, and evaluate release preconditions.
9. Look up Deployment history, linked Jira work items, commit diffs, and deployment status on PRs when configured.
10. Plan post-deploy verification, drift detection, rollback/redeploy, and handling concurrency errors, expired artifacts, or inaccurate release metadata.

## 2. From Source Commit to Running Version

### 2.1. Six Distinct Objects

| Object | Example | Meaning | Mutable? |
| --- | --- | --- | --- |
| **Git branch** | `main` | Reference pointing to current HEAD | **Yes**; receives new commits |
| **Git commit** | SHA `a19f...` | Snapshot of source code and Git history | Commit content is fixed by hash; refs can move |
| **Pipeline run** | `BITBUCKET_BUILD_NUMBER=841` | One execution of CI/CD jobs on a source revision | Status progresses; build number is not a commit |
| **Artifact** | `checkout-api-841.tgz`, `app.jar` | Bytes produced by the build for deployment | Can be overwritten if stored non-immutably |
| **Artifact digest** | `SHA256:9ab...` | Fingerprint of the **exact artifact bytes** | Changes whenever bytes change |
| **Deployment** | Test/Stage/Prod with same artifact digest | Act of delivering a version into an environment | Runtime state can change after deploy |

**A Git SHA is not an artifact SHA-256.** One commit can produce two different artifacts if toolchain, dependencies, timestamps, compiler flags, or build environment differ. Therefore store **both the source commit SHA and the artifact digest**, tied to a build/release identity.

### 2.2. Example Release Record

~~~text
Workspace            : commerce
Repository           : checkout-api
Pull request         : #247
Jira work item       : PAY-247
Source branch        : feature/PAY-247-discount
Merged commit on main: a19f8b... (full 40-char SHA in real records)
Pipeline build number: 841
Build/test result    : PASSED
Security gate        : PASSED
Artifact             : checkout-api-841.tgz
Artifact SHA256      : 9ab31c... (64 hex chars in real records)
Release ID           : checkout-api/a19f8b.../841
Staging              : deployment #111, healthy
Production           : deployment #114, healthy
Change approval      : CHG-2026-041
~~~

All values are **illustrative**, not a real system. Do not treat a filename like `checkout-api-841.tgz` or a release ID as sufficient proof: verify bytes by digest and control storage access.

### 2.3. Traceability Diagram

~~~mermaid
flowchart TD
    PR["PR PAY-247: review, tasks, merge checks"] --> M["Merge to main: source commit SHA"]
    M --> CI["Pipelines build #841"]
    CI --> UT["Unit/integration tests and security scan"]
    UT --> A["Artifact release.tgz + SHA256 + manifest"]
    A --> T["Deploy Test: verify exact digest"]
    T --> S["Manual promote Staging: same digest"]
    S --> P["Manual promote Production: same digest"]
    P --> H["Health check + runtime version"]
    CI --> L["Deployments dashboard / Jira Development"]
    T --> L
    S --> L
    P --> L
    H --> R["Release audit/rollback record"]
~~~

**Condition for the "same digest" arrows to hold true:** all deployment steps must pull the **exact artifact from the tested build** or an immutable store by digest. Never silently run a new `npm run build` or `docker build` inside Staging or Production steps.

## 3. Distinguishing "Tested Code" from "Tested Artifact"

### 3.1. Three Levels of Verification

1. **Source checks:** lint, unit tests, SAST on the source commit; catches code defects.
2. **Artifact checks:** hashes, image scans/SBOM, signatures/attestation, execution tests against the **exact built file/image**; verifies the packaged release.
3. **Deployment checks:** deploy permissions, environment policies, runtime health checks, database migrations, access permissions, running version; verifies safe delivery into the environment.

For example, `npm test` passing **before** `npm run build` is a good signal, yet if the bundler misconfigures files inside `dist/`, source-level tests might miss it. For critical artifacts, run **integration/smoke tests against the packaged output** or against the exact pushed container image.

### 3.2. Questions Reviewers Must Answer

| Evidence | Question Answered | What It Does NOT Prove |
| --- | --- | --- |
| Git SHA | Which source commit was selected? | What the exact artifact bytes are |
| Pipeline test result | Which specific job passed on which revision? | Whether the deployed artifact is still intact |
| `sha256sum -c` | Does the received file match the supplied checksum? | Whether the checksum came from a trusted source |
| Registry digest | Which image manifest/binary was used? | Whether runtime actually pulled/is running that digest |
| Deployment step Successful | Pipeline deploy command exited successfully | Whether the external service is healthy |
| Health endpoint + runtime revision | Serving instance responds and reports revision | That every business path works |
| Deployments history | Who/when/which commit, diff, and environment? | That all machines match with no out-of-band drift |

**Checksums verify integrity, not origin authentication.** If an attacker can alter both `release.tgz` and `release.tgz.sha256` in the same directory, `sha256sum -c` will still pass. For high assurance, store digests in a **protected release record**, use immutable artifact storage, and **sign/attest** artifacts with a trusted CI identity.

## 4. Why Not Rebuild per Environment?

Suppose a team deploys as follows:

~~~text
Monday 09:00: from main run npm install → build v1 for Test
Monday 14:00: from main run npm install → build v1 for Staging
Tuesday 10:00: from main run npm install → build v1 for Production
~~~

During those intervals:

- `main` can receive new commits.
- Transitive dependencies can change if versions are unpinned.
- An image tag like `latest` can move to a newer update.
- Node/JDK/OS runtime and build flags may differ.
- Newly built artifacts may embed different timestamps or generated code.

Even if all three builds use the same Git SHA, **artifact digests can differ**. Earlier environment tests cease to be complete proof for the bytes running in production.

### Recommended Approach

~~~text
Commit A
  -> CI builds artifact X
  -> Tests + quality gates pass on X
  -> Test runs X
  -> Staging runs X
  -> Production runs X
~~~

Atlassian calls this **artifact-based deployment/promotion**: build once and use **manual steps** to advance the exact same artifact across environments. Each environment still keeps **its own configuration and secrets**; promoting the same artifact never means sharing passwords, endpoints, or databases.

| Aspect | Rebuild per Environment | Promote Same Artifact |
| --- | --- | --- |
| Source drift | Could pick up newer commits | Commit locked at build time |
| Dependency drift | Can happen | No artifact rebuild |
| Byte verification | Must reconcile multiple builds | Same hash/digest when controlled |
| Promotion speed | Requires full rebuild | Download/verify/deploy only |
| Traceability | Multiple build IDs hard to correlate | Single release ID across Test/Stage/Prod |
| Rollback | Easily forced to rebuild old code | Can redeploy immutable stored copy |
| Risk | Environment differences hard to spot | Depends on archive, checks, and deploy permissions |

## 5. Types of Artifacts to Use

### 5.1. Build Files

Examples: `dist/`, `app.jar`, `site.zip`, `release.tgz`, Helm packages, Go/Rust binaries. Suitable when the deployment system consumes files or extracts them via safe scripts.

### 5.2. Container Images

For example, an OCI/Docker image in a container registry. **Deployment identifiers should use `repository@sha256:<digest>`**, not just `:latest` or `:v1.4`. Tags are convenient for locating releases, but if the registry permits overwriting tags, tags are **mutable references**.

### 5.3. Package Registries and Release Bundles

Artifacts may be npm/Maven/PyPI packages, Helm charts, or multi-component bundles. With package registries, retain package versions, checksums/digests, provenance, and appropriate immutability/retention policies.

### 5.4. Do Not Confuse with Pipelines Caches

| Component | Purpose | Suitable as a release artifact? |
| --- | --- | --- |
| **Pipelines artifacts (shared)** | Pass files from build step to later steps | **Yes within the same pipeline**, short-term |
| **Pipelines artifacts (scoped)** | Logs/reports belonging to a single step | **No**, not promoted across steps |
| **Pipelines caches** | Reuse downloaded dependencies to speed builds | **No**: not release evidence |
| **Artifact repository** | Store versioned, immutable packages with retention | **Yes**, suitable for days/months |
| **Container registry** | Store images and digests | **Yes**, suitable for container deployments |
| **Git repository** | Store source code and pipeline definitions | Should not hold large build files or secrets |
| **Deployment manifest** | Record metadata and digests | Identification evidence, does not hold app bytes |

## 6. Limits of Pipelines Artifacts

Per Atlassian's **Pipeline artifacts** documentation:

- Artifacts are collected from files **under `BITBUCKET_CLONE_DIR`** at the end of a step.
- `artifacts` paths are **relative to the clone directory** and support globs.
- **Shared artifacts** pass to subsequent steps; each step downloads prior artifacts by default unless disabled.
- **Scoped artifacts** are primarily for logs/reports and are not passed to other steps.
- Artifact size limit is **1 GB** per current documentation.
- Artifacts are **deleted after 14 days**; once expired, manual steps depending on old artifacts may no longer run.
- Files downloaded from artifacts get default permissions **644**; if a downloaded script must execute, check and grant permissions intentionally.

**Two major consequences:**

1. If Production approval takes **more than 14 days**, do not rely on short-lived Pipelines artifacts as your sole release store. Push packages/digests to an artifact repository or object storage with versioning/immutability and proper access controls.
2. If artifact upload fails or a path misses the glob, the later deployment step will lack the file. **Always check file presence and hash before deploying** rather than assuming a green prior step suffices.

### 6.1. Short Shared Artifact Declaration

~~~yaml
artifacts:
  - release.tgz
  - release.tgz.sha256
  - release.manifest
~~~

This list sits under the **build step**. Downstream deployment steps download these files via default artifact sharing. Under newer schema syntax, `artifacts: upload:` can explicitly specify names and **shared** type.

### 6.2. Disabling Artifact Downloads at the Wrong Time

~~~yaml
artifacts:
  download: false
~~~

Setting this on a **deployment step** stops it from downloading earlier artifacts—a common cause of `release.tgz: No such file or directory`. Only use `download: false` when a step **needs no artifacts** or fetches the exact version from a separate release store.

### 6.3. Do Not Randomly Mix Artifacts Across Parallel Steps

Atlassian notes that artifacts created by one parallel step **may not be available to other steps in the same parallel group**. If a step must **sign or package final outputs**, place it **after** the required parallel test steps finish and read from a clear single source.

## 7. Preparing Bitbucket Cloud Deployments Environments

### 7.1. Pre-Deployment Prerequisites

- Bitbucket Cloud repository has **Pipelines enabled**.
- `bitbucket-pipelines.yml` exists at repository root and is code-reviewed.
- `main`/release branch is protected under Git workflow rules.
- Real build/test/package scripts exist and produce a valid artifact.
- **Test, Staging, Production** environments and dedicated endpoints exist.
- An administrator has configured **Deployments**, environment variables, and permissions.
- Target deployment and rollback permissions are granted separately from PR merge rights.

### 7.2. Creating or Managing Environments

1. Open **workspace → repository → More actions (…) → Settings**.
2. Under **Pipelines**, select **Deployments**.
3. Check/create environments of type **Test**, **Staging**, **Production**, named per organization standards.
4. For each environment, configure **deployment variables**: e.g., `DEPLOY_API_URL`, `SERVICE_NAME`, `DEPLOY_TOKEN` if needed by the target.
5. Mark secret variables as **Secured**; set deployer permissions and branch restrictions per plan.
6. Update `bitbucket-pipelines.yml` with `deployment: <environment name>` matching the **exact name in settings**.
7. Run a sandbox pipeline first and confirm the **Deployments dashboard** records the right environment, commit, and outcome.

**Deployment variables** apply to steps with matching `deployment`. The same variable `DEPLOY_API_URL` can hold different URLs in Test/Staging/Production; this supplies **runtime configuration** without altering artifact bytes.

### 7.3. Environment Ordering Rules

When a pipeline contains multiple deployment steps or stages, Bitbucket Cloud requires **environment types** to follow the order:

1. **Test** first.
2. **Staging** next.
3. **Production** last.

All three are not mandatory, yet whichever appear must respect **type order**; multiple environments of the same type can be ordered as needed.

Valid example:

~~~text
Build/test → Deploy test → Deploy staging (manual) → Deploy production (manual)
~~~

Example that may be rejected by validation:

~~~text
Build/test → Deploy production → Deploy test
~~~

### 7.4. Why Must `deployment` Be Attached?

If a step runs `./deploy.sh` without declaring `deployment`, it can still invoke an external deploy API, **yet Bitbucket will not recognize/display it properly as a deployment step** on the Deployments board, and it will lack proper deployment variables and permissions.

That is why some teams say "CI deployed successfully" yet cannot answer **which environment holds which commit** in Bitbucket.

## 8. Building a Tested Artifact and Release Manifest

Suppose a Node.js project has:

~~~text
package.json             : npm lint/test/build scripts
package-lock.json        : committed lockfile
dist/                    : output folder after npm run build
bitbucket-pipelines.yml  : pipeline definition
~~~

### 8.1. Build Must Fail When Tests Fail

~~~bash
set -eu
npm ci
npm run lint
npm test
npm run build
~~~

**Never use `npm test || true`**, and never run upload/deploy commands after tests fail. `npm ci` uses the lockfile to curb dependency drift, though reproducibility still depends on image/toolchain, registry, and build scripts; pin image versions/digests and review dependencies.

### 8.2. Packaging Output

~~~bash
test -d dist
test -n "$(find dist -type f -print -quit)"
tar -czf release.tgz -C dist .
sha256sum release.tgz > release.tgz.sha256
sha256sum -c release.tgz.sha256
~~~

`tar` bundles files inside `dist/` into `release.tgz`; `sha256sum` computes the fingerprint of the **exact built file**. Do not embed the current branch name into the filename as a substitute for a digest.

**Limitation:** this example packages **the contents of `dist/`**. A Node.js application that needs `node_modules` or config files at runtime might not run with `dist/` alone. **The release bundle must include everything the target runtime needs**, or use an image packaging runtime dependencies. That is an application architecture choice, not implied by Pipelines.

### 8.3. Writing a Release Manifest Tied to Bitbucket Source

~~~bash
printf 'workspace=%s\nrepository=%s\nsource_commit=%s\npipeline_build=%s\nartifact=%s\n' \
  "$BITBUCKET_WORKSPACE" \
  "$BITBUCKET_REPO_SLUG" \
  "$BITBUCKET_COMMIT" \
  "$BITBUCKET_BUILD_NUMBER" \
  "release.tgz" > release.manifest

cat release.manifest
~~~

`BITBUCKET_COMMIT` is the Git commit hash that triggered the build; `BITBUCKET_BUILD_NUMBER` is the monotonically increasing build ID supplied by Pipelines. **Never use `date` or a branch name as the sole unique artifact identifier**, because two releases can share the same day or branch.

**Never write secrets into the manifest.** Release records may include PR IDs, Jira issue keys, commit URLs, package versions, scan outcomes, and approvers—include only data permitted by policy.

### 8.4. Verifying the Manifest Before Every Deployment

~~~bash
set -eu
test -s release.tgz
test -s release.tgz.sha256
test -s release.manifest
sha256sum -c release.tgz.sha256
grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
grep -Fx "workspace=$BITBUCKET_WORKSPACE" release.manifest
grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
~~~

If even one byte of `release.tgz` changes while the original checksum remains, `sha256sum -c` will **fail** and halt the step. If `source_commit` does not match `BITBUCKET_COMMIT` of the **pipeline being promoted**, that is a **traceability failure**—never rewrite the manifest to match the current state and continue.

### 8.5. A Manifest Must Not "Self-Attest"

Keeping `release.tgz` and `release.tgz.sha256` in the same folder **catches accidental corruption**, yet anyone able to modify both can forge a matching pair. For stronger assurance:

- Generate the manifest from an authenticated CI identity.
- Store the **approved digest** in a restricted-write release registry/audit database.
- Use **immutable versions/tags**, artifact signing, or supply-chain attestation per policy.
- Before deploying, verify the digest against an **independent approval source** instead of trusting only downloaded files.

## 9. `bitbucket-pipelines.yml` Example: Build Once, Promote Across Three Environments

A complete example of **building and verifying an artifact**, using **DRY RUN** in Deployments steps so learners can inspect/test **without deploying to production**. It assumes a real project provides npm scripts `lint`, `test`, `build`, and produces `dist/`.

~~~yaml
image: node:22-bookworm

pipelines:
  branches:
    main:
      - step:
          name: Build, test and package one release
          script:
            - |
              set -eu
              npm ci
              npm run lint
              npm test
              npm run build
              test -d dist
              test -n "$(find dist -type f -print -quit)"
              tar -czf release.tgz -C dist .
              sha256sum release.tgz > release.tgz.sha256
              printf 'workspace=%s\nrepository=%s\nsource_commit=%s\npipeline_build=%s\nartifact=%s\n' \
                "$BITBUCKET_WORKSPACE" \
                "$BITBUCKET_REPO_SLUG" \
                "$BITBUCKET_COMMIT" \
                "$BITBUCKET_BUILD_NUMBER" \
                "release.tgz" > release.manifest
              sha256sum -c release.tgz.sha256
          artifacts:
            - release.tgz
            - release.tgz.sha256
            - release.manifest

      - step:
          name: Deploy TEST - dry run
          deployment: test
          script:
            - |
              set -eu
              sha256sum -c release.tgz.sha256
              grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
              grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
              echo "DRY RUN: deploy identical verified artifact to TEST"

      - step:
          name: Promote to STAGING - dry run
          deployment: staging
          trigger: manual
          script:
            - |
              set -eu
              sha256sum -c release.tgz.sha256
              grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
              grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
              echo "DRY RUN: promote identical verified artifact to STAGING"

      - step:
          name: Promote to PRODUCTION - dry run
          deployment: production
          trigger: manual
          script:
            - |
              set -eu
              sha256sum -c release.tgz.sha256
              grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
              grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
              echo "DRY RUN: promote identical verified artifact to PRODUCTION"
~~~

### 9.1. Four Key Takeaways from the YAML

1. **`branches.main`:** only the branch pipeline for `main` runs this chain. PRs require review/merge checks **before merging**—listing `main` in YAML does not automatically approve PRs.
2. **Build step:** creates **a single `release.tgz`**, writes manifest and checksum, and declares them as shared artifacts.
3. **Test, Staging, Production steps:** no `npm ci` or `npm run build`—they reuse the artifact downloaded from the build step and re-verify SHA.
4. **`trigger: manual`:** staging/production require an authorized operator to trigger from the UI; a manual step must wait for preceding steps to succeed. You cannot skip an earlier manual step in the same chain.

### 9.2. This Is a DRY RUN, Not a Real Deploy Workflow

Lines like `echo "DRY RUN..."` **send no files to servers, registries, or Kubernetes**. Thus the Deployments board can show **Successful** even though no software changed in that environment.

**Before turning this into a production pipeline**, replace the dry-run lines with a real deployment adapter and add checks:

- Exact environment/endpoint, exact artifact digest and source commit.
- Least-privilege deployment credentials.
- Release approval and audit trail.
- Idempotent upload/apply operations with controlled retries.
- Post-deployment health checks verifying the exact runtime version.
- Rollback if health/acceptance criteria fail.

**Do not blindly swap `echo` for `kubectl apply` or `aws deploy`** without knowing the application, cluster, artifact format, and IAM policy.

### 9.3. Image Limitation in the Example

`node:22-bookworm` is used in deploy steps because the top-level `image` applies globally. In practice, deploy steps can pick a lighter image containing only `curl`, `aws`, `kubectl`, or specialized tooling, **as long as checksum tools remain available** and releases are not rebuilt.

To use a tool-specific image for deployment, specify `image` on that step:

~~~yaml
- step:
    name: Verify and deploy
    image: alpine:3.21
    deployment: staging
    trigger: manual
    script:
      - apk add --no-cache coreutils
      - sha256sum -c release.tgz.sha256
      - echo "Replace with approved deployment adapter"
~~~

This standalone snippet **only illustrates syntax**, does not fit every pipeline verbatim, and performs no real deployment. Verify image/package compatibility for your version.

## 10. Moving from Dry Run to Real Deployment via a Controlled Adapter

### 10.1. Requirements for a Deployment Adapter

A script such as `ci/deploy-verified.sh` (authored and code-reviewed by the project) should accept:

~~~text
--environment   test | staging | production
--artifact      path to verified release.tgz
--sha256        64-character hex checksum
--source-commit approved Git SHA
--release-id    repo + build number + checksum
--dry-run       do not mutate system, simulate only
~~~

The adapter must **never** accept an arbitrary `"latest"` string and rebuild. It must validate allowed environments, push the **exact bytes** to the target, record idempotency/release IDs, verify status, and return a **non-zero exit code on failure**.

### 10.2. Example Adapter Invocation (Not Self-Contained)

~~~bash
set -eu
sha256sum -c release.tgz.sha256
grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest

ARTIFACT_SHA256=$(cut -d ' ' -f 1 release.tgz.sha256)
test -n "$ARTIFACT_SHA256"

# This script is organization-implemented, not an Atlassian CLI.
./ci/deploy-verified.sh \
  --environment "$BITBUCKET_DEPLOYMENT_ENVIRONMENT" \
  --artifact release.tgz \
  --sha256 "$ARTIFACT_SHA256" \
  --source-commit "$BITBUCKET_COMMIT" \
  --release-id "$BITBUCKET_REPO_SLUG-$BITBUCKET_BUILD_NUMBER"
~~~

**Note:** `ci/deploy-verified.sh` **does not exist in this lesson**; this is an **interface contract for the team to implement**, not a turnkey script for any repository. Without an adapter, deployment steps must fail closed rather than falsely reporting "deployed".

### 10.3. Why Does the Target Also Need Verification?

An upload may succeed while the target extracts the wrong file, points a symlink to the wrong version, or a container orchestrator keeps running an older image—causing dashboard and reality to diverge.

Thus the deployment adapter should:

1. Write the artifact to an immutable/versioned path or registry with exact digest.
2. Verify the digest **after download/sync** at the execution target.
3. Switch the **active release pointer** only after the bundle is complete and policy allows.
4. Verify rollout/readiness—at minimum status and one business smoke test.
5. Read back the active runtime revision/digest and record it in the release record.
6. Return an error if any mandatory step fails.

## 11. Promoting Container Images by Digest

For containerized applications, the promoted artifact from build to deploy is usually an **OCI image** in a registry. Rather than pushing a tarball to each environment, CI builds/pushes the image once and environments **pull the exact same image digest**.

### 11.1. Building and Assigning Unique Tags

Example identification scheme:

~~~text
Source commit : a19f8b... (full SHA in variable)
Build number  : 841
Image tag     : registry.example.org/checkout-api:a19f8b-841
Registry digest:
  registry.example.org/checkout-api@sha256:5a4e... (64 hex chars)
~~~

Tag `a19f8b-841` reduces collision risk compared to `latest`, yet **can still be overwritten if the registry allows it**. Therefore:

- Enable **immutable tags** or overwrite-denial policies if supported by the registry.
- Capture the **registry digest** after push succeeds.
- Test/scan **the exact pushed image**, not only Dockerfile/source.
- Sign/attest the digest per policy and promote that same digest Test → Stage → Prod.
- In Kubernetes, consider referencing images by `@sha256:...` instead of pulling mutable tags.

### 11.2. Illustrative Docker CLI (Do Not Embed Production Credentials)

~~~bash
# Assumes runner supports Docker and registry/credentials are securely configured.
set -eu
IMAGE_REPO="registry.example.org/checkout-api"
IMAGE_TAG="$BITBUCKET_COMMIT-$BITBUCKET_BUILD_NUMBER"
IMAGE_REF="$IMAGE_REPO:$IMAGE_TAG"

docker build --pull -t "$IMAGE_REF" .

# Run security/runtime checks on the exact image per policy before release.
# Never skip checks just because docker build succeeded.

docker push "$IMAGE_REF"

# Post-push: query registry manifest digest with a trusted tool
# or verified registry output, and record in the form:
# registry.example.org/checkout-api@sha256:<full-digest>
~~~

**This is a technical skeleton**; do not invent digests from Docker push output without verifying your specific tooling/registry format. Collecting digests requires an explicit step tailored to your registry (ECR/GCR/ACR/Bitbucket Container Registry, etc.) and must be code-reviewed.

### 11.3. Do Not Rebuild Images at Production

~~~text
DON'T:
  Test:       docker build -t app:test .
  Staging:    docker build -t app:staging .
  Production: docker build -t app:production .

DO:
  CI build + scan + push -> image@sha256:XYZ
  Test       -> deploy image@sha256:XYZ
  Staging    -> deploy image@sha256:XYZ
  Production -> deploy image@sha256:XYZ
~~~

Even when Production uses separate configuration and secrets, **code/image digests stay identical**. To change API endpoints per environment, prefer runtime configuration or secret injection rather than rebuilding code just to bake environment variables.

### 11.4. Supply-Chain Evidence

A release can include an **SBOM**, SAST/dependency scan results, build identity attestations, digests, and signatures. Policy should verify:

- The build originated from a trusted CI identity, not an arbitrary untrusted PR runner.
- The build ran on a commit on the approved target branch.
- Image/artifact digest matches the approved record.
- Scanners/quality gates evaluated **that exact digest**.
- Vulnerability exceptions have approved records and expirations.

**A PASSED Code Insights report is not a deployment permission**, nor does it guarantee the runner/registry wasn't compromised. Independent controls must bind to release identity.

## 12. Tracing Artifacts Back to Commits, PRs, and Jira

### 12.1. When to Use `BITBUCKET_COMMIT`?

In Pipelines, `BITBUCKET_COMMIT` holds the commit that triggered the build. For a **post-merge `main` pipeline**, this is the right source for release revision identification. For a **pull request pipeline**, commit/build context reflects PR validation, and Atlassian may merge destination into the working branch during checks; **never treat any PR build SHA as the final commit merged onto main**.

Recommended release flow:

1. Developer creates a feature branch containing the Jira issue key.
2. Creates a PR, runs PR checks, and receives code review.
3. Merge checks pass; an authorized user merges into `main`.
4. The `branches.main` pipeline runs on the selected main commit.
5. Artifact is built and the manifest records **`BITBUCKET_COMMIT` of the release build**.
6. Deployment steps promote that pipeline's artifact.
7. Deployments dashboard and Jira Development display correlated trace links when integrated.

**Never treat a passing feature-branch build as if it were the main production artifact** without verifying post-merge commit/build parity and an explicit promotion policy guaranteeing equivalence.

### 12.2. Trace Fields to Retain

| Field | Source | Why It Matters |
| --- | --- | --- |
| `workspace` / `repository UUID` | Bitbucket | Avoids confusing identically named repos across workspaces |
| `source commit SHA` | `BITBUCKET_COMMIT` | Points to built source code |
| `pipeline UUID` / `BUILD_NUMBER` | Pipelines | Identifies build run and logs |
| `artifact name/version` | Release pipeline | Identifies packaged deliverable |
| `artifact sha256/digest` | Hash or registry | Proves exact bytes selected |
| `PR ID` and reviewers | Bitbucket | Traces why code was approved |
| `Jira keys` | Commit/PR + Jira integration | Traces requirements/defects |
| `environment` | Deployments | Test, Staging, Production |
| `deployment ID/status/time` | Deployments | Specific deployment event |
| `deployer/approval ID` | Permissions/change management | Operator accountability |
| `runtime observed digest` | App/orchestrator | Proves actual running version |

### 12.3. Using Jira Issue Keys in Git

~~~text
Branch   : feature/PAY-247-discount
Commit   : PAY-247 fix: validate coupon expiry
PR title : PAY-247: reject expired coupons
~~~

When the Bitbucket workspace is properly integrated with Jira, issue keys in commits/PRs can link to **Development/Deployment information** in Jira. **Including a key in a message does not automatically transition a Jira issue to Done or create a ticket** without separate Smart Commits/automation configuration.

### 12.4. Why Are Deployment Diffs Useful?

Bitbucket Deployments can list commits and the **file diff between a new deployment and the previous deployment** in an environment. This helps reviewers/QA/incident responders answer:

- Which new commits just landed in Production?
- Which Jira work items are potentially affected?
- What differs between current Production and the immediately preceding version?
- On rollback, what scope of changes gets reverted?

However, source commit diffs **do not prove** runtime files match the artifact digest; integrity checks and live runtime checks remain essential.

## 13. Monitoring via the Deployments Dashboard

### 13.1. UI Navigation

1. Open **Bitbucket Cloud → workspace → repository**.
2. Select **Deployments** from the repository sidebar.
3. Observe environment cards (**Test, Staging, Production**, or custom names).
4. Select an **environment** to view its deployment history.
5. Open a specific deployment to view **status, timestamp, pipeline, commits/diff, and trigger user** if manual.
6. Click the **pipeline number** to inspect step logs, artifact/checksum outputs, and build provenance.
7. With Jira integration, follow linked Jira issues.
8. Cross-check the release manifest against the target environment via real health/version endpoints.

### 13.2. Interpreting Statuses

| Status / Observation | What You Can Conclude | What Else Must Be Verified |
| --- | --- | --- |
| Pipeline `Successful` | Pipeline steps passed their exit criteria | Did the adapter really deploy, and is the service healthy? |
| Deployment `Successful` | Deployment step exited cleanly | Runtime revision/digest and business impact |
| Deployment `Failed` | Deploy step failed | Was the target partially altered? |
| Deployment `Paused` | Step waiting due to concurrency, permissions, or other gates | Never assume zero impact |
| Staging green, Production unrun | Artifact passed a staging pipeline step | Production may not yet have that artifact |
| Release Redeployed | Bitbucket re-ran the deployment step | Did runtime actually revert to the desired digest? |

If a team uses **custom deploy commands without declaring `deployment`**, the Deployments board will not reflect release events accurately. Declare `deployment` and use verified adapters so the dashboard is not merely decorative.

### 13.3. Deployment Status Directly on Pull Requests

Cloud documentation **Track deployment status on pull requests** describes the **Deployments** column in the PR list:

1. Open repository → **Pull requests**.
2. In the **Deployments** column, inspect the icons/statuses for each PR.
3. Click an icon to see environments and statuses.
4. Click an environment name to open the deployment summary.

This requires Pipelines enabled, environments created, and `deployment` declared in YAML. Bitbucket tracks **per commit and environment**; the status of a PR's latest commit is matched against deployments.

**Important limitation:** if an older version is redeployed via **Bitbucket's Redeploy button**, newer PRs cease showing as "deployed" in the rolled-back environment. However, **manually running an older pipeline without using Redeploy** may not clear newer PR statuses identically. Thus, after rollback, verify the **actual runtime revision** rather than relying solely on the PR column.

## 14. Deployment Permissions and Production Approvals

### 14.1. Merge Permission Is Not Deploy Permission

A developer allowed to merge PRs into `main` is not automatically authorized to:

- Deploy to production at any time.
- Read production tokens.
- Modify deployment environment configs.
- Bypass security/compliance checks.
- Run jobs on privileged runners with production network/credentials.

**Separating source-integration rights from release-execution rights** limits the risk of a PR triggering uncontrolled deployments.

### 14.2. Manual Steps

In Pipelines:

~~~yaml
- step:
    name: Promote to Production
    deployment: production
    trigger: manual
    script:
      - echo "DRY RUN; confirm promotion only after approvals"
~~~

`trigger: manual` requires an authorized user to initiate execution; it is **not** itself an independent artifact-security review. Even with a manual step, deployment permissions/environment policies still apply. Manual steps must wait for prior steps to finish and **cannot be arbitrarily skipped**.

### 14.3. Custom Deployment Permissions (Cloud Premium)

Atlassian states **custom deployment permissions** are available only on **Cloud Premium**:

1. Repository admin opens **Settings → Pipelines → Deployments**.
2. Selects an environment, e.g., **production**.
3. Under **Deployment permissions**, restricts which users/groups can deploy.
4. Adds exact users/groups allowed per release policy.
5. Verifies operators also hold required **write permission** for Pipelines in addition to being listed.
6. Tests sandbox deployments to prove unauthorized users **cannot deploy**.

Per documentation, custom permissions can **pause even automatic/scheduled pipelines** and require an authorized user to continue. **Do not assume "automatic pipelines on main" bypass deployment permissions.** On non-Premium plans, enforce gates through other permissions/approvals; never claim features unavailable in your plan.

### 14.4. Deployment Checks with Forge (Beta Dec 2026)

Atlassian offers **Deployment checks** in **beta**, using Forge apps to evaluate **pre-deployment** or **on-deployment** conditions. They can be enabled at workspace level and attached per environment in workspace/project/repository settings.

Example policy:

~~~text
Allow Production only when:
  artifact digest belongs to an approved release
  security scan on digest = PASSED
  Jira change ticket status is Approved
  staging health check = SUCCESS
  within valid change window
~~~

On Cloud **Premium**, checks can be marked **Required** to **block deployment** on failure; if not required, verify actual advisory behavior. Because the feature is in beta, do not assume universal workspace availability or treat it as replacing organizational approvals outright.

**Do not confuse deployment checks with PR merge checks:** merge checks verify whether a PR is ready to integrate code; deployment checks verify whether a release/artifact is eligible to enter the target environment.

## 15. Secrets, Deployment Variables, and OIDC

### 15.1. Environment-Specific Variables

Suppose the same artifact runs with:

~~~text
TEST:
  DEPLOY_API_URL = https://deploy-test.example.org
  DEPLOY_TOKEN   = <test credential>

STAGING:
  DEPLOY_API_URL = https://deploy-staging.example.org
  DEPLOY_TOKEN   = <staging credential>

PRODUCTION:
  DEPLOY_API_URL = https://deploy-prod.example.org
  DEPLOY_TOKEN   = <prod credential>
~~~

`<...>` values are placeholders only—**never enter real tokens into YAML or docs**. Mark `DEPLOY_TOKEN` as **Secured** inside the appropriate environment; do not expose prod secrets to test steps unnecessarily.

Atlassian documents runtime variable precedence:

~~~text
Pipeline > Deployment > Repository > Workspace
~~~

Hence a **higher-precedence pipeline variable** can override other configs if supplied; design pipelines so unauthorized users cannot override variables dictating production endpoints or roles.

### 15.2. OIDC Instead of Long-Lived Cloud Credentials

With AWS/GCP/Vault or services supporting **OpenID Connect**, configure Pipelines to obtain **short-lived credentials** bound to step identity instead of storing long-lived access keys.

~~~yaml
- step:
    name: Deploy using short-lived identity
    deployment: production
    oidc: true
    trigger: manual
    script:
      - echo "Configure cloud IAM trust; exchange OIDC for temporary credentials"
      - echo "Do not print BITBUCKET_STEP_OIDC_TOKEN"
~~~

**This shows only how to enable OIDC**, without performing exchange or deployment. Target system admins must restrict **issuer, audience, repository UUID, environment UUID, and branch/trust claims** per IAM capability; never trust a token merely because it came from the same workspace. On AWS, trust policies should lock **repo + deployment environment**, never opening production deploy roles to every repository in a workspace.

### 15.3. Self-Hosted Runners and Secrets

- Team runners may reach internal networks; isolate **CI test runners** from **production deploy runners** where risk dictates.
- Never supply production tokens to PR pipelines from forks or untrusted contributors.
- Never log secrets, OIDC tokens, or `env` output in deployment steps.
- Never mount Docker sockets or privileged kubeconfigs into general build containers.
- Regularly rotate/revoke credentials, enforce auditing and environment deployment permissions.
- Protect `bitbucket-pipelines.yml`, deploy scripts, and image references via code reviews and branch restrictions.

## 16. Pre-Deployment Verification: Release Readiness

### 16.1. Preconditions

Before Production deploy, verify:

1. **Exact release:** repository, source SHA, build ID, artifact digest match the approved release.
2. **Code review:** linked PRs merged into protected branches per policy; merge checks, CI, and tests were not bypassed.
3. **Security gate:** SAST/DAST/dependency scans and image scans/SBOM per risk tier; findings/waivers valid.
4. **Environments:** Test and Staging genuinely deployed the **same digest** and passed health/integration acceptance.
5. **DB migration:** backward-compatible or accompanied by a safe schema transition plan.
6. **Approvals:** change/release approval names an accountable owner, deployment window, and rollback plan.
7. **Permissions:** deployer user/agent authorized for the right environment with short-lived/least-privilege tokens.
8. **Resources:** target runtime has capacity, registry/file store is reachable, and no conflicting deployment is active.

**Never use "staging successful" from a different artifact or earlier commit** to approve the current release. Approval records should bind to **digest + source SHA**, not just branch name.

### 16.2. Release Readiness Manifest

~~~json
{
  "release_id": "checkout-api/841",
  "workspace": "commerce",
  "repository": "checkout-api",
  "source_commit": "1111111111111111111111111111111111111111",
  "pipeline_build_number": 841,
  "artifact_name": "release.tgz",
  "artifact_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "test_result": "PASSED",
  "staging_deployment": "DEPLOY-111",
  "staging_digest_verified": true,
  "change_request": "CHG-2026-041",
  "approved_for_production": false
}
~~~

This is an **illustrative schema of an internal release system**, not a standard Bitbucket REST API payload. Statuses like `PASSED` and `approved_for_production` must come from **trusted, audited sources**, never a JSON edited by a PR author.

### 16.3. Policy When a Precondition Is Missing

| Scenario | Safe Decision |
| --- | --- |
| Manifest lacks source commit | **BLOCK** and trace build source |
| Artifact digest differs from tested build | **BLOCK**, never rewrite checksum to pass |
| Staging ran a different artifact | **BLOCK**, re-run staging with the exact digest |
| Scanner timed out / missing report | **PENDING/FAIL-CLOSED**, do not treat as PASSED |
| Approval record lists only `main` | Require exact source SHA/digest binding |
| Production deployment in progress | Wait/check concurrency; never blindly overwrite |
| User clicking manual step lacks permission | Do not escalate privileges; handle via deployment permissions |
| Artifact store returns 404 | Do not silently rebuild from main as a "replacement" |

## 17. Post-Deployment Verification: Confirming What Is Actually Running

### 17.1. Why HTTP 200 Is Not Enough

A deployment adapter may return `200` right after the orchestration API accepts the command, yet:

- Pods/instances are still pulling the image.
- An older instance is still serving traffic.
- A load balancer health endpoint returns OK while part of the cluster runs the wrong version.
- Migrations are running slowly or incomplete.
- Feature flags or database state are incompatible.

**Deployment completed** is an operational milestone; post-deployment validation confirms runtime actually meets the target.

### 17.2. Runtime Version Endpoint

If the project exposes an internal metadata endpoint:

~~~json
{
  "service": "checkout-api",
  "source_commit": "1111111111111111111111111111111111111111",
  "build_number": 841,
  "artifact_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "ready": true
}
~~~

This is a **mocked response**, not a built-in Bitbucket endpoint. Applications can expose commit/build ID and digest on health/version metadata, though sensitive details should not be returned to public clients unnecessarily.

### 17.3. Verification Steps

1. Wait for the deployment controller to report rollout complete within a deadline.
2. Compare **runtime image digest/file hash** against the release record.
3. Check `/healthz` or readiness endpoints across the **target environment's** network, not runner localhost if environments differ.
4. Run a non-destructive smoke test: read test data, verify API contracts and access controls.
5. Watch error rate, latency, resource utilization, and database connections during the observation window.
6. Record environment/commit/digest, timestamp, and accountable owner.
7. On failure, execute rollout/rollback per runbook—**never record "Successful" merely because artifact upload succeeded**.

### 17.4. Checking Multiple Instances

If Production runs 10 pods, a single `GET /version` call through a load balancer **hits only one pod**. Inspect orchestrator rollout status or query **all orchestrated instances** to confirm image digests and ready replicas match expectations.

That is also why **drift detection** must inspect target state rather than deployment history alone.

## 18. Database Migrations, Feature Flags, and Safe Releases

An immutable artifact does not make every database/schema change reversible. For example, if a new artifact adds a required column or drops a column during migration, rolling back to the old image may break the application.

### 18.1. Prefer Expand/Contract

~~~text
Release N:
  Add nullable/new column, index; code supports both old and new schemas

Release N+1:
  Backfill data and gradually shift traffic/feature flags

Release N+2:
  Only after all instances upgrade, remove legacy compatibility paths
~~~

This pattern reduces the chance of artifact rollback becoming **unable to roll back data**. Migrations require staging proof, backups, and business-aware data handling plans.

### 18.2. Feature Flags Do Not Alter Artifacts

Code may be deployed to Production while a new feature stays off. Turning on the flag is a **separate feature-release action**, needing permissions and monitoring. Traceability should distinguish:

- **Code deployed**: artifact digest X is running.
- **Feature released**: flag enabled for a specific user cohort.

Never treat a successful deployment as proof a feature is active for every customer.

## 19. Concurrency: Two Pipelines Must Not Arbitrarily Overwrite One Environment

Bitbucket Deployments provides **deployment concurrency control**: while an environment has an active deployment, other pipelines trying to deploy to that same environment can be **paused**. After the earlier deployment finishes, an operator can **resume** the paused step or rerun the pipeline per guidance.

### 19.1. Contention Example

~~~text
09:00 Pipeline #841: deploy Production digest A (running)
09:01 Pipeline #842: deploy Production digest B (arrives later)
09:02 Bitbucket Deployments: #842 paused, avoids immediate overwrite
09:10 #841 completes; operator inspects #842 and decides whether to Resume
~~~

**Do not assume resuming #842 is always right**: while waiting, an incident, change freeze, or rollback may have occurred. Before resuming, **re-evaluate release readiness, artifact digest, and environment state**.

### 19.2. Concurrency Control Does Not Replace Idempotency

When a deploy command actually ran yet the client timed out, a retry can trigger duplicate execution. Adapters should track a **release ID or idempotency key** keyed by environment + digest + change request, checking runtime before re-applying.

Example:

~~~text
dedup key:
  repository UUID + environment UUID + artifact SHA256 + release approval ID
~~~

If the exact digest is already deployed and healthy, a duplicate request can be a **NO-OP**. If the prior deployment stopped mid-way, **RECONCILE**; never treat `409` or a timeout as a reason to force-deploy again blindly.

## 20. Rollback and Redeploying Stored Artifacts

### 20.1. Rollback Means Deploying a Specific Release, Not `git reset`

If Production fails after release B, rollback typically means **restoring runtime to stored known-good artifact A**. Never automatically run:

~~~bash
# Do NOT do this as an automated "deployment rollback":
git reset --hard HEAD~1
git push --force origin main
~~~

Force-pushing a protected branch destroys history/PR reviews and does not guarantee production updates its version. **Release rollback** operates on the deployment/artifact system, recording the restored version/digest; reverting a Git commit if needed is a **separate code-change flow through PRs and checks**.

### 20.2. Bitbucket Redeploy

Per **Set up and monitor deployments** documentation:

1. Go to repository → **Deployments**.
2. Open the environment and previous successful deployment to re-run.
3. Click **Redeploy** if available.
4. Review what will be redeployed, permissions, changes, and environment impact.
5. Confirm per approved workflow.
6. Monitor pipeline/deployment status and actual health.

For **Redeploy** to be available, Atlassian specifies requirements including that the **initial deployment step succeeded**, **deployment permissions allow it**, and **artifacts have not expired**.

If the prior deployment is older than **14 days**, do not expect internal Pipelines artifacts to still exist. Fetch the artifact of **exact digest** from long-term storage or run your dedicated recovery workflow.

### 20.3. Explicit Limitations to Document

- Redeploying an old build **does not automatically roll back database migrations**.
- The Deployments dashboard may not know about out-of-band changes made outside Pipelines/Bitbucket.
- Re-opening a manual step on an old pipeline **does not necessarily update PR deployment visibility** the same way the Redeploy button does.
- On rollback, verify **actual version, checksum/digest, health, and data impact**.
- Do not delete faulty artifact B before forensic/audit retention if required by policy.

### 20.4. External Storage for Long-Term Rollback

For releases retained for months, use S3/Artifactory/Nexus/OCI registry or an organization-approved store:

~~~text
releases/
  checkout-api/
    a19f8b.../
      841/
        release.tgz
        release.tgz.sha256
        release.manifest
        sbom.json
        attestations/
~~~

Storage should use **immutable/versioned paths** preventing overwrites; read/deploy access and upload/publish access should be separated. Retention/object lock can be enabled when required, factoring in cost and data policy.

## 21. Hands-On Scenario: From PR PAY-247 to Production

**Context:** The Checkout team operates private repository `commerce/checkout-api` and Jira space `PAY`. PR `PAY-247` fixes expired coupon logic; the Node.js app builds into `dist/`, and Test/Staging/Production environments are defined in Bitbucket.

### Phase A — Source Code Verification

1. Developer creates branch `feature/PAY-247-coupon-expiry`.
2. Commits include key `PAY-247`, pushed, and PR opened into `main`.
3. Reviewers inspect diff, security/quality reports, and open tasks.
4. Bitbucket Pipelines PR pipeline runs lint and unit/integration tests.
5. Merge checks enforce branch policy: approvals, no requested changes/unresolved tasks, passing builds.
6. Authorized user merges PR; if Cloud Free/Standard only warns rather than enforces per plan, the team applies supplemental controls.

### Phase B — Release Build on `main`

1. Pipeline `branches.main` runs on the post-merge commit.
2. `npm ci`, lint, test, and build succeed.
3. Generates `release.tgz`, SHA-256 checksum, and `release.manifest`.
4. Pipeline saves all three as shared artifacts.
5. Records release metadata: commit SHA, build number, artifact SHA256, PR/Jira, and scan evidence.

### Phase C — Deploy Test

1. Deployment step `deployment: test` downloads the shared artifacts.
2. Verifies checksum and manifest match the build.
3. Adapter deploys to Test using test-only credentials.
4. Runs smoke tests/health checks, records observed digest.
5. Bitbucket Deployments records the deployment and linked commits.

### Phase D — Promote Staging

1. Authorized user selects **Run** on the manual Staging step.
2. Does not rebuild; uses the exact same checksum.
3. Verifies migrations/feature flags and acceptance tests.
4. Records staging deployment ID, timestamp, artifact digest, and health.
5. If staging fails, do not open the Production step.

### Phase E — Promote Production

1. Release owner reviews approvals, change window, security gates, and staging evidence.
2. Authorized user runs the manual Production step per permissions.
3. Adapter verifies approved digest and deploys to Production.
4. Verifies runtime version across all replicas, business smoke tests, and metrics.
5. Records deployment ID/PR/Jira, source SHA/digest, and final status.

### Acceptance Record

~~~text
Repository        : commerce/checkout-api
PR / Jira         : #247 / PAY-247
Build commit      : <40-char SHA>
Pipeline ID/build : <UUID> / <number>
Artifact          : release.tgz
Artifact SHA256   : <64-char digest>
Tests/security    : PASSED (links to evidence)
Test             : deployment ID / observed digest / healthy?
Staging          : deployment ID / observed digest / healthy?
Production       : deployment ID / observed digest / healthy?
Deployer         : <approved identity>
Change approval  : <change ticket>
Rollback target  : <previous healthy digest>
Result           : COMPLETED / FAILED / RECONCILE
~~~

**Passing criteria:** learners prove **one artifact digest across environments**, trace back to **source commit + pipeline**, and reconcile against **actual runtime**. A screenshot of a green Deployments step alone, without artifact hash/manifest or runtime check, does not satisfy the criteria.

## 22. Release Traceability Test Matrix

| Scenario | Input State | Expected Outcome |
| --- | --- | --- |
| Build/test succeeds | Source SHA A, artifact X | Manifest A/X, upload shared artifacts |
| Unit test fails | Source SHA A | **Stop before package/deploy**, no passing release |
| Artifact altered by one byte | Checksum still matches X | `sha256sum -c` fails, **BLOCK** |
| Manifest belongs to commit B | Current pipeline SHA A | **BLOCK**, never edit manifest to fake a match |
| Same SHA rebuilt produces different bytes | Digest X ≠ Y | Treat as **different artifacts**, do not promote as X |
| Staging attempted after 15 days | Pipelines artifact expired | Use immutable release store or approved new workflow |
| Test and Staging same hash | X/X | Byte-equivalence evidence when hash source is trusted |
| Test X, Production Y | Digest mismatch | **BLOCK/INVESTIGATE**, find root cause |
| Production manual step denied | User lacks permission | Do not escalate privileges or bypass |
| Two deployments to same environment | One already running | Later step **paused**, operator must evaluate |
| CI gets 2xx yet runtime runs old build | Observed digest ≠ approved | **FAIL/RECONCILE**, do not record healthy release |
| Health fails post-deploy | Correct artifact X yet service unhealthy | Rollback/mitigation per runbook |
| Redeploy old build via Bitbucket button | Old artifact within retention | Check permissions, status, runtime, and PR tracking |
| Pull image by `latest` tag | Tag overwritten | Reject unless approved digest is resolved |
| Scanner report missing | No evidence for artifact X | **PENDING/FAIL-CLOSED**, investigate |
| Irreversible database migration | Old version cannot read new schema | Do not blindly roll back; execute dedicated DB plan |
| Jira link exists but artifact missing | Release record lacks bytes | Never treat a Jira link as redeploy capability |

## 23. Common Errors and Remediation

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Deployment step cannot find `release.tgz` | Build step lacked artifact declaration, wrong path, or `download: false` | Check artifact upload/download and files in clone dir |
| Build green yet `dist/` empty | Build script did not produce expected output | Check `test -d` and file count before packaging |
| `sha256sum -c` reports FAILED | File altered/corrupted or wrong checksum | Stop, trace artifact origin; never recompute checksum to bypass |
| Manifest source SHA differs from pipeline | Pulled artifact from wrong run or wrote manifest wrongly | Verify `BITBUCKET_COMMIT` and pipeline build ID |
| Staging has different version from Test | Rebuilt or pulled mutable tag | Promote exact digest, inspect download source |
| Production gets newer build despite old manual approval | Manual step unbound to release identity | Bind approval to digest and re-verify before running |
| Environment missing from Deployments | Missing `deployment` or wrong environment name | Check settings, YAML, and environment type order |
| Pipeline reports invalid deployment order | Production placed before Test/Staging | Order Test → Staging → Production |
| Manual step cannot run | Prior step failed/incomplete or artifacts expired | Fix CI, check 14-day retention |
| Manual step locked after 14 days | Internal artifacts expired | Use long-term artifact store / approved release workflow |
| Production permission denied | Custom Premium deployment permission/role denies user | Have owner grant appropriately; do not self-escalate |
| Auto pipeline paused at Prod | Deployment permissions require authorized continuation | Check permissions and have authorized user resume |
| Deploy step green yet server unchanged | Adapter only submitted request without waiting for rollout | Check controller + runtime digest/health |
| Health passes on one node yet others stale | Incomplete rollout across all replicas | Inspect all pods/instances and load balancer |
| Redeploy button disabled | Initial deploy failed, permissions, or artifacts expired | Check Redeploy requirements and archive |
| Rollback breaks database | Non-backward-compatible migration | Use expand/contract and data recovery plan |
| PR Deployments wrong after manual rollback | Did not use Bitbucket Redeploy or deployed out-of-band | Reconcile real runtime and use official tracking flow |
| Jira does not show deployment | Jira–Bitbucket unlinked or commit lacks issue key | Check integration, issue key, permissions/sync |
| Registry `:latest` points to newer build | Tag overwritten | Deploy by `@sha256`, enable immutable tags |
| Same commit yields different digests | Unreproducible build | Pin dependencies/toolchain, track separate build identities |
| Production credential appears in logs | Script echoed variable/URL containing token | Revoke/rotate, audit, and purge log per policy |
| OIDC assume role 403 | Trust policy issuer/audience/repo/environment mismatch | Verify claims and IAM; never open trust workspace-wide |
| Deployment paused due to contention | Same environment has deployment in progress | Wait, re-check release readiness before Resume |
| CI runner offline | Self-hosted runner offline or label mismatch | Restore runner/pool; never pass stale builds |
| Artifact exceeds 1 GB | Surpasses internal artifact cap | Push to external artifact store/registry keeping digest/metadata |
| Artifact changed while checksum passed | Both artifact and checksum altered together | Verify digest from independent signed/approved source |

### Investigation Order

1. **Source:** exact repo, branch, commit, and pipeline run?
2. **Build:** did tests/scans really run on exact source or artifact?
3. **Artifact:** file exists, what is checksum/digest, where stored, and is it immutable?
4. **Promotion:** did Test/Staging/Prod fetch the exact same file/digest?
5. **Policy:** deployer, change approval, deployment checks, and permissions?
6. **Execution:** what did the deploy command/adapter do; any errors or timeouts?
7. **Runtime:** do observed digest and health match across all instances?
8. **History:** what do Deployments/Jira/PR show; any drift outside Bitbucket?
9. **Rollback:** is there a last-known-good copy with exact digest and compatible DB?
10. **Audit:** record root cause, decisions, and secret-free evidence.

## 24. Self-Check Questions

1. **Why promote an artifact instead of rebuilding per environment?** So Test/Staging/Production run the **exact verified bytes**, avoiding source/dependency/toolchain drift.
2. **Is a Git SHA the same as an artifact SHA-256?** No; one identifies a source commit, the other fingerprints the generated file/image.
3. **Which Pipelines variable holds the source commit?** `BITBUCKET_COMMIT`.
4. **Which variable holds the pipeline run number?** `BITBUCKET_BUILD_NUMBER`.
5. **How do shared artifacts differ from scoped artifacts?** Shared artifacts pass to later steps; scoped artifacts remain within one step.
6. **How long are internal artifacts retained?** Per Atlassian docs, **14 days**.
7. **What is the documented artifact size limit?** **1 GB**.
8. **Why run `sha256sum -c` before deploying?** To detect whether the artifact file was altered or corrupted compared to the stored checksum.
9. **What if both the checksum and artifact are altered together?** The checksum check may still pass; use trusted/immutable storage digests and signing/attestation.
10. **What does `deployment: production` do?** Marks the step under the Production environment for tracking and applying deployment variables/permissions.
11. **What is the environment order in YAML?** Test → Staging → Production when multiple environment types appear in one pipeline.
12. **Can `trigger: manual` replace release approval?** No; permissions/policies and artifact/approval reconciliation are still needed.
13. **Which plan provides Cloud custom deployment permissions?** **Premium**, per Atlassian documentation.
14. **Are Forge deployment checks in beta?** Yes, per reference documentation as of December 2026.
15. **Does a successful build pipeline prove runtime is healthy?** No; health checks and observed digests are required.
16. **Does `docker image:latest` guarantee immutability?** No; tags can be overwritten, so deploy by registry digest.
17. **How does OIDC help deployments?** Uses step identity to obtain short-lived credentials instead of storing long-lived cloud keys.
18. **Does redeploying an old pipeline roll back the database?** No; schema/data need a separate plan.
19. **Why might Redeploy become unavailable after 14 days?** The old pipeline's artifacts have expired.
20. **How is PR Deployments status displayed?** Per commit/environment tracked by Pipelines deployment steps when the feature is enabled and environments exist.
21. **What happens if a new pipeline hits an environment currently deploying?** The later step may be paused by concurrency control; evaluate before resuming.
22. **If the same Git SHA builds two artifacts with different digests, are they the same release?** Not automatically; treat them as two distinct artifact identities.
23. **Does a Jira issue marked Done prove Production deployed?** No; deployment records and observed runtime checks are needed.
24. **What is needed for long-term rollback capability?** Immutable artifact storage, digests, security evidence, a deployment adapter, and a DB compatibility plan.

## 25. Checklist for Deploying Tested Artifacts

**Before Build**

- [ ] Repository, branch, and PR are right; merge checks/permissions enforced per policy.
- [ ] Build runs on an approved source commit.
- [ ] Lockfiles/toolchains/build images are pinned and reviewed.
- [ ] No production secrets exposed to untrusted PR/test jobs.

**Artifact Creation**

- [ ] Lint/unit/integration/security tests run and return honest exit codes.
- [ ] Artifact contains all runtime files required for deployment.
- [ ] Checksum/digest generated; release manifest records source SHA + pipeline ID/build number.
- [ ] Artifact stored immutably; approval binds to a trusted digest.
- [ ] If retention beyond 14 days or sizes over 1 GB are needed, use a dedicated archive/registry.
- [ ] Pipelines caches are never used as release artifacts.

**Bitbucket Deployments Configuration**

- [ ] Test/Staging/Production environments configured with exact names/types.
- [ ] Deployment steps set `deployment` in the proper environment order.
- [ ] Downstream steps **do not rebuild** and consume the same artifact.
- [ ] Manual steps/permissions apply to environments requiring approval.
- [ ] Deployment variables/secrets isolated per environment.
- [ ] OIDC/trust policies restrict repo + environment when used.

**Before Production**

- [ ] Manifest/source commit/artifact digest match the approved record.
- [ ] Verified Test/Staging ran the **exact same digest** with healthy results.
- [ ] Security scans, release policies, and change window satisfied.
- [ ] Database migrations, feature flags, and backward compatibility checked.
- [ ] No conflicting deployment active; idempotency/rollback prepared.

**After Production**

- [ ] Deployment adapter reports accurate results; HTTP 2xx not mistaken for rollout completion.
- [ ] Observed runtime digest and ready replica counts meet targets.
- [ ] Smoke tests, error rate, and latency within bounds.
- [ ] Deployments dashboard, Jira/PR, release record, and audits reflect the real version.
- [ ] Last-known-good artifact and rollback owner clearly identified.
- [ ] Secrets do not appear in logs/artifacts/manifests.

## 26. Summary and References

**A well-traced release preserves the unbroken chain from source commit to running bytes:** `Git SHA → pipeline/build ID → artifact digest → quality evidence → deployment environment/status → observed runtime digest`.

**Build and test once**, **promote the exact artifact**, **verify manifest/digest before each environment**, **use Deployments to track history**, and **verify runtime post-deploy**. Remember that **manual steps, merge checks, and deployment checks are distinct layers**. Security policy also demands least privilege, environment-scoped secrets, OIDC, and long-term artifact retention for rollback.

**Official Atlassian Documentation Referenced:**

1. [Atlassian — Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/) — recommends promoting the same artifact instead of rebuilding per branch/environment.
2. [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/) — shared/scoped, artifact paths, download, **14-day** retention, **1 GB** limit.
3. [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `artifacts`, `deployment`, `trigger`, and step configuration.
4. [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/) — manual stages/steps, ordering, and artifacts.
5. [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — environment types, `deployment`, Deployment history, Jira, Redeploy.
6. [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) — Cloud Premium deployment permissions.
7. [Atlassian — Enable and add deployment checks (beta)](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-add-deployment-checks/) — Forge pre/on-deployment checks and Required on Premium.
8. [Atlassian — Track deployment status on pull requests](https://support.atlassian.com/bitbucket-cloud/docs/track-deployment-status-on-pull-requests/) — status per commit/environment and Redeploy caveats.
9. [Atlassian — Deployment concurrency control](https://support.atlassian.com/bitbucket-cloud/docs/deployment-concurrency-control/) — pause/resume when the same environment has an active deployment.
10. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER`, environment-specific variables, and secured secrets.
11. [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) — short-lived identity and IAM trust restrictions.
12. [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/) — issuer, audience, repository/environment claims.
13. [Atlassian — Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/) — preventing image tag overwrites.
14. [Atlassian — Integrate Jira and Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-jira-and-pipelines/) — linking builds/deploys with Jira work items.
15. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — PR approvals/build checks and Cloud Premium enforcement.
16. [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — YAML properties and triggers.

*Platform and currency note:* YAML examples target **Bitbucket Pipelines Cloud**, referencing Atlassian docs checked as of **December 2026**. For **Bitbucket Data Center**, organizations may use Jenkins/Bamboo/other CI systems with distinct artifact storage and deployment tracking; do not copy Cloud YAML verbatim into Data Center. Features, limits, retention, and UI may evolve across versions/plans. Never run production deployments/rollbacks on live repositories solely to complete an exercise; use a sandbox and organizational approval workflows.
