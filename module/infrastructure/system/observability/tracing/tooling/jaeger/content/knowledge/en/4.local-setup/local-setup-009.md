# Mounting Config Files, Volumes, and Checking File Read Permissions in Containers

Jaeger v2 reads its configuration at startup to determine which OTLP receivers, processors, exporters, storage backends, and query extensions to run. When deploying locally via Docker or Kubernetes, the configuration file typically lives on the development host, in a ConfigMap, or in a Secret, while the Jaeger process runs inside a container. For the application to start properly, the file must be mounted at the right path, its contents must be valid, and the process user must have permission to read the file and traverse parent directories.

Mounting a volume only makes data appear in the container filesystem. It does not guarantee the path is right, the configuration syntax is valid, or file permissions allow access. This lesson covers mounting Jaeger v2 config files, setting read-only mounts, applying least-privilege permissions, and diagnosing common local and Kubernetes errors.

## 1. Host Config File vs. Container Path

There are two separate path spaces:

- **Source path:** where the file resides on the development machine or in a Kubernetes resource.
- **Target path (`mountPath`):** where the process sees the file inside the container.

For example, `./jaeger.yaml` in the project directory is mounted to `/etc/jaeger/config.yaml` inside the container. Jaeger must be launched with the path inside the container; the host path `./jaeger.yaml` has no meaning to the process inside the container.

```text
Development machine
project/
  jaeger.yaml
       |
       | bind mount (read-only)
       v
Jaeger container
/etc/jaeger/config.yaml
       |
       v
Jaeger v2 reads config at startup
```

In Jaeger v2, the Jaeger binary accepts the config path via the `--config` option. Pass the mounted target path, for example:

```bash
jaeger --config=/etc/jaeger/config.yaml
```

The target path must match the path declared in the volume mount exactly. If you mount the file to `/etc/jaeger/config.yaml` yet pass `/etc/jaeger/jaeger.yaml`, the process will report file not found even though the volume is attached.

## 2. Preparing a Minimal Local Configuration

The example below uses memory storage to test the OTLP-to-UI flow in a test environment. The memory backend does not persist data across restarts and is unsuitable for production storage.

Create `jaeger.yaml` in the project directory:

```yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:

  jaeger_query:
    storage:
      traces: local

receivers:
  otlp:
    protocols:
      grpc:
      http:

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

This is an illustrative Jaeger v2 configuration using components available in the distribution being run. When changing versions, backends, or components, verify supported component names and configuration schemas. A file can be readable yet still cause Jaeger startup to fail if YAML syntax is invalid, a component does not exist, or backend configuration is malformed.

In this example, the OTLP receiver accepts traces over gRPC and HTTP; the storage exporter writes traces to the `local` backend; the query extension reads from that same backend. Common OTLP ports are `4317` for gRPC and `4318` for HTTP, while HTTP UI/query typically uses `16686`. Publish only the ports configured and needed for the lab.

## 3. Mounting Config Files with Docker

### Using a Read-Only Bind Mount

In Docker, a bind mount links a file or directory on the host to a location inside the container. For configuration files, mount the single file directly and mark it read-only so the process cannot alter host configuration.

Example using `docker run` in a Bash shell:

```bash
docker run --rm --name jaeger-local \
  --publish 16686:16686 \
  --publish 4317:4317 \
  --publish 4318:4318 \
  --mount type=bind,source="$(pwd)/jaeger.yaml",target=/etc/jaeger/config.yaml,readonly \
  jaegertracing/jaeger:2 \
  --config=/etc/jaeger/config.yaml
```

Image tag `2` in the example represents the major branch; for shared environments or CI, pin a specific Jaeger v2 patch version for reproducible results. Ensure `jaeger.yaml` exists before running. The `--mount` syntax errors out if the source does not exist, preventing Docker from accidentally creating a directory where a file was expected.

If you only want to test mount permissions, you can omit unused ports. Publishing ports exposes services to the host per Docker settings; restrict publish scope when external network access is unnecessary.

### Using Docker Compose

Compose stores volume, command, and port settings in one file so team members run consistently. Example `compose.yaml`:

```yaml
services:
  jaeger:
    image: jaegertracing/jaeger:${JAEGER_VERSION}
    command: ["--config", "/etc/jaeger/config.yaml"]
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    volumes:
      - type: bind
        source: ./jaeger.yaml
        target: /etc/jaeger/config.yaml
        read_only: true
        bind:
          create_host_path: false
```

Set the chosen image version in a `.env` file next to `compose.yaml`:

```dotenv
JAEGER_VERSION=2
```

In environments requiring strict reproducibility, replace `2` with a tested concrete patch tag. `127.0.0.1` restricts published ports to host loopback; omit that IP only when intentionally allowing access from other interfaces.

Start and inspect logs:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs jaeger
```

`docker compose config` validates Compose structure and variable interpolation. It does not validate the Jaeger configuration schema. Read startup logs to confirm Jaeger loaded the file and initialized components cleanly.

### Mounting a Single File vs. Mounting a Directory

Mounting a single file works best when the container only needs one config file. Mounting a whole directory makes sense when the config references multiple files, such as certificates, CAs, or auxiliary configs. However, mounting a directory onto a path that already contains files inside the image hides the original contents at that mount point. Pick a dedicated target directory and ensure every required file is present in the volume.

If using `docker -v` or short volume syntax, an incorrect or nonexistent source path may be interpreted as a directory depending on invocation. Verify the source file before launching. On Docker Desktop, ensure the project directory is shared with the Docker engine and Windows/WSL paths are translated properly for your shell.

## 4. Inspecting Files and Read Permissions Inside the Container

### Verifying the Mount Is Correct

Once the container is running, inspect the target path. For example:

```bash
docker exec jaeger-local sh -c \
  'id; ls -l /etc/jaeger/config.yaml; test -r /etc/jaeger/config.yaml'
```

`id` shows the UID/GID executing inside the container; `ls -l` displays owner, group, and mode; `test -r` checks readability by the current user. If the image lacks a shell or these utilities, use image/container inspection metadata or an environment-approved debug method.

You can check the default user declared in the image with:

```bash
docker image inspect \
  --format '{{.Config.User}}' jaegertracing/jaeger:2
```

An empty value in the user config field means the image does not declare a default user in that metadata; check the actual running process before assuming UID/GID. Never assume all Jaeger v2 tags run as the same user.

### Read Permissions Include Both File and Parent Directories

To open a file, the process needs read permission on the file and execute/search permission on every parent directory in the path. For instance, even if `/etc/jaeger/config.yaml` has mode `0444`, the process cannot access it if `/etc/jaeger` denies traversal. When investigating `Permission denied`, check the file, parent directories, groups, ACLs, and host security policies.

On Linux, inspect on the host:

```bash
id
namei -l ./jaeger.yaml
stat -c '%A %a %U:%G %n' ./jaeger.yaml
```

If a config must be readable by all container users, mode `0444` generally grants read without write. If the file contains sensitive info, avoid world-readable permissions; use proper owner/group or a Secret mechanism and restrict read access to authorized users.

### UID/GID and User Namespaces

A container may run under a different UID/GID than the host user. On standard Linux Docker Engine, bind mounts reflect host filesystem ownership and mode; the container process must hold matching permissions. Rootless Docker or user namespace remapping alters UID/GID mapping. Docker Desktop on Windows/macOS adds its own filesystem sharing layer, so do not mechanically apply Linux host ownership fixes there.

Resolution principles:

1. Identify the actual UID/GID of the Jaeger process.
2. Identify the owner, group, and mode of the source file.
3. Grant minimum read permission for the required user or group.
4. Keep the mount read-only so the process cannot modify config files.
5. Restart the container if needed to verify changes.

Never run a container as root merely to bypass permission errors. Also avoid `chmod 777` as a blanket fix; it grants write permission to everyone and masks ownership issues.

On Linux hosts with SELinux, bind mounts may require appropriate labels so containers can read files. Docker supports relabel options like `:Z` for private single-container content or `:z` for shared content; apply them only when SELinux policies and volume usage require it. Never arbitrarily relabel shared system directories.

## 5. Mounting Config in Kubernetes with a ConfigMap

A ConfigMap suits non-secret configuration such as receivers, processors, exporters, and endpoints without credentials. Create a ConfigMap from `jaeger.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-config
  namespace: observability
data:
  config.yaml: |
    extensions:
      jaeger_storage:
        backends:
          local:
            memory:
      jaeger_query:
        storage:
          traces: local
    receivers:
      otlp:
        protocols:
          grpc:
          http:
    exporters:
      jaeger_storage_exporter:
        trace_storage: local
    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          exporters: [jaeger_storage_exporter]
```

Apply the manifest:

```bash
kubectl apply -f jaeger-configmap.yaml
```

The ConfigMap is created in the `observability` namespace; Pods must reside in the same namespace to reference it directly. Kubernetes projects the `config.yaml` key as a file in the volume.

### Declaring `volume` and `volumeMount`

Example Pod template inside a Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 2000
        fsGroup: 2000
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          args: ["--config=/etc/jaeger/config/config.yaml"]
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger/config
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
            defaultMode: 0440
            items:
              - key: config.yaml
                path: config.yaml
```

UID `10001` and GID `2000` are illustrative values for a user/group policy. Before applying, verify that the chosen Jaeger image can run with that UID/GID and any writable directories needed by the process have suitable permissions. `fsGroup` grants group ownership on supported volumes; `defaultMode: 0440` sets read permission for owner and group on projected ConfigMap files. The volume is mounted read-only.

In this configuration, the ConfigMap is mounted as a directory at `/etc/jaeger/config`, so the file appears at `/etc/jaeger/config/config.yaml`. The path in `args` must match that location. Do not mount a volume over a directory containing other required files unless hiding original contents is intended.

### Using `subPath` vs. Mounting the Directory

You can mount a single ConfigMap key as a specific file using `subPath`, but files mounted via `subPath` do not receive automatic ConfigMap updates. If you want kubelet to update projected ConfigMap contents, mount the whole directory instead of using `subPath`. Projected volume updates carry propagation delay and depend on kubelet's sync cycle.

Even when the file updates on disk, do not assume Jaeger reloads configuration automatically. If your version and setup do not support hot reload, roll out the Pod after updating the ConfigMap:

```bash
kubectl rollout restart deployment/jaeger -n observability
kubectl rollout status deployment/jaeger -n observability
```

In production environments, manage a configuration checksum in the Pod template so every config change triggers a controlled rollout. Never edit files directly inside a running container because such changes are not declarative and vanish when the Pod is replaced.

## 6. Distinguishing ConfigMap, Secret, and Persistent Data

Not every mounted file is ordinary configuration:

| Data Type | Appropriate Mechanism | Notes |
|---|---|---|
| Non-secret Jaeger configuration | ConfigMap or bind mount | Can be mounted read-only |
| Username/password, token, private key | Secret or secret manager | Restrict read access and avoid committing to Git |
| CA certificate or client certificate | Secret or ConfigMap depending on sensitivity | Check read permissions and path referenced by component |
| Trace data needing retention across restarts | Storage backend or PersistentVolume per backend architecture | Never use ConfigMap to store runtime data |

A ConfigMap is not for storing credentials. Kubernetes Secrets also require protection via RBAC, cluster encryption at rest, and proper access policies. When Jaeger needs certificates or credentials from files, mount the Secret as a separate volume, apply minimal read permissions, and reference the path in the corresponding component config.

Never mount a backend runtime data directory using a ConfigMap. ConfigMaps are configuration sources; trace data requires storage supporting writes, retention, backup, and recovery.

## 7. Diagnosing Mount and Permission Errors

### File Does Not Exist Inside the Container

Common causes:

- Wrong host source path or file not created yet.
- Relative source path evaluated from an unexpected working directory.
- Compose or Kubernetes mounts to a different target path than passed to the Jaeger command.
- ConfigMap key name and `items.path` mismatch.
- Volume not declared in Pod template or Pod not recreated after changes.
- Directory mount shadowed existing files inside the image.

Docker checks:

```bash
docker inspect jaeger-local
docker exec jaeger-local ls -la /etc/jaeger
```

Kubernetes checks:

```bash
kubectl describe pod -n observability <jaeger-pod>
kubectl get configmap jaeger-config -n observability -o yaml
kubectl exec -n observability <jaeger-pod> -- \
  ls -la /etc/jaeger/config
```

Pod names in commands are placeholders; substitute the actual Pod name. If the container lacks `ls` or a shell, inspect Pod events, rendered volume mounts, and use cluster-approved debugging tools.

### `Permission denied` Errors

Check in order:

1. User and group running the Jaeger process.
2. File owner, group, and mode inside the container.
3. Execute/search permissions on parent directories.
4. `runAsUser`, `runAsGroup`, `fsGroup`, `defaultMode`, and Pod `securityContext`.
5. ACLs, SELinux labels, user namespaces, or Docker Desktop file sharing settings.
6. Whether the volume is mounted read-only; read-only does not block reading, but blocks writing.

With ConfigMap volumes, files are normally read-only. This is desired for configuration. Do not attempt to `chmod` ConfigMap files inside a container; update `defaultMode`, group, or `securityContext` in the manifest and recreate the Pod.

### Jaeger Reports Parse or Invalid Component Errors

If the file exists and is readable yet Jaeger still fails to start, the issue may be in the contents:

- Invalid YAML indentation or data type mismatch.
- Receiver, processor, exporter, or extension name absent in the running Jaeger v2 build.
- Query extension references a different storage backend than the exporter.
- Config references certificates or helper files by host path instead of container mount path.
- Required environment variables or config flags not passed into the Pod/container.

Read startup logs to distinguish parse errors, component initialization errors, backend connection errors, and read permission errors. `docker compose config` only checks Compose; `kubectl apply` succeeding only confirms the API server accepted the manifest, not that Jaeger can load the config.

### File Changed but Configuration Did Not Update

Check how the mount works. Docker bind mounts reflect source file edits per filesystem/runtime behavior, yet the app may still read configuration only at startup. Directory-mounted ConfigMaps are updated periodically by kubelet; `subPath` mounts never auto-update. After editing, check the file contents inside the container and restart/rollout if Jaeger does not reload configuration.

## 8. Quick Verification Workflow from Host to Jaeger

Proceed sequentially to separate path, permission, and content errors:

1. **Confirm source file exists.** Verify name, size, and contents of `jaeger.yaml` on the host or key in the ConfigMap.
2. **Confirm mount is declared.** Check Docker source/target or Pod template `volumes`/`volumeMounts`.
3. **Confirm target path.** Match the path in `--config` against the actual file inside the container.
4. **Confirm read permissions.** Check UID/GID, file mode, parent directory permissions, and `securityContext`.
5. **Confirm valid contents.** Read startup logs for YAML or unsupported component errors.
6. **Confirm Jaeger initializes cleanly.** Check container/Pod status and logs for receiver, exporter, storage, and query extensions.
7. **Test functional flow.** Send a test trace over OTLP and open UI/query to confirm the config took effect.

| Symptom | Area to Check First |
|---|---|
| `no such file` or `config file not found` | Source path, target path, filename, and command |
| `permission denied` | UID/GID, mode, parent directories, `fsGroup`, ACLs, or SELinux |
| YAML parse error | Syntax, indentation, and data types |
| Unknown component/type | Whether the component exists in the Jaeger v2 image in use |
| Jaeger runs but receives no OTLP | Receiver, protocol, port, and Service mapping |
| Jaeger runs but UI shows no traces | Exporter, storage backend, query extension, and time range |
| ConfigMap update has no effect | `subPath`, projected volume sync delay, and rollout/reload |

## 9. Local Practice with Docker Compose

Assume the project directory structure is:

```text
jaeger-local/
  compose.yaml
  .env
  jaeger.yaml
```

Steps:

1. Create `jaeger.yaml` using the local configuration at the beginning of this lesson.
2. Set a specific Jaeger v2 tag in `.env`.
3. Run `docker compose config` and confirm `./jaeger.yaml` resolves properly.
4. Run `docker compose up -d` and check `docker compose ps`.
5. Check logs with `docker compose logs jaeger`; confirm no file read or component startup errors.
6. Inspect the file inside the container and the running user with `docker exec` if the image includes those utilities.
7. Open the UI at `http://127.0.0.1:16686` and send a test trace to the published OTLP endpoint.
8. Modify a setting in the source file, restart the container, and verify the new behavior. Do not treat a modified host file as proof the process reloaded it.

When finished practicing, stop the stack if no longer needed:

```bash
docker compose down
```

This command stops and removes containers/networks created by Compose; it does not delete source configuration files. If the stack uses persistent data volumes, omit volume-removal flags unless intentionally deleting test data.

## 10. Key Principles to Remember

- Jaeger reads the configuration path inside the container; the host path is only the volume source.
- Mounts must align across source, target, and `--config` command flag.
- Read-only mounts protect configuration from runtime modification by the process.
- Read access depends on UID/GID, file mode, and parent directory traversal; never assume processes run as root.
- Docker bind mounts are affected by host permissions, user namespaces, Docker Desktop, and sometimes SELinux.
- Kubernetes ConfigMaps are for non-secret config; Secrets are for credentials/sensitive certs; trace data needs an appropriate backend or volume.
- Directory mounts and `subPath` mounts behave differently on updates. Jaeger may also require a restart to re-read config.
- A successful file mount does not prove valid YAML or initialized components; check logs and test with a real trace.

When deploying Jaeger v2 locally, verify the source file, volume, target path, read permissions, and configuration contents in sequence. Checking layer by layer separates Docker/Kubernetes issues from Jaeger configuration errors while keeping config files cleanly managed and read-only inside containers.
