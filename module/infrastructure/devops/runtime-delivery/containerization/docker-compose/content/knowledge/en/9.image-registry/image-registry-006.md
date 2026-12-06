# Pushing Images with Compose Within Scoped Services Having Appropriate Configuration

In the **Images and Registries** chapter, after learning how to declare or build images for services, the next step is **pushing images to a registry** so other machines, CI environments, or deployment systems can pull them by the same image name. Docker Compose provides `docker compose push`, which works properly only when **the service has a suitable image reference, the image exists locally, the registry is reachable, and the account has write permissions**.

A common misconception is that `docker compose push` **packages the entire project**. It does not push networks, named volumes, database data, secrets, running containers, or Compose files to a registry. It operates on the **images of the selected services**. This lesson explains the prerequisites, how to scope services, the build → push → registry verification workflow, and common errors when using Compose for reproducible development or integration testing stacks.

## 1. From Source Code to an Image on a Registry

A registry stores images by **repository** and **tag** or **digest**. Docker Hub, cloud provider registries, and internal registries all serve this purpose. Image names typically take the form:

~~~text
<registry-host>[:port]/<namespace>/<repository>:<tag>
~~~

Illustrative examples:

~~~text
registry.example.com/team/echo-api:1.0.0
localhost:5000/compose-lab/echo-api:1.0.0
~~~

Here `registry.example.com` or `localhost:5000` is the registry address, `team/echo-api` or `compose-lab/echo-api` is the repository path, and `1.0.0` is the tag. With Docker Hub, short names like `redis:7-alpine` or `nginx:alpine` follow Docker's default resolution rules; that does not mean your Compose project owns those repositories.

A basic image release workflow:

~~~mermaid
flowchart LR
    S["Source code + Dockerfile"] --> B["docker compose build app"]
    B --> L["Image in Docker Engine<br/>registry/namespace/app:tag"]
    L --> P["docker compose push app"]
    P --> R[("Registry stores manifest and layers")]
    R --> Q["docker compose pull app<br/>in target environment"]
    Q --> U["docker compose up -d app"]
~~~

**Build** creates a local image, **push** transfers the image to a registry, **pull** fetches the image to a consumer host, and **up** creates/starts containers. These are separate actions. Successfully pushing an image does not mean running services are updated; to change runtime, the target environment must pull and apply the right image through its own workflow.

### Distinguishing Images, Containers, and Application Data

| Object | Example | Sent by `docker compose push`? |
| --- | --- | --- |
| Built image | `registry.example.com/team/api:1.0.0` | **Yes**, if the service is selected and push permissions exist. |
| Running container | `myproject-api-1` | **No**; a container is a runtime instance of an image. |
| Dockerfile and build context | `./api/Dockerfile`, source code | **Not directly**; only files copied/built into the image per the Dockerfile appear in image layers. |
| Compose network | `myproject_default` | **No**. |
| Named volume with data | `myproject_db_data` | **No**. |
| Runtime secret | `/run/secrets/db_password` | **No**; secrets must be supplied separately in the runtime environment. |
| `compose.yaml` and `.env` files | Environment configuration | **No**; must be managed/distributed via source control or a separate deployment mechanism. |

Thus, having a new image in the registry only solves **application packaging and distribution**. Reproducibility of a multi-container stack still depends on versions of other images, environment variables, networks, volumes, persistent data, secrets, healthchecks, and startup order.

## 2. Which Services Can Compose Push?

Basic syntax:

~~~bash
docker compose push [OPTIONS] [SERVICE...]
~~~

For example, `docker compose push api` requests pushing only the image for **service `api`** in the active project. You can list multiple services: `docker compose push api worker`. Without specifying services, Compose considers relevant/enabled services in the configuration, which may cause it to attempt pushing images you do not own.

The key requirement is an **`image:`** field providing the target repository/tag name. For a service built from source, the clearest configuration includes **both `build:` and `image:`**:

~~~yaml
services:
  api:
    image: registry.example.com/team/echo-api:1.0.0
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

`docker compose build api` builds the image from `./api/Dockerfile` and tags it `registry.example.com/team/echo-api:1.0.0`. Then `docker compose push api` uses that name as the push target. `api` is the **YAML service key**, whereas `registry.example.com/team/echo-api:1.0.0` is the **image identifier**; the two names can differ.

### Four Configuration Cases to Distinguish

| Service configuration | When running `docker compose push <service>` | Assessment |
| --- | --- | --- |
| Has `build` and `image` | Has target image name; build/tag first, then push. | Suitable for custom-built images. |
| Has `build` only, no `image` | Compose warns or skips because there is no registry image name to push. | Add `image` with the proper repository/tag. |
| Has `image` only | May attempt to push the named image if it exists in the local Engine. | Push only if you own the image/tag and have write permission. |
| Has neither `build` nor `image` | No image source configured for the service. | Service configuration is incomplete for this scenario. |

**Warning:** a `db` service declaring `image: postgres:16-alpine` is intended to **pull** PostgreSQL from a registry. That does **not** mean you have permission to **push** to the official PostgreSQL repository. Running `docker compose push` without service names can try pushing third-party images and fail with `denied` or `insufficient_scope`. In a stack combining custom apps with off-the-shelf databases/Redis, normally push **only your own apps** with `docker compose push app`.

The push command **does not automatically rebuild changed source**. If never built, or if the local tag does not exist, pushing fails or finds no matching image. If the tag still points to an old build, pushing sends the old build. Therefore, explicitly build before publishing and verify the exact tag.

## 3. Lab Without External Accounts: A Local Registry and an API

To verify pushing without needing write access to Docker Hub or a corporate registry, we use a registry **strictly for local lab practice on the Docker host**. Compose creates:

- Service `registry` using the existing `registry:2` image and a volume to store pushed images.
- Service `app` built from a Python Dockerfile and named `localhost:5000/compose-lab/echo-api:1.0.0`.
- The default Compose network managing both services, the API port published on loopback, and a healthcheck for runtime observation.
- A `.env` file allowing you to change the image tag across practice iterations.

This lab uses an **HTTP registry on loopback** without authentication, appropriate only for local learning. Real registries require HTTPS, authentication, and proper access control. The `localhost:5000` prefix in the image name is used by the **Docker Engine** during push/pull; with a remote Docker Engine, that address refers to the **daemon's host**, not necessarily the machine running CLI commands. If the daemon cannot reach the registry at that address, use an address reachable from the daemon and configure TLS/registry policies appropriately.

### 3.1. Prepare the Directory and Application

Create the structure:

~~~text
compose-push-lab/
├── compose.yaml
├── .env
└── app/
    ├── Dockerfile
    └── app.py
~~~

Contents of `app/app.py`:

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            payload = {"status": "ok"}
        elif self.path == "/":
            payload = {"message": "hello from the pushed image"}
        else:
            self.send_error(404, "Not found")
            return

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The app uses only Python's standard library, so no external packages are needed. The `/health` endpoint only checks the HTTP server and does not represent all dependencies of a real application.

Contents of `app/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

This image contains the application code and Python runtime. `USER 10001:10001` runs the process under an unprivileged UID/GID. Production setups should pin the base image by digest when strict reproducibility is required and follow periodic security update workflows.

### 3.2. Compose Configuration

Contents of `compose.yaml`:

~~~yaml
name: compose-push-lab

services:
  registry:
    image: registry:2
    ports:
      - "127.0.0.1:5000:5000"
    volumes:
      - registry_data:/var/lib/registry

  app:
    image: "localhost:5000/compose-lab/echo-api:${APP_VERSION:-1.0.0}"
    build:
      context: ./app
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:8080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

volumes:
  registry_data: {}
~~~

Contents of `.env`:

~~~dotenv
APP_VERSION=1.0.0
~~~

Make sure these design choices are clear:

1. **`registry.image: registry:2`** is a third-party image running the registry server. This lab has **no** intention of pushing `registry:2`.
2. **`app.build`** tells Compose to build the app from `./app/Dockerfile`.
3. **`app.image`** sets the **push destination**. In this lab that is `localhost:5000/compose-lab/echo-api:1.0.0` after interpolation. `APP_VERSION` changes the tag; it does not automatically build a new image.
4. **`registry_data`** is a named volume holding **the registry's** data, distinct from local image layers in the Docker Engine cache. `docker compose down` preserves this volume by default; `down --volumes` deletes it.
5. Without an explicit `networks` block, Compose creates a project default network, yet **pushing is performed by the Docker Engine to the address in the image name**. Do not assume the internal Compose hostname `registry` automatically resolves as the registry host for `docker compose push` executed by the daemon.
6. Both ports are published on `127.0.0.1` to restrict access from outside the lab host. `app` does not need `depends_on: registry`: the HTTP app has no runtime dependency on the registry; the registry is purely image storage.

**Environment prerequisites:** The Docker Engine must be able to reach the registry at `localhost:5000`. Some daemon setups or remote Docker contexts may require additional registry/TLS settings. Never turn an open HTTP registry on a public network into a production setup.

## 4. Run the Registry, Build the Image, and Push Only the `app` Service

Run inside the `compose-push-lab` directory.

### Step 1 — Inspect the Model Before Creating Resources

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose config --services
~~~

`docker compose config` shows `app`'s image after `APP_VERSION` interpolation; expected is `localhost:5000/compose-lab/echo-api:1.0.0`. `config -q` checks basic configuration errors without printing the full model. It **does not build or push images**.

When using `.env`, remember that interpolated variables follow Compose precedence across shell and env sources; a shell variable can make `APP_VERSION` differ from what you see in `.env`. Use `config` as your final check before publishing.

### Step 2 — Start the Local Registry

~~~bash
docker compose up -d registry
docker compose ps
docker compose logs --tail=50 registry
~~~

If port `5000` is already in use, adjust both the `ports` mapping and the image name accordingly; changing only the published port while leaving `localhost:5000` in `app.image` will point pushes at the wrong target.

You can verify the registry API responds. On Linux/macOS use `curl`; on Windows PowerShell use `curl.exe` or `Invoke-RestMethod`:

~~~bash
curl -i http://127.0.0.1:5000/v2/
~~~

~~~powershell
Invoke-WebRequest -Uri "http://127.0.0.1:5000/v2/"
~~~

An unauthenticated V2 registry in this lab normally returns HTTP `200 OK` at `/v2/`. If connection errors occur, check `docker compose ps`, registry logs, and the actual host/port before pushing.

### Step 3 — Build the `app` Service

~~~bash
docker compose build app
docker image ls localhost:5000/compose-lab/echo-api
~~~

The build command uses `./app/Dockerfile`, creates the local image, and tags it according to `image`. `docker image ls` should show repository `localhost:5000/compose-lab/echo-api` and tag `1.0.0`. You can inspect the image:

~~~bash
docker image inspect localhost:5000/compose-lab/echo-api:1.0.0
~~~

**Important:** after this step, the image still exists only on the local Docker Engine. Seeing the image in `docker image ls` **does not prove** it has been pushed to the registry.

### Step 4 — Push Only the Right Service

~~~bash
docker compose push app
~~~

Compose reads `app.image` and instructs the Docker Engine to upload the manifest and needed layers to `localhost:5000`. The first push may upload multiple layers; subsequent pushes may transfer less data if the registry already holds some layers. Successful output typically shows push progress and the manifest digest.

**Do not run `docker compose push` without a service name in this lab**: it may try to push `registry:2` declared by the `registry` service. The `registry:2` repository belongs to a third-party publisher where you neither have nor need write access. Scoping with `app` is part of a controlled release workflow.

### Step 5 — Verify the Image Actually Appears on the Registry

Check tags via the Registry HTTP API:

~~~bash
curl http://127.0.0.1:5000/v2/compose-lab/echo-api/tags/list
~~~

~~~powershell
Invoke-RestMethod -Uri "http://127.0.0.1:5000/v2/compose-lab/echo-api/tags/list"
~~~

If the push succeeded, the response looks like:

~~~json
{
  "name": "compose-lab/echo-api",
  "tags": ["1.0.0"]
}
~~~

The output may include additional tags if other versions were previously pushed into the registry's volume. **This is proof from the registry**, unlike `docker image ls`, which only reflects the Engine's local image cache.

You can verify pulling the newly pushed tag:

~~~bash
docker pull localhost:5000/compose-lab/echo-api:1.0.0
~~~

`pull` contacts the registry and syncs the image; if the local image already matches the remote one, Docker reports it is up-to-date. If you encounter `manifest unknown` or `not found`, check the exact repository/tag and target registry.

### Step 6 — Run the Container from the Built Image

~~~bash
docker compose up -d app
docker compose ps
docker compose logs --tail=50 app
~~~

`app` now listens on host loopback port `8080`. Test:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Endpoint `/` should return:

~~~json
{"message":"hello from the pushed image"}
~~~

and `/health` should return:

~~~json
{"status":"ok"}
~~~

In PowerShell, replace `curl` with `Invoke-RestMethod -Uri "http://127.0.0.1:8080/"` or use `curl.exe`. The `app` service can become healthy after its healthcheck runs, yet **runtime health does not prove the image was pushed**; the Registry API check above confirms that.

## 5. Changing Tags and Releasing the Next Version

Suppose you update the message in `app/app.py` to return:

~~~python
payload = {"message": "hello from version 1.0.1"}
~~~

And update `.env`:

~~~dotenv
APP_VERSION=1.0.1
~~~

Then run:

~~~bash
docker compose config
docker compose build app
docker compose push app
~~~

The expected result is that repository `localhost:5000/compose-lab/echo-api` now holds **both** tags `1.0.0` and `1.0.1`. A registry does not automatically delete an older tag when you push a new tag; retention and garbage collection depend on registry configuration.

To run the new image in the current Compose project:

~~~bash
docker compose up -d app
docker compose ps
~~~

Because the service's image tag changed, Compose applies the new configuration and can recreate the `app` container. The container ID may change; the `registry` service's `registry_data` volume still preserves all pushed content.

### Tags Are Not Immutable IDs

Tags like `1.0.0` or `latest` are **references that can be reassigned** to a different manifest if the registry permits. A digest of the form `sha256:...` binds to specific manifest content and is appropriate for pinning released artifacts. For reliable CI/CD:

- Tag builds clearly with a commit, build number, or release version.
- Restrict overwriting released tags; enable immutability policies if supported by the registry.
- Record the digest returned by the registry after pushing and deploy by digest when exact reproducibility is needed.
- Build and test before pushing; never assume identical tag names across two environments guarantee identical images.
- Do not rely on `latest` as the sole source of truth for rollback or traceability.

**Distinguish clearly:** changing `APP_VERSION` in `.env` only changes the **declared name/tag**. To put new code into an image, you must build. To put a new tag onto the registry, you must push. To make containers run the new image, you must update runtime with `up` or your deployment process.

## 6. Pushing One Service or Multiple Services?

A development project often has several services:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.0
    build: ./api

  worker:
    image: registry.example.com/team/worker:1.2.0
    build: ./worker

  db:
    image: postgres:16-alpine

  cache:
    image: redis:7-alpine
~~~

After building and verifying write access to your team's registry:

~~~bash
docker compose build api worker
docker compose push api worker
~~~

These two commands target only `api` and `worker`. The `db` and `cache` services use third-party images pulled when running the stack and are outside your publish scope. With a real registry, replace `registry.example.com/team` with a registry and namespace where you actually have write permissions.

### Useful `push` Command Options

| Syntax / option | Meaning | Recommendation |
| --- | --- | --- |
| `docker compose push api` | Pushes the `api` service. | Good default when publishing a single app. |
| `docker compose push api worker` | Pushes two specific services. | Fits CI pipelines with multiple custom-built images. |
| `docker compose push` | Evaluates multiple services in the project. | Use only after verifying every service/image that will be pushed. |
| `docker compose push --include-deps api` | Includes service dependencies defined in Compose. | Caution: dependencies may be third-party images. |
| `docker compose push --ignore-push-failures api` | Continues/ignores certain push errors. | Unsuitable for pipelines that must guarantee every image was published. |
| `docker compose push --quiet api` | Reduces push output logs. | Use only when quieter output is desired; still check the exit code. |

Available options can vary slightly across Compose CLI v2 versions; run `docker compose push --help` on your target machine. Using `--ignore-push-failures` during a release publish can let a pipeline continue even if an image never reached the registry. For formal releases, **let the push step fail loudly** and block downstream deployment.

## 7. Authentication and Write Permissions on a Real Registry

The local lab registry uses no accounts to keep the mechanics clear. Organizational registries typically require HTTPS, authentication, and namespace/repository-level authorization.

General workflow:

~~~bash
docker login registry.example.com
docker compose config
docker compose build api
docker compose push api
~~~

`docker login` configures authentication for the Docker Engine/CLI when accessing the registry. Many providers support access tokens or federated login flows; follow your specific registry's documentation. Never paste passwords/tokens into `compose.yaml`, Dockerfiles, shell commands stored in history, or CI output. In automation, use your CI secret store and credential mechanisms suited to your tooling and registry.

**Push permissions are bound to the target repository.** Successful login does not guarantee write access to `registry.example.com/team/api`. If you receive `denied`, `unauthorized`, or `insufficient_scope`, verify the repository path, account, and push permissions. Never temporarily change a tag to a third-party image to "test" if you do not own that namespace.

### Beware of Build Secrets and Runtime Secrets

A pushed image will be downloaded elsewhere. If a Dockerfile runs `COPY . .` while the build context contains `.env`, tokens, or password files, sensitive content can accidentally end up in an image layer. Even if deleted in a later layer, sensitive data can remain in earlier layers.

To reduce risk:

- Use `.dockerignore` to exclude secret files, unnecessary data, and local artifacts from the build context.
- Never pass tokens via `ARG`/`ENV` in a Dockerfile just to download dependencies; when build-time secrets are needed, use BuildKit secret mounts properly.
- Use `services.<service>.secrets` or your runtime environment's secret manager for runtime secrets.
- Inspect image contents and pipelines before pushing to shared registries.
- If an image leaking a secret is published, rotate and remediate the secret per organizational procedures; simply deleting a tag may not erase every copied layer.

Successfully pushing an image means the registry accepted the artifact—it does **not** prove the image is secure, tested, or from a trusted origin. CI typically adds unit tests, integration tests, vulnerability scanning, SBOM/provenance generation, image signing policies, and release approvals where appropriate.

## 8. Push, Pull, and Up in a Multi-Environment Workflow

Teams commonly **build once** in CI and have other environments **pull the exact artifact** to avoid discrepancies from rebuilding:

~~~mermaid
flowchart TD
    A["Commit + Dockerfile"] --> B["CI: test + build"]
    B --> C["CI: docker compose push api"]
    C --> D[("Registry: api:release-tag + digest")]
    D --> E["Test environment: pull"]
    D --> F["Staging/prod environment: pull"]
    E --> G["Compose up and run integration tests"]
    F --> H["Compose up + monitor"]
~~~

In the **receiving** environment, a service can declare only `image`, with no `build`:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.0
    environment:
      APP_ENV: "staging"
    ports:
      - "127.0.0.1:8080:8000"
~~~

Then:

~~~bash
docker compose pull api
docker compose up -d api
docker compose ps
~~~

`pull` downloads the specified image onto the target environment's Docker Engine; `up` applies the service config and runs the container. With a private registry, that environment needs **read access** and corresponding credentials, even without push access.

Settings that often vary across environments include: DNS, host ports, secrets, networks, DB endpoints, data mounts, healthchecks, resource limits, and migration schedules. Sharing an image digest unifies **code and artifact**, while full stack consistency requires managing those remaining components.

### What About Database and Other Dependency Images?

In a multi-container stack, Docker Compose also needs images for Redis/PostgreSQL/Nginx or other dependencies. To improve reproducibility, specify explicit tags/digests and pull according to policy. That does not require pushing official upstream images back to the publisher's registry. If an organization mirrors images into an internal registry, use an authorized, controlled mirror/retag process rather than arbitrarily running `push` on the whole project.

## 9. Troubleshooting When Pushing Images

Proceed from Compose configuration → local image → registry → runtime state:

~~~bash
docker compose config
docker compose config --services
docker compose build app
docker image ls localhost:5000/compose-lab/echo-api
docker compose push app
docker compose ps -a
docker compose logs --tail=100 registry
~~~

In the lab, `build`/`push` can be re-run while investigating; do not blindly retry against a real registry when troubleshooting permission, quota, or network failures without identifying the root cause first.

| Symptom | Common cause | Verification / remediation |
| --- | --- | --- |
| Compose warns it cannot push a service with `build` | Missing `image` field, so there is no target repository name | Add `image: registry/namespace/repo:tag`, then rebuild/push. |
| `No such image` or missing local tag | Not built, build failed, or interpolated tag differs from local tag | Inspect `docker compose config` and `docker image ls`; build the right service. |
| `denied` / `insufficient_scope` | Lacking write permission on target namespace/repository | Verify `docker login`, account, push scope, and repository name. |
| `connection refused` on `localhost:5000` | Registry not running, wrong port, or unreachable from Docker Engine | Check `docker compose ps registry`, registry logs, `/v2/`, and Docker context. |
| `http: server gave HTTP response to HTTPS client` | Daemon expects TLS while endpoint serves plain HTTP | For real registries, configure HTTPS properly; for loopback labs, verify daemon policy and endpoint. Do not arbitrarily disable auth/TLS for real environments. |
| `manifest unknown` when pulling | Tag/repository not pushed yet, or pulling from the wrong address | Check `/tags/list` API, `image` in `config`, and interpolated tag. |
| Push succeeded, yet another host runs an old build | Target host did not pull/apply the new image, or uses an older tag | Pull the right tag/digest and run `up`; verify image/container on the target host. |
| Push succeeded, yet app content is stale | Edited source without rebuilding; re-pushed old image tag | Rebuild explicitly before pushing; verify artifact and commit/version. |
| Push attempts to upload `redis:7-alpine` | Omitted service name or unintentionally used `--include-deps` | Scope with `docker compose push api worker`; never push third-party images. |
| Registry has image, expected tag missing | Wrong `-p` project, shell variable override, different `-f` files, or tag overwritten | Run `docker compose config` with exact flags; inspect registry tags API and digest. |
| Image fails architecture check on another machine | Built/pushed for a platform incompatible with the target machine | Verify image and target architectures; set up multi-platform builds if needed. |

**Recommended diagnostic order:**

1. Run `docker compose config` to inspect the exact `image` and `build` after merging/interpolation.
2. Confirm Docker built/tagged the image locally with `docker image inspect` or `docker image ls`.
3. Confirm the registry is up and the account has write permissions.
4. Run a scoped `docker compose push <service>` and check any error and exit code.
5. Verify the repository/tag on the registry via API or UI, then test `pull`.
6. In the runtime environment, check `docker compose ps`, logs, healthchecks, and image/container IDs if the app misbehaves.

## 10. Common Mistakes

**"Having `build` means Compose automatically knows where to push."** No. `build` only describes how to create the image. Add `image` to specify the pushable repository/tag destination.

**"`docker compose push` automatically builds the latest Dockerfile."** No. Building is a separate step. A stale local image can still be pushed if it carries the same tag.

**"Pushing without a service name only pushes my custom-built images."** Do not rely on that assumption. A project can contain services declaring third-party images; explicitly name the services to publish.

**"The service name is also the image name on the registry."** No. `services.api` is the Compose key; `image: registry.example.com/team/api:1.2.0` is the target image name. The repository portion may match by convention, but is not required to.

**"Changing the tag in `.env` is enough to release new code."** No. Changing a tag changes a reference; you must build an artifact containing the new code, then push the new tag.

**"Images on a registry contain volume data and secrets."** No. Volumes and secrets have separate runtime management. Moreover, a Dockerfile can accidentally bake secrets into image layers if the build context holds sensitive files, so control your Dockerfile and `.dockerignore`.

**"Once pushed, all servers automatically run the new image."** No. Servers must pull and deploy according to their workflow. Docker Compose is not an agent that auto-updates every host whenever a registry tag changes.

**"Since the local registry is service `registry`, the image must be named `registry:5000/...`."** Not necessarily. Pushes from the Docker Engine use a hostname reachable by the **daemon**. Compose service DNS `registry` applies only within the relevant container network, not automatically as the daemon's DNS. The lab uses host port `localhost:5000` for simplicity, and this must be adapted for remote Docker contexts.

## 11. Practice Exercises

**Exercise 1 — Choosing which services to push.** From the example with self-built `api`/`worker` and official `db`/`cache` images, write the commands to build and push only the two custom-built images. Explain why running `docker compose push` without service names can trigger permission errors.

**Exercise 2 — Checking push eligibility.** Given this config, identify which service has an explicit image name for pushing and which needs an `image` field added:

~~~yaml
services:
  one:
    build: ./one
  two:
    image: registry.example.com/team/two:1.0
    build: ./two
  three:
    image: nginx:alpine
~~~

Explain why `three` has `image` yet should not be pushed if you do not own its repository.

**Exercise 3 — Local registry lab.** Set up the section 3 lab, run `up -d registry`, `build app`, `push app`, and query `/v2/compose-lab/echo-api/tags/list`. Record the repository/tag returned by the registry. Why is `docker image ls` not enough proof that a push succeeded?

**Exercise 4 — Updating source and tag.** Modify the API response body, bump `APP_VERSION` to `1.0.1`, rebuild, and push again. Verify both tags exist on the registry. What happens if you only edit `APP_VERSION` and push without building?

**Exercise 5 — Observing deployment.** After pushing `1.0.1`, run `docker compose up -d app` and compare the container ID, image tag, and HTTP endpoint with the previous run. Explain why pushing and deploying are independent steps.

**Exercise 6 — Diagnosing write permissions.** Suppose `docker compose push api` returns `denied: requested access to the resource is denied`. List what to inspect: registry hostname, namespace/repository, credentials, push scope, and local tag. Why can a successful Docker login still lack sufficient permissions?

**Exercise 7 — Data and security.** After pushing `app`, run `docker compose down` and inspect the `registry_data` volume. What happens to registry data if you run `down --volumes`? If a real app has a DB password, why shouldn't the secret file sit inside the build context?

**Exercise 8 — Release workflow.** Sketch a pipeline covering unit tests → API image build → push with release tag → record digest → pull in test environment → run Compose and check health/integration tests. Indicate which steps operate on images and which operate on containers/runtime.

**Completion criteria:** you can explain the `image` requirement for pushing a service, scope `docker compose push` to the right services, distinguish build/push/pull/up, verify tags on the registry rather than just local cache, troubleshoot permission and registry address errors, manage tags/digests, and understand that pushed images do not include stack networks/volumes/secrets.

## Key Takeaways

`docker compose push <service>` pushes the **image referenced by that service** to a registry using its declared `image` name, provided the local image and write permissions exist. For custom-built images, a clean workflow is **`build` → `push` → verify registry → `pull`/`up` in the target environment**. Select specific services to avoid pushing third-party images, manage tags/digests for version traceability, keep secrets out of Docker images, and remember that volumes, networks, healthchecks, and runtime data still require separate configuration and operation.
