# Packaging Manifest Generation Tools and Pinning Versions

The same Git commit can generate different manifests if the rendering binary, plugin configuration, or dependencies change. Installing tools via a command that downloads `latest` on every `generate` run makes deployment inputs hard to control, even when the application source has been reviewed. Packaging and version pinning establish the exact environment producing desired state.

In the **DEVOPS_ARGO_CD** module, Argo CD fetches configuration sources, renders manifests, and reconciles them against Kubernetes. The rendering tool is part of that chain. This lesson builds a traceable tool image, tests rendering with real artifacts, and introduces the image digest into the CMP configuration through a verified upgrade process.

The lab uses Kustomize as a familiar binary to practice packaging; Argo CD already has native Kustomize support, so this lesson does not claim every Kustomize application needs CMP. All image URLs, versions, checksums, and digest placeholders must be replaced with real selected artifacts. No build, push, or rollout commands are executed against real systems merely by authoring this document.

## 1. Identifiers to keep distinct

| Identifier | What does it identify? | Limitations to understand |
|---|---|---|
| Tool version | Logical version, e.g., selected Kustomize release | Two self-built binaries with the same version can differ in contents |
| Binary SHA256 | Exact contents of a specific executable file | Does not by itself prove publisher identity or safety |
| Base image digest | Selected runtime/build-step contents | Must match the right platform and trusted source |
| Plugin contract version | Input/output interface of the plugin | Does not automatically lock tool or image versions |
| Toolchain source commit | Reviewed Dockerfile/config/lock | External artifacts must still be bound by digest |
| Final image digest | OCI artifact deployed to the runtime environment | Does not replace verifying provenance, compatibility, and behavior |
| Application source revision | Application configuration to render | Insufficient to reproduce output if the toolchain changes |

Do not treat plugin name `v1` as proof that the image is immutable. A plugin keeping the same `v1` contract can still swap tools from one release to the next; inspect the configured image digest and actual release records.

Tags like `cmp-tools:stable` or `cmp-tools:1.2.0` help humans locate images but can be updated under registry policy. A digest reference identifies the exact artifact contents requested. Pinning digests also does not mean skipping security updates; it turns updates into reviewable changes.

## 2. Define the scope of the tool package

```mermaid
flowchart LR
    S[Dockerfile, plugin config, and lock in Git] --> B[Managed build]
    T[Binary and checksum from selected source] --> B
    R[Base images by digest] --> B
    B --> I[Tool image by digest]
    I --> L[Render fixture and runtime checks]
    L --> C[Commit CMP config using digest]
    C --> A[Argo CD renders applications]
```

A tool package should include:

- The actual binaries/tools and runtime required, with a specified OS/architecture.
- Plugin config or wrapper with explicit version/source.
- Metadata sufficient to link source commit, binary checksum, base images, build run, and final digest.
- Fixtures and contract output/error verification results.
- An owner, compatibility scope, and upgrade/rollback path.

The package should not contain Git tokens, kubeconfig, private keys, decryption data, or manifests of a specific application if they are outside the tool distribution role. Credentials must be provisioned via runtime mechanisms with proper scope when actually needed.

Ways to add tools to Argo CD include custom images or providing binaries via volumes/init containers depending on architecture. For a CMP sidecar, managing a dedicated image binds tool and config into a single artifact; if using an init download, you must still pin, verify, and re-test alongside the inputs. See [Argo CD Custom Tooling](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

## 3. Lock inputs before building

The lab builds only a `linux/amd64` image. Prepare the Linux `amd64` release binary from the official Kustomize source or a trusted internal pipeline. Choose a specific approved release rather than invoking a script that picks `latest` at runtime. See [Kustomize binary releases](https://kubectl.docs.kubernetes.io/installation/kustomize/binaries/).

If downloading an archive, verify its checksum/signature/provenance per policy before extracting. The extracted binary's checksum is a different value from the archive checksum. Do not use a `tar.gz` checksum to check the executable and then handle mismatches by disabling verification.

Lab toolchain repo structure:

```text
cmp-toolchain/
├── Dockerfile
├── .dockerignore
├── plugin.yaml
├── toolchain.lock.json
└── artifacts/linux_amd64/
    ├── kustomize
    └── SHA256SUMS
```

CI can prepare the binary from a managed artifact store without committing executables to Git. Reviewed lock/source files must bind the exact binary CI places into the build context. The build workspace must not alter artifacts after verification.

Illustrative `toolchain.lock.json`:

```json
{
  "schemaVersion": 1,
  "platform": "linux/amd64",
  "tool": {
    "name": "kustomize",
    "version": "<SELECTED_RELEASE_VERSION>",
    "binarySha256": "<64_HEX_FOR_LINUX_AMD64_BINARY>"
  },
  "verifyImage": "busybox:<SELECTED_VERSION>@sha256:<REAL_DIGEST>",
  "argocdImage": "quay.io/argoproj/argocd:<SELECTED_RELEASE>@sha256:<REAL_DIGEST>",
  "pluginContract": "kustomize-packaged-v1"
}
```

Placeholders are not valid locks for building. Pick the Argo CD base matching the lab installation to minimize runtime discrepancies during testing; this base contains more utilities than a minimal image. Production environments can minimize the runtime after verifying all required binaries, libraries, and certificates.

`verifyImage` needs a shell, `sha256sum`, and `chmod`; choose an artifact/platform supporting those commands. Both the verify image and runtime image are locked by verified digest, not tag alone.

A checksum and binary fetched from the same untrusted source only verify consistency between those two files. Verifying source, signature, or build identity is a separate layer; do not call a SHA256 match sufficient proof that the tool came from the intended publisher.

## 4. Package plugin config alongside the image

`plugin.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: kustomize-packaged
spec:
  version: v1
  discover:
    fileName: kustomization.yaml
  generate:
    command:
      - /usr/local/bin/kustomize-locked
    args:
      - build
      - .
  preserveFileMode: false
  provideGitCreds: false
```

A distinct binary name `kustomize-locked` and an absolute path prevent accidentally invoking a Kustomize already present in the base image via `PATH`. Do not simply copy a new binary into a directory and invoke generic `kustomize` without confirming the actual executable.

This file is CMP configuration inside the container, not a CR to `kubectl apply` directly. The `kustomize-packaged-v1` plugin contract will be selected by Applications; contract versions and tool releases are managed separately. See [Argo CD CMP configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

The lab needs neither Git credential sharing nor preserving repo executable modes. If a real tool has different requirements, re-evaluate permissions, wrappers, and generated data rather than enabling those capabilities by default for all sources.

If plugin config lives in a mutable ConfigMap outside the image, the image digest does not lock that config's contents. When choosing that approach, track the config revision/hash and rollout process separately. The lab bakes config into the image so one artifact carries both the tool and the `generate` contract under test.

## 5. Dockerfile verifies artifacts and uses pinned bases

`Dockerfile`:

```dockerfile
ARG VERIFY_IMAGE
ARG ARGOCD_IMAGE

FROM ${VERIFY_IMAGE} AS verify
WORKDIR /checked
COPY artifacts/linux_amd64/kustomize /checked/kustomize
COPY artifacts/linux_amd64/SHA256SUMS /checked/SHA256SUMS
RUN sha256sum -c /checked/SHA256SUMS && chmod 0555 /checked/kustomize

FROM ${ARGOCD_IMAGE}
USER root
COPY --from=verify --chown=999:999 --chmod=0555 \
  /checked/kustomize /usr/local/bin/kustomize-locked
COPY --chown=999:999 --chmod=0444 \
  plugin.yaml /home/argocd/cmp-server/config/plugin.yaml
COPY --chown=999:999 --chmod=0444 \
  toolchain.lock.json /opt/toolchain/toolchain.lock.json
USER 999
ENTRYPOINT ["/var/run/argocd/argocd-cmp-server"]
```

There is no default `latest` image for the two required `ARG`s. The builder must support `COPY --chmod` in Dockerfiles; confirm compatible Buildx/BuildKit before practicing. The verify step checks the prepared checksum file, while the runtime never downloads binaries at generate time.

The build temporarily uses `root` to set files/ownership, then runtime uses UID 999 per the lab CMP configuration. Executable/config files receive appropriate permissions; you still need `securityContext` and writable mounts matching requirements when running in a Pod.

The entrypoint at `/var/run/argocd` is provided via Argo CD's CMP installation mechanism inside the Pod. Local image runs lacking that volume cannot execute the default entrypoint as a standalone container; local tool tests below use explicit `--entrypoint`.

The lab uses the matching Argo CD release base, yet upgrading Argo CD still requires re-checking CMP binary compatibility, plugin protocol, paths, and image runtime. Do not mix a self-updating base/tag with a fixed repo-server release and assume the tool digest alone suffices.

Docker recommends pinning base digests when controlling content and using multi-stage builds to separate preparation from runtime. See [Docker build best practices](https://docs.docker.com/build/building/best-practices/). Pinning fixes inputs; it does not automatically guarantee byte-for-byte reproducible builds across every builder.

`.dockerignore` restricts context to the files needed for the build:

```text
*
!Dockerfile
!plugin.yaml
!toolchain.lock.json
!artifacts/
!artifacts/linux_amd64/
!artifacts/linux_amd64/kustomize
!artifacts/linux_amd64/SHA256SUMS
```

Check that the actual context carries no credentials, decrypted outputs, or debug directories. Do not use `COPY . .` just to shorten the Dockerfile if you have not accounted for all data in the context.

## 6. Prepare checksums and verify the lock in lab CI

The Linux lab runner has Git, `jq`, Docker Buildx, and push permissions to a test image repository. CI checks out the selected toolchain source, retrieves the verified binary, and places it at `artifacts/linux_amd64/kustomize`.

From the build context root:

```bash
set -euo pipefail

PLATFORM=$(jq -er '.platform' toolchain.lock.json)
test "$PLATFORM" = linux/amd64
TOOL_VERSION=$(jq -er '.tool.version' toolchain.lock.json)
BINARY_SHA=$(jq -er '.tool.binarySha256' toolchain.lock.json)
VERIFY_IMAGE=$(jq -er '.verifyImage' toolchain.lock.json)
ARGOCD_IMAGE=$(jq -er '.argocdImage' toolchain.lock.json)
[[ "$BINARY_SHA" =~ ^[0-9a-f]{64}$ ]]
[[ "$VERIFY_IMAGE" =~ @sha256:[0-9a-f]{64}$ ]]
[[ "$ARGOCD_IMAGE" =~ @sha256:[0-9a-f]{64}$ ]]

printf '%s  kustomize\n' "$BINARY_SHA" \
  > artifacts/linux_amd64/SHA256SUMS
```

The format in `SHA256SUMS` references `kustomize` inside `WORKDIR /checked` of the verify stage. The file is generated from the checksum in the lock, not by hashing an arbitrary binary and declaring the new hash to be the expected checksum.

Regexes check format only, not publisher content or version policy. Perform artifact identification and verification beforehand; reject placeholders, unsupported releases, or wrong-architecture artifacts in the CI workflow.

If Kustomize is downloaded from an official archive, record the release link, archive checksum, and binary checksum for investigation. If built from source, retain the source commit, dependency lock, builder image/toolchain, and build evidence.

Do not pass credentials via Docker `ARG` or bake them into layers. Registry push/pull permissions and artifact download credentials belong to appropriate CI/secret mount mechanisms; build metadata/provenance stores input details that should not contain secrets.

## 7. Build a candidate, capture the digest, and keep release records

Build a candidate to the lab registry, then test that exact artifact by digest. Pushing a candidate does not imply production approval. CI variables must come from trusted configuration and contain no tokens in URLs.

```bash
: "${IMAGE_REPOSITORY:?required}"
: "${CI_RUN_ID:?required}"
[[ "$CI_RUN_ID" =~ ^[A-Za-z0-9_.-]+$ ]]

SOURCE_REVISION=$(git rev-parse HEAD)
CANDIDATE_TAG="${IMAGE_REPOSITORY}:candidate-${CI_RUN_ID}"

docker buildx build \
  --platform "$PLATFORM" \
  --build-arg "VERIFY_IMAGE=$VERIFY_IMAGE" \
  --build-arg "ARGOCD_IMAGE=$ARGOCD_IMAGE" \
  --label "org.opencontainers.image.revision=$SOURCE_REVISION" \
  --label "org.opencontainers.image.version=$TOOL_VERSION" \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --tag "$CANDIDATE_TAG" \
  --push .

IMAGE_DIGEST=$(jq -er '."containerimage.digest"' build-metadata.json)
[[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
TOOLCHAIN_IMAGE="${IMAGE_REPOSITORY}@${IMAGE_DIGEST}"
printf '%s\n' "$TOOLCHAIN_IMAGE"
```

Use `containerimage.digest`; do not confuse it with `containerimage.config.digest` in Buildx metadata. The final reference may be an index containing platform manifests/attestations; keep the exact digest type published. See [Buildx metadata output](https://docs.docker.com/reference/cli/docker/buildx/build/#metadata-file).

SBOM/provenance helps record components and build origins; generating attestations is not equivalent to verifying identity/signatures against policy. Store and verify them within your organization's trust domain before accepting the artifact. See [Docker build attestations](https://docs.docker.com/build/metadata/attestations/).

Post-build records must link source commit, lock, binary SHA, base images, platform, run ID, final image digest, and test results. Do not require files inside the image to contain the digest of that very image; the final digest is attached in external records after the artifact is created.

Do not rebuild in each environment and treat the results as the same candidate. Promote references by verified digest; if a rebuild yields a different digest, it is a separate artifact requiring corresponding evaluation.

## 8. Test the exact image by digest using a local fixture

Run these steps on a runner supporting Linux `amd64` or a defined emulation environment. Do not omit `--platform` and assume a successful run on a laptop suffices for production nodes of another architecture.

Verify the tool inside the candidate executes under restricted UID/runtime settings:

```bash
docker run --rm --platform linux/amd64 \
  --network none --read-only --user 999:999 \
  --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  --entrypoint /usr/local/bin/kustomize-locked \
  "$TOOLCHAIN_IMAGE" version
```

Compare the version output against the chosen release and retain it in appropriate CI records. Version output formats can vary across releases/builds; verification parsers must follow the chosen tool's contract rather than guessing a universal field across binaries.

Create a secret-free fixture at `fixtures/basic`. File `deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: toolchain-probe
spec:
  replicas: 1
  selector:
    matchLabels:
      app: toolchain-probe
  template:
    metadata:
      labels:
        app: toolchain-probe
    spec:
      containers:
        - name: probe
          image: busybox:1.37.0
          command:
            - sleep
            - "3600"
          envFrom:
            - configMapRef:
                name: toolchain-fixture
```

`fixtures/basic/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
configMapGenerator:
  - name: toolchain-fixture
    literals:
      - MODE=lab
generatorOptions:
  disableNameSuffixHash: true
```

This is only a render input and does not require running the workload. Files/directories on the host need read/traverse permissions for UID 999 inside the container. Do not bypass permission errors by running tests as root and skipping non-root runtime verification.

From the toolchain repo root, with `fixtures/basic` bind-mounted read-only:

```bash
render_basic_fixture() {
  docker run --rm --platform linux/amd64 \
    --network none --read-only --user 999:999 \
    --cap-drop ALL --security-opt no-new-privileges \
    --tmpfs /tmp:rw,nosuid,nodev,size=64m \
    --mount "type=bind,src=$PWD/fixtures/basic,dst=/work,readonly" \
    --entrypoint /usr/local/bin/kustomize-locked \
    "$TOOLCHAIN_IMAGE" build /work
}

render_basic_fixture > fixture-first.yaml
render_basic_fixture > fixture-second.yaml
cmp fixture-first.yaml fixture-second.yaml
```

Expect Deployment `toolchain-probe` and ConfigMap `toolchain-fixture` with matching references; both renders match in this fixture. Check objects/fields against the contract, not only the exit code. Byte-for-byte comparison is useful for deterministic fixtures, whereas comparing two renderer versions may require structural normalization to distinguish formatting from data changes.

Test error handling on a separate fixture referencing a nonexistent resource file. The renderer must exit non-zero; do not wrap it in commands that drop the exit code or pass an empty stream as success. Keep diagnostic logs secret-free and verify no partial desired set is emitted as valid output.

Running under `--network none` proves this local fixture needs no network; it does not prove every app using the tool has no remote dependencies. Add fixtures representing plugin flags, transformers, generators, and remote/vendored inputs used in real environments.

## 9. Put the digest into sidecar configuration and keep config valid

After the candidate passes required checks, update the lab Argo CD configuration to use the exact `TOOLCHAIN_IMAGE`. The Deployment patch example below must be merged into the base Argo CD installation for the right release, not applied as a standalone installation:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: argocd-repo-server
  namespace: argocd
spec:
  template:
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: amd64
      containers:
        - name: kustomize-packaged
          image: registry.example.com/platform/cmp-kustomize@sha256:<ACTUAL_FINAL_IMAGE_DIGEST>
          command:
            - /var/run/argocd/argocd-cmp-server
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: var-files
              mountPath: /var/run/argocd
              readOnly: true
            - name: plugins
              mountPath: /home/argocd/cmp-server/plugins
            - name: packaged-cmp-tmp
              mountPath: /tmp
      volumes:
        - name: packaged-cmp-tmp
          emptyDir:
            sizeLimit: 256Mi
```

Substitute the real digest while keeping required base containers, envs, volumes, and init containers. `var-files`/`plugins` and the step supplying `argocd-cmp-server` must already exist properly. `nodeSelector` applies to the entire `repo-server` Pod, so the lab needs matching nodes without conflicting selectors or affinities.

The plugin config is baked at `/home/argocd/cmp-server/config/plugin.yaml` inside the image. Do not mount another ConfigMap over that file while claiming the configuration is pinned with the image. Any volume/tool mounted over `kustomize-locked` also breaks the assumption that the running artifact matches the tested image.

The sidecar's `/tmp` must be separate from repo-server's `/tmp`. Confirm socket and `/tmp` are writable by UID 999 while the rest stays read-only as needed. Sample limits are a lab starting point and must be sized from real load measurements before broad use.

Render the entire installation manifest after patching and inspect the diff so merging does not drop other containers or volumes. Rolling out `repo-server` is a control-plane change that can affect rendering for all apps using that instance; apply to a lab scope first.

Applications using the plugin reference the contract name, for example:

```yaml
source:
  repoURL: https://git.example.com/platform/workload-config.git
  targetRevision: main
  path: apps/toolchain-probe
  plugin:
    name: kustomize-packaged-v1
```

This is only a source fragment, not a complete Application. The plugin name does not contain the final image digest: the digest lives in the workload configuration running CMP. Maintain traceability linking Application source, plugin contract, and the sidecar's actual image/config.

## 10. Verify the actual running artifact and invoked command path

Inspect the Pod/container after rollout, not only the image in Git files:

```bash
kubectl --context management -n argocd get pods \
  -l app.kubernetes.io/name=argocd-repo-server \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}{end}'
```

Adjust context and selector to match your lab installation. Pick the new Pod and check status/rollout; during rollouts, old and new Pods may run different images concurrently.

Read the version of the specific binary inside the selected sidecar:

```bash
kubectl --context management -n argocd exec pod/REPO_SERVER_POD \
  -c kustomize-packaged -- /usr/local/bin/kustomize-locked version
```

Do not run a generic `kustomize` command and assume it is the file invoked by `generate`. Check the plugin config/command and effective `volumeMounts` so nothing is shadowed by `PATH` or file mounts.

Keep the requested image reference, Pod UID/container name, and runtime `imageID` in observation records when needed. For OCI index/multi-platform images, the runtime may report a digest at a different manifest/config layer; do not compare strings from different layers and conclude the artifact changed without resolving the corresponding platform.

When the local tool matches yet plugin rendering differs, compare source revision/path, flags, plugin config, env/parameter inputs, dependencies, and the Argo CD build environment. The right image is vital evidence, not the entire render contract.

Diagnostic commands should return necessary version, path, and status details without dumping envs, Secrets, kubeconfig, or sensitive generated manifests. Binary/version info may be shareable per policy, whereas credentials in the runtime environment are not toolchain metadata.

## 11. Pinning the tool does not lock all manifest inputs

| Input outside the binary | What to fix/control |
|---|---|
| Plugin config/wrapper | Bake into the image or bind config revision/hash and rollout |
| Charts/dependencies | Versions, locks, artifacts, and traceability per policy |
| Kustomize remote bases | Immutable refs or vendor into managed sources |
| Additional plugin tools | Versions/digests, download locations, and execution permissions |
| API versions/capabilities | Render environment/cluster metadata that affects output |
| Environment/parameters | Effective values and managing sources |
| Secret/provider lookups | Versions, permissions, and plaintext boundaries, if used |
| Timestamps/random data | Avoid introducing unnecessary volatility into desired state |

Do not pin Kustomize while leaving a remote base pointing at `main` and assume the same application Git SHA always reproduces output. Vendor inputs or pin refs as required, and verify the actual files/paths delivered to CMP.

With Helm, lock files help manage dependencies at the tool level but do not replace artifact/publisher verification layers. Check registry policies, charts/archives used, and values alongside the tool version. If chart sources or tooling include extra plugins, they belong to the toolchain as well.

A build with pinned inputs aids investigation, while reproducible builds must be measured and tested separately. Builder caches, timestamps, provenance, or packaging choices can cause two rebuilds to yield different digests even when the logical tool version is identical.

Therefore, promoting a selected image is usually simpler than rebuilding per environment and expecting identical digests. If an organization requires reproducible builds, retain comparison evidence and documented acceptable differences rather than inferring reproducibility from a Dockerfile having digests.

## 12. Architecture and platform are part of the version

The lab packages only a Linux `amd64` binary. Do not add `--platform linux/arm64` to this Dockerfile's build and expect `artifacts/linux_amd64/kustomize` to turn into an `arm64` binary.

Platform image metadata does not convert the instruction set of a copied executable. Build or fetch the right binary for each target, verify its matching checksum, and test running/rendering on each supported platform.

When expanding to multi-platform:

1. Maintain separate artifacts and checksums for `linux/amd64`, `linux/arm64`, or other used targets.
2. Have the Dockerfile/pipeline select artifacts per target with validation rather than silently falling back to `amd64`.
3. Ensure base/runtime and CMP binaries all support the corresponding platforms.
4. Run fixtures on real platforms or evaluated emulation, recording results.
5. Publish an OCI index alongside per-platform manifests/digests for investigation.

See [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/). An index digest and a platform manifest digest are related but distinct identifiers; record the exact deployed reference and executed platform.

If selecting a single-platform image for the repo-server/CMP Pod, the cluster must schedule the Pod on a matching platform as in the lab. If a node pool changes architecture, that is a compatibility change requiring re-testing, not merely editing a scheduling label so the Pod launches.

## 13. Upgrading, promoting, and rolling back tool packages

A tool upgrade should produce a new candidate digest, keep the old digest retrievable, and compare outputs across selected sources/fixtures. Do not mutate a `stable` tag and wait for Pods to pull it without a versioned decision.

An appropriate workflow:

- Select a release/base/security update per policy and update lock/source in a toolchain PR.
- Verify inputs, build the candidate, and capture the real final digest.
- Run valid/error fixtures, non-root/read-only tests, and required artifact checks.
- Diff renders of a representative app set between old and new digests; classify formatting vs data changes.
- Prepare Argo CD config updates using the new digest, recording affected app scope and rollback target.
- Roll out to lab/narrow scope, observe renders/diffs, and address errors before expanding.

If all apps share the `kustomize-packaged-v1` contract on one instance, changing that sidecar's image can affect every one of those apps. Limit experiments via a lab instance or a distinctly named new contract/plugin when parallel execution is needed; never register two plugins with the same name expecting apps to pick the right image automatically.

The plugin contract version only needs to change according to defined compatibility rules, not for every security rebuild. Even when keeping `v1`, the final image digest and verification results must still be updated in release records.

Rolling back a tool image/config changes the rendering environment, which differs from reverting application source or rolling back workloads. Rendering with an older tool does not automatically revert live resources without a sync or corresponding procedure.

Maintain registry retention and retrieval access for older artifacts over your required recovery window. If an old digest is pruned or disallowed by policy, adjust the rollback plan deliberately rather than writing an unpullable reference into configuration.

## 14. Diagnosing version mismatches and packaging errors

| Symptom | Check first | Remediation |
|---|---|---|
| Tool version differs from lock | `generate` path, `PATH`, overlapping mounts, candidate digest | Use exact absolute binary path and tested artifact |
| Checksum fails during build | Binary/archive/platform and expected checksum | Fix the input properly; do not disable verification |
| `Exec format error` | Binary, image, and node architectures | Package the matching artifact/target platform |
| Local container reports missing CMP entrypoint | Is it using an entrypoint expecting an Argo CD volume? | Override entrypoint to test the tool; verify CMP setup in Pod |
| Permission denied | UID, executable mode, mount owner, rootfs/tmp | Set proper permissions/paths; do not switch blindly to root |
| Image tool is right yet renders differ | Plugin config, env/flags, sources/dependencies | Compare all effective inputs |
| Git digest updated yet Pod stays old | Rollout status, managing controller, `imagePull` errors | Confirm new Pods run the right artifact |
| Removing ConfigMap didn't change behavior | Baked vs mounted config, whether plugin process/config reloaded | Check effective files and roll out per installation method |
| Candidate passes yet real app fails | Fixtures lack features/dependencies used by the app | Add representative cases and evaluate compatibility |
| Rollback fails | Artifact retention, schema/tool compatibility, old config | Restore the complete matching input set, not just a tag name |

Do not rely on repeated restarts in place of verifying the running version, digest, and files. Restarting a Pod with the same broken image/config reproduces the same failure; also distinguish manifest render cache from tool runtime during investigation.

When dependency downloads fail, examine why runtime downloads are needed and review network/credential policies. Do not grant broad Internet or Git admin access to compensate for unpinned artifacts or dependencies.

A technically successful build does not guarantee business-valid output. A binary with the right version and SHA can still change behavior; fixtures and cross-release manifest diffs remain essential before promotion.

## 15. Completion criteria and traceability records

A controlled tool package requires evidence of:

- Selected Dockerfile/plugin/lock sources linked to a build run.
- Correct binary version/platform, verified checksum, and evaluated artifact source.
- Base images by digest; final image digest taken from the published artifact, not guessed from tags.
- Effective tool/config not unintentionally overridden by `PATH` or volume mounts.
- Valid and error fixtures executed against the exact image by digest in an appropriately restricted runtime.
- Sidecar config using the approved digest, with post-rollout Pod/tool version observation.
- Key dependency/parameter inputs controlled, with an owner and upgrade/rollback path.

The lab is complete when you have built a candidate image from prepared artifacts, recorded its digest, run fixtures via the immutable reference, and explained the differences between tool version, binary checksum, plugin contract, and image digest. Without a lab cluster, container test results must not be reported as a successful CMP deployment.

When connecting to Argo CD, add evidence of sidecar/Application config matching the contract, accurate render/diff, and rollout causing no impact beyond the selected scope. Do not treat the existence of a lock file or a version-like tag as substitutes for those verification steps.

Good packaging preserves both the tool's contents and how it is executed. Pinning versions makes toolchain changes explicit, while operability comes from verifying real artifacts, complete inputs, and evidence-backed promotion and recovery workflows.