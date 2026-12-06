# Deploying to Staging Using the Exact Verified Artifact

In a reliable CI/CD workflow, the artifact deployed to a test environment must be the exact artifact that passed verification checks. If a test job verifies an image by tag and the deploy job later pulls that tag after it has been overwritten, the test results no longer validate the running image. Similarly, rebuilding on staging can produce an artifact that differs from the binary that was tested.

This lab connects core GitLab CI/CD capabilities into a verifiable flow: build once, identify the image by digest, test the image by digest, record test evidence, deploy that exact digest to staging, and verify the actual running version. Learners complete this lab when they can trace from commit to artifact, from artifact to test result, and from test result to the staging environment deployment.

## 1. Scenario and Lab Objectives

You are tasked with deploying a web service **catalog-api** to a Kubernetes namespace dedicated to staging. The team already has a repository, GitLab project, Container Registry, and a test Kubernetes cluster.

The pipeline must satisfy these requirements:

1. Build the artifact only once for the selected commit.
2. Push the image to the GitLab Container Registry and capture the newly created image digest.
3. Verify that exact image digest using smoke tests and application checks.
4. Store both the built image reference and tested image reference as artifacts so downstream jobs can compare them.
5. Allow deployment only when both build and test succeed and both references match.
6. Deploy the image by digest to staging; never rebuild and never pull via mutable tags.
7. Verify that the Kubernetes Deployment received the expected image reference, the rollout completes, and the staging smoke test passes.
8. Record the commit, pipeline/job IDs, image digest, test evidence, and deployment record.

The scope of this lab is the staging environment. The sample pipeline does not deploy automatically to production; production requires protected environments, approvals, and a dedicated release policy.

## 2. Deployment Flow Model

~~~mermaid
flowchart TD
    A["Commit on protected default branch"] --> B["Build image once"]
    B --> C["Push image to Container Registry"]
    C --> D["Extract digest and create release manifest"]
    D --> E["Pull exact image by digest"]
    E --> F["Smoke test and application checks"]
    F --> G["Save tested-image.txt and test report"]
    G --> H{"Build reference = tested reference?"}
    H -->|No| X["Block deployment"]
    H -->|Yes| I["Deploy image digest to staging"]
    I --> J["Inspect image in Deployment"]
    J --> K["Wait for Kubernetes rollout"]
    K --> L["Staging smoke test"]
    L --> M["Save deployment evidence"]
~~~

The flow performs two confirmations:

- **Before deploy:** the image reference verified by the test job must match the reference produced by the build job.
- **After deploy:** the Kubernetes Deployment must declare the exact image reference, the rollout must complete, and the staging application must pass smoke tests.

Checking only that a pipeline is green is not enough. You must verify data across every boundary to prove the exact artifact moved forward.

## 3. Preparing the Test Repository

Sample repository structure:

~~~text
catalog-api/
├── .gitlab-ci.yml
├── Dockerfile
├── package.json
├── package-lock.json
├── src/
│   └── server.js
└── ci/
    ├── smoke-test-local.sh
    ├── smoke-test-staging.sh
    └── collect-deployment-evidence.sh
~~~

The application needs a health check endpoint, such as **GET /healthz**, returning HTTP 200 when ready. In this example, the container listens on port **8080**; the Kubernetes Deployment has a container named **catalog-api**.

Scripts inside **ci/** belong to the repository and must be reviewed like source code:

| Script | Responsibility |
|---|---|
| **smoke-test-local.sh** | Calls the app running inside the test container to check health and key endpoints. |
| **smoke-test-staging.sh** | Calls the staging URL after rollout and verifies core business flows. |
| **collect-deployment-evidence.sh** | Collects the Deployment image, rollout status, and metadata to retain. |

Never store tokens, kubeconfigs, or production data in the repository. Scripts should receive secrets exclusively through CI/CD variables or job-scoped identities.

## 4. Preparing the GitLab Project and Runners

Before creating the pipeline, verify these prerequisites:

| Component | Requirement |
|---|---|
| GitLab project | Container Registry enabled with image push/pull permissions. |
| Default branch | Protected; changes to **.gitlab-ci.yml**, Dockerfile, and deploy scripts require review. |
| Docker Runner | Supports Docker-in-Docker (DinD), TLS, and privileged configuration per organizational policy. |
| Deploy Runner | Has network access to the Kubernetes API and uses a version/digest-pinned deploy tools image. |
| Kubernetes namespace | Staging namespace and **catalog-api** Deployment already exist. |
| Image pull | Kubernetes has an imagePullSecret or workload identity with read-only registry permissions. |
| Secrets | Staging kubeconfig or identity is narrowly scoped and granted only to the staging job. |

The example below uses Docker CLI and Docker-in-Docker for building and testing. The runner must be configured properly for DinD to operate. Never enable privileged mode on runners shared with untrusted jobs; use dedicated runners or isolated executors for this workload.

For the Docker executor, the runner configuration must mount the shared DinD certificate volume, typically **/certs/client**—for example, **volumes = ["/certs/client", "/cache"]** under **[runners.docker]** in **config.toml**. Docker CLI and the DinD service should use the same organization-approved version; in critical release pipelines, pin tool images by digest to prevent tag mutation.

## 5. Configuring CI/CD Variables for Staging

Under **Settings > CI/CD > Variables**, configure the following values:

| Variable | Type | Example / Meaning | Protection |
|---|---|---|---|
| **KUBECONFIG** | File | Kubeconfig scoped specifically to the staging cluster/namespace. | Protected, environment scope **staging**. |
| **KUBE_NAMESPACE** | Variable | Namespace, e.g., **catalog-staging**. | Environment scope **staging**. |
| **STAGING_URL** | Variable | Staging application URL, e.g., **https://catalog-staging.example.net**. | Environment scope **staging**. |
| **KUBECTL_IMAGE** | Variable | Internal image containing **kubectl**, **curl**, and **jq**, pinned by digest. | Protected. |

GitLab automatically provides registry variables such as **CI_REGISTRY**, **CI_REGISTRY_IMAGE**, **CI_REGISTRY_USER**, and **CI_REGISTRY_PASSWORD** when Container Registry is enabled. Build/test jobs use the job's credentials to push or pull images. Never write those credentials into images, manifests, or logs.

**KUBECONFIG** as a file variable holds the path to a temporary file GitLab creates during the job. The deploy job uses that path via the **KUBECONFIG** environment variable. Never print the file's contents or include it in artifacts.

Scope variables appropriately. Because the deploy job declares **environment: name: staging**, GitLab applies variables scoped to the **staging** environment. Protected variables are supplied only on matching protected refs; therefore, the default branch used for deployment must be protected.

## 6. Complete Pipeline

The example below illustrates a pipeline running on a protected default branch. Adjust ports, endpoints, Deployment names, and deployment tools to match your application.

~~~yaml
stages:
  - build
  - verify
  - staging

build_image:
  stage: build
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  before_script:
    - apk add --no-cache jq
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker buildx create --name ci-builder --driver docker-container --use
    - docker buildx inspect --bootstrap
    - docker buildx build --push --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" --metadata-file build-metadata.json .
    - IMAGE_DIGEST="$(jq -er '."containerimage.digest"' build-metadata.json)"
    - case "$IMAGE_DIGEST" in sha256:*) ;; *) echo "Invalid image digest"; exit 1 ;; esac
    - IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - printf '%s\n' "$IMAGE_REF" > image-reference.txt
    - jq -n --arg project "$CI_PROJECT_PATH" --arg commit "$CI_COMMIT_SHA" --arg ref "$CI_COMMIT_REF_NAME" --arg pipeline "$CI_PIPELINE_ID" --arg job "$CI_JOB_ID" --arg image "$IMAGE_REF" '{project:$project,source_commit:$commit,source_ref:$ref,pipeline_id:$pipeline,build_job_id:$job,image:$image}' > release-manifest.json
  artifacts:
    paths:
      - image-reference.txt
      - build-metadata.json
      - release-manifest.json
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'

test_image:
  stage: verify
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  needs:
    - job: build_image
      artifacts: true
  before_script:
    - apk add --no-cache curl
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - test -n "$IMAGE_REF"
    - docker pull "$IMAGE_REF"
    - docker run --detach --name catalog-api-under-test --publish 18080:8080 "$IMAGE_REF"
    - |
      READY=0
      for attempt in $(seq 1 30); do
        if curl --fail --silent http://docker:18080/healthz; then
          READY=1
          break
        fi
        sleep 2
      done
      if [ "$READY" -ne 1 ]; then
        docker logs catalog-api-under-test
        exit 1
      fi
    - ./ci/smoke-test-local.sh http://docker:18080
    - printf '%s\n' "$IMAGE_REF" > tested-image.txt
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" > test-evidence.env
    - printf 'TEST_PIPELINE_ID=%s\n' "$CI_PIPELINE_ID" >> test-evidence.env
    - printf 'TEST_JOB_ID=%s\n' "$CI_JOB_ID" >> test-evidence.env
  after_script:
    - docker rm --force catalog-api-under-test || true
  artifacts:
    when: always
    paths:
      - tested-image.txt
      - test-evidence.env
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'

deploy_staging:
  stage: staging
  image: "$KUBECTL_IMAGE"
  needs:
    - job: build_image
      artifacts: true
    - job: test_image
      artifacts: true
  environment:
    name: staging
    deployment_tier: staging
    url: "$STAGING_URL"
  resource_group: staging
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - TESTED_REF="$(cat tested-image.txt)"
    - test -n "$IMAGE_REF"
    - test "$IMAGE_REF" = "$TESTED_REF"
    - jq -e --arg commit "$CI_COMMIT_SHA" --arg image "$IMAGE_REF" '.source_commit == $commit and .image == $image' release-manifest.json
    - kubectl config current-context
    - kubectl set image deployment/catalog-api catalog-api="$IMAGE_REF" --namespace "$KUBE_NAMESPACE"
    - kubectl rollout status deployment/catalog-api --namespace "$KUBE_NAMESPACE" --timeout=180s
    - DEPLOYED_IMAGE="$(kubectl get deployment catalog-api --namespace "$KUBE_NAMESPACE" -o jsonpath='{.spec.template.spec.containers[?(@.name=="catalog-api")].image}')"
    - test "$DEPLOYED_IMAGE" = "$IMAGE_REF"
    - ./ci/smoke-test-staging.sh "$STAGING_URL"
    - printf 'IMAGE_REF=%s\n' "$IMAGE_REF" > staging-deployment-evidence.txt
    - printf 'DEPLOYED_IMAGE=%s\n' "$DEPLOYED_IMAGE" >> staging-deployment-evidence.txt
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" >> staging-deployment-evidence.txt
    - printf 'PIPELINE_ID=%s\n' "$CI_PIPELINE_ID" >> staging-deployment-evidence.txt
    - printf 'DEPLOY_JOB_ID=%s\n' "$CI_JOB_ID" >> staging-deployment-evidence.txt
  artifacts:
    when: always
    paths:
      - staging-deployment-evidence.txt
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

The commands in this example serve as a lab skeleton; adapt them to your repository's Dockerfile, application ports, Deployment, and scripts. The deploy tools image is passed via **KUBECTL_IMAGE** and should be a vetted internal image pinned by digest with **kubectl**, **curl**, and **jq** preinstalled.

## 7. Understanding Each Job and Artifact Flow

### 7.1. `build_image`: Producing the Artifact and Extracting the Digest

The build job:

1. Logs into Container Registry using the job's credentials.
2. Creates a Buildx builder.
3. Builds the image and pushes it with a commit SHA tag.
4. Reads the digest from the Buildx-generated metadata.
5. Constructs an immutable reference formatted as **registry/project/image@sha256:...**.
6. Generates a release manifest containing project, commit, ref, pipeline ID, job ID, and image reference.

The commit SHA tag helps locate the image in the registry, but tags can still be overwritten if registry permissions and policies allow it. The digest is the content identifier used in all subsequent steps.

### 7.2. `test_image`: Verifying the Exact Digest

The test job receives **image-reference.txt** from the build job via **needs:artifacts**. It pulls the image by digest, runs the container in the runner's test environment, calls the health endpoint, and runs the smoke test script.

Once tests pass, the job writes the exact tested reference to **tested-image.txt**. This file serves as input evidence for the deploy job. If tests fail, the job does not produce passing evidence, and the deploy job is blocked by the failed dependency.

### 7.3. `deploy_staging`: Cross-Checking Before Deploying

The deploy job downloads artifacts from both build and test:

- **image-reference.txt** produced by the build job.
- **tested-image.txt** produced by the test job.
- **release-manifest.json** describing the source and build.

The job compares both references before calling Kubernetes. If they differ or either file is missing, the **test** command exits non-zero and halts deployment. This acts as a direct control gate enforcing "deploy the exact verified artifact."

The job then uses **kubectl set image** to update the Deployment, waits for the rollout, reads the image reference back from the pod template, and runs smoke tests against the staging URL.

## 8. Why Verify the Manifest Too?

**tested-image.txt** proves which reference the test job exercised; the release manifest links the image to the source commit and pipeline that built it. The deploy job checks:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
TESTED_REF="$(cat tested-image.txt)"

test "$IMAGE_REF" = "$TESTED_REF"
jq -e --arg commit "$CI_COMMIT_SHA" --arg image "$IMAGE_REF" \
  '.source_commit == $commit and .image == $image' release-manifest.json
~~~

The first check compares the built and tested references for exact equality. The second requires the manifest's `source_commit` to match the current commit and `image` to match the built reference. You can also verify project, pipeline ID, and build job ID if your workflow requires full verification.

Never parse a manifest by running **source** on a JSON file as a shell script. Always use a JSON parser to avoid executing input data as commands.

## 9. Configuring Kubernetes to Pull the Exact Image

The deploy job can update the Deployment by digest, but Kubernetes nodes need permission to pull images from the GitLab Container Registry.

Two common approaches:

- Create a Kubernetes `imagePullSecret` using a Deploy Token scoped strictly to **read_registry**, then attach it to the staging namespace's ServiceAccount or Pod template.
- Use a cluster-supported workload identity/credential provider to issue short-lived registry read access.

Never use a job's **CI_REGISTRY_PASSWORD** as a long-lived `imagePullSecret`. That credential is meant for the current job and should not be persisted into the cluster. Image pull credentials must have least-privilege read access and be managed under Kubernetes policies.

Pod templates must reference `imagePullSecrets` if the cluster does not use a credential provider:

~~~yaml
spec:
  template:
    spec:
      imagePullSecrets:
        - name: gitlab-registry-read
      containers:
        - name: catalog-api
          image: registry.example.com/group/catalog-api@sha256:...
          ports:
            - name: http
              containerPort: 8080
~~~

The staging namespace should have a dedicated ServiceAccount and permissions. The CI kubeconfig should only be permitted to update Deployments within the staging namespace; do not grant `cluster-admin` if the job only needs to update container images and inspect rollout status.

## 10. Verifying the Actual Image in Kubernetes

After running **kubectl set image**, check both the Deployment specification and rollout status:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"

kubectl rollout status deployment/catalog-api \
  --namespace "$KUBE_NAMESPACE" \
  --timeout=180s

DEPLOYED_IMAGE="$(kubectl get deployment catalog-api \
  --namespace "$KUBE_NAMESPACE" \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="catalog-api")].image}')"

test "$DEPLOYED_IMAGE" = "$IMAGE_REF"
~~~

Comparing the image in the Deployment spec confirms Kubernetes received the exact reference requested by the pipeline. **kubectl rollout status** confirms the rollout completed under Kubernetes readiness rules.

You can also inspect the actual image ID on running Pods:

~~~sh
kubectl get pods \
  --namespace "$KUBE_NAMESPACE" \
  -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[?(@.name=="catalog-api")].imageID}{"\n"}{end}'
~~~

For single-architecture images, `imageID` can typically be matched against the pulled digest. For multi-architecture images (manifest list/index), the container runtime may report the platform-specific manifest digest rather than the index digest specified in the image reference. In that case, check the Deployment spec against the index digest and cross-check the corresponding child manifest; do not misdiagnose two digests at different manifest levels as a mismatched image.

## 11. Post-Deployment Smoke Tests

Staging smoke tests confirm the artifact works in the target environment. At a minimum, verify:

- DNS and TLS for the staging URL work properly.
- The health endpoint returns a successful status.
- A primary business endpoint returns properly structured data.
- The application connects to required dependencies such as databases or queues.
- The version or build metadata exposed by the application matches the expected commit, if supported.

Example script:

~~~sh
#!/bin/sh
set -eu

BASE_URL="$1"
test -n "$BASE_URL"

curl --fail --silent --show-error "$BASE_URL/healthz"
curl --fail --silent --show-error "$BASE_URL/api/catalog"
~~~

This is only a minimal smoke test. In real applications, check response schemas, status codes, key business fields, and access controls. Never put sensitive data into test requests.

If staging requires authentication, use a least-privilege test account and staging-specific secrets. Never use administrative accounts or real customer data.

## 12. Evidence to Retain After the Pipeline

Once staging deployment finishes, a reviewer should be able to answer: which commit built the image, which digest was tested, which test job produced the evidence, and which deployment is running that digest.

| Evidence | Source | What to Confirm |
|---|---|---|
| Source commit and ref | Pipeline metadata, release manifest | Reviewed commit on the protected default branch. |
| Image digest | **build-metadata.json**, **image-reference.txt** | Digest returned by Buildx after pushing. |
| Test reference | **tested-image.txt** | Matches the image reference from build verbatim. |
| Test result | Job log, test report | Smoke test and application checks passed. |
| Release manifest | **release-manifest.json** | Commit, project, pipeline, job, and image reference belong to one build. |
| Deployment image | Kubernetes Deployment spec | Digest-based image reference that was tested. |
| Rollout result | **kubectl rollout status** and job log | Kubernetes completed the rollout. |
| Staging smoke test | Test log and deployment job | Staging URL responds properly. |
| Deployment record | GitLab Environments | GitLab recorded a deployment to the **staging** environment. |

Keep artifacts long enough for review and investigation. For workflows needing long-term release storage, store manifests in the Package Registry or a release store; 30-day job artifacts are illustrative only.

## 13. Fault Injection Tests to Prove Control Gates Work

An integration lab should verify both happy paths and failure paths. In a sandbox project, run:

### Test A: Failing Test

1. Edit **smoke-test-local.sh** to check a nonexistent endpoint.
2. Trigger a new pipeline.
3. Confirm **test_image** fails.
4. Confirm **deploy_staging** does not run because **needs** depends on the test job.
5. Restore the script and re-run.

### Test B: Mismatched Image Reference

1. In a test project, modify **tested-image.txt** to a different reference after the test job generates its artifact (lab environment only).
2. Run or simulate the comparison step in the deploy job.
3. Confirm **test "$IMAGE_REF" = "$TESTED_REF"** fails.
4. Confirm no **kubectl set image** command is executed.

### Test C: Failed Kubernetes Rollout

1. Deploy a test image that fails to start or intentionally misconfigure the readiness probe in a lab namespace.
2. Confirm **kubectl rollout status** times out or exits with an error.
3. Inspect Pod events and container logs to diagnose the cause.
4. Restore the Deployment and re-run with a valid image digest.

### Test D: Failed Staging Smoke Test

1. Deploy an image whose health endpoint passes while a business endpoint errors in a lab namespace.
2. Confirm the rollout succeeds while the smoke test causes the deployment job to fail.
3. Record the deployment record and failure evidence.
4. Re-deploy a previously verified stable digest.

These tests demonstrate that build, test, and deploy act as independent gates. A passing rollout does not replace smoke tests, and matching image references do not guarantee proper runtime configuration.

## 14. Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Docker job cannot reach daemon | DinD service not ready, wrong **DOCKER_HOST**, TLS, or unsupported runner setup. | Check **docker** alias, port 2376, cert paths, and runner config. |
| Build push rejected | Registry not enabled, job lacks permissions, or invalid login. | Check registry variables, job credentials, and push rights. |
| Failed to extract digest | Metadata file not created or **containerimage.digest** field missing. | Check Buildx output, CLI version, and metadata contents; halt pipeline if digest is empty. |
| Test job cannot pull image | Missing registry login or malformed image reference. | Log in with appropriate read credentials and confirm digest exists in registry. |
| Test job runs tag instead of digest | Script used commit tag instead of **image-reference.txt**. | Pull and run images strictly via **repository@sha256:...**. |
| Deploy job missing artifacts | **needs** omits build/test job or **artifacts: true** is disabled. | Declare dependencies and download artifacts from both jobs. |
| References do not match | Test job verified a different image, artifact was overwritten, or reference written incorrectly. | Block deploy; inspect build metadata, test logs, and artifacts before launching a new pipeline. |
| Kubernetes reports ImagePullBackOff | Namespace lacks `imagePullSecret`, expired token, or missing **read_registry**. | Check ServiceAccount, `imagePullSecret`, registry path, and pull permissions. |
| Kubeconfig missing in job | Variable is not File type, wrong environment scope, or protected ref condition unmet. | Check variable type, **staging** scope, protected branch, and pipeline runner permissions. |
| **kubectl set image** cannot find Deployment | Wrong namespace, Deployment name, or container name. | Inspect Deployment and Pod template before updating. |
| Deployment spec correct but Pods not ready | Application crash, bad readiness probe, missing config/secret, or broken dependency. | Inspect rollout status, Pod events, logs, and runtime configuration. |
| Image ID differs from manifest digest | Runtime reports child manifest digest of a multi-arch image. | Compare Deployment spec against index digest and verify child manifest for node architecture. |
| Rollout green but smoke test fails | App starts but business workflow or dependency fails. | Check URL, TLS, DNS, database, service dependencies, and test responses. |
| Concurrent staging deploys | Multiple pipelines updating the namespace simultaneously. | Add **resource_group: staging** and verify deployment ordering. |

When investigating, record the pipeline ID, build/test/deploy job IDs, commit SHA, image digest, namespace, and timestamp. Never put registry passwords or kubeconfigs into logs or tickets.

## 15. Completion Criteria

The lab is complete when all of the following evidence is collected:

- [ ] Pipeline builds the image once and pushes it to Container Registry.
- [ ] Build job produces the image digest and release manifest.
- [ ] Test job pulls the image by digest without falling back to tags.
- [ ] Test job completes smoke tests and writes **tested-image.txt**.
- [ ] Deploy job downloads artifacts from both build and test.
- [ ] Deploy job blocks when **image-reference.txt** and **tested-image.txt** differ.
- [ ] Deploy job runs only on the protected default branch.
- [ ] Kubernetes receives the exact digest-based image reference.
- [ ] Rollout completes in the staging namespace.
- [ ] Staging smoke tests pass.
- [ ] GitLab records a deployment for the **staging** environment.
- [ ] Full traceability from source commit, pipeline/job IDs, digest, test evidence, and deployment record.
- [ ] No secrets in the repository, images, manifests, or artifacts.

## 16. Extending Beyond This Lab

Once the staging flow is stable, you can extend it by:

- Generating an SBOM from the built image digest and storing the report alongside the release manifest.
- Signing images and provenance with Cosign; verifying signer identity before deploying.
- Adding dependency/container scanning and release policy gates.
- Using protected environments and deployment approvals for production.
- Promoting the exact same digest from staging to production without rebuilding.
- Using **resource_group** and "Prevent outdated deployment jobs" to prevent older releases from overwriting newer ones.
- Storing manifests and artifacts in the Package Registry for long-term audit/rollback.
- Adding health monitoring and progressive rollouts beyond staging.

Additional controls do not replace the core check: the deployed image must share the exact digest of the image that was verified.

## References

- [GitLab Docs: Container Registry](https://docs.gitlab.com/user/packages/container_registry/)
- [GitLab Docs: CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Docker-in-Docker](https://docs.gitlab.com/ci/docker/using_docker_build/)
- [GitLab Docs: Environments and deployments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [Docker Docs: Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Kubernetes Docs: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes Docs: Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/)
