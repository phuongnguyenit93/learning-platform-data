# Remediating Vulnerabilities by Rebuilding Images and Replacing Running Containers

> **Chapter:** Image Security and Software Supply Chain Fundamentals

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. An image is the software packaging unit used to create containers. When an image contains a vulnerable base OS, library, or dependency, you must build a patched new image, verify that image, and replace running containers with containers created from the new image.

A running container does not automatically receive patches just because a package was updated on the host or in a registry. A container uses a filesystem and configuration instantiated from its image plus its own writable layer. A controllable, repeatable remediation process means identifying affected components, updating base sources or dependencies in the build workflow, building a new image, rescanning the final image, publishing an immutable version, deploying new containers, and verifying the actual version serving traffic.

## 1. Understanding the Scope of Image Patching

A vulnerability can reside across multiple image layers:

- **Base image:** minimal OS, runtime, or core libraries such as `libc`, OpenSSL, or `zlib`.
- **OS packages:** packages installed via `apt`, `apk`, `dnf`, or equivalent package managers.
- **Application dependencies:** npm, Maven/Gradle, pip, NuGet, Go modules, and transitive dependencies.
- **Build tools:** compilers, package managers, or tools used strictly in the build stage.
- **Application artifacts:** binaries, frameworks, or components packaged by the development team.
- **Image configuration:** user, entrypoint, file permissions, capabilities, or settings that amplify vulnerability impact.

Scanners usually tie results to package name, version, distro, layer, and CVE ID. Read finding details to learn whether the package sits in the final image or only in a build stage, whether a patched version exists, and whether the application actually uses that component.

Not all findings carry equal risk. Evaluate:

- Severity and CVSS score if available.
- Practical exploitability and prerequisites for exploitation.
- Whether the component reaches runtime or remains solely in the build stage.
- Whether the service exposes the affected feature or port.
- Whether an official patch or replacement version is available.
- Whether upgrading breaks compatibility or requires migrations.
- Whether the image runs in production, staging, or strictly in a lab.

The objective is to resolve findings with justification and produce evidence that the new image no longer holds the affected package version—not merely suppressing alert lines in a scanner report.

## 2. Workflow from Detection to Container Replacement

General workflow:

```mermaid
flowchart TD
    A["Detect CVE in image"] --> B["Identify image, package, and impact"]
    B --> C["Select patch or replacement version"]
    C --> D["Update Dockerfile and dependency lockfile"]
    D --> E["Rebuild new image"]
    E --> F["Scan final image and generate SBOM"]
    F --> G{"Meets policy?"}
    G -- "No" --> C
    G -- "Yes" --> H["Assign immutable tag and push to registry"]
    H --> I["Deploy containers from new image"]
    I --> J["Verify health, logs, digest, and traffic"]
    J --> K{"Operating properly?"}
    K -- "No" --> L["Roll back to known-good image"]
    K -- "Yes" --> M["Confirm remediation and store evidence"]
```

Tie each step to a specific image digest or build identifier. This guarantees clarity on which image was scanned and which image is running.

A patch is considered completely deployed only once new containers are created from the verified image and old instances no longer serve workload traffic within the release scope.

## 3. Identifying Affected Images and Containers

Before making changes, determine the current containers, services, image references, and digests:

```bash
docker ps --no-trunc
docker inspect api-service
```

Check the container's image reference and image ID:

```bash
docker inspect --format \
  'Container={{.Name}} ImageRef={{.Config.Image}} ImageID={{.Image}}' \
  api-service
```

Inspect image metadata:

```bash
docker image inspect orders-api:2.4
```

An image tag can move to a different image ID after a pull or build. Therefore, a tag like `orders-api:2.4` alone does not prove which content a container is running. Record the image ID or registry digest to compare before and after replacement.

If a service spans multiple replicas or hosts, list every instance. Updating one container while other replicas keep running the old image leaves the vulnerability exposed across part of the workload.

You can filter containers by Compose label:

```bash
docker ps --filter label=com.docker.compose.service=api \
  --format "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}"
```

Labels help identify containers belonging to a service, though you should pair them with project name and environment to avoid confusing staging with production.

## 4. Reading Vulnerability Scan Results

A scan report typically supplies:

| Field | Meaning |
|---|---|
| Vulnerability ID | Identifier such as a CVE |
| Package | Affected package |
| Installed version | Version present in the image |
| Fixed version | Version marked patched by the vendor, if available |
| Severity | Severity level per scanner data |
| Target/layer | Image or layer holding the package |
| Status | Finding state reported by the scanner |
| References | Advisories, changelogs, or vendor notes |

Illustrative example:

```text
Target: orders-api:2.4
Package: openssl
Installed: 3.0.11
Fixed: 3.0.13
Severity: HIGH
Vulnerability: CVE-20XX-YYYY
```

Versions and CVEs in this example merely illustrate report formatting. In real remediation, use advisories and fixed versions from official distro or package sources.

Before updating:

1. Verify whether the package belongs to the final runtime image.
2. Determine whether the package originates from the base image or was installed in the Dockerfile.
3. Check whether the fixed version is available in the configured repository.
4. Check compatibility with the runtime and application.
5. Identify the deployed image tag/digest.
6. Record baseline scan results to compare after rebuilding.

If a scanner reports no fixed version, check latest advisories, consider replacing the package or base image, reduce attack surface, and file a time-bound exception per organizational policy. Never mark a finding `fixed` simply because the package was rebuilt.

## 5. Selecting the Right Remediation Approach

### 5.1. Updating the Base Image

If the vulnerable package comes from the base image, update the base image to a vendor-patched release.

Original Dockerfile:

```dockerfile
FROM registry.example.com/base/debian-runtime@sha256:OLD_DIGEST
WORKDIR /app
COPY orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

Once a patched base image tag is confirmed, update the reference:

```dockerfile
FROM registry.example.com/base/debian-runtime@sha256:PATCHED_DIGEST
WORKDIR /app
COPY orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

`OLD_DIGEST` and `PATCHED_DIGEST` are illustrative placeholders and must be replaced with real digests from a trusted registry. Production pipelines should track verified base images and pin by digest for reproducible builds. When adopting new patches, intentionally bump the digest, record the change, and rebuild.

Do not cling to an old digest indefinitely just for build reproducibility. Digests freeze inputs; security update processes must proactively advance to vetted new digests.

### 5.2. Updating OS Packages Inside the Image

If the Dockerfile explicitly installs packages, update packages in the same build stage and same layer as installation to avoid leaving stale cache indexes behind.

Debian/Ubuntu example:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

In production pipelines, consider pinning repository snapshots or package versions per reproducibility needs alongside periodic update cycles. Package managers and package names vary by distro. Never run Debian commands inside Alpine images or vice versa.

If the package lives in the base image and the Dockerfile never installs it directly, updating the base image is usually the primary step. Running `upgrade` inside a Dockerfile cannot patch a package if the configured repository lacks the fixed version or omits that package.

### 5.3. Updating Application Dependencies

For application dependencies, update manifests and lockfiles using ecosystem tooling:

- Node.js: update `package.json` and `package-lock.json`, install via `npm ci`.
- Python: update requirements/lockfiles, install pinned versions, and scan dependencies.
- Java: update dependencies in Maven or Gradle, refresh lock/dependency verification if used by the project.
- .NET: update package references and lockfiles if used.
- Go: update `go.mod` and `go.sum`.

Node.js example:

```bash
npm update some-library
npm audit
npm test
```

Once dependencies are updated, commit lockfiles with the changes. CI builds should install strictly from lockfiles, e.g., `npm ci`, to prevent drift between developer machines and pipelines.

Never edit packages directly inside a running container. Changes must live in source, manifests, lockfiles, or Dockerfiles so future builds reproduce them.

### 5.4. Removing Unnecessary Packages

If a package was installed solely to build, keep it out of the final runtime image. Use multi-stage builds to separate build tools from runtime:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/orders-api ./cmd/api

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/orders-api /orders-api
USER nonroot:nonroot
ENTRYPOINT ["/orders-api"]
```

This example illustrates the build and runtime stage pattern. Pick a base image compatible with your binary, CA certificates, timezone data, native libraries, and operational needs. If an app needs shared libraries, you cannot blindly switch to static/distroless without verifying runtime behavior.

Trimming packages from the final image reduces attack surface and finding counts, yet does not replace patching components that remain in use.

## 6. Avoiding Cache Pitfalls That Leave Old Packages Behind

Docker build caching speeds up builds by reusing layers when instructions and inputs remain unchanged. However, if a Dockerfile or pipeline fails to refresh base images and package metadata, newly built images can still carry stale versions.

Common culprits:

- Base image tag was never re-pulled.
- Dockerfile still points to an old pinned digest.
- Package index or repository metadata was not refreshed during the build.
- Dependency lockfile still pins the vulnerable version.
- CI reused an old cache or stale build output.
- Scanner scanned an old tag or digest by mistake.
- Pipeline built the image yet deployed a different tag.

When you need to refresh base images and verify a clean build bypassing layer cache, run:

```bash
docker build --pull --no-cache \
  -t orders-api:2.4.1 .
```

`--pull` checks for and downloads a newer base image matching the current reference. If the reference is an old digest, pulling still retrieves that exact old digest. `--no-cache` bypasses layer caching for that build; it does not modify dependency lockfiles or pinned digests.

In routine pipelines, disabling cache on every build is unnecessary. You can leverage caching for speed while enforcing policies for base image refreshes, dependency updates, and final artifact scans.

## 7. Building New Images with Explicit Tags

Do not overwrite a tag actively used in production without clear release governance. Assign a new tag reflecting the patched release:

```bash
docker build \
  --pull \
  -t registry.example.com/orders/api:2.4.1 .
```

Or tag with a commit/build identifier:

```bash
docker build \
  --pull \
  -t registry.example.com/orders/api:git-a1b2c3d .
```

Immutable tags following organizational conventions link source commits, builds, and images cleanly. Never rely solely on `latest` as a release identifier because tags can move to other images.

If pipelines use BuildKit/buildx:

```bash
docker buildx build \
  --pull \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/orders/api:2.4.1 \
  --push .
```

This builds for two architectures and pushes the matching manifest to the registry. Target only platforms supported by your app, base image, and runners. If `buildx` uses an isolated builder, artifacts may not appear in the local Docker image store; scan directly from the registry or pull the image back to inspect.

## 8. Scanning the New Image After Rebuilding

Never assume an image is secure simply because the build succeeded. Scan the exact artifact scheduled for deployment.

Example using Trivy:

```bash
trivy image --severity HIGH,CRITICAL \
  registry.example.com/orders/api:2.4.1
```

Or use your organization's standardized scanner such as Grype, Docker Scout, or a registry scanner. Flags and output formats vary by tool.

After scanning, verify:

- The affected package was upgraded to the fixed version.
- The prior finding vanished or has an explained status.
- Upgrading dependencies introduced no new critical findings.
- You scanned the exact tag/digest just built.
- The final runtime image was scanned, not just the build stage.
- All deployed image platforms were evaluated.
- Reports are saved alongside the build identifier or release record.

If a scanner still reports the CVE after rebuilding, check the package version and distro metadata. The distro may have patched it while keeping the upstream version string and flagging the advisory as backported, or the scanner's database may be stale. Verify against official advisories and vendors, storing proper evidence instead of blindly suppressing findings.

## 9. Generating SBOMs and Storing Build Evidence

An SBOM (Software Bill of Materials) documents packages and components inside an image. SBOMs verify which version of an affected package persists and enable rapid lookups when future CVEs emerge.

Example generating an SBOM with Syft:

```bash
syft registry.example.com/orders/api:2.4.1 \
  -o cyclonedx-json=orders-api-2.4.1-sbom.json
```

Output format syntax depends on tool version. Store the SBOM, scan report, source commit, Dockerfile revision, and image digest as release evidence.

A release record should hold:

| Evidence | Purpose |
|---|---|
| Source commit | Identifies source code built |
| Dockerfile and lockfile revision | Identifies packaging logic and dependencies |
| Base image digest | Identifies the build foundation |
| Build ID | Connects pipeline run to artifact |
| Image tag and digest | Immutable artifact identifier |
| SBOM | Inventories software components |
| Vulnerability scan report | Proof of security inspection |
| Test report | Proof of functional validation |
| Deployment record | Identifies environments and replaced containers |

If your workflow uses provenance or image signatures, publish and verify them per organizational supply chain policy. Never treat a signature as proof of zero vulnerabilities; signatures verify origin/integrity per trust policy, whereas scanners evaluate components.

## 10. Pushing the Image to the Registry

Once built and verified compliant against scan policy, push the selected tag:

```bash
docker push registry.example.com/orders/api:2.4.1
```

Authenticate to registries via securely managed credentials. Never pass tokens or passwords inline on the command line, in Dockerfiles, build arguments, or CI logs. Use secret stores or runner authentication mechanisms.

After pushing, fetch the digest from the registry or pull the image in the deployment environment:

```bash
docker pull registry.example.com/orders/api:2.4.1
docker image inspect \
  --format '{{json .RepoDigests}}' \
  registry.example.com/orders/api:2.4.1
```

Digests take the form `sha256:...` and identify image/manifest content. For multi-platform images, the manifest index digest references per-architecture manifests. Record the actual digest chosen by the runtime on each node when investigating platform differences.

In production, deploy by digest rather than by tag:

```text
registry.example.com/orders/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

Using digests ensures the runtime pulls the exact scanned and released artifact even if a tag moves later.

## 11. Preparing to Replace Running Containers

Before replacing containers, inventory the current setup:

- Image and digest.
- Environment variables and config files.
- Secrets and secret mount paths.
- Port mappings and bind addresses.
- Networks and aliases.
- Volumes/bind mounts.
- CPU/memory limits.
- User, capabilities, and security options.
- Restart policy.
- Health check.
- Entrypoint, command, and working directory.
- Dependencies, migrations, and data compatibility requirements.

New containers must launch with matching settings or approved changes. Swapping only the image while forgetting volumes, secrets, networks, or resource limits can cause startup failures or data exposure.

Never rely on a container's writable layer to store business data. Data that must survive container recreation belongs in external volumes or storage with proper backups.

Before rollout, determine:

1. How many replicas are running?
2. Is there a load balancer or reverse proxy to drain traffic?
3. Will replacing containers cause downtime?
4. Is the new version compatible with the current database schema?
5. Must a one-time migration run?
6. Is rollback to the old image possible?
7. Is there enough capacity to briefly run old and new versions side by side?

## 12. Replacing Containers with Docker Compose

For Compose-managed services, update the image reference in the Compose file or environment variables selecting the image tag/digest. Then validate effective configuration:

```bash
docker compose config -q
```

Pull the new image:

```bash
docker compose pull api
```

Recreate service containers from the new image:

```bash
docker compose up -d --no-deps --force-recreate api
```

`--force-recreate` instructs Compose to recreate containers even if it thinks the configuration did not change. `--no-deps` avoids starting or altering service dependencies; use it only when dependencies are ready and need no updates. If dependencies must update together in the release, omit `--no-deps` and deploy per dependency ordering.

Tags/digests can be specified in the Compose file:

```yaml
services:
  api:
    image: registry.example.com/orders/api:2.4.1
    restart: unless-stopped
    ports:
      - "8080:8080"
```

After updating the file, run pull and up with the exact project name and `-f` files used previously. If the project uses profiles or override files, pass those exact configurations as well.

Local Compose usually recreates service containers and can cause brief traffic interruption during replacement. Do not assume `docker compose up` provides zero-downtime rolling deployments. High-availability workloads need blue-green setups, traffic-switching proxies, or orchestrators supporting rolling updates.

## 13. Replacing Containers Managed Directly by Docker CLI

For containers launched with `docker run`, create a new container with the full configuration. There is no command to swap the image of a running container in place; new containers must instantiate from the new image.

Simple workflow when brief downtime is acceptable:

1. Record the old container's configuration.
2. Pull the new image.
3. Gracefully stop the old container.
4. Remove or rename the old container once rollback options are accounted for.
5. Launch the new container with matching volumes, networks, env, ports, and resource limits.
6. Inspect health and logs.

Illustrative example:

```bash
docker pull registry.example.com/orders/api:2.4.1

docker stop --time 30 api-service
docker rename api-service api-service-old

docker run -d \
  --name api-service \
  --restart unless-stopped \
  --memory=512m \
  --cpus=1.0 \
  -p 8080:8080 \
  --env-file ./api.env \
  --network app-net \
  -v orders-data:/var/lib/orders \
  registry.example.com/orders/api:2.4.1
```

Parameters above are examples. Before executing, cross-check the live container's real configuration. Do not pass `--env-file` if missing or wrong; protect secret files with strict access permissions.

If the new container binds the same host port `8080`, the old container must release that port before the new one binds. Thus, direct replacement incurs downtime. To verify the new container before shifting traffic, bind a temporary host port or use a separate network behind a proxy.

Keep the old container stopped during the allowed rollback window, paired with a clear cleanup policy. Do not run old and new containers simultaneously if both write to the same database or consume the same queues and risk conflicts.

## 14. Blue-Green Deployments or Proxy Traffic Shifting

To minimize downtime, launch the new version at a temporary endpoint and shift traffic after verification.

Model:

```mermaid
flowchart LR
    C["Client"] --> P["Reverse proxy"]
    P -->|Initially| B["Blue: old image"]
    P -. "After verification" .-> G["Green: new image"]
    G --> D["Database / shared services"]
    B --> D
```

Steps:

1. Keep the old version serving live traffic.
2. Start the new version on a separate port or network.
3. Verify health, startup, logs, metrics, and dependency connectivity.
4. Run smoke tests using test traffic or an internal route.
5. Switch the proxy/load balancer to the new version.
6. Monitor latency, error rates, throughput, and logs.
7. Once stable, drain and stop the old version.
8. If errors appear, switch the proxy back to the old version.

Blue-green requires enough capacity to run two versions concurrently during cutover. Database schemas and message formats must remain compatible so old and new versions coexist safely during traffic shift.

Never run two versions writing concurrently to a single volume unless the app supports concurrent access. For database migrations, prefer expand-and-contract: add backward-compatible schema changes first, deploy the new app, cut traffic over, and drop old schema elements in a later release.

## 15. Replacing Containers Across Multi-Replica Systems

When a service runs multiple replicas, ensure every replica ultimately runs the verified image digest.

With Compose, list replicas:

```bash
docker compose ps api
```

For each container, check image reference and image ID:

```bash
docker inspect --format \
  '{{.Name}} {{.Config.Image}} {{.Image}} {{.State.Status}}' \
  CONTAINER_ID
```

On platforms supporting rolling updates, configure batched rollouts, maximum unavailable replicas, and health/readiness probes. Each batch should:

- Create new containers/pods from the new digest.
- Wait for readiness checks to pass.
- Route traffic to new instances.
- Drain old instances.
- Monitor error rates and latency.
- Proceed to the next batch if metrics meet thresholds.

Single-host Docker Compose is not a cluster scheduler with Kubernetes- or Swarm-style rolling updates. With local Compose, design proxy cutovers or blue-green workflows if zero downtime is required.

After rollout, check every replica, node, and platform. A single forgotten container on an under-monitored host can continue handling requests or jobs with stale code.

## 16. Verifying New Containers Actually Run the Patched Image

After recreating containers, check status:

```bash
docker compose ps
docker compose logs --tail=100 api
```

Check health status:

```bash
docker inspect --format \
  'Status={{.State.Status}} Health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}} Image={{.Image}}' \
  api-container
```

Replace the container name with your actual container name. If multiple replicas exist, inspect each container or aggregate via script.

Verify image reference and digest:

```bash
docker inspect --format \
  'Configured={{.Config.Image}} ImageID={{.Image}}' \
  api-container

docker image inspect --format \
  '{{json .RepoDigests}}' \
  registry.example.com/orders/api:2.4.1
```

Cross-check container image ID/digest against the scanned artifact. A container's configured tag may look new while still requiring verification of the actual image ID and pulled digest.

Verify application behavior:

- Health check transitions to healthy.
- Key endpoints return expected responses.
- Logs show no startup or dependency errors.
- Latency/error rate metrics stay within thresholds.
- Workers pick up and finish jobs properly.
- Database connections and schemas remain compatible.
- Ports/networks/volumes operate as before.
- Security context—user, capabilities, and read-only filesystem—remains intact.

Then rescan the image or confirm scan reports match the exact deployed digest. Never scan a moved tag and assume running containers updated automatically.

## 17. Checking and Cleaning Up Old Containers

Once the new version is verified working, check for leftover old containers:

```bash
docker ps -a
```

If stopped old containers exist, remove them by verified identifier:

```bash
docker rm api-service-old
```

Do not delete data volumes when removing containers. `docker rm -v` can delete anonymous volumes attached to a container; omit `-v` unless confirmed data is disposable. Named volumes and bind mounts have independent lifecycles and must be inventoried before cleanup.

With Compose, old containers are normally replaced during recreation. Run `docker compose ps --all` to spot leftover containers and confirm they belong to the current project/service.

Cleanup must verify zero workloads remain on old images. Cross-check container inventories, registry digests, and deployment metadata across all hosts/clusters.

## 18. Rolling Back When a New Image Causes Issues

Rollback is integral to patching workflows. A patch can resolve a CVE while altering runtime, TLS, dependency, or database compatibility behavior.

Before rollout, keep:

- Known-good image digest.
- Previous release tag and scan report.
- Previous deployment configuration.
- Database migration/rollback plan.
- Traffic switchback procedure and responsible owner.

With Compose, restore the prior image reference in config or environment variables, then pull and bring up:

```bash
docker compose pull api
docker compose up -d --no-deps --force-recreate api
```

This assumes configuration was reverted to the previous release image. If the registry enforces immutable tags, pulling the old tag retrieves the exact old artifact. If deploying by digest, restore the saved digest.

With blue-green, switch the proxy back to the old version and drain the new one. With orchestrators, use platform rollout undo or redeploy the known-good revision.

Application rollbacks do not automatically roll back database schemas. Design migrations to be backward-compatible or maintain separate data recovery procedures. If an incompatible migration already ran, swapping images alone may fail to recover the system.

## 19. When No Patch Exists Yet for a CVE

Sometimes a package has no fixed version or the vendor has not shipped an update. Handle via these steps:

1. Verify the finding against official advisories and exact installed versions.
2. Confirm whether the package actually exists in the final image.
3. Look for a supported alternative version or another patched base image.
4. Consider removing the unnecessary component.
5. Reduce exposure by disabling vulnerable features, tightening privileges, or restricting network access.
6. Increase monitoring and detection for exploitation attempts.
7. Document a time-bound exception with approver, rationale, scope, and review deadline.
8. Watch advisories and rebuild once a patch ships.

Never fake a package version or mark a finding remediated merely because the scanner stops flagging it. If temporarily accepting risk, log it explicitly as a risk exception and retain a remediation plan.

## 20. Common Issues During Rebuilds and Container Replacement

**Build succeeds yet scanner still finds the old CVE.** Check base image digest, package manager, lockfile, and cache. Verify the scanner scanned the new image digest rather than a stale tag.

**New tag pulled yet container still runs old image.** Pulling only downloads an image; running containers do not update themselves. Recreate containers via Compose `up` or Docker CLI replacement.

**New container runs yet data disappeared.** Volumes/bind mounts may not have been re-attached, or previous data lived solely inside the writable layer. Check storage configs and backups before recreating.

**Application fails to start after package upgrade.** Check ABI changes, runtime versions, certificates, native libraries, permissions, and environment variables. Inspect logs and validate in staging before production rollout.

**Some replicas still run the old image.** Audit every host/node, service replica, autoscaling group, and worker. Compare image digests across all instances.

**Cannot start new container because port is busy.** The old container still binds the host port. Use controlled downtime or launch the new version on a temporary port behind a proxy.

**New container passes health checks yet requests fail.** Health checks may probe only process liveness or a trivial endpoint. Run smoke tests and check dependencies, auth, databases, networking, and application metrics.

**Image rolled back yet system still broken.** Database schemas, message formats, or persisted data may have changed. Verify migrations and data compatibility, not just image tags.

**Scan report mismatches running image.** Tie reports to digests and build IDs, verify container image IDs after deploy, and never rely on mutable tags.

## 21. Vulnerability Remediation and Container Replacement Checklist

### Before Rebuilding

- [ ] CVE, package, installed version, and fixed version identified.
- [ ] Identified whether the package resides in base image, build stage, or runtime stage.
- [ ] All affected containers/services/replicas identified.
- [ ] Current image tag, image ID, and digest recorded.
- [ ] Advisories, compatibility, and migration impacts reviewed.
- [ ] Rollback plan established.

### During Build

- [ ] Base image or dependencies updated with documented rationale.
- [ ] Lockfiles updated and committed to source control.
- [ ] Base images and package metadata refreshed appropriately.
- [ ] Secrets kept out of Dockerfiles and build arguments.
- [ ] Built for target platforms and runtime stages.
- [ ] New release tag created rather than relying on `latest`.

### Before Deploying

- [ ] Final image scanned by exact digest.
- [ ] SBOM checked and scan report stored.
- [ ] Functional, smoke, and compatibility tests passed.
- [ ] Image pushed to registry and digest verified.
- [ ] Configuration, secrets, volumes, networks, and resource limits prepared.
- [ ] Downtime window or blue-green/rolling plan evaluated.

### After Deploying

- [ ] All containers/replicas within release scope recreated.
- [ ] Effective image ID/digest verified on new containers.
- [ ] Health, logs, endpoints, and application metrics verified.
- [ ] Confirmed zero old replicas remain serving traffic.
- [ ] Scan report verified or matched against running digest.
- [ ] Old image and configs retained for rollback during required window.
- [ ] Remediation evidence recorded and finding closed per workflow.

## 22. Conclusion

Remediating container image vulnerabilities starts with identifying affected packages and versions, then updating base images, OS packages, or application dependencies in Dockerfiles and lockfiles. Build a new image from traceable inputs, scan the final artifact, generate an SBOM, and publish an immutable tag/digest. Running containers never absorb patches automatically; you must recreate or deploy new instances from verified images.

After replacing containers, verify actual image digests, health, logs, metrics, and all replicas. For high-availability services, use proxies or rolling/blue-green strategies to shift traffic safely. Retain previous release images and rollback plans, and store scan reports, SBOMs, build IDs, and deployment records to prove the vulnerability was remediated on the exact running artifact.
