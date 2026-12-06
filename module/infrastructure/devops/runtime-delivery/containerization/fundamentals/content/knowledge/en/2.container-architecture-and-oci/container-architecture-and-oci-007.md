# OCI Distribution Specification and Registry Communication

A container image is only useful when it can be stored, discovered, and moved from where it was built to where it is deployed. In practice, development teams typically build images on personal workstations or in CI, push them to a registry, and let servers or orchestration platforms pull those images when needed. This process requires a uniform protocol for clients and registries to exchange manifests, layers, tags, digests, authentication details, and transfer state.

The OCI Distribution Specification defines the HTTP interface for distributing OCI content between clients and registries. It is part of the OCI standards ecosystem introduced in the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module: images and layers describe how content is packaged; runtimes use images to launch containers; and distribution enables storing and delivering images to execution environments. Learners need to understand how clients talk to registries so they can pull, push, verify content, handle authentication, and diagnose release errors.

## 1. Where Does OCI Distribution Fit in the OCI Ecosystem?

The Open Container Initiative (OCI) builds open specifications so container tools can interoperate. Three commonly mentioned specifications carry distinct responsibilities:

| Specification | Scope | Question Addressed |
|---|---|---|
| OCI Image Specification | Image structure, manifest, config, layers, and layout | What components compose an image and how are they described? |
| OCI Runtime Specification | Container execution configuration and environment | How must a runtime construct the process environment? |
| OCI Distribution Specification | Content distribution interface via registries | How do clients download and upload manifests and blobs? |

A registry is a service that stores and distributes content via this interface. Registries can be self-hosted by an organization or provided by a cloud vendor. A registry typically contains multiple repositories; each repository holds manifests and blobs associated with an image or artifact.

The OCI Distribution Specification focuses on HTTP communication between clients and registries. It does not prescribe how vendors implement backend storage, management UIs, retention policies, vulnerability scanning, or CI/CD workflows. Those features may be added by specific registry products.

## 2. Core Data Concepts to Understand

To understand requests sent to a registry, first distinguish repository, tag, digest, manifest, and blob.

- **Registry:** the service endpoint a client connects to, e.g. **registry.example.com**.
- **Repository:** a namespace containing content related to an image, e.g. **team/orders-api**.
- **Tag:** a human-readable name pointing to a manifest, e.g. **1.4.2**, **stable**, or **latest**. Tags can be updated to point to another manifest.
- **Digest:** a content identifier computed from bytes, usually using SHA-256, e.g. **sha256:...**. Digests identify exact content and are suitable for integrity verification.
- **Manifest:** a JSON document describing an image or artifact, referencing config and layers via descriptors.
- **Blob:** binary content stored by digest, typically a config or layer.
- **Descriptor:** an entry describing referenced content, typically containing media type, digest, and byte size; it may also carry platform details or annotations.

A single-platform image manifest normally references a config and layers. For multi-platform images, an image index references multiple child manifests, each potentially targeting a platform like Linux/amd64 or Linux/arm64. The client selects the manifest matching the target platform and pulls the blobs referenced by that manifest.

Tags and digests serve different purposes. Tags are convenient for humans and release workflows, but are mutable. Digests are suited for identifying immutable content. Therefore, when you need to guarantee staging and production run the exact same image, record and deploy by digest rather than relying solely on tags.

## 3. Endpoint Structure and Addressing

The registry API typically uses the **/v2/** prefix. A repository is placed in the path, and resources are addressed by content type:

~~~text
https://registry.example.com/v2/<repository>/manifests/<reference>
https://registry.example.com/v2/<repository>/blobs/<digest>
~~~

Where **<reference>** can be a tag or a digest. For example, the manifest for tag **1.4.2** in repository **team/orders-api** is accessed at:

~~~text
https://registry.example.com/v2/team/orders-api/manifests/1.4.2
~~~

Commonly encountered key endpoints:

| HTTP Method and Path | Purpose | Common Result |
|---|---|---|
| **GET /v2/** | Check registry endpoint and API version | **200 OK** or auth challenge such as **401 Unauthorized** |
| **GET** or **HEAD /v2/<name>/manifests/<reference>** | Retrieve or check a manifest | **200 OK** |
| **GET** or **HEAD /v2/<name>/blobs/<digest>** | Download or check a blob | **200 OK** |
| **POST /v2/<name>/blobs/uploads/** | Initiate a blob upload session | **202 Accepted** with upload session details |
| **PATCH /v2/<name>/blobs/uploads/<reference>** | Send a chunk of blob data | Typically **202 Accepted** |
| **PUT /v2/<name>/blobs/uploads/<reference>?digest=<digest>** | Finalize upload and verify digest | Typically **201 Created** |
| **POST /v2/<name>/blobs/uploads/?mount=<digest>&from=<source>** | Request mounting an existing blob from another repository | **201 Created** if mount succeeds; otherwise may start an upload session |
| **PUT /v2/<name>/manifests/<reference>** | Push a manifest and associate it with a tag or reference | Typically **201 Created** |
| **GET /v2/<name>/tags/list** | List tags in a repository if supported by the registry | **200 OK** |
| **GET /v2/<name>/referrers/<digest>** | Find artifacts referencing a subject digest per OCI 1.1 | List of descriptors inside an OCI index if supported |

Listing, deletion, and certain extensions may be restricted by registry configuration or permissions. Clients should not assume every registry enables every optional endpoint. The **/v2/** endpoint is a useful initial check, though a **401** response still indicates the registry is alive and requiring authentication.

## 4. How Does a Client Pull an Image from a Registry?

Pulling is the process of downloading a manifest and the blobs it references to the client machine. A common workflow includes these steps:

1. The client sends a request to **/v2/** to probe the registry. If authentication is required, the client handles the challenge and obtains an appropriate token.
2. The client sends **GET** or **HEAD** to the manifest endpoint by tag or digest. A **GET** request usually includes an **Accept** header listing manifest media types understood by the client.
3. The registry returns the manifest. The **Content-Type** header indicates the document type; **Docker-Content-Digest** may supply the manifest digest. The client reads descriptors to learn the digests, sizes, and media types of config/layers.
4. If the manifest is an image index, the client picks a child manifest compatible with the target OS and architecture.
5. The client downloads the config and each layer via the blob endpoint. **HEAD** may be used first to check whether a blob is already in the local cache.
6. The client verifies the size and digest of received content before using the image.

Example manifest fetch request:

~~~http
GET /v2/team/orders-api/manifests/1.4.2 HTTP/1.1
Host: registry.example.com
Accept: application/vnd.oci.image.index.v1+json,
        application/vnd.oci.image.manifest.v1+json
Authorization: Bearer <access-token>
~~~

If the registry returns an image index, the client reads the descriptor list to select the right platform manifest. If it returns an image manifest directly, the client downloads the referenced blobs. Sending the **Accept** header is crucial because the same tag can be served in different manifest formats.

Illustrative CLI commands:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/orders-api:1.4.2
~~~

`docker pull` executes multiple HTTP requests under the hood, handles authentication, downloads layers, and verifies content. Operators usually do not craft each request manually, yet understanding this flow helps read logs and diagnose errors.

## 5. How Does a Client Push an Image to a Registry?

Pushing transfers manifests and blobs from the client to the registry. The standard order is to upload blobs first and push the manifest referencing them afterward. That allows the registry to confirm that contents used by the manifest already exist.

Typical push workflow:

1. The client builds the image and computes digests for config, layers, and manifest.
2. For each blob, the client may send **HEAD** to check if the blob already exists in the repository.
3. If the blob is absent, the client initiates an upload session via **POST /v2/<name>/blobs/uploads/**. The registry returns **202 Accepted** and a **Location** header pointing to the upload continuation URL.
4. The client sends data to the URL in **Location**. For chunked uploads, the client uses **PATCH** for each chunk and tracks received byte offsets per registry responses.
5. The client finalizes the upload with a **PUT** to the upload session URL, including the **digest** query parameter specifying the final digest. The registry validates content and returns a success response.
6. Once required blobs exist, the client pushes the manifest via **PUT /v2/<name>/manifests/<reference>**, with the matching **Content-Type** and JSON manifest body.
7. The registry verifies references, stores the manifest, and binds the reference (typically a tag) to the uploaded manifest.

Chunked uploads help when layers are large or connections are unstable. If a connection drops, the client can resume using the upload session URL and offset state provided by the registry instead of always retransmitting the entire blob. The **Location** URL can be a relative path or an absolute URL; clients must use the exact returned URL and preserve required query parameters.

Some registries support mounting blobs from another repository within the same registry. The client sends **POST** with **mount=<digest>** and **from=<source-repository>**. If the blob exists and policy permits, the registry can link the blob into the destination repository without retransferring bytes. If mounting is not possible, the registry can return status allowing the client to proceed with a normal upload.

Example CLI operations:

~~~bash
docker tag orders-api:1.4.2 registry.example.com/team/orders-api:1.4.2
docker push registry.example.com/team/orders-api:1.4.2
~~~

The local tag is prefixed with the target registry and repository name. `docker push` then checks blobs, uploads missing layers, and pushes the manifest. If the tag already exists on the registry, the registry's tag overwrite policy determines whether the tag gets updated.

## 6. Authentication and Authorization When Talking to a Registry

Many registries use a Bearer token mechanism. Clients often begin with an unauthenticated request. The registry responds with **401 Unauthorized** and a **WWW-Authenticate** header, which may specify:

- **realm:** address of the token-issuing service;
- **service:** name of the registry service;
- **scope:** repository scope and requested actions.

Example challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.com/token",
                  service="registry.example.com",
                  scope="repository:team/orders-api:pull,push"
~~~

The client uses the challenge details to request a token from **realm**, optionally supplying credentials as required by the provider. The token service validates identity and permissions, returning a token scoped accordingly. The client retries the registry request with an **Authorization: Bearer <token>** header.

Permission scopes are normally described by repository and action, such as **pull**, **push**, or **delete**. Having credentials does not mean all actions are allowed: an account might only have pull access on a repository and not push. Tokens can also expire, so clients need to know how to fetch a fresh token upon receiving an appropriate challenge.

`docker login` helps the CLI store credentials or configure a credential helper. In CI environments, use accounts or tokens with least privilege, appropriate lifetimes, and secure secret storage. Never log tokens, passwords, or **Authorization** headers to public logs. Communication with registries and token services should use HTTPS to protect credentials and data in transit.

## 7. Media Types, Digests, and Content Integrity

OCI Distribution transfers documents and blobs with explicit media types. Common media types include:

| Media Type | Content |
|---|---|
| **application/vnd.oci.image.index.v1+json** | Image index, commonly used for multi-platform images |
| **application/vnd.oci.image.manifest.v1+json** | Image manifest |
| **application/vnd.oci.image.config.v1+json** | Image configuration |
| **application/vnd.oci.image.layer.v1.tar** | Uncompressed tar layer |
| **application/vnd.oci.image.layer.v1.tar+gzip** | Gzip-compressed tar layer |
| **application/vnd.oci.artifact.manifest.v1+json** | Manifest for an OCI artifact |

When fetching manifests, the client declares accepted formats via **Accept**. When pushing manifests, the client sends a **Content-Type** matching the payload. Clients should also inspect the response **Content-Type** rather than guessing format from the tag.

Digests are the basis for integrity verification. Descriptors inside the manifest provide the expected digest and size of each blob. After downloading, the client computes the digest from the received bytes and compares it to the descriptor. If they differ, the content does not match the manifest and must not be accepted as a valid blob. When verifying a manifest's own digest, compute it over the exact bytes received; parsing and re-serializing JSON can produce different bytes.

Tags such as **stable** or **latest** can be updated to point to a new manifest. For reproducible deployments, record the digest of the tested manifest and deploy using that digest. Tags remain useful for version discovery, whereas digests provide exact content identification.

## 8. Artifacts and Referrers in OCI Distribution

Registries can store image-related content beyond the configs and layers used to run containers. Examples include signatures, SBOMs, vulnerability scan results, or provenance metadata. These items are often represented as OCI artifacts and linked to a subject, typically an image or manifest digest.

OCI Distribution Specification version 1.1 adds the Referrers API so clients can query artifacts referencing a subject digest:

~~~text
GET /v2/<repository>/referrers/<subject-digest>
~~~

The response is an OCI image index containing descriptors of related artifacts. Clients can filter by artifact type using the appropriate parameter if supported by the registry. This mechanism enables release or security verification tools to locate signatures, SBOMs, and attestations bound to exact image content.

Referrers support and backward-compatibility behavior can vary across registries. Clients should check registry capabilities and follow fallback mechanisms used by their tooling or platform. Do not assume an image has a signature or SBOM merely because a registry can store images; query and verify the concrete artifacts.

## 9. Error Responses and Diagnosis

Registries return HTTP status codes, often accompanied by JSON payloads describing errors. Common errors include:

| HTTP Code or Error Code | Typical Meaning | Investigation Direction |
|---|---|---|
| **401 Unauthorized** | Missing token, expired token, or unhandled challenge | Inspect **WWW-Authenticate**, check token and scope |
| **403 Forbidden** or **DENIED** | Identity authenticated but lacks permission | Check pull/push/delete permissions on repository |
| **404 Not Found**, **NAME_UNKNOWN**, **MANIFEST_UNKNOWN** | Repository or manifest does not exist or is not visible | Check hostname, repository name, tag, and digest |
| **BLOB_UNKNOWN** | Blob referenced by manifest does not exist in repository | Check upload order and descriptors |
| **DIGEST_INVALID** or **SIZE_INVALID** | Received bytes do not match digest or size | Check uploaded data, proxies, and transport integrity |
| **BLOB_UPLOAD_UNKNOWN** or **BLOB_UPLOAD_INVALID** | Upload session expired/invalid or bad payload sent | Start a new session, check **Location** URL and offset |
| **MANIFEST_INVALID** or **MANIFEST_BLOB_UNKNOWN** | Malformed manifest or references missing blobs | Check JSON, media type, and already-pushed blobs |
| **429 Too Many Requests** | Rate-limited or quota exceeded | Honor **Retry-After**, reduce request rate, and use backoff |
| **5xx** | Registry, proxy, or storage backend server error | Perform bounded retries, inspect service status and logs |

When encountering errors, check in order: hostname and TLS; **/v2/** endpoint; authentication and scope; repository/reference naming; media types; upload state; and finally digest and size. For transient errors like **429** or **5xx**, clients should apply bounded retries with exponential backoff and jitter, honoring **Retry-After** when present. Never retry permission errors or invalid payloads endlessly, as retrying will not resolve the root cause.

Registries may return a **Location** header redirecting blob transfers to another storage system. Clients must follow redirects according to HTTP rules and handle credentials carefully. Never automatically forward registry credentials to a different host without verifying trust boundaries. Proxies or firewalls can also break large uploads if body size limits, timeouts, or headers are misconfigured.

## 10. Listing, Deleting, and Differences Between Registries

Some registries provide endpoints to list tags in a repository. This API is handy for discovering available versions, but tag lists should not be the sole source of truth for deciding which image is running. A tag can change between listing and pulling; digests remain a far more stable identifier.

Support for listing all repositories, deleting manifests, or deleting blobs often depends on product and configuration. When a registry permits manifest deletion, requests typically identify the manifest by digest. Deleting a tag and deleting content by digest are distinct operations; deleting a manifest might not immediately reclaim storage because blobs may still be referenced by other manifests or held by retention policies. Physical storage reclamation is normally handled by registry garbage collection and operational policies.

Therefore, automated tooling should check supported capabilities rather than assuming all registries offer identical features. When migrating between providers, verify optional endpoints, immutable tag policies, retention, quotas, size limits, authentication schemes, and OCI artifact support.

## 11. Example Build, Push, and Deployment Workflow

Suppose a development team builds an image for the **orders-api** service. A basic workflow can be executed via CLI:

~~~bash
# Log in to the registry with issued credentials
docker login registry.example.com

# Build image locally
docker build -t orders-api:1.4.2 .

# Tag with the registry repository name
docker tag orders-api:1.4.2 registry.example.com/team/orders-api:1.4.2

# Push image to registry
docker push registry.example.com/team/orders-api:1.4.2

# Pull image on deployment host
docker pull registry.example.com/team/orders-api:1.4.2
~~~

In a production pipeline, add testing, image scanning, SBOM or provenance generation per team policy, and record the manifest digest after pushing. Deployment steps should use the verified digest to ensure staging and production receive the exact same content. Push secrets should be dedicated to the pipeline and scoped strictly to required destination repositories.

Good operational practice also monitors registry storage usage, quotas, pull failure rates, layer download times, authentication status, and retry counts. In multi-node environments, pull-through caches or registry mirrors can reduce load on the central registry and shorten workload startup times, while ensuring digest verification policies remain enforced.

## 12. Checklist When Integrating Clients with a Registry

Before putting a pull/push workflow into CI/CD or a container runtime platform, verify:

- The client uses the right HTTPS endpoint and successfully probes **/v2/**.
- Registry hostnames, repository names, tags, and digests are constructed properly.
- The client sends **Accept** and **Content-Type** headers compatible with exchanged manifests.
- Bearer challenge flows are handled; tokens carry least-privilege scopes.
- The client follows the exact **Location** URL, upload state, and registry redirects.
- Uploads finalize with the right digest; manifests are pushed only after required blobs exist.
- The client verifies digests and sizes of downloaded content.
- Pipelines record digests for consistent deployments across environments.
- **401**, **403**, **404**, **429**, and **5xx** errors are handled by root cause with appropriate retry policies.
- Deletion permissions, retention, quotas, and artifact support are verified against the actual registry.

## Conclusion

The OCI Distribution Specification standardizes how clients exchange manifests and blobs with registries over HTTP. Pulling retrieves a manifest and then downloads referenced blobs; pushing uploads blobs first and sends the manifest afterward. Tags make finding versions convenient, while digests identify exact content. For reliable communication, clients must understand endpoints, media types, Bearer tokens, chunked uploads, redirects, integrity checks, and error responses. Properly integrating these mechanisms into pipelines allows teams to distribute images and artifacts consistently from build to deployment environments.
