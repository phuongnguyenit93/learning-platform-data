# Designing the Build, Test, Image Publishing, and GitOps Repository Update Flow

A CI flow integrated with Argo CD needs to connect tested source code to a specific image, a GitOps change, and a deployment outcome. CI produces artifacts and proposes the desired state; Argo CD reads that desired state and reconciles it with Kubernetes. The two parts coordinate through Git and the registry without needing to share all credentials.

In the **DEVOPS_ARGO_CD** module, Git is the source of desired state. Therefore, the design must clearly identify which commit built the image, which digest was verified, which environment file was updated, and which Application receives the change. A green build or successful image push does not yet prove that the application is deployed and healthy on the cluster.

This lesson uses a small HTTP application packaged with BusyBox and a separate GitOps repository with Kustomize. All URLs, registries, identities, and placeholder data are illustrative and must be replaced with your actual lab environment. The CI commands use Bash on a Linux runner with Docker/Buildx; do not mix them with PowerShell syntax from an operator workstation.

## 1. Separating CI and Argo CD Responsibilities

| Component | Responsibility | Permissions Not Necessarily Required |
|---|---|---|
| Source-checking CI | Check source code, run appropriate unit/integration tests | Write access to production Kubernetes |
| Build/publish CI | Build image and push candidate to registry | Argo CD or cluster administration |
| GitOps-updating CI | Update artifact reference, render, open PR | Token to sync all Applications |
| Reviewer / review rule | Approve changes into the environment source | Image push credentials if unnecessary |
| Argo CD | Read Git, render, diff, sync, and observe resources | Permission to push images or write back to source repo |
| Deployment observation system | Confirm revision/artifact and serving signals | Permission to modify desired state just to read results |

The [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/) documentation describes the steps for building/publishing images and updating manifests. If an Application has auto-sync enabled, CI does not need to call the Argo CD API just to request a sync after every commit.

This model keeps deployment information in Git and reduces cluster credentials on build runners. However, write access to the GitOps repository still affects deployments, so you must restrict users/bots, branches, reviews, and change scope according to environment policy.

## 2. Designing the Chain of Evidence from Source to Workload

```mermaid
flowchart LR
    S[Source commit] --> T[Test source]
    T --> B[Build image once]
    B --> R[Registry: image digest]
    R --> I[Verify image by digest]
    I --> P[PR to update GitOps repo]
    P --> M[Merge desired config]
    M --> A[Argo CD render and sync]
    A --> H[Workload and serving check]
```

Record at least four identifiers:

| Identifier | Example | Why It Is Needed |
|---|---|---|
| Source SHA | Application repository commit | Know which source was built |
| Image digest | `sha256:...` | Know the exact content of the selected artifact |
| GitOps/config SHA | Commit updating the environment reference | Know which desired state was deployed |
| Argo CD operation/revision | Revision and sync timestamp | Know which execution applied the desired state |

The Source SHA and GitOps SHA usually differ. They belong to two different repositories and two different points in time. Nor does a source commit replace an image digest: rebuilding the same source can produce a different digest if dependencies, the base image, or the build environment have changed.

A CI record can capture the source SHA, build/run ID, digest-based registry reference, test report, and GitOps PR. Subsequent steps add the actual post-merge GitOps SHA and deployment result. Do not label a job that has only opened a PR as "deployed".

## 3. Choosing Repository Boundaries and Trigger Sources

The application repository holds source code, the Dockerfile, and tests. The GitOps repository holds environment configuration and the selected image reference. Example:

```text
release-probe-source/
├── Dockerfile
├── app.sh
└── index.html

gitops-config/
├── applications/release-probe-dev.yaml
├── projects/release-probe-lab.yaml
└── apps/release-probe/
    ├── base/
    │   ├── kustomization.yaml
    │   ├── deployment.yaml
    │   └── service.yaml
    └── overlays/dev/
        └── kustomization.yaml
```

Separating repositories distinguishes code changes from configuration changes and allows separate permission and review designs. Argo CD provides guidance on this separation in [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#separating-config-vs-source-code-repositories).

A monorepo can still be used if triggers, ownership, and permissions are clearly designed. Avoid feedback loops: bot updates manifest → triggers source build → bot creates a new manifest commit → continuous infinite builds. Only trigger builds when relevant source files change or on a valid build request; GitOps check jobs should only render/validate and not rebuild images by default.

PRs from untrusted sources can run unprivileged checks, but should not receive registry or GitOps push credentials just because the same repository contains a release workflow. Separate events and trust domains before granting secrets to a job.

## 4. Images Must Be Immutably Identified

A tag like `latest` or `dev` can change its contents without Git changing. For clearer traceability and rollback, record the digest in the desired state. Tags remain useful for lookup, but the digest is what identifies the published manifest/index content.

Example tag name for each build:

```text
registry.example.com/commerce/release-probe:git-<SOURCE_SHA>-<CI_RUN_ID>
```

The Run ID must distinguish executions according to your CI platform's policy. If re-runs reuse the same run ID, include an attempt number or appropriate overwrite-prevention rules. Do not assume a source SHA always corresponds to a single unique digest if the pipeline allows rebuilds.

A multi-platform image can have an index digest and separate digests for architecture-specific manifests. Choose which reference type is used for deployment/testing and explicitly document the test scope. For example, this lab is limited to `linux/amd64` on a runner supporting that architecture, which does not automatically prove other platforms work properly.

Pin dependencies and base images according to your reproducibility requirements. Attaching a source SHA to a tag does not automatically make an external base tag immutable. Carry the same selected artifact across environments instead of rebuilding separately for dev/staging/prod and treating them as the same build.

## 5. Placing Tests Before the Right Publish and Promotion Decisions

Different types of tests belong at different stages:

| Step | Check | If It Fails |
|---|---|---|
| Before release build | Source lint/unit tests and project dependency checks | Do not produce an eligible release candidate |
| During build | Compile/package and build checks | No successful artifact to publish |
| On image | Self-test, scan, or appropriate runtime checks | Do not update desired state to that image |
| On GitOps diff | Render/schema/policy, deployment target, and resource changes | Do not merge environment configuration |
| Post-deployment | Rollout/health and service smoke tests | Hold downstream promotion, handle failure per runbook |

An image can be pushed to a candidate area before container-level digest testing so that the exact artifact from the registry is tested. That does not mean the candidate is approved for deployment. If the registry stores test artifacts, a gate must block GitOps updates when tests fail, and an appropriate candidate cleanup policy must be in place.

Do not test image A and then rebuild image B to push without proving their contents are identical. If you use the build/push-once and test-by-digest approach, keep that exact digest for the GitOps PR.

SBOMs, provenance, signatures, or scan results are evidence under supply chain policies. Generating them does not by itself cause Kubernetes to reject invalid artifacts; corresponding verification/enforcement mechanisms are required if the system mandates them.

## 6. Lab Source: Small HTTP Image with Self-Test

`index.html` contains only a single line:

```text
release-probe
```

`app.sh`:

```sh
#!/bin/sh
set -eu

case "${1:-serve}" in
  --self-test)
    test -s /www/index.html
    grep -qx 'release-probe' /www/index.html
    ;;
  serve)
    exec httpd -f -p 8080 -h /www
    ;;
  *)
    echo 'Unsupported command' >&2
    exit 2
    ;;
esac
```

`Dockerfile`:

```dockerfile
FROM busybox:1.37.0
ARG SOURCE_SHA
LABEL org.opencontainers.image.revision=$SOURCE_SHA
COPY app.sh /app.sh
COPY index.html /www/index.html
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/bin/sh", "/app.sh"]
CMD ["serve"]
```

The lab uses a specific base version for ease of practice; in a real pipeline, select/pin a verified base digest according to policy. The revision label is traceability metadata, not a self-verifying attestation.

The HTTP server reads the packaged file and uses port 8080, so it does not need to run as root to bind a low port. The self-test checks static data inside the image; it is only a small demo test and does not replace business logic tests for a real service.

## 7. Building, Publishing, and Verifying the Same Digest

Assume a Linux runner with Docker Buildx, Git, and `jq`; builder/registry login is prepared via a secure CI mechanism. Do not put passwords into the Dockerfile, build ARGs, or logs. The `IMAGE_REPO` variable must not contain a tag; values must be supplied by trusted pipeline configuration.

```bash
set -euo pipefail

SOURCE_SHA=$(git rev-parse HEAD)
: "${CI_RUN_ID:?CI_RUN_ID must identify this build run}"
: "${IMAGE_REPO:?IMAGE_REPO must be configured}"

IMAGE_TAG="${IMAGE_REPO}:git-${SOURCE_SHA}-${CI_RUN_ID}"

sh -n app.sh
grep -qx 'release-probe' index.html

docker buildx build \
  --platform linux/amd64 \
  --build-arg "SOURCE_SHA=$SOURCE_SHA" \
  --tag "$IMAGE_TAG" \
  --metadata-file build-metadata.json \
  --push .

IMAGE_DIGEST=$(jq -er '."containerimage.digest"' build-metadata.json)
[[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
IMMUTABLE_REF="${IMAGE_REPO}@${IMAGE_DIGEST}"

docker pull "$IMMUTABLE_REF"
docker run --rm "$IMMUTABLE_REF" --self-test
```

The script proceeds only when commands succeed. The image is published as a candidate before the final self-test; if the test fails, the GitOps update step does not run. The test step uses the digest reference from the registry, not just a tag name or an old image remaining in the local cache.

Buildx metadata distinguishes the image digest from the config digest. The example uses `containerimage.digest`; do not mistakenly pick `containerimage.config.digest` as the deployment reference. See [Buildx metadata file](https://docs.docker.com/reference/cli/docker/buildx/build/#metadata-file).

Save `SOURCE_SHA`, `CI_RUN_ID`, `IMAGE_DIGEST`, and `IMMUTABLE_REF` as non-sensitive outputs/artifacts so the GitOps update job receives the exact values. If splitting across jobs/runners, do not assume shell variables or Docker cache automatically persist to later jobs. Pass outputs using your CI platform's artifact/job output mechanism and revalidate their format.

## 8. GitOps Repository: Deployment, Service, and Image Overlay

`apps/release-probe/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: release-probe
spec:
  replicas: 1
  selector:
    matchLabels:
      app: release-probe
  template:
    metadata:
      labels:
        app: release-probe
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: release-probe:bootstrap
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: [ALL]
```

`release-probe:bootstrap` is a logical image name for the transformer to replace; do not sync the overlay while it still points to this placeholder. The lab image only reads a file and listens on port 8080, fitting a configuration that does not write to the root filesystem. Adjust according to cluster policies and the real application when used outside the demo.

`apps/release-probe/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: release-probe
spec:
  selector:
    app: release-probe
  ports:
    - name: http
      port: 80
      targetPort: http
```

`apps/release-probe/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

Initial overlay `apps/release-probe/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
```

CI will add/update the overlay's `images` field with the verified reference. An illustrative post-edit result might look like:

```yaml
images:
  - name: release-probe
    newName: registry.example.com/commerce/release-probe
    digest: sha256:<ACTUAL_64_CHAR_HEX_DIGEST>
```

Replace with the real digest; do not apply placeholders. Kustomize supports replacing image name/tag/digest via transformers; check the rendered output to ensure the intended container receives the change. See [Kustomize images](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/images/).

Do not use unconstrained text search-and-replace across the entire repository to update images: it can accidentally change other containers, other environments, or annotations. Explicitly target the environment path and the logical image name owned by the pipeline.

## 9. Updating the GitOps Repo with a Small, Reviewable Change

Assume the update job receives `SOURCE_SHA`, `CI_RUN_ID`, and `IMMUTABLE_REF` from a successful artifact job, and has Git, the appropriate Kustomize version, and GitOps credentials via a mechanism that does not embed tokens in URLs.

Example on a runner/job with a clean working directory:

```bash
set -euo pipefail

: "${SOURCE_SHA:?SOURCE_SHA is required}"
: "${CI_RUN_ID:?CI_RUN_ID is required}"
: "${IMMUTABLE_REF:?IMMUTABLE_REF is required}"
: "${GITOPS_URL:?GITOPS_URL is required}"

[[ "$SOURCE_SHA" =~ ^[0-9a-f]{40,64}$ ]]
[[ "$CI_RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]]
[[ "$IMMUTABLE_REF" =~ @sha256:[0-9a-f]{64}$ ]]

GITOPS_DIR="$PWD/gitops-config"
git clone --branch main --single-branch "$GITOPS_URL" "$GITOPS_DIR"
cd "$GITOPS_DIR"
PROMOTION_BRANCH="ci/release-probe-${SOURCE_SHA:0:12}-${CI_RUN_ID}"
git switch -c "$PROMOTION_BRANCH"

(
  cd apps/release-probe/overlays/dev
  kustomize edit set image "release-probe=$IMMUTABLE_REF"
)

kustomize build apps/release-probe/overlays/dev > rendered-dev.yaml

if git diff --quiet -- apps/release-probe/overlays/dev/kustomization.yaml; then
  printf '%s\n' 'Desired image reference is already present'
  exit 0
fi

git diff -- apps/release-probe/overlays/dev/kustomization.yaml
git add -- apps/release-probe/overlays/dev/kustomization.yaml
git config user.name 'gitops-ci'
git config user.email 'gitops-ci@example.invalid'
git commit -m "release-probe: promote source $SOURCE_SHA"
git push -u origin "$PROMOTION_BRANCH"
```

The commit author/email identity and branch policy are examples to be adapted to your organization. The script does not auto-merge or trigger an Argo CD sync. After the branch is pushed, the CI/Git platform adapter creates or updates a PR with the right base, source SHA, image digest, test report, and environment diff.

Verify that the full digest belongs to an allowed image repository, not just that it matches the `@sha256` syntax. The immutable ref value must come from a trusted job; regex is a format check, not proof of artifact provenance or approval.

`rendered-dev.yaml` is a verification output on the runner and is not added to Git in the example. Run schema/policy checks on the output with your chosen and properly pinned tools. If the rendered output contains sensitive data, protect the corresponding artifacts/logs; do not dump the full output into public PRs by default.

The PR should modify only the file assigned to the pipeline. If there are diffs in projects, destinations, RBAC, or other environment configurations, treat them as out-of-scope changes requiring the proper review workflow.

## 10. Argo CD Consuming Desired State from Git

In the lab, the platform creates the `release-probe-dev` namespace beforehand. The cluster has permission to pull the published image; if using a private registry, configure image pull credentials through cluster mechanisms rather than copying CI push credentials into Pods.

Project `projects/release-probe-lab.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: release-probe-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/gitops-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: release-probe-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Service
    - group: ""
      kind: Pod
```

Application `applications/release-probe-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: release-probe-dev
  namespace: argocd
spec:
  project: release-probe-lab
  source:
    repoURL: https://git.example.com/platform/gitops-config.git
    targetRevision: main
    path: apps/release-probe/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: release-probe-dev
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

Substitute the appropriate repository and destination. The lab uses the local cluster; remote clusters must be registered with properly scoped credentials. Before creating the Application, ensure the overlay on `main` already has a real immutable image reference and no longer uses the `release-probe:bootstrap` placeholder.

This baseline uses auto-sync for the dev lab without auto-prune so that removing a resource does not trigger automatic deletion outside the exercise. Production may use a different model with PR approvals, sync windows, or controlled sync steps.

Once the GitOps PR is merged, the Application tracking `main` will pick up the change via your installation's refresh/poll/webhook mechanism. Webhooks can speed up response, but they do not replace the source of truth or grant different deployment permissions. Do not treat a fixed duration as a guarantee that all systems will finish syncing within that window.

## 11. Separating CI, Registry, GitOps, and Cluster Permissions

| Identity | Permissions Needed in Design | Habits to Avoid |
|---|---|---|
| Source PR check job | Read source and needed test resources | Production credentials or GitOps push |
| Trusted build/publish job | Push to assigned image repository | Organization-wide registry admin permissions |
| GitOps bot | Create branches/PRs or update repo per policy | Bypassing review / force-pushing production |
| Argo CD | Read Git/registry metadata when needed, appropriate destination rights | CI registry push tokens |
| Deployment observer | Read Application status and serving signals | Updating projects/clusters or syncing all apps |

Repository write credentials are usually granted at the repository level depending on provider capabilities; do not claim a repo-write token acts as an ACL restricted to a single YAML path. File scope must also be enforced through workflows, reviews, and appropriate protection rules.

Use short-lived credentials or workload identities when infrastructure supports them; if using static secrets, assign owners, rotation, and narrow scopes. Do not embed tokens in Git URLs, Dockerfiles, build arguments, or log lines. Do not enable shell tracing containing secrets to debug logins.

With platforms like GitHub Actions, control untrusted code, token permissions, and dependencies/actions used in workflows. If pinning actions/tools by revision, maintain an update and review process. See [Secure use](https://docs.github.com/en/actions/reference/security/secure-use).

Build/test jobs may execute code from source; treat that as an execution domain that must be classified before granting credentials. A PR modifying a test script should not automatically gain the ability to obtain promotion tokens just because tests run in the same repo.

## 12. Handling Concurrent Jobs, Retries, and Stale Candidates

Suppose commit A runs slowly, while newer commit B builds fast and has already been merged into GitOps. If job A finishes later and updates the overlay back to image A, the pipeline could unintentionally revert the environment to a stale candidate.

You must choose an explicit policy:

- Serialize promotions per application/environment.
- Or check whether the candidate still matches the source ref / promotion policy before merging.
- Or manage an ordered release queue and treat rollbacks as explicit decisions.

Do not determine chronological order by comparing SHA strings. If using commit relationships, you need the Git graph and proper source history; if using a release sequence, it must be data managed by a trusted system. Just because A has a smaller run ID or its job finished later does not determine whether A should be deployed.

When the GitOps branch has moved ahead, update the PR/base and re-run required renders/checks. Do not force-push environment branches to resolve conflicts. If changes occur after approval, re-apply review requirements according to your chosen policy.

Retries must be idempotent: if the same artifact/environment is already selected, do not generate infinite identical commits. The example script includes a file-level no-change check. However, before opening a new PR, you must also query existing PRs/candidates by source/digest/release ID; re-running a script from scratch may hit an already-existing branch or create duplicate PRs.

A successful image push followed by a PR failure means the artifact has not yet been selected for deployment—not a deployment failure requiring a cluster rollback. Retain the candidate for promotion retries or clean it up per retention policy. Do not delete an artifact referenced by another environment just because one environment's job failed.

## 13. Verifying Deployment via Revision, Image, and Serving Signals

After the GitOps merge, an authorized user or observer can verify:

```bash
argocd app get release-probe-dev --refresh
argocd app diff release-probe-dev
argocd app wait release-probe-dev --sync --health --timeout 180
kubectl --context management -n release-probe-dev rollout status \
  deployment/release-probe --timeout=180s
kubectl --context management -n release-probe-dev get deployment release-probe \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
```

These are operations for an authorized observation/operations domain, not a requirement that every build runner receive a kubeconfig. If CI must wait for deployment results, use an appropriately scoped Application-read identity in a separate observer step; auto-sync does not require granting sync permissions just to read status.

Reconcile the merged GitOps revision and expected immutable ref against the workload spec. Check running/ready Pods and the actual runtime image representation as needed; a changed spec template alone does not prove all Pods have finished rolling out.

For the HTTP lab, an operator can port-forward the Service to test the endpoint from an authorized machine:

```bash
kubectl --context management -n release-probe-dev port-forward service/release-probe 8080:80
```

In another terminal, call `http://127.0.0.1:8080/`; the expected content is `release-probe`. Port-forwarding is only a lab verification path and does not replace real production DNS/Ingress/load balancer checks.

Milestones should be reported separately:

```text
BUILT → PUSHED → IMAGE_VERIFIED → CONFIG_PR_OPENED
      → CONFIG_MERGED → SYNCED → HEALTHY → SERVICE_CHECK_PASSED
```

A wait timeout should be classified by actual observed state, not automatically treated as deployed or auto-rolled back. For real applications, health/smoke/business observability criteria must be clearly defined by owners.

## 14. Diagnosing Failures and Designing Recovery

| Failure Stage | Possible Actual State | Appropriate Action |
|---|---|---|
| Source test fails | No eligible candidate exists | Fix source/tests, do not update GitOps |
| Build fails | No successful image build | Inspect dependencies/cache/build logs appropriately |
| Push fails | Local image/build output may exist, registry lacks usable reference | Retry publish per policy, do not guess digest |
| Image self-test/scan fails | Candidate exists in registry but is ineligible | Block promotion, record evidence, handle candidate |
| GitOps render/policy fails | No valid merged config | Fix the right overlay/inputs and re-review |
| PR/push conflict | Artifact remains, desired config not updated | Update base, handle candidate ordering, do not force environment branch |
| Argo CD does not pick up config | GitOps merged but issue with source/ref/refresh/credentials | Inspect the right Application and source revision |
| ImagePullBackOff | Desired image reached cluster but pull fails | Check digest/repository, registry network, and target pull credentials |
| Pod not Ready | Image running but workload fails probes/conditions | Read events/logs and runtime configuration |
| Healthy but serving check fails | Health check does not cover the failure | Halt downstream promotion and follow runbook |

For durable rollback, update the desired image reference in the GitOps repository to a verified digest or create a forward-fix change. Retain older artifacts with sufficient retention for recovery needs; reverting Git will not recover an image already deleted by the registry.

Do not rebuild old source and claim it is the exact same old image without digest evidence. Rebuilds can differ due to base images, dependencies, or build environments. If an older artifact is needed, use the exact retained digest that remains compatible with current runtime data.

With database migrations or side effects outside Kubernetes, reverting an image does not automatically restore data. The release flow needs compatibility/recovery plans or forward fixes depending on the nature of the change.

## 15. Completing the Lab and Evaluating the CI Flow

The lab should demonstrate all of the following scenarios:

1. Source tests pass, a candidate is built/published, and a real digest is obtained.
2. Self-test against the exact registry reference succeeds before updating GitOps.
3. A small PR modifies only the dev overlay image and passes corresponding render/review checks.
4. Merging causes Argo CD to pick up the new GitOps SHA and deploy the exact immutable ref.
5. Deployment becomes Ready and the lab HTTP endpoint returns the expected content.
6. When tests fail, the pipeline does not create an eligible promotion even if a candidate was published.
7. When two candidates run concurrently, the older job does not silently overwrite the newer one outside policy.
8. Retries do not create infinite identical commits/PRs and allow tracing back to the used artifact.

Store the source SHA, digest, CI run/test report, GitOps PR/SHA, Application operation, and observation results. Do not mix credentials into evidence records.

A good design lets you swap CI tools while keeping the contract between steps intact: test the right inputs, publish clearly identified artifacts, update desired state via reviewable changes, and verify actual outcomes on the cluster. When that contract is clear, CI and Argo CD cooperate without sharing a single administrative account across the entire delivery chain.