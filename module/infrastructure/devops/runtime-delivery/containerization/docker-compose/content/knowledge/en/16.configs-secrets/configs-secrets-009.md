# Designing Secret Rotation and Revoking Old Values in Docker Compose

In a Docker Compose stack, an API may use a token to call external services, a worker needs a database password, and a reverse proxy uses a private key for TLS connections. These secrets **should not live forever**. They can expire, become suspected of compromise, require scheduled rotation, or need revocation when personnel, access rights, or integrations change.

A common operational mistake is **merely changing a value in `.env` or a Compose secret file and thinking the old credential has been revoked**. Updating a host file, having a container process read the new value, and having the authentication system **stop accepting the old value** are **three distinct states**. Skipping a step can break connectivity or leave an old key valid.

This lesson belongs to the **Configs and secrets** chapter of the **DEVOPS_DOCKER_COMPOSE** module. It focuses on designing verifiable **rotation** and **revocation** in a multi-service stack with networks, volumes, environment variables, healthchecks, and startup dependencies. The hands-on section uses **dummy tokens**, file-based Compose secrets, and a test API to observe old/new key acceptance stages without printing secret values to logs.

## 1. Objectives and Responsibility Boundaries

After this lesson, you will be able to:

1. Distinguish **issuing a new credential**, **distributing**, **activating**, **migrating consumers**, **revoking the old credential**, and **cleaning up copies**.
2. Understand that secrets exist at the **issuing/authentication authority**, in **files/secret managers**, and in **process memory**, each with its own lifecycle.
3. Design key rotation using an **overlap window** to minimize downtime when systems support two active keys.
4. Handle cases **that do not support multiple credentials** or require immediate revocation due to exposure.
5. Use Compose `secrets:` to grant files to the right services instead of putting passwords in `environment:` or CLI commands.
6. Know when to run `docker compose up -d --force-recreate SERVICE`, when an app must reload itself, and why `restart` is not a complete rotation mechanism.
7. Verify **both successful authentication with the new key and rejection of the old key**, instead of looking only at whether a service shows `healthy`.
8. Design checklists for CI/CD, alerting, audit logs, rollbacks, and emergency response when credentials are suspected of exposure.

**Scope:** Docker Compose orchestrates configuration, containers, networks, and secret file delivery. Compose is **not** an identity management system or credential issuer. To **truly revoke** a password or token, you must act on the issuing/authentication authority (database, cloud IAM, API provider, PKI, secret manager, or application auth server).

## 2. How Does Rotation Differ from Revocation?

| Concept | Meaning | Example | Who Decides? |
| --- | --- | --- | --- |
| **Provision** | Create a new credential | Issue API key B with least privilege | API provider / secret authority |
| **Distribute** | Deliver new credential where consumers can read it | Write new secret file for worker | Secret manager, CI/CD, and host provisioning |
| **Activate** | Service begins using new credential | Worker switches from key A to B | Application + rollout workflow |
| **Overlap** | Temporarily accept both A and B | Server accepts two keys during transition | Authentication authority, if supported |
| **Revoke** | End validity of A at auth source | Disable key A at API provider | **Authority**, not `docker compose down` |
| **Retire/cleanup** | Delete unneeded old copies | Remove secret file A, CI artifacts, and reachable copies | Operations team per retention policy |

**Key takeaway:** *deleting the old file* only removes one **copy**. If token A is still accepted by the API provider, anyone holding a copy of A can keep using it. Conversely, if the provider revokes A while the worker still reads A, the worker fails authentication until switched to B.

### 2.1. Three State Layers Must All Align

```mermaid
flowchart LR
    A["Issuing / auth authority"] -->|"Issues & allows B; revokes A"| B["Secret store or host file"]
    B -->|"Compose grants /run/secrets/..."| C["Consumer container"]
    C -->|"Reads or reloads B"| D["Process uses B"]
    D -->|"Calls API/DB"| A
```

A rotation cycle is complete only when:

- **Authority:** B is active, and A is revoked per policy.
- **Distribution:** all active consumers receive B; no deployment path accidentally re-injects A.
- **Processes:** applications/connection pools actively use B, not merely have file B on the filesystem.
- **Verification:** business operations succeed with B; controlled test using A fails or equivalent proof exists from the authority.
- **Traceability:** credential version, cutover timestamp, and outcomes are recorded **without logging values**.

## 3. Inventory Before Changing Secrets

Never start rotation by blindly editing a single file. First identify:

| Question | Why Does It Matter? |
| --- | --- |
| Which system issues and validates the credential? | Identifies where to **truly revoke** |
| How many consumers and replicas exist? | Prevents missing containers, background jobs, CI runners, or older environments |
| Is the credential read at startup or per request? | Determines whether reload, restart, or recreation is needed |
| Does the authority allow two keys active simultaneously? | Determines whether an overlap window or hard cutover is needed |
| Does the credential have scopes, TTL, audience, or expiry? | Reduces risk and guides transition scheduling |
| Are credentials cached or held in connection pools? | Prevents having a fresh file while connections remain on A |
| Are there signed tokens, sessions, or long-lived JWTs? | Revoking a signing key does not immediately invalidate all previously issued tokens |
| Where has the secret ever appeared? | Identifies logs, Git, artifacts, backups, images, clipboards needing cleanup |
| Is rollback compatible with revoked state? | Never "roll back" by re-enabling a suspected compromised key |

Example for a worker using PostgreSQL:

- **Authority** is the database holding configured roles/passwords.
- **Distribution source** may be a secret manager or a file on the Docker host.
- **Consumer** is the worker reading the secret file and connecting to service hostname `db`.
- **Volume** stores the database data directory independently from the worker's secret file.
- **Healthcheck** on the database can report healthy even when the worker's password is wrong.

Skipping inventory can leave `api` working while `scheduler`, `migration`, or a CI job using credential A fails.

## 4. Preferred Strategy: Two Active Credentials During a Short Window

When the authority supports issuing two equivalent keys or identities, choose **issue B → migrate consumers → revoke A**.

```mermaid
sequenceDiagram
    participant O as Operator / CI
    participant Auth as Auth Authority
    participant C as Compose Consumer
    O->>Auth: Provision key B (scoped/TTL)
    Auth-->>O: Key B active, A still active
    O->>C: Deliver B to secret store/file
    O->>C: Reload or recreate consumer
    C->>Auth: Test operation with B
    Auth-->>C: Success
    O->>Auth: Revoke key A
    O->>Auth: Verify A is no longer valid
    Auth-->>O: A rejected
    O->>O: Clean up copies of A and save non-secret audit
```

### 4.1. Phases and Transition Criteria

| Phase | Authority Accepts | Active Consumers Use | Exit Criterion |
| --- | --- | --- | --- |
| S0 — Pre-rotation | **A** | A | Healthy baseline exists |
| S1 — Provision new | **A + B** | A | B created with right scope/TTL and verified permissions |
| S2 — Gradual cutover | **A + B** | Mix of A and B | All replicas/jobs tracked; safe transition window |
| S3 — Cutover complete | **A + B** | **B** | Smoke/integration tests with B pass; zero consumers on A |
| S4 — Revoke | **B** | B | Authority rejects A; B continues passing |
| S5 — Cleanup | **B** | B | Unneeded copies of A removed; alerts/audit finalized |

**Set a deadline on overlap.** The longer the overlap window, the longer credential A remains a risk. Yet revoking A too early breaks replicas/jobs still on A. Base duration on rollout scale, observability lag, client cache TTLs, job durations, and sensitivity.

**Use overlap only when A is not suspected of compromise and policy allows it.** If A shows signs of exposure, the top priority is minimizing attacker use of A; see emergency response below.

### 4.2. Do Not Reuse One Key Name Without Version History

In registries/secret stores, track non-sensitive metadata such as:

- `credential_id` or version: `payment-api-2026-11`.
- Owner, environment, consuming services, scopes, creation time, and expiration.
- Status: `issued`, `active`, `deprecated`, `revoked`.
- Rollback plan, on-call contact, and audit ID.

**Never record the token/password value itself** in issues, Git commits, dashboards, container labels, or logs. A version label is usually enough to diagnose which version a service uses without exposing the secret.

## 5. What If A and B Cannot Be Accepted Simultaneously?

Not every service supports multiple API keys or equivalent accounts.

### 5.1. Single-Password Mechanisms

If an authority allows only one password per account:

1. Create a controlled cutover plan and schedule a maintenance window if needed.
2. Prepare the new credential per service mechanisms; avoid printing it in commands/logs.
3. Deliver the new configuration to consumers in a ready-to-apply form.
4. Change the credential at the authority and update/recreate consumers within a tight window.
5. Verify both connectivity and business operations; watch for auth errors.
6. If it fails, execute a **safe password-change workflow** at the authority rather than editing files alone to "roll back."

Where possible, replace a shared account with **two separate accounts/roles** having equivalent permissions: create role B, migrate clients, then disable role A. This depends on database policy and role-creation privileges; it is not always possible.

### 5.2. PostgreSQL Password Does Not Change Just Because the Compose File Changed

Example of a database already holding data in a named volume:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "example-only"
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

`POSTGRES_PASSWORD` in the official PostgreSQL image is normally used **when initializing a fresh cluster with an empty data directory**. Changing the Compose variable and running `up -d` does not alter the password of an existing role stored in `pgdata`. Real rotation must update the credential **inside the database** via an approved admin procedure alongside updating clients.

**Never delete `pgdata` just to rotate a password.** Persistent data and authentication state are separate concerns requiring planned management.

### 5.3. JWTs, Signing Keys, and Issued Tokens

When rotating a JWT signing key:

- Distinguish the **key used to sign new tokens** from **keys used to verify existing tokens**.
- Switching signing keys may require verifiers to accept both old and new key IDs during a transition window.
- Removing the old key can reject old tokens, though behavior depends on verifier architecture, caches, and trusted key lists.
- If the system lets old tokens remain valid until expiry, **that is not instant revocation**.

Do not treat the file-secret example in this lesson as a complete JWT/signing-key management design. JWKS, key IDs, TTLs, revocation lists, and cross-service synchronization require dedicated architecture.

## 6. Compose Secrets, Configs, and Environment: Choosing the Right Channel

Compose can deliver **secrets as files** to services:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

This syntax illustrates the structure; `example/api:1.0` is a placeholder. On Linux containers, the secret usually appears at `/run/secrets/api_token`. The app must **actively read the file** (or use `*_FILE` if supported by an official image), rather than waiting for Compose to convert the file into an environment variable.

### 6.1. Key Facts About Local Compose

- File-based Compose secrets avoid **putting secret values into `environment:` or interpolated YAML**.
- Compose grants secrets only to **services declared** in `services.<name>.secrets`, not automatically to every service in the project.
- In local Compose on Docker Engine, file-sourced secrets rely on **host file mounts**. This is **not automatically an encrypted vault** or a centralized secret management service.
- Privileged users on the Docker host/daemon or with access to source files can still read the contents. Keep real secrets out of Git and build contexts.
- Mounting a secret file does not guarantee the app **auto-reloads** when values change. Many apps read once at startup.
- How source files are updated (in-place write vs. new file replacement), host OS, and mount behavior affect whether containers see updates. **Controlled container recreation** is usually clearer when ensuring the new version is loaded.

**Do not equate local Docker Compose with Docker Swarm secrets.** Swarm manages and distributes secrets differently; creating a new Swarm secret, attaching the new version, and removing the old secret is a distinct workflow. Commands or guarantees from Swarm do not automatically apply to Compose on a standalone Engine.

### 6.2. Configs Are Not Secrets

Compose `configs:` suits **non-sensitive configuration**, such as feature flags or routing config files:

```yaml
services:
  app:
    image: example/app:1.0
    configs:
      - app_settings

configs:
  app_settings:
    file: ./config/settings.yaml
```

Configs can be delivered to services as files, yet **never use `configs` as a secret store just because it mounts files**. Config display surfaces, read permissions, and publishing workflows require separate consideration. Routing tables or HTTP timeouts are configs; API tokens, private keys, and passwords are secrets.

### 6.3. Ways Credentials Easily Leak

```yaml
# DO NOT USE with real credentials.
services:
  api:
    image: busybox:1.36
    environment:
      API_TOKEN: "${API_TOKEN:?missing API_TOKEN}"
```

Interpolated values can appear in `docker compose config` and reside in container environments readable via `docker inspect` by anyone with Docker access. `.env`, `env_file`, and `--env-file` are not encryption tools.

Likewise, **never** write tokens into:

- `build.args` or Dockerfile `ARG`; for authenticated builds, prefer BuildKit secret/SSH mounts.
- URLs with query strings or CLI arguments visible in process lists and shell history.
- Image tags, labels, volume names, filenames, or service names.
- stdout/stderr, HTTP logs, stack traces, CI logs, or incident support bundles.

You can run `docker compose config --quiet` to check syntax without printing the whole configuration. However, `--quiet` **is not an absolute secret-hiding mechanism**, and errors or traces can still contain sensitive data.

## 7. Lab: Replacing Token A with B and Proving A Is Rejected

This lab simulates a **simple authority** as a custom HTTP API accepting tokens listed in `accepted_keys.txt`. Clients read their active token from another secret file. We walk through the exact states:

```text
S0: API accepts A          | Client uses A        → HTTP 200
S1: API accepts A + B      | Client still uses A  → HTTP 200
S2: API accepts A + B      | Client switches to B → HTTP 200
S3: API accepts only B     | Client uses B        → HTTP 200
S4: API accepts only B     | Legacy client uses A → HTTP 401
```

**These tokens are dummy strings holding no real access.** HTTP in the lab runs only on the internal Docker network and **publishes no host ports**. This demonstrates credential lifecycle management, **not production authentication**: real systems require TLS, replay protection, account/key governance, rate limiting, auditing, and professionally designed authentication policies.

### 7.1. Directory Structure

Create a `compose-secret-rotation-lab` directory:

```text
compose-secret-rotation-lab/
├── compose.yaml
├── server.py
├── client.py
├── .gitignore
└── secrets/
    ├── accepted_keys.txt
    ├── client_key.txt
    └── legacy_key.txt
```

**`.gitignore` file:**

```gitignore
secrets/
.env
.env.*
!.env.example
__pycache__/
```

Use `.gitignore` to avoid accidentally committing **newly created** files; it does not erase credentials already committed to Git history. For projects with Docker build contexts, add a matching `.dockerignore` to prevent `COPY`ing secrets into images; this lab uses standard Python images with no build step.

Create **exact single-line** contents for the test files:

**`secrets/accepted_keys.txt`:**

```text
training-token-A-not-real
```

**`secrets/client_key.txt`:**

```text
training-token-A-not-real
```

**`secrets/legacy_key.txt`:**

```text
training-token-A-not-real
```

`legacy_key.txt` **exists solely to test old-key rejection in the lab**; in real deployments, never keep copies of revoked credentials lying around. For real secrets, generate files from a secret manager or controlled provisioning, restrict read permissions, and avoid printing contents in terminals.

### 7.2. `server.py`: Accepts Only Provisioned Keys

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import hmac

# Read once at startup; file edits require recreating/reloading the service.
path = Path("/run/secrets/accepted_keys")
accepted = tuple(
    item.strip()
    for item in path.read_text(encoding="utf-8").splitlines()
    if item.strip()
)

if not accepted:
    raise RuntimeError("No active credentials configured")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, message: str) -> None:
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.respond(200, "healthy")
            return

        if self.path != "/private":
            self.respond(404, "not found")
            return

        header = self.headers.get("Authorization", "")
        candidate = header[7:] if header.startswith("Bearer ") else ""
        allowed = bool(candidate) and any(
            hmac.compare_digest(candidate, key) for key in accepted
        )
        self.respond(200 if allowed else 401, "allowed" if allowed else "denied")

    def log_message(self, fmt: str, *args: object) -> None:
        # Never log request headers, URLs carrying tokens, or key contents.
        print("HTTP request processed", flush=True)


print("API ready; credentials loaded", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Explanation:

- Server reads `/run/secrets/accepted_keys` at **startup**, then keeps the accepted list in memory.
- `/health` returns a simple liveness response **requiring no token**; this endpoint does not verify whether any specific credential remains valid.
- `/private` reads the Authorization header and returns **200** if the token matches the list, or **401** if rejected.
- `hmac.compare_digest` avoids naive string comparison in the demo; that **does not** make this illustrative app a production auth solution.
- Logs emit only a non-sensitive message; **token values are never logged**.

Because the server reads the secret **once**, in this lab we deliberately **recreate the API** after each edit to `accepted_keys.txt`. That makes loading new credentials explicit and independent of cross-platform bind-mount sync details.

### 7.3. `client.py`: Sends Credential Yet Prints Only HTTP Status Code

```python
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

token = Path("/run/secrets/client_key").read_text(encoding="utf-8").strip()
if not token:
    raise RuntimeError("Client credential is empty")

request = Request(
    "http://api:8080/private",
    headers={"Authorization": "Bearer " + token},
)

try:
    with urlopen(request, timeout=5) as response:
        print("HTTP status:", response.status)
except HTTPError as error:
    print("HTTP status:", error.code)
```

Client reads its own secret file, calls the service via **hostname `api`** on the Compose network, and prints only the **HTTP status code**. In this demo, port `8080` is not published to the host since only internal connectivity is needed.

**Security note:** Sending bearer tokens over unencrypted HTTP is acceptable only in an isolated lab using dummy tokens. In real systems, use HTTPS/TLS and proper authentication; never transmit real tokens in plaintext or print request headers.

### 7.4. `compose.yaml`: Granting Secrets to the Right Services

```yaml
name: compose-secret-rotation-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /app
    volumes:
      - type: bind
        source: ./server.py
        target: /app/server.py
        read_only: true
        bind:
          create_host_path: false
    secrets:
      - source: api_accepted
        target: accepted_keys
    command: ["python", "-u", "/app/server.py"]
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: python:3.12-alpine
    profiles: ["tools"]
    volumes:
      - type: bind
        source: ./client.py
        target: /app/client.py
        read_only: true
        bind:
          create_host_path: false
    secrets:
      - source: client_current
        target: client_key
    depends_on:
      api:
        condition: service_healthy
    command: ["python", "-u", "/app/client.py"]

  legacy-check:
    image: python:3.12-alpine
    profiles: ["tools"]
    volumes:
      - type: bind
        source: ./client.py
        target: /app/client.py
        read_only: true
        bind:
          create_host_path: false
    secrets:
      - source: client_legacy
        target: client_key
    depends_on:
      api:
        condition: service_healthy
    command: ["python", "-u", "/app/client.py"]

secrets:
  api_accepted:
    file: ./secrets/accepted_keys.txt
  client_current:
    file: ./secrets/client_key.txt
  client_legacy:
    file: ./secrets/legacy_key.txt
```

**Distinguishing the roles:**

| Component | Secret Seen | Role |
| --- | --- | --- |
| `api` | `/run/secrets/accepted_keys` | List of tokens accepted by API in the current phase |
| `client` | `/run/secrets/client_key` | Token **currently used by active consumers** |
| `legacy-check` | `/run/secrets/client_key`, sourced from legacy file | Tool proving token A is rejected after revocation |
| Host | All three dummy files under `secrets/` | Lab source files; require protection if holding real secrets |

Both clients run the **same program**, yet receive **different secret sources**. This illustrates how Compose scopes secrets per service and maps target filenames to fit the application's interface.

`profiles: ["tools"]` prevents both clients from starting automatically during default `docker compose up -d`. Running `docker compose run --rm client` or `legacy-check` launches each client once; Compose handles the `api` dependency as declared. This lab uses no named volumes and publishes no host ports.

### 7.5. Phase S0: Token A Is Valid

In the project directory:

```bash
docker compose version
docker compose config --quiet
docker compose up -d api
docker compose ps
docker compose run --rm client
```

Expected output from client:

```text
HTTP status: 200
```

This is the baseline: API accepts A, client uses A. To observe health:

```bash
docker compose logs --tail=20 api
```

API logs only `API ready; credentials loaded` and processed-request notices. **You do not need to print tokens** to prove a request was accepted.

### 7.6. Phase S1: Add B Without Removing A Yet

Open `secrets/accepted_keys.txt` **on the host** and change it to:

```text
training-token-A-not-real
training-token-B-not-real
```

Leave `secrets/client_key.txt` holding A. Recreate API so the process re-reads the list:

```bash
docker compose up -d --force-recreate api
docker compose run --rm client
```

Output:

```text
HTTP status: 200
```

**Meaning:** API is now in the phase accepting **both A and B**; an older consumer still using A continues working. This is the transition window for updating consumers, not revocation yet.

Do not extend this window indefinitely. With real tokens, the authority must issue B with proper scopes/TTL and bound how long A stays active.

### 7.7. Phase S2: Switch Consumer to B

Edit `secrets/client_key.txt` **on the host** to:

```text
training-token-B-not-real
```

Run a **new** client container:

```bash
docker compose run --rm client
```

Expected output:

```text
HTTP status: 200
```

Because `docker compose run --rm client` creates a fresh one-off container, the client reads the secret file at launch. In real systems, consumers may be long-running services or multiple replicas; you must **reload/recreate** every running instance and verify they actually use B.

**Pre-revocation gate:** zero active consumers still rely on A aside from controlled tests. A single HTTP 200 from **one client** does not prove every replica or job has migrated.

### 7.8. Phase S3: Revoke A at the Simulated Authority

Edit `secrets/accepted_keys.txt` **on the host** so **only B remains**:

```text
training-token-B-not-real
```

Recreate API:

```bash
docker compose up -d --force-recreate api
```

Confirm B is still accepted:

```bash
docker compose run --rm client
```

Output:

```text
HTTP status: 200
```

Next run the dedicated legacy client, whose secret file **still holds dummy A solely for this exercise**:

```bash
docker compose run --rm legacy-check
```

Expected output:

```text
HTTP status: 401
```

**This is the most important test of the lesson:** A **is no longer accepted by the simulated authority**, while B continues working. If you only changed the client file to B **without** removing A from the accepted list, token A would still be valid and revocation would be **incomplete**.

In production, revoking A must happen **at the authentication provider** (e.g., disabling/revoking an API key or changing/locking a database credential). Editing the accepted file only simulates authority behavior in the lab.

### 7.9. Phase S4: Clean Up Copies and Finish

In a real system, after verifying A is revoked:

- Delete or disable copies of A in secret managers, CI variables, and host files per permissions and policy.
- Inspect image layers, build logs, artifacts, issues, and other unneeded copies if ever recorded by mistake.
- Ensure no stale automated job or other Compose file remains configured to use A.
- Record credential ID/version and verification outcome **without storing A/B values** in reports.

In the **lab**, `legacy_key.txt` is just a dummy token and can remain until the exercise ends to re-verify results. Once finished:

```bash
docker compose down
```

Files under `secrets/` are **host files**, so `docker compose down` **does not delete them**. To clean up lab files, remove them explicitly inside the lab folder using normal file operations; never run recursive deletes outside the lab folder.

### 7.10. What the Lab Proves and Does Not Prove

**The lab proves** these relationships:

- Compose grants files to containers per service.
- API reads the credential list at startup and requires recreation to load updates.
- Active clients can transition A → B before A is revoked.
- Once the simulated authority accepts only B, requests using A return 401.

**The lab does not prove** the security of a production token manager, TLS, zero-downtime HA/rolling deployments, private keys, anti-replay protections, host hardening, or external provider revocation policies. Values A/B are **study data**, not real secrets requiring protection.

## 8. Deciding Between Reload, Restart, or Recreate When Secrets Change

No single command fits every image and authentication system.

| Situation | Action Usually Needed | What Must Be Verified |
| --- | --- | --- |
| App reads secret file **on every request** | May need no restart if updated mount content appears cleanly | Prove the app sees the new version on that platform/mount |
| App reads secret **once at startup** | Restart/recreate or app-supported reload mechanism | New process actually uses B |
| Host secret file was **replaced with a new file** | Usually recreate service to guarantee fresh mount attachment | Do not rely on unverified mount sync |
| Changed secret source/path in `compose.yaml` | `docker compose up -d SERVICE` to apply config; may recreate | Container gets the right target file and mount |
| Secret manager supports **versioned dynamic secrets** | Sync version, restart/reload per integration | Consumer receives right version/TTL |
| API provider revokes key A | Update at **authority**, independent of containers | A is actually rejected at the auth endpoint |
| Changed `POSTGRES_PASSWORD` with existing DB named volume | Credential update workflow **inside database** + clients | Do not assume Compose env alters existing role passwords |
| Old JWTs still unexpired | Corresponding token/signing-key revocation process | Know clearly when old tokens stop being accepted |

`docker compose restart SERVICE` **does not apply Compose configuration changes requiring container recreation**, and must not be assumed to refresh file mounts across all mechanisms. Whenever file/secret behavior is ambiguous, use controlled rollout/recreation, inspect images/configs, and test auth at the application layer.

`docker compose up -d --force-recreate SERVICE` is an explicit way in this lab to reload secret files when the server reads only once. However, it can interrupt service in a single-instance Compose project. When HA/zero-downtime is required, use multiple replicas, load balancing, and readiness checks rather than assuming Compose guarantees seamless rolling updates.

### 8.1. Healthchecks Do Not Replace Access Verification

The `/health` check in the lab returns 200 as long as API is running, **even if clients are sending the wrong token**. Therefore:

- `healthy` does not prove consumers received credential B.
- HTTP 200 on a **request authenticated with B** is a separate check.
- HTTP 401 on a **request using A after revocation** is yet another check.
- On a DB, `pg_isready` mostly checks if the database accepts connections; it does not replace logging in and running business queries with the new password.

Keep these checks separate so when something breaks, you know whether the fault lies in **availability**, **network/DNS**, **credentials**, or **authorization**.

## 9. Operational Workflow for Multi-Service Stacks

Suppose a project has `api`, `worker`, `db`, and `redis`:

```mermaid
flowchart TD
    A["Secret authority / manager"] -->|"Credential version B"| C["Provisioned on Docker host/CI"]
    C -->|"Mounted to right service"| API["api"]
    C -->|"Mounted to right service"| W["worker"]
    API -->|"DNS db:5432"| DB[("PostgreSQL / named volume")]
    W -->|"DNS db:5432"| DB
    API --> R["Redis"]
```

Recommended workflow:

1. **Inventory:** identify every API, worker, migration job, scheduler, CI job, and replica using credential A.
2. **Provision B:** create the new credential at the authority with scoped permissions/TTL; never put B in Git or docs.
3. **Distribute:** update the new version in the secret store/files granted to the right services; lock down host read permissions.
4. **Rollout:** update consumers incrementally without taking down the database unnecessarily; use `up -d --no-deps SERVICE` when dependencies are already managed and healthy.
5. **Verify:** run smoke/integration tests authenticating with B, watch logs for `401`/`403`/DB auth errors, and track metrics by **credential ID/version**.
6. **Revoke A:** revoke at the authority once confirmed no valid clients still need A (or immediately in an incident).
7. **Verify deny:** controlled requests with A must fail; verify revocation propagation and token caches/TTLs if applicable.
8. **Cleanup + audit:** remove any reachable copies of A and finalize the rotation record.

Compose components to coordinate:

- **Networks:** API/worker reach services via service name `db`, never hardcoded container IPs.
- **Volumes:** the DB data directory persists across consumer recreations; never run `down -v` to rotate credentials.
- **Healthchecks/`depends_on`:** coordinate startup ordering, not authorization proofs.
- **Secrets:** grant per service, never emit into `environment`/logs.
- **Configs:** use for non-sensitive parameters like endpoint names, timeouts, and version labels.
- **Images:** when restarting/recreating consumers, know the exact deployed image; never drift onto an unapproved tag during a secret rotation.

### 9.1. Rollback Depends on Timing

| When Failure Occurs | Can You Fall Back to A? | Resolution |
| --- | --- | --- |
| Before revoking A, no suspected leak | **Possible**, if policy allows and authority still accepts A | Halt B rollout, diagnose bug, restore consumers safely |
| After revoking A | **Do not rely on A** for rollback | Fix B configuration or **issue a fresh credential C** if B is broken |
| A suspected or confirmed leaked | **Never** restore A | Revoke A immediately; replace with a clean new credential |
| Both A and B fail after authority change | Never wipe DB/volume to "reset" | Use emergency admin access per policy, restore safe access, verify data |

Rolling back code or images does not roll back database or secret-authority state. Once A is revoked, "reverting to an old image" may leave containers still looking for A and failing. Software versions should stay compatible with **current credential fetching**, never baking A into images.

## 10. Emergency Response When a Credential Is Suspected of Exposure

Overlap strategies suit **planned rotation**, not always **incident response**.

When A shows signs of exposure:

1. **Assess and contain:** identify the affected credential, scope, everywhere it was granted, and any unusual activity.
2. **Revoke/disable A at the authority as soon as practicable**, following incident procedures and weighing service impact. Do not keep A valid merely to avoid breaking an old consumer.
3. **Issue a clean B or C with least privilege**, distinct from A; tighten permissions or block abused paths if needed.
4. **Deliver the new credential to all consumers** and reload/recreate under emergency procedures.
5. **Verify:** new credential works, A is rejected, no job re-provisions A automatically, and unusual activity stops.
6. **Remediate exposure surfaces:** CI logs, chat, issues, artifacts, Git history, environments, image build args, and overly permissive backups.
7. **Audit and prevent:** record timestamps, credential IDs, permission changes, scrubbed logs, and preventive improvements.

If a credential appeared in a committed Git file, adding `.gitignore` or amending a later commit **does not revoke** the exposed credential. Likewise, deleting a CI artifact **does not** erase copies already ingested by log aggregators or downloaded by someone. Authority-level revocation and impact analysis remain paramount.

### 10.1. Never Log Secrets While Investigating

Avoid these commands with real credentials:

```bash
# DO NOT RUN when the environment holds real secrets:
docker compose config --environment
docker compose config
docker inspect <CONTAINER_ID>
```

Output from these commands can expose environment variables, URLs, paths, and sensitive metadata depending on the stack. With file-based Compose secrets, values need not appear in the model, yet **applications, shell traces, or debug tools can still print them**.

To know which version is active, log a **non-sensitive version ID** (managed separately) and authentication outcomes—never tokens, Authorization headers, or connection strings with passwords. Secret manager/CI log masking helps, yet does not guarantee every encoded or sliced variant of a token gets masked.

## 11. Testing and Observing to Confirm Rotation Truly Succeeded

A solid verification plan checks both directions:

| Check | Expected After Rotation | Why Needed |
| --- | --- | --- |
| Active consumer uses B | **Succeeds** | Proves B is delivered and used by the application |
| Legacy consumer uses A | **Rejected** | Proves revocation took effect |
| Service healthcheck | **Healthy** | Rules out dead/unavailable services |
| Auth error logs | Zero errors from legitimate consumers still using A | Catches missed jobs/replicas |
| Authority audit | A shows revoked/disabled | Proof at the decision point |
| Token TTL/cache | Revocation propagates per policy | Avoids "revoked on dashboard" while system still accepts old tokens |
| Logs/artifacts | Zero credential values | Avoids creating new leaks during remediation |
| Data/volumes | Untouched by unintended edits/deletes | Rotation must never lose persistent data |

**Do not declare success merely because** `docker compose ps` shows `running`. A process can keep running while continuously receiving HTTP 401 from an external service. Authenticated tests with B and rejection tests with A must be **explicit signals**.

### 11.1. Catching Missed Consumers

For instance, a worker running only nightly might not use the new credential during daytime verification. Before revoking, check for:

- Schedulers, CI tasks, migration jobs, cron jobs, or replicas missed during rollout.
- Connection caches and credentials held in application memory.
- Staging/test environments accidentally using production credentials.
- Failed jobs and retry queues referencing old files/secrets.
- Long-lived connections needing reconnection after credentials change.

If not all consumers can be observed immediately, set a clear **deadline, alerting, and cutover plan**. Never leave key A valid indefinitely out of fear of a rare job.

## 12. Common Risks and Resolutions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Edited secret file yet app still uses A | App reads file at startup or mount missed update | Reload/recreate service and verify auth with B |
| Updated `.env` yet provider still accepts A | Changed only client copy, not revoked at authority | Revoke A at provider/DB, verify A is rejected |
| Server accepts B yet A still works | Overlap window still open or auth cache holds A | Check authority, cache/TTL, revocation time, and test A cleanly |
| After revoking A, nightly job fails with 401 | An old consumer never switched to B | Inventory/roll out all jobs; alert by credential ID |
| `docker compose restart` ran yet new config ignored | Restart keeps old container spec; file reads have own rules | Run `up -d` or recreate based on change and app |
| Changed `POSTGRES_PASSWORD` yet DB keeps old password | Volume data directory non-empty; init did not re-run | Change credential **in database** per DB workflow, migrate clients |
| Healthcheck healthy yet requests fail 401 | Readiness does not test active token | Run authenticated smoke test with B and confirm A rejected |
| Token leaked in CI logs during key rotation | Config/env dump, shell trace, or request headers logged | Stop leaking logs, revoke secret, scrub and fix pipeline |
| Deleting file A breaks container immediately | App not migrated to B yet or needs A to decrypt old data | Review use case; design overlap/data re-encryption before revoking |
| Permission error reading secret | Host file/mount target or container user lacks read access | Check minimal permissions, paths, and image support; never `chmod 777` blindly |
| New CI runner lacks secret | Secret existed only on dev host or wrong path/env var | Use per-environment secret store/provisioning; preflight without printing values |
| Re-issued same value A under a new filename | "Rotation" only renamed/re-referenced without changing credential | Issue a **genuinely new value** at authority, then revoke A |
| Image rollback breaks app auth | Old image expects revoked A | Use app/config compatible with B or issue C; never re-enable exposed A |
| Two projects unknowingly shared one secret file | Editing file breaks multiple consumers at once | Inventory owners, scopes, projects, and roll out by version |
| Deleted PostgreSQL volume to "reset secret" | Confused data persistence with credential state | Stop destructive actions; restore data if wiped and fix credential at authority |

## 13. Sample Rotation Runbook for Operations Teams

Use the following template as a pre-, during-, and post-change checklist. Never put **secret values** in the runbook; reference only IDs/versions and links to the secret manager or properly scoped change tickets.

### Before Change

- [ ] Confirm owner, authority, required permissions, TTL, and rotation reason.
- [ ] Inventory all services, replicas, jobs, CI pipelines, and environments using A.
- [ ] Determine whether concurrent dual credentials are supported.
- [ ] Record baseline: healthchecks, auth tests, error rates, DB/network state.
- [ ] Prepare pre-revocation rollback and post-revocation C-issuance fallback.
- [ ] Verify secret store permissions, host files, mount paths, and operator access.
- [ ] Set deadlines for overlap and A revocation.

### During Change

- [ ] Provision fresh B at the authority with minimal scope/TTL.
- [ ] Update secret distribution sources without printing values.
- [ ] Reload/recreate consumers following the chosen rollout strategy.
- [ ] Verify each consumer group succeeds using B.
- [ ] Confirm no valid consumer still uses A.
- [ ] Revoke A at the authority within the scheduled deadline.
- [ ] Verify requests using A are rejected while B continues succeeding.
- [ ] Monitor auth errors, queue backlogs, healthchecks, and scrubbed logs.

### After Change

- [ ] Clean up files, CI variables, artifacts, and reachable copies of A.
- [ ] Update documentation with **version/ID and status**, never value B.
- [ ] Verify the next rotation schedule and expiry alerts for B.
- [ ] Review audit logs, incidents, and any missed consumers.
- [ ] Confirm no unintended changes occurred to volumes or persistent data.

**For production environments:** add formal approval workflows, separation of duties, and appropriate HA strategies. Compose is a stack deployment/runtime tool, not a replacement for enterprise security and credential governance processes.

## 14. Self-Test Exercises

**Question 1.** You replace `./secrets/api_token.txt` from A to B and recreate the API. Can you say A has been revoked?

**Answer:** Not yet. You only replaced the copy read by the API/consumer. If the external auth system still accepts A, A is not revoked. You must revoke at the authority and verify A is rejected.

**Question 2.** In planned rotation, why allow both A and B to work during a short window when supported?

**Answer:** To give time for all consumers/replicas to migrate from A to B without interrupting service authentication. The overlap must have a deadline, monitoring, and end with revoking A.

**Question 3.** If A is suspected of public exposure, should you keep overlap open for a week so old jobs keep running?

**Answer:** No. Prioritize emergency revocation of A per incident response, provision a clean credential, and update consumers. Extending A's validity enlarges the risk window.

**Question 4.** `docker compose ps` reports API healthy after changing the secret file. Is that sufficient proof rotation succeeded?

**Answer:** No. You must verify authenticated requests succeed with B and fail with A; `healthy` only reflects the declared healthcheck command.

**Question 5.** Why might `docker compose restart api` be insufficient after changing a secret?

**Answer:** The container may need recreation to pick up fresh mounts/source files or Compose config updates; restart does not apply all container-model changes. Understand how the app reads secrets and use appropriate reload/recreation.

**Question 6.** Does changing `POSTGRES_PASSWORD` in Compose with a populated named DB volume update the database password?

**Answer:** No. Official PostgreSQL image initialization variables generally apply only when a cluster is created from an empty data directory. You must change credentials inside the database and update clients.

**Question 7.** After revoking A, is it safe to roll back to an old image that only reads A?

**Answer:** No. The old image will fail authentication; re-enabling A—especially if suspected of compromise—is wrong. Deploy an app/config compatible with B or issue a clean credential C when needed.

**Question 8.** The lab shows `legacy-check` receiving HTTP 401 while `client` receives HTTP 200. What does that prove?

**Answer:** Against the simulated authority, B is valid and A is rejected; that is **authentication-layer** proof, stronger than merely checking that the file changed.

**Question 9.** Why should you avoid `environment: API_TOKEN: ${API_TOKEN}` when file-based secret delivery is viable?

**Answer:** Values can appear in interpolated outputs, container config metadata, or debug logs. File-based secrets separate contents from environment variables, though file/host permissions and non-logging app behavior remain necessary.

**Question 10.** After revoking A at the provider, does deleting file A on one host complete cleanup?

**Answer:** Not necessarily. A may remain in CI variables, Git history, artifacts, logs, backups, images, terminal history, or other hosts. Inventory copies, revoke privileges, manage retention, and ensure no config automatically re-provisions A.

## 15. Summary

- **Rotation differs from revocation:** swapping a secret file and recreating a container does not invalidate the old value at the authentication source.
- **Manage three state layers:** authority, secret distribution source, and consumer processes. Rotation finishes only when all three align and are verified.
- **Prefer dual credentials for a short window** when A is uncompromised and the authority supports it: issue B → migrate consumers → verify B → revoke A → verify A is rejected.
- **Never prolong validity of suspected compromised credentials** for deployment convenience. Emergencies require containment, revocation, and incident coordination.
- **Compose secrets are a per-service file delivery mechanism**, not automatically a secret vault, an app reloader, or a provider credential revoker.
- **Healthchecks do not prove credential validity.** Verify both B succeeding and A failing at the authentication layer.
- **Never use `down -v` or delete DB data to rotate passwords.** Volumes, networks, images, and credentials have separate lifecycles.
- **Do not roll back to revoked A**; design software and processes around credential versions with a plan to issue fresh credentials when needed.
- **Secure the entire rotation process:** never print secrets in logs, CI artifacts, Dockerfiles, Compose configs, or Docker inspect output.

### Official References

- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Docs — Compose services: secrets](https://docs.docker.com/reference/compose-file/services/#secrets)
- [Docker Docs — Compose configs top-level element](https://docs.docker.com/reference/compose-file/configs/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Manage sensitive data with Docker Swarm](https://docs.docker.com/engine/swarm/secrets/)

A solid plan does not end at "the container sees the new token," but at the verified state where **the right services use the new credential, the old credential is no longer valid, persistent data remains intact, and no extra secret exposure paths were created during the change**.
