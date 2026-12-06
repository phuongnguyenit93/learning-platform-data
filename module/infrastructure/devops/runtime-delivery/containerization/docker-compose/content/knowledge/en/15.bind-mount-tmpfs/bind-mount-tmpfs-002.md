# Mounting Source Code or Configuration Files from Host to Container

In the **Bind mounts and tmpfs** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a common need is editing source code or configuration files on a development machine and having the container immediately use the updated content, rather than rebuilding the image after every change. A **bind mount** allows Docker to attach a file or directory path from the **host** to a path inside the container's filesystem.

Bind mounts are especially useful for development stacks and integration testing involving multiple services, networks, environment variables, and healthchecks. However, because the container directly accesses part of the host filesystem, operators must understand **source, target, write permissions, path resolution, and how mounts can obscure files already inside the image**. This lesson focuses on mounting **source code or configuration files**, while distinguishing when to use **named volumes, tmpfs, configs, and secrets**.

## 1. Two ends of a bind mount: source on the host, target in the container

Short example:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

Docker attaches the host directory `./site` to `/usr/share/nginx/html` inside the Nginx container. The `:ro` flag indicates the container can only **read** that path through the mount; host users can still edit the contents of `./site`.

```mermaid
flowchart LR
    subgraph H["Docker host / project directory"]
        S["./site/"]
        C["./nginx/default.conf"]
    end
    subgraph D["web container: Nginx"]
        T["/usr/share/nginx/html/"]
        U["/etc/nginx/conf.d/default.conf"]
        N["Nginx"]
    end
    S -->|"bind / read-only"| T
    C -->|"bind / read-only"| U
    T --> N
    U --> N
    V[("Docker named volume cache_data")] --> R["Redis container: /data"]
```

Do not confuse a **bind mount** with **COPY in a Dockerfile**:

| Approach | Mechanism | When is it appropriate? |
|---|---|---|
| `COPY ./src /app` | Bakes content into the **image at build time**. | Release images and versioned, packaged artifacts. |
| Bind `./src:/app` | Container sees files from the host path. | Development, fast source editing/inspection, swapping config files in labs. |
| Named volume `db_data:/var/lib/postgresql/data` | Docker manages data in a separate volume. | Databases, caches, or data that must persist across recreates. |
| tmpfs `/run/work` | Temporary in-memory storage as supported by platform. | Working data that does not need persistence. |

A bind mount **does not create an independent copy** inside the container. Edits made outside can be reflected at the target; conversely, if the mount is writable, processes inside the container can modify files on the host. Running `docker compose down` removes containers/networks **without deleting the bind-mounted source directory** on the host.

## 2. Short syntax and long syntax in Compose

### 2.1. Short syntax

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - "./site:/usr/share/nginx/html:ro"
      - "./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro"
```

This form follows the common structure:

```text
HOST_PATH:CONTAINER_PATH[:OPTIONS]
```

In the example:

- `./site` is the **source directory** on the host.
- `./nginx/default.conf` is the **source file** on the host.
- Both paths begin with `./` so Compose recognizes them as relative host paths rather than named volume names.
- `:ro` requests a read-only mount. Without it, a bind mount is normally writable subject to host/container filesystem permissions.

**Short syntax pitfall:** for backward compatibility, Compose may **create a missing source directory** on the host. If you mistype a configuration filename, a directory with that name may be created, causing mounting onto a file target to fail with `not a directory` or preventing the application from finding the needed file.

### 2.2. Long syntax helps detect missing sources

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

| Field | Meaning |
|---|---|
| `type: bind` | Source is a host path, not a named volume. |
| `source` | File/directory on the host that must be found at the exact path. |
| `target` | Absolute path inside the container used by the process. |
| `read_only: true` | Restricts writing through the mount from the container; does not prevent host users from editing the file. |
| `bind.create_host_path: false` | Do not auto-create the source directory if the path does not yet exist. |

For **a configuration file**, long syntax with `create_host_path: false` is very helpful: a missing-file error is reported rather than silently generating a wrong directory. Prepare the proper **file** or **directory** type in advance, because mounting a directory onto a file target typically causes an error.

## 3. Complete lab: Nginx reading HTML and config from the host

We will bring up two services:

- `web`: Nginx using two read-only bind mounts — an HTML directory and a configuration file.
- `cache`: Redis using a persistent **named volume** so you can contrast it with bind mounts.
- Both sit on the `app_net` network created by Compose. Nginx in this lab does not call Redis directly; these are two services illustrating two independent storage types.

### 3.1. Prepare the host files

Create the structure:

```text
bind-lab/
├── compose.yaml
├── site/
│   └── index.html
└── nginx/
    └── default.conf
```

Contents of `site/index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Bind mount lab</title>
  </head>
  <body>
    <h1>HTML page served from the host site directory</h1>
    <p>Edit this line, then reload the page to observe.</p>
  </body>
</html>
```

Contents of `nginx/default.conf`:

```nginx
server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }

    location = /health {
        default_type text/plain;
        return 200 "ok\n";
    }
}
```

The Nginx variable `$uri` **inside the bind-mounted file** is not an expression interpolated by Compose in YAML. Therefore, keep `$uri` verbatim; do not write `$$uri` in this file. Compose only interpolates **configuration values it reads**, not the contents of files bind-mounted into the container.

### 3.2. Write compose.yaml

```yaml
name: bind-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8095}:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

volumes:
  cache_data:

networks:
  app_net:
```

How to read this configuration:

1. `name: bind-lab` identifies the project, helping distinguish stack resources.
2. `web` has **two bind mounts**; `./site` and `./nginx/default.conf` must exist beforehand because `create_host_path: false` is set.
3. `read_only: true` is appropriate when the web server only needs to read HTML and config without modifying host files.
4. `127.0.0.1:8095:80` by default exposes Nginx on **port 8095 on the Docker host**, while the container port remains 80. `WEB_PORT` is a Compose-interpolated variable.
5. `cache_data:/data` is a **named volume**, not a `./cache_data` host directory; Redis writes its AOF here.
6. `app_net` is the service network. Bind mounts and networks solve **two different concerns**: file data and network connectivity.
7. The `web` healthcheck makes an HTTP request **inside the container** on port 80, not host port 8095; the Redis healthcheck runs `redis-cli PING`.

### 3.3. Start up and verify mounted files

From inside the `bind-lab` directory:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps --all
```

If `./nginx/default.conf` or `./site` is missing, Docker may refuse to create the container due to `create_host_path: false`. Do not change targets by guessing; create the **exact source file/directory** on the host.

From the Docker host:

```bash
curl -i http://127.0.0.1:8095/
curl -i http://127.0.0.1:8095/health
```

You will see the HTML from `site/index.html` and `HTTP 200` on `/health` when Nginx is running normally. If host port 8095 is occupied, pick another `WEB_PORT` value and run `docker compose up -d` to apply the new port mapping.

From inside the container:

```bash
docker compose exec web ls -l /usr/share/nginx/html
docker compose exec web cat /usr/share/nginx/html/index.html
docker compose exec web cat /etc/nginx/conf.d/default.conf
docker compose exec web nginx -t
```

`nginx -t` validates Nginx configuration syntax. `cat` shows **what the container actually reads**, which is very helpful when you suspect a wrong path is mounted.

### 3.4. Edit HTML without rebuilding the image

Open `site/index.html` on the host and change its heading to:

```html
<h1>Page edited directly on the host!</h1>
```

Reload `http://127.0.0.1:8095/`. Nginx usually reads HTML from the bind mount on new requests, so you see the change **without `docker compose build`** or recreating the container.

If the output has not changed, check browser cache, the file you edited, and what Nginx sees:

```bash
docker compose exec web cat /usr/share/nginx/html/index.html
```

**Attention:** an application may load source/config into memory once, so not every edit takes effect automatically. Updating a file via a mount is one thing; whether the application process **reloads the file** is another.

### 3.5. Edit Nginx config and reload in a controlled way

Change the response of the `/health` endpoint in `nginx/default.conf` on the host, for instance changing `ok` to `ready`, while keeping the configuration valid. Next:

```bash
docker compose exec web nginx -t
docker compose exec web nginx -s reload
curl -i http://127.0.0.1:8095/health
```

**Mounting does not automatically send a reload signal.** You must validate syntax and then instruct Nginx to reload its configuration. In production applications, changes require a controlled validation and rollout process.

Some editors write a new file and **atomically rename it over the old file**. With a **single-file bind mount**, the mount may keep referencing the old file object; in that case changes appear not to show up inside the container. If you hit this, check the contents with `cat` inside the container, consider mounting a suitable configuration directory, or recreate the container. Do not assume every editor/OS handles file replacement identically.

### 3.6. Redis demonstrates persistent data separate from bind mounts

Write and read a key:

```bash
docker compose exec cache redis-cli SET lesson:mount retained
docker compose exec cache redis-cli GET lesson:mount
```

Tear down and bring the stack back up:

```bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:mount
```

Because `cache` uses AOF stored in the `cache_data` named volume, the key usually persists after a normal stop/down. The `./site` directory and `./nginx/default.conf` file also remain on the host — yet **these are two different storage mechanisms**.

**Do not add `--volumes` to `docker compose down` if you want to keep Redis data.** Deleting named volumes is unnecessary for refreshing source code or reloading configuration files.

## 4. Bind-mounting source code for development: Node.js example

For source code undergoing continuous edits, bind mounts often drastically reduce how often you must rebuild images. The following example is **independent from the Nginx stack** in section 3: create a separate project directory rather than merging two `compose.yaml` files into one folder.

Create the structure:

```text
node-source-lab/
├── compose.yaml
└── app/
    ├── server.js
    └── message.txt
```

`app/server.js` uses built-in Node.js modules, requiring no external packages:

```javascript
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");

const port = Number(process.env.PORT || 3000);

http.createServer((request, response) => {
  const message = fs.readFileSync(path.join(__dirname, "message.txt"), "utf8");
  response.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
  response.end(message);
}).listen(port, "0.0.0.0", () => {
  console.log("Node app listening on " + port);
});
```

`app/message.txt`:

```text
Hello from source code on the host.
```

`compose.yaml`:

```yaml
name: node-source-lab

services:
  app:
    image: node:22-alpine
    working_dir: /workspace
    command: ["node", "--watch", "server.js"]
    environment:
      NODE_ENV: development
      PORT: "3000"
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8096:3000"
```

From inside `node-source-lab`:

```bash
docker compose config --quiet
docker compose up -d
docker compose logs --tail=30 app
curl http://127.0.0.1:8096/
```

Edit `app/message.txt` on the host and request the URL again. Because the Node code reads the file on **every request**, the new content appears even without restarting the server. When editing `app/server.js`, Node's `--watch` flag can restart the process upon detecting code changes.

In some Docker Desktop environments, shared filesystems or editors writing files in special ways may prevent the watcher from receiving expected events. In that case, check logs and the file-watching mechanism or adjust dev settings; do not conclude the bind mount is broken just because hot reload did not trigger.

**Why does the app listen on `0.0.0.0` inside the container?** With a standard bridge network, a listener bound only to `127.0.0.1` **inside the container** is not reachable for Docker port publishing forwarding connections from the host. At the same time, you still publish only to `127.0.0.1:8096` **on the host** to restrict external access.

Stop the lab when finished:

```bash
docker compose down
```

`app/server.js` and `app/message.txt` are not deleted from the host by this command.

### What if the Node project has node_modules?

Mounting the entire source directory onto `/workspace` can **obscure `/workspace/node_modules` pre-installed in the image**. For projects with dependencies, a different layout is typically needed: a volume for dependencies, a different working directory, or an appropriate build/package-install workflow.

**Structural illustration** (not a complete runnable stack without a Dockerfile and package metadata):

```yaml
services:
  app:
    build: .
    volumes:
      - ./app:/workspace
      - node_modules:/workspace/node_modules

volumes:
  node_modules:
```

The named volume `node_modules` is not a bind mount to `./node_modules`. Volume contents and initialization must match your package installation workflow; do not assume merely declaring a volume runs `npm ci`. The goal is to keep host code visible inside the container without hiding required dependencies.

## 5. Bind mounts can obscure files built into the image

Suppose an image already has:

```text
/usr/share/nginx/html/index.html   (default page in image)
```

When bind-mounting `./site` onto `/usr/share/nginx/html`, the original files at the target **are obscured for as long as the mount is active**. The container reads the contents of `./site`, even if that source directory is empty.

This is why some errors that look like "the image is missing files" are actually caused by mounts:

- Accidentally mounting an empty source directory onto the web root, causing the image's default page to disappear.
- Mounting a config directory onto a target where the image originally had multiple required files; those files get obscured.
- Binding source code onto the same directory containing dependencies built into the image, causing the app not to find libraries.
- Changing mount paths in `compose.yaml` but only running `docker compose restart`, leaving the old container with its previously created mount config.

**Bind mounts do not delete the image's original contents.** They only hide that part of the filesystem while the mount is in effect. A new container without that mount sees the original files again. Therefore, consider target scope carefully: mount a single file when replacing one file, and mount a directory when intentionally replacing the entire directory contents.

## 6. Relative paths, Docker Desktop, and remote Engines

### 6.1. Source belongs to the host, not the container's working_dir

```yaml
services:
  app:
    image: alpine:3.20
    working_dir: /workspace
    volumes:
      - "./src:/workspace:ro"
```

`./src` is a path on the **host side**, not relative to `working_dir: /workspace`. With a single Compose file, relative paths are normally resolved from the project/Compose file directory. If multiple `-f` files are used, paths are resolved according to the first Compose file/project directory rules; `--project-directory` can also affect resolution.

Inspect the effective configuration with:

```bash
docker compose config --quiet
docker compose config
```

`docker compose config` shows normalized paths. Avoid posting full output if the stack has environment variables containing passwords or tokens.

### 6.2. The machine running Compose CLI may not be the machine holding the source

Bind mounts are created by Docker Engine on the **host where the daemon runs**. On local Linux, that is usually your development machine. On Docker Desktop for Windows/macOS, Docker Desktop shares host files into a Linux VM; performance and permissions can depend on sharing configuration.

When `docker context` or `DOCKER_HOST` points to a **remote Docker Engine**, a `./src` directory on your laptop **does not automatically appear** on the remote host. If the daemon cannot see the source, the bind mount can fail even though the files exist on the machine invoking the CLI.

```bash
docker context show
docker context ls
```

Verify **which Engine receives commands, which filesystem holds the source, and whether the daemon can access it**. Absolute paths like `/Users/example/project` or `C:\project` may not exist on other CI/Engine hosts, reducing stack portability.

### 6.3. Files, directories, symlinks, and ownership

When a container process can write to a bind mount, files created on Linux may carry the container process's UID/GID; this can sometimes give your host editor or Git `Permission denied`. For config files, the simple fix is **mounting read-only**. For directories that need writes, design permissions explicitly instead of defaulting to `chmod 777` or `privileged` containers.

Things to check:

- Is a file source truly a **file**, and a directory source truly a **directory**?
- Does the source path contain symlinks pointing somewhere the daemon is not allowed to access?
- Do host UID/GID, permissions, and SELinux/AppArmor policies affect read/write operations?
- Does the container genuinely need to write to the source? If not, set `read_only: true`.
- Does your editor save via atomic rename, causing a **single-file bind mount** not to reflect updated contents?

On hosts using SELinux, platform-specific mechanisms exist for handling bind mount security labels; do not alter global host policies just to make a lab work.

**A read-only bind mount does not make the host source immutable.** Host owners can still edit the file, and processes reading the file anew will see changes when the mount/editor mechanism allows.

## 7. Choosing between bind mount, volume, tmpfs, configs, or secrets

| Purpose | Suitable mechanism | Reason |
|---|---|---|
| Edit source code in a host editor and run in container | **Bind mount** | Optimizes the dev loop; file source is transparent to the developer. |
| Provide a non-sensitive Nginx/app file to container | **Read-only bind mount** or **Compose configs** | Controls source file, read access, and reload workflow. |
| PostgreSQL/Redis data kept across recreates | **Named volume** | Data is independent of container/source code lifecycles. |
| Temporary compute data not needed after container stops | **tmpfs** | Temporary storage as supported by Engine, not persistent storage. |
| Passwords, tokens, private keys | **Compose secrets** or suitable secret store | Avoids embedding secrets in public images/configs; manages access separately. |
| Product artifacts deployed to staging/production | **Build/COPY into image** | Image is decoupled from dev machine paths and easy to distribute by digest/tag. |

Temporary tmpfs example:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    tmpfs:
      - /run/work
```

Files in `/run/work` are not expected to survive after the container stops or is removed. **tmpfs is not a way to sync source code from the host.**

### Secrets are not arbitrary public files

In the Nginx lab, `default.conf` contained no sensitive data. If a real configuration contains passwords, API keys, or private keys, do not place it in the web root, public images, or commit it to Git. You can use `secrets:` in Compose to supply files to containers, controlling paths and access permissions. Note that in local Compose, file-backed secrets **do not automatically encrypt the source file on the host**; proper storage, permissions, and rotation procedures are still required.

Similarly, `configs:` is a mechanism for declaring config files; when backed by local files, you still need to pay attention to the host source file, sensitive content, and whether the application requires reloading.

## 8. Diagnosing common bind mount errors

| Symptom | Causes to check | Remediation |
|---|---|---|
| `not a directory` or `is a directory` on container creation | Source is a directory while target is a file, or vice versa; short syntax auto-created a directory. | Verify matching file/directory types; use `create_host_path: false` to prevent accidental creation. |
| "bind source path does not exist" | Source not created, wrong relative path, or Engine cannot see the file. | Check Compose file location, Docker context, and actual host source. |
| Nginx page still shows the default page | Mount not applied to intended target, wrong file edited, or browser cache. | Check `docker compose config`, `docker compose exec web cat ...`, and refresh. |
| Web app loses image-bundled files after mounting | Bind mount obscures original files at target. | Narrow mount to needed file/directory; design appropriate paths. |
| Edited Nginx config but result unchanged | Not reloaded, editor atomic replace, or file mount still references old inode. | `nginx -t`, `nginx -s reload`, inspect with `cat`, and recreate if appropriate. |
| `Permission denied` / `Read-only file system` | Host permissions/UID-GID, security labels, or read-only mount. | Grant write access only when truly needed; do not `chmod`/run `privileged` indiscriminately. |
| Source code does not hot reload | App lacks watcher, or shared filesystem does not propagate file events as expected. | Check logs, watcher config, and whether file changes reach the container. |
| Fails only on CI/remote Engine | Source path does not exist on the host actually running Docker. | Prepare source on the right host; avoid absolute paths tied to one laptop. |
| Node app missing packages | `./app:/workspace` obscures `node_modules` in the image. | Design a separate volume or adjust build/runtime paths. |

Diagnostic command set for `bind-lab`:

```bash
docker compose config --quiet
docker compose ps --all
docker compose logs --tail=100 web
docker compose exec web ls -l /usr/share/nginx/html
docker compose exec web cat /usr/share/nginx/html/index.html
docker compose exec web nginx -t
docker context show
```

**If the container could not be created**, `docker compose exec` cannot run yet. In that case, first inspect the host source path and the error message from `docker compose up -d`.

Layered troubleshooting sequence: (1) identify Docker Engine and project, (2) verify source path and file type, (3) check target/permissions/read-only, (4) compare host contents with container contents, (5) check watcher/reload, (6) inspect logs and healthcheck after updates.

## 9. Self-check exercises

**Exercise 1 — Reading configuration:** In `bind-lab`, identify the two host sources, the two container targets, and the named volume. Why is `cache_data` not a `./cache_data` directory?

**Exercise 2 — Swapping HTML:** Start the lab, request `http://127.0.0.1:8095/`, edit `site/index.html` on the host, and reload. Do you have to run `docker compose build`? If the new content does not appear, what should you compare?

**Exercise 3 — Config file and permissions:** Why choose `read_only: true` and `bind.create_host_path: false` for `nginx/default.conf`? Predict the error if the source does not exist or is a directory.

**Exercise 4 — Reloading configuration:** Edit the `/health` endpoint in the host file. Distinguish three things: the container reads the new content, the Nginx config is valid, and Nginx has applied the config. List the command for each step.

**Exercise 5 — Node source code:** Run `node-source-lab`, edit `message.txt`, and test the URL again. Why can the new content appear immediately? If you edit `server.js` and the app does not auto-reload, what will you check?

**Exercise 6 — Image files obscured:** When an image already has `/workspace/node_modules` but you bind `./app:/workspace`, what happens? Propose a way to organize dependencies and state the conditions required for it to work.

**Exercise 7 — Remote Engine:** Someone runs Compose on a laptop while the daemon is on another server, and gets an error about missing `./site`. Explain where the source must exist and how to check `docker context`.

**Exercise 8 — Choosing storage type:** Pick one of bind, named volume, or tmpfs for: (a) dev source code, (b) PostgreSQL data to retain, (c) temporary worker files. Explain the lifecycle and the effect of `docker compose down`.

**Exercise 9 — Security:** If a config file containing a token is mounted into the Nginx web root, what is the risk? Why is `read-only` not enough to protect the token from being served externally by the application?

### Resource cleanup

Run `docker compose down` inside **each lab's own directory**. This command does not delete host source/config files and keeps named volumes by default. Only consider `down --volumes` when you are certain Redis data is no longer needed and understand the scope of volumes removed.

## 10. Key takeaways

- **Bind mounts attach a host source to a container target**; they do not copy source code into the image. Use `./src:/app` or long syntax `type: bind`.
- **For read-only source code/config files**, use `read_only: true` and `bind.create_host_path: false` to reduce risks of accidental writes or creating wrong paths.
- **File changes via a mount do not mean the process auto-reloads**; static HTML may update immediately, while code/configs may require a watcher, reload, or recreate.
- **Mounts can obscure image contents at the target**; pay special attention to dependency directories and pre-existing config directories.
- **Bind sources live on the Docker host/Engine filesystem**; verify paths, access permissions, Docker Desktop sharing, and remote contexts.
- **Use the right storage type:** bind for dev source/configs, named volume for persistent data, tmpfs for temporary data, secrets for sensitive data, and built images for releases.
