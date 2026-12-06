# How Do Images, Containers, Dockerfiles, and Registries Relate to Each Other?

In Docker, **a Dockerfile describes how to create an image**, **an image is the software package for deployment**, **a container is an instance created/running from an image**, and **a registry is where images are stored and distributed**. These four concepts connect into an end-to-end workflow: writing the packaging definition, building, distributing, and then deploying the application.

This lesson belongs to the **Overview** section of Docker in DevOps Runtime Delivery and Containerization. Grasping this relationship provides the foundation for learning Docker Engine, BuildKit, Docker Compose, networking, volumes, build optimization, supply chain security, and operational troubleshooting.

## 1. Distinguishing the Four Components

| Component | Nature | Primary role | Example |
| --- | --- | --- | --- |
| **Dockerfile** | Text file containing build instructions | Defines how to build an image from a base image, source code, and installation steps | `FROM nginx:stable-alpine`, `COPY index.html ...` |
| **Image** | Collection of filesystem layers and configuration metadata, content-addressed | Packages the application and the environment needed to create a container | `demo-web:1.0`, `nginx:stable-alpine` |
| **Container** | Instance created from an image, with state, its own writable layer, and runtime config | Runs the application's process in an isolated environment | Container named `web-1` serving HTTP |
| **Registry** | Service for storing and distributing images | Enables pushing/pulling images between build and deployment environments | Docker Hub, GitHub Container Registry, private registry |

You can think of a **Dockerfile as a recipe**, an **image as the packaged product**, a **container as one instance of using the product**, and a **registry as the distribution warehouse**. That analogy is only a memory aid: in reality, a container is a set of processes managed and isolated by Docker Engine using OS mechanisms.

Two points to distinguish from the start:

- **A Dockerfile is not a container:** it is used at build time. An existing image can run on another machine without transferring the Dockerfile along with it.
- **An image is not a container:** one image can spawn multiple independent containers. Deleting a container does not automatically delete the image; modifying files inside a container does not modify the underlying image.

## 2. Flow from Source Code to a Running Application

```mermaid
flowchart LR
    A["Source code + Dockerfile<br/>+ build context"] -->|docker build| B["Builder / BuildKit"]
    R[("Registry")] -->|"pull base image<br/>when needed"| B
    B --> C["Image on build machine"]
    C -->|"docker tag + docker push"| R
    R -->|"docker pull"| D["Image on deployment machine"]
    C -->|"docker run"| E["Local container"]
    D -->|"docker run"| F["Deployed container"]
```

The workflow typically proceeds through these steps:

1. **The author writes a Dockerfile** and prepares the source code, dependencies, and configuration required in the *build context*.
2. **The builder** (typically using BuildKit in modern Docker) reads the Dockerfile, pulls the base image if needed, executes the build steps, and produces an **image**. The Docker CLI sends the request via Docker Engine or the appropriate builder.
3. **The image receives a name and tag**, such as `demo-web:1.0`. The image may reside in the build machine's local image store.
4. **The deployer pushes the image to a registry** so CI/CD systems or other hosts can retrieve it. The registry stores the manifests and blobs that make up the image.
5. **The deployment host pulls the image** from the registry, then creates and starts containers via `docker run`, Docker Compose, or an orchestrator.
6. **Docker Engine manages the container:** filesystem, processes, networking, resource limits, mounts, and lifecycle. When upgrading the application, you typically create a new container from a newer image version.

A registry can also serve as the **source of the base image** during the build step: the `FROM` instruction can tell Docker to pull a base image from a registry. If you run `docker run` with an image not present locally, Docker typically pulls it automatically according to the active pull policy.

> **Core rule:** build creates an **image**; push/pull transfers an **image**; run creates a **container** from an **image**. The registry distributes images; the registry itself does not execute applications.

## 3. How Does a Dockerfile Turn Inputs into an Image?

A Dockerfile is a sequence of instructions processed in order. Common instructions include:

| Instruction | Effect |
| --- | --- |
| `FROM` | Selects a base image or earlier stage; starting point of a build stage |
| `WORKDIR` | Sets the working directory for subsequent instructions and the container default |
| `COPY` | Copies files from the build context or another stage into the image |
| `RUN` | Executes commands during the **build** to produce the resulting filesystem/layer |
| `ENV` | Declares environment variables in the image and defaults for the container |
| `CMD` | Provides the default command/arguments when the **container runs**; can be overridden |
| `ENTRYPOINT` | Declares the main executable of the container |
| `EXPOSE` | Documents the port the application expects to listen on; **does not publish ports to the host** |

Not every instruction creates a new filesystem layer. A Docker image consists of immutable filesystem layers along with metadata such as environment variables, working directory, and default run command. Shared layers enable build caching, data reuse, and reduced transfer volume during push/pull. With multi-stage builds, only the content brought into the final stage ends up in the resulting image.

The **build context** is the set of files the builder is allowed to access from the path passed to the build command—for example, `.` in `docker build -t demo-web:1.0 .`. A `.dockerignore` file excludes unnecessary items such as `.git`, logs, or cache directories from the context; this usually speeds up builds and reduces accidental data leaks. Never bake passwords, tokens, or private keys into an image via `COPY`, `ARG`, or `ENV` as a way to pass secrets.

### Example: Packaging an HTML Page with Nginx

Suppose a project directory has two files:

```text
demo-web/
├── Dockerfile
└── index.html
```

Contents of `index.html`:

```html
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>Docker Demo</title></head>
  <body><h1>Hello from Docker!</h1></body>
</html>
```

Contents of `Dockerfile`:

```dockerfile
FROM nginx:stable-alpine
COPY index.html /usr/share/nginx/html/index.html
EXPOSE 80
```

Explanation:

- `FROM` uses a prebuilt Nginx base image, including the web server and its startup configuration.
- `COPY` adds the application's HTML page into the directory Nginx serves by default.
- `EXPOSE 80` documents the HTTP port inside the container; host port mapping happens in the `docker run -p` command.

Inside the `demo-web` directory, run:

```bash
docker build -t demo-web:1.0 .
docker image ls
```

The first command builds from the Dockerfile in the current context and assigns the name/tag `demo-web:1.0` to the image. The second lists images on the machine. If the base image is already present and the cache is valid, the builder can reuse cached results rather than re-downloading or rebuilding.

Next, create a container:

```bash
docker run -d --name demo-web -p 8080:80 demo-web:1.0
docker ps
docker logs demo-web
```

- `-d`: runs in detached mode.
- `--name demo-web`: sets an easy-to-reference container name.
- `-p 8080:80`: maps **host port 8080** to **container port 80**.
- `demo-web:1.0`: the image used as the template to create the container.

Open `http://localhost:8080` in a browser, or test with `curl http://localhost:8080` if curl is installed. The page returns **"Hello from Docker!"**, provided Docker Engine is running and port 8080 is not already occupied.

Stop and remove the container after practicing:

```bash
docker stop demo-web
docker rm demo-web
```

These two commands **do not delete the image** `demo-web:1.0`; you can reuse it to create another container. When you need to delete an image and no containers reference it, run `docker image rm demo-web:1.0`.

## 4. How Can One Image Spawn Multiple Containers?

When Docker creates a container, the image's filesystem layers serve as a **read-only** foundation; the container typically adds its own **writable** filesystem layer. Docker also configures processes, namespaces, cgroups, networking, mounts, and runtime options. The exact storage mechanism depends on the storage driver or snapshotter in use.

You can run two containers from the same image:

```bash
docker run -d --name web-a -p 8081:80 demo-web:1.0
docker run -d --name web-b -p 8082:80 demo-web:1.0
```

Both share the underlying base image data while having separate processes, state, network addresses, and writable layers. A host cannot map two containers to the **exact same host port** 8081 without additional routing or configuration changes; hence the example uses 8081 and 8082.

If you edit a file inside `web-a`, that change does not automatically appear in `web-b`, nor does it update the `demo-web:1.0` image. Changes stored only in a container's writable layer are lost when the container is removed. Persistent data, such as databases or user uploads, should be placed in a **Docker volume** or a bind mount with properly designed access permissions.

When you modify the Dockerfile or source code, you must **rebuild the image** to create a new artifact. A running container does not automatically switch to a new image simply because the `demo-web:1.0` tag was rebuilt; you generally must stop and recreate the container from the desired image. This is the foundation of repeatable, immutable-instance replacement strategies in DevOps.

Clean up the two test containers:

```bash
docker stop web-a web-b
docker rm web-a web-b
```

## 5. What Does a Registry Store, and How Is an Image Identified?

An image can be referenced by a name of the form:

```text
[registry-host[:port]/][namespace/]repository[:tag]
```

Examples:

- `nginx:stable-alpine`: Docker defaults to searching Docker Hub with the appropriate implicit namespace.
- `ghcr.io/YOUR_NAMESPACE/demo-web:1.0`: an image in GitHub Container Registry.
- `registry.example.com/team/demo-web:1.0`: a private registry (illustrative address).

A **repository** groups image versions sharing the same logical name. A **tag** is a human-friendly label such as `1.0`, `2026-11-30`, or `stable`, but a label **can be repointed to different content** when the publisher pushes again. Therefore, a tag does not guarantee that source code and dependencies remain immutable over time.

A **digest** (typically formatted `sha256:...`) is a content-based identifier of the referenced manifest or image index. Pulling by `repository@sha256:...` selects the exact published object, which aids deployment reproducibility and supply chain control. Note that multi-architecture images may use an image index pointing to separate child manifests, so the index digest and platform-specific manifest digest are not necessarily identical; a local image ID is also not automatically equal to the registry digest.

A `docker push` typically uploads only missing blobs/layers to the registry; `docker pull` similarly reuses layers already present on the machine. This leverages content addressing to avoid transferring the entire image on every release.

### Pushing the Example Image to a Registry

Suppose you have push permissions to `ghcr.io/YOUR_NAMESPACE/demo-web` (replace `YOUR_NAMESPACE` with an actual namespace):

```bash
docker tag demo-web:1.0 ghcr.io/YOUR_NAMESPACE/demo-web:1.0
docker login ghcr.io
docker push ghcr.io/YOUR_NAMESPACE/demo-web:1.0
```

- `docker tag` adds a **reference name** to an existing image without rebuilding or creating a full copy.
- `docker login` authenticates to the registry using a provider-supported method; the account must have push permissions.
- `docker push` publishes the image so others can pull it according to repository access permissions.

On any machine with Docker installed and pull permissions:

```bash
docker pull ghcr.io/YOUR_NAMESPACE/demo-web:1.0
docker run -d --name deployed-web -p 8080:80 ghcr.io/YOUR_NAMESPACE/demo-web:1.0
```

The receiving machine **does not need the Dockerfile or source code** to create a container from a published image. For private repositories, the receiving machine needs authentication and appropriate pull permissions. An image can run on multiple hosts provided CPU architecture, operating system, and runtime requirements are compatible. Always verify environment configurations, secrets, networking, and volumes, as an image does not supply all operational environment data on its own.

## 6. Tags, Images, Containers, and Registries During an Application Update

Suppose the demo page is modified. A release flow should use a tag tied to the specific build:

```bash
docker build -t demo-web:1.1 .
docker tag demo-web:1.1 ghcr.io/YOUR_NAMESPACE/demo-web:1.1
docker push ghcr.io/YOUR_NAMESPACE/demo-web:1.1
```

In the deployment environment, pull image `1.1` and **create a new container** from it. The running `1.0` container retains the old instance's filesystem and process until replaced. Updating an image in the registry, repointing a tag, or pulling a new version **does not automatically replace the process inside an existing container**.

In CI/CD, pipelines typically build → test/scan → tag/record digest → push → deploy and verify application health. Docker Compose can describe multiple services and supports `build:` (building an image) or `image:` (selecting an image), yet Compose follows the exact same principle: **containers are created from images**.

To improve traceability and security during releases:

- Prefer version/commit-based tags and record the **deployed digest**; consider deploying by digest when you need to lock the exact artifact.
- Update and scan base images/dependencies for vulnerabilities; older images can still harbor vulnerabilities even while containers run normally.
- Use multi-stage builds and `.dockerignore` to trim unnecessary content from images.
- Never package secrets into images; pass secrets via appropriate build/runtime mechanisms and restrict container and registry permissions.
- Distinguish the **image artifact** from **runtime configuration** (environment variables, ports, volumes, CPU/RAM limits, permissions, networks) so incidents can be investigated at the right layer.

## 7. Common Confusions and How to Verify

| Symptom / statement | Accurate explanation | Suggested check |
| --- | --- | --- |
| "Having a Dockerfile means the app is running." | A Dockerfile only describes the build; you must build an image and create/start a container. | `docker image ls`, `docker ps -a` |
| "Changing a tag creates a new image." | `docker tag` creates an additional reference to an existing image. | `docker image inspect` both tags and compare IDs |
| "Pushing an image starts the app on the registry." | A registry stores and distributes images; a runtime on a host runs containers. | `docker push`, then check `docker ps` on the deployment host |
| "Editing source code automatically updates the running container." | Source changes require rebuilding and recreating containers from the new version. | Inspect the image/tag referenced by the container with `docker inspect` |
| "Deleting a container deletes the image too." | Containers have a separate lifecycle; images generally remain intact. | `docker ps -a` and `docker image ls` |
| "Data written inside a container always persists." | A container's writable layer is tied to the container's lifecycle; volumes have an independent lifecycle. | `docker inspect` mounts section |
| "EXPOSE 80 opens port 80 on the host." | `EXPOSE` only declares metadata; `-p` publishes the port. | `docker port demo-web` or `docker ps` |
| "The stable tag is always identical across every pull." | A tag can be updated to point to a different manifest. | Check the digest when pulling/deploying |

Helpful diagnostic commands:

```bash
docker image ls
docker image inspect demo-web:1.0
docker history demo-web:1.0
docker ps -a
docker inspect demo-web
docker logs demo-web
```

Here, `docker image inspect` shows image metadata, `docker history` shows build step/layer history, and `docker inspect` on a container provides the referenced image, network config, mounts, and runtime details. `docker logs` shows output collected through the configured logging driver; it does not replace dedicated observability systems.

## 8. Comprehension Self-Check

1. A team builds `api:2.0`, pushes it to a registry, and deploys it across three servers. Do the deployment servers need to keep the Dockerfile? **No**, provided they have access to pull the compatible image and the required runtime configuration.
2. Do two containers initialized from `api:2.0` share all state? **No**. They may share underlying image layers, but each has its own processes and writable layer; only data explicitly shared via mounts, networks, or external services is shared.
3. If `api:latest` is pushed again, does a container already running from a previous pull immediately switch application code? **No**. It must be redeployed from the new image.
4. When you need to know the exact code running in production, should you record only `api:latest` or record the digest? **Record the digest** (and corresponding build/commit metadata) to trace the exact artifact.

**Mental model:** **Dockerfile + build context** → **built with Docker/BuildKit** → **image** → **push/pull via registry** → **run by Docker Engine** → **container**. Clearly distinguishing build artifacts, distribution storage, and runtime instances enables consistent pipeline design, image size optimization, and Docker deployment troubleshooting.
