# Packaging a Docker Image for Your Current Application

## 1. Objective of packaging Backstage into a Docker image

A Docker image is the deployment artifact of a Backstage app. The image needs to contain the built backend, the frontend bundle served by the backend, production dependencies, and non-secret configuration files needed at runtime. Once built and verified, the same artifact can be promoted through sandbox, staging, and production environments using the corresponding runtime configuration.

In the **DEVOPS_BACKSTAGE** module, the goal of this lesson is to package the exact Backstage application you are using. Each app may have different Node.js versions, Yarn versions, plugins, workspaces, Dockerfiles, and build scripts. Therefore, the Dockerfile generated with the app and the current package configuration are the starting point; examples from Backstage documentation serve to explain the workflow and areas that may need adjustment.

After this lesson, learners can:

- Identify the files and artifacts required for a Docker build.
- Build frontend/backend bundles matching the workspace and Node.js version.
- Use the Dockerfile at `packages/backend/Dockerfile` with the repository root as the build context.
- Understand `skeleton.tar.gz`, `bundle.tar.gz`, and how production dependencies are installed.
- Configure `.dockerignore` to avoid sending unnecessary data or secrets into the build context.
- Build, test locally, tag, and push images to a registry.
- Verify runtime configuration, database, authentication, and troubleshoot common errors.

## 2. Distinguishing source code, Docker image, and container

Three concepts must be distinguished:

| Concept | Contents | Role |
| --- | --- | --- |
| Source repository | TypeScript/React, plugins, config, package manifests, and lockfile | Input to the build |
| Docker image | Backend bundle, frontend assets, production dependencies, and runtime files | Immutable artifact for release |
| Container | A running instance from an image with runtime config, network, and storage | Application runtime unit |

A Docker image is not a raw copy of the repository. A production image does not need source code, test fixtures, dev dependencies, or full development caches. It needs precisely what the backend process requires to start up and serve the frontend/APIs.

One image can spawn multiple containers. Each container can use different environment variables and secrets without rebuilding the image, provided configuration variables are designed to be resolved at runtime.

## 3. Overall workflow

Backstage recommends a host build for most applications: install dependencies and build the bundle on the build machine or CI runner, then have Docker solely package the artifacts. This approach is typically faster and leverages dependency caching better.

~~~mermaid
flowchart TD
    SRC[Backstage monorepo] --> INSTALL[yarn install]
    INSTALL --> TYPES[yarn tsc]
    TYPES --> BUILD[yarn build:backend]
    BUILD --> ART[packages/backend/dist]
    ART --> DOCKER[Docker build with backend Dockerfile]
    DOCKER --> IMAGE[Backstage image]
    IMAGE --> TEST[Run container and smoke test]
    TEST --> TAG[Tag with release version / commit]
    TAG --> REG[Push to container registry]
    REG --> DEPLOY[Deploy same image with runtime config]
~~~

Standard workflow:

1. Prepare Node.js, Corepack/Yarn, and Docker.
2. Install dependencies strictly per the lockfile.
3. Generate type definitions.
4. Build the backend package to produce the bundle.
5. Build the Docker image using the right Dockerfile and build context.
6. Run the container to verify startup and HTTP access.
7. Tag with a traceable identifier and push the image to the registry.

Do not skip verifying the image after building. A successful Docker build only proves the layers were created; it does not prove the app can connect to the database, sign in, or operate integrated plugins.

## 4. Application prerequisites

Before packaging for production, you need:

- A Backstage app created and running in the development environment.
- A backend with required plugins and a built frontend.
- An authentication provider suited to the organization.
- A production database, usually PostgreSQL, reachable from the container runtime environment.
- Reviewed production configuration files.
- Docker engine/BuildKit and registry access permissions.
- A process for supplying runtime secrets to containers.

The default Guest authentication provider is only suitable for development. Backstage's Docker documentation recommends configuring a real authentication provider before running the app in a container. Likewise, a production deployment needs a proper managed database; do not use local SQLite as a shared database across multiple replicas.

## 5. Identifying packaging files in the current app

An app created with `@backstage/create-app` typically has a structure like:

~~~text
backstage-app/
  app-config.yaml
  app-config.production.yaml
  .dockerignore
  .yarn/
  .yarnrc.yml
  backstage.json
  package.json
  yarn.lock
  packages/
    app/
    backend/
      Dockerfile
      package.json
      src/
~~~

Key files:

| File/directory | Role in build |
| --- | --- |
| `package.json` | Declares scripts, workspaces, and dependencies |
| `yarn.lock` | Locks dependency versions |
| `.yarn`, `.yarnrc.yml` | Yarn configuration used by the workspace |
| `backstage.json` | Metadata/manifest of the Backstage app |
| `packages/backend/Dockerfile` | Packages the backend bundle into an image |
| `packages/backend/dist/` | Artifacts produced after the backend build |
| `app-config*.yaml` | Configurations copied into the image per the default template |
| `.dockerignore` | Limits data sent to the Docker build context |

Script names and file locations may differ if the app has been customized or upgraded from an older structure. Inspect `scripts` in the root `package.json` and the app's existing Dockerfile before choosing build commands. Do not create a new Dockerfile just because documentation examples differ by a few lines from your app.

## 6. Aligning Node.js between the build host and Docker image

Native Node.js modules can be compiled against the ABI and environment of the active Node.js version. If you build the bundle on a different major Node.js version than the one inside the image, native modules may fail when the container starts.

Backstage's current sample Dockerfile uses a Node.js 24 base image on Debian Trixie, for example:

~~~dockerfile
FROM node:24-trixie-slim
~~~

This is an example from current documentation, not a requirement forcing every Backstage app to use Node.js 24. Read the `FROM` line in your own app's Dockerfile, then use the same major version and compatible environment on the host/CI runner.

Check the build environment:

~~~bash
node --version
yarn --version
docker version
~~~

If changing the Node.js base image, re-verify native dependencies, BuildKit caching, and the full image smoke test. Do not change the base image major version tag arbitrarily.

## 7. Installing dependencies per lockfile

Run commands from the repository root, where the root `package.json` and `yarn.lock` live:

~~~bash
yarn install --immutable
~~~

`--immutable` instructs Yarn not to modify the lockfile during installation. If the lockfile does not match the manifests, the command fails to signal that the dependency state must be updated intentionally.

In CI, using the lockfile is essential for reproducible builds. Avoid running `yarn install` without version control or silently modifying the lockfile during a Docker build.

## 8. Generating TypeScript definitions

Run:

~~~bash
yarn tsc
~~~

Backstage uses type definitions generated at the root, typically in `dist-types/`, when building packages. Therefore, this step must finish before building the backend bundle in the host-build flow.

In strict CI, you can use:

~~~bash
yarn tsc:full
~~~

`tsc:full` typically performs a full type check without relying on incremental caches. Use the actual scripts declared in your app and your organization's CI workflow.

## 9. Building the backend bundle

Once dependencies and type definitions are ready:

~~~bash
yarn build:backend
~~~

In an app created from the Backstage template, this script invokes the backend workspace build. Artifacts are generated in `packages/backend/dist/`, containing the archives needed for runtime such as:

- `skeleton.tar.gz`: package manifest structure needed to install production dependencies.
- `bundle.tar.gz`: built/bundled backend code and packages.

Some apps use the `yarn build:all` script to build all packages, including the backend. This is the command used in Backstage's CI guide. If using `build:all`, confirm the backend bundle has been created before running Docker build.

Check the output directory:

~~~text
packages/backend/dist/
  skeleton.tar.gz
  bundle.tar.gz
~~~

If either artifact is missing, the sample Dockerfile will lack required inputs. Inspect the build logs and the backend package's build script.

## 10. Understanding skeleton and bundle

The two archives serve different purposes:

| Archive | Contents | Used in which step |
| --- | --- | --- |
| `skeleton.tar.gz` | Package tree and `package.json` files needed for production install | Installing dependencies, leveraging Docker layer cache |
| `bundle.tar.gz` | Built code and backend runtime structure | Copied into the final image to run the application |

The Dockerfile extracts the skeleton first, then runs Yarn production focus. When manifests do not change, the dependency installation layer can be cached even when source code changes. Afterward, the Dockerfile copies the new bundle into the image.

This design reduces build time and avoids placing all source code and dev dependencies into the final image. If the app has plugins exporting custom binaries, check Backstage's Docker guide on including required binary files in the production install; the skeleton only contains package manifests.

## 11. What does Backstage's default Dockerfile do?

The Dockerfile at `packages/backend/Dockerfile` is scaffolded with the app. Its main parts typically include:

~~~dockerfile
FROM node:24-trixie-slim

ENV NODE_ENV=production

USER node
WORKDIR /app

COPY --chown=node:node .yarn ./.yarn
COPY --chown=node:node .yarnrc.yml ./
COPY --chown=node:node backstage.json ./

COPY --chown=node:node yarn.lock package.json packages/backend/dist/skeleton.tar.gz ./
RUN tar xzf skeleton.tar.gz && rm skeleton.tar.gz

RUN yarn workspaces focus --all --production

COPY --chown=node:node packages/backend/dist/bundle.tar.gz app-config*.yaml ./
RUN tar xzf bundle.tar.gz && rm bundle.tar.gz

CMD ["node", "packages/backend", "--config", "app-config.yaml", "--config", "app-config.production.yaml"]
~~~

This is an illustrative excerpt explaining structure, not a complete Dockerfile meant to replace your app's file. The actual Dockerfile may install system libraries, use BuildKit cache mounts, or copy additional examples or runtime files.

Key points to understand:

- The base image provides the Node.js runtime.
- `NODE_ENV=production` switches dependencies and runtime to production mode.
- The `node` user lowers process privileges.
- The skeleton is copied and extracted before installing dependencies.
- `yarn workspaces focus --all --production` installs the required production workspaces.
- The bundle and app configs are placed into the image.
- `CMD` starts the backend and loads both default and production configs.

## 12. File permissions and BuildKit

The default Dockerfile uses `USER node` and `COPY --chown=node:node` so the process does not need to run as root. This is a good practice for production images.

If you encounter the error:

~~~text
can't create directory 'packages/': Permission denied
~~~

check whether BuildKit is enabled and whether directories inside the image have proper ownership. On Docker environments supporting BuildKit, you can build with:

~~~bash
DOCKER_BUILDKIT=1 docker image build . -f packages/backend/Dockerfile --tag backstage:local
~~~

On Windows PowerShell, setting environment variables differs from Linux shell syntax; use Docker Desktop's BuildKit setting or appropriate PowerShell syntax. Do not make the entire filesystem root-writable just to mask ownership errors.

## 13. Choosing the right Docker build context

This is a common mistake when first packaging Backstage. The Dockerfile lives in `packages/backend/`, but the build context must be the repository root:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local
~~~

In this command:

- The trailing `.` is the build context, i.e., the repository root.
- `-f packages/backend/Dockerfile` specifies which Dockerfile to use.
- `--tag backstage:local` names the output image.

The Dockerfile needs access to the root `package.json`, `yarn.lock`, `.yarn`, `.yarnrc.yml`, and possibly `.npmrc`. If you use `packages/backend` as the context, root files sit outside the context and `COPY` commands will fail.

Do not confuse the Dockerfile location with the build context. They are two independent parameters.

## 14. Configuring .dockerignore for host builds

`.dockerignore` at the repository root excludes files that do not need to be sent to the Docker daemon. The create-app template typically has a configuration like:

~~~text
.git
.yarn/cache
.yarn/install-state.gz
node_modules
packages/*/src
packages/*/node_modules
plugins
*.local.yaml
~~~

Meaning:

- Do not send Git history.
- Do not send Yarn cache and install state.
- Do not send host `node_modules`.
- Do not send source/package folders already packaged inside the host-built backend bundle.
- Do not send local config files that may contain environment data or secrets.

If your app has custom assets or runtime files that must be copied by the Dockerfile, verify they are not ignored. Do not add broad patterns without checking their impact on files needed by the build. If the workspace has other local secret files, add corresponding patterns such as `.env*`, `*.pem`, `*.key`, or secret directories not needed for the build. Review these patterns alongside the actual `COPY` commands.

A host-build ignore list differs from a multi-stage-build ignore list. A multi-stage build needs package source code to build inside Docker; therefore, never apply the host-build ignore list verbatim.

## 15. Building the Docker image

After a successful backend build, run from the repository root:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local
~~~

Docker reads the build context, executes the Dockerfile instructions, installs production dependencies, and creates the image. The `backstage:local` tag works well for local testing; before releasing, use a tag with a version or commit SHA.

To see detailed logs:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local --progress=plain
~~~

If you suspect cache is holding a broken layer:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local --progress=plain --no-cache
~~~

`--no-cache` forces Docker to rebuild layers instead of reusing cache. Do not enable it routinely as it can significantly slow down builds.

## 16. Testing the image locally

After building:

~~~bash
docker run --rm --name backstage-local -p 7007:7007 backstage:local
~~~

If the image needs runtime environment variables, pass them using a local-appropriate mechanism, such as an env file strictly for a test machine:

~~~bash
docker run --rm --name backstage-local -p 7007:7007 --env-file .env.e2e backstage:local
~~~

`.env.e2e` must remain outside source control and must not be copied into the image. In production, supply secrets via a secret manager or the container platform's secret mechanism.

Open:

~~~text
http://localhost:7007
~~~

Inspect startup logs and verify the portal page, backend APIs, authentication, and database. If the container exits immediately, inspect the exit code and logs before modifying the Dockerfile.

## 17. Runtime configuration and app-config.production.yaml

The default Dockerfile runs the backend with:

~~~bash
node packages/backend --config app-config.yaml --config app-config.production.yaml
~~~

Thus the image must contain the referenced configuration files. Production config should hold structure and environment variable references, while real secrets are injected when the container runs.

Illustrative configuration example:

~~~yaml
app:
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
  listen:
    port: 7007
  cors:
    origin: ${APP_BASE_URL}
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}

auth:
  environment: production
~~~

This is an example of variable referencing; exact schemas for database, TLS, auth providers, and plugins must follow your app's configuration. Validate with Backstage's Config Schema before deploying.

One image should be reused across environments. Environment differences belong in runtime config/secrets, not in source code or separately built image tags differing only by passwords.

## 18. Do not bake secrets into the image

Docker images can be pulled, have their layers inspected, and be stored in registries. Any secret copied into an image can be exposed to anyone with permission to pull or inspect the image.

Do not include the following in a Docker build:

- GitHub/GitLab access tokens.
- OAuth client secrets.
- Database passwords.
- Kubernetes service account tokens.
- Signing keys or private keys.
- Cloud/storage provider credentials.

Do not use Dockerfile `ARG` or `ENV` to pass build-time secrets. Do not commit secrets in `app-config.production.yaml`, env files, build args, or scripts.

Use environment variable references in config and supply values via a secret manager, Kubernetes Secrets, container platform secrets, or the CI/CD deployment environment. Check logs and the Docker build context to make sure secrets are not sent to the daemon.

Note that the default Dockerfile may use the wildcard `COPY app-config*.yaml`. Check every file matching the wildcard before building; keep only safe configuration files for inclusion in the image. The default `.dockerignore` excludes `*.local.yaml`, but does not automatically detect every other type of secret file.

## 19. Database and authentication in production

The Docker image only packages the application; it does not provision a production database or identity provider. Before deploying:

- Provision PostgreSQL or a Backstage-supported database for the workload.
- Grant the database user least-privilege permissions.
- Configure networking/TLS from the container to the database.
- Configure a production auth provider and callback URL for the right domain.
- Supply the OAuth client ID/secret at runtime.
- Configure app/backend base URLs and CORS for the target environment.

Do not let each replica use a local SQLite file if shared data or multi-replica scaling is needed. Container filesystems can be ephemeral and are not suitable for long-term Catalog data storage.

## 20. Native dependencies and SQLite

Backstage's default Dockerfile may install `libsqlite3-dev` to support `better-sqlite3`. If the application does not use SQLite inside the image, you can remove the corresponding system library installation and move `better-sqlite3` to `devDependencies` per Backstage's guide.

If the app still uses SQLite at runtime, do not remove the native library just to shrink image size; the backend will fail when loading the module or connecting to the database.

For native dependencies:

- Build and runtime require compatible Node.js ABIs.
- Build the image for the target CPU architecture.
- Install runtime libraries required by the binaries.
- Test container startup on the same architecture type as production.
- Do not copy `node_modules` built on a Windows host into a Linux image.

## 21. Optimizing cache and image size

The sample Dockerfile copies the skeleton before the bundle so the production dependency installation layer can be cached. When source code changes without package manifest changes, Docker can reuse the dependency layer.

Optimization practices:

- Use a `.dockerignore` suited to your build strategy.
- Maintain COPY ordering: lockfile/manifests first, source/bundle later.
- Use BuildKit cache mounts for Yarn and apt when the Dockerfile supports them.
- Install only system packages needed at runtime.
- Do not copy test outputs, source code, or dev dependencies into the final image.
- Remove `examples` if the app does not need them at runtime and the Dockerfile has a dedicated copy line.
- Use a slim base image approved by your organization.

Do not delete a library solely because it takes up space before checking the dependency graph and native runtime requirements. A small image that fails to start is not an optimization.

### How TechDocs affects the runtime image

If the app includes TechDocs, inspect both settings: `builder` determines where docs are built; `generator` determines where the doc generation tool runs.

| Configuration | Where docs are built | Requirements for the Backstage container |
| --- | --- | --- |
| `techdocs.builder: local` + `techdocs.generator.runIn: docker` | TechDocs backend requires the MkDocs Docker image | Container needs access to a Docker daemon; running inside Docker may require Docker-in-Docker |
| `techdocs.builder: local` + `techdocs.generator.runIn: local` | TechDocs backend runs MkDocs directly in the process environment | Image needs Python and compatible MkDocs/TechDocs packages |
| `techdocs.builder: external` | CI/CD or an external pipeline builds and publishes docs | Backend only reads the published site; no need to install MkDocs generator in the image |

Backstage recommends building TechDocs in CI/CD for production. With `builder: external`, the publisher is typically shared object storage such as S3 or Google Cloud Storage; storage credentials are supplied to the backend at runtime. In that case, the Backstage image does not need a mounted Docker socket or a Python toolchain just to generate docs.

If you must use `builder: local` and `generator.runIn: local`, the Dockerfile must install Python 3.11 or newer, create a virtual environment, and install `mkdocs-techdocs-core` along with any plugins your docs use. Example package setup:

~~~dockerfile
RUN apt-get update && \
    apt-get install -y python3 python3-pip python3-venv && \
    rm -rf /var/lib/apt/lists/*

ENV VIRTUAL_ENV=/opt/venv
RUN python3 -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"
RUN pip3 install mkdocs-techdocs-core
~~~

This addition must be placed before `USER node` in the Dockerfile, and Python package versions must be pinned/verified to match your app's TechDocs version. Install Graphviz or PlantUML only if your docs actually use them. On Debian, install Python packages in a virtual environment rather than overwriting system Python.

If keeping `builder: local` + `generator.runIn: docker`, confirm the container runtime has a Docker daemon and appropriate access rights. Do not mount the Docker socket into a production container by default; control over the Docker daemon can be equivalent to root-level host privileges. Carefully evaluate the security boundary or switch to an external builder.

## 22. Multi-stage Docker build

If the CI runner cannot build the bundle on the host or the organization wants the entire build inside Docker, you can use a multi-stage build. Backstage describes a three-stage workflow:

| Stage | Responsibility | Artifact |
| --- | --- | --- |
| packages | Copy manifests and create install skeleton | Workspace manifests |
| build | Install full dependencies, type-check, and build backend | Skeleton and bundle |
| runtime | Install production dependencies, copy bundle/config | Final runtime image |

~~~mermaid
flowchart TD
    A[Stage 1: package manifests] --> B[Stage 2: install all dependencies]
    B --> C[TypeScript check and backend build]
    C --> D[skeleton.tar.gz and bundle.tar.gz]
    D --> E[Stage 3: production dependencies]
    E --> F[Copy bundle and runtime config]
    F --> G[Final image]
~~~

Multi-stage builds are generally slower than host builds, but are useful when the build toolchain must be containerized or runners lack the required toolchain.

If using multi-stage:

- Create the root Dockerfile per Backstage's guide.
- Use the same Node base version across build stages and the runtime stage.
- Copy `plugins/` only if the app actually has internal plugin source; omit that line if the folder does not exist.
- Use a separate `.dockerignore`: do not ignore package source code needed for building.
- Ensure the final stage contains only production dependencies and the bundle.
- Smoke test the final image, not just the build stage.

Do not copy the host-build `.dockerignore` verbatim to a multi-stage build. Doing so can prevent Docker from receiving the source code required to build.

## 23. Separating frontend and backend into two images

Backstage supports serving the frontend separately, such as with NGINX or static hosting, while the backend runs in another image. This is an optional architecture, not a mandatory packaging step.

When separating the frontend:

- Remove `@backstage/plugin-app-backend` from the backend per the guide.
- Build the frontend into static assets and serve them with a web server/CDN.
- Adjust `.dockerignore` so frontend `dist` is not excluded from the build context.
- Configure the frontend properly with the backend URL and required public variables.
- Handle frontend config injection and deployment routing yourself.

In return, the app loses `@backstage/plugin-app-backend` features, especially the backend's runtime frontend configuration injection mechanism. A split-image architecture must be designed and tested independently. For new apps or apps without independent frontend scaling needs, keeping the single-image model is usually easier to operate.

## 24. Tagging images for traceability

Do not release every image under a single `latest` tag. Use versions or Git commit SHAs to pinpoint the exact source that produced the image.

Example:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:1.4.0
docker image tag backstage:1.4.0 registry.example.com/platform/backstage:1.4.0
docker image tag backstage:1.4.0 registry.example.com/platform/backstage:git-a1b2c3d
~~~

Tags should correlate with:

- Backstage app release/version.
- Git commit SHA.
- Build number or pipeline run ID.
- Corresponding Node/base image version.

In production deployments, prefer pinning images by digest if the platform supports it. Tags are human-readable; digests identify immutable image contents.

## 25. Pushing the image to a container registry

Log in to the registry using your organization's or CI's mechanism:

~~~bash
docker login registry.example.com
~~~

Push the image:

~~~bash
docker push registry.example.com/platform/backstage:1.4.0
docker push registry.example.com/platform/backstage:git-a1b2c3d
~~~

In CI, use a registry login action or credential helper/secret store. Do not record passwords in command history, pipeline files, or logs. Grant push permissions only to build pipelines; runtime workloads only need read pull access.

After pushing, confirm the registry has the right manifest/tag and that the image digest matches the tested artifact.

## 26. Integrating the packaging workflow into CI

CI should validate code, config, and image builds in a logical order. Backstage's current CI guide suggests:

~~~bash
yarn install --immutable
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli repo test
yarn build:all
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
yarn build-image
~~~

`yarn build-image` is a script that may be provided by the template app to invoke Docker build with the right context and Dockerfile. Check the scripts in the root `package.json`; if your app lacks this script, use the equivalent Docker build command for your current Dockerfile.

You do not necessarily need to run Docker builds on every pull request if the cost is high. You can run lint/type/test/config checks on every PR, and build Docker images on merge or on release branches. Base the decision on feedback speed and the risk of Dockerfile/dependency changes.

## 27. General CI pipeline example

Illustrative pipeline for an app with standard scripts:

~~~yaml
steps:
  - name: Install
    run: yarn install --immutable

  - name: Lint
    run: yarn backstage-cli repo lint

  - name: Type check
    run: yarn tsc:full

  - name: Tests
    run: yarn backstage-cli repo test

  - name: Build
    run: yarn build:all

  - name: Validate configuration
    run: yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml

  - name: Build Docker image
    run: docker image build . -f packages/backend/Dockerfile --tag backstage:${GIT_SHA}
~~~

This is pseudoconfiguration; environment variable and secret syntax depend on GitHub Actions, GitLab CI, Jenkins, or your organization's CI system. Ensure the `GIT_SHA` variable is generated from the commit being built and is not used to pass secrets into the Dockerfile.

## 28. Validating configuration before release

Use the Config CLI to check schemas across multiple config files:

~~~bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

`--strict` checks structure against the config schema; `--lax` allows unresolved environment variables in CI where runners lack production secrets. This command catches key, type, and config structure errors before the image runs.

Config check does not verify that runtime secrets have valid values, that the database is reachable, or that OAuth callbacks are properly configured on the IdP. Those checks require a smoke test in an environment with full runtime dependencies.

## 29. Securing the Docker image

Controls to have in place before release:

- Use a maintained Node.js base image that receives security updates.
- Prefer pinning base images by digest for reproducible builds.
- Run the backend as a non-root user.
- Do not embed secrets or private config in image layers.
- Limit production dependencies and system packages.
- Scan images for OS/package vulnerabilities.
- Generate an SBOM if your pipeline supports it.
- Sign images or verify provenance per your organization's supply chain process.
- Restrict registry push/pull permissions.
- Maintain a schedule to update base images and rebuild when security fixes arrive.

Backstage's default Dockerfile switches to user `node`; do not change back to root without a reviewed reason. If you want to run with a read-only filesystem or drop capabilities, first check whether plugins/runtime need to write to `/tmp`, caches, or other directories, and mount minimal writable paths.

Backstage has some community-contributed hardened Dockerfiles. They are not maintained at the same cadence as the app's default Dockerfile; if you use them, pin versions/digests and take responsibility for updates and compatibility testing.

## 30. Inspecting the image before deployment

After building, run the following checks:

~~~bash
docker image inspect backstage:local
docker history backstage:local
docker run --rm -p 7007:7007 backstage:local
~~~

Verify:

- Image architecture and base image are correct.
- Process runs as a non-root user.
- `NODE_ENV` is `production`.
- Backend starts successfully.
- Frontend is served at the backend URL if the app uses app-backend.
- No config keys or secrets are exposed in image history/layers.
- Database/auth providers are reachable when running in an integrated environment.
- Container stops cleanly upon receiving `SIGTERM`.

The default port in Backstage examples is `7007`. If your app configures a different port, adjust port mappings and health probes to match the actual port.

## 31. Runtime readiness and container operations

A successfully built image does not prove the service is ready to serve traffic. When running in Docker Compose, Kubernetes, or a container platform, configure:

- Accurate container and service port mappings.
- Environment variables/secrets injected before the process starts.
- Database ready with network connectivity.
- Readiness probes checking an endpoint actually suited to the app.
- Startup probes allowing enough time for plugins/backend to initialize.
- Liveness probes that are not overly sensitive and causing continuous container restarts.
- Logs sent to stdout/stderr for platform collection.
- `SIGTERM` forwarded to the Node process with an appropriate graceful shutdown period.

Do not assume a `/health` endpoint exists in every Backstage app. Use a configured health endpoint or one implemented and tested by your organization.

## 32. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Docker cannot find `yarn.lock` | Build context set to `packages/backend` | Run Docker build from repository root |
| Cannot find `skeleton.tar.gz` | Backend not built or wrong output path | Run `yarn tsc` and `yarn build:backend` |
| Cannot find `bundle.tar.gz` | Backend bundle was not generated | Check build logs and backend package scripts |
| Yarn install in image fails | Missing `.yarn`, `.yarnrc.yml`, manifests, or wrong Yarn version | Match copied files against the app workspace |
| Permission denied while extracting | Wrong BuildKit/ownership | Enable BuildKit and check `USER`/`COPY --chown` |
| Native module fails to load | Mismatched Node version/architecture | Align Node base and build host; build for target architecture |
| `better-sqlite3` load error | Missing system library or native dependency | Install runtime library or adjust dependency per DB used |
| Image cannot find config | Dockerfile does not copy referenced config | Check `COPY app-config*.yaml` and `CMD` |
| Unresolved config placeholder | Missing runtime env | Supply variable via secret/config manager and run config check |
| Container starts then exits | Backend startup error or DB/auth not ready | Inspect container logs and dependency connectivity |
| Frontend not served | App backend plugin removed or frontend bundle not built | Check app-backend and build pipeline |
| Image too large | Context/layers contain caches or extra dependencies | Check `.dockerignore`, `docker history`, production focus |
| Image contains secret file | Secret copied in context or config | Remove from source, ignore file, and rebuild clean image |
| Build uses stale code | Cache or backend dist not updated | Rebuild backend; try `--no-cache` to diagnose |
| Registry push rejected | Wrong permissions or tag/registry path | Check registry credentials and repository permissions |

The recommended investigation order is **Node/Yarn version → install → type definitions → backend bundle → Docker context/ignore → image layers → runtime config → database/auth/network → registry**.

## 33. Hands-on exercise

Package an image for DEVOPS_BACKSTAGE:

1. Confirm which Node.js and Yarn versions the app uses.
2. Inspect the Dockerfile at `packages/backend/Dockerfile` and `.dockerignore` at the root.
3. Identify root scripts for install, type-check, backend build, and image build.
4. Run `yarn install --immutable`.
5. Run `yarn tsc`.
6. Run `yarn build:backend` or the app's equivalent backend build script.
7. Confirm `packages/backend/dist/skeleton.tar.gz` and `bundle.tar.gz` exist.
8. Build the image using the root build context.
9. Inspect image metadata and runtime user.
10. Run the container locally with test runtime config.
11. Verify the TechDocs builder/generator mode and corresponding runtime dependencies.
12. Test frontend, backend APIs, authentication, and database connection.
13. Tag with release version and commit SHA.
14. Push the image to a test registry.
15. Pull the image from the registry and re-run the smoke test.
16. Verify the image contains no secrets and has scan results.

Recording table:

| Item | Result to confirm | Notes |
| --- | --- | --- |
| Node/Yarn | Host build compatible with Docker base image | ... |
| Dependencies | Immutable install succeeded | ... |
| Type check | Type definitions generated | ... |
| Backend build | Skeleton and bundle generated | ... |
| Docker context | Repository root used | ... |
| Docker image | Build completed and tagged | ... |
| Runtime | Container starts and serves app | ... |
| Config | Production config validated | ... |
| Database/Auth | Dependencies connected successfully | ... |
| Registry | Image push/pull succeeded | ... |
| Security | No secrets; image scan saved | ... |

## 34. Checklist before merging or releasing

- [ ] Read and understood the current app's Dockerfile.
- [ ] Host Node.js version matches the Node base image.
- [ ] Yarn version and lockfile are kept in sync.
- [ ] `yarn install --immutable` succeeds.
- [ ] Type definitions are built before the backend bundle.
- [ ] Backend bundle contains both skeleton and bundle archives.
- [ ] Docker build uses the repository root as the context.
- [ ] `.dockerignore` matches the host build or multi-stage build in use.
- [ ] No secrets or local config files are sent to the build context.
- [ ] Dockerfile installs only production dependencies in the final image.
- [ ] Runtime process runs as a non-root user.
- [ ] Native dependencies have matching runtime libraries.
- [ ] Production config is validated with Config CLI.
- [ ] Secrets are supplied at runtime, not baked into the image.
- [ ] TechDocs builder/generator mode is properly reflected in the Dockerfile and runtime config.
- [ ] If TechDocs generator runs locally, Python/MkDocs packages are installed and pinned compatibly.
- [ ] If TechDocs builder is external, CI publishes docs and the backend has storage read permissions.
- [ ] If TechDocs generator runs in Docker, Docker daemon access is explicitly designed and secured.
- [ ] Production database and authentication provider are ready.
- [ ] Container smoke test over HTTP succeeds.
- [ ] Image tag includes version/commit SHA and is traceable.
- [ ] Image is pushed to the registry and the digest is recorded.
- [ ] Vulnerability scan/SBOM/signing are executed per policy.
- [ ] Readiness/liveness and graceful shutdown are verified.
- [ ] A rebuild process exists when base images or dependencies receive security fixes.

Learners complete the **Deployment — Packaging a Docker Image for Your Current Application** topic when they can generate a backend bundle, package it using a Dockerfile suited to their current workspace, test-run the container with runtime configuration, and release a traceable image. This establishes the standard artifact for deploying **DEVOPS_BACKSTAGE** consistently across container environments.

## References

- [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/)
- [Backstage — Building a Docker image (Golden Path)](https://backstage.io/docs/golden-path/deployment/docker/)
- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/)
- [Backstage — Build Module](https://backstage.io/docs/tooling/cli/module-build/)
- [Backstage — Configuring Backstage](https://backstage.io/docs/conf/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Database](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/)
- [Docker — Build context](https://docs.docker.com/build/concepts/context/)
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
