# Understanding Declarative Configuration and How Compose Converges Applications to Desired State

Docker Compose lets you describe **a multi-container application** using YAML: which image each service uses, which networks it communicates over, which ports it exposes, where it stores data, and under what conditions it is considered ready. When running `docker compose up`, Compose reads the configuration, compares it against existing project resources in Docker Engine, and then creates, starts, or recreates the necessary containers.

This is the spirit of **declaring desired state**: describe the target outcome, and let the tool perform the corresponding operations. A crucial point to understand accurately is that Compose **is not a continuous controller** like Kubernetes. Once `up -d` finishes, Compose does not automatically detect and apply subsequent YAML edits or self-heal unhealthy containers. To apply new declarations, the operator must invoke the appropriate command again.

## 1. From Manual Command Sequences to a Declarative Model

Suppose a data-management application consists of PostgreSQL and Adminer. When running each container manually, you must create the network, provision the volume, pass environment variables, configure passwords, and manage startup order yourself. If a container is replaced, you must faithfully re-enter all the old flags.

With Compose, the same intent is expressed in `compose.yaml`:

| Approach | Mindset | Consequence |
| --- | --- | --- |
| Imperative | "Create network, create volume, run DB, wait for DB ready, run web." | The operator maintains the step sequence and handles exceptions. |
| Declarative | "Services `db` and `adminer` must exist on an internal network; DB has a volume; web waits for DB healthy." | Compose derives the actions needed to reach that model. |

**Desired state** is the declared model. **Actual state** consists of the existing containers, networks, volumes, and their running status. Compose brings these two closer together each time you run `up`. For example, if the Adminer container does not yet exist, Compose creates it; if its port definition changes, Compose recreates the container to apply the new config; if no changes apply, the container can be reused.

## 2. The Model Compose Reads and Applies

A project typically uses `compose.yaml` or `compose.yml`. From the specified configuration files, Compose performs:

1. Parses YAML; merges multiple Compose files if used; interpolates variables such as `${ADMINER_PORT:-8080}` using shell variables and `.env` according to Compose precedence rules.
2. Builds the project model containing services, networks, volumes, secrets, runtime configurations, and dependency relationships.
3. When `docker compose up` is called, compares the model against existing Docker resources in the project, creates missing pieces, starts stopped containers, or recreates containers whose configuration/image changed.
4. Starts services according to dependency relationships, reflecting results through `ps`, logs, and healthcheck status.

~~~mermaid
flowchart TD
    A["compose.yaml + environment variables + secrets"] --> B["Interpolated Compose model"]
    B --> C["Compare against existing project resources"]
    C --> D{"Any differences?"}
    D -->|Missing resources| E["Create network, volume, container"]
    D -->|Service definition or image changed| F["Recreate affected container"]
    D -->|Already matches| G["Keep existing container"]
    E --> H["Start according to dependencies"]
    F --> H
    G --> H
    H --> I["Observe: ps / logs / healthcheck"]
~~~

**Project** is the resource naming scope of a Compose stack. Two directories using the same project name on one Docker Engine can affect the same set of resources; assign distinct project names for different environment instances using `name` or the `-p` option.

| YAML Component | Role in Desired State |
| --- | --- |
| `services` | Defines application components to run as containers. |
| `image` / `build` | Specifies the image to use or how to build the service's image. |
| `ports` | Maps container ports to the host; distinct from internal communication between services. |
| `environment` / `env_file` | Passes configuration into the container process environment. |
| `networks` | Establishes connectivity between services and enables DNS resolution by service name. |
| `volumes` | Persists data outside the container lifecycle. |
| `secrets` | Supplies sensitive data via mounted files to authorized services. |
| `healthcheck` | Defines the probe used to mark a container healthy or unhealthy. |
| `depends_on` | Specifies startup order and dependency wait conditions. |
| `restart` | Docker Engine policy for restarting a container after its process exits. |

A **service** is a logical definition, while a **container** is its runtime realization. A container may be replaced after an update, yet the service hostname (such as `db`) on the Compose network still allows components to find each other without relying on a specific container IP.

## 3. Hands-On: PostgreSQL and Adminer Stack

Goal: declare two services, allow host access to the Adminer UI, keep the DB exposed only on the internal network, persist DB data, and wait for the DB to accept connections before starting Adminer. This example targets development/testing; production deployments require additional operational and security measures.

**Prerequisites:** Docker Engine/Docker Desktop and Docker Compose CLI v2 installed. Verify with `docker compose version`. Create the directory:

~~~text
compose-lab/
├── compose.yaml
├── .env
└── secrets/
    └── db_password.txt
~~~

Contents of `compose.yaml`:

~~~yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${DB_USER:-demo}
      POSTGRES_DB: ${DB_NAME:-demo_db}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - internal
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - internal

networks:
  internal:
    driver: bridge

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

The `.env` file holds non-sensitive values:

~~~dotenv
DB_USER=demo
DB_NAME=demo_db
ADMINER_PORT=8080
~~~

Create `secrets/db_password.txt` containing **a dedicated, strong password on a single line**. Do not commit this file to Git; add `secrets/` to `.gitignore`, set appropriate file read permissions, and manage backups if needed. A Compose secret backed by a local file does not automatically turn into an encrypted secret store or provide centralized access control.

### Why Is It Declared This Way?

- **`name: compose-lab`:** sets the project name so resources belonging to the same stack are consistently identified.
- **`db`:** uses PostgreSQL 16; the named volume `pgdata` is mounted at PostgreSQL 16's data path `/var/lib/postgresql/data`. The DB publishes no port to the host; Adminer accesses it over the `internal` network.
- **`adminer`:** container port `8080` is mapped to `127.0.0.1:8080` on the host. This syntax allows loopback access from the machine running Docker while limiting exposure on external interfaces.
- **Service DNS:** `ADMINER_DEFAULT_SERVER: db` tells Adminer the PostgreSQL hostname is the service name `db`. There is no need to hardcode container IP addresses, which can change upon recreation.
- **Healthcheck:** `pg_isready` checks whether PostgreSQL is accepting connections. It does **not** prove credentials are correct, schemas have finished migrating, or full business logic is ready.
- **`depends_on: condition: service_healthy`:** tells Compose to wait for `db`'s healthcheck to succeed before starting `adminer`. This is a startup guarantee, not continuous self-healing for errors occurring later.
- **Secret file:** the official PostgreSQL image supports `POSTGRES_PASSWORD_FILE`. Compose mounts the secret at `/run/secrets/db_password` for the `db` service, avoiding embedding passwords directly in YAML or interpolated output.
- **Variable interpolation:** `${DB_NAME:-demo_db}` means use the supplied value, or fall back to the default if missing or empty. `$$` inside the healthcheck is converted by Compose into `$` so the shell inside the container reads `POSTGRES_USER`/`POSTGRES_DB` at check time.
- **`restart: unless-stopped`:** Docker Engine can restart a container when its process exits. A container that is still running but marked `unhealthy` **is not automatically restarted** solely by the healthcheck.

**Distinguishing `.env` and container environment:** `.env` is used by Compose to interpolate fields in YAML; it does not automatically pass every variable into containers. To inject variables into a container, declare them via `environment`, `env_file`, or another supported mechanism. For sensitive data, use a secret mount rather than placing password values in `environment`.

### Running and Verifying

In the directory containing `compose.yaml`, run:

~~~bash
docker compose version
docker compose config
docker compose up -d --wait
docker compose ps
~~~

`docker compose config` displays the interpolated and normalized configuration, which is very useful for catching invalid YAML, incorrect port values, or undeclared variables. Note: if a configuration places passwords directly in environment variables, this command can print those values to the terminal or shared logs.

`docker compose up -d --wait` starts the services and waits until they reach running or healthy state according to declared healthchecks. If your Compose version does not support `--wait`, use `docker compose up -d` and then inspect with `docker compose ps` and logs. The `adminer` service in this example has no healthcheck, so a container state of "running" does not necessarily mean the web UI is ready to respond yet.

On the Docker host, open **http://localhost:8080**. In Adminer, choose system PostgreSQL, server `db`, user `demo`, database `demo_db`, and enter the password from `secrets/db_password.txt`. The name `db` resolves inside the container network; the host outside that network typically cannot resolve that name.

You can check the DB and view logs:

~~~bash
docker compose exec db pg_isready -U demo -d demo_db
docker compose logs --tail=100 db
~~~

These commands assume the user and database are `demo`/`demo_db`. If you change variables in `.env`, adjust the diagnostic arguments accordingly.

## 4. Reconciliation Behavior When Re-Running `up`

| Actual state or change | Expected behavior when running `docker compose up -d` |
| --- | --- |
| Project does not exist yet | Creates required networks, volumes, and containers; starts services according to dependencies. |
| Service is running and current config/image is unchanged | Existing running container can be reused. |
| A service's container is stopped | Restarts the container to match the service's run specification. |
| `adminer` port mapping changed in YAML/`.env` | Recreates the `adminer` container with the new port mapping. |
| `db` image or config changed | May recreate the DB container while still attaching the existing named volume. |
| Service removed from configuration | Container from the old definition may become an orphan; clean up explicitly with `--remove-orphans` if desired. |

Try changing `ADMINER_PORT=8080` in `.env` to `ADMINER_PORT=8081`, then run:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

Expected result: Adminer is published at `127.0.0.1:8081` instead of `127.0.0.1:8080`. The Adminer container is recreated to apply the mapping change; the PostgreSQL volume remains preserved. If you only run `docker compose restart adminer`, the port configuration **is not updated**, because `restart` only restarts the existing container. Whenever you edit YAML or interpolated variables, use `up` to apply the new model.

To explicitly adopt a newer image version from a registry, you can run:

~~~bash
docker compose pull
docker compose up -d
~~~

Compose does not automatically pull every new image from a registry and apply it simply because a remote image was updated. For exact reproducibility across environments, pin specific versions or digests instead of using the `latest` tag. Even when images are pinned, **runtime contents of volumes and secrets** remain separate inputs that must be prepared.

### Three Easily Confused Limitations

1. **`depends_on` manages startup dependencies.** If the DB drops connections after Adminer is already up, `depends_on` does not continuously stop, restart, or fix the application for you. Applications need proper timeouts and connection retries.
2. **`healthcheck` reports status; it does not auto-repair errors.** A container can be `unhealthy` while its PID 1 process keeps running. `restart: unless-stopped` does not automatically restart a container solely because its healthcheck fails.
3. **`up` is a one-time apply, not an infinite control loop.** Editing YAML does not automatically affect running containers; you must re-run `up`. Recreating containers can cause brief downtime, especially for stateful services.

## 5. Data Volumes Persist Across New Containers, Without Auto-Updating Old Data

Named volume `pgdata` keeps PostgreSQL data outside the container lifecycle. Try this practice exercise using the default user/database:

~~~bash
docker compose exec db psql -U demo -d demo_db -c "CREATE TABLE IF NOT EXISTS compose_probe (id integer PRIMARY KEY);"
docker compose exec db psql -U demo -d demo_db -c "INSERT INTO compose_probe (id) VALUES (1) ON CONFLICT DO NOTHING;"
docker compose down
docker compose up -d --wait
docker compose exec db psql -U demo -d demo_db -c "SELECT * FROM compose_probe;"
~~~

If the project name and volume stay the same, the final query still returns the row `id = 1`. This shows that **containers and data have two separate lifecycles**.

| Command | Primary effect |
| --- | --- |
| `docker compose stop` | Stops containers while keeping resources to restart later. |
| `docker compose start` | Starts previously created containers without applying new declarations. |
| `docker compose up -d` | Applies the current service model; creates or recreates containers as needed. |
| `docker compose down` | Removes containers and networks created by the project; **preserves named volumes** by default. |
| `docker compose down --volumes` | Also removes Compose-declared volumes and associated anonymous volumes; unbacked-up data is lost. |

**Note on PostgreSQL:** `POSTGRES_USER`, `POSTGRES_DB`, and the initial password in the official image are mainly used when the data directory **contains no data yet**. Changing `DB_USER`, `DB_NAME`, or secret contents once the volume is initialized does not automatically update accounts, databases, or passwords inside PostgreSQL. To change them, run appropriate SQL, migrations, or data management procedures; do not delete the volume just to force re-initialization when you have data to keep.

Therefore, a reusable Compose file reproduces the stack's **topology and runtime configuration**. It does not automatically reproduce schemas, data, existing accounts, or guarantee that migrations have run.

## 6. Diagnosing When Actual State Differs from Desired State

Inspect from interpolated configuration down to running resources:

~~~bash
docker compose config --services
docker compose config
docker compose ps --all
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
~~~

| Symptom | What to check | How to handle |
| --- | --- | --- |
| Invalid YAML or variables not interpolated as expected | `docker compose config` | Check indentation, `${VAR}` syntax, `.env`, and shell variables. |
| Secret file not found | `secrets/db_password.txt` and path in YAML | Create the file at the exact path and re-run `up`; do not commit passwords to Git. |
| Host port `8080` already in use | `up` output, `docker compose ps` | Change `ADMINER_PORT` to a free port and re-run `up`. |
| `db` reports unhealthy | `docker compose logs db`, `pg_isready` | Inspect DB initialization, volume, resources, and password. |
| Adminer cannot connect to DB | `ADMINER_DEFAULT_SERVER`, network, DB logs | Use server `db` from the container; verify DB is running and credentials match. |
| Changed Compose file but port stayed the same | `docker compose config` vs `ps` | Run `docker compose up -d`; `restart` does not apply new YAML. |
| Removed service in YAML but container remains | Orphan list and project name | If certain it is unneeded, run `docker compose up -d --remove-orphans`. |
| Changed password in secret but login still fails | Is old PostgreSQL data in the volume? | Manage passwords via SQL/DB procedures instead of deleting data. |

Do not share logs or `docker compose config` output if they contain sensitive information. When multiple environments exist, verify the project name and `-f` files being used before concluding which stack a container belongs to.

## 7. Exercises to Test Understanding

1. **Bring up the stack.** Run `config`, `up -d --wait`, `ps`, and explain why Adminer can reach `db:5432` even though the DB has no `ports`.
2. **Change desired state.** Change `ADMINER_PORT` to `8081`, re-run `up`, identify which service must have its config re-applied, and verify the new web address.
3. **Create runtime drift.** Run `docker compose stop adminer`; check `ps`; then run `docker compose up -d`. Explain why Adminer is started again.
4. **Verify persistence.** Create the `compose_probe` table/row, run `down` then `up`, and confirm the data remains. Compare the consequence of using `down --volumes`.
5. **Analyze a failure.** If the DB turns unhealthy after Adminer has already started, point out the limitations of `depends_on`, `healthcheck`, and `restart`. Propose at least one application-layer measure to handle broken connections.

**Passing criteria:** you can read the declarative model and dependencies; predict when Compose keeps, creates, or recreates containers; distinguish `running` from `healthy`; understand the difference between container and volume lifecycles; and use the right commands to inspect/apply changes when YAML diverges from runtime.

When cleaning up the lab while wanting to **keep data**, use `docker compose down`. Only use `docker compose down --volumes` if you intentionally want to wipe all test data.

## Key Takeaways

Docker Compose helps declare and repeatedly run multi-container stacks consistently through `services`, `networks`, `volumes`, environment variables, secrets, healthchecks, and dependencies. `docker compose up` converges project resources toward the declared state **at the moment the command runs**. Reliable operations still require data management, secret protection, log/health monitoring, application self-recovery mechanisms, and proper image update workflows.
