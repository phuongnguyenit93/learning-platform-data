# Green Pipeline but Deployed Product Runs the Wrong Version

This lesson belongs to the **Troubleshooting** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides you through designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely.

A pipeline can show a green status yet the application in the environment still runs an older version, a different image than the one just built, or a package from an unintended commit. A passing status proves only that mandatory jobs in the pipeline completed according to GitLab's rules. It does not by itself prove that the right artifact was selected, the right digest was deployed, the controller updated the workload, or users are hitting the right environment.

To troubleshoot, trace the entire version chain:

**Commit → Pipeline → Build job → Artifact/image digest → Deploy job → Environment → Running workload → Served application version.**

At each step, compare the actual identifier against the expected identifier. Use the commit SHA to identify source, the pipeline/job ID to identify the build run, checksums or image digests to identify content, and inspect the live workload/runtime directly to verify the served version.

After this lesson, you can:

- Identify the commit, pipeline, and build job that created the deployed artifact.
- Distinguish branches/tags, version labels, checksums, and image digests.
- Detect when a deploy job downloads the wrong artifact or pulls from another pipeline.
- Design a build-once, promote-the-same-artifact flow across environments.
- Verify image digests, pods/containers, and the actual application version.
- Diagnose issues caused by mutable tags, cache, `rules`, child/downstream pipelines, and cross-pipeline variables.
- Prevent older deployments from overwriting newer versions with serialization and stale-release checks.
- Roll back to a known artifact and verify after restoration.

## 1. Green Status Does Not Prove the Right Version

A pipeline can succeed while the deployed product runs the wrong version in cases such as:

- The build job creates the right image, yet the deploy job uses a mutable tag like `latest` or `stable`.
- The deploy job downloads artifacts from the latest successful run on a branch instead of the current pipeline.
- The deploy job checks out a different ref or receives an overridden version variable.
- A downstream pipeline rebuilds source or uses the default branch instead of the commit tested upstream.
- Two deployments run close together; the older job finishes later and overwrites the newer version.
- Cache or workspace directories hold stale data, causing packages to be built from unexpected inputs.
- The deployment controller has not finished rolling out, or some pods still run the old image.
- Users are accessing the wrong namespace, cluster, environment, hostname, or CDN cache.
- The deploy job succeeds yet only updates manifests/desired state; runtime has not converged or cannot pull the new image.

Therefore, when receiving a report of "green pipeline but wrong version", do not start by rerunning the entire pipeline. First record the expected version, the running version, and the earliest point in the chain where identifiers diverge.

### Distinguishing version identifiers

| Identifier | Example | Role |
|---|---|---|
| Branch | `main` | Branch name; content changes with commits. |
| Git tag | `v2.8.0` | Release milestone name; can be moved if not protected. |
| Commit SHA | 40 hex characters | Identifies an exact source commit. |
| Pipeline ID | `84521` | Identifies a single pipeline run. |
| Job ID | `921044` | Identifies a specific job execution. |
| Package version | `2.8.0` | Version label defined by product conventions. |
| SHA-256 | `sha256:...` | Identifies package content by checksum. |
| OCI image digest | `registry/app@sha256:...` | Identifies pushed image content. |
| Runtime revision | Commit SHA or build ID in the app | Shows which build the workload is serving. |

Branches, tags, and version labels are for human readability. They do not replace immutable digests. When deploying containers, prefer referencing images by repository and digest; when deploying packages, verify the exact file's checksum or signature.

## 2. Recording Expected Version vs. Running Version

Before editing the pipeline, record both sides:

**Expected version**

- Commit SHA intended for release.
- Pipeline ID and build job ID.
- Package version or image digest just verified.
- Target environment/cluster/namespace.
- Deployment job and expected time.

**Actual version**

- Latest GitLab environment deployment record.
- Image reference in the Deployment/Pod or package version on the host.
- Actual image digest of the running container.
- Build ID/commit SHA returned by the application's version endpoint or info page.
- Rollout completion time and which pods are receiving traffic.

If you do not yet know the expected version, obtain it from the release record, approved merge request, or artifact provenance. Do not infer it solely from a branch name or a "pipeline passed" notice.

### Quick comparison table

| Checkpoint | Expected value | Observed value | Result |
|---|---|---|---|
| Source commit | Approved commit SHA | SHA in build manifest | Match/mismatch |
| Pipeline | Release pipeline | Pipeline ID in job/artifact | Match/mismatch |
| Build output | Verified artifact/image | Checksum/digest in registry | Match/mismatch |
| Deploy input | Build output digest | Variable/manifest used by deploy | Match/mismatch |
| Environment | Production in right cluster/namespace | Actual deployment target | Match/mismatch |
| Runtime | New commit/build ID | Pod `imageID` or app version endpoint | Match/mismatch |

The first mismatch is usually where deeper investigation is needed.

## 3. Tracing Commits, Pipelines, and Jobs in GitLab

GitLab provides predefined variables that tie builds to the exact source and run:

| Variable | Meaning |
|---|---|
| `CI_PROJECT_PATH` | Namespace/project that ran the pipeline. |
| `CI_COMMIT_SHA` | Commit the pipeline is processing. |
| `CI_COMMIT_REF_NAME` | Branch or tag name. |
| `CI_COMMIT_TAG` | Tag name when pipeline runs on a tag. |
| `CI_PIPELINE_ID` | Current pipeline ID. |
| `CI_PIPELINE_URL` | Current pipeline URL. |
| `CI_PIPELINE_SOURCE` | Pipeline trigger source, e.g., `push`, `merge_request_event`, `schedule`, or `trigger`. |
| `CI_JOB_ID` | Current job ID. |
| `CI_JOB_URL` | Current job URL. |
| `CI_DEFAULT_BRANCH` | Project's default branch name. |

In merge request pipelines, distinguish the pipeline's commit from the source branch and target branch. With merged results pipelines, the built commit may be a synthetic merge commit. If you need to store both inputs separately, record MR source/target SHA variables appropriate to the pipeline type. Do not label an artifact as "source branch commit" if the job actually built a merge result.

Example creating `build-info.json`:

~~~sh
mkdir -p dist
jq -n \
  --arg project "$CI_PROJECT_PATH" \
  --arg commit "$CI_COMMIT_SHA" \
  --arg ref "$CI_COMMIT_REF_NAME" \
  --arg pipeline_id "$CI_PIPELINE_ID" \
  --arg pipeline_url "$CI_PIPELINE_URL" \
  --arg job_id "$CI_JOB_ID" \
  --arg job_url "$CI_JOB_URL" \
  --arg pipeline_source "$CI_PIPELINE_SOURCE" \
  '{
    project: $project,
    commit_sha: $commit,
    ref: $ref,
    pipeline_id: $pipeline_id,
    pipeline_url: $pipeline_url,
    build_job_id: $job_id,
    build_job_url: $job_url,
    pipeline_source: $pipeline_source
  }' > dist/build-info.json
~~~

Record only fields needed for traceability. Never use `env` or `printenv` to dump all environment variables because jobs may contain secrets.

### Checking GitLab deployment records

Open project → **Operate → Environments**, choose the environment, and view deployment history. Check:

- Which deployment was recorded most recently.
- Associated commit/ref and pipeline/job.
- Which user or job triggered the deployment.
- Start/end times and deployment status.
- Whether another deployment ran afterward or is currently waiting.

The deployment record traces back to the GitLab run. It is not enough by itself to prove pods or servers are serving the right digest; you must inspect the live workload and application.

## 4. Common Cause: Deploying with Mutable Tags

A widespread mistake is building images per commit yet deploying with a mutable tag:

~~~yaml
build_image:
  stage: build
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

deploy_production:
  stage: deploy
  script:
    - kubectl set image deployment/web web="$CI_REGISTRY_IMAGE:latest"
~~~

The build job pushes the image by commit SHA, yet deploy uses `latest`. The `latest` tag may point to an image from another pipeline. Both jobs succeed, yet the workload receives the wrong image.

### Using digests as deploy inputs

After pushing the image, capture the digest returned by the registry and save it as an artifact:

~~~sh
docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file image-metadata.json \
  .

IMAGE_DIGEST="$(jq -r '."containerimage.digest"' image-metadata.json)"
test -n "$IMAGE_DIGEST"
test "$IMAGE_DIGEST" != "null"
printf '%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image-reference.txt
~~~

The deploy job uses the exact `image-reference.txt` file produced by the build job:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
kubectl set image deployment/web web="$IMAGE_REF"
kubectl rollout status deployment/web --timeout=5m
~~~

An image reference formatted as `repository@sha256:digest` identifies exact image content. You can keep commit-based tags for easier searching, yet deployments should use verified digests.

## 5. Deploy Job Pulling the Wrong Artifact from Another Pipeline

A pipeline can turn green while the deploy job receives a package from a different run if artifact selection is not explicit.

### Pitfall when downloading the latest artifact by ref

`needs:project` can download artifacts from the latest successful job for a specified project/ref. It does not wait for that ref's pipeline to finish. Thus, if deployment requires the exact artifact just built in the current pipeline, fetching "latest successful job for ref" can return stale artifacts or artifacts from another pipeline.

Example requiring caution:

~~~yaml
deploy:
  stage: deploy
  needs:
    - project: team/web
      job: build
      ref: main
      artifacts: true
  script:
    - ./ci/deploy.sh dist/
~~~

This snippet requests artifacts from the latest successful `build` job on `main` in `team/web`. If another pipeline finished earlier, deploy can pull stale output. Check whether this is genuinely intended.

### Using artifacts from the build job in the same pipeline

If build and deploy belong to the same pipeline, use `needs` to download artifacts from the exact job:

~~~yaml
stages:
  - build
  - verify
  - deploy

build_package:
  stage: build
  script:
    - ./ci/build.sh
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    name: "release-$CI_COMMIT_SHA"
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
      - dist/build-info.json
    expire_in: 30 days

verify_package:
  stage: verify
  needs:
    - job: build_package
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256

deploy_package:
  stage: deploy
  needs:
    - job: build_package
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./ci/deploy.sh dist/app.tar.gz
~~~

`needs` clarifies which job supplies the artifacts. Deploy and verify require the exact same output; do not rebuild inside the deploy job if the goal is to release the tested package.

### With downstream/child pipelines

When using child pipelines or multi-project pipelines, explicitly specify the pipeline ID and artifact source:

- `needs:pipeline:job` can fetch artifacts from a job in a pipeline within the same hierarchy when an appropriate pipeline ID is known.
- `needs:project` downloads artifacts from the latest successful job for the specified project/ref; weigh the risk of pulling artifacts from a different build run.
- Trigger jobs can pass variables and pick the branch/ref for downstream pipelines; verify the actual ref downstream checks out.

If a release pipeline requires artifacts from a specific upstream pipeline, pass the pipeline ID and artifact identity explicitly or publish packages/images by immutable digest and have downstream verify that digest. Do not select artifacts solely by matching filenames.

## 6. Avoiding Rebuilds in Deploy Jobs

A pattern prone to version drift is building in multiple jobs or multiple pipelines:

1. Pipeline A builds and tests commit X.
2. Pipeline B deploys by checking out branch `main` and rebuilding.
3. In the meantime, `main` has advanced to commit Y.
4. Pipeline B deploys Y even though pipeline A validated X.

If the build depends on when dependencies, base images, or toolchains are fetched, two builds from the same ref can even produce different outputs.

Recommended principle:

**Build once → verify one output → publish/promote that exact output.**

Flow:

~~~mermaid
flowchart TD
    A[Selected commit SHA] --> B[Build once]
    B --> C[Artifact/image + digest]
    C --> D[Tests and scans on the same output]
    D --> E[Verify digest and provenance]
    E --> F[Publish immutable artifact]
    F --> G[Deploy staging by digest]
    G --> H[Smoke test staging]
    H --> I[Deploy production with same digest]
    I --> J[Verify runtime revision]
~~~

If a rebuild is needed due to configuration or dependency changes, that is a new build and must have its own pipeline, digest, tests, and provenance.

## 7. Checking Version Variables and Deploy Job Rules

A deploy job can run with the wrong version variable due to:

- Project/group variables reset or overridden.
- Pipeline variables passed from UI/API having higher precedence.
- Trigger/downstream pipelines passing different variables than upstream.
- `rules:variables` assigning values under unexpected conditions.
- Shell scripts using a default value or falling back to `latest`.
- Tag pipelines and branch pipelines using different versioning logic.

### Printing safe identifiers before deploy

~~~sh
printf 'Project: %s\n' "$CI_PROJECT_PATH"
printf 'Commit: %s\n' "$CI_COMMIT_SHA"
printf 'Pipeline: %s\n' "$CI_PIPELINE_ID"
printf 'Ref: %s\n' "$CI_COMMIT_REF_NAME"
printf 'Target environment: %s\n' "$CI_ENVIRONMENT_NAME"
printf 'Image reference: %s\n' "$IMAGE_REF"

test -n "$IMAGE_REF"
case "$IMAGE_REF" in
  *@sha256:*) ;;
  *)
    echo "Deployment image must use an immutable digest" >&2
    exit 1
    ;;
esac
~~~

Do not print tokens, passwords, or all environment variables. Checking digest format is a simple guard; the next verification step must still compare the digest against expected artifacts/provenance.

### Checking deploy job creation conditions

~~~yaml
deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./ci/deploy-production.sh
~~~

This condition creates the deploy job only for protected tags. If the project uses release branches or pipeline triggers, design explicit `rules` for those sources. Inspect `CI_PIPELINE_SOURCE`, ref, and variables received downstream rather than assuming they match upstream.

A manual job can be blocking or optional depending on where it is declared and its `allow_failure` setting. A manual job declared inside `rules` defaults to blocking (`allow_failure: false`), whereas `when: manual` outside `rules` defaults to optional (`allow_failure: true`). If a manual job is optional or a gate has `allow_failure: true`, the pipeline can still turn green even though deployment never ran or checks did not block the pipeline. Inspect individual job statuses and deployment records rather than looking only at the pipeline badge.

## 8. Race Condition: Older Deployment Overwriting Newer Deployment

Two pipelines can deploy to the same environment. Example:

1. Pipeline 100 builds commit A and waits for approval.
2. Pipeline 101 builds commit B and deploys successfully.
3. Later, pipeline 100 is resumed and deploys commit A.
4. Pipeline 101 remains green, yet production now runs A.

### Using `resource_group` to serialize

~~~yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy.sh "$IMAGE_REF"
~~~

`resource_group` ensures jobs sharing the same resource group do not execute concurrently. It reduces concurrent overwrites, yet does not automatically guarantee the newest commit always deploys last. Queue processing mode and when jobs are created/permitted to run still matter.

### Blocking stale deployments

Before deploying, check whether the candidate is still an approved release version. You can use a release pointer/record managed in a release system, check protected commits/tags, or compare generations/revisions per organizational policy.

Example logic in script:

~~~sh
CURRENT_ALLOWED_SHA="$(./ci/get-approved-release-sha.sh)"
if [ "$CI_COMMIT_SHA" != "$CURRENT_ALLOWED_SHA" ]; then
  echo "This pipeline is no longer the approved release candidate" >&2
  exit 1
fi

./ci/deploy.sh "$IMAGE_REF"
~~~

The script above illustrates checking a project-managed release pointer. Do not use an environment variable that pipeline runners can arbitrarily override as the sole source of authority.

If using resource group process modes such as `newest_first`, `newest_ready_first`, or `oldest_first`, choose according to release policy and ensure scripts are idempotent. With `newest_first`, a newer job can run before an older job; the older job can still get a turn afterward unless guarded against staleness. Therefore, combine serialization with version checks before mutating the environment.

## 9. Verifying the Right Environment, Cluster, and Namespace

Sometimes a pipeline deploys the right artifact, yet into the wrong environment:

- Runner context points to a different cluster.
- Kubeconfig or cloud account differs from expected.
- Namespace falls back to a default.
- Environment name in GitLab differs from the actual target.
- DNS/load balancer points to an old cluster.
- Another project also manages the same hostname or deployment.

Before deploying, record the target explicitly:

~~~sh
kubectl config current-context
kubectl config view --minify -o jsonpath='{.clusters[0].name}'
kubectl get namespace "$KUBE_NAMESPACE"
kubectl get deployment web -n "$KUBE_NAMESPACE"
~~~

Do not print the full kubeconfig or tokens. Record only the context/cluster name and namespace needed to confirm the destination.

In GitLab, declare environments explicitly:

~~~yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
    deployment_tier: staging
  script:
    - ./ci/deploy.sh "$IMAGE_REF" "$STAGING_NAMESPACE"

deploy_production:
  stage: deploy
  environment:
    name: production
    deployment_tier: production
  script:
    - ./ci/deploy.sh "$IMAGE_REF" "$PRODUCTION_NAMESPACE"
~~~

The environment name lets GitLab record deployments. It does not automatically configure clusters/namespaces; scripts and credentials must target the right destination per environment.

## 10. Verifying the Actual Image on Kubernetes

After updating a Deployment, do not stop at `kubectl` returning exit code 0. Wait for the rollout and read back the running image.

~~~sh
kubectl rollout status deployment/web \
  --namespace "$KUBE_NAMESPACE" \
  --timeout=5m

kubectl get deployment web \
  --namespace "$KUBE_NAMESPACE" \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}{"\n"}'

kubectl get pods \
  --namespace "$KUBE_NAMESPACE" \
  -l app=web \
  -o wide
~~~

First check the image in the Deployment's pod template, then verify new pods are ready and serving traffic. For individual pods, inspect `imageID`:

~~~sh
kubectl get pods -n "$KUBE_NAMESPACE" -l app=web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

`image` in the pod spec shows the declared reference; `imageID` in container status shows the image pulled/run by the runtime. Compare digests where the registry/runtime provides matching digests.

### Checking ReplicaSets and rollouts

If the Deployment has multiple ReplicaSets:

~~~sh
kubectl rollout history deployment/web -n "$KUBE_NAMESPACE"
kubectl get rs -n "$KUBE_NAMESPACE" -l app=web
kubectl describe deployment web -n "$KUBE_NAMESPACE"
~~~

Check:

- Deployment generation and observed generation.
- Whether the newest ReplicaSet has the right pod template.
- Updated/available/ready replica counts.
- Whether old pods are still serving traffic or stuck terminating.
- Events for image pull errors, crash loops, or readiness probe failures.

During a rolling update, both old and new pods can exist temporarily. If all replicas must run the same version, wait for rollout completion and re-check all pods afterward.

## 11. Verifying the Served Application Version

Having the right image digest is strong evidence about the image, yet the application can still show the wrong version if:

- The image contains an old binary due to build context or a mistaken Dockerfile copy.
- The build script failed to update version metadata.
- Some requests are routed to old pods or another cluster.
- A CDN, reverse proxy, or client caches old responses.
- The application reads version from an environment variable that does not match the binary contents.

Embed build metadata into the application during build:

- Commit SHA.
- Build/pipeline ID.
- Release version.
- Build timestamp.

Example `/version` endpoint returning JSON:

~~~json
{
  "version": "2.8.0",
  "commit": "a1b2c3d4e5f6...",
  "pipeline_id": "84521",
  "build_id": "921044"
}
~~~

Query the endpoint via the exact hostname/environment:

~~~sh
curl --fail --silent --show-error \
  "https://app.example.com/version"
~~~

Compare the commit and build ID against the released manifest. With multiple replicas, query through the service multiple times or inspect individual pods to spot uneven rollouts. Never let a version endpoint leak secrets, environment variable contents, or sensitive infrastructure details.

## 12. Helm and GitOps: Checking Desired State vs. Actual State

### With Helm

A Helm release can update successfully yet passed values still contain an old image tag. Inspect values and rendered manifests:

~~~sh
helm get values web -n "$KUBE_NAMESPACE"
helm get manifest web -n "$KUBE_NAMESPACE"
helm history web -n "$KUBE_NAMESPACE"
~~~

If the chart supports image digests, configure according to the chart's values schema. For instance, some charts use `image.repository` and `image.digest`, while others use `image.tag`; do not assume field names are uniform. Avoid setting both an old tag and a digest in a way where the chart prioritizes the tag.

### With GitOps

If Argo CD, Flux, or another controller manages desired state, the CI job may only update Git manifests or package versions. The controller may reconcile afterward and overwrite direct `kubectl` edits.

In that case, check:

- Which GitOps repository commit the controller is tracking.
- The image digest in the environment's manifest.
- Sync/reconcile status and timestamp of the latest sync.
- Whether another automation modified manifests after the pipeline.
- Whether runtime workloads match desired state after reconciliation.

Do not patch workloads directly without updating the source-of-truth repository when GitOps governs state. Otherwise, the controller can revert to the older version right after the job completes.

## 13. Checking Cache, Workspace, and Build Context

Cache speeds up runs, yet should not dictate release versions. If a build uses cache with an improper key, packages can include stale dependencies or outputs.

Check:

- Does the cache key depend on the required lockfiles/toolchains?
- Does the job clean old outputs before building?
- Does the build run incrementally and accidentally retain files removed from source?
- Does the Docker build context copy a stale output directory or layer?
- Are artifacts freshly produced in the exact job?
- Does deploy use the current pipeline's newest artifact or a pre-existing file on the Runner?

Example cleaning the output directory before building:

~~~sh
rm -rf dist
mkdir -p dist
./ci/build.sh
test -s dist/app.tar.gz
sha256sum dist/app.tar.gz
~~~

Delete only defined build output directories inside the job workspace. Never run broad delete commands on shared Runners.

Builds must still be correct when cache is empty. If clearing cache changes package contents unexpectedly, investigate reproducibility and dependency locking.

## 14. Rolling Back to a Known Version

When production runs the wrong version, first identify the latest known-good digest/release. Rollback should reuse stored, verified artifacts/images rather than rebuilding old source in the current environment.

### Kubernetes rollback

If the Deployment keeps rollout history:

~~~sh
kubectl rollout history deployment/web -n "$KUBE_NAMESPACE"
kubectl rollout undo deployment/web -n "$KUBE_NAMESPACE"
kubectl rollout status deployment/web -n "$KUBE_NAMESPACE" --timeout=5m
~~~

`rollout undo` reverts to the previous revision in Deployment history. Before using it, verify that revision actually holds the desired version; a previous revision could also have been faulty or altered.

With a known image digest, you can deploy the verified digest directly through a controlled release/rollback workflow. After rolling back, re-verify `imageID`, the version endpoint, readiness, and traffic.

### Incident documentation

Record:

- Wrong digest/version and expected digest/version.
- Pipeline/job IDs that produced and deployed the wrong build.
- Affected environment/cluster/namespace.
- Start time, detection time, and restoration time.
- Root cause: artifact selection, mutable tag, race condition, target mismatch, or runtime rollout.
- Preventive actions and owner.

If unauthorized package/image tampering is suspected, preserve logs, manifests, attestations, and deployment history for investigation; do not destroy evidence before scoping the incident.

## 15. Step-by-Step Troubleshooting Workflow

When a pipeline is green yet the running version is wrong:

1. **Lock down the target:** fetch the expected commit SHA, pipeline/job ID, and digest from the release record.
2. **Check the pipeline:** confirm pipeline source/ref, that the deploy job actually ran, and that it was not skipped/manual/allow_failure unintentionally.
3. **Check the build job:** confirm commit SHA, `build-info` manifest, and job ID.
4. **Check artifacts:** confirm deploy fetched artifacts from the right build job/pipeline; verify checksums.
5. **Check images:** fetch the registry digest and compare against the `image-reference` artifact.
6. **Check deploy inputs:** read variables and manifests used by the deploy job; look for fallbacks to `latest` or static tags.
7. **Check the target:** confirm GitLab environment, cloud account, cluster, namespace, and hostname.
8. **Check rollout:** wait for controller completion; inspect Deployment, ReplicaSet, Pod, `image`, and `imageID`.
9. **Check the application:** call the version endpoint and compare commit/build ID.
10. **Check concurrency:** look for older jobs, competing deployments, or GitOps controllers that overwrote state.
11. **Roll back if needed:** use a known digest/revision and verify runtime after rollback.
12. **Fix the pipeline:** move to build-once/promote, explicit artifact selection, immutable digests, and stale deployment guards.

Do not declare "fixed" simply because the deploy job passes again. The incident closure criterion is that the workload serves the expected version in the right environment.

## 16. Quick Lookup Table

| Symptom | Possible cause | Check/fix |
|---|---|---|
| Build job records new commit yet pods use old image | Deploy uses `latest` or a mutable tag. | Compare `imageID`; deploy via artifact digest. |
| Deploy job succeeds yet package version is old | Artifact downloaded from another pipeline/ref. | Check `needs`/`dependencies` and source pipeline/job ID. |
| Downstream pipeline deploys a different commit than upstream | Downstream checks out default ref or receives wrong variables. | Pass ref/SHA explicitly and verify `CI_COMMIT_SHA` downstream. |
| New pipeline deploys first, old pipeline deploys later | Race condition or old manual job resumed. | `resource_group`, release pointer, and stale deployment guard. |
| Deployment spec is new yet pods remain old | Rollout incomplete or pods not replaced. | `rollout status`, ReplicaSet, pod readiness, and `imageID`. |
| Image digest is right yet version endpoint is old | Wrong binary/build metadata or traffic routed to old replicas. | Check individual pods, `build-info`, and routing/cache. |
| Helm upgrade green yet image is old | Wrong values field/tag or chart prioritizes tag. | `helm get values/manifest` and chart schema. |
| `kubectl` updates then reverts | GitOps controller reconciles older desired state. | Check GitOps repo, sync status, and tracked commit. |
| Deploy job green yet production unchanged | Wrong cluster/namespace/hostname or job only updated desired state. | Verify target and live runtime via actual endpoint. |
| Pipeline badge green despite deploy not running | Deploy is manual, optional, or `allow_failure`. | Inspect job status and deployment record. |

## 17. Pipeline Example: Build Once, Verify, and Deploy the Same Digest

The following example illustrates an image flow. The build script must build the image, push to the registry, and write `image-reference.txt`; the verify script must verify digest and provenance; deploy receives exact artifacts from the build job.

~~~yaml
stages:
  - build
  - verify
  - deploy

build_image:
  stage: build
  image: registry.example.com/ci/docker-buildx:stable
  script:
    - ./ci/build-and-push-image.sh
    - test -s image-reference.txt
    - test -s build-info.json
  artifacts:
    name: "image-$CI_COMMIT_SHA"
    paths:
      - image-reference.txt
      - build-info.json
    expire_in: 30 days

verify_image:
  stage: verify
  image: registry.example.com/ci/verify-tools:stable
  needs:
    - job: build_image
      artifacts: true
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./ci/verify-image-provenance.sh "$IMAGE_REF" build-info.json

deploy_staging:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
    - job: verify_image
      artifacts: false
  resource_group: staging
  environment:
    name: staging
    deployment_tier: staging
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./ci/assert-release-candidate.sh build-info.json
    - ./ci/deploy.sh "$IMAGE_REF" "$STAGING_NAMESPACE"
    - ./ci/verify-runtime-version.sh "$IMAGE_REF" "$STAGING_URL"

deploy_production:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
    - job: verify_image
      artifacts: false
  resource_group: production
  environment:
    name: production
    deployment_tier: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./ci/assert-release-candidate.sh build-info.json
    - ./ci/deploy.sh "$IMAGE_REF" "$PRODUCTION_NAMESPACE"
    - ./ci/verify-runtime-version.sh "$IMAGE_REF" "$PRODUCTION_URL"
~~~

This is a skeleton to adapt to your project's builder, registry, environments, and deployment tools. Do not use `stable` images as immutable proof for toolchains; in production implementations, pin CI images by version/digest. The scripts `build-and-push-image.sh`, `verify-image-provenance.sh`, `assert-release-candidate.sh`, `deploy.sh`, and `verify-runtime-version.sh` must be implemented and reviewed in the repository.

Key points in the example:

- Build job creates one image and saves the digest reference as an artifact.
- Verify job inspects that exact digest.
- Deploy jobs download artifacts from the build job in the same pipeline.
- Staging and production use the exact same image reference.
- `resource_group` serializes deployments to each environment.
- Scripts validate the release candidate before modifying environments.
- After deployment, scripts verify the runtime version via endpoint.

## 18. Self-Check

**Scenario 1:** Build job pushes images by commit SHA, yet production still runs an older build. The deploy script uses tag `latest`. What is the cause and fix?

Answer: `latest` can point to a different image than the one the pipeline just built. Save the registry digest in an artifact and deploy using the verified `repository@sha256:digest`.

**Scenario 2:** Deploy job uses `needs:project` to fetch artifacts from another project on ref `main`. Why might it receive an old package?

Answer: `needs:project` fetches artifacts from the latest successful job on that ref and does not wait for the current pipeline to finish. When a specific upstream build is needed, pass explicit pipeline/job identifiers or publish immutable artifacts by digest.

**Scenario 3:** Pipeline 102 deploys a new version successfully, then pipeline 101 deploys an old version. Does `resource_group` solve this completely?

Answer: `resource_group` prevents two jobs from running concurrently, yet does not automatically drop older jobs from the queue. Add a release-candidate/stale guard before deploying and configure queue process mode per policy.

**Scenario 4:** Deployment spec shows the new image digest, yet the version endpoint still returns an old commit. What should you check?

Answer: Check rollout status, ReplicaSet, and individual pod `imageID`/readiness; then check service routing, old replicas, CDN/proxy cache, and build metadata inside the image.

**Scenario 5:** `kubectl set image` succeeds, yet minutes later the Deployment uses the old image again. What is the likely cause?

Answer: A GitOps controller or other automation is reconciling older desired state. Inspect the manifest repository, controller sync status, and update the source of truth rather than patching the workload directly.

**Scenario 6:** Pipeline badge is green, yet the deploy job is manual and has not been triggered. Can you announce the release is live in production?

Answer: No. A green pipeline does not prove a manual deployment executed. If a manual job is optional (e.g., `when: manual` outside `rules` or `allow_failure: true`), the pipeline can be green while the job has not run; manual jobs created inside `rules` default to blocking. Check the deploy job status, GitLab environment deployment record, and runtime version on the actual production endpoint.

A green pipeline is only a signal that steps in the pipeline met success criteria. To confirm the right version was released, link commit to pipeline/job, artifact to checksum or image digest, deploy job to the right environment, and workload to the actual application version. Building once, promoting the same digest, blocking stale deployments, and verifying runtime after rollout eliminates most cases where pipelines pass yet products run the wrong version.

## References

- [GitLab: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab: needs keyword](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab: Environments and deployments](https://docs.gitlab.com/ci/environments/)
- [GitLab: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes: kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/)
