# Project-Created Volumes or Networks vs. External Resources

## 1. Using Docker Volumes/Networks With Different Management Responsibilities

A Docker Compose application typically uses **volumes** to store state and **networks** to connect services. Compose can create those resources as part of the **project**, or reference **existing resources** that an external party is responsible for provisioning, backing up, securing, and deleting.

Two declarations look similar yet have different lifecycles:

```yaml
# Volume managed by the Compose project:
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/data
volumes:
  app_data:
```

```yaml
# Pre-existing volume managed outside the project:
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/data
volumes:
  app_data:
    external: true
    name: company-app-data
```

In the first example, Compose can create a volume named `projectname_app_data`. In the second example, Compose requires a volume with the real name `company-app-data` **to already exist on the connected Docker Engine**; if it is missing, `up` reports an error instead of automatically creating an empty volume.

Very easy points to confuse:

- **`name` determines the real name** of the Docker resource; it does not automatically change lifecycle ownership.
- **`external: true` specifies that the resource is provisioned/managed outside the project**; Compose only references it.
- `docker compose down` by default keeps named volumes managed by the project, while typically removing project networks.
- `docker compose down --volumes` (or `-v`) can delete named volumes **managed by the project**, yet does not delete volumes declared as external.
- `external` does not automatically create backups, HA, access permissions, or guarantee identical data across two Docker hosts.

```mermaid
flowchart LR
    P["Compose project"] --> M["Managed resources"]
    P --> E["External resources"]
    M --> V["Volume: project_data"]
    M --> N["Network: project_default"]
    E --> EV["Existing volume: shared-data"]
    E --> EN["Existing network: shared-backend"]
    V -->|"down keeps; down -v may delete"| C["Compose lifecycle"]
    N -->|"down typically removes"| C
    EV --> X["Provisioner's lifecycle"]
    EN --> X
```

**Lesson objective:** distinguish ownership, naming, `up`/`down`/`down -v` behavior, scenarios where two projects share resources, cross-host limitations, and safe verification workflows.

## 2. At What Scope Are Objects Managed?

| Object | Role | Example |
|---|---|---|
| **Compose project** | Group of services and resources described in a deployment config | `shop-dev` |
| **Service** | Template for creating containers, image, command, mounts, and networks | `api`, `worker` |
| **Named volume** | Data area backed by a Docker volume driver | `shop-dev_db_data` |
| **Network** | Connectivity among participating containers | `shop-dev_default` |
| **Managed resource** | Resource Compose creates/manages per declaration | `volumes: db_data:` |
| **External resource** | Existing Docker resource that Compose only references | `external: true` |

Compose is a declarative layer using **Docker Engine**, not an independent filesystem or network system. Resources are listed and inspected via:

```bash
docker context show
docker volume ls
docker network ls
docker compose ps -a
```

All resources live on the **Docker Engine to which the active context is connected**. If the CLI on a laptop controls a remote server, volumes and networks are created on the server's Engine, not the laptop.

### 2.1. A Resource Referenced by Multiple Projects May Lack a Clear Owner

If two projects both use an external volume, Compose does not decide which project "owns" the data. An operations or infrastructure team must determine provisioning, backups, quotas, permissions, and deletion. Labels such as `com.docker.compose.project` on managed resources aid identification, **not data protection**.

## 3. Compose Logical Names vs. Real Resource Names

File:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - data:/data
    networks:
      - backend
volumes:
  data:
networks:
  backend:
```

If the project is named `shop-dev`, the managed resources normally receive real names:

```text
shop-dev_data       # Docker volume
shop-dev_backend    # Docker network
```

`data` and `backend` in the file are **logical keys** referenced by the service. When inspecting on Docker Engine, use the real names:

```bash
# Example to run only after bringing up the corresponding shop-dev project.
docker volume inspect shop-dev_data
docker network inspect shop-dev_backend
```

The project name can be set via `-p`, environment variables, top-level `name:`, or the directory name according to Compose precedence rules. The labs below use `-p` to keep names unmistakable.

### 3.1. `name:` Does Not Mean `external: true`

```yaml
volumes:
  data:
    name: important-data

networks:
  backend:
    name: important-backend
```

`name` merely requests **that the real resource name omit the project prefix**. Without `external` declared, these remain Compose-managed resources:

- `docker compose up` can create resources with those fixed names.
- `docker compose down` can remove the managed network with that fixed name.
- `docker compose down --volumes` can delete the managed named volume with that fixed name and all its data.

Therefore, setting `name: important-data` and assuming `down -v` will not delete its data is a **dangerous assumption**. If the project is only permitted to *use* a volume provisioned by another system, declare `external: true` to match that intent.

### 3.2. `name` on External Resources

```yaml
volumes:
  data:
    external: true
    name: shared-real-volume

networks:
  backend:
    external: true
    name: shared-real-network
```

Here the service still uses logical keys `data`/`backend`, while Compose looks up the **exact real names** `shared-real-volume` and `shared-real-network`. It does not prepend the project prefix to them.

## 4. Managed Volumes: Persist Across Container Recreations Yet Can Be Cleaned Up

A Compose-managed named volume:

```yaml
services:
  db:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - db_data:/data
volumes:
  db_data:
    driver: local
```

Compose can create the volume with driver `local` when running the project. Data in a named volume **normally persists when containers are stopped, removed, and recreated** as long as the volume is not deleted and the storage backend preserves it.

Important command behaviors:

| Command | Behavior on managed named volume |
|---|---|
| `docker compose up -d` | Creates if needed and reuses matching named volume if it already exists |
| `docker compose restart` | Does not intentionally delete volumes |
| `docker compose stop` | Stops containers without deleting volumes |
| `docker compose down` | By default **keeps named volumes** |
| `docker compose down -v` | Requests deletion of declared named volumes and certain anonymous volumes per Compose semantics |
| `docker volume rm NAME` | External Docker CLI command; can delete a specific volume if no longer in use |

**A named volume is not a backup.** If the storage drive fails or the volume is deleted, data can be lost. Database data requires consistent backups and tested restore procedures.

### 4.1. Named and Anonymous Volumes Are Not the Same

Anonymous volumes can be created by Docker with random names; they are harder to locate and reattach across container recreations. When using `down -v`, Compose can remove anonymous volumes attached to containers within the command's scope. Never use anonymous volumes to store important data without a dedicated management strategy.

### 4.2. Driver/Metadata Selected at Provisioning Time

A Compose-managed volume can declare `driver`, `driver_opts`, and `labels` per volume driver and Compose implementation capabilities. Creation options must be reviewed against the backend: choosing driver `local` does not replicate storage to another server.

If a volume already exists yet the desired driver/options differ from before, do not assume `up` will safely transform the stored data in place. A separate migration procedure is required.

## 5. External Volumes: Resources Already Present Before `up`

Example:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: shared_data
        target: /data

volumes:
  shared_data:
    external: true
    name: company-app-data
```

Volume `company-app-data` must already exist on the target Docker Engine:

```bash
# Example for a private environment; do not create production resources casually.
docker volume create company-app-data
docker volume inspect company-app-data
```

Compose does not create, change the driver of, or delete `company-app-data` on behalf of operators. `docker compose down -v` also does not delete this external volume **under Compose semantics**, though `docker volume rm` outside Compose can still delete it when Docker conditions allow.

### 5.1. Do Not Combine Volume Creation Attributes With `external`

Example **invalid per Compose specification**:

```yaml
volumes:
  shared_data:
    external: true
    name: company-app-data
    driver: local
    driver_opts:
      type: none
```

When `external: true`, resource-definition attributes other than `name` should not appear; Compose may reject configurations like the above. Driver/options must be provisioned **beforehand**, outside the project lifecycle.

### 5.2. External Volumes Do Not Move Data Across Hosts

Two Docker Engines A and B can both have a volume named `company-app-data` and hold **completely different data** if each Engine uses the default `local` driver. `external: true` merely tells Compose to reference an existing resource on the current Engine; it does not back up, transfer files, sync, or configure high availability.

For B to have A's data, use backup/restore, database replication, or a storage backend designed for sharing.

## 6. Managed and External Networks

Typical managed network:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - backend
networks:
  backend:
    driver: bridge
```

Compose creates a network for the project and attaches containers. Upon `down`, that network is usually removed **if no other endpoints remain attached**.

With an external network:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - shared_net
networks:
  shared_net:
    external: true
    name: shared-backend
```

Network `shared-backend` must be provisioned beforehand:

```bash
docker network create --driver bridge shared-backend
docker network inspect shared-backend
```

Compose only connects containers to the pre-existing network and **will not delete the external network** during `down`. If the external network does not exist, Compose reports an error rather than creating a replacement.

### 6.1. `external` Differs From `internal`

```yaml
networks:
  private_backend:
    internal: true
```

`internal: true` configures external-traffic isolation per the network driver when **creating** a network; it does not mean `external`. `external: true` only describes resource lifecycle/ownership and **does not automatically enable network isolation, TLS, or authentication**.

### 6.2. External Networks Can Be Shared, With Scoped Caveats

Two Compose projects on the **same Engine** can connect containers to the same external bridge network. Thus DNS/aliases on that network can allow services to reach one another as designed. However:

- Projects are no longer fully isolated in network reachability.
- Identical service names or network aliases across projects can collide or resolve to multiple endpoints.
- Add authentication, authorization, and TLS where appropriate; sharing a network does not protect data.
- A bridge network named `shared-backend` on two different Docker Engines **does not automatically span across hosts**, even with matching names.
- When one project runs `down`, its containers detach while the external network must remain for other projects.

## 7. Lifecycle Matrix: Memorize Before Cleaning Up Data

| Resource | `up -d` | `down` | `down --volumes` |
|---|---|---|---|
| Project containers | Create/start | Stop/remove | Stop/remove |
| Managed network | Create/connect as needed | Typically removed if no blocking endpoints remain | Same |
| **External network** | Look up existing network, attach containers | **Not removed** | **Not removed** |
| Managed named volume | Create if needed or reattach | **Kept** | **Can be deleted, losing data** |
| **External named volume** | Look up existing volume, attach to containers | **Kept** | **Kept; Compose does not delete** |
| Anonymous volume | May be created | Not guaranteed to easily reattach to new container | Can be deleted |
| Bind-mounted host file | Attaches host file/directory | Does not delete host source | Does not delete host source |

These are Compose's default semantics in normal scenarios; commands can fail if a resource is used by a container outside the project, uses a special driver, or hits permission errors. **Do not force-delete shared resources to "fix" a `down` error.**

Checklist before running `down -v`:

1. Read `docker context show`: which Engine is the CLI managing?
2. Read `docker compose config` after merge and env interpolation.
3. Identify which volumes hold databases, uploads, or data that must be kept.
4. Identify which volumes are `external: true` and who provisioned them.
5. Check `docker volume inspect`, container references, and restorable backups.
6. Run cleanup only within authorized scope.

## 8. Lab A — Project Creates Volume and Network

Prerequisites: working Docker Engine and Compose plugin, ability to pull `alpine:3.20`, dedicated lab folder. Multi-line commands use POSIX shell; in PowerShell, combine Docker commands onto single lines. Never use real production volume/network names.

Create a new directory `compose-resources-lab` and file `compose.managed.yaml`:

```yaml
services:
  worker:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        if [ ! -f /data/marker.txt ]; then
          printf 'from-managed\n' > /data/marker.txt
        fi
        exec sleep 3600
    volumes:
      - type: volume
        source: data
        target: /data
    networks:
      - project_net
volumes:
  data:
networks:
  project_net:
```

`worker` writes `marker.txt` **only if it does not already exist**, then keeps running with `sleep`. Without `external: true`, both resources are project-managed.

### 8.1. Inspect and Run

```bash
docker context show
docker compose -p managed-lab -f compose.managed.yaml config
docker volume ls
docker network ls

# Run only if project/resource names do not belong to another workload.
docker compose -p managed-lab -f compose.managed.yaml up -d
docker compose -p managed-lab -f compose.managed.yaml ps
```

Expected resource names:

```text
managed-lab_data
managed-lab_project_net
```

Inspect:

```bash
docker volume inspect managed-lab_data
docker network inspect managed-lab_project_net
docker compose -p managed-lab -f compose.managed.yaml exec -T worker \
  cat /data/marker.txt
```

The file should contain:

```text
from-managed
```

A volume's `Mountpoint` belongs to Docker Engine/driver internals; never modify files directly under Docker's internal data directories just because `inspect` displayed the path.

### 8.2. Down and Recreate

```bash
docker compose -p managed-lab -f compose.managed.yaml down
docker volume inspect managed-lab_data
docker network ls

docker compose -p managed-lab -f compose.managed.yaml up -d
docker compose -p managed-lab -f compose.managed.yaml exec -T worker \
  cat /data/marker.txt
```

After the first `down`, the managed network is generally removed, yet `managed-lab_data` remains. The next `up` creates a new container and new network, **reusing the old volume** so `from-managed` is still readable.

Replacing `down` with `down --volumes` can delete the managed named volume and lose the file. **Never run `down -v` just to experiment on valuable data.**

To finish Lab A:

```bash
docker compose -p managed-lab -f compose.managed.yaml down
docker volume inspect managed-lab_data

# Only after confirming this is a disposable lab volume:
# docker volume rm managed-lab_data
```

Data-deletion commands are intentionally commented out and are not mandatory to complete the lab.

## 9. Lab B — Using Pre-Existing External Volume and Network

Create `compose.external.yaml` **in the same lab directory**, yet run under a different project name `external-lab`. First create the volume/network with Docker CLI; Compose will only reference them.

### 9.1. Provision Resources Outside Compose

```bash
docker context show
docker volume ls
docker network ls

# Names below are ONLY for the lab environment and must belong to nobody else.
docker volume create \
  --label purpose=compose-external-lab \
  lab-share-volume

docker network create --driver bridge \
  --label purpose=compose-external-lab \
  lab-share-network

docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

**If `lab-share-volume` or `lab-share-network` already exists and you do not know the owner, do not create or delete it; pick unique names for the lab and update Compose accordingly.** The `purpose` label documents intent but does not protect resources from administrative commands.

### 9.2. Contents of `compose.external.yaml`

```yaml
services:
  worker:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        if [ ! -f /data/marker.txt ]; then
          printf 'from-external\n' > /data/marker.txt
        fi
        exec sleep 3600
    volumes:
      - type: volume
        source: shared_data
        target: /data
    networks:
      - shared_net

volumes:
  shared_data:
    external: true
    name: lab-share-volume

networks:
  shared_net:
    external: true
    name: lab-share-network
```

When reading the configuration:

- `shared_data`/`shared_net` are logical keys referenced by the service in YAML.
- `lab-share-volume`/`lab-share-network` are the **real resources** on Docker Engine.
- No `external-lab_` prefix is added before external resource names.
- Compose **does not provision** drivers, subnets, metadata, or backends for those two resources; they were created beforehand.
- `worker` runs using the existing volume and existing network, independent of another project creating the network first.

### 9.3. Inspect and Run

```bash
docker compose -p external-lab -f compose.external.yaml config
docker compose -p external-lab -f compose.external.yaml up -d
docker compose -p external-lab -f compose.external.yaml ps

docker compose -p external-lab -f compose.external.yaml exec -T worker \
  cat /data/marker.txt

docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

Expected file output:

```text
from-external
```

Network inspect confirms `worker` has an endpoint on `lab-share-network`; volume inspect confirms `lab-share-volume`. This does not mean the data is stored on another host or backed up.

### 9.4. `down --volumes` Does Not Delete External Resources

Practice on the **lab project**:

```bash
docker compose -p external-lab -f compose.external.yaml down --volumes

# Resources provisioned outside the project can still be inspected.
docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

Expected: `external-lab` containers are stopped/removed, yet both external resources **still exist**. This is a key contrast with managed named volumes under `down --volumes` and managed networks under `down`.

Recreate the project to verify old data:

```bash
docker compose -p external-lab -f compose.external.yaml up -d
docker compose -p external-lab -f compose.external.yaml exec -T worker \
  cat /data/marker.txt
```

`from-external` still exists if no other party modified/deleted the volume. However, ***external resources can still lose data due to disk failure, deletion outside Compose, or application bugs***.

### 9.5. Clean Up Project and External Resources Separately

```bash
docker compose -p external-lab -f compose.external.yaml down

# Verify origin and any remaining containers using them.
docker volume inspect lab-share-volume
docker network inspect lab-share-network
docker ps -a --filter volume=lab-share-volume

# ONLY when certain these are disposable lab resources:
# docker volume rm lab-share-volume
# docker network rm lab-share-network
```

`docker volume rm` can permanently destroy data if no backup exists. `docker network rm` can be rejected if containers/endpoints still use the network. Never run `docker volume prune`, `docker system prune`, or force-remove resources on a shared host just to clean up an exercise.

## 10. Trying Two Projects Sharing an External Resource

This optional extension demonstrates how **sharing an external volume** differs from **sharing a project**. Run this only if you completed Lab B and have not yet deleted `lab-share-volume`/`lab-share-network`.

Create `compose.peer.yaml`:

```yaml
services:
  reader:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: shared_data
        target: /data
        read_only: true
    networks:
      - shared_net

volumes:
  shared_data:
    external: true
    name: lab-share-volume

networks:
  shared_net:
    external: true
    name: lab-share-network
```

Start project `peer-lab`:

```bash
docker compose -p peer-lab -f compose.peer.yaml up -d
docker compose -p peer-lab -f compose.peer.yaml exec -T reader \
  cat /data/marker.txt
docker network inspect lab-share-network
```

`reader` can read `from-external` written by `external-lab`, because both reference **the same Docker volume name on the same Engine**. `read_only: true` prevents writes through `reader`'s mount, yet does not make the backend immutable; another writer can still modify the data.

**Lifecycle test:** even if you run:

```bash
docker compose -p external-lab -f compose.external.yaml down --volumes

# peer-lab remains a separate project and continues referencing the resources.
docker compose -p peer-lab -f compose.peer.yaml ps
docker compose -p peer-lab -f compose.peer.yaml exec -T reader \
  cat /data/marker.txt
```

`external-lab` Compose does not delete the external volume/network. Container `reader` can still read the file while both resources exist and the backend is healthy.

Finally stop the peer project:

```bash
docker compose -p peer-lab -f compose.peer.yaml down
docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

External resources remain governed **outside both Compose projects**. If you do not want to delete lab data yet, stop at the inspect step; if deleting, follow the confirmation steps in section 9.5.

### 10.1. Do Not Use a Shared Volume as a Database Cluster

Having two containers attach the same volume does not guarantee:

- Two writers can update the same files without race conditions.
- Two database instances can share one data directory for concurrent writes.
- Volume data is replicated, backed up, or auto-recovered if the host fails.
- File ownership, UID/GID, and process permissions match.

A common pattern is **one writer and multiple readers** when the application supports suitable consistency and file locking. Databases need replication/failover per their DBMS design rather than shared volume mounts.

## 11. External Networks Across Multiple Projects: DNS and Security

Example of two projects sharing `shared-backend`:

```yaml
# Provider project; network illustration snippet.
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      shared_net:
        aliases:
          - learning-api

networks:
  shared_net:
    external: true
    name: shared-backend
```

```yaml
# Consumer project; network illustration snippet.
services:
  client:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - shared_net

networks:
  shared_net:
    external: true
    name: shared-backend
```

When both projects run on the same Engine, use **the exact existing network**, and the server listens on port 8080, `client` can call `http://learning-api:8080` as Docker DNS resolves the alias.

Understand the limits:

1. Network aliases work **within that network**, not as public DNS hostnames.
2. Duplicate aliases across multiple endpoints can cause unstable resolution; use team-managed service names.
3. Joining a shared network widens the internal connectivity surface. Design separate auth, TLS, secrets, and network access policies.
4. `ports:` is unnecessary for traffic between containers on the same network, yet omitting published ports **does not guarantee all other clients are blocked**.
5. A bridge network named `shared-backend` on host A differs from one with the same name on host B; multi-host networking or managed service endpoints are required.

### 11.1. Why Shouldn't Every Project Share One Default Network?

Compose-created default networks aim for per-project isolation. Forcing every project onto one giant shared network can cause:

- Unrelated services to see each other's internal ports.
- Common service names like `db`, `api`, or `redis` to collide.
- Difficult access control when multiple teams deploy independently.
- Network outages or subnet/driver changes to impact many projects.

Share networks only when genuine connectivity is needed, with explicit join permissions and managed naming/routing.

## 12. `external` Does Not Solve Multi-Engine or Cross-Host Problems

`external: true` is solely a **resource lookup declaration**. It is not:

- An automatic overlay network.
- A file replication tool.
- A guarantee of data durability across host loss.
- An automatic permission/authorization mechanism.
- A registry distributing Docker volumes the way images are distributed.

Suppose host A and host B both have `lab-share-volume` using the ordinary `local` driver. They can contain completely different files. Even if Compose `up` on B succeeds and the container turns healthy, the app may have initialized an empty dataset — **not proof that A's data was transferred**.

For migrations:

| Need | Additional solution required |
|---|---|
| Move app files from A to B | Backup/restore or copy tools verifying checksums, permissions, and consistency |
| Database availability across node changes | Native replication/managed database, failover, and cutover plan |
| Multiple nodes sharing one backend | Remote/shared storage designed with proper access modes/locking |
| Connect services across multiple hosts | Overlay network/service discovery/ingress or infrastructure-appropriate routing |
| Survive node loss without data loss | Off-node backups, replication, snapshots, and restore drills per RPO/RTO |

Never run `tar` directly on an active database data directory assuming a consistent copy. When changing storage backends, follow the application and storage provider's runbooks.

## 13. Using Environment Variables and Override Files Without Accidentally Changing Ownership

Configurations often differ across dev/staging/production. For instance, production may use an external volume while dev uses a Compose-managed volume. When combining Compose files, inspect the **final post-merge result**:

```bash
# Syntax example; requires both files to actually exist.
docker compose -f compose.yaml -f compose.prod.yaml config
```

Do not read individual files in isolation and guess which storage source Compose will use. Specifically inspect `volumes`, `networks`, `external`, `name`, `ports`, `driver`, and `driver_opts`.

Example requiring an external volume name from the environment:

```yaml
volumes:
  data:
    external: true
    name: ${DATA_VOLUME_NAME:?DATA_VOLUME_NAME_must_be_set}
```

`:?` requires `DATA_VOLUME_NAME` to have a non-empty value, otherwise Compose errors when processing configuration. This example works only if you supply the variable and the external volume with that name already exists. **Inspect the real post-interpolation name with `docker compose config`** to avoid pointing at the wrong environment's volume.

**Distinction:** variables used for Compose configuration interpolation are processed when Compose reads the file; `environment:` supplies variables to **processes inside the container**. They do not automatically share values or lifecycles.

## 14. Security and Multi-Project Operations

| Situation | Risk | Handling principle |
|---|---|---|
| External volume holds sensitive data | Services mounting it can read data | Least privilege, mount read-only when possible, UID/GID, encryption, and backups |
| External network spans multiple projects | Expands access surface to internal services | Network segmentation, auth/TLS, service/alias naming conventions |
| Existing resource has wrong backend | Compose `up` may use wrong data/network | Inspect driver, options, subnet, and owner before deploy |
| Multiple writers mount same volume | Race conditions, corruption | Single-writer/locking or proper replication |
| Deleting project with `down -v` | Managed named volume data can be deleted | Backups, verify ownership, inspect diff/config |
| External resource deleted outside Compose | Dependent projects fail | Approved change runbooks, consumer inventory |
| Resource names lack prefixes | Easy collisions across projects | Naming conventions, do not confuse `name` with `external` |
| Same resource name on multiple Engines | False expectation of shared data | Check Docker context, driver/backend, migration |

### 14.1. Establish a Clear Lifecycle Owner

For external resources, organizations should define:

- Who can **create and modify** the volume/network?
- Who can **attach** containers to the network and **mount** the data?
- Who is responsible for **backups, restore testing, retention, and rotation** (if applicable)?
- Who monitors **capacity, latency, errors, and storage backends**?
- Which Compose projects depend on it and who must be notified of changes?
- Who is allowed to **delete** the resource and what evidence is required beforehand?

Writing `external: true` in YAML does not implement any of the governance controls above on its own.

## 15. Troubleshooting by Symptom and Cause

| Symptom | Common cause | Resolution |
|---|---|---|
| `up` says external volume does not exist | Wrong name, not provisioned, or connected to wrong Engine | `docker context show`, `docker volume inspect`, provision in right place |
| `up` says external network does not exist | Network not created or wrong name/Engine | `docker network inspect`, check deployment target |
| External volume with `driver` fails validation | Mixing `external` with resource-creation attributes | Keep driver/options in out-of-band provisioning workflow |
| Managed resource receives project prefix | No explicit `name` set | Check `docker compose config` and real name |
| Set `name`, yet `down -v` still deleted it | Volume not declared `external` | Distinguish `name` from ownership, restore backup, fix lifecycle |
| `down` leaves managed volume behind | Named volumes are kept by default | Normal behavior; clean up only intentionally |
| `down -v` did not delete external volume | Compose does not own that resource | Follow external resource governance runbook |
| `down` fails to delete managed network | Other endpoints/containers still attached | Inspect endpoints; avoid force-deleting |
| Two projects share volume, yet contents get overwritten | Uncoordinated multiple writers | Enforce read-only/permissions, single-writer, or app locking |
| DNS on shared network routes wrong | Duplicate aliases or service names | Plan aliases, inspect network |
| Same external name on new server has empty data | Local volumes are per-Engine | Backup/restore/replicate; verify backend |
| External networks with same name on two hosts don't connect | Bridge scope is single-host | Overlay/multi-host networking or service endpoints |
| Resource lacks Compose labels | Resource created outside Compose | Identify owner from IaC/inventory; do not require Compose labels |
| Bind mount remains after `down -v` | Data lives on host path | Manage host filesystem via separate procedure |
| Data lost after operator ran `docker volume rm` | `external` does not block out-of-band commands | Restore from backup; add permissions/approval/retention |
| `up` succeeds, yet service reads wrong data | Wrong mount target, wrong volume, permission/schema mismatch | Inspect `.Mounts`, app, and backend; don't rely solely on `ps` |

### 15.1. Priority Inspection Commands

```bash
# Read active configuration and Docker Engine.
docker context show
docker compose config
docker compose ps -a

# Read real resources on the Engine.
docker volume ls
docker network ls

# Replace with real resources from config and ls.
docker volume inspect TEN_VOLUME
docker network inspect TEN_NETWORK

# Replace with existing container name/ID.
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'
docker inspect TEN_CONTAINER --format '{{json .NetworkSettings.Networks}}'
```

If using `-f` or `-p` during `up`, pass the **exact same parameters** when running `config`/`ps`/`down`. A `docker compose config` without `-f` may read different files than the earlier deployment command.

## 16. Pre-Deploy or Pre-Delete Checklist

1. Identified the project, Docker context, and where the Docker Engine runs?
2. Read `docker compose config` **after merging/environment variables**?
3. Cross-checked logical `volumes/networks` names against real Engine names?
4. Verified which resources Compose creates and which are `external: true`?
5. Checked for any case where only `name` was set while assuming `external`?
6. Confirmed external resources already exist with the right driver/options/subnet/permissions?
7. Identified whether other projects share the same external resources?
8. For shared volumes, clarified writers/readers and how data corruption is prevented?
9. For shared networks, verified service aliases, DNS, and least privilege?
10. Confirmed managed volumes hold no valuable data before running `down -v`?
11. Prepared backups, tested restores, and a rollback plan before changing storage?
12. Verified remote Docker contexts or host changes won't point resource names to different data?
13. Checked that no `prune` or bulk delete command is used out of scope?
14. Verified mount, network, and application status **after `up`**?
15. Assigned a clear owner to approve deleting external resources outside Compose?

## 17. Self-Check Questions

1. Where do Compose-managed volumes and external volumes primarily differ?
2. Do `down` and `down --volumes` have the same effect on managed named volumes?
3. Does `down` delete managed networks after stopping containers? What about external networks?
4. Does `name: shared-data` automatically make a volume external?
5. For project `shop-dev` and key `data`, what is the default managed volume name typically?
6. If an external volume does not exist, should `up` automatically create an empty volume?
7. Why cannot `external: true` be combined with `driver_opts` to request resource creation?
8. Can two projects on the same Engine share an external volume?
9. Why should two database instances never freely write to the same data directory?
10. Does one consumer mounting read-only prevent another writer from modifying the volume?
11. Does a shared external network automatically provide authentication or TLS for services?
12. What error can happen when two projects share a network and duplicate the `api` alias?
13. Do external bridge networks with the same name on two Docker hosts automatically connect?
14. Does an external named volume with the `local` driver automatically have backups on host failure?
15. Why must `docker volume ls`/`inspect` be run under the right Docker context?
16. Is an external resource lacking Compose labels a provisioning error?
17. Why should you not clean up everything with `docker system prune` after `down`?
18. How do you verify that `name`/`external` interpolated properly from override files?
19. When project B still uses an external volume, what should `down -v` on project A do to that volume?
20. Who must own provisioning, migration, backups, and deletion of shared volumes/networks?

### Reference Hints

- **Questions 1–3:** Compose manages the lifecycle of managed resources; `down` preserves named volumes, `down -v` can delete them; managed networks are typically removed, external ones are kept.
- **Questions 4–7:** `name` sets the resource name, not `external`. External resources must pre-exist and do not configure driver/options at `up`.
- **Questions 8–10:** Volumes can be shared on the same Engine, yet multiple writers must coordinate; a read-only mount restricts writes only through that container's mount.
- **Questions 11–14:** Shared networks do not replace auth/TLS, and aliases can collide. Bridge networks do not connect cross-host automatically; external local volumes do not auto-backup or replicate.
- **Questions 15–17:** All lookups belong to the Docker Engine/context; labels are not the sole source of truth; pruning can delete resources outside your intended scope.
- **Questions 18–20:** `docker compose config` reveals the final configuration, and `down -v` does not delete external volumes; operations teams must have clear owners/runbooks for shared resources.

**Conclusion:** The deciding factor is not whether a resource name has a prefix, but **whether Compose is responsible for provisioning/deleting it or merely using an external resource**. For managed volumes/networks, Compose creates and handles them per the project lifecycle; for `external: true`, resources must be provisioned beforehand and are preserved on `down`, including `down --volumes`. Reading `name`, `external`, the Docker context, and actual state via `inspect` accurately lets teams share resources across multiple projects without accidentally losing data or disrupting networks.
