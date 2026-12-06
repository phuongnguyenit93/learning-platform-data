# Publishing and Pulling Images via the Nexus Container Registry

In a build and release pipeline, container images are artifacts that must be managed just like Maven or npm packages. Developers and CI/CD systems need a controlled registry to publish images, enforce push/pull permissions, retrieve exact versions, and deploy verified images. Sonatype Nexus Repository can provide a Docker hosted repository to store internal images and distribute them across deployment environments.

This hands-on lab walks through creating a Docker hosted repository, configuring endpoints and authentication, building a sample image, pushing it to Nexus, pulling it back with the Docker client, and verifying its contents. It also tests common pitfalls involving TLS, the Docker Bearer Token Realm, repository permissions, tags, and reverse proxies. All operations should be performed on a dedicated lab repository; never use a production repository to test tags, credentials, or overwrite policies.

After completing this lab, learners will be able to:

- Create a Docker hosted repository and expose an endpoint reachable by Docker clients.
- Configure the Docker Bearer Token Realm and push/pull permissions following least privilege.
- Build, tag, log in, push, and pull images through Nexus.
- Verify an image by digest, image ID, and an actual container run.
- Diagnose authentication, TLS, port, tag, and reverse proxy issues.
- Record evidence to integrate the push/pull workflow into CI/CD.

## 1. Objectives and Lab Architecture

In this lab, Nexus stores images in a Docker hosted repository. Docker clients connect to a dedicated repository endpoint using a hostname and port. The endpoint can be a Docker HTTPS connector configured in Nexus or an HTTPS hostname exposed by a reverse proxy. Examples throughout this guide use `registry.lab.example.net:18444`; replace this with your actual environment's hostname and port.

```mermaid
flowchart LR
  DEV[Developer / CI runner]
  BUILD[Docker build]
  REG[HTTPS registry endpoint]
  NEXUS[Nexus Docker hosted repository]
  STORE[(Nexus blob store)]
  RUN[Deployment host]
  DEV --> BUILD
  BUILD -->|tag + push| REG
  REG --> NEXUS
  NEXUS --> STORE
  RUN -->|pull image| REG
  REG --> NEXUS
```

Main workflow:

1. The administrator creates a Docker hosted repository and endpoint.
2. The user logs in to the endpoint with an authorized account.
3. Docker build creates an image and tags it with Nexus's hostname/port.
4. Docker push uploads the manifest and layers to Nexus.
5. The deployment host pulls the tag or digest from Nexus.
6. A container runs from the pulled image and is verified via HTTP response.

In this lab, use explicit version tags such as `1.0.0` and `1.0.1`. The `latest` tag can shift over time, so it should not be used as the sole identifier for production releases.

## 2. Environment Setup

### 2.1. Prerequisites

- A running Nexus Repository 3 instance and an account with repository/security administration permissions.
- Docker Engine or Docker Desktop installed on the build machine; Docker CLI must be able to reach the daemon.
- A hostname resolvable by Docker clients, such as `registry.lab.example.net`.
- A Docker connector port or reverse proxy endpoint open from both the build machine and deployment host.
- A valid TLS certificate for the registry hostname; the Docker daemon must trust the issuing CA.
- Permissions to create repositories, realms, users/roles, and read Nexus logs if investigation is needed.

Check tools:

```bash
docker version
docker info
```

`docker version` should display both Client and Server. If only Client appears or the command cannot reach the daemon, start Docker Engine/Desktop before proceeding.

### 2.2. Choose the registry endpoint

There are two common deployment options:

| Option | Description | When appropriate |
|---|---|---|
| Nexus Docker connector | Assigns a dedicated HTTP or HTTPS port to the Docker hosted repository; clients use `hostname:port` | Labs or environments where dedicated ports can be opened per repository |
| HTTPS reverse proxy | Reverse proxy exposes a standard HTTPS hostname/port and forwards Docker requests to the backend connector | Production requiring standard hostnames, centralized TLS, firewalls, and unified routing |

This lab assumes the client endpoint uses HTTPS. You may use an HTTPS connector if a certificate is configured on Nexus according to your version's guide, or an HTTPS reverse proxy forwarding to an internal Docker connector. Do not configure the Docker daemon as an insecure registry on production machines to bypass certificate errors. If a lab is forced to test HTTP in an isolated network, keep it temporary and never carry insecure settings into production.

Example variables used in commands:

```bash
export NEXUS_REGISTRY="registry.lab.example.net:18444"
export IMAGE_PATH="lab/hello-nexus"
export IMAGE_TAG="1.0.0"
```

In PowerShell, you can declare the equivalent:

```powershell
$NEXUS_REGISTRY = "registry.lab.example.net:18444"
$IMAGE_PATH = "lab/hello-nexus"
$IMAGE_TAG = "1.0.0"
```

The Bash examples below use environment variables to avoid repeating the hostname. When running in PowerShell, substitute variables using `$NEXUS_REGISTRY` or enter explicit values.

### 2.3. Verify DNS and TLS before configuring the repository

Confirm the hostname resolves to the reverse proxy or Nexus server properly. Verify that the endpoint port is reachable from both build and deployment hosts. On Linux Docker Engine, an internal CA can be installed for a specific registry at:

```text
/etc/docker/certs.d/registry.lab.example.net:18444/ca.crt
```

The directory name must match the exact hostname and port used by the Docker client. After updating the trust store, restart the Docker daemon if required by the platform. On Docker Desktop, install the CA via your OS/Docker Desktop certificate trust mechanism and restart Docker Desktop if needed.

Check the certificate and SNI from the build machine:

```bash
openssl s_client \
  -connect registry.lab.example.net:18444 \
  -servername registry.lab.example.net \
  -showcerts </dev/null
```

The certificate must include a SAN matching `registry.lab.example.net`, be unexpired, and present a chain trusted by the Docker daemon. If the endpoint sits behind a reverse proxy, verify the proxy passes proper `Host` and forwarded headers and does not rewrite Docker API paths incorrectly.

## 3. Create a Docker Hosted Repository in Nexus

Sign in to the Nexus UI with an admin account and perform:

1. Open **Administration → Repositories**.
2. Click **Create repository**.
3. Choose **docker (hosted)**.
4. Name the repository, e.g., `docker-hosted`.
5. Choose a blob store appropriate for the lab environment.
6. Configure the Docker connector. For the dedicated port model, enter an unused port, e.g., HTTPS connector `18444` if Nexus has TLS configured accordingly. If using a reverse proxy, configure the backend connector per your topology and restrict access to that port to the proxy only.
7. Choose a deployment policy. For release images, prefer **Disable redeploy** so published tags cannot be overwritten unintentionally. If the lab needs to test pushing the same tag again, create a separate test repository and document that policy explicitly.
8. Save the repository and check its operational status.

`docker-hosted` is the configuration name inside Nexus. When using a dedicated connector port, Docker clients use the connector hostname/port as the registry authority; the repository name does not need to be repeated in the image path. For example, the image path will be `registry.lab.example.net:18444/lab/hello-nexus:1.0.0`, not `registry.lab.example.net:18444/repository/docker-hosted/...`.

If deploying Docker behind a reverse proxy rather than a direct connector port, the image path depends on the configured routing strategy (port mapping, subdomain/host mapping, or path-based routing). Use the exact endpoint published by your administrator and consult the Docker reverse proxy documentation for your exact Nexus version. Do not mix REST API or web UI paths with the Docker registry endpoint.

### 3.1. Verify the repository and connector

After saving, confirm:

- The repository format is Docker and type is hosted.
- The connector port does not conflict with the Nexus application port or other services.
- The endpoint is reachable from the build machine over TLS.
- A blob store is selected and has sufficient free capacity.
- The deployment policy matches release tag requirements.
- Any reverse proxy/firewall forwards the right ports, methods, headers, and large request bodies if applicable.

If the repository fails to start or the connector cannot bind the port, inspect Nexus logs and check for port conflicts before changing firewall rules. Do not expose Nexus admin ports to the Internet just so Docker clients can push images.

## 4. Enable the Docker Bearer Token Realm and Grant Permissions

Docker clients use a Bearer Token registry authentication flow. In Nexus, you must enable the **Docker Bearer Token Realm** so Docker clients can execute `docker login` and obtain valid tokens.

1. Open **Administration → Security → Realms**.
2. Locate **Docker Bearer Token Realm** in the Available list.
3. Move the realm to the Active list and save the configuration.
4. If the system already uses other realms, keep the necessary realms intact and check ordering per your Nexus version's authentication documentation.

### 4.1. Create user/role for the lab

Create a dedicated user, e.g., `lab-docker-publisher`, or use a CI-managed service account. Never use the admin account in Docker login or pipelines.

Create a role granting permissions only on the `docker-hosted` repository. Common privileges follow the pattern:

| Privilege | Purpose |
|---|---|
| `nx-repository-view-docker-docker-hosted-browse` | Browse repository and metadata |
| `nx-repository-view-docker-docker-hosted-read` | Pull images/manifests/layers |
| `nx-repository-view-docker-docker-hosted-add` | Push new content |
| `nx-repository-view-docker-docker-hosted-edit` | Update metadata/content as supported by the repository |

Assign browse/read permissions for pull-only consumers. Add add/edit for publishers that need to push. Privilege names must match the actual repository name and type; verify the privileges generated by Nexus for the repository in the UI. Do not grant delete or system-wide admin privileges to pipelines unnecessarily.

If `docker push` fails with 403 while `docker login` succeeds, check add/edit privileges on the exact repository. A successful `docker login` only proves registry authentication worked; it does not prove the user has push permissions on the repository.

## 5. Build a Sample Image

Create a lab directory, e.g., `nexus-docker-lab`, with the following two files.

**Dockerfile**

```dockerfile
FROM nginx:alpine
COPY index.html /usr/share/nginx/html/index.html
```

**index.html**

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Nexus Docker Lab</title></head>
<body>
  <h1>Image da duoc publish qua Nexus</h1>
  <p>Artifact: lab/hello-nexus</p>
  <p>Version: 1.0.0</p>
</body>
</html>
```

The base image `nginx:alpine` must already be present locally or pulled from a trusted source before building. If your organization requires all dependencies to flow through Nexus, configure a Docker proxy/group repository for base images and pull from the approved group endpoint. This lab focuses on pushing/pulling internal images via a Docker hosted repository.

Build the image:

```bash
docker build -t nexus-lab-web:1.0.0 .
docker image inspect nexus-lab-web:1.0.0
```

Record the `Id` field from `docker image inspect`; this is the image config ID, useful for comparing the local image before and after pulling. It differs from the manifest digest returned by the registry.

## 6. Log In and Tag the Image for Nexus

### 6.1. Log in

Log in using the configured registry endpoint:

```bash
docker login registry.lab.example.net:18444
```

Docker CLI will prompt for a username and password/token. Enter the credentials for `lab-docker-publisher` or the service account. Avoid passing passwords directly on the command line, as they can be saved in shell history or exposed via process listings. In CI/CD, use the build platform's secret store or credential binding.

Expected output is `Login Succeeded`. Docker stores credentials according to the environment's credential store/helper. Do not commit `config.json` containing credentials to a source repository.

### 6.2. Tag the image

Tag the image with the registry hostname/port:

```bash
docker tag nexus-lab-web:1.0.0 \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Verify the tag:

```bash
docker images registry.lab.example.net:18444/lab/hello-nexus
```

A Docker image reference has the structure:

```text
<registry-host>:<port>/<image-path>:<tag>
```

For the example above:

- Registry host: `registry.lab.example.net`
- Port: `18444`
- Image path: `lab/hello-nexus`
- Tag: `1.0.0`

Do not include `https://` in the image reference or `docker login` authority. Docker uses HTTPS by default when the registry is not configured as insecure.

## 7. Push the Image to Nexus

Run:

```bash
docker push registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

The Docker client uploads layers not yet present on the registry and then publishes the manifest/tag. Upon success, the output typically displays the manifest digest, e.g., `sha256:...`. Record this digest in your lab notes.

Verify in Nexus:

1. Open **Browse** and select the `docker-hosted` repository.
2. Find the `lab/hello-nexus` component/image and tag `1.0.0`.
3. Verify assets/manifests appear along with upload timestamps and sizes if shown by the UI.
4. Compare the digest from `docker push` output with the information displayed by the registry if available.

If the image does not appear in the repository, verify that the Docker client pushed to the right hostname/port, the connector maps to the exact repository, and the push was not misrouted by a reverse proxy to the Nexus web port.

## 8. Pull the Image from Nexus and Verify

### 8.1. Pull back from the registry

To prove the registry actually stores and serves the image, pull using the full image reference:

```bash
docker pull registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

For stronger evidence, use a clean Docker daemon on a deployment host or another runner that has never held this image. If using the same lab machine, remove the local Nexus tag before pulling:

```bash
docker image rm registry.lab.example.net:18444/lab/hello-nexus:1.0.0
docker pull registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Do not run `docker system prune -a` on shared machines to clean up a test; that command can delete images/caches used by other workloads. Using a dedicated runner/daemon is a better verification approach.

### 8.2. Compare image ID and digest

After pulling, inspect the image ID:

```bash
docker image inspect \
  --format '{{.Id}}' \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

The image ID must match the ID recorded from the original local build if the image content has not changed. The manifest digest published by the registry is a distinct identifier from the image config ID; record the digest separately from push output or supported Docker manifest inspection commands.

Inspect image metadata:

```bash
docker image inspect \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Confirm the repository tag, architecture/OS, and image config match the published build.

### 8.3. Run a container smoke test

Run a container from the pulled image:

```bash
docker run -d --rm \
  --name nexus-lab-check \
  -p 8088:80 \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Verify HTTP content:

```bash
curl -fsS http://localhost:8088/
```

The response must contain the `Nexus Docker Lab` page content. Once verified, stop the container:

```bash
docker stop nexus-lab-check
```

If port 8088 is unreachable, check container status, logs, port mapping, and local firewall. If the container runs but serves the default NGINX welcome page, check that `index.html` was copied to the proper path inside the image and the build context contained that file.

## 9. Test New Versions and Tag Policies

Edit `index.html` to display version `1.0.1`, build a new image, tag, and push:

```bash
docker build -t nexus-lab-web:1.0.1 .
docker tag nexus-lab-web:1.0.1 \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.1
docker push registry.lab.example.net:18444/lab/hello-nexus:1.0.1
docker pull registry.lab.example.net:18444/lab/hello-nexus:1.0.1
```

Confirm tag `1.0.0` is still pullable and tag `1.0.1` contains the updated content. If the repository uses Disable redeploy, pushing an already-existing tag again must be rejected by policy; this is the desired behavior for immutable releases. When fixes are needed, build a new version/tag rather than overwriting an existing tag.

In release workflows, record all of the following together:

- Tagged image reference, e.g., `registry.lab.example.net:18444/lab/hello-nexus:1.0.1`.
- Manifest digest returned by the registry.
- Commit SHA or build number that produced the image.
- Push timestamp, pipeline/job, and executing account/service account.
- Pull and smoke test results in the deployment environment.

For production deployments, consider pinning images by digest (`image@sha256:...`) to ensure identical content is deployed even if tags can move. Tags provide human-readable versioning; digests identify the exact manifest.

## 10. CI/CD Integration

Pipelines must perform the same steps as the lab, with credentials supplied from a secret store and service account permissions restricted to the necessary repositories.

Illustrative Bash example:

```bash
set -euo pipefail

REGISTRY="registry.lab.example.net:18444"
IMAGE="${REGISTRY}/team-a/payment-api"
TAG="${GIT_COMMIT_SHA}"

printf '%s' "$NEXUS_DOCKER_PASSWORD" | \
  docker login "$REGISTRY" \
    --username "$NEXUS_DOCKER_USERNAME" \
    --password-stdin

docker build -t "${IMAGE}:${TAG}" .
docker push "${IMAGE}:${TAG}"

docker logout "$REGISTRY"
```

The example assumes the runner receives `NEXUS_DOCKER_USERNAME`, `NEXUS_DOCKER_PASSWORD`, and `GIT_COMMIT_SHA` from CI secrets/context. Never write real values into pipeline YAML or output. Image paths should align consistently with teams/projects and corresponding repository roles.

Release pipelines can add verification steps:

1. Verify push exit code succeeded.
2. Capture the digest from output or an organization-approved registry tool.
3. Pull the image on a clean runner/test deployment.
4. Run smoke tests or image scans per policy.
5. Publish release metadata including tag, digest, commit, and build URL.
6. Log out and ensure credentials do not remain in shared workspaces.

Do not use admin accounts or long-lived personal tokens in CI. Provision dedicated service accounts, rotate credentials, and revoke access when pipelines or owners no longer need them.

## 11. Common Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `x509: certificate signed by unknown authority` | Docker daemon does not trust the registry CA or proxy omits full chain | Install CA in Docker host/daemon trust store; check SAN and chain; restart daemon if required |
| `no basic auth credentials` or `unauthorized: authentication required` | Not logged in, invalid credentials, Docker Bearer Token Realm inactive, or expired token | Check realm, endpoint authority, credentials, and system clock; log in again |
| `denied: requested access to the resource is denied` or HTTP 403 | User lacks browse/read/add/edit or role bound to wrong repository | Check privileges on the exact Docker hosted repository; separate pull and push rights |
| `connection refused` / timeout | Wrong port, connector failed to bind, firewall, or DNS error | Check repository connector, listening ports, DNS, and network path from client |
| HTTP 404 on push/pull | Wrong registry port/path or proxy routing to wrong backend | Verify image reference, connector, and reverse proxy strategy; do not include `/repository/<name>` in port connector mode |
| HTTP 400 on manifest push | Proxy rewriting body/path/headers, Docker API version, or improper repository routing | Inspect request through reverse proxy, Nexus logs, and Docker connector config |
| HTTP 413 or upload timeout | Reverse proxy body-size limit or timeout set too low | Increase body-size limits and timeouts; check buffering and network throughput |
| Pushing same tag rejected | Deployment policy set to Disable redeploy | Use a new tag/version; enable redeploy only on test repositories with clear justification |
| Push succeeds but image missing in Browse | Pushed to a different connector/repository, wrong permissions, or UI filter active | Check endpoint/port, repository name, and component path |
| Pull succeeds on build host but fails on deploy host | Build host had local cache; deploy host lacks CA, credentials, or network route | Pull from a clean daemon; install CA trust and grant read permissions to deployment identity |
| Docker login redirects to wrong hostname/port | Incorrect `Host`/`X-Forwarded-Host` or misconfigured reverse proxy | Standardize external host/port, forwarded headers, and Docker routing per Nexus version |

When diagnosing, record the command, endpoint authority, timestamp, status code, and request ID. Do not share passwords, tokens, or `Authorization` headers in tickets/logs. Correlate reverse proxy and Nexus logs by timestamp to determine whether the error occurs at the client, proxy, connector, or repository layer.

## 12. Lab Cleanup

After completing and saving evidence:

1. Stop the `nexus-lab-check` container if still running.
2. Log out of the registry with `docker logout registry.lab.example.net:18444`.
3. Remove local lab images if no longer needed; do not delete base images used by other workloads.
4. Delete lab repositories/users/roles only after confirming no other pipelines or learners depend on them.
5. If keeping lab repositories for continued study, document tags, credential owners, redeploy policies, and cleanup deadlines.

Do not delete blobs or files inside Nexus's data directory via filesystem operations. To remove lab images from Nexus, use the supported UI/API and follow separate cleanup/compaction procedures.

## 13. Lab Completion Criteria

| Item | Passing evidence |
|---|---|
| Docker hosted repository | `docker-hosted` repository is operational with verified connector/endpoint |
| TLS | Docker daemon connects over HTTPS without disabling certificate verification |
| Authentication | `docker login` succeeds using a non-admin user/service account |
| Authorization | Publisher can push; pull-only user cannot push if policy enforces separation |
| Build and tag | Image built and tagged with proper hostname/port/path/tag reference |
| Push | `docker push` completes; Nexus Browse shows image/tag; digest recorded |
| Pull | Pulled from a clean daemon or after controlled removal of local tag |
| Integrity | Image ID matches; manifest digest recorded separately and not confused with image config ID |
| Runtime | Container runs and HTTP smoke test returns expected content |
| Versioning | New tag pushed; old tag remains pullable; redeploy behavior matches policy |
| CI/CD | Pipeline uses secret store, least-privilege service account, and stores digest/build metadata |

## 14. Extension Exercises

1. Create a user with only browse/read permissions and prove that the user can pull but push is denied.
2. Create a Docker proxy/group repository to cache approved base images; configure the client to pull the base image via the group endpoint and build an internal image.
3. Set deployment policy to Disable redeploy and attempt to push an existing tag again; capture the response and confirm the old tag is not replaced.
4. Switch the endpoint from connector port to HTTPS reverse proxy; re-verify certificates, `Host`, forwarded headers, and Docker login.
5. Use a digest instead of a tag in a deployment manifest; verify the deployment pulls the exact immutable image.
6. Integrate an image scan and policy gate before promoting images to a release repository.

## References

- [Sonatype - Docker Registry](https://help.sonatype.com/en/docker-registry.html): creating Docker repositories, connectors, and routing modes.
- [Sonatype - Docker Repository Configuration](https://help.sonatype.com/en/docker-repository-configuration.html): configuring Docker hosted/proxy repositories.
- [Sonatype - Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): port mapping, host/subdomain mapping, and path-based routing.
- [Sonatype - Authentication](https://help.sonatype.com/en/authentication.html): authentication realms and client auth mechanisms.
- [Sonatype - Privileges](https://help.sonatype.com/en/privileges.html): repository permissions by format and action.
- [Sonatype - Repository Types](https://help.sonatype.com/en/repository-types.html): differences among hosted, proxy, and group repositories.
- [Docker - docker login](https://docs.docker.com/reference/cli/docker/login/): logging in to a registry and managing credentials.
- [Docker - docker push](https://docs.docker.com/reference/cli/docker/image/push/): publishing images to a registry.
- [Docker - docker pull](https://docs.docker.com/reference/cli/docker/image/pull/): downloading images from a registry.
- [Docker - Verify repository client certificates](https://docs.docker.com/engine/security/certificates/): configuring CA/certificate trust for registries.
