# Mount Propagation Mechanisms and Cases to Verify

You bind-mount a host directory into a container. When creating a new file on the host, the file appears immediately inside the container. Later, however, the host mounts an additional filesystem onto a **subdirectory** of the bound path, and the container still sees the old contents. Someone else replaces `:rw` with `:rshared` and sees the behavior change, even though file permissions stayed the same.

This illustrates the difference between **sharing data across a mount** and **propagating mount/unmount events** (*mount propagation*). In Docker, bind mounts default to `rprivate`; `rshared` and `rslave` may be needed when running software that manages nested mounts, yet you must properly understand the relationship between Linux mount namespaces, host mount sources, and security privileges.

This lesson belongs to the **Bind Mounts and tmpfs** chapter of the Docker module, focusing on identifying when mount propagation is truly required, verifying it with system evidence, and avoiding unnecessarily widening mount privileges or altering host state. The material connects to Docker Engine, container management, storage, Compose, security, and operational troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **modifying files** from **creating, altering, or detaching a submount**.
2. Explain `private`, `shared`, `slave`, and their recursive variants `rprivate`, `rshared`, and `rslave`.
3. Determine the propagation direction of mount events between host and container in appropriate configurations.
4. Understand why setting `bind-propagation=rshared` on a container is **not enough** if the host source mount lacks the right shared relationship.
5. Use `docker inspect`, `findmnt`, and `/proc/self/mountinfo` to observe state rather than guessing from whether files appear.
6. Distinguish **including already-existing submounts in a bind mount** from **propagating submounts created later**, and understand `bind-recursive`.
7. Recognize that mount propagation is not a data persistence mode for Docker `tmpfs`, named volumes, or container writable layers.
8. Evaluate scenarios requiring `rslave` or `rshared`, security risks of mounts created from containers, and limitations of Docker Desktop, rootless mode, or unsupported hosts.

## 1. Bind Mounts, `tmpfs`, and Mount Namespaces: Identifying the Right Concepts

In Linux, a *mount* attaches a filesystem or portion of a filesystem tree to a point in the visible directory tree. A **mount namespace** determines which mounts a process sees and their attachment relationships.

Docker normally places each container in an environment with its own mount namespace. When you configure:

```bash
docker run --rm \
  --mount type=bind,source=/srv/share,target=/mnt/share \
  alpine:3.21 ls /mnt/share
```

Docker sets up a bind mount so the container process accesses the corresponding data tree from the Docker daemon host. The visible tree is not a separate copy synced periodically.

**Tmpfs** is a temporary filesystem storing data in memory / managed by the kernel, which can be mounted into a container:

```bash
docker run --rm \
  --mount type=tmpfs,destination=/run/scratch \
  alpine:3.21 sh -c 'echo temporary > /run/scratch/msg; cat /run/scratch/msg'
```

That tmpfs exists only for its mount lifecycle and is **not a persistent named volume**. Being a mount does not mean Docker allows setting `bind-propagation` on `type=tmpfs`. Docker's propagation option applies to **bind mounts**, not as a way to make tmpfs persistent.

### Big-Picture View

```mermaid
flowchart TB
    H["Linux host: mount namespace A"] --> D["Docker Engine sets up bind mount"]
    D --> C["Container: mount namespace B"]
    H --> S["/srv/share: shared file contents"]
    S --> C
    M["Mount/unmount event at subdirectory"] -. "Propagates only when mount relationship permits" .-> C
    T["Docker tmpfs mount /run/scratch"] --> C
```

The diagram distinguishes **shared data** from **mount topology**. Byte changes in files and mount/unmount events are two separate mechanisms.

## 2. File Changes Are Not Mount Propagation

Suppose `/srv/share` is bind-mounted as `/mnt/share` inside the container. The host writes:

```bash
printf 'hello\n' > /srv/share/example.txt
```

A process in the container can read:

```bash
cat /mnt/share/example.txt
```

This is sharing **the filesystem already attached at both locations**. It works even when the bind mount uses the default `rprivate` propagation, provided read permissions, the mount, and the storage system allow it.

In contrast, the host runs:

```bash
mount -t tmpfs tmpfs /srv/share/child
```

This is a **new mount creation event** at `child` inside the already-bound tree. The new question is not "did a file change?" but rather:

> *Will the newly attached submount in the host's namespace also be presented in the container's namespace?*

Mount propagation controls **propagating mount and unmount events**, not ordinary file synchronization, container signaling, or automatic data sharing between two distinct volumes.

| Phenomenon | Does it depend on mount propagation? | Why? |
| --- | --- | --- |
| Host edits `/srv/share/a.txt` and container reads new content | **Not directly** | Both access the same data region of the bind mount |
| Container creates a new file in a writable bind mount; host sees it | **Not directly** | Standard filesystem operation |
| Host mounts a new tmpfs at `/srv/share/child` after container startup | **Potentially yes** | This is a submount event needing propagation |
| Container creates a submount under `/mnt/share/child` | **Potentially yes** | Whether the event reflects back to the host depends on propagation relationships |
| Data in Docker tmpfs vanishes after container removal | **No** | Due to ephemeral filesystem lifecycle, not propagation |
| Named volume retains files after `docker rm` | **No** | Due to storage lifecycle independent of container |

**First diagnostic rule:** if the issue is read/write permissions or stale files, check the exact mount source, paths, and permissions first; do not rush to switch `rprivate` to `rshared`.

## 3. Three Core Modes: `private`, `shared`, and `slave`

Linux provides propagation relationships between mounts. For Docker bind mounts, operators commonly encounter three groups:

- **Private:** mount/unmount events inside this mount **neither propagate out to nor arrive from other mounts** via propagation relationships.
- **Shared:** mounts belonging to the same *peer group* can propagate mount/unmount events **bidirectionally** among eligible members.
- **Slave:** a mount can **receive** events from its master/upstream, yet **does not send back** events it creates to the master. A slave can also act as a source for downstream slaves depending on Linux topology.

Docker normally uses the `r`-prefixed variants:

| Docker option | Host → container direction (if source has supporting topology) | Container → host direction (if permitted to create mounts) | Meaning |
| --- | --- | --- | --- |
| `private` | No for that mount | No | Current mount is private; does not recursively apply changes to all submounts |
| `rprivate` | **No** | **No** | Sets private relationship **recursively** across the mount tree |
| `shared` | Yes | Yes | Shared for the mount; not necessarily applied recursively across the whole tree |
| `rshared` | **Yes** | **Yes** | Recursively shared; bidirectional on suitable topology |
| `slave` | Yes from master | **Does not** propagate back to master | One-way host/upstream → container/downstream |
| `rslave` | **Yes** from master | **Does not** propagate back to master | Recursively slave for the relevant mount tree |

This table reflects the **typical model when the host has a shared source mount and the container has suitable privileges**. Actual propagation direction also depends on mount tree structure, peer groups, namespaces, and mount-creation privileges. Typing a mode name alone does not automatically turn every host path into a shared peer with the container.

### Meaning of the `r` Prefix

The letter `r` stands for *recursive*: applying the propagation state to the mount and relevant submounts in the existing tree. `rshared` differs from `shared` when a tree already contains multiple submounts with separate propagation relationships.

Do not confuse:

- `r` in `rshared` = **recursive propagation**.
- `ro` = **read-only**, a data access constraint.
- `rw` = **read-write**.
- `bind-recursive` = policy for **including pre-existing submounts** in a bind mount, not an alias for `rshared`.

### Viewing by Propagation Direction

```mermaid
flowchart LR
    subgraph "rshared"
      H1["Host mount"] <-->|"Mount/unmount events"| C1["Container mount"]
    end
    subgraph "rslave"
      H2["Host mount"] -->|"Mount/unmount events"| C2["Container mount"]
    end
    subgraph "rprivate"
      H3["Host mount"] --- X["No mount event propagation"]
      X --- C3["Container mount"]
    end
```

If an app only needs to **read devices or filesystems that the host attaches later**, `rslave` is usually a less permissive candidate than `rshared`. If mounts created inside the container genuinely must appear back on the host, `rshared` may be required, though security and mount privileges must be carefully evaluated.

## 4. Docker Defaults to `rprivate` for Bind Mounts

A standard bind mount:

```bash
docker run -d --name mount-default-lab \
  --mount type=bind,source=/srv/share,target=/mnt/share \
  alpine:3.21 sleep 600
```

If the source path exists and the system supports it, Docker sets the default propagation to **`rprivate`**. That does not make the bind mount read-only; by default it remains **`rw`** unless `readonly` is specified and filesystem permissions allow.

Specifying the mode explicitly when needed:

```bash
docker run --rm \
  --mount type=bind,source=/srv/share,target=/mnt/share,bind-propagation=rslave \
  alpine:3.21 ls /mnt/share
```

Equivalent shorthand syntax in intent:

```bash
docker run --rm \
  -v /srv/share:/mnt/share:rslave \
  alpine:3.21 ls /mnt/share
```

**Do not run the examples above against `/srv/share` unless that path is already prepared.** `--mount type=bind` normally requires the source to exist and fails otherwise; `-v` syntax can auto-create a host source directory, hiding path typos.

### Points to Verify Before Requesting `rshared`/`rslave`

1. Does the bind mount source lie on a mount supporting shared propagation?
2. Do the submounts to observe **already exist beforehand**, or will they be created **after** the container starts?
3. Do you need **host → container** events or **both directions**?
4. Are the mount namespaces and nodes/daemons genuinely where the events occur?
5. Does the host support native Linux mount propagation, or are you on Docker Desktop / a remote daemon?
6. Do process privileges permit mount operations inside the container, and should they?
7. Could sensitive data, devices, or third-party mounts be placed beneath the source tree?

Skipping these questions often leads to overly broad privileges or inspecting the wrong phenomenon.

## 5. The Host Source Must Have a Compatible Mount Topology

**An important precondition:** if mount events from the host must propagate into the container via `rslave` or `rshared`, the host source must participate in an appropriate **shared mount** relationship. Simply passing a flag to `docker run` is not enough if the host source is a private tree with no upstream events to receive.

On Linux, check on the **machine running the Docker daemon** (not necessarily the laptop running the CLI):

```bash
findmnt -T /srv/share -o TARGET,SOURCE,FSTYPE,PROPAGATION
```

This command finds the mount containing `/srv/share` and prints its propagation attributes. If the path is merely an ordinary subdirectory inside the root mount, the output may show the parent mount rather than a dedicated `/srv/share` entry.

For a tree requiring independent propagation control, an administrator can create a **dedicated bind mount for that directory** and change the state of that new mount alone, rather than changing all of `/` or `/var`. An example of this operation appears in the **advanced lab in section 8**, strictly for a throwaway Linux VM.

### Common Terms Seen in `findmnt`

- `shared`: the mount belongs to a peer group; events can propagate among peers.
- `slave`: the mount receives from a master without propagating back upstream.
- `private`: does not share events.
- `unbindable`: a special Linux mode preventing the mount from being bind-mounted normally; Docker does not use it as a common bind-mount propagation value.

A mount can appear in a compound form if it both participates in its own shared group and has a master. Therefore inspect the real topology rather than merely matching a single keyword in output.

### Never Switch the Host Root Mount to `rshared` Just to Test

Commands such as:

```bash
# DO NOT run arbitrarily on a production machine:
sudo mount --make-rshared /
```

can alter propagation relationships across the entire filesystem tree and impact other services. **Never use them as a generic Docker workaround.** When experimenting, use an isolated lab mount on a separate Linux VM and clean up in safe order.

## 6. Observing via `docker inspect` and `/proc/self/mountinfo`

Docker can report how a bind mount is configured:

```bash
docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

In the mount list, inspect:

| Attribute | Question |
| --- | --- |
| `Type` | Is this `bind`, `volume`, or `tmpfs`? |
| `Source` | What is the actual source on the daemon machine or volume? |
| `Destination` | Which path in the container is covered by the mount? |
| `RW` | Is the mount configured read-write or read-only? |
| `Propagation` | What is the bind mount's `rprivate`/`rshared`/`rslave` mode? |

You can format output concisely:

```bash
docker inspect CONTAINER \
  --format '{{range .Mounts}}{{printf "%s %s -> %s rw=%t propagation=%s\n" .Type .Source .Destination .RW .Propagation}}{{end}}'
```

Fields may vary by mount type and Engine version. **`Propagation=rslave` shows Docker-level bind configuration, not proof that the host source already has a matching shared subtree** or that mount events occurred in the expected direction.

### Inspecting from Inside the Mount Namespace

On Linux, the kernel exposes mount namespace details through:

```bash
cat /proc/self/mountinfo
```

Inside a container with a shell:

```bash
docker exec CONTAINER sh -c \
  'grep " /mnt/share " /proc/self/mountinfo'
```

Optional fields in `mountinfo` can include:

- `shared:N`: mount belongs to peer group N.
- `master:N`: mount receives propagation from master group N.
- `propagate_from:N`: propagation relationship as represented by the kernel in certain complex topologies.

Do not treat the numeric value N as a fixed ID across hosts or recreates; it is a detail of the current mount state. To analyze accurately, know **which process/namespace's** `mountinfo` you are reading. `/proc/self/mountinfo` on the host and inside the container are not the same view.

### Source and Namespace Matter More Than Path Strings

Seeing `/mnt/share` inside a container does not mean it shares the same mount ID as `/mnt/share` on the host. Docker Desktop may run the daemon inside a Linux VM. A Docker remote context controls another host. When comparing, record the **Docker context, the host generating the mount event, and the inspected container**.

## 7. Safe Lab: Observing Default `rprivate` Without Mount Privileges

This lab **creates no new mounts on the host** and requires no `sudo`. It demonstrates why ordinary file sharing does not prove propagation.

Prerequisites: Docker Engine/Docker Desktop running Linux containers, ability to pull `alpine:3.21`; run from Bash/WSL in an environment where the Docker daemon can access the working directory. On Windows PowerShell, adjust path syntax and quoting.

### Step 1 — Prepare the Test Directory

In an isolated working directory, create the tree:

```bash
mkdir -p ./prop-safe-lab/source
printf 'host-before\n' > ./prop-safe-lab/source/message.txt
```

**Note:** if using a remote Docker daemon, `"$PWD/prop-safe-lab/source"` is a path on the CLI machine, whereas bind mounts only read paths **on the daemon machine**. With Docker Desktop, host file sharing also has distinct differences. Ensure the source is valid before continuing.

### Step 2 — Run a Container with Default Propagation

```bash
docker run -d --name prop-safe-demo \
  --mount "type=bind,source=$PWD/prop-safe-lab/source,target=/mnt/data" \
  alpine:3.21 sleep 600
```

Because `bind-propagation` is omitted, Docker defaults to `rprivate` for the bind mount.

Inspect the configuration:

```bash
docker inspect prop-safe-demo \
  --format '{{range .Mounts}}{{printf "%s: %s -> %s (%s)\n" .Type .Source .Destination .Propagation}}{{end}}'
```

Expected output includes `rprivate`. This is a **configuration fact**, requiring no privileged mounts to observe.

### Step 3 — Create and Edit Files from the Host

```bash
printf 'host-after\n' > ./prop-safe-lab/source/message.txt
docker exec prop-safe-demo cat /mnt/data/message.txt
```

The container sees `host-after`. Propagation is **still `rprivate`**: both sides are simply accessing shared content through the bind mount.

If the bind mount is writable:

```bash
docker exec prop-safe-demo sh -c \
  'printf "from-container\n" > /mnt/data/created.txt'

cat ./prop-safe-lab/source/created.txt
```

The host sees the file created by the container, which likewise **does not prove** that any mount event propagated across namespaces.

### Step 4 — Clean Up Lab Resources Specifically

```bash
docker rm -f prop-safe-demo
```

After confirming files in `./prop-safe-lab` belong solely to this exercise, remove them using host file tools if no longer needed. Do not run `docker system prune` or `chmod 777` to clean up or troubleshoot this lab.

**Experimental conclusion:** file sharing works under `rprivate`. Only by attaching **a new submount** and observing mount events can you directly test propagation.

## 8. Advanced Lab on a Linux VM: Host Attaches a Submount After Container Startup

This exercise actually creates and unmounts mounts on the host, so **use only an isolated test Linux VM** with authorized admin privileges—never a production machine, a host with important data, or Docker Desktop. Do not run it if the host's mounts/namespaces are not completely under your control.

**Goal:** compare two containers sharing the same bind source:

- `prop-private`: `rprivate`, does not receive new submounts from the host.
- `prop-slave`: `rslave`, can receive new submounts from the host when the source is configured shared properly.

### Step 1 — Create an Isolated Source Mount for the Lab

In a dedicated empty directory:

```bash
mkdir -p ./prop-advanced-lab/source/child

# Create an independent mount on the source directory itself (self-bind).
sudo mount --bind "$PWD/prop-advanced-lab/source" \
                  "$PWD/prop-advanced-lab/source"

# Change propagation only on the lab mount tree just created.
sudo mount --make-rshared "$PWD/prop-advanced-lab/source"

findmnt -T "$PWD/prop-advanced-lab/source" \
  -o TARGET,SOURCE,FSTYPE,PROPAGATION
```

Because the self-bind creates a dedicated mount point at `source`, we do not need to change the host's root mount to shared. `findmnt` confirms the source now participates in shared propagation. If the system rejects the commands or you are unsure about the topology, **stop the lab**; do not attempt to modify `/` or system mounts.

### Step 2 — Create Two Containers with Different Propagation Modes

```bash
docker run -d --name prop-private \
  --mount "type=bind,source=$PWD/prop-advanced-lab/source,target=/mnt/data,bind-propagation=rprivate" \
  alpine:3.21 sleep 600

docker run -d --name prop-slave \
  --mount "type=bind,source=$PWD/prop-advanced-lab/source,target=/mnt/data,bind-propagation=rslave" \
  alpine:3.21 sleep 600
```

Verify:

```bash
docker inspect prop-private prop-slave \
  --format '{{.Name}}: {{range .Mounts}}{{.Destination}}={{.Propagation}} {{end}}'
```

The `/mnt/data` mounts on the two containers are expected to show different modes. **Up to this point no new submount event has occurred**, so inspecting file contents alone cannot tell the two modes apart.

### Step 3 — Host Mounts a `tmpfs` onto a Subdirectory

While both containers remain running, execute on the Linux VM:

```bash
sudo mount -t tmpfs -o size=4m tmpfs \
  "$PWD/prop-advanced-lab/source/child"

printf 'mounted-on-host\n' > ./prop-advanced-lab/source/child/marker.txt

findmnt -T "$PWD/prop-advanced-lab/source/child" \
  -o TARGET,SOURCE,FSTYPE,PROPAGATION
```

This creates a **mount event** after the containers were bound to the parent directory. `marker.txt` resides inside the new tmpfs on the host.

### Step 4 — Compare Results Inside Both Containers

```bash
docker exec prop-slave sh -c \
  'cat /mnt/data/child/marker.txt'

docker exec prop-private sh -c \
  'if [ -e /mnt/data/child/marker.txt ]; then echo "unexpected"; else echo "not propagated"; fi'
```

In a properly supporting Linux topology:

- Container `prop-slave` **receives the new mount** at `/mnt/data/child` and sees `mounted-on-host`.
- Container `prop-private` keeps its previously established isolated mount tree view, so it **does not receive the new mount event** and normally does not see `marker.txt`.

For clearer evidence, inspect `/proc/self/mountinfo` inside each container rather than checking file contents alone:

```bash
docker exec prop-slave sh -c \
  'grep " /mnt/data/child " /proc/self/mountinfo || true'

docker exec prop-private sh -c \
  'grep " /mnt/data/child " /proc/self/mountinfo || true'
```

If neither sees the event, re-check host source propagation, Docker context, storage driver, kernel, and whether the mount operation actually occurred in the right host namespace.

### Step 5 — Stop and Unmount in the Right Order

After finishing and ensuring no other processes are using the lab tree:

```bash
docker rm -f prop-private prop-slave

sudo umount "$PWD/prop-advanced-lab/source/child"
sudo umount "$PWD/prop-advanced-lab/source"
```

`umount` may refuse if a mount is busy; **do not force or lazy-unmount carelessly**. Check for processes holding open handles and clean up cleanly from the child mount up to the parent mount. Only delete the lab directory after confirming its mounts are detached and it holds no data you need to keep.

> **Scope of conclusion:** the experiment used a tmpfs mount created **on the host** to trigger propagation of a **bind mount** into a container. It does **not** mean Docker `type=tmpfs` has a `bind-propagation` option, nor that every host and storage driver supports the exact same topology.

## 9. Existing Submounts vs. Submounts Added Later

Suppose the host already has:

```text
/srv/share/
  ├── config.txt
  └── data/       <- ALREADY has a separate mount here
```

When Docker creates a bind mount for `/srv/share`, **already-existing submounts** are normally included in the container's view via default **recursive bind**. That does not require `rshared`; a container using `rprivate` can still see data inside submounts that already existed **at the moment Docker set up the bind mount**.

Conversely, if the host mounts `/srv/share/new-data` **after** the container is already running, whether the container sees the new mount depends on propagation.

| Situation | Relevant mechanism |
| --- | --- |
| Submount already existed when Docker created bind mount | **Recursive bind inclusion** |
| Host attaches a new submount afterward | **Mount propagation** |
| Host modifies a file inside a submount visible to both sides | **Filesystem data sharing** |
| Container modifies a file on an `rw` bind mount | **Filesystem permissions**, not propagation |
| Container mounts another filesystem of its own underneath | Mount privilege + **propagation** if events should reach other namespaces |

### What Is `bind-recursive` For?

Docker provides the `bind-recursive` option for `--mount type=bind` in supported environments:

```bash
docker run --rm \
  --mount type=bind,source=/srv/share,target=/mnt/share,bind-recursive=disabled \
  alpine:3.21 ls /mnt/share
```

Supported values include `enabled` (default), `disabled`, `writable`, and `readonly` depending on platform/kernel. `disabled` **excludes pre-existing submounts** from the bind mount upon creation. This is separate from `bind-propagation`.

For read-only bind mounts with pre-existing submounts, **whether read-only applies recursively** depends on the kernel version, Docker version, and `bind-recursive`. On Linux kernels supporting recursive read-only (e.g., 5.12+ under matching conditions), Docker can make submounts read-only; older systems may leave submounts writable or fail when `bind-recursive=readonly` is requested.

Therefore, **`readonly`/`ro`, `bind-recursive`, and `bind-propagation` are three distinct configuration dimensions**. When securing host data, verify which submounts actually remain writable rather than checking a single `RW=false` flag.

## 10. How Does `tmpfs` Relate to Mount Propagation?

Docker `tmpfs` creates an isolated temporary filesystem at a container path:

```bash
docker run --rm \
  --mount type=tmpfs,destination=/run/scratch,tmpfs-size=1048576 \
  alpine:3.21 sh -c \
  'printf "temporary\n" > /run/scratch/note.txt; cat /run/scratch/note.txt'
```

`tmpfs-size=1048576` is roughly a 1 MiB size limit for the mount in the example—**not a guarantee that data stays exclusively in RAM** and not pre-allocated memory. Tmpfs data is subject to OS memory management; tmpfs is not a persistent storage choice and not automatically a completely secure secret store when the host has swap, dumps, or logs.

Starting a new container with a tmpfs at `/run/scratch` will not automatically contain `note.txt` from the old container. When the container/mount is torn down, data is not retained like a named volume.

### Three `tmpfs` Scenarios Easily Confused

1. **Docker creates `type=tmpfs` in the container:** temporary storage for the app. You do not configure `bind-propagation` on this mount.
2. **Host mounts a tmpfs as a submount under a bind source:** this is a **mount event from the host**. The container can see the new tmpfs if the bind mount's propagation permits it, as in the advanced lab.
3. **An app inside the container mounts a tmpfs itself:** this requires appropriate privileges and namespace permissions. If that mount sits under an `rshared` bind mount, the event can propagate out to other namespaces; with `rslave`, it does not propagate back to the master. That is why mount privileges require careful security review.

**Mount propagation does not determine whether tmpfs data "persists."** Persistence is determined by filesystem type, storage location, and mount lifecycle.

### `tmpfs` for Temporary Data When Root Filesystem Is Read-Only

A hardening pattern:

```bash
docker run --rm \
  --read-only \
  --mount type=tmpfs,destination=/tmp,tmpfs-size=8388608 \
  alpine:3.21 sh -c 'echo transient > /tmp/file; cat /tmp/file'
```

The app cannot write arbitrarily to the root filesystem, yet has a dedicated temporary path provisioned. Do not put data needing long-term retention in tmpfs; for databases, user data, or backups, choose an appropriate volume or storage backend.

## 11. Docker Compose: Configuring Propagation in the Right Place

Compose allows declaring bind mounts with long syntax and setting `bind.propagation` when supported by the backend:

```yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./prop-safe-lab/source
        target: /mnt/source
        bind:
          propagation: rprivate
      - type: tmpfs
        target: /run/scratch
        tmpfs:
          size: 1048576
```

This is a template for **inspecting configuration**, requiring no privileged mount operations. Relative bind source paths must exist per Compose and daemon rules; best create them beforehand and verify your Docker context.

Run in the directory containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Get the actual container name from `docker compose ps`, then:

```bash
docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

Use `docker compose down` to stop/remove lab container resources for the project; do not blindly add `-v` unless intending to remove volumes. Changing `propagation: rprivate` to `rslave` on a machine **without an appropriately shared source** will not magically produce the desired mount events.

**Environment limitation:** Docker Desktop does not provide bind-mount propagation the way a native Linux host does. Compose may accept the YAML configuration, yet that does not guarantee Desktop's file-sharing backend can propagate mount events.

### Volumes and `tmpfs` Do Not Accept Bind Propagation Options

- Docker named volumes use propagation managed by Docker; you do not tune them with `bind.propagation` as with bind mounts.
- `type=tmpfs` in Compose has its own options such as size and mode depending on version, not `bind.propagation`.
- Use `type: bind` when you genuinely need to observe host mount topology, rather than picking a volume just because it is under `volumes:`.

## 12. When Are `rslave` or `rshared` Actually Needed?

The vast majority of web apps, API servers, workers, databases, and frontend containers **do not need to change the default `rprivate` propagation**. They read and write data already attached in volumes or bind mounts; submount events are not part of their operational requirements.

Specialized cases:

| Scenario | Propagation direction of interest | What to verify |
| --- | --- | --- |
| Host attaches additional filesystems into subdirectories the container must see | **Host → container**; consider `rslave` | Shared host source, submounts created after container, right namespace |
| Mount/volume agent service in container needs to create mounts visible on host | **Container → host**; may need `rshared` | Mount privileges, host risk, mount topology, trust boundary |
| Container only edits config files in a bind mount | **No propagation needed** | `rw`, UID/GID, ACLs, paths |
| Container only reads logs in an already-mounted host directory | Usually **not needed** | `readonly`, pre-existing recursive submounts |
| App needs temporary workspace `/tmp` | **Dedicated tmpfs**, not propagation | Memory, permissions, size, lifecycle |
| Container-in-container or orchestrator needs to receive host submounts | Could be `rslave` or `rshared` depending on topology | Mount namespaces, drivers, container security, node |
| Multiple containers share file data via a named volume | **Not needed** | Permissions, app consistency, volume driver |

### Example: Host Automounts Devices/Disks

Suppose the host creates a new mount under `/srv/devices/disk-1` after a container agent is already running. If the agent only needs to see the disk contents, configuring `rslave` on the bind mount wrapping the parent directory is normally considered before `rshared`. Still, ensure the host source is shared, read permissions exist, and the agent is restricted from writing or creating unnecessary mounts.

### Example: Container Managing Mounts for the Host

Some storage/CSI components or orchestrators need to create mounts inside a container so host components see them. The `rshared` pattern can be relevant, yet increases the trust level granted to that container. This is a specialized architectural requirement, **not a setting to apply to every container with a volume**.

## 13. Security: `rshared` Is Not a Fix for `Permission denied`

A container capable of creating new mounts can impact other namespaces if linked via `rshared`. Risks include:

- **Injecting unintended mounts into the host tree**, changing which files are observed at a path.
- **Obscuring existing content** with a submount, causing other services to read the wrong filesystem or lose access to original files.
- **Increasing host impact** if the container is also granted `CAP_SYS_ADMIN`, `--privileged`, or Docker socket access.
- **Exposing out-of-scope data** if the host automatically mounts sensitive filesystems beneath a tree shared into the container.
- **Creating hard-to-diagnose operational coupling**: mounts/unmounts on one side affect processes on the other, complicating cleanup and backups.

Therefore:

1. Keep default `rprivate` unless mount events are genuinely required.
2. If you only need to receive submounts from the host, consider `rslave` before `rshared`.
3. Scope the mount source precisely, and make it read-only if the app does not need to write.
4. Do not grant `--privileged` or `CAP_SYS_ADMIN` just to "see if it works"; if truly needed, audit privileges and isolate the environment.
5. Use documented mount topologies and cleanup procedures rather than flipping the entire host tree between shared and private.
6. Check SELinux/AppArmor, user namespaces, UID/GID permissions, and individual filesystems; **propagation does not replace those controls**.

An `rshared,readonly` bind mount does not mean a container is incapable of adverse effects in all situations: understand mount creation capability, recursive read-only, submounts, and actual kernel permissions.

## 14. Platform Limitations and Edge Cases to Check

### Docker Desktop on macOS/Windows

Docker Desktop uses a Linux VM and a dedicated filesystem-sharing layer between host and daemon. **Mount propagation does not behave like Docker Engine on native Linux and is not supported for bind mounts the way Docker on a Linux host does.**

Therefore, the advanced lab with `mount --make-rshared` should not be run directly on macOS or Windows hosts. Even if `bind-propagation=rshared` is accepted in config, do not assume mount event propagation works; test on a supported Linux VM/host if an application requires that capability.

### Remote Docker Daemons

`source=/srv/share` is resolved **on the machine running the Docker daemon**, not on the laptop sending Docker CLI commands. Check:

```bash
docker context show
docker context ls
```

If the mount event occurs on your laptop while the daemon runs on another server, a container on that server cannot receive it via a server bind mount merely through propagation. Design appropriate storage/networking or perform the mount on the right host.

### Rootless Docker and User Namespaces

Rootless/userns restricts creating/modifying mounts in namespaces and remaps UID/GID permissions. A mount command run as root inside the container does not necessarily have privileges on the host; `CAP_SYS_ADMIN` inside a user namespace is not equivalent to full host privileges.

If an app requires a special mount topology, check permissions, kernel, and supported backends. Never disable rootless mode or user namespaces solely to bypass errors without a security review.

### SELinux, AppArmor, and File Permissions

`:z`/`:Z` in bind mount syntax on certain hosts relate to **SELinux relabeling**, not recursive/shared propagation, even though they appear as options in `-v`. They can modify labels on host paths and should not be tested on system directories.

If files exist inside the container yet read/write operations are denied, check permissions/labels/ACLs, not only propagation.

## 15. Troubleshooting Flowchart When a Submount "Does Not Appear"

```mermaid
flowchart TD
    A["Submount does not appear in container"] --> B{"Did host actually create a submount?"}
    B -->|"No, only edited files"| C["Not a propagation issue: check source/path/permissions"]
    B -->|"Yes"| D["Verify right Docker daemon host and mount timing"]
    D --> E["findmnt source on host"]
    E --> F{"Does source belong to a suitable shared topology?"}
    F -->|"No"| G["Design dedicated mount source on suitable Linux VM/host"]
    F -->|"Yes"| H["docker inspect: Propagation and Type"]
    H --> I{"Is bind mount rslave/rshared?"}
    I -->|"No"| J["Determine whether one-way or two-way propagation is needed"]
    I -->|"Yes"| K["Inspect mountinfo in each namespace"]
    K --> L{"Event exists, yet file still invisible?"}
    L -->|"Yes"| M["Check submount path, recursive bind, ro, ACLs, SELinux"]
    L -->|"No"| N["Check kernel/driver/Desktop/rootless and logs"]
```

Quick troubleshooting table:

| Symptom | Common cause | Check / remediation |
| --- | --- | --- |
| Host edits file, yet container does not see it | Wrong bind source, mounting a different path, cache/file-sharing, or permissions | `docker inspect .Mounts`; check exact path and backend |
| `docker inspect` shows `rprivate` | Default for bind mounts; no other propagation requested | Leave unchanged if only file sharing is needed; design requirement if mount events are needed |
| `docker inspect` shows `rslave`, yet new submount does not appear | Host source not shared, mount event occurred in wrong namespace/host, or unsupported platform | `findmnt` on the right daemon host; `mountinfo` on both sides |
| Submount present before container starts is visible; submount attached later is not | Recursive bind includes pre-existing mounts; propagation is needed for new mounts | Distinguish `bind-recursive` from `bind-propagation` |
| Docker reports bind source does not exist | `--mount` requires an existing path | Create the right authorized source; verify name/path/daemon |
| `Permission denied` reading file | UID/GID, ACLs, LSM, parent directory permissions, or mount restrictions | `id`, `ls -ln`, `stat`, SELinux/audit; do not change propagation |
| `Read-only file system` on write | `readonly`/`ro` or read-only submount | `.Mounts[].RW`, `mountinfo`, recursive read-only |
| Container cannot mount a nested tmpfs | Missing mount privilege/capability, seccomp, or namespace restriction | Evaluate actual requirement; do not grant privileged blindly |
| `rshared` does not work on Docker Desktop | Platform does not support mount propagation like native Linux host | Move lab to a supporting Linux VM/host |
| Container sees new mount, yet host does not see container's mount | Likely using `rslave` (one-way by design) | Check intended direction; use `rshared` only if truly required |
| `findmnt` shows `private` at source | Source lacks a shared peer group to emit upstream events | Provision a dedicated mount source per admin privileges |
| Submount disappears after cleanup | Unmount event propagated or mount was detached | Log timestamps/namespaces; check topology and operation privileges |

### Evidence-Gathering Command Set

```bash
# Read-only status commands on the Docker client.
docker context show
docker ps -a
docker inspect CONTAINER --format '{{json .Mounts}}'

# On the Linux host running the daemon.
findmnt -T /PATH/ON/HOST -o TARGET,SOURCE,FSTYPE,PROPAGATION

# Inside the container if running and a shell is present.
docker exec CONTAINER sh -c 'cat /proc/self/mountinfo'
```

Before pasting logs publicly, verify whether outputs expose internal paths, mounted resources, or sensitive data. When comparing two containers, record the same timestamp, Docker context, mount source, and mount operation stage.

## 16. Exercises and Self-Check Questions

**Exercise 1 – File or Mount Event?** The host has `/srv/share` bind-mounted into container `/data` in `rprivate` mode. The host edits `/srv/share/readme.txt`, and the container sees the new content. Does this contradict `rprivate`? Why?

**Exercise 2 – Choosing Propagation Direction.** A container agent only needs to read filesystems that the host mounts under `/srv/devices/*` after the agent starts. Should you consider `rslave` or `rshared` first? What conditions must hold on the host?

**Exercise 3 – Mounting from Inside the Container.** Software inside a container needs to create mounts under a bind source and wants the host to see those new mounts. Does `rslave` guarantee this? Beyond propagation, what privileges and risks must be evaluated?

**Exercise 4 – Submount Before vs. After.** The host already mounted tmpfs at `/srv/share/a` **before** the container was created. The `rprivate` container still sees the tmpfs data. After the container starts, the host mounts another tmpfs at `/srv/share/b`, and the container does not see it. Explain the roles of recursive bind and propagation.

**Exercise 5 – Checking the Wrong Machine.** Docker CLI runs on a Windows laptop, while the daemon lives inside a Linux VM on a remote machine. You attach a drive to the laptop and ask the daemon to use bind source `/mnt/disk`. Why won't the container automatically see that laptop drive?

**Exercise 6 – `tmpfs`.** An application needs a temporary `/run/cache` that is not kept after container replacement. Do you choose Docker `type=tmpfs` or a bind mount with `rshared`? Why?

**Exercise 7 – Read Permissions.** A bind mount already uses `rshared`, yet the app still gets `Permission denied` when opening a file. Which mechanisms must be checked before altering propagation or granting `--privileged`?

**Exercise 8 – Linux VM Lab.** In the `prop-private`/`prop-slave` experiment, why must the mount on the host be created **after** both containers are running? If you only created a new file in the source, could the lab still distinguish the two modes?

**Exercise 9 – Read-Only Submounts.** A bind mount is attached `readonly` and already contains a submount. Why must you check both the submount and kernel support rather than concluding all paths underneath are unwritable?

### Suggested Answers

1. No. File sharing accesses the same filesystem; `rprivate` only blocks propagation of mount/unmount events.
2. `rslave` is usually better because only host → container is needed. The host source must have a suitable shared topology, Docker/host must support it, and read permissions must suffice.
3. `rslave` does not send events back from slave to master. `rshared` may be needed, yet you must evaluate mount-creation privileges, host impact, and security.
4. Pre-existing submounts are included by recursive bind; new submounts require propagation. These are two independent mechanisms.
5. Bind sources belong to the **daemon's host** filesystem; laptop mounts are not automatically transmitted across networks/contexts to a remote daemon.
6. Use `type=tmpfs`: it stores temporary data, whereas `rshared` is a mount-event propagation mode and does not manage persistence.
7. UID/GID, modes, ACLs, `ro` mounts, SELinux/AppArmor, userns, and filesystem backend.
8. To genuinely observe a mount event occurring after the bind; creating a new file is ordinary file sharing, so both `rprivate` and `rslave` would see it.
9. Recursive read-only for submounts has kernel/driver preconditions; verify `mountinfo`, `bind-recursive` settings, and actual write permissions.

## Key Takeaways

**Mount propagation is the rule governing how mount/unmount events travel between mount namespaces, not a file-synchronization mechanism.** For Docker bind mounts, `rprivate` is the default and suffices for most apps reading and writing host files. `rslave` is used when a container must **receive new submounts from the host**; `rshared` can be used when **bidirectional event propagation** is needed, though operational requirements and risks are significantly higher.

A working configuration requires **a host source with a matching mount topology**, the right Docker daemon/context, platform support, and proper security permissions. Verify using `docker inspect`, `findmnt`, `/proc/self/mountinfo`, and a controlled real mount event rather than inferring from seeing new files. Further distinguish `bind-recursive`, `readonly`, and Docker `tmpfs` so you do not confuse mount topology, access permissions, and data lifecycle.

When deploying Docker/Compose to production, change default propagation only with clear justification and testing on the target platform. For ordinary app storage, choose named volumes, bind mounts, or tmpfs based on data needs, and address UID/GID permissions, resource limits, and backups separately instead of using `rshared` as a universal "fix all mount errors" flag.
