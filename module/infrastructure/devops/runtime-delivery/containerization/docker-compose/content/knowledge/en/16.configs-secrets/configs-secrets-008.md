# Determining Which Changes Require Container Recreation or Configuration Reloading

## 1. The Problem: After Editing a Config or Secret, Why Does the App Still Use the Old Value?

A Docker Compose stack with Nginx, an API, and PostgreSQL is running steadily. The operator updates the Nginx config, replaces the API token, or rotates the database password. The files on the development host have changed, yet the outcomes vary widely:

- Nginx **keeps serving responses from the old config** even though the new file already appears inside the container.
- The container **still sees the old config/secret file** due to mount behavior or how the editor replaced the file.
- The API **reads its secret once at startup**, so even after the file changes, process memory retains the earlier value.
- `docker compose restart` succeeds yet **newly declared environment variables, mount permissions, or secret paths in Compose do not take effect**.
- PostgreSQL reads `POSTGRES_PASSWORD_FILE` only when **initializing the data directory for the first time**, so editing the file and recreating the container **does not automatically change an existing account's password**.

These behaviors do not contradict each other. They happen across **three distinct update layers**: the data source outside the container, the Docker container configuration, and the state loaded by the **application process**.

In the **Configs and secrets** chapter of the **DEVOPS_DOCKER_COMPOSE** module, this lesson focuses on **determining which changes require an application reload, process restart, or container recreation**. The goal is to operate development or integration testing stacks with services, networks, volumes, environment variables, healthchecks, dependencies, and persistent data in a verifiable way without disruption or data loss.

> **Foundational rule:** **source file changed** does not mean **file seen by container changed**; **file in container changed** does not mean **application adopted the new value**; **restarting a container** does not mean **creating a new container with updated Compose configuration**.

## 2. Three State Layers to Distinguish

### 2.1. Layer 1 — Config/Secret Source

For example, files sitting next to `compose.yaml`:

```text
project/
├── compose.yaml
├── config/
│   └── nginx.conf
└── secrets/
    └── api_token.txt
```

`config/nginx.conf` and `secrets/api_token.txt` are the **sources** Compose uses to supply data to containers. Editing a file in the repo, a pipeline updating a file on the host, or a secret manager syncing contents all act at the source layer.

**Check:** has the source file actually changed on the **machine and path used by Compose and the Docker Engine**? With remote Docker contexts/builders, do not assume files on your laptop match files on the host running containers.

### 2.2. Layer 2 — Which Model Was Used to Create the Container?

Docker Compose reads:

- `services.<name>.configs` and top-level `configs`;
- `services.<name>.secrets` and top-level `secrets`;
- `environment`, `env_file`, `volumes`, `command`, `user`, `healthcheck`, `image`, and other fields.

Once a container is **created**, properties such as image, initial process environment, mount list, and Engine configuration do not change automatically just because `compose.yaml` was edited. Compose must **evaluate and recreate the container** when container creation specs change.

### 2.3. Layer 3 — Has the Application Process Read the New Value?

Even when `/etc/nginx/conf.d/default.conf` inside the container holds new contents, Nginx may continue operating with the configuration loaded into memory. Depending on the app, you need:

- **Reload**: tell the running process to re-read config without creating a new container; for example, Nginx supports reload via `nginx -s reload`.
- **Process/container restart**: exit and restart the program so it reads the file and runtime environment currently present.
- **Container recreation**: discard the old container, create a new one from the updated Compose model/image/mounts, and start the app.

Decision flow:

```mermaid
flowchart TD
    A["Config or secret source changed"]
    B{"Does container already see<br/>the new data?"}
    C["Inspect mount, source path,<br/>file write method, and Docker Engine"]
    D{"Did Compose model/image/<br/>mount/environment change?"}
    E["docker compose up -d<br/>or controlled --force-recreate"]
    F{"Does the app support<br/>safe reloading?"}
    G["Validate + reload application"]
    H["Restart process/container<br/>if reload is unsupported"]
    I["Verify effective version,<br/>healthcheck, logs, and rollback"]
    A --> B
    B -->|"Not yet or unclear"| C --> D
    B -->|"Already visible"| D
    D -->|"Yes / needs fresh mount"| E --> I
    D -->|"No"| F
    F -->|"Yes"| G --> I
    F -->|"No"| H --> I
```

**There is no single command that fits every application.** You must know whether the new data has reached the container and when the application reads that data.

## 3. What Are Configs and Secrets in Compose?

Both can deliver data **as files** inside containers, yet they serve different purposes.

| Property | `configs` | `secrets` |
|---|---|---|
| Purpose | **Non-sensitive** config: web configs, feature settings, templates | **Sensitive** data: passwords, tokens, certificate private keys |
| Top-level declaration | `configs:` | `secrets:` |
| Service grant | `services.<name>.configs` | `services.<name>.secrets` |
| Default Linux path | `/<config-name>` | `/run/secrets/<secret-name>` |
| Typical sources in Docker Compose | `file`; some versions support `environment`, `content` | `file` or `environment` |
| When app uses content | App-dependent: startup, reload, per request, etc. | App-dependent: startup, cached token expiry, reload signal, etc. |
| Auto-reloads app when file changes? | **Not by default** | **Not by default** |
| Replaces access governance? | No | No; still protect source files, Engine, logs, and in-container permissions |

Example web service granted a config and a secret:

```yaml
services:
  web:
    image: your-web-image:approved
    configs:
      - web_conf
    secrets:
      - api_key

configs:
  web_conf:
    file: ./config/web.conf

secrets:
  api_key:
    file: ./secrets/api_key.txt
```

In a Linux container, `web_conf` defaults to `/web_conf` and `api_key` to `/run/secrets/api_key`. The app can read them only if the files exist, the app user has read permissions, and the app is configured to read those paths.

This example is a **declaration pattern**, not a runnable app: `your-web-image:approved` must exist and contain a program reading both files.

### 3.1. Configs/Secrets Differ from `environment`

Variables in `environment` are passed as process environment values when the container is created; editing `.env` or `compose.yaml` does not update the environment of an already created container. Therefore, changing `environment.API_URL` requires **container recreation**, not just a restart.

File-based secrets/configs let the app open files on its own, yet nothing guarantees the app re-reads them automatically. **Mounted file updated** and **runtime re-read contents** are two independent events.

### 3.2. Local Compose Configs and Secrets Differ from Docker Swarm

In **standard Docker Compose** running on a Docker Engine, file-backed configs/secrets are commonly implemented via **file mounts / bind mounts**. Consequently, outcomes when updating sources can depend on paths, inodes, how editors write files, and Docker Desktop/Engine behavior.

In **Docker Swarm** with `docker stack deploy`, configs/secrets are objects managed differently and are **immutable** by principle; changing values typically requires creating an object with a **new version name** and updating the service to roll out.

**Do not blindly carry over** conclusions from Swarm to `docker compose up` or vice versa. The lab below uses **local Docker Compose V2 with Linux containers** and `file:` sources.

## 4. Which Changes Need Reload, Restart, or Recreate?

This table is the primary decision tool of the lesson. In practice, check both your Compose implementation and your app's config-reading logic.

| Change | Does Container Auto-Receive Change? | Action Usually Needed | Reason |
|---|---|---|---|
| Edit **contents** of mounted config file and container sees new content | **File may update; process not guaranteed** | Validate then **reload** if app supports it; else **restart** | Configs are usually loaded into app memory. |
| Edit config file via editor doing **replace/inode change**; container sees old file | **Not guaranteed** | Check mount and **recreate** if source needs reattaching | Single-file bind mount may still point to old inode. |
| Change `source` or `target` of `configs`/`secrets` | **No** | **Recreate** service | Changes the container's mount layout. |
| Add/remove `configs`/`secrets` grants on a service | **No** | **Recreate** service | Container must receive updated granted file set. |
| Change `environment` or `env_file` used at container creation | **No** | **Recreate** | Restart does not rebuild container env/specification. |
| Change image, `command`, `user`, bind mounts, or healthcheck | **No** | **Recreate** (and build/pull image if needed) | Part of container creation config. |
| Edit secret source file; container **sees new content**; app reads on every use | Possibly | **No restart needed** if app truly reads dynamically; verify | Re-reading the file fetches the new value. |
| Edit secret file; container sees new content; app **caches secret at startup** | File updated, app stale | Reload if safely supported; else **restart** | Process must re-load credentials. |
| Edit secret yet mounted file in container **does not show update** | No | **Recreate** to attach fresh source, then verify | Restart does not necessarily rebind a replaced file. |
| Change PostgreSQL **init** password in `POSTGRES_PASSWORD_FILE` when DB volume exists | Container sees new file, DB **does not auto-change** | **Run password-change command inside DB**, coordinate client updates | Init variables normally apply only on first cluster initialization. |
| Edit config that was **COPY'd into image** at build time | No | **Rebuild image + recreate** | No host mount exists to read from. |
| Edit only CI/test files not mounted or used by runtime | No | No runtime reload/recreate needed | Does not affect running services. |

**Separate "needs restart?" from "needs recreate?"** When the Compose model changes, even a successful restart keeps running the old container with old mounts and environment.

### Concise Rule of Thumb

- **Changed something in how the container is created?** → run `up` to recreate when config changed; consider `--force-recreate` if you need certainty.
- **Changed only file content, container already sees the new file, and app supports reload?** → validate + reload, no recreation needed.
- **Container does not see the new file, or app reads only at startup?** → fix file propagation, then restart/recreate as appropriate.
- **Changed a secret for a stateful service?** → update the credential in the **target system** too, not just the file.

## 5. Distinguishing Four Frequently Confused Operational Commands

### 5.1. `docker compose config --quiet`

```bash
docker compose config --quiet
```

Validates Compose model syntax and constraints; it **does not recreate containers** and **does not tell apps to reload**. It proves neither that mounted files show updated content nor that apps are using a new secret.

Never blindly print full `docker compose config` in environments with secrets; some config sources and interpolations can expose sensitive data in output or logs.

### 5.2. `docker compose restart SERVICE`

```bash
docker compose restart web
```

**Stops and starts the existing service container**; internal processes restart using the container spec already created. This can make an app re-read **currently mounted files** if the process reads files at startup.

However, per Docker documentation, **changes to `compose.yaml` are not applied merely by `restart`**. Editing `environment`, mount sources, users, or images and running restart **cannot be treated as deploying the new configuration**.

### 5.3. `docker compose up -d SERVICE`

```bash
docker compose up -d web
```

`up` compares configuration and images against the existing container. When config or image changed, Compose **stops and recreates** that service's container; named volumes are preserved under standard rules.

**Caution:** editing **only bytes inside a file-backed config/secret** may not make Compose detect a service model change. Therefore, **do not rely solely on plain `up -d`** to guarantee a container remounts after editing a source file.

### 5.4. `docker compose up -d --force-recreate --no-deps SERVICE`

```bash
docker compose up -d --force-recreate --no-deps web
```

- `--force-recreate`: forces container recreation even if Compose detects no config/image diff.
- `--no-deps`: avoids starting or touching dependent services just to deploy `web`.
- This is the right option when you want to guarantee a fresh container picks up mounts or specs from the current Compose model.

**Do not reach for `--force-recreate` reflexively regardless of disruption.** Recreating containers drops connections, discards writable-layer state, and restarts apps. For databases, verify backups, coordination, healthchecks, and data first.

### Direct Comparison

| Command | Will File in Container Change? | Will Process Re-read? | Applies Updated Compose Model? |
|---|---|---|---|
| `docker compose config --quiet` | **No effect** | No | Validation only. |
| `docker compose exec web nginx -s reload` | Mount unchanged | **Yes**, if reload succeeds and app supports it | No. |
| `docker compose restart web` | Does not remount per new model; mounted file may already reflect edits | **Yes**, since process restarts | **No**. |
| `docker compose up -d web` | Depends on whether Compose recreates | Yes if container is recreated | **Yes when Compose detects config/image change**. |
| `docker compose up -d --force-recreate --no-deps web` | Fresh container gets mounts per current model | Yes, app starts fresh | **Yes**, explicit recreate. |

## 6. Why Can Editing a Host File Fail to Update the Mount?

In local Docker Compose, file-backed configs/secrets may be attached to containers via **single-file bind mounts**. Two ways of editing files produce different outcomes.

### 6.1. Overwriting Content In Place (In-Place Write)

A program opens **the same file inode**, writes new bytes, and closes it. With a file bind mount, the container **can** read the updated content through the mount without recreation.

Yet this **does not auto-reload the application**. If Nginx loaded the file at startup, you must still validate and issue a reload or restart.

### 6.2. Replacing with a New File (Atomic Replace/Rename)

Many editors, pipelines, and secret tools do not overwrite the old inode directly: they write a temporary file and **rename** it over the source path. The host path looks unchanged, yet the file now has a new inode. An active single-file bind mount **may keep pointing to the old inode**.

Result:

```text
Host:      ./config/nginx.conf  → VERSION_2
Container: /etc/nginx/conf.d/default.conf → VERSION_1
```

In this situation, running `nginx -s reload` cannot make Nginx read VERSION_2 if the container only sees VERSION_1. **Fix the mount first**, usually by recreating the service, then verify the application.

**There is no universal guarantee** that every Docker Desktop, Linux Engine, filesystem, and Compose version reacts identically to a given file edit. **Observe inside the container** to decide.

### 6.3. How to Detect Changes Without Printing Secrets

For **non-sensitive** configs, compare a marker or file version:

```bash
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
```

For real secrets, **never print secret contents to terminals or logs**. You can check:

```bash
docker compose exec reader sh -c 'test -r /run/secrets/demo_token && echo secret_file_readable'
```

In real systems, to confirm a secret rotated properly, rely on a **non-sensitive version ID**, status from the secret manager, or a controlled authentication check. Hashing low-entropy secrets can enable guessing attacks; do not output hashes or lengths of real secrets casually.

## 7. Hands-On Lab: Nginx Config and a Secret File

This lab has **no Dockerfile**. It uses Nginx to clearly observe three states:

1. Config file contents on the host.
2. Config file contents mounted inside the container.
3. HTTP behavior of the Nginx process after loading configuration.

A second Alpine service verifies that the secret is granted only to the right service. The lab uses dummy data only, **never real credentials**.

### 7.1. Directory Structure

Create a dedicated lab directory:

```text
compose-config-refresh-lab/
├── compose.yaml
├── config/
│   └── nginx.conf
└── secrets/
    └── demo_token.txt
```

To run the lab, you need Docker Engine supporting Linux containers, Docker Compose V2, ability to pull Nginx/Alpine images, and host port `18080` free. Keep demo secret files out of Git or set `.gitignore` accordingly; the lab does not create sensitive files on other machines.

### 7.2. Create Nginx Config V1

Contents of `config/nginx.conf`:

```nginx
server {
    listen 80;

    location / {
        default_type text/plain;
        return 200 "CONFIG_VERSION=V1\n";
    }
}
```

`secrets/demo_token.txt` contains a single **dummy** line:

```text
lab-token-one
```

If an editor adds a trailing newline, that becomes a byte of the secret too; with real credentials, verify the exact input format your app expects.

### 7.3. Create `compose.yaml`

```yaml
name: config-refresh-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    configs:
      - source: web_conf
        target: /etc/nginx/conf.d/default.conf

  reader:
    image: alpine:3.21
    command: ["sleep", "3600"]
    secrets:
      - demo_token

configs:
  web_conf:
    file: ./config/nginx.conf

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Explanation:

- `web_conf` is declared at the top level and **granted solely to `web`**. We set target `/etc/nginx/conf.d/default.conf` so Nginx loads it per the image's configuration.
- `demo_token` is **granted only to `reader`**, defaulting to `/run/secrets/demo_token`. Service `web` is not granted this secret.
- `reader` stays alive so you can inspect mounts with `docker compose exec`. It publishes no ports.
- No custom network is needed: Compose creates the project's default network if required. This exercise requires no traffic between the two services.
- The lab uses no named volumes since the goal is config reload/recreate. In real stacks, databases/uploads require dedicated data persistence policies.

### 7.4. Verify Engine and Start Up

Inside `compose-config-refresh-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps
```

The first commands show which **Docker context/Engine** receives requests. With a remote Engine, `127.0.0.1:18080` in the port mapping binds to the **Engine host's** loopback, not necessarily your laptop's loopback.

From the host running the local Engine:

```bash
curl http://127.0.0.1:18080/
```

Expected HTTP output:

```text
CONFIG_VERSION=V1
```

On Windows PowerShell you can run:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/').Content
```

Check the config Nginx sees inside the container:

```bash
docker compose exec web nginx -t
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
```

Since this is a non-sensitive demo config, printing the `CONFIG_VERSION` marker is safe. Do not do this with real secrets.

### 7.5. Observe the Secret Granted to the Right Service

Check the file granted to `reader`:

```bash
docker compose exec reader sh -c 'test -r /run/secrets/demo_token && echo secret_file_readable'
```

Expected result:

```text
secret_file_readable
```

Do not print secret contents. A service not listed under `services.<name>.secrets` **does not automatically receive** a secret just because it was declared at the top level. To verify absence in the lab, run:

```bash
docker compose exec web sh -c 'if test -e /run/secrets/demo_token; then echo unexpectedly_present; else echo not_granted; fi'
```

Expected result: `not_granted`. This verifies per-service grants within the lab config, **not full host-level security guarantees**.

### 7.6. Edit Config to V2 Without Reloading Yet

In `config/nginx.conf` on your lab machine, **change only**:

```nginx
return 200 "CONFIG_VERSION=V1\n";
```

to:

```nginx
return 200 "CONFIG_VERSION=V2\n";
```

Do not edit `compose.yaml`. Before touching the runtime, observe **two separate things**.

**A — Does the container see V2 yet?**

```bash
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
```

The result may be `CONFIG_VERSION=V2` **or** still `V1`, depending on whether the file was updated in place or replaced, mount behavior, and Engine/Compose versions.

**B — Has the HTTP application changed behavior yet?**

```bash
curl http://127.0.0.1:18080/
```

If the container sees V2 yet Nginx has not reloaded, HTTP can still return V1 because the process uses the configuration loaded into memory at startup.

### 7.7. Branch 1: File in Container Is Already V2 → Validate and Reload

If `grep` shows **V2**, validate Nginx syntax first:

```bash
docker compose exec web nginx -t
```

Only after validation succeeds, tell the process to reload:

```bash
docker compose exec web nginx -s reload
```

Verify:

```bash
curl http://127.0.0.1:18080/
docker compose logs --tail=50 web
```

Expected HTTP output is `CONFIG_VERSION=V2`. The service container **did not need to be recreated**; Nginx supports reloading via its own mechanism. If reload fails, inspect Nginx errors and keep a valid config ready to roll back.

**Do not reuse Nginx's reload command for other apps.** PostgreSQL, API frameworks, reverse proxies, and Java servers all have different reload interfaces and scopes. Read each application's documentation to see what actually reloads.

### 7.8. Branch 2: Container Still Sees V1 → Recreate to Reattach Source

If the host file is V2 yet the file inside the container remains V1, `nginx -s reload` **cannot make the app read a V2 file that is not present yet**.

Run in a controlled manner:

```bash
docker compose up -d --force-recreate --no-deps web
```

Then verify:

```bash
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
docker compose exec web nginx -t
curl http://127.0.0.1:18080/
```

A fresh container is created from the current model and reattaches the config source. Provided the source is right and valid, the expected output is V2.

**Why not just `restart`?** Restart re-runs the same container without recreating mounts from the Compose file and cannot reliably rebind a file with a new inode.

**Why not just `up -d web`?** When only host file contents changed, Compose is not guaranteed to detect that as a container-spec diff. `--force-recreate` explicitly forces recreation when a remount is needed.

### 7.9. Inspect Mounts Metadata When Needed

While `web` is running, on Bash/Zsh:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{range .Mounts}}{{println .Type .Source .Destination}}{{end}}'
```

Output varies by Engine; for file-backed configs in local Compose you may see a `bind` mount pointing to the config source and Nginx target. Look at **mount type, source path, and destination**.

On PowerShell, fetch the container ID with:

```powershell
$id = docker compose ps -q web
docker inspect $id --format '{{json .Mounts}}'
```

**Do not share full metadata/host paths** if a real environment includes internal info or secret sources.

### 7.10. Try Rotating the Demo Secret and Choosing the Update Method

Replace `secrets/demo_token.txt` with a **different dummy string**, never a production token. Then:

1. Confirm the host source file changed **without displaying the value if it were a real secret**.
2. Confirm `reader` can still read the file via `test -r`. In a lab, you could observe a **non-sensitive** version/marker you defined for testing instead of printing the token.
3. If `reader` or a real app **re-reads the new file**, no recreation may be needed; if the app caches tokens at startup, reload/restart per app documentation.
4. If mount propagation is uncertain or atomic replace was used, recreate `reader`:

```bash
docker compose up -d --force-recreate --no-deps reader
```

5. Re-verify mount/readability and **test real business authentication** if it were a real token, following non-disclosing procedures.

In the lab, `reader` only runs `sleep` and does not consume the token in application code. Thus this lab illustrates **file delivery**, not confirming whether a real app accepts a rotated token.

### 7.11. Clean Up the Lab Safely

```bash
docker compose down
```

This lab creates no named volumes. In systems with PostgreSQL or data volumes, regular `down` preserves named volumes; `down -v` can wipe data. **Never use `down -v` to fix configs or secrets that failed to reload.**

## 8. Rollout Decisions When Changing Multi-Service Configurations

A single change can affect multiple services, yet not every service needs recreation.

### 8.1. Non-Sensitive Nginx Configuration

Suppose multiple reverse proxies share a config:

- If the new file **already appears** in each container and Nginx supports reload: validate and reload each instance in a controlled sequence.
- If the file is absent, mount paths changed, or the image needs updating: recreate each instance.
- Check connections/healthchecks after each step; avoid reloading all instances before verifying configuration.
- With configs deployed as immutable objects (such as Swarm), publish a new config version and update the service instead of editing the old object.

### 8.2. APIs Using Tokens or Certificates

Applications generally fall into three patterns:

1. **Read secret on every request**: if the file updates cleanly and the app reopens it, subsequent requests can use the new secret. End-to-end testing is still required.
2. **Hold token in memory**: reload the app's auth/certificate loader if supported; otherwise restart the process.
3. **Read secret from environment at container creation**: updating a secret file **does not change environment**; update env via Compose and recreate.

For TLS certificates, many reverse proxies support reloading certificates without stopping the container; others require restarts. Never assume that merely putting a certificate in a file switches existing open TLS sessions automatically.

### 8.3. Databases Using Initialization Passwords

A PostgreSQL image might use:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data: {}
```

Once `db_data` holds an initialized PostgreSQL cluster, editing `secrets/db_password.txt` and recreating the container **does not re-run initial password setup**. If clients use the new password while the DB still holds the old password, connections will fail.

Password rotation needs its own plan:

1. Confirm backups/recovery capability and database admin privileges.
2. Change the role's password inside PostgreSQL via the **official DB mechanism** and proper privileges.
3. Update secrets on **client/consumer services**; choose reload, restart, or recreate depending on how each client reads secrets.
4. Test new authentication, remove old credentials per policy, and monitor logs and healthchecks.
5. Never delete `db_data` or run `down -v` just to "re-initialize the password."

**Healthcheck `pg_isready` measures basic connection readiness**, not whether application tokens or passwords rotated properly.

## 9. When Should Configs/Secrets Be Versioned?

For systems needing auditable rollouts or backends providing immutable configs/secrets, use **version identifiers**.

Conceptual model example:

```yaml
services:
  gateway:
    image: your-gateway-image:approved
    configs:
      - source: gateway_conf_v2
        target: /etc/gateway/config.yaml

configs:
  gateway_conf_v2:
    file: ./config/gateway-v2.yaml
```

Changing which config key is granted to a service or changing `source`/`target` in the model is a **container configuration change**, requiring a fresh container deployment. In local Docker Compose, this clarifies sources and rollbacks; in Swarm, versioning is also the standard way to swap immutable objects.

Advantages:

- You know which config version a container runs.
- You can retain old versions for controlled rollback.
- Avoids gambling on editor overwrite behavior and bind-mount quirks.
- Clarifies rollout plans per service or service group.

Trade-offs: you must manage lifecycles of old files/objects, permissions, app versions, and cleanup. **Never embed secret contents in version names** or logs; naming something `secret_v2` does not mean the underlying value is safe.

### A "Zero-Guesswork Deployment" Pattern

```text
Prepare new file/config and backups
      ↓
Validate syntax + access permissions
      ↓
Reload if app supports it AND container sees new file
      ↓
If mount/model source changed: controlled container recreation
      ↓
Verify healthy service and real business behavior
      ↓
Monitor, roll back if needed
```

## 10. Limits of `uid`, `gid`, `mode`, and Secret Security

### 10.1. File Permission Grant Syntax

Compose offers long syntax, for example:

```yaml
services:
  app:
    image: your-app-image:approved
    secrets:
      - source: api_token
        target: service_token
        uid: "10001"
        gid: "10001"
        mode: 0400

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

In the model, `uid`, `gid`, and `mode` describe the secret file's owner and permissions. Yet in local Docker Compose, **file-backed secrets are typically bind mounts**; Docker documentation notes that `uid`, `gid`, and `mode` **are not applied** to `file:` sources the way users might expect. This matters especially when an app runs `user: "10001:10001"`.

Therefore:

- Never treat `mode: 0400` as sufficient proof that the actual file has those permissions.
- Check **runtime user and actual read permissions inside the container**.
- Check owner/mode/ACLs of the host source file or secret provisioning process.
- For `secrets.environment`, permission-setting behavior differs from file-backed secrets; verify against your Compose/Engine version.
- Never relax file permissions to `0777` or run as root unconditionally just to fix token read errors.

### 10.2. Do Not Treat Secrets as "Hidden Environment Variables"

`secrets` restricts which services receive a file, yet does not turn source files into a complete encryption/rotation/auditing system. Plaintext files on the host still need file permission policies, backups, access controls, and an appropriate secret manager.

Avoid:

- Putting real passwords in `Dockerfile ARG/ENV` or committing `secrets/*.txt` to Git.
- Exposing passwords via `echo`, `docker compose config` output, or debug logs.
- Running `cat /run/secrets/...` in production to "check."
- Assuming `docker compose restart` alters file permissions, mount targets, or rotates credentials.
- Assuming `external: true` creates a secret automatically; know which backend and owner manages the external object.

### 10.3. Triage Sequence When a Secret Cannot Be Read

| Symptom | Hypothesis | Verification Step |
|---|---|---|
| `/run/secrets/api_token` does not exist | Service not granted secret; wrong target; container not recreated | Check `services.app.secrets`, current model, and container mounts. |
| File exists yet `Permission denied` | Runtime user lacks access; file-backed bind mount keeps source ownership/mode | Check `id`, file permissions, and secret provisioning policy without printing contents. |
| Mount still has old version | Source changed inode; container still mounts old file | Recreate and verify source/target. |
| File is new yet auth still fails | App caches token; server does not accept new credential yet | Reload/restart app, check server-side rotation workflow. |
| Container recreated yet old DB password still applies | Init password is not overwritten by new file | Change credential officially inside DB; update clients. |
| Logs contain secret | App or debug tool printed contents | Stop sharing, respond to leak, and rotate per security workflow. |

## 11. Verifying Effective Versions After Changes

**A check saying only "container is running" is not enough.** After reload or recreation, verify from bottom to top:

### 11.1. Container/Mount Layer

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 web
```

Confirm the right Docker Engine/context and project; when recreating containers, container IDs change while named volumes holding persistent data stay intact.

### 11.2. Application Layer

With the Nginx lab:

```bash
docker compose exec web nginx -t
curl http://127.0.0.1:18080/
```

HTTP output showing `CONFIG_VERSION=V2` demonstrates **the application has applied** the example version. Seeing V2 inside the container while HTTP still serves V1 indicates a reload is needed.

### 11.3. Dependency/Healthcheck Layer

With API and database:

- Check `healthcheck` is healthy without equating healthy with having loaded the new secret.
- Run a business request or test connection **using the new credential through a safe channel**.
- Monitor authentication errors between services on the Compose network.
- If an app runs multiple replicas, ensure **every replica** received the right version.
- Have a rollback plan with the previous file/config version, without blindly rolling back a password change already applied server-side.

### 11.4. Do Not Delete Volumes to Deploy Configs

`docker compose down -v` can delete PostgreSQL/cache named volumes. Changing configs/secrets **does not require deleting databases**. When containers are recreated, named volumes remain attached to the project. Delete volumes only when data owners deliberately confirm and valid backups exist.

## 12. Quick Diagnostic Table

| Symptom | Possible Cause | Action |
|---|---|---|
| Host file V2, container file V1 | Single-file mount holding old file after atomic replace, or wrong source/context | Check mount; explicitly recreate service. |
| Container file V2, Nginx still V1 | Process has not reloaded | `nginx -t` then `nginx -s reload`; check HTTP/logs. |
| Changed `configs.target` yet restart has no effect | Restart does not update container spec | `docker compose up -d --force-recreate --no-deps SERVICE`. |
| Changed `environment` in Compose, container holds old value | Container not recreated | `docker compose up -d SERVICE`; force recreate if needed. |
| `docker compose up -d` reports no container change after editing file bytes | File content edits do not necessarily alter Compose model | Check file/mount, then pick reload or force recreate. |
| App loads new config yet throws syntax error | Invalid config or business parse error | Validate, roll back valid file, reload/recreate per workflow. |
| Secret file readable yet app authenticates with old token | App caches token or backend not updated | Verify app and server-side rotation; reload/restart at right time. |
| Secret absent in service | Missing `services.<name>.secrets` or wrong target | Grant in model, recreate service. |
| Secret mode/uid differs from YAML expectation | Local file-backed Compose does not remap like other backends | Verify actual permissions/ownership. |
| PostgreSQL keeps old password after recreation | DB already initialized from named volume | Change password in DB, update clients. |
| API image changed yet runs old code | Image not rebuilt/pulled or container not recreated | Build/pull then `up -d` to apply. |
| Reload succeeded yet healthcheck fails | Wrong runtime config/port/network/backend | Inspect logs, endpoints, config validation, and roll back. |

## 13. Pre-Change Decision Checklist for Config/Secret Updates

1. **What changed?** Bytes in a file, source name, target, service grants, image, environment, or actual DB credentials?
2. **Has the new source reached the target Docker Engine?** Check context/host and source file.
3. **Does the container see the new file?** For public configs use markers/versions; for secrets run safe non-disclosing checks only.
4. **How does the app use the file?** Read per request, cache at startup, or reload via API/signal?
5. **Did the Compose model change?** If yes, choose **recreate** over restart.
6. **Is there a safe validate/reload command?** E.g., `nginx -t` and `nginx -s reload`.
7. **If recreation is required, what downtime and data are affected?** Check replicas, connection draining, backups, and named volumes.
8. **Have server-side secrets been rotated?** For DBs, API keys, and certificates, plan the credential rotation order and any transition window.
9. **Verify via business behavior** rather than just checking file presence or `ps`.
10. **Preserve rollback and protect secrets**; never run `down -v` or print tokens to debug.

## 14. Self-Test Exercises

### Question 1 — Container File Updated Yet HTTP Unchanged

An Nginx `default.conf` already shows the V2 marker when read inside the container, yet HTTP still returns V1. The Compose model did not change. What is the first action?

**Answer:** Run `nginx -t` to validate the configuration, then `nginx -s reload` if supported, and inspect HTTP responses and logs. No need to delete volumes or recreate if reload succeeds without other issues.

### Question 2 — Why Doesn't Reload Work?

You updated the host file to V2, yet `docker compose exec web grep ...` still sees V1. Will running `nginx -s reload` make it read V2?

**Answer:** No, because Nginx reads only the file **visible inside the container**. Check mount source/target, atomic replacement, and Engine/context; when appropriate, run `docker compose up -d --force-recreate --no-deps web` to reattach the source file.

### Question 3 — Does Restart Apply New YAML Configuration?

You change `services.api.environment.API_MODE` in `compose.yaml` from `development` to `production` and run `docker compose restart api`. Can you conclude the app receives the new value?

**Answer:** No. `restart` does not recreate the container with the updated environment. Run `docker compose up -d api` so Compose evaluates the change and recreates, or force recreate to be certain.

### Question 4 — Updating Secret Grants

Initially the `worker` service has no `secrets`. You add `secrets: [api_token]` to the service and only run `docker compose exec worker ...`. Why might the file still not exist?

**Answer:** Secret files are mounted when **the container is created** from the model. The existing container lacks that mount. Recreate the service, then check file presence and readability.

### Question 5 — Changing PostgreSQL Password

`POSTGRES_PASSWORD_FILE` points to a new file and the database container was recreated, yet user `app` still has the old password inside the DB. What step is missing?

**Answer:** Change the credential **inside PostgreSQL** per DB administration procedures. With an already initialized data volume, password initialization variables do not overwrite existing passwords. Then coordinate client updates and test authentication.

### Question 6 — How Does Nginx Reload Differ from Recreate?

Give one case for using reload and one case for recreating.

**Answer:** When the updated config file is already visible inside the container and Nginx supports reload, validate + reload is enough. When changing config source/target in Compose or when the mount still points to stale content, recreate so the container gets a fresh mount.

### Question 7 — Why Is `up -d` Not Enough Guarantee?

You edited only the **contents** of a config file declared via `file:`, without editing YAML. Why doesn't `docker compose up -d` guarantee the file was remounted?

**Answer:** Editing source file contents does not necessarily register as a container specification change in Compose; without recreation, single-file bind mounts may keep pointing to the old file. Check the file inside the container and then choose reload or recreate; use `--force-recreate` when you must guarantee a fresh mount.

### Question 8 — Secret File Permissions

A service runs as UID 10001 and YAML specifies `mode: 0400` for a file-backed secret, yet the process reports permission denied. Should you assume Compose definitely applied the requested permissions?

**Answer:** No. With `file:` sources, local Compose may use bind mounts and not enforce `uid/gid/mode` as expected. Inspect runtime user, source permissions, mount method, and version documentation; never open permissions broadly without controls.

---

## References

- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/)
- [Docker Docs — Compose secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Docs — Secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose service configs, secrets, and uid/gid/mode](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — docker compose up and --force-recreate](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose restart and configuration limits](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Docs — Compose Watch with sync+restart](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Docs — Swarm configs and versioning](https://docs.docker.com/engine/swarm/configs/)
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)

**Key takeaway:** To know whether a config/secret change requires **reload, restart, or recreate**, answer three questions in exact order: **has the updated source file reached the deployment host; does the container see the new content; and has the application re-loaded that value?** Content-only edits on reload-capable apps may need only validate + reload; mount/environment/image changes need recreation; secret rotation may also require server-side credential updates. Always verify effective behavior and keep named volumes safe—never run `down -v` to fix configuration reload issues.
