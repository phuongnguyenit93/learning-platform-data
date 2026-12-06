# Lab Running a Local Registry, Pushing an Image, and Pulling Again by Digest

## 1. Objectives and Expected Outcomes

In a container workflow, building an image only produces an artifact on the local machine or builder. To deploy across multiple environments, the image must be stored in a registry accessible to Docker Engines. A registry stores image manifests and layers; clients can push images to the registry and then pull them onto another machine or at another time.

This lab sets up a local registry using the official Docker Distribution image, persists registry data in a named volume, builds a test image, tags it with the registry address, pushes the image, and pulls it back by digest. Digests allow referencing the exact published content, even if a tag is later updated to point to another image.

This lesson belongs to the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. A registry is the distribution link between the build environment and the container runtime environment.

After completing this lab, learners will be able to:

- Explain the roles of registry, repository, tag, manifest, layer, and digest.
- Run a local registry and verify the V2 API endpoint.
- Use a named volume to preserve registry data when the registry container is recreated.
- Build a test image and tag it with the registry's hostname/port.
- Push an image and read the digest confirmed by the registry.
- Pull an image using a `repository@sha256:digest` reference.
- Verify the digest and run the pulled image.
- Distinguish mutable tags from content-addressable digests.
- Diagnose connection, port, TLS, authentication, and incorrect repository path errors.
- Clean up lab resources while understanding which operation deletes registry data.

## 2. Operating Model

### 2.1. The Registry Sits Between Build and Runtime

A registry is a service for storing and distributing images. Docker Engine or BuildKit acts as a client when pushing and pulling. In the lab, the registry runs as a separate container on the same Docker host.

~~~mermaid
flowchart LR
    A["Dockerfile + build context"] --> B["docker build"]
    B --> C["Local image"]
    C --> D["docker tag"]
    D --> E["docker push"]
    E --> F["Local Registry"]
    F --> G["docker pull by digest"]
    G --> H["Verified image"]
    H --> I["docker run"]
~~~

A registry does not run applications in place of a container runtime. It stores and serves manifests and layers; Docker Engine downloads the image first and then creates containers.

### 2.2. Components to Distinguish

| Component | Role | Example |
|---|---|---|
| Registry | Service storing images | `localhost:5000` |
| Repository | Named group of images in a registry | `lab/registry-demo` |
| Tag | Human-readable label that can be updated | `1.0`, `stable` |
| Manifest | Describes image config and layers | OCI or Docker schema 2 manifest |
| Manifest index | Points to multiple platform manifests | Multi-architecture image |
| Layer | Shared and distributed filesystem content | Alpine layer, application layer |
| Digest | Content identifier computed by hashing | `sha256:...` |

A tag-based image reference has the form:

~~~text
localhost:5000/lab/registry-demo:1.0
~~~

A digest-based reference has the form:

~~~text
localhost:5000/lab/registry-demo@sha256:<digest>
~~~

Tags are convenient for humans and release workflows. Digests are appropriate when pinning the exact artifact that was tested or approved.

## 3. Preparing the Lab Environment

Requirements:

- Running Docker Engine.
- Docker CLI with permission to connect to the daemon.
- Network connectivity to pull the registry image and base image initially.
- Free TCP port 5000 on the Docker host.
- Permissions to create containers, volumes, and images.
- A terminal to run commands.

Check Docker:

~~~bash
docker version
docker info
docker context show
~~~

Verify that the CLI connects to the intended Docker Engine. If using a remote context, any `localhost` address in push/pull commands is resolved from the Docker daemon's perspective, not necessarily from the machine running the terminal. This lab uses a local daemon so `127.0.0.1:5000` is straightforward to test.

Check that port 5000 is not already used by another service. If the port is busy, choose another port such as 5001 and use that address consistently in subsequent commands.

## 4. Creating Persistent Storage for the Registry

A registry stores manifests and layers in its filesystem. Running a registry container without attaching separate storage places data inside the container's writable layer, where it is lost when the container is removed.

Create a named volume:

~~~bash
docker volume create registry-data
~~~

Inspect the volume:

~~~bash
docker volume inspect registry-data
~~~

This volume has a lifecycle independent of the registry container. When the registry container is replaced, the new container can reattach the same volume to continue serving pushed images.

## 5. Running the Local Registry

### 5.1. Starting the Registry

Run the official registry image:

~~~bash
docker run -d \
  --name local-registry \
  --restart unless-stopped \
  -p 127.0.0.1:5000:5000 \
  --mount type=volume,source=registry-data,target=/var/lib/registry \
  registry:2
~~~

Explanation:

- `--name local-registry`: names the registry container.
- `--restart unless-stopped`: automatically restarts the container after a daemon restart unless intentionally stopped.
- `-p 127.0.0.1:5000:5000`: publishes the registry port only on the host loopback interface.
- `--mount ...`: attaches the named volume to the registry data directory.
- `registry:2`: Docker Distribution Registry v2 image used for the lab.

If the host port was changed, e.g. to 5001, update the publish flag to `127.0.0.1:5001:5000` and use `localhost:5001` in the following steps.

### 5.2. Confirming the Container Is Running

~~~bash
docker ps --filter name=local-registry
docker logs --tail=50 local-registry
docker inspect local-registry --format '{{json .Mounts}}'
~~~

Confirm the container is in the `running` state, logs show no initialization errors, and the `registry-data` mount has destination `/var/lib/registry`.

### 5.3. Checking the Registry HTTP API V2

Using `curl`:

~~~bash
curl -i http://127.0.0.1:5000/v2/
~~~

A working registry typically returns HTTP 200 with an empty body or small JSON object. If the registry is configured with authentication, the endpoint may return HTTP 401 with an auth challenge header; that still indicates the service is responding and requesting login.

If `curl` is unavailable, you can use PowerShell:

~~~powershell
Invoke-WebRequest -Uri http://127.0.0.1:5000/v2/ -UseBasicParsing
~~~

Do not rely solely on container `running` status. Checking the API confirms the service is actually accepting requests on the published port.

## 6. Understanding Registry Addresses and Repository Naming

Docker identifies a registry from the leading component of an image reference when that component contains a hostname or port. In this lab:

- Registry host: `localhost`
- Registry port: `5000`
- Repository: `lab/registry-demo`
- Tag: `1.0`

Full image reference:

~~~text
localhost:5000/lab/registry-demo:1.0
~~~

Do not use spaces or uppercase letters in repository names. Use lowercase letters and hyphens when needed. The repository path must match consistently across tag, push, pull, and API checks.

If the registry resides on another machine, replace `localhost` with a hostname or IP address reachable by the Docker daemon, for example:

~~~text
registry.lab.example:5000/lab/registry-demo:1.0
~~~

When using a registry over a network, configure DNS, firewalls, TLS, and authentication according to environment policy. Never expose an unauthenticated registry to a public network.

## 7. Creating a Test Image

### 7.1. Creating the Dockerfile

In an empty lab directory, create `Dockerfile`:

~~~dockerfile
FROM alpine:3.21

LABEL org.opencontainers.image.title="registry-demo"
LABEL org.opencontainers.image.description="Image used for a local registry lab"

CMD ["sh", "-c", "echo image-from-local-registry && sleep 3600"]
~~~

The image uses Alpine to stay compact. The `CMD` prints a message and then keeps the container running long enough to observe.

### 7.2. Building the Image

Run inside the directory containing `Dockerfile`:

~~~bash
docker build -t registry-demo:1.0 .
~~~

Inspect the local image:

~~~bash
docker image ls registry-demo
docker image inspect registry-demo:1.0 --format '{{.Id}}'
~~~

The `build` command creates the image on the current Docker daemon. The image is not stored in the registry until tagged and pushed.

## 8. Tagging the Image for the Registry Address

Create a new tag pointing to the same local image:

~~~bash
docker tag registry-demo:1.0 localhost:5000/lab/registry-demo:1.0
~~~

Check both tags:

~~~bash
docker image ls registry-demo
docker image ls localhost:5000/lab/registry-demo
~~~

Tagging does not create an independent copy of layers locally. It creates an additional name reference pointing to the image. The hostname and port portion of the tag tell Docker which registry to push the image to.

If tagged with the wrong hostname, port, or repository path, `push` may target the wrong registry or fail with an unreachable endpoint error.

## 9. Pushing the Image to the Registry

Run:

~~~bash
docker push localhost:5000/lab/registry-demo:1.0
~~~

Docker performs these main steps:

1. Connects to the registry at `localhost:5000`.
2. Checks which layers already exist in the registry.
3. Uploads layers missing from the registry.
4. Sends the image manifest and tag.
5. Receives confirmation that the manifest was stored.

Output typically looks like:

~~~text
The push refers to repository [localhost:5000/lab/registry-demo]
...
1.0: digest: sha256:0123456789abcdef... size: 856
~~~

The digest in this example is illustrative. Use the actual digest returned by `push` on your lab machine.

### 9.1. Existing Layers May Not Be Re-Uploaded

If the registry already holds a layer with identical content, Docker can skip uploading that layer. This is why a second push can be faster. The registry stores content-addressable blobs, and manifests reference the corresponding layers.

### 9.2. What Does a Successful Push Mean?

A successful push means the registry accepted the uploaded content and associated the manifest with the reference/tag. It does not prove the image will run correctly on every architecture or environment. You still must pull it back, verify the digest, and run smoke tests.

## 10. Recording the Image Digest

### 10.1. Reading the Digest from Push Output

At the end of `docker push` output, Docker typically prints:

~~~text
1.0: digest: sha256:<digest> size: <bytes>
~~~

Copy the full value starting with `sha256:` and store it with release notes or pipeline logs. Never invent a digest from a tag, and never truncate a digest when using it in a pull command.

The digest is the hash of the manifest accepted by the registry during that push. For a single-platform image in this lab, this is typically that image's manifest digest.

### 10.2. Checking Tag and Digest with `docker image ls`

~~~bash
docker image ls --digests localhost:5000/lab/registry-demo
~~~

The `DIGEST` column may display the digest if Docker recorded the metadata. Depending on Docker version and local image state, this column may display `<none>`; in that case, use the digest from the `push` output or read the Registry API header.

### 10.3. Reading the Digest from the Registry API

The Registry Distribution API supports fetching a manifest by tag and returns the `Docker-Content-Digest` header. For example:

~~~bash
curl -sI \
  -H "Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json" \
  http://127.0.0.1:5000/v2/lab/registry-demo/manifests/1.0
~~~

Look for the header:

~~~text
Docker-Content-Digest: sha256:<digest>
~~~

The digest in the header must be used verbatim. If the registry requires authentication, send credentials securely in a manner appropriate for the environment.

### 10.4. Distinguishing Manifest Digest from Index Digest

This lab builds a single-platform image. In multi-platform workflows, a tag can point to a manifest index containing multiple child manifests. The index digest differs from each child manifest's digest. When pulling by index digest, the runtime selects the child manifest matching the host platform.

When releasing multi-architecture images, document clearly whether the recorded digest is an index digest or a single-platform manifest digest; do not compare the two digest levels as if they should match.

## 11. Pulling the Image Again by Digest

### 11.1. Constructing an Immutable Reference

Suppose `push` returned the digest:

~~~text
sha256:0123456789abcdef...
~~~

Full reference:

~~~text
localhost:5000/lab/registry-demo@sha256:0123456789abcdef...
~~~

Replace the example with the entire actual digest. Do not include a tag after `@`; digest reference syntax uses `repository@digest`.

### 11.2. Pulling by Digest

~~~bash
docker pull localhost:5000/lab/registry-demo@sha256:<digest>
~~~

Docker requests the manifest matching the requested digest from the registry. If the manifest content does not match the requested digest, the pull fails.

Pulling by digest reproduces the exact tested content, even if tag `1.0` is later updated to point to a different image.

### 11.3. Verifying the Image After Pulling

~~~bash
docker image inspect localhost:5000/lab/registry-demo@sha256:<digest> \
  --format '{{.Id}} {{json .RepoDigests}}'
~~~

You can also inspect:

~~~bash
docker image ls --digests localhost:5000/lab/registry-demo
~~~

Verify that the expected reference appears in `RepoDigests`. Image ID identifies the image config locally in Docker; `RepoDigest` is the manifest/index digest in the registry. These two values can differ because they identify different objects.

## 12. Running the Pulled Image and Verifying Behavior

Run a container from the digest reference:

~~~bash
docker run --rm \
  localhost:5000/lab/registry-demo@sha256:<digest>
~~~

Expected output:

~~~text
image-from-local-registry
~~~

The `run` command confirms Docker can use the pulled image and launch the process inside it. Because `CMD` runs `sleep 3600`, the container continues running until timeout; `--rm` automatically removes the container when the process exits.

You can check from another terminal:

~~~bash
docker ps --filter ancestor=localhost:5000/lab/registry-demo:1.0
~~~

If the container exits immediately after printing the message because you altered `CMD`, that may be normal behavior. Check exit code and logs before concluding the image is broken.

## 13. Verifying the Registry Stored the Repository

### 13.1. Listing Repositories

With authentication disabled on the lab registry:

~~~bash
curl http://127.0.0.1:5000/v2/_catalog
~~~

Output may look like:

~~~json
{
  "repositories": [
    "lab/registry-demo"
  ]
}
~~~

The catalog endpoint lists repositories advertised by the registry. On large registries, results may be paginated and will not necessarily return all repositories in a single response.

### 13.2. Listing Repository Tags

~~~bash
curl http://127.0.0.1:5000/v2/lab/registry-demo/tags/list
~~~

Example output:

~~~json
{
  "name": "lab/registry-demo",
  "tags": [
    "1.0"
  ]
}
~~~

Catalog and `tags/list` confirm repository names and tags. To pinpoint the exact artifact, continue using the digest reference.

### 13.3. Verifying Registry Data Survives Container Recreation

You can stop and remove the registry container, then create a new container with the same volume:

~~~bash
docker rm -f local-registry

docker run -d \
  --name local-registry \
  --restart unless-stopped \
  -p 127.0.0.1:5000:5000 \
  --mount type=volume,source=registry-data,target=/var/lib/registry \
  registry:2
~~~

Once the registry starts, check again:

~~~bash
curl http://127.0.0.1:5000/v2/lab/registry-demo/tags/list
~~~

The repository remains intact because data is stored in the `registry-data` named volume rather than the registry container's writable layer.

## 14. Tags Are Mutable; Digests Identify Content

### 14.1. Tags Are Updatable Reference Names

A tag such as `1.0` or `stable` can be pushed again to point to a different manifest, depending on registry policy. Consequently, running the same tag-based pull at two different times can yield different content.

### 14.2. Digests Identify Content

A digest is computed from the manifest content. When manifest content changes, the corresponding digest also changes. Pulling by digest ensures the client requests the exact identified content.

A digest does not replace signatures or provenance verification. It verifies hash integrity of the referenced content, but does not by itself prove who built the image or that the image is safe. In real release workflows, combine digests with signatures, provenance, SBOMs, and registry policies.

### 14.3. Updating a Tag to Observe the Difference

In the lab, you can edit the `Dockerfile` so the output changes, rebuild the same local tag, re-tag, and push again:

~~~bash
docker build -t registry-demo:1.0 .
docker tag registry-demo:1.0 localhost:5000/lab/registry-demo:1.0
docker push localhost:5000/lab/registry-demo:1.0
~~~

The second push will return a new digest. Compare the old and new digests. The old digest still identifies the old manifest if the registry still retains that content; moving tag `1.0` to the new manifest does not alter the old digest.

Registries may have separate garbage collection and retention policies. If old content has been garbage-collected or deleted, pulling the old digest will fail even if the digest remains recorded in release notes.

## 15. Registry Security and Configuration

### 15.1. HTTP Registry Is Only for Isolated Labs

This lab publishes the registry on loopback `127.0.0.1` to restrict access to the host machine. Never expose an unauthenticated HTTP registry to a public network.

Docker daemon generally requires HTTPS for registries not considered safe loopback addresses. When using an HTTP registry on another hostname/IP, configuring an insecure registry in the Docker daemon may be required. Apply this only in controlled test environments, document the exact `host:port`, and restart the daemon per OS procedures.

In shared environments, configure TLS with trusted certificates and user authentication. Never pass credentials in URLs or record passwords in shell history.

### 15.2. Using a Registry from Other Machines

To allow other clients to access the registry, you must:

- Publish the port on an appropriate interface, not just loopback.
- Open firewall rules for authorized sources.
- Configure stable DNS or hostname resolution.
- Enable TLS and authentication.
- Configure CA/certificates on client Docker daemons.
- Restrict push and pull permissions per repository.
- Maintain planned backups, retention, and garbage collection.

Changing the publish address to `0.0.0.0:5000:5000` only makes the service listen on all interfaces; it does not provide TLS, authentication, or access control.

### 15.3. Do Not Delete the Volume to Fix Routine Registry Errors

When the registry container fails, read logs, inspect mounts, and check the filesystem first. Deleting `registry-data` deletes the lab's image store. When recreating the container, reattach the existing volume.

## 16. Common Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Connection refused | Registry not running or wrong port mapping | `docker ps`, `docker logs`, check host port |
| Port is already allocated | Port 5000 already used by another service | Choose another host port and update all references |
| HTTP response to HTTPS client | Docker daemon requires TLS for HTTP registry | Use loopback for lab or configure TLS; only configure insecure registry in isolated labs |
| `unauthorized: authentication required` | Registry has auth enabled or invalid credentials | Log in via `docker login` and check repository permissions |
| `denied: requested access` | Wrong repository path or insufficient push permissions | Verify namespace/repository and ACLs |
| `no basic auth credentials` | Client has not sent required credentials | Run `docker login` to exact registry `hostname:port` |
| `manifest unknown` | Tag or digest does not exist in repository | Check `push` output, `tags/list`, and reference |
| `name unknown` | Wrong repository path or not yet pushed | Compare paths in `tag`/`push`/`pull` |
| Digest mismatch or pull not found | Wrong/truncated digest or content pruned from registry | Copy full digest from `push`/API and check retention |
| Registry loses images after recreate | Data resided only in writable layer or volume was not reattached | Check `Mounts` and reattach `registry-data` |
| Registry container exits repeatedly | Config, filesystem permissions, or storage failure | `docker logs`, inspect volume, check permissions and disk space |

### 16.1. Collecting Information When Push Fails

~~~bash
docker ps -a --filter name=local-registry
docker logs --tail=100 local-registry
docker inspect local-registry --format '{{json .Mounts}}'
curl -i http://127.0.0.1:5000/v2/
docker context show
~~~

Examine Docker CLI errors alongside registry logs from the same timestamp. Client-side errors can stem from TLS, DNS, or credentials; registry logs show whether requests actually reached the service.

### 16.2. Checking Volume Capacity

~~~bash
docker volume inspect registry-data
docker system df -v
~~~

If the filesystem is full, the registry cannot write layers or manifests. Check the host filesystem and storage backend; do not manually delete internal files inside the volume while the registry is running.

## 17. Cleaning Up Lab Resources

### 17.1. Removing the Registry Container While Keeping Data

If you want to stop the registry while keeping repositories for later practice:

~~~bash
docker rm -f local-registry
~~~

The named volume `registry-data` remains intact. When needed again, start a new registry container attaching the same volume.

### 17.2. Removing Local Test Images

When local images are no longer needed:

~~~bash
docker image rm registry-demo:1.0
docker image rm localhost:5000/lab/registry-demo:1.0
~~~

Removing local tags does not delete the repository from the registry. The registry stores its data separately in `registry-data`.

### 17.3. Removing All Registry Data

Only when certain pushed images are no longer needed, you can delete the volume:

~~~bash
docker rm -f local-registry
docker volume rm registry-data
~~~

Deleting the volume removes local registry data. Do not run this command if the volume contains images you need to keep. In shared environments, only registry administrators should perform cleanup under retention and garbage collection policies.

## 18. Practice Exercise and Completion Criteria

Repeat the workflow yourself without copying digests from the examples:

1. Create a named volume for the registry.
2. Run the registry on loopback port 5000.
3. Verify the `/v2/` endpoint responds.
4. Build an image with distinct identifying output.
5. Tag the image as `localhost:5000/<repository>:<tag>`.
6. Push the image and record the actual digest.
7. Pull via `repository@sha256:<digest>`.
8. Verify `RepoDigests` via `docker image inspect`.
9. Run the pulled image and confirm output.
10. Remove the registry container, recreate it with the same volume, and verify the tag still exists.
11. Explain why tags and digests behave differently.
12. Clean up lab resources according to your choice of keeping or deleting registry data.

Completion criteria:

- Registry API V2 responds.
- Registry container attaches the proper named volume.
- Image pushed successfully.
- Full digest recorded from the registry.
- Pull by digest succeeds.
- Pulled image runs properly.
- Registry data persists after recreating the registry container.
- Learner distinguishes removing the registry container from deleting the `registry-data` volume.

## 19. Conclusion

A local registry provides a complete hands-on environment for the image distribution workflow: build, tag, push, capture digest, pull back, and run. A named volume mounted at `/var/lib/registry` preserves repository data across registry container replacements. Checking the V2 API endpoint, logs, and mounts confirms the service operates properly.

Tags are reference names that can be updated, whereas digests identify specific manifest content. Using `repository@sha256:digest` pulls the exact tested and recorded artifact. For multi-architecture images, distinguish the manifest index digest from individual platform child manifest digests.

This lab uses HTTP on loopback without authentication to simplify an isolated environment. Shared registries require TLS, authentication, authorization, backups, and retention. When finishing, distinguish removing the registry container from deleting the `registry-data` volume to avoid losing all pushed images.
