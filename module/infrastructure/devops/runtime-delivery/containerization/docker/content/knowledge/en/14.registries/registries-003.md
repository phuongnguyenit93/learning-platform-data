# Logging in, logging out, and protecting credentials

A Docker Registry stores and distributes images. You can pull a public image without logging in, but accessing a **private repository**, pushing images from CI, or reading protected artifacts generally requires authentication. `docker login` lets the Docker CLI store credentials for a registry; `docker logout` removes local login information. Even more important than the two commands themselves is **where secrets are issued from, where they are stored, what they are allowed to do, and how they are revoked**.

This lesson belongs to the **Registry** chapter of the Docker module. This knowledge is used in `docker pull`, `docker push`, `docker buildx build --push`, `docker compose pull`, and deploying images to development, CI/CD, or production environments. The scope covers Docker Hub and self-managed/provider-managed registries; token management, credential helpers, and permission models may vary by service.

After this lesson, you will be able to log in to and log out of the right registry, use `--password-stdin` instead of exposing secrets on the command line, inspect `config.json` and credential helpers safely, distinguish **authentication** from **authorization**, apply least privilege in CI, and troubleshoot `unauthorized`/`denied` errors without leaking tokens.

## 1. Registry, repository, and image reference: identifying the right login target

An image reference usually takes the form:

```text
[registry-host[:port]/]namespace/repository[:tag]
[registry-host[:port]/]namespace/repository@sha256:<digest>
```

Examples:

| Image reference | Registry | Repository and meaning |
| --- | --- | --- |
| `alpine:3.23` | Docker Hub by default naming rules | Image `library/alpine`, tag `3.23` |
| `myteam/api:1.0` | Docker Hub by default naming rules | Repository `myteam/api` |
| `registry.example.com/team/api:1.0` | `registry.example.com` | Repository `team/api` |
| `registry.example.com:5000/team/api@sha256:<digest>` | `registry.example.com:5000` | Repository `team/api`, referenced by digest |

**The login command takes a registry address, not a repository or image tag**:

```bash
# Log in to Docker Hub:
docker login

# Log in to another registry:
docker login registry.example.com
docker login registry.example.com:5000
```

Do not use `docker login registry.example.com/team/api`. For standard registries, the login address is the **hostname and optional port**, without the repository path; Docker Hub is a special case with a legacy address in certain credential configurations.

A single login normally creates credentials associated with a **registry endpoint**, which subsequent commands accessing matching repositories can use. That **does not mean** the account has access to every repository on the registry.

## 2. Separating authentication from authorization

Two distinct questions are often lumped together as "Is Docker logged in?":

1. **Authentication:** The registry/identity service verifies who you are, via a browser session, token, or valid credentials.
2. **Authorization:** Is that account or token allowed to **pull**, **push**, delete artifacts, or access a specific repository?

```mermaid
sequenceDiagram
    participant C as Docker CLI / daemon
    participant R as Registry
    participant A as Auth service
    C->>R: Request image pull/push
    R-->>C: 401 + WWW-Authenticate (if token needed)
    C->>A: Authenticate and request matching scope
    A-->>C: Token with granted permissions
    C->>R: Perform request with token
    R-->>C: Allow or deny based on permissions
```

In the Registry HTTP API v2 mechanism, a registry may return `401 Unauthorized` with a `WWW-Authenticate` header so the client can obtain a scoped Bearer token, such as `pull` or `push` permission for a repository. Exact flows vary by provider and may include additional authentication steps, identity federation, or organizational policies.

| Status | Possible meaning | What to check |
| --- | --- | --- |
| `docker login` succeeds but `docker push` is denied | Authenticated, but lacks repository write permission | Token permissions, owner/namespace, repository policy |
| Can pull public images but cannot pull private images | Public pulls allow anonymous access; private requires auth and read permission | Registry, repo, pull permission, current credentials |
| Login to registry A succeeds, pull from registry B fails | Two registries use different endpoints/credentials | Host/port name, `credHelpers` configuration |
| Registry returns `401` or `403` | Invalid/expired credential, missing scope, or deny policy | Check logs/messages, permissions, and token status |

**Do not treat "Login Succeeded" as proof that you can push to every repository.** After logging in, test against the exact **registry**, **repository**, and **permissions** you have been granted.

## 3. `docker login`: login methods

Basic command:

```bash
docker login [SERVER]
```

Common options:

| Option | Effect | When to use |
| --- | --- | --- |
| `--username` / `-u` | Explicitly specify the username/identity required by the registry | Non-browser login flows |
| `--password-stdin` | Read password or access token from **stdin** | Automation, avoiding secrets on the command line |
| `--password` / `-p` | Pass secret via command argument | **Not recommended** due to leak risk in shell history/process list/logs |

### 3.1. Docker Hub: browser-based sign-in

For Docker Hub, `docker login` on modern CLIs **uses a device-code flow by default if `--username` is omitted**:

```bash
docker login
```

The CLI displays a verification URL and a one-time code. You open the official URL provided by the CLI, sign in to your Docker account, and approve the code. **Do not enter the verification code on unfamiliar websites, and never share the code with anyone requesting it via chat or email.**

When using `docker login -u ACCOUNT_NAME`, the CLI switches to prompting for the secret in the terminal; the account can use a **Personal Access Token (PAT)** instead of a password. 2FA/SSO policies may require a token for this login method.

### 3.2. Interactive login with username and token

```bash
# Log in to Docker Hub, CLI prompts interactively for secret:
docker login --username YOUR_DOCKER_ID

# Log in to a private registry, CLI prompts for secret:
docker login registry.example.com --username YOUR_REGISTRY_USER
```

When the CLI displays `Password:`, enter a **token or password accepted by the provider**. For Docker Hub, use an appropriate PAT instead of your account password for tasks needing CLI credentials.

**Do not copy tokens into a Dockerfile, commit them to Git, or paste real tokens into documentation examples.** A login secret carries the same sensitivity as a password within the scope of its granted permissions.

### 3.3. Private registry on a non-default port

```bash
docker login registry.internal.example:5000
```

The address `registry.internal.example:5000` is a different registry endpoint from `registry.internal.example` for credential resolution. When pulling/pushing images, the reference must also use the exact host/port:

```bash
# Illustrative example; run only when the registry/repository actually exists:
docker pull registry.internal.example:5000/team/api:1.0
```

Docker prefers transmitting data over **HTTPS/TLS** with properly configured registries. If a registry uses an internal CA, install the trusted CA per platform documentation rather than disabling TLS checks just to make login succeed.

## 4. Providing secrets safely with `--password-stdin`

For CI, headless machines without a browser, or scripts requiring non-interactive authentication, Docker supports `--password-stdin`:

```bash
# REGISTRY_USER and REGISTRY_TOKEN must be pre-supplied via
# a secret manager/CI secrets; do not hardcode tokens in scripts.
test -n "$REGISTRY_USER"
test -n "$REGISTRY_TOKEN"

printf '%s' "$REGISTRY_TOKEN" \
  | docker login registry.example.com \
      --username "$REGISTRY_USER" \
      --password-stdin
```

Here:

- `printf` passes the token value via **stdin**, avoiding passing the token as an argument to `docker login`.
- `--username` specifies the identity accepted by the registry (which could be a Docker Hub username, robot/service account name, or provider-defined identifier).
- The secret still exists wherever CI stores/injects the variable and in process memory; **stdin does not replace root secret management**.
- Do not enable `set -x`/shell tracing or dump the entire environment when executing this step.

**Do not use commands like this:**

```bash
# NOT RECOMMENDED: token can leak in history/process args/logs.
docker login registry.example.com \
  --username YOUR_USER \
  --password YOUR_SECRET
```

In the anti-pattern above, `YOUR_SECRET` is a **placeholder**, not a string to use. On supported systems, you can replace part of the token retrieval step with a secret store or registry-specific short-lived credentials.

### Why is "echo token" not the best choice?

`echo` handles escapes and newlines differently across shells and environments. `printf '%s'` clearly expresses passing the exact secret string without appending a newline. More importantly, **never place the literal token in shell code**. A command like `printf 'real-token' | docker login ...` can still be saved in shell history.

### Windows Terminal and PowerShell

In PowerShell, the simplest and lowest-risk interactive approach is:

```powershell
docker login --username YOUR_DOCKER_ID
docker login registry.example.com --username YOUR_REGISTRY_USER
```

The CLI prompts for the credential; you enter the token at the prompt without putting it in the command. When automating in PowerShell, account for how pipelines pass strings, encoding, and the runner's secret handling. Prefer CI-supported login actions or a stdin token-passing mechanism tested on your PowerShell and Docker CLI versions; avoid printing tokens to the terminal or passing them via `-p`.

## 5. Where does Docker store login credentials?

The Docker CLI keeps configuration in a user directory, commonly:

| CLI environment | Common configuration location |
| --- | --- |
| Linux | `$HOME/.docker/config.json` |
| macOS | `$HOME/.docker/config.json` |
| Windows | `%USERPROFILE%\.docker\config.json` |
| With `DOCKER_CONFIG` or `docker --config PATH` | `config.json` inside the specified directory |

**Docker CLI configuration** and **Docker daemon configuration** are not the same thing. `~/.docker/config.json` is client-side configuration, distinct from `/etc/docker/daemon.json` or Docker Engine configuration. When debugging, do not confuse where CLI credentials live with registry mirror, TLS, or daemon settings.

### 5.1. The `auths` field

If an **appropriate credential store/helper is not used**, Docker may write credentials into `auths` in `config.json` as **Base64**:

```json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-of-username-colon-secret>"
    }
  }
}
```

This is an **illustrative structure, not valid credentials**. Base64 is **representation encoding**, not security encryption: anyone with the config file can decode it and recover the login data. Therefore:

- Never commit `config.json` to Git, even in private repositories.
- Never paste raw `config.json` into issues, chats, ticket systems, or CI logs.
- Never store backups of `config.json` in unprotected locations.
- Never grant read permissions on the config directory to unnecessary users.

When using a credential helper, the `auths` section may contain only the registry key or entries without secrets. **Do not assume "no auth in JSON" means you are logged out.**

### 5.2. `credsStore`: default credential store

The Docker CLI can store secrets in an **external credential store**, typically the OS keychain or an equivalent program. Docker Desktop normally integrates this mechanism out of the box.

Example configuration:

```json
{
  "credsStore": "osxkeychain"
}
```

With value `osxkeychain`, the CLI looks for a helper named `docker-credential-osxkeychain` on `PATH`. Common Docker-supported helpers include:

| Platform | Common helper | Dependency |
| --- | --- | --- |
| macOS | `osxkeychain` | macOS Keychain and corresponding helper |
| Windows | `wincred` | Windows Credential Manager and helper |
| Linux | `pass` | Configured Password Store/`pass` |
| Linux | `secretservice` | D-Bus Secret Service and helper |

The helper name is simply an **executable suffix**, not a registry name or password string. A `credsStore` configuration only works when the helper actually exists, is executable, and the secret store is properly initialized. On Linux without an available helper, the Docker CLI may fall back to Base64 storage in `config.json`.

**Do not overwrite Docker Desktop's `credsStore` configuration with an arbitrary example.** Inspect your current configuration, verify available helpers, and follow platform setup guidelines.

### 5.3. `credHelpers`: per-registry helpers

A team might use the OS keychain for Docker Hub and a separate credential helper for an enterprise registry:

```json
{
  "credsStore": "osxkeychain",
  "credHelpers": {
    "registry.example.com": "pass",
    "registry.internal.example:5000": "secretservice"
  }
}
```

In this example:

- `credsStore` is the **default** for registries not specifically listed.
- `credHelpers` maps **registry host[/port] → helper suffix**.
- For a registry listed in `credHelpers`, that specified helper **takes precedence** over the default store and corresponding `auths` entries.

This is a configuration pattern, **not a file to copy verbatim**. A macOS machine might not have `pass` or `secretservice` installed; examples must be adapted to your OS and actually available helpers.

## 6. Is a credential helper just an encrypted file?

No. A credential helper is a **program** that communicates with the Docker CLI over a simple protocol. Docker invokes `docker-credential-<suffix>` to store, retrieve, or delete secrets:

| Helper operation | Meaning |
| --- | --- |
| `store` | Save credentials for a registry |
| `get` | Retrieve credentials when the CLI needs to authenticate |
| `erase` | Remove stored credentials for a registry |

The helper receives and returns data via stdin/stdout per the protocol specification. A helper may use a keychain, enterprise secret vault, or custom mechanism. Therefore:

1. **Do not write fake helpers** just to make Docker login succeed; helpers handle real tokens.
2. Only install helpers from trusted sources and review update policies.
3. Do not print `get` output to the console or logs to check "whether a token exists."
4. If a helper is missing, errors may surface during `login`, `pull`, or `logout`, whenever the CLI needs to access the helper.

A credential helper only solves **local storage and retrieval of secrets**. It **does not decide repository permissions** and cannot turn a revoked token into a valid one.

## 7. `docker logout`: removes local login, does not revoke tokens

Syntax:

```bash
# Log out from a specified registry:
docker logout registry.example.com
docker logout registry.example.com:5000

# Log out from the default registry per CLI/daemon config:
docker logout
```

`docker logout` tells the Docker CLI to **remove credentials associated with the registry** from whatever storage mechanism the CLI uses, such as `auths` or a credential helper. With `credsStore`/`credHelpers`, it calls the helper to erase the matching entry.

Things **`docker logout` does NOT do**:

- It does not change your Docker Hub account password.
- It does not revoke or delete a **Personal Access Token / Organization Access Token** at the provider.
- It does not delete images already pulled locally or images already pushed to the registry.
- It does not invalidate sessions/tokens copied to other machines.
- It does not guarantee removing secrets from logs, shell history, backups, or other CI systems.

For example, if a token is leaked in a public repository, **running `docker logout` on your laptop is not enough**. You must revoke or disable the token at the identity provider/registry, assess unauthorized access, and issue new credentials as needed.

### Login and logout must match registry and config

If you logged in to `registry.example.com:5000`, running `docker logout registry.example.com` will not necessarily delete the entry for **port `5000`**. Similarly, if multiple `DOCKER_CONFIG` directories or helpers are used, verify whether the client is using the **right profile and registry**.

Avoid running a bulk `docker logout` loop on a shared machine just for a lab; it may disrupt other active sessions. In CI, use a **job-specific profile** and only clear credentials created by that job.

## 8. Lab 1 — Interactive login with a temporary configuration

This lab uses Docker Hub or a real registry you **have permission to access**. No image push or repository modification is needed. Learners need Docker CLI, Internet access, and a valid account/credential for the login portion; if you don't have an account, you can read the operations and inspect the structure without entering a secret.

### Step 1. Check the Docker CLI context

```bash
docker context show
docker version
```

The context identifies which Docker daemon the CLI connects to. **Registry credentials belong to client-side configuration**, not attached directly to a container. Another Docker daemon may still need the same registry credentials if the client sends pull/push operations through that context. When creating a new `--config` directory in the next step, the **default context may change**; re-check the context in the new profile if you use a remote daemon.

### Step 2. Create a separate config directory for the lab

In Bash:

```bash
LAB_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$LAB_DOCKER_CONFIG"
echo "Created a separate Docker CLI profile for the lab"
```

**Do not print config file contents or credentials.** `LAB_DOCKER_CONFIG` only isolates the lab's **CLI configuration file**. If Docker still uses the default OS helper/keychain, credentials may be stored in the **user's shared store**, not completely isolated solely because of a separate config directory.

### Step 3. Log in using that profile

```bash
docker --config "$LAB_DOCKER_CONFIG" login

# Check which context this CLI profile will use:
docker --config "$LAB_DOCKER_CONFIG" context show
```

Follow the authentication flow prompted by the CLI. For Docker Hub, this may be the **device-code flow**. On success, the CLI prints a message like `Login Succeeded`.

**Only perform this lab on an authorized account or environment.** If using a work machine holding important credentials in the keychain, do not proceed with the logout step for that same registry until you understand shared helper behavior.

### Step 4. Try pulling an image

```bash
docker --config "$LAB_DOCKER_CONFIG" pull alpine:3.23
```

`alpine:3.23` is **public**, so pulling it successfully **does not prove your credentials have read access to private repositories**; an anonymous pull can succeed too. To verify actual permissions, choose a **test private repository you own** and run a controlled pull without putting internal names or secrets into public docs or logs.

### Step 5. Controlled logout

```bash
# Only run if the profile/credentials used in the lab
# do not affect important shared logins.
docker --config "$LAB_DOCKER_CONFIG" logout
```

Afterward, when the profile is no longer needed, delete **only the lab's config file and temporary directory**. In Bash, after confirming `LAB_DOCKER_CONFIG` still points to the directory created by `mktemp`:

```bash
# Run only if the path is the temporary directory you just created.
test -n "$LAB_DOCKER_CONFIG"
printf 'Lab config dir: %s\n' "$LAB_DOCKER_CONFIG"
rm -f -- "$LAB_DOCKER_CONFIG/config.json"
rmdir -- "$LAB_DOCKER_CONFIG"
unset LAB_DOCKER_CONFIG
```

`rmdir` only removes an **empty** directory; if a helper or the CLI created extra files, the command fails instead of recursively deleting. In that case, check the contents/access scope in your private environment before cleaning up per procedure. Do not use `rm -rf` on unverified paths or directories used by other processes.

## 9. Lab 2 — CI login with tokens, temporary profiles, and cleanup

In CI, usually no human is available to open a browser, and runners may be recreated continuously. The goal is **never storing tokens in source code, images, shell history, or logs**, and leaving no credentials behind after the job ends.

A typical Bash structure:

```bash
#!/usr/bin/env bash
set -euo pipefail

# CI must pre-supply both variables from a protected secret manager.
# Never write real values in the repository.
test -n "$REGISTRY_USER"
test -n "$REGISTRY_TOKEN"

JOB_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$JOB_DOCKER_CONFIG"

cleanup() {
  # Log out only for this job's registry and profile.
  DOCKER_CONFIG="$JOB_DOCKER_CONFIG" \
    docker logout registry.example.com >/dev/null 2>&1 || true

  # Delete only when it matches the initialized temp directory, avoiding empty vars.
  if test -n "$JOB_DOCKER_CONFIG" && test -d "$JOB_DOCKER_CONFIG"; then
    rm -rf -- "$JOB_DOCKER_CONFIG"
  fi
}
trap cleanup EXIT

export DOCKER_CONFIG="$JOB_DOCKER_CONFIG"
printf '%s' "$REGISTRY_TOKEN" \
  | docker login registry.example.com \
      --username "$REGISTRY_USER" \
      --password-stdin

# Read only images you have permission for, for example:
docker pull registry.example.com/team/api:1.0
```

**This is a lab template, not a copy-paste production script.** When applying it in practice:

- Use **isolated runners**, a CI-managed secret manager, and minimally scoped tokens.
- An appropriate credential helper may be needed; a separate `DOCKER_CONFIG` **does not guarantee** credentials aren't stored in a shared OS keychain if a helper is automatically used.
- Where possible, prefer **short-lived identity tokens / OIDC** or native CI registry login mechanisms over long-lived tokens.
- Cleanup must run even when the job fails; if the runner container/VM is killed abruptly, also rely on ephemeral environment destruction.
- Do not use `set -x`, do not print the full environment, and do not upload the config directory as a CI artifact.
- Only test pull or push on an authorized test namespace; `push` modifies registry data and requires its own release policy.

### Limitations of storing tokens in environment variables

Environment variables in CI are convenient but not an "absolute vault": processes with the same privileges, crash dumps, debuggers, or misconfigured logging features can expose them. Prefer secret file descriptors / CI integrations or short-lived tokens when available; harden runners and access-granting workflows.

## 10. Docker Hub PAT, OAT, and identities for automation

With Docker Hub, different authentication methods serve different needs:

| Method | Belongs to whom? | Typically suited for | Limitations to remember |
| --- | --- | --- | --- |
| **Device-code/browser sign-in** | User session | Developer workstations with human interaction | Unsuitable for non-interactive jobs |
| **Personal Access Token (PAT)** | Individual account | CLI or automation running on behalf of that person | Inherits account permissions; requires personal lifecycle management |
| **Organization Access Token (OAT)** | Organization | Organization-owned automation | Depends on features, plan, and supported scopes |
| **OIDC/federated identity** | Workload/CI identity | Pipelines supporting short-lived token exchange | Depends on integration and organization/provider policies |
| **Other registry robot/service accounts** | Service/unit | CI or deployment systems | Permission model and username format vary by provider |

Docker Hub PATs and OATs can be created, modified, disabled, or revoked via Docker Hub's token management. Depending on the registry's scope and service plan, **an OAT can be restricted to specific repositories/scopes** and keep jobs independent of an employee leaving. OATs do not replace PATs for every Docker Desktop feature.

Do not claim "every Docker Hub PAT is scoped to one repository," as active scope policies differ by token type. Check the **effective permissions of the specific token** rather than guessing from its name.

### Principles for choosing tokens

1. **Dev laptop:** use device-code flow / appropriate credential helper when possible; use a PAT if CLI policy requires.
2. **Pull-only CI:** token has **read** access only to the exact required repositories.
3. **CI push:** separate push credentials from production pull credentials; grant write access only where needed.
4. **Production deploy:** prefer workload/deploy identities with minimal scope, appropriate lifetime, and rotation.
5. **Organization:** prefer organization-owned credentials or federated workload identity when supported; avoid relying on an individual's PAT for multi-year jobs.

Tokens should have a **purpose description, owner, expiration date or review schedule, scope, and revocation procedure**. A non-expiring PAT with broad write permissions is a risk point to evaluate, even when `docker login` succeeds.

## 11. Credentials during build, push, and deploy

### 11.1. `docker pull` and `docker push`

```bash
docker login registry.example.com

# Pull an existing image (requires read permission for private repos):
docker pull registry.example.com/team/api:1.0

# Push only with write permission and intended artifact/tag:
docker push registry.example.com/team/api:1.0
```

`push` only works if the local image has been built/tagged accordingly and the account has permission. **Do not run sample push commands** against production repositories unless it is an authorized release operation. A successful login does not verify the security or provenance of the pushed image.

### 11.2. Buildx and registries

```bash
# Command pattern for an authorized release pipeline with push access:
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
```

Buildx uses registry authentication information appropriate to its client/builder and runtime environment. With remote builders or complex CI setups, **verify that credentials are forwarded and used in the right place**, while avoiding putting tokens in the Dockerfile.

**A registry login is not a build secret.** If a Dockerfile needs a token to install private dependencies from npm/PyPI/Git, use BuildKit `RUN --mount=type=secret` or `type=ssh` as appropriate. Do not use `ARG TOKEN=...` to inject secrets directly into Dockerfile layers/history.

### 11.3. Compose

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

With a private registry, the commands:

```bash
docker compose pull
docker compose up -d
```

require an appropriate authentication method to fetch the image, depending on the client/daemon and runtime environment. Compose **does not automatically grant access to a private registry**; `docker login` or platform integration must be configured beforehand.

### 11.4. Kubernetes

Kubernetes does not automatically read credentials from `~/.docker/config.json` on your development machine. Kubernetes environments typically need **`imagePullSecrets`**, node/workload identities, or an appropriate credential provider integration.

**Do not copy your entire personal `config.json`**, especially one containing tokens for multiple registries, into a cluster Secret unnecessarily. Scope permissions to the right namespace and repository, using centrally managed secrets, rotation, and audit per platform policy.

## 12. Preventing credential leaks

| Risk | Common mistake | Proper practice |
| --- | --- | --- |
| Token leaked via command history | `docker login -p SECRET` | Use interactive prompt or `--password-stdin` |
| Token in Git | Committing `config.json`, `.env`, or `.npmrc` | Ignore secrets, scan repositories, remediate leaked history |
| Weak local token storage | Base64 in `auths` in `config.json` | Use OS keychain / credential helper |
| Docker config data leaking into CI artifacts | Archiving the entire home directory | Isolate `DOCKER_CONFIG`, never upload credentials |
| Overprivileged CI | Personal PAT with push access across many repos | Dedicated credentials, least privilege, rotation |
| Token baked into image | `COPY`/`ARG`/`ENV` injecting secrets at build time | BuildKit secrets or runtime secret manager |
| Untrusted registry TLS | Quickly enabling insecure registry to bypass x509 | Configure valid CA, verify hostname/certificate |
| Leaked token remains active | Running only `docker logout` | Revoke token at provider, issue new one, audit access |
| Credentials shared across jobs | Persistent runner, single Docker CLI profile | Isolated runners, separate profiles, manage helpers and cleanup |
| Confusing registry host/port | Logging in to `registry:443`, pulling `registry:5000` | Standardize image references and registry endpoints |

### Rules for Git and logs

For repositories containing Docker applications, maintain proper ignore rules for secret files **actually used in the project**. However, `.gitignore` and `.dockerignore` only reduce risk; they **do not protect** secrets already committed or baked into earlier image layers.

If credentials are discovered in logs or Git:

1. **Revoke/disable the token at the registry/identity provider** immediately as permitted by incident response procedures.
2. Create a new credential, replace it in CI/vault, and verify least privilege.
3. Assess everywhere the token appeared: Git history, CI logs, artifacts, Docker images/layers, backup files.
4. Review audit/access logs, image tags/digests, and potential unauthorized artifact pushes.
5. Clean up exposed locations per policy, but **do not treat deleting the file in a new commit as sufficient** once a token has been exposed.

**Never print tokens or credential store contents to "prove exposure."** Use metadata, token ID/description, and audit events where supported.

## 13. Diagnosing `unauthorized`, `denied`, and helper errors

When login or pull/push fails, avoid manually retrying various passwords/tokens repeatedly. Check systematically:

1. **Identify the endpoint:** host, port, whether Docker Hub or another registry is targeted, and whether the image reference is accurate.
2. **Identify how the CLI selects credentials:** `DOCKER_CONFIG`, `--config`, `credsStore`, `credHelpers`, helpers on `PATH`.
3. **Verify identity and token:** active status, exact username, right token type, whether revoked/expired.
4. **Verify permissions:** does the repository exist, and does the token have the right `pull`/`push` scope?
5. **Check TLS/proxy/SSO:** any CA, proxy, hostname, or organization policy errors?
6. **Check build/deploy environment:** using the right Docker context/profile/runner? Do Buildx/Kubernetes have separate credential integrations?

| Message/symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `unauthorized: incorrect username or password` | Wrong username/token, expired token, or incompatible token type | Verify identity and generate a new token if needed; never log secrets |
| `denied: requested access to the resource is denied` | Authenticated, but lacking repository permission or wrong repo name | Check namespace, owner, permissions/scopes, and policies |
| Login succeeds, push gets `denied` | Credential only has read permission | Grant write permission to the exact repo only for authorized push jobs |
| `error getting credentials` | Credential helper missing, failing, or secret store inactive | Check `credsStore`/`credHelpers`, helper on `PATH`, and keychain setup |
| `exec: "docker-credential-xxx": executable file not found` | Helper suffix configured, but binary not installed or not on `PATH` | Install/configure the proper helper; do not blindly edit files containing secrets |
| `x509: certificate signed by unknown authority` | Registry/proxy CA is untrusted | Install valid CA/chain for client/daemon per instructions |
| `server gave HTTP response to HTTPS client` | Registry/TLS or proxy endpoint mismatch | Fix TLS/endpoint config; do not hastily enable insecure |
| `no basic auth credentials` | Client/builder could not retrieve needed credentials | Check CLI profile, helper, and credential forwarding |
| Anonymous pull succeeds, private pull fails | Public repo needs no auth | Test an authorized private repo and verify scope |
| Logout succeeds, token still works elsewhere | Logout only removes the local credential copy | Revoke the token at the provider to block access |
| Local CI succeeds, runner fails | Secret not injected, wrong registry, missing helper, different profile | Inspect CI/runner config and metadata without printing tokens |
| Docker Hub login requests browser in CI | Device-code flow unsuitable for automation | Use appropriate token/short-lived identity and `--password-stdin` |

### Inspecting config without printing secrets

You can check which CLI config directory is active by inspecting environment variables/`--config` in an appropriate environment. When checking the file, **only view configuration key names** in a trusted environment; never run `cat ~/.docker/config.json` and paste the full output into a ticket.

If `jq` is available and you have permission to inspect the config file:

```bash
# Display only top-level key names, without printing auth/token values:
jq -r 'keys[]' "$HOME/.docker/config.json"
```

This example is for the default CLI file on Linux/macOS; if `DOCKER_CONFIG` is overridden, target the right file. If `jq` is absent, use a JSON reader compliant with your environment's security rules.

**Never run credential helper `get` commands to print secrets for debugging.** Helper presence and executability should be verified via configuration, executable path, or appropriate telemetry without extracting secrets out of the vault.

## 14. Self-check questions and scenarios

**Q1.** Why does `docker login` take a registry name rather than the full `registry.example.com/team/api:1.0`?

**Q2.** How can logging in to Docker Hub with `docker login` vs `docker login -u alice` differ?

**Q3.** Why is `docker login -u alice -p MY_SECRET` a risky practice?

**Q4.** What risk does `--password-stdin` address? Does it protect the secret against all forms of leakage?

**Q5.** If `auths` contains a Base64-encoded `auth` field, can that be considered securely encrypted data?

**Q6.** How do `credsStore` and `credHelpers` differ? When both exist, which helper is chosen for a registry with a specific `credHelpers` entry?

**Q7.** A job succeeded at `docker login`, yet `docker push` gets `denied`. Identify at least three things to inspect.

**Q8.** Does `docker logout` invalidate a token leaked in Git history? What must be done?

**Q9.** CI has a dedicated registry secret. Why should you not put the token into a Dockerfile `ARG` for quick builds?

**Q10.** A Dockerfile uses a private image in `FROM`. To whom must the image registry token be supplied? How does it differ from a token that `RUN npm ci` might need?

**Q11.** Why does a successful `docker pull alpine:3.23` fail to prove you have access to private repositories?

**Q12.** An internal registry uses a certificate issued by a corporate CA. Docker reports `x509: certificate signed by unknown authority`. What is the reasonable fix?

**Q13.** Why might isolating `DOCKER_CONFIG` for a CI job still fail to completely isolate secrets if the default helper uses a shared OS keychain?

**Q14.** State an appropriate identity setup for three cases: developer laptop, CI pushing images, and production pulling images only.

### Suggested answers

1. Login authenticates to the **registry endpoint**; repository/tag are used during pull/push and repository authorization.
2. Without `-u`, Docker Hub commonly uses the **device-code/browser flow**; with `-u`, the CLI uses the username and prompts for a secret/token.
3. The secret is a command-line argument and can leak via shell history, process listings, or logs.
4. It passes the secret via stdin instead of a command-line argument; you still need to protect variables, secret managers, runtime, and logs.
5. **No.** Base64 is trivially decoded; use a credential store/helper and restrict file permissions.
6. `credsStore` is the default helper; `credHelpers` specifies per-registry helpers and **takes precedence** for those registries.
7. Repository/namespace name, token `push` permission, token status, registry hostname/port, and which user/CI profile is actually active.
8. No. You must **revoke/disable the token at the provider**, issue a new one, audit logs, and remediate the leak.
9. Build args or layers/history can leak secrets; use separate registry auth for pull/push and BuildKit secret mounts for private packages in `RUN`.
10. Credentials for accessing the **registry image** must be available to the client/builder when resolving/pulling `FROM`. An npm token in `RUN` is a **package registry secret**, so pass it via BuildKit `type=secret`/`ssh` as appropriate.
11. Because public images can be pulled **anonymously**; verify against an authorized private repo or inspect effective policies/authorization.
12. Install/trust the CA properly for the Docker daemon/client and verify hostname/TLS chain; do not casually disable HTTPS protection.
13. Temporary config isolates CLI files, but a credential helper using a **shared OS store** can share entries across profiles; verify helper and runner isolation.
14. Laptop: browser login/PAT + keychain. CI push: org/workload credential with minimal push permissions or OIDC. Production pull: read-only identity scoped to exact repositories, rotatable.

## Official references

- [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): device-code flow, `--username`, `--password-stdin`, credential stores, and helpers.
- [Docker CLI — docker logout](https://docs.docker.com/reference/cli/docker/logout/): logging out of a registry.
- [Docker CLI configuration](https://docs.docker.com/reference/cli/docker/): `config.json`, `DOCKER_CONFIG`, `credsStore`, and `credHelpers`.
- [Docker Hub — Access tokens](https://docs.docker.com/security/access-tokens/): PAT, OAT, OIDC, and choosing token types per workload.
- [Docker Hub — Personal access tokens](https://docs.docker.com/security/access-tokens/personal-access-tokens/): creating, modifying, disabling, and revoking PATs.
- [Docker Hub — Organization access tokens](https://docs.docker.com/security/access-tokens/organization-access-tokens/): permission principles and OAT lifecycle.
- [Docker Registry authentication](https://docs.docker.com/reference/api/registry/auth/): `401`, `WWW-Authenticate`, Bearer tokens, and scopes.
- [Docker Build — Secrets](https://docs.docker.com/build/building/secrets/): supplying secrets to build commands without embedding them in images.
- [Docker Engine — Verify repository client certificate](https://docs.docker.com/engine/security/certificates/): CA trust and certificate mechanisms for private registries.

**Key takeaway:** `docker login` establishes registry authentication; **it does not grant repository authorization**. When working interactively, prefer browser flow/PATs and credential helpers; in automation, use minimally scoped tokens or short-lived identities and pass secrets via `--password-stdin`. `docker logout` only clears credentials **on the client side**; upon exposure, **revoke the token at the provider**, audit access, and rotate credentials.
