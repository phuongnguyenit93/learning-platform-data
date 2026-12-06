# Distinguishing Public, Private, and Local Registries

In the **Controlled Image Registries and Distribution** chapter, this lesson distinguishes three ways of providing container images: public registries, private registries, and local registries. All three can store and distribute images over OCI/Docker-compatible protocols, but they differ in access permissions, deployment location, operational responsibility, and data control.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. Choosing the right type of registry ensures images reach the right environment, the right users, and the right version while controlling push/pull permissions and artifact provenance.

## Learning Objectives

After this lesson, learners can:

- Explain registry, repository, image tag, manifest, blob, and digest.
- Distinguish a public registry from a private registry based on access policies.
- Identify a locally run registry and distinguish it from the local image store of Docker or Podman.
- Choose the appropriate registry type for development, testing, CI/CD, and production releases.
- Tag, push, and pull images through a registry using the Docker CLI.
- Set up a local registry for experimentation with persistent data storage.
- Understand the roles of authentication, authorization, TLS, secrets, and credential helpers.
- Evaluate operational factors such as availability, backup, retention, scanning, signing, and replication.

## 1. What Is a Registry?

A container registry is a service that stores, indexes, and distributes container images. A registry receives images from a build process or client via a push operation, and then provides images to other machines via a pull operation. Registries typically support manifests, image indexes, metadata, and blobs containing filesystem layers.

An image reference typically has the structure:

~~~text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
~~~

Examples:

~~~text
docker.io/library/nginx:1.27
ghcr.io/acme-platform/orders-api:2.4.1
registry.example.com/platform/orders-api:2.4.1
localhost:5000/dev/orders-api:2.4.1
~~~

Meaning of each component:

- **Registry host:** address of the registry service, such as `docker.io`, `ghcr.io`, `registry.example.com`, or `localhost:5000`.
- **Namespace:** group, organization, or account owning the repository. Some registries have their own namespace conventions.
- **Repository:** name of a collection of related images, typically representing an application or component.
- **Tag:** human-readable label pointing to an image or manifest, such as `2.4.1`, `staging`, or `latest`.

If the registry host is omitted, the Docker CLI usually defaults to Docker Hub. For example, `nginx:1.27` is interpreted as a repository on Docker Hub.

### How Do Registry, Repository, and Image Differ?

| Concept | Role | Example |
|---|---|---|
| Registry | Service providing storage and distribution APIs | Docker Hub, GHCR, internal registry |
| Repository | Space storing versions of an image with the same name | platform/orders-api |
| Image manifest | Describes the config and layers of an image | Manifest for linux/amd64 |
| Image index | Collection of manifests by platform | Multi-platform image for amd64 and arm64 |
| Blob | Content data such as layers or config | Compressed layers and config JSON |
| Tag | Mutable reference name | 2.4.1, stable |
| Digest | Content-based identifier | sha256:... |

A registry does not necessarily store a single monolithic image file. It stores components using a manifest and blob structure. When a client pulls an image, the engine retrieves the matching manifest and downloads the required blobs; layers already present locally can be reused.

## 2. Three Concepts to Separate: Public, Private, and Local

The three terms in this lesson describe different dimensions:

- **Public:** emphasizes visibility and access policy. Users can pull public images under the service's terms; pushing usually still requires authentication and write permissions.
- **Private:** emphasizes access restricted to authorized accounts, groups, or systems. A private registry can be cloud-hosted by a provider or self-hosted by an organization.
- **Local:** emphasizes deployment location or network scope. The registry runs on a developer machine, a LAN host, or an internal server. It may still require login or allow access only within a private network.

Therefore, these three categories are not always mutually exclusive. A locally run registry can be private because it is only exposed on a LAN and requires authentication. A cloud-hosted registry service can contain both public and private repositories.

## 3. Public Registries

A public registry allows the community or users outside the organization to access images under the repository's public policy. It is commonly used to distribute base images, open-source images, developer tools, and publicly released artifacts.

Examples of services that can provide public repositories:

- **Docker Hub:** widely used registry offering public and private repositories.
- **GitHub Container Registry (GHCR):** registry integrated with the GitHub ecosystem, supporting public or private packages.
- **Quay.io:** registry service usable for public and private repositories.
- **Other public registries:** operated by projects or providers compliant with OCI Distribution.

### Characteristics

- Users can pull images without explicit permissions if the repository is public and the service permits anonymous pulls.
- Pushing generally requires logging in and having write access to the namespace/repository.
- Public images can be used as base images or dependencies in a Dockerfile.
- Services may enforce rate limits, quotas, storage caps, or terms of service.
- Publishers must pay attention to repository naming, tags, digests, licenses, and provenance details.

### Example: Pulling a Public Image

~~~bash
docker pull nginx:1.27
docker pull alpine:3.20
~~~

Docker interprets these two references as belonging to the default registry. You can also write the full host:

~~~bash
docker pull docker.io/library/nginx:1.27
~~~

### Pushing an Image to a Public Repository

Assuming you have write permission to the `example-team` namespace:

~~~bash
docker login
docker tag orders-api:2.4.1 example-team/orders-api:2.4.1
docker push example-team/orders-api:2.4.1
~~~

The `docker login` command authenticates with the default registry. The repository must belong to a namespace the account is permitted to push to. A public repository does not mean everyone has permission to write images to it.

### When Should You Use a Public Registry?

- Distributing base images or open-source tools.
- Sharing demo, workshop, or lab exercise images.
- Publishing container products for customers or the community.
- Publishing images that need to be pulled by many independent environments.

Never push images containing internal source code, secrets, customer data, or private configuration to a public repository. Before publishing, inspect layers and metadata because deleting a file in a later layer does not remove sensitive content written in an earlier layer.

## 4. Private Registries

A private registry restricts access based on identity or policy. The service may be operated by a cloud provider or self-hosted by an organization. Examples include Amazon Elastic Container Registry (ECR), Azure Container Registry (ACR), Google Artifact Registry, GitLab Container Registry, and OCI-compliant deployments such as Harbor.

### Characteristics

- Users or workloads must authenticate before pulling or pushing according to policy.
- Read and write permissions can be granted separately per repository, project, namespace, or group.
- Can integrate with IAM, SSO, service accounts, tokens, or the platform's authentication mechanism.
- Organizations control visibility, retention, auditing, vulnerability scanning, and replication depending on service features.
- Private registries are suited for storing internal application images, tested images, and release artifacts.

Private does not mean the registry must reside in the organization's own data center. A cloud-hosted registry is still private if its repositories are restricted to authorized identities.

### Logging In and Pulling a Private Image

Example with a custom-hosted registry:

~~~bash
docker login registry.example.com
docker pull registry.example.com/platform/orders-api:2.4.1
~~~

The Docker CLI stores authentication info according to the configured credential store/helper. Do not share Docker config files containing credentials or tokens with others.

### Tagging and Pushing a Private Image

~~~bash
docker tag orders-api:2.4.1 \
  registry.example.com/platform/orders-api:2.4.1

docker push registry.example.com/platform/orders-api:2.4.1
~~~

The image name must include the exact registry host and repository path. If the tag is simply `orders-api:2.4.1`, Docker treats it as belonging to the default registry rather than the private registry.

### Read and Write Permissions

A typical permission model:

| Identity | Appropriate permissions |
|---|---|
| Developer | Pull base images and push images to assigned development repositories |
| CI build identity | Push to the application's repository, read required base images |
| Runtime node | Pull only approved deployable images |
| Release manager | Manage release tags or promotions according to workflow |
| Registry administrator | Manage configuration, policies, storage, and users |

Do not grant administrator permissions to every pipeline or runtime node. CI typically only needs push access to specific repositories; nodes running applications typically only need pull access.

## 5. Local Registries

A local registry is a registry service deployed on a personal workstation, a LAN server, or an internal development environment. It exposes a real registry endpoint, allowing Docker/Podman to push and pull images over the registry protocol.

A local registry is useful when:

- Practicing push/pull workflows without publishing images to the Internet.
- Testing build and deploy pipelines.
- Sharing images among machines on a development network.
- Experimenting with registry configuration, TLS, and authentication.
- Acting as a registry cache or mirror in a lab environment.

A local registry can listen solely on loopback, such as `localhost:5000`, or be exposed on an internal network via a server hostname/IP. If multiple machines need access, configure DNS or network addressing, firewall rules, TLS, and appropriate authentication.

### Starting a Local Registry for Testing

Docker Distribution provides the `registry` image. You can run a lab registry:

~~~bash
docker volume create registry-data

docker run -d \
  --name local-registry \
  --restart=always \
  -p 5000:5000 \
  -v registry-data:/var/lib/registry \
  registry:2
~~~

This command:

- Creates the named volume `registry-data` so registry data persists if the registry container is replaced.
- Runs the registry service on port 5000 inside the container.
- Publishes port 5000 to the host.
- Sets a restart policy so the registry restarts according to Docker rules.

This is a local lab configuration. When exposing a registry to other machines or using it in shared environments, configure TLS, authentication, network access, and backups per operational requirements.

Inspect the container:

~~~bash
docker ps --filter name=local-registry
docker logs local-registry
~~~

You can check the API version endpoint:

~~~bash
curl http://localhost:5000/v2/
~~~

For a running registry without authentication required, the endpoint typically returns an empty JSON object or an API-compatible response. HTTP status codes and response bodies should be verified against the registry configuration.

### Tagging and Pushing an Image to a Local Registry

Assuming the image `orders-api:2.4.1` is already in the local image store:

~~~bash
docker tag orders-api:2.4.1 localhost:5000/dev/orders-api:2.4.1
docker push localhost:5000/dev/orders-api:2.4.1
~~~

Then pull it back using the registry reference:

~~~bash
docker pull localhost:5000/dev/orders-api:2.4.1
~~~

Inspect local tags:

~~~bash
docker image ls localhost:5000/dev/orders-api
~~~

The address `localhost:5000` is resolved from the perspective of the Docker daemon processing the command. If the CLI connects to a remote daemon, `localhost` refers to the machine running the daemon rather than the machine where the terminal is open. This is a common cause of issues when pushing/pulling a local registry over a remote context.

### Stopping and Restarting the Local Registry

~~~bash
docker stop local-registry
docker start local-registry
~~~

The named volume preserves registry data independently of the container lifecycle. If you remove the container while keeping the volume, you can recreate the registry container and attach that volume. Do not delete the volume while pushed images are still needed.

## 6. How Does a Local Registry Differ from a Local Image Store?

This is a very common point of confusion:

- **Local image store:** where Docker Engine or Podman stores images on the machine to run containers. Images can be built or pulled without pushing to a registry.
- **Local registry:** a registry service with an endpoint and API for clients to push/pull images. The service can run on that same machine or on an internal server.

Example of building an image:

~~~bash
docker build -t orders-api:2.4.1 .
~~~

The resulting image is created in the local image store. This command has not pushed the image to any registry.

Tagging with a registry and pushing:

~~~bash
docker tag orders-api:2.4.1 localhost:5000/dev/orders-api:2.4.1
docker push localhost:5000/dev/orders-api:2.4.1
~~~

Now the image is transferred from the local image store to the registry service. Another machine can pull the image from the registry if it can reach the endpoint and has permissions.

| Operation | Local image store | Local registry |
|---|---|---|
| `docker build` | Stores output image in the store per default output | Does not automatically receive the image |
| `docker run image:tag` | Uses local image if present or pulls from registry per rules | Not accessed merely because the registry is running |
| `docker tag` | Adds another local reference | Does not send data to the registry |
| `docker push` | Reads image from the store to send out | Receives manifests and blobs |
| `docker pull` | Receives image and stores it in the store | Serves manifests and blobs |
| Sharing images to other machines | Not shared automatically | Can be shared over a network endpoint |

If you only need to run containers on the same machine, the local image store may suffice. If another machine needs to pull the image or you need to test realistic distribution flows, a registry service is required.

## 7. Comparing Public, Private, and Local Registries

| Criterion | Public registry | Private registry | Local registry |
|---|---|---|---|
| Primary focus | Broad publication and accessibility | Identity and permission control | Deployment location close to development environment |
| Access scope | Internet or networks able to reach the service | Authorized users/workloads | Loopback, LAN, or internal network |
| Authentication | May allow anonymous pull; push usually requires login | Generally requires authentication | Depends on configuration; unauthenticated lab or authenticated private |
| Operations | Typically provider-managed | Cloud-hosted or self-hosted | Typically managed by dev/ops teams |
| Suitable data | Public images, open source, base images | Internal images and release artifacts | Test images, lab pipelines, internal cache |
| Key risks | Unintended image exposure, rate limits, mutable tags | Permission/secret management, cost, and retention | Weak TLS/auth, lack of backup, single point of failure |
| Cross-organization sharing | Convenient if public | Based on granted permissions | Requires network connectivity and specific policies |
| Production use | Usable if compliant with policy | Very common | Suitable only if operated as a controlled production service |

A private registry can be hosted locally; therefore, when choosing, consider two separate questions: should the image be public, and where does the registry reside / who operates it?

## 8. Authentication, Authorization, and TLS

A registry stores images that may contain application code, internal libraries, and configuration details. Protecting a registry requires multiple layers:

### Authentication: Verifying Identity

Authentication answers the question "who is accessing?". Common mechanisms:

- Username/password.
- Access tokens or personal access tokens.
- Service accounts for CI/CD.
- Cloud IAM identities or workload identities.
- SSO/OIDC through the registry platform or an identity provider.

### Authorization: Restricting Actions

Authorization answers the question "what is this identity allowed to do?". Examples:

- Pull from repository A but not from repository B.
- Push to a development repository but not overwrite releases.
- Manage a project without modifying system-wide registry settings.

Separating pull and push permissions limits blast radius if a runtime node's credentials are compromised.

### TLS: Protecting Connections

TLS encrypts traffic and allows clients to verify the registry endpoint. For registries accessed over a network, use HTTPS with certificates trusted by clients. Avoid sending credentials over unprotected HTTP connections.

Some Docker Engines allow configuring insecure registries for lab environments. This exception weakens connection security and should not be used for production registries or shared networks. The proper approach is to configure valid TLS certificates and install trusted CAs on clients.

### Credentials in the Docker CLI

Log in:

~~~bash
docker login registry.example.com
~~~

Log out:

~~~bash
docker logout registry.example.com
~~~

In interactive environments, use a credential helper or secret store to protect credentials. In CI/CD, retrieve tokens from a secret manager or the platform's short-lived credential mechanism. Never commit credentials into repositories, Dockerfiles, build arguments, or scripts stored in source control.

## 9. Distributing Images Across Environments

A distribution flow typically includes these stages:

~~~mermaid
flowchart LR
    A[Developer / CI build] --> B[Local image store]
    B --> C[Push image]
    C --> D[Registry]
    D --> E[Pull by test environment]
    E --> F[Validation]
    F --> G[Promote approved image]
    G --> H[Production nodes pull]
~~~

Example:

1. CI builds the image from a specific commit.
2. Attach commit and version tags.
3. Push to a private registry.
4. The test environment pulls the image by tag or digest.
5. After testing and approval, the release is deployed using the verified digest.
6. Production nodes pull the exact same tested artifact.

Do not rebuild a separate image for production if the goal is to deploy the exact artifact that was tested. Promote the same image across environments and vary runtime configuration through deployment mechanisms.

### Push and Pull

~~~bash
# Tag with full registry reference
docker tag orders-api:2.4.1 \
  registry.example.com/platform/orders-api:2.4.1

# Push image to registry
docker push registry.example.com/platform/orders-api:2.4.1

# Pull image on another machine
docker pull registry.example.com/platform/orders-api:2.4.1

# Run container from pulled image
docker run --rm registry.example.com/platform/orders-api:2.4.1
~~~

The pulling machine needs DNS, network routing, TLS trust, and appropriate permissions. If the repository is private, the client must authenticate before pulling.

## 10. Tags Can Change, Digests Identify Content

Registries typically allow multiple tags to reference the same image. Tags like `stable`, `staging`, or `latest` can be updated to point to different artifacts.

Examples:

~~~text
registry.example.com/platform/orders-api:2.4.1
registry.example.com/platform/orders-api:stable
registry.example.com/platform/orders-api@sha256:...
~~~

Tags are suitable for locating images by release convention. Digests are suitable for pinning the exact manifest content. In production deployments requiring reproducibility, record the digest in release records or deployment manifests.

Inspect a manifest:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:2.4.1
~~~

For multi-platform images, a registry may store an OCI image index pointing to separate manifests per platform. The index digest and individual platform manifest digests can differ. Choose the right digest type according to deployment objectives.

## 11. Registry Mirrors and Pull-Through Caches

A registry mirror or pull-through cache reduces external bandwidth usage and speeds up image pulls. When a client requests an image, the mirror fetches content from the upstream registry and caches it so subsequent pulls do not re-download everything.

Benefits:

- Reduced latency when multiple nodes use the same base images.
- Saves outbound Internet bandwidth.
- Reduces direct dependency on upstream registries in certain scenarios.
- Centralizes access policies or observability over pull traffic.

Limitations:

- The cache does not necessarily contain every image or every tag.
- Mutable tags can introduce freshness and cache invalidation issues.
- A mirror does not automatically become an official publishing source.
- Behavior when upstream is unreachable or an image has never been cached must be defined.
- TLS, authentication, and cache retention still require management.

Do not confuse a mirror with a private registry holding images built and published by the organization. Mirrors typically serve upstream content; internal private registries typically store organizational artifacts.

## 12. Storage, Retention, and Backup

A registry is part of the software supply chain. If a registry loses data or runs out of storage, build/push pipelines and deployment environments can be disrupted.

Operational aspects to consider:

- **Storage backend:** filesystem, object storage, or provider-managed backend.
- **Retention policy:** keep release tags, currently deployed images, and rollback artifacts; clean up temporary images per policy.
- **Garbage collection:** remove unreferenced data following the registry's procedure. Never delete blobs manually without understanding reference mechanics.
- **Backup:** protect registry data, metadata, configuration, and details required for recovery.
- **Replication:** replicate artifacts across regions or data centers when high availability is needed.
- **Monitoring:** track disk usage, push/pull errors, latency, request rates, and backend health.
- **Audit:** log push, pull, delete, and permission change identities where supported by the service.

Retention should not delete old images solely by age. Keep versions currently deployed, artifacts needed for rollback, and images subject to organizational retention requirements.

## 13. Security Verification and Image Provenance

Registries can integrate with or connect to scanning, signing, and provenance tools:

- **Vulnerability scanning:** inspects packages inside images and reports known vulnerabilities.
- **Image signing:** verifies an artifact originated from a trusted pipeline or publishing identity.
- **Provenance/attestation:** describes the source, builder, and process that produced the image.
- **Policy enforcement:** blocks or warns on images that fail policy checks.
- **SBOM:** lists software components inside the image.

An image inside a private registry is not automatically safe. Push permissions must be restricted, credentials must be protected, images must be scanned, and artifacts must be verified proportionally to risk.

When pulling public images, do not rely solely on repository name or tag. Verify the source, digest, signature, and organizational policy before using one as a base image or deploying it.

## 14. Choosing a Registry by Stage

| Scenario | Usually appropriate choice | Reason |
|---|---|---|
| Learning Docker, practicing push/pull on one machine | Local registry | Practice registry workflows without publishing images |
| Using open-source base images | Trusted public registry | Easy access and sharing |
| Building internal applications | Private registry | Control permissions and internal artifacts |
| CI/CD for multiple teams | Private registry with IAM/SSO and auditing | Manage permissions by team and pipeline |
| Internal network with limited Internet | Internal private registry or mirror | Reduce upstream dependency |
| Publishing images for the community | Public registry | External users can pull |
| Multi-node production | Registry with availability, backups, and clear policies | Support stable deployments |
| Testing registry configurations | Local registry | Easy to create, destroy, and test in a lab |

Registry selection should consider image sensitivity, user count, deployment environment, audit requirements, cost, performance, and operational capability. No single option is optimal for every case.

## 15. Common Errors

### Accidentally Pushing to Docker Hub Instead of a Private Registry

If an image reference lacks a registry host, Docker usually uses the default registry. Verify the full tag before pushing:

~~~bash
docker image ls
docker image inspect orders-api:2.4.1
~~~

Then re-tag with the correct host:

~~~bash
docker tag orders-api:2.4.1 \
  registry.example.com/platform/orders-api:2.4.1
~~~

### Push Denied

Possible causes include not being logged in, expired token, missing write permissions, wrong namespace, or wrong repository path. Check the endpoint and current identity; grant proper push permissions on the target repository.

### Pulling a Private Image Fails with `unauthorized`

Authenticate with the correct registry host and verify the identity has read permissions on the repository. Logging into one registry host does not grant access to another.

### Local Registry Unreachable from Another Machine

`localhost` points only to the machine as seen by the client or daemon. Other machines need a reachable hostname/IP, open firewall port, DNS, and TLS configuration. If the Docker CLI uses a remote context, determine which host `localhost` refers to.

### Removing the Registry Container Loses Images

If registry data lived only inside the container's writable layer, removing the container can lose all data. Use a volume or persistent storage backend and verify backups.

### HTTP Registry Rejected by Docker

Docker Engine enforces policies protecting against registries without TLS. For shared environments, configure HTTPS and CA trust. Only use `insecure-registries` in an isolated lab when you understand the risks and transmit no sensitive data.

### Tag Points to an Unexpected Image

Tags can be overwritten or updated. Use digests for exact deployments, enable immutable tag policies if the registry supports them, and save release metadata.

### Registry Runs Out of Space

Check backend capacity, retention rules, old images, and garbage collection procedures. Never delete blobs directly while they are still referenced by manifests.

## 16. Lab: Running a Local Registry and Distributing an Image

The following exercise demonstrates the flow from local image store to registry service.

### Step 1: Create the Registry and Volume

~~~bash
docker volume create registry-data

docker run -d \
  --name local-registry \
  --restart=always \
  -p 5000:5000 \
  -v registry-data:/var/lib/registry \
  registry:2
~~~

### Step 2: Create a Test Image

~~~bash
mkdir registry-lab
cd registry-lab
~~~

Create a Dockerfile:

~~~dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "echo image-from-local-registry"]
~~~

Build the image:

~~~bash
docker build -t registry-demo:1.0 .
~~~

### Step 3: Tag for the Local Registry Endpoint

~~~bash
docker tag registry-demo:1.0 localhost:5000/lab/registry-demo:1.0
~~~

### Step 4: Push the Image

~~~bash
docker push localhost:5000/lab/registry-demo:1.0
~~~

### Step 5: Pull the Image and Run a Test

To simulate a client without the image, remove the test local references after confirming the push succeeded. Do not delete other images in use:

~~~bash
docker image rm registry-demo:1.0
docker image rm localhost:5000/lab/registry-demo:1.0

docker pull localhost:5000/lab/registry-demo:1.0
docker run --rm localhost:5000/lab/registry-demo:1.0
~~~

The expected output is:

~~~text
image-from-local-registry
~~~

### Step 6: Inspect the Registry and Data

~~~bash
docker logs local-registry
docker volume inspect registry-data
~~~

You can stop and restart the registry and pull the image again to verify data persisted in the volume:

~~~bash
docker stop local-registry
docker start local-registry
docker pull localhost:5000/lab/registry-demo:1.0
~~~

### Step 7: Clean Up the Lab Environment

~~~bash
docker rm -f local-registry
docker volume rm registry-data
~~~

Only remove the volume after finishing verification and when pushed images in the lab registry are no longer needed. Deleting the volume permanently removes stored registry data.

## Common Misconceptions

### Public Registries Allow Anyone to Push

Public usually describes repository readability or visibility. Pushing still requires authentication and write permission.

### Private Registries Must Be Self-Hosted

A private registry can be operated by a cloud provider. What matters is the access policy, not where the server resides.

### A Local Registry Is the Machine's Image Store

The local image store is where the engine keeps images to run containers. A local registry is an API service that clients can push to and pull from.

### A Local Registry Is Always Single-Machine Only

A locally run registry can be exposed to a LAN or internal network. When accessed by multiple machines, proper hostname/IP, firewall, TLS, and authentication are required.

### Pushing an Image Only Renames It

`docker tag` changes or adds a local reference. `docker push` actually transfers manifests and blobs to the registry.

### Tags Identify Immutable Content

Tags can be updated. Digests identify specific content and are better suited for reproducible deployments.

### Images in a Private Registry Are Inherently Safe

A private registry reduces public exposure, but you still must protect credentials, push permissions, TLS, scanning, signing, auditing, and backups.

## Self-Check

1. What roles do registry, repository, manifest, blob, tag, and digest play?
2. Why do public registries still generally require authentication for pushes?
3. Can a private registry be operated by a cloud provider? Explain.
4. How does a local registry differ from a local image store?
5. Write the commands to tag, push, and pull an image using `localhost:5000`.
6. Why might `localhost:5000` not point to the machine running the terminal when the Docker daemon runs remotely?
7. In what two distinct ways do authentication and authorization protect a registry?
8. Why does a network-accessible registry require TLS and securely managed credentials?
9. How does a registry mirror differ from a private registry publishing internal artifacts?
10. Which components need storage, backup, and retention so a registry can recover?
11. For production deployments, why should you record the digest rather than saving only the tag?
12. Propose a registry type for an internal development team, an open-source project, and a personal workstation lab environment.

By distinguishing access policy from deployment location, and understanding the difference between a registry service and a local image store, learners can choose the right place to store images and design appropriate distribution pipelines from developer workstations to runtime environments.
