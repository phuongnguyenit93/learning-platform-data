# Package Pull Failures or Missing Runtime Components

A deployment can fail before the application even starts because a node cannot pull the image/package, the registry rejects authentication, connections time out, or the artifact does not exist. Another scenario is when the package downloads and the container starts, yet the process exits immediately due to missing runtime, system libraries, certificates, configuration, or required permissions.

These two failure groups often appear close together in a pipeline, yet they require separate diagnosis. Package pull failures occur during artifact resolution, authentication, transfer, or unpacking. Missing runtime component failures occur when the runtime initializes the process or the application loads dependencies. Simply restarting the Pod or re-running the pipeline without identifying the failing stage can cause the incident to recur and increase recovery time.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, deployment incident handling must start with evidence: identifying which component failed, which node or environment is affected, which artifact identity is requested, and at which step the error appeared. Then inspect registry, network, authentication, artifact/platform compatibility, and runtime prerequisites in order. Remediation must have clear scope, be verifiable, and have a rollback path.

## 1. Identifying the exact failing stage

Initial error messages usually indicate where in the deployment lifecycle the incident sits. A Pod not being Ready does not automatically mean the image failed to pull; a container restarting repeatedly does not necessarily point to the registry either.

The lifecycle can be broken into stages:

1. **Resolve:** the system reads the package reference, tag, digest, or version.
2. **Authenticate:** the runtime obtains credentials and authenticates with the registry/repository.
3. **Connect:** the node connects to the registry, proxy, or package repository.
4. **Download:** layers or packages are transferred.
5. **Verify:** digest, signature, checksum, or metadata are validated.
6. **Unpack:** the artifact is extracted into runtime storage.
7. **Create:** the runtime creates the container/process and attaches filesystems, network, and mounts.
8. **Start:** the entrypoint or executable is invoked.
9. **Initialize:** runtime, libraries, and configuration are loaded.
10. **Ready:** health/readiness conditions pass and the workload can receive traffic.

A failure in an earlier step prevents later steps from ever starting. Identify the last succeeded step before altering configuration.

### Common symptoms

| Symptom | Likely involved stage | Evidence to inspect |
|---|---|---|
| ImagePullBackOff | Resolve, auth, connect, or download | Pod events, registry response, node network |
| ErrImagePull | Image pull failure | Detailed message from kubelet/runtime |
| NotFound / manifest unknown | Resolve or registry | Repository, tag, digest, retention |
| Unauthorized / denied | Authentication/authorization | Identity, token scope, repository permissions |
| TLS handshake error | Secure connection | CA trust, certificates, proxy, system clock |
| i/o timeout / connection refused | Network | DNS, egress, firewall, proxy, registry health |
| no space left on device | Download/unpack/storage | Node disk, image filesystem, inodes |
| exec format error | Start/platform | CPU architecture, binary format, entrypoint |
| shared library not found | Initialize | Dynamic libraries and runtime image |
| runtime version unsupported | Initialize | Runtime version, package metadata |
| CrashLoopBackOff | Start or initialize | Container logs, exit code, previous logs |
| CreateContainerConfigError | Create | Secret, ConfigMap, volume, security context |
| Running but NotReady | Ready | Readiness probe, dependencies, and startup state |

States such as ImagePullBackOff or CrashLoopBackOff represent aggregated results across multiple attempts. Read the underlying events and logs to pinpoint the specific cause.

## 2. Stabilizing the incident and preserving evidence

When a deployment impacts production, the top priority is limiting blast radius. Avoid simultaneously changing the image, secrets, nodes, network policies, and runtime config, as doing so destroys the ability to isolate the cause.

Initial workflow:

1. Identify the service, environment, release ID, and error start time.
2. Determine the number of affected replicas, nodes, regions, and cohorts.
3. Pause rollout or promotion if errors are spreading.
4. Keep the stable version serving traffic if still capable.
5. Collect events, logs, status, image references, and node conditions.
6. Record the applied digest/package version and configuration.
7. Classify whether it is an artifact pull error or a runtime error after the artifact was downloaded.
8. Change only one factor with a clear hypothesis, then verify the result.

Do not delete Pods, nodes, or caches at the outset if doing so destroys evidence. Restarts can wipe old events or cause the scheduler to pick a different node. If a restart is needed for recovery, capture the necessary data first.

### Determining scope

Ask the following questions:

- Is only one Pod failing or are all replicas failing?
- Is only one node, one subnet, or the entire cluster affected?
- Is only one image/repository failing or all packages?
- Is only production affected or staging as well?
- Only the new version or old versions too?
- Did errors start after a change to an image, credential, CA, proxy, node image, or policy?
- Can other workloads on the same node pull packages?

If only a single node fails, prioritize inspecting node runtime, disk, DNS, and egress. If all nodes fail against the same repository, examine the shared registry, identity, and policies.

## 3. Verifying package identity before checking network

The package reference must point to an existing artifact with the exact expected content. An incorrect image string or package version cannot be fixed by restarting.

For container images, inspect thoroughly:

- Registry hostname.
- Repository path.
- Tag or digest.
- Image index/platform if multi-architecture.
- Repository access permissions.
- Artifact retention and replication.
- Corresponding build/publish run.

Example image references:

~~~text
registry.example.com/platform/orders-api:2.4.1
registry.example.com/platform/orders-api@sha256:0123456789abcdef...
~~~

Tags are human-readable but can be overwritten. Digests uniquely identify exact content and confirm the runtime pulls the approved artifact.

### Common identity errors

- Wrong hostname or repository path.
- Wrong tag generated by an incorrect pipeline naming step.
- Digest copied with missing characters or belonging to another repository.
- Artifact purged by retention policy.
- PR updated configuration, yet the image has not been published.
- Registry mirror has not yet synced the new digest.
- Manifest references the wrong chart/package version.
- Tag exists, but lacks a manifest for the node's architecture.

Do not switch the tag to `latest` just to make Pods run. That masks identity errors and makes subsequent deployments non-reproducible.

### Inspecting artifacts from an appropriately privileged environment

Use the registry UI, API, or a securely configured CLI to verify that the repository, tag, and digest exist. Do not pass tokens in command arguments or print credentials in logs. Check both the origin registry and any mirror the nodes actually access.

If the registry returns a different digest than the release record, halt promotion and verify artifact provenance before proceeding.

## 4. Are the registry and package repository available?

An image may exist yet nodes cannot download it because the registry or package repository is unavailable.

Check:

- Is the registry endpoint operational?
- Are both API and blob storage equally reachable?
- Is the registry undergoing maintenance or experiencing an outage?
- Is the repository quarantined or blocked by policy?
- Has the artifact been replicated to the target region?
- Have rate limits or quotas been exceeded?
- Does the registry mirror/cache hold stale metadata?
- Do DNS records point to the correct endpoint?

### Distinguishing metadata requests from layer downloads

Some registries return metadata successfully, yet when the runtime fetches blobs/layers, it connects to a different object storage or CDN host. Therefore, successfully testing the primary registry endpoint does not prove all download endpoints are reachable.

Inspect registry, proxy, and runtime logs to identify which URL/host failed. Strip query tokens or signed URLs before sharing logs.

### Rate limits and quotas

If many nodes pull a large image simultaneously, the registry may enforce rate limits. If storage or bandwidth quotas are constrained, downloads may slow down or fail mid-transfer.

Potential mitigations include:

- Limiting pull concurrency.
- Using a registry mirror/cache close to the cluster.
- Pre-pulling artifacts on a controlled schedule.
- Reducing image size.
- Optimizing layers for better cache sharing.
- Increasing quotas or capacity through proper procedures.
- Avoiding having all nodes re-download the entire image after every release.

Do not raise retries indefinitely while the registry is throttling. Retries with backoff and jitter avoid adding extra load.

## 5. Checking DNS, egress, proxy, and firewall

DNS or network issues typically present as timeouts, connection refused, or hostname resolution failures.

Trace along the actual path from the node:

1. Can the node resolve the registry hostname?
2. Is the DNS resolver reachable and returning accurate records?
3. Does a route to the target IP exist?
4. Do firewalls/security groups/network policies permit egress?
5. Is a proxy configured for the container runtime?
6. Does the proxy allow both the registry and blob storage hostnames?
7. Is TLS inspection replacing the certificate chain?
8. Are connections being reset by NAT, load balancers, or middleboxes?

### Testing from the right execution environment

A successful `curl` on a laptop does not prove production nodes can connect. Nodes may reside in a different subnet, use different DNS, or route through a dedicated proxy.

Diagnostics should run from the node, an approved debug environment, or an admin tool sharing the same network path. Keep secrets out of commands. Avoid opening wide egress to the entire Internet just to test; identify the required hostnames and ports and adjust per policy.

### Proxy configuration

Container runtimes often maintain separate proxy configurations from an operator's shell. Setting `HTTP_PROXY`/`HTTPS_PROXY` in a terminal does not necessarily alter proxy settings for `containerd`, `CRI-O`, or the Docker daemon.

Check:

- Proxy service and port.
- Whether `NO_PROXY` properly includes internal registries or cluster endpoints.
- Whether the proxy supports `CONNECT` and required response sizes.
- Whether the proxy blocks registry redirects or blob hosts.
- Whether the runtime has picked up the new configuration after a controlled restart.

Do not restart runtimes cluster-wide just to test proxy changes. Identify affected nodes, apply controlled changes, and check other workloads on the node.

## 6. TLS, certificates, and system clock

Private registries typically use TLS. Certificate errors may stem from missing CAs, expired certificates, hostname mismatches, or skewed node clocks.

Check:

- Is the certificate chain complete?
- Is the certificate still valid (not expired)?
- Does the Subject Alternative Name match the hostname?
- Is the internal CA present in the runtime's trust store?
- Is a proxy substituting the certificate?
- Is the system clock/NTP accurate on the node?
- Does the runtime use a separate trust store?

### Do not disable TLS verification as a long-term fix

Disabling TLS verification can expose credentials and artifacts or allow tampering in transit. It is not a valid production fix.

If a CA is missing, install the proper CA into the trust store used by the runtime, verify its fingerprint and certificate chain, and re-verify. Do not use insecure registry settings as a lingering workaround.

### Certificate rotation

After a registry certificate is rotated, older nodes may still hold the old CA bundle. Determine the rotation timestamp, which nodes received the new CA, and whether runtime components need a reload/restart. Roll out node updates in batches and monitor impact.

## 7. Registry authentication and authorization

Unauthorized or denied errors typically point to incorrect credentials, expired tokens, or lacking permissions on the specific repository.

Check:

- Which identity is performing the pull: node identity, kubelet credential provider, or `imagePullSecret`?
- Have credentials expired?
- Does the token have pull/read scope for the exact repository?
- Does the repository path align with policy?
- Is the Secret located in the Pod's namespace?
- Does the Pod's ServiceAccount attach the appropriate `imagePullSecrets`?
- Is the credential provider functioning on the node?
- Do token exchange or workload identity trust policies match?

### Kubernetes imagePullSecrets

An `imagePullSecret` must exist in the same namespace as the Pod and have the proper type/format. Inspect metadata without printing secret contents:

~~~bash
kubectl get pod orders-api-7c9f -n production \
  -o jsonpath='{.spec.imagePullSecrets[*].name}'

kubectl get secret registry-credentials -n production \
  -o jsonpath='{.type}'
~~~

Do not run commands that dump full Secret YAML or decode credentials into terminal/logs. If you must verify a secret, check its name, type, key presence, and access rights using approved tools without displaying values.

Pods may use the default ServiceAccount or a dedicated ServiceAccount. Inspect the actual Pod spec and ServiceAccount rather than assuming all workloads share the same identity.

### Least privilege

Pull credentials only need read permissions for required artifacts. Do not use tokens with push, delete, or admin rights when the workload only pulls. Separate credentials by environment/repository so revoking one token does not disrupt the entire system.

## 8. Checking architecture and platform compatibility

An artifact may exist and download successfully yet fail to execute on the node due to mismatched CPU architecture or OS/ABI.

Examples:

- Image only contains `linux/amd64`, but the node is `linux/arm64`.
- Binary compiled for ARM running on `x86_64`.
- Executable uses instructions unsupported by the target CPU.
- Windows image scheduled onto a Linux node or vice versa.
- Image index lacks a manifest for the required platform.

### Multi-architecture images

An OCI image index can reference multiple platform manifests. The runtime selects the manifest matching the node. Verify that the image index includes platforms corresponding to all node pools permitted to run the workload.

Do not assume the same tag guarantees valid images across all architectures. A tag may exist while its `arm64` manifest is missing.

### Verifying node and image

In Kubernetes, view node architecture and OS:

~~~bash
kubectl get nodes \
  -L kubernetes.io/arch,kubernetes.io/os
~~~

Inspect image metadata using registry tools or appropriate OCI utilities. If the workload supports only one platform, define explicit `nodeSelector`/affinity and ensure the matching node pool has capacity.

### Exec format error

An `exec format error` typically indicates the executable is incompatible with the kernel/architecture or file format. Check binary format, shebang, line endings, and platform before altering runtime configuration.

Do not resolve this by forcing scheduling onto a random node. Confirm the image is built for the right target platform or adjust scheduling to match actual support.

## 9. Disk, inodes, and image unpacking

A node may download layers yet fail to unpack them because disk space or inodes are exhausted. Some runtimes also require temporary space to hold both compressed layers and extracted filesystems.

Check:

- Free space on the filesystem storing container images.
- Remaining inodes.
- Unused old image layers.
- Container logs and writable layers.
- Ephemeral storage requests/limits.
- Node disk pressure conditions.
- Runtime snapshotter and storage backend.

Example Linux node checks:

~~~bash
df -h
df -i
~~~

In Kubernetes, inspect node conditions and events:

~~~bash
kubectl describe node worker-01
kubectl get events -A --sort-by=.lastTimestamp
~~~

Do not manually delete runtime or snapshotter directories to free space. Use the container runtime's garbage collection and maintenance procedures. Accidentally deleting referenced layers can corrupt running containers.

### Oversized images

Large images lengthen pull times and raise timeout risks. Reduce size via multi-stage builds, appropriate base images, stripping build tools from runtime images, and removing unnecessary files. Do not strip CA certificates, timezone data, or runtime libraries that the application actually needs.

## 10. Package downloads successfully, yet container fails to start

Once pull and unpack succeed, shift focus to startup checks. Common symptoms:

- Container creates and exits with a non-zero exit code.
- `CrashLoopBackOff`.
- Executable does not exist.
- Permission denied.
- Shared library not found.
- Runtime version does not support the application.
- Wrong entrypoint or command.
- Missing config/secret/volume.
- Process cannot bind port or reach dependencies.

Collect logs from both the current and previous runs:

~~~bash
kubectl logs orders-api-7c9f -n production
kubectl logs orders-api-7c9f -n production --previous
kubectl describe pod orders-api-7c9f -n production
~~~

Not all containers produce logs. If the runtime cannot start the process, inspect Pod events and node runtime logs under authorized access.

### Distinguishing image pull vs. application crash

- `ImagePullBackOff`: container does not yet have an image to run.
- `CreateContainerError`: runtime cannot create the container.
- `CrashLoopBackOff`: container started but exits repeatedly.
- `Running/NotReady`: process is still running, but readiness conditions are not met.

Misdiagnosing the stage leads to fixing the wrong layer. For example, changing the readiness probe will not fix an image pull error; swapping registry credentials will not resolve a missing shared library after the process starts.

## 11. Runtime version and application dependencies

Every application has runtime requirements. For example:

- Java applications need an appropriate JRE/JDK version.
- Node.js applications need a Node runtime compatible with syntax and native modules.
- Python applications need matching interpreter versions and wheels.
- .NET applications need a runtime/framework matching the build target.
- PHP/Ruby/Go applications have specific runtime or native dependency requirements.

### Runtime mismatch

A package may be built against a newer version than the runtime inside the image. The application will error on startup, while loading assemblies/modules, or when executing unsupported syntax/APIs.

Check:

- Runtime version inside the image.
- Build target vs. runtime target.
- Package lockfiles and dependency metadata.
- Whether native extensions were compiled for the right runtime ABI.
- Whether the base image includes the right runtime packages.
- Whether build stage and runtime stage share a compatible ABI.

Do not install a new runtime directly into a running container to patch production. Changes must be packaged into a new artifact, tested, and released through the pipeline.

## 12. Shared libraries and native dependencies

Some executables depend on system libraries such as OpenSSL, `libstdc++`, ICU, `libgcc`, `zlib`, or database client libraries. A successful build does not guarantee the runtime image contains all necessary libraries.

Common errors:

- `cannot open shared object file`.
- `version GLIBC_x.y not found`.
- `symbol lookup error`.
- Library architecture mismatch.
- Native module load failed.

### Distinguishing glibc and musl

A binary compiled in a `glibc` environment may not run on a `musl`-based image if the binary or its dependencies require the `glibc` ABI. Alpine images typically use `musl`; some packages need specific compatible variants.

Build in an environment compatible with the target runtime, or use a base image with the appropriate ABI. Do not assume all Linux images share the same `libc`.

### Verifying dependencies

For trusted Linux binaries, tools like `readelf` or `ldd` can help inspect dynamic dependencies. Analyze only binaries from trusted sources; do not run `ldd` on untrusted executables because certain implementations can execute code during inspection.

For Java/Node/Python, inspect native modules, shared objects, and runtime loaders in ways appropriate to the ecosystem.

## 13. Missing OS packages and system utilities

An application may rely on components not bundled inside language packages:

- CA certificates for HTTPS calls.
- `tzdata` for timezone handling.
- Shells or command utilities invoked by the entrypoint.
- Fonts or locale data.
- Database client libraries.
- DNS utilities or resolver configuration.
- Users/groups and writable directories.
- Kernel capabilities or device interfaces.

### Minimal base images

Distroless or minimal images reduce attack surface, but may omit shells, package managers, `curl`, or debug utilities. This is not automatically a bug; applications must be designed to run without relying on absent utilities.

Do not manually install packages inside production containers just to run a diagnostic command. Use ephemeral debug containers or approved diagnostic images when tools are needed.

### CA certificates and timezones

If an application makes HTTPS calls without a CA bundle, errors may appear as certificate verification failures. Missing `tzdata` can skew timestamps or business schedules. Identify genuine requirements and include them reproducibly in the image.

## 14. Entrypoint, command, shell, and file permissions

Container runtimes use image metadata and Pod/manifest commands to start processes. Wrong entrypoints or commands can cause immediate container exits.

Check:

- `ENTRYPOINT` and `CMD` in the image.
- Command/args overridden in the manifest.
- Whether the executable or script file exists in the filesystem.
- Whether the shebang points to an existing interpreter.
- Whether scripts use proper line endings.
- Whether the file has execute permissions.
- Whether the process user/group has read and execute permissions.
- Whether the working directory exists.

For example, a script with a `/bin/bash` shebang will fail immediately on startup if the base image lacks Bash. If the image only provides `/bin/sh`, the script must be compatible or a suitable base image selected.

### Non-root execution

Containers typically run as non-root users to minimize privileges. If the application needs to write to `/app/logs` or `/data` while those directories are root-owned and non-writable, the process may exit with `Permission denied`.

Prefer setting ownership/permissions during image build and defining explicit `securityContext`. Do not run containers as root as a default fix. When writable volumes are needed, configure permissions and `fsGroup` per platform guidelines, then verify actual permissions.

## 15. Config, Secrets, volumes, and environment

A valid image still fails to run if the environment lacks mandatory configuration.

Check:

- ConfigMap or config file exists in the namespace.
- Secret reference has the right name/key and the workload identity has read access.
- Required environment variables are supplied.
- Volume mount paths match application config.
- File permissions on mounted volumes.
- PVC is Bound and mountable.
- Config version is compatible with the artifact.
- Endpoint/region/database values match the environment.

In Kubernetes, `CreateContainerConfigError` may indicate a missing Secret or ConfigMap. Mount failures may appear in Pod events before the process starts.

Do not print Secret values during diagnosis. Only verify object existence, required key presence, access rights, and version; if credential validation is needed, use procedures that do not expose values.

### Config drift across environments

If staging runs fine while production lacks a runtime component, the two environments may use different images or node pools. Compare artifact digests, config revisions, runtime classes, node OS, and identities rather than comparing only application-level YAML.

## 16. Kernel, container runtime, and node prerequisites

Some workloads require specific kernel or runtime features:

- cgroup version or controllers.
- seccomp profiles and Linux capabilities.
- Syscalls or kernel features.
- GPU/device plugins.
- FUSE, eBPF, or shared memory.
- RuntimeClass or sandboxed runtimes.
- Architecture and kernel modules.

Failures may appear on container start or when the application accesses devices. Inspect the node pool, kernel version, container runtime version, and cluster policies.

Do not disable seccomp/AppArmor or grant `privileged` access just to make errors disappear. Identify the required syscall/capability, assess risk, and grant least-privilege access per policy.

### Node image and runtime upgrades

A node OS or container runtime update can alter CA bundles, `libc`, kernel, storage drivers, or runtime behavior. If incidents begin after a node image upgrade, compare those components and validate node pools incrementally.

## 17. Diagnostic tools in Kubernetes

A basic set of read-only status commands:

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod orders-api-7c9f -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl get nodes -o wide
kubectl describe node worker-01
~~~

These commands help determine:

- Which node the Pod is scheduled on.
- Container state and reason.
- Image reference.
- `ImagePullSecrets` and `ServiceAccount`.
- Events from scheduler, kubelet, and volume controller.
- Node conditions such as `DiskPressure` or `MemoryPressure`.

View logs when the process has started:

~~~bash
kubectl logs orders-api-7c9f -n production
kubectl logs orders-api-7c9f -n production --previous
~~~

If node-level container runtime inspection is needed, use approved administrative tools and permissions, such as `crictl` or container runtime journal logs. Do not share outputs containing tokens, private registry URLs with credentials, or sensitive data.

### Do not mutate the cluster during read-only diagnosis

Commands like `get`, `describe`, `logs`, and `events` support evidence collection. Operations like deleting Pods, rollout restarts, draining nodes, pruning image caches, or editing Secrets carry impact and require verified hypotheses and proper operational procedures.

## 18. Diagnostic table for common errors

| Error | Common causes | First check | Remediation direction |
|---|---|---|---|
| manifest unknown | Wrong tag/digest or artifact unpublished | Registry manifest and release record | Fix package identity, publish correct artifact |
| repository not found | Wrong path or permissions hiding repository | Repository path and registry policy | Fix path/permissions |
| unauthorized | Expired token or missing pull scope | Identity, expiry, repository permissions | Issue short-lived credential with proper scope |
| TLS unknown authority | Missing CA or proxy substituting certificate | Node/runtime trust store | Install proper CA and verify chain |
| DNS lookup failure | Resolver or record failure | DNS from node | Fix DNS/path per policy |
| connection timeout | Egress, firewall, proxy, or registry outage | Network path and endpoint | Restore bounded connectivity |
| rate limit | Pull burst or quota | Registry response and pull concurrency | Backoff, cache/mirror, quota |
| no space left | Disk/inode exhausted | Node storage conditions | Runtime GC, expand storage |
| unsupported platform | Missing manifest for architecture | Node arch and image index | Build/publish matching platform |
| exec format error | Wrong platform binary/entrypoint | ELF format, shebang, image platform | Build for right target or fix entrypoint |
| library not found | Runtime image missing shared library | Startup logs and dependency list | Add missing dependency to image |
| runtime unsupported | Runtime version mismatches build | Runtime/build targets | Use compatible runtime |
| permission denied | User/group or volume mode | Security context and filesystem | Fix least-privilege ownership/mode |
| config missing | Missing Secret/ConfigMap/env/volume | Pod events and config references | Provide right config, keep secrets safe |
| readiness timeout | Dependency/startup not met | App logs, probes, and dependency health | Fix startup or readiness contract |

This table is a starting point. A failure can have multiple simultaneous causes; confirm via events/logs and actual state before making changes.

## 19. Workflow for resolving package pull failures

An actionable workflow:

1. Record the full image reference and release ID.
2. Confirm the tag/digest exists in the registry.
3. Verify the repository path and registry endpoint.
4. Verify pull identity and permission scope.
5. Check Secret/ServiceAccount or credential provider if using Kubernetes.
6. Test DNS, egress, proxy, and TLS from the failing node.
7. Check rate limits, registry availability, and mirror replication.
8. Check disk/inodes and runtime storage.
9. Confirm platform/architecture has a matching manifest.
10. Perform a controlled attempt after fixing the cause.
11. Verify the Pod pulled the right digest and reached Ready.
12. Monitor remaining nodes/replicas before expanding rollout.

If only one node is failing, workloads can be shifted to healthy nodes per policy after collecting evidence. Do not drain nodes en masse without checking capacity and impact on other workloads.

## 20. Workflow for resolving missing runtime components

When the artifact pulls successfully yet the process fails to start:

1. Identify exit code, reason, and previous run logs.
2. Confirm image digest and architecture.
3. Inspect entrypoint, command, args, and working directory.
4. Inspect runtime version and package target.
5. Check shared libraries/native dependencies.
6. Check OS packages such as CA bundle, `tzdata`, or shell if needed.
7. Check user/group, permissions, and writable paths.
8. Check Secrets, ConfigMaps, environment, and volumes.
9. Check kernel/runtime features and security policies.
10. Reproduce the failure using the exact same artifact in an equivalent environment.
11. Build a new image with declared dependencies and pinned versions.
12. Run startup tests, smoke tests, and security scans before redeploying.

Do not manually install packages inside a running container and treat it as a complete fix. Changes must be recorded in the Dockerfile/build manifest or package definition so future builds are reproducible.

## 21. Choosing recovery actions and rollback

Not every failure calls for rolling back the artifact. Choose actions by root cause:

- **Wrong package reference:** fix desired state back to a verified digest.
- **Unpublished artifact:** halt promotion, finish build/publish, and verify supply chain.
- **Expired credential:** issue a new properly scoped credential without changing the image.
- **Registry/network outage:** pause rollout, keep current workloads running, restore download path.
- **Node disk pressure:** handle storage per runtime procedures and capacity plans.
- **Missing runtime dependency in new image:** roll back to a compatible image or ship a fixed image.
- **Missing config/secret:** restore the right version of config/identity without logging secrets.
- **Platform mismatch:** fix image build target or adjust scheduling to supported platforms.

### When to roll back?

Rollback is suitable when the new artifact introduces errors and the prior version remains compatible with current schemas, messages, and data. If the outage is caused by the registry being down, rollback might fail if nodes must pull the old image from the same broken registry; verify whether the old image is cached or available on a working mirror.

If the old artifact is incompatible with modified data, prefer a planned forward fix or bridge version. Do not roll back blindly simply because new Pods are not Ready.

### Keeping recovery artifacts ready

Registry retention must preserve currently running digests and digests within the rollback window. For critical environments, pre-cache or replicate approved artifacts to target regions before rollout. Test pulling older artifacts during recovery drills instead of discovering during an incident that they were purged.

## 22. Example: ImagePullBackOff due to insufficient registry permissions

Suppose `orders-api` is updated to a new digest in production. Pods enter `ImagePullBackOff`. Events show the registry returned `Unauthorized`.

Investigation sequence:

1. Confirm the image reference matches the repository and digest in the release record.
2. Check that the registry holds the artifact and the repository is not quarantined.
3. Identify which ServiceAccount the Pod uses.
4. Verify that referenced `imagePullSecrets` exist in the namespace.
5. Verify credentials are valid and carry pull scope for the exact repository.
6. Check for recent token rotations around deployment time.
7. Issue new read-only credentials via the secret manager or credential provider.
8. Update the Secret reference per procedure without printing values.
9. Recreate Pods via the rollout controller and verify image pulls succeed.
10. Verify runtime image identity matches the digest, readiness passes, and smoke tests succeed.

Do not switch the image to a public tag or grant global registry permissions to bypass authentication failures. Fix identity and permissions at the exact boundary.

## 23. Example: Container starts but lacks a shared library

Suppose the new `report-worker` image pulls and starts, yet the process exits with a missing `libssl` error. Staging works while production fails.

Investigation:

1. Verify whether staging and production share the exact same digest.
2. Check if production runs on a different node/platform.
3. Read startup logs and determine which executable or native module needs the library.
4. Inspect the base image and package manifest of the runtime stage.
5. Verify whether the missing library existed in the build stage but was not copied/installed into the runtime stage.
6. Check the ABI and OpenSSL version required by the binary.
7. Update the Dockerfile/runtime image to install the proper supported package version.
8. Build a new artifact, run startup/integration tests on the matching platform.
9. Scan and publish the artifact, pinning the new digest in config.
10. Perform a controlled rollout and verify the process reaches Ready.

Do not copy random libraries from production nodes into containers. Declare dependencies in the image build so artifacts remain reproducible and auditable.

## 24. Prevention: making artifacts and runtimes self-describing

A good image should define a clear runtime contract:

- CPU architecture and OS platform.
- Runtime/interpreter version.
- System package and shared library requirements.
- Entrypoint, command, and working directory.
- Required user/group and permissions.
- Ports and protocols.
- Environment/config requirements.
- Volume/mount requirements.
- Health/readiness behavior.
- Resource requests/limits and kernel features if any.

Metadata and SBOMs can be attached to the digest. An SBOM documents which packages reside inside the image; provenance traces how the artifact was built. This evidence helps pinpoint missing dependencies without guessing from terse logs.

### Build once, promote the same digest

Build the artifact once, then promote the tested digest across staging and production. If production requires a different artifact, that constitutes a new release needing re-testing and re-verification.

Do not rebuild separate images per environment if the goal is to ensure identical tested content. Environment-specific runtime configuration should be injected via config/secret references rather than baking credentials into images.

### Pre-deployment preflight checks

Pipelines can validate:

- Artifact digest exists.
- Manifest supports target node pool platforms.
- Signature/provenance satisfies policy.
- Image pull identity has repository read access.
- Registry mirror replication has completed.
- Runtime contract and required configs are declared.
- Image boots successfully in an equivalent test environment.
- Image size and startup time remain within operational limits.

Preflight checks do not eliminate all deploy-time network incidents, but they catch configuration and artifact flaws early.

## 25. Testing runtime compatibility

A pipeline should test artifacts in a production-like environment:

- Run the exact digest instead of rebuilding from source.
- Use the same architecture and OS family.
- Run with an equivalent non-root user.
- Apply a similar security context.
- Supply test config/secret references.
- Verify mounted paths and permissions.
- Verify startup, readiness, and graceful shutdown.
- Call dependencies across equivalent network policies.
- Run smoke/integration tests and inspect logs.

If production spans multiple node pools or platforms, test every supported platform. An image passing on `amd64` does not prove `arm64` works.

### Dependency checks in CI

Gates can include:

- Validating Dockerfiles/build definitions.
- Scanning images and SBOMs.
- Checking package/runtime versions.
- Verifying dynamic libraries.
- Checking entrypoint existence and executability.
- Testing non-root startup.
- Checking CA trust and timezone if needed.
- Testing with missing config to confirm clear error messages.
- Verifying the image contains no secrets or unnecessary build tools.

## 26. Observability and alerting for pull/startup failures

Track metrics and events by service, release, node pool, and registry:

- Number of Pods in `ImagePullBackOff`/`ErrImagePull`.
- Pull failure rate by registry/repository.
- Image download and unpack duration.
- Registry request errors/rate limits.
- Node disk pressure and image filesystem usage.
- Container create/start failures.
- `CrashLoopBackOff` and restart counts.
- Startup duration and readiness latency.
- Runtime dependency errors.
- Number of affected nodes/platforms.

Alerts should distinguish localized issues from widespread outages. A single Pod retrying briefly may not require a major incident; all new workloads failing to pull production images warrants a high-severity alert.

Attach release IDs and digests to events/logs so teams know which change is implicated. Avoid high-cardinality labels like Pod UID or request ID in metric aggregations unless necessary.

## 27. Common mistakes during incident handling

- **Only restarting Pods:** does not fix registry permissions, artifact identity, or missing dependencies.
- **Trying `latest`:** masks version errors and breaks reproducibility.
- **Disabling TLS verification:** opens the door to man-in-the-middle attacks.
- **Granting overly broad registry permissions:** quick fix that creates security exposure.
- **Printing Secrets to debug:** turns a deploy incident into a credential leak incident.
- **Testing from a laptop and concluding node networking is fine:** ignores subnet/proxy/DNS differences.
- **Manually deleting runtime caches:** risks corrupting active snapshots.
- **Installing packages inside running containers:** unsustainable fix absent from the artifact.
- **Arbitrarily swapping base images:** can introduce new ABI/runtime mismatches.
- **Ignoring architecture:** tag exists on the image, yet the node's platform manifest is missing.
- **Skipping disk/inode checks:** layers download partially or fail to unpack.
- **Reading only current logs:** misses previous container crash logs.
- **Rolling back images without checking data:** old version may be incompatible with new schema.
- **Failing to retain old artifacts:** when rollback is needed, the digest was already purged by registry retention.
- **Changing multiple variables at once:** destroys the ability to isolate root cause.

## 28. Checklist for handling package pull or missing runtime component issues

### Identify and preserve evidence

- [ ] Record release ID, service, environment, and start time.
- [ ] Identify affected Pods/nodes/regions and blast radius.
- [ ] Distinguish pull, unpack, create, start, initialize, and readiness stages.
- [ ] Collect Pod events, current/previous logs, and node conditions.
- [ ] Pause rollout if errors are spreading.

### Package and registry

- [ ] Repository, tag/digest, and release record match.
- [ ] Artifact exists and is not deleted by retention or quarantined.
- [ ] Registry and mirrors are healthy; replication is complete.
- [ ] Identity holds properly scoped pull permission.
- [ ] Secret/ServiceAccount/credential provider is properly referenced.
- [ ] DNS, egress, proxy, firewall, and TLS operate properly from the node.
- [ ] Rate limits, quotas, and registry capacity checked.
- [ ] Node has sufficient disk/inodes to pull and unpack.

### Platform and runtime

- [ ] Image has a manifest for the target OS/architecture.
- [ ] Runtime version is compatible with the build target.
- [ ] Entrypoint, command, shebang, and working directory are valid.
- [ ] Shared libraries/native dependencies are present with matching ABI.
- [ ] Required CA bundles, timezone data, and OS packages are included.
- [ ] User/group and filesystem permissions are appropriate.
- [ ] Kernel features, RuntimeClass, and security policies are compatible.
- [ ] Required Secrets, ConfigMaps, environment variables, and volumes are ready.

### Remediation and verification

- [ ] Each change has a clear hypothesis and scope.
- [ ] No credentials printed or TLS disabled to work around errors.
- [ ] New artifact built/tested instead of patching running containers.
- [ ] Rollback evaluated alongside database/message compatibility.
- [ ] Runtime pulls the right digest and workloads reach Ready.
- [ ] Smoke tests and business guardrails pass.
- [ ] Root cause, remediation, and prevention recorded.

## Conclusion

When packages fail to pull, inspect in order: package identity, registry availability, authentication, network/TLS, platform compatibility, and node storage. When the package downloads yet the process fails to run, shift to checking runtime version, shared libraries, OS packages, entrypoint, permissions, config/secrets, volumes, and kernel prerequisites.

Accurately distinguishing the failing stage prevents ineffective actions like repeated restarts, mutable tags, or manual package installs inside containers. Preserve evidence, make controlled changes, verify digests and runtime readiness, and retain recovery artifacts within the rollback window. When runtime contracts, dependencies, identities, and preflight checks are validated in CI, many incidents can be caught before a release ever reaches production.
