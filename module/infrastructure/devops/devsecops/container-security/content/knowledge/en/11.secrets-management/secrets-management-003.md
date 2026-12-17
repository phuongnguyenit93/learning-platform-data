# Secrets Exposed via Environment Variables, Commands, and Logs

## Learning Objectives and Scope

Within the **Secrets Management** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson examines the pathways by which a secret can **leave its intended storage and enter environment variables, command-line arguments, or logs**. These exposure paths often do not require an attacker to break container isolation: a CI job granted log-reading rights, a debug tool printing the full environment, a Docker/Kubernetes command displaying metadata, or an application accidentally logging an `Authorization` header is enough.

The module covers container security end to end across **image build -> registry distribution -> workload execution -> Linux privilege restriction -> secrets management -> Pod/Kubernetes policies -> monitoring and incident response**. Secrets governance connects all of those layers: build-time tokens, registry push/pull credentials, runtime database passwords, Kubernetes ServiceAccount/workload identities, and release signing keys can all lose their protection if routed into overly broad observability channels.

After this lesson, learners will be able to:

1. Trace the **secret flow from source to process**, listing copy points and who can read env, argv, filesystems, image metadata, container APIs, or logs.
2. Distinguish **secret visibility** across environment variables, CLI arguments, shell history, `ps`/`/proc`, Docker image/container inspect, and Kubernetes PodSpec/Secret without assuming every user can read every source.
3. Explain why `ENV`, `ARG`, `RUN`, shell `set -x`, and CI logging can expose secrets across different build, cache, and log artifacts; use **BuildKit secret mounts** when a build truly requires credentials.
4. Choose among **env injection, file/volume mounts, secret managers, workload identity, or short-lived tokens**, recognizing that each option carries residual risks.
5. Design Docker/Kubernetes configurations that limit secret exposure; compare Secret env injection with Secret volumes, rotation, RBAC, admission, and encryption at rest.
6. Write safe logging rules, redaction, CI gates, and negative tests **that neither print nor copy real secrets**.
7. Respond to secret exposure in logs, commands, or environments through **containment, credential revocation or rotation, impact verification, and recurrence prevention**.

> **Principle:** Secrets should flow from a **trusted source to the exact authorized consumer for the minimum time and scope**; never let them become strings readable from command history, image layers, deployment manifests, CI output, or centralized logs. **Switching from env to files only changes the exposure surface; it does not make a secret completely safe** if the process or an actor with file read permissions is compromised.

## 1. Identifying Secrets, Assets, and Trust Boundaries

### 1.1. What Counts as a Secret in the Container Lifecycle?

A secret is any value whose unauthorized knowledge or use can impact **confidentiality, integrity, or availability**. Examples include database passwords, API keys, bearer tokens, registry push/pull credentials, private keys, signing keys, cloud service credentials, webhook signing secrets, encryption keys, or session cookies.

Not every string in env is a secret. Values such as `LOG_LEVEL=info`, `APP_PORT=8080`, or `API_TOKEN_FILE=/run/secrets/api-token` are usually **configuration**, though paths and endpoints can still constitute sensitive metadata depending on the environment. Conversely, a JWT, OAuth token, or private key remains a secret even if named `CONFIG_VALUE` or `DEBUG_HEADER`.

| Group | Hypothetical Example | What Does Exposure Give an Actor? | Priority Controls |
| --- | --- | --- | --- |
| **Database credential** | `DB_PASSWORD` | Log in per DB account scope; possibly read/modify data | Narrow identity, secret manager, rotation, DB ACL/network policy |
| **Registry credential** | Token for `docker login` | Pull/push/tag/delete artifacts per token scope | Short-lived narrow-scope tokens, CI role separation, registry audit |
| **CI/release token** | Signing/publish key | Forge artifacts or alter pipeline output if permitted | Exclude untrusted PRs, isolate signer, signing/provenance/audit |
| **Kubernetes/cloud token** | ServiceAccount token, workload identity credential | Call APIs per granted RBAC/IAM | Least privilege, restrict mount/identity, expiration, and audit |
| **Application API key** | Token to call payment provider | Call APIs, consume quotas, execute token-authorized actions | Scoped secret delivery, rotation, outbound controls |
| **TLS/private signing key** | PEM file | Impersonate server/client or sign artifacts depending on key type | Access permissions, KMS/HSM where suitable, lifecycle, and revocation |

**Risk scope is determined by the permissions attached to the credential**, not solely by character length or entropy. A read-only token scoped to a test environment that expires in minutes differs significantly from a multi-year production private key. Nevertheless, **test values should also be safely simulated**; never use production tokens in lab exercises.

### 1.2. Source -> Transport -> Consumer -> Copy Locations

```mermaid
flowchart TD
    STORE[Secret manager / CI vault / K8s Secret] --> INJECT{Secret delivery path}
    INJECT --> ENV[Environment variable]
    INJECT --> FILE[Secret file / projected volume]
    INJECT --> ID[Workload identity / short-lived token]
    ENV --> APP[Application process]
    FILE --> APP
    ID --> APP
    APP --> API[Database / registry / service API]
    ENV -.-> PROC[Process environment / inspect / crash dump]
    APP -.-> LOG[Application log / exception / tracing]
    API -.-> LOG
    INJECT -.-> BUILD[Build commands / history / CI output]
    LOG --> OBS[Collector / SIEM / log archive / ticket]
    PROC --> AUDIT[Debug / support / process inspection]
    BUILD --> ART[Image layers / CI artifacts / caches]
```

Dotted lines denote **potential leak paths depending on implementation and effective permissions**, not an assertion that every system copies all secrets everywhere by default. The goal is to verify whether each path exists and who can access it.

### 1.3. Actors to Account For

| Actor and Initial Privileges | Accessible Channels | Conditions Causing Secret Exposure | Limiting Controls |
| --- | --- | --- | --- |
| Developer with CI log read access | Job logs, console output, artifacts | Scripts printing env, xtrace, HTTP headers, error messages | Keep release secrets out of untrusted jobs, log sanitization, RBAC |
| User authorized to manage Docker daemon | Image/container metadata, filesystem, processes | Secrets in `ENV`, `docker run -e`, mounts/volumes | Protect daemon socket/API, scoped secret delivery, account isolation |
| Kubernetes user with `get/list` Pods/Secrets or exec | PodSpec, Secret resources, container processes | Literal env in manifests, Secret API access, debug shells | RBAC/admission/etcd encryption, separate namespaces, restrict exec/debug |
| Actor exploiting RCE in application | Process memory, env, and readable files | Secret present in memory/env/files for API calls | Least-privilege credentials, short TTLs, egress controls, detection/rotation |
| Log platform/operator | Central logs, traces, crash diagnostics | Logger or collector captures unredacted values | Field allowlists, sensitive-data filtering, access/retention policies |
| Malicious dependency or build step | Build environment, shell, network, cache | CI injects secrets into jobs running untrusted code | Build isolation, secret-scoped steps, protected release jobs |

Do not claim that "any host user can read secrets in `/proc/<pid>/environ`": read access depends on **UID, ptrace access checks, procfs mount options, namespaces, LSMs, and kernel policy**. Conversely, never treat environment variables as a dedicated secret vault merely because another unprivileged user cannot read them directly. Actors **with sufficient privileges over the process, Docker daemon, or CI environment** still have legitimate observation paths.

### 1.4. Guiding Threat Statements

**T-SECRET-ENV-01:** An `invoice-api` application receives `PAYMENT_API_TOKEN` via env. An internal debug endpoint, accidentally exposed publicly, dumps all environment variables. An Internet actor reads the token and calls the payment API with the token's **effective permissions**. A rootless runtime or `USER 10001` restricts host privileges, yet **cannot prevent the application itself from leaking values it knows**. Controls: remove the debug endpoint, keep tokens out of env where appropriate, restrict API scope/TTL, enforce authentication/network access, redact, and rotate credentials.

**T-SECRET-CMD-02:** CI runs `client --token <value>` expanded by the shell from a variable. The token string can appear in **process argv** or command logs if `set -x` or runner tracing is enabled. Controls require changing **how the credential is passed**, not merely adjusting Dockerfile file permissions.

**T-SECRET-LOG-03:** Middleware logs all HTTP request headers for debugging, capturing `Authorization: Bearer ...`. Centralized logging has broad read access and long retention; the secret has **crossed the boundary from API memory into the logging system**. Deleting the log entry inside the application later does not remove copies in log backends, caches, exports, or incident tickets.

## 2. Environment Variables: Convenient, Not a Secret Vault

### 2.1. Process Environment Mechanism

In Linux, processes are created with **environment variables** as key/value pairs. Processes read them via APIs such as `getenv`, `os.environ`, or `process.env`; child processes can **inherit the environment** from their parent unless explicitly stripped. The environment was designed for **process configuration**, offering no encryption or per-key access control.

For example, a program given `PAYMENT_API_TOKEN` via env can typically read it from memory. A buggy library, crash dump, debug command, or malicious dependency **running in the same process and privilege context** can read that value. Renaming the variable or setting a non-root `USER` does not make the credential unreadable to the application itself.

### 2.2. Where an Env Value Can Surface

| Location | When It Can Hold the Value | Who Can Read It? | Control Point |
| --- | --- | --- | --- |
| **Process memory** | App received token via env | Process, debugger, or appropriately privileged actor | Credential scope/TTL, limit debugging, memory protections |
| **`/proc/<pid>/environ`** | Linux procfs exposes process environment per kernel semantics | Depends on procfs, UID/ptrace/LSM/namespaces, and permissions | Do not assume `/proc` is always public; do not treat env as a vault |
| **Child process environment** | App spawns a tool inheriting the full env | Child process, crash/trace/child tooling if permitted | Pass only variables the child truly requires |
| **Docker container config** | Container created with `-e KEY=VALUE` or Compose env; metadata stores config | Actors with daemon/API and metadata permissions | Protect daemon socket, avoid literal secrets when alternatives exist |
| **Image config** | Dockerfile declares `ENV KEY=value` | Anyone authorized to read image manifest/config/layers | Never bake secrets into `ENV` or history |
| **Kubernetes PodSpec** | Literal `env.value` or rendered template value in PodSpec | Actors able to read PodSpec, audits/exports if logged | Avoid literal secrets in manifests; use Secret refs or workload identity |
| **CI job environment/logs** | CI injects secret into step and script prints it | Job and log/artifact readers, subject to masking | Secret-scoped jobs, masking, and non-leak testing |

**Important note on `/proc/<pid>/environ`:** this file does not necessarily reflect every runtime change made by an application after startup as learners might expect; it can reflect the process's initial environment block depending on how memory is altered. It is a kernel inspection interface, **not a reliable rotation mechanism**. Avoid reading `/proc/.../environ` of production processes because it can print secrets to terminals/logs; if an inventory is needed, collect **variable names or states** through approved tools without storing values.

### 2.3. `export`, Shell Variables, and Scope

An **unexported shell variable** normally does not pass into child process environments, whereas `export KEY=...` exposes it to children. Still, shell variables can be captured by shell traces, history, core dumps, or script output. Calling `unset KEY` later may remove it from subsequent steps, yet **does not recall copies already written to argv, logs, memory, CI artifacts, or container metadata**.

```bash
# Example containing strictly zero real secrets.
PUBLIC_CONFIG=staging
export APP_PORT=8080

# Print a non-sensitive value to illustrate the two variable scopes.
printf 'port=%s\n' "$APP_PORT"

# NEVER run `env`, `printenv`, `set`, or `export -p` to dump
# the full environment on a host/runner holding production credentials.
```

A process can intentionally filter the environment when spawning subprocesses, constructing an **env allowlist** rather than inheriting everything. This is useful when an application invokes `git`, `curl`, converters, package managers, or untrusted plugins. When a child **must** use a credential, pick a supported channel with dedicated TTL and permissions rather than defaulting to environment inheritance.

### 2.4. Environment Injection and Rotation

Credentials injected into the **environment at container startup** generally persist unchanged in the process until the application explicitly refreshes them or the container is restarted/recreated. Updating a value in a secret manager or Kubernetes Secret **does not automatically update the environment of a running process**. Apps reading env only at startup require a **designed rotation lifecycle**: controlled rollouts/restarts, graceful connection draining, an overlap window for old and new credentials, or workload identity tokens that auto-refresh where supported.

Meanwhile, rotating a credential in a vault does not erase old copies from logs, images, or caches. **Rotation invalidates the old credential once revoked at the authenticating system**, rather than erasing past exposure. Post-incident procedures must still determine who accessed logs/artifacts and what the token could do before revocation.

## 3. Command Lines and Process Arguments: An Often-Overlooked Leak Path

### 3.1. Why `--password=...` and `--token ...` Are Risky

When a program receives a credential as a **CLI argument**, that string can appear in argv visible to processes, runtimes, or monitoring agents (such as process listings, `/proc/<pid>/cmdline`, debug tooling, CI traces, or syscall audits). Access to argv varies across OSes, namespaces, and security policies; do not claim every actor can see it, yet **argv is unsuitable for holding long-lived secrets**.

```bash
# ANTI-PATTERN — HYPOTHETICAL ONLY, never substitute a real token.
payment-client --token 'DEMO_FAKE_TOKEN_NOT_VALID' charge --dry-run

# ANTI-PATTERN — shell expands SECRET_TOKEN into a CLI argument.
# DO NOT EXECUTE with real credentials:
# payment-client --token "$SECRET_TOKEN" charge --dry-run
```

Two distinct risks exist: (1) a value **typed directly** into a shell command can persist in command history or terminal recordings; (2) using a shell variable like `"$SECRET_TOKEN"` may **omit the value from history** if history records only the variable name, yet **after shell expansion** the value still enters child argv and prints when xtrace is enabled. Therefore, "I used a variable instead of a literal" **is insufficient** if the tool still accepts the token via argv.

### 3.2. Safer Alternatives Must Be Supported by the Tool Itself

Prefer one of these channels as supported by the tool:

- **Workload identity / credential helper / OIDC federation:** the app/tool obtains short-lived authorization through a formal auth mechanism, avoiding static secrets in arguments.
- **File descriptor / stdin:** if the CLI supports `--password-stdin`, `--token-file`, `--config-file`, or an equivalent API, pass via a stream or tightly permissioned file per the tool's docs without putting secrets in argv.
- **Secret mount:** mount a read-only file into the exact container/step and pass the **path** (not the secret content) in argv; restrict file readers and avoid logging file contents.
- **Dedicated client library:** the app retrieves credentials and calls APIs directly, avoiding spawning a CLI with tokens on the command line.

Never assume every CLI supports `--password-stdin`; options and semantics **depend on product version**. Even stdin input can leak if shell pipelines or debug logs print **pipe inputs** or if the program echoes data to stderr.

### 3.3. Example With Docker Registry Login

With Docker CLIs supporting `--password-stdin`, a safer alternative to passing `-p <secret>` in argv is:

```bash
# ILLUSTRATIVE ONLY: reads from a secret file provisioned by a secret manager/runner.
# Do not print the file, enable shell xtrace, or use real tokens in a lab.
docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin < /run/secrets/registry-password
```

**Conditions:** `/run/secrets/registry-password` must exist in an **authorized environment**, have restrictive permissions, and contain only the credential for that registry/user. In a CI lab, use a mock registry or a test-scoped token. `docker login` can write to or use a **credential store** in Docker config; `--password-stdin` **only reduces exposure via argv/history**, and does not replace protecting `~/.docker/config.json`/credential helpers, runner logs, Docker API access, or logging out/revoking tokens after the job.

### 3.4. Shell History, `set -x`, and CI Command Echoing

| Leak Source | Common Pitfall | Control |
| --- | --- | --- |
| **Shell history** | Typing `tool --password=actual-value` or `export KEY=literal` in a terminal | Never enter literal secrets; use secret stores, CLI prompts/credential helpers, terminal policies |
| **Shell xtrace (`set -x`)** | Traces expanded commands including argv and some assignments | Disable xtrace in secret-bearing steps; control runner debug logs |
| **CI step logging** | Runners echo commands/scripts, plugins dump env/headers | Isolate secret-scoped steps, apply masking/redaction, audit plugin actions |
| **Remote command / SSH** | Commands embedding credentials passed through shells or audits | Use managed identities/credential files/agents; never embed in remote command strings |
| **Support tickets / chat** | Copying full commands with tokens while requesting debugging help | Share only redacted skeletons; never send values to support channels |
| **Process/audit tools** | `ps`, process agents, or syscall audits recording argv | Keep credentials out of argv; restrict permissions, retention, and filter telemetry |

Do not recommend `HISTFILE=/dev/null` or disabling all auditing as the **primary solution**. That neither keeps tokens out of argv/xtrace/CI logs nor preserves forensic visibility. The right fix is to **change the credential delivery channel**, then configure logging/auditing to capture necessary metadata without sensitive payloads.

## 4. Logs: Why One Debug Line Replicates a Secret Multiple Times

### 4.1. Logging Is a Separate Data Distribution System

Container logs can flow from stdout/stderr -> container runtime/kubelet -> collector agent -> queue -> observability platform/SIEM -> alerts -> dashboard exports -> support tickets or backups. Each hop carries different **authorized readers, retention periods, storage backends, and replicas**. A secret printed once by an application can propagate to numerous systems beyond the application's control.

```mermaid
flowchart LR
    APP[App / SDK / proxy] --> STD[stdout / stderr]
    STD --> RUNTIME[Docker logging driver / kubelet]
    RUNTIME --> AGENT[Log collector / sidecar]
    AGENT --> PIPE[Pipeline / queue]
    PIPE --> SIEM[SIEM / observability]
    SIEM --> DASH[Dashboard / saved query]
    SIEM --> ALERT[Alert / notification]
    SIEM --> EXPORT[Export / support ticket / archive]
    ALERT --> CHAT[Chat / email integration]
```

Many organizations grant **broader log read access than production secret access** to facilitate troubleshooting. Once a secret enters logs, it bypasses the original authorization model. Deleting a message in a log UI does not guarantee that **replicas, exports, archives, backups, alerts, and caches** have been purged.

### 4.2. Common Logging Mistakes

| Scenario | Data That Can Leak | Remediation |
| --- | --- | --- |
| HTTP middleware logging **all headers** | `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, signed URLs | Field allowlists; drop or redact sensitive headers **at the source** |
| Debug logging entire request/response JSON | Passwords, access tokens, refresh tokens, private keys, PII | Schema-aware logging; log only IDs, statuses, timings, whitelisted fields |
| Exceptions containing DSNs or DB strings | `postgres://user:password@host/...`, query params | Avoid printing raw DSNs; log error category, host alias, error code |
| HTTP clients logging URLs with query strings | `?api_key=...`, presigned URLs, password reset tokens | Keep secrets out of URLs; log route templates without queries or sanitize |
| Application config dumps | Env maps, config objects containing secrets, SDK configs | Print only **key names** and "configured" status, never values |
| Shell `set -x` during dependency installs | Env-expanded tokens, private registry URLs | Disable tracing for secret steps and review build steps |
| CI/plugins running `env`/`printenv` | All env vars including injected tokens | Never dump env; allowlist specific non-sensitive variable names for debugging |
| Runtime crash diagnostics | Env, command line, core/heap dumps, stack arguments | Protect crash artifacts, access/retention; avoid broad default capture |
| Proxy/Ingress access logs | Authorization query/header or session tokens | Mask upstream, drop sensitive fields, avoid body/header logging |
| Error telemetry/tracing tags | API keys in span attributes/baggage/custom tags | Semantic filtering, attribute allowlists, redaction before export |

**Not every `401 Unauthorized` error warrants logging the Bearer token for debugging.** Operational context usually needs only `request_id`, route template, service name, timestamp, status code, error category, and a **non-sensitive token identifier** if issued by the system. Do not slice the first or last 6 characters of a secret as an identifier if that prefix/suffix reduces entropy or enables unintended user correlation.

### 4.3. Safe vs. Unsafe Logging Examples

```python
# ANTI-PATTERN: do not use in real applications.
# request.headers may contain Authorization, Cookie, or API keys.
logger.debug("request=%s headers=%r", request.path, dict(request.headers))

# BETTER APPROACH: log only approved fields containing no credentials.
logger.info(
    "http_request_finished",
    extra={
        "route": "/v1/invoices/{invoice_id}",
        "method": request.method,
        "status_code": response.status_code,
        "request_id": validated_request_id,
        "duration_ms": duration_ms,
    },
)
```

`logger`, `request`, `response`, `validated_request_id`, and `duration_ms` are illustrative only; this snippet is not standalone. **`request_id` must also be validated for length and allowed characters** to prevent log injection or abuse of trace fields. Never let users control arbitrary `extra` or structured log attributes without schema constraints.

### 4.4. Redaction at Source vs. Collector

- **At source (preferred):** apps, SDKs, and proxies never serialize sensitive values into logs unless explicitly approved for an exceptional case. This eliminates risk right at stdout/stderr and across every downstream system.
- **At collector/pipeline:** adds a defense-in-depth filter detecting Bearer tokens, URL credentials, known key names, PEM blocks, and sensitive JSON fields before storage/export; must be tested so unusual formats are not missed.
- **In the log UI:** masking values visually **does not mean** underlying storage is protected; APIs, exports, or backups may still hold raw content.

**Do not rely solely on DLP regular expressions.** Tokens come in varied formats, can be encoded, escaped, or split across fields, or have renamed keys. Over-aggressive masking rules can also obscure vital troubleshooting fields. Combine **field allowlists, schema validation, sensitive-type tagging, pattern filters, size limits, access controls, and redaction testing**.

### 4.5. Auth Failure Logging Must Preserve Investigative Value

Do not disable auditing entirely to hide tokens. For login, registry, and secret-retrieval events, log **non-sensitive actor identity, action, resource alias, allow/deny decision, status/error category, timestamp, and source/workload ID**, linked via correlation IDs. Avoid printing raw JWTs, passwords, refresh tokens, request bodies, private keys, or `Authorization` headers. A log entry stating only `login failed` without context hinders detecting brute-force or misuse attempts.

## 5. Dockerfiles and Builds: Secrets Can Persist After File Deletion

### 5.1. Distinguishing ARG, ENV, RUN, and Layer Artifacts

| Dockerfile Mechanism | Common Risk | Mental Trap |
| --- | --- | --- |
| `ENV API_TOKEN=...` | Value enters **image configuration** and runtime env | `ENV` is not a secret store and can persist in the final image |
| `ARG API_TOKEN=...` or `docker build --build-arg` | Build args can expose via **metadata, history/provenance, logs, or build tooling** depending on builder | `ARG` is not automatically safe just because it omits runtime env |
| `RUN curl -H "Authorization: ..."` | Shell/xtrace/CLI argv and build output can capture credentials | Values expand when `RUN` executes and do not vanish from logs when later layers change |
| `COPY .npmrc`, `.env`, or private key then `RUN rm ...` | Bytes can survive in **earlier layers or build caches** | Deleting in a later layer does not erase copies created previously |
| Package manager printing auth/URL errors | Token lands in CI build logs or caches | Automated tools also require log-safe configuration |
| Multi-stage build | Keeps artifacts out of final stage, yet builders/caches may still retain secrets | **Does not guarantee** secrets are absent from prior-stage caches or CI artifacts |

```dockerfile
# PATTERNS TO AVOID: placeholders are NOT real secrets.
FROM example/runtime:tag

ARG BUILD_TOKEN=DEMO_FAKE_VALUE
ENV API_TOKEN=DEMO_FAKE_VALUE

# Literal tokens or build ARGs in URLs/headers are inadvisable.
# RUN curl -H "Authorization: Bearer ${BUILD_TOKEN}" https://example.invalid/private

# Copying a key and deleting it in a later RUN does NOT guarantee removal from layers/cache.
# COPY ./secrets/private-key.pem /tmp/private-key.pem
# RUN rm -f /tmp/private-key.pem
```

Do not use this example to build or push to a registry: it illustrates **flawed thinking**, not an approved pipeline. Any registry-held image containing credentials in its config or layers must be treated as a **sensitive artifact susceptible to copying**, even if the tag is later deleted.

### 5.2. BuildKit Secret Mounts for Authenticated Steps

With BuildKit and a supporting Dockerfile frontend, `RUN --mount=type=secret` supplies an **ephemeral secret to that exact build step** rather than embedding it via `ARG`/`ENV` or `COPY`. Example where a Node.js package manager needs an `.npmrc` token provisioned by a CI secret manager:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./

# BuildKit mounts the secret only for this RUN; the mounted file is not written
# directly into the resulting filesystem layer unless copied elsewhere by the command.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts

COPY ./src ./src
RUN npm run build

# Final stage copies only runtime artifacts; adjust per application requirements.
FROM node:22-alpine AS runtime
WORKDIR /opt/app
COPY --from=build /src/dist ./dist
USER 10001:10001
CMD ["node", "dist/server.js"]
```

Build command on an **approved lab runner** (source file supplied by a secret manager, never committed to the repo):

```bash
# CLI argument passes only the secret file PATH, not the token value.
docker buildx build \
  --secret id=npmrc,src=/secure/ci-secrets/npmrc \
  --tag registry.example.com/security-lab/app:lab \
  .
```

**Important caveats:**

- Use an approved base image, version, and digest; `node:22-alpine` merely illustrates syntax. The runtime stage here **is not a complete production configuration** for every Node.js app: runtime libraries/dependencies, file ownership, ports, and UIDs must be tested. `npm ci --ignore-scripts` can break dependencies relying on install scripts; review rather than toggling blindly.
- The `.npmrc` file **is exposed for one `RUN`**, not written into an image layer solely by being mounted. **However**, package managers, build scripts, or malicious dependencies can still read, copy, print, or transmit the secret; BuildKit does not isolate the secret from a command permitted to access it.
- `--secret` protects transport better than build args, **yet does not** replace CI trust isolation, egress policies, log redaction, token TTLs, registry auditing, or artifact scanning.
- Depending on builder support, secrets can be sourced from the environment (`env=...`) instead of files; verify your version's exact syntax and avoid literals on the CLI.
- Never enable `set -x` during sensitive `RUN` steps, never print `/root/.npmrc` while debugging, and inspect npm/yarn/pip error output on auth or registry URL failures.

### 5.3. BuildKit SSH Mounts and Token Alternatives

Some builds must fetch private Git repositories; BuildKit provides **SSH mounts/agent forwarding** when enabled and properly configured. This avoids copying private keys into images, yet **any build step granted access to the agent** can perform operations permitted by that key/agent. Separate **read-only deploy keys, ephemeral tokens, protected branches, short TTLs, and egress allowlists**. Never give untrusted PR jobs access to release signing keys or SSH agents merely because builds run inside rootless Docker.

### 5.4. Sources to Check When a Build Secret Leak Is Suspected

Do not look solely at the final running image: evaluate **CI logs, build job output, artifact storage, intermediate images/layers, remote/shared build caches, build provenance/history per builder config, package manager caches, registry mirrors, and image pull locations**. Exposure varies by tool, version, and workflow; gather evidence before concluding whether a specific secret spread.

If a **real token** entered a Dockerfile, build arg, or log, the first response is usually to **revoke/rotate the credential and restrict usage**, then plan removal/quarantine of artifacts holding copies. **Rebuilding a clean image does not automatically invalidate old tokens** in stored images or logs.

## 6. Docker Runtime and Docker Compose: Secrets Can Enter Metadata

### 6.1. Ways to Inject Secrets When Running Containers

The Docker CLI supports `-e`/`--env` to set environment variables. Example with a fake value:

```bash
# ANTI-PATTERN ILLUSTRATION ON A LAB MACHINE; never use real credentials.
docker run --rm \
  -e API_TOKEN='DEMO_FAKE_TOKEN_NOT_VALID' \
  registry.example.com/security-lab/demo:lab
```

The literal value appears on the invoked command line; the engine can store it in **container configuration**. Using `-e API_TOKEN` inherited from the client environment avoids putting the literal in Docker's argv, yet **the value is still sent to the daemon/container config**, and the client shell/CI environment still needs protection. Thus it mitigates one exposure channel, rather than serving as a full secret manager.

| Delivery Method | What Improves | Remaining Risk |
| --- | --- | --- |
| `docker run -e KEY=value` | Simple to operate | Literal can enter argv/history; container metadata holds the value |
| `docker run -e KEY` | Keeps literal out of `docker run` args if already in env | Client env and container metadata still hold value; children/tools can read it |
| `--env-file` | Reduces literals on CLI command lines | File must be protected; values still become container env/config; CI/artifacts may copy the file |
| Compose `environment:` | Declarative and easy to track | Literal secrets in repos/rendered configs are risky; env injection remains |
| Compose `env_file:` | Separates value files from Compose YAML | `.env`/env files are not vaults; file permissions, `.gitignore`, and runtime env still matter |
| Docker/Compose secret file mount | Does not place values into process env by default | File remains readable by mounted processes; local Compose and Swarm implementations differ |

### 6.2. Docker Compose Secrets: File Paths Instead of Env Values

A Compose service can declare secrets mounted into a container as **files**, typically under `/run/secrets/<name>` depending on implementation. **Hypothetical** example where the source file is provisioned by an external secret manager outside the repository:

```yaml
services:
  api:
    image: registry.example.com/security-lab/api@sha256:REPLACE_WITH_VALID_DIGEST
    user: "10001:10001"
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: /secure/runtime-secrets/db_password
```

This is an **illustrative configuration**; replace the digest and path in an authorized environment. The app must **support reading from `DB_PASSWORD_FILE`**; many applications do not understand the `_FILE` suffix automatically. If an app strictly requires `DB_PASSWORD` as an env var, switching to a file fails to fix env exposure if an entrypoint script simply executes `export DB_PASSWORD="$(cat ...)"` and puts the token back into env. Design the consumer properly.

**Distinguish local Docker Compose from Swarm/Kubernetes:** file-backed secrets in local Compose may be implemented as bind mounts and **do not guarantee the same memory, encryption, or mode-remapping semantics** as Docker Swarm secrets. Long-syntax `uid`/`gid`/`mode` attributes have implementation limits with local file sources; do not assume every Compose runtime remaps source file ownership automatically. Verify **host source file permissions, container path permissions, and actors authorized on the Docker API**.

### 6.3. Never Use `docker inspect` to Dump Full Production Environments

`docker inspect` can return **metadata containing env values** depending on container configuration; dumping full output to a terminal or uploading it to a ticket can create a new incident. When checking variable **names** or verifying configuration, prefer inventory tools returning **only field names, reference types, and status**, never values. Restrict `docker inspect` and the daemon socket to authorized security/platform personnel because a rootful Docker socket carries vast host privileges; even a rootless socket manages all assets of the engine user.

### 6.4. Credential Files in a Runner's Home Directory

`docker login` can persist authentication state in a Docker CLI credential helper or user config. This is distinct from container secret mounts. When a CI runner shares `$HOME`, `~/.docker/config.json`, an SSH agent, or a credential helper between PR jobs and release jobs, **a rootless daemon does not isolate credentials owned by the same host user**. Isolate runners/identities, avoid mounting `$HOME` into untrusted workloads, and log out/revoke tokens after jobs where supported.

## 7. Kubernetes Secrets: Env, Volumes, PodSpec, API, and Access Control

### 7.1. Secret Resources Are Not Automatically Encrypted at Every Layer

Kubernetes provides the **Secret** resource to store sensitive data and expose it to Pods via various mechanisms, most commonly **environment variables** or **volume mounts**. The Secret API uses **base64-encoded** `data`, or `stringData` in input manifests. **Base64 is only representational encoding, not encryption**; anyone able to read the resource can decode it. The Kubernetes API server, etcd, kubelet, nodes, and administrative roles must all be protected per your threat model.

| Storage/Transfer Point | Threat | Controls |
| --- | --- | --- |
| Secret manifest in Git/CI artifacts | Literal/base64 secret committed, exposed in PR/diff/logs | Never commit values; use vault/external secret sync and secret scanning |
| Kubernetes API/etcd | Actor with RBAC/API/backend access retrieves secret | Minimal RBAC, configured/verified **encryption at rest for Secrets**, API auditing |
| Literal Pod `env.value` | Anyone able to view PodSpec sees the value directly | Never declare literal credentials in PodSpec; use Secret refs or workload identity |
| Pod `env.valueFrom.secretKeyRef` | Value is omitted from PodSpec literal, yet process still gets env | Restrict Pod/Secret access and env inspection; do not treat refs as complete protection |
| Secret volume | App reads secret file at mount path | Restrict mounted containers, UID/GID/mode/LSM, rotation, avoid logging/debugging file |
| Node/kubelet/runtime | Secret delivered to actual node/process | Node isolation, authn, kubelet API security, auditing, OS hardening |
| ServiceAccount token | Actor inside Pod can invoke Kubernetes API | Dedicated SA, RBAC, `automountServiceAccountToken: false` if API unused |

Clusters can enable **encryption at rest** for Secrets in etcd, though not every cluster has it configured properly by default. Encryption at rest **does not** stop an RBAC-authorized API client, kubelet, or a process permitted to read a mount from obtaining the secret; that control protects a specific storage layer.

### 7.2. Comparing `env.value`, `secretKeyRef`, and Secret Volumes

```yaml
# RISKY EXAMPLE: never write literal passwords in real PodSpecs.
env:
  - name: DB_PASSWORD
    value: DEMO_FAKE_PASSWORD_NOT_VALID
```

```yaml
# Reference a Secret to avoid placing the value directly in PodSpec.
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: invoice-api-credentials
        key: db-password
```

```yaml
# Alternative: app reads credential from a volume file while env holds only the path.
env:
  - name: DB_PASSWORD_FILE
    value: /run/secrets/db-password
volumeMounts:
  - name: db-credentials
    mountPath: /run/secrets
    readOnly: true
volumes:
  - name: db-credentials
    secret:
      secretName: invoice-api-credentials
      items:
        - key: db-password
          path: db-password
```

These YAML snippets are **comparison fragments**, not complete manifests. The Secret named `invoice-api-credentials` must be provisioned through an **approved workflow**, never by pasting passwords on the command line. `secretKeyRef` eliminates **literals from PodSpec**, yet the process still receives the secret **as an env var**, and anyone able to read the Secret resource or process memory can access the value. A volume shifts delivery to a **file path**, though any process permitted to read the file can still read the secret.

### 7.3. Kubernetes Secret Environment Variables Do Not Auto-Refresh

If a Secret is updated in Kubernetes, values injected via `secretKeyRef` at startup **do not automatically change inside a running container's environment**. A container/Pod restart or recreation is normally required unless the app uses another mechanism to fetch new credentials. With Secret **volume projection**, kubelet can update files under eventual-consistency/sync semantics after a Secret changes, except in special cases such as **`subPath` mounts which do not receive automatic updates**. Still, the app must **re-read the file** or receive a reload signal; if the token was cached in memory at startup, a volume update alone will not make the API client use the new key.

| Usage Pattern | Rotation Behavior to Plan For | Appropriate Test |
| --- | --- | --- |
| Secret -> `secretKeyRef` env | Old container env persists until restart/recreate | Rollout picks up new credential; old token revoked per cutover plan |
| Secret -> projected volume file | Kubelet updates file after a delay; app must reread/reload | Measure propagation, file access, app re-auth without logging content |
| Secret volume with `subPath` | Does not receive automatic updates like normal mounts | Plan rollouts or remove `subPath` if live rotation is required |
| External secret/CSI integration | Depends on provider/CSI driver refresh semantics | Test provider version, mount owner/permissions, eventual consistency |
| Workload identity token | SDK/agent can refresh tokens per identity platform mechanism | Test token TTL, refresh failure, revocation, and auditing |

**Never promise "using a volume gives instant secret rotation."** The target authentication system (database, registry, API provider) dictates when the old credential becomes invalid. During any dual-credential transition window, verify policies so old credentials are not accepted indefinitely.

### 7.4. Secret Volume File Permissions for Non-Root Processes

The secret file must be readable by the **intended process**. Keep file modes as tight as possible while accounting for owner/group and runtime behavior. For example, a Pod running as UID/GID 10001 can use **`fsGroup` and file mode `0440`** when kubelet and the volume driver support those ownership/group semantics; verify this on your actual cluster.

```yaml
# FRAGMENT for a provisioned Secret volume; contains no values.
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: api
      image: registry.example.com/security-lab/api@sha256:REPLACE_WITH_REAL_DIGEST
      env:
        - name: API_TOKEN_FILE
          value: /run/secrets/api-token
      volumeMounts:
        - name: api-secret
          mountPath: /run/secrets
          readOnly: true
  volumes:
    - name: api-secret
      secret:
        secretName: invoice-api-credentials
        defaultMode: 0440
        items:
          - key: api-token
            path: api-token
```

**This is an illustrative snippet, not a production manifest**: the image digest is a placeholder, `fsGroup`/group ownership must be verified against kubelet, drivers, and environment policies, and seccomp, capability drops, service accounts, and resource limits must be added before deployment. `0440` is valid octal notation in standard Kubernetes YAML manifests; when expressed in JSON, the mode must be the **equivalent decimal integer**, not invalid JSON octal. If the app does not belong to the authorized group, it will still hit `Permission denied` even though the Secret is mounted; **never fix this with `chmod 777` or by running the Pod privileged**.

### 7.5. Kubernetes API Permissions Matter More Than Secret Format

RBAC must scope **`get`, `list`, and `watch` on Secrets** to exact groups, namespaces, and resources where possible. A principal authorized to create Pods/Deployments or exec/debug in a namespace may have an **indirect path** to make a workload mount and read a Secret they cannot directly `get` via the API, depending on admission, ServiceAccounts, runtimes, and policies. Auditing only `get secrets` while ignoring **create/update Pods, exec, ephemeral containers, and workload controllers** is therefore incomplete.

```text
Example access path to threat-model:

Actor permitted to modify Pod specs
    → Requests mounting a Secret in the namespace if admission permits
    → Program inside the Pod has permission to read the mounted file
    → Can send the value to an external endpoint or write it to logs unless blocked
```

This is a **conditional attack path**, not a claim that every actor with `create pods` can always extract every secret in every cluster. Admission policies, service accounts, node and security contexts, image restrictions, and network controls can narrow that path. The goal is to review **workload creation permissions** alongside Secret read permissions.

### 7.6. Reference Deployment Using a Secret File Without Secret Literals

```yaml
# DEMO for review; DO NOT APPLY verbatim.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/security-lab/invoice-api@sha256:REPLACE_WITH_REAL_DIGEST
          env:
            - name: DB_PASSWORD_FILE
              value: /run/secrets/db-password
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: db-secret
              mountPath: /run/secrets
              readOnly: true
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: db-secret
          secret:
            secretName: invoice-api-credentials
            defaultMode: 0440
            items:
              - key: db-password
                path: db-password
```

The application must read **`DB_PASSWORD_FILE` as a path** and never log its contents. The Secret must exist in the target namespace; PodSpec, volumes, and CSI/Kubernetes versions must be tested in a lab. This manifest omits Services, probes, Ingress, NetworkPolicy, and a real digest, so **do not use it as a complete production manifest**. Even with a DB password file, the app still needs a least-privilege DB account, network TLS, credential rotation, and log/metric protection policies.

## 8. Application Design: Using Secrets Without Replicating Them

### 8.1. Secrets Should Exist Only Where Strictly Needed

After reading a secret from a file or secret manager, an application may need to hold the credential in memory to make API calls. That alone is not a flaw. However, avoid **copying the value** into serializable global config objects, exception messages, child process command-line arguments, HTTP access logs, tracing attributes, debug endpoints, or unprotected caches.

A practical design:

1. At startup/refresh, retrieve the credential from a **trusted source** using a scoped workload identity.
2. Validate format/length requirements **without printing the value** on error.
3. Keep the credential scoped to the component that uses it; exclude it from logging/metrics configuration objects.
4. Use client libraries sending credentials in **headers/requests per the API contract** over TLS rather than in URLs/query strings whenever safer options exist.
5. During refresh, manage old/new credentials, caches/TTLs, and failure paths cleanly; never log old keys.
6. On shutdown, stop API calls and revoke/rotate per policy if applicable; do not rely on memory zeroization in managed languages as an absolute guarantee.

### 8.2. Python Example: Reading a File Without Logging Values

```python
from pathlib import Path
import os
import logging

logger = logging.getLogger("invoice-api")

def load_db_password() -> str:
    # Only the file path lives in env; the VALUE resides in the Secret volume.
    path = os.environ.get("DB_PASSWORD_FILE")
    if not path:
        raise RuntimeError("DB_PASSWORD_FILE is not configured")

    try:
        # File is provisioned by the platform; read permissions and TLS/DB policies still apply.
        password = Path(path).read_text(encoding="utf-8").rstrip("\n")
    except (OSError, UnicodeError) as exc:
        # Avoid logging raw paths if a path itself could contain sensitive data.
        logger.error("database credential unavailable", extra={"error_type": type(exc).__name__})
        raise RuntimeError("database credential unavailable") from None

    if not password:
        raise RuntimeError("database credential is empty")

    logger.info("database credential source configured", extra={"source": "file"})
    return password
```

**This illustrates the principle only**, not a full DB SDK. `rstrip("\n")` assumes the file holds a text password with an optional trailing newline; **do not apply this to binary keys, passwords where trailing newlines are meaningful**, or formats requiring exact raw bytes. Creating a Python string does not guarantee immediate memory erasure after use. Never use `print(password)`, `logger.debug(password)`, or exception formatting including file contents. For live rotation, implement a **reread and client/connection-pool rebuild** mechanism with deadlines matching the provider's contract rather than holding startup strings forever.

### 8.3. Avoiding Secret Leaks via Connection Configs and Exceptions

A DB library may accept a DSN containing credentials, such as `postgresql://user:password@db/...`. If the app logs the raw DSN at startup or in an exception, the token enters logs. Whenever a library supports **separate password parameters** or a credential callback, keep passwords out of display URLs; if a DSN must be used, redact both **userinfo** and sensitive query parameters before logging, and prohibit printing raw exceptions if libraries embed connection strings inside exception messages. Wrapping in `try/except` and logging `str(exc)` **can still leak** if the driver embeds the connection string in the exception.

### 8.4. When an Application Spawns Subprocesses

A Python/Node/Go service may need to invoke a CLI tool. Never pass the entire environment/secrets to child processes by default. If the subprocess does not need `DB_PASSWORD`, construct an **environment allowlist** containing only `PATH`, locale, and truly necessary config variables. If the CLI does need authentication, prefer SDKs, credential helpers, narrowly scoped secret files, or stdin where supported.

```python
# Example invoking a tool that does NOT need secrets.
import os
import subprocess

safe_env = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    "LANG": "C.UTF-8",
}

# Never use shell=True to assemble commands containing untrusted input.
result = subprocess.run(
    ["/usr/bin/tool", "--version"],
    env=safe_env,
    capture_output=True,
    text=True,
    timeout=10,
    check=True,
)

# Log only reviewed status/version info; never print sensitive environment/argv.
```

`/usr/bin/tool` is a placeholder; the binary may not exist. This example illustrates an **`env=` allowlist and argv array**, not a complete operational program. `capture_output` still buffers stdout/stderr in memory; if a tool might print tokens, implement safe handling/redaction and never send raw output to logs.

### 8.5. Workload Identity Reduces Need for Static Secrets

Where supported by the platform, **workload identity/federation** enables Pods or CI jobs to obtain short-lived tokens through verified identities instead of distributing long-lived static API keys or passwords. Verify token audience/scope/TTL, IAM/RBAC, token projection/mounts, network paths to the identity provider, refresh/revocation, and auditing. Workload identity **does not render tokens non-sensitive**: a compromised process can still use the active token or request new ones within the workload's authorized scope.

### 8.6. How Far Do Rootless, Non-Root, and Read-Only Rootfs Go?

Running containers with non-root UIDs, seccomp/LSM, minimal capabilities, rootless daemons, and read-only rootfs restricts **host/kernel privileges and out-of-scope writes**. Yet the app still must read secrets to talk to DBs and APIs. An actor achieving RCE **inside the app** can use credentials within the granted permissions. Consequently, secret scope, IAM/RBAC, egress restrictions, application authorization, monitoring, and TTL determine the blast radius of an exposed credential. Never cite non-root/rootless as an excuse to skip secrets management.

## 9. CI/CD, Registries, Artifacts, and Observability: Release Boundaries

### 9.1. Build Job Secrets Should Not Match Release Job Secrets

A CI job may execute **untrusted code** from pull requests or external dependencies. If those jobs receive registry push tokens, signing keys, cloud deployment credentials, or production secrets, code in the job can access credentials available on that runner. This is a **code-origin and trust-boundary problem**, unsolved by non-root Docker containers, rootless BuildKit, or CI log masking.

| Pipeline Stage | Required Secrets, if Any | Priority Controls | Uneliminated Risks |
| --- | --- | --- | --- |
| Untrusted PR lint/unit tests | Ideally no release secrets; read-only/restricted tokens at most | Isolated runners/jobs, no secrets from protected jobs | Malicious code can still read granted job files and env |
| Dependency restore | Read-only token for private package repo, short TTL | BuildKit secret mounts, package credential helpers, egress policy | Dependency install scripts can read the token if run in the same step |
| Image build | Credentials scoped strictly to required sources/artifacts | Secret mounts instead of `ARG`/`ENV`, per-step scope, cache isolation | Build tools can still write data into layers/logs if misconfigured |
| Scan/SBOM | Usually needs only image read access | Read-only token, scanner logs do not dump config secrets | Scanners/plugins can inspect image filesystem/metadata |
| Sign/provenance release | Protected signing identity or key | Protected workflows, signer/KMS/identity federation, approvals | Release jobs authorized to sign/publish still require monitoring and hardening |
| Push to registry | Push token for exact repo/tag/digest | Short-lived tokens, protected namespaces/tags, signing policies | Docker credential store/CI outputs and registry audits |
| Deploy to Kubernetes | Service identity scoped to target resources | Namespace-scoped RBAC, admission, GitOps/approvals | Actors able to alter PodSpec can open paths to read mounted Secrets |

**Rule:** A PR job does not need a production signing key to generate an SBOM or run unit tests. A trusted release job may need signing/push credentials, yet it must not share **user home directories, Docker sockets, writable caches, container registry configs, or SSH agents** with untrusted PR tasks.

### 9.2. CI Masking Is Only One Layer of Control

CI platforms typically offer **masking/redaction** for registered secrets. While helpful, it has limits: tokens can be transformed, encoded, or split, span multiline private keys, enter binary artifacts, build metadata, or be printed by plugins before masking runs; unregistered values go unmasked. Never turn `echo "$SECRET"` into a production CI masking test.

To test masking, use **completely synthetic values** or invalid token-shaped fixtures inside an approved lab runner, and inspect **raw logs and exported artifacts** under authorized access. Fake data should be unmistakably non-functional so it is never mistaken for a usable credential.

### 9.3. Distinguish Command Logs From Response Logs

Suppose a deploy step calls an API with a token. Even if the CLI avoids putting the secret in argv, an API response or error message can contain **headers, serialized requests, URL queries, or sensitive fields**. CI gates must therefore examine **command traces, stdout/stderr, task logs, debug artifacts, error handling, and notifications**. Keeping credentials out of argv is necessary yet **insufficient** if an HTTP SDK logs raw requests.

### 9.4. Registry Credentials and Signing Keys Need Distinct Contracts

- **Registry pull tokens:** should be read-only, scoped to exact repos/namespaces and usage windows; runtime apps generally do not need pull tokens in process env when the platform handles `imagePullSecrets`/identity at pull time.
- **Registry push tokens:** never grant to application Pods unnecessarily. An app vulnerability must never allow pushing new images.
- **Signing keys:** prefer managed signers/workload identities, KMS/HSMs, or governed signing services; never copy private keys into Dockerfiles or build contexts.
- **CI release keys:** inject only into protected jobs; never pass via `docker build --build-arg` or shell-traced scripts.
- **Deploy credentials:** scope to the exact cluster, namespace, and resources; avoid admin kubeconfigs for routine service deploys wherever feasible.

Registry and Kubernetes API permissions govern impact: a read-only bearer token and a registry-wide push/delete token **cannot share the same residual risk** merely because both were kept out of terminal output.

### 9.5. Secret Scanning Should Cover Both Source and Artifacts

Valuable scan targets include source trees and recent Git history, Dockerfiles/Compose YAML, CI configs, generated manifests/Helm output, final image config/layers, build logs, sampled runtime logs, and exported artifacts. Never scan a production secret store by dumping all values onto an unauthorized scanner host; prefer **controlled scanners whose output reports only finding locations, policy-safe fingerprints/hashes, severity, and remediation status** without copying raw secrets into outputs.

A scanner flagging a token-like string can produce **false positives** (sample data, dummy keys) or miss non-standard formats. Handlers must determine **whether it is a real credential, whether it is active, what permissions it holds, and where it traveled** before deciding on rotation/deletion. Never configure systems to email or chat raw tokens to "confirm findings."

## 10. Threat Modeling Secret Exposure by Channel

### 10.1. Every Secret Exposure Is a Chain of Conditions

Assess a scenario with these questions:

1. **Asset:** What permissions does the credential grant? Which environment, boundaries, TTL, and revocation options apply?
2. **Actor T0:** Is the actor a PR contributor, log viewer, developer workstation user, Kubernetes API reader, app RCE attacker, or already-privileged admin?
3. **Entry path:** Is the secret in env/argv/history, image config/layers, Secret API, volumes, app logs, or crash dumps?
4. **Boundary:** Can the actor actually read that path under RBAC, host permissions, namespaces, and LSMs?
5. **Misuse:** Which services can the credential reach from the actor's network position? Does the API enforce mTLS, IP allowlists, token audience, or additional scopes?
6. **Impact:** C/I/A risks, what data was read/altered, persistence possibilities, and available audits?
7. **Control effectiveness:** Which controls were **actually tested**, not merely declared in manifests?
8. **Residual state:** Is the credential still valid, are copies lingering in logs/artifacts/backups, and what rotation or investigation is needed?

### 10.2. Exposure Channel and Blast Radius Matrix

| ID | Specific Scenario | Exposed Surface | What Rootless/Non-Root Helps or Fails to Help | Additional Controls |
| --- | --- | --- | --- | --- |
| `R-E01` | Secret in image `ENV` | Image config and runtime env | Non-root app **does not remove the value from the artifact** | Secret mount/identity, avoid image baking, revoke old token |
| `R-E02` | API token in Docker container env | Daemon config, process memory/env | Rootless limits some host privileges, **user socket still controls engine** | Protect socket/metadata, narrow secret delivery, TTL |
| `R-C01` | CLI `--token=...` with CI xtrace enabled | argv, shell trace, logs | Independent of non-root UID | Use stdin/file/identity, disable trace, log allowlists |
| `R-C02` | Private package token via `--build-arg` | Build metadata/history/logs/cache per builder | Rootless builder does not turn `ARG` into a secret mount | BuildKit secret mounts, per-step credentials, CI isolation |
| `R-L01` | App logs `Authorization` header | stdout -> logs/SIEM/alerts | Read-only rootfs does not stop stdout leaks | Redact at source, field allowlists, viewer RBAC/retention |
| `R-L02` | Crash dump captures env/memory | Diagnostic/core/heap artifacts | Non-root processes still hold tokens in memory | Configure crash capture, storage encryption, restricted access |
| `R-K01` | Kubernetes PodSpec holds literal `env.value` | Pod manifest/API/audit/repo | Pod `runAsNonRoot` does not hide PodSpec | Secret refs/identity, RBAC, GitOps secret controls |
| `R-K02` | Attacker can create Pods mounting Secrets | Container filesystem/indirect API path | Userns is not Kubernetes API authorization | Workload admission, RBAC, image policy, network egress |
| `R-S01` | Secret file mounted into RCE-vulnerable app | Volume and process memory | Host UID limits do not prevent app from reading valid secret | Scoped secret/identity, TTL, API permissions, and detection |

### 10.3. Residual Risk Must Tie to Permissions and Evidence

**Hypothetical** example: a registry token with push rights to all repositories and no TTL. Even after switching from argv to a BuildKit secret mount, the risk of **a malicious job using the valid token to push images** persists. If CI runs untrusted PR code in a step with that secret mount, an actor can read the mounted file under build privileges. You still need **separation of untrusted/trusted jobs, token scope/TTL limits, signing/provenance enforcement, registry auditing, and egress policies**.

A risk register should capture `actor/T0`, `secret identity`, `scope/TTL`, `channel`, `permissions`, `inherent risk`, `proposed controls`, `evidence/confidence`, `residual risk`, `owner`, `decision`, and `review trigger`. Enabling `mask=true` alone without testing exported logs **must not lower residual risk to low**.

### 10.4. Illustrative Assessment Worksheet

```yaml
# Worksheet, not a Kubernetes resource or execution result.
risk_id: R-CI-SECRET-EXAMPLE-01
asset: release-registry-push-token
actor_and_initial_access: untrusted_pr_code_executed_by_ci
source: ci-secret-manager
exposure_channel: build_step_environment_or_logging
credential_scope: REPLACE_WITH_APPROVED_REPO_SCOPE
credential_ttl: REPLACE_WITH_OBSERVED_TTL
inherent_risk: HIGH_EXAMPLE_ONLY
controls:
  - isolate_untrusted_and_release_jobs
  - short_lived_repo_scoped_token
  - no_secret_in_argv_or_build_arg
  - buildkit_secret_mount_for_trusted_steps_only
  - log_field_allowlist_and_export_scanning
required_evidence:
  - negative_pr_secret_access_test
  - sanitized_build_log_test
  - registry_audit_and_revoke_test
residual_risk: NOT_ASSESSED
confidence: LOW
decision: INCONCLUSIVE
owner: devsecops-platform
review_by: REPLACE_WITH_APPROVED_DATE
```

This template intentionally uses `NOT_ASSESSED`/`INCONCLUSIVE`; never mark controls as enforced without logs or test evidence. During an incident, link the record to the **credential ID** without pasting raw secrets into the report.

## 11. DLP, Leak Detection, and Non-Exposing Observability Design

### 11.1. Investigative Tools Themselves Can Cause Additional Leaks

Incidents often worsen when investigators run `env`, `docker inspect`, `kubectl get secret -o yaml`, or `grep <real-token> /var/log/...`, pushing raw tokens into terminal scrollback, shell history, query logs, or tickets. Investigations should **minimize feeding sensitive values into tools**:

- Use **governed identifiers/fingerprints** instead of pasting raw secrets into search queries.
- When a secret manager provides credential IDs or key versions, search **by ID and timestamp** rather than raw value.
- When checking whether an environment field exists, collect **variable names**, never print values.
- When testing output masking, use a **non-functional dummy canary** with a well-defined pattern.
- When inspecting artifacts/logs suspected of holding raw secrets, operate within IR-approved workspaces, permissions, and retention; never send raw logs over public chat or email.

### 11.2. Three Complementary Check Types

| Check | Target | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| **Static lint/policy** | Dockerfile `ENV`/`ARG`, Compose, PodSpec, CI YAML | Presence of risky directives/fields or disallowed configurations | That runtime apps do not log secrets |
| **Scanning/DLP** | Source, image config/layers, build output, log exports | Matches credential-like patterns or literal fixtures | Cannot guarantee catching all key types or encodings |
| **Behavioral tests** | Running app/CI with fake tokens and controlled error paths | Fake secret is absent from tested channels; rotation/deny works | Does not guarantee every possible error path is clean |

### 11.3. Testing With a Synthetic Canary Secret

Suppose a lab provides an invalid token `DEMO_FAKE_CANARY_NOT_VALID` to a test application. Learners trigger **harmless functional scenarios** such as authentication failures, timeouts, invalid input, and startup configuration errors, then inspect **authorized channels** to confirm the canary never prints. **Never use valid tokens** to generate test logs. Tests can automatically fail if the dummy marker appears in **authorized log samples**, without requiring learners to access production secrets.

```text
Synthetic canary test plan:

source_secret = DEMO_FAKE_CANARY_NOT_VALID
expected_in_application_log = ABSENT
expected_in_CI_console = ABSENT
expected_in_exported_artifact = ABSENT
expected_in_tracing_tags = ABSENT
expected_in_runtime_argv = ABSENT
consumer_can_use_test_credential = NOT_REQUIRED (canary is inactive)
```

To test **how the real app calls APIs**, use short-lived tokens **scoped solely to a mock/test backend** under security approval; still never paste raw tokens into logs or reports. Tests must distinguish **value present in an authorized secret mount** (expected channel) from **value present in logs/exports** (unexpected).

### 11.4. Safe Log Fields to Retain

| Event | Recommended Fields | Fields to Exclude |
| --- | --- | --- |
| Secret load | `source_type`, non-sensitive `credential_id`, `status`, `latency_ms` | Raw password/token, file body, URL with secret query |
| Registry authentication | Registry alias, user/service identity, outcome, request ID | Password/personal access token, auth header |
| DB connection failure | DB service alias, error category, retry count | Raw DSN with password, queries containing PII |
| HTTP request | Method, route template, status, request ID, duration | Authorization/Cookie, sensitive request body, signed URL |
| K8s Secret rotation | Approved Secret resource name, key version/rotation event, Pod rollout state | Secret `.data` values or full manifest dumps |
| Incident triage | Finding ID, access scope, timestamps, affected systems | Raw credentials in tickets, chat, or alerts |

Secret **resource names** or paths can also be sensitive if they reveal customer or tenant identities; log aliases or approved hashes/surrogates instead of full paths when warranted.

### 11.5. Metrics Specifically for Secret Exposure

Track **secret leak findings by source**, percentage of revoked credentials, time from leak detection to revocation, CI steps receiving protected secrets, TTL-exempt token exceptions, containers using literal `env.value`, log exports containing canaries, Kubernetes `get/list/watch secrets` grants beyond baseline, and incomplete secret rotation tests. Every metric requires a denominator and owner, and **false-positive findings must not be counted as confirmed compromises**.

## 12. Incident Response: A Secret Appeared in Logs, Commands, or Images

### 12.1. Treat an Exposed Credential as Potentially Compromised

Once a **real** secret is confirmed in a channel readable outside its authorized scope, **do not simply delete the log line** and close the ticket. Determine whether the credential is still valid, its granted permissions, when exposure began, who could read copies, whether abnormal usage occurred, and how to revoke access safely. Priority depends on **usability and impact**: a production signing private key differs from a read-only test token, though both require genuine evaluation.

### 12.2. Phased Response Procedure

| Phase | Action | Verification Required |
| --- | --- | --- |
| **1. Intake/confirmation** | Receive finding from secret scanner, DLP, CI, or log alert. Confirm if real **without copying raw values** | Secret identity/version, source, leak type, start time, confidence |
| **2. Contain exposure** | Restrict log/artifact read permissions, halt leaking jobs, or disable debug endpoints per change/IR policy | Leak stopped; evidence preserved in restricted custody |
| **3. Revoke/rotate** | Revoke old token/key at identity/registry/DB/KMS/provider; issue new credential via managed channel | Old token actively rejected; consumers use new key within SLA |
| **4. Investigate impact** | Correlate API access, registry events, cloud audits, DB queries, CI runner logs by identifier and timestamp | Confirmed/unconfirmed misuse; remaining unknown exposure scope |
| **5. Handle copies** | Restrict or purge logs/artifacts/caches/exports where feasible, respecting retention/legal hold/forensics | Essential IR evidence intact; acknowledge copies may not be 100% erasable |
| **6. Fix root cause** | Fix `ENV`/argv/`set -x`/HTTP logging/build secret path/CI job boundaries | Original leak path removed or protected by measurable controls |
| **7. Test and monitor** | Run synthetic canary, positive/negative tests, verify new token, monitor API abuse | No recurrence on tested channels; alerts route to owner |
| **8. Postmortem** | Update threat model, risk register, policies, training, and redacted incident report | Assigned owners, actions, deadlines, and review triggers |

**Order must adapt to urgency:** for high-privilege production tokens exposed publicly, immediate revocation may precede full evidence gathering while preserving audits safely where possible. For stateful systems, some credential rotations require **dual-credential overlap** or a cutover plan to prevent outages. Decisions belong to authorized IR/operations leaders—never delay revocation just to achieve a neat test run.

### 12.3. Tailored Actions by Exposure Location

**In CI logs:** Restrict view rights to job logs and exported artifacts; check which CI jobs held the secret and whether it entered command/argv or stdout; revoke the token and isolate untrusted jobs; inspect notifications, uploaded logs, build caches, and external plugins. Never reuse token-bearing job logs as study material.

**In image layers/config:** Treat affected images/tags/digests as secret-bearing artifacts. Revoke baked credentials, halt distribution of the image, build a new image from cleaned sources/caches per procedure, update registry allowlists, and check mirrors/caches/pulling hosts. **Deleting a tag neither removes all layer copies** nor invalidates an exposed token.

**In Kubernetes env/PodSpec:** Determine whether the secret was literal in PodSpec or referenced via `secretKeyRef`, who can read Pods/Secrets, and whether audit/CI/GitOps exports captured the value. Revoke/rotate, switch manifests to references or workload identity, and roll out Pods when env must refresh. Never run `kubectl get secret -o yaml` and attach it to a public ticket.

**In application logs:** Stop logging at the source, narrow read permissions, address retention/backups per IR, review who held read access and audit data accesses, and revoke/rotate. Adding a redaction rule after the fact **does not remove** tokens already written to old log stores.

**In command argv/processes:** Change how the token is passed (stdin/secret file/identity), check which actors/agents collected argv or diagnostics, and rotate if the value reached any out-of-scope channel. Killing a process or running `unset` reduces ongoing exposure, **yet does not revoke existing copies**.

### 12.4. When the Secret Is a Signing Key or High-Privilege Production Credential

If a private signing key leaks, beyond revoking/rotating, verify whether **signed artifacts** were forged, how trust roots/verification policies are updated, and which releases require revocation or rebuilding. If a registry push token leaks, inspect image digests/tags/history, unauthorized pushes/deletions, signatures, and provenance. If a cloud token leaks, audit **IAM changes, resource access, data exfiltration, and persistence** across the token's scope—not merely failed logins.

### 12.5. Report Template Without Raw Secrets

```yaml
# Incident worksheet — never write tokens, passwords, or private keys into this file.
incident_id: SEC-LEAK-EXAMPLE-01
detected_at: REPLACE_WITH_TIMESTAMP
environment: staging-lab
credential_identity: secret-manager-ref-or-version-id
credential_type: registry-push-token
access_scope: REPLACE_WITH_REVIEWED_REPOSITORY_SCOPE
confirmed_exposure:
  - ci-build-log
suspected_copies:
  - exported-ci-artifacts
  - log-notifications
exposure_start: REPLACE_WITH_EVIDENCE_TIME
credential_status: REVOKE_PENDING
immediate_containment: REPLACE_WITH_OWNER_ACTION
rotation_owner: release-platform
validation:
  old_credential_rejected: NOT_TESTED
  new_credential_scope_verified: NOT_TESTED
  dummy_canary_log_test: NOT_RUN
observed_misuse: UNKNOWN
evidence_reference: REPLACE_WITH_RESTRICTED_IR_CASE
review_by: REPLACE_WITH_APPROVED_DATE
```

Never conclude `NO_MISUSE` when logs/audits lack sufficient coverage. Record `UNKNOWN` when unverified. Even `credential_identity` and `evidence_reference` can be sensitive metadata and belong strictly inside restricted case-management systems.

## 13. Safe Verification Plan: Proving Secrets Do Not Enter Wrong Channels

### 13.1. Positive Tests vs. Negative Tests

**Positive test:** an **authorized** consumer fetches a synthetic credential via the intended path, authenticates successfully against a **mock/test backend**, performs normal work, and logs no raw values.

**Negative test:** the synthetic value is absent from image config/layers, command argv, exported logs, CI artifacts, traces, or literal PodSpecs across the inspected surfaces; unauthorized actors cannot read Secrets or invoke out-of-scope APIs.

Never use production tokens in tests, and never attempt to extract secrets belonging to other users or namespaces. If you lack permissions to test real resources, record `NOT_RUN`/`INCONCLUSIVE` rather than escalating with `sudo`, privileged Pods, or rootful Docker sockets to bypass authorization.

### 13.2. Test Matrix for Docker/Kubernetes/CI Environments

| Test ID | Positive Test | Negative Test / Denied Case | Expected Evidence |
| --- | --- | --- | --- |
| `S-ENV-01` | App reads non-sensitive config from env | App never dumps full env or prints raw tokens | Redacted app logs, CI test output |
| `S-CMD-01` | CLI connects to test registry via `--password-stdin`/valid file | Synthetic token absent from argv/history/xtrace in lab harness | Command design, authorized process argv check |
| `S-BLD-01` | Trusted build uses BuildKit secret mount for exact `RUN` | Synthetic secret absent from final image config/layers/provenance/logs within scope | Build args/steps, image scanner, log inspection |
| `S-BLD-02` | Package client accesses private test registry in permitted step | Untrusted PR step cannot read build secret | Per-step scope, CI role/job isolation |
| `S-K8S-01` | Pod uses Secret file mount and app reads with non-root UID | PodSpec holds no literal credential; unauthorized actor gets RBAC deny | Sanitized manifest, `auth can-i`/policy tests, UID/mode |
| `S-K8S-02` | Volume Secret updates and app refreshes credential | Running process env does not auto-change; `subPath` limits documented | Rotation timestamps, app re-auth, audit |
| `S-LOG-01` | App logs non-sensitive request/status/time and request ID | Fake Authorization/DB token absent from stdout/stderr and app errors | Test log fixture, canary scan, error path coverage |
| `S-LOG-02` | Log pipeline captures expected security metadata | Fake token absent from SIEM exports, alerts, chat notifications | Export permissions, sampled sanitized outputs |
| `S-IAM-01` | Service identity calls authorized test API within scope | Read-only token fails write operation | IAM/DB/registry policies and authorized API test |
| `S-ROT-01` | App acquires new credential via approved path | Old credential rejected by provider after revocation | Provider audit, old/new identity test without logging values |
| `S-IR-01` | IR retrieves credential ID and timeline | Incident report attaches no raw secrets | Restricted case, redaction test |
| `S-RUNTIME-01` | Non-root container runs with valid Secret mount | Other processes/containers cannot read secret file outside scope | Runtime mounts, UID/GID/ACL/LSM, canary isolation tests |

**Specifically:** `S-BLD-01` passes only when the final image, build logs, and **in-scope artifacts** are inspected. Never claim a secret exists nowhere on the Internet because a source scanner found nothing. `S-K8S-01` likewise does not prove an actor holding full node/cluster permissions is blocked by Pod RBAC; define actor/privilege T0 explicitly.

### 13.3. Do Not Cause a New Incident While Verifying

Example checking **only environment variable names** declared in a Pod manifest without printing secret values:

```bash
# Run only on authorized namespaces/Pods; prints env NAMES, NEVER values.
kubectl -n security-lab get pod invoice-api-demo \
  -o jsonpath='{range .spec.containers[*]}{.name}{" -> "}{range .env[*]}{.name}{" "}{end}{"\n"}{end}'
```

This prints variable names in the **PodSpec**, which does not guarantee it reflects the entire process environment (runtime/service defaults, `envFrom`, or image config may add variables). Never run `kubectl exec -- env` on Pods holding real secrets to capture report screenshots. When verifying a Secret volume, inspect only **authorized metadata** such as mount path, key names, and file mode—never `cat` the secret file.

### 13.4. Gherkin Acceptance Criteria

```gherkin
Feature: Container secret delivery without exposure via env, argv and logs

Scenario: Application reads a mounted test secret without logging it
  Given a non-root application with a read-only Secret file mount
  And a disposable canary credential valid only for a mock backend
  When the application authenticates to the mock backend
  Then authentication succeeds for the approved action
  And the canary value is absent from application and exported logs
  And the canary does not appear as a literal in PodSpec

Scenario: An untrusted build cannot use release credentials
  Given a pull request job executing untrusted code
  When that job executes its build workflow
  Then release secrets and signing keys are not injected into the job
  And it cannot control the protected release runner or builder socket
  And the CI logs contain no credential values

Scenario: Rotation invalidates an exposed test credential
  Given an expiring credential in a staging secret manager
  When a replacement credential is issued and the workload reloads it
  Then the workload authenticates using the new credential
  And the old credential is rejected at the provider
  And the credential contents never enter the verification report
```

Gherkin is a test specification, **not proof that tests have run**. During grading, learners must gather observed results in the **right environment and actor context**, and reports must never include secret data even as "proof of reading."

### 13.5. Safe Evidence Record Template

```yaml
# Must contain no tokens, passwords, or private keys.
verification_id: SECRET-EXPOSURE-EXAMPLE-01
owner: devsecops-platform
environment: security-lab
image_digest: REPLACE_WITH_APPROVED_DIGEST
ci_run_id: REPLACE_WITH_APPROVED_ID
kubernetes_namespace: security-lab
secret_reference: invoice-api-credentials
expected_consumption: read_only_secret_file
expected_untrusted_access: DENIED
tests:
  - id: S-ENV-01
    expected: NO_ENV_DUMP
    observed: NOT_RUN
  - id: S-BLD-01
    expected: NO_SECRET_IN_FINAL_ARTIFACTS_OR_LOGS_IN_SCOPE
    observed: NOT_RUN
  - id: S-LOG-02
    expected: CANARY_ABSENT_FROM_EXPORTED_LOGS
    observed: NOT_RUN
  - id: S-ROT-01
    expected: OLD_CREDENTIAL_REJECTED
    observed: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_REPORT
```

In reports, "PASSED" means only that **no canary appeared in inspected channels and functionality succeeded**, not that zero leak paths exist anywhere. Results must tie to specific CI pipeline, logging agent, collector, image/runtime versions, and retention policies because any of those can change.

## 14. Migrating Safely From Env/Argv/Literals to Managed Secret Delivery

### 14.1. Inventory Before Changing Credential Sources

A legacy application may read `DB_PASSWORD` at startup and lack support for secret files or live rotation. Removing the env var abruptly without updating the consumer can prevent startup. Switching to a projected file when the app reads only once means volume updates will not apply new credentials. The proper plan is **inventory -> update consumer -> add delivery path -> test -> cutover -> revoke old credential**.

```mermaid
flowchart TD
    A[Inventory secrets, consumers, channels, owners] --> B[Classify scope, TTL, and criticality]
    B --> C[Select workload identity / secret file / stdin]
    C --> D[App reads new source and logs safely]
    D --> E[Synthetic canary and staging credential tests]
    E --> F{Functional and no-leak tests pass?}
    F -->|No| G[Fix permissions, consumer, logging, rotation]
    G --> E
    F -->|Yes| H[Canary rollout and rotate credential]
    H --> I[Old credential rejected by provider]
    I --> J[Remove old literal/env/argv paths]
    J --> K[Audit and review when configuration changes]
```

### 14.2. Migration Matrix by Exposure Point

| Legacy Pattern | Target When Suitable | Required Changes | Required Evidence |
| --- | --- | --- | --- |
| `ENV DB_PASSWORD=literal` in Dockerfile | Runtime secret manager/volume or workload identity | Remove literal, rebuild from clean source/cache, revoke old key | Final image/layer/build audit, old key revoked |
| `docker run -e DB_PASSWORD=literal` | File mount/identity, or tightly controlled temporary env | Update app to read path/identity and startup behavior | No literals in CLI/metadata per contract |
| Compose `environment: TOKEN: literal` in repo | Out-of-repo Compose `secrets` file source or provider | Host file permissions, `TOKEN_FILE` consumer, Git/CI scans | Repo scan, volume permissions, functional app tests |
| CLI `--token "$TOKEN"` | Stdin/file/credential helper if supported by tool | Update CLI command and job permissions | Canary absent from argv/xtrace/logs and auth passes |
| Docker `--build-arg TOKEN` | BuildKit `RUN --mount=type=secret` | Trusted `RUN` uses secret; untrusted `RUN` receives none | Build outputs/layers/caches/provenance verified in scope |
| Pod literal `env.value` | `secretKeyRef`, Secret volume, or identity | Keep values out of Git/PodSpec/audit exports | Sanitized RBAC/manifests and app tests |
| Long-lived Kubernetes `secretKeyRef` env | File projection + app reload, short-lived identity, or controlled rollout | Client rotation, readiness/grace lifecycle | New key active, old key revoked, no leaks |
| Logging raw headers/config | Structured logs with field allowlist + collector sanitization | Fix middleware, SDK errors, and log pipeline | Fake headers absent from stdout through log exports |

**Never assume switching from env to files is universally safer.** Env carries process/container metadata risks, while files carry mount/permission/backup/inspection risks, and both remain readable by a compromised process. Choose according to threat model and app capabilities. When consumers cannot yet be modified, `secretKeyRef` env paired with RBAC/TTL/log hardening can serve as a time-boxed interim control with an owner and tests.

### 14.3. Controlled Cutover/Rotation

Example when a database permits old and new credentials concurrently during an approved window:

1. Issue a **new credential with equal or narrower permissions**, defined TTL, and owner.
2. Ensure the consumer supports **the new credential path** without logging contents.
3. Deploy a canary using the new credential; test functionality, logs/CI artifacts, and authorization.
4. Roll out gradually while monitoring auth errors, latency, request failures, running jobs, and dependent apps.
5. Once evidence confirms the old token is unused, **revoke the old token at the provider**; verify rejection safely without printing values.
6. Check scheduled jobs, sidecars, init containers, backup agents, and recovery workflows for remaining old token usage.

If a **real** credential is confirmed leaked outside authorized boundaries, prioritize **emergency IR revoke/rotate** over keeping a long overlap for a smooth rollout. Some cutovers require controlled downtime to halt misuse.

### 14.4. Rollback Must Never Reintroduce Old Secrets

Application rollbacks must preserve clean images and approved secret-reading methods—**never restore images/manifests holding old tokens** or re-enable revoked keys. If an older version lacks Secret file support, use an intermediate bridge version or a **fresh, narrowly scoped** token under a time-bound exception. Inspect startup, batch jobs, migration scripts, init containers, shutdown hooks, and error paths: moving the main app to a volume while leaving a literal `env.value` on an init container is an incomplete migration.

### 14.5. Go/No-Go Decision Criteria

| Decision | Illustrative Criteria |
| --- | --- |
| **GO** | Consumer reads new source; RBAC/permissions/rotation pass; canary absent from tested channels; rollback ready |
| **CONDITIONAL_GO** | Approved exception for known risk, clear canary scope/expiry/compensating controls; no uncontained production secret exposure |
| **NO_GO** | Untrusted PR receives release keys; real secret still in image; private key appears in logs; rotation fails to revoke exposed credential; app fails to read new source |
| **INCONCLUSIVE** | Missing evidence: volume/CSI permissions, log exports, provider revocation/TTL, or runner trust remain unverified |

`CONDITIONAL_GO` is not a loophole to leave a publicly exposed, still-valid credential active beyond risk appetite. Risk owners and IR authorities approve exceptions—never individual workers or a single scanner output.

## 15. Capstone Practice: `invoice-api` Token Leak Through CI and Logs

### 15.1. Hypothetical Context

A development team deploys `invoice-api` to Kubernetes. The service calls a payment API, queries a database, and writes results to a volume. CI builds the image, scans vulnerabilities, generates an SBOM, pushes via a private registry, and releases to staging/production. The team observes several **hypothetical** indicators without sufficient evidence yet to confirm whether production credentials actually leaked:

| ID | Observation | Missing Questions |
| --- | --- | --- |
| `F1` | Dockerfile uses `ARG PACKAGE_TOKEN` and `RUN` consumes it | Where does the token expand? Is it in build history/cache/logs/provenance? |
| `F2` | CI enabled `set -x` during auth failures | Did the trace print the expanded value, and who reads/exports logs? |
| `F3` | Build context once contained `.env` with test/prod config | Did the file enter image layers, Git history, or CI artifacts? |
| `F4` | Old manifests declared literal `env.value` | Were real values stored in GitOps/Pod API/audits? |
| `F5` | Middleware debug-logs all HTTP headers | Do `Authorization` and `Cookie` reach stdout/SIEM/alerts? |
| `F6` | `invoice-api` runs non-root UID with read-only rootfs | Can the app still read tokens in memory/env/logs under legitimate permissions? |
| `F7` | Developers have CI log read access without `get secrets` | Is there an indirect path to read credentials via CI/logs? |
| `F8` | Team wants to migrate env to Secret volumes | Does the app support `*_FILE`, `fsGroup`/UID, and rotation yet? |
| `F9` | Release token has registry-wide push access | Can it be scoped to one repo/TTL and isolated from PRs in a protected job? |
| `F10` | Someone proposes `kubectl exec -- env` for a screenshot | Is there a safe verification method that never prints raw credentials? |

**Objective:** replace risky designs by keeping secret values out of env, argv, logs, and build artifacts while maintaining functionality. All lab exercises use **inactive dummy canaries** and mock backends; never retrieve, print, or transmit production credentials.

### 15.2. Learner Tasks

1. Identify **assets and actor T0**: PR contributor, CI runner, release signer, developer log viewer, Kubernetes Pod reader, app process, Docker/CRI daemon, and payment/DB providers.
2. Diagram **CI secret store -> build step -> image/registry** and **Kubernetes Secret -> Pod -> app -> backend**, marking where secrets may copy into env, argv, logs, history/caches, and traces.
3. For `F1`–`F10`, label `CONFIRMED`, `SUSPECTED`, or `UNKNOWN`; state missing evidence without guessing unauthorized use.
4. List at least **six specific leak paths**, authorized readers on each path, and impact based on credential scope.
5. Redesign the Dockerfile: BuildKit secret mount for private dependencies **only in trusted steps**, no `ARG`/`ENV` tokens or copying secret files into layers.
6. Design the Kubernetes Deployment using Secret files (or workload identity if supported), non-root UID, read-only Secret mount, and `automountServiceAccountToken: false` if the K8s API is unused; explain rotation and file permissions.
7. Fix middleware and error handling: structured logs with field allowlists, no full headers, request bodies, raw DSNs, credential-bearing exceptions, or process environments.
8. Separate CI PRs from protected releases across runner identity, Docker socket/cache, registry tokens, signing keys, and secret injection scope.
9. Write **positive/negative tests** with synthetic canaries covering stdout, CI output, exported logs, trace attributes, image config/layers, PodSpec literals, and credential rotation.
10. Draft an IR playbook for when a **production token** is confirmed in logs: containment, revoke/rotate, credential blast radius, reader access, exports/backups, provider audits, monitoring, and postmortem.
11. Issue a `GO`, `CONDITIONAL_GO`, `NO_GO`, or `INCONCLUSIVE` decision with evidence, confidence, risk owner, and expiration date.

### 15.3. Analyzing Three Anti-Patterns

**Dockerfile using ARG/ENV for credentials (prohibited for release):**

```dockerfile
# SIMULATED ANTI-PATTERN ONLY. DEMO_FAKE_* holds no authentication value.
FROM example/node-runtime:tag
ARG PACKAGE_TOKEN=DEMO_FAKE_CANARY_NOT_VALID
ENV PAYMENT_TOKEN=DEMO_FAKE_CANARY_NOT_VALID
WORKDIR /app
COPY . .
RUN echo "debug token=$PACKAGE_TOKEN"
CMD ["node", "server.js"]
```

Issues to spot: `ARG`/`ENV` and `RUN` can replicate tokens into config/history/logs/caches; `COPY . .` can pull `.env` into the build; **build-time package credentials** and **runtime payment credentials** are unseparated. Removing `ENV` at the end of the Dockerfile **does not ensure** copies in layers/history disappear. Migrate to BuildKit secret mounts and runtime Secret files/identities, then scan all authorized artifacts.

**CI using shell xtrace when calling an API (never run with real credentials):**

```bash
# ANTI-PATTERN; do not execute where real tokens exist.
set -x
# curl -H "Authorization: Bearer $PAYMENT_TOKEN" https://example.invalid/api
set +x
```

Even without `$PAYMENT_TOKEN` as a YAML literal, shell expansion places it into argv and traces. Fix: avoid calling production APIs in build steps when unneeded; use mock test services, tools supporting stdin/file/identity, disable debug tracing in secret-scoped steps, check output/error logs, and restrict egress.

**Middleware logging all HTTP headers (never use in production):**

```python
# ANTI-PATTERN: dumping headers can log Authorization/Cookie.
logger.debug("all_headers=%r", dict(request.headers))

# BETTER APPROACH: log only approved fields.
logger.info("payment_api_request_finished", extra={
    "provider": "mock-payment-service",
    "route": "/v1/payment/authorize",
    "status_code": response.status_code,
    "duration_ms": elapsed_ms,
})
```

This Python snippet illustrates the principle; `logger`, `request`, `response`, and `elapsed_ms` are undefined here. Learners must also review HTTP client SDKs, exception handlers, tracing, proxy access logs, and collector pipelines; fixing one debug line **does not prove** every channel is clean.

### 15.4. Test Matrix for `invoice-api`

| Test | Valid Control | Expected Result | Pitfall to Avoid |
| --- | --- | --- | --- |
| `LAB-01` | Mock API with disposable test credential | App authenticates via new delivery path | Successful auth alone does not prove clean logs |
| `LAB-02` | Trusted CI build with fake BuildKit secret | Canaries absent from inspected final artifacts/logs | Trusted `RUN` with mount can still read the secret |
| `LAB-03` | Request with fake Authorization header | Canary absent from stdout/SIEM exports/alerts | Log UI masking does not guarantee clean raw storage |
| `LAB-04` | Non-root Pod + fake Secret file | Process reads file under proper permissions without privileged mode | RCE in the process can still read granted files |
| `LAB-05` | Mock untrusted PR job | Receives no protected signing/registry keys or sockets | Stdout masking alone is not identity isolation |
| `LAB-06` | Rotation on mock provider | New credential works, old credential rejected | Volume file updates do not auto-refresh app memory |
| `LAB-07` | Fake incident detection | Alert routes to owner; report attaches no raw tokens | Never trigger real incidents to drill IR |

### 15.5. Decision Guidance for Scenarios

| Observed Result | Action and Decision |
| --- | --- |
| Active production token written to broadly readable logs | Trigger **IR immediately**, revoke/rotate token, restrict log access, investigate impact |
| Only fake token found in test logs | Fix logging and retest; do not declare a production leak without evidence |
| Secret file unreadable due to UID/`fsGroup` | `NO_GO` for that deployment; fix permissions/CSI/consumer without enabling privileged |
| Untrusted PR job receives release key | `NO_GO` under current trust boundary; isolate identities/runners and re-evaluate |
| Unknown whether token resides in images/caches/CI exports | `INCONCLUSIVE`, gather controlled evidence; prepare rotation if real token exposure is plausible |
| IAM/TTL/CI isolation and no-leak tests pass within scope | Consider `GO` for canary with owner, rollback, and monitoring |

### 15.6. Grading Rubric

| Criterion | Passing Standard |
| --- | --- |
| **Understanding leak paths** | Distinguishes env, argv/history, CI/build metadata, logs/telemetry, and mounted files |
| **Threat model** | Actor/T0, token scope, blast radius, confirmation status, and trust boundaries clear |
| **Build/CI** | No `ARG`/`ENV`/copy of tokens into images; BuildKit secrets scoped to step; PR/release isolation |
| **Kubernetes** | Proper RBAC/Secret volumes/file permissions/rotation; no literals in PodSpec |
| **Application** | No env/header/DSN dumps, minimal child process env, allowlisted log fields |
| **Validation** | Synthetic canary tests, expected/observed, evidence containing no raw credentials |
| **Response** | Revoke/rotate and investigate copies/misuse rather than merely deleting log messages |

## 16. Common Misunderstandings and Operational Mistakes

### 16.1. Unqualified Claims

| Incorrect or Incomplete Claim | Why It Is Wrong | How to Design or Verify |
| --- | --- | --- |
| "`ENV TOKEN=value` exists only at runtime." | `ENV` enters image config and persists across layers/runtime | Never bake secrets; inspect final config/layers and rotate old tokens |
| "`ARG TOKEN` is safe because it is not in image ENV." | Build args can surface via build metadata/history/provenance/logs | Use BuildKit secret mounts and verify builders/caches/outputs |
| "Copying a private key into an image and running `rm` removes it." | Prior layers and build caches can retain the key | Never `COPY` keys; use secret/SSH mounts in needed steps, revoke if exposed |
| "`docker run -e TOKEN=...` is visible only to the container." | Command literals, daemon metadata, and process env can retain it | Use lower-exposure channels and protect Docker API/metadata |
| "Using `docker run -e TOKEN` prevents leaks." | Removes literal from argv, yet container env/config and children still get the value | Evaluate exact channels; consider files/identities, TTL/rotation |
| "`--env-file` is a secret manager." | Files can enter repos, backups, CI artifacts, and values enter process env | Secret manager/permissions/CI scoping; never commit env files |
| "Kubernetes `SECRET` means encryption." | `data` uses base64; at-rest encryption requires separate configuration | Verify encryption at rest, RBAC/API/audit/node controls |
| "Using `secretKeyRef` hides the token from the app." | Kubelet injects the **value** into the process environment | Scope token, avoid env dumps, consider volumes/identities |
| "Using a Secret volume stops RCE from reading the token." | App is authorized to read the file; an attacker compromising the app inherits that access | Limit roles/TTL, apply app/network controls and detection |
| "A `0400` Secret file always works safely for non-root Pods." | File may be root-owned and unreadable by non-root processes | Verify owner/group/`fsGroup`/CSI/LSM; use tightest **readable** mode |
| "`fsGroup` fixes permissions identically on all Secret/CSI files." | Behavior varies by volume type, CSI driver, and runtime | Test in practice; never default to wide `chmod`/`chown` |
| "Updating a Kubernetes Secret immediately updates Pod env." | Existing process env does not self-refresh | Rollout/restart or switch app to tested file/identity refresh |
| "Secret volume updates are instantaneous." | Kubelet sync/updates have latency, apps cache values, and `subPath` has limits | Measure propagation, implement app reload, verify old-key revocation |
| "A developer without `get secrets` cannot obtain credentials." | Pod creation/exec/logs or CI exports can provide indirect paths | Audit workloads, logs, Pod access, admission, and end-to-end RBAC |
| "`USER 10001`/rootless makes env confidential." | App processes still read env and can log or exfiltrate tokens | Combine runtime hardening **with** secret scope, egress, and app security |
| "Using `$TOKEN` instead of a literal prevents argv exposure." | Shell expansion still passes the value into child CLI argv | Use stdin/credential files/SDKs where supported |
| "Disabling shell history is sufficient." | Argv, xtrace, logs, images, and process env remain exposed | Change delivery channel, restrict access, and redact audits |
| "CI masking blocks every secret." | Encoded/split/unregistered values and other artifacts can still leak | Field allowlists, log tests, CI isolation, short TTLs |
| "Not seeing a token in the dashboard means storage is clean." | UI masking can differ from raw storage/exports/backups | Verify pipelines/artifacts per policy and IR |
| "Logging all headers makes debugging fastest." | Captures Authorization/Cookie/keys across downstream systems | Log route/status/request ID and redact at source |
| "Secrets in URL queries are fine over HTTPS." | HTTPS protects transit, not logs, traces, or history | Keep tokens out of URLs whenever headers/identities are supported |
| "Rotating a token in Vault erases old logs." | Rotation invalidates credentials once revoked at the provider; log copies persist | IR containment, revocation, copy handling, and auditing |
| "Deleting an image tag removes the secret from the registry." | Digests, layers, caches, mirrors, and pulled hosts may retain copies | Revoke first, remove artifacts, and scan authorized sources |
| "A scanner finding proves credential misuse." | False positives exist and API usage evidence is separate | Confirm identity, exposure scope, provider audits, and confidence |
| "To test for leaks, print the real token and grep for it." | Testing itself creates copies in logs, queries, and tickets | Use inactive canaries, metadata/fingerprints, and restricted IR workspaces |
| "Secret files are always safer than env and need no review." | Files still face owner/mount/backup/debug risks and require app reread | Choose by threat model, permissions, rotation, and IAM |

### 16.2. Diagnosing a Secret Delivery Failure

When a Pod uses a Secret file yet the app fails DB connections, **do not immediately read and print the full secret**. A triager should distinguish:

1. **Source:** Was the Secret resource provisioned with the exact name, namespace, and key? Are provider/CSI policies blocking it?
2. **Mount:** Does PodSpec have the right volume, `mountPath`, projection, and events? Does the file exist with the expected mode/UID/group (inspect metadata only)?
3. **Consumer:** Is the app reading `DB_PASSWORD_FILE` or still looking for `DB_PASSWORD`? Is it caching stale credentials?
4. **Credential at provider:** Is the credential active with the right scope, role, audience, TTL, and IP/mTLS/network policies?
5. **Actual error:** Does the DB/API report authentication failure, network timeout, TLS failure, file permission error, or DNS failure? Do not blame every connection error on "bad Secret."
6. **Observability:** Do logs include error categories and request IDs? Did exceptions accidentally print raw DSNs or secrets?
7. **Fix:** Correct the path, permissions, identity, or rotation; test in mock/staging and monitor canary. Never enable privileged mode, `chmod 777`, or `kubectl exec -- env` to bypass boundaries.

### 16.3. Exceptions Require Time Bounds and Accountability

A legacy app supporting only env passwords may not be immediately refactorable; a CLI lacking stdin/file support may temporarily force another method. Exceptions must never simply state "logs are masked so it is safe." Document **app/secret identity, authorized actors, exposure channel, credential scope/TTL, compensating controls, migration plan, owner, risk approver, expiration date, and test evidence**. If an active secret has actually leaked, **never use an exception to delay mandatory IR**.

```yaml
# Governance worksheet, contains no credentials.
exception_id: EX-SECRET-ENV-EXAMPLE-01
workload: legacy-payment-client
reason: client_library_only_supports_environment_credential
affected_secret_identity: secret-manager-reference-only
scope: staging-only
expiry: REPLACE_WITH_APPROVED_DATE
compensating_controls:
  - short_lived_test_only_token
  - restricted_log_and_debug_access
  - no_shell_xtrace_or_environment_dump
  - isolated_runner_and_network_allowlist
  - monitoring_for_credential_use
remediation: update_client_to_support_file_or_workload_identity
owner: application-security
risk_approver: designated-risk-owner
decision: PENDING_APPROVAL
```

Even under an exception, protecting Docker/Kubernetes API access, Secret resource permissions, and log pipelines remains **mandatory under organizational policy**. Any action relaxing host privileges or opening log access requires separate review.

## 17. Pre-Release, Deployment, and Incident Closure Checklists

### 17.1. Scope, Actors, and Credential Permissions

- [ ] Secrets are inventoried by **source, consumer, owner, TTL, scope, environment, and revoke/rotate method**; no raw values stored in inventory.
- [ ] Initial actors (PR contributor, CI runner, app RCE, Docker admin, Pod/log reader) and their effective permissions are defined.
- [ ] Each secret is issued only to workloads/jobs requiring it; **test, staging, and production** do not needlessly share privileged credentials.
- [ ] Rootless/non-root, user namespaces, Docker sockets, Pod RBAC, ServiceAccounts, and cloud IAM are reviewed **as separate layers**, never treating non-root as secret isolation.
- [ ] Egress/API paths usable by an actor holding the credential are identified without inferring scope from token names.

### 17.2. Dockerfiles and Build Pipelines

- [ ] No passwords, tokens, or private keys in `ENV`, `ARG`, or literal `RUN` commands in Dockerfiles.
- [ ] No `COPY` embedding `.env`, token-bearing `.npmrc`, SSH/private keys, or secret manager exports into image layers.
- [ ] `.dockerignore` and selective `COPY` allowlists are in place; image config, history, layers, and caches are scanned per policy.
- [ ] BuildKit secret/SSH mounts appear only in **required `RUN`/trusted stages**; build steps neither log, copy, nor exfiltrate tokens.
- [ ] CI PR jobs never receive registry push/signing keys and do not share release Docker sockets, `$HOME`, or caches holding credentials.
- [ ] Logs from builds, dependency managers, and scanners never print credential URLs, auth headers, secret files, or expanded shell values.
- [ ] Images use pinned digests, scan/SBOM/provenance/signing, and scoped registry policies; on leaks, revoke first and rebuild/remediate artifacts afterward.

### 17.3. Env, CLI, Container API, and Filesystem

- [ ] Avoid passing literal credentials in CLI argv, shell history, remote command strings, or `docker run -e KEY=value` when safer channels exist.
- [ ] Use stdin, credential helpers, Secret files, or workload identity **as supported by tooling**; never assume every CLI supports a given flag.
- [ ] Shells/CI do not enable `set -x` in secret-scoped steps; never dump `env`, `printenv`, `set`, process environments, or full Docker inspect output to logs.
- [ ] Container metadata, image config, and PodSpec contain no literal secrets outside reviewed exceptions; Docker/CRI sockets and API access are protected.
- [ ] Processes receive only required environment variables; subprocesses, SDKs, and plugins do not inherit unrelated credentials.
- [ ] Secret file mounts are read-only with permissions matching UID/GID/group/LSM; volume/CSI paths are verified in real environments.
- [ ] Secrets are not written into `$HOME`, tmp/cache, core/heap dumps, debug artifacts, or container writable layers outside managed plans.

### 17.4. Kubernetes Secrets, IAM, and Rotation

- [ ] Base64 `data` **is not treated as encryption**; etcd encryption at rest, API TLS, RBAC, and auditing are verified.
- [ ] `get/list/watch secrets` permissions are narrow; `create/update Pods/Deployments`, `exec`, ephemeral debug access, and indirect paths are reviewed.
- [ ] No literal credentials in `env.value` across PodSpec, Helm, or GitOps; where `secretKeyRef` is used, teams understand the process receives the secret as env.
- [ ] When using Secret volumes, the app reads from files with a tested reread/reload plan; `subPath`, provider/CSI behavior, and propagation latency are tested.
- [ ] When using env injection, controlled rollouts/restarts and post-rotation revocation tests for old credentials are in place.
- [ ] Dedicated ServiceAccounts and least-privilege cloud IAM; `automountServiceAccountToken: false` when workloads do not need the Kubernetes API.
- [ ] Registry pull/push/signing and DB credentials have **distinct scopes/TTLs**, never sharing one broad token across roles.

### 17.5. Logging, Detection, and Incident Response

- [ ] Apps, middleware, SDKs, and proxies use structured logs with **field allowlists**, omitting Authorization/Cookie headers, secret-bearing bodies, raw DSNs, full envs, or credential-leaking exceptions.
- [ ] Log collectors/SIEM/DLP add sanitization, restrict view/export/retention permissions, and never confuse UI masking with cleaning raw storage.
- [ ] Synthetic canaries/inactive test fixtures exist; absence tests run across stdout/stderr, CI output, traces, exported logs, and notifications within scope.
- [ ] Runtime/CI/audit logs carry sufficient investigative metadata (actor, workload, image digest, permitted key ID, action, request ID, timestamp) without raw tokens.
- [ ] Alerts exist for secrets in layers/logs/CI, anomalous registry privileges, token/SA misuse, and approaching credential expirations.
- [ ] Leak playbooks assign **owners and revocation authority**, covering containment, rotation/cutover, access investigation, copies in logs/caches/artifacts, evidence protection, and postmortems.
- [ ] Confirmed real secret leaks are never marked resolved simply because a log line was deleted or a masking rule was added.
- [ ] Every test and incident ticket records `expected/observed`, environment, evidence reference, and confidence, **with zero real secrets stored in reports**.
- [ ] Exceptions specify scope, expiration, approver, and remediation, and are re-evaluated whenever images, CI, Pods, secret stores, identities, or log pipelines change.

## Technical References

When implementing across different platform versions, verify against official documentation and **test on the target runtime/cluster**, especially for BuildKit secrets, Docker Compose secrets, and Kubernetes Secret volume updates:

1. [Docker Build secrets and SSH mounts](https://docs.docker.com/build/building/secrets/).
2. [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/).
3. [Docker Compose — use secrets](https://docs.docker.com/compose/how-tos/use-secrets/).
4. [Kubernetes — Secret concept and security notes](https://kubernetes.io/docs/concepts/configuration/secret/).
5. [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/).
6. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).
7. [OWASP Cheat Sheet — Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
8. [OWASP Cheat Sheet — Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## Conclusion

**Secrets can leak even when containers run non-root, rootless, with read-only filesystems, and scanned images.** Three channels require strict control: **environment variables** (process memory, child inheritance, runtime metadata), **command lines** (literal history, shell expansion, argv, debug traces), and **logs** (application, CI, proxy, collector, SIEM, exports, alerts). Although their access boundaries differ, any of them can turn a credential intended for a single consumer into data readable by many unintended users and systems.

In `DEVSECOPS_CONTAINER_SECURITY`, the answer is neither "switch env to files" nor "mask tokens in the dashboard," but **minimize static credentials -> grant short-lived/scoped authority -> deliver via secret managers, workload identity, or tool-supported file/stdin channels -> keep values out of images, argv, and logs -> verify with synthetic canaries and negative tests -> monitor and revoke/rotate on exposure**. A trustworthy system must prove both that **the consumer operates properly** and that **credentials stay out of identified unintended channels**, backed by clear owners, evidence, and response plans for control limits.
