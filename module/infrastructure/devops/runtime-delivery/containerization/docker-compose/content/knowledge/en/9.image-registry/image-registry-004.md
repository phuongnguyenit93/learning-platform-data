# Authenticating to a Registry Without Putting Credentials in Compose YAML

## Lesson Objectives

After this lesson, you will be able to:

- Explain why Docker Compose can pull or push private images without storing usernames, passwords, or tokens inside `compose.yaml`.
- Log in to a registry using the Docker CLI interactively or via `docker login --password-stdin`.
- Understand where the Docker CLI stores credentials, the role of credential stores, and risks associated with `config.json`.
- Design login steps for developer machines, CI runners, and multi-context Docker environments.
- Distinguish credentials **for pulling/pushing images** from **runtime secrets** for applications and **build secrets** for BuildKit.
- Verify pull/push permissions and troubleshoot authentication, authorization, DNS/TLS, and Docker CLI configuration errors.

This lesson belongs to the **Images and Registries** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches how to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development or integration testing stacks; and handle dependencies, secrets, persistent data, and failures. For private images, registry login belongs to the **Docker CLI operational environment**, prior to pulling images and creating containers.

## 1. An Image Reference Is Not a Login Credential

Suppose a project uses an API published by the organization:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    ports:
      - "127.0.0.1:8080:8080"
```

| Image reference part | Role |
| --- | --- |
| `registry.example.com` | Registry host address. |
| `team/api` | Namespace/repository containing the image. |
| `1.2.3` | Image tag, which can move if the registry allows overwriting the same tag. |

Compose knows **which image is needed**. When the image is not available locally, Docker must contact the registry to download manifests and layers. For private repositories, the registry typically requires two conditions:

1. **Authentication:** knowing the identity of the user or service account making the request.
2. **Authorization:** that account has `pull` or `push` permissions on the specific repository.

Successful login does not guarantee access to every repository. A read-only token can pull images but cannot push; a tag may also not exist even when the token is valid.

The Compose file should describe *application components and image references*, while supplying credentials to the Docker CLI should happen **outside the YAML file**, via login, a credential helper, or a CI system identity.

## 2. Why Not Put Registry Tokens in Compose YAML?

The following example is an **anti-pattern**, shown for analysis only:

```yaml
# DO NOT USE in real environments.
services:
  api:
    image: registry.example.com/team/api:1.2.3
    environment:
      REGISTRY_USERNAME: account-name
      REGISTRY_PASSWORD: hardcoded-password
```

`environment` defines variables for the process **inside the container**. Before the container is even created, Docker must authenticate to pull the private image; therefore, those two variables are **not** the Docker CLI's registry login mechanism. They also expose credentials to an application that does not need them and can be read from files, logs, or debugging tools.

Avoid placing registry passwords/tokens into:

- Service `environment` or `env_file` solely for `pull`.
- Committed `.env` files or ones printed to logs, even if YAML interpolates variables from them.
- Top-level Compose `secrets` **if the sole purpose is pulling images**: secrets are delivered to containers after the image has already been pulled.
- Dockerfile `ARG`, `ENV`, `RUN echo ...`, or `COPY` of files containing tokens.
- `docker login -p <token>` arguments on the command line, which can appear in shell history, process lists, or logs.
- Image paths embedding `username:password@`, or Docker CLI `config.json` files committed to Git/artifacts.

**Principle:** `compose.yaml` can remain under version control without credentials. Authorized team members use their own environment/credentials to access the appropriate registry.

## 3. Logging In with `docker login`

### 3.1. Interactive Login on a Personal Machine

For a self-hosted or organizational registry:

```bash
docker login registry.example.com
```

The Docker CLI prompts for information suited to the registry, usually username/password or username/access token. For Docker Hub:

```bash
docker login
```

Modern Docker CLI versions may initiate a **device-code/browser sign-in** flow for Docker Hub; if you need to enter a username/token in the terminal, use `docker login -u <username>` per Docker Hub policy. Verify the login page belongs to the provider before entering sensitive information.

Login acts on the **Docker CLI of the account running the command**; it does not edit Compose YAML, create containers, or require code changes.

### 3.2. Specify Only Hostname and Port for the Registry

```bash
docker login registry.example.com
docker login registry.example.com:5000
```

Do not include the repository path in the login argument:

```text
Wrong:   docker login registry.example.com/team/api
Correct: docker login registry.example.com
```

If the image uses `registry.example.com:5000/team/api:1.2.3`, you must log in to the exact host **including port 5000**. Do not confuse the registry hostname with the `team` namespace or `api`. Docker Hub has some historical address conventions, while for private registries you should use `hostname[:port]` per the provider's official documentation.

### 3.3. Use `--password-stdin` in Scripts and CI

When a token is provided to environment variables by a secret manager/CI, use:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Explanation:

- `REGISTRY_USER` and `REGISTRY_TOKEN` are **variable names**, not credentials written into the script.
- `printf '%s'` sends the token over a **pipe**, without printing it to the terminal when piped to Docker.
- `--password-stdin` avoids placing tokens in CLI arguments or shell history.
- Tokens in environment variables remain sensitive data, so do not enable `set -x` or print `env`, `printenv`, or `config.json` into CI logs.
- Use tokens with only the necessary scope and lifetime; a pull-only job does not need push permissions.

In PowerShell, once environment variables are securely populated:

```powershell
$env:REGISTRY_TOKEN | docker login registry.example.com --username $env:REGISTRY_USER --password-stdin
```

Do not type real token values directly in a `$env:REGISTRY_TOKEN = "..."` command saved in scripts or shell history. Where possible, use login methods integrated with your organization's identity system or credential helper.

**Do not do this:**

```bash
# Avoid: secret value appears directly in the command.
docker login registry.example.com -u somebody -p my-secret-token
```

Source: [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/).

## 4. Where Are Credentials Stored After Login?

After logging in, the Docker CLI needs a way to retrieve credentials for subsequent pulls/pushes. Storage depends on the machine's configuration.

| Mechanism | Storage/retrieval method | Notes |
| --- | --- | --- |
| **Docker Desktop** | Typically integrates with the OS credential store/keychain. | Suitable for Windows/macOS dev machines with Desktop. |
| **`credsStore`** | Uses a default credential helper for registries. | The corresponding helper must be installed and runnable. |
| **`credHelpers`** | Selects a helper per registry hostname. | Useful when working with multiple registries/identity providers. |
| **`auths` in `config.json`** | Without a helper, credentials may be stored in Base64 format. | Base64 **is not encryption**; protect the file strictly. |

Docker CLI configuration typically resides at `~/.docker/config.json` on Linux/macOS or `%USERPROFILE%\.docker\config.json` on Windows. The `DOCKER_CONFIG` variable or `--config` flag changes the configuration directory used by the CLI.

Illustrative **structure** example (contains no passwords):

```json
{
  "credsStore": "desktop",
  "credHelpers": {
    "registry.example.com": "example-helper"
  }
}
```

This is a format example, **not a default configuration to copy**. A helper requires a corresponding `docker-credential-<name>` binary in `PATH`, otherwise login or pull can fail with "executable file not found." On Linux without Docker Desktop, helpers such as `pass` or `secretservice` must be configured appropriately; do not assume they are already present.

**Do not publish or commit `config.json`.** The file can contain registry credentials and proxy authentication info. Do not "verify login" by opening and screenshotting the entire file.

### 4.1. `docker logout` and Token Lifecycle

```bash
docker logout registry.example.com
```

`logout` removes stored registry credentials from the configuration/helper used by the Docker CLI. It **does not necessarily revoke the access token on the registry side**. If a token is leaked, revoke/rotate it at the provider. On shared hosts, logging out may also affect other commands sharing the same `DOCKER_CONFIG`.

Source: [Docker Docs — Docker CLI configuration](https://docs.docker.com/reference/cli/docker/).

## 5. Compose Pulling Private Images Without Passwords in YAML

Example stack combining a private API and public PostgreSQL:

```yaml
name: registry-example

services:
  api:
    image: registry.example.com/team/api:1.2.3
    environment:
      APP_ENV: development
      DATABASE_HOST: db
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Four key points in this example:

1. `api`'s `image` specifies only the registry/repository/tag; it **contains no token**. The registry host is a placeholder; before an actual pull, replace it with an authorized address/repository.
2. API and database are separate services; `depends_on.condition: service_healthy` waits for the DB to become ready initially and is unrelated to login.
3. `db_password` is a **runtime secret for PostgreSQL**, mounted as a file when the container runs. It does not grant the Docker CLI permission to pull the API image.
4. Named volume `db_data` persists DB data across container recreations, independent of where Docker stores registry credentials.

Workflow when you have a valid registry and image:

```bash
# Authenticate using the mechanism authorized by your organization.
docker login registry.example.com

# Validate the Compose file without pulling.
docker compose config --quiet
docker compose config --images

# Pull only the private API image.
docker compose pull api

# Once Docker Engine, secrets, and app are ready:
docker compose up -d
docker compose ps
```

`docker compose pull api` verifies Docker has permission to retrieve the specified image; it **does not create containers**. `docker compose up -d` creates/starts or recreates containers based on current state; if an image is missing, it may pull according to image policy.

If the registry updates the contents of the same tag, simply running `up` does not guarantee pulling the latest version. You can explicitly run `docker compose pull api` then `docker compose up -d api`, or consider `docker compose up -d --pull always api` if supported by your CLI version.

**Limitation note:** `docker compose config --quiet` only validates syntax/model; it **does not verify registry permissions or image existence**. `Login Succeeded` also does not prove the token has read access to every repository.

## 6. Building and Pushing Images via Compose with Credentials Outside YAML

For a service built from source:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    build:
      context: ./api
      dockerfile: Dockerfile
```

This is structurally valid when `./api` contains a Dockerfile. To publish:

```bash
# Use a token with push permission to team/api.
docker login registry.example.com

# Build the image from source, tagging it with the image field.
docker compose build api

# Push the built image to the registry.
docker compose push api
```

The image reference specifies where to push. Push permission is determined by the registry credentials of the user/CI running the Docker CLI, not by any variable inside `compose.yaml`.

| Use case | Required permissions |
| --- | --- |
| Developer machine pulling image to run | Read/pull on needed repositories. |
| CI running integration tests | Read/pull test images; may need separate permissions for build base images. |
| CI publishing images | Write/push to the target repository/tag, not necessarily full registry admin. |
| Registry administration | Separate policy/user/token admin rights; do not use as the default job token. |

Exact scope names depend on the provider such as Docker Hub, GHCR, Harbor, Artifactory, ECR, ACR, or Artifact Registry. **Successful login + successful pull** does not automatically prove push permission.

### 6.1. Tags and Reproducibility

Tags like `latest` or `stable` can be reassigned to another image. Use immutable release tags or pin images by digest when high reproducibility is required:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<valid-digest>
```

`<valid-digest>` is illustrative notation and must be replaced with an actual digest. Even when using a digest, a private registry still requires read permission.

## 7. CI/CD: Supplying Tokens via Secret Store

CI typically lacks an interactive terminal; you cannot assume the login token on your laptop exists on the runner. Common workflow:

1. The CI provider issues a scoped, time-limited token via a secret store, service account, or registry identity federation mechanism.
2. The job pipes the token into `docker login` via stdin, **never writing it to YAML or command arguments**.
3. The Docker CLI uses the runner's credentials to `pull`, `build`, or `push`.
4. The runner cleans up credentials per policy after the job; if a token is exposed, revoke it at the provider.

Illustrative Bash outline, assuming `REGISTRY_USER` and `REGISTRY_TOKEN` are supplied by the CI secret store:

```bash
set -e

# Do not enable set -x or print environment variables around login.
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin

# Replace compose.ci.yaml with an override that actually exists.
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci config --quiet

# Pull private images before running integration tests.
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci pull
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci up -d
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci ps

# When tests/checks complete, clean up the exact project and context.
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci down
```

This outline focuses on placing the **authentication step properly**; a real pipeline needs test execution, result evaluation, and cleanup even if a step fails. Do not add `down -v` when persistent data should be kept, and isolate project names/host ports for concurrent CI jobs.

### 7.1. Temporary Docker Config per CI Job

When CI uses shared runners, pick a **dedicated, temporary, tightly permissioned** Docker CLI config directory via `DOCKER_CONFIG`:

```bash
# Provided by CI as a real directory used exclusively by this job.
export DOCKER_CONFIG="$CI_TEMP_DOCKER_CONFIG_DIR"

printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com -u "$REGISTRY_USER" --password-stdin
```

`CI_TEMP_DOCKER_CONFIG_DIR` is an illustrative variable name; the CI system must supply a valid directory or create it securely before login. Without a credential helper, the token may be written to `config.json` inside that directory. Do not cache, upload, or reuse that directory across untrusted jobs.

Remember three principles:

- **Least privilege:** pull-only jobs use read-only tokens; publish jobs use push tokens scoped to the right repository.
- **Never log secrets:** avoid `set -x`, `echo "$REGISTRY_TOKEN"`, `env`, `printenv`, and attaching `config.json` to artifacts.
- **Short lifespan:** prefer short-lived tokens/identities, clean up env/config after the job per CI mechanisms, and revoke tokens at the provider if compromised.

### 7.2. Remote Docker Contexts, Root User, and WSL

Different environments can see **different** credentials:

- `docker context show` indicates whether the CLI connects to a local or remote daemon; a context is not a registry login. The daemon/builder must also be able to reach the registry over the network and TLS.
- On Linux, running `docker login` as a regular user followed by `sudo docker compose pull` can fail because root reads a different `DOCKER_CONFIG`/home directory. Use the same user and approved privilege-management mechanisms; do not carelessly copy tokens to root.
- Windows PowerShell and Bash in WSL 2 may share the same Docker Desktop daemon yet have **different Docker CLI configs/helpers**. Log in inside the terminal/job that actually runs `docker compose pull`.

Before concluding a registry error, check **user/DOCKER_CONFIG**, **Docker context**, and the **image hostname/repository**.

## 8. Registry Credentials Differ from BuildKit Secrets and Compose Secrets

A stack can involve up to three types of secrets serving three distinct stages:

| Stage | What is the secret used for? | Appropriate mechanism |
| --- | --- | --- |
| **Pull/push image** | Docker/Buildx communicating with a private registry | `docker login`, credential helper, or provider identity mechanism. |
| **Build image** | Dockerfile downloading dependencies from a private package repository | BuildKit build secret / secret mount; do not put tokens in `ARG`/`ENV` or `COPY`. |
| **Runtime** | API or DB needing passwords/tokens when the container runs | Compose `secrets` or the runtime platform's secret store. |

Example of a runtime secret:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Defining `db_password` **does not replace** registry login prior to pulling. Conversely, `docker login` does not automatically supply database passwords to containers.

For builds with private dependencies needing tokens, see [Docker Build secrets](https://docs.docker.com/build/building/secrets/) to pass tokens via secret mounts scoped strictly to the build step. Buildx also uses Docker's credential configuration when pulling/pushing registry images. Do not confuse these mechanisms.

## 9. Practice: Proving YAML Contains No Credentials

This exercise includes static steps requiring no private registry and live pull steps for anyone with an authorized account.

### 9.1. Prepare the File

Create directory `compose-registry-lab` with `compose.yaml`:

```yaml
name: registry-lab

services:
  api:
    image: registry.example.com/training/api:1.0.0
    environment:
      APP_ENV: test
    networks:
      - app_net

networks:
  app_net:
```

`registry.example.com/training/api:1.0.0` is a **placeholder**, not an image learners are guaranteed to be able to pull. Use it only to practice reading config; to test live, replace it with a real registry/repository/tag you have been granted access to.

### 9.2. Static Check Without Logging In

```bash
docker compose version
docker compose config --quiet
docker compose config --images
```

Expected: `config --quiet` succeeds and `config --images` lists the declared private image. **No username or token appears in the YAML or the output to submit.** These static checks do not prove the image exists or that pull permissions are sufficient.

### 9.3. Practice Login and Pull When Authorized

With a read-only test token from a secret store, in Bash:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com -u "$REGISTRY_USER" --password-stdin
```

After replacing the image reference with a real value:

```bash
docker compose pull api
docker image ls
```

Expected: `docker compose pull api` succeeds for a repository you have read access to. `docker image ls` shows local images, but does not prove access to other repositories.

If the image can run standalone and Docker Engine is ready:

```bash
docker compose up -d api
docker compose ps
docker compose down
```

An image may pull cleanly yet fail to start because of missing config, secrets, networks, ports, or CPU architecture compatibility. That is a **runtime** error and must be addressed separately.

### 9.4. Submitting Evidence Without Leaking Secrets

Record the registry type, image reference (masking internal sensitive namespaces if applicable), `config --quiet` and `pull` results, and sanitized error messages if any. Never submit tokens, passwords, `config.json`, or terminal screenshots exposing secrets.

When done, if you need to log out of the test account:

```bash
docker logout registry.example.com
```

Logout deletes the matching local credential without necessarily revoking the token at the registry.

## 10. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `unauthorized`, HTTP 401 | Not logged in, wrong/expired token, CLI using a different config. | Log in to the right hostname, check token validity and user/`DOCKER_CONFIG`. |
| `denied` or HTTP 403 | Valid identity, but missing repository pull/push permissions. | Check policy, namespace, and token scope. |
| `manifest unknown`, `not found` | Wrong image/repository/tag, or registry hides unauthorized resources. | Verify image reference and actual permissions with the provider. |
| `no basic auth credentials` | Docker/Buildx found no matching credentials. | Check login, helper, CI config, and registry host. |
| `error getting credentials`, `docker-credential-... not found` | Helper configured, but binary missing or keychain inaccessible. | Check `credsStore`/`credHelpers`, `PATH`, and available helpers. |
| `x509: certificate signed by unknown authority` | Registry uses an untrusted CA. | Install valid CA/certificate chain per Docker/provider docs; do not disable TLS verification as a workaround. |
| `connection refused`, `timeout`, DNS error | Wrong host/port, proxy, firewall, network, or registry down. | Check network connectivity from Docker daemon/builder and CLI, DNS/TLS. |
| HTTP 429/`toomanyrequests` | Registry pull rate limit exceeded. | Check quota, reduce repeated pulls, use an approved mirror/cache. |
| Login succeeds, but Compose pull fails | Wrong hostname, missing repo permissions, non-existent tag, different user. | Check image reference, token scope, `DOCKER_CONFIG`, and active terminal. |
| PowerShell login works, WSL does not | Different Docker CLI / credential helper configurations. | Log in / configure helper in the environment actually running Compose. |
| Pull succeeds, `up` fails | Daemon issue, image architecture, secret file, mount, port, or application bug. | Check `docker compose ps`/`logs` and runtime configuration. |
| Pull succeeds, push rejected | Token has read-only scope or repository policy blocks pushes. | Use an appropriate publish credential with limited write scope. |

**Separate authentication errors from infrastructure errors:** do not edit Compose YAML to "fix" HTTP 401; do not re-login to fix a missing mount file; do not disable TLS to mask certificate errors.

## 11. Self-Assessment Scenarios

### Scenario 1 — Has `secrets` but Cannot Pull Image

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    secrets:
      - registry_token

secrets:
  registry_token:
    file: ./secrets/registry-token.txt
```

**Question:** Why can `docker compose pull api` still report `unauthorized`?

**Answer:** `secrets` here is mounted into the container after the image is pulled, not supplied to the Docker CLI to authenticate with the registry. You need login / a credential helper configured for the right host and repository.

### Scenario 2 — Login Succeeds, Push Denied

`docker login registry.example.com` succeeds and `docker compose pull api` succeeds, yet `docker compose push api` returns `denied`.

**Answer:** The token may only have read permissions. Check repository write/push scopes and registry policies. Do not escalate permissions by placing an admin token in YAML.

### Scenario 3 — CI Runner Cannot See Laptop Login

A developer is logged in on Docker Desktop, while a Linux CI runner reports `no basic auth credentials`.

**Answer:** The Docker CLI on the runner has its own user/config; supply CI credentials via a secret store, OIDC, or robot token, then log in on the runner via stdin or a helper. Do not copy a developer's `~/.docker/config.json` into CI.

### Scenario 4 — Stack Needs Three Types of Secrets

An app needs to pull a private API image, download npm dependencies from a private registry at build time, and connect to PostgreSQL at runtime.

**Answer:** Registry credentials via Docker CLI/helper; npm token via BuildKit build secret; DB password via Compose runtime secret or secret manager. Do not combine all three needs into one environment variable in Compose YAML.

### Scenario 5 — Diagnosing the Right Error Layer

`docker compose pull api` succeeds, yet `docker compose up -d` fails because a volume cannot be mounted.

**Answer:** Registry access for the image is already verified. The new error is at the host/runtime layer—check paths, mount permissions, and Docker context. Changing registry credentials is not needed to resolve this.

### Completion Checklist

- I can log in and pull private images **without writing usernames/passwords/tokens into Compose YAML**.
- I know how registry `hostname[:port]` differs from namespace/repository in an image reference.
- I use `--password-stdin` or a credential helper instead of passing tokens directly on the command line.
- I manage `DOCKER_CONFIG`, CI secret stores, token scopes, and clean up credentials at job end.
- I distinguish registry credentials, runtime secrets, and BuildKit secrets.
- I distinguish 401/403 errors, missing tags, helper/TLS/network issues, and runtime errors.
- I know `docker logout` does not necessarily revoke tokens at the registry provider.

## References

- [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/) — registry login, `--password-stdin`, credential stores, and hostnames.
- [Docker Docs — Docker CLI configuration](https://docs.docker.com/reference/cli/docker/) — `config.json`, `credsStore`, `credHelpers`, and `DOCKER_CONFIG`.
- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/) — images from private registries.
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/), [up](https://docs.docker.com/reference/cli/docker/compose/up/), and [push](https://docs.docker.com/reference/cli/docker/compose/push/) — pulling, running, and pushing images.
- [Docker Docs — Registry authentication for builds](https://docs.docker.com/build/building/registry-auth/) — Docker/Buildx credentials when pulling/pushing images.
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — runtime and build secrets.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — supplying secrets to the build step without leaving them in the image.
