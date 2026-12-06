# Unable to Pull Image Due to Path, Version, Network, or Registry Permissions

When Kubernetes creates a Pod, kubelet instructs the container runtime to pull the image before starting the container. If the image reference is incorrect, the tag or digest does not exist, the node cannot reach the registry, the TLS certificate is invalid, or the credentials lack permission to read the repository, the container cannot start. The Pod typically appears in the `ErrImagePull` state and then transitions to `ImagePullBackOff` as kubelet retries with exponential backoff.

This is a failure in the image preparation step on the node. It differs from cases where the container starts and the application fails—such as `CrashLoopBackOff`—or where the scheduler has not selected a node due to insufficient resources. Distinguishing the exact stage helps narrow down the root cause faster.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, workloads may be created by a Deployment, StatefulSet, DaemonSet, Job, CronJob, or Operator. All of them depend on pulling the right image on the selected node. This lesson covers tracing the image pull flow, classifying errors from events, verifying references, registries, networking, and access permissions, and verifying that the workload recovers.

## 1. Image Pull Flow in Kubernetes

When a Pod is created, the basic flow proceeds as follows:

1. The API server persists the Pod object.
2. The scheduler selects a suitable node and assigns the Pod to it.
3. Kubelet on that node reads the Pod spec and identifies the containers to run.
4. Kubelet asks the container runtime via the Container Runtime Interface (CRI) to pull the image.
5. The runtime resolves the registry/repository/tag or digest, authenticates with the registry, and downloads the manifest and required layers.
6. The runtime verifies, unpacks the layers, and prepares the image.
7. Kubelet instructs the runtime to create the container, after which startup/readiness/liveness probes may begin as configured.

~~~mermaid
flowchart TD
    A["Pod created"] --> B["Scheduler selects node"]
    B --> C["Kubelet reads Pod spec"]
    C --> D["CRI: request image pull"]
    D --> E["Resolve registry / repository / tag"]
    E --> F["DNS, network, TLS"]
    F --> G["Authenticate and authorize"]
    G --> H["Download manifest and image layers"]
    H --> I["Unpack image"]
    I --> J["Create container"]
    J --> K["Startup / readiness"]
    E --> X["Pull failure"]
    F --> X
    G --> X
    H --> X
    X --> Y["ErrImagePull / ImagePullBackOff"]
~~~

Image pulls are typically performed by the container runtime on the node. Therefore, the network path to verify is from the node to the registry and its supporting endpoints, not just connectivity from inside an application container. NetworkPolicies applied to Pod traffic do not directly govern runtime pull traffic on the host; however, firewalls, host network policies, proxies, routes, and egress policies at the node or cloud layer can still block it.

## 2. Identifying Statuses and Error Messages

`ImagePullBackOff` describes the state where kubelet is delaying the next pull attempt after a failure. It is not the root cause. Inspect the message in Pod Events to see what error the registry returned.

| Status / event | Common meaning | What to check |
|---|---|---|
| `ErrImagePull` | The most recent pull attempt failed | Read the underlying message in Events |
| `ImagePullBackOff` | Kubelet is waiting before the next retry | Fix the root cause; monitor the next retry |
| `InvalidImageName` | Image reference has invalid syntax or is malformed | Check registry, repository, tag/digest |
| `ErrImageNeverPull` | Policy is `Never` but the image is not present on the node | Check image cache or change policy per design |
| `FailedToRetrieveImagePullSecret` | Kubelet could not fetch the referenced Secret | Check Secret name and namespace |
| `Failed` with `unauthorized` | Credentials are missing, invalid, or rejected | Check auth and credential provider |
| `denied` / `forbidden` | Identity lacks permission to pull the repository | Check repository scope and registry IAM/RBAC |
| `manifest unknown` / `not found` | Repository, tag, or digest does not exist | Verify the exact image reference |
| `no matching manifest` | Registry lacks an image variant for the node's OS/architecture | Check manifest list and node platform |
| `x509: certificate...` | Runtime does not trust registry certificate or hostname mismatches | Check CA and TLS configuration on the node |
| `i/o timeout`, `no such host`, `connection refused` | DNS, routing, firewall, proxy, or registry endpoint error | Check networking from the node |
| `429 Too Many Requests` | Registry is enforcing rate limits | Check quota, auth, and pull-through cache |

### Gathering Initial Evidence

Identify the Pod, namespace, node, and failing container:

~~~bash
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

In the `Events` section of `describe`, look for `Pulling`, `Failed`, `BackOff`, or `FailedToRetrieveImagePullSecret` lines. The message here usually reveals the registry host, repository, HTTP status, or network error.

Inspect image references for both main containers and init containers:

~~~bash
kubectl get pod <pod-name> -n shop -o jsonpath='{.spec.containers[*].image}'
kubectl get pod <pod-name> -n shop -o jsonpath='{.spec.initContainers[*].image}'
~~~

If the Pod is created by a Deployment, StatefulSet, DaemonSet, or Job, check the workload's Pod template as well. Editing a controller-managed Pod directly is usually not a persistent change because the controller will recreate Pods from the template.

### Distinguishing Pull Errors from Post-Pull Errors

- `Pending` with `FailedScheduling`: the scheduler has not found a suitable node; address resources, affinity, taints, quotas, or capacity.
- `ErrImagePull` / `ImagePullBackOff`: the runtime could not fetch the image.
- `CreateContainerConfigError`: usually relates to container configuration, missing Secrets, or ConfigMaps.
- `CrashLoopBackOff`: the container was created/started, but the process exits repeatedly.
- `Running` but `NotReady`: the application or readiness probe has not succeeded.

Do not alter registry credentials to fix `FailedScheduling`, and do not increase CPU/memory just because a Pod is not Running when Events show the registry returned `unauthorized`.

## 3. Checking the Image Reference: Registry, Repository, Tag, and Digest

An image reference typically has the form:

~~~text
registry.example.com:5000/team/orders-api:2.4.1
~~~

Components:

- `registry.example.com:5000`: registry host and port.
- `team`: namespace or project within the registry.
- `orders-api`: repository/image name.
- `2.4.1`: tag.

An image can also be referenced by digest:

~~~text
registry.example.com/team/orders-api@sha256:<digest>
~~~

### Checking Each Part

1. Does the registry host match the right environment: dev, staging, or production?
2. Is the port specified if the registry does not use the default port?
3. Does the repository path have the exact case and namespace?
4. Does the tag exist and was it pushed successfully?
5. Does the digest match the published artifact?
6. Does the registry require a specific project/repository prefix?

Registry and repository paths are often case-sensitive depending on the system. Even a minor mismatch in project name or tag can produce a `not found` error.

### Default Rules for Image References

- If no registry host is specified, a Docker image reference is typically resolved against Docker Hub.
- If no namespace is specified on Docker Hub, repositories are typically resolved under the `library` namespace for official images.
- If neither tag nor digest is specified, the default tag is `latest`.

Do not rely on these defaults in production. Explicitly declaring the registry, repository, and tag/digest avoids pulling from the wrong source.

### Tags vs. Digests

Registries may allow a tag to be moved to a different image. A digest identifies specific image content and is better suited for reproducible releases.

Example:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/orders-api@sha256:<approved-digest>
~~~

When deploying by digest, the pipeline must pass the exact digest that was built, tested, and approved. Do not replace example placeholders with a fabricated digest.

### Verifying the Image Exists

Compare the image reference in the manifest against build/publish pipeline outputs or the registry UI/API. If tools like `crane`, `skopeo`, or `docker buildx imagetools` are available, they can inspect the manifest from an authorized administrative workstation:

~~~bash
crane manifest registry.example.com/team/orders-api:2.4.1
skopeo inspect docker://registry.example.com/team/orders-api:2.4.1
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.1
~~~

These tools require appropriate credentials and network access. A successful inspect from a laptop does not prove that cluster nodes share the same DNS, routing, CAs, or credentials.

## 4. Checking imagePullPolicy and Node Cache

`imagePullPolicy` controls how kubelet tells the runtime to handle images:

| Policy | Behavior |
|---|---|
| `Always` | Every time the container starts, kubelet instructs the runtime to resolve the image reference via the registry; already-cached layers can be reused |
| `IfNotPresent` | Pulls only if the image is not already present on the node |
| `Never` | Never pulls; the image must already be present on the node |

If omitted, Kubernetes defaults the policy based on the image reference at object creation time:

- Tag is `latest` or no tag is specified: defaults to `Always`.
- Tag other than `latest`: defaults to `IfNotPresent`.
- Referenced by digest: defaults to `IfNotPresent`.

The default is assigned when the object is created; changing the tag later does not automatically make Kubernetes recalculate `imagePullPolicy`.

### Caching Can Mask Credential Errors

With `IfNotPresent`, a node that already cached the image can run the workload without contacting the registry on that run. A new Pod scheduled onto a different node may hit `ImagePullBackOff` because the new node does not have the image cached or lacks valid credentials.

This explains why failures may occur only on one node pool, after scale-out, or after node replacement. Inspect image caching and pull capability across different node groups.

### Do Not Use Never as a Registry Workaround

`Never` is only appropriate when a process guarantees the image is preloaded on every node capable of running the workload. In autoscaling clusters or with ephemeral nodes, that assumption is generally unsafe. If the image is missing, the Pod receives `ErrImageNeverPull`.

## 5. Checking Tags, Digests, and CPU/OS Platforms

An image may exist yet lack a variant matching the node. For example, the image may only be built for `linux/amd64`, while the Pod is scheduled onto a `linux/arm64` node.

Check node OS and architecture:

~~~bash
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get pod <pod-name> -n shop -o wide
~~~

Check the image's manifest list / image index in the registry to confirm a matching platform exists, such as:

- `linux/amd64`
- `linux/arm64`
- `windows/amd64`

For multi-platform images, the manifest index points to per-platform image manifests. The runtime selects the variant matching the node. If the variant is missing, the error message typically contains `no matching manifest`.

### Remediation

- Build and publish multi-platform images if the workload needs to run across multiple architectures.
- Use `nodeSelector`, node affinity, or taints/tolerations to constrain the workload to node pools with supported platforms.
- Verify the image digest in the registry points to the expected manifest list.
- Check the OS/architecture of newly provisioned autoscaler nodes.

Do not fix platform errors by swapping tags randomly. First determine which artifact was published and which nodes are permitted to run the workload.

## 6. Checking Network and DNS from the Node

Kubelet and the container runtime on the node must reach the registry. The path may involve:

- The DNS resolver used by the node.
- The registry endpoint, usually over HTTPS.
- The registry's authentication endpoint or token service.
- Object storage/CDN from which the registry serves image layers.
- Proxies, NAT gateways, firewalls, routes, and private endpoints.
- Registry mirrors or pull-through caches if configured.

### Why Testing from a Pod Can Mislead

A test Pod running `curl registry.example.com` checks networking inside the Pod's network namespace. Image pulls are executed by the runtime on the node using the host/runtime's network and proxy configuration. Those two paths can differ.

Identify the Pod's node first:

~~~bash
kubectl get pod <pod-name> -n shop -o wide
kubectl describe node <node-name>
~~~

Then ask someone with node administrative access to test DNS, routing, proxies, and connectivity to the registry from the node itself or an equivalent runtime environment. Do not include credentials in network test commands.

### Common Symptoms

| Message | Possible cause | Check |
|---|---|---|
| `no such host` | DNS does not resolve registry/token endpoint | Resolver, DNS forwarder, private DNS zone |
| `i/o timeout` | Route, firewall, NAT, proxy, or overloaded registry | Egress from node, endpoint allowlist, timeout |
| `connection refused` | Wrong port, endpoint not listening, or proxy error | Host/port and registry service |
| `TLS handshake timeout` | Slow network path or TLS endpoint response | Proxy, MTU, firewall, registry health |
| `x509: certificate signed by unknown authority` | Node runtime does not trust the CA | CA bundle and runtime trust configuration |
| `certificate is valid for ..., not ...` | Hostname mismatches certificate | Registry URL, DNS alias, and certificate SAN |
| `unexpected EOF` | Connection closed mid-transfer | Proxy, load balancer, CDN, and network path |

### Checking Supporting Registry Endpoints

Some registries serve manifests from the registry host while serving layers from separate object storage or a CDN. Allowlisting only the registry hostname may be insufficient. Consult the registry documentation to allow all required endpoints with minimal scope and ports.

### Proxy and CA Configuration on the Container Runtime

If nodes use a proxy, verify environment configuration for kubelet and the container runtime according to how the cluster is deployed. Proxy settings inside an application Pod do not automatically apply to image pulls.

For registries using a private CA, install the CA properly into the node's trust store or runtime registry configuration following administrative procedures. Do not disable TLS verification or enable insecure registries globally to bypass certificate errors.

### NetworkPolicy

NetworkPolicy typically governs traffic into and out of Pods. Image pulls occur before containers start and are performed by the node runtime, so modifying an application's NetworkPolicy usually will not resolve node-to-registry connectivity failures. Check host firewalls, node security groups, subnet routes, proxies, and infrastructure-level egress policies.

## 7. Checking Registry Authentication and Authorization

Distinguish between two questions:

- **Authentication:** can the registry identify the client?
- **Authorization:** does that identity have permission to read the specific repository/image?

A credential that is valid for the registry—but only granted push rights to a different project—still cannot pull the required image.

### Reading Error Messages

- `unauthorized: authentication required`: credentials were not sent, are invalid, expired, or not recognized by the registry.
- `denied: requested access to the resource is denied`: the identity authenticated, but lacks permissions, has the wrong repository scope, or is blocked by policy.
- `pull access denied`: may indicate a private repository, wrong path, or insufficient credential permissions.

Exact wording varies across registries. Cross-check HTTP status codes, registry audit logs, and repository permissions to pinpoint the issue.

### ImagePullSecrets

Kubernetes supports referencing a Secret containing registry credentials in the Pod spec via `imagePullSecrets`. The Secret must:

- Reside in the same namespace as the Pod.
- Have an appropriate type, usually `kubernetes.io/dockerconfigjson` or `kubernetes.io/dockercfg`.
- Contain a registry host configuration matching the image reference, including the port if present; the credentials must have read permission for the target repository.
- Use valid credentials with pull permissions for that repository.

Check whether the Pod references the Secret:

~~~bash
kubectl get pod <pod-name> -n shop -o jsonpath='{.spec.imagePullSecrets[*].name}'
kubectl get secret regcred -n shop -o jsonpath='{.type}'
~~~

The second command prints only the Secret type, not the authentication data. Avoid running `kubectl get secret -o yaml` in tickets, chats, or logs because `.data` can be trivially base64-decoded.

### Creating a Secret from a Docker Config File

You can generate the Docker config JSON in a secure location using a credential/secret manager, then load that file into a Kubernetes Secret:

~~~powershell
kubectl create secret generic regcred --from-file=.dockerconfigjson=/secure/path/config.json --type=kubernetes.io/dockerconfigjson -n shop
~~~

Protect read permissions on the config file, never commit it to Git, and securely delete it after creating the Secret per organizational procedures.

Do not pass real passwords directly on the command line where shell history, process lists, or terminal logs may retain them. Prefer a secret manager or controlled credential-generation workflows.

### Attaching imagePullSecrets to the Pod Template

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      imagePullSecrets:
        - name: regcred
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.4.1
          imagePullPolicy: IfNotPresent
~~~

Place `imagePullSecrets` on the Pod template so new Pods created by the Deployment inherit the Secret. Do not create the Secret in another namespace and attempt to reference it across namespaces; Kubernetes does not support Pods directly using Secrets from another namespace.

### Attaching the Secret via a ServiceAccount

If multiple workloads in a namespace share the same registry credentials, `imagePullSecrets` can be configured on the ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: shop
imagePullSecrets:
  - name: regcred
~~~

Then the Pod specifies:

~~~yaml
spec:
  serviceAccountName: orders-api
~~~

ServiceAccount admission can inject configured image pull secrets into Pods when they are created. If you update the ServiceAccount, verify that newly created Pods actually include `spec.imagePullSecrets`; existing Pods should not be assumed to retroactively receive admission updates.

### Least Privilege and Rotation

- Use credentials granted only pull/read access to the exact repositories required.
- Separate credentials across environments or namespaces when appropriate.
- Enforce expiration and rotation per policy.
- Do not use personal registry accounts for production workloads.
- Monitor registry audit logs for rejected credentials or anomalous usage.

## 8. Node Credential Providers and Cloud Registries

Some platforms integrate registries with node identities or kubelet credential provider plugins. In those setups, the runtime/kubelet obtains short-lived credentials from the cloud provider instead of static Secrets in Pods.

Check:

- Does the node pool or node role have pull permissions for the right registry/project/repository?
- Is the kubelet credential provider plugin installed and configured on the node?
- Does the plugin match the exact registry host and image path?
- Does the identity/role have permission to request tokens, and are tokens valid?
- Do newly provisioned nodes have the same configuration and permissions as older nodes?

Do not assume an application's ServiceAccount has permission to pull images. A Pod ServiceAccount is typically used when the workload calls the Kubernetes API or cloud services after the container starts; image pulling occurs beforehand and usually relies on `imagePullSecrets`, node identity, or a credential provider depending on platform configuration.

If the cluster uses a platform-specific workload identity integration for image pulls, verify the exact mechanism deployed on that platform. Do not grant broad registry permissions to an entire node role just to unblock one repository.

## 9. Registry Rate Limits and Oversized Images

Registries may rate-limit pulls or manifest requests, especially when many nodes scale out concurrently and pull the same image.

Symptoms:

- HTTP `429 Too Many Requests`.
- Pulls succeed under low load but fail when rolling out many replicas.
- Many Pods on new nodes pull the same image simultaneously.
- Registry audit/metrics show quota or anonymous pull limits exceeded.

### Reducing Load

- Use authenticated credentials with appropriate quotas instead of anonymous pulls if required by the registry.
- Use a managed registry mirror or pull-through cache.
- Reduce image size and unnecessary layers.
- Use a rollout strategy that limits concurrent Pod growth.
- Avoid pipelines that continuously push unnecessary new tags.
- Monitor registry request rates and pull latency.

Do not weaken security or share an overly privileged credential to evade rate limits. Determine quotas per registry and keep access scoped appropriately.

## 10. Image Reference, Secret, and Runtime: Quick Isolation Table

| Symptom | Primary suspect | Next evidence |
|---|---|---|
| `manifest unknown` | Tag/digest missing or wrong path | Compare publish output with registry manifest |
| `repository does not exist` | Wrong project/repository or not yet published | Check registry path and project |
| `unauthorized` | Missing/wrong credentials or expired token | Check `imagePullSecrets`/credential provider |
| `denied` | Missing repository pull permission | Check read scope, IAM, and registry audit |
| `FailedToRetrieveImagePullSecret` | Secret missing in namespace or wrong name | Check Pod spec and Secret metadata |
| `no matching manifest` | Missing OS/architecture variant | Compare node labels against image index |
| `x509` | Node runtime missing CA or hostname mismatch | Check trust store and registry certificate |
| `no such host` | Node DNS cannot resolve registry | Check DNS resolver/private zone |
| `timeout` / `EOF` | Node egress, proxy, firewall, or CDN | Check path from node to all endpoints |
| `429` | Rate limit or quota | Registry metrics, auth, and cache |
| Only new nodes fail | Difference in cache, node role, runtime config, or node pool | Compare node labels, IAM, CA, proxy, and runtime |
| Only init container fails | Init container image reference/credentials | Check `.spec.initContainers` |

## 11. ImagePullBackOff Runbook

Proceed in order from Pod evidence down to the node environment.

### Step 1: Identify the Failing Workload and Pod

~~~bash
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

Record:

- Namespace, Pod, owner workload, and node.
- Failing container or init container.
- Exact image reference.
- Event message and timestamp.
- Whether the error occurs on one node or multiple nodes.

### Step 2: Verify Reference and Artifact

- Compare registry host, repository, tag, or digest against the release manifest.
- Verify whether the build/publish pipeline actually pushed the artifact successfully.
- Check whether the tag was overwritten or deleted after deployment.
- Check whether the image index includes a platform compatible with the node.

### Step 3: Verify Image Pull Policy and Cache

- Check `imagePullPolicy`.
- Determine whether the node already cached the image.
- Check whether the workload depends on preloaded images.
- Check whether the error appears when scaling onto new nodes or after node replacement.

### Step 4: Verify Credentials

- Does the Pod reference the right `imagePullSecrets`?
- Does the Secret exist in the Pod's namespace?
- Is the Secret type correct?
- Do the registry host/port in Docker config match the image reference?
- Do the credentials have pull permissions for the right repository and remain valid?
- If using node identity/credential provider, does the node pool have the right role/plugin?

Do not print or share Secret contents to verify them. Use registry audit logs or validate credentials through approved security tools.

### Step 5: Verify Networking and TLS on the Node

- Can the node resolve the registry host and token endpoint?
- Does the node have routes/egress to the registry and layer storage/CDN?
- Are firewalls, security groups, NAT, or proxies blocking traffic?
- Does the node runtime trust the CA and match the certificate hostname?
- Do new nodes have the same runtime configuration as healthy nodes?

### Step 6: Remediate at the Right Layer

| Cause | Remediation |
|---|---|
| Wrong image path/tag | Fix manifest/release build source and redeploy |
| Wrong digest or unpublished artifact | Publish the valid artifact, then update the verified digest |
| Missing platform variant | Build multi-platform image or constrain workload to matching nodes |
| Missing/wrong-namespace Secret | Create or fix Secret in the proper namespace and attach to Pod template/ServiceAccount |
| Expired/under-privileged credentials | Rotate credentials or grant least-privilege pull rights |
| Wrong node role/plugin | Fix node identity or kubelet credential provider via platform config |
| DNS/network/firewall | Fix resolver, routing, egress, proxy, or node allowlist |
| CA/TLS error | Install valid CA and certificate chain for the runtime |
| Rate limit | Adjust quota, auth, mirror/cache, and rollout concurrency |

### Step 7: Wait for Retry and Verify

Kubelet typically retries image pulls with increasing backoff; a common default cap is around 5 minutes between attempts, though cluster configurations and versions vary. After fixing the root cause, monitor Events and container states until the pull succeeds.

If you need to trigger a fresh attempt immediately or if the Pod spec changed, update the Pod template so the Deployment/StatefulSet performs a rollout. For a Job, create a new Job or delete and recreate it per procedure, since an existing Job's Pod template generally cannot be arbitrarily updated. Do not delete standalone Pods arbitrarily if they are singleton or stateful workloads; verify availability and disruption policies first.

~~~bash
kubectl rollout status deployment/orders-api -n shop --timeout=180s
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod <new-pod-name> -n shop
~~~

## 12. Example Pod to Test Pull Permissions in a Namespace

Once the Secret `regcred` has been created and its metadata verified, a test Pod in the namespace can test the same registry path and pull credentials:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-pull-check
  namespace: shop
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: regcred
  containers:
    - name: check
      image: registry.example.com/team/orders-api:2.4.1
      command: ["/bin/sh", "-c", "echo image-pull-ok"]
~~~

This example assumes the image includes `/bin/sh`. If the image is distroless or lacks a shell or suitable entrypoint, use a separate approved test image pulled from the same registry/project. Never place credentials in Pod commands, environment variables, or logs.

Apply and observe:

~~~bash
kubectl apply -f image-pull-check.yaml
kubectl describe pod image-pull-check -n shop
kubectl get pod image-pull-check -n shop -o wide
kubectl logs image-pull-check -n shop
~~~

A test Pod verifies the pull path and credentials under the conditions of the selected node. It does not replace testing across all node pools; the Pod could land on a node that already cached the image. To test new nodes, use an uncached image digest in a test environment or a controlled test node pool.

## 13. Protecting Credentials and the Image Supply Chain

Image pull failures often prompt requests for broader registry permissions. Keep permissions constrained and preserve auditability.

- Use dedicated robot/service accounts for pulling.
- Grant read/pull access only to the required repositories or projects.
- Store credentials via an organization-approved secret manager or external secret mechanism.
- Never commit Docker configs, passwords, or access tokens to Git.
- Never paste base64-encoded Secret YAML into tickets.
- Rotate credentials and revoke old tokens after replacement.
- Use image digests that have been tested and approved.
- Enable registry audit logs and image scanning/signature verification per policy.
- Control registry mirrors to avoid pulling images from untrusted sources.

Do not disable TLS verification, do not swap to a public registry instead of a private registry just to keep a workload running temporarily, and do not grant admin/push privileges to an identity that only needs to pull.

## 14. Checks After the Image Pull Succeeds

A successful pull only confirms the node fetched the image. Verify that the container actually starts and the service operates properly:

1. The Pod is no longer in `ErrImagePull` or `ImagePullBackOff`.
2. Compare `containerStatuses[].imageID` reported by the runtime against the expected image identity/digest in the runtime's format.
3. Container state transitions to `Running`.
4. Startup probe succeeds if configured.
5. Readiness condition becomes true before receiving traffic.
6. Service EndpointSlice publishes eligible endpoints.
7. Smoke tests through the Service DNS return expected responses.
8. No `CrashLoopBackOff`, `CreateContainerConfigError`, or new application errors appear.

Check container status:

~~~bash
kubectl get pod <pod-name> -n shop -o jsonpath='{.status.containerStatuses[*].imageID}'
kubectl get pod <pod-name> -n shop -o jsonpath='{.status.containerStatuses[*].state}'
kubectl wait --for=condition=Ready pod/<pod-name> -n shop --timeout=120s
~~~

If the image pull succeeded but the container crashes, shift the investigation to entrypoint, command, environment, volumes, permissions inside the container, or application errors. Do not keep changing registry credentials once events have progressed to post-container-creation failures.

## 15. Common Misconceptions

**"ImagePullBackOff is the root cause."** It is a backoff state after a failed pull. The Event message points to the specific reason.

**"If a test Pod can reach the registry, the node can pull the image."** Pods and the node runtime may use different networks, DNS, proxies, and credentials.

**"An application's ServiceAccount automatically has permission to pull from the registry."** Permissions to call the Kubernetes API or cloud APIs after the container starts do not implicitly grant image pull permissions before startup.

**"If a Secret exists in the cluster, any Pod can use it."** The Secret must be in the same namespace, have the right type, be referenced, and match the registry host/path.

**"Base64 in Secrets is encryption."** Base64 is only encoding. Never print `.data` into logs, and protect Secret read permissions.

**"If existing nodes can run the image, new nodes can too."** New nodes may lack caches, IAM roles, CAs, proxies, or credential provider configuration.

**"Opening egress in a Pod NetworkPolicy is enough."** Pulls are usually performed by the node runtime; check egress at the node/infrastructure layer.

**"Changing imagePullPolicy to Always will fix the error."** Policy does not fix paths, auth, DNS, TLS, or repository permissions. `Always` also requires the registry to resolve the reference on every startup.

**"Deleting the Pod always fixes ImagePullBackOff."** If the root cause is not fixed, the new Pod will fail the same way; deleting stateful or singleton Pods can cause unnecessary disruption.

**"A successful pull means the application is healthy."** Containers can still crash or fail readiness after the image is downloaded.

## 16. Prevention Checklist

| Layer | Check |
|---|---|
| Artifact | Clear image path, tag/digest exists, build publish succeeded |
| Platform | Image supports OS/architecture of target node pools |
| Pull policy | `Always`, `IfNotPresent`, or `Never` chosen per caching/release strategy |
| Authentication | Secret/credential provider matches registry host and is valid |
| Authorization | Identity has pull permissions only on required repositories |
| Namespace | `imagePullSecret` exists in the Pod's namespace |
| Node identity | Node roles and credential providers are consistent across node pools |
| Network | Node egress reaches registry, auth endpoints, and layer storage/CDN |
| TLS | Runtime trusts the proper CA and certificate hostname |
| Capacity/rate limit | Registry quota and rollout concurrency accommodate scale-outs |
| Observability | Events, registry audits, pull latency, and per-node-pool errors are tracked |
| Security | No credential leaks; approved digests and registry policies enforced |

## 17. Self-Check

1. Why does `ImagePullBackOff` not reveal the root cause?
2. Which components are involved in the image pull flow from Pod creation to container start?
3. Why does testing DNS/HTTP from a Pod not prove the node's container runtime can reach the registry?
4. Distinguish between `ErrImagePull`, `ImagePullBackOff`, `ErrImageNeverPull`, and `CrashLoopBackOff`.
5. What parts make up an image reference? What happens if the registry host or tag is omitted?
6. When can `IfNotPresent` mask a credential problem?
7. Why must an `imagePullSecret` be in the same namespace as the Pod?
8. When the registry returns `unauthorized` or `denied`, how should authentication and authorization be investigated?
9. How does `no matching manifest` relate to node OS/architecture?
10. After an image pull succeeds, what additional conditions must be checked to confirm the service is working?

Effective image pull investigation starts from Pod Events and the actual image reference, then follows kubelet and the runtime's path to the registry. Distinguishing path, tag/digest, platform, network, TLS, authentication, and authorization failures ensures you fix the right layer, protect credentials, and verify that the workload actually resumes serving.
