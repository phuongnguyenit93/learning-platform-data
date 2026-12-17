# Temporary Directory Write Permissions, Read-Only Filesystems, and Non-Root Containers

## 1. Why Does Nginx Need Writable Areas When the Filesystem Is Read-Only?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. When deploying in containers, a hardening option is running processes as a non-root user with a read-only root filesystem.

These two settings reduce the privileges a process can abuse if Nginx configuration or an application is compromised. However, Nginx still needs to write certain data while serving requests. Depending on configuration, that data may include:

- Temporary request bodies when clients upload large payloads.
- Temporary upstream responses when proxy buffering spills to disk.
- Cache files when proxy caching or FastCGI caching is enabled.
- The PID file and certain runtime files.
- Access logs and error logs when writing to files.
- Temporary files for FastCGI, uWSGI, or SCGI when those modules are used.

If the root filesystem is mounted read-only while those paths remain inside it, Nginx may fail to start or fail only when handling specific request types. Small GET requests can still succeed while large uploads or large upstream responses fail because Nginx cannot create temporary files.

The deployment solution is identifying every required writable path, mounting writable volumes or `tmpfs` at those paths, granting proper permissions to the Nginx UID/GID, and keeping the rest of the filesystem read-only.

### Learning Objectives

After this lesson, you will be able to:

1. List the paths Nginx may need to write when running as a web server and reverse proxy.
2. Distinguish client body temporary files, proxy temporary files, and cache files.
3. Explain the impact of a read-only root filesystem on Nginx.
4. Run Nginx using a non-root UID/GID.
5. Understand why the `user` directive does not change UID when the master process already runs non-root.
6. Configure Nginx to listen on unprivileged ports.
7. Grant directory permissions following least privilege.
8. Choose between `tmpfs`, `emptyDir`, and persistent volumes for writable data.
9. Configure Docker containers with a read-only root filesystem.
10. Configure Kubernetes `securityContext` and writable volumes.
11. Diagnose `Permission denied`, `Read-only file system`, and `No space left on device`.
12. Test uploads, proxy buffering, caching, and logging in non-root environments.

## 2. Paths Nginx May Need to Write

Not every request creates temporary files. Nginx normally keeps small payloads in memory buffers; once thresholds are exceeded or specific features are enabled, it may spill to disk.

| Data | Directive or Setting | Purpose | When Writes May Occur |
| --- | --- | --- | --- |
| Temporary request body | `client_body_temp_path` | Stores client body when buffering to disk | Large uploads or bodies exceeding memory buffers. |
| Temporary proxy response | `proxy_temp_path` | Stores upstream responses when proxy buffering spills to disk | Large responses, slow clients, or insufficient memory buffers. |
| Temporary FastCGI response | `fastcgi_temp_path` | Stores temporary FastCGI responses | When FastCGI buffering needs temp files. |
| Temporary uWSGI response | `uwsgi_temp_path` | Stores temporary uWSGI responses | When uWSGI buffering needs temp files. |
| Temporary SCGI response | `scgi_temp_path` | Stores temporary SCGI responses | When SCGI buffering needs temp files. |
| Proxy cache | `proxy_cache_path` | Stores cached responses | When `proxy_cache` is enabled and responses are written. |
| FastCGI cache | `fastcgi_cache_path` | Stores FastCGI cached responses | When `fastcgi_cache` is enabled. |
| PID file | `pid` | Records master process PID | When Nginx starts or updates process state. |
| Access log | `access_log` | Writes request logs | When logging to a file. |
| Error log | `error_log` | Writes errors and warnings | When configured to log to a file. |
| Static content | `root`, `alias` | Reads web assets | Normally needs read-only access; Nginx does not write to document roots to serve static files. |

Default paths depend on packaging, builds, and images. Never assume every image uses identical paths. Inspect the live configuration with `nginx -T` and check the exact image filesystem.

## 3. Request Body Temporary Files

When clients send request bodies, Nginx can hold data in memory buffers or write parts to temporary files. This commonly happens with file uploads, APIs receiving large payloads, or requests forwarded upstream.

Relevant directives:

~~~nginx
http {
    client_body_temp_path /tmp/nginx;
    client_body_buffer_size 128k;
    client_max_body_size 20m;
}
~~~

- `client_body_temp_path` specifies where temporary request bodies are stored.
- `client_body_buffer_size` controls the buffer size used for reading request bodies.
- `client_max_body_size` limits the maximum accepted body size.

When a request body exceeds buffer capacity, Nginx writes the body to a temporary file. Hence, testing only small GETs is insufficient to verify a read-only deployment works.

### 3.1. Separate Upload Permissions from the Document Root

Do not grant write permissions to the website's document root merely because Nginx needs temporary storage. For example:

~~~nginx
server {
    root /usr/share/nginx/html;

    client_body_temp_path /tmp/nginx;

    location / {
        try_files $uri $uri/ =404;
    }

    location /upload/ {
        client_max_body_size 20m;
        proxy_pass http://upload_backend;
    }
}
~~~

The document root can remain mounted read-only. Nginx writes incoming request bodies into a separate temp area, then forwards them to the backend.

If the application needs to store uploaded files long-term, the backend should manage its own storage. Never turn Nginx's document root into an arbitrary writable directory.

## 4. Proxy Temporary Files and Response Buffering

When reverse proxying, Nginx can buffer upstream responses before sending them to clients. If a response exceeds memory buffers, Nginx spills portions to temporary files.

Directives:

~~~nginx
http {
    proxy_temp_path /tmp/nginx;

    proxy_buffering on;
    proxy_buffer_size 8k;
    proxy_buffers 8 16k;
}
~~~

`proxy_buffering on` is the default. Buffer sizes and actual response sizes dictate whether Nginx uses temporary files.

### 4.1. Never Disable Buffering Just to Hide Write-Permission Errors

You can configure:

~~~nginx
location /stream/ {
    proxy_buffering off;
    proxy_pass http://stream_backend;
}
~~~

This suits certain streaming feeds, Server-Sent Events, or responses requiring immediate forwarding. However, disabling buffering holds upstream connections open longer and exposes backends directly to client backpressure.

Never disable buffering globally just to work around permission errors. Provision a writable temp area with proper permissions, then select buffering per endpoint characteristics.

### 4.2. Limiting Proxy Temporary Files

`proxy_max_temp_file_size` caps how much of a proxied response gets written to a temporary file. Setting it to `0` disables writing responses to proxy temporary files:

~~~nginx
location /api/ {
    proxy_max_temp_file_size 0;
    proxy_pass http://application;
}
~~~

This does not disable all Nginx temporary files. Request bodies may still use `client_body_temp_path`; FastCGI/uWSGI/SCGI keep their own temp paths; and caching still requires its own storage area.

If response buffering remains on while disabling proxy temp files, evaluate the impact on memory buffers, client speeds, and concurrent connections.

## 5. Cache Is Also Written Data

When proxy caching is enabled, Nginx writes cache files. `proxy_cache_path` defines the cache storage area:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2
        keys_zone=app_cache:10m
        max_size=200m
        inactive=30m
        use_temp_path=off;
}
~~~

In this example:

- `/var/cache/nginx` is the cache directory on the filesystem.
- `levels` creates subdirectory hierarchies for cache keys.
- `keys_zone` stores cache metadata in shared memory.
- `max_size` limits disk cache size per cache manager policy.
- `inactive` defines how long unaccessed entries remain before eviction.
- `use_temp_path=off` writes temporary cache files directly inside the cache directory rather than a separate temp path.

The root cache directory must exist and be writable by workers. Subdirectories defined by `levels` are created automatically by Nginx during operation.

If the container uses a read-only root filesystem, mount a writable volume at `/var/cache/nginx` or disable caching if the workload does not need it. Never make all of `/var/cache` or the entire filesystem writable.

### 5.1. Does Cache Need a Persistent Volume?

Caches can usually be rebuilt from upstreams, so `emptyDir` or `tmpfs` fits when losing cache on container restart is acceptable.

A persistent volume can help when caches are large and warm-up costs are high, but consider:

- Whether multiple Nginx instances share the cache path.
- Whether storage offers sufficient IOPS and low latency.
- Cleanup mechanisms and `max_size`.
- Behavior when a Pod moves nodes.
- File ownership on the volume.
- Cache consistency and contention when multiple instances write simultaneously.

Do not use a shared filesystem for cache just to preserve cache across restarts. Test locking, performance, and storage semantics before sharing across replicas.

## 6. What Does a Read-Only Root Filesystem Change?

When a read-only root filesystem is enabled, processes cannot create or modify files inside the container's base root filesystem. Paths such as `/etc/nginx`, `/usr/share/nginx/html`, `/var/cache/nginx`, `/var/log/nginx`, and `/var/run` may reside on that root filesystem depending on the image.

If Nginx tries writing to any read-only path, failures occur when creating the PID file, writing file-based access/error logs, creating request body temp files, writing proxy temp files, writing cache files, or creating runtime files needed by modules/entrypoints.

A read-only rootfs does not mean the container cannot write anywhere. Explicitly mounted writable volumes still accept writes. The right design keeps images and configs read-only while mounting only required writable paths.

### 6.1. Distinguishing Three Common Filesystem Errors

| Message | Common Error Code | Meaning | Resolution |
| --- | --- | --- | --- |
| `Permission denied` | `EACCES` (13) | User/group lacks access or write permission | Check UID/GID, mode, ACLs, parent directory traversal permissions, SELinux/AppArmor. |
| `Read-only file system` | `EROFS` (30) | Filesystem or mount point forbids writes | Mount writable volume/tmpfs at the path or reconfigure path. |
| `No space left on device` | `ENOSPC` (28) | Out of space, inodes, or volume quota | Check disk space, inodes, `sizeLimit`, `tmpfs`, and ephemeral storage. |

These three errors require different fixes. Relaxing permissions cannot fix a read-only filesystem; remounting writable cannot fix a full volume; adding capacity cannot fix a wrong UID/GID.

## 7. Running Nginx as a Non-Root User

Containers can run Nginx under a non-zero UID/GID. That user needs to:

- Read configuration files and certificates.
- Read the document root or static assets.
- Write designated temp/cache/runtime paths.
- Write logs if not streaming to stdout/stderr.
- Bind permitted ports.

### 7.1. What Is the Role of the user Directive?

In traditional Nginx configurations, the directive:

~~~nginx
user nginx;
~~~

sets the user/group for worker processes when the master process starts with superuser privileges.

If the master process already runs as a non-root user, the `user` directive cannot elevate or switch process UIDs. Nginx ignores this directive per its design; workers continue running under the account that launched the master.

In non-root containers, the `user` directive is typically omitted to avoid misleading operators into thinking workers switch to another account.

### 7.2. Verify Actual Runtime UID/GID

Do not infer UIDs solely from usernames in a Dockerfile or image docs. Verify inside the container:

~~~bash
id
ps -o user,group,pid,comm -C nginx
~~~

If the image lacks `ps`, inspect `/proc` or use host runtime tools.

The process UID/GID must align with volume permissions. An image user named `nginx` can carry different numeric UIDs across different builds or distros.

### 7.3. Non-Root Process vs. Rootless Container Engine

Two commonly confused concepts:

- **Non-root process inside a container**: Nginx runs under a non-zero UID inside the container. Docker Engine or the container runtime on the host may still be managed by root.
- **Rootless Docker**: The Docker daemon and containers run inside user namespaces under an unprivileged account without needing a root daemon on the host.

Rootless Docker adds a host-level privilege-reduction layer, yet does not replace setting a non-root `USER` in images and proper volume permissions. Conversely, running a non-root process inside a container does not imply the Docker daemon is rootless.

### 7.4. Prepare Permissions at Image Build Time

For directories baked into the image and not obscured by volume mounts, set ownership during the build:

~~~dockerfile
FROM nginx:stable

RUN mkdir -p /tmp/nginx /var/cache/nginx \
    && chown -R 10001:10001 /tmp/nginx /var/cache/nginx

COPY nginx.conf /etc/nginx/nginx.conf

USER 10001:10001

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
~~~

This example uses UID/GID 10001. Inspect your base image and required paths before applying.

Note: if a runtime volume mounts over `/tmp/nginx` or `/var/cache/nginx`, contents and ownership prepared in the image at that path are masked by the mount. Volume permissions must be configured independently via runtime options, `fsGroup`, CSI drivers, or appropriate platform mechanisms.

## 8. Unprivileged Ports When Running Non-Root

On Linux, binding ports below 1024 typically requires special privileges or capabilities. A non-root process lacking that capability cannot bind port 80 or 443.

A common deployment pattern has Nginx listen on an unprivileged high port inside the container:

~~~nginx
server {
    listen 8080;
    server_name _;
    
    location / {
        proxy_pass http://application;
    }
}
~~~

Then map the public/Service port to the container port:

~~~text
Client
  |
  v
Host port 80 / 443 or Kubernetes Service port 80
  |
  v
Container Nginx port 8080
  |
  v
Application upstream
~~~

Docker can publish host port 80 to container port 8080 while the container process binds only 8080:

~~~bash
docker run -p 80:8080 nginx-image
~~~

A Kubernetes Service can specify `port: 80` and `targetPort: 8080`.

If Nginx terminates TLS directly inside the container, use port 8443 and mount certificates/keys read-only. You do not need to run the master process as root merely to bind low ports when your architecture allows high ports or an ingress/load balancer layer in front.

### 8.1. The NET_BIND_SERVICE Capability

Another option is granting `NET_BIND_SERVICE` so non-root processes can bind low ports. However, when using ports 8080/8443 with external port mapping, this capability is normally unnecessary.

Grant capabilities only when deployment requirements strictly demand them. Never add all Linux capabilities or run privileged containers just to bypass a simple port-binding constraint.

## 9. Designing a Minimal Writable Layout

A reference layout:

~~~text
Container root filesystem (read-only)
|
+-- /etc/nginx/              config, read-only
+-- /usr/share/nginx/html/   static content, read-only
+-- /usr/sbin/nginx          binary, read-only
|
+-- /tmp/nginx/              writable tmpfs/emptyDir
|   +-- nginx.pid and temporary files
|
+-- /var/cache/nginx/        writable volume if caching is enabled
|
+-- /dev/stdout              access log
+-- stderr                  error log
~~~

Not every deployment needs all of these directories. Create and mount only paths actually referenced by configuration.

### 9.1. Using a Single tmpfs for Temporary Data

Example configuration:

~~~nginx
pid /tmp/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    access_log /dev/stdout;

    client_body_temp_path /tmp/nginx;
    proxy_temp_path /tmp/nginx;
    fastcgi_temp_path /tmp/nginx;
    uwsgi_temp_path /tmp/nginx;
    scgi_temp_path /tmp/nginx;

    server {
        listen 8080;
        server_name _;

        location / {
            proxy_pass http://application;
        }
    }
}
~~~

In this example, all temporary file types share one writable directory. You can split them into subdirectories for capacity tracking or per-path limits, provided parent directories exist with matching permissions. If a volume mounts over `/tmp/nginx`, it hides subdirectories created in the image; create subdirectories after mounting or share one root directory as shown.

`/tmp/nginx` is scratch space, not durable application storage.

### 9.2. Logging to stdout/stderr

In containers, route access and error logs to standard output streams:

~~~nginx
access_log /dev/stdout;
error_log stderr warn;
~~~

The container runtime or orchestration platform collects these streams. Configure retention and rotation at the logging platform layer.

When using a custom format, declare `log_format` inside `http` and reference its name in `access_log`. Never log tokens, cookies, `Authorization` headers, or sensitive request bodies to stdout just because logs flow to centralized collectors.

## 10. Choosing tmpfs, emptyDir, or Persistent Volumes

| Writable Type | Characteristics | Best Suited For | Risks / Checks Needed |
| --- | --- | --- | --- |
| `tmpfs` | Memory-backed data; lost when container/pod exits | PID, small request bodies/temps, high-speed scratch data | Consumes node/container RAM; bounded size; can trigger memory pressure. |
| Docker writable volume | Separates writable data from image layers | Caches or temp data needing to survive container recreation | Must manage ownership, mount paths, capacity, and cleanup. |
| Kubernetes `emptyDir` | Ephemeral volume tied to Pod lifecycle | Temp files, rebuildable caches | Data lost when Pod deletes; disk-backed consumes node ephemeral storage. |
| Kubernetes `emptyDir` (`medium: Memory`) | `tmpfs`-backed `emptyDir` | Small scratch data avoiding node disk writes | Counts toward Pod memory usage; requires `sizeLimit` and matching memory limits. |
| `PersistentVolumeClaim` | Storage lifecycle independent of Pod | Caches needing restart persistence or intentionally durable data | Must manage performance, access modes, permissions, and multi-replica sharing. |
| `HostPath` | Direct mount from node filesystem | Strictly controlled node-specific workloads | Security risks and node coupling; avoid as default for temp/cache. |

### 10.1. Temp Files Should Be Bounded

If large request bodies or responses hit `tmpfs`, that data consumes memory. With disk-backed `emptyDir`, it consumes node ephemeral storage.

Set `sizeLimit` and monitor utilization. Tune upload limits, concurrency, and buffering so a burst of requests cannot exhaust temp space.

### 10.2. Never Store Long-Lived Data in tmpfs

`tmpfs` vanishes when containers/pods terminate. Never store business uploads, persistent web assets, or durable application data there. Route persistent data to proper backend storage.

## 11. Sample Nginx Config for Read-Only Root Filesystem

The example below assumes Nginx runs under a non-root UID/GID, listens on port 8080, and uses properly permissioned writable mount points.

~~~nginx
pid /tmp/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    log_format main
        '$remote_addr [$time_iso8601] '
        '"$request_method $uri" $status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    access_log /dev/stdout main;

            client_body_temp_path /tmp/nginx;
            proxy_temp_path /tmp/nginx;

    upstream application {
        server app:8080;
    }

    server {
        listen 8080;
        server_name _;

        client_max_body_size 10m;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_pass http://application;
        }
    }
}
~~~

If FastCGI, uWSGI, or SCGI are enabled, configure their corresponding temp paths. If proxy caching is enabled, add `proxy_cache_path` pointing to a writable volume.

This config requires zero writes to `/etc/nginx` or the document root while running. Writable paths are consolidated under `/tmp/nginx`; logs stream to stdout/stderr.

## 12. Docker: Running Read-Only and Non-Root

### 12.1. Reference Dockerfile

~~~dockerfile
FROM nginx:stable

RUN mkdir -p /tmp/nginx /var/cache/nginx \
    && chown -R 10001:10001 /tmp/nginx /var/cache/nginx

COPY nginx.conf /etc/nginx/nginx.conf

USER 10001:10001

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
~~~

`nginx.conf` must use port 8080 and the agreed writable paths. If a base image entrypoint expects to write to `/var/run` or modify config files at startup, adapt the entrypoint or choose a non-root-ready image.

### 12.2. Run the Container

Example on Linux Docker Engine:

~~~bash
docker run --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --tmpfs /tmp/nginx:rw,noexec,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  --tmpfs /var/cache/nginx:rw,noexec,nosuid,nodev,size=256m,uid=10001,gid=10001,mode=0700 \
  -p 8080:8080 \
  nginx-nonroot:lab
~~~

`EXPOSE` in a Dockerfile merely documents intended ports; it does not publish them to the host. Publishing occurs via `-p` or platform network/service configs. With rootless Docker, binding low host ports also depends on runtime and host configuration.

Flags explained:

- `--read-only` locks the container's root filesystem.
- `--cap-drop=ALL` strips unnecessary Linux capabilities.
- `no-new-privileges` prevents processes from gaining privileges via `exec`.
- `--tmpfs` provides scratch mounts owned by UID/GID 10001.
- `-p 8080:8080` publishes the unprivileged container port.

If not using proxy cache, omit the `/var/cache/nginx` mount. If caching is enabled, configure `proxy_cache_path` inside that mount point.

Verify `tmpfs` options and UID/GID support on your target Docker Engine/OS. Never copy flags verbatim onto platforms lacking identical mount syntax.

### 12.3. Verify User and Filesystem

~~~bash
docker exec <container_name> id
docker exec <container_name> nginx -t
docker exec <container_name> sh -c 'touch /tmp/nginx/write-test'
docker exec <container_name> sh -c 'touch /etc/nginx/read-only-test'
~~~

Expected results:

- `id` shows the non-root UID/GID.
- `nginx -t` succeeds.
- Creating a file inside `/tmp/nginx` succeeds.
- Creating a file inside `/etc/nginx` fails because the root filesystem is read-only.

Delete the test file afterward if created successfully.

## 13. Kubernetes: readOnlyRootFilesystem and Writable emptyDir

Kubernetes supports setting `securityContext` at both Pod and container levels. Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge
spec:
  replicas: 2
  selector:
    matchLabels:
      app: nginx-edge
  template:
    metadata:
      labels:
        app: nginx-edge
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: nginx
          image: registry.example.com/nginx-nonroot:stable
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: nginx-tmp
              mountPath: /tmp/nginx
            - name: nginx-cache
              mountPath: /var/cache/nginx
      volumes:
        - name: nginx-tmp
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
        - name: nginx-cache
          emptyDir:
            sizeLimit: 256Mi
~~~

Key fields:

- `runAsNonRoot` enforces running as a non-root user.
- `runAsUser` and `runAsGroup` set process UID/GID.
- `fsGroup` applies a supplemental group to volumes where supported by Kubernetes/storage drivers.
- `fsGroupChangePolicy` governs when Kubernetes recursively adjusts volume permissions.
- `readOnlyRootFilesystem` locks the container's root filesystem.
- `emptyDir` creates ephemeral storage tied to Pod lifetime.
- `medium: Memory` backs `emptyDir` with `tmpfs`.
- `sizeLimit` caps volume size per configuration.

In this example, `/tmp/nginx` is `tmpfs` for temporary files and PID; `/var/cache/nginx` is disk-backed rebuildable cache. If caching is disabled, omit the cache volume and path.

### 13.1. Service Mapping External Port to Container Port

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-edge
spec:
  selector:
    app: nginx-edge
  ports:
    - name: http
      port: 80
      targetPort: 8080
  type: ClusterIP
~~~

In-cluster clients connect to Service port 80; the Nginx Pod binds only port 8080. Ingress or load balancers connect to the Service per deployment topology.

### 13.2. fsGroup Does Not Work Identically on Every Storage Driver

Kubernetes can adjust volume ownership/permissions via `fsGroup`, yet actual behavior depends on volume type and CSI driver. Some storage backends do not support it or behave differently.

If Nginx still reports `Permission denied`:

1. Verify the actual UID/GID inside the container.
2. Inspect mount points and owner/group once the Pod is running.
3. Verify whether the storage driver supports `fsGroup`.
4. Check ACLs and SELinux labels if the cluster enables SELinux.
5. Use permission mechanisms permitted by cluster policy.

Never add a root or privileged `initContainer` solely to `chown` volumes if cluster policy forbids it. Rely on `securityContext` and proper volume permission mechanisms first.

## 14. Arbitrary UIDs and OpenShift Environments

Platforms like OpenShift can assign a random UID per container rather than honoring a fixed UID baked into the image. In those environments:

- Never assume the process runs as UID 10001.
- Never `chown` directories solely to a single fixed UID if the platform assigns arbitrary UIDs.
- Use platform-assigned groups and group-write permissions aligned with policy.
- Verify owner, group, and mode on mounted volumes at runtime.
- Never set `chmod 777` on every path to dodge errors.

If an image must support arbitrary UIDs, configure directory and group permissions following platform guidance. Never assume group `0` is universally safe or suitable across every cluster.

## 15. SELinux, AppArmor, and Volume Access

Even when Unix mode shows `0770` and UID/GID appear right, SELinux or AppArmor can still block access.

Symptoms:

- Nginx reports `Permission denied` despite valid file owner/mode.
- The same image works on one node yet fails on another.
- Volume mounts work in dev yet fail on production clusters.
- Host audit logs show denials involving the container process or mount path.

Inspect host/cluster policies and labels. With Docker on SELinux hosts, bind-mounted volumes may need labeling options such as `:Z` or `:z` where supported. Never disable SELinux/AppArmor as a workaround.

## 16. Directory Permissions: Traverse Rights Needed on Every Parent Directory

For a process to write `/tmp/nginx/client_body`, it needs matching permissions at every directory segment:

- Execute/traverse (`x`) permission on all parent directories.
- Write and execute (`wx`) permission on the target directory to create files.
- Read/write permission on existing files as required.
- Access permitted by ACLs/SELinux/AppArmor.

Example:

~~~bash
id
namei -l /tmp/nginx/client_body
stat -c '%A %U:%G %n' /tmp/nginx
stat -c '%A %U:%G %n' /var/cache/nginx
~~~

Do not inspect only the final directory. If `/tmp/nginx` has `0700` owned by a different user, workers cannot traverse into it even if subdirectories have wider permissions.

### 16.1. Directory Permission Example

A dedicated directory for UID/GID 10001 can use mode `0700`:

~~~bash
install -d -o 10001 -g 10001 -m 0700 /tmp/nginx
~~~

This requires creation/`chown` permissions in the runtime environment. During image builds, run it before `USER`. For runtime volumes, use volume mount options or `fsGroup` instead of assuming a non-root container can run `chown`.

If multiple processes share writes via group ownership, use group mode `0770`/`2770` per policy. Grant group access only to required groups.

## 17. Diagnosing Temporary File Write Errors

Common messages in error logs:

~~~text
open() "/tmp/nginx/client_body/0000000001" failed (13: Permission denied)
~~~

~~~text
open() "/tmp/nginx/proxy_temp/0000000002" failed (30: Read-only file system)
~~~

~~~text
writev() failed (28: No space left on device)
~~~

### 17.1. Permission denied

Check:

1. Master and worker UID/GID.
2. Owner/group/mode of the temp directory.
3. Traverse permissions across all parent directories.
4. `fsGroup` or volume permission settings.
5. ACLs, SELinux, and AppArmor.
6. Whether the volume itself was mounted read-only.

### 17.2. Read-only file system

Check:

~~~bash
findmnt -T /tmp/nginx
mount
~~~

Confirm whether the mount point is writable. If the root filesystem is read-only, mount a writable volume/`tmpfs` at the exact path or point Nginx's path to a designated writable mount.

Never remount the entire root filesystem read-write just to fix one temporary directory.

### 17.3. No space left on device

Check:

~~~bash
df -h
df -i
du -sh /tmp/nginx /var/cache/nginx
~~~

- `df -h` checks filesystem capacity.
- `df -i` checks inode usage.
- `du -sh` measures usage in target directories.

In Kubernetes, inspect `emptyDir` `sizeLimit`, Pod memory limits if using `tmpfs`, `ephemeral-storage` requests/limits, and node disk capacity. In Docker, inspect `tmpfs` sizes, writable volumes, and host disk space.

### 17.4. Why Do Errors Only Appear on Large Uploads or Responses?

Small requests stay entirely inside memory buffers. Once bodies/responses exceed buffer thresholds, Nginx begins spilling to temporary files. Therefore, health checks and simple GETs are insufficient to test write paths.

Create tests uploading payloads larger than `client_body_buffer_size` and fetching upstream responses larger than proxy buffers, then inspect logs and filesystems.

## 18. Common Deployment Failures

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Container exits right after start | PID file or log path unwritable | Move PID to writable path; log to stdout/stderr. |
| `nginx -t` reports permission denied | Config, certificate, or referenced directory unreadable | Mount configs/secrets read-only with read rights for the UID/GID. |
| Small GETs work; large uploads fail | `client_body_temp_path` on read-only rootfs or unpermissioned | Mount writable temp volume and check body sizes. |
| Large responses return 502/500 | Proxy temp path unwritable or filesystem full | Check error log, `proxy_temp_path`, buffers, and capacity. |
| Cache fails to write | `proxy_cache_path` points to read-only directory | Mount writable cache volume with proper permissions. |
| Port 80 bind fails | Non-root process lacks low-port bind privilege | Use 8080 or grant `NET_BIND_SERVICE` only when truly needed. |
| `user` directive fails to change worker UID | Master already runs non-root | Set proper `USER`/runtime `securityContext` from the start. |
| Volume mount hides image `chown` | Mount masks directory metadata/contents baked into image | Set volume permissions via `fsGroup`/runtime mount options. |
| Works in Docker yet fails in Kubernetes | Different UID, `fsGroup`, CSI, SELinux, or mount options | Inspect actual runtime identity and mounts inside Pod. |
| `tmpfs` full despite free node disk | `tmpfs` bounded or memory pressure | Raise `sizeLimit` cautiously, tune buffering/concurrency, or use disk-backed `emptyDir`. |
| Pod OOMKilled after large upload | Request body temps in memory-backed `emptyDir` exhaust RAM | Switch to disk-backed `emptyDir` or lower sizes/concurrency and adjust memory limits. |
| No log files visible | Logs redirected to stdout/stderr | Read via `docker logs` or cluster log collectors. |
| SELinux blocks despite valid mode | Security label forbids container writes | Adjust volume labels/policies per platform guidelines. |
| Nginx writes unexpectedly to rootfs | Default path left unchanged | Inspect `nginx -T`, PID, cache, temp, and log paths. |

## 19. Lab A: Running Non-Root Nginx with a Read-Only Root Filesystem

### 19.1. Objectives

- Run processes under UID/GID 10001.
- Set the root filesystem to read-only.
- Allow writes solely under `/tmp/nginx`; add a cache volume if proxy caching is enabled.
- Send access logs to stdout and error logs to stderr.
- Confirm GETs, uploads, and proxied responses succeed.

### 19.2. Nginx Configuration

~~~nginx
pid /tmp/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    log_format lab
        'client=$remote_addr '
        'uri=$uri '
        'status=$status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    access_log /dev/stdout lab;

    client_body_temp_path /tmp/nginx;
    proxy_temp_path /tmp/nginx;

    upstream app {
        server application:8080;
    }

    server {
        listen 8080;
        server_name _;

        client_max_body_size 10m;

        location / {
            proxy_pass http://app;
        }
    }
}
~~~

### 19.3. Build Image

~~~dockerfile
FROM nginx:stable

RUN mkdir -p /tmp/nginx /var/cache/nginx \
    && chown -R 10001:10001 /tmp/nginx /var/cache/nginx

COPY nginx.conf /etc/nginx/nginx.conf

USER 10001:10001

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
~~~

Build:

~~~bash
docker build -t nginx-nonroot:lab .
~~~

### 19.4. Run Container Read-Only

~~~bash
docker run --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --tmpfs /tmp/nginx:rw,noexec,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  -p 8080:8080 \
  nginx-nonroot:lab
~~~

If the image enables proxy caching, add a writable mount for that cache path. This example disables caching and omits the cache mount from the run command.

### 19.5. Verify

~~~bash
docker ps
docker logs <container_name>
docker exec <container_name> id
docker exec <container_name> nginx -t
~~~

Send a small request and an upload larger than buffers:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i -X POST --data-binary @sample.bin http://127.0.0.1:8080/upload/
~~~

The lab backend needs an upload endpoint. Inspect Nginx logs and backend logs to confirm requests arrive properly.

## 20. Lab B: Simulating Permission and Read-Only Failures

### 20.1. Create Test Directory

In a Linux lab with admin access, create a temp area and set ownership:

~~~bash
sudo install -d -o 10001 -g 10001 -m 0700 /srv/nginx-lab/tmp
~~~

Run a container or process as UID 10001 pointing temp paths to this directory.

### 20.2. Trigger Permission Denied

Change directory owner or mode so UID 10001 cannot write. Send an upload larger than `client_body_buffer_size`.

Observe the error log, then restore proper owner/mode. Never use `chmod 777` as a final fix.

### 20.3. Trigger Read-Only Error

Mount the test directory read-only or set rootfs read-only without a writable temp volume. Send a request requiring temp files.

Observe the `Read-only file system` message. Then mount a writable volume at the path and retry.

### 20.4. Trigger Out-of-Space Error

On a small lab `tmpfs`, generate controlled writes or test files to exhaust space. Observe `No space left on device`, then clean up and verify recovery.

Never run disk-exhaustion tests on production hosts or filesystems.

## 21. Lab C: Kubernetes Deployment with readOnlyRootFilesystem

### 21.1. Objectives

- Pod runs non-root.
- Root filesystem is read-only.
- Temporary files use a memory-backed `emptyDir`.
- Cache uses a disk-backed `emptyDir`.
- External Service uses port 80; container listens on 8080.

### 21.2. Reference Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: nginx-edge-lab
  template:
    metadata:
      labels:
        app: nginx-edge-lab
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: nginx
          image: nginx-nonroot:lab
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: nginx-tmp
              mountPath: /tmp/nginx
            - name: nginx-cache
              mountPath: /var/cache/nginx
      volumes:
        - name: nginx-tmp
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
        - name: nginx-cache
          emptyDir:
            sizeLimit: 128Mi
~~~

If Nginx config does not use caching, omit the `nginx-cache` volume. If `proxy_cache_path` is set, ensure the directory is mounted writable.

### 21.3. Service Mapping External Port to Container Port

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-edge-lab
spec:
  selector:
    app: nginx-edge-lab
  ports:
    - port: 80
      targetPort: 8080
  type: ClusterIP
~~~

### 21.4. Apply and Verify

~~~bash
kubectl apply -f nginx-edge-lab.yaml
kubectl get pods -l app=nginx-edge-lab
kubectl describe pod -l app=nginx-edge-lab
kubectl logs -l app=nginx-edge-lab
~~~

Check process identity and volume permissions:

~~~bash
kubectl exec deploy/nginx-edge-lab -- id
kubectl exec deploy/nginx-edge-lab -- nginx -t
kubectl exec deploy/nginx-edge-lab -- sh -c 'touch /tmp/nginx/permission-test'
~~~

Try creating a file under `/etc/nginx`; it must fail because the root filesystem is read-only. Delete `permission-test` after testing.

### 21.5. Observe During Uploads

Send upload requests through the Service/Ingress with bodies larger than `client_body_buffer_size`. Monitor Pod logs, error logs, `tmpfs` usage, Pod memory usage, response statuses, and whether the backend receives full payloads.

If the Pod hits OOM or `tmpfs` fills up, reassess medium, `sizeLimit`, memory limits, `client_max_body_size`, and concurrency.

## 22. Pre-Production Checklist

### Process and Ports

- Verify Nginx actually runs under a non-root UID/GID.
- Remove or understand the effect of the `user` directive.
- Use unprivileged ports unless binding 80/443 directly is required.
- Drop unnecessary Linux capabilities.
- Disable privilege escalation.
- Never run privileged containers solely to bypass write-permission issues.

### Filesystem and Temporary Paths

- List `client_body_temp_path`, `proxy_temp_path`, and active module temp paths.
- Identify PID paths and log paths.
- If caching is enabled, identify cache paths and write permissions.
- Keep configs, binaries, certificates, and static document roots read-only.
- Mount writable volumes only at required write paths.
- Grant UID/GID and group rights matching runtime identity.
- Verify traverse permissions on all parent directories.
- Never use `chmod 777` as a default solution.

### Capacity and Operations

- Set appropriate `sizeLimit` on `tmpfs`/`emptyDir`.
- Monitor disk, inodes, memory, and ephemeral storage.
- Test large uploads and large upstream responses.
- Configure cleanup/rotation for caches and logs.
- Log to stdout/stderr when using container log collectors.
- Never write sensitive data to logs.
- Verify behavior across container/pod restarts.
- Keep a rollback plan if volume permissions or rootfs policies block startup.

### Kubernetes and Platforms

- Configure `runAsNonRoot`, `runAsUser`, `runAsGroup`, and `fsGroup` appropriately.
- Confirm CSI drivers support `fsGroup`/permission semantics.
- Never assume arbitrary UIDs match Dockerfile UIDs.
- Check SELinux/AppArmor policies.
- Avoid `hostPath` without clear requirements.
- Ensure Pod memory limits accommodate memory-backed `emptyDir`.
- Confirm Service `targetPort` matches the port Nginx actually listens on.

## 23. Exercises and Self-Check Questions

### Exercise 1. List Write Paths

An Nginx reverse proxy accepts uploads, buffers proxied responses, writes access logs, and enables proxy caching. List all paths that may require write access and propose separate mount points.

### Exercise 2. Permission Denied

Error logs record `open() failed (13: Permission denied)` at the client body temp path. Describe how to inspect UID/GID, owner/mode, parent directory permissions, `fsGroup`, and SELinux.

### Exercise 3. Read-Only Filesystem

A container starts cleanly, yet large uploads fail with `EROFS`. Why do small GETs still succeed? Propose temp path config and writable volumes.

### Exercise 4. Running Non-Root

Explain why `user nginx` does not switch workers to `nginx` when the master process already runs as UID 10001. State how to verify actual runtime identity.

### Exercise 5. Port 80

A non-root container fails to bind port 80. Propose an architecture using port 8080 inside the container and port 80 on Docker host or Kubernetes Service.

### Exercise 6. tmpfs or emptyDir?

Compare memory-backed `emptyDir` vs. disk-backed `emptyDir` for temporary request bodies. Analyze impact on memory limits, ephemeral storage, and Pod deletion behavior.

### Exercise 7. Proxy Buffering

A large response causes proxy temp file write errors. Explain how to inspect `proxy_temp_path`, proxy buffers, and `proxy_max_temp_file_size`. Why should `proxy_buffering` not be disabled system-wide?

### Exercise 8. Cache Path

Nginx enables `proxy_cache` yet reports `Permission denied` writing cache. Design volume and permissions for `proxy_cache_path`.

### Exercise 9. Kubernetes fsGroup

A Pod specifies `runAsUser: 10001` and `fsGroup: 10001` yet still cannot write to a PVC. List storage driver, ACL, SELinux, and volume mount factors to investigate.

### Exercise 10. Production Hardening

Design an Nginx deployment with read-only rootfs, non-root execution, `capabilities` drop `ALL`, `tmpfs` for temps, cache volume, stdout/stderr logs, and port 8080. List mandatory pre-rollout tests.

### Self-Check Questions

1. Under what circumstances does Nginx need temporary files?
2. What data does `client_body_temp_path` store?
3. How does `proxy_temp_path` differ from `proxy_cache_path`?
4. When are FastCGI/uWSGI/SCGI temp paths used?
5. How does a read-only root filesystem affect the PID file?
6. Why is logging to stdout/stderr useful in containers?
7. What does the `user` directive do when the master runs as root?
8. What happens to the `user` directive when the master runs non-root?
9. Why is port 8080 commonly suitable for non-root containers?
10. What is `NET_BIND_SERVICE` used for?
11. Why should you avoid granting all capabilities?
12. Do image UIDs/GIDs always match runtime UIDs/GIDs?
13. How can a volume mount mask ownership created during image build?
14. What role does `fsGroup` play?
15. Does `fsGroup` work identically across all CSI drivers?
16. What resource does `tmpfs` consume?
17. Over what lifecycle does `emptyDir` persist?
18. When should you use a persistent volume for cache?
19. How do `EACCES`, `EROFS`, and `ENOSPC` differ?
20. Why is execute permission required on parent directories?
21. Why are small GETs insufficient to test temporary storage?
22. How does `proxy_buffering off` impact backends?
23. Does `proxy_max_temp_file_size 0` disable all temporary files?
24. Why should long-term uploads not be stored in `tmpfs`?
25. Which metrics should be monitored for temp volumes?
26. When can SELinux block access despite valid file modes?
27. Why should `chmod 777` never be used to fix permissions?
28. When should read-only mounts be used for certificates and configs?
29. What should you check when Docker works yet Kubernetes fails?
30. Which paths should be reviewed using `nginx -T` before production?

## 24. Key Takeaways

- Nginx may need to write temporary request bodies, proxy/FastCGI/uWSGI/SCGI temp files, caches, PID files, and log files.
- Successful small GETs do not prove temporary storage works; test uploads and responses large enough to trigger file buffering.
- A read-only root filesystem can still write to selected writable volume/`tmpfs` mount points.
- Running Nginx non-root requires the UID/GID to read configs/certificates/static content and write designated temp/cache/runtime paths.
- The `user` directive sets worker credentials only when master has superuser privileges; when master runs non-root, processes run under the current identity.
- Non-root containers should typically bind ports 8080/8443 while Docker/Kubernetes maps external ports to container ports.
- `NET_BIND_SERVICE` is unnecessary when using high ports; drop unneeded capabilities.
- Volume mounts mask contents and ownership baked into images, so always verify volume permissions at runtime.
- `tmpfs` consumes RAM and vanishes on container/pod exit; disk-backed `emptyDir` consumes ephemeral storage and also vanishes with the Pod.
- `fsGroup` can assist volume permissions yet depends on volume types and storage drivers.
- `EACCES` is permission denied, `EROFS` is read-only filesystem, and `ENOSPC` is out of space or inodes; each needs a distinct fix.
- Never use `chmod 777`, privileged containers, or remount the whole rootfs read-write just to fix one path.
- Test proxy buffering, caching, and uploads alongside temp capacity, concurrency, memory limits, and storage quotas.
- Before production, check `nginx -T`, UID/GID, mount permissions, temp/cache/PID/log paths, ports, capabilities, and restart behavior.

### Official References

- Nginx — Core module (`user`, `pid`, `error_log`): https://nginx.org/en/docs/ngx_core_module.html
- Nginx — HTTP Core module (`client_body_temp_path`, `client_max_body_size`): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — Proxy module (`proxy_temp_path`, buffering, temporary files): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — FastCGI module: https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html
- Nginx — uWSGI module: https://nginx.org/en/docs/http/ngx_http_uwsgi_module.html
- Nginx — SCGI module: https://nginx.org/en/docs/http/ngx_http_scgi_module.html
- Docker — Run a container with a read-only root filesystem: https://docs.docker.com/reference/cli/docker/container/run/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — emptyDir volumes: https://kubernetes.io/docs/concepts/storage/volumes/#emptydir

UIDs/GIDs, ports, paths, sizes, and image tags in examples are illustrative. Before production, verify actual image configs and UIDs/GIDs, test runtime volume permissions, cap temp/cache storage, and exercise requests that trigger temporary files.
