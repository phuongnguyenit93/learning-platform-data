# Container Images and Least-Privilege Execution

A verified Keycloak image needs to be paired with a least-privilege execution model. An image with a clear origin that runs as privileged still creates a large attack surface; a container running non-root that embeds production credentials in an image layer still leaks secrets when the image is read.

The goal is to know the exact artifact running, what the process is allowed to access, and which permissions are genuinely required for identity functions. Privilege reduction must be tested against startup, login, MFA, tokens, and related operational tasks.

This lesson opens the **Kubernetes Deployment** chapter, focusing on the image, security context, filesystem, ServiceAccount, and permission boundaries of a Keycloak workload. The content applies to a general identity platform, independent of the language or framework of integrated applications.

## 1. Distinguishing Permission Layers

| Layer | What It Governs | Examples |
|---|---|---|
| Image contents | Code, providers, themes, and tools in the artifact | Keycloak version, packaged extensions |
| Linux process | UID/GID, capabilities, syscalls, and filesystem | Non-root, dropping unnecessary capabilities |
| Kubernetes workload | Volumes, host namespaces, container configuration | No host filesystem mount, non-privileged |
| Kubernetes API | Which APIs the workload may call | ServiceAccount and RBAC |
| Network | Where the workload sends traffic to and receives traffic from | Proxy, database, LDAP/IdP per design |
| Application credentials | Permissions at external systems | Database account, SMTP, keystore |
| Keycloak realm | Identity/business permissions | Admin roles, client scopes, service account roles |

These layers complement each other. Disabling the ServiceAccount token does not remove database credentials granted to the process. Running an unprivileged UID does not by itself restrict the roles held by a Keycloak admin.

## 2. Selecting an Image with Clear Provenance and Version

A sound workflow starts with a chosen distribution, a specific version, and a controlled artifact source. If the organization builds the image itself, it must know the base image, providers, and build method.

Images should be identified by the digest of a verified artifact rather than only a tag that can be overwritten:

```text
registry.example.com/iam/keycloak@sha256:<verified-digest>
```

This is a reference pattern; replace the placeholder with a real digest before deploying.

A digest helps identify contents, but does not by itself prove the source is trustworthy or that the artifact has no security flaws. It must be combined with source verification, build pipeline controls, dependency checks, and test evidence.

### Inventorying Additional Components

Providers and themes run inside or directly affect the pages and behavior of the identity system. For each component, maintain:

- Owner and intended purpose.
- Version, origin, and dependencies.
- Compatibility with the Keycloak version.
- Update and testing process.
- Authorization to introduce new artifacts into the image/registry.

Do not download arbitrary providers or scripts from the Internet every time a pod starts. Doing so makes the running artifact depend on a source that can change outside the pipeline.

## 3. Pre-Building the Image and Running Optimized When Appropriate

Keycloak has distinct build options and runtime options. Preparing the server in the pipeline limits work that mutates the artifact at pod startup.

A properly built image can start using the pattern:

```text
start --optimized
```

This assumes the artifact has already been prepared with the exact version, set of build options, and providers. It does not automatically optimize or fix an image missing components.

Providers must be present before the corresponding build step. Do not copy additional files into a running container and treat that as a complete release; changes must produce a new, testable, and traceable artifact.

### Keeping Secrets Out of the Image

Avoid packaging:

- Database passwords, client secrets, and tokens.
- Temporary administrative credentials.
- Production private keys outside the key management design.
- Database dumps or realm exports containing sensitive data.
- Credentials used to fetch artifacts from private repositories.

Deleting a file in a later layer does not guarantee it disappears from image history/cache. Build arguments, pipeline logs, and build contexts are also not inherently secure secret channels.

## 4. Non-Root Is the First Condition, Not the Entire Design

`runAsNonRoot: true` expresses the requirement that the process does not run as UID 0. Numeric UID/GID values can be specified once image support for them is confirmed.

Distinguish between:

- A non-root process inside the container.
- Whether the container runtime itself runs rootless.
- How user namespaces map UIDs to the host.

These are different mechanisms. Not seeing UID 0 inside the container is not enough to conclude that all host relationships have been eliminated.

### Do Not Choose an Arbitrary UID While Ignoring File Permissions

An image may have artifacts or runtime directories with specific ownership. Changing UID/GID may prevent the server from reading configuration, writing temporary data, or accessing required volumes.

The solution is to prepare proper permissions in the image/volume and test them. Do not default to `chmod 777`, running as root, or adding an over-privileged init container to fix every directory.

For volumes, `fsGroup` can help with group permissions via storage/platform mechanisms, though its effect and overhead must be verified. It is not a command that automatically fixes all image ownership.

## 5. Capabilities, Privilege Escalation, and Seccomp

### Dropping Unnecessary Capabilities

A container can hold Linux capabilities even without running as privileged. For a typical Keycloak workload, evaluate dropping all capabilities and only adding back what is specifically justified.

Do not grant network or system administration capabilities simply because a port or volume was misconfigured. An application server does not need host administration privileges to serve logins.

### Blocking Privilege Escalation

`allowPrivilegeEscalation: false` restricts privilege-escalation paths per runtime mechanisms. It does not revoke permissions already held by the process or application credentials.

### Using an Appropriate Seccomp Profile

`seccompProfile: RuntimeDefault` applies the runtime's default profile instead of leaving process syscalls unrestricted by seccomp. Actual scope depends on the runtime and platform.

If an extension fails to work, identify the blocked operation and reason. Do not switch to an unconfined profile or privileged mode just to avoid diagnosing it.

Admission policies such as Pod Security Standards at an appropriate level can help prevent manifests from violating intent, though workload functionality must still be tested.

## 6. Read-Only Filesystem and Bounded Write Paths

`readOnlyRootFilesystem: true` prevents processes from arbitrarily writing to the image's root filesystem. Writable mounts remain writable and must be constrained to actual needs.

Keycloak or providers may require temporary paths or runtime data depending on version and configuration. Identify required paths during testing rather than opening write permissions across the entire image.

Principles:

- Keep server artifacts, providers, and themes immutable at runtime.
- Mount writable storage only at required paths.
- Set capacity budgets for temporary/ephemeral storage.
- Do not overlay all of `/opt/keycloak` with a writable mount to mask minor permission errors.
- Do not store a production database in pod ephemeral filesystem storage.

An `emptyDir` can be suitable for temporary data that may be lost when a pod is replaced. It does not replace a database or backups for durable data.

### Example Paths to Verify

Paths such as `/tmp` or parts of runtime data directories may need writable mounts in a specific model. Do not assume the same set of paths applies to every image or provider.

If startup is attempting to rebuild the server, opening additional write permissions may only mask an improperly prepared image. Valid runtime needs must be distinguished from missing build-time preparation.

## 7. Example PodSpec with Least-Privilege Intent

The snippet below is a configuration fragment to merge into an already prepared workload manifest. It is not a complete production deployment. UID/GID `1000`, writable mounts, and resource budgets are examples that must be validated against the real image.

```yaml
spec:
  serviceAccountName: keycloak-runtime
  automountServiceAccountToken: false

  hostNetwork: false
  hostPID: false
  hostIPC: false

  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 1000
    fsGroup: 1000
    seccompProfile:
      type: RuntimeDefault

  containers:
    - name: keycloak
      image: registry.example.com/iam/keycloak@sha256:<verified-digest>
      args:
        - start
        - --optimized

      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL

      resources:
        requests:
          cpu: '1'
          memory: 1Gi
          ephemeral-storage: 256Mi
        limits:
          cpu: '2'
          memory: 2Gi
          ephemeral-storage: 1Gi

      volumeMounts:
        - name: temporary-files
          mountPath: /tmp
        - name: runtime-data
          mountPath: /opt/keycloak/data

  volumes:
    - name: temporary-files
      emptyDir:
        sizeLimit: 128Mi
    - name: runtime-data
      emptyDir:
        sizeLimit: 256Mi
```

Accompanying conditions:

- Replace the image placeholder with a real, verified reference.
- Create a dedicated ServiceAccount without unnecessary RoleBindings.
- Configure database, hostname, secrets, TLS/proxy, probes, and networking separately.
- Ensure the image includes the necessary build-time options and supports optimized startup.
- Classify data under the example mounts as runtime data suitable to be lost with the pod lifecycle.
- Re-measure sizing against actual load and environment dependency capacity.

Do not treat admission acceptance of the manifest as proof that Keycloak works properly. Conversely, any permission error must be explained before relaxing the configuration.

## 8. ServiceAccount and RBAC Only When Needed

Many Keycloak workloads do not need to call the Kubernetes API while serving traffic. If the deployment or discovery mechanism does not require an API token, do not auto-mount one into the pod.

`automountServiceAccountToken: false` eliminates an unnecessary credential. If a component genuinely needs API access, identify the exact resources, namespace, verbs, and appropriate token mechanism instead of granting `cluster-admin`.

For example, discovery based on the database or DNS does not inherently require reading every Secret via the Kubernetes API. Another discovery mechanism may have its own requirements; verify the actual mechanism in use.

### Operator and Administrator Permissions Also Matter

Anyone who can `exec`, edit a PodSpec, swap images, or mount Secrets can access credentials or alter code running in the workload. Direct Secret read permissions are not the only path to secrets.

Restrict permissions to modify workloads, run ephemeral/additional containers, and perform diagnostic operations in the identity namespace. Auditing must identify who made infrastructure changes, not only who logged into the Admin Console.

## 9. Secret Mounts and Environment Variables

Runtime secrets must be provisioned via a managed system, never baked into the image. For each secret, determine:

- Which container actually needs read access.
- Which file or variable holds the value.
- Which UID/GID can read it.
- How the process receives the new value after rotation.
- Which logging/debugging tools might accidentally expose the contents.

Read-only secret files do not mean every container in the pod needs the same file mounted. Sidecars and init containers must also be scoped strictly to their roles.

File modes must align with actual ownership. A file readable only by owner when owned by root may be unusable by a non-root process. Choose permissions that are both narrow and functional rather than granting world-read access without checking.

Environment variables can also leak through diagnostics, dumps, or process inspection privileges. Do not print the entire environment to prove a secret was loaded.

## 10. No Host Privileges Beyond What Is Needed

A typical Keycloak workload does not need:

- Sharing host PID/IPC namespaces.
- Access to the container runtime socket.
- Mounting the host root filesystem.
- Running as privileged.
- Using host networking solely to reach the database or receive ingress traffic.

If a specialized platform component requires broad privileges, isolate which component needs it and why—never propagate full privileges to the identity server.

An over-privileged sidecar or sensitive mount still expands the pod's blast radius. Evaluate the entire PodSpec, not just the container named `keycloak`.

## 11. Network and Application Permissions Must Still Be Bounded

Running non-root does not prevent a process from using database credentials to read authorized data or connecting to an external service permitted by the network.

Network design should restrict:

- Inbound traffic from selected ingress/proxies and administrative components.
- Inter-cluster communication between legitimate cluster members.
- Health/metrics scraping from appropriate operational sources.
- Egress strictly to required database, DNS, LDAP, IdP, SMTP, or keystore endpoints.

How policies are expressed depends on the CNI and platform. Do not assume every NetworkPolicy supports external hostname restrictions the same way an application-aware firewall does.

Database and provider credentials must also follow least privilege. A hardened Linux container can still cause major damage if it holds a database superuser account.

## 12. Resources and Ephemeral Storage Are Part of Control

CPU, memory, and ephemeral storage affect not only performance; they bound consumption and how the system degrades.

Measure:

- Startup and steady-state consumption.
- Login/token issuance at target load, including heavy credential types.
- Cold caches, rollouts, and new nodes joining.
- Temporary/log files and custom providers.
- Behavior near limits or when dependencies slow down.

Limits set too low can cause throttling or OOM termination. Limits set too high can allow one workload to starve the environment. Choose based on empirical measurements and capacity planning rather than copying illustrative numbers.

If temporary data is backed by memory (`emptyDir` with `Memory`), account for its impact on the environment's memory budget. Do not treat `emptyDir` as free storage.

## 13. Supply Chain and Artifact Modification Rights

Someone who can modify the image or providers can alter identity system behavior without needing realm admin roles. Therefore, build, push, and image promotion permissions are high-privilege controls.

Layers to evaluate include:

- Code review for Dockerfile, provider, and theme changes.
- Registry read/write permissions.
- Dependency/vulnerability scanning with a triage and remediation workflow.
- Build provenance and SBOM metadata where adopted by the organization.
- Policy ensuring only approved artifacts can be deployed.
- Periodic updates and ability to roll back to compatible artifacts.

Do not treat a scanner result showing "no findings" as a guarantee that the image is secure. It does not verify custom provider logic or runtime permission configurations.

Image rollbacks must also account for database schemas and runtime configuration. Re-running an older image does not automatically revert schema migrations or make compromised credentials safe again.

## 14. Verifying Effective Permissions

Inspect both the submitted manifest and the actual pod after admission and mutation. A controller, sidecar injector, or policy engine can add containers/volumes or modify settings.

Non-sensitive fields can be inspected individually using Kubernetes tools, for example:

```bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.securityContext}'

kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.containers[*].securityContext}'

kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.automountServiceAccountToken}'
```

These commands inspect pod configuration and do not replace runtime evidence. Combine them with process/runtime state, events, and authorized tests. Do not add a shell or heavy tooling to production images solely to make a diagnostic command easier.

If `exec` or a diagnostic container is needed, use controlled permissions and scope, protect outputs, and remove temporary permissions or resources afterward.

## 15. Verification Matrix

| Check | Expected Result |
|---|---|
| Startup as chosen user | Succeeds with properly prepared image and volumes |
| Writing to server/provider artifacts | Denied outside design |
| Writing to designated runtime paths | Works within granted permissions and capacity |
| Required login/MFA/token/logout flows | Not broken by privilege reduction |
| Custom providers | Do not require host privileges or extra capabilities beyond reviewed needs |
| Secret mounts | Readable only by target container/UID; uninvolved containers lack access |
| Kubernetes API | Workload holds no unneeded tokens or permissions |
| Network | No inbound/egress outside approved scope |
| Pod recreation | No durable data lost and no manual filesystem fixes needed |
| Secret rotation | Process picks up new values via verified mechanism |
| Overload / ephemeral storage full | Bounded behavior without spilling writes beyond target |
| Post-mutation pod | All containers/init/sidecars preserve security intent |

Do not test with production credentials or real data outside authorized scope. For write and API permissions, use isolated test resources and verify outcomes without printing secrets.

## 16. Diagnosing Errors Without Opening Full Privileges

### Pod Rejected Because of Non-Root

Inspect image user metadata and declared UID/GID. Prepare the image to support an unprivileged user; do not remove the non-root requirement just to let the pod schedule.

### Server Cannot Read Configuration or Secret Files

Check owner, group, mode, and actual mount paths. `fsGroup` or volume permissions may differ from expectations; fix the exact scope instead of making files world-readable.

### Server Reports Read-Only Filesystem

Identify the exact path and write reason. If it is trying to build or install providers at startup, fix the pipeline. If it is valid runtime data, provide a bounded writable mount and test capacity.

### Works Only When Adding Capabilities or Privileged Mode

Identify which operation actually requires privilege and which component triggers it. For a standard identity server, this often indicates the image or an integration is doing work that should not occur at runtime.

### Pod Has an API Token Despite Opting Out

Inspect the effective PodSpec, ServiceAccount, projected volumes, and injected components. Determine which container requires what and fix the configuration source generating the unwanted credential.

### Pod Recreation Loses Configuration or Data

Check whether that data is stored in an ephemeral filesystem. Do not solve this by keeping the old pod alive indefinitely; move durable data to the appropriate tier and add backup/restore.

## 17. Learning Platform Deployment Example

The platform team builds an image with Keycloak and required providers, runs the server preparation step in the pipeline, and publishes by digest. Database and SMTP credentials are injected at runtime.

In the test environment, the workload runs non-root, drops capabilities, blocks privilege escalation, and uses a read-only root filesystem. Testing reveals a custom provider attempting to write files into the artifact directory.

The team classifies this as runtime data, adjusts the provider/configuration as supported to write to a dedicated path, and sets a storage budget. They do not switch the entire container to root or writable just to make the error disappear.

The chosen discovery mechanism does not need the Kubernetes API, so the pod does not auto-mount a ServiceAccount token. The team also verifies that the monitoring sidecar does not inadvertently receive database secrets.

Once login, MFA, tokens, restarts, and rotation are verified, the exact same artifact is promoted with production-appropriate runtime configuration.

## 18. Completion Criteria

An image and least-privilege execution setup have sufficient operational basis when:

- The artifact has a specific provenance/version and an inventoried set of providers.
- Secrets do not reside in image layers, build logs, or unintended artifacts.
- Processes run non-root without unneeded capabilities or privilege escalation.
- Seccomp and appropriate platform policies are enforced.
- Writable filesystems are bounded and durable data lives in the proper tier.
- ServiceAccount/RBAC and API tokens are granted only when needed.
- Every container, init container, and sidecar is evaluated alongside the main workload.
- Network, application credentials, and operator permissions complement Linux-level restrictions.
- Startup and core identity flows are proven functional after hardening.

Least privilege is the set of permissions sufficient for Keycloak to perform its defined role, backed by proof that other permissions do not need to be retained. Immutable images and restricted runtimes allow replicas to be recreated without manual fixes or temporary privileges.