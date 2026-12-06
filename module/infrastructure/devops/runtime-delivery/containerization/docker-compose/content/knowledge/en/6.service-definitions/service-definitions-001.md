# Service Definitions

## Choosing an Image or Build as the Source for Creating a Container

A service in Docker Compose describes how to create and run one or more containers with the same role: a web application, API, database, cache, or worker. To create a container, Docker Engine needs an **image**. In a Compose file, you typically choose either to **use an existing image** via the **image** field or to **build an image from source code** via the **build** field.

This choice directly affects startup speed, environment reproducibility, how the application is updated, supply-chain security, and deployment workflows. This is a foundational skill in the **DEVOPS_DOCKER_COMPOSE** module, where learners use Compose to operate multi-container stacks with services, networks, volumes, environment variables, healthchecks, secrets, and dependency handling for reproducible development or integration testing.

This lesson focuses on answering the question: **When should you declare `image`, when should you use `build`, and when should you combine both?** You will practice with a stack consisting of an **Nginx gateway using a prebuilt image** and a **Python API built from a Dockerfile**.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship **source code → Dockerfile → image → container → service**.
2. Read and write **image**, **build.context**, and **build.dockerfile** configurations for a service.
3. Choose the right strategy for official images, internally released images, and applications under active development.
4. Understand how Compose handles cases where both **image** and **build** appear together, along with the role of **pull_policy**.
5. Distinguish **pull**, **build**, **up**, and **up --build** commands, and know when you must rebuild after source code changes.
6. Diagnose common errors: nonexistent image/tag, registry requiring login, incorrect build context, missing Dockerfile, or a newly built image still running old code.

### 2. Understanding the Two Image Sources Accurately

~~~mermaid
flowchart TB
    A["services.<name>"] --> B{"Image source?"}
    B -->|"image"| C["Local image or registry"]
    B -->|"build"| D["Build context + Dockerfile"]
    D --> E["Docker build creates image"]
    C --> F["Docker Engine creates container"]
    E --> F
    F --> G["Compose manages service"]
~~~

Both **image** and **build** lead to the same final result—**an image used by Docker Engine to create containers**—but they differ in whether the image is prepared beforehand or built from the project.

| Criterion | **image** | **build** |
|---|---|---|
| Shortest declaration | **image: nginx:stable-alpine** | **build: ./api** |
| Source | An image already in the local image store or pullable from a registry | Build context and Dockerfile |
| When appropriate | PostgreSQL, Redis, Nginx, released application images | API/worker with its own source code, needing an image built from source |
| Dependencies on the host running it | Docker Engine and access permissions to the image when a pull is needed | Docker Engine, builder, Dockerfile, files in the context, and the base image |
| When application source changes | Containers do not automatically change if the image/tag stays the same | Must run a rebuild to bake the new source code into the image |
| In CI/CD | Easy to deploy an image already built/tested and pushed to a registry | Useful in the build/test stage before release |
| What needs control | Tag, digest, registry source, authentication, and image updates | Build context, Dockerfile, dependencies, cache, secrets, and target architecture |

**Three concepts not to confuse:**

- **Image**: the set of filesystem layers, metadata, and settings required to create a container.
- **Container**: a running instance created from an image at creation time; building a new image does not automatically modify a running container.
- **Service**: the Compose configuration that manages containers for a given role. A service can also contain ports, networks, environment variables, volumes, healthchecks, restart policies, and dependencies—not just the image choice.

A service needs a valid image source. Usually that is **image**, **build**, or both when you need to combine building with assigning a release name. Do not view **image** and **build** as two different types of containers.

### 3. Choosing **image** When You Already Have a Trusted Artifact

The shortest configuration to run a standalone Redis instance:

~~~yaml
services:
  cache:
    image: redis:7-alpine
~~~

The name **redis:7-alpine** consists of the repository **redis** and the tag **7-alpine**. If a matching image already exists locally and the pull policy allows using it, Compose can use the local copy. If it needs to be fetched from a registry, Docker downloads the image layers. When no registry is specified, standard image names like **redis** are typically looked up on Docker Hub according to the current Docker configuration.

Another example using an application image released by a CI team:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:1.4.2
    environment:
      APP_ENV: staging
~~~

The path **registry.example.com** is only an example, not a public registry with an available image to pull. In practice, you must have access permissions to that repository and the image must actually exist.

**When to prefer `image`:**

- Running common prepackaged components: databases, reverse proxies, caches, message brokers.
- Using an application image that has passed a build, security scan, and test pipeline for deployment to staging/production.
- Wanting multiple environments to use **the exact same released artifact**, avoiding each machine building from different source/dependency states.
- Wanting to reduce requirements for build tools and source code on the runtime host.

**Note on versions:** A tag is a reference name and can be repointed by the publisher to different content. **latest** does not mean it has been tested for compatibility with your application. For environments requiring high reproducibility, you can pin by a digest verified in CI (in the form **repository@sha256:...**). A digest contains the actual hash, not the literal **...** string in this example. Pinning by digest keeps the referenced image content fixed, though you still need an update process when security patches arrive.

### 4. Choosing **build** When You Own the Application Source Code

If the API is your team's source code, you can instruct Compose to build the image from a **Dockerfile**:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Here:

- **context: ./api** selects the directory containing the data sent to the Docker builder.
- **dockerfile: Dockerfile** selects the Dockerfile **relative to the build context**.
- If **dockerfile** is omitted, the builder typically looks for the default **Dockerfile** inside the build context.
- The shorthand **build: ./api** is equivalent to choosing the context **./api** and the default Dockerfile in this lab.

With the Compose file at the project root, **./api** points to the **api** subdirectory. When using multiple Compose files with **-f**, relative paths follow resolution rules based on the base configuration file (usually the first file specified), so you should verify with **docker compose config**.

Example structure:

~~~text
project/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

**api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .
EXPOSE 8000

CMD ["python", "-u", "app.py"]
~~~

**api/.dockerignore**:

~~~text
__pycache__/
*.pyc
.venv/
.git/
.env
secrets/
~~~

The **.dockerignore** file excludes unnecessary files from the build context and prevents accidentally sending sensitive data into the build process. An important point: **COPY app.py .** can only read **app.py located inside the chosen context**. If the Dockerfile is in **api/** with context **./api**, you cannot use **COPY ../private.txt ...** to grab arbitrary files outside the context.

When you run **docker compose build api**, Docker builds the image according to the Dockerfile. If a service only specifies **build** without declaring **image**, Compose typically names the image after the project and service name (for example, **project-api**) for that service's container. The exact name depends on the project name and actual Compose configuration.

### 5. Hands-on Lab: Two Services, Two Image Sources

Goal: run an **Nginx gateway** from a prebuilt image and a **Python API** built from source. When you access **http://127.0.0.1:8080/**, Nginx forwards the request to the API over the Compose network. The API responds with a string passed via an environment variable.

#### 5.1. Prepare the Directory

You need Docker Engine running, Docker Compose v2, network connectivity for the initial pull/build, a UTF-8 editor, and port **8080** free.

Create the structure:

~~~text
image-build-lab/
├── compose.yaml
├── api/
│   ├── .dockerignore
│   ├── Dockerfile
│   └── app.py
└── nginx/
    └── default.conf
~~~

All Compose commands in the following sections are run from the **image-build-lab** directory.

#### 5.2. Create the Locally Built Python API

Contents of **api/app.py**:

~~~python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = b"ok\n"
        elif self.path == "/":
            message = os.environ.get("APP_MESSAGE", "Hello from API")
            body = (message + "\n").encode("utf-8")
        else:
            self.send_error(404, "Not Found")
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Contents of **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .
EXPOSE 8000

CMD ["python", "-u", "app.py"]
~~~

Contents of **api/.dockerignore**:

~~~text
__pycache__/
*.pyc
.venv/
.git/
.env
secrets/
~~~

The API uses only the Python standard library and requires no extra packages. This keeps the lab focused on **how to choose an image source**. The **EXPOSE 8000** instruction documents the port inside the image; it does not automatically publish this port to the host.

#### 5.3. Create the Nginx Reverse Proxy Configuration

Contents of **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
    }
}
~~~

Nginx is configured to call **api:8000**. The name **api** is the service name resolved by Docker DNS inside the Compose network; there is no need to hardcode the API container's IP. The **default.conf** file will be **bind-mounted** into the Nginx container, so there is no need to build a custom Nginx image just to replace a single config file in this lab.

#### 5.4. Declare Both Services in compose.yaml

~~~yaml
name: image-build-lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_MESSAGE: "Hello from locally built API"
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 5s

  gateway:
    image: nginx:stable-alpine
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    ports:
      - "127.0.0.1:8080:80"
    depends_on:
      api:
        condition: service_healthy
    networks:
      - backend

networks:
  backend:
~~~

Comparing the two services:

| Property | **api** | **gateway** |
|---|---|---|
| **Image source** | **build** from **./api/Dockerfile** | **image: nginx:stable-alpine** |
| **Why choose this source?** | Has the team's own API source code to package | Uses a pre-released Nginx server |
| **How are code/config changes applied?** | Edit **app.py**, then rebuild the image | Edit **nginx/default.conf** via bind mount; recreate/reload the container depending on the change |
| **Network access** | Listens on port 8000 on the **backend** network | Calls **api:8000**, publishes host port 8080 |
| **Startup dependency** | Has a GET **/health** healthcheck | Waits for **api** to reach **service_healthy** |

Both join the **backend** network, so Nginx can reach the API by service name. **api** has no **ports** because the host only needs to access the gateway; containers on the same network can still reach port **8000** on the API. **depends_on** helps wait during initialization, but it does not replace fault tolerance, retries, and connection recovery if the API is interrupted at runtime.

**Note:** The tag **nginx:stable-alpine** can change across releases. This lab uses this tag for simplicity; CI/production environments should have policies for pinning versions/digests, scanning images, and testing after updates.

#### 5.5. Validate and Start

Open a terminal in the directory containing **compose.yaml** and run:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose build api
docker compose pull gateway
docker compose up -d
docker compose ps
docker compose images
~~~

Meaning in order:

1. **version** confirms the Compose plugin is available.
2. **config --quiet** validates YAML and the Compose schema; it does not create images or containers yet.
3. **config --services** lists **api**, **gateway**.
4. **build api** builds the local image for the API from its Dockerfile.
5. **pull gateway** fetches the Nginx image declared by the gateway service (this separate step can be skipped since **up** usually pulls required images).
6. **up -d** creates the network and containers and runs the services in the background.
7. **ps** displays service/container status.
8. **images** displays the images used by the project's containers after creation.

You can also combine building and starting in one command:

~~~bash
docker compose up -d --build
~~~

Depending on local/registry state and pull policy, Compose may pull the image for **gateway** when needed. If port 8080 is free, access the API through Nginx with:

~~~bash
curl http://127.0.0.1:8080/
~~~

On Windows PowerShell, use **curl.exe** if **curl** is an alias to another command. Expected output:

~~~text
Hello from locally built API
~~~

Verify directly from inside the API container:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('gateway'))"
~~~

This command shows that the service name **gateway** resolves to an internal network address. Do not hardcode the displayed IP address in configuration.

#### 5.6. Modify the Source to See Why Rebuilding Is Needed

Change the default response string in **api/app.py**, for example from **Hello from API** to **API version 2**, and temporarily remove **APP_MESSAGE** in **compose.yaml** so the **/** endpoint uses the default string in the code. Then run:

~~~bash
docker compose up -d --build
curl http://127.0.0.1:8080/
~~~

Expected result: receive **API version 2**. Changing **app.py** and only running **restart** on the container from the old image will not bring the new source code into the image, because the Dockerfile uses **COPY app.py .** during build. If you only edit **APP_MESSAGE** in Compose, running **docker compose up -d** can recreate the container with the new configuration without rebuilding the image because the source code did not change.

**Different purposes of the two operations:**

- **Rebuild** when changing the Dockerfile, source code, or files packaged into the image.
- **Recreate/reconfigure the container** when only changing runtime configuration such as environment variables, ports, or volume mounts; Compose detects these changes when running **up**, but it will not turn bind-mounted content into a new image layer.

To finish the lab:

~~~bash
docker compose down
~~~

This command removes the project's containers and network; pulled/built images may remain in the local image store. No named data volume is declared in this lab. In other projects, **down** preserves named volumes by default; **down -v** can delete data and should not be used indiscriminately to fix image/build errors.

### 6. Declaring Both **image** and **build** in a Single Service

These two fields can exist **simultaneously**. For example, a team wants to build the application from source and tag the image to push to a registry after testing:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    pull_policy: build
~~~

Role of each part:

- **build** describes **how to create** the image.
- **image** describes the **name/tag** of the image that the service uses, making it easier to store, inspect, and release the artifact.
- **pull_policy: build** instructs Compose to build the image from source for this service instead of preferring a pulled image. You need a Compose version that supports this policy value.

If both **image** and **build** are present without setting **pull_policy**, choosing between pulling and building follows the rules of the Compose Build Specification: Compose may **try pulling the image first**, then build if the image cannot be found in the registry or locally under applicable conditions. Therefore, **do not assume that having `build` means Compose always builds fresh on every command**. To force a rebuild during the lab, use **docker compose build** or **docker compose up --build**. In pipelines, specify **pull_policy**, plugin version, and artifact strategy explicitly.

A common workflow:

~~~mermaid
flowchart LR
    A["Source code + Dockerfile"] --> B["CI builds and tests"]
    B --> C["Tag / digest"]
    C --> D["Push image to registry"]
    D --> E["Staging/production environments use image"]
~~~

On a build machine or in CI, both **build** and **image** can be declared. In deployment environments, operations teams can use **only the released `image`**, for example:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:1.4.2
~~~

The snippet above is a structural example, not an immediately deployable command if the registry/image name does not exist. Pushing an image requires registry login, repository write permissions, a clear name/tag, and appropriate testing/security scanning procedures.

### 7. Build Options to Understand When Scaling Up

The **build** configuration can include many options beyond context and Dockerfile. Do not add a slew of attributes unnecessarily; each new attribute affects reproducibility and build time.

| Attribute | Purpose | Key takeaway |
|---|---|---|
| **build.context** | Specifies files sent to the builder | **COPY** only accesses resources inside the context; manage with **.dockerignore** |
| **build.dockerfile** | Selects a non-default Dockerfile | Relative paths are resolved from the build context |
| **build.args** | Passes build arguments to the Dockerfile | Do not use for passwords/tokens |
| **build.target** | Selects the target stage in a multi-stage Dockerfile | Name must match **AS <stage>** in the Dockerfile |
| **build.cache_from / cache_to** | Declares build cache sources/destinations | Verify builder and Compose version support |
| **build.platforms** | Selects target image architecture/platform | Requires builder support for the corresponding architecture |
| **build.secrets** | Supplies secrets at build time using secret mounts | Distinguish build-time secrets from runtime mounted secrets |

Example using **args** for a **non-sensitive** value:

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        BUILD_LABEL: dev
~~~

To use **BUILD_LABEL** in the Dockerfile, declare **ARG BUILD_LABEL** in the appropriate scope. Build arguments are not a secret-protection mechanism; many values can leak through metadata/cache/build history or logs. For actual secrets needed during build, use **BuildKit secret mounts** or an equivalent secret-management mechanism. Runtime environment variables must be declared under **services.api.environment**; they do not automatically appear just because they are in **build.args**.

Example multi-stage Dockerfile:

~~~dockerfile
FROM python:3.12-slim AS base
WORKDIR /app
COPY app.py .

FROM base AS development
ENV APP_MODE=development

FROM base AS runtime
ENV APP_MODE=production
CMD ["python", "-u", "app.py"]
~~~

If you select **target: runtime**, the builder uses the stage named **runtime**:

~~~yaml
services:
  api:
    build:
      context: ./api
      target: runtime
~~~

The multi-stage snippet above illustrates structure; to run it directly, you need **app.py** matching the lab and must decide how to use the **APP_MODE** variable. Multi-stage builds help produce a slimmer final image when a build stage has heavy dependencies; they are not inherently secure or optimal if the Dockerfile is poorly designed.

### 8. Choosing an Image Source by Environment Type

| Situation | Typically suitable option | Reason |
|---|---|---|
| Using prebuilt Redis/PostgreSQL/Nginx | **image** with controlled tag/digest | No need to write a custom Dockerfile for packaged software |
| Team developing an API from source | **build** from the source directory | Easy to verify code changes locally |
| CI needs to build, test, then push an artifact | **build + image** with a clear policy | Builds from source and names the artifact for publishing |
| Staging/production using a tested artifact | Released **image**; prefer digest when immutability is needed | Machines run the exact same image, reducing rebuild drift |
| Need to customize a base image with new packages or code | **build** with a Dockerfile | Clear control over new content added to the image |
| Only changing a config file of a prebuilt image | Consider **image + bind mount/config** in suitable environments | May not need to build a new image just to edit one runtime file |

There is no single absolute choice for every service. A stack typically combines both: **api** or **worker** built locally; **database** and **reverse proxy** pulled from released images. The core point is that the image source must be **explicit, version-controlled, and reproducible**.

### 9. Distinguishing Commands for Images vs. Containers

| Command | Primary effect | When to use |
|---|---|---|
| **docker compose config --quiet** | Validates Compose config; creates no images/containers | Before building or running |
| **docker compose pull gateway** | Downloads the image referenced by service **gateway** | When updating/fetching a prebuilt image |
| **docker compose build api** | Builds the **api** service image from source | When Dockerfile/source changes or a fresh artifact is needed |
| **docker compose build --no-cache api** | Rebuilds without using build cache for controlled steps | Investigating build cache causing wrong results; can be slow |
| **docker compose up -d** | Creates/starts/recreates containers when needed | Using existing images and applying runtime configuration |
| **docker compose up -d --build** | Explicitly builds services with `build` config before starting | When updating code copied into the image |
| **docker compose restart api** | Restarts the existing container; does not rebuild the image or apply all Compose changes | Only needing to restart the process with existing container config |
| **docker compose images** | Lists images attached to created containers of the project | Checking which images are currently in use |
| **docker compose down** | Removes project containers and networks | Ending the lab while keeping images/volumes by default |

A common question: **After editing `app.py`, is running `restart` enough?** Not if the source was **COPY**'d into the image at build time. **restart** only restarts the existing container; you must build a new image and recreate the container to use the new content. Conversely, if source is bind-mounted in development, seeing new code depends on the application's reload mechanism—that is runtime behavior, not image building.

### 10. Common Errors and How to Isolate Them

| Symptom | Common cause | How to check and fix |
|---|---|---|
| **pull access denied** or **repository does not exist** | Wrong image name, registry requires login, missing permissions | Check name/tag; log in to the registry and verify access permissions |
| **manifest unknown** | Registry lacks the corresponding tag/digest | Check valid tags/digests; fix the image reference |
| **no matching manifest for ... platform** | Image does not support host/target architecture | Check **platform**, image architecture, builder, and tag |
| **failed to read dockerfile** or **Dockerfile not found** | Wrong **build.context** or **build.dockerfile** path | Check directory layout and relative paths |
| **COPY failed**, **not found in build context** | File outside context, excluded by **.dockerignore**, or wrong COPY path | Compare context config, Dockerfile, and .dockerignore |
| **unexpected EOF** or image download error | Network/registry connection issue or interrupted layer download | Retry after checking network, proxy, and registry permissions |
| Container runs old code | Source changed but image/container not refreshed | **docker compose up -d --build api**; inspect image/tag and logs |
| **port is already allocated** | Host port 8080 is already in use | Change host port mapping to a free port or stop the occupying process |
| Gateway cannot reach **api:8000** | API not ready yet or different network/hostname | **docker compose ps**, **logs**, check **backend** and service **api** |
| **Additional property build is not allowed** | **build** placed at wrong indentation/level or tool version lacks schema support | Check **services.<service>.build** structure and **docker compose version** |
| Secret leaked during build | Credential placed in **ARG**, **ENV**, **RUN** command, or context | Remove secret from layers/logs/cache; use build secret mount and rotate credentials as needed |

These errors fall into three different stages:

1. **Compose parsing:** **docker compose config --quiet**, checking keys, types, and paths.
2. **Image pull/build:** inspect output from **docker compose pull** or **docker compose build**, focusing on registry, Dockerfile, context, cache, and permissions.
3. **Container runtime:** **docker compose ps**, **docker compose logs**, host ports, healthchecks, and networking.

For example, **config --quiet** succeeding does not prove the image exists in the registry or that the Dockerfile builds. Similarly, a successful build does not guarantee the container starts or the application is ready.

### 11. Quality Control and Reproducibility

In the lab, **python:3.12-slim** and **nginx:stable-alpine** help you get started quickly. For systems requiring strict reproducibility, add:

- **Pin source images:** specify base/application image versions or digests, and track and test updates.
- **Lock dependencies:** declare package versions in the application and control dependency resolution; a base image tag alone does not lock app libraries.
- **Minimize build context:** use **.dockerignore** to avoid sending large repositories, temp files, credentials, or unrelated data.
- **Do not bake secrets into images:** do not **COPY** secrets, hardcode passwords in Dockerfiles/source, or treat **ARG** as a secret store.
- **Separate build-time and runtime:** **build.args** serves image creation, **environment** supplies container process config, and **secrets** provides sensitive data on demand.
- **Test the exact artifact:** the image pushed to the registry must be the image that passed tests; uncontrolled rebuilds in another environment can produce a different artifact.
- **Manage data:** swapping images/containers does not automatically protect application data; stateful services need volumes, backup/restore, and independent migration procedures.
- **Observe runtime state:** healthchecks, logs, restart policies, and timeouts help pinpoint runtime errors; they cannot fix a broken Dockerfile or wrong image tag.

When deploying in CI or on another host, account for the Compose plugin version, Docker builder, registry permissions, CPU architecture, and bind-mount paths. The same **compose.yaml** becomes far more reproducible when image sources and build inputs are clearly defined.

### 12. Practice Exercises with Expected Answers

**Exercise A — Classify image sources.** Given the configuration below, identify which service uses a prebuilt image, which builds locally, and which both builds and names the image:

~~~yaml
services:
  db:
    image: postgres:16-alpine

  worker:
    build: ./worker

  api:
    image: registry.example.com/team/api:dev
    build:
      context: ./api
    pull_policy: build
~~~

Answer: **db** uses `image`; **worker** uses `build`; **api** has **build** to create the image and **image** as the name/tag, with **pull_policy: build** to prefer building according to the declared policy. The **./worker** and **./api** directories must actually contain corresponding Dockerfiles for this configuration to build; the registry is an example address.

**Exercise B — Switch config from image to build.** An **api** service currently uses **image: company/api:dev**. You are given source code and a Dockerfile in **./api**. Update the configuration so the API builds locally, and describe the two verification commands needed. Sample answer:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Verify with **docker compose config --quiet** and **docker compose build api**; then start with **docker compose up -d**. For the image to build, the Dockerfile and all copied files must reside inside the corresponding context.

**Exercise C — Find the path error.** The directory layout is **project/api/Dockerfile** and **project/api/app.py**, but the Compose file specifies **build.context: ./src**. Predict the error and fix it. Answer: if **src** does not exist or lacks a matching Dockerfile, the build fails; change it to **context: ./api**, or reorganize the Dockerfile/context to match the actual layout.

**Exercise D — Distinguish restart vs. rebuild.** Practice on the **image-build-lab** stack: edit **app.py**, run **docker compose restart api** and observe; then run **docker compose up -d --build api**, and check again through the gateway. If **APP_MESSAGE** still overrides the response, remove or change it per section 5.6. Explain why only the second operation gets the newly copied source code into the image.

**Exercise E — Decide by environment.** You have an API image tested and published by a CI pipeline under a fixed digest. In staging, should you choose **image** or **build**? Suggested answer: use the released **image** to reuse the exact tested artifact; only build in staging if the workflow specifically requires it and build inputs are controlled.

### 13. Self-Assessment Checklist

- [ ] Can identify in **compose.yaml** which services use **image** and which use **build**.
- [ ] Can explain where the Dockerfile lives and how **build.context** affects **COPY**.
- [ ] Can run **docker compose config --quiet**, **build**, **pull**, **up**, **ps**, and **images** in the lab.
- [ ] Can access **http://127.0.0.1:8080/** and receive a response routed through Nginx to the locally built API.
- [ ] Can edit the API source code and refresh the image/container using the appropriate command.
- [ ] Can state the role of **image** when **build** is also declared, along with the effect of **pull_policy**.
- [ ] Can recognize and fix wrong image names, wrong Dockerfile/context paths, or an app running stale code.
- [ ] Can explain why tags/digests, build context, and sensitive data must be managed carefully.

**Expected outcome:** You can choose the container creation source for each service in a Compose stack with clear reasoning: use **image** to reuse existing artifacts, use **build** when creating artifacts from source, or combine both with an explicit pull/build policy. This is the foundation for building multi-container stacks that are reproducible, testable, and safer to operate.
