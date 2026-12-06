# Evaluating the impact of fixed resource names on isolation

Docker Compose allows running the same application configuration multiple times, such as for two developers sharing a test host or for parallel CI jobs. How independent each run actually is depends heavily on the **project name** and how containers, networks, and volumes are named. When fixed names are placed in the wrong spots, two projects can collide, fail to start, or share data even when the designer assumed they were isolated.

This lesson belongs to the **Projects and Identifiers** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Through hands-on examples, we will evaluate project-generated names against fixed names, identify the scope of shared resources, and choose an appropriate naming strategy for development and integration-test stacks containing services, networks, volumes, environment variables, healthchecks, secrets, and persistent data.

## 1. How does a project name create a boundary?

Compose treats a group of related services and resources as a **project**. The project name distinguishes two deployments of the same configuration on the **same Docker daemon**. When you let Compose auto-name resources, the project name is typically used as a prefix or label to identify project-managed containers, networks, and named volumes.

Consider a configuration declaring service `api` and volume `data`, with no fixed names:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - data:/data

volumes:
  data:
```

If you run the same file under two project names:

```bash
docker compose -p blue -f compose.yaml up -d
docker compose -p green -f compose.yaml up -d
```

Docker Compose V2 normally creates distinct names:

| Resource type | Project `blue` | Project `green` |
| --- | --- | --- |
| Container for service `api` | `blue-api-1` | `green-api-1` |
| `default` network | `blue_default` | `green_default` |
| Named volume `data` | `blue_data` | `green_data` |
| Compose project management label | `com.docker.compose.project=blue` | `com.docker.compose.project=green` |

Container names can vary under compatibility mode or different deployment versions; the core point is that **Compose separates resources by project**. Most `docker compose ps`, `down`, and `logs` operations target the exact project selected, provided the operator uses the matching configuration, context, and project name.

Important notes:

- This is a **resource management boundary in Compose**, not an absolute security sandbox. Containers granted Docker socket access, host volume mounts, special network/host modes, or broad system privileges can still bypass project-level separation.
- Project names are meaningful only within the scope of the **Docker daemon/context the CLI is connected to**. Two different daemons have separate resource namespaces. Two terminals on the same machine can talk to different daemons if different contexts are selected.
- Sharing the same project name can cause two sets of Compose files to accidentally treat each other's resources as the same project. Project names must therefore be kept independent when running concurrently.

## 2. How project names are determined and their precedence

In Docker Compose V2, the typical precedence order is:

1. Command-line option `-p` or `--project-name`.
2. Environment variable `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` field in the Compose configuration; when using multiple `-f` files, the last value in merge order applies.
4. Project directory name resolved from the configuration path.
5. Working directory name if no configuration path is available to derive from.

Example:

```yaml
name: billing-dev

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
```

Running `docker compose -p billing-test up -d` uses project `billing-test`, overriding `name: billing-dev`. In CI, prefer `-p` to assign a distinct name per job/run; in fixed development projects, `name:` helps the whole team use a predictable name. Changing the project name between runs typically creates a **new set of containers, networks, and named volumes**, rather than migrating data from the old project automatically.

Project names should consist of lowercase letters, digits, hyphens, or underscores, starting with a lowercase letter or digit. Avoid reusing names across parallel jobs and do not change names arbitrarily when volume data must persist across `up`/`down` cycles.

## 3. Where can "fixed names" disable the project prefix?

Certain Compose keys use the exact name provided and **do not automatically prepend a project prefix**. These are key items to inspect during YAML review:

| Declaration | Resource name created or used | Impact on isolation |
| --- | --- | --- |
| No `container_name` declared | Container auto-named by Compose using project/service/replica | Projects can run the same service without container name collisions. |
| `container_name: shared-api` | Container named literally `shared-api` on the daemon | Two projects creating the same container name collide; the service cannot scale beyond one container when `container_name` is used. |
| `networks: private: {}` | Managed network typically named `<project>_private` | Creates a separate network per project by default. |
| `networks.private.name: shared-net` | Network named literally `shared-net` | Loses the project prefix; risks name collisions or ownership conflicts across projects. |
| `volumes: data: {}` | Managed named volume typically named `<project>_data` | Two projects keep data isolated via default volume names. |
| `volumes.data.name: shared-data` | Volume named literally `shared-data` | Risks shared data references or ownership warnings/conflicts. |
| `external: true` on network/volume | References a pre-existing resource outside the project lifecycle | **Intentional** sharing; Compose neither creates nor deletes external resources on `down`. |
| Bind mount `./data:/var/data` | Host path resolved from configuration/runtime environment | Another project can mount the exact same directory; project names do not partition host paths. |
| `ports: ["8080:80"]` | Same port `8080` on the same host IP | Only one process/container can bind the same IP, protocol, and port at once; project prefixes do not resolve port conflicts. |

These Docker resource names are resolved within a daemon's scope. "Global" does not mean unique across every machine or Docker context; however, **within the same daemon**, container names and network/volume names follow specific identification and conflict rules.

### Service names, hostnames, and network aliases are not `container_name`

An `api` service can exist in multiple projects because Compose isolates resources by project name. On each project's private network, containers can use the service name `api` for internal communication without affecting another project's `api` service.

The `hostname` attribute sets the hostname seen inside the container; it does not replace the project name or Docker daemon `container_name`. `networks.<network>.aliases` sets DNS aliases scoped to the corresponding network; if two projects join the same **external network** and use identical aliases, name resolution can become unpredictable or return one of multiple containers. Avoid relying on shared aliases when projects require independent routing.

## 4. Illustrating collisions with fixed names

Consider a file `compose.fixed.yaml`:

```yaml
services:
  api:
    image: alpine:3.20
    container_name: demo-api
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backplane
    volumes:
      - state:/state

networks:
  backplane:
    name: demo-backplane

volumes:
  state:
    name: demo-state
```

If two teams try to run the same configuration as projects `blue` and `green` on the **same daemon**, both request:

```text
Project blue                       Project green
   │                                    │
   ├─ container_name: demo-api ◄────────┤  duplicate container name
   ├─ network name: demo-backplane ◄────┤  duplicate network name
   └─ volume name: demo-state ◄─────────┘  duplicate volume name
```

Possible consequences:

1. **Container:** Docker cannot have two containers named `demo-api` on one daemon. The second project typically fails with a duplicate name error. Even within a single project, `container_name` prevents Compose from scaling that service to multiple replicas.
2. **Network:** The name `demo-backplane` has no project prefix. For a managed network created by Compose, the CLI may warn or refuse to reuse a same-named network owned by another project due to mismatched ownership labels; do not assume two projects will share the network safely.
3. **Volume:** The name `demo-state` also lacks a project prefix. Depending on the situation, Compose may warn about an existing volume belonging to a different project or attach to the existing volume. When both mount the same volume, data can be read/written across projects. **Different project names do not guarantee data isolation if physical volume names collide.**
4. **Cleanup:** Fixed-name resources declared as **managed** can still be affected by cleanup commands run on the project that created them. In particular, `docker compose down --volumes` can delete managed volumes declared in the configuration if not held by another resource; do not rely on a fixed name to protect another project's data.

In this lesson, you **do not need to run** two projects concurrently with the fixed file just to trigger real errors. You can inspect the configuration with:

```bash
docker compose -p blue -f compose.fixed.yaml config --quiet
docker compose -p green -f compose.fixed.yaml config --quiet
```

Both commands validate syntax, **not resource creation conflicts at runtime**. When analyzing a full configuration, check `container_name`, `networks.*.name`, and `volumes.*.name` directly alongside actual daemon state. Do not treat a passing `config --quiet` as proof that two projects can run side by side.

## 5. Control lab: two projects with auto-generated names and isolated data

Use a dedicated practice Docker daemon and a fresh directory containing no other Compose files. Create `compose.yaml`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - state:/state

volumes:
  state:
```

No `container_name`, network `name`, or volume `name` is set. Create two independent projects:

```bash
docker context show
docker compose -p lab-a -f compose.yaml config --quiet
docker compose -p lab-b -f compose.yaml config --quiet

docker compose -p lab-a -f compose.yaml up -d
docker compose -p lab-b -f compose.yaml up -d

docker compose -p lab-a -f compose.yaml ps
docker compose -p lab-b -f compose.yaml ps
```

Write different data from the two containers:

```bash
docker compose -p lab-a -f compose.yaml exec -T app sh -c 'printf "alpha\n" > /state/owner.txt'
docker compose -p lab-b -f compose.yaml exec -T app sh -c 'printf "beta\n" > /state/owner.txt'

docker compose -p lab-a -f compose.yaml exec -T app cat /state/owner.txt
docker compose -p lab-b -f compose.yaml exec -T app cat /state/owner.txt
```

Project `lab-a` is expected to read `alpha`, while `lab-b` reads `beta`. This is practical proof that each project uses its own volume, even though the service and in-container mount path are identical.

Inspect resources and identifying labels:

```bash
docker volume inspect lab-a_state
docker volume inspect lab-b_state

docker network ls --filter label=com.docker.compose.project=lab-a
docker network ls --filter label=com.docker.compose.project=lab-b

docker volume ls --filter label=com.docker.compose.project=lab-a
docker volume ls --filter label=com.docker.compose.project=lab-b
```

Compose V2 normally creates `lab-a_default`, `lab-b_default`, `lab-a_state`, and `lab-b_state`. The `com.docker.compose.project` label helps inventory Compose-managed resources. However, labels are not a security authorization mechanism; the Docker daemon still retains permission over all resources within its granted scope.

Tear down both stacks while keeping data for the next practice step:

```bash
docker compose -p lab-a -f compose.yaml down
docker compose -p lab-b -f compose.yaml down

docker volume inspect lab-a_state
docker volume inspect lab-b_state
```

A standard `down` cleans up containers and networks, **without deleting named volumes**. If brought back up with the exact `-p` and file, `owner.txt` is still present. To remove the lab volumes as well, confirm the data is no longer needed and backed up if appropriate before running `down --volumes` or deleting specific identified volumes. Do not run global `docker volume prune` or `docker system prune` just to clean up two sample projects.

## 6. When is sharing a fixed name intentional?

Not every case of resource sharing is wrong. For example, a central reverse proxy might connect to multiple stacks over an external network; two services might deliberately exchange files through an external volume. The key is that **ownership and scope must be explicit in the design**, not accidental consequences of duplicate names.

Instead of pretending a fixed-name resource belongs exclusively to each project, explicitly declare `external: true` when the resource is managed outside the current Compose project:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared_state:/share

volumes:
  shared_state:
    external: true
    name: compose-demo-shared-v12
```

In this `compose.external.yaml` file, each project still gets its own container and default network, yet mounts the same named volume `compose-demo-shared-v12`. Because it is marked `external: true`, Compose **does not create** the volume if missing and **does not delete** it during `down`, even with `down --volumes`.

### Testing controlled volume sharing

Run only on a practice daemon. **First check** whether `compose-demo-shared-v12` already exists:

```bash
docker volume inspect compose-demo-shared-v12
```

If that command succeeds, **do not reuse that name**: pick a different practice name and update both commands and the Compose file consistently to avoid overwriting unintended data. If it reports no such volume, you can create a fresh volume for this lesson:

```bash
docker volume create --label practice=project-identifiers-008 compose-demo-shared-v12

docker compose -p share-a -f compose.external.yaml up -d
docker compose -p share-b -f compose.external.yaml up -d

docker compose -p share-a -f compose.external.yaml exec -T worker sh -c 'printf "from-a\n" > /share/note.txt'
docker compose -p share-b -f compose.external.yaml exec -T worker cat /share/note.txt
```

Project `share-b` will see `from-a`: this is **intentional sharing**. If real applications concurrently write to the same file or database, locking mechanisms, application protocols, or safe access patterns are required. Named volumes do not resolve concurrent write conflicts on their own.

Clean up both projects while retaining the external volume:

```bash
docker compose -p share-a -f compose.external.yaml down
docker compose -p share-b -f compose.external.yaml down
docker volume inspect compose-demo-shared-v12
```

Only when you confirm this volume was **created by this lab, has no remaining containers attached, and holds disposable data**, run `docker volume rm compose-demo-shared-v12`. `down` will not manage the external volume's lifecycle for you.

Similarly, a fixed network intended for multiple projects can be pre-created via `docker network create` and referenced by each project:

```yaml
networks:
  edge:
    external: true
    name: organization-edge
```

This is a design decision that **reduces network isolation**, because containers on the same network can see each other's addresses or services depending on configuration and security policies. Clearly specify service/alias names, authorized accounts, and who owns network creation/deletion. Do not use a shared network merely to bypass duplicate name errors across two projects.

## 7. Risks outside Docker resource names: ports, paths, and secrets

Even with auto-generated names for all containers, networks, and volumes, two stacks can still affect each other through the following resources:

### Host ports

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Two projects publishing `127.0.0.1:8080` on the same host/daemon normally cannot run simultaneously because the port is occupied. Solutions include using different host ports, letting Docker assign dynamic host ports when suitable, or using internal network connectivity without publishing host ports in integration tests. **Changing the project name does not resolve port conflicts.**

### Bind mounts and host paths

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./runtime-data:/data
```

If two projects run from the same configuration directory, both typically share `./runtime-data` on the host; that is not a project-prefixed named volume. To separate data, provide separate working directories or separate mount paths per project; verify resolved paths by inspecting the interpolated configuration. With Docker Desktop or remote daemons, also understand which host filesystem is actually mounted by the daemon.

### Secrets, configurations, and DNS identifiers

- Two projects using the same secret file path or environment variable source can access the same **host secret source**; a project prefix does not automatically create separate copies or permissions. Use secret stores, access permissions, and distinct value sets per environment.
- Services with the same name resolve independently on separate networks. When sharing an external network or shared aliases, enforce explicit DNS and routing rules to avoid connecting to the wrong environment.
- `healthcheck`, `depends_on`, and startup ordering only coordinate service lifecycles; **they do not create data or network isolation**.
- Images are shared via the Docker daemon's cache by tag/digest; two projects sharing an image does not mean they share volumes. Pin verified image digests when consistent, reproducible builds/CI are required.

## 8. Impact on scaling, updating, and cleanup

Fixed names often accumulate "operational debt" over time:

| Activity | Letting Compose auto-name | Overusing fixed names |
| --- | --- | --- |
| Running two dev branches in parallel | Two distinct project names usually get separate containers/networks/volumes | May collide on `container_name`, `networks.name`, or `volumes.name`. |
| Running multiple CI jobs on one daemon | Setting a unique `-p` per run/job prevents Compose resource collisions | Jobs may fight over the same container or read/write the same data. |
| Scaling a service (`docker compose up --scale api=3`) | Service can spawn multiple containers with auto-generated names | A service declaring `container_name` cannot scale beyond one container. |
| Changing project name | Creates a new set of resources; requires a data migration plan between old and new volumes | Fixed-`name` resources may still share the same name, causing collisions or unintended sharing. |
| `docker compose down` | Cleans up containers/networks of the target project; preserves named volumes by default | Must verify whether fixed managed resources are used elsewhere before deleting. |
| `docker compose down --volumes` | Deletes managed named volumes belonging to the project (except external) | Fixed names do not protect volumes holding another workload's data; higher risk of accidental deletion if sharing is unintentional. |

When running multiple CI jobs, generate unique project names from normalized job/run metadata, check valid length and characters, and include a post-job cleanup step. If each job needs its own database, cache, and worker, let Compose auto-create per-project named volumes and networks. If a shared cache is needed, clearly separate shared cache resources from test data and declare them `external` with an owner.

Some teams set `container_name` to conveniently script `docker exec demo-api ...`. That couples the script to a daemon-global name. With Compose, target by service and project instead:

```bash
docker compose -p lab-a -f compose.yaml exec -T app sh -c 'id'
docker compose -p lab-b -f compose.yaml logs app
```

This allows the same script to target multiple projects without claiming a fixed container name. If an external integration truly requires an unchanging name, document the daemon scope, owner, scaling limitations, and impact on parallel deployments.

## 9. Resource naming review workflow in code reviews

When reviewing a Compose file or troubleshooting cross-project interference, step through:

1. **Confirm context and project:** check `docker context show`, `docker compose config`, and how `-p`, `COMPOSE_PROJECT_NAME`, or `name:` are chosen. Prevent independent jobs from sharing a project name.
2. **Find fixed Docker names:** audit `container_name`, `networks.*.name`, `volumes.*.name`, and `external: true` resources. For each name, ask whether it is meant to be private or explicitly agreed upon as shared.
3. **Locate out-of-project sharing points:** host ports, bind mounts, secret sources, external networks, and aliases. These often cause cross-talk even when containers are separated.
4. **Assess risks and ownership:** who is allowed to create, modify, back up, and delete each resource? If an external volume holds a database, who is responsible for protecting its data?
5. **Verify in a test environment:** run two projects with different names, check `docker compose ps`, network/volume labels, mount contents, and service DNS results. Never test potential collisions against a production daemon.
6. **Standardize conventions:** use auto-generated names for private resources; use `external` when sharing is genuinely required; document fixed names, access scope, backups, and cleanup procedures.

Quick verification commands:

```bash
docker context show
docker compose -p lab-a -f compose.yaml config --quiet
docker compose -p lab-a -f compose.yaml config
docker compose -p lab-a -f compose.yaml ps -a
docker volume ls --filter label=com.docker.compose.project=lab-a
docker network ls --filter label=com.docker.compose.project=lab-a
```

`docker compose config` can print all interpolated environment values or sensitive configurations; if you only need syntax validation, use `--quiet` and avoid sending verbose output to public logs.

## 10. Checklist and self-check questions

- [ ] Each parallel environment has a distinct project name, explicitly set via `-p` or equivalent configuration.
- [ ] Standard services omit `container_name` when parallel execution or scaling is needed.
- [ ] Private networks and named volumes let Compose name them per project without forcing arbitrary fixed `name` values.
- [ ] Intentionally shared resources are marked `external: true`, with documented access rules and lifecycle ownership.
- [ ] Host ports and bind mounts are also separated per project when needed, not just Docker resource names.
- [ ] Secrets, environment variables, and network aliases do not accidentally point to another environment's resources.
- [ ] `down --volumes` or global prunes are never run without verifying data retention needs and exact scope.
- [ ] The same Compose file has been tested across two independent projects, verifying actual containers, networks, volumes, and data.

**Question 1:** Two jobs use `-p test-101` and `-p test-102` yet both declare `container_name: my-api`. Can they run concurrently on the same daemon? **No.** Container names are unique per daemon, so the second project will hit a conflict; additionally, you lose the ability to scale the service.

**Question 2:** Two projects share `volumes.data.name: production-db` while having different project names. Is data guaranteed to be isolated? **No.** Check the actual volume created, ownership labels, and mount result; static volume names do not receive a project prefix and can cause conflicts or shared data. If independence is the goal, remove the fixed `name`; if sharing is intended, manage the volume outside the project and declare `external: true` deliberately.

**Question 3:** Two projects use no `container_name` and each has its own named volume, yet both publish `8080:80`. Why might the second project fail to start? Because host port `8080` is already occupied; project scope does not isolate host network sockets.

When designing Compose setups for development and CI, **project-based auto-naming is the safe default for resource management**, whereas fixed names are an intentional decision requiring evaluation. The more static names and shared points a configuration has, the narrower actual isolation becomes; sound design clearly states where data and traffic are isolated, where sharing is permitted, and who has authority to clean them up.
