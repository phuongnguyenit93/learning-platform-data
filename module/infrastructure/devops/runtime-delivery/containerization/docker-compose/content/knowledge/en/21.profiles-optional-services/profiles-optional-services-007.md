# Avoid Treating Profiles as Access Control or Security Isolation in Docker Compose

## Learning Objectives

Docker Compose lets you attach `profiles` to services to decide **which services are included in a normal Compose run**. This is a convenient feature: a stack with an API and a database always needs to run, whereas diagnostic tools, admin UIs, data-seeding jobs, or smoke tests may only be needed during development and testing.

That very convenience creates a dangerous misconception: *"Because the service sits in the `debug` profile, when the profile is off it is protected from access or carries no security risk."* That belief is false. **Profiles are a service-activation filter inside the Compose model—not authentication, user authorization, a firewall, network policy, secrets management, or a runtime privilege-revocation mechanism.**

Within the **Profiles and Optional Services** chapter, this lesson focuses on that boundary. Afterward, you will be able to:

1. Explain the actual effect of `profiles`, `--profile`, and `COMPOSE_PROFILES` on profiled and unprofiled services.
2. Recognize that **explicitly targeting a service** can still start a service belonging to an unactivated profile; distinguish activating a profile from running a specific service.
3. Explain why an already-running container does not vanish or lose privileges merely because a subsequent Compose command omits the profile.
4. Distinguish **selecting components to run** from **access control**, network segmentation, host port publishing, secret grants, and Docker daemon privileges.
5. Build a hands-on stack with an always-on API, an HTTP inspector in the `debug` profile, and a smoke test in the `tests` profile; verify each scenario with `config`, `ps`, `curl`, and `exec`.
6. Handle dependencies/healthchecks across profiled services, avoiding mandatory dependencies on disabled optional components.
7. Design CI, development, and operational workflows that avoid accidentally starting diagnostic tools on sensitive hosts or environments.
8. Build a security checklist for debug/admin services: authentication, network segmentation, restricted port binding, minimal secret grants, avoiding arbitrary Docker socket mounts, logging, and lifecycle management.

> Examples use Docker Compose v2 with Linux containers. Verify exact syntax and CLI details via `docker compose version` and `docker compose --help` on your host. This lesson does not assume profiles establish an isolation boundary in the Docker Engine or stop anyone with Docker daemon access from manipulating containers.

## 1. What Does `profiles` Actually Do?

Without a profile, a service is normally a component **always considered for startup** in standard Compose workflows. When a service declares `profiles`, it becomes **optional for commands that do not request that profile**, except for explicit service targeting or specific command rules.

Example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]

  inspector:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "9000"]
    profiles:
      - debug

  smoke:
    image: alpine:3.20
    command: ["sh", "-c", "echo smoke"]
    profiles:
      - tests
~~~

This YAML snippet only introduces **activation rules**, not a secure stack or complete application. In this model:

- `api` has no `profiles`: selected by default.
- `inspector` has the `debug` profile: does not auto-run on default `up` in a fresh project with no existing containers.
- `smoke` has the `tests` profile: also does not auto-run unless the profile is enabled or it is explicitly targeted.

When running:

~~~bash
docker compose up -d
~~~

Compose selects unprofiled services (here `api`) according to the effective model of that invocation.

When running:

~~~bash
docker compose --profile debug up -d
~~~

Compose evaluates `api` and `inspector`. It **does not need** to run `smoke` just because the `debug` profile is set.

When running:

~~~bash
docker compose --profile debug --profile tests up -d
~~~

Both `debug` and `tests` profiles are activated. With the hypothetical example above, this can cause **the smoke job to run too** if you invoke `up` for the whole project; one-shot jobs must be designed/orchestrated appropriately. Hence, enabling "all profiles" is not a harmless operation.

### Startup Intent Diagram

~~~mermaid
flowchart LR
    C["compose.yaml"]
    A["api<br/>no profile"]
    D["inspector<br/>profile debug"]
    T["smoke<br/>profile tests"]
    C --> A
    C --> D
    C --> T
    P0["up -d<br/>no profile"] --> A
    P1["--profile debug up -d"] --> A
    P1 --> D
    P2["--profile tests ..."] --> A
    P2 --> T
~~~

The diagram illustrates **which services are selected during a Compose invocation**, not a runtime ACL. The same YAML file can produce different sets of started services, yet started services still carry all permissions and connectivity declared in their own definitions.

## 2. Pathways That Activate a Profiled Service

### 2.1. Enabling via `--profile`

Example:

~~~bash
docker compose --profile debug up -d
docker compose --profile tests run --rm -T smoke
~~~

The `--profile` flag can be repeated to enable multiple profiles:

~~~bash
docker compose --profile debug --profile tests config
~~~

Enabling a profile does not automatically forbid access to other services in the project; unprofiled services remain within scope of applicable commands.

### 2.2. Enabling via the `COMPOSE_PROFILES` Variable

In Bash/Linux/macOS/WSL:

~~~bash
COMPOSE_PROFILES=debug docker compose up -d
~~~

You can supply a comma-separated list of profiles as supported by Compose:

~~~bash
COMPOSE_PROFILES=debug,tests docker compose config
~~~

In PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "debug"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
~~~

**`COMPOSE_PROFILES` is a Compose behavior configuration variable, not a password or access permission.** Any operator or CI process able to invoke Compose with the corresponding environment/flag can do so once they have control over the Docker Engine. Do not store a "secret profile name" hoping to protect an admin service.

When investigating why a debug service appeared unexpectedly, remember to inspect **the terminal/runner environment**, `--profile` flags, and Compose options used in that invocation.

### 2.3. Explicitly Targeting a Service — The Surprising Case

In Docker Compose v2, when a profiled service is **explicitly targeted**, such as:

~~~bash
docker compose up -d inspector
~~~

Compose allows executing `inspector` even though the caller **did not** pass `--profile debug`. Declared dependencies of the target are also evaluated per dependency rules, though doing so does not automatically activate "sibling" services merely for sharing the same profile.

Likewise, a profiled test job can be run directly:

~~~bash
docker compose run --rm -T smoke
~~~

This gives developers convenient on-demand tools. Yet it proves one thing: **profiles are not a barrier forbidding service execution**.

| Command | Typical effect on a fresh project | Security conclusion |
|---|---|---|
| `docker compose up -d` | Selects unprofiled services; does not auto-select debug/test. | Merely a service-selection default. |
| `docker compose --profile debug up -d` | Selects default services and `debug`-profile services. | No identity check or separate authorization for debug. |
| `docker compose up -d inspector` | Targets `inspector` directly, even without enabling `debug`. | Starting the service requires no "profile password." |
| `docker compose run --rm -T smoke` | Runs the targeted `smoke` service. | Profile name does not stop anyone with Compose rights from creating the container. |
| `COMPOSE_PROFILES=debug docker compose up -d` | Enables debug via shell environment. | Environment is config input, not a credential. |
| `docker compose --profile debug --profile tests up -d` | Can run both debug tools and test jobs. | Must control which components actually run. |

**Attention:** The state of a **previously run** project differs from a fresh project. An `inspector` created/started earlier does not necessarily stop automatically when you omit `--profile debug` on the next `up` invocation. Never treat "omitting a profile from the command" as a safe runtime deactivation step. To stop it, act explicitly and verify live containers.

## 3. Why Are Profiles Not an Access Control Mechanism?

Access control must answer questions such as:

- Which users/applications are permitted to start a service?
- Which users are permitted to access the HTTP `/admin` endpoint?
- Which processes may read token files or database credentials?
- Which containers may open connections to the DB or Docker socket?
- Who is allowed to delete data on a volume?
- How is an administrative action logged/audited?

`profiles` **answers none** of those questions. It only groups services so the Compose tool knows how to include them in an invocation.

### A Flawed Security Mindset Example

~~~yaml
services:
  admin:
    image: example/admin-ui:dev
    profiles:
      - debug
    ports:
      - "9000:9000"
    environment:
      ADMIN_PASSWORD: "replace-with-real-secret"
~~~

This pattern has multiple risks:

1. `profiles: [debug]` does not authenticate visitors to port 9000.
2. `ports: ["9000:9000"]` may publish across multiple host interfaces depending on Docker configuration, not just loopback.
3. Plaintext credentials in YAML/environment can leak via source control, rendered effective configs, or runtime inspection.
4. Anyone with Docker/Compose access can run `docker compose up admin` directly.
5. Once the container is started, omitting the profile in a later command **does not protect the open port**.

The `example/admin-ui:dev` image is illustrative only, not a guaranteed existing image. This is an example **to fix**, not a deployment recipe.

### Mechanism and Responsibility Matrix

| Mechanism | What does it actually control? | Can `profiles` replace it? |
|---|---|---|
| `profiles` | Service selection per Compose invocation. | This is what profiles actually do. |
| HTTP authentication/authorization | Who can view or perform administrative actions. | **No.** |
| `ports` + host IP | Which host IP addresses container ports are published on. | **No.** |
| `networks`, firewalls/policies | Which services have direct connectivity paths, which routes are permitted. | **No.** |
| Per-service `secrets` grants | Which containers receive a secret file in the Compose model. | **No.** |
| Docker socket/daemon permissions | Who can create, exec, inspect, kill containers, and control resources. | **No.** |
| `user`, capabilities, `security_opt` | Restricting certain privileges at the process/container layer. | **No.** |
| Audit/logging | Recording who changed what and which incidents occurred. | **No.** |
| Separate project/daemon/host | Architecturally isolating resources and operational scope. | **No.** |

Profiles should serve solely as an **ergonomics/cost/environment-experience optimization**, not a primary pillar of a defense model.

## 4. Profiles Do Not Create Network Isolation

Two services can belong to different profiles and still use **the same network** when started:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      - backend

  inspector:
    image: python:3.12-alpine
    profiles:
      - debug
    networks:
      - backend

networks:
  backend:
~~~

When `inspector` runs, it has direct network connectivity and resolves the API service name on the `backend` network. The `debug` profile creates no isolated network and does not block DNS.

Also distinguish **network access** from **business authorization**: `inspector` may reach `http://api:8000` if both share a network and the API listens there, yet a properly designed API must still enforce authentication/authorization on requests touching sensitive data.

### Why Should Admin Tools Not Be Attached to Every Network?

A debug service with access to both `front` and `back` networks can often reach more targets than necessary. Example topology:

~~~mermaid
flowchart LR
    Host["Host machine<br/>127.0.0.1:9090"]
    subgraph Front["Network front"]
      Gate["gateway"]
      APIFront["api"]
      Debug["inspector<br/>profile debug"]
    end
    subgraph Back["Network back"]
      APIBack["api<br/>same service"]
      DB["database"]
    end
    Host -->|"Host port if published"| Debug
    Debug -->|"Can call API"| APIFront
    Gate --> APIFront
    APIFront --- APIBack
    APIBack --> DB
~~~

In this example, `inspector` only needs to be on `front` if it inspects the API. **Do not automatically attach `inspector` to `back`** and do not grant DB passwords unless the job truly requires it. If `inspector` must query the DB for diagnostics, enforce authentication, minimal SQL privileges, time-bounded access, and proper approval workflows.

`internal: true` on a network, firewalls, and segmentation can help limit certain connection paths, yet they also do not replace application-layer access controls.

## 5. Profiles Do Not Grant or Revoke Runtime Secrets

Suppose a Compose file defines a secret:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - app_token

  inspector:
    image: example/inspector:dev
    profiles: ["debug"]
    # No secrets declared

secrets:
  app_token:
    file: ./secrets/app_token.txt
~~~

When `inspector` runs, having the `debug` profile **does not grant** the `app_token` secret to the container. Conversely, the `api` service has an explicit grant via `services.api.secrets`, so it receives the secret file mount per Compose rules.

Key distinctions:

- Top-level `secrets` defines the **source**; `services.<service>.secrets` defines **which service receives the grant**.
- `profiles` does not read secret contents to authenticate operators.
- When a secret is granted to a debug service, that container receives the secret per its grant **every time it starts**; profiles do not reduce leak impact.
- Secret files in local Compose are typically attached per implementation behavior and may rely on a backing file on the host; do not assume encrypted vaults or automatic rotation.
- Anyone with privileges to control the Docker daemon/containers holds broader control than an ordinary service user. **Never use profiles as a defense against someone who already has full Docker Engine privileges.**

Similarly, a service in the `debug` profile can still mount sensitive named volumes or bind mounts if Compose declares them. Being "off by default" does not protect data when anyone can execute it.

## 6. Reproducible Lab: Default API, Optional Inspector, and Smoke Test

We build a small development project with clear observable markers:

- `api`: always selected by default; Python HTTP server serving `/healthz`, `/api`, and `/data`; uses a named volume and is granted a **dummy secret**.
- `inspector`: diagnostic service in the `debug` profile; runs an HTTP server serving only a **non-sensitive** text page, publishes a host port on loopback; joins the same network as the API yet is **not** granted the API secret.
- `smoke`: job in the `tests` profile, checking the API by service name on the Compose network; needs no host-published port.
- `appnet`: shared network for the services when running.
- `app_data`: named volume illustrating persistent data independent of profiles.

**The security goal of this lab is not to build a hardened admin server.** The lab shows that a tool in the debug profile can still be started and reach the network whenever a Compose user asks; the diagnostic file served over HTTP is restricted to harmless content.

### 6.1. Project Structure

~~~text
profile-security-lab/
├── compose.yaml
├── app.py
├── .env
├── .gitignore
├── diag/
│   └── index.html
└── secrets/
    └── api_token.txt
~~~

Create the directories and **lab-only dummy secret** in Bash/Linux/macOS/WSL:

~~~bash
mkdir -p diag secrets
printf '%s\n' 'inspector-demo-no-sensitive-data' > diag/index.html
printf '%s\n' 'dummy-token-not-for-production' > secrets/api_token.txt
chmod 600 secrets/api_token.txt
~~~

In PowerShell, create both files with similar contents using an editor and configure appropriate ACLs; the `chmod` command above is for POSIX environments.

`.gitignore` file:

~~~gitignore
secrets/
.env.local
~~~

`.env` file containing **only non-sensitive configuration**:

~~~dotenv
API_PORT=8080
DEBUG_PORT=9090
APP_MODE=development
~~~

**Never put real tokens into Git, shell history, or `diag/index.html`.** Ignore rules do not automatically encrypt source files on the host.

### 6.2. `app.py` File

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

TOKEN = Path("/run/secrets/api_token")
DATA = Path("/state/data.txt")

# Proves the API mounts a dummy secret; NEVER expose its contents over HTTP/logs.
if not TOKEN.is_file() or TOKEN.stat().st_size == 0:
    raise RuntimeError("required secret file is missing or empty")

DATA.parent.mkdir(parents=True, exist_ok=True)
if not DATA.exists():
    DATA.write_text("persisted-demo-data\n", encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, message: str) -> None:
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/healthz":
            self.respond(200, "ready\n")
        elif path == "/api":
            self.respond(200, "api-ok\n")
        elif path == "/data":
            self.respond(200, DATA.read_text(encoding="utf-8"))
        else:
            self.respond(404, "not found\n")

    def log_message(self, fmt: str, *args) -> None:
        print("%s - %s" % (self.client_address[0], fmt % args), flush=True)


if __name__ == "__main__":
    print(
        "API starting; mode=" + os.getenv("APP_MODE", "development"),
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

In this lab, the secret file is only checked to **exist and be non-empty**; the server **does not authenticate tokens on HTTP endpoints**. Therefore this is **not a secure production API**. When building a real application, the app must actually enforce authentication/authorization on sensitive endpoints, scope data, and never treat a mounted token as proof that an HTTP caller is authorized.

### 6.3. `compose.yaml` File

~~~yaml
name: profile-security-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
      - app_data:/state
    secrets:
      - api_token
    environment:
      APP_MODE: "${APP_MODE:-development}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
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
      retries: 3
      start_period: 5s

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
    working_dir: /srv
    command: ["python", "-u", "-m", "http.server", "9000", "--bind", "0.0.0.0"]
    volumes:
      - ./diag:/srv:ro
    ports:
      - "127.0.0.1:${DEBUG_PORT:-9090}:9000"
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import urllib.request
        body = urllib.request.urlopen(
            "http://api:8000/api", timeout=5
        ).read()
        assert body == b"api-ok\n", body
        print("smoke passed")

networks:
  appnet:

volumes:
  app_data:

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

**Reading each decision accurately:**

| Service | Profile | Network | Port publish | Secret grant | Role |
|---|---|---|---|---|---|
| `api` | None | `appnet` | `127.0.0.1:8080 → 8000` per default env | `api_token` | Main API, always evaluated on normal `up`. |
| `inspector` | `debug` | `appnet` | `127.0.0.1:9090 → 9000` per default env | None | Diagnostic HTTP serving only demo file. |
| `smoke` | `tests` | `appnet` | None | None | Internal HTTP check job. |

`inspector` and `api` share a network, so `inspector` can reach `http://api:8000` when running. Yet `inspector` does not receive `/run/secrets/api_token` because it has no grant. **These are two independent decisions: network membership and secret grants.**

The `inspector` port binds `127.0.0.1` instead of a wildcard to limit host access scope in the lab. This is still **not an authentication layer**; appropriately privileged processes on the host can reach loopback, and how Docker enforces binding/routing also depends on platform and Engine version. Never rely on loopback binding as the sole protection for a real admin UI.

### 6.4. Checking Configuration

From the `profile-security-lab` directory:

~~~bash
docker compose version
docker compose config -q
docker compose config --profiles
docker compose config
~~~

`config --profiles` lists profile names declared in the model on supporting CLI versions. For the lab, the two profiles are `debug` and `tests`.

**Do not confuse `config` output with running services.** `config` can display definitions of profiled services even when they have no containers yet. To verify runtime, use `docker compose ps -a` and `docker ps` for the right project/daemon.

To validate the effective model for another invocation:

~~~bash
docker compose --profile debug config -q
docker compose --profile debug --profile tests config -q
~~~

Both commands validate the model without starting containers or granting extra Docker privileges.

### 6.5. Exercise 1 — Default `up` Only

On a fresh project with no existing containers:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=50 api
~~~

Expect only `api` to start, while `inspector` and `smoke` are not selected automatically.

Test from the host:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/api
curl -i http://127.0.0.1:8080/data
~~~

Expected results:

- `/healthz` returns HTTP `200` with body `ready`.
- `/api` returns HTTP `200` with body `api-ok`.
- `/data` returns HTTP `200` with body `persisted-demo-data` from the named volume.

At this step, `http://127.0.0.1:9090/` **has no `inspector` started by Compose to serve it** in a clean project. However, a refused connection on port 9090 **does not prove profiles are a security measure**: if another process occupies that port, it can still respond; if an operator turns on `inspector`, the endpoint appears.

### 6.6. Exercise 2 — Enable the `debug` Profile

~~~bash
docker compose --profile debug up -d
docker compose --profile debug ps -a
docker compose port inspector 9000
~~~

`port inspector 9000` queries the host binding for **container port 9000**. With `DEBUG_PORT=9090` and the lab config, the expected output looks like:

~~~text
127.0.0.1:9090
~~~

Test:

~~~bash
curl -i http://127.0.0.1:9090/
~~~

Expect HTTP `200` with the file content:

~~~text
inspector-demo-no-sensitive-data
~~~

This is an **unauthenticated HTTP server** running; the only difference is that the data served in the lab is non-sensitive. If you replaced `./diag` with logs, backups, or configs containing secrets, the exact same mechanism would expose data. *The `debug` profile does not protect mounted content.*

### 6.7. Exercise 3 — `inspector` Uses the API Network Without Having the Secret

While `inspector` is running:

~~~bash
docker compose exec -T inspector python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:8000/api', timeout=5).read().decode().strip())"
~~~

Expected:

~~~text
api-ok
~~~

This proves `inspector` reaches the API via service DNS `api` on `appnet`. Profiles do not block this connection.

Check **without exposing secret contents**:

~~~bash
docker compose exec -T api sh -c \
  'test -s /run/secrets/api_token && echo "api secret mounted"'

docker compose exec -T inspector sh -c \
  'test ! -e /run/secrets/api_token && echo "inspector has no API secret mount"'
~~~

This matches the grant configuration: API has the secret file, `inspector` does not. **Yet you must not infer** that `inspector` has admin rights just because it can reach the API, nor conversely that the API needs no authentication because `inspector` lacks the secret. Secret mount boundaries are only one part of a defense model.

Never run `cat /run/secrets/api_token` or full `printenv` as a routine debugging action; values can be captured into terminal logs or CI artifacts.

### 6.8. Exercise 4 — Running a Profiled Service Without `--profile`

Stop `inspector` to observe explicit targeting:

~~~bash
docker compose stop inspector
docker compose ps -a
~~~

Now invoke it directly:

~~~bash
docker compose up -d inspector
docker compose ps -a
~~~

Expect `inspector` to restart even though you did not pass `--profile debug`, because that service itself was **explicitly targeted**. If its `api` dependency is not ready yet, Compose also evaluates its `service_healthy` condition.

Anyone permitted to run Compose can do this; profiles **never ask for a password** or perform separate user checks. **Other** services in the same profile do not start automatically just because you targeted `inspector`.

### 6.9. Exercise 5 — Smoke Test in Profile `tests`

The `smoke` job belongs to the `tests` profile and does not need to run permanently. Run:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Expected:

~~~text
smoke passed
~~~

You can also target the job directly:

~~~bash
docker compose run --rm -T smoke
~~~

Even without passing `--profile tests`, Compose can run the directly named `smoke` service. It checks `http://api:8000/api` over the internal network.

`run --rm` deletes the one-off `smoke` container upon completion; it does not replace controlling who may run tests, does not automatically clean up other containers, and does not delete the `app_data` named volume.

### 6.10. Exercise 6 — Scoped Cleanup

After verifying, stop and remove the lab project's resources:

~~~bash
docker compose --profile debug --profile tests down
docker compose ps -a
~~~

Do not use `down -v` if you want to preserve `app_data`. The `-v` flag can remove Compose-managed named volumes, which is unrelated to toggling profiles.

**Key takeaway:** Once `inspector` has started, making it stop serving requires **stopping/removing the actual container** and checking endpoints/ports. Changing `COMPOSE_PROFILES` or omitting `--profile debug` on the next invocation is not a "revoke" operation on existing containers and resources.

## 7. Verification Matrix: "Not Auto-Started" Differs from "Cannot Be Run"

Certain conclusions must be clearly distinguished:

| Situation | Grounded observation | Conclusion you must NOT draw |
|---|---|---|
| `up -d` without `debug` on a clean project | `inspector` is not auto-selected. | "No one can start `inspector`." |
| `--profile debug up -d` | `inspector` appears if startup succeeds. | "The debug user has been authenticated." |
| `up -d inspector` | `inspector` is targeted directly and can start. | "Opening `inspector` requires enabling the profile." |
| `inspector` runs on `appnet` alongside API | Can discover/call API over the network if routing and app allow. | "Profiles segment the two services." |
| `inspector` lacks `services.inspector.secrets` | Compose does not mount ungranted secrets. | "`inspector` is sandboxed against every data-reading path." |
| Unsetting `COMPOSE_PROFILES` in shell | Subsequent Compose commands do not auto-enable it via shell var. | "Earlier debug containers were definitely stopped." |
| `inspector` binds port on loopback | Requests host binding restricted to IPv4 loopback per Engine support. | "The endpoint needs no auth and poses no security risk." |
| `down` deleted containers | Project containers cleaned up per command semantics. | "Host secrets, volume data, or user permissions were revoked." |

This is the fundamental distinction between **lifecycle convenience** and **security controls**.

## 8. Profiles and `depends_on`: Easy Mistakes When Dependencies Sit in Other Profiles

Profiles directly govern forming **the set of services under consideration**. Meanwhile, `depends_on` describes mandatory or conditional dependencies between services. If poorly designed, the model can be invalid or startup commands may fail expectations.

### 8.1. Mandatory Dependency on an Optional Service

Error-prone example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      - inspector

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
~~~

`api` is a default service yet must wait for `inspector`, while `inspector` is excluded from the service set when `debug` is not enabled. Under Compose profile/dependency rules, this configuration may fail to produce a valid runtime model without enabling the necessary profile.

More importantly, **if the API genuinely needs `inspector` to run, `inspector` is no longer an optional debug tool**. Fix the architectural design: the API should not depend on a diagnostic tool if it can run independently.

### 8.2. Good Design: Optional Depends on Core

The lab model uses this dependency direction:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    # Does NOT depends_on inspector

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
    depends_on:
      api:
        condition: service_healthy
~~~

`inspector` needs `api` healthy to diagnose, whereas `api` does **not** need `inspector`. This dependency direction matches its optional nature.

### 8.3. Multiple Profiles and Cross-Profile Dependencies

If a `tests`-profiled service requiredly depends on a service belonging solely to `debug`, you must verify which profiles are activated, which services are targeted, and whether the post-selection model is valid.

Example:

~~~yaml
services:
  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    depends_on:
      - inspector

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
~~~

Do not expect targeting `smoke` to automatically activate **every profile of all dependent services** as you wish. In incompatible profile combinations, Compose can report that the dependency does not appear in the effective model. Check the exact command with `docker compose config -q` and clarify the relationship.

If `smoke` truly needs `inspector`, you can:

- Enable both matching profiles in a controlled workflow, after confirming such a deployment is intended.
- Assign compatible profiles to the services if business semantics allow.
- Decouple the test job so it does not depend on a debug tool; test the API directly to avoid coupling.
- Design optional dependencies using mechanisms supported by your Compose version, provided the application genuinely tolerates the dependency's absence.

`depends_on.<dependency>.required: false` exists in newer Compose v2 releases; it is **not a security mechanism**, nor does it automatically make every invalid profile combination valid. Avoid using it merely to mask a flawed dependency design.

### 8.4. `service_healthy` Does Not Guarantee Access Control

In the lab, `inspector` uses:

~~~yaml
depends_on:
  api:
    condition: service_healthy
~~~

This means `inspector` is coordinated after the API passes its healthcheck. It does not mean `inspector` is allowed to read all API secrets, nor does it prove `/admin` endpoints on the API are authorized. Startup readiness, network reachability, and application authorization are **three separate axes**.

## 9. Properly Securing Debug and Admin Services

A debug service may carry far more sensitive capabilities than a typical service:

- Reading application logs containing user info or tokens.
- Accessing DBs/queues and mutating data.
- Exposing HTTP endpoints for file uploads, command execution, or internal state inspection.
- Mounting host directories or named volumes holding data.
- Being granted runtime secrets or sensitive environment variables.
- Mounting the Docker socket `/var/run/docker.sock` to control the daemon.

Simply setting `profiles: ["debug"]` **does not reduce the container's privileges when it runs**.

### 9.1. Protect Real Endpoints with Authentication/Authorization

If an admin page exists, authenticate users and check permissions per action (read, write, delete, export). You can place an authenticating reverse proxy in front, or enforce authentication inside the application itself, depending on architecture. Never rely solely on hard-to-guess URLs, "secret" profile names, or an arbitrary client-supplied header.

If sensitive data is involved, add TLS along the real traffic path, session policies, rate limits, audit logging, and least privilege. For production environments, admin tools should use approved access channels such as VPNs, identity-aware proxies, or separate administrative environments.

### 9.2. Restrict Host Ports

Prefer not publishing debug ports at all if access is only needed from containers on the same network. If needed from a dev laptop, consider binding loopback:

~~~yaml
services:
  inspector:
    profiles: ["debug"]
    ports:
      - "127.0.0.1:9090:9000"
~~~

Do not change it to:

~~~yaml
ports:
  - "9090:9000"
~~~

without understanding host bindings and public exposure scope. Wildcard binding can make the service reachable from unintended host interfaces depending on the Docker Engine, firewall, and topology. **Loopback reduces the access surface; it is not authentication**—application-level defenses and infrastructure policies are still needed.

Do not treat `docker compose port inspector 9000` returning `127.0.0.1:9090` as absolute security proof. It reports the current mapping; whether another client can reach it still depends on host/network setup and Docker version.

### 9.3. Separate Networks by Need

If `inspector` only needs to check the API's HTTP endpoints, place it on the network with the API rather than automatically joining the internal database network. Any service connected to both `front` and `back` can become a bridge between the two zones; review that service's traffic and privileges.

Use `networks` or additional firewall/network policies to minimize direct connection paths. Do not confuse **not sharing a network** with **having no way to reach it**: an intermediate service can still provide an API/proxy to another target.

### 9.4. Secrets and Volumes Following Least Privilege

A debug tool may not need real credentials at all. When access to a system is needed, consider read-only, narrowly scoped, short-lived, easily revocable credentials.

- Top-level `secrets` do not auto-grant to every service; grant only in `services.<name>.secrets` where genuinely needed.
- Never mount an entire `./secrets` directory, private SSH keys, or cloud config directories into a debug tool just for convenience.
- Never mount a database's named volume directly into an optional tool without safe procedures; two database processes modifying data simultaneously can corrupt it.
- If `inspector` needs to read demo data, use a `:ro` bind mount and a directory holding strictly non-sensitive data like the lab.
- Data on volumes **can persist after `down`**; turning off a profile does not wipe data, source secrets, or backups.

### 9.5. Avoid the Docker Socket and Privileged Mode

Online debug examples sometimes mount:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

This **is not a safe default choice**. A process with Docker socket access may be able to control containers, mount the host filesystem, or access other resources with the daemon's privileges. Placing that container in a debug profile does not restrict those capabilities once it runs.

Likewise, `privileged: true`, unnecessary capabilities, or running as root with unrestricted filesystem writes increases blast radius if a tool is exploited. Prefer tools needing no special privileges, unprivileged users, read-only mounts, and tightly scoped image capabilities.

### 9.6. Isolate Environments When Risk Is High

If an administrative tool could truly destroy production data, consider a **separate administrative environment** with controlled user/daemon/host or network permissions, rather than leaving the tool inside the same project gated only by `profiles: ["admin"]`.

Separate project names help isolate certain Compose-managed resources, yet **do not provide absolute security isolation**, especially when two projects share the same Docker daemon, use external networks, or share volumes/host paths. For environments holding sensitive data, evaluate host, daemon, account privilege, and backend storage boundaries.

## 10. Diagnosis: Why Did a Profiled Service Fail to Run or Run Unexpectedly?

### 10.1. Observation Command Checklist

~~~bash
docker compose version
docker compose config -q
docker compose config --profiles
docker compose config
docker compose ps -a
docker compose logs --tail=80 api inspector
~~~

For a running service:

~~~bash
docker compose port inspector 9000
docker compose exec -T inspector sh -c 'echo inspector-running'
~~~

If the service is not running, `exec` will fail—that is runtime evidence, not a profile-based access denial mechanism.

Use **the same project name (`-p` or top-level `name`), same `-f` files, variable sources, and Docker context** when comparing `config`, `up`, `ps`, `port`, and `down`.

### 10.2. Error and Resolution Table

| Symptom | Common possibilities | Inspection and fix |
|---|---|---|
| `inspector` does not appear after `up -d` | The `debug` profile is not enabled and the service was not targeted. | Check `profiles`; pass `--profile debug` if intentional. |
| `inspector` unexpectedly starts in CI | Runner has `COMPOSE_PROFILES=debug`, `--profile debug` flag, or script targeting `inspector`. | Inspect actual invocation and non-sensitive env; restrict CI workflow. |
| `inspector` keeps running after omitting `--profile debug` | Container started in an earlier run; omitting a profile does not mean stop. | `docker compose ps -a` then `docker compose stop inspector` or proper project teardown. |
| `docker compose up -d inspector` still runs without enabling profile | This is explicit direct targeting behavior. | Never treat profiles as a permission gate; enforce permissions via Docker/app. |
| API fails to run when `inspector` is not enabled | API has mandatory `depends_on` pointing to a `debug`-only service. | Reverse dependency or design optional properly; check config with real profiles. |
| `smoke` does not run during `up -d` | Job belongs to the `tests` profile. | Invoke `docker compose --profile tests run --rm -T smoke`. |
| `smoke` fails because API is not healthy | `depends_on.condition: service_healthy` unsatisfied or poor healthcheck. | `ps -a`, `logs api`, check readiness endpoint. |
| `inspector` reaches API despite being only in `debug` | Both services share `appnet`. | This is network reachability; enforce auth on API and split networks if unneeded. |
| `inspector` does not see `/run/secrets/api_token` | No grant in `services.inspector.secrets`. | Matches lab design; do not add grants just to make debug checks "pass." |
| `inspector` can view sensitive data | Tool mounted data/secrets or API endpoint lacks authorization. | Audit volumes/secrets/ports/auth; reduce privileges and revoke credentials if needed. |
| `curl :9090` refused despite enabling profile | `inspector` failed startup, port changed, bad bind mount, or not running. | `ps -a`, `logs inspector`, `docker compose port inspector 9000`. |
| `curl :9090` returns OK despite "debug off" | Old container still running or another process holds the host port. | Inspect `docker compose ps` and `docker ps`; identify process owner. |
| `config -q` passes yet startup fails | Valid config does not guarantee free ports, existing mount paths, or usable secrets. | Check `up` errors, logs, mount sources, and Docker context. |
| Multiple CI jobs share a volume | Fixed external volume name; profiles and project names do not split that storage. | Provision per-job resources or isolate backends clearly. |
| Operator targeted the wrong environment | Wrong Docker context or project name. | `docker context show`, `docker compose ls`; verify target before starting/stopping. |

### 10.3. Investigation Flow When Suspecting an Unintended Open Debug Service

~~~mermaid
flowchart TD
    A["Detect reachable debug endpoint"] --> B["Confirm host IP:port<br/>and actual serving container"]
    B --> C["docker compose ps -a<br/>docker ps and port mapping"]
    C --> D{"Which project owns the container?"}
    D --> E["Inspect Compose invocation:<br/>--profile, COMPOSE_PROFILES,<br/>direct target"]
    E --> F["Verify network, secrets,<br/>volumes, mounts, Docker privileges"]
    F --> G{"Sensitive data/credentials exposed?"}
    G -->|Yes| H["Restrict endpoint, preserve evidence,<br/>assess exposure, rotate if needed"]
    G -->|No| I["Stop/remove the right service;<br/>prevent accidental restarts"]
    H --> I
    I --> J["Verify port closed, permission policies,<br/>CI workflows, and alerts"]
~~~

In a real security incident, the order of isolation, evidence preservation, and credential revocation must follow your organization's incident response process. Never delete logs/volumes needed for investigation.

## 11. Profiles and Lifecycle: Do Not Confuse "Disabled" with "Removed"

Suppose a developer runs:

~~~bash
docker compose --profile debug up -d
~~~

Then opens a new terminal and runs:

~~~bash
docker compose up -d
~~~

The second command lacks the debug flag, yet **it is not an undo command** reversing the earlier startup of `inspector`. Runtime state of the project must be checked:

~~~bash
docker compose ps -a
docker ps
~~~

If you want to stop `inspector` explicitly:

~~~bash
docker compose stop inspector
~~~

Or tear down the lab stack in a controlled way:

~~~bash
docker compose --profile debug down
~~~

Before tearing down another project, assess the impact on core services and named volumes. `down` stops and removes project resources within its execution scope; it does **not** merely "turn off the debug profile."

**Distinguish three verbs:**

| Action | Goal | Example |
|---|---|---|
| Omit at startup | Reduce components launched by default. | Do not pass `--profile debug` on a fresh project. |
| Stop a running service | Ensure the debug process actually stops serving. | `docker compose stop inspector` and check status. |
| Revoke permissions/secrets | Cut off future access, including leaked tokens. | Rotate/revoke credentials, fix auth/ACLs, Docker permissions, network policies. |

Only the last action relates directly to **access control**; the first two manage container lifecycle.

## 12. CI Workflows: Enable the Right Profiles Without Exposing Debug Tools

A pipeline may have distinct jobs:

- Lint/build images.
- Start API, DB, and workers for integration tests.
- Run one-shot smoke tests.
- Use a diagnostic container when tests fail.
- Collect logs and clean up the project.

Do not let every job run by default:

~~~bash
docker compose --profile debug --profile tests up -d
~~~

This command can create both an HTTP `inspector` unnecessary for integration tests and mix a one-shot job with long-running services. If `inspector` holds sensitive mounts, enabling debug in the pipeline increases leak exposure.

### 12.1. Recommendation: Start Core, Run Targeted Test Job

With the lab:

~~~bash
docker compose config -q
docker compose up -d api
docker compose --profile tests run --rm -T smoke
~~~

`smoke` is a targeted job orchestrated by Compose after the API becomes healthy per configuration. There is no need to enable the `debug` profile.

If HTTP diagnostics from another container are needed, run the right tool only on demand, control logs, and avoid overly broad secret/volume grants. In many cases, `docker compose logs`, `ps`, an HTTP client, and metrics are sufficient for investigation.

### 12.2. Preserving the Test Exit Code

An illustrative Bash script:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d api || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=100 api
fi

docker compose --profile debug --profile tests down || true
exit "$rc"
~~~

The script checks the API path properly and preserves `smoke`'s exit code. Successful `logs` or cleanup commands **do not turn a failed test into a pass**. If jobs run in parallel, use distinct project names and non-overlapping host ports; avoid shared writable external volumes unless sharing is intended.

Note: Teardown in this example fits **lab/CI projects allowed to tear down everything**. Never copy a raw `down` command into production just to stop a debug tool, as it can stop core services too.

### 12.3. CI Security Practices for Debug Profiles

Verify at minimum:

1. Default pipelines do not accidentally set `COMPOSE_PROFILES=debug`.
2. Debug services do not publish ports to public interfaces without requirements and safeguards.
3. Admin services do not mount the Docker socket, production volumes, or real secrets just for quick debugging.
4. Smoke jobs run with least privilege and never use production credentials when checking demo endpoints.
5. Permission to enable debug is controlled at the **CI/daemon/user permission layer**, not via profile names.
6. Logs and artifacts contain no `printenv` output, tokens, user data, or unredacted Docker inspect dumps.
7. After job completion, verify no containers/ports remain open per teardown procedures.
8. Any tool requiring production access has approval and audit workflows independent of profiles.

## 13. Real-World Scenarios to Analyze

### Scenario A — Admin UI "Hidden" Behind a Profile

A project defines:

~~~yaml
services:
  adminer:
    image: adminer:4
    profiles: ["debug"]
    ports:
      - "8081:8080"
    networks:
      - backend
~~~

This snippet illustrates a risky configuration only; it is not a guide for deploying a public DB admin tool. `profiles: [debug]` keeps Adminer out of normal `up` runs on a fresh project, yet once the container starts it has a host mapping and `backend` network access. **Profiles apply no authentication to Adminer** and do not prove the DB is protected.

A safer design evaluates whether an admin UI is truly needed, least-privilege SQL accounts, authentication, host IP restrictions, network access, TLS/VPN, and container cleanup procedures.

### Scenario B — Debug Job Given Docker Socket Access

A debug service is granted:

~~~yaml
services:
  toolbox:
    image: example/toolbox:dev
    profiles: ["debug"]
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

The risk does not vanish when adding a profile. If `toolbox` is compromised or contains untrusted code, control over the Docker daemon can impact multiple containers and host data. Remove the socket mount unless truly required, or use a separate administrative control mechanism.

### Scenario C — Two Projects Sharing an External Volume

Project A runs the API; project B runs a reporter in the `reports` profile. Both use:

~~~yaml
volumes:
  shared_data:
    external: true
    name: organization_shared_data
~~~

Even though the reporter starts only when its profile is enabled, once running it still accesses the volume per mount permissions. Turning off the profile does not delete/encrypt/revoke data. Different project names also do not split a fixed-name external volume into two separate stores.

### Scenario D — Healthcheck and Profile Causing a Blocked Job

A `smoke` job in `tests` depends on `api` with `condition: service_healthy`. When the API is unhealthy, `smoke` cannot start per the condition. This is a **readiness/dependency** failure, not a permission error from the `tests` profile "locking" the job.

Check `docker compose ps -a`, `logs api`, the health endpoint, and dependency settings before deciding on a fix. Never remove the healthcheck or grant extra secrets to `smoke` just to make the command run.

## 14. Practice Exercises

### Exercise A — Predicting Service Sets by Profile

Given:

~~~yaml
services:
  api:
    image: python:3.12-alpine
  db:
    image: mariadb:11.4
  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
  smoke:
    image: alpine:3.20
    profiles: ["tests"]
~~~

Assuming services are validly runnable and the project is clean, determine which services are selected by:

~~~bash
docker compose up -d
docker compose --profile debug up -d
docker compose --profile tests up -d
docker compose up -d inspector
~~~

**Pass criteria:** Distinguish unprofiled services from profiled services and explain the meaning of **targeting `inspector`** even without `--profile debug`.

### Exercise B — Refuting the "Profile Is a Password" Argument

A colleague says: "Nobody can enter the admin UI because I set `profiles: [debug]` and did not enable debug in the default run." Refute this with at least four points: direct targeting, activation variables/flags, previously running containers, and HTTP auth/network/host ports.

**Pass criteria:** Do not merely say "profiles are insecure"—clearly distinguish **startup selection** from **authentication/authorization**.

### Exercise C — Verifying Networks Are Not Split by Profile

Using the lab from section 6:

~~~bash
docker compose up -d
docker compose --profile debug up -d
docker compose exec -T inspector python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:8000/api').status)"
~~~

**Pass criteria:** `inspector` can call the API over the shared network despite belonging to the `debug` profile. Explain why, if the API has sensitive endpoints, it must still enforce authentication and authorization.

### Exercise D — Verifying Per-Service Secret Grants

In the lab:

~~~bash
docker compose exec -T api sh -c \
  'test -s /run/secrets/api_token && echo mounted'

docker compose exec -T inspector sh -c \
  'test ! -e /run/secrets/api_token && echo not-mounted'
~~~

**Pass criteria:** Understand that the API receives the secret due to `services.api.secrets`, while `inspector` does not due to lacking a grant; this difference **does not arise from the profile name**. Never print the secret contents.

### Exercise E — Fixing a Broken Dependency

A core service has `depends_on: [metrics]`, while `metrics` runs only in the `observability` profile. Propose how to fix this if `metrics` is genuinely optional, explaining why the API must not be forced to wait on `metrics` in every environment. On Compose versions supporting `required: false`, analyze its limits and validate `config` across each profile.

**Pass criteria:** Keep core free of mandatory dependencies on non-essential observability tools.

### Exercise F — Reviewing an Admin Debug Configuration

Given:

~~~yaml
services:
  debug_admin:
    image: example/admin:dev
    profiles: ["debug"]
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./secrets:/secrets
    ports:
      - "9090:9090"
~~~

Identify at least five security risks and design mitigations: drop unnecessary privileges, remove the Docker socket, grant only required secrets, protect endpoints, restrict networks/host IPs, and add auth and auditing.

**Pass criteria:** Do not propose "renaming the profile to `admin-secure`" as a fix.

### Exercise G — Lifecycle When Turning Off a Profile

You used `docker compose --profile debug up -d` to run `inspector`. Afterward, you ran `docker compose up -d` without profiles. State the assumptions you must not make, the commands to inspect state, and the deliberate action to stop `inspector`.

**Pass criteria:** Do not treat omitting the flag as revoking permissions or issuing a stop command.

### Exercise H — CI Testing Without Enabling Debug

Write a workflow to run the API, the `smoke` job in `tests`, preserve the exit code, and clean up after testing. Explain why `debug` need not be enabled and why a separate project name does not isolate a fixed-name external volume.

**Pass criteria:** CI does not open unnecessary admin tools, failing tests return non-zero, and cleanup never masks errors.

### Exercise I — Controlling Environments and the Docker Daemon

Suppose dev, staging, and prod share a Compose file containing debug tools. Design how to restrict who may enable tools, choose networks/ports/secrets, and revoke credentials if a tool is exposed. Clearly draw the boundaries between profiles, CI/IAM systems, host/daemon permissions, and application authorization.

**Pass criteria:** Profiles are used strictly for service selection; security decisions live in the appropriate mechanisms.

## 15. Review Questions

1. What is the primary purpose of `services.<name>.profiles`?
2. How does a service without `profiles` differ from a service with `profiles: [debug]` when `docker compose up -d` runs on a fresh project?
3. Why can `docker compose up -d inspector` run `inspector` even without `--profile debug`?
4. Is `COMPOSE_PROFILES` a secret or credential for granting access?
5. If a debug container is already running, does omitting the profile in the next Compose command automatically close its port and revoke privileges?
6. Can two services in different profiles yet on the same network exchange HTTP traffic when both are running?
7. Why do top-level `secrets` alone or having the `debug` profile not decide whether the secret file is mounted into `inspector`?
8. If `inspector` has `ports: ["9090:9000"]`, does the `debug` profile prevent the host from reaching that port once `inspector` is running?
9. Why is binding debug to `127.0.0.1` an exposure-reduction measure rather than authentication?
10. Why is mounting the Docker socket into a service in the `debug` profile still a major risk?
11. What is wrong with `api depends_on inspector` if `inspector` is turned off by profile and the API does not actually need it?
12. What startup problem does `depends_on.condition: service_healthy` solve, and which access permissions does it not solve?
13. What unintended components might `--profile debug --profile tests up -d` start?
14. Why is a separate project name insufficient to guarantee data isolation if an external volume or Docker daemon is shared?
15. What minimum checks should be performed when an admin/debug tool is found unexpectedly open?
16. When should an administrative tool live in a separate environment/daemon instead of merely using a profile?
17. Clearly distinguish **"not selected to start"**, **"stopped"**, and **"not permitted to access"**.

**Remember:** **Profiles are not a security mechanism.** `profiles`, `--profile`, and `COMPOSE_PROFILES` only govern **service selection in Compose invocations**. A profiled service can still be targeted to run; a running container is not automatically stopped just because the profile is absent from a later command; once running, it retains its configured networks, ports, secrets, volumes, and Docker privileges. Use profiles to manage **optional services**, while authentication, authorization, network policy, secret grants, host port restrictions, daemon permissions, and audit processes are the layers actually required to protect the system.
