# Setting Hostname, Labels, and Container Identification

Within a single Docker Engine, multiple containers may share the same image and run the same program while serving different environments or roles. To operate accurately, you must distinguish **container ID**, **container name**, **hostname inside the container**, **labels**, and **names used for network discovery**. These identifiers serve different needs: pinpointing the exact administrative object, describing function or origin, routing network traffic, and correlating logs with deployments.

This lesson belongs to the **Runtime Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. These concepts support Docker Engine architecture, images, containers, networking, volumes, and tools like Dockerfile, BuildKit, and Compose. They also help manage multiple instances during deployment, filter containers during incident response, and attach metadata for observability, resource governance, and supply chain security.

## 1. Five Identification Forms to Distinguish

| Property | What does it belong to? | How to set/query | Primary purpose |
| --- | --- | --- | --- |
| **Container ID** | Container object created by Docker Engine | Auto-generated; `docker inspect --format '{{.Id}}' ...` | Unambiguously identify the object in the Engine |
| **Container name** | Administrative name managed by Docker | `docker run --name ...`; `docker rename ...` | Run management commands with a memorable name |
| **Hostname** | Host node name seen by processes inside the container | `docker run --hostname ...`; `hostname` | Identify runtime host at the application OS level |
| **Container labels** | Key/value metadata attached to the container | `docker run --label ...`; `docker inspect` | Categorize, search, manage, and observe |
| **Network alias / service name** | Name resolved within a configured Docker network | `--network-alias`, Compose service name, network aliases | Allow containers to locate one another over DNS/network |

In addition, **image name/tag/digest** identifies the image used to create containers; it is not the unique name of a running container. For example, two containers `api-a` and `api-b` can both use `nginx:alpine`, while having **two different container IDs** and distinct hostnames.

```mermaid
flowchart LR
    IMG["Image nginx:alpine"] --> A["Container ID A"]
    IMG --> B["Container ID B"]
    A --> AN["Docker name: api-a"]
    A --> AH["Hostname: node-a"]
    A --> AL["Labels: team, env, role"]
    B --> BN["Docker name: api-b"]
    B --> BH["Hostname: node-b"]
    A --> NA["Docker network: name / alias"]
    B --> NA
```

**Key takeaway:** a Docker name, a hostname, and a DNS name may happen to match by coincidence, yet they should never be treated as a single property.

## 2. Container ID: Engine-Assigned Identity

When creating a container, Docker generates a long identifier for the object. In `docker ps`, the `CONTAINER ID` column normally shows a **shortened prefix** for readability; `docker inspect` can display the full ID.

```bash
docker ps
docker ps -a

# View full ID of container named app-demo
docker inspect --format '{{.Id}}' app-demo
```

Important points:

- The ID belongs to the **container object**, not the image. One image can instantiate many containers with different IDs.
- `docker stop`, `docker start`, and `docker restart` operate on the **same container object**, so the ID does not change.
- Removing a container and creating a new one—even reusing **the same name and image**—produces a **new ID**.
- `docker rename` changes the name without changing the ID.
- IDs should only be compared within the relevant Engine/container context; do not adopt the first few characters as a long-term business identifier.

When recording operational logs, include **container ID + timestamp + Engine/context + service or release**. Logging only a short ID without environment details makes later tracing difficult, especially when containers are recreated frequently.

### Distinguishing container ID from image ID/digest

```bash
docker inspect --format 'container_id={{.Id}} image_id={{.Image}}' app-demo
docker image inspect --format '{{.Id}}' nginx:alpine
```

The `.Image` field on a container object refers to the image ID used when the container was created. Meanwhile, `.Config.Image` holds the image reference recorded in startup configuration, such as `nginx:alpine`. An image tag can later be updated to point to a new image, while existing containers do not automatically switch to that new image.

## 3. Container Name: Administrative Name in Docker Engine

A container name is the string Docker CLI and Docker Engine use to reference a container without typing its ID.

Example:

```bash
docker run -d --name api-gateway nginx:alpine
docker ps --filter "name=^/api-gateway$"
docker inspect --format '{{.Name}}' api-gateway
```

In `.Name` from `docker inspect`, the name typically has a leading `/`, such as `/api-gateway`. That is how Docker formats it in API responses; on the CLI, enter `api-gateway`.

If `--name` is omitted, Docker automatically assigns a readable random name. Auto-generated names are handy for quick tests, yet should not be relied upon for systems requiring predictable names.

### Naming rules

- Within a single Docker Engine, two containers **cannot share the same container name** simultaneously. Stopped containers that have not been deleted still retain their names.
- Either container ID or container name works in most commands like `docker logs`, `docker stop`, `docker exec`, and `docker inspect`.
- Container names are scoped to the **targeted Engine**; two separate Docker Engines can each have a container named `api-gateway`.
- Choose short, consistent, easily searchable names; avoid embedding secrets or personal data in names.

Creating a new container with a conflicting name produces:

```text
Conflict. The container name "/api-gateway" is already in use ...
```

Inspect the existing container first, then decide whether to stop/remove it, rename it, or pick a different name. Never run `docker rm -f` blindly without checking what workload the existing container is performing.

### Renaming an existing container

```bash
docker rename api-gateway api-gateway-blue
docker inspect --format 'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' api-gateway-blue
```

`docker rename` changes the **administrative name**; it **does not automatically alter the container ID, configured hostname, or labels**. Monitoring systems, DNS entries, or external scripts referencing the old name may need updating. Do not assume renaming changes how the application is discovered over the network.

Changing an identification attribute does not mean deploying a new version: Docker keeps running the same processes, image, and remaining container configuration.

## 4. Hostname: Name Seen by Processes Inside

On Linux, hostname belongs to the **UTS namespace**. Docker normally gives each container its own UTS namespace and allows specifying the node name with `--hostname` (`-h`).

```bash
docker run -d \
  --name reporting-api \
  --hostname report-node-01 \
  alpine:3.21 sleep 600

# Observe hostname from inside the container
docker exec reporting-api hostname

# View hostname stored in Docker container config
docker inspect --format '{{.Config.Hostname}}' reporting-api
```

In this example, `hostname` is expected to print `report-node-01`. If `--hostname` is not specified, Docker uses a runtime default, commonly related to the container's short ID on Linux; **do not depend on this default format in application logic**.

The hostname can appear in logs, shell prompts, OS utility outputs, or applications displaying the current node name. However:

- Hostname **is not the container name**: `reporting-api` and `report-node-01` serve different roles.
- Hostname **is not the image name** and does not indicate the image version.
- Hostname **is not automatically a public DNS entry** and does not imply another service on any network can resolve it.
- `.Config.Hostname` reflects the recorded configuration; if a running application has sufficient privileges to alter the hostname inside its UTS namespace, live `hostname` output and `inspect` config may diverge.
- For Linux containers on Docker Desktop, the UTS namespace belongs to the Engine's Linux environment, typically inside a Linux VM—not the user's macOS/Windows host OS hostname.

### How do hostname and domain name differ?

Docker can accept a domain name via `--domainname` in supported configurations. However, a Linux **UTS domain name** is not equivalent to registering a searchable DNS record on the network. For applications to reach one another using a specific hostname, configure Docker networks, aliases, and/or an appropriate DNS service.

For instance, setting `--hostname api-node-1` does not create a network-wide DNS record like `api-node-1.example.com` in your organization's DNS. TLS certificate issuance also requires separately defined and validated domain names; certificate validity cannot be inferred from a container's hostname.

### Does sharing the UTS namespace make hostnames independent?

Normally each Linux container gets its own UTS namespace. When runtime options share a UTS namespace, processes in **the same UTS namespace** see the same hostname. This shows that hostname is a property of the kernel namespace used by processes, rather than a private string attached per process.

For ordinary workloads, let the runtime manage the UTS namespace and only set an explicit hostname when needed; never grant elevated privileges just to change the hostname after startup.

## 5. Labels: Structured Metadata for Classification and Querying

Docker labels are **`key=value` pairs** (string metadata) that can be attached to images, containers, and other Docker objects like networks or volumes. On containers, they are useful for describing team, environment, application, component, deployment version, or release reference.

Example creating a container with labels:

```bash
docker run -d \
  --name audit-worker \
  --hostname audit-node-1 \
  --label com.example.team=platform \
  --label com.example.environment=lab \
  --label com.example.component=worker \
  alpine:3.21 sleep 600
```

These example labels are arbitrary metadata; they **do not change access permissions, set CPU/memory limits, or configure networking**. To use them in automation, systems or scripts must read and interpret labels according to an agreed convention.

### Label key naming conventions

In multi-team environments, use an organization-controlled **reverse-DNS prefix** to avoid key collisions. For example:

```text
com.example.team=platform
com.example.environment=production
com.example.service=payment-api
com.example.owner=team-infra
```

Choose clear keys, consistent value catalogs, and separate declarative metadata from dynamic runtime state. A label `com.example.environment=production` is purely declarative; it does not prove the container actually belongs to production if anyone creating containers can assign arbitrary labels.

Avoid `com.docker.*` or `io.docker.*` prefixes for custom labels because they are reserved for Docker's internal metadata. With Compose, `com.docker.compose.*` keys are managed by Compose. Standard OCI labels such as `org.opencontainers.image.version` describe artifacts/images; do not treat user-supplied strings as cryptographic provenance proof.

### Reading and filtering by label

```bash
# View all labels of a container as JSON
docker inspect --format '{{json .Config.Labels}}' audit-worker

# List containers matching an exact environment label
docker ps -a --filter "label=com.example.environment=lab"

# Select containers having a label key regardless of value
docker ps -a --filter "label=com.example.team"

# Display ID, name, and labels for comparison
docker ps -a --format "table {{.ID}}\t{{.Names}}\t{{.Labels}}"
```

By default, `docker ps` lists only running containers. Add `-a` when searching stopped containers too; otherwise you may wrongly conclude a label is absent.

Docker label filters query objects from **the Engine currently targeted by the CLI**. Identical labels can exist on multiple Engines. Therefore, filtering by label is an administrative aid, not a substitute for verifying Docker context and container IDs before executing impactful actions.

### Setting labels from a file

When many shared labels apply, the Docker CLI supports `--label-file`. Example `labels.txt`:

```text
com.example.team=platform
com.example.environment=lab
com.example.component=batch
```

Usage:

```bash
docker run -d \
  --name batch-worker \
  --label-file labels.txt \
  alpine:3.21 sleep 600
```

This file is read by the Docker CLI on **the CLI machine** when creating the container. Values from the file become container metadata visible via `inspect`; never store passwords or tokens in label files used this way.

### Can you edit labels of a running container?

Container labels are metadata set at **container creation time**. The Docker CLI provides no general `docker update --label` command to modify labels on an existing object. To update `team`, `environment`, or metadata versions under a managed workflow, you normally **create a new container** with the desired configuration.

`docker rename` does not alter labels; `docker restart` also does not re-read labels from an updated Dockerfile or Compose config. In deployment workflows, update the source definition and recreate the container when needed.

## 6. Distinguishing Image Labels from Container Labels

Dockerfile has the `LABEL` instruction to add metadata to an **image**:

```dockerfile
FROM alpine:3.21

LABEL org.opencontainers.image.title="example-worker" \
      org.opencontainers.image.version="1.0.0" \
      com.example.team="platform"

CMD ["sleep", "600"]
```

Upon building, these labels become part of the image's metadata:

```bash
docker build -t example-worker:1.0 .
docker image inspect --format '{{json .Config.Labels}}' example-worker:1.0
```

When a container is created from an image, image labels are normally inherited into the container's label configuration; you can add or override same-key values with `docker run --label` at container creation. Distinguish:

| Location | Commands | Lifecycle |
| --- | --- | --- |
| **Image label** | Dockerfile `LABEL`; `docker image inspect` | Attached to a built image; changing source requires building a new image |
| **Container label** | `docker run --label` or `--label-file`; `docker inspect` | Attached to a container on creation; recreate container to change metadata |
| **Compose service labels** | `services.<name>.labels` in `compose.yaml` | Applied as container metadata when Compose creates the service |
| **Compose deployment labels** | `services.<name>.deploy.labels` (where supported) | Targets platform service level; not equivalent to container labels in every runtime |

`LABEL` **does not set the hostname**, **does not change the container name**, and **does not cryptographically secure the image**. OCI keys or internal labels help trace source/version, yet trustworthy provenance requires measures such as artifact signing, SBOMs, digest verification, and registry policies.

With BuildKit, build pipelines can inject version or revision metadata in a controlled manner into image metadata. That information serves traceability and should never contain secrets.

## 7. Network Names, Network Aliases, and Service Discovery

Docker networking governs how two containers communicate and resolve each other's names. Setting a hostname affects only the name inside the container's OS environment; finding another container by name belongs to **network and DNS infrastructure**.

### On a user-defined bridge network

Containers on the same **user-defined bridge network** can generally resolve container names and aliases via Docker's embedded DNS. Example:

```bash
docker network create app-net

docker run -d \
  --name api-backend \
  --hostname node-a \
  --network app-net \
  --network-alias internal-api \
  alpine:3.21 sleep 600

docker run -d \
  --name caller \
  --network app-net \
  alpine:3.21 sleep 600

# From the caller container, resolve names on app-net
docker exec caller nslookup api-backend
docker exec caller nslookup internal-api
```

In this example:

- `api-backend` is the Docker-managed container name.
- `node-a` is the hostname seen by processes inside `api-backend`.
- `internal-api` is the **network alias** configured so containers on the same network can query it.
- `caller` only needs the Docker name or matching alias on the network; the application does not need to know long container IDs.

The default `bridge` network and **user-defined** bridge networks differ in name-resolution behavior; do not assume this service discovery example works identically across every network mode. Docker lets a container join multiple networks with different aliases per network. A shared alias across multiple containers can also return multiple addresses; do not rely on a fixed ordering.

### Hostname is not a DNS contract

If a service needs to call an API as `internal-api`, configure an alias or use a Compose-managed service name. Never just set `--hostname internal-api` and assume any container or client outside Docker can resolve that name.

Container IP addresses can change when containers are recreated. For long-lived services, rely on **stable service names/aliases**, healthchecks, service discovery, and appropriate load balancing rather than hardcoding IPs in code.

## 8. Configuration in Docker Compose

Compose manages multiple containers by service and project. The properties below illustrate the difference among hostname, labels, and network aliases:

```yaml
services:
  api:
    image: nginx:alpine
    hostname: api-node-1
    labels:
      com.example.team: "platform"
      com.example.environment: "lab"
      com.example.component: "api"
    networks:
      app:
        aliases:
          - internal-api

  worker:
    image: alpine:3.21
    command: ["sleep", "600"]
    labels:
      com.example.team: "platform"
      com.example.environment: "lab"
      com.example.component: "worker"
    networks:
      - app

networks:
  app: {}
```

Role of each element:

| Setting | Scope of effect |
| --- | --- |
| `services.api.hostname` | Hostname inside the API container |
| `services.api.labels` | Labels on containers Compose creates for the `api` service |
| `services.api.networks.app.aliases` | `internal-api` name resolvable within the `app` network |
| `services.worker.command` | Main command keeping the demo worker alive; not an identifier |
| Service name `api` | Logical name managed by Compose for other services to reach via DNS on Compose networks |
| `com.docker.compose.project`, `com.docker.compose.service` | Compose-managed metadata linking containers to project/service |

To run from the directory containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec api hostname
docker compose exec worker nslookup api
docker compose exec worker nslookup internal-api
docker compose down
```

`docker compose config` previews the merged and interpolated Compose configuration before creating containers. `docker compose down` stops and removes containers and networks created by the project per Compose rules; this example requires no persistent volumes. Run `down` only on practice projects you manage.

### Should you set `container_name` in Compose?

You can declare:

```yaml
services:
  api:
    image: nginx:alpine
    container_name: my-fixed-api
```

However, `container_name` forces a fixed Docker object name, easily collides with other projects or stale runs, and **prevents scaling multiple replicas of the same service with Compose**. If you want to deploy multiple replicas of `api`, omit `container_name`, let Compose name each replica container, and connect via the **service name**.

Likewise, `hostname` should not try to replace service discovery: multiple containers of a service may benefit from distinct hostnames for observability, while clients still call one logical service name.

## 9. End-to-End Practice with Docker CLI

This exercise demonstrates how container ID, name, hostname, labels, and network alias behave. Long commands use Bash/sh line continuation; in PowerShell, combine onto a single line or adjust continuation characters for PowerShell. Prerequisites: running Docker Engine or Docker Desktop, permission to create containers/networks, and ability to pull `alpine:3.21`.

The names `identity-lab-net`, `identity-api`, `identity-api-renamed`, and `identity-client` are reserved for this exercise. Before running, verify no critical containers or networks share those names.

### Step 1 — Create a network and containers with explicit identity

```bash
docker network create identity-lab-net

docker run -d \
  --name identity-api \
  --hostname api-node-01 \
  --network identity-lab-net \
  --network-alias api-endpoint \
  --label com.example.team=platform \
  --label com.example.environment=training \
  --label com.example.role=api \
  alpine:3.21 sleep 600

docker run -d \
  --name identity-client \
  --network identity-lab-net \
  alpine:3.21 sleep 600
```

`-p` is omitted here because only container-to-container communication on the same network is tested. Each container runs `sleep 600` to stay active long enough for practice; if 600 seconds elapse and a container exits, recreate the test container as needed.

### Step 2 — Inspect each type of information

```bash
docker ps --filter "name=identity-"
docker exec identity-api hostname

docker inspect --format \
  'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' \
  identity-api

docker inspect --format '{{json .Config.Labels}}' identity-api

docker ps --filter "label=com.example.environment=training"
```

Expected output:

- `docker exec identity-api hostname` prints `api-node-01`.
- `docker inspect` displays the full ID, name `/identity-api`, and hostname `api-node-01`.
- Labels show the three custom exercise keys (alongside any image labels present).
- Filtering by environment `training` finds `identity-api`; `identity-client` lacks this label because none was assigned.

### Step 3 — Distinguish hostname from DNS/alias names

```bash
docker exec identity-client nslookup identity-api
docker exec identity-client nslookup api-endpoint
docker exec identity-api hostname
```

On a user-defined bridge network, Docker DNS typically resolves `identity-api` and `api-endpoint` to the API container's address on that network, while the internal hostname remains `api-node-01`. These are related mechanisms serving independent purposes.

If `nslookup` is unavailable in a chosen image, use an equivalent DNS tool in an appropriate client container. Never substitute the exercise result with an assumption that setting a hostname automatically registers network-wide DNS.

### Step 4 — Rename, stop, and restart

Note the ID, then rename:

```bash
docker inspect --format '{{.Id}}' identity-api

docker rename identity-api identity-api-renamed

docker inspect --format \
  'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' \
  identity-api-renamed

docker exec identity-api-renamed hostname
docker inspect --format '{{json .Config.Labels}}' identity-api-renamed
```

You will observe that ID and hostname stay unchanged, labels remain intact, and only the administrative name changed. When accessing over the network after renaming, verify actual DNS/alias records rather than assuming the old administrative name still works.

Continue:

```bash
docker stop identity-api-renamed
docker start identity-api-renamed

docker inspect --format \
  'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' \
  identity-api-renamed
```

After `stop`/`start`, the container keeps its ID, name, configured hostname, and labels. Name, ID, and labels change only via explicit mechanisms, not automatically on every application restart.

### Step 5 — Clean up exercise resources

```bash
docker rm -f identity-client identity-api-renamed
docker network rm identity-lab-net
```

`rm -f` should target **only these two test containers**. If you picked different names from the guide, verify with `docker ps -a` and delete only the right objects; never run bulk deletion by label filters in environments holding real data.

## 10. Troubleshooting Unexpected Identification Behavior

| Symptom | Possible cause | How to verify and resolve |
| --- | --- | --- |
| `docker run --name ...` reports name already in use | Another container, including an `exited` one, holds the name | `docker ps -a`; locate exact ID, rename, or manage lifecycle per procedure |
| `docker exec NAME hostname` returns a name other than `NAME` | Container name and hostname are independent attributes | `docker inspect --format '{{.Config.Hostname}}' NAME` |
| `docker ps --filter label=...` finds no container | Filter targeting wrong Engine, typo in key/value, stopped container, or label not applied at creation | `docker context show`, `docker ps -a`, inspect `.Config.Labels` |
| Changed hostname yet other apps cannot connect by that hostname | Hostname does not automatically register DNS records across all networks | Check user-defined network, service name, and `--network-alias` |
| `container_name` conflict when running two Compose projects | Container names must be unique per Engine | Let Compose auto-name containers by project/service |
| `docker restart` still shows old labels | Labels are set at container creation; restart does not update metadata | Update configuration and recreate the container |
| Deleting/recreating a container changes the ID | New container is a separate object | Use service identity/labels to group deployments; use ID to track instances |
| Container has label `production` yet actually runs in test | Labels are user-declared metadata | Cross-check context, Engine, pipeline, and actual permissions |
| Two Docker Engines both have a container named `api` | Names are unique only within each Engine | Always confirm Docker context/daemon before taking action |
| Image label edited in Dockerfile yet old container unchanged | Old container is not automatically recreated after building a new image | Build and deploy a new container from the desired version |

**Analysis example:** if operators see `host=api-node-01` in a log, they still cannot tell which container produced it system-wide. Add Engine or cluster, service/project, container ID, timestamp, and release metadata. Container name or hostname alone is insufficient to trace across multiple deployments.

### Quick read commands during investigation

```bash
docker context show
docker ps -a
docker inspect --format '{{.Id}}' identity-api
docker inspect --format '{{.Name}}' identity-api
docker inspect --format '{{.Config.Hostname}}' identity-api
docker inspect --format '{{json .Config.Labels}}' identity-api
docker inspect --format '{{json .NetworkSettings.Networks}}' identity-api
```

Replace `identity-api` with an **actual container name or ID**; read commands will fail if the container has already been deleted or renamed. `docker inspect` reflects metadata and network state managed by the daemon, whereas running `hostname` inside the container reveals the kernel value seen by processes.

## 11. Naming and Metadata Conventions in Operations

For systems spanning multiple applications, environments, and pipelines, design a **naming and labeling convention** before scaling deployments.

Example metadata set:

| Attribute | Illustrative value | Operational use |
| --- | --- | --- |
| `com.example.service` | `orders-api` | Associates instances with a service |
| `com.example.environment` | `staging` | Classifies environment |
| `com.example.team` | `platform` | Owning unit |
| `com.example.release` | `2026.11.30-rc1` | Groups by rollout batch |
| `org.opencontainers.image.revision` | Release commit hash | Traces build source when populated by trusted pipeline |
| Container ID | Assigned by Docker | Exact instance identification |
| Hostname | `orders-node-2` | Value displayed by apps inside container |
| Compose service | `api` | Logical name for containers in project to connect |

These keys are illustrative conventions. Real choices must align with your logging stack, registry, CI/CD, and orchestrator. Never place secrets, tokens, passwords, private keys, or personal data in labels, hostnames, or container names: these fields can appear in `docker inspect`, operational reports, and monitoring tools.

Labels help locate groups of instances, yet **self-declared labels must not be treated as trusted proof of access rights or image provenance**. For supply chain security, verify image digests, registry origins, signatures, build provenance attestations, and authorization policies. For resource governance, use cgroups and `--cpus`, `--memory`, or equivalent Compose settings; labels describe rather than enforce limits.

In automation, avoid relying on random names or truncated IDs; prefer a stable logical name for routing such as Compose service, and full container IDs for tracking individual instances. Before stopping or removing containers filtered by label, double-check **context, exact ID list, and blast radius**.

## 12. Self-Check Questions

1. How do container ID and container name differ in creation, mutability, and uniqueness scope?
2. Can one `nginx:alpine` image produce two containers with different hostnames, names, and labels? Why?
3. After running `docker rename` on a container, which attributes are expected to remain unchanged?
4. Does `--hostname web-01` automatically create a public DNS record so clients outside Docker can reach the container?
5. Why are container names and `--network-alias` usually better than static IPs for containers on user-defined networks?
6. How do `docker ps` and `docker ps -a` differ when filtering containers by label?
7. How does a label declared in a Dockerfile differ from a container label? Does changing a Dockerfile `LABEL` update old containers?
8. Why is `docker restart` not the way to apply an updated label or image version in configuration?
9. In Compose, why can setting a fixed `container_name` make scaling a service difficult?
10. Why should `com.example.environment=production` never be used as the sole proof that a container is running in production?
11. If an application logs its hostname, what additional details should be included to trace instances across deployments?
12. When encountering a duplicate container name error, why must you verify the daemon/context before deleting the existing container?

**Key points to remember:** **container ID** identifies the exact Docker object; **container name** supports administration; **hostname** is the name seen by processes at runtime; **labels** describe and classify metadata; and **service name/network alias** lets containers discover one another on configured networks. Combining these attributes properly enables consistent deployments, clear observability, and fewer operational mistakes in Docker.
