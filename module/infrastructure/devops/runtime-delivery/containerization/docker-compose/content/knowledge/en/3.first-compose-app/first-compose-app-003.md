# Inspecting Containers, Networks, and Resources Created by Compose

When running your first Docker Compose application, what matters is not only seeing the web page work, but also **knowing which resources Docker Engine created, how they relate to one another, and what happens when you stop or remove the stack**. From a single `compose.yaml` file, Compose can create multiple containers, a shared network, and named volumes to persist data; it also pulls or reuses existing images and labels resources to identify the project.

This lesson guides you through a repeatable inspection workflow: **read the model → start the stack → inspect containers and services → inspect the network → inspect volumes/secrets → monitor status → test lifecycle commands**. We use Compose CLI v2 (`docker compose`) together with the Docker CLI, based on a PostgreSQL and Adminer web interface example. The goal is to build skills for inspecting a development/integration testing stack before moving on to more complex troubleshooting.

## 1. Distinguishing the Compose Model from Actual Docker Resources

In YAML, we declare logical **services** and resources. When applied with `docker compose up`, Docker Engine materializes them into runtime resources:

| Concept in Compose | Object to Observe | Appropriate Command |
| --- | --- | --- |
| Project | Group of resources sharing a management scope | `docker compose ls` |
| Service, e.g., `db` | One or more containers of the service | `docker compose ps -a` |
| Service image | Image used by the container; can be shared across projects | `docker compose images`, `docker image ls` |
| Default network | Docker network for internal service communication | `docker network ls`, `docker network inspect` |
| Named volume | Docker volume persisting data across container recreations | `docker volume ls`, `docker volume inspect` |
| File-based secret | File mounted into the container using the secret | `docker container inspect`, check path inside container |
| Healthcheck | Container status `starting`, `healthy`, or `unhealthy` | `docker compose ps`, `docker container inspect` |
| Published port | Mapping from host address/port to container port | `docker compose ps`, `docker compose port` |

**A service is not identical to a container:** a service is a definition in the configuration; a container is an instance with an ID, image, network, mounts, and runtime state. When configuration changes and `up` is run again, a container may be replaced with one having a different container ID, while the service name and volume are preserved.

**A project is not identical to a directory:** by default the project name usually comes from the project directory name, but it can be set explicitly using `name`, `-p`, or the corresponding project name configuration mechanism. This lesson sets a fixed project name to illustrate inspection commands and avoid depending on directory names.

## 2. Preparing the Sample Application to Inspect

You need Docker Engine or Docker Desktop installed, with `docker compose version` working. The commands below run in a terminal inside a new directory of your choice, such as `compose-observe-lab`. File structure:

~~~text
compose-observe-lab/
├── compose.yaml
└── secrets/
    └── db_password.txt
~~~

Contents of `compose.yaml`:

~~~yaml
name: observe-compose

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo_db
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Create `secrets/db_password.txt` containing a strong password, for lab use only, on a single line. Do not commit this file to Git; add `secrets/` to `.gitignore` if using source control. Protect file read permissions according to your operating system. Compose file-based secrets are not a centralized secret management service and do not automatically encrypt the source file on disk.

Configuration notes:

- `name: observe-compose` sets the project name; the resource name examples below assume you do **not** override this name with `-p` or `COMPOSE_PROJECT_NAME`.
- `db` is the PostgreSQL service. Named volume `pgdata` stores DB data at `/var/lib/postgresql/data`; the service does not publish port `5432` to the host.
- `adminer` is the DB administration interface. Only container port `8080` is published to `127.0.0.1` on the host; the host port value can be changed via the `ADMINER_PORT` variable, defaulting to `8080`.
- `depends_on` with `service_healthy` tells Compose to wait for the DB to reach healthy status when starting Adminer. The healthcheck uses `pg_isready`, which indicates connection readiness rather than login or application testing.
- **Even without declaring `networks`**, there is a default network: Compose creates a dedicated network for the project and connects the services to it.
- `secrets` provides a file-based secret mechanism for the `db` service. With a `file` source in local Compose, the secret is mounted as a file into the container; do not expect it to appear as a Docker Swarm secret via `docker secret ls`.
- The `$$` in the healthcheck tells Compose to render a literal `$` so the shell **inside the container** reads the `POSTGRES_USER` and `POSTGRES_DB` variables.

Resource diagram after `up` succeeds:

~~~mermaid
flowchart LR
    H["Browser on host<br/>127.0.0.1:8080"]
    subgraph N["Docker network: observe-compose_default"]
        A["Container of service adminer<br/>port 8080"]
        D["Container of service db<br/>PostgreSQL:5432"]
        A -->|"db:5432 via internal DNS"| D
    end
    V[("Named volume:<br/>observe-compose_pgdata")]
    S[["Secret file in db:<br/>/run/secrets/db_password"]]
    H -->|"Host port publish"| A
    D -->|"Mount data directory"| V
    D -.->|"Read initialization password"| S
~~~

The diagram depicts **logical relationships**; Docker creates containers and network endpoints with specific IDs and internal addresses at runtime. Those IDs and IPs can change when containers are recreated, so they should not be hardcoded in applications.

## 3. Seeing What Compose Intends to Create Before Starting

Run in the directory containing `compose.yaml`:

~~~bash
docker compose version
docker compose config --services
docker compose config
~~~

`docker compose config --services` lists the service names (`db` and `adminer`). `docker compose config` prints the Compose configuration after parsing and variable interpolation. In the resolved configuration, you will see the default network attached to the services and the named volume properly referenced.

If `config` reports a missing secret file, invalid YAML syntax, or malformed port, fix it before running `up`. Interpolated variables can come from the shell environment or a `.env` file according to Compose rules. If using a `.env` file, setting `ADMINER_PORT=8081` can switch the host port without editing the YAML. Distinguish `.env` used for configuration interpolation from `environment` used to pass variables into containers.

**Security note:** `docker compose config` may display password values if you declare them directly in `environment`; do not post output containing sensitive information to issues, team chats, or public CI logs. This example uses a secret file, so the configuration shows the source path rather than the password file's contents.

## 4. Starting Up and Inspecting Containers

Run:

~~~bash
docker compose up -d --wait
docker compose ls
docker compose ps
docker compose ps -a
~~~

`up -d` initializes the project in background mode. On Compose versions supporting `--wait`, the command waits for services to be running or healthy according to their healthchecks. If your CLI version does not support `--wait`, run `docker compose up -d` and then check status with `ps` and `logs`. Expected output shows **two services**: `db` and `adminer`; container counts can change if you explicitly scale a service.

| Column/Field in `docker compose ps` | How to Read It |
| --- | --- |
| `NAME` | Container name managed by Docker Engine; typically includes project name, service name, and index. |
| `SERVICE` | Logical name in YAML, such as `db` or `adminer`. |
| `IMAGE` | Image the container is using. |
| `STATUS` | Running, stopped, or accompanied by healthcheck status if configured. |
| `PORTS` | Ports published to the host. Only Adminer has a `ports` configuration in this example. |

Difference between the two commands:

- `docker compose ps` focuses on running containers of the project.
- `docker compose ps -a` also shows stopped or exited containers, helping identify containers that exit quickly after startup.

Try:

~~~bash
docker compose ps -q db
docker compose ps -q adminer
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
~~~

`ps -q` returns the **container ID** for each service. The ID uniquely identifies a specific container and changes when the container is recreated. `logs` shows process output written to stdout/stderr, useful when `STATUS` indicates an error. To follow continuously, run `docker compose logs -f` and press `Ctrl+C` to stop watching logs; this does not stop containers running in the background.

Open **http://localhost:8080** if you have not changed `ADMINER_PORT`. In Adminer, choose PostgreSQL, server `db`, user `demo`, database `demo_db`, and the password matching `secrets/db_password.txt`. The name `db` is resolved **inside the Compose network**, not as a hostname the browser on the host would access directly.

### Compose Sees the Project; Docker CLI Sees the Whole Machine

The two command groups have different scopes:

~~~bash
docker compose ps -a
docker ps -a
docker ps -a --filter "label=com.docker.compose.project=observe-compose"
~~~

`docker ps -a` lists all containers on the Docker Engine, including those unrelated to this lab. `docker compose ps -a` limits output to the selected Compose project. The filter `label=com.docker.compose.project=observe-compose` helps locate containers belonging to that project even when you are outside the lab directory.

Compose automatically attaches several **labels** to resources, typically:

- `com.docker.compose.project=observe-compose` — which project the container belongs to.
- `com.docker.compose.service=db` or `adminer` — which service the container belongs to.

To inspect details, get the name or ID from `docker compose ps -a` / `ps -q` and run:

~~~bash
docker container inspect observe-compose-db-1
docker container inspect observe-compose-adminer-1
~~~

Here we use the typical names when the project is `observe-compose` and each service has one container; if the names in `ps` differ, substitute the actual values. In the JSON output, examine the `Id`, `Name`, `Config.Image`, `Config.Labels`, `State`, `NetworkSettings.Networks`, and `Mounts` sections:

| Inspect Field | Observed Information |
| --- | --- |
| `Id`, `Name` | Exact identifiers of the current container. |
| `Config.Image` | Image name/tag used when the container was created. |
| `Config.Labels` | Project and service labels for finding/grouping containers. |
| `State.Status` | Runtime status, e.g., `running` or `exited`. |
| `State.Health.Status` | Healthcheck status when the container has a healthcheck. |
| `NetworkSettings.Networks` | Networks and internal IP addresses attached to the container. |
| `Mounts` | Volumes, bind mounts, and secret files mounted into the container. |

**Do not rely on internal IP addresses** for fixed connection configuration. Recreating a container can change its address; services on the same network should use service DNS names like `db`.

## 5. Inspecting the Docker Network Created by Compose

Because the YAML has no explicit `networks` section, Compose automatically creates a default network. When neither project name nor network is overridden, it is usually named:

~~~text
observe-compose_default
~~~

Inspection commands:

~~~bash
docker network ls
docker network ls --filter "label=com.docker.compose.project=observe-compose"
docker network inspect observe-compose_default
~~~

The first `network ls` command lists all networks on the Docker Engine, which may include `bridge`, `host`, `none`, and networks from other projects. The label filter narrows down to resources managed by this project. In `network inspect`, note:

- `Name`: network name.
- `Driver`: defaults typically to `bridge` on a single Docker Engine.
- `Labels`: Compose project and network names, helping identify origin.
- `Containers`: list of connected endpoints/containers, including ID, name, and IP on the network.
- `IPAM`: internal IP address range allocation configuration.

Cross-check `Containers` from `docker network inspect` against `NAME` / `Id` from `docker compose ps` or `docker container inspect`. You will see `db` and `adminer` on the same network. In Adminer, server `db` resolves via internal DNS to connect to PostgreSQL on port `5432`; no `ports` declaration is needed on the DB service.

**Two different types of connections:**

| Need | Correct Path | Are `ports` Needed on `db`? |
| --- | --- | --- |
| Adminer in the project connects to DB | `db:5432` via Docker network | No |
| Host browser opens Adminer UI | `127.0.0.1:8080` to container port `8080` | No; only Adminer publishes a port |
| `psql` tool on the host connects directly to DB | A separately published DB port or another connection method | Yes if choosing to connect via a host port; not published in this example |

You cannot infer from `adminer` and `db` being in the same project that every container on the machine can reach the DB by the name `db`. Service names only resolve among containers on an appropriate shared network.

## 6. Inspecting Named Volumes and Secrets

In the Compose file, `pgdata` is the **logical name**. When Compose creates a default named volume for the project, the Docker Engine name is usually:

~~~text
observe-compose_pgdata
~~~

Inspect with:

~~~bash
docker volume ls
docker volume ls --filter "label=com.docker.compose.project=observe-compose"
docker volume inspect observe-compose_pgdata
docker container inspect observe-compose-db-1
~~~

In `docker volume inspect`, observe `Name`, `Driver`, `Mountpoint`, and `Labels`. In `docker container inspect` for the DB, find the entry in `Mounts` with destination `/var/lib/postgresql/data` and source pointing to the corresponding volume. Both views must match: the volume exists in the Engine, and the container knows where the volume is mounted.

**Do not modify DB data by editing files directly at `Mountpoint`.** With Docker Desktop, the mountpoint typically resides inside a Linux VM environment, not a Windows/macOS folder meant for direct editing. For PostgreSQL, use SQL, administrative tools, and backup/restore procedures to manipulate data.

### Is a Secret a Docker Volume?

In this example, `db_password` is defined from the host file `./secrets/db_password.txt` and granted only to `db`. PostgreSQL reads it at `/run/secrets/db_password` via the `POSTGRES_PASSWORD_FILE` variable.

You can check **that the file exists without printing the password**:

~~~bash
docker compose exec db sh -c 'test -f /run/secrets/db_password && echo "secret file mounted"'
~~~

If successful, the output is `secret file mounted`. Avoid running `cat` or printing secret contents into shared logs/terminals. With local Compose CLI and file-based secrets, this is a file mount managed by the Compose configuration; do not use `docker secret ls` to conclude whether it exists, as that command is for Docker Swarm secrets. Nor should you confuse the secret mount with the `pgdata` named volume: their purpose, lifecycle, and access model are different.

## 7. Checking Images, Health Status, and Ports

To find out which images containers use and which images are cached in the Engine:

~~~bash
docker compose images
docker image ls
docker compose ps
docker compose port adminer 8080
docker compose exec db pg_isready -U demo -d demo_db
~~~

`docker compose images` focuses on images used by the project's containers, whereas `docker image ls` lists local images across the Engine. Compose pulls images if missing, but **an image is not an exclusive resource of a project**: a single image can be used by multiple containers/projects. `docker compose down` does not remove images by default.

`docker compose port adminer 8080` shows which host address/port internal port `8080` of the Adminer service is mapped to—expected to be `127.0.0.1:8080` if variables are unchanged. `docker compose ps` also displays that mapping in the `PORTS` column.

For `db`, the healthcheck repeatedly runs `pg_isready` according to the interval/timeout parameters. Right after container creation, the status may be `starting`, then `healthy`. If the healthcheck fails consecutively enough times, the status becomes `unhealthy`:

- **Running**: the container's main process is still alive.
- **Healthy**: the healthcheck command succeeded according to the declared rules.
- **Unhealthy**: the container may still be running, but the healthcheck failed.

`depends_on: condition: service_healthy` primarily affects initial startup ordering. It does not guarantee that Compose will automatically stop/restart Adminer if the DB loses connectivity later, nor does it fix DB errors on its own. Real applications need timeout/retry handling and log/health monitoring.

## 8. Testing the Resource Lifecycle: Stop, Recreate, Preserve, and Remove

Observing state changes helps distinguish **container**, **network**, **volume**, **image**, and **host files**. First, make sure the stack is running. Try stopping only the UI service:

~~~bash
docker compose stop adminer
docker compose ps -a
docker compose start adminer
docker compose ps
~~~

During `stop`, the Adminer container transitions to stopped/exited, while the DB container and network/volume remain intact. `start` starts an already created container; it **does not apply new YAML edits**. To apply configuration updates, use `docker compose up -d`.

To observe DB data persisting across container deletion, create sample data:

~~~bash
docker compose exec db psql -U demo -d demo_db -c "CREATE TABLE IF NOT EXISTS observe_probe (id integer PRIMARY KEY);"
docker compose exec db psql -U demo -d demo_db -c "INSERT INTO observe_probe (id) VALUES (1) ON CONFLICT DO NOTHING;"
docker compose down
~~~

After `down`, inspect the resources:

~~~bash
docker compose ps -a
docker network ls --filter "label=com.docker.compose.project=observe-compose"
docker volume ls --filter "label=com.docker.compose.project=observe-compose"
docker image ls
~~~

Expected result: containers and the network created by the project have been removed; **named volume** `observe-compose_pgdata` still exists; images remain in cache unless cleaned up by another action. Host files `compose.yaml` and `secrets/db_password.txt` are also untouched.

Bring the stack up and read the data again:

~~~bash
docker compose up -d --wait
docker compose exec db psql -U demo -d demo_db -c "SELECT * FROM observe_probe;"
~~~

The row `id = 1` is still there if using the same project and existing volume. After `down` then `up`, a new container is created so the container ID changes, while the volume holding the old data is reattached. Distinguish repeatable resource names from the **container ID** of a given run.

| Command | Containers | Project Network | Project Named Volume | Images |
| --- | --- | --- | --- | --- |
| `docker compose stop` | Stopped, not removed | Kept | Kept | Kept |
| `docker compose start` | Starts existing containers | Kept | Kept | Kept |
| `docker compose up -d` | Creates/starts/recreates as needed | Creates if missing | Creates if missing, usually reuses existing volume | Uses/pulls/builds per configuration |
| `docker compose down` | Removes project containers | Removes Compose-managed network no longer in use | **Kept by default** | Kept by default |
| `docker compose down --volumes` | Removes project containers | Removes Compose-managed network | **Removes declared named volumes and associated anonymous volumes** | Kept by default |

**Caution:** `docker compose down --volumes` is a destructive operation for data inside volumes. Only use it to reset a lab when you are certain the data is not needed. When you want to preserve data, finish with `docker compose down`. Do not confuse `docker compose rm` or `down` with deleting images or deleting all volumes on the Engine.

### An Observation Experiment When Changing Configuration

Change the Adminer port by creating a `.env` file next to `compose.yaml` with the line:

~~~dotenv
ADMINER_PORT=8081
~~~

Run:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose port adminer 8080
~~~

Compose applies the new port publishing configuration; the Adminer container is typically recreated to apply the port mapping, so its ID may change. The network and named volume continue to be used. Do not use `docker compose restart adminer` to apply `ports` changes, because `restart` only restarts the existing container. Note that when `up` recreates a service, a brief interruption may occur.

## 9. Diagnosing from Observation Instead of Guessing

When results differ from expectations, inspect from the project scope down to containers and resources:

~~~bash
docker compose config
docker compose ls
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
docker network ls --filter "label=com.docker.compose.project=observe-compose"
docker volume ls --filter "label=com.docker.compose.project=observe-compose"
~~~

| Symptom | Where to Inspect | Question to Answer |
| --- | --- | --- |
| `up` reports missing secret file | `docker compose config` and `./secrets/db_password.txt` path | Is the source file in the right place and readable by Docker? |
| Cannot open Adminer | `docker compose ps`, `port adminer 8080`, Adminer logs | Is the service running, is the host port right, and is it already occupied? |
| Adminer cannot connect to DB | `ps`/`logs db`, `network inspect` | Are both containers on the same network, is DB healthy, and is the server set to `db`? |
| DB turns unhealthy | `docker compose logs db`, `pg_isready`, `container inspect` | Is the healthcheck failing due to initialization, volume, or DB error? |
| Multiple similar-looking containers exist | `docker ps -a` and project/service labels | Which Compose project do they belong to? |
| Network not found after `down` | `docker network ls` | The project's network was removed as part of its lifecycle; this may be expected behavior. |
| Data still remains after `down` | `docker volume ls`, `volume inspect` | Named volumes are kept by default; is that the intended behavior? |
| Port changed in YAML but runtime still uses old one | `docker compose config`, `compose ps` | Did you run `up -d` again to apply config, or only `restart`? |

Do not infer a failure from a single status alone. For instance, a `db` container that is running yet unhealthy indicates the main process is alive while the healthcheck fails; cross-check logs and configuration. Similarly, an existing network showing no endpoints may be because containers were stopped/removed; check `ps -a` as well.

## 10. Verification Exercises

1. **List resources.** After `up -d --wait`, record the service count, container names, project, network, named volume, and images; use Compose labels to prove they belong to the `observe-compose` project.
2. **Trace a connection.** Starting from `http://localhost:8080`, identify which container receives the request, which service connects to PostgreSQL via hostname `db`, the shared network, and why the DB does not need to publish a port to the host.
3. **Inspect mounts.** From `docker container inspect` on `db`, locate `Mounts` and explain the difference between the PostgreSQL data path, the `pgdata` named volume, and the `db_password` secret file.
4. **Observe state transitions.** Use `stop adminer` and `start adminer`; compare `ps -a` before and after. Then change `ADMINER_PORT` to `8081`, run `up -d`, and verify that the container ID/port changed.
5. **Test persistent data.** Create the `observe_probe` table/row, run `down` then `up`; prove the new container still uses the old data. Answer: what would be different if `down --volumes` were used?
6. **Explain a discrepancy.** A container is still running, yet its healthcheck reports unhealthy. Name two diagnostic data sources and explain why you cannot assume Compose automatically restarted the container.

**You pass when you can:** distinguish service from container; identify projects via labels; explain default networks and DNS by service name; find images, ports, mounts, and healthchecks with the right commands; and predict which resources remain after `stop`, `down`, and `down --volumes`.

## Key Takeaways

With a multi-container Docker Compose application, `compose.yaml` describes the **desired model**, while Docker Engine holds the **observable resources**. Use `docker compose ps/logs/images` to inspect within the project scope, then `docker container/network/volume inspect` to cross-check specific runtime objects. Container IDs can change; networks provide internal connectivity and DNS; named volumes preserve data across container lifecycles; secret files serve a distinct role; and images can be shared. Understanding their relationships and lifecycles is the foundation for building reproducible development/testing stacks and troubleshooting based on evidence.
