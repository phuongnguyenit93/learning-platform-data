# Testing Registry Connectivity with a Minimal Image

Before deploying applications, verify that the container engine can reach the registry, pull an image, and launch a container. An image pull failure can originate from many layers: the engine is not running, DNS cannot resolve, HTTPS connectivity is blocked, TLS certificates are invalid, authentication fails, the account lacks permissions, or the registry does not have the requested image. Testing with a small, familiar image helps isolate the issue before bringing real applications into the deployment workflow.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on verifying the path from container engine to registry using the minimal **hello-world** image. Through this, learners distinguish registry connectivity errors from container creation errors and learn how to inspect authentication, access permissions, image architecture, and common error messages.

## 1. What Should This Check Confirm?

A successful pull requires several components to work together:

1. **Container engine is active:** Docker CLI must communicate with Docker Engine; with Podman, the CLI must be able to use the corresponding container environment.
2. **Registry hostname resolves:** DNS must find the IP address of the registry and any associated hosts the registry uses.
3. **Network and TLS connectivity work:** the machine running the engine must reach the HTTPS port, usually 443, and verify the server certificate.
4. **Registry API responds:** the registry endpoint can return a valid HTTP response.
5. **Authentication and authorization match:** the registry accepts the identity or public access permissions for the repository being pulled.
6. **Image matches the environment:** the repository, tag, or digest exists and the image supports the target machine's architecture.
7. **Machine has sufficient resources:** the engine can store layers and create containers.

The pull command tests communication between the engine and the registry. The run command further confirms that the engine can create and start a container from the downloaded image. These two results help separate image distribution errors from errors in the container execution step.

## 2. Choosing a Minimal Image for Testing

The **hello-world** image on Docker Hub is ideal for an initial test because it is small, single-purpose, and needs no application configuration. When run, the container prints a message confirming the engine launched the image and then exits.

The full image reference is:

~~~text
docker.io/library/hello-world:latest
~~~

Where:

- **docker.io** is the Docker Hub registry hostname.
- **library** is the namespace for popular official images.
- **hello-world** is the image repository.
- **latest** is the requested tag. This tag may be updated over time.

For a connectivity check, the **latest** tag is convenient because it is simple to use. In build and release workflows requiring reproducibility, record the specific digest rather than relying on a mutable tag.

## 3. Checking the Container Engine Before Accessing the Registry

First, confirm the CLI can communicate with the engine.

With Docker:

~~~bash
docker version
docker info
docker context show
~~~

**docker version** displays client and server details. If only the client section appears or a server connection error occurs, verify that Docker Engine or Docker Desktop is started, the user has permission to access the engine, and the Docker context points to the right endpoint.

**docker info** provides daemon details, OS, architecture, proxy configuration, storage driver, and certain limits. **docker context show** displays the currently selected context. If the CLI connects to a remote Docker Engine, subsequent network checks must be performed inside the remote engine's environment; testing from the machine running the terminal may not reflect the same network path.

With Podman, you can check:

~~~bash
podman version
podman info
~~~

Podman typically runs without a central daemon. Even so, `pull` still requires Podman's runtime environment to resolve DNS, connect to the registry, and store images.

## 4. Checking DNS, HTTPS, and the Registry Endpoint

Before pulling an image, you can probe the registry endpoint from the machine or environment running the engine. For Docker Hub:

~~~bash
curl -i https://registry-1.docker.io/v2/
~~~

A registry may return **200 OK** if the endpoint permits direct access, or **401 Unauthorized** with a **WWW-Authenticate** header if authentication is required. For Docker Hub's endpoint, a 401 response is normal: it shows that the HTTPS connection reached the registry API service and the registry is asking the client to obtain an appropriate authentication token.

For a private registry, replace the hostname with your actual address:

~~~bash
curl -i https://registry.example.com/v2/
~~~

Inspect both the status code and response headers. Useful signals include:

- **200 or 401:** the endpoint responded over HTTP. On 401, proceed through the authentication challenge.
- **Could not resolve host:** DNS cannot resolve the hostname.
- **Connection timed out or connection refused:** network path, firewall, proxy, or registry service may be unreachable.
- **Certificate verify failed or x509 error:** client cannot verify the TLS certificate, possibly due to expiration, hostname mismatch, or a missing trusted CA.
- **407 Proxy Authentication Required:** proxy requires separate authentication.
- **404:** path or reverse proxy configuration may not forward the registry API properly.
- **5xx:** the registry, reverse proxy, or backend storage service is encountering an error.

In Windows PowerShell, you can test DNS and TCP port connectivity:

~~~powershell
Resolve-DnsName registry.example.com
Test-NetConnection registry.example.com -Port 443
~~~

These checks verify the path from the environment running the command. If Docker Engine resides inside a VM, WSL, or a remote host, verify proxy, DNS, and firewall settings inside that engine environment. A `curl` command succeeding on the host does not guarantee the daemon shares the same network configuration.

## 5. Pulling the Minimal Image from the Registry

Once the engine is running and the registry endpoint is reachable, pull the image:

~~~bash
docker pull docker.io/library/hello-world:latest
~~~

A successful result typically lists layers downloaded or already present, then reports the image was downloaded or is up to date. `pull` queries the registry to resolve the tag into a manifest. If layers already exist in the local cache, the engine may skip re-downloading those layer bytes.

To force a run operation to check the image against the registry before creating the container, you can use:

~~~bash
docker run --pull=always --rm docker.io/library/hello-world:latest
~~~

Depending on engine version, `--pull=always` may not be supported. In that case, run `docker pull` separately before running the container.

With Podman:

~~~bash
podman pull docker.io/library/hello-world:latest
podman run --rm docker.io/library/hello-world:latest
~~~

If the pull succeeds, the engine contacted the registry, retrieved the manifest, and fetched the necessary blobs. If it reports the image already exists, remember that caching can skip downloading layers; use an explicit pull or an always-pull policy to re-verify registry access.

## 6. Running the Container and Reading the Output

After pulling the image, run it:

~~~bash
docker run --rm docker.io/library/hello-world:latest
~~~

The container prints a welcome message and exits. This is the intended behavior of **hello-world**, not a sign of container failure. The **--rm** flag instructs the engine to delete the container after the process exits; the image remains stored locally.

You can inspect the image and its metadata with:

~~~bash
docker image ls hello-world
docker image inspect docker.io/library/hello-world:latest
~~~

**docker image ls** confirms the image is in the local store. **docker image inspect** displays configuration, ID, architecture, OS, and RepoDigests recorded by the engine. If you need to record evidence for a check, log the timestamp, registry, repository, tag or digest, machine architecture, and pull/run outcome.

A successful run confirms the engine created and started a container from the image. **hello-world** does not make external API calls at runtime, so this result does not prove all outbound connectivity from container networks works.

## 7. Testing an Authenticated Private Registry

Public images on Docker Hub can often be pulled without logging in. Private registries usually require clients to authenticate before accessing repositories.

Log in with Docker:

~~~bash
docker login registry.example.com
~~~

The CLI prompts for credentials interactively. In automated pipelines, use a dedicated token or credential and pass the password via standard input:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" | docker login "$REGISTRY" \
  --username "$REGISTRY_USER" --password-stdin
~~~

Environment variables should be retrieved from the pipeline's secret store. Never embed passwords directly in command lines, Dockerfiles, committed config files, or build logs. Test accounts should have only **pull** permission on the repository being verified.

After logging in, pull the image from the private repository:

~~~bash
docker pull registry.example.com/team/hello-world:1.0
~~~

If login succeeds but pulling returns **denied** or **insufficient_scope**, the account is authenticated but lacks read permission on that repository. Check repository scopes and ACLs. When finishing tests on a shared machine, log out:

~~~bash
docker logout registry.example.com
~~~

With Podman, the equivalent commands are **podman login**, **podman pull**, and **podman logout**.

## 8. Separating Connection Layers During Diagnosis

Not every pull error is a network error. Identify the first step that fails:

| Check layer | Success indicator | Error example | Action |
|---|---|---|---|
| CLI and engine | **docker version** shows client/server; **docker info** returns details | Cannot connect to the Docker daemon | Start engine, check permissions and context |
| DNS | Registry hostname resolves | Could not resolve host | Check DNS, VPN, search domain, and resolver config |
| TCP and TLS | HTTPS connection to registry completes | Timeout, refused, x509 | Check firewall, proxy, port 443, CA, and certificates |
| Registry API | **/v2/** returns 200 or 401 challenge | 404, 5xx, or proxy error | Check URL, reverse proxy, and registry status |
| Authentication | Client obtains a valid token | unauthorized, token invalid | Check credentials, realm, token expiry, and system clock |
| Authorization | Repository allows pull | denied, insufficient_scope | Grant pull permission on the target repository |
| Repository and reference | Manifest for tag/digest is found | manifest unknown, name unknown | Check registry name, namespace, repository, and tag |
| Architecture | Manifest has a compatible platform | no matching manifest | Choose an image supporting the architecture or specify matching platform |
| Local storage | Layers are written to image store | no space left on device | Free disk space or expand engine storage capacity |

An effective approach is troubleshooting from lower layers upward: first check the engine, then DNS/TLS, API endpoint, authentication, permissions, and finally manifest, architecture, and storage. This avoids changing credentials when the real culprit is DNS or a certificate.

## 9. Common Errors and Fixes

**Cannot connect to Docker Engine.** This occurs before the client calls the registry. Verify Docker Desktop or the Docker service is running, check the active context, and inspect socket/pipe permissions. If using a remote engine, test connectivity to the remote endpoint.

**Could not resolve hostname.** Verify the registry hostname spelling, engine environment DNS, VPN, and proxy settings. Internal registries may require corporate network or internal DNS access.

**TLS certificate error.** Check system date and time, certificate expiration, hostname in SANs, and the CA chain. If your organization uses an internal CA or TLS-inspecting proxy, install the trusted CA according to platform guidelines. Never disable TLS verification to bypass errors in real environments.

**401 Unauthorized.** The registry has not received valid credentials. Inspect the **WWW-Authenticate** header, log in to the exact hostname, and ensure the client requests a token with the required scope. Tokens may be expired or issued for a different service.

**403 Forbidden or denied.** The identity may be authenticated yet lack permission to pull the repository. Check namespace, service account permissions, and repository policies.

**429 Too Many Requests or rate limit message.** The registry limits request or pull rates. Use issued credentials, reduce redundant pulls, leverage appropriate caches, and retry per registry-specified wait times.

**manifest unknown or repository not found.** Confirm the repository path, namespace, tag, and registry. Some registries conceal unauthorized private repositories and return 404 instead of detailed permission errors.

**no matching manifest for the requested platform.** Registry connectivity may be fine; the image lacks a manifest for the OS or architecture the engine is running. Check architecture via **docker info** or image metadata, and choose a matching build.

**no space left on device.** The engine could download data but ran out of space to store images or temporary layers. Check filesystem capacity and unused images before cleaning up.

## 10. Common Pitfalls When Testing Connectivity

**Image pulling and container networking are two different tests.** During a pull, the engine process accesses the registry to fetch the image. When a container runs, it uses the container's network namespace and network configuration. A successful pull does not prove an application inside the container can reach external databases, DNS, or APIs.

**Successful login does not prove pull permission for every repository.** A token may cover only one scope or repository group. Pull from the exact repository required for deployment to verify actual permissions.

**An image already in cache does not mean the registry is currently reachable.** A container can run from a cached local image even when the registry is offline. To test registry connectivity, run an explicit pull or force the engine to check the image before running.

**Testing from the host may differ from the engine's environment.** Docker Desktop may run the engine inside a VM; Docker context may point to a remote host. DNS, proxy, CA, and firewall must be verified in the exact environment performing the pull.

**Tags are not immutable identifiers.** Tags like **latest** can point to different content over time. When recording test or deployment results, capture the digest received by the engine.

## 11. Quick Repeatable Verification Procedure

With Docker Engine installed, the basic procedure is:

~~~bash
# 1. Check client and engine
docker version
docker info

# 2. Check registry endpoint
curl -i https://registry-1.docker.io/v2/

# 3. Pull minimal image
docker pull docker.io/library/hello-world:latest

# 4. Run container and observe output
docker run --rm docker.io/library/hello-world:latest

# 5. Record image metadata
docker image inspect docker.io/library/hello-world:latest
~~~

If the registry requires login, add a **docker login** step before pulling. For a private registry, substitute the provided hostname, repository, and tag. Record the result of each step to pinpoint which layer any failure occurs in.

## 12. Completion Checklist

A registry connectivity check passes when:

- The CLI communicates with the container engine in the right context.
- The engine runtime environment resolves the registry hostname and connects over HTTPS.
- The API endpoint returns a valid response; authentication challenges are understood.
- The account has pull permission on the target repository if authentication is required.
- The minimal image pulls successfully and its digest/metadata can be inspected.
- A container from that image is created, runs, and exits as designed.
- Results are recorded with hostname, repository, tag/digest, architecture, and test timestamp.

## Conclusion

The minimal **hello-world** image provides a quick test to verify that the container engine can contact a registry, fetch manifests and layers, and launch a container. To diagnose failures, check layer by layer: engine, DNS, HTTPS/TLS, registry API, authentication, repository permissions, manifest, architecture, and storage capacity. Recording digests alongside pull/run results and running checks in the engine's actual environment lets operations teams determine accurately whether the image delivery path is ready for subsequent deployment steps.
