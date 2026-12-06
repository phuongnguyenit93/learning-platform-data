# Lab Diagnosing Port, DNS, Permission, and Entrypoint Failures from Operational Evidence

## Context and Objectives

A container can be created successfully yet still fail to serve requests. Clients might fail to connect through a host port; a container might fail to resolve another service's hostname; a process might be denied read access to a mounted file; or the runtime might fail to launch the executable declared as the entrypoint.

These symptoms are easily lumped into a generic claim like "the container isn't running." An effective approach classifies failures by layer and gathers evidence before changing configuration:

- **Ports and listeners:** check which address/port the application listens on, how the container port is published to the host, and where the client is connecting from.
- **DNS and networking:** check whether hostnames resolve inside the proper network namespace and whether containers share a network and route.
- **Permissions:** compare the process's user/UID/GID against the owner, group, mode, and mount options of files or volumes.
- **Entrypoint and command:** verify image config, executable path, shebang, execute permissions, binary architecture, and exit code.
- **Runtime evidence:** use `inspect`, `logs`, `events`, process state, and health status to pinpoint which stage failed.

This lesson belongs to the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. Learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles.

After completing this lesson, learners will be able to:

- Classify port, DNS, permission, and entrypoint failures from symptoms.
- Collect status, configuration, and logs using the Docker CLI.
- Distinguish host ports from container ports and listener addresses.
- Identify DNS failures caused by wrong service names or network membership.
- Inspect routes, resolvers, and TCP connectivity.
- Compare UID/GID, file ownership, modes, and mounts.
- Read `Entrypoint`/`Cmd` and determine why a process fails to start.
- Use a controlled test to confirm or refute a hypothesis.
- Fix the exact configuration layer and re-run verification checks.
- Record before/after evidence and safely clean up lab resources.

## Investigation Principle: Symptom, Evidence, Hypothesis, and Test

Do not begin by changing multiple parameters at once. For each failure, follow this sequence:

1. **Record the symptom:** error message, timestamp, client, container, and recent action.
2. **Gather evidence:** `inspect`, `logs`, `events`, listeners, DNS responses, mounts, and permissions.
3. **Form a hypothesis:** state a concrete cause that explains the observed evidence.
4. **Pick a discriminating test:** make a minimal query or change to confirm or refute the hypothesis.
5. **Fix the root cause:** alter only the relevant port, network, ownership, or command setting.
6. **Re-verify:** run the same check and confirm the expected behavior.
7. **Save results:** record before/after configuration and evidence with secrets removed.

For instance, `connection refused` does not automatically imply a DNS failure. If the hostname already resolves to an IP yet no listener exists on that port, changing DNS settings will not solve it. Similarly, `Permission denied` usually calls for checking UID/GID and mount policies before trying to run the container as `root`.

## Preparing the Lab and Resource Scope

### Requirements

A working Docker Engine or Docker Desktop installation, permissions to create containers/networks/volumes, and a terminal with the Docker CLI are required. The lab uses common images:

- `nginx:alpine` to run an HTTP server.
- `alpine:3.21` as a client and permission-testing environment.
- `nicolaka/netshoot` as a toolbox providing `ss`, `dig`, `nc`, and networking utilities.

If the environment blocks pulling `netshoot`, use an organization-approved toolbox with equivalent utilities. You do not need to install debugging tools into application images.

### Lab Resource Names

The following names are reserved for this lab:

| Type | Name |
|---|---|
| Network | `lab-app`, `lab-data` |
| Web container (wrong port) | `web-port-bad` |
| Web container (right port) | `web-port-ok` |
| DNS backend | `backend` |
| DNS client | `client` |
| Permission volume | `perm-lab` |
| Volume test file | `/data/report.txt` |
| Broken entrypoint image | `lab/entrypoint-bad` |
| Working entrypoint image | `lab/entrypoint-ok` |

Before starting, verify these names are not already in use by other resources:

    docker ps -a
    docker network ls
    docker volume ls
    docker image ls

If any name collides, pick different names for the entire lab. Never remove resources with unknown owners.

## Part A: Diagnosing Port and Listener Failures

### Scenario

Nginx listens on TCP port 80 inside the container by default. The operator publishes host port 18081 to container port 8080. The container is `Running`, yet a client calling `http://127.0.0.1:18081` receives no response.

### Step 1: Create a Container with Wrong Mapping

    docker run -d \
      --name web-port-bad \
      -p 127.0.0.1:18081:8080 \
      nginx:alpine

Mapping structure:

    host-address:host-port:container-port

In this command:
- Host bind address: `127.0.0.1`.
- Host port: `18081`.
- Container port: `8080`.
- Nginx default listen port: `80`.

Docker does not automatically reconfigure the application's port from 80 to 8080. The current mapping forwards traffic to port 8080 inside the container, where Nginx is not listening.

### Step 2: Gather Runtime Evidence

Check status:

    docker ps -a --filter name=web-port-bad
    docker inspect web-port-bad

Check port mapping:

    docker port web-port-bad
    docker inspect --format '{{json .HostConfig.PortBindings}}' web-port-bad

Check logs:

    docker logs --tail 100 web-port-bad

Nginx may start normally with error-free logs. That matches the hypothesis that the application is running while the mapping is wrong.

### Step 3: Inspect Listeners in the Network Namespace

Use the toolbox sharing the container's network namespace:

    docker run --rm \
      --network container:web-port-bad \
      nicolaka/netshoot \
      ss -lnt

Expected output shows Nginx listening on port 80, not 8080. You can also verify Nginx's config:

    docker exec web-port-bad nginx -T

Here `docker exec` invokes the `nginx` executable directly without requiring a shell inside the container.

Without `netshoot`, you can test by running a client on the same network or using host tools entering the network namespace. Do not infer active ports solely from `EXPOSE` in the image; `EXPOSE` is metadata and does not prove a process is listening.

### Step 4: Test Connectivity and Identify the Failure Layer

From the host:

    curl -v http://127.0.0.1:18081/

From the toolbox:

    docker run --rm \
      --network container:web-port-bad \
      nicolaka/netshoot \
      nc -vz 127.0.0.1 80

The second test confirms an internal listener on port 80. When internal connectivity works yet host mapping fails to reach that port, inspect the port binding.

### Step 5: Fix the Mapping

Stop and remove the misconfigured lab container:

    docker rm -f web-port-bad

Recreate with host port 18081 mapped to container port 80:

    docker run -d \
      --name web-port-ok \
      -p 127.0.0.1:18081:80 \
      nginx:alpine

Verify:

    docker port web-port-ok
    curl -i http://127.0.0.1:18081/

An HTTP response from Nginx confirms the path from host port to container listener works.

### Distinguishing Port Cases

| Symptom | Evidence to Inspect | Possible Cause |
|---|---|---|
| Host gets `connection refused` | Port bindings and internal listeners | Mapping targets a port with no listener, or process stopped |
| Host times out | Routes, firewalls, bind addresses, and policies | Packets dropped or route broken |
| Another container gets refused calling service | Service listener address/port | App binds only to loopback or wrong container port |
| Host reaches app but another container cannot | Network membership and DNS | Services not on shared network or client uses wrong hostname |
| Port unreachable from other machines | Host bind address | Port published only on `127.0.0.1` |
| `docker port` produces no output | `HostConfig.PortBindings` | Container publishes no ports or flag misconfigured |

You do not need to publish ports for two containers on the same user-defined network to communicate. Container-to-container traffic typically uses service/container names and container ports.

## Part B: Diagnosing DNS Failures Across Separate Networks

### Scenario

The `backend` container runs on network `lab-data`. The `client` runs on network `lab-app` and queries hostname `backend`. Docker's embedded DNS does not register service names in networks the client has not joined.

### Step 1: Create Two Networks

    docker network create lab-app
    docker network create lab-data

Check:

    docker network ls

A user-defined bridge network provides embedded DNS for containers participating in that same network. Two independent networks maintain separate DNS scopes.

### Step 2: Run the Backend

    docker run -d \
      --name backend \
      --network lab-data \
      nginx:alpine

Check network membership:

    docker network inspect lab-data
    docker inspect --format '{{json .NetworkSettings.Networks}}' backend

Confirm `backend` belongs only to `lab-data`.

### Step 3: Run the Client on a Different Network

    docker run -d \
      --name client \
      --network lab-app \
      alpine:3.21 \
      sleep 3600

Try resolving the hostname:

    docker exec client nslookup backend

Failure to resolve is evidence that `client` cannot see the name `backend` in the DNS of its current network. Do not change public DNS servers; the issue is network membership scope.

### Step 4: Inspect the Resolver and Networks

    docker exec client cat /etc/resolv.conf
    docker network inspect lab-app
    docker network inspect lab-data

On user-defined networks, Docker typically provides an embedded DNS resolver. Container names and network aliases resolve within the appropriate network scope.

If the hostname is misspelled, fix the name. If the hostname is right yet containers are on separate networks, update network membership according to allowed architecture.

### Step 5: Connect the Backend to the Shared Network

    docker network connect lab-app backend

Re-check:

    docker network inspect lab-app
    docker exec client nslookup backend

Test HTTP:

    docker exec client wget -qO- http://backend/

Default HTML from Nginx proves `client` resolves the name and connects to `backend` over the shared network.

### Step 6: Establish a Durable Fix

In real environments, declare networks explicitly in Compose or orchestrator configurations. Never rely on container IPs because IPs can change when containers are recreated.

When two services must communicate, attach them intentionally to a shared network. Do not attach every workload to one broad network just to fix DNS errors; network segmentation is part of your security boundary.

## Part C: Diagnosing Volume Permission Failures

### Scenario

An application running as UID `10001` needs to read `/data/report.txt` inside a named volume. The file is owned by `root` with mode `600`. The container running as UID `10001` receives `Permission denied`.

### Step 1: Create a Volume and File with Restricted Permissions

    docker volume create perm-lab

Create the file using a container running as `root`:

    docker run --rm \
      --user 0:0 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'printf "lab report data\n" > /data/report.txt && chown 0:0 /data/report.txt && chmod 600 /data/report.txt'

Check owner and mode with a container having standard utilities:

    docker run --rm \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      ls -ln /data

Expected output:
- Owner UID: `0`.
- Owner GID: `0`.
- Mode: `-rw-------`.

### Step 2: Run as the Application UID

    docker run --rm \
      --user 10001:10001 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'id; ls -ln /data; cat /data/report.txt'

`cat` will fail because UID `10001` is neither the owner, in an authorized group, nor granted `others` read access.

This is filesystem-level permission evidence. A container can be `Running` with a successfully mounted volume while the process still lacks permission to read its contents.

### Step 3: Gather Additional Evidence

Check configured user:

    docker inspect --format '{{.Config.User}}' CONTAINER_NAME

Check mounts:

    docker inspect --format '{{json .Mounts}}' CONTAINER_NAME

In a debug container, inspect UID/GID and mode:

    id
    ls -ln /data
    stat /data/report.txt

For a running container, you can call `id`, `ls`, or `stat` directly via `docker exec` if those executables exist in the image. If a distroless image lacks tools, use a toolbox or host-side inspection per allowed permissions.

Distinguish:
- Permissions on the file and parent directories.
- Owner/group by numeric UID/GID.
- Read/write/execute bits.
- Read-only mounts.
- User namespace mapping or rootless mode.
- SELinux/AppArmor labels and policies.
- ACLs or specialized filesystems.

Reading a file also depends on execute (`x`) permission on every parent directory. A file with mode `644` remains inaccessible if the process cannot traverse a parent directory.

### Step 4: Fix Permissions Following Least Privilege

In the lab, transfer ownership to the application UID/GID:

    docker run --rm \
      --user 0:0 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'chown 10001:10001 /data/report.txt && chmod 640 /data/report.txt'

Verify again:

    docker run --rm \
      --user 10001:10001 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'id; ls -ln /data; cat /data/report.txt'

This time UID `10001` is the owner and has read access. Mode `640` also permits group reads while denying `others`.

In production, permissions must align with the application's user and organizational policies. You can use an init container or volume preparation step to set ownership. Never use `chmod 777` to bypass errors; that grants broad access to all users and hides the root cause.

### Step 5: Check for Read-Only Mounts

Another case occurs when file permissions permit writing yet the volume is mounted read-only. Check:

    docker inspect --format '{{json .Mounts}}' CONTAINER_NAME

Look for `RW: false` or a `readonly` mount setting. If the application needs to write, adjust the mount mode as required; if data must stay read-only, keep `readonly` and configure the application not to write there.

## Part D: Diagnosing Entrypoint and Command Failures

### Scenario

An image declares `ENTRYPOINT` pointing to `/app/start.sh`, yet the file does not exist in the image. The container cannot launch its main process.

### Step 1: Create a Broken Dockerfile

Create `Dockerfile.bad`:

    FROM alpine:3.21
    ENTRYPOINT ["/app/start.sh"]

Build the image:

    docker build -f Dockerfile.bad -t lab/entrypoint-bad .

Run:

    docker run --name entry-bad lab/entrypoint-bad

The runtime will report that executable `/app/start.sh` was not found or an equivalent error. Depending on runtime and version, the container may appear in `created`/`exited` state; use `inspect` to verify actual state.

### Step 2: Read Image Config and Runtime Evidence

    docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' lab/entrypoint-bad
    docker ps -a --filter name=entry-bad
    docker inspect entry-bad
    docker logs entry-bad

Image config shows the requested command. Runtime state and error fields show whether failure happened during process creation or after startup. If container creation fails completely, `inspect`/`logs` may have no object to read; preserve the direct error message from `docker run`.

### Step 3: Distinguish Entrypoint Failure Modes

| Symptom | Common Cause | Evidence |
|---|---|---|
| `Executable file not found` | `Entrypoint`/`Cmd` points to a path missing from the image | Image config, filesystem listing |
| `Permission denied` on exec | File lacks execute bit or security policy blocks execution | `ls -l`, UID, mounts, and security policies |
| `no such file or directory` even though script exists | Missing shebang interpreter or CRLF corrupting interpreter path | `head`, `file`, trailing line-ending bytes, and interpreter |
| `exec format error` | Binary architecture or file format mismatch | `file`, ELF machine header, image platform |
| Process exits immediately with code 1/2 | Script ran but internal command/config failed | `docker logs`, exit code, and command |
| Process runs but service does not listen on port | Entrypoint started wrong mode or app bound wrong address | `ps`, `logs`, `ss -lntp` |

Do not lump missing executables, permission errors, and architecture mismatches into a single cause. Each requires its own check.

### Step 4: Fix the Dockerfile

Create `start.sh`:

    #!/bin/sh
    set -eu
    echo "entrypoint started"
    exec "$@"

Create `Dockerfile.good`:

    FROM alpine:3.21
    WORKDIR /app
    COPY start.sh /app/start.sh
    RUN chmod 755 /app/start.sh
    ENTRYPOINT ["/app/start.sh"]
    CMD ["sleep", "3600"]

Build and run:

    docker build -f Dockerfile.good -t lab/entrypoint-ok .
    docker run -d --name entry-ok lab/entrypoint-ok

Verify:

    docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' entry-ok
    docker logs entry-ok
    docker top entry-ok

The entrypoint script uses `exec` to replace the shell with the target process, ensuring stop signals reach the main process properly.

### Step 5: Check CRLF and Shebangs

Shell scripts typically require:
- A shebang pointing to an existing interpreter, e.g. `#!/bin/sh`.
- `LF` line endings in Linux environments.
- The execute bit if invoked directly.
- Matching architecture and binary format if the executable is a compiled binary.

If a file was created on Windows, `CRLF` can cause the kernel to search for an interpreter path ending with a carriage return character. Normalize line endings in source control or during the build stage. Do not work around this by invoking a different shell without understanding the cause.

### Step 6: Distinguish `ENTRYPOINT` and `CMD`

- `ENTRYPOINT` defines the container's main executable.
- `CMD` provides the default command or default arguments passed to `ENTRYPOINT`.
- When running `docker run IMAGE arg1`, arguments typically override `CMD` or append to `ENTRYPOINT` depending on declaration form.
- Use `--entrypoint` to intentionally override the executable when debugging.

Exec form:

    ENTRYPOINT ["/app/start.sh"]
    CMD ["serve"]

Shell form:

    ENTRYPOINT /app/start.sh

Shell form typically executes via a default shell and can affect signal forwarding and PID 1 behavior. For containerized applications, exec form is generally more predictable.

## Consolidated Four-Layer Troubleshooting Workflow

When faced with a container failing to serve traffic, gather evidence in order:

### 1. Confirm Status and Command

    docker ps -a
    docker inspect CONTAINER
    docker logs --tail 200 CONTAINER
    docker events --since 15m

Check whether the container was created, whether the process is running, its exit code, restarts, and error fields.

### 2. Check Entrypoint Before Checking Networking

If the process fails to start, ports and DNS are likely not the root cause. Inspect image config, executable path, user, shebang, file mode, and architecture.

### 3. If the Process Runs, Check Listeners

    docker port CONTAINER
    docker inspect --format '{{json .HostConfig.PortBindings}}' CONTAINER

Use `ss -lntp` inside the exact network namespace to verify listener address and port. Distinguish internal container ports from host ports.

### 4. Check DNS and Network Membership

    docker network ls
    docker network inspect NETWORK
    docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER

Test `getent hosts`, `nslookup`, or `dig` from the target container/network. If DNS succeeds, test TCP with `nc` or HTTP with `curl`.

### 5. Check Permissions When Errors Involve Files

    docker inspect --format '{{.Config.User}}' CONTAINER
    docker inspect --format '{{json .Mounts}}' CONTAINER

Compare UID/GID and mode using built-in tools or a toolbox. Also check parent directories, read-only mounts, and security policies.

### 6. Change One Cause at a Time

Do not change port, DNS, user, and entrypoint simultaneously. Change one variable and re-run the corresponding check. When the outcome changes, document the causal link between change and symptom.

## Symptom-to-Evidence Reference Matrix

| Observed Symptom | Layer to Inspect | Priority Evidence | Confirmation Test |
|---|---|---|---|
| Host cannot reach published port | Port mapping/listener | `docker port`, `inspect PortBindings`, `ss` | `curl` from host and `nc` in namespace |
| Container fails calling service by hostname | DNS/networking | `resolv.conf`, `network inspect`, DNS answer | `nslookup`/`getent` from client |
| Hostname resolves yet TCP refused | Listener/port | `ss`, app logs, target port | `nc` to `IP:port` |
| TCP timeout | Route/firewall/policy | `ip route`, network membership, policy | `traceroute`/`tcpdump` per permissions |
| Process reports `Permission denied` reading file | UID/GID/mode/mount | `id`, `ls -ln`, `stat`, `inspect Mounts` | Run as same user and read file |
| Container exits immediately on start | Entrypoint/Cmd/runtime | `image inspect`, state, exit code, logs | Invoke executable or inspect file/interpreter |
| `exec format error` | Binary/platform | Image architecture, `file`/ELF metadata | Run on native platform or check `binfmt` |
| App runs yet receives no traffic | Bind address/readiness | `ss`, health, logs | Call listener from another network namespace |

## Preserving Evidence and Avoiding Unnecessary Changes

A brief investigation record should capture:

- Timestamp and environment.
- Container ID, image tag/digest, and host.
- Command/`Entrypoint`/`Cmd`/`User`.
- State, exit code, restart count, and health.
- Port bindings and listeners.
- Network membership, DNS query/answer.
- Mounts, UID/GID, owner, and mode.
- Relevant logs with secrets removed.
- Hypothesis, test, and outcome.
- Change applied and post-fix verification result.

Never include passwords, tokens, private keys, or user data in shared outputs. Avoid enabling `privileged`, running as `root`, or broadening network access just to "see if it works." Debugging privileges should be tightly scoped and revoked afterward.

## Lab Cleanup

Stop and remove created containers:

    docker rm -f web-port-ok backend client entry-ok

If `entry-bad` still exists, remove it:

    docker rm -f entry-bad

Remove networks:

    docker network rm lab-app lab-data

Remove the permission volume:

    docker volume rm perm-lab

Remove lab images if no longer needed:

    docker image rm lab/entrypoint-bad lab/entrypoint-ok

Remove only resources with exact lab names and confirm they are no longer in use. Do not run `docker system prune --volumes` to clean up this lab because its scope extends beyond the resources just created.

## Assessment Exercise

Execute in a dedicated lab environment and submit evidence for each part:

1. Create a web container publishing the wrong container port; prove the container is `Running` while host requests fail.
2. Use `inspect` and `ss` to identify the port the application actually listens on; fix the mapping and verify HTTP succeeds.
3. Create two separate networks and place `backend` and `client` on different networks; record the DNS failure.
4. Connect `backend` to the shared network, resolve the hostname, and complete a successful HTTP request.
5. Create a file in a volume owned by `root` with mode `600`; run a reader under a different UID to reproduce `Permission denied`.
6. Use `ls -ln`, `id`, and `inspect` to diagnose the cause; fix ownership/mode per least privilege and read successfully.
7. Build an image with `ENTRYPOINT` pointing to a non-existent file; save the runtime error and image config.
8. Fix the Dockerfile, ensuring the script has a shebang, `LF` line endings, and execute bit; verify the process starts.
9. For each failure, document the symptom, evidence, hypothesis, test, fix, and outcome.
10. Clean up the exact lab containers, networks, volume, and images.

A passing submission must provide evidence distinguishing port, DNS, permission, and entrypoint failures rather than merely listing commands executed.

## Key Takeaways

Container diagnostics must begin with runtime evidence. `docker inspect`, `docker logs`, `docker events`, and `docker ps -a` reveal state, command configuration, exit codes, mounts, and networking. For port errors, compare host bindings against actual listeners; `EXPOSE` does not prove an application is listening. For DNS errors, check the resolver and network membership from inside the client container itself.

For `Permission denied`, compare the process UID/GID against owner, group, mode, parent directories, mount options, and security policies. For entrypoint errors, check executable path, shebang, line endings, execute bit, binary format, and image architecture. Fix one root cause at a time and re-run the same check to confirm.

This lab reproduces four controlled failures and requires learners to capture symptoms, before/after evidence, test results, and cleanup. This builds the habit of separating failures across runtime, networking, filesystem, and process startup layers instead of changing configuration by guesswork.
