# Evaluating Devices, GPUs, and OS-Dependent Features

In the **Platform Differences** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we have seen how to declare and operate multi-container stacks with services, networks, volumes, environment variables, and healthchecks. However, a Compose file running smoothly on Linux x86-64 will not necessarily behave the same on an Apple Silicon laptop, Docker Desktop with WSL2, a rootless Docker Engine, or a remote CI runner. This is especially critical when applications need **GPUs, USB/serial devices, cameras, AI accelerators, device nodes under `/dev`, or Linux-kernel-specific features**.

Three questions must be separated:

1. **Can the application and image run on the Docker Engine's CPU architecture and OS?** A `linux/amd64` image does not automatically run natively on an `arm64` Engine or in Windows containers mode.
2. **Do the host/VM recognize the device and driver?** Having a physical GPU is insufficient if the driver, container runtime, or virtualization layer does not expose the GPU to Linux containers.
3. **Does Compose declare and apply device access properly?** `devices`, `gpus`, and `deploy.resources.reservations.devices` have distinct meanings, and support levels depend on CLI, Engine, and runtime/driver versions.

This lesson builds a **compatibility evaluation process rather than guesswork**: identify the Docker context, daemon OS/architecture, actually available devices, drivers, and container runtime; validate the Compose model; run a conditional probe; then verify results inside the container. The lab includes a CPU-only **Python web + Redis AOF** baseline and two profile-gated optional tools: an **NVIDIA GPU probe** and a **Linux serial device probe**. Learners without dedicated hardware can complete the entire CPU baseline without enabling `privileged` or modifying the host.

> **Scope:** The GPU/serial commands in this lesson are **optional verification steps on hosts already authorized to use those devices**. Do not run GPU stress workloads, write data to serial devices, or modify system drivers just to complete the lab. If hardware is absent on your environment, explicitly record `SKIPPED_UNSUPPORTED`; never alter a test to report a false PASS.

## 1. Four Layers to Distinguish When Saying "Platform"

```mermaid
flowchart TB
    U["User machine: macOS / Windows / Linux"] --> C["Docker CLI + Compose CLI"]
    C --> CTX["Docker context: which daemon receives commands?"]
    CTX --> E["Docker Engine / runtime"]
    HOST["Physical host or Linux VM/WSL2"] --> E
    HW["GPU / USB / serial / other hardware"] --> D["Host driver + device visibility"]
    D --> E
    E --> I["Container image: OS / CPU architecture"]
    E --> R["Runtime device mapping / GPU requests / cgroup"]
    I --> APP["Application inside container"]
    R --> APP
    APP --> V["Actual test + logs + inspect + performance check"]
```

In Docker Desktop on macOS/Windows, **the machine running the Docker Desktop UI** and **the Linux VM/WSL2 running Linux containers** are not entirely the same operating system. With a remote Docker context, the machine running Docker Engine may even sit in another datacenter or country. Therefore:

- `uname -a` **inside a Linux container** normally reports kernel info of the Linux runtime/VM/Engine, **not direct confirmation that the desktop host is native Linux**.
- A file path or device on the **CLI machine** does not automatically exist on a remote daemon host.
- `docker compose config` only checks whether the configuration is valid per the Compose model; **it does not create drivers or GPUs unrecognized by the runtime**.
- `docker stats` primarily observes CPU, memory, network, block I/O, and PIDs; **it is not a full GPU utilization/VRAM measurement**.
- A multi-platform image manifest lets the image run across CPU architectures, **not replace the need to pass specific hardware to the container**.

### A Platform-Identification Checklist

From a terminal connected to the right Docker Engine:

```bash
docker context show
docker compose version
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

Interpretation:

- `docker context show`: which context is active. Another context may target a different daemon and **hardware on another host**.
- `docker compose version`: Compose CLI version to verify support for fields like `gpus`, `devices`, or Deploy Specification syntax.
- `docker version`: Docker client/server versions and API compatibility; client and server versions can differ.
- `docker info --format '{{.OSType}}/{{.Architecture}}'`: OS type and architecture reported by the **daemon**. With Linux containers on Docker Desktop, this usually describes the **Linux VM**, not all hardware capabilities of macOS/Windows.

**Do not post raw `docker info` or inspect config output to public channels** if it exposes hostnames, registries, internal addresses, or sensitive infrastructure metadata.

## 2. Capability Matrix Across Common Environments

| Environment | Linux containers / `/dev` | GPU and device passthrough | Verification notes |
|---|---|---|---|
| **Native Linux Docker Engine** | Linux containers use host kernel and device nodes per runtime permissions. | Usually most straightforward for mapping devices; GPUs still require host drivers/toolkits and supporting config. | Check host `/dev`, drivers, cgroups, permissions, user namespaces, and runtime. |
| **Rootless Linux Docker Engine** | Runs Linux containers yet some cgroup/device management privileges are restricted. | Device access or GPU requests may behave differently from a rootful Engine. | Check rootless mode, user namespaces, cgroup controllers, and supported methods. |
| **Docker Desktop macOS Intel** | Linux containers run inside a Linux VM. | **Does not by default** pass macOS graphics GPUs or host `/dev` devices into Linux containers. | Verify CPU image architecture, file sharing, VM resources, device-specific support. |
| **Docker Desktop macOS Apple Silicon** | Linux VM is commonly `arm64`; some `amd64` images use emulation. | Apple/Metal GPUs **do not automatically become NVIDIA CUDA devices** inside Linux containers. | Check arm64 images and supported accelerator frameworks; do not force `linux/amd64` to "enable GPU." |
| **Windows + Docker Desktop WSL2 (Linux containers)** | Linux containers run on WSL2/VM backend. | Certain NVIDIA GPUs can provide acceleration if **Windows drivers, WSL2, Docker Desktop, and runtime** are compatible. USB/serial needs proper passthrough; COM ports do not auto-map. | Verify from inside the right WSL2/daemon environment and container, not just Device Manager. |
| **Windows containers mode** | Uses Windows images with Windows kernel semantics. | `/dev/ttyUSB0`, Linux `/dev/dri`, and Linux-only examples are **not equivalent**. GPU support depends on Windows container/runtime and device class. | Check image OS, Engine mode, and platform-specific documentation. |
| **Remote Linux Engine** | Device paths exist on the remote host, not the laptop. | GPU/serial work only if the **remote Engine host** has the hardware and grants access. | `docker context show`, drivers, and device nodes on the remote host. |
| **CI runner / cloud VM** | Depends on runner/VM image, daemon privileges, cgroups, and architecture. | Typical CPU runners **have no GPU**; hardware jobs need properly provisioned/tagged runners. | Separate CPU baseline vs hardware-gated tests; never count SKIP as GPU PASS. |

This is a **directional matrix**, not a compatibility certification for every Docker Desktop, Engine, kernel, hypervisor, or driver version. Vendors may add GPU virtualization/USB forwarding in newer releases; evaluate your exact version and host.

### Host OS Differs from Image OS

Pulling an image:

```bash
docker pull python:3.12-alpine
```

selects the variant matching the OS/architecture supported by the daemon when the image supplies that manifest. A `linux/amd64` image and a `linux/arm64` image under the same tag can contain different binaries. Conversely, an image built for only one architecture may fail to pull/run on another, or incur emulation overhead.

**`platform: linux/amd64` does not create a physical x86 CPU** on an arm64 machine, nor does it conjure a CUDA GPU. It requests the image/architecture variant matching whatever execution mechanism the Engine provides; under emulation, speed, instruction-set features, or native dependencies can differ substantially.

## 3. Device Access Is a Host Permission Problem, Not Just Syntax

Linux typically exposes hardware via device nodes such as:

```text
/dev/ttyUSB0
/dev/ttyACM0
/dev/video0
/dev/dri/renderD128
/dev/nvidia0
/dev/nvidiactl
```

**Not every machine has these paths.** Device node names can change across reboots, USB replugs, driver updates, or GPU enumeration changes. On Docker Desktop, if any such path exists, it may be a **VM device node**, not directly the physical device on macOS/Windows.

A basic mapping on a service:

```yaml
services:
  serial_worker:
    image: alpine:3.20
    devices:
      - "/dev/ttyUSB0:/dev/labserial:rwm"
```

This example targets a **Linux host that has `/dev/ttyUSB0`**, not a Compose file runnable everywhere:

- The left side is the device path on the **Docker daemon host**.
- The right side is the device path presented **inside the container**.
- `rwm` represents device cgroup permissions for read/write/mknod where supported by the backend.
- Mapping a device does not automatically grant UNIX file permissions or membership in the appropriate group.
- Mapping does not install drivers, enable USB/IP passthrough, or ensure the app speaks the device's protocol.
- If the host device path is missing, creating the mapping should **error or be rejected by the runtime**; never create a dummy regular file with that name.

### Distinguishing `devices` and `volumes`

| Need | Mechanism to consider | Why |
|---|---|---|
| Mount config/code files from host | `volumes` read-only bind mount | Those are files/directories, not device requests. |
| Mount specific character/block device from Linux host | `devices` | Runtime must handle device nodes and cgroup permissions. |
| Request GPU via NVIDIA/container toolkit | `deploy.resources.reservations.devices` or `gpus` when supported | Runtime handles GPU device requests and driver injection. |
| Control CPU/RAM limits | `cpus`, `mem_limit`, or backend-supported resource limits | Does not replace GPU memory allocation or grant devices. |
| Socket/network access permissions | Network, user/group, auth, policy | Never solve by defaulting to `privileged`. |

Bind-mounting all of `/dev` or setting `privileged: true` grants overly broad access. **Never use "try privileged to see if it runs" and leave it in templates**: that turns a specific missing permission into broad host access.

## 4. GPUs in Compose: Two Declaration Styles to Distinguish

### 4.1. Using `deploy.resources.reservations.devices`

A common way to request an NVIDIA GPU:

```yaml
services:
  gpu_worker:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

Meaning:

- `driver: nvidia` requests the corresponding NVIDIA driver/runtime; **do not apply mechanically to AMD/Intel GPUs**.
- `count: 1` requests one matching GPU from the supporting backend.
- `capabilities: [gpu]` specifies the needed capability class; for device requests via the Deploy Specification, this field is important and required by supported syntax.
- `device_ids` can be used when selecting specific devices by driver/runtime-recognized ID.
- **Do not specify both `count` and `device_ids` in the same device request**; choosing a count and choosing specific IDs cannot be combined simultaneously.

**Do not confuse reservation with a guarantee of exclusive GPU memory or performance allocation.** Some runtimes allow multiple containers to share the same GPU; VRAM, compute scheduling, MIG, and isolation depend on hardware/drivers/platforms. Docker Compose on a single Engine **does not become a cluster GPU scheduler** merely by having a `deploy` section.

### 4.2. Selecting a Device ID Instead of Count

Conceptual example:

```yaml
services:
  gpu_worker:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              device_ids: ["GPU-REPLACE-WITH-REAL-ID"]
              capabilities: [gpu]
```

`GPU-REPLACE-WITH-REAL-ID` is a **placeholder**, not a valid GPU ID. A multi-GPU host has specific UUIDs/IDs; identify them using vendor tools, host policy, and runtime. Do not guess IDs from examples or rely blindly on index `0` if topology can change.

### 4.3. The `gpus` Field on Supporting Compose CLIs

Recent Docker Compose V2 releases support the shorthand syntax:

```yaml
services:
  gpu_worker:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    gpus: all
```

The `gpus` field is one way to request GPU devices when supported by the CLI/backend, **not a line guaranteed to work on every Docker Engine**. Check `docker compose version` and `docker compose config --quiet`, then run a test to verify the actual device request. **Do not combine `gpus: all` and `deploy.resources.reservations.devices` into conflicting or redundant requests on the same service**; choose one clear syntax.

If your environment supports only Deploy device reservations, use the tested `deploy.resources.reservations.devices` configuration rather than forcing CLI upgrades or blindly removing capability validation.

### 4.4. The Container Runtime Must Actually Have a GPU

No Compose syntax can substitute for these prerequisites:

1. Physical/virtualized GPU recognized by the host.
2. Host driver version compatible with hardware and CUDA/application.
3. Container runtime/toolkit wired to the driver/device, e.g., NVIDIA Container Toolkit on compatible Linux.
4. Docker Engine/Compose CLI capable of forwarding device requests to the runtime.
5. Container image with matching binaries/libraries and architecture.
6. Permissions and security policies allowing the process to use the device.
7. Actual operations like `nvidia-smi`/CUDA framework succeeding **inside the container**.

**`nvidia-smi` succeeding on the host does not prove it succeeds inside a container.** It only confirms one layer of the path. Likewise, passing `docker compose config` does not prove the kernel attached a GPU to the container.

## 5. NVIDIA, AMD, Intel, and Accelerators Are Not Interchangeable

Common technology stacks:

| GPU platform | Typical mechanism | Notes |
|---|---|---|
| NVIDIA on Linux | Host driver + NVIDIA Container Toolkit/runtime + GPU request | `nvidia-smi` and CUDA tests help, yet also verify CUDA/driver compatibility. |
| NVIDIA on Windows WSL2 | Windows driver supporting WSL2 GPUs, WSL2 backend, and compatible container runtime path | Do not infer from Windows Device Manager that Linux containers already see the GPU. |
| AMD on Linux | ROCm or vendor driver stack, commonly involving `/dev/kfd` and `/dev/dri` | Do not use `driver: nvidia`; inspect device permissions, ROCm version, and hardware support. |
| Intel iGPU/dGPU on Linux | DRM render nodes and matching compute/media drivers, e.g., `/dev/dri/renderD*` | Grant exact node and group/permissions; verify target runtime/framework. |
| Apple GPU on macOS | Metal and host/macOS frameworks | Do not expect Metal GPUs to map as CUDA devices into Docker Desktop Linux containers. |
| Cloud GPU/accelerator | VM instance type + vendor driver/runtime + provider policy | GPUs may attach per VM type/partition; test directly. |

There is no "one YAML for every GPU." A stack can have a **default CPU service**, while GPU services sit behind vendor-specific profiles/overrides and **do not start on incompatible hosts**. If the app genuinely needs CPU fallback, application code/job scheduling must implement the CPU path; profiles do not automatically rewrite algorithms into CPU execution.

### Caution with `/dev/dri`

Example Linux render node device:

```yaml
services:
  media_worker:
    image: some-reviewed-linux-image
    devices:
      - "/dev/dri/renderD128:/dev/dri/renderD128:rwm"
```

This is only a **device illustration**, not a runnable lab with a real image. Device nodes may not exist, may renumber across reboots, or may be blocked by cgroup/user permissions. Use vendor/driver tools to locate the exact node and required group permissions; never mount all of `/dev` or grant `privileged` when only one render node is needed.

## 6. Lab: CPU Baseline and Two Conditional Hardware Checks

We will build a project containing:

- **`cache`**: Redis with AOF, a named volume, and a healthcheck.
- **`web`**: Python HTTP API backed by Redis, exposing `/health`, `/runtime`, and `/counter`.
- **`smoke`**: one-shot HTTP/Redis test under profile `test`.
- **`gpu_probe`**: NVIDIA CUDA tool running only when enabling profile `gpu` **and** merging the GPU request override.
- **`serial_probe`**: Alpine checking only whether a device node exists; running when enabling profile `serial` **and** merging the Linux device-mapping override.

By default, only `web` and `cache` start. **No GPU, USB, or elevated privileges are required in the baseline path**.

### 6.1. Directory Tree

```text
platform-device-lab/
├── compose.yaml
├── env/
│   └── local.env
├── app/
│   └── server.py
└── overlays/
    ├── gpu.yaml
    └── linux-serial.yaml
```

All lab commands assume the terminal is at **the `platform-device-lab` root**. Files under `overlays` are optional and excluded from baseline commands.

### 6.2. `env/local.env`

```dotenv
WEB_PORT=8093
APP_REV=cpu-baseline
PLATFORM_NOTE=development
```

This file holds only non-sensitive values for **Compose CLI interpolation**. `--env-file ./env/local.env` is a CLI flag, different from a service's `env_file`. Do not add driver tokens, registry passwords, or secrets to demo files.

If port 8093 is occupied, change `WEB_PORT` on the lab host before starting and use that port when running `curl`. Ensure no shell variable named `WEB_PORT` remains exported from another lesson, as shell variables can take precedence over env files.

### 6.3. `app/server.py`

```python
import json
import os
import platform
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
APP_REV = os.environ.get("APP_REV", "cpu-baseline")


def redis_command(*args):
    data = f"*{len(args)}\r\n".encode("ascii")
    for item in args:
        raw = str(item).encode("utf-8")
        data += f"${len(raw)}\r\n".encode("ascii") + raw + b"\r\n"

    with socket.create_connection(
        (REDIS_HOST, REDIS_PORT), timeout=2
    ) as conn:
        conn.settimeout(2)
        conn.sendall(data)
        with conn.makefile("rb") as stream:
            line = stream.readline().strip()

    if line.startswith(b"+"):
        return line[1:].decode("utf-8")
    if line.startswith(b":"):
        return int(line[1:])
    raise RuntimeError("Redis did not return a supported response")


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/health":
            try:
                ok = redis_command("PING") == "PONG"
            except (OSError, RuntimeError):
                ok = False
            self.reply(200 if ok else 503, {"ready": ok})
            return

        if path == "/runtime":
            self.reply(
                200,
                {
                    "app_rev": APP_REV,
                    "container_os": platform.system(),
                    "container_arch": platform.machine(),
                    "python_version": platform.python_version(),
                    "has_dev_dri": os.path.exists("/dev/dri"),
                    "has_nvidia0": os.path.exists("/dev/nvidia0"),
                },
            )
            return

        if path == "/counter":
            try:
                value = redis_command("INCR", "lab:counter")
                self.reply(200, {"counter": value})
            except (OSError, RuntimeError):
                self.reply(503, {"error": "redis_unavailable"})
            return

        self.reply(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}, stopping", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print("[web] CPU baseline is listening", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Explanation:

- `/health` verifies Redis PING via Docker DNS `cache`. Redis is not published to the host.
- `/runtime` **reflects only the OS/architecture seen from inside the container**, which does not mean the desktop host runs that OS, nor **does it prove GPU functionality**. Both `has_dev_dri`/`has_nvidia0` booleans merely test path existence.
- `/counter` writes a value to Redis; this is runtime data inside a named volume, independent of GPU/serial probe results.
- The API is a minimal example without TLS/auth; the host port binds only `127.0.0.1`. Do not expose a `/runtime` endpoint publicly in real systems because it can leak runtime metadata.

### 6.4. `compose.yaml` — Hardware-Free Baseline

```yaml
name: platform-device-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      APP_REV: ${APP_REV:-cpu-baseline}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${WEB_PORT:-8093}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - web_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        with urllib.request.urlopen(
            "http://web:8000/health", timeout=3
        ) as response:
            assert response.status == 200
            assert json.load(response)["ready"] is True
        with urllib.request.urlopen(
            "http://web:8000/runtime", timeout=3
        ) as response:
            data = json.load(response)
            assert "container_arch" in data
        print("CPU_SMOKE_PASS", data["container_os"], data["container_arch"])
    depends_on:
      web:
        condition: service_healthy
    networks:
      - web_net

  gpu_probe:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    profiles: ["gpu"]
    environment:
      NVIDIA_DRIVER_CAPABILITIES: "compute,utility"
    command: ["sh", "-ec", "command -v nvidia-smi >/dev/null && nvidia-smi -L"]
    network_mode: "none"

  serial_probe:
    image: alpine:3.20
    profiles: ["serial"]
    command:
      - sh
      - -ec
      - "test -c /dev/labserial && ls -l /dev/labserial && echo SERIAL_NODE_VISIBLE"
    network_mode: "none"

volumes:
  redis_data:

networks:
  web_net:
  backend_net:
    internal: true
```

**There are no `devices`, `gpus`, or `privileged` keys in default services.** GPU and serial are strictly **optional services**. They set `network_mode: "none"` because these diagnostics need no network access at runtime; Docker still needs to pull images from the registry **before** containers run. Neither probe needs the Docker socket mounted.

`gpu_probe` **has no GPU request in the base file**. To test for real, you must merge `overlays/gpu.yaml`; enabling the profile alone does not conjure a GPU.

### 6.5. `overlays/gpu.yaml` — Conditional GPU Request

```yaml
services:
  gpu_probe:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

This override is strictly for **Docker Engines with an NVIDIA GPU and a supported runtime**. Do not include it in default `docker compose up -d` on a GPU-less laptop. Because `gpu_probe` belongs to profile `gpu`, merging the override without enabling the profile still keeps the probe out of default startup.

The example requests **one** GPU; it does not automatically prove that one GPU is dedicated exclusively to this job or has enough free VRAM. On multi-GPU hosts needing strict isolation, investigate MIG, drivers, hardware scheduling, and runtime policies specifically.

### 6.6. `overlays/linux-serial.yaml` — Optional Device Node

```yaml
services:
  serial_probe:
    devices:
      - "${SERIAL_DEVICE_PATH:?SERIAL_DEVICE_PATH_is_required}:/dev/labserial:rwm"
```

This requires a **real device path on the Linux Docker Engine host**. `SERIAL_DEVICE_PATH` must be passed from the Compose CLI environment; it is not read from the container's `environment`.

For example, on a **Linux host having `/dev/ttyUSB0`**:

```bash
SERIAL_DEVICE_PATH=/dev/ttyUSB0 docker compose \
  --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/linux-serial.yaml \
  --profile serial config --quiet
```

`config --quiet` only checks the model and interpolation; **it does not check whether the device node exists**. Only after verifying the right host and authorization to access the device should you run the probe in the following section. PowerShell uses different environment-variable syntax than Bash.

**Security note:** `rwm` grants broad device cgroup permissions, not a read-only device guarantee. The lab only runs `test -c` and `ls -l` without reading/writing device data; production should define least-privilege permissions and device boundaries per app requirements.

## 7. Exercise A — CPU Baseline (No GPU/USB Required)

At the `platform-device-lab` root, on a Docker Engine running Linux containers:

```bash
docker compose version
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  config --quiet
```

If the daemon reports Windows containers mode, **stop the Linux lab** and switch to a supported Linux containers backend or use an appropriate Linux host. Do not swap Linux images for Windows images expecting the Python/Redis commands above to stay identical.

Start the core services:

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  up -d

docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  ps --all
```

Expected result: only `cache` and `web` are running; `smoke`, `gpu_probe`, and `serial_probe` are not started by default. Redis may take a few seconds to become healthy.

Check from the Docker host:

```bash
curl -i http://127.0.0.1:8093/health
curl -i http://127.0.0.1:8093/runtime
curl -i http://127.0.0.1:8093/counter
```

Example `/runtime` response inside a Linux container may look like:

```json
{
  "app_rev": "cpu-baseline",
  "container_os": "Linux",
  "container_arch": "x86_64",
  "python_version": "3.12.x",
  "has_dev_dri": false,
  "has_nvidia0": false
}
```

This is **illustrative output**, not promised values: on an Apple Silicon Linux VM, `container_arch` can be `aarch64`; on other images, paths/drivers and versions can vary. For a web service **not requiring a GPU**, `has_dev_dri=false` and `has_nvidia0=false` are not errors.

### 7.1. Test from Inside a Container Instead of the Host Port

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  --profile test run --rm smoke
```

Expected output contains `CPU_SMOKE_PASS Linux ...` when healthcheck and API succeed. `smoke` connects via `web:8000` on `web_net`; it does not need to know host port 8093.

This is the **mandatory test path** for every runner supporting Linux containers. It does not evaluate GPUs. If a CI runner has no GPU, the CPU baseline must still run; the GPU test should record a **justified skip** rather than trying to start a service missing its hardware.

### 7.2. Redis Data Is Independent of GPU Capabilities

Hit `/counter` a few times, then check the key in Redis:

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  exec cache redis-cli GET lab:counter
```

Named volume `redis_data` preserves data across normal recreates/downs. Toggling a GPU/serial profile is never a reason to run `docker compose down --volumes`. Hardware compatibility and data recovery are **two independent risk domains**.

## 8. Exercise B — Conditional GPU Probe

**Perform only on a Docker Engine that genuinely has an available NVIDIA GPU**. Skip this section on Macs, CPU-only runners, or machines without hardware access permissions.

### 8.1. GPU Preflight on the Right Host

Verify in order:

1. Confirm `docker context show` targets the Docker Engine with the GPU.
2. Check that the host/VM recognizes the GPU and driver using a vendor tool like `nvidia-smi` **in the environment physically holding the GPU**.
3. Verify the matching NVIDIA Container Toolkit/runtime is configured with Docker Engine.
4. Verify the architecture of image tag `nvidia/cuda:12.4.1-base-ubuntu22.04` fits and the registry serves it. This tag is a **version example**, not guaranteed to exist forever or match every driver when you practice.
5. Check `docker compose version` and `docker compose config --quiet` with the GPU override.
6. Run the GPU probe and read **output from inside the container**, not only from the host.

If drivers need installing or the host needs rebooting, that is a **separate infrastructure admin operation** requiring approval/rollback, not an ad-hoc lab step. This guide does not ask you to alter drivers/daemon settings or disable security on shared machines.

### 8.2. Validate YAML and Run Once

```bash
docker compose --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/gpu.yaml \
  --profile gpu config --quiet

docker compose --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/gpu.yaml \
  --profile gpu run --rm gpu_probe
```

On a supported NVIDIA host/runtime, the container calls `nvidia-smi -L` and lists GPUs or MIG devices depending on the system. This is a **simple hardware smoke test**; it does not verify ML model correctness, CUDA throughput, or large VRAM allocation.

If the command fails:

- `could not select device driver ... with capabilities: [[gpu]]`: daemon/runtime lacks the driver handling the GPU request; not a missing `ports` issue.
- `nvidia-smi: not found`: driver binary/utility was not injected or image/runtime lacks it; check `NVIDIA_DRIVER_CAPABILITIES`, image, and toolkit.
- `Failed to initialize NVML`: incompatible driver/runtime/permissions or GPU visibility.
- `no matching manifest`: image tag/architecture lacks a compatible variant.
- `CUDA driver version is insufficient` or framework errors: evaluate driver compatibility against CUDA/container image.

**Never fix these by enabling `privileged: true` or mounting all of `/dev`.** Investigate layer by layer: host driver → toolkit/runtime → Compose device request → image architecture → user permissions → framework.

### 8.3. Verify the GPU Request on a Running Container

For a **long-lived GPU service** (unlike `run --rm`, which already exited), you can get the container ID via Compose and inspect `HostConfig.DeviceRequests`:

```bash
# Example strictly for a RUNNING GPU service;
# do not run after gpu_probe with --rm has already been removed.
CID="$(docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml -f overlays/gpu.yaml \
  --profile gpu ps -q gpu_probe)"

if [ -n "$CID" ]; then
  docker inspect --format '{{json .HostConfig.DeviceRequests}}' "$CID"
fi
```

When a `run --rm` probe exits, no container remains to inspect — that is normal. **`DeviceRequests` in inspect is evidence of runtime configuration**, yet an actual in-container test remains essential to verify GPU operation.

Do not treat CPU/memory `docker stats` as a measure of GPU usage or VRAM. For real workloads, use vendor/driver monitoring tools and metric exporters approved by your organization.

### 8.4. When GPUs Are Unsupported

The baseline path still runs without enabling `gpu`. An appropriate report looks like:

```text
CPU_SMOKE=PASS
GPU_PROBE=SKIPPED_UNSUPPORTED
REASON=No supported NVIDIA GPU/runtime on this Docker Engine
```

**Never record GPU_PASS** just because `config --quiet` succeeded. For a product **requiring a GPU**, missing hardware must be **FAILED/BLOCKED** before release, rather than silently falling back to CPU and breaking latency/SLAs. PASS/SKIP/FAIL rules must be agreed upon per application requirements.

## 9. Exercise C — Conditional Linux Serial Device

Serial devices can be sensor ports, industrial equipment, USB-to-UART bridges, or test adapters. Because they can drive physical hardware, **the lab checks only whether the device node exists**, without reading/writing or sending commands to the device.

### 9.1. Host-Side Check

On an authorized Linux Docker Engine host:

```bash
ls -l /dev/ttyUSB0
```

If this device does not exist, do not create an empty dummy file to fake it and do not force `serial_probe` to run. You may pick another device **confirmed by the administrator** and pass it via `SERIAL_DEVICE_PATH`.

Also check:

- Was the device created by a host driver?
- Is the path stable across replugs/reboots? Is there a suitable `/dev/serial/by-id` symlink?
- Does the user/container process need a group like `dialout` or different permissions?
- Is host/VM driver/udev/USB passthrough configured?
- Is another application already using the device or talking to the hardware?

**Never `chmod 666` arbitrary devices or grant privileged mode on a shared host** just to bypass a permission error. If a service needs real read/write access, configure group membership/ACLs/udev and narrow device scoping.

### 9.2. Run the Probe Without Reading/Writing Device Data

On a **Bash Linux host** having `/dev/ttyUSB0`:

```bash
SERIAL_DEVICE_PATH=/dev/ttyUSB0 docker compose \
  --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/linux-serial.yaml \
  --profile serial config --quiet

SERIAL_DEVICE_PATH=/dev/ttyUSB0 docker compose \
  --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/linux-serial.yaml \
  --profile serial run --rm serial_probe
```

If the mapping is valid and the device node exists, the probe prints `SERIAL_NODE_VISIBLE`. This only proves the container sees a **character device node**, **not that the device works or the process can speak its protocol**.

`/dev/ttyUSB0` may shift or be absent on Docker Desktop WSL2/macOS. Never pass Windows paths like `COM3` as if they were `/dev/ttyUSB0`; Windows serial ports and Linux character devices belong to different operating systems. On Windows/WSL2, if a supported passthrough mechanism exists, verify the device inside the Linux backend **after host configuration**, not only in Device Manager.

### 9.3. Common Serial Errors

| Symptom | Possible meaning | Remediation |
|---|---|---|
| `SERIAL_DEVICE_PATH_is_required` | Missing CLI interpolation variable. | Supply an authorized path; do not set it in service `environment` expecting the CLI to read it back. |
| `no such file or directory` for `/dev/ttyUSB0` | Device node absent on daemon host. | Check Docker context, drivers, and passthrough. |
| `permission denied` | Cgroup, UNIX ownership/group, rootless/user namespace, or security policy. | Inspect specific permissions; do not enable privileged blindly. |
| `SERIAL_NODE_VISIBLE` yet app fails to communicate | Probe checks only node presence, not baud/protocol/driver/hardware state. | Run non-destructive app test per vendor runbook. |
| Mapping fails for laptop remote context | Device is on laptop while Engine is on another host. | Move workload to host holding the device or deploy a suitable remote gateway. |
| Device changes ID after replug | Kernel/udev enumeration shifted. | Use host-supported persistent IDs/names and verify before every deploy. |

## 10. Designing Portability with Profiles and Overrides, Not Broad Privileges

A large Compose file can hold many definitions, yet **should not enable all hardware features by default**. Split it as:

```text
compose.yaml                   # Web + cache + healthcheck + volume; CPU baseline
overlays/gpu.yaml              # Only gpu_probe's GPU request
overlays/linux-serial.yaml     # Only serial_probe's Linux device mapping
env/local.env                  # Non-secret values for CLI
```

Use profiles to choose **which services run** and overrides to describe **additional hardware configs**. Profiles are **not firewalls**, do not verify GPUs, and do not install drivers. Override files **are not applied automatically** if you forget `-f`.

| Goal | Usage | What must not be inferred |
|---|---|---|
| Run basic app | `-f compose.yaml up -d` | Host has a GPU. |
| Run CPU smoke | `--profile test run --rm smoke` | All GPU backends were tested. |
| Run NVIDIA GPU probe | `-f compose.yaml -f overlays/gpu.yaml --profile gpu run --rm gpu_probe` | GPU is exclusively dedicated / production framework tested. |
| Run Linux serial probe | `SERIAL_DEVICE_PATH=... -f ...linux-serial.yaml --profile serial run --rm serial_probe` | Device protocol can be controlled safely. |
| Run on CPU-only CI | Only baseline/tests without GPU/serial | GPU job PASSED. |
| Run on hardware runner | Use vendor/host-specific override, verify runtime | Every other OS/hypervisor has identical support. |

**Never make core services depend on services that appear only under optional profiles.** In the lab, `web` does not depend on `gpu_probe` or `serial_probe`. If a product requires a GPU, design an explicit hardware admission/health check that fails clearly when missing rather than leaving the core app in a confusing state.

## 11. Other Features That Are Also Platform-Dependent

GPU/USB are obvious examples, yet many other areas also vary:

| Compose/runtime feature | Points to watch |
|---|---|
| `devices`, `device_cgroup_rules` | Depend on Linux runtime device nodes, cgroups, and permissions; never apply `/dev` paths to Windows containers. |
| `cap_add`, `cap_drop`, `privileged` | Primarily tied to Linux capabilities/security model; support varies by Engine/OS. Never use privileged as a generic fix. |
| `user`, `group_add`, `userns_mode` | UID/GID, rootless, file sharing, remapping, and device groups differ across host/VM. |
| `sysctls` and cgroup parameters | Only certain sysctls are namespaced/allowed; rootless/VM/security policies can block them. |
| `shm_size`, `ulimits`, `pids_limit` | Enforcement varies by kernel, VM memory, cgroups, and OS/container mode. |
| `network_mode: host` | Semantics and support differ between native Linux and Docker Desktop/Windows; affects port publishing and isolation. |
| Source code bind mounts | Case sensitivity, permissions, symlinks/file watching, and performance differ between native Linux, macOS shared filesystems, and WSL2. |
| Named volumes | Managed by Docker Engine; physical storage location differs between Linux host and Docker Desktop VM. |
| File-backed `configs`/`secrets` | On local Compose, mount/permission traits differ from Swarm/Kubernetes; host source files still need protection. |
| `platform: linux/amd64` | Selects image architecture; emulation can be slow and creates no new drivers/hardware. |
| `deploy.resources` | Some fields work in local Compose, others require a different scheduler/backend. Neither claim "all ignored" nor "all supported." |
| `init`/signals, PID 1 | Signals, init process, and graceful shutdown depend on process/runtime; observe empirically rather than trusting YAML alone. |

### Bind Mounts and File Watching

A hot-reload app on native Linux may observe file events differently from when source sits on Windows filesystems shared into WSL2 or macOS directories via Docker Desktop. Do not blame the container image just because a code watcher misses events; inspect **source location, file-sharing backend, permissions, case sensitivity, and watcher mode**.

For CI and releases, packaging code into the image and using named volumes where appropriate reduces laptop path differences. Yet when mounting hardware devices, **an immutable image still cannot fix missing drivers**.

## 12. Security and Device Scope Control

Access to `/dev/nvidia*`, `/dev/dri`, `/dev/video*`, `/dev/kvm`, `/dev/ttyUSB*`, or other devices is not merely "making the app faster." Some devices expose sensor/camera/microphone feeds, interact with infrastructure, or actuate physical hardware.

**Least-privilege principles:**

1. Map only the **specific device** the application is authorized to use.
2. Avoid `privileged: true`, `pid: host`, `network_mode: host`, and mounting the Docker socket unless evaluated and approved.
3. Never mount all of `/dev` just because a single node was missing.
4. Use appropriate `user`/group ACLs and consider host SELinux/AppArmor/seccomp profiles.
5. Separate sensitive-data workers from unnecessary toolboxes/diagnostics.
6. Never use rootless/VM limitations as an excuse to disable auditing or firewalls.
7. Never pass production secrets to a GPU diagnostic container just to run `nvidia-smi`.
8. Document who has device access, on which hardware host, for what purpose, and for how long.
9. With industrial equipment, run only **non-state-mutating tests** without physical safety procedures.
10. Re-check host device policies after upgrading drivers, Docker Engine, or switching runtimes.

**Especially regarding the Docker socket:** mounting `/var/run/docker.sock:ro` **does not make the Docker API read-only**. Socket access can enable spawning containers and broad host access; the lab's GPU/serial probes need no socket.

### Networking Does Not Replace Device Permissions

A service with `network_mode: "none"` can still interact with a mapped device. Conversely, a service blocked from devices might still call another service's GPU API over the network if such an endpoint exists. **Hardware boundaries and network boundaries are independent.**

## 13. Observing Runtime at the Right Layer to Diagnose

```mermaid
flowchart TD
    A["Hardware service fails to run or misbehaves"] --> B{"Right Docker context/daemon?"}
    B -->|"No"| C["Select right context/host"]
    B -->|"Yes"| D{"Compatible Engine OS/arch and image?"}
    D -->|"No"| E["Inspect image manifest/platform"]
    D -->|"Yes"| F{"Host/VM sees GPU/device + driver?"}
    F -->|"No"| G["Fix infra per runbook; do not enable privileged"]
    F -->|"Yes"| H{"Does Compose model have GPU request/devices?"}
    H -->|"No"| I["Check -f, --profile, path vars, CLI version"]
    H -->|"Yes"| J{"Did runtime grant node/driver/permission?"}
    J -->|"No"| K["Toolkits, cgroups, user/group, rootless/VM"]
    J -->|"Yes"| L["Run real vendor/app smoke test"]
    L --> M["Record PASS/FAIL/SKIP accurately"]
```

### Useful Status-Reading Commands

```bash
docker context show
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  config --quiet
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  ps --all
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  logs --tail=80 web cache
```

For GPU services, swap the file pair to `-f compose.yaml -f overlays/gpu.yaml` and profile `gpu` when validating the model. For serial, pass the host's exact `SERIAL_DEVICE_PATH` and merge the serial overlay.

Platform-specific vendor tools may include `nvidia-smi`, ROCm/Intel utilities, `ls -l /dev/...`, driver status, and GPU memory/compute metrics. **Never substitute looking at a GPU icon in the Docker Desktop UI for a runtime test**.

### `config` PASS Does Not Prove Runtime PASS

For example, `docker compose config --quiet` for a GPU service can pass even when the active daemon is **CPU-only**. Conversely, a container image running on CPU still succeeds without a GPU request. Only when the GPU workload/probe actually runs inside the container can you report GPU smoke PASS; test real app workloads on the right framework to evaluate deeper behavior.

### `HostConfig` and Levels of Evidence

| Evidence | What it proves | What it does not prove |
|---|---|---|
| `docker compose config` includes `devices` or GPU request | Compose parsed and merged the desired configuration. | Kernel/driver/hardware work. |
| Container's `HostConfig.Devices` or `HostConfig.DeviceRequests` | Daemon received the device mapping/request at creation. | App code can use it and permissions/framework match. |
| `ls -l /dev/labserial` inside container | Device node exists with metadata. | Physical/protocol communication succeeds. |
| `nvidia-smi -L` inside container | Driver utility sees the exposed GPU. | ML inference/training meets SLA, VRAM, or isolation. |
| CUDA/ROCm/Intel framework self-test | Framework can execute a specific operation. | Every workload under load and every card succeeds. |
| `docker stats` | Container CPU/memory/I/O at sampling instant. | Full GPU utilization/VRAM or hardware correctness. |

## 14. CI/CD: Broad CPU Tests, Conditional Hardware Tests, and Clear Reporting

A pipeline can be split into:

- **Baseline job** on standard CPU Linux Engine: parse Compose, start web+Redis, run smoke, verify network/volumes, clean up.
- **GPU hardware job** on a runner with managed drivers/toolkit and GPU: parse GPU override, run GPU probe then GPU framework/workload tests, capture real exit code.
- **Serial/hardware-in-the-loop job** strictly on runners permitted to attach physical devices: map exact device, run non-destructive tests, audit.
- **Platform matrix** for `linux/amd64`, `linux/arm64`, and appropriate Desktop/Windows environments: verify images/paths/permissions on each target, **never pretending one CI runner represents all**.

### Example Gate Report

```text
linux_amd64_cpu_smoke=PASS
linux_arm64_cpu_smoke=PASS
nvidia_gpu_probe=SKIPPED_UNSUPPORTED
serial_linux_probe=SKIPPED_NO_DEVICE
release_policy=GPU_NOT_REQUIRED_FOR_THIS_VARIANT
```

This is an **illustrative record**, not an executed result. If an artifact requires a GPU, `GPU_NOT_REQUIRED...` must switch to the proper policy and GPU tests must not be skipped. **SKIP is not PASS**.

### Example Baseline CI Script with Cleanup

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="device-ci-${CI_JOB_ID}"

compose() {
  docker compose \
    --env-file ./env/local.env \
    -p "$PROJECT" \
    -f compose.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose --profile test ps --all || true
  compose --profile test logs --tail=100 --no-color web cache || true
  compose --profile test down || true
  exit "$result"
}
trap cleanup EXIT

compose config --quiet
compose up -d
compose --profile test run --rm smoke
echo "CPU_BASELINE_PASS"
```

Normalize `CI_JOB_ID` into a valid Compose project name string; never concatenate untrusted input directly into project names. This script is an **illustrative skeleton**: CI providers need teardown mechanisms if runners are killed, and logs must be scrubbed of sensitive information.

**Host port `8093` in the base file can collide when multiple jobs share an Engine**, even with distinct project names. In real pipelines, have a **CI override removing host ports from the base design**, assign a unique port per job, or run tests entirely inside the Docker network. In the lab, the fixed baseline port is for developer convenience; **do not run multiple projects concurrently on the same host port**.

### Dedicated GPU Path Does Not Run on CPU-Only Runners

A GPU job must be routed by the CI scheduler to an **authorized runner with hardware**. You can use the same `-f compose.yaml -f overlays/gpu.yaml --profile gpu run --rm gpu_probe` pattern, yet run a **real GPU framework integration test** if the product depends on GPUs. If a host lacks a GPU, report **BLOCKED/FAILED** per policy rather than "trying to add privileged."

Never pass registry tokens, private model weights, or sensitive datasets into a GPU diagnostic container just to check a device. Workload secrets must be scoped separately and never appear in public `docker compose config` output.

## 15. Issues When Switching Operating Systems or Architectures

### 15.1. From Linux x86-64 to Apple Silicon

Points to verify:

1. Does the image have `linux/arm64`? If not, is emulation compatible and fast enough?
2. Do Python native extensions, `pip` wheels, and CLI binaries inside the image support arm64?
3. How do source bind mounts traverse Docker Desktop file sharing? Any symlink/case/watch issues?
4. Is the GPU workload CUDA/NVIDIA-specific? Apple GPU/Metal does not equal a CUDA GPU inside a Linux VM.
5. Does host USB/serial pass through to the Docker Engine VM? Do not assume so.
6. Are VM resources (RAM/CPU/disk) sufficient for containers and image conversion?

**Never use `platform: linux/amd64` to work around a missing NVIDIA runtime on Mac.** It affects only image/container CPU architecture, not turning a Mac GPU into an NVIDIA card.

### 15.2. From Windows Desktop to Linux CI

Common differences:

- Windows paths/drive letters, WSL2 file sharing, and Linux host paths.
- Bind mount and secret file permissions/UID/GID.
- CRLF/LF line endings in `#!/bin/sh` or `#!/usr/bin/env bash` scripts.
- Case sensitivity of filenames.
- Linux `/dev` nodes exist only when the Linux backend sees the device.
- Compose CLI and Docker Engine versions can differ, changing `gpus` or `deploy` support.
- Docker Desktop VM resources differ from bare-metal Linux runners.

To reduce errors, CI should build/test images for the target architecture, avoid runtime dependencies on host filesystems, verify directly on Linux runners, and standardize environment variables.

### 15.3. Remote Context and Device on the Wrong Machine

When a developer runs `docker context use remote-host`, `/dev/ttyUSB0` on the **laptop** does not automatically become `/dev/ttyUSB0` on the **remote host**. Similarly, a CUDA GPU on a laptop does not help a job running on a remote CPU-only Engine.

Solutions are selecting the right host holding the device, using a properly designed remote device gateway/agent with auth/auditing, or moving the workload to a supported environment. **Never expose devices over the Internet as raw unprotected TCP.**

## 16. Summary Troubleshooting Table

| Symptom | Possible cause | Appropriate action |
|---|---|---|
| `docker compose config` passes yet GPU probe fails | Config is valid yet runtime lacks NVIDIA driver/toolkit or GPU. | Check context, host driver, toolkit, and container test. |
| `could not select device driver ... [[gpu]]` | Docker Engine cannot select a GPU driver for the request. | Provision toolkit/runtime on host; do not enable privileged. |
| `nvidia-smi` runs on host yet container misses it | GPU not exposed to runtime, driver injection, permissions, or incompatible image. | Inspect device requests, runtime, image, and toolkit. |
| `no matching manifest` or `exec format error` | Image architecture/OS mismatch or wrong-arch binary. | Check daemon OS/arch and image manifest; avoid unneeded emulation. |
| `gpus: all` reported unknown/unsupported | Compose CLI/backend does not support that field yet. | Check version; use tested backend-supported GPU reservation syntax. |
| GPU exists yet VRAM insufficient | GPU exposed yet lacks free memory or is shared. | Measure VRAM, concurrency, quota/partitioning; optimize workload. |
| `SERIAL_DEVICE_PATH_is_required` | Missing variable on Compose CLI. | Pass environment with valid path to both `config` and `run`. |
| `/dev/ttyUSB0` does not exist | Host/VM/remote Engine lacks node or driver/USB passthrough. | Check device on daemon host and passthrough policy. |
| `permission denied` on serial/GPU device | UNIX groups, cgroup, rootless, userns, or LSM policy. | Identify exact permission; avoid broad chmod/privileged. |
| `SERIAL_NODE_VISIBLE` yet sensor reads fail | Probe confirms only node presence; protocol/baud/driver/app wrong. | Run safe app/vendor test in authorized environment. |
| `/runtime` reports Linux on macOS | Container sits inside Linux VM. | Distinguish Engine/container OS from desktop host OS. |
| Docker Desktop WSL2 misses Windows COM port | COM ports are not automatically Linux device nodes. | Check backend-supported passthrough solutions. |
| GPU service works on laptop yet fails in CI | CPU-only CI runner or different driver/runtime. | Route GPU job to hardware runner; record SKIP/FAIL accurately. |
| `platform: linux/amd64` makes app slow | Running emulated on arm64 or native dependency mismatch. | Prefer multi-arch images and benchmark on real architecture. |
| `docker stats` shows no GPU usage | Stats is not full GPU telemetry. | Use vendor tools/exporters and workload metrics. |
| Redis data "lost" after switching project | Named volume is project-scoped, or volume was deleted. | Check project/volumes, back up data; do not run `down --volumes` blindly. |
| Docker socket mount grants broad host privileges | Daemon API allows powerful operations beyond device scope. | Remove socket/privileged; use least-privilege tools. |
| Parallel CI jobs collide on port 8093 | Project names do not namespace host ports. | Test inside network or allocate distinct host ports. |

### Suggested Troubleshooting Sequence

1. **Context:** Which Engine is Docker CLI talking to, local or remote?
2. **Backend:** Is Engine Linux/Windows containers, which architecture, rootless or VM?
3. **Hardware:** Does the real device exist on the daemon host with drivers?
4. **Image:** Is there a compatible OS/architecture and framework variant?
5. **Compose model:** Correct `-f` order, profile, environment, and device capability request?
6. **Runtime:** Did the container receive the device node/request and proper read/write permissions?
7. **Smoke:** Does the vendor/app probe actually access hardware successfully?
8. **Metrics:** Do real resources, driver errors, peak VRAM, and latency meet thresholds?
9. **Security:** Were privileged, Docker socket, full `/dev`, or unnecessary secrets accidentally added?
10. **Outcome:** Record PASS, FAIL, BLOCKED, or SKIPPED with clear reasons and supported conditions.

## 17. Pre-Release Checklist for a Compose Stack with Hardware

| Item | Question | Passing condition |
|---|---|---|
| Host/Engine | Correct Docker context and Engine OS/arch? | Verified from target daemon, not just laptop. |
| Device inventory | Are GPU/serial/render nodes real? | Vendor tools and device paths checked on host/VM. |
| Driver/runtime | Do host driver/toolkit and Engine support device requests? | Container smoke test passes on target host. |
| Image | Multi-arch/OS, CUDA/ROCm/Intel version compatible? | Image/digest tested on target platform. |
| Compose syntax | `devices`/`gpus`/`deploy.resources.reservations.devices` supported? | `config --quiet` passes and runtime receives request. |
| GPU selection | Valid count, device_ids, capabilities? | No conflicting count and IDs; right target device. |
| Files/paths | Linux `/dev` path, bind mounts, and permissions correct? | No CLI-machine paths used when Engine is remote. |
| Privileges | Any privileged / full `/dev` / Docker socket? | Off by default; only needed devices and permissions. |
| Profiles | Do hardware services auto-start on CPU-only hosts? | No; selected only on supporting environments. |
| CPU fallback | Does the app handle missing GPU properly? | Real fallback or policy-compliant fail-fast. |
| Health/readiness | Does the app verify critical devices before accepting jobs? | Hardware gate not confused with container running. |
| CI matrix | Are CPU and hardware jobs separated? | SKIP/FAIL recorded accurately; hardware-required never bypassed. |
| Data | Are volumes/backups independent of toggling GPU profiles? | Data never deleted to fix hardware mappings. |
| Security/observability | Secrets, auditing, GPU metrics, and port exposure reviewed? | Verified privileges and measurable evidence. |

## 18. Practice Exercises and Self-Check Questions

**Exercise 1 — Four environment layers.** Distinguish the OS running Docker CLI, Docker Engine OS/architecture, image OS/architecture, and device/driver view inside the container. Why does `uname -a` inside a Linux container not prove the desktop host is native Linux?

**Exercise 2 — Docker context.** You have a GPU on your laptop, yet `docker context show` points to a remote CPU-only Engine. Can the GPU probe automatically use your laptop's GPU? Which machine should you inspect?

**Exercise 3 — CPU baseline check.** Start web + Redis without enabling GPU/serial profiles, and run `--profile test run --rm smoke`. What does PASS prove and what does it not prove?

**Exercise 4 — GPU capability.** Write GPU reservation YAML with `driver: nvidia`, `count: 1`, and `capabilities: [gpu]`. Why shouldn't `count` and `device_ids` be used together?

**Exercise 5 — `gpus` and `deploy`.** Compare `gpus: all` and `deploy.resources.reservations.devices`. Why check Compose CLI and runtime rather than assuming every valid YAML executes?

**Exercise 6 — Missing GPU runtime.** `nvidia-smi` runs on the host yet the container reports no GPU driver found. Establish an inspection sequence across toolkit, daemon, device request, image, and permissions; why is `privileged` not a default fix?

**Exercise 7 — GPU sharing.** A service requests `count: 1`. Can you conclude the GPU is exclusively reserved and VRAM can never contend? What else must you check regarding drivers, MIG/scheduling, and workloads?

**Exercise 8 — Apple Silicon.** An image with only `linux/amd64` runs slowly on Apple Silicon. Does `platform: linux/amd64` solve CUDA GPU needs? Why?

**Exercise 9 — WSL2 device.** A sensor appears as `COM3` on Windows. Can you directly write `devices: ["COM3:/dev/ttyUSB0"]` for a Linux container? What passthrough verification steps are needed?

**Exercise 10 — Serial permissions.** `serial_probe` sees `/dev/labserial` yet the app cannot read it. Why is having the node alone insufficient? How should cgroups, UNIX groups, rootless, and protocols be examined?

**Exercise 11 — Stable device paths.** `/dev/ttyUSB0` yesterday became `/dev/ttyUSB1` after a reboot. Propose how to identify the right device per host policy and explain why hard-coding names across unreviewed files fails.

**Exercise 12 — AMD/Intel.** Why isn't `driver: nvidia` universal for AMD/Intel GPUs? When are `/dev/kfd` or `/dev/dri/renderD*` and dedicated drivers/frameworks needed?

**Exercise 13 — Rootless.** The CPU web service runs fine on rootless Docker, yet `devices` is denied. Why aren't those two results contradictory? Which capability/security layers should you inspect?

**Exercise 14 — Platform matrix.** Design a CI matrix across Linux x86-64, arm64, Windows WSL2, and GPU runners. Which tests are mandatory and which may SKIP? When a product requires a GPU, can SKIP count as PASS?

**Exercise 15 — Ports and devices.** Why do serial/GPU probes not need published host ports? Does `network_mode: none` automatically restrict access to mapped devices?

**Exercise 16 — Persistent data.** Increment Redis `/counter` in the CPU baseline, then run the GPU probe. Should the data be reset? Why avoid `down --volumes` when fixing GPU errors?

**Exercise 17 — Security.** An operator suggests mounting `/dev:/dev`, the Docker socket, and enabling `privileged: true` to "support all devices." Evaluate the risks and write a least-privilege alternative.

**Exercise 18 — Observability.** Compare `docker stats`, `HostConfig.DeviceRequests`, `nvidia-smi -L`, and a CUDA benchmark. Which layer of GPU capability does each verify?

**Exercise 19 — Physical device safety.** Why does the serial lab use only `test -c` and `ls -l` instead of sending commands to sensors/industrial hardware? What procedure is needed before testing real functions?

**Exercise 20 — Running on Desktop.** For macOS, Windows Docker Desktop, and native Linux, list the specific factors to verify around file sharing, drivers, VMs, permissions, and image architecture.

**Exercise 21 — Fallback architecture.** An ML worker has CPU and GPU paths. How do you choose profiles/overrides by host while ensuring the algorithm truly falls back or fails fast? Why are profiles alone insufficient?

**Exercise 22 — Release checklist.** Write a runbook spanning `docker context show`, `docker info`, device checks, `config --quiet`, GPU/serial smoke, app integration tests, recording PASS/SKIP/FAIL, and scoped project cleanup.

### Controlled Lab Cleanup

From the `platform-device-lab` root, using the same project name and input files used for the baseline:

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  --profile test down
```

GPU/serial probes run with `run --rm` were already removed upon exit. If you used `up` with hardware profiles and overrides, stop/remove those services using the exact `-f` set and project before teardown. Default `down` stops/removes project containers/networks while **preserving named volume `redis_data`**.

Never run `down --volumes` just to "clean up GPU errors." If removing test data, verify the exact project/volume and retention rights before acting. Device nodes and drivers live on the host/VM and **are not installed/uninstalled by `docker compose down`** — they belong to a separate infrastructure lifecycle.

## 19. Takeaways

- **Distinguish CLI machine, Docker Engine/VM, image OS/architecture, and device runtime.** Paths or GPUs on your laptop do not automatically exist on a remote Docker Engine.
- **`devices` targets specific device nodes; GPU requests use `deploy.resources.reservations.devices` or `gpus` per backend support.** Never apply NVIDIA syntax by default to AMD/Intel/Apple GPUs.
- **Valid Compose config does not prove hardware works.** Inspect host drivers/toolkits, runtime, permissions, and run an in-container smoke test.
- **Profiles and overrides separate optional hardware from the CPU baseline**, yet never create GPUs, install drivers, or turn an app into CPU fallback on their own.
- **Windows WSL2, Docker Desktop macOS, Linux rootless, and remote Engines differ** in `/dev`, GPUs, file sharing, OS/architecture, and cgroups. Evaluate the actual target machine.
- **Never use privileged, full `/dev`, or the Docker socket as shortcuts** around device errors. Grant least privilege, maintain auditing, and avoid touching physical hardware without permission.
- **Do not treat `SKIPPED_UNSUPPORTED` as hardware PASS.** Separate CPU jobs from GPU/serial jobs, and require hardware runners for mandatory features.
- **Redis/DB data and hardware devices have two independent lifecycles.** Named volumes are not drivers and do not need deleting when changing hardware mappings; data backup and restore still require dedicated procedures.
