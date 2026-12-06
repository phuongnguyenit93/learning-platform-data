# Packaging Two Versions and Reconciling Identity Across Environments

A reliable release process must answer two questions: **which exact artifact is running** and **is that artifact the exact same build tested in the previous environment**. Version names or image tags help humans recognize releases, but tags can be moved. If a pipeline rebuilds an image when moving from staging to production, the two environments may run different contents even while displaying the same `1.1.0` tag.

This lab builds two versions of the same application, packages them into two separate artifacts, records digests and provenance evidence, deploys them to staging, and reconciles identity before promotion. Learners will deploy the exact tested artifact to production while managing environment-specific configuration separately. Finally, learners compile a release record to prove the version, digest, source commit, configuration, and runtime state in each environment.

The lab uses container images and Kubernetes as examples. These can be replaced with packages, VM images, or other deployment platforms as long as the principles of immutable identity and release traceability are preserved.

## 1. Practice Objectives

After completion, learners will be able to:

- Create two application versions with different source revisions.
- Build and publish two separate images to a registry.
- Distinguish between version tags and immutable digests.
- Attach source revision and build metadata to artifacts.
- Collect SBOM, signatures, and provenance according to toolchain capabilities.
- Deploy an artifact to staging and verify the exact running digest.
- Promote the exact tested artifact to production without rebuilding.
- Keep environment configuration separate from the artifact.
- Reconcile release identity across source, registry, pipeline, and runtime.
- Record evidence and handle mismatches in tags, digests, or runtime identity.

## 2. Scenario and Requirements

A development team maintains the `catalog-api` service. The team needs to release two versions:

- **1.0.0:** baseline version, providing health and version info endpoints.
- **1.1.0:** adds a `releaseNote` field to the info endpoint and updates response logic.

Both versions must be packaged separately. Both are tested in staging. After selecting version 1.1.0 for release, the exact same digest verified in staging must be deployed in production.

Requirements:

1. Do not use tags as the sole proof of artifact identity.
2. Do not rebuild images when promoting from staging to production.
3. Staging and production configurations may differ, but must not alter the artifact.
4. The release record must link source commit, pipeline run, artifact digest, and environment.
5. Promote only when tests and guardrails pass.
6. If identity does not match, halt promotion and investigate.

In this lab, registry names, clusters, namespaces, and credentials are placeholder values. Use an authorized test registry and environment; do not use real production without corresponding approvals and operational procedures.

## 3. Practice Flow Diagram

~~~mermaid
flowchart TD
    A["Source v1.0.0 / commit A"] --> B["Build image v1.0.0"]
    C["Source v1.1.0 / commit B"] --> D["Build image v1.1.0"]
    B --> E["Registry: digest D1"]
    D --> F["Registry: digest D2"]
    E --> G["Verify metadata, SBOM and signature"]
    F --> G
    G --> H["Deploy candidates to staging"]
    H --> I["Smoke tests and observation"]
    I --> J{"Select release"}
    J -- "1.1.0 passes" --> K["Freeze digest D2"]
    K --> L["Deploy same digest D2 to production"]
    L --> M["Verify runtime image identity"]
    M --> N["Release record and evidence"]
~~~

Each version has its own digest. Upon promotion, the selected digest must remain unchanged. ConfigMaps, secret references, replica counts, ingress, and policies may differ between staging and production, but these differences must be recorded separately.

## 4. Preparing Workspace and Identifiers

Choose consistent values for the lab. Example:

~~~bash
export APP_NAME=catalog-api
export REGISTRY=registry.example.com/team
export IMAGE_REPO=$REGISTRY/$APP_NAME
export NAMESPACE=release-lab
~~~

The values above are illustrative. Replace `registry.example.com/team` with your assigned registry and verify push/pull permissions before building.

Create a release identity table to record information throughout the lab:

| Field | Version 1.0.0 | Version 1.1.0 |
|---|---|---|
| Source commit | commit A | commit B |
| Pipeline run | run A | run B |
| Image tag | 1.0.0 | 1.1.0 |
| Image digest | D1 | D2 |
| SBOM reference | SBOM A | SBOM B |
| Provenance | attestation A | attestation B |
| Staging result | pending | pending |
| Production result | not promoted | not promoted |

Do not fill fake digests into the final release record. Record actual values returned by the registry/build system. If tools do not yet provide provenance or signatures, explicitly note the unavailable status rather than marking them as passed.

## 5. Creating Source for Version 1.0.0

Create a small application with health and metadata endpoints. Node.js example:

~~~javascript
const http = require("node:http");

const version = process.env.APP_VERSION || "unknown";
const port = Number(process.env.PORT || 8080);

const server = http.createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ status: "ok" }));
    return;
  }

  if (req.url === "/version") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({
      service: "catalog-api",
      version
    }));
    return;
  }

  res.writeHead(404);
  res.end();
});

server.listen(port, "0.0.0.0");
~~~

Create a minimal package manifest with a start command matching the chosen Node.js runtime. Commit the source as revision A and attach source tag `v1.0.0` per repository procedures.

Record the full commit SHA. A Git tag is a convenient label, whereas the commit SHA is the specific source revision identifier. If the tag is moved, the SHA still identifies the commit content that was built.

## 6. Creating Source for Version 1.1.0

Create the next revision, adding the `releaseNote` field to the `/version` endpoint:

~~~javascript
if (req.url === "/version") {
  res.writeHead(200, { "content-type": "application/json" });
  res.end(JSON.stringify({
    service: "catalog-api",
    version,
    releaseNote: "Adds release metadata"
  }));
  return;
}
~~~

In a real application, this code belongs in the corresponding handler replacing the previous version's handler. Commit the change as revision B and attach source tag `v1.1.0`.

Verify the two revisions differ:

~~~bash
git rev-parse v1.0.0^{commit}
git rev-parse v1.1.0^{commit}
git log --oneline -2
~~~

Both commits must be stored in the release record. Do not build both versions from the same uncommitted working tree or from a branch that might continue changing while the pipeline runs.

## 7. Packaging the Artifact with Dockerfile

A simple Dockerfile can be shared across both source revisions:

~~~dockerfile
FROM node:22-alpine

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev

COPY . .
ARG APP_VERSION
ENV APP_VERSION=$APP_VERSION
ENV PORT=8080

LABEL org.opencontainers.image.title="catalog-api"
LABEL org.opencontainers.image.version=$APP_VERSION

EXPOSE 8080
USER node

CMD ["node", "server.js"]
~~~

Ensure `package-lock.json` is committed so dependencies are installed from the lockfile. In real systems, pin the base image by digest and apply controlled base image update policies. The Node.js version in the example should be replaced with an organization-supported runtime.

The `APP_VERSION` build argument is solely for recording version metadata in the artifact. Do not put production endpoints, secrets, tokens, or environment-specific configuration into the image.

## 8. Building and Publishing Two Versions

Build/push version 1.0.0 from source revision A:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=1.0.0 \
  --label org.opencontainers.image.revision=<COMMIT_A> \
  -t $IMAGE_REPO:1.0.0 \
  --push .
~~~

Build/push version 1.1.0 from source revision B:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=1.1.0 \
  --label org.opencontainers.image.revision=<COMMIT_B> \
  -t $IMAGE_REPO:1.1.0 \
  --push .
~~~

Replace `<COMMIT_A>` and `<COMMIT_B>` with actual commit SHAs. Perform each build from a clean checkout of the exact revision. If the pipeline uses a different build context, record the context and toolchain.

Do not assume two tags are reusable or automatically immutable. A registry may allow tags to be overwritten. After pushing, retrieve the digest from the registry and save it to the release record.

Example using `crane`:

~~~bash
crane digest $IMAGE_REPO:1.0.0
crane digest $IMAGE_REPO:1.1.0
~~~

Or use the corresponding inspect command of your registry client. The output typically takes the form `sha256:...`. The returned digest is the content identifier distributed by the registry. For multi-architecture image indexes, distinguish between the manifest index digest and the platform-specific manifest digest; use the same digest type when reconciling.

## 9. Verifying Artifacts and Provenance Evidence

For each image, collect the evidence supported by your pipeline:

- Digest from the registry.
- OCI labels including name, version, and source revision.
- SBOM tied to the digest.
- Vulnerability scan and policy evaluation results.
- Provenance/attestation describing source, builder, and build parameters.
- Artifact signature and signing identity.
- Pipeline run ID, build timestamp, and builder identity.

The SBOM must correspond to the exact artifact digest. Do not attach an old tag's SBOM to a new image simply because the tag matches. Provenance must link to the exact source commit and a trusted builder. Valid signatures must be checked against the organization's trust policy.

If using a signing tool like Cosign, verification commands depend on how the organization configures keyless identity or key-based signing. Use official registry and CI policies; do not bypass verification errors just to finish the lab. When no signing workflow exists, clearly note the missing evidence and do not claim the artifact is signed.

## 10. Creating a Digest-Pinned Release Manifest

After verification, create a release descriptor for each version. Example:

~~~yaml
service: catalog-api
release: 1.1.0
source:
  commit: "<COMMIT_B>"
  repository: "https://example.invalid/team/catalog-api"
artifact:
  image: "registry.example.com/team/catalog-api"
  tag: "1.1.0"
  digest: "sha256:<DIGEST_B>"
build:
  pipeline_run: "<PIPELINE_RUN_B>"
  sbom: "<SBOM_REFERENCE_B>"
  provenance: "<PROVENANCE_REFERENCE_B>"
~~~

This is an illustrative structure. Use actual digests and real artifact paths in the release record. The deployment manifest should reference:

~~~yaml
image: registry.example.com/team/catalog-api@sha256:<DIGEST_B>
~~~

The tag can still be recorded in metadata for readability, but the deployed image field should be pinned by digest. If the digest in the release descriptor differs from the digest retrieved from the registry, halt the process and investigate before deploying.

## 11. Separating Configuration from the Artifact

Staging and production typically require different configurations. For instance, dependency endpoints, replica counts, resource requests, and feature flags may vary. These values should be managed in environment configuration or a secret manager.

Staging ConfigMap example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api-config
  namespace: release-lab
data:
  APP_ENV: staging
  CATALOG_BACKEND_URL: http://catalog-backend.staging.svc
~~~

Production configuration requires its own resources and namespace, along with production backend endpoints. Secrets are referenced from a secret manager or securely managed Kubernetes Secrets; do not put secret values into sample manifests or unencrypted Git.

Do not pass endpoints or secrets into build arguments to create separate images per environment. Doing so makes staging and production artifacts different and prevents proving promotion of the exact same binary. Runtime configuration must be versioned separately so it can be reconciled independently.

## 12. Deploying Version 1.0.0 to Staging

Create the test namespace and apply the appropriate ConfigMap, Deployment, and Service. Deployment excerpt example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: release-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/catalog-api@sha256:<DIGEST_A>
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: catalog-api-config
          readinessProbe:
            httpGet:
              path: /health
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
~~~

Replace `<DIGEST_A>` with the actual digest of version 1.0.0. Check namespace and context before applying:

~~~bash
kubectl config current-context
kubectl get namespace release-lab
kubectl apply -f staging-config.yaml
kubectl apply -f deployment-v1.yaml
kubectl rollout status deployment/catalog-api -n release-lab --timeout=5m
~~~

After rollout, call `/health` and `/version` via the staging access path. The output should reflect version 1.0.0. Record timestamp, deployment revision, Pod image, and smoke test results.

## 13. Verifying Version 1.0.0 Identity at Runtime

Check the image declared on the Deployment:

~~~bash
kubectl get deployment catalog-api -n release-lab \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="app")].image}'
~~~

Check the `imageID` reported by the runtime for Pods:

~~~bash
kubectl get pods -n release-lab -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

Reconcile the image digest against the release descriptor. Some runtimes display `imageID` with prefixes or platform-specific digests; normalize and understand which digest type you are comparing. Do not rely solely on tags or the version response from the application, as application metadata can be wrong while the actual image differs.

Record:
- Release ID and source commit.
- Registry image digest.
- Deployment image reference.
- Pod `imageID`.
- Runtime version response.
- Staging config revision.
- Smoke test and rollout results.

## 14. Deploying and Verifying Version 1.1.0 in Staging

Update the staging manifest to digest D2 recorded for 1.1.0. Keep staging configuration and namespace unchanged so version comparison is not confounded with environment changes.

~~~bash
kubectl apply -f deployment-v2.yaml
kubectl rollout status deployment/catalog-api -n release-lab --timeout=5m
kubectl get deployment catalog-api -n release-lab -o wide
~~~

Run checks:
- `/health` returns healthy status.
- `/version` returns version 1.1.0 and the `releaseNote` field.
- Pods are running the exact digest D2.
- Ready replicas meet requirements.
- Error rate, latency, and restarts stay within guardrails.
- No abnormal errors appear in logs or events.

Compare v1 and v2 under the same test conditions. If v2 fails, keep the release record and evidence and do not promote. If fixes are needed, create a new source commit and artifact; do not overwrite an already-tested digest.

## 15. Selecting a Version for Promotion

Once both versions have been packaged and evaluated, the change owner selects a candidate. The decision must record:

- Selected version.
- Corresponding source commit.
- Pipeline run.
- Digest tested in staging.
- Test and observation results.
- Config revision used.
- Confirmer and timestamp.

In this example, version 1.1.0 with digest D2 is selected. From this point on, the release descriptor is frozen for promotion. If source, build, image, or build parameters change, it becomes a different artifact and must be re-tested.

Do not promote based solely on the `1.1.0` tag. Retrieve the digest from the verified release record and verify it still exists in the registry.

## 16. Promoting the Same Digest to Production

Deploy to production using the exact digest D2 that ran in staging. Do not rerun the build command for production. Production manifest example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/catalog-api@sha256:<DIGEST_B>
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: catalog-api-config
~~~

Production configuration is managed separately in its respective namespace and configuration source. Before applying, verify target context, namespace, digest, and approval per organizational procedures.

~~~bash
kubectl config current-context
kubectl apply -f production-config.yaml
kubectl apply -f deployment-production.yaml
kubectl rollout status deployment/catalog-api -n production --timeout=10m
~~~

After rollout, check the Deployment image reference and Pod `imageID`. The runtime digest must correspond to D2. If different, halt further promotion and investigate tag resolution, registry mirrors, multi-architecture manifests, or unplanned changes.

## 17. Reconciling Identity Across Environments

The reconciliation table must separate artifact identity from configuration and runtime state:

| Attribute | Staging | Production | Expectation |
|---|---|---|---|
| Release | 1.1.0 | 1.1.0 | Identical |
| Source commit | commit B | commit B | Identical |
| Pipeline build run | run B | run B | Same build source |
| Artifact digest | D2 | D2 | Identical |
| Config revision | staging config | production config | May differ |
| Namespace/cluster | staging | production | Differs by environment |
| Replica count | 2 | 4 | Per capacity/policy |
| Runtime imageID | D2 | D2 | Same artifact content |
| Verification | staging tests | production smoke/health | Passed per gate |

What matters is **identical artifact identity while environment configuration may differ**. If digests differ, determine why before accepting. If configs differ, verify the differences are within the approved scope.

With registry mirrors or cross-registry copies, digests may change if manifest content is converted or repackaged. If that occurs, inspect layer contents, platform manifests, and provenance per procedures; do not assume two different digests represent the same artifact.

## 18. Handling Tag and Digest Mismatches

Suppose tag `1.1.0` in the registry is overwritten after staging was tested. If production pulls by tag, production could receive a new image even though the tag name is unchanged.

Handling procedure:
1. Halt promotion.
2. Record the digest running in staging.
3. Retrieve the tag's current digest from the registry.
4. Compare with the release descriptor and registry audit logs.
5. Check who or which pipeline pushed/moved the tag.
6. Quarantine unknown-origin artifacts if needed.
7. Restore the tag only per policy; do not use tags as deployment identifiers.
8. Deploy using the verified digest, if the artifact remains trusted.
9. Record an incident/change record and update registry policies to restrict overwrites.

If staging and production digests differ, do not mark the release identical simply because `/version` returns the same string. An application might report its version from an environment variable or mispackaged metadata. The digest is proof of artifact content; the runtime response is a supplementary check.

## 19. Comparing Configuration Between Staging and Production

The same image can behave differently due to configuration. Therefore, when comparing environments, document intentional differences:

- Environment name and dependency endpoints.
- Resource requests/limits and replica count.
- Feature flags and rollout cohorts.
- Timeouts, retries, and connection pools.
- Ingress, DNS, TLS, and network policies.
- Secret references/versions, without recording secret values.
- Autoscaling, disruption budgets, and scheduling policies.

Use config diffs or rendered manifests to inspect differences. Distinguish between:
- Expected environment-specific differences.
- Differences caused by drift or manual edits.
- Differences that could alter business behavior.
- Differences prohibited by policy.

Staging and production do not need identical configurations. Ensure differences are known, reviewed, and do not invalidate test results. For example, if staging uses a mock payment provider, smoke tests do not prove production payment integration works; appropriate safe-transaction checks are needed in production.

## 20. Checking Runtime and Behavior After Promotion

After production rollout completes, verify across multiple layers:

1. Deployment observed the correct generation/revision.
2. All replicas per policy are Ready/Available.
3. Image reference and Pod `imageID` correspond to digest D2.
4. The `/version` endpoint reflects version 1.1.0.
5. Health checks and smoke tests through the real access path pass.
6. Error rate, latency, and saturation stay within guardrails.
7. Dependencies and background workers are functioning.
8. No abnormal restarts, queue lag, or business errors occur.
9. Release record saves the config revision and actual timestamp.
10. On-call knows the release is under observation and how to stop/expand it.

Do not treat `rollout completed` as sufficient proof of business success. For changes affecting data or transactions, add business checks and reconciliation at appropriate intervals.

## 21. Rollback in the Lab

If version 1.1.0 encounters errors in staging, you can redeploy digest D1 of version 1.0.0 to test the rollback mechanism. However, before rolling back, verify that version 1.0.0 is compatible with the current schema, data, messages, and configuration.

In this simple lab without breaking migrations, rollback can simply revert the image reference to D1:

~~~yaml
image: registry.example.com/team/catalog-api@sha256:<DIGEST_A>
~~~

Then monitor the rollout and verify runtime `imageID` corresponds to D1. Do not rely on `kubectl rollout undo` as the sole proof of identity; inspect the actual image after rollback.

If a release includes migrations, side effects, or contract changes, compatibility must be evaluated first. When rollback is unsafe, use a forward-fix or disable features per plan. Do not put an old version into production merely because it has a lower tag.

## 22. Creating the Final Release Record

Write a record traceable from source to runtime. Example:

~~~yaml
release_id: catalog-api-1.1.0
service: catalog-api
source:
  repository: team/catalog-api
  commit: "<COMMIT_B>"
build:
  pipeline_run: "<PIPELINE_RUN_B>"
  builder_identity: "<BUILDER_IDENTITY>"
artifact:
  image: registry.example.com/team/catalog-api
  tag: "1.1.0"
  digest: "sha256:<DIGEST_B>"
  sbom: "<SBOM_REFERENCE_B>"
  provenance: "<PROVENANCE_REFERENCE_B>"
environments:
  staging:
    config_revision: "<STAGING_CONFIG_REV>"
    deployed_digest: "sha256:<DIGEST_B>"
    verification: passed
  production:
    config_revision: "<PRODUCTION_CONFIG_REV>"
    deployed_digest: "sha256:<DIGEST_B>"
    verification: passed
decision:
  promoted_by: "<APPROVER>"
  promoted_at: "<TIMESTAMP>"
~~~

Placeholders must be replaced with actual values. Do not put secrets, tokens, or private keys into the record. If an environment has not been promoted yet, use `pending`/`blocked` rather than `passed`.

## 23. Common Errors and Diagnosis

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Staging and production share tag but differ in digest | Tag was overwritten or image rebuilt | Pin digest and inspect pipeline history |
| Version endpoint is right but imageID is wrong | App metadata does not reflect actual artifact | Reconcile registry digest and runtime imageID |
| Production pulled wrong image | Manifest uses a mutable tag | Switch to verified digest |
| Digest differs after registry copy | Manifest/platform conversion or copy did not preserve descriptor | Check OCI index, platform manifest, and policy |
| SBOM does not match image | SBOM tied to tag instead of digest | Generate/attach SBOM for the exact artifact digest |
| Signature verification fails | Wrong identity/key or artifact digest | Halt promotion and check trust policy |
| Staging passes but production fails | Config/dependency/capacity differs | Compare config revisions and runtime conditions |
| Pipeline rebuilds on promotion | CI/CD couples build to each environment | Separate build stage from deploy/promotion stage |
| Two versions overwrite tag | Registry allows mutable tags | Use unique tags, immutability policies, and digests |
| Cannot determine who deployed | Missing release ID/actor metadata | Store pipeline run, commit, operation, and audit logs |

## 24. Extended Exercises

After completing the main flow, perform these exercises in the lab environment:

**Exercise A — Testing a Moved Tag**

- Record the digest of tag `1.1.0`.
- In the lab registry, publish a different artifact under a test tag that allows overwriting.
- Observe the digest change.
- Prove that a deployment using the old digest still identifies the chosen content.
- Document registry audit logs and how to prevent overwrites via policy.

**Exercise B — Different Configuration, Identical Artifact**

- Use the same digest D2 in two namespaces.
- Change one non-sensitive environment configuration value.
- Verify that the response or logs reflect different environments while the digest remains unchanged.
- Record the config revision and approved diff.

**Exercise C — Intentional Mismatch**

- Replace the digest in the staging manifest with a different digest in the lab environment.
- Run the identity check.
- Confirm the gate rejects promotion.
- Restore the correct manifest and save evidence.

Do not perform tag overwrite or mismatch exercises on shared registries/clusters or production. Only use authorized lab resources and clean up per environment guidelines.

## 25. Deliverables to Submit

A complete practice submission must include:

1. Source commits for versions 1.0.0 and 1.1.0.
2. Two image tags and actual digests.
3. Pipeline run/build metadata for each version.
4. SBOM, signature, and provenance if supported by toolchain; clearly note any missing items.
5. Staging manifests for both versions.
6. Rollout and smoke test results for each version.
7. Release descriptor for the selected candidate.
8. Production manifest referencing the exact tested digest.
9. Artifact identity reconciliation table between staging and production.
10. Config revisions and diffs per environment.
11. Runtime `imageID` and version response evidence.
12. Final release record and promotion decision.
13. If errors occurred: incident/recovery record, actions, and post-recovery evidence.

Evidence can include pipeline links, registry inspect outputs, manifest revisions, test reports, dashboard snapshots, and release records. Do not submit secrets or logs containing credentials.

## 26. Self-Assessment Rubric

| Criterion | Passing Standard |
|---|---|
| Two source versions | Two distinct, retrievable commits exist |
| Artifact packaging | Two images built from exact source revisions |
| Immutable identity | Digests retrieved from registry and accurately recorded |
| Supply-chain evidence | SBOM/provenance/signatures checked or limitations explicitly documented |
| Staging verification | Both versions deployed and tested with evidence |
| Promotion | Production uses exact selected digest from staging without rebuilding |
| Environment config | Differences are intentional and revision-tracked |
| Runtime identity | Deployment image reference and Pod `imageID` are reconciled |
| Recovery | Rollback/forward-fix plan matches data state |
| Release record | Connects source, build, artifact, config, environments, and verifier |

A lab only fully passes when it can prove the artifact's path from commit to runtime. A standalone screenshot of a version endpoint is insufficient without the digest and source revision.

## 27. Lab Completion Checklist

- [ ] Two source revisions 1.0.0 and 1.1.0 are committed and identified.
- [ ] Each revision is built from a clean checkout.
- [ ] Two artifacts are published with separate tags.
- [ ] Digests are retrieved from the registry and recorded in the release record.
- [ ] Source revision metadata matches the selected commit.
- [ ] SBOM/provenance/signatures are verified or limitations clearly noted.
- [ ] Staging deployment references digest, not just tag.
- [ ] Rollout, readiness, and smoke tests for both versions have evidence.
- [ ] Candidate is selected and digest is frozen prior to promotion.
- [ ] Production uses the exact same digest as the tested candidate.
- [ ] Production does not rebuild the artifact.
- [ ] Staging/production configs are managed separately and revisioned.
- [ ] Runtime `imageID` is reconciled with the registry digest.
- [ ] Post-rollout version response, health, and metrics pass.
- [ ] A procedure exists for handling digest or tag mismatches.
- [ ] Release record connects source, build, artifact, config, and runtime.
- [ ] Evidence is stored without containing secrets.

The practice is complete when the team can point to a specific digest, prove which commit produced it, which tests it passed, and which environment it is running in. Two environments may use different configurations, but if the goal is promoting the same artifact, the digest must remain unchanged. Decoupling build from promotion, pinning images by digest, and storing release records prevents the situation where staging tests one set of contents while production runs another under the same tag.
