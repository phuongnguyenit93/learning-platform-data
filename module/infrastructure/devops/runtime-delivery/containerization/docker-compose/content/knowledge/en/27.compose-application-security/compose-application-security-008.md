# Controlling Access to the Docker Daemon and Registry Credentials

## Learning Objectives

Docker Compose helps development teams launch multi-container stacks from one set of configuration files, yet **running Compose is not automatically safe just because `compose.yaml` contains no passwords**. A person or CI runner might lack permission to pull from a private registry while still holding control over the local Docker Engine. Conversely, a registry token permitted to pull images **does not** grant the token holder permission to start or delete containers on a daemon. Mixing those two privilege domains makes operating Compose applications prone to severe security gaps.

This lesson belongs to the **Compose Application Security** chapter of the `DEVOPS_DOCKER_COMPOSE` module. Its scope covers declaring and running multi-container applications—services, networks, volumes, environment variables, healthchecks, and secrets—in reproducible development, integration testing, and CI environments.

After this lesson, you will be able to:

1. Distinguish the **identity controlling the Docker daemon**, the **identity accessing the image registry**, and the **application identity inside containers**.
2. Explain why access to the Docker socket or Linux `docker` group membership typically confers **root-equivalent privileges on a host running a rootful Docker daemon**, not read-only observation rights.
3. Verify the active Docker context/endpoint before running `docker compose up`, `down`, `pull`, or data operations.
4. Evaluate local sockets, rootless Docker, SSH connections, and TLS remote daemons; recognize the danger of unauthenticated TCP Docker API endpoints.
5. Distinguish registry authentication from per-repository/tag authorization and `pull`/`push` permissions; apply short-lived, least-privilege tokens and revocation workflows.
6. Use `docker login --password-stdin`, `DOCKER_CONFIG`, credential stores/helpers, and `docker logout` safely without leaking tokens via terminals, Compose files, or CI logs.
7. Understand when Compose uses **Docker CLI** registry credentials to pull images and why `~/.docker/config.json` does not need to be mounted into application containers.
8. Build a Compose lab with an Nginx gateway, Python API, and smoke test; extend it with an optional Compose file to test pulling a private image without requiring credentials for base services.
9. Design CI workflows separating human/runner/registry privileges, controlling logs, tags/digests, runtime secrets, and image provenance.
10. Diagnose daemon `permission denied` errors, registry `unauthorized`/`denied` errors, wrong Docker contexts, broken helpers, image caches, and credential-leaking artifacts.
11. Establish access-control checklists, privilege-change workflows, and incident response plans when Docker socket or registry token exposure is suspected.

> Scope: Docker Compose v2 with Docker Engine; shell examples use Bash on Linux/macOS/WSL. Docker Desktop, rootless mode, credential helpers, and registry/CI providers vary across OSes, versions, and organizational policies. Diagnostic commands in this lesson **are not intended to grant extra daemon privileges** to users who lack them.

## 1. Three Identity Domains That Must Never Be Conflated

A Compose application typically involves three independent identities:

| Identity | Where Checked | Resulting Capabilities | Example |
|---|---|---|---|
| **User/CI runner controlling Docker daemon** | OS permissions on local socket, SSH/TLS identity, or endpoint policy | Create/delete containers, mount host data, access networks, control daemon images/volumes | Account `devops` permitted to talk to the build host's Docker Engine |
| **User/robot accessing image registry** | Registry authentication and authorization | `pull`/`push` images, read package metadata, delete tags per scope and policy | Robot token limited to `read:packages` or equivalent |
| **Process inside container** | Linux user/capabilities, app auth, network ACLs, runtime secrets | Call DB/APIs, read mounted files, execute application logic | API receiving DB secret and running unprivileged |

These privileges do not automatically transfer across domains:

- Logging into a registry **does not** let an OS account read `/var/run/docker.sock`.
- Having permission to run `docker ps` or `docker compose up` on a daemon **does not** authorize pulling images from a private repository.
- Granting a runtime secret to `api` in Compose **does not** mean the API process needs registry credentials once the image is pulled before container launch.
- Setting `user: "10001:10001"` on a container does not reduce the privileges of the operator controlling the daemon; daemon and container follow different privilege models.
- `profiles: ["debug"]` merely selects which services launch on a Compose call; profiles never authenticate who can talk to the daemon or registry.

### Control Flow vs. Image Pull Flow

~~~mermaid
flowchart TD
    User["Developer / CI principal"]
    CLI["Docker CLI + Docker Compose"]
    Context["Docker context / DOCKER_HOST<br/>socket, SSH, or TLS"]
    Engine["Docker Engine daemon"]
    Containers["Containers, networks,<br/>volumes, and mounts"]
    DockerCfg["DOCKER_CONFIG / credential helper"]
    Registry["Private image registry"]
    AppSecret["App inside container<br/>runtime secrets"]

    User --> CLI
    CLI -->|"controls daemon API"| Context
    Context --> Engine
    Engine --> Containers
    CLI -->|"reads credentials for pull/push"| DockerCfg
    CLI -->|"requests registry auth for image ops"| Registry
    Engine -->|"pulls/pushes image via registry with auth"| Registry
    Containers -->|"mounts only secrets granted to service"| AppSecret
~~~

This diagram is conceptual. How registry authentication is passed during `pull` or `build` depends on Docker CLI, daemon, builder, and registry; **do not infer that client credential files are automatically copied into the application container's filesystem**.

## 2. How Powerful Is Docker Daemon Access?

Docker Engine controls high-impact host resources: container runtimes, networks, images, volumes, and bind mounts. On a traditional rootful Linux daemon, a principal with broad Docker API access can spawn privileged containers, mount arbitrary host paths, or read data from sibling containers.

Therefore, **control over the Docker daemon is generally treated as root-equivalent trust on that host**, particularly for rootful daemons without additional authorization layers.

### 2.1. The Docker Socket Is Not Merely a Status Viewer

On rootful Linux, the common endpoint is:

~~~text
/var/run/docker.sock
~~~

Read-only inspection commands **to check permissions without altering them**:

~~~bash
id -nG
ls -l /var/run/docker.sock
docker context show
docker info --format 'ServerVersion={{.ServerVersion}}'
~~~

If a daemon command fails with:

~~~text
permission denied while trying to connect to the Docker daemon socket
~~~

that indicates **who is allowed to use the daemon** needs review, not a defect in `compose.yaml`. Never "quick-fix" it by opening the socket to all users or adding every CI runner/developer to the `docker` group.

**Never run `chmod 666 /var/run/docker.sock` as a normal workaround.** It can grant unrelated local users and processes sweeping Docker API access beyond policy.

### 2.2. The Linux `docker` Group Must Be Treated as Privileged

On standard rootful Docker Engine setups, members of the `docker` group communicate with the Docker socket without `sudo`. While convenient for `docker compose up`, that is not least privilege.

When deciding who joins the group, evaluate whether that principal may:

- Run containers mounting host paths?
- Read images, volumes, or containers belonging to other projects on the same daemon?
- Launch new containers with different users, capabilities, or mounts than production configs?
- Stop/delete running projects or disrupt sibling projects' networks/ports?
- Access credentials or build artifacts present on the host?

**Do not view `docker ps` access as truly read-only** when granted over the same socket/API capable of mutating resources. Some platforms add proxies or authorization plugins to restrict API endpoints, yet standalone Docker Engine does not provide per-service Compose RBAC to `docker` group members.

### 2.3. `sudo docker` Does Not Narrow Privileges Either

If a user lacks socket access, running `sudo docker compose ...` **exercises elevated administrative privilege**, not a "low-privilege" default. Organizations need clear policies on who may use `sudo`, who manages Docker, and which environments they may modify.

Avoid sprinkling `sudo` across CI scripts just to clear permission errors; a CI runner holding root-level daemon access should be treated as a privileged component and isolated from untrusted code.

### 2.4. Rootless Docker and User Namespaces Are Different Things

**Rootless mode** runs both the daemon and containers without system-root daemon privileges, reducing one class of risks if the daemon is abused. It carries its own constraints regarding cgroups, networking, storage, and OS support, and may not fit every workload.

**`userns-remap`** remaps container UID/GIDs while still allowing the daemon itself to run as root. Thus, `userns-remap` **is not equivalent** to a rootless Docker daemon and does not make a rootful Docker socket safe to hand out broadly.

Nor does rootless make total control over a rootless daemon harmless: an authorized principal can still control resources managed by that daemon/user, access sibling project data on that daemon, and disrupt workloads. Scope access by **resources and trust**, not merely the mode's name.

## 3. Risks of Mounting the Docker Socket Into Containers

A pattern common in admin helpers or "Docker-in-Docker-like" CI utilities:

~~~yaml
services:
  toolbox:
    image: example/toolbox:dev
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

This is a **risk pattern**, not part of a runnable lab. Once `toolbox` can talk to the socket, it can potentially control the host Docker daemon within that daemon's privilege boundary. Putting the tool behind a `debug` profile or running it only occasionally **does not** remove that capability once started.

A common misleading variant:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

The `:ro` suffix applies filesystem mount read-only semantics; **it does not restrict Docker API socket requests to read-only operations**. Writing to the socket filesystem node and sending state-mutating API calls are completely different layers.

### Alternatives to Consider

1. If you only need logs/status, collect them from the **trusted CI runner host**, without mounting the socket into app containers.
2. For builds, use dedicated builders with clear privilege boundaries instead of giving every job the entire host daemon.
3. When a tool genuinely requires the Docker API, use an isolated daemon, an endpoint-filtering API proxy, dedicated identities, and auditing—never rely on a "read-only socket" as policy.
4. Run untrusted CI workloads on **ephemeral** runners to limit cross-job contamination.
5. Avoid combining `privileged: true`, broad host mounts, and the Docker socket without explicit risk approval.

## 4. Select the Right Docker Context Before Acting

A single `docker compose down` can tear down stacks on **a completely different daemon** if your shell points at a remote context. That is both an operational hazard and an access-control issue.

Verification commands:

~~~bash
docker context ls
docker context show
docker version
docker info --format 'Engine={{.ServerVersion}} Name={{.Name}}'
~~~

**Security note:** server/context names may reveal internal infrastructure details. Do not publish raw `docker context inspect` or `docker info` output in public artifacts unnecessarily.

Factors affecting the target daemon:

- Active Docker context.
- `--context <name>` flag on the `docker` invocation.
- Variables such as `DOCKER_HOST`, `DOCKER_CONTEXT`, and corresponding TLS/SSH configs.
- Which machine/runner invokes the Docker CLI.

To prevent mistakes on sensitive operations, **explicitly specify the context in the command** and verify the responding daemon:

~~~bash
docker --context team-dev info --format 'Server={{.ServerVersion}}'
docker --context team-dev compose ps
~~~

`team-dev` is an illustrative context name; run it only if you have that context and authorization.

### 4.1. Remote Connections Over SSH

Example creating a context for an **organization-approved** host:

~~~bash
docker context create team-dev \
  --docker "host=ssh://devops@build-host.example.com"
~~~

SSH authenticates using the host's SSH configuration. The remote user still needs permission to talk to the Docker Engine on that machine. **Being able to SSH in does not imply Docker daemon access is properly scoped**; conversely, a remote user with Docker socket access can wield major privileges on that host.

Manage SSH keys, accounts, bastions/allowlists, and audits per organizational policy. Never copy personal SSH keys or all of `~/.ssh` into a container just to run Compose.

### 4.2. Remote Docker API Over TLS

Docker Engine can accept TCP connections protected by TLS / mutual TLS. Properly configured, clients verify the server and present client certificates. However, a client certificate authorized to control the daemon is a **high-privilege credential**, not merely "encrypted transport."

Never expose an unauthenticated plain-TCP Docker API, especially to the Internet just for convenient CI access. Unauthenticated plain TCP grants third parties direct host control.

With TLS, guard private keys, limit issuance, manage lifecycles/rotation, audit, and renew certificates. With both SSH and TLS, **daemon privilege scope remains the primary question**, not merely transport encryption.

### 4.3. Remote Daemons and Bind Mounts

A common Compose pitfall: bind mounts resolve against the **Docker daemon host's filesystem**, not automatically your local laptop when using a remote daemon. A `compose.yaml` with `./data:/data` can behave differently depending on context and path handling.

Never resolve mismatches by broadly mounting sensitive directories or loosening permissions arbitrarily. On remote setups, verify where data/volumes physically live and whether the operator has legitimate access.

## 5. Registry Permissions Are a Separate Domain

A **registry** stores images and metadata. Docker clients may need to authenticate to pull private images or push built images. Registries authenticate users/robots/tokens and enforce permissions per namespace/repository depending on the provider.

### 5.1. Not All Tokens Hold Equal Privileges

| Registry Permission | Purpose | Impact If Compromised |
|---|---|---|
| Pull / read-only | CI/dev pulls approved images. | Exposes private images/packages and layer contents; IP leakage. |
| Push / write | Build pipeline publishes images/tags. | Attacker can overwrite images/tags or inject malicious artifacts within scope. |
| Delete / admin | Manage repositories and packages. | Can delete tags/images or alter provider policies. |
| Broad account admin token | Spans many repos, workflows, and settings. | Blast radius extends far beyond one Compose project. |

**Principle:** Jobs running only `docker compose pull` never need `push` tokens. Image-publishing jobs should hold separate credentials scoped to exact repositories on trusted branches/workflows.

### 5.2. Registry Authentication Does Not Prove Image Trust

A successful `docker login` proves the client authenticated to the registry; it **does not prove** images lack vulnerabilities or weren't retagged. For testing/production, check:

- Pinning **verified digests** when immutable artifacts are required.
- Checking image provenance/signatures per system policy.
- SBOMs, vulnerability scans, and dependency update policies.
- Push permissions, protected tags, and release controls.
- Architecture (`linux/amd64`/`linux/arm64`) and exact selected image.

Tags like `:latest` or `:main` shift over time. Valid pull credentials do not guarantee tests are running the **exact approved image**.

### 5.3. Who Holds Credentials: Docker CLI or Container?

When running:

~~~bash
docker compose pull
docker compose up -d
~~~

Docker Compose / Docker CLI uses client registry credentials to perform image-pulling steps. Running application containers **do not normally need** registry usernames or passwords.

Never mount `~/.docker/config.json` into your API or gateway simply because their images are private. Registry credentials belong to **image distribution**, not runtime database access.

## 6. How Docker Registry Credentials Are Stored on Clients

Docker CLI config typically lives at:

~~~text
~/.docker/config.json
~~~

and can be redirected via `DOCKER_CONFIG`. It may specify:

- `auths`: per-registry authentication data.
- `credsStore`: default external credential helper.
- `credHelpers`: per-registry credential helpers.

Illustrative structure **containing no credentials**:

~~~json
{
  "auths": {},
  "credsStore": "osxkeychain",
  "credHelpers": {
    "registry.example.com": "pass"
  }
}
~~~

This is **illustrative only**, not portable verbatim across every OS. Helpers work only when the corresponding helper binary/backend is installed and configured. Different OSes use different backends.

### 6.1. Base64 Is Not Secret Encryption

Without an active credential store/helper, `auth` entries inside `config.json` may store base64-encoded username/password or token strings as Docker records credentials. **Base64 is merely encoding**, not encryption.

Never:

- Commit `~/.docker/config.json` or copy it into CI repos.
- Bake it into a Docker image via `COPY`.
- Attach a config file containing `auths` to issues or Slack when debugging login errors.
- Print its contents into CI artifacts unredacted.
- Sync Docker config directories onto shared machines as a shortcut.

Prefer supported credential stores/helpers and protect OS user files appropriately. A temporary `DOCKER_CONFIG` directory reduces long-lived local credential persistence, yet **does not replace narrow token scopes and revocation workflows**.

### 6.2. `DOCKER_CONFIG` Only Changes Where Docker CLI Looks for Config/Credentials

~~~bash
export DOCKER_CONFIG="/path/to/approved/docker-config"
docker context show
docker compose pull
~~~

The path above is **illustrative**. `DOCKER_CONFIG` is not itself a credential; it selects the config directory used by Docker CLI. Pointing elsewhere can hide existing credential helpers, configs, or contexts and alter command behavior.

In CI, ensure `login`, `pull`, and `push` steps share **the same `DOCKER_CONFIG`**, Docker context, and registry host. Never assume "docker login succeeded earlier" if a later step runs under a different user, `$HOME`, or config path.

## 7. Logging Into Registries Safely

### 7.1. Prefer Tokens and `--password-stdin`

Recommended syntax:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
~~~

`registry.example.com` is an illustrative address; the command succeeds only with a real registry and valid token. Fetch tokens from a secret manager or CI credential provider; never embed literal tokens in Git scripts.

**Why avoid passing passwords/tokens as CLI arguments?** Using `docker login -p <token>` can expose the credential in shell history, process argument lists, CI command echoes, or logs. `--password-stdin` keeps the password off CLI arguments, though **it does not prevent leaks** if shell tracing is enabled or pipelines print environment variables.

Before handling secrets:

- Disable `set -x` / shell tracing.
- Never run `echo "token=$REGISTRY_TOKEN"`.
- Avoid putting tokens in URL query strings or build args.
- Use least-privilege, short-lived credentials.
- Never pass registry tokens into app containers just because the daemon needs to pull images.

### 7.2. `docker logout` Does Not Revoke Tokens Server-Side

~~~bash
docker logout registry.example.com
~~~

`logout` removes locally stored client login details for that registry (depending on credential store/helper behavior). It **does not invalidate** the token on the registry server, nor erase copies leaked elsewhere.

If credential exposure is suspected, **revoke/rotate the token at the registry provider** and review audit logs. `logout` is solely local client hygiene.

### 7.3. Registry Hostname and Repository Permissions Must Match

Logging into `ghcr.io` does not grant access to every GitHub Container Registry repository. Logging into registry A grants nothing on registry B. Pulling private images requires all of:

1. Exact registry hostname matching the image reference.
2. Valid, unexpired credentials.
3. `pull`/read scope on the specific repository/package.
4. Existing, accessible image reference, tag, or digest.
5. Docker CLI/builder reading the matching credential config and context.

A `denied` error is often **missing authorization**, not a wrong password. Never "fix" it by issuing organization-wide admin tokens before finding which permission is missing.

## 8. Local Compose Lab Without Real Registry Credentials

For reproducible hands-on practice, build a two-tier app:

- `gateway`: Nginx serving a static page at `/` and proxying `/api/` to the API.
- `api`: Python HTTP server publishing no host port, with a healthcheck.
- `smoke`: Job under profile `tests` verifying gateway/API over the Docker network.
- `appnet`: Internal network; only `gateway` publishes host loopback.
- **No Docker socket mounts** on any service.

The lab illustrates that `docker compose up` requires **daemon permissions**, while public images require no private registry credentials. Afterward, an **optional** Compose override references a private image so you can test registry access separately.

### 8.1. Structure

~~~text
daemon-registry-lab/
├── compose.yaml
├── compose.private.yaml
├── .env
├── site/
│   └── index.html
├── nginx/
│   └── default.conf
├── app/
│   └── server.py
└── scripts/
    └── private-pull.sh
~~~

In this lesson, run `scripts/private-pull.sh` **only if** you have access to an organizational private registry/repository and test permissions. It is not required to complete the core lab.

### 8.2. Python API (`app/server.py`)

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

REVISION = os.environ.get("APP_REVISION", "dev")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.respond(200, {"status": "ready"})
        elif path == "/version":
            self.respond(200, {"revision": REVISION})
        else:
            self.respond(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on :8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API intentionally holds **no** registry credentials, uses no Docker socket, and needs no container root privileges to bind port 8000.

### 8.3. Nginx Config (`nginx/default.conf`)

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location /api/ {
        proxy_pass http://api:8000/;
        proxy_set_header Host $host;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

`/api/version` from the browser reaches `http://api:8000/version` across `appnet`. The host needs no published port 8000 for the API.

### 8.4. Static Page (`site/index.html`)

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Daemon & registry security lab</title>
</head>
<body>
  <h1>Docker Compose: Daemon and Registry Are Two Separate Privilege Domains</h1>
  <pre id="result">Loading...</pre>
  <script>
    fetch("/api/version")
      .then(response => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(data => {
        document.getElementById("result").textContent =
          JSON.stringify(data, null, 2);
      })
      .catch(error => {
        document.getElementById("result").textContent =
          "Request failed: " + error.message;
      });
  </script>
</body>
</html>
~~~

Uses `textContent` to display JSON rather than injecting responses into HTML in XSS-prone ways.

### 8.5. `.env` File

~~~dotenv
WEB_PORT=8080
APP_REVISION=demo-v1
~~~

These are **non-sensitive** values. Never use `.env` in a shared repo to store registry passwords, Docker daemon admin tokens, or SSH private keys.

### 8.6. Base Compose (`compose.yaml`)

~~~yaml
name: daemon-registry-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    environment:
      APP_REVISION: "${APP_REVISION:-demo-v1}"
      PYTHONDONTWRITEBYTECODE: "1"
    volumes:
      - ./app/server.py:/app/server.py:ro
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    networks:
      - appnet
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  gateway:
    image: nginx:1.27-alpine
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site:/usr/share/nginx/html:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    networks:
      - appnet
    depends_on:
      gateway:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import urlopen

        with urlopen("http://gateway/api/version", timeout=5) as r:
            payload = json.load(r)
        assert payload["revision"] == "demo-v1", payload
        print("smoke passed")

networks:
  appnet:
~~~

**This configuration separates the two privilege layers, though it is not production-complete:**

- `user: "65534:65534"`, `read_only`, `cap_drop`, and `no-new-privileges` restrict API process privileges; they **do not** weaken the Docker daemon privileges of whoever runs Compose.
- Gateway has no Docker socket mount and no registry tokens.
- Only gateway publishes host port `127.0.0.1:8080`; API and tester talk over `appnet`.
- `smoke` uses profile `tests` so it stays inactive on default `up`, though profiles **are not an authorization mechanism**.
- `APP_REVISION` is merely a demo label, not signed versioning. Real apps should derive revisions from build artifacts and image digests.
- The lab is **intentionally stateless**: no DB volume is needed to demonstrate daemon/registry separation. Real stacks with volumes and runtime secrets must enforce separate access controls on both.
- Default Nginx images may require different write/temp permissions than the API; for example, do not apply `read_only: true` to `gateway` without checking Nginx temp/cache paths.

### 8.7. Checking Daemon Access and Starting the Stack

From `daemon-registry-lab`:

~~~bash
docker context show
docker info --format 'EngineVersion={{.ServerVersion}}'
docker compose config -q
docker compose up -d
docker compose ps -a
docker compose port gateway 80
~~~

If `docker info` fails with a socket permission error, **stop here** and contact your environment administrator to verify permissions. Valid registry tokens will not resolve daemon permissions.

In an authorized environment, test from the host:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/version
~~~

Expect `/api/version` to return JSON with `"revision": "demo-v1"` given the sample `.env` and no overriding shell vars.

Run the smoke test:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Expected:

~~~text
smoke passed
~~~

If the test fails while `gateway` is healthy, inspect `docker compose logs --tail=100 gateway api`, endpoints, and `APP_REVISION` in the resolved model. **Never grant broader Docker daemon access just to paper over a failing assertion.**

## 9. Adding a Private-Image Service Without Breaking the Public Lab

Create **`compose.private.yaml`**:

~~~yaml
services:
  private_probe:
    profiles: ["private"]
    image: "${PRIVATE_IMAGE:?Set PRIVATE_IMAGE to an approved private image reference}"
    networks:
      - appnet
~~~

This file serves solely to **test the image pull step**; do not assume an arbitrary private image has a suitable command to run as a container. Thus the lab does not instruct running `up private_probe`.

**Why separate into another file?** Compose interpolates variables across the loaded model. Putting `image: "${PRIVATE_IMAGE:?…}"` into the base `compose.yaml`—even behind a profile—can cause `docker compose config -q` to fail whenever the variable is unset. Separating files keeps the public lab independent of `PRIVATE_IMAGE` and credentials.

Example image reference (a placeholder only, **not a confirmed existing repository**):

~~~text
ghcr.io/your-org/your-private-probe@sha256:<verified-image-digest>
~~~

Replace with an image in a registry where you genuinely hold `pull` permissions; verify the digest matches the right manifest/platform. Never guess digests or use a push-capable token when pulling is all you need.

### 9.1. Validating the Extended Model

Once a valid `PRIVATE_IMAGE` variable is exported:

~~~bash
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private config -q
~~~

This validates the model only; **it does not prove registry credentials are valid** and pulls nothing.

### 9.2. Testing Pull Permissions

~~~bash
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private pull private_probe
~~~

This invokes Docker CLI/Compose and the active daemon to pull the image using client registry auth/authz. On failure, consult the `unauthorized`/`denied` diagnostic table rather than mounting the Docker socket onto `private_probe`.

**Never use default `docker compose up -d` from the public lab to "verify private registry access"**: it does not pull `private_probe` in the unloaded override file. Even if a private image is already cached locally, `up` is not valid proof that your current token still permits pulling from the registry.

## 10. Logging In and Pulling with a Temporary `DOCKER_CONFIG`

On an authorized workstation, you can practice pulling **without hardcoding tokens into files**. Create `scripts/private-pull.sh`:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

# REGISTRY_HOST, REGISTRY_USER, PRIVATE_IMAGE are not secrets.
: "${REGISTRY_HOST:?Set REGISTRY_HOST (e.g. ghcr.io)}"
: "${REGISTRY_USER:?Set REGISTRY_USER}"
: "${PRIVATE_IMAGE:?Set PRIVATE_IMAGE}"

# Demo assumes default Docker context so it does not switch daemons silently.
# A temporary DOCKER_CONFIG will not contain the user's custom contexts.
active_context="$(docker context show)"
if [ "$active_context" != "default" ] ||
   [ -n "${DOCKER_HOST:-}" ] ||
   [ -n "${DOCKER_CONTEXT:-}" ]; then
  echo "Demo requires default context and no Docker endpoint override" >&2
  exit 2
fi

# Create an isolated Docker client config directory for this run only.
umask 077
temp_config="$(mktemp -d)"
chmod 700 "$temp_config"
export DOCKER_CONFIG="$temp_config"

cleanup() {
  local original_rc="$?"
  trap - EXIT

  # Logout clears local cached auth; it does NOT revoke the token server-side.
  docker logout "$REGISTRY_HOST" >/dev/null 2>&1 || true

  # Clean up only files/dir created by this script; never touch HOME.
  rm -f -- "$temp_config/config.json"
  rmdir -- "$temp_config" 2>/dev/null || true

  exit "$original_rc"
}
trap cleanup EXIT

# Never enable shell tracing set -x while handling tokens.
read -r -s -p "Registry read-only token: " REGISTRY_TOKEN
printf '\n'

# Bash builtin printf passes token on stdin; never via CLI arguments.
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
unset REGISTRY_TOKEN

docker compose -f compose.yaml -f compose.private.yaml \
  --profile private config -q

docker compose -f compose.yaml -f compose.private.yaml \
  --profile private pull private_probe

echo "Private image pull passed with the provided registry identity."
~~~

This is an **interactive script** for personal terminals; CI pipelines must never block on interactive prompts. Before running, export the **non-sensitive** variables, e.g.:

~~~bash
export REGISTRY_HOST="ghcr.io"
export REGISTRY_USER="your-approved-registry-user"
export PRIVATE_IMAGE="ghcr.io/your-org/your-private-probe:approved-tag"

bash scripts/private-pull.sh
~~~

These names are placeholders. Use a registry/image and account authorized by your organization, ideally a **read-only token scoped to a test repository**.

### Limitations of a Temporary `DOCKER_CONFIG`

- `temp_config` isolates the login session from your usual `~/.docker/config.json`, reducing disruption to credentials used for other registries.
- A temporary `DOCKER_CONFIG` can also hide **custom Docker contexts**. That is why the script explicitly refuses non-`default` contexts and preset `DOCKER_HOST`/`DOCKER_CONTEXT`. If you use Docker Desktop or remote contexts, adapt endpoint selection intentionally with admin alignment rather than switching contexts silently.
- Without a credential helper, Docker may store base64-encoded auth in the temporary `config.json`, which **must not be considered encrypted**.
- `umask 077`, directory permissions, and cleanup are local hygiene—**not a guarantee the secret is scrubbed from every copy, RAM, logs, credential helpers, or disk snapshots**.
- `docker logout` does not revoke registry-issued tokens; revoke them at the issuer.
- Shell tracing, process wrappers echoing input, or a compromised terminal can still leak the token. Never record prompts/tokens in screen recordings.
- If `rmdir` fails because helper metadata remains, do not run blind recursive deletes; inspect the path and contents under appropriate permissions before cleaning up.
- Both **daemon access** and a **token with pull permissions** are required for the operation to succeed. Missing either one causes failure.

## 11. What Not to Do with Registry Credentials

### 11.1. Do Not Put Tokens in Service YAML `environment`

Misconfigured example:

~~~yaml
services:
  api:
    image: registry.example.com/app/api:stable
    environment:
      REGISTRY_PASSWORD: "copy-a-real-secret-here"
~~~

`REGISTRY_PASSWORD` enters the **running API container**, which is not how Docker CLI authenticates to pull the image. It also creates exposure risks via config dumps, `inspect`, logs, or crash dumps.

To pull private images, manage Docker CLI credentials during `pull`/`up`. For the API to reach DBs or business APIs, use **runtime secrets**/dedicated identities scoped strictly per service and purpose.

### 11.2. Do Not Pass Registry Credentials via Build Args

Anti-pattern:

~~~dockerfile
ARG REGISTRY_TOKEN
RUN some-command-using-token "$REGISTRY_TOKEN"
~~~

Build args are not a reliable secret store; they can leak via metadata, image history, build logs, or caches. When a build step needs secrets for private dependencies, use BuildKit secret mounts or SSH mounts with proper scoping—which are also distinct from credentials used by the daemon to pull base images.

### 11.3. Do Not Copy Client Config Into Images

~~~dockerfile
# WRONG: never copy Docker credentials into an image.
COPY .docker/config.json /root/.docker/config.json
~~~

Images can be pushed, shared, or cached; tokens baked into image layers are a severe risk. `.dockerignore` and code reviews should block credential files from entering build contexts, though ignore rules alone cannot undo files already baked into older layers.

### 11.4. Do Not Use Admin Credentials for Read-Only Jobs

If a test job only runs:

~~~bash
docker compose pull
~~~

granting `pull` permission for the target image/repository is sufficient on the registry side. That job needs no `push`, `delete`, or account-admin privileges. Runner Docker daemon permissions still need **separate** evaluation; a read-only registry token **does not make the runner's Docker daemon read-only**.

## 12. Separation of Privileges in CI: Pull, Build, Push, and Deploy Are Distinct Roles

A container pipeline typically splits into separate stages:

~~~mermaid
flowchart LR
    Source["Source commit"]
    Test["Test job<br/>Compose + isolated daemon"]
    Build["Build job<br/>image artifact"]
    Registry["Private registry"]
    Deploy["Deploy job<br/>target environment daemon"]
    Runtime["App containers"]

    Source --> Test
    Test --> Build
    Build -->|"push with WRITE token"| Registry
    Registry -->|"pull with READ token"| Deploy
    Deploy -->|"authorized Docker API"| Runtime
~~~

This illustrates a typical pipeline; not every repo builds, pushes, and deploys in one workflow. The security principle: **each job receives only the privileges needed for its own task**.

| Actor / Job | Docker Daemon | Registry | Needed Secrets | Should Never Hold |
|---|---|---|---|---|
| Dev developer | Local/isolated team daemon, preferably limited scope | Pull approved dev repos | Scoped, time-limited dev tokens if needed | Prod deploy rights, registry admin tokens |
| CI on untrusted code | Ephemeral runner, no shared critical daemon | No private registry tokens unless strictly needed | Public/mock fixtures | Prod secrets, long-lived robot tokens, shared host Docker socket |
| Trusted CI integration test | Job-isolated runner daemon | Read-only pull for target repo | Dedicated test credentials | Broad push/delete rights |
| CI publisher | Dedicated build/publish runner | Push to specific repo, protected tags | Short-lived tokens, signing keys per policy | Admin across all repos, or direct prod deploy if unneeded |
| Staging/prod deployer | Approved target context/daemon | Read-only pull of approved artifacts | Target environment runtime secrets | Push credentials or exposing Docker socket to apps |
| Runtime API application | **No Docker daemon access needed** | **No registry token needed** post-distribution | Service-granted DB/API secrets | `/var/run/docker.sock`, full Docker config, private registry PATs |

### 12.1. Never Mix Registry Push Privileges with Deploy Privileges

A build/publish job may hold push rights to a registry, yet **should not by default** control the production Docker Engine. Conversely, a deploy job needs read-only pull rights for approved images and target daemon control, without needing rights to overwrite or delete registry images.

If one account/token spans all stages, a compromise in the weakest job jeopardizes both image supply and runtime environments. Separating identities and scopes limits blast radius.

### 12.2. Runner Docker Daemon Access Remains Critical

Even when a registry token is strictly `pull`, a runner holding broad rootful Docker API access on a shared host can spawn containers, mount data, and impact sibling projects. These are two independent attack surfaces.

For untrusted PRs/code, prefer dedicated ephemeral runners/VMs torn down after each job, holding no production credentials or sensitive host mounts. Invoking Docker CLI inside scripts does not magically sandbox CI jobs.

## 13. GitHub Actions Example: Private Pull with Read-Only Rights

Below is a workflow example **run only on intentional dispatch**. It uses GitHub Container Registry (`ghcr.io`) and the workflow-issued token if granted package read access.

~~~yaml
name: Validate Compose and private image access

on:
  workflow_dispatch:

permissions:
  contents: read
  packages: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    env:
      # Placeholder: replace with an approved private image in your org.
      PRIVATE_IMAGE: ghcr.io/your-org/your-private-probe:approved-tag

    steps:
      - uses: actions/checkout@v4

      - name: Validate base Compose model
        run: docker compose config -q

      - name: Start local test stack
        run: |
          docker compose up -d
          docker compose --profile tests run --rm -T smoke

      - name: Authenticate to GHCR for private pull
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Pull approved private image
        run: |
          docker compose -f compose.yaml -f compose.private.yaml \
            --profile private config -q
          docker compose -f compose.yaml -f compose.private.yaml \
            --profile private pull private_probe

      - name: Collect service diagnostics on failure
        if: ${{ failure() }}
        run: |
          docker compose ps -a || true
          docker compose logs --no-color --timestamps --tail=100 || true

      - name: Clean local stack
        if: ${{ always() }}
        run: docker compose --profile tests down || true
~~~

**Conditions for this example to work:**

- The workflow's repository must have read access to the target private package; `packages: read` **does not automatically grant** access to every package across an org.
- `PRIVATE_IMAGE` must point to an **actually existing** image/tag or digest. `ghcr.io/your-org/...` is a placeholder; copying it verbatim will not pull anything.
- The runner must have a supported Docker Engine/Compose and permission to use it.
- The example only pulls `private_probe`; **it never runs an unvetted image**. Check provenance/digests before building or deploying.
- `docker/login-action` handles login within the workflow; review cleanup, pinned action versions, and runner credential policies per org rules.
- For stricter supply-chain security, pin GitHub Actions to verified commit SHAs with an update policy; `@v4`/`@v3` tags are used here for readability.
- Using `workflow_dispatch` prevents handing private package credentials to untrusted branch events automatically. In real projects, still govern who can trigger workflows, repository settings, and protected environments.
- If local tests fail, the job does not reach the private pull step; the `if: failure()` diagnostic step still captures safe state before cleanup.

### 13.1. Why Never Print `GITHUB_TOKEN`?

The GitHub Actions token is a secret. Never run `echo ${{ secrets.GITHUB_TOKEN }}`, put it in URLs, or print full environment dumps for debugging. CI masking helps reduce exposure, yet **does not guarantee** all transformed or encoded variants of a secret stay hidden.

### 13.2. Pull Differs from Push

If a workflow only verifies `pull`, it does not need `packages: write`. When a pipeline needs `push`, create a separate publisher job with tight scopes, branch/tag protections, auditing, and artifact verification. Never grant write permissions across every job simply because the final job publishes.

### 13.3. Never Treat Image Pull `PASS` as Application `PASS`

`docker compose ... pull private_probe` succeeding proves image distribution worked for the active identity. It neither ran containers, tested HTTP endpoints, nor verified API auth or DB correctness. Conversely, the core lab smoke test checks only Nginx/API and **does not** prove private registry tokens remain valid.

Report the two outcomes separately:

~~~text
Integration stack smoke: PASS / FAIL
Private registry pull: PASS / FAIL / NOT-RUN
~~~

This prevents readers from misinterpreting test scope.

## 14. Runtime Secrets Are Not Registry Credentials

Compose supports `secrets` for data needed at **container runtime**, such as DB passwords or business API keys.

Illustrative additional declaration:

~~~yaml
services:
  api:
    image: example/organization-api:approved
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This example image and file path are not created in the basic lab. The key takeaways are:

- Registry tokens handle **distributing/pulling images** before the app starts.
- `db_password` is granted to `api` so the app can talk to the database at runtime.
- `DB_PASSWORD_FILE` is only the **path to the secret file**; the app or an `_FILE`-aware entrypoint reads it.
- There is no reason to give the registry token to the app just because its image came from a private registry.
- There is no reason to give the DB password to gateways or test tools merely because they share the Compose project.

In local Compose, secret files may be mounted from host sources; this feature does not automatically provide vault encryption, rotation, or full host access control. For non-root apps, **verify actual runtime readability of secret files** and how your implementation handles ownership/modes; never assume Swarm-like `uid`/`gid`/`mode` overrides work identically.

### 14.1. Image Build Secrets Are a Third Category

If a build must fetch private sources/packages during `RUN`, it may use BuildKit secret/SSH mounts. That is a **credential solely for a build step**, distinct from:

- CLI registry auth used for `docker pull`/`docker compose pull`.
- Runtime secrets mounted into running app containers.

Design each separately rather than sharing one broad token across all three. Never store private tokens inside images via Dockerfile `ARG`, `ENV`, or `COPY`.

## 15. Pre-Flight Daemon Security Checks Before Running Compose

A non-destructive sequence on an **authorized operator's machine**:

~~~bash
# Which CLI and daemon are active?
docker version
docker compose version
docker context show

# Is the daemon server responding?
docker info --format 'ServerVersion={{.ServerVersion}}'

# Is the target project valid?
docker compose config -q

# Inspect only the current project's status.
docker compose ps -a
~~~

### 15.1. Interpreting Daemon Errors

| Message / Symptom | Cause Category | Safe Investigation |
|---|---|---|
| `permission denied ... docker.sock` | OS principal lacks access to current socket/daemon. | Check user, socket permissions/ACLs, and access policy; never `chmod 666`. |
| `Cannot connect to the Docker daemon` | Daemon stopped, wrong context/endpoint, or SSH/TLS/network failure. | Check `docker context show`, assigned endpoint, Docker/SSH services. |
| `context deadline exceeded` | Remote endpoint slow/unreachable or daemon overloaded. | Check reachability, timeouts, and authorized host/daemon logs. |
| `error during connect: open ...` | Docker CLI points to nonexistent socket/pipe. | Check context, Docker Desktop/Engine, and shell variables. |
| `x509: certificate signed by unknown authority` | TLS trust chain not configured properly. | Check CA, endpoint, and certificate rotation; **never disable TLS verify** to bypass. |
| SSH authentication denied | Identity/SSH account lacks login rights on endpoint. | Check SSH principal, allowed keys, host policy; never copy others' keys. |
| SSH works yet remote Docker permission denied | Remote user lacks Docker socket access. | Remote admin must evaluate access; never add to `docker` group indiscriminately. |
| Compose command hit wrong stack | Wrong context, project name, Compose files, or working dir. | Pass explicit `-p`/`-f`/`--context` and inspect daemon before `down`. |

Permission errors **must not be "fixed" by altering host policies without approval**. Instead of pasting tricks from old threads, identify which principal needs what access, on which environment, and for how long.

### 15.2. Evaluating Layered Mitigations

| Mitigation | What It Reduces | What It Does Not Replace |
|---|---|---|
| Rootless daemon | Reduces some root-level impacts of daemon abuse. | Does not isolate per-project permissions among users sharing one daemon. |
| Isolated runner/VM | Reduces cross-job impact when CI runs untrusted code. | Does not narrow the scope of issued registry tokens. |
| SSH/TLS for remote Docker | Protects/authenticates transport to the endpoint. | Does not make a Docker API user read-only. |
| OS ACLs on Docker socket | Governs which principals can talk to the socket. | Does not enforce per-container RBAC for principals holding full socket access. |
| Dedicated Docker authz layer/proxy | Can restrict API calls when properly designed. | Does not replace application auth or registry permissions. |
| Service `user`, `cap_drop`, `read_only` | Reduces container process privileges. | Does not constrain daemon operators who can edit Compose or spawn containers. |
| Read-only registry token | Reduces ability to alter/delete registry images. | Does not reduce runner host Docker admin privileges. |
| Image digest/signature pinning | Reduces tag-drift and supply-chain risks when verified by policy. | Does not authenticate HTTP users or manage app tokens. |

## 16. Diagnosing Registry Errors at the Right Layer

### 16.1. Common Error Table

| Symptom | Possible Cause | Priority Checks |
|---|---|---|
| `unauthorized: authentication required` | Not logged in, expired token, wrong registry host, missing config credential. | Image hostname, `DOCKER_CONFIG`, login status, token expiry. |
| `denied: requested access to resource is denied` | Principal lacks repo/package permission; registry policy denied. | Read scope, repository path, package grants; never self-grant admin. |
| `manifest unknown` or `not found` | Nonexistent tag/digest, or registry hides unauthorized resources. | Confirm reference from authoritative source and check permissions. |
| `no basic auth credentials` | Client/builder failed to send auth to registry. | Docker CLI/helper config, user/CI identity, login step. |
| `error getting/storing credentials` | Missing, broken, or permission-blocked credential helper. | `credsStore`/`credHelpers` and helper binary on target OS. |
| `x509 certificate error` with registry | Wrong TLS trust chain or endpoint. | Certificate/CA/registry hostname, proxy; never skip TLS verify. |
| `i/o timeout` or DNS fail | Registry or network/proxy unreachable. | DNS, firewall, registry availability, runner egress. |
| `pull` works manually yet fails in CI | CI uses different identity/config/token/context or lacks scope. | Compare pipeline permissions, `DOCKER_CONFIG`, job user, repo grants. |
| `docker login` works yet `pull` denied | Valid credentials lacking repository read permission. | Per-repo/package authorization vs. authentication. |
| `docker compose up` succeeds from cached image | Daemon already cached image; current token may still fail pull. | Test active pull in an authorized isolated environment. |
| `sudo docker pull` fails when user pull works | `sudo` reads a different user's Docker config/credential store. | Check active identity/config; never copy credentials blindly to root. |

### 16.2. Why `docker login` Succeeding Is Still Not Enough

A registry can authenticate a user while still blocking **specific package access**. A robot token might pull `org/dev-api` yet be denied `org/private-data-api`. Always verify the exact **image reference**, not only `login`.

Note: `docker login registry.example.com` pulls no images, and `docker compose config -q` proves no pull permissions. To verify distribution permissions, run `docker compose ... pull <service>` or equivalent against an authorized registry.

### 16.3. Cache Is Not Authorization

If an image is already cached in Docker Engine, Compose operations can start it without contacting the registry on that run. While helpful offline, this breeds a false conclusion:

> "Compose started normally, so my registry token must still be valid."

That conclusion is unfounded. To verify pull access, run an actual `pull` in an authorized environment and inspect exit code/output. Do not run `docker system prune` or purge shared caches on multi-user hosts, which can disrupt teammates' images and containers.

## 17. Pre-Deployment Access Verification Sequence

Before deploying a Compose stack using private images, operators can follow a **bounded verification sequence**:

~~~mermaid
flowchart TD
    A["Identify human/CI principal<br/>and target environment"]
    B["Verify Docker context + daemon permissions"]
    C{"Valid access?"}
    D["Verify approved image refs and digests"]
    E["Verify registry principal / pull scope"]
    F{"Pull exact image succeeds?"}
    G["Verify Compose config/secret grants/networks"]
    H["Up/deploy per change approval"]
    I["Healthcheck + smoke tests + logs"]
    J["Record results and access/audit"]
    Block["Stop and request access fix<br/>never open socket/tokens unilaterally"]
    A --> B --> C
    C -->|No| Block
    C -->|Yes| D --> E --> F
    F -->|No| Block
    F -->|Yes| G --> H --> I --> J
~~~

Example **verification** sequence on a host with proper images, tokens, and context:

~~~bash
docker context show
docker info --format 'Server={{.ServerVersion}}'
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private config -q
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private pull private_probe
~~~

For remote daemons, specify the context explicitly per policy. Never jump straight to `up` or `down` in production merely because `pull` returned 0; change approvals and business tests are still required.

## 18. Registry and Docker Daemon Privileges During Leak Incidents

### 18.1. Suspected Registry Token Exposure

A registry token committed to Git, printed in CI logs, or downloaded in artifacts must be handled **at the token issuer**, not merely with `docker logout`.

Response steps:

1. **Scope:** which principal, registry/repositories, read/push/delete permissions, and lifetime does the token have?
2. **Contain:** revoke/rotate the token via the provider and update secret stores/CI through approved workflows.
3. **Audit:** who pulled/pushed/deleted, and which tags/digests changed during the exposure window?
4. **Verify image trust:** if the token had write access, verify published images/digests/signatures and rebuild/redeploy trusted artifacts if needed.
5. **Prevent recurrence:** stop printing tokens, adopt short-lived least-privilege tokens, tighten package permissions, and review CI configs.
6. **Notify and preserve evidence** per organizational incident response procedures.

Even a read-only token can expose private images and metadata, so never treat read-only leaks as harmless.

### 18.2. Suspected Docker Socket or Daemon Compromise

Severity is often higher than a read-only registry token leak, since broad daemon access reaches containers, networks, mounts, secrets, and sibling project data.

Authorized responders should:

1. Identify affected daemons/hosts/contexts and principals; cut access from suspected sources.
2. Preserve logs/evidence per policy before destructive steps; avoid `down -v` or `prune` that erases forensic artifacts.
3. Inspect anomalous containers, images, mounts, networks, and potentially exposed host credentials.
4. Revoke/rotate SSH keys, TLS client certificates, CI runner credentials, registry tokens, and app secrets within the verified blast radius.
5. Rebuild compromised hosts/runners from trusted sources if daemon/host integrity is uncertain.
6. Remediate access controls and monitoring; never simply delete one rogue container and call the incident closed.

If a daemon/host is compromised, `docker ps` or `docker inspect` from that same host may no longer be trustworthy. Consult independent external logs/evidence per incident response policy.

## 19. Reviewing a Risky Compose Configuration

Examine this **intentionally flawed** configuration:

~~~yaml
services:
  admin_tool:
    image: example/admin-tool:dev
    profiles: ["debug"]
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /home/developer/.docker:/root/.docker:ro
      - /home/developer/.ssh:/root/.ssh:ro
    environment:
      REGISTRY_TOKEN: "a-real-secret-would-be-here"
    ports:
      - "9000:9000"
~~~

This is an example for risk identification, **not a command/lab to run**.

| Component | Risk | Principled Fix |
|---|---|---|
| `profiles: [debug]` | Controls service selection only, not ACLs. | Enforce CI/daemon access controls and separate auth. |
| `privileged: true` | Expands process/container privileges far beyond need. | Remove or grant minimal reviewed capabilities. |
| Docker socket mount `:ro` | Can still send mutating API calls if socket is accessible. | Do not mount; use separate controlled APIs/runners/daemons. |
| Full `~/.docker` mount | Exposes registry credentials and contexts. | Keep credentials on CLI/runner for image ops; never mount into apps. |
| Full `~/.ssh` mount | Exposes private keys and known hosts. | Use scoped/approved client SSH identities; avoid full-dir mounts. |
| Literal token in `environment` | Leaks via source, Compose config, inspect, logs. | Use secret manager at the right phase; never pull via runtime env. |
| `ports: "9000:9000"` | Can expose admin UI across multiple host interfaces. | Publish only when needed; bind loopback/VPN, add auth and network policy. |
| Unpinned `:dev` image | Mutable tag or unvetted image. | Pin digest and apply provenance/review workflows. |

**Conclusion:** A debug service can wield immense daemon and registry privileges once started. Leaving its profile disabled by default **does not make that configuration safe**.

## 20. Practice Exercises

### Exercise A — Distinguishing Three Identities

A developer can run `docker compose up` on a host yet cannot pull a private image. A CI robot holds an image pull token yet lacks Docker socket access. An API service reads a DB password from a runtime secret.

Map which identity needs permissions where, and explain why one credential cannot solve all three needs.

**Mastery criteria:** Distinguish daemon authorization, registry authorization, and application runtime auth.

### Exercise B — Evaluating `docker` Group Membership

An organization wants to put all interns into the `docker` group on a server also running staging and other jobs. Describe the privilege surface granted, key risks, and a safer alternative (isolated runners/VMs/daemons, least privilege).

**Mastery criteria:** Never describe `docker` group membership as read-only.

### Exercise C — Read-Only Socket Mount

A Compose service mounts `/var/run/docker.sock:/var/run/docker.sock:ro` and the team says "write commands are blocked." Explain why that fails at the Docker API layer, and propose an alternative if only container/service metrics are needed.

### Exercise D — Checking Context Before Deploy

Suppose a terminal still has context `prod` selected from earlier. Write a checklist to prevent running `down` on the wrong environment while debugging dev. Note the roles of `docker context show`, `--context`, `-p`, and `ps`.

**Mastery criteria:** Never treat `compose.yaml` alone as determining which daemon is targeted.

### Exercise E — Running the Public Lab

Bring up `daemon-registry-lab` with public images. Verify `config -q`, `up -d`, `ps -a`, `/api/version`, and the `smoke` job.

**Mastery criteria:** Public baseline needs no private registry token and mounts no Docker socket into apps.

### Exercise F — Testing a Private Image Pull

Using a test registry/repository where you hold permissions, set `REGISTRY_HOST`, `REGISTRY_USER`, and `PRIVATE_IMAGE`, then run `private-pull.sh`. Distinguish daemon permission errors from registry auth/permission errors.

**Mastery criteria:** Token never appears in CLI args or logs; `pull private_probe` is verified separately from app smoke tests.

### Exercise G — Testing a Read-Only Token

On a team-controlled registry, issue a `pull`-only token for one image. Explain why it works for `docker compose pull` yet must not be used for `push` jobs. **Do not run destructive commands or delete tags** to prove permissions.

### Exercise H — Diagnosing Credential Helpers

Machine A logs in cleanly; Machine B complains `docker-credential-...` is missing. Explain `credsStore`/`credHelpers`, OS backends, and helper binaries. Why is copying `config.json` verbatim from A to B not a proper solution?

### Exercise I — Separating Docker Secrets from Registry Tokens

An API runs from a private image and also calls a private database. Describe the two separate credential paths: CLI/daemon pulling the image, and runtime secrets passed to the container for SQL. Explain why the API needs no full `~/.docker/config.json`.

### Exercise J — CI from Untrusted Pull Requests

Assess granting a production Docker socket and a write-capable registry token to jobs running external PR code. Design runner separation, scoped permissions, and trusted publish workflows while keeping credentials out of logs.

### Exercise K — Responding to a Leaked Token

A push-capable registry token appeared in a public CI artifact. Write a checklist covering revocation, auditing image history/digests, updating runner secrets, and checking for tampered images.

### Exercise L — Responding to Suspected Daemon Compromise

On a shared runner, an unapproved container appears and a Docker API endpoint is exposed to the network. List evidence to preserve, controlled containment steps, and why running `docker system prune -a` alone is inadequate.

### Exercise M — Least-Privilege Matrix for Four Roles

Design a permission table for Developer, CI Test, CI Publisher, and Deployer. For each role, list permitted daemon/host, registry scope, token TTL, credential storage, and audit method.

### Exercise N — Digest Pinning and Provenance

Why doesn't a valid pull token prove an image is trustworthy? Propose how to pin digests, verify provenance/signatures, and record image versions in pipelines to catch tag changes.

## 21. Review Questions

1. Which three identity domains commonly appear in a Docker Compose workflow?
2. Why is Docker daemon access on rootful Linux generally treated as root-equivalent?
3. Does membership in the `docker` group limit users to `docker ps`?
4. Why is `chmod 666` on the Docker socket a dangerous fix?
5. How does Docker rootless mode differ from `userns-remap` regarding daemon privileges?
6. Why does mounting the Docker socket with `:ro` not make the API read-only?
7. What risk does `docker context show` prevent before running `compose down`?
8. Does encrypting remote Docker transport with SSH automatically limit daemon privileges?
9. What risk does an unauthenticated TCP Docker API create?
10. How do a registry `pull` token and a `push` token differ in blast radius?
11. Does a successful `docker login` prove you can pull every private image?
12. Does Compose automatically inject registry tokens into an app service's environment?
13. Why shouldn't Docker registry credentials be placed in `services.api.environment`?
14. What problem with passing tokens on the CLI does `--password-stdin` solve?
15. Is a base64 string inside `auths` secret encryption?
16. How do `credsStore` and `credHelpers` differ?
17. How does `DOCKER_CONFIG` affect login and pull workflows?
18. Why doesn't `docker logout` replace revoking a token at the registry?
19. Why can a cached private image let `up` succeed even when your current token is invalid?
20. In the lab, why was `PRIVATE_IMAGE` placed in a separate Compose file rather than behind a profile in the base file?
21. Why doesn't running a container as a non-root user reduce the privileges of the principal controlling the daemon?
22. How does a runtime secret granted to an API differ from credentials used to pull its image?
23. Where can Dockerfile `ARG` tokens leak?
24. Why shouldn't untrusted PR CI jobs receive push-capable registry tokens or important host Docker sockets?
25. In GitHub Actions, is `packages: read` enough to pull every private package?
26. When getting `denied`, how do you distinguish authentication failures from missing repository authorization?
27. What exit code or observation proves a private image pull succeeded?
28. What harm can a leaked read-only pull token cause?
29. When a push token leak is suspected, why audit image digests and provenance?
30. Which controls belong on the host/daemon, which on the registry, and which inside the application?

## 22. Checklist Before Approving Compose Workloads Using Private Registries

| Review Question | Evidence Required |
|---|---|
| Target Docker context/daemon confirmed? | Context, endpoint, and environment explicitly recorded. |
| Who can communicate with the daemon? | OS/SSH/TLS principals, groups/ACLs, scope, approvals. |
| Is the daemon shared with untrusted jobs/code? | Runner/isolation policy; no indiscriminate root-equivalent access. |
| Does any container mount the Docker socket? | No, barring tightly controlled and approved exceptions. |
| Are `privileged` or broad host mounts used? | Only when strictly justified and security-reviewed. |
| Where do images originate? | Verified registry/repository/authoritative digests. |
| Are pull and push credentials separated? | Read-only tokens for deploy/test; scoped writers isolated. |
| Where are tokens stored? | Secret manager/credential helper; never in Compose/Git/images. |
| Does login avoid leaking tokens in CLI args/logs? | `--password-stdin` or controlled action/credential provider. |
| Can tokens be rotated, revoked, and audited? | Provider workflow, TTLs, and active audit logs exist. |
| Do app services receive unneeded registry credentials? | No full Docker config mounts or tokens passed to apps. |
| Are runtime secrets granted per service? | Minimal service-to-secret mapping, no broad grants. |
| Is registry auth separated from image trust? | Digest/provenance/vulnerability policies enforced. |
| Do CI runs record enough metadata for forensics? | Commit, image digest, context, exit codes, scrubbed logs. |
| Is socket/token leak response documented? | Owners, revocation, auditing, and recovery steps defined. |

**Key takeaway:** **Docker daemon privileges and registry login credentials are two separate control domains.** Broad Docker API access on a rootful daemon deeply impacts the host and sibling projects; registry tokens govern only which images/repositories a principal may pull or push within scope. Always verify your Docker context before acting, never grant the Docker socket thinking `:ro` makes it read-only, never place registry tokens inside Compose environments/Dockerfiles/app containers, and rely on credential helpers, `--password-stdin`, and short-lived least-privilege tokens. In CI and production with private images, separate identities across pull, publish, and deploy, verify digests/provenance, protect logs, and maintain clear revocation and audit procedures.
