# Distinguishing Docker Engine, Docker CLI, Dockerfile, and Docker Compose

When starting with Docker, four names—**Docker Engine**, **Docker CLI**, **Dockerfile**, and **Docker Compose**—often appear in the same workflow. They are closely related yet handle different responsibilities: one component **executes containers**, one **sends commands**, one is an **instruction file for building images**, and one is a **tool for declaring and operating an entire multi-container application**.

In the **Docker Compose Overview** chapter, accurately distinguishing these four components is the foundation for using Compose to declare §services§, §networks§, §volumes§, environment variables, and §healthcheck§; rebuild development/integration testing environments; and handle dependencies, persistent data, secrets, and runtime errors.

## 1. Quick Overview: What Question Does Each Component Answer?

| Component | Nature | Core Question | Example |
|---|---|---|---|
| **Docker Engine** | Container runtime platform providing daemon and API | *Who actually creates, runs, stops, connects, and manages containers?* | Docker daemon (§dockerd§) manages containers, images, networks, and volumes. |
| **Docker CLI** | Command-line tool acting as a **client** for Docker Engine | *How do I issue commands to Docker?* | §docker build§, §docker run§, §docker ps§, §docker logs§. |
| **Dockerfile** | Text file describing the steps to **build an image** | *What is the application image built from?* | §FROM§, §WORKDIR§, §COPY§, §RUN§, §CMD§. |
| **Docker Compose** | Tool and configuration model for declaring a **multi-service application** | *How should the application's containers be brought up and operated together?* | §compose.yaml§, §docker compose up§, §docker compose down§. |

Key takeaway: **Dockerfile defines the recipe for an image; Docker Engine runs containers from images; Docker CLI and Docker Compose are two ways of asking Docker Engine to perform work.** Compose V2 is typically distributed as a Docker CLI plugin, invoked using the §docker compose§ syntax.

### Are Images and Containers Different?

- An **Image** is an immutable package in standard usage, containing the filesystem, metadata, and default configuration to instantiate containers. Images are built from a Dockerfile or pulled from a registry.
- A **Container** is an instance created/running from an image, with runtime state, environment configuration, and its own writable layer. One image can instantiate multiple containers.
- A **Volume** separates data that needs to persist from the container lifecycle. Removing and recreating a container does not by default remove a named volume.

One way to remember it: Dockerfile describes **how to package**; Docker Engine performs **the execution**; Docker CLI is **the controller**; Docker Compose describes **the whole system to run**.

## 2. How Does Each Component Work?

### 2.1. Docker Engine: The Engine Behind the Scenes

Docker Engine is the container platform consisting of an API and the §dockerd§ daemon; associated runtime/build mechanisms are used to execute requests. Engine is responsible for managing the lifecycle of containers, images, networks, and volumes. For instance, when a user runs §docker run§, Docker CLI forwards the request to Engine; Engine is what actually creates and starts the container.

Typically, the CLI communicates with Engine over a local Docker socket; Docker contexts can also be used to work with a remote Engine. On Docker Desktop, the CLI may run directly on the user's host while Docker Engine for Linux containers runs inside a Linux environment managed by Docker Desktop.

If Docker CLI is installed but cannot connect to the Docker daemon, commands requiring Engine—such as §docker ps§ or §docker compose up§—will still fail. Having the command tool installed does not mean a working Engine is available.

### 2.2. Docker CLI: Where Users Send Commands

Docker CLI is the §docker§ program, which accepts arguments and calls the Docker Engine API. Typical command groups include:

```bash
docker version                 # Check client and server (Engine) versions
docker image ls                # List images
docker build -t demo-api ./api # Request an image build from the ./api directory
docker run --rm demo-api       # Create/run a container from an image
docker ps                      # List running containers
docker logs <container-name>   # View logs of a container
```

§docker build§ uses the build mechanism (commonly BuildKit in modern Docker versions); §docker run§ requests running a container. These two operations are related but not the same.

Docker CLI can manage individual containers and other resources, yet when an application involves an API, database, cache, networks, and volumes, manually typing multiple §docker run§ commands easily leads to hard-to-reproduce setups. That is the problem Compose solves.

### 2.3. Dockerfile: Instructions for Building an Image

A Dockerfile is an **input file for the build process**, not a program that runs containers and not the configuration for an entire stack.

Example Dockerfile for a Python application:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 8000
CMD ["python", "app.py"]
```

Meaning of common instructions:

| Instruction | Effect |
|---|---|
| §FROM§ | Selects the base image. |
| §WORKDIR§ | Sets the working directory during build and runtime. |
| §COPY§ | Copies files from the build context into the image. |
| §RUN§ | Executes commands **at build time** (e.g., installing libraries). |
| §ENV§ | Sets default environment values in the image (avoid putting secrets here). |
| §EXPOSE§ | Documents the port the application is expected to listen on; does **not** publish the port to the host. |
| §CMD§ | Sets the default command when the container starts; can be overridden at runtime. |

The command §docker build -t demo-api ./api§ reads the Dockerfile in the §./api§ build context to create an image tagged §demo-api§. Running that image still requires §docker run§ or a tool like Compose asking Engine to create a container.

One Dockerfile can be used by multiple Compose configurations; conversely, Compose can use prebuilt images from a registry without needing a Dockerfile.

### 2.4. Docker Compose: Describing and Operating an Application

Docker Compose declares **the desired state of a multi-service application** in a YAML file typically named §compose.yaml§ (the name §docker-compose.yml§ is also supported). Each service specifies which image its containers run, which environment variables are needed, how networks connect, which volumes to mount, and any healthchecks and dependencies.

Example skeleton configuration:

```yaml
services:
  api:
    build: ./api
    ports:
      - "8080:8000"
  db:
    image: postgres:17-alpine
volumes: {}
```

When running §docker compose up§, Compose reads the configuration, determines which images need to be pulled or built, creates the appropriate networks and volumes, and then asks Docker Engine to create and start the containers. Compose also provides commands to inspect status, view logs, execute commands inside services, and clean up the stack.

**Compose is not Docker Engine and does not replace the daemon**: if Engine is unavailable, Compose cannot run containers on its own. Compose is also not by default a multi-host orchestration platform like Kubernetes; its common purpose is to describe and operate an application on a single Docker Engine/host for development, testing, and suitable deployments.

In Compose V2, use **§docker compose§** (with a space). The **§docker-compose§** syntax (with a hyphen) belongs to the legacy standalone tool or compatibility wrappers; modern documentation and practice should prefer Compose V2. Modern Compose files do not require a top-level §version§ field.

## 3. How Does a Command Flow Through the System?

```mermaid
flowchart TD
    Dev["User / CI"]
    CLI["Docker CLI: docker build, docker run, docker ps"]
    Compose["Docker Compose V2: docker compose up"]
    DF["Dockerfile: build recipe"]
    CY["compose.yaml: services, networks, volumes model"]
    Build["Build backend / BuildKit"]
    Engine["Docker Engine API + daemon"]
    Image[("Images")]
    Container[("Containers")]
    Network[("Networks")]
    Volume[("Volumes")]

    Dev --> CLI
    Dev --> Compose
    DF --> Build
    CLI -->|"Build request"| Build
    Build -->|"Built image"| Image
    CY --> Compose
    Compose -->|"Build request if needed"| Build
    CLI -->|"API: create/run/manage"| Engine
    Compose -->|"API: create/run/manage"| Engine
    Engine --> Image
    Engine --> Container
    Engine --> Network
    Engine --> Volume
```

Read the diagram along two flows:

1. **§docker build -t demo-api ./api§:** The CLI triggers the build mechanism, taking the Dockerfile and build context to produce the §demo-api§ image. No application container is necessarily running just because the image built successfully.
2. **§docker compose up --build -d§:** Compose reads §compose.yaml§, builds services with §build:§ when needed, prepares networks/volumes, and then asks Engine to run the containers. The §-d§ flag runs the stack in detached mode.

Note: running §docker compose build§ only builds images; §docker compose up§ is what creates and starts the stack's services.

## 4. Hands-On: Python API and PostgreSQL Managed with Compose

This example models a small development or integration testing stack. A Python API queries PostgreSQL over an internal network; the database persists data in a named volume; the API starts only after the database healthcheck reaches healthy status.

### 4.1. Project Layout

```text
demo-compose/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
```

These files are **hands-on practice examples**, not files to create inside the lesson content directory.

### 4.2. Defining the API Image with a Dockerfile

Create §api/Dockerfile§:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 8000
CMD ["python", "app.py"]
```

Contents of §api/requirements.txt§:

```text
Flask>=3.1,<4
psycopg[binary]>=3.2,<4
```

Contents of §api/app.py§:

```python
import os

import psycopg
from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/")
def index():
    with psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user")
            database, user = cur.fetchone()

    return jsonify({
        "message": "Hello from Docker Compose",
        "database": database,
        "user": user,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
```

Here, the Python HTTP server runs on port 8000 **inside** the API container. When handling a request, the API connects to PostgreSQL using hostname §db§—the service name on the Compose-managed network; hostname §localhost§ inside the API container would point to the API container itself.

### 4.3. Declaring the Entire Stack in `compose.yaml`

Create §compose.yaml§ in the root directory:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    build:
      context: ./api
    ports:
      - "127.0.0.1:8080:8000"
    environment:
      DB_HOST: db
      DB_NAME: demo
      DB_USER: demo
      DB_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
    depends_on:
      db:
        condition: service_healthy

volumes:
  db_data:
```

Create §.env§ **for local development only**:

```dotenv
DB_PASSWORD=change-this-local-demo-password
```

Explanation of the key components:

| Compose Declaration | Role |
|---|---|
| §services.api.build.context: ./api§ | Compose uses §api/Dockerfile§ to build the API image. |
| §services.db.image: postgres:17-alpine§ | Uses a prebuilt PostgreSQL image; this service needs no separate Dockerfile. |
| §ports: "127.0.0.1:8080:8000"§ | Maps port 8080 on the **host loopback** to port 8000 of the API container. |
| §environment§ | Passes runtime configuration to containers; expressions like §${DB_PASSWORD:?...}§ are substituted by Compose from environment variables when reading the file. |
| §volumes: db_data:/var/lib/postgresql/data§ | Stores PostgreSQL data in a named volume, decoupled from the database container lifecycle. |
| §healthcheck§ | Tells Compose when §db§ passes a simple readiness check via §pg_isready§. |
| §depends_on: ... condition: service_healthy§ | Delays API creation/startup until §db§ reports healthy at startup time. |
| §volumes.db_data§ | Declares a named volume created and managed by Compose per project. |

Compose automatically creates a default network for the project when no custom network is specified. Two services on the same network can discover each other by service name, so from the API you only need §DB_HOST=db§. The database has no §ports§ section because in this example only the API needs to be accessed from the host machine.

**About secrets:** §.env§ here only illustrates input variables for a local environment. §.env§ is a mechanism for supplying values to Compose interpolation, **not a secure secrets store**; values can appear when displaying configuration or inspecting container environments. Never commit real passwords and never hardcode sensitive information into Dockerfiles or images. In real environments, prefer Compose §secrets§ (where the app reads from files mounted under §/run/secrets/...§), a secret manager, or your deployment platform's secrets management mechanism.

### 4.4. Running and Observing the System

From the §demo-compose/§ directory, run:

```bash
docker version
docker compose version

docker compose config       # Validate and view the configuration after interpolation
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 api

curl http://127.0.0.1:8080/
```

When running successfully, the expected HTTP response looks like:

```json
{
  "message": "Hello from Docker Compose",
  "database": "demo",
  "user": "demo"
}
```

You can also check PostgreSQL from inside its service container:

```bash
docker compose exec db psql -U demo -d demo -c "SELECT 1;"
```

Common observation and debugging commands:

```bash
docker compose ps                     # Status of services in the project
docker compose logs -f db             # Follow database logs
docker compose logs --tail=100 api    # View the latest 100 lines of API logs
docker compose exec api sh            # Open a shell in the running API container
docker compose config --quiet         # Validate configuration without printing all values
```

To finish the exercise:

```bash
docker compose down    # Stop/remove containers and networks created by Compose
```

The §docker compose down§ command **does not remove named volumes by default**. If you intentionally want to delete test data as well, you can use §docker compose down -v§; data in the named volume §db_data§ will then be lost. Always distinguish removing containers from deleting persistent data.

The Flask application runs with the development server in this example; production systems require a proper application server along with appropriate security, monitoring, and backup configurations.

## 5. What Would You Have to Do Without Compose?

For **a single** standalone application, you can use the Docker CLI directly:

```bash
docker build -t demo-api ./api
docker run --rm -p 127.0.0.1:8080:8000 demo-api
```

These two commands demonstrate building and running, but they **are not enough to run the API from section 4**, because the API also needs PostgreSQL with matching environment variables and a shared network. If you continued using only §docker run§, you would have to do things like:

1. Create a network so the API can resolve the database hostname.
2. Create a volume to persist PostgreSQL data.
3. Run PostgreSQL with the right environment variables and volume.
4. Wait for the database to become ready before allowing the API to connect.
5. Run the API with matching network, environment, and port mapping settings.
6. Manage stopping, recreating, and cleaning up every container and resource individually.

Compose puts all of these relationships into a single declarative file and lets you run them repeatedly with §docker compose up§. As a result, teammates or CI pipelines can reproduce a development/testing stack fairly consistently, provided external inputs such as images, environment variables, and data are controlled.

## 6. Choosing the Right Tool for the Job

| Scenario | Which component to use? | Reason |
|---|---|---|
| Install Python libraries into the app image | **Dockerfile** with §RUN§ | Defines build steps stored inside the image. |
| Build an image from a Dockerfile | **Docker CLI** §docker build§ or **Compose** §docker compose build§ | Both interfaces trigger the build workflow. |
| Run a single experimental container | **Docker CLI** §docker run§ | Suitable for one container or quick tests. |
| Run API + database + cache with shared config | **Docker Compose** §docker compose up§ | Declares all services and relationships for the stack. |
| Actually create/stop containers, images, networks, volumes | **Docker Engine** | The component that executes resource management requests. |
| Access a service between containers by name §db§ | **Compose network** on **Engine** | Compose declares the topology; Engine handles connectivity and name resolution. |
| Keep database data after recreating containers | **Compose volume** on **Engine** | Compose requests the mount; Engine manages volume storage. |
| Verify a service is healthy before dependents start | **Compose** §healthcheck§ + §depends_on§ | Compose uses container health status to coordinate startup ordering. |
| Relaunch the stack after editing a Dockerfile | §docker compose up --build -d§ | Builds the new image and applies required changes to the service. |

Keep two practical limitations in mind:

- §depends_on§ coordinates ordering and, with §service_healthy§, checks readiness at startup. It **does not guarantee the application can always reach the database** if the database later drops connections; real applications still need retries, timeouts, and proper error handling.
- Compose makes the environment structure reproducible, but using mutable image tags, unpinned libraries, or external data dependencies can still cause differences between runs. For critical CI, pin versions/digests and manage configuration and input data explicitly.

## 7. Common Misconceptions

**"Once I have a Dockerfile, I just run §docker run§ on the Dockerfile."** False: §docker run§ requires an **image**. A Dockerfile must first be built into an image (via §docker build§ or §docker compose build/up --build§).

**"§RUN§ in a Dockerfile executes every time the container starts."** Incorrect: §RUN§ executes during the **build stage**; §CMD§ or §ENTRYPOINT§ defines the container's default startup command.

**"§EXPOSE 8000§ makes the port accessible from the host."** Incorrect: §EXPOSE§ only documents the port. For host access, you must publish the port using §docker run -p§ or §ports§ in Compose.

**"Docker Compose replaces Docker Engine."** Incorrect: Compose sends requests to Engine, while Engine handles container lifecycles and runtime resources.

**"A Compose service is always strictly one container."** A service is the **definition** of a group of containers sharing the same configuration. Usually §docker compose up§ creates one container per service, but suitable services can be scaled to multiple replicas. Constraints such as fixed host ports must be handled when scaling.

**"§localhost§ inside the API refers to the database in the other container."** Incorrect: §localhost§ belongs to the current container's network namespace. On Compose's default network, connect to another service using its service name, e.g., §db:5432§.

**"§depends_on§ guarantees the application will never encounter connection errors."** Incorrect: §service_healthy§ only improves waiting during startup; it does not replace application-level error handling.

**"§docker compose down§ always deletes the database."** Incorrect: data stored in a named volume generally remains intact. Only §down -v§ explicitly deletes Compose-managed named volumes; never use it carelessly when data must be preserved.

**"Docker Compose automatically secures every variable in §.env§."** Incorrect: §.env§ serves variable interpolation and must not be treated as a secret manager. For secrets, choose an appropriate secure delivery and storage mechanism.

## 8. Self-Check Exercises

Identify the primary component responsible in each case; an answer may involve more than one component working together.

1. You update a library in §requirements.txt§ and want the application image to reinstall packages. What needs to be edited/run?
2. You want the API and database to communicate using the name §db§, automatically creating the network and volume whenever spinning up the environment. Which file should declare this?
3. Running §docker compose ps§ reports it cannot connect to the Docker daemon. Which component should you inspect?
4. A teammate runs §docker compose down§ followed by §docker compose up -d§ and finds the database data is still there. Why?
5. The database is not ready when the API is created. What configuration reduces startup failures? And what must the application still handle?

**Suggested Answers:**

1. Update §requirements.txt§, which the Dockerfile §COPY§s into the image; then rebuild with §docker build§ or §docker compose up --build§. When the active image changes, recreate the corresponding container to run the new image.
2. Declare it in §compose.yaml§ using §services§, §networks§ (if custom networks are needed), and §volumes§; Docker Compose coordinates Engine to provision them.
3. Check Docker Engine/daemon and the Docker context currently in use by CLI/Compose. Compose cannot start containers if Engine is unavailable.
4. Because the database stores its data in a **named volume**, §down§ does not delete this volume by default.
5. Use §healthcheck§ on the database together with §depends_on: condition: service_healthy§ on the API to wait for startup readiness; the API still needs retries, timeouts, and disconnect handling afterward.

---

**Conclusion:** **Dockerfile** describes how to build an image; **Docker CLI** sends Docker commands; **Docker Engine** executes and manages containers; **Docker Compose** declares and operates multi-service stacks by coordinating those capabilities. Understanding these boundaries lets you configure, inspect, and troubleshoot a Docker Compose environment without confusing image build errors, daemon failures, Compose config issues, or application bugs inside containers.
