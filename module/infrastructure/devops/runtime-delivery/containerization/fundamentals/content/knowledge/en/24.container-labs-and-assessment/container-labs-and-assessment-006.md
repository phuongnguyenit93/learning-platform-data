# Lab Connecting an Application to a Database via a User-Defined Network

In the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter, this lab builds a user-defined bridge network, runs PostgreSQL, and connects a containerized application to the database using an internal DNS name. Learners observe how containers communicate across network namespaces, IP addresses, and service ports, while verifying that the database does not need to publish ports to the host for an application on the same network to reach it.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lab connects knowledge of network namespaces, bridges, veth pairs, DNS, and port mapping to a practical deployment scenario featuring an application tier and a database tier.

## Practice Objectives

After completing this lab, learners will be able to:

- Create and inspect a user-defined bridge network.
- Understand the roles of network namespaces, bridges, and veth pairs in container connectivity.
- Connect containers using names or network aliases instead of hardcoding IP addresses.
- Distinguish internal container ports from ports published to the host.
- Launch PostgreSQL with a named volume and a health check.
- Build an application image and pass connection configuration via environment variables.
- Test DNS resolution, TCP connectivity, and database queries from the application.
- Identify errors caused by wrong hostnames, wrong ports, separate networks, unready databases, and wrong credentials.
- Collect logs, `inspect` output, and network metadata for troubleshooting.
- Clean up the lab environment while keeping control over data in volumes.

## 1. Lab Architecture

We deploy two containers on the same user-defined bridge network:

- **`lab-db`:** runs PostgreSQL, listening on port 5432 inside the container.
- **`lab-app`:** runs a sample HTTP API, listening on port 8080 inside the container.
- **`lab-net`:** user-defined bridge network connecting both containers.
- **`lab-db-data`:** named volume storing PostgreSQL data.

The application connects to the database via the hostname **`database`** on port 5432. This hostname is declared as a network alias on the database container. Only the application's HTTP port is published to the host loopback interface for learners to test. The PostgreSQL port is not published to the host.

~~~mermaid
flowchart LR
    U["Browser / curl on host"] -->|"127.0.0.1:18080"| A
    subgraph H["Docker host"]
      subgraph N["User-defined bridge: lab-net"]
        A["lab-app<br/>HTTP :8080"]
        D["lab-db<br/>PostgreSQL :5432"]
        A -->|"DNS: database<br/>TCP :5432"| D
      end
      V[("Named volume<br/>lab-db-data")] --- D
    end
~~~

Connection flow:

1. A client on the host calls `127.0.0.1:18080`.
2. Docker forwards the connection via port publishing to port 8080 on `lab-app`.
3. The application receives the request and opens a PostgreSQL connection to `database:5432`.
4. The user-defined network's internal DNS resolves `database` to the database container's address on that network.
5. PostgreSQL processes the query and returns the result to the application.
6. The application returns JSON to the client.

Container IP addresses can change when containers are recreated. Using service names or network aliases makes application configuration more stable.

## 2. Distinguishing Address and Port Types

| Value | Where Used? | Meaning |
|---|---|---|
| `database` | From `lab-app` to PostgreSQL | DNS name / network alias of the database |
| `5432` | Between the two containers | PostgreSQL port inside the network |
| `8080` | Inside `lab-app` | HTTP port the application listens on |
| `127.0.0.1:18080` | From host to `lab-app` | Published host address and host port |
| IP of `lab-db` | Inside `lab-net` | Dynamic address assigned by Docker to the endpoint |

Inside the `lab-app` container, `localhost` points solely to `lab-app`'s own network namespace. Therefore, setting `DB_HOST=localhost` causes the application to look for PostgreSQL inside the application container itself and typically fail.

The application must use hostname `database` and internal port `5432`. Host port `18080` is only for external clients calling the API. Do not use `18080` as the PostgreSQL port.

The `EXPOSE` instruction in a Dockerfile is metadata describing the port an application expects to use; it does not automatically publish the port to the host. Port publishing is configured when creating the container using the `-p` flag or equivalent configuration.

## 3. Preparing the Environment

Requirements:

- Running Docker Engine or Docker Desktop.
- Docker CLI and daemon access permissions.
- A terminal capable of running Docker commands.
- Python does not need to be installed on the host because the application will be built inside an image.
- An HTTP client tool such as `curl` or PowerShell `Invoke-RestMethod`.

Check the daemon and context:

~~~bash
docker version
docker context show
docker info
~~~

If the Docker CLI targets a remote context, containers and networks are created on that daemon rather than necessarily on the local machine. Confirm the right host before starting the lab.

Create a working directory, for example:

~~~text
container-network-lab/
├── Dockerfile
├── requirements.txt
└── app.py
~~~

The files below contain sample contents to create inside this directory.

## 4. Creating the User-Defined Bridge Network

Create the network:

~~~bash
docker network create --driver bridge lab-net
~~~

Inspect:

~~~bash
docker network ls
docker network inspect lab-net
~~~

A user-defined bridge network creates an isolated connectivity domain on the same Docker host. Containers attached to the network can communicate using IP addresses and Docker-managed DNS names.

Compared to the default bridge network, a user-defined bridge provides more convenient resolution of container names and network aliases. The application does not need to know which IP address was assigned to the database.

You can inspect the driver and subnet:

~~~bash
docker network inspect \
  --format 'Name={{.Name}} Driver={{.Driver}} IPAM={{json .IPAM.Config}}' \
  lab-net
~~~

Docker typically allocates a private subnet for a bridge network. Do not assume a fixed subnet; check the `inspect` output on the host where you are practicing.

### How Do Network Namespaces and Bridges Work?

Each container has its own network namespace containing its own interfaces, routing table, and network configuration. When Docker connects a container to a bridge network, the runtime sets up one end of a `veth` pair inside the container's namespace and the other end on the host side. The host-side end is attached to the corresponding Linux bridge.

With two containers on the same bridge:

- Each container has its own interface and IP address.
- The Linux bridge forwards frames between endpoints on the same network.
- Docker provides internal DNS to resolve container names or aliases.
- Traffic to container ports can flow directly across the bridge network.
- Port publishing creates an access path from the host or external networks as configured.

You do not need to create `veth` pairs or configure bridges manually in this lab; Docker manages those components when containers connect to networks.

## 5. Creating a Named Volume for PostgreSQL

Create the volume:

~~~bash
docker volume create lab-db-data
docker volume inspect lab-db-data
~~~

Volumes separate database data from the container's writable layer. When the database container is removed and recreated, data can persist if the volume is reattached and not deleted.

In this lab, the volume is mounted at `/var/lib/postgresql/data`, which is the default data location for the PostgreSQL image used in the example.

Do not use this volume for production data. The illustrative password and lab data are strictly for practice.

## 6. Starting PostgreSQL on `lab-net`

Run the database:

~~~bash
docker run -d \
  --name lab-db \
  --network lab-net \
  --network-alias database \
  --env POSTGRES_DB=labdb \
  --env POSTGRES_USER=labuser \
  --env POSTGRES_PASSWORD=lab-only-password \
  --mount source=lab-db-data,target=/var/lib/postgresql/data \
  --health-cmd "pg_isready -U labuser -d labdb" \
  --health-interval 5s \
  --health-timeout 3s \
  --health-retries 12 \
  postgres:16-alpine
~~~

Key options:

| Option | Purpose |
|---|---|
| `--name lab-db` | Names the container for `inspect` and log viewing |
| `--network lab-net` | Connects the database to the user-defined network |
| `--network-alias database` | Creates the DNS alias `database` on the network |
| `POSTGRES_DB` | Creates the initial database |
| `POSTGRES_USER` | Creates the initial user |
| `POSTGRES_PASSWORD` | Sets the password for the lab user |
| `--mount` | Stores data in the named volume |
| `--health-cmd` | Checks whether PostgreSQL is ready to accept connections |

The password here is an illustrative value. In real environments, do not put passwords directly in shell history, committed Compose files, or pipeline logs. Use a secret manager or appropriate secret injection mechanism.

Inspect the container:

~~~bash
docker ps -a --filter name=lab-db
docker logs lab-db
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' lab-db
~~~

The database may need a few seconds for first-time initialization. A container being `running` does not guarantee PostgreSQL is ready to accept queries. Wait for health status to become `healthy` before running the application.

In Bash, you can wait in a loop:

~~~bash
for attempt in $(seq 1 30); do
  DB_HEALTH=$(docker inspect --format '{{.State.Health.Status}}' lab-db)
  if [ "$DB_HEALTH" = "healthy" ]; then
    echo "PostgreSQL is healthy"
    break
  fi
  sleep 2
done

test "$(docker inspect --format '{{.State.Health.Status}}' lab-db)" = "healthy"
~~~

In PowerShell:

~~~powershell
$dbHealth = ""
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    $dbHealth = docker inspect --format '{{.State.Health.Status}}' lab-db
    if ($dbHealth -eq "healthy") {
        break
    }
    Start-Sleep -Seconds 2
}
if ($dbHealth -ne "healthy") {
    docker logs lab-db
    throw "PostgreSQL did not become healthy"
}
~~~

If it times out, inspect `docker logs lab-db`, verify the volume, and check configuration details before proceeding.

## 7. Creating the Sample Application Connecting to PostgreSQL

The sample application is a small HTTP server written in Python. It exposes two endpoints:

- `/health`: checks whether the HTTP process responds.
- `/db-check`: opens a PostgreSQL connection and runs a query reading database/user info.

Create `requirements.txt`:

~~~text
psycopg[binary]==3.2.3
~~~

Create `app.py`:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg

DB_HOST = os.getenv("DB_HOST", "database")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "labdb")
DB_USER = os.getenv("DB_USER", "labuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
            return

        if self.path == "/db-check":
            try:
                with psycopg.connect(
                    host=DB_HOST,
                    port=DB_PORT,
                    dbname=DB_NAME,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    connect_timeout=3,
                ) as connection:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT current_database(), current_user"
                        )
                        row = cursor.fetchone()

                self.send_json(
                    200,
                    {
                        "status": "connected",
                        "database": row[0],
                        "user": row[1],
                        "db_host": DB_HOST,
                        "db_port": DB_PORT,
                    },
                )
            except Exception as error:
                self.send_json(
                    503,
                    {
                        "status": "db_unavailable",
                        "error_type": type(error).__name__,
                    },
                )
            return

        self.send_json(404, {"error": "not_found"})

    def log_message(self, format_string, *args):
        print(format_string % args, flush=True)


server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
print("Application listening on 0.0.0.0:8080", flush=True)
server.serve_forever()
~~~

The application binds to `0.0.0.0` inside the container to accept connections across the container's network interface. If it bound only to `127.0.0.1`, requests from the host via port publishing or from other containers would not reach the listener.

`/health` checks only the HTTP server. `/db-check` checks database connectivity. Separating the two endpoints helps distinguish a responsive process from dependency readiness.

## 8. Building the Application Image

Create `Dockerfile`:

~~~dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

USER 10001:10001

EXPOSE 8080

CMD ["python", "app.py"]
~~~

Build the image:

~~~bash
docker build -t lab-db-client:1.0 .
~~~

Inspect the image:

~~~bash
docker image inspect \
  --format 'Id={{.Id}} User={{.Config.User}} ExposedPorts={{json .Config.ExposedPorts}}' \
  lab-db-client:1.0
~~~

The image runs the application as UID/GID 10001. Because the sample application does not need to write files in its working directory, it can run as an unprivileged user.

`EXPOSE 8080` describes the port used by the application. It does not create a port mapping; ports are published when running the container.

## 9. Running the Application on the Same User-Defined Network

Start the app:

~~~bash
docker run -d \
  --name lab-app \
  --network lab-net \
  --publish 127.0.0.1:18080:8080 \
  --env DB_HOST=database \
  --env DB_PORT=5432 \
  --env DB_NAME=labdb \
  --env DB_USER=labuser \
  --env DB_PASSWORD=lab-only-password \
  lab-db-client:1.0
~~~

Key details:

- `--network lab-net` places the app on the same network as the database.
- `DB_HOST=database` uses the network alias declared for PostgreSQL.
- `DB_PORT=5432` is the internal PostgreSQL port within the network.
- `--publish 127.0.0.1:18080:8080` exposes the app's HTTP port only on the host loopback.
- The database does not need `-p 5432:5432` for the app to reach it over the bridge network.

Inspect:

~~~bash
docker ps --filter name=lab-app
docker logs lab-app
docker inspect --format '{{json .NetworkSettings.Networks}}' lab-app
docker inspect --format '{{json .NetworkSettings.Networks}}' lab-db
~~~

Both containers must appear on `lab-net`. If one container is not attached to this network, they cannot use its internal DNS to discover each other.

## 10. Testing Internal DNS Resolution

From the application container, resolve the `database` alias:

~~~bash
docker exec lab-app python -c "import socket; print(socket.gethostbyname('database'))"
~~~

This prints the IP address returned by internal DNS for `database`. The IP is a point-in-time observation and should not be hardcoded into application configs.

You can inspect network endpoints and aliases:

~~~bash
docker network inspect lab-net
~~~

Inspect details with formatting:

~~~bash
docker network inspect \
  --format '{{json .Containers}}' \
  lab-net
~~~

To test DNS from a temporary container:

~~~bash
docker run --rm --network lab-net python:3.12-slim \
  python -c "import socket; print(socket.getaddrinfo('database', 5432))"
~~~

The temporary container must also be attached to `lab-net`. Running a similar lookup on the host without a matching DNS record produces a different result because this internal DNS is scoped to endpoints on the Docker network.

## 11. Testing TCP and PostgreSQL Readiness

Use the `pg_isready` utility included in the PostgreSQL image to check from another container on the same network:

~~~bash
docker run --rm --network lab-net postgres:16-alpine \
  pg_isready -h database -p 5432 -U labuser -d labdb -t 3
~~~

The result confirms a client on the network can resolve the hostname and connect to the PostgreSQL listener. `pg_isready` checks whether the server accepts connections; it does not replace an application query or verify all permissions.

Test from the application endpoints:

~~~bash
curl --fail --show-error http://127.0.0.1:18080/health
curl --fail --show-error http://127.0.0.1:18080/db-check
~~~

In PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:18080/health
Invoke-RestMethod http://127.0.0.1:18080/db-check
~~~

Expected response from `/health`:

~~~json
{
  "status": "ok"
}
~~~

Expected response from `/db-check` looks like:

~~~json
{
  "status": "connected",
  "database": "labdb",
  "user": "labuser",
  "db_host": "database",
  "db_port": 5432
}
~~~

IP addresses or server metadata can vary across runs; this example confirms the application connected to the right database and user.

## 12. Observing the Connection Path

Check the application's port publishing:

~~~bash
docker port lab-app
~~~

Expected output shows host port `18080` mapped to container port `8080`. For the database:

~~~bash
docker port lab-db
~~~

No port mapping is declared for PostgreSQL. This does not prevent `lab-app` from connecting to `database:5432` because both containers communicate directly across `lab-net`.

You can view the IP addresses of both containers:

~~~bash
docker inspect \
  --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' \
  lab-app

docker inspect \
  --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' \
  lab-db
~~~

These addresses help with diagnostics, though applications should continue using hostnames. When the database container is replaced, Docker may assign a different IP and update internal DNS.

## 13. Testing Network Isolation

Create a second network:

~~~bash
docker network create isolated-net
~~~

Run a PostgreSQL client container on the new network and try resolving `database`:

~~~bash
docker run --rm --network isolated-net postgres:16-alpine \
  pg_isready -h database -p 5432 -U labuser -d labdb -t 2
~~~

The expected result is failure to resolve or connect to the database in `lab-net`, because the test container is not attached to that network. This demonstrates the connectivity boundary of a user-defined network.

Remove the test network:

~~~bash
docker network rm isolated-net
~~~

If a container is attached to both networks, it can communicate with endpoints in both network domains according to routing and policy. Therefore, network attachment must follow least-connectivity principles.

## 14. Intentional Fault-Injection Exercises

The small exercises below help identify each error class. After each change, restore the working configuration before moving to the next step.

### Exercise A: Wrong Hostname

Recreate a test app container with `DB_HOST=wrong-database`, call `/db-check`, and observe the name resolution failure. The sample app returns HTTP 503 with the exception type, without exposing credentials or connection strings.

Example running a DNS check container on the network:

~~~bash
docker run --rm --network lab-net python:3.12-slim \
  python -c "import socket; print(socket.gethostbyname('wrong-database'))"
~~~

This command is expected to fail because the alias is not declared.

### Exercise B: Wrong Port

Set `DB_PORT=5433` in the app configuration and call `/db-check`. The connection will fail because PostgreSQL is listening on port `5432` inside the network.

### Exercise C: Database Not Yet Ready

Start the app immediately after creating the database for the first time, before database health turns `healthy`. Observe `/health` returning success while `/db-check` temporarily returns 503. This shows why process health and dependency readiness must be observed separately.

### Exercise D: Different Network

Disconnect the app from the network:

~~~bash
docker network disconnect lab-net lab-app
~~~

Check alias resolution from inside the app's network namespace:

~~~bash
docker exec lab-app python -c "import socket; print(socket.gethostbyname('database'))"
~~~

The command is expected to fail because the app no longer has an endpoint on `lab-net` to use the `database` DNS alias. Reconnect:

~~~bash
docker network connect lab-net lab-app
~~~

Then call `/db-check` again. New requests open new connections and succeed once network connectivity is restored.

## 15. Diagnosing When the Application Cannot Connect to the Database

Start from status information:

~~~bash
docker ps -a
docker logs lab-app
docker logs lab-db
docker inspect lab-app
docker inspect lab-db
docker network inspect lab-net
~~~

Failure classification table:

| Symptom | Common Cause | How to Check |
|---|---|---|
| `could not translate host name` | Wrong hostname or app not on the same network | Check `DB_HOST`, aliases, and `network inspect` |
| `connection refused` | PostgreSQL not listening, wrong port, or container stopped | Check health, logs, and `DB_PORT` |
| `timeout expired` | Route/network interrupted or server unresponsive | Check membership, IPs, firewall, and DB status |
| `password authentication failed` | Wrong user/password or volume already initialized with old credentials | Check environment variables and volume state |
| `database does not exist` | Wrong `DB_NAME` or database not yet created | Check `POSTGRES_DB` and existing databases |
| App health passes but DB check fails | HTTP process is healthy but dependency has an error | Check `/health` and `/db-check` separately |
| Host cannot reach app | Port not published, bound to wrong interface, or app not listening | Check `docker port` and app logs |
| DNS works but query fails | TCP/auth/database/schema or SQL permission error | Inspect exact error at the PostgreSQL layer |

### Causes to Distinguish Carefully

**Hostname:** Use the exact container name or network alias within the same network. Do not use an arbitrary service name if no matching alias was declared.

**Port:** Container-to-container traffic uses the port the database process listens on, not the host port published for external clients.

**Network membership:** Both containers must share at least one routable network between them.

**Readiness:** PostgreSQL may take time to initialize. Use health checks and bounded retries.

**Credentials:** `POSTGRES_PASSWORD` is used only when the image initializes an empty data directory for the first time. If a named volume already contains an initialized database, changing environment variables will not change an existing user's password. Update credentials via appropriate SQL commands or use a fresh lab volume after confirming old data can be discarded.

**DNS/IP:** Container IPs can change on recreation. Use DNS aliases instead of storing IPs in environment variables or config files.

## 16. Recreating the Database and Testing Persistence

Named volumes preserve data after removing the database container. Verify in the lab:

1. Call `/db-check` to confirm the database is working.
2. Note the `lab-db-data` volume.
3. Remove the database container after confirming this is solely a lab environment.
4. Recreate the database container with the same volume and compatible initialization configuration.
5. Re-verify data and connectivity.

Remove the database container:

~~~bash
docker rm -f lab-db
~~~

Recreate the container with the same volume:

~~~bash
docker run -d \
  --name lab-db \
  --network lab-net \
  --network-alias database \
  --env POSTGRES_DB=labdb \
  --env POSTGRES_USER=labuser \
  --env POSTGRES_PASSWORD=lab-only-password \
  --mount source=lab-db-data,target=/var/lib/postgresql/data \
  --health-cmd "pg_isready -U labuser -d labdb" \
  --health-interval 5s \
  --health-timeout 3s \
  --health-retries 12 \
  postgres:16-alpine
~~~

Wait for `healthy` status, then call `/db-check` again. Because the volume is already initialized, the PostgreSQL image uses the existing data instead of creating a new database from the initial `POSTGRES_*` variables. Therefore, changing environment variables is not a way to alter passwords or databases in an existing data directory.

In real systems, always back up databases per standard procedures before replacing containers or modifying storage. This lab uses test data only.

## 17. Optional: Deploying the Same Topology with Docker Compose

After understanding the individual CLI commands, you can declare the same topology in Compose. Example `compose.yaml`:

~~~yaml
services:
  database:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-lab-only-password}
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U labuser -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - app-db-net

  app:
    build: .
    environment:
      DB_HOST: database
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: labuser
      DB_PASSWORD: ${POSTGRES_PASSWORD:-lab-only-password}
    ports:
      - "127.0.0.1:18080:8080"
    depends_on:
      database:
        condition: service_healthy
    networks:
      - app-db-net

networks:
  app-db-net:
    driver: bridge

volumes:
  db-data:
~~~

In Compose, the service name `database` acts as the internal hostname on the shared network. Compose creates the project network and attaches the services to it.

Start:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs
~~~

Test the endpoint:

~~~bash
curl --fail http://127.0.0.1:18080/db-check
~~~

Stop and remove the project containers and network:

~~~bash
docker compose down
~~~

`down` preserves named volumes by default. Running `docker compose down --volumes` deletes the project's volumes. Use that flag only when intentionally resetting lab data and after confirming nothing needs to be kept.

Compose provides a reproducible way to describe topologies. The lab uses Docker CLI commands initially so learners can directly observe how networks, aliases, volumes, and port mappings are configured.

## 18. Security and Operational Principles

When connecting an application to a database, restrict access paths:

- Attach the app and database only to the shared networks required.
- Do not publish database ports to the host without an explicit operational requirement.
- Use dedicated credentials for the application with least-privilege permissions on the database.
- Never store production passwords in image layers or Dockerfiles.
- Inject secrets using a secret manager or platform-supported secret mechanism.
- Never use lab passwords in real environments.
- Run the application as an unprivileged user.
- Restrict write permissions and mount volumes only at required data directories.
- Log connection errors without printing passwords or connection strings containing secrets.
- Use health/readiness checks with sensible timeouts and retries.
- Monitor volume capacity and maintain backup/restore plans for important data.

User-defined networks establish connectivity domains and internal DNS, yet do not replace authentication, authorization, or application-level encryption. If your threat model requires it, add TLS between app and database, platform network policies, and database-level access controls.

## 19. Cleaning Up the Lab

Stop and remove both containers:

~~~bash
docker rm -f lab-app lab-db
~~~

Remove the user-defined network once no endpoints remain attached:

~~~bash
docker network rm lab-net
~~~

The named volume persists independently after removing containers. Check:

~~~bash
docker volume inspect lab-db-data
docker system df -v
~~~

To completely reset lab data, remove the volume only after confirming data is no longer needed:

~~~bash
docker volume rm lab-db-data
~~~

Do not run `docker system prune --volumes` indiscriminately to clean up a lab because a broad command can affect unrelated volumes on the daemon. Removing explicitly named resources reduces the risk of impacting other projects.

## 20. Deliverables to Submit

A complete lab submission should record:

- Output of `docker network inspect lab-net` while the network exists.
- `healthy` status of `lab-db`.
- Image ID of `lab-db-client:1.0`.
- DNS resolution output for `database` from `lab-app`.
- `pg_isready` output from a client container on `lab-net`.
- Responses from `/health` and `/db-check`.
- Test results when the app is disconnected from the network and after reconnecting.
- Logs if any error occurred, with root cause and fix.
- Cleanup results confirming whether the volume was preserved or deleted as requested.

Do not include real passwords in reports. Replace credentials with masked placeholders when submitting results.

## 21. Lab Assessment Checklist

- [ ] Created user-defined bridge network named `lab-net`.
- [ ] Created named volume for PostgreSQL.
- [ ] Ran PostgreSQL on `lab-net` with alias `database`.
- [ ] Did not publish port 5432 to the host.
- [ ] Confirmed PostgreSQL `healthy` before testing the app.
- [ ] Built application image from `Dockerfile`.
- [ ] Ran the app on the same network as the database.
- [ ] Configured `DB_HOST` with alias `database`.
- [ ] Distinguished `DB_PORT` `5432` from host port `18080`.
- [ ] Resolved the DNS name from the app container.
- [ ] Successfully connected to and queried PostgreSQL.
- [ ] Called the HTTP endpoint from the host via loopback.
- [ ] Observed failure when the app left the shared network.
- [ ] Reconnected the network and confirmed recovery.
- [ ] Cleaned up containers/networks within scope.
- [ ] Kept or deleted the named volume intentionally.

## Common Misconceptions

### Using `localhost` as the Database Hostname

Inside the application container, `localhost` points to the application container itself. Use the database's network alias or service name.

### Using the Host Port for Container-to-Container Connections

Containers on the same user-defined network connect to the service's internal container port. Host ports are only for traffic arriving through the host.

### Database Ports Must Be Published for the App to Connect

Containers on the same network communicate directly via container ports. Publishing is needed only when clients from the host or external networks need access.

### Container Running Means the Database Is Ready

PostgreSQL may still be initializing. Check health or readiness before running queries.

### Container IPs Are Always Fixed

IPs can change when containers are recreated or networks change. Use DNS names/aliases.

### Container Names Automatically Resolve Across All Networks

Names and aliases apply only within networks to which an endpoint is attached. Containers on other networks do not automatically resolve those names.

### `EXPOSE` Automatically Opens Ports to the Host

`EXPOSE` is solely image metadata. Port publishing is required to expose ports via the host.

### Changing `POSTGRES_PASSWORD` Changes the Password in an Existing Volume

Initialization variables apply only when the data directory is uninitialized. Existing data requires changing credentials through database operations.

### Removing a Container Deletes Its Named Volume

Named volumes have independent lifecycles and typically persist after container removal. Check volumes before cleanup.

### User-Defined Networks Replace Database Security

Networks scope connectivity domains, yet do not replace authentication, authorization, TLS, or secret management.

## Self-Check Questions

1. How does a user-defined bridge network differ from the default bridge regarding DNS?
2. What boundary does a network namespace provide for each container?
3. How do `veth` pairs and Linux bridges participate in the connection path?
4. Why does the app use hostname `database` rather than the PostgreSQL container's IP?
5. In this lab, what values must `DB_HOST` and `DB_PORT` receive?
6. Why does the database not need port 5432 published to the host?
7. Which container port on `lab-app` does host port 18080 map to?
8. Does `EXPOSE` in a Dockerfile automatically create a port mapping?
9. How do you distinguish a healthy HTTP process from a healthy database connection?
10. Why can a container on `isolated-net` not resolve aliases belonging to `lab-net`?
11. If the app resolves DNS yet receives `connection refused`, what should be checked?
12. Why does changing `POSTGRES_PASSWORD` not automatically update the password of a database already present in a volume?
13. When the database container is removed, is the named volume deleted?
14. Describe how to diagnose why an app fails to connect to the database after container recreation.
15. Extend the lab by adding a worker container that only accesses the database and publishes no ports to the host.

Upon completing this lab, learners can build a private container network, connect applications to databases via internal DNS, verify connectivity at each layer, and troubleshoot errors without relying on static IP addresses or exposing databases to the host.
