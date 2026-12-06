# Registry Login and Credential Management with Credential Stores

To pull private images or push images to a registry, the Docker CLI needs credentials appropriate for that registry. The **docker login** command establishes an authenticated session and saves login information according to the Docker CLI configuration. A credential store or credential helper stores tokens in the operating system's secret vault rather than leaving sensitive information in Docker configuration files. Managing credentials properly prevents password exposure, enforces least-privilege access, and maintains secure build, pull, and push workflows.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on registry login, how Docker stores credentials, configuring credential stores/helpers, handling multiple registries, and applying secure authentication practices on both developer workstations and CI/CD.

## 1. What Is Registry Authentication For?

A container registry is a service that stores and distributes images. Registries can be public or require authentication. When accessing private repositories, the client must prove its identity and hold permissions matching the requested operation.

Operations that commonly require credentials:

- **Pull:** downloading image manifests and layers from a registry.
- **Push:** uploading new manifests and layers to a repository.
- **Inspecting private repositories:** reading metadata or manifests according to granted permissions.
- **Building from private base images:** the builder must authenticate to fetch the base image.
- **Building and pushing images:** the build workflow needs read access to input images and write access for the output image.

Logging into a registry is not equivalent to logging into the Docker Engine, the host machine, or an application running inside a container. Credentials are used for corresponding registry requests made by the Docker CLI and tools integrating with that authentication configuration.

Authentication permissions are usually scoped by registry, repository, and action. A token with only pull access cannot necessarily push. A successful login proves the credentials were accepted at that moment; it does not guarantee the account has permissions on every repository.

## 2. Logging In to a Registry with `docker login`

Basic syntax:

~~~bash
docker login [OPTIONS] [SERVER]
~~~

Log in to Docker Hub:

~~~bash
docker login
~~~

Log in to a private registry:

~~~bash
docker login registry.example.com
~~~

If the registry runs on a custom port, include both hostname and port:

~~~bash
docker login registry.example.com:5000
~~~

The `SERVER` argument is the registry address, not a repository path or a full URL containing `/v2/`. For example, **registry.example.com:5000** is a valid address; **registry.example.com/team/app** is a repository/image name, not a server argument to pass to `docker login`.

After authenticating successfully, Docker stores credentials or tokens according to its configured mechanism. Subsequent pull and push commands can then use the stored credentials:

~~~bash
docker pull registry.example.com/team/api:1.2
docker push registry.example.com/team/api:1.2
~~~

The account must have corresponding permissions on the **team/api** repository. Registries can enforce permissions at the project, namespace, or repository level.

## 3. Using Access Tokens and `--password-stdin`

In automated environments, use an access token or personal access token (PAT) with least-privilege scope instead of a primary account password. For registries supporting tokens, create dedicated tokens for pull or push purposes, set an expiration, and revoke them when no longer needed.

Docker supports **--password-stdin** to read a password/token from standard input:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

This example assumes **REGISTRY_TOKEN** and **REGISTRY_USER** are supplied securely by the execution environment. Do not hardcode token values directly in Dockerfiles, committed scripts, command-line arguments, or CI logs.

Avoid passing secrets via command-line flags:

~~~bash
docker login registry.example.com \
  --username my-user \
  --password my-secret-token
~~~

Passing secrets via flags can expose them in shell history, process listings, or tool logs. **--password-stdin** reduces command-line exposure and avoids interactive prompts in pipelines.

With Docker Hub, some login flows may use a username and token, or browser-based authentication depending on CLI version and configuration. Follow the token guidelines of your registry provider.

## 4. Where Does Docker Store Credentials?

The Docker CLI uses a user configuration directory. On common operating systems, the default configuration file is typically located at:

| Operating System | Typical Path |
|---|---|
| Linux | **~/.docker/config.json** |
| macOS | **~/.docker/config.json** |
| Windows | **%USERPROFILE%\\.docker\\config.json** |

You can override the configuration directory using the **DOCKER_CONFIG** environment variable or the Docker CLI **--config** flag. When running under a different OS user account, the configuration directory may also differ.

Example checking the configuration directory location on Linux/macOS:

~~~bash
if [ -n "$DOCKER_CONFIG" ]; then
  printf '%s\n' "$DOCKER_CONFIG"
else
  printf '%s\n' "$HOME/.docker"
fi
~~~

On Windows PowerShell:

~~~powershell
if ($env:DOCKER_CONFIG) {
    $env:DOCKER_CONFIG
} else {
    Join-Path $env:USERPROFILE ".docker"
}
~~~

Credentials belong to the configuration of the user running the Docker CLI. If you log in as a regular user and then run another command via **sudo**, the CLI may read root's configuration instead of the regular user's configuration. Thus, a situation where **docker login** succeeds but **sudo docker pull** reports unauthenticated can happen because the two commands use two different configuration sets.

Do not share your raw `config.json` file with others without inspecting its contents and checking which credential storage mechanism is active.

## 5. The `auths` Structure in `config.json`

Without an appropriate credential helper, Docker may store authentication data in the **auths** section of `config.json`. Illustrative structure:

~~~json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-encoded-credential>"
    }
  }
}
~~~

The **auth** value is usually a Base64-encoded string of username and password/token. Base64 is merely a data encoding format, not cryptographic encryption. Anyone with read access to the file can decode that value to retrieve the credential.

Therefore:

- Restrict read permissions on `config.json`.
- Never commit this file to source control.
- Never include this file in a build context or image.
- Never attach this file to tickets/logs without stripping sensitive data.
- Prefer an OS credential store/helper whenever possible.

Do not edit the `auth` field manually. Use **docker login** and **docker logout** so Docker manages authentication state in the expected format.

## 6. Credential Stores and Credential Helpers

Docker supports two credential storage mechanisms:

- **Default credential store:** a helper configured as the storage location for registries in general.
- **Per-registry credential helpers:** choosing a specific helper for individual registries.

A credential helper is an external program invoked by the Docker CLI. Docker calls a program named according to the pattern **docker-credential-<suffix>** to store, retrieve, list, or erase credentials. Helpers typically integrate with the operating system's secret store.

Common helpers:

| Helper suffix | Typical storage backend |
|---|---|
| **osxkeychain** | macOS Keychain |
| **wincred** | Windows Credential Manager |
| **pass** | Linux `pass` password store |
| **secretservice** | Secret Service API on Linux desktop environments |

The helper must be installed and executable in the `PATH` of the user running the Docker CLI. The suffix name in the config omits the **docker-credential-** prefix.

When a helper is active, the Docker CLI stores credentials in the OS secure vault and keeps only configuration references in `config.json`. This avoids writing raw secrets into the configuration file.

## 7. Configuring the Default `credsStore`

The **credsStore** field in `config.json` selects the default credential helper:

~~~json
{
  "credsStore": "osxkeychain"
}
~~~

With this configuration, Docker looks for **docker-credential-osxkeychain** in `PATH` and uses that helper for registry credentials unless a registry has a specific helper configured.

Example configuration for Windows:

~~~json
{
  "credsStore": "wincred"
}
~~~

Example for Linux with the `pass` helper installed:

~~~json
{
  "credsStore": "pass"
}
~~~

Configuring a helper without installing the corresponding binary can cause login/pull/push operations to fail because Docker cannot find the executable. On Linux, the **pass** helper may require an initialized password store and an active GPG key environment; the **secretservice** helper requires a running Secret Service daemon in the session.

Docker Desktop usually integrates the credential store of the corresponding OS. When running standalone Docker Engine on Linux, operators may need to install a separate helper and prepare its security backend.

## 8. Configuring Per-Registry `credHelpers`

If you need different helpers for specific registries, configure **credHelpers**:

~~~json
{
  "credsStore": "pass",
  "credHelpers": {
    "registry.example.com": "secretservice",
    "registry.corp.example:5000": "pass"
  }
}
~~~

In this example, Docker uses the designated helper for any registry matching a key in **credHelpers**. Registries without a specific entry fall back to the default helper in **credsStore**.

Registry keys must match the server address used at login, including the port if the registry uses a custom port. Configuring a per-registry helper only selects where credentials are stored; it does not grant permissions or alter tokens.

Do not configure helpers using full repository names. Helpers are selected by registry server, while repository access is determined by the registry based on the credentials.

## 9. What Operations Does a Helper Perform?

The Docker Credential Helper Protocol uses basic operations:

| Helper command | Role |
|---|---|
| **store** | Save credentials |
| **get** | Retrieve credentials for a server |
| **erase** | Delete credentials |
| **list** | List servers with stored credentials |

The Docker CLI invokes the helper via this protocol. Users rarely need to invoke these operations directly; use **docker login**, **docker logout**, and pull/push commands so Docker manages them.

You can check whether the helper executable is in `PATH`:

~~~bash
command -v docker-credential-pass
~~~

On Windows PowerShell:

~~~powershell
Get-Command docker-credential-wincred
~~~

This check only confirms the executable can be found. It does not prove the backend is initialized or that stored credentials are valid.

Avoid running the helper's **get** operation to print credentials to a terminal or log. When troubleshooting, simply confirm the helper is present, verify the config is read, and test login/pull against an allowed repository.

## 10. Logging In, Using Credentials, and Logging Out

A basic workflow with a private registry:

~~~bash
# Log in
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin

# Pull an authorized image
docker pull registry.example.com/team/base:1.0

# Log out of the registry
docker logout registry.example.com
~~~

**docker logout** removes the credentials for the specified registry from whichever storage mechanism Docker is using. If a helper is configured, Docker instructs the helper to erase the credential; otherwise, Docker updates `config.json`.

Logging out of one registry does not automatically log out of all other registries. For a registry on a custom port, pass the exact server address used during login:

~~~bash
docker logout registry.corp.example:5000
~~~

After logging out, pull/push commands targeting private repositories on that registry will require re-authentication. Images already downloaded to the local image store are not deleted on logout.

## 11. Managing Multiple Registries and Accounts

A workstation or pipeline may work with several registries:

~~~bash
docker login registry.example.com
docker login registry.corp.example:5000
docker login ghcr.io
~~~

Docker stores credentials keyed by server address. Independent registries can use different usernames, tokens, and helpers.

When working with multiple accounts on the same registry, the Docker CLI typically holds only one active credential set for that registry in the current configuration. To switch accounts:

1. Log out of the registry.
2. Log back in with the other account or token.
3. Verify pull/push permissions using an appropriate test repository.

If you need complete credential isolation between two projects or two accounts, use two separate Docker config directories via **DOCKER_CONFIG** or **--config**. Each configuration can have its own `config.json` and helper mappings.

Example:

~~~bash
DOCKER_CONFIG="$HOME/.docker-project-a" docker login registry.example.com
DOCKER_CONFIG="$HOME/.docker-project-a" docker pull registry.example.com/team-a/app:1.0
~~~

Create the separate configuration directory beforehand and protect its filesystem permissions just like the default configuration directory.

## 12. Using Credentials Safely in CI/CD

CI/CD needs non-interactive registry authentication. Workflows should fetch tokens from a secret manager or the CI platform's secret vault and pass them via standard input:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login "$REGISTRY_HOST" \
  --username "$REGISTRY_USER" \
  --password-stdin

docker buildx build \
  --tag "$REGISTRY_HOST/team/app:$IMAGE_TAG" \
  --push \
  .

docker logout "$REGISTRY_HOST"
~~~

The environment variables in this example must be injected by the CI secret manager and never printed to logs. Recommended practices:

- Dedicated tokens for pipelines rather than long-lived personal passwords.
- Least-privilege scopes: read-only on repositories when only pulling; write-only to repositories that need pushing.
- Short token lifetimes with a clear rotation/revocation schedule.
- Dedicated runner accounts or workspaces with minimal privileges.
- Log masking for sensitive variables and avoiding shell debug modes that print commands containing secrets.
- A job-specific `DOCKER_CONFIG` directory if runners are reused.
- Logout and clean up workspace credentials upon completion.
- Never save a `config.json` containing auth entries into artifacts, build caches, or source repositories.

If a runner is aborted unexpectedly before the logout step, credentials may remain in the workspace. With ephemeral runners, the system destroys the workspace after the job; with persistent runners, ensure a post-job cleanup mechanism and strict filesystem permissions.

## 13. Registry Credentials with Buildx and BuildKit

When Buildx needs to pull a private base image or push an output image, the Docker CLI uses the credentials in the Docker configuration and forwards the required credentials to the builder via BuildKit's auth session mechanism.

Example:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin

docker buildx build \
  --progress=plain \
  --tag registry.example.com/team/app:1.0 \
  --push \
  .
~~~

Registry credentials grant the client/builder access to registries. They are distinct from **BuildKit secret mounts**:

- Registry credentials allow the client/builder to access registries.
- Secret mounts supply a specific secret to a `RUN` step inside a Dockerfile.
- Do not pass registry tokens via `ARG`, `ENV`, or `COPY` just to grant build commands access.
- If a build step needs access to a private package server or repository, use a secret mount or SSH mount with appropriate scope and lifetime.

Remote builders may maintain their own configuration and cache, though Buildx supports forwarding required authentication info for registry operations over the build session. Never bake credentials into images to solve builder authentication.

## 14. TLS and Private Registries

Docker registries are normally accessed over HTTPS. When logging in to an internal registry, ensure hostname, DNS, and TLS certificates are valid.

If you encounter a certificate error:

~~~text
x509: certificate signed by unknown authority
~~~

Install the organization's CA certificate into the appropriate trust store on the machine running the Docker/registry client per platform instructions, then retry. For Docker Engine, per-registry CA configuration is typically placed under a daemon-managed certificate directory keyed by registry host and port. Exact paths and procedures depend on OS, Docker version, and deployment model.

Do not downgrade a production registry to HTTP or mark it insecure merely to bypass certificate errors. Insecure registry configuration should be restricted to controlled lab environments because it weakens protection for credentials and transferred content.

When logging in, pass the exact hostname and port. If a certificate was issued for **registry.corp.example**, accessing it via IP or an unlisted alias can cause a hostname mismatch error even when the CA is trusted.

## 15. Common Authentication Errors

| Error | Possible cause | Resolution |
|---|---|---|
| **unauthorized: authentication required** | Not logged in, invalid/expired token, or registry expects a different auth method | Log in again and inspect the token |
| **denied: requested access to the resource is denied** | Valid credentials but missing repository/action permissions | Check pull/push scopes and project permissions |
| **no basic auth credentials** | CLI cannot find credentials for the server address | Check login status, `DOCKER_CONFIG`, and registry address |
| **Cannot connect to the Docker daemon** | CLI cannot reach Docker Engine | Check daemon/context; this is not a registry credential error |
| **error getting credentials** | Helper missing, non-executable, or backend not ready | Check `PATH`, helper executable, and OS secret vault |
| **docker-credential helper not found** | `config.json` points to a helper that is not installed or not in `PATH` | Install the helper or fix the helper configuration |
| **x509: certificate signed by unknown authority** | CA not trusted or incomplete certificate chain | Install the CA properly and verify the certificate |
| **server gave HTTP response to HTTPS client** | Registry serves HTTP while client expects HTTPS | Configure TLS on the registry; only use insecure in an isolated lab |
| Pull succeeds but push is denied | Token is read-only or repository disallows writes | Grant minimal push scope and verify repository settings |
| Login succeeds but commands via `sudo` fail | Two users have two different Docker configs | Run under the same user/config or log in within the target context |

When investigating, identify the exact registry server address, repository path, and failing action. Never post tokens or an entire `config.json` to public support channels.

## 16. Credential Rotation and Revocation

Credentials must be managed across their lifecycle:

1. Create a dedicated token or robot/service account for the application/pipeline.
2. Grant only the permissions needed for specific repositories and actions.
3. Store it in a credential store or secret manager.
4. Set an expiration, rotation schedule, and designated owner.
5. Update pipelines or deployment hosts with the new token.
6. Verify pull/push succeeds with the new token.
7. Revoke the old token and log out of environments no longer using it.
8. Review logs and audit events if credential exposure is suspected.

If a token is compromised, revoke it on the registry provider side first. Deleting only the local copy does not invalidate an exposed token. After revocation, update legitimate pipelines and workstations with a replacement token.

A credential store protects local storage on a machine, but it does not replace access governance, token expiration, auditing, or incident response procedures for leaked secrets.

## 17. Credential Store Configuration Checklist

When setting up a Docker environment, confirm:

- The registry server address specifies the exact hostname and port.
- Login uses an access token/PAT or dedicated service account.
- The token only has the scopes required for pull or push.
- **--password-stdin** is used for scripts and CI.
- `config.json` does not store Base64-encoded credentials when a helper can be used.
- **credsStore** points to an installed, executable default helper.
- **credHelpers** specifies the right per-registry helpers when needed.
- The OS account running the Docker CLI uses the intended configuration.
- Pull/push is tested within the granted permission boundaries.
- Logout and credential cleanup run in temporary environments.
- The registry's TLS certificate is trusted.
- Tokens have expirations and a rotation/revocation plan.
- No credentials appear in Dockerfiles, image layers, build arguments, or logs.

## Conclusion

**docker login** establishes registry authentication for pulling or pushing images. Use **--password-stdin** and least-privilege tokens to avoid leaking secrets via the command line. Docker can store credentials in `config.json` or delegate them to credential helpers via **credsStore** and **credHelpers**. Helpers such as `osxkeychain`, `wincred`, `pass`, and `secretservice` integrate with the OS secret vault. In CI/CD, pull tokens from a secret manager, use isolated Docker configs, restrict logging, and log out after jobs finish. When errors arise, inspect the server address, repository permissions, helper setup, user context, and TLS; if a token leaks, revoke it at the registry before issuing a replacement.
