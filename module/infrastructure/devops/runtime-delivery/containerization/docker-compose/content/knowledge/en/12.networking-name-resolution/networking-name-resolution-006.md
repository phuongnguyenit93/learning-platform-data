# Connecting to an Existing External Network in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Networking and Name Resolution  
> **Lesson:** Connecting to an Existing External Network

## Learning Objectives

After this lesson, you will be able to:

1. Explain what an **external network** is, who creates and manages it, and why Compose connects to a pre-existing network.
2. Write the correct syntax for `networks.<key>.external: true`, `name`, and `services.<service>.networks`.
3. Distinguish the **YAML network key**, **actual network name on Docker Engine**, **project name**, **service name**, and **network alias**.
4. Stand up **two independent Compose projects** attached to one user-defined bridge network and verify name resolution and TCP/HTTP connectivity over the internal network.
5. Identify the difference between accessing a service via **Docker DNS and container port** versus publishing a port to the host via `ports`.
6. Predict the lifecycle of an external network during `up` and `down`, avoiding removing a network still used by other projects.
7. Diagnose `network not found`, wrong Docker context, wrong alias, networks on different Engines, and DNS name collisions on shared networks.
8. Design controlled network connectivity for development or integration testing stacks without accidentally exposing databases and secret-bearing services to projects that do not need access.

## 1. Real-World Problem: Two Stacks Must Communicate with Separate Lifecycles

A development team may run:

- **Project A — catalog:** a web/API service providing product information.
- **Project B — integration-test:** a test service that needs to call the `catalog` API.
- **Project C — monitoring:** another service that periodically checks API health.

Each project has its own `compose.yaml` and is started and torn down independently. If each project uses only its own **default network**, services in different projects normally have no shared network for name resolution and direct connectivity.

For example, the `catalog` project has a default network like `catalog_demo_default`, while the test project has `observer_demo_default`. A container on one network does not automatically find service `catalog` on the other via Docker DNS.

Two design approaches are common:

1. Publish a `catalog` port to the host so the test service calls via a host address. This involves host ports, firewalls, and can be harder to keep reproducible between laptops and CI.
2. Create a **shared user-defined network** and attach services from both projects to it; they call each other by **service name or network alias** and **internal container port**.

This lesson focuses on the second approach: a network **existing outside the lifecycle management of each individual Compose project**, declared with `external: true`.

### What Does "External" Mean in Compose?

An external network **does not mean the Internet or a public network**. Here, *external* means: **a network not created or owned by the current Compose project**. It can be an internal bridge network on the same Docker Engine, a separately managed overlay network, or another platform-supported network type.

An external network can serve purely local container-to-container traffic on one Engine; it does not necessarily have public ports and does not automatically expose services to the Internet.

## 2. Comparing Compose-Managed Networks and External Networks

| Property | Compose-created/managed network | External network |
| --- | --- | --- |
| Typical declaration | `networks: {backend: {}}` | `networks: {shared: {external: true, name: ...}}` |
| Who creates it? | Compose on `up`, if needed | An administrator, bootstrap script, infra tool, or prior manual command |
| Name on Engine | Usually prefixed with the project name | Pre-existing name looked up directly; no auto project prefix |
| On `up` | Compose may create a new network | Compose looks up the existing network and connects services |
| On `down` | Compose normally removes project-managed networks if possible | Compose **does not remove** the external network |
| Cross-project sharing | Typically private per project | Can be shared by multiple Compose projects or standalone containers |
| Ownership labels | Compose-created networks usually carry `com.docker.compose.project` | Not tagged with each connecting project's ownership label by default |
| Management responsibility | Tied to the Compose project lifecycle | Decoupled from any single project; requires separate provisioning, security, and cleanup |

**Core idea:** `external: true` is an **ownership contract**. Compose *uses* the network without creating or deleting it for you.

### Why Does Lifecycle Matter?

If Project A stops and runs `docker compose down`, Project B may still rely on that shared network. Compose leaving external networks untouched is intentional behavior.

Conversely, an administrative command like `docker network rm <network>` can break connectivity or fail if containers are still attached. Never treat a shared network as "leftover trash" just because one project finished.

## 3. Syntax for Declaring an External Network

### 3.1. One Service Connecting to an Existing Network

Suppose a network named `team_shared_bridge` already exists on Docker Engine:

~~~yaml
services:
  app:
    image: nginx:1.27-alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: team_shared_bridge
~~~

Explanation of each part:

- `services.app.networks: [shared]`: attaches **service `app`** to the network keyed `shared`.
- Top-level `networks.shared`: defines the network resource referenced by the Compose config.
- `external: true`: do not create or manage this network's lifecycle; Compose requires it to exist beforehand.
- `name: team_shared_bridge`: the **actual name on Docker Engine** that Compose looks up.

The same project can attach multiple services to this network, and **only services that declare the attachment** join it when they do not have other network configurations.

### 3.2. YAML Key vs. Actual Network Name

In the example above:

| Concept | Value |
| --- | --- |
| Network key in Compose YAML | `shared` |
| Actual name on Engine | `team_shared_bridge` |
| Service key in Compose YAML | `app` |
| Project name | Determined by `name:`, `-p`, `COMPOSE_PROJECT_NAME`, or default rules |

You can name the YAML key `partner_net` instead of `shared`, as long as the service references that same key and `name` still points to the actual network.

If you omit `name`:

~~~yaml
networks:
  team_shared_bridge:
    external: true
~~~

Compose uses **the key `team_shared_bridge` itself** as the network name to look up. Both styles are valid when keys and names are used consistently.

### 3.3. Interpolating the Network Name

~~~yaml
services:
  app:
    image: nginx:1.27-alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: "${SHARED_NETWORK_NAME:?Set SHARED_NETWORK_NAME}"
~~~

Example `.env` file:

~~~dotenv
SHARED_NETWORK_NAME=team_shared_bridge
~~~

Compose interpolates the network name. If the variable is missing or empty, `:?` fails fast when reading the config.

**Important note:** `.env` only **supplies the name**; it does not create the network. Even with a valid value, if that network does not exist on the Engine, `docker compose up` will still fail.

### 3.4. Do Not Combine Creation Properties with `external: true`

This configuration **should not be used**:

~~~yaml
networks:
  shared:
    external: true
    name: team_shared_bridge
    driver: bridge
    ipam:
      config:
        - subnet: 172.30.0.0/24
~~~

With `external: true`, settings like `driver` or `ipam` belong to whatever **created the network**. The Compose Specification forbids properties other than `name` in an external network declaration; Compose may reject the YAML above as invalid.

The right way is:

~~~yaml
networks:
  shared:
    external: true
    name: team_shared_bridge
~~~

Then inspect the existing network with `docker network inspect`. If the driver/subnet is wrong, update the network provisioning/management process rather than forcing creation fields into an `external` block.

### 3.5. `name` Without `external` Is Not Equivalent

~~~yaml
networks:
  shared:
    name: team_shared_bridge
~~~

This assigns a **fixed name** to the network while **still letting Compose manage it**, unlike `external: true`. That can cause ownership or lifecycle conflicts between projects.

If the goal is to **reference a separately managed resource**, you must explicitly set `external: true`.

## 4. Prerequisite: The Network Must Exist on the Right Docker Engine

The following lab assumes you are using **Linux containers on a Docker Engine** or Docker Desktop running a Linux container VM. On Windows containers or infrastructure with custom network drivers, network creation steps may differ.

### 4.1. Check the Docker Context

~~~bash
docker context show
docker info
~~~

The Docker CLI might be pointing to an Engine on another machine. The network must exist **on the Engine that Compose connects to**, not merely on the laptop where you edit the file.

For example, if you create a network in the `default` context and later switch to a remote Docker context, an external network of the same name **does not follow automatically**. Two Docker Engines maintain separate sets of networks.

### 4.2. Check Whether the Network Exists

~~~bash
docker network ls
docker network inspect team_shared_bridge
~~~

`docker network inspect` returns metadata such as name, driver, scope, and attached containers. If the network does not exist, it returns an error; do not proceed to `up` or try to fix it by adding `driver` into external YAML.

For this lab running on a local Linux Docker Engine, create the network **once**:

~~~bash
docker network create --driver bridge team_shared_bridge
~~~

Then verify:

~~~bash
docker network inspect team_shared_bridge
~~~

Do not re-run creation if the network already exists. Network names must be unique within an Engine; duplicate creation fails or causes confusion when selecting resources. In shared systems, verify who owns the network and do not create/delete arbitrarily.

### 4.3. Why Use a User-Defined Bridge?

On a Docker Engine running Linux, a **user-defined bridge network** enables attached containers to resolve each other's container/service names and communicate internally. It is well-suited for practicing communication between two Compose projects on **the same Engine**.

A local bridge network **does not span across two Docker Engines**. If Project A is on Host X and Project B is on Host Y, giving networks the same name does not put them on the same L2 network. Multi-host communication requires appropriate infrastructure, drivers, or network services and cannot be solved by `external: true` alone.

## 5. Hands-On: Two Compose Projects Connecting via an External Network

This example uses two Compose files and one shared network. **You only need a Docker Engine with Linux containers and the Docker Compose plugin**; no source code or custom Dockerfile is required.

- Project **catalog_demo** runs Nginx as an HTTP service.
- Project **observer_demo** runs Alpine to verify name resolution and make HTTP calls.
- Both attach to an actual network named **`training_shared_bridge`**, created **before** Compose `up`.

### 5.1. Illustrative Directory Structure

~~~text
external-network-lab/
├── catalog.compose.yaml
└── observer.compose.yaml
~~~

Create a new working directory and open a terminal there. In practice, create both files with the contents below; no `.env` file is needed when using a fixed network name.

### 5.2. Create the Shared Network Once

~~~bash
docker network inspect training_shared_bridge
~~~

If the network does not exist yet, create it on the active Linux Engine:

~~~bash
docker network create --driver bridge training_shared_bridge
~~~

Verify:

~~~bash
docker network inspect training_shared_bridge
~~~

You should see `Name` equal to `training_shared_bridge` and `Driver` equal to `bridge` in this example. In real projects, the network may be created by infrastructure tooling before the pipeline runs.

### 5.3. File A: `catalog.compose.yaml`

~~~yaml
name: catalog_demo

services:
  catalog:
    image: nginx:1.27-alpine
    networks:
      shared:
        aliases:
          - catalog-entry

networks:
  shared:
    external: true
    name: training_shared_bridge
~~~

Explanation:

- Service `catalog` runs Nginx listening on **port 80 inside the container**.
- Network key `shared` references the real network `training_shared_bridge`.
- Alias `catalog-entry` is an extra name that containers **on the same network** can resolve and connect to.
- No `ports` are declared because **`observer` calls directly over the internal network**, not via host ports.
- Nginx needs no knowledge of the `observer_demo` project; DNS service lookup relies on **the network shared by the two containers**.

### 5.4. File B: `observer.compose.yaml`

~~~yaml
name: observer_demo

services:
  probe:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: training_shared_bridge
~~~

Project B does not declare a `catalog` service, yet `probe` joins the same network and can make HTTP requests to hostname `catalog-entry`.

### 5.5. Communication Diagram

~~~mermaid
flowchart TB
    subgraph A["Project catalog_demo"]
      C["Service catalog<br/>Nginx :80<br/>alias: catalog-entry"]
    end
    subgraph B["Project observer_demo"]
      P["Service probe<br/>Alpine"]
    end
    N[("External network<br/>training_shared_bridge")]
    P --- N
    C --- N
    P -->|"http://catalog-entry:80/"| C
~~~

The HTTP arrow represents internal connectivity within the network. Both projects can still be brought `up` and `down` independently.

### 5.6. Validate Configs and Start Each Project

~~~bash
docker compose -f catalog.compose.yaml config --quiet
docker compose -f observer.compose.yaml config --quiet

docker compose -f catalog.compose.yaml up -d
docker compose -f observer.compose.yaml up -d

docker compose -f catalog.compose.yaml ps
docker compose -f observer.compose.yaml ps
~~~

`config --quiet` checks that Compose configs can be parsed. It **does not guarantee** the external network exists yet; missing-network errors typically appear when `up` tries to attach.

Keep the project names matching `name:`. If you use `-p` to override a project name, pass the same `-p` for `ps`, `logs`, or `down`.

### 5.7. Test DNS and HTTP Inside the Network

From the `probe` container:

~~~bash
docker compose -f observer.compose.yaml exec probe nslookup catalog-entry
~~~

Alpine uses BusyBox, which includes `nslookup` in standard images; output shows that `catalog-entry` resolves on the network. Successful DNS **does not prove** the application on port 80 is ready.

Make a real HTTP request:

~~~bash
docker compose -f observer.compose.yaml exec probe wget -qO- http://catalog-entry:80/
~~~

If Nginx is running, this prints the default welcome page. That proves **name resolution, TCP connection to the container port, and HTTP response**, without publishing port 80 to the host.

You can also test the hostname matching the service key:

~~~bash
docker compose -f observer.compose.yaml exec probe wget -qO- http://catalog:80/
~~~

On a shared user-defined network, Compose normally registers the service name for containers on the same network. In multi-project systems, clear and unique aliases help avoid colliding with other services also named `catalog`.

### 5.8. Inspect the Network and Identify Attached Containers

~~~bash
docker network inspect training_shared_bridge
~~~

Examine `Containers` in the JSON output. The network should list attachments for both `catalog` and `probe`.

To get container names/IDs from Compose rather than guessing:

~~~bash
docker compose -f catalog.compose.yaml ps -q catalog
docker compose -f observer.compose.yaml ps -q probe
~~~

Note: `docker network inspect` shows which containers are **attached** to the network; it does not guarantee they are healthy or accepting requests on application ports. Combine inspect with `ps`, `logs`, and HTTP checks.

### 5.9. Tear Down Each Project While Preserving the External Network

~~~bash
docker compose -f observer.compose.yaml down
docker compose -f catalog.compose.yaml down
docker network inspect training_shared_bridge
~~~

After both `down` commands, the external network **still exists**. This is the expected behavior.

Only if you **created this network specifically for the lab**, no containers/projects are using it, and you have clear ownership, consider deleting it with:

~~~bash
docker network rm training_shared_bridge
~~~

**Never run delete commands on a team or CI shared network before confirming all parties have stopped using it.** When a network still has attached containers, Docker normally refuses deletion; never forcibly disconnect other people's containers just to finish cleanup.

## 6. How Does Name Resolution Work on an External Network?

Docker provides internal DNS on user-defined networks, typically via a container resolver (on Linux Docker Engine, commonly the resolver address listed in `/etc/resolv.conf`). Compose leverages this so services can call each other by name.

In the example above, both `catalog` and `probe` attach to `training_shared_bridge`. When `probe` queries `catalog-entry`, Docker DNS returns the address of the `catalog` service endpoint on that network.

### 6.1. Service Names and Aliases Are Network-Scoped

An alias declared like:

~~~yaml
services:
  catalog:
    image: nginx:1.27-alpine
    networks:
      shared:
        aliases:
          - catalog-entry
~~~

takes effect for containers **sharing the `shared` network**. It does not create a public DNS name, does not register in Internet DNS, and does not automatically resolve on arbitrary other networks.

If the same service attaches to two networks, an alias declared on one network is scoped to that network.

### 6.2. Avoiding Name Collisions Across Multiple Projects

Suppose two independent projects both have a service named `api` and attach to `training_shared_bridge`. Both containers can advertise the name `api` on the shared network. When names/aliases collide, which endpoint the name resolves to **should not be treated as deterministic** for reaching the intended application.

An intentional organization pattern:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine
    networks:
      shared:
        aliases:
          - catalog-api-dev
~~~

The other project can use its own alias like `billing-api-dev`. Choose aliases that are **stable and unique within the shared network**; when running parallel CI jobs, include the job/run ID in aliases or separate networks per job.

Do not set a fixed `container_name` to "solve DNS." That property limits scaling a service to multiple replicas and causes name collisions on the same Engine. Service names/aliases and networks are the right mechanism in Compose.

### 6.3. Container IP Addresses Are Not Stable Identifiers

During `docker compose up --force-recreate` or image updates, containers can be replaced and receive **new IPs**. Service names/aliases track the active endpoints on the network, keeping applications free from hardcoded IPs.

However, an open TCP connection to the old container can drop. Applications need bounded retries, DNS re-resolution when needed, and disconnect handling. Docker DNS does not replace healthchecks, advanced managed service discovery, or proper load balancing in larger systems.

### 6.4. DNS Resolving Does Not Mean HTTP Is Ready

When `nslookup` returns an IP, that is only the name-resolution step. To verify the service:

~~~bash
docker compose -f observer.compose.yaml exec probe wget -qO- http://catalog-entry:80/
~~~

If `wget` fails despite DNS succeeding, inspect the `catalog` container, its listening port, firewalls/network policies if any, and application state.

## 7. Call the Container Port or the Host Port?

This is a common mistake when connecting across Compose projects.

Suppose a web service is configured:

~~~yaml
services:
  catalog:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8085:80"
    networks:
      - shared
~~~

- `8085` is the port published on the **host**.
- `80` is the port **inside the container**, where Nginx listens.
- Two containers on the same user-defined network should call `http://catalog:80` or the corresponding alias.
- A browser on the host can call `http://127.0.0.1:8085` if the host and publish rule allow it.

Do not call `http://catalog:8085` just because `8085` appears on the left of the port mapping. Unless the application actually listens on port 8085 inside the container, that call is wrong.

### Is `ports` Needed for Another Container to Connect?

**No.** If both containers are on the same network and the app listens on an appropriate interface/port, they communicate via the internal port without publishing that port to the host.

`expose` can document expected container ports, but it is **not a firewall blocking other containers on the same network**. Never treat omitting `ports` or `expose` as a substitute for network segmentation and authentication.

### Why Does `localhost` Fail?

Inside `probe`, `127.0.0.1` or `localhost` is the loopback **of the `probe` container itself**, not `catalog` and not the host machine by default.

Wrong when trying to call `catalog`:

~~~text
http://localhost:80
~~~

Right on the example's shared network:

~~~text
http://catalog-entry:80
~~~

Similarly, an API service connecting to PostgreSQL on a Compose network uses `DB_HOST=db` and container port `5432`, not the database's host-published port.

## 8. Sharing an External Network Does Not Share All Resources

An external network gives containers **a shared connectivity route and DNS**. It **does not automatically share**:

- Named volumes or bind mounts.
- Environment variables of other services.
- Secret files or database passwords.
- Host filesystems, process namespaces, or container lifecycles.
- Healthchecks and `depends_on` across two different projects.

For example, Project A declares a secret named `db_password`; Project B on the same network **is not granted Project A's `/run/secrets/db_password` file**. However, if Project A's database is listening on a TCP port on the shared network, Project B **can attempt to connect to that port**. Therefore, network topology remains an important part of security.

### 8.1. Do Not Use `depends_on` to Wait for Out-of-Project Services

In `observer_demo`, the following is incorrect if `catalog` is not part of that project's own Compose model:

~~~yaml
services:
  probe:
    image: alpine:3.21
    depends_on:
      - catalog
~~~

`depends_on` resolves dependencies among **services declared within the same Compose application**, not across separate projects merely because they share an external network.

When connecting independent projects:

- Provision the network first.
- Start the producer via orchestration workflow if applicable.
- Wait for the endpoint to become ready with bounded timeouts/retries.
- Design clients to handle disconnects even after the producer was previously healthy.

### 8.2. Network Healthchecks and Retries

A bounded internal connectivity probe run from `probe`:

~~~bash
docker compose -f observer.compose.yaml exec probe sh -c 'for i in 1 2 3 4 5; do if wget -qO- http://catalog-entry:80/ >/dev/null; then echo ready; exit 0; fi; sleep 2; done; echo unavailable >&2; exit 1'
~~~

This command tries up to five times, sleeping two seconds between failures. It is a bounded **HTTP check**; wait times and URLs must be tuned to real applications. If the producer has not started yet, failure is expected.

Do not rely on `docker compose up -d --wait` in one project to ensure **another project's** services are healthy. `--wait` (when supported by your Compose version) watches services belonging to the project managed by that command.

## 9. Security: A Shared Network Widens the Trust Zone

An external network lets multiple projects see each other, which also **widens network reachability**. If a test project, proxy, and database all attach to the same network, containers can probe each other's open ports without any ports published to the host.

This is why you should **attach only services that must communicate** to the shared network.

### 9.1. Separating Shared Networks from Internal Backends

An **architecture illustration** for an API + PostgreSQL app:

~~~yaml
services:
  api:
    image: example/api:tested-tag
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - shared
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend

networks:
  shared:
    external: true
    name: training_shared_bridge
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Here:

- `api` connects to **both** the shared network and the private `backend` network.
- `db` connects only to `backend`, not directly to `training_shared_bridge`.
- Containers from external projects attached only to `shared` have no direct path over the shared network to the `db` endpoint in this design.
- `api` reaches `db:5432` over `backend`.
- The database password is supplied via a secret file, not written inline in YAML.

**Note:** `example/api:tested-tag` is a placeholder, not a guaranteed existing image; this example illustrates **network segmentation**, not a complete runnable stack. A real API needs a listening server, authentication, and an appropriate healthcheck.

### 9.2. What External Networks Do Not Protect Against Automatically

- Services on the same network can discover or attempt connections to listening ports.
- Networks do not replace authentication, authorization, TLS, or database permissions.
- Sharing a network with untrusted containers increases risks of scanning, lateral movement, and name/alias spoofing.
- DNS aliases are name-routing tools, **not authenticated security identities**.
- `external: true` does not make a network private or block Internet egress.

When true isolation is required, control who may attach to the network, segment containers, restrict ports/paths, and authenticate at the application layer. An `internal: true` network is a separate Docker concept; do not substitute it mechanically for an external network, and never mix network-creation options into an `external` declaration.

## 10. Using External Networks in CI and Integration Testing

A pipeline may need multiple Compose projects to share one network: an app stack, a test stack, or separate mock services. Crucially, the network must be **created/prepared beforehand**, and cleanup must not delete a network still used by another job.

### 10.1. Do Not Hardcode One Shared Network Across All Jobs When Isolation Is Needed

If two concurrent CI jobs both use `training_shared_bridge`, they can hit:

- Two services with the same name `api` or identical aliases, producing unintended DNS results.
- One job accidentally calling the other job's API.
- Test data or traffic bleeding across jobs.
- One job cleaning up another job's resources by mistake.
- Host port collisions if both publish host ports, even with different project names.

In CI sharing one Docker Engine, create a **per-job/per-run network** whenever each job needs an isolated environment—such as `ci_shared_42`—and have both Compose projects in that test run join it.

### 10.2. Interpolating the Network Name per Job

In both Compose files, replace the network declaration with:

~~~yaml
networks:
  shared:
    external: true
    name: "${SHARED_NETWORK_NAME:?SHARED_NETWORK_NAME is required}"
~~~

In the CI bootstrap step, pass **the exact same value** to both projects. Example in Bash/Zsh:

~~~bash
export SHARED_NETWORK_NAME=ci_shared_42
docker network create --driver bridge "$SHARED_NETWORK_NAME"
~~~

Replace `42` with the actual job ID normalized into a valid network name. This example targets a Linux runner and assumes that network does not already exist. In production pipelines, ensure uniqueness, retry handling, and concurrency safety.

Both producer and consumer commands must receive **the same interpolation source**:

~~~bash
docker compose -f catalog.compose.yaml -p catalog_ci_42 config --quiet
docker compose -f observer.compose.yaml -p observer_ci_42 config --quiet

docker compose -f catalog.compose.yaml -p catalog_ci_42 up -d
docker compose -f observer.compose.yaml -p observer_ci_42 up -d
~~~

After testing, tear down **both exact projects**:

~~~bash
docker compose -f observer.compose.yaml -p observer_ci_42 down
docker compose -f catalog.compose.yaml -p catalog_ci_42 down
~~~

Finally, the job-specific network can be removed by the cleanup step **once verified that no containers remain attached**, with proper ownership and Docker context. Network removal should belong to CI resource management rather than being scattered inside individual Compose projects.

### 10.3. Notes on Docker Context and Hosts

A user-defined bridge on Engine A does not automatically appear on Engine B. If a pipeline creates the network on runner A while Compose uses a remote context pointing to Engine B, `up` will not find the network. Verify:

~~~bash
docker context show
docker network inspect "$SHARED_NETWORK_NAME"
~~~

before starting the stack. On PowerShell, environment variable syntax differs from Bash; the snippet above targets a Linux shell.

If a pipeline runs multi-host, design connectivity through appropriate network services, registries, or service discovery. Never assume merely sharing an external network name is enough.

## 11. Common Errors When Attaching External Networks

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `network ... declared as external, but could not be found` | Network not yet created on active Engine, or wrong `name` | `docker context show`, `docker network ls`, `docker network inspect NAME`; bootstrap the network first |
| `network not found` even though laptop has the network | CLI is pointing to a different Docker context | Check the active Engine; don't infer from laptop state |
| `config` passes yet `up` fails | YAML syntax is valid, but external network doesn't actually exist | Inspect and create network first; `config` doesn't replace provisioning |
| `name` is set, yet project still creates a new network | Forgot `external: true` | Add `external: true` when genuinely using an externally managed network |
| Compose rejects network attributes | Placed `driver`, `ipam`, or creation fields alongside `external: true` | Keep only `external: true` and `name`; configure driver/IPAM when creating the network |
| `probe` cannot resolve `catalog-entry` | Services don't share the network, wrong alias, or producer not created yet | `docker network inspect`, check `services.*.networks` and `aliases` |
| `nslookup` succeeds yet `wget` fails | Service not running, app not listening on right interface/port, or unready | `docker compose ps`, `logs`, healthcheck, and container port |
| Calling `localhost` cannot find another service | `localhost` refers to the current container | Use service name/alias on the shared network |
| Calling `catalog:8085` fails | Confused host published port with container port | Use `catalog:80` if the app listens on port 80 |
| Two projects call the wrong service | Duplicate service name/alias on shared network | Assign unique aliases or isolate networks per project/job |
| `depends_on` referencing an out-of-project service errors | Service is not declared in the same Compose application | Wait/retry external endpoints instead of declaring non-existent dependencies |
| Network still remains after `down` | It is an external network, outside the project lifecycle | Expected behavior; remove only via separate admin process |
| Network exists yet other containers can't connect | Network on different Engine, unsuitable driver/scope, or blocked by policy | Check `Driver`/`Scope`/`Containers` and runtime infrastructure |
| Shared external network raises security concerns | Attached unnecessary services to the same network | Segment shared/backend networks, limit participants, authenticate at app layer |

### Layered Diagnostic Flow

~~~text
Confirm correct Docker context / Engine
                 │
                 ▼
docker network inspect <actual network name>
                 │
                 ▼
Verify external: true and name in each Compose file
                 │
                 ▼
docker compose config --quiet
                 │
                 ▼
docker compose up -d + ps + logs
                 │
                 ▼
docker network inspect (are containers attached?)
                 │
                 ▼
nslookup alias → wget/curl to CONTAINER PORT
                 │
                 ▼
Check readiness, access permissions, and duplicate aliases
~~~

Do not modify `ports`, `container_name`, or `privileged` before knowing whether the issue lies in DNS, network ownership, application ports, or Docker context. Those options solve completely different problems.

## 12. Pre-Use Review Checklist for External Networks

| Question | Expectation |
| --- | --- |
| Who creates and owns the network? | Clear bootstrap/infrastructure process |
| Does it already exist on the right Engine? | `docker network inspect` returns the correctly named network |
| Are driver/scope appropriate? | Compatible with actual containers and host |
| Are `external: true` and `name` declared properly? | No `driver`/`ipam` attributes mixed into the `external` block |
| Which services need to join? | Only services with a genuine need to communicate |
| Do names/aliases collide with other projects? | Aliases unique within the shared network, especially in CI |
| Which port does the app use? | Use **container** ports for in-network communication |
| Is a host-published port needed? | Do not publish ports just so same-network containers can communicate |
| Are databases/secret-bearing services directly exposed? | Proper network segmentation and authentication are in place |
| How are startup sequences handled? | Out-of-project healthchecks/retries used where needed |
| Who has permission to delete the network? | Separate cleanup; never delete while another party still uses it |
| Is parallel CI execution safe? | Per-job networks/projects/aliases or equivalent isolation |

An external network should be an **intentional architectural choice**, not the default way to connect every container on a Docker Engine.

## 13. Self-Check Exercises

**Exercise 1 — Ownership distinction.** Explain why `docker compose down` does not delete a network declared with `external: true`. If the network is managed by an infrastructure team, who should decide when to delete it?

**Exercise 2 — Write valid configuration.** On the Engine, a network named `corp_shared_bridge` already exists. Write YAML so service `web` joins that network under the local key `shared`. Explain why `driver: bridge` should not appear in the `external` declaration.

**Exercise 3 — Translate names.** Given:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine
    networks:
      - partner
networks:
  partner:
    external: true
    name: integration_hub
~~~

Identify the network key in Compose, the actual network name on Docker Engine, and the prerequisite for `docker compose up` to succeed.

**Exercise 4 — DNS and ports.** Project A runs Nginx on container port 80, publishing `127.0.0.1:8085:80`. Project B on the same external network needs to call Nginx. Which URL is correct: `http://localhost:8085`, `http://catalog:8085`, or `http://catalog:80`? Explain.

**Exercise 5 — Two projects.** Create the two Compose files from Section 5. Start them, run `nslookup catalog-entry`, and then `wget http://catalog-entry:80/` from `probe`. Stop only the `observer` project. Do the network and `catalog` project still exist and function?

**Exercise 6 — Duplicate aliases.** Two Compose projects both advertise alias `api` on one external network. Why might DNS resolution behave unexpectedly? Propose alias names or a network topology to prevent collisions.

**Exercise 7 — External does not mean public.** A `bridge` network was created manually and is used solely by containers on the same Docker Engine. Why can it still be declared `external: true`? What does *external* describe here?

**Exercise 8 — Segmentation.** Design an API + PostgreSQL stack: only the API connects to `shared`, while both API and DB connect to a Compose-managed `backend` network. Explain what changes if you also attach DB directly to `shared`.

**Exercise 9 — CI.** Two test jobs run in parallel on the same Engine. Propose per-job network naming, how to pass `SHARED_NETWORK_NAME` to both Compose projects, existence-check commands, and a cleanup plan that does not disrupt the other job.

**Exercise 10 — Diagnostics.** `docker compose config --quiet` succeeds, yet `up` reports the external network could not be found. List at least three check steps and why passing `config` does not guarantee the resource has been created.

**Completion criteria:** You declare external networks accurately, know how to create and inspect networks before `up`, prove that two projects sharing a network connect via names/aliases and container ports, and clearly explain lifecycle boundaries, security, and cleanup responsibilities.

## Conclusion

`external: true` allows Docker Compose to **join a pre-existing network** rather than creating, project-prefixing, and deleting that network during the stack's lifecycle. This feature is valuable when multiple Compose projects need to communicate via Docker DNS using service names or aliases. To operate safely, verify the network on the right Docker Engine, declare `name` clearly, use **container ports instead of host-published ports**, avoid duplicate aliases, and attach only strictly necessary services. Combining shared networks with private networks for databases, secrets, healthchecks, and retry logic enables building reproducible development/integration testing environments without losing control over resource ownership or security.
